"""Kiểm tra dữ liệu của kỳ phân tích PAPI 2011–2024 trước khi tính thống kê."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.common.csv_checks import validate_csv

KEY = ["province_code", "year"]
PAIR = ["sd_4_2", "sd_6_1"]
PANEL = "papi_panel_63_2011_2024.csv"
COVERAGE = "papi_sting_coverage.csv"


def read_table(path: Path) -> pd.DataFrame:
    """Chỉ ô trống biểu thị thiếu. Chặn dòng sai độ rộng trước khi pandas tự điền."""
    data = path.read_bytes()
    validate_csv(path.name, data)
    return pd.read_csv(BytesIO(data), keep_default_na=False, na_values=[""])


def _indexed(frame: pd.DataFrame, keys: list[str], name: str) -> pd.DataFrame:
    if not set(keys).issubset(frame) or frame[keys].isna().any().any():
        raise ValueError(f"{name}: thiếu khóa {keys}")
    duplicate = frame.duplicated(keys)
    if duplicate.any():
        raise ValueError(f"{name}: trùng khóa {frame.loc[duplicate, keys].iloc[0].to_dict()}")
    return frame.set_index(keys).sort_index()


def check_panel(panel: pd.DataFrame, root: Path) -> pd.DataFrame:
    """Đối chiếu theo khóa, trả về bảng đã sắp xếp ổn định để dựng lưới."""
    folder = root / "data/processed"
    locked = _indexed(read_table(folder / "papi_panel_v1_LOCKED.csv"), KEY, "Bản khóa")
    actual = _indexed(panel, KEY, PANEL)
    names = ["province_vi", "province_ascii"]
    crosswalk = read_table(root / "data/raw/mendeley/Replication_package/data/province_crosswalk_63.csv")
    provinces = _indexed(crosswalk, ["province_code"], "Danh mục tỉnh")
    expected = pd.MultiIndex.from_product([provinces.index, range(2011, 2025)], names=KEY)
    if len(provinces) != 63 or not actual.index.equals(expected):
        raise ValueError(f"Sai khóa tỉnh–năm, cần 63 × 14. Thiếu {list(expected.difference(actual.index)[:3])}, "
                         f"thừa {list(actual.index.difference(expected)[:3])}")
    for col in names:
        if col not in actual or not actual[col].eq(actual.index.get_level_values(0).map(provinces[col])).all():
            raise ValueError(f"{col} không khớp danh mục mã tỉnh")
    meta = _indexed(read_table(folder / "papi_panel_scale_metadata.csv"), ["cot"], "Thang đo")
    if len(meta) != 37 or set(actual) != set(meta.index).union(names) or not set(PAIR) <= set(meta.index):
        raise ValueError("Danh sách 37 cột điểm không khớp bảng thang đo")
    scores = actual[meta.index]
    for col, values in scores.items():
        if not pd.api.types.is_numeric_dtype(values):
            raise ValueError(f"{col}: điểm không phải số")
        valid = values.dropna()
        if not np.isfinite(valid).all() or valid.le(0).any():
            raise ValueError(f"{col}: điểm không hữu hạn hoặc không dương")
        if col in PAIR and not valid.between(0.25, 2.5).all():
            raise ValueError(f"{col}: ngoài thang 0,25–2,5")
        counts = valid.groupby(level="year").size()
        limits = meta.loc[col, ["nam_bat_dau", "nam_ket_thuc", "so_tinh_nam_dau", "so_tinh_nam_cuoi"]]
        if counts.empty or limits.tolist() != [counts.index[0], counts.index[-1], counts.iloc[0], counts.iloc[-1]]:
            raise ValueError(f"{col}: năm thu thập hoặc số tỉnh đầu/cuối không khớp metadata")
    # Bản khóa giữ cả vị trí dữ liệu thiếu. Không cho phép điền 0 hoặc tự nội suy.
    if not locked.index.equals(actual.index) or set(locked) != set(actual):
        raise ValueError("Khóa hoặc cột khác bản khóa PAPI")
    diff = actual.compare(locked[actual.columns])
    if not diff.empty:
        raise ValueError(f"Khác bản khóa PAPI tại {diff.index[0]}, cột {list(diff.columns.levels[0])[:4]}")
    return actual.reset_index()[panel.columns]


def yearly_coverage(panel: pd.DataFrame) -> pd.DataFrame:
    """Mẫu số năm và tên tỉnh bị loại khỏi phân cụm hai chiều."""
    rows = []
    for year, group in panel.sort_values(KEY).groupby("year"):
        missing = group[PAIR].isna()
        any_missing = missing.any(axis=1)
        rows.append({
            "year": year, "provinces": len(group), "complete_pair": int((~any_missing).sum()),
            "missing_4_2_only": int((missing.sd_4_2 & ~missing.sd_6_1).sum()),
            "missing_6_1_only": int((missing.sd_6_1 & ~missing.sd_4_2).sum()),
            "missing_both": int(missing.all(axis=1).sum()),
            "excluded_provinces": ", ".join(group.loc[any_missing, "province_vi"]),
        })
    return pd.DataFrame(rows)


def load_checked_panel(root: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    folder = root / "data/processed"
    panel = check_panel(read_table(folder / PANEL), root)
    coverage = yearly_coverage(panel)
    saved = read_table(folder / COVERAGE).fillna("").sort_values("year").reset_index(drop=True)
    if not coverage.equals(saved):
        raise ValueError(f"{COVERAGE} không khớp số tỉnh và điểm thiếu trong panel")
    return panel, coverage


def check_sting_exports(panel: pd.DataFrame, root: Path) -> pd.DataFrame:
    """Ghép CSV kết quả theo mã tỉnh và năm, kiểm tra cả tỉnh chưa có nhãn."""
    results = root / "results"
    complete = _indexed(panel.dropna(subset=PAIR), KEY, PANEL)
    labels = _indexed(read_table(results / "predict_all_years.csv"), KEY, "predict_all_years")
    if not labels.index.equals(complete.index):
        raise ValueError("predict_all_years: sai tập khóa đủ hai điểm")
    columns = ["province_vi", *PAIR]
    pd.testing.assert_frame_equal(labels[columns], complete[columns], rtol=0, atol=1e-14)
    years = labels.index.get_level_values("year")
    if not labels.split.eq(np.where(years < 2024, "train", "test")).all():
        raise ValueError("predict_all_years: sai phân chia train/test")
    current = _indexed(panel.loc[panel.year.eq(2024)], ["province_code"], PANEL)
    expected = labels.xs(2024, level="year").pred_cluster.reindex(current.index)
    observed = _indexed(read_table(results / "papi_observed_grid_2024.csv"), ["province_code"], "observed")
    summary = _indexed(read_table(results / "stakeholder_province_summary_2024.csv"), ["province_code"], "summary")
    stability = _indexed(read_table(results / "sting_stability_2024.csv"), ["province_code"], "stability")
    pd.testing.assert_frame_equal(summary[observed.columns], observed, rtol=0, atol=1e-14)
    pd.testing.assert_frame_equal(observed[columns + ["year"]], current[columns + ["year"]], rtol=0, atol=1e-14)
    pd.testing.assert_frame_equal(stability[columns], current[columns], rtol=0, atol=1e-14)
    for series in (observed.cluster, stability.reference_cluster):
        pd.testing.assert_series_equal(series, expected, check_names=False, check_exact=True)
    if not observed.grid_status.eq("missing_score").equals(expected.isna()):
        raise ValueError("Trạng thái thiếu điểm không khớp nhãn 2024")
    phases = [f"phase_{x:.2f}_{y:.2f}" for x in (0, .25, .5, .75) for y in (0, .25, .5, .75)]
    if set(stability.filter(regex="^phase_")) != set(phases):
        raise ValueError("Cần đúng 16 vị trí lưới")
    flags = stability[phases + ["inside_without_history"]]
    missing = expected.isna()
    if (flags.loc[missing].notna().any().any() or stability.phases_inside[missing].notna().any()
            or not flags.loc[~missing].isin([0, 1]).all().all()
            or not flags.loc[~missing, phases[0]].eq(expected[~missing].ge(0)).all()
            or not flags.loc[~missing, phases].sum(axis=1).eq(stability.phases_inside[~missing]).all()):
        raise ValueError("Sai trạng thái hoặc tổng số lần vào vùng dày trong 16 vị trí lưới")
    # Match the nullable integer columns produced by province_stability, including missing rows.
    return stability.astype({col: "Int64" for col in ["reference_cluster", "phases_inside", *flags]})
