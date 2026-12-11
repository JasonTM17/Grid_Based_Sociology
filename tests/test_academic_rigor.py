"""Unit & anti-leakage tests for scripts/analysis/academic_rigor_experiments.py (M1)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.analysis.academic_rigor_experiments as rigor_mod  # noqa: E402
from scripts.analysis.academic_rigor_experiments import (  # noqa: E402
    HOLDOUT_YEAR,
    OUT_EXP_A,
    OUT_EXP_B,
    OUT_EXP_C,
    OUT_EXP_D,
    OUT_EXP_E,
    OUT_FIG_1,
    OUT_FIG_2,
    OUT_SUMMARY_MD,
    _make_clf_estimator,
    _safe_binary_metrics,
    _tune_threshold,
    _year_splits,
    compute_ece_mce,
    cqr_bounds,
    cr1_intercept_inference,
    koenker_bp_test,
    normalized_conformal_bounds,
    panel_lag1_autocorr,
    province_block_bootstrap,
    run_exp_a_nested_cv,
    run_exp_b_calibration,
    run_exp_d_unsupervised_and_bootstrap,
    run_exp_e_regime_and_sting_bench,
    weighted_conformal_quantile,
)
from scripts.common.papi_pred_common import (  # noqa: E402
    REGRESSION_FEATURES,
    load_config,
    load_panel,
)
from scripts.supervised.predict_supervised import (  # noqa: E402
    HOLDOUT_YEAR as SUP_HOLDOUT_YEAR,
    build_classification_pairs,
    build_regression_pairs,
)
from sting import STING  # noqa: E402

pytestmark = pytest.mark.slow


def test_nested_cv_no_future_leakage_on_2024_perturbation(monkeypatch: pytest.MonkeyPatch) -> None:
    panel = load_panel()
    cfg = load_config()
    pert = panel.copy()
    pert.loc[pert["year"] == 2024, "sd_6_1"] = pert.loc[pert["year"] == 2024, "sd_6_1"] + 5.0

    # Keep inner STING sweep bounded so the full anti-leakage check runs fast
    monkeypatch.setattr(rigor_mod, "SWEEP_CONFIGS", [(3, 4, 5, 2), (3, 3, 4, 2)])
    monkeypatch.setattr(rigor_mod, "candidate_pairs", lambda _df: [["sd_4_2", "sd_6_1"], ["sd_4_4", "sd_6_3"]])

    df_orig = run_exp_a_nested_cv(panel, cfg, rf_n_estimators=10, write_outputs=False)["df"]
    df_pert = run_exp_a_nested_cv(pert, cfg, rf_n_estimators=10, write_outputs=False)["df"]

    assert df_orig.shape == df_pert.shape
    pd.testing.assert_frame_equal(df_orig, df_pert, check_exact=False, atol=1e-12, rtol=1e-12)


def test_nested_cv_inner_folds_strictly_prior_to_outer_year() -> None:
    panel = load_panel()
    cfg = load_config()
    reg_tr = build_regression_pairs(panel)
    reg_tr = reg_tr[reg_tr["year_t"] < SUP_HOLDOUT_YEAR].reset_index(drop=True)
    clf_tr = build_classification_pairs(panel, cfg["features"], cfg["sting"])
    clf_tr = clf_tr[clf_tr["year_t"] < SUP_HOLDOUT_YEAR].reset_index(drop=True)

    yr_r = reg_tr["year_t"].to_numpy(dtype=int)
    yr_c = clf_tr["year_t"].to_numpy(dtype=int)
    y_c = clf_tr["y"].to_numpy(dtype=int)

    for outer_yr in (2018, 2019, 2020, 2021, 2022):
        in_vals = list(range(2016, outer_yr))
        assert all(v < outer_yr for v in in_vals)
        r_splits = _year_splits(yr_r, in_vals)
        c_splits = _year_splits(yr_c, in_vals, y_c)
        assert len(r_splits) == len(in_vals)
        assert len(c_splits) == len(in_vals)
        for tr_i, va_i in c_splits:
            assert int(yr_c[tr_i].max()) < int(yr_c[va_i].min()) < outer_yr
            assert np.unique(y_c[tr_i]).size == 2
            assert np.unique(y_c[va_i]).size == 2


def test_ece_and_pr_auc_edge_cases() -> None:
    y = np.array([0, 0, 1, 1, 1, 1, 1, 1, 1, 1], dtype=int)
    p = np.full(10, 0.8, dtype=float)
    ece, mce, _ = compute_ece_mce(y, p, n_bins=10)
    assert ece == pytest.approx(0.0, abs=1e-12)
    assert mce == pytest.approx(0.0, abs=1e-12)
    m = _safe_binary_metrics(y, p, threshold=0.5)
    assert m["brier"] == pytest.approx(brier_score_loss(y, p), abs=1e-12)
    assert m["roc_auc"] == pytest.approx(0.5, abs=1e-12)
    assert m["pr_auc_pos0"] == pytest.approx(average_precision_score(1 - y, 1.0 - p), abs=1e-12)

    # Multi-bin perfectly calibrated synthetic case
    y2 = np.array([0] * 9 + [1] * 1 + [0] * 1 + [1] * 9, dtype=int)
    p2 = np.array([0.1] * 10 + [0.9] * 10, dtype=float)
    ece2, mce2, _ = compute_ece_mce(y2, p2, n_bins=10)
    assert ece2 == pytest.approx(0.0, abs=1e-12)
    assert mce2 == pytest.approx(0.0, abs=1e-12)


def test_calibration_and_threshold_tuning_never_peek_at_holdout() -> None:
    panel = load_panel()
    cfg = load_config()
    pert = panel.copy()
    # Perturb 2024 target features so 2023->2024 holdout pseudo-labels change completely
    pert.loc[pert["year"] == 2024, "sd_6_1"] = pert.loc[pert["year"] == 2024, "sd_6_1"] + 10.0

    def _fit_causal_cal_and_tau(df_panel: pd.DataFrame) -> tuple[dict[str, np.ndarray], list[float]]:
        pairs = build_classification_pairs(df_panel, cfg["features"], cfg["sting"])
        tr = pairs[pairs["year_t"] < HOLDOUT_YEAR].reset_index(drop=True)
        te = pairs[pairs["year_t"] == HOLDOUT_YEAR].reset_index(drop=True)
        X_tr = tr[REGRESSION_FEATURES].to_numpy(dtype=float)
        y_tr = tr["y"].to_numpy(dtype=int)
        yr_tr = tr["year_t"].to_numpy(dtype=int)
        X_te = te[REGRESSION_FEATURES].to_numpy(dtype=float)

        cal_splits = _year_splits(yr_tr, list(range(2015, HOLDOUT_YEAR)), y_tr)
        eval_mask = np.isin(yr_tr, list(range(2017, HOLDOUT_YEAR)))
        oof_splits = _year_splits(yr_tr, list(range(2017, HOLDOUT_YEAR)), y_tr)
        probs: dict[str, np.ndarray] = {}
        taus: list[float] = []
        for mk in ("RF_bal", "LR_bal", "GNB"):
            base, _ = _make_clf_estimator(mk, rf_n_estimators=10)
            for meth in ("sigmoid", "isotonic"):
                cal_ho = CalibratedClassifierCV(base, method=meth, cv=cal_splits, ensemble=True)
                cal_ho.fit(X_tr, y_tr)
                probs[f"{mk}_{meth}_ho"] = cal_ho.predict_proba(X_te)[:, 1]
                p_oof = np.full(len(tr), np.nan, dtype=float)
                for tr_i, va_i in oof_splits:
                    sub_splits = _year_splits(yr_tr[tr_i], list(range(2015, int(yr_tr[va_i][0]))), y_tr[tr_i])
                    c_i = CalibratedClassifierCV(base, method=meth, cv=sub_splits, ensemble=True)
                    c_i.fit(X_tr[tr_i], y_tr[tr_i])
                    p_oof[va_i] = c_i.predict_proba(X_tr[va_i])[:, 1]
                probs[f"{mk}_{meth}_oof"] = p_oof[eval_mask]
                taus.append(_tune_threshold(y_tr[eval_mask], p_oof[eval_mask], "macro_f1"))
                taus.append(_tune_threshold(y_tr[eval_mask], p_oof[eval_mask], "balanced_acc"))
        return probs, taus

    probs_o, taus_o = _fit_causal_cal_and_tau(panel)
    probs_p, taus_p = _fit_causal_cal_and_tau(pert)

    for key in probs_o:
        np.testing.assert_allclose(probs_o[key], probs_p[key], atol=1e-12)
    np.testing.assert_allclose(taus_o, taus_p, atol=1e-12)


def test_clustered_cr1_intercept_and_block_bootstrap_invariants() -> None:
    rng = np.random.default_rng(123)
    g, t_len = 63, 6
    prov_effects = rng.normal(0.0, 1.0, size=g)
    eps = rng.normal(0.0, 0.2, size=(g, t_len))
    diff = (prov_effects[:, None] + eps).ravel()
    clusters = np.repeat(np.arange(g), t_len)

    cr1 = cr1_intercept_inference(diff, clusters, n_boot=399, seed=42)
    blk = province_block_bootstrap(diff, clusters, n_boot=500, seed=11)

    assert cr1["g_clusters"] == 63
    assert cr1["se_inflation"] > 1.5
    assert cr1["se_cr1"] > cr1["se_iid"]
    iid_width = 2.0 * 1.96 * cr1["se_iid"]
    boot_width = blk["boot_ci95_hi"] - blk["boot_ci95_lo"]
    assert boot_width > iid_width


def test_koenker_bp_and_panel_lag1_autocorr_detect_known_signals() -> None:
    rng = np.random.default_rng(7)
    n = 400
    x = rng.normal(0.0, 1.0, size=(n, 2))
    # Monotone heteroskedasticity (exponential in x[:, 0]) detected by linear Koenker BP
    u_het = np.exp(1.2 * x[:, 0]) * rng.normal(0.0, 1.0, size=n)
    u_hom = rng.normal(0.0, 1.0, size=n)

    bp_het = koenker_bp_test(x, u_het)
    bp_hom = koenker_bp_test(x, u_hom)
    assert bp_het["p_bp"] < 0.01
    assert bp_hom["p_bp"] > 0.10

    # AR(1) panel errors vs i.i.d. panel errors
    g, t_len = 63, 6
    e_ar = np.zeros((g, t_len), dtype=float)
    e_iid = rng.normal(0.0, 1.0, size=(g, t_len))
    for i in range(g):
        e_ar[i, 0] = rng.normal(0.0, 1.0)
        for t in range(1, t_len):
            e_ar[i, t] = 0.7 * e_ar[i, t - 1] + rng.normal(0.0, 0.5)
    provs = np.repeat(np.arange(g), t_len)
    years = np.tile(np.arange(2017, 2017 + t_len), g)

    ac_ar = panel_lag1_autocorr(e_ar.ravel(), provs, years)
    ac_iid = panel_lag1_autocorr(e_iid.ravel(), provs, years)
    assert abs(ac_ar["rho_hat"] - 0.7) < 0.15
    assert ac_ar["p_cr1"] < 0.01
    assert abs(ac_iid["rho_hat"]) < 0.15


def test_adaptive_conformal_and_cqr_finite_sample_validity() -> None:
    rng = np.random.default_rng(42)
    n_yrs = 5
    n_per_yr = 40
    X = rng.normal(0.0, 1.0, size=(n_yrs * n_per_yr, 4))
    y = 2.0 + 0.5 * X[:, 0] + rng.normal(0.0, 0.25, size=len(X))
    years = np.repeat(np.arange(2017, 2017 + n_yrs), n_per_yr)

    pre = years < 2021
    te = years == 2021
    q_w = weighted_conformal_quantile(np.abs(y[pre] - 2.0), np.ones(int(pre.sum())), alpha=0.10)
    assert np.isfinite(q_w) and q_w > 0.0

    lo_n, hi_n = normalized_conformal_bounds(
        X[pre], np.abs(y[pre] - 2.0), years[pre], X[te], np.full(int(te.sum()), 2.0), alpha=0.10
    )
    assert np.all(lo_n <= hi_n)

    lo_c1, hi_c1 = cqr_bounds(X[pre], y[pre], years[pre], 2018, X[te], alpha=0.10, seed=42)
    lo_c2, hi_c2 = cqr_bounds(X[pre], y[pre], years[pre], 2018, X[te], alpha=0.10, seed=42)
    assert np.all(lo_c1 <= hi_c1)
    np.testing.assert_allclose(lo_c1, lo_c2, atol=1e-12)
    np.testing.assert_allclose(hi_c1, hi_c2, atol=1e-12)


def test_common_sample_silhouette_exact_n631_and_n680() -> None:
    panel = load_panel()
    cfg = load_config()
    res = run_exp_d_unsupervised_and_bootstrap(panel, cfg, n_boot=5, write_outputs=False)
    assert res["n_common_2011_2023"] == 631
    assert res["n_common_2011_2024"] == 680

    df = res["df"]
    sub23 = df.loc[(df["section"] == "common_sample_silhouette") & (df["dataset"] == "2011-2023 (n=808)")].set_index("method")
    assert sub23.loc["STING (3/4/5/2)", "silhouette_common"] == pytest.approx(0.3658, abs=1e-3)
    assert sub23.loc["KMeans (k=2)", "silhouette_common"] == pytest.approx(0.4565, abs=1e-3)
    assert sub23.loc["DBSCAN (eps=0.2, min_samples=5)", "silhouette_common"] == pytest.approx(0.2575, abs=1e-3)


def test_significance_z_monotonic_noise_and_query_top_down_exactness() -> None:
    panel = load_panel()
    cfg = load_config()
    feats = list(cfg["features"])
    sp = dict(cfg["sting"])
    ref_df = panel.loc[panel["year"] <= 2023].dropna(subset=feats)
    Xz = StandardScaler().fit_transform(ref_df[feats])

    dense_counts: list[int] = []
    for sz in (None, 1.0, 1.5, 2.0, 2.5, 3.0):
        m = STING(
            n_levels=sp["n_levels"],
            factor=sp["factor"],
            min_count=sp["min_count"],
            significance_z=sz,
        ).fit(Xz)
        m.cluster(level=sp["cluster_level"], connectivity=sp["connectivity"])
        dense_counts.append(len(m.label_of_))
    # Tighter z must never increase the number of passing dense cells
    assert all(dense_counts[i] >= dense_counts[i + 1] for i in range(len(dense_counts) - 1))

    res_e = run_exp_e_regime_and_sting_bench(panel, cfg, n_reps=3, write_outputs=False)["df"]
    td_rows = res_e.loc[res_e["section"] == "query_top_down_papi"]
    assert len(td_rows) == 12
    assert (td_rows["exact_match"] == 1.0).all()


def test_published_rigor_artifacts_exist_and_nonempty() -> None:
    for path in (OUT_EXP_A, OUT_EXP_B, OUT_EXP_C, OUT_EXP_D, OUT_EXP_E):
        assert path.is_file(), f"Missing CSV artifact: {path}"
        df = pd.read_csv(path, encoding="utf-8-sig")
        assert len(df) > 0
        assert df["section"].notna().all()

    assert OUT_SUMMARY_MD.is_file()
    assert len(OUT_SUMMARY_MD.read_text(encoding="utf-8")) > 500

    for fig_p in (OUT_FIG_1, OUT_FIG_2):
        assert fig_p.is_file(), f"Missing PNG artifact: {fig_p}"
        assert fig_p.stat().st_size > 10_000


def test_calibrated_oof_causal_tau_uses_calibrated_probs_without_collapse() -> None:
    panel = load_panel()
    cfg = load_config()
    res_b = run_exp_b_calibration(
        panel, cfg, rf_n_estimators=10, include_rf_reconciliation=False, write_outputs=False
    )
    df = res_b["df"]
    oof_rows = df.loc[df["regime"] == "oof_2017_2022"]
    model_oof = oof_rows.loc[oof_rows["model"] != "Prevalence_Constant"]
    assert (model_oof["best_params"] == "causal_per_fold").all()

    tt_oof = oof_rows.loc[oof_rows["section"] == "threshold_tuning"]
    for cm in ("platt", "isotonic"):
        for t_mode in ("causal_tau_f1", "causal_tau_bal"):
            tau_uncal = float(
                tt_oof.loc[
                    (tt_oof["model"] == "LR_bal")
                    & (tt_oof["calibration"] == "uncalibrated")
                    & (tt_oof["threshold_mode"] == t_mode),
                    "threshold",
                ].iloc[0]
            )
            row_cal = tt_oof.loc[
                (tt_oof["model"] == "LR_bal")
                & (tt_oof["calibration"] == cm)
                & (tt_oof["threshold_mode"] == t_mode)
            ].iloc[0]
            assert abs(float(row_cal["threshold"]) - tau_uncal) > 0.05
            assert "prior cal p_oof" in str(row_cal["note"])

    lr_platt_f1 = tt_oof.loc[
        (tt_oof["model"] == "LR_bal")
        & (tt_oof["calibration"] == "platt")
        & (tt_oof["threshold_mode"] == "causal_tau_f1")
    ].iloc[0]
    assert float(lr_platt_f1["recall_pos0"]) > 0.1
    assert float(lr_platt_f1["recall_pos1"]) > 0.1
    assert float(lr_platt_f1["macro_f1"]) > 0.50

    # Also verify none of the 28 published calibrated OOF threshold-tuning rows collapse
    df_pub = pd.read_csv(OUT_EXP_B, encoding="utf-8-sig")
    cal_pub_tt = df_pub.loc[
        (df_pub["section"] == "threshold_tuning")
        & (df_pub["regime"] == "oof_2017_2022")
        & (df_pub["calibration"].isin(["platt", "isotonic"]))
    ]
    assert len(cal_pub_tt) == 28
    assert (cal_pub_tt["recall_pos0"] > 0.1).all()
    assert (cal_pub_tt["recall_pos1"] > 0.1).all()
    assert (df_pub.loc[(df_pub["regime"] == "oof_2017_2022") & (df_pub["model"] != "Prevalence_Constant"), "best_params"] == "causal_per_fold").all()
