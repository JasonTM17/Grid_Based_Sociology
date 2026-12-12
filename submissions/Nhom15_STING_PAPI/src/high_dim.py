"""Phân tích STING chiều cao: lưới thích nghi quantile, khai phá subspace CLIQUE và thang thưa lưới.

Tham khảo phương pháp gốc:
- STING: Wei Wang, Jiong Yang & Richard R. Muntz (1997), "STING: A Statistical
  Information Grid Approach to Spatial Data Mining", VLDB '97, tr. 186–195.
  https://www.vldb.org/conf/1997/P186.PDF
- CLIQUE: Rakesh Agrawal, Johannes Gehrke, Dimitrios Gunopulos & Prabhakar Raghavan
  (1998), "Automatic Subspace Clustering of High Dimensional Data for Data Mining
  Applications", ACM SIGMOD '98, tr. 94–105.
  https://doi.org/10.1145/276305.276314

Các lớp và hàm dùng chung được tách khỏi `src/sting.py` để giữ nguyên cấu hình đóng băng 2D,
đồng thời bảo đảm mọi biên độ chia ô quantile hoặc khai phá không gian con chỉ học trên tập train.
"""
from __future__ import annotations

import itertools
import math
from collections import deque
from dataclasses import dataclass
from typing import Iterable

import numpy as np
from sklearn.metrics import silhouette_score

from src.sting import STING, _MAX_GRID_CELLS


def _validate_matrix(X: np.ndarray, name: str = "X") -> np.ndarray:
    arr = np.asarray(X, dtype=float)
    if arr.ndim != 2 or arr.shape[0] == 0 or arr.shape[1] == 0:
        raise ValueError(f"{name} phải là mảng 2 chiều (n_samples, n_dims) không rỗng")
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"{name} chứa NaN/inf; cần lọc trước khi gọi fit/transform")
    return arr


@dataclass(frozen=True)
class QuantileWarper:
    """Ánh xạ từng trục từ không gian gốc về thứ hạng tích lũy thực nghiệm [0, 1] theo tập train."""

    train_min: np.ndarray
    train_max: np.ndarray
    sorted_columns: tuple[np.ndarray, ...]

    @classmethod
    def fit(cls, X: np.ndarray) -> QuantileWarper:
        arr = _validate_matrix(X, "X")
        train_min = arr.min(axis=0).copy()
        train_max = arr.max(axis=0).copy()
        cols = tuple(np.sort(arr[:, j]).copy() for j in range(arr.shape[1]))
        return cls(train_min=train_min, train_max=train_max, sorted_columns=cols)

    def in_support(self, X: np.ndarray) -> np.ndarray:
        arr = _validate_matrix(X, "X")
        if arr.shape[1] != len(self.sorted_columns):
            raise ValueError(
                f"số chiều X={arr.shape[1]} khác lúc fit ({len(self.sorted_columns)})"
            )
        return np.all((arr >= self.train_min) & (arr <= self.train_max), axis=1)

    def transform(self, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Biến đổi X sang tọa độ quantile và trả về kèm mặt nạ trong miền hỗ trợ train."""
        arr = _validate_matrix(X, "X")
        if arr.shape[1] != len(self.sorted_columns):
            raise ValueError(
                f"số chiều X={arr.shape[1]} khác lúc fit ({len(self.sorted_columns)})"
            )
        support = self.in_support(arr)
        out = np.empty_like(arr, dtype=float)
        for j, col_sorted in enumerate(self.sorted_columns):
            n = len(col_sorted)
            left = np.searchsorted(col_sorted, arr[:, j], side="left")
            right = np.searchsorted(col_sorted, arr[:, j], side="right")
            out[:, j] = (left + right) / (2.0 * n)
        return out, support


class QuantileSTING:
    """STING trên không gian chia ô quantile thích nghi học hoàn toàn từ tập train.

    Khi ``min_count=None`` và ``density_multiplier`` được đặt, ngưỡng ô dày được quy đổi
    tỷ lệ với mật độ kỳ vọng dưới phân bố biên đồng nhất: ``ceil(multiplier * n / (factor**level)**d)``.
    """

    def __init__(
        self,
        n_levels: int = 3,
        factor: int = 2,
        min_count: int | None = None,
        density_multiplier: float | None = None,
        density_level: int | None = None,
    ) -> None:
        if n_levels < 1 or factor < 2:
            raise ValueError("n_levels >= 1 và factor >= 2")
        if min_count is not None and min_count < 1:
            raise ValueError("min_count phải >= 1")
        if density_multiplier is not None and density_multiplier <= 0:
            raise ValueError("density_multiplier phải > 0")
        self.n_levels = int(n_levels)
        self.factor = int(factor)
        self.min_count = None if min_count is None else int(min_count)
        self.density_multiplier = (
            None if density_multiplier is None else float(density_multiplier)
        )
        self.density_level = density_level

    def fit(self, X: np.ndarray) -> QuantileSTING:
        arr = _validate_matrix(X, "X")
        n, d = arr.shape
        self.n_samples_, self.n_dims_ = n, d
        self.warper_ = QuantileWarper.fit(arr)
        warped, _ = self.warper_.transform(arr)
        self.warped_train_ = warped

        target_level = (
            self.n_levels - 1 if self.density_level is None else int(self.density_level)
        )
        if not (0 <= target_level < self.n_levels):
            raise ValueError(
                f"density_level phải thuộc [0, {self.n_levels - 1}], nhận {target_level}"
            )
        res = self.factor ** target_level
        expected = float(n) / float(res ** d)
        self.expected_count_ = expected

        if self.min_count is not None:
            effective_mc = self.min_count
        elif self.density_multiplier is not None:
            effective_mc = max(3, int(np.ceil(self.density_multiplier * expected)))
        else:
            effective_mc = max(1, int(round(0.02 * n)))
        self.effective_min_count_ = effective_mc

        varying = self.warper_.train_max > self.warper_.train_min
        self.sting_ = STING._fit_on_bounds(
            warped,
            np.where(varying, 0.0, 0.5),
            np.where(varying, 1.0, 1.5),
            n_levels=self.n_levels,
            factor=self.factor,
            min_count=effective_mc,
        )
        self.__dict__.pop("n_clusters_", None)
        self.__dict__.pop("cluster_level_", None)
        return self

    def cluster(self, level: int | None = None, connectivity: int = 1) -> np.ndarray:
        if not hasattr(self, "sting_"):
            raise RuntimeError("Hãy gọi fit(X) trước khi cluster()")
        labels = self.sting_.cluster(level=level, connectivity=connectivity)
        self.n_clusters_ = int(self.sting_.n_clusters_)
        self.cluster_level_ = int(self.sting_.cluster_level_)
        return labels

    def predict(self, X: np.ndarray) -> np.ndarray:
        if not hasattr(self, "sting_") or not hasattr(self, "n_clusters_"):
            raise RuntimeError("Hãy gọi fit(X) và cluster() trước khi predict()")
        arr = np.asarray(X, dtype=float)
        if arr.ndim == 1 and arr.size > 0:
            arr = arr.reshape(1, -1)
        arr = _validate_matrix(arr, "X")
        warped, support = self.warper_.transform(arr)
        preds = self.sting_.predict(warped)
        preds = preds.copy()
        preds[~support] = -1
        return preds


class SubspaceCLIQUE:
    """Thuật toán CLIQUE Apriori từ dưới lên phát hiện các đơn vị dày trong subspace k chiều."""

    def __init__(
        self,
        n_bins: int = 4,
        tau: float = 0.05,
        adaptive: bool = False,
        min_points: int | None = None,
        max_dim: int | None = None,
    ) -> None:
        if n_bins < 2:
            raise ValueError("n_bins phải >= 2")
        if not (0.0 < tau <= 1.0):
            raise ValueError("tau phải thuộc (0, 1]")
        if min_points is not None and min_points < 1:
            raise ValueError("min_points phải >= 1")
        if max_dim is not None and max_dim < 1:
            raise ValueError("max_dim phải >= 1")
        self.n_bins = int(n_bins)
        self.tau = float(tau)
        self.adaptive = bool(adaptive)
        self.min_points = None if min_points is None else int(min_points)
        self.max_dim = None if max_dim is None else int(max_dim)

    def _compute_edges(self, col: np.ndarray) -> tuple[float, float, np.ndarray]:
        lo, hi = float(col.min()), float(col.max())
        if hi <= lo:
            span = max(1.0, abs(lo) * 1e-6)
            edges = np.linspace(lo, lo + span, self.n_bins + 1)
            for idx in range(1, len(edges)):
                if edges[idx] <= edges[idx - 1]:
                    edges[idx] = float(np.nextafter(edges[idx - 1], np.inf))
            return lo, hi, edges
        if self.adaptive:
            edges = np.quantile(col, np.linspace(0.0, 1.0, self.n_bins + 1)).astype(float)
            edges[0] = lo
            edges[-1] = hi
            edges = self._break_edge_ties(edges, lo, hi)
        else:
            edges = np.linspace(lo, hi, self.n_bins + 1)
        return lo, hi, edges

    @staticmethod
    def _break_edge_ties(edges: np.ndarray, lo: float, hi: float) -> np.ndarray:
        """Tách các biên quantile trùng nhau trong phạm vi ``[lo, hi]`` mà không làm trôi đỉnh ``hi``."""
        n_edges = len(edges)
        span = hi - lo
        out = edges.copy()
        # 1) Nếu phần đuôi chạm đỉnh hi (out[hi_start..] == hi), dời các biên nội bộ xuống sát dưới hi
        hi_start = n_edges - 1
        while hi_start > 1 and out[hi_start - 1] >= hi:
            hi_start -= 1
        if hi_start < n_edges - 1:
            left_anchor = float(out[hi_start - 1])
            m_tail = (n_edges - 1) - hi_start
            avail = hi - left_anchor
            step = min(max(span * 1e-9, abs(hi) * 1e-12), avail / (m_tail + 2))
            for k in range(hi_start, n_edges - 1):
                cand = hi - ((n_edges - 1) - k) * step
                if left_anchor < cand < out[k + 1]:
                    out[k] = cand
        # 2) Các đoạn trùng còn lại nằm hoàn toàn dưới một neo phải lớn hơn chặt -> tách tăng dần trong (left, right)
        idx = 1
        while idx < n_edges - 1:
            if out[idx] > out[idx - 1]:
                idx += 1
                continue
            left_anchor = float(out[idx - 1])
            next_anchor_pos = idx + 1
            while next_anchor_pos < n_edges and out[next_anchor_pos] <= left_anchor:
                next_anchor_pos += 1
            if next_anchor_pos < n_edges:
                right_anchor = float(out[next_anchor_pos])
                m_ties = next_anchor_pos - idx
                avail = right_anchor - left_anchor
                base_step = max(span * 1e-9, abs(left_anchor) * 1e-12)
                step = min(base_step, avail / (m_ties + 2))
                for k in range(idx, next_anchor_pos):
                    cand = left_anchor + (k - idx + 1) * step
                    if cand <= out[k - 1]:
                        cand = float(np.nextafter(out[k - 1], right_anchor))
                    if cand < right_anchor:
                        out[k] = cand
            idx = max(idx + 1, next_anchor_pos)
        # 3) Dự phòng duy nhất nếu [lo, hi] chứa ít hơn n_edges giá trị float64 phân biệt
        for idx in range(1, n_edges):
            if out[idx] <= out[idx - 1]:
                if idx < n_edges - 1 and out[idx + 1] > out[idx - 1]:
                    mid = out[idx - 1] + 0.5 * (out[idx + 1] - out[idx - 1])
                    out[idx] = mid if out[idx - 1] < mid < out[idx + 1] else float(np.nextafter(out[idx - 1], np.inf))
                else:
                    cand = out[idx - 1] + max(span * 1e-9, abs(out[idx - 1]) * 1e-12)
                    out[idx] = cand if cand > out[idx - 1] else float(np.nextafter(out[idx - 1], np.inf))
        return out

    def _digitize(self, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        n, d = X.shape
        bins = np.empty((n, d), dtype=int)
        support = np.ones((n, d), dtype=bool)
        for j in range(d):
            lo, hi, edges = self.edges_[j]
            col = X[:, j]
            support[:, j] = (col >= lo) & (col <= hi)
            bins[:, j] = np.clip(np.digitize(col, edges[1:-1], right=False), 0, self.n_bins - 1)
        return bins, support

    def fit(self, X: np.ndarray) -> SubspaceCLIQUE:
        arr = _validate_matrix(X, "X")
        n, d = arr.shape
        self.n_samples_, self.n_dims_ = n, d
        self.train_X_ = arr.copy()
        self.min_points_ = (
            self.min_points if self.min_points is not None else max(2, int(np.ceil(self.tau * n)))
        )
        self.edges_ = tuple(self._compute_edges(arr[:, j]) for j in range(d))
        bins, _ = self._digitize(arr)
        self.train_bins_ = bins

        level1: dict[tuple[tuple[int, ...], tuple[int, ...]], frozenset[int]] = {}
        for j in range(d):
            for b in range(self.n_bins):
                pts = np.flatnonzero(bins[:, j] == b)
                if len(pts) >= self.min_points_:
                    level1[((j,), (b,))] = frozenset(pts.tolist())

        levels: dict[int, dict[tuple[tuple[int, ...], tuple[int, ...]], frozenset[int]]] = {
            1: level1
        }
        dim_cap = d if self.max_dim is None else min(d, self.max_dim)
        k = 1
        while k < dim_cap and levels[k]:
            by_dims: dict[tuple[int, ...], dict[tuple[int, ...], frozenset[int]]] = {}
            for (dims, coords), pts in levels[k].items():
                by_dims.setdefault(dims, {})[coords] = pts
            dims_list = sorted(by_dims.keys())
            next_level: dict[tuple[tuple[int, ...], tuple[int, ...]], frozenset[int]] = {}
            seen_dims: set[tuple[int, ...]] = set()
            for idx_a in range(len(dims_list)):
                d1 = dims_list[idx_a]
                for idx_b in range(idx_a + 1, len(dims_list)):
                    d2 = dims_list[idx_b]
                    if d1[:-1] != d2[:-1]:
                        continue
                    new_dims = d1 + (d2[-1],)
                    if new_dims in seen_dims:
                        continue
                    seen_dims.add(new_dims)
                    sub_dims = tuple(new_dims[:m] + new_dims[m + 1 :] for m in range(k + 1))
                    if any(sd not in by_dims for sd in sub_dims):
                        continue
                    for c1, pts1 in by_dims[d1].items():
                        for c2, pts2 in by_dims[d2].items():
                            if c1[:-1] != c2[:-1]:
                                continue
                            new_coords = c1 + (c2[-1],)
                            if not all(
                                (new_coords[:m] + new_coords[m + 1 :]) in by_dims[sub_dims[m]]
                                for m in range(k + 1)
                            ):
                                continue
                            inter = pts1 & pts2
                            if len(inter) >= self.min_points_:
                                next_level[(new_dims, new_coords)] = inter
            if not next_level:
                break
            k += 1
            levels[k] = next_level

        self.levels_ = levels
        self.dense_by_dims_: dict[tuple[int, ...], dict[tuple[int, ...], frozenset[int]]] = {}
        for units in levels.values():
            for (dims, coords), pts in units.items():
                self.dense_by_dims_.setdefault(dims, {})[coords] = pts
        self._subspace_cache_: dict[tuple[int, ...], dict] = {}
        return self

    def discovered_subspaces(self, min_dim: int = 2) -> list[tuple[int, ...]]:
        if not hasattr(self, "dense_by_dims_"):
            raise RuntimeError("Hãy gọi fit(X) trước khi đọc subspaces")
        return sorted(
            [dims for dims in self.dense_by_dims_ if len(dims) >= min_dim],
            key=lambda item: (len(item), item),
        )

    def _normalize_dims(self, dims: Iterable[int]) -> tuple[int, ...]:
        if isinstance(dims, (str, bytes)) or not isinstance(dims, Iterable):
            raise ValueError(
                f"dims phải là iterable các chỉ số chiều, ví dụ (0, 1); nhận {dims!r}"
            )
        dims_list = [int(v) for v in dims]
        if not dims_list:
            raise ValueError("dims không được rỗng")
        if len(set(dims_list)) != len(dims_list):
            raise ValueError(f"dims chứa chiều trùng lặp: {dims_list}")
        if any(v < 0 or v >= self.n_dims_ for v in dims_list):
            raise ValueError(f"dims phải thuộc [0, {self.n_dims_ - 1}], nhận {dims_list}")
        return tuple(sorted(dims_list))

    def _components(
        self, dims_t: tuple[int, ...]
    ) -> list[tuple[int, list[tuple[int, ...]]]]:
        """BFS các đơn vị dày kề mặt trong ``dims_t``, trả về (số điểm, thành phần) đã xếp hạng."""
        cmap = self.dense_by_dims_.get(dims_t, {})
        dim_k = len(dims_t)
        unvisited = set(cmap.keys())
        components: list[list[tuple[int, ...]]] = []
        while unvisited:
            start = min(unvisited)
            unvisited.remove(start)
            queue = deque([start])
            comp = [start]
            while queue:
                cur = queue.popleft()
                for ax in range(dim_k):
                    for step in (-1, 1):
                        nb = list(cur)
                        nb[ax] += step
                        nb_t = tuple(nb)
                        if nb_t in unvisited:
                            unvisited.remove(nb_t)
                            queue.append(nb_t)
                            comp.append(nb_t)
            components.append(comp)
        return sorted(
            [(sum(len(cmap[c]) for c in comp), comp) for comp in components],
            key=lambda item: (-item[0], min(item[1])),
        )

    def extract_subspace(
        self,
        dims: tuple[int, ...] | Iterable[int],
        X_raw: np.ndarray | None = None,
        compute_silhouette: bool = True,
    ) -> dict:
        """Gom cụm các đơn vị dày kề mặt trong không gian con ``dims``.

        ``compute_silhouette=False`` bỏ qua ``silhouette_score`` (O(n²) trên tập điểm
        được gán cụm) và trả ``silhouette`` bằng ``nan``; dùng cho các đường chỉ cần
        phân hoạch ``coord_to_cluster``.
        """
        if not hasattr(self, "dense_by_dims_"):
            raise RuntimeError("Hãy gọi fit(X) trước khi extract_subspace()")
        dims_t = self._normalize_dims(dims)
        if X_raw is not None:
            X_eval = _validate_matrix(X_raw, "X_raw")
            if X_eval.shape != (self.n_samples_, self.n_dims_):
                raise ValueError(
                    f"X_raw cần shape ({self.n_samples_}, {self.n_dims_}), nhận {X_eval.shape}"
                )
        else:
            X_eval = self.train_X_
        cmap = self.dense_by_dims_.get(dims_t, {})
        n = self.n_samples_
        labels = np.full(n, -1, dtype=int)
        if not cmap:
            return {
                "dims": dims_t,
                "k_dim": len(dims_t),
                "n_dense_units": 0,
                "n_clusters": 0,
                "labels": labels,
                "coverage": 0.0,
                "noise_ratio": 1.0,
                "cluster_sizes": [],
                "silhouette": float("nan"),
                "coord_to_cluster": {},
            }

        dim_k = len(dims_t)
        comp_scored = self._components(dims_t)
        coord_to_cluster: dict[tuple[int, ...], int] = {}
        for cid, (_, comp) in enumerate(comp_scored):
            for c in comp:
                coord_to_cluster[c] = cid
                for pt_idx in cmap[c]:
                    labels[pt_idx] = cid

        sizes = [int((labels == cid).sum()) for cid in range(len(comp_scored))]
        mask = labels != -1
        cov = float(mask.mean())
        ncl = len(comp_scored)
        if compute_silhouette and ncl >= 2 and int(mask.sum()) > ncl:
            sil = float(silhouette_score(X_eval[mask][:, list(dims_t)], labels[mask]))
        else:
            sil = float("nan")
        return {
            "dims": dims_t,
            "k_dim": dim_k,
            "n_dense_units": len(cmap),
            "n_clusters": ncl,
            "labels": labels,
            "coverage": cov,
            "noise_ratio": 1.0 - cov,
            "cluster_sizes": sizes,
            "silhouette": sil,
            "coord_to_cluster": coord_to_cluster,
        }

    def predict_subspace(
        self,
        dims: tuple[int, ...] | Iterable[int],
        X_new: np.ndarray,
    ) -> np.ndarray:
        """Gán nhãn cho điểm mới trong subspace ``dims`` theo đơn vị dày đã học từ train.

        Kết quả BFS thành phần liên thông của subspace được cache lại từ fit()
        nên gọi nhiều lần với cùng ``dims`` không tốn chi phí lặp lại.
        """
        if not hasattr(self, "dense_by_dims_"):
            raise RuntimeError("Hãy gọi fit(X) trước khi predict_subspace()")
        dims_t = self._normalize_dims(dims)
        info = self._subspace_cache_.get(dims_t)
        if info is None:
            info = self.extract_subspace(dims_t)
            self._subspace_cache_[dims_t] = info
        arr = np.asarray(X_new, dtype=float)
        if arr.ndim == 1 and arr.size > 0:
            arr = arr.reshape(1, -1)
        arr = _validate_matrix(arr, "X_new")
        if arr.shape[1] != self.n_dims_:
            raise ValueError(f"số chiều X_new={arr.shape[1]} khác lúc fit ({self.n_dims_})")
        bins, support = self._digitize(arr)
        sub_ok = np.all(support[:, list(dims_t)], axis=1)
        c2lbl = info["coord_to_cluster"]
        out = np.full(len(arr), -1, dtype=int)
        rows = np.flatnonzero(sub_ok)
        if len(rows):
            coords = bins[rows][:, list(dims_t)].tolist()
            out[rows] = [c2lbl.get(tuple(coord), -1) for coord in coords]
        return out

    def minimal_descriptions(self, dims: tuple[int, ...] | Iterable[int]) -> list[dict]:
        """Sinh phủ hình hộp chữ nhật tối đại không dư thừa cho từng cụm (Agrawal 1998 §3.3).

        Chỉ cần phân hoạch đơn vị dày theo cụm nên dùng chung ``_subspace_cache_`` với
        ``predict_subspace`` và bỏ qua ``silhouette_score`` (O(n²) vô ích ở đây).
        """
        if not hasattr(self, "dense_by_dims_"):
            raise RuntimeError("Hãy gọi fit(X) trước khi minimal_descriptions()")
        dims_t = self._normalize_dims(dims)
        info = self._subspace_cache_.get(dims_t)
        if info is None:
            info = self.extract_subspace(dims_t, compute_silhouette=False)
            self._subspace_cache_[dims_t] = info
        cmap = self.dense_by_dims_.get(dims_t, {})
        if not cmap:
            return []

        clusters: dict[int, set[tuple[int, ...]]] = {}
        for coord, cid in info["coord_to_cluster"].items():
            clusters.setdefault(cid, set()).add(coord)

        dim_k = len(dims_t)
        results: list[dict] = []
        for cid in sorted(clusters):
            comp_cells = clusters[cid]
            uncovered = set(comp_cells)
            candidates: list[tuple[tuple[int, ...], tuple[int, ...], set[tuple[int, ...]]]] = []
            while uncovered:
                seed = min(uncovered)
                lo = list(seed)
                hi = list(seed)
                changed = True
                while changed:
                    changed = False
                    for ax in range(dim_k):
                        other_ranges = [range(lo[m], hi[m] + 1) for m in range(dim_k)]
                        while lo[ax] > 0:
                            other_ranges[ax] = [lo[ax] - 1]
                            if all(coord in comp_cells for coord in itertools.product(*other_ranges)):
                                lo[ax] -= 1
                                changed = True
                            else:
                                break
                        other_ranges[ax] = range(lo[ax], hi[ax] + 1)
                        while hi[ax] + 1 < self.n_bins:
                            other_ranges[ax] = [hi[ax] + 1]
                            if all(coord in comp_cells for coord in itertools.product(*other_ranges)):
                                hi[ax] += 1
                                changed = True
                            else:
                                break
                rect_cells = set(
                    itertools.product(*(range(lo[m], hi[m] + 1) for m in range(dim_k)))
                )
                uncovered -= rect_cells
                candidates.append((tuple(lo), tuple(hi), rect_cells))

            order = sorted(
                range(len(candidates)),
                key=lambda i: (len(candidates[i][2]), candidates[i][0], candidates[i][1]),
            )
            keep = [True] * len(candidates)
            for idx in order:
                other_union: set[tuple[int, ...]] = set()
                for j, (_, _, cells_j) in enumerate(candidates):
                    if j != idx and keep[j]:
                        other_union |= cells_j
                if candidates[idx][2] <= other_union:
                    keep[idx] = False

            for idx, (lo_t, hi_t, rect_cells) in enumerate(candidates):
                if not keep[idx]:
                    continue
                pts: set[int] = set()
                for cell_coord in rect_cells:
                    pts |= cmap[cell_coord]
                value_bounds = tuple(
                    (
                        float(self.edges_[ax][2][lo_t[m]]),
                        float(self.edges_[ax][2][hi_t[m] + 1]),
                    )
                    for m, ax in enumerate(dims_t)
                )
                results.append(
                    {
                        "cluster_id": cid,
                        "dims": dims_t,
                        "cell_bounds": tuple(
                            (int(lo_t[m]), int(hi_t[m])) for m in range(dim_k)
                        ),
                        "value_bounds": value_bounds,
                        "n_cells": len(rect_cells),
                        "n_points": len(pts),
                    }
                )

        results.sort(key=lambda item: (item["cluster_id"], -item["n_points"], item["cell_bounds"]))
        return results

    def prune_subspaces_mdl(self, min_dim: int = 2) -> dict:
        """Heuristic tỉa subspace cảm hứng từ MDL (xem Agrawal et al. 1998, Section 4).

        Đây KHÔNG phải nguyên lý MDL của Agrawal et al. (1998), Section 4. Bài báo chọn
        tập subspace bằng độ dài mô tả trên toàn search space, cân cả độ phủ điểm
        (``cover``) lẫn entropy của các cụm bên trong từng subspace. Ở đây:

        - ``cov_count`` là tổng số điểm trong các đơn vị dày của subspace, đúng bằng
          ``cover`` của bài báo vì các đơn vị dày trong một subspace rời nhau nên mỗi
          điểm chỉ được đếm một lần.
        - Việc so sánh chỉ diễn ra giữa các subspace cùng bậc ``k`` chiều: mỗi nhóm được
          xếp hạng giảm dần theo ``cov_count`` rồi cắt thành đúng hai đoạn liên tiếp
          (giữ đoạn phủ cao) tại điểm cực tiểu của độ dài mã hoá
          ``log2(mean) + Σ log2|v - mean|`` tính trên độ phủ đã sắp xếp. Không có bước
          so với subspace chiều thấp hơn và không có entropy cụm.
        - ``max(1, ...)`` và ``round()`` để tránh ``log2(0)`` khiến chênh lệch độ phủ
          dưới 1 điểm đóng góp 0 bit, nên tiêu chí chỉ là xấp xỉ.

        Tham số ``min_dim`` là số chiều tối thiểu (``int >= 1``) của subspace được xét.
        """
        if not hasattr(self, "dense_by_dims_"):
            raise RuntimeError("Hãy gọi fit(X) trước khi prune_subspaces_mdl()")
        if isinstance(min_dim, bool) or not isinstance(min_dim, (int, np.integer)):
            raise ValueError(f"min_dim phải là số nguyên int >= 1, nhận {min_dim!r}")
        min_dim = int(min_dim)
        if min_dim < 1:
            raise ValueError(f"min_dim phải >= 1, nhận {min_dim}")
        grouped: dict[int, list[tuple[tuple[int, ...], int]]] = {}
        for dims_t, cmap in self.dense_by_dims_.items():
            if len(dims_t) < min_dim:
                continue
            cov_count = sum(len(pts) for pts in cmap.values())
            grouped.setdefault(len(dims_t), []).append((dims_t, cov_count))

        selected: list[tuple[int, ...]] = []
        pruned: list[tuple[int, ...]] = []
        by_dim: dict[int, dict] = {}
        for k_dim in sorted(grouped):
            ranked = sorted(grouped[k_dim], key=lambda item: (-item[1], item[0]))
            coverages = [cov for _, cov in ranked]
            m = len(coverages)
            if m <= 1:
                best_cut = m
                best_cl = math.log2(max(1, coverages[0])) if coverages else 0.0
            else:
                # Heuristic: chọn điểm cắt chia dãy độ phủ đã xếp hạng thành hai đoạn sao cho
                # log2(mean) + Σ log2|v - mean| (độ dài mã hoá) của cả hai đoạn là nhỏ nhất.
                best_cut = m
                best_cl = float("inf")
                for cut in range(1, m + 1):
                    # max(1, ...) + round() chỉ để tránh log2(0): chênh lệch < 1 điểm thành 0 bit.
                    mu_i = max(1, round(sum(coverages[:cut]) / cut))
                    cl = math.log2(mu_i) + sum(
                        math.log2(max(1, abs(v - mu_i))) for v in coverages[:cut]
                    )
                    if cut < m:
                        mu_d = max(1, round(sum(coverages[cut:]) / (m - cut)))
                        cl += math.log2(mu_d) + sum(
                            math.log2(max(1, abs(v - mu_d))) for v in coverages[cut:]
                        )
                    if cl < best_cl:
                        best_cl = cl
                        best_cut = cut
            sel_k = [dims for dims, _ in ranked[:best_cut]]
            prn_k = [dims for dims, _ in ranked[best_cut:]]
            selected.extend(sel_k)
            pruned.extend(prn_k)
            by_dim[k_dim] = {
                "ranked": ranked,
                "cut_index": best_cut,
                "mdl_bits": float(best_cl),
                "selected": sel_k,
                "pruned": prn_k,
            }
        return {"selected": selected, "pruned": pruned, "by_dim": by_dim}


def high_dim_sparsity_grid(
    X: np.ndarray,
    dims_list: Iterable[int],
    n_levels: int,
    factor: int,
    min_count: int,
    level: int,
    max_leaf_cells: int = 10_000_000,
) -> list[dict]:
    """Đo độ thưa lưới STING khi tăng dần số chiều d với cấu hình (n_levels, factor, min_count, level)."""
    arr = _validate_matrix(X, "X")
    if n_levels < 1 or factor < 2 or min_count < 0:
        raise ValueError("n_levels >= 1, factor >= 2 và min_count >= 0")
    if not (0 <= level < n_levels):
        raise ValueError(f"level phải thuộc [0, {n_levels - 1}], nhận {level}")
    max_d = arr.shape[1]
    res = int(factor ** level)
    max_res = int(factor ** (n_levels - 1))
    rows: list[dict] = []
    for d in dims_list:
        d_int = int(d)
        if not (1 <= d_int <= max_d):
            raise ValueError(f"d={d_int} vượt ngoài phạm vi [1, {max_d}]")
        leaf_cells = max_res ** d_int
        level_cells = res ** d_int
        if leaf_cells > min(max_leaf_cells, _MAX_GRID_CELLS):
            rows.append(
                {
                    "d": d_int,
                    "res_per_axis": res,
                    "grid_cells_at_level": int(level_cells),
                    "leaf_cells": int(leaf_cells),
                    "skipped": True,
                    "active_cells": np.nan,
                    "dense_cells": np.nan,
                    "active_cell_ratio": np.nan,
                    "k": np.nan,
                    "noise_ratio": np.nan,
                    "silhouette": np.nan,
                }
            )
            continue
        sub = arr[:, :d_int]
        model = STING(n_levels=n_levels, factor=factor, min_count=min_count).fit(sub)
        labels = model.cluster(level=level, connectivity=1)
        cells = model.cells_[level]
        active = int(sum(1 for cell in cells.values() if cell.count > 0))
        dense = int(len(model.label_of_))
        mask = labels != -1
        if model.n_clusters_ >= 2 and int(mask.sum()) > model.n_clusters_:
            sil = float(silhouette_score(sub[mask], labels[mask]))
        else:
            sil = float("nan")
        rows.append(
            {
                "d": d_int,
                "res_per_axis": res,
                "grid_cells_at_level": int(level_cells),
                "leaf_cells": int(leaf_cells),
                "skipped": False,
                "active_cells": active,
                "dense_cells": dense,
                "active_cell_ratio": active / float(level_cells),
                "k": int(model.n_clusters_),
                "noise_ratio": float((labels == -1).mean()),
                "silhouette": sil,
            }
        )
    return rows


__all__ = [
    "QuantileSTING",
    "QuantileWarper",
    "SubspaceCLIQUE",
    "high_dim_sparsity_grid",
]
