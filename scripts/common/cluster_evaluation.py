"""Chỉ số đánh giá phân cụm dùng chung cho script phân tích, notebook và test.

Ba nhóm hàm, chỉ tính toán và không đọc ghi file:

- Silhouette từng điểm, từng cụm (chỉ số trong) kèm hình vẽ theo cụm;
- Rand index đếm theo cặp, RI kỳ vọng và ARI = (RI − E) / (Max − E);
- Đồng hồ đo thời gian chạy lấy trung vị cho phần hiệu năng tính toán.

Điểm mang nhãn âm (ngoài vùng dày) được loại khỏi Silhouette vì chỉ số này
đòi mỗi điểm thuộc một cụm và cần ít nhất hai cụm.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import silhouette_samples

MAX_PAIR_TABLE_POINTS = 400


def _contingency(labels_true, labels_pred) -> np.ndarray:
    """Bảng liên hợp (lớp × cụm) đếm số điểm; nhãn giữ nguyên, kể cả nhãn âm."""
    true = np.asarray(labels_true)
    pred = np.asarray(labels_pred)
    if true.ndim != 1 or true.shape != pred.shape or len(true) < 2:
        raise ValueError(
            f"hai dãy nhãn cần cùng độ dài với ít nhất 2 điểm, nhận shape {true.shape} và {pred.shape}"
        )
    _, true_index = np.unique(true, return_inverse=True)
    _, pred_index = np.unique(pred, return_inverse=True)
    table = np.zeros((true_index.max() + 1, pred_index.max() + 1), dtype=np.int64)
    np.add.at(table, (true_index, pred_index), 1)
    return table


def _choose2(counts: np.ndarray) -> np.ndarray:
    """Số cặp không có thứ tự lấy từ mỗi nhóm có kích thước cho trước."""
    counts = np.asarray(counts, dtype=np.int64)
    return counts * (counts - 1) // 2


def pair_agreement(labels_true, labels_pred) -> dict[str, int]:
    """Đếm các cặp điểm theo ba trường hợp: cùng lớp và cùng cụm, khác lớp và
    khác cụm, và hai bên không đồng ý."""
    table = _contingency(labels_true, labels_pred)
    n = int(table.sum())
    total = n * (n - 1) // 2
    together = int(_choose2(table).sum())
    apart = int(
        (n**2 - (table.sum(axis=1) ** 2).sum() - (table.sum(axis=0) ** 2).sum() + (table**2).sum()) // 2
    )
    return {"pairs": total, "together": together, "apart": apart, "disagree": total - together - apart}


def pair_table(labels_true, labels_pred) -> pd.DataFrame:
    """Liệt kê từng cặp điểm như bảng Same class? / Same cluster? / Agree?.

    Chỉ dùng cho ví dụ nhỏ: tối đa ``MAX_PAIR_TABLE_POINTS`` điểm.
    """
    true = np.asarray(labels_true)
    pred = np.asarray(labels_pred)
    _contingency(true, pred)
    if len(true) > MAX_PAIR_TABLE_POINTS:
        raise ValueError(f"bảng cặp chỉ dành cho tối đa {MAX_PAIR_TABLE_POINTS} điểm, nhận {len(true)}")
    left, right = np.triu_indices(len(true), 1)
    same_class = true[left] == true[right]
    same_cluster = pred[left] == pred[right]
    return pd.DataFrame({
        "first": left,
        "second": right,
        "same_class": same_class,
        "same_cluster": same_cluster,
        "agree": same_class == same_cluster,
    })


def expected_rand_index(labels_true, labels_pred) -> float:
    """RI kỳ vọng: xác suất hai bên đồng ý về một cặp khi các nhãn cụm được xếp
    ngẫu nhiên nhưng vẫn giữ kích thước của các lớp và các cụm.

    Một cặp đồng ý nếu hai điểm cùng lớp và cùng cụm, hoặc khác lớp và khác cụm.
    """
    table = _contingency(labels_true, labels_pred)
    n = int(table.sum())
    total = n * (n - 1) / 2
    class_pairs = float(_choose2(table.sum(axis=1)).sum())
    cluster_pairs = float(_choose2(table.sum(axis=0)).sum())
    return (class_pairs * cluster_pairs + (total - class_pairs) * (total - cluster_pairs)) / total**2


def rand_index(labels_true, labels_pred) -> float:
    """Tỷ lệ cặp điểm được hai phân hoạch xếp cùng loại (đồng ý)."""
    counts = pair_agreement(labels_true, labels_pred)
    return (counts["together"] + counts["apart"]) / counts["pairs"]


def adjusted_rand_index(labels_true, labels_pred) -> float:
    """ARI = (RI − RI kỳ vọng) / (RI tối đa − RI kỳ vọng), với RI tối đa bằng 1.

    Mẫu số bằng 0 khi cả hai phân hoạch đều chỉ có một nhóm hoặc mỗi điểm là
    một nhóm riêng; hàm trả 1,0 theo quy ước của scikit-learn.
    """
    expected = expected_rand_index(labels_true, labels_pred)
    denominator = 1.0 - expected
    if denominator <= 0.0:
        return 1.0
    return (rand_index(labels_true, labels_pred) - expected) / denominator


def clustered_silhouette_samples(points, labels) -> tuple[np.ndarray, np.ndarray]:
    """s(i) và nhãn cụm của các điểm đã vào cụm; điểm nhãn âm bị loại."""
    points = np.asarray(points, dtype=float)
    labels = np.asarray(labels)
    keep = labels >= 0
    if int(keep.sum()) < 3 or len(np.unique(labels[keep])) < 2:
        raise ValueError("Silhouette cần ít nhất 3 điểm đã vào cụm và từ 2 cụm")
    return silhouette_samples(points[keep], labels[keep]), labels[keep]


def silhouette_terms(points, labels, position: int) -> tuple[float, float, float]:
    """a(i), b(i) và s(i) của điểm thứ ``position`` tính theo định nghĩa gốc.

    ``points`` và ``labels`` chỉ chứa các điểm đã vào cụm (nhãn không âm).
    """
    points = np.asarray(points, dtype=float)
    labels = np.asarray(labels)
    if (labels < 0).any():
        raise ValueError("silhouette_terms chỉ nhận điểm đã vào cụm")
    own = labels[position]
    others = np.arange(len(labels)) != position
    same = others & (labels == own)
    if not same.any():
        return 0.0, 0.0, 0.0
    a_i = float(np.linalg.norm(points[same] - points[position], axis=1).mean())
    b_i = min(
        float(np.linalg.norm(points[others & (labels == cluster)] - points[position], axis=1).mean())
        for cluster in np.unique(labels)
        if cluster != own
    )
    widest = max(a_i, b_i)
    return a_i, b_i, (b_i - a_i) / widest if widest > 0.0 else 0.0


def silhouette_by_cluster(points, labels) -> pd.DataFrame:
    """Số điểm, s(i) trung bình, nhỏ nhất, lớn nhất và số điểm s(i) < 0 theo cụm."""
    values, cluster_ids = clustered_silhouette_samples(points, labels)
    frame = pd.DataFrame({"cluster": cluster_ids, "silhouette": values, "negative": values < 0.0})
    grouped = frame.groupby("cluster")["silhouette"]
    table = pd.DataFrame({
        "n": grouped.size(),
        "mean": grouped.mean(),
        "min": grouped.min(),
        "max": grouped.max(),
        "n_negative": frame.groupby("cluster")["negative"].sum().astype(int),
    })
    return table.reset_index()


def overall_silhouette(points, labels) -> float:
    """Trung bình s(i) trên toàn bộ điểm đã vào cụm."""
    return float(clustered_silhouette_samples(points, labels)[0].mean())


def cluster_color(label: int) -> str:
    """Màu của một nhãn cụm theo quy ước palette của repo."""
    from scripts.common.fig_style import CLUSTER_COLORS, COLOR_CYCLE

    if label in CLUSTER_COLORS:
        return CLUSTER_COLORS[label]
    return COLOR_CYCLE[int(label) % len(COLOR_CYCLE)]


def silhouette_axes(ax, name: str, values: np.ndarray, cluster_ids: np.ndarray, *, xlabel: str):
    """Vẽ silhouette của một phân hoạch lên ``ax``.

    Mỗi cụm chiếm một dải thanh dày tỉ lệ với số điểm; trong cụm, thanh xếp từ
    thấp đến cao. Vạch đỏ liền là s(i) trung bình của cụm, vạch đứt là trung bình
    của toàn bộ điểm. Cụm quá mỏng để ghi nhãn bên trục được ghi ở dòng thứ hai
    của tiêu đề.
    """
    overall = float(values.mean())
    total = len(values)
    ax.set_xlim(min(float(values.min()), 0.0) - 0.05, 1.0)
    bands = []
    y = 0.5
    for cluster in sorted(set(cluster_ids.tolist())):
        cluster_values = np.sort(values[cluster_ids == cluster])
        ax.barh(
            np.arange(y, y + len(cluster_values)), cluster_values, height=1.0,
            color=cluster_color(cluster), edgecolor="none",
        )
        mean = float(cluster_values.mean())
        bands.append({
            "top": y, "bottom": y + len(cluster_values), "mean": mean,
            "text": f"Cụm {int(cluster)} · n = {len(cluster_values)} · s(i) = {mean:.2f}",
        })
        y += len(cluster_values)
    for band in bands:
        ax.plot([band["mean"], band["mean"]], [band["top"], band["bottom"]], color="#B91C1C", linewidth=1.8)
    ax.axvline(overall, color="#B91C1C", linestyle="--", linewidth=1.2)
    ax.axvline(0.0, color="#475569", linewidth=0.8)
    thin = [band for band in bands if band["bottom"] - band["top"] < 0.07 * total]
    wide = [band for band in bands if band not in thin]
    ax.set_yticks([(band["top"] + band["bottom"]) / 2 for band in wide], [band["text"] for band in wide])
    title = f"{name} · trung bình {overall:.3f}"
    if thin:
        title += "\nCụm nhỏ: " + " · ".join(band["text"] for band in thin)
    ax.set_ylim(total + 0.5, 0.5)
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.grid(axis="x", alpha=0.18)
    return ax


def silhouette_figure(parts: list[tuple[str, np.ndarray, np.ndarray]], *, xlabel: str, dpi: int = 160):
    """Hình silhouette với một khung cho mỗi phần ``(tên, s(i), nhãn cụm)``."""
    from matplotlib import pyplot as plt

    from scripts.common.fig_style import style_context

    with style_context():
        fig, axes = plt.subplots(
            1, len(parts), figsize=(5.3 * len(parts), 4.6), dpi=dpi, sharex=True, layout="constrained",
        )
        for ax, (name, values, cluster_ids) in zip(np.atleast_1d(axes), parts, strict=True):
            silhouette_axes(ax, name, values, cluster_ids, xlabel=xlabel)
    return fig


def median_time(fn: Callable[[], Any], repeats: int = 7, warmup: int = 1) -> dict[str, float]:
    """Chạy ấm rồi bấm giờ ``repeats`` lần; trả trung vị, nhỏ nhất, lớn nhất (giây)."""
    if repeats < 1 or warmup < 0:
        raise ValueError(f"repeats cần >= 1 và warmup cần >= 0, nhận {repeats} và {warmup}")
    for _ in range(warmup):
        fn()
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - start)
    return {"median": float(np.median(samples)), "min": float(min(samples)), "max": float(max(samples))}
