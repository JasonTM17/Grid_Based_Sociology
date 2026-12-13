"""Kiểm thử thống kê kết quả phân cụm (scripts/analysis/stakeholder_summary.py)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pandas as pd
import pytest

from scripts.analysis.stakeholder_summary import (
    OUT_CSV,
    OUT_FIG,
    OUT_MD,
    build_stakeholder_tables,
    health_sensitivity,
    compute_core_benchmarks,
)
from scripts.common.papi_pred_common import ROOT


def test_stakeholder_summary_covers_all_63_provinces_and_counts_match():
    data = build_stakeholder_tables(ROOT)
    summary: pd.DataFrame = data["summary"]
    group_stats: pd.DataFrame = data["group_stats"]
    transitions: pd.DataFrame = data["transitions"]
    benchmarks_14y: pd.DataFrame = data["benchmarks_14y"]

    assert len(summary) == 63
    assert summary["province_code"].nunique() == 63
    assert int(group_stats["n_provinces"].sum()) == 63
    assert int(transitions["n_provinces"].sum()) == 63

    counts_by_group = dict(zip(group_stats["action_group"], group_stats["n_provinces"]))
    assert counts_by_group["Trong vùng dày (Cụm 2)"] == 48
    assert counts_by_group["Ngoài vùng dày phía điểm cao"] == 8
    assert counts_by_group["Ngoài vùng dày, 6.1 thấp"] == 5
    assert counts_by_group["Thiếu dữ liệu 2024"] == 2
    assert len(benchmarks_14y) == 5
    assert data["n_forecast_matched"] == 59

    density = data["density_stats"]
    assert density["n_provinces"].to_dict() == {"in_cluster": 48, "sparse_cell": 13}
    assert density["n_below_61"].to_dict() == {"in_cluster": 7, "sparse_cell": 5}
    assert list(density["median_sd_4_2"]) == pytest.approx([2.0316814184188843, 2.1767821311950684])
    assert list(density["median_sd_6_1"]) == pytest.approx([1.9628691673278809, 1.8891291618347168])
    assert list(density["share_below_61_pct"]) == pytest.approx([100 * 7 / 48, 100 * 5 / 13])


@pytest.mark.parametrize("year", [2011, 2023])
def test_stakeholder_rejects_duplicate_province_year_history(monkeypatch, year):
    read_csv = pd.read_csv

    def duplicate_history_row(path, *args, **kwargs):
        frame = read_csv(path, *args, **kwargs)
        if Path(path).name == "predict_all_years.csv":
            return pd.concat([frame, frame.loc[frame["year"].eq(year)].iloc[[0]]], ignore_index=True)
        return frame

    monkeypatch.setattr(pd, "read_csv", duplicate_history_row)
    with pytest.raises(ValueError, match=r"predict_all_years\.csv.*unique"):
        build_stakeholder_tables(ROOT)


def test_stakeholder_separates_frontier_from_low_health_without_hardcoding():
    data = build_stakeholder_tables(ROOT)
    summary: pd.DataFrame = data["summary"]
    bench = data["bench"]

    frontier = summary.loc[summary["action_group"].eq("Ngoài vùng dày phía điểm cao")]
    priority = summary.loc[summary["action_group"].eq("Ngoài vùng dày, 6.1 thấp")]

    assert (frontier["grid_status"] == "sparse_cell").all()
    assert (frontier["sd_4_2"] >= bench["med_42"]).all()
    assert (frontier["sd_6_1"] >= bench["lower_61_fence"]).all()

    assert (priority["grid_status"] == "sparse_cell").all()
    assert (priority["sd_6_1"] < bench["lower_61_fence"]).all()


def test_stakeholder_published_artifacts_match_current_data():
    assert OUT_CSV.is_file()
    assert OUT_MD.is_file()
    assert OUT_FIG.is_file() and OUT_FIG.stat().st_size > 20_000

    published = pd.read_csv(OUT_CSV)
    recomputed = build_stakeholder_tables(ROOT)["summary"]
    assert list(published["province_code"]) == list(recomputed["province_code"])
    assert list(published["action_group"]) == list(recomputed["action_group"])
    assert list(published["transition_2023_2024"]) == list(recomputed["transition_2023_2024"])

    md_text = OUT_MD.read_text(encoding="utf-8")
    for required in (
        "Ngoài vùng dày phía điểm cao",
        "Ngoài vùng dày, 6.1 thấp",
        "Trong vùng dày (Cụm 2)",
        "Phú Thọ",
        "Hà Nội",
        "Hà Tĩnh",
        "| Vĩnh Phúc | — | — |",
        "| Tiền Giang | — | — |",
        "7/48",
        "5/13",
        "Kịch bản ngoài vùng năm 2024",
        "chưa có hiệu chỉnh xác suất hay kiểm chứng tiền cứu",
    ):
        assert required in md_text
    assert "NaN" not in md_text
    assert "biên động" not in md_text


def test_compute_core_benchmarks_fails_closed_when_no_core_rows():
    empty_core = pd.DataFrame(
        {"grid_status": ["sparse_cell", "missing_score"], "sd_4_2": [2.1, None], "sd_6_1": [1.8, None]}
    )
    with pytest.raises(ValueError, match="in_cluster"):
        compute_core_benchmarks(empty_core)


def test_stakeholder_excel_sheet_and_toc_table_are_consistent():
    import openpyxl

    xlsx_path = ROOT / "results" / "KetQua_STING_PAPI.xlsx"
    wb = openpyxl.load_workbook(xlsx_path)
    assert "Thống kê 63 tỉnh 2024" in wb.sheetnames
    ws = wb["Thống kê 63 tỉnh 2024"]
    assert ws.views.sheetView[0].showGridLines is False
    assert "PapiStakeholder2024" in ws.tables
    assert ws.tables["PapiStakeholder2024"].ref == "A5:P68"
    assert "1,8791" in ws["A4"].value
    assert ws["A4"].hyperlink.location == "'Thống kê 63 tỉnh 2024'!A70"
    expected = health_sensitivity(pd.read_csv(OUT_CSV))
    for i, trial in enumerate(expected.itertuples(), 72):
        assert [ws.cell(i, j).value for j in range(1, 7)] == pytest.approx([
            trial.k, trial.cutoff, trial.inside, trial.outside,
            trial.inside / trial.n_inside, trial.outside / trial.n_outside,
        ])
    assert Counter(cell.value for cell in ws["C"][5:68]) == {
        "Trong vùng dày (Cụm 2)": 48,
        "Ngoài vùng dày phía điểm cao": 8,
        "Ngoài vùng dày, 6.1 thấp": 5,
        "Thiếu dữ liệu 2024": 2,
    }

    ws_toc = wb["Mục lục"]
    # Năm sheet đánh giá sau phân cụm đứng ở đầu Mục lục, nên tìm dòng của sheet thống kê theo tên tệp CSV
    # thay vì ghim số dòng.
    stakeholder_rows = [
        r for r in range(6, ws_toc.max_row + 1)
        if ws_toc.cell(r, 6).value == "stakeholder_province_summary_2024.csv"
    ]
    assert len(stakeholder_rows) == 1
    assert ws_toc.cell(stakeholder_rows[0], 2).value == (
        '=HYPERLINK("#\'Thống kê 63 tỉnh 2024\'!A2","Thống kê 63 tỉnh 2024")'
    )
    assert "PapiDanhMuc" in ws_toc.tables
    assert ws_toc.tables["PapiDanhMuc"].ref == f"A5:F{ws_toc.max_row}"


def test_health_sensitivity_counts_unrounded_values_on_fixed_groups():
    data = build_stakeholder_tables(ROOT)
    trials = data["sensitivity"]
    assert trials.k.tolist() == [0.25, 0.50, 0.75, 1.00]
    assert trials.cutoff.round(4).tolist() == [1.9010, 1.8791, 1.8572, 1.8353]
    assert trials.inside.tolist() == [9, 7, 7, 3]
    assert trials.outside.tolist() == [7, 5, 5, 5]
    assert trials.n_inside.eq(48).all() and trials.n_outside.eq(13).all()
    assert trials.cutoff.iloc[1] == pytest.approx(data["bench"]["lower_61_fence"])
