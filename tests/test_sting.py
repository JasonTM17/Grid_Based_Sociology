"""Kiểm thử thư viện STING (tự viết từ đầu).

Chạy: python -m pytest tests -q
"""
import inspect
import warnings
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from sklearn.datasets import make_blobs
from sklearn.metrics import adjusted_rand_score

from sting import Cell, STING


def test_assignment_counts_and_means_known_data():
    """4 điểm ở gốc và 4 điểm ở góc đối diện → 2 ô, count/mean xác định trước."""
    X = np.array([[0.0, 0.0]] * 4 + [[1.0, 1.0]] * 4)
    model = STING(n_levels=2, factor=4, min_count=1).fit(X)

    cell00 = model.cells_[1][(0, 0)]
    cell33 = model.cells_[1][(3, 3)]

    assert cell00.count == 4 and cell33.count == 4
    assert np.allclose(cell00.mean, [0.0, 0.0])
    assert np.allclose(cell33.mean, [1.0, 1.0])


def test_stats_match_numpy_ground_truth():
    """Thống kê từng ô phải khớp tính toán trực tiếp bằng numpy."""
    rng = np.random.default_rng(123)
    X = rng.normal(size=(300, 3))
    model = STING(n_levels=3, factor=3, min_count=5).fit(X)

    for level in range(3):
        idx = model.point_cell_index(level)
        for key, cell in model.cells_[level].items():
            mask = np.all(idx == np.asarray(key), axis=1)
            pts = X[mask]
            assert cell.count == pts.shape[0]
            assert np.allclose(cell.mean, pts.mean(axis=0))
            assert np.allclose(cell.std, pts.std(axis=0))
            assert np.allclose(cell.min_, pts.min(axis=0))
            assert np.allclose(cell.max_, pts.max(axis=0))


def test_boundary_point_goes_to_last_cell():
    """Điểm đúng ở cận trên không bị mất, rơi vào ô cuối cùng."""
    X = np.array([[0.0, 0.0], [1.0, 1.0], [0.25, 0.25]])
    model = STING(n_levels=2, factor=2, min_count=1).fit(X)
    idx = model.point_cell_index(1)
    assert tuple(idx[1]) == (1, 1)
    assert tuple(idx[2]) == (0, 0)
    assert model.cells_[1][(1, 1)].count == 1


@pytest.mark.parametrize("dimensions", [2, 3])
def test_training_extrema_remain_inside_support(dimensions):
    """Floating-point reconstruction of hi must not reject training maxima."""
    points = np.random.default_rng(97).normal(size=(120, dimensions))
    model = STING(n_levels=2, factor=2, min_count=1).fit(points)
    labels = model.cluster()
    assert np.all(model.bounds_max_ >= points.max(axis=0))
    np.testing.assert_array_equal(model.predict(points), labels)


def test_two_blobs_recovered():
    """STING phải tách được 2 cụm blob tách biệt trên lưới mịn (ARI >= 0.9)."""
    X, y = make_blobs(
        n_samples=240, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=42
    )
    model = STING(n_levels=3, factor=4, min_count=3).fit(X)
    labels = model.cluster(level=2, connectivity=1)
    assert adjusted_rand_score(y, labels) >= 0.9
    assert (labels == -1).mean() <= 0.05


def test_deterministic():
    """Hai lần chạy trên cùng dữ liệu cho cùng nhãn cụm."""
    X = np.random.default_rng(0).normal(size=(150, 2))
    a = STING(n_levels=3, factor=3, min_count=5).fit(X).cluster()
    b = STING(n_levels=3, factor=3, min_count=5).fit(X).cluster()
    assert np.array_equal(a, b)


def test_all_points_labeled_once():
    """Mọi điểm đều có nhãn (cụm >= 0 hoặc nhiễu -1), độ dài đúng n."""
    X = np.random.default_rng(1).normal(size=(100, 2))
    labels = STING(n_levels=3, factor=2, min_count=10).fit(X).cluster()
    assert labels.shape == (100,)
    assert np.all(labels >= -1)


def test_single_point():
    """Một điểm duy nhất không làm sập thuật toán."""
    model = STING(n_levels=3, factor=2).fit(np.array([[5.0, 5.0]]))
    labels = model.cluster()
    assert labels.shape == (1,)


def test_query_rect_basic():
    """Truy vấn vùng chữ nhật trả về count hợp lệ và mean đúng số chiều."""
    rng = np.random.default_rng(9)
    X = rng.uniform(-5, 5, size=(400, 2))
    model = STING(n_levels=3, factor=4, min_count=1).fit(X)
    res = model.query_rect([(-2, 2), (-2, 2)], level=2)
    assert 0 < res["count"] <= 400
    assert res["mean"].shape == (2,)
    assert res["std"].shape == (2,)


def test_query_rect_preserves_variance_at_large_offsets():
    points = np.array([[0, 0], [1, 3], [2, 6], [3, 9], [7, 21], [9, 27]], dtype=float)
    points += [1e10, -1e10]
    model = STING(n_levels=2, factor=2, min_count=1).fit(points)
    whole_grid = np.column_stack((model.bounds_min_, model.bounds_max_))
    lower_cell = model.cells_[1][(0, 0)]
    lower_rect = np.column_stack((lower_cell.bounds_min, lower_cell.bounds_max))

    for rect, expected in ((whole_grid, points), (lower_rect, points[:4])):
        stats = model.query_rect(rect)
        assert stats["count"] == len(expected)
        np.testing.assert_allclose(stats["mean"] - points[0], expected.mean(axis=0) - points[0], atol=2e-6)
        np.testing.assert_allclose(stats["std"], expected.std(axis=0))
        np.testing.assert_array_equal(stats["min"], expected.min(axis=0))
        np.testing.assert_array_equal(stats["max"], expected.max(axis=0))


def test_constant_axis_remains_valid_when_unit_padding_rounds_away():
    points = np.array([[1e16, 0.0], [1e16, 1.0]])
    with np.errstate(divide="raise", invalid="raise"):
        model = STING(n_levels=2, factor=2, min_count=1).fit(points)
        labels = model.cluster()
        predictions = model.predict(points)

    np.testing.assert_array_equal(model.point_cell_index(1), [[0, 0], [0, 1]])
    np.testing.assert_array_equal(predictions, labels)
    assert model.predict([np.nextafter(points[0, 0], np.inf), 0.5])[0] == -1


def test_predict_assigns_new_points_to_clusters():
    """predict() gán điểm mới vào cụm của ô chứa nó (dự đoán cho dữ liệu chưa thấy)."""
    X, _ = make_blobs(
        n_samples=240, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=42
    )
    model = STING(n_levels=3, factor=4, min_count=3).fit(X)
    model.cluster(level=2, connectivity=1)

    new_points = np.array([[5.9, 6.1], [-6.1, -5.9]])
    pred = model.predict(new_points)

    assert pred.shape == (2,)
    assert -1 not in pred
    assert pred[0] != pred[1]


def test_predict_before_cluster_raises():
    """Gọi predict() trước cluster() phải báo lỗi rõ ràng."""
    X = np.random.default_rng(0).normal(size=(50, 2))
    model = STING(n_levels=2, factor=4, min_count=2).fit(X)
    with pytest.raises(RuntimeError):
        model.predict(np.array([[0.0, 0.0]]))


def test_predict_out_of_support_returns_noise():
    """Điểm ngoài vùng dữ liệu huấn luyện KHÔNG được kẹp vào ô biên — nhận -1."""
    X, _ = make_blobs(
        n_samples=240, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=42
    )
    model = STING(n_levels=3, factor=4, min_count=3).fit(X)
    model.cluster(level=2, connectivity=1)

    far = np.array([[-50.0, -50.0], [0.0, -80.0]])
    assert np.array_equal(model.predict(far), np.array([-1, -1]))


    inside = np.array([[6.0, 6.0]])
    assert model.predict(inside)[0] != -1


def test_save_load_roundtrip(tmp_path):
    """Model lưu ra file rồi nạp lại phải cho kết quả dự đoán y hệt."""
    X, _ = make_blobs(
        n_samples=200, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=7
    )
    model = STING(n_levels=3, factor=4, min_count=3).fit(X)
    labels = model.cluster(level=2, connectivity=1)

    path = tmp_path / "sting_model.pkl"
    model.save(path)
    loaded = STING.load(path)

    assert np.array_equal(loaded.predict(X), labels)
    new_points = np.array([[6.0, 6.0]])
    assert np.array_equal(model.predict(new_points), loaded.predict(new_points))


def test_invalid_init_params_raise():
    """n_levels < 1 và factor < 2 phải báo lỗi ngay khi khởi tạo."""
    with pytest.raises(ValueError):
        STING(n_levels=0, factor=4)
    with pytest.raises(ValueError):
        STING(n_levels=2, factor=1)


@pytest.mark.parametrize("name,value", [
    ("n_levels", 1.5),
    ("factor", 2.5),
    ("min_count", 0.9),
    ("n_levels", True),
    ("factor", "4"),
    ("min_count", np.nan),
    ("significance_z", np.nan),
    ("significance_z", np.inf),
    ("significance_z", -1.0),
])
def test_invalid_grid_settings_do_not_silently_change_clustering(name, value):
    """A typo must fail before it can change cell resolution or return all noise."""
    with pytest.raises(ValueError, match=name):
        STING(**{name: value})


def test_numpy_integer_settings_preserve_valid_grid():
    points = np.array([[0.0, 0.0], [1.0, 1.0]])
    model = STING(n_levels=np.int64(2), factor=np.int32(2), min_count=np.int64(1)).fit(points)
    labels = model.cluster(level=np.int64(1), connectivity=np.int32(1))
    np.testing.assert_array_equal(labels, [0, 1])


def test_fit_rejects_non_2d_input():
    """fit() với mảng 1 chiều phải báo lỗi rõ ràng."""
    model = STING(n_levels=2, factor=4, min_count=2)
    with pytest.raises(ValueError):
        model.fit(np.array([1.0, 2.0, 3.0]))


def test_cluster_before_fit_raises():
    """Gọi cluster() trước fit() phải báo lỗi."""
    model = STING(n_levels=2, factor=4, min_count=2)
    with pytest.raises(RuntimeError):
        model.cluster()


@pytest.mark.parametrize("new_dims", [2, 3])
def test_refit_requires_fresh_clustering(new_dims):
    """A new fit must never reuse labels from the previous fitted grid."""
    model = STING(n_levels=2, factor=2, min_count=1)
    model.fit(np.array([[0.0, 0.0], [1.0, 1.0]])).cluster()
    new_points = np.array([[10.0] * new_dims, [20.0] * new_dims])

    model.fit(new_points)
    with pytest.raises(RuntimeError, match="cluster"):
        model.predict(new_points)
    assert not hasattr(model, "n_clusters_")

    new_labels = model.cluster()
    np.testing.assert_array_equal(model.predict(new_points), new_labels)


def test_predict_accepts_1d_input():
    """predict() nhận mảng 1 chiều (1 điểm) và reshape tự động."""
    X, _ = make_blobs(n_samples=120, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=42)
    model = STING(n_levels=3, factor=4, min_count=3).fit(X)
    model.cluster(level=2, connectivity=1)
    pred = model.predict(np.array([6.0, 6.0]))
    assert pred.shape == (1,)
    assert pred[0] != -1


def test_predict_rejects_wrong_n_dims():
    """predict() với sai số chiều phải báo lỗi."""
    X, _ = make_blobs(n_samples=120, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=42)
    model = STING(n_levels=3, factor=4, min_count=3).fit(X)
    model.cluster(level=2, connectivity=1)
    with pytest.raises(ValueError):
        model.predict(np.array([[1.0, 2.0, 3.0]]))


def test_load_rejects_non_sting_pickle(tmp_path):
    """load() với pickle không phải đối tượng STING phải báo TypeError."""
    import pickle

    path = tmp_path / "fake.pkl"
    with open(path, "wb") as fh:
        pickle.dump({"khong": "phai sting"}, fh)
    with pytest.raises(TypeError):
        STING.load(path)


def test_query_rect_default_level_and_empty_region():
    """query_rect không truyền level vẫn chạy; vùng ngoài dữ liệu trả về count=0."""
    rng = np.random.default_rng(9)
    X = rng.uniform(-5, 5, size=(400, 2))
    model = STING(n_levels=3, factor=4, min_count=1).fit(X)
    res = model.query_rect([(-5, 5), (-5, 5)])
    assert res["count"] == 400
    empty = model.query_rect([(1000, 1001), (1000, 1001)])
    assert empty["count"] == 0
    assert empty["mean"] is None


def test_significance_z_branch_runs():
    """significance_z kích hoạt kiểm định ô con so với ô cha — nhãn vẫn hợp lệ."""
    X, _ = make_blobs(n_samples=150, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=42)
    model = STING(n_levels=3, factor=4, min_count=3, significance_z=0.5).fit(X)
    labels = model.cluster(level=2, connectivity=1)
    assert labels.shape == (len(X),)


def test_cell_stats_and_point_cell_index():
    """cell_stats() trả ô theo thứ tự chỉ số; point_cell_index đúng shape."""
    X, _ = make_blobs(n_samples=100, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=42)
    model = STING(n_levels=3, factor=4, min_count=2).fit(X)
    cells = model.cell_stats(level=2)
    keys = [c.index for c in cells]
    assert keys == sorted(keys)
    idx = model.point_cell_index(level=2)
    assert idx.shape == (len(X), 2)


def test_connectivity_2_runs():
    """connectivity=2 (8-hướng kề góc) vẫn gom thành phần liên thông."""
    X, _ = make_blobs(n_samples=150, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=42)
    model = STING(n_levels=3, factor=4, min_count=3).fit(X)
    labels = model.cluster(level=2, connectivity=2)
    assert labels.shape == (len(X),)
    assert model.n_clusters_ >= 1


def test_connectivity_semantics():
    """Hai ô dày kề CHÉO: connectivity=1 → 2 cụm riêng; connectivity=2 → gộp 1.

    Khóa tính chất kề mặt/kề góc mà docstring cluster() tuyên bố — một sửa sai
    bỏ qua giới hạn connectivity trong _neighbors() phải làm test này đỏ.
    """
    X = np.array([[0.1, 0.1]] * 3 + [[0.9, 0.9]] * 3)
    model = STING(n_levels=2, factor=2, min_count=2).fit(X)

    lab_face = model.cluster(level=1, connectivity=1)
    assert np.all(lab_face >= 0)
    assert sorted(set(lab_face.tolist())) == [0, 1]

    lab_diag = model.cluster(level=1, connectivity=2)
    assert np.all(lab_diag >= 0)
    assert sorted(set(lab_diag.tolist())) == [0]


def test_face_neighbors_8d_do_not_enumerate_diagonals(monkeypatch):
    def unexpected_product(*args, **kwargs):
        pytest.fail("Face neighbors should not enumerate all offsets")

    monkeypatch.setattr("sting.itertools", SimpleNamespace(product=unexpected_product))
    model = STING().fit(np.array([[0.0] * 8, [2.0] * 8]))
    center = (1,) * 8
    neighbors = set(model._neighbors(center, res=3, connectivity=1))
    assert len(neighbors) == 16
    assert all(sum(abs(parent - value) for parent, value in zip(center, cell)) == 1
               for cell in neighbors)
    corner = set(model._neighbors((0,) * 8, res=3, connectivity=1))
    assert len(corner) == 8
    assert all(sum(cell) == 1 and min(cell) == 0 for cell in corner)


def test_cluster_invalid_level():
    """level ngoài [0, n_levels-1] phải ValueError thân thiện (không KeyError thô)."""
    model = STING(n_levels=3, factor=2, min_count=2).fit(
        np.random.default_rng(0).normal(size=(60, 2))
    )
    with pytest.raises(ValueError):
        model.cluster(level=3)
    with pytest.raises(ValueError):
        model.cluster(level=-1)


def test_connectivity_zero_rejected():
    """connectivity=0 vô nghĩa (không ô nào kề được) → ValueError."""
    model = STING(n_levels=2, factor=2, min_count=2).fit(
        np.random.default_rng(0).normal(size=(60, 2))
    )
    with pytest.raises(ValueError):
        model.cluster(connectivity=0)


def test_query_rect_boundary():
    """Semantics query_rect đã tài liệu hóa: chỉ đếm ô nằm TRON trong vùng.

    Vùng thẳng lưới: count phải khớp đếm trực tiếp bằng numpy. Vùng lệch biên:
    query_rect bỏ điểm ở ô bị cắt biên nên count <= đếm trực tiếp, và sai lệch
    bị chặn trên bởi tổng count các ô cắt biên.
    """
    rng = np.random.default_rng(11)
    X = rng.uniform(-5, 5, size=(500, 2))
    model = STING(n_levels=3, factor=4, min_count=1).fit(X)
    level = 2

    def direct_count(rect):
        rect = np.asarray(rect, dtype=float)
        lo, hi = rect[:, 0], rect[:, 1]
        return int(np.sum(np.all((X >= lo) & (X <= hi), axis=1)))

    def cut_points(rect):
        """Tổng count các ô cắt biên: giao vùng nhưng không nằm trọn trong vùng."""
        rect = np.asarray(rect, dtype=float)
        lo, hi = rect[:, 0], rect[:, 1]
        total = 0
        for cell in model.cells_[level].values():
            fully = np.all(cell.bounds_min >= lo) and np.all(cell.bounds_max <= hi)
            overlaps = np.all(cell.bounds_max > lo) and np.all(cell.bounds_min < hi)
            if overlaps and not fully:
                total += cell.count
        return total


    cell = max(model.cells_[level].values(), key=lambda c: c.count)
    rect_aligned = [
        (cell.bounds_min[0], cell.bounds_max[0]),
        (cell.bounds_min[1], cell.bounds_max[1]),
    ]
    res = model.query_rect(rect_aligned, level=level)
    assert res["count"] == direct_count(rect_aligned)


    res_grid = model.factor ** level
    step = (model.bounds_max_ - model.bounds_min_) / res_grid
    base_lo = model.bounds_min_ + 4 * step
    base_hi = model.bounds_min_ + 7 * step
    shift = 0.3 * step
    rect_off = [
        (base_lo[0] + shift[0], base_hi[0] + shift[0]),
        (base_lo[1] + shift[1], base_hi[1] + shift[1]),
    ]
    res_off = model.query_rect(rect_off, level=level)
    assert res_off["count"] <= direct_count(rect_off)
    assert abs(res_off["count"] - direct_count(rect_off)) <= cut_points(rect_off)


def test_determinism(tmp_path):
    """STING tất định: fit lại cho cùng nhãn; load(model) ≡ refit khi predict."""
    X, _ = make_blobs(
        n_samples=200, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=7
    )
    m1 = STING(n_levels=3, factor=4, min_count=3).fit(X)
    l1 = m1.cluster(level=2, connectivity=1)
    m2 = STING(n_levels=3, factor=4, min_count=3).fit(X)
    l2 = m2.cluster(level=2, connectivity=1)
    assert np.array_equal(l1, l2)

    path = tmp_path / "determinism.pkl"
    m1.save(path)
    loaded = STING.load(path)
    assert np.array_equal(loaded.predict(X), l2)
    assert np.array_equal(loaded.cluster(level=2, connectivity=1), l2)


def test_significance_z_collapses():
    """z rất lớn loại mọi ô dày → k=0, 100% nhiễu, và cluster() cảnh báo rõ ràng.

    Dữ liệu không phương sai (mọi điểm trùng nhau): parent.std = 0 nên điều kiện
    z không bao giờ thỏa với z > 0 — tất định, không phụ thuộc dữ liệu ngẫu nhiên.
    """
    X = np.zeros((20, 2))
    model = STING(n_levels=2, factor=2, min_count=1, significance_z=50).fit(X)
    with pytest.warns(UserWarning, match="significance_z"):
        labels = model.cluster(level=1, connectivity=1)
    assert model.n_clusters_ == 0
    assert np.all(labels == -1)


def test_significance_z_warning_points_at_caller():
    """Cảnh báo k=0 phải trỏ về file gọi cluster() (stacklevel=2), không trỏ vào src/sting.py."""
    X = np.zeros((20, 2))
    model = STING(n_levels=2, factor=2, min_count=1, significance_z=50).fit(X)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        caller_line = inspect.currentframe().f_lineno + 1
        model.cluster(level=1, connectivity=1)

    assert len(caught) == 1, f"cần đúng 1 cảnh báo, nhận {len(caught)}"
    warning = caught[0]
    assert Path(warning.filename).resolve() == Path(__file__).resolve()
    assert warning.lineno == caller_line
    assert warning.category is UserWarning


def test_min_count_negative_rejected():
    """min_count < 0 làm sai ngưỡng ô dày — phải ValueError khi khởi tạo."""
    with pytest.raises(ValueError, match="min_count"):
        STING(n_levels=2, factor=2, min_count=-1)


def test_fit_rejects_excessive_grid_volume():
    """Tham số lưới quá lớn phải báo ValueError rõ, không lỗi NumPy giữa fit."""
    X = np.random.default_rng(0).normal(size=(20, 4))
    model = STING(n_levels=5, factor=16)
    with pytest.raises(ValueError, match="lưới quá lớn"):
        model.fit(X)


def test_fit_rejects_nan_and_inf():
    """fit() từ chối NaN/inf trong X."""
    model = STING(n_levels=2, factor=2, min_count=1)
    base = np.random.default_rng(0).normal(size=(10, 2))
    with pytest.raises(ValueError, match="NaN"):
        model.fit(np.vstack([base, [np.nan, 0.0]]))
    with pytest.raises(ValueError, match="NaN"):
        model.fit(np.vstack([base, [0.0, np.inf]]))


def test_fit_rejects_empty_samples():
    """fit() với n_samples=0 phải ValueError."""
    model = STING(n_levels=2, factor=2, min_count=1)
    with pytest.raises(ValueError, match="không rỗng"):
        model.fit(np.empty((0, 2)))


def test_fit_rejects_no_features_without_invalidating_a_fitted_model():
    """An empty feature selection must raise a clear error, not an IndexError."""
    points = np.array([[0.0, 0.0], [1.0, 1.0]])
    model = STING(n_levels=2, factor=2, min_count=1).fit(points)
    labels = model.cluster()
    with pytest.raises(ValueError, match="không rỗng"):
        model.fit(np.empty((3, 0)))
    np.testing.assert_array_equal(model.predict(points), labels)


def test_predict_non_finite_returns_noise_without_warning():
    """predict(): hàng NaN/inf nhận -1, không gọi _assign (không RuntimeWarning)."""
    X, _ = make_blobs(
        n_samples=120, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=42
    )
    model = STING(n_levels=3, factor=4, min_count=3).fit(X)
    model.cluster(level=2, connectivity=1)
    bad = np.array([[np.nan, 0.0], [0.0, np.inf], [6.0, 6.0]])
    pred = model.predict(bad)
    assert list(pred[:2]) == [-1, -1]
    assert pred[2] != -1


def test_query_rect_validates_fit_level_and_shape():
    """query_rect() phải báo lỗi rõ khi chưa fit, level sai hoặc shape rect sai."""
    unfit = STING(n_levels=2, factor=2, min_count=1)
    with pytest.raises(RuntimeError, match="fit"):
        unfit.query_rect([(0, 1), (0, 1)])

    X = np.random.default_rng(0).normal(size=(20, 2))
    model = unfit.fit(X)
    with pytest.raises(ValueError, match="level"):
        model.query_rect([(0, 1), (0, 1)], level=2)
    with pytest.raises(ValueError, match="level"):
        model.query_rect([(0, 1), (0, 1)], level=-1)
    with pytest.raises(ValueError, match="rect"):
        model.query_rect([(0, 1)], level=1)
    with pytest.raises(ValueError, match="rect"):
        model.query_rect([0, 1], level=1)


def test_point_cell_index_and_cell_stats_guards_and_bounds():
    """point_cell_index và cell_stats phải chặn gọi trước fit và chặn level ngoài dải."""
    unfit = STING(n_levels=2, factor=2)
    with pytest.raises(RuntimeError, match="fit"):
        unfit.point_cell_index(0)
    with pytest.raises(RuntimeError, match="fit"):
        unfit.cell_stats(0)

    X = np.random.default_rng(42).normal(size=(25, 2))
    model = unfit.fit(X)

    with pytest.raises(ValueError, match="level"):
        model.point_cell_index(2)
    with pytest.raises(ValueError, match="level"):
        model.point_cell_index(-1)

    with pytest.raises(ValueError, match="level"):
        model.cell_stats(2)
    with pytest.raises(ValueError, match="level"):
        model.cell_stats(-1)

    pts_idx = model.point_cell_index(1)
    assert pts_idx.shape == (25, 2)
    cells = model.cell_stats(1)
    assert isinstance(cells, list) and len(cells) > 0
    assert all(isinstance(c, Cell) for c in cells)


def test_query_top_down_matches_query_rect_and_prunes_branches():
    """Truy vấn top-down có tỉa nhánh phải cho thống kê khớp query_rect và ít ô duyệt hơn."""
    from sklearn.datasets import make_blobs

    X, _ = make_blobs(n_samples=240, centers=[(-5.0, -5.0), (5.0, 5.0)], cluster_std=0.6, random_state=42)
    model = STING(n_levels=3, factor=4, min_count=3).fit(X)
    rect = [(3.0, 7.0), (3.0, 7.0)]

    ref = model.query_rect(rect, level=2)
    top_down = model.query_top_down(rect, confidence=0.95, level=2)

    assert top_down["count"] == ref["count"] > 0
    np.testing.assert_allclose(top_down["mean"], ref["mean"])
    np.testing.assert_allclose(top_down["std"], ref["std"])
    np.testing.assert_allclose(top_down["min"], ref["min"])
    np.testing.assert_allclose(top_down["max"], ref["max"])

    total_occupied = sum(len(model.cells_[lvl]) for lvl in range(3))
    assert top_down["pruned_cells"] > 0
    assert top_down["visited_cells"] < total_occupied


def test_query_top_down_empty_region():
    """Vùng ngoài miền dữ liệu phải bị tỉa sạch và trả count=0."""
    X = np.random.default_rng(7).normal(size=(80, 2))
    model = STING(n_levels=3, factor=4, min_count=3).fit(X)
    res = model.query_top_down([(10.0, 12.0), (10.0, 12.0)], confidence=0.95, level=2)
    assert res["count"] == 0
    assert res["mean"] is None
    assert res["pruned_cells"] > 0
    assert res["leaf_cells_matched"] == 0


def test_query_top_down_guards():
    """query_top_down phải kiểm tra fit(), confidence, level và shape của rect."""
    unfit = STING(n_levels=2, factor=2)
    with pytest.raises(RuntimeError, match="fit"):
        unfit.query_top_down([(0, 1), (0, 1)])

    model = unfit.fit(np.random.default_rng(0).normal(size=(30, 2)))
    with pytest.raises(ValueError, match="confidence"):
        model.query_top_down([(0, 1), (0, 1)], confidence=0.0)
    with pytest.raises(ValueError, match="confidence"):
        model.query_top_down([(0, 1), (0, 1)], confidence=1.2)
    with pytest.raises(ValueError, match="level"):
        model.query_top_down([(0, 1), (0, 1)], level=5)
    with pytest.raises(ValueError, match="rect"):
        model.query_top_down([(0, 1)], level=1)


@pytest.mark.parametrize("method", ["query_rect", "query_top_down"])
def test_invalid_query_cannot_masquerade_as_an_empty_region(method):
    points = np.array([[0.0, 0.0], [1.0, 1.0]])
    model = STING(n_levels=2, factor=2, min_count=1).fit(points)
    query = getattr(model, method)
    for rect in ([(np.nan, 1), (0, 1)], [(1, 0), (0, 1)]):
        with pytest.raises(ValueError, match="rect"):
            query(rect)
    assert query([(-np.inf, np.inf), (-np.inf, np.inf)])["count"] == len(points)


def test_fractional_level_and_connectivity_raise_before_state_changes():
    points = np.array([[0.0, 0.0], [1.0, 1.0]])
    model = STING(n_levels=2, factor=2, min_count=1).fit(points)
    labels = model.cluster()
    with pytest.raises(ValueError, match="connectivity"):
        model.cluster(connectivity=1.5)
    for method in (model.cluster, model.point_cell_index, model.cell_stats):
        with pytest.raises(ValueError, match="level"):
            method(level=0.5)
    for query in (model.query_rect, model.query_top_down):
        with pytest.raises(ValueError, match="level"):
            query([(0, 1), (0, 1)], level=0.5)
    np.testing.assert_array_equal(model.predict(points), labels)


def test_query_top_down_probabilistic_pruning_and_3d_neighbors():
    """Phủ nhánh tỉa xác suất khi hộp giao biên ô cha và lọc kết nối 3D connectivity=2."""
    rng = np.random.default_rng(123)
    # Hai cụm rất lệch mật độ tại hai đầu ô gốc để kích thích ngưỡng xác suất của query_top_down
    c_main = rng.normal(loc=[-5.0, -5.0], scale=0.25, size=(120, 2))
    c_corner = rng.normal(loc=[5.0, 5.0], scale=0.1, size=(10, 2))
    X = np.vstack([c_main, c_corner])
    model = STING(n_levels=3, factor=2, min_count=1, significance_z=1.0).fit(X)
    # Kiểm tra _parent_of ở level=0 trả None
    root_cell = model.cell_stats(0)[0]
    assert model._parent_of(root_cell) is None

    # Hộp chạm sát rìa cụm chính (vùng [min_, max_] vẫn giao nhẹ, nhưng p_any rất thấp)
    edge_rect = [(-4.2, -4.19), (-4.2, -4.19)]
    td = model.query_top_down(edge_rect, confidence=0.1, level=2)
    assert td["pruned_cells"] >= 1

    # Phân cụm 3D với connectivity=2 phải bỏ qua offset (±1, ±1, ±1) có bậc 3 > 2
    pts_3d = np.array([[0.1, 0.1, 0.1]] * 2 + [[0.9, 0.9, 0.9]] * 2)
    m3 = STING(n_levels=2, factor=2, min_count=1).fit(pts_3d)
    lab3 = m3.cluster(level=1, connectivity=2)
    assert sorted(set(lab3.tolist())) == [0, 1]


def test_query_rect_and_top_down_whole_grid_no_ulp_boundary_loss():
    """Sửa lỗi làm tròn ULP ở biên phải _accumulate: truy vấn toàn lưới phải giữ đủ mọi điểm."""
    for seed in range(25):
        X = np.random.default_rng(seed).uniform(-10.0, 10.0, size=(40, 3))
        for factor in (2, 3, 4):
            model = STING(n_levels=3, factor=factor, min_count=2).fit(X)
            whole_rect = list(zip(model.bounds_min_, model.bounds_max_, strict=True))
            qr = model.query_rect(whole_rect, level=2)
            td = model.query_top_down(whole_rect, confidence=0.95, level=2)
            assert qr["count"] == len(X)
            assert td["count"] == len(X)


def test_query_top_down_p_any_no_underflow_and_8d_non_exponential(monkeypatch):
    """Khử triệt tiêu 1-(1-p)^n khi p_one=1e-18 và không duyệt factor^d / 3^d trong 8D."""
    import time

    X = np.random.default_rng(7).normal(size=(180, 8))
    m8 = STING(n_levels=2, factor=4, min_count=2).fit(X)
    t0 = time.perf_counter()
    labels_c2 = m8.cluster(level=1, connectivity=2)
    assert len(labels_c2) == len(X)
    # 8D query_top_down trên hộp [lo, hi] phải khớp tuyệt đối query_rect và kết thúc nhanh
    rect8 = [(-0.8, 0.8)] * 8
    qr = m8.query_rect(rect8, level=1)
    td = m8.query_top_down(rect8, confidence=0.95, level=1)
    elapsed = time.perf_counter() - t0
    assert td["count"] == qr["count"]
    if qr["count"] > 0:
        np.testing.assert_allclose(td["mean"], qr["mean"], atol=1e-12)
    assert elapsed < 1.0

    # Nếu p_one = 1e-18 nhưng count rất lớn (1e18), p_any = 1 - exp(-1) ~ 0.632 >= 0.05 -> không bị tỉa nhầm
    small = STING(n_levels=2, factor=2, min_count=1).fit(np.array([[0.1, 0.1], [0.9, 0.9]]))
    root_cell = small.cell_stats(0)[0]
    root_cell.count = 10**18
    monkeypatch.setattr(STING, "_cell_rect_prob", staticmethod(lambda _c, _lo, _hi: 1e-18))
    res = small.query_top_down([(0.05, 0.95), (0.05, 0.95)], confidence=0.95, level=1)
    assert res["count"] == 2


def test_fit_on_bounds_validation_guards():
    """_fit_on_bounds phải chặn X rỗng/sai chiều, NaN/inf và bounds bất hợp lệ."""
    valid_bounds_min = np.array([0.0, 0.0])
    valid_bounds_max = np.array([1.0, 1.0])
    kw = {"n_levels": 2, "factor": 2, "min_count": 1}
    with pytest.raises(ValueError, match="2 chiều"):
        STING._fit_on_bounds(np.empty((0, 2)), valid_bounds_min, valid_bounds_max, **kw)
    with pytest.raises(ValueError, match="NaN/inf"):
        STING._fit_on_bounds(np.array([[0.2, np.nan]]), valid_bounds_min, valid_bounds_max, **kw)
    with pytest.raises(ValueError, match="shape"):
        STING._fit_on_bounds(np.array([[0.2, 0.3]]), np.array([0.0]), np.array([1.0]), **kw)
    with pytest.raises(ValueError, match="hữu hạn"):
        STING._fit_on_bounds(np.array([[0.2, 0.3]]), np.array([-np.inf, 0.0]), valid_bounds_max, **kw)
    with pytest.raises(ValueError, match="bounds_max"):
        STING._fit_on_bounds(np.array([[0.2, 0.3]]), np.array([1.0, 0.0]), np.array([1.0, 1.0]), **kw)


def test_query_top_down_prunes_zero_probability_branch():
    """Nhánh p_one <= 0.0 (erf bão hòa dưới Gaussian) kích hoạt tỉa p_any = 0.0 an toàn."""
    X = np.vstack([np.zeros((10_000, 2)), np.array([[0.95, 0.95], [1.0, 1.0]])])
    model = STING(n_levels=3, factor=2, min_count=1).fit(X)
    res = model.query_top_down([(0.90, 1.0), (0.90, 1.0)], confidence=0.95, level=2)
    assert res["count"] == 0
    assert res["pruned_cells"] >= 1


def test_query_top_down_can_miss_a_rare_cell():
    """A small occupied cell can be skipped by probabilistic pruning."""
    points = np.vstack([np.zeros((100, 2)), [[0.95, 0.95], [1.0, 1.0]]])
    model = STING(n_levels=3, factor=2, min_count=1).fit(points)
    rect = [(0.75, 1.0), (0.75, 1.0)]

    assert model.query_rect(rect, level=2)["count"] == 2
    assert model.query_top_down(rect, confidence=0.95, level=2)["count"] == 0
    assert model.query_top_down(rect, confidence=1.0, level=2)["count"] == 2
