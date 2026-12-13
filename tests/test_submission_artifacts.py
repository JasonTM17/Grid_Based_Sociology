"""Gate artifact nộp bài thống nhất: báo cáo DOCX, slide 12 trang, notebook và provenance PAPI."""

from __future__ import annotations

import ast
import copy
from base64 import b64decode
from collections import Counter
from fractions import Fraction
import hashlib
import json
import posixpath
import re
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd
import pytest
from docx import Document
from docx.oxml.ns import qn
from pptx import Presentation

from scripts.deliverables.report_style import COVER_LOGO

ROOT = Path(__file__).resolve().parents[1]

REPORT_DOCX = ROOT / "reports" / "Nhom15_BaoCao_STING_PAPI.docx"
SUBMISSION_PPTX = ROOT / "slides" / "Nhom15_STING_PAPI.pptx"
SUBMISSION_NB = ROOT / "notebooks" / "Nhom15_STING_PAPI.ipynb"
EXTENDED_NB = ROOT / "notebooks" / "Nhom15_STING_PAPI_MoRong.ipynb"
PREPROCESSING_NB = ROOT / "notebooks" / "Nhom15_TienXuLy_PAPI.ipynb"
PROVENANCE = ROOT / "data" / "raw" / "papi" / "PROVENANCE.md"
PAPI_PDF = ROOT / "data" / "raw" / "papi" / "PAPI_2024_REPORT_VIE_final.pdf"
EXPECTED_ARI_STR = "0.950"
SLIDE_COUNT = 12
THANK_YOU = "Cảm ơn thầy và các bạn."
# (Tên sheet, tệp CSV nguồn, tên bảng Excel) của phần đánh giá sau phân cụm trong KetQua_STING_PAPI.xlsx.
EVALUATION_SHEETS = (
    ("Đánh giá phân cụm", "cluster_evaluation_metrics.csv", "PapiClusterEvaluation"),
    ("Silhouette từng cụm", "cluster_silhouette_by_cluster.csv", "PapiClusterSilhouette"),
    ("Ablation STING", "sting_ablation.csv", "PapiStingAblation"),
    ("Hiệu năng STING", "sting_efficiency.csv", "PapiStingEfficiency"),
    ("Truy vấn vùng STING", "sting_query_benchmark.csv", "PapiStingQuery"),
)

_IGNORE_PATTERNS = (
    re.compile(r"""filterwarnings\s*\(\s*['"]ignore['"]""", re.IGNORECASE),
    re.compile(r"""simplefilter\s*\(\s*['"]ignore['"]""", re.IGNORECASE),
)
_PDF_HASH_RE = re.compile(
    r"PAPI_2024_REPORT_VIE_final\.pdf.*?SHA-256\s+`([a-f0-9]{64})`",
    re.IGNORECASE | re.DOTALL,
)
_HOST_ABS_PATH_PATTERNS = (
    re.compile(r"D:\\"),
    re.compile(r"C:\\Users"),
    re.compile(r"/Users/"),
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def test_report_embeds_current_notebook_figures(submission_notebook, extended_notebook):
    preprocessing_notebook = json.loads(PREPROCESSING_NB.read_bytes())
    sources = (
        (submission_notebook, "3.1"),
        (submission_notebook, "1.1"),
        (submission_notebook, "1.2"),
        (preprocessing_notebook, "2.1"),
        (preprocessing_notebook, "4.1"),
        (preprocessing_notebook, "4.2"),
        (submission_notebook, "3.4"),
        (submission_notebook, "1.3"),
        (submission_notebook, "3.2"),
        (submission_notebook, "4.5"),
        (submission_notebook, "4.4"),
        (submission_notebook, "4.1"),
        (submission_notebook, "5.1"),
        (submission_notebook, "3.7"),
        (extended_notebook, "9.3"),
        (extended_notebook, "sting-2d-deep-grid"),
        (submission_notebook, "3.6"),
        (extended_notebook, "9.1"),
        (submission_notebook, "6.2"),
        (submission_notebook, "3.8"),
        (extended_notebook, "12.1"),
    )
    report = Document(REPORT_DOCX)
    cover, *shapes = report.inline_shapes
    cover_relation = cover._inline.graphic.graphicData.pic.blipFill.blip.embed
    assert report.part.related_parts[cover_relation].blob == COVER_LOGO.read_bytes()
    captions = [
        p.text.split(". ", 1)[1]
        for p in report.paragraphs
        if p.style.name == "Caption" and re.match(r"^Hình \d+\.", p.text)
    ]
    for shape, caption, (notebook, label) in zip(shapes, captions, sources, strict=True):
        images = []
        for cell in notebook["cells"]:
            outputs = [out.get("data", {}) for out in cell.get("outputs", [])]
            if label in cell.get("metadata", {}).get("tags", []):
                images.extend(b64decode("".join(data["image/png"])) for data in outputs if "image/png" in data)
            for previous, current in zip(outputs, outputs[1:]):
                markdown = "".join(previous.get("text/markdown", ()))
                if markdown.startswith(f"**Hình {label}.** ") and "image/png" in current:
                    images.append(b64decode("".join(current["image/png"])))
        expected, = images
        relation = shape._inline.graphic.graphicData.pic.blipFill.blip.embed
        embedded = report.part.related_parts[relation].blob
        assert embedded == expected, f"{caption} phải dùng nguyên ảnh PNG Hình {label} từ notebook."
        assert shape._inline.docPr.get("descr") == caption


def test_notebook_captions_match_the_experiments_shown(submission_notebook, extended_notebook):
    captions = {}
    for cell in submission_notebook["cells"]:
        for output in cell.get("outputs", []):
            caption = "".join(output.get("data", {}).get("text/markdown", ()))
            number = re.match(r"\*\*Hình (\d+\.\d+)\.\*\*", caption)
            if number:
                captions[number[1]] = caption
    assert len(captions) == 20
    assert "K-Means" in captions["3.4"] and "DBSCAN" not in captions["3.4"]
    assert "869" in captions["3.6"] and "Bốn khung đều dùng kề cạnh" in captions["3.6"]
    assert "Silhouette từng cụm của STING và K-Means" in captions["3.7"]
    assert "thang log" in captions["3.8"] and "DBSCAN chỉ đo đến" in captions["3.8"]
    assert "59 tỉnh" in captions["6.2"]

    preprocessing_notebook = json.loads(PREPROCESSING_NB.read_bytes())
    for notebook, label, expected in (
        (extended_notebook, "**Hình 9.3.**", ("lưới 16×16 học từ 808 quan sát",)),
        (preprocessing_notebook, "**Hình 4.1.**", ("ngưỡng `|z| = 3` (cam)", "sau khi bỏ bảy điểm cực trị (xanh lá)")),
    ):
        stored_captions = (
            "".join(output.get("data", {}).get("text/markdown", ()))
            for cell in notebook["cells"]
            for output in cell.get("outputs", [])
        )
        caption = next(text for text in stored_captions if text.startswith(label))
        assert all(fragment in caption for fragment in expected), caption


def test_report_uses_the_user_final_template_geometry():
    report = Document(REPORT_DOCX)
    cover, front, body = report.sections
    assert (cover.left_margin.twips, cover.right_margin.twips) == (1699, 1138)
    assert (cover.page_width.twips, cover.page_height.twips) == (11906, 16838)
    border = cover._sectPr.find(qn("w:pgBorders"))
    assert border.get(qn("w:display")) == "firstPage"
    assert [edge.get(qn("w:val")) for edge in border] == ["single"] * 4
    assert (body.left_margin.twips, body.right_margin.twips) == (1417, 1134)
    assert front._sectPr.find(qn("w:pgBorders")) is None
    assert body._sectPr.find(qn("w:pgNumType")).get(qn("w:start")) == "1"
    assert report.styles["Body Text"].paragraph_format.line_spacing == 1.5
    cover_lines = [paragraph.text for paragraph in report.paragraphs[:16]]
    assert cover_lines.index("ThS. Lê Minh Tân") < cover_lines.index("KHÓA 2024–2028")
    assert cover_lines.index("KHÓA 2024–2028") < cover_lines.index("NHÓM 15 · MÃ HỌC PHẦN MALE431984")
    omml_nodes = report.element.body.findall(
        ".//{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath"
    )
    assert not omml_nodes
    assert len(report.tables) == 16  # Fourteen numbered tables plus the roster and abbreviations.
    body_xml_text = "".join(t.text or "" for t in report.element.body.findall(f".//{qn('w:t')}"))
    assert "Wei Wang, Jiong Yang" in body_xml_text and "Muntz" in body_xml_text
    assert "https://www.vldb.org/conf/1997/P186.PDF" in body_xml_text
    project_url = "https://github.com/JasonTM17/Grid_Based_Sociology"
    assert project_url not in body_xml_text
    assert all(project_url not in rel.target_ref for rel in report.part.rels.values() if rel.is_external)
    assert all(tok in body_xml_text for tok in ("fit()", "cluster()", "predict()", "DFS"))
    report_text = "\n".join(
        [p.text for p in report.paragraphs]
        + [cell.text for tbl in report.tables for row in tbl.rows for cell in row.cells]
        + [p.text for sec in report.sections for hf in (sec.header, sec.footer) for p in hf.paragraphs]
    )
    assert "khách hàng" not in report_text.lower()


def check_pptx_submission(prs: Presentation) -> list[str]:
    """Kiểm tra 12 slide, kết luận gộp cảm ơn và phần ghi chú trống ở mọi trang."""
    violations: list[str] = []
    count = len(prs.slides)
    if count != SLIDE_COUNT:
        violations.append(f"Nhom15_STING_PAPI.pptx có {count} slide, cần đúng {SLIDE_COUNT}")
    else:
        closing_text = "\n".join(
            shape.text.strip() for shape in prs.slides[-1].shapes if shape.has_text_frame and shape.text.strip()
        )
        if THANK_YOU not in closing_text:
            violations.append("slide kết luận thiếu lời cảm ơn")
        if "kết luận" not in closing_text.lower():
            violations.append("slide cuối thiếu phần kết luận")
    for index, slide in enumerate(prs.slides, start=1):
        notes = ""
        if slide.has_notes_slide:
            frame = slide.notes_slide.notes_text_frame
            notes = (frame.text if frame is not None else "").strip()
        if notes:
            violations.append(f"slide {index}: còn ghi chú")
    return violations


def _cell_source_text(cell: dict) -> str:
    raw = cell.get("source", "")
    if isinstance(raw, list):
        return "".join(raw)
    return str(raw)


def check_notebook_cells(nb: dict) -> list[str]:
    violations: list[str] = []
    code_cells = [c for c in nb.get("cells", []) if c.get("cell_type") == "code"]
    if not code_cells:
        violations.append("notebook không có ô code")
        return violations

    for index, cell in enumerate(code_cells):
        source = _cell_source_text(cell)
        for pattern in _IGNORE_PATTERNS:
            if pattern.search(source):
                violations.append(f"ô code #{index}: nguồn chứa lệnh bỏ qua cảnh báo ({pattern.pattern})")

        outputs = cell.get("outputs")
        if not outputs:
            violations.append(f"ô code #{index}: không có output đã lưu")
            continue

        for output in outputs:
            if output.get("output_type") == "error":
                violations.append(f"ô code #{index}: output_type=error")
            if output.get("output_type") == "stream" and output.get("name") == "stderr":
                violations.append(f"ô code #{index}: có stderr stream")

    return violations


def notebook_markdown_text(nb: dict) -> str:
    return "\n".join(
        _cell_source_text(cell) for cell in nb.get("cells", []) if cell.get("cell_type") == "markdown"
    )


def test_report_and_notebook_explain_the_complete_grid_shift_design(extended_notebook):
    report = Document(REPORT_DOCX)
    report_text = "\n".join(p.text for p in report.paragraphs)
    notebook_text = notebook_markdown_text(extended_notebook)
    assert "0, 1/4, 1/2 hoặc 3/4 bề rộng ô" in notebook_text
    assert "16 tổ hợp" in notebook_text and "15 pha dịch" in notebook_text
    shifts = pd.read_csv(ROOT / "results/sting_2d_deep_dive.csv")
    moved = shifts.loc[shifts.section.eq("grid_shift_2d") & shifts.subgroup.ne("shift=(0.00,0.00)")]
    coverage = (moved.metric_2 * moved.n_eval).round().astype(int)
    assert f"{len(moved)} pha dịch gốc lưới" in report_text
    assert f"{coverage.min()}–{coverage.max()} trên {moved.n_eval.iloc[0]} tỉnh đủ điểm" in report_text


@pytest.fixture(scope="module")
def slide_evidence():
    from scripts.deliverables.build_slides import build_evidence
    from scripts.deliverables.slides_author import TEMPLATE, _compose_deck

    deck, evidence = _compose_deck(build_evidence(), TEMPLATE)
    assert not check_pptx_submission(deck)
    return evidence


def test_submission_rejects_presenter_notes():
    deck = Presentation(SUBMISSION_PPTX)
    deck.slides[0].notes_slide.notes_text_frame.text = "Lời trình bày"
    assert "slide 1: còn ghi chú" in check_pptx_submission(deck)


def test_forecast_slide_matches_observed_outside_recall(slide_evidence):
    text = slide_evidence[8]
    rows = pd.read_csv(ROOT / "results/papi_forecast_provinces_2024.csv")
    assert rows.province_code.is_unique and rows.target_year.eq(2024).all()
    observed = rows.dropna(subset=["actual_cluster"])
    assert len(observed) == 59 and observed.forecast_cluster.notna().all()
    outside = observed.loc[observed.actual_cluster.eq(-1)]
    hits = int(outside.forecast_cluster.eq(-1).sum())
    assert (hits, len(outside)) == (0, 11)
    assert f"{hits} / {len(outside)}" in text
    assert "tỉnh ngoài vùng dày được nhận diện" in text
    assert f"Bỏ sót {len(outside) - hits}/{len(outside)}" in text


def test_pci_slide_separates_pairwise_cr1_from_four_group_wald(slide_evidence):
    text = slide_evidence[10]
    assert "Cụm 2 so với −1" in text and "0,7007" in text
    assert "Wald bốn nhóm" in text
    assert "F = 0,1586, p = 0,9237" in text


def notebook_executed_text(nb: dict) -> str:
    chunks: list[str] = []
    for cell in nb.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        for output in cell.get("outputs") or []:
            kind = output.get("output_type")
            if kind == "stream":
                text = output.get("text", "")
                chunks.append("".join(text) if isinstance(text, list) else str(text))
            elif kind in ("execute_result", "display_data"):
                data = output.get("data") or {}
                plain = data.get("text/plain")
                if plain is not None:
                    chunks.append("".join(plain) if isinstance(plain, list) else str(plain))
    return "\n".join(chunks)


def check_notebook_no_absolute_host_paths(nb: dict) -> list[str]:
    blob = notebook_executed_text(nb)
    return [
        f"output notebook chứa đường dẫn host khớp {pattern.pattern!r}"
        for pattern in _HOST_ABS_PATH_PATTERNS
        if pattern.search(blob)
    ]


def provenance_pdf_sha256(md_text: str) -> str | None:
    match = _PDF_HASH_RE.search(md_text)
    return match.group(1).lower() if match else None


def check_papi_pdf_provenance(provenance_path: Path = PROVENANCE, pdf_path: Path = PAPI_PDF) -> list[str]:
    violations: list[str] = []
    if not provenance_path.is_file():
        violations.append(f"thiếu {provenance_path.relative_to(ROOT)}")
        return violations
    if not pdf_path.is_file():
        violations.append(f"thiếu {pdf_path.relative_to(ROOT)}")
        return violations

    text = provenance_path.read_text(encoding="utf-8")
    if "PAPI_2024_REPORT_VIE_final.pdf" not in text:
        violations.append("PROVENANCE.md không liệt kê PAPI_2024_REPORT_VIE_final.pdf")

    listed = provenance_pdf_sha256(text)
    if listed is None:
        violations.append("PROVENANCE.md không ghi SHA-256 của PAPI_2024_REPORT_VIE_final.pdf")
        return violations

    actual = _sha256_file(pdf_path)
    if listed != actual:
        violations.append(f"SHA-256 trong PROVENANCE ({listed}) khác file thực ({actual})")
    return violations


@pytest.fixture(scope="module")
def submission_notebook() -> dict:
    assert SUBMISSION_NB.is_file(), "thiếu notebooks/Nhom15_STING_PAPI.ipynb"
    return json.loads(SUBMISSION_NB.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def extended_notebook() -> dict:
    return json.loads(EXTENDED_NB.read_text(encoding="utf-8"))


def test_unified_pptx_has_no_notes_and_matches_evidence(slide_evidence):
    assert SUBMISSION_PPTX.is_file(), "thiếu slides/Nhom15_STING_PAPI.pptx"
    presentation = Presentation(str(SUBMISSION_PPTX))
    violations = check_pptx_submission(presentation)
    assert not violations, "\n".join(violations)
    assert all(
        shape.name not in {"page", "source"}
        for slide in presentation.slides
        for shape in slide.shapes
    )

    def slide_text(slide):
        parts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                parts.append(shape.text)
            if shape.has_table:
                parts.extend(cell.text for row in shape.table.rows for cell in row.cells)
        return "\n".join(parts).strip()

    visible = [slide_text(slide) for slide in presentation.slides]
    # Line breaks inside editable cells are layout choices, not missing evidence.
    full_text = " ".join("\n".join(visible).split())
    for required in (
        "Phân cụm dựa trên lưới STING",
        "ARI = 0,950",
        "869/869 điểm giữ nguyên ô STING",
        "631 điểm",
        "48 / 61",
        "bảng mô tả 63 tỉnh",
        "Ngoài vùng dày, phía điểm cao",
        "Ngoài vùng dày, điểm 6.1 thấp",
        "Thiếu dữ liệu 2024",
        "1,787",
        "1,8791",
        "Lạng Sơn",
        "(13, 9)",
        "(12, 10)",
        "Wei Wang, Jiong Yang & Richard R. Muntz (VLDB 1997)",
    ):
        assert required in full_text, f"Thiếu nội dung slide: {required}"
    assert "Nhiễu¹" not in full_text
    assert "(kèm Bạc Liêu, Huế" not in full_text
    assert "bứt phá vượt chuẩn" not in full_text.lower()
    for required in ("Trong vùng dày", "76,2%", "12,7%", "7,9%", "3,2%", "2,235", "1,787"):
        assert required in visible[5], f"Slide 6 thiếu thống kê hoặc nhận xét: {required}"
    assert all(term in slide_evidence[2] for term in ("109 ô 0→NaN", "0,015"))
    assert all(term in visible[1] for term in ("808 điểm", "61 tỉnh", "19,6%", "24,6%"))
    assert all(term in visible[3] for term in ("từ 5 lên 6", "56 còn 47", "từ 3 còn 2"))
    assert all(term in visible[5] for term in ("Đồng Nai (11, 6)", "Quảng Ninh (14, 9)"))
    assert all(term in visible[6] for term in ("0,0738", "0,0488", "12 ≥ 5"))
    assert "Nhận xét" in slide_evidence[6]
    assert all(term in visible[7] for term in ("59 tỉnh", "4/7", "+0,120", "+0,051", "Cả hai tăng"))
    regression_notes = slide_evidence[8]
    assert all(term in regression_notes for term in ("0,524", "74,6%", "0,0736", "0,0641", "0 / 11", "AUC 0,816", "Hồi cứu thăm dò", "0,2732", "Conformal 90%", "94,9%", "4/28"))
    assert all(term in visible[8] for term in ("Quantile", "CLIQUE", "49,0%"))
    assert all(term in slide_evidence[10] for term in ("Year-FE CR1", "0,7007"))
    assert all(term in visible[9] for term in ("16 vị trí", "60/61", "Đồng Nai", "8/16", "Đổi trạng thái"))
    inference_notes = slide_evidence[10]
    assert all(term in inference_notes for term in ("0,0156", "0,047", "0,094", "117 BH-FDR", "0,7930"))
    assert all(
        term in visible[2]
        for term in ("Wang, Yang & Muntz", "56 ô dày", "chung cạnh", "5 điểm lịch sử")
    )
    grid, = [sh.table for sh in presentation.slides[2].shapes if sh.name == "reference-grid"]
    counts = np.array([[int(cell.text or 0) for cell in row.cells] for row in grid.rows])
    raw = pd.read_csv(ROOT / "data/processed/papi_panel_v1_LOCKED.csv")
    values = raw.loc[raw.year <= 2023, ["sd_4_2", "sd_6_1"]].dropna()
    expected = np.histogram2d(*values.to_numpy().T, bins=16)[0].T[::-1]
    np.testing.assert_array_equal(counts, expected)
    assert counts.sum() == 808 and (counts >= 5).sum() == 56
    algorithm_notes = slide_evidence[3]
    assert all(term in algorithm_notes for term in ("expm1", "bounds_max_", "QuantileSTING"))
    assert all(term in algorithm_notes for term in (
        "https://www.vldb.org/conf/1997/P186.PDF", "0,6321205588285577", "103/121", "106/121", "0,6811",
    ))
    assert all(
        term in visible[4]
        for term in ("Agglomerative Ward", "GMM full", "0,874", "0,707", "869/869")
    )
    notes5 = slide_evidence[5]
    assert len(visible[4].split()) < 135
    assert all(term in visible[4] for term in ("0,366", "0,457", "631 điểm", "200 lần"))
    assert all(term not in visible[4] for term in ("Ablation", "Hiệu năng", "0,361"))
    for term in ("Đánh giá sau phân cụm", "0,361", "0,445", "0,218", "0,647", "0,457",
                 "Ablation", "Hiệu năng", "50/61", "DB [9]", "CH [10]"):
        assert term in notes5, f"Ghi chú slide 5 thiếu {term}"
    notes11 = slide_evidence[11]
    assert all(term in notes11 for term in ("1,9010", "1,8791", "1,8572", "1,8353", "9/48", "3/48"))
    assert all(
        term in visible[10]
        for term in (
            "Thống kê 4.2 và 6.1 theo nhóm tỉnh", "61/63 tỉnh", "1,8791", "7/48 tỉnh (14,6%)", "5/13 tỉnh (38,5%)",
        )
    )
    zone_table, = [shape.table for shape in presentation.slides[10].shapes if shape.has_table]
    assert [[c.text for c in row.cells] for row in zone_table.rows] == [
        ["Nhóm tỉnh", "Số tỉnh", "Trung vị 4.2", "Trung vị 6.1", "Q1–Q3 của 6.1"],
        ["Cụm 2", "48", "2,032", "1,963", "1,923–2,011"],
        ["Ngoài vùng dày", "13", "2,177", "1,889", "1,807–2,002"],
    ]
    assert "khách hàng" not in full_text.lower()
    assert THANK_YOU in visible[-1]
    assert "kết luận" in visible[-1].lower()

    # Core evidence must remain editable, with data embedded in both charts.
    tables = [shape.table for slide in presentation.slides for shape in slide.shapes if shape.has_table]
    charts = [shape.chart for slide in presentation.slides for shape in slide.shapes if shape.has_chart]
    assert len(tables) >= 12, "Các bảng bằng chứng phải là bảng PowerPoint có thể chỉnh sửa"
    assert len(charts) == 2
    assert all(chart.part.chart_workbook.xlsx_part is not None for chart in charts)

    with zipfile.ZipFile(SUBMISSION_PPTX, "r") as pptx_zip:
        names = pptx_zip.namelist()
        referenced: set[str] = set()
        for rel_name in names:
            if not rel_name.endswith(".rels"):
                continue
            rels_dir = posixpath.dirname(rel_name)
            owner_dir = posixpath.dirname(rels_dir) if posixpath.basename(rels_dir) == "_rels" else rels_dir
            for rel_el in ET.fromstring(pptx_zip.read(rel_name)):
                if rel_el.attrib.get("TargetMode") == "External":
                    continue
                target = rel_el.attrib.get("Target", "")
                if target:
                    resolved = (
                        target.lstrip("/")
                        if target.startswith("/")
                        else posixpath.normpath(posixpath.join(owner_dir, target))
                    )
                    referenced.add(resolved)
        orphan_media = [n for n in names if n.startswith("ppt/media/") and n not in referenced]
        assert not orphan_media, f"Tệp ảnh mồ côi trong slide PPTX: {orphan_media}"

    notes = "\n".join(slide_evidence.values())
    assert "khách hàng" not in notes.lower()
    assert "github.com/jasontm17/" not in notes.casefold()
    for name in ("Nhom15_BaoCao_STING_PAPI.docx", "Nhom15_STING_PAPI.ipynb", "Nhom15_TienXuLy_PAPI.ipynb"):
        assert name in notes


def test_unified_notebook_root_skips_incomplete_loose_folder(submission_notebook, tmp_path, monkeypatch):
    root = tmp_path / "Đồ án PAPI"
    loose = root / "submissions/Nhom15_STING_PAPI"
    for relative in (
        "src/sting.py",
        "src/preprocessing.py",
        "scripts/common/midterm_clustering.py",
        "data/processed/papi_panel_63_2011_2024.csv",
        "models/predict_config.json",
        "submissions/Nhom15_STING_PAPI/src/sting.py",
    ):
        marker = root / relative
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()

    monkeypatch.chdir(loose)
    for env_key in ("STING_REPO_ROOT", "SUBMISSION_DEMO_NB_PATH", "JPY_STARTUP_PATH"):
        monkeypatch.delenv(env_key, raising=False)
    setup = next(cell for cell in submission_notebook["cells"] if cell["cell_type"] == "code")
    finder = _cell_source_text(setup).split("ROOT = _find_project_root()", 1)[0]
    namespace = {}
    exec(finder, namespace)
    assert namespace["_find_project_root"]() == root


def test_submission_notebook_cells(submission_notebook: dict, extended_notebook: dict):
    preproc_nb = json.loads((ROOT / "notebooks" / "Nhom15_TienXuLy_PAPI.ipynb").read_text(encoding="utf-8"))
    notebooks = {
        SUBMISSION_NB.name: submission_notebook,
        EXTENDED_NB.name: extended_notebook,
        "Nhom15_TienXuLy_PAPI.ipynb": preproc_nb,
    }
    for nb_label, nb_doc in notebooks.items():
        violations = check_notebook_cells(nb_doc)
        assert not violations, f"{nb_label}: " + "\n".join(violations)
        cells = nb_doc.get("cells", [])
        consecutive_code = [
            idx
            for idx, (prev_c, curr_c) in enumerate(zip(cells, cells[1:]), start=1)
            if prev_c.get("cell_type") == "code" and curr_c.get("cell_type") == "code"
        ]
        assert not consecutive_code, f"{nb_label} còn code cell liền kề tại vị trí {consecutive_code}"
        md_text = notebook_markdown_text(nb_doc)
        assert "github.com/jasontm17/" not in md_text.casefold(), nb_label
        for token in ("Wang, Yang & Muntz", "https://www.vldb.org/conf/1997/P186.PDF", "$$"):
            assert token in md_text, f"{nb_label} thiếu {token}"
        assert "khách hàng" not in md_text.casefold(), nb_label
        assert "khách hàng" not in notebook_executed_text(nb_doc).casefold(), nb_label
        codes = [c for c in cells if c.get("cell_type") == "code"]
        for cell in codes:
            heading = _cell_source_text(cell).splitlines()[0]
            assert re.fullmatch(r"# \[(?:Khởi tạo|(?:Phần|Mục) [\d.a-z]+)\] .+", heading), (nb_label, heading)
        late_imports = [
            (idx, ast.unparse(node))
            for idx, cell in enumerate(codes[1:], 2)
            for node in ast.walk(ast.parse(_cell_source_text(cell)))
            if isinstance(node, (ast.Import, ast.ImportFrom))
        ]
        assert not late_imports, f"{nb_label} còn import nằm ngoài Cell #01: {late_imports}"


def test_submission_notebook_no_absolute_host_paths(submission_notebook: dict, extended_notebook: dict):
    for notebook in (submission_notebook, extended_notebook):
        violations = check_notebook_no_absolute_host_paths(notebook)
        assert not violations, "\n".join(violations)


def test_submission_notebook_sections_and_key_numbers(submission_notebook: dict, extended_notebook: dict):
    md_text = notebook_markdown_text(submission_notebook)
    code_cells = [c for c in submission_notebook.get("cells", []) if c.get("cell_type") == "code"]
    for section in (
        "Phần 1. Lý thuyết STING",
        "Phần 2. Dữ liệu PAPI",
        "Phần 3. Phân cụm STING trên PAPI",
        "3.3 Đánh giá sau phân cụm: chỉ số trong và chỉ số ngoài",
        "3.4 Hiệu năng tính toán của STING, K-Means và DBSCAN",
        "Phần 4. STING theo từng năm",
        "Phần 5. Thống kê trên 63 tỉnh năm 2024",
        "Phần 6. Thí nghiệm dự báo 2024",
        "Phần 7. Kết luận tổng hợp",
    ):
        assert section in md_text, f"Thiếu mục {section}"
    assert len(code_cells) == 31
    assert f"]({EXTENDED_NB.name})" in md_text
    extended_md = notebook_markdown_text(extended_notebook)
    assert not re.search(r"phụ lục|phuluc", md_text + extended_md, re.IGNORECASE)
    # Tài liệu nộp không nhắc tới slide hay bài giảng của học phần.
    preprocessing_md = notebook_markdown_text(json.loads(PREPROCESSING_NB.read_bytes()))
    assert not re.search(r"bài giảng|slide|thầy", md_text + extended_md + preprocessing_md, re.IGNORECASE)
    assert f"]({SUBMISSION_NB.name})" in extended_md
    assert extended_md.startswith("# Phân tích mở rộng STING–PAPI")
    assert "## 2. Nhãn STING năm 2024 và đối chiếu dự báo" in extended_md
    assert re.findall(r"^## ([1-9])\.", extended_md, re.MULTILINE) == list("123456789")
    extended_code = [c for c in extended_notebook["cells"] if c["cell_type"] == "code"]
    assert len(extended_code) == 17
    for heading in (
        "## 10. Từng thành phần của STING góp phần thế nào?",
        "## 11. Quy trình thí nghiệm và các loại đánh giá",
        "## 12. Giải phẫu lưới STING: ô thống kê, tầng lưới và độ tin cậy truy vấn",
    ):
        assert heading in extended_md
    for calculation in ("KMeans(", "DBSCAN(", "build_stakeholder_tables", "PREPROCESSING_PIPELINE"):
        assert any(calculation in _cell_source_text(c) for c in code_cells)

    output = notebook_executed_text(submission_notebook)
    for expected in (
        "2 cụm, mỗi cụm 7 điểm. 1 điểm nhiễu.",
        f"ARI = {EXPECTED_ARI_STR}",
        "869 quan sát đủ hai chỉ tiêu",
        "56 ô dày tạo thành 3 vùng liên thông.",
        "Nhiễu: 171/869 quan sát (19.7%).",
        "STING: 869/869 điểm cùng chỉ số ô, 869/869 nhãn trùng.",
        "K-means k=2: 68/869 điểm đổi nhóm sau ghép tên cụm.",
        "Phú Thọ, Đà Nẵng, Bình Định, Ninh Thuận, Vĩnh Long",
    ):
        assert expected in output

    stats_markdown = "\n".join(
        "".join(item.get("data", {}).get("text/markdown", ""))
        for c in code_cells if "papi-2024-statistics" in c.get("metadata", {}).get("tags", [])
        for item in c["outputs"]
    )
    core_table = stats_markdown.split("**Bảng 5.4.**", 1)[1].split("**Bảng 5.5.**", 1)[0]
    rows = [line.split("|")[1].strip() for line in core_table.splitlines() if line.startswith("|")][2:]
    assert rows == ["TP. Hồ Chí Minh", "Đồng Nai", "Lâm Đồng", "Bình Phước", "Hải Phòng", "Điện Biên", "Trà Vinh"]
    assert "Tỷ lệ kịch bản ngoài vùng dày" not in stats_markdown
    forecast_cell = next(c for c in code_cells if _cell_source_text(c).startswith("# [Phần 6.1]"))
    forecast_markdown = "\n".join(
        "".join(item.get("data", {}).get("text/markdown", "")) for item in forecast_cell["outputs"]
    )
    assert "**Bảng 6.3.**" in forecast_markdown
    assert f"]({SUBMISSION_NB.name}#thong-ke-sting-2024)" in extended_md


def _cell_markdown_outputs(cell: dict) -> str:
    return "\n".join(
        "".join(output.get("data", {}).get("text/markdown", ())) for output in cell.get("outputs", ())
    )


def _code_cell_starting(notebook: dict, prefix: str) -> dict:
    return next(
        cell for cell in notebook["cells"]
        if cell["cell_type"] == "code" and _cell_source_text(cell).startswith(prefix)
    )


def _captioned_table(cell: dict, label: str) -> list[list[str]]:
    """Các hàng dữ liệu của bảng markdown có chú giải ``label`` trong output của một ô."""
    after_caption = _cell_markdown_outputs(cell).split(f"**{label}.**", 1)[1].split("**Bảng", 1)[0]
    lines = [line for line in after_caption.splitlines() if line.startswith("|")]
    return [[value.strip() for value in line.strip().strip("|").split("|")] for line in lines[2:]]


def test_notebook_post_clustering_tables_match_saved_results(submission_notebook, extended_notebook):
    metrics = pd.read_csv(ROOT / "results/cluster_evaluation_metrics.csv")
    rows = _captioned_table(_code_cell_starting(submission_notebook, "# [Phần 3.3a]"), "Bảng 3.4")
    expected = [
        [
            row["method"], str(int(row["n_clusters"])), str(int(row["n_noise"])), f"{row['wcss']:.1f}",
            f"{row['silhouette']:.3f}", f"{row['davies_bouldin']:.3f}", f"{row['calinski_harabasz']:.1f}",
            f"{row['ari_vs_sting']:.3f}", f"{row['nmi_vs_sting']:.3f}",
        ]
        for _, row in metrics.iterrows()
    ]
    assert rows == expected

    def dotted(value: int) -> str:
        return f"{int(value):,}".replace(",", ".")

    pair_cell = _code_cell_starting(submission_notebook, "# [Phần 3.3b]")
    indexed = metrics.set_index("method")
    expected = []
    for name in ("K-Means k=2", "K-Means k=5", "DBSCAN eps=0.2"):
        row = indexed.loc[name]
        expected.append([
            name, dotted(row["pairs_together"]), dotted(row["pairs_apart"]), dotted(row["pairs_disagree"]),
            f"{row['rand_index']:.3f}", f"{row['expected_rand_index']:.3f}", f"{row['ari_vs_sting']:.3f}",
        ])
    expected.append(["STING trên 240 điểm Gaussian", "13.578", "14.391", "711", "0.975", "0.500", "0.950"])
    assert _captioned_table(pair_cell, "Bảng 3.6") == expected
    # Ví dụ bảy điểm của lưới 3×3: chỉ hai cặp cùng nhóm trái là không đồng ý.
    toy = _captioned_table(pair_cell, "Bảng 3.5")
    assert len(toy) == 21
    assert [row[0] for row in toy if row[3] == "Không"] == ["1–3", "2–3"]

    # Bảng chéo nhãn (STING, DBSCAN) đã lưu phải khớp với hai số được in ra sau khi đếm lại.
    crosstab = pd.read_csv(ROOT / "results/cluster_label_crosstab.csv")
    dbscan = crosstab.loc[crosstab["method"].eq("DBSCAN eps=0.2")]
    sting_row = indexed.loc["STING (đóng băng)"]
    shared_noise = int(dbscan.loc[dbscan["sting_label"].eq(-1) & dbscan["label"].eq(-1), "n"].sum())
    big_kept = int(dbscan.loc[dbscan["sting_label"] >= 0, "n"].max())
    big_size = max(ast.literal_eval(sting_row["cluster_sizes"]))
    output = notebook_executed_text(submission_notebook)
    assert (
        f"{shared_noise} trong {int(sting_row['n_noise'])} điểm ngoài vùng dày của STING cũng là nhiễu của DBSCAN. "
        f"{big_kept} trong {big_size} điểm của cụm lớn nhất của STING nằm chung một cụm của DBSCAN."
    ) in output

    silhouette = pd.read_csv(ROOT / "results/cluster_silhouette_by_cluster.csv")
    silhouette = silhouette.loc[silhouette["method"].isin(["STING (đóng băng)", "K-Means k=2"])]
    expected = [
        [
            row["method"], str(int(row["cluster"])), str(int(row["n"])), f"{row['mean']:.3f}",
            f"{row['min']:.3f}", f"{row['max']:.3f}", str(int(row["n_negative"])),
        ]
        for _, row in silhouette.iterrows()
    ]
    assert _captioned_table(_code_cell_starting(submission_notebook, "# [Phần 3.3c]"), "Bảng 3.7") == expected

    # Ví dụ bảy điểm trên trục số: tính lại a(i), b(i) trực tiếp từ định nghĩa.
    values, labels = np.array([1, 2, 4, 8, 10, 20, 22], dtype=float), np.array([0, 0, 0, 1, 1, 2, 2])
    expected = []
    for position, (value, cluster) in enumerate(zip(values, labels, strict=True)):
        same = [other for other in range(len(values)) if other != position and labels[other] == cluster]
        a_i = float(np.abs(values[same] - value).mean())
        b_i = min(float(np.abs(values[labels == other] - value).mean()) for other in range(3) if other != cluster)
        expected.append([
            str(int(value)), str(int(cluster)), f"{a_i:.3f}", f"{b_i:.3f}", f"{(b_i - a_i) / max(a_i, b_i):.3f}",
        ])
    assert _captioned_table(_code_cell_starting(submission_notebook, "# [Phần 3.3d]"), "Bảng 3.8") == expected
    # Ví dụ sáu điểm thuộc ba nhóm A, A, A, B, B, C: RI, RI kỳ vọng và ARI tính theo phân số rồi làm tròn.
    expected_ri, expected_e, expected_ari = Fraction(11, 15), Fraction(137, 225), Fraction(7, 22)
    assert (expected_ri - expected_e) / (1 - expected_e) == expected_ari
    assert (
        f"Sáu điểm: 2 cặp cùng nhóm cùng cụm, 9 cặp khác nhóm khác cụm, 4 cặp không đồng ý. "
        f"RI = 11/15 = {float(expected_ri):.3f}, RI kỳ vọng = 137/225 = {float(expected_e):.3f}, "
        f"ARI = 7/22 = {float(expected_ari):.3f}."
    ) in notebook_executed_text(submission_notebook)

    efficiency_cell = _code_cell_starting(submission_notebook, "# [Phần 3.4b]")
    efficiency = pd.read_csv(ROOT / "results/sting_efficiency.csv")
    totals = (
        efficiency.loc[efficiency["step"].str.startswith("Tổng")]
        .pivot(index="n", columns="algorithm", values="seconds_median") * 1000
    )
    expected = [
        [str(int(size))] + [
            "không đo" if pd.isna(row[name]) else f"{row[name]:.1f}" for name in ("STING", "K-Means k=3", "DBSCAN")
        ]
        for size, row in totals.iterrows()
    ]
    assert _captioned_table(efficiency_cell, "Bảng 3.9") == expected

    query = pd.read_csv(ROOT / "results/sting_query_benchmark.csv")
    assert (query["count"] == query["scanned_count"]).all()
    core = (
        query.loc[query["box"].eq("4 × 4 ô ở tâm")]
        .pivot(index="n", columns="method", values="seconds") * 1000
    )
    expected = []
    for size, row in core.iterrows():
        scan, cells = row["Quét từng điểm"], row["Quét ô (query_rect)"]
        expected.append([
            str(int(size)), f"{scan:.3f}", f"{cells:.3f}", f"{row['Từ trên xuống (query_top_down)']:.3f}",
            # Tỉ lệ tính từ số mili giây đầy đủ (không làm tròn trước khi chia), khớp báo cáo.
            "Đọc thống kê ô" if scan > cells else "Quét từng điểm", f"{max(scan / cells, cells / scan):.1f}",
        ])
    efficiency_cell = _code_cell_starting(submission_notebook, "# [Phần 3.4c]")
    assert _captioned_table(efficiency_cell, "Bảng 3.10") == expected

    ablation = pd.read_csv(ROOT / "results/sting_ablation.csv")
    expected = [
        [
            row["component"], row["option"], str(int(row["n_clusters"])), str(int(row["n_dense_cells"])),
            f"{row['noise_ratio']:.1%}", f"{row['ari_vs_full']:.3f}", str(int(row["train_status_changed"])),
            str(int(row["holdout_in_cluster"])), str(int(row["holdout_status_kept"])),
        ]
        for _, row in ablation.iterrows()
    ]
    assert _captioned_table(_code_cell_starting(extended_notebook, "# [Mục 10]"), "Bảng 10.1") == expected
    extended_md = notebook_markdown_text(extended_notebook)
    for step in (
        "1. Xác định mục đích", "2. Liệt kê mục đích", "3. Tìm phương pháp đối chứng",
        "4. Chia dữ liệu", "5. Chạy thí nghiệm", "6. Thảo luận",
    ):
        assert f"| {step} |" in extended_md
    for kind in ("Ablation", "Đánh giá kết quả", "Hiệu năng tính toán", "Khả năng diễn giải", "Độ bền"):
        assert f"| {kind} |" in extended_md


def test_extended_grid_anatomy_tables_match_saved_results(extended_notebook):
    anatomy = pd.read_csv(ROOT / "results/sting_grid_anatomy.csv")
    cell = _code_cell_starting(extended_notebook, "# [Mục 12]")
    levels = anatomy.loc[anatomy["section"].eq("level_stats")]
    expected = [
        [
            str(int(row["level"])), str(int(row["side"])), str(int(row["cells_with_points"])),
            str(int(row["dense_cells"])), str(int(row["points_in_dense"])),
            str(int(row["points_in_sparse"])), str(int(row["empty_cells"])),
        ]
        for _, row in levels.iterrows()
    ]
    assert _captioned_table(cell, "Bảng 12.1") == expected

    examples = anatomy.loc[anatomy["section"].eq("cell_example")]
    float_columns = [
        "mean_4.2", "std_4.2", "min_4.2", "max_4.2", "mean_6.1", "std_6.1", "min_6.1", "max_6.1",
    ]
    expected = [
        [row["pick"], str(int(row["index_0"])), str(int(row["index_1"])), str(int(row["count"]))]
        + [f"{row[column]:.3f}" for column in float_columns]
        for _, row in examples.iterrows()
    ]
    assert _captioned_table(cell, "Bảng 12.2") == expected

    trade = anatomy.loc[anatomy["section"].eq("confidence_tradeoff")]
    expected = [
        [
            # tabulate bỏ đuôi .0 của số tròn: 1.0 in thành "1".
            row["box"], f"{row['confidence']:g}", str(int(row["returned_count"])), str(int(row["exact_count"])),
            str(int(row["visited_cells"])), str(int(row["pruned_cells"])), str(int(row["leaf_cells_matched"])),
            str(bool(row["exact_match"])),
        ]
        for _, row in trade.iterrows()
    ]
    assert _captioned_table(cell, "Bảng 12.3") == expected

    growth = anatomy.loc[anatomy["section"].eq("growth_order")]
    expected = [
        [
            row["algorithm"], str(int(row["n_sizes"])), f"{row['slope']:.3f}", f"{row['r2']:.3f}",
            f"{row['slope_tail']:.3f}",
        ]
        for _, row in growth.iterrows()
    ]
    assert _captioned_table(cell, "Bảng 12.4") == expected
    cell = _code_cell_starting(extended_notebook, "# [Mục 12b]")

    merge = anatomy.loc[anatomy["section"].eq("merge_invariants")]
    expected = [
        [
            str(int(row["level"])), str(int(row["parents_checked"])), str(int(row["max_count_diff"])),
            f"{row['max_mean_diff']:.2e}", f"{row['max_std_diff']:.2e}",
        ]
        for _, row in merge.iterrows()
    ]
    assert _captioned_table(cell, "Bảng 12.5") == expected

    recall = anatomy.loc[anatomy["section"].eq("pruning_recall")]
    expected = [
        [
            f"{row['confidence']:g}", str(int(row["n_boxes"])), f"{row['mean_recall']:.3f}",
            f"{row['min_recall']:.3f}", f"{row['mean_share_of_conf1']:.3f}", f"{row['mean_visited']:.1f}",
        ]
        for _, row in recall.iterrows()
    ]
    assert _captioned_table(cell, "Bảng 12.6") == expected

    steps = anatomy.loc[anatomy["section"].eq("step_growth")]
    expected = [
        [row["step"], str(int(row["n_sizes"])), f"{row['slope']:.3f}", f"{row['slope_tail']:.3f}"]
        for _, row in steps.iterrows()
    ]
    assert _captioned_table(cell, "Bảng 12.7") == expected

    # Số dẫn trong đoạn đọc bảng phải đúng số đã lưu: ô thăm vùng thưa và hộp lệch nửa ô.
    sparse = trade.loc[trade["box"].eq("Vùng thưa lệch ô (0,5–2,5)")]
    shifted = trade.loc[trade["box"].eq("Hộp lệch nửa ô ở tâm")].iloc[0]
    output = notebook_executed_text(extended_notebook)
    assert f"chỉ thăm {int(sparse['visited_cells'].iloc[0])} ô" in output
    assert f"phải thăm {int(sparse['visited_cells'].iloc[-1])} ô" in output
    assert f"trả {int(shifted['returned_count'])}/{int(shifted['exact_count'])} điểm" in output


def test_report_notebook_references_match_split_files(submission_notebook, extended_notebook):
    report = Document(REPORT_DOCX)
    report_text = "\n".join(p.text for p in report.paragraphs)
    reproduction = _report_section_text(report, "7.2")
    notebooks = {
        SUBMISSION_NB.name: submission_notebook,
        EXTENDED_NB.name: extended_notebook,
        "Nhom15_TienXuLy_PAPI.ipynb": json.loads(
            (ROOT / "notebooks/Nhom15_TienXuLy_PAPI.ipynb").read_text(encoding="utf-8")
        ),
    }
    for name, notebook in notebooks.items():
        count = sum(cell["cell_type"] == "code" for cell in notebook["cells"])
        assert f"{name} ({count} ô mã)" in reproduction
    assert not re.search(r"notebook phụ lục|phuluc", report_text, re.IGNORECASE)
    assert not re.search(r"\b\d{2}/25\b", report_text)
    assert "nguồn dự án" not in report_text.casefold()
    shift_cell = next(
        cell for cell in extended_notebook["cells"]
        if cell["cell_type"] == "code" and _cell_source_text(cell).startswith("# [Mục 9.1]")
    )
    assert any(
        "".join(output.get("data", {}).get("text/markdown", "")).startswith("**Bảng 9.1.** Độ nhạy")
        for output in shift_cell["outputs"]
    )


def test_notebooks_contain_zscore_stakeholder_and_reference_grid_figures(submission_notebook, extended_notebook):
    cells = submission_notebook["cells"]
    z_cell = next(c for c in cells if "papi-zscore-comparison" in c.get("metadata", {}).get("tags", []))
    png_z = next(out["data"]["image/png"] for out in z_cell["outputs"] if "image/png" in out.get("data", {}))
    assert b64decode("".join(png_z)) == (ROOT / "results/figs/papi_zscore_comparison.png").read_bytes()

    stake_cell = next(c for c in cells if "results/figs/stakeholder_quadrants_2024.png" in _cell_source_text(c))
    png_s = next(out["data"]["image/png"] for out in stake_cell["outputs"] if "image/png" in out.get("data", {}))
    assert b64decode("".join(png_s)) == (ROOT / "results/figs/stakeholder_quadrants_2024.png").read_bytes()

    for notebook_cells, filename in (
        (cells, "predict_2024.png"),
        (extended_notebook["cells"], "sting_2d_deep_dive.png"),
    ):
        figure_cell = next(c for c in notebook_cells if filename in _cell_source_text(c))
        image_outputs = [
            b64decode("".join(out["data"]["image/png"]))
            for out in figure_cell["outputs"]
            if "image/png" in out.get("data", {})
        ]
        assert (ROOT / "results/figs" / filename).read_bytes() in image_outputs


def test_unified_slide_rejects_changed_panel_without_overwriting_reviewed_output(tmp_path):
    panel_path = Path("data/processed/papi_panel_63_2011_2024.csv")
    slide_builder = Path("scripts/deliverables/build_slides.py")
    copy_dirs = (
        "src", "scripts/common", "scripts/analysis", "scripts/supervised",
        "scripts/data", "scripts/deliverables", "data/processed", "models", "results",
        "reports",
    )
    for rel_dir in copy_dirs:
        shutil.copytree(ROOT / rel_dir, tmp_path / rel_dir)
    shutil.copy2(ROOT / "app.py", tmp_path / "app.py")
    panel = pd.read_csv(tmp_path / panel_path)
    year = panel.year.eq(2024)
    features = ["sd_4_2", "sd_6_1"]
    panel.loc[year & panel.province_vi.eq("Quảng Ninh"), features] = (
        panel.loc[year & panel.province_vi.eq("Lạng Sơn"), features].to_numpy()
    )
    panel.to_csv(tmp_path / panel_path, index=False)
    reviewed = tmp_path / "slides/Nhom15_STING_PAPI.pptx"
    reviewed.parent.mkdir()
    reviewed.write_bytes(b"previous reviewed presentation")
    completed = subprocess.run(
        [sys.executable, str(slide_builder)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert completed.returncode != 0
    assert "Dữ liệu slide đã thay đổi" in completed.stderr
    assert reviewed.read_bytes() == b"previous reviewed presentation"


def test_papi_pdf_provenance_chain():
    violations = check_papi_pdf_provenance()
    assert not violations, "\n".join(violations)


def test_gate_detects_extra_slide_in_memory():
    presentation = Presentation(str(SUBMISSION_PPTX))
    layout_index = 6 if len(presentation.slide_layouts) > 6 else 0
    presentation.slides.add_slide(presentation.slide_layouts[layout_index])
    assert len(presentation.slides) == SLIDE_COUNT + 1
    violations = check_pptx_submission(presentation)
    assert any(f"cần đúng {SLIDE_COUNT}" in message for message in violations)


def test_gate_rejects_missing_thanks_on_conclusion_slide():
    presentation = Presentation(str(SUBMISSION_PPTX))
    text_box = next(
        shape for shape in presentation.slides[-1].shapes
        if shape.has_text_frame and THANK_YOU in shape.text
    )
    text_box.text = text_box.text.replace(THANK_YOU, "")
    assert "slide kết luận thiếu lời cảm ơn" in check_pptx_submission(presentation)


def test_gate_detects_error_output_in_memory(submission_notebook: dict):
    mutant = copy.deepcopy(submission_notebook)
    for cell in mutant.get("cells", []):
        if cell.get("cell_type") == "code":
            cell.setdefault("outputs", []).append(
                {
                    "output_type": "error",
                    "ename": "SyntheticError",
                    "evalue": "cố ý",
                    "traceback": ["SyntheticError: cố ý"],
                }
            )
            break
    violations = check_notebook_cells(mutant)
    assert any("output_type=error" in message for message in violations)


def test_gate_detects_missing_output_in_memory(submission_notebook: dict):
    mutant = copy.deepcopy(submission_notebook)
    for cell in mutant.get("cells", []):
        if cell.get("cell_type") == "code":
            cell["outputs"] = []
            break
    violations = check_notebook_cells(mutant)
    assert any("không có output" in message for message in violations)


def test_excel_workbook_has_35_sheets_and_rigor_toc():
    import openpyxl

    wb = openpyxl.load_workbook(ROOT / "results/KetQua_STING_PAPI.xlsx")
    try:
        assert len(wb.sheetnames) == 35
        assert "Kiểm toán chuẩn mực Exp A-E" in wb.sheetnames
        assert "Phân tích sâu 2D (4.2×6.1)" in wb.sheetnames
        ws_toc = wb["Mục lục"]
        toc_csvs = [ws_toc.cell(r, 6).value for r in range(6, ws_toc.max_row + 1) if ws_toc.cell(r, 6).value]
        assert "rigor_nested_cv.csv" in toc_csvs
        assert "sting_2d_deep_dive.csv" in toc_csvs
        assert len(toc_csvs) == 34
        # Năm sheet của phần đánh giá sau phân cụm: mỗi sheet có đúng một dòng trong Mục lục,
        # dòng đó liên kết tới ô A2 (tiêu đề) của chính sheet đó, và sheet chứa bảng Excel tên như đã đăng ký.
        for sheet, csv_name, table_name in EVALUATION_SHEETS:
            assert sheet in wb.sheetnames, f"Thiếu sheet {sheet}"
            toc_rows = [r for r in range(6, ws_toc.max_row + 1) if ws_toc.cell(r, 6).value == csv_name]
            assert len(toc_rows) == 1, f"Mục lục phải có đúng một dòng cho {csv_name}, gặp dòng {toc_rows}"
            link = ws_toc.cell(toc_rows[0], 2).value
            assert link == f'=HYPERLINK("#\'{sheet}\'!A2","{sheet}")', f"Liên kết Mục lục dòng {toc_rows[0]} sai: {link}"
            assert wb[sheet]["A2"].value, f"Ô {sheet}!A2 (đích của liên kết Mục lục) trống"
            assert table_name in wb[sheet].tables, f"Sheet {sheet} thiếu bảng {table_name}"
        ws_rig = wb["Kiểm toán chuẩn mực Exp A-E"]
        assert "PapiAcademicRigor" in ws_rig.tables
        sweep_labels = [
            row[2] for row in ws_rig.values if row[0] == "Exp E · sig_z Sweep"
        ]
        assert sweep_labels == [f"significance_z={value}" for value in ("disabled", "1.0", "1.5", "2.0", "2.5", "3.0")]
        ws_2d = wb["Phân tích sâu 2D (4.2×6.1)"]
        assert "PapiSting2DDeep" in ws_2d.tables
    finally:
        wb.close()


def test_excel_evaluation_sheets_mirror_the_saved_csv_files():
    """Năm sheet đánh giá phải có đúng các cột và số dòng của tệp CSV đã lưu, và Mục lục ghi đúng hai số đó."""
    import openpyxl
    from openpyxl.utils import range_boundaries

    wb = openpyxl.load_workbook(ROOT / "results/KetQua_STING_PAPI.xlsx")
    try:
        ws_toc = wb["Mục lục"]
        for sheet, csv_name, table_name in EVALUATION_SHEETS:
            saved = pd.read_csv(ROOT / "results" / csv_name)
            ws = wb[sheet]
            header = [cell.value for cell in ws[5]]
            assert header == list(saved.columns), (
                f"{sheet}: sheet có {len(header)} cột, {csv_name} có {len(saved.columns)} cột"
            )
            first_row, last_row = range_boundaries(ws.tables[table_name].ref)[1::2]
            assert (first_row, last_row - first_row) == (5, len(saved)), (
                f"{sheet}: số dòng dữ liệu của sheet khác số dòng của {csv_name}"
            )
            toc_row, = [r for r in range(6, ws_toc.max_row + 1) if ws_toc.cell(r, 6).value == csv_name]
            assert (ws_toc.cell(toc_row, 4).value, ws_toc.cell(toc_row, 5).value) == (len(saved), len(saved.columns)), (
                f"Mục lục dòng {toc_row} ghi sai số dòng hoặc số cột của {sheet}"
            )
    finally:
        wb.close()


def test_excel_classification_verdicts_match_saved_experiment():
    import openpyxl

    saved = pd.read_csv(ROOT / "results/candidates_classification.csv")
    expected = saved.loc[saved["metric"] == "verdict", ["key", "value"]]
    book = openpyxl.load_workbook(ROOT / "results/KetQua_STING_PAPI.xlsx", read_only=True)
    try:
        rows = book["Thử mô hình phân loại"].iter_rows(min_row=6, values_only=True)
        actual = [(key, value) for _, key, metric, value in rows if metric == "verdict"]
        assert actual == list(expected.itertuples(index=False, name=None))
    finally:
        book.close()


def test_excel_all_sheets_freeze_at_row_6_and_have_valid_toc_links():
    import openpyxl

    excel_errors = ("#REF!", "#NAME?", "#VALUE!", "#DIV/0!", "#NUM!", "#NULL!")
    wb = openpyxl.load_workbook(ROOT / "results/KetQua_STING_PAPI.xlsx")
    try:
        sheet_set = set(wb.sheetnames)
        for name in wb.sheetnames:
            ws = wb[name]
            assert ws.freeze_panes == "A6", f"{name}: freeze_panes={ws.freeze_panes}"
            pane = ws.sheet_view.pane
            assert pane is not None and pane.ySplit == 5 and pane.topLeftCell == "A6", (
                f"{name}: pane={pane}"
            )
            for row in ws.iter_rows(values_only=True):
                for val in row:
                    if isinstance(val, str) and any(tok in val for tok in excel_errors):
                        raise AssertionError(f"Lỗi công thức Excel ở {name}: {val}")
        ws_toc = wb["Mục lục"]
        for row in range(6, ws_toc.max_row + 1):
            formula = ws_toc.cell(row, 2).value
            if isinstance(formula, str) and formula.startswith("=HYPERLINK("):
                match = re.search(r"#([^!\"']+)!", formula) or re.search(r"#'([^']+)'!", formula)
                assert match and match.group(1) in sheet_set, f"TOC link hỏng dòng {row}: {formula}"
    finally:
        wb.close()


def test_excel_fixed_grid_sheet_preserves_the_csv_scores_and_labels():
    import openpyxl

    results = ROOT / "results"
    saved = pd.read_csv(results / "predict_all_years.csv")
    with (results / "KetQua_STING_PAPI.xlsx").open("rb") as workbook:
        wb = openpyxl.load_workbook(workbook, read_only=True)
        try:
            rows = wb["Nhãn trên lưới cố định"].iter_rows(min_row=6, values_only=True)
            for row, source in zip(rows, saved.itertuples(index=False), strict=True):
                assert row[:3] == (source.year, source.province_code, source.province_vi)
                assert row[3:5] == pytest.approx((source.sd_4_2, source.sd_6_1), rel=0, abs=1e-14)
                assert row[5:] == (source.pred_cluster, source.split)
        finally:
            wb.close()


def test_report_cites_all_figures_and_tables_in_prose():
    doc = Document(REPORT_DOCX)
    fig_caps, tbl_caps = 0, 0
    prose_figs, prose_tbls = set(), set()
    ref_nums, cited_refs = set(), set()
    in_refs = False
    first_chapter = next(
        i for i, p in enumerate(doc.paragraphs)
        if p.style.name == "Heading 1" and p.text.startswith("CHƯƠNG 1.")
    )
    for p in doc.paragraphs[first_chapter:]:
        txt = p.text.strip()
        if not txt:
            continue
        if txt == "TÀI LIỆU THAM KHẢO":
            in_refs = True
            continue
        if in_refs:
            m_ref = re.match(r"^\[(\d+)\]\s+", txt)
            if m_ref:
                ref_nums.add(int(m_ref.group(1)))
            continue
        if p.style.name == "Caption":
            fig_caps += bool(re.match(r"^Hình\s+\d+\.", txt))
            tbl_caps += bool(re.match(r"^Bảng\s+\d+\.", txt))
            continue
        for m in re.finditer(r"Hình\s+(\d+)\b(?!\.\d)", txt):
            prose_figs.add(int(m.group(1)))
        for m in re.finditer(r"Bảng\s+(\d+)\b(?!\.\d)", txt):
            prose_tbls.add(int(m.group(1)))
        citation_text = "".join(run.text for run in p.runs if run.font.name != "Consolas")
        for m in re.finditer(r"\[(\d+(?:\s*,\s*\d+)*)\]", citation_text):
            nums = [int(num.strip()) for num in m.group(1).split(",")]
            # Bỏ qua vector kích thước cụm giảm dần/không tăng như [807, 1], [303, 28], [453, 16, 5]
            if len(nums) >= 2 and nums[0] >= nums[1]:
                continue
            cited_refs.update(nums)
    assert fig_caps == 21
    assert tbl_caps == 14
    assert prose_figs == set(range(1, fig_caps + 1)), f"Tham chiếu hình lệch: {sorted(prose_figs)}"
    assert prose_tbls == set(range(1, tbl_caps + 1)), f"Tham chiếu bảng lệch: {sorted(prose_tbls)}"
    assert ref_nums == set(range(1, 19)), f"Tài liệu tham khảo thiếu hoặc lệch: {sorted(ref_nums)}"
    assert ref_nums <= cited_refs, f"Tài liệu tham khảo chưa được trích dẫn: {sorted(ref_nums - cited_refs)}"
    assert cited_refs <= ref_nums, f"Trích dẫn [N] không tồn tại trong Tài liệu tham khảo: {sorted(cited_refs - ref_nums)}"
    # Verify every reference entry renders visible HTTPS DOI/URL links via w:hyperlink.
    ref_paras = [p for p in doc.paragraphs if re.match(r"^\[\d+\]\s+", p.text.strip())]
    assert len(ref_paras) == 18
    for rp in ref_paras:
        links = rp._p.findall(qn("w:hyperlink"))
        assert links, f"Tài liệu tham khảo thiếu w:hyperlink: {rp.text[:60]}"
        for link in links:
            rel_id = link.get(qn("r:id"))
            assert rel_id in doc.part.rels
            assert doc.part.rels[rel_id].target_ref.startswith("https://")
            link_text = "".join(t.text or "" for t in link.findall(f".//{qn('w:t')}"))
            assert link_text.startswith("https://"), f"Liên kết không hiển thị URL rõ ràng: {link_text}"


def test_ieee_order_and_sting_attribution_in_office_files(slide_evidence):
    from scripts.deliverables.academic_references import REFERENCES

    report = Document(REPORT_DOCX)
    order = []
    for paragraph in report.element.body.iter(qn("w:p")):
        text = "".join(node.text or "" for node in paragraph.iter(qn("w:t")))
        if text.startswith("[1] "):
            break
        for number in re.findall(r"\[([1-9]\d*)(?:, pp\. [\d–]+)?\]", text):
            if int(number) not in order:
                order.append(int(number))
    assert order == list(range(1, 19))
    entries = [p for p in report.paragraphs if re.match(r"^\[\d+\] ", p.text)]
    for i, (entry, (title, urls)) in enumerate(zip(entries, REFERENCES, strict=True), 1):
        assert entry.text.startswith(f"[{i}]  " + title.replace("*", ""))
        links = entry._p.findall(qn("w:hyperlink"))
        assert tuple(report.part.rels[link.get(qn("r:id"))].target_ref for link in links) == urls

    deck = Presentation(SUBMISSION_PPTX)
    for number, slide in enumerate(deck.slides, 1):
        notes = slide_evidence[number]
        assert notes.count("Tài liệu tham khảo theo số trong báo cáo") == 1
        visible = " ".join(sh.text for sh in slide.shapes if sh.has_text_frame)
        for index in re.findall(r"\[(\d+)\]", visible):
            assert 1 <= int(index) <= len(entries)
            title, urls = REFERENCES[int(index) - 1]
            assert f"[{index}] " + title.replace("*", "") in notes
            assert all(url in notes for url in urls)
    explanation = " ".join(sh.text for sh in deck.slides[2].shapes if sh.has_text_frame)
    assert all(term in explanation for term in ("Bài gốc [1]", "khoảng tin cậy", "BFS", "Nhóm 15", "5 điểm", "DFS"))
    assert "W. Wang, J. Yang, and R. Muntz" in entries[0].text
    assert "CECODES, RTA, and UNDP" in entries[2].text


def _report_table_rows(report, title):
    captions = [
        p.text for p in report.paragraphs
        if p.style.name == "Caption" and re.match(r"^Bảng \d+\.", p.text)
    ]
    caption, = [caption for caption in captions if caption.split(". ", 1)[1] == title]
    number = int(caption.split()[1].rstrip("."))
    table = report.tables[number + 1]  # The two front-matter tables have no captions.
    return [[cell.text for cell in row.cells] for row in table.rows[1:]]


def _report_section_text(report, number):
    paragraphs = report.paragraphs
    index = next(
        i for i, p in enumerate(paragraphs)
        if p.style.name == "Heading 2" and p.text.startswith(f"{number}. ")
    )
    end = next(
        (i for i in range(index + 1, len(paragraphs)) if paragraphs[i].style.name in ("Heading 1", "Heading 2")),
        len(paragraphs),
    )
    return " ".join(p.text for p in paragraphs[index + 1:end])


def test_report_compares_original_sting_and_explains_correctness_checks():
    report = Document(REPORT_DOCX)
    rows = _report_table_rows(report, "Đối chiếu STING gốc với cài đặt của Nhóm 15")
    comparison = {topic: (original, project) for topic, original, project in rows}
    assert "tổng hợp lên ô cha" in comparison["Dựng lưới"][0]
    assert "mỗi tầng" in comparison["Dựng lưới"][1]
    assert "khoảng tin cậy" in comparison["Chọn ô"][0]
    assert "đủ điểm" in comparison["Chọn ô"][1]
    assert "BFS" in comparison["Ghép vùng"][0]
    assert "DFS" in comparison["Ghép vùng"][1]
    assert "predict()" in comparison["Gán điểm mới"][1]

    paragraphs = report.paragraphs
    headings = {p.text.split(maxsplit=1)[0]: i for i, p in enumerate(paragraphs) if p.style.name == "Heading 2"}
    checks = "\n".join(p.text for p in paragraphs[headings["5.1."]:headings["5.2."]])
    for passage in (
        "đối chiếu số điểm",
        "Điểm đúng cận trên phải vào ô cuối",
        "hai cụm đều có 7 điểm",
        "điểm ngoài miền nhận −1",
        "khớp toàn bộ nhãn đã lưu",
        "đếm đủ 2 khi tắt bước tỉa",
        "ARI đạt 0,950",
    ):
        assert passage in checks


def test_report_counts_match_the_panel_and_2024_assignments():
    report = Document(REPORT_DOCX)
    observed = pd.read_csv(ROOT / "results/papi_observed_grid_2024.csv")
    outside = observed.loc[observed.grid_status.eq("sparse_cell")]
    sparse = outside.loc[outside.reference_count.between(1, 4)]
    empty = outside.loc[outside.reference_count.eq(0)]
    assert len(outside) == len(sparse) + len(empty)
    province, = empty.province_vi
    missing = observed.loc[observed.grid_status.eq("missing_score"), "province_vi"]
    section = _report_section_text(report, "5.3")
    assert f"{observed.cluster.ge(0).sum()} tỉnh" in section and "Cụm 2" in section
    assert f"{len(sparse)} tỉnh" in section and "ô thưa" in section
    assert province in section and "ô rỗng" in section
    assert "thiếu điểm" in section and all(name in section for name in missing)

    panel = pd.read_csv(ROOT / "data/processed/papi_panel_v1_LOCKED.csv")
    complete = panel.dropna(subset=["sd_4_2", "sd_6_1"])
    years = complete.loc[complete.year.isin([2023, 2024])]
    paired = years.groupby("province_code").size().eq(2).sum()
    samples = _report_section_text(report, "3.1")
    for count, unit in (
        (len(panel), r"dòng"),
        (len(complete), r"dòng|quan sát"),
        (complete.year.le(2023).sum(), r"dòng|quan sát"),
        (complete.year.eq(2024).sum(), r"tỉnh"),
        (paired, r"tỉnh"),
    ):
        assert re.search(rf"\b{count} (?:{unit})\b", samples), samples

    labels = pd.read_csv(ROOT / "results/predict_all_years.csv")
    matrix = labels.loc[labels.year.isin([2023, 2024])].pivot(index="province_code", columns="year", values="pred_cluster").dropna()
    counts = pd.crosstab(matrix[2023], matrix[2024]).loc[[2, -1], [2, -1]]
    transition_rows = _report_table_rows(report, "Chuyển trạng thái trên lưới tham chiếu 2023 → 2024")
    assert [[int(n) for n in row[1:]] for row in transition_rows] == counts.to_numpy().tolist()

    scored = (observed.loc[observed.cluster.ge(0)], outside)
    q1, q3 = scored[0]["sd_6_1"].quantile([0.25, 0.75])
    cutoff = q1 - (q3 - q1) / 2
    stats = _report_table_rows(report, "So sánh điểm PAPI theo nhãn STING năm 2024")
    assert stats[0][1:] == [str(len(group)) for group in scored]
    for index, axis in enumerate(("sd_4_2", "sd_6_1")):
        assert stats[1 + 2 * index][1:] == [
            f"{group[axis].median():.3f}".replace(".", ",") for group in scored
        ]
        assert stats[2 + 2 * index][1:] == [
            "–".join(f"{q:.3f}".replace(".", ",") for q in group[axis].quantile([0.25, 0.75]))
            for group in scored
        ]
    cutoff_text = f"{cutoff:.4f}".replace(".", ",")
    assert stats[-1][0] == f"Điểm 6.1 dưới {cutoff_text}"
    for cell, group in zip(stats[-1][1:], scored, strict=True):
        n_low = group.sd_6_1.lt(cutoff).sum()
        percent = f"{100 * n_low / len(group):.1f}".replace(".", ",")
        assert cell == f"{n_low}/{len(group)} ({percent}%)"


def test_report_explains_preprocessing_and_selection_from_saved_trials():
    report = Document(REPORT_DOCX)
    first_chapter = next(i for i, p in enumerate(report.paragraphs) if p.style.name == "Heading 1" and p.text.startswith("CHƯƠNG 1."))
    lines = "\n".join(p.text for p in report.paragraphs[first_chapter:])
    preparation = lines.split("3.2. Các quyết định tiền xử lý", 1)[1].split("CHƯƠNG 4.", 1)[0]
    for evidence in ("sáu bước", "109 mã điểm 0", "4.284 ô thiếu ngoài kỳ", "808 dòng", "158/808", "197/801", "160/819"):
        assert evidence in preparation

    choice = lines.split("4.1. Vì sao chọn hai chỉ tiêu 4.2 và 6.1", 1)[1].split("4.2. Đánh giá", 1)[0]
    trials = pd.read_csv(ROOT / "results/predict_config_search.csv")
    accepted = trials.loc[trials["pass"]].sort_values("score", ascending=False)
    selected, runner_up = accepted.iloc[:2].to_dict("records")
    for evidence in (
        f"{len(trials)} tổ hợp", f"{len(accepted)} đạt", "2011–2020", "2021–2022",
        "tham nhũng trong cung ứng dịch vụ công", "y tế công lập",
        f"{selected['score']:.4f}".replace(".", ","),
        f"{runner_up['score']:.4f}".replace(".", ","),
        f"{100 * selected['coverage_2021_2022']:.1f}%".replace(".", ","),
    ):
        assert evidence in choice
    settings = _report_table_rows(report, "Các tổ hợp qua bộ lọc chọn cặp chỉ tiêu và lưới")
    assert len(settings) == len(accepted)
    for row, candidate in zip(settings, accepted.itertuples(index=False), strict=True):
        assert row[0] == " và ".join(part.removeprefix("sd_").replace("_", ".") for part in candidate.features.split("+"))
        side = candidate.factor ** candidate.level
        assert row[1] == f"{side} × {side}"
        assert [int(cell) for cell in row[2:4]] == [candidate.min_count, candidate.k]
        assert row[-1] == f"{candidate.score:.4f}".replace(".", ",")


def test_report_explains_lang_son_using_verified_scores_and_labels():
    report = Document(REPORT_DOCX)
    axes = ["sd_4_2", "sd_6_1"]
    panel = pd.read_csv(ROOT / "data/processed/papi_panel_v1_LOCKED.csv")
    lang_son = panel.loc[panel.province_code.eq(20)].set_index("year")
    history = panel.loc[panel.year.le(2023), axes].dropna()
    lower = history.min()
    width = (history.max() - lower) / 16
    actual_cells = np.floor((history - lower) / width).clip(0, 15).astype(int)

    trace = _report_section_text(report, "5.6")
    sentences = re.split(r"(?<=[.!?])\s+", trace)
    for year in (2023, 2024):
        scores = lang_son.loc[year, axes].astype(float)
        expected_cell = np.floor((scores - lower) / width).clip(0, 15).astype(int)
        n_points = actual_cells.eq(expected_cell).all(axis=1).sum()
        expected = (
            str(year),
            *(f"{score:.3f}".replace(".", ",") for score in scores),
            str(tuple(map(int, expected_cell))),
            "nhãn −1" if n_points < 5 else "Cụm 2",
        )
        assert any(
            all(value in sentence for value in expected) and re.search(rf"\b{n_points} quan sát\b", sentence)
            for sentence in sentences
        ), (expected, n_points)

def test_provincial_statistics_match_sting_results_across_office_files():
    report = Document(REPORT_DOCX)
    slides = Presentation(SUBMISSION_PPTX).slides
    profiles = _report_table_rows(report, "Quy mô và điểm PAPI của các nhóm trên lưới tham chiếu 2011–2023")
    labels = pd.read_csv(ROOT / "results/predict_all_years.csv")
    for label, profile in zip([0, 1, 2, -1], profiles, strict=True):
        group = labels[labels.pred_cluster.eq(label) & labels.year.lt(2024)]
        assert profile[1:] == [
            str(len(group)), str(group.province_code.nunique()), str(group.year.nunique()), str(group.year.max()),
            _vi(group.sd_4_2.median()), _vi(group.sd_6_1.median()),
        ]

    moves = _report_table_rows(report, "Biến động điểm PAPI của 59 tỉnh theo hướng chuyển nhóm")
    chart = next(sh.table for sh in slides[7].shapes if sh.name == "changes")
    assert moves == [[c.text for c in row.cells] for row in list(chart.rows)[1:]]
    paired = labels[labels.year.isin([2023, 2024])].pivot(
        index="province_code", columns="year", values=["pred_cluster", "sd_4_2", "sd_6_1"]
    ).dropna()
    for (start, end), row in zip([(2, 2), (2, -1), (-1, 2), (-1, -1)], moves, strict=True):
        group = paired[paired.pred_cluster[2023].eq(start) & paired.pred_cluster[2024].eq(end)]
        diffs = group.xs(2024, level=1, axis=1) - group.xs(2023, level=1, axis=1)
        values = diffs[["sd_4_2", "sd_6_1"]]
        assert row[1:] == [
            str(len(group)), *(("+" if v > 0 else "") + _vi(v) for v in values.median()),
            str(values.gt(0).all(axis=1).sum()), str(values.lt(0).all(axis=1).sum()),
        ]

    audit = pd.read_csv(ROOT / "results/sting_stability_2024.csv").dropna(subset=["reference_cluster"])
    phases = audit.filter(regex="^phase_")
    counts = phases.sum(axis=1)
    border = audit[counts.between(1, 15)]
    shapes = {sh.name: sh for sh in slides[9].shapes}
    summary = shapes["phase-summary"].table
    assert [int(summary.cell(i, 1).text) for i in (1, 2, 3)] == [
        counts.eq(16).sum(), counts.eq(0).sum(), len(border),
    ]
    assert {key[6:] for key in shapes if key.startswith("phase-") and key != "phase-summary"} == set(border.province_vi)
    for idx, row in border.iterrows():
        assert int(shapes["count-" + row.province_vi].text) == counts[idx]
        bar = shapes["phase-" + row.province_vi]
        assert bar.width == int(counts[idx]) * 24 * 9525
        assert str(bar.fill.fore_color.rgb) == ("146F78" if row.reference_cluster >= 0 else "B9562A")
    details = _report_section_text(report, "6.4")
    for phrase in ("41 tỉnh", "8 tỉnh", "12 tỉnh", "60/61", "Đồng Nai", "8/16"):
        assert phrase in details


def test_report_cluster_summary_matches_a_fresh_sting_fit():
    from sklearn.preprocessing import StandardScaler

    from sting import STING

    panel = pd.read_csv(ROOT / "data/processed/papi_panel_v1_LOCKED.csv")
    history = panel.loc[panel.year.le(2023), ["sd_4_2", "sd_6_1"]].dropna()
    grid = STING(n_levels=3, factor=4, min_count=5).fit(StandardScaler().fit_transform(history))
    labels = grid.cluster(level=2)
    counts = Counter(labels)
    outside = counts[-1]
    assigned = len(history) - outside
    section = _report_section_text(Document(REPORT_DOCX), "5.2")
    assert f"{len(grid.label_of_)} ô dày" in section
    assert f"{len(counts) - 1} cụm" in section
    assert f"{max(counts[label] for label in counts if label >= 0)}/{assigned}" in section
    assert f"{outside}/{len(history)}" in section


def test_report_keeps_the_forecast_limitation_without_coefficient_tables():
    forecast = json.loads((ROOT / "results/papi_forecast_2024.json").read_text(encoding="utf-8"))
    prediction, = [row for row in forecast["grid"] if row["method"] == "forecast"]
    observed_outside = prediction["out_correct"] + prediction["missed_out"]
    report = Document(REPORT_DOCX)
    prose = "\n".join(paragraph.text for paragraph in report.paragraphs)
    tables = "\n".join(cell.text for table in report.tables for row in table.rows for cell in row.cells)
    assert f"Phép thử nhận ra {prediction['out_correct']}/{observed_outside} trường hợp ngoài vùng dày" in prose
    assert "Tích β × z" not in tables
    main_text = prose.rsplit("TÀI LIỆU THAM KHẢO", 1)[0]
    assert not re.search(r"\d+[,.]\d{5,}\b", main_text + tables)


def test_report_yearly_and_province_results_match_the_notebooks():
    report = Document(REPORT_DOCX)
    annual = pd.read_csv(ROOT / "results/per_year.csv")
    section = _report_section_text(report, "5.5")
    assert f"{annual.k.eq(1).sum()} năm" in section and "một cụm" in section
    sizes_2024, = annual.loc[annual.year.eq(2024), "cluster_sizes"]
    assert f"{sum(json.loads(sizes_2024))} tỉnh" in section
    observed = pd.read_csv(ROOT / "results/papi_observed_grid_2024.csv")
    eligible = observed.cluster.notna().sum()
    assigned = observed.cluster.ge(0).sum()
    assert re.search(rf"\b{assigned}(?:\s+trong\s+|/){eligible}\b", section)

    trajectory = pd.read_csv(ROOT / "results/sting_2d_trajectories_63.csv")
    both_increased = trajectory.loc[trajectory.delta_4_2.gt(0) & trajectory.delta_6_1.gt(0)]
    section = _report_section_text(report, "5.8")
    assert re.search(rf"\b{len(both_increased)}(?:\s+trong\s+|/){len(trajectory)}\b", section)
    assert f"{both_increased.cluster_2024.eq(-1).sum()} tỉnh" in section
    assert "2011–2013" in section and "2022–2024" in section


def _vi(value, digits: int = 3) -> str:
    return f"{float(value):.{digits}f}".replace(".", ",").replace("-", "−")


def _vi_ms(value) -> str:
    """Mili giây, một chữ số thập phân, dấu chấm phân cách hàng nghìn (như `vi_ms` của build_report)."""
    integer, _, fraction = f"{float(value):.1f}".partition(".")
    return f"{int(integer):,}".replace(",", ".") + "," + fraction


def _dotted(value) -> str:
    return f"{int(value):,}".replace(",", ".")


def _evaluation_name(method: str) -> str:
    if method.startswith("DBSCAN"):
        return f"DBSCAN ε = {method.split('eps=')[1].replace('.', ',')}"
    return method.replace("k=", "k = ")


def test_report_post_clustering_sections_match_saved_results():
    report = Document(REPORT_DOCX)
    metrics = pd.read_csv(ROOT / "results/cluster_evaluation_metrics.csv").set_index("method")
    sting = metrics.loc["STING (đóng băng)"]

    rows = _report_table_rows(
        report, f"Chỉ số trong và chỉ số ngoài của STING và các phân hoạch đối chứng trên {int(sting['n'])} quan sát 2011–2023",
    )
    assert rows == [
        [
            _evaluation_name(method), str(int(row["n_clusters"])), str(int(row["n_noise"])), _vi(row["wcss"], 1),
            _vi(row["silhouette"]), _vi(row["davies_bouldin"]), _vi(row["calinski_harabasz"], 1),
            _vi(row["ari_vs_sting"]), _vi(row["nmi_vs_sting"]),
        ]
        for method, row in metrics.iterrows()
    ]

    silhouette = pd.read_csv(ROOT / "results/cluster_silhouette_by_cluster.csv")
    silhouette = silhouette.loc[silhouette["method"].isin(["STING (đóng băng)", "K-Means k=2"])]
    assert _report_table_rows(report, "Silhouette theo từng cụm của STING và K-Means k = 2") == [
        [
            _evaluation_name(row["method"]), str(int(row["cluster"])), str(int(row["n"])), _vi(row["mean"]),
            _vi(row["min"]), _vi(row["max"]), str(int(row["n_negative"])),
        ]
        for _, row in silhouette.iterrows()
    ]

    assert _report_table_rows(report, "Đếm cặp điểm khi đối chiếu từng phân hoạch đối chứng với STING") == [
        [
            _evaluation_name(method), _dotted(row["pairs_together"]), _dotted(row["pairs_apart"]), _dotted(row["pairs_disagree"]),
            _vi(row["rand_index"]), _vi(row["expected_rand_index"]), _vi(row["ari_vs_sting"]),
        ]
        for method, row in metrics.drop(index="STING (đóng băng)").iterrows()
    ]
    # Hai số diễn giải ARI của DBSCAN phải suy ra từ bảng chéo nhãn đã lưu.
    crosstab = pd.read_csv(ROOT / "results/cluster_label_crosstab.csv")
    dbscan = crosstab.loc[crosstab["method"].eq("DBSCAN eps=0.2")]
    shared_noise = int(dbscan.loc[dbscan["sting_label"].eq(-1) & dbscan["label"].eq(-1), "n"].sum())
    big_kept = int(dbscan.loc[dbscan["sting_label"].ge(0), "n"].max())
    big_size = int(silhouette.loc[silhouette["method"].eq("STING (đóng băng)"), "n"].max())
    section = _report_section_text(report, "5.9")
    assert (
        f"Trong {int(sting['n_noise'])} điểm ngoài vùng dày của STING có {shared_noise} điểm cũng là nhiễu của DBSCAN, "
        f"và {big_kept} trong {big_size} điểm của cụm lớn nhất của STING nằm chung một cụm của DBSCAN."
    ) in section
    for reference in ("[7]", "[9]", "[10]", "[11]", "[12]", "[13]"):
        assert reference in section

    steps = _report_table_rows(report, "Sáu bước của quy trình thí nghiệm trong đồ án")
    assert [row[0] for row in steps] == [
        "1. Xác định mục đích", "2. Liệt kê mục đích", "3. Tìm phương pháp đối chứng",
        "4. Chia dữ liệu", "5. Chạy thí nghiệm", "6. Thảo luận",
    ]

    ablation = pd.read_csv(ROOT / "results/sting_ablation.csv")
    baseline = ablation.loc[ablation["is_baseline"]].iloc[0]
    rows = []
    for _, row in ablation.iterrows():
        rows.append([
            row["component"], row["option"], str(int(row["n_clusters"])),
            str(int(row["n_dense_cells"])), f"{100 * row['noise_ratio']:.1f}%".replace(".", ","), _vi(row["ari_vs_full"]),
            str(int(row["train_status_changed"])), str(int(row["holdout_in_cluster"])), str(int(row["holdout_status_kept"])),
        ])
    assert _report_table_rows(report, "Ablation: đổi từng thành phần của STING và so với cấu hình đầy đủ") == rows
    # Word exposes the first cell of a vertical merge for every row it spans.
    ablation_table = report.tables[13]
    first_cells = [row.cells[0]._tc for row in ablation_table.rows[1:]]
    for i in range(1, len(first_cells)):
        assert (first_cells[i] is first_cells[i - 1]) == (rows[i][0] == rows[i - 1][0])
    tighter = ablation.loc[ablation["option"].eq("6 điểm")].iloc[0]
    section = _report_section_text(report, "6.8")
    assert (
        f"s(i) trung bình của {int(tighter['train_moved_out'])} điểm này trong cấu hình đầy đủ là "
        f"{_vi(tighter['moved_out_baseline_silhouette'], 2)}, cao hơn mức {_vi(baseline['silhouette'], 2)} của cả phân hoạch."
    ) in section

    efficiency = pd.read_csv(ROOT / "results/sting_efficiency.csv")
    totals = (
        efficiency.loc[efficiency["step"].str.startswith("Tổng")]
        .pivot(index="n", columns="algorithm", values="seconds_median") * 1000
    )
    assert _report_table_rows(
        report, "Thời gian để có nhãn của mọi điểm theo số điểm (mili giây, trung vị các lần lặp)",
    ) == [
        [_dotted(size)] + [
            "không đo" if pd.isna(row[name]) else _vi_ms(row[name]) for name in ("STING", "K-Means k=3", "DBSCAN")
        ]
        for size, row in totals.iterrows()
    ]
    query = pd.read_csv(ROOT / "results/sting_query_benchmark.csv")
    assert (query["count"] == query["scanned_count"]).all()
    core = query.loc[query["box"].eq("4 × 4 ô ở tâm")].pivot(index="n", columns="method", values="seconds") * 1000
    expected = []
    for size, row in core.iterrows():
        scan, cells = row["Quét từng điểm"], row["Quét ô (query_rect)"]
        expected.append([
            _dotted(size), _vi(scan, 3), _vi(cells, 3), _vi(row["Từ trên xuống (query_top_down)"], 3),
            "Đọc thống kê ô" if scan > cells else "Quét từng điểm", _vi(max(scan / cells, cells / scan), 1),
        ])
    assert _report_table_rows(
        report, "Thời gian trả lời truy vấn vùng 4 × 4 ô ở tâm (mili giây, trung vị các lần lặp)",
    ) == expected


@pytest.mark.parametrize(("chapter", "source_file", "expected_count"), [(2, "sting.py", 5), (3, "preprocessing.py", 2)])
def test_report_code_excerpts_match_the_implementation(chapter, source_file, expected_count):
    report = Document(REPORT_DOCX)
    source_lines = [
        line.strip() for line in (ROOT / "src" / source_file).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    headings = {
        int(p.text.split()[1].rstrip(".")): i
        for i, p in enumerate(report.paragraphs)
        if p.style.name == "Heading 1" and p.text.startswith("CHƯƠNG ")
    }
    excerpts = [
        p.text for p in report.paragraphs[headings[chapter]:headings[chapter + 1]]
        if "\n" in p.text and any(run.font.name == "Consolas" for run in p.runs)
    ]
    assert len(excerpts) == expected_count
    for excerpt in excerpts:
        lines = [line.strip() for line in excerpt.splitlines()]
        assert any(
            source_lines[offset:offset + len(lines)] == lines
            for offset in range(len(source_lines) - len(lines) + 1)
        ), excerpt


def test_report_and_notebook_agree_on_health_cutoff_sensitivity(submission_notebook):
    observed = pd.read_csv(ROOT / "results/papi_observed_grid_2024.csv")
    inside = observed.loc[observed.cluster.eq(2), "sd_6_1"]
    outside = observed.loc[observed.cluster.eq(-1), "sd_6_1"]
    q1, q3 = inside.quantile([0.25, 0.75])
    expected = []
    for k in (0.25, 0.5, 0.75, 1.0):
        t = q1 - k * (q3 - q1)
        expected.append([_vi(k, 2), _vi(t, 4), f"{inside.lt(t).sum()}/{len(inside)}",
                         f"{outside.lt(t).sum()}/{len(outside)}"])
    word = _report_table_rows(Document(REPORT_DOCX), "Độ nhạy của số tỉnh dưới mốc 6.1 khi thay hệ số k năm 2024")
    assert word == expected
    cell = _code_cell_starting(submission_notebook, "# [Phần 5c]")
    tables = ["".join(out.get("data", {}).get("text/markdown", [])) for out in cell["outputs"]]
    rendered, = [v for v in tables if "Mốc T" in v and "Trong Cụm 2" in v]
    assert [[cell.strip() for cell in row.strip("|").split("|")] for row in rendered.splitlines()[2:]] == expected


def test_historical_silhouette_uses_same_period_across_deliverables():
    """The 680-point intersection includes 2024 and cannot replace the historical sample."""
    scores = pd.read_csv(ROOT / "results/rigor_unsupervised_baselines.csv")
    rows = scores.loc[
        scores.section.eq("common_sample_silhouette") & scores.dataset.eq("2011-2023 (n=808)")
    ].set_index("method", verify_integrity=True)
    assert set(rows.n_common) == {631}
    report = Document(REPORT_DOCX)
    paragraph, = [p.text for p in report.paragraphs if "631 điểm được cả STING" in p.text]
    assert "2011–2023" in paragraph and "680 điểm chung" in paragraph
    slide = Presentation(SUBMISSION_PPTX).slides[4]
    table, = [shape.table for shape in slide.shapes if shape.has_table]
    assert "631" in table.cell(0, 3).text
    nb = json.loads(SUBMISSION_NB.read_text(encoding="utf-8"))
    outputs = [
        "".join(out.get("data", {}).get("text/markdown", []))
        for cell in nb["cells"] for out in cell.get("outputs", [])
    ]
    comparison, = [value for value in outputs if "Silhouette trên 631 điểm chung" in value]
    for i, method in enumerate((
        "STING (3/4/5/2)", "KMeans (k=2)", "Agglomerative Ward (k=3)",
        "GMM full (k=3)", "DBSCAN (eps=0.2, min_samples=5)",
    ), start=1):
        expected = f"{rows.loc[method, 'silhouette_common']:.3f}"
        line, = [line for line in comparison.splitlines() if method in line]
        assert line.strip("| ").split("|")[-1].strip() == expected
        assert table.cell(i, 3).text == expected.replace(".", ",")
        assert expected.replace(".", ",") in paragraph
