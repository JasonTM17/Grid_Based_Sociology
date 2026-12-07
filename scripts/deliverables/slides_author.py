"""Author the upgraded 15-slide editable STING–PAPI defense deck (`slides/Nhom15_STING_PAPI.pptx`).

Preserves the two existing native Excel-backed editable charts (Slide 4 bar chart
and Slide 6 scatter chart) and Slides 1, 3, 4, 5, 6, 7, 13 (updating page footers
to `NN / 15`), while upgrading Slides 2, 8, 10, 11, 15 and authoring dedicated
visual slides 09 (Hồi quy 17 cấu hình & Conformal 90%), 12 (Suy luận bảng CR1/TWFE,
FDR 383 không gian con & Moran's I), and 14 (Điểm y tế công lập theo nhóm tỉnh).

Usage:
    python scripts/deliverables/slides_author.py
"""
from __future__ import annotations

import csv
import posixpath
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from PIL import Image as PilImage
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

TEMPLATE = ROOT / "assets" / "sting_papi_slides_template.pptx"
OUT = ROOT / "slides" / "Nhom15_STING_PAPI.pptx"
REPO_URL = "https://github.com/JasonTM17/Grid_Based_Sociology/blob/main/"
FONT = "Arial"

COLORS = {
    "navy": RGBColor(0x0F, 0x2B, 0x46),
    "teal": RGBColor(0x14, 0x6F, 0x78),
    "blue": RGBColor(0x12, 0x7E, 0xA1),
    "orange": RGBColor(0xB9, 0x56, 0x2A),
    "gold": RGBColor(0xB1, 0x7E, 0x20),
    "gray": RGBColor(0x56, 0x65, 0x74),
    "light": RGBColor(0xF3, 0xF6, 0xF8),
    "line": "D7E0E7",
    "ink": RGBColor(0x1B, 0x28, 0x34),
    "white": RGBColor(0xFF, 0xFF, 0xFF),
    "paleBlue": RGBColor(0xE9, 0xF2, 0xF8),
    "paleTeal": RGBColor(0xE8, 0xF4, 0xF2),
}


def _px(v: float):
    return Inches(v / 96.0)


def _pt(px_size: float):
    return Pt(px_size * 0.75)


def _dec(val: float, digits: int = 3) -> str:
    return f"{val:.{digits}f}".replace(".", ",").replace("-", "−")


def _pct(val: float, digits: int = 1) -> str:
    return f"{val * 100:.{digits}f}%".replace(".", ",")


def _p_str(val: float) -> str:
    if val < 1e-4:
        return f"{val:.2e}".replace(".", ",")
    return f"{val:.4f}".replace(".", ",")


def _clear_slide_shapes(slide) -> None:
    sp_tree = slide.shapes._spTree
    for child in list(sp_tree)[2:]:
        sp_tree.remove(child)
    embed_attr = qn("r:embed")
    used_rids = {el.get(embed_attr) for el in slide._element.iter() if el.get(embed_attr)}
    for rid, rel in list(slide.part.rels.items()):
        if rel.reltype.endswith("/image") and rid not in used_rids:
            slide.part.drop_rel(rid)


def _strip_unreferenced_media(pptx_path: Path) -> None:
    """Remove orphaned `ppt/media/*` entries with zero `.rels` references anywhere in the PPTX."""
    with zipfile.ZipFile(pptx_path, "r") as zin:
        names = zin.namelist()
        referenced: set[str] = set()
        for name in names:
            if not name.endswith(".rels"):
                continue
            rels_dir = posixpath.dirname(name)
            owner_dir = posixpath.dirname(rels_dir) if posixpath.basename(rels_dir) == "_rels" else rels_dir
            root = ET.fromstring(zin.read(name))
            for rel_el in root:
                if rel_el.attrib.get("TargetMode") == "External":
                    continue
                target = rel_el.attrib.get("Target", "")
                if not target:
                    continue
                resolved = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(owner_dir, target))
                referenced.add(resolved)
        orphans = {n for n in names if n.startswith("ppt/media/") and n not in referenced}
        if not orphans:
            return
        tmp_path = pptx_path.with_suffix(".tmp.pptx")
        with zipfile.ZipFile(tmp_path, "w") as zout:
            for item in zin.infolist():
                if item.filename in orphans:
                    continue
                zout.writestr(item, zin.read(item.filename))
    tmp_path.replace(pptx_path)


def _set_page_footer(slide, page_num: int, total: int = 15) -> None:
    label = f"{page_num:02d} / {total:02d}"
    for sh in slide.shapes:
        if sh.name == "page" and sh.has_text_frame:
            para = sh.text_frame.paragraphs[0]
            if para.runs:
                para.runs[0].text = label
            else:
                para.text = label
            return


def _set_notes(slide, prose: str, files: list[str] | None = None, links: list[str] | None = None) -> None:
    refs = [REPO_URL + f for f in (files or [])] + (links or [])
    body = prose if not refs else f"{prose}\n\nNguồn kiểm chứng:\n" + "\n".join(refs)
    tf = slide.notes_slide.notes_text_frame
    tf.text = body


def _add_text(
    slide,
    name: str,
    value: str,
    x: float,
    y: float,
    w: float,
    h: float,
    size_px: float = 24,
    color: RGBColor = COLORS["ink"],
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
):
    box = slide.shapes.add_textbox(_px(x), _px(y), _px(w), _px(h))
    box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.TOP

    lines = str(value).split("\n")
    for idx, line in enumerate(lines):
        para = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        para.alignment = align
        run = para.add_run()
        run.text = line
        run.font.name = FONT
        run.font.size = _pt(size_px)
        run.font.bold = bold
        run.font.color.rgb = color
    return box


def _add_chrome(slide, title_txt: str, source_txt: str, page_num: int, total: int = 15) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = COLORS["white"]
    _add_text(slide, "title", title_txt, 60, 44, 1160, 90, size_px=44, color=COLORS["navy"], bold=True)
    _add_text(slide, "source", source_txt, 60, 674, 1090, 27, size_px=16.8, color=COLORS["gray"], bold=False)
    _add_text(
        slide,
        "page",
        f"{page_num:02d} / {total:02d}",
        1150,
        674,
        70,
        26,
        size_px=17,
        color=COLORS["gray"],
        bold=False,
        align=PP_ALIGN.RIGHT,
    )


def _add_card_rect(
    slide,
    name: str,
    x: float,
    y: float,
    w: float,
    h: float,
    fill_color: RGBColor,
):
    shape = slide.shapes.add_shape(1, _px(x), _px(y), _px(w), _px(h))
    shape.name = name
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    shape.line.color.rgb = RGBColor(0xD7, 0xE0, 0xE7)
    shape.line.width = Pt(0.75)
    return shape


def _set_cell_borders(cell, line_hex: str = COLORS["line"]) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        old = tc_pr.find(qn(tag))
        if old is not None:
            tc_pr.remove(old)
        ln = parse_xml(
            f'<{tag} {nsdecls("a")} w="9525">'
            f'<a:solidFill><a:srgbClr val="{line_hex}"/></a:solidFill>'
            f'<a:prstDash val="solid"/>'
            f"</{tag}>"
        )
        tc_pr.append(ln)


def _add_table(
    slide,
    name: str,
    rows_data: list[list[str]],
    x: float,
    y: float,
    widths: list[float],
    heights: list[float],
    font_px: float = 20,
):
    n_rows = len(rows_data)
    n_cols = len(widths)
    tbl_shape = slide.shapes.add_table(
        n_rows,
        n_cols,
        _px(x),
        _px(y),
        _px(sum(widths)),
        _px(sum(heights)),
    )
    tbl_shape.name = name
    tbl = tbl_shape.table
    tbl.first_row = False
    tbl.horz_banding = False
    tbl.vert_banding = False
    tbl.first_col = False
    tbl.last_col = False

    for c_idx, col_w in enumerate(widths):
        tbl.columns[c_idx].width = _px(col_w)
    for r_idx, row_h in enumerate(heights):
        tbl.rows[r_idx].height = _px(row_h)

    for r_idx, row_vals in enumerate(rows_data):
        for c_idx, val in enumerate(row_vals):
            cell = tbl.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = (
                COLORS["teal"] if r_idx == 0 else (COLORS["light"] if r_idx % 2 == 0 else COLORS["white"])
            )
            cell.margin_left = 91440
            cell.margin_right = 91440
            cell.margin_top = 36000
            cell.margin_bottom = 36000
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            _set_cell_borders(cell)

            tf = cell.text_frame
            tf.word_wrap = True
            lines = str(val).split("\n")
            for l_idx, line in enumerate(lines):
                p = tf.paragraphs[0] if l_idx == 0 else tf.add_paragraph()
                p.alignment = PP_ALIGN.LEFT if c_idx == 0 else PP_ALIGN.CENTER
                run = p.add_run()
                run.text = line
                run.font.name = FONT
                run.font.size = _pt(font_px)
                run.font.bold = (r_idx == 0)
                run.font.color.rgb = COLORS["white"] if r_idx == 0 else COLORS["ink"]
    return tbl_shape


def _fit_picture(slide, img_path: Path, x: float, y: float, max_w: float, max_h: float):
    with PilImage.open(img_path) as im:
        iw, ih = im.size
    scale = min(max_w / iw, max_h / ih)
    w_px = iw * scale
    h_px = ih * scale
    left = x + (max_w - w_px) / 2.0
    top = y + (max_h - h_px) / 2.0
    return slide.shapes.add_picture(str(img_path), _px(left), _px(top), width=_px(w_px), height=_px(h_px))


def _reorder_slides(prs: Presentation, order_indices: list[int]) -> None:
    sld_id_lst = prs.slides._sldIdLst
    items = list(sld_id_lst)
    reordered = [items[idx] for idx in order_indices]
    for el in items:
        sld_id_lst.remove(el)
    for el in reordered:
        sld_id_lst.append(el)


def build_detailed_deck(
    evidence: dict,
    out_path: Path = OUT,
    template_path: Path = TEMPLATE,
) -> Path:
    """Author the 15-slide deck from `template_path` + `evidence`."""
    prs = Presentation(str(template_path))
    blank_layout = prs.slide_layouts[5]

    # Resolve original semantic slides cleanly even if called idempotently
    def _find_idx_by_title(substr: str, fallback: int) -> int:
        for i, sl in enumerate(prs.slides):
            for sh in sl.shapes:
                if sh.name == "title" and sh.has_text_frame and substr in sh.text:
                    return i
        return fallback

    if len(prs.slides) == 12:
        # Insert slides for regression, panel inference, and group-level health statistics.
        idx_s9_reg = len(prs.slides)
        prs.slides.add_slide(blank_layout)
        idx_s12_inf = len(prs.slides)
        prs.slides.add_slide(blank_layout)
        idx_s14_sys = len(prs.slides)
        prs.slides.add_slide(blank_layout)
        # Reorder 12 original slides + 3 new slides into clean 15-slide sequence:
        # 0:S1, 1:S2, 2:S3, 3:S4(chart), 4:S5, 5:S6(chart), 6:S7(LangSon), 7:S8,
        # 12:S9(RegDeep), 9:S10(HighDim), 8:S11(External), 13:S12(PanelInfCR1),
        # 10:S13(Stats2024), 14:S14(System/Delivery), 11:S15(Conclusion)
        _reorder_slides(prs, [0, 1, 2, 3, 4, 5, 6, 7, idx_s9_reg, 9, 8, idx_s12_inf, 10, idx_s14_sys, 11])
    elif len(prs.slides) != 15:
        raise ValueError(f"Expected 12 or 15 slides in template, found {len(prs.slides)}")

    # Double-check indices match expected roles cleanly
    assert _find_idx_by_title("lưới STING", 2) in (0, 2)

    # 1. Update page footers on template slides preserved structurally (1, 4, 6, 7, 13),
    #    credit VLDB 1997 cleanly on Slide 1 & Slide 7, and author upgraded Slides 3 & 5.
    for pos in (1, 4, 6, 7, 13):
        _set_page_footer(prs.slides[pos - 1], pos, 15)
    for sh in prs.slides[0].shapes:
        if sh.name == "goals" and sh.has_text_frame:
            paras = sh.text_frame.paragraphs
            goal_lines = [
                "Thuật toán gốc: Wei Wang, Jiong Yang & Richard R. Muntz (VLDB 1997) · https://www.vldb.org/conf/1997/P186.PDF",
                "Cải tiến số học STING · 8D Quantile/CLIQUE · Conformal 90% · Suy luận Bảng CR1/FDR",
            ]
            for idx, txt in enumerate(goal_lines):
                p = paras[idx] if idx < len(paras) else sh.text_frame.add_paragraph()
                r = p.runs[0] if p.runs else p.add_run()
                r.text = txt
                r.font.size = Pt(16)
    for pos, src_txt in (
        (4, "Nguồn: nhãn lưới cố định 2011–2023, n = 808 · STING (Wang et al., VLDB '97) · PAPI"),
        (6, "Nguồn: 63 tỉnh PAPI 2024; stakeholder_province_summary_2024.csv · STING (Wang et al., VLDB '97)"),
        (7, "Nguồn: 59 tỉnh đủ hai năm (Wang et al., VLDB '97; PAPI 2011–2024); bảng chuyển tiếp 2023→2024"),
        (13, "Nguồn: 63 tỉnh PAPI 2024 trên lưới STING 2011–2023 (Wang et al., VLDB '97; Mendeley 10.17632/wbk42j9wc8.1)"),
    ):
        for sh in prs.slides[pos - 1].shapes:
            if sh.name == "source" and sh.has_text_frame and sh.text_frame.paragraphs[0].runs:
                sh.text_frame.paragraphs[0].runs[0].text = src_txt

    # ------------------------------------------------------------------
    # SLIDE 03 / 15 (UPGRADED): STING Mechanism, 5 Core Formulas & Custom Fixes
    # ------------------------------------------------------------------
    s3 = prs.slides[2]
    _clear_slide_shapes(s3)
    _add_chrome(
        s3,
        "Cơ chế, công thức và cải tiến thuật toán STING",
        "Nguồn: Wei Wang, Jiong Yang & Richard R. Muntz (VLDB 1997) · https://www.vldb.org/conf/1997/P186.PDF · src/sting.py",
        3,
        15,
    )
    _add_text(s3, "steps-title", "Biến thể STING (Wang, Yang & Muntz, 1997)", 55, 130, 695, 32, size_px=22, color=COLORS["teal"], bold=True)
    _add_text(
        s3,
        "steps-body",
        "1. fit() dựng cây phân cấp L tầng trên lưới đều (lưu n, μ, s, min, max; lược bỏ dist).\n"
        "2. cluster() giữ ô dày n ≥ min_count và nối DFS kề 4 hướng (L∞ = 1, L₁ ≤ k).\n"
        "3. predict() lượng tử hóa điểm mới về ô lưới; ô thưa / ngoài miền nhận nhãn −1.",
        55,
        166,
        695,
        110,
        size_px=17.5,
    )
    _add_card_rect(s3, "math-box", 55, 276, 695, 174, COLORS["paleBlue"])
    _add_text(
        s3,
        "math-body",
        "Hệ thống công thức STING cốt lõi (VLDB '97 + cài đặt số học):\n"
        "• Chỉ số & gộp: cⱼ(x) = min(⌊(xⱼ − lⱼ)/Δⱼ⌋, R − 1);  n = Σnᵢ, μ = Σnᵢμᵢ/n, s = √(Σnᵢ(sᵢ²+μᵢ²)/n − μ²).\n"
        "• Truy vấn xác suất: P₁ = ∏ Pⱼ (CDF chuẩn, s=0 xét điểm);  p_any = −expm1(n·log1p(−P₁)) ≥ 1 − conf.\n"
        "• Liên thông d chiều: c ~ₖ c' ⇔ ‖c − c'‖∞ = 1 ∧ ‖c − c'‖₁ ≤ k   (|Nₖ| = Σ C(d,r)·2ʳ với 1 ≤ r ≤ k).",
        70,
        284,
        665,
        160,
        size_px=15.3,
        color=COLORS["ink"],
    )
    _add_card_rect(s3, "custom-box", 55, 462, 695, 144, COLORS["paleTeal"])
    _add_text(
        s3,
        "custom-body",
        "Điểm custom & cải tiến của Nhóm 15 (src/sting.py & src/high_dim.py):\n"
        "• Kẹp cứng cận biên trên bounds_max_ chống hụt ULP (_accumulate); dùng log-expm1 khử tràn p_any = 0.\n"
        "• Loại bùng nổ fᵈ & 3ᵈ qua child_map + combinations; tách fit/cluster/predict; tắt significance_z (None).\n"
        "• Mở rộng đa chiều QuantileWarper/QuantileSTING & SubspaceCLIQUE tránh rỗng hoàn toàn tại d = 4..8.",
        70,
        470,
        665,
        130,
        size_px=15.1,
        color=COLORS["navy"],
    )
    _add_text(s3, "toy-title", "Ví dụ lưới 3 × 3 (mc = 3, kề cạnh)", 775, 130, 445, 32, size_px=21.5, color=COLORS["teal"], bold=True)
    toy_tbl = _add_table(
        s3,
        "toy-grid",
        [["4", "3", "0"], ["1", "0", "4"], ["0", "0", "3"]],
        795,
        172,
        [115, 115, 115],
        [66, 66, 66],
        font_px=28,
    )
    for r_i in range(3):
        for c_i in range(3):
            cell = toy_tbl.table.cell(r_i, c_i)
            is_a = (r_i == 0 and c_i < 2)
            is_b = (c_i == 2 and r_i > 0)
            cell.fill.solid()
            cell.fill.fore_color.rgb = COLORS["paleTeal"] if is_a else (COLORS["paleBlue"] if is_b else COLORS["light"])
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            run = p.runs[0]
            run.font.bold = (is_a or is_b)
            run.font.size = _pt(28)
            run.font.color.rgb = COLORS["teal"] if is_a else (COLORS["blue"] if is_b else COLORS["gray"])
    _add_text(
        s3,
        "toy-result",
        "2 cụm × 7 điểm (A, B), 1 điểm nhãn −1\nKề góc chéo (0,1)−(1,2) không nối cụm",
        775,
        382,
        445,
        58,
        size_px=17.5,
    )
    _add_text(
        s3,
        "implementation",
        "PAPI 2D · Lưới 16 × 16 (L=3, f=4), min_count = 5.\n"
        "Ánh xạ từng trục xⱼ về [0, R−1], giữ bất biến\n"
        "z-score 869/869 ô và tắt mặc định significance_z.",
        775,
        456,
        445,
        142,
        size_px=17.5,
        color=COLORS["navy"],
        bold=True,
    )
    _add_text(
        s3,
        "synthetic",
        f"Giả lập 240 điểm: ARI = {_dec(evidence['synthetic_ari'])} · {evidence['synthetic_clusters']} cụm tách biệt · {evidence['synthetic_noise']}/240 điểm nhãn −1.",
        55,
        620,
        1165,
        36,
        size_px=19.5,
        color=COLORS["teal"],
        bold=True,
    )
    _set_notes(
        s3,
        "Slide 3 tóm tắt kiến trúc thuật toán STING của Wang, Yang & Muntz (VLDB 1997), hệ thống công thức (chỉ số lưới, tổng hợp đáy–lên n/μ/s/min/max, truy vấn CDF chuẩn / Uniform qua −expm1(n·log1p(−P1)), liên thông L∞/L1 d chiều) "
        "cùng các điểm custom của Nhóm 15: kẹp ULP cận trên bounds_max_, chống tràn dấu phẩy động p_any, thay duyệt f^d & 3^d bằng child_map & itertools.combinations, tách API fit/cluster/predict chống rò rỉ 2024 và mở rộng QuantileSTING/SubspaceCLIQUE (src/high_dim.py). "
        "Ví dụ 3×3 minh họa 2 cụm 7 điểm tách rời vì chỉ nối kề cạnh; giả lập 240 điểm đạt ARI = 0,950 với 6/240 điểm nhiễu.",
        ["src/sting.py", "src/high_dim.py", "scripts/common/midterm_clustering.py", "notebooks/Nhom15_STING_PAPI.ipynb"],
        ["https://www.vldb.org/conf/1997/P186.PDF", "https://doi.org/10.1145/276305.276314"],
    )

    # ------------------------------------------------------------------
    # SLIDE 05 / 15 (UPGRADED): 5-Algorithm Shared-Sample Comparison + Boot 200
    # ------------------------------------------------------------------
    with (ROOT / "results" / "rigor_unsupervised_baselines.csv").open(encoding="utf-8-sig", newline="") as _fh:
        _unsup_rows = list(csv.DictReader(_fh))
    _u631 = {
        r["method"]: r
        for r in _unsup_rows
        if r["section"] == "common_sample_silhouette" and r["dataset"] == "2011-2023 (n=808)"
    }
    _uboot = {r["method"]: r for r in _unsup_rows if r["section"] == "province_bootstrap_200"}
    _ugmm2 = next(r for r in _unsup_rows if r["section"] == "gmm_808" and r["method"] == "GMM full (k=2)")

    def _uf(val: str, d: int = 3) -> str:
        return _dec(float(val), d)

    s5 = prs.slides[4]
    _clear_slide_shapes(s5)
    _add_chrome(
        s5,
        "Đối chứng 5 thuật toán & Bootstrap 200",
        "Nguồn: metrics.csv; rigor_unsupervised_baselines.csv · Rousseeuw (1987); Hubert & Arabie (1985); Wang et al. (1997)",
        5,
        15,
    )
    _add_table(
        s5,
        "comparison",
        [
            ["Phương pháp (trên 808 điểm ≤ 2023)", "Cụm", "Nhiễu −1", "Silh. / 631", "DB / CH", "Boot 200 (Giữ / ARI)"],
            [
                "STING (3/4/5/2)",
                "3",
                _pct(float(_u631["STING (3/4/5/2)"]["noise_ratio"])),
                _uf(_u631["STING (3/4/5/2)"]["silhouette_common"]),
                f"{_uf(_u631['STING (3/4/5/2)']['davies_bouldin'])} / {_uf(_u631['STING (3/4/5/2)']['calinski_harabasz'], 1)}",
                f"{_uf(_uboot['STING (3/4/5/2)']['retention_mean'])} / {_uf(_uboot['STING (3/4/5/2)']['ari_full_vs_sting'])}",
            ],
            [
                "K-Means (k = 2)",
                "2",
                "0,0%",
                _uf(_u631["KMeans (k=2)"]["silhouette_common"]),
                f"{_uf(_u631['KMeans (k=2)']['davies_bouldin'])} / {_uf(_u631['KMeans (k=2)']['calinski_harabasz'], 1)}",
                f"{_uf(_uboot['KMeans (k=2)']['retention_mean'])} / {_uf(_uboot['KMeans (k=2)']['ari_full_vs_sting'])}",
            ],
            [
                "Agglomerative Ward (k = 3)",
                "3",
                "0,0%",
                _uf(_u631["Agglomerative Ward (k=3)"]["silhouette_common"]),
                f"{_uf(_u631['Agglomerative Ward (k=3)']['davies_bouldin'])} / {_uf(_u631['Agglomerative Ward (k=3)']['calinski_harabasz'], 1)}",
                f"{_uf(_uboot['Agglomerative Ward (k=3)']['retention_mean'])} / {_uf(_uboot['Agglomerative Ward (k=3)']['ari_full_vs_sting'])}",
            ],
            [
                "GMM full (k = 3)",
                "3",
                "0,0%",
                _uf(_u631["GMM full (k=3)"]["silhouette_common"]),
                f"{_uf(_u631['GMM full (k=3)']['davies_bouldin'])} / {_uf(_u631['GMM full (k=3)']['calinski_harabasz'], 1)}",
                f"BIC k=2: {float(_ugmm2['bic']):,.1f}".replace(",", "X").replace(".", ",").replace("X", "."),
            ],
            [
                "DBSCAN (ε = 0,2, MinPts = 5)",
                "5",
                _pct(float(_u631["DBSCAN (eps=0.2, min_samples=5)"]["noise_ratio"])),
                _uf(_u631["DBSCAN (eps=0.2, min_samples=5)"]["silhouette_common"]),
                f"{_uf(_u631['DBSCAN (eps=0.2, min_samples=5)']['davies_bouldin'])} / {_uf(_u631['DBSCAN (eps=0.2, min_samples=5)']['calinski_harabasz'], 1)}",
                f"{_uf(_uboot['DBSCAN (eps=0.2, min_samples=5)']['retention_mean'])} / {_uf(_uboot['DBSCAN (eps=0.2, min_samples=5)']['ari_full_vs_sting'])}",
            ],
        ],
        55,
        142,
        [335, 76, 130, 150, 195, 284],
        [54, 58, 58, 58, 58, 58],
        font_px=19,
    )
    _add_text(
        s5,
        "shared",
        f"Silhouette, DB và CH chỉ tính trên cùng tập giao {evidence['shared_n']} điểm được STING và DBSCAN đồng thời gán vào cụm.",
        55,
        504,
        1170,
        38,
        size_px=20.5,
        color=COLORS["navy"],
        bold=True,
    )
    _add_text(
        s5,
        "warning",
        f"K-Means đạt Silhouette cao nhất vì chia đôi hình cầu; ngược lại trên 200 lần bootstrap theo tỉnh, STING ổn định ({_uf(_uboot['STING (3/4/5/2)']['retention_mean'])}) vượt Ward ({_uf(_uboot['Agglomerative Ward (k=3)']['retention_mean'])}).",
        55,
        548,
        1170,
        52,
        size_px=19,
    )
    _add_text(
        s5,
        "affine",
        f"Thí nghiệm toàn kỳ: {evidence['same_cells']}/869 điểm giữ nguyên ô STING sau z-score · Truy vấn top-down cắt 79,6%–82,8% lá.",
        55,
        614,
        1170,
        36,
        size_px=20,
        color=COLORS["teal"],
        bold=True,
    )
    s2d = evidence.get("sting_2d_deep", {})
    if s2d:
        _set_notes(
            s5,
            f"Năm họ thuật toán fit cùng 808 quan sát chuẩn hóa. Mẫu giao 631 loại những điểm STING hoặc DBSCAN gán -1. "
            f"STING giữ 0,874 nhãn qua 200 vòng bootstrap tỉnh (ARI = 0,637), vượt Ward (0,707 / 0,475); GMM full k=2 đạt BIC thấp nhất (4.300,3). "
            f"Phân tích sâu 2D (sting_2d_deep_dive.py) xác nhận: dịch gốc lưới 15 pha giữ ARI TB = {_dec(s2d['gs_ari_mean'], 4)} "
            f"(đồng thuận nhị phân 2024 tối thiểu {_pct(s2d['gs_agree_min'])}); nới kề 4→8 hướng (mc=5) gộp k=3→1 (ARI={_dec(s2d['conn8_ari'], 4)}); "
            f"và Elip Mahalanobis 2D Conformal 90% phủ {_pct(s2d['mah_cov'])} (giảm {100 * (1 - s2d['mah_area_ratio']):.1f}% diện tích so với Bonferroni).",
            ["src/sting.py", "scripts/common/midterm_clustering.py", "scripts/analysis/sting_2d_deep_dive.py", "results/rigor_unsupervised_baselines.csv", "results/sting_2d_deep_dive.csv", "results/metrics.csv"],
            ["https://doi.org/10.1016/0377-0427(87)90125-7", "https://doi.org/10.1007/BF01908075"],
        )

    # ------------------------------------------------------------------
    # SLIDE 02 / 15: Data, 6-step Preprocessing Audit & Sensitivity
    # ------------------------------------------------------------------
    s2 = prs.slides[1]
    _clear_slide_shapes(s2)
    _add_chrome(
        s2,
        "Dữ liệu PAPI, tiền xử lý 6 bước & kiểm chứng độ nhạy",
        "Nguồn: CECODES–UNDP PAPI (882×41) · Mendeley DOI 10.17632/wbk42j9wc8.1 · preprocessing_{audit,sensitivity}.csv",
        2,
        15,
    )
    _add_text(
        s2,
        "sample",
        f"{evidence['panel_rows']} dòng × {evidence['panel_columns']} cột · 63 tỉnh × 14 năm. "
        f"Đủ hai chỉ tiêu: {evidence['all_complete_n']} dòng; thiếu: 13 dòng (22 ô).",
        60,
        138,
        1160,
        40,
        size_px=25,
        color=COLORS["teal"],
        bold=True,
    )
    _add_text(s2, "feature-heading", "Hai chỉ tiêu & Tiền xử lý Test → Decide", 60, 190, 545, 34, size_px=23, color=COLORS["teal"], bold=True)
    _add_table(
        s2,
        "features",
        [
            ["Mã", "Ý nghĩa chỉ tiêu (PAPI 2011–2024)"],
            ["4.2", "Kiểm soát tham nhũng trong cung ứng dịch vụ công"],
            ["6.1", "Y tế công lập"],
        ],
        60,
        240,
        [80, 460],
        [48, 76, 54],
        font_px=21,
    )
    pr = evidence["preprocessing"]
    missing_fmt = f"{pr['total_missing']:,}".replace(",", ".")
    _add_table(
        s2,
        "preproc-audit",
        [
            ["Bước kiểm định", "Quyết định bảo toàn dữ liệu"],
            ["Dedup & mã 0", f"0/882 trùng · {pr['zero_to_nan']} ô 0→NaN · Giữ {missing_fmt} ô thiếu"],
            ["Scale & |z|>3", f"{pr['scale_flagged']}/37 cờ nhảy · Giữ {pr['outliers_train2d']}/808 |z|>3 (xóa → nhiễu {pr['drop_outlier_noise']})"],
            ["Độ nhạy B/C vs A", f"|Δ CV| ≤ {pr['max_abs_delta']} < cv_std(A) (Ridge, LR, GNB)"],
        ],
        60,
        434,
        [168, 372],
        [46, 56, 58, 56],
        font_px=16.5,
    )
    _add_text(s2, "protocol-heading", "Phân tách chặt theo thời gian", 640, 190, 580, 34, size_px=23, color=COLORS["teal"], bold=True)
    _add_table(
        s2,
        "protocol",
        [
            ["Giai đoạn", "Vai trò trong pipeline"],
            ["Đến 2020", "Sàng lọc đặc trưng, fit cấu hình ứng viên"],
            ["2021–2022", "Chọn cấu hình STING & CV hồi quy/phân loại"],
            ["2011–2023", "Fit lại lưới 808 dòng (và nhánh 8D ≤ 2023)"],
            ["2024", "Giữ scaler & lưới; gán 61 dòng / đánh giá 59 tỉnh"],
        ],
        640,
        240,
        [172, 408],
        [54, 72, 68, 66, 76],
        font_px=22,
    )
    _add_text(
        s2,
        "train-only",
        "StandardScaler chỉ fit trên tập huấn luyện ở từng bước; hoàn toàn không nội suy ô thiếu.",
        640,
        594,
        580,
        62,
        size_px=21,
        color=COLORS["navy"],
        bold=True,
    )
    _set_notes(
        s2,
        "Slide 2 hợp nhất dữ liệu PAPI (882×41) với quy trình 6 bước PREPROCESSING_PIPELINE và bằng chứng kiểm định trong preprocessing_audit.csv & preprocessing_sensitivity.csv: "
        "0/882 dòng trùng khóa; 109 ô điểm 0 quy về NaN (giữ nguyên 4.649/32.634 ô thiếu); đối chiếu Mendeley 756 khóa / 5.118 giá trị có max |diff| = 0.0; "
        "xóa 7 điểm |z|>3 trên train 2011–2023 làm co biên min/max của lưới đều STING khiến tỷ lệ nhiễu vọt từ 19,6% lên 24,6%, nên quyết định giữ nguyên. "
        "Thử nghiệm thay dropna bằng SimpleImputer(median) (biến thể B) hay TrainFoldWinsorizer (C) chỉ tạo |Δ CV| ≤ 0,015 (< cv_std của A là 0,056–0,130).",
        [
            "data/processed/papi_panel_v1_LOCKED.csv",
            "reports/crosscheck_mendeley.md",
            "src/preprocessing.py",
            "results/preprocessing_audit.csv",
            "results/preprocessing_sensitivity.csv",
            "notebooks/Nhom15_TienXuLy_PAPI.ipynb",
        ],
        ["https://papi.org.vn/", "https://doi.org/10.17632/wbk42j9wc8.1"],
    )

    # ------------------------------------------------------------------
    # SLIDE 08 / 15: Forecast + Edge Misses + Balanced Classifiers
    # ------------------------------------------------------------------
    s8 = prs.slides[7]
    _clear_slide_shapes(s8)
    _add_chrome(
        s8,
        "Dự báo điểm cải thiện MAE nhưng bỏ sót vùng rìa",
        "Nguồn: papi_forecast_2024.json; supervised_metrics.csv · Hoerl & Kennard (1970); Breiman (2001); Platt (2000)",
        8,
        15,
    )
    f_scores = evidence["forecast"]["scores"]
    def _sc(tgt: str, mth: str):
        return next(r for r in f_scores if r["target"] == tgt and r["method"] == mth)
    _add_table(
        s8,
        "forecast-scores",
        [
            ["Chỉ tiêu", "MAE Ridge", "MAE giữ 2023", "RMSE Ridge", "RMSE giữ 2023"],
            ["4.2", _dec(_sc("sd_4_2", "forecast")["mae"], 4), _dec(_sc("sd_4_2", "carry")["mae"], 4), _dec(_sc("sd_4_2", "forecast")["rmse"], 4), _dec(_sc("sd_4_2", "carry")["rmse"], 4)],
            ["6.1", _dec(_sc("sd_6_1", "forecast")["mae"], 4), _dec(_sc("sd_6_1", "carry")["mae"], 4), _dec(_sc("sd_6_1", "forecast")["rmse"], 4), _dec(_sc("sd_6_1", "carry")["rmse"], 4)],
        ],
        60,
        148,
        [160, 250, 250, 250, 250],
        [56, 62, 62],
        font_px=24,
    )
    rg = evidence["rigor_summary"]
    cb = {r["model"]: r for r in evidence["course_baselines"]}
    nb = cb["gaussian naive bayes"]
    sup = evidence["supervised_summary"]
    forecast_grid = next(row for row in evidence["forecast"]["grid"] if row["method"] == "forecast")
    outside = evidence["forecast"]["actual_outside"]
    missed = forecast_grid["missed_out"]
    total = forecast_grid["n"]
    predicted_inside = total - forecast_grid["out_correct"] - forecast_grid["false_out"]
    _add_text(s8, "recall-value", f"{forecast_grid['out_correct']} / {outside}", 60, 326, 520, 58, size_px=50, color=COLORS["orange"], bold=True)
    _add_text(
        s8,
        "recall-label",
        "tỉnh ngoài vùng dày được nhận diện.\n"
        f"Bỏ sót {missed}/{outside} tỉnh. {predicted_inside}/{total} dự báo vào vùng dày.\n"
        f"Độ đúng cân bằng {_dec(forecast_grid['balanced_zone_accuracy'], 3)}.",
        60,
        388,
        560,
        102,
        size_px=19,
    )
    _add_text(s8, "auc-value", f"AUC {_dec(evidence['forecast']['scenario_auc'])}", 655, 326, 565, 58, size_px=50, color=COLORS["teal"], bold=True)
    _add_text(
        s8,
        "auc-label",
        f"Hồi cứu thăm dò từ {evidence['forecast']['scenario_count']} cặp phần dư Ridge.\n"
        f"Mô hình phân loại C3 (Platt) đạt ROC-AUC {_dec(rg['cal_rf_ho_auc'], 3)}.",
        655,
        388,
        565,
        102,
        size_px=19,
    )
    _add_card_rect(s8, "clf-panel", 55, 502, 1170, 156, COLORS["paleTeal"])
    _add_text(
        s8,
        "classification-scope",
        f"Phân loại vùng lưới STING (CV expanding 2017–2022; giữ holdout 2024 n=59 ngoài tuning):\n"
        f"• Baseline học phần (6 model): GaussianNB CV {_dec(nb['value_cv'])} (HO F1 {_dec(nb['holdout_macro_f1'])}); "
        f"KNN {_dec(cb['knn']['value_cv'])}; SVM-RBF {_dec(cb['svm (rbf)']['value_cv'])}; LR {_dec(cb['logistic regression']['value_cv'])}; "
        f"DT {_dec(cb['decision tree']['value_cv'])}; RF gốc {_dec(cb['random forest']['value_cv'])}.\n"
        f"• Cân bằng lớp: C3 RF (balanced) CV macro-F1 {_dec(sup['rf_bal_cv'])} (HO {_pct(sup['rf_bal_acc'])} / F1 {_dec(sup['rf_bal_f1'])}); "
        f"C1 LR (balanced) {_dec(sup['lr_bal_cv'])} (HO {_pct(sup['lr_bal_acc'])} / {_dec(sup['lr_bal_f1'])}).\n"
        f"• Nested CV 2018–2022 (Exp A): tinh chỉnh theo năm kéo RF cân bằng còn {_dec(rg['ncv_rf_f1'], 3)} (lạc quan +{_dec(rg['ncv_rf_opt'], 4)}), "
        f"thấp hơn GaussianNB cố định ({_dec(rg['ncv_nb_f1'], 3)}).",
        72,
        510,
        1136,
        144,
        size_px=18,
        color=COLORS["navy"],
        bold=False,
    )
    _set_notes(
        s8,
        f"Ridge dự báo hai chỉ tiêu cho {total} tỉnh có đủ dữ liệu đối chiếu. Khi đặt hai điểm dự báo lên lưới, mô hình nhận diện {forecast_grid['out_correct']}/{outside} tỉnh ngoài vùng dày và bỏ sót {missed}/{outside}. "
        "Ridge hai đích α=1,0 (n=738) cho MAE 6.1 là 0,0641. Slide 9 trình bày bài toán đơn đích 6.1 với Ridge α=0,1 (n=740, MAE 0,0640). "
        "AUC 0,816 thuộc phân tích kịch bản sai số của Ridge hai đích. ROC-AUC 0,705 thuộc mô hình phân loại C3 hiệu chỉnh Platt. C3/C1 đạt macro-F1 CV 0,524 / 0,486. Riêng Nested CV, RF cân bằng đạt 0,480 và GaussianNB đạt 0,556.",
        [
            "results/papi_forecast_2024.json",
            "results/supervised_metrics.csv",
            "results/course_supervised_baselines.csv",
            "results/rigor_nested_cv.csv",
            "results/rigor_classification_calibration.csv",
        ],
    )

    # ------------------------------------------------------------------
    # SLIDE 09 / 15 (NEW): Deep Regression (17 Configs), Conformal 90% & E3
    # ------------------------------------------------------------------
    s9 = prs.slides[8]
    _clear_slide_shapes(s9)
    _add_chrome(
        s9,
        "Hồi quy 17 cấu hình 6.1, Conformal 90% & Backtest E3",
        "Nguồn: regression_deep_analysis.{csv,md}; conformal_2024.csv · Hoerl & Kennard (1970); Zou & Hastie (2005); Vovk et al. (2005)",
        9,
        15,
    )
    reg = evidence["regression_deep"]
    _add_text(s9, "reg-head", "17 cấu hình, 740 cặp huấn luyện (Ridge 8 biến α=0,1)", 55, 136, 580, 32, size_px=21, color=COLORS["teal"], bold=True)
    _add_table(
        s9,
        "reg-table",
        [
            ["Cấu hình / Cơ chế", "CV R²", "Holdout MAE (R²)"],
            ["Giữ nguyên năm trước (baseline)", _dec(reg["carry_cv_r2"], 4), f"{_dec(reg['carry_ho_mae'], 4)} ({_dec(reg['carry_ho_r2'], 3)})"],
            ["AR(1) OLS (chỉ dùng 6.1 năm t)", _dec(reg["ar1_cv_r2"], 4), f"{_dec(reg['ar1_ho_mae'], 4)} ({_dec(reg['ar1_ho_r2'], 3)})"],
            ["Ridge 8 đặc trưng (chính thức)", _dec(reg["ridge_cv_r2"], 4), f"{_dec(reg['ridge_ho_mae'], 4)} ({_dec(reg['ridge_ho_r2'], 3)})"],
            ["Sai phân Δ6.1 = y(t+1)−y(t) Ridge", _dec(reg["delta_cv_r2"], 4), f"{_dec(reg['delta_ho_mae'], 4)} ({_dec(reg['delta_ho_r2'], 3)})"],
            ["Panel FE (63 tỉnh, Ridge + OH)", _dec(reg["panel_fe_cv_r2"], 4), f"{_dec(reg['panel_fe_ho_mae'], 4)} ({_dec(reg['panel_fe_ho_r2'], 3)})"],
            ["Ablation Ridge (7F, bỏ 6.1)", _dec(reg["ablation_cv_r2"], 4), f"{_dec(reg['ablation_ho_mae'], 4)} ({_dec(reg['ablation_ho_r2'], 3)})"],
        ],
        55,
        172,
        [295, 130, 155],
        [40, 39, 39, 39, 39, 39, 41],
        font_px=16.5,
    )
    _add_card_rect(s9, "reg-box", 55, 458, 580, 202, COLORS["paleTeal"])
    _add_text(
        s9,
        "reg-findings",
        f"Phát hiện cơ chế, suy luận cặp, Conformal & W7:\n"
        f"• VIF 4.1–4.3 = 3,76–5,00 (κ = 5,09); Ridge vượt carry trên OOF (n=366, Wilcoxon p = {_dec(reg['wilcoxon_oof_p'], 4)}, CR1 63 tỉnh p = {_dec(rg['cr1_rc_p'], 4)}, WCR = {_dec(rg['wcr_rc_p'], 4)}); lag-1 r₁ = {_dec(rg['lag1_r'], 3)} (p = {_dec(rg['lag1_p'], 4)}).\n"
        f"• Conformal 90% (±{_dec(reg['conf90_rad'], 4)}): phủ {_pct(reg['conf90_cov'])} trên 59 tỉnh. Cận dưới <1,7848: 4/28 tỉnh được báo thuộc nhóm 6.1 thấp ngoài vùng dày. W2 rộng {_dec(rg['rw2_w'], 4)} (phủ {_pct(rg['rw2_cov'])}).\n"
        f"• Cửa sổ W7 (Exp E): MAE Ridge {_dec(rg['w7_ridge_mae'], 4)} (R² {_dec(rg['w7_ridge_r2'], 3)}) / EN {_dec(rg['w7_en_mae'], 4)} ({_dec(rg['w7_en_r2'], 3)}); E3 thắng 4/6 năm; Moran's I = {_dec(evidence['spatial']['resid_i'], 4)} (p = {_dec(evidence['spatial']['resid_p'], 4)}).",
        70,
        465,
        552,
        190,
        size_px=14.8,
        color=COLORS["ink"],
    )
    _fit_picture(s9, ROOT / "results/figs/regression_diagnostics_deep.png", 648, 138, 578, 520)
    _set_notes(
        s9,
        "Slide 9 trình bày kết quả đối chiếu 17 mô hình hồi quy đơn chỉ tiêu 6.1: tín hiệu dự báo cốt lõi đến từ quán tính AR(1) (bỏ 6.1 R² sụp về −0,2637, holdout 0,0658 / R² 0,289), mô hình sai phân Δ6.1 Ridge α=50 đạt CV R² cao nhất 0,2732 (phi tuyến RF/KNN/HistGB chỉ đạt 0,168–0,197), Ridge vượt carry-forward có ý nghĩa cả theo Wilcoxon OOF (p=0,01939) lẫn cluster-robust CR1 63 tỉnh (p=0,00191; WCR=0,0040), dù phần dư OOF vẫn còn tự tương quan âm nhẹ lag-1 (r₁=−0,153, p=0,0108). Khoảng Conformal 90% dùng phần dư ngoài fold năm đích 2018–2023, bán kính ±0,1403 và độ phủ thực nghiệm 56/59 (94,9%) năm 2024. Cận dưới <1,7848 đánh dấu 28 tỉnh, gặp 4/4 tỉnh ngoài vùng dày có 6.1 thấp theo mốc nội bộ 2024 là 1,8791. Khi so điểm quan sát với mốc lịch sử 1,7848, danh sách bốn tỉnh thay đổi và precision vẫn là 4/28. W2 có bề rộng 0,2437, phủ 93,2%. Ở cửa sổ trượt 7 năm (Exp E), ElasticNet W7 đạt MAE 0,0589 (R² 0,438) và Backtest E3 Ridge thắng MAE 4/6 năm; Moran's I phần dư 2024 chưa phát hiện tự tương quan 5% (I = −0,0431, p = 0,7930).",
        [
            "scripts/supervised/regression_deep_analysis.py",
            "results/regression_deep_analysis.csv",
            "results/regression_conformal_2024.csv",
            "results/figs/regression_diagnostics_deep.png",
            "results/future_work_backtest.csv",
            "results/rigor_regression_inference_conformal.csv",
            "results/rigor_regime_and_sting_bench.csv",
        ],
    )

    # ------------------------------------------------------------------
    # SLIDE 10 / 15 (UPGRADED): High-Dim Robustness -> QuantileSTING & CLIQUE
    # ------------------------------------------------------------------
    s10 = prs.slides[9]
    _clear_slide_shapes(s10)
    _add_chrome(
        s10,
        "Độ bền số chiều: Từ loãng lưới đến STING đa chiều",
        "Nguồn: robustness.csv; src/high_dim.py; high_dim_sting.csv · Agrawal et al. (SIGMOD '98 · doi:10.1145/276305.276314)",
        10,
        15,
    )
    hd = evidence["high_dim"]
    _add_text(s10, "hd-head", "Điểm nghẽn lưới đều & Giải pháp Quantile / CLIQUE", 55, 136, 575, 32, size_px=21.5, color=COLORS["teal"], bold=True)
    _add_table(
        s10,
        "robustness",
        [
            ["Cấu hình đối chiếu", "k", "Nhiễu", "Silh.", "Phủ 2024"],
            ["PCA(2) d1–d6 / 8D đều (gốc)", "1 / 3", "6,2 / 60,5%", "— / 0,297", "toàn kỳ"],
            ["8D d1–d8 đều mc=2 (OFAT)", "2", "10,9%", "−0,089", "toàn kỳ"],
            ["8D Quant. mc=4 (toàn kỳ)", str(hd["d8q4_k"]), _pct(hd["d8q4_noise"]), f"+{_dec(hd['d8q4_sil'], 3)}", "toàn kỳ"],
            ["8D Quant. mc=5 (≤23→24)", str(hd["d8q5_k"]), _pct(hd["d8q5_noise"]), f"+{_dec(hd['d8q5_sil'], 3)}", _pct(hd["d8q5_ho"])],
            ["8D sàng Quant. mc=7 (≤23→24)", str(hd["q7_k"]), _pct(hd["q7_noise"]), f"+{_dec(hd['q7_sil'], 3)}", _pct(hd["q7_ho"])],
            ["CLIQUE 5D đều / 4D Quantile", f"{hd['cu5_k']} / {hd['cq4_k']}", f"{_pct(hd['cu5_noise'], 0)} / {_pct(hd['cq4_noise'])}", f"{_dec(hd['cu5_sil'], 3)} / {_dec(hd['cq4_sil'], 3)}", f"{_pct(hd['cu5_ho'], 0)} / {_pct(hd['cq4_ho'], 0)}"],
        ],
        55,
        172,
        [226, 48, 114, 102, 90],
        [38, 40, 40, 40, 40, 40, 44],
        font_px=15,
    )
    _add_card_rect(s10, "hd-box", 55, 474, 580, 186, COLORS["paleBlue"])
    _add_text(
        s10,
        "hd-takeaway",
        f"Vì sao lưới đều 8D thất bại, hiệu năng Top-Down & giữ chuẩn 2D:\n"
        f"• Thang thưa 16ᵈ (f=4 lv=2 mc=5): nhiễu nhảy {_pct(hd['d2_f4_noise'])} (d=2) → {_pct(hd['d3_f4_noise'])} (d=3) → 100% (d=4, 65.536 ô); 0/28 cặp ≤ 90%.\n"
        f"• Truy vấn top-down (Exp E): cắt {_pct(rg['td_prune_lo'])}–{_pct(rg['td_prune_hi'])} lá (nhanh {_dec(rg['td_spd_lo'], 2)}–{_dec(rg['td_spd_hi'], 2)}×, lưới 16²–64²); significance_z tắt mặc định.\n"
        f"• Giữ bản chính 2D (3/4/5/2): Quantile trên 2D 16×16 cắt nát vùng lõi lên {_pct(hd['q2d_noise'])} nhiễu (Silh. {_dec(hd['q2d_sil'], 3)}).",
        70,
        480,
        552,
        174,
        size_px=16.5,
        color=COLORS["navy"],
        bold=False,
    )
    _fit_picture(s10, ROOT / "results/figs/high_dim_sting_analysis.png", 648, 138, 578, 520)
    _set_notes(
        s10,
        "Slide 10 đặt cạnh nhau bảng robustness gốc (PCA k=1, 8D 60,5% nhiễu, mc=2 sil −0,089) với toàn bộ nghiên cứu STING đa chiều không rò rỉ 2024 (src/high_dim.py): "
        "(1) Thang thưa 16^d lý giải curse of dimensionality; (2) Rà vét cạn 28 cặp/56 bộ ba khẳng định PAPI mang 1 lõi chi phối; (3) Subspace CLIQUE Apriori khai phá đến 5D đều (59% nhiễu, phủ 34%) / 4D Quantile (87,4% nhiễu, phủ 21%); (4) QuantileSTING hiệu chuẩn n/res^d hạ nhiễu d1–d8 xuống 44,7% (Silh +0,161) ở mc=4 toàn kỳ, mc=5 time-split phủ 42,6%, và tách 8D sàng lọc mc=7 thành k=4 phủ 60,7% năm 2024; (5) Exp E kiểm chứng query_top_down (cắt nhánh theo confidence Gaussian CDF) cắt 79,6–82,8% ô lá và tăng tốc 1,50–1,92×, đồng thời xác nhận bật significance_z chỉ làm tăng nhiễu nên giữ tắt mặc định (None). Nhưng trên 2D 16×16 thì Quantile phá vỡ lõi (49,0% nhiễu), khẳng định giữ STING 2D lưới đều 3/4/5/2 làm chuẩn.",
        ["results/robustness.csv", "src/high_dim.py", "scripts/analysis/high_dim_sting.py", "results/high_dim_sting.csv", "results/rigor_regime_and_sting_bench.csv"],
    )

    # ------------------------------------------------------------------
    # SLIDE 11 / 15 (UPGRADED SLIDE 9): External Validation + Naive vs CR1 Flag
    # ------------------------------------------------------------------
    s11 = prs.slides[10]
    _clear_slide_shapes(s11)
    _add_chrome(
        s11,
        "Đối chiếu nguồn ngoài PAPI & Giới hạn gộp",
        "Nguồn: external_validation.csv; panel_inference.csv · Kruskal & Wallis (1952); Liang & Zeger (1986)",
        11,
        15,
    )
    ext = evidence["external_checks"]
    pi = evidence["panel_inf"]
    _add_table(
        s11,
        "external",
        [
            ["Nguồn / giai đoạn", "n (KW / CR1)", "p gộp (Kruskal)", "p Year-FE CR1\n(Cụm 2 so với −1)", "Diễn giải mô tả"],
            ["PCI 2011–2022", f"{ext['pci_n']} / {pi['2d_pci_n_cr1']}", _p_str(ext["pci_p"]), _p_str(pi["2d_pci_cr1"]), "Trung vị Cụm 2 / −1 là 62,16 / 59,16.\nChưa đủ bằng chứng sau hiệu chỉnh."],
            ["GRDP/người 2018–2024", f"{ext['grdp_n']} / {pi['2d_grdp_n_cr1']}", _p_str(ext["grdp_p"]), _p_str(pi["2d_grdp_cr1"]), "Khác biệt mô tả giữa nhóm,\nchưa đạt ngưỡng 5% dưới CR1"],
            ["Điểm y tế ODM 2020", f"{ext['odm_n']} / —", _p_str(ext["odm_p"]), "—", f"Chưa có bằng chứng khác biệt.\n{ext['odm_zero_count']} tỉnh không có điểm ODM ghi nhận."],
            ["Nghèo GSO 2012–2024", f"{ext['poverty_n']} / {pi['2d_pov_n_cr1']}", f"{_dec(ext['poverty_raw_p'], 3)} (thô)", _p_str(pi["2d_pov_cr1"]), f"Trừ median năm KW p={_dec(ext['poverty_demeaned_p'], 6)}\nHiệu ứng ANOVA {ext['poverty_eta_note'].split(' (')[0].replace('.', ',').replace('eta²', 'η²')}"],
        ],
        55,
        148,
        [252, 118, 168, 224, 408],
        [62, 86, 86, 88, 90],
        font_px=20,
    )
    _add_text(
        s11,
        "external-limit",
        f"PCI · Wald bốn nhóm sau hiệu chỉnh năm có F = {_dec(pi['2d_pci_waldf'], 4)}, p = {_p_str(pi['2d_pci_waldp'])}.\n"
        "Kiểm định gộp xem các dòng tỉnh–năm như độc lập. CR1 tính đến các quan sát lặp theo tỉnh.",
        55,
        584,
        1170,
        74,
        size_px=22,
        color=COLORS["navy"],
        bold=True,
    )
    _set_notes(
        s11,
        f"PCI có {ext['pci_n']} dòng trong Kruskal–Wallis bốn nhóm. Year-FE CR1 so sánh Cụm 2 với nhãn −1 trên {pi['2d_pci_n_cr1']} dòng và cho β = {_dec(pi['2d_pci_b'], 3)}, p = {_p_str(pi['2d_pci_cr1'])}. "
        f"Kiểm định Wald đồng thời bốn nhóm sau hiệu chỉnh năm cho F = {_dec(pi['2d_pci_waldf'], 4)}, p = {_p_str(pi['2d_pci_waldp'])}. Cả hai phép kiểm định đã hiệu chỉnh đều chưa đủ bằng chứng về khác biệt PCI ở mức 5%. "
        f"GRDP có p CR1 = {_p_str(pi['2d_grdp_cr1'])} và p TWFE = {_p_str(pi['2d_grdp_tw'])}. Nghèo có p CR1 = {_p_str(pi['2d_pov_cr1'])}.",
        ["results/external_validation.csv", "results/poverty_validation.csv", "results/panel_inference.csv", "results/panel_inference.md"],
    )

    # ------------------------------------------------------------------
    # SLIDE 12 / 15 (NEW): Panel Inference (CR1/TWFE), Holm/BH/BY FDR & Spatial Moran's I
    # ------------------------------------------------------------------
    s12 = prs.slides[11]
    _clear_slide_shapes(s12)
    _add_chrome(
        s12,
        "Suy luận bảng CR1 / TWFE, FDR & Moran's I",
        "Nguồn: panel_inference.{csv,md} · FWL (1933); Liang & Zeger CR1 (1986); Holm (1979); Moran (1950)",
        12,
        15,
    )
    _add_text(s12, "inf-head", "Year-FE CR1 vs Two-Way FE & Kiểm soát đa kiểm định", 55, 136, 575, 32, size_px=21, color=COLORS["teal"], bold=True)
    _add_table(
        s12,
        "panel-inf-table",
        [
            ["Nhánh · Biến ngoài", "Naive thô", "Year-FE CR1 (β, p)", "TWFE · Holm (3 / 6)"],
            ["STING 2D · PCI (n=726)", _p_str(pi["2d_pci_raw"]), f"{_dec(pi['2d_pci_b'], 3)} ({_p_str(pi['2d_pci_cr1'])})", f"TW {_p_str(pi['2d_pci_tw'])}"],
            ["8D Quant. mc=7 · PCI (411)", _p_str(pi["hd_pci_raw"]), f"{_dec(pi['hd_pci_b'], 3)} ({_p_str(pi['hd_pci_cr1'])})", f"{_dec(pi['hd_pci_tw'], 3)} · {_dec(pi['hd_pci_holm'], 3)} / {_dec(pi['hd_pci_holm_g'], 3)}"],
            ["8D wy-z mc=7 · PCI (415)", _p_str(pi["wy_pci_raw"]), f"{_dec(pi['wy_pci_b'], 3)} ({_p_str(pi['wy_pci_cr1'])})", f"TW {_dec(pi['wy_pci_tw'], 4)}"],
            [
                "8D Quant. · GRDP (201) / Nghèo (393)",
                f"{_dec(pi['hd_grdp_raw'], 3)} / {_p_str(pi['hd_pov_raw'])}",
                f"{_dec(pi['hd_grdp_b'], 2)} ({_dec(pi['hd_grdp_cr1'], 3)})\n{_dec(pi['hd_pov_b'], 2)} ({_dec(pi['hd_pov_cr1'], 3)})",
                f"TW {_dec(pi['hd_grdp_tw'], 3)} / {_dec(pi['hd_pov_tw'], 3)}\nHolm 6: {_dec(pi['hd_grdp_holm_g'], 3)}",
            ],
        ],
        55,
        174,
        [212, 106, 134, 128],
        [44, 52, 52, 52, 62],
        font_px=15.5,
    )
    sp = evidence["spatial"]
    _add_card_rect(s12, "inf-box", 55, 450, 580, 210, COLORS["paleTeal"])
    _add_text(
        s12,
        "inf-notes",
        f"Đối chiếu PCI và chẩn đoán không gian 2024\n"
        f"• 383 phép Kruskal–Wallis trên 223 bộ đặc trưng PCI: {pi['sub_naive']} p thô <0,05 · {pi['sub_bh']} BH-FDR 5% · {pi['sub_by']} BY · {pi['sub_holm']} Holm.\n"
        f"• PCI 8D mc=7 là đối chiếu thăm dò. p CR1 = {_p_str(pi['hd_pci_cr1'])}, WCR = {_dec(pi['hd_pci_wcr'], 4)}, Holm nhánh 8D = {_dec(pi['hd_pci_holm'], 4)}, Holm 6 phép = {_dec(pi['hd_pci_holm_g'], 4)} và p TWFE = {_dec(pi['hd_pci_tw'], 4)}.\n"
        f"• Không gian (Queen 63 tỉnh): điểm 6.1 I = +{_dec(sp['obs61_i'], 4)} (p={_p_str(sp['obs61_p'])}); dự báo Ridge I = +{_dec(sp['pred_i'], 4)} (p={_p_str(sp['pred_p'])}); phần dư Ridge chưa có tự tương quan 5% (I = {_dec(sp['resid_i'], 4)}, p = {_p_str(sp['resid_p'])}).",
        70,
        456,
        552,
        198,
        size_px=14.8,
        color=COLORS["ink"],
    )
    _fit_picture(s12, ROOT / "results/figs/panel_inference_diagnostics.png", 648, 138, 578, 520)
    _set_notes(
        s12,
        "Sau khi kiểm soát năm và tính sai số gộp theo tỉnh, so sánh PCI giữa Cụm 2 và nhãn −1 có p CR1 = 0,7007. Với nhánh 8D Quantile mc=7, GRDP và nghèo cũng chưa có bằng chứng ở mức 5% theo CR1. "
        "Nhánh 8D xét hai cụm qua ngưỡng tối thiểu 50 điểm và đặt thứ tự cao–thấp theo trung vị cụm của PCI sau khi trừ trung vị năm. Đây là đối chiếu thăm dò. Holm họ 8D là 0,0468, Holm trên 6 phép là 0,0937 và p TWFE là 0,3420. "
        "Trong 383 phép Kruskal–Wallis dùng các dòng lặp theo tỉnh, có 117 p hiệu chỉnh dưới 0,05 theo BH, 68 theo BY và 34 theo Holm. Kiểm định Moran trên phần dư Ridge năm 2024 cho I = −0,0431 và p = 0,7930, chưa phát hiện tự tương quan không gian ở mức 5%.",
        ["scripts/analysis/panel_inference.py", "results/panel_inference.csv", "results/panel_inference.md", "results/figs/panel_inference_diagnostics.png", "tests/test_panel_inference.py"],
    )

    # ------------------------------------------------------------------
    # SLIDE 14 / 15 — Điểm y tế công lập theo nhóm tỉnh
    # ------------------------------------------------------------------
    s14 = prs.slides[13]
    _clear_slide_shapes(s14)
    _add_chrome(
        s14,
        "Điểm y tế công lập theo nhóm tỉnh",
        "Nguồn: Bảng 7 của báo cáo và stakeholder_province_summary_2024.csv",
        14,
        15,
    )
    zones = evidence["health_by_zone"]
    eligible = sum(group["n"] for group in zones)
    below = sum(group["below"] for group in zones)
    core_below = zones[0]["below"]
    threshold = _dec(evidence["threshold_61"], 4)
    _add_text(
        s14, "Subtitle", f"PAPI 2024 trên {eligible}/{len(evidence['observed'])} tỉnh đủ điểm 4.2 và 6.1",
        60, 117, 1160, 34, size_px=24, color=COLORS["gray"],
    )
    _add_table(
        s14, "health-score-summary",
        [["Nhóm tỉnh", "Số tỉnh", "Phân vị 25%", "Trung vị 6.1", "Phân vị 75%"]]
        + [[g["label"], str(g["n"]), _dec(g["q25"]), _dec(g["median"]), _dec(g["q75"])] for g in zones],
        60, 175, [355, 145, 220, 220, 220], [55, 62, 62], font_px=24,
    )
    _add_text(
        s14, "health-below-title", f"Tỉ lệ tỉnh có điểm 6.1 dưới mốc nội bộ {threshold}",
        60, 393, 1160, 34, size_px=28, color=COLORS["navy"], bold=True,
    )
    for index, group in enumerate(zones):
        y = 447 + index * 61
        share = group["below"] / group["n"]
        _add_text(s14, f"health-group-{index}", group["label"], 60, y, 263, 34, size_px=24, bold=True)
        _add_card_rect(s14, f"health-total-{index}", 334, y + 4, 596, 24, COLORS["light"])
        color = COLORS["teal"] if index == 0 else COLORS["blue"]
        _add_card_rect(s14, f"health-below-{index}", 334, y + 4, 596 * share, 24, color)
        _add_text(
            s14, f"health-share-{index}", f"{group['below']}/{group['n']} tỉnh ({_pct(share)})",
            957, y, 263, 34, size_px=24, bold=True,
        )
    _add_text(
        s14, "health-takeaway", f"Trong {below} tỉnh dưới mốc, {core_below} tỉnh thuộc Cụm 2.",
        60, 601, 1160, 36, size_px=28, color=COLORS["teal"], bold=True,
    )
    _set_notes(
        s14,
        f"Năm 2024 có {eligible} tỉnh đủ hai điểm. Sau khi phân nhóm, nhóm em báo cáo trung vị và khoảng giữa hai phân vị 25% và 75% của điểm y tế công lập. "
        f"Mốc nội bộ {threshold} lấy theo phân vị 25% trừ nửa khoảng tứ phân vị của Cụm 2. "
        f"Trong {below} tỉnh có 6.1 dưới mốc, {core_below} tỉnh thuộc Cụm 2, nên cần đối chiếu hồ sơ y tế ở cả hai nhóm. Đây là thống kê mô tả trên điểm PAPI năm 2024.",
        ["results/stakeholder_province_summary_2024.csv", "reports/Nhom15_BaoCao_STING_PAPI.docx"],
    )

    # ------------------------------------------------------------------
    # SLIDE 15 / 15 (UPGRADED CONCLUSION): Complete 15-slide Synthesis
    # ------------------------------------------------------------------
    s15 = prs.slides[14]
    _clear_slide_shapes(s15)
    _add_chrome(
        s15,
        "Kết luận, giới hạn và hướng phát triển",
        "Tài liệu: Wang et al. (VLDB '97); Agrawal et al. (SIGMOD '98); PAPI; Mendeley · github.com/JasonTM17/Grid_Based_Sociology",
        15,
        15,
    )
    _add_text(s15, "contribution-title", "1. Kết luận cốt lõi từ toàn bộ nghiên cứu", 60, 136, 1160, 34, size_px=24, color=COLORS["teal"], bold=True)
    _add_text(
        s15,
        "contribution-body",
        "• STING 2D (3/4/5/2) minh bạch, truy vết từng ô (ARI = 0,950 giả lập; bất biến 869/869 z-score; 48 Cụm 2 / 13 ô thưa / 2 thiếu 2024; Exp E cắt 79,6–82,8% lá).\n"
        "• Hồi quy 17 cấu hình làm rõ động lực AR(1)/Δ6.1 (CV R² 0,2732; W7 EN 0,0589), Conformal 90% phủ 94,9% (4/28 đúng nhóm 6.1 thấp ngoài vùng dày), C3 nâng F1 CV 0,524 (Nested CV 0,480) và phần dư Ridge chưa phát hiện tự tương quan 5% (p = 0,7930).\n"
        "• QuantileSTING 8D với ngưỡng 10 cho 4 cụm và phủ 33/61 tỉnh. Lưới đều cùng ngưỡng cho 1 cụm và phủ 47/61. Đối chiếu PCI ở ngưỡng 7 mang tính thăm dò (Holm 6 phép = 0,0937).",
        60,
        174,
        1160,
        152,
        size_px=18.5,
    )
    _add_text(s15, "limits-title", "2. Giới hạn phương pháp luận", 60, 338, 1160, 34, size_px=24, color=COLORS["teal"], bold=True)
    _add_text(
        s15,
        "limits-body",
        "• Cụm 2 chiếm 96,8% điểm đã vào cụm STING. Với lưới 2D 16×16 và ngưỡng 5, tỷ lệ ngoài vùng dày là 49,0% khi chia phân vị và 19,6% khi chia đều.\n"
        "• Nhãn phân loại là pseudo-label; chưa bác bỏ TWFE (p = 0,342) hay đạt Holm 6 phép chính (0,0937) và mới hồi kiểm trên một mốc holdout 2024.",
        60,
        376,
        1160,
        96,
        size_px=19,
    )
    _add_text(s15, "future-title", "3. Bước tiếp theo", 60, 484, 1160, 34, size_px=24, color=COLORS["teal"], bold=True)
    _add_text(
        s15,
        "future-body",
        "• Tổ chức 2 chuyên viên chấm mù đôi độc lập 16 phiếu địa phương (cases.csv + external_dossier.csv) trước khi dùng nhãn tham chiếu.\n"
        "• Kiểm định tiền cứu ngoài mẫu trên dữ liệu PAPI 2025 khi được công bố và hiệu chỉnh xác suất cảnh báo vận hành.",
        60,
        522,
        1160,
        82,
        size_px=19,
    )
    _add_text(
        s15,
        "thanks",
        "Cảm ơn thầy và các bạn. Nhóm xin nhận câu hỏi.",
        60,
        622,
        1160,
        36,
        size_px=25,
        color=COLORS["teal"],
        bold=True,
    )
    _set_notes(
        s15,
        "Slide 15 kết luận cô đọng toàn bộ 4 trụ cột của đồ án: (1) STING 2D truy vết chuẩn hóa & bàn giao 63 tỉnh + benchmark top-down Exp E; (2) Phân tích hồi quy 17 cấu hình + Conformal 90% + W7 Exp C + cân bằng lớp C3/C1 kèm kiểm toán Nested CV / Platt Exp A–B; (3) Mở rộng STING đa chiều QuantileSTING & Subspace CLIQUE kèm bằng chứng giữ chuẩn 2D lưới đều; (4) Lớp suy luận bảng FWL Year-FE CR1 / TWFE, Holm-BH-BY FDR trên 383 không gian con và Moran's I phần dư. Mọi mở rộng đóng vai trò thăm dò học thuật bổ trợ, không tự ý thay cấu hình chốt trước khi có kiểm chứng tiền cứu PAPI 2025.",
        [
            "results/future_work.md",
            "results/high_dim_sting.md",
            "results/panel_inference.md",
            "results/regression_deep_analysis.md",
            "results/academic_rigor_summary.md",
            "reports/Nhom15_BaoCao_STING_PAPI.docx",
        ],
        [
            "https://www.vldb.org/conf/1997/P186.PDF",
            "https://papi.org.vn/",
            "https://doi.org/10.17632/wbk42j9wc8.1",
            "https://otexts.com/fpp3/",
        ],
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    _strip_unreferenced_media(out_path)
    return out_path


def main() -> None:
    import argparse
    from scripts.deliverables.build_slides import build_evidence

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT, help="Destination PPTX path")
    args = parser.parse_args()
    ev = build_evidence()
    out = build_detailed_deck(ev, args.output, TEMPLATE)
    print(f"Authored 15 detailed slides to {out}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
