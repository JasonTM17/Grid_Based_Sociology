"""Build the editable 12-slide Vietnamese STING–PAPI defense deck.

Python reads the committed evidence and recomputes the shared-sample comparison.
The companion ES module authors native PowerPoint tables/charts with
``@oai/artifact-tool``. It never trains a new forecasting model or modifies results.
The artifact engine also embeds Excel chart workbooks and verifies that every
cached point matches its referenced cell before publishing the output file.

Usage (from the repository root)::
    python scripts/deliverables/build_slides.py
    python scripts/deliverables/build_slides.py --data-only evidence.json
    python scripts/deliverables/build_slides.py --engine artifact --render-dir preview

The default portable engine exports the reviewed snapshot only when its evidence
and authoring source still match. The optional artifact engine needs Node and a
runtime that provides @oai/artifact-tool. Managed runtimes
can provide CODEX_PRIMARY_RUNTIME_NODE and CODEX_PRIMARY_RUNTIME_NODE_MODULES.
Outside that runtime, use ARTIFACT_NODE / ARTIFACT_NODE_MODULES when a licensed
runtime already supplies the package. Use --render-dir for optional slide previews.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import kruskal
from sklearn.cluster import DBSCAN, KMeans
from sklearn.datasets import make_blobs
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
from preprocessing import scale_audit, score_columns  # noqa: E402
from sting import STING  # noqa: E402
from scripts.analysis.stakeholder_summary import health_sensitivity  # noqa: E402
from scripts.analysis.sting_walkthrough import walkthrough_evidence  # noqa: E402
from scripts.deliverables.sting_evidence import province_evidence  # noqa: E402
from scripts.analysis.panel_inference import evaluate_subspace_fdr  # noqa: E402
from scripts.analysis.predict_sweep import compare_min_counts  # noqa: E402

OUT = ROOT / "slides" / "Nhom15_STING_PAPI.pptx"
SLIDE_COUNT = 12


def _records(frame: pd.DataFrame) -> list[dict]:
    """Return strict JSON-compatible values, including missing numeric cells."""
    return json.loads(frame.to_json(orient="records", force_ascii=False, double_precision=15))


def build_evidence() -> dict:
    config = json.loads((ROOT / "models/predict_config.json").read_text(encoding="utf-8"))
    panel = pd.read_csv(ROOT / "data/processed/papi_panel_v1_LOCKED.csv")
    features = config["features"]
    pars = config["sting"]
    resolution = pars["factor"] ** pars["cluster_level"]
    ref = panel.loc[panel.year.le(2023)].dropna(subset=features).copy()
    scaler = StandardScaler().fit(ref[features])
    z = scaler.transform(ref[features])
    grid = STING(n_levels=pars["n_levels"], factor=pars["factor"], min_count=pars["min_count"]).fit(z)
    labels = grid.cluster(level=pars["cluster_level"], connectivity=pars["connectivity"])
    raw_lo, raw_hi = scaler.inverse_transform([grid.bounds_min_, grid.bounds_max_])
    raw_step = (raw_hi - raw_lo) / resolution
    km = KMeans(n_clusters=2, n_init=10, random_state=42).fit_predict(z)
    db = DBSCAN(eps=0.2, min_samples=5).fit_predict(z)
    common = (labels >= 0) & (db >= 0)
    comparison = [
        {"method": name, "clusters": len(set(lab[lab >= 0])),
         "noise_pct": float(100 * np.mean(lab == -1)),
         "silhouette": float(silhouette_score(z[common], lab[common]))}
        for name, lab in [("STING", labels), ("K-means (k = 2)", km), ("DBSCAN (ε = 0,2, MinPts = 5)", db)]
    ]
    recorded = pd.read_csv(ROOT / "results/predict_all_years.csv")
    joined = ref.assign(rebuilt=labels).merge(
        recorded.loc[recorded.year.le(2023), ["province_code", "year", "pred_cluster"]],
        on=["province_code", "year"], validate="one_to_one")
    if len(joined) != len(ref) or not np.array_equal(joined.rebuilt, joined.pred_cluster):
        raise ValueError("Rebuilt reference labels differ from the committed evidence")
    all_raw = panel[features].dropna().to_numpy()
    all_z = StandardScaler().fit_transform(all_raw)
    raw_grid = STING(n_levels=pars["n_levels"], factor=pars["factor"], min_count=pars["min_count"]).fit(all_raw)
    scaled_grid = STING(n_levels=pars["n_levels"], factor=pars["factor"], min_count=pars["min_count"]).fit(all_z)
    raw_labels = raw_grid.cluster(level=pars["cluster_level"], connectivity=pars["connectivity"])
    scaled_labels = scaled_grid.cluster(level=pars["cluster_level"], connectivity=pars["connectivity"])
    same_cells = int(np.all(raw_grid.point_cell_index(pars["cluster_level"]) == scaled_grid.point_cell_index(pars["cluster_level"]), axis=1).sum())
    syn_x, syn_true = make_blobs(n_samples=240, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=42)
    syn_grid = STING(n_levels=3, factor=4, min_count=3).fit(syn_x)
    syn_labels = syn_grid.cluster(level=2, connectivity=1)
    if any(sum(c.count for c in cells.values()) != len(syn_x) for cells in syn_grid.cells_.values()):
        raise ValueError("Synthetic count conservation failed")
    observed = pd.read_csv(ROOT / "results/papi_observed_grid_2024.csv")
    sensitivity = health_sensitivity(observed)
    robustness = pd.read_csv(ROOT / "results/rigor_unsupervised_baselines.csv")
    historical = robustness.loc[
        robustness.section.eq("common_sample_silhouette") & robustness.dataset.eq("2011-2023 (n=808)")
    ].set_index("method", verify_integrity=True)
    boot = robustness.loc[robustness.section.eq("province_bootstrap_200")].set_index("method", verify_integrity=True)
    methods = [
        ("STING (3/4/5/2)", "STING (16 × 16)"), ("KMeans (k=2)", "K-Means (k = 2)"),
        ("Agglomerative Ward (k=3)", "Agglomerative Ward"),
        ("GMM full (k=3)", "GMM full"), ("DBSCAN (eps=0.2, min_samples=5)", "DBSCAN (ε = 0,2)"),
    ]
    comparison_five = []
    for method, label in methods:
        row = historical.loc[method]
        if row.n_common != common.sum():
            raise ValueError(f"Mẫu đối chiếu không khớp ở {method}")
        comparison_five.append({
            "method": label, "clusters": int(row.k), "noise": float(row.noise_ratio),
            "silhouette": float(row.silhouette_common),
            "retention": float(boot.loc[method, "retention_mean"]) if method in boot.index else None,
            "ari": float(boot.loc[method, "ari_full_vs_sting"]) if method in boot.index else None,
            "db": float(row.davies_bouldin), "ch": float(row.calinski_harabasz),
        })
    stake = pd.read_csv(ROOT / "results/stakeholder_province_summary_2024.csv")
    core = stake.loc[stake.cluster.eq(2)]
    q1, q3 = core.sd_6_1.quantile([0.25, 0.75])
    lower = float(q1 - 0.5 * (q3 - q1))
    core_median_42 = float(core.sd_4_2.median())
    # Use numeric labels and values rather than wording as the grouping contract.
    sparse = stake.cluster.eq(-1)
    high_side = sparse & stake.sd_4_2.ge(core_median_42) & stake.sd_6_1.ge(lower)
    masks = [stake.cluster.eq(2), high_side, sparse & stake.sd_6_1.lt(lower), stake.cluster.isna()]
    groups = []
    for key, mask in zip(["core", "high_side", "low_61", "missing"], masks, strict=True):
        frame = stake.loc[mask]
        groups.append({"key": key, "n": len(frame), "share": len(frame) / len(stake),
                       "median_42": float(frame.sd_4_2.median()) if frame.sd_4_2.notna().any() else None,
                       "median_61": float(frame.sd_6_1.median()) if frame.sd_6_1.notna().any() else None,
                       "median_grdp": float(frame.grdp_2024_mil_vnd.median()),
                       "names": frame.province_vi.tolist()})
    health_by_zone = []
    for label, frame in (("Cụm 2", core), ("Ngoài vùng dày", stake.loc[sparse])):
        scores = frame.sd_6_1
        q25, median, q75 = scores.quantile([0.25, 0.5, 0.75])
        health_by_zone.append({"label": label, "n": int(scores.count()), "q25": float(q25),
                               "median_42": float(frame.sd_4_2.median()),
                               "median": float(median), "q75": float(q75),
                               "below": int(scores.lt(lower).sum())})
    prev = recorded.loc[recorded.year.eq(2023)].set_index("province_code")
    curr = recorded.loc[recorded.year.eq(2024)].set_index("province_code")
    codes = prev.index.intersection(curr.index)
    transitions = [[int(((prev.loc[codes].pred_cluster == a) & (curr.loc[codes].pred_cluster == b)).sum())
                    for b in [2, -1]] for a in [2, -1]]
    trace = []
    for year in [2023, 2024]:
        row = panel.loc[panel.year.eq(year) & panel.province_vi.eq("Lạng Sơn")].iloc[0]
        point = scaler.transform(pd.DataFrame([row[features]], columns=features))
        cell = tuple(int(v) for v in grid._assign(point, resolution)[0][0])
        count = grid.cells_[pars["cluster_level"]].get(cell)
        label = int(grid.predict(point)[0])
        trace.append({"year": year, "x": float(row.sd_4_2), "y": float(row.sd_6_1),
                      "cell": list(cell), "count": count.count if count else 0, "label": label})
    external = pd.read_csv(ROOT / "results/external_validation.csv")
    poverty = pd.read_csv(ROOT / "results/poverty_validation.csv")
    pci_row = external.loc[external.section.eq("pci_2011_2022") & external.group.eq("Kruskal–Wallis")].iloc[0]
    poverty_raw = poverty.loc[poverty.section.eq("poverty_pooled_raw") & poverty.group.eq("Kruskal–Wallis")].iloc[0]
    poverty_demean = poverty.loc[poverty.section.eq("poverty_pooled_demeaned") & poverty.group.eq("Kruskal–Wallis")].iloc[0]
    poverty_eta = poverty.loc[poverty.section.eq("poverty_pooled_demeaned") & poverty.group.eq("eta squared")].iloc[0]
    def parsed_p(note: str) -> float:
        match = re.search(r"p = ([0-9.eE+-]+)", note)
        if match is None:
            raise ValueError(f"Cannot read recorded p-value: {note}")
        return float(match.group(1))
    label_keys = recorded[["province_code", "year", "pred_cluster"]]
    grdp = pd.read_csv(ROOT / "data/processed/external_gso_grdp_63.csv").merge(
        label_keys, on=["province_code", "year"], validate="one_to_one").dropna(subset=["pred_cluster", "grdp_per_capita_million_vnd"])
    grdp_test = kruskal(*[g.grdp_per_capita_million_vnd.to_numpy() for _, g in grdp.groupby("pred_cluster")])
    pop = pd.read_csv(ROOT / "data/processed/external_gso_population_63_full.csv")
    odm = pd.read_csv(ROOT / "data/processed/external_odm_health_63.csv").merge(
        pop.loc[pop.year.eq(2020), ["province_code", "gso_pop_total_thousand"]], on="province_code", validate="one_to_one").merge(
        label_keys, on=["province_code", "year"], validate="one_to_one")
    odm["density"] = odm.hospital_count_odm2020 / odm.gso_pop_total_thousand
    odm_test = kruskal(*[g.density.to_numpy() for _, g in odm.groupby("pred_cluster")])
    external_checks = {"pci_n": int(pci_row.n), "pci_p": parsed_p(pci_row.note),
                       "grdp_n": len(grdp), "grdp_p": float(grdp_test.pvalue),
                       "odm_n": len(odm), "odm_p": float(odm_test.pvalue),
                       "odm_zero_count": int(odm.hospital_count_odm2020.eq(0).sum()),
                       "poverty_n": int(poverty_raw.n), "poverty_raw_p": parsed_p(poverty_raw.note),
                       "poverty_demeaned_p": parsed_p(poverty_demean.note),
                       "poverty_eta_note": poverty_eta.note}

    # Detailed slide evidence for preprocessing, supervised, deep regression, high-dim STING & panel inference
    audit_df = pd.read_csv(ROOT / "results/preprocessing_audit.csv")
    sens_df = pd.read_csv(ROOT / "results/preprocessing_sensitivity.csv")
    sup_df = pd.read_csv(ROOT / "results/supervised_metrics.csv")
    rd_df = pd.read_csv(ROOT / "results/regression_deep_analysis.csv")
    hd_df = pd.read_csv(ROOT / "results/high_dim_sting.csv").set_index("method")
    pi_df = pd.read_csv(ROOT / "results/panel_inference.csv").set_index("hypothesis_id")

    # Dựng lại lưới tham chiếu sau khi bỏ các dòng |z| > 3 để đếm trực tiếp số dòng
    # ngoài vùng dày của hai phương án tiền xử lý, thay vì ghi sẵn tỷ lệ trong slide.
    ref_outliers = np.abs(z).max(axis=1) > 3.0
    outlier_grid = STING(
        n_levels=pars["n_levels"], factor=pars["factor"], min_count=pars["min_count"]
    ).fit(z[~ref_outliers])
    outlier_labels = outlier_grid.cluster(level=pars["cluster_level"], connectivity=pars["connectivity"])
    drop_outlier_noise = float(np.mean(outlier_labels == -1))
    subspace_fdr = evaluate_subspace_fdr(
        pd.read_csv(ROOT / "results/high_dim_sting_subspaces.csv"), "ext_pci_dm_p"
    )

    preprocessing = {
        # Số ô điểm 0.0 chuyển thành NaN chỉ còn trong đầu ra notebook tiền xử lý
        # ("109 ô 0.0 → NaN"); không tệp nào trong results/ lưu lại đại lượng này.
        "zero_to_nan": 109,
        "total_missing": int(panel[score_columns(panel)].isna().sum().sum()),
        "scale_flagged": len(scale_audit(panel)),
        "outliers_train2d": int(ref_outliers.sum()),
        "drop_outlier_noise": f"{100 * drop_outlier_noise:.1f}%".replace(".", ","),
        "max_abs_delta": f"{sens_df['delta_vs_A'].abs().max():.3f}".replace(".", ","),
        "n_audit_rows": len(audit_df),
    }
    rf_bal = sup_df.loc[sup_df["model"] == "random forest (balanced)"].iloc[0]
    lr_bal = sup_df.loc[sup_df["model"] == "logistic regression (balanced)"].iloc[0]
    supervised_summary = {
        "rf_bal_cv": float(rf_bal["value_cv"]),
        "rf_bal_acc": float(rf_bal["holdout_acc"]),
        "rf_bal_f1": float(rf_bal["holdout_macro_f1"]),
        "lr_bal_cv": float(lr_bal["value_cv"]),
        "lr_bal_acc": float(lr_bal["holdout_acc"]),
        "lr_bal_f1": float(lr_bal["holdout_macro_f1"]),
    }
    rd_idx = rd_df.set_index("item")
    regression_deep = {
        "carry_cv_r2": float(rd_idx.loc["Giữ nguyên năm trước (carry-forward)", "metric_primary"]),
        "carry_ho_mae": float(rd_idx.loc["Giữ nguyên năm trước (carry-forward)", "holdout_mae"]),
        "carry_ho_r2": float(rd_idx.loc["Giữ nguyên năm trước (carry-forward)", "holdout_r2"]),
        "ar1_cv_r2": float(rd_idx.loc["AR(1) OLS (chỉ 6.1)", "metric_primary"]),
        "ar1_ho_mae": float(rd_idx.loc["AR(1) OLS (chỉ 6.1)", "holdout_mae"]),
        "ar1_ho_r2": float(rd_idx.loc["AR(1) OLS (chỉ 6.1)", "holdout_r2"]),
        "ridge_cv_r2": float(rd_idx.loc["Ridge (8 đặc trưng, chính thức)", "metric_primary"]),
        "ridge_ho_mae": float(rd_idx.loc["Ridge (8 đặc trưng, chính thức)", "holdout_mae"]),
        "ridge_ho_r2": float(rd_idx.loc["Ridge (8 đặc trưng, chính thức)", "holdout_r2"]),
        "delta_cv_r2": float(rd_idx.loc["Mô hình sai phân Δ6.1 = y(t+1)-y(t) (Ridge)", "metric_primary"]),
        "delta_ho_mae": float(rd_idx.loc["Mô hình sai phân Δ6.1 = y(t+1)-y(t) (Ridge)", "holdout_mae"]),
        "delta_ho_r2": float(rd_idx.loc["Mô hình sai phân Δ6.1 = y(t+1)-y(t) (Ridge)", "holdout_r2"]),
        "panel_fe_cv_r2": float(rd_idx.loc["Panel FE: Ridge + OneHot 63 tỉnh", "metric_primary"]),
        "panel_fe_ho_mae": float(rd_idx.loc["Panel FE: Ridge + OneHot 63 tỉnh", "holdout_mae"]),
        "panel_fe_ho_r2": float(rd_idx.loc["Panel FE: Ridge + OneHot 63 tỉnh", "holdout_r2"]),
        "ablation_cv_r2": float(rd_idx.loc["Ablation Ridge (7 đặc trưng, bỏ 6.1)", "metric_primary"]),
        "ablation_ho_mae": float(rd_idx.loc["Ablation Ridge (7 đặc trưng, bỏ 6.1)", "holdout_mae"]),
        "ablation_ho_r2": float(rd_idx.loc["Ablation Ridge (7 đặc trưng, bỏ 6.1)", "holdout_r2"]),
        "wilcoxon_oof_p": float(rd_idx.loc["OOF CV 2017–2022: Ridge vs Carry-Forward", "metric_secondary"]),
        "wilcoxon_ho_p": float(rd_idx.loc["Holdout 2023→2024: Ridge vs Carry-Forward", "metric_secondary"]),
        "conf90_cov": float(rd_idx.loc["Conformal 90% (OOF 2017–2022)", "metric_primary"]),
        "conf90_rad": float(rd_idx.loc["Conformal 90% (OOF 2017–2022)", "metric_secondary"]),
    }
    high_dim = {
        "d2_f4_noise": float(hd_df.loc["Thang thưa d=2 (f=4 lv=2 mc=5 (res=16))", "noise_ratio"]),
        "d3_f4_noise": float(hd_df.loc["Thang thưa d=3 (f=4 lv=2 mc=5 (res=16))", "noise_ratio"]),
        "d8q4_k": int(hd_df.loc["8D d1..d8 Quantile L=3 f=2 lv=1 mc=4", "n_clusters"]),
        "d8q4_noise": float(hd_df.loc["8D d1..d8 Quantile L=3 f=2 lv=1 mc=4", "noise_ratio"]),
        "d8q4_sil": float(hd_df.loc["8D d1..d8 Quantile L=3 f=2 lv=1 mc=4", "silhouette_orig"]),
        "d8q5_k": int(hd_df.loc["8D d1..d8 Quantile mc=5 (time-split -> 2024)", "n_clusters"]),
        "d8q5_noise": float(hd_df.loc["8D d1..d8 Quantile mc=5 (time-split -> 2024)", "noise_ratio"]),
        "d8q5_sil": float(hd_df.loc["8D d1..d8 Quantile mc=5 (time-split -> 2024)", "silhouette_orig"]),
        "d8q5_ho": float(hd_df.loc["8D d1..d8 Quantile mc=5 (time-split -> 2024)", "holdout_2024_cov"]),
        "q7_k": int(hd_df.loc["8D Quantile L=3 f=2 lv=1 mc=7 (2.2x exp)", "n_clusters"]),
        "q7_noise": float(hd_df.loc["8D Quantile L=3 f=2 lv=1 mc=7 (2.2x exp)", "noise_ratio"]),
        "q7_sil": float(hd_df.loc["8D Quantile L=3 f=2 lv=1 mc=7 (2.2x exp)", "silhouette_orig"]),
        "q7_ho": float(hd_df.loc["8D Quantile L=3 f=2 lv=1 mc=7 (2.2x exp)", "holdout_2024_cov"]),
        "cu5_k": int(hd_df.loc["CLIQUE Uniform 5D (1.3, 4.1..4.4) tau=0.03", "n_clusters"]),
        "cu5_noise": float(hd_df.loc["CLIQUE Uniform 5D (1.3, 4.1..4.4) tau=0.03", "noise_ratio"]),
        "cu5_sil": float(hd_df.loc["CLIQUE Uniform 5D (1.3, 4.1..4.4) tau=0.03", "silhouette_orig"]),
        "cu5_ho": float(hd_df.loc["CLIQUE Uniform 5D (1.3, 4.1..4.4) tau=0.03", "holdout_2024_cov"]),
        "cq4_k": int(hd_df.loc["CLIQUE Quantile 4D (4.1..4.3, 6.3) tau=0.05", "n_clusters"]),
        "cq4_noise": float(hd_df.loc["CLIQUE Quantile 4D (4.1..4.3, 6.3) tau=0.05", "noise_ratio"]),
        "cq4_sil": float(hd_df.loc["CLIQUE Quantile 4D (4.1..4.3, 6.3) tau=0.05", "silhouette_orig"]),
        "cq4_ho": float(hd_df.loc["CLIQUE Quantile 4D (4.1..4.3, 6.3) tau=0.05", "holdout_2024_cov"]),
        "q2d_noise": float(hd_df.loc["2D Quantile (4.2, 6.1) L=3 f=4 lv=2 mc=5", "noise_ratio"]),
        "q2d_sil": float(hd_df.loc["2D Quantile (4.2, 6.1) L=3 f=4 lv=2 mc=5", "silhouette_orig"]),
    }
    panel_inf = {
        "2d_pci_raw": float(pi_df.loc["2d_pci", "naive_mwu_raw_p"]),
        "2d_pci_b": float(pi_df.loc["2d_pci", "beta_yrfe"]),
        "2d_pci_cr1": float(pi_df.loc["2d_pci", "p_cr1_yrfe"]),
        "2d_pci_n_cr1": int(pi_df.loc["2d_pci", "n_obs"]),
        "2d_pci_waldf": float(pi_df.loc["2d_pci", "joint_wald_f"]),
        "2d_pci_waldp": float(pi_df.loc["2d_pci", "joint_wald_p"]),
        "2d_pci_tw": float(pi_df.loc["2d_pci", "p_cr1_twfe"]),
        "2d_grdp_n_cr1": int(pi_df.loc["2d_grdp", "n_obs"]),
        "2d_grdp_cr1": float(pi_df.loc["2d_grdp", "p_cr1_yrfe"]),
        "2d_grdp_tw": float(pi_df.loc["2d_grdp", "p_cr1_twfe"]),
        "2d_pov_n_cr1": int(pi_df.loc["2d_poverty", "n_obs"]),
        "2d_pov_cr1": float(pi_df.loc["2d_poverty", "p_cr1_yrfe"]),
        "hd_pci_raw": float(pi_df.loc["hd8_q7_pci", "naive_mwu_raw_p"]),
        "hd_pci_b": float(pi_df.loc["hd8_q7_pci", "beta_yrfe"]),
        "hd_pci_cr1": float(pi_df.loc["hd8_q7_pci", "p_cr1_yrfe"]),
        "hd_pci_tw": float(pi_df.loc["hd8_q7_pci", "p_cr1_twfe"]),
        "hd_pci_holm": float(pi_df.loc["hd8_q7_pci", "holm_p_family"]),
        "hd_pci_holm_g": float(pi_df.loc["hd8_q7_pci", "holm_p_global"]),
        "hd_pci_wcr": float(pi_df.loc["hd8_q7_pci", "p_wcr_yrfe"]),
        "wy_pci_raw": float(pi_df.loc["hd8_wy_pci", "naive_mwu_raw_p"]),
        "wy_pci_b": float(pi_df.loc["hd8_wy_pci", "beta_yrfe"]),
        "wy_pci_cr1": float(pi_df.loc["hd8_wy_pci", "p_cr1_yrfe"]),
        "wy_pci_tw": float(pi_df.loc["hd8_wy_pci", "p_cr1_twfe"]),
        "hd_grdp_raw": float(pi_df.loc["hd8_q7_grdp", "naive_mwu_raw_p"]),
        "hd_grdp_b": float(pi_df.loc["hd8_q7_grdp", "beta_yrfe"]),
        "hd_grdp_cr1": float(pi_df.loc["hd8_q7_grdp", "p_cr1_yrfe"]),
        "hd_grdp_tw": float(pi_df.loc["hd8_q7_grdp", "p_cr1_twfe"]),
        "hd_grdp_holm_g": float(pi_df.loc["hd8_q7_grdp", "holm_p_global"]),
        "hd_pov_raw": float(pi_df.loc["hd8_q7_poverty", "naive_mwu_raw_p"]),
        "hd_pov_b": float(pi_df.loc["hd8_q7_poverty", "beta_yrfe"]),
        "hd_pov_cr1": float(pi_df.loc["hd8_q7_poverty", "p_cr1_yrfe"]),
        "hd_pov_tw": float(pi_df.loc["hd8_q7_poverty", "p_cr1_twfe"]),
        "sub_naive": int(subspace_fdr["n_naive_05"]),
        "sub_bh": int(subspace_fdr["n_bh_05"]),
        "sub_by": int(subspace_fdr["n_by_05"]),
        "sub_holm": int(subspace_fdr["n_holm_05"]),
    }
    ncv_df = pd.read_csv(ROOT / "results/rigor_nested_cv.csv")
    cal_df = pd.read_csv(ROOT / "results/rigor_classification_calibration.csv")
    rreg_df = pd.read_csv(ROOT / "results/rigor_regression_inference_conformal.csv")
    rbnc_df = pd.read_csv(ROOT / "results/rigor_regime_and_sting_bench.csv")
    ncv_clf = ncv_df[(ncv_df.section == "classification_summary") & (ncv_df.window_label == "2018-2022")].set_index("model")
    cal_rf_ho = cal_df[(cal_df.section == "main_metrics") & (cal_df.regime == "holdout_2024") & (cal_df.model == "RF_bal") & (cal_df.calibration == "platt")].iloc[0]
    r_rc = rreg_df[(rreg_df.section == "paired_oof_inference") & (rreg_df.comparison == "Ridge (8F) vs Carry-Forward") & (rreg_df.metric_or_test == "delta_mae")].iloc[0]
    r_lg = rreg_df[(rreg_df.section == "residual_diagnostics") & (rreg_df.comparison == "Ridge (8F)") & (rreg_df.metric_or_test == "panel_lag1_autocorr") & (rreg_df.regime == "oof_2017_2022")].iloc[0]
    r_rw2 = rreg_df[(rreg_df.section == "conformal_fold") & (rreg_df.comparison == "Rolling_W2") & (rreg_df.metric_or_test == "conformal_90%") & (rreg_df.regime == "origin=2023->target=2024")].iloc[0]
    w7_r = rbnc_df[(rbnc_df.section == "window_regime_fold") & (rbnc_df.regime_or_box == "origin=2023->target=2024") & (rbnc_df.window_or_param == "rolling_W7") & (rbnc_df.method == "Ridge_tuned")].iloc[0]
    w7_e = rbnc_df[(rbnc_df.section == "window_regime_fold") & (rbnc_df.regime_or_box == "origin=2023->target=2024") & (rbnc_df.window_or_param == "rolling_W7") & (rbnc_df.method == "ElasticNet_tuned")].iloc[0]
    td_rows = rbnc_df[rbnc_df.section.isin(["query_top_down_papi", "query_top_down_64x64"]) & (rbnc_df.regime_or_box == "tight_core")]
    rigor_summary = {
        "ncv_rf_f1": float(ncv_clf.loc["RF balanced", "nested_score"]),
        "ncv_rf_opt": float(ncv_clf.loc["RF balanced", "selection_optimism"]),
        "ncv_nb_f1": float(ncv_clf.loc["GaussianNB", "nested_score"]),
        "cal_rf_ho_auc": float(cal_rf_ho["roc_auc"]),
        "cr1_rc_p": float(r_rc["p_cr1"]),
        "wcr_rc_p": float(r_rc["p_wcr"]),
        "lag1_r": float(r_lg["se_iid"]),
        "lag1_p": float(r_lg["p_cr1"]),
        "rw2_cov": float(r_rw2["estimate"]),
        "rw2_w": float(r_rw2["se_iid"]),
        "w7_ridge_mae": float(w7_r["mae"]),
        "w7_ridge_r2": float(w7_r["r2"]),
        "w7_en_mae": float(w7_e["mae"]),
        "w7_en_r2": float(w7_e["r2"]),
        "td_prune_lo": float(td_rows["noise_or_pruned"].min()),
        "td_prune_hi": float(td_rows["noise_or_pruned"].max()),
        "td_spd_lo": float(td_rows["speedup"].min()),
        "td_spd_hi": float(td_rows["speedup"].max()),
    }
    s2d_df = pd.read_csv(ROOT / "results/sting_2d_deep_dive.csv")
    gs_sum = s2d_df.loc[s2d_df["section"] == "grid_shift_summary"].iloc[0]
    mc5_c2 = s2d_df.loc[(s2d_df["section"] == "connectivity_mc_sweep") & s2d_df["param_or_model"].str.startswith("mc=5, conn=2")].iloc[0]
    conf_mah = s2d_df.loc[(s2d_df["section"] == "joint_2d_conformal_90") & s2d_df["param_or_model"].str.startswith("Mahalanobis")].iloc[0]
    conf_bonf = s2d_df.loc[(s2d_df["section"] == "joint_2d_conformal_90") & s2d_df["param_or_model"].str.startswith("Bonferroni")].iloc[0]
    sting_2d_deep = {
        "gs_ari_mean": float(gs_sum["metric_1"]),
        "gs_ari_min": float(gs_sum["metric_5"]),
        "gs_cov24_mean": float(gs_sum["metric_2"]),
        "gs_agree_min": float(gs_sum["metric_4"]),
        "conn8_ari": float(mc5_c2["metric_4"]),
        "mah_cov": float(conf_mah["metric_1"]),
        "mah_area": float(conf_mah["metric_2"]),
        "bonf_area": float(conf_bonf["metric_2"]),
        "mah_area_ratio": float(conf_mah["metric_3"]),
    }
    spatial = {
        "obs61_i": float(pi_df.loc["all_2024_sd_6_1", "beta_yrfe"]),
        "obs61_p": float(pi_df.loc["all_2024_sd_6_1", "p_cr1_yrfe"]),
        "pred_i": float(pi_df.loc["pred_ridge_2024", "beta_yrfe"]),
        "pred_p": float(pi_df.loc["pred_ridge_2024", "p_cr1_yrfe"]),
        "resid_i": float(pi_df.loc["residual_ridge_2024", "beta_yrfe"]),
        "resid_p": float(pi_df.loc["residual_ridge_2024", "p_cr1_yrfe"]),
    }

    # Đánh giá sau phân cụm, ablation và hiệu năng tính toán của lưới STING đóng băng.
    post_df = pd.read_csv(ROOT / "results/cluster_evaluation_metrics.csv").set_index("method")
    abl_df = pd.read_csv(ROOT / "results/sting_ablation.csv")
    eff_df = pd.read_csv(ROOT / "results/sting_efficiency.csv")
    totals_ms = (
        eff_df.loc[eff_df["step"].str.startswith("Tổng")]
        .pivot(index="n", columns="algorithm", values="seconds_median") * 1000
    )

    def _abl(option: str, column: str) -> float:
        return float(abl_df.loc[abl_df["option"].eq(option), column].iat[0])

    post_clustering = {
        "silhouette": {name: float(post_df.loc[name, "silhouette"]) for name in ("STING (đóng băng)", "K-Means k=2", "DBSCAN eps=0.2")},
        "wcss": {name: float(post_df.loc[name, "wcss"]) for name in ("STING (đóng băng)", "K-Means k=2", "DBSCAN eps=0.2")},
        "ari": {name: float(post_df.loc[name, "ari_vs_sting"]) for name in ("K-Means k=2", "DBSCAN eps=0.2")},
        "nmi": {name: float(post_df.loc[name, "nmi_vs_sting"]) for name in ("K-Means k=2", "DBSCAN eps=0.2")},
        "kmeans_max_ari": float(post_df.loc[[f"K-Means k={k}" for k in (2, 3, 4, 5)], "ari_vs_sting"].max()),
        "sting_noise": int(post_df.loc["STING (đóng băng)", "n_noise"]),
        "shared_noise": int(
            pd.read_csv(ROOT / "results/cluster_label_crosstab.csv")
            .loc[lambda frame: frame["method"].eq("DBSCAN eps=0.2") & frame["sting_label"].eq(-1) & frame["label"].eq(-1), "n"]
            .sum()
        ),
        "holdout_n": int(_abl("3 điểm", "holdout_n")),
        "baseline_in": int(_abl("Tầng 2 · ngưỡng 5 · kề 4 hướng · không lọc", "holdout_in_cluster")),
        "dense_at_six": int(_abl("6 điểm", "n_dense_cells")),
        "clusters_at_six": int(_abl("6 điểm", "n_clusters")),
        "lower_threshold_in": int(_abl("3 điểm", "holdout_in_cluster")),
        "level_one_in": int(_abl("Tầng 1 (lưới 4×4)", "holdout_in_cluster")),
        "total_ms": {
            str(int(size)): {str(algorithm): float(value) for algorithm, value in row.items() if not pd.isna(value)}
            for size, row in totals_ms.iterrows()
        },
        "fastest": {str(int(size)): str(row.idxmin()) for size, row in totals_ms.iterrows()},
    }

    source_paths = [
        "scripts/deliverables/academic_references.py",
        "scripts/analysis/sting_walkthrough.py", "scripts/analysis/sting_grid_anatomy.py",
        "scripts/deliverables/build_slides.py", "scripts/deliverables/slides_author.py",
        "scripts/deliverables/slides_chart_workbooks.py",
        "scripts/deliverables/sting_evidence.py", "results/sting_stability_2024.csv",
        "src/sting.py", "src/preprocessing.py", "src/high_dim.py", "models/predict_config.json",
        "data/processed/papi_panel_v1_LOCKED.csv", "data/processed/papi_panel_63_2011_2024.csv",
        "results/predict_all_years.csv",
        "results/papi_observed_grid_2024.csv", "results/stakeholder_province_summary_2024.csv",
        "results/papi_forecast_2024.json", "results/robustness.csv", "results/protocol_sensitivity.md",
        "results/external_validation.csv", "results/external_validation.md", "results/poverty_validation.csv",
        "results/preprocessing_audit.csv", "results/preprocessing_sensitivity.csv",
        "results/metrics.csv", "results/predict_summary.md", "results/supervised_metrics.csv",
        "results/course_supervised_baselines.csv", "results/course_supervised_baselines.md",
        "results/regression_deep_analysis.csv", "results/regression_conformal_2024.csv",
        "results/high_dim_sting.csv", "results/high_dim_sting_subspaces.csv",
        "results/panel_inference.csv", "results/future_work_backtest.csv",
        "results/rigor_nested_cv.csv", "results/rigor_classification_calibration.csv",
        "results/rigor_regression_inference_conformal.csv", "results/rigor_regime_and_sting_bench.csv",
        "results/sting_2d_deep_dive.csv", "results/sting_2d_trajectories_63.csv",
        "results/cluster_evaluation_metrics.csv", "results/sting_ablation.csv", "results/sting_efficiency.csv",
        "results/cluster_label_crosstab.csv",
        "scripts/analysis/cluster_evaluation.py", "scripts/common/cluster_evaluation.py",
        "results/figs/regression_diagnostics_deep.png", "results/figs/high_dim_sting_analysis.png",
        "results/figs/panel_inference_diagnostics.png",
        "results/figs/sting_2d_deep_dive.png",
        "reports/crosscheck_mendeley.md", "data/processed/papi_panel_scale_metadata.csv",
        "data/processed/external_gso_grdp_63.csv", "data/processed/external_gso_population_63_full.csv",
        "data/processed/external_odm_health_63.csv", "scripts/common/midterm_clustering.py",
        "scripts/common/papi_forecast.py", "scripts/analysis/predict_sweep.py",
        "scripts/supervised/regression_deep_analysis.py", "scripts/analysis/high_dim_sting.py",
        "scripts/analysis/panel_inference.py", "scripts/analysis/academic_rigor_experiments.py",
        "scripts/analysis/sting_2d_deep_dive.py",
        "app.py", "scripts/analysis/client_product.py", "reports/huong-dan-dashboard-papi.md",
    ]
    def _source_digest(name: str) -> str:
        # Băm đúng byte của tệp để so được với `sha256sum`; `.gitattributes` ghim
        # eol=lf cho nguồn văn bản nên giá trị vẫn ổn định giữa các lần checkout.
        # Không chuẩn hoá CRLF cho ảnh PNG: cặp byte 0x0D 0x0A trong tệp nhị phân
        # là dữ liệu thật, không phải dấu xuống dòng.
        return hashlib.sha256((ROOT / name).read_bytes()).hexdigest()

    source_sha256 = {name: _source_digest(name) for name in source_paths}
    # Display the fitted cells, with 6.1 increasing upwards and 4.2 to the right.
    cell_counts = np.zeros((resolution, resolution), dtype=int)
    cell_labels = np.full_like(cell_counts, -1)
    ix, iy = grid.point_cell_index(pars["cluster_level"]).T
    np.add.at(cell_counts, (iy, ix), 1)
    cell_labels[iy, ix] = labels
    if not np.array_equal(cell_counts >= pars["min_count"], cell_labels >= 0):
        raise ValueError("Dense cell mask differs from fitted STING labels")
    payload = {"reference_grid": {"counts": cell_counts[::-1].tolist(), "labels": cell_labels[::-1].tolist()},
               "walkthrough": walkthrough_evidence(), "province_stats": province_evidence(ROOT),
               "slide_count": SLIDE_COUNT, "config": config, "external_checks": external_checks,
               "preprocessing": preprocessing, "supervised_summary": supervised_summary,
               "regression_deep": regression_deep, "high_dim": high_dim,
               "panel_inf": panel_inf, "rigor_summary": rigor_summary, "sting_2d_deep": sting_2d_deep, "spatial": spatial,
               "post_clustering": post_clustering,
               "source_sha256": source_sha256,
               "panel_rows": len(panel), "panel_columns": len(panel.columns),
               "reference_n": len(ref), "all_complete_n": len(all_raw),
               "reference_counts": {str(int(k)): int(v) for k, v in zip(*np.unique(labels, return_counts=True), strict=True)},
               "shared_n": int(common.sum()), "comparison": comparison,
               "same_cells": same_cells, "same_labels": bool(np.array_equal(raw_labels, scaled_labels)),
               "synthetic_ari": float(adjusted_rand_score(syn_true, syn_labels)),
               "synthetic_clusters": len(set(syn_labels[syn_labels >= 0])), "synthetic_noise": int((syn_labels == -1).sum()),
               "observed": _records(observed), "stakeholders": _records(stake),
               "groups": groups, "threshold_61": lower, "core_median_42": core_median_42,
               "health_sensitivity": sensitivity.to_dict("records"), "comparison_five": comparison_five,
               "health_by_zone": health_by_zone, "min_count_comparison": compare_min_counts(panel, config),
               "grid_raw_lo": raw_lo.tolist(), "grid_raw_step": raw_step.tolist(),
               "transitions": transitions, "transition_n": len(codes), "trace": trace,
               "core_lower_n": int(core.sd_6_1.lt(lower).sum()),
               "stable_names": stake.loc[stake.years_cluster2_2011_2024.eq(14), "province_vi"].tolist(),
               "forecast": json.loads((ROOT / "results/papi_forecast_2024.json").read_text(encoding="utf-8")),
               "robustness": _records(pd.read_csv(ROOT / "results/robustness.csv")),
               "course_baselines": _records(pd.read_csv(ROOT / "results/course_supervised_baselines.csv"))}
    if sum(g["n"] for g in groups) != 63 or len(observed) != 63:
        raise ValueError("The provincial reporting universe must contain 63 rows")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--engine", choices=["portable", "artifact"], default="portable")
    parser.add_argument("--data-only", type=Path, help="Write evidence JSON without building the deck")
    parser.add_argument("--render-dir", type=Path, help="Optional folder for PNG previews")
    args = parser.parse_args()
    data = build_evidence()
    if args.data_only:
        args.data_only.parent.mkdir(parents=True, exist_ok=True)
        args.data_only.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        print(f"Evidence: {args.data_only}")
        return
    if args.engine == "portable":
        from slides_portable import export_slides
        if args.render_dir:
            raise SystemExit("--render-dir requires --engine artifact; the portable build exports the reviewed snapshot.")
        export_slides(data, args.output)
        print(f"Saved {SLIDE_COUNT} slides to {args.output}")
        return
    node = os.environ.get("ARTIFACT_NODE") or os.environ.get("CODEX_PRIMARY_RUNTIME_NODE") or shutil.which("node")
    if not node:
        raise SystemExit("Node.js is required to build PPTX; existing slides remain unchanged.")
    with tempfile.TemporaryDirectory(prefix="sting-papi-slides-") as temp:
        data_path = Path(temp) / "evidence.json"
        candidate_path = Path(temp) / "slides.pptx"
        data_path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        cmd = [node, str(Path(__file__).with_suffix(".mjs")), "--data", str(data_path), "--output", str(candidate_path)]
        if args.render_dir:
            cmd += ["--render-dir", str(args.render_dir.resolve())]
        subprocess.run(cmd, cwd=ROOT, check=True)
        from slides_chart_workbooks import embed_chart_workbooks
        charts = embed_chart_workbooks(candidate_path)
        if len(charts) != 2:
            raise ValueError(f"Expected two editable charts, found {len(charts)}")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(candidate_path, args.output)
        print(f"Saved {SLIDE_COUNT} slides with {len(charts)} embedded chart workbooks to {args.output}")


if __name__ == "__main__":
    # Keep Vietnamese diagnostics readable when Windows redirects CLI output.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
