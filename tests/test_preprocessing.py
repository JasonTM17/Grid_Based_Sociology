"""Kiểm thử toàn diện cho module tiền xử lý src/preprocessing.py."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts.data import build_external_master
from preprocessing import (
    ALLOWLIST_FEATURES,
    DEFAULT_CUTOFF_YEAR,
    PREPROCESSING_PIPELINE,
    STING_FEATURES,
    analyze_missingness,
    check_external_integration,
    count_range_violations,
    feature_selection_summary,
    flag_outliers_zscore,
    load_crosswalk,
    lookup_code,
    norm_name,
    parse_new,
    parse_old,
    run_preprocessing_pipeline,
    run_sting_preprocessing_experiments,
    scale_audit,
    score_columns,
    step_check_consistency,
    step_clean_codes_and_zeros,
    step_deduplicate,
    step_flag_outliers,
    step_integrate_panel,
    step_select_and_scale,
    to_float,
)

ROOT = Path(__file__).resolve().parents[1]
CROSSWALK_PATH = (
    ROOT / "data" / "raw" / "mendeley" / "Replication_package" / "data" / "province_crosswalk_63.csv"
)


@pytest.mark.parametrize("column,value", [("province_code", "1.9"), ("year", "2024.5"), ("year", "")])
def test_external_source_rejects_invalid_join_keys(tmp_path, monkeypatch, column, value):
    row = {"province_code": "1.0", "year": "2024", "papi_province_code": "1", "pci_weighted_score": 61.2}
    source = tmp_path / "pci.csv"
    pd.DataFrame([dict(row, **{column: value})]).to_csv(source, index=False)
    monkeypatch.setitem(build_external_master.SOURCES, "pci", source)

    with pytest.raises(SystemExit, match=f"pci.*{column}"):
        build_external_master.load_source("pci")


def test_external_source_accepts_integer_keys_written_as_decimal(tmp_path, monkeypatch):
    source = tmp_path / "pci.csv"
    source.write_text("province_code,year,papi_province_code,pci_weighted_score\n1.0,2024.0,1,61.2\n", encoding="utf-8")
    monkeypatch.setitem(build_external_master.SOURCES, "pci", source)

    actual = build_external_master.load_source("pci")
    assert actual.loc[0, ["province_code", "year"]].tolist() == [1, 2024]
    assert all(pd.api.types.is_integer_dtype(actual[key]) for key in build_external_master.KEYS)


def test_external_source_rejects_extra_csv_fields_instead_of_inventing_an_index(tmp_path, monkeypatch):
    source = tmp_path / "pci.csv"
    source.write_text("province_code,year,papi_province_code,pci_weighted_score\n999,1,2024,1,61.2\n", encoding="utf-8")
    monkeypatch.setitem(build_external_master.SOURCES, "pci", source)

    with pytest.raises(SystemExit, match="pci.*bản ghi 2"):
        build_external_master.load_source("pci")


def _sample_metadata() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "cot": "sd_4_2",
                "thang_2011_2020": "0.25-2.5 điểm",
                "thang_2021_2024": "0.25-2.5 điểm",
                "nam_doi_thang": np.nan,
                "nam_bat_dau": 2011,
                "nam_ket_thuc": 2024,
            },
            {
                "cot": "sd_6_1",
                "thang_2011_2020": "0.25-2.5 điểm",
                "thang_2021_2024": "0.25-2.5 điểm",
                "nam_doi_thang": np.nan,
                "nam_bat_dau": 2011,
                "nam_ket_thuc": 2024,
            },
            {
                "cot": "d7",
                "thang_2011_2020": "1-10 điểm",
                "thang_2021_2024": "1-10 điểm",
                "nam_doi_thang": np.nan,
                "nam_bat_dau": 2018,
                "nam_ket_thuc": 2024,
            },
        ]
    )


def _sample_ctx(raw_df: pd.DataFrame) -> dict:
    ascii_to_code, code_to_province = load_crosswalk(CROSSWALK_PATH)
    codes = raw_df["province_code"].dropna().astype(int).unique() if "province_code" in raw_df else [1, 2]
    return {
        "root": ROOT,
        "raw": raw_df,
        "crosswalk_maps": (ascii_to_code, code_to_province),
        "crosswalk_codes": codes,
        "metadata": _sample_metadata(),
        "score_cols": score_columns(raw_df),
        "features": list(STING_FEATURES),
        "cutoff_year": 2023,
        "z_threshold": 3.0,
        "log": [],
    }


def test_real_pipeline_matches_locked_panel_and_scaler():
    state = run_preprocessing_pipeline(ROOT)
    assert [name for name, _ in PREPROCESSING_PIPELINE] == [
        "Deduplication",
        "Missing & Zero Convention",
        "Consistency & Scale Audit",
        "Outlier Flagging",
        "Integration & Ordering",
        "Feature Selection & Scaling",
    ]
    assert len(state["log"]) == 6
    ref = pd.read_csv(ROOT / "data" / "processed" / "papi_panel_63_2011_2024.csv")
    pd.testing.assert_frame_equal(
        state["panel"],
        ref.sort_values(["province_code", "year"]).reset_index(drop=True),
        check_dtype=False,
        check_exact=False,
        rtol=1e-12,
        atol=1e-12,
    )
    assert state["dedup_stats"] == {"exact_duplicates": 0, "key_duplicates": 0, "rows": 882}
    assert state["missing_summary"]["total_zeros"] == 109
    assert state["missing_summary"]["total_missing"] == 4649
    assert state["missing_summary"]["structural_missing"] == 4284
    assert state["missing_summary"]["in_window_missing"] == 365
    assert state["missing_summary"]["in_window_rows"] == 13
    assert state["consistency_stats"] == {
        "code_mismatch": 0,
        "range_violations": 0,
        "scale_flagged_count": 23,
    }
    assert state["outlier_stats"]["panel_cells"] == 122
    assert state["outlier_stats"]["train_feature_rows"] == 7
    assert state["X_train"].shape == (808, 2)
    assert state["X_holdout"].shape == (61, 2)

    scaler_json = json.loads((ROOT / "models" / "sting_predict_scaler.json").read_text(encoding="utf-8"))
    np.testing.assert_allclose(state["scaler"].mean_, scaler_json["mean"], atol=1e-12)
    np.testing.assert_allclose(state["scaler"].scale_, scaler_json["scale"], atol=1e-12)


def test_helpers_norm_lookup_and_score_columns():
    assert norm_name("Ba Ria - Vung Tau") == "bariavungtau"
    assert np.isnan(to_float("  "))
    assert to_float("1,25") == 125.0
    assert to_float("1.5") == 1.5
    ascii_to_code, _ = load_crosswalk(CROSSWALK_PATH)
    assert lookup_code("TT-Hue", ascii_to_code) == lookup_code("Thua Thien Hue", ascii_to_code)
    assert np.isnan(lookup_code(None, ascii_to_code))
    df = pd.DataFrame(columns=["year", "sd_6_1", "d2", "sd_1_3", "d1"])
    assert score_columns(df) == ["d1", "d2", "sd_1_3", "sd_6_1"]


def test_step_deduplicate_drops_exact_and_rejects_key_collision_or_unknown_province():
    ascii_to_code, _ = load_crosswalk(CROSSWALK_PATH)
    ha_noi_code = ascii_to_code["hanoi"]
    raw_exact = pd.DataFrame(
        [
            {"province_ascii": "Ha Noi", "year": 2022, "sd_4_2": 1.8, "sd_6_1": 1.9},
            {"province_ascii": "Ha Noi", "year": 2022, "sd_4_2": 1.8, "sd_6_1": 1.9},
        ]
    )
    ctx = step_deduplicate(_sample_ctx(raw_exact))
    assert ctx["dedup_stats"]["exact_duplicates"] == 1
    assert len(ctx["clean"]) == 1
    assert int(ctx["clean"].iloc[0]["province_code"]) == ha_noi_code

    raw_conflict = pd.DataFrame(
        [
            {"province_ascii": "Ha Noi", "year": 2022, "sd_4_2": 1.8, "sd_6_1": 1.9},
            {"province_ascii": "Ha Noi", "year": 2022, "sd_4_2": 1.5, "sd_6_1": 1.9},
        ]
    )
    with pytest.raises(ValueError, match="trùng khóa"):
        step_deduplicate(_sample_ctx(raw_conflict))

    raw_unknown = pd.DataFrame(
        [{"province_ascii": "Tinh Khong Ton Tai", "year": 2022, "sd_4_2": 1.8, "sd_6_1": 1.9}]
    )
    with pytest.raises(ValueError, match="map được"):
        step_deduplicate(_sample_ctx(raw_unknown))


def test_step_clean_codes_and_zeros_preserves_nan_and_splits_structural_missing():
    raw = pd.DataFrame(
        [
            {"province_code": 1, "province_ascii": "Ha Noi", "year": 2015, "sd_4_2": 0.0, "sd_6_1": 1.8, "d7": np.nan},
            {"province_code": 2, "province_ascii": "Ha Giang", "year": 2020, "sd_4_2": 1.7, "sd_6_1": np.nan, "d7": 7.1},
        ]
    )
    ctx = step_deduplicate(_sample_ctx(raw))
    ctx = step_clean_codes_and_zeros(ctx)
    assert pd.isna(ctx["clean"].iloc[0]["sd_4_2"])
    assert pd.isna(ctx["clean"].iloc[1]["sd_6_1"])
    miss = ctx["missing_summary"]
    assert miss["total_zeros"] == 1
    assert miss["structural_missing"] == 1  # d7 ở 2015 ngoài cửa sổ 2018–2024
    assert miss["in_window_missing"] == 2  # sd_4_2 ở 2015 và sd_6_1 ở 2020
    assert miss["in_window_rows"] == 2

    empty_df = pd.DataFrame(columns=["province_code", "year", "sd_4_2"])
    assert analyze_missingness(empty_df, _sample_metadata(), ["sd_4_2"])["total_missing"] == 0


def test_step_check_consistency_detects_crosswalk_range_and_scale_audit_violations():
    base = pd.DataFrame(
        [
            {"province_code": 1, "province_ascii": "Ha Noi", "year": 2020, "sd_4_2": 1.8, "sd_6_1": 1.9},
            {"province_code": 2, "province_ascii": "Ha Giang", "year": 2020, "sd_4_2": 1.7, "sd_6_1": 1.8},
        ]
    )
    ctx = step_clean_codes_and_zeros(step_deduplicate(_sample_ctx(base)))
    ctx["crosswalk_codes"] = np.array([1, 999])
    with pytest.raises(ValueError, match="nhất quán"):
        step_check_consistency(ctx)

    bad_range = base.copy()
    bad_range.loc[0, "sd_4_2"] = 9.5  # vượt thang 0.25-2.5
    assert count_range_violations(bad_range, _sample_metadata()) == 1
    ctx_range = step_clean_codes_and_zeros(step_deduplicate(_sample_ctx(bad_range)))
    with pytest.raises(ValueError, match="nhất quán"):
        step_check_consistency(ctx_range)

    jump_rows = [
        {"province_code": 1, "province_ascii": "Ha Noi", "year": yr, "sd_4_2": 1.0 if yr < 2021 else 2.2, "sd_6_1": 1.9}
        for yr in range(2017, 2023)
    ]
    jump_df = pd.DataFrame(jump_rows)
    assert scale_audit(jump_df)[0][0] == "sd_4_2"
    ctx_jump = step_clean_codes_and_zeros(step_deduplicate(_sample_ctx(jump_df)))
    with pytest.raises(ValueError, match="nhảy thang"):
        step_check_consistency(ctx_jump)


def test_holdout_scale_jump_is_reported_without_changing_training_eligibility():
    raw = pd.DataFrame({
        "province_code": 1,
        "province_ascii": "Ha Noi",
        "year": range(2018, 2025),
        "sd_4_2": [1.8] * 6 + [2.4],
        "sd_6_1": 1.9,
    })
    ctx = step_clean_codes_and_zeros(step_deduplicate(_sample_ctx(raw)))
    checked = step_check_consistency(ctx)
    assert ("sd_4_2", 0.6, 2024) in checked["scale_flags"]
    assert "sd_4_2" in checked["flagged_names"]
    assert "sd_4_2" not in checked["training_flagged_names"]
    summary, _ = feature_selection_summary(raw, score_columns(raw), STING_FEATURES)
    assert not summary["Bị cờ scale_audit"].any()


def test_step_flag_outliers_preserves_rows_and_handles_constant_columns():
    df = pd.DataFrame({"x": [1.0] * 20 + [100.0], "const": [2.0] * 21})
    mask = flag_outliers_zscore(df, ["x", "const"], z_threshold=3.0)
    assert bool(mask["x"].iloc[-1])
    assert not mask["const"].any()

    rows = [
        {"province_code": i, "province_ascii": "Ha Noi", "year": 2020, "sd_4_2": 1.8 if i < 20 else 2.5, "sd_6_1": 1.9}
        for i in range(1, 21)
    ]
    ctx = _sample_ctx(pd.DataFrame(rows))
    ctx["clean"] = ctx["raw"].copy()
    ctx = step_flag_outliers(ctx)
    assert len(ctx["clean"]) == 20  # không xóa dòng
    assert ctx["outlier_stats"]["train_feature_rows"] == 1


def test_step_select_and_scale_prevents_holdout_leakage_and_handles_empty_holdout():
    rows = []
    for yr in (2021, 2022, 2023, 2024):
        for code in (1, 2, 4):
            rows.append(
                {
                    "province_code": code,
                    "year": yr,
                    "sd_4_2": 1.5 + 0.1 * code + (0.0 if yr <= 2023 else 50.0),
                    "sd_6_1": 1.7 + 0.05 * code,
                }
            )
    ctx_a = _sample_ctx(pd.DataFrame(rows))
    ctx_a["clean"] = ctx_a["raw"].copy()
    ctx_a["code_to_province"] = load_crosswalk(CROSSWALK_PATH)[1]
    ctx_a = step_integrate_panel(ctx_a)
    ctx_a = step_select_and_scale(ctx_a)

    rows_mut = pd.DataFrame(rows)
    rows_mut.loc[rows_mut["year"] == 2024, "sd_4_2"] = 9999.0
    ctx_b = _sample_ctx(rows_mut)
    ctx_b["clean"] = ctx_b["raw"].copy()
    ctx_b["code_to_province"] = load_crosswalk(CROSSWALK_PATH)[1]
    ctx_b = step_integrate_panel(ctx_b)
    ctx_b = step_select_and_scale(ctx_b)

    np.testing.assert_allclose(ctx_a["scaler"].mean_, ctx_b["scaler"].mean_)
    np.testing.assert_allclose(ctx_a["scaler"].scale_, ctx_b["scaler"].scale_)
    np.testing.assert_allclose(ctx_a["X_train"], ctx_b["X_train"])

    ctx_no_holdout = _sample_ctx(pd.DataFrame(rows)[lambda d: d["year"] <= 2023])
    ctx_no_holdout["clean"] = ctx_no_holdout["raw"].copy()
    ctx_no_holdout["code_to_province"] = load_crosswalk(CROSSWALK_PATH)[1]
    ctx_no_holdout = step_integrate_panel(ctx_no_holdout)
    ctx_no_holdout = step_select_and_scale(ctx_no_holdout)
    assert ctx_no_holdout["X_holdout"].shape == (0, 2)


def test_feature_selection_experiments_and_external_integration_on_real_panel():
    panel = pd.read_csv(ROOT / "data" / "processed" / "papi_panel_63_2011_2024.csv")
    fs_summary, corr = feature_selection_summary(panel, score_columns(panel), ALLOWLIST_FEATURES, DEFAULT_CUTOFF_YEAR)
    assert len(fs_summary) == 8
    assert not fs_summary["Bị cờ scale_audit"].any()
    assert corr.shape == (8, 8)

    exp_df, arts = run_sting_preprocessing_experiments(panel)
    assert len(exp_df) == 6
    assert int(exp_df.iloc[0]["Số dòng"]) == 808
    assert int(exp_df.iloc[1]["Số dòng"]) == 801
    assert int(exp_df.iloc[2]["Số dòng"]) == 819
    assert set(arts) == {"standard", "trimmed", "imputed", "raw", "minmax", "quantile"}

    ext = check_external_integration(panel, ROOT / "data" / "processed" / "external_master_63_2011_2024.csv")
    assert ext["shape"] == (882, 59)
    assert ext["cardinality"] == "one_to_one"
    assert ext["same_keys"]
    assert ext["cells_over_tolerance"] == 0


def test_preprocessing_validation_guards_and_edge_cases(tmp_path):
    """Phủ các nhánh guard ngoại lệ và tích hợp biên của src/preprocessing.py."""
    assert pd.isna(to_float(""))
    assert pd.isna(to_float("không phải số"))

    with pytest.raises(FileNotFoundError):
        load_crosswalk(tmp_path / "missing_crosswalk.csv")
    with pytest.raises(FileNotFoundError):
        parse_old(2015, tmp_path / "missing.xlsx", [])
    with pytest.raises(FileNotFoundError):
        parse_new(2022, tmp_path / "missing.xlsx", [])

    empty = pd.DataFrame(columns=["province_code", "year", "sd_4_2", "sd_6_1"])
    assert count_range_violations(empty, _sample_metadata()) == 0
    assert scale_audit(pd.DataFrame({"sd_4_2": [1.5, 2.0]})) == []
    assert scale_audit(
        pd.DataFrame({"year": [2020, 2021], "sd_4_2": [1.5, 2.0]}),
        min_years=5,
    ) == []
    assert flag_outliers_zscore(empty, []).empty

    miss_no_win = analyze_missingness(
        pd.DataFrame([{"province_code": 1, "year": 2020, "sd_4_2": np.nan, "sd_6_1": 1.8}]),
        pd.DataFrame(columns=["cot", "nam_bat_dau", "nam_ket_thuc"]),
        ["sd_4_2", "sd_6_1"],
    )
    assert miss_no_win["in_window_missing"] == miss_no_win["total_missing"] == 1

    with pytest.raises(ValueError, match="rỗng"):
        step_deduplicate(_sample_ctx(empty))

    _, code_map = load_crosswalk(CROSSWALK_PATH)
    bad_int_ctx = _sample_ctx(pd.DataFrame([{"province_code": 9999, "year": 2022, "sd_4_2": 1.8, "sd_6_1": 1.9}]))
    bad_int_ctx["clean"] = bad_int_ctx["raw"].copy()
    bad_int_ctx["code_to_province"] = code_map
    with pytest.raises(ValueError, match="mã tỉnh"):
        step_integrate_panel(bad_int_ctx)

    empty_train_ctx = _sample_ctx(pd.DataFrame([{"province_code": 1, "year": 2024, "sd_4_2": 1.8, "sd_6_1": 1.9}]))
    empty_train_ctx["panel"] = empty_train_ctx["raw"].copy()
    empty_train_ctx["cutoff_year"] = 2023
    with pytest.raises(ValueError, match="2023"):
        step_select_and_scale(empty_train_ctx)

    mini_panel = pd.DataFrame(
        [
            {"province_code": 1, "year": 2020, "sd_4_2": 1.0, "sd_6_1": 1.0},
            {"province_code": 2, "year": 2020, "sd_4_2": 2.0, "sd_6_1": 2.0},
        ]
    )
    with pytest.raises(ValueError, match="ngoại lai"):
        run_sting_preprocessing_experiments(mini_panel, z_threshold=0.5)

    # check_external_integration với many_to_one & many_to_many & không có cột số dùng chung
    master_one = pd.DataFrame([{"province_code": 1, "year": 2020, "ext_present": True}])
    m_path = tmp_path / "master.csv"
    master_one.to_csv(m_path, index=False)
    p_dup = pd.DataFrame(
        [
            {"province_code": 1, "year": 2020, "sd_4_2": 1.8},
            {"province_code": 1, "year": 2020, "sd_4_2": 1.9},
        ]
    )
    ext_many = check_external_integration(p_dup, m_path)
    assert ext_many["cardinality"] == "many_to_one"
    assert ext_many["max_shared_diff"] == 0.0 and ext_many["cells_over_tolerance"] == 0

    master_dup = pd.concat([master_one, master_one], ignore_index=True)
    master_dup.to_csv(m_path, index=False)
    assert check_external_integration(p_dup, m_path)["cardinality"] == "many_to_many"


def test_scale_audit_standardized_cohens_d_is_scale_invariant():
    """scale_audit(standardized=True) bất biến khi nhân hệ số thang đo và tách được nhảy chuẩn hóa."""
    rng = np.random.default_rng(17)
    rows = []
    for yr in range(2016, 2021):
        shift = 2.0 if yr >= 2019 else 0.0
        for p in range(1, 21):
            v = rng.normal(loc=5.0 + shift, scale=0.5)
            rows.append({
                "province_code": p,
                "year": yr,
                "sd_4_2": v,
                "sd_6_1": v * 10.0,
            })
    df = pd.DataFrame(rows)
    raw_flags = dict((col, (val, yr)) for col, val, yr in scale_audit(df, threshold=0.25))
    std_flags = dict((col, (val, yr)) for col, val, yr in scale_audit(df, threshold=0.5, standardized=True))

    # Bước nhảy thô khác nhau gấp 10 lần, nhưng Cohen's d phải bằng nhau ở cả hai cột
    assert raw_flags["sd_6_1"][0] > raw_flags["sd_4_2"][0] * 5.0
    assert std_flags["sd_4_2"][1] == std_flags["sd_6_1"][1] == 2019
    assert std_flags["sd_4_2"][0] == pytest.approx(std_flags["sd_6_1"][0], rel=1e-6)


def test_scale_audit_standardized_pooled_ddof1_hand_computed():
    """Cohen's d với ddof=1 & pooled variance theo bậc tự do, khớp giá trị tính tay."""
    # Mỗi năm n=5; sd (ddof=1): 2016-2019 = 0.1, 2020 = 2.0; mean 2020 nhảy +1.
    base = [-0.1, -0.1, 0.0, 0.1, 0.1]
    rows = []
    for yr in range(2016, 2020):
        rows += [{"province_code": p, "year": yr, "sd_4_2": v} for p, v in enumerate(base)]
    rows += [
        {"province_code": p, "year": 2020, "sd_4_2": v}
        for p, v in enumerate([-1.0, -1.0, 1.0, 3.0, 3.0])  # mean 1, sd ddof=1 = 2
    ]
    flags = dict((col, (val, yr)) for col, val, yr in scale_audit(pd.DataFrame(rows), standardized=True))
    # n bằng nhau nên pooled sd = sqrt((0.1^2 + 2.0^2)/2); d = 1 / pooled
    expected = round(1.0 / np.sqrt((0.1**2 + 2.0**2) / 2.0), 3)
    assert flags["sd_4_2"] == (pytest.approx(expected, abs=5e-4), 2020)
    # Hàm chỉ dùng SD năm hiện tại (sai) sẽ cho d = 1/2.0, khác expected.
    assert expected != pytest.approx(0.5)


def test_scale_audit_gap_year_is_not_a_one_year_jump():
    """Thiếu một năm: bước nhảy vắt qua khoảng trống không bị tính là bước nhảy 1 năm."""
    base = [-0.1, -0.1, 0.0, 0.1, 0.1]
    rows = []
    for yr in [2016, 2017, 2018, 2019, 2021]:  # thiếu 2020
        v = 5.0 if yr == 2021 else 0.0
        vals = [v + b for b in base] if yr == 2021 else base
        rows += [{"province_code": p, "year": yr, "sd_4_2": x} for p, x in enumerate(vals)]
    gapped = scale_audit(pd.DataFrame(rows), threshold=0.25)
    assert gapped == []
    # Chứng minh cùng dải giá trị nhưng liền năm thì bị cờ (không phải min_years che).
    rows_cont = [dict(r) for r in rows]
    for r in rows_cont:
        if r["year"] == 2021:
            r["year"] = 2020
    continuous = scale_audit(pd.DataFrame(rows_cont), threshold=0.25)
    assert continuous and continuous[0][0] == "sd_4_2" and continuous[0][2] == 2020

