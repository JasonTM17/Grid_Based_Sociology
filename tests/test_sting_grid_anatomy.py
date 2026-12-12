"""Kiểm tra phân tích giải phẫu lưới STING: bất biến tầng, truy vấn xác suất và bậc tăng trưởng."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.analysis.sting_grid_anatomy import (  # noqa: E402
    cell_aligned_box,
    cell_examples,
    confidence_table,
    growth_table,
    level_table,
    merge_invariants,
    pruning_recall,
    step_growth,
)
from sting import STING  # noqa: E402


@pytest.fixture(scope="module")
def model_and_points() -> tuple[STING, np.ndarray]:
    rng = np.random.default_rng(7)
    centers = np.array([[0.0, 0.0], [3.0, 3.0], [-3.0, 2.0]])
    points = np.vstack([center + rng.normal(scale=0.35, size=(120, 2)) for center in centers])
    model = STING(n_levels=3, factor=4, min_count=5).fit(points)
    return model, points


def test_level_table_partitions_every_point_once(model_and_points):
    model, points = model_and_points
    table = level_table(model)
    assert table["side"].tolist() == [1, 4, 16]
    assert (table["points_in_dense"] + table["points_in_sparse"] == len(points)).all()
    assert (table["dense_cells"] <= table["cells_with_points"]).all()
    assert (table["empty_cells"] == table["side"] ** 2 - table["cells_with_points"]).all()
    assert int(table.loc[table["level"].eq(0), "cells_with_points"].iloc[0]) == 1


def test_cell_examples_store_only_summary_statistics(model_and_points):
    model, _ = model_and_points
    table = cell_examples(model, level=2)
    assert len(table) == 3
    dense = {cell.index: cell for cell in model.cell_stats(2) if model._is_dense(cell, 2)}
    for _, row in table.iterrows():
        cell = dense[(int(row["index_0"]), int(row["index_1"]))]
        assert int(row["count"]) == cell.count
        assert np.allclose(row["mean_4.2"], cell.mean[0])
        assert np.allclose(row["std_6.1"], cell.std[1])
        assert cell.bounds_min[0] <= row["min_4.2"] <= row["max_4.2"] <= cell.bounds_max[0]


def test_confidence_never_overcounts_and_monotone(model_and_points):
    model, points = model_and_points
    table = confidence_table(model, points, level=2)
    assert (table["returned_count"] <= table["exact_count"]).all()
    for _, frame in table.groupby("box", sort=False):
        assert frame["returned_count"].is_monotonic_increasing
        assert frame["visited_cells"].is_monotonic_increasing
    aligned = table.loc[table["box"].isin(["4 × 4 ô ở tâm", "8 × 8 ô ở góc trên phải", "Toàn lưới"])]
    assert aligned["exact_match"].all()
    # Tác dụng tỉa nhánh của độ tin cậy phụ thuộc dữ liệu; kiểm trên lưới thật ở test cuối.


def test_cell_aligned_box_matches_grid_lines(model_and_points):
    model, _ = model_and_points
    rect = cell_aligned_box(model, 2, 6, 10)
    step = (model.bounds_max_ - model.bounds_min_) / 16
    assert np.allclose([bound[0] for bound in rect], model.bounds_min_ + 6 * step)
    assert np.allclose([bound[1] for bound in rect], model.bounds_min_ + 10 * step)


def test_growth_table_recovers_linear_and_superlinear_orders():
    sizes = np.array([808, 1_000, 10_000, 100_000, 1_000_000])
    frame = pd.DataFrame(
        [
            {"algorithm": "linear", "step": "Tổng: fit", "n": n, "seconds_median": 1e-6 * n}
            for n in sizes
        ]
        + [
            {"algorithm": "superlinear", "step": "Tổng: fit", "n": n, "seconds_median": 1e-9 * n**1.5}
            for n in sizes
        ]
    )
    table = growth_table(frame).set_index("algorithm")
    assert abs(table.loc["linear", "slope"] - 1.0) < 1e-6
    assert abs(table.loc["superlinear", "slope"] - 1.5) < 1e-6
    assert table.loc["linear", "r2"] > 0.999


def test_merge_invariants_hold_on_synthetic(model_and_points):
    model, _ = model_and_points
    table = merge_invariants(model)
    assert len(table) == model.n_levels - 1
    assert (table["parents_checked"] > 0).all()
    assert (table["max_count_diff"] == 0).all()
    assert (table["max_mean_diff"] < 1e-9).all()
    assert (table["max_std_diff"] < 1e-9).all()


def test_pruning_recall_monotone_and_bounded_by_geometry(model_and_points):
    model, points = model_and_points
    table = pruning_recall(model, points, level=2, n_boxes=40)
    assert table["mean_recall"].is_monotonic_increasing
    assert table["mean_share_of_conf1"].is_monotonic_increasing
    # Recall so với quét điểm không vượt tỷ lệ so với trần hình học (ceiling <= exact).
    assert (table["mean_recall"] <= table["mean_share_of_conf1"] + 1e-12).all()
    assert (table["mean_share_of_conf1"] <= 1.0 + 1e-12).all()


def test_step_growth_separates_linear_and_constant_steps():
    sizes = np.array([808, 1_000, 10_000, 100_000, 1_000_000])
    rows = []
    for n in sizes:
        rows.append({"algorithm": "STING", "step": "Dựng lưới (fit)", "n": n, "seconds_median": 1e-6 * n})
        rows.append({"algorithm": "STING", "step": "Tạo cụm (cluster)", "n": n, "seconds_median": 3e-4})
        rows.append({"algorithm": "STING", "step": "Gán nhãn (predict)", "n": n, "seconds_median": 2e-7 * n})
    table = step_growth(pd.DataFrame(rows)).set_index("step")
    assert abs(table.loc["Dựng lưới (fit)", "slope"] - 1.0) < 1e-6
    assert abs(table.loc["Tạo cụm (cluster)", "slope"]) < 1e-6
    assert abs(table.loc["Gán nhãn (predict)", "slope"] - 1.0) < 1e-6


def test_saved_anatomy_matches_frozen_grid():
    path = ROOT / "results" / "sting_grid_anatomy.csv"
    if not path.is_file():
        pytest.skip("chưa chạy scripts/analysis/sting_grid_anatomy.py")
    table = pd.read_csv(path)
    assert set(table["section"]) == {
        "level_stats", "cell_example", "confidence_tradeoff", "growth_order",
        "merge_invariants", "pruning_recall", "step_growth",
    }
    merge = table.loc[table["section"].eq("merge_invariants")]
    assert (merge["max_count_diff"] == 0).all()
    assert (merge["max_mean_diff"] < 1e-9).all() and (merge["max_std_diff"] < 1e-9).all()
    recall = table.loc[table["section"].eq("pruning_recall")]
    assert recall["mean_recall"].is_monotonic_increasing
    assert recall["mean_share_of_conf1"].iloc[0] >= 0.95
    steps = table.loc[table["section"].eq("step_growth")].set_index("step")["slope_tail"]
    assert 0.8 <= steps["Dựng lưới (fit)"] <= 1.2
    assert 0.8 <= steps["Gán nhãn (predict)"] <= 1.3
    levels = table.loc[table["section"].eq("level_stats")]
    assert (levels["points_in_dense"] + levels["points_in_sparse"] == 808).all()
    assert int(levels.loc[levels["level"].eq(2), "dense_cells"].iloc[0]) == 56
    trade = table.loc[table["section"].eq("confidence_tradeoff")]
    assert (trade["returned_count"] <= trade["exact_count"]).all()
    sparse = trade.loc[trade["box"].eq("Vùng thưa lệch ô (0,5–2,5)")]
    assert int(sparse["visited_cells"].iloc[-1]) > int(sparse["visited_cells"].iloc[0])
    shifted = trade.loc[trade["box"].eq("Hộp lệch nửa ô ở tâm")]
    assert (shifted["returned_count"] < shifted["exact_count"]).all()
    growth = table.loc[table["section"].eq("growth_order")].set_index("algorithm")
    assert 0.8 <= growth.loc["STING", "slope_tail"] <= 1.2
    assert growth.loc["DBSCAN", "slope_tail"] > 1.2
