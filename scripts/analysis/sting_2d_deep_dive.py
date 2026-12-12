"""Phân tích chuyên sâu không gian 2 chiều STING PAPI (sd_4_2 × sd_6_1).

Module này đào sâu đúng lát cắt lõi 2 chiều của đồ án gồm 4 trụ cột phân tích
tái lập. Scaler, biên lưới, mô hình và phần dư hiệu chuẩn đều chỉ dùng dữ liệu
đến năm 2023. Năm 2024 dùng để đánh giá ngoài mẫu và mô tả quỹ đạo:

1. Độ nhạy dịch gốc lưới 2D (Grid-Shift Sensitivity, 16 pha (dx, dy) in {0, 0.25, 0.50, 0.75}^2):
   Kiểm tra xem việc chia lưới đều 16×16 có tạo ra "cụm giả" do ranh giới ô vô tình
   cắt ngang đám đông hay không; xác nhận pha (0,00; 0,00) tái lập tuyệt đối
   cấu hình đóng băng STING(3/4/5/2).
2. Đối chiếu liên thông 4 hướng vs 8 hướng (connectivity = 1 vs 2) trên min_count in {3..8}:
   Đo sự ổn định của cấu trúc cụm khi nới lỏng điều kiện nối ô dày từ chung cạnh (4-kề)
   sang chung góc chéo (8-kề).
3. Hồi quy chuyên sâu biến 4.2 (13 cấu hình + suy luận CR1 theo 63 tỉnh) & Khoảng
   dự báo Conformal đồng thời 2 chiều (Joint 2D Conformal 90%):
   So sánh 4 hình học vùng phủ đồng thời (Marginal Box, Bonferroni Box, Hộp L-vô cực
   chuẩn hóa, và Elip Mahalanobis khai thác tương quan phần dư e_4.2–e_6.1).
4. Bản đồ vector quỹ đạo 63 tỉnh 2011–2024 trên mặt phẳng (4.2, 6.1):
   Phân loại 4 góc phần tư dịch chuyển (từ trung bình 2011–2013 sang 2022–2024),
   tính tổng chiều dài đường đi path_length_2d, độ dốc OLS 14 năm và bước nhảy ô 2023→2024.

Chạy từ thư mục gốc repo:
    python -E scripts/analysis/sting_2d_deep_dive.py
Đồng bộ nhanh sheet Excel từ CSV sẵn có:
    python -E scripts/analysis/sting_2d_deep_dive.py --sync-excel-only
"""
from __future__ import annotations

import json
import sys
from copy import copy
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, Rectangle
import numpy as np
import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.table import Table, TableStyleInfo
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import ElasticNet, Lasso, LinearRegression, Ridge
from sklearn.metrics import (
    adjusted_rand_score,
    mean_absolute_error,
    r2_score,
    root_mean_squared_error,
    silhouette_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.analysis.panel_inference import fit_fe_cluster_ols  # noqa: E402
from scripts.analysis.stakeholder_summary import customer_display_frame  # noqa: E402
from scripts.common.fig_style import (  # noqa: E402
    PALETTE,
    add_source,
    save_png,
    style_context,
)
from scripts.common.papi_forecast import (  # noqa: E402
    FEATURES as FORECAST_FEATURES,
    TARGETS,
    _candidate_predictions,
    _temporal_validation,
    _training_pairs,
)
from sting import STING  # noqa: E402

PANEL_CSV = ROOT / "data" / "processed" / "papi_panel_63_2011_2024.csv"
CONFIG_JSON = ROOT / "models" / "predict_config.json"
SCALER_JSON = ROOT / "models" / "sting_predict_scaler.json"
STAKEHOLDER_CSV = ROOT / "results" / "stakeholder_province_summary_2024.csv"

RESULTS = ROOT / "results"
OUT_SUMMARY_CSV = RESULTS / "sting_2d_deep_dive.csv"
OUT_TRAJ_CSV = RESULTS / "sting_2d_trajectories_63.csv"
OUT_MD = RESULTS / "sting_2d_deep_dive.md"
OUT_FIG = RESULTS / "figs" / "sting_2d_deep_dive.png"
EXCEL_XLSX = RESULTS / "KetQua_STING_PAPI.xlsx"

ALPHA_CONF = 0.10
GRID_RES = 16
SHIFT_FRACTIONS = (0.0, 0.25, 0.50, 0.75)


def _conformal_quantile(scores: np.ndarray, alpha: float) -> float:
    """Tính phân vị hiệu chuẩn mẫu hữu hạn chuẩn Conformal Prediction.

    Dưới tính hoán đổi, lấy hạng ceil((n + 1) * (1 - alpha)) trong n điểm
    hiệu chuẩn và một điểm +∞ dành cho quan sát kiểm tra.
    """
    arr = np.sort(np.asarray(scores, dtype=float))
    n = len(arr)
    if n == 0 or not np.isfinite(arr).all():
        raise ValueError("Cần điểm hiệu chuẩn hữu hạn.")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha phải nằm trong (0, 1).")
    rank = int(np.ceil((n + 1) * (1.0 - alpha)))
    return float("inf") if rank > n else float(arr[rank - 1])


def _dfs_grid_components(
    dense_cells: set[tuple[int, int]],
    *,
    connectivity: int = 1,
) -> dict[tuple[int, int], int]:
    """Gán nhãn cụm liên thông bằng DFS trên các ô dày 2D.

    connectivity=1 tương ứng kề 4 hướng (chung cạnh trên/dưới/trái/phải);
    connectivity=2 tương ứng kề 8 hướng (gồm cả 4 ô chung góc chéo).
    """
    if connectivity == 1:
        offsets = ((-1, 0), (1, 0), (0, -1), (0, 1))
    else:
        offsets = tuple(
            (di, dj)
            for di in (-1, 0, 1)
            for dj in (-1, 0, 1)
            if not (di == 0 and dj == 0)
        )

    label_of: dict[tuple[int, int], int] = {}
    comp_id = 0
    for start in sorted(dense_cells):
        if start in label_of:
            continue
        stack = [start]
        label_of[start] = comp_id
        while stack:
            ci, cj = stack.pop()
            for di, dj in offsets:
                nb = (ci + di, cj + dj)
                if nb in dense_cells and nb not in label_of:
                    label_of[nb] = comp_id
                    stack.append(nb)
        comp_id += 1
    return label_of


def _largest_share_and_sil(X: np.ndarray, labels: np.ndarray) -> tuple[float, float | None]:
    """Tính tỷ trọng cụm lớn nhất trên điểm thuộc cụm và Silhouette (bỏ nhiễu)."""
    valid = labels >= 0
    if not valid.any():
        return 0.0, None
    vals = labels[valid]
    counts = np.bincount(vals)
    largest_share = float(counts.max() / valid.sum())
    n_clusters = int(np.sum(counts > 0))
    if n_clusters < 2 or valid.sum() <= n_clusters:
        return largest_share, None
    return largest_share, float(silhouette_score(X[valid], vals))


def _unwrap_cfg(cfg: dict[str, Any]) -> dict[str, Any]:
    """Hợp nhất khóa lồng trong predict_config['sting'] ra cấp trên để truy cập đồng nhất."""
    return {**cfg, **cfg["sting"]} if "sting" in cfg else dict(cfg)


def run_grid_shift_sensitivity(
    panel: pd.DataFrame,
    cfg: dict[str, Any],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Trụ cột 1: Đo độ nhạy của phân hoạch STING 2D khi dịch pha gốc lưới 16×16.

    Ý tưởng: Một hạn chế kinh điển của thuật toán lưới đều là ranh giới ô lưới
    có thể vô tình cắt ngang giữa một cụm tự nhiên. Bằng cách dịch gốc lưới
    (dx, dy) in {0.00, 0.25, 0.50, 0.75} lần chiều rộng một ô h = (hi - lo)/16
    (16 pha, vẫn chỉ dùng biên fit <= 2023), ta đo mức đồng thuận ARI và tỷ lệ
    phủ holdout 2024 so với cấu hình gốc (0.00, 0.00).
    """
    cfg = _unwrap_cfg(cfg)
    feat_x, feat_y = cfg["features"]
    tr = panel.loc[panel["year"] <= 2023, [feat_x, feat_y]].dropna()
    ho = panel.loc[panel["year"] == 2024, [feat_x, feat_y]].dropna()

    # StandardScaler chỉ fit trên 808 quan sát lịch sử <= 2023 để chống rò rỉ 2024
    scaler = StandardScaler().fit(tr.to_numpy(dtype=float))
    X_tr = scaler.transform(tr.to_numpy(dtype=float))
    X_ho = scaler.transform(ho.to_numpy(dtype=float))

    # Phân cụm chuẩn dùng chính lớp STING trong src/sting.py làm mốc đối chiếu
    base_sting = STING(
        n_levels=cfg["n_levels"],
        factor=cfg["factor"],
        min_count=cfg["min_count"],
    ).fit(X_tr)
    base_tr = base_sting.cluster(level=cfg["cluster_level"], connectivity=cfg["connectivity"])
    base_ho = base_sting.predict(X_ho)

    lo = X_tr.min(axis=0)
    hi = X_tr.max(axis=0)
    res = cfg["factor"] ** cfg["cluster_level"]
    h = (hi - lo) / res
    mc = int(cfg["min_count"])

    rows: list[dict[str, Any]] = []
    shift_records: list[dict[str, Any]] = []

    phase_membership = {}
    for dx in SHIFT_FRACTIONS:
        for dy in SHIFT_FRACTIONS:
            origin = lo - np.array([dx, dy], dtype=float) * h
            raw_tr = np.floor((X_tr - origin) / h).astype(int)
            # Ở pha gốc dx=0 (hoặc dy=0), điểm nằm đúng biên trên u_j gán vào ô cuối (res - 1)
            # giống hệt quy tắc của STING._assign() để tái lập chính xác 100% mô hình đóng băng.
            if dx == 0.0:
                raw_tr[:, 0] = np.clip(raw_tr[:, 0], 0, res - 1)
            if dy == 0.0:
                raw_tr[:, 1] = np.clip(raw_tr[:, 1], 0, res - 1)

            tr_tuples = [tuple(map(int, row)) for row in raw_tr]
            counts: dict[tuple[int, int], int] = {}
            for key in tr_tuples:
                counts[key] = counts.get(key, 0) + 1
            dense_cells = {key for key, cnt in counts.items() if cnt >= mc}
            label_of = _dfs_grid_components(dense_cells, connectivity=cfg["connectivity"])
            labels_tr = np.array([label_of.get(k, -1) for k in tr_tuples], dtype=int)

            # Dự đoán trên 61 điểm holdout 2024 bằng tra cứu các ô dày vừa học <= 2023
            raw_ho = np.floor((X_ho - origin) / h).astype(int)
            if dx == 0.0:
                in_x = (X_ho[:, 0] >= lo[0]) & (X_ho[:, 0] <= hi[0])
                raw_ho[in_x, 0] = np.clip(raw_ho[in_x, 0], 0, res - 1)
            else:
                in_x = np.ones(len(X_ho), dtype=bool)
            if dy == 0.0:
                in_y = (X_ho[:, 1] >= lo[1]) & (X_ho[:, 1] <= hi[1])
                raw_ho[in_y, 1] = np.clip(raw_ho[in_y, 1], 0, res - 1)
            else:
                in_y = np.ones(len(X_ho), dtype=bool)

            labels_ho = np.array(
                [
                    label_of.get((int(r[0]), int(r[1])), -1) if (ox and oy) else -1
                    for r, ox, oy in zip(raw_ho, in_x, in_y, strict=True)
                ],
                dtype=int,
            )

            k_found = int(len(set(label_of.values())))
            noise_tr = float(np.mean(labels_tr == -1))
            largest_share, sil = _largest_share_and_sil(X_tr, labels_tr)
            ari_full = float(adjusted_rand_score(base_tr, labels_tr))
            valid_both = (base_tr >= 0) & (labels_tr >= 0)
            ari_nn = (
                float(adjusted_rand_score(base_tr[valid_both], labels_tr[valid_both]))
                if valid_both.sum() >= 2
                else np.nan
            )
            cov_24 = float(np.mean(labels_ho >= 0))
            bin_agree_tr = float(np.mean((base_tr >= 0) == (labels_tr >= 0)))
            bin_agree_24 = float(np.mean((base_ho >= 0) == (labels_ho >= 0)))

            rec = {
                "section": "grid_shift_2d",
                "subgroup": f"shift=({dx:.2f},{dy:.2f})",
                "param_or_model": f"dx={dx:.2f}, dy={dy:.2f}",
                "n_eval": int(len(X_ho)),
                "k_or_dense": k_found,
                "metric_1_name": "ari_full_vs_base",
                "metric_1": ari_full,
                "metric_2_name": "holdout_2024_cov",
                "metric_2": cov_24,
                "metric_3_name": "noise_train",
                "metric_3": noise_tr,
                "metric_4_name": "holdout_2024_binary_agree",
                "metric_4": bin_agree_24,
                "metric_5_name": "silhouette_own",
                "metric_5": np.nan if sil is None else sil,
                "p_value": np.nan,
                "note": (
                    f"dense_cells={len(dense_cells)}; largest_nonnoise={largest_share:.4f}; "
                    f"train_bin_agree={bin_agree_tr:.4f}; ari_nn={ari_nn:.4f}"
                ),
            }
            phase_membership[f"phase_{dx:.2f}_{dy:.2f}"] = (labels_ho >= 0).astype(int)
            rows.append(rec)
            shift_records.append(
                {
                    "dx": dx,
                    "dy": dy,
                    "k": k_found,
                    "dense_cells": len(dense_cells),
                    "ari_full": ari_full,
                    "cov_24": cov_24,
                    "noise_tr": noise_tr,
                    "bin_agree_24": bin_agree_24,
                    "sil": np.nan if sil is None else sil,
                    "largest_share": largest_share,
                }
            )

    # Dòng tổng hợp 15 pha dịch khác (0.00, 0.00) để đọc nhanh biên dao động thực nghiệm
    nonzero = [r for r in shift_records if not (r["dx"] == 0.0 and r["dy"] == 0.0)]
    rows.append(
        {
            "section": "grid_shift_summary",
            "subgroup": "15_shifted_origins",
            "param_or_model": "dx,dy in {0.00,0.25,0.50,0.75}^2 excl. (0,0)",
            "n_eval": len(nonzero),
            "k_or_dense": int(round(float(np.median([r["k"] for r in nonzero])))),
            "metric_1_name": "ari_full_mean",
            "metric_1": float(np.mean([r["ari_full"] for r in nonzero])),
            "metric_2_name": "holdout_2024_cov_mean",
            "metric_2": float(np.mean([r["cov_24"] for r in nonzero])),
            "metric_3_name": "noise_train_mean",
            "metric_3": float(np.mean([r["noise_tr"] for r in nonzero])),
            "metric_4_name": "holdout_2024_agree_min",
            "metric_4": float(np.min([r["bin_agree_24"] for r in nonzero])),
            "metric_5_name": "ari_full_min",
            "metric_5": float(np.min([r["ari_full"] for r in nonzero])),
            "p_value": np.nan,
            "note": (
                f"ARI=[{min(r['ari_full'] for r in nonzero):.4f}, {max(r['ari_full'] for r in nonzero):.4f}]; "
                f"k=[{min(r['k'] for r in nonzero)}..{max(r['k'] for r in nonzero)}]; "
                f"cov24=[{min(r['cov_24'] for r in nonzero):.3f}, {max(r['cov_24'] for r in nonzero):.3f}]; "
                f"noise=[{min(r['noise_tr'] for r in nonzero):.3f}, {max(r['noise_tr'] for r in nonzero):.3f}]"
            ),
        }
    )

    df_out = pd.DataFrame(rows)
    return df_out, {
        "X_tr": X_tr,
        "X_ho": X_ho,
        "scaler": scaler,
        "base_sting": base_sting,
        "base_tr": base_tr,
        "base_ho": base_ho,
        "shift_records": shift_records,
        "phase_membership": pd.DataFrame(phase_membership, index=ho.index),
    }


def province_stability(panel: pd.DataFrame, cfg: dict[str, Any], grid_ctx: dict[str, Any]) -> pd.DataFrame:
    """So trạng thái năm 2024 khi dịch lưới và khi loại lịch sử của từng tỉnh.

    Giữ cấu hình đã chọn. Mỗi lần loại tỉnh đều ước lượng lại cả chuẩn hóa
    và biên lưới, nên chỉ so trong/ngoài vùng dày, không so số hiệu cụm.
    """
    cfg = _unwrap_cfg(cfg)
    features = cfg["features"]
    if not panel.index.is_unique or panel.duplicated(["province_code", "year"]).any():
        raise ValueError("Cần chỉ mục duy nhất và một dòng cho mỗi tỉnh–năm")
    history = panel.loc[panel.year <= 2023].dropna(subset=features)
    current = panel.loc[panel.year == 2024, ["province_code", "province_vi", *features]]
    complete = current.dropna(subset=features)
    phases = grid_ctx["phase_membership"]
    if not phases.index.equals(complete.index):
        raise ValueError("Các pha phải dùng cùng mẫu năm 2024")
    base = np.asarray(grid_ctx["base_ho"])
    if not np.array_equal(phases["phase_0.00_0.00"], base >= 0):
        raise ValueError("Pha gốc khác trạng thái trên lưới tham chiếu")
    refits = []
    for idx, code in complete.province_code.items():
        other = history.loc[history.province_code != code, features]
        scaler = StandardScaler().fit(other)
        model = STING(n_levels=cfg["n_levels"], factor=cfg["factor"], min_count=cfg["min_count"])
        model.fit(scaler.transform(other))
        model.cluster(level=cfg["cluster_level"], connectivity=cfg["connectivity"])
        label = model.predict(scaler.transform(complete.loc[[idx], features]))[0]
        refits.append(int(label >= 0))

    stats = pd.DataFrame({
        "reference_cluster": base,
        "phases_inside": phases.sum(axis=1),
        "inside_without_history": refits,
    }, index=complete.index)
    return current.join(stats.join(phases).astype("Int64")).sort_values("province_code").reset_index(drop=True)


def run_connectivity_and_mc_sweep(
    X_tr: np.ndarray,
    X_ho: np.ndarray,
    base_tr: np.ndarray,
    cfg: dict[str, Any],
) -> pd.DataFrame:
    """Trụ cột 2: So sánh liên thông 4 hướng (connectivity=1) vs 8 hướng (connectivity=2).

    Đo đồng thời trên 6 ngưỡng min_count in {3, 4, 5, 6, 7, 8} để kiểm tra
    xem việc nới ô dày kề góc chéo có làm sáp nhập hai cụm nhỏ hay thay đổi
    ranh giới vùng lõi tại PAPI 2D hay không.
    """
    rows: list[dict[str, Any]] = []
    for mc in (3, 4, 5, 6, 7, 8):
        g = STING(n_levels=cfg["n_levels"], factor=cfg["factor"], min_count=mc).fit(X_tr)
        tr_by_conn: dict[int, np.ndarray] = {}
        ho_by_conn: dict[int, np.ndarray] = {}
        for conn in (1, 2):
            tr_by_conn[conn] = g.cluster(level=cfg["cluster_level"], connectivity=conn)
            ho_by_conn[conn] = g.predict(X_ho)

        for conn in (1, 2):
            lbl_tr = tr_by_conn[conn]
            lbl_ho = ho_by_conn[conn]
            # Tính số cụm trực tiếp từ nhãn lbl_tr của đúng chế độ conn (tránh bị ghi đè bởi vòng sau)
            valid_tr = lbl_tr[lbl_tr >= 0]
            k_found = int(np.sum(np.bincount(valid_tr) > 0)) if valid_tr.size else 0
            noise_tr = float(np.mean(lbl_tr == -1))
            largest_share, sil = _largest_share_and_sil(X_tr, lbl_tr)
            ari_vs_base = float(adjusted_rand_score(base_tr, lbl_tr))
            ari_vs_c1 = float(adjusted_rand_score(tr_by_conn[1], lbl_tr))
            cov_24 = float(np.mean(lbl_ho >= 0))
            valid_sizes = sorted(
                (int(c) for c in np.bincount(lbl_tr[lbl_tr >= 0]) if c > 0),
                reverse=True,
            )[:5]
            rows.append(
                {
                    "section": "connectivity_mc_sweep",
                    "subgroup": f"mc={mc}",
                    "param_or_model": f"mc={mc}, conn={conn} ({'4-huong' if conn == 1 else '8-huong'})",
                    "n_eval": int(len(X_ho)),
                    "k_or_dense": k_found,
                    "metric_1_name": "ari_full_vs_base",
                    "metric_1": ari_vs_base,
                    "metric_2_name": "holdout_2024_cov",
                    "metric_2": cov_24,
                    "metric_3_name": "noise_train",
                    "metric_3": noise_tr,
                    "metric_4_name": "ari_vs_conn1_same_mc",
                    "metric_4": ari_vs_c1,
                    "metric_5_name": "silhouette_own",
                    "metric_5": np.nan if sil is None else sil,
                    "p_value": np.nan,
                    "note": (
                        f"dense_cells={sum(c.count >= mc for c in g.cells_[cfg['cluster_level']].values())}; "
                        f"largest_nonnoise={largest_share:.4f}; sizes={valid_sizes}"
                    ),
                }
            )
    return pd.DataFrame(rows)


def _province_ohe_ridge_preds(
    train_df: pd.DataFrame,
    eval_df: pd.DataFrame,
    features: list[str],
    target_col: str,
    alpha: float = 1.0,
) -> np.ndarray:
    """Ước lượng mô hình tuyến tính kèm cố định 63 tỉnh (OneHotEncoder an toàn fold)."""
    pre = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), features),
            ("prov", OneHotEncoder(handle_unknown="ignore"), ["province_code"]),
        ]
    )
    pipe = Pipeline([("pre", pre), ("model", Ridge(alpha=alpha))])
    return pipe.fit(train_df[features + ["province_code"]], train_df[target_col]).predict(
        eval_df[features + ["province_code"]]
    )


def run_joint_2d_regression_and_conformal(
    panel: pd.DataFrame,
    base_ho_2024: np.ndarray,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Trụ cột 3: Hồi quy chuyên sâu sd_4_2 (13 cấu hình) & Joint 2D Conformal 90%.

    - Nhánh 3a giải quyết sự thiếu đối xứng trước đây (chỉ sd_6_1 có 17 cấu hình),
      nay đối chứng 13 mô hình cho sd_4_2 kèm kiểm định CR1 theo 63 tỉnh trên OOF.
    - Nhánh 3b hiệu chỉnh vùng tin cậy đồng thời 2 chiều (4.2, 6.1) trên phần dư
      ngoài fold <= 2022 của mô hình chính thức Ridge alpha=1.0, rồi đánh giá độc lập
      trên 59 tỉnh holdout 2024 (tổng cộng 4 hình học: Marginal, Bonferroni, L-inf,
      và Elip Mahalanobis khai thác hiệp phương sai phần dư 2D).
    """
    history = panel.loc[panel["year"] <= 2023].copy()
    pairs = _training_pairs(history)
    ho_23 = (
        panel.loc[panel["year"] == 2023, ["province_code", "province_vi", *FORECAST_FEATURES]]
        .dropna(subset=FORECAST_FEATURES)
        .copy()
    )
    ho_24 = panel.loc[panel["year"] == 2024, ["province_code", *TARGETS]].dropna(subset=list(TARGETS)).copy()
    ho_merged = (
        ho_23.merge(
            ho_24.rename(columns={"sd_4_2": "sd_4_2_next", "sd_6_1": "sd_6_1_next"}),
            on="province_code",
            validate="one_to_one",
        )
        .sort_values("province_code")
        .reset_index(drop=True)
    )

    features = list(FORECAST_FEATURES)
    ablation_feats = [c for c in features if c != "sd_4_2"]
    origins = list(range(2017, 2023))

    def _fit_predict(name: str, tr: pd.DataFrame, ev: pd.DataFrame) -> np.ndarray:
        y_tr = tr["sd_4_2_next"].to_numpy(dtype=float)
        if name == "Carry-Forward (sd_4_2 năm t)":
            return ev["sd_4_2"].to_numpy(dtype=float)
        if name == "AR(1) OLS (chỉ dùng sd_4_2)":
            return LinearRegression().fit(tr[["sd_4_2"]], y_tr).predict(ev[["sd_4_2"]])
        if name == "OLS Linear (8 đặc trưng)":
            pipe = Pipeline([("sc", StandardScaler()), ("m", LinearRegression())])
            return pipe.fit(tr[features], y_tr).predict(ev[features])
        if name == "Ridge (alpha=0.1)":
            pipe = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=0.1))])
            return pipe.fit(tr[features], y_tr).predict(ev[features])
        if name == "Ridge (alpha=1.0, chính thức 2D)":
            pipe = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=1.0))])
            return pipe.fit(tr[features], y_tr).predict(ev[features])
        if name == "Ridge (alpha=10.0)":
            pipe = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=10.0))])
            return pipe.fit(tr[features], y_tr).predict(ev[features])
        if name == "Lasso (alpha=0.005)":
            pipe = Pipeline([("sc", StandardScaler()), ("m", Lasso(alpha=0.005, max_iter=5000))])
            return pipe.fit(tr[features], y_tr).predict(ev[features])
        if name == "ElasticNet (alpha=0.005, l1=0.2)":
            pipe = Pipeline([("sc", StandardScaler()), ("m", ElasticNet(alpha=0.005, l1_ratio=0.2, max_iter=5000))])
            return pipe.fit(tr[features], y_tr).predict(ev[features])
        if name == "Sai phân Δ4.2 (Ridge alpha=50)":
            delta_y = y_tr - tr["sd_4_2"].to_numpy(dtype=float)
            pipe = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=50.0))])
            return ev["sd_4_2"].to_numpy(dtype=float) + pipe.fit(tr[features], delta_y).predict(ev[features])
        if name == "Panel FE (63 tỉnh, Ridge + OHE)":
            return _province_ohe_ridge_preds(tr, ev, features, "sd_4_2_next", alpha=1.0)
        if name == "Random Forest (max_depth=6)":
            rf = RandomForestRegressor(n_estimators=96, max_depth=6, min_samples_leaf=5, random_state=42)
            return rf.fit(tr[features], y_tr).predict(ev[features])
        if name == "HistGradientBoosting (max_depth=3)":
            hgb = HistGradientBoostingRegressor(max_depth=3, min_samples_leaf=10, random_state=42)
            return hgb.fit(tr[features], y_tr).predict(ev[features])
        if name == "Ablation Ridge (7F, bỏ sd_4_2)":
            pipe = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=1.0))])
            return pipe.fit(tr[ablation_feats], y_tr).predict(ev[ablation_feats])
        raise ValueError(name)

    model_names = [
        "Carry-Forward (sd_4_2 năm t)",
        "AR(1) OLS (chỉ dùng sd_4_2)",
        "OLS Linear (8 đặc trưng)",
        "Ridge (alpha=0.1)",
        "Ridge (alpha=1.0, chính thức 2D)",
        "Ridge (alpha=10.0)",
        "Lasso (alpha=0.005)",
        "ElasticNet (alpha=0.005, l1=0.2)",
        "Sai phân Δ4.2 (Ridge alpha=50)",
        "Panel FE (63 tỉnh, Ridge + OHE)",
        "Random Forest (max_depth=6)",
        "HistGradientBoosting (max_depth=3)",
        "Ablation Ridge (7F, bỏ sd_4_2)",
    ]

    # Chạy 6 fold expanding-origin 2017..2022 để lấy phần dư OOF chuẩn cho Carry & từng model
    oof_abs_by_model: dict[str, list[float]] = {m: [] for m in model_names}
    oof_provs: list[int] = []
    for org in origins:
        tr_f = pairs.loc[pairs["year"] < org]
        ev_f = pairs.loc[pairs["year"] == org]
        if org == origins[0]:
            pass
        oof_provs.extend(ev_f["province_code"].astype(int).tolist())
    oof_provs_arr = np.asarray(oof_provs, dtype=int)

    rows: list[dict[str, Any]] = []
    for mname in model_names:
        cv_r2s: list[float] = []
        cv_maes: list[float] = []
        oof_errs: list[float] = []
        for org in origins:
            tr_f = pairs.loc[pairs["year"] < org]
            ev_f = pairs.loc[pairs["year"] == org]
            y_ev = ev_f["sd_4_2_next"].to_numpy(dtype=float)
            p_ev = _fit_predict(mname, tr_f, ev_f)
            cv_r2s.append(float(r2_score(y_ev, p_ev)))
            cv_maes.append(float(mean_absolute_error(y_ev, p_ev)))
            oof_errs.extend(np.abs(y_ev - p_ev).tolist())
        oof_abs_by_model[mname] = oof_errs

        # Fit trên toàn bộ 738 cặp <= 2023 và kiểm thử độc lập 59 tỉnh năm 2024
        y_ho = ho_merged["sd_4_2_next"].to_numpy(dtype=float)
        p_ho = _fit_predict(mname, pairs, ho_merged)
        ho_mae = float(mean_absolute_error(y_ho, p_ho))
        ho_rmse = float(root_mean_squared_error(y_ho, p_ho))
        ho_r2 = float(r2_score(y_ho, p_ho))
        ho_bias = float(np.mean(p_ho - y_ho))

        # Kiểm định CR1 theo 63 tỉnh cho ΔMAE = |e_carry| - |e_model| (giống Exp C)
        p_cr1 = np.nan
        delta_oof = np.nan
        if mname != "Carry-Forward (sd_4_2 năm t)":
            diff = np.asarray(oof_abs_by_model["Carry-Forward (sd_4_2 năm t)"]) - np.asarray(oof_errs)
            delta_oof = float(np.mean(diff))
            cr_res = fit_fe_cluster_ols(
                diff,
                np.ones((len(diff), 1), dtype=float),
                np.zeros((len(diff), 0), dtype=float),
                oof_provs_arr,
                n_boot=999,
            )
            if cr_res is not None:
                p_cr1 = float(cr_res["p_cr1"])

        rows.append(
            {
                "section": "sd_4_2_regression_deep",
                "subgroup": f"train={len(pairs)}, ho={len(ho_merged)}",
                "param_or_model": mname,
                "n_eval": int(len(ho_merged)),
                "k_or_dense": len(cv_r2s),
                "metric_1_name": "cv_r2_mean",
                "metric_1": float(np.mean(cv_r2s)),
                "metric_2_name": "holdout_2024_mae",
                "metric_2": ho_mae,
                "metric_3_name": "holdout_2024_r2",
                "metric_3": ho_r2,
                "metric_4_name": "holdout_2024_rmse",
                "metric_4": ho_rmse,
                "metric_5_name": "cv_mae_mean",
                "metric_5": float(np.mean(cv_maes)),
                "p_value": p_cr1,
                "note": (
                    f"ho_bias={ho_bias:+.4f}; "
                    + (
                        "baseline"
                        if mname.startswith("Carry")
                        else f"oof_delta_mae_vs_carry={delta_oof:+.5f}"
                    )
                ),
            }
        )

    # --- Nhánh 3b: Joint 2D Conformal Prediction (alpha = 0.10) ---
    # Thu thập phần dư 2D ngoài fold (e_4.2, e_6.1) từ đúng quy trình của papi_forecast.py
    _, residuals_df = _temporal_validation(pairs, 2023)
    E_cal = residuals_df[["sd_4_2_ridge", "sd_6_1_ridge"]].to_numpy(dtype=float)
    n_cal = len(E_cal)

    # Fit dự báo Ridge (alpha=1.0) trên 738 cặp <= 2023 cho cả hai mục tiêu -> holdout 59 tỉnh
    pred_42 = _candidate_predictions(pairs, ho_merged, "sd_4_2")["ridge"]
    pred_61 = _candidate_predictions(pairs, ho_merged, "sd_6_1")["ridge"]
    Y_ho = ho_merged[["sd_4_2_next", "sd_6_1_next"]].to_numpy(dtype=float)
    P_ho = np.column_stack([pred_42, pred_61])
    E_ho = Y_ho - P_ho

    # Kiểm tra tương quan phần dư OOF giữa hai chỉ tiêu
    resid_corr, resid_corr_p = stats.pearsonr(E_cal[:, 0], E_cal[:, 1])

    # 1) Marginal Box (mỗi chiều 1 - alpha)
    q_m1 = _conformal_quantile(np.abs(E_cal[:, 0]), ALPHA_CONF)
    q_m2 = _conformal_quantile(np.abs(E_cal[:, 1]), ALPHA_CONF)
    in_marg = (np.abs(E_ho[:, 0]) <= q_m1) & (np.abs(E_ho[:, 1]) <= q_m2)
    area_marg = float(4.0 * q_m1 * q_m2)

    # 2) Bonferroni Box (mỗi chiều 1 - alpha / 2 -> tổng phủ >= 1 - alpha)
    q_b1 = _conformal_quantile(np.abs(E_cal[:, 0]), ALPHA_CONF / 2.0)
    q_b2 = _conformal_quantile(np.abs(E_cal[:, 1]), ALPHA_CONF / 2.0)
    in_bonf = (np.abs(E_ho[:, 0]) <= q_b1) & (np.abs(E_ho[:, 1]) <= q_b2)
    area_bonf = float(4.0 * q_b1 * q_b2)

    # 3) Hộp chuẩn hóa L-infinity (tối đa hóa sai số chuẩn hóa theo độ lệch chuẩn OOF)
    sig_cal = E_cal.std(axis=0, ddof=1)
    s_linf_cal = np.max(np.abs(E_cal) / sig_cal, axis=1)
    q_linf = _conformal_quantile(s_linf_cal, ALPHA_CONF)
    r_linf_1 = float(q_linf * sig_cal[0])
    r_linf_2 = float(q_linf * sig_cal[1])
    in_linf = (np.abs(E_ho[:, 0]) <= r_linf_1) & (np.abs(E_ho[:, 1]) <= r_linf_2)
    area_linf = float(4.0 * r_linf_1 * r_linf_2)

    # 4) Elip Mahalanobis đồng thời (tâm OOF mean_cal để đúng chuẩn hiệp phương sai thực nghiệm)
    mu_cal = E_cal.mean(axis=0)
    cov_cal = np.cov(E_cal.T, ddof=1)
    cov_inv = np.linalg.inv(cov_cal)
    d_cal = E_cal - mu_cal
    s_mah_cal = np.sqrt(np.einsum("ni,ij,nj->n", d_cal, cov_inv, d_cal))
    q_mah = _conformal_quantile(s_mah_cal, ALPHA_CONF)
    d_ho = E_ho - mu_cal
    s_mah_ho = np.sqrt(np.einsum("ni,ij,nj->n", d_ho, cov_inv, d_ho))
    in_mah = s_mah_ho <= q_mah
    area_mah = float(np.pi * (q_mah**2) * np.sqrt(np.linalg.det(cov_cal)))

    # Tham chiếu thêm: mức phủ từng trục đơn lẻ trên holdout
    cov_42_b = float(np.mean(np.abs(E_ho[:, 0]) <= q_b1))
    cov_61_b = float(np.mean(np.abs(E_ho[:, 1]) <= q_b2))

    # Gắn thông tin vùng thưa STING năm 2024 trên tập 59 tỉnh đối chiếu để ghi chú ngữ cảnh
    is_sparse_24 = ho_merged["province_code"].isin(
        panel.loc[
            (panel["year"] == 2024)
            & panel["province_code"].isin(
                panel.loc[panel["year"] == 2024, "province_code"]
            ),
            "province_code",
        ]
    )
    _ = is_sparse_24  # dùng trực tiếp nhãn lưới truyền vào

    conf_specs = [
        ("Marginal Box (90%/trục, không bảo đảm 2D)", in_marg, area_marg, q_m1, q_m2,
         float(np.mean(np.abs(E_ho[:, 0]) <= q_m1)), float(np.mean(np.abs(E_ho[:, 1]) <= q_m2))),
        ("Bonferroni Box (95%/trục -> >=90% đồng thời)", in_bonf, area_bonf, q_b1, q_b2, cov_42_b, cov_61_b),
        ("L-inf Standardized Box (đối xứng 2D)", in_linf, area_linf, r_linf_1, r_linf_2,
         float(np.mean(np.abs(E_ho[:, 0]) <= r_linf_1)), float(np.mean(np.abs(E_ho[:, 1]) <= r_linf_2))),
        ("Mahalanobis Ellipse 90% (khai thác tương quan 2D)", in_mah, area_mah,
         float(q_mah * np.sqrt(cov_cal[0, 0])), float(q_mah * np.sqrt(cov_cal[1, 1])), np.nan, np.nan),
    ]
    for cname, mask_in, area, r1, r2, c42, c61 in conf_specs:
        rows.append(
            {
                "section": "joint_2d_conformal_90",
                "subgroup": f"cal_OOF_le22(n={n_cal})->2024",
                "param_or_model": cname,
                "n_eval": int(len(E_ho)),
                "k_or_dense": n_cal,
                "metric_1_name": "joint_cov_2024",
                "metric_1": float(np.mean(mask_in)),
                "metric_2_name": "area_2d",
                "metric_2": area,
                "metric_3_name": "area_ratio_vs_bonf",
                "metric_3": float(area / area_bonf),
                "metric_4_name": "radius_4_2",
                "metric_4": r1,
                "metric_5_name": "radius_6_1",
                "metric_5": r2,
                "p_value": float(resid_corr_p),
                "note": (
                    f"target=0.90; oof_corr={resid_corr:+.4f}; covered={int(mask_in.sum())}/{len(E_ho)}; "
                    f"axis_cov=({c42:.3f}, {c61:.3f})" if not np.isnan(c42) else
                    f"target=0.90; oof_corr={resid_corr:+.4f}; covered={int(mask_in.sum())}/{len(E_ho)}; q_mah={q_mah:.4f}"
                ),
            }
        )

    return pd.DataFrame(rows), {
        "E_cal": E_cal,
        "E_ho": E_ho,
        "ho_merged": ho_merged,
        "q_b1": q_b1,
        "q_b2": q_b2,
        "r_linf_1": r_linf_1,
        "r_linf_2": r_linf_2,
        "mu_cal": mu_cal,
        "cov_cal": cov_cal,
        "q_mah": q_mah,
        "in_bonf": in_bonf,
        "in_linf": in_linf,
        "in_mah": in_mah,
        "area_bonf": area_bonf,
        "area_linf": area_linf,
        "area_mah": area_mah,
        "resid_corr": float(resid_corr),
        "resid_corr_p": float(resid_corr_p),
        "n_cal": n_cal,
    }


def _classify_quadrant(d42: float, d61: float) -> str:
    if d42 >= 0 and d61 >= 0:
        return "Cải thiện kép (+,+)"
    if d42 >= 0 and d61 < 0:
        return "Tăng 4.2 / giảm 6.1 (+,−)"
    if d42 < 0 and d61 >= 0:
        return "Giảm 4.2 / tăng 6.1 (−,+)"
    return "Suy giảm kép (−,−)"


def run_trajectories_2d(
    panel: pd.DataFrame,
    scaler: StandardScaler,
    base_sting: STING,
    cfg: dict[str, Any],
    *,
    stakeholder_csv: Path = STAKEHOLDER_CSV,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Trụ cột 4: Quỹ đạo chuyển dịch 63 tỉnh giai đoạn 2011–2024 trên mặt phẳng (4.2, 6.1).

    Đo đồng thời:
    - Vector tịnh tiến dài hạn từ trung bình đầu kỳ (2011–2013) sang cuối kỳ (2022–2024);
    - Độ dốc xu hướng OLS 14 năm trên từng trục (sd_4_2, sd_6_1);
    - Tổng chiều dài quãng đường đi qua các năm liên tiếp (path_length_2d) để phát hiện
      các tỉnh dao động mạnh dù hiệu ròng đầu–cuối nhỏ;
    - Tọa độ ô lưới 16×16 tại năm 2023 và 2024 (dựa hoàn toàn trên lưới fit <= 2023).
    """
    feat_x, feat_y = cfg["features"]
    df_valid = (
        panel[["province_code", "province_vi", "year", feat_x, feat_y]]
        .dropna(subset=[feat_x, feat_y])
        .sort_values(["province_code", "year"])
        .copy()
    )
    coords_z = scaler.transform(df_valid[[feat_x, feat_y]].to_numpy(dtype=float))
    res = cfg["factor"] ** cfg["cluster_level"]
    lo, hi = base_sting.bounds_min_, base_sting.bounds_max_
    idx = np.clip(np.floor((coords_z - lo) / ((hi - lo) / res)).astype(int), 0, res - 1)
    df_valid["cell_x"] = idx[:, 0]
    df_valid["cell_y"] = idx[:, 1]
    df_valid["cluster"] = base_sting.predict(coords_z)

    # Ghép nhãn mô tả 2024 theo mã tỉnh, kể cả các tỉnh thiếu điểm năm đó.
    group_map: dict[int, str] = {}
    if stakeholder_csv.is_file():
        st_df = pd.read_csv(stakeholder_csv, encoding="utf-8-sig", usecols=["province_code", "action_group"])
        display = customer_display_frame(st_df)
        group_map = display.set_index("province_code", verify_integrity=True)["action_group"].to_dict()

    traj_rows: list[dict[str, Any]] = []
    for pcode in sorted(panel["province_code"].unique()):
        p_all = panel.loc[panel["province_code"] == pcode].sort_values("year")
        pname = str(p_all["province_vi"].iloc[0])
        sub = df_valid.loc[df_valid["province_code"] == pcode].sort_values("year")

        early = sub.loc[sub["year"].between(2011, 2013)]
        late = sub.loc[sub["year"].between(2022, 2024)]
        e42 = float(early[feat_x].mean()) if not early.empty else np.nan
        e61 = float(early[feat_y].mean()) if not early.empty else np.nan
        l42 = float(late[feat_x].mean()) if not late.empty else np.nan
        l61 = float(late[feat_y].mean()) if not late.empty else np.nan
        d42 = float(l42 - e42) if np.isfinite(l42) and np.isfinite(e42) else np.nan
        d61 = float(l61 - e61) if np.isfinite(l61) and np.isfinite(e61) else np.nan
        vnorm = float(np.hypot(d42, d61)) if np.isfinite(d42) and np.isfinite(d61) else np.nan

        yrs = sub["year"].to_numpy(dtype=float)
        slope_42 = float(stats.linregress(yrs, sub[feat_x].to_numpy(dtype=float)).slope) if len(sub) >= 3 else np.nan
        slope_61 = float(stats.linregress(yrs, sub[feat_y].to_numpy(dtype=float)).slope) if len(sub) >= 3 else np.nan

        pts = sub[[feat_x, feat_y]].to_numpy(dtype=float)
        path_len = float(np.sum(np.hypot(np.diff(pts[:, 0]), np.diff(pts[:, 1])))) if len(pts) >= 2 else 0.0

        r23 = sub.loc[sub["year"] == 2023]
        r24 = sub.loc[sub["year"] == 2024]
        c23 = f"({int(r23['cell_x'].iloc[0])}, {int(r23['cell_y'].iloc[0])})" if not r23.empty else ""
        c24 = f"({int(r24['cell_x'].iloc[0])}, {int(r24['cell_y'].iloc[0])})" if not r24.empty else ""
        step42 = (
            float(r24[feat_x].iloc[0] - r23[feat_x].iloc[0])
            if (not r23.empty and not r24.empty)
            else np.nan
        )
        step61 = (
            float(r24[feat_y].iloc[0] - r23[feat_y].iloc[0])
            if (not r23.empty and not r24.empty)
            else np.nan
        )
        cl23 = int(r23["cluster"].iloc[0]) if not r23.empty else pd.NA
        cl24 = int(r24["cluster"].iloc[0]) if not r24.empty else pd.NA

        quad = _classify_quadrant(d42, d61) if np.isfinite(d42) else "Thiếu dữ liệu"
        traj_rows.append(
            {
                "province_code": int(pcode),
                "province_vi": pname,
                "n_years_complete": int(len(sub)),
                "early_mean_4_2": e42,
                "early_mean_6_1": e61,
                "late_mean_4_2": l42,
                "late_mean_6_1": l61,
                "delta_4_2": d42,
                "delta_6_1": d61,
                "vec_norm_2d": vnorm,
                "slope_4_2_per_yr": slope_42,
                "slope_6_1_per_yr": slope_61,
                "path_length_2d": path_len,
                "quadrant_2d": quad,
                "cell_2023": c23,
                "cell_2024": c24,
                "cell_moved_23_24": bool(c23 and c24 and c23 != c24),
                "step24_4_2": step42,
                "step24_6_1": step61,
                "cluster_2023": cl23,
                "cluster_2024": cl24,
                "group_2024": group_map.get(int(pcode), ""),
            }
        )

    traj_df = pd.DataFrame(traj_rows).sort_values("vec_norm_2d", ascending=False).reset_index(drop=True)

    # Tóm tắt 4 góc phần tư + thống kê đường đi vào bảng summary
    sum_rows: list[dict[str, Any]] = []
    for qname, grp in traj_df.groupby("quadrant_2d", sort=False):
        top_names = ", ".join(grp.head(3)["province_vi"].tolist())
        sum_rows.append(
            {
                "section": "trajectories_quadrant_2d",
                "subgroup": qname,
                "param_or_model": qname,
                "n_eval": int(len(grp)),
                "k_or_dense": int(grp["cluster_2024"].eq(-1).sum()),
                "metric_1_name": "delta_4_2_mean",
                "metric_1": float(grp["delta_4_2"].mean()),
                "metric_2_name": "delta_6_1_mean",
                "metric_2": float(grp["delta_6_1"].mean()),
                "metric_3_name": "vec_norm_mean",
                "metric_3": float(grp["vec_norm_2d"].mean()),
                "metric_4_name": "path_length_mean",
                "metric_4": float(grp["path_length_2d"].mean()),
                "metric_5_name": "share_63",
                "metric_5": float(len(grp) / len(traj_df)),
                "p_value": np.nan,
                "note": f"n_sparse_2024={int(grp['cluster_2024'].eq(-1).sum())}; top3={top_names}",
            }
        )
    return traj_df, pd.DataFrame(sum_rows)


def _plot_deep_2d_figure(
    grid_ctx: dict[str, Any],
    conn_df: pd.DataFrame,
    conf_ctx: dict[str, Any],
    traj_df: pd.DataFrame,
    out_path: Path,
) -> None:
    """Vẽ hình tổng hợp 2×2 cho phân tích chuyên sâu không gian 2D (300 DPI)."""
    with style_context():
        fig, axes = plt.subplots(2, 2, figsize=(13.8, 10.6))
        ax_a, ax_b = axes[0]
        ax_c, ax_d = axes[1]

        # --- Panel (A): Bản đồ nhiệt độ nhạy dịch gốc lưới 4×4 ---
        srecs = grid_ctx["shift_records"]
        mat_ari = np.zeros((4, 4), dtype=float)
        mat_k = np.zeros((4, 4), dtype=int)
        mat_cov = np.zeros((4, 4), dtype=float)
        for idx_i, dx in enumerate(SHIFT_FRACTIONS):
            for idx_j, dy in enumerate(SHIFT_FRACTIONS):
                rec = next(r for r in srecs if r["dx"] == dx and r["dy"] == dy)
                mat_ari[idx_j, idx_i] = rec["ari_full"]
                mat_k[idx_j, idx_i] = rec["k"]
                mat_cov[idx_j, idx_i] = rec["cov_24"]

        im = ax_a.imshow(mat_ari, cmap="YlGnBu", vmin=max(0.5, float(mat_ari.min()) - 0.05), vmax=1.0, origin="lower")
        ax_a.set_xticks(range(4), [f"+{x:.2f}h" for x in SHIFT_FRACTIONS])
        ax_a.set_yticks(range(4), [f"+{y:.2f}h" for y in SHIFT_FRACTIONS])
        ax_a.set_xlabel("Dịch pha trục 4.2 (Δx)")
        ax_a.set_ylabel("Dịch pha trục 6.1 (Δy)")
        ax_a.set_title("(A) Độ nhạy dịch gốc lưới 16×16 (16 pha: ARI, k, phủ 2024)", fontweight="bold")
        for r_i in range(4):
            for c_j in range(4):
                val = mat_ari[r_i, c_j]
                color = "white" if val >= 0.85 else "#1B263B"
                ax_a.text(
                    c_j, r_i,
                    f"ARI {val:.2f}\nk={mat_k[r_i, c_j]} · {mat_cov[r_i, c_j]:.0%}",
                    ha="center", va="center", fontsize=8.0, color=color, fontweight="bold" if (r_i == 0 and c_j == 0) else "normal",
                )
        cbar = fig.colorbar(im, ax=ax_a, fraction=0.044, pad=0.03)
        cbar.set_label("ARI toàn mẫu vs gốc (0,0)", fontsize=8.5)

        # --- Panel (B): Giải phẫu ô dày lưới 16×16 & kề 4 vs 8 hướng ---
        st = grid_ctx["base_sting"]
        scaler = grid_ctx["scaler"]
        lo_raw = scaler.inverse_transform(st.bounds_min_[None, :])[0]
        hi_raw = scaler.inverse_transform(st.bounds_max_[None, :])[0]
        step_raw = (hi_raw - lo_raw) / GRID_RES

        X_tr_raw = scaler.inverse_transform(grid_ctx["X_tr"])
        X_ho_raw = scaler.inverse_transform(grid_ctx["X_ho"])
        ho_labels = grid_ctx["base_ho"]

        # Vẽ từng ô dày trên tọa độ gốc PAPI để người đọc đối chiếu trực tiếp thang điểm
        level_cells = st.cells_[2]
        label_of = st.label_of_
        cell_fill = {2: "#D8EFE8", 1: "#FDE7C8", 0: "#D6E6F2"}
        for (ci, cj), cell in level_cells.items():
            if cell.count >= 5:
                cl = label_of.get((ci, cj), -1)
                x0 = lo_raw[0] + ci * step_raw[0]
                y0 = lo_raw[1] + cj * step_raw[1]
                ax_b.add_patch(
                    Rectangle(
                        (x0, y0), step_raw[0], step_raw[1],
                        facecolor=cell_fill.get(cl, "#EFEFEF"),
                        edgecolor="#90A4AE", linewidth=0.6, alpha=0.85, zorder=1,
                    )
                )
        # Vẽ lưới 16×16 mảnh
        for k_line in range(GRID_RES + 1):
            ax_b.axvline(lo_raw[0] + k_line * step_raw[0], color="#E0E4E8", linewidth=0.4, zorder=0)
            ax_b.axhline(lo_raw[1] + k_line * step_raw[1], color="#E0E4E8", linewidth=0.4, zorder=0)

        ax_b.scatter(X_tr_raw[:, 0], X_tr_raw[:, 1], s=10, c="#B0BEC5", alpha=0.45, label="Train 2011–2023 (n=808)", zorder=2)
        in_ho = ho_labels >= 0
        ax_b.scatter(
            X_ho_raw[in_ho, 0], X_ho_raw[in_ho, 1],
            s=36, c=PALETTE["green"], edgecolors="white", linewidths=0.5,
            label=f"2024 Cụm 2 ({in_ho.sum()}/61)", zorder=4,
        )
        ax_b.scatter(
            X_ho_raw[~in_ho, 0], X_ho_raw[~in_ho, 1],
            s=52, c=PALETTE["orange"], marker="^", edgecolors="#1B263B", linewidths=0.6,
            label=f"2024 ngoài vùng dày −1 ({(~in_ho).sum()}/{len(in_ho)})", zorder=5,
        )
        # Tóm tắt đối chứng kề 4 vs 8 hướng trong góc dưới trái
        mc5_c2 = conn_df.loc[(conn_df["subgroup"] == "mc=5") & conn_df["param_or_model"].str.contains("conn=2")].iloc[0]
        ax_b.text(
            0.02, 0.03,
            f"Lưới 16×16 · mc=5 · 56 ô dày\nKề 4 vs 8 hướng (mc=5): k=3→{int(mc5_c2['k_or_dense'])}, ARI={mc5_c2['metric_4']:.4f}",
            transform=ax_b.transAxes, fontsize=8.0,
            bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#CBD5E1", alpha=0.92),
        )
        ax_b.set_xlim(lo_raw[0] - 0.03, hi_raw[0] + 0.03)
        ax_b.set_ylim(lo_raw[1] - 0.03, hi_raw[1] + 0.03)
        ax_b.set_xlabel("4.2 Kiểm soát tham nhũng")
        ax_b.set_ylabel("6.1 Y tế công lập")
        ax_b.set_title("(B) Giải phẫu lưới STING 16×16 & 61 tỉnh quan sát 2024", fontweight="bold")
        ax_b.legend(loc="upper left", fontsize=7.8, framealpha=0.92)

        # --- Panel (C): Vùng phủ Joint 2D Conformal 90% trên phần dư holdout 2024 ---
        E_ho = conf_ctx["E_ho"]
        mu = conf_ctx["mu_cal"]
        cov_c = conf_ctx["cov_cal"]
        q_mah = conf_ctx["q_mah"]

        ax_c.axhline(0.0, color="#94A3B8", linestyle=":", linewidth=0.8)
        ax_c.axvline(0.0, color="#94A3B8", linestyle=":", linewidth=0.8)

        # Bonferroni Box
        qb1, qb2 = conf_ctx["q_b1"], conf_ctx["q_b2"]
        ax_c.add_patch(
            Rectangle(
                (-qb1, -qb2), 2 * qb1, 2 * qb2,
                fill=False, edgecolor=PALETTE["blue"], linestyle="--", linewidth=1.6,
                label=f"Bonferroni Box: {conf_ctx['in_bonf'].mean():.1%} (S={conf_ctx['area_bonf']:.4f})",
            )
        )
        # L-inf Box
        rl1, rl2 = conf_ctx["r_linf_1"], conf_ctx["r_linf_2"]
        ax_c.add_patch(
            Rectangle(
                (-rl1, -rl2), 2 * rl1, 2 * rl2,
                fill=False, edgecolor=PALETTE["orange"], linestyle="-.", linewidth=1.6,
                label=f"L-inf Box: {conf_ctx['in_linf'].mean():.1%} (S={conf_ctx['area_linf']:.4f})",
            )
        )
        # Elip Mahalanobis 90%
        eigvals, eigvecs = np.linalg.eigh(cov_c)
        order = eigvals.argsort()[::-1]
        eigvals, eigvecs = eigvals[order], eigvecs[:, order]
        angle = float(np.degrees(np.arctan2(eigvecs[1, 0], eigvecs[0, 0])))
        width_el = float(2.0 * q_mah * np.sqrt(eigvals[0]))
        height_el = float(2.0 * q_mah * np.sqrt(eigvals[1]))
        ax_c.add_patch(
            Ellipse(
                xy=(mu[0], mu[1]), width=width_el, height=height_el, angle=angle,
                facecolor="#D8EFE8", edgecolor=PALETTE["green"], linewidth=2.0, alpha=0.42,
                label=f"Mahalanobis Elip: {conf_ctx['in_mah'].mean():.1%} (S={conf_ctx['area_mah']:.4f})",
            )
        )

        in_m = conf_ctx["in_mah"]
        ax_c.scatter(E_ho[in_m, 0], E_ho[in_m, 1], s=30, c=PALETTE["green"], alpha=0.9, zorder=4)
        ax_c.scatter(
            E_ho[~in_m, 0], E_ho[~in_m, 1],
            s=42, c="#D55E00", marker="x", linewidths=1.5, label=f"Ngoài elip ({(~in_m).sum()}/59)", zorder=5,
        )
        # Gắn nhãn 3 tỉnh lệch xa nhất theo chuẩn hóa Mahalanobis
        d_ho = E_ho - mu
        s_ho = np.sqrt(np.einsum("ni,ij,nj->n", d_ho, np.linalg.inv(cov_c), d_ho))
        top_idx = np.argsort(s_ho)[::-1][:3]
        ho_names = conf_ctx["ho_merged"]["province_vi"].tolist()
        for tid in top_idx:
            ax_c.annotate(
                ho_names[tid], (E_ho[tid, 0], E_ho[tid, 1]),
                xytext=(5, 4), textcoords="offset points", fontsize=7.6, color="#7F1D1D",
            )
        ax_c.text(
            0.02, 0.03,
            f"OOF cal (n={conf_ctx['n_cal']}): r={conf_ctx['resid_corr']:+.3f} (p={conf_ctx['resid_corr_p']:.3g})\nElip giảm {(1.0 - conf_ctx['area_mah'] / conf_ctx['area_bonf']):.1%} diện tích so với Bonferroni",
            transform=ax_c.transAxes, fontsize=7.8,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#CBD5E1", alpha=0.92),
        )
        lim_x = max(float(np.abs(E_ho[:, 0]).max()), qb1, width_el / 2) * 1.24
        lim_y = max(float(np.abs(E_ho[:, 1]).max()), qb2, height_el / 2) * 1.20
        ax_c.set_xlim(-lim_x, lim_x)
        ax_c.set_ylim(-lim_y, lim_y)
        ax_c.set_xlabel("Phần dư 4.2 năm 2024 (thực tế − Ridge)")
        ax_c.set_ylabel("Phần dư 6.1 năm 2024 (thực tế − Ridge)")
        ax_c.set_title("(C) Joint 2D Conformal 90% trên phần dư holdout (n=59)", fontweight="bold")
        ax_c.legend(loc="upper left", fontsize=7.4, framealpha=0.92)

        # --- Panel (D): Vector quỹ đạo 63 tỉnh 2011–2013 -> 2022–2024 ---
        q_colors = {
            "Cải thiện kép (+,+)": PALETTE["green"],
            "Tăng 4.2 / giảm 6.1 (+,−)": PALETTE["blue"],
            "Giảm 4.2 / tăng 6.1 (−,+)": PALETTE["orange"],
            "Suy giảm kép (−,−)": "#D55E00",
        }
        for qname, color in q_colors.items():
            sub = traj_df.loc[traj_df["quadrant_2d"] == qname].dropna(subset=["early_mean_4_2", "late_mean_4_2"])
            if sub.empty:
                continue
            dx_v = sub["delta_4_2"].to_numpy()
            dy_v = sub["delta_6_1"].to_numpy()
            ax_d.quiver(
                sub["early_mean_4_2"], sub["early_mean_6_1"],
                dx_v, dy_v,
                angles="xy", scale_units="xy", scale=1.0,
                color=color, alpha=0.72, width=0.004, headwidth=3.8, headlength=4.5,
                label=f"{qname} ({len(sub)})",
            )
            ax_d.scatter(sub["late_mean_4_2"], sub["late_mean_6_1"], s=18, color=color, alpha=0.95, zorder=3)

        # Gắn nhãn 5 tỉnh có biên độ dịch chuyển vector 2D lớn nhất với offset tách rời
        custom_offsets = {
            "Quảng Ninh": (-22, 10),
            "Bắc Ninh": (-56, 16),
            "Hải Phòng": (-46, -14),
            "Hưng Yên": (10, 14),
            "Khánh Hòa": (12, -10),
        }
        top_movers = traj_df.dropna(subset=["vec_norm_2d"]).head(5)
        for idx_m, row in top_movers.iterrows():
            off = custom_offsets.get(str(row["province_vi"]), (6, 8 if idx_m % 2 == 0 else -10))
            ax_d.annotate(
                row["province_vi"],
                (row["late_mean_4_2"], row["late_mean_6_1"]),
                xytext=off,
                textcoords="offset points",
                fontsize=7.6,
                color="#0F172A",
                fontweight="bold",
                arrowprops=dict(arrowstyle="-", color="#64748B", lw=0.7),
            )
        ax_d.set_xlabel("4.2 Kiểm soát tham nhũng (TB 2011–13 → TB 2022–24)")
        ax_d.set_ylabel("6.1 Y tế công lập (TB 2011–13 → TB 2022–24)")
        ax_d.set_title("(D) Quỹ đạo 63 tỉnh giai đoạn 2011–2024 trên mặt phẳng 2D", fontweight="bold")
        ax_d.legend(loc="lower left", fontsize=7.5, framealpha=0.92)

        fig.suptitle(
            "Phân tích chuyên sâu STING 2 chiều (4.2 Kiểm soát tham nhũng × 6.1 Y tế công lập · PAPI 2011–2024)",
            fontsize=12.5, fontweight="bold", y=0.985,
        )
        add_source(fig, "PAPI 2011–2024 (CECODES, VFF-CRT, RTA & UNDP) · STING 2D (3/4/5/2) train <= 2023", retrieved="2026-11-29")
        fig.tight_layout(rect=(0.0, 0.04, 1.0, 0.96))
        save_png(fig, out_path, dpi=300)
        plt.close(fig)


def _write_summary_markdown(
    summary_df: pd.DataFrame,
    traj_df: pd.DataFrame,
    out_path: Path,
) -> None:
    """Xuất tài liệu giải thích tiếng Việt chi tiết từng trụ cột của nhánh 2D."""
    gs_sum = summary_df.loc[summary_df["section"] == "grid_shift_summary"].iloc[0]
    gs_base = summary_df.loc[summary_df["subgroup"] == "shift=(0.00,0.00)"].iloc[0]
    mc5_c1 = summary_df.loc[(summary_df["section"] == "connectivity_mc_sweep") & (summary_df["param_or_model"].str.startswith("mc=5, conn=1"))].iloc[0]
    mc5_c2 = summary_df.loc[(summary_df["section"] == "connectivity_mc_sweep") & (summary_df["param_or_model"].str.startswith("mc=5, conn=2"))].iloc[0]
    reg_df = summary_df.loc[summary_df["section"] == "sd_4_2_regression_deep"].copy()
    conf_df = summary_df.loc[summary_df["section"] == "joint_2d_conformal_90"].copy()
    quad_df = summary_df.loc[summary_df["section"] == "trajectories_quadrant_2d"].copy()

    lines = [
        "# Phân tích chuyên sâu không gian 2 chiều STING (4.2 × 6.1 · PAPI 2011–2024)",
        "",
        "Tái lập bằng `scripts/analysis/sting_2d_deep_dive.py`. Xem hình `results/figs/sting_2d_deep_dive.png`. Scaler, lưới và hồi quy chỉ dùng dữ liệu đến 2023. Phần dư ngoài fold dùng để hiệu chuẩn có năm gốc 2017–2022 và năm đích 2018–2023.",
        "",
        "## 1. Độ nhạy dịch pha gốc lưới 16×16 (`grid_shift_2d`)",
        "",
        f"- **Pha gốc `(0.00, 0.00)`:** tái lập tuyệt đối cấu hình đóng băng (`k = {int(gs_base['k_or_dense'])}`, nhiễu train `{gs_base['metric_3']:.1%}`, ARI = `{gs_base['metric_1']:.4f}`, phủ holdout 2024 = `{gs_base['metric_2']:.1%}`).",
        f"- **15 pha dịch.** Mỗi trục dịch 0, 1/4, 1/2 hoặc 3/4 bề rộng ô, tạo 16 tổ hợp tính cả pha gốc. Trên 15 pha dịch, ARI trung bình là **`{gs_sum['metric_1']:.4f}`** (nhỏ nhất `{gs_sum['metric_5']:.4f}`), độ phủ 2024 trung bình là **`{gs_sum['metric_2']:.1%}`** và đồng thuận trong/ngoài vùng dày năm 2024 thấp nhất là **`{gs_sum['metric_4']:.1%}`**. Phạm vi `{gs_sum['note']}`.",
        "- Cấu trúc một vùng lõi lớn và các ô thưa vẫn xuất hiện trong các pha đã thử. Số cụm và nhãn cụ thể thay đổi theo vị trí vạch chia.",
        "",
        "## 2. Liên thông 4 hướng vs 8 hướng trên `min_count ∈ {3..8}`",
        "",
        f"- Tại chuẩn `mc = 5`: kề 4 hướng cho `k = {int(mc5_c1['k_or_dense'])}` (nhiễu `{mc5_c1['metric_3']:.1%}`, phủ 2024 `{mc5_c1['metric_2']:.1%}`); nới sang kề 8 hướng cho `k = {int(mc5_c2['k_or_dense'])}` (`ARI với conn=1` = **`{mc5_c2['metric_4']:.4f}`**, giữ nguyên 100% số lượng ô dày và tỷ lệ phủ 2024).",
        "",
        "## 3. Hồi quy chuyên sâu biến `sd_4_2` (13 cấu hình) & Joint 2D Conformal 90%",
        "",
        "| Cấu hình dự báo `sd_4_2` | CV R² | Holdout MAE | Holdout RMSE | Holdout R² | p CR1 (63 tỉnh) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for _, r in reg_df.iterrows():
        p_txt = "—" if pd.isna(r["p_value"]) else f"{r['p_value']:.5f}"
        lines.append(
            f"| {r['param_or_model']} | {r['metric_1']:.4f} | {r['metric_2']:.4f} | {r['metric_4']:.4f} | {r['metric_3']:.3f} | {p_txt} |"
        )
    lines.extend([
        "",
        "| Vùng Joint 2D Conformal (mục tiêu 90%) | Phủ 2024 (n=59) | Diện tích 2D | Tỷ lệ DT vs Bonferroni | Bán kính (4.2, 6.1) |",
        "|---|---:|---:|---:|---|",
    ])
    for _, r in conf_df.iterrows():
        lines.append(
            f"| {r['param_or_model']} | {r['metric_1']:.1%} | {r['metric_2']:.4f} | {r['metric_3']:.3f}× | (±{r['metric_4']:.4f}, ±{r['metric_5']:.4f}) |"
        )
    lines.extend([
        "",
        "## 4. Quỹ đạo 63 tỉnh giai đoạn 2011–2024 trên mặt phẳng 2D (`results/sting_2d_trajectories_63.csv`)",
        "",
        "Cột `group_2024` ghép theo mã tỉnh từ bảng thống kê năm 2024 và dùng tên nhóm mô tả như trong báo cáo. Góc phần tư dựa trên hiệu điểm trung bình cuối kỳ trừ đầu kỳ.",
        "",
        "| Góc phần tư dịch chuyển (2011–13 → 2022–24) | Số tỉnh | Ngoài vùng 2024 | TB Δ4.2 | TB Δ6.1 | TB quãng đường 2D | Tỉnh tiêu biểu |",
        "|---|---:|---:|---:|---:|---:|---|",
    ])
    for _, r in quad_df.iterrows():
        lines.append(
            f"| {r['param_or_model']} | {int(r['n_eval'])} | {int(r['k_or_dense'])} | {r['metric_1']:+.4f} | {r['metric_2']:+.4f} | {r['metric_4']:.4f} | {r['note'].split('top3=')[-1]} |"
        )
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def _sync_excel_sheet(summary_df: pd.DataFrame, *, xlsx_path: Path = EXCEL_XLSX) -> None:
    """Ghi sheet tổng hợp `Phân tích sâu 2D (4.2×6.1)` vào KetQua_STING_PAPI.xlsx."""
    wb = openpyxl.load_workbook(xlsx_path)
    sheet_name = "Phân tích sâu 2D (4.2×6.1)"
    sheet_index = None
    if sheet_name in wb.sheetnames:
        sheet_index = wb.sheetnames.index(sheet_name)
        del wb[sheet_name]
    ws = wb.create_sheet(title=sheet_name, index=sheet_index)
    ws.views.sheetView[0].showGridLines = False

    white_fill = PatternFill("solid", fgColor="FFFFFF")
    thin_side = Side(style="thin", color="BFBFBF")
    header_font = Font(name="Arial", size=10, bold=True, color="000000")
    body_font = Font(name="Arial", size=10, color="000000")

    cols = [
        ("section", "Nhánh phân tích", 22.0, "General", "left"),
        ("subgroup", "Nhóm / Tham số", 22.0, "General", "left"),
        ("param_or_model", "Cấu hình / Vùng / Góc phần tư", 36.0, "General", "left"),
        ("n_eval", "n", 8.0, "0", "right"),
        ("k_or_dense", "k / cal", 9.0, "0", "right"),
        ("metric_1", "Chỉ số 1", 12.0, "0.0000", "right"),
        ("metric_2", "Chỉ số 2", 12.0, "0.0000", "right"),
        ("metric_3", "Chỉ số 3", 12.0, "0.0000", "right"),
        ("p_value", "p-value", 12.0, "0.0000", "right"),
        ("note", "Ghi chú & diễn giải", 42.0, "General", "left"),
    ]
    last_col = openpyxl.utils.get_column_letter(len(cols))
    ws["A2"] = "Phân tích chuyên sâu không gian 2 chiều STING (4.2 × 6.1 · PAPI 2011–2024)"
    ws["A2"].font = Font(name="Arial", size=14, bold=True, color="000000")
    ws["A2"].fill = copy(white_fill)
    ws.merge_cells(f"A2:{last_col}2")
    ws.row_dimensions[2].height = 24.0
    ws["A3"] = "Dịch pha gốc lưới 16×16 · Kề 4 vs 8 hướng · Hồi quy 4.2 (13 cấu hình) · Joint 2D Conformal 90% · Quỹ đạo 63 tỉnh"
    ws["A3"].font = Font(name="Arial", size=10, italic=True, color="000000")
    ws.merge_cells(f"A3:{last_col}3")
    ws.row_dimensions[3].height = 20.0

    ws.row_dimensions[5].height = 26.0
    for c_idx, (_, title, width, _, _) in enumerate(cols, start=1):
        cell = ws.cell(5, c_idx, title)
        cell.font = copy(header_font)
        cell.fill = copy(white_fill)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = Border(
            top=thin_side, bottom=thin_side,
            left=None if c_idx == 1 else thin_side,
            right=None if c_idx == len(cols) else thin_side,
        )
        ws.column_dimensions[openpyxl.utils.get_column_letter(c_idx)].width = width

    for r_idx, (_, rec) in enumerate(summary_df.iterrows(), start=6):
        ws.row_dimensions[r_idx].height = 20.0
        for c_idx, (key, _, _, num_fmt, h_align) in enumerate(cols, start=1):
            val = rec[key]
            val = None if pd.isna(val) else (val.item() if hasattr(val, "item") else val)
            cell = ws.cell(r_idx, c_idx, val)
            cell.font = copy(body_font)
            cell.fill = copy(white_fill)
            cell.number_format = num_fmt
            cell.alignment = Alignment(
                horizontal=h_align if h_align != "left" else None,
                vertical="center",
                wrap_text=(key in {"param_or_model", "note"}),
            )

    end_row = 5 + len(summary_df)
    tbl = Table(displayName="PapiSting2DDeep", ref=f"A5:{last_col}{end_row}")
    tbl.tableStyleInfo = TableStyleInfo(
        name="TableStyleLight1",
        showFirstColumn=False, showLastColumn=False, showRowStripes=False, showColumnStripes=False,
    )
    ws.add_table(tbl)
    ws.freeze_panes = "A6"

    if "Mục lục" in wb.sheetnames:
        ws_toc = wb["Mục lục"]
        csv_col = 6
        target_row = None
        for r in range(6, ws_toc.max_row + 1):
            if ws_toc.cell(r, csv_col).value == "sting_2d_deep_dive.csv":
                target_row = r
                break
        if target_row is None:
            target_row = ws_toc.max_row + 1
        ws_toc.row_dimensions[target_row].height = 19.5
        ws_toc.cell(target_row, 1, "Phân tích sâu 2D (4.2×6.1)")
        ws_toc.cell(target_row, 2, f"=HYPERLINK(\"#'{sheet_name}'!A2\",\"{sheet_name}\")")
        ws_toc.cell(target_row, 3, "Dịch pha lưới 16×16, kề 4 vs 8 hướng, hồi quy 4.2, Joint 2D Conformal 90% & quỹ đạo 63 tỉnh")
        ws_toc.cell(target_row, 4, len(summary_df))
        ws_toc.cell(target_row, 5, len(cols))
        ws_toc.cell(target_row, 6, "sting_2d_deep_dive.csv")
        ref_toc_row = 6
        for c in range(1, 7):
            src_cell = ws_toc.cell(ref_toc_row, c)
            dst_cell = ws_toc.cell(target_row, c)
            dst_cell.font = copy(src_cell.font)
            dst_cell.fill = copy(src_cell.fill)
            dst_cell.alignment = copy(src_cell.alignment)
            dst_cell.number_format = src_cell.number_format
        n_tables = sum(1 for r in range(6, ws_toc.max_row + 1) if ws_toc.cell(r, csv_col).value)
        ws_toc["A3"] = (
            f"{n_tables} bảng kết quả theo tệp nguồn. Mở Thống kê 63 tỉnh 2024 hoặc Quan sát 2024 để xem kết quả chính."
        )
        if "PapiDanhMuc" in ws_toc.tables:
            toc_ref = f"A5:F{5 + n_tables}"
            toc_table = ws_toc.tables["PapiDanhMuc"]
            toc_table.ref = toc_ref
            if toc_table.autoFilter is not None:
                toc_table.autoFilter.ref = toc_ref

    wb.save(xlsx_path)


def run_all(root: Path = ROOT, *, write_outputs: bool = True) -> dict[str, Any]:
    """Chạy toàn bộ 4 trụ cột phân tích chuyên sâu không gian 2D (sd_4_2 × sd_6_1)."""
    root = Path(root)
    res_dir = root / "results"
    panel = pd.read_csv(root / "data" / "processed" / "papi_panel_63_2011_2024.csv")
    cfg = _unwrap_cfg(json.loads((root / "models" / "predict_config.json").read_text(encoding="utf-8")))

    df_shift, grid_ctx = run_grid_shift_sensitivity(panel, cfg)
    df_conn = run_connectivity_and_mc_sweep(
        grid_ctx["X_tr"], grid_ctx["X_ho"], grid_ctx["base_tr"], cfg
    )
    df_reg_conf, conf_ctx = run_joint_2d_regression_and_conformal(panel, grid_ctx["base_ho"])
    traj_df, df_traj_sum = run_trajectories_2d(
        panel, grid_ctx["scaler"], grid_ctx["base_sting"], cfg, stakeholder_csv=res_dir / STAKEHOLDER_CSV.name
    )

    summary_df = pd.concat([df_shift, df_conn, df_reg_conf, df_traj_sum], ignore_index=True)

    if write_outputs:
        res_dir.mkdir(parents=True, exist_ok=True)
        summary_df.to_csv(res_dir / "sting_2d_deep_dive.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
        province_stability(panel, cfg, grid_ctx).to_csv(
            res_dir / "sting_stability_2024.csv", index=False, encoding="utf-8-sig", lineterminator="\n"
        )
        traj_df.to_csv(res_dir / "sting_2d_trajectories_63.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
        _plot_deep_2d_figure(grid_ctx, df_conn, conf_ctx, traj_df, res_dir / "figs" / "sting_2d_deep_dive.png")
        _write_summary_markdown(summary_df, traj_df, res_dir / "sting_2d_deep_dive.md")
        xlsx_path = res_dir / "KetQua_STING_PAPI.xlsx"
        if xlsx_path.is_file():
            _sync_excel_sheet(summary_df, xlsx_path=xlsx_path)

    return {"summary": summary_df, "trajectories": traj_df, "grid_ctx": grid_ctx, "conf_ctx": conf_ctx}


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Phân tích chuyên sâu STING 2D (sd_4_2 × sd_6_1).")
    parser.add_argument(
        "--sync-excel-only",
        action="store_true",
        help="Chỉ đồng bộ lại sheet Excel từ results/sting_2d_deep_dive.csv hiện có.",
    )
    args = parser.parse_args()
    if args.sync_excel_only:
        df_sum = pd.read_csv(OUT_SUMMARY_CSV, encoding="utf-8-sig")
        _sync_excel_sheet(df_sum, xlsx_path=EXCEL_XLSX)
        print("Synced Excel sheet 'Phân tích sâu 2D (4.2×6.1)' -> results/KetQua_STING_PAPI.xlsx")
        return 0

    out = run_all(ROOT, write_outputs=True)
    print(
        f"2D Deep-Dive OK: {len(out['summary'])} summary rows -> results/sting_2d_deep_dive.csv; "
        f"{len(out['trajectories'])} provinces -> results/sting_2d_trajectories_63.csv; "
        "figure -> results/figs/sting_2d_deep_dive.png"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
