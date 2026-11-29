"""Build reports/Nhom15_BaoCao_STING_PAPI.docx — báo cáo đồ án thống nhất (tiếng Việt, 7 chương).

Định dạng chuẩn học phần: bìa có logo và khung, trang riêng cho nhóm thực hiện,
mục lục và các danh mục tự động (cập nhật bằng scripts/deliverables/update_report_fields.py).
Thông số và nguồn mẫu được ghi trong reports/report_format_notes.md.

Cách dùng: python scripts/deliverables/build_report.py
"""

import ast
import csv
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor, Twips
from lxml import etree as ET
from sklearn.metrics import accuracy_score, adjusted_rand_score, f1_score, silhouette_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.analysis.stakeholder_summary import build_stakeholder_tables  # noqa: E402
from scripts.deliverables.report_style import apply_reference_style  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

FIGS = ROOT / "results" / "figs"
OUT = ROOT / "reports" / "Nhom15_BaoCao_STING_PAPI.docx"


def _read_results_csv(name):
    with open(ROOT / "results" / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


SUP_ROWS = _read_results_csv("supervised_metrics.csv")
CLUSTER_METRICS = _read_results_csv("metrics.csv")
ROBUSTNESS = _read_results_csv("robustness.csv")
PREPROC_AUDIT = _read_results_csv("preprocessing_audit.csv")
COURSE_SUP_ROWS = _read_results_csv("course_supervised_baselines.csv")
PREPROC_SENS_ROWS = _read_results_csv("preprocessing_sensitivity.csv")
REG_DEEP_ROWS = _read_results_csv("regression_deep_analysis.csv")
REG_CONF_ROWS = _read_results_csv("regression_conformal_2024.csv")
HIGH_DIM_ROWS = _read_results_csv("high_dim_sting.csv")
PANEL_INF_ROWS = _read_results_csv("panel_inference.csv")
RIGOR_NCV_ROWS = _read_results_csv("rigor_nested_cv.csv")
RIGOR_CAL_ROWS = _read_results_csv("rigor_classification_calibration.csv")
RIGOR_REG_ROWS = _read_results_csv("rigor_regression_inference_conformal.csv")
RIGOR_UNSUP_ROWS = _read_results_csv("rigor_unsupervised_baselines.csv")
RIGOR_BENCH_ROWS = _read_results_csv("rigor_regime_and_sting_bench.csv")
CLF_LBL_ROWS = _read_results_csv("classifier_label_baselines.csv")
FW_RANK_ROWS = _read_results_csv("future_work_rank.csv")
FW_BACKTEST_ROWS = _read_results_csv("future_work_backtest.csv")
FW_SPATIAL_ROWS = _read_results_csv("future_work_spatial.csv")
FW_TRAJ_ROWS = _read_results_csv("future_work_trajectory.csv")
STING_2D_ROWS = _read_results_csv("sting_2d_deep_dive.csv")
STING_2D_TRAJ_ROWS = _read_results_csv("sting_2d_trajectories_63.csv")


def _panel_inf_summary():
    by_id = {row["hypothesis_id"]: row for row in PANEL_INF_ROWS}
    keys = (
        "2d_pci",
        "2d_grdp",
        "2d_poverty",
        "hd8_q7_pci",
        "hd8_q7_grdp",
        "hd8_q7_poverty",
        "hd8_wy_pci",
        "clq4_pci",
    )
    rows = []
    for k in keys:
        r = by_id[k]
        p_raw = float(r["naive_mwu_raw_p"])
        p_cr1 = float(r["p_cr1_yrfe"])
        p_tw = float(r["p_cr1_twfe"])
        holm = (r["holm_p_family"] or "").strip()
        holm_g = (r.get("holm_p_global") or "").strip()
        def _holm_cell(raw: str) -> str:
            if raw == "" or raw.lower() == "nan":
                return "—"
            val = float(raw)
            text = f"{val:.4f}" if val >= 1e-4 else f"{val:.2e}"
            return text.replace(".", ",")
        rows.append([
            f"{r['branch']} · {r['outcome']}",
            f"{r['n_obs']} ({r['g_provinces']})",
            (f"{p_raw:.2e}" if p_raw < 1e-4 else f"{p_raw:.4f}").replace(".", ","),
            f"{float(r['beta_yrfe']):+.3f}".replace(".", ","),
            (f"{p_cr1:.2e}" if p_cr1 < 1e-4 else f"{p_cr1:.4f}").replace(".", ","),
            (f"{p_tw:.2e}" if p_tw < 1e-4 else f"{p_tw:.4f}").replace(".", ","),
            _holm_cell(holm),
            _holm_cell(holm_g),
        ])
    return {"rows": rows, "by_id": by_id}


def _high_dim_summary():
    by_method = {row["method"]: row for row in HIGH_DIM_ROWS}
    methods = (
        "2D Uniform (4.2, 6.1) L=3 f=4 lv=2 mc=5 (chính thức)",
        "8D d1..d8 Uniform L=3 f=2 lv=1 mc=10 (robustness gốc)",
        "8D d1..d8 Quantile L=3 f=2 lv=1 mc=4",
        "8D d1..d8 Quantile mc=5 (time-split -> 2024)",
        "8D Uniform L=3 f=2 lv=1 mc=10 (global 8 sd_*)",
        "8D Quantile L=3 f=2 lv=1 mc=7 (2.2x exp)",
        "8D Quantile within-year z L=3 f=2 lv=1 mc=7",
        "8D Quantile L=3 f=2 lv=1 mc=10 (3.2x exp)",
        "3D Quantile (1.3, 4.2, 6.1) f=2 lv=2 mc=19",
        "CLIQUE Uniform 5D (1.3, 4.1..4.4) tau=0.03",
        "CLIQUE Quantile 4D (4.1..4.3, 6.3) tau=0.05",
    )
    table_rows = []
    for name in methods:
        r = by_method[name]
        sil = (r["silhouette_orig"] or "").strip()
        ho = (r["holdout_2024_cov"] or "").strip()
        pci_p = (r["ext_pci_dm_p"] or "").strip()
        short_label = (
            name.replace(" (chính thức)", "")
            .replace(" (robustness gốc)", " (gốc)")
            .replace(" (global 8 sd_*)", " (8 sd_*)")
            .replace(" (2.2x exp)", "")
            .replace(" (3.2x exp)", "")
            .replace(" (time-split -> 2024)", " (≤23→24)")
        )
        p_txt = "—"
        if pci_p != "":
            pv = float(pci_p)
            p_txt = (f"{pv:.2e}" if pv < 0.0001 else f"{pv:.4f}").replace(".", ",")
        table_rows.append([
            short_label,
            r["n_clusters"],
            _pct(r["noise_ratio"]).replace(".", ","),
            "—" if sil == "" else _f3(sil).replace(".", ","),
            "—" if ho == "" else _pct(ho).replace(".", ","),
            p_txt,
        ])
    return {"rows": table_rows, "by_method": by_method}


def _deep_reg_summary():
    by_section = {}
    table_rows = []
    for row in REG_DEEP_ROWS:
        by_section[(row["section"], row["item"])] = row
        if row["section"].startswith("model_"):
            table_rows.append([
                row["item"],
                _dec(float(row["metric_primary"]), 4),
                _dec(float(row["metric_secondary"]), 4),
                _dec(float(row["holdout_mae"]), 4),
                _dec(float(row["holdout_r2"]), 3),
            ])
    cov90 = sum(1 for r in REG_CONF_ROWS if str(r["covered_conformal_90"]).lower() == "true") / len(REG_CONF_ROWS)
    n_alert = sum(str(r["alert_lo90_below_train_fence"]).lower() == "true" for r in REG_CONF_ROWS)
    n_low = sum(str(r["actual_low61_2024"]).lower() == "true" for r in REG_CONF_ROWS)
    n_hit = sum(
        str(r["alert_lo90_below_train_fence"]).lower() == "true"
        and str(r["actual_low61_2024"]).lower() == "true"
        for r in REG_CONF_ROWS
    )
    return {
        "rows": table_rows,
        "by_section": by_section,
        "cov90": cov90,
        "n_conf": len(REG_CONF_ROWS),
        "n_alert": n_alert,
        "n_low": n_low,
        "n_hit": n_hit,
    }


def _preprocessing_audit_table():
    return [
        [r["stage"], r["test"], r["result"].replace("≠", " ≠ "), r["decision"]]
        for r in PREPROC_AUDIT
    ]


def _preproc_sensitivity_table():
    rows = []
    for r in PREPROC_SENS_ROWS:
        rows.append([
            f"{r['task']} — {r['model']}",
            r["variant"],
            r["n_train_pairs"],
            f"{_f3(r['value_cv'])} ± {_f3(r['cv_std'])}",
            _f3(r["delta_vs_A"]),
            _f3(r["holdout_value"]),
            r["verdict"],
        ])
    return rows


def _course_baselines_table():
    rows = []
    for r in COURSE_SUP_ROWS:
        rows.append([
            r["model"],
            r["metric_cv"],
            _vn(r["value_cv"]),
            _vn(r["holdout_acc"]),
            _vn(r["holdout_macro_f1"]),
        ])
    return rows


def _vn(v):
    """Hiển thị số âm với dấu trừ kiểu typography (U+2212) khớp phần còn lại của báo cáo."""
    return str(v).replace("-", "−")


def _pct(v):
    s = f"{float(v) * 100:.1f}".rstrip("0").rstrip(".")
    return s + "%"


def _f3(v):
    v = (v or "").strip()
    return "n/a" if v == "" else _vn(f"{float(v):.3f}")


PREPROCESSING_AUDIT_TABLE = _preprocessing_audit_table()
PREPROC_SENS_TABLE = _preproc_sensitivity_table()
COURSE_BASELINES_TABLE = _course_baselines_table()


FORECAST = json.loads((ROOT / "results" / "papi_forecast_2024.json").read_text(encoding="utf-8"))
FORECAST_SCORES = {(row["target"], row["method"]): row for row in FORECAST["scores"]}
FORECAST_ZONES = {row["method"]: row for row in FORECAST["grid"]}


def _dec(value, digits=4):
    return _vn(f"{value:.{digits}f}".replace(".", ","))


def _fmt_p_vi(value):
    v = float(value)
    return (f"{v:.2e}" if v < 1e-4 else f"{v:.4f}").replace(".", ",")


def _rigor_summary():
    ncv_reg = {(r["window_label"], r["model"]): r for r in RIGOR_NCV_ROWS if r["section"] == "regression_summary"}
    ncv_clf = {(r["window_label"], r["model"]): r for r in RIGOR_NCV_ROWS if r["section"] == "classification_summary"}
    ncv_sting = [r for r in RIGOR_NCV_ROWS if r["section"] == "sting_inner_sweep"]
    cal_map = {(r["regime"], r["model"], r["calibration"], r["threshold_mode"]): r for r in RIGOR_CAL_ROWS if r["section"] in ("main_metrics", "threshold_tuning")}
    rf_rec = {r["model"]: r for r in RIGOR_CAL_ROWS if r["section"] == "rf_reconciliation"}
    reg_inf = {(r["comparison"], r["metric_or_test"]): r for r in RIGOR_REG_ROWS if r["section"] == "paired_oof_inference"}
    reg_diag = {(r["comparison"], r["metric_or_test"], r["regime"]): r for r in RIGOR_REG_ROWS if r["section"] == "residual_diagnostics"}
    conf_fold24 = {r["comparison"]: r for r in RIGOR_REG_ROWS if r["section"] == "conformal_fold" and r["metric_or_test"] == "conformal_90%" and r["regime"] == "origin=2023->target=2024"}
    conf_sum90 = {r["comparison"]: r for r in RIGOR_REG_ROWS if r["section"] == "conformal_summary_2019_2023" and r["metric_or_test"] == "conformal_90%"}
    unsup_com = {(r["dataset"], r["method"]): r for r in RIGOR_UNSUP_ROWS if r["section"] == "common_sample_silhouette"}
    unsup_agg = {r["method"]: r for r in RIGOR_UNSUP_ROWS if r["section"] == "agglomerative_808"}
    unsup_gmm = {r["method"]: r for r in RIGOR_UNSUP_ROWS if r["section"] == "gmm_808"}
    unsup_boot = {r["method"]: r for r in RIGOR_UNSUP_ROWS if r["section"] == "province_bootstrap_200"}
    win_sum = {(r["window_or_param"], r["method"]): r for r in RIGOR_BENCH_ROWS if r["section"] == "window_regime_summary"}
    win_24 = {(r["window_or_param"], r["method"]): r for r in RIGOR_BENCH_ROWS if r["section"] == "window_regime_fold" and r["regime_or_box"] == "origin=2023->target=2024"}
    sig_sweep = {r["window_or_param"]: r for r in RIGOR_BENCH_ROWS if r["section"] == "significance_z_sweep"}
    td_papi = {(r["regime_or_box"], r["window_or_param"]): r for r in RIGOR_BENCH_ROWS if r["section"] == "query_top_down_papi"}
    td_64 = {(r["regime_or_box"], r["window_or_param"]): r for r in RIGOR_BENCH_ROWS if r["section"] == "query_top_down_64x64"}
    lbl_shuf = {(r["model"], r["metric"]): r for r in CLF_LBL_ROWS if r["analysis"] == "shuffled_label"}
    lbl_yr = {(r["model"], r["feature_set"]): r for r in CLF_LBL_ROWS if r["analysis"] == "year_only"}
    sup_by = {(r["task"], r["model"]): r for r in SUP_ROWS}
    return {
        "ncv_reg": ncv_reg, "ncv_clf": ncv_clf, "ncv_sting": ncv_sting,
        "cal_map": cal_map, "rf_rec": rf_rec,
        "reg_inf": reg_inf, "reg_diag": reg_diag, "conf_fold24": conf_fold24, "conf_sum90": conf_sum90,
        "unsup_com": unsup_com, "unsup_agg": unsup_agg, "unsup_gmm": unsup_gmm, "unsup_boot": unsup_boot,
        "win_sum": win_sum, "win_24": win_24, "sig_sweep": sig_sweep, "td_papi": td_papi, "td_64": td_64,
        "lbl_shuf": lbl_shuf, "lbl_yr": lbl_yr, "sup_by": sup_by,
    }


REG_DEEP = _deep_reg_summary()
HIGH_DIM = _high_dim_summary()
PANEL_INF = _panel_inf_summary()
RIGOR = _rigor_summary()


def _rob(branch_sub):
    for r in ROBUSTNESS:
        if branch_sub in r["branch"]:
            return r
    raise KeyError(branch_sub)


R_PCA = _rob("PCA(2)")
R_GOC = _rob("(gốc OFAT)")
R_F3 = _rob("OFAT f=3")
R_MC2 = _rob("OFAT mc=2")
R_LV2 = _rob("OFAT lv=2")
N8 = R_GOC["n"]


PREDICT_SWEEP_CONFIGS = [
    (3, 3, 4, 2), (3, 3, 5, 2), (3, 3, 8, 2), (3, 3, 12, 2),
    (3, 4, 5, 2), (3, 4, 8, 2), (2, 3, 12, 1), (2, 4, 8, 1),
]
SWEEP_CONFIG_TXT = "; ".join(
    f"L={L} f={f} mc={mc} lv={lv}" for L, f, mc, lv in PREDICT_SWEEP_CONFIGS
)

SUITE_OK = "toàn bộ kiểm thử đạt"

# Keep the persisted product labels intact while using descriptive wording in
# the academic report. These labels are heuristics, not official PAPI ratings.
GROUP_LABELS = {
    "Biên bứt phá vượt chuẩn": "Ngoài vùng dày, phía điểm cao",
    "Vùng lõi ổn định (Cụm 2)": "Trong vùng dày (Cụm 2)",
    "Ưu tiên cải thiện Y tế 6.1": "Ngoài vùng dày, điểm 6.1 thấp",
    "Thiếu dữ liệu 2024": "Thiếu dữ liệu 2024",
}


def _review_recommendation(row):
    """Describe a review action without claiming a validated policy effect."""
    group = str(row["action_group"])
    if group == "Thiếu dữ liệu 2024":
        return "Kiểm tra độ phủ khảo sát và bổ sung dữ liệu trước khi xếp nhóm."
    if group == "Ưu tiên cải thiện Y tế 6.1":
        return "Rà soát chỉ tiêu 6.1 với dữ liệu địa phương trước khi đề xuất can thiệp."
    if float(row["sd_6_1"]) >= STAKE_BENCH["med_61"]:
        return "Đối chiếu các thành phần 4.2 và 6.1, khảo sát thực địa để giải thích điểm cao."
    return "Đối chiếu chỉ tiêu 4.2, đồng thời rà soát 6.1 trước khi chọn trường hợp tham khảo."


def _vn_thousands(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _mendeley_overlap_total() -> int:
    text = (ROOT / "reports" / "crosscheck_mendeley.md").read_text(encoding="utf-8")
    total = 0
    for line in text.splitlines():
        m = re.match(r"\| d\d+ \| (\d+) \|", line)
        if m:
            total += int(m.group(1))
    if total == 0:
        raise ValueError("reports/crosscheck_mendeley.md: không đọc được overlap")
    return total


MENDELEY_OVERLAP = _mendeley_overlap_total()
MENDELEY_OVERLAP_TXT = _vn_thousands(MENDELEY_OVERLAP)


def _per_year_table_rows():
    rows = []
    for r in _read_results_csv("per_year.csv"):
        sizes = ast.literal_eval(r["cluster_sizes"].strip())
        sizes_txt = ", ".join(str(x) for x in sizes)
        rows.append([
            str(r["year"]), str(r["n"]), str(r["k"]),
            _pct(r["noise_ratio"]), sizes_txt,
        ])
    return rows


PER_YEAR_TABLE = _per_year_table_rows()


def _classification_supervised_bullet() -> str:
    for p in (ROOT, ROOT / "src"):
        ps = str(p)
        if ps not in sys.path:
            sys.path.insert(0, ps)
    from scripts.common.papi_pred_common import load_config, load_panel
    from scripts.supervised.predict_supervised import build_classification_pairs, expanding_year_splits

    cfg = load_config()
    pairs = build_classification_pairs(load_panel(), cfg["features"], cfg["sting"])
    total = len(pairs)
    noise = int((pairs["y"] == 0).sum())
    n_train = int(((pairs["y"] == 0) & (pairs["year_t"] <= 2022)).sum())
    n_hold = int(((pairs["y"] == 0) & (pairs["year_t"] == 2023)).sum())
    y_all = pairs["y"].to_numpy()
    yt_all = pairs["year_t"].to_numpy()
    splits = expanding_year_splits(yt_all, y_all)
    always1_cv = float(sum(
        f1_score(y_all[va], [1] * len(va), average="macro", zero_division=0)
        for _, va in splits
    ) / len(splits))
    ho_mask = yt_all == 2023
    y_ho = y_all[ho_mask]
    always1_ho_acc = float(accuracy_score(y_ho, [1] * len(y_ho)))
    always1_ho_f1 = float(f1_score(y_ho, [1] * len(y_ho), average="macro", zero_division=0))
    return (
        f"Cặp (chỉ số năm t → nhãn cụm năm t+1); {total} cặp nhãn, trong đó "
        f"{noise} điểm nhiễu được gán nhãn 0 ({n_train} train / {n_hold} holdout); "
        "CV expanding origin 2017–2022; Ridge α ∈ {0.1, 1, 10}; "
        "RF max_depth ∈ {4, 6, None}, min_samples_leaf ∈ {1, 2}; "
        "đánh giá hồi cứu trên mốc 2023→2024; đối chứng: lớp đa số và carry-forward."
    ), {"cv_f1": always1_cv, "ho_acc": always1_ho_acc, "ho_f1": always1_ho_f1}


CLASSIFICATION_SUP_BULLET, ALWAYS1_STATS = _classification_supervised_bullet()

POV_ROWS = _read_results_csv("poverty_validation.csv")


def _pov_note(section, group):
    """Note kiểm định do scripts/analysis/poverty_validation.py tự tính (không hardcode)."""
    for r in POV_ROWS:
        if r["section"] == section and r["group"] == group:
            return r["note"]
    raise KeyError(f"poverty_validation.csv thiếu {section}/{group}")


def _note_val(note, key):
    """'H = 3.4415; p = 0.328' + 'H = ' → '3.4415' — đọc đúng chuỗi script ghi."""
    for part in note.split(";"):
        part = part.strip()
        if part.startswith(key):
            return part[len(key):].strip()
    raise KeyError(f"{key!r} không có trong note {note!r}")


def _note_eta(note):
    """'eta² = 0.0058 (SS giữa / SS tổng)' → '0.0058'."""
    return _note_val(note, "eta² = ").split(" (")[0]


POV_GROUPS = [r for r in POV_ROWS if r["section"] == "poverty_pooled_raw"
              and str(r["mean"]).strip() != ""]
POV_GROUPS_DM = [r for r in POV_ROWS if r["section"] == "poverty_pooled_demeaned"
                 and str(r["mean"]).strip() != ""]
assert len(POV_GROUPS) == len(POV_GROUPS_DM) == 4, "thiếu dòng nhóm poverty"
POV_KW_RAW = _pov_note("poverty_pooled_raw", "Kruskal–Wallis")
POV_KW_DM = _pov_note("poverty_pooled_demeaned", "Kruskal–Wallis")
POV_ANOVA_RAW = next(r for r in POV_ROWS
                     if r["section"] == "poverty_pooled_raw"
                     and r["group"].startswith("ANOVA"))
POV_ANOVA_DM = next(r for r in POV_ROWS
                    if r["section"] == "poverty_pooled_demeaned"
                    and r["group"].startswith("ANOVA"))
POV_MW_RAW = next(r for r in POV_ROWS if r["section"] == "test_mw_noise_vs_c2"
                  and "(thô)" in r["group"])
POV_MW_DM = next(r for r in POV_ROWS if r["section"] == "test_mw_noise_vs_c2"
                 and "trừ" in r["group"])


def _pov_group_n(sub):
    return int(next(r["n"] for r in POV_GROUPS if sub in r["group"]))







POV_WINDOW = {2012, 2013, 2014, 2015, 2016, 2017, 2018, 2019,
              2020, 2021, 2022, 2023, 2024}

with open(ROOT / "data" / "processed" / "external_poverty_63.csv",
          encoding="utf-8-sig", newline="") as _f:
    _pov_src = list(csv.DictReader(_f))
with open(ROOT / "results" / "predict_all_years.csv",
          encoding="utf-8-sig", newline="") as _f:
    _pov_lab_keys = {(int(r["year"]), int(r["province_code"]))
                     for r in csv.DictReader(_f)}
_pov_win = [r for r in _pov_src if int(r["year"]) in POV_WINDOW]
POV = {
    "n_win": len(_pov_win),
    "n_val": sum(1 for r in _pov_win if str(r["poverty_rate_pct"]).strip() != ""),
    "missing_txt": "; ".join(f"{r['province_vi']} {r['year']}" for r in _pov_win
                             if str(r["poverty_rate_pct"]).strip() == ""),
}
POV["n_join"] = sum(1 for r in _pov_win
                    if str(r["poverty_rate_pct"]).strip() != ""
                    and (int(r["year"]), int(r["province_code"])) in _pov_lab_keys)
POV["n_no_label"] = POV["n_val"] - POV["n_join"]
assert POV["n_join"] == sum(int(r["n"]) for r in POV_GROUPS) == \
    int(POV_ANOVA_RAW["n"]), "số ô join không khớp poverty_validation.csv"


_nb = json.loads((ROOT / "notebooks" / "Nhom15_STING_PAPI.ipynb").read_text(
    encoding="utf-8"))
NB_CELLS = len(_nb["cells"])
NB_IMGS = sum(1 for c in _nb["cells"] for out in c.get("outputs", [])
              if isinstance(out.get("data"), dict) and "image/png" in out["data"])
_preproc_nb = json.loads((ROOT / "notebooks" / "Nhom15_TienXuLy_PAPI.ipynb").read_text(
    encoding="utf-8"))
PREPROC_CODE_CELLS = sum(1 for c in _preproc_nb["cells"] if c.get("cell_type") == "code")
PREPROC_IMGS = sum(1 for c in _preproc_nb["cells"] for out in c.get("outputs", [])
                   if isinstance(out.get("data"), dict) and "image/png" in out["data"])

STAKE = build_stakeholder_tables(ROOT)
STAKE_GROUPS = STAKE["group_stats"]
STAKE_SUMMARY = STAKE["summary"]
STAKE_BENCH = STAKE["bench"]
STAKE_14Y = STAKE["benchmarks_14y"]
STAKE_WATCH = STAKE["watchlist"]
STAKE_TRANS = dict(zip(STAKE["transitions"]["transition_2023_2024"], STAKE["transitions"]["n_provinces"]))

NAVY = RGBColor(0x0F, 0x2B, 0x46)
TEAL = RGBColor(0x1B, 0x6E, 0x77)
INK = RGBColor(0x1A, 0x1A, 0x1A)
GREY = RGBColor(0x5A, 0x5A, 0x5A)

doc = Document()
doc.core_properties.title = "Phân cụm dựa trên lưới STING trên dữ liệu PAPI 2011–2024"
doc.core_properties.subject = "Báo cáo đồ án môn Học máy, Nhóm 15"
doc.core_properties.author = "Nguyễn Tiến Sơn · Trần Thị Ngọc Quyên"


def set_run(run, size=12, bold=False, color=INK, italic=False, name="Times New Roman"):
    f = run.font
    f.name = name
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.color.rgb = color

    rpr = run._element.rPr
    if rpr is not None:
        rFonts = rpr.rFonts
        if rFonts is not None:
            rFonts.set(qn("w:hAnsi"), name)
            rFonts.set(qn("w:cs"), name)


def _append_field_to_run(run, instruction: str, cached: str | None = None):
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    el = run._element
    el.append(fld_begin)
    el.append(instr)
    el.append(fld_sep)
    if cached is not None:
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = cached
        el.append(t)
    el.append(fld_end)


def _paragraph_field(paragraph, instruction: str, placeholder: str, *, size=10.5,
                    bold=False, color=INK, italic=False):
    """Word field với kết quả tạm (cập nhật bằng scripts/deliverables/update_report_fields.py)."""
    run = paragraph.add_run()
    set_run(run, size, bold, color, italic)
    _append_field_to_run(run, instruction, placeholder)


def h1(text):
    para = doc.add_heading("", level=1)
    if text.startswith("CHƯƠNG ") and not text.startswith("CHƯƠNG 1."):
        para.paragraph_format.page_break_before = True
    r = para.add_run(text)
    set_run(r, 16, True, NAVY)
    return para


def h2(text):
    para = doc.add_heading("", level=2)
    para.paragraph_format.space_before = Pt(12)
    r = para.add_run(text)
    set_run(r, 14, True, TEAL)
    return para


def h3(text):
    para = doc.add_heading("", level=3)
    r = para.add_run(text)
    set_run(r, 12, True, INK)
    return para


def body(text, italic=False):
    para = doc.add_paragraph(style="Body Text")
    r = para.add_run(text)
    set_run(r, 13, False, INK, italic)
    return para


def front_title(text):
    para = doc.add_paragraph(text, style="Title")
    para.paragraph_format.page_break_before = True
    return para


def bullets(items):
    for lead, rest in items:
        para = doc.add_paragraph()
        para.paragraph_format.left_indent = Cm(0.6)
        para.paragraph_format.space_after = Pt(3)
        r1 = para.add_run("•  " + lead + " ")
        set_run(r1, 13, True, TEAL)
        r2 = para.add_run(rest)
        set_run(r2, 13, False, INK)


M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
EQ_NO = [0]


def _mel(tag):
    return ET.Element(f"{{{M_NS}}}{tag}", nsmap={"m": M_NS, "w": W_NS})


def _m_nodes(val, plain=False):
    if val is None:
        return []
    if isinstance(val, str):
        return [_mr(val, plain=plain)]
    if isinstance(val, (list, tuple)):
        out = []
        for x in val:
            out.extend(_m_nodes(x, plain=plain))
        return out
    return [val]


def _m_wrap(tag, val, plain=False):
    node = _mel(tag)
    for child in _m_nodes(val, plain=plain):
        node.append(child)
    return node


def _mr(text, plain=False, sz="24"):
    r = _mel("r")
    if plain:
        mrpr = _mel("rPr")
        sty = _mel("sty")
        sty.set(f"{{{M_NS}}}val", "p")
        mrpr.append(sty)
        r.append(mrpr)
    wrpr = ET.Element(f"{{{W_NS}}}rPr")
    rfonts = ET.Element(f"{{{W_NS}}}rFonts")
    for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
        rfonts.set(f"{{{W_NS}}}{attr}", "Cambria Math")
    wrpr.append(rfonts)
    for sz_tag in ("sz", "szCs"):
        szn = ET.Element(f"{{{W_NS}}}{sz_tag}")
        szn.set(f"{{{W_NS}}}val", str(sz))
        wrpr.append(szn)
    r.append(wrpr)
    t = _mel("t")
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = str(text)
    r.append(t)
    return r


def _mrp(text):
    return _mr(text, plain=True)


def _msub(base, sub, plain_sub=False):
    el = _mel("sSub")
    el.append(_m_wrap("e", base))
    el.append(_m_wrap("sub", sub, plain=plain_sub))
    return el


def _msup(base, sup, plain_sup=False):
    el = _mel("sSup")
    el.append(_m_wrap("e", base))
    el.append(_m_wrap("sup", sup, plain=plain_sup))
    return el


def _msubsup(base, sub, sup, plain_sub=False):
    el = _mel("sSubSup")
    el.append(_m_wrap("e", base))
    el.append(_m_wrap("sub", sub, plain=plain_sub))
    el.append(_m_wrap("sup", sup))
    return el


def _mfrac(num, den):
    el = _mel("f")
    el.append(_m_wrap("num", num))
    el.append(_m_wrap("den", den))
    return el


def _mrad(expr):
    el = _mel("rad")
    pr = _mel("radPr")
    dh = _mel("degHide")
    dh.set(f"{{{M_NS}}}val", "1")
    pr.append(dh)
    el.append(pr)
    el.append(_mel("deg"))
    el.append(_m_wrap("e", expr))
    return el


def _mnary(sym, sub, sup, expr):
    el = _mel("nary")
    pr = _mel("naryPr")
    chr_el = _mel("chr")
    chr_el.set(f"{{{M_NS}}}val", sym)
    loc = _mel("limLoc")
    loc.set(f"{{{M_NS}}}val", "undOvr")
    pr.append(chr_el)
    pr.append(loc)
    if sub is None:
        sh = _mel("subHide")
        sh.set(f"{{{M_NS}}}val", "1")
        pr.append(sh)
    if sup is None:
        uph = _mel("supHide")
        uph.set(f"{{{M_NS}}}val", "1")
        pr.append(uph)
    el.append(pr)
    el.append(_m_wrap("sub", sub))
    el.append(_m_wrap("sup", sup))
    el.append(_m_wrap("e", expr))
    return el


def _mdelim(expr, beg="(", end=")"):
    el = _mel("d")
    pr = _mel("dPr")
    b = _mel("begChr")
    b.set(f"{{{M_NS}}}val", beg)
    e = _mel("endChr")
    e.set(f"{{{M_NS}}}val", end)
    pr.append(b)
    pr.append(e)
    el.append(pr)
    el.append(_m_wrap("e", expr))
    return el


def equation(nodes, note=None, compact=False):
    EQ_NO[0] += 1
    no = EQ_NO[0]
    para = doc.add_paragraph()
    para.paragraph_format.tab_stops.add_tab_stop(Twips(4677), WD_TAB_ALIGNMENT.CENTER)
    para.paragraph_format.tab_stops.add_tab_stop(Twips(9355), WD_TAB_ALIGNMENT.RIGHT)
    para.paragraph_format.space_before = Pt(1.5 if compact else 3)
    para.paragraph_format.space_after = Pt(2 if note else (3 if compact else 5))
    para.paragraph_format.keep_with_next = bool(note)
    r_tab1 = para.add_run("\t")
    set_run(r_tab1, 12, False, INK)
    omath = _mel("oMath")
    for ch in _m_nodes(nodes):
        if compact:
            for sz_el in ch.xpath(".//w:sz|.//w:szCs", namespaces={"w": W_NS}):
                sz_el.set(f"{{{W_NS}}}val", "21")
        omath.append(ch)
    para._p.append(omath)
    r_tab2 = para.add_run(f"\t({no})")
    set_run(r_tab2, 12, False, GREY)
    if note:
        np_ = doc.add_paragraph(style="Body Text")
        np_.paragraph_format.first_line_indent = Twips(0)
        np_.paragraph_format.space_after = Pt(2.5 if compact else 5)
        rn = np_.add_run(note)
        set_run(rn, 12, False, GREY, italic=True)
    return no


def table(headers, rows, widths=None, caption=None, header_fill="FFFFFF", keep_together=False):
    t = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    t.style = doc.styles["Table Grid"]
    t.autofit = widths is None
    for column, width in zip(t.columns, widths or []):
        column.width = Cm(width)
    for j, h in enumerate(headers):
        cell = t.cell(0, j)
        if widths:
            cell.width = Cm(widths[j])
        cell.margin_left = Cm(0.12)
        cell.margin_top = Cm(0.04)
        para = cell.paragraphs[0]
        r = para.add_run(h)
        set_run(r, 11, True, RGBColor(0, 0, 0))
        _shade_cell(cell, header_fill)
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            cell = t.cell(i + 1, j)
            if widths:
                cell.width = Cm(widths[j])
            cell.margin_left = Cm(0.12)
            cell.margin_top = Cm(0.04)
            para = cell.paragraphs[0]
            r = para.add_run(str(v))
            set_run(r, 10.5, False, INK)
            _shade_cell(cell, "FFFFFF")
    if keep_together:
        for row in t.rows[:-1]:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = True
    if caption:
        for cell in t.rows[-1].cells:
            cell.paragraphs[-1].paragraph_format.keep_with_next = True
        cp = doc.add_paragraph(style="Caption")
        cp.add_run("Bảng ")
        _paragraph_field(cp, "SEQ Bảng \\* ARABIC", str(TABLE_NO[0]), size=12, bold=True, italic=True)
        cp.add_run(f". {caption}")
    return t


def _shade_cell(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    wshd = OxmlElement("w:shd")
    wshd.set(qn("w:val"), "clear")
    wshd.set(qn("w:color"), "auto")
    wshd.set(qn("w:fill"), hex_fill)
    tcPr.append(wshd)


FIG_NO = [0]
TABLE_NO = [0]


def tbl_caption(title):
    TABLE_NO[0] += 1
    return title


def figure(fname, caption, width_cm=12.5):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_after = Pt(2)
    para.paragraph_format.keep_with_next = True
    picture = para.add_run().add_picture(str(FIGS / fname), width=Cm(width_cm))
    picture._inline.docPr.set("descr", caption)
    FIG_NO[0] += 1
    n = FIG_NO[0]
    cp = doc.add_paragraph(style="Caption")
    cp.add_run("Hình ")
    _paragraph_field(cp, "SEQ Hình \\* ARABIC", str(n), size=12, bold=True, italic=True)
    cp.add_run(f". {caption}")
    return n


def _catalog_field(caption_label: str):
    p1 = doc.add_paragraph()
    r = p1.add_run()
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f'TOC \\h \\z \\c "{caption_label}"'
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "end")
    r._element.append(fld1)
    r._element.append(it)
    r._element.append(fld2)


def toc_field():
    p1 = doc.add_paragraph()
    r = p1.add_run()
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = 'TOC \\o "1-3" \\h \\z \\u'
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "end")
    r._element.append(fld1)
    r._element.append(it)
    r._element.append(fld2)



doc.add_section(WD_SECTION_START.NEW_PAGE)
doc.add_paragraph("NHÓM THỰC HIỆN", style="Title")
doc.add_paragraph("Học phần: Học máy (MALE431984) · Nhóm 15")
doc.add_paragraph("Giảng viên hướng dẫn: ThS. Lê Minh Tân")
table(["STT", "Họ và tên", "Mã số sinh viên"], [
    ["1", "Nguyễn Tiến Sơn", "24110054"],
    ["2", "Trần Thị Ngọc Quyên", "24110051"],
], widths=[2.0, 8.3, 6.2])
topic_line = doc.add_paragraph("Chủ đề 6: Phân cụm dựa trên lưới (Grid-based clustering).")
topic_line.paragraph_format.space_before = Pt(8)


front_title("TÓM TẮT")
body("Đồ án nghiên cứu phân cụm dựa trên lưới, chọn một biến thể STING rút gọn theo ngưỡng số điểm và áp dụng lên dữ liệu PAPI cấp tỉnh [1,2]. Từ 14 workbook giai đoạn 2011–2024, nhóm xây dựng bảng 882 quan sát tỉnh–năm và 41 cột, đáp ứng quy mô dữ liệu của học phần [8]. Các bước tiền xử lý gồm kiểm tra trùng khóa, giữ giá trị thiếu có cấu trúc, đối chiếu thang đo và chuẩn hóa bằng dữ liệu huấn luyện trong các nhánh dự báo. Phân tích chính sử dụng hai chỉ tiêu: kiểm soát tham nhũng trong cung ứng dịch vụ công và y tế công lập.")
body("Trên 240 điểm giả lập có hai nhóm tham chiếu, cài đặt cho ARI 0,950 và 2,5% nhiễu. Với hai chỉ tiêu PAPI giai đoạn 2011–2023, cấu hình chính tạo một cụm 629 điểm, hai cụm nhỏ 16 và 5 điểm, cùng 19,6% nhiễu. Lưới 2011–2023 gán 48/61 tỉnh có hai điểm PAPI 2024 quan sát vào cụm lớn. Bảng rà soát 63 tỉnh gồm 48 tỉnh trong vùng dày (5 tỉnh ở Cụm 2 cả 14 năm), 8 tỉnh ô thưa có 4.2 từ trung vị vùng dày trở lên và 6.1 đạt ngưỡng rà soát, 5 tỉnh ô thưa có 6.1 dưới ngưỡng và 2 tỉnh thiếu dữ liệu. Thử nghiệm hồi cứu tiếp theo dùng hồi quy để dự báo cả hai điểm 2024 từ tám chỉ tiêu 2023. Trên 59 tỉnh đối chiếu được, Ridge có MAE thấp hơn cách giữ điểm năm trước ở cả hai chỉ tiêu, trong khi RMSE của 4.2 tăng nhẹ. Khi đưa các dự báo điểm vào lưới, cả 59 tỉnh vào cụm lớn và bỏ sót 11 tỉnh quan sát ngoài vùng dày. Các cặp phần dư từ kiểm định theo thời gian cho AUC xếp hạng 0,816 trên cùng mẫu hồi cứu. Xác suất và khả năng dự báo tiền cứu cần được kiểm định thêm. Phân tích giới hạn ở hai chỉ tiêu và một năm đối chiếu.")
body("Từ khóa: STING, phân cụm dựa trên lưới, PAPI, dữ liệu tỉnh–năm.", italic=True)


front_title("LỜI MỞ ĐẦU")
body("Đề tài thuộc Topic 6 — Grid-based clustering. Theo bài giảng, cuối kỳ cần dữ liệu thật có hơn 500 dòng và 10 cột, báo cáo Word và notebook. Nhóm chọn tự cài đặt biến thể STING bằng NumPy để giải thích cơ chế lưới; đây là lựa chọn triển khai của nhóm. Scikit-learn hỗ trợ chuẩn hóa, tính chỉ số đánh giá và xây dựng các mô hình đối chứng [5]. PAPI được chọn vì dữ liệu công khai, có 14 năm và nhiều chỉ tiêu về quản trị, dịch vụ công.")
body(f"Đồ án gồm: cài đặt STING từ đầu (src/sting.py) và mô-đun tiền xử lý PAPI (src/preprocessing.py); pipeline dữ liệu từ 14 workbook gốc; đối chiếu chéo với gói replication nghiên cứu công bố (Mendeley, CC BY 4.0 — lệch 0.0 trên {MENDELEY_OVERLAP_TXT} cặp giá trị có dữ liệu trên 8 chiều, tính từ reports/crosscheck_mendeley.md) [3]; phân cụm các năm; so sánh với k-means/DBSCAN; robustness đa chỉ tiêu; bản đồ 63 tỉnh; và dự báo hai điểm PAPI rồi dùng lưới STING để đối chiếu vùng năm 2024.")
body("Mã nguồn lưu các bước dựng panel, kiểm tra dữ liệu, tiền xử lý (src/preprocessing.py), chọn cấu hình, thống kê mô tả 63 tỉnh (scripts/analysis/stakeholder_summary.py) và phân tích kết quả. Hai notebook (Nhom15_TienXuLy_PAPI.ipynb và Nhom15_STING_PAPI.ipynb) đều gọi trực tiếp src/preprocessing.py từ 14 workbook gốc trước khi tái lập cơ chế lưới 3×3, ví dụ giả lập 240 điểm, nhãn STING 2011–2024, đối chứng K-Means/DBSCAN, thống kê mô tả 63 tỉnh và thí nghiệm dự báo; lệnh tái lập được tổng hợp ở Phụ lục A.")
body("Nhóm xin chân thành cảm ơn ThS. Lê Minh Tân và Bộ môn Trí tuệ nhân tạo đã hướng dẫn và góp ý trong quá trình thực hiện đồ án. Nhóm trân trọng ghi nhận các tổ chức cung cấp dữ liệu công khai được dẫn trong báo cáo.")


front_title("MỤC LỤC")
toc_field()


front_title("DANH MỤC CHỮ VIẾT TẮT")
table(["Viết tắt", "Nghĩa"], [
    ["STING", "STatistical INformation Grid — phân cụm dựa trên lưới thống kê phân cấp (Wang, Yang & Muntz, VLDB 1997) [1]"],
    ["PAPI", "Vietnam Provincial Governance and Public Administration Performance Index"],
    ["NaN", "Not a Number — giá trị thiếu"],
    ["ARI", "Adjusted Rand Index — độ đồng thuận giữa hai phân cụm"],
    ["DB (index)", "Davies–Bouldin index — độ phân tán trong cụm so với khoảng cách giữa các cụm"],
    ["CH", "Calinski–Harabasz index — tỉ lệ phương sai giữa/trong cụm"],
    ["PCA", "Principal Component Analysis — phân tích thành phần chính"],
    ["O(n)", "Độ phức tạp tuyến tính theo số mẫu"],
    ["CV", "Cross-validation — kiểm định chéo; đồ án chia các lượt theo thời gian"],
    ["MAE", "Mean Absolute Error — sai số tuyệt đối trung bình"],
    ["RMSE", "Root Mean Squared Error — căn bậc hai của sai số bình phương trung bình"],
    ["AUC", "Area Under the ROC Curve — diện tích dưới đường cong ROC, đo khả năng xếp hạng hai lớp"],
    ["OFAT", "One Factor At a Time — mỗi lần thay đổi một tham số, giữ nguyên các tham số còn lại"],
    ["Holdout", "Tập đánh giá tách theo thời gian; năm 2024 không dùng để fit mô hình chính"],
], widths=[3.5, 13.0])

front_title("DANH MỤC HÌNH ẢNH")
_catalog_field("Hình")

front_title("DANH MỤC BẢNG")
_catalog_field("Bảng")
doc.add_section(WD_SECTION_START.NEW_PAGE)


h1("CHƯƠNG 1. TỔNG QUAN ĐỀ TÀI")
h2("1.1. Bối cảnh và vấn đề đặt ra")
body("Chỉ số PAPI (Vietnam Provincial Governance and Public Administration Performance Index) được CECODES, VFF-CRT, RTA & UNDP công bố hàng năm từ 2011 [2], đo lường chất lượng quản trị và cung ứng dịch vụ công ở cấp tỉnh trên 8 yếu tố (từ 2018): Tham gia ở cấp cơ sở (d1), Minh bạch (d2), Trách nhiệm giải trình (d3), Kiểm soát tham nhũng (d4), Thủ tục hành chính công (d5), Cung ứng dịch vụ công (d6), Quản trị môi trường (d7), Quản trị điện tử (d8). Đề bài môn Học máy (Topic 6 — Grid-based clustering) yêu cầu một thuật toán phân cụm dựa trên lưới, dataset thật ≥ 500 dòng × ≥ 10 cột, và nhóm chọn PAPI vì hai lý do: (i) dữ liệu công khai, có chuỗi thời gian dài (14 năm × 63 tỉnh); (ii) cơ sở dữ liệu đủ chiều để thử thách grid-based clustering ở chiều thấp.")
body("Đồ án trả lời bốn câu hỏi. STING chia lưới và tạo cụm như thế nào trên hai chỉ tiêu PAPI? Vị trí các tỉnh thay đổi ra sao qua thời gian? Cơ quan quản lý hoặc đơn vị tư vấn có thể dùng nhãn, điểm quan sát và dữ liệu thiếu để chọn tỉnh nào cần đối sánh, rà soát hoặc bổ sung dữ liệu? Khi dùng dữ liệu đến 2023 để dự báo hai điểm PAPI năm 2024, sai số và khả năng nhận diện các tỉnh ngoài vùng dày ra sao?")
h2("1.2. Mục tiêu và phạm vi")
bullets([
    ("Mục tiêu 1.", "Hiện thực từ đầu các ý tưởng cốt lõi của STING (Wang–Yang–Muntz, VLDB 1997) và nêu rõ phần đơn giản hóa ở Chương 2: lưới phân cấp, thống kê ô, gom cụm, nhãn nhiễu −1."),
    ("Mục tiêu 2.", "Xây pipeline dữ liệu PAPI 2011–2024 → panel 882×41; kiểm chứng với gói replication công bố (Mendeley, CC BY 4.0): max |diff| = 0.0."),
    ("Mục tiêu 3.", "Phân cụm theo năm + tập gộp; so sánh STING vs k-means vs DBSCAN vs Hierarchical Clustering (Ward/Average/Complete/Single) vs GMM (tách nhãn nhiễu và tính lại trên cùng tập giao)."),
    ("Mục tiêu 4.", "Robustness và mở rộng đa chiều: PCA d1–d6 toàn panel; nhánh 8 chiều 2018–2024 (OFAT) cùng mở rộng QuantileSTING và Subspace CLIQUE (điều kiện đặt trước, không rò rỉ 2024)."),
    ("Mục tiêu 5.", "Dự báo 4.2 và 6.1 (cùng mở rộng 17 cấu hình 6.1, Conformal 90%, Joint 2D Conformal elip, suy luận CR1 và phân loại C3/C1 có hiệu chỉnh xác suất). Dùng cùng lưới STING để đối chiếu dự báo và quan sát."),
    ("Mục tiêu 6.", "Trả lời câu hỏi ứng dụng thực tiễn 'phân cụm xong thống kê được gì cho khách hàng': phân tầng 63 tỉnh thành 4 nhóm mô tả (tách hai cực đối lập trong nhãn −1), bóc tách 7 tỉnh rời Cụm 2 (2023→2024), liệt kê 5 tỉnh giữ Cụm 2 suốt 14 năm, cảnh báo 7 tỉnh rìa dưới trong Cụm 2, định lượng quỹ đạo 2D 2011–2024 và xuất Excel + phiếu rà soát A4 từng tỉnh."),
])
equation([
    "D = {(i, t, ", _msub("x", "i,t"), ") : i ∈ {1,…,63}, t ∈ {2011,…,2024}},  ",
    _msub("x", "i,t"), " = ",
    _msup(_mdelim([_msubsup("x", "i,t", "(4.2)"), ", ", _msubsup("x", "i,t", "(6.1)")]), "⊤"),
    " ∈ ", _mrp("ℝ²"), ";  ",
    _msub("z", "i,t+1"), " = ", _mrp("I"), "[", _msub("ĉ", "t"), "(", _msub("x", "i,t+1"), ") ≠ −1]"
], note="Công thức (1): Ký hiệu hình thức bảng PAPI tỉnh–năm, cặp đặc trưng STING chính (4.2, 6.1) và pseudo-label z (1 = vùng dày, 0 = ô thưa −1 theo lưới fit đến năm t).")
body("Phạm vi: 63 tỉnh/thành theo đơn vị hành chính trong bộ dữ liệu 2011–2024, cấp tỉnh/năm. Không phân tích cấp huyện, không dự đoán sau 2024; các nguồn khảo sát ngoài (PCI, GSO dân số/GRDP/nghèo, OD Mekong, WDI — mục 3.1) chỉ dùng để kiểm chứng bên ngoài, không đưa vào huấn luyện (mục 6.5).")
h2("1.3. Đóng góp của đồ án")
bullets([
    ("Kỹ thuật.", f"Cài đặt STING (src/sting.py), tiền xử lý 6 bước (src/preprocessing.py), mở rộng đa chiều QuantileSTING / SubspaceCLIQUE (src/high_dim.py) và bộ kiểm thử tự động ({SUITE_OK}); quy trình chọn cấu hình và hiệu chỉnh mô hình không dùng dữ liệu đánh giá năm 2024."),
    ("Dữ liệu.", "Bảng tỉnh–năm 882×41 kèm bảng master nguồn ngoài 882×59; rà soát thang đo xuyên năm, đánh dấu 23/37 chỉ tiêu có chênh lệch trung bình liền kề vượt 0,25 điểm và 109 ô mã 0.0 quy về NaN; lưu hồ sơ nguồn và mã băm SHA-256."),
    ("Thực nghiệm.", "Ngoài STING 2D (3/4/5/2) trên 4.2 × 6.1, đồ án bổ sung bộ thí nghiệm kiểm chứng nghiêm ngặt Exp A–E (Nested Temporal CV, hiệu chỉnh xác suất Platt/Isotonic, suy luận CR1/WCR/Bootstrap và Rolling Conformal, Ward/GMM + bootstrap 200 tỉnh, phân rã cửa sổ trượt W=3/5/7, kiểm tra significance_z và benchmark query_top_down) cùng suy luận bảng FWL/CR1/TWFE/FDR."),
    ("Báo cáo kết quả.", "Bảng 63 tỉnh trình bày số lượng, tỷ lệ, trung vị và tình trạng dữ liệu; phiếu A4 từng tỉnh và khung thẩm định mù đôi 16 hồ sơ độc lập."),
])


h1("CHƯƠNG 2. CƠ SỞ LÝ THUYẾT")
h2("2.1. Grid-based clustering")
body("Grid-based clustering chia không gian đặc trưng thành các ô lưới chữ nhật song song trục và dùng thống kê tóm tắt của ô (số lượng, trung bình, phương sai, cực trị) để tìm vùng điểm dày. Lưới đặt trực tiếp trên các chiều chỉ tiêu chuẩn hóa hoặc thang gốc, không phải lưới bản đồ địa lý. Khi số chiều d và độ phân giải lưới giữ cố định, chi phí tích lũy thống kê ô tăng gần tuyến tính theo n; nhưng khi d tăng, số ô tăng theo hàm mũ Rᵈ khiến lưới đều nhanh chóng bị loãng.")
h2("2.2. STING (STatistical INformation Grid)")
body("STING gốc của Wang, Yang và Muntz (VLDB 1997) tổ chức không gian thành cấu trúc cây phân cấp: mỗi nút cha ở tầng l chia thành fᵈ nút con ở tầng l+1, lưu các đại lượng thống kê (n, m, s, min, max, dạng phân phối) [1]. Thống kê tầng cao hơn có thể tổng hợp trực tiếp từ ô con mà không cần quét lại toàn bộ điểm gốc, còn truy vấn vùng đi từ gốc xuống lá và loại bỏ các nhánh không liên quan.")
body("Trong đồ án, fit(X) tính thống kê từ các điểm ở từng mức. Pipeline PAPI chọn một tầng phân cụm L_c (với R = f^(L_c) ô mỗi trục), lọc ô dày n_c ≥ min_count và dùng DFS theo kề chung cạnh (connectivity = 1, tối đa 2d láng giềng; connectivity = 2 xét 3ᵈ − 1 láng giềng kể cả góc) để nối thành vùng liên thông; mọi điểm thuộc ô thưa hoặc ngoài hộp lưới nhận nhãn −1. Thí nghiệm cũng kiểm chứng tùy chọn significance_z (độ lệch chuẩn hóa trung bình ô con–cha, tắt mặc định do ô con là tập con của ô cha nên không phải kiểm định z độc lập) và hàm query_top_down ước lượng xác suất hộp theo phân phối chuẩn từng chiều.")
equation([
    _msub("c", "j"), "(x) = ", _mrp("min"), "(",
    _mrp("⌊"), _mfrac([_msub("x", "j"), " − ", _msub("l", "j")], [_mdelim([_msub("u", "j"), " − ", _msub("l", "j")]), " / R"]), _mrp("⌋"),
    ", R − 1),   R = ", _msup("f", _msub("L", "c", True))
], note="Công thức (2): Ánh xạ điểm d chiều vào tọa độ ô lưới nguyên [0, R−1]^d (điểm đúng biên trên u_j được giữ ở ô cuối R−1; tại PAPI chính f=4, L_c=2 ⇒ R=16).")
equation([
    _mrp("μ̄"), " = ",
    _mfrac(_mnary("∑", "k", None, [_msub("n", "k"), _msub("μ", "k")]), _mnary("∑", "k", None, _msub("n", "k"))),
    ",   ", _msubsup("s", "gộp", "2", True), " = ",
    _mfrac(_mnary("∑", "k", None, [_msub("n", "k"), "(", _msubsup("s", "k", "2"), " + (", _msub("μ", "k"), " − ", _mrp("μ̄"), ")²)"]), _mnary("∑", "k", None, _msub("n", "k")))
], note="Công thức (3): Công thức tổng hợp trung bình và phương sai gộp từ các ô con (dùng trong thống kê phân cấp và query_rect).")
equation([
    _msub("z", "sig", True), " = ",
    _mfrac(["|", _msub("μ", "con", True), " − ", _msub("μ", "cha", True), "|"],
           _mrad([_mfrac(_msubsup("s", "con", "2", True), _msub("n", "con", True)), " + ", _mfrac(_msubsup("s", "cha", "2", True), _msub("n", "cha", True))])),
    ",   ", _msub("P", "hộp", True), " = ",
    _mnary("∏", "j=1", "d", ["Φ(", _mfrac([_msub("b", "j"), " − ", _msub("μ", "j")], _msub("s", "j")), ") − Φ(", _mfrac([_msub("a", "j"), " − ", _msub("μ", "j")], _msub("s", "j")), ")"])
], note="Công thức (4): Ngưỡng heuristic significance_z (chỉ dùng phân tích bổ trợ Exp E) và xác suất giao vùng độc lập từng chiều của query_top_down.")
body("Hình thức hóa trên lưới mẫu 3×3 gồm n = 15 điểm với min_count = 3 minh họa ở Bảng 1: hai ô kề cạnh ngang ở hàng 0 (4 và 3 điểm) tạo thành Cụm A (7 điểm), hai ô kề cạnh dọc ở cột 2 (4 và 3 điểm) tạo thành Cụm B (7 điểm); ô (1, 0) chỉ có 1 điểm (< 3) nên nhận nhãn −1; Cụm A và Cụm B chỉ chạm góc chéo tại (0,1)–(1,2) nên không nhập cụm dưới kề 4 hướng (connectivity = 1).")
table(
    ["Hàng \\ Cột", "Cột 0", "Cột 1", "Cột 2"],
    [
        ["Hàng 0", "4 (Cụm A)", "3 (Cụm A)", "0"],
        ["Hàng 1", "1 (Nhiễu −1)", "0", "4 (Cụm B)"],
        ["Hàng 2", "0", "0", "3 (Cụm B)"],
    ],
    widths=[3.2, 4.0, 4.0, 4.0],
    caption=tbl_caption("Ma trận đếm ô lưới 3×3 minh họa gom cụm STING trên 15 điểm (min_count = 3, connectivity = 1 → 2 cụm × 7 điểm + 1 nhiễu −1)"),
)
h2("2.3. Cài đặt trong đồ án (src/sting.py)")
bullets([
    ("fit(X).", "Dựng L mức trên n điểm d chiều. Mỗi mức tính tọa độ ô theo Công thức (2) và sắp xếp khóa bằng np.argsort(kind=stable). Chi phí bảo thủ là O(L·(n·d + n·log n)) [14]. Refit hủy nhãn cũ, cần cluster lại trước predict."),
    ("cluster(level).", "Chọn ô có count ≥ min_count (kết hợp lọc significance_z nếu bật ngưỡng dương). DFS dùng ngăn xếp để nối các ô dày chung cạnh. Cấu hình PAPI dùng lưới 16 × 16 và min_count = 5."),
    ("predict(X).", "Điểm mới tra tọa độ ô ở tầng L_c → gán nhãn cụm của ô dày đó; nếu ô thưa hoặc ngoài hộp [l_j, u_j] → −1."),
    ("query_rect(rect) & query_top_down(rect).", "query_rect quét M ô có dữ liệu ở tầng L_c theo Công thức (3) với chi phí O(M·d); query_top_down duyệt từ tầng 0 và cắt nhánh khi P_hộp (Công thức 4) < 1 − confidence. Đồ án bổ sung benchmark thời gian và tỷ lệ cắt tỉa của query_top_down so với query_rect ở Exp E."),
    ("Bất biến chuẩn hóa affine từng chiều.", "Chuẩn hóa z_j(x_j) giữ nguyên tỷ lệ vị trí tương đối so với biên [l_j, u_j], do đó bảo toàn hoàn toàn chỉ số ô lưới và nhãn cụm STING nếu không đổi cách chia khoảng (Công thức 5)."),
    ("save/load.", "Lưu và nạp lại lưới đã xác định cụm; điểm quan sát mới đi qua đúng scaler đã fit trên train."),
])
equation([
    _msub("z", "j"), "(", _msub("x", "j"), ") = ", _mfrac([_msub("x", "j"), " − ", _msubsup("μ", "j", "tr", True)], _msubsup("σ", "j", "tr", True)),
    "  ⇒  ",
    _mfrac([_msub("z", "j"), "(", _msub("x", "j"), ") − ", _msub("z", "j"), "(", _msub("l", "j"), ")"],
           [_msub("z", "j"), "(", _msub("u", "j"), ") − ", _msub("z", "j"), "(", _msub("l", "j"), ")"]),
    " = ",
    _mfrac([_msub("x", "j"), " − ", _msub("l", "j")], [_msub("u", "j"), " − ", _msub("l", "j")])
], note="Công thức (5): Chứng minh STING bất biến trước phép co giãn–tịnh tiến affine độc lập từng trục (kiểm chứng thực nghiệm 869/869 điểm ở mục 5.3).")
h2("2.4. Baselines, phân cụm phân cấp / xác suất & chỉ số đánh giá")
bullets([
    ("K-Means.", "Phân hoạch tâm cụm tối ưu WCSS (Công thức 6); k ∈ {2..5} (scikit-learn [5], n_init=10, seed 42). Mọi điểm đều bị gán cụm (không có nhãn nhiễu) [6]."),
    ("DBSCAN.", "Gom cụm theo mật độ điểm với eps ∈ {0.2..1.0}, min_samples = 5; tách nhiễu −1, n/a khi < 2 cụm."),
    ("Hierarchical Clustering (Single, Complete, Average, Ward).", "Phân cụm kết tụ (agglomerative) khởi đầu mỗi điểm là một cụm rồi ghép dần từ dưới lên theo khoảng cách gần nhất (Single, dễ mắc hiệu ứng dây xích), xa nhất (Complete), trung bình (Average) hoặc tối thiểu độ tăng tổng bình phương nội cụm (Ward). Khác với dendrogram của HC thể hiện cây ghép khoảng cách, cấu trúc phân cấp của STING là chia không gian hình học song song trục."),
    ("Gaussian Mixture Model (GMM).", "Mô hình hỗn hợp Gauss K thành phần với ma trận hiệp phương sai full hoặc diag, ước lượng bằng thuật toán EM và chọn số thành phần thông qua tiêu chí BIC / AIC (Công thức 6)."),
    ("Chỉ số hình học & đồng thuận.", "WCSS, Silhouette, Davies–Bouldin (DB), Calinski–Harabasz (CH) tính trên tập điểm đã gán cụm (Công thức 7) [7]; không so sánh trực tiếp Silhouette giữa các thuật toán có tỷ lệ nhiễu khác nhau nếu chưa tính lại trên cùng tập giao."),
])
equation([
    _mrp("WCSS"), " = ", _mnary("∑", "k=1", "K", _mnary("∑", ["x∈", _msub("C", "k")], None, ["‖x − ", _msub("μ", "k"), _msubsup("‖", "2", "2")])),
    ",   ",
    _mrp("BIC"), " = p ln n − 2 ln ", _mrp("L̂")
], note="Công thức (6): Hàm mục tiêu WCSS trong K-Means / Ward linkage và tiêu chí thông tin Bayes (BIC) đánh giá số thành phần mô hình GMM.")
equation([
    "s(i) = ", _mfrac(["b(i) − a(i)"], ["max(a(i), b(i))"]),
    ",   ",
    _mrp("ARI"), " = ", _mfrac([_mrp("RI"), " − ", _mrp("E[RI]")], ["max(", _mrp("RI"), ") − ", _mrp("E[RI]")])
], note="Công thức (7): Hệ số Silhouette s(i) đo độ chặt–tách của từng điểm và Adjusted Rand Index (ARI) chuẩn hóa độ đồng thuận giữa hai phân hoạch.")
h2("2.5. Chỉ số PAPI và thang đo")
body("Mỗi yếu tố PAPI chuẩn hóa về 1–10 điểm theo năm; chỉ tiêu thành phần có thang riêng và có thể đổi thang giữa các phiên bản (vd 5.4 đổi 0.25–2.5 → 0.33–3.33 tại 2021 khi cấu trúc chỉ tiêu thay đổi). Vì vậy sử dụng xuyên năm buộc phải kiểm tra thang từng chỉ tiêu — làm bằng audit bước nhảy trung bình năm trong scripts/data/check_data.py (ngưỡng 0.25 điểm).")


h1("CHƯƠNG 3. DỮ LIỆU VÀ TIỀN XỬ LÝ")
h2("3.1. Nguồn dữ liệu và PROVENANCE")
bullets([
    ("PAPI 2011–2024.", "14 workbook chính thức từ papi.org.vn [2]; manifest tên file + bytes + SHA-256: data/raw/papi/PROVENANCE.md. 3 file (2020/2021/2023) khớp tuyệt đối SHA-256 với gói replication Mendeley."),
    ("Mendeley replication.", "Le et al., Mendeley Data, DOI 10.17632/wbk42j9wc8.1, CC BY 4.0. Repo lưu gói gốc mendeley_replication.zip và bốn tệp dùng trực tiếp: crosswalk, centroids, panel đối chiếu, ledger hash. Nguồn và SHA-256: PROVENANCE.md."),
    ("GeoJSON tỉnh.", "Open Development Vietnam (OD Mekong), CC-BY-SA 4.0 [4]. Lưu ý: cột code có hằng 'AD01' — join bản đồ qua centroids theo province_code; 6 tên tỉnh lệch có bảng alias."),
    ("PCI 2011–2024.", "Chỉ số Năng lực cạnh tranh cấp tỉnh — VCCI – USAID: workbook + trang xếp hạng từ pcivietnam.vn (dữ liệu công khai, ghi nguồn VCCI–USAID) [9]. Đủ 63 tỉnh × 12 năm 2011–2022 = 756 ô; 2023–2024 chỉ công bố Top-30 (chỉ dùng kiểm tra phụ, cảnh báo chọn mẫu). raw: data/raw/pci/PROVENANCE.md; chuẩn hóa: data/processed/external_provenance.md."),
    ("GSO/NSO — dân số, GRDP & tỷ lệ hộ nghèo V14.47.", "PX-Web chính thức pxweb.nso.gov.vn (“Bản quyền: Không”) + Niên giám Thống kê [10]: dân số theo tỉnh đủ 882 tỉnh-năm (2 vintage — 378 dòng pxweb + 504 dòng Niên giám — giữ nguyên từng vintage, không trộn bình quân); GRDP/người 441 ô 2018–2024 (2024 = Sơ bộ); tỷ lệ hộ nghèo bảng V14.47 kết hợp NGTK 2020/2021 điền giai đoạn 2017–2019 (cùng chuẩn đa chiều, 809/819 ô cửa sổ 2012–2024; external_poverty_63.csv). Chú thích riêng chuỗi thu gom rác thải GSO (external_gso_waste_63.csv): chỉ có 305/882 ô hợp lệ (tỷ lệ thiếu 65,4% và năm 2018 trống hoàn toàn phía nguồn) nên bị loại khỏi tập mô hình và chỉ nêu làm lý do loại trừ biến."),
    ("OD Mekong — Health Facilities 2020.", "2.169 điểm cơ sở y tế các nước Mekong (ODbL) [11]; 423 điểm rơi vào Việt Nam qua point-in-polygon với GeoJSON 63 tỉnh; 10 tỉnh không có điểm cơ sở y tế trong nguồn; số 0 chỉ là số điểm quan sát được, không khẳng định địa phương thực tế không có cơ sở y tế."),
    ("World Bank WDI.", "4 chỉ số vĩ mô quốc gia VNM 2010–2024, CC BY 4.0 [12] — dùng làm bối cảnh, không phải feature cấp tỉnh."),
    ("Bảng master nối nguồn.", "scripts/data/build_external_master.py nối panel PAPI + các nguồn trên theo khóa (papi_province_code, year) — validate one-to-one giữ đúng 882 dòng, cột mask thiếu tường minh từng nguồn (PCI 816/882; dân số 882/882; GRDP 441/882; y tế 63/882; rác thải 305/882, trống hoàn toàn 2018), không nội suy: data/processed/external_master_63_2011_2024.csv (882×59)."),
])
body('Báo cáo tường thuật PAPI 2024 nêu khảo sát 18.894 người dân ở 61 tỉnh, thành phố (trang 10), trong khi panel của repo này là workbook 63 tỉnh theo câu “toàn bộ 63 tỉnh/thành phố từ năm 2011” (trang 15; data/raw/papi/PROVENANCE.md).')
h2("3.2. Parse và xây panel")
bullets([
    ("2011–2019.", "sheet ĐẦU TIÊN (tên khác nhau từng năm: '2011- PAPI ALL Dimensions ', '2018PAPI-ALLDimentions', '2019PAPI_Dims_Sub-dims_ENG'…); tỉnh là hàng; 6 chiều (2011–2017) hoặc 8 chiều (2018–2019)."),
    ("2020–2024.", "ma trận chuyển vị; header 2 dòng (Mã tỉnh dòng 1, tên tỉnh dòng 2, dữ liệu từ dòng 3); chọn sheet <năm>…VIE_ENG khớp đầu tiên; sheet trùng byte-identical (vd '2022_VIE_ENG (2)') không bị cộng dồn."),
    ("Chuẩn hóa tên tỉnh.", "bỏ khoảng trắng/gạch nối + lowercase; alias TT-Hue→Thua Thien Hue; Ba Ria-Vung Tau khớp crosswalk qua chuẩn hóa; assert đủ 63 mã/năm."),
    ("0.0 → NaN.", "PAPI mã hóa “không đủ dữ liệu” bằng 0.0 ở một số năm; pipeline quy chính xác 109 ô điểm 0.0 về NaN theo quy ước Mendeley (kết hợp thiếu cấu trúc ngoài cửa sổ tạo tổng 4.649/32.634 ô thiếu); đối chiếu chéo lệch 0.0."),
])
h2("3.3. Chất lượng dữ liệu")
body(f"Panel cuối: 882 hàng × 41 cột (province_code, province_ascii/vi, year, d1–d8 + 29 sub-dim); 39 cột số; 882 hàng = 63 tỉnh × 14 năm (đủ 63 tỉnh ở cấp hàng). Theo điểm có đủ hai chỉ tiêu pipeline (sd_4_2 × sd_6_1), 6 năm thiếu 1–3 tỉnh: 2014/2018: 61, 2021: 60, 2022/2023/2024: 61 (2021 nằm trong cửa sổ validation của sweep). Thiếu nhiều nhất: các chỉ tiêu d7/d8 (~51%, chỉ có từ 2018), sd_8_3 (58%), sd_2_4 (51%). check_data.py in PASS — PASS chỉ xác nhận shape ≥ 500 hàng × ≥ 10 cột theo yêu cầu môn, kèm danh sách audit thang đo (tóm tắt tại Bảng {TABLE_NO[0] + 1}).")
table(["Tiêu chí yêu cầu", "Kết quả"], [
    ["≥ 500 hàng", "882 (63 × 14 năm)"],
    ["≥ 10 cột (tổng / số)", "41 tổng / 39 cột số"],
    ["Đối chiếu chéo Mendeley", f"max |diff| = 0.0 ({MENDELEY_OVERLAP_TXT} so sánh trên 8 chiều)"],
    ["Tên tỉnh 63/63 mỗi năm", "Đạt (assert trong parser)"],
], widths=[8.0, 8.0], caption=tbl_caption("Kiểm chứng chất lượng dữ liệu"))
h2("3.4. Rà soát thang đo xuyên năm")
body("Nhóm đánh dấu 23/37 chỉ tiêu có chênh lệch trung bình giữa hai năm liền kề vượt 0,25 điểm. Đối chiếu workbook cho thấy sd_5_1, sd_5_3 và sd_5_4 đổi từ thang 0,25–2,5 sang 0,33–3,33 vào năm 2021. Với sd_2_1, mức tăng 1,355 điểm vào năm 2018 là dấu hiệu cần kiểm tra thêm. Các workbook đối chiếu quanh năm 2021 ghi cùng khoảng điểm cho sd_3_2 (0,33–3,33) và sd_6_4 (0,25–2,5). Cùng khoảng điểm vẫn cần đối chiếu nội dung chỉ tiêu và cách khảo sát khi so sánh qua các năm.")
body("Nhóm dùng tám chỉ tiêu đã đối chiếu khoảng điểm để tạo các cặp ứng viên STING và làm đầu vào cho mô hình hồi quy bổ trợ. Phân tích STING chính sử dụng chỉ tiêu 4.2 Kiểm soát tham nhũng trong cung ứng dịch vụ công và 6.1 Y tế công lập. Bảng metadata ở data/processed/papi_panel_scale_metadata.csv ghi các khoảng điểm và nguồn đối chiếu.")
h2("3.5. Kiểm tra quy trình tiền xử lý")
body(f"Quy trình gồm làm sạch dữ liệu, tích hợp theo khóa và biến đổi / chuẩn hóa chỉ tiêu (triển khai thành mô-đun src/preprocessing.py với PREPROCESSING_PIPELINE 6 bước có kiểm thử đơn vị và minh họa trực quan trong notebook Nhom15_TienXuLy_PAPI.ipynb, đồng thời được gọi trực tiếp trong notebook chính Nhom15_STING_PAPI.ipynb). Bước làm sạch kiểm tra trùng khóa đầu tiên, giá trị thiếu, tính nhất quán và đánh dấu ngoại lai ở cuối bước làm sạch. Bước tích hợp kiểm tra khóa nối và số dòng sau khi ghép. Bảng kiểm tra đọc từ results/preprocessing_audit.csv, sinh bởi scripts/data/preprocessing_audit.py (xem Bảng {TABLE_NO[0] + 1}). Giá trị thiếu được giữ là NaN; chỉ các dòng đủ đặc trưng mới được đưa vào từng phép phân tích. Các ô có |z|>3 được đánh dấu để khảo sát và vẫn giữ trong panel. Cờ ngoại lai z-score và nhãn nhiễu STING là hai quy tắc khác nhau: điểm chỉ nhận nhãn −1 khi không thuộc ô dày hoặc nằm ngoài vùng lưới đã học.")
table(
    ["Giai đoạn", "Test", "Kết quả", "Quyết định"],
    PREPROCESSING_AUDIT_TABLE,
    widths=[3.0, 3.4, 4.8, 4.8],
    caption=tbl_caption(
        "Kiểm tra quy trình tiền xử lý — nguồn: results/preprocessing_audit.csv"
    ),
)
h2("3.6. Quyết định tiền xử lý và giới hạn")
body(
    "Tóm tắt các quyết định xử lý dựa trên kết quả kiểm tra và giới hạn thiết kế liên quan baseline "
    "học phần — số đo trong cột giữa trích từ results/preprocessing_audit.md và "
    f"results/course_supervised_baselines.md; chi tiết từng quyết định tổng hợp trong Bảng {TABLE_NO[0] + 1}."
)
table(
    ["Quyết định", "Số đo", "Lý do"],
    [
        [
            "Không nội suy ô thiếu",
            "109 ô 0.0→NaN; 4.284/4.649 ô thiếu ngoài cửa sổ cột",
            "Thiếu là cấu trúc (chỉ tiêu chưa thu thập trong năm); điền giả định làm sai ý nghĩa "
            "điểm PAPI — chỉ loại dòng bằng dropna khi ghép cặp feature.",
        ],
        [
            "Giữ ngoại lai, không xóa",
            "122 ô |z|>3 (0,4%); 7/808 trên cặp 4.2–6.1 (2011–2023)",
            "Điểm khảo sát hợp lệ [0,25; 2,5]; thực nghiệm xóa 7 dòng |z|>3 (808→801) làm co hộp lưới "
            "khiến nhiễu STING tăng 19,6% → 24,6% (197/801) thay vì giảm.",
        ],
        [
            "Scaler + STING chỉ fit ≤2023",
            "Δmean=0, Δscale=0 (khớp JSON ≤2023)",
            "Chống rò rỉ: năm 2024 chỉ transform/predict; fit thêm 2024 đổi mean (Δmean=0,011456) "
            "và không khớp tham số đóng băng.",
        ],
        [
            "Pseudo-label ≠ bán giám sát",
            "Nhãn vùng dày (1) / ngoại vi (0) do STING",
            "Nhãn là nhãn cụm do mô hình sinh, không phải nhãn khảo sát và không phải bài toán "
            "bán giám sát (học từ tập nhãn + tập không nhãn song song); mục 5.6 chỉ đối chứng độ "
            "khớp với nhãn lưới.",
        ],
        [
            "Chọn classifier theo macro-F1 CV",
            "Holdout 2023→2024: lớp 0 = 11, lớp 1 = 48 tỉnh",
            "Mất cân bằng lớp trên một năm đánh giá — accuracy dễ theo đa số; macro-F1 cân hai lớp khi "
            "so sánh classifier học phần (không dùng năm 2024 để chọn siêu tham số trong mã nguồn).",
        ],
    ],
    widths=[3.6, 4.4, 7.0],
    caption=tbl_caption(
        "Quyết định tiền xử lý, chống rò rỉ và giới hạn pseudo-label / đánh giá"
    ),
)
_sens_a_std = {r["model"]: float(r["cv_std"]) for r in PREPROC_SENS_ROWS if r["variant"] == "A"}
_sens_deltas = [float(r["delta_vs_A"]) for r in PREPROC_SENS_ROWS if r["variant"] != "A"]
h2("3.7. Thử nghiệm độ nhạy tiền xử lý")
body(
    "Để kiểm chứng quyết định giữ thiếu (dropna) và giữ nguyên điểm ngoại lai ở mục 3.6 "
    "ảnh hưởng đến kết quả mô hình ở mức nào, nhóm chạy đối chiếu ba biến thể bằng "
    "scripts/data/preprocessing_sensitivity.py trên cùng chuỗi CV expanding-origin "
    "2017–2022 và holdout 2024: (A) dropna mặc định; (B) SimpleImputer(median) điền chỉ "
    "tiêu PAPI bên trong từng fold train, không rò rỉ test; (C) TrainFoldWinsorizer kẹp "
    f"giá trị |z| > 3 theo mean/std của fold train. Chênh lệch CV giữa các biến thể chỉ "
    f"từ {_dec(min(_sens_deltas), 3)} đến {_dec(max(_sens_deltas), 3)} "
    "(nhỏ hơn hẳn độ lệch chuẩn giữa các fold CV của biến thể A trên mọi mô hình: "
    f"Ridge {_dec(_sens_a_std['ridge'], 3)}, "
    f"Logistic Regression {_dec(_sens_a_std['logistic regression'], 3)}, "
    f"Gaussian Naive Bayes {_dec(_sens_a_std['gaussian naive bayes'], 3)}; chi tiết xem Bảng {TABLE_NO[0] + 1})."
)
table(
    ["Nhánh / Mô hình", "Biến thể", "n", "CV mean ± std", "Δ vs A", "Holdout", "Kết luận"],
    PREPROC_SENS_TABLE,
    widths=[3.6, 1.3, 1.1, 3.2, 1.6, 1.7, 3.5],
    caption=tbl_caption(
        "Độ nhạy của hồi quy Ridge (R²) và phân loại học phần (Macro-F1) theo phương án tiền xử lý — nguồn: results/preprocessing_sensitivity.csv"
    ),
)


h1("CHƯƠNG 4. PHƯƠNG PHÁP")
h2("4.1. Cấu hình STING và quy trình chọn train-only")
body(f"Bước chọn cấu hình xét 28 cặp từ tám chỉ tiêu thành phần đã đối chiếu khoảng điểm và tám cấu hình lưới ({SWEEP_CONFIG_TXT}), tổng cộng 224 tổ hợp. Đây là danh sách ứng viên đã định nghĩa trong mã nguồn, không phải toàn bộ tích Descartes của các tham số. Nhóm không đưa d1–d6 vào phép quét vì chưa xác lập tính tương đương xuyên năm của các điểm tổng hợp 1–10. Allowlist dùng thông tin phương pháp về việc sd_5_1, sd_5_3 và sd_5_4 đổi thang năm 2021, nên cần phân biệt kiến thức nguồn này với việc ước lượng tham số từ tập huấn luyện.")
body("Với STING, mỗi ứng viên được fit trên dữ liệu đến 2020 rồi chấm tỷ lệ điểm nằm trong ô dày ở 2021–2022. Bộ lọc yêu cầu 2–6 cụm, tỷ lệ nhiễu không quá 25%, cụm lớn nhất không quá 85% toàn bộ điểm huấn luyện và tỷ lệ phủ ít nhất 75%. Tỷ trọng cụm lớn nhất ở bộ lọc này dùng mẫu số gồm cả điểm nhiễu. Phụ lục B.1 kiểm tra lại khi đổi mẫu số sang các điểm thuộc cụm và bổ sung yêu cầu kích thước cụm nhỏ nhất.")
equation([
    _msub("S", "sweep", True), " = ", _mrp("cov"), "−0,5·", _mrp("noise"), "−0,15·", _mrp("largest"),
    "−0,02·|k−3|+0,03·", _mrp("I"), "[", _mrp("stable"), "]"
], note="Công thức (8): Hàm điểm heuristic xếp hạng 4 cấu hình qua lọc trên tập giả lập tương lai 2021–2022 (không có bảo đảm tối ưu; stable = giữ nguyên k khi min_count ± 1).", compact=True)
body("Hai năm 2021–2022 cũng xuất hiện trong các lượt CV cuối của thí nghiệm phân loại nhãn lưới. Do đó, đánh giá CV của nhánh phân loại chưa độc lập hoàn toàn với việc chọn cấu hình STING; mức thiên lệch chưa được định lượng ở bước sweep và sẽ được đo bằng Nested Temporal CV trong mục 4.6 / 5.6. Nhánh hồi quy điểm chọn mô hình theo các lượt kiểm định mở rộng đến năm đích 2023. Năm 2024 được giữ ngoài bước fit và chọn tham số chính trong mã nguồn, nhưng các phân tích bổ sung trên năm này vẫn phải được đọc như nghiên cứu hồi cứu.")
body("Cấu hình lưu trong models/predict_config.json gồm sd_4_2 và sd_6_1; L = 3, factor = 4, min_count = 5, level = 2 và connectivity = 1. Tỷ lệ phủ trên 2021–2022 là 85,1%. Sau khi fit lại bằng dữ liệu đến 2023, lưới có 16 × 16 ô ở mức phân cụm. Đưa hai điểm PAPI đã quan sát năm 2024 vào lưới cho 48/61 tỉnh trong vùng dày (78,7%) và 13/61 tỉnh trong ô thưa. Hai tỉnh thiếu điểm được theo dõi riêng.")
h2("4.2. Kiểm thử")
body(f"Bộ kiểm thử STING và quy trình mở rộng (tests/test_sting.py, tests/test_academic_rigor.py và các bộ test liên quan; {SUITE_OK}): kiểm tra thống kê ô khớp NumPy; phục hồi 2 Gaussian blobs với ARI ≥ 0,90; biên lưới, 1 điểm, ô rỗng; predict trước cluster hoặc sau refit chưa cluster → RuntimeError; ngoài biên → −1; save/load khôi phục chính xác nhãn; không rò rỉ dữ liệu 2024 vào bước fit đa chiều hay hiệu chỉnh xác suất. Chi tiết tóm tắt tại mục 5.9.")
h2("4.3. Baselines")
bullets([
    ("K-Means.", "k ∈ {2, 3, 4, 5}; n_init=10; seed=42. Ép mọi điểm vào cụm (không có nhiễu)."),
    ("DBSCAN.", "eps ∈ {0.2, 0.4, 0.6, 0.8, 1.0}; min_samples=5; metric n/a khi <2 cụm."),
    ("Hierarchical & GMM (Exp D).", "Agglomerative (Ward, Average, Complete, Single, k ∈ {2,3,4}) và GMM (full/diag, k ∈ {2..5}) fit trên cùng 808 dòng (≤2023), kèm đối chiếu Silhouette trên cùng tập giao (n=631/680) và 200 lần bootstrap theo tỉnh."),
    ("ARI & Metrics.", "Silhouette/DB/CH tách noise; báo cáo noise_ratio riêng; ARI so với frozen STING cả trên toàn mẫu lẫn tập giao không nhiễu."),
])
h2("4.4. Robustness đa chỉ tiêu & mở rộng STING đa chiều (QuantileSTING & Subspace CLIQUE)")
bullets([
    ("Nhánh A — PCA & Nhánh B — 8 chiều OFAT.", f"Chuẩn hóa d1–d6 trong từng năm rồi lấy PCA(2) (STING f=3 lv=2 mc=5) và nhánh 8 chiều 2018–2024 (n={N8}, L=3, f=2, mc=10, lv=1 với 3 biến thể OFAT f=3; mc=2; lv=2). Quy tắc: k≥2 & noise ≤ 50%."),
    ("Thang thưa chiều (d = 2..8).", "Đo tỷ lệ ô rỗng và tỷ lệ điểm rơi vào vùng thưa khi tăng số chiều trên 8 tiểu chỉ tiêu sàng lọc (n=808) với f=4, lv=2 (R=16 mỗi trục), minh họa lời nguyền số chiều."),
    ("QuantileSTING (src/high_dim.py).", "Biến đổi đơn điệu từng chiều dựa trên phân vị của tập huấn luyện t ≤ 2023 để cân bằng số điểm dọc mỗi trục trước khi dựng lưới đều, hiệu chuẩn min_count theo kỳ vọng n / R^d và áp dụng biên phân vị train cho holdout 2024."),
    ("Subspace CLIQUE (src/high_dim.py).", "Tìm các đơn vị 1D đạt ngưỡng mật độ τ·n trên tập train và dùng tính chất đơn điệu Apriori từ dưới lên để khai phá không gian con d=2..6D thay vì duyệt vét cạn toàn bộ không gian tích [15]."),
])
equation([
    _msub("q", "j,r"), " = ", _msub("Q", "r/R"), "({", _msubsup("x", "i,t", "(j)"), _msub("}", "t≤t₀"), "),   ",
    _mrp("dense"), "(U) ⇔ |U ∩ ", _msub("D", "train", True), "| ≥ ", _mrp("max"), "(⌈τ·", _msub("n", "train", True), "⌉, 1)"
], note="Công thức (9): Biên phân vị xác lập hoàn toàn trên train ≤2023 của QuantileSTING và tiêu chí đơn vị dày Apriori trong Subspace CLIQUE.")
h2("4.5. Dự báo hai chỉ tiêu, hồi quy 17 cấu hình, Conformal 90% & phân loại C3/C1")
bullets([
    ("Ghép cặp hai chỉ tiêu & hồi quy đơn 6.1.", "Tám chỉ tiêu ở năm t làm đầu vào (4.1–4.4, 6.1, 6.3, 1.3, 1.4). Kênh chính dự báo đồng thời sd_4_2 và sd_6_1 trên 738 cặp ≤2023 (Ridge α ∈ {0.1, 1, 10}, RF, chọn α=1.0 theo MAE CV expanding-origin [13]); kênh mở rộng Regression Deep đối chiếu 17 cấu hình trên 740 cặp đủ đích 6.1 (α=0.1 chọn theo R² CV; AR(1), OLS, Ridge, Lasso, ElasticNet, Δ6.1, Panel FE 63 tỉnh, Tree/RF/KNN/SVR/HistGB) kèm đo VIF và chỉ số điều kiện κ (Công thức 10)."),
    ("Khoảng dự báo Conformal 90% và cảnh báo giả định.", "Hiệu chỉnh nửa bề rộng q₁₋α từ phần dư tuyệt đối |y − ŷ| ngoài fold ≤2022 rồi áp cho 2024 (Công thức 11). Lưu ý phương pháp luận quan trọng: Split Conformal chuẩn dựa trên giả định tính hoán đổi (exchangeability) của các quan sát; trên dữ liệu bảng PAPI có xu hướng thời gian và tương quan nội tỉnh, giả định này bị vi phạm nhẹ, vì vậy đồ án kiểm chứng bổ sung Conformal trượt (Rolling W=2,3), trọng số hàm mũ (ExpWeighted) và Normalized/CQR ở Exp C [18]."),
    ("Phân loại vùng lưới STING (C3/C1 & 6 baseline học phần).", "Đối chiếu Naive Bayes, KNN, SVM (Linear/RBF), Decision Tree, Random Forest, Logistic Regression cùng hai biến thể cân bằng lớp C3 Random Forest (balanced) (lưu thành sup_classifier.joblib) và C1 Logistic Regression (balanced) trên cùng pseudo-label 738 cặp, sàn Majority, sàn Always-1, 200 hoán vị nhãn train và mô hình chỉ dùng biến năm (year_t / prevalence t−1)."),
])
equation([
    _mrp("β̂"), "=", _mrp("arg min"), "(",
    _msubsup(_mdelim(["y − Xβ"], "‖", "‖"), "2", "2"),
    "+α[ρ", _msub(_mdelim(["β"], "‖", "‖"), "1"), "+", _mfrac(["1−ρ"], "2"),
    _msubsup(_mdelim(["β"], "‖", "‖"), "2", "2"), "]), ",
    _msub("VIF", "j", True), "=", _mfrac("1", ["1−", _msubsup("R", "j", "2")])
], note="Công thức (10): Bài toán tối ưu điều chuẩn Ridge (ρ=0), Lasso (ρ=1), ElasticNet và hệ số phóng đại phương sai VIF chẩn đoán đa cộng tuyến nhóm tham nhũng 4.1–4.3.", compact=True)
equation([
    _msub("Ĉ", "1−α"), "(x)=[", _mrp("ŷ"), "(x)−", _msub("q", "1−α"), ",", _mrp("ŷ"), "(x)+", _msub("q", "1−α"), "], ",
    _msub("q", "1−α"), "=",
    _msub("Q", _mfrac(["⌈(", _msub("n", "cal", True), "+1)(1−α)⌉"], _msub("n", "cal", True))),
    "(", _msub(_mdelim([_msub("y", "i"), "−", _msub(_mrp("ŷ"), "i")], "|", "|"), "OOF", True), ")"
], note="Công thức (11): Khoảng Split-Conformal từ phần dư ngoài fold (giả định hoán đổi bị vi phạm nhẹ trên chuỗi bảng PAPI — kiểm chứng thêm bằng Rolling/CQR trong Exp C).", compact=True)
equation([
    "P(y = 1 | z) = ", _mfrac("1", ["1 + ", _msup("e", "−(az+b)")]),
    ",   ",
    _mrp("Macro\u2011F1"), " = ", _mfrac([_msub("F1", "0", True), " + ", _msub("F1", "1", True)], "2")
], note="Công thức (12): Xác suất hậu hiệu chỉnh Platt (học nhân quả từ logit/xác suất thô) và tiêu chí Macro-F1 cân đều hai lớp mất cân bằng.", compact=True)
h2("4.6. Thiết kế thí nghiệm kiểm chứng nghiêm ngặt Exp A–E (scripts/analysis/academic_rigor_experiments.py)")
bullets([
    ("Exp A — Nested Temporal CV.", "Chia vòng ngoài 2018..2022 (và 2019..2022): mọi bước chọn siêu tham số/cấu hình STING chỉ chạy trong vòng trong t < t_outer rồi đo lạc quan lựa chọn Δ_opt (Công thức 13)."),
    ("Exp B — Hiệu chỉnh xác suất & ngưỡng nhân quả.", "Đánh giá ROC-AUC, PR-AUC (cả lớp 0 và lớp 1), Brier, LogLoss, ECE với Platt sigmoid [19] và Isotonic trên từng fold nhân quả, kèm tìm ngưỡng τ tối ưu Macro-F1 trên OOF quá khứ để chống sụp đổ dưới trôi tỷ lệ lớp (34% → 81,4%), và đối chiếu RF n_estimators ∈ {50, 100, 300, 500}."),
    ("Exp C — Suy luận chuỗi-bảng & Rolling Conformal.", "Trên 366 cặp OOF (G=63 tỉnh), tính CR1 theo tỉnh, Wild Cluster Bootstrap (B=1.999) và Block Bootstrap theo tỉnh (B=2.000) cho ΔMAE; kiểm định phương sai thay đổi Breusch–Pagan, chuẩn Shapiro–Wilk và tự tương quan trễ bậc 1 nội tỉnh; đối chiếu Conformal trượt đa mốc 2019–2023."),
    ("Exp D — Mở rộng chuẩn hóa tập giao & ổn định cụm.", "Tính Silhouette trên đúng 631/680 điểm giao, Agglomerative 4 linkage, GMM BIC/AIC, và Bootstrap 200 lần theo tỉnh so độ giữ nhãn & ARI của STING vs Ward k=3 vs K-Means vs DBSCAN."),
    ("Exp E — Cửa sổ trượt W=3/5/7, significance_z & tốc độ query_top_down.", "Đo chuyển dịch phân phối trước/sau 2020 qua W=3/5/7, quét z_sig ∈ {1,0..3,0} và đo tốc độ cắt tỉa query_top_down (4 hộp × 3 mức confidence trên PAPI 16×16 và Synthetic 64×64)."),
])
equation([
    _mrp("ECE"), "=", _mnary("∑", "b=1", "B", [_mfrac(["|", _msub("B", "b"), "|"], "n"), "|", _mrp("acc"), "(", _msub("B", "b"), ")−", _mrp("conf"), "(", _msub("B", "b"), ")|"]),
    ", ",
    _msub("Δ", "opt", True), "=", _msub("Score", "non\u2011nested", True), "−", _msub("Score", "nested", True)
], note="Công thức (13): Sai số hiệu chỉnh kỳ vọng (ECE) đo độ tin cậy xác suất và độ lạc quan chọn tham số trong Nested Temporal CV.", compact=True)
_p47 = h2("4.7. Quy tắc hậu xử lý 4 nhóm mô tả trên 63 tỉnh")
_p47.paragraph_format.space_before = Pt(3)
_p47.paragraph_format.space_after = Pt(2)
_b47 = body("Trên kết quả gắn lưới 2024 (lưới fit ≤2023), mô-đun stakeholder_summary.py tính mốc nội bộ hoàn toàn từ 48 tỉnh Cụm 2 năm 2024 để tách 13 tỉnh ô thưa thành hai nhóm hành động mô tả (bên cạnh 48 tỉnh Cụm 2 và 2 tỉnh thiếu dữ liệu). Quy tắc này là ngưỡng phân nhóm hậu xử lý mô tả, không phải ngưỡng ngoại lai Tukey 1,5×IQR hay chuẩn đánh giá chính sách.")
_b47.paragraph_format.space_after = Pt(2)
_b47.paragraph_format.line_spacing = 1.05
equation([
    _msub("τ", "6.1", True), " = ", _msubsup("Q", "0,25", "C2", True), " − 0,5·", _msup("IQR", "C2", True), " = 1,8791",
    ",   ",
    _msub("m", "4.2", True), " = ", _msup("Med", "C2", True), "(4.2) = 1,9198"
], note="Công thức (14): Ngưỡng tách rìa dưới y tế 6.1 và trung vị tham chiếu Cụm 2 năm 2024 dùng để phân 13 tỉnh nhãn −1.", compact=True)
_p48 = h2("4.8. Suy luận bảng chuẩn hóa năm (FWL, CR1, WCR), kiểm soát FDR & Moran's I")
_p48.paragraph_format.space_before = Pt(4)
_p48.paragraph_format.space_after = Pt(2)
_b48 = body("Do cùng một tỉnh được đo lặp qua nhiều năm và chịu chung xu hướng vĩ mô, kiểm định Kruskal–Wallis/Mann–Whitney gộp thô dễ thổi phồng ý nghĩa thống kê. Mục 6.5.2 chiếu bỏ cố định năm (Year-FE) hoặc hai chiều tỉnh + năm (TWFE) bằng phép chiếu chính xác Frisch–Waugh–Lovell (Công thức 15), tính phương sai gộp 63 tỉnh Liang–Zeger CR1 kèm hệ số nở sai số chuẩn và Wild Cluster Bootstrap (Công thức 16) [16], hiệu chỉnh đa kiểm định qua Holm–Bonferroni, Benjamini–Hochberg (BH) và Benjamini–Yekutieli (BY, Công thức 17) [17], đồng thời chẩn đoán tự tương quan không gian phần dư Holdout 2024 qua Moran's I với ma trận láng giềng Queen (Công thức 18) [19].")
_b48.paragraph_format.space_after = Pt(2)
_b48.paragraph_format.line_spacing = 1.05
equation([
    "ỹ = (I − ", _msub("P", "D"), ")y,   ", "g̃ = (I − ", _msub("P", "D"), ")g,   ",
    _mrp("β̂"), " = ", _mfrac([_msup("g̃", "⊤"), "ỹ"], [_msup("g̃", "⊤"), "g̃"])
], note="Công thức (15): Phép chiếu trực giao Frisch–Waugh–Lovell loại trừ hiệu ứng cố định trước khi ước lượng chênh lệch nhóm.", compact=True)
equation([
    _msub("V̂", "CR1", True), "(", _mrp("β̂"), ") = ",
    _mfrac("G", ["G − 1"]), "·", _mfrac(["N − 1"], ["N − K"]),
    "·", _msup(_mdelim([_msup("X̃", "⊤"), "X̃"]), "−1"),
    _mdelim(_mnary("∑", "g=1", "G", [_msubsup("X̃", "g", "⊤"), _msub("û", "g"), _msubsup("û", "g", "⊤"), _msub("X̃", "g")])),
    _msup(_mdelim([_msup("X̃", "⊤"), "X̃"]), "−1")
], note="Công thức (16): Ma trận hiệp phương sai gộp theo G = 63 tỉnh Liang–Zeger CR1 điều chỉnh bậc tự do mẫu hữu hạn.", compact=True)
equation([
    _msubsup("p", "(k)", "Holm", True), " = ", _msub("max", "j≤k", True), " ", _mrp("min"), "(1, (m − j + 1)", _msub("p", "(j)"), "),   ",
    _msub("p", "(k)"), " ≤ ", _mfrac("k", ["m·c(m)"]), "α"
], note="Công thức (17): Kiểm soát FWER Holm cho 6 phép thử giả thuyết chính và ngưỡng BH (c(m)=1) / BY (c(m)=∑1/i) cho sàng lọc 383 không gian con.", compact=True)
equation([
    "I = ", _mfrac("n", _msub("S", "0")), "·",
    _mfrac(_mnary("∑", "i,j", None, [_msub("w", "ij"), "(", _msub("e", "i"), " − ē)(", _msub("e", "j"), " − ē)"]),
           _mnary("∑", "i=1", "n", ["(", _msub("e", "i"), " − ē)²"])),
    ",   ", _msub("S", "0"), " = ", _mnary("∑", "i,j", None, _msub("w", "ij"))
], note="Công thức (18): Hệ số tự tương quan không gian toàn cục Moran's I kiểm định độc lập láng giềng của phần dư dự báo 2024.", compact=True)


h1("CHƯƠNG 5. KẾT QUẢ")
h2("5.1. Kiểm chứng thuật toán trên dữ liệu giả lập")
body(f"Trên ví dụ 240 điểm từ hai nhóm Gauss, cài đặt thu được 2 cụm, ARI 0,950 và 2,5% nhiễu (Hình {FIG_NO[0] + 1}). Kết quả kiểm chứng hành vi trên ví dụ này; các kiểm tra thống kê ô, biên lưới và lưu/nạp mô hình được đánh giá riêng bằng bộ kiểm thử.")
figure("00_synthetic_sting.png", "Demo STING trên dữ liệu giả lập — blobs 2 cụm (ARI = 0.950)", 11)

h2("5.2. STING theo từng năm (fit riêng từng năm)")
body(f"Với cấu hình L=2, factor=3, min_count=3 và phân cụm ở mức 1, các năm trong Bảng {TABLE_NO[0] + 1} đều cho một cụm. Đây là kết quả của hai chỉ tiêu dưới cấu hình đang xét, không chứng minh toàn bộ PAPI đồng nhất. Hình {FIG_NO[0] + 1} minh họa rằng thay đổi cấu hình trên cùng dữ liệu năm 2023 có thể cho số cụm khác.")
table(["Năm", "n", "k", "noise", "Kích thước cụm (giảm dần)"], PER_YEAR_TABLE,
      widths=[1.6, 1.6, 1.2, 1.6, 6.0],
      caption=tbl_caption(
          "STING theo từng năm (lưới L=2 f=3 mc=3, within-year z) — sinh từ results/per_year.csv"
      ))
_FIRST_REAL_FIG_NO = figure("sting_first_real.png", "Hai cấu hình lưới và ngưỡng số điểm trên PAPI năm 2023", 15.5)

h2("5.3. Đối chứng STING, K-means, DBSCAN, Hierarchical / GMM & nội bộ STING")
body("Phân tích chính dùng 808 quan sát đủ hai chỉ tiêu sd_4_2 và sd_6_1 giai đoạn 2011–2023, chuẩn hóa bằng thống kê của chính giai đoạn này. STING cho 3 cụm với kích thước 629, 16 và 5 điểm, cùng 19,6% nhiễu. Cụm lớn chứa 629/650 điểm đã vào cụm, tương đương 96,8%. Hai cụm nhỏ chỉ có điểm thuộc giai đoạn 2011–2018. Thí nghiệm bất biến trên toàn bộ 869 điểm đủ hai chỉ tiêu 2011–2024 xác nhận 869/869 điểm (100%) giữ nguyên tuyệt đối chỉ số ô lưới 16×16 và nhãn cụm STING sau phép chuẩn hóa z-score từng chiều (Công thức 5), trong khi K-Means k=2 đổi 68/869 nhãn sau ghép tên cụm.")
comparison_rows = []
for metric in CLUSTER_METRICS:
    if metric["scope"] == "pooled 2011-2023":
        method = metric["method"].replace("STING (frozen)", "STING").replace("k-means", "K-means")
        comparison_rows.append([
            method, metric["k"], _pct(metric["noise_ratio"]).replace(".", ","),
            _f3(metric["silhouette"]).replace(".", ","),
            _f3(metric["davies_bouldin"]).replace(".", ","),
            _f3(metric["ari_vs_sting"]).replace(".", ",") if metric["ari_vs_sting"] else "—",
        ])
table(["Phương pháp", "Số cụm", "Nhiễu", "Silhouette", "Davies–Bouldin", "ARI với STING"],
      comparison_rows, widths=[4.1, 1.7, 1.8, 2.4, 3.1, 3.0],
      caption=tbl_caption("So sánh phân hoạch trên dữ liệu PAPI 2011–2023"))
_u_com = RIGOR["unsup_com"]
_u_agg = RIGOR["unsup_agg"]
_u_gmm = RIGOR["unsup_gmm"]
_u_boot = RIGOR["unsup_boot"]
_u_n631 = _u_com[("2011-2023 (n=808)", "STING (3/4/5/2)")]
_u_n680 = _u_com[("2011-2024 (n=869)", "STING (3/4/5/2)")]
_u_km2_808 = _u_com[("2011-2023 (n=808)", "KMeans (k=2)")]
_u_db_808 = _u_com[("2011-2023 (n=808)", "DBSCAN (eps=0.2, min_samples=5)")]
_u_ward3 = _u_agg["Agglomerative ward (k=3)"]
_u_avg3 = _u_agg["Agglomerative average (k=3)"]
_u_sgl2 = _u_agg["Agglomerative single (k=2)"]
_u_gmm2 = _u_gmm["GMM full (k=2)"]
_u_gmm3 = _u_gmm["GMM full (k=3)"]
_u_bst = _u_boot["STING (3/4/5/2)"]
_u_bwd = _u_boot["Agglomerative Ward (k=3)"]
_u_bkm2 = _u_boot["KMeans (k=2)"]
body(
    f"K-means với k = 2 có silhouette {_f3(_u_km2_808['silhouette_own']).replace('.', ',')} trên 808 điểm; STING đạt {_f3(_u_n631['silhouette_own']).replace('.', ',')} trên 650 điểm thuộc cụm và DBSCAN (eps = 0,2) đạt {_f3(_u_db_808['silhouette_own']).replace('.', ',')} trên 693 điểm (Bảng {TABLE_NO[0]}). "
    f"Để đối chiếu trên cùng mẫu số (Exp D, results/rigor_unsupervised_baselines.csv), tính lại Silhouette trên cùng tập giao được cả STING và DBSCAN gán cụm (n = {_u_n631['n_common']} với 2011–2023; n = {_u_n680['n_common']} với 2011–2024): "
    f"STING = {_f3(_u_n631['silhouette_common']).replace('.', ',')}, K-means k=2 = {_f3(_u_km2_808['silhouette_common']).replace('.', ',')}, Agglomerative Ward k=3 = {_f3(_u_ward3['silhouette_own']).replace('.', ',')} (cùng giao: {_f3(_u_com[('2011-2023 (n=808)', 'Agglomerative Ward (k=3)')]['silhouette_common']).replace('.', ',')}), GMM full k=3 = {_f3(_u_gmm3['silhouette_own']).replace('.', ',')} (BIC = {_dec(float(_u_gmm3['bic']), 2)}), DBSCAN = {_f3(_u_db_808['silhouette_common']).replace('.', ',')}. "
    f"ARI STING–DBSCAN là {_f3(_u_db_808['ari_full_vs_sting']).replace('.', ',')} trên toàn bộ 808 điểm (kể cả −1) và {_f3(_u_db_808['ari_nonnoise_vs_sting']).replace('.', ',')} trên 631 điểm giao."
)
body(
    f"Thử nghiệm mở rộng Exp D trên Hierarchical Clustering và GMM (Bảng {TABLE_NO[0] + 1}) làm rõ bản chất mật độ lệch của PAPI: Single linkage (k=2: {_u_sgl2['sizes_top5']}) và Average linkage (k=3: {_u_avg3['sizes_top5']}) đều biểu hiện hiệu ứng dây xích cực mạnh gom gần như toàn bộ điểm vào 1 khối, còn GMM full k=2 tối ưu cả BIC ({_dec(float(_u_gmm2['bic']), 2)}) lẫn AIC ({_dec(float(_u_gmm2['aic']), 2)}, Silh. {_f3(_u_gmm2['silhouette_own']).replace('.', ',')}). "
    f"Đặc biệt, khi lấy mẫu lặp có hoàn lại 200 lần theo từng tỉnh (giữ cấu hình cố định), STING (3/4/5/2) đạt tỷ lệ giữ nhãn {_dec(float(_u_bst['retention_mean']), 4)} (CI95 [{_dec(float(_u_bst['retention_ci95_lo']), 4)}; {_dec(float(_u_bst['retention_ci95_hi']), 4)}]; ARI = {_dec(float(_u_bst['ari_full_vs_sting']), 4)}) — vượt rõ rệt Agglomerative Ward k=3 ({_dec(float(_u_bwd['retention_mean']), 4)}, ARI = {_dec(float(_u_bwd['ari_full_vs_sting']), 4)}) và K-Means k=2 ({_dec(float(_u_bkm2['retention_mean']), 4)})."
)
_unsup_ext_rows = []
for _m_lbl, _rec, _boot_key in (
    ("STING (3/4/5/2)", _u_n631, "STING (3/4/5/2)"),
    ("KMeans (k=2)", _u_km2_808, "KMeans (k=2)"),
    ("DBSCAN (eps=0,2)", _u_db_808, "DBSCAN (eps=0.2, min_samples=5)"),
    ("Agglomerative Ward (k=3)", _u_com[("2011-2023 (n=808)", "Agglomerative Ward (k=3)")], "Agglomerative Ward (k=3)"),
    ("GMM full (k=3)", _u_com[("2011-2023 (n=808)", "GMM full (k=3)")], None),
):
    _br = _u_boot.get(_boot_key) if _boot_key else None
    _unsup_ext_rows.append([
        _m_lbl,
        _rec["k"],
        _rec["sizes_top5"],
        _f3(_rec["silhouette_own"]).replace(".", ","),
        _f3(_rec["silhouette_common"]).replace(".", ","),
        "—" if _rec["ari_full_vs_sting"] in ("", "1.0") and _m_lbl.startswith("STING") else _f3(_rec["ari_full_vs_sting"]).replace(".", ","),
        "—" if _br is None else f"{_dec(float(_br['retention_mean']), 4)} / {_dec(float(_br['ari_full_vs_sting']), 4)}",
    ])
table(
    ["Phương pháp (2011–2023, n=808)", "k", "Cỡ cụm", "Silh. riêng", "Silh. giao (n=631)", "ARI vs STING", "Boot200 (Giữ nhãn / ARI)"],
    _unsup_ext_rows,
    widths=[3.8, 0.8, 2.5, 1.55, 2.1, 1.75, 3.3],
    caption=tbl_caption("Đối chứng tập giao n=631, Hierarchical / GMM và Bootstrap 200 tỉnh (Exp D — results/rigor_unsupervised_baselines.csv)"),
)

_sig_s = RIGOR["sig_sweep"]
_td_p95 = RIGOR["td_papi"][("tight_core", "conf=0.95")]
_td_full95 = RIGOR["td_papi"][("full_box", "conf=0.95")]
_td_s95 = RIGOR["td_64"][("tight_core", "conf=0.95")]
_td_s99 = RIGOR["td_64"][("tight_core", "conf=0.99")]
body(
    f"Về cơ chế nội bộ của STING (Exp E, results/rigor_regime_and_sting_bench.csv; tổng hợp tại Bảng {TABLE_NO[0] + 1}), quét ngưỡng heuristic significance_z từ tắt (None) qua 1,0 → 3,0 trên n=808 làm số ô dày thu hẹp đơn điệu từ 56 → 32 ô (nhiễu tăng 19,6% → 48,9%; k dao động 3 → 6 → 4), trong khi PCI Year-FE CR1 vẫn hoàn toàn không có ý nghĩa (p = {_dec(float(_sig_s['None']['pci_cr1_p']), 3)} → {_dec(float(_sig_s['3.0']['pci_cr1_p']), 3)}), xác nhận quyết định tắt significance_z trong bản chính là hợp lý. "
    f"Với query_top_down, toàn bộ 24 tổ hợp (4 hộp truy vấn × 3 mức confidence trên PAPI 16×16 và Synthetic n=5.000 lưới 64×64) đạt exact_match = 1,0 so với query_rect; ở hộp chặt tight_core (conf=0,95), cắt tỉa đạt {_pct(_td_p95['noise_or_pruned']).replace('.', ',')} (speedup {_dec(float(_td_p95['speedup']), 2)}×) trên PAPI và {_pct(_td_s95['noise_or_pruned']).replace('.', ',')} (speedup {_dec(float(_td_s95['speedup']), 2)}×; {_dec(float(_td_s99['speedup']), 2)}× tại conf=0,99) trên 64×64, còn trên full_box mất lợi thế ({_dec(float(_td_full95['speedup']), 2)}×) do duyệt đủ nút cha mà không cắt được nhánh."
)
_sig_rows = []
for _zp in ("None", "1.0", "2.0", "2.5", "3.0"):
    _sr = _sig_s[_zp]
    _sig_rows.append([
        f"z_sig = {_zp}",
        str(int(float(_sr["k_or_dense"]))),
        str(int(float(_sr["mae"]))),
        _pct(_sr["noise_or_pruned"]).replace(".", ","),
        _dec(float(_sr["pci_cr1_p"]), 4),
    ])
table(
    ["Cấu hình significance_z / Query", "k", "Số ô dày", "Nhiễu", "PCI p CR1"],
    _sig_rows + [[
        "query_top_down (tight_core, conf=0,95)",
        "exact 1,0",
        "31/152 (PAPI) | 273/1.583 (64×64)",
        f"Cắt {_pct(_td_p95['noise_or_pruned']).replace('.', ',')} | {_pct(_td_s95['noise_or_pruned']).replace('.', ',')}",
        f"Speedup {_dec(float(_td_p95['speedup']), 2)}× | {_dec(float(_td_s95['speedup']), 2)}×",
    ]],
    widths=[4.6, 1.5, 3.6, 3.2, 2.9],
    caption=tbl_caption("Kiểm chứng ngưỡng significance_z và hiệu năng truy vấn phân cấp query_top_down (Exp E — results/rigor_regime_and_sting_bench.csv)"),
)

h3("5.3.1. Phân tích chuyên sâu không gian 2 chiều (4.2 × 6.1): dịch pha lưới, liên thông 4/8 hướng, Joint 2D Conformal và quỹ đạo 63 tỉnh")
_s2d_by = {(r["section"], r["param_or_model"]): r for r in STING_2D_ROWS}
_s2d_gs = next(r for r in STING_2D_ROWS if r["section"] == "grid_shift_summary" and r["subgroup"] == "15_shifted_origins")
_s2d_c1 = _s2d_by[("connectivity_mc_sweep", "mc=5, conn=1 (4-huong)")]
_s2d_c2 = _s2d_by[("connectivity_mc_sweep", "mc=5, conn=2 (8-huong)")]
_s2d_d42 = _s2d_by[("sd_4_2_regression_deep", "Sai phân Δ4.2 (Ridge alpha=50)")]
_s2d_r42 = _s2d_by[("sd_4_2_regression_deep", "Ridge (alpha=1.0, chính thức 2D)")]
_s2d_hgb = _s2d_by[("sd_4_2_regression_deep", "HistGradientBoosting (max_depth=3)")]
_s2d_bonf = next(r for k, r in _s2d_by.items() if k[0] == "joint_2d_conformal_90" and k[1].startswith("Bonferroni"))
_s2d_mahal = next(r for k, r in _s2d_by.items() if k[0] == "joint_2d_conformal_90" and k[1].startswith("Mahalanobis"))
_s2d_qpp = _s2d_by[("trajectories_quadrant_2d", "Cải thiện kép (+,+)")]
_s2d_qpm = _s2d_by[("trajectories_quadrant_2d", "Tăng 4.2 / giảm 6.1 (+,−)")]
_s2d_qmm = _s2d_by[("trajectories_quadrant_2d", "Suy giảm kép (−,−)")]
_s2d_qmp = _s2d_by[("trajectories_quadrant_2d", "Giảm 4.2 / tăng 6.1 (−,+)")]
_s2d_area_ratio = float(_s2d_mahal["metric_2"]) / float(_s2d_bonf["metric_2"])
_s2d_area_save = 1.0 - _s2d_area_ratio

body(
    f"Để kiểm chứng độ bền nội tại và khai thác đồng thời hai trục của cấu hình chính 2D (sd_4_2 × sd_6_1), nghiên cứu bổ sung bốn thực nghiệm hoàn toàn không rò rỉ holdout 2024 (scaler, biên lưới, hồi quy và Conformal chỉ khớp trên ≤ 2023 / OOF ≤ 2022; tổng hợp tại Bảng {TABLE_NO[0] + 1} và Hình {FIG_NO[0] + 1}): "
    f"(1) Khi dịch pha gốc lưới 16×16 qua 15 tổ hợp (dx, dy) ∈ {{0,25; 0,50; 0,75}} bước ô, phân bố cụm giữ ARI trung bình {_dec(float(_s2d_gs['metric_1']), 4)} (nhỏ nhất {_dec(float(_s2d_gs['metric_5']), 4)}), độ phủ holdout 2024 trung bình {_pct(_s2d_gs['metric_2']).replace('.', ',')} và tỷ lệ đồng thuận nhị phân trong/ngoài vùng dày năm 2024 tối thiểu {_pct(_s2d_gs['metric_4']).replace('.', ',')}, xác nhận cấu trúc 1 lõi chi phối + dải ô thưa không phải tạo tác đặt vạch lưới. "
    f"(2) Nới điều kiện liên thông từ kề 4 hướng sang kề 8 hướng tại ngưỡng chuẩn mc=5 hợp nhất ba cụm (k = 3 → 1, ARI = {_dec(float(_s2d_c2['metric_4']), 4)}) mà vẫn giữ nguyên 19,6% nhiễu và 78,7% độ phủ 2024. "
    f"(3) Hồi quy đơn chỉ tiêu sd_4_2 qua 13 cấu hình (n_train = 738, holdout = 59) cho thấy biến này mang quán tính tự hồi quy yếu hơn nhiều so với 6.1: sai phân Δ4.2 Ridge (α=50) đạt CV R² tốt nhất trong nhóm tuyến tính ({_dec(float(_s2d_d42['metric_1']), 4)}, HO MAE {_dec(float(_s2d_d42['metric_2']), 4)}, CR1 p = {_dec(float(_s2d_d42['p_value']), 5)}), còn HistGradientBoosting đạt HO MAE {_dec(float(_s2d_hgb['metric_2']), 4)} (HO R² = {_dec(float(_s2d_hgb['metric_3']), 3)}) so với Ridge α=1,0 (HO MAE {_dec(float(_s2d_r42['metric_2']), 4)}). "
    f"(4) Trên mặt phẳng dự báo đồng thời 2D (cal = 364 OOF ≤ 2022), phần dư OOF giữa sd_4_2 và sd_6_1 có tương quan thuận r = +0,4793 (p = 2,62e-22), giúp vùng elip Mahalanobis Joint 2D Conformal 90% đạt độ phủ thực tế 2024 {_pct(_s2d_mahal['metric_1']).replace('.', ',')} (58/59 tỉnh) với diện tích {_dec(float(_s2d_mahal['metric_2']), 4)} — thu gọn {_pct(_s2d_area_save).replace('.', ',')} so với hộp Bonferroni ({_dec(float(_s2d_bonf['metric_2']), 4)}, phủ {_pct(_s2d_bonf['metric_1']).replace('.', ',')}). Ngoài ra, đối chiếu quỹ đạo 2D 63 tỉnh (2011–13 → 2022–24) ghi nhận {int(float(_s2d_qpp['n_eval']))}/63 tỉnh thuộc nhóm cải thiện kép (+,+), {int(float(_s2d_qpm['n_eval']))} tỉnh tăng 4.2 / giảm 6.1 (+,−), {int(float(_s2d_qmm['n_eval']))} tỉnh suy giảm kép (−,−) (Long An) và {int(float(_s2d_qmp['n_eval']))} tỉnh giảm 4.2 / tăng 6.1 (−,+) (Tiền Giang)."
)

_s2d_table_rows = [
    ["Dịch pha lưới 16×16 (15 pha khác 0)", "k ∈ [2..4]", f"ARI TB {_dec(float(_s2d_gs['metric_1']), 4)} (min {_dec(float(_s2d_gs['metric_5']), 4)})", f"Phủ 24 TB {_pct(_s2d_gs['metric_2']).replace('.', ',')}; đồng thuận ≥ {_pct(_s2d_gs['metric_4']).replace('.', ',')}"],
    ["Liên thông 4 hướng vs 8 hướng (mc=5)", f"{int(float(_s2d_c1['k_or_dense']))} → {int(float(_s2d_c2['k_or_dense']))}", f"ARI = {_dec(float(_s2d_c2['metric_4']), 4)}", "Giữ nguyên 19,6% nhiễu & 78,7% phủ 2024"],
    ["Hồi quy sd_4_2: Δ4.2 Ridge α=50 / HistGB", "n=738; ho=59", f"CV R² {_dec(float(_s2d_d42['metric_1']), 4)} | HistGB HO {_dec(float(_s2d_hgb['metric_2']), 4)}", f"Δ4.2 CR1 p = {_dec(float(_s2d_d42['p_value']), 5)} vs Ridge α=1,0 p = {_dec(float(_s2d_r42['p_value']), 5)}"],
    ["Joint 2D Conformal: Bonferroni vs Elip Mahalanobis", "cal=364; ho=59", f"Phủ {_pct(_s2d_bonf['metric_1']).replace('.', ',')} vs {_pct(_s2d_mahal['metric_1']).replace('.', ',')}", f"Diện tích {_dec(float(_s2d_mahal['metric_2']), 4)} = {_dec(_s2d_area_ratio, 3)}× Bonferroni (tiết kiệm {_pct(_s2d_area_save).replace('.', ',')})"],
    ["Quỹ đạo 2D 63 tỉnh (2011–13 → 2022–24)", f"4 góc phần tư ({len(STING_2D_TRAJ_ROWS)} tỉnh)", f"{int(float(_s2d_qpp['n_eval']))} (+,+) · {int(float(_s2d_qpm['n_eval']))} (+,−) · {int(float(_s2d_qmm['n_eval']))} (−,−) · {int(float(_s2d_qmp['n_eval']))} (−,+)", "Quảng Ninh/Bắc Ninh/Hải Phòng dẫn đầu (+,+); Long An (−,−)"],
]
table(
    ["Trụ cột phân tích 2D (sd_4_2 × sd_6_1)", "Cỡ mẫu / Trạng thái", "Chỉ số chính", "Kết luận định lượng (zero-leakage)"],
    _s2d_table_rows,
    widths=[4.4, 2.3, 4.1, 5.0],
    caption=tbl_caption("Tổng hợp bốn trụ cột kiểm chứng chuyên sâu không gian STING 2 chiều 4.2 × 6.1 (results/sting_2d_deep_dive.csv & sting_2d_trajectories_63.csv)"),
)
figure("sting_2d_deep_dive.png", "Phân tích chuyên sâu STING 2 chiều (4.2 × 6.1): dịch pha lưới 16×16, liên thông 4/8 hướng, Joint 2D Conformal 90% và quỹ đạo 63 tỉnh 2011–2024", 15.2)

h2("5.4. Robustness và mở rộng STING đa chiều (QuantileSTING & Subspace CLIQUE)")
body(f"PCA d1–d6 (trong-năm z, n={R_PCA['n']}): 2 thành phần đầu giữ {_pct(R_PCA['explained_var_total'])} phương sai; STING trên không gian PCA → k={R_PCA['k']}, nhiễu {_pct(R_PCA['noise_ratio'])}, ARI vs 2D = {R_PCA['ari_vs_2d']} — chưa phát hiện nhiều cụm dưới cấu hình này. Nhánh 8 chiều (2018–2024, n={N8}) được đánh giá bằng OFAT: mỗi lần thay đổi một tham số so với cấu hình gốc (L=3 f=2 mc=10 lv=1): gốc → k={R_GOC['k']}, nhiễu {_pct(R_GOC['noise_ratio'])} (nhiễu > 50% → không đạt ngưỡng); đổi f=3 → k={R_F3['k']}, nhiễu {_pct(R_F3['noise_ratio'])}; đổi lv=2 → k={R_LV2['k']}, nhiễu {_pct(R_LV2['noise_ratio'])}; đổi mc=2 → k={R_MC2['k']}, nhiễu {_pct(R_MC2['noise_ratio'])} — nhánh duy nhất đạt ngưỡng k/nhiễu (k≥2 & noise ≤50%), tuy nhiên silhouette âm ({_f3(R_MC2['silhouette'])}) cho thấy mức phân tách yếu giữa hai cụm.")
_rob_rows = []
for _r in ROBUSTNESS:
    _branch = _r["branch"]
    _ev = (_r["explained_var_total"] or "").strip()
    if _ev:
        _branch += f" (EV {float(_ev) * 100:.1f}%)"
    _sil = (_r["silhouette"] or "").strip()
    _k, _noise = int(_r["k"]), float(_r["noise_ratio"])
    if _k == 0:
        _verdict = "Toàn bộ là nhiễu"
    elif _k < 2 and _noise > 0.5:
        _verdict = "1 cụm; nhiễu > 50%"
    elif _k < 2:
        _verdict = "Chỉ có 1 cụm"
    elif _noise > 0.5:
        _verdict = "Nhiễu > 50%"
    elif _sil and float(_sil) < 0:
        _verdict = "Đạt k/nhiễu; độ tách yếu"
    else:
        _verdict = "Đạt ngưỡng k/nhiễu"
    _rob_rows.append([_branch, _r["n"], _r["k"], _pct(_r["noise_ratio"]),
                      "n/a" if _sil == "" else _f3(_r["silhouette"]), _verdict])
table(["Nhánh", "n", "k", "noise", "Silh.", "Kết luận"], _rob_rows,
      widths=[6.2, 1.2, 0.9, 1.5, 1.5, 4.2],
      caption=tbl_caption(
          "Robustness đa chỉ tiêu — PCA d1–d6 và ablation OFAT 8 chiều 2018–2024 "
          "(đổi một tham số mỗi lần so với gốc; nguồn: results/robustness.csv)"
      ))
_ROBUST_TABLE_NO = TABLE_NO[0]

_hd_bm = HIGH_DIM["by_method"]
_hd_2d = _hd_bm["2D Uniform (4.2, 6.1) L=3 f=4 lv=2 mc=5 (chính thức)"]
_hd_2dq = _hd_bm["2D Quantile (4.2, 6.1) L=3 f=4 lv=2 mc=5"]
_hd_d2_f4 = _hd_bm["Thang thưa d=2 (f=4 lv=2 mc=5 (res=16))"]
_hd_d3_f4 = _hd_bm["Thang thưa d=3 (f=4 lv=2 mc=5 (res=16))"]
_hd_d4_f4 = _hd_bm["Thang thưa d=4 (f=4 lv=2 mc=5 (res=16))"]
_hd_q7 = _hd_bm["8D Quantile L=3 f=2 lv=1 mc=7 (2.2x exp)"]
_hd_q7_wy = _hd_bm["8D Quantile within-year z L=3 f=2 lv=1 mc=7"]
_hd_d8_q4 = _hd_bm["8D d1..d8 Quantile L=3 f=2 lv=1 mc=4"]
_hd_cu5 = _hd_bm["CLIQUE Uniform 5D (1.3, 4.1..4.4) tau=0.03"]
_hd_cq4 = _hd_bm["CLIQUE Quantile 4D (4.1..4.3, 6.3) tau=0.05"]
body(
    "Để giải quyết tình trạng nhiễu 60,5% ở 8 chiều đều và sụp về 1 cụm trên PCA(2) mà không làm rò rỉ năm 2024 "
    "hay thay thế cấu hình 2D đóng băng 3/4/5/2, scripts/analysis/high_dim_sting.py đối chiếu bốn hướng trên cùng "
    "tập dữ liệu (8 tiểu chỉ tiêu sàng lọc train ≤ 2023 n = 808 / holdout 2024 n = 61, cùng bộ d1–d8 n = 430): "
    f"(i) thang thưa d = 2..8 chứng minh dưới f=4 lv=2 mc=5, nhiễu nhảy từ {_pct(_hd_d2_f4['noise_ratio']).replace('.', ',')} "
    f"(d=2 trên sd_1_3+sd_1_4; {_pct(_hd_2d['noise_ratio']).replace('.', ',')} trên cặp 4.2, 6.1) lên "
    f"{_pct(_hd_d3_f4['noise_ratio']).replace('.', ',')} (d=3) và {_pct(_hd_d4_f4['noise_ratio']).replace('.', ',')} (d=4, 65.536 ô); "
    "(ii) rà soát vét cạn C(8,2)=28 cặp và C(8,3)=56 bộ ba trên ≤ 2023 xác nhận 0/28 cặp có cụm chính ≤ 90% (PAPI mang cấu trúc một vùng lõi chi phối + rìa nhỏ); "
    f"(iii) khai phá không gian con CLIQUE Apriori giữ được cấu trúc đến 5D ({_hd_cu5['cluster_sizes']}, phủ {_pct(_hd_cu5['coverage_train']).replace('.', ',')}, Silh. {_f3(_hd_cu5['silhouette_orig']).replace('.', ',')}) "
    f"và CLIQUE Quantile 4D tách 2 cực {_hd_cq4['cluster_sizes']} với Silh. {_f3(_hd_cq4['silhouette_orig']).replace('.', ',')} (chỉ phủ {_pct(_hd_cq4['coverage_train']).replace('.', ',')} cực trị); "
    f"và (iv) chia lưới thích nghi QuantileSTING cắt theo phân vị train: trên 8D sàng lọc (n = 808) với mc = 7 (2,2× kỳ vọng) tách được "
    f"k = {_hd_q7['n_clusters']} chế độ {_hd_q7['cluster_sizes']} (phủ {_pct(_hd_q7['coverage_train']).replace('.', ',')} train, {_pct(_hd_q7['holdout_2024_cov']).replace('.', ',')} holdout 2024; "
    f"PCI khử năm p = {_dec(float(_hd_q7['ext_pci_dm_p']), 4)}), đồng thời vẫn giữ k = {_hd_q7_wy['n_clusters']} {_hd_q7_wy['cluster_sizes']} "
    f"(PCI khử năm p = {_dec(float(_hd_q7_wy['ext_pci_dm_p']), 4)}) ngay cả khi chuẩn hóa within-year z để loại xu hướng năm; "
    f"còn trên đúng bộ d1–d8 giảm nhiễu xuống {_pct(_hd_d8_q4['noise_ratio']).replace('.', ',')} với Silh. dương +{_f3(_hd_d8_q4['silhouette_orig']).replace('.', ',')}. "
    f"Ngược lại, kiểm chứng trực tiếp trên lưới mịn 2D 16×16 cho thấy Quantile cắt nát cụm lõi (nhiễu {_pct(_hd_2dq['noise_ratio']).replace('.', ',')}, Silh. {_f3(_hd_2dq['silhouette_orig']).replace('.', ',')}, phủ 2024 chỉ {_pct(_hd_2dq['holdout_2024_cov']).replace('.', ',')} so với 2D đều: nhiễu {_pct(_hd_2d['noise_ratio']).replace('.', ',')}, Silh. {_f3(_hd_2d['silhouette_orig']).replace('.', ',')}, phủ 2024 {_pct(_hd_2d['holdout_2024_cov']).replace('.', ',')}), khẳng định STING 2D phải giữ lưới đều làm chuẩn chính (Hình {FIG_NO[0] + 1} và Bảng {TABLE_NO[0] + 1})."
)
figure("high_dim_sting_analysis.png", "Mở rộng STING đa chiều (PAPI 2011–2024): Thang thưa lưới, Subspace CLIQUE, Silhouette & PCI theo chế độ", 15.2)
high_dim_table = table(
    ["Cấu hình đối chiếu đa chiều", "k", "Nhiễu", "Silh.", "Phủ 2024", "p PCI (khử năm)"],
    HIGH_DIM["rows"],
    widths=[6.4, 0.9, 1.6, 1.6, 1.9, 3.1],
    caption=tbl_caption(
        "Mở rộng STING đa chiều — đối chiếu Uniform, Subspace CLIQUE và QuantileSTING (train ≤ 2023, holdout 2024; nguồn: results/high_dim_sting.csv)"
    ),
)
_HIGH_DIM_TABLE_NO = TABLE_NO[0]
for row in high_dim_table.rows:
    for cell in row.cells:
        for paragraph in cell.paragraphs:
            paragraph.paragraph_format.keep_with_next = True

h2("5.5. Dự báo hai chỉ tiêu, hồi quy 17 cấu hình và khoảng Conformal 90%")
body(f"Huấn luyện cuối dùng {FORECAST['train_pairs']} cặp lịch sử hoàn chỉnh có năm đích đến 2023. "
     f"Trong {FORECAST['forecast_count']} tỉnh có đủ tám đầu vào năm 2023, "
     f"{FORECAST['comparable_count']} tỉnh có cả hai điểm PAPI 2024 để đối chiếu. "
     "Hai chỉ tiêu đều chọn Ridge bằng MAE trung bình trong sáu lượt kiểm định lịch sử. "
     f"Hình {FIG_NO[0] + 1} và Bảng {TABLE_NO[0] + 1} so sánh trên đúng cùng tập tỉnh cho Ridge và cách giữ nguyên điểm năm 2023. "
     "Đánh giá 2024 là hồi cứu trên một năm đã có số liệu.")
figure("papi_forecast_values.png", "Dự báo và quan sát hai chỉ tiêu PAPI năm 2024", 15.0)
score_rows = []
for code, name in (("sd_4_2", "4.2 Kiểm soát tham nhũng"), ("sd_6_1", "6.1 Y tế công lập")):
    for method, model_name, cv_key in (
        ("forecast", FORECAST["selected"][code], FORECAST["selected_method"][code]),
        ("carry", "Giữ điểm 2023", "carry"),
    ):
        score = FORECAST_SCORES[code, method]
        score_rows.append([name, model_name, _dec(FORECAST["cv_mae"][code][cv_key]), _dec(score["mae"]),
                           _dec(score["rmse"]), _dec(score["bias"])])
forecast_table = table(["Chỉ tiêu", "Cách dự báo", "MAE kiểm định", "MAE 2024", "RMSE 2024", "Độ lệch TB"],
                       score_rows, widths=[3.9, 2.65, 2.45, 2.1, 2.25, 2.5],
                       caption=tbl_caption("Sai số dự báo trên cùng các tỉnh đủ hai điểm năm 2024"))
_FORECAST_TABLE_NO = TABLE_NO[0]
for row in forecast_table.rows:
    for cell in row.cells:
        for paragraph in cell.paragraphs:
            paragraph.paragraph_format.keep_with_next = True
body(f"MAE là độ lệch tuyệt đối trung bình; RMSE đặt trọng số lớn hơn lên sai số lớn. Ridge có MAE thấp hơn giữ điểm 2023 ở cả hai chỉ tiêu (với 4.2, RMSE tăng từ 0,0953 lên 0,0972 cùng độ lệch trung bình −0,0581), được trực quan hóa trên lưới tham chiếu ở Hình {FIG_NO[0] + 1}. Lưu ý đối chiếu nhất quán số liệu giữa hai nhánh hồi quy: bảng hai chỉ tiêu trên (Bảng " + str(_FORECAST_TABLE_NO) + ") cho holdout MAE 6.1 = 0,0641 (Ridge α = 1,0, chọn theo MAE CV trên 738 cặp đủ cả hai đích 4.2 và 6.1), trong khi bảng 17 cấu hình đơn mục tiêu 6.1 bên dưới (regression_deep_analysis.csv) cho holdout MAE = 0,0640 (Ridge α = 0,1, chọn theo R² CV trên 740 cặp đủ đích 6.1) — hai con số đều tái lập chính xác trên đúng tập mẫu của từng quy trình.")
figure("papi_forecast_grid.png", "Điểm dự báo và điểm quan sát năm 2024 trên cùng lưới STING", 15.2)
body(f"Trong {FORECAST['comparable_count']} tỉnh của phép so sánh dự báo, "
     f"{FORECAST['actual_outside']} tỉnh có điểm quan sát ngoài vùng dày. "
     "Dự báo điểm đưa tất cả tỉnh trong mẫu này vào cụm lớn (độ đúng cân bằng 0,50; nhận diện 0/11 tỉnh ngoài vùng dày, so với giữ điểm 2023 nhận ra 4/11 và gán nhầm 5 tỉnh). "
     f"Trên {FORECAST['scenario_count']} cặp sai số lịch sử, tỷ lệ kịch bản ngoài vùng dày cho AUC xếp hạng {_dec(FORECAST['scenario_auc'], 3)} (hồi kiểm mô tả). "
     f"Với dữ liệu quan sát năm 2024, 48/61 tỉnh vào Cụm 2 và 13 tỉnh rơi vào ô thưa (< 5 điểm tham chiếu; Bình Dương và Quảng Ninh thiếu điểm 2023 nên còn 59 tỉnh trong Bảng {TABLE_NO[0] + 1}). "
     "Truy vết cụ thể trường hợp Lạng Sơn trên cùng lưới tham chiếu: năm 2023 điểm (4.2 = 1,8798; 6.1 = 1,9251) rơi vào ô (13, 9) chỉ có 2 quan sát tham chiếu (< 5 → nhãn −1); sang năm 2024 điểm (4.2 = 1,8646; 6.1 = 1,9679) dịch về ô (12, 10) có 12 quan sát tham chiếu (≥ 5 → vào Cụm 2).")
table(["Năm 2023 / năm 2024", "Nhiễu (−1)", "Cụm lớn (2)", "Tổng"], [
    ["Nhiễu (−1)", "4", "5", "9"],
    ["Cụm lớn (2)", "7", "43", "50"],
    ["Tổng", "11", "48", "59"],
], widths=[6.4, 2.4, 2.4, 2.4],
      caption=tbl_caption("Chuyển trạng thái của 59 tỉnh đủ dữ liệu trong cả hai năm 2023 và 2024"))

_rd_by_sec = REG_DEEP["by_section"]
_rd_oof_w = _rd_by_sec[("paired_test", "OOF CV 2017–2022: Ridge vs Carry-Forward")]
_rd_ho_w = _rd_by_sec[("paired_test", "Holdout 2023→2024: Ridge vs Carry-Forward")]
_rd_conf90 = _rd_by_sec[("conformal", "Conformal 90% (OOF 2017–2022)")]
body(
    "Mở rộng đối chiếu đầy đủ cả 17 cấu hình hồi quy đơn chỉ tiêu 6.1 trên cùng 740 cặp huấn luyện (2011–2022), "
    "6 lượt CV mở rộng (2017–2022) và 59 cặp holdout (2023→2024) chứng minh tín hiệu dự báo chủ yếu đến từ "
    f"quán tính AR(1) của chính sd_6_1 (CV R² = {_dec(float(_rd_by_sec[('model_mechanism', 'AR(1) OLS (chỉ 6.1)')]['metric_primary']), 4)}; "
    f"bỏ sd_6_1 làm R² CV sụt xuống {_dec(float(_rd_by_sec[('model_mechanism', 'Ablation Ridge (7 đặc trưng, bỏ 6.1)')]['metric_primary']), 4)}). "
    f"Mô hình hóa trực tiếp sai phân Δ6.1 = y(t+1) − y(t) với phạt L2 chặt (Ridge α = 50) đạt CV R² cao nhất ({_dec(float(_rd_by_sec[('model_mechanism', 'Mô hình sai phân Δ6.1 = y(t+1)-y(t) (Ridge)')]['metric_primary']), 4)}), "
    f"và toàn bộ 5 mô hình phi tuyến (Decision Tree, Random Forest, KNN, SVR RBF, HistGB) đều đạt CV R² thấp hơn họ tuyến tính điều chuẩn (xem Hình {FIG_NO[0] + 1} và Bảng {TABLE_NO[0] + 1})."
)
figure("regression_diagnostics_deep.png", "Đối chiếu 17 cấu hình hồi quy 6.1, hệ số chuẩn hóa VIF, phần dư theo quy mô tỉnh và Conformal 90%", 15.2)
table(
    ["Cấu hình hồi quy / cơ chế (đủ 17 mô hình)", "CV R²", "CV MAE", "MAE 2024", "R² 2024"],
    REG_DEEP["rows"],
    widths=[6.8, 2.0, 2.1, 2.2, 2.1],
    caption=tbl_caption(
        "Đối chiếu đầy đủ 17 cấu hình hồi quy 6.1 và phân rã cơ chế — nguồn: results/regression_deep_analysis.csv"
    ),
)

_rg_inf = RIGOR["reg_inf"]
_rg_diag = RIGOR["reg_diag"]
_r_rc = _rg_inf[("Ridge (8F) vs Carry-Forward", "delta_mae")]
_r_pr = _rg_inf[("Panel FE vs Ridge (8F)", "delta_mae")]
_r_dr = _rg_inf[("Delta6.1 Ridge vs Ridge (8F)", "delta_mae")]
_r_er = _rg_inf[("ElasticNet (8F) vs Ridge (8F)", "delta_mae")]
_d_bp = _rg_diag[("Ridge (8F)", "bp_8f_and_normality", "oof_2017_2022")]
_d_lg = _rg_diag[("Ridge (8F)", "panel_lag1_autocorr", "oof_2017_2022")]
_cf_p = RIGOR["conf_fold24"]["Pooled_Split"]
_cf_w2 = RIGOR["conf_fold24"]["Rolling_W2"]
_cf_cqr = RIGOR["conf_sum90"]["OOF_CQR"]
_cf_p_sum = RIGOR["conf_sum90"]["Pooled_Split"]
_w_exp = RIGOR["win_24"][("expanding", "Ridge_fixed_a0.1")]
_w_w7r = RIGOR["win_24"][("rolling_W7", "Ridge_tuned")]
_w_w7e = RIGOR["win_24"][("rolling_W7", "ElasticNet_tuned")]
_bt_42 = [r for r in FW_BACKTEST_ROWS if r["target"] == "sd_4_2"]
_bt_61 = [r for r in FW_BACKTEST_ROWS if r["target"] == "sd_6_1"]
_bt42_wins = sum(str(r["forecast_beats_carry"]).lower() == "true" for r in _bt_42)
_bt61_wins = sum(str(r["forecast_beats_carry"]).lower() == "true" for r in _bt_61)
_bt42_mae_f = sum(float(r["mae_forecast"]) for r in _bt_42) / len(_bt_42)
_bt42_mae_c = sum(float(r["mae_carry"]) for r in _bt_42) / len(_bt_42)
_bt61_mae_f = sum(float(r["mae_forecast"]) for r in _bt_61) / len(_bt_61)
_bt61_mae_c = sum(float(r["mae_carry"]) for r in _bt_61) / len(_bt_61)
_bt_out_f = sum(float(r["out_recall_forecast"]) for r in _bt_61) / len(_bt_61)
_bt_out_c = sum(float(r["out_recall_carry"]) for r in _bt_61) / len(_bt_61)

body(
    f"Suy luận cặp chuỗi–bảng nghiêm ngặt (Exp C, n = {_r_rc['n']} OOF trên G = {_r_rc['g_clusters']} tỉnh; results/rigor_regression_inference_conformal.csv) sử dụng sai số chuẩn gộp tỉnh CR1 (df=62), Wild Cluster Bootstrap (B=1.999) và Block Bootstrap theo tỉnh (B=2.000) xác nhận: Ridge vượt Carry-Forward với ΔMAE = {_dec(float(_r_rc['estimate']), 6)} (p CR1 = {_dec(float(_r_rc['p_cr1']), 5)}, p WCR = {_dec(float(_r_rc['p_wcr']), 4)}, p Boot = {_dec(float(_r_rc['p_boot']), 4)}, thắng {_r_rc['fold_wins']}), trong khi Panel FE (p CR1 = {_dec(float(_r_pr['p_cr1']), 4)}), Delta6.1 (p CR1 = {_dec(float(_r_dr['p_cr1']), 4)}) và ElasticNet (p CR1 = {_dec(float(_r_er['p_cr1']), 4)}) không khác biệt có ý nghĩa so với Ridge 8 đặc trưng. "
    f"Chẩn đoán phần dư OOF Ridge không thấy vi phạm phương sai đồng nhất (Breusch–Pagan LM = {_dec(float(_d_bp['estimate']), 3)}, p = {_dec(float(_d_bp['p_iid']), 4)}) hay phân phối chuẩn (Shapiro–Wilk W = {_dec(float(_d_bp['se_cr1']), 4)}, p = {_dec(float(_d_bp['p_cr1']), 4)}), nhưng có tự tương quan âm trễ bậc 1 (r₁ = {_dec(float(_d_lg['se_iid']), 4)}, p CR1 = {_dec(float(_d_lg['p_cr1']), 4)}, biểu hiện hồi quy về trung bình). "
    f"Với khoảng dự báo Conformal 90%: bản hiệu chỉnh OOF 2017–2022 (±{_dec(float(_rd_conf90['metric_secondary']), 4)}) phủ {_pct(REG_DEEP['cov90']).replace('.', ',')} ({REG_DEEP['n_conf'] - 3}/{REG_DEEP['n_conf']}) trên 2024; cận dưới < 1,7848 phát cảnh báo {REG_DEEP['n_alert']} tỉnh và bắt trúng {REG_DEEP['n_hit']}/{REG_DEEP['n_low']} tỉnh xuống dưới ngưỡng thực tế nhưng độ chính xác cảnh báo chỉ đạt {REG_DEEP['n_hit']}/{REG_DEEP['n_alert']} ({_pct(REG_DEEP['n_hit'] / REG_DEEP['n_alert']).replace('.', ',')}) — minh họa rõ độ phủ biên không đồng nghĩa độ chính xác cảnh báo và chịu giới hạn giả định hoán đổi (exchangeability). "
    f"Chuyển sang Conformal trượt thích nghi Rolling_W2 thu hẹp bề rộng 2024 xuống {_dec(float(_cf_w2['se_iid']), 4)} (so với Pooled {_dec(float(_cf_p['se_iid']), 4)}) tại độ phủ {_pct(float(_cf_w2['estimate'])).replace('.', ',')} (cảnh báo {REG_DEEP['n_hit']}/{int(float(_cf_w2['p_wilcoxon']))}), còn OOF_CQR đạt recall cảnh báo trung bình 5 mốc cao nhất ({_dec(float(_cf_cqr['p_wcr']), 4)} vs Pooled {_dec(float(_cf_p_sum['p_wcr']), 4)}). "
    f"Phân tích chuyển dịch chế độ thời gian (Exp E & Backtest E3 6 mốc 2019–2024): trên E3, Ridge thắng MAE ở {_bt42_wins}/6 năm (4.2 TB {_dec(_bt42_mae_f, 4)} vs {_dec(_bt42_mae_c, 4)}) và {_bt61_wins}/6 năm (6.1 TB {_dec(_bt61_mae_f, 4)} vs {_dec(_bt61_mae_c, 4)}) nhưng out-recall TB chỉ {_dec(_bt_out_f, 3)} vs {_dec(_bt_out_c, 3)}; khi huấn luyện theo cửa sổ trượt W=7 (2016–2022) để lọc bớt giai đoạn đầu trước chuyển dịch 2020, sai số 2024 tiếp tục giảm từ MAE {_dec(float(_w_exp['mae']), 4)} (R² {_dec(float(_w_exp['r2']), 4)}) xuống MAE {_dec(float(_w_w7r['mae']), 4)} (R² {_dec(float(_w_w7r['r2']), 4)}) với Ridge và {_dec(float(_w_w7e['mae']), 4)} (R² {_dec(float(_w_w7e['r2']), 4)}) với ElasticNet (minh họa tổng hợp ở Hình {FIG_NO[0] + 1})."
)
figure("rigor_inference_conformal_and_sting.png", "Thí nghiệm Bổ sung C–E: suy luận CR1/Bootstrap OOF, Conformal trượt đa mốc, Bootstrap 63 tỉnh và quét STING significance_z", 15.2)

h2("5.6. So sánh các bộ phân loại nhãn lưới STING (C3/C1, 6 baseline, hiệu chỉnh & Nested CV)")
_sup_by = RIGOR["sup_by"]
_shuf = RIGOR["lbl_shuf"]
_l_yr = RIGOR["lbl_yr"]
_c_rows = []
_c_rows.append([
    "Majority (lớp đa số train)",
    "Không học feature",
    _vn(_sup_by[("classification", "majority (lớp đa số)")]["value_cv"]).replace(".", ","),
    _vn(_sup_by[("classification", "majority (lớp đa số)")]["holdout_acc"]).replace(".", ","),
    _vn(_sup_by[("classification", "majority (lớp đa số)")]["holdout_macro_f1"]).replace(".", ","),
])
_c_rows.append([
    "Always-1 (luôn đoán vùng dày)",
    "Sàn mù thời gian",
    _dec(ALWAYS1_STATS["cv_f1"], 3),
    _dec(ALWAYS1_STATS["ho_acc"], 3),
    _dec(ALWAYS1_STATS["ho_f1"], 3),
])
for r in COURSE_SUP_ROWS:
    if r["model"].startswith("majority"):
        continue
    _c_rows.append([
        r["model"],
        "GridSearch (6 baseline gốc)",
        _vn(r["value_cv"]).replace(".", ","),
        _vn(r["holdout_acc"]).replace(".", ","),
        _vn(r["holdout_macro_f1"]).replace(".", ","),
    ])
_c_rows.append([
    "C1 Logistic (balanced)",
    "Cân bằng lớp (thắng 4/6 fold)",
    _vn(_sup_by[("classification", "logistic regression (balanced)")]["value_cv"]).replace(".", ","),
    _vn(_sup_by[("classification", "logistic regression (balanced)")]["holdout_acc"]).replace(".", ","),
    _vn(_sup_by[("classification", "logistic regression (balanced)")]["holdout_macro_f1"]).replace(".", ","),
])
_c_rows.append([
    "C3 Random Forest (balanced, mô hình lưu)",
    "Cân bằng lớp (thắng 6/6 fold)",
    _vn(_sup_by[("classification", "random forest (balanced)")]["value_cv"]).replace(".", ","),
    _vn(_sup_by[("classification", "random forest (balanced)")]["holdout_acc"]).replace(".", ","),
    _vn(_sup_by[("classification", "random forest (balanced)")]["holdout_macro_f1"]).replace(".", ","),
])
table(
    ["Mô hình phân loại nhãn STING", "Nhóm / Vai trò", "Macro-F1 CV", "Accuracy 2024", "Macro-F1 2024"],
    _c_rows,
    widths=[4.4, 3.8, 2.2, 2.5, 2.6],
    caption=tbl_caption(
        "So sánh classifier học phần cùng C1/C3 (balanced), sàn Always-1 — nguồn: course_supervised_baselines.csv & supervised_metrics.csv"
    ),
)
_c_tbl_no = TABLE_NO[0]
_ncv_rf = RIGOR["ncv_clf"][("2018-2022", "RF balanced")]
_ncv_lr = RIGOR["ncv_clf"][("2018-2022", "LR balanced")]
_ncv_nb = RIGOR["ncv_clf"][("2018-2022", "GaussianNB")]
_cal_rf_un = RIGOR["cal_map"][("oof_2017_2022", "RF_bal", "uncalibrated", "fixed_0.50")]
_cal_rf_pl = RIGOR["cal_map"][("oof_2017_2022", "RF_bal", "platt", "fixed_0.50")]
_cal_rf_pt = RIGOR["cal_map"][("oof_2017_2022", "RF_bal", "platt", "causal_tau_f1")]
_cal_rf_ho = RIGOR["cal_map"][("holdout_2024", "RF_bal", "platt", "fixed_0.50")]
_cal_rfu_iso = RIGOR["cal_map"][("oof_2017_2022", "RF_unw", "isotonic", "causal_tau_f1")]
_rf50 = RIGOR["rf_rec"]["RF_n50_unweighted"]
_rf300 = RIGOR["rf_rec"]["RF_n300_unweighted"]
body(
    f"Bảng {_c_tbl_no} khẳng định vai trò quyết định của cân bằng lớp trong pipeline dự báo nhãn cụm (models/sup_classifier.joblib lưu C3 Random Forest balanced): trên 6 lượt CV 2017–2022 không cân bằng lớp, Gaussian Naive Bayes dẫn đầu mô tả (0,514), trong khi C3 đạt CV Macro-F1 = 0,524 (thắng 6/6 fold) và C1 Logistic (balanced) đạt 0,486 / holdout 74,6% Acc (F1 = 0,595). "
    f"Tuy nhiên, đối chiếu chuẩn (classifier_label_baselines.csv) đặt kết quả trong đúng khung thận trọng: mô hình chỉ dùng biến year_t đạt tới {_dec(float(_l_yr[('logistic regression', 'year_t')]['value']), 4)} (ngang sàn Always-1 = {_dec(ALWAYS1_STATS['cv_f1'], 4)}), còn hoán vị nhãn 200 lần trên NB/KNN/LR cho mean {_dec(float(_shuf[('gaussian naive bayes', 'perm_mean_macro_f1')]['value']), 3)}/{_dec(float(_shuf[('knn', 'perm_mean_macro_f1')]['value']), 3)}/{_dec(float(_shuf[('logistic regression', 'perm_mean_macro_f1')]['value']), 3)} (empirical p = {_dec(float(_shuf[('gaussian naive bayes', 'empirical_p')]['value']), 6)}) — cho thấy có tín hiệu thật trên pseudo-label nhưng chịu ảnh hưởng lớn của trôi tỷ lệ lớp theo thời gian (lớp 1 tăng từ 34% lịch sử lên 81,4% năm 2024)."
)
body(
    f"Hai thí nghiệm bổ trợ Exp A (Nested Temporal CV) và Exp B (Hiệu chỉnh xác suất & ngưỡng nhân quả) đo lường trực tiếp những rủi ro này (tóm tắt tại Bảng {TABLE_NO[0] + 1}): "
    f"(1) Ở Exp A (vòng ngoài 2018–2022, chọn siêu tham số hoàn toàn trong t < t_outer), C3 RF balanced có điểm Nested CV = {_dec(float(_ncv_rf['nested_score']), 4)} (ROC-AUC = {_dec(float(_ncv_rf['nested_aux_metric']), 4)}) so với non-nested {_dec(float(_ncv_rf['non_nested_same_outer']), 4)} — phát lộ độ lạc quan lựa chọn Δ_opt = +{_dec(float(_ncv_rf['selection_optimism']), 4)} (+{_dec(float(RIGOR['ncv_clf'][('2019-2022', 'RF balanced')]['selection_optimism']), 4)} trên 2019–2022), trong khi GaussianNB đạt Nested Macro-F1 = {_dec(float(_ncv_nb['nested_score']), 4)} (AUC = {_dec(float(_ncv_nb['nested_aux_metric']), 4)}, Δ_opt = 0,0000); đồng thời STING nội bộ cũng chọn các cặp đặc trưng khác nhau ở từng năm origin 2018–2022 và cấu hình đóng băng 3/4/5/2 đứng hạng 155–175/224 trước 2023. "
    f"(2) Ở Exp B (n = 364 OOF / n = 59 holdout), hiệu chỉnh xác suất Platt nâng ROC-AUC của RF balanced từ {_dec(float(_cal_rf_un['roc_auc']), 4)} → {_dec(float(_cal_rf_pl['roc_auc']), 4)} trên OOF (PR-AUC₀ {_dec(float(_cal_rf_un['pr_auc_pos0']), 4)} → {_dec(float(_cal_rf_pl['pr_auc_pos0']), 4)}) và đạt {_dec(float(_cal_rf_ho['roc_auc']), 4)} trên Holdout 2024; hiệu chỉnh ngưỡng τ nhân quả từ OOF quá khứ giúp Macro-F1 OOF của RF balanced Platt tránh sụp ({_dec(float(_cal_rf_pl['macro_f1']), 4)} → {_dec(float(_cal_rf_pt['macro_f1']), 4)}) và Isotonic trên RF không trọng số đạt {_dec(float(_cal_rfu_iso['macro_f1']), 4)}. "
    f"Cuối cùng, khảo sát RF với n_estimators ∈ {{50, 100, 300, 500}} chứng minh OOF ROC-AUC ổn định trong dải rất hẹp ({_dec(float(_rf50['roc_auc']), 4)}–{_dec(float(_rf300['roc_auc']), 4)}), khẳng định khác biệt giữa 0,560 (n=50) và 0,600 (n=300) chỉ là biến động rời rạc trên 11 tỉnh lớp 0 của holdout."
)
_ncv_cal_rows = [
    ["Nested CV (2018–22): GaussianNB", "0 (không lưới)", _dec(float(_ncv_nb["nested_score"]), 4), _dec(float(_ncv_nb["selection_optimism"]), 4), _dec(float(_ncv_nb["nested_aux_metric"]), 4)],
    ["Nested CV (2018–22): C3 RF balanced", "Grid depth/leaf", _dec(float(_ncv_rf["nested_score"]), 4), "+" + _dec(float(_ncv_rf["selection_optimism"]), 4), _dec(float(_ncv_rf["nested_aux_metric"]), 4)],
    ["Nested CV (2018–22): C1 LR balanced", "Grid C", _dec(float(_ncv_lr["nested_score"]), 4), "+" + _dec(float(_ncv_lr["selection_optimism"]), 4), _dec(float(_ncv_lr["nested_aux_metric"]), 4)],
    ["Calibration OOF/HO: RF bal + Platt (τ nhân quả)", "τ OOF ≤ vy−1", _dec(float(_cal_rf_pt["macro_f1"]), 4), "—", f"OOF {_dec(float(_cal_rf_pl['roc_auc']), 3)} | HO {_dec(float(_cal_rf_ho['roc_auc']), 3)}"],
]
table(
    ["Thí nghiệm kiểm chứng Nested CV & Calibration (Exp A–B)", "Thiết lập", "Macro-F1", "Δ lạc quan", "ROC-AUC"],
    _ncv_cal_rows,
    widths=[5.6, 2.7, 2.0, 2.1, 3.2],
    caption=tbl_caption("Tổng hợp Nested Temporal CV và hiệu chỉnh xác suất (Exp A–B — rigor_nested_cv.csv & rigor_classification_calibration.csv)"),
)
_ncv_tbl_no = TABLE_NO[0]
_course_cm_no = figure(
    "course_confusion_matrix.png",
    "Ma trận nhầm lẫn holdout 2023→2024 — 6 classifier học phần không cân bằng lớp (hàng = nhãn lưới, cột = dự báo)",
    14.0,
)
_sup_cm_no = figure(
    "supervised_confusion.png",
    "Ma trận nhầm lẫn holdout 2023→2024 của mô hình lưu chính C3 Random Forest (balanced) — Macro-F1 = 0,569",
    11.5,
)
_rig_cal_fig_no = figure(
    "rigor_calibration_and_nested_cv.png",
    "Thí nghiệm Bổ sung A & B: Nested vs Non-Nested CV, đường cong hiệu chỉnh Calibration, ROC/PR-AUC lớp thiểu số và trôi tỷ lệ lớp theo ngưỡng τ*",
    15.2,
)
body(
    f"Hình {_course_cm_no}, Hình {_sup_cm_no} và Hình {_rig_cal_fig_no} tổng hợp ma trận nhầm lẫn cùng biểu đồ hiệu chỉnh/Nested CV trên cùng mẫu 2024; cần đọc đồng thời cùng Bảng {_ncv_tbl_no} trước khi diễn giải ưu thế giữa các bộ phân loại."
)

h2("5.7. Dịch chuyển cụm qua thời gian và bản đồ")
body(f"Hình {FIG_NO[0] + 1} vẽ nhãn lưới toàn cục cho mọi tỉnh-năm (xám = nhiễu, trắng = thiếu chỉ tiêu); Hình {FIG_NO[0] + 2} — bản đồ centroid 2024, các tỉnh nhận nhãn nhiễu nằm ở nhiều vùng, phân bố ở nhiều vị trí trên bản đồ điểm. Bản đồ này chưa phải phép kiểm định tự tương quan không gian.")
figure("evolution.png", "Dịch chuyển cụm STING 2011–2024 (lưới toàn cục; xám = nhiễu; trắng = thiếu dữ liệu)", 14.5)
figure("map_2024.png", "Bản đồ centroid tô màu theo cụm — 2024 (nhãn chú thích các tỉnh nhiễu)", 10.0)

h2("5.8. Thống kê và nhận xét kết quả trên 63 tỉnh (kèm tổng hợp E1, E2, E4)")
body(
    f"Để hỗ trợ cơ quan quản lý rà soát các trường hợp khác vùng tham chiếu, "
    f"mô-đun scripts/analysis/stakeholder_summary.py lấy các mốc phân vị thực nghiệm của Cụm 2 năm 2024 "
    f"(n = {STAKE_BENCH['n_core']}, trung vị 4.2 = {_dec(STAKE_BENCH['med_42'], 4)}, trung vị 6.1 = "
    f"{_dec(STAKE_BENCH['med_61'], 4)}, ngưỡng tách rìa dưới Q25 − 0,5×IQR = "
    f"{_dec(STAKE_BENCH['lower_61_fence'], 4)}) để chia toàn bộ 63 tỉnh thành bốn nhóm mô tả."
)
body("Bốn nhóm này là quy tắc hậu xử lý do nhóm đề xuất. Ngưỡng Q25 − 0,5 × IQR không phải chuẩn đánh giá chính thức và cũng không phải quy tắc ngoại lai Tukey 1,5 × IQR. Các mốc được tính từ quan sát 2024, vì vậy chỉ dùng mô tả năm 2024. Trong CSV, tên ‘Vùng lõi ổn định’ chỉ trạng thái trong Cụm 2 ở năm đang xét; tên ‘Biên bứt phá vượt chuẩn’ chỉ nhánh ngoài vùng dày có điểm 4.2 từ trung vị lõi trở lên và 6.1 không thấp hơn ngưỡng dưới. Các tên này không xác nhận ổn định dài hạn, tiến bộ qua năm hay chất lượng quản trị tốt. Bảng dưới dùng nhãn mô tả để tránh nhầm với đánh giá chính sách.")
_core_lower = int((STAKE_SUMMARY["cluster"].eq(2) & STAKE_SUMMARY["sd_6_1"].lt(STAKE_BENCH["lower_61_fence"])).sum())
_hanoi = STAKE_SUMMARY.loc[STAKE_SUMMARY["province_code"].eq(1)].iloc[0]
_STAKE_SUMMARY_TABLE_NO = TABLE_NO[0] + 1
body(
    f"Có {_core_lower} trong 48 tỉnh thuộc Cụm 2 có điểm 6.1 dưới mốc nội bộ. Hai nhóm ô thưa cùng mang nhãn −1 "
    "nhưng có điểm khác nhau. Nhóm phía điểm cao có trung vị 4.2 cao hơn vùng dày, còn nhóm dưới mốc 6.1 "
    f"có trung vị 6.1 thấp hơn vùng dày (Hình {FIG_NO[0] + 1} và Bảng {_STAKE_SUMMARY_TABLE_NO}). "
    f"Ví dụ trên phiếu Hà Nội năm 2024, ô {_hanoi['grid_cell']} có {int(_hanoi['reference_count'])} điểm "
    f"tham chiếu, dưới ngưỡng 5 của STING nên nhận nhãn −1. Điểm y tế công lập "
    f"{_dec(float(_hanoi['sd_6_1']), 3)} thấp hơn mốc nội bộ {_dec(STAKE_BENCH['lower_61_fence'], 4)}."
)
figure(
    "stakeholder_quadrants_2024.png",
    "Bốn nhóm mô tả năm 2024 theo quy tắc hậu xử lý và bối cảnh GRDP",
    15.2,
)
_sg_rows = []
for _gname in (
    "Biên bứt phá vượt chuẩn",
    "Vùng lõi ổn định (Cụm 2)",
    "Ưu tiên cải thiện Y tế 6.1",
    "Thiếu dữ liệu 2024",
):
    _r = STAKE_GROUPS.loc[STAKE_GROUPS["action_group"].eq(_gname)].iloc[0]
    _raw_medians = STAKE_SUMMARY.loc[STAKE_SUMMARY["action_group"].eq(_gname), ["sd_4_2", "sd_6_1"]].median()
    _m42 = "—" if str(_raw_medians["sd_4_2"]) == "nan" else _dec(float(_raw_medians["sd_4_2"]), 3)
    _m61 = "—" if str(_raw_medians["sd_6_1"]) == "nan" else _dec(float(_raw_medians["sd_6_1"]), 3)
    _grd = "—" if str(_r["median_grdp_2024_mil"]) == "nan" else _dec(float(_r["median_grdp_2024_mil"]), 2)
    _rsk = "—" if str(_r["median_risk_outside_pct"]) == "nan" else f"{_dec(float(_r['median_risk_outside_pct']), 1)}%"
    _sg_rows.append([
        GROUP_LABELS[_gname],
        str(int(_r["n_provinces"])),
        f"{_dec(float(_r['share_63_pct']), 1)}%",
        _m42,
        _m61,
        _dec(float(_r["median_years_c2"]), 1),
        _rsk,
        _grd,
    ])
table(
    ["Nhóm mô tả", "Tỉnh", "Tỉ lệ", "Med 4.2", "Med 6.1", "Năm C2", "Kịch bản ngoài (%)", "GRDP 24 (tr.đ)"],
    _sg_rows,
    widths=[4.4, 1.1, 1.35, 1.6, 1.6, 1.4, 1.55, 2.6],
    caption=tbl_caption(
        "Tổng hợp bốn nhóm mô tả cho 63 tỉnh năm 2024 — nguồn: results/stakeholder_province_summary_2024.csv"
    ),
)
assert TABLE_NO[0] == _STAKE_SUMMARY_TABLE_NO
_noncore = STAKE_SUMMARY.loc[
    STAKE_SUMMARY["action_group"].isin([
        "Biên bứt phá vượt chuẩn",
        "Ưu tiên cải thiện Y tế 6.1",
        "Thiếu dữ liệu 2024",
    ])
]
_nc_rows = []
for _, _r in _noncore.iterrows():
    _s42 = "—" if str(_r["sd_4_2"]) == "nan" else _dec(float(_r["sd_4_2"]), 3)
    _s61 = "—" if str(_r["sd_6_1"]) == "nan" else _dec(float(_r["sd_6_1"]), 3)
    _grd = "—" if str(_r["grdp_2024_mil_vnd"]) == "nan" else _dec(float(_r["grdp_2024_mil_vnd"]), 1)
    _nc_rows.append([
        str(_r["province_vi"]),
        GROUP_LABELS[str(_r["action_group"])],
        f"{_s42} / {_s61}",
        _grd,
        _review_recommendation(_r),
    ])
table(
    ["Tỉnh", "Nhóm mô tả", "4.2 / 6.1", "GRDP 24", "Gợi ý rà soát"],
    _nc_rows,
    widths=[2.45, 3.2, 2.15, 1.55, 6.25],
    caption=tbl_caption(
        "Chi tiết 13 tỉnh trong ô thưa và 2 tỉnh thiếu dữ liệu năm 2024"
    ),
)
_noncore_tbl_no = TABLE_NO[0]
_watch_top5 = "; ".join(
    f"{r['province_vi']} ({_dec(100.0 * float(r['risk_outside_scenario_share']), 1)}%)"
    for _, r in STAKE_WATCH.head(5).iterrows()
)
_up_list = ", ".join(
    STAKE_SUMMARY.loc[STAKE_SUMMARY["transition_2023_2024"].eq("Rời Cụm 2 lên biên bứt phá"), "province_vi"].tolist()
)
_down_list = ", ".join(
    STAKE_SUMMARY.loc[STAKE_SUMMARY["transition_2023_2024"].eq("Rời Cụm 2 xuống rìa Y tế 6.1"), "province_vi"].tolist()
)
_prio_df = STAKE_SUMMARY.loc[STAKE_SUMMARY["action_group"].eq("Ưu tiên cải thiện Y tế 6.1")]
_prio_list = ", ".join(_prio_df["province_vi"].tolist())
_prio_grdp = float(STAKE_GROUPS.loc[STAKE_GROUPS["action_group"].eq("Ưu tiên cải thiện Y tế 6.1"), "median_grdp_2024_mil"].iloc[0])
_core_grdp = float(STAKE_GROUPS.loc[STAKE_GROUPS["action_group"].eq("Vùng lõi ổn định (Cụm 2)"), "median_grdp_2024_mil"].iloc[0])
_prio_61_range = f"{_dec(float(_prio_df['sd_6_1'].min()), 3)}–{_dec(float(_prio_df['sd_6_1'].max()), 3)}"
bullets([
    (f"{len(STAKE_14Y)} tỉnh có nhãn Cụm 2 ở cả 14 năm.",
     f"{', '.join(STAKE_14Y['province_vi'].tolist())} (không nhận nhãn nhiễu trong 2011–2024 trên cùng lưới lịch sử). Kết quả không đồng nghĩa hai điểm số bất biến qua năm."),
    ("Bảy tỉnh rời Cụm 2 giai đoạn 2023 → 2024.",
     f"{STAKE_TRANS.get('Rời Cụm 2 lên biên bứt phá', 0)} tỉnh sang nhóm ngoài vùng dày phía điểm cao "
     f"({_up_list}); "
     f"{STAKE_TRANS.get('Rời Cụm 2 xuống rìa Y tế 6.1', 0)} tỉnh sang nhóm có điểm 6.1 thấp ({_down_list}). Đây là thay đổi trạng thái lưới, chưa phải kết luận về tác động chính sách."),
    ("Kịch bản ngoài vùng 2024 và đối chiếu GRDP–y tế.",
     f"Top 5 tỉnh có tỉ lệ kịch bản rời vùng dày cao nhất năm 2024: {_watch_top5}. "
     f"Nhóm {len(_prio_df)} tỉnh ngoài vùng dày có điểm 6.1 thấp ({_prio_list}) có trung vị "
     f"GRDP/người 2024 đạt {_dec(_prio_grdp, 2)} triệu đồng (cao hơn vùng lõi Cụm 2: {_dec(_core_grdp, 2)} triệu đồng) nhưng điểm "
     f"y tế công lập 6.1 nằm trong khoảng {_prio_61_range} (chi tiết 15 tỉnh ngoài vùng dày xem Bảng {_noncore_tbl_no}) — đây là chênh lệch mô tả, không chứng minh quá tải hay quan hệ nhân quả."),
])

_e1_labels = [int(r["label_rank"]) for r in FW_RANK_ROWS]
_e1_ref = [int(r["label_ref"]) for r in FW_RANK_ROWS]
_e1_k = len({x for x in _e1_labels if x >= 0})
_e1_noise = sum(x == -1 for x in _e1_labels) / len(_e1_labels)
_e1_nn = [i for i, (a, b) in enumerate(zip(_e1_labels, _e1_ref)) if a != -1 and b != -1]
_e1_ari_full = adjusted_rand_score(_e1_ref, _e1_labels)
_e1_ari_nn = adjusted_rand_score([_e1_ref[i] for i in _e1_nn], [_e1_labels[i] for i in _e1_nn])
_traj_x = StandardScaler().fit_transform([[float(r["slope_4_2"]), float(r["slope_6_1"])] for r in FW_TRAJ_ROWS])
_e2_km_lbls = [int(r["kmeans_label"]) for r in FW_TRAJ_ROWS]
_e2_km_sil = silhouette_score(_traj_x, _e2_km_lbls)
_e4_sp = {r["variable"]: r for r in FW_SPATIAL_ROWS}
table(
    ["Nhánh mở rộng (scripts/analysis/future_work.py)", "Phạm vi mẫu", "Kết quả định lượng", "Vai trò trong hệ thống"],
    [
        ["E1 · Rank-normalization theo năm", f"n = {len(FW_RANK_ROWS)}", f"k = {_e1_k}, nhiễu {_pct(_e1_noise).replace('.', ',')} (ARI gộp {_dec(_e1_ari_full, 4)}, giao {_dec(_e1_ari_nn, 4)})", "Giữ đối chiếu (phân mảnh lưới)"],
        ["E2 · Quỹ đạo OLS 2011–2024", f"{len(FW_TRAJ_ROWS)} tỉnh", f"STING 1 cụm / 2 nhiễu; K-Means k=3 Silh. {_dec(_e2_km_sil, 4)}", "Tích hợp app.py & Phụ lục D"],
        ["E4 · Moran's I Queen (2024)", f"n = {_e4_sp['sd_6_1']['n']} tỉnh", f"6.1 I = +{_dec(float(_e4_sp['sd_6_1']['moran_I']), 4)} (p = {_dec(float(_e4_sp['sd_6_1']['p_perm']), 4)}); 4.2 p = {_dec(float(_e4_sp['sd_4_2']['p_perm']), 4)}", "Tích hợp app.py & Phụ lục D"],
    ],
    widths=[4.4, 2.0, 5.4, 3.8],
    caption=tbl_caption("Tổng hợp các kết quả mở rộng E1, E2, E4 đã hoàn thành — nguồn: results/future_work_*.csv"),
)
_FW_TABLE_NO = TABLE_NO[0]

h2("5.9. Kiểm thử & tái lập")
bullets([
    ("Unit tests & nghiêm ngặt học thuật.", "python -m pytest tests -q (bao gồm kiểm thử STING, tiền xử lý, đa chiều, suy luận CR1/FDR, bộ đóng gói nộp bài và kiểm thử chống rò rỉ Exp A–E)."),
    ("Quy ước mã & kiểm chứng dữ liệu.", "python -m ruff check . (0 lỗi cảnh báo) và python scripts/data/check_data.py → PASS (882×41) kèm danh sách audit thang đo 23/37."),
    ("Tái lập độc lập & đa nguồn.", f"Hai notebook thực thi sạch (0 error/stderr), script build_submission_packages.py --verify kiểm chứng checksum SHA-256 trên toàn bộ tệp manifest và phát lại toàn bộ notebook trong gói ZIP độc lập (tổng hợp tại Bảng {TABLE_NO[0] + 1})."),
])
table(
    ["Hạng mục kiểm chứng", "Lệnh / Tệp cấu hình", "Phạm vi & Kết quả đạt"],
    [
        ["Bộ kiểm thử đơn vị & tích hợp", "python -m pytest tests -q", "Toàn bộ 311 kiểm thử đạt (293 gốc + 11 Exp A–E + 7 kiểm thử gia cố), 0 lỗi"],
        ["Độ phủ mã nguồn lõi (src/)", "python -m pytest --cov=src", "98% trên src/ (sting 99%, preprocessing 97%, high_dim 97%)"],
        ["Chuẩn mã nguồn (linter)", "python -m ruff check .", "0 lỗi (All checks passed)"],
        ["Kiểm tra tham chiếu Q&A", "python scripts/deliverables/check_qa_sources.py", "Toàn bộ 265 tham chiếu `path:line` trong reports/on-tap/ hợp lệ (0 lỗi)"],
        ["Bộ hồ sơ thống nhất & Replay", "scripts/deliverables/build_submission_packages.py --verify", "Excel 29 sheet, Notebook 23 & 9 code cell, gói ZIP 185 tệp khớp SHA-256 & replay sạch"],
    ],
    widths=[4.4, 5.4, 6.0],
    caption=tbl_caption("Tổng hợp kiểm chứng kỹ thuật, độ phủ mã nguồn và tái lập gói nộp"),
)


h1("CHƯƠNG 6. THẢO LUẬN VÀ HẠN CHẾ")
h2("6.1. Giới hạn khi diễn giải cụm chiếm ưu thế")
body(f"Kết quả chính có một cụm chiếm ưu thế và hai cụm nhỏ trên hai chỉ tiêu. Điều này phụ thuộc tập đặc trưng, phạm vi năm, độ phân giải và ngưỡng số điểm. Kết quả một cụm của cấu hình theo năm chỉ mô tả hành vi của cấu hình đó; Hình {_FIRST_REAL_FIG_NO} cho thấy một lựa chọn lưới khác tạo ba cụm trên dữ liệu 2023. Nhãn lưới không đủ để kết luận các tỉnh tương đồng trên toàn bộ 37 chỉ tiêu, hoặc để chia địa phương thành nhóm phát triển cao và thấp.")
h2("6.2. Bài học từ gãy thang đo")
body("Trong thử nghiệm ban đầu, nhóm đã xem xét cặp sd_5_4 và sd_6_2. Workbook cho thấy sd_5_4 đổi thang từ 0,25–2,5 sang 0,33–3,33 tại năm 2021. Bước nhảy trung bình quan sát là +0,576, trong khi nhân trung bình năm 2020 với hệ số 1,333 sẽ tăng khoảng +0,632. Hai giá trị cùng hướng nhưng không tách được ảnh hưởng của đổi thang và biến động khảo sát. Vì vậy, nhóm không dùng cặp này để kết luận về khác biệt quản trị. Khi gộp nhiều phiên bản dữ liệu cần kiểm tra cả tính tương thích của thang đo và khả năng cụm phản ánh giai đoạn thu thập.")
h2("6.3. Cách đọc chỉ số và giới hạn của lưới song song trục")
bullets([
    ("Chỉ số hình học.", "Đọc silhouette cùng số quan sát được chấm và tỷ lệ nhiễu. K-means gán mọi điểm vào một trong k cụm đã định trước."),
    ("Đồng thuận phân hoạch.", "ARI STING–DBSCAN thay đổi khi loại các điểm nhiễu khỏi mẫu. Kết quả phụ thuộc thiết lập eps và mẫu dùng để đối chiếu."),
    ("Cụm chiếm ưu thế.", "Một cụm giữ 96,8% số điểm đã vào cụm. Hai cụm còn lại nhỏ và chỉ xuất hiện ở phần đầu chuỗi thời gian."),
    ("Lưới song song trục.", "Biên các ô thay đổi theo tập đặc trưng và độ phân giải. Silhouette dùng khoảng cách Euclid, còn STING gom theo liên thông của ô lưới."),
])
h2("6.4. Ảnh hưởng của cấu hình khi mở rộng số chiều")
body(
    f"Trên lưới đều chuẩn trong Bảng {_ROBUST_TABLE_NO}, hai thành phần PCA giữ {_pct(R_PCA['explained_var_total']).replace('.', ',')} phương sai "
    f"và cấu hình 9×9 mc=5 gộp thành một cụm (k = {R_PCA['k']}). Trong nhánh 8 chiều d1–d8 trên lưới đều, thay riêng mức lưới hoặc "
    f"ngưỡng số điểm tạo các tỷ lệ nhiễu rất khác nhau ({_pct(R_GOC['noise_ratio']).replace('.', ',')} ở gốc; "
    f"{_pct(R_F3['noise_ratio']).replace('.', ',')} ở f = 3; {_pct(R_LV2['noise_ratio']).replace('.', ',')} ở lv = 2); cấu hình "
    f"min_count = 2 giảm nhiễu còn {_pct(R_MC2['noise_ratio']).replace('.', ',')} nhưng silhouette âm ({_f3(R_MC2['silhouette'])}) cho thấy mức tách yếu. "
    f"Các phép thử mở rộng ở mục 5.4 (Bảng {_HIGH_DIM_TABLE_NO}, src/high_dim.py) giải thích nguyên nhân và cách khắc phục "
    f"mà không rò rỉ năm 2024: thang thưa d = 2..8 chứng minh lưới mịn 16^d nhảy lên {_pct(_hd_d3_f4['noise_ratio']).replace('.', ',')} nhiễu ở d = 3 "
    f"và {_pct(_hd_d4_f4['noise_ratio']).replace('.', ',')} ở d = 4, đồng thời vét cạn C(8,2) = 28 cặp cho thấy PAPI mang cấu trúc một vùng lõi chi phối. "
    "Tuy nhiên, khi chuyển sang chia lưới thích nghi QuantileSTING hoặc khai phá không gian con Subspace CLIQUE, cấu trúc đa cụm có thể được tách rõ ở 3D–8D: "
    f"trên đúng bộ d1–d8, QuantileSTING hạ nhiễu xuống {_pct(_hd_d8_q4['noise_ratio']).replace('.', ',')} với silhouette dương "
    f"+{_f3(_hd_d8_q4['silhouette_orig']).replace('.', ',')}; trên 8 tiểu chỉ tiêu sàng lọc (n = 808) với mc = 7 tách k = {_hd_q7['n_clusters']} chế độ "
    f"(phủ {_pct(_hd_q7['coverage_train']).replace('.', ',')} train / {_pct(_hd_q7['holdout_2024_cov']).replace('.', ',')} năm 2024, "
    f"PCI khử năm p = {_dec(float(_hd_q7['ext_pci_dm_p']), 4)}) và vẫn giữ k = {_hd_q7_wy['n_clusters']} sau chuẩn hóa within-year z; "
    f"còn CLIQUE Quantile 4D tách 2 cực với silhouette {_f3(_hd_cq4['silhouette_orig']).replace('.', ',')}. "
    f"Dù vậy, kết quả phụ thuộc giao thức chia lưới (trên 2D 16×16, quantile làm vỡ lõi lên {_pct(_hd_2dq['noise_ratio']).replace('.', ',')} nhiễu nên vẫn giữ lưới đều) "
    "và kiểm định gộp trên từng không gian con riêng lẻ cần được đọc cùng hiệu chỉnh đa kiểm định & sai số gộp theo tỉnh ở mục 6.5.2."
)
h2("6.5. Đối chiếu với dữ liệu ngoài")
body(
    f"Ở mục 5.4, các nhánh lưới đều chuẩn ở Bảng {_ROBUST_TABLE_NO} nhạy với cấu hình và chưa phân tách mạnh, trong khi mở rộng QuantileSTING và "
    f"Subspace CLIQUE (Bảng {_HIGH_DIM_TABLE_NO}) tách được các chế độ đa chiều gắn với khác biệt mô tả trên PCI đã khử năm. "
    "Quay lại cấu hình chính 2D (4.2, 6.1) — vốn giữ một cụm lõi chiếm ưu thế và hai cụm nhỏ — câu hỏi tiếp theo là: "
    "cấu trúc học không giám sát của bản chính này có tương ứng với một thước đo chưa từng dùng khi học (đối chiếu bằng nguồn dữ liệu ngoài, "
    "liên hệ giữa nhóm, không phải nhân quả) hay không? Nhóm đối chiếu nhãn cụm STING (cấu hình cố định, results/predict_all_years.csv) "
    "với các nguồn ngoài ở mục 3.1: không dùng làm đặc trưng huấn luyện và không nội suy giá trị thiếu; mọi thống kê tính lại trực tiếp từ CSV "
    "trong scripts/analysis/external_validation.py (số liệu đầy đủ: results/external_validation.md)."
)
body(f"PCI [9] là nguồn khảo sát doanh nghiệp dùng để đối chiếu mô tả với nhãn PAPI. Có 756 quan sát tỉnh–năm 2011–2022, trong đó 747 quan sát có nhãn STING. Bảng {TABLE_NO[0] + 1} (minh họa ở Hình {FIG_NO[0] + 1}) gồm 149 điểm nhiễu, 5 điểm cụm 0, 16 điểm cụm 1 và 577 điểm cụm 2. ANOVA cho F(3,743)=9,04, p≈6,9×10⁻⁶; Kruskal–Wallis cho H=31,78, p≈5,8×10⁻⁷; eta²=0,035. Các phép thử gộp chưa hiệu chỉnh sự phụ thuộc giữa các lần quan sát cùng tỉnh và giữa các năm, nên p-value chỉ mang tính tham khảo. Hai cụm nhỏ có ít điểm; kết quả không chứng minh quan hệ nhân quả hoặc xác nhận nhãn cụm là nhóm xã hội thực. Dữ liệu PCI Top-30 năm 2023–2024 được đọc riêng vì có chọn mẫu.")
table(["Nhãn nhóm", "n", "PCI trung bình", "Trung vị", "Độ lệch chuẩn"], [
    ["nhiễu (−1)", "149", "59.80", "59.16", "5.04"],
    ["cụm 0", "5", "59.00", "58.47", "1.06"],
    ["cụm 1", "16", "58.78", "58.19", "3.80"],
    ["cụm 2", "577", "61.66", "62.16", "4.29"],
], widths=[3.4, 1.6, 3.6, 2.6, 3.2],
      caption=tbl_caption(
          "Kiểm chứng bên ngoài — PCI theo nhãn cụm STING (2011–2022, n=747); "
          "ANOVA F(3,743)=9.04, p=6.9e-06; Kruskal–Wallis H=31.78, p=5.8e-07"
      ))
figure("external_pci_by_cluster.png", "PCI theo nhãn cụm STING 2011–2022 — boxplot theo nhóm (nguồn: PCI VCCI–USAID; kết quả: results/external_validation.md)", 13.5)
body(f"Mật độ cơ sở y tế 2020 [11] (Hình {FIG_NO[0] + 1}): 423 điểm OD Mekong rơi vào 63 tỉnh (point-in-polygon), chuẩn hóa theo dân số GSO — theo quy mô nhóm: nhiễu 0.0026 cơ sở/1.000 dân (16 cơ sở/6,19 triệu người) so với cụm 2: 0.0045 (407 cơ sở/91,39 triệu); trung vị theo tỉnh 0.00075 so với 0.0022. 10 tỉnh không có điểm trong nguồn; số 0 không chứng minh thực tế không có cơ sở y tế. Dữ liệu chỉ phản ánh một năm và đếm cơ sở được ghi nhận, không đo số giường bệnh; vì vậy chỉ dùng để đối chiếu mô tả, không làm đặc trưng huấn luyện.")
figure("external_health_density_2020.png", "Mật độ cơ sở y tế/1.000 dân theo cụm STING — 2020 (nguồn: OD Mekong Health Facilities + GSO dân số)", 13.5)
body(f"GRDP/người [10] (Hình {FIG_NO[0] + 1}) chỉ có cửa sổ 2018–2024 (441 ô; 2024 = Sơ bộ) — quyết định thiết kế: không nội suy 441 ô 2011–2017, dân số được dùng để chuẩn hóa chỉ tiêu mật độ trong toàn bộ bảng tỉnh–năm. Ghép được nhãn cụm cho 430/441 quan sát; 11 quan sát thiếu nhãn do thiếu chỉ tiêu PAPI được đánh dấu và loại khỏi biểu đồ. Trong giai đoạn này, phần lớn quan sát thuộc nhóm nhiễu hoặc Cụm 2; Cụm 0 không có quan sát và Cụm 1 chỉ có một quan sát. Với chuỗi thu gom rác thải GSO (external_gso_waste_63.csv), nguồn chỉ có 305/882 ô (thiếu 65,4% và trống hoàn toàn năm 2018) nên bị loại khỏi tập kiểm định chính.")
figure("external_grdp_by_cluster.png", "GRDP/người theo cụm STING — cửa sổ 2018–2024 (nguồn: GSO pxweb V03.12; 2024 = Sơ bộ)", 13.5)
body(f"Bối cảnh vĩ mô quốc gia [12] (WDI, Hình {FIG_NO[0] + 1}): GDP/người và % đô thị đủ 2010–2024 (15/15 năm); chi y tế thiếu 2024 (14/15); giường bệnh dừng 2017 (8/15) — chuỗi dừng phía nguồn, giữ ô trống, không nội suy. Các chuỗi cấp quốc gia chỉ cung cấp bối cảnh cho xu hướng PAPI, không được đưa vào mô hình ở cấp tỉnh.")
figure("external_wdi_panel.png", "Bối cảnh vĩ mô quốc gia 2010–2024 (nguồn: World Bank WDI — chuỗi không đều phía nguồn, không nội suy)", 13.5)
h3("6.5.1. Nghèo cấp tỉnh (GSO V14.47)")
body(f"Kiểm chứng bổ trợ thứ hai dùng tỷ lệ hộ nghèo cấp tỉnh [10] — bảng GSO pxweb V14.47, số liệu thống kê chính thức tách khỏi PAPI là khảo sát hộ dân; không dùng làm đặc trưng huấn luyện và không nội suy giá trị thiếu. Cửa sổ giao hai nguồn 2012–2024 gồm {POV['n_win']} ô, trong đó {POV['n_val']} ô có giá trị ({POV['missing_txt']} thiếu phía nguồn — nguồn ghi “..”; 2017–2019 vốn không có trên pxweb được điền từ Niên giám Thống kê 2020/2021 — cùng chuẩn đa chiều, khớp pxweb ở cột giao 2020/2021 124/124); join nhãn cụm được {POV['n_join']} ô vào kiểm định (" + "; ".join(f"{r['group']} n={r['n']}" for r in POV_GROUPS) + f"); {POV['n_no_label']} ô tỉnh-năm có nghèo nhưng không có nhãn (panel PAPI thiếu chỉ tiêu sd_4_2/sd_6_1) được loại tường minh khỏi kiểm định. Chuẩn nghèo thay đổi theo giai đoạn nên mức tuyệt đối giữa các năm chưa hoàn toàn tương đương. Vì vậy, báo cáo trình bày đồng thời kết quả trên số liệu thô và sau khi trừ trung vị từng năm (chi tiết xem Bảng {TABLE_NO[0] + 1} và Hình {FIG_NO[0] + 1}; số liệu đầy đủ: results/poverty_validation.md).")
table(["Nhãn nhóm", "n", "Thô: TB", "Thô: trung vị", "Trừ trung vị năm: TB", "Trừ trung vị năm: trung vị"], [
    [g["group"], g["n"], _vn(g["mean"]), _vn(g["median"]),
     _vn(dm["mean"]), _vn(dm["median"])]
    for g, dm in zip(POV_GROUPS, POV_GROUPS_DM)
], widths=[2.7, 1.2, 2.9, 2.4, 3.6, 3.3], caption=(
    tbl_caption(
        "Nghèo GSO (%) theo nhãn cụm STING — cửa sổ giao 2012–2024 "
    f"(n = {POV['n_join']}); số liệu thô và sau khi trừ trung vị từng năm"
    )), keep_together=True)
_pov_fig_no = figure("external_poverty_by_cluster.png",
                     "Tỷ lệ hộ nghèo GSO theo cụm STING — cửa sổ giao 2012–2024: "
                     "boxplot gộp (trên) và median theo năm từng cụm (dưới) (nguồn: GSO pxweb "
                     "V14.47 + NGTK 2020/2021 điền 2017–2019; kết quả: results/poverty_validation.md)", 13.5)
body(f"Trên biểu đồ phân bố (Hình {_pov_fig_no}), Kruskal–Wallis trên số liệu nghèo gộp thô cho H = {_note_val(POV_KW_RAW, 'H = ')}, p = {_note_val(POV_KW_RAW, 'p = ')}. ANOVA cho F = {_note_val(POV_ANOVA_RAW['note'], 'F = ')}, p = {_note_val(POV_ANOVA_RAW['note'], 'p = ')} và eta² = {_note_eta(_pov_note('poverty_pooled_raw', 'eta squared'))}. Các phép thử gộp này chưa cho bằng chứng rõ về khác biệt nhóm ở ngưỡng 0,05.")
body(f"Sau khi trừ trung vị từng năm, Kruskal–Wallis cho H = {_note_val(POV_KW_DM, 'H = ')}, p = {_note_val(POV_KW_DM, 'p = ')}; ANOVA cho F = {_note_val(POV_ANOVA_DM['note'], 'F = ')}, p = {_note_val(POV_ANOVA_DM['note'], 'p = ')} và eta² = {_note_eta(_pov_note('poverty_pooled_demeaned', 'eta squared'))}. Tín hiệu trong mẫu thay đổi khi điều chỉnh mức trung tâm năm, nhưng cỡ hiệu ứng vẫn nhỏ. Trừ trung vị không loại bỏ mọi thay đổi về chuẩn nghèo và không xử lý sự phụ thuộc của các quan sát lặp theo tỉnh.")
body(f"Hai cụm nhỏ chỉ có {_pov_group_n('cụm 0')} và {_pov_group_n('cụm 1')} quan sát. Với cặp nhóm có nhiều dữ liệu hơn là nhiễu và Cụm 2, Mann–Whitney cho U = {_note_val(POV_MW_RAW['note'], 'U = ')}, p = {_note_val(POV_MW_RAW['note'], 'p = ')} trên dữ liệu thô và U = {_note_val(POV_MW_DM['note'], 'U = ')}, p = {_note_val(POV_MW_DM['note'], 'p = ')} sau khi trừ trung vị năm. Cả hai chưa cho bằng chứng rõ về khác biệt trong phép thử gộp.")
body("Các đối chiếu với PCI, nghèo và những nguồn khác bổ sung thông tin mô tả cho nhãn STING. Mục 6.5.2 dưới đây cung cấp lớp suy luận bảng chuẩn hóa theo năm và sai số gộp 63 tỉnh (CR1) để phân biệt nhiễu trộn theo thời gian với cấu trúc giữa các tỉnh; kể cả ở đó, kết quả vẫn không xác nhận một phân hoạch xã hội và không chứng minh quan hệ nhân quả. Mã tái lập: scripts/analysis/poverty_validation.py và scripts/analysis/panel_inference.py; bảng chi tiết: results/poverty_validation.md và results/panel_inference.md.")
_pi_map = PANEL_INF["by_id"]
_pi_2dp = _pi_map["2d_pci"]
_pi_hd = _pi_map["hd8_q7_pci"]
_pi_hd_gr = _pi_map["hd8_q7_grdp"]
_pi_wy = _pi_map["hd8_wy_pci"]
_pi_fdr_pci = _pi_map["subspace_pci"]
_pi_sp_pred = _pi_map["pred_ridge_2024"]
_pi_sp_res = _pi_map["residual_ridge_2024"]
h3("6.5.2. Suy luận bảng chuẩn hóa năm (CR1), TWFE, FDR đa kiểm định & không gian phần dư")
body(
    "Để xử lý hạn chế của kiểm định gộp thô (vi phạm độc lập giữa các lần lặp cùng tỉnh và trộn lẫn xu hướng vĩ mô theo năm, "
    "làm sai số chuẩn i.i.d. bị thu hẹp 1,11×–1,92× trên 6 giả thuyết chính và 1,27×–1,92× ở PCI/Nghèo 8D), "
    "scripts/analysis/panel_inference.py thực hiện bốn kiểm chứng bổ trợ thông qua phép chiếu chính xác Frisch–Waugh–Lovell (FWL, Công thức 15), "
    "sai số chuẩn Liang–Zeger CR1 hiệu chỉnh theo 63 tỉnh (Công thức 16), Wild Cluster Bootstrap (Rademacher, B = 1.999) và hiệu chỉnh đa kiểm định (Công thức 17–18) [16, 17, 19]: "
    f"(1) Với STING 2D chính thức trên PCI 2011–2022 (n = {_pi_2dp['n_obs']}, 63 tỉnh), p-value gộp thô ({_fmt_p_vi(_pi_2dp['naive_mwu_raw_p'])}) "
    f"thu hẹp về β = {_dec(float(_pi_2dp['beta_yrfe']), 3)} điểm PCI (SE CR1 = {_dec(float(_pi_2dp['se_cr1_yrfe']), 3)}, "
    f"p CR1 = {_fmt_p_vi(_pi_2dp['p_cr1_yrfe'])}, p WCR = {_fmt_p_vi(_pi_2dp['p_wcr_yrfe'])}; "
    f"kiểm định Wald 4 nhóm F = {_dec(float(_pi_2dp['joint_wald_f']), 4)}, p = {_fmt_p_vi(_pi_2dp['joint_wald_p'])}) — xác nhận tín hiệu PCI trên nhánh 2D là nhiễu trộn theo năm; "
    f"(2) Ngược lại, 8D QuantileSTING mc=7 (fit ≤ 2023) giữ được khác biệt có ý nghĩa giữa vùng cao và vùng thấp trên PCI 2011–2022 "
    f"(β = {_dec(float(_pi_hd['beta_yrfe']), 3)}, SE CR1 = {_dec(float(_pi_hd['se_cr1_yrfe']), 3)}, hệ số nở SE {_dec(float(_pi_hd['se_inflation']), 2)}×, "
    f"p CR1 = {_fmt_p_vi(_pi_hd['p_cr1_yrfe'])}, p WCR = {_fmt_p_vi(_pi_hd['p_wcr_yrfe'])}, Holm nội họ 8D = {_fmt_p_vi(_pi_hd['holm_p_family'])}, Holm 6 phép chính = {_fmt_p_vi(_pi_hd['holm_p_global'])}), "
    f"within-year z là độ nhạy ngoài Holm (β = {_dec(float(_pi_wy['beta_yrfe']), 3)}, p CR1 = {_fmt_p_vi(_pi_wy['p_cr1_yrfe'])}), đồng thời loại được dương giả trên GRDP "
    f"(p thô = {_fmt_p_vi(_pi_hd_gr['naive_mwu_raw_p'])} → p CR1 = {_fmt_p_vi(_pi_hd_gr['p_cr1_yrfe'])}); "
    f"tuy nhiên khi thêm cố định tỉnh (TWFE) thì p = {_fmt_p_vi(_pi_hd['p_cr1_twfe'])} (49 tỉnh đổi cụm), nên chưa đủ bằng chứng cho dao động ngắn hạn nội tỉnh và không tự chứng minh phân tầng cấu trúc; "
    f"(3) Sàng lọc thăm dò trên {_pi_fdr_pci['n_obs']} p-value Kruskal–Wallis xếp chồng (results/high_dim_sting_subspaces.csv): "
    f"{_pi_fdr_pci['verdict']}; và (4) Chẩn đoán tự tương quan không gian trên 59 tỉnh holdout 2024 cho thấy dự báo Ridge hấp thụ mạnh cấu trúc láng giềng "
    f"(Moran's I = {_dec(float(_pi_sp_pred['beta_yrfe']), 4)}, p hoán vị = {_fmt_p_vi(_pi_sp_pred['p_cr1_yrfe'])}), phần dư Ridge chưa phát hiện tự tương quan ở ngưỡng 5% "
    f"(I = {_dec(float(_pi_sp_res['beta_yrfe']), 4)}, p = {_fmt_p_vi(_pi_sp_res['p_cr1_yrfe'])})."
)
_pi_table = table(
    ["Nhánh & Biến ngoài", "n (G)", "p gộp thô", "β Year-FE", "p CR1", "p TWFE", "Holm nhánh", "Holm 6 phép"],
    PANEL_INF["rows"],
    widths=[4.4, 1.4, 1.6, 1.5, 1.5, 1.5, 1.7, 1.7],
    caption=tbl_caption(
        "Suy luận bảng chuẩn hóa năm, sai số gộp 63 tỉnh (CR1), TWFE và Holm–Bonferroni (chi tiết FDR & Moran's I xem results/panel_inference.csv)"
    ),
)
_PANEL_INF_TABLE_NO = TABLE_NO[0]
for row in _pi_table.rows:
    for cell in row.cells:
        for paragraph in cell.paragraphs:
            paragraph.paragraph_format.keep_with_next = True
_pi_fig_no = figure(
    "panel_inference_diagnostics.png",
    "Suy luận bảng chuẩn hóa năm (Year-FE CR1 / TWFE), biểu đồ p-value BH/BY FDR 383 không gian con và Moran's I không gian 2024",
    15.2,
)
body(f"Tổng hợp trực quan tại Hình {_pi_fig_no} và Bảng {_PANEL_INF_TABLE_NO}; số liệu đầy đủ xem results/panel_inference.{{csv,md}} và sheet 'Suy luận bảng & FDR' trong KetQua_STING_PAPI.xlsx.", italic=True)
h2("6.6. Các hạn chế còn lại")
bullets([
    ("Một mốc hồi cứu cuối (2024).", "Dự báo điểm nghiêng về vùng dày. Kết quả xếp hạng từ kịch bản sai số dùng cùng mẫu 2024, cần đối chiếu trên thêm các mốc độc lập."),
    ("Cỡ mẫu từng năm nhỏ.", "60–63 điểm/năm — nhiễu cao ở lưới mịn; cấu hình per-year bị giới hạn ở lưới thô."),
    ("So sánh qua các phiên bản khảo sát.", "Bước nhảy điểm qua năm có thể liên quan đến nội dung chỉ tiêu, mẫu khảo sát hoặc phương pháp đo. Cần đối chiếu tài liệu phương pháp trước khi quy thành cải thiện hay suy giảm thực tế."),
    ("Bản đồ chỉ có centroid.", "chưa dùng ranh giới GeoJSON (chỉ có scatter); bản đồ choropleth đầy đủ không nằm trong phạm vi báo cáo này (choropleth đã tích hợp trong dashboard Streamlit)."),
    ("Chỉ số hình học cần ít nhất hai cụm.", "Các cấu hình DBSCAN chỉ tạo một cụm được ghi n/a ở cột chỉ số không tính được."),
    ("Nguồn ngoài không đồng đều.", "PCI 2023–2024 chỉ Top-30 (chọn mẫu — tách khỏi lưới đủ 63 tỉnh); GRDP chỉ 2018–2024 (2024 = Sơ bộ); rác thải GSO trống hoàn toàn 2018 (305/882 ô, loại khỏi kiểm định chính); WDI chuỗi không đều (giường bệnh dừng 2017, chi y tế thiếu 2024) — mọi thống kê external khai báo số ô chạy/tổng ô và không nội suy."),
    ("Mật độ y tế snapshot 2020.", "một năm duy nhất, đếm số điểm không phải số giường; 10 tỉnh không có điểm trong nguồn; độ phủ nguồn hạn chế nên không coi đó là không có cơ sở y tế trên thực tế."),
    ("Giới hạn kiểm định gộp, suy luận bảng và tính hoán đổi.", "Các nguồn ngoài chỉ hỗ trợ đối chiếu mô tả; kiểm định gộp bỏ qua phụ thuộc nội tỉnh nên sau hiệu chỉnh Year-FE CR1 (mục 6.5.2, Bảng " + str(_PANEL_INF_TABLE_NO) + "), tín hiệu PCI nhánh 2D biến mất hoàn toàn (p = 0,7007), còn 8D Quantile mc=7 đạt Holm nội họ (0,0468), chưa đạt Holm 6 phép chính (0,0937) và TWFE p = 0,3420 chưa bác bỏ 0. Đồng thời Split-Conformal chịu vi phạm nhẹ giả định hoán đổi theo chuỗi thời gian, và Nested Temporal CV chỉ ra +0,0511 lạc quan chọn tham số ở C3 balanced."),
])
h2("6.7. Hướng phát triển chưa thực hiện (công việc tương lai)")
bullets([
    ("Thẩm định mù đôi 16 hồ sơ độc lập.", "Hiện đã chuẩn bị sẵn khung dữ liệu và bộ hồ sơ phi-PAPI (cases.csv + external_dossier.csv, blind_review_scorecard.csv), nhưng bước tổ chức ≥ 2 chuyên viên độc lập chấm điểm mù đôi 16 trường hợp trước khi mở khóa đối chiếu nhãn STING vẫn chưa thực hiện — đây là điều kiện tiên quyết trước khi dùng nhãn tham chiếu địa phương."),
    ("Kiểm định tiền cứu ngoài mẫu PAPI 2025.", "Khi dữ liệu PAPI 2025 được công bố, áp dụng nguyên văn scaler, lưới STING đóng băng, mô hình Ridge/QuantileSTING và bộ phân loại có hiệu chỉnh Platt + ngưỡng nhân quả để đánh giá hiệu năng tiền cứu thực thụ không qua lựa chọn hồi cứu."),
    ("Nghiên cứu định tính và phỏng vấn thực địa.", "Tổ chức đối chiếu hồ sơ địa phương và phỏng vấn bán cấu trúc tại 3–5 tỉnh thuộc hai cực ô thưa (−1) hoặc có bước ngoặt quỹ đạo chỉ tiêu 6.1 nhằm giải thích bối cảnh quản trị ngoài phạm vi biến số định lượng."),
    ("Chọn lại đặc trưng bên trong từng cửa sổ trượt.", "Trên chuỗi thời gian dài hơn (> 14 năm), triển khai quy trình tái chọn cả cặp đặc trưng, lưới STING và siêu tham số bên trong mỗi cửa sổ lùi thời gian mà không cố định trước cấu hình từ giai đoạn 2021–2022."),
])


h1("CHƯƠNG 7. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN")
h2("7.1. Kết luận")
bullets([
    ("Giá trị thống kê và ứng dụng trực tiếp từ phân cụm STING trên 63 tỉnh.", "Từ nhãn lưới đóng băng (Cụm 2 và ô thưa −1) kết hợp ngưỡng rà soát nội bộ 6.1 = 1,8791, đồ án xuất bảng thống kê bàn giao 63 tỉnh năm 2024 gồm 48 tỉnh trong vùng dày (76,2%, với 5 tỉnh giữ Cụm 2 suốt 14/14 năm và 7 tỉnh rìa dưới có 6.1 < 1,8791), 8 tỉnh ô thưa phía điểm cao để đối sánh cải cách (12,7%, trung vị 4.2 = 2,235), 5 tỉnh ô thưa ưu tiên rà soát y tế 6.1 (7,9%, trung vị 6.1 = 1,787 dù trung vị GRDP đạt 104,26 triệu/người so với 80,97 triệu/người ở vùng dày — đối chiếu mô tả, không suy nhân quả) và 2 tỉnh thiếu dữ liệu 2024 (3,2%). Ma trận dịch chuyển 2023→2024 tách rạch ròi 7 tỉnh rời Cụm 2 thành 5 tỉnh đi lên biên điểm cao và 2 tỉnh đi xuống rìa 6.1, kết hợp quỹ đạo 2D 2011–2024 (53/63 tỉnh cải thiện kép), bảng Excel 30 sheet, dashboard Streamlit và phiếu rà soát A4 từng địa phương."),
    ("Kiểm tra cài đặt STING.", "ARI 0,950 trên bộ dữ liệu giả lập; bất biến hoàn toàn 869/869 điểm trước chuẩn hóa z-score từng chiều; vượt trội Agglomerative Ward k=3 và K-Means k=2 về độ ổn định giữ nhãn trên 200 bootstrap theo tỉnh (0,8742 vs 0,7071). Truy vấn phân cấp query_top_down khớp tuyệt đối exact_match = 1,0 và tăng tốc 1,50×–1,92× trên hộp lõi chặt."),
    ("Kết quả phụ thuộc phạm vi và cách chia lưới.", f"Trên hai chỉ tiêu chính (4.2, 6.1) với lưới đều 16×16, một cụm lớn chiếm ưu thế. Mở rộng đa chiều bằng QuantileSTING và Subspace CLIQUE (mục 5.4) hạ nhiễu 8D d1–d8 xuống {_pct(_hd_d8_q4['noise_ratio']).replace('.', ',')} (Silh. +{_f3(_hd_d8_q4['silhouette_orig']).replace('.', ',')}) và tách được chế độ đa cụm trên 8 tiểu chỉ tiêu (phủ {_pct(_hd_q7['coverage_train']).replace('.', ',')} train / {_pct(_hd_q7['holdout_2024_cov']).replace('.', ',')} năm 2024; 4D CLIQUE Quantile đạt Silh. {_f3(_hd_cq4['silhouette_orig']).replace('.', ',')}), trong khi vẫn khẳng định 2D giữ lưới đều. Suy luận Year-FE CR1 (mục 6.5.2) giữ tín hiệu PCI cho 8D Quantile mc=7 ở Holm nội họ 8D, chưa đạt Holm 6 phép chính, và TWFE không bác bỏ 0."),
    ("Dự báo chỉ tiêu, khoảng Conformal và phân loại nhãn lưới.", "Hồi quy Ridge (và ElasticNet trên W=7) giảm MAE so với giữ điểm 2023 và đạt ý nghĩa CR1/Bootstrap trên 366 cặp OOF (p CR1 = 0,00191). Khoảng Conformal 90% phủ 94,9% (lệch thành 93,2% với Rolling W2, precision cảnh báo 4/28). Phân loại C3/C1 tăng Macro-F1 CV lên 0,524, nhưng Nested CV (+0,0511 lạc quan) và hiệu chỉnh Platt/ngưỡng nhân quả cho thấy GaussianNB ổn định nhất theo cấu trúc (0,556 Nested Macro-F1)."),
    ("Rà soát thang đo & kiểm chứng kỹ thuật.", "Sàng lọc đánh dấu 23/37 chỉ tiêu và 109 ô 0.0→NaN; toàn bộ hệ thống kiểm thử tự động và quy trình tái lập gói ZIP hoạt động nhất quán trên ba hệ điều hành."),
])
h2("7.2. Hướng phát triển")
body(f"Trọng tâm tiếp theo tập trung vào bốn công việc chưa thực hiện nêu tại mục 6.7: (1) thực hiện chấm điểm mù đôi 16 hồ sơ địa phương phi-PAPI bởi chuyên viên độc lập; (2) kiểm định tiền cứu trên dữ liệu PAPI 2025 ngay khi công bố; (3) phỏng vấn thực địa tại 3–5 tỉnh ô thưa; và (4) lặp lại toàn bộ quy trình chọn đặc trưng trong từng cửa sổ trượt dài hạn (toàn bộ các hướng định lượng E1–E4 và Exp A–E đã hoàn tất, tích hợp vào dashboard app.py, notebook và tổng hợp tại Chương 5, Bảng {_FW_TABLE_NO}).")
h2("7.3. Lời cuối")
body("Đồ án cung cấp một biến thể STING có kiểm thử, quy trình dữ liệu có rà soát thang đo và hệ thống thí nghiệm tái lập được. Các kết quả mở rộng cho thấy độ nhạy với cấu hình và giới hạn khi diễn giải nhãn cụm. Kết quả hỗ trợ mô tả dữ liệu, chưa chứng minh cấu trúc xã hội hay quan hệ nhân quả.")
h2("7.4. Khai báo sử dụng công cụ hỗ trợ")
body("Nhóm dùng trợ lý AI để hỗ trợ viết script, trực quan hóa, gỡ lỗi và kiểm tra kỹ thuật; quy trình kiểm tra kỹ thuật được mô tả tại rehearsal_log.md mục A. Hai thành viên chịu trách nhiệm rà soát nguồn, tái lập kết quả và giải thích phương pháp cùng giới hạn của bài nộp. Chạy thử kỹ thuật không thay cho luyện thuyết trình và hỏi đáp của nhóm.")


h1("PHỤ LỤC A — LỆNH TÁI LẬP VÀ KIỂM TRA").paragraph_format.page_break_before = True
body(f"Các lệnh chạy từ thư mục gốc repo (tổng hợp trong Bảng {TABLE_NO[0] + 1}); cột phải ghi đầu ra cần đối chiếu. Môi trường gốc của dự án: Python 3.14.2, Windows 11, dependencies trong requirements.txt.")
table(["Lệnh", "Kỳ vọng"], [
    ["python scripts/data/build_panel.py", "data/processed/papi_panel_63_2011_2024.csv (882×41); log 2 định dạng nguồn"],
    ["python scripts/data/build_scale_metadata.py", "data/processed/papi_panel_scale_metadata.csv (37 chỉ tiêu, phạm vi điểm và cờ năm đổi thang)"],
    ["python scripts/data/check_data.py", "PASS — ≥500 hàng, ≥10 cột số; in danh sách cờ audit thang đo (23/37 heuristic)"],
    ["python scripts/data/crosscheck_mendeley.py", "max |diff| = 0.0; ghi reports/crosscheck_mendeley.md"],
    ["python scripts/data/preprocessing_audit.py", "results/preprocessing_audit.{csv,md} (kiểm tra làm sạch → tích hợp → biến đổi)"],
    ["python scripts/data/preprocessing_sensitivity.py", "results/preprocessing_sensitivity.{csv,md} (độ nhạy A dropna vs B median vs C winsorize z=3)"],
    ["python -m nbconvert --to notebook --execute --inplace notebooks/Nhom15_TienXuLy_PAPI.ipynb", f"thực thi thành công, {PREPROC_CODE_CELLS} code cells, {PREPROC_IMGS} hình, 0 lỗi (gọi src/preprocessing.py: PREPROCESSING_PIPELINE 6 bước & thử nghiệm làm sạch/biến đổi)"],
    ["python -m pytest tests -q", "toàn bộ kiểm thử đạt"],
    ["python scripts/analysis/predict_sweep.py", "chọn cấu hình train-only; ghi models/predict_config.json + results/predict_config_search.csv"],
    ["python scripts/analysis/predict_demo.py", "Gán điểm PAPI đã quan sát vào lưới lịch sử. results/predict_summary.md"],
    ["python scripts/figures/forecast_papi_grid.py", "Dự báo hai chỉ tiêu và tạo bảng sai số, kết quả từng tỉnh và hình đối chiếu."],
    ["python scripts/supervised/predict_supervised.py", "Thí nghiệm học phần đơn chỉ tiêu 6.1 và phân loại theo nhãn lưới (gồm C3/C1 balanced)."],
    ["python scripts/analysis/run_analysis.py", "metrics.csv, per_year.csv, robustness.csv, evolution/map hình, analysis_summary.md"],
    ["python scripts/data/build_external_master.py", "data/processed/external_master_63_2011_2024.csv (882×59, mask tường minh) + results/external_master_summary.md"],
    ["python scripts/analysis/external_validation.py", "results/external_validation.md + results/external_validation.csv + 4 hình external_* (ANOVA/Kruskal PCI, y tế 2020, GRDP, WDI)"],
    ["python -E scripts/analysis/poverty_validation.py", "results/poverty_validation.md + results/poverty_validation.csv + results/figs/external_poverty_by_cluster.png (KW gộp thô & đã-trừ-median-năm; Mann–Whitney nhiễu vs cụm 2)"],
    ["python -E scripts/analysis/stakeholder_summary.py --with-excel", "results/stakeholder_province_summary_2024.csv (63 tỉnh), stakeholder_summary.md, stakeholder_quadrants_2024.png + KetQua_STING_PAPI.xlsx"],
    ["python -E scripts/supervised/regression_deep_analysis.py", "results/regression_deep_analysis.{csv,md}, regression_conformal_2024.csv, results/figs/regression_diagnostics_deep.png + sheet Hồi quy chuyên sâu"],
    ["python -E scripts/analysis/high_dim_sting.py", "results/high_dim_sting.{csv,md}, high_dim_sting_subspaces.csv, results/figs/high_dim_sting_analysis.png + sheet STING đa chiều"],
    ["python -E scripts/analysis/panel_inference.py", "results/panel_inference.{csv,md}, results/figs/panel_inference_diagnostics.png + sheet Suy luận bảng & FDR (Year-FE CR1, TWFE, Holm/BH/BY, Moran's I)"],
    ["python scripts/analysis/academic_rigor_experiments.py", "results/rigor_*.csv (5 tệp Exp A–E), results/academic_rigor_summary.md, 2 hình results/figs/rigor_*.png & sheet Kiểm toán chuẩn mực Exp A-E"],
    ["python -E scripts/analysis/sting_2d_deep_dive.py", "results/sting_2d_deep_dive.{csv,md}, results/sting_2d_trajectories_63.csv, results/figs/sting_2d_deep_dive.png & sheet STING 2D chuyên sâu"],
    ["python -m nbconvert --to notebook --execute --inplace notebooks/Nhom15_STING_PAPI.ipynb", f"thực thi thành công, {NB_CELLS} cells, {NB_IMGS} hình nhúng (đếm từ notebook đã execute)"],
    ["python scripts/deliverables/build_report.py", "reports/Nhom15_BaoCao_STING_PAPI.docx"],
], widths=[9.8, 6.0], caption=tbl_caption("Danh sách lệnh tái lập và kết quả kỳ vọng"))
body("Dùng python -m pytest và python -m nbconvert để gọi đúng môi trường Python đang cài thư viện. Dữ liệu gốc data/raw/ bất biến; panel tái tạo từ raw bằng build_panel.py. Gói Mendeley gốc lưu ở data/raw/mendeley/mendeley_replication.zip (DOI 10.17632/wbk42j9wc8.1); bốn tệp đã giải nén được dùng trực tiếp.")










def _md_read(name):
    return (ROOT / "results" / name).read_text(encoding="utf-8")


def _md_rx(pattern, text):
    m = re.search(pattern, text, re.MULTILINE)
    if m is None:
        raise ValueError(f"Phụ lục B: không khớp pattern {pattern!r}")
    return m


def _md_between(text, start, end=None):
    i = text.index(start)
    j = text.index(end, i) if end is not None else len(text)
    return text[i:j]


def _md_rows(block):
    for ln in block.splitlines():
        ln = ln.strip()
        if ln.startswith("|") and ln.endswith("|") and "---" not in ln:
            yield [c.strip() for c in ln.strip("|").split("|")]


def _md_kw(sec):
    return _md_rx(r"\*\*Kruskal–Wallis\*\*: H = ([\d.]+), df = (\d+), "
                  r"p = ([\d.eE+-]+) \(n = (\d+);", sec)


def _md_medians(sec):
    return [{"cl": c[0], "n": c[2], "median": c[3]} for c in _md_rows(sec)
            if len(c) == 8 and c[0].lstrip("-").isdigit()]


def _grpm(med_list, cl):
    m = next(x for x in med_list if x["cl"] == cl)
    return f"{m['median']} (n = {m['n']})"



_A = _md_read("protocol_sensitivity.md")
_A3 = _md_between(_A, "## 3.", "## 4.")
_A4 = _md_between(_A, "## 4.", "## 5.")
_A5 = _md_between(_A, "## 5.", "## 6.")
_A6 = _md_between(_A, "## 6.", "## 7.")
_A7 = _md_between(_A, "## 7.", "## 8.")
_A8 = _md_between(_A, "## 8.", "## 9.")
_A_M = _md_rx(r"Khớp giá trị từng trường trên (\d+)/(\d+) dòng", _A3)
_A_MATCH = f"{_A_M.group(1)}/{_A_M.group(2)}"
_A_ORDER = _md_rx(r"Khớp cả THỨ TỰ (\d+) dòng sau sort như gốc: (True|False)", _A3)
_A_PASS = [{"feat": c[0], "cfg": c[1], "sizes": c[3], "score": c[8]}
           for c in _md_rows(_A3)
           if len(c) == 9 and c[0].startswith("sd_") and "+" in c[0]]
assert len(_A_PASS) == 4, "Phụ lục B: bảng 4 dòng pass bộ lọc cũ lệch định dạng"
_A_WINNER = next(r for r in _A_PASS if r["feat"] == "sd_4_2+sd_6_1")
_A_ZERO = _md_rx(r"pass bộ lọc sửa \((\d+)/(\d+)\)", _A4)
_A_MCS_MOD = _md_rx(r"## 4\. Bộ lọc SỬA — kết quả chính \(mcs = ([\d.]+)\)",
                    _A4).group(1)
_A_CONT = _md_rx(r"Tổ hợp gần đạt nhất \(trong nhóm đạt k/noise/coverage, "
                 r"(\d+)/(\d+) tổ hợp\): `([\w+]+)` \(([\d/]+)\) — min_share = "
                 r"([\d.]+) \(còn thiếu ([\d.]+) để đạt ([\d.]+)\), "
                 r"largest_sửa = (\d+\.\d+)", _A4)
_A_CONT_OLD = next(r["score"] for r in _A_PASS
                   if r["feat"] == _A_CONT.group(3) and r["cfg"] == _A_CONT.group(4))
_A_CONT_DELTA = _vn(f"{float(_A_CONT_OLD) - float(_A_WINNER['score']):.4f}")
_A_MCS = {c[0]: c[1] for c in _md_rows(_A7)
          if len(c) == 5 and re.fullmatch(r"0\.\d+", c[0])}
assert len(_A_MCS) == 3, "Phụ lục B: bảng độ nhạy mcs phải đủ 3 dòng"
_A_ONLY5 = _md_rx(r"chỉ (\d+)/(\d+) tổ hợp có largest_sửa ≤ ([\d.]+), và cả nhóm "
                  r"này có noise_train ([\d.]+[–-][\d.]+), coverage "
                  r"([\d.]+[–-][\d.]+)", _A7)
_A_TOP5R1 = next(c for c in _md_rows(_A5)
                 if len(c) == 13 and c[0] == "1" and c[1].startswith("sd_"))
_A_TOP1 = _md_rx(r"top-1 toàn bảng là \*\*([\w+]+)\*\* \(([\d/]+)\) với score_sửa "
                 r"([\d.]+)", _A6)
_A_FZ_LG = _md_rx(r"\| largest_sửa \(non-noise\) \| ([\d.]+) — vượt ngưỡng ([\d.]+) "
                  r"thêm ([\d.]+) \|", _A6)
_A_FZ_MS = _md_rx(r"\| min_share \(non-noise\) \| ([\d.]+) — thiếu ([\d.]+) so với "
                  r"mcs=([\d.]+) \|", _A6)
_A_FZ_SM = _md_rx(r"\| score_sửa của cấu hình đóng băng \| ([\d.]+) \|", _A6).group(1)
_A_SCORE_PUB = _md_rx(r"\| score công bố \(bộ lọc cũ\) \| ([\d.]+) \|",
                      _A6).group(1)
assert float(_A_SCORE_PUB) == float(_A_WINNER["score"]), \
    "Phụ lục B: score công bố ở mục 6 lệch dòng winner mục 3"
_A_GAP_MOD = _md_rx(r"score_sửa: top-1 toàn bảng \(không pass bộ lọc sửa\) − đóng băng "
                    r"\| ([\d.]+) \|", _A6).group(1)
_A_GAP_OLD = _md_rx(r"khoảng cách score \(công thức cũ\): top-1 − [\d.]+ \| ([\d.]+) \|",
                    _A6).group(1)
_A_ST_TOP = _md_rx(r"top-1 toàn bảng `([\w+]+)` \(([\d/]+)\) có stable_mc_pm1 = "
                   r"\*\*(True|False)\*\*", _A8)
_A_ST_CONT = _md_rx(r"`([\w+]+)` \(([\d/]+)\): stable_mc_pm1 = \*\*(True|False)\*\*",
                    _A8)


_B = _md_read("cluster_profile.md")
_B_PCI = _md_between(_B, "### 2.1)", "### 2.2)")
_B_POV = _md_between(_B, "### 2.2)", "### 2.3)")
_B_HEA = _md_between(_B, "### 2.3)", "### 2.4)")
_B_GRD = _md_between(_B, "### 2.4)", "### 2.5)")
_B_URB = _md_between(_B, "### 2.5)", "## 3)")
_B_BOOT = _md_between(_B, "## 3)", "## 4)")
_B_KW = {"pci": _md_kw(_B_PCI), "pov": _md_kw(_B_POV), "hea": _md_kw(_B_HEA),
         "grd": _md_kw(_B_GRD), "urb": _md_kw(_B_URB)}
_B_MED_PCI = _md_medians(_B_PCI)
_B_MED_POV = _md_medians(_B_POV)
_B_MED_GRD = _md_medians(_B_GRD)
assert len(_B_MED_PCI) == len(_B_MED_POV) == 4, \
    "Phụ lục B: bảng median PCI/nghèo phải đủ 4 nhóm"
assert len(_B_MED_GRD) == 3, "Phụ lục B: bảng median GRDP phải đủ 3 nhóm"
_B_SEED = _md_rx(r"seed \*\*(\d+)\*\* = `numpy\.random\.default_rng\(\d+\)`",
                 _B).group(1)
_B_NBOOT = _md_rx(r"\*\*Bootstrap\*\*: (\d+) lần resample CÓ hoàn lại "
                  r"\*\*theo TỈNH\*\*", _B).group(1)
_B_KEEP_ALL, _B_SIL = None, None
for c in _md_rows(_B_BOOT):
    if len(c) == 6 and c[4].startswith("["):
        if "Silhouette" in c[0]:
            _B_SIL = c
        else:
            _B_KEEP_ALL = c
assert _B_KEEP_ALL is not None and _B_SIL is not None, \
    "Phụ lục B: bảng bootstrap mean/CI lệch định dạng"
_B_SIL_REF = _md_rx(r"silhouette của model gốc trên train \(không nhiễu\) = "
                    r"\*\*([\d.]+)\*\*", _B_BOOT).group(1)
_B_KEEP = [c for c in _md_rows(_B_BOOT)
           if len(c) == 6 and c[1].endswith("%") and c[5].endswith("/200")]
assert len(_B_KEEP) == 4, "Phụ lục B: bảng giữ nhãn theo nhãn gốc phải đủ 4 nhóm"
_B_JAC = {c[0]: (c[1], c[2]) for c in _md_rows(_B_BOOT)
          if len(c) == 3 and c[0] in ("0", "1", "2") and "/200" in c[2]}
assert len(_B_JAC) == 3, "Phụ lục B: bảng Jaccard phải đủ 3 cụm gốc"
_B_ZERO_N = len([p for p in next(ln for ln in _B_HEA.splitlines()
                                 if "0-thật" in ln).split("):", 1)[1].split(",")
                 if p.strip()])


_C = _md_read("supervised_depth.md")
_C_RIDGE = _md_between(_C, "### Ridge hồi quy — R²", "### LogisticRegression")
_C_LR = _md_between(_C, "### LogisticRegression", "- Hình:")
_C_IMPT = _md_between(_C, "### Trên train 2011–2022 (in-sample)", "### Trên holdout")
_C_IMPH = _md_between(_C, "### Trên holdout 2023→2024", "- Hình:")
_C_RES3 = _md_between(_C, "## 3) Residual diagnostics", "### 3a)")
_C_LARGE = _md_between(_C, "### 3b)", "### 3c)")
_C_TOP = _md_between(_C, "### 3c)", "## Phạm vi")


def _md_lc(sec):
    return [(c[0], c[1], c[4]) for c in _md_rows(sec)
            if len(c) == 5 and re.fullmatch(r"\d{4}", c[0])]


def _md_imp(sec):
    out = [(c[1].replace("`", ""), c[2]) for c in _md_rows(sec)
           if len(c) == 5 and c[0].isdigit() and c[1].startswith("`sd_")]
    return out[:3]


_C_RIDGE_LC = _md_lc(_C_RIDGE)
_C_LR_LC = _md_lc(_C_LR)
assert len(_C_RIDGE_LC) == len(_C_LR_LC) == 7, \
    "Phụ lục B: learning curve phải đủ 7 origin 2016–2022"
_C_RIDGE_MIN = min(_C_RIDGE_LC, key=lambda t: float(t[2]))
_C_RIDGE_MAX = max(_C_RIDGE_LC, key=lambda t: float(t[2]))
_C_IMP_TR = _md_imp(_C_IMPT)
_C_IMP_HO = _md_imp(_C_IMPH)
assert len(_C_IMP_TR) == len(_C_IMP_HO) == 3, \
    "Phụ lục B: permutation importance phải đủ top-3 cả 2 bảng"
_C_RES_M = _md_rx(r"Holdout (\d+) cặp \(origin 2023 → đích 2024\): residual mean "
                  r"(-?[\d.]+), median (-?[\d.]+), sd (-?[\d.]+), min (-?[\d.]+), "
                  r"max (-?[\d.]+), MAE ([\d.]+)", _C_RES3)
assert float(_C_RES_M.group(2)) > 0, \
    "Phụ lục B: residual mean holdout phải dương (dự báo thấp hơn thực tế)"
_C_SUP_MAE = next(r["holdout_mae"] for r in SUP_ROWS
                  if r["task"] == "regression" and r["model"] == "ridge")
assert float(_C_SUP_MAE) == float(_C_RES_M.group(7)), \
    "Phụ lục B: MAE holdout parse từ supervised_depth.md lệch supervised_metrics.csv"
_C_POP = _md_rx(r"Median dân số 2023 \(của chính (\d+) tỉnh holdout\) = "
                r"([\d.]+) nghìn", _C_LARGE)
_C_LGSM = {c[0]: c for c in _md_rows(_C_LARGE)
           if len(c) == 7 and c[0] in ("lớn", "nhỏ")}
assert set(_C_LGSM) == {"lớn", "nhỏ"}, "Phụ lục B: bảng residual lớn/nhỏ lệch định dạng"
_C_TOP5 = [(c[1], c[6]) for c in _md_rows(_C_TOP) if len(c) == 7 and c[0].isdigit()]
assert len(_C_TOP5) == 5, "Phụ lục B: top-5 tỉnh lệch nhất phải đủ 5 dòng"
_C_TOP5_POS = all(float(r) > 0 for _, r in _C_TOP5)
_C_SEED = _md_rx(r"permutation importance dùng seed (\d+), n_repeats=(\d+)", _C)
assert _C_SEED.group(1) == _B_SEED, "Phụ lục B: seed các lane không thống nhất"
_C_HYPER = _md_rx(r"Ridge alpha=([\d.]+), LogisticRegression C=([\d.]+), "
                  r"RF max_depth=(\d+), min_samples_leaf=(\d+)", _C)
_C_CHECK = _md_rx(r"ridge CV R²=([\d.]+) / holdout MAE=([\d.]+) và RF CV R²=([\d.]+)",
                  _C)
_MDD = (ROOT / "reports" / "model_deep_dive.md").read_text(encoding="utf-8")
_MDD_VER = _md_rx(r"\*\*Phiên bản (\d+)\*\*", _MDD).group(1)
_MDD_DATE = _md_rx(r"\*\*Ngày:\*\* (\d{4}-\d{2}-\d{2})", _MDD).group(1)

h1("PHỤ LỤC B — PHÂN TÍCH CHUYÊN SÂU MÔ HÌNH").paragraph_format.page_break_before = True
body("Phụ lục tổng hợp các kiểm tra bổ sung về độ nhạy của quy trình chọn cấu hình, hồ sơ và độ ổn định của cụm, cùng chẩn đoán mô hình giám sát. Các phép thử giữ nguyên cấu hình chính đã công bố. Số liệu chi tiết và mã tái lập được lưu trong reports/model_deep_dive.md và các kết quả được dẫn ở từng mục dưới đây.")

h2("B.1. Độ nhạy quy trình chọn cấu hình")
bullets([
    ("Đối chiếu kết quả tái lập bộ lọc ban đầu.",
     f"{_A_MATCH} dòng khớp từng trường (k, sizes_top5, noise, largest, coverage, "
     f"stable, score, pass), khớp cả thứ tự {_A_ORDER.group(1)} dòng sau sort; 4 "
     f"dòng đạt bộ lọc khớp kết quả đã báo cáo ({' / '.join(r['score'] for r in _A_PASS)}) — "
     f"cấu hình được chọn là {_A_WINNER['feat']} ({_A_WINNER['cfg']}, sizes {_A_WINNER['sizes']}, "
     f"score {_A_WINNER['score']})."),
    ("Bộ lọc sửa (tỷ trọng cụm lớn nhất trên các điểm thuộc cụm và tỷ trọng cụm nhỏ nhất ≥ mcs): không có "
     "ứng viên nào đạt.",
     f"{_A_ZERO.group(1)}/{_A_ZERO.group(2)} tổ hợp đạt tại mcs = {_A_MCS_MOD}; "
     f"chính cấu hình đóng băng {_A_WINNER['feat']} ({_A_WINNER['cfg']}) không đạt bộ lọc: "
     f"largest_sửa = {_A_FZ_LG.group(1)} > {_A_FZ_LG.group(2)} (vượt "
     f"{_A_FZ_LG.group(3)}), min_share = {_A_FZ_MS.group(1)} < {_A_FZ_MS.group(3)} "
     f"(thiếu {_A_FZ_MS.group(2)}), score_sửa = {_A_FZ_SM} vs score công bố "
     f"{_A_SCORE_PUB}."),
    ("Độ nhạy MIN_CLUSTER_SHARE: kết quả không đổi ở cả 3 ngưỡng.",
     f"Số tổ hợp đạt = {_A_MCS['0.02']} (mcs 0.02) / {_A_MCS['0.05']} (0.05) / "
     f"{_A_MCS['0.1']} (0.1); vì chỉ {_A_ONLY5.group(1)}/{_A_ONLY5.group(2)} tổ "
     f"hợp có largest_sửa ≤ {_A_ONLY5.group(3)} và cả nhóm có noise_train "
     f"{_A_ONLY5.group(4)}, coverage {_A_ONLY5.group(5)} — các cấu hình có tỷ trọng cụm cân bằng hơn trong phần điểm thuộc cụm đều đi kèm tỷ lệ nhiễu cao và độ phủ thấp."),
    ("Điểm cao nhất toàn bảng là giải suy biến.",
     f"top-1 {_A_TOP1.group(1)} ({_A_TOP1.group(2)}) score_sửa = "
     f"{_A_TOP1.group(3)} nhưng k = {_A_TOP5R1[3]} — không đạt {_A_TOP5R1[12].replace('+', ' và ')}; "
     f"ứng viên gần đạt nhất (đạt k/noise/coverage, {_A_CONT.group(1)}/"
     f"{_A_CONT.group(2)} tổ hợp): {_A_CONT.group(3)} ({_A_CONT.group(4)}) — "
     f"min_share = {_A_CONT.group(5)}, còn thiếu {_A_CONT.group(6)} để đạt "
     f"{_A_CONT.group(7)}, largest_sửa = {_A_CONT.group(8)}; stable_mc_pm1: "
     f"top-1 = {_A_ST_TOP.group(3)}, ứng viên = {_A_ST_CONT.group(3)} — trùng "
     "stable = False của cả 4 dòng đạt bộ lọc ban đầu."),
    ("Khoảng cách điểm với cấu hình đóng băng.",
     f"score_sửa: top-1 − đóng băng = {_A_GAP_MOD}; công thức cũ: top-1 − "
     f"{_A_SCORE_PUB} = {_A_GAP_OLD}; ứng viên gần nhất (score cũ {_A_CONT_OLD}) "
     f"= {_A_CONT_DELTA} so với {_A_SCORE_PUB} — không có ứng viên thay thế trong "
     "phạm vi bộ lọc đã thử. Mọi giao thức mới cần được xác định trước một mốc đánh giá độc lập."),
])
body("Số liệu đầy đủ: results/protocol_sensitivity.md (kèm protocol_sensitivity.csv, "
     "results/figs/protocol_sensitivity_grid.png). Tái lập: "
     "python -E scripts/analysis/protocol_sensitivity.py.", italic=True)

h2("B.2. Hồ sơ và độ ổn định của cụm")
bullets([
    ("Tính lại kết quả PCI trên cùng tập quan sát đã ghép.",
     f"Kruskal–Wallis H = {_B_KW['pci'].group(1)}, df = {_B_KW['pci'].group(2)}, "
     f"p = {_B_KW['pci'].group(3)} (n = {_B_KW['pci'].group(4)} ô, 2011–2022); "
     f"trung vị nhóm: nhiễu {_grpm(_B_MED_PCI, '-1')}, cụm 0 "
     f"{_grpm(_B_MED_PCI, '0')}, cụm 1 {_grpm(_B_MED_PCI, '1')}, cụm 2 "
     f"{_grpm(_B_MED_PCI, '2')}."),
    ("Các kiểm định gộp khác (thăm dò).",
     f"nghèo 13 năm giao 2012–2024: H = {_B_KW['pov'].group(1)}, "
     f"p = {_B_KW['pov'].group(3)}, n = {_B_KW['pov'].group(4)} (trung vị: nhiễu "
     f"{_grpm(_B_MED_POV, '-1')}, cụm 0 {_grpm(_B_MED_POV, '0')}, cụm 1 "
     f"{_grpm(_B_MED_POV, '1')}, cụm 2 {_grpm(_B_MED_POV, '2')}); y tế 2020: "
     f"H = {_B_KW['hea'].group(1)}, p = {_B_KW['hea'].group(3)}, "
     f"n = {_B_KW['hea'].group(4)}, df = {_B_KW['hea'].group(2)} — {_B_ZERO_N} "
     f"tỉnh không có điểm cơ sở y tế trong nguồn; GRDP/người 2018–2024: H = {_B_KW['grd'].group(1)}, "
     f"p = {_B_KW['grd'].group(3)}, n = {_B_KW['grd'].group(4)} (trung vị nhiễu "
     f"{_grpm(_B_MED_GRD, '-1')} vs cụm 2 {_grpm(_B_MED_GRD, '2')}); % đô thị: "
     f"H = {_B_KW['urb'].group(1)}, p = {_B_KW['urb'].group(3)}, "
     f"n = {_B_KW['urb'].group(4)}."),
    (f"Bootstrap ổn định ({_B_NBOOT} lần, seed {_B_SEED}, lấy mẫu có hoàn lại "
     "theo tỉnh và huấn luyện lại với cấu hình cố định).",
     f"tỉ lệ giữ nhãn mean = {_B_KEEP_ALL[1]}, median = {_B_KEEP_ALL[2]}, sd = "
     f"{_B_KEEP_ALL[3]}, CI95 {_B_KEEP_ALL[4]}; silhouette non-noise mean = "
     f"{_B_SIL[1]}, CI95 {_B_SIL[4]} (hợp lệ {_B_SIL[5]}/{_B_NBOOT} lần) vs "
     f"model gốc trên train = {_B_SIL_REF}."),
    ("Hai cụm nhỏ có độ ổn định thấp hơn cụm lớn trong bootstrap.",
     f"giữ nhãn gộp: nhiễu {_B_KEEP[0][1]}, cụm 0 {_B_KEEP[1][1]} (ghép được "
     f"Jaccard > 0 chỉ {_B_JAC['0'][1]} lần, Jaccard TB {_B_JAC['0'][0]}), cụm 1 "
     f"{_B_KEEP[2][1]} ({_B_JAC['1'][1]}, J {_B_JAC['1'][0]}), cụm 2 "
     f"{_B_KEEP[3][1]} ({_B_JAC['2'][1]}, J {_B_JAC['2'][0]})."),
])
body("Số liệu đầy đủ: results/cluster_profile.md (kèm cluster_profile.csv, "
     "results/figs/deep_cluster_profile.png). Tái lập: "
     "python -E scripts/analysis/cluster_profile.py.", italic=True)

h2("B.3. Chẩn đoán mô hình giám sát")
bullets([
    ("Đối chiếu kết quả từ quy trình tính lại.",
     f"Tính lại trong bộ nhớ cho Ridge CV R² = {_C_CHECK.group(1)} / holdout MAE = "
     f"{_C_CHECK.group(2)} / RF CV R² = {_C_CHECK.group(3)} — khớp "
     f"results/supervised_metrics.csv. MAE này chênh 0,0001 so với Bảng {_FORECAST_TABLE_NO}; hai quy trình "
     "khác alpha (0,1 so với 1,0), tiêu chí CV (R² so với MAE) và tập huấn luyện "
     "(740 cặp đủ đích 6.1 so với 738 cặp đủ cả hai đích), nên không quy chênh lệch "
     "chỉ cho alpha. Siêu "
     "tham số cố định (CV train-only 2017–2022 của pipeline): Ridge alpha = "
     f"{_C_HYPER.group(1)}, LR C = {_C_HYPER.group(2)}, RF max_depth = "
     f"{_C_HYPER.group(3)} / min_samples_leaf = {_C_HYPER.group(4)}; sau đó "
     "predict_supervised.py đã tích hợp thêm hai biến thể cân bằng lớp C3 "
     "(random forest balanced, CV 0,524, được chọn làm sup_classifier.joblib) "
     "và C1 (logistic regression balanced, CV 0,486)."),
    (f"Permutation importance (RF hồi quy, seed {_C_SEED.group(1)}, n_repeats = "
     f"{_C_SEED.group(2)}): sd_6_1 có mức giảm R² lớn nhất khi bị hoán vị.",
     f"train 2011–2022 (in-sample, mean giảm R²): 1. {_C_IMP_TR[0][0]} = "
     f"{_C_IMP_TR[0][1]}; 2. {_C_IMP_TR[1][0]} = {_C_IMP_TR[1][1]}; "
     f"3. {_C_IMP_TR[2][0]} = {_C_IMP_TR[2][1]}; holdout 2023→2024 (chỉ mô tả): "
     f"1. {_C_IMP_HO[0][0]} = {_C_IMP_HO[0][1]}. sd_6_1 chính là biến đích năm "
     "trước; mô hình phụ thuộc nhiều vào thông tin của chính chỉ tiêu ở năm trước."),
    ("Learning curve expanding origin 2016→2022 (không sử dụng tập đánh giá năm 2024).",
     f"Ridge R² dao động {_C_RIDGE_MIN[2]} (origin {_C_RIDGE_MIN[0]}, "
     f"{_C_RIDGE_MIN[1]} năm train) → {_C_RIDGE_MAX[2]} (origin "
     f"{_C_RIDGE_MAX[0]}), không tăng đơn điệu; LogisticRegression macro-F1 "
     f"{_C_LR_LC[0][2]} (2016) → {_C_LR_LC[-1][2]} (2022). "
     f"Cú sụt R² xuống {_dec(float(_C_RIDGE_MIN[2]), 4)} tại origin 2020 phản ánh biến động chuyển dịch chế độ phân bố giai đoạn COVID-19 (sau 2020 tỷ lệ giữ vùng dày và điểm 6.1 thay đổi cấu trúc): phân tích cửa sổ trượt Exp E chứng minh loại bớt giai đoạn đầu bằng cửa sổ W=7 (2016–2022) cải thiện rõ R² 2024 lên {_dec(float(_w_w7r['r2']), 4)} (Ridge) và {_dec(float(_w_w7e['r2']), 4)} (ElasticNet)."),
    ("Residual Ridge holdout 2023→2024 — dự báo thấp hơn giá trị quan sát.",
     f"{_C_RES_M.group(1)} cặp: mean = {_C_RES_M.group(2)}, median = "
     f"{_C_RES_M.group(3)}, sd = {_C_RES_M.group(4)}, MAE = {_C_RES_M.group(7)} "
     f"(trùng công bố); tỉnh nhỏ (< median dân số {_C_POP.group(2)} nghìn của "
     f"{_C_POP.group(1)} tỉnh holdout) resid mean = {_C_LGSM['nhỏ'][3]} vs tỉnh "
     f"lớn = {_C_LGSM['lớn'][3]}; top-5 |residual|: "
     + "; ".join(f"{t} +{r}" for t, r in _C_TOP5)
     + (" — cả 5 đều dự báo thấp hơn giá trị quan sát" if _C_TOP5_POS else "") + "."),
])
body("Số liệu đầy đủ: results/supervised_depth.md (kèm supervised_depth.csv, "
     "results/figs/supervised_learning_curve.png, "
     "results/figs/supervised_importance.png), phần mở rộng 17 mô hình hồi quy / Conformal 90% "
     "tại results/regression_deep_analysis.md (kèm regression_deep_analysis.csv, "
     "results/figs/regression_diagnostics_deep.png), mở rộng STING đa chiều tại results/high_dim_sting.md "
     "(high_dim_sting.csv, high_dim_sting_subspaces.csv, results/figs/high_dim_sting_analysis.png) và "
     "suy luận bảng chuẩn hóa năm CR1/TWFE, FDR 383 không gian con và Moran's I phần dư tại results/panel_inference.md "
     "(panel_inference.csv, results/figs/panel_inference_diagnostics.png). Tái lập: "
     "python -E scripts/supervised/supervised_depth.py, python -E scripts/supervised/regression_deep_analysis.py, "
     "python -E scripts/analysis/high_dim_sting.py và python -E scripts/analysis/panel_inference.py.", italic=True)
body("Các kiểm tra bổ sung cần được đọc riêng cho từng nhóm: tỷ lệ giữ nhãn toàn bộ chịu ảnh hưởng lớn từ cụm chiếm ưu thế, còn hai cụm nhỏ và các đặc trưng ngoài giá trị y tế năm trước kém ổn định hơn. Những nhận xét này mô tả phạm vi thử nghiệm hiện có và không xác nhận một phân hoạch xã hội tổng quát.")


h1("TÀI LIỆU THAM KHẢO").paragraph_format.page_break_before = True
refs = [
    "Wang, W., Yang, J., Muntz, R. (1997). STING: A Statistical Information Grid Approach to Spatial Data Mining. Proc. 23rd International Conference on Very Large Data Bases (VLDB), Athens, Greece, 186–195. https://www.vldb.org/conf/1997/P186.PDF.",
    "CECODES, VFF-CRT, RTA & UNDP. Chỉ số Hiệu quả Quản trị và Hành chính công cấp tỉnh ở Việt Nam (PAPI) 2011–2024. Hà Nội. Truy cập papi.org.vn/du-lieu-papi/.",
    "Le, K. C. và cộng sự (2026). Replication data and code for: Digital Governance Capacity and Municipal Waste-Collection Performance in Vietnamese Provinces. Mendeley Data, phiên bản 1. DOI 10.17632/wbk42j9wc8.1. Giấy phép CC BY 4.0.",
    "Open Development Vietnam (OD Mekong). Ranh giới hành chính cấp tỉnh Việt Nam — GeoJSON. data.opendevelopmentmekong.net. Giấy phép CC-BY-SA 4.0.",
    "scikit-learn developers. scikit-learn: Machine Learning in Python. https://scikit-learn.org — KMeans, DBSCAN, silhouette_score, Davies–Bouldin, Calinski–Harabasz.",
    "Jain, A. K. (2010). Data clustering: 50 years beyond K-means. Pattern Recognition Letters, 31(8), 651–666.",
    "Milligan, G. W., Cooper, M. C. (1985). An examination of procedures for determining the number of clusters in a data set. Psychometrika, 50(2), 159–179.",
    "Tài liệu môn học: Học Máy — Đề cương Topic 6: Grid-based clustering (cung cấp bởi giảng viên, kỳ học 2026).",
    "VCCI – USAID. Chỉ số Năng lực cạnh tranh cấp tỉnh (PCI). pcivietnam.vn — dữ liệu công khai, tái sử dụng ghi nguồn VCCI–USAID.",
    "Tổng cục Thống kê (GSO/NSO). PX-Web pxweb.nso.gov.vn (dân số, GRDP cấp tỉnh) và Niên giám Thống kê, nso.gov.vn — dữ liệu thống kê chính thức công khai (trang bảng ghi “Bản quyền: Không”).",
    "Open Development Vietnam (OD Mekong). Health Facilities in Mekong Countries 2020. Giấy phép ODbL.",
    "World Bank. World Development Indicators (WDI) — Việt Nam (VNM), 2010–2024. CC BY 4.0.",
    "Hyndman, R. J. & Athanasopoulos, G. (2021). Forecasting: Principles and Practice (3rd ed.). OTexts. Kiểm định theo thời gian. https://otexts.com/fpp3/tscv.html.",
    "NumPy developers. numpy.argsort và numpy.sort. Tài liệu API về sắp xếp ổn định và các thuật toán theo kiểu dữ liệu. https://numpy.org/doc/stable/reference/generated/numpy.argsort.html; https://numpy.org/doc/stable/reference/generated/numpy.sort.html.",
    "Agrawal, R., Gehrke, J., Gunopulos, D., & Raghavan, P. (1998). Automatic Subspace Clustering of High Dimensional Data for Data Mining Applications (CLIQUE). Proc. ACM SIGMOD International Conference on Management of Data, 94–105.",
    "Liang, K.-Y., & Zeger, S. L. (1986). Longitudinal data analysis using generalized linear models. Biometrika, 73(1), 13–22; Cameron, A. C., Gelbach, J. B., & Miller, D. L. (2008). Bootstrap-based improvements for inference with clustered errors. Review of Economics and Statistics, 90(3), 414–427.",
    "Holm, S. (1979). A simple sequentially rejective multiple test procedure. Scandinavian Journal of Statistics, 6(2), 65–70; Benjamini, Y., & Hochberg, Y. (1995). Controlling the false discovery rate: A practical and powerful approach to multiple testing. Journal of the Royal Statistical Society: Series B, 57(1), 289–300.",
    "Vovk, V., Gammerman, A., & Shafer, G. (2005). Algorithmic Learning in a Random World. Springer; Barber, R. F., Candès, E. J., Ramdas, A., & Tibshirani, R. J. (2023). Conformal prediction beyond exchangeability. The Annals of Statistics, 51(2), 816–845.",
    "Platt, J. C. (1999). Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods. Advances in Large Margin Classifiers, 61–74; Moran, P. A. P. (1950). Notes on continuous stochastic phenomena. Biometrika, 37(1/2), 17–23.",
]
for i, r in enumerate(refs, start=1):
    para = doc.add_paragraph()
    para.paragraph_format.left_indent = Cm(0.7)
    para.paragraph_format.space_after = Pt(4)
    rr = para.add_run(f"[{i}]  ")
    set_run(rr, 12, True, TEAL)
    r2 = para.add_run(r)
    set_run(r2, 12, False, INK)

apply_reference_style(doc)
doc.save(str(OUT))
print("saved:", OUT)
