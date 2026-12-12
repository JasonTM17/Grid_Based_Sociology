"""Minh họa DFS, kề chéo và sai số truy vấn trên lưới STING."""
from __future__ import annotations

from collections import Counter, defaultdict
from copy import copy
from io import BytesIO
from itertools import combinations

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from scripts.analysis.sting_grid_anatomy import cell_aligned_box, frozen_model
from scripts.common.papi_pred_common import load_config

NAVY, TEAL, RUST, BLUE = "#16334A", "#096D72", "#B24821", "#315B9E"


def png(fig):
    stream = BytesIO()
    fig.savefig(stream, format="png", dpi=180, bbox_inches="tight", facecolor="white")
    return stream.getvalue()


def dfs_figure(counts, trace):
    """Tô các ô đã lấy ra khỏi ngăn xếp và viền ô đang xét."""
    fig = Figure(figsize=(11.6, 3.35), layout="constrained")
    for i, (ax, (cell, label, stack)) in enumerate(zip(fig.subplots(1, 4), trace, strict=True)):
        visited = {pos: cid for pos, cid, _ in trace[:i+1]}
        ax.set(xlim=(-.5, 2.5), ylim=(-.5, 2.5), aspect="equal", xticks=range(3), yticks=range(3))
        ax.tick_params(length=0, labelsize=9, colors=NAVY)
        ax.spines[:].set_visible(False)
        for (r, x), count in np.ndenumerate(counts):
            y = 2 - r
            pos = x, y
            color = (TEAL, BLUE)[visited[pos]] if pos in visited else ("#CBE3EB" if count >= 3 else "#F1F4F7")
            ax.add_patch(Rectangle((x-.48, y-.48), .96, .96, fc=color, ec="none"))
            ax.text(x, y, str(count), ha="center", va="center", size=15, weight="bold",
                    color="white" if pos in visited else NAVY)
        x, y = cell
        ax.add_patch(Rectangle((x-.43, y-.43), .86, .86, fill=False, ec="#F39B38", lw=3))
        ax.set_title(f"Bước {i+1}   ·   Ô {cell}", color=NAVY, weight="bold", size=12)
        state = f"Chờ duyệt {stack[-1]}" if stack else f"Hết ô chờ · xong cụm {label}"
        ax.set_xlabel(state, size=10, color=NAVY)
    return png(fig)


def connectivity(model):
    """Giữ nguyên lưới, so hai cách nối và liệt kê mọi tiếp xúc chéo khác cụm."""
    # cluster() thay thế trạng thái nhãn. Chỉ dùng chung các thống kê ô đọc thuần.
    model = copy(model)
    labels4 = model.cluster(level=2, connectivity=1)
    ids = model.label_of_.copy()
    links = [(a, b) for a, b in combinations(sorted(ids), 2)
             if ids[a] != ids[b] and abs(a[0]-b[0]) == abs(a[1]-b[1]) == 1]
    labels8 = model.cluster(level=2, connectivity=2)
    np.testing.assert_array_equal(labels4 >= 0, labels8 >= 0)
    return ids, links, len(set(model.label_of_.values()))


def bridge_figure(model, ids, links):
    fig = Figure(figsize=(10.7, 4.35), layout="constrained")
    left, right = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1, 1.25]})
    for ax, lim, title in [(left, (-.5, 15.5), "Toàn lưới 16 × 16"),
                           (right, (3.5, 9.5), "Hai cặp ô chỉ chạm góc")]:
        ax.set(xlim=lim, ylim=lim, aspect="equal", xlabel="Chỉ số ô theo 4.2", ylabel="Chỉ số ô theo 6.1")
        ax.set_title(title, color=NAVY, size=12, weight="bold")
        ticks = range(16) if ax is left else range(4, 10)
        ax.set_xticks(list(ticks))
        ax.set_yticks(list(ticks))
        ax.tick_params(labelsize=8, length=0)
        ax.spines[:].set_visible(False)
        for x in ticks:
            for y in ticks:
                cid = ids.get((x, y))
                color = (RUST, BLUE, TEAL)[cid] if cid is not None else "#EDF1F4"
                ax.add_patch(Rectangle((x-.48, y-.48), .96, .96, fc=color, ec="none"))
                if cid is not None and ax is right:
                    ax.text(x, y, str(model.cells_[2][x, y].count), color="white",
                            size=11, weight="bold", ha="center", va="center")
        for a, b in links:
            x, y = (np.array(a)+b)/2
            ax.scatter(x, y, s=62 if ax is right else 22, c="#FFBF38", edgecolors=NAVY, zorder=3)
    left.add_patch(Rectangle((3.5, 3.5), 6, 6, fill=False, ec=NAVY, lw=1.5, ls="--"))
    fig.legend([Rectangle((0, 0), 1, 1, color=c) for c in (RUST, BLUE, TEAL)],
               [f"Cụm {k} ({n} ô)" for k, n in sorted(Counter(ids.values()).items())],
               loc="outside lower center", ncol=3, frameon=False)
    return png(fig)


def compare_box(model, points, rect):
    lo, hi = np.asarray(rect).T
    exact = int(((points >= lo) & (points <= hi)).all(axis=1).sum())
    whole = model.query_top_down(rect, confidence=1., level=2)["count"]
    estimate = model.query_top_down(rect, confidence=1., level=2, include_partial=True)["estimated_count"]
    return exact, whole, estimate


class BoundaryCounter:
    """Đếm trong hộp đóng bằng cực trị từng ô và điểm gốc của các ô chưa phân định."""

    def __init__(self, model, points, level=2):
        points = np.asarray(points, dtype=float)
        if points.shape != (model.n_samples_, model.n_dims_) or not np.isfinite(points).all():
            raise ValueError("Cần ma trận điểm hữu hạn đã dùng để dựng lưới.")
        buckets = defaultdict(list)
        for key, point in zip(model.point_cell_index(level), points, strict=True):
            buckets[tuple(key)].append(point)
        cells = model.cell_stats(level)
        self.groups = [np.asarray(buckets[c.index]) for c in cells]
        self.low = np.stack([c.min_ for c in cells])
        self.high = np.stack([c.max_ for c in cells])
        self.counts = np.array([c.count for c in cells])
        for group, cell in zip(self.groups, cells, strict=True):
            if (len(group) != cell.count or not np.array_equal(group.min(axis=0), cell.min_)
                    or not np.array_equal(group.max(axis=0), cell.max_)):
                raise ValueError("Các điểm phải khớp thứ tự và thang đo khi dựng lưới.")

    def count(self, rect):
        """Trả số điểm trong hộp và số điểm cần kiểm tra trực tiếp sau khi lập chỉ mục."""
        bounds = np.asarray(rect, dtype=float)
        if bounds.shape != (self.low.shape[1], 2) or not np.isfinite(bounds).all():
            raise ValueError("Mỗi trục cần một cặp cận hữu hạn.")
        lo, hi = bounds.T
        if np.any(lo > hi):
            raise ValueError("Cận dưới không được lớn hơn cận trên.")
        inside = ((self.low >= lo) & (self.high <= hi)).all(axis=1)
        outside = ((self.high < lo) | (self.low > hi)).any(axis=1)
        partial = ~(inside | outside)
        total = int(self.counts[inside].sum())
        for i in np.flatnonzero(partial):
            group = self.groups[i]
            total += int(((group >= lo) & (group <= hi)).all(axis=1).sum())
        return total, int(self.counts[partial].sum())


def edge_experiment(model, points, n=200, seed=42):
    """Cùng thứ tự sinh hộp với pruning_recall. Mỗi hộp có ít nhất một điểm."""
    rng = np.random.default_rng(seed)
    index = BoundaryCounter(model, points)
    rows = []
    while len(rows) < n:
        a, b = rng.uniform(model.bounds_min_, model.bounds_max_, (2, 2))
        rect = list(zip(np.minimum(a, b), np.maximum(a, b), strict=True))
        if not ((points >= np.minimum(a, b)) & (points <= np.maximum(a, b))).all(axis=1).any():
            continue
        rows.append((*compare_box(model, points, rect), *index.count(rect)))
    return pd.DataFrame(rows, columns=["exact", "whole", "estimate", "refined", "checked"])


def summarize(boxes):
    errors = boxes[["whole", "estimate"]].sub(boxes.exact, axis=0)
    return {
        "n": len(boxes), "mae_whole": float(errors.whole.abs().mean()),
        "mae_est": float(errors.estimate.abs().mean()),
        "over": int(errors.estimate.gt(1e-8).sum()),
        "worse": int(errors.estimate.abs().gt(errors.whole.abs() + 1e-8).sum()),
    }


def edge_figure(boxes):
    fig = Figure(figsize=(10.4, 3.7), layout="constrained")
    axes = fig.subplots(1, 2, sharey=True)
    for ax, col, name, color in zip(axes, ["whole", "estimate"],
                                    ["Chỉ đếm ô nằm trọn", "Ước lượng thêm phần cắt biên"], [RUST, TEAL], strict=True):
        err = boxes[col] - boxes.exact
        ax.axhline(0, color=NAVY, lw=1)
        ax.scatter(boxes.exact, err, color=color, alpha=.65, s=15, edgecolor="none")
        ax.set_title(name, weight="bold", color=NAVY, size=12)
        ax.set_xlabel("Số điểm thực tế trong hộp")
        ax.spines[["top", "right"]].set_visible(False)
        ax.text(.96, .08, f"MAE = {err.abs().mean():.3f}".replace(".", ","), transform=ax.transAxes,
                ha="right", color=color, weight="bold")
    axes[0].set_ylabel("Số điểm trả về trừ số thực tế")
    return png(fig)


def walkthrough_evidence():
    model, points = frozen_model(load_config())
    ids, links, n8 = connectivity(model)
    example = compare_box(model, points, cell_aligned_box(model, 2, 6.5, 10.5))
    boxes = edge_experiment(model, points)
    stats = summarize(boxes)
    if not boxes.refined.eq(boxes.exact).all():
        raise ValueError("Phép kiểm tra điểm ở biên chưa khớp quét toàn bộ.")
    stats.update(refined_matches=int(boxes.refined.eq(boxes.exact).sum()),
                 mean_checked=float(boxes.checked.mean()))
    if (len(points), len(ids), len(set(ids.values())), n8, links) != (
        808, 56, 3, 1, [((5, 6), (6, 7)), ((6, 4), (7, 5))]
    ):
        raise ValueError("Cần kiểm tra lại các cặp ô chéo trước khi dựng báo cáo.")
    detail = [[str(model.cells_[2][x, y].count) if (x, y) in ids else "–" for x in range(5, 8)]
              for y in range(7, 3, -1)]
    return {**stats, "detail": detail, "exact": example[0], "whole": example[1], "estimate": float(example[2]),
            "links": [f"{a} ↔ {b}" for a, b in links]}
