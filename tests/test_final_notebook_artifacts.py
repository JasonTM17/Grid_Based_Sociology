"""Gate artifact notebook thống nhất: ``notebooks/Nhom15_STING_PAPI.ipynb``.

Notebook đã execute phải có output ở mọi ô code, không lỗi, không stderr, không dòng
cảnh báo trong output và không lệnh bỏ qua cảnh báo. Các hàm ``check_*`` tách riêng
để test artifact thật và bản sao đột biến trong RAM — không sửa file tracked.

Chạy: python -m pytest tests/test_final_notebook_artifacts.py -q
"""

from __future__ import annotations

import copy
import csv
import json
import re
from pathlib import Path
from statistics import median

import pytest

ROOT = Path(__file__).resolve().parents[1]
FINAL_NOTEBOOK = ROOT / "notebooks" / "Nhom15_STING_PAPI.ipynb"

_IGNORE_PATTERNS = (
    re.compile(r"""filterwarnings\s*\(\s*['"]ignore['"]""", re.IGNORECASE),
    re.compile(r"""simplefilter\s*\(\s*['"]ignore['"]""", re.IGNORECASE),
)
_WARNING_LINE_RE = re.compile(
    r"(?m)^.*\b(?:UserWarning|DeprecationWarning|FutureWarning|RuntimeWarning|"
    r"ResourceWarning|SyntaxWarning|PendingDeprecationWarning)\b.*$"
)


def _cell_source_text(cell: dict) -> str:
    raw = cell.get("source", "")
    if isinstance(raw, list):
        return "".join(raw)
    return str(raw)


def _output_text(output: dict) -> str:
    """Gộp text của một output (stream/list hoặc text/plain)."""
    if output.get("output_type") == "stream":
        text = output.get("text", "")
    else:
        data = output.get("data") or {}
        text = data.get("text/plain", "")
    if isinstance(text, list):
        return "".join(text)
    return str(text)


def notebook_output_text(nb: dict) -> str:
    """Ghép mọi stdout / text/plain đã lưu (bỏ qua output ảnh)."""
    chunks = [
        _output_text(output)
        for cell in nb.get("cells", [])
        if cell.get("cell_type") == "code"
        for output in cell.get("outputs") or []
    ]
    return "\n".join(chunk for chunk in chunks if chunk)


def check_executed_notebook(nb: dict) -> list[str]:
    """Trả về danh sách lỗi (rỗng = hợp lệ)."""
    violations: list[str] = []
    code_cells = [c for c in nb.get("cells", []) if c.get("cell_type") == "code"]
    if not code_cells:
        violations.append("notebook không có ô code")
        return violations

    for index, cell in enumerate(code_cells):
        source = _cell_source_text(cell)
        for pattern in _IGNORE_PATTERNS:
            if pattern.search(source):
                violations.append(
                    f"ô code #{index}: nguồn chứa lệnh bỏ qua cảnh báo ({pattern.pattern})"
                )

        outputs = cell.get("outputs")
        if not outputs:
            violations.append(f"ô code #{index}: không có output đã lưu")
            continue

        for output in outputs:
            if output.get("output_type") == "error":
                violations.append(f"ô code #{index}: output_type=error")
            if output.get("output_type") == "stream" and output.get("name") == "stderr":
                violations.append(f"ô code #{index}: có stderr stream")

    warning_lines = _WARNING_LINE_RE.findall(notebook_output_text(nb))
    for line in warning_lines:
        violations.append(f"output chứa dòng cảnh báo: {line.strip()[:120]}")
    return violations


@pytest.fixture(scope="module")
def final_notebook() -> dict:
    assert FINAL_NOTEBOOK.is_file(), "thiếu notebooks/Nhom15_STING_PAPI.ipynb"
    return json.loads(FINAL_NOTEBOOK.read_text(encoding="utf-8"))


def test_final_notebook_executed(final_notebook: dict):
    violations = check_executed_notebook(final_notebook)
    assert not violations, "\n".join(violations)


def test_final_notebook_has_code_cells(final_notebook: dict):
    code_cells = [
        cell for cell in final_notebook.get("cells", []) if cell.get("cell_type") == "code"
    ]
    assert len(code_cells) >= 15, f"chỉ có {len(code_cells)} ô code"


def test_final_notebook_skips_incomplete_loose_folder(final_notebook, tmp_path, monkeypatch):
    root = tmp_path / "Đồ án PAPI"
    loose = root / "submissions/Nhom15_STING_PAPI"
    for relative in (
        "src/sting.py",
        "src/preprocessing.py",
        "scripts/common/midterm_clustering.py",
        "data/processed/papi_panel_63_2011_2024.csv",
        "models/predict_config.json",
        "submissions/Nhom15_STING_PAPI/src/sting.py",
        "submissions/Nhom15_STING_PAPI/src/preprocessing.py",
    ):
        marker = root / relative
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()

    monkeypatch.chdir(loose)
    setup = next(cell for cell in final_notebook["cells"] if cell["cell_type"] == "code")
    finder = _cell_source_text(setup).split("ROOT = _find_project_root()", 1)[0]
    namespace = {}
    exec(finder, namespace)
    assert namespace["_find_project_root"]() == root


def test_per_year_summary_matches_published_clusters(final_notebook: dict):
    with (ROOT / "results" / "per_year.csv").open(encoding="utf-8-sig", newline="") as table:
        rows = list(csv.DictReader(table))
    single_cluster_years = sum(row["k"] == "1" for row in rows)
    summary = f"{single_cluster_years}/{len(rows)} năm có một cụm"
    out = notebook_output_text(final_notebook)
    assert summary in out
    assert "Ngoài vùng dày, phía điểm cao" in out
    assert "Ngoài vùng dày, điểm 6.1 thấp" in out
    assert "Phú Thọ, Đà Nẵng, Bình Định, Ninh Thuận, Vĩnh Long" in out


def test_notebook_explanation_matches_result_tables(final_notebook: dict):
    markdown = "\n".join(
        _cell_source_text(cell) for cell in final_notebook["cells"] if cell["cell_type"] == "markdown"
    )
    with (ROOT / "results/per_year.csv").open(encoding="utf-8-sig", newline="") as table:
        counts = [int(row["n"]) for row in csv.DictReader(table)]
    with (ROOT / "results/stakeholder_province_summary_2024.csv").open(
        encoding="utf-8-sig", newline=""
    ) as table:
        low_health = [
            float(row["sd_6_1"]) for row in csv.DictReader(table)
            if row["action_group"] == "Ưu tiên cải thiện Y tế 6.1"
        ]
    displayed_median = f"{median(low_health):.4f}".replace(".", ",")
    assert f"`{min(counts)}–{max(counts)}` điểm/năm" in markdown
    assert f"Med 6.1≈{displayed_median}" in markdown
    assert "đọc bảng và hình kết quả đã tính sẵn" in markdown


def test_reference_grid_trace_matches_published_assignment(final_notebook: dict):
    trace = next(
        (cell for cell in final_notebook["cells"] if "papi-reference-grid-trace" in cell.get("metadata", {}).get("tags", [])),
        None,
    )
    assert trace is not None, "thiếu ô truy vết Lạng Sơn trên lưới tham chiếu"
    outputs = trace["outputs"]
    table = next(
        "".join(output["data"]["text/markdown"])
        for output in outputs
        if "Vị trí chia ô u" in "".join(output.get("data", {}).get("text/markdown", ""))
    )
    trace_rows = {
        parts[0]: tuple(parts[-3:])
        for line in table.splitlines()
        if (parts := [part.strip() for part in line.strip("|").split("|")])[0] in {"2023", "2024"}
    }
    with (ROOT / "results/papi_observed_grid_2024.csv").open(encoding="utf-8-sig", newline="") as source:
        observed = next(row for row in csv.DictReader(source) if row["province_vi"] == "Lạng Sơn")
    assert trace_rows == {
        "2023": ("(13, 9)", "2", "-1"),
        "2024": (observed["grid_cell"], observed["reference_count"], observed["cluster"]),
    }
    figures = [output for output in outputs if "image/png" in output.get("data", {})]
    assert len(figures) == 5
    alt = figures[0]["metadata"]["image/png"]["alt"]
    assert "2023 ở ô (13, 9)" in alt and f"2024 ở ô {observed['grid_cell']}" in alt
    assert "Trên lưới mô tả 2011–2024, Lạng Sơn 2024 vào ô (12, 10) có 17 quan sát" in notebook_output_text(final_notebook)


def test_gate_detects_stderr_in_memory(final_notebook: dict):
    """Đột biến RAM: thêm stderr stream phải làm gate đỏ."""
    mutant = copy.deepcopy(final_notebook)
    for cell in mutant.get("cells", []):
        if cell.get("cell_type") == "code":
            cell.setdefault("outputs", []).append(
                {"output_type": "stream", "name": "stderr", "text": ["cố ý"]}
            )
            break
    else:
        pytest.fail("notebook không có ô code để đột biến")

    violations = check_executed_notebook(mutant)
    assert any("stderr" in message for message in violations)


def test_gate_detects_warning_text_in_memory(final_notebook: dict):
    """Đột biến RAM: dòng 'UserWarning' trong stdout phải làm gate đỏ."""
    mutant = copy.deepcopy(final_notebook)
    for cell in mutant.get("cells", []):
        if cell.get("cell_type") == "code":
            cell.setdefault("outputs", []).append(
                {
                    "output_type": "stream",
                    "name": "stdout",
                    "text": ["cố ý\nUserWarning: cảnh báo giả lập\n"],
                }
            )
            break
    else:
        pytest.fail("notebook không có ô code để đột biến")

    violations = check_executed_notebook(mutant)
    assert any("dòng cảnh báo" in message for message in violations)


def test_gate_detects_filterwarnings_in_memory(final_notebook: dict):
    mutant = copy.deepcopy(final_notebook)
    for cell in mutant.get("cells", []):
        if cell.get("cell_type") == "code":
            cell["source"] = [
                'import warnings\nwarnings.filterwarnings("ignore")\n'
            ] + list(cell.get("source", []))
            cell["outputs"] = [{"output_type": "stream", "name": "stdout", "text": "ok\n"}]
            break
    else:
        pytest.fail("notebook không có ô code để đột biến")

    violations = check_executed_notebook(mutant)
    assert any("bỏ qua cảnh báo" in message for message in violations)


def test_gate_detects_missing_output_in_memory(final_notebook: dict):
    mutant = copy.deepcopy(final_notebook)
    for cell in mutant.get("cells", []):
        if cell.get("cell_type") == "code":
            cell["outputs"] = []
            break
    violations = check_executed_notebook(mutant)
    assert any("không có output" in message for message in violations)


def test_gate_detects_error_output_in_memory(final_notebook: dict):
    mutant = copy.deepcopy(final_notebook)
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

    violations = check_executed_notebook(mutant)
    assert any("output_type=error" in message for message in violations)
