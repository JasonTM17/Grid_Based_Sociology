"""Gate artifact nộp bài thống nhất: báo cáo DOCX, slide 15 trang, notebook và provenance PAPI."""

from __future__ import annotations

import ast
import copy
from base64 import b64decode
from collections import Counter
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

ROOT = Path(__file__).resolve().parents[1]

REPORT_DOCX = ROOT / "reports" / "Nhom15_BaoCao_STING_PAPI.docx"
SUBMISSION_PPTX = ROOT / "slides" / "Nhom15_STING_PAPI.pptx"
SUBMISSION_NB = ROOT / "notebooks" / "Nhom15_STING_PAPI.ipynb"
EXTENDED_NB = ROOT / "notebooks" / "Nhom15_STING_PAPI_MoRong.ipynb"
PROVENANCE = ROOT / "data" / "raw" / "papi" / "PROVENANCE.md"
PAPI_PDF = ROOT / "data" / "raw" / "papi" / "PAPI_2024_REPORT_VIE_final.pdf"
EXPECTED_ARI_STR = "0.950"
SLIDE_COUNT = 15
THANK_YOU = "Cảm ơn thầy và các bạn."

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


def test_report_embeds_current_canonical_figures():
    figures = (
        "00_synthetic_sting.png",
        "sting_first_real.png",
        "sting_2d_deep_dive.png",
        "evolution.png",
        "map_2024.png",
        "high_dim_sting_analysis.png",
        "papi_forecast_values.png",
        "papi_forecast_grid.png",
        "regression_diagnostics_deep.png",
        "rigor_calibration_and_nested_cv.png",
        "panel_inference_diagnostics.png",
    )
    report = Document(REPORT_DOCX)
    shapes = list(report.inline_shapes)
    assert len(shapes) == len(figures) + 1
    for shape, path in zip(
        shapes,
        (
            ROOT / "assets/report-cover-logo.png",
            *(ROOT / "results" / "figs" / name for name in figures),
        ),
        strict=True,
    ):
        relation = shape._inline.graphic.graphicData.pic.blipFill.blip.embed
        embedded = report.part.related_parts[relation].blob
        assert hashlib.sha256(embedded).hexdigest() == _sha256_file(path), (
            f"Hình chưa cập nhật từ {path.name}; cần tạo lại báo cáo."
        )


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
    assert len(omml_nodes) == 20, f"Báo cáo cần 20 công thức OMML trọng tâm, thực tế {len(omml_nodes)}."
    assert len(report.tables) == 26  # 24 numbered tables, the roster and the abbreviations table.
    body_xml_text = "".join(t.text or "" for t in report.element.body.findall(f".//{qn('w:t')}"))
    assert "Wei Wang, Jiong Yang" in body_xml_text and "Muntz" in body_xml_text
    assert "https://www.vldb.org/conf/1997/P186.PDF" in body_xml_text
    project_url = "https://github.com/JasonTM17/Grid_Based_Sociology"
    assert project_url not in body_xml_text
    assert all(project_url not in rel.target_ref for rel in report.part.rels.values() if rel.is_external)
    assert all(tok in body_xml_text for tok in ("_accumulate", "expm1", "child_map", "significance_z", "QuantileWarper"))
    report_text = "\n".join(
        [p.text for p in report.paragraphs]
        + [cell.text for tbl in report.tables for row in tbl.rows for cell in row.cells]
        + [p.text for sec in report.sections for hf in (sec.header, sec.footer) for p in hf.paragraphs]
    )
    assert "khách hàng" not in report_text.lower()


def check_pptx_submission(prs: Presentation) -> list[str]:
    """Kiểm tra 15 slide, kết luận gộp cảm ơn và ghi chú ở mọi trang."""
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
        if not notes:
            violations.append(f"slide {index}: ghi chú trống")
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
    for document in (report_text, notebook_text):
        assert "0, 1/4, 1/2 hoặc 3/4 bề rộng ô" in document
        assert "16 tổ hợp" in document and "15 pha dịch" in document


def test_forecast_slide_and_script_agree_on_zero_outside_recall():
    slide = Presentation(SUBMISSION_PPTX).slides[7]
    text = "\n".join(shape.text for shape in slide.shapes if shape.has_text_frame)
    script = (ROOT / "reports/on-tap/presentation_script.md").read_text(encoding="utf-8")
    assert "0 / 11" in text
    assert "tỉnh ngoài vùng dày được nhận diện" in text
    assert "Bỏ sót 11/11" in text
    assert "nhận diện 0/11 tỉnh ngoài vùng dày" in script


def test_pci_slide_separates_pairwise_cr1_from_four_group_wald():
    slide = Presentation(SUBMISSION_PPTX).slides[10]
    table = next(shape.table for shape in slide.shapes if shape.has_table)
    assert "Cụm 2 so với −1" in table.cell(0, 3).text
    assert table.cell(1, 3).text.strip() == "0,7007"
    text = "\n".join(shape.text for shape in slide.shapes if shape.has_text_frame)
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


def test_unified_pptx_exists_notes_and_content():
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
        "0,0736",
        "0,0641",
        "0 / 11",
        "AUC 0,816",
        "Hồi cứu thăm dò",
        "Wei Wang, Jiong Yang & Richard R. Muntz (VLDB 1997)",
    ):
        assert required in full_text, f"Thiếu nội dung slide: {required}"
    assert "Nhiễu¹" not in full_text
    assert "(kèm Bạc Liêu, Huế" not in full_text
    assert "bứt phá vượt chuẩn" not in full_text.lower()
    for required in ("Nhận xét", "76,2%", "12,7%", "7,9%", "3,2%", "2,235", "1,787"):
        assert required in visible[12], f"Slide 13 thiếu thống kê hoặc nhận xét: {required}"
    assert all(term in visible[1] for term in ("109 ô 0→NaN", "0,015"))
    assert all(term in visible[6] for term in ("0,0738", "0,0488", "12 ≥ 5"))
    assert all(term in visible[7] for term in ("0,524", "74,6%"))
    assert all(term in visible[8] for term in ("0,2732", "Conformal 90%", "94,9%", "4/28"))
    assert all(term in visible[9] for term in ("Quantile", "CLIQUE", "49,0%"))
    assert all(term in visible[10] for term in ("Year-FE CR1", "0,7007"))
    assert all(term in visible[11] for term in ("0,0156", "0,047", "0,094", "117 BH-FDR", "0,7930"))
    assert all(
        term in visible[2]
        for term in ("Wang, Yang & Muntz", "expm1", "bounds_max_", "QuantileSTING")
    )
    algorithm_notes = presentation.slides[2].notes_slide.notes_text_frame.text
    assert all(term in algorithm_notes for term in (
        "https://www.vldb.org/conf/1997/P186.PDF", "0,6321205588285577", "103/121", "106/121", "0,6811",
    ))
    assert all(
        term in visible[4]
        for term in ("Agglomerative Ward", "GMM full", "0,874", "0,707", "869/869")
    )
    assert all(
        term in visible[13]
        for term in (
            "Thống kê 4.2 và 6.1 theo nhóm tỉnh", "61/63 tỉnh", "1,8791", "7/48 tỉnh (14,6%)", "5/13 tỉnh (38,5%)",
        )
    )
    zone_table, = [shape.table for shape in presentation.slides[13].shapes if shape.has_table]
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

    notes = "\n".join(slide.notes_slide.notes_text_frame.text for slide in presentation.slides)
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
        "Phần 4. STING theo từng năm",
        "Phần 5. Thống kê trên 63 tỉnh năm 2024",
        "Phần 6. Thí nghiệm dự báo 2024",
        "Phần 7. Kết luận tổng hợp",
    ):
        assert section in md_text, f"Thiếu mục {section}"
    assert len(code_cells) == 15
    assert f"]({EXTENDED_NB.name})" in md_text
    extended_md = notebook_markdown_text(extended_notebook)
    assert not re.search(r"phụ lục|phuluc", md_text + extended_md, re.IGNORECASE)
    assert f"]({SUBMISSION_NB.name})" in extended_md
    assert extended_md.startswith("# Phân tích mở rộng STING–PAPI")
    assert "## 2. Hồi quy chỉ tiêu 6.1 và phân loại theo nhãn STING" in extended_md
    assert re.findall(r"^## ([1-9])\.", extended_md, re.MULTILINE) == list("123456789")
    extended_code = [c for c in extended_notebook["cells"] if c["cell_type"] == "code"]
    assert len(extended_code) == 11
    for notebook_cells, total in ((code_cells, 15), (extended_code, 11)):
        for number, cell in enumerate(notebook_cells, 1):
            assert f"Cell {number:02}/{total}" in _cell_source_text(cell).splitlines()[0]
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
        "Ngoài vùng dày phía điểm cao",
        "Ngoài vùng dày, 6.1 thấp",
        "Phú Thọ, Đà Nẵng, Bình Định, Ninh Thuận, Vĩnh Long",
    ):
        assert expected in output

    stats_markdown = "\n".join(
        "".join(item.get("data", {}).get("text/markdown", "")) for item in code_cells[12]["outputs"]
    )
    core_table = stats_markdown.split("**Bảng 5.4.**", 1)[1].split("**Bảng 5.5.**", 1)[0]
    rows = [line.split("|")[1].strip() for line in core_table.splitlines() if line.startswith("|")][2:]
    assert rows == ["TP. Hồ Chí Minh", "Đồng Nai", "Lâm Đồng", "Bình Phước", "Hải Phòng", "Điện Biên", "Trà Vinh"]
    density_table = stats_markdown.split("**Bảng 5.5.**", 1)[1].split("**Bảng 5.6.**", 1)[0]
    assert "14.58333333" in density_table and "38.46153846" in density_table


def test_report_notebook_references_match_split_files(submission_notebook, extended_notebook):
    report_text = "\n".join(p.text for p in Document(REPORT_DOCX).paragraphs)
    notebooks = {
        SUBMISSION_NB.name: submission_notebook,
        EXTENDED_NB.name: extended_notebook,
        "Nhom15_TienXuLy_PAPI.ipynb": json.loads(
            (ROOT / "notebooks/Nhom15_TienXuLy_PAPI.ipynb").read_text(encoding="utf-8")
        ),
    }
    for name, notebook in notebooks.items():
        count = sum(cell["cell_type"] == "code" for cell in notebook["cells"])
        assert f"{name} ({count} ô mã)" in report_text
    assert "Notebook phân tích mở rộng, ô 03/11 và 09/11." in report_text
    assert not re.search(r"notebook phụ lục|phuluc", report_text, re.IGNORECASE)
    assert not re.search(r"\b\d{2}/25\b", report_text)
    references = re.findall(r"\b(\d{2})(?:–(\d{2}))?/(09|11|15)\b", report_text)
    assert {total for _, _, total in references} == {"09", "11", "15"}
    assert all(1 <= int(start) <= int(end or start) <= int(total) for start, end, total in references)
    assert "Notebook chính, Mục 4, ô mã 12/15" in report_text
    assert "Ô 10/11 kiểm tra liệu" in report_text
    assert "Ô 12/15 dùng lưới riêng từng năm" in report_text


def test_notebooks_contain_zscore_stakeholder_and_2d_figures(submission_notebook, extended_notebook):
    cells = submission_notebook["cells"]
    z_cell = next(c for c in cells if "papi-zscore-comparison" in c.get("metadata", {}).get("tags", []))
    png_z = next(out["data"]["image/png"] for out in z_cell["outputs"] if "image/png" in out.get("data", {}))
    assert b64decode("".join(png_z)) == (ROOT / "results/figs/papi_zscore_comparison.png").read_bytes()

    stake_cell = next(c for c in cells if "results/figs/stakeholder_quadrants_2024.png" in _cell_source_text(c))
    png_s = next(out["data"]["image/png"] for out in stake_cell["outputs"] if "image/png" in out.get("data", {}))
    assert b64decode("".join(png_s)) == (ROOT / "results/figs/stakeholder_quadrants_2024.png").read_bytes()

    deep2d_cell = next(c for c in extended_notebook["cells"] if "sting-2d-deep-dive" in c.get("metadata", {}).get("tags", []))
    png_2d = next(out["data"]["image/png"] for out in deep2d_cell["outputs"] if "image/png" in out.get("data", {}))
    assert b64decode("".join(png_2d)) == (ROOT / "results/figs/sting_2d_deep_dive.png").read_bytes()


def test_unified_slide_rejects_changed_panel_without_overwriting_reviewed_output(tmp_path):
    panel_path = Path("data/processed/papi_panel_63_2011_2024.csv")
    slide_builder = Path("scripts/deliverables/build_slides.py")
    copy_dirs = (
        "src", "scripts/common", "scripts/analysis", "scripts/supervised",
        "scripts/data", "scripts/deliverables", "data/processed", "models", "results",
        "reports", "assets",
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


def test_excel_workbook_has_30_sheets_and_rigor_toc():
    import openpyxl

    wb = openpyxl.load_workbook(ROOT / "results/KetQua_STING_PAPI.xlsx")
    try:
        assert len(wb.sheetnames) == 30
        assert "Kiểm toán chuẩn mực Exp A-E" in wb.sheetnames
        assert "Phân tích sâu 2D (4.2×6.1)" in wb.sheetnames
        ws_toc = wb["Mục lục"]
        toc_csvs = [ws_toc.cell(r, 6).value for r in range(6, ws_toc.max_row + 1) if ws_toc.cell(r, 6).value]
        assert "rigor_nested_cv.csv" in toc_csvs
        assert "sting_2d_deep_dive.csv" in toc_csvs
        assert len(toc_csvs) == 29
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
    for p in doc.paragraphs:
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
        if re.match(r"^Hình\s+\d+\.", txt):
            # Bỏ qua các dòng danh mục hình (có số trang cuối dòng) nhưng vẫn đếm một lần phần thân
            if "\t" not in txt:
                fig_caps += 1
            continue
        if re.match(r"^Bảng\s+\d+\.", txt):
            if "\t" not in txt:
                tbl_caps += 1
            continue
        for m in re.finditer(r"Hình\s+(\d+)", txt):
            prose_figs.add(int(m.group(1)))
        for m in re.finditer(r"Bảng\s+(\d+)", txt):
            prose_tbls.add(int(m.group(1)))
        for m in re.finditer(r"\[(\d+(?:\s*,\s*\d+)*)\]", txt):
            nums = [int(num.strip()) for num in m.group(1).split(",")]
            # Bỏ qua vector kích thước cụm giảm dần/không tăng như [807, 1], [303, 28], [453, 16, 5]
            if len(nums) >= 2 and nums[0] >= nums[1]:
                continue
            cited_refs.update(nums)
    assert fig_caps == 11
    assert tbl_caps == 24
    assert prose_figs == set(range(1, fig_caps + 1)), f"Tham chiếu hình lệch: {sorted(prose_figs)}"
    assert prose_tbls == set(range(1, tbl_caps + 1)), f"Tham chiếu bảng lệch: {sorted(prose_tbls)}"
    assert ref_nums == set(range(1, 44)), f"Tài liệu tham khảo thiếu hoặc lệch: {sorted(ref_nums)}"
    assert ref_nums <= cited_refs, f"Tài liệu tham khảo chưa được trích dẫn: {sorted(ref_nums - cited_refs)}"
    assert cited_refs <= ref_nums, f"Trích dẫn [N] không tồn tại trong Tài liệu tham khảo: {sorted(cited_refs - ref_nums)}"
    # Verify every reference entry renders visible HTTPS DOI/URL links via w:hyperlink.
    ref_paras = [p for p in doc.paragraphs if re.match(r"^\[\d+\]\s+", p.text.strip())]
    assert len(ref_paras) == 43
    for rp in ref_paras:
        links = rp._p.findall(qn("w:hyperlink"))
        assert links, f"Tài liệu tham khảo thiếu w:hyperlink: {rp.text[:60]}"
        for link in links:
            rel_id = link.get(qn("r:id"))
            assert rel_id in doc.part.rels
            assert doc.part.rels[rel_id].target_ref.startswith("https://")
            link_text = "".join(t.text or "" for t in link.findall(f".//{qn('w:t')}"))
            assert link_text.startswith("https://"), f"Liên kết không hiển thị URL rõ ràng: {link_text}"


def test_report_preserves_grid_status_and_detailed_model_results():
    report = Document(REPORT_DOCX)
    results = ROOT / "results"
    tables = dict(enumerate(report.tables[2:], start=1))
    observed = pd.read_csv(results / "papi_observed_grid_2024.csv")
    outside = observed.loc[observed["grid_status"].eq("sparse_cell")]
    sparse = outside.loc[outside["reference_count"].between(1, 4)]
    empty = outside.loc[outside["reference_count"].eq(0)]
    assert (len(outside), len(sparse), len(empty)) == (13, 12, 1)
    assert empty["province_vi"].tolist() == ["Quảng Ninh"]
    report_text = "\n".join(p.text for p in report.paragraphs)
    assert "12 ở ô thưa và 1 ở ô rỗng" in report_text
    assert "Tách theo reference_count" in report_text
    assert "13 tỉnh ở ô thưa" not in report_text

    baselines = pd.read_csv(results / "rigor_unsupervised_baselines.csv")
    common = baselines.loc[baselines["section"].eq("common_sample_silhouette")]
    for number, dataset, column, expected_n in ((6, "2011-2023 (n=808)", 3, 631), (14, "2011-2024 (n=869)", 4, 680)):
        expected = common.loc[common["dataset"].eq(dataset)]
        assert len(expected) == 8 and expected["n_common"].eq(expected_n).all()
        rows = tables[number].rows[1:]
        values = [float(row.cells[column].text.replace(",", ".")) for row in rows]
        np.testing.assert_allclose(values, expected["silhouette_common"], rtol=0, atol=5.1e-9)

    conformal = next(row for row in tables[11].rows if "Conformal" in row.cells[0].text)
    scores = pd.read_csv(results / "regression_conformal_2024.csv")
    assert f"{scores['covered_conformal_90'].sum()}/{len(scores)}" in conformal.cells[3].text
    assert "4/28" in conformal.cells[4].text

    experiment = pd.read_csv(results / "sting_2d_deep_dive.csv")
    regression = experiment.loc[experiment["section"].eq("sd_4_2_regression_deep")]
    assert len(regression) == 13
    for row, evidence in zip(tables[16].rows[1:], regression.itertuples(), strict=True):
        assert row.cells[0].text == evidence.param_or_model
        assert float(row.cells[2].text.replace(",", ".")) == pytest.approx(evidence.metric_5, abs=5.1e-7)
        tail = row.cells[-1].text.replace(",", ".").replace("−", "-")
        if pd.isna(evidence.p_value):
            assert tail == "—"
        else:
            delta, p_value = tail.split(" / ")
            assert delta == evidence.note.rsplit("=", 1)[1]
            assert float(p_value) == pytest.approx(evidence.p_value, abs=5.1e-9)


def test_report_explains_lang_son_using_verified_scores_and_sources():
    report = Document(REPORT_DOCX)
    paragraphs = [p.text for p in report.paragraphs if p.style.name == "Body Text"]
    axes = ["sd_4_2", "sd_6_1"]
    panel = pd.read_csv(
        ROOT / "data/processed/papi_panel_v1_LOCKED.csv",
        dtype={column: "string" for column in axes},
    )
    lang_son = panel.loc[panel.province_code.eq(20)].set_index("year")
    history = panel.loc[panel.year.le(2023), axes].dropna().astype(float)
    lower = history.min()
    width = (history.max() - lower) / 16
    for year, cell, count in ((2023, "(13, 9)", 2), (2024, "(12, 10)", 12)):
        original_scores = lang_son.loc[year, axes]
        pair = " và ".join(score.replace(".", ",") for score in original_scores)
        positions = (original_scores.astype(float) - lower) / width
        quotients = " và ".join(f"{position:.8f}".replace(".", ",") for position in positions)
        assert any(
            pair in p and quotients in p and cell in p and f"có {count} quan sát" in p
            for p in paragraphs
        )
    source_notes = [p.text for p in report.paragraphs if p.text.startswith("Nguồn dự án · ")]
    evidence = re.findall(r"(?:data|models|reports|results|scripts|src)/[\w./-]+\.(?:py|csv|json|md)", "\n".join(source_notes))
    assert "data/processed/papi_panel_v1_LOCKED.csv" in evidence
    assert "results/papi_observed_grid_2024.csv" in evidence
    assert "results/panel_inference.csv" in evidence
    assert all((ROOT / path).is_file() for path in evidence)
    text = [p.text for p in report.paragraphs]
    review_note, = [i for i, line in enumerate(text) if "16 hồ sơ" in line]
    assert "hiện chưa chấm" in text[review_note]
    section = next(p for p in reversed(report.paragraphs[:review_note]) if p.style.name == "Heading 2")
    assert section.text.startswith("7.2. Đề xuất đối chiếu hồ sơ")


def test_report_technical_tables_match_the_models_on_locked_panel():
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler

    from high_dim import QuantileWarper, SubspaceCLIQUE
    from scripts.common.papi_forecast import FEATURES, TARGETS, _training_pairs
    from sting import STING

    report = Document(REPORT_DOCX)
    if not any(p.text == "6.7. Truy vết kỹ thuật từ dữ liệu đến kết quả" for p in report.paragraphs):
        pytest.fail("Thiếu mục truy vết kỹ thuật 6.7.")

    def rows(table):
        return [[cell.text for cell in row.cells] for row in table.rows[1:]]

    def parse_number(s):
        return float(s.replace(",", ".").replace("−", "-"))

    technical_tables = {}
    for table in report.tables:
        caption = table._tbl.getnext()
        if caption is None or caption.tag != qn("w:p"):
            continue
        text = "".join(node.text or "" for node in caption.iter(qn("w:t")))
        match = re.match(r"Bảng (2[0-4])\.", text)
        if match:
            technical_tables[int(match.group(1))] = table
    levels, ranks, candidates, ridge, outcomes = (rows(technical_tables[i]) for i in range(20, 25))
    panel = pd.read_csv(ROOT / "data/processed/papi_panel_v1_LOCKED.csv")
    history = panel.loc[panel.year.le(2023)]
    h2 = history[list(TARGETS)].dropna()
    sc2 = StandardScaler().fit(h2)
    grid = STING(n_levels=3, factor=4, min_count=5).fit(sc2.transform(h2))
    grid.cluster(level=2)
    expected = []
    for level in range(3):
        counts = [cell.count for cell in grid.cell_stats(level)]
        r = 4 ** level
        expected.append([str(level), f"{r} × {r}", str(r * r), str(len(counts)),
                         str(sum(n >= 5 for n in counts)), str(sum(counts))])
    assert levels == expected

    h8 = history[FEATURES].dropna()
    sc8 = StandardScaler().fit(h8)
    x8 = sc8.transform(h8)
    lang_son = sc8.transform(panel.loc[panel.province_code.eq(20) & panel.year.eq(2024), FEATURES])
    warper = QuantileWarper.fit(x8)
    mapped, in_support = warper.transform(lang_son)
    assert in_support[0] and len(ranks) == len(FEATURES)
    for j, row in enumerate(ranks):
        ordered = warper.sorted_columns[j]
        left = np.searchsorted(ordered, lang_son[0, j], side="left")
        right = np.searchsorted(ordered, lang_son[0, j], side="right")
        assert (int(row[2]), int(row[3]), int(row[5])) == (left, right, min(int(2 * mapped[0, j]), 1))
        assert parse_number(row[4]) == pytest.approx(mapped[0, j], abs=1e-12, rel=0)

    model = SubspaceCLIQUE(n_bins=4, tau=0.05, adaptive=True).fit(x8)
    dims = tuple(FEATURES.index(f) for f in ("sd_4_1", "sd_4_2", "sd_4_3", "sd_6_3"))
    bins = model.train_bins_[:, dims]
    full = Counter(map(tuple, bins))
    projections = [Counter(map(tuple, np.delete(bins, k, axis=1))) for k in range(4)]
    assert len(candidates) == 3 and model.min_points_ == 41
    for row, coord in zip(candidates, ((0, 0, 0, 0), (3, 3, 3, 3), (3, 3, 3, 2)), strict=True):
        assert row[0] == str(coord)
        assert [int(s) for s in row[1:5]] == [p[coord[:k] + coord[k + 1 :]] for k, p in enumerate(projections)]
        assert int(row[5]) == full[coord]
        assert (row[6] == "Giữ") == (coord in model.dense_by_dims_[dims])

    pairs = _training_pairs(history)
    std = StandardScaler().fit(pairs[FEATURES])
    point = history.loc[history.province_code.eq(1) & history.year.eq(2023), FEATURES]
    hanoi_z = std.transform(point)[0]
    fitted = [Ridge(alpha=1.0).fit(std.transform(pairs[FEATURES]), pairs[f"{t}_next"]) for t in TARGETS]
    actual_products = [[parse_number(s) for s in row[2:5]] for row in ridge]
    want_products = np.column_stack([hanoi_z, *(f.coef_ * hanoi_z for f in fitted)])
    np.testing.assert_allclose(actual_products, want_products, atol=1e-12, rtol=0)

    hanoi = pd.read_csv(ROOT / "results/papi_forecast_provinces_2024.csv").set_index("province_code").loc[1]
    frame_hanoi = panel.loc[panel.province_code.eq(1)].set_index("year")
    forecast = [f.intercept_ + f.coef_ @ hanoi_z for f in fitted]
    values = (forecast, frame_hanoi.loc[2023, list(TARGETS)], frame_hanoi.loc[2024, list(TARGETS)])
    for row, expected_pair in zip(outcomes, values, strict=True):
        pair = pd.DataFrame([list(expected_pair)], columns=list(TARGETS))
        position = sc2.transform(pair)
        cell = tuple(int(x) for x in grid._assign(position, res=16)[0][0])
        np.testing.assert_allclose([parse_number(s) for s in row[1:3]], pair.to_numpy()[0], atol=1e-12, rtol=0)
        assert row[3] == str(cell) and int(row[4]) == grid.cells_[2][cell].count
        assert int(parse_number(row[5])) == grid.predict(position)[0]
    assert round(364 * hanoi.outside_scenario_share) == 148


def test_report_distinguishes_the_two_conformal_alert_outcomes():
    labels = pd.read_csv(ROOT / "results/predict_all_years.csv")
    core = labels.loc[labels.split.eq("train") & labels.pred_cluster.eq(2), "sd_6_1"]
    q1, q3 = core.quantile([0.25, 0.75])
    fence = q1 - 0.5 * (q3 - q1)
    scored = pd.read_csv(ROOT / "results/regression_conformal_2024.csv")
    history_low = scored.actual_2024.lt(fence)
    published_low = scored.actual_low61_2024
    for outcome in (history_low, published_low):
        assert outcome.sum() == (outcome & scored.alert_lo90_below_train_fence).sum() == 4
    overlap = int((history_low & published_low).sum())
    assert overlap == 2 and scored.alert_lo90_below_train_fence.sum() == 28

    paragraph = next(p.text for p in Document(REPORT_DOCX).paragraphs if p.text.startswith("Hai định nghĩa quan sát 6.1 thấp."))
    assert f"Hai danh sách chung {overlap} tỉnh" in paragraph
    assert ", ".join(scored.loc[history_low, "province_vi"]) in paragraph
    assert ", ".join(scored.loc[published_low, "province_vi"]) in paragraph
    assert paragraph.count("4/28") == paragraph.count("4/4") == 2
