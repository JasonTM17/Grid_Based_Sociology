"""Apply the measured user reference style without recomputing report content.

The shared formatter is used by build_report.py and can update the existing
DOCX while retaining populated Word fields. The cover follows the teacher's
Report-proj.pdf.docx; measured body styles remain in reports/report_format_notes.md.
The original template is not required to rebuild the report.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Twips

BLACK = RGBColor(0, 0, 0)
PAGE_WIDTH, PAGE_HEIGHT = 11906, 16838
LEFT_MARGIN, RIGHT_MARGIN = 1417, 1134
TEXT_WIDTH = PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN
RESOURCES = Path(__file__).resolve().parent / "resources"
COVER_XML = RESOURCES / "report-cover.xml"
COVER_LOGO = RESOURCES / "report-cover-logo.png"


def _font(run, size=None):
    target_font = "Consolas" if run.font.name == "Consolas" else "Times New Roman"
    run.font.name = target_font
    run.font.color.rgb = BLACK
    if size is not None:
        eff_size = max(size - 1.5, 9.5) if target_font == "Consolas" else size
        run.font.size = Pt(eff_size)
    fonts = run._r.get_or_add_rPr().rFonts
    for name in list(fonts.attrib):
        if name.endswith("Theme"):
            del fonts.attrib[name]
    for family in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn(f"w:{family}"), target_font)


def _format_table(table):
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    widths = [column.width.twips for column in table.columns]
    for index, cell in enumerate(table.rows[0].cells):
        if cell.text == "value_cv":
            widths[index] = max(widths[index], 1021)
    if sum(widths) > TEXT_WIDTH:
        widths = [int(width * TEXT_WIDTH / sum(widths)) for width in widths]
    for column, width in zip(table.columns, widths):
        column.width = Twips(width)
    properties = table._tbl.tblPr
    total_width = properties.find(qn("w:tblW"))
    total_width.set(qn("w:type"), "dxa")
    total_width.set(qn("w:w"), str(sum(widths)))
    borders = properties.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        properties.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        item = borders.find(qn(f"w:{edge}"))
        if item is None:
            item = OxmlElement(f"w:{edge}")
            borders.append(item)
        for attribute, value in {"val": "single", "sz": "4", "color": "000000"}.items():
            item.set(qn(f"w:{attribute}"), value)
    is_cmd_table = any("python " in cell.text for row in table.rows for cell in row.cells)
    col_centered = [
        all(
            len(row.cells[col_idx].text.strip()) <= 14
            and (
                any(c.isdigit() for c in row.cells[col_idx].text)
                or row.cells[col_idx].text.strip() in {"—", "n/a", "Đạt", "-"}
            )
            for row in table.rows[1:]
        )
        for col_idx in range(len(table.columns))
    ]
    tbl_font_sz = 10 if is_cmd_table else (10.5 if len(table.columns) >= 5 else (11 if len(table.columns) >= 4 else 12))
    for row_index, row in enumerate(table.rows):
        row.height = None
        props = row._tr.get_or_add_trPr()
        if props.find(qn("w:cantSplit")) is None:
            props.append(OxmlElement("w:cantSplit"))
        if row_index == 0:
            if props.find(qn("w:tblHeader")) is None:
                props.append(OxmlElement("w:tblHeader"))
        for column_index, cell in enumerate(row.cells):
            cell.width = Twips(widths[column_index])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            props = cell._tc.get_or_add_tcPr()
            for shading in list(props.findall(qn("w:shd"))):
                props.remove(shading)
            margins = props.find(qn("w:tcMar"))
            if margins is None:
                margins = OxmlElement("w:tcMar")
                props.append(margins)
            for edge, value in {"top": 55, "bottom": 55, "left": 105, "right": 105}.items():
                item = margins.find(qn(f"w:{edge}"))
                if item is None:
                    item = OxmlElement(f"w:{edge}")
                    margins.append(item)
                item.set(qn("w:w"), str(value))
                item.set(qn("w:type"), "dxa")
            # Explicit white cells prevent table-style or theme banding from
            # restoring colored fills when the report is opened in Word.
            shade = OxmlElement("w:shd")
            shade.set(qn("w:val"), "clear")
            shade.set(qn("w:color"), "auto")
            shade.set(qn("w:fill"), "FFFFFF")
            props.insert_element_before(shade, "w:tcMar", "w:vAlign")
            for paragraph in cell.paragraphs:
                fmt = paragraph.paragraph_format
                fmt.space_before = fmt.space_after = Pt(1)
                fmt.line_spacing = 1.1
                fmt.first_line_indent = Twips(0)
                fmt.widow_control = True
                paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
                if row_index == 0:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    fmt.keep_with_next = True
                elif col_centered[column_index]:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for run in paragraph.runs:
                    if row_index == 0:
                        run.bold = True
                    _font(run, tbl_font_sz)
    for row_index, row in enumerate(table.rows):
        trPr = row._tr.get_or_add_trPr()
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))
        if row_index == 0 and len(table.rows) > 1 and trPr.find(qn("w:tblHeader")) is None:
            trPr.append(OxmlElement("w:tblHeader"))


def _set_page(section, *, cover=False):
    section.page_width, section.page_height = Twips(PAGE_WIDTH), Twips(PAGE_HEIGHT)
    section.left_margin, section.right_margin = Twips(LEFT_MARGIN), Twips(RIGHT_MARGIN)
    section.top_margin = section.bottom_margin = Twips(1134)
    section.header_distance = Twips(720 if cover else 432)
    section.footer_distance = Twips(576)


def replace_cover(document):
    """Insert the teacher's cover layout with the project's verified metadata."""
    cover = parse_xml(COVER_XML.read_bytes())
    border = cover.find(qn("w:pgBorders"))
    blip = cover.find(".//" + qn("a:blip"))
    if border is None or blip is None:
        raise ValueError("Missing page border or logo in the report cover template.")
    marker = next((p for p in document.paragraphs if p._p.pPr is not None
                   and p._p.pPr.find(qn("w:sectPr")) is not None), None)
    if marker is None:
        raise ValueError("Missing cover section boundary; refusing to replace report body.")
    _set_page(document.sections[0], cover=True)
    section_properties = marker._p.pPr.find(qn("w:sectPr"))
    # The teacher's cover has its own margins; do not change the report body.
    for name in ("pgSz", "pgMar"):
        source = cover.find(qn(f"w:{name}"))
        target = section_properties.find(qn(f"w:{name}"))
        if source is None or target is None:
            raise ValueError(f"Missing {name} in the cover template or section.")
        target.attrib.clear()
        target.attrib.update(source.attrib)
    old_border = section_properties.find(qn("w:pgBorders"))
    if old_border is not None:
        section_properties.remove(old_border)
    section_properties.insert_element_before(border, "w:lnNumType", "w:pgNumType", "w:cols")
    relationship, _ = document.part.get_or_add_image(str(COVER_LOGO))
    blip.set(qn("r:embed"), relationship)
    drawing = cover.find(".//" + qn("wp:docPr"))
    drawing.set("id", str(document.part.next_id))
    # Keep the empty section-break paragraph from adding a visible blank line.
    spacing = marker._p.pPr.find(qn("w:spacing"))
    if spacing is None:
        spacing = OxmlElement("w:spacing")
        marker._p.pPr.insert_element_before(spacing, "w:ind", "w:jc", "w:sectPr")
    for name, value in {"before": "0", "after": "0", "line": "20", "lineRule": "exact"}.items():
        spacing.set(qn(f"w:{name}"), value)
    parent = document._element.body
    while parent[0] is not marker._p:
        parent.remove(parent[0])
    for block in list(cover.findall(qn("w:p"))):
        marker._p.addprevious(block)


def _add_page_number_footer(
    section, placeholder: str, *, fmt: str = "decimal", start: str | None = None
) -> None:
    properties = section._sectPr
    numbering = properties.find(qn("w:pgNumType"))
    if numbering is None:
        numbering = OxmlElement("w:pgNumType")
        properties.insert_element_before(
            numbering,
            "w:cols",
            "w:formProt",
            "w:vAlign",
            "w:noEndnote",
            "w:titlePg",
            "w:textDirection",
            "w:bidi",
            "w:rtlGutter",
            "w:docGrid",
            "w:printerSettings",
            "w:sectPrChange",
        )
    numbering.set(qn("w:fmt"), fmt)
    if start is not None:
        numbering.set(qn("w:start"), start)
    elif qn("w:start") in numbering.attrib:
        del numbering.attrib[qn("w:start")]
    paragraph = section.footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    _font(run, 12)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    result = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = placeholder
    result.append(text)
    field.append(result)
    paragraph._p.append(field)


def apply_reference_style(document):
    """Change layout only; retain all scientific text, tables and field content."""
    for section in document.sections:
        _set_page(section)
    formats = {
        "Normal": (13, False, 1.4, 0, 6),
        "Body Text": (13, False, 1.5, 0, 2),
        "Title": (20, True, 1.15, 0, 12),
        "Heading 1": (16, True, 1.15, 16, 8),
        "Heading 2": (14, True, 1.15, 13, 6),
        "Heading 3": (12, True, 1.15, 10, 5),
        "Caption": (12, True, 1.1, 4, 6),
    }
    for name, (size, bold, leading, before, after) in formats.items():
        style = document.styles[name]
        style.font.name, style.font.size = "Times New Roman", Pt(size)
        style.font.bold, style.font.color.rgb = bold, BLACK
        style.font.italic = name == "Caption"
        fmt = style.paragraph_format
        fmt.line_spacing, fmt.space_before, fmt.space_after = leading, Pt(before), Pt(after)
        fmt.first_line_indent = Twips(720 if name == "Body Text" else 0)
        fmt.widow_control = True
        if name in ("Title", "Heading 1", "Heading 2", "Heading 3"):
            fmt.keep_with_next = True
        if name == "Body Text":
            fmt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if name in ("Title", "Caption"):
            fmt.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if name == "Caption":
            fmt.keep_with_next = False
            fmt.keep_together = True

        properties = style.element.get_or_add_pPr()
        for border in list(properties.findall(qn("w:pBdr"))):
            properties.remove(border)
    toc_specs = (
        (1, 13, True, 0, 1.03, 3, 0.5),
        (2, 12.5, False, 320, 1.02, 0, 0.5),
        (3, 12, False, 640, 1.02, 0, 0.5),
    )
    for level, sz, is_bold, indent, line_spacing, before, after in toc_specs:
        name = f"TOC {level}"
        if name not in document.styles:
            document.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH, builtin=True)
        style = document.styles[name]
        style.font.name, style.font.size = "Times New Roman", Pt(sz)
        style.font.bold = is_bold
        style.font.color.rgb = BLACK
        pfmt = style.paragraph_format
        pfmt.left_indent = Twips(indent)
        pfmt.right_indent = Twips(480)
        pfmt.line_spacing = line_spacing
        pfmt.space_before = Pt(before)
        pfmt.space_after = Pt(after)
        pfmt.tab_stops.clear_all()
        pfmt.tab_stops.add_tab_stop(Twips(TEXT_WIDTH), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    for tof_name in ("Table of Figures",):
        if tof_name not in document.styles:
            document.styles.add_style(tof_name, WD_STYLE_TYPE.PARAGRAPH, builtin=True)
        tof = document.styles[tof_name]
        tof.font.name, tof.font.size = "Times New Roman", Pt(11.5)
        tof.font.color.rgb = BLACK
        tof.paragraph_format.left_indent = Twips(0)
        tof.paragraph_format.right_indent = Twips(560)
        tof.paragraph_format.line_spacing = 1.05
        tof.paragraph_format.space_before = Pt(0)
        tof.paragraph_format.space_after = Pt(2)
        tof.paragraph_format.tab_stops.clear_all()
        tof.paragraph_format.tab_stops.add_tab_stop(Twips(TEXT_WIDTH), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    for paragraph in document.paragraphs:
        name = paragraph.style.name
        size = formats[name][0] if name in formats and name != "Normal" else None
        if name == "Heading 1" and paragraph.alignment == WD_ALIGN_PARAGRAPH.CENTER:
            size = 20
        # Preserve the size chosen to fit a source excerpt without wrapping lines.
        if name == "Body Text" and "\n" in paragraph.text and all(
            run.font.name == "Consolas" for run in paragraph.runs
        ):
            size = None
        for run in paragraph.runs:
            if name == "Caption":
                run.bold, run.italic = True, True
            _font(run, size)
    replace_cover(document)
    for table in document.tables:
        _format_table(table)

    sections = list(document.sections)
    for section in sections[1:]:
        section.footer.is_linked_to_previous = False
        section.first_page_footer.is_linked_to_previous = False
    for index, section in enumerate(sections):
        section.different_first_page_header_footer = index == 0
        for footer in (section.footer, section.first_page_footer):
            for paragraph in footer.paragraphs:
                paragraph.clear()
        if 0 < index < len(sections) - 1:
            _add_page_number_footer(
                section, "i", fmt="lowerRoman", start="1" if index == 1 else None
            )
        elif index == len(sections) - 1 and index > 0:
            _add_page_number_footer(section, "1", fmt="decimal", start="1")
    settings = document.settings.element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--output", type=Path, help="Write a separate copy when the source is open in Word.")
    parser.add_argument("--cover-only", action="store_true", help="Keep the existing body and replace only the cover.")
    args = parser.parse_args()
    document = Document(args.path)
    if args.cover_only:
        replace_cover(document)
    else:
        apply_reference_style(document)
    target = args.output or args.path
    document.save(target)
    print(f"Applied reference formatting: {target.name}")


if __name__ == "__main__":
    main()
