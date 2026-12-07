"""Thí nghiệm bổ sung chuẩn mực học thuật (M1) — Đánh giá nghiêm ngặt cho PAPI × STING.

Thực hiện 5 nhóm thí nghiệm tái lập (Exp A–E), hoàn toàn không dùng dữ liệu holdout 2024
để chọn siêu tham số hay hiệu chỉnh mô hình, không ghi đè bất kỳ artifact đã công bố nào:

- Exp A (`run_exp_a_nested_cv`): Nested Temporal Cross-Validation (outer expanding
  2018–2022 và 2019–2022; inner < outer_year) đo thiên lệch lựa chọn (selection optimism)
  cho hồi quy, phân loại và độ ổn định chọn lưới STING (`predict_sweep` < outer_year).
- Exp B (`run_exp_b_calibration`): Đánh giá không phụ thuộc ngưỡng (ROC-AUC, PR-AUC cả hai
  lớp, Brier, LogLoss, ECE/MCE 10 bin), hiệu chỉnh xác suất nhân quả (Platt/Isotonic qua
  `CalibratedClassifierCV(..., ensemble=True)` + sensitivity `FrozenEstimator`), ngưỡng tối ưu
  nhân quả `tau*`, `SVC(probability=True)` có quét `gamma`, và bảng đối soát `RF n=50 vs 300`.
- Exp C (`run_exp_c_clustered_inference_and_conformal`): Suy luận sai số cặp OOF (`n=366`)
  với sai số chuẩn gộp theo 63 tỉnh (CR1), Wild Cluster Bootstrap (`B=1999`), province-block
  bootstrap (`B=2000`), kiểm định Koenker Breusch–Pagan / Shapiro–Wilk / Jarque–Bera /
  tự tương quan bậc 1 nội tỉnh, và đối chiếu Conformal thích nghi (Rolling, NexCP Weighted,
  Normalized, OOF-CQR) trên 5 gốc thời gian `2019..2023` (`2020..2024`).
- Exp D (`run_exp_d_unsupervised_and_bootstrap`): Xuất bảng đối chiếu silhouette trên mẫu
  chung (`n=631` và `n=680`), bổ sung Agglomerative (`ward/average/complete/single`, `k=2..4`)
  và GMM (`k=2..5`, `full/diag`, BIC/AIC) trên `n=808`, và bootstrap gộp 63 tỉnh (`B=200`)
  so sánh 5 thuật toán không giám sát.
- Exp E (`run_exp_e_regime_and_sting_bench`): Cửa sổ trượt `W in {3,5,7}` vs mở rộng cho
  hồi quy & STING, quét `STING.significance_z` (`None, 1.0..3.0`), và benchmark tỉa nhánh /
  tốc độ `STING.query_top_down` vs `query_rect` trên PAPI (`n=808`) và lưới `64×64` (`n=5000`).

Chạy: ``python -E scripts/analysis/academic_rigor_experiments.py``
"""
from __future__ import annotations

import itertools
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.cluster import DBSCAN, AgglomerativeClustering, KMeans
from sklearn.ensemble import (
    GradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import ElasticNet, LogisticRegression, Ridge
from sklearn.metrics import (
    adjusted_rand_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    calinski_harabasz_score,
    davies_bouldin_score,
    f1_score,
    log_loss,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    roc_auc_score,
    roc_curve,
    silhouette_score,
)
from sklearn.mixture import GaussianMixture
from sklearn.model_selection import GridSearchCV
from sklearn.naive_bayes import GaussianNB
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.svm import SVC

if str(Path(__file__).resolve().parents[2] / "src") not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
if str(Path(__file__).resolve().parents[2]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.analysis.cluster_profile import keep_mask, match_by_jaccard  # noqa: E402
from scripts.analysis.panel_inference import (  # noqa: E402
    _build_controls_matrix,
    fit_fe_cluster_ols,
)
from scripts.analysis.predict_sweep import (  # noqa: E402
    CONFIGS as SWEEP_CONFIGS,
    COV_MIN,
    K_RANGE,
    LARGEST_MAX,
    NOISE_MAX,
    candidate_pairs,
    evaluate as sweep_evaluate,
    stable_under_mc_pm1,
)
from scripts.common.fig_style import (  # noqa: E402
    PALETTE,
    add_source,
    save_png,
    style_context,
)
from scripts.common.papi_pred_common import (  # noqa: E402
    REGRESSION_FEATURES,
    REGRESSION_TARGET,
    ROOT,
    load_config,
    load_panel,
)
from scripts.supervised.predict_supervised import (  # noqa: E402
    CLASSIFICATION_SCORER,
    FIG_EXTRA,
    FIG_RETRIEVED,
    FIG_SOURCE,
    HOLDOUT_YEAR,
    SEED,
    build_classification_pairs,
    build_regression_pairs,
    fit_sting_labeler,
)
from scripts.supervised.regression_deep_analysis import conformal_quantile  # noqa: E402
from scripts.supervised.supervised_depth import attach_pair_codes  # noqa: E402
from sting import STING  # noqa: E402

RESULTS = ROOT / "results"
FIGS = RESULTS / "figs"
POP_PATH = ROOT / "data" / "processed" / "external_gso_population_63_full.csv"
PCI_PATH = ROOT / "data" / "processed" / "external_pci_63_full.csv"
GRDP_PATH = ROOT / "data" / "processed" / "external_gso_grdp_63.csv"

OUT_EXP_A = RESULTS / "rigor_nested_cv.csv"
OUT_EXP_B = RESULTS / "rigor_classification_calibration.csv"
OUT_EXP_C = RESULTS / "rigor_regression_inference_conformal.csv"
OUT_EXP_D = RESULTS / "rigor_unsupervised_baselines.csv"
OUT_EXP_E = RESULTS / "rigor_regime_and_sting_bench.csv"
OUT_SUMMARY_MD = RESULTS / "academic_rigor_summary.md"
OUT_FIG_1 = FIGS / "rigor_calibration_and_nested_cv.png"
OUT_FIG_2 = FIGS / "rigor_inference_conformal_and_sting.png"


# ---------------------------------------------------------------------------
# Shared Helpers (exported for unit tests)
# ---------------------------------------------------------------------------


def _param_combos(grid: dict[str, list[Any]]) -> list[dict[str, Any]]:
    if not grid:
        return [{}]
    keys = sorted(grid.keys())
    vals = [grid[k] for k in keys]
    return [dict(zip(keys, combo, strict=True)) for combo in itertools.product(*vals)]


def _short_params_str(params: dict[str, Any]) -> str:
    if not params:
        return "default"
    return "; ".join(
        f"{k.replace('m__', '').replace('clf__', '')}={v}"
        for k, v in sorted(params.items())
    )


def _year_splits(
    years: np.ndarray, val_years: tuple[int, ...] | list[int], y: np.ndarray | None = None
) -> list[tuple[np.ndarray, np.ndarray]]:
    splits: list[tuple[np.ndarray, np.ndarray]] = []
    for vy in val_years:
        tr_idx = np.flatnonzero(years < vy)
        va_idx = np.flatnonzero(years == vy)
        if tr_idx.size == 0 or va_idx.size == 0:
            raise ValueError(f"Empty train/val split at val_year={vy}")
        if y is not None and np.unique(y[tr_idx]).size < 2:
            raise ValueError(f"Single class in train split prior to val_year={vy}")
        splits.append((tr_idx, va_idx))
    return splits


def build_classification_pairs_with_codes(
    df: pd.DataFrame, feats: list[str] | tuple[str, ...], sting_params: dict[str, Any]
) -> pd.DataFrame:
    """Same as `predict_supervised.build_classification_pairs` but preserves `province_code`."""
    pairs = build_classification_pairs(df, feats, sting_params)
    if df.duplicated(["province_code", "year"]).any():
        raise ValueError("Duplicate (province_code, year) in panel.")
    years = sorted(int(y) for y in df["year"].dropna().unique())
    codes: list[int] = []
    for t in years:
        if t + 1 not in years:
            continue
        # Match predict_supervised.py:198-209 order
        cur = df[df["year"] == t].dropna(subset=REGRESSION_FEATURES)
        nxt = df[df["year"] == t + 1].dropna(subset=list(feats))
        nxt_codes = set(int(pc) for pc in nxt["province_code"])
        for _, r in cur.iterrows():
            pc = int(r["province_code"])
            if pc in nxt_codes:
                codes.append(pc)
    if len(codes) != len(pairs):
        raise RuntimeError(f"Code length {len(codes)} != classification pairs {len(pairs)}")
    out = pairs.copy()
    out["province_code"] = codes
    return out


def compute_ece_mce(
    y_true: np.ndarray, p_hat: np.ndarray, n_bins: int = 10
) -> tuple[float, float, list[dict[str, float]]]:
    """10-bin uniform Expected Calibration Error (ECE) & Maximum Calibration Error (MCE)."""
    y = np.asarray(y_true, dtype=float)
    p = np.clip(np.asarray(p_hat, dtype=float), 0.0, 1.0)
    n = y.size
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    mce = 0.0
    bins_info: list[dict[str, float]] = []
    for b in range(n_bins):
        lo, hi = float(edges[b]), float(edges[b + 1])
        if b == n_bins - 1:
            mask = (p >= lo) & (p <= hi)
        else:
            mask = (p >= lo) & (p < hi)
        cnt = int(mask.sum())
        if cnt == 0:
            bins_info.append({"lo": lo, "hi": hi, "n": 0, "conf": np.nan, "acc": np.nan})
            continue
        conf = float(p[mask].mean())
        acc = float(y[mask].mean())
        gap = abs(acc - conf)
        ece += (cnt / n) * gap
        mce = max(mce, gap)
        bins_info.append({"lo": lo, "hi": hi, "n": cnt, "conf": conf, "acc": acc})
    return float(ece), float(mce), bins_info


def _safe_binary_metrics(
    y_true: np.ndarray, p_hat: np.ndarray, threshold: float = 0.5
) -> dict[str, float]:
    y = np.asarray(y_true, dtype=int)
    p = np.clip(np.asarray(p_hat, dtype=float), 1e-15, 1.0 - 1e-15)
    y_pred = (p >= threshold).astype(int)
    ece, mce, _ = compute_ece_mce(y, p, n_bins=10)
    has_both = np.unique(y).size == 2
    roc = float(roc_auc_score(y, p)) if has_both else float("nan")
    pr1 = float(average_precision_score(y, p, pos_label=1)) if np.any(y == 1) else float("nan")
    pr0 = (
        float(average_precision_score(1 - y, 1.0 - p, pos_label=1))
        if np.any(y == 0)
        else float("nan")
    )
    tp0 = int(np.sum((y == 0) & (y_pred == 0)))
    fn0 = int(np.sum((y == 0) & (y_pred == 1)))
    tp1 = int(np.sum((y == 1) & (y_pred == 1)))
    fn1 = int(np.sum((y == 1) & (y_pred == 0)))
    rec0 = tp0 / (tp0 + fn0) if (tp0 + fn0) > 0 else float("nan")
    rec1 = tp1 / (tp1 + fn1) if (tp1 + fn1) > 0 else float("nan")
    return {
        "n": int(y.size),
        "pos_rate": float(y.mean()),
        "roc_auc": roc,
        "pr_auc_pos1": pr1,
        "pr_auc_pos0": pr0,
        "brier": float(brier_score_loss(y, p)),
        "logloss": float(log_loss(y, p, labels=[0, 1])),
        "ece": ece,
        "mce": mce,
        "acc": float(np.mean(y_pred == y)),
        "macro_f1": float(f1_score(y, y_pred, average="macro", labels=[0, 1], zero_division=0)),
        "balanced_acc": float(balanced_accuracy_score(y, y_pred)) if has_both else float(np.mean(y_pred == y)),
        "recall_pos0": float(rec0),
        "recall_pos1": float(rec1),
    }


def cr1_intercept_inference(
    diff: np.ndarray, cluster_ids: np.ndarray, *, n_boot: int = 1999, seed: int = 42
) -> dict[str, float]:
    """Liang–Zeger CR1 cluster-robust inference + Rademacher WCR for intercept H0: E[diff]=0."""
    d = np.asarray(diff, dtype=float)
    n = int(d.size)
    res_ols = fit_fe_cluster_ols(
        y=d,
        D=np.ones((n, 1), dtype=float),
        controls=np.zeros((n, 1), dtype=float),
        cluster_ids=np.asarray(cluster_ids),
        n_boot=n_boot,
        seed=seed,
    )
    if res_ols is None:
        raise RuntimeError("CR1 intercept inference failed.")
    return {
        "n": int(res_ols["n"]),
        "g_clusters": int(res_ols["g_clusters"]),
        "mean_diff": float(res_ols["beta"]),
        "se_iid": float(res_ols["se_iid"]),
        "se_cr1": float(res_ols["se_cr1"]),
        "se_inflation": float(res_ols["se_inflation"]),
        "t_cr1": float(res_ols["t_cr1"]),
        "p_iid": float(res_ols["p_iid"]),
        "p_cr1": float(res_ols["p_cr1"]),
        "p_wcr": float(res_ols["p_wcr"]),
    }


def province_block_bootstrap(
    diff: np.ndarray, cluster_ids: np.ndarray, *, n_boot: int = 2000, seed: int = 11
) -> dict[str, float]:
    """Province-level cluster block bootstrap CI95 & two-sided p-value."""
    d = np.asarray(diff, dtype=float)
    cl = np.asarray(cluster_ids)
    provs = np.sort(np.unique(cl))
    g = int(provs.size)
    idx_by_prov = [np.flatnonzero(cl == p) for p in provs]
    rng = np.random.default_rng(seed)
    boot_means = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        draws = rng.integers(0, g, size=g)
        vals = np.concatenate([d[idx_by_prov[i]] for i in draws])
        boot_means[b] = float(vals.mean())
    ci_lo, ci_hi = (float(x) for x in np.quantile(boot_means, [0.025, 0.975]))
    p_ge0 = float((np.sum(boot_means >= 0.0) + 1) / (n_boot + 1))
    p_le0 = float((np.sum(boot_means <= 0.0) + 1) / (n_boot + 1))
    p_two = float(min(1.0, 2.0 * min(p_ge0, p_le0)))
    return {
        "boot_ci95_lo": ci_lo,
        "boot_ci95_hi": ci_hi,
        "boot_se": float(np.std(boot_means, ddof=1)),
        "p_boot": p_two,
    }


def koenker_bp_test(X: np.ndarray, residuals: np.ndarray) -> dict[str, float]:
    """Pure NumPy/SciPy Koenker (1981) studentized Breusch–Pagan heteroskedasticity test."""
    X_arr = np.asarray(X, dtype=float)
    if X_arr.ndim == 1:
        X_arr = X_arr[:, None]
    u = np.asarray(residuals, dtype=float)
    n, p = X_arr.shape
    if n <= p + 1:
        raise ValueError("Not enough observations for Koenker BP test.")
    Z = np.column_stack([np.ones(n, dtype=float), StandardScaler().fit_transform(X_arr)])
    u2 = u ** 2
    beta, *_ = np.linalg.lstsq(Z, u2, rcond=None)
    u2_hat = Z @ beta
    tss = float(np.sum((u2 - u2.mean()) ** 2))
    ess = float(np.sum((u2_hat - u2.mean()) ** 2))
    r2_aux = 0.0 if tss <= 1e-18 else max(0.0, min(1.0, ess / tss))
    lm_stat = float(n * r2_aux)
    p_lm = float(stats.chi2.sf(lm_stat, df=p))
    f_stat = (
        float((r2_aux / p) / ((1.0 - r2_aux) / (n - p - 1)))
        if r2_aux < 1.0 - 1e-12
        else float("inf")
    )
    p_f = float(stats.f.sf(f_stat, dfn=p, dfd=n - p - 1)) if np.isfinite(f_stat) else 0.0
    return {
        "n": int(n),
        "df": int(p),
        "r2_aux": float(r2_aux),
        "lm_stat": lm_stat,
        "p_bp": p_lm,
        "f_stat": f_stat,
        "p_f": p_f,
    }


def panel_lag1_autocorr(
    residuals: np.ndarray, province_codes: np.ndarray, years: np.ndarray
) -> dict[str, float]:
    """Panel-safe within-province lag-1 residual autocorrelation with CR1 SE & panel DW."""
    df_r = pd.DataFrame(
        {
            "province_code": np.asarray(province_codes, dtype=int),
            "year": np.asarray(years, dtype=int),
            "e": np.asarray(residuals, dtype=float),
        }
    ).sort_values(["province_code", "year"])
    df_r["e_lag1"] = df_r.groupby("province_code")["e"].shift(1)
    df_r["y_lag1"] = df_r.groupby("province_code")["year"].shift(1)
    consec = df_r.loc[df_r["y_lag1"] == (df_r["year"] - 1)].dropna(subset=["e", "e_lag1"])
    e_cur = consec["e"].to_numpy(dtype=float)
    e_prev = consec["e_lag1"].to_numpy(dtype=float)
    cl_ids = consec["province_code"].to_numpy(dtype=int)
    n_pairs = int(len(consec))
    if n_pairs < 5:
        return {
            "n_pairs": n_pairs,
            "r1": float("nan"),
            "rho_hat": float("nan"),
            "se_cr1": float("nan"),
            "t_cr1": float("nan"),
            "p_cr1": float("nan"),
            "dw_panel": float("nan"),
        }
    r1 = float(np.corrcoef(e_cur, e_prev)[0, 1])
    res_cr1 = fit_fe_cluster_ols(
        y=e_cur,
        D=e_prev[:, None],
        controls=np.ones((n_pairs, 1), dtype=float),
        cluster_ids=cl_ids,
        n_boot=0,
    )
    # Within-province demeaned panel Durbin-Watson
    df_r["e_dm"] = df_r["e"] - df_r.groupby("province_code")["e"].transform("mean")
    df_r["e_dm_lag1"] = df_r.groupby("province_code")["e_dm"].shift(1)
    consec_dm = df_r.loc[df_r["y_lag1"] == (df_r["year"] - 1)].dropna(subset=["e_dm", "e_dm_lag1"])
    num_dw = float(np.sum((consec_dm["e_dm"] - consec_dm["e_dm_lag1"]) ** 2))
    den_dw = float(np.sum(df_r["e_dm"] ** 2))
    dw_panel = float(num_dw / den_dw) if den_dw > 1e-18 else float("nan")
    return {
        "n_pairs": n_pairs,
        "r1": r1,
        "rho_hat": float(res_cr1["beta"]) if res_cr1 else float("nan"),
        "se_cr1": float(res_cr1["se_cr1"]) if res_cr1 else float("nan"),
        "t_cr1": float(res_cr1["t_cr1"]) if res_cr1 else float("nan"),
        "p_cr1": float(res_cr1["p_cr1"]) if res_cr1 else float("nan"),
        "dw_panel": dw_panel,
    }


def weighted_conformal_quantile(
    abs_residuals: np.ndarray, weights: np.ndarray, alpha: float
) -> float:
    """NexCP-style weighted conformal quantile over |e_i| with weight w_i and +inf weight 1."""
    r = np.asarray(abs_residuals, dtype=float)
    w = np.asarray(weights, dtype=float)
    mask = np.isfinite(r) & np.isfinite(w) & (w >= 0.0)
    r, w = r[mask], w[mask]
    if r.size == 0:
        raise ValueError("No valid calibration residuals.")
    total_w = float(np.sum(w)) + 1.0
    p_norm = w / total_w
    order = np.argsort(r, kind="mergesort")
    r_sorted = r[order]
    p_sorted = p_norm[order]
    cum_p = np.cumsum(p_sorted)
    target = 1.0 - alpha
    idx = int(np.searchsorted(cum_p, target, side="left"))
    if idx >= r_sorted.size:
        # Fallback to largest finite residual if +inf mass is reached (conservative cap)
        return float(r_sorted[-1])
    return float(r_sorted[idx])


def normalized_conformal_bounds(
    X_cal: np.ndarray,
    abs_res_cal: np.ndarray,
    cal_years: np.ndarray,
    X_test: np.ndarray,
    yhat_test: np.ndarray,
    alpha: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Heteroskedastic/normalized split conformal using causal leave-one-year-out scale model."""
    log_e = np.log(np.asarray(abs_res_cal, dtype=float) + 1e-4)
    uniq_yrs = sorted(int(y) for y in np.unique(cal_years))
    sigma_cal = np.empty(len(X_cal), dtype=float)
    if len(uniq_yrs) >= 2:
        for vy in uniq_yrs:
            tr_m = cal_years != vy
            va_m = cal_years == vy
            m_sig = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=10.0, random_state=SEED))])
            m_sig.fit(X_cal[tr_m], log_e[tr_m])
            sigma_cal[va_m] = np.maximum(np.exp(m_sig.predict(X_cal[va_m])), 1e-3)
    else:
        m_sig = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=10.0, random_state=SEED))])
        m_sig.fit(X_cal, log_e)
        sigma_cal[:] = np.maximum(np.exp(m_sig.predict(X_cal)), 1e-3)

    m_full = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=10.0, random_state=SEED))])
    m_full.fit(X_cal, log_e)
    sigma_test = np.maximum(np.exp(m_full.predict(X_test)), 1e-3)
    norm_scores = np.asarray(abs_res_cal, dtype=float) / sigma_cal
    q_norm = conformal_quantile(norm_scores, alpha)
    half = q_norm * sigma_test
    return yhat_test - half, yhat_test + half


def cqr_bounds(
    X_all_pre: np.ndarray,
    y_all_pre: np.ndarray,
    years_all_pre: np.ndarray,
    cal_start_year: int,
    X_test: np.ndarray,
    alpha: float,
    *,
    seed: int = SEED,
    oof_gbr_cache: dict[tuple[float, int], tuple[np.ndarray, np.ndarray]] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """OOF-calibrated Conformalized Quantile Regression (Romano et al., 2019)."""
    cal_years = sorted(int(y) for y in np.unique(years_all_pre) if y >= cal_start_year)
    if not cal_years:
        raise ValueError("No calibration years for CQR.")
    scores_list: list[np.ndarray] = []
    for s_yr in cal_years:
        cache_key = (float(alpha), int(s_yr))
        va_m = years_all_pre == s_yr
        if oof_gbr_cache is not None and cache_key in oof_gbr_cache:
            p_lo, p_hi = oof_gbr_cache[cache_key]
        else:
            tr_m = years_all_pre < s_yr
            q_lo_m = GradientBoostingRegressor(
                loss="quantile", alpha=alpha / 2.0, n_estimators=120, max_depth=3,
                min_samples_leaf=5, random_state=seed,
            ).fit(X_all_pre[tr_m], y_all_pre[tr_m])
            q_hi_m = GradientBoostingRegressor(
                loss="quantile", alpha=1.0 - alpha / 2.0, n_estimators=120, max_depth=3,
                min_samples_leaf=5, random_state=seed,
            ).fit(X_all_pre[tr_m], y_all_pre[tr_m])
            p_lo = q_lo_m.predict(X_all_pre[va_m])
            p_hi = q_hi_m.predict(X_all_pre[va_m])
            if oof_gbr_cache is not None:
                oof_gbr_cache[cache_key] = (p_lo, p_hi)
        p_lo_s = np.minimum(p_lo, p_hi)
        p_hi_s = np.maximum(p_lo, p_hi)
        e_s = np.maximum(p_lo_s - y_all_pre[va_m], y_all_pre[va_m] - p_hi_s)
        scores_list.append(e_s)

    cal_scores = np.concatenate(scores_list)
    delta = conformal_quantile(cal_scores, alpha)

    full_lo = GradientBoostingRegressor(
        loss="quantile", alpha=alpha / 2.0, n_estimators=120, max_depth=3,
        min_samples_leaf=5, random_state=seed,
    ).fit(X_all_pre, y_all_pre)
    full_hi = GradientBoostingRegressor(
        loss="quantile", alpha=1.0 - alpha / 2.0, n_estimators=120, max_depth=3,
        min_samples_leaf=5, random_state=seed,
    ).fit(X_all_pre, y_all_pre)
    t_lo = full_lo.predict(X_test)
    t_hi = full_hi.predict(X_test)
    lo_raw = np.minimum(t_lo, t_hi) - delta
    hi_raw = np.maximum(t_lo, t_hi) + delta
    lo = np.minimum(lo_raw, hi_raw)
    hi = np.maximum(lo_raw, hi_raw)
    return lo, hi


# ---------------------------------------------------------------------------
# Experiment A: Nested Temporal Cross-Validation
# ---------------------------------------------------------------------------


def _eval_reg_single_year(
    model_name: str,
    X: np.ndarray,
    y: np.ndarray,
    carry: np.ndarray,
    yr: np.ndarray,
    val_yr: int,
    params: dict[str, Any],
    *,
    rf_n_estimators: int = 300,
) -> tuple[float, float]:
    tr_idx = np.flatnonzero(yr < val_yr)
    va_idx = np.flatnonzero(yr == val_yr)
    if model_name == "Carry-Forward":
        yhat = carry[va_idx]
    elif model_name in ("AR(1) Ridge", "Ridge"):
        est = Pipeline([("sc", StandardScaler()), ("m", Ridge(random_state=SEED))])
        est.set_params(**params).fit(X[tr_idx], y[tr_idx])
        yhat = est.predict(X[va_idx])
    elif model_name == "ElasticNet":
        est = Pipeline(
            [("sc", StandardScaler()), ("m", ElasticNet(max_iter=10000, random_state=SEED))]
        )
        est.set_params(**params).fit(X[tr_idx], y[tr_idx])
        yhat = est.predict(X[va_idx])
    elif model_name == "RF":
        est = RandomForestRegressor(n_estimators=rf_n_estimators, random_state=SEED, n_jobs=1)
        est.set_params(**params).fit(X[tr_idx], y[tr_idx])
        yhat = est.predict(X[va_idx])
    elif model_name == "Delta6.1 Ridge":
        est = Pipeline([("sc", StandardScaler()), ("m", Ridge(random_state=SEED))])
        est.set_params(**params).fit(X[tr_idx], y[tr_idx] - carry[tr_idx])
        yhat = carry[va_idx] + est.predict(X[va_idx])
    else:
        raise ValueError(f"Unknown reg model: {model_name}")
    return float(r2_score(y[va_idx], yhat)), float(mean_absolute_error(y[va_idx], yhat))


def _eval_clf_single_year(
    model_name: str,
    X: np.ndarray,
    y: np.ndarray,
    yr: np.ndarray,
    val_yr: int,
    params: dict[str, Any],
    *,
    rf_n_estimators: int = 300,
) -> tuple[float, float]:
    tr_idx = np.flatnonzero(yr < val_yr)
    va_idx = np.flatnonzero(yr == val_yr)
    if model_name == "Always-1":
        yp = np.ones(va_idx.size, dtype=int)
        p_hat = np.ones(va_idx.size, dtype=float)
    elif model_name == "Expanding Majority":
        maj = int(pd.Series(y[tr_idx]).mode().iloc[0])
        yp = np.full(va_idx.size, maj, dtype=int)
        p_hat = np.full(va_idx.size, float(y[tr_idx].mean()), dtype=float)
    else:
        if model_name == "RF balanced":
            est = RandomForestClassifier(
                n_estimators=rf_n_estimators, random_state=SEED, n_jobs=1, class_weight="balanced"
            )
        elif model_name == "LR balanced":
            est = Pipeline(
                [
                    ("sc", StandardScaler()),
                    ("clf", LogisticRegression(max_iter=3000, random_state=SEED, class_weight="balanced")),
                ]
            )
        elif model_name in ("GaussianNB", "GaussianNB_fixed"):
            est = Pipeline([("sc", StandardScaler()), ("clf", GaussianNB())])
        else:
            raise ValueError(f"Unknown clf model: {model_name}")
        est.set_params(**params).fit(X[tr_idx], y[tr_idx])
        yp = est.predict(X[va_idx])
        p_hat = est.predict_proba(X[va_idx])[:, 1]
    f1 = float(f1_score(y[va_idx], yp, average="macro", labels=[0, 1], zero_division=0))
    auc = float(roc_auc_score(y[va_idx], p_hat)) if np.unique(y[va_idx]).size == 2 else float("nan")
    return f1, auc


def run_exp_a_nested_cv(
    panel: pd.DataFrame,
    cfg: dict[str, Any],
    *,
    rf_n_estimators: int = 300,
    write_outputs: bool = False,
    out_path: Path = OUT_EXP_A,
) -> dict[str, Any]:
    """Exp A: Nested Temporal CV (2018–2022 & 2019–2022), selection optimism & STING sweep."""
    reg_pairs = build_regression_pairs(panel)
    clf_pairs = build_classification_pairs(panel, cfg["features"], cfg["sting"])
    reg_tr = reg_pairs[reg_pairs["year_t"] < HOLDOUT_YEAR].reset_index(drop=True)
    clf_tr = clf_pairs[clf_pairs["year_t"] < HOLDOUT_YEAR].reset_index(drop=True)

    outer_years_all = (2018, 2019, 2020, 2021, 2022)
    outer_years_sub = (2019, 2020, 2021, 2022)
    inner_first_val = 2016

    reg_specs: list[tuple[str, dict[str, list[Any]]]] = [
        ("Ridge", {"m__alpha": [0.1, 1.0, 10.0]}),
        ("ElasticNet", {"m__alpha": [0.005, 0.01, 0.05], "m__l1_ratio": [0.2, 0.5, 0.8]}),
        ("RF", {"max_depth": [4, 6, None], "min_samples_leaf": [1, 2]}),
        ("Delta6.1 Ridge", {"m__alpha": [0.1, 1.0, 10.0, 50.0]}),
        ("AR(1) Ridge", {"m__alpha": [0.1, 1.0, 10.0]}),
        ("Carry-Forward", {}),
    ]
    clf_specs: list[tuple[str, dict[str, list[Any]]]] = [
        ("RF balanced", {"max_depth": [3, 6, None], "min_samples_leaf": [1, 2]}),
        ("LR balanced", {"clf__C": [0.1, 0.3, 1.0]}),
        ("GaussianNB", {"clf__var_smoothing": [1e-9, 1e-6, 1e-3]}),
        ("GaussianNB_fixed", {"clf__var_smoothing": [1e-9]}),
        ("Always-1", {}),
        ("Expanding Majority", {}),
    ]

    rows: list[dict[str, Any]] = []
    yr_r = reg_tr["year_t"].to_numpy(dtype=int)
    y_r = reg_tr["y"].to_numpy(dtype=float)
    c_r = reg_tr["carry"].to_numpy(dtype=float)
    X_r_all = reg_tr[REGRESSION_FEATURES].to_numpy(dtype=float)
    X_r_ar1 = reg_tr[[REGRESSION_TARGET]].to_numpy(dtype=float)

    reg_cache: dict[tuple[str, tuple[tuple[str, Any], ...], int], tuple[float, float]] = {}

    def _get_reg(m_name: str, X_use: np.ndarray, prm: dict[str, Any], vy: int) -> tuple[float, float]:
        key = (m_name, tuple(sorted(prm.items())), vy)
        if key not in reg_cache:
            reg_cache[key] = _eval_reg_single_year(
                m_name, X_use, y_r, c_r, yr_r, vy, prm, rf_n_estimators=rf_n_estimators
            )
        return reg_cache[key]

    for m_name, grid in reg_specs:
        X_use = X_r_ar1 if m_name == "AR(1) Ridge" else X_r_all
        combos = _param_combos(grid)
        fold_nested_r2: dict[int, float] = {}
        fold_nested_mae: dict[int, float] = {}

        for oy in outer_years_all:
            in_vals = list(range(inner_first_val, oy))
            best_in_score = -np.inf
            best_params = combos[0]
            for prm in combos:
                sc_in = float(np.mean([_get_reg(m_name, X_use, prm, vy)[0] for vy in in_vals]))
                if sc_in > best_in_score:
                    best_in_score = sc_in
                    best_params = prm
            sc_out, mae_out = _get_reg(m_name, X_use, best_params, oy)
            fold_nested_r2[oy] = sc_out
            fold_nested_mae[oy] = mae_out
            rows.append(
                {
                    "section": "regression_fold",
                    "window_label": f"outer={oy}",
                    "task": "regression",
                    "model": m_name,
                    "outer_year": oy,
                    "n_inner_folds": len(in_vals),
                    "n_outer_samples": int(np.sum(yr_r == oy)),
                    "chosen_params": _short_params_str(best_params),
                    "nested_score": sc_out,
                    "nested_aux_metric": mae_out,
                    "non_nested_same_outer": np.nan,
                    "selection_optimism": np.nan,
                    "nested_minus_non_nested": np.nan,
                    "ref_2017_2022_non_nested": np.nan,
                    "note": "R2 outer fold (aux=MAE)",
                }
            )

        for w_lbl, yrs in [("2018-2022", outer_years_all), ("2019-2022", outer_years_sub)]:
            best_nn_w = -np.inf
            best_nn_prm = combos[0]
            for prm in combos:
                sc_nn = float(np.mean([_get_reg(m_name, X_use, prm, vy)[0] for vy in yrs]))
                if sc_nn > best_nn_w:
                    best_nn_w = sc_nn
                    best_nn_prm = prm
            ref_17_22 = max(
                float(np.mean([_get_reg(m_name, X_use, prm, vy)[0] for vy in (2017, 2018, 2019, 2020, 2021, 2022)]))
                for prm in combos
            )
            nested_mean = float(np.mean([fold_nested_r2[y] for y in yrs]))
            nested_mae_mean = float(np.mean([fold_nested_mae[y] for y in yrs]))
            opt = float(best_nn_w - nested_mean)
            rows.append(
                {
                    "section": "regression_summary",
                    "window_label": w_lbl,
                    "task": "regression",
                    "model": m_name,
                    "outer_year": np.nan,
                    "n_inner_folds": len(yrs),
                    "n_outer_samples": int(sum(np.sum(yr_r == y) for y in yrs)),
                    "chosen_params": f"non_nested={_short_params_str(best_nn_prm)}",
                    "nested_score": nested_mean,
                    "nested_aux_metric": nested_mae_mean,
                    "non_nested_same_outer": float(best_nn_w),
                    "selection_optimism": opt,
                    "nested_minus_non_nested": -opt,
                    "ref_2017_2022_non_nested": float(ref_17_22),
                    "note": "R2 summary (aux=MAE)",
                }
            )

    # Classification Nested CV
    yr_c = clf_tr["year_t"].to_numpy(dtype=int)
    y_c = clf_tr["y"].to_numpy(dtype=int)
    X_c = clf_tr[REGRESSION_FEATURES].to_numpy(dtype=float)

    clf_cache: dict[tuple[str, tuple[tuple[str, Any], ...], int], tuple[float, float]] = {}

    def _get_clf(m_name: str, prm: dict[str, Any], vy: int) -> tuple[float, float]:
        key = (m_name, tuple(sorted(prm.items())), vy)
        if key not in clf_cache:
            clf_cache[key] = _eval_clf_single_year(
                m_name, X_c, y_c, yr_c, vy, prm, rf_n_estimators=rf_n_estimators
            )
        return clf_cache[key]

    for m_name, grid in clf_specs:
        combos = _param_combos(grid)
        fold_nested_f1: dict[int, float] = {}
        fold_nested_auc: dict[int, float] = {}
        for oy in outer_years_all:
            in_vals = list(range(inner_first_val, oy))
            best_in_score = -np.inf
            best_params = combos[0]
            for prm in combos:
                sc_in = float(np.mean([_get_clf(m_name, prm, vy)[0] for vy in in_vals]))
                if sc_in > best_in_score:
                    best_in_score = sc_in
                    best_params = prm
            sc_out, auc_out = _get_clf(m_name, best_params, oy)
            fold_nested_f1[oy] = sc_out
            fold_nested_auc[oy] = auc_out
            rows.append(
                {
                    "section": "classification_fold",
                    "window_label": f"outer={oy}",
                    "task": "classification",
                    "model": m_name,
                    "outer_year": oy,
                    "n_inner_folds": len(in_vals),
                    "n_outer_samples": int(np.sum(yr_c == oy)),
                    "chosen_params": _short_params_str(best_params),
                    "nested_score": sc_out,
                    "nested_aux_metric": auc_out,
                    "non_nested_same_outer": np.nan,
                    "selection_optimism": np.nan,
                    "nested_minus_non_nested": np.nan,
                    "ref_2017_2022_non_nested": np.nan,
                    "note": "Macro-F1 outer fold (aux=ROC-AUC)",
                }
            )

        for w_lbl, yrs in [("2018-2022", outer_years_all), ("2019-2022", outer_years_sub)]:
            best_nn_w = -np.inf
            best_nn_prm = combos[0]
            for prm in combos:
                sc_nn = float(np.mean([_get_clf(m_name, prm, vy)[0] for vy in yrs]))
                if sc_nn > best_nn_w:
                    best_nn_w = sc_nn
                    best_nn_prm = prm
            ref_17_22 = max(
                float(np.mean([_get_clf(m_name, prm, vy)[0] for vy in (2017, 2018, 2019, 2020, 2021, 2022)]))
                for prm in combos
            )
            nested_mean = float(np.mean([fold_nested_f1[y] for y in yrs]))
            nested_auc_mean = float(np.nanmean([fold_nested_auc[y] for y in yrs]))
            opt = float(best_nn_w - nested_mean)
            rows.append(
                {
                    "section": "classification_summary",
                    "window_label": w_lbl,
                    "task": "classification",
                    "model": m_name,
                    "outer_year": np.nan,
                    "n_inner_folds": len(yrs),
                    "n_outer_samples": int(sum(np.sum(yr_c == y) for y in yrs)),
                    "chosen_params": f"non_nested={_short_params_str(best_nn_prm)}",
                    "nested_score": nested_mean,
                    "nested_aux_metric": nested_auc_mean,
                    "non_nested_same_outer": float(best_nn_w),
                    "selection_optimism": opt,
                    "nested_minus_non_nested": -opt,
                    "ref_2017_2022_non_nested": float(ref_17_22),
                    "note": "Macro-F1 summary (aux=ROC-AUC)",
                }
            )

    # Inner STING sweep stability (< outer_year for 2018..2023)
    frozen_feats = list(cfg["features"])
    frozen_sp = dict(cfg["sting"])
    for oy in (2018, 2019, 2020, 2021, 2022, 2023):
        sweep_train_max = oy - 3
        sweep_val = (oy - 2, oy - 1)
        ptr_sw = panel[panel["year"] <= sweep_train_max]
        pva_sw = panel[panel["year"].isin(sweep_val)]
        cands = candidate_pairs(ptr_sw)
        cand_rows: list[dict[str, Any]] = []
        for feats in cands:
            ptr_f = ptr_sw[feats + ["year"]].dropna()
            pva_f = pva_sw[feats].dropna()
            if len(ptr_f) < 100 or len(pva_f) < 50:
                continue
            for nl, f, mc, lv in SWEEP_CONFIGS:
                k, _sizes, noise, largest, pred, cov, sc = sweep_evaluate(
                    ptr_f, pva_f, feats, nl, f, mc, lv
                )
                stable = stable_under_mc_pm1(ptr_f, pva_f, feats, sc, pred, nl, f, mc, lv)
                passed = (
                    K_RANGE[0] <= k <= K_RANGE[1]
                    and noise <= NOISE_MAX
                    and largest <= LARGEST_MAX
                    and cov >= COV_MIN
                )
                score = (
                    cov - 0.5 * noise - 0.15 * largest - 0.02 * abs(k - 3)
                    + (0.03 if stable else 0.0)
                )
                cand_rows.append(
                    {
                        "features": "+".join(feats),
                        "feats_list": feats,
                        "nl": nl,
                        "f": f,
                        "mc": mc,
                        "lv": lv,
                        "k": k,
                        "noise": noise,
                        "cov": cov,
                        "stable": stable,
                        "passed": passed,
                        "score": score,
                        "n_sweep_train": len(ptr_f),
                    }
                )
        cand_df = pd.DataFrame(cand_rows).sort_values(
            ["passed", "score", "stable"], ascending=[False, False, False]
        ).reset_index(drop=True)
        n_pass = int(cand_df["passed"].sum())
        winner = cand_df.iloc[0]
        frozen_key = "+".join(frozen_feats)
        frz_match = cand_df.loc[
            (cand_df["features"] == frozen_key)
            & (cand_df["nl"] == frozen_sp["n_levels"])
            & (cand_df["f"] == frozen_sp["factor"])
            & (cand_df["mc"] == frozen_sp["min_count"])
            & (cand_df["lv"] == frozen_sp["cluster_level"])
        ]
        frz_passed = bool(frz_match["passed"].iloc[0]) if not frz_match.empty else False
        frz_rank = int(frz_match.index[0] + 1) if not frz_match.empty else -1
        frz_score = float(frz_match["score"].iloc[0]) if not frz_match.empty else float("nan")

        # ARI between inner winner and frozen 2D config on data strictly < oy
        sub_pre = panel[panel["year"] < oy].dropna(
            subset=sorted(set(winner["feats_list"] + frozen_feats))
        )
        sc_w = StandardScaler().fit(sub_pre[winner["feats_list"]])
        m_w = STING(
            n_levels=int(winner["nl"]), factor=int(winner["f"]), min_count=int(winner["mc"])
        ).fit(sc_w.transform(sub_pre[winner["feats_list"]]))
        lab_w = m_w.cluster(level=int(winner["lv"]), connectivity=1)

        sc_frz = StandardScaler().fit(sub_pre[frozen_feats])
        m_frz = STING(
            n_levels=frozen_sp["n_levels"],
            factor=frozen_sp["factor"],
            min_count=frozen_sp["min_count"],
        ).fit(sc_frz.transform(sub_pre[frozen_feats]))
        lab_frz = m_frz.cluster(level=frozen_sp["cluster_level"], connectivity=1)
        ari_vs_frozen = float(adjusted_rand_score(lab_frz, lab_w))

        rows.append(
            {
                "section": "sting_inner_sweep",
                "window_label": f"train<={sweep_train_max},val={sweep_val[0]}-{sweep_val[1]}",
                "task": "sting_selection",
                "model": f"{winner['features']} ({winner['nl']}/{winner['f']}/{winner['mc']}/{winner['lv']})",
                "outer_year": oy,
                "n_inner_folds": int(len(cands)),
                "n_outer_samples": int(winner["n_sweep_train"]),
                "chosen_params": f"n_pass={n_pass}/{len(cand_df)}; frz_pass={frz_passed}; frz_rank={frz_rank}",
                "nested_score": float(winner["score"]),
                "nested_aux_metric": ari_vs_frozen,
                "non_nested_same_outer": frz_score,
                "selection_optimism": float(winner["score"] - frz_score) if np.isfinite(frz_score) else np.nan,
                "nested_minus_non_nested": float(winner["cov"]),
                "ref_2017_2022_non_nested": float(winner["noise"]),
                "note": f"n_eligible_pairs={len(cands)}, n_cands={len(cand_df)}, ARI_vs_frozen_2D={ari_vs_frozen:.4f}",
            }
        )

    out_df = pd.DataFrame(rows)
    if write_outputs:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_df.to_csv(out_path, index=False, encoding="utf-8-sig", lineterminator="\n")
    return {"df": out_df}


# ---------------------------------------------------------------------------
# Experiment B: Calibration, Threshold-Free Metrics & RF Reconciliation
# ---------------------------------------------------------------------------


def _make_clf_estimator(
    model_key: str, *, rf_n_estimators: int = 300, svc_probability: bool = True
) -> tuple[Any, dict[str, list[Any]]]:
    if model_key == "RF_bal":
        return (
            RandomForestClassifier(
                n_estimators=rf_n_estimators, random_state=SEED, n_jobs=1, class_weight="balanced"
            ),
            {"max_depth": [3, 6, None], "min_samples_leaf": [1, 2]},
        )
    if model_key == "RF_unw":
        return (
            RandomForestClassifier(n_estimators=rf_n_estimators, random_state=SEED, n_jobs=1),
            {"max_depth": [3, 6, None], "min_samples_leaf": [1, 2]},
        )
    if model_key == "LR_bal":
        return (
            Pipeline(
                [
                    ("sc", StandardScaler()),
                    ("clf", LogisticRegression(max_iter=3000, random_state=SEED, class_weight="balanced")),
                ]
            ),
            {"clf__C": [0.1, 0.3, 1.0]},
        )
    if model_key == "LR_unw":
        return (
            Pipeline(
                [
                    ("sc", StandardScaler()),
                    ("clf", LogisticRegression(max_iter=3000, random_state=SEED)),
                ]
            ),
            {"clf__C": [0.1, 0.3, 1.0]},
        )
    if model_key == "GNB":
        return Pipeline([("sc", StandardScaler()), ("clf", GaussianNB())]), {}
    if model_key == "SVC_bal":
        return (
            Pipeline(
                [
                    ("sc", StandardScaler()),
                    ("clf", SVC(kernel="rbf", probability=svc_probability, class_weight="balanced", random_state=SEED)),
                ]
            ),
            {"clf__C": [0.1, 1.0, 10.0], "clf__gamma": ["scale", 0.05, 0.1, 0.5]},
        )
    if model_key == "SVC_unw":
        return (
            Pipeline(
                [
                    ("sc", StandardScaler()),
                    ("clf", SVC(kernel="rbf", probability=svc_probability, random_state=SEED)),
                ]
            ),
            {"clf__C": [0.1, 1.0, 10.0], "clf__gamma": ["scale", 0.05, 0.1, 0.5]},
        )
    raise ValueError(f"Unknown model_key: {model_key}")


def _tune_threshold(y: np.ndarray, p: np.ndarray, metric: str) -> float:
    grid_t = np.round(np.linspace(0.10, 0.90, 81), 2)
    best_t = 0.50
    best_s = -np.inf
    for t in grid_t:
        yp = (p >= t).astype(int)
        if metric == "macro_f1":
            sc = float(f1_score(y, yp, average="macro", labels=[0, 1], zero_division=0))
        else:
            sc = (
                float(balanced_accuracy_score(y, yp))
                if np.unique(y).size == 2
                else float(np.mean(yp == y))
            )
        if sc > best_s:
            best_s = sc
            best_t = float(t)
    return best_t


def run_exp_b_calibration(
    panel: pd.DataFrame,
    cfg: dict[str, Any],
    *,
    rf_n_estimators: int = 300,
    include_rf_reconciliation: bool = True,
    write_outputs: bool = False,
    out_path: Path = OUT_EXP_B,
) -> dict[str, Any]:
    """Exp B: OOF & Holdout threshold-free metrics, Platt/Isotonic calibration, thresholds & RF reconciliation."""
    pairs = build_classification_pairs(panel, cfg["features"], cfg["sting"])
    tr = pairs[pairs["year_t"] < HOLDOUT_YEAR].reset_index(drop=True)
    te = pairs[pairs["year_t"] == HOLDOUT_YEAR].reset_index(drop=True)
    X_tr = tr[REGRESSION_FEATURES].to_numpy(dtype=float)
    y_tr = tr["y"].to_numpy(dtype=int)
    yr_tr = tr["year_t"].to_numpy(dtype=int)
    X_te = te[REGRESSION_FEATURES].to_numpy(dtype=float)
    y_te = te["y"].to_numpy(dtype=int)

    model_keys = ["RF_bal", "RF_unw", "LR_bal", "LR_unw", "GNB", "SVC_bal", "SVC_unw"]
    cal_methods = ["uncalibrated", "platt", "isotonic"]

    oof_years_all = list(range(2015, HOLDOUT_YEAR))
    oof_years_eval = list(range(2017, HOLDOUT_YEAR))

    oof_probs: dict[tuple[str, str], np.ndarray] = {}
    ho_probs: dict[tuple[str, str], np.ndarray] = {}
    ho_best_params: dict[str, dict[str, Any]] = {}
    rows: list[dict[str, Any]] = []

    for mk in model_keys:
        for cm in cal_methods:
            oof_probs[(mk, cm)] = np.full(len(tr), np.nan, dtype=float)

        base_search, grid = _make_clf_estimator(
            mk, rf_n_estimators=rf_n_estimators, svc_probability=False
        )
        base_prob, _ = _make_clf_estimator(
            mk, rf_n_estimators=rf_n_estimators, svc_probability=True
        )
        combos = _param_combos(grid)
        # Precompute inner CV macro-F1 once per (combo, vy in 2014..2022) without slow SVC probability CV
        inner_f1_cache: dict[tuple[int, int], float] = {}
        inner_prob_cache: dict[tuple[int, int], np.ndarray] = {}
        is_svc = mk.startswith("SVC_")
        for c_idx, prm in enumerate(combos):
            for vy in range(2014, HOLDOUT_YEAR):
                tr_i = np.flatnonzero(yr_tr < vy)
                va_i = np.flatnonzero(yr_tr == vy)
                est_c = clone(base_search).set_params(**prm)
                est_c.fit(X_tr[tr_i], y_tr[tr_i])
                yp_c = est_c.predict(X_tr[va_i])
                inner_f1_cache[(c_idx, vy)] = float(
                    f1_score(y_tr[va_i], yp_c, average="macro", labels=[0, 1], zero_division=0)
                )
                if not is_svc:
                    inner_prob_cache[(c_idx, vy)] = est_c.predict_proba(X_tr[va_i])[:, 1]

        for val_yr in oof_years_all:
            tr_m = yr_tr < val_yr
            va_m = yr_tr == val_yr
            X_sub, y_sub, yr_sub = X_tr[tr_m], y_tr[tr_m], yr_tr[tr_m]
            first_in = 2015 if val_yr >= 2017 else 2014
            in_vals = list(range(first_in, val_yr))
            best_c_idx = max(
                range(len(combos)),
                key=lambda ci: float(np.mean([inner_f1_cache[(ci, vy)] for vy in in_vals])),
            )
            if (best_c_idx, val_yr) not in inner_prob_cache:
                est_w = clone(base_prob).set_params(**combos[best_c_idx]).fit(X_sub, y_sub)
                inner_prob_cache[(best_c_idx, val_yr)] = est_w.predict_proba(X_tr[va_m])[:, 1]
            oof_probs[(mk, "uncalibrated")][va_m] = inner_prob_cache[(best_c_idx, val_yr)]
            best_base = clone(base_search if is_svc else base_prob).set_params(**combos[best_c_idx])

            if val_yr in oof_years_eval:
                cal_splits = _year_splits(yr_sub, list(range(2015, val_yr)), y_sub)
                for cm, meth in [("platt", "sigmoid"), ("isotonic", "isotonic")]:
                    cal_est = CalibratedClassifierCV(
                        clone(best_base), method=meth, cv=cal_splits, ensemble=True
                    )
                    cal_est.fit(X_sub, y_sub)
                    oof_probs[(mk, cm)][va_m] = cal_est.predict_proba(X_tr[va_m])[:, 1]

        # Holdout 2023->2024: select params strictly on 2017..2022 inner splits (matching predict_supervised.py)
        ho_inner = list(range(2017, HOLDOUT_YEAR))
        best_ho_idx = max(
            range(len(combos)),
            key=lambda ci: float(np.mean([inner_f1_cache[(ci, vy)] for vy in ho_inner])),
        )
        best_ho_prm = combos[best_ho_idx]
        ho_best_params[mk] = best_ho_prm
        best_ho = clone(base_prob).set_params(**best_ho_prm).fit(X_tr, y_tr)
        ho_probs[(mk, "uncalibrated")] = best_ho.predict_proba(X_te)[:, 1]
        best_ho_for_cal = clone(base_search if is_svc else base_prob).set_params(**best_ho_prm)
        cal_splits_ho = _year_splits(yr_tr, list(range(2015, HOLDOUT_YEAR)), y_tr)
        for cm, meth in [("platt", "sigmoid"), ("isotonic", "isotonic")]:
            cal_ho = CalibratedClassifierCV(
                clone(best_ho_for_cal), method=meth, cv=cal_splits_ho, ensemble=True
            )
            cal_ho.fit(X_tr, y_tr)
            ho_probs[(mk, cm)] = cal_ho.predict_proba(X_te)[:, 1]
        if write_outputs:
            print(f"  [Exp B] {mk} done", flush=True)

        # FrozenEstimator 2024 sensitivity check (fit base <=2020, calibrate 2021-2022)
        pre20 = yr_tr <= 2020
        cal21_22 = (yr_tr >= 2021) & (yr_tr <= 2022)
        base_pre20 = clone(best_ho).fit(X_tr[pre20], y_tr[pre20])
        for cm, meth in [("frozen_platt", "sigmoid"), ("frozen_isotonic", "isotonic")]:
            frz_cal = CalibratedClassifierCV(
                FrozenEstimator(base_pre20), method=meth, cv=None
            )
            frz_cal.fit(X_tr[cal21_22], y_tr[cal21_22])
            p_frz = frz_cal.predict_proba(X_te)[:, 1]
            m_frz = _safe_binary_metrics(y_te, p_frz, threshold=0.50)
            rows.append(
                {
                    "section": "frozen_sensitivity_2024",
                    "regime": "holdout_2024",
                    "model": mk,
                    "calibration": cm,
                    "threshold_mode": "fixed_0.50",
                    "threshold": 0.50,
                    "best_params": _short_params_str(best_ho_prm),
                    **m_frz,
                    "fold_roc_auc_mean": np.nan,
                    "fold_roc_auc_std": np.nan,
                    "note": "Base fit <=2020, FrozenEstimator calibrated on 2021-2022",
                }
            )

    # Train prevalence constant baseline (causal per fold + holdout)
    oof_prev = np.full(len(tr), np.nan, dtype=float)
    for val_yr in oof_years_eval:
        oof_prev[yr_tr == val_yr] = float(y_tr[yr_tr < val_yr].mean())
    ho_prev = np.full(len(te), float(y_tr.mean()), dtype=float)
    eval_mask = np.isin(yr_tr, oof_years_eval)
    rows.append(
        {
            "section": "main_metrics",
            "regime": "oof_2017_2022",
            "model": "Prevalence_Constant",
            "calibration": "uncalibrated",
            "threshold_mode": "fixed_0.50",
            "threshold": 0.50,
            "best_params": "p=mean(y_train)",
            **_safe_binary_metrics(y_tr[eval_mask], oof_prev[eval_mask], threshold=0.50),
            "fold_roc_auc_mean": 0.5,
            "fold_roc_auc_std": 0.0,
            "note": "Causal train-prevalence reference",
        }
    )
    rows.append(
        {
            "section": "main_metrics",
            "regime": "holdout_2024",
            "model": "Prevalence_Constant",
            "calibration": "uncalibrated",
            "threshold_mode": "fixed_0.50",
            "threshold": 0.50,
            "best_params": "p=mean(y_train)",
            **_safe_binary_metrics(y_te, ho_prev, threshold=0.50),
            "fold_roc_auc_mean": np.nan,
            "fold_roc_auc_std": np.nan,
            "note": "Causal train-prevalence reference",
        }
    )

    # Compute OOF & Holdout rows with fixed 0.50 AND causal CV-tuned thresholds
    oof_tau_curves: dict[tuple[str, str], dict[str, Any]] = {}
    for mk in model_keys:
        for cm in cal_methods:
            p_oof = oof_probs[(mk, cm)]
            p_ho = ho_probs[(mk, cm)]

            # Fold-wise AUC
            fold_aucs = [
                float(roc_auc_score(y_tr[yr_tr == vy], p_oof[yr_tr == vy]))
                for vy in oof_years_eval
                if np.unique(y_tr[yr_tr == vy]).size == 2
            ]
            f_auc_mean = float(np.mean(fold_aucs)) if fold_aucs else float("nan")
            f_auc_std = float(np.std(fold_aucs, ddof=0)) if fold_aucs else float("nan")

            # Causal per-fold threshold tuning for OOF (strictly on the same probability stream!)
            tau_f1_oof_preds = np.zeros(int(eval_mask.sum()), dtype=int)
            tau_bal_oof_preds = np.zeros(int(eval_mask.sum()), dtype=int)
            eval_indices = np.flatnonzero(eval_mask)
            taus_f1_fold: list[float] = []
            taus_bal_fold: list[float] = []
            for vy in oof_years_eval:
                prior_m = (yr_tr < vy) & np.isfinite(p_oof)
                if int(prior_m.sum()) == 0 or np.unique(y_tr[prior_m]).size < 2:
                    t_f1 = 0.50
                    t_bal = 0.50
                else:
                    t_f1 = _tune_threshold(y_tr[prior_m], p_oof[prior_m], "macro_f1")
                    t_bal = _tune_threshold(y_tr[prior_m], p_oof[prior_m], "balanced_acc")
                taus_f1_fold.append(t_f1)
                taus_bal_fold.append(t_bal)
                va_pos = np.flatnonzero(yr_tr[eval_indices] == vy)
                va_global = yr_tr == vy
                tau_f1_oof_preds[va_pos] = (p_oof[va_global] >= t_f1).astype(int)
                tau_bal_oof_preds[va_pos] = (p_oof[va_global] >= t_bal).astype(int)

            # Fixed 0.50 on OOF
            m_oof_05 = _safe_binary_metrics(y_tr[eval_mask], p_oof[eval_mask], threshold=0.50)
            rows.append(
                {
                    "section": "main_metrics",
                    "regime": "oof_2017_2022",
                    "model": mk,
                    "calibration": cm,
                    "threshold_mode": "fixed_0.50",
                    "threshold": 0.50,
                    "best_params": "causal_per_fold",
                    **m_oof_05,
                    "fold_roc_auc_mean": f_auc_mean,
                    "fold_roc_auc_std": f_auc_std,
                    "note": "Pooled OOF 2017-2022 (n=364)",
                }
            )
            # Causal CV-tuned threshold summaries on OOF
            tau_rule = (
                "2017=0.50 fallback (no prior cal OOF), 2018-2022 tuned on prior cal p_oof"
                if cm != "uncalibrated"
                else "tuned on prior uncal p_oof (2015..vy-1)"
            )
            for t_mode, yp_tau, t_list in [
                ("causal_tau_f1", tau_f1_oof_preds, taus_f1_fold),
                ("causal_tau_bal", tau_bal_oof_preds, taus_bal_fold),
            ]:
                y_ev = y_tr[eval_mask]
                tp0 = int(np.sum((y_ev == 0) & (yp_tau == 0)))
                fn0 = int(np.sum((y_ev == 0) & (yp_tau == 1)))
                tp1 = int(np.sum((y_ev == 1) & (yp_tau == 1)))
                fn1 = int(np.sum((y_ev == 1) & (yp_tau == 0)))
                rows.append(
                    {
                        "section": "threshold_tuning",
                        "regime": "oof_2017_2022",
                        "model": mk,
                        "calibration": cm,
                        "threshold_mode": t_mode,
                        "threshold": float(np.mean(t_list)),
                        "best_params": "causal_per_fold",
                        "n": int(y_ev.size),
                        "pos_rate": float(y_ev.mean()),
                        "roc_auc": m_oof_05["roc_auc"],
                        "pr_auc_pos1": m_oof_05["pr_auc_pos1"],
                        "pr_auc_pos0": m_oof_05["pr_auc_pos0"],
                        "brier": m_oof_05["brier"],
                        "logloss": m_oof_05["logloss"],
                        "ece": m_oof_05["ece"],
                        "mce": m_oof_05["mce"],
                        "acc": float(np.mean(yp_tau == y_ev)),
                        "macro_f1": float(
                            f1_score(y_ev, yp_tau, average="macro", labels=[0, 1], zero_division=0)
                        ),
                        "balanced_acc": float(balanced_accuracy_score(y_ev, yp_tau)),
                        "recall_pos0": tp0 / (tp0 + fn0) if (tp0 + fn0) > 0 else float("nan"),
                        "recall_pos1": tp1 / (tp1 + fn1) if (tp1 + fn1) > 0 else float("nan"),
                        "fold_roc_auc_mean": f_auc_mean,
                        "fold_roc_auc_std": f_auc_std,
                        "note": f"Per-fold causal taus ({tau_rule}): {[round(x, 2) for x in t_list]}",
                    }
                )

            # Holdout 2024: fixed 0.50 + causal tau tuned strictly on OOF 2017..2022
            tau_ho_f1 = _tune_threshold(y_tr[eval_mask], p_oof[eval_mask], "macro_f1")
            tau_ho_bal = _tune_threshold(y_tr[eval_mask], p_oof[eval_mask], "balanced_acc")
            for t_mode, tau_val in [
                ("fixed_0.50", 0.50),
                ("causal_tau_f1", tau_ho_f1),
                ("causal_tau_bal", tau_ho_bal),
            ]:
                m_ho = _safe_binary_metrics(y_te, p_ho, threshold=tau_val)
                rows.append(
                    {
                        "section": "main_metrics" if t_mode == "fixed_0.50" else "threshold_tuning",
                        "regime": "holdout_2024",
                        "model": mk,
                        "calibration": cm,
                        "threshold_mode": t_mode,
                        "threshold": tau_val,
                        "best_params": _short_params_str(ho_best_params[mk]),
                        **m_ho,
                        "fold_roc_auc_mean": np.nan,
                        "fold_roc_auc_std": np.nan,
                        "note": "Holdout 2023->2024 (n=59; tau tuned strictly on 2017-2022 OOF)",
                    }
                )

            # Save fold-wise F1 drift info for uncalibrated models
            if cm == "uncalibrated" and mk in ("RF_bal", "LR_bal", "GNB"):
                oof_tau_curves[(mk, cm)] = {
                    "y_oof": y_tr[eval_mask],
                    "p_oof": p_oof[eval_mask],
                    "yr_oof": yr_tr[eval_mask],
                    "y_ho": y_te,
                    "p_ho": p_ho,
                    "tau_f1_folds": taus_f1_fold,
                    "tau_f1_ho": tau_ho_f1,
                }

    # RF n_estimators reconciliation table (50, 100, 300, 500) x (unweighted, balanced)
    if include_rf_reconciliation:
        cv_17_22 = _year_splits(yr_tr, list(range(2017, HOLDOUT_YEAR)), y_tr)
        for n_est in (50, 100, 300, 500):
            for cw_lbl, cw in [("unweighted", None), ("balanced", "balanced")]:
                gs_rf = GridSearchCV(
                    RandomForestClassifier(
                        n_estimators=n_est, random_state=SEED, n_jobs=1, class_weight=cw
                    ),
                    {"max_depth": [3, 6, None], "min_samples_leaf": [1, 2]},
                    cv=cv_17_22,
                    scoring=CLASSIFICATION_SCORER,
                    n_jobs=1,
                    refit=True,
                )
                gs_rf.fit(X_tr, y_tr)
                p_oof_rf = np.full(len(tr), np.nan, dtype=float)
                for tr_i, va_i in cv_17_22:
                    m_i = clone(gs_rf.best_estimator_).fit(X_tr[tr_i], y_tr[tr_i])
                    p_oof_rf[va_i] = m_i.predict_proba(X_tr[va_i])[:, 1]
                m_oof_rf = _safe_binary_metrics(y_tr[eval_mask], p_oof_rf[eval_mask], threshold=0.50)
                p_ho_rf = gs_rf.best_estimator_.predict_proba(X_te)[:, 1]
                m_ho_rf = _safe_binary_metrics(y_te, p_ho_rf, threshold=0.50)
                rows.append(
                    {
                        "section": "rf_reconciliation",
                        "regime": "cv_and_holdout",
                        "model": f"RF_n{n_est}_{cw_lbl}",
                        "calibration": "uncalibrated",
                        "threshold_mode": "fixed_0.50",
                        "threshold": 0.50,
                        "best_params": _short_params_str(gs_rf.best_params_),
                        **m_ho_rf,
                        "fold_roc_auc_mean": float(gs_rf.best_score_),
                        "fold_roc_auc_std": m_oof_rf["roc_auc"],
                        "note": (
                            f"cv_macro_f1={gs_rf.best_score_:.4f}; oof_roc_auc={m_oof_rf['roc_auc']:.4f}; "
                            f"oof_brier={m_oof_rf['brier']:.4f}; holdout_acc={m_ho_rf['acc']:.4f}; "
                            f"holdout_macro_f1={m_ho_rf['macro_f1']:.4f}; holdout_roc_auc={m_ho_rf['roc_auc']:.4f}"
                        ),
                    }
                )

    out_df = pd.DataFrame(rows)
    if write_outputs:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_df.to_csv(out_path, index=False, encoding="utf-8-sig", lineterminator="\n")
    return {
        "df": out_df,
        "oof_probs": oof_probs,
        "ho_probs": ho_probs,
        "y_oof": y_tr[eval_mask],
        "yr_oof": yr_tr[eval_mask],
        "y_ho": y_te,
        "oof_tau_curves": oof_tau_curves,
    }


# ---------------------------------------------------------------------------
# Experiment C: Province-Clustered OOF Regression Inference, Diagnostics & Conformal
# ---------------------------------------------------------------------------


def _reconstruct_reg_oof(
    tr: pd.DataFrame, te: pd.DataFrame, val_years: tuple[int, ...] = (2017, 2018, 2019, 2020, 2021, 2022)
) -> dict[str, dict[str, Any]]:
    """Reconstruct exact OOF (n=366) & holdout (n=59) predictions matching regression_deep_analysis.py."""
    yr_tr = tr["year_t"].to_numpy(dtype=int)
    y_tr = tr["y"].to_numpy(dtype=float)
    c_tr = tr["carry"].to_numpy(dtype=float)
    c_te = te["carry"].to_numpy(dtype=float)
    reg_cv = _year_splits(yr_tr, list(val_years))
    eval_mask = np.isin(yr_tr, val_years)

    def _run_gs(est: Any, grid: dict[str, list[Any]], X_tr_in: Any, X_te_in: Any) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
        gs = GridSearchCV(est, grid, cv=reg_cv, scoring="r2", n_jobs=1, refit=True)
        gs.fit(X_tr_in, y_tr)
        oof = np.full(len(tr), np.nan, dtype=float)
        for ti, vi in reg_cv:
            m_f = clone(gs.best_estimator_)
            if isinstance(X_tr_in, pd.DataFrame):
                m_f.fit(X_tr_in.iloc[ti], y_tr[ti])
                oof[vi] = m_f.predict(X_tr_in.iloc[vi])
            else:
                m_f.fit(X_tr_in[ti], y_tr[ti])
                oof[vi] = m_f.predict(X_tr_in[vi])
        return oof[eval_mask], gs.best_estimator_.predict(X_te_in), dict(gs.best_params_)

    Xtr_8 = tr[REGRESSION_FEATURES].to_numpy(dtype=float)
    Xte_8 = te[REGRESSION_FEATURES].to_numpy(dtype=float)
    Xtr_1 = tr[[REGRESSION_TARGET]].to_numpy(dtype=float)
    Xte_1 = te[[REGRESSION_TARGET]].to_numpy(dtype=float)

    out: dict[str, dict[str, Any]] = {}
    out["Carry-Forward"] = {"oof": c_tr[eval_mask], "ho": c_te.copy(), "params": {}}

    oof_r, ho_r, prm_r = _run_gs(
        Pipeline([("sc", StandardScaler()), ("m", Ridge(random_state=SEED))]),
        {"m__alpha": [0.1, 1.0, 10.0]},
        Xtr_8,
        Xte_8,
    )
    out["Ridge (8F)"] = {"oof": oof_r, "ho": ho_r, "params": prm_r}

    oof_en, ho_en, prm_en = _run_gs(
        Pipeline([("sc", StandardScaler()), ("m", ElasticNet(max_iter=10000, random_state=SEED))]),
        {"m__alpha": [0.005, 0.01, 0.05], "m__l1_ratio": [0.2, 0.5, 0.8]},
        Xtr_8,
        Xte_8,
    )
    out["ElasticNet (8F)"] = {"oof": oof_en, "ho": ho_en, "params": prm_en}

    oof_ar1, ho_ar1, prm_ar1 = _run_gs(
        Pipeline([("sc", StandardScaler()), ("m", Ridge(random_state=SEED))]),
        {"m__alpha": [0.1, 1.0, 10.0]},
        Xtr_1,
        Xte_1,
    )
    out["AR(1) Ridge"] = {"oof": oof_ar1, "ho": ho_ar1, "params": prm_ar1}

    # Delta 6.1 Ridge
    delta_tr = y_tr - c_tr
    best_sc = -np.inf
    best_d_oof = np.full(len(tr), np.nan, dtype=float)
    best_a = 1.0
    for a in [0.1, 1.0, 10.0, 50.0]:
        cand = np.full(len(tr), np.nan, dtype=float)
        r2s = []
        for ti, vi in reg_cv:
            m_d = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=a, random_state=SEED))])
            m_d.fit(Xtr_8[ti], delta_tr[ti])
            cand[vi] = c_tr[vi] + m_d.predict(Xtr_8[vi])
            r2s.append(float(r2_score(y_tr[vi], cand[vi])))
        if float(np.mean(r2s)) > best_sc:
            best_sc = float(np.mean(r2s))
            best_a = a
            best_d_oof = cand
    m_d_full = Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=best_a, random_state=SEED))])
    m_d_full.fit(Xtr_8, delta_tr)
    out["Delta6.1 Ridge"] = {
        "oof": best_d_oof[eval_mask],
        "ho": c_te + m_d_full.predict(Xte_8),
        "params": {"m__alpha": best_a},
    }

    # Panel FE (63 OneHot + Ridge)
    cols_fe = ["province_code", *REGRESSION_FEATURES]
    pre = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), list(REGRESSION_FEATURES)),
            ("prov", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["province_code"]),
        ]
    )
    fe_pipe = Pipeline([("pre", pre), ("m", Ridge(random_state=SEED))])
    oof_fe, ho_fe, prm_fe = _run_gs(fe_pipe, {"m__alpha": [1.0, 10.0, 50.0]}, tr[cols_fe], te[cols_fe])
    out["Panel FE"] = {"oof": oof_fe, "ho": ho_fe, "params": prm_fe}
    return out


def _winkler_score(y: np.ndarray, lo: np.ndarray, hi: np.ndarray, alpha: float) -> float:
    width = hi - lo
    pen_lo = (2.0 / alpha) * np.maximum(lo - y, 0.0)
    pen_hi = (2.0 / alpha) * np.maximum(y - hi, 0.0)
    return float(np.mean(width + pen_lo + pen_hi))


def _causal_train_fence(panel: pd.DataFrame, cfg: dict[str, Any], origin_t: int) -> float:
    feats = list(cfg["features"])
    hist = panel.loc[panel["year"] <= origin_t].dropna(subset=feats).copy()
    sc, grid = fit_sting_labeler(hist, origin_t, feats, cfg["sting"])
    labels = grid.predict(sc.transform(hist[feats]))
    nn = labels[labels >= 0]
    core = int(pd.Series(nn).mode().iloc[0])
    hist_c = hist.loc[labels == core, REGRESSION_TARGET]
    q1, q3 = hist_c.quantile([0.25, 0.75])
    return float(q1 - 0.5 * (q3 - q1))


def run_exp_c_clustered_inference_and_conformal(
    panel: pd.DataFrame,
    cfg: dict[str, Any],
    *,
    write_outputs: bool = False,
    out_path: Path = OUT_EXP_C,
) -> dict[str, Any]:
    """Exp C: n=366 CR1 + block-bootstrap paired OOF inference, residual diagnostics, & adaptive conformal."""
    pairs = attach_pair_codes(panel, build_regression_pairs(panel))
    tr = pairs[pairs["year_t"] < HOLDOUT_YEAR].reset_index(drop=True)
    te = pairs[pairs["year_t"] == HOLDOUT_YEAR].reset_index(drop=True)
    val_years = (2017, 2018, 2019, 2020, 2021, 2022)
    eval_mask = np.isin(tr["year_t"].to_numpy(dtype=int), val_years)
    oof_df = tr.loc[eval_mask].reset_index(drop=True)
    y_oof = oof_df["y"].to_numpy(dtype=float)
    prov_oof = oof_df["province_code"].to_numpy(dtype=int)
    yr_oof = oof_df["year_t"].to_numpy(dtype=int)
    y_ho = te["y"].to_numpy(dtype=float)

    preds = _reconstruct_reg_oof(tr, te, val_years=val_years)

    rows: list[dict[str, Any]] = []

    # C.1 Paired OOF Loss Inference (n=366, G=63)
    comparisons = [
        ("Ridge (8F)", "Carry-Forward"),
        ("Panel FE", "Ridge (8F)"),
        ("Delta6.1 Ridge", "Ridge (8F)"),
        ("Delta6.1 Ridge", "Carry-Forward"),
        ("ElasticNet (8F)", "Ridge (8F)"),
    ]
    for cand, ref in comparisons:
        e_cand = y_oof - preds[cand]["oof"]
        e_ref = y_oof - preds[ref]["oof"]
        for loss_type, d_vec in [
            ("delta_mae", np.abs(e_cand) - np.abs(e_ref)),
            ("delta_mse", e_cand ** 2 - e_ref ** 2),
        ]:
            cr1 = cr1_intercept_inference(d_vec, prov_oof, n_boot=1999, seed=42)
            blk = province_block_bootstrap(d_vec, prov_oof, n_boot=2000, seed=11)
            nz = d_vec[~np.isclose(d_vec, 0.0)]
            w_p = float(stats.wilcoxon(nz).pvalue) if nz.size > 0 else 1.0

            # Year-by-year fold summary
            fold_means: list[float] = []
            fold_wins = 0
            fold_wilcox_ps: list[float] = []
            for vy in val_years:
                fm = yr_oof == vy
                df_vy = d_vec[fm]
                fm_mean = float(df_vy.mean())
                fold_means.append(fm_mean)
                if fm_mean < 0.0:
                    fold_wins += 1
                nz_vy = df_vy[~np.isclose(df_vy, 0.0)]
                w_vy = float(stats.wilcoxon(nz_vy).pvalue) if nz_vy.size > 0 else 1.0
                fold_wilcox_ps.append(w_vy)

            # Cross-year t-test & sign test on 6 fold means
            cross_t_p = float(stats.ttest_1samp(fold_means, 0.0).pvalue)
            sign_p = float(stats.binomtest(fold_wins, len(val_years), p=0.5).pvalue)

            rows.append(
                {
                    "section": "paired_oof_inference",
                    "comparison": f"{cand} vs {ref}",
                    "metric_or_test": loss_type,
                    "regime": "oof_2017_2022",
                    "n": cr1["n"],
                    "g_clusters": cr1["g_clusters"],
                    "estimate": cr1["mean_diff"],
                    "se_iid": cr1["se_iid"],
                    "se_cr1": cr1["se_cr1"],
                    "se_inflation": cr1["se_inflation"],
                    "p_iid": cr1["p_iid"],
                    "p_cr1": cr1["p_cr1"],
                    "p_wcr": cr1["p_wcr"],
                    "p_wilcoxon": w_p,
                    "boot_ci95_lo": blk["boot_ci95_lo"],
                    "boot_ci95_hi": blk["boot_ci95_hi"],
                    "p_boot": blk["p_boot"],
                    "fold_wins": f"{fold_wins}/{len(val_years)}",
                    "aux_stat": cross_t_p,
                    "aux_p": sign_p,
                    "note": f"fold_means={[round(x, 6) for x in fold_means]}",
                }
            )

    # C.2 Residual Diagnostics (OOF n=366 and 2024 Holdout n=59)
    pop = pd.read_csv(POP_PATH)
    oof_pop = oof_df.merge(
        pop[["province_code", "year", "gso_pop_total_thousand"]],
        left_on=["province_code", "year_t"],
        right_on=["province_code", "year"],
        how="left",
    )
    te_pop = te.merge(
        pop[["province_code", "year", "gso_pop_total_thousand"]],
        left_on=["province_code", "year_t"],
        right_on=["province_code", "year"],
        how="left",
    )
    X_oof_8 = oof_df[REGRESSION_FEATURES].to_numpy(dtype=float)
    X_ho_8 = te[REGRESSION_FEATURES].to_numpy(dtype=float)
    log_pop_oof = np.log(oof_pop["gso_pop_total_thousand"].to_numpy(dtype=float))
    log_pop_ho = np.log(te_pop["gso_pop_total_thousand"].to_numpy(dtype=float))

    for m_diag in ("Ridge (8F)", "Panel FE", "Delta6.1 Ridge"):
        res_oof = y_oof - preds[m_diag]["oof"]
        res_ho = y_ho - preds[m_diag]["ho"]

        for reg_lbl, res_arr, X8_arr, lpop_arr, p_codes, yrs_arr in [
            ("oof_2017_2022", res_oof, X_oof_8, log_pop_oof, prov_oof, yr_oof),
            ("holdout_2024", res_ho, X_ho_8, log_pop_ho, te["province_code"].to_numpy(dtype=int), te["year_t"].to_numpy(dtype=int)),
        ]:
            bp8 = koenker_bp_test(X8_arr, res_arr)
            bp_pop = koenker_bp_test(lpop_arr, res_arr)
            sw_stat, sw_p = stats.shapiro(res_arr)
            jb_stat, jb_p = stats.jarque_bera(res_arr)
            skew_v = float(stats.skew(res_arr))
            kurt_v = float(stats.kurtosis(res_arr))

            rows.append(
                {
                    "section": "residual_diagnostics",
                    "comparison": m_diag,
                    "metric_or_test": "bp_8f_and_normality",
                    "regime": reg_lbl,
                    "n": int(res_arr.size),
                    "g_clusters": int(np.unique(p_codes).size),
                    "estimate": bp8["lm_stat"],
                    "se_iid": bp8["r2_aux"],
                    "se_cr1": float(sw_stat),
                    "se_inflation": float(jb_stat),
                    "p_iid": bp8["p_bp"],
                    "p_cr1": float(sw_p),
                    "p_wcr": float(jb_p),
                    "p_wilcoxon": bp_pop["p_bp"],
                    "boot_ci95_lo": skew_v,
                    "boot_ci95_hi": kurt_v,
                    "p_boot": bp_pop["lm_stat"],
                    "fold_wins": "",
                    "aux_stat": bp8["f_stat"],
                    "aux_p": bp8["p_f"],
                    "note": (
                        f"BP_8F LM={bp8['lm_stat']:.3f} (p={bp8['p_bp']:.4f}); "
                        f"BP_log_pop LM={bp_pop['lm_stat']:.3f} (p={bp_pop['p_bp']:.4f}); "
                        f"SW W={sw_stat:.4f} (p={sw_p:.4f}); JB={jb_stat:.3f} (p={jb_p:.4f}); "
                        f"skew={skew_v:.3f}, ex_kurt={kurt_v:.3f}"
                    ),
                }
            )

            if reg_lbl == "oof_2017_2022":
                ac = panel_lag1_autocorr(res_arr, p_codes, yrs_arr)
                rows.append(
                    {
                        "section": "residual_diagnostics",
                        "comparison": m_diag,
                        "metric_or_test": "panel_lag1_autocorr",
                        "regime": reg_lbl,
                        "n": ac["n_pairs"],
                        "g_clusters": int(np.unique(p_codes).size),
                        "estimate": ac["rho_hat"],
                        "se_iid": ac["r1"],
                        "se_cr1": ac["se_cr1"],
                        "se_inflation": ac["dw_panel"],
                        "p_iid": np.nan,
                        "p_cr1": ac["p_cr1"],
                        "p_wcr": np.nan,
                        "p_wilcoxon": np.nan,
                        "boot_ci95_lo": np.nan,
                        "boot_ci95_hi": np.nan,
                        "p_boot": np.nan,
                        "fold_wins": "",
                        "aux_stat": ac["t_cr1"],
                        "aux_p": ac["p_cr1"],
                        "note": (
                            f"n_pairs={ac['n_pairs']}, r1={ac['r1']:.4f}, rho_hat={ac['rho_hat']:.4f}, "
                            f"SE_CR1={ac['se_cr1']:.4f}, p_CR1={ac['p_cr1']:.4f}, DW_panel={ac['dw_panel']:.4f}"
                        ),
                    }
                )
            else:
                # Match 2023->2024 holdout residual against 2022->2023 OOF residual
                prev22 = pd.DataFrame(
                    {
                        "province_code": prov_oof[yr_oof == 2022],
                        "e_prev": res_oof[yr_oof == 2022],
                    }
                )
                cur23 = pd.DataFrame(
                    {"province_code": p_codes, "e_cur": res_arr}
                ).merge(prev22, on="province_code", how="inner")
                e_c = cur23["e_cur"].to_numpy(dtype=float)
                e_p = cur23["e_prev"].to_numpy(dtype=float)
                r1_ho = float(np.corrcoef(e_c, e_p)[0, 1])
                lin_ho = stats.linregress(e_p, e_c)
                sp_ho = stats.spearmanr(e_p, e_c)
                rows.append(
                    {
                        "section": "residual_diagnostics",
                        "comparison": m_diag,
                        "metric_or_test": "holdout_lag1_vs_2022_oof",
                        "regime": reg_lbl,
                        "n": int(len(cur23)),
                        "g_clusters": int(len(cur23)),
                        "estimate": float(lin_ho.slope),
                        "se_iid": r1_ho,
                        "se_cr1": float(lin_ho.stderr),
                        "se_inflation": np.nan,
                        "p_iid": float(lin_ho.pvalue),
                        "p_cr1": float(sp_ho.pvalue),
                        "p_wcr": np.nan,
                        "p_wilcoxon": np.nan,
                        "boot_ci95_lo": float(sp_ho.statistic),
                        "boot_ci95_hi": np.nan,
                        "p_boot": np.nan,
                        "fold_wins": "",
                        "aux_stat": r1_ho,
                        "aux_p": float(lin_ho.pvalue),
                        "note": (
                            f"n_matched={len(cur23)}, r1={r1_ho:.4f}, slope={lin_ho.slope:.4f} "
                            f"(p_ols={lin_ho.pvalue:.4f}), spearman_r={sp_ho.statistic:.4f} (p={sp_ho.pvalue:.4f})"
                        ),
                    }
                )

    # C.3 Out-of-Time Adaptive Conformal Comparison (origin_t in 2019..2023)
    # Build causal Ridge OOF residuals for every origin 2017..2023 (fit strictly < s)
    all_pairs = pairs.copy()
    yr_all = all_pairs["year_t"].to_numpy(dtype=int)
    X_all = all_pairs[REGRESSION_FEATURES].to_numpy(dtype=float)
    y_all = all_pairs["y"].to_numpy(dtype=float)

    causal_oof_res: dict[int, dict[str, Any]] = {}
    for s_yr in range(2017, 2024):
        tr_m = yr_all < s_yr
        va_m = yr_all == s_yr
        first_in = 2016 if s_yr >= 2018 else 2015
        in_splits = _year_splits(yr_all[tr_m], list(range(first_in, s_yr)))
        gs = GridSearchCV(
            Pipeline([("sc", StandardScaler()), ("m", Ridge(random_state=SEED))]),
            {"m__alpha": [0.1, 1.0, 10.0]},
            cv=in_splits,
            scoring="r2",
            n_jobs=1,
            refit=True,
        )
        gs.fit(X_all[tr_m], y_all[tr_m])
        yhat_s = gs.best_estimator_.predict(X_all[va_m])
        causal_oof_res[s_yr] = {
            "X": X_all[va_m],
            "y": y_all[va_m],
            "yhat": yhat_s,
            "res": y_all[va_m] - yhat_s,
            "abs_res": np.abs(y_all[va_m] - yhat_s),
            "years": np.full(int(va_m.sum()), s_yr, dtype=int),
        }

    conformal_origins = (2019, 2020, 2021, 2022, 2023)
    conformal_methods = [
        "Pooled_Split",
        "Rolling_W2",
        "Rolling_W3",
        "ExpWeighted_rho0.5",
        "ExpWeighted_rho0.7",
        "Normalized_Split",
        "OOF_CQR",
    ]
    conf_records: list[dict[str, Any]] = []
    oof_gbr_cache: dict[tuple[float, int], tuple[np.ndarray, np.ndarray]] = {}
    for alpha, nom_lbl in [(0.10, "90%"), (0.20, "80%")]:
        for origin_t in conformal_origins:
            prior_yrs = [s for s in range(2017, origin_t)]
            X_cal = np.vstack([causal_oof_res[s]["X"] for s in prior_yrs])
            abs_cal = np.concatenate([causal_oof_res[s]["abs_res"] for s in prior_yrs])
            yrs_cal = np.concatenate([causal_oof_res[s]["years"] for s in prior_yrs])

            X_test = causal_oof_res[origin_t]["X"]
            y_test = causal_oof_res[origin_t]["y"]
            yhat_test = causal_oof_res[origin_t]["yhat"]
            fence_t = _causal_train_fence(panel, cfg, origin_t)
            actual_low = y_test < fence_t

            # Precompute CQR once per (alpha, origin_t) with cached OOF GBR predictions
            pre_m = yr_all < origin_t
            cqr_lo, cqr_hi = cqr_bounds(
                X_all[pre_m],
                y_all[pre_m],
                yr_all[pre_m],
                2017,
                X_test,
                alpha,
                seed=SEED,
                oof_gbr_cache=oof_gbr_cache,
            )

            for meth in conformal_methods:
                if meth == "Pooled_Split":
                    q = conformal_quantile(abs_cal, alpha)
                    lo, hi = yhat_test - q, yhat_test + q
                elif meth == "Rolling_W2":
                    sel = yrs_cal >= (origin_t - 2)
                    q = conformal_quantile(abs_cal[sel], alpha)
                    lo, hi = yhat_test - q, yhat_test + q
                elif meth == "Rolling_W3":
                    sel = yrs_cal >= (origin_t - 3)
                    q = conformal_quantile(abs_cal[sel], alpha)
                    lo, hi = yhat_test - q, yhat_test + q
                elif meth.startswith("ExpWeighted_rho"):
                    rho = float(meth.split("rho")[1])
                    w = rho ** (origin_t - 1 - yrs_cal)
                    q = weighted_conformal_quantile(abs_cal, w, alpha)
                    lo, hi = yhat_test - q, yhat_test + q
                elif meth == "Normalized_Split":
                    lo, hi = normalized_conformal_bounds(
                        X_cal, abs_cal, yrs_cal, X_test, yhat_test, alpha
                    )
                elif meth == "OOF_CQR":
                    lo, hi = cqr_lo, cqr_hi
                else:
                    raise ValueError(meth)

                widths = hi - lo
                cov = float(np.mean((y_test >= lo) & (y_test <= hi)))
                wink = _winkler_score(y_test, lo, hi, alpha)
                alerts = lo < fence_t
                n_alert = int(alerts.sum())
                tp_alert = int(np.sum(alerts & actual_low))
                n_low = int(actual_low.sum())
                prec_alert = tp_alert / n_alert if n_alert > 0 else float("nan")
                rec_alert = tp_alert / n_low if n_low > 0 else float("nan")

                rec = {
                    "section": "conformal_fold",
                    "comparison": meth,
                    "metric_or_test": f"conformal_{nom_lbl}",
                    "regime": f"origin={origin_t}->target={origin_t + 1}",
                    "n": int(len(y_test)),
                    "g_clusters": int(len(abs_cal)),
                    "estimate": cov,
                    "se_iid": float(np.mean(widths)),
                    "se_cr1": float(np.median(widths)),
                    "se_inflation": float(np.std(widths, ddof=0)),
                    "p_iid": wink,
                    "p_cr1": prec_alert,
                    "p_wcr": rec_alert,
                    "p_wilcoxon": float(n_alert),
                    "boot_ci95_lo": float(tp_alert),
                    "boot_ci95_hi": float(n_low),
                    "p_boot": fence_t,
                    "fold_wins": "",
                    "aux_stat": float(alpha),
                    "aux_p": float(origin_t),
                    "note": (
                        f"cov={cov:.4f}, mean_w={np.mean(widths):.4f}, winkler={wink:.4f}, "
                        f"alert={tp_alert}/{n_alert} (actual_low={n_low}, fence={fence_t:.4f})"
                    ),
                }
                rows.append(rec)
                conf_records.append(rec)

        # Aggregate across 2019..2023 origins
        sub_c = pd.DataFrame(
            [r for r in conf_records if r["metric_or_test"] == f"conformal_{nom_lbl}"]
        )
        for meth, grp in sub_c.groupby("comparison", sort=False):
            cov_m = float(grp["estimate"].mean())
            mw_m = float(grp["se_iid"].mean())
            wink_m = float(grp["p_iid"].mean())
            tp_sum = float(grp["boot_ci95_lo"].sum())
            al_sum = float(grp["p_wilcoxon"].sum())
            low_sum = float(grp["boot_ci95_hi"].sum())
            rows.append(
                {
                    "section": "conformal_summary_2019_2023",
                    "comparison": str(meth),
                    "metric_or_test": f"conformal_{nom_lbl}",
                    "regime": "mean_origins_2019_2023",
                    "n": int(grp["n"].sum()),
                    "g_clusters": int(len(grp)),
                    "estimate": cov_m,
                    "se_iid": mw_m,
                    "se_cr1": float(grp["se_cr1"].mean()),
                    "se_inflation": float(grp["se_inflation"].mean()),
                    "p_iid": wink_m,
                    "p_cr1": tp_sum / al_sum if al_sum > 0 else float("nan"),
                    "p_wcr": tp_sum / low_sum if low_sum > 0 else float("nan"),
                    "p_wilcoxon": al_sum,
                    "boot_ci95_lo": tp_sum,
                    "boot_ci95_hi": low_sum,
                    "p_boot": np.nan,
                    "fold_wins": "",
                    "aux_stat": alpha,
                    "aux_p": np.nan,
                    "note": f"Mean across 5 targets (2020-2024): cov={cov_m:.4f}, width={mw_m:.4f}, winkler={wink_m:.4f}",
                }
            )

    out_df = pd.DataFrame(rows)
    if write_outputs:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_df.to_csv(out_path, index=False, encoding="utf-8-sig", lineterminator="\n")
    return {"df": out_df, "preds": preds}


# ---------------------------------------------------------------------------
# Experiment D: Common-Sample Silhouettes, Agglomerative/GMM & Cross-Algo Bootstrap
# ---------------------------------------------------------------------------


def _eval_clustering_row(
    section: str,
    dataset: str,
    method: str,
    X: np.ndarray,
    labels: np.ndarray,
    ref_sting: np.ndarray | None,
    common_mask: np.ndarray | None = None,
) -> dict[str, Any]:
    clusters = sorted(int(c) for c in set(labels) if c >= 0)
    k = len(clusters)
    sizes = sorted([int((labels == c).sum()) for c in clusters], reverse=True)
    noise_ratio = float((labels == -1).mean())
    nn = labels >= 0
    if k >= 2 and int(nn.sum()) > k:
        sil_own = float(silhouette_score(X[nn], labels[nn]))
        db_own = float(davies_bouldin_score(X[nn], labels[nn]))
        ch_own = float(calinski_harabasz_score(X[nn], labels[nn]))
    else:
        sil_own, db_own, ch_own = float("nan"), float("nan"), float("nan")

    sil_common = float("nan")
    n_common = 0
    if common_mask is not None:
        n_common = int(common_mask.sum())
        if len(set(labels[common_mask])) >= 2 and n_common > len(set(labels[common_mask])):
            sil_common = float(silhouette_score(X[common_mask], labels[common_mask]))

    ari_full, ari_nn = float("nan"), float("nan")
    if ref_sting is not None:
        ari_full = float(adjusted_rand_score(ref_sting, labels))
        both = (ref_sting >= 0) & (labels >= 0)
        if int(both.sum()) >= 2:
            ari_nn = float(adjusted_rand_score(ref_sting[both], labels[both]))

    return {
        "section": section,
        "dataset": dataset,
        "method": method,
        "n_total": int(len(X)),
        "n_common": n_common,
        "k": k,
        "noise_ratio": noise_ratio,
        "sizes_top5": str(sizes[:5]),
        "silhouette_own": sil_own,
        "silhouette_common": sil_common,
        "davies_bouldin": db_own,
        "calinski_harabasz": ch_own,
        "ari_full_vs_sting": ari_full,
        "ari_nonnoise_vs_sting": ari_nn,
        "bic": float("nan"),
        "aic": float("nan"),
        "log_likelihood": float("nan"),
        "retention_mean": float("nan"),
        "retention_ci95_lo": float("nan"),
        "retention_ci95_hi": float("nan"),
        "jaccard_mean_macro": float("nan"),
        "jaccard_largest": float("nan"),
        "sil_boot_mean": float("nan"),
        "sil_boot_ci95_lo": float("nan"),
        "sil_boot_ci95_hi": float("nan"),
        "note": "",
    }


def _run_bootstrap_for_algo(
    fit_df: pd.DataFrame,
    feats: list[str],
    algo_name: str,
    orig_labels: np.ndarray,
    fit_fn: Any,
    n_boot: int,
    seed: int = 11,
) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    prov_arr = fit_df["province_code"].to_numpy(dtype=int)
    provs = np.sort(fit_df["province_code"].unique())
    X_all = fit_df[feats].to_numpy(dtype=float)
    idx_by_prov = {int(p): np.flatnonzero(prov_arr == p) for p in provs}
    orig_ids = sorted(int(c) for c in np.unique(orig_labels) if c >= 0)
    largest_orig_id = max(orig_ids, key=lambda c: int((orig_labels == c).sum()))

    rates = np.full(n_boot, np.nan, dtype=float)
    sils = np.full(n_boot, np.nan, dtype=float)
    aris = np.full(n_boot, np.nan, dtype=float)
    ks = np.zeros(n_boot, dtype=int)
    jac_macro = np.full(n_boot, np.nan, dtype=float)
    jac_largest = np.full(n_boot, np.nan, dtype=float)

    for b in range(n_boot):
        draws = rng.integers(0, len(provs), size=len(provs))
        idx = np.concatenate([idx_by_prov[int(provs[d])] for d in draws])
        Xs = X_all[idx]
        os_ = orig_labels[idx]
        Xz = StandardScaler().fit_transform(Xs)
        lab_b = fit_fn(Xz)
        b_ids = [int(c) for c in np.unique(lab_b) if c >= 0]
        ks[b] = len(b_ids)
        mapping, jac_map = match_by_jaccard(lab_b, os_, orig_ids)
        kept = keep_mask(lab_b, os_, mapping)
        rates[b] = float(kept.mean())
        aris[b] = float(adjusted_rand_score(os_, lab_b))
        jac_macro[b] = float(np.mean(list(jac_map.values())))
        jac_largest[b] = float(jac_map.get(largest_orig_id, 0.0))
        nn = lab_b >= 0
        if np.unique(lab_b[nn]).size >= 2 and int(nn.sum()) > np.unique(lab_b[nn]).size:
            sils[b] = float(silhouette_score(Xz[nn], lab_b[nn]))

    valid_sils = sils[np.isfinite(sils)]
    k_counts = dict(sorted(Counter(ks.tolist()).items()))
    k_mode = max(k_counts.items(), key=lambda kv: kv[1])[0]
    return {
        "section": "province_bootstrap_200",
        "dataset": f"2011-2023 (n={len(fit_df)}, B={n_boot})",
        "method": algo_name,
        "n_total": int(len(fit_df)),
        "n_common": int(len(provs)),
        "k": int(k_mode),
        "noise_ratio": float((orig_labels == -1).mean()),
        "sizes_top5": str(k_counts),
        "silhouette_own": float(np.nanmean(aris)),
        "silhouette_common": float(np.nanstd(rates, ddof=1)),
        "davies_bouldin": float(np.nanmedian(rates)),
        "calinski_harabasz": float(valid_sils.size),
        "ari_full_vs_sting": float(np.nanmean(aris)),
        "ari_nonnoise_vs_sting": float(np.nanstd(aris, ddof=1)),
        "bic": float("nan"),
        "aic": float("nan"),
        "log_likelihood": float("nan"),
        "retention_mean": float(np.mean(rates)),
        "retention_ci95_lo": float(np.percentile(rates, 2.5)),
        "retention_ci95_hi": float(np.percentile(rates, 97.5)),
        "jaccard_mean_macro": float(np.mean(jac_macro)),
        "jaccard_largest": float(np.mean(jac_largest)),
        "sil_boot_mean": float(np.mean(valid_sils)) if valid_sils.size else float("nan"),
        "sil_boot_ci95_lo": float(np.percentile(valid_sils, 2.5)) if valid_sils.size else float("nan"),
        "sil_boot_ci95_hi": float(np.percentile(valid_sils, 97.5)) if valid_sils.size else float("nan"),
        "note": f"k_dist={k_counts}; valid_sil={valid_sils.size}/{n_boot}; ari_vs_orig={np.mean(aris):.4f}",
    }


def run_exp_d_unsupervised_and_bootstrap(
    panel: pd.DataFrame,
    cfg: dict[str, Any],
    *,
    n_boot: int = 200,
    write_outputs: bool = False,
    out_path: Path = OUT_EXP_D,
) -> dict[str, Any]:
    """Exp D: Common-sample silhouettes (n=631, n=680), Agglomerative & GMM on n=808, & 200 province bootstraps."""
    feats = list(cfg["features"])
    sp = dict(cfg["sting"])
    rows: list[dict[str, Any]] = []

    # D.1 Common-Sample Silhouettes on 2011-2023 (n=808 -> common 631) & 2011-2024 (n=869 -> common 680)
    fit_23 = panel.loc[panel["year"] <= HOLDOUT_YEAR].dropna(subset=feats).copy().reset_index(drop=True)
    X23_z = StandardScaler().fit_transform(fit_23[feats])
    fit_24 = panel.dropna(subset=feats).copy().reset_index(drop=True)
    X24_z = StandardScaler().fit_transform(fit_24[feats])

    common_counts: dict[str, int] = {}
    labels_23_map: dict[str, np.ndarray] = {}

    for ds_lbl, Xz in [("2011-2023 (n=808)", X23_z), ("2011-2024 (n=869)", X24_z)]:
        m_st = STING(n_levels=sp["n_levels"], factor=sp["factor"], min_count=sp["min_count"]).fit(Xz)
        l_st = m_st.cluster(level=sp["cluster_level"], connectivity=sp["connectivity"])
        l_db = DBSCAN(eps=0.2, min_samples=5).fit_predict(Xz)
        common = (l_st >= 0) & (l_db >= 0)
        common_counts[ds_lbl] = int(common.sum())

        algos = [
            ("STING (3/4/5/2)", l_st),
            ("KMeans (k=2)", KMeans(n_clusters=2, n_init=10, random_state=SEED).fit_predict(Xz)),
            ("KMeans (k=3)", KMeans(n_clusters=3, n_init=10, random_state=SEED).fit_predict(Xz)),
            ("KMeans (k=4)", KMeans(n_clusters=4, n_init=10, random_state=SEED).fit_predict(Xz)),
            ("KMeans (k=5)", KMeans(n_clusters=5, n_init=10, random_state=SEED).fit_predict(Xz)),
            ("DBSCAN (eps=0.2, min_samples=5)", l_db),
            ("Agglomerative Ward (k=3)", AgglomerativeClustering(n_clusters=3, linkage="ward").fit_predict(Xz)),
            ("GMM full (k=3)", GaussianMixture(n_components=3, covariance_type="full", n_init=10, random_state=SEED).fit_predict(Xz)),
        ]
        if ds_lbl.startswith("2011-2023"):
            for name, lbl in algos:
                labels_23_map[name] = lbl
        for name, lbl in algos:
            rec = _eval_clustering_row("common_sample_silhouette", ds_lbl, name, Xz, lbl, l_st, common)
            rec["note"] = f"n_common={int(common.sum())}"
            rows.append(rec)

    # D.2 Complete Unsupervised Baselines on exact n=808 pooled space
    ref_st_808 = labels_23_map["STING (3/4/5/2)"]
    for linkage in ("ward", "average", "complete", "single"):
        for k_cl in (2, 3, 4):
            lbl = AgglomerativeClustering(
                n_clusters=k_cl, metric="euclidean", linkage=linkage
            ).fit_predict(X23_z)
            rec = _eval_clustering_row(
                "agglomerative_808",
                "2011-2023 (n=808)",
                f"Agglomerative {linkage} (k={k_cl})",
                X23_z,
                lbl,
                ref_st_808,
            )
            rec["note"] = f"linkage={linkage}, k={k_cl}"
            rows.append(rec)

    gmm_rows: list[dict[str, Any]] = []
    for cov_type in ("full", "diag"):
        for k_g in (2, 3, 4, 5):
            gm = GaussianMixture(
                n_components=k_g, covariance_type=cov_type, n_init=10, random_state=SEED
            ).fit(X23_z)
            lbl = gm.predict(X23_z)
            rec = _eval_clustering_row(
                "gmm_808",
                "2011-2023 (n=808)",
                f"GMM {cov_type} (k={k_g})",
                X23_z,
                lbl,
                ref_st_808,
            )
            rec["bic"] = float(gm.bic(X23_z))
            rec["aic"] = float(gm.aic(X23_z))
            rec["log_likelihood"] = float(gm.score(X23_z) * len(X23_z))
            rec["note"] = f"cov={cov_type}, BIC={rec['bic']:.2f}, AIC={rec['aic']:.2f}"
            rows.append(rec)
            gmm_rows.append(rec)

    # Mark BIC/AIC optimal GMM
    best_bic = min(gmm_rows, key=lambda r: r["bic"])
    best_aic = min(gmm_rows, key=lambda r: r["aic"])
    best_bic["note"] += " [BIC-optimal]"
    best_aic["note"] += " [AIC-optimal]"

    # D.3 Cross-Algorithm 200 Province-Cluster Bootstraps (seed=11)
    boot_specs = [
        (
            "STING (3/4/5/2)",
            ref_st_808,
            lambda Xz: STING(
                n_levels=sp["n_levels"], factor=sp["factor"], min_count=sp["min_count"]
            )
            .fit(Xz)
            .cluster(level=sp["cluster_level"], connectivity=sp["connectivity"]),
        ),
        (
            "KMeans (k=2)",
            labels_23_map["KMeans (k=2)"],
            lambda Xz: KMeans(n_clusters=2, n_init=10, random_state=SEED).fit_predict(Xz),
        ),
        (
            "KMeans (k=3)",
            labels_23_map["KMeans (k=3)"],
            lambda Xz: KMeans(n_clusters=3, n_init=10, random_state=SEED).fit_predict(Xz),
        ),
        (
            "Agglomerative Ward (k=3)",
            labels_23_map["Agglomerative Ward (k=3)"],
            lambda Xz: AgglomerativeClustering(n_clusters=3, linkage="ward").fit_predict(Xz),
        ),
        (
            "DBSCAN (eps=0.2, min_samples=5)",
            labels_23_map["DBSCAN (eps=0.2, min_samples=5)"],
            lambda Xz: DBSCAN(eps=0.2, min_samples=5).fit_predict(Xz),
        ),
    ]
    for b_name, orig_lbl, fit_fn in boot_specs:
        rows.append(
            _run_bootstrap_for_algo(fit_23, feats, b_name, orig_lbl, fit_fn, n_boot=n_boot, seed=11)
        )

    out_df = pd.DataFrame(rows)
    if write_outputs:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_df.to_csv(out_path, index=False, encoding="utf-8-sig", lineterminator="\n")
    return {
        "df": out_df,
        "n_common_2011_2023": common_counts["2011-2023 (n=808)"],
        "n_common_2011_2024": common_counts["2011-2024 (n=869)"],
    }


# ---------------------------------------------------------------------------
# Experiment E: Regime-Shift Windows & STING Algorithmic Benchmarks
# ---------------------------------------------------------------------------


def _pci_deconfounded_and_cr1(
    sub_df: pd.DataFrame, labels: np.ndarray, pci_df: pd.DataFrame
) -> tuple[float, float]:
    """Compute PCI_dm KW p-value (<=2022, clusters>=5 obs) & Year-FE CR1 p (largest cluster vs rest)."""
    merged = sub_df[["province_code", "year"]].assign(cluster=labels).merge(
        pci_df[["province_code", "year", "pci_weighted_score"]],
        on=["province_code", "year"],
        how="inner",
    )
    merged = merged.loc[merged["year"] <= 2022].dropna(subset=["pci_weighted_score"]).copy()
    merged["pci_dm"] = merged["pci_weighted_score"] - merged.groupby("year")[
        "pci_weighted_score"
    ].transform("median")

    nn = merged.loc[merged["cluster"] >= 0]
    groups = [
        grp["pci_dm"].to_numpy(dtype=float)
        for _, grp in nn.groupby("cluster")
        if len(grp) >= 5
    ]
    p_kw = float(stats.kruskal(*groups).pvalue) if len(groups) >= 2 else float("nan")

    # Year-FE CR1: largest cluster vs rest (noise + smaller clusters, or vs noise if 2 groups)
    p_cr1 = float("nan")
    if not nn.empty:
        counts = nn["cluster"].value_counts()
        largest_c = int(counts.index[0])
        D_bin = (merged["cluster"] == largest_c).astype(float).to_numpy()[:, None]
        if 0 < int(D_bin.sum()) < len(merged):
            Z_yr = _build_controls_matrix(merged, "year")
            res = fit_fe_cluster_ols(
                merged["pci_weighted_score"].to_numpy(dtype=float),
                D_bin,
                Z_yr,
                merged["province_code"].to_numpy(dtype=int),
                n_boot=0,
            )
            if res is not None:
                p_cr1 = float(res["p_cr1"])
    return p_kw, p_cr1


def run_exp_e_regime_and_sting_bench(
    panel: pd.DataFrame,
    cfg: dict[str, Any],
    *,
    n_reps: int = 200,
    write_outputs: bool = False,
    out_path: Path = OUT_EXP_E,
) -> dict[str, Any]:
    """Exp E: Expanding vs Rolling Windows, STING Regime Shift, significance_z Sweep & query_top_down Benchmark."""
    rows: list[dict[str, Any]] = []
    feats = list(cfg["features"])
    sp = dict(cfg["sting"])

    # E.1 Expanding vs Rolling Window Supervised Evaluation (origins 2018..2023)
    reg_pairs = build_regression_pairs(panel)
    yr_r = reg_pairs["year_t"].to_numpy(dtype=int)
    X_r = reg_pairs[REGRESSION_FEATURES].to_numpy(dtype=float)
    y_r = reg_pairs["y"].to_numpy(dtype=float)
    c_r = reg_pairs["carry"].to_numpy(dtype=float)

    origins_e = (2018, 2019, 2020, 2021, 2022, 2023)
    windows = [
        ("expanding", None),
        ("rolling_W3", 3),
        ("rolling_W5", 5),
        ("rolling_W7", 7),
    ]
    model_defs = [
        ("Carry-Forward", "carry", {}),
        ("Ridge_fixed_a0.1", "ridge_fixed", {"m__alpha": 0.1}),
        ("Ridge_tuned", "ridge_tuned", {"m__alpha": [0.1, 1.0, 10.0]}),
        ("ElasticNet_fixed", "en_fixed", {"m__alpha": 0.005, "m__l1_ratio": 0.2}),
        (
            "ElasticNet_tuned",
            "en_tuned",
            {"m__alpha": [0.005, 0.01, 0.05], "m__l1_ratio": [0.2, 0.5, 0.8]},
        ),
    ]

    e1_records: list[dict[str, Any]] = []
    for w_name, w_len in windows:
        for origin_t in origins_e:
            min_yr = 2011 if w_len is None else max(2011, origin_t - w_len)
            tr_m = (yr_r >= min_yr) & (yr_r < origin_t)
            te_m = yr_r == origin_t
            X_tr_w, y_tr_w, yr_tr_w = X_r[tr_m], y_r[tr_m], yr_r[tr_m]
            X_te_w, y_te_w, c_te_w = X_r[te_m], y_r[te_m], c_r[te_m]

            for m_lbl, m_kind, m_prm in model_defs:
                chosen_str = _short_params_str(m_prm) if "fixed" in m_kind else "default"
                if m_kind == "carry":
                    yhat = c_te_w.copy()
                elif m_kind == "ridge_fixed":
                    est = Pipeline([("sc", StandardScaler()), ("m", Ridge(random_state=SEED))])
                    est.set_params(**m_prm).fit(X_tr_w, y_tr_w)
                    yhat = est.predict(X_te_w)
                elif m_kind == "en_fixed":
                    est = Pipeline(
                        [("sc", StandardScaler()), ("m", ElasticNet(max_iter=10000, random_state=SEED))]
                    )
                    est.set_params(**m_prm).fit(X_tr_w, y_tr_w)
                    yhat = est.predict(X_te_w)
                elif m_kind in ("ridge_tuned", "en_tuned"):
                    uniq_tr = sorted(int(y) for y in np.unique(yr_tr_w))
                    # 1-step-ahead within-window CV (skip earliest year so train is non-empty)
                    in_vals = uniq_tr[1:]
                    in_splits = [
                        (np.flatnonzero(yr_tr_w < vy), np.flatnonzero(yr_tr_w == vy))
                        for vy in in_vals
                    ]
                    base = (
                        Pipeline([("sc", StandardScaler()), ("m", Ridge(random_state=SEED))])
                        if m_kind == "ridge_tuned"
                        else Pipeline(
                            [("sc", StandardScaler()), ("m", ElasticNet(max_iter=10000, random_state=SEED))]
                        )
                    )
                    gs = GridSearchCV(base, m_prm, cv=in_splits, scoring="r2", n_jobs=1, refit=True)
                    gs.fit(X_tr_w, y_tr_w)
                    yhat = gs.best_estimator_.predict(X_te_w)
                    chosen_str = _short_params_str(gs.best_params_)
                else:
                    raise ValueError(m_kind)

                mae = float(mean_absolute_error(y_te_w, yhat))
                rmse = float(np.sqrt(mean_squared_error(y_te_w, yhat)))
                r2 = float(r2_score(y_te_w, yhat))
                bias = float(np.mean(y_te_w - yhat))
                rec = {
                    "section": "window_regime_fold",
                    "regime_or_box": f"origin={origin_t}->target={origin_t + 1}",
                    "window_or_param": w_name,
                    "method": m_lbl,
                    "n_train": int(tr_m.sum()),
                    "n_eval": int(te_m.sum()),
                    "k_or_dense": np.nan,
                    "noise_or_pruned": np.nan,
                    "mae": mae,
                    "rmse": rmse,
                    "r2": r2,
                    "bias": bias,
                    "silhouette": np.nan,
                    "coverage": np.nan,
                    "ari_full": np.nan,
                    "ari_nonnoise": np.nan,
                    "pci_dm_kw_p": np.nan,
                    "pci_cr1_p": np.nan,
                    "time_td_ms": np.nan,
                    "time_rect_ms": np.nan,
                    "speedup": np.nan,
                    "exact_match": np.nan,
                    "note": f"train={min_yr}-{origin_t - 1}; params={chosen_str}",
                }
                rows.append(rec)
                e1_records.append(rec)

    e1_df = pd.DataFrame(e1_records)
    for (w_name, m_lbl), grp in e1_df.groupby(["window_or_param", "method"], sort=False):
        rows.append(
            {
                "section": "window_regime_summary",
                "regime_or_box": "mean_origins_2018_2023",
                "window_or_param": str(w_name),
                "method": str(m_lbl),
                "n_train": int(grp["n_train"].mean()),
                "n_eval": int(grp["n_eval"].sum()),
                "k_or_dense": np.nan,
                "noise_or_pruned": np.nan,
                "mae": float(grp["mae"].mean()),
                "rmse": float(grp["rmse"].mean()),
                "r2": float(grp["r2"].mean()),
                "bias": float(grp["bias"].mean()),
                "silhouette": np.nan,
                "coverage": np.nan,
                "ari_full": np.nan,
                "ari_nonnoise": np.nan,
                "pci_dm_kw_p": np.nan,
                "pci_cr1_p": np.nan,
                "time_td_ms": np.nan,
                "time_rect_ms": np.nan,
                "speedup": np.nan,
                "exact_match": np.nan,
                "note": f"2024_bias={float(grp.iloc[-1]['bias']):+.4f}; 2024_MAE={float(grp.iloc[-1]['mae']):.4f}",
            }
        )

    # E.2 Regime-Shift STING Grid Stability (2011-2018 vs 2019-2023/2024 & 5-yr Rolling STING)
    ref_df = panel.loc[panel["year"] <= HOLDOUT_YEAR].dropna(subset=feats).copy().reset_index(drop=True)
    ref_sc = StandardScaler().fit(ref_df[feats])
    ref_m = STING(n_levels=sp["n_levels"], factor=sp["factor"], min_count=sp["min_count"]).fit(
        ref_sc.transform(ref_df[feats])
    )
    ref_lbl_tr = ref_m.cluster(level=sp["cluster_level"], connectivity=sp["connectivity"])
    all_obs = panel.dropna(subset=feats).copy().reset_index(drop=True)
    all_obs_frz = ref_m.predict(ref_sc.transform(all_obs[feats]))

    for r_lbl, r_mask in [
        ("2011-2018", all_obs["year"] <= 2018),
        ("2019-2023", (all_obs["year"] >= 2019) & (all_obs["year"] <= 2023)),
        ("2019-2024", all_obs["year"] >= 2019),
    ]:
        sub_r = all_obs.loc[r_mask].reset_index(drop=True)
        Xz_r = StandardScaler().fit_transform(sub_r[feats])
        m_r = STING(n_levels=sp["n_levels"], factor=sp["factor"], min_count=sp["min_count"]).fit(Xz_r)
        l_r = m_r.cluster(level=sp["cluster_level"], connectivity=sp["connectivity"])
        frz_sub = all_obs_frz[r_mask.to_numpy()]
        sizes_r = sorted([int((l_r == c).sum()) for c in range(m_r.n_clusters_)], reverse=True)
        nn_r = l_r >= 0
        sil_r = (
            float(silhouette_score(Xz_r[nn_r], l_r[nn_r]))
            if len(set(l_r[nn_r])) >= 2 and int(nn_r.sum()) > len(set(l_r[nn_r]))
            else float("nan")
        )
        both_r = (l_r >= 0) & (frz_sub >= 0)
        ari_nn_r = (
            float(adjusted_rand_score(frz_sub[both_r], l_r[both_r]))
            if int(both_r.sum()) >= 2
            else float("nan")
        )
        rows.append(
            {
                "section": "sting_regime_shift",
                "regime_or_box": r_lbl,
                "window_or_param": "refit_regime",
                "method": "STING (3/4/5/2)",
                "n_train": int(len(sub_r)),
                "n_eval": int(len(sub_r)),
                "k_or_dense": int(m_r.n_clusters_),
                "noise_or_pruned": float((l_r == -1).mean()),
                "mae": np.nan,
                "rmse": np.nan,
                "r2": np.nan,
                "bias": np.nan,
                "silhouette": sil_r,
                "coverage": float((l_r >= 0).mean()),
                "ari_full": float(adjusted_rand_score(frz_sub, l_r)),
                "ari_nonnoise": ari_nn_r,
                "pci_dm_kw_p": np.nan,
                "pci_cr1_p": np.nan,
                "time_td_ms": np.nan,
                "time_rect_ms": np.nan,
                "speedup": np.nan,
                "exact_match": np.nan,
                "note": f"sizes={sizes_r}; dense_cells={len(m_r.label_of_)}",
            }
        )

    for origin_t in origins_e:
        nxt_df = all_obs.loc[all_obs["year"] == origin_t + 1]
        exp_df = all_obs.loc[all_obs["year"] <= origin_t]
        rol_df = all_obs.loc[(all_obs["year"] >= origin_t - 4) & (all_obs["year"] <= origin_t)]

        sc_exp = StandardScaler().fit(exp_df[feats])
        m_exp = STING(n_levels=sp["n_levels"], factor=sp["factor"], min_count=sp["min_count"]).fit(
            sc_exp.transform(exp_df[feats])
        )
        m_exp.cluster(level=sp["cluster_level"], connectivity=sp["connectivity"])
        pred_exp = m_exp.predict(sc_exp.transform(nxt_df[feats]))

        sc_rol = StandardScaler().fit(rol_df[feats])
        m_rol = STING(n_levels=sp["n_levels"], factor=sp["factor"], min_count=sp["min_count"]).fit(
            sc_rol.transform(rol_df[feats])
        )
        l_rol = m_rol.cluster(level=sp["cluster_level"], connectivity=sp["connectivity"])
        pred_rol = m_rol.predict(sc_rol.transform(nxt_df[feats]))

        both_nxt = (pred_exp >= 0) & (pred_rol >= 0)
        ari_nn_nxt = (
            float(adjusted_rand_score(pred_exp[both_nxt], pred_rol[both_nxt]))
            if int(both_nxt.sum()) >= 2
            else float("nan")
        )
        rows.append(
            {
                "section": "sting_rolling_5yr",
                "regime_or_box": f"train={origin_t - 4}-{origin_t}->val={origin_t + 1}",
                "window_or_param": "rolling_5yr_vs_expanding",
                "method": "STING (3/4/5/2)",
                "n_train": int(len(rol_df)),
                "n_eval": int(len(nxt_df)),
                "k_or_dense": int(m_rol.n_clusters_),
                "noise_or_pruned": float((l_rol == -1).mean()),
                "mae": np.nan,
                "rmse": np.nan,
                "r2": np.nan,
                "bias": np.nan,
                "silhouette": float((pred_exp >= 0).mean()),
                "coverage": float((pred_rol >= 0).mean()),
                "ari_full": float(adjusted_rand_score(pred_exp, pred_rol)),
                "ari_nonnoise": ari_nn_nxt,
                "pci_dm_kw_p": np.nan,
                "pci_cr1_p": np.nan,
                "time_td_ms": np.nan,
                "time_rect_ms": np.nan,
                "speedup": np.nan,
                "exact_match": np.nan,
                "note": f"expanding_cov={float((pred_exp >= 0).mean()):.4f}; rolling_cov={float((pred_rol >= 0).mean()):.4f}",
            }
        )

    # E.3 STING.significance_z Sweep on n=808 (<=2023)
    X808_z = ref_sc.transform(ref_df[feats])
    ho24_df = panel.loc[panel["year"] == 2024].dropna(subset=feats).copy().reset_index(drop=True)
    Xho24_z = ref_sc.transform(ho24_df[feats])
    pci_df = pd.read_csv(PCI_PATH)

    for sz in (None, 1.0, 1.5, 2.0, 2.5, 3.0):
        m_sz = STING(
            n_levels=sp["n_levels"],
            factor=sp["factor"],
            min_count=sp["min_count"],
            significance_z=sz,
        ).fit(X808_z)
        l_sz = m_sz.cluster(level=sp["cluster_level"], connectivity=sp["connectivity"])
        p_ho_sz = m_sz.predict(Xho24_z)
        sizes_sz = sorted([int((l_sz == c).sum()) for c in range(m_sz.n_clusters_)], reverse=True)
        nn_sz = l_sz >= 0
        sil_sz = (
            float(silhouette_score(X808_z[nn_sz], l_sz[nn_sz]))
            if len(set(l_sz[nn_sz])) >= 2 and int(nn_sz.sum()) > len(set(l_sz[nn_sz]))
            else float("nan")
        )
        p_kw, p_cr1 = _pci_deconfounded_and_cr1(ref_df, l_sz, pci_df)
        rows.append(
            {
                "section": "significance_z_sweep",
                "regime_or_box": "2011-2023 (n=808)",
                "window_or_param": "disabled" if sz is None else f"{sz:.1f}",
                "method": "STING (3/4/5/2)",
                "n_train": int(len(ref_df)),
                "n_eval": int(len(ho24_df)),
                "k_or_dense": int(m_sz.n_clusters_),
                "noise_or_pruned": float((l_sz == -1).mean()),
                "mae": float(len(m_sz.label_of_)),
                "rmse": np.nan,
                "r2": np.nan,
                "bias": np.nan,
                "silhouette": sil_sz,
                "coverage": float((p_ho_sz >= 0).mean()),
                "ari_full": float(adjusted_rand_score(ref_lbl_tr, l_sz)),
                "ari_nonnoise": np.nan,
                "pci_dm_kw_p": p_kw,
                "pci_cr1_p": p_cr1,
                "time_td_ms": np.nan,
                "time_rect_ms": np.nan,
                "speedup": np.nan,
                "exact_match": np.nan,
                "note": f"n_dense_cells={len(m_sz.label_of_)}; sizes={sizes_sz}",
            }
        )

    # E.4 STING.query_top_down Pruning & Speedup Benchmark
    # (1) PAPI n=808 (16x16, 152 populated cells)
    total_pop_papi = sum(len(ref_m.cells_[lv]) for lv in range(ref_m.n_levels))
    lo_full = [float(ref_m.bounds_min_[0]), float(ref_m.bounds_max_[0])]
    hi_full = [float(ref_m.bounds_min_[1]), float(ref_m.bounds_max_[1])]
    papi_boxes = [
        ("tight_core", [(-0.5, 0.5), (-0.5, 0.5)]),
        ("upper_quadrant", [(0.0, 2.5), (0.0, 2.5)]),
        ("half_space", [(-1.0, 1.5), (-1.0, 1.5)]),
        ("full_box", [(lo_full[0], lo_full[1]), (hi_full[0], hi_full[1])]),
    ]
    for b_name, rect in papi_boxes:
        for conf in (0.90, 0.95, 0.99):
            res_rect = ref_m.query_rect(rect, level=2)
            t0 = time.perf_counter()
            for _ in range(n_reps):
                ref_m.query_rect(rect, level=2)
            t_rect = (time.perf_counter() - t0) * 1000.0 / n_reps

            res_td = ref_m.query_top_down(rect, confidence=conf, level=2)
            t1 = time.perf_counter()
            for _ in range(n_reps):
                ref_m.query_top_down(rect, confidence=conf, level=2)
            t_td = (time.perf_counter() - t1) * 1000.0 / n_reps

            cnt_td = int(res_td["count"])
            cnt_rc = int(res_rect["count"])
            mean_ok = (
                True
                if (cnt_td == 0 and cnt_rc == 0)
                else (
                    res_td["mean"] is not None
                    and res_rect["mean"] is not None
                    and np.allclose(res_td["mean"], res_rect["mean"])
                )
            )
            visited = int(res_td["visited_cells"])
            pruned = int(res_td["pruned_cells"])
            pruning_rate = 1.0 - (visited / total_pop_papi)
            rows.append(
                {
                    "section": "query_top_down_papi",
                    "regime_or_box": b_name,
                    "window_or_param": f"conf={conf:.2f}",
                    "method": "STING PAPI n=808 (16x16)",
                    "n_train": total_pop_papi,
                    "n_eval": int(res_td["leaf_cells_matched"]),
                    "k_or_dense": cnt_td,
                    "noise_or_pruned": pruning_rate,
                    "mae": float(visited),
                    "rmse": float(pruned),
                    "r2": float(cnt_rc),
                    "bias": np.nan,
                    "silhouette": np.nan,
                    "coverage": np.nan,
                    "ari_full": np.nan,
                    "ari_nonnoise": np.nan,
                    "pci_dm_kw_p": np.nan,
                    "pci_cr1_p": np.nan,
                    "time_td_ms": t_td,
                    "time_rect_ms": t_rect,
                    "speedup": t_rect / t_td if t_td > 0 else np.nan,
                    "exact_match": float(cnt_td == cnt_rc and mean_ok),
                    "note": f"visited={visited}/{total_pop_papi}, pruned={pruned}, matched_leaves={res_td['leaf_cells_matched']}",
                }
            )

    # (2) Synthetic 64x64 scaling benchmark (L=4, f=4, lv=3, n=5000)
    rng_syn = np.random.default_rng(SEED)
    X_syn5k = rng_syn.normal(size=(5000, 2))
    m_syn = STING(n_levels=4, factor=4, min_count=5).fit(X_syn5k)
    total_pop_syn = sum(len(m_syn.cells_[lv]) for lv in range(m_syn.n_levels))
    syn_reps = min(20, n_reps)
    syn_boxes = [
        ("tight_core", [(-0.5, 0.5), (-0.5, 0.5)]),
        ("upper_quadrant", [(0.0, 2.5), (0.0, 2.5)]),
        ("half_space", [(-1.0, 1.5), (-1.0, 1.5)]),
        (
            "full_box",
            [
                (float(m_syn.bounds_min_[0]), float(m_syn.bounds_max_[0])),
                (float(m_syn.bounds_min_[1]), float(m_syn.bounds_max_[1])),
            ],
        ),
    ]
    for b_name, rect in syn_boxes:
        for conf in (0.90, 0.95, 0.99):
            res_rect = m_syn.query_rect(rect, level=3)
            t0 = time.perf_counter()
            for _ in range(syn_reps):
                m_syn.query_rect(rect, level=3)
            t_rect = (time.perf_counter() - t0) * 1000.0 / syn_reps

            res_td = m_syn.query_top_down(rect, confidence=conf, level=3)
            t1 = time.perf_counter()
            for _ in range(syn_reps):
                m_syn.query_top_down(rect, confidence=conf, level=3)
            t_td = (time.perf_counter() - t1) * 1000.0 / syn_reps

            cnt_td = int(res_td["count"])
            cnt_rc = int(res_rect["count"])
            mean_ok = (
                True
                if (cnt_td == 0 and cnt_rc == 0)
                else (
                    res_td["mean"] is not None
                    and res_rect["mean"] is not None
                    and np.allclose(res_td["mean"], res_rect["mean"])
                )
            )
            visited = int(res_td["visited_cells"])
            pruned = int(res_td["pruned_cells"])
            pruning_rate = 1.0 - (visited / total_pop_syn)
            rows.append(
                {
                    "section": "query_top_down_64x64",
                    "regime_or_box": b_name,
                    "window_or_param": f"conf={conf:.2f}",
                    "method": "STING Synthetic n=5000 (64x64)",
                    "n_train": total_pop_syn,
                    "n_eval": int(res_td["leaf_cells_matched"]),
                    "k_or_dense": cnt_td,
                    "noise_or_pruned": pruning_rate,
                    "mae": float(visited),
                    "rmse": float(pruned),
                    "r2": float(cnt_rc),
                    "bias": np.nan,
                    "silhouette": np.nan,
                    "coverage": np.nan,
                    "ari_full": np.nan,
                    "ari_nonnoise": np.nan,
                    "pci_dm_kw_p": np.nan,
                    "pci_cr1_p": np.nan,
                    "time_td_ms": t_td,
                    "time_rect_ms": t_rect,
                    "speedup": t_rect / t_td if t_td > 0 else np.nan,
                    "exact_match": float(cnt_td == cnt_rc and mean_ok),
                    "note": f"visited={visited}/{total_pop_syn}, pruned={pruned}, matched_leaves={res_td['leaf_cells_matched']}",
                }
            )

    out_df = pd.DataFrame(rows)
    if write_outputs:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_df.to_csv(out_path, index=False, encoding="utf-8-sig", lineterminator="\n")
    return {"df": out_df}


# ---------------------------------------------------------------------------
# Diagnostic Figures (2 x 2 each, Okabe-Ito, >= 200 DPI)
# ---------------------------------------------------------------------------


def _plot_fig1_calibration_and_nested_cv(
    df_a: pd.DataFrame,
    res_b: dict[str, Any],
    out_path: Path = OUT_FIG_1,
) -> None:
    oof_probs = res_b["oof_probs"]
    ho_probs = res_b["ho_probs"]
    y_oof = res_b["y_oof"]
    yr_oof = res_b["yr_oof"]
    y_ho = res_b["y_ho"]

    with style_context():
        fig, axes = plt.subplots(2, 2, figsize=(13.6, 9.6))

        # (A) Nested CV vs Non-nested CV (2018-2022)
        ax = axes[0, 0]
        reg_sum = df_a.loc[
            (df_a["section"] == "regression_summary") & (df_a["window_label"] == "2018-2022")
        ]
        clf_sum = df_a.loc[
            (df_a["section"] == "classification_summary") & (df_a["window_label"] == "2018-2022")
        ]
        items_a = []
        for _, r in reg_sum.iterrows():
            if r["model"] in ("Ridge", "ElasticNet", "RF", "Delta6.1 Ridge"):
                items_a.append((f"{r['model']}\n(R²)", r["nested_score"], r["non_nested_same_outer"]))
        for _, r in clf_sum.iterrows():
            if r["model"] in ("RF balanced", "LR balanced", "GaussianNB"):
                items_a.append((f"{r['model']}\n(F1)", r["nested_score"], r["non_nested_same_outer"]))
        x_a = np.arange(len(items_a))
        w_a = 0.36
        ax.bar(x_a - w_a / 2, [it[1] for it in items_a], width=w_a, color=PALETTE["blue"], label="Nested CV (tối ưu trong fold)")
        ax.bar(x_a + w_a / 2, [it[2] for it in items_a], width=w_a, color=PALETTE["orange"], label="Non-Nested CV (trên cùng 5 fold)")
        for xi, (_, v1, v2) in enumerate(items_a):
            ax.text(xi - w_a * 0.56, v1 + 0.012, f"{v1:.3f}", ha="center", va="bottom", fontsize=6.6)
            ax.text(xi + w_a * 0.56, v2 + 0.012, f"{v2:.3f}", ha="center", va="bottom", fontsize=6.6)
        ax.set_xticks(x_a, [it[0] for it in items_a], fontsize=8.0)
        ax.set_ylim(0.0, max(it[2] for it in items_a) + 0.14)
        ax.set_ylabel("Điểm CV (R² hoặc Macro-F1)")
        ax.set_title("(A) Nested vs Non-Nested CV (2018–2022): Thiên lệch lựa chọn")
        ax.legend(loc="upper left", fontsize=8.2)
        ax.grid(alpha=0.25, axis="y")

        # (B) Reliability diagrams (10-bin) on OOF 2017-2022
        ax = axes[0, 1]
        ax.plot([0, 1], [0, 1], "k--", lw=1.0, label="Hiệu chỉnh hoàn hảo")
        rel_specs = [
            ("RF_bal", "uncalibrated", "RF_bal (gốc)", PALETTE["blue"], "o-"),
            ("RF_bal", "platt", "RF_bal (Platt)", PALETTE["sky"], "s--"),
            ("LR_bal", "uncalibrated", "LR_bal (gốc)", PALETTE["orange"], "^-"),
            ("LR_bal", "isotonic", "LR_bal (Isotonic)", PALETTE["green"], "d--"),
            ("GNB", "uncalibrated", "GaussianNB (gốc)", PALETTE["purple"], "x:"),
        ]
        eval_m = np.isin(res_b["yr_oof"], list(range(2017, HOLDOUT_YEAR))) if len(res_b["yr_oof"]) == len(y_oof) else slice(None)
        _ = eval_m
        for mk, cm, lbl, col, fmt_s in rel_specs:
            p_full = oof_probs[(mk, cm)]
            p_v = p_full[np.isfinite(p_full)][-len(y_oof):]
            ece_v, _, bins = compute_ece_mce(y_oof, p_v, n_bins=10)
            xs = [b["conf"] for b in bins if b["n"] > 0]
            ys = [b["acc"] for b in bins if b["n"] > 0]
            ax.plot(xs, ys, fmt_s, color=col, lw=1.5, markersize=5, label=f"{lbl} (ECE={ece_v:.3f})")
        ax.set_xlabel("Xác suất dự báo trung bình theo bin")
        ax.set_ylabel("Tỷ lệ lớp 1 thực tế")
        ax.set_title("(B) Đường cong hiệu chỉnh (OOF CV 2017–2022, 10 bin)")
        ax.legend(loc="lower right", fontsize=7.5)
        ax.grid(alpha=0.25)

        # (C) ROC for class 1 and average precision for class 0
        ax = axes[1, 0]
        for mk, lbl, col, ls in [
            ("RF_bal", "RF_bal OOF", PALETTE["blue"], "-"),
            ("LR_bal", "LR_bal OOF", PALETTE["orange"], "-"),
            ("GNB", "GNB OOF", PALETTE["green"], "-"),
            ("RF_bal", "RF_bal 2024", PALETTE["blue"], "--"),
            ("LR_bal", "LR_bal 2024", PALETTE["orange"], "--"),
        ]:
            if "2024" in lbl:
                y_cur, p_cur = y_ho, ho_probs[(mk, "uncalibrated")]
            else:
                p_all = oof_probs[(mk, "uncalibrated")]
                y_cur, p_cur = y_oof, p_all[np.isfinite(p_all)][-len(y_oof):]
            fpr, tpr, _ = roc_curve(y_cur, p_cur)
            auc_v = roc_auc_score(y_cur, p_cur)
            ap0 = average_precision_score(1 - y_cur, 1.0 - p_cur)
            ax.plot(fpr, tpr, ls, color=col, lw=1.6, label=f"{lbl} (AUC={auc_v:.3f}, AP₀={ap0:.3f})")
        ax.plot([0, 1], [0, 1], "k:", lw=1.0)
        ax.set_xlabel("False Positive Rate (1 − Specificity)")
        ax.set_ylabel("True Positive Rate (Recall lớp 1)")
        ax.set_title("(C) ROC lớp 1 và Average Precision (AP) lớp 0")
        ax.legend(loc="lower right", fontsize=7.4)
        ax.grid(alpha=0.25)

        # (D) Temporal drift of prevalence & threshold-0.5 vs causal tau_f1
        ax = axes[1, 1]
        yrs_list = sorted(int(y) for y in np.unique(yr_oof))
        prevs = [float(y_oof[yr_oof == y].mean()) for y in yrs_list] + [float(y_ho.mean())]
        x_yrs = yrs_list + [2023]
        ax.plot(x_yrs, prevs, "ko-", lw=1.6, label="Prevalence lớp 1 (thực tế)")
        for mk, col, lbl in [
            ("RF_bal", PALETTE["blue"], "RF_bal"),
            ("LR_bal", PALETTE["orange"], "LR_bal"),
        ]:
            p_v = oof_probs[(mk, "uncalibrated")][np.isfinite(oof_probs[(mk, "uncalibrated")])][-len(y_oof):]
            p_h = ho_probs[(mk, "uncalibrated")]
            f1_05 = [
                float(f1_score(y_oof[yr_oof == y], (p_v[yr_oof == y] >= 0.5).astype(int), average="macro", labels=[0, 1], zero_division=0))
                for y in yrs_list
            ] + [float(f1_score(y_ho, (p_h >= 0.5).astype(int), average="macro", labels=[0, 1], zero_division=0))]
            taus = res_b["oof_tau_curves"][(mk, "uncalibrated")]["tau_f1_folds"] + [
                res_b["oof_tau_curves"][(mk, "uncalibrated")]["tau_f1_ho"]
            ]
            f1_tau = [
                float(f1_score(y_oof[yr_oof == y], (p_v[yr_oof == y] >= t).astype(int), average="macro", labels=[0, 1], zero_division=0))
                for y, t in zip(yrs_list, taus[:-1], strict=True)
            ] + [float(f1_score(y_ho, (p_h >= taus[-1]).astype(int), average="macro", labels=[0, 1], zero_division=0))]
            ax.plot(x_yrs, f1_05, "s-", color=col, lw=1.4, label=f"{lbl} F1 (τ=0.50)")
            ax.plot(x_yrs, f1_tau, "^--", color=col, lw=1.4, label=f"{lbl} F1 (τ* từ lịch sử)")
        ax.set_xticks(x_yrs, [str(y) if y < 2023 else "2023\n(HO)" for y in x_yrs], fontsize=8.5)
        ax.set_ylim(0.25, 1.08)
        ax.set_xlabel("Năm gốc (origin year)")
        ax.set_ylabel("Prevalence / Macro-F1")
        ax.set_title("(D) Tỷ lệ lớp và Macro-F1 theo ngưỡng từ lịch sử")
        ax.legend(loc="upper left", fontsize=7.2, ncol=2)
        ax.grid(alpha=0.25)

        fig.suptitle(
            "Thí nghiệm A và B · Nested Temporal CV, hiệu chỉnh xác suất và ngưỡng từ lịch sử",
            fontsize=12.5,
            fontweight="bold",
            y=0.99,
        )
        add_source(fig, FIG_SOURCE, retrieved=FIG_RETRIEVED, extra=FIG_EXTRA)
        fig.tight_layout(rect=(0, 0.04, 1, 0.96))
        save_png(fig, out_path, dpi=220)
        plt.close(fig)


def _plot_fig2_inference_conformal_and_sting(
    df_c: pd.DataFrame,
    df_d: pd.DataFrame,
    df_e: pd.DataFrame,
    out_path: Path = OUT_FIG_2,
) -> None:
    with style_context():
        fig, axes = plt.subplots(2, 2, figsize=(13.6, 9.6))

        # (A) n=366 OOF paired Delta MAE with naive vs CR1 vs block-bootstrap CI95
        ax = axes[0, 0]
        p_mae = df_c.loc[
            (df_c["section"] == "paired_oof_inference") & (df_c["metric_or_test"] == "delta_mae")
        ].reset_index(drop=True)
        y_p = np.arange(len(p_mae))
        est = p_mae["estimate"].to_numpy(dtype=float)
        ci_iid = 1.96 * p_mae["se_iid"].to_numpy(dtype=float)
        ci_cr1 = stats.t.ppf(0.975, df=62) * p_mae["se_cr1"].to_numpy(dtype=float)
        b_lo = est - p_mae["boot_ci95_lo"].to_numpy(dtype=float)
        b_hi = p_mae["boot_ci95_hi"].to_numpy(dtype=float) - est

        ax.errorbar(est, y_p - 0.16, xerr=ci_iid, fmt="o", color=PALETTE["gray"], capsize=3, label="Naive i.i.d. CI95")
        ax.errorbar(est, y_p, xerr=ci_cr1, fmt="s", color=PALETTE["blue"], capsize=3, label="Province CR1 CI95 (G=63)")
        ax.errorbar(est, y_p + 0.16, xerr=np.vstack([b_lo, b_hi]), fmt="^", color=PALETTE["orange"], capsize=3, label="Block-Bootstrap CI95 (B=2000)")
        ax.axvline(0.0, color="black", ls="--", lw=1.0)
        ax.set_yticks(y_p, p_mae["comparison"].tolist(), fontsize=8.4)
        ax.invert_yaxis()
        ax.set_xlabel("ΔMAE OOF (n=366; âm = mô hình đứng trước tốt hơn)")
        ax.set_title("(A) Suy luận ΔMAE OOF: Naive vs CR1 & Bootstrap (63 tỉnh)")
        ax.legend(loc="lower left", fontsize=7.6)
        ax.grid(alpha=0.25, axis="x")

        # (B) Adaptive Conformal 90% mean coverage vs mean width across 2019..2023 origins
        ax = axes[0, 1]
        c90 = df_c.loc[
            (df_c["section"] == "conformal_summary_2019_2023")
            & (df_c["metric_or_test"] == "conformal_90%")
        ].reset_index(drop=True)
        x_b = np.arange(len(c90))
        ax_w = ax.twinx()
        bars = ax.bar(x_b - 0.18, c90["estimate"] * 100.0, width=0.35, color=PALETTE["blue"], label="Độ phủ TB (%)")
        ax_w.bar(x_b + 0.18, c90["se_iid"], width=0.35, color=PALETTE["orange"], label="Bề rộng TB")
        ax.axhline(90.0, color=PALETTE["green"], ls="--", lw=1.2, label="Mức danh nghĩa 90%")
        for b_obj in bars:
            h_v = b_obj.get_height()
            ax.text(b_obj.get_x() + b_obj.get_width() / 2, h_v + 0.8, f"{h_v:.1f}%", ha="center", va="bottom", fontsize=7.2)
        short_c = [m.replace("ExpWeighted_", "ExpW\n").replace("_", "\n") for m in c90["comparison"]]
        ax.set_xticks(x_b, short_c, fontsize=7.5)
        ax.set_ylim(75.0, 102.0)
        ax_w.set_ylim(0.0, float(c90["se_iid"].max()) * 1.35)
        ax.set_ylabel("Độ phủ thực nghiệm TB (%)")
        ax_w.set_ylabel("Bề rộng khoảng TB (điểm 6.1)")
        ax.set_title("(B) Conformal 90% thích nghi trôi (TB 5 mốc 2020–2024)")
        ax.legend(loc="upper left", fontsize=7.5)
        ax_w.legend(loc="upper right", fontsize=7.5)
        ax.grid(alpha=0.25, axis="y")

        # (C) Cross-algorithm 200 province-cluster bootstrap stability
        ax = axes[1, 0]
        b_df = df_d.loc[df_d["section"] == "province_bootstrap_200"].reset_index(drop=True)
        x_d = np.arange(len(b_df))
        ret = b_df["retention_mean"].to_numpy(dtype=float)
        r_lo = ret - b_df["retention_ci95_lo"].to_numpy(dtype=float)
        r_hi = b_df["retention_ci95_hi"].to_numpy(dtype=float) - ret
        ari_v = b_df["ari_full_vs_sting"].to_numpy(dtype=float)
        ax.bar(x_d - 0.18, ret, width=0.35, color=PALETTE["blue"], yerr=np.vstack([r_lo, r_hi]), capsize=3, label="Label retention (CI95)")
        ax.bar(x_d + 0.18, ari_v, width=0.35, color=PALETTE["green"], label="ARI vs bản gốc (mean)")
        short_d = [m.replace(" (eps=0.2, min_samples=5)", "\n(eps=0.2)").replace("Agglomerative ", "Agg.\n") for m in b_df["method"]]
        ax.set_xticks(x_d, short_d, fontsize=7.6)
        ax.set_ylim(0.0, 1.20)
        ax.set_ylabel("Tỷ lệ giữ nhãn / ARI (200 lần bootstrap tỉnh)")
        ax.set_title("(C) Ổn định Bootstrap 63 tỉnh (B=200): STING vs Baseline")
        ax.legend(loc="upper right", fontsize=7.6, ncol=2)
        ax.grid(alpha=0.25, axis="y")

        # (D) STING.significance_z sweep + query_top_down pruning rate
        ax = axes[1, 1]
        sz_df = df_e.loc[df_e["section"] == "significance_z_sweep"].reset_index(drop=True)
        x_sz = np.arange(len(sz_df))
        ax_k = ax.twinx()
        ax.plot(x_sz, sz_df["noise_or_pruned"] * 100.0, "o-", color=PALETTE["orange"], lw=1.6, label="Nhiễu (%)")
        ax.plot(x_sz, sz_df["coverage"] * 100.0, "s--", color=PALETTE["blue"], lw=1.6, label="Phủ 2024 (%)")
        ax_k.plot(x_sz, sz_df["k_or_dense"], "^:", color=PALETTE["green"], lw=1.6, label="Số cụm k")
        tick_labels = ["z=None" if w == "disabled" else f"z={w}" for w in sz_df["window_or_param"]]
        ax.set_xticks(x_sz, tick_labels, fontsize=8.2)
        ax.set_ylim(0.0, 100.0)
        ax_k.set_ylim(0, max(7, int(sz_df["k_or_dense"].max()) + 1))
        ax.set_ylabel("Tỷ lệ (%)")
        ax_k.set_ylabel("Số cụm k")
        ax.set_title("(D) Quét STING significance_z (n=808) & độ phủ 2024")
        ax.legend(loc="upper left", fontsize=7.6)
        ax_k.legend(loc="upper right", fontsize=7.6)
        ax.grid(alpha=0.25)

        fig.suptitle(
            "Thí nghiệm Bổ sung C, D & E: Suy luận Gộp tỉnh, Conformal Thích nghi, Bootstrap & STING Benchmarks",
            fontsize=12.4,
            fontweight="bold",
            y=0.99,
        )
        add_source(fig, FIG_SOURCE, retrieved=FIG_RETRIEVED, extra=FIG_EXTRA)
        fig.tight_layout(rect=(0, 0.04, 1, 0.96))
        save_png(fig, out_path, dpi=220)
        plt.close(fig)


# ---------------------------------------------------------------------------
# Summary Markdown Writer (Deterministic, verbatim numbers from CSVs)
# ---------------------------------------------------------------------------


def _write_summary_md(
    df_a: pd.DataFrame,
    df_b: pd.DataFrame,
    df_c: pd.DataFrame,
    df_d: pd.DataFrame,
    df_e: pd.DataFrame,
    out_path: Path = OUT_SUMMARY_MD,
) -> None:
    lines: list[str] = [
        "# Tổng hợp Thí nghiệm Bổ sung Chuẩn mực Học thuật (M1 — Exp A–E)\n",
        "Mọi số liệu dưới đây được tính tự động và tái lập hoàn toàn từ `scripts/analysis/academic_rigor_experiments.py`.\n",
        "## Exp A — Nested Temporal Cross-Validation (Outer 2018–2022 & 2019–2022)\n",
    ]
    a_sum = df_a.loc[df_a["section"].isin(["regression_summary", "classification_summary"])][
        ["task", "window_label", "model", "nested_score", "non_nested_same_outer", "selection_optimism", "ref_2017_2022_non_nested"]
    ]
    lines.append(a_sum.round(4).to_markdown(index=False))
    lines.append("\n### Độ ổn định chọn cấu hình STING nội bộ (`predict_sweep < outer_year`)\n")
    a_sw = df_a.loc[df_a["section"] == "sting_inner_sweep"][
        ["outer_year", "window_label", "model", "chosen_params", "nested_score", "non_nested_same_outer", "nested_aux_metric"]
    ].rename(columns={"nested_score": "winner_score", "non_nested_same_outer": "frozen_score", "nested_aux_metric": "ari_vs_frozen_2d"})
    lines.append(a_sw.round(4).to_markdown(index=False))

    lines.append("\n## Exp B — Hiệu chỉnh Xác suất, Chỉ số Không Ngưỡng & Đối soát RF (50 vs 300)\n")
    b_main = df_b.loc[df_b["section"].isin(["main_metrics", "threshold_tuning"]) & (df_b["calibration"].isin(["uncalibrated", "platt", "isotonic"]))][
        ["regime", "model", "calibration", "threshold_mode", "threshold", "roc_auc", "pr_auc_pos1", "pr_auc_pos0", "brier", "ece", "macro_f1", "balanced_acc"]
    ]
    lines.append(b_main.round(4).to_markdown(index=False))
    lines.append("\n### Đối soát RandomForest `n_estimators` (50 vs 100 vs 300 vs 500)\n")
    b_rf = df_b.loc[df_b["section"] == "rf_reconciliation"][
        ["model", "best_params", "fold_roc_auc_mean", "fold_roc_auc_std", "acc", "macro_f1", "roc_auc", "brier"]
    ].rename(columns={"fold_roc_auc_mean": "cv_macro_f1", "fold_roc_auc_std": "oof_roc_auc", "acc": "ho_acc", "macro_f1": "ho_macro_f1", "roc_auc": "ho_roc_auc", "brier": "ho_brier"})
    lines.append(b_rf.round(4).to_markdown(index=False))

    lines.append("\n## Exp C — Suy luận OOF Gộp 63 Tỉnh (n=366), Chẩn đoán Phần dư & Conformal Thích nghi\n")
    c_inf = df_c.loc[df_c["section"] == "paired_oof_inference"][
        ["comparison", "metric_or_test", "estimate", "se_iid", "se_cr1", "se_inflation", "p_iid", "p_cr1", "p_wcr", "boot_ci95_lo", "boot_ci95_hi", "p_boot", "fold_wins"]
    ]
    lines.append(c_inf.round(5).to_markdown(index=False))
    lines.append("\n### Chẩn đoán Phần dư (BP Koenker, Shapiro–Wilk, Jarque–Bera, Lag-1 Autocorrelation)\n")
    c_diag = df_c.loc[df_c["section"] == "residual_diagnostics"][["comparison", "metric_or_test", "regime", "n", "note"]]
    lines.append(c_diag.to_markdown(index=False))
    lines.append("\n### Conformal Thích nghi (Trung bình 5 mốc out-of-time 2019→2023 / target 2020→2024)\n")
    c_conf = df_c.loc[df_c["section"] == "conformal_summary_2019_2023"][
        ["metric_or_test", "comparison", "estimate", "se_iid", "p_iid", "p_cr1", "p_wcr"]
    ].rename(columns={"estimate": "mean_cov", "se_iid": "mean_width", "p_iid": "mean_winkler", "p_cr1": "alert_precision", "p_wcr": "alert_recall"})
    lines.append(c_conf.round(4).to_markdown(index=False))

    lines.append("\n## Exp D — Baseline Không Giám sát, Mẫu Chung (631/680) & 200 Bootstrap Tỉnh\n")
    lines.append("### Silhouette trên mẫu chung (`n=631` & `n=680`)\n")
    d_comm = df_d.loc[df_d["section"] == "common_sample_silhouette"][
        ["dataset", "method", "n_common", "k", "noise_ratio", "silhouette_own", "silhouette_common", "ari_full_vs_sting"]
    ]
    lines.append(d_comm.round(4).to_markdown(index=False))
    lines.append("\n### Ổn định Bootstrap Cụm 63 Tỉnh (B=200)\n")
    d_boot = df_d.loc[df_d["section"] == "province_bootstrap_200"][
        ["dataset", "method", "k", "noise_ratio", "retention_mean", "retention_ci95_lo", "retention_ci95_hi", "ari_full_vs_sting", "sil_boot_mean"]
    ].rename(columns={"ari_full_vs_sting": "ari_vs_orig"})
    lines.append(d_boot.round(4).to_markdown(index=False))

    lines.append("\n## Exp E — Cửa sổ Trượt vs Mở rộng, `significance_z` & `query_top_down`\n")
    e_win = df_e.loc[df_e["section"] == "window_regime_summary"][
        ["window_or_param", "method", "n_train", "mae", "rmse", "r2", "bias", "note"]
    ]
    lines.append(e_win.round(4).to_markdown(index=False))
    lines.append("\n### Quét `STING.significance_z` & Benchmark `query_top_down`\n")
    e_sz = df_e.loc[df_e["section"] == "significance_z_sweep"][
        ["window_or_param", "k_or_dense", "mae", "noise_or_pruned", "silhouette", "coverage", "pci_dm_kw_p", "pci_cr1_p"]
    ].rename(columns={"window_or_param": "significance_z", "k_or_dense": "k", "mae": "dense_cells", "noise_or_pruned": "noise_ratio", "coverage": "holdout_2024_cov"})
    lines.append(e_sz.round(4).to_markdown(index=False))
    e_td = df_e.loc[df_e["section"].isin(["query_top_down_papi", "query_top_down_64x64"])][
        ["section", "regime_or_box", "window_or_param", "k_or_dense", "mae", "noise_or_pruned", "time_td_ms", "time_rect_ms", "speedup", "exact_match"]
    ].rename(columns={"window_or_param": "conf", "k_or_dense": "count", "mae": "visited_cells", "noise_or_pruned": "pruning_rate"})
    lines.append("\n" + e_td.round(4).to_markdown(index=False) + "\n")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def _sync_excel_sheet(
    df_a: pd.DataFrame,
    df_b: pd.DataFrame,
    df_c: pd.DataFrame,
    df_d: pd.DataFrame,
    df_e: pd.DataFrame,
    xlsx_path: Path = RESULTS / "KetQua_STING_PAPI.xlsx",
) -> None:
    """Cập nhật sheet 'Kiểm toán chuẩn mực Exp A-E' và bảng 'Mục lục' trong KetQua_STING_PAPI.xlsx."""
    if not xlsx_path.is_file():
        return
    from copy import copy
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.worksheet.table import Table, TableStyleInfo

    rows_export: list[dict[str, Any]] = []

    def _add(
        nhom: str,
        bai_toan: str,
        doi_tuong: str,
        n_mau: str,
        chi_so: str,
        gia_tri: float | None,
        phu: str,
        p_ci: str,
        ghi_chu: str,
    ) -> None:
        rows_export.append(
            {
                "nhom": nhom,
                "bai_toan": bai_toan,
                "doi_tuong": doi_tuong,
                "n_mau": n_mau,
                "chi_so": chi_so,
                "gia_tri": np.nan if gia_tri is None else float(gia_tri),
                "phu": phu,
                "p_ci": p_ci,
                "ghi_chu": ghi_chu,
            }
        )

    for _, r in df_a.loc[
        df_a["section"].isin(["regression_summary", "classification_summary"])
        & df_a["window_label"].eq("2018-2022")
    ].iterrows():
        mname = str(r["model"])
        metric_lbl = "Nested R²" if str(r["task"]) == "regression" else "Nested Macro-F1"
        _add(
            "Exp A · Nested CV",
            str(r["task"]),
            mname,
            f"n={int(r['n_outer_samples'])} (2018–2022)",
            metric_lbl,
            float(r["nested_score"]),
            f"Non-nested={float(r['non_nested_same_outer']):.4f}",
            f"Δ_opt={float(r['selection_optimism']):+.4f}",
            f"Aux={float(r['nested_aux_metric']):.4f}; {r['chosen_params']}",
        )
    for _, r in df_a.loc[df_a["section"] == "sting_inner_sweep"].iterrows():
        _add(
            "Exp A · STING Sweep",
            "inner_sweep",
            f"outer={int(float(r['outer_year']))} ({r['window_label']})",
            "224 ứng viên",
            "Frozen score",
            float(r["non_nested_same_outer"]),
            f"Winner={float(r['nested_score']):.4f}",
            f"ARI={float(r['nested_aux_metric']):.4f}",
            str(r["chosen_params"]),
        )

    for _, r in df_b.loc[df_b["section"] == "rf_reconciliation"].iterrows():
        _add(
            "Exp B · RF Trees",
            "classification",
            str(r["model"]),
            f"n_eval={int(r['n'])}",
            "OOF ROC-AUC",
            float(r["fold_roc_auc_std"]),
            f"CV F1={float(r['fold_roc_auc_mean']):.4f} | HO F1={float(r['macro_f1']):.4f}",
            f"HO AUC={float(r['roc_auc']):.4f}",
            f"Brier={float(r['brier']):.4f}; {r['best_params']}",
        )
    for _, r in df_b.loc[
        df_b["section"].isin(["main_metrics", "threshold_tuning"])
        & df_b["regime"].isin(["oof_2017_2022", "holdout_2024"])
        & df_b["threshold_mode"].isin(["fixed_0.50", "causal_tau_f1"])
        & df_b["model"].isin(["RF_bal", "RF_unw", "LR_bal", "GNB", "SVC_unw"])
    ].iterrows():
        _add(
            "Exp B · Calibration",
            str(r["regime"]),
            f"{r['model']} ({r['calibration']} · {r['threshold_mode']})",
            f"n={int(r['n'])} (pos={float(r['pos_rate']):.3f})",
            "ROC-AUC",
            float(r["roc_auc"]),
            f"PR0={float(r['pr_auc_pos0']):.4f} | F1={float(r['macro_f1']):.4f}",
            f"Brier={float(r['brier']):.4f}",
            f"ECE={float(r['ece']):.4f}; tau={float(r['threshold']):.2f}",
        )

    for _, r in df_c.loc[
        (df_c["section"] == "paired_oof_inference") & (df_c["metric_or_test"] == "delta_mae")
    ].iterrows():
        _add(
            "Exp C · OOF CR1",
            "paired delta_mae",
            str(r["comparison"]),
            f"n={int(r['n'])} (G={int(r['g_clusters'])})",
            "ΔMAE",
            float(r["estimate"]),
            f"SE_CR1={float(r['se_cr1']):.6f} ({float(r['se_inflation']):.2f}×)",
            f"p_CR1={float(r['p_cr1']):.5f} | p_WCR={float(r['p_wcr']):.4f}",
            f"Boot p={float(r['p_boot']):.4f}; Wins={r['fold_wins']}",
        )
    for _, r in df_c.loc[
        (df_c["section"] == "conformal_summary_2019_2023")
        & (df_c["metric_or_test"] == "conformal_90%")
    ].iterrows():
        _add(
            "Exp C · Conformal 90%",
            "out_of_time 2019–2023",
            str(r["comparison"]),
            "5 mốc (2020–2024)",
            "Mean coverage",
            float(r["estimate"]),
            f"Width={float(r['se_iid']):.4f} | Prec={float(r['p_cr1']):.4f}",
            f"Recall={float(r['p_wcr']):.4f}",
            f"Winkler={float(r['p_iid']):.4f}",
        )

    for _, r in df_d.loc[df_d["section"] == "province_bootstrap_200"].iterrows():
        _add(
            "Exp D · Boot 200",
            "unsupervised",
            str(r["method"]),
            "B=200 (63 tỉnh)",
            "Retention mean",
            float(r["retention_mean"]),
            f"ARI={float(r['ari_full_vs_sting']):.4f} | Silh={float(r['sil_boot_mean']):.4f}",
            f"CI95 [{float(r['retention_ci95_lo']):.4f}, {float(r['retention_ci95_hi']):.4f}]",
            f"k={int(r['k'])}; noise={float(r['noise_ratio']):.3f}",
        )

    for _, r in df_e.loc[df_e["section"] == "window_regime_summary"].iterrows():
        if str(r["window_or_param"]) in {"expanding", "rolling_W3", "rolling_W5", "rolling_W7"}:
            _add(
                "Exp E · Rolling Win",
                str(r["regime_or_box"]),
                f"{r['window_or_param']} · {r['method']}",
                f"n_eval={int(r['n_eval'])}",
                "MAE (2018–2023)",
                float(r["mae"]),
                f"R²={float(r['r2']):.4f} | bias={float(r['bias']):+.4f}",
                "—",
                str(r["note"]),
            )
    for _, r in df_e.loc[df_e["section"] == "significance_z_sweep"].iterrows():
        _add(
            "Exp E · sig_z Sweep",
            "STING n=808",
            f"significance_z={r['window_or_param']}",
            f"k={int(r['k_or_dense'])} | dense={int(r['mae'])}",
            "Noise ratio",
            float(r["noise_or_pruned"]),
            f"Silh={float(r['silhouette']):.4f} | cov24={float(r['coverage']):.4f}",
            f"PCI_CR1 p={float(r['pci_cr1_p']):.4f}",
            str(r["note"]),
        )
    for _, r in df_e.loc[
        df_e["section"].isin(["query_top_down_papi", "query_top_down_64x64"])
        & df_e["regime_or_box"].isin(["tight_core", "full_box"])
        & df_e["window_or_param"].eq("conf=0.95")
    ].iterrows():
        _add(
            "Exp E · Top-Down",
            str(r["section"]),
            f"{r['regime_or_box']} ({r['window_or_param']})",
            f"visited={int(r['mae'])} | exact={float(r['exact_match']):.1f}",
            "Pruning rate",
            float(r["noise_or_pruned"]),
            f"Speedup={float(r['speedup']):.2f}× ({float(r['time_td_ms']):.2f} ms)",
            "exact_match=1.0",
            str(r["note"]),
        )

    wb = openpyxl.load_workbook(xlsx_path)
    sheet_name = "Kiểm toán chuẩn mực Exp A-E"
    if sheet_name in wb.sheetnames:
        del wb[sheet_name]
    ws = wb.create_sheet(title=sheet_name)
    ws.views.sheetView[0].showGridLines = False

    white_fill = PatternFill("solid", fgColor="FFFFFF")
    thin_side = Side(style="thin", color="BFBFBF")
    header_font = Font(name="Arial", size=10, bold=True, color="000000")
    body_font = Font(name="Arial", size=10, color="000000")

    cols = [
        ("nhom", "Nhóm (Exp)", 18.0, "General", "left"),
        ("bai_toan", "Bài toán / Nhánh", 18.0, "General", "left"),
        ("doi_tuong", "Mô hình / Cấu hình", 34.0, "General", "left"),
        ("n_mau", "n / Phạm vi", 20.0, "General", "left"),
        ("chi_so", "Chỉ số chính", 16.0, "General", "left"),
        ("gia_tri", "Giá trị chính", 14.0, "0.0000", "right"),
        ("phu", "Chỉ số phụ / Đối chứng", 30.0, "General", "left"),
        ("p_ci", "p / CI95 / Lạc quan", 24.0, "General", "left"),
        ("ghi_chu", "Chi tiết & Kết luận", 34.0, "General", "left"),
    ]
    last_col = openpyxl.utils.get_column_letter(len(cols))
    ws["A2"] = "Kiểm toán Chuẩn mực Học thuật M1 (Thí nghiệm Bổ sung Exp A–E)"
    ws["A2"].font = Font(name="Arial", size=14, bold=True, color="000000")
    ws["A2"].fill = copy(white_fill)
    ws.merge_cells(f"A2:{last_col}2")
    ws.row_dimensions[2].height = 24.0
    ws["A3"] = "Nested CV (Exp A) · Calibration/RF 50..500 (Exp B) · CR1 OOF & Conformal (Exp C) · HC/GMM/Boot200 (Exp D) · Rolling W7 & Top-Down (Exp E)"
    ws["A3"].font = Font(name="Arial", size=10, italic=True, color="000000")
    ws.merge_cells(f"A3:{last_col}3")
    ws.row_dimensions[3].height = 20.0

    ws.row_dimensions[5].height = 28.0
    for c_idx, (_, title, width, _, _) in enumerate(cols, start=1):
        cell = ws.cell(5, c_idx, title)
        cell.font = copy(header_font)
        cell.fill = copy(white_fill)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = Border(
            top=thin_side,
            bottom=thin_side,
            left=None if c_idx == 1 else thin_side,
            right=None if c_idx == len(cols) else thin_side,
        )
        ws.column_dimensions[openpyxl.utils.get_column_letter(c_idx)].width = width

    export_df = pd.DataFrame(rows_export)
    for r_idx, (_, rec) in enumerate(export_df.iterrows(), start=6):
        ws.row_dimensions[r_idx].height = 22.0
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
                wrap_text=(key in {"doi_tuong", "phu", "p_ci", "ghi_chu"}),
            )

    end_row = 5 + len(export_df)
    tbl = Table(displayName="PapiAcademicRigor", ref=f"A5:{last_col}{end_row}")
    tbl.tableStyleInfo = TableStyleInfo(
        name="TableStyleLight1",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=False,
        showColumnStripes=False,
    )
    ws.add_table(tbl)
    ws.freeze_panes = "A6"

    if "Mục lục" in wb.sheetnames:
        ws_toc = wb["Mục lục"]
        csv_col = 6
        target_row = None
        for r in range(6, ws_toc.max_row + 1):
            if ws_toc.cell(r, csv_col).value in {"rigor_nested_cv.csv", "rigor_*.csv"}:
                target_row = r
                break
        if target_row is None:
            target_row = ws_toc.max_row + 1
        ws_toc.row_dimensions[target_row].height = 19.5
        ws_toc.cell(target_row, 1, "Kiểm toán chuẩn mực (M1)")
        ws_toc.cell(target_row, 2, f"=HYPERLINK(\"#'{sheet_name}'!A2\",\"{sheet_name}\")")
        ws_toc.cell(target_row, 3, "Nested CV, Calibration/RF 50..500, CR1 OOF/Conformal, HC/GMM/Boot200, Rolling W7 & query_top_down")
        ws_toc.cell(target_row, 4, len(export_df))
        ws_toc.cell(target_row, 5, len(cols))
        ws_toc.cell(target_row, 6, "rigor_nested_cv.csv")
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
            f"{n_tables} bảng kết quả theo tệp nguồn. Mở Thống kê khách hàng 2024 hoặc Quan sát 2024 để xem kết quả chính."
        )
        if "PapiDanhMuc" in ws_toc.tables:
            toc_ref = f"A5:F{5 + n_tables}"
            toc_table = ws_toc.tables["PapiDanhMuc"]
            toc_table.ref = toc_ref
            if toc_table.autoFilter is not None:
                toc_table.autoFilter.ref = toc_ref

    wb.save(xlsx_path)


def run_all(root: Path = ROOT, *, write_outputs: bool = True) -> dict[str, Any]:
    """Run all five academic rigor experiments (A–E), figures, and summary."""
    root = Path(root)
    panel = (
        load_panel()
        if root == ROOT
        else pd.read_csv(root / "data" / "processed" / "papi_panel_63_2011_2024.csv")
    )
    cfg = load_config()
    res_dir = root / "results"
    figs_dir = res_dir / "figs"

    res_a = run_exp_a_nested_cv(panel, cfg, write_outputs=write_outputs, out_path=res_dir / "rigor_nested_cv.csv")
    print("[Exp A] done", flush=True)
    res_b = run_exp_b_calibration(panel, cfg, write_outputs=write_outputs, out_path=res_dir / "rigor_classification_calibration.csv")
    print("[Exp B] done", flush=True)
    res_c = run_exp_c_clustered_inference_and_conformal(panel, cfg, write_outputs=write_outputs, out_path=res_dir / "rigor_regression_inference_conformal.csv")
    print("[Exp C] done", flush=True)
    res_d = run_exp_d_unsupervised_and_bootstrap(panel, cfg, n_boot=200, write_outputs=write_outputs, out_path=res_dir / "rigor_unsupervised_baselines.csv")
    print("[Exp D] done", flush=True)
    res_e = run_exp_e_regime_and_sting_bench(panel, cfg, n_reps=200, write_outputs=write_outputs, out_path=res_dir / "rigor_regime_and_sting_bench.csv")
    print("[Exp E] done", flush=True)

    if write_outputs:
        _plot_fig1_calibration_and_nested_cv(res_a["df"], res_b, out_path=figs_dir / "rigor_calibration_and_nested_cv.png")
        _plot_fig2_inference_conformal_and_sting(res_c["df"], res_d["df"], res_e["df"], out_path=figs_dir / "rigor_inference_conformal_and_sting.png")
        _write_summary_md(res_a["df"], res_b["df"], res_c["df"], res_d["df"], res_e["df"], out_path=res_dir / "academic_rigor_summary.md")
        xlsx_path = res_dir / "KetQua_STING_PAPI.xlsx"
        if xlsx_path.is_file():
            _sync_excel_sheet(res_a["df"], res_b["df"], res_c["df"], res_d["df"], res_e["df"], xlsx_path=xlsx_path)

    return {"A": res_a, "B": res_b, "C": res_c, "D": res_d, "E": res_e}


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Chạy bộ thí nghiệm kiểm toán chuẩn mực M1 (Exp A–E).")
    parser.add_argument(
        "--sync-excel-only",
        action="store_true",
        help="Chỉ đồng bộ sheet 'Kiểm toán chuẩn mực Exp A-E' từ 5 tệp results/rigor_*.csv hiện có.",
    )
    args = parser.parse_args()
    if args.sync_excel_only:
        _sync_excel_sheet(
            pd.read_csv(OUT_EXP_A, encoding="utf-8-sig"),
            pd.read_csv(OUT_EXP_B, encoding="utf-8-sig"),
            pd.read_csv(OUT_EXP_C, encoding="utf-8-sig"),
            pd.read_csv(OUT_EXP_D, encoding="utf-8-sig"),
            pd.read_csv(OUT_EXP_E, encoding="utf-8-sig"),
            xlsx_path=RESULTS / "KetQua_STING_PAPI.xlsx",
        )
        print("Synced Excel sheet 'Kiểm toán chuẩn mực Exp A-E' -> results/KetQua_STING_PAPI.xlsx")
        return 0
    run_all(ROOT, write_outputs=True)
    print("Completed Exp A–E -> results/rigor_*.csv, results/academic_rigor_summary.md, results/figs/rigor_*.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
