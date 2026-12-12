"""Kiểm chứng độ nhạy STING trên từng tỉnh, độc lập với bảng tổng hợp."""
import json

import numpy as np
import pandas as pd
import pytest

from scripts.analysis import sting_2d_deep_dive as study


@pytest.fixture(scope="module")
def experiment():
    panel = pd.read_csv(study.PANEL_CSV)
    cfg = json.loads(study.CONFIG_JSON.read_bytes())
    _, context = study.run_grid_shift_sensitivity(panel, cfg)
    return panel, cfg, context, study.province_stability(panel, cfg, context)


def test_per_province_matches_reference_and_all_phase_totals(experiment):
    _, _, _, table = experiment
    saved = pd.read_csv(study.RESULTS / "sting_stability_2024.csv")
    pd.testing.assert_frame_equal(table, saved, check_dtype=False)
    reference = pd.read_csv(study.RESULTS / "papi_observed_grid_2024.csv").set_index("province_code")
    assert len(table) == table.province_code.nunique() == 63
    ref = reference.loc[table.province_code]
    pd.testing.assert_series_equal(
        table.reference_cluster, ref.cluster.reset_index(drop=True).astype("Int64"), check_names=False
    )
    missing = table.reference_cluster.isna()
    assert set(table.loc[missing, "province_vi"]) == {"Vĩnh Phúc", "Tiền Giang"}
    assert table.loc[missing, "phases_inside":].isna().all().all()
    scored = table.loc[~missing]
    phases = scored.filter(regex="^phase_")
    assert phases.shape == (61, 16) and phases.isin([0, 1]).all().all()
    assert phases.sum(axis=1).eq(scored.phases_inside).all()
    baseline = scored.reference_cluster.ge(0)
    assert phases["phase_0.00_0.00"].eq(baseline).all()
    summary = pd.read_csv(study.OUT_SUMMARY_CSV)
    for row in summary[summary.section.eq("grid_shift_2d")].itertuples():
        column = "phase_" + row.subgroup.removeprefix("shift=(").rstrip(")").replace(",", "_")
        assert np.isclose(phases[column].mean(), row.metric_2)
        assert np.isclose(phases[column].eq(baseline).mean(), row.metric_4)
    assert scored.phases_inside.value_counts().loc[[16, 0]].tolist() == [41, 8]
    assert scored.loc[baseline.ne(scored.inside_without_history), "province_vi"].tolist() == ["Đồng Nai"]


def test_refit_uses_only_other_provinces_before_2024(experiment, monkeypatch):
    panel, cfg, context, table = experiment
    codes = panel.loc[panel.year.eq(2024)].dropna(subset=cfg["features"]).province_code
    expected = iter(codes)
    original_fit = study.StandardScaler.fit

    def check_fit(self, frame, *args, **kwargs):
        code = next(expected)
        other = panel.loc[(panel.year <= 2023) & panel.province_code.ne(code), cfg["features"]].dropna()
        pd.testing.assert_frame_equal(frame, other)
        return original_fit(self, frame, *args, **kwargs)

    monkeypatch.setattr(study.StandardScaler, "fit", check_fit)
    pd.testing.assert_frame_equal(study.province_stability(panel, cfg, context), table)
    assert next(expected, None) is None


def test_rejects_duplicate_province_year(experiment):
    panel, cfg, context, _ = experiment
    duplicate = pd.concat([panel, panel.iloc[:1]], ignore_index=True)
    with pytest.raises(ValueError, match="tỉnh–năm"):
        study.province_stability(duplicate, cfg, context)

def test_notebook_transition_and_cluster_statistics():
    data = pd.read_csv(study.RESULTS / "predict_all_years.csv")
    history = data[data.year.lt(2024)]
    groups = history.groupby("pred_cluster")
    assert groups.province_code.nunique().to_dict() == {-1: 56, 0: 5, 1: 12, 2: 63}
    assert groups.size().to_dict() == {-1: 158, 0: 5, 1: 16, 2: 629}
    paired = data[data.year.eq(2023)].merge(
        data[data.year.eq(2024)], on="province_code", suffixes=("_23", "_24"), validate="1:1"
    )
    assert len(paired) == 59
    assert paired.groupby(["pred_cluster_23", "pred_cluster_24"]).size().to_dict() == {
        (2, 2): 43, (2, -1): 7, (-1, 2): 5, (-1, -1): 4,
    }
    left = paired[paired.pred_cluster_23.eq(2) & paired.pred_cluster_24.eq(-1)]
    assert ((left.sd_4_2_24 > left.sd_4_2_23) & (left.sd_6_1_24 > left.sd_6_1_23)).sum() == 4
    notebook = json.loads((study.ROOT / "notebooks/Nhom15_STING_PAPI.ipynb").read_bytes())
    tables = [
        "".join(out.get("data", {}).get("text/markdown", []))
        for cell in notebook["cells"] for out in cell.get("outputs", [])
    ]
    for header, label, expected in (
        ("Tỉnh khác nhau", "Cụm 2", ["52", "629", "63", "13", "2023"]),
        ("Trung vị Δ4.2", "Cụm 2 → Ngoài vùng dày", ["7", "+0.120", "+0.051", "4", "0"]),
        ("Luôn trong", "Trong vùng dày", ["41", "7", "0"]),
        ("Luôn trong", "Ngoài vùng dày", ["0", "5", "8"]),
    ):
        table = next(t for t in tables if t.startswith("|") and header in t)
        rows = [[part.strip() for part in line.strip("|").split("|")] for line in table.splitlines()[2:]]
        assert next(row[1:1 + len(expected)] for row in rows if row[0] == label) == expected
