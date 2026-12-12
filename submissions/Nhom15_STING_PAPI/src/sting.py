"""STING (STatistical INformation Grid) rút gọn, cài đặt bằng NumPy.

Tham khảo: Wei Wang, Jiong Yang & Richard R. Muntz (1997), "STING: A Statistical
Information Grid Approach to Spatial Data Mining", Proceedings of the 23rd
International Conference on Very Large Data Bases (VLDB '97), tr. 186–195,
Morgan Kaufmann. Liên kết toàn văn: https://www.vldb.org/conf/1997/P186.PDF

Lưới phân cấp: mức ``l`` chia mỗi chiều thành ``factor ** l`` đoạn bằng nhau.
Tầng lá thống kê trực tiếp từ dữ liệu (một lượt quét ``O(n)``), các tầng trên gộp
từ dưới lên từ ô con (``O(số ô)``) theo đúng tinh thần Wang et al. (1997).
Mỗi ô lưu count, mean, std, min, max theo từng chiều và giả định rút gọn phân phối
chuẩn theo từng trục (``distribution="normal"``, thay vì tự nhận dạng
normal/uniform/exponential/none như bài báo gốc).

Phần phân cụm (gom các thành phần liên thông của ô dày ``count >= min_count``, điểm
ngoài ô dày nhận ``-1``) là phần mở rộng của nhóm xây trên khung truy vấn thống kê
STING (tương tự CLIQUE/WaveCluster). Vì các ô cùng mức có thể tích bằng nhau,
``count`` tương đương mật độ; mặc định ``min_count = max(1, round(0.02 * n))``.

>>> import numpy as np
>>> from sting import STING
>>> X = np.random.default_rng(0).normal(size=(100, 2))
>>> labels = STING(n_levels=3, factor=4, min_count=5).fit(X).cluster(level=2)
"""
from __future__ import annotations

import itertools
import math
import pickle
import warnings
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from numbers import Integral, Real
from os import PathLike

import numpy as np

__all__ = ["Cell", "STING"]

_MAX_GRID_CELLS = 2**62


def _integer_parameter(value: int, name: str, minimum: int) -> int:
    """Reject invalid settings instead of silently truncating the grid definition."""
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name} phải là số nguyên >= {minimum}, nhận {value!r}")
    return int(value)


@dataclass
class Cell:
    """Một ô lưới tại một mức phân cấp."""

    level: int
    index: tuple[int, ...]
    bounds_min: np.ndarray
    bounds_max: np.ndarray
    count: int = 0
    mean: np.ndarray | None = None
    std: np.ndarray | None = None
    min_: np.ndarray | None = None
    max_: np.ndarray | None = None
    distribution: str = "normal"


class STING:
    """Lưới thống kê phân cấp cho phân cụm nhiều chiều."""

    def __init__(
        self,
        n_levels: int = 4,
        factor: int = 2,
        min_count: int | None = None,
        significance_z: float | None = None,
        significance_mode: str = "parent",
    ) -> None:
        """``min_count=None`` -> ``max(1, round(0.02 * n))``; ``significance_z=None`` tắt kiểm định z.

        ``significance_mode``: ``"parent"`` (so trực tiếp với ô cha) hoặc ``"complement"``
        (kiểm định hai mẫu giữa ô con và phần còn lại của ô cha, loại chính ô con).
        """
        self.n_levels = _integer_parameter(n_levels, "n_levels", 1)
        self.factor = _integer_parameter(factor, "factor", 2)
        self.min_count = (
            None if min_count is None else _integer_parameter(min_count, "min_count", 0)
        )
        if significance_z is not None:
            if (
                isinstance(significance_z, (bool, np.bool_))
                or not isinstance(significance_z, Real)
                or not np.isfinite(significance_z)
                or significance_z < 0
            ):
                raise ValueError("significance_z phải là số hữu hạn >= 0 hoặc None")
            significance_z = float(significance_z)
        self.significance_z = significance_z
        if significance_mode not in ("parent", "complement"):
            raise ValueError(
                f"significance_mode phải là 'parent' hoặc 'complement', nhận {significance_mode!r}"
            )
        self.significance_mode = significance_mode

    def fit(self, X: np.ndarray) -> STING:
        """Xây lưới và thống kê từng ô; gọi lại cluster() trước predict()."""
        X = np.asarray(X, dtype=float)
        if X.ndim != 2 or X.shape[0] == 0 or X.shape[1] == 0:
            raise ValueError("X phải là mảng 2 chiều (n_samples, n_dims) không rỗng")
        if not np.all(np.isfinite(X)):
            raise ValueError("X chứa NaN/inf; xử lý trước khi fit")

        for name in ("label_of_", "n_clusters_", "cluster_level_", "_cell_comp_"):
            self.__dict__.pop(name, None)

        n = X.shape[0]
        lo = X.min(axis=0)
        hi = X.max(axis=0)
        width = hi - lo
        width[width == 0.0] = 1.0
        self.bounds_min_, self.bounds_max_ = lo, np.maximum(hi, lo + width)

        self.min_count_ = (
            int(self.min_count)
            if self.min_count is not None
            else max(1, int(round(0.02 * n)))
        )
        self._build_grid(X)
        return self

    def _build_grid(self, X: np.ndarray) -> None:
        """Xây lưới và thống kê mọi mức từ ``bounds_min_``/``bounds_max_`` hiện hành.

        Điểm vào chung cho fit() thường và các không gian biến đổi (ví dụ quantile
        trong QuantileSTING) để tránh hai đường code lệch nhau khi sửa lưới.
        """
        n, d = X.shape

        # Guard trước khi mutate trạng thái: fit thất bại không để lại model nửa vời
        max_res = self.factor ** (self.n_levels - 1)
        grid_cells = max_res ** d
        if max_res > _MAX_GRID_CELLS or grid_cells > _MAX_GRID_CELLS:
            raise ValueError(
                f"lưới quá lớn (res={max_res}, số ô={grid_cells}); "
                f"giảm n_levels, factor hoặc số chiều (giới hạn {_MAX_GRID_CELLS} ô)"
            )

        self.n_samples_, self.n_dims_ = n, d

        self.cells_: dict[int, dict[tuple[int, ...], Cell]] = {}
        self._point_idx_: dict[int, np.ndarray] = {}
        self._flat_: dict[int, np.ndarray] = {}

        leaf_level = self.n_levels - 1
        leaf_res = self.factor ** leaf_level
        leaf_idx, leaf_flat = self._assign(X, leaf_res)
        self._point_idx_[leaf_level] = leaf_idx
        self._flat_[leaf_level] = leaf_flat
        self.cells_[leaf_level] = self._accumulate(
            X, leaf_flat, leaf_res, leaf_level
        )
        for level in range(leaf_level - 1, -1, -1):
            res = self.factor ** level
            idx = self._point_idx_[level + 1] // self.factor
            flat = np.ravel_multi_index(
                tuple(idx[:, k] for k in range(self.n_dims_)), (res,) * self.n_dims_
            )
            self._point_idx_[level] = idx
            self._flat_[level] = flat
            step = (self.bounds_max_ - self.bounds_min_) / res
            by_parent: dict[tuple[int, ...], list[Cell]] = {}
            for child_key, child in self.cells_[level + 1].items():
                parent_key = tuple(c // self.factor for c in child_key)
                by_parent.setdefault(parent_key, []).append(child)
            self.cells_[level] = {
                parent_key: self._aggregate_children(
                    children, level, parent_key, res, step=step
                )
                for parent_key, children in by_parent.items()
            }

    @classmethod
    def _fit_on_bounds(
        cls,
        X: np.ndarray,
        bounds_min: np.ndarray,
        bounds_max: np.ndarray,
        *,
        n_levels: int,
        factor: int,
        min_count: int,
    ) -> STING:
        """Fit trên biên ngoài cung cấp sẵn (không gian đã biến đổi), dùng cho QuantileSTING."""
        X = np.asarray(X, dtype=float)
        if X.ndim != 2 or X.shape[0] == 0 or X.shape[1] == 0:
            raise ValueError("X phải là mảng 2 chiều (n_samples, n_dims) không rỗng")
        if not np.all(np.isfinite(X)):
            raise ValueError("X chứa NaN/inf; xử lý trước khi fit")
        bounds_min = np.asarray(bounds_min, dtype=float)
        bounds_max = np.asarray(bounds_max, dtype=float)
        if bounds_min.shape != (X.shape[1],) or bounds_max.shape != (X.shape[1],):
            raise ValueError(
                f"bounds cần shape ({X.shape[1]},), nhận {bounds_min.shape} và {bounds_max.shape}"
            )
        if not np.all(np.isfinite(bounds_min)) or not np.all(np.isfinite(bounds_max)):
            raise ValueError("bounds phải hữu hạn")
        if np.any(bounds_max <= bounds_min):
            raise ValueError("bounds_max phải lớn hơn bounds_min từng chiều")

        model = cls(n_levels=n_levels, factor=factor, min_count=min_count)
        model.bounds_min_ = bounds_min
        model.bounds_max_ = bounds_max
        model.min_count_ = int(min_count)
        model._build_grid(X)
        return model

    def cluster(self, level: int | None = None, connectivity: int = 1) -> np.ndarray:
        """Nhãn cụm của từng điểm tại mức ``level``; -1 là nhiễu.

        connectivity=1: ô kề mặt; connectivity=số chiều: gồm cả ô kề góc.
        """
        if not hasattr(self, "cells_"):
            raise RuntimeError("Hãy gọi fit(X) trước khi cluster()")
        if level is None:
            level = self.n_levels - 1
        level = _integer_parameter(level, "level", 0)
        if not (0 <= level < self.n_levels):
            raise ValueError(
                f"level phải thuộc [0, {self.n_levels - 1}], nhận {level}"
            )
        connectivity = _integer_parameter(connectivity, "connectivity", 1)
        res = self.factor ** level

        dense_set = {
            key
            for key, cell in self.cells_[level].items()
            if self._is_dense(cell, level)
        }
        if self.significance_z is not None and not dense_set:
            warnings.warn(
                "significance_z loại mọi ô dày → k=0 (toàn bộ điểm nhận -1); "
                "hãy giảm significance_z hoặc min_count.",
                stacklevel=2,
            )

        label_of: dict[tuple[int, ...], int] = {}
        comp = 0
        for start in sorted(dense_set):
            if start in label_of:
                continue
            stack = [start]
            label_of[start] = comp
            while stack:
                cur = stack.pop()
                for nb in self._neighbors(cur, res, connectivity):
                    if nb in dense_set and nb not in label_of:
                        label_of[nb] = comp
                        stack.append(nb)
            comp += 1

        cell_to_comp = {
            int(np.ravel_multi_index(key, (res,) * self.n_dims_)): cid
            for key, cid in label_of.items()
        }
        labels = np.array(
            [cell_to_comp.get(int(f), -1) for f in self._flat_[level]], dtype=int
        )

        self.label_of_ = label_of
        self.n_clusters_ = comp
        self.cluster_level_ = level
        self._cell_comp_ = cell_to_comp
        return labels

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Nhãn cụm cho điểm mới (sau fit + cluster).

        Trả -1 nếu ô chứa điểm không thuộc cụm nào, điểm nằm ngoài vùng dữ liệu
        huấn luyện, hoặc chứa NaN/inf.
        """
        if not hasattr(self, "_cell_comp_"):
            raise RuntimeError("Hãy gọi fit(X) rồi cluster() trước khi predict()")
        X = np.asarray(X, dtype=float)
        if X.ndim == 1:
            X = X.reshape(1, -1)
        if X.ndim != 2 or X.shape[1] != self.n_dims_:
            raise ValueError(f"X cần đúng {self.n_dims_} chiều, nhận shape={X.shape}")
        in_support = self._in_training_support(X)
        preds = np.full(X.shape[0], -1, dtype=int)
        if np.any(in_support):
            _, flat = self._assign_for_level(X[in_support], self.cluster_level_)
            preds[in_support] = [
                self._cell_comp_.get(int(f), -1) for f in flat
            ]
        return preds

    def save(self, path: str | PathLike[str]) -> None:
        """Lưu model bằng pickle."""
        with open(path, "wb") as fh:
            pickle.dump(self, fh)

    @classmethod
    def load(cls, path: str | PathLike[str]) -> STING:
        """Nạp model từ save(); chỉ nạp file tin cậy (pickle)."""
        with open(path, "rb") as fh:
            obj = pickle.load(fh)
        if not isinstance(obj, cls):
            raise TypeError("File không chứa đối tượng STING")
        return obj

    def query_rect(
        self,
        rect: Sequence[Sequence[float]] | np.ndarray,
        level: int | None = None,
    ) -> dict[str, int | np.ndarray | None]:
        """Thống kê gộp của các ô nằm trọn trong ``rect`` = [(lo0, hi0), ...]."""
        lo, hi, level = self._validate_query(rect, level, caller="query_rect()")
        matched = [
            cell
            for cell in self.cells_[level].values()
            if np.all(cell.bounds_min >= lo) and np.all(cell.bounds_max <= hi)
        ]
        return self._merge_cells(matched)

    def query_top_down(
        self,
        rect: Sequence[Sequence[float]] | np.ndarray,
        confidence: float = 0.95,
        level: int | None = None,
        include_partial: bool = False,
    ) -> dict[str, int | float | np.ndarray | None]:
        """Truy vấn vùng từ trên xuống (Wang 1997), tỉa nhánh có xác suất nằm trong ``rect`` thấp.

        Khi ``include_partial=True``, các ô lá cắt biên không bị loại bỏ hoàn toàn mà được
        cộng góp ước lượng ``cell.count * p_one`` theo tinh thần bài báo gốc.
        """
        lo, hi, target_level = self._validate_query(rect, level, caller="query_top_down()")
        if not (0.0 < confidence <= 1.0):
            raise ValueError(f"confidence phải thuộc (0, 1], nhận {confidence}")

        root = self.cells_[0].get((0,) * self.n_dims_)
        frontier: list[Cell] = [root] if root is not None else []
        matched_entries: list[tuple[Cell, float, np.ndarray | None, np.ndarray | None]] = []
        visited_cells = 0
        pruned_cells = 0
        partial_cells = 0

        n_branch = self.factor ** self.n_dims_
        for lvl in range(target_level + 1):
            next_frontier: list[Cell] = []
            visited_cells += len(frontier)
            expand_parents: list[Cell] = []
            for cell in frontier:
                if (
                    np.any(cell.bounds_max < lo)
                    or np.any(cell.bounds_min > hi)
                    or np.any(cell.max_ < lo)
                    or np.any(cell.min_ > hi)
                ):
                    pruned_cells += 1
                    continue
                inside = np.all(cell.bounds_min >= lo) and np.all(cell.bounds_max <= hi)
                if lvl < target_level:
                    p_one = self._cell_rect_prob(cell, lo, hi)
                    p_any = self._any_in_rect_prob(p_one, cell.count)
                    if not inside and p_any < (1.0 - confidence):
                        pruned_cells += 1
                        continue
                    expand_parents.append(cell)
                elif inside:
                    matched_entries.append((cell, float(cell.count), None, None))
                elif include_partial:
                    p_one = self._cell_rect_prob(cell, lo, hi)
                    p_any = self._any_in_rect_prob(p_one, cell.count)
                    if p_one <= 0.0 or p_any < (1.0 - confidence):
                        pruned_cells += 1
                        continue
                    partial_cells += 1
                    matched_entries.append(
                        (
                            cell,
                            float(cell.count) * p_one,
                            np.maximum(cell.min_, lo),
                            np.minimum(cell.max_, hi),
                        )
                    )
                else:
                    pruned_cells += 1
            if lvl < target_level and expand_parents:
                child_map = self.cells_[lvl + 1]
                if len(child_map) < len(expand_parents) * n_branch:
                    by_parent: dict[tuple[int, ...], list[Cell]] = {}
                    for ckey, child in child_map.items():
                        pkey = tuple(c // self.factor for c in ckey)
                        by_parent.setdefault(pkey, []).append(child)
                    for parent_cell in expand_parents:
                        children = by_parent.get(parent_cell.index)
                        if children:
                            next_frontier.extend(children)
                else:
                    for parent_cell in expand_parents:
                        prefix = parent_cell.index
                        for offsets in itertools.product(range(self.factor), repeat=self.n_dims_):
                            ckey = tuple(p * self.factor + o for p, o in zip(prefix, offsets, strict=True))
                            child = child_map.get(ckey)
                            if child is not None:
                                next_frontier.append(child)
            frontier = next_frontier

        total_weight, stats = self._merge_weighted_cells(matched_entries)
        if include_partial:
            stats["estimated_count"] = float(total_weight)
            stats["partial_cells_matched"] = partial_cells
        stats["visited_cells"] = visited_cells
        stats["pruned_cells"] = pruned_cells
        stats["leaf_cells_matched"] = len(matched_entries)
        return stats

    def _validate_query(
        self,
        rect: Sequence[Sequence[float]] | np.ndarray,
        level: int | None,
        *,
        caller: str,
    ) -> tuple[np.ndarray, np.ndarray, int]:
        if not hasattr(self, "cells_"):
            raise RuntimeError(f"Hãy gọi fit(X) trước khi {caller}")
        if level is None:
            level = self.n_levels - 1
        level = _integer_parameter(level, "level", 0)
        if not (0 <= level < self.n_levels):
            raise ValueError(
                f"level phải thuộc [0, {self.n_levels - 1}], nhận {level}"
            )
        rect_arr = np.asarray(rect, dtype=float)
        if rect_arr.ndim != 2 or rect_arr.shape != (self.n_dims_, 2):
            raise ValueError(
                f"rect cần shape ({self.n_dims_}, 2), nhận {rect_arr.shape}"
            )
        if np.isnan(rect_arr).any() or np.any(rect_arr[:, 0] > rect_arr[:, 1]):
            raise ValueError("rect không được chứa NaN và phải có cận dưới <= cận trên")
        return rect_arr[:, 0], rect_arr[:, 1], level

    @staticmethod
    def _any_in_rect_prob(p_one: float, count: int) -> float:
        """Xác suất có ít nhất 1 trong ``count`` điểm rơi vào vùng (tránh triệt tiêu float64)."""
        if p_one >= 1.0:
            return 1.0
        if p_one <= 0.0 or count <= 0:
            return 0.0
        return float(-math.expm1(count * math.log1p(-p_one)))

    def _merge_weighted_cells(
        self,
        entries: Sequence[tuple[Cell, float, np.ndarray | None, np.ndarray | None]],
    ) -> tuple[float, dict[str, int | float | np.ndarray | None]]:
        """Gộp thống kê các ô theo trọng số dương, tái dùng cho ô trọn và ô cắt biên.

        ``count`` luôn là ``int(round(total))`` — quy tắc làm tròn duy nhất, mọi
        call-site dùng trực tiếp giá trị này.
        """
        total = 0.0
        origin = np.zeros(self.n_dims_)
        mean_offset = np.zeros(self.n_dims_)
        m2 = np.zeros(self.n_dims_)
        mins = np.full(self.n_dims_, np.inf)
        maxs = np.full(self.n_dims_, -np.inf)

        for cell, w, min_override, max_override in entries:
            if w <= 0.0:
                continue
            if total == 0.0:
                origin = cell.mean
            new_total = total + w
            weight = w / new_total

            delta = (cell.mean - origin) - mean_offset
            m2 += w * cell.std ** 2 + total * weight * delta ** 2
            mean_offset += weight * delta
            total = new_total
            mins = np.minimum(mins, cell.min_ if min_override is None else min_override)
            maxs = np.maximum(maxs, cell.max_ if max_override is None else max_override)

        if total <= 0.0:
            return 0.0, {"count": 0, "mean": None, "std": None, "min": None, "max": None}
        return total, {
            "count": int(round(total)),
            "mean": origin + mean_offset,
            "std": np.sqrt(np.maximum(0.0, m2) / total),
            "min": mins,
            "max": maxs,
        }

    def _merge_cells(self, cells: Sequence[Cell]) -> dict[str, int | np.ndarray | None]:
        _, stats = self._merge_weighted_cells(
            [(cell, float(cell.count), None, None) for cell in cells]
        )
        return stats

    @staticmethod
    def _cell_rect_prob(cell: Cell, lo: np.ndarray, hi: np.ndarray) -> float:
        """Xác suất xấp xỉ theo phân phối chuẩn các chiều ô rơi vào vùng ``[lo, hi]``."""
        prob = 1.0
        inv_sqrt2 = 1.0 / math.sqrt(2.0)
        for mu, sigma, low, high in zip(cell.mean, cell.std, lo, hi, strict=True):
            if sigma <= 0.0:
                p_dim = 1.0 if low <= mu <= high else 0.0
            else:
                cdf_hi = 0.5 * (1.0 + math.erf((high - mu) * inv_sqrt2 / sigma))
                cdf_lo = 0.5 * (1.0 + math.erf((low - mu) * inv_sqrt2 / sigma))
                p_dim = max(0.0, min(1.0, cdf_hi - cdf_lo))
            prob *= p_dim
        return float(max(0.0, min(1.0, prob)))

    def point_cell_index(self, level: int) -> np.ndarray:
        """Chỉ số ô của mỗi điểm tại ``level``, shape (n, d)."""
        if not hasattr(self, "_point_idx_"):
            raise RuntimeError("Hãy gọi fit(X) trước khi point_cell_index()")
        level = _integer_parameter(level, "level", 0)
        if not (0 <= level < self.n_levels):
            raise ValueError(
                f"level phải thuộc [0, {self.n_levels - 1}], nhận {level}"
            )
        return self._point_idx_[level].copy()

    def cell_stats(self, level: int) -> list[Cell]:
        """Các ô có dữ liệu tại ``level``, sắp theo chỉ số."""
        if not hasattr(self, "cells_"):
            raise RuntimeError("Hãy gọi fit(X) trước khi cell_stats()")
        level = _integer_parameter(level, "level", 0)
        if not (0 <= level < self.n_levels):
            raise ValueError(
                f"level phải thuộc [0, {self.n_levels - 1}], nhận {level}"
            )
        return [self.cells_[level][k] for k in sorted(self.cells_[level])]

    def _in_training_support(self, X: np.ndarray) -> np.ndarray:
        """Kiểm tra cực trị đã quan sát từ ô gốc, kể cả model lưu trước đây."""
        root = self.cells_[0][(0,) * self.n_dims_]
        return np.isfinite(X).all(axis=1) & ((X >= root.min_) & (X <= root.max_)).all(axis=1)

    def _assign_for_level(self, X: np.ndarray, level: int) -> tuple[np.ndarray, np.ndarray]:
        """Gán chỉ số ô tại ``level`` nhất quán với phân cấp từ tầng lá."""
        if level == self.n_levels - 1:
            return self._assign(X, self.factor ** level)
        leaf_res = self.factor ** (self.n_levels - 1)
        idx, _ = self._assign(X, leaf_res)
        idx = idx // (self.factor ** (self.n_levels - 1 - level))
        res = self.factor ** level
        flat = np.ravel_multi_index(
            tuple(idx[:, k] for k in range(self.n_dims_)), (res,) * self.n_dims_
        )
        return idx, flat

    def _assign(self, X: np.ndarray, res: int) -> tuple[np.ndarray, np.ndarray]:
        """Chỉ số ô (theo chiều và phẳng) của từng điểm trên lưới ``res`` ô/chiều."""
        span = self.bounds_max_ - self.bounds_min_
        span[span == 0.0] = 1.0
        idx = np.floor((X - self.bounds_min_) / span * res).astype(np.int64)
        np.clip(idx, 0, res - 1, out=idx)
        flat = np.ravel_multi_index(
            tuple(idx[:, k] for k in range(self.n_dims_)), (res,) * self.n_dims_
        )
        return idx, flat

    def _cell_bounds(
        self, key: tuple[int, ...], res: int, step: np.ndarray | None = None
    ) -> tuple[np.ndarray, np.ndarray]:
        """Biên chính xác của ô ``key`` ở độ phân giải ``res`` (khóa biên đầu/cuối)."""
        if step is None:
            step = (self.bounds_max_ - self.bounds_min_) / res
        key_arr = np.asarray(key, dtype=float)
        # Khóa chính xác biên đầu (key=0) và biên cuối (key=res-1) tránh sai số ULP vượt bounds_max_
        bmin = np.where(key_arr == 0, self.bounds_min_, self.bounds_min_ + key_arr * step)
        bmax = np.where(key_arr == res - 1, self.bounds_max_, self.bounds_min_ + (key_arr + 1) * step)
        return bmin, bmax

    def _aggregate_children(
        self,
        children: Sequence[Cell],
        level: int,
        key: tuple[int, ...],
        res: int,
        step: np.ndarray | None = None,
    ) -> Cell:
        """Gộp thống kê ô cha từ các ô con trực tiếp thay vì quét lại dữ liệu."""
        bmin, bmax = self._cell_bounds(key, res, step=step)
        merged = self._merge_cells(children)
        return Cell(
            level=level,
            index=key,
            bounds_min=bmin,
            bounds_max=bmax,
            count=int(merged["count"]),
            mean=merged["mean"],
            std=merged["std"],
            min_=merged["min"],
            max_=merged["max"],
        )

    def _accumulate(
        self, X: np.ndarray, flat: np.ndarray, res: int, level: int
    ) -> dict[tuple[int, ...], Cell]:
        """Thống kê từng ô bằng một lượt nhóm điểm theo ``flat``."""
        step = (self.bounds_max_ - self.bounds_min_) / res
        cells: dict[tuple[int, ...], Cell] = {}

        order = np.argsort(flat, kind="stable")
        sorted_flat = flat[order]
        boundaries = np.flatnonzero(np.diff(sorted_flat)) + 1
        for group in np.split(order, boundaries):
            key = tuple(int(m) for m in np.unravel_index(int(flat[group[0]]), (res,) * self.n_dims_))
            pts = X[group]
            bmin, bmax = self._cell_bounds(key, res, step=step)
            cells[key] = Cell(
                level=level,
                index=key,
                bounds_min=bmin,
                bounds_max=bmax,
                count=int(pts.shape[0]),
                mean=pts.mean(axis=0),
                std=pts.std(axis=0),
                min_=pts.min(axis=0),
                max_=pts.max(axis=0),
            )
        return cells

    def _is_dense(self, cell: Cell, level: int) -> bool:
        """``count >= min_count``; nếu có ``significance_z`` thì thêm kiểm định z theo ``significance_mode``.

        Mẫu quá nhỏ không đủ dữ liệu để kiểm định (std suy biến khi chỉ có 1 điểm):
        ``cell.count < 2`` hoặc ``n_other < 2`` (mode ``"complement"``) → coi là dense.
        """
        if cell.count < self.min_count_:
            return False
        if self.significance_z is None or level == 0:
            return True
        if cell.count < 2:
            # Ô 1 điểm: std = 0 (ddof=0) làm se suy biến, z-test mất giá trị
            return True
        parent = self._parent_of(cell)
        if parent is None or parent.count == 0:
            return True
        if getattr(self, "significance_mode", "parent") == "complement":
            n_other = parent.count - cell.count
            if n_other < 2:
                # Phần bù 1 điểm: other_var = 0 (0 bậc tự do), se suy biến
                return True
            other_mean = (parent.count * parent.mean - cell.count * cell.mean) / n_other
            other_m2 = np.maximum(
                0.0,
                parent.count * (parent.std ** 2)
                - cell.count * (cell.std ** 2)
                - (cell.count * parent.count / n_other) * ((cell.mean - parent.mean) ** 2),
            )
            other_var = other_m2 / n_other
            se = np.sqrt((cell.std ** 2) / cell.count + other_var / n_other)
            diff = np.abs(cell.mean - other_mean)
            return bool(np.any(diff > self.significance_z * se))
        se = parent.std / np.sqrt(cell.count)
        diff = np.abs(cell.mean - parent.mean)
        return bool(np.any(diff > self.significance_z * se))

    def _parent_of(self, cell: Cell) -> Cell | None:
        """Ô cha ở mức trên; None ở mức 0."""
        if cell.level == 0:
            return None
        pidx = tuple(i // self.factor for i in cell.index)
        return self.cells_[cell.level - 1].get(pidx)

    def _neighbors(
        self, index: tuple[int, ...], res: int, connectivity: int
    ) -> Iterator[tuple[int, ...]]:
        """Các ô kề hợp lệ có tối đa ``connectivity`` tọa độ khác 0."""
        if connectivity == 1:
            for axis, coord in enumerate(index):
                for step in (-1, 1):
                    neighbor = coord + step
                    if 0 <= neighbor < res:
                        yield (*index[:axis], neighbor, *index[axis + 1:])
            return

        d = self.n_dims_
        k_max = min(connectivity, d)
        for r in range(1, k_max + 1):
            for dims in itertools.combinations(range(d), r):
                for signs in itertools.product((-1, 1), repeat=r):
                    cand = list(index)
                    valid = True
                    for dim, s in zip(dims, signs, strict=True):
                        c = cand[dim] + s
                        if not (0 <= c < res):
                            valid = False
                            break
                        cand[dim] = c
                    if valid:
                        yield tuple(cand)
