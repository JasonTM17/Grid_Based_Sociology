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
from statistics import median, quantiles
from xml.etree import ElementTree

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
    assert len(code_cells) == 31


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
    assert "Phú Thọ, Đà Nẵng, Bình Định, Ninh Thuận, Vĩnh Long" in out


def test_notebook_explanation_matches_result_tables(final_notebook: dict):
    markdown = "\n".join(
        _cell_source_text(cell) for cell in final_notebook["cells"] if cell["cell_type"] == "markdown"
    )
    with (ROOT / "results/per_year.csv").open(encoding="utf-8-sig", newline="") as table:
        counts = [int(row["n"]) for row in csv.DictReader(table)]
    assert f"`{min(counts)}–{max(counts)}` điểm/năm" in markdown
    assert 'id="thong-ke-sting-2024"' in markdown
    assert "### 6.2 Đối chiếu nhóm STING với nguồn ngoài PAPI" in markdown
    assert "`results/external_validation.csv`" in markdown


def test_main_notebook_intro_omits_repeated_outline_and_guide(final_notebook: dict):
    intro_cell = final_notebook["cells"][0]
    assert intro_cell["cell_type"] == "markdown"
    intro = _cell_source_text(intro_cell)
    assert "| Số quan sát | Dùng để làm gì |" in intro
    assert "https://www.vldb.org/conf/1997/P186.PDF" in intro
    for removed_text in (
        "| Phần | Nội dung |",
        "Số ô trong báo cáo",
        "Restart Kernel → Run All",
        "HUONG_DAN.txt",
        "Phần 6.2 đọc bảng",
        "Nhom15_TienXuLy_PAPI.ipynb",
        "Nhom15_STING_PAPI_MoRong.ipynb",
    ):
        assert removed_text not in intro


def test_2024_notebook_statistics_use_the_observed_points(final_notebook: dict):
    displays = [
        output["data"] for cell in final_notebook["cells"]
        if "papi-2024-statistics" in cell["metadata"].get("tags", [])
        for output in cell["outputs"] if "data" in output
    ]
    markdown = ["".join(data.get("text/markdown", "")) for data in displays]
    group_table = next(text for text in markdown if text.startswith("| Nhóm mô tả"))
    comparison = next(text for text in markdown if "Khoảng Q1–Q3 của 6.1" in text and text.startswith("|"))
    lookup = next("".join(data["text/html"]) for data in displays if "text/html" in data)

    with (ROOT / "results/papi_observed_grid_2024.csv").open(encoding="utf-8-sig", newline="") as source:
        observed = list(csv.DictReader(source))
    with (ROOT / "results/stakeholder_province_summary_2024.csv").open(
        encoding="utf-8-sig", newline="",
    ) as source:
        grouped = list(csv.DictReader(source))

    def rows(text):
        return [[cell.strip() for cell in line.strip("|").split("|")] for line in text.splitlines()[2:]]

    def number(value, digits=3):
        return f"{value:.{digits}f}".replace(".", ",")

    groups = {
        "Trong vùng dày (Cụm 2)": "Vùng lõi ổn định (Cụm 2)",
        "Ngoài vùng dày phía điểm cao": "Biên bứt phá vượt chuẩn",
        "Ngoài vùng dày, 6.1 thấp": "Ưu tiên cải thiện Y tế 6.1",
        "Thiếu dữ liệu 2024": "Thiếu dữ liệu 2024",
    }
    actual_groups = rows(group_table)
    assert {row[0] for row in actual_groups} == set(groups)
    for group, count, share, *_ in actual_groups:
        expected = sum(row["action_group"] == groups[group] for row in grouped)
        assert (int(count), share) == (expected, number(100 * expected / len(observed), 1))
    assert sum(int(row[1]) for row in actual_groups) == len(observed) == 63

    details = ElementTree.fromstring(lookup)
    table_provinces = [
        [cell.text for cell in row.findall("./td")] for row in details.findall("./table/tbody/tr")
    ]
    displayed = {name: (label, grid_cell, count) for name, label, _, _, _, grid_cell, count in table_provinces}
    assert len(table_provinces) == len(displayed) == len(observed)
    assert displayed == {
        row["province_vi"]: (row["cluster"] or "—", row["grid_cell"] or "—", row["reference_count"] or "—")
        for row in observed
    }

    core_61 = [float(row["sd_6_1"]) for row in observed if row["grid_status"] == "in_cluster"]
    q1, _, q3 = quantiles(core_61, n=4, method="inclusive")
    fence = q1 - 0.5 * (q3 - q1)
    table = {metric: values for metric, *values in rows(comparison)}
    for i, status in enumerate(("in_cluster", "sparse_cell")):
        population = [row for row in observed if row["grid_status"] == status]
        n = len(population)
        assert table["Số tỉnh"][i] == str(n)
        for indicator in ("4.2", "6.1"):
            scores = [float(row["sd_" + indicator.replace(".", "_")]) for row in population]
            q1, _, q3 = quantiles(scores, n=4, method="inclusive")
            assert table[f"Trung vị {indicator}"][i] == number(median(scores))
            assert table[f"Khoảng Q1–Q3 của {indicator}"][i] == f"{number(q1)}–{number(q3)}"
        n_low = sum(float(row["sd_6_1"]) < fence for row in population)
        assert table["Tỉnh dưới mốc 6.1"][i] == f"{n_low}/{n} ({number(100 * n_low / n, 1)}%)"


def test_observed_grid_table_distinguishes_empty_and_sparse_cells(final_notebook: dict):
    trace = next(cell for cell in final_notebook["cells"] if "papi-observed-grid" in cell["metadata"].get("tags", []))
    table = next(
        (text for output in trace["outputs"]
         if "Kết quả gán 2024" in (text := "".join(output.get("data", {}).get("text/markdown", "")))),
        "",
    )
    assert table, "Bảng gán năm 2024 cần hiển thị riêng ô rỗng và ô thưa có điểm"
    displayed = {
        name.strip(): int(count)
        for name, count in (line.strip("|").split("|") for line in table.splitlines()[2:])
    }
    with (ROOT / "results/papi_observed_grid_2024.csv").open(encoding="utf-8-sig", newline="") as source:
        observed = list(csv.DictReader(source))
    sparse_counts = [int(row["reference_count"]) for row in observed if row["grid_status"] == "sparse_cell"]
    assert displayed == {
        "Thuộc cụm": sum(row["grid_status"] == "in_cluster" for row in observed),
        "Ô thưa có điểm": sum(count > 0 for count in sparse_counts),
        "Ô rỗng": sparse_counts.count(0),
        "Thiếu chỉ tiêu": sum(row["grid_status"] == "missing_score" for row in observed),
    }
    assert sum(displayed.values()) == len(observed)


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
    assert len(figures) == 1
    maps = next(cell for cell in final_notebook["cells"] if "papi-year-maps" in cell["metadata"].get("tags", []))
    assert sum("image/png" in out.get("data", {}) for out in maps["outputs"]) == 4
    alt = figures[0]["metadata"]["image/png"]["alt"]
    assert "2023 ở ô (13, 9)" in alt and f"2024 ở ô {observed['grid_cell']}" in alt
    caption = outputs[outputs.index(figures[0]) - 1]["data"]["text/markdown"]
    assert "".join(caption).startswith("**Hình 4.1.** Lạng Sơn")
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
