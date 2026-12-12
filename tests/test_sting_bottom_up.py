"""Kiểm chứng gộp thống kê từ dưới lên (bottom-up) trong STING."""
from __future__ import annotations

import numpy as np
import pytest

from src.sting import STING


def _direct_level_stats(model: STING, X: np.ndarray, level: int) -> dict[tuple[int, ...], dict]:
    """Tính trực tiếp count, mean, std, min, max từ điểm X cho mọi ô tại ``level``."""
    idx = model.point_cell_index(level)
    groups: dict[tuple[int, ...], list[int]] = {}
    for row_i, key_arr in enumerate(idx):
        key = tuple(int(v) for v in key_arr)
        groups.setdefault(key, []).append(row_i)
    out: dict[tuple[int, ...], dict] = {}
    for key, rows in groups.items():
        pts = X[rows]
        out[key] = {
            "count": pts.shape[0],
            "mean": pts.mean(axis=0),
            "std": pts.std(axis=0),
            "min_": pts.min(axis=0),
            "max_": pts.max(axis=0),
        }
    return out


def _direct_cluster_labels(
    X: np.ndarray,
    *,
    n_levels: int,
    factor: int,
    min_count: int,
    level: int,
    connectivity: int = 1,
    significance_z: float | None = None,
) -> np.ndarray:
    """Chạy phân cụm bằng một STING riêng chỉ có ``level + 1`` tầng (đích là tầng lá trực tiếp)."""
    # Với significance_z=None, tầng `level` không phụ thuộc tầng dưới nó;
    # riêng khi significance_z != None, kiểm định dựa vào ô cha ở level - 1.
    if significance_z is None:
        ref = STING(n_levels=level + 1, factor=factor, min_count=min_count).fit(X)
        return ref.cluster(level=level, connectivity=connectivity)
    ref = STING(
        n_levels=n_levels, factor=factor, min_count=min_count, significance_z=significance_z
    ).fit(X)
    return ref.cluster(level=level, connectivity=connectivity)


@pytest.mark.parametrize(
    ("n_samples", "n_dims", "n_levels", "factor", "seed"),
    [
        (80, 1, 3, 2, 11),
        (150, 2, 4, 2, 22),
        (220, 3, 3, 3, 33),
        (180, 4, 3, 2, 44),
    ],
)
def test_bottom_up_matches_direct_stats_all_levels(
    n_samples: int, n_dims: int, n_levels: int, factor: int, seed: int
) -> None:
    rng = np.random.default_rng(seed)
    X = rng.normal(loc=5.0, scale=2.5, size=(n_samples, n_dims))
    # Thêm vài điểm trùng và giá trị biên để kiểm tra cả std=0 và khóa biên
    X = np.vstack([X, X[:3]])

    model = STING(n_levels=n_levels, factor=factor, min_count=3).fit(X)
    for level in range(n_levels):
        direct = _direct_level_stats(model, X, level)
        cells = model.cells_[level]
        assert set(cells.keys()) == set(direct.keys())
        for key, cell in cells.items():
            ref = direct[key]
            assert cell.count == ref["count"]
            assert cell.distribution == "normal"
            np.testing.assert_allclose(cell.mean, ref["mean"], rtol=1e-10, atol=1e-12)
            np.testing.assert_allclose(cell.std, ref["std"], rtol=1e-10, atol=1e-12)
            np.testing.assert_allclose(cell.min_, ref["min_"], rtol=1e-10, atol=1e-12)
            np.testing.assert_allclose(cell.max_, ref["max_"], rtol=1e-10, atol=1e-12)


@pytest.mark.parametrize("factor", [2, 3])
@pytest.mark.parametrize("level", [0, 1, 2])
def test_bottom_up_cluster_labels_match_direct(factor: int, level: int) -> None:
    rng = np.random.default_rng(100 + factor * 10 + level)
    X = np.vstack([
        rng.normal(loc=-3.0, scale=0.6, size=(60, 2)),
        rng.normal(loc=3.0, scale=0.6, size=(60, 2)),
        rng.uniform(low=-6.0, high=6.0, size=(20, 2)),
    ])
    model = STING(n_levels=3, factor=factor, min_count=5).fit(X)
    labels = model.cluster(level=level, connectivity=1)
    ref_labels = _direct_cluster_labels(
        X, n_levels=3, factor=factor, min_count=5, level=level, connectivity=1
    )
    np.testing.assert_array_equal(labels, ref_labels)


def test_single_level_grid_bottom_up() -> None:
    rng = np.random.default_rng(7)
    X = rng.normal(size=(40, 2))
    model = STING(n_levels=1, factor=2, min_count=5).fit(X)
    assert set(model.cells_.keys()) == {0}
    root = model.cells_[0][(0, 0)]
    assert root.count == 40
    assert root.distribution == "normal"
    np.testing.assert_allclose(root.mean, X.mean(axis=0), rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(root.std, X.std(axis=0), rtol=1e-12, atol=1e-12)
