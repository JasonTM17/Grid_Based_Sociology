"""Kiểm thử tính đúng đắn, bất biến và chống rò rỉ cho phân tích chuyên sâu STING 2D."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.analysis import dashboard_data as dd  # noqa: E402
from scripts.analysis import sting_2d_deep_dive as s2d  # noqa: E402
from scripts.analysis.academic_rigor_experiments import weighted_conformal_quantile  # noqa: E402
from scripts.supervised.regression_deep_analysis import conformal_quantile  # noqa: E402

pytestmark = pytest.mark.slow


def test_conformal_includes_test_mass_at_infinity_for_too_few_scores():
    scores = np.array([1.0, 2.0, 3.0])
    assert conformal_quantile(scores, 0.10) == np.inf
    assert s2d._conformal_quantile(scores, 0.10) == np.inf
    assert weighted_conformal_quantile(scores, np.ones_like(scores), 0.10) == np.inf


def _load_panel_and_cfg():
    panel = pd.read_csv(ROOT / "data" / "processed" / "papi_panel_63_2011_2024.csv")
    cfg = s2d._unwrap_cfg(json.loads((ROOT / "models" / "predict_config.json").read_text(encoding="utf-8")))
    return panel, cfg


def test_grid_shift_zero_phase_reproduces_frozen_baseline_exactly():
    panel, cfg = _load_panel_and_cfg()
    df_shift, _ = s2d.run_grid_shift_sensitivity(panel, cfg)
    base = df_shift.loc[df_shift["subgroup"] == "shift=(0.00,0.00)"].iloc[0]
    assert int(base["k_or_dense"]) == 3
    assert np.isclose(float(base["metric_1"]), 1.0, atol=1e-12)
    assert np.isclose(float(base["metric_4"]), 1.0, atol=1e-12)
    assert np.isclose(float(base["metric_2"]), 48.0 / 61.0, atol=1e-9)


def test_grid_shift_all_16_phases_finite_and_bounded():
    panel, cfg = _load_panel_and_cfg()
    df_shift, _ = s2d.run_grid_shift_sensitivity(panel, cfg)
    phases = df_shift.loc[df_shift["section"] == "grid_shift_2d"]
    assert len(phases) == 16
    assert {"shift=(0.00,0.25)", "shift=(0.25,0.00)"} <= set(phases["subgroup"])
    summary = df_shift.loc[df_shift["section"] == "grid_shift_summary"].iloc[0]
    assert int(summary["n_eval"]) == 15
    assert "{0.00,0.25,0.50,0.75}^2" in summary["param_or_model"]
    assert (phases["k_or_dense"] >= 1).all()
    assert phases["metric_1"].between(-1.0, 1.0).all()
    assert phases["metric_2"].between(0.0, 1.0).all()
    assert phases["metric_3"].between(0.0, 1.0).all()
    assert phases["metric_4"].between(0.0, 1.0).all()


def test_connectivity_8dir_merges_or_keeps_clusters_without_changing_noise():
    panel, cfg = _load_panel_and_cfg()
    _, gctx = s2d.run_grid_shift_sensitivity(panel, cfg)
    df_conn = s2d.run_connectivity_and_mc_sweep(gctx["X_tr"], gctx["X_ho"], gctx["base_tr"], cfg)
    assert len(df_conn) == 12
    for mc in (3, 4, 5, 6, 7, 8):
        sub = df_conn.loc[df_conn["subgroup"] == f"mc={mc}"]
        c1 = sub.loc[sub["param_or_model"].str.contains("conn=1")].iloc[0]
        c2 = sub.loc[sub["param_or_model"].str.contains("conn=2")].iloc[0]
        assert int(c2["k_or_dense"]) <= int(c1["k_or_dense"])
        assert np.isclose(float(c1["metric_3"]), float(c2["metric_3"]), atol=1e-12)
        assert np.isclose(float(c1["metric_2"]), float(c2["metric_2"]), atol=1e-12)
    mc5_c1 = df_conn.loc[df_conn["param_or_model"].str.startswith("mc=5, conn=1")].iloc[0]
    mc5_c2 = df_conn.loc[df_conn["param_or_model"].str.startswith("mc=5, conn=2")].iloc[0]
    assert int(mc5_c1["k_or_dense"]) == 3
    assert int(mc5_c2["k_or_dense"]) == 1


def test_joint_2d_conformal_zero_leakage_and_sd_4_2_ablation():
    panel, cfg = _load_panel_and_cfg()
    _, gctx = s2d.run_grid_shift_sensitivity(panel, cfg)
    df_rc, _ = s2d.run_joint_2d_regression_and_conformal(panel, gctx["base_ho"])

    reg = df_rc.loc[df_rc["section"] == "sd_4_2_regression_deep"]
    assert len(reg) == 13
    r2_main = float(reg.loc[reg["param_or_model"].str.startswith("Ridge (alpha=1.0"), "metric_1"].iloc[0])
    r2_abl = float(reg.loc[reg["param_or_model"].str.startswith("Ablation Ridge"), "metric_1"].iloc[0])
    assert r2_abl < r2_main

    conf = df_rc.loc[df_rc["section"] == "joint_2d_conformal_90"]
    assert len(conf) == 4
    # n_cal chỉ gồm OOF <= 2022 (target <= 2023), tuyệt đối < tổng 738 cặp
    assert (conf["k_or_dense"] < 738).all()
    assert (conf["metric_2"] > 0.0).all() and np.isfinite(conf["metric_2"]).all()
    assert conf["metric_1"].between(0.0, 1.0).all()
    bonf_area = float(conf.loc[conf["param_or_model"].str.startswith("Bonferroni"), "metric_2"].iloc[0])
    mah_area = float(conf.loc[conf["param_or_model"].str.startswith("Mahalanobis"), "metric_2"].iloc[0])
    assert mah_area < bonf_area


def test_trajectories_2d_has_all_63_provinces_and_valid_quadrants():
    panel, cfg = _load_panel_and_cfg()
    _, gctx = s2d.run_grid_shift_sensitivity(panel, cfg)
    traj_df, quad_sum = s2d.run_trajectories_2d(panel, gctx["scaler"], gctx["base_sting"], cfg)
    assert len(traj_df) == 63
    assert traj_df["province_code"].nunique() == 63
    assert int(quad_sum["n_eval"].sum()) == 63
    assert np.isfinite(traj_df["path_length_2d"]).all()
    assert (traj_df["path_length_2d"] > 0.0).all()
    groups = traj_df.set_index("province_vi")["group_2024"]
    assert groups.loc[["Lạng Sơn", "Quảng Ninh", "Hà Nội", "Vĩnh Phúc"]].tolist() == [
        "Trong vùng dày (Cụm 2)",
        "Ngoài vùng dày phía điểm cao",
        "Ngoài vùng dày, 6.1 thấp",
        "Thiếu dữ liệu 2024",
    ]
    assert groups.value_counts().sort_values().tolist() == [2, 5, 8, 48]


def test_sting_2d_deep_artifacts_exist_and_loader_matches():
    for rel in (
        "results/sting_2d_deep_dive.csv",
        "results/sting_2d_trajectories_63.csv",
        "results/sting_2d_deep_dive.md",
        "results/figs/sting_2d_deep_dive.png",
    ):
        p = ROOT / rel
        assert p.is_file() and p.stat().st_size > 0, f"Thiếu hoặc rỗng: {rel}"

    loaded = dd.load_sting_2d_deep_assets(ROOT)
    assert loaded is not None
    assert len(loaded["trajectories"]) == 63
    assert loaded["trajectories"]["group_2024"].value_counts().sort_values().tolist() == [2, 5, 8, 48]
    assert {"grid_shift_2d", "connectivity_mc_sweep", "sd_4_2_regression_deep", "joint_2d_conformal_90"} <= set(
        loaded["summary"]["section"]
    )
