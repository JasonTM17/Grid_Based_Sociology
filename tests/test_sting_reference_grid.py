"""Kiểm chứng độc lập lưới tham chiếu bằng histogram 2D và liên thông SciPy."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.ndimage import label
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sting import STING  # noqa: E402


@pytest.mark.parametrize(
    "threshold,dense,components,inside",
    [(4, 67, 4, 48), (5, 56, 3, 48), (6, 47, 2, 43)],
)
def test_reference_grid_against_raw_histogram(threshold, dense, components, inside):
    """Đổi riêng ngưỡng, đối chiếu từng ô, từng cụm và từng tỉnh theo mã."""
    cfg = json.loads((ROOT / "models/predict_config.json").read_bytes())
    axes = ["sd_4_2", "sd_6_1"]
    assert cfg["features"] == axes
    assert cfg["sting"] == dict(n_levels=3, factor=4, min_count=5, cluster_level=2, connectivity=1)
    panel = pd.read_csv(ROOT / "data/processed/papi_panel_v1_LOCKED.csv")
    train = panel.loc[panel.year <= 2023, axes].dropna().to_numpy()
    cohort = panel.loc[panel.year == 2024].set_index("province_code", verify_integrity=True)
    eligible = cohort[axes].dropna()
    assert (len(train), len(cohort), len(eligible)) == (808, 63, 61)

    # Dùng điểm gốc. Điểm đúng vạch bên trong thuộc khoảng bên phải.
    counts, x_edges, y_edges = np.histogram2d(*train.T, bins=16)
    regions, n = label(counts >= threshold)  # Chung cạnh, nền bằng 0.
    assert (np.count_nonzero(regions), n) == (dense, components)
    assert ((eligible >= train.min(0)) & (eligible <= train.max(0))).all().all()
    x, y = [np.searchsorted(edges[1:-1], col, side="right")
            for edges, col in zip((x_edges, y_edges), eligible.to_numpy().T, strict=True)]

    scaler = StandardScaler().fit(train)
    model = STING(n_levels=3, factor=4, min_count=threshold).fit(scaler.transform(train))
    model.cluster(level=2, connectivity=1)
    actual = np.zeros_like(counts)
    for cell in model.cell_stats(2):
        actual[cell.index] = cell.count
    np.testing.assert_array_equal(actual, counts)
    # So sánh tập ô của từng cụm, không phụ thuộc số thứ tự do DFS gán.
    expected = {frozenset(map(tuple, np.argwhere(regions == i))) for i in range(1, n + 1)}
    found = {frozenset(key for key, cid in model.label_of_.items() if cid == i)
             for i in range(model.n_clusters_)}
    assert found == expected
    predictions = model.predict(scaler.transform(eligible.to_numpy()))
    np.testing.assert_array_equal(predictions >= 0, regions[x, y] > 0)
    assert (predictions >= 0).sum() == inside

    if threshold == cfg["sting"]["min_count"]:
        saved = pd.read_csv(ROOT / "results/papi_observed_grid_2024.csv",
                            index_col="province_code")
        assert saved.index.is_unique and set(saved.index) == set(cohort.index)
        missing = saved.loc[cohort.index.difference(eligible.index)]
        assert missing.grid_status.eq("missing_score").all()
        assert missing[["cluster", "grid_cell", "reference_count"]].isna().all().all()
        rows = saved.loc[eligible.index]
        np.testing.assert_array_equal(rows.cluster, predictions)
        np.testing.assert_array_equal(rows.reference_count, counts[x, y])
        assert rows.grid_cell.tolist() == [f"({i}, {j})" for i, j in zip(x, y, strict=True)]
        boundary = rows.loc[rows.reference_count == threshold]
        assert boundary.grid_cell.value_counts().to_dict() == {"(13, 10)": 3, "(11, 6)": 2}
        assert set(boundary.province_vi) == {"Hà Giang", "Phú Thọ", "Đồng Nai", "TP. Hồ Chí Minh", "Bạc Liêu"}
