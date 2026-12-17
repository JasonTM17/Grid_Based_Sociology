"""Unified submission dependency closure, checksums, and unsafe-archive negative cases."""

import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

import nbformat as nbf
import pytest

from scripts.common.notebook_checks import notebook_issues
from scripts.deliverables import build_submission_packages as packaging
from scripts.deliverables.build_submission_packages import (
    ANALYSIS_NOTEBOOK,
    EXTENDED_NOTEBOOK,
    MANIFEST_REL,
    PACKAGE_FILES_CATALOG,
    PACKAGE_FIGURES,
    PACKAGE_NAME,
    PACKAGE_RESULTS,
    PACKAGE_SCRIPTS,
    PAPI_REFERENCE_PDF,
    PREPROCESSING_NOTEBOOK,
    PREPROCESSING_SOURCE,
    RAW_REFERENCES,
    REPORT_NAME,
    REPORT_PDF,
    ROOT,
    SLIDES_NAME,
    VISIBLE,
    archive_path,
    build_package,
    check_member,
    instructions,
    package_files,
    replay_notebook,
    verify_package,
)


pytestmark = pytest.mark.slow

# Nhóm kết quả đánh giá sau phân cụm: script, bảng, bản tóm tắt và hình đi kèm gói nộp.
EVALUATION_SCRIPTS = (
    "scripts/analysis/cluster_evaluation.py",
    "scripts/common/cluster_evaluation.py",
)
EVALUATION_RESULTS = (
    "results/cluster_evaluation.md",
    "results/cluster_evaluation_metrics.csv",
    "results/cluster_label_crosstab.csv",
    "results/cluster_silhouette_by_cluster.csv",
    "results/sting_ablation.csv",
    "results/sting_efficiency.csv",
    "results/sting_query_benchmark.csv",
)
EVALUATION_FIGURE = "results/figs/cluster_evaluation.png"
EVALUATION_COMMAND = "python scripts/analysis/cluster_evaluation.py"


def _saved_notebook(name: str) -> dict:
    return json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))


def _code_cell_sources(notebook: dict) -> list[str]:
    sources = []
    for cell in notebook["cells"]:
        if cell["cell_type"] == "code":
            source = cell["source"]
            sources.append("".join(source) if isinstance(source, list) else source)
    return sources


def _notebook_dependencies(notebook: dict) -> set[str]:
    """Tệp trong repo mà các ô mã đọc qua ``ROOT / "..."``, ``results / "..."`` hoặc import từ ``scripts``."""
    dependencies = set()
    for source in _code_cell_sources(notebook):
        for base, relative in re.findall(r'\b(ROOT|results)\s*/\s*"([^"]+)"', source):
            if Path(relative).suffix:
                dependencies.add(relative if base == "ROOT" else f"results/{relative}")
        dependencies.update(
            f"{module.replace('.', '/')}.py"
            for module in re.findall(r"^\s*(?:from|import) (scripts(?:\.\w+)+)\b", source, flags=re.MULTILINE)
        )
    return dependencies


def test_replay_saves_cell_stderr_after_nbconvert_exits_successfully(tmp_path, monkeypatch):
    notebook = tmp_path / "demo.ipynb"
    log = tmp_path / "replay.log"
    cell = nbf.v4.new_code_cell("print('diagnostic')")
    nbf.write(nbf.v4.new_notebook(cells=[cell]), notebook)

    def execute(argv, **kwargs):
        replayed = nbf.read(notebook.with_suffix(".replay-input.ipynb"), as_version=4)
        replayed.cells[0].execution_count = 1
        replayed.cells[0].outputs = [nbf.v4.new_output("stream", name="stdout", text="guard")]
        replayed.cells[1].execution_count = 2
        replayed.cells[1].outputs = [
            nbf.v4.new_output("stream", name="stderr", text="original cell diagnostic\n"),
        ]
        nbf.write(replayed, notebook.with_suffix(".replayed.ipynb"))
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="launcher message")

    monkeypatch.setattr(subprocess, "run", execute)
    with pytest.raises(ValueError, match="stderr"):
        replay_notebook(notebook, "print('guard')", log)
    diagnostic = log.read_text(encoding="utf-8")
    assert "original cell diagnostic" in diagnostic
    assert "stderr ở ô code gốc 1" in diagnostic


@pytest.fixture(scope="module")
def unified_package(tmp_path_factory):
    output = tmp_path_factory.mktemp("submissions")
    return build_package(ROOT, output, "final")


def test_external_data_is_available_offline(unified_package):
    import openpyxl

    with zipfile.ZipFile(unified_package) as archive:
        def read(path):
            return archive.read(f"{PACKAGE_NAME}/data/{path}")

        def records(stem):
            text = read(f"processed/external_{stem}.csv").decode("utf-8-sig")
            return list(csv.DictReader(io.StringIO(text)))

        def original(path):
            data = read("raw/" + path)
            source = path.split("/")[0]
            log = read(f"raw/{source}/PROVENANCE.md").decode("utf-8")
            assert any(Path(path).name in line and hashlib.sha256(data).hexdigest() in line
                       for line in log.splitlines())
            return data

        for source in (
            "odmekong/health/mekong_countries_hospitals_dump.csv",
            "pci/Indicator_PCI2011_EN.xls",
            "pci/Appendix_1_Table_Indicator_PCI2023_VN_web.xlsx",
            "pci/Appendix_1_Table_Indicator_PCI_2024_EN_web.xlsx",
        ):
            original(source)

        wdi = {}
        for code in ("NY.GDP.PCAP.CD", "SH.MED.BEDS.ZS", "SH.XPD.CHEX.GD.ZS", "SP.URB.TOTL.IN.ZS"):
            raw = original(f"worldbank/{code}.csv").decode("utf-8-sig")
            header, row = [r for r in csv.reader(io.StringIO(raw)) if r][-2:]
            assert (row[1], row[3]) == ("VNM", code)
            for year, value in zip(header, row, strict=True):
                if "2010" <= year <= "2024" and value:
                    wdi[code, year] = float(value)
        processed = {(r["indicator_code"], r["year"]): float(r["value"]) for r in records("worldbank_vnm")}
        assert len(wdi) == 52 and wdi == pytest.approx(processed)

        pci = openpyxl.load_workbook(io.BytesIO(read("raw/pci/XepHang_PCI.xlsx")))
        for year, count in ((2011, 63), (2023, 30), (2024, 30)):
            sheet = pci[f"PCI {year}"]
            assert sheet.max_row == 66
            assert sum(cell.value is not None for cell in sheet["B"][3:]) == count
        assert pci["PCI 2023"]["B4"].value == 71.25

        gso = openpyxl.load_workbook(io.BytesIO(read("raw/gso/BangNguon_GSO.xlsx")))
        assert len(gso.sheetnames) == 7
        assert gso["GRDP"]["A5"].value == "Hà Nội" and gso["GRDP"]["H5"].value == 162.92
        poverty = {(r["province_vi"], int(r["year"])): float(r["poverty_rate_pct"])
                   for r in records("poverty_63") if 2017 <= int(r["year"]) <= 2019}
        for title in ("Niên giám 2020", "Niên giám 2021"):
            sheet = gso[title]
            years = [int(c.value) for c in sheet[3][1:]]
            for name, *values in sheet.iter_rows(min_row=4, values_only=True):
                for year, value in zip(years, values, strict=True):
                    assert value == poverty.pop((name, year))
        assert not poverty


def test_unified_archive_includes_all_dependencies_and_excludes_private_material(unified_package):
    manifest = verify_package(unified_package)
    files = {row["path"] for row in manifest["files"]}

    assert not any(p.lower().endswith(".txt") for p in files)
    assert "data/processed/DuLieu_STING_PAPI.xlsx" in files
    assert sum(p.endswith(".xlsx") and p.startswith("data/raw/papi/") for p in files) == 14
    assert {
        REPORT_NAME,
        SLIDES_NAME,
        ANALYSIS_NOTEBOOK,
        EXTENDED_NOTEBOOK,
        PREPROCESSING_NOTEBOOK,
        "app.py",
        "README.md",
        "src/sting.py",
        "src/preprocessing.py",
        "src/high_dim.py",
        "scripts/common/midterm_clustering.py",
        "scripts/common/csv_checks.py",
        "scripts/common/papi_pred_common.py",
        "scripts/common/papi_forecast.py",
        "scripts/common/fig_style.py",
        "scripts/common/notebook_checks.py",
        "scripts/deliverables/demo_smoke.py",
        "scripts/analysis/future_work.py",
        "scripts/analysis/high_dim_sting.py",
        "scripts/analysis/panel_inference.py",
        "scripts/analysis/stakeholder_summary.py",
        "scripts/analysis/dashboard_data.py",
        "results/stakeholder_province_summary_2024.csv",
        "results/stakeholder_summary.md",
        "results/KetQua_STING_PAPI.xlsx",
        "results/future_work.md",
        "results/future_work_backtest.csv",
        "results/future_work_rank.csv",
        "results/future_work_spatial.csv",
        "results/future_work_trajectory.csv",
        "results/supervised_metrics.csv",
        "results/regression_deep_analysis.csv",
        "results/regression_conformal_2024.csv",
        "results/figs/regression_diagnostics_deep.png",
        "results/high_dim_sting.csv",
        "results/high_dim_sting_subspaces.csv",
        "results/figs/high_dim_sting_analysis.png",
        "results/panel_inference.csv",
        "results/panel_inference.md",
        "results/figs/panel_inference_diagnostics.png",
        "results/figs/future_work_overview.png",
        "reports/external_data_expansion.md",
        "reports/huong-dan-dashboard-papi.md",
        "reports/thong-ke-63-tinh-2024.md",
        "data/processed/papi_panel_v1_LOCKED.csv",
        "data/processed/papi_sting_coverage.csv",
        "results/figs/stakeholder_quadrants_2024.png",
        "results/figs/00_synthetic_sting.png",
        "results/figs/papi_zscore_comparison.png",
        "results/figs/papi_forecast_grid.png",
        "results/figs/papi_forecast_values.png",
        "results/predict_all_years.csv",
        "results/papi_observed_grid_2024.csv",
        "models/predict_config.json",
        "models/sting_predict_model.pkl",
        "models/sup_ridge.joblib",
        "data/processed/papi_panel_63_2011_2024.csv",
        "data/processed/external_master_63_2011_2024.csv",
        *EVALUATION_SCRIPTS,
        *EVALUATION_RESULTS,
        EVALUATION_FIGURE,
    } <= files
    roles = {row["path"]: row["role"] for row in manifest["files"]}
    for relative in (*EVALUATION_SCRIPTS, *EVALUATION_RESULTS, EVALUATION_FIGURE):
        assert roles[relative] == PACKAGE_FILES_CATALOG[relative], f"{relative} có mô tả sai trong manifest"

    visible = {
        REPORT_NAME, REPORT_PDF, SLIDES_NAME, ANALYSIS_NOTEBOOK, EXTENDED_NOTEBOOK, PREPROCESSING_NOTEBOOK,
        "app.py", "README.md",
    }
    assert {p for p in files if "/" not in p} == visible
    assert not any(
        p.startswith((".git", ".codex", ".agentkit", "plans/", "study/", "reports/on-tap/", "data/raw/course/", "tests/", "assets/", "results/candidates_"))
        for p in files
    )
    assert {p for p in files if p.startswith("scripts/deliverables/")} == {
        "scripts/deliverables/demo_smoke.py"
    }
    assert not {"DEMO.md", "reports/model_deep_dive.md"} & files
    assert not any(p.lower().endswith((".html", ".htm")) for p in files)
    for stem in (
        "classifier_label_baselines", "cluster_profile", "course_supervised_baselines",
        "preprocessing_audit", "preprocessing_sensitivity", "protocol_sensitivity", "supervised_depth",
    ):
        assert f"results/{stem}.md" not in files
        assert f"results/{stem}.csv" in files
    assert "results/model_improvement_candidates.md" not in files
    assert "pytest.ini" not in files
    assert not any("__pycache__" in p or "probe" in p for p in files)

    bundled_references = {p for p in files if p.endswith((".pdf", ".zip", ".rar"))}
    assert bundled_references == {REPORT_PDF} | {
        path for path in RAW_REFERENCES if path != PAPI_REFERENCE_PDF and (ROOT / path).is_file()
    }

    with zipfile.ZipFile(unified_package) as archive:
        for info in archive.infolist():
            assert info.date_time[0] >= 2020, f"Timestamp lỗi 1980: {info.filename}"
        guide = archive.read(f"{PACKAGE_NAME}/README.md").decode("utf-8")
        assert f"--execute {ANALYSIS_NOTEBOOK}" in guide
        assert f"--execute {EXTENDED_NOTEBOOK}" in guide
        assert "Notebook phân tích mở rộng" in guide
        assert "github.com/jasontm17/" not in guide.casefold()
        assert f"--execute {PREPROCESSING_NOTEBOOK}" in guide
        assert "khách hàng" not in guide.casefold()
        assert "Kính gửi Thầy Lê Minh Tân" in guide
        assert "streamlit run app.py" in guide
        assert "reports/huong-dan-dashboard-papi.md" in guide
        assert EVALUATION_COMMAND in guide
        assert "đánh giá sau phân cụm" in guide
        assert archive.read(f"{PACKAGE_NAME}/{REPORT_NAME}") == (ROOT / "reports" / REPORT_NAME).read_bytes()
        pdf = archive.read(f"{PACKAGE_NAME}/{REPORT_PDF}")
        assert pdf == (ROOT / "reports" / REPORT_PDF).read_bytes()
        assert pdf.startswith(b"%PDF-") and pdf.rstrip().endswith(b"%%EOF")
        assert archive.read(f"{PACKAGE_NAME}/{SLIDES_NAME}") == (ROOT / "slides" / SLIDES_NAME).read_bytes()
        assert archive.read(f"{PACKAGE_NAME}/{ANALYSIS_NOTEBOOK}") == (ROOT / "notebooks" / ANALYSIS_NOTEBOOK).read_bytes()
        assert archive.read(f"{PACKAGE_NAME}/{EXTENDED_NOTEBOOK}") == (ROOT / "notebooks" / EXTENDED_NOTEBOOK).read_bytes()
        assert archive.read(f"{PACKAGE_NAME}/{PREPROCESSING_NOTEBOOK}") == (ROOT / PREPROCESSING_SOURCE).read_bytes()
        assert archive.read(f"{PACKAGE_NAME}/app.py") == (ROOT / "app.py").read_bytes()
        assert not any(name.endswith((".lock", ".txt")) for name in archive.namelist())
        prefix = "python -m pip install "
        pins, = [line.removeprefix(prefix).split() for line in guide.splitlines() if line.startswith(prefix)]
        assert pins == packaging._package_pins(ROOT)
        assert len(pins) == 14 and all(re.fullmatch(r"[a-zA-Z0-9.-]+==[0-9.]+", pin) for pin in pins)
        assert {"tabulate", "streamlit"} <= {pin.split("==")[0] for pin in pins}
        dashboard = archive.read(f"{PACKAGE_NAME}/reports/huong-dan-dashboard-papi.md").decode()
        assert "requirements.lock" not in guide + dashboard


def test_excel_views_cover_only_submission_csv_files(unified_package):
    with zipfile.ZipFile(unified_package) as archive:
        prefix = f"{PACKAGE_NAME}/"
        assert not any("/CSV_Excel_VN/" in name for name in archive.namelist())
        views = {name.removeprefix(prefix) for name in archive.namelist() if name.endswith("_Excel.csv")}
        assert views == {
            "data/Excel/" + p.removeprefix("data/").removesuffix(".csv") + "_Excel.csv"
            for p in PACKAGE_FILES_CATALOG if p.endswith(".csv")
        }
        for group, count in (("processed", 12), ("raw", 8), ("results", 45)):
            assert sum(p.startswith(f"data/Excel/{group}/") for p in views) == count
        for path in views:
            data = archive.read(prefix + path)
            assert data.startswith(b"\xef\xbb\xbf")
            rows = csv.reader(io.StringIO(data.decode("utf-8-sig")), delimiter=";", strict=True)
            headers = next(rows)
            assert len(headers) > 1 and all(len(row) == len(headers) for row in rows)
        panel = archive.read(prefix + "data/Excel/processed/papi_panel_63_2011_2024_Excel.csv")
        rows = list(csv.reader(io.StringIO(panel.decode("utf-8-sig")), delimiter=";"))
        assert (len(rows), len(rows[0])) == (883, 41)
        assert rows[1][2:5] == ["Hà Nội", "2011", "5,76248"]


def test_processed_excel_matches_every_packaged_csv(unified_package):
    from openpyxl import load_workbook

    from scripts.deliverables.build_processed_workbook import BOOK, TABLES

    folder = f"{PACKAGE_NAME}/data/processed/"
    with zipfile.ZipFile(unified_package) as archive:
        paths = {p for p in archive.namelist() if p.startswith(folder) and p.endswith(".csv")}
        assert len(paths) == 12
        assert paths == {f"{folder}{stem}.csv" for _, stem, _ in TABLES}
        book = load_workbook(io.BytesIO(archive.read(folder + BOOK)), read_only=True)
        try:
            assert book.sheetnames == ["Mục lục", *(title for title, _, _ in TABLES)]
            for title, stem, _ in TABLES:
                raw = archive.read(f"{folder}{stem}.csv").decode("utf-8-sig")
                headers, *rows = csv.reader(io.StringIO(raw), strict=True)
                sheet = book[title]
                assert (sheet.max_row, sheet.max_column) == (len(rows) + 2, len(headers))
                cell_rows = sheet.iter_rows(min_row=2, values_only=True)
                assert list(next(cell_rows)) == headers
                for row, cells in zip(rows, cell_rows, strict=True):
                    for source, value in zip(row, cells, strict=True):
                        if source == "":
                            assert value is None
                        elif source in ("True", "False"):
                            assert value is (source == "True")
                        elif re.fullmatch(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", source):
                            assert type(value) in (int, float)
                            assert math.isclose(value, float(source), rel_tol=1e-14, abs_tol=1e-15)
                        else:
                            assert value == source
        finally:
            book.close()


def test_post_clustering_evaluation_group_is_complete_in_the_catalog():
    assert len(PACKAGE_SCRIPTS) == 42
    assert "analysis/sting_walkthrough" in PACKAGE_SCRIPTS
    assert "common/papi_quality" in PACKAGE_SCRIPTS
    assert len(PACKAGE_RESULTS) == 61
    assert "sting_stability_2024.csv" in PACKAGE_RESULTS
    stability = "results/sting_stability_2024.csv"
    assert stability in PACKAGE_FILES_CATALOG
    assert archive_path(stability) == stability
    assert (ROOT / stability).is_file()
    assert len(PACKAGE_FIGURES) == 25
    # Các hình xuất bổ sung vẫn được giữ trong kho và có thể dựng lại từ mã nguồn.
    optional_figures = {
        "course_confusion_matrix",
        "deep_cluster_profile",
        "kmeans_elbow",
        "protocol_sensitivity_grid",
        "sting_grid_levels",
        "supervised_importance",
        "supervised_learning_curve",
    }
    assert optional_figures.isdisjoint(PACKAGE_FIGURES)
    assert all(f"results/figs/{name}.png" not in PACKAGE_FILES_CATALOG for name in optional_figures)
    assert {"common/cluster_evaluation", "analysis/cluster_evaluation"} <= set(PACKAGE_SCRIPTS)
    assert "cluster_evaluation" in PACKAGE_FIGURES
    assert {Path(relative).name for relative in EVALUATION_RESULTS} <= set(PACKAGE_RESULTS)
    generic_roles = {
        "Mã tái lập dữ liệu, phân tích, hình vẽ và dashboard",
        "Bảng kết quả thực nghiệm và thống kê bàn giao",
        "Hình minh họa trong báo cáo, slide và notebook",
    }
    for relative in (*EVALUATION_SCRIPTS, *EVALUATION_RESULTS, EVALUATION_FIGURE):
        assert (ROOT / relative).is_file(), f"Thiếu {relative} trong repo"
        assert PACKAGE_FILES_CATALOG[relative] not in generic_roles, f"{relative} chưa có mô tả riêng"
        assert archive_path(relative) == relative


@pytest.mark.parametrize(
    "notebook_name", (PREPROCESSING_NOTEBOOK, ANALYSIS_NOTEBOOK, EXTENDED_NOTEBOOK)
)
def test_notebooks_only_read_and_import_files_that_the_zip_carries(notebook_name):
    missing = _notebook_dependencies(_saved_notebook(notebook_name)) - PACKAGE_FILES_CATALOG.keys()
    assert not missing, f"{notebook_name} phụ thuộc tệp không có trong gói: {sorted(missing)}"


def test_evaluation_tables_and_shared_metrics_module_are_read_by_the_notebooks():
    dependencies = {
        name: _notebook_dependencies(_saved_notebook(name))
        for name in (ANALYSIS_NOTEBOOK, EXTENDED_NOTEBOOK)
    }
    evaluation_tables = {relative for relative in EVALUATION_RESULTS if relative.endswith(".csv")}
    assert "scripts/common/cluster_evaluation.py" in dependencies[ANALYSIS_NOTEBOOK]
    assert evaluation_tables <= dependencies[ANALYSIS_NOTEBOOK] | dependencies[EXTENDED_NOTEBOOK]


def test_guide_documents_post_clustering_evaluation_with_the_real_script_syntax():
    guide = instructions()
    script = (ROOT / "scripts/analysis/cluster_evaluation.py").read_text(encoding="utf-8")
    assert EVALUATION_COMMAND in guide
    assert "đánh giá sau phân cụm" in guide
    quick, rebuild = guide.split("3. TÁI LẬP SỐ LIỆU", 1)
    assert "demo_smoke.py" in quick and quick.count("python -m nbconvert") == 3
    assert "bản sao" in rebuild and "checksum" in rebuild and "--skip-timing" in rebuild
    assert quick.index("demo_smoke.py") < quick.index("python -m streamlit run app.py")
    for relative in (*EVALUATION_SCRIPTS, *EVALUATION_RESULTS, EVALUATION_FIGURE):
        assert relative in guide, f"README.md chưa nhắc {relative}"
    for option in ("--skip-timing", "--with-excel"):
        assert option in guide and f'"{option}"' in script


def test_guide_code_cell_counts_match_saved_notebooks():
    guide = " ".join(instructions().split())
    counts = {
        name: sum(cell["cell_type"] == "code" for cell in _saved_notebook(name)["cells"])
        for name in (PREPROCESSING_NOTEBOOK, ANALYSIS_NOTEBOOK, EXTENDED_NOTEBOOK)
    }
    assert f"({counts[ANALYSIS_NOTEBOOK]} ô mã)" in guide
    assert f"({counts[EXTENDED_NOTEBOOK]} ô mã, gồm khởi tạo)" in guide
    assert (
        f"{counts[ANALYSIS_NOTEBOOK]} ô thuộc notebook chính, "
        f"{counts[EXTENDED_NOTEBOOK]} ô thuộc notebook phân tích mở rộng và "
        f"{counts[PREPROCESSING_NOTEBOOK]} ô thuộc notebook tiền xử lý."
    ) in guide


def test_demo_command_runs_from_extracted_zip_and_detects_changed_evidence(unified_package, tmp_path):
    with zipfile.ZipFile(unified_package) as archive:
        archive.extractall(tmp_path)
    package = tmp_path / PACKAGE_NAME
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "MPLBACKEND"}}

    def run_demo():
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", "scripts/deliverables/demo_smoke.py"],
            cwd=package, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60,
        )

    result = run_demo()
    assert result.returncode == 0, result.stdout + result.stderr
    assert "[PASS] checksum goi giai nen" in result.stdout
    assert "[PASS] Nhom15_STING_PAPI.pptx mo duoc 12 trang" in result.stdout
    evidence = package / "results/future_work_rank.csv"
    evidence.write_bytes(evidence.read_bytes() + b"\nchanged evidence\n")
    result = run_demo()
    assert result.returncode == 1, result.stdout + result.stderr
    assert "[FAIL] checksum goi giai nen" in result.stdout
    assert "results/future_work_rank.csv" in result.stdout


def test_failed_reverification_removes_previous_pass_receipt(tmp_path, monkeypatch):
    receipt = tmp_path / "verification.json"
    receipt.write_text('{"status": "PASS", "sha256": "old-archive"}', encoding="utf-8")

    def fail_replay(*args):
        raise RuntimeError("notebook replay failed")

    monkeypatch.setattr(packaging, "replay_package", fail_replay)
    monkeypatch.setattr(sys, "argv", ["build_submission_packages.py", "--verify", "--output-dir", str(tmp_path)])
    with pytest.raises(RuntimeError, match="notebook replay failed"):
        packaging.main()
    assert not receipt.exists()


def test_default_package_omits_reference_pdf_and_keeps_replication_zip(unified_package):
    replication_zip = "data/raw/mendeley/mendeley_replication.zip"
    assert (ROOT / PAPI_REFERENCE_PDF).is_file(), "Canonical reference PDF must remain in the repository"
    sources = package_files(ROOT)
    assert PAPI_REFERENCE_PDF not in sources
    assert replication_zip in sources
    assert PAPI_REFERENCE_PDF in package_files(ROOT, include_reference_pdf=True)
    with zipfile.ZipFile(unified_package) as archive:
        assert f"{PACKAGE_NAME}/{PAPI_REFERENCE_PDF}" not in archive.namelist()
        assert archive.read(f"{PACKAGE_NAME}/{replication_zip}") == (ROOT / replication_zip).read_bytes()
        guide = archive.read(f"{PACKAGE_NAME}/README.md").decode("utf-8")
        assert "Gói mặc định không kèm PDF báo cáo PAPI 2024" in guide
        assert "--include-reference-pdf" in guide
        assert f"Bản nguồn vẫn được giữ trong repo:\n{PAPI_REFERENCE_PDF}\n" in guide


def test_reference_pdf_can_be_explicitly_included_without_replication_zip(tmp_path):
    present = PAPI_REFERENCE_PDF
    checkout = tmp_path / "checkout"
    for relative in (*PACKAGE_FILES_CATALOG, "requirements.txt", present):
        destination = checkout / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, destination)

    path = build_package(checkout, tmp_path / "submissions", "final", include_reference_pdf=True)
    manifest = verify_package(path)
    sources = {row["path"] for row in manifest["files"]}
    assert sources.intersection(RAW_REFERENCES) == {present}
    with zipfile.ZipFile(path) as archive:
        guide = archive.read(f"{PACKAGE_NAME}/README.md").decode("utf-8")
        assert present in guide and "mendeley_replication.zip" not in guide
        assert "Gói mặc định không kèm PDF báo cáo PAPI 2024" not in guide


def test_delivered_zip_matches_sources_notebooks_and_loose_mirror():
    delivered_zip = ROOT / "submissions" / f"{PACKAGE_NAME}.zip"
    loose_dir = ROOT / "submissions" / PACKAGE_NAME
    assert delivered_zip.is_file(), "Thiếu submissions/Nhom15_STING_PAPI.zip"
    assert loose_dir.is_dir(), "Thiếu submissions/Nhom15_STING_PAPI/"

    for stale in ("01-giua-ky", "02-cuoi-ky", "03-tien-xu-ly-papi", "Nhom15_GiuaKy_STING_PAPI.zip", "Nhom15_CuoiKy_STING_PAPI.zip"):
        assert not (ROOT / "submissions" / stale).exists(), f"Còn tệp cũ {stale}"
    assert not (ROOT / "study").exists(), "Thư mục study/ chưa được xóa"

    manifest = verify_package(delivered_zip)
    with zipfile.ZipFile(delivered_zip) as archive:
        for src_rel, dest_name in VISIBLE.items():
            assert archive.read(f"{PACKAGE_NAME}/{dest_name}") == (ROOT / src_rel).read_bytes()
            assert (loose_dir / dest_name).read_bytes() == (ROOT / src_rel).read_bytes()
        for src_rel in PACKAGE_FILES_CATALOG:
            pkg_rel = archive_path(src_rel)
            assert archive.read(f"{PACKAGE_NAME}/{pkg_rel}") == (ROOT / src_rel).read_bytes(), (
                f"{pkg_rel} trong ZIP lệch bản gốc {src_rel}"
            )
        lock_notes = archive.read(f"{PACKAGE_NAME}/reports/panel_lock.md").decode("utf-8")
        locked_hash = re.search(r"^- SHA-256: `([a-fA-F0-9]{64})`", lock_notes, re.MULTILINE)
        locked_panel = archive.read(f"{PACKAGE_NAME}/data/processed/papi_panel_v1_LOCKED.csv")
        assert locked_hash and hashlib.sha256(locked_panel).hexdigest() == locked_hash.group(1).lower()
        for row in manifest["files"]:
            p = row["path"]
            assert (loose_dir / p).is_file(), f"Thiếu {p} trong loose mirror"
            assert (loose_dir / p).read_bytes() == archive.read(f"{PACKAGE_NAME}/{p}")
        references = tuple(
            relative for relative in RAW_REFERENCES if f"{PACKAGE_NAME}/{relative}" in archive.namelist()
        )
        guide = archive.read(f"{PACKAGE_NAME}/README.md").decode("utf-8")
        assert guide == instructions(source_references=references)
        preprocessing = json.loads(archive.read(f"{PACKAGE_NAME}/{PREPROCESSING_NOTEBOOK}"))
        sensitivity = next(
            output["data"]
            for cell in preprocessing["cells"]
            for output in cell.get("outputs", [])
            if "Chênh so với A" in "".join(output.get("data", {}).get("text/html", ""))
        )
        for mime in ("text/plain", "text/html"):
            rendered = "".join(sensitivity[mime])
            assert "Thước đo CV" in rendered
            assert "Chênh lệch nhỏ" in rendered
            assert "không khác biệt" not in rendered


@pytest.mark.parametrize("name", ["../escape", "/absolute", "root/../escape", "C:/escape", "root\\escape", "root//duplicate"])
def test_unsafe_member_paths_are_rejected(name):
    with pytest.raises(ValueError):
        check_member(name)


def _rewrite(source: Path, target: Path, transform):
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w") as new:
        for entry in old.infolist():
            data = transform(entry.filename, old.read(entry))
            if data is not None:
                new.writestr(entry, data)


def test_removed_dependency_is_rejected(unified_package, tmp_path):
    broken = tmp_path / "missing.zip"
    _rewrite(
        unified_package,
        broken,
        lambda name, data: None if name.endswith("/scripts/supervised/predict_supervised.py") else data,
    )
    with pytest.raises(ValueError, match="manifest"):
        verify_package(broken)


def test_extra_file_is_rejected_even_when_listed_in_manifest(unified_package, tmp_path):
    extra_path = "results/working-notes.log"
    contents = b"temporary notes"
    broken = tmp_path / "extra.zip"
    with zipfile.ZipFile(unified_package) as original, zipfile.ZipFile(broken, "w") as archive:
        for entry in original.infolist():
            data = original.read(entry)
            if entry.filename == f"{PACKAGE_NAME}/{MANIFEST_REL}":
                manifest = json.loads(data)
                manifest["files"].append(
                    {
                        "path": extra_path,
                        "bytes": len(contents),
                        "sha256": hashlib.sha256(contents).hexdigest(),
                        "role": "unrelated working file",
                    }
                )
                data = json.dumps(manifest).encode("utf-8")
            archive.writestr(entry, data)
        extra_info = zipfile.ZipInfo(f"{PACKAGE_NAME}/{extra_path}", date_time=(2026, 11, 21, 12, 0, 0))
        archive.writestr(extra_info, contents)
    with pytest.raises(ValueError, match="lệch danh mục"):
        verify_package(broken)


def test_corrupted_data_is_rejected(unified_package, tmp_path):
    broken = tmp_path / "corrupt.zip"
    _rewrite(
        unified_package,
        broken,
        lambda name, data: data + b"\nchanged" if name.endswith("/src/sting.py") else data,
    )
    with pytest.raises(ValueError, match="Checksum"):
        verify_package(broken)


@pytest.mark.parametrize("damage", ["short_row", "semicolon_delimiter", "excel_mismatch"])
def test_malformed_csv_is_rejected_even_with_valid_checksum(unified_package, tmp_path, damage):
    broken = tmp_path / "malformed.zip"
    path = "results/predict_all_years.csv"
    if damage == "excel_mismatch":
        path = "data/Excel/results/predict_all_years_Excel.csv"
    with zipfile.ZipFile(unified_package) as original:
        contents = original.read(f"{PACKAGE_NAME}/{path}")
    if damage == "short_row":
        contents += b"2024,46\n"
    elif damage == "excel_mismatch":
        contents = contents.replace(b"2024", b"2099", 1)
        assert b"2099" in contents
    else:
        with io.StringIO(contents.decode("utf-8-sig"), newline="") as source, io.StringIO(newline="") as result:
            csv.writer(result, delimiter=";", lineterminator="\n").writerows(csv.reader(source))
            contents = result.getvalue().encode("utf-8-sig")

    def replace(name, data):
        if name == f"{PACKAGE_NAME}/{path}":
            return contents
        if name == f"{PACKAGE_NAME}/{MANIFEST_REL}":
            manifest = json.loads(data)
            row = next(entry for entry in manifest["files"] if entry["path"] == path)
            row.update(bytes=len(contents), sha256=hashlib.sha256(contents).hexdigest())
            return json.dumps(manifest).encode("utf-8")
        return data

    _rewrite(unified_package, broken, replace)
    with pytest.raises(ValueError, match=path):
        verify_package(broken)


def test_missing_input_is_reported_before_build(tmp_path):
    with pytest.raises(FileNotFoundError, match="dependency"):
        package_files(tmp_path)


def test_report_copy_keeps_the_graded_archive_filename(tmp_path):
    replacement = tmp_path / "formatted.docx"
    replacement.write_bytes((ROOT / "reports" / REPORT_NAME).read_bytes())
    with zipfile.ZipFile(replacement, "a") as document:
        document.comment = b"alternate formatted report"
    archive = build_package(ROOT, tmp_path / "output", "final", report_source=replacement)
    manifest = verify_package(archive)
    assert manifest["report_source"] == "formatted.docx"
    with zipfile.ZipFile(archive) as packaged:
        assert packaged.read(f"{PACKAGE_NAME}/{REPORT_NAME}") == replacement.read_bytes()
        assert not any(p.endswith("formatted.docx") for p in packaged.namelist())


def test_reject_report_with_empty_caption_catalogs(tmp_path):
    draft = tmp_path / "empty-catalogs.docx"
    _rewrite(
        ROOT / "reports" / REPORT_NAME,
        draft,
        lambda name, data: data.replace(b'w:val="TableofFigures"', b'w:val="Normal"')
        if name == "word/document.xml"
        else data,
    )
    with pytest.raises(ValueError, match="danh mục Word chưa đầy đủ"):
        build_package(ROOT, tmp_path / "output", "final", report_source=draft)


def test_report_verification_requires_matching_caption_titles(tmp_path):
    from xml.etree import ElementTree

    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    source = ROOT / "reports" / REPORT_NAME
    altered = tmp_path / "stale-catalog.docx"

    def stale_caption(name, data):
        if name != "word/document.xml":
            return data
        document = ElementTree.fromstring(data)
        for paragraph in document.findall(".//w:p", ns):
            style = paragraph.find("w:pPr/w:pStyle", ns)
            if style is None or style.get(f"{{{ns['w']}}}val") != "TableofFigures":
                continue
            runs = paragraph.findall(".//w:t", ns)
            next(run for run in runs if (run.text or "").strip()).text += " Sai tiêu đề "
            return ElementTree.tostring(document, encoding="utf-8")
        pytest.fail("The reference report has no figure catalog.")

    packaging.verify_report_fields(source.read_bytes())
    _rewrite(source, altered, stale_caption)
    with pytest.raises(ValueError, match="danh mục Word chưa đầy đủ"):
        packaging.verify_report_fields(altered.read_bytes())


def test_failed_archive_write_keeps_previous_package(tmp_path, monkeypatch):
    target = tmp_path / f"{PACKAGE_NAME}.zip"
    target.write_bytes(b"previous package")

    def fail(*args, **kwargs):
        raise OSError("write interrupted")

    monkeypatch.setattr(zipfile.ZipFile, "writestr", fail)
    with pytest.raises(OSError, match="write interrupted"):
        build_package(ROOT, tmp_path)
    assert target.read_bytes() == b"previous package"


def test_failed_unpack_keeps_previous_mirror(tmp_path):
    mirror = tmp_path / PACKAGE_NAME
    mirror.mkdir()
    prior = mirror / "README.md"
    prior.write_text("previous mirror", encoding="utf-8")
    broken = tmp_path / "broken.zip"
    broken.write_bytes(b"not an archive")
    with pytest.raises(zipfile.BadZipFile):
        packaging.sync_loose_deliverable(broken, tmp_path)
    assert prior.read_text(encoding="utf-8") == "previous mirror"


def test_preprocessing_rebuilds_master_and_audit_from_extracted_package(unified_package, tmp_path):
    with zipfile.ZipFile(unified_package) as archive:
        archive.extractall(tmp_path)
    package = tmp_path / PACKAGE_NAME
    master = package / "data/processed/external_master_63_2011_2024.csv"
    saved_master = master.rename(tmp_path / master.name)
    (package / "results/preprocessing_audit.csv").unlink()
    (package / "results/preprocessing_sensitivity.csv").unlink()
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "MPLBACKEND"}}
    for script in ("build_external_master", "preprocessing_audit", "preprocessing_sensitivity"):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", f"scripts/data/{script}.py"],
            cwd=package,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        assert result.returncode == 0, result.stderr

    assert master.read_bytes() == saved_master.read_bytes()
    assert (package / "results/preprocessing_audit.csv").read_bytes() == (
        ROOT / "results/preprocessing_audit.csv"
    ).read_bytes()


def test_standalone_folder_runs_panel_and_preprocessing_notebook(tmp_path):
    standalone = tmp_path / PACKAGE_NAME
    shutil.copytree(ROOT / "submissions" / PACKAGE_NAME, standalone)
    panel = standalone / "data/processed/papi_panel_63_2011_2024.csv"
    saved_panel = panel.read_bytes()
    metadata = standalone / "data/processed/papi_panel_scale_metadata.csv"
    saved_metadata = metadata.read_bytes()
    panel.unlink()
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "MPLBACKEND"}}
    for cmd in (
        ["scripts/data/build_panel.py"],
        ["scripts/data/check_data.py"],
        ["scripts/data/build_scale_metadata.py"],
        ["scripts/data/preprocessing_audit.py"],
        ["scripts/data/crosscheck_mendeley.py"],
    ):
        proc = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", *cmd],
            cwd=standalone,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        assert proc.returncode == 0, proc.stderr
    assert panel.read_bytes() == saved_panel
    assert metadata.read_bytes() == saved_metadata

    nb_copy = standalone / PREPROCESSING_NOTEBOOK
    nb = nbf.read(nb_copy, as_version=4)
    for cell in nb.cells:
        if cell.cell_type == "code":
            cell.execution_count = None
            cell.outputs = []
    nbf.write(nb, nb_copy)
    proc = subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "nbconvert",
            "--to",
            "notebook",
            "--execute",
            "--inplace",
            nb_copy.name,
            "--ExecutePreprocessor.timeout=180",
        ],
        cwd=standalone,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=240,
    )
    assert proc.returncode == 0, proc.stderr
    executed = nbf.read(nb_copy, as_version=4)
    assert sum(c.cell_type == "code" for c in executed.cells) == 9
    assert (
        sum(
            1
            for c in executed.cells
            if c.cell_type == "code"
            for out in c.get("outputs", [])
            if isinstance(out.get("data"), dict) and "image/png" in out["data"]
        )
        == 3
    )
    assert notebook_issues(executed) == []
