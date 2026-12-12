"""Regression checks for the PAPI tables used by all three notebooks."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts.common.papi_quality import (
    PANEL, check_panel, check_sting_exports, load_checked_panel, read_table, yearly_coverage,
)
from scripts.data.check_data import main, scale_audit

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def panel():
    return read_table(ROOT / "data/processed" / PANEL)


def test_coverage_and_names_are_based_on_complete_pairs(panel):
    checked, annual = load_checked_panel(ROOT)
    pd.testing.assert_frame_equal(checked, panel)
    pd.testing.assert_frame_equal(yearly_coverage(panel.iloc[::-1]), annual)
    assert annual.year.tolist() == list(range(2011, 2025))
    assert annual.complete_pair.sum() == 869
    assert annual.iloc[:-1].complete_pair.sum() == 808
    assert annual.missing_both.sum() == 9
    assert annual.missing_4_2_only.sum() == 4
    assert annual.missing_6_1_only.sum() == 0
    assert annual.iloc[-1].excluded_provinces == "Vĩnh Phúc, Tiền Giang"
    assert (annual.iloc[:, 2:6].sum(axis=1) == annual.provinces).all()


def test_check_data_rejects_duplicate_with_unchanged_shape(tmp_path, panel, capsys):
    panel.iloc[-1] = panel.iloc[0]
    path = tmp_path / "duplicate.csv"
    panel.to_csv(path, index=False)
    assert main(["check_data.py", str(path)]) == 1
    assert "trùng khóa" in capsys.readouterr().out


@pytest.mark.parametrize(("column", "value", "error"), [
    ("year", 2010, "Sai khóa"),
    ("province_code", 999, "Sai khóa"),
    ("province_vi", "Sai tên", "danh mục"),
    ("sd_4_2", np.inf, "không hữu hạn"),
    ("sd_6_1", 0.0, "không dương"),
    ("sd_4_2", 2.51, "ngoài thang"),
    ("sd_6_1", 1.8, "Khác bản khóa"),
])
def test_panel_mutations_are_detected(panel, column, value, error):
    panel.loc[0, column] = value
    with pytest.raises(ValueError, match=error):
        check_panel(panel, ROOT)


def test_scale_jump_must_not_bridge_a_missing_year():
    df = pd.DataFrame({"year": [2011, 2012, 2014, 2015, 2016], "sd_4_2": [1., 1., 2., 2., 2.]})
    assert scale_audit(df) == []
    df.loc[2, "year"] = 2013
    assert scale_audit(df) == [("sd_4_2", 1., 2013)]


@pytest.fixture
def exports(tmp_path):
    folder = tmp_path / "results"
    folder.mkdir()
    for name in ("predict_all_years", "papi_observed_grid_2024", "stakeholder_province_summary_2024",
                 "sting_stability_2024"):
        path = ROOT / "results" / f"{name}.csv"
        # Reverse the files without altering floating-point representations.
        lines = path.read_text(encoding="utf-8-sig").splitlines(keepends=True)
        (folder / path.name).write_text("".join([lines[0], *reversed(lines[1:])]), encoding="utf-8")
    return tmp_path


def test_csv_results_are_aligned_by_code_and_year(panel, exports):
    expected = check_sting_exports(panel, ROOT)
    actual = check_sting_exports(panel.sample(frac=1, random_state=42), exports)
    pd.testing.assert_frame_equal(actual, expected)
    assert actual.reference_cluster.isna().sum() == 2
    assert actual.phases_inside.between(1, 15).sum() == 12


@pytest.mark.parametrize(("filename", "column", "value"), [
    ("predict_all_years", "split", "test"),
    ("sting_stability_2024", "phases_inside", 99),
    ("sting_stability_2024", "phase_0.00_0.00", 1),
    ("papi_observed_grid_2024", "cluster", 2),
    ("stakeholder_province_summary_2024", "sd_6_1", 1.90),
])
def test_exports_reject_mismatches(panel, exports, filename, column, value):
    path = exports / "results" / f"{filename}.csv"
    frame = read_table(path)
    frame.loc[frame.province_code.eq(1), column] = value
    frame.to_csv(path, index=False)
    with pytest.raises((ValueError, AssertionError)):
        check_sting_exports(panel, exports)


def test_missing_score_is_not_a_sparse_cell(panel, exports):
    path = exports / "results/sting_stability_2024.csv"
    frame = read_table(path)
    frame.loc[frame.reference_cluster.isna(), "inside_without_history"] = 0
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="16 vị trí"):
        check_sting_exports(panel, exports)


def test_stale_coverage_is_rejected(tmp_path):
    import shutil

    folder = tmp_path / "data/processed"
    folder.mkdir(parents=True)
    for source in (ROOT / "data/processed").glob("papi*.csv"):
        shutil.copyfile(source, folder / source.name)
    crosswalk = Path("data/raw/mendeley/Replication_package/data/province_crosswalk_63.csv")
    (tmp_path / crosswalk).parent.mkdir(parents=True)
    shutil.copyfile(ROOT / crosswalk, tmp_path / crosswalk)
    path = folder / "papi_sting_coverage.csv"
    annual = read_table(path)
    annual.loc[annual.year.eq(2024), "complete_pair"] = 63
    annual.to_csv(path, index=False)
    with pytest.raises(ValueError, match="papi_sting_coverage"):
        load_checked_panel(tmp_path)
