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
from base64 import b64decode
from collections import Counter
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.text.run import Run

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.common.papi_pred_common import load_config  # noqa: E402
from scripts.deliverables.academic_references import REFERENCES  # noqa: E402
from scripts.deliverables.report_style import apply_reference_style  # noqa: E402
from sting import STING  # noqa: E402
from scripts.analysis.stakeholder_summary import health_sensitivity  # noqa: E402
from scripts.analysis.sting_walkthrough import walkthrough_evidence  # noqa: E402
from scripts.deliverables.sting_evidence import province_evidence  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

FIGS = ROOT / "results" / "figs"
OUT = ROOT / "reports" / "Nhom15_BaoCao_STING_PAPI.docx"

NAVY = RGBColor(0x0F, 0x2B, 0x46)
TEAL = RGBColor(0x1B, 0x6E, 0x77)
INK = RGBColor(0x1A, 0x1A, 0x1A)
GREY = RGBColor(0x4A, 0x4A, 0x4A)

FIG_NO = [0]
TABLE_NO = [0]


def read_csv(rel_path: str) -> list[dict[str, str]]:
    with (ROOT / rel_path).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def vi(value, digits: int = 3) -> str:
    return f"{float(value):.{digits}f}".replace(".", ",").replace("-", "−")


def vi_ms(value) -> str:
    """Mili giây với một chữ số thập phân, có dấu chấm phân cách hàng nghìn (quy tắc 8)."""
    integer, _, fraction = f"{float(value):.1f}".partition(".")
    return f"{int(integer):,}".replace(",", ".") + "," + fraction


def count_word(value: int) -> str:
    """Số đếm nhỏ viết bằng chữ, giữ văn phong của báo cáo khi số đến từ dữ liệu."""
    words = {
        0: "không", 1: "một", 2: "hai", 3: "ba", 4: "bốn", 5: "năm",
        6: "sáu", 7: "bảy", 8: "tám", 9: "chín", 10: "mười",
    }
    return words.get(int(value), str(int(value)))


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


def body(text: str, italic: bool = False, align=WD_ALIGN_PARAGRAPH.JUSTIFY, keep_with_next: bool = False):
    para = doc.add_paragraph(style="Body Text")
    para.alignment = align
    para.paragraph_format.widow_control = True
    para.paragraph_format.keep_with_next = keep_with_next
    rich_runs(para, text, size=13, bold=False, color=INK, italic=italic)
    return para


def code_excerpt(text: str):
    para = doc.add_paragraph(style="Body Text")
    para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    # The longest Python statement uses all 88 columns of the text area.
    wide = max(map(len, text.splitlines())) > 76
    para.paragraph_format.left_indent = Cm(0 if wide else 0.65)
    para.paragraph_format.first_line_indent = Cm(0)
    para.paragraph_format.line_spacing = 1.05
    para.paragraph_format.space_before = Pt(4)
    para.paragraph_format.space_after = Pt(6)
    para.paragraph_format.keep_together = True
    set_run(para.add_run(text.strip("\n")), size=9.5 if wide else 10.5, name="Consolas")


def front_title(text: str, *, new_page: bool = True):
    para = doc.add_paragraph(text, style="Title")
    para.paragraph_format.page_break_before = new_page
    if not new_page:
        para.paragraph_format.space_before = Pt(16)
    para.paragraph_format.keep_with_next = True
    para.paragraph_format.widow_control = True
    return para



# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------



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


def report_table(headers, rows, widths, title, keep_together=False):
    return table(headers, rows, widths=widths, caption=title, keep_together=keep_together)


def figure(source: str | BytesIO, caption: str, width_cm: float = 13.5):
    if isinstance(source, str):
        img_path = FIGS / source
        if not img_path.is_file():
            raise FileNotFoundError(f"Thiếu hình minh họa: {img_path}")
        source = str(img_path)
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(4)
    para.paragraph_format.space_after = Pt(2)
    para.paragraph_format.keep_with_next = True
    picture = para.add_run().add_picture(source, width=Cm(width_cm))
    picture._inline.docPr.set("descr", caption)
    FIG_NO[0] += 1
    n = FIG_NO[0]
    cp = doc.add_paragraph(style="Caption")
    cp.add_run("Hình ")
    _paragraph_field(cp, "SEQ Hình \\* ARABIC", str(n), size=12, bold=True, italic=True)
    cp.add_run(f". {caption}")
    return n


def notebook_figure(notebook_name: str, label: str, caption: str, width_cm: float = 15.2):
    """Embed the original PNG saved immediately after a notebook figure caption."""
    prefix = f"**{label}.** "
    for cell in saved_notebooks[notebook_name]["cells"]:
        matching_caption = False
        for output in cell.get("outputs", ()):
            data = output.get("data", {})
            if "text/markdown" in data:
                matching_caption = "".join(data["text/markdown"]).startswith(prefix)
            if matching_caption and "image/png" in data:
                with BytesIO(b64decode("".join(data["image/png"]))) as stream:
                    return figure(stream, caption, width_cm)
    raise ValueError(f"Không tìm được ảnh {label} trong {notebook_name}")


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



# Inputs for the figures and tables in the report.
province_stats = province_evidence(ROOT)
walk = walkthrough_evidence()
departures = province_stats["moves"][1]
axes = ("sd_4_2", "sd_6_1")
panel_rows = read_csv("data/processed/papi_panel_v1_LOCKED.csv")
prep_input = pd.DataFrame(panel_rows, columns=("year", *axes)).replace("", np.nan).astype(float)
labeled_rows = read_csv("results/predict_all_years.csv")
history = [row for row in labeled_rows if row["split"] == "train"]
observed = read_csv("results/papi_observed_grid_2024.csv")
config = load_config()
scale = json.loads((ROOT / "models/sting_predict_scaler.json").read_text(encoding="utf-8"))
grid = STING.load(ROOT / "models/sting_predict_model.pkl")
level = config["sting"]["cluster_level"]
resolution = grid.factor ** level
min_count = grid.min_count_
assert list(axes) == config["features"] == scale["features"]
assert grid.cluster_level_ == level and min_count == config["sting"]["min_count"]

observed_counts = Counter(
    "empty_cell" if row["grid_status"] == "sparse_cell" and float(row["reference_count"]) == 0
    else row["grid_status"]
    for row in observed
)
observed_eligible = len(observed) - observed_counts["missing_score"]
observed_clusters = {int(float(row["cluster"])) for row in observed if row["grid_status"] == "in_cluster"}
if len(observed_clusters) != 1:
    raise ValueError(
        "results/papi_observed_grid_2024.csv phải gán đúng một cụm cho các tỉnh in_cluster, "
        f"nhận {sorted(observed_clusters)}"
    )
observed_cluster = observed_clusters.pop()
assert set(observed_counts) == {"in_cluster", "sparse_cell", "empty_cell", "missing_score"}
empty_provinces = [
    row["province_vi"] for row in observed
    if row["reference_count"] and float(row["reference_count"]) == 0
]
if len(empty_provinces) != 1:
    raise ValueError(
        "results/papi_observed_grid_2024.csv phải có đúng một tỉnh ở ô rỗng, "
        f"nhận {empty_provinces}"
    )
empty_province = empty_provinces[0]

year_23 = {row["province_code"]: int(row["pred_cluster"]) for row in labeled_rows if row["year"] == "2023"}
year_24 = {row["province_code"]: int(row["pred_cluster"]) for row in labeled_rows if row["year"] == "2024"}
transitions = Counter((year_23[code], year_24[code]) for code in year_23.keys() & year_24.keys())
paired_count = sum(transitions.values())
assert set(transitions).issubset({(a, b) for a in (-1, observed_cluster) for b in (-1, observed_cluster)})

# Hai phương án tiền xử lý ở Mục 3.2, 3.5 và 5.2 dựng lại lưới tham chiếu nên số dòng
# ngoài vùng dày được đếm lại từ dữ liệu thay vì ghi sẵn trong câu văn.
sting_pars = config["sting"]
history_points = prep_input.loc[prep_input.year.le(2023), list(axes)].dropna().to_numpy()
history_z = (history_points - np.asarray(scale["mean"], dtype=float)) / np.asarray(scale["scale"], dtype=float)
prep_outlier_mask = np.abs(history_z).max(axis=1) > 3.0
prep_outlier_n = int(prep_outlier_mask.sum())


def history_noise_counts(points: np.ndarray) -> tuple[int, int]:
    """Đếm số dòng ngoài vùng dày khi dựng lại lưới tham chiếu trên ``points``."""
    model = STING(
        n_levels=sting_pars["n_levels"],
        factor=sting_pars["factor"],
        min_count=sting_pars["min_count"],
    ).fit(points)
    labels = model.cluster(level=level, connectivity=sting_pars["connectivity"])
    return int((labels == -1).sum()), int(len(labels))


history_noise_full, history_n = history_noise_counts(history_z)
history_noise_kept, history_kept_n = history_noise_counts(history_z[~prep_outlier_mask])
assert history_n == len(history)

notebooks = (
    "Nhom15_TienXuLy_PAPI.ipynb",
    "Nhom15_STING_PAPI.ipynb",
    "Nhom15_STING_PAPI_MoRong.ipynb",
)
prep_nb, main_nb, extended_nb = notebooks
saved_notebooks = {
    name: json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))
    for name in notebooks
}
notebook_cells = {
    name: sum(cell["cell_type"] == "code" for cell in notebook["cells"])
    for name, notebook in saved_notebooks.items()
}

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


front_title("TÓM TẮT", new_page=False)
body(
    "Nhóm điều chỉnh lưới thống kê STING của Wang, Yang và Muntz [1] để tìm vùng dày của các quan sát tỉnh–năm trên hai chỉ tiêu PAPI. "
    "Điểm 4.2 phản ánh kiểm soát tham nhũng trong cung ứng dịch vụ công. Điểm 6.1 phản ánh y tế công lập [2], [3]. "
    "Nhóm dựng lưới từ dữ liệu đến hết năm 2023 và giữ nguyên lưới khi gán điểm năm 2024."
)
body(
    f"Trong năm 2024, {observed_counts['in_cluster']} tỉnh vào Cụm {observed_cluster}, "
    f"{observed_counts['sparse_cell'] + observed_counts['empty_cell']} tỉnh nằm ngoài vùng dày và "
    f"{observed_counts['missing_score']} tỉnh thiếu điểm. Trong {departures[1]} tỉnh rời Cụm 2 so với năm 2023, "
    f"{departures[4]} tỉnh tăng cả hai điểm PAPI. Vì vậy, cần xem chiều thay đổi của từng điểm khi giải thích sự dịch chuyển."
)
body(
    f"Qua 16 vị trí lưới, {len(province_stats['border'])}/{observed_eligible} tỉnh đổi trạng thái ít nhất một lần. "
    f"Khi bỏ lịch sử của từng tỉnh rồi dựng lại lưới, {province_stats['kept']}/{observed_eligible} tỉnh giữ trạng thái. "
    "Đồng Nai là trường hợp duy nhất chuyển từ trong ra ngoài vùng dày ở phép thử thứ hai."
)
body("**Từ khóa:** STING, phân cụm theo lưới, PAPI.", italic=True, align=WD_ALIGN_PARAGRAPH.LEFT)

front_title("MỤC LỤC")
toc_field()


front_title("DANH MỤC CHỮ VIẾT TẮT")
table(
    ["Ký hiệu", "Giải thích"],
    [
        ["STING", "Statistical Information Grid, lưới thống kê phân cấp"],
        ["PAPI", "Chỉ số Hiệu quả Quản trị và Hành chính công cấp tỉnh"],
        ["BFS", "Breadth-First Search, duyệt theo chiều rộng"],
        ["DFS", "Depth-First Search, duyệt theo chiều sâu"],
        ["ARI", "Độ khớp giữa hai phân hoạch sau hiệu chỉnh theo ngẫu nhiên"],
        ["RI / NMI", "Rand index / Normalized Mutual Information, hai chỉ số so sánh phân hoạch"],
        ["WCSS", "Tổng bình phương khoảng cách từ mỗi điểm tới tâm cụm của nó"],
        ["DB / CH", "Davies–Bouldin / Calinski–Harabasz, hai chỉ số trong của phân cụm"],
        ["PCI / GRDP", "Chỉ số Năng lực cạnh tranh cấp tỉnh / Tổng sản phẩm trên địa bàn"],
        ["CLIQUE", "Phương pháp tìm cụm trong các nhóm chiều của dữ liệu"],
    ],
    widths=[4.4, 12.1],
)

front_title("DANH MỤC HÌNH ẢNH", new_page=False)
_catalog_field("Hình")

front_title("DANH MỤC BẢNG")
_catalog_field("Bảng")

doc.add_section(WD_SECTION_START.NEW_PAGE)



h1("CHƯƠNG 1. ĐẶT VẤN ĐỀ")

h2("1.1. Câu hỏi nghiên cứu")
body(
    "Các quan sát tỉnh–năm tập trung ở đâu khi đặt điểm kiểm soát tham nhũng trong dịch vụ công (4.2) "
    "cạnh điểm y tế công lập (6.1)? Nhóm dùng STING [1] để nhận diện các vùng dày trong không gian hai điểm PAPI. "
    "Khi một tỉnh rời vùng dày, hai điểm của tỉnh đó tăng hay giảm? Kết quả gán nhãn năm 2024 nhạy đến đâu "
    "với vị trí vạch chia và với các quan sát lịch sử của chính tỉnh đó?"
)
h2("1.2. Phạm vi phân tích")
body(
    "Đơn vị phân tích là một tỉnh trong một năm. Dữ liệu PAPI bao phủ 63 tỉnh, thành theo địa giới của bộ dữ liệu "
    "giai đoạn 2011–2024 [2], [3]. Mỗi cụm biểu thị các quan sát có vị trí liên thông trên lưới điểm. "
    "Mã cụm giúp đọc kết quả phân cụm và chọn ca cần đối chiếu với hồ sơ địa phương."
)
body(
    "Báo cáo lần lượt trình bày cơ chế STING, dữ liệu đầu vào, cách chốt cấu hình trước năm đánh giá "
    "và kết quả theo tỉnh. Các đối chiếu hình học, dự báo và nguồn ngoài được dùng để xem giới hạn của cách đọc nhãn."
)

h1("CHƯƠNG 2. THUẬT TOÁN STING")

h2("2.1. Lưới thống kê phân cấp")
body(
    "Wang, Yang và Muntz [1] biểu diễn dữ liệu bằng các ô ở nhiều mức. Tầng thô bao quát toàn miền. "
    "Mỗi lần chia làm các ô nhỏ hơn, giúp truy vấn bỏ qua nhánh ít liên quan và đi sâu vào vùng cần kiểm tra. "
    "Ô có điểm lưu số quan sát, trung bình, độ lệch chuẩn và khoảng giá trị của từng trục."
)
body(
    "Hình 1 dùng 869 quan sát đủ điểm trong giai đoạn 2011–2024 để minh họa ba tầng của lưới. "
    "Lưới tham chiếu dùng để gán nhãn 2024 được dựng riêng trên 808 quan sát đến hết 2023.",
    keep_with_next=True,
)
notebook_figure(main_nb, "Hình 3.1", "Ba tầng của lưới STING trên 869 quan sát PAPI toàn kỳ", 16.2)

h2("2.2. Cách STING chọn và nối các ô")
body(
    "Trước tiên, STING chia đều mỗi trục theo cận của tập dựng lưới. Mỗi dòng tỉnh–năm được đặt vào "
    "một ô. Ở tầng dùng để phân cụm, nhóm giữ các ô có từ năm quan sát lịch sử. Các ô dày nối được "
    "qua cạnh chung nhận cùng nhãn cụm. Mục 2.5–2.8 chỉ ra những bước này trong mã và đối chiếu bằng các ca kiểm thử."
)
h2("2.3. Cài đặt của Nhóm 15 so với STING gốc")
body(
    "Nhóm kế thừa lưới thống kê phân cấp và ý tưởng ghép các ô thành vùng. "
    "Bảng 1 đối chiếu cách cài đặt của nhóm với Mục 3 và Mục 5 của bài báo gốc [1].",
    keep_with_next=True,
)
report_table(
    ["Khía cạnh", "STING gốc [1]", "Cài đặt của Nhóm 15"],
    [
        [
            "Dựng lưới",
            "Tính thống kê ở ô lá rồi tổng hợp lên ô cha. Ô lưu thêm loại phân phối của từng thuộc tính.",
            "`fit()` gán ô ở mỗi tầng nhưng chỉ tính thống kê trực tiếp ở tầng lá bằng một lượt quét, "
            "rồi gộp lên ô cha qua `_aggregate_children()`; chỉ số ô các tầng trên suy từ `idx_child // factor`. "
            "Chỉ số được kẹp và cận ngoài được giữ chính xác để bảo toàn điểm sát biên.",
        ],
        [
            "Chọn ô",
            "Dựa vào điều kiện truy vấn và khoảng tin cậy hoặc khoảng ước lượng để chọn ô liên quan.",
            "`cluster()` chọn ô có đủ điểm ở tầng phân cụm. Phép thử `significance_z` "
            "sàng lọc thêm theo chênh lệch ô con và ô cha. Cấu hình PAPI chính tắt tùy chọn này.",
        ],
        [
            "Truy vấn từ trên xuống",
            "Chỉ xét ô con của các ô liên quan ở tầng trên.",
            "`query_top_down()` xấp xỉ xác suất có ít nhất một điểm trong vùng theo mô hình chuẩn độc lập từng trục. "
            "`log1p` và `expm1` giảm sai số khi xác suất rất nhỏ. Lưới thưa cho phép tra trực tiếp ô con có điểm. "
            "`include_partial=True` cộng thêm ước lượng cho các ô lá cắt biên thay vì loại hẳn.",
        ],
        [
            "Ghép vùng",
            "BFS mở rộng vùng khi mật độ trung bình trong lân cận đạt yêu cầu truy vấn.",
            "DFS nối các ô có ít nhất 5 điểm và chung cạnh. Nối thêm góc chỉ dùng để kiểm tra độ nhạy.",
        ],
        [
            "Gán điểm mới",
            "Trả về các vùng thỏa yêu cầu truy vấn.",
            "`predict()` dùng lưới và bảng nhãn đã chốt để gán điểm năm sau. "
            "Điểm ở ô thưa, ô rỗng hoặc ngoài miền lịch sử nhận nhãn −1.",
        ],
        [
            "Mở rộng nhiều chiều",
            "Minh họa trên hai chiều và nêu khả năng tổng quát hóa lưới.",
            "Lưới nhiều chiều dùng được quy tắc kề theo số trục thay đổi. "
            "`QuantileSTING` chia ô theo phân vị. `SubspaceCLIQUE` dùng phương pháp không gian con của Agrawal và cộng sự [4].",
        ],
    ],
    [3.0, 5.0, 8.5],
    "Đối chiếu STING gốc với cài đặt của Nhóm 15",
    keep_together=True,
)
body(
    "Trong ví dụ ở Mục 5 của bài gốc [1, pp. 190–191], người dùng đặt điều kiện về mật độ, tỷ lệ đối tượng "
    "và diện tích vùng. Nhóm dùng hai trục điểm PAPI, nên hai tỉnh xa nhau về địa lý vẫn có thể cùng cụm. "
    "Ngưỡng 5 do nhóm chọn trên dữ liệu kiểm tra. Bước tạo nhãn chạy độc lập với truy vấn vùng."
)

h2("2.4. Từ lưới thống kê đến nhãn của một tỉnh")
body(
    "**Khi dựng lưới:** Mỗi dòng đủ điểm đi qua ba tầng 1 × 1, 4 × 4 và 16 × 16. "
    "Tầng đầu chứa toàn bộ mẫu. Tầng giữa cho biết các vùng rộng có nhiều hay ít điểm. "
    "Tầng cuối xác định các ô làm đầu vào cho phân cụm. Chỉ những ô có quan sát được lưu. "
    "Khi nêu số ô, báo cáo phân biệt số ô có thể có theo hình học, số ô có điểm và số ô thỏa ngưỡng."
).paragraph_format.keep_together = True
body(
    f"Hình {FIG_NO[0] + 1} cho phép kiểm tra phép đếm trên một lưới 3 × 3 có 15 điểm. "
    "Đọc từ trái sang phải, nhóm chia ô, đếm điểm, chọn các ô có từ ba điểm rồi nối các ô dày chung cạnh.",
    keep_with_next=True,
)
notebook_figure(main_nb, "Hình 1.1", "Cách STING tìm cụm trên lưới 3 × 3 có 15 điểm", 16.2)
body(
    "**Khi tạo cụm:** Từ một ô dày chưa gán, DFS tìm tất cả ô dày có thể đi tới qua cạnh chung. "
    "Một ô thưa nằm giữa hai ô dày làm đứt đường nối ở vị trí đó. Số cụm phụ thuộc cả phân bố "
    "điểm và cách nối. Có thể giữ nguyên tập ô dày nhưng thu được ít cụm hơn khi cho nối chạm góc."
)
body(
    f"**Theo dõi ngăn xếp:** Hình {FIG_NO[0]+1} đánh số ô từ 0 ở góc trái dưới. DFS lấy ô (0, 2) "
    "ra trước, đánh dấu ô (1, 2) rồi đưa ô này vào ngăn xếp. Sau bước 2 không còn ô chờ nên "
    "cụm đầu có 4 + 3 = 7 điểm. DFS bắt đầu lại ở (2, 0), đi đến (2, 1) và kết thúc cụm thứ hai "
    "với 3 + 4 = 7 điểm. Ô có một điểm dưới ngưỡng 3 nên không tham gia duyệt."
)
notebook_figure(main_nb, "Hình 1.2", "Bốn bước duyệt DFS trên các ô dày. Viền cam đánh dấu ô đang xét", 16.2)
body(
    "**Khi gán điểm:** Nhóm chuẩn hóa điểm của tỉnh bằng tham số lịch sử rồi tra chỉ số ô. "
    "Nếu cặp điểm nằm trong một ô dày, tỉnh nhận nhãn vùng liên thông chứa ô đó. Nếu ô thưa "
    "hoặc rỗng, tỉnh nhận nhãn −1. Điểm ngoài miền lịch sử cũng nhận −1, với lý do riêng. "
    "Dòng thiếu điểm được ghi trước khi gán để người đọc biết vì sao tỉnh chưa có nhãn."
)

h2("2.5. Dựng lưới và bảo toàn thống kê khi gán ô")
body(
    "Mục 3.1–3.2 của Wang, Yang và Muntz [1] mô tả lưới chữ nhật phân cấp. Bài báo tính số "
    "đối tượng, trung bình, độ lệch chuẩn và cực trị trực tiếp ở ô lá rồi tổng hợp lên ô cha. "
    "Mỗi thuộc tính số còn có thông tin về dạng phân phối để phục vụ truy vấn. Trong mã của nhóm, "
    "`fit()` xác định cận theo dữ liệu đầu vào. `_build_grid()` gán ô cho mọi tầng, "
    "tính thống kê tầng lá trực tiếp từ dữ liệu bằng một lượt quét, rồi gộp các tầng trên "
    "từ ô con qua `_aggregate_children()`, đúng cơ chế tổng hợp từ dưới lên của bài báo."
)
code_excerpt(
    "leaf_level = self.n_levels - 1\n"
    "leaf_res = self.factor ** leaf_level\n"
    "leaf_idx, leaf_flat = self._assign(X, leaf_res)\n"
    "self._point_idx_[leaf_level] = leaf_idx\n"
    "self._flat_[leaf_level] = leaf_flat\n"
    "self.cells_[leaf_level] = self._accumulate(\n"
    "    X, leaf_flat, leaf_res, leaf_level\n"
    ")\n"
    "for level in range(leaf_level - 1, -1, -1):\n"
    "    res = self.factor ** level\n"
    "    idx = self._point_idx_[level + 1] // self.factor\n"
    "    flat = np.ravel_multi_index(\n"
    "        tuple(idx[:, k] for k in range(self.n_dims_)), (res,) * self.n_dims_\n"
    "    )\n"
    "    self._point_idx_[level] = idx\n"
    "    self._flat_[level] = flat\n"
    "    step = (self.bounds_max_ - self.bounds_min_) / res\n"
    "    by_parent: dict[tuple[int, ...], list[Cell]] = {}\n"
    "    for child_key, child in self.cells_[level + 1].items():\n"
    "        parent_key = tuple(c // self.factor for c in child_key)\n"
    "        by_parent.setdefault(parent_key, []).append(child)\n"
    "    self.cells_[level] = {\n"
    "        parent_key: self._aggregate_children(\n"
    "            children, level, parent_key, res, step=step\n"
    "        )\n"
    "        for parent_key, children in by_parent.items()\n"
    "    }"
)
body(
    "`_assign()` xác định ô theo từng trục. Khi điểm nằm đúng cận trên, phép lấy "
    "phần nguyên có thể cho chỉ số bằng số khoảng. `np.clip()` đưa chỉ số đó về ô cuối, "
    "nên điểm cực đại được tính đúng một lần. Sau đó, `np.ravel_multi_index()` đổi bộ chỉ số "
    "thành một khóa số nguyên để nhóm các điểm cùng ô. `_accumulate()` ở tầng lá sắp theo khóa, chia "
    "ở vị trí khóa đổi rồi tính trực tiếp `count`, `mean`, `std`, `min_` và `max_`. "
    "Độ lệch chuẩn dùng mẫu số là số điểm trong ô. Từ điển chỉ chứa những ô có quan sát."
)
code_excerpt(
    "span = self.bounds_max_ - self.bounds_min_\n"
    "span[span == 0.0] = 1.0\n"
    "idx = np.floor((X - self.bounds_min_) / span * res).astype(np.int64)\n"
    "np.clip(idx, 0, res - 1, out=idx)"
)
body(
    "Cận hình học `bounds_min` và `bounds_max` khác với cực trị điểm được lưu trong "
    "`min_` và `max_`. Hàm tích lũy gán trực tiếp cận ngoài cho ô đầu và ô cuối. "
    "Điều này giữ cho truy vấn phủ toàn lưới bao gồm các ô sát mép ngay cả khi phép nhân "
    "bề rộng ô có sai số làm tròn. Với trục hằng, mã dùng độ rộng dự phòng để tránh chia cho 0."
)
body(
    "Nhóm kiểm tra một lưới có bốn điểm ở mỗi góc đối diện, một điểm đúng biên trên và "
    "một bộ 300 điểm ba chiều. Với bộ 300 điểm, nhóm lọc lại từng ô rồi tính bằng NumPy để "
    "đối chiếu cả năm thống kê ở mọi tầng. Ca trục hằng ở mức 10¹⁶ xác nhận hai điểm huấn luyện "
    "vẫn được gán đúng, kể cả khi cộng độ rộng đơn vị bị làm tròn về cận ban đầu."
)

h2("2.6. Lọc ô dày và duyệt sâu để tạo cụm")
body(
    "Ở tầng được chọn, `cluster()` lập tập các ô dày `dense_set`. Hàm `_is_dense()` "
    "giữ các ô có ít nhất 5 điểm. "
    "`significance_z` mặc định tắt trong phân tích chính. Khi bật, mã còn yêu cầu chênh lệch "
    "tuyệt đối giữa trung bình ô con và ô cha vượt ngưỡng theo ít nhất một trục. "
    "Mức so sánh dùng độ lệch chuẩn ô cha chia căn bậc hai số điểm ô con. "
    "Nhóm đánh giá bộ lọc này trong phép thử độ nhạy ở mục 6.8.",
    align=WD_ALIGN_PARAGRAPH.LEFT,
)
code_excerpt(
    "while stack:\n"
    "    cur = stack.pop()\n"
    "    for nb in self._neighbors(cur, res, connectivity):\n"
    "        if nb in dense_set and nb not in label_of:\n"
    "            label_of[nb] = comp\n"
    "            stack.append(nb)"
)
body(
    "Trong hai chiều, `connectivity=1` cho phép thay đổi một chỉ số ô một đơn vị. "
    "`connectivity=2` có thêm lượt thay đổi đồng thời cả hai chỉ số, nên nối được các ô "
    "chạm góc. DFS đánh dấu ô ngay khi đưa vào ngăn xếp, nhờ vậy mỗi ô dày chỉ được mở rộng "
    "một lần. Cụm là tập ô dày có đường đi với quy tắc kề đã định. Nhãn số được tạo theo "
    "thứ tự duyệt các ô bắt đầu, nên nhãn lớn hơn không mang ý nghĩa xếp hạng."
)
body(
    "Mục 5 của bài báo gốc [1] dùng các ô phù hợp điều kiện truy vấn rồi mở rộng vùng bằng "
    "duyệt theo chiều rộng (BFS), với khoảng lân cận phụ thuộc mật độ yêu cầu và kích thước ô. "
    "Ở mã của nhóm, tiêu chí chọn ô và quy tắc kề được ấn định trước, rồi DFS tìm thành phần "
    "liên thông. Mục 9.1b của notebook mở rộng dựng lại lưới bằng histogram hai chiều. BFS và DFS "
    "khớp từng tập ô khi giữ cùng quy tắc kề. "
    "Trên 808 điểm lịch sử, chỉ riêng việc cho phép nối qua góc đã làm ba cụm nhập thành một, dù cả 56 ô dày vẫn giữ nguyên (Mục 6.5)."
)
body(
    "Ca `test_connectivity_semantics` đặt ba điểm vào mỗi ô của hai ô chạm góc. "
    "Kề cạnh cho hai cụm, kề cả góc cho một cụm, cả sáu điểm vẫn được gán. "
    "Kết quả này giải thích một hiện tượng quan sát được ở lưới PAPI. "
    "Giữ nguyên tập ô dày nhưng cho phép nối góc có thể làm giảm số cụm mà độ phủ năm 2024 giữ nguyên."
)

h2("2.7. Tra nhãn trên lưới đã dựng và xử lý điểm ngoài miền")
code_excerpt(
    "in_support = self._in_training_support(X)\n"
    "preds = np.full(X.shape[0], -1, dtype=int)\n"
    "if np.any(in_support):\n"
    "    _, flat = self._assign_for_level(X[in_support], self.cluster_level_)\n"
    "    preds[in_support] = [\n"
    "        self._cell_comp_.get(int(f), -1) for f in flat\n"
    "    ]"
)
body(
    "Trước khi gán nhãn, `predict()` kiểm tra số chiều và yêu cầu lưới đã qua `cluster()`. "
    "Hàm `_in_training_support()` kiểm tra từng tọa độ có hữu hạn và nằm trong khoảng "
    "từ cực tiểu đến cực đại đã quan sát ở ô gốc hay không. Chỉ những điểm đạt điều kiện "
    "mới được đưa vào `_assign_for_level()`. Nhờ thứ tự này, "
    "điểm ở ngoài miền không bị kẹp nhầm vào ô cuối. Với trục hằng, phép kiểm tra vẫn dùng "
    "giá trị đã quan sát dù cận hình học có thể đã được nới khi dựng lưới.",
    align=WD_ALIGN_PARAGRAPH.LEFT,
)
body(
    "`_cell_comp_` chỉ có khóa của ô dày đã được gán cụm. Một điểm trong miền nhận −1 "
    "khi khóa ô thưa hoặc ô rỗng không có trong từ điển. Điểm ngoài miền hoặc chứa NaN/inf "
    "giữ nhãn khởi tạo −1 ở mức API. Khi lập báo cáo PAPI, nhóm xác định riêng các tỉnh "
    "thiếu điểm trước khi gọi hàm gán. Do đó 13 tỉnh ngoài vùng dày thuộc mẫu 61 tỉnh đủ "
    "điểm, còn hai tỉnh thiếu dữ liệu không được tính vào tỷ lệ này."
)
body(
    "Nhóm cố định lưới và nhãn từ dữ liệu đến hết năm 2023. Để mô tả năm 2024, nhóm dùng "
    "điểm 4.2 và 6.1 quan sát được. Trong thí nghiệm dự báo, hai điểm này do mô hình hồi quy "
    "ước lượng. Cả hai trường hợp đều tra nhãn trên cùng một lưới, giữ nguyên số đếm và cận."
)
body(
    "Nhóm kiểm tra hai trường hợp biên. "
    "`test_predict_out_of_support_returns_noise` xác nhận điểm ngoài miền nhận −1. "
    "`test_refit_requires_fresh_clustering` xác nhận `fit()` xóa nhãn cũ, nên phải tạo cụm lại trước khi gán điểm mới.",
    align=WD_ALIGN_PARAGRAPH.LEFT,
).paragraph_format.keep_together = True

h2("2.8. Truy vấn thống kê và phạm vi của phép đối chiếu")
body(
    "`query_rect()` duyệt các ô có điểm ở tầng yêu cầu và giữ ô nằm trọn trong hộp. "
    "`_merge_cells()` cộng số điểm, gộp trung bình theo trọng số và cộng độ phân tán "
    "trong từng ô với phần chênh lệch giữa các trung bình ô. Phép gộp dùng một mốc dịch "
    "để ổn định khi tọa độ rất lớn nhưng sai khác giữa các điểm nhỏ. Đếm trực tiếp các "
    "điểm trong hộp trả lời câu hỏi khác vì có thể tính thêm điểm từ ô cắt biên."
)
body(
    "`query_top_down()` đi từ ô gốc, bỏ nhánh không giao hộp theo cận hình học hoặc cực trị "
    "quan sát. Các nhánh giao biên ở tầng trên còn qua phép tỉa theo xác suất. "
    "`_cell_rect_prob()` nhân xác suất biên dựa trên phân phối chuẩn của từng trục. "
    "Từ xác suất một điểm rơi vào hộp, `_any_in_rect_prob()` ước lượng xác suất có ít "
    "nhất một điểm trong ô rơi vào hộp, và nhánh bị tỉa khi giá trị thấp hơn `1 - confidence`. "
    "Hàm này tính bằng `log1p` và `expm1` để giảm sai số triệt tiêu khi xác suất "
    "một điểm rất nhỏ. Đây là phép xấp xỉ riêng của cài đặt. Mục 5 trong bài báo [1] xét khoảng tin cậy "
    "hoặc khoảng ước lượng của tỷ lệ thỏa điều kiện truy vấn theo loại phân phối."
)
code_excerpt(
    "p_one = self._cell_rect_prob(cell, lo, hi)\n"
    "p_any = self._any_in_rect_prob(p_one, cell.count)\n"
    "if not inside and p_any < (1.0 - confidence):\n"
    "    pruned_cells += 1\n"
    "    continue"
)
body(
    "Trong ca giả lập 240 điểm Gauss, truy vấn hộp từ 3 đến 7 trên cả hai trục cho 119 điểm "
    "ở hai hàm. Số điểm, trung bình, độ lệch chuẩn và cực trị cùng khớp. "
    "Truy vấn từ trên xuống ghi nhận 21 lượt xét ô và tỉa 3 nhánh trong phép thử này. "
    "Trong ca ô hiếm có 102 điểm, `query_rect()` nhận đủ hai điểm thuộc ô nằm trọn "
    "trong hộp. Tỉa xác suất ở `confidence=0.95` bỏ qua ô này, còn `confidence=1.0` "
    "giữ đủ hai điểm. Trên PAPI với hộp từ 0 đến 2,5 trên cả hai trục đã chuẩn hóa, tổng hợp ô "
    "cho 322 điểm và đếm trực tiếp cho 348 điểm. Chênh 26 điểm đến từ các ô cắt biên."
)
body(
    "Mục 6 của bài báo [1] phân tích chi phí truy vấn O(K) khi cấu trúc phân cấp "
    "đã có sẵn, với K là số ô ở tầng đáy và các giả thiết về lân cận. Mã nhóm "
    "còn có chi phí dựng lưới. `fit()` gán ô ở các tầng, nhóm quan sát ở tầng lá "
    "rồi gộp thống kê từ dưới lên cho các tầng trên. "
    "`cluster()` duyệt các ô có điểm, sắp thứ tự ô dày và tra tối đa bốn ô kề mỗi ô "
    "trong cấu hình hai chiều chính, sau đó gán nhãn cho các dòng lịch sử. "
    "`query_rect()` quét các ô có điểm của tầng đích. Số ô duyệt trong `query_top_down()` "
    "phụ thuộc hộp truy vấn, nhánh bị tỉa và cách lấy ô con. Phép thử trong đồ án ghi nhận "
    "số ô đã duyệt và đối chiếu kết quả truy vấn. So sánh thời gian chạy cần một thiết kế đo riêng."
)

h1("CHƯƠNG 3. DỮ LIỆU VÀ TIỀN XỬ LÝ")

h2("3.1. Nguồn và chất lượng dữ liệu")
body(
    "Nhóm đọc 14 bảng tính PAPI của CECODES, VFF-CRT, RTA và UNDP [2], [3]. Dữ liệu 2011–2019 trình bày "
    "tỉnh theo hàng, còn dữ liệu 2020–2024 trình bày tỉnh theo cột. Nhóm đưa về một dòng cho mỗi mã tỉnh–năm. "
    "Phần giao với Mendeley Data [5] khớp 5.118 giá trị số trên 756 khóa tỉnh–năm."
)
body(
    f"Panel 2011–2024 có {len(panel_rows)} dòng, gồm cả các dòng thiếu điểm. Phân tích mô tả toàn kỳ dùng "
    f"{len(labeled_rows)} dòng đủ hai điểm. Nhóm dùng {len(history)} dòng đủ điểm đến hết năm 2023 để ước lượng "
    f"bộ chuẩn hóa và dựng lưới tham chiếu. Trong năm 2024, {observed_eligible} tỉnh đủ điểm để gán lên "
    f"lưới này. Đối chiếu chuyển trạng thái dùng {paired_count} tỉnh đủ điểm ở cả hai năm 2023 và 2024."
)

h2("3.2. Các quyết định tiền xử lý")
body(
    "Nhóm chạy sáu bước từ bảng tính gốc đến ma trận đưa vào STING. Mỗi bước có dữ liệu đầu vào, "
    "quy tắc xử lý và kết quả kiểm tra trong notebook tiền xử lý."
)
body(
    "**1. Kiểm tra trùng và chuẩn hóa khóa:** Loại bản sao toàn dòng trước, rồi ánh xạ tên tỉnh cũ "
    "sang mã tỉnh theo bảng đối chiếu 63 tỉnh. Nếu hai dòng còn trùng mã tỉnh và năm nhưng khác nội dung, "
    "mã dừng để kiểm tra nguồn. Tập gốc chạy qua bước này với 882 khóa duy nhất."
)
body(
    "**2. Tách điểm thiếu khỏi điểm thật:** Nhóm đổi 109 mã điểm 0 thành giá trị thiếu trong các "
    "cột chỉ tiêu. Trên 37 cột điểm có 4.284 ô thiếu ngoài kỳ thu thập và 365 ô thiếu trong kỳ. "
    "Giữ các ô thiếu trong bảng giúp truy xuất nguồn và tránh đưa điểm giả vào lưới. "
    "Lệnh dưới đây tác động trên cột điểm, giữ các trường như mã tỉnh và năm."
)
code_excerpt(
    'cols = ctx["score_cols"]\n'
    'missing_before = df[cols].isna().sum()\n'
    'zeros = df[cols].eq(0)\n'
    'n_zero = int(zeros.sum().sum())\n'
    'df[cols] = df[cols].mask(zeros)'
)
body(
    "**3. Đối chiếu thang điểm:** Nhóm kiểm tra tập mã tỉnh và miền điểm theo tài liệu từng năm. "
    "Cột có trung bình năm đổi quá 0,25 điểm được gắn cờ để đối chiếu bảng tính. "
    "Chỉ tiêu 5.4 đổi thang năm 2021, còn 4.2 và 6.1 giữ cùng thang danh nghĩa. "
    "Khi chọn cặp, kiểm tra bước nhảy chỉ dùng dữ liệu đến 2020. Khi tái lập lưới đã chốt, "
    "mã kiểm tra lại trên dữ liệu đến 2023."
)
body(
    f"**4. Đánh dấu cực trị:** Trên hai trục lịch sử có {count_word(prep_outlier_n)} dòng với ít nhất một điểm cách trung bình "
    f"quá ba độ lệch chuẩn. Nhóm giữ các điểm hợp lệ để bảo toàn biên. Có {history_noise_full}/{history_n} dòng ngoài vùng dày "
    f"khi giữ đủ mẫu. Bỏ {count_word(prep_outlier_n)} điểm rồi dựng lưới lại cho {history_noise_kept}/{history_kept_n}. "
    "Điền trung vị cho 160/819 nhưng dùng "
    "mẫu đã tăng thêm 11 dòng. Mục 3.5 minh họa lý do các con số thay đổi."
)
body(
    "**5. Tích hợp bảng tỉnh–năm:** Ghép thông tin tỉnh từ bảng danh mục theo mã rồi sắp theo mã tỉnh "
    "và năm. Đầu ra có 882 dòng và 41 cột. Bảng giữ 13 dòng thiếu ít nhất một trong hai điểm chính, "
    "nên phép ghép và thống kê thiếu vẫn kiểm lại được trên đủ 63 tỉnh."
)
body(
    "**6. Chọn dòng đủ hai điểm và chuẩn hóa:** Từ bảng tích hợp, tạo hai tập riêng. "
    "Dùng 808 dòng đủ điểm đến hết 2023 để học bộ chuẩn hóa và dựng lưới. Với 61 tỉnh đủ điểm "
    "năm 2024, áp dụng lại bộ chuẩn hóa rồi tra ô trên lưới giữ cố định. Điểm năm 2024 "
    "được dùng để đánh giá vị trí của tỉnh sau khi cấu hình và cận lưới đã chốt."
)
code_excerpt(
    "sc = StandardScaler().fit(tr)\n"
    "X_train = sc.transform(tr)\n"
    "X_holdout = sc.transform(te) if not te.empty else np.empty((0, len(feats)), dtype=float)"
)
h2("3.3. Kiểm tra đầu vào và dữ liệu thiếu")
score_columns_in_panel = [column for column in panel_rows[0] if column.startswith(("d", "sd_"))]
missing_by_axis = [sum(row[axis] == "" for row in panel_rows) for axis in axes]
total_score_missing = sum(row[column] == "" for row in panel_rows for column in score_columns_in_panel)
body(
    f"Hình {FIG_NO[0] + 1} đối chiếu lượng dữ liệu thiếu và sự thay đổi trung bình theo năm. "
    "Ở khung trái, phần xám là ô chưa thuộc kỳ thu thập. Phần màu cam là ô thiếu trong kỳ thu thập. "
    "Ở khung phải, chỉ tiêu 5.4 có thay đổi thang được xác nhận. Bước giảm của 2.1 chỉ là cờ rà soát. "
    "Hai đường còn lại là 4.2 và 6.1.",
    keep_with_next=True,
)
notebook_figure(prep_nb, "Hình 2.1", "Ô thiếu theo kỳ thu thập và biến động trung bình của bốn chỉ tiêu", 16.3)
body(
    "Cần phân biệt ô thiếu trong bảng và dòng đủ điều kiện phân cụm. "
    f"Toàn bộ {len(score_columns_in_panel)} cột điểm có {format(total_score_missing, ',').replace(',', '.')} ô thiếu. "
    f"Riêng hai cột phân cụm, 4.2 thiếu {missing_by_axis[0]} ô và 6.1 thiếu {missing_by_axis[1]} ô. "
    f"Các ô thiếu này nằm trên {len(panel_rows) - len(labeled_rows)} dòng vì một dòng có thể thiếu cả hai điểm. "
    "Năm 2024, Vĩnh Phúc và Tiền Giang được ghi nhận thiếu điểm. "
    "STING chỉ gán nhãn ngoài vùng dày sau khi có đủ tọa độ để tra lưới."
)
body(
    "Metadata cho biết tiểu chỉ tiêu 5.4 đổi thang từ 0,25–2,50 sang 0,33–3,33 từ năm 2021. "
    "Cặp 4.2–6.1 giữ cùng thang danh nghĩa trong dữ liệu đã đối chiếu. "
    "Phép rà soát chênh lệch trung bình giữa hai năm liền kề giúp phát hiện điểm cần đọc lại workbook. "
    "Nhóm dùng kết quả rà soát từ 2011–2020 khi chọn đặc trưng, sau đó chạy lại kiểm tra trên tập lịch sử 2011–2023."
)

h2("3.4. Chuẩn hóa hai trục và đối chiếu bằng số")
body(
    "Nhóm đưa từng cột về z-score bằng cách trừ trung bình lịch sử rồi chia cho độ lệch chuẩn lịch sử. "
    f"Hình {FIG_NO[0] + 1} giúp đọc hai quyết định đi kèm phép chuẩn hóa: kiểm tra tương quan giữa các "
    "chỉ tiêu ứng viên, và giữ các điểm hợp lệ ở gần biên của lưới.",
    keep_with_next=True,
)
notebook_figure(prep_nb, "Hình 4.1", "Tương quan tám chỉ tiêu và ảnh hưởng của điểm cực trị lên biên lưới", 16.2)
body(
    "Ở khung trái, đọc hàng và cột tương ứng để tra hệ số Pearson trên các dòng lịch sử đủ điểm "
    "cho từng cặp. Ở khung phải, các dấu hình thoi là bảy trong 808 điểm có ít "
    "nhất một trục vượt ba độ lệch chuẩn. Đường bao màu xanh biểu thị miền mới nếu bỏ các điểm này. "
    "Biên đổi làm tọa độ tương đối trong lưới đổi, kể cả với những quan sát còn nguyên điểm gốc."
)
body(
    "Notebook tiền xử lý tính lại tham số từ đúng các dòng đến hết năm 2023 rồi đối chiếu với tệp bộ chuẩn hóa đã lưu. "
    "Năm 2024 chỉ được biến đổi với các tham số đó. Nhờ giữ nguyên hệ tọa độ, một điểm ở cùng vị trí "
    "sẽ tra vào cùng ô khi đối chiếu hai năm, miễn là dùng đúng lưới tham chiếu."
)

h2("3.5. Độ nhạy với cách xử lý điểm đầu vào")
body(
    "Nhóm giữ nguyên độ phân giải 16 × 16, ngưỡng đếm và cách nối ô trong phép thử tiền xử lý. "
    f"Hình {FIG_NO[0] + 1} cho thấy tập điểm và khung lưới thay đổi ra sao khi loại cực trị, điền trung vị "
    "hoặc biến đổi các giá trị đầu vào theo phân vị. Ba khung đầu dùng tọa độ z-score, khung cuối dùng tọa độ phân vị.",
    keep_with_next=True,
)
notebook_figure(prep_nb, "Hình 4.2", "Bốn phương án tiền xử lý trên lưới STING lịch sử", 16.2)
body(
    f"Phương án chính giữ {history_n} dòng, trong đó {history_noise_full} dòng ngoài vùng dày. "
    f"Bỏ {count_word(prep_outlier_n)} điểm cực trị làm cận lưới "
    f"co lại và đưa {history_noise_kept} trong {history_kept_n} dòng vào nhóm ngoài vùng dày. "
    "Điền trung vị đưa thêm 11 dòng, cho "
    "160 trong 819 dòng ngoài vùng dày. Đọc tỷ lệ cần đi kèm mẫu số vì hai lần xử lý thay đổi tập quan sát."
)
body(
    "Điểm gốc, z-score và Min–Max cho cùng vị trí ô trên 808 quan sát. Khi biên lưới "
    "được dựng lại theo từng thang, phép biến đổi affine tăng dần trên mỗi trục dịch và co giãn cả điểm lẫn vạch chia. "
    "Biến đổi theo phân vị làm đổi khoảng cách tương đối giữa các điểm. Trong phép thử này, "
    "nó tạo 24 cụm, đưa 403 quan sát ra ngoài vùng dày và chỉ giữ 9 vị trí ô so với z-score."
)
body(
    "Các phép thử cho thấy kết quả phân cụm nhạy với tập quan sát dùng để dựng lưới. Nhóm giữ các điểm "
    "cực trị hợp lệ và bảo toàn trạng thái thiếu của dữ liệu. Mục 5.2 giải thích vì sao vẫn có điểm "
    "ngoài vùng dày sau tiền xử lý."
)

h1("CHƯƠNG 4. THIẾT KẾ THỰC NGHIỆM")

h2("4.1. Vì sao chọn hai chỉ tiêu 4.2 và 6.1")
config_trials = read_csv("results/predict_config_search.csv")
accepted_trials = [row for row in config_trials if row["pass"] == "True"]
selected, runner_up = accepted_trials[:2]
assert selected["features"] == "+".join(axes)
assert int(selected["min_count"]) == min_count
runner_up_axes = "–".join(axis.removeprefix("sd_").replace("_", ".") for axis in runner_up["features"].split("+"))
body(
    "**Sàng lọc:** Nhóm bắt đầu từ tám tiểu chỉ tiêu ứng viên, kiểm tra bước nhảy trung bình năm "
    "trên dữ liệu 2011–2020 rồi thử từng cặp đủ dữ liệu. Cả 4.2 và 6.1 giữ thang danh nghĩa 0,25–2,50. "
    "Trục 4.2 đo kiểm soát tham nhũng trong cung ứng dịch vụ công, còn trục 6.1 đo y tế công lập. "
    "Giữ điểm của từng chỉ tiêu trên một trục giúp đọc trực tiếp vị trí của các tỉnh trên lưới."
).paragraph_format.keep_together = True
body(
    f"**Chọn cấu hình:** Trong {len(config_trials)} tổ hợp cặp chỉ tiêu và lưới, {len(accepted_trials)} đạt "
    "đồng thời bốn điều kiện để được xếp hạng. Cấu hình cần có 2–6 cụm, tối đa 25% quan sát lịch sử ngoài vùng dày, cụm lớn nhất "
    "chiếm tối đa 85% mẫu dựng thử và ít nhất 75% quan sát 2021–2022 được gán vào cụm. "
    f"Cặp 4.2–6.1 với lưới {resolution} × {resolution}, ngưỡng {min_count} và kề cạnh đạt điểm tổng hợp cao nhất "
    f"trong số đạt điều kiện ({vi(selected['score'], 4)}). Cặp {runner_up_axes} kế tiếp đạt {vi(runner_up['score'], 4)}."
)
body(
    "Điểm xếp hạng lấy độ phủ năm 2021–2022 làm cơ sở, rồi trừ điểm khi tỷ lệ ngoài vùng dày "
    "hoặc tỷ trọng cụm lớn nhất cao, hoặc số cụm xa mốc ba. Điểm được cộng nếu nhãn trên tập chấm "
    "giữ nguyên khi tăng hoặc giảm ngưỡng một điểm. Cấu hình chọn không nhận điểm cộng này. "
    "Thứ hạng 0,6213 vì vậy có ý nghĩa trong phạm vi các cấu hình đã thử và tiêu chí đã đặt."
)
body(
    f"Trên {int(prep_input.loc[prep_input.year.le(2020), list(axes)].dropna().shape[0])} dòng dựng thử, "
    f"cấu hình này tạo {selected['k']} cụm, có {vi(100 * float(selected['noise_train']), 1)}% "
    "ngoài vùng dày. Trên 2021–2022, độ phủ là "
    f"{vi(100 * float(selected['coverage_2021_2022']), 1)}%. "
    "Sau khi chốt cặp và cấu hình, nhóm dựng lại lưới đến hết 2023 và dành năm 2024 để gán nhãn."
)

h2("4.2. Đánh giá trên cùng hệ lưới")
# Chọn theo thời kỳ của lưới tham chiếu. Tập giao toàn kỳ có cả năm 2024.
shared_silhouette = pd.read_csv(ROOT / "results/rigor_unsupervised_baselines.csv")
shared_silhouette = shared_silhouette.loc[
    shared_silhouette["section"].eq("common_sample_silhouette")
    & shared_silhouette["dataset"].eq("2011-2023 (n=808)")
].set_index("method", verify_integrity=True)
shared_n = int(shared_silhouette["n_common"].unique().item())
shared_scores = shared_silhouette["silhouette_common"]
body(
    "Sau thử nghiệm giả lập, nhóm so sánh năm thuật toán trên 808 quan sát PAPI giai đoạn 2011–2023. "
    f"Có {shared_n} điểm được cả STING và DBSCAN [6] gán vào cụm. Trên cùng tập giao này, "
    f"Silhouette [7] của STING là {vi(shared_scores['STING (3/4/5/2)'])}, "
    f"K-Means [8] (k = 2) đạt {vi(shared_scores['KMeans (k=2)'])}, "
    f"Ward (k = 3) đạt {vi(shared_scores['Agglomerative Ward (k=3)'])}, "
    f"GMM (k = 3) đạt {vi(shared_scores['GMM full (k=3)'])} và "
    f"DBSCAN đạt {vi(shared_scores['DBSCAN (eps=0.2, min_samples=5)'])}. "
    "Mục 5.9 tính trên mẫu riêng của từng thuật toán. Bảng 3.2 trong notebook dùng 680 điểm chung "
    "của toàn kỳ 2011–2024, bao gồm cả năm 2024."
)
body(
    f"Hình {FIG_NO[0] + 1} minh họa riêng STING và K-Means trên 869 điểm toàn kỳ. "
    "Khung trái có một vùng dày lớn và hai cụm nhỏ. Khung phải cho thấy K-Means chia các điểm "
    "thành hai nhóm dựa trên vị trí tương đối với tâm cụm.",
    keep_with_next=True,
)
notebook_figure(main_nb, "Hình 3.4", "Phân hoạch STING và K-Means trên 869 quan sát PAPI", 16.0)
body(
    "K-Means gán nhãn cho cả 869 điểm. STING để 171 điểm ngoài vùng dày và cho phép truy lại "
    "các ô đã dẫn đến nhãn. Silhouette đo mức tách cụm theo khoảng cách. Mục đích của STING trong đồ án "
    "là xác định vùng dày và giải thích được những trường hợp ở ô thưa hoặc ô rỗng."
)

h2("4.3. Các cặp chỉ tiêu cạnh tranh")
selection_history = prep_input.loc[prep_input.year.le(2020), list(axes)].dropna()
selection_validation = prep_input.loc[prep_input.year.between(2021, 2022), list(axes)].dropna()
historical_corr = selection_history.corr().iloc[0, 1]
body(
    "Một cặp trục giữ được cách giải thích trực tiếp trên mặt phẳng. Mỗi điểm mang đồng thời hai "
    "tọa độ là điểm 4.2 và 6.1 của cùng một tỉnh trong cùng một năm. "
    f"Trên {len(selection_history)} dòng đủ điểm đến hết 2020, tương quan Pearson giữa hai cột là "
    f"{vi(historical_corr)}. Trong mẫu này, các dòng có điểm 4.2 cao thường cũng có điểm 6.1 cao. "
    "Nhóm chấm cả cặp chỉ tiêu và cấu hình lưới vì cùng hai cột có thể cho kết quả khác khi đổi cách chia ô."
)
body(
    f"Bảng {TABLE_NO[0] + 1} trình bày toàn bộ bốn cấu hình đạt bộ lọc trong phép quét ban đầu. "
    "Độ phủ là tỷ lệ quan sát đủ điểm năm 2021–2022 được gán vào một cụm của lưới dựng đến 2020. "
    "Tỷ lệ ngoài vùng dày và tỷ trọng cụm lớn nhất tính riêng trên mẫu dựng thử của từng cặp.",
    keep_with_next=True,
)
report_table(
    ["Cặp chỉ tiêu", "Lưới", "Ngưỡng ô dày", "Số cụm", "Ngoài vùng dày", "Cụm lớn nhất", "Độ phủ", "Điểm"],
    [
        [
            " và ".join(item.removeprefix("sd_").replace("_", ".") for item in row["features"].split("+")),
            f'{int(row["factor"]) ** int(row["level"])} × {int(row["factor"]) ** int(row["level"])}',
            row["min_count"], row["k"], f'{vi(100 * float(row["noise_train"]), 1)}%',
            f'{vi(100 * float(row["largest_share"]), 1)}%',
            f'{vi(100 * float(row["coverage_2021_2022"]), 1)}%', vi(row["score"], 4),
        ]
        for row in accepted_trials
    ],
    [2.8, 1.6, 1.9, 1.5, 2.3, 2.2, 1.9, 2.3],
    "Các tổ hợp qua bộ lọc chọn cặp chỉ tiêu và lưới",
    keep_together=True,
)
body(
    "Cặp 4.2 và 6.1 có độ phủ cao nhất trong bốn tổ hợp đạt điều kiện và tỷ trọng cụm lớn nhất thấp nhất "
    "khi tính trên toàn mẫu dựng thử. Cặp 1.3 và 6.3 có ít điểm ngoài vùng dày hơn. "
    "Thứ hạng tổng hợp phản ánh các đánh đổi giữa độ phủ, số cụm, mức tập trung và tỷ lệ ngoài vùng dày. "
    "Trong bộ lọc ban đầu, cấu hình chỉ tạo một cụm từng đạt điểm 0,8400 nhờ gán được mọi quan sát, "
    "nhưng bị loại vì không đủ số cụm và vượt giới hạn tỷ trọng cụm lớn nhất."
)
body(
    "Khi đọc kết quả lựa chọn, cần lưu ý mẫu số của tỷ trọng cụm lớn nhất. "
    "Trong mẫu dựng thử của cấu hình được chọn, cụm lớn có 453 trên 626 điểm. "
    "Nếu chỉ tính 474 điểm đã vào cụm, tỷ trọng tương ứng là 95,6%. "
    "Giới hạn về cân bằng cụm vì vậy được kiểm tra riêng ở chương độ nhạy. "
    "Kết quả trên bảng thể hiện điều kiện và phạm vi cấu hình nhóm thực sự đã quét."
)

h2("4.4. Tách chọn cấu hình, dựng lưới và đánh giá năm 2024")
body(
    f"Ở giai đoạn chọn cấu hình, cặp 4.2 và 6.1 có {len(selection_history)} dòng dựng thử và "
    f"{len(selection_validation)} dòng ở hai năm chấm. Cấu hình được chọn gán "
    f"{round(float(selected['coverage_2021_2022']) * len(selection_validation))}/{len(selection_validation)} "
    "quan sát vào cụm trên lưới dựng thử. "
    "Đại lượng này đo khả năng bao phủ của vùng dày theo thời gian. "
    "Phép chấm dùng nhãn do chính lưới tạo ra, vì vậy độ phủ được đọc như một đặc trưng của cấu hình phân cụm."
)
body(
    f"Sau khi chọn cặp và cấu hình, nhóm bổ sung dữ liệu đến hết 2023 và dựng lưới tham chiếu trên {len(history)} dòng. "
    f"Lưới này được giữ cố định để gán {observed_eligible} tỉnh đủ hai điểm năm 2024. "
    f"Khi lập bảng chuyển trạng thái, nhóm tiếp tục yêu cầu đủ điểm ở cả 2023 và 2024, còn {paired_count} tỉnh. "
    "Ví dụ Quảng Ninh nằm ngoài tập ghép do thiếu điểm năm 2023 và vẫn được gán bằng điểm quan sát năm 2024."
)
body(
    "Phép đánh giá giả lập có nhãn sinh biết trước nên dùng ARI để kiểm tra khả năng khôi phục cụm. "
    "Dữ liệu PAPI có điểm quan sát và chưa có nhãn cụm độc lập. Nhóm đọc độ phủ, kích thước cụm, phân bố điểm "
    "trong ô và độ nhạy theo cấu hình. Phần dự báo trong notebook mở rộng đo khả năng tái tạo trạng thái "
    "vùng dày từ dữ liệu sẵn có ở năm trước và dùng mẫu ghép riêng. Một kết quả gán trên điểm đã quan sát "
    "và một kết quả dự báo trước khi quan sát điểm là hai phép đánh giá có đầu vào khác nhau."
)

h2("4.5. Quy trình thí nghiệm và các loại đánh giá")
body(
    f"Bảng {TABLE_NO[0] + 1} tóm tắt sáu bước của quy trình thí nghiệm mà nhóm áp dụng, từ xác định mục đích "
    "đến thảo luận kết quả.",
    keep_with_next=True,
)
report_table(
    ["Bước", "Cách thực hiện trong đồ án"],
    [
        [
            "1. Xác định mục đích",
            "Tìm vùng dày của các quan sát tỉnh–năm trên hai trục PAPI bằng STING, rồi mô tả các tỉnh "
            "theo vị trí trên lưới (Mục 1.2).",
        ],
        [
            "2. Liệt kê mục đích",
            "Nêu câu hỏi nghiên cứu và giả thuyết gốc trước khi xem kết quả (Mục 1.1). Phép so sánh nhóm dùng "
            "giả thuyết gốc là không có chênh lệch (Mục 6.2).",
        ],
        [
            "3. Tìm phương pháp đối chứng",
            "K-Means và DBSCAN giải cùng bài toán trên cùng dữ liệu (Mục 4.2). CLIQUE và lưới phân vị dùng cho "
            "phần mở rộng (Mục 6.6).",
        ],
        [
            "4. Chia dữ liệu",
            "Chia theo thời gian trước khi tiền xử lý: 808 dòng 2011–2023 để dựng lưới, 61 tỉnh năm 2024 chỉ dùng "
            "để gán nhãn (Mục 4.4).",
        ],
        [
            "5. Chạy thí nghiệm",
            "Tham số đóng băng trong `models/predict_config.json`. Notebook chạy lại từ đầu và đối chiếu bằng assert "
            "với các bảng đã lưu trong thư mục kết quả; các tệp kết quả do script phân tích ghi chứ notebook "
            "không ghi tệp nào (Mục 7.2).",
        ],
        [
            "6. Thảo luận",
            "Bảng so sánh ghi số đo, kể cả kết quả bất lợi. Nhóm tránh từ chỉ mức độ khi mô tả chênh lệch "
            "(Chương 5 và Chương 6).",
        ],
    ],
    [4.6, 11.8],
    "Sáu bước của quy trình thí nghiệm trong đồ án",
    keep_together=True,
)
body(
    "Việc chia dữ liệu diễn ra trước khi ước lượng bộ chuẩn hóa: trung bình và độ lệch chuẩn chỉ tính trên "
    "808 dòng đến hết 2023. Dữ liệu là chuỗi theo năm và chỉ có 14 năm, nên nhóm không chia ngẫu nhiên theo tỉ lệ "
    "mà giữ nguyên năm cuối làm phần kiểm tra."
)
body(
    "Các thí nghiệm của đồ án thuộc năm loại. Ablation đổi từng thành phần của STING và giữ nguyên phần còn lại "
    "(Mục 6.8). Đánh giá kết quả đọc phân cụm theo WCSS, Silhouette, Davies–Bouldin, Calinski–Harabasz, ARI và NMI "
    "(Mục 5.9). Nghiên cứu hiệu năng đo thời gian dựng lưới, tạo cụm, gán nhãn và truy vấn vùng theo số điểm "
    "(Mục 6.9). Khả năng diễn giải được kiểm tra bằng thống kê từng ô và truy vết một tỉnh (Mục 5.6). "
    "Độ bền được kiểm tra bằng dịch gốc lưới, đổi ngưỡng đếm, quy tắc nối ô và bộ lọc ô (Mục 6.1, 6.4 và 6.5)."
)

h1("CHƯƠNG 5. KẾT QUẢ PHÂN CỤM STING")

h2("5.1. Kiểm chứng cài đặt STING")
body(
    "**Đếm điểm, thống kê và biên ô:** Tạo hai ô có bốn điểm trùng tại mỗi góc đối diện. "
    "Mỗi ô phải đếm đủ bốn điểm và cho trung bình đúng tọa độ góc. Các ca khác đối chiếu số điểm, "
    "trung bình, độ lệch chuẩn và cực trị với NumPy. Điểm đúng cận trên phải vào ô cuối."
)
body(
    "**Ngưỡng và liên thông:** Lưới thử 3 × 3 có 15 điểm. Với ngưỡng 3 và kề cạnh, "
    "hai cụm đều có 7 điểm và điểm lẻ ở ô thưa nhận nhãn −1. "
    "Ca này giữ cả các ô vừa đủ ngưỡng. Hai ô dày chỉ chạm góc tạo hai cụm khi kề cạnh và nhập lại khi xét cả góc."
)
body(
    "**Truy vấn vùng:** Với hộp khớp theo biên ô, kiểm tra số điểm bằng đếm trực tiếp. "
    "Hai hàm truy vấn phải giữ đủ điểm khi hộp phủ toàn lưới. "
    "Với hộp cắt qua biên ô, kết quả chỉ tổng hợp ô nằm trọn trong hộp. "
    "Trong ca vùng hiếm, `query_rect()` đếm 2 điểm. "
    "`query_top_down()` trả 0 ở mức 0,95 và đếm đủ 2 khi tắt bước tỉa theo xác suất."
)
body(
    "**Gán nhãn ngoài mẫu:** Kiểm tra điểm mới trong ô dày nhận đúng nhãn và điểm ngoài miền nhận −1. "
    "Kiểm tra lưu rồi nạp lại lưới cho cùng nhãn. Trên PAPI, nhóm dựng lại lưới từ dữ liệu lịch sử "
    "và khớp toàn bộ nhãn đã lưu khi đối chiếu theo mã tỉnh–năm. Mục 5.6 kiểm lại ô và nhãn của Lạng Sơn."
)
body(
    f"**Đối chiếu nhãn giả lập:** Hình {FIG_NO[0] + 1} dùng 240 điểm sinh từ hai nhóm Gauss có nhãn biết trước. "
    "ARI đạt 0,950, tính trên toàn bộ các điểm, kể cả điểm STING gán −1. "
    "ARI đo mức khớp phân hoạch trong phép thử này."
)
notebook_figure(main_nb, "Hình 1.3", "Nhãn Gauss và kết quả gom ô dày của STING", 15.8)
body(
    "Phép thử Gauss đánh giá mức khớp của cả phân hoạch khi nhãn sinh mẫu đã biết. "
    "Trên PAPI, nhóm kiểm chứng tính nhất quán bằng cách dựng lại scaler và lưới từ năm lịch sử, "
    "so nhãn bằng khóa mã tỉnh–năm rồi kiểm lại một số vị trí ô. Hai phép thử trả lời hai câu hỏi "
    "khác nhau: kết quả có phản ánh cấu trúc đã sinh, và quy trình có cho cùng một kết quả khi tái lập."
)

h2("5.2. Các cụm trên lưới tham chiếu")
history_counts = Counter(int(row["pred_cluster"]) for row in history)
history_assigned = len(history) - history_counts[-1]
body(
    f"STING tìm được {len(grid.label_of_)} ô dày và nối chúng thành {grid.n_clusters_} cụm trên lưới "
    f"tham chiếu. Các cụm 0, 1 và 2 lần lượt có {history_counts[0]}, {history_counts[1]} và {history_counts[2]} dòng. "
    f"Cụm 2 chiếm {history_counts[2]}/{history_assigned} dòng đã vào cụm. Có "
    f"{history_counts[-1]}/{len(history)} dòng ngoài vùng dày. Hai cụm nhỏ mô tả các vùng ít quan sát."
)
body(
    f"Bảng {TABLE_NO[0] + 1} phân biệt số quan sát với số tỉnh khác nhau. Một tỉnh có thể góp nhiều dòng "
    "ở các năm khác nhau và xuất hiện trong nhiều cụm. Hai cột cuối dùng thang điểm PAPI gốc.",
    keep_with_next=True,
)
report_table(
    ["Nhóm", "Tỉnh–năm", "Số tỉnh", "Số năm", "Năm cuối", "Trung vị 4.2", "Trung vị 6.1"],
    province_stats["profiles"], [3.4, 2.2, 1.8, 1.8, 2.1, 2.6, 2.6],
    "Quy mô và điểm PAPI của các nhóm trên lưới tham chiếu 2011–2023", keep_together=True,
)
body(
    "Cả 63 tỉnh từng vào Cụm 2 trong giai đoạn 2011–2023. Cụm 0 xuất hiện trong ba năm, lần cuối vào "
    "năm 2015. Cụm 1 xuất hiện trong sáu năm, lần cuối vào năm 2018. Hai cụm nhỏ phản ánh những tổ hợp "
    "điểm ít gặp trong lịch sử. Gán cố định một nhóm cho mỗi tỉnh sẽ che mất biến động này."
)
evaluation = pd.read_csv(ROOT / "results/cluster_evaluation_metrics.csv").set_index("method")
silhouette_clusters = pd.read_csv(ROOT / "results/cluster_silhouette_by_cluster.csv")
crosstab = pd.read_csv(ROOT / "results/cluster_label_crosstab.csv")
STING_EVAL, KM2, KM5, DBSCAN_EVAL = "STING (đóng băng)", "K-Means k=2", "K-Means k=5", "DBSCAN eps=0.2"
sting_eval = evaluation.loc[STING_EVAL]
assert int(sting_eval["n"]) == len(history) and int(sting_eval["n_noise"]) == history_counts[-1]


def evaluation_name(method: str) -> str:
    """Tên hiển thị của một phân hoạch trong các bảng và câu văn đánh giá."""
    if method.startswith("DBSCAN"):
        return f"DBSCAN ε = {method.split('eps=')[1].replace('.', ',')}"
    return method.replace("k=", "k = ")


def dotted(value: float) -> str:
    return f"{int(value):,}".replace(",", ".")


def percent(value: float, digits: int = 1) -> str:
    return f"{100 * float(value):.{digits}f}%".replace(".", ",")
body(
    f"Hình {FIG_NO[0] + 1} dùng lưới mô tả trên 869 quan sát toàn kỳ. Ở khung trái, 162 trong 171 "
    "điểm ngoài vùng dày vẫn nằm trong khoảng ±3 độ lệch chuẩn trên cả hai trục. Khung giữa bỏ chín "
    "điểm cực trị, dựng lại lưới và thu được 173 trong 860 điểm ngoài vùng dày. Khung phải giữ nguyên "
    "mẫu và nối thêm ô chạm góc nên chỉ còn một cụm, với 171 điểm ngoài vùng dày như ban đầu.",
    keep_with_next=True,
)
notebook_figure(main_nb, "Hình 3.2", "Nhãn ngoài vùng dày, ảnh hưởng của việc bỏ cực trị và nối ô chạm góc", 16.1)
body(
    "**Điểm nhiễu của STING là gì?** Báo cáo dùng nhãn −1 để chỉ điểm ngoài vùng dày. Điểm có đủ "
    "hai chỉ tiêu và nằm trong miền vẫn nhận −1 nếu ô chứa nó có dưới năm quan sát lịch sử, kể cả "
    "ô rỗng. Điểm ngoài miền lịch sử cũng nhận −1. Ví dụ, Lạng Sơn năm 2023 có hai điểm PAPI hợp lệ "
    "nhưng ô (13, 9) chỉ có hai quan sát lịch sử nên nhận −1."
)
body(
    "**Vì sao tiền xử lý xong vẫn còn nhiều điểm −1?** Tiền xử lý kiểm tra mã và thang điểm, giữ trạng thái "
    "thiếu, chuẩn hóa và đánh dấu điểm cực trị hợp lệ. STING đếm số lần xuất hiện của cặp điểm trong "
    f"từng ô. Trên lưới {resolution} × {resolution} dựng từ {history_n} dòng, có "
    f"{history_noise_full}/{history_n} dòng ngoài vùng dày ({vi(100 * history_noise_full / history_n, 1)}%). "
    "Một cặp điểm có thể nằm gần trung bình theo cả hai trục và vẫn thuộc ô ít quan sát. "
    f"Khi thử bỏ {count_word(prep_outlier_n)} điểm cực trị hợp lệ rồi dựng lại biên, tỷ lệ ngoài vùng dày "
    f"tăng lên {history_noise_kept}/{history_kept_n} ({vi(100 * history_noise_kept / history_kept_n, 1)}%)."
)
outside_2024 = observed_counts["sparse_cell"] + observed_counts["empty_cell"]
body(
    f"**Đọc kết quả năm 2024:** Cả {observed_eligible} tỉnh đủ hai điểm đều nằm trong khoảng ba độ lệch chuẩn trên cả hai "
    f"trục. STING vẫn gán {outside_2024}/{observed_eligible} tỉnh ngoài vùng dày "
    f"({vi(100 * outside_2024 / observed_eligible, 1)}%), gồm {observed_counts['sparse_cell']} tỉnh ở ô thưa "
    f"và {empty_province} ở ô rỗng. "
    "Vĩnh Phúc và Tiền Giang thiếu điểm được ghi riêng. Nhãn −1 cho biết cặp điểm ít gặp ở vị trí đó "
    "trên lưới tham chiếu và cần đọc cùng hai điểm PAPI gốc."
)
h2("5.3. Gán nhãn và thống kê PAPI năm 2024")
body(
    f"Hình {FIG_NO[0] + 1} đặt {observed_eligible} tỉnh đủ điểm lên lưới đã học. Việc gán nhãn ở tầng lá "
    "dựa trên mật độ lịch sử, vì vậy hai tỉnh có điểm gần nhau vẫn có thể nhận nhãn khác nhau khi ở hai bên biên ô. "
    f"Trong 63 tỉnh, {observed_counts['in_cluster']} tỉnh vào Cụm {observed_cluster}, "
    f"{observed_counts['sparse_cell']} tỉnh ở ô thưa và một tỉnh ({empty_province}) ở ô rỗng. "
    "Vĩnh Phúc và Tiền Giang thiếu điểm.",
    keep_with_next=True,
)
notebook_figure(main_nb, "Hình 4.5", "Điểm quan sát của 61 tỉnh năm 2024 trên lưới STING tham chiếu", 14.2)
groups_2024 = [
    np.asarray([[float(row[axis]) for axis in axes] for row in observed if row["grid_status"] in statuses])
    for statuses in ({"in_cluster"}, {"sparse_cell"})
]
sensitivity_61 = health_sensitivity(pd.read_csv(ROOT / "results/papi_observed_grid_2024.csv"))
core_cutoffs = np.quantile(groups_2024[0][:, 1], [0.25, 0.75])
health_cutoff = core_cutoffs[0] - (core_cutoffs[1] - core_cutoffs[0]) / 2
below_cutoff = [int((points[:, 1] < health_cutoff).sum()) for points in groups_2024]
stats_rows = [["Số tỉnh đủ điểm", *map(len, groups_2024)]]
for index, label in enumerate(("4.2", "6.1")):
    quartiles = [np.quantile(points[:, index], [0.25, 0.5, 0.75]) for points in groups_2024]
    stats_rows.append([f"Trung vị {label}", *(vi(q[1]) for q in quartiles)])
    stats_rows.append([f"Khoảng Q1–Q3 của {label}", *(f"{vi(q[0])}–{vi(q[2])}" for q in quartiles)])
stats_rows.append([
    f"Điểm 6.1 dưới {vi(health_cutoff, 4)}",
    *(f"{n}/{len(points)} ({vi(100 * n / len(points), 1)}%)"
      for n, points in zip(below_cutoff, groups_2024, strict=True)),
])
body(
    f"Bảng {TABLE_NO[0] + 1} đối chiếu {observed_eligible} tỉnh đủ hai điểm. Q1–Q3 chứa nửa giữa của phân bố điểm. "
    f"Mốc rà soát 6.1 là {vi(health_cutoff, 4)}, tính từ tứ phân vị dưới của Cụm 2 "
    "trừ nửa khoảng tứ phân vị của chỉ tiêu này trong cùng năm.",
    keep_with_next=True,
)
report_table(
    ["Thống kê điểm PAPI", "Cụm 2", "Ngoài vùng dày (−1)"],
    stats_rows,
    [7.2, 4.3, 5.0],
    "So sánh điểm PAPI theo nhãn STING năm 2024",
    keep_together=True,
)
body(
    "Nhóm ngoài vùng dày có trung vị 4.2 cao hơn nhưng trung vị 6.1 thấp hơn Cụm 2. "
    "Tỷ lệ dưới mốc y tế cũng cao hơn ở nhóm ngoài vùng dày. Ngay trong Cụm 2 vẫn có "
    f"{below_cutoff[0]} tỉnh dưới mốc, vì vậy nhóm đọc điểm trên từng trục cùng với nhãn STING."
)

body(
    f"Bảng {TABLE_NO[0] + 1} cho thấy độ nhạy của mốc 6.1. Nhóm dùng T = Q1 − k × (Q3 − Q1), chọn k = 0,50 để tạo khoảng đệm "
    "nửa khoảng tứ phân vị dưới Q1. Đây là quy ước rà soát hồi cứu. Khi thay k, nhóm giữ nguyên "
    "nhãn STING và đếm điểm 6.1 dưới T trước khi làm tròn.",
    keep_with_next=True,
)
report_table(
    ["Hệ số k", "Mốc T", "Dưới T trong Cụm 2", "Dưới T ngoài vùng dày"],
    [[vi(r.k, 2), vi(r.cutoff, 4), f"{r.inside}/{r.n_inside}", f"{r.outside}/{r.n_outside}"]
     for r in sensitivity_61.itertuples()],
    [2.6, 2.8, 5.3, 5.8],
    "Độ nhạy của số tỉnh dưới mốc 6.1 khi thay hệ số k năm 2024",
    keep_together=True,
)
body(
    "Hai hệ số 0,50 và 0,75 cho cùng số tỉnh dưới mốc ở mỗi nhóm. Khi tăng k lên 1,00, "
    "số tỉnh dưới mốc trong Cụm 2 giảm từ 7 xuống 3. Vì vậy, số tỉnh cần xem xét phụ thuộc "
    "vào mốc mô tả, ngay cả khi lưới giữ nguyên."
)

h2("5.4. Chuyển trạng thái 2023–2024")
status_labels = (observed_cluster, -1)
transition_rows = [
    [name, *(transitions[(label, to)] for to in status_labels)]
    for label, name in zip(status_labels, (f"Cụm {observed_cluster}", "Ngoài vùng dày"), strict=True)
]
body(
    f"Bảng {TABLE_NO[0] + 1} dùng {paired_count} tỉnh đủ điểm ở cả hai năm. Thay đổi trạng thái phản ánh vị trí của cặp điểm "
    "so với các ô dày cố định. Để diễn giải một trường hợp, cần xem điểm trên từng trục."
)
report_table(
    ["Trạng thái năm 2023", f"Cụm {observed_cluster} năm 2024", "Ngoài vùng dày năm 2024"],
    transition_rows,
    [5.2, 5.1, 6.2],
    "Chuyển trạng thái trên lưới tham chiếu 2023 → 2024",
    keep_together=True,
)
body(
    f"Có {transitions[(observed_cluster, -1)]} tỉnh rời Cụm {observed_cluster} và "
    f"{transitions[(-1, observed_cluster)]} tỉnh chuyển vào cụm. Mục 5.6 dùng Lạng Sơn để tính lại một "
    "trường hợp chuyển vào cụm từ hai điểm PAPI gốc."
)

body(
    f"Bảng {TABLE_NO[0] + 1} tính mức thay đổi của từng tỉnh bằng điểm năm 2024 trừ điểm năm 2023, "
    "sau đó lấy trung vị theo hướng chuyển nhóm. Trong bảng, “Ngoài” chỉ các tỉnh nằm ngoài vùng dày.",
    keep_with_next=True,
)
report_table(
    ["2023 → 2024", "Số tỉnh", "Trung vị Δ4.2", "Trung vị Δ6.1", "Cả hai tăng", "Cả hai giảm"],
    province_stats["moves"], [4.1, 1.9, 2.8, 2.8, 2.4, 2.5],
    "Biến động điểm PAPI của 59 tỉnh theo hướng chuyển nhóm", keep_together=True,
)
body(
    f"**{departures[4]}/{departures[1]} tỉnh rời Cụm 2 tăng cả hai điểm:** Trung vị thay đổi của nhóm rời cụm "
    f"là {departures[2]} điểm ở chỉ tiêu 4.2 và {departures[3]} điểm ở chỉ tiêu 6.1. "
    "Ở chiều ngược lại, một tỉnh vào Cụm 2 dù cả hai điểm giảm. Với các tỉnh không thuộc hai cột cuối, "
    "hai chỉ tiêu thay đổi trái chiều hoặc có ít nhất một điểm giữ nguyên."
)

h2("5.5. Kết quả theo năm và cách so sánh hai lưới")
body(
    "Trong thử nghiệm từng năm, nhóm dựng lưới riêng 3 × 3 với ngưỡng ba điểm mỗi ô và "
    "tính cận mới theo các tỉnh đủ điểm của năm đó. Cả 14 năm đều cho một cụm trên lưới thô. "
    f"Năm 2024 có 58 tỉnh vào cụm khi dựng riêng, còn {observed_counts['in_cluster']} trong "
    f"{observed_eligible} tỉnh vào cụm trên lưới tham chiếu 16 × 16. Độ phân giải, cận ô, "
    "ngưỡng đếm và lịch sử dùng để dựng lưới đều ảnh hưởng đến kết quả."
)
small_cluster_years = sorted({int(row["year"]) for row in history if int(row["pred_cluster"]) in (0, 1)})
body(
    f"Hình {FIG_NO[0] + 1} dùng lưới tham chiếu 16 × 16 cho cả chuỗi. Mỗi hàng là một tỉnh "
    "và mỗi cột là một năm. Đọc theo hàng để xem tỉnh giữ hay đổi trạng thái. Xám chỉ điểm ngoài vùng dày "
    f"và trắng chỉ thiếu điểm. Cụm 0 và Cụm 1 chỉ nhận điểm trong khoảng "
    f"{small_cluster_years[0]}–{small_cluster_years[-1]}. Từ 2019 trở đi, chỉ Cụm 2 nhận quan sát.",
    keep_with_next=True,
)
notebook_figure(main_nb, "Hình 4.4", "Nhãn của 63 tỉnh qua 14 năm trên lưới tham chiếu 16 × 16", 12.2)

h2("5.6. Truy vết từ điểm số đến ô lưới")
lang_son = [
    next(row for row in panel_rows if row["year"] == str(year) and int(row["province_code"]) == 20)
    for year in (2023, 2024)
]
raw = np.array([[float(row[axis]) for axis in axes] for row in lang_son])
z = (raw - np.array(scale["mean"])) / np.array(scale["scale"])
indices, _ = grid._assign(z, resolution)
labels = grid.predict(z)
lang_cells = [tuple(map(int, index)) for index in indices]
lang_counts = [grid.cells_[level][cell].count for cell in lang_cells]
grid_width = (grid.bounds_max_ - grid.bounds_min_) / resolution
lang_positions = (z - grid.bounds_min_) / grid_width
body(
    "Ví dụ Lạng Sơn cung cấp một ca kiểm chứng có thể tính lại bằng tay. "
    "Trên từng trục, lấy điểm tỉnh trừ trung bình lịch sử rồi chia độ lệch chuẩn lịch sử. "
    "Lấy z-score trừ cận dưới trên trục, chia bề rộng ô và lấy phần nguyên. "
    "Bước chuẩn hóa và chia ô dùng cùng tham số cho cả hai năm."
)
body(
    f"Hình {FIG_NO[0] + 1} phóng to đoạn lưới chứa hai quan sát Lạng Sơn. "
    f"Năm 2023, vị trí theo bề rộng ô là {vi(lang_positions[0, 0])} trên trục 4.2 và "
    f"{vi(lang_positions[0, 1])} trên trục 6.1. Năm 2024, hai giá trị là "
    f"{vi(lang_positions[1, 0])} và {vi(lang_positions[1, 1])}. "
    "Lấy phần nguyên từng tọa độ để đối chiếu với hai ô có mũi tên nối trên hình.",
    keep_with_next=True,
)
notebook_figure(main_nb, "Hình 4.1", "Lạng Sơn chuyển ô trên cùng lưới tham chiếu trong 2023–2024", 15.4)
body(
    f"Năm 2023, Lạng Sơn có điểm 4.2 là {vi(raw[0, 0])} và điểm 6.1 là {vi(raw[0, 1])}, "
    f"rơi vào ô {lang_cells[0]} có {lang_counts[0]} quan sát lịch sử và nhận nhãn {str(labels[0]).replace('-', '−')}. "
    f"Năm 2024, hai điểm lần lượt là {vi(raw[1, 0])} và {vi(raw[1, 1])}, vào ô {lang_cells[1]} có "
    f"{lang_counts[1]} quan sát lịch sử và thuộc Cụm {labels[1]}. Các điểm hiển thị được làm tròn. Khi tính ô, "
    "nhóm dùng giá trị đầy đủ và giữ nguyên số đếm lịch sử đến hết năm 2023."
)
score_change = raw[1] - raw[0]
body(
    f"Điểm 4.2 thay đổi {vi(score_change[0])} điểm, trong khi điểm 6.1 thay đổi +{vi(score_change[1])} điểm. "
    "Ô sau đạt ngưỡng 5 quan sát và thuộc vùng liên thông của Cụm 2. Truy vết này giải thích vì sao một tỉnh nhận "
    "nhãn cụm khi hai trục biến động theo hai hướng."
)

h2("5.7. Đọc các trường hợp ngoài vùng dày và dưới mốc y tế")
observed_scored = [row for row in observed if row["grid_status"] != "missing_score"]
outside_rows = sorted(
    [row for row in observed_scored if row["grid_status"] == "sparse_cell"],
    key=lambda row: float(row["sd_6_1"]),
)
missing_names = [row["province_vi"] for row in observed if row["grid_status"] == "missing_score"]
body(
    f"Trên {len(observed)} tỉnh, phép đọc mô tả ghi nhận {len(groups_2024[0])} tỉnh trong Cụm 2, "
    f"{len(outside_rows) - below_cutoff[1]} tỉnh ngoài vùng dày phía điểm cao, "
    f"{below_cutoff[1]} tỉnh ngoài vùng dày dưới mốc 6.1 và {len(missing_names)} tỉnh thiếu điểm "
    f"({', '.join(missing_names)}). Hai nhóm ngoài vùng dày được phân theo điểm quan sát 6.1 "
    "sau khi đã gán nhãn STING. Phân tổ này phục vụ đối chiếu trường hợp."
)

body(
    f"Khung a của Hình {FIG_NO[0] + 1} đặt 61 tỉnh đủ điểm trên hai trục gốc và ghi riêng hai tỉnh thiếu điểm. "
    "Quảng Ninh nằm trong biên lưới và rơi vào ô chưa có quan sát tham chiếu. "
    "Hà Nội có ba quan sát lịch sử trong ô và điểm 6.1 dưới mốc. Hai trường hợp cùng nhận nhãn "
    "−1 qua các ô có số đếm khác nhau và cần đọc riêng điểm của từng trục.",
    keep_with_next=True,
)
notebook_figure(main_nb, "Hình 5.1", "Phân nhóm năm 2024, trung vị PAPI và GRDP/người theo nhóm", 16.1)
body(
    "Khung b và c đối chiếu trung vị PAPI và GRDP/người của ba nhóm mô tả có điểm. "
    "Ở khung a, đường ngang chấm là mốc rà soát 6.1. Phía dưới mốc có cả điểm trong Cụm 2 "
    "và điểm ngoài vùng dày. Trong 12 tỉnh dưới mốc, bảy tỉnh vẫn ở Cụm 2. Cùng một nhãn cụm có thể "
    "đi kèm các mức điểm y tế khác nhau. Notebook chính có danh sách theo tỉnh để tra từng trường hợp."
)

h2("5.8. Xu hướng hai chỉ tiêu giữa đầu kỳ và cuối kỳ")
trajectory = read_csv("results/sting_2d_trajectories_63.csv")
both_increased = [
    row for row in trajectory
    if float(row["delta_4_2"]) > 0 and float(row["delta_6_1"]) > 0
]
trajectory_outside = sum(row["cluster_2024"] == "-1" for row in both_increased)
body(
    "Nhóm lấy trung bình các năm đủ hai điểm trong 2011–2013 và 2022–2024 cho từng tỉnh. Mức đổi "
    "bằng trung bình cuối kỳ trừ trung bình đầu kỳ. Các tỉnh thiếu điểm năm 2024 vẫn có thể tham gia "
    "phép so sánh khi đủ điểm ở những năm khác trong cả hai giai đoạn."
)
body(
    f"Có {len(both_increased)}/{len(trajectory)} tỉnh tăng ở cả hai trục. "
    f"Trong số đó, {trajectory_outside} tỉnh vẫn ngoài vùng dày năm 2024. "
    "Khung D của hình tổng hợp ở Mục 6.4 đặt các mũi tên từ trung bình đầu kỳ đến trung bình cuối kỳ "
    "trên cùng mặt phẳng, giúp đọc hướng thay đổi theo hai trục."
)

h2("5.9. Đánh giá sau phân cụm")
body(
    "Chỉ số trong chỉ dùng tọa độ điểm và nhãn cụm. Chỉ số ngoài cần một phân hoạch tham chiếu để đối chiếu; "
    "trong đồ án, phân hoạch tham chiếu là nhãn của lưới STING đóng băng. ARI và NMI của K-Means và DBSCAN "
    "do đó đo mức khớp với STING, không đo độ đúng của phương pháp."
)
body(
    "Nhóm tính bốn chỉ số trong trên các quan sát đã vào cụm. WCSS là tổng bình phương khoảng cách từ mỗi điểm tới "
    "tâm cụm. Chỉ nên so WCSS trên cùng mẫu và thang đo vì bỏ các điểm xa cũng có thể làm tổng giảm. "
    "Silhouette [7] của một điểm bằng [b(i) − a(i)] / max{a(i), b(i)}, trong đó a(i) là khoảng cách trung bình tới "
    "các điểm còn lại cùng cụm và b(i) là khoảng cách trung bình nhỏ nhất tới một cụm khác. "
    "Davies–Bouldin [9] lấy trung bình trên các cụm của tỉ lệ (S_{c} + S_{d}) / M_{cd} lớn nhất, với S là độ tỏa trong "
    "cụm và M là khoảng cách giữa hai tâm cụm; chỉ số này càng nhỏ càng tốt. "
    "Calinski–Harabasz [10] bằng [B / (k − 1)] / [W / (n − k)], với B và W là độ tỏa giữa các cụm và trong cụm; "
    "n là số điểm được gán cụm và k là số cụm. Chỉ số này càng lớn càng tốt."
)
body(
    f"Bảng {TABLE_NO[0] + 1} trình bày các chỉ số của STING và năm phân hoạch đối chứng trên cùng "
    f"{int(sting_eval['n'])} quan sát lịch sử. Bốn chỉ số trong tính trên các điểm đã vào cụm; ARI và NMI đo mức khớp "
    "với phân hoạch STING, nên dòng của STING nhận giá trị 1.",
    keep_with_next=True,
)
report_table(
    ["Phương pháp", "Số cụm", "Ngoài vùng dày", "WCSS", "Silhouette", "Davies–Bouldin", "Calinski–Harabasz", "ARI", "NMI"],
    [
        [
            evaluation_name(name), str(int(row["n_clusters"])), str(int(row["n_noise"])), vi(row["wcss"], 1),
            vi(row["silhouette"]), vi(row["davies_bouldin"]), vi(row["calinski_harabasz"], 1),
            vi(row["ari_vs_sting"]), vi(row["nmi_vs_sting"]),
        ]
        for name, row in evaluation.iterrows()
    ],
    [3.2, 1.2, 1.6, 1.65, 2.05, 1.9, 2.0, 1.4, 1.4],
    f"Chỉ số trong và chỉ số ngoài của STING và các phân hoạch đối chứng trên {int(sting_eval['n'])} quan sát 2011–2023",
    keep_together=True,
)
lowest_db = evaluation["davies_bouldin"].idxmin()
highest_ch = evaluation["calinski_harabasz"].idxmax()
km2 = evaluation.loc[KM2]
km5 = evaluation.loc[KM5]
dbscan_eval = evaluation.loc[DBSCAN_EVAL]
clustered_n = int(sting_eval["n"] - sting_eval["n_noise"])
body(
    f"Silhouette của STING, tính trên {clustered_n} điểm đã vào cụm, là {vi(sting_eval['silhouette'])}: thấp hơn "
    f"{vi(km2['silhouette'])} của {evaluation_name(KM2)} nhưng cao hơn {vi(km5['silhouette'])} của {evaluation_name(KM5)}. "
    f"Davies–Bouldin thấp nhất thuộc về {evaluation_name(lowest_db)} với giá trị {vi(evaluation.loc[lowest_db, 'davies_bouldin'])}. "
    f"Calinski–Harabasz cao nhất thuộc về {evaluation_name(highest_ch)} với "
    f"{vi(evaluation.loc[highest_ch, 'calinski_harabasz'], 1)}, trong khi của STING chỉ là "
    f"{vi(sting_eval['calinski_harabasz'], 1)}. K-Means tối ưu chính độ tỏa trong cụm W nên có lợi thế về chỉ số này."
)
body(
    f"Hình {FIG_NO[0] + 1} và Bảng {TABLE_NO[0] + 1} tách Silhouette theo từng cụm của STING và K-Means k = 2 [7]. "
    "Mỗi cụm chiếm một dải thanh dày tỉ lệ với số điểm. Điểm ngoài vùng dày không tham gia.",
    keep_with_next=True,
)
notebook_figure(
    main_nb, "Hình 3.7",
    f"Silhouette từng cụm của STING và K-Means k = 2 trên {int(sting_eval['n'])} quan sát lịch sử", 15.6,
)
report_table(
    ["Phương pháp", "Cụm", "Số điểm", "s(i) trung bình", "Nhỏ nhất", "Lớn nhất", "Số điểm s(i) < 0"],
    [
        [evaluation_name(row["method"]), str(int(row["cluster"])), str(int(row["n"])), vi(row["mean"]),
         vi(row["min"]), vi(row["max"]), str(int(row["n_negative"]))]
        for _, row in silhouette_clusters.loc[silhouette_clusters["method"].isin([STING_EVAL, KM2])].iterrows()
    ],
    [3.9, 1.4, 2.0, 2.6, 2.0, 2.0, 2.5],
    "Silhouette theo từng cụm của STING và K-Means k = 2",
    keep_together=True,
)
big_cluster, *small_clusters = [
    row for _, row in silhouette_clusters.loc[silhouette_clusters["method"].eq(STING_EVAL)].sort_values("n", ascending=False).iterrows()
]
first_small, second_small = sorted(small_clusters, key=lambda row: -row["mean"])
km2_clusters = silhouette_clusters.loc[silhouette_clusters["method"].eq(KM2)]
body(
    f"Hai cụm nhỏ của STING có s(i) trung bình {vi(first_small['mean'])} và {vi(second_small['mean'])}. "
    f"Cụm lớn {int(big_cluster['n'])} điểm chỉ có {vi(big_cluster['mean'])} và chứa {int(big_cluster['n_negative'])} điểm với "
    "s(i) âm, tức gần một cụm khác hơn cụm của mình. Silhouette tổng "
    f"{vi(sting_eval['silhouette'])} phản ánh chủ yếu cụm lớn này vì cụm đó chiếm {int(big_cluster['n'])} trong "
    f"{clustered_n} điểm đã vào cụm. {evaluation_name(KM2)} có {int(km2_clusters['n_negative'].sum())} điểm với s(i) âm và "
    f"không cụm nào có trung bình dưới {vi(km2_clusters['mean'].min())}. Trung bình cao hơn của K-Means cho thấy hai nhóm "
    "của nó tách nhau rõ hơn theo khoảng cách. Kết quả này không thay thế mục đích của STING trong đồ án là xác định "
    "vùng dày và chỉ ra các điểm ở ô thưa hay ô rỗng."
)
body(
    "Rand index [11] của hai phân hoạch là tỷ số cặp điểm mà hai cách gán đồng ý: cùng nhóm và cùng cụm, hoặc khác nhóm "
    "và khác cụm. RI thô thường cao kể cả khi hai phân hoạch khớp yếu, vì với nhiều nhóm, số cặp khác nhóm và khác cụm "
    "chiếm đa số. ARI [12] hiệu chỉnh RI theo mức đồng ý kỳ vọng khi xếp nhãn ngẫu nhiên nhưng vẫn giữ nguyên kích thước "
    "các nhóm: ARI bằng (RI − E[RI]) / (1 − E[RI]). ARI bằng 0 nghĩa là mức khớp ngang với xếp ngẫu nhiên. "
    "NMI [13] đo lượng thông tin chung giữa hai cách gán nhãn, quy về khoảng từ 0 đến 1. "
    "Khác với các chỉ số trong, phép đếm cặp cùng ARI và NMI dùng nhãn của mọi điểm, kể cả nhãn −1: điểm ngoài "
    "vùng dày của STING được xem là một nhóm riêng và nhiễu của DBSCAN được xem là một cụm riêng, nên hai điểm "
    "cùng nhãn −1 được tính là cùng nhóm và cùng cụm."
)
body(
    f"Bảng {TABLE_NO[0] + 1} đếm ba loại cặp điểm khi đối chiếu từng phân hoạch đối chứng với STING: cùng nhóm và cùng "
    "cụm, khác nhóm và khác cụm, hoặc hai phân hoạch không đồng ý về cặp đó.",
    keep_with_next=True,
)
report_table(
    ["Phân hoạch được so với STING", "Cùng nhóm, cùng cụm", "Khác nhóm, khác cụm", "Không đồng ý", "RI", "RI kỳ vọng", "ARI"],
    [
        [
            evaluation_name(name), dotted(row["pairs_together"]), dotted(row["pairs_apart"]), dotted(row["pairs_disagree"]),
            vi(row["rand_index"]), vi(row["expected_rand_index"]), vi(row["ari_vs_sting"]),
        ]
        for name, row in evaluation.loc[[KM2, "K-Means k=3", "K-Means k=4", KM5, DBSCAN_EVAL]].iterrows()
    ],
    [3.9, 2.4, 2.4, 2.1, 1.6, 2.0, 1.6],
    "Đếm cặp điểm khi đối chiếu từng phân hoạch đối chứng với STING",
    keep_together=True,
)
total_pairs = int(km5["pairs_together"] + km5["pairs_apart"] + km5["pairs_disagree"])
dbscan_rows = crosstab.loc[crosstab["method"].eq(DBSCAN_EVAL)]
shared_noise = int(dbscan_rows.loc[dbscan_rows["sting_label"].eq(-1) & dbscan_rows["label"].eq(-1), "n"].sum())
big_kept = int(dbscan_rows.loc[dbscan_rows["sting_label"].ge(0), "n"].max())
km_ari = evaluation.loc[[KM2, "K-Means k=3", "K-Means k=4", KM5], "ari_vs_sting"]
body(
    f"Với {evaluation_name(KM5)}, {dotted(km5['pairs_apart'])} trong {dotted(total_pairs)} cặp được tính là đồng ý chỉ vì "
    f"hai điểm khác nhóm và khác cụm. RI của phép so này là {vi(km5['rand_index'])}, trong khi RI kỳ vọng đã là "
    f"{vi(km5['expected_rand_index'])}. ARI sau hiệu chỉnh còn {vi(km5['ari_vs_sting'])}, tức hai phân hoạch khớp nhau gần "
    f"như ngang với mức xếp ngẫu nhiên. ARI của DBSCAN với STING là {vi(dbscan_eval['ari_vs_sting'])}, cao hơn khoảng "
    f"{vi(km_ari.min())} đến {vi(km_ari.max())} của các phân hoạch K-Means. "
    f"Trong {int(sting_eval['n_noise'])} điểm ngoài vùng dày của STING có {shared_noise} điểm cũng là "
    f"nhiễu của DBSCAN, và {big_kept} trong {int(big_cluster['n'])} điểm của cụm lớn nhất của STING nằm chung một cụm của DBSCAN. "
    f"Vì nhãn −1 được đếm như một nhóm khi đếm cặp, riêng {shared_noise} điểm nhiễu chung này góp "
    f"{dotted(shared_noise * (shared_noise - 1) // 2)} cặp cùng nhóm, cùng cụm. "
    "K-Means gán mọi điểm vào một cụm nào đó và không có nhãn nhiễu, nên không giữ được các điểm ngoài vùng dày này."
)

h1("CHƯƠNG 6. KIỂM TRA ĐỘ BỀN VÀ GIỚI HẠN")

h2("6.1. Độ nhạy của lưới và phép đối chứng")
shift_rows = [
    row for row in read_csv("results/sting_2d_deep_dive.csv")
    if row["section"] == "grid_shift_2d" and row["subgroup"] != "shift=(0.00,0.00)"
]
shift_clusters = [int(row["k_or_dense"]) for row in shift_rows]
shift_coverage = [round(float(row["metric_2"]) * observed_eligible) for row in shift_rows]
body(
    f"Trong {len(shift_rows)} pha dịch gốc lưới, số cụm trên mẫu lịch sử thay đổi từ {min(shift_clusters)} đến "
    f"{max(shift_clusters)}. Số tỉnh năm 2024 vào cụm nằm trong khoảng {min(shift_coverage)}–{max(shift_coverage)} "
    f"trên {observed_eligible} tỉnh đủ điểm. Khi giữ nguyên ô dày và cho nối chạm góc, ba vùng liên thông nhập lại."
)
body(
    "Trên cùng mẫu giao, K-Means có Silhouette cao hơn STING [3, 4, 5]. "
    "STING cho phép truy lại ô, số điểm lịch sử và quy tắc nối đã dẫn đến nhãn. "
    "Ở nhiều chiều, dữ liệu phân tán qua nhiều ô hơn. Các thử nghiệm lưới phân vị và CLIQUE [4] khảo sát cách giảm tình trạng đó."
)
body(
    "Khi siết điều kiện cân bằng để mỗi cụm chiếm ít nhất 5% số điểm đã vào cụm và cụm lớn nhất "
    "chiếm tối đa 85% số điểm đã vào cụm, toàn bộ phép quét chưa tìm được cấu hình đạt điều kiện. "
    "Vì vậy, hai cụm nhỏ trong kết quả chính cần được đọc như những vùng ít quan sát."
)

h2("6.2. Dự báo và nguồn đối chiếu")
forecast = json.loads((ROOT / "results/papi_forecast_2024.json").read_text(encoding="utf-8"))
prediction = next(row for row in forecast["grid"] if row["method"] == "forecast")
outside_n = prediction["out_correct"] + prediction["missed_out"]
body(
    "Dự báo Ridge [14] được chiếu lên lưới đã học để kiểm tra mức khớp với nhãn từ PAPI quan sát. "
    f"Phép thử nhận ra {prediction['out_correct']}/{outside_n} trường hợp ngoài vùng dày trên các tỉnh đối chiếu được. "
    "Do đó, kết quả mô tả năm 2024 trong Chương 5 dùng điểm quan sát."
)
body(
    "PCI, GRDP/người và tỷ lệ hộ nghèo cung cấp bối cảnh đối chiếu [15], [16]. "
    "Sau khi tính đến năm và việc quan sát lặp theo tỉnh [17], cả ba phép so sánh đều chưa đủ bằng chứng "
    "về chênh lệch giữa Cụm 2 và nhóm ngoài vùng dày ở ngưỡng 5%."
)

h2("6.3. Giới hạn diễn giải")
body(
    "Hai trục PAPI bao quát hai mặt của quản trị và dịch vụ công. Kết quả còn phụ thuộc biên lưới, ngưỡng ô dày "
    "và những quan sát đủ điểm. Mật độ là tần suất xuất hiện của các cặp điểm trong mẫu lịch sử. "
    "Các nhóm mô tả hỗ trợ kiểm tra thêm với hồ sơ của từng tỉnh."
)

h2("6.4. Độ nhạy khi dịch gốc lưới và loại lịch sử từng tỉnh")
body(
    f"Từ {len(history)} quan sát lịch sử đã chuẩn hóa, nhóm giữ bề rộng ô của lưới tham chiếu, ngưỡng 5 "
    "và kề cạnh. Gốc mỗi trục dịch về phía cận dưới 0, ¼, ½ hoặc ¾ bề rộng ô. Một trục có dịch "
    "có thể có thêm ô ở mép để giữ nguyên bề rộng. So từng pha với pha gốc giúp tách ảnh hưởng của "
    "vị trí vạch chia khỏi ảnh hưởng của ngưỡng và cách nối."
)
body(
    f"Hình {FIG_NO[0] + 1} ghép bốn phép đối chiếu của notebook mở rộng. Khung A cho 16 tổ hợp dịch "
    "kể cả pha gốc. Khung B đặt 61 tỉnh quan sát lên lưới học từ 808 dòng. Khung C dùng 364 cặp "
    "phần dư ngoài mẫu để hiệu chuẩn vùng dự báo đồng thời, rồi chấm trên 59 tỉnh hồi kiểm năm 2024. "
    "Khung D vẽ thay đổi từ trung bình 2011–2013 đến trung bình 2022–2024 của 63 tỉnh.",
    keep_with_next=True,
)
notebook_figure(extended_nb, "Hình 9.3", "Kiểm tra lưới và diễn biến PAPI trên hai trục STING", 16.5)
shift_ari = [float(row["metric_1"]) for row in shift_rows]
shift_agreement = min(float(row["metric_4"]) for row in shift_rows)
body(
    f"Trong 15 pha dịch, ARI [12] của phân hoạch {len(history)} dòng lịch sử (kể cả nhãn −1) dao động "
    f"{vi(min(shift_ari))}–{vi(max(shift_ari))}. Trên {observed_eligible} tỉnh đủ điểm năm 2024, "
    f"pha thấp nhất có {round(shift_agreement * observed_eligible)}/{observed_eligible} tỉnh giữ trạng thái "
    "trong hoặc ngoài vùng dày. Trạng thái nhị phân có thể giữ nguyên ngay cả khi các thành phần liên thông "
    "trên mẫu lịch sử thay đổi."
)

body(
    f"**Độ nhạy theo tỉnh:** Xét cả 16 vị trí lưới, {province_stats['always_in']} tỉnh luôn ở trong và "
    f"{province_stats['always_out']} tỉnh luôn ở ngoài vùng dày. Hình {FIG_NO[0] + 1} cho thấy "
    f"{len(province_stats['border'])} tỉnh còn lại, gồm {province_stats['from_in']} tỉnh ở trong và "
    f"{province_stats['from_out']} tỉnh ở ngoài vùng dày trên lưới gốc.",
    keep_with_next=True,
)
stability_png, = [
    out["data"]["image/png"] for cell in saved_notebooks[extended_nb]["cells"]
    if "sting-2d-deep-grid" in cell["metadata"].get("tags", [])
    for out in cell["outputs"] if "image/png" in out.get("data", {})
]
figure(BytesIO(b64decode("".join(stability_png))), "Số lần vào vùng dày của 12 tỉnh đổi trạng thái qua 16 vị trí lưới", 15.5)
body(
    "Điện Biên vào vùng dày ở 14/16 vị trí, còn Phú Thọ chỉ vào ở 2/16 vị trí dù cả hai cùng thuộc "
    "Cụm 2 trên lưới gốc. Tần suất này mô tả độ nhạy với các vạch chia đã thử. Các vị trí lưới được "
    "chọn có chủ đích nên tần suất không thể dùng làm xác suất dự báo."
)
body(
    "**Loại lịch sử từng tỉnh:** Với mỗi tỉnh đủ điểm năm 2024, nhóm bỏ các dòng 2011–2023 của tỉnh đó, "
    "tính lại trung bình, độ lệch chuẩn và biên lưới từ 62 tỉnh còn lại. Nhóm giữ hai chỉ tiêu, lưới "
    "16 × 16, ngưỡng 5 và quy tắc chung cạnh rồi gán điểm năm 2024 của tỉnh vừa loại. "
    "Vì mã cụm có thể đổi khi dựng lại lưới, nhóm chỉ so trạng thái trong hoặc ngoài vùng dày."
)
body(
    f"**{province_stats['kept']}/{observed_eligible} tỉnh giữ trạng thái:** Đồng Nai chuyển từ trong ra ngoài "
    f"vùng dày và cũng chỉ vào vùng dày ở {province_stats['dong_nai']}/16 vị trí lưới. "
    "Khi bỏ lịch sử một tỉnh, cả biên lưới và số điểm trong ô có thể thay đổi. Phép thử này đánh giá "
    "độ nhạy của cấu hình đã chọn, chưa tách riêng tác động của từng yếu tố."
)

h2("6.5. Độ nhạy với quy tắc kề, ngưỡng đếm và bộ lọc ô")
body(
    f"Hình {FIG_NO[0] + 1} minh họa cách đổi ngưỡng và độ phân giải trên 869 quan sát toàn kỳ. "
    "Đọc ba khung 16 × 16 để thấy số điểm ngoài vùng dày tăng từ 85 lên 171 rồi 271 khi ngưỡng tăng từ 3 "
    "lên 5 rồi 8. Khung 4 × 4 với ngưỡng 5 cho sáu điểm ngoài vùng dày. Ô lớn hơn chứa nhiều quan sát hơn "
    "nên điều kiện đếm có thể giữ lại một tập ô khác.",
    keep_with_next=True,
)
notebook_figure(main_nb, "Hình 3.6", "Tác động của ngưỡng đếm và độ phân giải trên 869 quan sát toàn kỳ", 16.3)
body(
    "Ở một phép thử riêng trên lưới tham chiếu 808 dòng, đổi từ kề cạnh sang kề cả góc tại ngưỡng 5 "
    "làm ba cụm nhập thành một. Cả hai cách giữ 56 ô dày và gán 48/61 tỉnh năm 2024. "
    "Trong phép thử này, cách nối ảnh hưởng số cụm còn tiêu chí giữ ô và trạng thái vào cụm giữ nguyên."
)
body(
    f"**Hai góc quyết định liên thông:** Hình {FIG_NO[0]+1} phóng to vùng có hai tiếp xúc chéo. "
    f"Cặp {walk['links'][0]} nối cụm 0 với cụm 2. Cặp {walk['links'][1]} nối cụm 1 với cụm 2. "
    "Khi chỉ nối cạnh, ba cụm có 5, 16 và 629 quan sát. Nối cả góc cho một cụm 650 quan sát. "
    "Cả 158 điểm ngoài vùng dày vẫn ở ngoài, dù số cụm đã thay đổi."
)
notebook_figure(extended_nb, "Hình 9.1", "Hai cặp ô dày chạm góc trên lưới PAPI 2011–2023. Số trong ô là số quan sát", 15.7)
body(
    "Tùy chọn significance_z thay đổi chính điều kiện giữ ô. Ở ngưỡng z = 2, số ô dày giảm từ "
    "56 xuống 47 và số tỉnh vào cụm năm 2024 giảm từ 48 xuống 40. Bộ lọc này tắt trong cấu hình chính. "
    "Khi so các cấu hình, cần đọc đồng thời số ô dày, liên thông và số điểm được gán."
)

h2("6.6. Lưới chia đều, lưới phân vị và không gian con")
body(
    "Số ô danh nghĩa tăng nhanh khi thêm trục. Giữ 16 khoảng trên mỗi trục thì từ hai lên ba trục "
    "làm số ô tăng từ 256 lên 4.096. Lưới phân vị dời vạch chia theo phân bố biên của từng trục. "
    "CLIQUE [4] tìm ô dày trên các tập con của trục và nối các ô dày trong từng không gian con."
)
# Số cụm, độ phủ và số tỉnh của lưới phân vị và CLIQUE lấy từ kết quả đã lưu.
dim_grids = pd.read_csv(ROOT / "results/high_dim_sting.csv").set_index("method")
QUANTILE_2D = "2D Quantile (4.2, 6.1) L=3 f=4 lv=2 mc=5"
CLIQUE_5D = "CLIQUE Uniform 5D (1.3, 4.1..4.4) tau=0.03"
quantile_row = dim_grids.loc[QUANTILE_2D]
clique_row = dim_grids.loc[CLIQUE_5D]
clique_sizes = [int(size) for size in re.findall(r"\d+", str(clique_row["cluster_sizes"]))]
assert len(clique_sizes) == 2
body(
    f"Trên hai trục chính, lưới phân vị tạo {int(quantile_row['n_clusters'])} cụm và gán "
    f"{round(float(quantile_row['holdout_2024_cov']) * observed_eligible)}/{observed_eligible} tỉnh, "
    f"so với {count_word(grid.n_clusters_)} cụm và {observed_counts['in_cluster']}/{observed_eligible} tỉnh "
    f"của lưới chia đều. Ví dụ CLIQUE trên năm chiều tìm hai nhóm có {clique_sizes[0]} và {clique_sizes[1]} "
    f"quan sát, phủ {vi(100 * float(clique_row['coverage_train']), 1)}% trong "
    f"{history_n} dòng lịch sử và gán "
    f"{round(float(clique_row['holdout_2024_cov']) * observed_eligible)}/{observed_eligible} tỉnh. "
    "Các kết quả này cho thấy việc thu được thêm vùng nhỏ có thể đi kèm "
    "độ phủ thấp hơn. Lưới hai trục chia đều cung cấp tọa độ giải thích được và độ phủ cao hơn trong các ca so này."
)

h2("6.7. Độ chính xác của dự báo điểm và của trạng thái STING")
unpaired_outside = [
    row["province_vi"] for row in observed
    if row["province_code"] not in year_23 and year_24.get(row["province_code"]) == -1
]
assert len(unpaired_outside) == observed_eligible - paired_count == outside_2024 - outside_n == 2
assert paired_count == prediction["n"] == forecast["comparable_count"]
assert prediction["out_correct"] == prediction["false_out"] == 0
body(
    f"**Mẫu đối chiếu dự báo:** Trong {observed_eligible} tỉnh đủ điểm PAPI năm 2024, {outside_2024} tỉnh nằm ngoài "
    f"vùng dày. Trong nhóm này, {unpaired_outside[0]} và {unpaired_outside[1]} thiếu điểm của cả hai chỉ tiêu "
    "4.2 và 6.1 năm 2023 nên không có dự báo cho năm 2024. "
    f"Mẫu đối chiếu vì thế còn {paired_count} tỉnh, gồm {paired_count - outside_n} tỉnh trong vùng dày "
    f"và {outside_n} tỉnh ngoài vùng dày.",
    keep_with_next=True,
)
body(
    f"Hình {FIG_NO[0] + 1} so sánh điểm dự báo với điểm quan sát trên cùng một lưới. "
    f"Khi dùng điểm do Ridge dự báo, STING xếp cả {paired_count} tỉnh vào vùng dày, "
    f"bỏ sót cả {outside_n} tỉnh thực tế nằm ngoài. Sai số điểm nhỏ vẫn có thể làm đổi nhãn tại biên ô.",
    keep_with_next=True,
)
notebook_figure(main_nb, "Hình 6.2", f"Vị trí dự báo và vị trí quan sát của {paired_count} tỉnh trên lưới tham chiếu", 15.4)
backtest = read_csv("results/future_work_backtest.csv")
annual_grid_scores = [row for row in backtest if row["target"] == "sd_4_2"]
recall_forecast = np.mean([float(row["out_recall_forecast"]) for row in annual_grid_scores])
recall_persistence = np.mean([float(row["out_recall_carry"]) for row in annual_grid_scores])
body(
    f"Trong sáu mốc hồi kiểm theo năm gốc 2018–2023, tỷ lệ nhận diện vùng ngoài trung bình là "
    f"{vi(100 * recall_forecast, 1)}% khi dự báo và {vi(100 * recall_persistence, 1)}% khi giữ điểm "
    "của năm trước. Các mốc sớm dùng lại cấu hình đã chọn từ dữ liệu lịch sử nên mang ý nghĩa thăm dò. "
    "Kết quả quan sát năm 2024 trong Chương 5 dùng trực tiếp điểm PAPI đã ghi nhận."
)

h2("6.8. Thay từng thành phần của STING")
ablation = pd.read_csv(ROOT / "results/sting_ablation.csv")
ablation_baseline = ablation.loc[ablation["is_baseline"]].iloc[0]
assert int(ablation_baseline["holdout_in_cluster"]) == observed_counts["in_cluster"]
assert int(ablation_baseline["holdout_n"]) == observed_eligible


def ablation_option(text: str):
    return ablation.loc[ablation["option"].eq(text)].iloc[0]


def largest_size(row) -> int:
    return max(json.loads(row["cluster_sizes"]))


body(
    "Ablation đổi một thành phần của STING, giữ nguyên phần còn lại rồi so kết quả với cấu hình đầy đủ: "
    f"lưới {resolution} × {resolution}, ngưỡng {min_count}, kề cạnh và không dùng bộ lọc ô. Bốn thành phần được thử là "
    "ngưỡng số điểm của ô dày, tầng lưới dùng để gán nhãn, quy tắc nối ô và bộ lọc ô cha–con. Mọi phép thử dùng lại "
    f"{len(history)} quan sát lịch sử và {observed_eligible} tỉnh đủ điểm năm 2024."
)
body(
    f"Bảng {TABLE_NO[0] + 1} tóm tắt kết quả. ARI tính trên {len(history)} điểm lịch sử, kể cả nhãn −1. Cột đổi trạng thái "
    "đếm số quan sát lịch sử chuyển giữa trong và ngoài vùng dày. Với 61 tỉnh đủ điểm năm 2024, cột vào cụm "
    "đếm các tỉnh được gán cụm. Cột giữ trạng thái đếm các tỉnh vẫn ở trong hoặc vẫn ở ngoài vùng dày như "
    "với cấu hình đầy đủ.",
    keep_with_next=True,
)
ablation_rows = []
previous_component = None
for _, row in ablation.iterrows():
    ablation_rows.append([
        row["component"] if row["component"] != previous_component else "", row["option"],
        str(int(row["n_clusters"])), str(int(row["n_dense_cells"])), percent(row["noise_ratio"]),
        vi(row["ari_vs_full"]), str(int(row["train_status_changed"])),
        str(int(row["holdout_in_cluster"])), str(int(row["holdout_status_kept"])),
    ])
    previous_component = row["component"]
ablation_table = report_table(
    ["Thành phần", "Lựa chọn", "Số cụm", "Số ô dày", "Ngoài vùng dày", "ARI", "Đổi trạng thái", "Vào cụm 2024", "Giữ trạng thái 2024"],
    ablation_rows,
    [3.1, 3.0, 1.2, 1.3, 1.7, 1.3, 1.7, 1.5, 1.6],
    "Ablation: đổi từng thành phần của STING và so với cấu hình đầy đủ",
    keep_together=True,
)
# One label spans each contiguous group of alternatives in the first column.
group_start = 1
for end in range(1, len(ablation_rows) + 1):
    if end == len(ablation_rows) or ablation_rows[end][0]:
        if end > group_start:
            ablation_table.cell(group_start, 0).merge(ablation_table.cell(end, 0))
        group_start = end + 1
lowered, raised, tighter = ablation_option("3 điểm"), ablation_option("7 điểm"), ablation_option("6 điểm")
raise_rows = ablation.loc[ablation["option"].isin(["6 điểm", "7 điểm", "8 điểm"])]
assert raise_rows["holdout_in_cluster"].nunique() == 1
body(
    "Ngưỡng số điểm của ô dày quyết định ô nào được giữ lại, nên đổi ngưỡng làm đổi cả số cụm lẫn độ phủ. Hạ ngưỡng từ "
    f"{min_count} xuống 3 điểm làm số ô dày tăng từ {int(ablation_baseline['n_dense_cells'])} lên "
    f"{int(lowered['n_dense_cells'])}, tỷ lệ ngoài vùng dày giảm từ {percent(ablation_baseline['noise_ratio'])} còn "
    f"{percent(lowered['noise_ratio'])} và {int(lowered['train_moved_in'])} quan sát lịch sử mới vào cụm. Nâng ngưỡng lên "
    f"7 điểm thì chỉ còn một cụm với {largest_size(raised)} điểm và {int(raised['train_moved_out'])} quan sát bị đưa ra ngoài "
    f"vùng dày. Ở các ngưỡng 6, 7 và 8, có {int(tighter['holdout_in_cluster'])} trên {observed_eligible} tỉnh năm 2024 vào "
    "cụm, ít hơn "
    f"{int(ablation_baseline['holdout_in_cluster'] - tighter['holdout_in_cluster'])} tỉnh so với cấu hình đầy đủ."
)
tighter_kept = sum(json.loads(tighter["cluster_sizes"]))
body(
    f"Silhouette tính trên các điểm còn lại tăng từ {vi(ablation_baseline['silhouette'])} lên {vi(tighter['silhouette'])} khi "
    f"ngưỡng lên 6 điểm, nhưng khi đó chỉ còn {tighter_kept} điểm trong {int(tighter['n_clusters'])} cụm nên giá trị này không so "
    "trực tiếp được với cấu hình đầy đủ. Các điểm bị đưa ra cũng không phải là những điểm kém gọn: s(i) trung bình của "
    f"{int(tighter['train_moved_out'])} điểm này trong cấu hình đầy đủ là {vi(tighter['moved_out_baseline_silhouette'], 2)}, cao hơn "
    f"mức {vi(ablation_baseline['silhouette'], 2)} của cả phân hoạch."
)
level_one = ablation_option("Tầng 1 (lưới 4×4)")
body(
    f"Dùng tầng 1 (lưới {int(level_one['grid_side'])} × {int(level_one['grid_side'])}) để gán nhãn là phép đổi làm phân hoạch khác "
    f"xa cấu hình đầy đủ nhất: gần hết dữ liệu gộp thành một cụm {largest_size(level_one)} điểm, ARI còn "
    f"{vi(level_one['ari_vs_full'])} và {int(level_one['train_moved_in'])} quan sát mới vào cụm. Cả "
    f"{int(level_one['holdout_in_cluster'])} tỉnh năm 2024 đều vào cụm, nhưng chỉ {int(level_one['holdout_status_kept'])} tỉnh giữ "
    "nguyên trạng thái."
)
corner, filtered = ablation_option("Kề 8 hướng (thêm ô chạm góc)"), ablation_option("Bật với z = 2,0")
body(
    f"Nối thêm ô chạm góc gộp ba cụm thành một cụm {largest_size(corner)} điểm và không quan sát nào đổi trạng thái. Trên "
    f"{observed_eligible} tỉnh năm 2024 vẫn có {int(corner['holdout_in_cluster'])} tỉnh vào cụm. Bộ lọc ô cha–con với "
    f"z = 2,0 làm số ô dày giảm từ {int(ablation_baseline['n_dense_cells'])} xuống {int(filtered['n_dense_cells'])}, đưa tỷ lệ "
    f"ngoài vùng dày lên {percent(filtered['noise_ratio'])} và làm {int(filtered['train_moved_out'])} quan sát lịch sử bị đưa ra "
    f"ngoài vùng dày. Cấu hình này cho {int(filtered['holdout_in_cluster'])} trên {observed_eligible} tỉnh năm 2024 vào cụm và giữ "
    f"trạng thái của {int(filtered['holdout_status_kept'])} tỉnh."
)

h2("6.9. Hiệu năng tính toán")
efficiency = pd.read_csv(ROOT / "results/sting_efficiency.csv")
query = pd.read_csv(ROOT / "results/sting_query_benchmark.csv")
totals = (
    efficiency.loc[efficiency["step"].str.startswith("Tổng")]
    .pivot(index="n", columns="algorithm", values="seconds_median") * 1000
)
assert (query["count"] == query["scanned_count"]).all()
environment = str(efficiency.loc[efficiency["algorithm"].eq("Môi trường đo"), "step"].iat[0]).split(" · ")
body(
    f"**Thời gian phân cụm:** Trên 808 quan sát PAPI, DBSCAN mất {vi(totals.loc[808, 'DBSCAN'], 1)} mili giây, "
    f"STING mất {vi(totals.loc[808, 'STING'], 1)} mili giây và K-Means với k = 3 mất "
    f"{vi(totals.loc[808, 'K-Means k=3'], 1)} mili giây. Để đo ảnh hưởng của cỡ mẫu, nhóm lấy mẫu có hoàn lại "
    "từ 808 điểm đã chuẩn hóa và thêm nhiễu Gauss nhỏ để tránh trùng tọa độ. Bốn mẫu tạo thêm có "
    "1.000, 10.000, 100.000 và 1.000.000 điểm."
)
body(
    f"STING dùng lưới {resolution} × {resolution}, ngưỡng {min_count} điểm và quy tắc kề cạnh. K-Means dùng "
    "k = 3 với 10 lần khởi tạo. DBSCAN dùng ε = 0,2 và min_samples = 5. Nhóm lấy trung vị của 3 đến 11 lần đo. "
    "STING và K-Means chạy thử một lượt trước khi đo. Với DBSCAN, nhóm tính cả lượt đầu và chỉ đo 3 lần ở "
    "100.000 điểm. Môi trường đo gồm "
    + ", ".join([environment[0], environment[1], environment[2], environment[3], environment[-1]])
    + ". Thời gian chạy có thể thay đổi trên máy khác."
)
body(
    f"Bảng {TABLE_NO[0] + 1} so sánh thời gian gán nhãn cho toàn bộ mẫu. Với STING, nhóm cộng thời gian trung vị "
    "của hai bước dựng lưới và tạo cụm. Với K-Means và DBSCAN, bước huấn luyện đã tạo nhãn cho từng điểm. "
    "Nhóm chỉ đo DBSCAN đến 100.000 điểm.",
    keep_with_next=True,
)
report_table(
    ["Số điểm", "STING (dựng lưới + tạo cụm)", "K-Means k = 3", "DBSCAN"],
    [
        [dotted(size)] + [
            "không đo" if pd.isna(row[name]) else vi_ms(row[name]) for name in ("STING", "K-Means k=3", "DBSCAN")
        ]
        for size, row in totals.iterrows()
    ],
    [3.4, 5.2, 4.0, 3.8],
    "Thời gian để có nhãn của mọi điểm theo số điểm (mili giây, trung vị các lần lặp)",
    keep_together=True,
)
efficiency_table = TABLE_NO[0]
assert (totals.loc[10_000:, "STING"] < totals.loc[10_000:, "K-Means k=3"]).all()
assert (totals.loc[10_000:100_000, "STING"] < totals.loc[10_000:100_000, "DBSCAN"]).all()
small_sizes = [808, 1_000]
assert (totals.loc[small_sizes, "DBSCAN"] < totals.loc[small_sizes, ["STING", "K-Means k=3"]].min(axis=1)).all()
growth_sting = totals.loc[1_000_000, "STING"] / totals.loc[10_000, "STING"]
growth_kmeans = totals.loc[1_000_000, "K-Means k=3"] / totals.loc[10_000, "K-Means k=3"]
growth_dbscan = totals.loc[100_000, "DBSCAN"] / totals.loc[10_000, "DBSCAN"]
slowdown = [totals.loc[size, "STING"] / totals.loc[size, "DBSCAN"] for size in small_sizes]
slowdown_low, slowdown_high = vi(min(slowdown), 1), vi(max(slowdown), 1)
slowdown_text = slowdown_low if slowdown_low == slowdown_high else f"{slowdown_low} đến {slowdown_high}"
body(
    f"DBSCAN nhanh nhất ở 808 và 1.000 điểm. Tại hai mốc này, thời gian chạy của STING bằng {slowdown_text} lần "
    "thời gian chạy của DBSCAN. STING nhanh nhất ở 10.000 và 100.000 điểm. Ở một triệu điểm, nhóm chỉ có số đo "
    "của STING và K-Means."
)
body(
    f"Khi cỡ mẫu tăng từ 10.000 lên 1.000.000 điểm, thời gian chạy của STING tăng {vi(growth_sting, 0)} lần "
    f"và của K-Means tăng {vi(growth_kmeans, 0)} lần. Với DBSCAN, khi cỡ mẫu tăng từ 10.000 lên 100.000 điểm, "
    f"thời gian chạy tăng {vi(growth_dbscan, 0)} lần. Một nguyên nhân có thể là khi giữ nguyên bán kính ε, "
    "mật độ điểm càng cao thì mỗi điểm càng có nhiều láng giềng cần xét."
)
body(
    f"**Thời gian truy vấn:** Khung trái của Hình {FIG_NO[0] + 1} biểu diễn số liệu Bảng {efficiency_table} trên thang "
    "logarit. Khung phải so sánh ba cách đếm điểm trong vùng 4 × 4 ô ở tâm lưới, gồm quét từng điểm, đọc thống kê ô "
    "và duyệt lưới từ trên xuống. Vì biên vùng truy vấn trùng với vạch lưới, cả ba cách cho cùng số đếm."
)
notebook_figure(
    main_nb, "Hình 3.8", "Thời gian chạy theo số điểm và thời gian trả lời truy vấn vùng (thang log)", 15.6,
)
core = query.loc[query["box"].eq("4 × 4 ô ở tâm")].pivot(index="n", columns="method", values="seconds") * 1000
scan_name, rect_name, top_name = "Quét từng điểm", "Quét ô (query_rect)", "Từ trên xuống (query_top_down)"
query_rows = []
for size, row in core.iterrows():
    scan, rect = row[scan_name], row[rect_name]
    query_rows.append([
        dotted(size), vi(scan, 3), vi(rect, 3), vi(row[top_name], 3),
        "Đọc thống kê ô" if scan > rect else "Quét từng điểm",
        vi(max(scan / rect, rect / scan), 1),
    ])
body(
    f"Bảng {TABLE_NO[0] + 1} ghi thời gian của cả ba cách. Hai cột cuối chỉ so sánh quét từng điểm với đọc thống kê ô. "
    "Hệ số nhanh hơn bằng thời gian của cách chậm chia cho thời gian của cách nhanh.",
    keep_with_next=True,
)
report_table(
    ["Số điểm", "Quét từng điểm", "Đọc thống kê ô", "Duyệt từ trên xuống", "Cách nhanh hơn", "Nhanh hơn (lần)"],
    query_rows,
    [2.6, 2.9, 2.9, 3.1, 3.1, 2.4],
    "Thời gian trả lời truy vấn vùng 4 × 4 ô ở tâm (mili giây, trung vị các lần lặp)",
    keep_together=True,
)
cell_faster = [size for size in core.index if core.loc[size, scan_name] > core.loc[size, rect_name]]
scan_faster = [size for size in core.index if size not in cell_faster]
top_down_faster = int((core[top_name] < core[rect_name]).sum())
populated = int(query.loc[query["n"].eq(808), "populated_cells"].iat[0])
# Phép đo trước đây của `query_top_down` trên cùng lưới 808 điểm: hộp nhỏ và ba hộp lớn hơn.
earlier_top_down = pd.read_csv(ROOT / "results/rigor_regime_and_sting_bench.csv")
earlier_top_down = earlier_top_down.loc[earlier_top_down["section"].eq("query_top_down_papi")]
assert earlier_top_down["exact_match"].eq(1).all()
tight_box = earlier_top_down.loc[earlier_top_down["regime_or_box"].eq("tight_core")]
tight_visited, tight_total = (int(value) for value in str(tight_box["note"].iat[0]).split(", ")[0].removeprefix("visited=").split("/"))
tight_low, tight_high = vi(tight_box["speedup"].min(), 1), vi(tight_box["speedup"].max(), 1)
tight_speed = tight_low if tight_low == tight_high else f"{tight_low} đến {tight_high}"
body(
    "Vùng truy vấn luôn gồm 16 ô. Thời gian đọc thống kê ô dao động từ "
    f"{vi(core[rect_name].min(), 2)} đến {vi(core[rect_name].max(), 2)} mili giây. Trong khi đó, thời gian quét điểm "
    f"tăng từ {vi(core.loc[808, scan_name], 3)} mili giây ở 808 điểm lên {vi(core.loc[1_000_000, scan_name], 1)} "
    "mili giây ở một triệu điểm. Quét bằng NumPy nhanh hơn với các mẫu "
    + ", ".join(dotted(size) for size in scan_faster)
    + " điểm. Đọc thống kê ô nhanh hơn với các mẫu "
    + " và ".join(dotted(size) for size in cell_faster)
    + " điểm."
)
assert top_down_faster == 0
body(
    f"Ở cả {len(core)} cỡ mẫu, duyệt từ trên xuống mất nhiều thời gian hơn đọc trực tiếp thống kê ô cho vùng 4 × 4. "
    f"Trên lưới 808 điểm, cả ba tầng chỉ có {populated} ô chứa dữ liệu. Việc bỏ qua một số nhánh có thể chưa bù được "
    "chi phí ước lượng xác suất. Trong phép thử riêng với vùng nhỏ gồm bốn ô lá, cách duyệt này chỉ xét "
    f"{tight_visited}/{tight_total} ô và nhanh hơn {tight_speed} lần. Với ba vùng lớn hơn, cách này đều chậm hơn."
)
anatomy = pd.read_csv(ROOT / "results/sting_grid_anatomy.csv")
merge_rows = anatomy.loc[anatomy["section"].eq("merge_invariants")]
recall_rows = anatomy.loc[anatomy["section"].eq("pruning_recall")]
step_rows = anatomy.loc[anatomy["section"].eq("step_growth")].set_index("step")
if merge_rows.empty or recall_rows.empty:
    raise ValueError(
        "results/sting_grid_anatomy.csv thiếu mục merge_invariants hoặc pruning_recall; "
        "đoạn kiểm chứng lưới sẽ không có số liệu để đọc."
    )
assert (merge_rows["max_count_diff"] == 0).all()
assert (merge_rows["max_mean_diff"] < 1e-9).all() and (merge_rows["max_std_diff"] < 1e-9).all()
body(
    f"**Kiểm tra thống kê ô cha:** Ở Mục 12 của notebook mở rộng, nhóm dùng công thức Chan để gộp thống kê "
    f"các ô con rồi đối chiếu với {int(merge_rows['parents_checked'].sum())} ô cha. Số điểm khớp ở mọi ô. "
    "Sai lệch lớn nhất của trung bình và độ lệch chuẩn đều dưới 10^{-9}."
)
body(
    "**Thời gian từng bước:** Với các mẫu từ 10.000 đến 1.000.000 điểm, nhóm đo mức tăng thời gian theo cỡ mẫu "
    "trên thang logarit ở cả hai trục. Hệ số góc bằng 1 tương ứng với thời gian tăng tỷ lệ thuận với số điểm. "
    f"Hệ số đo được là {vi(step_rows.loc['Dựng lưới (fit)', 'slope_tail'], 2)} khi dựng lưới, "
    f"{vi(step_rows.loc['Tạo cụm (cluster)', 'slope_tail'], 2)} khi tạo cụm và "
    f"{vi(step_rows.loc['Gán nhãn (predict)', 'slope_tail'], 2)} khi gán nhãn."
)
recall_by_conf = recall_rows.set_index("confidence")
assert recall_by_conf.loc[0.90, "mean_share_of_conf1"] == 1
assert recall_by_conf.loc[0.90, "mean_recall"] == recall_by_conf.loc[1.00, "mean_recall"]
assert recall_rows["n_boxes"].eq(walk["n"]).all()
body(
    f"**Tỷ lệ thu hồi:** Nhóm thử {walk['n']} hộp truy vấn ngẫu nhiên có biên lệch vạch lưới. "
    "Với mỗi hộp, nhóm chia số điểm STING đếm được cho số điểm tìm thấy khi quét trực tiếp. "
    "Ở chế độ mặc định (`include_partial=False`), STING chỉ đếm các ô lá nằm trọn trong hộp. "
    "Vì vậy, những điểm nằm trong hộp nhưng thuộc ô bị biên cắt qua sẽ bị bỏ sót."
)
body(
    f"Ở cả hai mức tin cậy 0,90 và 1,00, tỷ lệ thu hồi trung bình đều là "
    f"{vi(100 * recall_by_conf.loc[0.90, 'mean_recall'], 1)}%. Mức 0,90 cho cùng số đếm với mức 1,00 "
    "trên từng hộp. Như vậy, trong phép thử này, bật tỉa nhánh không làm mất thêm điểm. "
    "Tăng độ tin cậy lên 1,00 vẫn không khắc phục được phần thiếu ở các ô cắt biên."
)
body(
    "**Sai số tại biên:** Khi bật `include_partial=True`, STING ước lượng số điểm trong phần giao của mỗi ô "
    "với hộp bằng cách nhân số điểm của ô với xác suất một điểm nằm trong hộp (`cell.count × p_one`). "
    f"Ví dụ, với hộp từ 6,5 đến 10,5 bước ô trên mỗi trục, quét trực tiếp đếm được {walk['exact']} điểm. "
    f"Nếu chỉ tính các ô nằm trọn, STING đếm được {walk['whole']} điểm. Khi cộng phần ước lượng ở biên, "
    f"kết quả là {vi(walk['estimate'])} điểm. Phần thập phân xuất hiện vì đây là giá trị ước lượng."
)
body(
    f"Hình {FIG_NO[0]+1} so sánh hai cách đếm trên {walk['n']} hộp, mỗi hộp chứa ít nhất một điểm. "
    "Nhóm chọn ngẫu nhiên hai góc đối diện với hạt giống 42 và đặt độ tin cậy bằng 1 để tắt tỉa nhánh theo xác suất. "
    f"So với quét trực tiếp, sai số tuyệt đối trung bình giảm từ {vi(walk['mae_whole'])} xuống "
    f"{vi(walk['mae_est'])} điểm mỗi hộp khi tính thêm phần cắt biên."
)
notebook_figure(extended_nb, "Hình 12.1", "Sai số đếm trên 200 hộp truy vấn. Chấm phía trên đường 0 biểu thị đếm thừa", 16.2)
body(
    f"Phép ước lượng đếm thừa ở {walk['over']}/{walk['n']} hộp. Tuy vậy, chỉ có {walk['worse']} hộp có sai số tuyệt đối "
    "lớn hơn khi chỉ đếm các ô nằm trọn. Để đếm chính xác, ở Mục 12c nhóm dùng giá trị nhỏ nhất và lớn nhất "
    "trên từng trục để xác định ô nào có thể tính hoặc loại toàn bộ [1, tr. 191]. Nhóm chỉ kiểm tra từng điểm "
    f"ở các ô còn lại. Kết quả khớp với quét trực tiếp ở {walk['refined_matches']}/{walk['n']} hộp. "
    f"Sau khi lập chỉ mục, nhóm đọc lại trung bình {vi(walk['mean_checked'], 2)} điểm mỗi hộp. "
    "Cần đo thời gian chạy riêng để biết cách này có nhanh hơn hay không."
)
h2("6.10. Các tùy chọn mở rộng chưa dùng trong cấu hình bàn giao")
body(
    "Bốn tùy chọn có trong mã nhưng không tham gia cấu hình đã chốt, nên phần này chỉ nêu phạm vi và "
    "giới hạn của chúng. Thứ nhất, `significance_mode=\"complement\"` thay phép so ô con với ô cha "
    "(vốn chứa chính ô con) bằng kiểm định hai mẫu giữa ô con và phần còn lại của ô cha, tính từ "
    "thống kê gộp ở trên. Phép thử vẫn bác bỏ khi bất kỳ trục nào vượt ngưỡng và chưa hiệu chỉnh "
    "đa kiểm định, nên chưa có phổ z chạy lại trên PAPI mà chỉ có ca kiểm thử đơn vị. "
)
body(
    "Thứ hai, `prune_subspaces_mdl()` xếp hạng các không gian con theo độ phủ rồi cắt theo độ dài mã "
    "hoá trong từng nhóm cùng số chiều. Đây là heuristic theo tinh thần Mục 4 của Agrawal và cộng sự [4], "
    "không phải phép chọn bằng độ dài mô tả trên toàn bộ không gian tìm kiếm. "
    "Thứ ba, `minimal_descriptions()` mở rộng hộp tham lam theo từng trục nên bảo đảm phủ đúng các ô dày "
    "của một cụm và loại hộp dư thừa, chứ chưa bảo đảm hộp chữ nhật tối đại theo Mục 3.3. "
    "Thứ tư, `scale_audit(standardized=True)` đổi đại lượng rà soát thang điểm sang Cohen's d của bước "
    "nhảy giữa hai năm liền kề (phương sai gộp theo bậc tự do) với ngưỡng mặc định 0,5 SD thay cho "
    "0,25 điểm thô; pipeline bàn giao vẫn dùng ngưỡng thô. Cả bốn tùy chọn giữ nguyên kết quả đã báo cáo."
)

h1("CHƯƠNG 7. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN").paragraph_format.page_break_before = True

h2("7.1. Kết luận")
body(
    "Trên 808 quan sát lịch sử, 56 ô dày nối thành ba cụm. Cụm 2 chiếm 629/650 quan sát đã vào cụm. "
    "Năm 2024, 48 tỉnh thuộc Cụm 2, 13 tỉnh ở ngoài vùng dày và hai tỉnh thiếu điểm. "
    "Trong 59 tỉnh đủ điểm cả hai năm, bảy tỉnh rời Cụm 2 và năm tỉnh đi vào. "
    "Bốn tỉnh rời cụm tăng cả hai chỉ tiêu. Nhãn STING cho biết mức tập trung của các cặp điểm, "
    "còn chiều biến động phải đọc từ điểm gốc của từng tỉnh."
)
body(
    "Trong 16 vị trí lưới, 49/61 tỉnh giữ nguyên trạng thái. Khi loại lịch sử từng tỉnh, 60/61 tỉnh "
    "giữ trạng thái. Hai phép thử lần lượt trả lời câu hỏi về vị trí vạch chia và thành phần mẫu lịch sử. "
    "Khi đối chiếu hồ sơ, nên xem số điểm trong ô và kết quả qua các vị trí lưới trước khi diễn giải một lần đổi nhãn."
)
km_best_ari = evaluation.loc[[KM2, "K-Means k=3", "K-Means k=4", KM5], "ari_vs_sting"].max()
body(
    "Đánh giá sau phân cụm cho thấy các chỉ số trong không xếp các phương pháp theo cùng một thứ tự, còn ARI và NMI "
    f"chỉ đo mức khớp với phân hoạch STING. DBSCAN khớp với STING ở ARI {vi(dbscan_eval['ari_vs_sting'])} vì giữ được "
    "nhiều điểm ngoài vùng dày ở cùng vị trí, trong khi ARI cao nhất của các phân hoạch K-Means chỉ là "
    f"{vi(km_best_ari)}. Ablation cho thấy ngưỡng ô dày, tầng lưới và bộ lọc ô làm đổi độ phủ năm 2024, còn quy tắc nối "
    "ô chỉ làm đổi số cụm. Trong phép đo của nhóm, DBSCAN nhanh nhất ở 808 và 1.000 điểm. "
    "STING nhanh nhất ở 10.000 và 100.000 điểm, và nhanh hơn K-Means ở một triệu điểm."
)
h2("7.2. Sử dụng kết quả và tái lập")
body(
    "Nhóm đề xuất đối chiếu trường hợp ngoài vùng dày và trường hợp điểm y tế thấp trong Cụm 2 với hồ sơ cùng kỳ. "
    "Nếu tiếp tục phân tích sau sắp xếp hành chính năm 2025, cần thống nhất đơn vị so sánh trước khi nối chuỗi [18]. "
    "Mục 9 của notebook mở rộng tái lập hai phép thử độ nhạy. Trong tệp sting_stability_2024.csv, "
    "các cột phase_* và inside_without_history dùng 1 cho trong vùng dày, 0 cho ngoài vùng dày và "
    "để trống khi thiếu điểm. Hướng dẫn trong gói nộp nêu cách chạy lại ba notebook dưới đây.",
    align=WD_ALIGN_PARAGRAPH.LEFT,
)
for notebook_name in notebooks:
    body(f"**{notebook_name} ({notebook_cells[notebook_name]} ô mã).**")



h1("TÀI LIỆU THAM KHẢO").paragraph_format.page_break_before = True

refs = REFERENCES

for idx, (citation_text, links) in enumerate(refs, start=1):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    para.paragraph_format.left_indent = Cm(0.8)
    para.paragraph_format.first_line_indent = Cm(-0.8)
    para.paragraph_format.line_spacing = 1.1
    para.paragraph_format.space_before = Pt(0)
    para.paragraph_format.space_after = Pt(2)
    para.paragraph_format.keep_together = True
    para.paragraph_format.widow_control = True
    set_run(para.add_run(f"[{idx}]  "), 11.5, bold=True, color=INK)
    for j, part in enumerate((citation_text + " ").split("*")):
        set_run(para.add_run(part), 11.5, italic=bool(j % 2), color=INK)
    for k_link, url in enumerate(links):
        if k_link > 0:
            set_run(para.add_run(" · "), 11.5, color=INK)
        reference_link(para, url, url, size=11)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    apply_reference_style(doc)
    for level in (1, 2, 3):
        fmt = doc.styles[f"TOC {level}"].paragraph_format
        fmt.line_spacing = Pt(13.25)
        fmt.space_before = Pt(1 if level == 1 else 0)
        fmt.space_after = Pt(0)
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
    print(f"Saved {args.output} ({FIG_NO[0]} figures, {TABLE_NO[0]} tables, {len(refs)} refs)")


if __name__ == "__main__":
    main()
