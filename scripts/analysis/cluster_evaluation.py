"""Đánh giá phân cụm STING: chỉ số trong, chỉ số ngoài, ablation và hiệu năng tính toán.

Bốn phần, đều dùng lại cấu hình đóng băng trong ``models/predict_config.json`` và
cùng mẫu với lưới tham chiếu của notebook chính: 808 quan sát đủ hai chỉ tiêu đến
hết 2023 để dựng lưới, 61 tỉnh đủ điểm năm 2024 để gán nhãn.

1. Chỉ số trong (WCSS, Silhouette) và chỉ số ngoài (ARI, NMI) của STING và đối chứng.
2. Silhouette từng cụm để vẽ hình theo cách trình bày từng cụm.
3. Ablation: thay từng thành phần của STING, giữ nguyên phần còn lại.
4. Hiệu năng: thời gian dựng lưới, tạo cụm, gán nhãn theo số điểm, và thời gian
   trả lời truy vấn vùng bằng thống kê ô so với quét từng điểm.

Thời gian ở phần 4 phụ thuộc máy và đổi giữa các lần chạy. Các chỉ số ở phần 1–3
là tất định.

Kết quả:
  results/cluster_evaluation_metrics.csv
  results/cluster_silhouette_by_cluster.csv
  results/cluster_label_crosstab.csv
  results/sting_ablation.csv
  results/sting_efficiency.csv
  results/sting_query_benchmark.csv
  results/cluster_evaluation.md
  results/figs/cluster_evaluation.png

Cách dùng:
    python scripts/analysis/cluster_evaluation.py
    python scripts/analysis/cluster_evaluation.py --with-excel
"""
from __future__ import annotations

import argparse
import os
import platform
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sklearn  # noqa: E402
from sklearn.cluster import DBSCAN, KMeans  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    normalized_mutual_info_score,
)
from sklearn.preprocessing import StandardScaler  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.common.cluster_evaluation import (  # noqa: E402
    adjusted_rand_index,
    clustered_silhouette_samples,
    expected_rand_index,
    median_time,
    overall_silhouette,
    pair_agreement,
    rand_index,
    silhouette_axes,
    silhouette_by_cluster,
)
from scripts.common.fig_style import save_png, style_context  # noqa: E402
from scripts.common.midterm_clustering import (  # noqa: E402
    DBSCAN_OPTIONS,
    GRID,
    K_CANDIDATES,
    KMEANS_OPTIONS,
)
from scripts.common.papi_pred_common import load_config, load_panel  # noqa: E402
from sting import STING  # noqa: E402

RESULTS = ROOT / "results"
OUT_METRICS = RESULTS / "cluster_evaluation_metrics.csv"
OUT_SILHOUETTE = RESULTS / "cluster_silhouette_by_cluster.csv"
OUT_CROSSTAB = RESULTS / "cluster_label_crosstab.csv"
OUT_ABLATION = RESULTS / "sting_ablation.csv"
OUT_EFFICIENCY = RESULTS / "sting_efficiency.csv"
OUT_QUERY = RESULTS / "sting_query_benchmark.csv"
OUT_SUMMARY = RESULTS / "cluster_evaluation.md"
OUT_FIGURE = RESULTS / "figs" / "cluster_evaluation.png"
EXCEL_PATH = RESULTS / "KetQua_STING_PAPI.xlsx"

SEED = 42
STING_NAME = "STING (đóng băng)"
DBSCAN_NAME = f"DBSCAN eps={DBSCAN_OPTIONS['eps']}"
KMEANS_TIMING_K = 3
SIZES = (808, 1_000, 10_000, 100_000, 1_000_000)
REPEATS = {808: 11, 1_000: 11, 10_000: 7, 100_000: 5, 1_000_000: 3}
QUERY_REPEATS = {808: 201, 1_000: 201, 10_000: 101, 100_000: 21, 1_000_000: 11}
# DBSCAN giữ ε cố định nên số láng giềng của mỗi điểm tăng theo n; quá 10⁵ điểm
# thời gian và bộ nhớ tăng nhanh, script không đo ở quy mô lớn hơn.
DBSCAN_MAX_N = 100_000
# Nhiễu Gauss (đơn vị z-score) để các điểm lấy lại không trùng tọa độ; nhỏ hơn
# nhiều so với bề rộng ô của lưới 16×16 (khoảng 0,4).
JITTER = 0.03
# Vùng hỏi trùng với vạch ô của lưới 16×16: (tên, ô đầu, ô cuối chưa tính) trên mỗi trục.
# Khi đó mọi điểm của các ô nằm trọn trong vùng đúng bằng các điểm trong vùng,
# nên thống kê ô và quét điểm phải trả cùng một đáp số.
QUERY_CELLS = (
    ("4 × 4 ô ở tâm", 6, 10),
    ("8 × 8 ô ở góc trên phải", 8, 16),
    ("Toàn lưới", 0, 16),
)

# (thành phần, lựa chọn, tham số khác với cấu hình đầy đủ)
ABLATION_VARIANTS = (
    ("Cấu hình đầy đủ", "Tầng 2 · ngưỡng 5 · kề 4 hướng · không lọc", {}),
    ("Ngưỡng số điểm của ô dày", "3 điểm", {"min_count": 3}),
    ("Ngưỡng số điểm của ô dày", "4 điểm", {"min_count": 4}),
    ("Ngưỡng số điểm của ô dày", "6 điểm", {"min_count": 6}),
    ("Ngưỡng số điểm của ô dày", "7 điểm", {"min_count": 7}),
    ("Ngưỡng số điểm của ô dày", "8 điểm", {"min_count": 8}),
    ("Tầng lưới dùng để gán nhãn", "Tầng 1 (lưới 4×4)", {"level": 1}),
    ("Quy tắc nối ô dày", "Kề 8 hướng (thêm ô chạm góc)", {"connectivity": 2}),
    ("Bộ lọc ô cha–con", "Bật với z = 2,0", {"significance_z": 2.0}),
)


def reference_frames(panel: pd.DataFrame, cfg: dict) -> tuple[list[str], StandardScaler, np.ndarray, np.ndarray]:
    """Hai chỉ tiêu, bộ chuẩn hóa và ma trận điểm của tập dựng lưới (808) và tập gán nhãn 2024 (61)."""
    feats = list(cfg["features"])
    train = panel.loc[panel.year <= 2023].dropna(subset=feats)
    holdout = panel.loc[panel.year == 2024].dropna(subset=feats)
    scaler = StandardScaler().fit(train[feats])
    return feats, scaler, scaler.transform(train[feats]), scaler.transform(holdout[feats])


def frozen_sting(cfg: dict, points: np.ndarray) -> tuple[STING, np.ndarray]:
    """Dựng lưới và gán nhãn đúng theo cấu hình đóng băng của đồ án."""
    params = cfg["sting"]
    model = STING(n_levels=params["n_levels"], factor=params["factor"], min_count=params["min_count"]).fit(points)
    labels = model.cluster(level=params["cluster_level"], connectivity=params["connectivity"])
    return model, labels


def within_cluster_sum_of_squares(points: np.ndarray, labels: np.ndarray) -> float:
    """Tổng bình phương khoảng cách từ mỗi điểm đến tâm cụm của điểm đó; bỏ điểm ngoài vùng dày."""
    total = 0.0
    for cluster in np.unique(labels[labels >= 0]):
        member = labels == cluster
        total += float(((points[member] - points[member].mean(axis=0)) ** 2).sum())
    return total


def evaluation_row(name: str, points: np.ndarray, labels: np.ndarray, reference: np.ndarray) -> dict[str, object]:
    """Một dòng chỉ số trong và chỉ số ngoài của một phân hoạch, đối chiếu với ``reference``."""
    clustered = labels >= 0
    sizes = sorted((int((labels == cluster).sum()) for cluster in np.unique(labels[clustered])), reverse=True)
    counts = pair_agreement(reference, labels)
    row: dict[str, object] = {
        "method": name,
        "n": int(len(labels)),
        "n_clusters": len(sizes),
        "cluster_sizes": str(sizes),
        "n_noise": int((~clustered).sum()),
        "noise_ratio": float((~clustered).mean()),
        "wcss": within_cluster_sum_of_squares(points, labels) if sizes else np.nan,
        "pairs_together": counts["together"],
        "pairs_apart": counts["apart"],
        "pairs_disagree": counts["disagree"],
        "rand_index": rand_index(reference, labels),
        "expected_rand_index": expected_rand_index(reference, labels),
        "max_rand_index": 1.0,
        "ari_vs_sting": adjusted_rand_index(reference, labels),
        "nmi_vs_sting": float(normalized_mutual_info_score(reference, labels)),
    }
    shape_metrics: dict[str, float] = {"silhouette": np.nan, "silhouette_min_cluster": np.nan, "davies_bouldin": np.nan, "calinski_harabasz": np.nan}
    if len(sizes) >= 2:
        by_cluster = silhouette_by_cluster(points, labels)
        shape_metrics = {
            "silhouette": overall_silhouette(points, labels),
            "silhouette_min_cluster": float(by_cluster["mean"].min()),
            "davies_bouldin": float(davies_bouldin_score(points[clustered], labels[clustered])),
            "calinski_harabasz": float(calinski_harabasz_score(points[clustered], labels[clustered])),
        }
    return {**row, **shape_metrics}


def method_partitions(cfg: dict, points: np.ndarray) -> dict[str, np.ndarray]:
    """Phân hoạch của STING và của các phương pháp đối chứng trên cùng một ma trận điểm."""
    partitions = {STING_NAME: frozen_sting(cfg, points)[1]}
    for k in K_CANDIDATES:
        partitions[f"K-Means k={k}"] = KMeans(n_clusters=k, **KMEANS_OPTIONS).fit(points).labels_
    partitions[DBSCAN_NAME] = DBSCAN(**DBSCAN_OPTIONS).fit(points).labels_
    return partitions


def run_metrics(cfg: dict, points: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, np.ndarray]]:
    """Chỉ số của STING và đối chứng, cộng bảng Silhouette từng cụm."""
    partitions = method_partitions(cfg, points)
    reference = partitions[STING_NAME]
    metrics = pd.DataFrame([evaluation_row(name, points, labels, reference) for name, labels in partitions.items()])

    # Công thức đếm cặp phải trùng với scikit-learn trên mọi phân hoạch.
    for name, labels in partitions.items():
        np.testing.assert_allclose(
            float(metrics.loc[metrics["method"] == name, "ari_vs_sting"].iat[0]),
            adjusted_rand_score(reference, labels), rtol=0, atol=1e-12,
        )
    # WCSS tính từ tâm cụm của phân hoạch cuối phải gần với inertia_ của K-Means.
    # inertia_ đo đến tâm cụm lúc thư viện dừng theo dung sai, nên lệch nhỏ hơn
    # 0,01% so với WCSS tính lại từ trung bình từng cụm.
    for k in K_CANDIDATES:
        np.testing.assert_allclose(
            float(metrics.loc[metrics["method"] == f"K-Means k={k}", "wcss"].iat[0]),
            float(KMeans(n_clusters=k, **KMEANS_OPTIONS).fit(points).inertia_), rtol=1e-4,
        )

    cluster_rows = []
    for name, labels in partitions.items():
        if len(np.unique(labels[labels >= 0])) >= 2:
            table = silhouette_by_cluster(points, labels)
            table.insert(0, "method", name)
            cluster_rows.append(table)
    return metrics, pd.concat(cluster_rows, ignore_index=True), partitions


def label_crosstab(partitions: dict[str, np.ndarray]) -> pd.DataFrame:
    """Số quan sát của từng cặp (nhãn STING, nhãn của phương pháp đối chứng), kể cả nhãn −1."""
    reference = partitions[STING_NAME]
    rows = []
    for name, labels in partitions.items():
        if name == STING_NAME:
            continue
        # Ghép hai nhãn thành một khóa nguyên để đếm: khóa = nhãn STING × (số nhãn đối chứng + 1) + nhãn đối chứng + 1.
        offset = int(labels.max()) + 2
        keys, counts = np.unique(reference * offset + labels + 1, return_counts=True)
        for key, count in zip(keys, counts, strict=True):
            rows.append({
                "method": name, "sting_label": int(key) // offset, "label": int(key) % offset - 1, "n": int(count),
            })
    return pd.DataFrame(rows)


def run_ablation(cfg: dict, points: np.ndarray, holdout: np.ndarray) -> pd.DataFrame:
    """Thay từng thành phần của STING một lần và ghi mức thay đổi so với cấu hình đầy đủ."""
    base_model, base_labels = frozen_sting(cfg, points)
    base_holdout = base_model.predict(holdout)
    # s(i) trong cấu hình đầy đủ, để biết các điểm bị đưa ra ngoài vùng dày vốn gọn đến đâu.
    base_values = np.full(len(points), np.nan)
    if len(np.unique(base_labels[base_labels >= 0])) >= 2:
        base_values[base_labels >= 0] = clustered_silhouette_samples(points, base_labels)[0]
    rows = []
    for component, option, override in ABLATION_VARIANTS:
        level = override.get("level", GRID["cluster_level"])
        model = STING(
            n_levels=GRID["n_levels"], factor=GRID["factor"],
            min_count=override.get("min_count", GRID["min_count"]),
            significance_z=override.get("significance_z"),
        ).fit(points)
        labels = model.cluster(level=level, connectivity=override.get("connectivity", GRID["connectivity"]))
        predicted = model.predict(holdout)
        sizes = sorted((int((labels == cluster).sum()) for cluster in np.unique(labels[labels >= 0])), reverse=True)
        moved_out = (base_labels >= 0) & (labels == -1)
        moved_in = (base_labels == -1) & (labels >= 0)
        rows.append({
            "component": component,
            "option": option,
            "is_baseline": not override,
            "grid_side": int(model.factor**level),
            "min_count": int(model.min_count_),
            "connectivity": override.get("connectivity", GRID["connectivity"]),
            "significance_z": override.get("significance_z", np.nan),
            "n_clusters": int(model.n_clusters_),
            "n_dense_cells": int(len(model.label_of_)),
            "cluster_sizes": str(sizes),
            "noise_ratio": float((labels == -1).mean()),
            "largest_cluster_share": float(sizes[0] / len(labels)) if sizes else np.nan,
            "silhouette": overall_silhouette(points, labels) if len(sizes) >= 2 else np.nan,
            "ari_vs_full": adjusted_rand_index(base_labels, labels),
            "train_status_changed": int((moved_out | moved_in).sum()),
            "train_moved_out": int(moved_out.sum()),
            "train_moved_in": int(moved_in.sum()),
            "moved_out_baseline_silhouette": float(base_values[moved_out].mean()) if moved_out.any() else np.nan,
            "holdout_n": int(len(predicted)),
            "holdout_in_cluster": int((predicted >= 0).sum()),
            "holdout_coverage": float((predicted >= 0).mean()),
            "holdout_status_kept": int(((predicted == -1) == (base_holdout == -1)).sum()),
        })
    return pd.DataFrame(rows)


def scaled_sample(n: int, base: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """``n`` điểm có cùng phân bố với mẫu gốc; giữ nguyên mẫu gốc khi trùng kích thước."""
    if n == len(base):
        return base
    drawn = base[rng.integers(0, len(base), n)]
    return drawn + rng.normal(scale=JITTER, size=drawn.shape)


def environment_detail() -> str:
    """Phiên bản thư viện và phần cứng của lần đo, để đọc thời gian trong đúng ngữ cảnh."""
    return (
        f"Python {platform.python_version()} · NumPy {np.__version__} · scikit-learn {sklearn.__version__} · "
        f"{platform.system()} {platform.release()} · {platform.processor() or 'CPU không rõ'} · "
        f"{os.cpu_count()} lõi logic"
    )


def timing_row(algorithm: str, step: str, n: int, timing: dict[str, float], repeats: int, summary: dict) -> dict[str, object]:
    """Một dòng thời gian chạy của một bước."""
    return {
        "algorithm": algorithm, "step": step, "n": int(n),
        "seconds_median": timing["median"], "seconds_min": timing["min"], "seconds_max": timing["max"],
        "repeats": int(repeats), **summary,
    }


def run_efficiency(cfg: dict, base: np.ndarray, sizes: tuple[int, ...] = SIZES) -> pd.DataFrame:
    """Thời gian dựng lưới, tạo cụm, gán nhãn của STING, K-Means và DBSCAN theo số điểm."""
    params = cfg["sting"]
    rng = np.random.default_rng(SEED)
    empty: dict[str, float] = {"n_clusters": np.nan, "noise_ratio": np.nan}
    rows: list[dict[str, object]] = [{
        "algorithm": "Môi trường đo", "step": environment_detail(), "n": 0,
        "seconds_median": np.nan, "seconds_min": np.nan, "seconds_max": np.nan, "repeats": 0, **empty,
    }]
    for n in sizes:
        points = scaled_sample(n, base, rng)
        repeats = REPEATS.get(n, 3)

        def fit_sting() -> STING:
            return STING(n_levels=params["n_levels"], factor=params["factor"], min_count=params["min_count"]).fit(points)

        t_fit = median_time(fit_sting, repeats)
        model, labels = frozen_sting(cfg, points)
        t_cluster = median_time(
            lambda: model.cluster(level=params["cluster_level"], connectivity=params["connectivity"]), repeats,
        )
        t_predict = median_time(lambda: model.predict(points), repeats)
        sting_summary = {"n_clusters": int(model.n_clusters_), "noise_ratio": float((labels == -1).mean())}
        rows += [
            timing_row("STING", "Dựng lưới (fit)", n, t_fit, repeats, sting_summary),
            timing_row("STING", "Tạo cụm (cluster)", n, t_cluster, repeats, sting_summary),
            timing_row("STING", "Gán nhãn (predict)", n, t_predict, repeats, sting_summary),
            timing_row("STING", "Tổng: fit + cluster", n, {
                "median": t_fit["median"] + t_cluster["median"],
                "min": t_fit["min"] + t_cluster["min"],
                "max": t_fit["max"] + t_cluster["max"],
            }, repeats, sting_summary),
        ]

        kmeans_name = f"K-Means k={KMEANS_TIMING_K}"

        def fit_kmeans() -> KMeans:
            return KMeans(n_clusters=KMEANS_TIMING_K, **KMEANS_OPTIONS).fit(points)

        t_fit = median_time(fit_kmeans, repeats)
        fitted = fit_kmeans()
        t_predict = median_time(lambda: fitted.predict(points), repeats)
        kmeans_summary = {"n_clusters": int(fitted.n_clusters), "noise_ratio": 0.0}
        rows += [
            timing_row(kmeans_name, "Học tâm cụm (fit)", n, t_fit, repeats, kmeans_summary),
            timing_row(kmeans_name, "Gán nhãn (predict)", n, t_predict, repeats, kmeans_summary),
            timing_row(kmeans_name, "Tổng: fit", n, t_fit, repeats, kmeans_summary),
        ]

        if n > DBSCAN_MAX_N:
            continue

        def fit_dbscan() -> DBSCAN:
            return DBSCAN(**DBSCAN_OPTIONS).fit(points)

        db_repeats = 3 if n >= 100_000 else repeats
        t_fit = median_time(fit_dbscan, db_repeats, warmup=0)
        fitted = fit_dbscan()
        db_summary = {
            "n_clusters": int(len(set(fitted.labels_)) - (1 if -1 in fitted.labels_ else 0)),
            "noise_ratio": float((fitted.labels_ == -1).mean()),
        }
        rows += [
            timing_row("DBSCAN", "Tìm vùng đặc và nhiễu (fit)", n, t_fit, db_repeats, db_summary),
            timing_row("DBSCAN", "Tổng: fit", n, t_fit, db_repeats, db_summary),
        ]
    return pd.DataFrame(rows)


def brute_force_query(points: np.ndarray, rect: list[tuple[float, float]]) -> dict[str, object]:
    """Đếm điểm và tính trung bình trong ``rect`` bằng cách quét từng điểm."""
    low = np.array([bound[0] for bound in rect])
    high = np.array([bound[1] for bound in rect])
    inside = ((points >= low) & (points <= high)).all(axis=1)
    return {"count": int(inside.sum()), "mean": points[inside].mean(axis=0) if inside.any() else None}


def cell_aligned_box(model: STING, level: int, first: int, stop: int) -> list[tuple[float, float]]:
    """Vùng hỏi chạy từ vạch ô ``first`` đến vạch ô ``stop`` trên mọi trục."""
    side = model.factor**level
    step = (model.bounds_max_ - model.bounds_min_) / side
    return [
        (
            float(model.bounds_min_[axis] + first * step[axis]),
            float(model.bounds_max_[axis]) if stop == side else float(model.bounds_min_[axis] + stop * step[axis]),
        )
        for axis in range(model.n_dims_)
    ]


def run_query_benchmark(cfg: dict, base: np.ndarray, sizes: tuple[int, ...] = SIZES) -> pd.DataFrame:
    """Thời gian trả lời cùng một truy vấn vùng bằng thống kê ô và bằng quét điểm."""
    level = cfg["sting"]["cluster_level"]
    rng = np.random.default_rng(SEED)
    rows = []
    for n in sizes:
        points = scaled_sample(n, base, rng)
        model, _ = frozen_sting(cfg, points)
        repeats = QUERY_REPEATS.get(n, 11)
        populated = sum(len(model.cells_[lvl]) for lvl in range(model.n_levels))
        for box_name, first, stop in QUERY_CELLS:
            rect = cell_aligned_box(model, level, first, stop)
            calls = {
                "Quét ô (query_rect)": lambda: model.query_rect(rect, level=level),
                "Từ trên xuống (query_top_down)": lambda: model.query_top_down(
                    rect, confidence=0.95, level=level,
                ),
                "Quét từng điểm": lambda: brute_force_query(points, rect),
            }
            scanned = brute_force_query(points, rect)
            for method, call in calls.items():
                answer = call()
                timing = median_time(call, repeats, warmup=3)
                if method == "Quét ô (query_rect)":
                    # Vùng trùng vạch ô nên hai cách phải đếm cùng một số điểm.
                    np.testing.assert_array_equal(answer["count"], scanned["count"])
                    np.testing.assert_allclose(answer["mean"], scanned["mean"], rtol=1e-12, atol=1e-12)
                rows.append({
                    "n": n, "box": box_name, "method": method, "seconds": timing["median"],
                    "repeats": repeats, "count": int(answer["count"]), "scanned_count": int(scanned["count"]),
                    "visited_cells": answer.get("visited_cells"), "populated_cells": populated,
                })
    return pd.DataFrame(rows)


def make_figure(
    metrics: pd.DataFrame, partitions: dict[str, np.ndarray], points: np.ndarray,
    efficiency: pd.DataFrame, out_path: Path = OUT_FIGURE,
) -> Path:
    """Bốn khung: Silhouette từng cụm của STING và K-Means k=2, ARI/NMI, thời gian theo số điểm."""
    totals = efficiency.loc[efficiency["step"].str.startswith("Tổng")]
    colors = {"STING": "#009E73", f"K-Means k={KMEANS_TIMING_K}": "#0072B2", "DBSCAN": "#D55E00"}
    with style_context():
        fig, axes = plt.subplots(2, 2, figsize=(12.4, 9.2), dpi=200, layout="constrained")
        xlabel = "Hệ số silhouette s(i) của từng điểm"
        for ax, name, title in (
            (axes[0, 0], STING_NAME, "A. STING"),
            (axes[0, 1], "K-Means k=2", "B. K-Means k=2"),
        ):
            values, cluster_ids = clustered_silhouette_samples(points, partitions[name])
            silhouette_axes(ax, f"{title} · {len(values)} điểm", values, cluster_ids, xlabel=xlabel)

        compare = metrics.loc[~metrics["method"].eq(STING_NAME)].reset_index(drop=True)
        ax = axes[1, 0]
        x_pos = np.arange(len(compare))
        ax.bar(x_pos - 0.19, compare["ari_vs_sting"], 0.38, color="#0072B2", label="ARI")
        ax.bar(x_pos + 0.19, compare["nmi_vs_sting"], 0.38, color="#E69F00", label="NMI")
        for index, row in compare.iterrows():
            ax.annotate(f"{row['ari_vs_sting']:.2f}", (index - 0.19, row["ari_vs_sting"]), xytext=(0, 3),
                        textcoords="offset points", ha="center", fontsize=8)
            ax.annotate(f"{row['nmi_vs_sting']:.2f}", (index + 0.19, row["nmi_vs_sting"]), xytext=(0, 3),
                        textcoords="offset points", ha="center", fontsize=8)
        ax.set_xticks(x_pos, [name.replace(" eps=0.2", "") for name in compare["method"]], rotation=15, ha="right")
        ax.set_ylim(0, 1)
        ax.set_ylabel("Mức khớp với phân hoạch STING")
        ax.set_title("C. ARI và NMI so với STING trên 808 điểm")
        ax.legend(loc="upper right")
        ax.grid(axis="y", alpha=0.18)

        ax = axes[1, 1]
        for algorithm, color in colors.items():
            part = totals.loc[totals["algorithm"].eq(algorithm)]
            ax.plot(part["n"], part["seconds_median"] * 1000, "o-", color=color, label=algorithm)
            # Ở 808 và 1.000 điểm các mốc gần nhau trên trục log nên không ghi số lên hình.
            for row in part.loc[part["n"] >= 10_000].itertuples():
                ax.annotate(f"{row.seconds_median * 1000:.3g}", (row.n, row.seconds_median * 1000),
                            xytext=(0, 7), textcoords="offset points", ha="center", fontsize=8)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("Số điểm n (thang log)")
        ax.set_ylabel("Thời gian để có nhãn của mọi điểm (ms)")
        ax.set_title("D. Thời gian chạy theo số điểm (thang log)")
        ax.legend()
        ax.grid(alpha=0.18, which="both")
        saved = save_png(fig, out_path, dpi=200)
        plt.close(fig)
    return saved


def write_summary(
    metrics: pd.DataFrame, cluster_silhouette: pd.DataFrame, ablation: pd.DataFrame,
    efficiency: pd.DataFrame, query: pd.DataFrame, out_path: Path = OUT_SUMMARY,
) -> None:
    """Bản tóm tắt đọc được của cả bốn phần, số liệu lấy thẳng từ các bảng kết quả."""
    totals = efficiency.loc[efficiency["step"].str.startswith("Tổng")]
    def cell(algorithm: str, n: int) -> str:
        value = totals.loc[totals["algorithm"].eq(algorithm) & totals["n"].eq(n), "seconds_median"]
        return "không đo" if value.empty else f"{float(value.iat[0]) * 1000:.2f}"

    lines = [
        "# Đánh giá phân cụm STING sau khi phân cụm",
        "",
        "Số liệu sinh bởi `scripts/analysis/cluster_evaluation.py` trên lưới tham chiếu đóng băng "
        "(808 quan sát 2011–2023; 61 tỉnh đủ điểm năm 2024).",
        "",
        "## 1. Chỉ số trong và chỉ số ngoài trên 808 điểm",
        "",
    ]
    view = metrics[[
        "method", "n_clusters", "n_noise", "wcss", "silhouette", "silhouette_min_cluster",
        "davies_bouldin", "calinski_harabasz",
        "ari_vs_sting", "nmi_vs_sting", "rand_index", "expected_rand_index",
    ]].rename(columns={
        "method": "Phương pháp", "n_clusters": "Số cụm", "n_noise": "Ngoài vùng dày", "wcss": "WCSS",
        "silhouette": "Silhouette", "silhouette_min_cluster": "Silhouette cụm thấp nhất",
        "davies_bouldin": "Davies–Bouldin", "calinski_harabasz": "Calinski–Harabasz",
        "ari_vs_sting": "ARI so với STING", "nmi_vs_sting": "NMI so với STING",
        "rand_index": "RI so với STING", "expected_rand_index": "RI kỳ vọng",
    })
    lines += [view.to_markdown(index=False, floatfmt=".3f"), "", "## 2. Silhouette từng cụm", ""]
    lines += [
        cluster_silhouette.rename(columns={
            "method": "Phương pháp", "cluster": "Cụm", "n": "Số điểm", "mean": "s(i) trung bình",
            "min": "Nhỏ nhất", "max": "Lớn nhất", "n_negative": "Số điểm s(i) < 0",
        }).to_markdown(index=False, floatfmt=".3f"),
        "", "## 3. Ablation: thay từng thành phần của STING", "",
        ablation[[
            "component", "option", "n_clusters", "n_dense_cells", "noise_ratio",
            "silhouette", "ari_vs_full", "holdout_in_cluster", "holdout_status_kept",
        ]].assign(
            noise_ratio=lambda frame: (100 * frame["noise_ratio"]).map("{:.1f}%".format),
            silhouette=lambda frame: frame["silhouette"].map(lambda value: "—" if pd.isna(value) else f"{value:.3f}"),
        ).rename(columns={
            "component": "Thành phần", "option": "Lựa chọn", "n_clusters": "Số cụm", "n_dense_cells": "Số ô dày",
            "noise_ratio": "Ngoài vùng dày", "silhouette": "Silhouette", "ari_vs_full": "ARI so với cấu hình đầy đủ",
            "holdout_in_cluster": "Vào cụm 2024 (trên 61)", "holdout_status_kept": "Giữ trạng thái 2024",
        }).to_markdown(index=False, floatfmt=".3f"),
        "", "## 4. Hiệu năng tính toán", "",
        f"- Môi trường đo: {efficiency['step'].iat[0]}",
        "- Mẫu: lấy lại có hoàn từ 808 điểm z-score cộng nhiễu Gauss 0,03; K-Means k = 3, `n_init = 10`; "
        "DBSCAN ε = 0,2, `min_samples = 5`. Thời gian là trung vị của các lần lặp, đơn vị mili giây.",
        "",
        "| Số điểm | STING: fit + cluster | K-Means: fit | DBSCAN: fit |",
        "|---:|---:|---:|---:|",
    ]
    for n in sorted(totals["n"].unique()):
        lines.append(f"| {n} | {cell('STING', n)} | {cell('K-Means k=3', n)} | {cell('DBSCAN', n)} |")
    lines += [
        "",
        "DBSCAN không đo ở 10⁶ điểm vì giữ ε cố định khiến chi phí tăng nhanh theo mật độ điểm.",
        "",
        "## 5. Truy vấn vùng: thống kê ô so với quét từng điểm",
        "",
        "Vùng hỏi trùng với vạch ô của lưới 16×16, nên `query_rect` và cách quét điểm trả cùng "
        "số điểm và cùng trung bình. Thời gian là trung vị, đơn vị mili giây. "
        "`query_top_down` tỉa nhánh theo xác suất nên có thể bỏ sót ô hiếm.",
        "",
    ]
    wide = query.pivot_table(index=["n", "box"], columns="method", values="seconds", aggfunc="first")
    wide = (wide * 1000).round(4).reset_index().rename(columns={
        "n": "Số điểm", "box": "Vùng hỏi", "Quét ô (query_rect)": "query_rect (ms)",
        "Từ trên xuống (query_top_down)": "query_top_down (ms)", "Quét từng điểm": "Quét điểm (ms)",
    })
    lines += [wide.to_markdown(index=False), ""]
    mismatches = query.loc[query["method"].eq("Từ trên xuống (query_top_down)") & query["count"].ne(query["scanned_count"])]
    lines += [f"`query_top_down` trả số điểm khác với quét điểm ở {len(mismatches)}/{len(query) // 3} trường hợp.", ""]
    out_path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def update_excel_workbook(sheets: list[dict], xlsx_path: Path = EXCEL_PATH) -> None:
    """Thêm hoặc cập nhật các sheet đánh giá và dòng tương ứng trong Mục lục Excel."""
    from copy import copy

    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.worksheet.table import Table, TableStyleInfo

    if not xlsx_path.is_file():
        return
    wb = openpyxl.load_workbook(xlsx_path)
    toc = wb["Mục lục"]
    # Chèn theo thứ tự khai báo: sheet và dòng Mục lục của spec thứ i nằm ở vị trí
    # 1 + i (sheet) và 6 + i (Mục lục), giữ đúng thứ tự liệt kê trong tài liệu.
    for position, spec in enumerate(sheets):
        frame = spec["frame"]
        for existing in wb.worksheets:
            if existing.title == spec["sheet"] or spec["table"] in existing.tables:
                wb.remove(existing)
        ws = wb.create_sheet(title=spec["sheet"], index=1 + position)
        ws.views.sheetView[0].showGridLines = False
        headers = list(frame.columns)
        last_col = openpyxl.utils.get_column_letter(len(headers))
        white_fill = PatternFill("solid", fgColor="FFFFFF")
        thin_side = Side(style="thin", color="BFBFBF")
        for row, text, size, bold in ((2, spec["title"], 15, True), (3, spec["subtitle"], 10, False), (4, spec["note"], 10, False)):
            ws.cell(row, 1, text)
            ws.cell(row, 1).font = Font(name="Arial", size=size, bold=bold, color="000000")
            ws.cell(row, 1).fill = copy(white_fill)
            ws.cell(row, 1).alignment = Alignment(vertical="center", wrap_text=True)
            ws.merge_cells(f"A{row}:{last_col}{row}")
        ws.row_dimensions[2].height = 24.0
        ws.row_dimensions[3].height = 21.75
        ws.row_dimensions[4].height = 20.0
        ws.row_dimensions[5].height = 32.25
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(5, col_idx, str(header))
            cell.font = Font(name="Arial", size=10, bold=True, color="000000")
            cell.fill = copy(white_fill)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = Border(
                top=thin_side, bottom=thin_side,
                left=None if col_idx == 1 else thin_side,
                right=None if col_idx == len(headers) else thin_side,
            )
            width = max([len(str(header))] + [len(str(v)) for v in frame[header].head(200)]) + 2
            ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = min(width, 60)
        for row_offset, record in enumerate(frame.to_dict("records"), start=6):
            for col_idx, header in enumerate(headers, start=1):
                value = record[header]
                if isinstance(value, np.generic):
                    value = value.item()
                if isinstance(value, float) and np.isnan(value):
                    value = None
                cell = ws.cell(row_offset, col_idx, value)
                cell.font = Font(name="Arial", size=10, color="000000")
                cell.fill = copy(white_fill)
        table = Table(displayName=spec["table"], ref=f"A5:{last_col}{5 + len(frame)}")
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleLight1", showFirstColumn=False, showLastColumn=False,
            showRowStripes=False, showColumnStripes=False,
        )
        ws.add_table(table)
        ws.freeze_panes = "A6"

        target_row = next((r for r in range(6, toc.max_row + 1) if toc.cell(r, 6).value == spec["csv"]), None)
        if target_row is None:
            toc.insert_rows(6 + position)
            target_row = 6 + position
        toc.row_dimensions[target_row].height = 19.5
        for col_idx, value in enumerate((spec["group"], f"=HYPERLINK(\"#'{spec['sheet']}'!A2\",\"{spec['sheet']}\")", spec["description"], len(frame), len(headers), spec["csv"]), start=1):
            toc.cell(target_row, col_idx, value)
        style_row = 7 if target_row == 6 else 6
        for col_idx in range(1, 7):
            source, target = toc.cell(style_row, col_idx), toc.cell(target_row, col_idx)
            target.font, target.fill = copy(source.font), copy(source.fill)
            target.alignment, target.number_format = copy(source.alignment), source.number_format

    n_tables = sum(1 for r in range(6, toc.max_row + 1) if toc.cell(r, 6).value)
    toc["A3"] = f"{n_tables} bảng kết quả theo tệp nguồn."
    if "PapiDanhMuc" in toc.tables:
        toc_ref = f"A5:F{5 + n_tables}"
        toc.tables["PapiDanhMuc"].ref = toc_ref
        if toc.tables["PapiDanhMuc"].autoFilter is not None:
            toc.tables["PapiDanhMuc"].autoFilter.ref = toc_ref
    wb.save(xlsx_path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--with-excel", action="store_true", help="Cập nhật thêm các sheet trong KetQua_STING_PAPI.xlsx")
    parser.add_argument("--skip-timing", action="store_true", help="Chỉ chạy phần chỉ số tất định, bỏ đo thời gian")
    args = parser.parse_args(argv)

    cfg = load_config()
    _, _, points, holdout = reference_frames(load_panel(), cfg)
    metrics, cluster_silhouette, partitions = run_metrics(cfg, points)
    ablation = run_ablation(cfg, points, holdout)
    metrics.to_csv(OUT_METRICS, index=False, encoding="utf-8-sig", lineterminator="\n")
    cluster_silhouette.to_csv(OUT_SILHOUETTE, index=False, encoding="utf-8-sig", lineterminator="\n")
    crosstab = label_crosstab(partitions)
    crosstab.to_csv(OUT_CROSSTAB, index=False, encoding="utf-8-sig", lineterminator="\n")
    ablation.to_csv(OUT_ABLATION, index=False, encoding="utf-8-sig", lineterminator="\n")
    print(f"1) chỉ số: {len(metrics)} phân hoạch -> {OUT_METRICS.name}, {OUT_SILHOUETTE.name}, {OUT_CROSSTAB.name}")
    print(f"2) ablation: {len(ablation)} cấu hình -> {OUT_ABLATION.name}")
    if args.skip_timing:
        return 0
    efficiency = run_efficiency(cfg, points)
    query = run_query_benchmark(cfg, points)
    efficiency.to_csv(OUT_EFFICIENCY, index=False, encoding="utf-8-sig", lineterminator="\n")
    query.to_csv(OUT_QUERY, index=False, encoding="utf-8-sig", lineterminator="\n")
    make_figure(metrics, partitions, points, efficiency)
    write_summary(metrics, cluster_silhouette, ablation, efficiency, query)
    print(f"3) hiệu năng: {len(efficiency)} dòng thời gian, {len(query)} dòng truy vấn")
    print(f"4) hình và tóm tắt: {OUT_FIGURE.name}, {OUT_SUMMARY.name}")
    if args.with_excel:
        update_excel_workbook([
            {
                "csv": OUT_METRICS.name, "sheet": "Đánh giá phân cụm", "table": "PapiClusterEvaluation",
                "title": "Chỉ số trong và chỉ số ngoài sau khi phân cụm",
                "subtitle": "STING (đóng băng), K-Means k = 2–5 và DBSCAN trên 808 quan sát 2011–2023",
                "note": "ARI và NMI đo mức khớp với phân hoạch STING; RI kỳ vọng dùng để hiệu chỉnh RI theo cách đếm cặp.",
                "group": "Đánh giá sau phân cụm", "description": "WCSS, Silhouette, ARI, NMI của STING và đối chứng",
                "frame": metrics,
            },
            {
                "csv": OUT_SILHOUETTE.name, "sheet": "Silhouette từng cụm", "table": "PapiClusterSilhouette",
                "title": "Silhouette từng cụm",
                "subtitle": "s(i) trung bình, nhỏ nhất, lớn nhất và số điểm âm theo từng cụm",
                "note": "Chỉ tính trên các điểm đã vào cụm; điểm ngoài vùng dày (nhãn −1) không tham gia.",
                "group": "Đánh giá sau phân cụm", "description": "Silhouette theo từng cụm của từng phương pháp",
                "frame": cluster_silhouette,
            },
            {
                "csv": OUT_ABLATION.name, "sheet": "Ablation STING", "table": "PapiStingAblation",
                "title": "Ablation: thay từng thành phần của STING",
                "subtitle": "Mỗi dòng đổi một thành phần, giữ nguyên phần còn lại của cấu hình đóng băng",
                "note": "ARI so với cấu hình đầy đủ tính trên 808 điểm lịch sử; cột 2024 tính trên 61 tỉnh đủ điểm.",
                "group": "Đánh giá sau phân cụm", "description": "Đóng góp của từng thành phần của STING",
                "frame": ablation,
            },
            {
                "csv": OUT_EFFICIENCY.name, "sheet": "Hiệu năng STING", "table": "PapiStingEfficiency",
                "title": "Hiệu năng tính toán của STING, K-Means và DBSCAN",
                "subtitle": "Thời gian trung vị (giây) của từng bước theo số điểm",
                "note": "Thời gian phụ thuộc máy; dòng đầu ghi môi trường đo.",
                "group": "Hiệu năng tính toán", "description": "Thời gian fit, cluster, predict theo số điểm",
                "frame": efficiency,
            },
            {
                "csv": OUT_QUERY.name, "sheet": "Truy vấn vùng STING", "table": "PapiStingQuery",
                "title": "Truy vấn vùng: thống kê ô so với quét từng điểm",
                "subtitle": "Thời gian trung vị (giây) để đếm điểm và tính trung bình trong một vùng",
                "note": "Vùng hỏi trùng vạch ô, nên query_rect và quét điểm trả cùng đáp số; query_top_down có thể bỏ sót ô hiếm.",
                "group": "Hiệu năng tính toán", "description": "Thời gian trả lời truy vấn vùng theo số điểm",
                "frame": query,
            },
        ])
        print(f"5) Excel: {EXCEL_PATH.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
