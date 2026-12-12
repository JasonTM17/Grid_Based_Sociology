"""Sinh + execute notebooks/Nhom15_TienXuLy_PAPI.ipynb (notebook tiền xử lý PAPI 6 bước).

Chạy từ thư mục gốc dự án:
    python scripts/notebooks/gen_preprocessing_notebook.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "notebooks" / "Nhom15_TienXuLy_PAPI.ipynb"


def _build_notebook() -> nbf.NotebookNode:
    nb = nbf.v4.new_notebook()
    cells = []
    md = cells.append
    cd = cells.append

    md(nbf.v4.new_markdown_cell(r"""# Tiền xử lý dữ liệu PAPI cho STING (2011–2024)

**Đồ án môn Học máy (`MALE431984`) · Nhóm 15 · Chủ đề 6: Phân cụm dựa trên lưới**<br>
Nguyễn Tiến Sơn (`24110054`) · Trần Thị Ngọc Quyên (`24110051`) · GVHD ThS. Lê Minh Tân

Nhóm chuẩn bị hai chỉ tiêu **4.2 — Kiểm soát tham nhũng trong cung ứng dịch vụ công** và **6.1 — Y tế công lập** để dựng lưới STING. Bảng tỉnh–năm giữ dòng thiếu điểm. Lưới tham chiếu dùng các dòng đủ cả hai điểm từ 2011 đến 2023 để gán điểm năm 2024.

| Mục | Nội dung |
|---|---|
| 1 | Đọc 14 bảng tính PAPI gốc |
| 2 | Kiểm tra trùng, thiếu, thang đo và điểm cực trị |
| 3 | Ghép bảng tỉnh–năm và tách năm 2024 |
| 4 | Chuẩn hóa và kiểm tra ảnh hưởng lên lưới STING |
| 5 | Chạy lại toàn bộ quy trình |
| 6 | Kết quả đầu vào dùng cho STING |

Giải nén gói nộp, cài thư viện theo `HUONG_DAN.txt` rồi chọn **Restart Kernel → Run All**. [Notebook phân tích chính](Nhom15_STING_PAPI.ipynb)

[Bài báo STING của Wang, Yang & Muntz](https://www.vldb.org/conf/1997/P186.PDF) · [Dữ liệu PAPI](https://papi.org.vn/du-lieu-papi/) · [Dữ liệu đối chiếu trên Mendeley](https://doi.org/10.17632/wbk42j9wc8.1)"""))

    md(nbf.v4.new_markdown_cell(r"""## 1. Đọc 14 bảng tính PAPI gốc

Tệp 2011–2019 trình bày mỗi tỉnh theo hàng và dùng tên tỉnh để đối chiếu mã. Tệp 2020–2024 trình bày mỗi tỉnh theo cột và có hàng mã tỉnh trong trang VIE_ENG. Nhóm đưa hai dạng về cùng đơn vị quan sát, một tỉnh trong một năm. Hai chiều tổng hợp bổ sung bắt đầu từ năm 2018."""))

    cd(nbf.v4.new_code_cell("""# [Mục 1] Khởi tạo môi trường và đọc 14 bảng tính PAPI gốc
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from IPython.display import Markdown, display
from matplotlib.patches import Rectangle

# 1. Tìm thư mục chứa mã tiền xử lý và dữ liệu PAPI từ vị trí đang chạy notebook.
cwd = Path.cwd().resolve()
root = next(
    (
        cand
        for cand in (cwd, *cwd.parents)
        if (cand / "src" / "preprocessing.py").is_file()
        and (cand / "data" / "raw" / "papi").is_dir()
    ),
    None,
)
if root is None:
    raise FileNotFoundError(
        "Hãy mở notebook từ thư mục dự án hoặc thư mục gói đã giải nén submissions/Nhom15_STING_PAPI."
    )

sys.path.insert(0, str(root / "src"))
sys.path.insert(0, str(root))

from preprocessing import (
    ALLOWLIST_FEATURES,
    DEFAULT_CUTOFF_YEAR,
    NEW_FILES,
    OLD_FILES,
    PREPROCESSING_PIPELINE,
    check_external_integration,
    feature_selection_summary,
    load_crosswalk,
    load_raw_papi,
    run_preprocessing_pipeline,
    run_sting_preprocessing_experiments,
    score_columns,
    step_check_consistency,
    step_clean_codes_and_zeros,
    step_deduplicate,
    step_flag_outliers,
    step_integrate_panel,
    step_select_and_scale,
)
from scripts.common.fig_style import CLUSTER_COLORS, PALETTE, apply_style, style_context

apply_style()


def show_md(text: str) -> None:
    display(Markdown(text))


# 2. Đọc cặp chỉ tiêu từ cấu hình STING và nạp dữ liệu khảo sát 2011–2024.
cfg = json.loads((root / "models" / "predict_config.json").read_text(encoding="utf-8"))
features = list(cfg["features"])
raw, diagnostics = load_raw_papi(root / "data" / "raw" / "papi")
print("Đã nạp src/preprocessing.py và cấu hình tiền xử lý PAPI.")
print(f"Đã đọc {len(OLD_FILES) + len(NEW_FILES)} workbook: {len(raw)} dòng × {raw.shape[1]} cột thô.")

# 3. Đối chiếu kích thước bảng và định dạng đầu vào của từng năm.
show_md("**Bảng 1.1.** Tóm tắt kiểm tra từng năm trong 14 workbook PAPI gốc (`2011–2024`).")
display(diagnostics.set_index("year").T)"""))

    md(nbf.v4.new_markdown_cell(r"""## 2. Làm sạch và kiểm tra dữ liệu

### 2.1 Kiểm tra từng dòng và từng chỉ tiêu

Nhóm bỏ các bản sao toàn dòng và báo lỗi nếu một khóa tỉnh–năm còn nhiều dòng khác nhau. Trong các cột điểm, 109 ô mã hóa bằng 0.0 được chuyển thành giá trị thiếu theo quy ước nguồn. Nhóm đối chiếu miền điểm với bảng thang đo và gắn cờ các giá trị xa trung bình hơn ba độ lệch chuẩn. Các giá trị cực trị hợp lệ được giữ khi dựng lưới."""))

    cd(nbf.v4.new_code_cell("""# [Mục 2.1] Làm sạch và kiểm tra tính nhất quán của dữ liệu
crosswalk_path = (
    root / "data" / "raw" / "mendeley" / "Replication_package" / "data" / "province_crosswalk_63.csv"
)
metadata_path = root / "data" / "processed" / "papi_panel_scale_metadata.csv"
metadata = pd.read_csv(metadata_path)
crosswalk = pd.read_csv(crosswalk_path)
crosswalk_codes = crosswalk["province_code"].astype(int).unique()
s_cols = score_columns(raw)

ctx = {
    "root": root,
    "raw": raw,
    "crosswalk_maps": load_crosswalk(crosswalk_path),
    "crosswalk_codes": crosswalk_codes,
    "metadata": metadata,
    "score_cols": s_cols,
    "features": features,
    "cutoff_year": DEFAULT_CUTOFF_YEAR,
    "z_threshold": 3.0,
    "log": [],
}

# 1. Bỏ bản sao toàn dòng, sau đó kiểm tra khóa tỉnh–năm còn trùng.
ctx = step_deduplicate(ctx)
dedup = ctx["dedup_stats"]
print(f"[2a. Trùng lặp] Trùng toàn dòng: {dedup['exact_duplicates']} | "
      f"Trùng khóa (province_code, year): {dedup['key_duplicates']}/{dedup['rows']} dòng.")

# 2. Đổi mã 0.0 thành NaN và phân loại giá trị thiếu theo giai đoạn thu thập.
ctx = step_clean_codes_and_zeros(ctx)
miss = ctx["missing_summary"]
print(f"[2b. Giá trị thiếu] {miss['total_zeros']} ô 0.0 → NaN | "
      f"Tổng {miss['total_missing']}/{miss['total_cells']} ô thiếu: "
      f"{miss['structural_missing']} ô ngoài giai đoạn khảo sát + "
      f"{miss['in_window_missing']} ô trong giai đoạn khảo sát trên {miss['in_window_rows']} dòng.")
show_md("**Bảng 2.1.** Số ô mã hóa bằng 0, số ô thiếu trước và sau khi xử lý, và tỷ lệ thiếu của hai chỉ tiêu chính và toàn bộ 37 cột điểm.")
display(miss["per_column"].loc[[*features, "Toàn bộ 37 cột chỉ tiêu"]])

# 3. Đối chiếu mã tỉnh, miền giá trị và gắn cờ khi trung bình năm đổi quá 0,25 điểm.
#    Bước nhảy trung bình là tín hiệu để đối chiếu thêm với tài liệu thang đo.
ctx = step_check_consistency(ctx)
cons = ctx["consistency_stats"]
jump_flags = ctx["scale_flags"]
training_flags = ctx["training_flagged_names"]
print(f"[2c. Nhất quán & thang đo] Lệch mã tỉnh crosswalk: {cons['code_mismatch']} | "
      f"Ô ngoài khoảng metadata: {cons['range_violations']} | "
      f"Cờ biến động TB năm > 0.25: {cons['scale_flagged_count']}/37 cột.")
print("  Chỉ tiêu trong allowlist có cờ trên tập huấn luyện", [c for c in ALLOWLIST_FEATURES if c in training_flags])
show_md("**Bảng 2.2.** Tám chỉ tiêu có bước nhảy trung bình năm lớn nhất.")
display(pd.DataFrame(jump_flags, columns=["Chỉ tiêu", "Bước nhảy |Δmean| lớn nhất", "Tại năm"]).head(8))

# 4. Gắn cờ các giá trị có |z| > 3 và giữ các quan sát hợp lệ để bảo toàn biên lưới.
ctx = step_flag_outliers(ctx)
out_st = ctx["outlier_stats"]
print(f"[2d. Ngoại lai (cuối cùng)] Toàn panel 37 chỉ tiêu: {out_st['panel_cells']} ô |z| > 3 "
      f"trên {out_st['panel_rows']} dòng / {out_st['panel_cols']} cột → GIỮ (chỉ đánh dấu, không xóa).")"""))

    md(nbf.v4.new_markdown_cell(r"""### 2.2 Nhìn vào dữ liệu thiếu và bước nhảy theo năm

Hình 2.1 tách **4.284 ô thiếu ngoài kỳ thu thập** và **365 ô thiếu trong kỳ** trên 37 cột điểm. Bảng thang đo ghi `sd_5_4` đổi từ 0,25–2,50 sang 0,33–3,33 năm 2021. Với `sd_2_1`, mức giảm trung bình khoảng 1,355 điểm năm 2018 là cờ để đối chiếu thêm. Hai trục 4.2 và 6.1 giữ thang danh nghĩa 0,25–2,50.

Cờ bước nhảy quá 0,25 điểm trên toàn kỳ phục vụ kiểm tra chất lượng dữ liệu. Bước chọn cấu hình kiểm tra điều kiện trên dữ liệu đến hết 2020."""))

    cd(nbf.v4.new_code_cell("""# [Mục 2.2] Trực quan hóa giá trị thiếu và biến động trung bình năm
by_year = miss["by_year"]
clean_df = ctx["clean"]
yearly_means = clean_df.groupby("year")[["sd_5_4", "sd_2_1", "sd_4_2", "sd_6_1"]].mean()

with style_context():
    fig, (ax_m, ax_s) = plt.subplots(1, 2, figsize=(12.4, 4.35), dpi=140, layout="constrained")

    # 1. Chia số ô thiếu ở 37 chỉ tiêu theo thời gian thu thập của từng chỉ tiêu.
    yrs = by_year["Năm"].to_numpy()
    s_miss = by_year["Thiếu cấu trúc (ngoài cửa sổ)"].to_numpy()
    w_miss = by_year["Thiếu trong cửa sổ"].to_numpy()
    ax_m.bar(yrs, s_miss, color="#CBD5E1", label=f"Ngoài cửa sổ thu thập ({int(s_miss.sum())} ô)")
    ax_m.bar(yrs, w_miss, bottom=s_miss, color="#D55E00", label=f"Trong cửa sổ thu thập ({int(w_miss.sum())} ô)")
    ax_m.set_title("1. Phân tách ô thiếu theo năm (giữ NaN, không nội suy)", fontsize=10.5)
    ax_m.set_xlabel("Năm khảo sát")
    ax_m.set_ylabel("Số ô thiếu trên 37 chỉ tiêu")
    ax_m.set_xticks(yrs[::2])
    ax_m.grid(axis="y", alpha=0.18)
    ax_m.legend(loc="upper right", fontsize=8.5, framealpha=0.92)

    # 2. Đặt hai chỉ tiêu có cờ bước nhảy cạnh 4.2 và 6.1 để đối chiếu quỹ đạo.
    ax_s.plot(yearly_means.index, yearly_means["sd_5_4"], "o-", color="#D55E00", lw=1.8,
              label="sd_5_4 (đổi thang 2021: +0.576)")
    ax_s.plot(yearly_means.index, yearly_means["sd_2_1"], "s--", color=PALETTE["purple"], lw=1.6,
              label="sd_2_1 (bước nhảy 2018: −1.355)")
    ax_s.plot(yearly_means.index, yearly_means["sd_4_2"], "o-", color=PALETTE["blue"], lw=2.0,
              label="sd_4_2 (chọn — ổn định 0.25–2.5)")
    ax_s.plot(yearly_means.index, yearly_means["sd_6_1"], "^-", color=PALETTE["green"], lw=2.0,
              label="sd_6_1 (chọn — ổn định 0.25–2.5)")
    ax_s.axvline(2021, color="#94A3B8", linestyle=":", lw=1.1)
    ax_s.set_title("2. Bước nhảy trung bình năm", fontsize=10.5)
    ax_s.set_xlabel("Năm")
    ax_s.set_ylabel("Trung bình các tỉnh có điểm")
    ax_s.set_xticks(yrs[::2])
    ax_s.grid(alpha=0.18)
    ax_s.legend(loc="upper left", fontsize=8.0, framealpha=0.92)
    show_md("**Hình 2.1.** Ô thiếu trên 37 cột điểm, tách theo kỳ thu thập (trái), và trung bình năm của bốn chỉ tiêu (phải).")
    plt.show()"""))

    md(nbf.v4.new_markdown_cell(r"""## 3. Ghép bảng tỉnh–năm và tách năm 2024

Bảng tích hợp có 882 dòng và 41 cột. Nhóm kiểm tra mỗi cặp mã tỉnh–năm chỉ có một dòng. Bảng 3.2 đếm số dòng đủ cả 4.2 và 6.1 ở từng mốc chọn chỉ tiêu và dựng lưới. Bộ chuẩn hóa học từ các dòng đủ điểm đến hết 2023 rồi dùng lại để biến đổi điểm năm 2024."""))

    cd(nbf.v4.new_code_cell("""# [Mục 3] Tích hợp bảng tỉnh–năm và tách hai giai đoạn phân tích
# 1. Chuẩn hóa tên tỉnh và đối chiếu bảng 882×41 với bản công bố trong dung sai số.
reference = pd.read_csv(root / "data" / "processed" / "papi_panel_63_2011_2024.csv")
ctx["column_order"] = list(reference.columns)
ctx = step_integrate_panel(ctx)
panel = ctx["panel"]

reference_sorted = reference.sort_values(["province_code", "year"]).reset_index(drop=True)
pd.testing.assert_frame_equal(panel, reference_sorted, check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12)

n_rows, n_cols = panel.shape
n_num = panel.select_dtypes("number").shape[1]
assert n_rows >= 500 and n_num >= 10
print(f"Panel tích hợp khớp CSV công bố: {n_rows} dòng × {n_cols} cột ({n_num} cột số), {panel['province_code'].nunique()} tỉnh.")

# 2. Lọc quan sát đủ hai chỉ tiêu và tách năm 2024 trước khi ước lượng tham số chuẩn hóa.
ctx = step_select_and_scale(ctx)
train_df = ctx["train_df"]
holdout_df = ctx["holdout_df"]
print(f"Tách chống rò rỉ: {len(panel) - len(ctx['complete_df'])} dòng thiếu cặp {features} → "
      f"Train (2011–2023): {len(train_df)} dòng | Holdout (2024): {len(holdout_df)} dòng.")

# 3. Đối chiếu tính duy nhất và tập khóa tỉnh–năm khi ghép với bảng nguồn ngoài.
master_path = root / "data" / "processed" / "external_master_63_2011_2024.csv"
if master_path.is_file():
    ext_info = check_external_integration(panel, master_path)
    print(f"Đối chiếu bảng tổng hợp nguồn ngoài: {ext_info['shape']}, quan hệ {ext_info['cardinality']}, "
          f"khớp khóa={ext_info['same_keys']}, lệch max={ext_info['max_shared_diff']:.2e}.")
    show_md("**Bảng 3.1.** Tóm tắt các biến mask thiếu tường minh trong `external_master_63_2011_2024.csv`.")
    display(ext_info["masks"])
else:
    print("Phiên chạy dùng dữ liệu PAPI độc lập. Bảng tỉnh–năm đã được kiểm tra với kích thước 882×41.")

# 4. Đếm số dòng đủ cặp chỉ tiêu chính ở từng giai đoạn chọn cấu hình.
has_both = panel[features].notna().all(axis=1)
periods = [
    ("2011–2020", 2011, 2020, "Thử cặp chỉ tiêu và cấu hình"),
    ("2021–2022", 2021, 2022, "Chấm cấu hình trên các năm sau"),
    ("2023", 2023, 2023, "Bổ sung khi dựng lưới cuối"),
    ("2011–2023 (cộng ba dòng trên)", 2011, 2023, "Ước lượng bộ chuẩn hóa và lưới tham chiếu"),
    ("2024", 2024, 2024, "Gán điểm quan sát lên lưới cố định"),
]
phase_rows = []
for label, start, end, purpose in periods:
    in_period = panel["year"].between(start, end)
    phase_rows.append((label, int(in_period.sum()), int((in_period & has_both).sum()),
                       int((in_period & ~has_both).sum()), purpose))
show_md("**Bảng 3.2.** Số dòng tỉnh–năm đủ hai điểm 4.2 và 6.1 theo từng giai đoạn.")
show_md(pd.DataFrame(phase_rows, columns=[
    "Giai đoạn", "Tổng dòng", "Đủ hai điểm", "Thiếu điểm", "Vai trò",
]).to_markdown(index=False))"""))

    md(nbf.v4.new_markdown_cell(r"""## 4. Chuẩn hóa và kiểm tra ảnh hưởng lên lưới

### 4.1 Chọn hai chỉ tiêu và chuẩn hóa

Nhóm rà soát tám chỉ tiêu ứng viên trên dữ liệu đến hết 2020. Cặp 4.2–6.1 giữ thang danh nghĩa 0,25–2,50 và hai trục có thể đọc trực tiếp theo từng nội dung PAPI. Trong 224 tổ hợp cặp chỉ tiêu và lưới, bốn tổ hợp đạt các điều kiện về số cụm, tỷ lệ ngoài vùng dày, tỷ trọng cụm lớn nhất và độ phủ.

Cấu hình được chọn, lưới `16×16`, ngưỡng 5 và kề cạnh, đạt điểm tổng hợp cao nhất trong số đạt điều kiện (**0,6213**). Dựng thử trên 626 dòng đủ điểm đến hết 2020, lưới gán **103/121** dòng của 2021–2022 vào cụm. Độ phủ này đo tỷ lệ vào vùng dày. Bảng kết quả quét nằm trong `results/predict_config_search.csv`.

Bảng 4.1 rà soát lại các chỉ tiêu trên dữ liệu đến hết 2023. Sau khi đã chốt cấu hình, nhóm tính trung bình và độ lệch chuẩn từ 808 dòng đủ điểm giai đoạn 2011–2023 để dựng lưới. Áp dụng chính tham số đó cho 61 tỉnh đủ điểm năm 2024.

$$z_j(x)=\frac{x_j-\mu_{j,\;2011\text{–}2023}}{\sigma_{j,\;2011\text{–}2023}}.$$

Bảng 4.2 liệt kê bảy quan sát lịch sử có ít nhất một z-score ngoài khoảng từ −3 đến 3. Năm 2024, cả 61 tỉnh đủ điểm đều ở trong khoảng này trên hai trục. STING vẫn gán 13 tỉnh ngoài vùng dày vì tiêu chí của lưới dựa vào mật độ ô."""))

    cd(nbf.v4.new_code_cell("""# [Mục 4.1] Rà soát đặc trưng và kiểm tra chuẩn hóa z-score
# 1. Tính phương sai và tương quan cho tám chỉ tiêu ứng viên trên dữ liệu đến năm 2023.
fs_summary, corr_8 = feature_selection_summary(
    panel, s_cols, candidate_features=ALLOWLIST_FEATURES, cutoff_year=DEFAULT_CUTOFF_YEAR, flagged_names=training_flags
)
variances = fs_summary["Phương sai (ddof=0)"]
assert (variances > 0.01).all(), "Phát hiện đặc trưng gần hằng số."
corr_42_61 = float(corr_8.loc["sd_4_2", "sd_6_1"])
print(f"Rà soát {len(ALLOWLIST_FEATURES)}/{len(s_cols)} chỉ tiêu trong danh sách ứng viên (2011–2023).")
print(f"  min var = {variances.min():.4f} > 0.01 | max |r| cặp bất kỳ = {fs_summary['|r| max với biến khác'].max():.4f} | "
      f"Pearson r(sd_4_2, sd_6_1) = {corr_42_61:.4f}.")
show_md("**Bảng 4.1.** Phương sai, tương quan và cờ bước nhảy của tám chỉ tiêu ứng viên (`2011–2023`).")
display(fs_summary.drop(columns=["Loại khỏi 37 cột"]).round(4))

# 2. Kiểm tra trung bình, độ lệch chuẩn sau biến đổi và đối chiếu tham số đã lưu.
#    Tập năm 2024 dùng cùng tham số với tập huấn luyện.
scaler = ctx["scaler"]
train_scaled = pd.DataFrame(ctx["X_train"], columns=features, index=train_df.index)
holdout_scaled = pd.DataFrame(ctx["X_holdout"], columns=features, index=holdout_df.index)
np.testing.assert_allclose(train_scaled.mean(), 0.0, atol=1e-12)
np.testing.assert_allclose(train_scaled.std(ddof=0), 1.0, atol=1e-12)

scaler_json_path = root / "models" / "sting_predict_scaler.json"
if scaler_json_path.is_file():
    saved_sc = json.loads(scaler_json_path.read_text(encoding="utf-8"))
    np.testing.assert_allclose(scaler.mean_, saved_sc["mean"], rtol=0, atol=1e-12)
    np.testing.assert_allclose(scaler.scale_, saved_sc["scale"], rtol=0, atol=1e-12)
    print("Tham số StandardScaler khớp models/sting_predict_scaler.json với dung sai tuyệt đối 1e-12.")

# 3. Liệt kê quan sát huấn luyện có ít nhất một trong hai chỉ tiêu đạt |z| > 3.
extreme = train_scaled.abs().gt(3.0).any(axis=1)
assert int(extreme.sum()) == int(ctx["train_outlier_mask"].sum())
holdout_max_z = float(holdout_scaled.abs().to_numpy().max())
print(f"Ngoại lai |z| > 3 trên hai chỉ tiêu (2011–2023): {int(extreme.sum())}/{len(train_df)} dòng | "
      f"2024: {int(holdout_scaled.abs().gt(3).any(axis=1).sum())}/{len(holdout_df)} dòng (max |z| = {holdout_max_z:.4f}).")
show_md("**Bảng 4.2.** Bảy quan sát có $|z| > 3$ trên tập huấn luyện `2011–2023` (giữ nguyên để bảo toàn biên lưới).")
display(
    panel.loc[train_df.index[extreme], ["province_vi", "year", *features]]
    .join(train_scaled.loc[extreme].rename(columns={"sd_4_2": "sd_4_2_z", "sd_6_1": "sd_6_1_z"}))
    .round(4)
    .reset_index(drop=True)
)"""))

    md(nbf.v4.new_markdown_cell(r"""### 4.2 Tương quan và biên của lưới

Khung trái cho thấy tương quan của tám chỉ tiêu ứng viên. Khung phải cho thấy biên lưới sẽ co lại thế nào nếu bỏ bảy quan sát cực trị."""))

    cd(nbf.v4.new_code_cell("""# [Mục 4.2] Trực quan hóa tương quan và ảnh hưởng của điểm cực trị
with style_context():
    fig, (ax_h, ax_o) = plt.subplots(1, 2, figsize=(12.6, 4.6), dpi=140, layout="constrained")

    # 1. Vẽ ma trận Pearson trên thang đối xứng quanh 0 để phân biệt hai dấu của r.
    im = ax_h.imshow(corr_8.to_numpy(), cmap="RdBu", vmin=-1.0, vmax=1.0)
    short_names = [c.removeprefix("sd_").replace("_", ".") for c in corr_8.columns]
    ax_h.set_xticks(range(len(short_names)), short_names, fontsize=9)
    ax_h.set_yticks(range(len(short_names)), short_names, fontsize=9)
    for i in range(len(short_names)):
        for j in range(len(short_names)):
            val = corr_8.iloc[i, j]
            ax_h.text(j, i, f"{val:.2f}", ha="center", va="center", fontsize=8,
                      color="white" if abs(val) > 0.6 else "#1A1A1A")
    fig.colorbar(im, ax=ax_h, fraction=0.046, pad=0.04, label="Hệ số Pearson r")
    ax_h.set_title("1. Tương quan của tám chỉ tiêu ứng viên", fontsize=10.5)

    # 2. Minh họa biên lưới giả định nếu loại bảy quan sát có |z| > 3.
    X_z_tr = train_scaled.to_numpy()
    ex_arr = extreme.to_numpy()
    ax_o.scatter(X_z_tr[~ex_arr, 0], X_z_tr[~ex_arr, 1], s=12, color=PALETTE["blue"], alpha=0.55,
                 linewidths=0, label=f"Điểm trong |z|≤3 ({int((~ex_arr).sum())})")
    ax_o.scatter(X_z_tr[ex_arr, 0], X_z_tr[ex_arr, 1], s=42, color="#D55E00", marker="D",
                 edgecolors="white", linewidths=0.6, label=f"Ngoại lai |z|>3 ({int(ex_arr.sum())}, giữ)", zorder=4)
    ax_o.add_patch(Rectangle((-3.0, -3.0), 6.0, 6.0, fill=False, edgecolor="#D55E00",
                             linestyle="--", linewidth=1.2, label="Ngưỡng |z|=3"))
    kept = X_z_tr[~ex_arr]
    ax_o.add_patch(Rectangle(
        (kept[:, 0].min(), kept[:, 1].min()),
        kept[:, 0].max() - kept[:, 0].min(),
        kept[:, 1].max() - kept[:, 1].min(),
        fill=False, edgecolor=PALETTE["green"], linestyle=":", linewidth=1.4, label="Biên lưới nếu xóa |z|>3",
    ))
    ax_o.set_title("2. Ngoại lai |z|>3 vs biên lưới STING (2011–2023)", fontsize=10.5)
    ax_o.set_xlabel("4.2 Kiểm soát tham nhũng (z-score)")
    ax_o.set_ylabel("6.1 Y tế công lập (z-score)")
    ax_o.grid(alpha=0.16)
    ax_o.legend(loc="upper left", fontsize=8.0, framealpha=0.92)
    show_md("**Hình 4.1.** Khung trái trình bày tương quan Pearson của tám chỉ tiêu ứng viên đến hết 2023. Khung phải thể hiện 808 quan sát, ngưỡng `|z| = 3` (cam) và biên lưới giả định sau khi bỏ bảy điểm cực trị (xanh lá).")
    plt.show()"""))

    md(nbf.v4.new_markdown_cell(r"""### 4.3 So sánh các phương án tiền xử lý

Bảng 4.3 dùng lưới `16×16` trên dữ liệu 2011–2023. Phương án giữ đủ 808 điểm có **158/808 (19,6%)** ngoài vùng dày. Nếu bỏ bảy điểm cực trị rồi dựng lại lưới, số này tăng lên **197/801 (24,6%)**.

Điền trung vị đưa thêm 11 dòng thiếu vào mẫu, cho **160/819 (19,5%)** ngoài vùng dày. Đây là tỷ lệ trên mẫu đã đổi. Điểm gốc, z-score và Min–Max cho cùng 808 vị trí ô khi dựng lại lưới đều trên cùng mẫu. Biến đổi theo phân vị làm kết quả đổi từ 3 lên 24 cụm và có **403/808 (49,9%)** ngoài vùng dày. Nhóm chọn z-score, giữ cực trị hợp lệ và dựng lưới trên các dòng đủ hai điểm.

Bảng 4.4 đối chiếu độ nhạy của dự báo và phân loại trên các năm gốc 2017–2022."""))

    cd(nbf.v4.new_code_cell("""# [Mục 4.3] Kiểm tra độ nhạy theo phương án tiền xử lý
# 1. Đối chiếu sáu phương án trên dữ liệu huấn luyện với cùng độ phân giải lưới 16×16.
exp_df, exp_arts = run_sting_preprocessing_experiments(
    panel, sting_cfg=cfg["sting"], features=features, cutoff_year=DEFAULT_CUTOFF_YEAR
)
show_md("**Bảng 4.3.** Tác động định lượng của phương án Làm sạch & Biến đổi lên cấu trúc cụm STING (`2011–2023`).")
display(exp_df)

# 2. Đọc các kết quả kiểm định chéo đã lưu của nhánh hồi quy và phân loại.
sens_path = root / "results" / "preprocessing_sensitivity.csv"
if sens_path.is_file():
    print("Đối chiếu độ nhạy mở rộng trên học có giám sát (results/preprocessing_sensitivity.csv):")
    show_md("**Bảng 4.4.** So sánh độ nhạy CV (2017–2022) giữa biến thể chọn A (`dropna`) với điền thiếu B và winsorize C.")
    display(pd.read_csv(sens_path)[[
        "task", "model", "variant", "n_train_pairs", "metric_cv", "value_cv", "delta_vs_A", "verdict",
    ]].rename(columns={"metric_cv": "Thước đo CV", "value_cv": "Điểm CV", "delta_vs_A": "Chênh so với A"}))"""))

    md(nbf.v4.new_markdown_cell(r"""### 4.4 Nhìn vào bốn lưới

Hình 4.2 đặt cạnh nhau phương án nhóm dùng, phương án bỏ cực trị, điền giá trị thiếu bằng trung vị và biến đổi điểm theo phân vị. Ba khung đầu dùng tọa độ z-score. Khung cuối biến đổi giá trị đầu vào bằng `QuantileTransformer`, rồi vẫn dùng STING chia đều trên tọa độ đã biến đổi."""))

    cd(nbf.v4.new_code_cell(r"""# [Mục 4.4] Đối chiếu lưới STING dưới bốn phương án tiền xử lý
# Mỗi phương án dùng biên và thang tọa độ của tập dữ liệu sau biến đổi tương ứng.
panels = [
    ("standard", "1. Phương án chọn: dropna + giữ |z|>3 + z-score", "z (4.2)", "z (6.1)"),
    ("trimmed", "2. Loại 7 điểm |z| > 3 rồi dựng lại lưới", "z (4.2)", "z (6.1)"),
    ("imputed", "3. Điền thiếu bằng SimpleImputer(median)", "z (4.2)", "z (6.1)"),
    ("quantile", "4. Biến đổi phi tuyến QuantileTransformer", "Phân vị 4.2", "Phân vị 6.1"),
]

with style_context():
    fig, axes = plt.subplots(2, 2, figsize=(11.6, 8.2), dpi=140, layout="constrained")
    for ax, (key, title, xlab, ylab) in zip(axes.ravel(), panels, strict=True):
        art = exp_arts[key]
        X_arr, m, lab = art["X"], art["model"], art["labels"]
        res = m.factor ** m.cluster_level_
        lo_g, hi_g = m.bounds_min_, m.bounds_max_
        step_g = (hi_g - lo_g) / res
        for idx_c, cid in m.label_of_.items():
            cell = m.cells_[m.cluster_level_][idx_c]
            ax.add_patch(Rectangle(
                cell.bounds_min, *(cell.bounds_max - cell.bounds_min),
                facecolor="none", edgecolor=CLUSTER_COLORS.get(cid, PALETTE["sky"]), linewidth=0.75, alpha=0.6,
            ))
        for i in range(1, res):
            ax.axvline(lo_g[0] + i * step_g[0], color="#E2E8F0", linewidth=0.35, zorder=0.5)
            ax.axhline(lo_g[1] + i * step_g[1], color="#E2E8F0", linewidth=0.35, zorder=0.5)
        ns = lab == -1
        ax.scatter(X_arr[ns, 0], X_arr[ns, 1], s=14, color=PALETTE["gray"], marker="x",
                   linewidths=0.8, label=f"Nhiễu ({int(ns.sum())}, {ns.mean():.1%})", zorder=2)
        ax.scatter(X_arr[~ns, 0], X_arr[~ns, 1], s=10, color=PALETTE["blue"], alpha=0.68,
                   linewidths=0, label=f"{m.n_clusters_} cụm ({int((~ns).sum())})", zorder=2)
        ax.set_title(f"{title}\n{m.n_clusters_} cụm · {int(ns.sum())}/{len(lab)} nhiễu ({ns.mean():.1%})", fontsize=10.2)
        ax.set_xlabel(xlab)
        ax.set_ylabel(ylab)
        ax.legend(loc="upper left", fontsize=8.0, framealpha=0.92)
    fig.suptitle("Ảnh hưởng của phương án Làm sạch & Biến đổi lên lưới STING 16×16", fontsize=12.5)
    show_md("**Hình 4.2.** Lưới STING `16×16` dựng đến 2023 theo bốn cách tiền xử lý. Đọc từ trái sang phải và từ trên xuống, mẫu có 808, 801, 819 và 808 điểm.")
    plt.show()"""))

    md(nbf.v4.new_markdown_cell(r"""## 5. Chạy lại quy trình

Phần kiểm chứng chạy đủ sáu bước từ 14 bảng tính gốc. Bảng 5.1 ghi nhật ký đối chiếu số cờ cực trị, hai ma trận chuẩn hóa và bảng dữ liệu đã công bố."""))

    cd(nbf.v4.new_code_cell("""# [Mục 5] Tái lập quy trình tiền xử lý từ 14 bảng tính gốc
# 1. Hiển thị thứ tự các hàm trong quy trình sáu bước.
print("Các bước trong src/preprocessing.py::PREPROCESSING_PIPELINE:")
for idx, (step_name, fn) in enumerate(PREPROCESSING_PIPELINE, start=1):
    print(f"  {idx}. {step_name} -> {fn.__name__}()")

# 2. Đối chiếu số cờ ngoại lai, các ma trận đã chuẩn hóa và bảng tích hợp.
#    Các phép so sánh số thực dùng dung sai 1e-12.
state = run_preprocessing_pipeline(root, features=features, cutoff_year=DEFAULT_CUTOFF_YEAR)

assert int(state["panel_outlier_mask"].sum().sum()) == int(ctx["panel_outlier_mask"].sum().sum())
assert int(state["train_outlier_mask"].sum()) == int(extreme.sum())
np.testing.assert_allclose(state["X_train"], train_scaled.to_numpy(), rtol=0, atol=1e-12)
np.testing.assert_allclose(state["X_holdout"], holdout_scaled.to_numpy(), rtol=0, atol=1e-12)
pd.testing.assert_frame_equal(state["panel"], reference_sorted, check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12)

# 3. Hiển thị nhật ký để đối chiếu kết quả và thứ tự thực thi.
print("Số cờ ngoại lai trùng khớp. Các ma trận chuẩn hóa và bảng CSV khớp trong dung sai 1e-12.")
show_md("**Bảng 5.1.** Nhật ký kiểm chứng 6 bước thực thi trong `PREPROCESSING_PIPELINE`.")
display(pd.DataFrame(state["log"], columns=["Bước trong pipeline", "Kết quả thực thi"]))"""))

    md(nbf.v4.new_markdown_cell(r"""## 6. Kết quả đầu vào dùng cho STING

Bảng tích hợp giữ cả **13 dòng thiếu ít nhất một trong hai điểm**. Có **869 dòng đủ 4.2 và 6.1** để mô tả toàn kỳ. Nhóm dùng **808 dòng 2011–2023** để tính tham số chuẩn hóa và dựng lưới. Cùng bộ chuẩn hóa được áp dụng cho **61 tỉnh đủ điểm năm 2024**. [Xem cách dựng lưới, gán nhãn và thống kê theo nhóm STING](Nhom15_STING_PAPI.ipynb)"""))

    nb["cells"] = cells
    nb.metadata.kernelspec = {"display_name": "Python 3", "language": "python", "name": "python3"}
    return nb


def _execute_and_check(path: Path) -> int:
    from scripts.common.notebook_checks import notebook_issues

    env = {
        **os.environ,
        "STING_REPO_ROOT": str(ROOT),
    }
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "nbconvert", "--to", "notebook", "--execute", "--inplace", str(path)],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        encoding="utf-8",
        timeout=600,
    )
    if proc.returncode != 0:
        print(f"nbconvert FAILED ({path.name}):\n" + proc.stdout[-4000:])
        print("STDERR:\n" + proc.stderr[-4000:])
        return 1

    executed = path.read_text(encoding="utf-8")
    check = json.loads(executed)
    issues = notebook_issues(check)
    n_code = sum(cell["cell_type"] == "code" for cell in check["cells"])
    if issues or n_code != 9:
        print(f"FAIL ({path.name}): {n_code} ô mã, {', '.join(issues)}")
        return 1
    path.write_text(executed, encoding="utf-8", newline="\n")
    print(f"notebook OK ({path.name}): {n_code} code cells, 0 error outputs, mọi ô có output")
    return 0


def main() -> int:
    # Build the real font cache before notebook execution; keep cell stderr
    # intact so errors and warnings still fail the publication gate.
    import matplotlib.font_manager  # noqa: F401

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.path.insert(0, str(ROOT))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".sting-papi-prep-", dir=OUT.parent) as directory:
        staged = Path(directory) / OUT.name
        nbf.write(_build_notebook(), staged)
        if result := _execute_and_check(staged):
            return result
        staged.replace(OUT)
    print("written:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
