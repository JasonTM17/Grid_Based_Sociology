"""Kiểm tra bảng PAPI, CSV kết quả STING và ngưỡng kích thước của môn học.

python scripts/data/check_data.py
python scripts/data/check_data.py --write-coverage
python scripts/data/check_data.py [duong_dan_csv_hoac_parquet]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from scripts.common.papi_pred_common import REGRESSION_FEATURES as PRED_FEATURES_8  # noqa: E402
from scripts.common.papi_quality import (  # noqa: E402
    COVERAGE, PANEL, check_panel, check_sting_exports, load_checked_panel, read_table, yearly_coverage,
)
from src.preprocessing import scale_audit  # noqa: E402

MIN_ROWS = 500
MIN_COLS = 10


def load(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)
    return read_table(path)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path)
    parser.add_argument("--write-coverage", action="store_true", help="Tạo lại bảng số tỉnh theo năm")
    args = parser.parse_args(argv[1:])
    if args.path and args.write_coverage:
        parser.error("--write-coverage chỉ dùng với bảng PAPI của dự án")
    folder = ROOT / "data/processed"
    path = args.path or folder / PANEL
    if not path.is_file():
        print(f"FAIL: không tìm thấy {path.name}")
        return 2
    try:
        project_panel = path.resolve() == (folder / PANEL).resolve()
        if project_panel:
            if args.write_coverage:
                checked = check_panel(load(path), ROOT)
                yearly_coverage(checked).to_csv(folder / COVERAGE, index=False, encoding="utf-8-sig", lineterminator="\n")
            df, coverage = load_checked_panel(ROOT)
            stability = check_sting_exports(df, ROOT)
            print(f"Khớp bản khóa, danh mục tỉnh và metadata. {coverage.complete_pair.sum()}/{len(df)} dòng đủ điểm.")
            print(coverage.to_string(index=False))
            print(f"Đối chiếu kết quả STING 2024: {stability.reference_cluster.count()}/{len(stability)} tỉnh có nhãn.")
        else:
            df = load(path)
            if path.name == PANEL or {"d1", "d8", "sd_4_2", "sd_6_1"} <= set(df):
                df = check_panel(df, ROOT)
                print("Bảng PAPI khớp bản khóa.")
    except (AssertionError, KeyError, ValueError, OSError) as exc:
        print(f"FAIL: {exc}")
        return 1

    n_rows, n_cols = df.shape
    n_numeric = df.select_dtypes("number").shape[1]

    print(f"File: {path}")
    print(f"Shape: {n_rows} hàng x {n_cols} cột (cột số: {n_numeric})")

    key = "province" if "province" in df.columns else ("province_code" if "province_code" in df.columns else None)
    if key:
        print(f"Số tỉnh ({key}): {df[key].nunique()}")
    if "year" in df.columns and df["year"].notna().any():
        years = sorted(df["year"].dropna().unique())
        print(f"Năm: {years[0]}–{years[-1]} ({len(years)} năm)")

    missing = df.isna().mean().sort_values(ascending=False).head(8)
    print("Thiếu nhiều nhất (%):")
    print((missing * 100).round(2).to_string())

    flags = scale_audit(df)
    if flags:
        print("CẢNH BÁO |chênh lệch trung bình năm| > 0,25 điểm, cần kiểm tra thang đo:")
        for c, j, y in flags[:15]:
            print(f"  {c}: |Δ| = {j} tại {y}")
        print(f"  Tổng {len(flags)}/{len([c for c in df.columns if c.startswith(('d','sd_'))])} cột chỉ tiêu bị đánh dấu.")
        print("  Đối chiếu workbook/codebook trước khi kết luận nguyên nhân hoặc chọn feature xuyên năm.")
    else:
        print("Không có mean-jump flag theo heuristic; kết quả này không tự chứng minh thang đo tương đương.")

    if key and "year" in df.columns and all(c in df.columns for c in PRED_FEATURES_8):
        cov = df.dropna(subset=PRED_FEATURES_8).groupby("year")[key].nunique()
        print("Coverage điểm theo năm — số tỉnh đủ 8 feature dự đoán (allowlist):")
        print("  " + ", ".join(f"{int(y)}: {int(n)}" for y, n in cov.items()))

    ok_rows = n_rows >= MIN_ROWS
    ok_cols = n_cols >= MIN_COLS
    ok_numeric = n_numeric >= MIN_COLS
    verdict = "PASS" if (ok_rows and ok_cols and ok_numeric) else "FAIL"
    print(f"Yêu cầu: >= {MIN_ROWS} hàng, >= {MIN_COLS} cột tổng, >= {MIN_COLS} cột số -> {verdict}")
    print("Đối chiếu workbook trước khi kết luận các thang đo tương đương giữa các năm.")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main(sys.argv))
