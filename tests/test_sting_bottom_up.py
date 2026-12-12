"""Kiểm chứng gộp thống kê từ dưới lên (bottom-up) trong STING."""
from __future__ import annotations

import warnings

import numpy as np
import pytest

from sting import STING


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


@pytest.mark.parametrize("factor", [3, 5, 6])
def test_odd_factor_boundary_indexing_consistent_between_cluster_and_predict(factor: int) -> None:
    """Factor lẻ (3, 5, 6): điểm sát dưới vạch k/factor phải nhất quán giữa cluster(level) và predict().

    Regression test cho bug ô mồ côi ở level trung gian (bản 8ff71ef): với factor=5/6,
    điểm lệch vài ULP dưới vạch chia bị floor về ô khác với ô suy từ tầng lá.
    """
    rows = [[0.0, 0.0], [1.0, 1.0]]
    for k in range(1, factor):
        below = float(np.nextafter(k / factor, 0.0))
        rows.append([below, below])
        rows.append([1.0 - below, below])
    X = np.asarray(rows)
    model = STING(n_levels=3, factor=factor, min_count=1).fit(X)
    for level in (0, 1, 2):
        labels = model.cluster(level=level, connectivity=1)
        np.testing.assert_array_equal(model.predict(X), labels)
        idx = model.point_cell_index(level)
        # Bất biến mạnh: mọi ô trong cells_ đều có điểm trỏ tới và ngược lại (không ô mồ côi)
        assert set(model.cells_[level]) == {tuple(int(v) for v in row) for row in idx}
        total = 0
        for key, cell in model.cells_[level].items():
            mask = np.all(idx == np.asarray(key), axis=1)
            assert cell.count == int(mask.sum())
            total += cell.count
        assert total == len(X)


def test_query_top_down_include_partial_recovers_straddling_cells() -> None:
    """include_partial=True ước lượng đóng góp ô cắt biên thay vì bỏ sạch như include_partial=False."""
    rng = np.random.default_rng(42)
    X = rng.uniform(0.0, 1.0, size=(800, 2))
    model = STING(n_levels=3, factor=4, min_count=5).fit(X)

    # Hộp lệch nửa ô (bên trong [0, 1]^2 nhưng không trùng vạch 1/16)
    step = (model.bounds_max_ - model.bounds_min_) / 16.0
    lo = model.bounds_min_ + 4.5 * step
    hi = model.bounds_min_ + 11.5 * step
    rect = list(zip(lo, hi, strict=True))
    exact_mask = ((X >= lo) & (X <= hi)).all(axis=1)
    exact_count = int(exact_mask.sum())

    strict = model.query_top_down(rect, confidence=0.95, level=2, include_partial=False)
    partial = model.query_top_down(rect, confidence=0.95, level=2, include_partial=True)

    assert strict["count"] < exact_count * 0.8
    assert partial["partial_cells_matched"] > 0
    assert partial["estimated_count"] > strict["count"]
    assert abs(partial["estimated_count"] - exact_count) / exact_count < 0.15
    assert np.all(partial["min"] >= lo) and np.all(partial["max"] <= hi)
    # include_partial=False giữ nguyên cấu trúc khóa cũ
    assert "estimated_count" not in strict and "partial_cells_matched" not in strict


def _assert_complement_matches_direct_z(model: STING, X: np.ndarray, level: int) -> None:
    """Kiểm chứng công thức complement từng ô cấp ``level`` so với tính trực tiếp từ điểm."""
    idx = model.point_cell_index(level)
    p_idx = model.point_cell_index(level - 1)
    for cell in model.cell_stats(level):
        parent = model._parent_of(cell)
        assert parent is not None
        in_cell = np.all(idx == np.asarray(cell.index), axis=1)
        in_parent = np.all(p_idx == np.asarray(parent.index), axis=1)
        pts_c = X[in_cell]
        pts_o = X[in_parent & ~in_cell]
        if cell.count >= 5 and len(pts_o) >= 2:
            se_ref = np.sqrt(pts_c.var(axis=0) / len(pts_c) + pts_o.var(axis=0) / len(pts_o))
            diff_ref = np.abs(pts_c.mean(axis=0) - pts_o.mean(axis=0))
            expected = bool(np.any(diff_ref > 2.0 * se_ref))
            assert model._is_dense(cell, level) == expected


@pytest.mark.parametrize("n_levels", [2, 3])
def test_significance_mode_complement_matches_direct_two_sample_z(n_levels: int) -> None:
    """significance_mode='complement' loại chính ô con khỏi tham chiếu ô cha và không làm rỗng cụm đơn tâm.

    n_levels=3: ô cha cấp 1 là tập con thật sự của root, phần bù của ô con là
    ``parent \\ cell`` chứ không phải phần bù toàn cục.
    """
    rng = np.random.default_rng(9)
    # Tạo 1 ô con chiếm 90/100 điểm của ô cha tại (0.1, 0.1) và 10 điểm xa tại (0.9, 0.9)
    c_dominant = rng.normal(loc=[0.1, 0.1], scale=0.02, size=(90, 2))
    c_far = rng.normal(loc=[0.9, 0.9], scale=0.02, size=(10, 2))
    X = np.vstack([c_dominant, c_far, [[0.0, 0.0], [2.0, 2.0]]])

    with pytest.raises(ValueError, match="significance_mode"):
        STING(significance_mode="invalid")

    m_comp = STING(
        n_levels=n_levels,
        factor=2,
        min_count=5,
        significance_z=2.0,
        significance_mode="complement",
    ).fit(X)
    if n_levels == 3:
        # Ô cha cấp 1 không phải root: lưới cấp 1 có nhiều hơn 1 ô
        assert len(m_comp.cells_[1]) >= 2
    _assert_complement_matches_direct_z(m_comp, X, n_levels - 1)

    # Với một ô con giữ 96/102 điểm của ô cha và 6 điểm xa ở góc đối diện,
    # mode='parent' tự kìm hãm diff của ô lõi (~0), trong khi 'complement' giữ được ô lõi
    X_split = np.vstack([
        rng.normal(loc=[0.1, 0.1], scale=0.02, size=(95, 2)),
        rng.normal(loc=[0.7, 0.7], scale=0.02, size=(5, 2)),
        [[0.0, 0.0], [1.0, 1.0]],
    ])
    m_parent = STING(
        n_levels=2, factor=2, min_count=5, significance_z=3.0, significance_mode="parent"
    ).fit(X_split)
    m_two = STING(
        n_levels=2, factor=2, min_count=5, significance_z=3.0, significance_mode="complement"
    ).fit(X_split)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        parent_labels = m_parent.cluster(1)
    two_labels = m_two.cluster(1)
    assert (two_labels >= 0).sum() > (parent_labels >= 0).sum()
    assert (two_labels >= 0).sum() >= 95


def test_is_dense_when_parent_missing_above() -> None:
    """Ô cha vắng mặt ở tầng trên: không đủ dữ liệu kiểm định → _is_dense coi ô là dense."""
    rng = np.random.default_rng(3)
    X = rng.normal(size=(60, 2))
    model = STING(n_levels=3, factor=2, min_count=5, significance_z=2.0).fit(X)
    cell = model.cell_stats(2)[0]
    assert model._is_dense(cell, 2)
    del model.cells_[1][tuple(c // model.factor for c in cell.index)]
    assert model._parent_of(cell) is None
    assert model._is_dense(cell, 2)


def test_query_top_down_level_zero_and_partial_zero_probability() -> None:
    """level=0 chỉ có ô gốc; include_partial=True khi p_one == 0 phải tỉa ô, không trả ước lượng rác."""
    X = np.zeros((50, 2))
    X[:, 0] = np.linspace(0.0, 1.0, 50)  # chiều 1 hằng số 0 → sigma = 0
    model = STING(n_levels=2, factor=2, min_count=5).fit(X)

    whole = list(zip(model.bounds_min_, model.bounds_max_, strict=True))
    full = model.query_top_down(whole, level=0)
    assert full["count"] == len(X)
    assert full["leaf_cells_matched"] == 1

    # Rect loại hẳn giá trị hằng số của chiều 1 → p_dim = 0 (sigma=0) → p_one = 0
    away = model.query_top_down([[0.2, 0.4], [1.0, 2.0]], level=0, include_partial=True)
    assert away["count"] == 0
    assert away["mean"] is None
    assert away["pruned_cells"] == 1
    assert away["leaf_cells_matched"] == 0

