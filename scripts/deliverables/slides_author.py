"""Author the upgraded 12-slide editable STING–PAPI defense deck (`slides/Nhom15_STING_PAPI.pptx`).

Keep the two Excel-backed charts. Use the same provincial evidence as the Word
report for cluster profiles, transitions, grid shifts and historical exclusions.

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

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.deliverables.academic_references import REFERENCES  # noqa: E402
from scripts.deliverables.slides_portable import TEMPLATE  # noqa: E402

OUT = ROOT / "slides" / "Nhom15_STING_PAPI.pptx"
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


def _set_notes(slide, prose: str, files: list[str] | None = None, links: list[str] | None = None) -> None:
    refs = (files or []) + (links or [])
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


def _add_chrome(slide, title_txt: str) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = COLORS["white"]
    _add_text(slide, "title", title_txt, 60, 44, 1160, 90, size_px=44, color=COLORS["navy"], bold=True)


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


def build_detailed_deck(
    evidence: dict,
    out_path: Path = OUT,
    template_path: Path = TEMPLATE,
) -> Path:
    """Author the 12-slide deck from `template_path` + `evidence`."""
    prs = Presentation(str(template_path))
    if len(prs.slides) == 15:
        # Migrate the previous reviewed deck once, removing slide relationships too.
        for idx in (12, 10, 7):
            entry = prs.slides._sldIdLst[idx]
            prs.part.drop_rel(entry.rId)
            prs.slides._sldIdLst.remove(entry)
    if len(prs.slides) != 12:
        raise ValueError(f"Expected 12 slides in template, found {len(prs.slides)}")

    for slide in prs.slides:
        for shape in tuple(slide.shapes):
            if shape.has_text_frame and shape.name in {"page", "source"}:
                shape.element.getparent().remove(shape.element)
    for sh in prs.slides[0].shapes:
        if sh.name == "goals" and sh.has_text_frame:
            paras = sh.text_frame.paragraphs
            goal_lines = [
                "Wei Wang, Jiong Yang & Richard R. Muntz (VLDB 1997) [1]",
                "63 tỉnh, thành phố   ·   Dịch chuyển giữa các cụm   ·   Độ nhạy của lưới STING",
            ]
            for idx, txt in enumerate(goal_lines):
                p = paras[idx] if idx < len(paras) else sh.text_frame.add_paragraph()
                r = p.runs[0] if p.runs else p.add_run()
                r.text = txt
                r.font.size = Pt(16)
    # ------------------------------------------------------------------
    # SLIDE 03 / 15 (UPGRADED): STING Mechanism, 5 Core Formulas & Custom Fixes
    # ------------------------------------------------------------------
    s3 = prs.slides[2]
    _clear_slide_shapes(s3)
    _add_chrome(s3, "STING tạo cụm từ những ô nào?")
    _add_text(s3, "steps-title", "Từ STING của Wang, Yang & Muntz [1] đến PAPI",
              55, 133, 690, 45, 26, COLORS["teal"], True)
    for i, (title, line) in enumerate([
        ("Bài gốc [1]  ·  Tìm vùng theo truy vấn", "Dùng khoảng tin cậy để chọn ô liên quan. BFS mở rộng vùng theo mật độ trung bình của lân cận."),
        ("Nhóm 15  ·  Nối ô trên hai trục PAPI", "Trên lưới 16 × 16, nhóm giữ ô có ít nhất 5 điểm lịch sử. DFS nối các ô dày chung cạnh."),
        ("Nhóm 15  ·  Gán nhãn năm 2024", "Tra ô trên lưới 2011–2023. Điểm ở ô thưa, ô rỗng hoặc ngoài miền nhận nhãn −1."),
    ]):
        y = 204 + 126*i
        _add_text(s3, f"step-{i}", title, 55, y, 670, 38, 26, COLORS["navy"], True)
        _add_text(s3, f"details-{i}", line, 55, y+39, 655, 85, 23)
    _add_text(s3, "toy-title", "Ví dụ 3 × 3 với ngưỡng 3 điểm", 765, 133, 465, 38, 24, COLORS["teal"], True)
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
    _add_text(s3, "dfs-order", "Thứ tự DFS khi chỉ nối cạnh", 765, 390, 460, 39, 24, COLORS["navy"], True)
    for j, path in enumerate(["Cụm 0     (0, 2) → (1, 2)     7 điểm", "Cụm 1     (2, 0) → (2, 1)     7 điểm"]):
        _add_text(s3, f"dfs-{j}", path, 765, 435+j*39, 470, 38, 23, COLORS[("teal", "blue")[j]], True)
    _add_text(s3, "toy-result", "Gốc ở trái dưới. Điểm lẻ nhận nhãn −1.",
              765, 521, 480, 62, 21)
    _add_text(s3, "synthetic",
              f"Kiểm chứng trên 240 điểm giả lập   ·   ARI = {_dec(evidence['synthetic_ari'])}   ·   {evidence['synthetic_noise']} điểm ngoài vùng dày",
              55, 594, 1165, 43, 25, COLORS["teal"], True)
    _add_text(s3, "implementation",
              "Cài đặt giữ điểm ở cận trên bounds_max_, dùng expm1 khi truy vấn và thử lưới phân vị QuantileSTING.",
              55, 650, 1170, 48, 20, COLORS["gray"])
    selection = evidence["min_count_comparison"]
    three, five, eight = selection["rows"]
    validation_n = selection["validation_n"]
    _set_notes(
        s3,
        "Bài gốc [1, pp. 190–191] lọc ô từ trên xuống theo điều kiện truy vấn. Nhóm giữ lưới phân cấp 1 × 1, 4 × 4, 16 × 16 và gộp thống kê từ ô con lên ô cha. fit() dựng lưới, cluster() tìm thành phần liên thông, predict() tra nhãn. BFS và DFS tìm cùng thành phần trên cùng đồ thị. Kết quả đổi khi chọn ô hoặc đổi quan hệ kề. Ngưỡng 5 do nhóm chọn. query_top_down() là phép thử riêng, không tạo nhãn PAPI. "
        "Với P₁ = 10⁻¹⁸ và n = 10¹⁸, phép tính trực tiếp float64 cho 0. Dùng log1p và expm1 cho 0,6321205588285577. "
        "Xét ô (0, 2), đưa (1, 2) vào ngăn xếp. Lấy (1, 2) ra thì không còn ô dày kề cạnh chưa thăm. Ngăn xếp rỗng kết thúc cụm 0. Bắt đầu lại từ (2, 0) rồi đến (2, 1). Hai vùng chỉ chạm góc.\n"
        f"Chọn cấu hình trên {selection['train_n']} quan sát học và {validation_n} quan sát kiểm tra. "
        f"Ngưỡng 5 phủ {five['covered_validation']}/{validation_n} và dẫn đầu lượt dò đã công bố với {_dec(five['score'], 4)}. "
        f"Ngưỡng 8 phủ {eight['covered_validation']}/{validation_n} và trượt bộ lọc. Ngưỡng 3 là phép tính bổ sung, "
        f"phủ {three['covered_validation']}/{validation_n} và đạt {_dec(three['score'], 4)}. "
        f"Cụm lớn nhất ở ngưỡng 3 có {three['largest_cluster']} điểm, so với {five['largest_cluster']} ở ngưỡng 5.",
        ["src/sting.py", "src/high_dim.py", "scripts/common/midterm_clustering.py", "notebooks/Nhom15_STING_PAPI.ipynb",
         "scripts/analysis/predict_sweep.py", "results/predict_config_search.csv"],
        ["https://www.vldb.org/conf/1997/P186.PDF", "https://doi.org/10.1145/276304.276314"],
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

    def _uf(val: str, d: int = 3) -> str:
        return _dec(float(val), d)

    s5 = prs.slides[4]
    _clear_slide_shapes(s5)
    _add_chrome(s5, "So sánh STING với bốn cách phân cụm khác")
    _add_table(
        s5,
        "comparison",
        [
            ["Phương pháp (808 điểm)", "Cụm", "Nhiễu −1", "Silh. / 631", "DB / CH", "200 lần (giữ nhãn / ARI)"],
            [
                "STING (16 × 16)",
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
                "Chưa đo",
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
        [52, 49, 49, 49, 49, 49],
        font_px=19,
    )
    _add_text(
        s5,
        "shared",
        f"Silhouette [7] dùng mẫu giao {evidence['shared_n']} điểm. DB [9] và CH [10] tính trên các điểm vào cụm của từng phương pháp.",
        55,
        459,
        1170,
        38,
        size_px=20.5,
        color=COLORS["navy"],
        bold=True,
    )
    pc = evidence["post_clustering"]

    _add_text(s5, "post_cluster",
              f"Đánh giá sau phân cụm trên các điểm được gán nhãn cụm. Silhouette của STING là "
              f"{_dec(pc['silhouette']['STING (đóng băng)'])}, K-Means là {_dec(pc['silhouette']['K-Means k=2'])} "
              f"và DBSCAN là {_dec(pc['silhouette']['DBSCAN eps=0.2'])}. "
              f"Trong hai đối chứng này, DBSCAN gần STING hơn với ARI {_dec(pc['ari']['DBSCAN eps=0.2'])} và NMI {_dec(pc['nmi']['DBSCAN eps=0.2'])}.",
              55, 505, 1170, 80, 21)
    _add_text(s5, "affine",
              f"Trên toàn kỳ, {evidence['same_cells']}/869 điểm giữ nguyên ô STING sau chuẩn hóa z-score.",
              55, 585, 1170, 40, 22, COLORS["teal"], True)
    _add_text(s5, "ablation_efficiency",
              f"Ablation · Hạ ngưỡng từ 5 xuống 3 làm số tỉnh vào cụm tăng từ 48/61 lên {pc['lower_threshold_in']}/61.\n"
              "Hiệu năng · DBSCAN nhanh nhất ở 808 điểm. STING nhanh nhất từ 10.000 điểm trong các lần đo.",
              55, 630, 1170, 68, 20, COLORS["navy"])
    s2d = evidence.get("sting_2d_deep", {})
    if s2d:
        _set_notes(
            s5,
            f"Năm họ thuật toán fit cùng 808 quan sát chuẩn hóa. Mẫu giao 631 loại những điểm STING hoặc DBSCAN gán -1. "
            f"Tỷ lệ giữ nhãn trung bình của STING là 0,874 qua 200 lần lấy mẫu lại theo tỉnh (ARI = 0,637), vượt Ward (0,707 / 0,475); GMM full k=2 đạt BIC thấp nhất (4.300,3). "
            f"Phân tích sâu 2D (sting_2d_deep_dive.py) xác nhận: dịch gốc lưới 15 pha giữ ARI TB = {_dec(s2d['gs_ari_mean'], 4)} "
            f"(đồng thuận nhị phân 2024 tối thiểu {_pct(s2d['gs_agree_min'])}); nới kề 4→8 hướng (mc=5) gộp k=3→1 (ARI={_dec(s2d['conn8_ari'], 4)}); "
            f"và Elip Mahalanobis 2D Conformal 90% phủ {_pct(s2d['mah_cov'])} (giảm {100 * (1 - s2d['mah_area_ratio']):.1f}% diện tích so với Bonferroni).\n"
            f"Dòng đánh giá sau phân cụm: các chỉ số tính trên chính các điểm mỗi phương pháp gán vào cụm (khác cột Silh./631 ở trên). "
            f"ARI và NMI đo mức khớp với phân hoạch STING, không đo độ đúng. ARI cao nhất của K-Means chỉ là {_dec(pc['kmeans_max_ari'])} vì K-Means không có nhãn nhiễu; "
            f"DBSCAN khớp hơn vì {pc['shared_noise']}/{pc['sting_noise']} điểm ngoài vùng dày của STING cũng là nhiễu của DBSCAN. WCSS chỉ so được khi cùng số cụm. "
            f"Ablation đổi một thành phần của STING và giữ nguyên phần còn lại. Thời gian đo trên một máy, chỉ dùng để so tốc độ tăng theo số điểm.",
            [
                "src/sting.py", "scripts/common/midterm_clustering.py", "scripts/analysis/sting_2d_deep_dive.py",
                "results/rigor_unsupervised_baselines.csv", "results/sting_2d_deep_dive.csv", "results/metrics.csv",
                "results/cluster_evaluation_metrics.csv", "results/cluster_label_crosstab.csv", "results/sting_ablation.csv",
                "results/sting_efficiency.csv", "scripts/analysis/cluster_evaluation.py",
                "notebooks/Nhom15_STING_PAPI.ipynb", "notebooks/Nhom15_STING_PAPI_MoRong.ipynb",
            ],
            [
                "https://doi.org/10.1016/0377-0427(87)90125-7", "https://doi.org/10.1007/BF01908075",
                "https://doi.org/10.1080/01621459.1971.10482356",
            ],
        )

    # ------------------------------------------------------------------
    # SLIDE 02 / 12: Data, 6-step Preprocessing Audit & Sensitivity
    # ------------------------------------------------------------------
    s2 = prs.slides[1]
    _clear_slide_shapes(s2)
    _add_chrome(s2, "Từ 882 quan sát PAPI đến lưới tham chiếu")
    _add_text(
        s2,
        "sample",
        f"{evidence['panel_rows']} dòng × {evidence['panel_columns']} cột · 63 tỉnh × 14 năm. "
        f"Có {evidence['all_complete_n']} dòng đủ cả hai điểm và 13 dòng thiếu điểm.",
        60,
        138,
        1160,
        40,
        size_px=25,
        color=COLORS["teal"],
        bold=True,
    )
    _add_text(s2, "feature-heading", "Hai chỉ tiêu PAPI [2], [3]", 60, 190, 545, 34, size_px=23, color=COLORS["teal"], bold=True)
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
            ["Khóa và mã 0", f"0 khóa trùng · {pr['zero_to_nan']} ô 0→NaN · Giữ {missing_fmt} ô thiếu"],
            ["Điểm cực trị", f"Giữ {pr['outliers_train2d']} điểm có |z| > 3. Nếu bỏ, tỷ lệ ngoài vùng dày lên {pr['drop_outlier_noise']}"],
            ["Thử điền thiếu", f"Chênh lệch khi kiểm định chéo không quá {pr['max_abs_delta']}"],
        ],
        60,
        434,
        [168, 372],
        [46, 56, 58, 56],
        font_px=16.5,
    )
    _add_text(s2, "protocol-heading", "Chọn lưới theo thời gian", 640, 190, 580, 34, size_px=23, color=COLORS["teal"], bold=True)
    _add_table(
        s2,
        "protocol",
        [
            ["Giai đoạn", "Cách sử dụng dữ liệu"],
            ["Đến 2020", "Thử các cặp chỉ tiêu và lưới"],
            ["2021–2022", "Chọn lưới 16 × 16, ngưỡng 5"],
            ["2011–2023", "Dựng lại lưới trên 808 quan sát"],
            ["2024", "Gán 61 tỉnh, đối chiếu 59 tỉnh đủ điểm cả hai năm"],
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
        "Điểm năm 2024 dùng lại tham số chuẩn hóa và biên lưới đến hết 2023.",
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
        "Bảng PAPI có 882 dòng và 41 cột. Điểm quan trọng là giữ nguyên các dòng thiếu trong bảng và chỉ dùng các cặp đủ điểm khi dựng lưới. "
        "0/882 dòng trùng khóa; 109 ô điểm 0 quy về NaN (giữ nguyên 4.649/32.634 ô thiếu); đối chiếu Mendeley 756 khóa / 5.118 giá trị có max |diff| = 0.0; "
        "Bỏ 7 điểm có |z| > 3 trên mẫu 2011–2023 làm co biên lưới và tăng tỷ lệ ngoài vùng dày từ 19,6% lên 24,6%. Nhóm giữ các điểm hợp lệ. "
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
    # Merge the four group shares into the observation slide.
    s6 = prs.slides[5]
    groups = next(sh.table for sh in s6.shapes if sh.name == "groups")
    groups.columns[0].width = _px(228)
    groups.columns[1].width = _px(120)
    for col in (2, 3):
        groups.columns[col].width = _px(116)
    for i in range(5):
        cell = groups.cell(i, 1)
        run = cell.text_frame.paragraphs[0].runs[0]
        if i == 0:
            run.text = "Tỉnh (%)"
        else:
            n = int(run.text.split()[0])
            run.text = f"{n} ({_pct(n / 63)})"
        run.font.size = _pt(18)
        cell.margin_left = cell.margin_right = _px(2)
    _set_notes(s6,
        "Nhận xét về 63 tỉnh. Tỷ lệ trong bảng tính trên 63 tỉnh. Trên 61 tỉnh đủ điểm có 48 tỉnh vào Cụm 2, "
        "12 tỉnh ở ô thưa có điểm và Quảng Ninh ở ô rỗng. Vĩnh Phúc và Tiền Giang thiếu điểm. "
        "Hai nhóm ngoài vùng dày cùng có nhãn −1. Mốc 1,8791 tính từ 48 tỉnh trong vùng dày năm 2024, chỉ để rà soát hồi cứu. "
        "Cột 4.2 và 6.1 dùng thang điểm PAPI gốc. Hai nhóm ngoài vùng dày có trung vị 6.1 lần lượt là 1,963 và 1,787.",
        ["results/papi_observed_grid_2024.csv", "results/stakeholder_province_summary_2024.csv"])

    # Historical cluster profiles and year-paired comparisons.
    stats = evidence["province_stats"]
    s4, s7 = prs.slides[3], prs.slides[6]
    for slide, name in ((s4, "meaning"), (s7, "transition-limit")):
        shape = next(sh for sh in slide.shapes if sh.name == name)
        shape.element.getparent().remove(shape.element)
    _add_text(s4, "meaning", "Cả 63 tỉnh từng vào Cụm 2. Cụm 0 chỉ xuất hiện đến năm 2015, Cụm 1 đến năm 2018.",
              60, 587, 1155, 84, 26, COLORS["navy"], True)
    _set_notes(s4,
        "Lưới tham chiếu dùng 808 quan sát từ 2011 đến 2023. Mỗi tỉnh có thể thuộc nhiều cụm qua các năm. "
        "Cụm 0 có 5 quan sát từ 5 tỉnh trong 3 năm. Cụm 1 có 16 quan sát từ 12 tỉnh trong 6 năm. "
        "Cụm 2 có 629 quan sát từ 63 tỉnh trong 13 năm. Vì vậy, mã cụm không xếp hạng tỉnh.",
        ["results/predict_all_years.csv", "notebooks/Nhom15_STING_PAPI.ipynb"])
    _add_text(s7, "transition-limit", "Một tỉnh có thể rời vùng dày ngay cả khi cả hai điểm PAPI đều tăng.",
              60, 568, 604, 85, 24, COLORS["teal"], True)
    _set_notes(prs.slides[0],
        "Thưa thầy và các bạn, nếu cả hai điểm PAPI đều tốt lên thì một tỉnh có thể rời cụm hay không? "
        "Nhóm 15 sẽ trả lời bằng cách truy vết từng ô, đối chiếu điểm qua hai năm và thử dịch lưới.",
        ["reports/Nhom15_BaoCao_STING_PAPI.docx", "notebooks/Nhom15_STING_PAPI.ipynb"],
        ["https://www.vldb.org/conf/1997/P186.PDF", "https://papi.org.vn/"])
    forecast = evidence["forecast"]
    ridge = next(row for row in forecast["grid"] if row["method"] == "forecast")
    scores = [next(r["mae"] for r in forecast["scores"] if r["method"] == "forecast" and r["target"] == f)
              for f in ("sd_4_2", "sd_6_1")]
    s8 = prs.slides[7]
    _clear_slide_shapes(s8)
    _add_chrome(s8, "Rời Cụm 2 có đồng nghĩa với giảm điểm?")
    left = stats["moves"][1]
    _add_text(s8, "sample", "59 tỉnh có đủ hai chỉ tiêu trong cả năm 2023 và 2024", 60, 124, 1160, 46,
              26, COLORS["teal"], True)
    _add_table(s8, "changes", [
        ["2023 → 2024", "Số tỉnh", "Trung vị Δ4.2", "Trung vị Δ6.1", "Cả hai tăng", "Cả hai giảm"],
        *stats["moves"]], 60, 192, [267, 122, 205, 205, 177, 184], [55]*5, font_px=23)
    _add_text(s8, "delta", "Δ là điểm năm 2024 trừ điểm năm 2023 của cùng tỉnh. “Ngoài” chỉ các tỉnh ngoài vùng dày.",
              60, 483, 1160, 48, 20, COLORS["gray"])
    _add_text(s8, "increases", f"{left[4]}/{left[1]}", 60, 539, 166, 109, 76, COLORS["teal"], True)
    _add_text(s8, "interpretation", "tỉnh rời Cụm 2 tăng cả hai điểm PAPI.", 225, 550, 995, 52, 33, COLORS["navy"], True)
    _add_text(s8, "counterexample", "Ở chiều ngược lại, một tỉnh vào Cụm 2 dù cả hai điểm giảm.",
              225, 610, 995, 62, 25)
    _set_notes(s8,
        "Chúng ta vừa theo dõi Lạng Sơn đi vào Cụm 2. Bây giờ hãy đọc hàng thứ hai ở chiều ngược lại. Trong bảy tỉnh rời Cụm 2, bốn tỉnh tăng cả hai điểm và không tỉnh nào giảm cả hai. "
        "Tính chênh lệch cho từng tỉnh trước khi lấy trung vị. Các trường hợp còn lại có hai chỉ tiêu trái chiều hoặc có điểm giữ nguyên. "
        "STING cho biết cặp điểm có phổ biến trong lịch sử hay không. "
        "Khi được hỏi về hồi quy, Ridge sai phân 6.1 có R² kiểm định chéo 0,2732. Khoảng Conformal 90% phủ 56/59 tỉnh (94,9%). "
        "Rà soát theo cận dưới 1,7848 có độ chính xác dương 4/28 trong hồi kiểm.\n\n"
        f"Hỏi đáp về dự báo. Ridge có MAE trên hai trục là {_dec(scores[0], 4)} và {_dec(scores[1], 4)}. "
        f"{ridge['out_correct']} / {forecast['actual_outside']} tỉnh ngoài vùng dày được nhận diện. "
        f"Bỏ sót {ridge['missed_out']}/{forecast['actual_outside']} tỉnh. Hồi cứu thăm dò theo kịch bản sai số đạt AUC {_dec(forecast['scenario_auc'])}. "
        "Phân loại nhãn STING bằng rừng ngẫu nhiên cân bằng đạt macro-F1 kiểm định chéo 0,524. "
        "Hồi quy logistic cân bằng khớp 74,6% nhãn năm 2024.",
        ["results/predict_all_years.csv", "results/papi_forecast_2024.json", "results/supervised_metrics.csv",
         "results/regression_deep_analysis.csv", "results/regression_conformal_2024.csv",
         "notebooks/Nhom15_STING_PAPI.ipynb"])

    # SLIDE 09 / 12 (UPGRADED): High-Dim Robustness -> QuantileSTING & CLIQUE
    # ------------------------------------------------------------------
    s9 = prs.slides[8]
    _clear_slide_shapes(s9)
    _add_chrome(s9, "Nối thêm góc và đếm phần ô cắt biên")
    w = evidence["walkthrough"]
    _add_text(s9, "axis", "808 điểm PAPI 2011–2023   ·   Lưới 16 × 16   ·   Ngưỡng 5 điểm",
              60, 122, 1170, 45, 25, COLORS["teal"], True)
    _add_text(s9, "bridge-title", "Hai góc nối ba cụm thành một", 60, 192, 590, 45, 28, COLORS["navy"], True)
    # Phóng to ô x = 5..7, y = 4..7. Màu là nhãn khi kề cạnh.
    detail = _add_table(s9, "links", w["detail"], 60, 255, [70]*3, [57]*4, font_px=24).table
    for i, row in enumerate(w["detail"]):
        for j, value in enumerate(row):
            cell = detail.cell(i, j)
            tone = {(1, 0): "orange", (3, 1): "blue"}.get((i, j), "teal")
            cell.fill.fore_color.rgb = COLORS[tone if value != "–" else "light"]
            para = cell.text_frame.paragraphs[0]
            para.alignment = PP_ALIGN.CENTER
            para.runs[0].font.bold = True
            para.runs[0].font.color.rgb = COLORS["white" if value != "–" else "gray"]
    for j, link in enumerate(w["links"]):
        _add_text(s9, f"pair-{j}", f"Cụm {j} nối với cụm 2", 298, 255+116*j, 322, 36, 23,
                  COLORS[("orange", "blue")[j]], True)
        _add_text(s9, f"coords-{j}", link, 298, 300+116*j, 321, 45, 25, COLORS["navy"])
    _add_text(s9, "legend", "Ô trái dưới là (5, 4). Mỗi số là số điểm trong ô.\nDấu gạch chỉ ô có dưới 5 điểm.",
              60, 498, 555, 62, 20, COLORS["gray"])
    _add_text(s9, "same", "Cả hai cách giữ 56 ô dày và 650 điểm.", 60, 560, 570, 54, 23, COLORS["teal"], True)
    _add_text(s9, "edge-title", "Sai số trên 200 vùng truy vấn", 649, 192, 580, 45, 28, COLORS["navy"], True)
    _add_table(s9, "query-errors", [
        ["Cách đếm", "MAE (điểm)", "Đếm thừa"],
        ["Chỉ lấy ô nằm trọn", _dec(w["mae_whole"]), "0/200"],
        ["Ước lượng thêm ô biên", _dec(w["mae_est"]), f"{w['over']}/{w['n']}"],
    ], 650, 255, [272, 154, 143], [55, 72, 72], font_px=22)
    _add_text(s9, "mae", f"MAE là sai số tuyệt đối trung bình. Kiểm tra lại điểm ở biên cho kết quả đúng {w['refined_matches']}/{w['n']} vùng.",
              650, 470, 572, 75, 21, COLORS["gray"])
    _add_text(s9, "example", f"Hộp ở tâm có {w['exact']} điểm. Ô trọn vẹn cho {w['whole']}, ước lượng cho {_dec(w['estimate'])}.",
              650, 546, 573, 78, 23, COLORS["teal"], True)
    _add_text(s9, "clique", "Ngoài vùng dày: lưới đều 19,6%, QuantileSTING 49,0%. CLIQUE [4] tìm cụm trên tập con các chỉ tiêu.",
              60, 644, 1168, 60, 21, COLORS["navy"])
    _set_notes(
        s9,
        "Góc trái dưới của phần lưới phóng to là ô (5, 4). Hai chấm nối chéo trong Hình 9.1 ghép cụm 0 và 1 vào cụm 2. "
        "158 điểm ngoài cụm không đổi. Phép thử bên phải là câu hỏi khác: vùng truy vấn cắt qua ô. "
        "Đặt confidence = 1. Lấy 200 hộp có điểm với hạt giống 42. Tính sai số trước khi làm tròn. "
        f"Trong {w['over']} hộp đếm thừa, sai số có thể nhỏ. Trên cả mẫu chỉ {w['worse']} hộp có sai số tuyệt đối lớn hơn cách cũ. "
        "BFS và DFS khớp từng vùng trên cùng đồ thị. Bài gốc còn xét mật độ trung bình lân cận. "
        f"Dùng cực trị để nhận hoặc loại cả ô rồi xét lại trung bình {_dec(w['mean_checked'], 2)} điểm mỗi vùng. "
        "Kết quả khớp quét toàn bộ sau khi lập chỉ mục. Số điểm đọc lại chưa chứng minh tốc độ. "
        "Trên 808 điểm, lưới đều tạo 3 cụm, lưới phân vị tạo 24 cụm. Giữ nguyên số khoảng trên mỗi trục làm số ô tăng nhanh theo số chiều. "
        "Rà 28 cặp và 56 bộ ba cho thấy một cụm thường chi phối số điểm được gán. Subspace CLIQUE ở 5D đều phủ 34% năm 2024, còn 4D phân vị phủ 21%. QuantileSTING 8D sàng lọc ở ngưỡng 7 cho bốn cụm và phủ 60,7% năm 2024. Exp E giảm 79,6–82,8% số ô thăm ở hai hộp nhỏ. Trên 2D 16 × 16, chia phân vị có 49,0% điểm ngoài vùng dày nên nhóm giữ cấu hình lưới đều 3/4/5/2.",
        ["scripts/analysis/sting_walkthrough.py", "notebooks/Nhom15_STING_PAPI_MoRong.ipynb", "results/robustness.csv", "src/high_dim.py", "scripts/analysis/high_dim_sting.py", "results/high_dim_sting.csv", "results/rigor_regime_and_sting_bench.csv"],
    )

    # ------------------------------------------------------------------
    # STING stability. Each bar is an editable PowerPoint shape on a common 0–16 scale.
    pi = evidence["panel_inf"]
    s10 = prs.slides[9]
    _clear_slide_shapes(s10)
    _add_chrome(s10, "Tỉnh nào đổi trạng thái khi dịch lưới?")
    _add_text(s10, "measure", "Số lần vào vùng dày trong 16 vị trí lưới", 60, 127, 620, 42, 24, COLORS["navy"], True)
    for i, (name, count, original) in enumerate(stats["border"]):
        y = 185 + i * 35
        color = COLORS["teal"] if original else COLORS["orange"]
        _add_text(s10, "province-" + name, name, 60, y, 180, 32, 20)
        bar = _add_card_rect(s10, "phase-" + name, 240, y+3, count*24, 18, color)
        bar.line.fill.background()
        _add_text(s10, "count-" + name, str(count), 250 + count*24, y-1, 52, 33, 20, color, True)
    for x, label, color in [(60, "Trong vùng dày", "teal"), (306, "Ngoài vùng dày", "orange")]:
        _add_text(s10, "key-"+color, label, x, 619, 225, 34, 21, COLORS[color], True)
    _add_text(s10, "key", "Màu thể hiện trạng thái trên lưới gốc.", 60, 654, 575, 34, 18, COLORS["gray"])
    _add_table(s10, "phase-summary", [
        ["61 tỉnh đủ điểm năm 2024", "Số tỉnh"],
        ["Luôn trong vùng dày", stats["always_in"]],
        ["Luôn ngoài vùng dày", stats["always_out"]],
        ["Đổi trạng thái", len(stats["border"])]],
        670, 127, [405, 145], [56]*4, font_px=23)
    _add_text(s10, "leave-one-out", "Bỏ lịch sử của từng tỉnh", 670, 391, 550, 50, 30, COLORS["navy"], True)
    _add_text(s10, "kept", f"{stats['kept']}/61 tỉnh giữ trạng thái", 670, 448, 550, 55, 35, COLORS["teal"], True)
    _add_text(s10, "example",
              f"Chỉ Đồng Nai chuyển ra ngoài vùng dày khi dựng lại lưới từ 62 tỉnh còn lại. Đồng Nai vào vùng dày ở {stats['dong_nai']}/16 vị trí trong phép thử dịch lưới.",
              670, 521, 540, 156, 24)
    _set_notes(s10,
        "Mỗi trục dịch 0, ¼, ½ hoặc ¾ bề rộng ô. Có 16 tổ hợp gồm cả gốc. 12 tỉnh đổi trạng thái gồm 7 trong và 5 ngoài ở lưới gốc. "
        "Tần suất mô tả độ nhạy, không phải xác suất dự báo. Ở phép thử thứ hai, với mỗi tỉnh đủ điểm, loại lịch sử của tỉnh, "
        "tính lại chuẩn hóa và biên lưới từ 62 tỉnh còn lại đến hết 2023, giữ cấu hình đã chọn rồi gán điểm năm 2024. "
        "So trong và ngoài vùng dày vì mã cụm có thể đổi. "
        f"\n\nHỏi đáp về PCI. Year-FE CR1 so sánh Cụm 2 so với −1 trên {pi['2d_pci_n_cr1']} dòng, p = {_p_str(pi['2d_pci_cr1'])}. "
        f"Wald bốn nhóm sau hiệu chỉnh năm có F = {_dec(pi['2d_pci_waldf'], 4)}, p = {_p_str(pi['2d_pci_waldp'])}. "
        "Cả hai chưa đủ bằng chứng về khác biệt PCI ở mức 5%. "
        "Đối chiếu bổ sung khi hỏi đáp về PCI với lưới PAPI 8 chiều có p CR1 = 0,0156, Holm trong nhánh 0,047 và trên sáu phép 0,094. "
        "Trong 383 phép thăm dò có 117 BH-FDR dưới 5%. Moran trên phần dư Ridge cho p = 0,7930.",
        ["results/sting_stability_2024.csv", "results/sting_2d_deep_dive.csv", "notebooks/Nhom15_STING_PAPI_MoRong.ipynb",
         "results/panel_inference.csv", "results/future_work_spatial.csv"])

    # SLIDE 11 / 12 — Thống kê 4.2 và 6.1 theo nhóm tỉnh
    # ------------------------------------------------------------------
    s11 = prs.slides[10]
    _clear_slide_shapes(s11)
    _add_chrome(s11, "Thống kê 4.2 và 6.1 theo nhóm tỉnh")
    zones = evidence["health_by_zone"]
    eligible = sum(group["n"] for group in zones)
    below = sum(group["below"] for group in zones)
    core_below = zones[0]["below"]
    threshold = _dec(evidence["threshold_61"], 4)
    _add_text(
        s11, "Subtitle", f"PAPI 2024 trên {eligible}/{len(evidence['observed'])} tỉnh đủ điểm 4.2 và 6.1",
        60, 117, 1160, 34, size_px=24, color=COLORS["gray"],
    )
    _add_table(
        s11, "health-score-summary",
        [["Nhóm tỉnh", "Số tỉnh", "Trung vị 4.2", "Trung vị 6.1", "Q1–Q3 của 6.1"]]
        + [[g["label"], str(g["n"]), _dec(g["median_42"]), _dec(g["median"]), f"{_dec(g['q25'])}–{_dec(g['q75'])}"] for g in zones],
        60, 175, [355, 145, 220, 220, 220], [55, 62, 62], font_px=24,
    )
    _add_text(
        s11, "health-below-title", f"Tỉ lệ tỉnh có điểm 6.1 dưới mốc nội bộ {threshold}",
        60, 393, 1160, 34, size_px=28, color=COLORS["navy"], bold=True,
    )
    for index, group in enumerate(zones):
        y = 447 + index * 61
        share = group["below"] / group["n"]
        _add_text(s11, f"health-group-{index}", group["label"], 60, y, 263, 34, size_px=24, bold=True)
        _add_card_rect(s11, f"health-total-{index}", 334, y + 4, 596, 24, COLORS["light"])
        color = COLORS["teal"] if index == 0 else COLORS["blue"]
        _add_card_rect(s11, f"health-below-{index}", 334, y + 4, 596 * share, 24, color)
        _add_text(
            s11, f"health-share-{index}", f"{group['below']}/{group['n']} tỉnh ({_pct(share)})",
            957, y, 263, 34, size_px=24, bold=True,
        )
    _add_text(
        s11, "health-takeaway",
        f"Ngoài vùng dày có trung vị 4.2 cao hơn và trung vị 6.1 thấp hơn.\nTrong {below} tỉnh dưới mốc 6.1, {core_below} tỉnh thuộc Cụm 2.",
        60, 590, 1160, 67, size_px=26, color=COLORS["teal"], bold=True,
    )
    _set_notes(
        s11,
        "Chỉ tiêu 4.2 đo cảm nhận về kiểm soát tham nhũng trong cung ứng dịch vụ công, còn 6.1 là y tế công lập. "
        f"Trung vị 4.2 ngoài vùng dày cao hơn {_dec(zones[1]['median_42'] - zones[0]['median_42'], 8)} điểm. "
        f"Trung vị 6.1 thấp hơn {_dec(zones[0]['median'] - zones[1]['median'], 8)} điểm. Q1–Q3 là khoảng giữa hai tứ phân vị của 6.1. "
        f"Nhóm tính mốc nội bộ {threshold} bằng Q1 trừ nửa IQR của 48 tỉnh Cụm 2. "
        "Tỷ lệ dưới mốc cao hơn ở ngoài vùng dày, còn số ca nhiều hơn trong Cụm 2. "
        "Vì hai điểm tham gia tạo nhóm, các chênh lệch là thống kê mô tả năm 2024. Đối chiếu hồ sơ y tế cùng kỳ ở cả hai nhóm là bước kiểm chứng tiếp theo.",
        ["results/papi_observed_grid_2024.csv", "results/stakeholder_province_summary_2024.csv", "reports/Nhom15_BaoCao_STING_PAPI.docx"],
    )

    # ------------------------------------------------------------------
    s12 = prs.slides[11]
    _clear_slide_shapes(s12)
    _add_chrome(s12, "Kết luận từ lưới STING trên dữ liệu PAPI")
    for i, (number, heading, detail) in enumerate([
        ("48/61", "tỉnh đủ điểm thuộc Cụm 2 năm 2024",
         "13 tỉnh ngoài vùng dày gồm 12 tỉnh ở ô thưa có điểm và một tỉnh ở ô rỗng. Hai tỉnh thiếu điểm được thống kê riêng."),
        (f"{left[4]}/{left[1]}", "tỉnh rời Cụm 2 tăng cả hai chỉ tiêu",
         "Để đánh giá chiều thay đổi, cần đọc điểm 4.2 và 6.1 của cùng tỉnh qua hai năm."),
        (f"{stats['always_in'] + stats['always_out']}/61", "tỉnh giữ trạng thái qua 16 vị trí lưới",
         "Với 12 tỉnh còn lại, nên đối chiếu số điểm trong ô và vị trí vạch chia trước khi giải thích nhãn."),
    ]):
        y = 149 + 150*i
        _add_text(s12, f"metric-{i}", number, 60, y-7, 212, 90, 60, COLORS["teal"], True)
        _add_text(s12, f"heading-{i}", heading, 290, y, 925, 43, 29, COLORS["navy"], True)
        _add_text(s12, f"detail-{i}", detail, 290, y+48, 920, 88, 23)
    _add_text(s12, "thanks", "Cảm ơn thầy và các bạn. Nhóm xin nhận câu hỏi.",
              60, 627, 1160, 50, 27, COLORS["teal"], True)
    _set_notes(s12,
        "Kết quả trả lời câu hỏi mở đầu. Một tỉnh có thể rời cụm vì cả hai điểm đều tăng. "
        "STING mô tả các vùng tập trung trong không gian điểm PAPI. Mã cụm không xếp hạng chất lượng quản trị. "
        "Kỳ tiếp theo cần đối chiếu địa giới, thang đo và kiểm chứng trên dữ liệu mới.",
        ["reports/Nhom15_BaoCao_STING_PAPI.docx", "results/papi_observed_grid_2024.csv",
         "results/predict_all_years.csv", "results/sting_stability_2024.csv"],
        ["https://www.vldb.org/conf/1997/P186.PDF", "https://papi.org.vn/"])

    # The reviewed template may already contain notes from a previous build.
    marker = "\n\nTài liệu tham khảo theo số trong báo cáo\n"
    sources = {
        1: (1,), 2: (2, 3), 3: (1, 12), 4: (2,), 5: (6, 7, 8, 9, 10, 12, 13),
        6: (2, 3), 7: (2, 3), 8: (2, 14), 9: (1, 4), 10: (2,), 11: (2, 3), 12: (1, 2, 3),
    }
    for number, refs in sources.items():
        frame = prs.slides[number - 1].notes_slide.notes_text_frame
        prose = frame.text.split(marker)[0].rstrip()
        entries = []
        for idx in refs:
            citation, links = REFERENCES[idx - 1]
            entries.append(f"[{idx}] {citation.replace('*', '')} {' '.join(links)}")
        frame.text = prose + marker + "\n".join(entries)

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
    print(f"Authored 12 detailed slides to {out}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
