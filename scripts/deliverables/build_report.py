"""Build reports/Nhom15_BaoCao_STING_PAPI.docx — báo cáo đồ án Học máy (Nhóm 15, 7 chương).

Định dạng chuẩn học phần: bìa theo mẫu giảng viên, trang thông tin nhóm, mục lục
và danh mục tự động (cập nhật bằng scripts/deliverables/update_report_fields.py).
Mọi bảng biểu, số liệu thực nghiệm và đường dẫn chứng cứ được nạp trực tiếp từ
dữ liệu đã lưu trong kho mã nguồn, không ghi số ước lượng.

Cách dùng:
    python scripts/deliverables/build_report.py
    python scripts/deliverables/build_report.py --output duong/dan/khac.docx
"""

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import median

from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor, Twips
from docx.text.run import Run
from lxml import etree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.deliverables.report_style import apply_reference_style  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

FIGS = ROOT / "results" / "figs"
OUT = ROOT / "reports" / "Nhom15_BaoCao_STING_PAPI.docx"
PAPI_2024_REPORT_URL = (
    "https://www.undp.org/vi/vietnam/publications/"
    "bao-cao-chi-so-hieu-qua-quan-tri-va-hanh-chinh-cong-cap-tinh-o-viet-nam-papi-nam-2024"
)
PROVINCE_RESOLUTION_URL = "https://vanban.chinhphu.vn/?classid=1&docid=213930&orggroupid=1&pageid=27160"

NAVY = RGBColor(0x0F, 0x2B, 0x46)
TEAL = RGBColor(0x1B, 0x6E, 0x77)
INK = RGBColor(0x1A, 0x1A, 0x1A)
GREY = RGBColor(0x4A, 0x4A, 0x4A)

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
EQ_NO = [0]
FIG_NO = [0]
TABLE_NO = [0]


def read_csv(rel_path: str) -> list[dict[str, str]]:
    with (ROOT / rel_path).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def vi(value, digits: int = 3) -> str:
    return f"{float(value):.{digits}f}".replace(".", ",").replace("-", "−")


def vi_pct(ratio, digits: int = 1) -> str:
    return f"{100.0 * float(ratio):.{digits}f}".replace(".", ",").replace("-", "−") + "%"


def vi_p(value) -> str:
    v = float(value)
    if v < 1e-4:
        return f"{v:.2e}".replace(".", ",").replace("-", "−")
    return f"{v:.4f}".replace(".", ",")


def vi_int(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


doc = Document()
doc.core_properties.title = "Phân cụm dựa trên lưới STING trên dữ liệu PAPI 2011–2024"
doc.core_properties.subject = "Báo cáo đồ án môn Học máy (MALE431984), Nhóm 15"
doc.core_properties.author = "Nguyễn Tiến Sơn · Trần Thị Ngọc Quyên"


def set_run(run, size=13, bold=False, color=INK, italic=False, name="Times New Roman"):
    font = run.font
    font.name = name
    font.size = Pt(size)
    font.bold = bold
    font.italic = italic
    font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)


def reference_link(paragraph, label: str, url: str, size: float = 12):
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True))
    run = Run(OxmlElement("w:r"), paragraph)
    run.text = label
    set_run(run, size=size, color=NAVY)
    run.underline = True
    hyperlink.append(run._element)
    paragraph._p.append(hyperlink)


_TOKEN_RE = re.compile(
    r"(\[[^\]]+\]\(https?://[^\s)]+\)"
    r"|\*\*[^*]+\*\*"
    r"|(?<!\*)\*[^*\n]+?\*(?!\*)"
    r"|`[^`\n]+`"
    r"|_\{(?:[^{}]|\{[^{}]*\})+\}"
    r"|\^\{(?:[^{}]|\{[^{}]*\})+\})"
)


def rich_runs(
    paragraph,
    text: str,
    size: float = 13,
    bold: bool = False,
    color=INK,
    italic: bool = False,
    script: str | None = None,
):
    """Render prose with inline hyperlinks, **bold**, *italic*, `code`, _{sub}, and ^{sup}."""
    pos = 0
    for match in _TOKEN_RE.finditer(text):
        if match.start() > pos:
            r = paragraph.add_run(text[pos : match.start()])
            set_run(r, size=size, bold=bold, color=color, italic=italic)
            if script == "sub":
                r.font.subscript = True
            elif script == "sup":
                r.font.superscript = True
        tok = match.group(0)
        if tok.startswith("["):
            lbl, url = tok[1:-1].split("](", 1)
            reference_link(paragraph, lbl, url, size=size)
        elif tok.startswith("**"):
            rich_runs(paragraph, tok[2:-2], size=size, bold=True, color=color, italic=italic, script=script)
        elif tok.startswith("*"):
            rich_runs(paragraph, tok[1:-1], size=size, bold=bold, color=color, italic=True, script=script)
        elif tok.startswith("`"):
            r_code = paragraph.add_run(tok[1:-1])
            set_run(r_code, size=max(size - 1.5, 9.5), bold=bold, color=NAVY, italic=False, name="Consolas")
            if script == "sub":
                r_code.font.subscript = True
            elif script == "sup":
                r_code.font.superscript = True
        elif tok.startswith("_{"):
            rich_runs(paragraph, tok[2:-1], size=size, bold=bold, color=color, italic=italic, script="sub")
        elif tok.startswith("^{"):
            rich_runs(paragraph, tok[2:-1], size=size, bold=bold, color=color, italic=italic, script="sup")
        pos = match.end()
    if pos < len(text):
        r = paragraph.add_run(text[pos:])
        set_run(r, size=size, bold=bold, color=color, italic=italic)
        if script == "sub":
            r.font.subscript = True
        elif script == "sup":
            r.font.superscript = True


def _append_field_to_run(run, instruction: str, cached: str | None = None):
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    el = run._element
    el.append(fld_begin)
    el.append(instr)
    el.append(fld_sep)
    if cached is not None:
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = cached
        el.append(t)
    el.append(fld_end)


def _paragraph_field(paragraph, instruction: str, placeholder: str, *, size=12, bold=False, color=INK, italic=False):
    run = paragraph.add_run()
    set_run(run, size, bold, color, italic)
    _append_field_to_run(run, instruction, placeholder)


def h1(text: str):
    para = doc.add_heading("", level=1)
    if (text.startswith("CHƯƠNG ") and not text.startswith("CHƯƠNG 1.")) or text.startswith("TÀI LIỆU"):
        para.paragraph_format.page_break_before = True
    para.paragraph_format.keep_with_next = True
    para.paragraph_format.widow_control = True
    r = para.add_run(text)
    set_run(r, 16, True, NAVY)
    return para


def h2(text: str):
    para = doc.add_heading("", level=2)
    para.paragraph_format.space_before = Pt(12)
    para.paragraph_format.keep_with_next = True
    para.paragraph_format.widow_control = True
    r = para.add_run(text)
    set_run(r, 14, True, TEAL)
    return para


def h3(text: str):
    para = doc.add_heading("", level=3)
    para.paragraph_format.space_before = Pt(9)
    para.paragraph_format.keep_with_next = True
    para.paragraph_format.widow_control = True
    r = para.add_run(text)
    set_run(r, 12.5, True, INK)
    return para


def body(text: str, italic: bool = False, align=WD_ALIGN_PARAGRAPH.JUSTIFY, keep_with_next: bool = False):
    para = doc.add_paragraph(style="Body Text")
    para.alignment = align
    para.paragraph_format.widow_control = True
    para.paragraph_format.keep_with_next = keep_with_next
    rich_runs(para, text, size=13, bold=False, color=INK, italic=italic)
    return para


def front_title(text: str):
    para = doc.add_paragraph(text, style="Title")
    para.paragraph_format.page_break_before = True
    para.paragraph_format.keep_with_next = True
    para.paragraph_format.widow_control = True
    return para


def bullets(items: list[tuple[str, str]], *, keep_together: bool = False):
    for lead, rest in items:
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        para.paragraph_format.left_indent = Cm(0.65)
        para.paragraph_format.first_line_indent = Cm(-0.35)
        para.paragraph_format.line_spacing = 1.4
        para.paragraph_format.space_after = Pt(4)
        if keep_together:
            para.paragraph_format.keep_together = True
        para.paragraph_format.widow_control = True
        marker = para.add_run("– ")
        set_run(marker, 13, True, NAVY)
        rich_runs(para, lead + " ", size=13, bold=True, color=NAVY)
        rich_runs(para, rest, size=13, bold=False, color=INK)


def project_source(text: str):
    """Append left-aligned evidence trace glued to its immediately preceding element."""
    if len(doc.paragraphs) > 0:
        prev = doc.paragraphs[-1]
        prev.paragraph_format.keep_with_next = True
        prev.paragraph_format.space_after = Pt(2)
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.line_spacing = 1.15
    paragraph.paragraph_format.space_before = Pt(1)
    paragraph.paragraph_format.space_after = Pt(8)
    paragraph.paragraph_format.left_indent = Cm(0.3)
    paragraph.paragraph_format.keep_together = True
    paragraph.paragraph_format.widow_control = True
    set_run(paragraph.add_run("Nguồn dự án · "), 10.5, bold=True, color=GREY)
    set_run(paragraph.add_run(text), 10.5, color=GREY)
    return paragraph


# ---------------------------------------------------------------------------
# OMML Equation Helpers
# ---------------------------------------------------------------------------


def _mel(tag: str):
    return ET.Element(f"{{{M_NS}}}{tag}", nsmap={"m": M_NS, "w": W_NS})


def _m_nodes(val, plain=False):
    if val is None:
        return []
    if isinstance(val, str):
        return [_mr(val, plain=plain)]
    if isinstance(val, (list, tuple)):
        out = []
        for x in val:
            out.extend(_m_nodes(x, plain=plain))
        return out
    return [val]


def _m_wrap(tag: str, val, plain=False):
    node = _mel(tag)
    for child in _m_nodes(val, plain=plain):
        node.append(child)
    return node


def _mr(text, plain=False, sz="24"):
    r = _mel("r")
    if plain:
        mrpr = _mel("rPr")
        sty = _mel("sty")
        sty.set(f"{{{M_NS}}}val", "p")
        mrpr.append(sty)
        r.append(mrpr)
    wrpr = ET.Element(f"{{{W_NS}}}rPr")
    rfonts = ET.Element(f"{{{W_NS}}}rFonts")
    for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
        rfonts.set(f"{{{W_NS}}}{attr}", "Cambria Math")
    wrpr.append(rfonts)
    for sz_tag in ("sz", "szCs"):
        szn = ET.Element(f"{{{W_NS}}}{sz_tag}")
        szn.set(f"{{{W_NS}}}val", str(sz))
        wrpr.append(szn)
    r.append(wrpr)
    t = _mel("t")
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = str(text)
    r.append(t)
    return r


def _mrp(text):
    return _mr(text, plain=True)


def _msub(base, sub, plain_sub=False):
    el = _mel("sSub")
    el.append(_m_wrap("e", base))
    el.append(_m_wrap("sub", sub, plain=plain_sub))
    return el


def _msup(base, sup, plain_sup=False):
    el = _mel("sSup")
    el.append(_m_wrap("e", base))
    el.append(_m_wrap("sup", sup, plain=plain_sup))
    return el


def _msubsup(base, sub, sup, plain_sub=False):
    el = _mel("sSubSup")
    el.append(_m_wrap("e", base))
    el.append(_m_wrap("sub", sub, plain=plain_sub))
    el.append(_m_wrap("sup", sup))
    return el


def _mfrac(num, den):
    el = _mel("f")
    el.append(_m_wrap("num", num))
    el.append(_m_wrap("den", den))
    return el


def _mrad(expr):
    el = _mel("rad")
    pr = _mel("radPr")
    dh = _mel("degHide")
    dh.set(f"{{{M_NS}}}val", "1")
    pr.append(dh)
    el.append(pr)
    el.append(_mel("deg"))
    el.append(_m_wrap("e", expr))
    return el


def _mnary(sym, sub, sup, expr):
    el = _mel("nary")
    pr = _mel("naryPr")
    chr_el = _mel("chr")
    chr_el.set(f"{{{M_NS}}}val", sym)
    loc = _mel("limLoc")
    loc.set(f"{{{M_NS}}}val", "undOvr")
    pr.append(chr_el)
    pr.append(loc)
    if sub is None:
        sh = _mel("subHide")
        sh.set(f"{{{M_NS}}}val", "1")
        pr.append(sh)
    if sup is None:
        uph = _mel("supHide")
        uph.set(f"{{{M_NS}}}val", "1")
        pr.append(uph)
    el.append(pr)
    el.append(_m_wrap("sub", sub))
    el.append(_m_wrap("sup", sup))
    el.append(_m_wrap("e", expr))
    return el


def _mdelim(expr, beg="(", end=")"):
    el = _mel("d")
    pr = _mel("dPr")
    b = _mel("begChr")
    b.set(f"{{{M_NS}}}val", beg)
    e = _mel("endChr")
    e.set(f"{{{M_NS}}}val", end)
    pr.append(b)
    pr.append(e)
    el.append(pr)
    el.append(_m_wrap("e", expr))
    return el


def equation(nodes, note: str | None = None, compact: bool = False):
    EQ_NO[0] += 1
    no = EQ_NO[0]
    para = doc.add_paragraph()
    para.paragraph_format.tab_stops.add_tab_stop(Twips(4677), WD_TAB_ALIGNMENT.CENTER)
    para.paragraph_format.tab_stops.add_tab_stop(Twips(9355), WD_TAB_ALIGNMENT.RIGHT)
    para.paragraph_format.space_before = Pt(3 if compact else 4)
    para.paragraph_format.space_after = Pt(2 if note else (4 if compact else 6))
    para.paragraph_format.keep_with_next = bool(note)
    para.paragraph_format.keep_together = True
    para.paragraph_format.widow_control = True
    r_tab1 = para.add_run("\t")
    set_run(r_tab1, 12, False, INK)
    omath = _mel("oMath")
    for ch in _m_nodes(nodes):
        if compact:
            for sz_el in ch.xpath(".//w:sz|.//w:szCs", namespaces={"w": W_NS}):
                sz_el.set(f"{{{W_NS}}}val", "22")
        omath.append(ch)
    para._p.append(omath)
    r_tab2 = para.add_run(f"\t({no})")
    set_run(r_tab2, 12, False, GREY)
    if note:
        np_ = doc.add_paragraph()
        np_.alignment = WD_ALIGN_PARAGRAPH.LEFT
        np_.paragraph_format.left_indent = Twips(0)
        np_.paragraph_format.first_line_indent = Twips(0)
        np_.paragraph_format.line_spacing = 1.25
        np_.paragraph_format.space_before = Pt(1)
        np_.paragraph_format.space_after = Pt(5 if compact else 7)
        np_.paragraph_format.keep_together = True
        np_.paragraph_format.widow_control = True
        rich_runs(np_, note, size=11.5, bold=False, color=GREY, italic=True)
    return no


def _shade_cell(cell, hex_fill: str):
    tcPr = cell._tc.get_or_add_tcPr()
    wshd = OxmlElement("w:shd")
    wshd.set(qn("w:val"), "clear")
    wshd.set(qn("w:color"), "auto")
    wshd.set(qn("w:fill"), hex_fill)
    tcPr.append(wshd)


def table(headers, rows, widths=None, caption=None, header_fill="FFFFFF", keep_together=False):
    t = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    t.style = doc.styles["Table Grid"]
    t.autofit = widths is None
    for column, width in zip(t.columns, widths or []):
        column.width = Cm(width)
    for j, h in enumerate(headers):
        cell = t.cell(0, j)
        if widths:
            cell.width = Cm(widths[j])
        para = cell.paragraphs[0]
        r = para.add_run(h)
        set_run(r, 11, True, INK)
        _shade_cell(cell, header_fill)
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            cell = t.cell(i + 1, j)
            if widths:
                cell.width = Cm(widths[j])
            para = cell.paragraphs[0]
            val_s = str(v)
            if val_s.startswith("https://") and " " not in val_s:
                reference_link(para, val_s, val_s, size=10.5)
            else:
                rich_runs(para, val_s, size=10.5, bold=False, color=INK)
            _shade_cell(cell, "FFFFFF")
    if keep_together:
        for row in t.rows[:-1]:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = True
    if caption:
        for cell in t.rows[-1].cells:
            cell.paragraphs[-1].paragraph_format.keep_with_next = True
        TABLE_NO[0] += 1
        cp = doc.add_paragraph(style="Caption")
        cp.add_run("Bảng ")
        _paragraph_field(cp, "SEQ Bảng \\* ARABIC", str(TABLE_NO[0]), size=12, bold=True, italic=True)
        cp.add_run(f". {caption}")
    return t


def report_table(headers, rows, widths, title, keep_together=True):
    return table(headers, rows, widths=widths, caption=title, keep_together=keep_together)


def figure(fname: str, caption: str, width_cm: float = 13.5):
    img_path = FIGS / fname
    if not img_path.is_file():
        raise FileNotFoundError(f"Thiếu hình minh họa: {img_path}")
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(4)
    para.paragraph_format.space_after = Pt(2)
    para.paragraph_format.keep_with_next = True
    picture = para.add_run().add_picture(str(img_path), width=Cm(width_cm))
    picture._inline.docPr.set("descr", caption)
    FIG_NO[0] += 1
    n = FIG_NO[0]
    cp = doc.add_paragraph(style="Caption")
    cp.add_run("Hình ")
    _paragraph_field(cp, "SEQ Hình \\* ARABIC", str(n), size=12, bold=True, italic=True)
    cp.add_run(f". {caption}")
    return n


def _catalog_field(caption_label: str):
    p1 = doc.add_paragraph()
    r = p1.add_run()
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f'TOC \\h \\z \\c "{caption_label}"'
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "end")
    r._element.append(fld1)
    r._element.append(it)
    r._element.append(fld2)


def toc_field():
    p1 = doc.add_paragraph()
    r = p1.add_run()
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = 'TOC \\o "1-3" \\h \\z \\u'
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "end")
    r._element.append(fld1)
    r._element.append(it)
    r._element.append(fld2)


# ---------------------------------------------------------------------------
# Load verified project artifacts dynamically (fail closed on missing files)
# ---------------------------------------------------------------------------
panel_rows = read_csv("data/processed/papi_panel_v1_LOCKED.csv")
label_rows = read_csv("results/predict_all_years.csv")
obs24_rows = read_csv("results/papi_observed_grid_2024.csv")
stakeholders = read_csv("results/stakeholder_province_summary_2024.csv")
preproc_audit_rows = read_csv("results/preprocessing_audit.csv")
preproc_sens_rows = read_csv("results/preprocessing_sensitivity.csv")
unsup_rows = read_csv("results/rigor_unsupervised_baselines.csv")
high_dim_rows = read_csv("results/high_dim_sting.csv")
reg_deep_rows = read_csv("results/regression_deep_analysis.csv")
reg_conf_rows = read_csv("results/regression_conformal_2024.csv")
ncv_rows = read_csv("results/rigor_nested_cv.csv")
cal_rows = read_csv("results/rigor_classification_calibration.csv")
reg_inf_rows = read_csv("results/rigor_regression_inference_conformal.csv")
sting_bench_rows = read_csv("results/rigor_regime_and_sting_bench.csv")
s2d_rows = read_csv("results/sting_2d_deep_dive.csv")
panel_inf_rows = read_csv("results/panel_inference.csv")
course_sup_rows = read_csv("results/course_supervised_baselines.csv")
sup_rows = read_csv("results/supervised_metrics.csv")
per_year_rows = read_csv("results/per_year.csv")

forecast = json.loads((ROOT / "results" / "papi_forecast_2024.json").read_text(encoding="utf-8"))
mendeley_txt = (ROOT / "reports" / "crosscheck_mendeley.md").read_text(encoding="utf-8")
mendeley_overlap = sum(
    int(m.group(1))
    for ln in mendeley_txt.splitlines()
    if (m := re.match(r"\| d\d+ \| (\d+) \|", ln))
)
pre_nb = json.loads((ROOT / "notebooks" / "Nhom15_TienXuLy_PAPI.ipynb").read_text(encoding="utf-8"))
ana_nb = json.loads((ROOT / "notebooks" / "Nhom15_STING_PAPI.ipynb").read_text(encoding="utf-8"))
pre_code_cells = sum(1 for c in pre_nb["cells"] if c.get("cell_type") == "code")
ana_code_cells = sum(1 for c in ana_nb["cells"] if c.get("cell_type") == "code")

historical = Counter(int(r["pred_cluster"]) for r in label_rows if r["split"] == "train")
n_hist = sum(historical.values())
n_hist_clustered = n_hist - historical[-1]

# 2024 descriptive group benchmarks from Cluster 2 observations
core_24_61 = sorted(float(r["sd_6_1"]) for r in stakeholders if r["cluster"] == "2.0" and r["sd_6_1"])
core_24_42 = sorted(float(r["sd_4_2"]) for r in stakeholders if r["cluster"] == "2.0" and r["sd_4_2"])
q25_61 = core_24_61[int(0.25 * (len(core_24_61) - 1))] if len(core_24_61) else 0.0
# Use numpy linear quantile agreement via exact formula on sorted vector (match stakeholder_summary.py):
import numpy as _np  # noqa: E402
_c61_arr = _np.array([float(r["sd_6_1"]) for r in stakeholders if r["cluster"] == "2.0" and r["sd_6_1"]], dtype=float)
_c42_arr = _np.array([float(r["sd_4_2"]) for r in stakeholders if r["cluster"] == "2.0" and r["sd_4_2"]], dtype=float)
_q1_61, _q3_61 = _np.quantile(_c61_arr, [0.25, 0.75])
THRESH_61 = float(_q1_61 - 0.5 * (_q3_61 - _q1_61))
MED_42_CORE = float(_np.median(_c42_arr))
MED_61_CORE = float(_np.median(_c61_arr))

GROUP_LABELS = {
    "Vùng lõi ổn định (Cụm 2)": "Trong vùng dày (Cụm 2)",
    "Biên bứt phá vượt chuẩn": "Ngoài vùng dày, phía điểm 4.2 cao",
    "Ưu tiên cải thiện Y tế 6.1": "Ngoài vùng dày, điểm 6.1 dưới mốc rà soát",
    "Thiếu dữ liệu 2024": "Thiếu dữ liệu năm 2024",
}

# Lang Son exact trace
ls_rows = {int(r["year"]): r for r in panel_rows if int(r["province_code"]) == 20}
ls_obs24 = next(r for r in obs24_rows if int(r["province_code"]) == 20)
ls_obs23 = next(r for r in label_rows if int(r["province_code"]) == 20 and int(r["year"]) == 2023)
ls23_42, ls23_61 = float(ls_rows[2023]["sd_4_2"]), float(ls_rows[2023]["sd_6_1"])
ls24_42, ls24_61 = float(ls_rows[2024]["sd_4_2"]), float(ls_rows[2024]["sd_6_1"])
ls_axes = ("sd_4_2", "sd_6_1")
ls_points = {year: [ls_rows[year][axis].replace(".", ",") for axis in ls_axes] for year in (2023, 2024)}
ls_history = _np.array([[float(r[axis]) for axis in ls_axes] for r in label_rows if r["split"] == "train"])
ls_lower = ls_history.min(axis=0)
ls_step = (ls_history.max(axis=0) - ls_lower) / 16
ls_position23 = (_np.array([ls23_42, ls23_61]) - ls_lower) / ls_step
ls_position24 = (_np.array([ls24_42, ls24_61]) - ls_lower) / ls_step


# ---------------------------------------------------------------------------
# Front Matter (Cover boundary -> NHÓM THỰC HIỆN -> TÓM TẮT -> MỤC LỤC ...)
# ---------------------------------------------------------------------------
doc.add_section(WD_SECTION_START.NEW_PAGE)

p_team_title = doc.add_paragraph("NHÓM THỰC HIỆN", style="Title")
p_team_title.paragraph_format.space_before = Pt(6)
p_team_title.paragraph_format.space_after = Pt(14)

for line in (
    "**Học phần:** Học máy (MALE431984) · **Nhóm thực hiện:** Nhóm 15",
    "**Giảng viên hướng dẫn:** ThS. Lê Minh Tân",
    "**Chủ đề:** Chủ đề 6 — Phân cụm dựa trên lưới (Grid-based Clustering)",
    "**Thuật toán nền tảng:** STING (*Statistical Information Grid*) của **Wei Wang, Jiong Yang & Richard R. Muntz (VLDB 1997)** · [https://www.vldb.org/conf/1997/P186.PDF](https://www.vldb.org/conf/1997/P186.PDF)",
):
    lp = doc.add_paragraph()
    lp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    lp.paragraph_format.line_spacing = 1.4
    lp.paragraph_format.space_after = Pt(5)
    rich_runs(lp, line, size=13, color=INK)

table(
    ["STT", "Họ và tên sinh viên", "Mã số sinh viên", "Vai trò đóng góp chính"],
    [
        ["1", "Nguyễn Tiến Sơn", "24110054", "Cài đặt STING, tiền xử lý, suy luận & kiểm thử"],
        ["2", "Trần Thị Ngọc Quyên", "24110051", "Phân tích PAPI, trực quan hóa, báo cáo & slide"],
    ],
    widths=[1.4, 5.2, 3.2, 6.7],
)

front_title("TÓM TẮT")
body(
    f"Nhóm 15 cài đặt biến thể **STING** bằng NumPy từ cấu trúc lưới thống kê của Wang, Yang và Muntz [1]. Các đóng góp gồm xử lý biên và ổn định số học khi truy vấn, gán điểm ngoài mẫu trên lưới cố định, cùng hai mở rộng đa chiều QuantileSTING và Subspace CLIQUE [2]. Từ 14 bảng điểm PAPI 2011–2024 [35, 36], nhóm xây dựng bảng **882 dòng × 41 cột** (63 tỉnh × 14 năm). Đối chiếu với Mendeley Data [37] cho sai lệch tuyệt đối lớn nhất bằng 0 trên **{vi_int(mendeley_overlap)} cặp giá trị hợp lệ của tám chỉ số thành phần** trong giai đoạn giao 2011–2022."
)
body(
    "Trên 240 điểm giả lập, STING đạt **ARI = 0,950** [13] và gán nhãn nhiễu cho 2,5% số điểm. Trên **808 quan sát lịch sử 2011–2023** đủ điểm 4.2 (kiểm soát tham nhũng trong cung ứng dịch vụ công) và 6.1 (y tế công lập), lưới **16 × 16**, ngưỡng 5 và liên thông chung cạnh tạo ba cụm (**629, 16 và 5 điểm**) cùng **158 điểm ngoài vùng dày (19,6%)**. Thử nghiệm mô tả trên **869/869** điểm giữ nguyên chỉ số ô và nhãn sau chuẩn hóa z-score. Khi dùng lưới lịch sử để gán **61 tỉnh đủ điểm năm 2024**, có **48 tỉnh (78,7%)** vào Cụm 2 và **13 tỉnh (21,3%)** ngoài vùng dày, gồm **12 ở ô thưa và 1 ở ô rỗng**. Theo mốc mô tả, 8 tỉnh ngoài vùng dày ở phía điểm 4.2 cao và 5 tỉnh có 6.1 dưới mốc rà soát. Hai tỉnh còn lại của danh sách 63 tỉnh thiếu dữ liệu."
)
body(
    "Trên mẫu mô tả 8 chiều gộp 2018–2024, tỷ lệ ngoài vùng dày là **60,5%** ở cấu hình lưới đều và **44,7%** ở cấu hình QuantileSTING có ngưỡng khác. Ở thử nghiệm riêng chỉ khớp tới năm 2023, QuantileSTING trên tám tiểu chỉ tiêu tìm được bốn cụm và phủ 60,7% mẫu 2024. Trên **59 tỉnh ghép đủ hai năm**, Ridge [14] giảm MAE so với giữ điểm 2023, song nhận diện **0/11** ca quan sát ngoài vùng dày. AUC xếp hạng 0,816 là kết quả thăm dò từ các kịch bản sai số. Khoảng dự báo 6.1 ở mức danh nghĩa 90% phủ 94,9% trên mẫu hồi kiểm [20, 21]. Đối chiếu PCI ở nhánh 2D chưa đủ bằng chứng về chênh lệch sau khi kiểm soát năm và gộp sai số theo tỉnh (p CR1 = 0,7007) [23, 24, 25, 26]."
)
body("**Từ khóa:** STING, Wang–Yang–Muntz (1997), phân cụm dựa trên lưới, CLIQUE, PAPI 2011–2024, Conformal Prediction, suy luận bảng CR1.", italic=True, align=WD_ALIGN_PARAGRAPH.LEFT)


front_title("LỜI MỞ ĐẦU")
body(
    "Phân cụm dựa trên lưới (Grid-based Clustering) là một nhánh quan trọng trong khai phá dữ liệu không gian nhờ khả năng tóm tắt mật độ theo cấu trúc ô phân cấp với độ phức tạp tỷ lệ theo số ô thay vì toàn bộ số điểm dữ liệu. Bài báo nền tảng *STING: A Statistical Information Grid Approach to Spatial Data Mining* của **Wei Wang, Jiong Yang và Richard R. Muntz** công bố tại Hội nghị Quốc tế VLDB năm 1997 [1] ([VLDB '97 PDF](https://www.vldb.org/conf/1997/P186.PDF)) đặt nền móng cho cách tiếp cận dùng thống kê đặc trưng từng ô (số lượng, trung bình, độ lệch chuẩn, cực trị và dạng phân phối) để trả lời truy vấn vùng và gom cụm hiệu quả."
)
body(
    "Trong khuôn khổ môn **Học máy (MALE431984)**, Nhóm 15 tự cài đặt lõi STING bằng NumPy và thử hai hướng mở rộng cho dữ liệu nhiều chiều. **QuantileSTING** điều chỉnh cách chia ô theo phân vị. **Subspace CLIQUE** hiện thực ý tưởng tìm ô dày trong không gian con của Agrawal và cộng sự [2]. Nhóm áp dụng các phương pháp này lên dữ liệu **Chỉ số Hiệu quả Quản trị và Hành chính công cấp tỉnh ở Việt Nam (PAPI)** giai đoạn 2011–2024 [35, 36]. Hai notebook đi kèm ghi lại tiền xử lý, đối chứng phân cụm [3, 4, 5, 6, 7, 8], dự báo và suy luận bảng có hiệu ứng năm [23, 25]."
)
body(
    "Nhóm cảm ơn **ThS. Lê Minh Tân** và Bộ môn Trí tuệ nhân tạo đã hướng dẫn trong học phần. Góp ý giữa kỳ về việc trình bày thống kê sau phân cụm được giải đáp ở Mục 5.3–5.4. Nhóm ghi nhận nguồn dữ liệu mở từ PAPI [35, 36], Mendeley Data [37], VCCI–USAID [38], NSO/GSO [39], Open Development Mekong [40] và Ngân hàng Thế giới [41]."
)


front_title("MỤC LỤC")
toc_field()

front_title("DANH MỤC CHỮ VIẾT TẮT")
table(
    ["Ký hiệu / Viết tắt", "Giải thích đầy đủ và ngữ cảnh sử dụng trong đồ án"],
    [
        ["STING", "STatistical INformation Grid — phân cụm lưới thống kê phân cấp (Wang, Yang & Muntz, VLDB 1997)"],
        ["CLIQUE", "Clustering In Quest — khai phá cụm trong không gian con nhiều chiều (Agrawal et al., SIGMOD 1998)"],
        ["PAPI", "Chỉ số Hiệu quả Quản trị và Hành chính công cấp tỉnh ở Việt Nam (CECODES, VFF-CRT, RTA & UNDP)"],
        ["PCI / GSO / WDI", "Chỉ số Năng lực cạnh tranh cấp tỉnh (VCCI–USAID) / Cục Thống kê / World Development Indicators"],
        ["ARI / Silh. / BIC", "Adjusted Rand Index (Hubert & Arabie, 1985) / Silhouette (Rousseeuw, 1987) / Bayesian Information Criterion"],
        ["CR1 / WCR / TWFE", "Cluster-Robust SE (Liang–Zeger) / Wild Cluster Bootstrap (Cameron et al.) / Hiệu ứng cố định hai chiều"],
        ["FDR / BH / BY / Holm", "BH và BY kiểm soát tỷ lệ phát hiện sai (FDR). Holm kiểm soát xác suất có ít nhất một bác bỏ sai trong họ phép thử (FWER)."],
    ["OOF / CV / Conformal", "Dự báo ngoài fold / Kiểm định chéo theo thời gian / Khoảng dự báo hiệu chuẩn bằng phân vị sai số"],
    ],
    widths=[4.4, 12.1],
)

front_title("DANH MỤC HÌNH ẢNH")
_catalog_field("Hình")

front_title("DANH MỤC BẢNG")
_catalog_field("Bảng")

doc.add_section(WD_SECTION_START.NEW_PAGE)


# ---------------------------------------------------------------------------
# CHƯƠNG 1. ĐẶT VẤN ĐỀ VÀ TỔNG QUAN NGHIÊN CỨU
# ---------------------------------------------------------------------------
h1("CHƯƠNG 1. ĐẶT VẤN ĐỀ VÀ TỔNG QUAN NGHIÊN CỨU")

h2("1.1. Câu hỏi nghiên cứu và động lực bài toán")
body(
    "Thuật toán **STING** của **Wei Wang, Jiong Yang và Richard R. Muntz** (VLDB 1997 [1]) chia không gian thành các ô lưới nhiều tầng để tóm tắt dữ liệu và trả lời truy vấn vùng. Cài đặt của nhóm cho phép lần từ điểm quan sát tới chỉ số ô, số điểm trong ô và quy tắc nối ô để giải thích cách sinh nhãn. Nhóm kiểm chứng trên bộ **Chỉ số Hiệu quả Quản trị và Hành chính công cấp tỉnh (PAPI)** giai đoạn 2011–2024 [35, 36], trong đó mỗi dòng biểu diễn một tỉnh ở một năm."
)
body(
    "Báo cáo tập trung giải quyết bốn câu hỏi nghiên cứu gắn chặt với lý thuyết Học máy và đánh giá thống kê hiện đại: "
    "(1) Lưới thống kê phân cấp STING tạo vùng dày và cô lập điểm nhiễu như thế nào trên hai chỉ tiêu quản trị và y tế công lập của PAPI? "
    "(2) Trạng thái phân cụm của 63 tỉnh thay đổi ra sao qua chuỗi 14 năm, và các điểm rời khỏi vùng lõi có thể truy vết tường minh tới từng tọa độ ô hay không? "
    "(3) Khi mở rộng lên tám chiều, lưới đều thưa đi thế nào và hai phương pháp **QuantileSTING** cùng **Subspace CLIQUE** [2] đánh đổi giữa độ phủ và mức tách cụm ra sao? "
    "(4) Khi dự báo hồi cứu năm 2024 từ dữ liệu đến năm 2023, hồi quy có điều chuẩn [14, 15], khoảng dự báo Conformal [20, 21] và phân loại cân bằng lớp [16, 17, 18, 19] đạt sai số và khả năng nhận diện vùng rìa ở mức nào? Đối chiếu với các chỉ số ngoài thay đổi ra sao khi đưa hiệu ứng năm và sai số gộp theo tỉnh vào phân tích [25, 26]?"
)

h2("1.2. Cấu trúc hệ thống sản phẩm và cách đọc kết quả")
body(
    "**Đơn vị phân tích và mẫu số.** Mỗi dòng là một tỉnh ở một năm. Bảng đầy đủ có **882 dòng**. Trong đó, **869 dòng** đủ hai chỉ tiêu để mô tả toàn kỳ, gồm **808 quan sát 2011–2023** dùng để dựng lưới tham chiếu và **61 quan sát năm 2024** dùng để gán nhãn. Phân tích chuyển trạng thái và đánh giá dự báo cùng dùng **59 tỉnh** có đủ điểm ở cả hai năm 2023 và 2024. Bảng thống kê 2024 vẫn trình bày đủ 63 tỉnh, kể cả hai dòng thiếu điểm."
).paragraph_format.keep_together = True
body(
    "Bảng thực nghiệm vượt ngưỡng môn học là **500 quan sát và 10 thuộc tính số**. Hai notebook kèm theo chứa các bước chuẩn hóa và phân tích. Chương 6 chỉ rõ ô mã và bảng dữ liệu dùng để kiểm lại từng kết quả."
)
body(
    "Nhãn **−1** trên lưới đã học biểu thị điểm nằm ngoài vùng dày. Với 13 quan sát mang nhãn này năm 2024, mỗi điểm rơi vào ô có dưới 5 quan sát lịch sử. Hai chỉ tiêu gốc 4.2 và 6.1 cho biết điểm nằm về phía nào của lưới. Hồ sơ địa phương cùng kỳ cung cấp căn cứ riêng để nhận định về chất lượng dịch vụ công [38, 39, 40]."
)
equation(
    [
        "D = {(i, t, ",
        _msub("x", "i,t"),
        ")},   ",
        _msub("x", "i,t"),
        " = ",
        _msup(_mdelim([_msubsup("x", "i,t", "(4.2)"), ", ", _msubsup("x", "i,t", "(6.1)")]), "⊤"),
        " ∈ ",
        _mrp("ℝ²"),
        ",   ",
        _msub("z", "i,t+1"),
        " = ",
        _mrp("I"),
        "[",
        _msub("ĉ", "t"),
        "(",
        _msub("x", "i,t+1"),
        ") ≠ −1]",
    ],
    note="Công thức (1). i chỉ tỉnh, t chỉ năm. Véc-tơ x chỉ được dùng khi đủ hai điểm 4.2 và 6.1. Nhãn nhị phân tại t+1 nhận 1 trong vùng dày và nhận 0 khi lưới dựng đến t gán −1. Hai trạng thái được xác định trên các cặp đủ điều kiện.",
    compact=True,
)

h2("1.3. Đóng góp chính và giới hạn phạm vi")
bullets([
    ("Cài đặt và kiểm chứng lõi STING.", "Hiện thực cấu trúc lưới phân cấp bằng NumPy (`fit`, `cluster`, `predict`, `query_rect`, `query_top_down`, `save`/`load`). Nhóm xử lý làm tròn ở biên, ổn định cách tính xác suất cắt nhánh và giảm số ứng viên phải duyệt khi dữ liệu thưa hoặc khi chỉ xét láng giềng gần. Bảng 1 nối từng thay đổi với kiểm thử, số đo hoặc kết quả đối chứng."),
    ("Tiền xử lý và bảo toàn thang đo PAPI.", "Chuẩn hóa quy trình 6 bước bảo toàn giá trị thiếu cấu trúc (109 ô mã `0.0` quy về `NaN`), đối chiếu chéo khớp 0,0 trên 5.118 giá trị giao với gói Mendeley [37], giữ nguyên ngoại lai có nghĩa khảo sát và phân tách chặt mốc thời gian ≤ 2023 cho huấn luyện."),
    ("Mở rộng đa chiều, dự báo hồi cứu và suy luận bảng.", "Cài đặt `QuantileSTING` và `SubspaceCLIQUE` [2] cho không gian 8 chiều. Kiểm chứng 17 cấu hình hồi quy 6.1 kèm khoảng Conformal 90% hiệu chuẩn theo thời gian [20, 21], Nested Temporal CV [22] và hiệu chỉnh Platt [18, 19]. Thực hiện Year-FE CR1, TWFE, hiệu chỉnh đa kiểm định [25, 27, 28, 29] và Moran's I [33]."),
    ("Phạm vi đánh giá.", "Lưới tham chiếu dùng dữ liệu đến hết năm 2023. Kết quả gán năm 2024 dùng điểm đã quan sát, còn kết quả dự báo dùng thông tin có tới năm 2023 và được hồi kiểm trên một mốc. Các biến ngoài (PCI [38], GRDP và nghèo GSO [39], cơ sở y tế ODM [40], WDI [41]) cung cấp đối chiếu thống kê sau phân cụm và bối cảnh diễn giải."),
])
project_source("src/sting.py · cài đặt STING. src/preprocessing.py · pipeline tiền xử lý 6 bước. src/high_dim.py · QuantileSTING và SubspaceCLIQUE.")


# ---------------------------------------------------------------------------
# CHƯƠNG 2. THUẬT TOÁN STING VÀ MÔ HÌNH ĐỐI CHỨNG
# ---------------------------------------------------------------------------
h1("CHƯƠNG 2. THUẬT TOÁN STING VÀ CÁC PHƯƠNG PHÁP ĐỐI CHỨNG")

h2("2.1. Nguồn gốc từ công trình Wang, Yang & Muntz (1997)")
body(
    "Thuật toán **STING** (*STatistical INformation Grid*) được **Wei Wang, Jiong Yang và Richard R. Muntz** (UCLA) giới thiệu tại Hội nghị Quốc tế VLDB lần thứ 23 năm 1997 [1]. Công trình chia không gian thành các ô chữ nhật theo nhiều mức, lưu thống kê từng ô và dùng thống kê đó để duyệt từ trên xuống khi truy vấn vùng. Bài báo minh họa lưới hai chiều và đề cập khả năng mở rộng sang nhiều chiều. Nhóm 15 cài đặt dạng tham số với **d chiều**, **L mức** và hệ số chia **f** trên mỗi trục. Theo ký hiệu của đồ án, tầng gốc là ℓ = 0, tầng lá là ℓ = L − 1 và một ô cha có tối đa f^{d} ô con."
)
body(
    "Trong bài báo gốc [1], mỗi ô lưu số điểm *n*, trung bình *μ*, độ lệch chuẩn *σ*, cực tiểu *min*, cực đại *max* và dạng phân phối *dist* (ví dụ `NORMAL`, `UNIFORM`, `NONE`). Năm thống kê số ở tầng trên được gộp từ các ô con. Chi phí O(K) trong bài báo mô tả truy vấn trên lưới đã chuẩn bị, với K là số ô ở tầng thấp nhất. Cài đặt của nhóm giữ năm thống kê số cùng miền bao ô. `fit()` gọi `_accumulate()` để tính thống kê trực tiếp ở từng mức. `query_rect()` quét ô ở một mức, `query_top_down()` cắt tỉa cây ô và `_merge_cells()` gộp thống kê từ các ô được truy vấn giữ lại."
)
project_source("src/sting.py · fit(), _accumulate(), cluster(), _neighbors(), query_rect() và query_top_down().")

h2("2.2. Hệ thống công thức toán học của STING: fit, truy vấn phân cấp và cluster")
body(
    "Ở bước dựng lưới `fit(X)`, trên từng chiều j ∈ {1, …, d}, cận tham chiếu [l_{j}, u_{j}] lấy từ cực tiểu và cực đại tập huấn luyện (đệm tối thiểu nếu chiều suy biến). Ở tầng ℓ ∈ {0, …, L − 1}, số khoảng chia mỗi trục tăng lũy thừa R_{ℓ} = f^{ℓ}, tạo ra tổng cộng K_{ℓ} = R_{ℓ}^{d} = f^{dℓ} ô siêu chữ nhật song song trục, với bề rộng ô Δ_{j} và miền bao của ô c = (c_{1}, …, c_{d}) theo Công thức (2):"
)
equation(
    [
        _msub("R", "ℓ"),
        " = ",
        _msup("f", "ℓ"),
        ",   ",
        _msub("K", "ℓ"),
        " = ",
        _msup("f", "dℓ"),
        ",   ",
        _msub("Δ", "j"),
        " = ",
        _mfrac([_msub("u", "j"), " − ", _msub("l", "j")], "R"),
        ",   ",
        _msub("c", "j"),
        "(x) = ",
        _mrp("clip"),
        "(",
        _mdelim(_mfrac([_msub("x", "j"), " − ", _msub("l", "j")], _msub("Δ", "j")), beg="⌊", end="⌋"),
        ", 0, R − 1)",
    ],
    note="Công thức (2). R = R_{ℓ} ở tầng đang xét. clip kẹp chỉ số ở cả hai đầu [0, R − 1]. Các khoảng gán mở ở đầu phải, riêng ô cuối gồm cực đại. Mã lưu đúng cận dữ liệu ở ô đầu và cuối để bảo toàn miền bao khi truy vấn.",
)
body(
    "Bài báo gốc [1] gộp các thống kê từ ô con C(c) lên ô cha sau khi ánh xạ điểm ở tầng lá ℓ = L − 1. Trong cài đặt của nhóm, `fit()` gán lại N điểm ở từng tầng, sắp xếp chỉ số ô bằng `np.argsort(kind='stable')` rồi tính thống kê cho từng nhóm điểm. Vì vậy chi phí dựng cây gồm việc gán điểm theo d chiều, sắp xếp ở L tầng và tính thống kê trên các ô có dữ liệu. `_merge_cells()` dùng quan hệ tương đương Công thức (3) dưới dạng gộp mômen đã định tâm để giảm mất chính xác số khi truy vấn."
)
equation(
    [
        "n = ",
        _mnary("∑", "i", None, _msub("n", "i")),
        ", μ = ",
        _mfrac(_mnary("∑", "i", None, [_msub("n", "i"), _msub("μ", "i")]), "n"),
        ", s = ",
        _mrad([
            _mfrac(_mnary("∑", "i", None, [
                _msub("n", "i"), "(", _msubsup("s", "i", "2"), " + ",
                _msup(_mdelim([_msub("μ", "i"), " − μ"]), "2"), ")",
            ]), "n"),
        ]),
        ", min=",
        _msub(_mrp("min"), "i"),
        _msub("l", "i"),
        ", max=",
        _msub(_mrp("max"), "i"),
        _msub("u", "i"),
    ],
    note="Công thức (3). Gộp các ô có điểm với trọng số n_{i}, độ lệch chuẩn tổng thể và cực trị theo từng trục. Dạng đã định tâm tương đương công thức mômen thô trong [1]. `_merge_cells()` tích lũy mômen đã định tâm trong truy vấn.",
    compact=True,
)
body(
    "Bài báo gốc [1] dùng dạng phân phối của ô khi ước lượng tỷ lệ điểm thỏa truy vấn. Công thức (4) trình bày hai cách tính xác suất theo một trục của hộp Q = ∏_{j=1}^{d} [a_{j}, b_{j}]. Phân phối chuẩn dùng CDF Φ, còn phân phối đều dùng tỷ lệ độ dài giao trên [min_{j}, max_{j}]. Hàm `_cell_rect_prob()` của nhóm dùng mô hình chuẩn khi s_{j} > 0 hoặc kiểm tra μ_{j} có nằm trong [a_{j}, b_{j}] khi s_{j} = 0. Cài đặt nhân các xác suất theo trục để xấp xỉ P_{1} dưới giả định độc lập."
)
equation(
    [
        _msubsup("P", "j", "(N)", True),
        " = Φ(",
        _mfrac([_msub("b", "j"), " − ", _msub("μ", "j")], _msub("s", "j")),
        ") − Φ(",
        _mfrac([_msub("a", "j"), " − ", _msub("μ", "j")], _msub("s", "j")),
        "),   ",
        _msubsup("P", "j", "(U)", True),
        " = ",
        _mfrac([_mrp("max"), "(0, ", _mrp("min"), "(", _msub("b", "j"), ",", _msub("max", "j", True), ") − ", _mrp("max"), "(", _msub("a", "j"), ",", _msub("min", "j", True), "))"], [_msub("max", "j", True), " − ", _msub("min", "j", True)]),
        ",   ",
        _msub("P", "1", True),
        " = ",
        _mnary("∏", "j=1", "d", _msub("P", "j")),
    ],
    note="Công thức (4). Công thức chuẩn áp dụng khi s_{j} > 0 và công thức đều khi max_{j} > min_{j}. Cài đặt dùng mô hình chuẩn hoặc cờ μ_{j} thuộc đoạn nếu s_{j} = 0. Tích xác suất theo trục là xấp xỉ dưới giả định độc lập.",
    compact=True,
)
body(
    "Từ tầng gốc xuống tầng mục tiêu L_{c}, `query_top_down()` dùng xác suất xấp xỉ có ít nhất một điểm trong n điểm của ô rơi vào Q để quyết định mở rộng nhánh (Công thức 5). Nếu P_{1} rất nhỏ, phép trừ 1 − P_{1} có thể bị làm tròn thành 1 trong float64. Cách tính qua `log1p` và `expm1` giữ được phần chênh lệch nhỏ. Trong cùng mô hình xác suất, n̂_{rel} = n·P_{1} là kỳ vọng số điểm liên quan. Điều kiện giữ nhánh trong mã dùng p_{any}."
)
equation(
    [
        _msub("p", "any", True),
        "=1−",
        _msup(_mdelim(["1−", _msub("P", "1", True)]), "n"),
        "=−",
        _mrp("expm1"),
        "(n·",
        _mrp("log1p"),
        "(−",
        _msub("P", "1", True),
        ")), ",
        _msub("n̂", "rel", True),
        "=n",
        _msub("P", "1", True),
        ", mở nhánh ⇔ ",
        _msub("p", "any", True),
        "≥1−conf",
    ],
    note="Công thức (5). Điều kiện mở nhánh áp dụng cho ô giao một phần trước tầng đích, sau khi kiểm tra miền bao và cực trị. Ô nằm trọn trong hộp được giữ theo hình học. p_{any} bằng 0 hoặc 1 ở hai đầu P_{1}. Tại tầng đích chỉ tổng hợp ô nằm trọn.",
    compact=True,
)
body(
    "Ở bước phân cụm `cluster(level)` và dự báo `predict(X)`, một ô tại mức L_{c} được xem là **ô dày** khi có n(c) ≥ min_count, kèm tùy chọn lọc chênh lệch z_{sig}. Giá trị mặc định là `None` vì điểm trong ô con cũng thuộc ô cha. `connectivity = 1` cho phép tối đa 2d ô chung mặt. `connectivity = 2` cho phép cả ô chéo với tối đa k tọa độ khác nhau theo Công thức (6). Điểm ngoài cận, ở ô rỗng hoặc ở ô bị loại khỏi vùng dày nhận nhãn **−1**. Chỉ dòng PAPI đủ điểm được đưa vào `predict()`."
)
equation(
    [
        _msub("z", "sig", True),
        " = ",
        _mfrac(
            ["|", _msub("μ", "con", True), " − ", _msub("μ", "cha", True), "|"],
            [_msub("s", "cha", True), " / ", _mrad([_msub("n", "con", True)])],
        ),
        ",  c ",
        _msub("∼", "k"),
        " c' ⇔ ",
        _msub("‖c − c'‖", "∞"),
        " = 1 ∧ ",
        _msub("‖c − c'‖", "1"),
        " ≤ k,  |",
        _msub("N", "k"),
        "| = ",
        _mnary("∑", "r=1", "k", [_msubsup("C", "d", "r"), _msup("2", "r")]),
    ],
    note="Công thức (6). Trước hết n_{con} phải đạt min_count. Bộ lọc tùy chọn giữ ô nếu có trục với |μ_{con} − μ_{cha}| > z_{min} · s_{cha}/√n_{con}. Mã so trực tiếp hai vế cả khi s_{cha} bằng 0. Số láng giềng nêu cho ô nội miền với k ≤ d.",
    compact=True,
)
project_source("src/sting.py · fit(), _accumulate(), _cell_rect_prob(), query_top_down(), cluster(), _neighbors() và predict().")

h2("2.3. Đóng góp của Nhóm 15 so với STING gốc")
body(
    "Nhóm kế thừa từ Mục 3–5 của Wang, Yang và Muntz [1] cấu trúc lưới thống kê phân cấp, duyệt ô cha trước ô con và ghép các ô liên quan thành vùng. Truy vấn gốc xét mật độ, diện tích và cận tỷ lệ đối tượng thỏa điều kiện tại mức tin cậy đã chọn. Bài báo minh họa không gian hai chiều và đề cập khả năng tổng quát hóa. Nhóm hiện thực cấu trúc đó trong NumPy cho d chiều, sau đó xây dựng luồng phân cụm và gán tỉnh–năm. Bảng 1 nối từng lựa chọn cài đặt với phép kiểm có thể tính lại."
)
bullets([
    ("1. Bảo toàn điểm ở biên trên.", "Sai số làm tròn vài ULP (đơn vị ở chữ số cuối của biểu diễn dấu phẩy động) có thể làm cận ngoài của ô lệch khỏi cận dữ liệu. `_assign()` kẹp chỉ số vào 0…R − 1. `_accumulate()` dùng đúng `bounds_min_` ở ô đầu và `bounds_max_` ở ô cuối. Trong 75 tổ hợp hạt giống và hệ số chia, mỗi truy vấn toàn miền trả đủ 40 điểm, kể cả các điểm ở biên."),
    ("2. Tính xác suất nhỏ mà vẫn giữ đúng nhánh.", "Trong ca kiểm thử kiểm soát, đặt P_{1}\u00a0=\u00a010^{−18} và n\u00a0=\u00a010^{18} ở ô gốc. Tính trực tiếp 1 − (1 − P_{1})^{n} bằng float64 cho 0 do làm tròn. `log1p` và `expm1` cho 0,6321205588285577 trong Công thức (5). Ở confidence\u00a0=\u00a00,95, hàm giữ nhánh vì vượt ngưỡng 0,05 rồi trả hai điểm trong ô lá phù hợp. Mục 5.2 kiểm tra riêng một ca vùng hiếm bị cắt tỉa."),
    ("3. Giảm số ô con và láng giềng phải xét.", "Với f = 4 và d = 8, mỗi cha có 65.536 vị trí ô con khả dĩ. `child_map` chỉ chứa các ô con có điểm. Nếu số ô trong đó nhỏ hơn số cha cần mở nhân với f^{d}, `query_top_down()` gom các ô con theo khóa cha. Ở ô nội miền tám chiều, `_neighbors()` sinh 2 × 8 = 16 láng giềng kề mặt, 16 + 4 × 28 = 128 láng giềng khi đổi tối đa hai trục và 3^{8} − 1 = 6.560 khi cho đổi cả tám trục (Công thức 6)."),
    ("4. Gán ngoài mẫu bằng lưới và nhãn đã cố định.", "`fit()` dựng lưới và tích lũy thống kê. `cluster()` giữ ô có ít nhất 5 điểm tại tầng 16 × 16 rồi dùng DFS nối các ô chung cạnh. `predict()` tra nhãn ô đã học. Lưới chính dùng 808 quan sát đến hết 2023 và gán 61 quan sát năm 2024. Lạng Sơn đi từ ô (13, 9) có 2 điểm, nhãn −1, sang ô (12, 10) có 12 điểm, nhãn 2 (Mục 5.4 và Bảng 20)."),
    ("5. Kiểm tra độ nhạy của bộ lọc con–cha.", "Nhóm cài đặt `significance_z` theo độ lệch trung bình ô con và ô cha (Công thức 6). Vì điểm trong ô con cũng thuộc ô cha, đại lượng này được dùng như một quy tắc sàng lọc. Khi đặt `significance_z = 2,0`, số ô dày giảm từ 56 xuống 47 và tỷ lệ ngoài vùng dày trên tập lịch sử tăng từ 19,6% lên 31,8%. Cấu hình chính giữ `None` để dùng tiêu chí số điểm."),
    ("6. Mở rộng chia ô theo phân vị và tìm cụm trong không gian con.", "`QuantileSTING` học hạng giữa và có hai cách đặt ngưỡng theo Công thức (8). Với cùng 808 điểm, 256 ô và ngưỡng 10, lưới đều có 1 cụm và phủ 47/61 tỉnh năm 2024. Lưới phân vị có 4 cụm và phủ 33/61. `SubspaceCLIQUE` triển khai nguyên lý Apriori của Agrawal và cộng sự [2]. Bảng 22 tính giao các tập chỉ số và cho thấy ô đủ bốn hình chiếu đạt ngưỡng 41 vẫn bị loại khi số điểm thực là 38."),
])
report_table(
    ["Hạng mục", "Cơ sở từ STING gốc [1]", "Cài đặt hoặc mở rộng của Nhóm 15", "Bằng chứng đối chiếu"],
    [
        ["1. Biên ô", "Ô chữ nhật phân cấp", "Kẹp chỉ số và giữ cận dữ liệu chính xác ở ô đầu, ô cuối", "25 hạt giống × 3 hệ số chia. Cả hai hàm truy vấn giữ đủ 40/40 điểm mỗi lần."],
        ["2. Xác suất cắt nhánh", "Cận tỷ lệ đối tượng thỏa truy vấn để xét ô liên quan", "Xấp xỉ xác suất có ít nhất một điểm và tính qua `log1p`/`expm1`", "Với P_{1} = 10^{−18}, n = 10^{18}, tính trực tiếp cho 0 và tính ổn định cho 0,6321205588285577."],
        ["3. Duyệt ô", "Duyệt con của ô phù hợp và dùng BFS tìm vùng theo lân cận", "Tra cứu ô con có dữ liệu. Sinh láng giềng hợp lệ theo số trục được đổi.", "Hộp lõi thăm 31/152 và 273/1.583 ô, tương ứng tránh thăm 121/152 và 1.310/1.583 ô trên toàn cây."],
        ["4. Quy trình ngoài mẫu", "Tìm vùng theo điều kiện truy vấn về thuộc tính, tỷ lệ, mật độ và diện tích", "Lọc theo số điểm, nối bằng DFS rồi cố định bảng tra nhãn qua `fit`, `cluster`, `predict`.", "808 điểm dựng lưới và 61 điểm gán ngoài mẫu. Lạng Sơn có nhãn −1 → 2 (Mục 5.4)."],
        ["5. Lọc con–cha", "Độ phù hợp của ô với truy vấn vùng", "Khảo sát tùy chọn `significance_z` rồi giữ cấu hình chính ở `None`", "Độ phủ 2024 từ 48/61 (78,7%) xuống 40/61 (65,6%) ở ngưỡng 2,0."],
        ["6. Mở rộng nhiều chiều", "Lưới thống kê phân cấp. CLIQUE là công trình riêng [2].", "Đặt biên bằng hạng giữa và hiện thực Apriori để ghép đơn vị dày.", "Cùng ngưỡng 10, lưới đều có 1 cụm (47/61), phân vị có 4 (33/61). Bảng 22 kiểm đủ bốn hình chiếu CLIQUE."],
    ],
    [2.5, 3.6, 4.9, 5.5],
    "Đối chiếu sáu đóng góp của Nhóm 15 với STING gốc và bằng chứng kiểm chứng",
)
project_source("src/sting.py · _accumulate(), query_top_down(), _neighbors(), _is_dense(). src/high_dim.py · QuantileSTING, SubspaceCLIQUE. tests/test_sting.py · kiểm thử biên, xác suất và láng giềng. results/rigor_regime_and_sting_bench.csv · đo truy vấn và quét significance_z.")

h2("2.4. Ví dụ lưới 3 × 3 và đối chiếu lý thuyết với các họ thuật toán")
body(
    "Bảng 2 minh họa cách STING gom cụm từ ma trận đếm ô lưới 3 × 3 trên 15 điểm giả lập với `min_count = 3` và kết nối kề cạnh (`connectivity = 1`). Hai ô phía trên đạt (4, 3) điểm chung cạnh ngang nối thành Cụm A gồm 7 điểm; hai ô bên phải đạt (4, 3) điểm chung cạnh dọc nối thành Cụm B gồm 7 điểm; riêng ô (1, 0) chỉ có 1 điểm nên bị giữ làm nhiễu **−1**. Mặc dù ô (0, 1) của Cụm A chạm góc chéo ô (1, 2) của Cụm B, kết nối 4 hướng tách bạch hoàn toàn hai cụm này."
)
report_table(
    ["Hàng \\ Cột", "Cột 0", "Cột 1", "Cột 2"],
    [
        ["Hàng 0", "4 (Cụm A)", "3 (Cụm A)", "0"],
        ["Hàng 1", "1 (Nhiễu −1)", "0", "4 (Cụm B)"],
        ["Hàng 2", "0", "0", "3 (Cụm B)"],
    ],
    [3.8, 4.1, 4.1, 4.5],
    "Ví dụ đếm điểm và gom cụm STING trên lưới 3 × 3 (min_count = 3, connectivity = 1)",
)
body(
    "Để định vị ưu nhược điểm của STING trong hệ sinh thái Học máy [9], đồ án đối chứng trực tiếp trên cùng không gian chuẩn hóa với bốn họ thuật toán kinh điển và một thuật toán lưới không gian con (Bảng 3): "
    "**K-Means** (MacQueen, 1967 [4]; Lloyd, 1982 [5]), "
    "**DBSCAN** (Ester và cộng sự, 1996 [3]), "
    "**Phân cụm phân cấp kết tụ Ward** (Ward, 1963 [6]), "
    "**Mô hình hỗn hợp Gauss GMM–EM** chọn số thành phần theo **BIC** (Dempster, Laird & Rubin, 1977 [7]; Schwarz, 1978 [8]), "
    "và thuật toán **CLIQUE** (Agrawal và cộng sự, 1998 [2]) làm cơ sở cho nhánh phân tích nhiều chiều."
)
report_table(
    ["Thuật toán [Nguồn]", "Nguyên lý & độ phức tạp", "Hình dạng & nhiễu", "Bất biến trục & số chiều d"],
    [
        ["STING (Wang, Yang & Muntz, 1997 [1])", "Lưới phân cấp. Bài báo phân tích truy vấn O(K) với lưới đã dựng.", "Nhóm 15 gán −1 cho điểm ngoài hợp các ô dày. Kề cạnh là cấu hình chính.", "Ánh xạ ô bất biến đại số khi đổi thang affine dương trên điểm và cận. R^{d} tăng nhanh theo d."],
        ["CLIQUE (Agrawal et al., 1998 [2])", "Dùng Apriori lọc ứng viên. Chi phí phụ thuộc số ứng viên còn lại ở mỗi chiều.", "Cụm là hợp các ô liên thông trong không gian con. Điểm có thể thuộc nhiều không gian con.", "Nhạy với cách chia ô. Số ứng viên vẫn có thể tăng nhanh khi d tăng."],
        ["K-Means (MacQueen [4], Lloyd [5])", "Phân hoạch theo tâm gần nhất O(N·k·I·d)", "Miền Voronoi lồi. Thuật toán ưu tiên cụm gọn và gán mọi điểm cho một tâm.", "Nhạy tỷ lệ trục Euclid. Cần chọn trước k."],
        ["DBSCAN (Ester et al., 1996 [3])", "Mở rộng từ điểm lõi theo ε-lân cận. Chi phí phụ thuộc phép tìm láng giềng, có thể tới O(N²).", "Tìm cụm hình dạng bất kỳ. Dùng nhãn −1 cho nhiễu.", "Khoảng cách phụ thuộc tỷ lệ trục. Một ngưỡng toàn cục nhạy với mật độ biến thiên."],
        ["Ward Hierarchical (Ward, 1963 [6])", "Mỗi bước gộp chọn cặp làm WCSS tăng ít nhất. Chi phí phụ thuộc hiện thực liên kết.", "Ưu tiên nhóm gọn. Phân hoạch ở mức cắt gán toàn bộ điểm.", "Nhạy tỷ lệ trục và điểm cực trị."],
        ["GMM / EM + BIC (Dempster [7], Schwarz [8])", "EM ước lượng hỗn hợp Gauss. BIC cân bằng log-likelihood và số tham số.", "Thành phần có hiệp phương sai đầy đủ tạo các miền elip và xác suất hậu nghiệm.", "Số tham số hiệp phương sai đầy đủ tăng bậc O(k·d²)."],
    ],
    [3.8, 4.1, 4.1, 4.5],
    "Đối chiếu đặc tính lý thuyết của STING với các họ thuật toán phân cụm trong đồ án",
)
project_source("notebooks/Nhom15_STING_PAPI.ipynb · minh họa lưới 3 × 3. src/sting.py · đối chứng lý thuyết Chương 2.")


# ---------------------------------------------------------------------------
# CHƯƠNG 3. DỮ LIỆU PAPI VÀ QUY TRÌNH TIỀN XỬ LÝ
# ---------------------------------------------------------------------------
h1("CHƯƠNG 3. DỮ LIỆU PAPI VÀ QUY TRÌNH TIỀN XỬ LÝ")

h2("3.1. Nguồn dữ liệu và đối chiếu chéo Mendeley Data")
body(
    f"Bộ dữ liệu chính được hợp nhất từ 14 bảng điểm PAPI cấp tỉnh giai đoạn 2011–2024 do CECODES, VFF-CRT, RTA và UNDP công bố [35, 36] ([Cổng PAPI](https://papi.org.vn/du-lieu-papi/) · [Báo cáo UNDP 2024]({PAPI_2024_REPORT_URL})). Tệp 2011–2019 lưu tỉnh theo hàng và chuyển từ 6 yếu tố (2011–2017) sang 8 yếu tố (từ 2018). Từ 2020, bảng dùng dạng chuyển vị có tiêu đề hai tầng. Sau khi chuẩn hóa khóa về 63 mã hành chính, bảng đạt **882 dòng × 41 cột**, gồm 39 cột số với 8 yếu tố d1–d8 và 29 tiểu chỉ tiêu. Dựng lại từ 14 tệp gốc trong ZIP cho CSV panel và CSV thông tin thang đo trùng từng byte với bản đi kèm."
)
body(
    f"Nhóm ghép khóa tỉnh–năm giữa bảng tự dựng và gói tái lập công bố trên **Mendeley Data** (Le và cộng sự, 2026, CC BY 4.0) [37]. Hai bảng có **756 khóa giao** trong giai đoạn **2011–2022**. Trong tám chỉ số thành phần d1–d8, **{vi_int(mendeley_overlap)} cặp giá trị** có điểm ở cả hai bảng, với sai lệch tuyệt đối lớn nhất **0,0**. Kiểm chứng chéo này có phạm vi là các chỉ số thành phần và các năm giao nhau. Bảng 4 cũng trình bày PCI [38], dân số, GRDP và hộ nghèo [39], ranh giới và cơ sở y tế năm 2020 [40] cùng chỉ số WDI [41]. Các trường đối chiếu được tổng hợp vào bảng 882 × 59 có cờ đánh dấu thiếu."
)
report_table(
    ["Nguồn dữ liệu / Cơ quan công bố", "Phạm vi sử dụng", "Vai trò trong đồ án", "Liên kết nguồn chính thức"],
    [
        ["PAPI — CECODES, VFF-CRT, RTA & UNDP [35, 36]", "63 tỉnh × 14 năm (2011–2024)", "Bảng lõi 882 × 41; biến 4.2, 6.1 và 8 chiều", "https://papi.org.vn/du-lieu-papi/"],
        ["Mendeley Data — Le và cộng sự (2026, CC BY 4.0) [37]", "756 khóa giao (2011–2022)", "Đối chiếu 5.118 ô (max |diff| = 0,0). Tâm địa lý cho Hình 5", "https://doi.org/10.17632/wbk42j9wc8.1"],
        ["PCI — VCCI & USAID [38]", "63 tỉnh (2011–2022 đủ; 2023–2024 Top-30)", "Đối chứng quản trị ngoài mẫu & FDR", "https://pcivietnam.vn/du-lieu-pci"],
        ["NSO / GSO (Bộ Tài chính) [39]", "63 tỉnh (GRDP 2018–2024; Nghèo 2012–2024)", "Đối chứng kinh tế–xã hội dưới CR1", "https://www.nso.gov.vn"],
        ["Open Development Mekong [40]", "Ranh giới 63 tỉnh và điểm cơ sở y tế 2020", "Ma trận kề và bối cảnh y tế", "https://vietnam.opendevelopmentmekong.net"],
        ["World Bank WDI [41]", "Chỉ số vĩ mô Việt Nam 2010–2024", "Bối cảnh cấp quốc gia", "https://data.worldbank.org/country/VN"],
    ],
    [4.4, 3.6, 4.0, 4.5],
    "Tổng hợp các nguồn dữ liệu mở, phạm vi kiểm chứng và liên kết truy cập",
    keep_together=False,
)
project_source("data/raw/papi/PROVENANCE.md · 14 workbook. reports/panel_lock.md · ảnh chụp 882 × 41. reports/crosscheck_mendeley.md · đối chiếu 5.118 giá trị.")

h2("3.2. Kiểm định quy trình tiền xử lý 6 bước và thử nghiệm độ nhạy")
body(
    "Mô-đun tiền xử lý kiểm tra khóa tỉnh–năm, quy đổi mã `0.0` biểu thị thiếu thành `NaN`, đối chiếu đủ 63 dòng mỗi năm, rà soát thang đo giữa các năm, đánh dấu giá trị cực đoan theo z-score và chọn các dòng đủ biến cho từng mô hình. Nhóm quy đổi **109 ô mã 0.0** theo quy ước đối chiếu [37]. Trên 37 cột chỉ tiêu có **4.649/32.634 ô thiếu**. Với cặp chính 4.2 và 6.1, có **869 dòng đủ điểm**, gồm **808** đến hết 2023 và **61** trong năm 2024. Vĩnh Phúc và Tiền Giang là hai dòng thiếu điểm trong bảng năm 2024 [36]."
)
body(
    "Rà soát toàn kỳ đánh dấu **23/37 cột chỉ tiêu** có mức thay đổi trung bình giữa hai năm liền kề vượt 0,25 điểm. Đây là tín hiệu để đối chiếu tài liệu thang đo. Workbook ghi nhận 5.1, 5.3 và 5.4 đổi mức tối đa từ 2,5 lên 3,33 vào năm 2021. Danh sách tám tiểu chỉ tiêu ứng viên được sàng lọc theo quy trình của Mục 4.1. Với quy tắc |z| > 3, có **122 ô** (0,4%) và **7/808 dòng** trên cặp 4.2 × 6.1 được đánh dấu. Các điểm vẫn nằm trong thang khảo sát. Thử nghiệm cắt 7 dòng cho hộp lưới hẹp hơn và tỷ lệ ngoài vùng dày tăng từ **19,6% lên 24,6%**, nên nhóm giữ các quan sát này. Bảng 5 đối chiếu loại dòng thiếu theo biến cần dùng (A), điền trung vị trong fold (B) và kẹp giá trị trong fold (C)."
)
_pre_rows = [
    [
        r["stage"],
        r["test"],
        r["result"].replace("≠", " ≠ ").replace("/", "/\u200b"),
        (
            "Cleaning bỏ bản sao toàn dòng và báo lỗi nếu trùng khóa với nội dung khác. Bước ghép bảng từ chối mọi khóa lặp còn lại."
            if r["stage"].startswith("1. Cleaning — (a)")
            else r["decision"].replace("/", "/\u200b")
        ),
    ]
    for r in preproc_audit_rows
]
_sens_min = min(float(r["delta_vs_A"]) for r in preproc_sens_rows if r["variant"] != "A")
_sens_max = max(float(r["delta_vs_A"]) for r in preproc_sens_rows if r["variant"] != "A")
_pre_rows.append([
    "Độ nhạy biến thể B / C",
    "Ridge, LR, GaussianNB trên cùng CV 2017–2022",
    f"Δ CV vs A trong [{vi(_sens_min)}; {vi(_sens_max)}] (< độ lệch chuẩn fold của A)",
    "Giữ phương án A (dropna đúng từng cặp biến sạch)",
])
report_table(
    ["Giai đoạn kiểm định", "Phép kiểm tra", "Kết quả đo được", "Quyết định áp dụng"],
    _pre_rows,
    [3.0, 3.6, 5.1, 4.8],
    "Kiểm chứng quy trình tiền xử lý 6 bước và thử nghiệm độ nhạy biến thể A / B / C",
    keep_together=False,
)
project_source("results/preprocessing_audit.csv · số đếm. src/preprocessing.py · step_deduplicate. results/preprocessing_sensitivity.csv · A/B/C. data/processed/papi_panel_scale_metadata.csv.")

h2("3.3. Chuẩn hóa theo tập lịch sử và tính bất biến affine của STING")
body(
    "Trong giao thức gán quan sát 2024, trung bình và độ lệch chuẩn mỗi trục lấy từ tập tham chiếu 2011–2023. Công thức (7) chỉ ra rằng khi biến đổi affine dương đồng thời điểm và hai cận, tỷ số khoảng cách từ điểm tới cận dưới trên độ rộng ô giữ nguyên. Nhóm kiểm chứng riêng bằng cách dựng lại lưới 16 × 16 trước và sau z-score trên mẫu mô tả **869 quan sát 2011–2024**. Cả **869/869 điểm (100%)** giữ chỉ số ô và nhãn STING. K-Means k = 2 đổi nhãn **68 điểm** sau khi căn chỉnh mã nhãn, do phép chuẩn hóa thay đổi tỷ lệ khoảng cách giữa hai trục."
)
equation(
    [
        _msub("z", "j"),
        "(",
        _msub("x", "j"),
        ") = ",
        _mfrac([_msub("x", "j"), " − ", _msubsup("μ", "j", "tr", True)], _msubsup("σ", "j", "tr", True)),
        "   ⇒   ",
        _mfrac(
            [_msub("z", "j"), "(", _msub("x", "j"), ") − ", _msub("z", "j"), "(", _msub("l", "j"), ")"],
            [_msub("z", "j"), "(", _msub("u", "j"), ") − ", _msub("z", "j"), "(", _msub("l", "j"), ")"],
        ),
        " = ",
        _mfrac([_msub("x", "j"), " − ", _msub("l", "j")], [_msub("u", "j"), " − ", _msub("l", "j")]),
    ],
    note="Công thức (7). Tỷ số vị trí giữ nguyên với đổi thang affine dương, cận cùng biến đổi và mỗi trục có độ rộng dương. Ô 10 của notebook kiểm tra trên float64 và thu được 869/869 chỉ số ô trùng.",
)
project_source("models/sting_predict_scaler.json · mean, scale và trained_on. notebooks/Nhom15_STING_PAPI.ipynb · kiểm chứng bất biến z-score trên 869 điểm.")


# ---------------------------------------------------------------------------
# CHƯƠNG 4. THIẾT KẾ THỰC NGHIỆM VÀ CÁC NHÁNH MỞ RỘNG
# ---------------------------------------------------------------------------
h1("CHƯƠNG 4. THIẾT KẾ THỰC NGHIỆM VÀ CÁC NHÁNH MỞ RỘNG")

h2("4.1. Chọn cấu hình lưới 2D trước năm đánh giá và chống rò rỉ")
body(
    "**Lý do chọn hai trục.** Cặp 4.2 × 6.1 đặt điểm kiểm soát tham nhũng trong cung ứng dịch vụ công cạnh điểm y tế công lập, theo đánh giá của người dân [35, 36]. Lưới hai chiều giúp đọc ô của từng tỉnh–năm và theo dõi sự dịch chuyển trên từng chỉ tiêu."
)
body(
    "Nhóm sàng lọc tám tiểu chỉ tiêu bằng kiểm tra bước nhảy trung bình đến năm 2020 và thông tin thay đổi thang đo của PAPI. Từ 28 cặp đặc trưng và 8 cấu hình STING, nhóm đánh giá **224 tổ hợp**. Mỗi tổ hợp dựng lưới tới năm 2020 và đo độ phủ trên 2021–2022. Điều kiện lọc là 2–6 cụm, tỷ lệ ngoài vùng dày ≤ 25%, cụm lớn nhất ≤ 85% tổng mẫu huấn luyện và độ phủ kiểm tra ≥ 75%."
)
body(
    "Có **4/224 tổ hợp** qua bộ lọc. Điểm chọn bằng độ phủ trừ 0,50 lần tỷ lệ ngoài vùng dày, trừ 0,15 lần tỷ trọng cụm lớn nhất, trừ 0,02×|k−3| và cộng 0,03 nếu ổn định khi đổi ngưỡng ±1. Cặp **4.2 × 6.1** đứng đầu nhóm qua lọc với **0,6213**, phủ **85,1%** trong 2021–2022 và chưa đạt tiêu chí ổn định ±1. Cấu hình dùng L = 3, f = 4, L_{c} = 2 (**16 × 16 = 256 ô**), ngưỡng 5 và kề 4 hướng. Sau bước chọn, nhóm khớp lại lưới và bộ chuẩn hóa trên **808 điểm tới hết 2023** rồi cố định chúng khi gán quan sát 2024."
)
project_source("models/predict_config.json · selection_protocol và sting. results/predict_config_search.csv · 224 ứng viên. scripts/analysis/predict_demo.py.")

h2("4.2. Thiết kế hai nhánh phân tích đa chiều: QuantileSTING & CLIQUE")
body(
    "Với R = 16 khoảng mỗi trục, lưới tăng từ 256 ô ở 2D lên 4.096 ô ở 3D, 65.536 ô ở 4D và 4.294.967.296 ô ở 8D [2, 9]. Trên 808 điểm với ngưỡng 5, cấu hình 4D có 0 ô dày. Thử nghiệm bỏ qua cấu hình 8D khi số ô lý thuyết vượt mức 10 triệu. **QuantileSTING** học thứ hạng trên dữ liệu tới năm 2023, ánh xạ mỗi trục về [0; 1] và đặt ngưỡng theo mật độ kỳ vọng (Công thức 8). **Subspace CLIQUE** dùng Apriori [2] để ghép các đơn vị đủ điểm từ 1 đến tối đa 6 chiều trong thử nghiệm (Công thức 9). Chế độ thích nghi của CLIQUE đặt biên tại phân vị q_{j,r} = Q_{r/R} của trục j trên tập lịch sử."
)
equation(
    [
        _msub("u", "j"),
        " = ",
        _mfrac([_msub("N", "<"), " + ", _msub("N", "≤")], "2n"),
        " ∈ [0; 1],   ",
        _msub("τ", "eff", True),
        " = ",
        _mrp("max"),
        "(",
        "3, ⌈",
        _msub("λ", "mult", True),
        " · ",
        _mfrac("n", _msup("R", "d")),
        "⌉)",
    ],
    note="Công thức (8). Hai hạng đếm điểm lịch sử nhỏ hơn và nhỏ hơn hoặc bằng x_{j}. Mật độ n/R^{d} là mốc khi các ô đồng xác suất. Ngưỡng này dùng khi có λ_{mult} và chưa đặt min_count. Giá trị min_count đặt trực tiếp được ưu tiên. Khi thiếu cả hai, mã dùng max(1, round(0,02 × n)).",
    compact=True,
)
equation(
    [
        _mrp("dense"),
        "(U) ⇔ |U∩",
        _msub("D", "tr", True),
        "| ≥ ",
        _mrp("max"),
        "(⌈τ",
        _msub("n", "tr", True),
        "⌉, 2),  ",
        _mrp("dense"),
        "(",
        _msub("U", _msub("S", "k")),
        ") ⇒ ∀j∈",
        _msub("S", "k"),
        ": ",
        _mrp("dense"),
        "(",
        _msub("π", "−j", True),
        "(",
        _msub("U", _msub("S", "k")),
        "))",
    ],
    note="Công thức (9). Ngưỡng tỷ trọng mặc định khi chưa chỉ định min_points và tính chất Apriori. Mọi hình chiếu k − 1 chiều của một đơn vị dày k chiều đều phải đạt ngưỡng [2].",
    compact=True,
)
project_source("src/high_dim.py · QuantileWarper, QuantileSTING, SubspaceCLIQUE. scripts/analysis/high_dim_sting.py.")

h2("4.3. Thiết kế đối chứng hình học, dự báo 2024 và suy luận bảng")
body(
    "Các phương pháp được khớp trên 808 quan sát. Bảng 6 so sánh **Silhouette trên cùng 631 quan sát** mà cả STING và DBSCAN đều đưa vào cụm. Davies–Bouldin [11] và Calinski–Harabasz [12] trong CSV tính trên tập điểm được từng phương pháp gán cụm. Nhóm dùng ARI [13] để so mức đồng thuận giữa các phân hoạch và **200 lượt lấy mẫu có hoàn lại theo tỉnh** (bootstrap) để đo độ ổn định. Mỗi lượt giữ nguyên các năm đi kèm tỉnh được lấy mẫu. Công thức (10)–(12) trình bày các tiêu chí sử dụng."
)
equation(
    [
        _mrp("WCSS"),
        " = ",
        _mnary("∑", "k=1", "K", _mnary("∑", ["x∈", _msub("C", "k")], None, _msup(_mdelim(["x − ", _msub("μ", "k")], "‖", "‖"), "2"))),
        ",     ",
        _mrp("BIC"),
        " = p ",
        _mrp("ln"),
        " n − 2 ",
        _mrp("ln"),
        " ",
        _mrp("L̂"),
    ],
    note="Công thức (10). K-Means giảm WCSS qua bước gán và cập nhật tâm. Ward chọn cặp có ΔWCSS nhỏ nhất ở từng lần gộp [4, 5, 6]. Với BIC, p là số tham số và L̂ là likelihood tại ước lượng của mô hình. BIC chỉ so trên cùng mẫu và cách biểu diễn [7, 8].",
    compact=True,
)
equation(
    [
        "s(i) = ",
        _mfrac(["b(i) − a(i)"], [_mrp("max"), "(a(i), b(i))"]),
        ",   ",
        _mrp("DB"),
        " = ",
        _mfrac("1", "K"),
        _mnary("∑", "i=1", "K", [
            _msub(_mrp("max"), "j≠i"),
            _mfrac([_msub("σ", "i"), " + ", _msub("σ", "j")], [_mdelim([_msub("c", "i"), " − ", _msub("c", "j")], "‖", "‖")]),
        ]),
        ",   ",
        _mrp("CH"),
        " = ",
        _mfrac([_mrp("tr"), "(", _msub("B", "K"), ")/(K − 1)"], [_mrp("tr"), "(", _msub("W", "K"), ")/(n − K)"]),
    ],
    note="Công thức (11). a(i) là khoảng cách trung bình cùng cụm, b(i) là khoảng cách trung bình nhỏ nhất đến một cụm khác. DB dùng σ_{i} là khoảng cách trung bình đến tâm. CH dùng ma trận tán xạ giữa và trong cụm [10–12]. Các điểm thuộc cụm một phần tử có Silhouette bằng 0 trong scikit-learn.",
    compact=True,
)
equation(
    [
        _mrp("ARI"),
        " = ",
        _mfrac([_mrp("RI"), " − ", _mrp("E[RI]")], [_mrp("max"), "(", _mrp("RI"), ") − ", _mrp("E[RI]")]),
        ",     ",
        _mrp("Macro‑F1"),
        " = ",
        _mfrac([_msub("F1", "0", True), " + ", _msub("F1", "1", True)], "2"),
    ],
    note="Công thức (12). ARI hiệu chỉnh đồng thuận theo cơ hội [13]. Macro-F1 lấy trung bình số học của F1 hai lớp. F1 của mỗi lớp là trung bình điều hòa của precision và recall [16, 17].",
    compact=True,
)
body(
    "Ở nhánh học có giám sát [17], dự báo năm 2024 dùng 8 đặc trưng năm t. `Expanding-origin CV` chạy đến năm gốc 2022, tương ứng năm đích 2023 [22]. Nhóm báo **MAE**, **RMSE** và khoảng **Conformal 90%** [20, 21] hiệu chuẩn từ các phần dư ngoài fold này. Đối chứng PCI, GRDP và hộ nghèo [38, 39] dùng phép chiếu **FWL (Year-FE và TWFE)** [23, 24], sai số chuẩn **Liang–Zeger CR1** [25], **Wild Cluster Bootstrap (B = 1.999)** [26] và hiệu chỉnh **Holm / BH / BY** [27, 28, 29]."
)
project_source("scripts/common/papi_forecast.py · _temporal_validation(). scripts/supervised/predict_supervised.py · scripts/analysis/panel_inference.py.")


# ---------------------------------------------------------------------------
# CHƯƠNG 5. KẾT QUẢ PHÂN CỤM STING VÀ MỞ RỘNG ĐA CHIỀU
# ---------------------------------------------------------------------------
h1("CHƯƠNG 5. KẾT QUẢ PHÂN CỤM STING VÀ MỞ RỘNG ĐA CHIỀU")

h2("5.1. Kiểm chứng thuật toán trên dữ liệu giả lập và mẫu đơn năm")
body(
    "Hình 1 trình bày kết quả thử nghiệm cài đặt STING trên 240 điểm sinh ngẫu nhiên từ hai cụm phân phối chuẩn tách biệt: thuật toán khôi phục đúng **2 cụm** dày, giữ lại **6/240 điểm nhiễu (2,5%)** ở rìa phân bố và đạt độ đồng thuận **ARI = 0,950** so với nhãn tham chiếu thực. Bên cạnh đó, phép kiểm thử bất biến chuẩn hóa và kiểm chứng đơn vị khẳng định không có sai số mất điểm tại biên trên của lưới khi truy vấn toàn miền. Khi đặt hai cấu hình khác nhau lên riêng mẫu PAPI năm 2023 (Hình 2), thay đổi đồng thời độ phân giải lưới và `min_count` làm thay đổi ranh giới các vùng liên thông và tỷ lệ điểm cô lập."
)
figure("00_synthetic_sting.png", "Kiểm chứng STING trên 240 điểm giả lập hai cụm Gauss (ARI = 0,950; nhiễu 2,5%)", 12.5)
figure("sting_first_real.png", "Hai cấu hình trên cùng 61 điểm PAPI 2023. Lưới 3 × 3, ngưỡng 5 cho 1 cụm (55 điểm) và 6 điểm ngoài vùng dày. Lưới 9 × 9, ngưỡng 2 cho 3 cụm (34, 6, 2 điểm) và 19 điểm ngoài vùng dày", 15.0)
body(
    f"Với lưới khớp trên **{n_hist} quan sát 2011–2023**, STING gán **{historical[2]} điểm** vào Cụm 2, **{historical[1]} điểm** vào Cụm 1, **{historical[0]} điểm** vào Cụm 0 và **{historical[-1]} điểm ({vi_pct(historical[-1] / n_hist)})** ra ngoài vùng dày. Cụm 2 chiếm **{historical[2]}/{n_hist_clustered} ({vi_pct(historical[2] / n_hist_clustered)})** trong số điểm đã vào cụm. Hai cụm nhỏ chỉ có điểm trong các năm 2011–2018."
)
body(
    "Khi dựng lưới riêng từng năm theo cấu hình 3 × 3, ngưỡng 3, cả **14/14 năm** (60–63 tỉnh/năm) có một cụm dày và tỷ lệ ngoài vùng dày từ 0% đến 6,7%. Đây là kết quả của cấu hình đơn năm đã thử. Nhóm dùng lưới lịch sử 16 × 16 để mô tả chi tiết hơn và theo dõi các điểm qua từng năm trên một hệ tọa độ chung."
)
project_source("results/predict_all_years.csv · split=train, đếm pred_cluster. results/predict_summary.md · results/per_year.csv.")

h2("5.2. Đối chứng trên cùng mẫu giao, Ward/GMM, Bootstrap 200 và chuyên sâu 2D")
_b631 = {
    r["method"]: r
    for r in unsup_rows
    if r["section"] == "common_sample_silhouette" and r["dataset"] == "2011-2023 (n=808)"
}
_boot = {
    r["method"]: r
    for r in unsup_rows
    if r["section"] == "province_bootstrap_200"
}
_gmm = {r["method"]: r for r in unsup_rows if r["section"] == "gmm_808"}
_s2d_gs = next(r for r in s2d_rows if r["section"] == "grid_shift_summary" and r["subgroup"] == "15_shifted_origins")
_s2d_c2 = next(r for r in s2d_rows if r["section"] == "connectivity_mc_sweep" and r["param_or_model"] == "mc=5, conn=2 (8-huong)")
_s2d_mahal = next(r for r in s2d_rows if r["section"] == "joint_2d_conformal_90" and r["param_or_model"].startswith("Mahalanobis"))
_s2d_bonf = next(r for r in s2d_rows if r["section"] == "joint_2d_conformal_90" and r["param_or_model"].startswith("Bonferroni"))
_td_p95 = next(r for r in sting_bench_rows if r["section"] == "query_top_down_papi" and r["regime_or_box"] == "tight_core" and r["window_or_param"] == "conf=0.95")
_td_64 = next(r for r in sting_bench_rows if r["section"] == "query_top_down_64x64" and r["regime_or_box"] == "tight_core" and r["window_or_param"] == "conf=0.95")

body(
    f"Bảng 6 đối chiếu tám cấu hình thuộc năm họ thuật toán trên **631 quan sát** thuộc cụm ở cả STING và DBSCAN. Trên mẫu giao, Silhouette [10] của K-Means k = 2 là **{vi(_b631['KMeans (k=2)']['silhouette_common'], 4)}**, so với STING **{vi(_b631['STING (3/4/5/2)']['silhouette_common'], 4)}**, Ward **{vi(_b631['Agglomerative Ward (k=3)']['silhouette_common'], 4)}** và DBSCAN **{vi(_b631['DBSCAN (eps=0.2, min_samples=5)']['silhouette_common'], 4)}**. Trên toàn bộ 808 quan sát, STING và DBSCAN còn dành nhãn riêng cho điểm ngoài cụm. Trong các mô hình hỗn hợp Gauss đã thử, GMM hiệp phương sai đầy đủ k = 2 đạt BIC thấp nhất (**{vi(_gmm['GMM full (k=2)']['bic'], 12)}**). Dòng GMM trong Bảng 6 dùng k = 3 theo cấu hình có điểm Silhouette trên mẫu giao trong CSV."
)
body(
    f"Qua **200 lượt bootstrap theo tỉnh**, tỷ lệ giữ nhãn trung bình của STING là **{vi(_boot['STING (3/4/5/2)']['retention_mean'], 4)}** (ARI trung bình {vi(_boot['STING (3/4/5/2)']['ari_full_vs_sting'], 4)} [13]). Các tỷ lệ ứng với Ward k = 3, DBSCAN, K-Means k = 3 và K-Means k = 2 lần lượt là **{vi(_boot['Agglomerative Ward (k=3)']['retention_mean'], 4)}**, **{vi(_boot['DBSCAN (eps=0.2, min_samples=5)']['retention_mean'], 4)}**, **{vi(_boot['KMeans (k=3)']['retention_mean'], 4)}** và **{vi(_boot['KMeans (k=2)']['retention_mean'], 4)}**. Chỉ số bootstrap so nhãn đã căn chỉnh của từng thuật toán với chính phân hoạch gốc của thuật toán đó."
)
_comp_methods = (
    ("STING (3/4/5/2)", "STING chính thức (3/4/5/2)"),
    ("KMeans (k=2)", "K-Means (k = 2)"),
    ("KMeans (k=3)", "K-Means (k = 3)"),
    ("KMeans (k=4)", "K-Means (k = 4)"),
    ("KMeans (k=5)", "K-Means (k = 5)"),
    ("DBSCAN (eps=0.2, min_samples=5)", "DBSCAN (eps = 0,2, MinPts = 5)"),
    ("Agglomerative Ward (k=3)", "Phân cụm kết tụ Ward (k = 3)"),
    ("GMM full (k=3)", "Hỗn hợp Gauss GMM (k = 3)"),
)
_comp_table_rows = []
for key, label in _comp_methods:
    rec = _b631[key]
    br = _boot.get(key)
    _comp_table_rows.append([
        label,
        rec["k"],
        f"{round(808 * float(rec['noise_ratio']))}/808",
        vi(rec["silhouette_common"], 8),
        vi(rec["ari_full_vs_sting"], 8),
        "—" if br is None else f"{vi(br['retention_mean'], 8)} / {vi(br['ari_full_vs_sting'], 8)}",
    ])
report_table(
    ["Phương pháp đối chứng", "Số cụm", "Số điểm −1 / 808", "Silhouette (631 điểm)", "ARI với STING (808 điểm)", "Bootstrap 200 (giữ nhãn / ARI)"],
    _comp_table_rows,
    [4.6, 1.3, 1.8, 2.2, 2.4, 4.2],
    "Đối chứng trên 631 điểm chung giai đoạn 2011–2023 và độ ổn định Bootstrap 200 lần theo tỉnh",
)
body("Cột Bootstrap có dữ liệu cho năm cấu hình. Dấu — chỉ cấu hình chưa được chạy bootstrap. Mọi phần trăm ngoài cụm có thể kiểm tra trực tiếp từ cột số điểm trên 808.")
body(
    f"**Kiểm tra truy vấn phân cấp.** Với confidence = 0,95, hộp nhỏ trên lưới PAPI 16 × 16 thăm **31/152 ô có dữ liệu**. Hộp nhỏ trên lưới giả lập 64 × 64 (5.000 điểm) thăm **273/1.583 ô**. Tính theo toàn cây, tỷ lệ ô tránh thăm lần lượt là **{vi_pct(_td_p95['noise_or_pruned'])}** và **{vi_pct(_td_64['noise_or_pruned'])}**. Tỷ số thời gian `query_rect()` / `query_top_down()` là **{vi(_td_p95['speedup'], 2)}×** và **{vi(_td_64['speedup'], 2)}×** cho hộp nhỏ, giảm xuống **0,50×** và **0,45×** khi truy vấn toàn miền. Cả 24 cấu hình đo khớp về số điểm và trung bình theo dung sai của phép kiểm."
)
body(
    "**Phép kiểm bổ sung với vùng hiếm.** Dựng lưới ba tầng với f = 2 trên 100 điểm (0; 0), một điểm (0,95; 0,95) và một điểm (1; 1). Hộp [0,75; 1] × [0,75; 1] chứa trọn ô lá có hai điểm. `query_rect()` trả **2**. `query_top_down()` tại confidence = 0,95 trả **0** vì p_{any} ở ô gốc xấp xỉ 1,073×10^{−13}, thấp hơn ngưỡng 0,05. Đặt confidence = 1 thì hàm trả đủ **2**. Cả hai hàm tổng hợp theo ô nằm trọn trong hộp, còn cắt tỉa xác suất có thể bỏ sót cả một ô phù hợp."
)
body(
    f"**Kiểm tra cấu trúc lưới và kết quả hai chiều.** Hình 3 ghi nhận đồng thuận trong/ngoài vùng dày năm 2024 tối thiểu **{vi_pct(_s2d_gs['metric_4'])}** trên 15 pha dịch. Đổi từ kề 4 sang 8 hướng gộp 3 cụm thành 1 (ARI = {vi(_s2d_c2['metric_4'], 4)}) với cùng tỷ lệ ngoài vùng dày 19,6%. Từ 364 cặp phần dư ngoài fold, elip Mahalanobis mức danh nghĩa 90% (Công thức 13) phủ **58/59 tỉnh ({vi_pct(_s2d_mahal['metric_1'])})** năm 2024. Hộp Bonferroni phủ **57/59**. Diện tích elip bằng 0,1178084 so với 0,1539303 của hộp, giảm **23,5%** [20, 21]. So sánh 2011–2013 với 2022–2024 cho thấy **53/63 tỉnh** tăng điểm trung bình trên cả hai trục."
)
equation(
    [
        _msub("E", "1−α"),
        " = {r ∈ ℝ² : ",
        _msup(_mdelim(["r − ", _mrp("μ̂")]), "⊤"),
        _msup("Σ̂", "−1"),
        _mdelim(["r − ", _mrp("μ̂")]),
        " ≤ ",
        _msup(_mdelim([_msubsup("q", "1−α", "Mahal", True)]), "2"),
        "}",
    ],
    note=f"Công thức (13). r là véc-tơ thực tế trừ dự báo. q là phân vị của khoảng cách đã lấy căn, vì vậy dạng toàn phương so với q². Tâm, hiệp phương sai và q dùng 364 cặp phần dư ngoài fold. Tỷ số diện tích elip trên hộp Bonferroni xấp xỉ {vi(_s2d_mahal['metric_3'], 16)} [20, 21].",
)
figure("sting_2d_deep_dive.png", "Phân tích chuyên sâu 2D: dịch pha lưới 16 × 16, liên thông 4/8 hướng, Joint 2D Conformal 90% và quỹ đạo 63 tỉnh", 15.0)
project_source("results/rigor_unsupervised_baselines.csv · common_sample_silhouette & province_bootstrap_200. results/sting_2d_deep_dive.csv · results/rigor_regime_and_sting_bench.csv.")

h2("5.3. Diễn biến chuỗi thời gian và thống kê 63 tỉnh năm 2024")
body(
    "Hình 4 theo dõi 63 tỉnh trên lưới tham chiếu cố định qua 2011–2024. Hình 5 đặt 61 tỉnh đủ điểm năm 2024 tại tâm địa lý của tỉnh và tô màu theo nhãn STING. Các điểm ngoài vùng dày xuất hiện ở nhiều địa phương và mang cả hai kiểu điểm PAPI. Mục 6.2 trình bày kiểm định tự tương quan không gian riêng."
)
figure("evolution.png", "Diễn biến nhãn của 63 tỉnh trên lưới STING tham chiếu 2011–2023. Xám là nhãn −1 ngoài vùng dày, trắng là thiếu điểm", 14.5)
figure("map_2024.png", "Vị trí địa lý của 61 tỉnh có nhãn STING năm 2024 (chú thích các tỉnh ngoài vùng dày)", 11.2)
body(
    f"Trên danh sách **63 tỉnh**, **61 tỉnh** đủ điểm và **2 tỉnh** thiếu dữ liệu (Vĩnh Phúc, Tiền Giang). Trong 61 tỉnh đủ điểm, **48** thuộc Cụm 2 (48/61, 78,7% và 48/63, 76,2%). CSV dùng `grid_status=sparse_cell` chung cho **13 tỉnh** nhãn −1. Tách theo `reference_count` cho **12** tỉnh ở ô có 1–4 điểm lịch sử và Quảng Ninh ở ô có 0 điểm. Từ 48 tỉnh Cụm 2, nhóm tính trung vị 4.2 (**{vi(MED_42_CORE, 16)}**) và mốc dưới 6.1 (**{vi(THRESH_61, 16)}**) theo Công thức (14). Bảng 7 tổng hợp bốn nhóm trên 63 tỉnh."
)
equation(
    [
        _msub("τ", "6.1", True),
        " = ",
        _msubsup("Q", "0,25", "C2", True),
        " − 0,5 · ",
        _msup("IQR", "C2", True),
        ",     ",
        _msub("m", "4.2", True),
        " = ",
        _msup("Med", "C2", True),
        "(4.2)",
    ],
    note="Công thức (14). Hai mốc hậu xử lý mô tả tính từ 48 tỉnh Cụm 2 năm 2024. Dùng các mốc này và điểm gốc để đọc 13 trường hợp ngoài vùng dày. Nhãn STING đã được gán trước bằng lưới tham chiếu.",
)
_group_rows = []
for raw_key, display_lbl in GROUP_LABELS.items():
    members = [r for r in stakeholders if r["action_group"] == raw_key]
    med_vals = []
    for col in ("sd_4_2", "sd_6_1"):
        vals = [float(r[col]) for r in members if r[col]]
        med_vals.append(vi(median(vals), 8) if vals else "—")
    _group_rows.append([display_lbl, str(len(members)), vi_pct(len(members) / len(stakeholders), 4), *med_vals])
report_table(
    ["Nhóm mô tả trên 63 tỉnh năm 2024", "Số tỉnh", "Tỷ lệ / 63", "Trung vị 4.2", "Trung vị 6.1"],
    _group_rows,
    [7.1, 1.5, 2.3, 2.8, 2.8],
    "Thống kê mô tả bốn nhóm trên toàn bộ 63 tỉnh năm 2024",
)
_high_24_42, _low_24_42 = (
    [float(r["sd_4_2"]) for r in stakeholders if r["action_group"] == key and r["sd_4_2"]]
    for key in ("Biên bứt phá vượt chuẩn", "Ưu tiên cải thiện Y tế 6.1")
)
_med_high_24_42, _med_low_24_42 = median(_high_24_42), median(_low_24_42)
_low_health_at_core_42 = sum(x >= MED_42_CORE for x in _low_24_42)
body(
    f"**So sánh điểm 4.2.** Trung vị điểm kiểm soát tham nhũng trong cung ứng dịch vụ công của **{len(core_24_42)} tỉnh Cụm 2** là **{vi(MED_42_CORE, 16)}**. "
    f"Ở **{len(_high_24_42)} tỉnh ngoài vùng dày phía điểm 4.2 cao**, trung vị là **{vi(_med_high_24_42, 16)}**, cao hơn Cụm 2 **{vi(_med_high_24_42 - MED_42_CORE, 16)} điểm**. "
    f"Ở **{len(_low_24_42)} tỉnh ngoài vùng dày có 6.1 dưới mốc**, trung vị 4.2 là **{vi(_med_low_24_42, 16)}**, cao hơn Cụm 2 **{vi(_med_low_24_42 - MED_42_CORE, 16)} điểm**. "
    f"Trong nhóm có 6.1 dưới mốc này, **{_low_health_at_core_42}/{len(_low_24_42)} tỉnh** có 4.2 từ trung vị Cụm 2 trở lên."
).paragraph_format.keep_together = True
_outside_24_61 = [float(r["sd_6_1"]) for r in stakeholders if r["cluster"] == "-1.0" and r["sd_6_1"]]
_n_core_24, _n_outside_24 = len(core_24_61), len(_outside_24_61)
_low_core_24 = sum(x < THRESH_61 for x in core_24_61)
_low_outside_24 = sum(x < THRESH_61 for x in _outside_24_61)
body(
    f"**So sánh điểm y tế công lập.** Trên {_n_core_24 + _n_outside_24} tỉnh đủ điểm năm 2024, trung vị 6.1 lần lượt là **{vi(MED_61_CORE, 16)}** ở Cụm 2 "
    f"và **{vi(median(_outside_24_61), 16)}** ở toàn bộ nhóm ngoài vùng dày. Theo mốc ở Công thức (14), tỷ lệ dưới mốc lần lượt là "
    f"**{_low_core_24}/{_n_core_24} ({vi_pct(_low_core_24 / _n_core_24, 4)})** và **{_low_outside_24}/{_n_outside_24} ({vi_pct(_low_outside_24 / _n_outside_24, 4)})**. "
    f"Trong **{_low_core_24 + _low_outside_24} tỉnh** dưới mốc, **{_low_core_24} tỉnh** thuộc Cụm 2. Nhóm đề xuất đối chiếu hồ sơ y tế ở cả hai nhóm."
).paragraph_format.keep_together = True
body(
    "Nhóm 5 tỉnh 6.1 dưới mốc gồm Hà Nội, Cần Thơ, Gia Lai, Long An và Bình Dương, với điểm y tế công lập trong khoảng **1,686–1,808**. Trong Cụm 2, **7 tỉnh có 6.1 dưới mốc 1,8791** gồm TP. Hồ Chí Minh, Đồng Nai, Lâm Đồng, Bình Phước, Hải Phòng, Điện Biên và Trà Vinh. **5 tỉnh giữ nhãn Cụm 2 cả 14 năm** là Phú Thọ, Đà Nẵng, Bình Định, Ninh Thuận và Vĩnh Long. Tần suất giữ nhãn đo việc nằm trong cùng vùng lưới qua các năm."
)
body(
    "**Ý nghĩa sau phân cụm.** Cụm 2 gồm các tỉnh có cặp điểm 4.2 và 6.1 nằm trong vùng dày của dữ liệu tham chiếu 2011–2023. "
    "Hai nhóm ngoài vùng dày có đặc điểm khác nhau trên dữ liệu khảo sát PAPI 2024. Nhóm 8 tỉnh có trung vị 4.2 cao hơn Cụm 2, còn nhóm 5 tỉnh có 6.1 dưới mốc và trung vị 4.2 gần Cụm 2. "
    "Quy tắc mô tả hai nhóm ngoài vùng dày sử dụng các mốc ở Công thức (14). Từ kết quả này, nhóm đề xuất đối chiếu thực hành kiểm soát tham nhũng trong dịch vụ công ở nhóm 4.2 cao và hồ sơ y tế công lập ở các tỉnh có 6.1 dưới mốc, kể cả trong Cụm 2."
)
project_source("results/papi_observed_grid_2024.csv · results/stakeholder_province_summary_2024.csv · scripts/analysis/stakeholder_summary.py.")

h2("5.4. Chuyển trạng thái 2023 → 2024 và truy vết Lạng Sơn")
_l23 = {r["province_code"]: int(r["pred_cluster"]) for r in label_rows if r["year"] == "2023"}
_l24 = {r["province_code"]: int(r["pred_cluster"]) for r in label_rows if r["year"] == "2024"}
_moves = Counter((_l23[k], _l24[k]) for k in _l23.keys() & _l24.keys())
body(
    "Trên **59 tỉnh** đủ điểm cả hai năm, **43/50 tỉnh** thuộc Cụm 2 năm 2023 giữ nhãn. **7 tỉnh** chuyển từ Cụm 2 sang nhãn −1, gồm 5 tỉnh vào nhóm phía điểm 4.2 cao và 2 tỉnh (Gia Lai, Long An) vào nhóm 6.1 dưới mốc rà soát. Trong 9 tỉnh có nhãn −1 năm 2023, **5 tỉnh** vào Cụm 2 và **4 tỉnh** giữ nhãn −1. Bảng 8 dùng lưới tham chiếu cố định. Bình Dương và Quảng Ninh thiếu điểm năm 2023, còn Vĩnh Phúc và Tiền Giang thiếu điểm năm 2024."
)
report_table(
    ["Trạng thái năm 2023", "Cụm 2 (2024)", "Nhãn −1 (2024)", "Tổng (59 tỉnh)"],
    [
        ["Thuộc Cụm 2 (2023)", _moves[(2, 2)], _moves[(2, -1)], _moves[(2, 2)] + _moves[(2, -1)]],
        ["Ngoài vùng dày −1 (2023)", _moves[(-1, 2)], _moves[(-1, -1)], _moves[(-1, 2)] + _moves[(-1, -1)]],
        ["Tổng cộng", _moves[(2, 2)] + _moves[(-1, 2)], _moves[(2, -1)] + _moves[(-1, -1)], sum(_moves.values())],
    ],
    [5.3, 3.8, 3.8, 3.6],
    "Ma trận chuyển trạng thái cụm STING 2023 → 2024 trên 59 tỉnh đủ hai năm",
)
body(
    f"**Tính lại ô của Lạng Sơn (mã 20).** Đánh số ô từ 0 đến 15. Lấy điểm trừ cận dưới rồi chia cho bề rộng ô (Công thức 2), sau đó lấy phần nguyên dưới. Công thức (7) cho phép tính trên thang điểm gốc. Trục 4.2 có cận dưới **{vi(ls_lower[0], 12)}**, bước ô **{vi(ls_step[0], 12)}**. Trục 6.1 có cận dưới **{vi(ls_lower[1], 12)}**, bước ô **{vi(ls_step[1], 12)}**."
)
body(
    f"**Năm 2023.** Điểm gốc **{ls_points[2023][0]} và {ls_points[2023][1]}** cho vị trí tương đối **{vi(ls_position23[0], 8)} và {vi(ls_position23[1], 8)}**. Lấy phần nguyên dưới được ô **(13, 9)**. Ô có **2 quan sát** trong 808 điểm tham chiếu, dưới ngưỡng 5, nên nhãn là **{vi(ls_obs23['pred_cluster'], 0)}**."
)
body(
    f"**Năm 2024.** Điểm gốc **{ls_points[2024][0]} và {ls_points[2024][1]}** cho vị trí tương đối **{vi(ls_position24[0], 8)} và {vi(ls_position24[1], 8)}**, tức ô **{ls_obs24['grid_cell']}**. Ô có **{ls_obs24['reference_count']} quan sát** tham chiếu và thuộc thành phần liên thông mang nhãn **Cụm 2**. Điểm 4.2 giảm {vi(ls23_42 - ls24_42, 8)} và điểm 6.1 tăng {vi(ls24_61 - ls23_61, 8)}."
)
body(
    "Trên lưới mô tả gộp **869 quan sát 2011–2024** trong notebook, ô (12, 10) có **17 quan sát**, gồm 12 của giai đoạn 2011–2023 và 5 của năm 2024. Khi gán nhãn năm 2024, số đếm dùng trong quyết định vẫn là **12 trên lưới tham chiếu**. Đây là phép định vị từ hai điểm đã quan sát."
)
project_source("data/processed/papi_panel_v1_LOCKED.csv · province_code=20. results/predict_all_years.csv · results/papi_observed_grid_2024.csv. Notebook phân tích, Mục 4, ô mã 12/25.")

h2("5.5. Độ bền số chiều và kết quả QuantileSTING / Subspace CLIQUE")
_hd_by = {r["method"]: r for r in high_dim_rows}
_hd_2d = _hd_by["2D Uniform (4.2, 6.1) L=3 f=4 lv=2 mc=5 (chính thức)"]
_hd_2dq = _hd_by["2D Quantile (4.2, 6.1) L=3 f=4 lv=2 mc=5"]
_hd_d2 = _hd_by["Thang thưa d=2 (f=4 lv=2 mc=5 (res=16))"]
_hd_d3 = _hd_by["Thang thưa d=3 (f=4 lv=2 mc=5 (res=16))"]
_hd_d4 = _hd_by["Thang thưa d=4 (f=4 lv=2 mc=5 (res=16))"]
_hd_q8d = _hd_by["8D d1..d8 Quantile L=3 f=2 lv=1 mc=4"]
_hd_q7 = _hd_by["8D Quantile L=3 f=2 lv=1 mc=7 (2.2x exp)"]
_hd_u10 = _hd_by["8D Uniform L=3 f=2 lv=1 mc=10 (global 8 sd_*)"]
_hd_q10 = _hd_by["8D Quantile L=3 f=2 lv=1 mc=10 (3.2x exp)"]
_hd_cq4 = _hd_by["CLIQUE Quantile 4D (4.1..4.3, 6.3) tau=0.05"]
body(
    f"**Độ thưa khi thêm chiều.** Với 16 ô trên mỗi trục và ngưỡng 5, tỷ lệ ngoài vùng dày từ **{vi_pct(_hd_d2['noise_ratio'])}** trên cặp sàng lọc ở 2D (cặp chính 4.2 × 6.1 là **{vi_pct(_hd_2d['noise_ratio'])}**) tăng lên **{vi_pct(_hd_d3['noise_ratio'])}** ở 3D và **{vi_pct(_hd_d4['noise_ratio'])}** ở 4D với 65.536 ô. Bảng 9 và Hình 6 trình bày độ thưa cùng các đối chứng thay đổi cách chia ô."
)
body(
    f"**Ảnh hưởng của cách chia ô khi giữ cùng ngưỡng.** Trên tám tiểu chỉ tiêu, lưới có 2^{{8}} = 256 ô. Với cùng `mc = 10`, lưới đều cho **{_hd_u10['n_clusters']} cụm**, phủ **580/808 ({vi_pct(_hd_u10['coverage_train'])})** mẫu lịch sử và **47/61 ({vi_pct(_hd_u10['holdout_2024_cov'])})** mẫu 2024. QuantileSTING cho **{_hd_q10['n_clusters']} cụm [168, 166, 12, 10]**, Silhouette **{vi(_hd_q10['silhouette_orig'], 3)}**, phủ **356/808 ({vi_pct(_hd_q10['coverage_train'])})** lịch sử và **33/61 ({vi_pct(_hd_q10['holdout_2024_cov'])})** năm 2024. Hai mẫu số được giữ cố định khi so sánh."
)
body(
    f"**Kiểm tra ngưỡng theo mật độ kỳ vọng.** Với 808/256 = 3,15625 điểm/ô, tích với hệ số 2,2 là 6,94375. Công thức (8) làm tròn lên thành ngưỡng 7. Bốn cụm có **[222, 219, 8, 8]** quan sát, phủ **457/808 ({vi_pct(_hd_q7['coverage_train'])})** lịch sử và **37/61 ({vi_pct(_hd_q7['holdout_2024_cov'])})** năm 2024."
)
body(
    f"**Kiểm tra trên mẫu khác.** Trên 430 điểm d1–d8 gộp 2018–2024, lưới đều ngưỡng 10 có **260/430** điểm ngoài vùng dày và Silhouette **0,297194**. QuantileSTING ngưỡng 4 có **192/430** điểm ngoài vùng dày và Silhouette **{vi(_hd_q8d['silhouette_orig'], 6)}**. Hai cấu hình khác cả cách chia ô và ngưỡng. Lưới đều ngưỡng 2 đưa số này về **47/430** với Silhouette **−0,088657**. Trên tập 808 điểm của cặp 4.2 × 6.1, thay lưới đều bằng lưới phân vị tại cùng ngưỡng 5 tăng tỷ lệ ngoài vùng dày lên **{vi_pct(_hd_2dq['noise_ratio'])}** và tạo **{_hd_2dq['n_clusters']} cụm**, nên nhóm giữ lưới đều 2D làm chuẩn."
)
_hd_pick = (
    ("2D Uniform (4.2, 6.1) L=3 f=4 lv=2 mc=5 (chính thức)", "STING 2D chính thức (16 × 16, đều)"),
    ("2D Quantile (4.2, 6.1) L=3 f=4 lv=2 mc=5", "STING 2D Quantile (kiểm chứng vỡ lõi)"),
    ("Thang thưa d=2 (f=4 lv=2 mc=5 (res=16))", "Thang thưa d = 2 (256 ô, cặp 1.3 × 1.4)"),
    ("Thang thưa d=3 (f=4 lv=2 mc=5 (res=16))", "Thang thưa lưới đều d = 3 (16³ = 4.096 ô)"),
    ("Thang thưa d=4 (f=4 lv=2 mc=5 (res=16))", "Thang thưa lưới đều d = 4 (16⁴ = 65.536 ô)"),
    ("Thang thưa d=5 (f=4 lv=2 mc=5 (res=16))", "Thang thưa lưới đều d = 5 (1.048.576 ô)"),
    ("3D Quantile (1.3, 4.2, 6.1) f=2 lv=2 mc=19", "3D QuantileSTING (1.3, 4.2, 6.1, mc = 19)"),
    ("8D d1..d8 Uniform L=3 f=2 lv=1 mc=10 (robustness gốc)", "8D d1–d8 lưới đều (mc = 10, mẫu gộp 2018–2024)"),
    ("8D d1..d8 Uniform L=3 f=2 lv=1 mc=2 (OFAT robustness)", "8D d1–d8 lưới đều (mc = 2, mẫu gộp 2018–2024)"),
    ("8D d1..d8 Quantile L=3 f=2 lv=1 mc=4", "8D d1–d8 QuantileSTING (mc = 4, mẫu gộp 2018–2024)"),
    ("8D Uniform L=3 f=2 lv=1 mc=10 (global 8 sd_*)", "8D tiểu chỉ tiêu lưới đều (mc = 10, đến 2023)"),
    ("8D Quantile L=3 f=2 lv=1 mc=10 (3.2x exp)", "8D tiểu chỉ tiêu QuantileSTING (mc = 10, đến 2023)"),
    ("8D Quantile L=3 f=2 lv=1 mc=7 (2.2x exp)", "8D tiểu chỉ tiêu QuantileSTING (mc = 7, đến 2023)"),
    ("CLIQUE Uniform 5D (1.3, 4.1..4.4) tau=0.03", "Subspace CLIQUE Uniform 5D (τ = 0,03)"),
    ("CLIQUE Uniform 6D (1.4, 4.1..4.4, 6.3) tau=0.03", "Subspace CLIQUE Uniform 6D (τ = 0,03)"),
    ("CLIQUE Quantile 4D (4.1..4.3, 6.3) tau=0.05", "Subspace CLIQUE Quantile 4D (4.1–4.3, 6.3)"),
    ("CLIQUE Quantile 4D (4.1..4.4) tau=0.05", "Subspace CLIQUE Quantile 4D (4.1–4.4)"),
)
_hd_tbl_rows = []
for raw_k, short_lbl in _hd_pick:
    rec = _hd_by[raw_k]
    sil_s = rec["silhouette_orig"].strip()
    ho_s = rec["holdout_2024_cov"].strip()
    _hd_tbl_rows.append([
        short_lbl,
        vi_int(rec["n_train"]),
        rec["n_clusters"],
        vi_pct(rec["noise_ratio"], 4),
        "—" if not sil_s else vi(sil_s, 6),
        "—" if not ho_s else f"{round(61 * float(ho_s))}/61",
    ])
report_table(
    ["Cấu hình đối chiếu 2D–8D", "Số điểm khớp", "Số cụm", "Tỷ lệ −1", "Silhouette", "Phủ 2024 / 61"],
    _hd_tbl_rows,
    [6.6, 1.9, 1.4, 2.30, 2.15, 2.15],
    "Đối chiếu độ bền số chiều: lưới đều Uniform, QuantileSTING và Subspace CLIQUE",
    keep_together=False,
)
figure("high_dim_sting_analysis.png", "Mở rộng STING đa chiều: thang thưa lưới đều, Subspace CLIQUE, QuantileSTING và đối chiếu PCI khử năm", 15.0)
body(
    f"**Đánh đổi của không gian con.** Subspace CLIQUE chia theo phân vị ở 4D tách hai cụm [57, 45] với Silhouette **{vi(_hd_cq4['silhouette_orig'], 6)}**. Độ phủ là **102/808** trên mẫu lịch sử và **13/61** năm 2024. Chỉ số hình học cao mô tả mức phân tách trong phần mẫu thuộc hai cụm này [2, 9]."
)
body(
    "**Đọc hai mẫu PCI.** Panel D của Hình 6 trừ trung vị PCI từng năm và dùng cả **29 dòng** ghép được từ mẫu PCI Top 30 năm 2023. Hai cụm chính có **218 và 209 điểm** trên hình, tổng 427. Bảng 12 giới hạn ở 2011–2022, thời kỳ PCI có dữ liệu của cả 63 tỉnh. Hai cụm chính còn **411 quan sát giao**. Panel A dừng đường lưới 16 khoảng mỗi trục ở 5D vì các cấu hình 6–8D vượt 10 triệu ô."
)
project_source("results/high_dim_sting.csv · results/high_dim_sting_subspaces.csv · results/robustness.csv.")


# ---------------------------------------------------------------------------
# CHƯƠNG 6. ĐÁNH GIÁ DỰ BÁO, SUY LUẬN BẢNG VÀ GIỚI HẠN
# ---------------------------------------------------------------------------
h1("CHƯƠNG 6. ĐÁNH GIÁ DỰ BÁO, SUY LUẬN BẢNG VÀ GIỚI HẠN")

h2("6.1. Dự báo 2024, 17 cấu hình hồi quy, Conformal 90% và phân loại C3/C1")
body(
    "**Sai số điểm dự báo.** Trên **59 tỉnh** đối chiếu được, Ridge [14] giảm MAE của 4.2 từ **0,0763 xuống 0,0736** và của 6.1 từ **0,0683 xuống 0,0641** so với giữ điểm 2023. Mức giảm tính trước khi làm tròn lần lượt là 0,0026 và 0,0042 điểm. RMSE của 4.2 tăng từ **0,0953 lên 0,0972**, còn RMSE của 6.1 giảm từ **0,0875 xuống 0,0770**. Bảng 10 và Hình 7 trình bày cả sai số và độ lệch trung bình."
)
body(
    "**Nhận diện vùng trên lưới.** Khi chiếu cặp điểm Ridge vào lưới tham chiếu, cả 59 điểm dự báo đều thuộc Cụm 2. Hình 8 cho thấy dự báo nhận diện **0/11 tỉnh** có điểm quan sát ngoài vùng dày (balanced accuracy **0,500**), so với **4/11** khi giữ điểm 2023. Nhóm cũng cộng **364 cặp phần dư ngoài fold** vào dự báo điểm để xếp hạng theo tỷ lệ kịch bản rơi ngoài vùng dày. Điểm xếp hạng đạt **AUC 0,816** trong hồi kiểm 2024. Đây là chỉ số thăm dò theo một năm đánh giá."
)
equation(
    [
        _mrp("β̂"),
        " = ",
        _mrp("arg min"),
        "(",
        _mfrac("1", "2n"),
        _msubsup(_mdelim(["y − Xβ"], "‖", "‖"), "2", "2"),
        " + α[ρ",
        _msub(_mdelim(["β"], "‖", "‖"), "1"),
        " + ",
        _mfrac(["1 − ρ"], "2"),
        _msubsup(_mdelim(["β"], "‖", "‖"), "2", "2"),
        "]),     ",
        _msub("VIF", "j", True),
        " = ",
        _mfrac("1", ["1 − ", _msubsup("R", "j", "2")]),
    ],
    note="Công thức (15). ElasticNet của scikit-learn [15, 17] dùng hệ số 1/(2n) cho sai số bình phương. Ridge [14, 17] dùng tổng bình phương sai số cộng α_{R}‖β‖^{2}. VIF chẩn đoán đa cộng tuyến từ R^{2}_{j} của hồi quy biến j theo các biến còn lại.",
)
_f_scores = {(r["target"], r["method"]): r for r in forecast["scores"]}
_fc_rows = []
for code, name in (("sd_4_2", "4.2 Tham nhũng DV công"), ("sd_6_1", "6.1 Y tế công lập")):
    for m_key, m_lbl, cv_k in (
        ("forecast", "Ridge (chọn theo CV)", forecast["selected_method"][code]),
        ("carry", "Giữ điểm năm 2023", "carry"),
    ):
        sc = _f_scores[(code, m_key)]
        _fc_rows.append([
            name, m_lbl, vi(forecast["cv_mae"][code][cv_k], 9),
            vi(sc["mae"], 9), vi(sc["rmse"], 9), vi(sc["bias"], 9),
        ])
report_table(
    ["Chỉ tiêu đích", "Phương pháp", "MAE CV", "MAE 2024", "RMSE 2024", "Lệch TB (dự báo − thực)"],
    _fc_rows,
    [3.15, 3.0, 2.52, 2.52, 2.52, 2.79],
    "Hồi kiểm dự báo hai chỉ tiêu PAPI năm 2024 trên cùng 59 tỉnh",
)
figure("papi_forecast_values.png", "Đối chiếu điểm dự báo Ridge và quan sát thực tế 4.2 & 6.1 năm 2024 (n = 59)", 14.8)
figure("papi_forecast_grid.png", "Vị trí điểm dự báo Ridge và điểm quan sát năm 2024 trên cùng lưới STING 16 × 16", 14.8)

_reg_m = {r["item"]: r for r in reg_deep_rows if r["section"].startswith("model_")}
_r_rc = next(r for r in reg_inf_rows if r["section"] == "paired_oof_inference" and r["comparison"].startswith("Ridge"))
_conf90_count = sum(1 for r in reg_conf_rows if r["covered_conformal_90"].lower() == "true")
_conf90_cov = _conf90_count / len(reg_conf_rows)
_conf90_radius = (float(reg_conf_rows[0]["conformal_hi90"]) - float(reg_conf_rows[0]["conformal_lo90"])) / 2
_hist61_q1, _hist61_q3 = _np.quantile([
    float(r["sd_6_1"]) for r in label_rows if r["split"] == "train" and r["pred_cluster"] == "2"
], [0.25, 0.75])
_conf_fence = _hist61_q1 - 0.5 * (_hist61_q3 - _hist61_q1)
_conf_alerts = {r["province_vi"] for r in reg_conf_rows if r["alert_lo90_below_train_fence"].lower() == "true"}
_conf_below_fence = [r["province_vi"] for r in reg_conf_rows if float(r["actual_2024"]) < _conf_fence]
_conf_low_group = [r["province_vi"] for r in reg_conf_rows if r["actual_low61_2024"].lower() == "true"]
_ncv_rf = next(r for r in ncv_rows if r["section"] == "classification_summary" and r["window_label"] == "2018-2022" and r["model"] == "RF balanced")
_ncv_nb = next(r for r in ncv_rows if r["section"] == "classification_summary" and r["window_label"] == "2018-2022" and r["model"] == "GaussianNB_fixed")
_cal_rf_2024 = {
    r["calibration"]: r for r in cal_rows
    if r["section"] == "main_metrics" and r["regime"] == "holdout_2024" and r["model"] == "RF_bal"
}
_cal_rf_raw = _cal_rf_2024["uncalibrated"]
_cal_rf_pl = _cal_rf_2024["platt"]
_sup_c3 = next(r for r in sup_rows if r["task"] == "classification" and r["model"] == "random forest (balanced)")
_sup_c1 = next(r for r in sup_rows if r["task"] == "classification" and r["model"] == "logistic regression (balanced)")
_cb_gnb = next(r for r in course_sup_rows if r["model"] == "gaussian naive bayes")

body(
    f"**Hồi quy riêng chỉ tiêu 6.1.** Bảng 17 và Hình 9 đối chiếu đầy đủ 17 cấu hình trên 740 cặp lịch sử. Bảng 11 tóm tắt hồi quy bằng R² CV và MAE 2024. Hai dòng phân loại dùng Macro-F1. So với Ridge tám đặc trưng (R² CV = 0,2652), bỏ điểm 6.1 ở năm gốc đưa R² CV về **{vi(_reg_m['Ablation Ridge (7 đặc trưng, bỏ 6.1)']['metric_primary'], 4)}**. Ridge dự báo sai phân Δ6.1 đạt **R² CV = {vi(_reg_m['Mô hình sai phân Δ6.1 = y(t+1)-y(t) (Ridge)']['metric_primary'], 4)}**, cao hơn năm cấu hình phi tuyến đã thử. Kiểm định cặp Ridge tám đặc trưng với mốc giữ điểm trên **366 phần dư ngoài fold** cho p Wilcoxon **{vi(_r_rc['p_wilcoxon'], 5)}** [32] và p CR1 theo 63 tỉnh **{vi_p(_r_rc['p_cr1'])}** [25]. Kiểm định Wilcoxon riêng trên **59 cặp năm 2024** cho p = **0,3937**."
)
body(
    f"**Độ phủ và cảnh báo.** Khoảng 6.1 mức danh nghĩa 90% bao chứa **{_conf90_count}/{len(reg_conf_rows)} quan sát ({vi_pct(_conf90_cov)})** của năm 2024. Có 28 tỉnh với cận dưới thấp hơn mốc lịch sử **{vi(_conf_fence, 10)}**. Quy tắc gặp 4/4 tỉnh thuộc nhóm 2024 ngoài vùng dày, 6.1 thấp, với precision **4/28 (14,3%)**. Mục 6.5.2 đối chiếu hai định nghĩa điểm thấp."
)
equation(
    [
        _msub("Ĉ", "1−α"),
        "(x) = [",
        _mrp("ŷ"),
        "(x) − q, ",
        _mrp("ŷ"),
        "(x) + q],    q = ",
        _msub("e", "(k)"),
        ",    k = ",
        _mrp("min"),
        "(",
        _msub("n", "cal", True),
        ", ⌈(",
        _msub("n", "cal", True),
        " + 1)(1 − α)⌉)",
    ],
    note=f"Công thức (16). e_{{(k)}} là sai số tuyệt đối nhỏ thứ k trong 366 phần dư ngoài fold (năm gốc 2017–2022, đích 2018–2023). Với α = 0,10, k = 331 và q ≈ {vi(_conf90_radius, 15)}. Quy tắc lấy hạng tham khảo split conformal [20, 43]. Nhóm dùng phần dư từ nhiều lần khớp cuốn chiếu rồi khớp lại Ridge đến hết 2023, nên báo độ phủ thực nghiệm và độ nhạy W2/W7.",
    compact=True,
)
figure("regression_diagnostics_deep.png", "Đối chiếu 17 cấu hình hồi quy 6.1, hệ số chuẩn hóa, VIF, phần dư theo quy mô và Conformal 90%", 15.0)
body(
    f"**Phân loại nhãn do lưới tạo.** C3 Random Forest cân bằng lớp [16, 17] đạt Macro-F1 CV **{vi(_sup_c3['value_cv'], 4)}** và Macro-F1 2024 **{vi(_sup_c3['holdout_macro_f1'], 4)}**. Trên cùng 5 fold ngoài (năm gốc 2018–2022), Macro-F1 của Random Forest là **{vi(_ncv_rf['nested_score'], 6)}** khi dùng CV lồng nhau và **{vi(_ncv_rf['non_nested_same_outer'], 6)}** khi chọn siêu tham số trên chính chuỗi fold ngoài (chênh **+{vi(_ncv_rf['selection_optimism'], 6)}**). Gaussian Naive Bayes cố định đạt **{vi(_ncv_nb['nested_score'], 6)}** [22]."
)
body(
    f"Trên **59 tỉnh năm 2024**, quy trình Random Forest cân bằng gốc và quy trình Platt [18, 19] cho ROC-AUC lớp 1 lần lượt **{vi(_cal_rf_raw['roc_auc'], 6)}** và **{vi(_cal_rf_pl['roc_auc'], 6)}**. Brier tăng từ **{vi(_cal_rf_raw['brier'], 6)}** lên **{vi(_cal_rf_pl['brier'], 6)}**, còn ECE tăng từ **{vi(_cal_rf_raw['ece'], 6)}** lên **{vi(_cal_rf_pl['ece'], 6)}**. Trên mẫu này, thứ hạng tốt hơn đi cùng sai lệch xác suất lớn hơn. Nhánh Platt lấy trung bình từ các mô hình đã hiệu chỉnh theo từng fold. Hình 10C chỉ vẽ kết quả của các mô hình gốc."
)
body(
    "**Phạm vi của kiểm định phân loại.** Với mỗi năm gốc t, bộ gán nhãn chỉ dựng lưới tới t rồi đọc điểm quan sát t + 1 để tạo nhãn tham chiếu. Cặp chỉ tiêu và cấu hình lưới được chọn bằng dữ liệu 2021–2022, trùng năm đích của hai fold 2020→2021 và 2021→2022. Do đó CV lồng nhau ở đây đo mức khớp nhãn STING trong điều kiện cấu hình lưới đã chọn. Năm đích 2024 được dành để hồi kiểm."
)
equation(
    [
        _msub("p̂", "Platt", True),
        "(s) = ",
        _mfrac("1", ["1 + ", _mrp("exp"), "(As + B)"]),
        ",     ",
        _mrp("ECE"),
        " = ",
        _mnary("∑", "m=1", "M", [_mfrac(_msub("n", "m"), "n"), _mdelim([_mrp("acc"), "(", _msub("B", "m"), ") − ", _mrp("conf"), "(", _msub("B", "m"), ")"], "|", "|")]),
    ],
    note="Công thức (17). Platt [18, 19] khớp A và B của sigmoid. ECE dùng 10 khoảng có độ rộng bằng nhau trên [0; 1]. acc(B_{m}) là tỷ lệ thuộc lớp 1, conf(B_{m}) là xác suất lớp 1 trung bình trong khoảng m. Khoảng rỗng có trọng số bằng 0 (Hình 10B).",
    compact=True,
)
_exp_rows = [
    ["Hồi quy 6.1 · AR(1) OLS (chỉ biến 6.1)", "740 cặp", vi(_reg_m["AR(1) OLS (chỉ 6.1)"]["metric_primary"], 4), vi(_reg_m["AR(1) OLS (chỉ 6.1)"]["holdout_mae"], 4), "Dùng riêng điểm 6.1 của năm trước"],
    ["Hồi quy 6.1 · Sai phân Δ6.1 (Ridge)", "740 cặp", vi(_reg_m["Mô hình sai phân Δ6.1 = y(t+1)-y(t) (Ridge)"]["metric_primary"], 4), vi(_reg_m["Mô hình sai phân Δ6.1 = y(t+1)-y(t) (Ridge)"]["holdout_mae"], 4), "R² CV cao nhất trong 17 cấu hình"],
    ["Hồi quy 6.1 · Ridge 8 đặc trưng", "740 cặp", vi(_reg_m["Ridge (8 đặc trưng, chính thức)"]["metric_primary"], 4), vi(_reg_m["Ridge (8 đặc trưng, chính thức)"]["holdout_mae"], 4), f"MAE thấp hơn mốc giữ điểm trên OOF (p CR1 = {vi_p(_r_rc['p_cr1'])})"],
    ["Hồi quy 6.1 · Ablation bỏ 6.1 (7F)", "740 cặp", vi(_reg_m["Ablation Ridge (7 đặc trưng, bỏ 6.1)"]["metric_primary"], 4), vi(_reg_m["Ablation Ridge (7 đặc trưng, bỏ 6.1)"]["holdout_mae"], 4), "R² CV giảm khi bỏ 6.1 năm gốc"],
    ["Khoảng Conformal 90% · Ridge 6.1", "366 phần dư OOF", f"q ≈ {vi(_conf90_radius, 8)}", f"{_conf90_count}/{len(reg_conf_rows)} được phủ", f"{len(_conf_alerts.intersection(_conf_low_group))}/{len(_conf_alerts)} ca báo thuộc nhóm ngoài vùng dày có 6.1 thấp trong năm 2024"],
    ["Phân loại · C3 Random Forest (bal.)", "738 cặp", f"CV F1 {vi(_sup_c3['value_cv'], 4)}", f"F1 {vi(_sup_c3['holdout_macro_f1'], 4)}", f"Nested {vi(_ncv_rf['nested_score'], 4)} | Platt AUC {vi(_cal_rf_pl['roc_auc'], 4)}"],
    ["Phân loại · C1 Logistic (bal.) / GNB", "738 cặp", f"C1 {vi(_sup_c1['value_cv'], 4)} / NB {vi(_cb_gnb['value_cv'], 4)}", f"C1 {vi(_sup_c1['holdout_macro_f1'], 4)}", f"GNB cố định, 5 fold ngoài 2018–2022: {vi(_ncv_nb['nested_score'], 4)} (Δ=0)"],
]
report_table(
    ["Mô hình / Thực nghiệm mở rộng", "Phạm vi", "Chỉ số CV", "Đánh giá 2024", "Kết luận kiểm toán (Exp A–C)"],
    _exp_rows,
    [4.7, 1.7, 2.68, 2.32, 5.1],
    "Tổng hợp cơ chế hồi quy 6.1, Conformal 90%, phân loại C3/C1 và Nested CV",
    keep_together=False,
)
figure("rigor_calibration_and_nested_cv.png", "Nested Temporal CV và hiệu chỉnh Platt/Isotonic. Panel C dùng xác suất gốc để vẽ ROC lớp 1 và ghi AP lớp 0. Panel D so ngưỡng lịch sử với ngưỡng mặc định", 15.0)
project_source("results/papi_forecast_2024.json · results/regression_deep_analysis.csv · results/regression_conformal_2024.csv · results/rigor_nested_cv.csv · results/rigor_classification_calibration.csv.")

h2("6.2. Độ nhạy lưới, suy luận bảng CR1 / TWFE, FDR và Moran's I")
_pi = {r["hypothesis_id"]: r for r in panel_inf_rows}
_pi_2dp = _pi["2d_pci"]
_pi_hd = _pi["hd8_q7_pci"]
_pi_hd_gr = _pi["hd8_q7_grdp"]
_pi_hd_pv = _pi["hd8_q7_poverty"]
_pi_sp_pred = _pi["pred_ridge_2024"]
_pi_sp_res = _pi["residual_ridge_2024"]
_pi_fdr = _pi["subspace_pci"]

body(
    "Thử nghiệm kiểm chứng độ nhạy hình học trên **16 tổ hợp** dịch gốc lưới (mỗi trục dịch **0, 1/4, 1/2 hoặc 3/4 bề rộng ô**, gồm lưới gốc và **15 pha dịch**) của lưới 16 × 16 cho thấy phân cụm lịch sử giữ ARI trung bình **0,6565** (thấp nhất 0,6010) và tỷ lệ đồng thuận nhị phân trong/ngoài vùng dày năm 2024 đạt ít nhất **88,5%**. Vì vậy, khi giải thích ranh giới cho các tỉnh sát vạch ô luôn phải đọc kèm hai điểm gốc thay vì chỉ nhìn nhãn cụm."
)
body(
    "Nhóm đối chiếu PCI 2011–2022 [38], GRDP 2018–2024 và tỷ lệ hộ nghèo 2012–2024 [39], cùng bối cảnh y tế ODM 2020 [40] và WDI [41]. Mann–Whitney [30] và Kruskal–Wallis [31] cung cấp so sánh gộp thô. Để phản ánh chuỗi quan sát lặp theo tỉnh, hồi quy dùng chiếu trực giao Frisch–Waugh–Lovell [23, 24] với hiệu ứng cố định năm hoặc đồng thời tỉnh và năm (Công thức 18), kết hợp sai số chuẩn gộp theo tỉnh CR1 [25] và Wild Cluster Bootstrap với **1.999 lượt** [26]. Trong sáu phép thử chính, tỷ lệ sai số chuẩn CR1 trên sai số chuẩn giả định độc lập nằm trong **1,11–1,92 lần**. Công thức (19) trình bày sai số gộp. Công thức (20) trình bày Moran's I [33]."
)
equation(
    [
        "ỹ = ",
        _msub("M", "D"),
        "y,     g̃ = ",
        _msub("M", "D"),
        "g,     ",
        _msub("M", "D"),
        " = I − D",
        _msup(_mdelim([_msup("D", "⊤"), "D"]), "−1"),
        _msup("D", "⊤"),
    ],
    note="Công thức (18). Phép chiếu Frisch–Waugh–Lovell [23, 24] loại phần giải thích bởi hiệu ứng năm hoặc đồng thời tỉnh và năm. D biểu diễn các hiệu ứng cố định với hạng cột đầy đủ.",
)
equation(
    [
        _msub("V̂", "CR1", True),
        " = ",
        _mfrac("G", "G − 1"),
        "·",
        _mfrac("N − 1", "N − k"),
        "·",
        _msup(_mdelim([_msup("X̃", "⊤"), "X̃"]), "−1"),
        "(",
        _mnary("∑", "g=1", "G", [_msubsup("X̃", "g", "⊤"), _msub("û", "g"), _msubsup("û", "g", "⊤"), _msub("X̃", "g")]),
        ")",
        _msup(_mdelim([_msup("X̃", "⊤"), "X̃"]), "−1"),
    ],
    note="Công thức (19). G đếm tỉnh thực sự tham gia từng phép so sánh. Bảng 12 có G = 63 ở đối chiếu PCI 2D và G = 60 ở GRDP 8D. k là tổng hạng của ma trận hiệu ứng cố định và ma trận biến đã chiếu. Dùng giả nghịch đảo khi thiếu hạng và đối chiếu bằng Wild Cluster Bootstrap 1.999 lượt [25, 26].",
    compact=True,
)
equation(
    [
        "I = ",
        _mfrac("n", _msub("S", "0")),
        "·",
        _mfrac([_msup("z", "⊤"), "Wz"], [_msup("z", "⊤"), "z"]),
        ",     ",
        _msub("S", "0"),
        " = ",
        _mnary("∑", "i", None, _mnary("∑", "j", None, _msub("w", "ij"))),
        ",     ",
        _mrp("E"),
        "[I] = −",
        _mfrac("1", "n − 1"),
    ],
    note="Công thức (20). Moran's I [33]. z là vectơ đã trừ trung bình. Lấy ma trận kề Queen theo các tỉnh có giá trị rồi chuẩn hóa theo hàng thành W. S_{0} là tổng trọng số lân cận. E[I] là kỳ vọng dưới giả thuyết hoán vị ngẫu nhiên.",
)
body(
    f"**Đối chiếu PCI ở nhánh 2D.** Trên 726 quan sát của 63 tỉnh, phép so Cụm 2 với nhãn −1 cho p Mann–Whitney gộp **{vi_p(_pi_2dp['naive_mwu_raw_p'])}**. Khi kiểm soát năm và gộp sai số theo tỉnh, ước lượng chênh lệch là **β = {vi(_pi_2dp['beta_yrfe'], 3)} điểm PCI**, **p CR1 = {vi_p(_pi_2dp['p_cr1_yrfe'])}**. Kiểm định Wald đồng thời bốn nhóm cho **F = {vi(_pi_2dp['joint_wald_f'], 4)}**, **p = {vi_p(_pi_2dp['joint_wald_p'])}**. Hai kiểm định đã hiệu chỉnh chưa cho đủ bằng chứng về chênh lệch ở mức 5%. Bảng 12 và Hình 11 trình bày các kết quả."
)
body(
    f"**Đối chiếu PCI ở nhánh 8D.** Với QuantileSTING ngưỡng 7, hai cụm có 222 và 219 điểm lịch sử qua điều kiện tối thiểu 50 điểm. Ở các năm có PCI, nhóm trừ trung vị PCI từng năm rồi dùng trung vị theo cụm để đặt thứ tự cao–thấp. Phép đối chiếu trên 411 dòng cho **β = +{vi(_pi_hd['beta_yrfe'], 12)} điểm PCI**, p CR1 = **{vi(_pi_hd['p_cr1_yrfe'], 12)}**. Holm trong họ 8D là **{vi(_pi_hd['holm_p_family'], 12)}** [27], trên sáu phép là **{vi(_pi_hd['holm_p_global'], 12)}**. Khi thêm hiệu ứng tỉnh, p TWFE là **{vi(_pi_hd['p_cr1_twfe'], 12)}**. Đây là đối chiếu thăm dò, với chiều cao–thấp được xác định từ chính mẫu PCI."
)
_pi_tbl_keys = ("2d_pci", "2d_grdp", "2d_poverty", "hd8_q7_pci", "hd8_q7_grdp", "hd8_q7_poverty", "hd8_wy_pci", "clq4_pci")
_pi_tbl_rows = []
for hk in _pi_tbl_keys:
    r = _pi[hk]
    hf = r["holm_p_family"].strip()
    hg = (r.get("holm_p_global") or "").strip()
    _pi_tbl_rows.append([
        f"{r['branch']} · {r['outcome']}",
        f"{r['n_obs']} ({r['g_provinces']})",
        vi_p(r["naive_mwu_raw_p"]),
        f"{float(r['beta_yrfe']):+.3f}".replace(".", ",").replace("-", "−"),
        vi(r["p_cr1_yrfe"], 7),
        vi(r["p_cr1_twfe"], 7),
        "—" if not hf else f"{vi_p(hf)} / {vi_p(hg)}",
    ])
report_table(
    ["Nhánh phân cụm · Biến đối chiếu", "n (G)", "p gộp thô", "β Year-FE", "p CR1", "p TWFE", "Holm (nhánh / 6 phép)"],
    _pi_tbl_rows,
    [4.3, 1.65, 1.80, 1.75, 2.12, 2.12, 2.76],
    "Suy luận bảng chuẩn hóa năm (Year-FE CR1), hiệu ứng hai chiều TWFE và hiệu chỉnh Holm–Bonferroni",
    keep_together=False,
)
body(
    f"**Kiểm tra mở rộng.** Hai dòng cuối Bảng 12 là đối chứng thăm dò ngoài họ sáu phép Holm. Dòng CLIQUE 4D có **94 quan sát, 43 tỉnh và 5 năm giao**, với p CR1 **{vi(_pi['clq4_pci']['p_cr1_yrfe'], 16)}** và p TWFE **{vi(_pi['clq4_pci']['p_cr1_twfe'], 16)}**. Sàng lọc Kruskal–Wallis trên 223 bộ đặc trưng sinh **383 phép thử**. Số p dưới 0,05 là **161** trước hiệu chỉnh, **117** theo BH [28], **68** theo BY [29] và **34** theo Holm [27]. Các phép Kruskal–Wallis gộp những dòng lặp theo tỉnh, nên số đếm dùng để tìm ứng viên thăm dò. Trên phần dư Ridge của 59 tỉnh năm 2024, Moran's I cho **I = {vi(_pi_sp_res['beta_yrfe'], 4)}**, **p hoán vị = {vi_p(_pi_sp_res['p_cr1_yrfe'])}** [33]. Phép thử chưa phát hiện tự tương quan không gian ở mức 5% theo ma trận kề đã chọn."
)
figure("panel_inference_diagnostics.png", "Suy luận Year-FE CR1 và TWFE, hiệu chỉnh 383 phép thử trên 223 bộ đặc trưng và kết quả Moran's I. Khoảng ở panel B dùng phân phối t với G − 1 bậc tự do", 15.0)
project_source("results/panel_inference.csv · hypothesis_id=2d_pci, hd8_q7_pci, subspace_pci, pred_ridge_2024, residual_ridge_2024. data/raw/pci/PROVENANCE.md.")

h2("6.3. Kiểm chứng tiền xử lý và phân cụm từ notebook")
body(
    f"Các mục 6.3–6.6 trình bày cách đọc đầu ra của notebook `Nhom15_STING_PAPI.ipynb` ({ana_code_cells} ô mã) và đối chiếu với `Nhom15_TienXuLy_PAPI.ipynb` ({pre_code_cells} ô mã). Ví dụ, ô mã 07/25 là phép phân cụm trên 869 điểm mô tả rồi tái lập lưới tham chiếu 808 điểm. Cùng một câu hỏi có thể cho các mẫu số khác nhau tùy thời điểm khớp lưới và điều kiện có đủ điểm."
)
h3("6.3.1. Độ nhạy khi giữ hoặc thay dữ liệu đầu vào")
body(
    "Ô 04–06/25 và ô 05–09/09 kiểm tra dữ liệu trước khi phân cụm. Hai trục có **22 ô thiếu trên 13 dòng**, còn **869/882 dòng** có đủ cặp điểm. Sau sàng lọc còn 8/37 chỉ tiêu trên mẫu đến năm 2023. Phương sai nhỏ nhất trong tám cột là 0,0193, |r| lớn nhất giữa hai cột là 0,8412, còn Pearson r giữa riêng 4.2 và 6.1 là 0,5006. Bộ chuẩn hóa dùng để gán ngoài mẫu được khớp trên 808 điểm lịch sử. Phép minh họa ở ô 06/25 dùng bộ chuẩn hóa khác, khớp trên 869 điểm toàn kỳ, và cho Lạng Sơn 2024 z = **0,9005** trên trục 4.2 và **0,3737** trên trục 6.1."
)
body(
    "Bảng 13 giữ cùng lưới 16 × 16, ngưỡng 5 và kề 4 hướng trên dữ liệu lịch sử. Một cột ghi số điểm ngoài vùng dày trên đúng mẫu số của từng phương án. Một cột kiểm tra chỉ số ô khi hai phương án dùng cùng 808 điểm."
)
_nb_preprocessing = [
    ("Phương án chọn, z-score", 808, 3, 56, 158, "808/808"),
    ("Loại 7 dòng có |z| > 3", 801, 4, 59, 197, "Mẫu thay đổi"),
    ("Điền trung vị cho 11 dòng thiếu", 819, 3, 56, 160, "Mẫu thay đổi"),
    ("Điểm gốc, thang ban đầu", 808, 3, 56, 158, "808/808"),
    ("Min–Max theo từng trục", 808, 3, 56, 158, "808/808"),
    ("QuantileTransformer, phi tuyến", 808, 24, 62, 403, "9/808"),
]
report_table(
    ["Phương án (2011–2023)", "Số điểm", "Số cụm", "Ô dày", "Ngoài vùng dày", "Trùng chỉ số ô"],
    [[method, n, k, cells, f"{noise}/{n} ({vi_pct(noise / n, 4)})", agreement]
     for method, n, k, cells, noise, agreement in _nb_preprocessing],
    [4.8, 1.6, 1.5, 1.5, 3.9, 3.2],
    "Sáu đối chứng tiền xử lý trên lưới tham chiếu 16 × 16",
)
body(
    "Điểm gốc, z-score và Min–Max giữ cùng **808/808 chỉ số ô** vì cùng thực hiện phép đổi thang affine dương trên điểm và cận. Khi bỏ 7 điểm xa, biên lưới thay đổi, số cụm tăng 3 → 4 và số điểm ngoài vùng dày đổi 158/808 → 197/801. Sau phép biến đổi phân vị phi tuyến, chỉ **9/808** chỉ số ô giữ nguyên và lưới tạo **24 cụm**. Nhóm dựa vào cả độ phủ và ý nghĩa của điểm quan sát khi chọn cách gắn cờ ngoại lai và giữ bộ chuẩn hóa affine."
)
body(
    "Ô 07/09 còn kiểm tra tác động lên học có giám sát. Với các phương án A (đã chọn), B (điền trung vị trong fold) và C (kẹp giá trị trong fold), Ridge đạt R² CV **0,265 / 0,250 / 0,264** trên **740 / 749 / 740** cặp lịch sử tương ứng. Logistic đạt Macro-F1 **0,434 / 0,434 / 0,420**, Gaussian Naive Bayes đạt **0,514 / 0,512 / 0,513** trên **738 / 745 / 738** cặp. Số cặp tăng sau điền giá trị nhưng điểm kiểm định không tăng đồng đều giữa các mô hình."
)
project_source("Notebook phân tích, ô 04–06/25 · notebook tiền xử lý, ô 05–09/09. src/preprocessing.py · run_sting_preprocessing_experiments(). results/preprocessing_sensitivity.csv.")

h3("6.3.2. Hai mẫu đối chứng và ý nghĩa của nhãn −1")
body(
    "Ô 02/25 dùng ma trận đếm 3 × 3 có 15 điểm. Với ngưỡng 3 và kề 4 hướng, bốn ô dày ghép thành hai cụm, mỗi cụm 7 điểm. Ô đơn có 1 điểm mang nhãn −1. Ô 03/25 chuyển sang dữ liệu Gauss có nhãn tạo dữ liệu để kiểm thử. STING tìm hai cụm, đạt ARI **0,950**, có **6/240** điểm nhiễu và truy vấn toàn miền giữ **240/240** điểm. Với PAPI, nhãn gốc theo lưới được xác định từ mật độ các quan sát như trong ví dụ đếm ô."
)
body(
    "Trên mẫu **869 điểm toàn kỳ**, ô 07/25 đếm **56 ô dày**. Cụm 0 có 5 điểm trong 1 ô, Cụm 1 có 16 điểm trong 3 ô, Cụm 2 có 677 điểm trong 52 ô. Trong **171 điểm nhãn −1**, có **162** điểm vẫn thỏa |z| ≤ 3 trên cả hai trục. Khi loại 9 điểm |z| > 3 rồi dựng lại, mẫu còn 860 điểm, tạo 4 cụm và 173 điểm nhãn −1. Đây là bằng chứng rằng nhãn mật độ và cờ ngoại lai theo z-score đo hai thuộc tính khác nhau. Ở ô 08/25, hộp [0; 2,5]² có **348 điểm** khi đếm từng dòng, còn truy vấn cây tổng hợp **322 điểm** thuộc các ô nằm trọn trong hộp. Hộp giao với các ô biên giúp giải thích chênh lệch hai cách đếm."
)
body(
    "Bảng 14 tái hiện bốn cấu hình được trình bày chung ở ô 09/25 và bổ sung bốn dòng từ CSV. Trong 869 điểm toàn kỳ, **680 điểm** thuộc cụm ở cả STING và DBSCAN. Tám cấu hình được chấm thêm trên chính 680 điểm đó. Bảng 6 dùng mẫu lịch sử với **631 điểm giao trong 808 điểm**."
)
_b680 = {
    r["method"]: r
    for r in unsup_rows
    if r["section"] == "common_sample_silhouette" and r["dataset"] == "2011-2024 (n=869)"
}
report_table(
    ["Cấu hình", "Số cụm", "Nhãn −1 / 869", "Silhouette trên mẫu riêng", "Silhouette trên cùng 680 điểm"],
    [
        [label, r["k"], f"{round(869 * float(r['noise_ratio']))}/869",
         vi(r["silhouette_own"], 8), vi(r["silhouette_common"], 8)]
        for key, label in _comp_methods
        for r in (_b680[key],)
    ],
    [4.5, 1.5, 2.5, 3.9, 4.1],
    "Đối chiếu hình học cụm trên 869 điểm toàn kỳ và 680 điểm giao",
)
body(
    "Silhouette của K-Means theo k = 2, 3, 4, 5 lần lượt là **0,4472 / 0,3354 / 0,3649 / 0,3311**. Với k = 2, phương pháp chia 677 điểm của cụm STING lớn thành **482 + 195**. Với k = 3, ba phần có **306 + 303 + 68** điểm. Điểm Silhouette phản ánh hình học theo khoảng cách. Việc chia cụm lớn theo tâm gần nhất khác với việc nối các ô đạt mật độ tối thiểu."
)
body(
    "Ô 10/25 giữ nguyên 869 điểm để đo độ nhạy thang đo. STING có **869/869** chỉ số ô và nhãn trùng. K-Means k = 2 đổi nhóm **68/869** điểm sau khi ghép tên cụm, ARI **0,7103**. DBSCAN với bán kính tương đương ở thang gốc đổi từ 5 cụm và 116 điểm nhiễu sang 6 cụm và 120 điểm nhiễu trên thang chuẩn. Có **8/869** điểm đổi trạng thái, gồm 6 điểm chuyển sang nhiễu và 2 điểm vào cụm."
)
project_source("Notebook phân tích, ô 02–03/25, 07–11/25. results/predict_all_years.csv. results/rigor_unsupervised_baselines.csv.")

h2("6.4. Độ nhạy lưới và khả năng mở rộng số chiều")
body(
    "Ô 11/25 giữ lưới 16 × 16 trên 869 quan sát, đổi ngưỡng 3 → 5 → 8 và thu được **3 → 3 → 1 cụm**, với **85/869 → 171/869 → 271/869** điểm ngoài vùng dày. Khi giữ ngưỡng 5 và đổi lưới 1 × 1 → 4 × 4 → 16 × 16, số ô dày là **1 → 12 → 56**, số cụm là **1 → 1 → 3**. Nếu vẫn giữ 56 ô dày nhưng cho kề chéo, ba vùng nối lại thành một. Bộ lọc con–cha tại 2,0 cho **46 ô dày, 4 cụm và 270/869 điểm −1** trên mẫu toàn kỳ. Chỉ tiêu 47 ô trong Mục 2.3 dùng mẫu lịch sử 808 điểm."
)
body(
    "Ô 12–13/25 cho thấy **14/14 năm** chỉ có một cụm nếu dựng riêng lưới 3 × 3 trên 60–63 điểm mỗi năm. Nhóm dùng lưới chung 16 × 16 khi cần so sánh qua thời gian. Nhờ vậy, kết quả 43 giữ Cụm 2, 7 ra ngoài, 5 vào cụm và 4 giữ −1 ở Bảng 8 được đọc trên cùng một hệ tọa độ. Mục 5.4 chỉ rõ đường đi của Lạng Sơn từ điểm gốc đến số đếm và nhãn."
)
body(
    "Ô 24/25 kiểm tra liệu kết luận có phụ thuộc mốc bắt đầu chia ô hay không. Mỗi trục dịch 0, 1/4, 1/2 hoặc 3/4 bề rộng ô. Bảng 15 giữ ngưỡng, quy tắc kề và cặp chỉ tiêu của lưới tham chiếu. ARI so phân hoạch trên 808 điểm, còn hai cột cuối đo trên đúng 61 quan sát năm 2024."
)
_nb_shift_rows = [r for r in s2d_rows if r["section"] == "grid_shift_2d"]
report_table(
    ["Dịch theo 4.2 và 6.1", "Số cụm", "ARI so với gốc", "Nhãn −1 / 808", "Vào cụm / 61", "Đồng thuận / 61"],
    [[
        r["param_or_model"].replace(", ", " · ").replace(".", ","),
        r["k_or_dense"],
        vi(r["metric_1"], 6),
        f"{round(808 * float(r['metric_3']))}/808",
        f"{round(61 * float(r['metric_2']))}/61",
        f"{round(61 * float(r['metric_4']))}/61",
    ] for r in _nb_shift_rows],
    [3.7, 1.4, 2.7, 2.6, 2.9, 3.2],
    "Kết quả của đủ 16 tổ hợp dịch gốc lưới 16 × 16",
    keep_together=False,
)
body(
    "Trong 15 pha thay đổi, ARI trung bình là **0,656466**, thấp nhất **0,600950**. Số cụm dao động **2–4**. Số tỉnh năm 2024 vào cụm dao động **41–49/61**, số tỉnh đồng thuận trong/ngoài vùng dày luôn từ **54/61** trở lên. Ví dụ, dịch một phần tư ô theo cả hai trục cho ARI 0,600950 nhưng đồng thuận 58/61. Hai chỉ số cùng cho thấy phần ranh giới chia cụm lịch sử nhạy hơn trạng thái nhị phân năm 2024 trong phép thử này."
)
body(
    "Các ô 16/25 và 21/25 kiểm chứng hai đánh đổi nhiều chiều. Trên mẫu mô tả 869 điểm, PCA hai thành phần từ d1–d6 giữ **63,2% phương sai**, cho **1 cụm** với khoảng **6,2%** ngoài vùng dày. Trên mẫu 430 điểm d1–d8, chỉ nâng hệ số chia từ 2 lên 3 ở cùng tầng và ngưỡng 10 làm tỷ lệ ngoài vùng dày từ **60,5% lên 91,9%**. Tăng một tầng chia với hệ số 2 làm **100%** điểm ngoài vùng dày. Đây là hai thay đổi mỗi lần một tham số trên mẫu mô tả gộp."
)
body(
    "Trên tập lịch sử 808 điểm với tám tiểu chỉ tiêu, Bảng 9 đã giữ cố định ngưỡng 10 để xem riêng tác động của cách đặt biên. Lưới đều gom **580/808** vào một cụm, còn ánh xạ hạng giữa cho bốn cụm **168, 166, 12 và 10** với tổng **356/808**. Subspace CLIQUE phân vị 4D chọn 4.1–4.3 và 6.3, có hai cụm **57 và 45** điểm. Silhouette **0,772** đi cùng độ phủ **102/808** trên lịch sử và **13/61** năm 2024. Các lựa chọn tăng chi tiết trong phần có cụm theo những cách khác nhau và làm đổi tỷ lệ điểm được gán."
)
project_source("Notebook phân tích, ô 11–13/25, 16/25, 21/25 và 24/25. results/per_year.csv · results/robustness.csv · results/high_dim_sting.csv · results/sting_2d_deep_dive.csv.")

h2("6.5. Hồi kiểm dự báo, Conformal và phân loại nhãn từ notebook")
h3("6.5.1. Đối chiếu đủ 13 cấu hình cho 4.2 và 17 cấu hình cho 6.1")
body(
    "Ô 14/25 khớp từ lịch sử và dự báo cho 61 tỉnh có đầu vào. Trong số này có 59 tỉnh ghép được với điểm quan sát để tính sai số năm 2024. Nhóm học hai đầu ra 4.2, 6.1 riêng rồi dùng cùng lưới tham chiếu để đọc vùng. Sai số điểm và sai số vùng được chấm riêng. Tại 2024, dự báo Ridge đưa cả 59 điểm vào Cụm 2, nhận diện **0/11** ca ngoài vùng dày. Giữ điểm năm 2023 nhận diện **4/11**, đồng thời báo ngoài vùng dày nhầm cho 5 tỉnh thực tế nằm trong vùng dày."
)
body(
    "Ô 25/25 kiểm tra 13 cấu hình cho 4.2 trên **738 cặp lịch sử**, với sáu fold năm gốc 2017–2022. Bảng 16 giữ cả R² và MAE CV, ba thước đo trên 59 cặp năm 2024, cùng chênh lệch MAE có dấu và p CR1 ngoài fold. R² dùng trung bình tập đánh giá của mỗi fold làm mốc. Trung bình R² CV âm ở cả 13 cấu hình. Δ MAE > 0 nghĩa là sai số cao hơn mốc giữ điểm. p CR1 kiểm tra chênh lệch sai số tuyệt đối ngoài fold so với mốc này [25]."
)
_nb_reg42 = [r for r in s2d_rows if r["section"] == "sd_4_2_regression_deep"]
_nb_reg42_rows = []
for r in _nb_reg42:
    delta = r["note"].partition("oof_delta_mae_vs_carry=")[2].replace(".", ",").replace("-", "−")
    _nb_reg42_rows.append([
        r["param_or_model"], vi(r["metric_1"], 6), vi(r["metric_5"], 6),
        vi(r["metric_2"], 6), vi(r["metric_4"], 6), vi(r["metric_3"], 6),
        f"{delta} / {vi(r['p_value'], 8)}" if delta else "—",
    ])
report_table(
    ["Cấu hình dự báo 4.2", "R² CV", "MAE CV", "MAE 2024", "RMSE 2024", "R² 2024", "Ngoài fold Δ MAE / p CR1"],
    _nb_reg42_rows,
    [4.05, 2.04, 1.85, 1.85, 1.85, 2.04, 2.82],
    "Kết quả của đủ 13 cấu hình hồi quy tiểu chỉ tiêu 4.2",
    keep_together=False,
)
body(
    "Sai phân Ridge có R² CV cao nhất cho 4.2 (**−0,229870**), còn HistGradientBoosting có MAE năm 2024 thấp nhất (**0,069652**) trong 13 cấu hình đã xét. Hai thứ hạng thuộc hai mẫu đánh giá. Riêng Ridge α = 1 dùng trong dự báo hai chỉ tiêu, MAE năm 2024 là **0,0736290353** so với **0,0762728392** khi giữ điểm. Trên phần ngoài fold lịch sử, chênh lệch MAE Ridge trừ giữ điểm lại là **+0,00914** (p CR1 **0,005704**). Kết quả 2024 cần được đọc cùng chiều chênh lệch lịch sử."
)
body(
    "Ô 20/25 dùng **740 cặp lịch sử** cho 6.1 vì đầu ra chỉ cần riêng trục y tế. Bảng 17 giữ cả 17 cấu hình và các chỉ số từ notebook. Với mô hình sai phân, đầu ra là mức thay đổi giữa hai năm, sau đó cộng điểm năm gốc để so với điểm thực năm sau."
)
report_table(
    ["Cấu hình dự báo 6.1", "R² CV", "MAE CV", "MAE 2024", "RMSE 2024", "R² 2024"],
    [[
        r["item"],
        vi(r["metric_primary"], 7),
        vi(r["metric_secondary"], 7),
        vi(r["holdout_mae"], 7),
        vi(r["holdout_rmse"], 7),
        vi(r["holdout_r2"], 7),
    ] for r in reg_deep_rows if r["section"].startswith("model_")],
    [5.55, 2.25, 2.12, 2.12, 2.12, 2.34],
    "Kết quả của đủ 17 cấu hình hồi quy tiểu chỉ tiêu 6.1",
    keep_together=False,
)
body(
    "Riêng 6.1 năm trước đạt **R² CV 0,2679** với AR(1) OLS, so với **0,2652** với Ridge 8 biến. Bỏ 6.1 khỏi Ridge đưa R² CV xuống **−0,2637**, trong khi Ridge dự báo sai phân đạt **0,2732**. VIF của 4.1, 4.2 và 4.3 lần lượt là **4,209, 5,005 và 3,757**. Sau điều chuẩn ElasticNet, hệ số chuẩn hóa của 4.2 giảm từ **0,0092 xuống 0,0046**, còn hệ số của 6.1 đi từ **0,0891 xuống 0,0885**. Hai phép bỏ biến và co hệ số cùng chỉ ra vai trò của 6.1 năm trước trong dự báo."
)
body(
    "Ở kiểm định cặp của ô 23/25, chênh lệch MAE ngoài fold của Ridge 8 biến so với giữ điểm là **−0,004764842** trên **366 cặp của 63 tỉnh**, SE CR1 **0,001469403**, p CR1 **0,001908**, p Wild Cluster Bootstrap **0,0040**. Khoảng bootstrap theo tỉnh là **[−0,007492239; −0,001955871]**. Ridge có MAE thấp hơn ở **4/6 fold**. Kiểm định dấu nhị thức dùng số fold thắng cho p **0,6875**. Hai phép kiểm dùng đơn vị lặp khác nhau, nên cần đọc kèm số tỉnh và số mốc."
)
body(
    "Ô 19/25 bổ sung hồi kiểm với năm gốc **2018–2023** và năm đích **2019–2024**, mỗi mốc chọn mô hình từ lịch sử sẵn có. Dự báo giảm MAE ở **4/6 mốc** cho từng trục. Năm đích 2019, MAE của 4.2 là **0,127941** so với **0,105980** khi giữ điểm. Năm đích 2021, chiều so sánh đổi thành **0,109033** so với **0,127246**. Recall ngoài vùng dày bằng **0** ở các năm đích 2021–2024 trong phép hồi kiểm này. Bằng chứng cuốn chiếu củng cố việc báo sai số điểm và khả năng nhận diện vùng bằng hai chỉ tiêu riêng."
)
project_source("Notebook phân tích, ô 14/25, 19–20/25, 23/25 và 25/25. results/papi_forecast_2024.json · results/sting_2d_deep_dive.csv · results/regression_deep_analysis.csv · results/future_work_backtest.csv · results/rigor_regression_inference_conformal.csv.")

h3("6.5.2. Khoảng một trục, vùng hai trục và điểm xếp hạng")
body(
    "Ô 25/25 dùng **364 cặp** phần dư ngoài fold từ năm đích 2018–2023. Tương quan giữa hai phần dư là **+0,4793**. Hộp từng trục dùng mức danh nghĩa 90% cho mỗi trục, hộp Bonferroni dùng 95% cho mỗi trục. Hộp L∞ lấy sai số chuẩn hóa lớn nhất của hai trục. Elip Mahalanobis dùng cả hiệp phương sai. Một tỉnh được tính là phủ nếu cặp điểm quan sát 4.2 và 6.1 nằm trong vùng dự báo. Bảng 18 chấm cả bốn vùng trên cùng **59 tỉnh năm 2024**."
)
_nb_area_rows = [r for r in s2d_rows if r["section"] == "joint_2d_conformal_90"]
_nb_area_labels = ["Hộp 90% từng trục", "Hộp Bonferroni", "Hộp L∞ chuẩn hóa", "Elip Mahalanobis"]
report_table(
    ["Vùng dự báo hai chiều", "Số tỉnh được phủ", "Diện tích", "Nửa rộng 4.2", "Nửa rộng 6.1", "Diện tích / Bonferroni"],
    [[
        label,
        f"{round(59 * float(r['metric_1']))}/59",
        vi(r["metric_2"], 8),
        vi(r["metric_4"], 8),
        vi(r["metric_5"], 8),
        vi(r["metric_3"], 8),
    ] for label, r in zip(_nb_area_labels, _nb_area_rows, strict=True)],
    [3.7, 2.1, 2.6, 2.7, 2.7, 2.7],
    "Bốn cách dựng vùng dự báo đồng thời 4.2 và 6.1 từ 364 cặp phần dư",
)
body(
    "Elip phủ **58/59 (98,3%)**, thêm 1 tỉnh so với Bonferroni, với diện tích **0,11780842** so với **0,15393026** (giảm **23,5%**). Hộp 90% từng trục có diện tích nhỏ nhất (**0,11332326**) và phủ **55/59**. Hai nửa độ rộng của elip đo từ tâm đến biên của hình chiếu trên từng trục."
)
body(
    "Nhóm dùng cùng 364 cặp lịch sử để ước lượng tâm, hiệp phương sai và phân vị của elip. Độ phủ được đo trên điểm đích 2024. Dữ liệu lặp theo tỉnh và việc dùng chung tập phần dư để ước lượng hiệp phương sai và lấy phân vị giới hạn việc áp dụng bảo đảm bao phủ của split conformal [20, 21, 43]."
)
body(
    f"**Hai định nghĩa quan sát 6.1 thấp.** Ô 20/25 báo **{_conf90_count}/{len(reg_conf_rows)}** quan sát nằm trong khoảng. Quy tắc đánh dấu **{len(_conf_alerts)} tỉnh** có cận dưới < **{vi(_conf_fence, 16)}**, mốc Q25 − 0,5 × IQR của Cụm 2 đến hết 2023. Trên 59 tỉnh, các điểm thực đo dưới mốc lịch sử là {', '.join(_conf_below_fence)}. Cột `actual_low61_2024` dùng nhóm ngoài vùng dày có điểm 6.1 dưới mốc **{vi(THRESH_61, 16)}** tính từ 48 tỉnh Cụm 2 năm 2024. Nhóm này gồm {', '.join(_conf_low_group)}. Hai danh sách chung **{len(set(_conf_below_fence) & set(_conf_low_group))} tỉnh**. Quy tắc có precision **{len(_conf_alerts.intersection(_conf_below_fence))}/{len(_conf_alerts)}** và recall **{len(_conf_alerts.intersection(_conf_below_fence))}/{len(_conf_below_fence)}** theo mốc lịch sử, đồng thời đạt **{len(_conf_alerts.intersection(_conf_low_group))}/{len(_conf_alerts)}** và **{len(_conf_alerts.intersection(_conf_low_group))}/{len(_conf_low_group)}** theo nhóm mô tả 2024."
)
body(
    "**Điểm xếp hạng ngoài vùng dày.** Ô 14/25 cộng 364 phần dư lịch sử vào dự báo điểm của mỗi tỉnh. Tỷ lệ kịch bản ra ngoài vùng dày đạt **AUC 0,8162878788** trên 59 cặp."
)
project_source("Notebook phân tích, ô 14/25, 20/25 và 25/25. results/papi_forecast_provinces_2024.csv · results/regression_conformal_2024.csv · results/stakeholder_province_summary_2024.csv · results/sting_2d_deep_dive.csv.")

h3("6.5.3. Khi chỉ số phân loại và thu hồi lớp hiếm đi khác chiều")
body(
    "Ô 17/25 dựng nhãn nhị phân từ lưới khớp tới đúng năm gốc t. Điểm quan sát t + 1 được đưa qua lưới đó để tạo nhãn dùng chấm mô hình. Bảng 19 đưa đủ sáu họ phân loại, gồm hai lựa chọn SVM, và một đối chứng đa số. Macro-F1 cho mỗi lớp trọng số như nhau. Accuracy phản ánh tỷ lệ đúng chung theo cơ cấu lớp ở năm đánh giá."
)
_nb_classifier_labels = {
    "majority (lớp đa số)": "Đối chứng đa số",
    "gaussian naive bayes": "Gaussian Naive Bayes",
    "knn": "K láng giềng gần nhất",
    "svm (linear)": "SVM tuyến tính",
    "svm (rbf)": "SVM nhân RBF",
    "decision tree": "Cây quyết định",
    "random forest": "Random Forest",
    "logistic regression": "Hồi quy logistic",
}
report_table(
    ["Mô hình học phần", "Macro-F1 CV", "Độ lệch chuẩn theo fold", "Accuracy 2024", "Macro-F1 2024"],
    [[
        _nb_classifier_labels[r["model"]],
        vi(r["value_cv"], 3),
        vi(r["cv_std"], 3),
        vi(r["holdout_acc"], 3),
        vi(r["holdout_macro_f1"], 3),
    ] for r in course_sup_rows],
    [4.6, 2.7, 3.1, 2.9, 3.2],
    "Đối chứng sáu họ phân loại của học phần và mô hình đa số",
)
body(
    "Gaussian Naive Bayes dẫn nhóm học phần theo Macro-F1 CV **0,514**. Năm 2024, Macro-F1 của Gaussian Naive Bayes và SVM RBF đều làm tròn thành **0,566** ở ba chữ số thập phân, với Accuracy lần lượt **44/59 (0,746)** và **40/59 (0,678)**. Phép thử cân bằng lớp của ô 17/25 cho Logistic gốc đạt Macro-F1 2024 **0,5406** và recall lớp 0 **5/11**. Logistic cân bằng (C = 0,3) nâng Macro-F1 lên **0,5950** nhưng chỉ nhận diện **4/11** điểm ngoài vùng dày. Random Forest cân bằng (độ sâu 6, nút lá tối thiểu 2) đạt Macro-F1 **0,5686** và cũng nhận diện **4/11**."
)
body(
    "Mục 6.1 đối chiếu thêm tác động của việc chọn siêu tham số và hiệu chỉnh xác suất. Các thước đo trong hai mục đều dùng nhãn tham chiếu do lưới tạo."
)
project_source("Notebook phân tích, ô 17/25 và 23/25. results/course_supervised_baselines.csv · results/supervised_metrics.csv · results/rigor_nested_cv.csv · results/rigor_classification_calibration.csv.")

h2("6.6. Kiểm chứng nguồn ngoài và quỹ đạo dài hạn")
_pci_kw = next(
    r for r in read_csv("results/external_validation.csv")
    if r["section"] == "pci_2011_2022" and r["group"] == "Kruskal–Wallis"
)
body(
    f"Ô 15/25 ghép PCI 2011–2022 và thấy trung vị **62,16** ở Cụm 2 (577 dòng), so với **59,16** ở nhóm −1 (149 dòng). Kruskal–Wallis gộp bốn nhóm trên **{_pci_kw['n']} dòng** cho H **31,7751**, p **5,84×10^{{−7}}**. Mẫu này gồm thêm 5 dòng Cụm 0 và 16 dòng Cụm 1. Trong Bảng 12, ô 22/25 chỉ so Cụm 2 và nhóm −1 trên **{_pi_2dp['n_obs']} dòng, {_pi_2dp['g_provinces']} tỉnh**. Khi kiểm soát năm và gộp sai số theo tỉnh, chênh lệch ước lượng là **{vi(_pi_2dp['beta_yrfe'], 9)} điểm**, SE CR1 **{vi(_pi_2dp['se_cr1_yrfe'], 9)}** và p **{vi(_pi_2dp['p_cr1_yrfe'], 9)}**. Khi thêm hiệu ứng tỉnh, p là **{vi(_pi_2dp['p_cr1_twfe'], 9)}**."
)
body(
    "Cùng cách xem xét, ô 18/25 đối chiếu nghèo GSO 2012–2024 trên **793 dòng** của nhóm −1 và Cụm 2. Mann–Whitney cho **U = 47.464, p = 0,767** khi gộp thô và **U = 43.978, p = 0,269** khi trừ trung vị năm. Với nguồn điểm cơ sở y tế ODM 2020, trung vị mật độ là **0,000748** ở 6 tỉnh nhóm −1 và **0,002203** ở 57 tỉnh Cụm 2 theo đơn vị điểm cơ sở/1.000 dân [40]. Đây là thống kê của kho điểm đang có. GRDP và WDI cung cấp bối cảnh ở hai cấp khác nhau, với WDI ở cấp quốc gia [39, 41]."
)
body(
    "Mục 6.2 và Hình 11 ghi kết quả sàng lọc PCI. Cùng quy trình ở ô 22/25, GRDP có **202 phép thử trên 167 bộ đặc trưng**. Số p dưới 0,05 là **56** trước hiệu chỉnh, **32** theo BH, **13** theo BY và **10** theo Holm."
)
body(
    "Dưới ma trận kề Queen của ô 19/25 và 22/25, 6.1 quan sát trên **61 tỉnh** có Moran's I **0,183411** (p **0,0235**). Trên đúng **59 tỉnh** của hồi kiểm, I của 6.1 quan sát là **0,140626** (p **0,093**), còn I của dự báo Ridge là **0,315500** (p **0,001**). Sau khi lấy phần dư, I là **−0,043070** (p **0,793**). Hai kích thước mẫu và ba đại lượng cho phép đọc dấu hiệu không gian của điểm, dự báo và phần sai số theo đúng đối tượng đo."
)
body(
    "Ô 25/25 rút quỹ đạo dài hạn từ chênh lệch điểm trung bình **2011–2013** và **2022–2024** cho đủ 63 tỉnh. Có **53/63** tỉnh cùng tăng hai trục, **8/63** tăng 4.2 và giảm 6.1, **1/63** giảm cả hai (Long An), **1/63** giảm 4.2 và tăng 6.1 (Tiền Giang). Ở 53 tỉnh tăng kép, mức tăng trung bình là **0,28402251** điểm trên 4.2 và **0,15929681** điểm trên 6.1. Trong số này vẫn có **11 tỉnh** nằm ngoài vùng dày khi xét riêng quan sát 2024. Chênh lệch giữa hai cửa sổ thời gian và vị trí trên lưới cố định năm 2024 bổ sung thông tin cho nhau."
)
project_source("Notebook phân tích, ô 15/25, 18–19/25, 22/25 và 25/25. results/external_validation.csv · results/poverty_validation.csv · results/panel_inference.csv · results/sting_2d_trajectories_63.csv.")

h2("6.7. Truy vết kỹ thuật từ dữ liệu đến kết quả")
body(
    "Các phép tính dưới đây làm rõ cách nhóm cài đặt và kiểm chứng thuật toán. Mỗi ví dụ ghi tập dùng để khớp, phép biến đổi, điều kiện quyết định và giá trị đầu ra. Các số đếm ô đều lấy từ lưới tham chiếu khớp đến hết năm 2023."
)

body("**Dựng lưới STING 2D và gán nhãn trên lưới cố định**", keep_with_next=True)
body(
    "Đầu vào `fit()` là ma trận 808 × 2 của hai chỉ tiêu 4.2 và 6.1. `StandardScaler` học trung bình (1,896949714850 và 1,905655012593) và độ lệch chuẩn (0,182284770712 và 0,138933306115). Phép đổi thang affine dương ở Công thức (7) cho phép kiểm lại chỉ số ô trên thang gốc. Tại mỗi tầng, `_assign()` chia từng trục thành R khoảng, lấy phần nguyên của vị trí tương đối rồi kẹp về 0…R−1. Với hai chiều, mã phẳng của ô (a, b) là a × R + b. `_accumulate()` sắp xếp 808 mã ô, tìm vị trí đổi mã và tính số điểm, trung bình, độ lệch chuẩn, cực tiểu và cực đại trên từng nhóm. Bảng 20 đối chiếu cấu trúc các tầng."
)
_trace_levels = []
for _level in range(3):
    _resolution = 4 ** _level
    _xy_scaled = _np.floor((ls_history - ls_lower) / (16 * ls_step) * _resolution)
    _coords = _np.clip(_xy_scaled, 0, _resolution - 1).astype(int)
    _counts = _np.unique(_coords, axis=0, return_counts=True)[1]
    _trace_levels.append([
        _level, f"{_resolution} × {_resolution}", _resolution ** 2, len(_counts),
        int((_counts >= 5).sum()), int(_counts.sum()),
    ])
report_table(
    ["Tầng ℓ", "Độ phân giải", "Số ô lý thuyết", "Ô có điểm", "Ô có n ≥ 5", "Tổng số điểm"],
    _trace_levels,
    [1.7, 3.1, 3.0, 2.6, 2.9, 3.2],
    "Đối chiếu số điểm và số ô ở từng tầng lưới STING tham chiếu",
)
body(
    "Nhóm chỉ dùng điều kiện n ≥ 5 ở tầng 2 khi phân cụm. Trên 137 ô có điểm, 56 ô đạt ngưỡng. `cluster()` chạy duyệt sâu từ từng ô dày chưa thăm, với bốn độ lệch kề cạnh (±1, 0) và (0, ±1). Ba thành phần thu được chứa 5, 16 và 629 điểm. Có 158 điểm lịch sử nằm ngoài ba thành phần. Mã cụm là thứ tự phát hiện thành phần, vì vậy giá trị số của mã không biểu thị mức độ tốt hay xấu."
)
body(
    "Ví dụ ô (12, 10) của Lạng Sơn năm 2024 có 12 điểm tham chiếu, thuộc ô cha (⌊12/4⌋, ⌊10/4⌋) = (3, 2) chứa 67 điểm. Trên hai trục z-score, ô lá có trung bình (1,100333889689 và 0,278447832635) và độ lệch chuẩn tổng thể (0,119858847697 và 0,100382573282). Ô (13, 9) cùng cha có 2 điểm nên nhận nhãn −1. Khi `predict()` chạy năm 2024, 48 tỉnh rơi vào ô dày, 12 vào ô có 1–4 điểm và Quảng Ninh rơi vào ô (14, 9) có 0 điểm tham chiếu. Hai tỉnh thiếu điểm được lọc trước phép gán. Khi thử điểm ngoài cận min–max của tập tham chiếu, hàm trả nhãn −1 trước khi tra ô."
)
project_source("src/sting.py · _assign(), _accumulate(), cluster(), predict(). results/predict_all_years.csv · results/papi_observed_grid_2024.csv.")

body("**QuantileSTING 8D: từ điểm gốc đến ô của Lạng Sơn**", keep_with_next=True)
body(
    "Phép thử ở Bảng 21 khớp trên 808 dòng đủ tám chỉ tiêu đến hết năm 2023. `QuantileWarper` sắp xếp từng cột tham chiếu. Với giá trị x mới, hai lần tìm kiếm nhị phân trả số điểm nhỏ hơn x và số điểm nhỏ hơn hoặc bằng x. Lấy trung bình của hai hạng rồi chia cho 808 cho tọa độ u của Công thức (8). Tính hạng trên điểm gốc cho kết quả giống trên điểm chuẩn hóa vì chuẩn hóa với độ lệch chuẩn dương giữ thứ tự. Tại tầng dùng để phân cụm, mỗi trục có 2 ô nên chỉ số là ⌊2u⌋, kẹp về 0…1. Tám giá trị quan sát của Lạng Sơn đều nằm trong miền min–max lịch sử."
)
_trace_axes = ("sd_1_3", "sd_1_4", "sd_4_1", "sd_4_2", "sd_4_3", "sd_4_4", "sd_6_1", "sd_6_3")
_trace_history = _np.array([
    [float(row[axis]) for axis in _trace_axes]
    for row in panel_rows
    if int(row["year"]) <= 2023 and all(row[axis] for axis in _trace_axes)
])
_trace_point = _np.array([float(ls_rows[2024][axis]) for axis in _trace_axes])
_trace_lt = (_trace_history < _trace_point).sum(axis=0)
_trace_le = (_trace_history <= _trace_point).sum(axis=0)
_trace_ranks = (_trace_lt + _trace_le) / (2 * len(_trace_history))
report_table(
    ["Chỉ tiêu", "Điểm gốc Lạng Sơn 2024", "Số điểm < x", "Số điểm ≤ x", "u theo hạng giữa", "Chỉ số ô"],
    [
        [
            axis.removeprefix("sd_").replace("_", "."),
            ls_rows[2024][axis].replace(".", ","),
            int(_trace_lt[i]), int(_trace_le[i]), vi(_trace_ranks[i], 12),
            min(int(2 * _trace_ranks[i]), 1),
        ]
        for i, axis in enumerate(_trace_axes)
    ],
    [1.6, 4.1, 2.5, 2.5, 3.7, 2.1],
    "Tính đầy đủ tám hạng giữa để gán ô QuantileSTING cho Lạng Sơn",
)
body(
    "Ví dụ 1.3 có 653 điểm nhỏ hơn và 653 điểm nhỏ hơn hoặc bằng. Do đó u = (653 + 653)/(2 × 808) ≈ 0,808168316832. Cả tám chỉ số bằng 1. Ô (1, 1, 1, 1, 1, 1, 1, 1) có 59 dòng lịch sử và nằm trong thành phần mang nhãn 3 của cấu hình QuantileSTING ngưỡng 10. Với lưới đều cùng dữ liệu và ngưỡng, chỉ số của 1.4 đổi thành 0, điểm rơi vào ô có 66 dòng và nhãn 0. Mã nhãn 3 và 0 thuộc hai phân hoạch riêng."
)
body(
    "So sánh ở cùng ngưỡng 10, lưới đều có 98 ô chứa điểm và 20 ô dày, nối thành một cụm chứa 580 dòng. QuantileSTING có 177 ô chứa điểm và 16 ô dày, nối thành bốn cụm 168, 166, 12 và 10 dòng. Độ phủ năm 2024 tương ứng là 47/61 và 33/61. Ngưỡng 10 được truyền trực tiếp qua `min_count`. Cụm chữ `3.2x exp` trong tên dòng CSV ghi tỷ số xấp xỉ. Nhánh hiệu chuẩn theo mật độ thực sự dùng λ = 2,2, kỳ vọng 808/256 = 3,15625 và ⌈2,2 × 3,15625⌉ = 7, đạt 37/61."
)
project_source("src/high_dim.py · QuantileWarper, QuantileSTING. scripts/analysis/high_dim_sting.py · adaptive_cases. results/high_dim_sting.csv.")

body("**Subspace CLIQUE: kiểm tra phép chiếu và giao tập chỉ số**", keep_with_next=True)
body(
    "Bảng 22 dùng cấu hình CLIQUE phân vị của nghiên cứu với 808 dòng, bốn khoảng mỗi trục và τ = 0,05. Mã lấy phân vị 25%, 50% và 75% trên lịch sử làm biên trong. Hàm `_digitize()` đưa giá trị đúng biên vào khoảng bên phải. Tích 0,05 × 808 bằng 40,4 nên mỗi đơn vị dày phải có ít nhất ⌈40,4⌉ = 41 điểm. Ví dụ xét không gian (4.1, 4.2, 4.3, 6.3), theo đúng thứ tự tọa độ ghi trong bảng."
)
report_table(
    ["Ô đầy đủ 4D", "Bỏ 4.1", "Bỏ 4.2", "Bỏ 4.3", "Bỏ 6.3", "Số điểm thực", "Quyết định"],
    [
        ["(0, 0, 0, 0)", 68, 64, 64, 119, 57, "Giữ"],
        ["(3, 3, 3, 3)", 53, 47, 53, 113, 45, "Giữ"],
        ["(3, 3, 3, 2)", 45, 43, 49, 113, 38, "Loại"],
    ],
    [3.8, 2.0, 2.0, 2.0, 2.0, 2.4, 2.3],
    "Đối chiếu các ô ứng viên CLIQUE qua số đếm ở bốn hình chiếu",
)
body(
    "Khi ghép lên 4D, mã nối hai đơn vị 3D có cùng tiền tố chiều và chỉ số khoảng. Sau đó kiểm cả bốn hình chiếu trong `by_dims`. Với ô (3, 3, 3, 2), bốn số đếm đều ≥ 41 nên phép kiểm Apriori cho phép tính tiếp. Hai tập chỉ số của các ô cha (3, 3, 3) trên (4.1, 4.2, 4.3) và (3, 3, 2) trên (4.1, 4.2, 6.3) có lần lượt 113 và 49 phần tử. Phép giao cho đúng 38, nên ô bị loại. Số điểm của hình chiếu luôn là cận trên cho số điểm của ô đầy đủ."
)
body(
    "Trên toàn bộ tám trục, số đơn vị dày ở các mức 1D, 2D, 3D và 4D lần lượt là 32, 324, 72 và 15. Riêng không gian con trên có hai ô dày, mỗi ô tạo một thành phần vì chúng cách nhau trên cả bốn trục. Độ phủ là 102/808 trên lịch sử và 13/61 năm 2024. Silhouette 0,7721074267870179 được tính trên 102 điểm đã gán, dùng khoảng cách trong bốn trục đã chuẩn hóa."
)
project_source("src/high_dim.py · SubspaceCLIQUE.fit(), extract_subspace(), predict_subspace(). scripts/analysis/high_dim_sting.py. results/high_dim_sting_subspaces.csv.")

body("**Ridge và chiếu lại lưới: tính đủ tám đóng góp của Hà Nội**", keep_with_next=True)
body(
    "Mã ghép đầu vào X ở năm t với điểm đích năm t+1 theo mã tỉnh, chỉ giữ cặp đủ cột. Sáu mốc kiểm định t = 2017–2022 có lần lượt 61, 61, 63, 60, 60 và 59 cặp kiểm định, tổng 364 cặp. Tại mỗi mốc, tập huấn luyện chỉ dùng các cặp có đích đến hết năm t. Nhóm lấy trung bình MAE qua sáu mốc cho giữ điểm, Ridge, Random Forest và trung bình hai mô hình. Ridge có MAE thấp nhất ở cả 4.2 (0,0984321521527838) và 6.1 (0,0664348372462973). Hai mô hình Ridge α = 1 được khớp lại trên 738 cặp có đích đến hết năm 2023. Bộ chuẩn hóa hồi quy học tám đầu vào trên 738 cặp. Bộ chuẩn hóa dùng để chiếu lưới học hai chỉ tiêu trên 808 quan sát."
)
body(
    "Đối với Hà Nội, biến 6.1 năm 2023 có giá trị CSV 1,7029086351394653. Trung bình và độ lệch chuẩn của biến này trong 738 cặp lần lượt là 1,904380895053 và 0,140780206827. Vì vậy z ≈ −1,431112117638. Bảng 23 ghi điểm gốc, z và hai tích hệ số theo từng biến. Hai giá trị dự báo là tổng tám tích cộng hệ số chặn tương ứng. Các tích hiển thị đến 12 chữ số thập phân và kết quả được tính với số thực 64 bit."
)
_trace_hn = next(row for row in panel_rows if row["province_code"] == "1" and row["year"] == "2023")
_trace_ridge_products = [
    (-0.307867325413, 0.004536277642, -0.000883837294),
    (0.190022303151, 0.003688003718, 0.002099901887),
    (0.074700964184, -0.000247662701, 0.000394577393),
    (0.164070019065, 0.012043055293, 0.001522990777),
    (0.550839059323, 0.007230488005, -0.007324151385),
    (1.721219801998, 0.016074308395, -0.011952740311),
    (-1.431112117638, -0.051099251640, -0.127335951329),
    (1.461497111143, 0.008308120784, -0.004395236612),
]
report_table(
    ["Chỉ tiêu", "Điểm gốc Hà Nội 2023", "z trên 738 cặp", "Tích β × z cho 4.2", "Tích β × z cho 6.1"],
    [
        [
            axis.removeprefix("sd_").replace("_", "."), _trace_hn[axis].replace(".", ","),
            vi(z, 12), vi(term42, 12), vi(term61, 12),
        ]
        for axis, (z, term42, term61) in zip(_trace_axes, _trace_ridge_products, strict=True)
    ],
    [1.6, 4.3, 3.3, 3.65, 3.65],
    "Tám đóng góp vào hai dự báo Ridge năm 2024 của Hà Nội",
)
body(
    "Đích 4.2 có hệ số chặn 1,908120300176 và tổng đóng góp +0,000533339496, cho dự báo 1,908653639672. Đích 6.1 có hệ số chặn 1,916081222244 và tổng đóng góp −0,147874446875, cho dự báo 1,768206775369. Hệ số của 6.1 năm trước đối với đích 6.1 là 0,088976922045. Nhân hệ số này với z ≈ −1,431112117638 cho đóng góp −0,127335951329 điểm. Bảng 24 chiếu từng cặp điểm qua cùng lưới 16 × 16 và ngưỡng 5."
)
_trace_forecast_row = next(row for row in read_csv("results/papi_forecast_provinces_2024.csv")
                           if row["province_code"] == "1")
_trace_hn_observed = next(row for row in panel_rows if row["province_code"] == "1" and row["year"] == "2024")
report_table(
    ["Cặp điểm của Hà Nội", "Điểm 4.2", "Điểm 6.1", "Ô 2D", "Số điểm ô", "Nhãn"],
    [
        [
            label, score42.replace(".", ","), score61.replace(".", ","), cell,
            count, _trace_forecast_row[f"{key}_cluster"].replace("-", "−"),
        ]
        for key, label, score42, score61, cell, count in (
            ("forecast", "Dự báo Ridge cho 2024", "1.9086536396720204", "1.7682067753694715", "(9, 6)", 10),
            ("carry", "Giữ điểm 2023", _trace_hn["sd_4_2"], _trace_hn["sd_6_1"], "(10, 5)", 3),
            ("actual", "Quan sát 2024", _trace_hn_observed["sd_4_2"], _trace_hn_observed["sd_6_1"], "(10, 5)", 3),
        )
    ],
    [3.65, 3.8, 3.8, 1.75, 2.0, 1.5],
    "Đối chiếu ô của dự báo Ridge, điểm giữ nguyên và quan sát Hà Nội",
)
body(
    "Dự báo điểm của Hà Nội cho nhãn 2. Để xếp hạng theo sai số lịch sử, nhóm cộng từng véc-tơ phần dư (thực tế trừ dự báo) của 364 cặp ngoài fold vào dự báo, giữ hai thành phần sai số của mỗi cặp cùng nhau. Có 148/364 kịch bản của Hà Nội rơi ngoài vùng dày, tương đương 0,4065934065934066. Tỷ lệ này dùng 364 lần gán sau khi cộng phần dư. Nhãn Ridge ở Bảng 24 dùng một lần gán từ cặp điểm dự báo. Trong 61 dự báo, 59 có đủ điểm quan sát hai trục để kiểm tra hai đại lượng này."
)
project_source("scripts/common/papi_forecast.py · _training_pairs(), _temporal_validation(), forecast_from_history(), score_forecast(). results/papi_forecast_cv.csv · results/papi_forecast_provinces_2024.csv.")

body("**Year-FE CR1: tính hệ số và sai số gộp theo tỉnh**", keep_with_next=True)
body(
    "Từ 726 dòng PCI có nhãn 2 hoặc −1 ở Bảng 12, nhóm đặt D = 1 cho Cụm 2 và D = 0 cho nhóm ngoài vùng dày. Ma trận hiệu ứng năm có hệ số chặn và 11 cột chỉ báo cho 12 năm. Phép chiếu ở Công thức (18) tương đương trừ trung bình theo năm trên cùng tập 726 dòng. Khi đó tổng tích D̃ × PCĨ là −18,212711250982 và tổng bình phương D̃ là 104,836173737551. Chia hai số cho β ≈ −0,173725448017 điểm PCI."
)
body(
    "Nhóm cộng tích D̃ × phần dư trong từng tỉnh g để tính s_g. Tổng bình phương 63 giá trị s_g là 2.153,494988494036. Với hạng 12 của ma trận hiệu ứng năm và 1 hệ số cần ước lượng, bậc tự do phần dư là 726 − 12 − 1 = 713. Hệ số hiệu chỉnh CR1 là (63/62) × (725/713) ≈ 1,033230783152. Áp dụng Công thức (19) cho SE ≈ 0,449945009402, t ≈ −0,386103733539 và p hai phía ≈ 0,700741641601 theo phân phối t với 62 bậc tự do. Khoảng tin cậy 95% bằng β ± 1,998971517033 × SE, từ −1,073152706043 đến +0,725701810008 điểm PCI, gồm cả giá trị 0."
).paragraph_format.keep_together = True
project_source("scripts/analysis/panel_inference.py · _build_controls_matrix(), fit_fe_cluster_ols(). results/panel_inference.csv · dòng 2d_pci.")

h2("6.8. Tổng hợp hạn chế phương pháp luận").paragraph_format.page_break_before = True
bullets([
    ("Phạm vi đối chiếu và phân bố cụm.", "Cụm 2 chiếm 96,8% các quan sát đã vào cụm. Hai cụm nhỏ chỉ có điểm đến hết năm 2018. Các kết quả dự báo và Conformal chính được kiểm tra trên một mốc 2024. Độ ổn định qua nhiều năm cần được đo thêm ở các kỳ có dữ liệu so sánh được."),
    ("Giới hạn thang đo và không gian đặc trưng.", "Lưới đều 2D cho phép giải thích trực quan từng ô từ 4.2 và 6.1, hai tiểu chỉ tiêu trong tổng số 37 cột. Việc đổi thang năm 2021 ở nhóm thủ tục hành chính 5.x giới hạn tập biến so sánh được qua các năm."),
    ("Phạm vi nguồn dữ liệu đối chiếu.", "PCI đầy đủ 63 tỉnh đến năm 2022 và chỉ công bố Top-30 trong 2023–2024 [38]. GRDP có từ năm 2018 [39]. Bộ điểm cơ sở y tế ODM ghi nhận tại một thời điểm năm 2020 và có 10 tỉnh không xuất hiện trong bộ điểm [40]. Chuỗi WDI cung cấp bối cảnh cấp quốc gia [41]."),
], keep_together=True)


# ---------------------------------------------------------------------------
# CHƯƠNG 7. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN
# ---------------------------------------------------------------------------
h1("CHƯƠNG 7. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN")

h2("7.1. Kết luận trọng tâm")
body(
    "**Đóng góp về cài đặt.** Bảng 1 nối từng thay đổi so với STING gốc [1] với phép thử biên, tính xác suất và duyệt ô có thể tính lại. Bảng 6 cho thấy K-Means k = 2 có Silhouette trên mẫu giao và tỷ lệ giữ nhãn cao nhất trong các cấu hình đã đo chỉ số tương ứng. Nhóm dùng STING để truy vết ô, đếm mức hỗ trợ lịch sử và nhận diện điểm ngoài vùng dày. Trên tám tiểu chỉ tiêu, QuantileSTING tăng từ một lên bốn cụm khi giữ ngưỡng 10, với độ phủ kiểm tra ghi ở Bảng 9. CLIQUE [2] tìm các vùng dày theo tập con chỉ tiêu."
)
body(
    "**Đóng góp về phân tích PAPI.** Bảng tỉnh–năm có **882 × 41**, với phần giao Mendeley đã kiểm chứng tại Mục 3.1 [35, 36, 37]. Dùng 808 điểm đến năm 2023 để cố định lưới, nhóm gán 2024 được **48 tỉnh** trong Cụm 2, **8 tỉnh** ngoài vùng dày phía điểm 4.2 cao, **5 tỉnh** ngoài vùng dày có 6.1 dưới mốc **1,8791**, và ghi nhận **2 tỉnh** thiếu điểm. Ví dụ Lạng Sơn từ ô (13, 9) sang (12, 10) cho thấy cách lần từ số liệu gốc đến nhãn."
)
body(
    "**Giới hạn thực nghiệm.** Điểm 6.1 của năm trước có đóng góp dự báo trong thử nghiệm bỏ biến [14]. Khoảng Conformal 90% có độ phủ thực nghiệm **56/59 (94,9%)**. Trong 28 tỉnh được báo, 4 tỉnh thuộc nhóm ngoài vùng dày có 6.1 thấp năm 2024 [20, 21]. Dự báo Ridge hai chỉ tiêu bỏ sót **11/11 tỉnh** ngoài vùng dày trên mẫu ghép. Kết quả phân loại sau Platt [18] và Nested CV đo mức khớp với nhãn lưới. Đối chiếu PCI ở nhánh 2D sau hiệu ứng năm và CR1 chưa đủ bằng chứng về chênh lệch giữa các nhóm [25]."
)

h2("7.2. Đề xuất đối chiếu hồ sơ từng tỉnh bằng nguồn độc lập")
body(
    "Danh sách rà soát ưu tiên **5 tỉnh ngoài vùng dày có điểm 6.1 thấp** và **7 tỉnh trong Cụm 2 có điểm 6.1 dưới mốc 1,8791**. Nhóm **8 tỉnh phía điểm 4.2 cao** là nhóm đối chiếu các thực hành minh bạch và cung ứng dịch vụ công."
)
body(
    "Nhóm đã chuẩn bị 16 hồ sơ mẫu, hiện chưa chấm. Hướng tiếp theo là mời hai người đánh giá độc lập dựa trên bằng chứng cùng kỳ về dịch vụ công, sau đó đo mức đồng thuận [34]."
)
project_source("results/stakeholder_province_summary_2024.csv · danh sách 63 tỉnh. data/processed/external_provenance.md · độ phủ nguồn đối chiếu. reports/quy-trinh-tham-dinh-danh-sach-papi.md · quy trình chấm đề xuất.")

h2("7.3. Lộ trình tiếp theo sau sắp xếp hành chính 2025")
body(
    "Để mở rộng sang các kỳ PAPI sau sắp xếp đơn vị hành chính theo Nghị quyết 202/2025/QH15 [42], cần lập bảng đối chiếu có phiên bản giữa địa giới 63 và 34 tỉnh. Kiểm tra khả năng so sánh của từng chỉ tiêu trước khi đặt quan sát mới vào lưới lịch sử. Các quan sát có phạm vi khảo sát khác cần được đánh giá theo chuỗi riêng. Sau bước này mới có thể theo dõi sai số và độ phủ trên các kỳ mới."
)
project_source("results/future_work.md · kết quả mở rộng E1–E4. results/sting_2d_deep_dive.md · theo dõi pha ổn định.")


# ---------------------------------------------------------------------------
# TÀI LIỆU THAM KHẢO (43 nguồn khoa học & dữ liệu độc lập, 1 công trình / mục)
# ---------------------------------------------------------------------------
h1("TÀI LIỆU THAM KHẢO")

refs: list[tuple[str, list[tuple[str, str]]]] = [
    (
        "Wang, W., Yang, J., & Muntz, R. R. (1997). STING: A Statistical Information Grid Approach to Spatial Data Mining. Proceedings of the 23rd International Conference on Very Large Data Bases (VLDB '97), Athens, Greece, Morgan Kaufmann, tr. 186–195.",
        [("https://www.vldb.org/conf/1997/P186.PDF", "https://www.vldb.org/conf/1997/P186.PDF")],
    ),
    (
        "Agrawal, R., Gehrke, J., Gunopulos, D., & Raghavan, P. (1998). Automatic Subspace Clustering of High Dimensional Data for Data Mining Applications (CLIQUE). Proceedings of the ACM SIGMOD International Conference on Management of Data (SIGMOD '98), tr. 94–105.",
        [("https://doi.org/10.1145/276304.276314", "https://doi.org/10.1145/276304.276314")],
    ),
    (
        "Ester, M., Kriegel, H.-P., Sander, J., & Xu, X. (1996). A Density-Based Algorithm for Discovering Clusters in Large Spatial Databases with Noise (DBSCAN). Proceedings of the 2nd International Conference on Knowledge Discovery and Data Mining (KDD-96), AAAI Press, tr. 226–231.",
        [
            ("https://dl.acm.org/doi/10.5555/3001460.3001507", "https://dl.acm.org/doi/10.5555/3001460.3001507"),
            ("https://cdn.aaai.org/KDD/1996/KDD96-037.pdf", "https://cdn.aaai.org/KDD/1996/KDD96-037.pdf"),
        ],
    ),
    (
        "MacQueen, J. (1967). Some Methods for Classification and Analysis of Multivariate Observations. Proceedings of the 5th Berkeley Symposium on Mathematical Statistics and Probability, 1, tr. 281–297.",
        [("https://projecteuclid.org/bsmsp/1200512992", "https://projecteuclid.org/bsmsp/1200512992")],
    ),
    (
        "Lloyd, S. P. (1982). Least squares quantization in PCM. IEEE Transactions on Information Theory, 28(2), tr. 129–137.",
        [("https://doi.org/10.1109/TIT.1982.1056489", "https://doi.org/10.1109/TIT.1982.1056489")],
    ),
    (
        "Ward, J. H., Jr. (1963). Hierarchical Grouping to Optimize an Objective Function. Journal of the American Statistical Association, 58(301), tr. 236–244.",
        [("https://doi.org/10.1080/01621459.1963.10500845", "https://doi.org/10.1080/01621459.1963.10500845")],
    ),
    (
        "Dempster, A. P., Laird, N. M., & Rubin, D. B. (1977). Maximum Likelihood from Incomplete Data via the EM Algorithm. Journal of the Royal Statistical Society: Series B, 39(1), tr. 1–38.",
        [("https://doi.org/10.1111/j.2517-6161.1977.tb01600.x", "https://doi.org/10.1111/j.2517-6161.1977.tb01600.x")],
    ),
    (
        "Schwarz, G. (1978). Estimating the Dimension of a Model. Annals of Statistics, 6(2), tr. 461–464.",
        [("https://doi.org/10.1214/aos/1176344136", "https://doi.org/10.1214/aos/1176344136")],
    ),
    (
        "Jain, A. K. (2010). Data clustering: 50 years beyond K-means. Pattern Recognition Letters, 31(8), tr. 651–666.",
        [("https://doi.org/10.1016/j.patrec.2009.09.011", "https://doi.org/10.1016/j.patrec.2009.09.011")],
    ),
    (
        "Rousseeuw, P. J. (1987). Silhouettes: a graphical aid to the interpretation and validation of cluster analysis. Journal of Computational and Applied Mathematics, 20, tr. 53–65.",
        [("https://doi.org/10.1016/0377-0427(87)90125-7", "https://doi.org/10.1016/0377-0427(87)90125-7")],
    ),
    (
        "Davies, D. L., & Bouldin, D. W. (1979). A Cluster Separation Measure. IEEE Transactions on Pattern Analysis and Machine Intelligence, PAMI-1(2), tr. 224–227.",
        [("https://doi.org/10.1109/TPAMI.1979.4766909", "https://doi.org/10.1109/TPAMI.1979.4766909")],
    ),
    (
        "Caliński, T., & Harabasz, J. (1974). A dendrite method for cluster analysis. Communications in Statistics, 3(1), tr. 1–27.",
        [("https://doi.org/10.1080/03610927408827101", "https://doi.org/10.1080/03610927408827101")],
    ),
    (
        "Hubert, L., & Arabie, P. (1985). Comparing partitions. Journal of Classification, 2(1), tr. 193–218.",
        [("https://doi.org/10.1007/BF01908075", "https://doi.org/10.1007/BF01908075")],
    ),
    (
        "Hoerl, A. E., & Kennard, R. W. (1970). Ridge Regression: Biased Estimation for Nonorthogonal Problems. Technometrics, 12(1), tr. 55–67.",
        [("https://doi.org/10.1080/00401706.1970.10488634", "https://doi.org/10.1080/00401706.1970.10488634")],
    ),
    (
        "Zou, H., & Hastie, T. (2005). Regularization and Variable Selection via the Elastic Net. Journal of the Royal Statistical Society: Series B, 67(2), tr. 301–320.",
        [("https://doi.org/10.1111/j.1467-9868.2005.00503.x", "https://doi.org/10.1111/j.1467-9868.2005.00503.x")],
    ),
    (
        "Breiman, L. (2001). Random Forests. Machine Learning, 45(1), tr. 5–32.",
        [("https://doi.org/10.1023/A:1010933404324", "https://doi.org/10.1023/A:1010933404324")],
    ),
    (
        "Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., Blondel, M., Prettenhofer, P., Weiss, R., Dubourg, V., Vanderplas, J., Passos, A., Cournapeau, D., Brucher, M., Perrot, M., & Duchesnay, É. (2011). Scikit-learn: Machine Learning in Python. Journal of Machine Learning Research, 12, tr. 2825–2830.",
        [("https://www.jmlr.org/papers/v12/pedregosa11a.html", "https://www.jmlr.org/papers/v12/pedregosa11a.html")],
    ),
    (
        "Platt, J. C. (2000). Probabilities for SV Machines. Trong Advances in Large-Margin Classifiers, MIT Press, tr. 61–74.",
        [("https://doi.org/10.7551/mitpress/1113.003.0008", "https://doi.org/10.7551/mitpress/1113.003.0008")],
    ),
    (
        "Lin, H.-T., Lin, C.-J., & Weng, R. C. (2007). A note on Platt's probabilistic outputs for support vector machines. Machine Learning, 68(3), tr. 267–276.",
        [("https://doi.org/10.1007/s10994-007-5018-6", "https://doi.org/10.1007/s10994-007-5018-6")],
    ),
    (
        "Vovk, V., Gammerman, A., & Shafer, G. (2005). Algorithmic Learning in a Random World. Springer Science+Business Media.",
        [("https://doi.org/10.1007/b106715", "https://doi.org/10.1007/b106715")],
    ),
    (
        "Barber, R. F., Candès, E. J., Ramdas, A., & Tibshirani, R. J. (2021). Predictive inference with the jackknife+. Annals of Statistics, 49(1), tr. 486–507.",
        [("https://doi.org/10.1214/20-AOS1965", "https://doi.org/10.1214/20-AOS1965")],
    ),
    (
        "Hyndman, R. J., & Athanasopoulos, G. (2021). Forecasting: Principles and Practice (ấn bản 3). OTexts — Mục 5.10: Time series cross-validation.",
        [("https://otexts.com/fpp3/toolbox.html#time-series-cross-validation", "https://otexts.com/fpp3/toolbox.html#time-series-cross-validation")],
    ),
    (
        "Frisch, R., & Waugh, F. V. (1933). Partial Time Regressions as Compared with Individual Trends. Econometrica, 1(4), tr. 387–401.",
        [("https://doi.org/10.2307/1907330", "https://doi.org/10.2307/1907330")],
    ),
    (
        "Lovell, M. C. (1963). Seasonal Adjustment of Economic Time Series and Multiple Regression Analysis. Journal of the American Statistical Association, 58(304), tr. 993–1010.",
        [("https://doi.org/10.1080/01621459.1963.10480682", "https://doi.org/10.1080/01621459.1963.10480682")],
    ),
    (
        "Liang, K.-Y., & Zeger, S. L. (1986). Longitudinal data analysis using generalized linear models. Biometrika, 73(1), tr. 13–22.",
        [("https://doi.org/10.1093/biomet/73.1.13", "https://doi.org/10.1093/biomet/73.1.13")],
    ),
    (
        "Cameron, A. C., Gelbach, J. B., & Miller, D. L. (2008). Bootstrap-Based Improvements for Inference with Clustered Errors. Review of Economics and Statistics, 90(3), tr. 414–427.",
        [("https://doi.org/10.1162/rest.90.3.414", "https://doi.org/10.1162/rest.90.3.414")],
    ),
    (
        "Holm, S. (1979). A simple sequentially rejective multiple test procedure. Scandinavian Journal of Statistics, 6(2), tr. 65–70.",
        [("https://www.jstor.org/stable/4615733", "https://www.jstor.org/stable/4615733")],
    ),
    (
        "Benjamini, Y., & Hochberg, Y. (1995). Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing. Journal of the Royal Statistical Society: Series B, 57(1), tr. 289–300.",
        [("https://doi.org/10.1111/j.2517-6161.1995.tb02031.x", "https://doi.org/10.1111/j.2517-6161.1995.tb02031.x")],
    ),
    (
        "Benjamini, Y., & Yekutieli, D. (2001). The control of the false discovery rate in multiple testing under dependency. Annals of Statistics, 29(4), tr. 1165–1188.",
        [("https://doi.org/10.1214/aos/1013699998", "https://doi.org/10.1214/aos/1013699998")],
    ),
    (
        "Mann, H. B., & Whitney, D. R. (1947). On a Test of Whether One of Two Random Variables Is Stochastically Larger Than the Other. Annals of Mathematical Statistics, 18(1), tr. 50–60.",
        [("https://doi.org/10.1214/aoms/1177730491", "https://doi.org/10.1214/aoms/1177730491")],
    ),
    (
        "Kruskal, W. H., & Wallis, W. A. (1952). Use of Ranks in One-Criterion Variance Analysis. Journal of the American Statistical Association, 47(260), tr. 583–621.",
        [("https://doi.org/10.1080/01621459.1952.10483441", "https://doi.org/10.1080/01621459.1952.10483441")],
    ),
    (
        "Wilcoxon, F. (1945). Individual Comparisons by Ranking Methods. Biometrics Bulletin, 1(6), tr. 80–83.",
        [("https://doi.org/10.2307/3001968", "https://doi.org/10.2307/3001968")],
    ),
    (
        "Moran, P. A. P. (1950). Notes on Continuous Stochastic Phenomena. Biometrika, 37(1/2), tr. 17–23.",
        [("https://doi.org/10.1093/biomet/37.1-2.17", "https://doi.org/10.1093/biomet/37.1-2.17")],
    ),
    (
        "Cohen, J. (1960). A Coefficient of Agreement for Nominal Scales. Educational and Psychological Measurement, 20(1), tr. 37–46.",
        [("https://doi.org/10.1177/001316446002000104", "https://doi.org/10.1177/001316446002000104")],
    ),
    (
        "CECODES, VFF-CRT, RTA & UNDP (2025). Bộ dữ liệu Chỉ số Hiệu quả Quản trị và Hành chính công cấp tỉnh ở Việt Nam (PAPI) giai đoạn 2011–2024.",
        [("https://papi.org.vn/du-lieu-papi/", "https://papi.org.vn/du-lieu-papi/")],
    ),
    (
        "CECODES, VFF-CRT, RTA & UNDP (2025). Báo cáo Chỉ số Hiệu quả Quản trị và Hành chính công cấp tỉnh ở Việt Nam (PAPI) năm 2024 (tr. 1, 10, 15, 114).",
        [(PAPI_2024_REPORT_URL, PAPI_2024_REPORT_URL)],
    ),
    (
        "Le, K. C. và cộng sự (2026). Replication data and code for: Digital Governance Capacity and Municipal Waste-Collection Performance in Vietnamese Provinces. Mendeley Data, phiên bản 1, CC BY 4.0.",
        [("https://doi.org/10.17632/wbk42j9wc8.1", "https://doi.org/10.17632/wbk42j9wc8.1")],
    ),
    (
        "VCCI & USAID (2011–2024). Bộ dữ liệu Chỉ số Năng lực cạnh tranh cấp tỉnh (PCI).",
        [("https://pcivietnam.vn/du-lieu-pci", "https://pcivietnam.vn/du-lieu-pci")],
    ),
    (
        "Cục Thống kê — Bộ Tài chính (NSO/GSO) (2012–2024). Niên giám Thống kê cấp tỉnh: Dân số, GRDP bình quân đầu người và Tỷ lệ hộ nghèo (V14.47).",
        [("https://www.nso.gov.vn", "https://www.nso.gov.vn")],
    ),
    (
        "Open Development Mekong (2020). Ranh giới hành chính 63 tỉnh và dữ liệu Cơ sở y tế Việt Nam.",
        [("https://vietnam.opendevelopmentmekong.net", "https://vietnam.opendevelopmentmekong.net")],
    ),
    (
        "World Bank (2010–2024). World Development Indicators (WDI) — Việt Nam.",
        [("https://data.worldbank.org/country/VN", "https://data.worldbank.org/country/VN")],
    ),
    (
        "Quốc hội Việt Nam (2025). Nghị quyết số 202/2025/QH15 về việc sắp xếp đơn vị hành chính cấp tỉnh, ban hành ngày 12/06/2025.",
        [(PROVINCE_RESOLUTION_URL, PROVINCE_RESOLUTION_URL)],
    ),
    (
        "Lei, J., G’Sell, M., Rinaldo, A., Tibshirani, R. J., & Wasserman, L. (2018). Distribution-Free Predictive Inference for Regression. Journal of the American Statistical Association, 113(523), tr. 1094–1111.",
        [("https://www.stat.berkeley.edu/~ryantibs/papers/conformal-jasa.pdf", "https://www.stat.berkeley.edu/~ryantibs/papers/conformal-jasa.pdf")],
    ),
]

for idx, (citation_text, links) in enumerate(refs, start=1):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    para.paragraph_format.left_indent = Cm(0.8)
    para.paragraph_format.first_line_indent = Cm(-0.8)
    para.paragraph_format.line_spacing = 1.25
    para.paragraph_format.space_before = Pt(1)
    para.paragraph_format.space_after = Pt(5)
    para.paragraph_format.keep_together = True
    para.paragraph_format.widow_control = True
    set_run(para.add_run(f"[{idx}]  "), 11.5, bold=True, color=INK)
    set_run(para.add_run(citation_text + (" " if links else "")), 11.5, color=INK)
    for k_link, (lbl, url) in enumerate(links):
        if k_link > 0:
            set_run(para.add_run(" · "), 11.5, color=INK)
        reference_link(para, lbl, url, size=11)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    apply_reference_style(doc)
    properties = doc.styles["Normal"].element.get_or_add_rPr()
    language = properties.find(qn("w:lang"))
    if language is None:
        language = OxmlElement("w:lang")
        properties.append(language)
    language.set(qn("w:val"), "vi-VN")
    for name in ("w:hideSpellingErrors", "w:hideGrammaticalErrors"):
        if doc.settings.element.find(qn(name)) is None:
            doc.settings.element.insert_element_before(OxmlElement(name), "w:proofState", "w:defaultTabStop")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(args.output))
    print(f"Saved {args.output} ({FIG_NO[0]} figures, {TABLE_NO[0]} tables, {EQ_NO[0]} equations, {len(refs)} refs)")


if __name__ == "__main__":
    main()
