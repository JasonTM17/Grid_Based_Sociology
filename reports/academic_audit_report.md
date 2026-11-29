# Báo cáo Rà soát Học thuật Toàn diện & Kế hoạch Hoàn thiện Đồ án (Topic 6 · STING × PAPI)

**Mã học phần:** `MALE431984` (Nhập môn Học máy) · **Nhóm 15** · **Mốc hoàn thành:** M1 → M4 + Kiểm tra hoàn thiện Vòng 2 (`28/28` lỗ hổng đã xử lý)  
**Đối tượng sau hoàn thiện Vòng 2:** `reports/Nhom15_BaoCao_STING_PAPI.docx` (7 chương, `19 Hình`, `24 Bảng`, `18` phương trình OMML, `101` mục điều hướng Word, 100% hình/bảng được trích dẫn trong thân bài), `slides/Nhom15_STING_PAPI.pptx` (15 slide chuẩn `33.0 pt`, `0` ảnh mồ côi, 2 chart Excel nhúng), Excel `29 sheet` (`KetQua_STING_PAPI.xlsx`), Notebook `23 & 9` code cell (gồm Phụ lục H Exp A–E), Dashboard Streamlit `6 tab`, và **`311` kiểm thử `tests/` (`src/` phủ `98%`)**.

---

## 1. Tóm tắt Điều hành & Phương pháp Rà soát (`ORIGINAL_REQUEST.md` R1–R3)

### 1.1 Mục tiêu và chuẩn mực đối chiếu

Báo cáo này thực hiện yêu cầu **R1–R3** trong `ORIGINAL_REQUEST.md` với nguyên tắc bất biến: **mọi chỉ số, p-value, khoảng tin cậy (CI), siêu tham số, tên biến, và vị trí tài liệu đều phải truy xuất trực tiếp tới mã nguồn, dữ liệu hoặc tệp kết quả đã chạy trong repository**, tuyệt đối không suy diễn hoặc làm tròn thiếu căn cứ.

Khung rà soát đối chiếu đồng thời trên **5 nhóm tài liệu chuẩn của môn học**:

1. **`reports/course_requirements.md`:** Trọng số cuối kỳ theo trang 10 `bai-giang-nhap-mon-hoc-may.pdf`: Tiền xử lý (**1,5**), Học model (**1,0**), Đánh giá & thảo luận (**2,0**), Quy ước code + cảnh báo (**1,0**), Báo cáo (**2,5**), tổng **8,0** điểm nhóm + **2,0** điểm vấn đáp cá nhân; yêu cầu dataset thật $\ge 500 \times 10$, quy trình *Test → Decide*, đối chiếu bài giảng phân cụm (`bai-giang-phan-cum.pdf` tr. 8, 25–48) và bài giảng hồi quy.
2. **`reports/submission_checklist.md` & `reports/report_format_notes.md`:** Yêu cầu cấu trúc 7 chương, bìa theo mẫu 27/11/2026 (`Report-proj.pdf.docx`), mục lục 101 mục điều hướng (`19 Hình`, `24 Bảng`, `18` công thức OMML), tiêu đề mục 5.4/5.5/5.8/6.5.2, và gói tự chứa `submissions/Nhom15_STING_PAPI.zip`.
3. **`reports/on-tap/midterm_feedback.md`:** Xử lý góp ý trực tiếp của giảng viên (*"Em phân cụm vậy nhưng cuối cùng thống kê với khách hàng cái gì á?"*) thành bảng phân nhóm mô tả 63 tỉnh và truy vết dịch chuyển 2023→2024.
4. **`reports/on-tap/qa_final.md` & `reports/on-tap/qa_course_concepts.md`:** Kiểm tra sự nhất quán giữa các câu trả lời bảo vệ (48 câu nâng cao + 63 câu khái niệm môn học) với số liệu thực tế trong `.docx` và `.pptx`.
5. **Chuẩn mực nghiên cứu Học máy & Thống kê hiện đại:** Đánh giá độ chặt của Nested Temporal Cross-Validation, hiệu chỉnh xác suất và độ đo không ngưỡng dưới trôi tỷ lệ lớp (class-prevalence drift), suy luận thống kê có gộp cụm theo 63 tỉnh (CR1 / Wild Cluster Bootstrap / Block-Bootstrap), chẩn đoán phần dư, Conformal Prediction thích nghi với trôi phân phối, đối chứng phân cụm đa thuật toán và kiểm chứng độ ổn định bằng bootstrap cụm tỉnh.

### 1.2 Kết quả tổng quan sau hoàn thiện (M1–M4)

| Khía cạnh | Mức độ đạt hiện tại | Trạng thái xác minh |
|---|---|---|
| **Dữ liệu, chống rò rỉ & tái lập mã nguồn** | **Đã kiểm chứng** | Panel `882 × 41` khớp Mendeley `5.118/5.118` (`max \|diff\| = 0.0`), scaler cutoff `2011–2023`, `check_data.py` PASS, `ruff check .` 0 lỗi, `311` pytest (`293` gốc + `11` M1 test + `7` Vòng 2, `src/` phủ `98%`), `265` tham chiếu Q&A 0 lỗi, `29` sheet Excel, `23 & 9` code cell. |
| **Đồng bộ giữa mã nguồn, `.docx` và `.pptx`** | **Đã hoàn thiện (M2–M4)** | `.docx` §5.3–§5.9 cập nhật đầy đủ `C3/C1/Always-1/200-perm/drift`, 17/17 cấu hình `Bảng 11`, `0.0641` vs `0.0640`, 19 hình (gồm 6 hình chẩn đoán/M1 mới), `E1–E4` tách khỏi `§6.7`; `.pptx` 15 slide sửa sạch bảng/mẫu số/title `33.0 pt` và ảnh mồ côi `image3.png`. |
| **Hình thức toán học & biểu diễn bảng biểu** | **Đã hoàn thiện (M2–M3)** | `.docx` bổ sung **18 phương trình OMML (`<m:oMath>`)** đánh số `(1)..(18)` sạch không gãy dòng, `bullets()` đồng nhất `13 pt`; `.pptx` kiểm tra ảnh render PowerPoint COM không tràn chữ hay chồng lấn. |
| **Chặt chẽ thực nghiệm ML & thống kê (M1)** | **Đã hoàn thiện & đóng gói (M1, M4)** | Chạy tái lập trọn bộ **Exp A–E** (`scripts/analysis/academic_rigor_experiments.py`, `results/rigor_*.csv`, `results/figs/rigor_*.png`), bảo toàn bởi `11` unit test chống rò rỉ và đóng gói trong ZIP `--verify`. |

Tổng cộng **28/28 lỗ hổng** (`6` Critical, `15` Major, `7` Minor — `GAP-DOC-01..13`, `GAP-PPTX-01..09`, `GAP-EXP-01..06`) đều đã được xử lý và kiểm chứng ở các mốc M1–M4.

---

## 2. Sổ đăng ký Lỗ hổng Học thuật Chi tiết (Complete Gap Registry)

### 2.1 Lỗ hổng trong Báo cáo Word (`reports/Nhom15_BaoCao_STING_PAPI.docx`)

| Gap ID | Mức độ | Vị trí cụ thể trong `.docx` | Mô tả lỗ hổng & Căn cứ đối chiếu trong repo | Trạng thái |
|---|---|---|---|---|
| **GAP-DOC-01** | **Critical** | `§5.6`, `Bảng 12` | **`C3 Random Forest (balanced)`** (`models/sup_classifier.joblib`) và **`C1 Logistic Regression (balanced)`**, sàn `Always-1` (`0.4001`), `200`-permutation (`p=0.004975`), year-drift floor và Exp B calibration thiếu trong `§5.6`. | **Resolved in M2** (`scripts/deliverables/build_report.py`) |
| **GAP-DOC-02** | **Critical** | Ch. 1, 2, 4, 6 | Trước M2 có `0` phương trình OMML `<m:oMath>`. | **Resolved in M2** (`18` phương trình OMML `(1)..(18)`) |
| **GAP-DOC-03** | **Critical** | Ch. 4, Ch. 5 & `§6.7` | Ch. 4 thiếu phương pháp các nhánh mở rộng; `§6.7` chứa các thực nghiệm đã hoàn tất (`E1–E4`). | **Resolved in M2** (phương pháp ở Ch. 4; `E1–E4` về Ch. 5/§6.5.2; `§6.7`/`§7.2` chỉ giữ việc tương lai) |
| **GAP-DOC-04** | **Critical** | Ch. 5 & Ch. 6 | Thiếu 6 biểu đồ (`regression_diagnostics_deep`, `high_dim_sting_analysis`, `panel_inference_diagnostics`, `supervised_confusion`, 2 hình `rigor_*.png`). | **Resolved in M2** (`19 Hình` khớp `test_report_embeds_current_canonical_figures`) |
| **GAP-DOC-05** | **Major** | Tiêu đề `§5.4`, `§5.5` | Tên mục cũ không khớp nội dung mở rộng trong `submission_checklist.md` & `report_format_notes.md`. | **Resolved in M2** (`101` mục điều hướng Word đã cập nhật) |
| **GAP-DOC-06** | **Major** | `§5.5`, `Bảng 11` | `Bảng 11` chỉ in `10/17` cấu hình hồi quy; thiếu `4/28` Conformal, caveat khả hoán và adaptive Conformal Exp C. | **Resolved in M2** (đủ `17` cấu hình + Conformal + Exp C) |
| **GAP-DOC-07** | **Major** | `§5.5` (`Bảng 9` vs `Bảng 11`) | `0.0641` vs `0.0640` thiếu giải thích đối chiếu giao thức ngay tại `§5.5`. | **Resolved in M2** (đối chiếu 2 đích `α=1.0, n=738` vs đơn đích `α=0.1, n=740` tại `§5.5`) |
| **GAP-DOC-08** | **Major** | `§2.4`, `§5.3`, `README.md:164-165` | Thiếu lý thuyết & thực nghiệm HC/GMM và `README.md:164-165` mô tả lệch nội dung Phụ lục B/C. | **Resolved in M1/M2/M4** (Exp D HC/GMM/bootstrap, `.docx §2.4 & §5.3`, và `README.md`) |
| **GAP-DOC-09** | **Major** | `§2.2`, `§5.1`, `§5.3`, `§5.4` | Thiếu ví dụ lưới `3×3`, bất biến affine z-score `869/869` trong `§5.3`, và `Silh 0.133 / cov24 32.8%` của `2D Quantile` trong `§5.4`. | **Resolved in M2** |
| **GAP-DOC-10** | **Minor** | `§3.1`, `§3.2`, `§5.3`, `§6.5` | Thiếu `109` ô `0.0→NaN`, tác động `19.6%→24.6%` (`7/808`), mã nguồn `V14.47`, và lý do loại biến rác thải (`305/882`). | **Resolved in M2** |
| **GAP-DOC-11** | **Minor** | `§5.5`, `Phụ lục B.3` | Thiếu truy vết Lạng Sơn `(13,9)→(12,10)` ở `§5.5` và lý giải cú rơi 2020 (`0.0998`) qua Exp E ở `B.3`. | **Resolved in M2** |
| **GAP-DOC-12** | **Minor** | `§4.2`, `§5.9` | Thiếu bảng tổng hợp kiểm chứng kỹ thuật & chất lượng mã nguồn. | **Resolved in M2/M4** |
| **GAP-DOC-13** | **Minor** | Style `bullets()` (`report_style.py` / `build_report.py`) | Run gạch đầu dòng lệch `12 pt` vs `13 pt` thân bài `Body Text`. | **Resolved in M2** (`13 pt` đồng bộ) |

### 2.2 Lỗ hổng trong Bộ Slide (`slides/Nhom15_STING_PAPI.pptx`)

| Gap ID | Mức độ | Vị trí cụ thể trong `.pptx` | Mô tả lỗ hổng & Căn cứ đối chiếu trong repo | Trạng thái |
|---|---|---|---|---|
| **GAP-PPTX-01** | **Major** | **Slide 10** (`robustness` table) | Tách riêng cột `Silh.` và `Phủ 2024`, tách `mc=5 (42,6%)` khỏi `mc=4`, sửa `87% → 87,4%`, thêm `Exp E query_top_down`. | **Resolved in M3** (`slides_author.py`, `build_slides.mjs`, render check PNG) |
| **GAP-PPTX-02** | **Major** | **Slide 11** (`external` table) | Ghi tường minh `n (KW / CR1)`: `747/726`, `430/429`, `805/793` và giải thích tách mẫu trong speaker notes. | **Resolved in M3** |
| **GAP-PPTX-03** | **Major** | **Slide 12** (`panel-inf-table`, media) | Điền đủ `β`, `p CR1`, `p TWFE`, `Holm 6 = 0,331` cho GRDP/Nghèo; dời summary `383 KGC` sang `inf-box`; prune triệt để `ppt/media/image3.png` mồ côi (`0` orphans). | **Resolved in M3** |
| **GAP-PPTX-04** | **Major** | **Slide 9** (`reg-table`, `reg-findings`) | Tách dòng `Panel FE` và `Ablation bỏ 6.1`, chuẩn 4 chữ số thập phân, bổ sung `CR1 p=0,00191`, `lag-1`, `Rolling W2` và `Rolling W7`. | **Resolved in M3** |
| **GAP-PPTX-05** | **Major** | **Slide 8** & **Slide 9** | Phân biệt `0,0641` vs `0,0640` ngay trên Slide 8/notes, hiển thị đủ 6 baseline học phần và kết quả `Exp A Nested CV` / `Exp B Platt`. | **Resolved in M3** |
| **GAP-PPTX-06** | **Major** | **Slide 14** (`sys-p1-b` ↔ `sys-p2-t`) | Nới khoảng hở dọc lên `22 px`, đồng bộ `19 hình, 24 bảng, 18 OMML`, Excel `29 sheet`, Notebook `23 & 9` code cell và `311` kiểm thử. | **Resolved in M3/M4/Vòng 2** |
| **GAP-PPTX-07** | **Major** | **Slide 15** (`future-body` ↔ `thanks`) | Cân chỉnh tọa độ `y=136..658` và rút gọn văn bản hợp lý, `0` đè chữ trên ảnh render. | **Resolved in M3** |
| **GAP-PPTX-08** | **Minor** | **Slide 2** (`feature-heading`), **Slides 4, 6** | Nới `feature-heading` Slide 2 thành 1 dòng `23 px`, kiểm chứng 2 biểu đồ Excel nhúng trên ảnh render `Slide4.PNG` & `Slide6.PNG`. | **Resolved in M3** |
| **GAP-PPTX-09** | **Minor** | Toàn bộ 15 slide | Chuẩn hóa tiêu đề trang đồng nhất **`33,0 pt`** (`size_px=44`) trên cả 14 slide nội dung và khóa snapshot với `slides_portable.py --freeze`. | **Resolved in M3** |

### 2.3 Lỗ hổng Phương pháp & Thực nghiệm ML (`GAP-EXP-01..06` — Xử lý trong M1)

| Gap ID | Mức độ | Vấn đề trước M1 | Script / Kiểm chứng bổ sung ở M1 | Trạng thái |
|---|---|---|---|---|
| **GAP-EXP-01** | **Critical** | `predict_supervised.py` & `regression_deep_analysis.py` chọn siêu tham số bằng non-nested expanding CV `2017–2022` (và `predict_sweep.py` dùng `2021–2022` trùng 2 fold cuối của phân loại), chưa đo **thiên lệch lựa chọn (selection optimism)** và độ ổn định của STING theo từng mốc gốc. | **Exp A (`run_exp_a_nested_cv`):** Outer folds `2018..2022` (và `2019..2022`), inner `GridSearchCV` thuần `< outer_year`, đối chiếu cùng 5/4 fold với non-nested; kèm quét lại 224 cấu hình STING nội bộ tại `2018..2023`. | **Resolved in M1** (`results/rigor_nested_cv.csv`) |
| **GAP-EXP-02** | **Critical** | Nhánh phân loại chỉ báo cáo Macro-F1 / Accuracy tại ngưỡng mặc định `0.50` trong khi tỷ lệ lớp 1 trôi từ `44,3%` (2018) lên `91,7%` (2021); thiếu `ROC-AUC`, `PR-AUC` cho cả lớp 1 lẫn **lớp 0 thiểu số**, `Brier`, `LogLoss`, `ECE/MCE`, hiệu chỉnh `Platt`/`Isotonic` nhân quả, điều chỉnh `gamma` cho `SVC(probability=True)` và đối soát `RF n_estimators=50 vs 300`. | **Exp B (`run_exp_b_calibration`):** Đầy đủ chỉ số không ngưỡng, hiệu chỉnh nhân quả (`CalibratedClassifierCV` với inner temporal splits, không dùng `FrozenEstimator` vào CV; kiểm tra riêng độ nhạy `FrozenEstimator` 2024), ngưỡng `tau_f1`/`tau_bal` nhân quả, `SVC` chỉnh `gamma`, và bảng `n_estimators ∈ {50, 100, 300, 500}`. | **Resolved in M1** (`results/rigor_classification_calibration.csv`) |
| **GAP-EXP-03** | **Major** | Kiểm định `Ridge vs Carry-Forward` và `ElasticNet vs Ridge` trên chuỗi OOF `n=366` chỉ dùng Wilcoxon gộp, bỏ qua cấu trúc **lặp lại theo 63 tỉnh**, thiếu kiểm định heteroskedasticity (`BP`), chuẩn tính (`SW/JB`), tự tương quan phần dư bậc 1 trong bảng, và chưa thử Conformal thích nghi với trôi phân phối. | **Exp C (`run_exp_c_clustered_inference_and_conformal`):** Suy luận paired `ΔMAE` & `ΔMSE` với naive, CR1 (`G=63, df=62`), WCR (`B=1999`), Province Block-Bootstrap (`B=2000`), Koenker BP (8F & `log(pop)`), SW/JB, lag-1 panel autocorrelation CR1/DW, và 7 biến thể Conformal out-of-time (`2019..2023 → 2020..2024`). | **Resolved in M1** (`results/rigor_regression_inference_conformal.csv`) |
| **GAP-EXP-04** | **Major** | `metrics.csv` chưa lưu bảng silhouette mẫu chung `n=631` / `n=680`; thiếu so sánh **Agglomerative Clustering** (`ward/average/complete/single`, bài giảng tr. 32–47) và **GMM** (`BIC/AIC`) trên `n=808`; thiếu bootstrap đa thuật toán kiểm chứng độ ổn định của STING so với KMeans/Ward/DBSCAN. | **Exp D (`run_exp_d_unsupervised_and_bootstrap`):** Xuất tường minh `common_631` & `common_680`, chạy trọn bộ Agglomerative (`k=2,3,4`) & GMM (`k=2..5`, `full/diag`), và chạy `200` province-cluster bootstraps (`seed=11`) so sánh label retention, Jaccard, ARI và silhouette. | **Resolved in M1** (`results/rigor_unsupervised_baselines.csv`) |
| **GAP-EXP-05** | **Major** | Chưa kiểm tra học cửa sổ trượt (`W=3,5,7`) so với mở rộng (`expanding`) để lý giải độ lệch dương (`+0.0304`) sau đổi thang 2021 và cú rơi 2020; chưa định lượng tác động của `STING.significance_z` và hiệu năng tỉa nhánh thực tế của `STING.query_top_down`. | **Exp E (`run_exp_e_regime_and_sting_bench`):** So sánh `expanding` vs `rolling W∈{3,5,7}` (`2018–2023`), ổn định STING `2011–2018` vs `2019–2024`, quét `significance_z ∈ {None, 1.0, 1.5, 2.0, 2.5, 3.0}`, và benchmark `query_top_down` vs `query_rect` trên PAPI (`n=808`) lẫn lưới tổng hợp `64×64` (`n=5000`). | **Resolved in M1** (`results/rigor_regime_and_sting_bench.csv`) |
| **GAP-EXP-06** | **Major** | `README.md:164-165` mô tả Phụ lục B & C của `Nhom15_STING_PAPI.ipynb` là OLS/Poly/Logistic và HC/Linkage/Dendrogram, không khớp với nội dung thực tế của notebook; hàm `hc_linkage_and_dendrogram_figure()` (`midterm_clustering.py:620-704`) chưa được gọi vào quy trình xuất báo cáo/notebook. | Đã xác minh đối chiếu trực tiếp mã nguồn & notebook (`builder_and_crosscheck_report.md`); phương pháp HC được kiểm chứng định lượng ở M1 Exp D, tóm tắt ở `.docx §2.4 & §5.3`, và đồng bộ `README.md:164-165` tại M4. | **Resolved in M1/M2/M4** (`README.md`, `§5.3`) |

---

## 3. Đối chiếu Xác minh Chéo Toàn Repo (Verified Cross-Checks)

Mọi nghi vấn sai lệch tiềm ẩn phát hiện trong bước khảo sát `.docx` & `.pptx` đều đã được kiểm chứng lại trực tiếp từ mã nguồn và file CSV gốc trong thư mục gốc dự án:

1. **`0.0641` vs `0.0640` (Ridge MAE 2024 trên `sd_6_1`):** Cả hai số đều đúng theo hai giao thức khác nhau: `0.0641` xuất từ `results/papi_forecast_2024.json` (mô hình Ridge dự báo đồng thời **2 mục tiêu** `4.2 & 6.1`, chọn `α = 1.0` theo **MAE-CV** trên **`738`** cặp đầy đủ cả hai biến); `0.0640` xuất từ `results/supervised_metrics.csv` & `results/regression_deep_analysis.csv` (Ridge **1 mục tiêu** `6.1`, chọn `α = 0.1` theo **$R^2$-CV** trên **`740`** cặp đầy đủ `6.1`).
2. **`RF n_estimators = 50` vs `300`:** `scripts/supervised/course_supervised_baselines.py:374` dùng cố định **`n_estimators = 50`** (`RF unweighted`: CV `0.394 ± 0.070`, holdout Acc `0.627`, F1 `0.560`; `RF balanced` tham khảo trong `course_supervised_sensitivity.csv`: CV `0.539 ± 0.123`, holdout `0.780 / 0.649`), trong khi `scripts/supervised/predict_supervised.py` dùng **`n_estimators = 300`** (`RF unweighted`: CV `0.397`, holdout `0.678 / 0.600`; `C3 RF balanced`: CV `0.524`, holdout `0.712 / 0.569`). Nguyên nhân biến động mạnh nằm ở độ nhạy ngưỡng trên tập kiểm thử thiểu số rất nhỏ (`11` tỉnh lớp 0 ở holdout 2024) — được chứng minh trực tiếp trong M1 Exp B (xem §4.2).
3. **Cỡ mẫu 4 nhóm Kruskal–Wallis (`747`, `430`, `805`) vs 2 nhóm `Year-FE CR1` (`726`, `429`, `793`):** Trong `results/panel_inference.csv`, kiểm định Kruskal–Wallis dùng cả 4 nhóm (gồm 2 cụm nhỏ `n=16` và `n=5`), còn mô hình `Year-FE CR1` so sánh cặp 2 nhóm (`C2 vs -1`), làm mẫu giảm tương ứng `747 → 726`, `430 → 429`, `805 → 793`.
4. **Lý giải mẫu `n = 411` của `8D QuantileSTING mc=7` (`scripts/analysis/panel_inference.py:898-908`):** Từ `n=808` dòng train (`≤2023`), `QuantileSTING` tách 4 cụm `[222, 219, 8, 8]` + `351` nhiễu. Bộ lọc `maj_q7` giữ duy nhất 2 chế độ lớn (`≥ 50` điểm: `222 + 219 = 441` dòng). Khi ghép với PCI (`2011–2022`, bỏ 2023) còn **`n = 411`** (`G = 63`); ghép GRDP (`2018–2023`) còn **`n = 201`** (`G = 60`); ghép Nghèo (`2012–2023`) còn **`n = 393`** (`G = 63`).
5. **Biên độ hệ số khuếch đại sai số chuẩn `se_inflation = se_cr1 / se_iid`:** Trên 6 giả thuyết cốt lõi của `results/panel_inference.csv`: `2d_pci` (`1.4216×`), `2d_grdp` (`1.6665×`), `2d_poverty` (`1.1247×`), `hd8_q7_pci` (`1.2701×`), `hd8_q7_grdp` (`1.1138×`), `hd8_q7_poverty` (`1.9234×`) — đúng bằng khoảng **`1.11×–1.92×`** toàn bảng (và **`1.27×–1.92×`** cho hai dòng 8D PCI & Nghèo trong `qa_course_concepts.md #62`).
6. **Giải phẫu `39` cột số, `109` ô `0.0 → NaN`, và `19.6% → 24.6%`:** Panel `882 × 41` gồm `2` cột chữ (`province_ascii`, `province_vi`) và `39` cột số = `['province_code', 'year']` + `d1..d8` (8) + `sd_1_1..sd_8_3` (29). `step_clean_codes_and_zeros` (`src/preprocessing.py:516-541`) quy đúng **`109`** ô `0.0 → NaN`. Loại bỏ `7` dòng có `|z| > 3` trong `2011–2023` (`808 → 801`) làm co biên `[min, max]` của lưới đều và đẩy nhiễu STING từ `158/808` (**`19.6%`**) lên `197/801` (**`24.6%`**, `4` cụm).
7. **Số liệu kiểm chứng kỹ thuật & đóng gói:** Trước kiểm toán có **`293`** test gốc (coverage cốt lõi `93%` / CI `94%`); sau M1 (`+11` trong `tests/test_academic_rigor.py`) và Vòng 2 (`+7` kiểm thử gia cố `src/`/UI/hồ sơ) nâng tổng kiểm thử lên **`311` (`src/` phủ `98%`)**. `check_qa_sources.py` xác nhận **`265`** tham chiếu (`0` lỗi); gói ZIP thống nhất chứa **`185`** tệp (`SHA256SUMS.txt` & `verification.json` chuẩn LF, Excel **`29 sheet`**, Notebook **`23 & 9`** code cell). (Ghi chú lịch sử trước M4 từng lưu `173` tệp ở `results/MANIFEST.json` và `264` tham chiếu).
8. **Sai lệch mô tả trong `README.md:164-165`:** Như đã ghi tại `GAP-DOC-08`/`GAP-EXP-06`, Phụ lục B thực tế của `notebooks/Nhom15_STING_PAPI.ipynb` là supervised `6.1` (`C3/C1`) và Phụ lục C là nghèo GSO (`2012–2024`), không phải OLS/Poly/Logistic và Dendrogram.

---

## 4. Kết quả Bổ sung Thực nghiệm Chuẩn mực Học thuật (M1 — Exp A–E)

Toàn bộ thí nghiệm được triển khai tại `scripts/analysis/academic_rigor_experiments.py` (tái lập xác định, không phụ thuộc thời gian thực, bảo toàn nghiêm ngặt giới hạn `train < test_year`), xuất ra 5 tệp CSV, 1 tệp tóm tắt `results/academic_rigor_summary.md` và 2 biểu đồ 4 panel (`results/figs/rigor_calibration_and_nested_cv.png`, `results/figs/rigor_inference_conformal_and_sting.png`).

### 4.1 Exp A — Nested Temporal CV & Độ ổn định Lựa chọn STING (`results/rigor_nested_cv.csv`)

Đánh giá bằng Outer Expanding Folds (`2018..2022`, tổng `n=303` mẫu; và sub-aggregate `2019..2022`, `n=242`) với Inner `GridSearchCV` chỉ chạy trên dữ liệu `< outer_year` (inner val `2016..outer_year-1`), so sánh trực tiếp với non-nested CV trên đúng cùng tập outer folds:

| Bài toán | Mô hình | Nested CV `2018–2022` | Non-Nested cùng 5 fold | Selection Optimism | Nested CV `2019–2022` | Non-Nested `2019–2022` | Optimism `19–22` |
|---|---|---:|---:|---:|---:|---:|---:|
| Hồi quy ($R^2$) | `Ridge` | `0.2786` | `0.2789` | `+0.0003` | `0.3050` | `0.3108` | `+0.0058` |
| Hồi quy ($R^2$) | `ElasticNet` | `0.2854` | `0.3007` | **`+0.0153`** | `0.3159` | `0.3314` | **`+0.0155`** |
| Hồi quy ($R^2$) | `RandomForest` | `0.1741` | `0.1834` | `+0.0093` | `0.2337` | `0.2400` | `+0.0062` |
| Hồi quy ($R^2$) | `Delta6.1 Ridge` | `0.2883` | `0.2883` | `0.0000` | `0.3047` | `0.3059` | `+0.0012` |
| Hồi quy ($R^2$) | `AR(1) Ridge` | `0.3066` | `0.3068` | `+0.0002` | `0.3058` | `0.3097` | `+0.0039` |
| Hồi quy ($R^2$) | `Carry-Forward` | `0.1785` | `0.1785` | `0.0000` | `0.1561` | `0.1561` | `0.0000` |
| Phân loại (F1) | `RF balanced` | **`0.4795`** | `0.5306` | **`+0.0511`** | **`0.4997`** | `0.5585` | **`+0.0589`** |
| Phân loại (F1) | `LR balanced` | `0.4651` | `0.4699` | `+0.0048` | `0.4854` | `0.4915` | `+0.0060` |
| Phân loại (F1) | `GaussianNB` | **`0.5559`** | `0.5559` | `0.0000` | **`0.5661`** | `0.5661` | `0.0000` |
| Phân loại (F1) | `Always-1` | `0.4085` | `0.4085` | `0.0000` | `0.4340` | `0.4340` | `0.0000` |
| Phân loại (F1) | `Expanding Majority` | `0.2125` | `0.2125` | `0.0000` | `0.1761` | `0.1761` | `0.0000` |

**Phát hiện trọng yếu của Exp A:**
- **Ở phân loại, chọn `RF balanced` thay cho `GaussianNB` bị khuếch đại bởi Selection Optimism:** Non-nested CV (`0.5238` trên `2017–2022`, `0.5306` trên `2018–2022`) phóng đại năng lực của `RF balanced` lên **`+0.0511` đến `+0.0589` Macro-F1** (do `max_depth` trôi từ `3` ở 2018–2019 sang `6` từ 2020 trở đi). Khi đánh giá nghiêm ngặt bằng **Nested CV**, `GaussianNB` (`0.5559`, `AUC=0.6158`, `optimism=0.0000`) **vượt hẳn `RF balanced` (`0.4795`, `AUC=0.5595`)** lẫn `LR balanced` (`0.4651`, `AUC=0.5297`).
- **Độ nhạy cao của quy trình quét STING nội bộ (`predict_sweep < outer_year`):** Trong 6 mốc gốc `2018..2023`, chỉ có rất ít cấu hình vượt qua 4 bộ lọc cứng (`n_pass = 7, 5, 1, 1, 3, 4 / 224`), cặp chỉ tiêu thắng Top-1 đổi ở **mọi mốc** (`sd_4_4+sd_6_3`, `sd_4_3+sd_6_3`, `sd_4_1+sd_4_3`, `sd_6_1+sd_6_3`, `sd_4_1+sd_4_2`, cuối cùng mới đến `sd_4_2+sd_6_1` tại `2023`), và cấu hình đang đóng băng `sd_4_2+sd_6_1 (3/4/5/2)` thực chất **trượt lọc (`frz_pass=False`) tại cả 5 mốc `2018..2022`** (hạng `173, 169, 160, 175, 155`, `ARI` so với phân hoạch 2023 từ `-0.0022` đến `0.2716`). Đây là minh chứng định lượng sắc bén cho hạn chế phụ thuộc cửa sổ của STING.

### 4.2 Exp B — Hiệu chỉnh Xác suất, Chỉ số Không Ngưỡng & Đối soát `RF 50 vs 300` (`results/rigor_classification_calibration.csv`)

1. **Phân biệt tốt ở xếp hạng nhưng sai lệch xác suất dưới trôi tỷ lệ lớp:**
   - Trên chuỗi **OOF `2017–2022` (`n=364`)**: `GNB` gốc đạt `ROC-AUC = 0.6779`, `PR-AUC(pos=1) = 0.8129`, **`PR-AUC(pos=0 thiểu số) = 0.4441`**, `Brier = 0.2488`, `ECE = 0.1808`, `Macro-F1 = 0.6283`; `RF_bal` gốc đạt `ROC-AUC = 0.6128`, `PR0 = 0.3875`, `Brier = 0.2331`, `ECE = 0.1440`, `F1 = 0.5514`; `LR_bal` gốc yếu hơn (`ROC-AUC = 0.5248`, `PR0 = 0.3412`, `ECE = 0.1043`); `SVC_unw` gốc (`C=10, gamma=0.5`) đạt `ROC-AUC = 0.6783`, `PR0 = 0.4490`.
   - Áp dụng **hiệu chỉnh Platt (`sigmoid`) nhân quả** (`CalibratedClassifierCV` với inner temporal splits) nâng khả năng xếp hạng của `RF_bal` từ `0.6128 → 0.6821` trên OOF (`PR0: 0.3875 → 0.4686`) và **`0.6307 → 0.7045` trên Holdout 2024** (`PR1: 0.8403 → 0.9024`, `PR0: 0.4071 → 0.4651`); trên OOF, khi hiệu chỉnh ngưỡng nhân quả trực tiếp trên luồng xác suất đã hiệu chỉnh (`2017` dùng ngưỡng `0.50` mặc định do chưa có OOF hiệu chỉnh trước đó, `2018–2022` tối ưu trên `p_oof` hiệu chỉnh của các năm trước), `causal_tau_f1` (trung bình `0.3600`, `[0.50, 0.29, 0.29, 0.36, 0.36, 0.36]`) đưa `Macro-F1` của `RF_bal (Platt)` từ `0.4045` (`τ=0.50`) lên **`0.5409`** (`recall_pos0 = 0.2328`, `recall_pos1 = 0.8629`), còn `LR_bal (Platt)` tăng từ `0.4757` lên **`0.5602`** (`causal_tau_f1 = 0.3850`, `recall_pos0 = 0.3017`, `recall_pos1 = 0.8185`) và `RF_unw (Isotonic)` đạt **`0.6018`** (`causal_tau_f1 = 0.4333`, `recall_pos0 = 0.5603`, `recall_pos1 = 0.6653`). Tương tự, `SVC_unw (Platt)` đạt **`ROC-AUC = 0.7708`, `PR1 = 0.9370`, `PR0 = 0.4660`, `Brier = 0.2016`** trên Holdout 2024.
   - **Cảnh báo trôi tỷ lệ lớp (`prevalence drift`):** Vì tỷ lệ lớp 1 tăng mạnh từ `34%` (train dài) lên `78%–92%` (`2020–2024`, holdout `81.36%`), Platt/Isotonic hiệu chỉnh trên lịch sử dài kèm ngưỡng `≤0.50` thường co mọi dự báo 2024 lên `>0.5`, khiến `Macro-F1` rơi về sàn dự đoán toàn 1 (`0.4486`, `BalAcc=0.500`). Ở Holdout 2024, `RF_unw` gốc với ngưỡng nhân quả `causal_tau_f1 = 0.38` đạt **`Acc = 0.8305`, `Macro-F1 = 0.6990` (`ROC-AUC = 0.7150`)** — xác nhận phải báo cáo `ROC-AUC`, `PR-AUC₀` và `Brier` song song với F1 theo ngưỡng.
2. **Giải tỏa dứt điểm mâu thuẫn `RF n_estimators = 50 vs 300`:**
   - Bảng đối soát `{50, 100, 300, 500}` chứng minh **`OOF ROC-AUC` hầu như bất biến theo số cây**: `RF balanced` lần lượt đạt `0.6638 (n=50)`, `0.6655 (n=100)`, `0.6629 (n=300)`, `0.6643 (n=500)`, và `Holdout Brier` ổn định quanh `0.1834–0.1890` (`HO ROC-AUC` `0.6231–0.6402`). Sự sụt giảm từ `0.6490` (`n=50`) xuống `0.5686` (`n=300, 500`) chỉ là dao động rời rạc khi đếm nhãn quanh ngưỡng cứng `0.50` trên đúng **11 tỉnh lớp 0** của một năm holdout duy nhất.

### 4.3 Exp C — Suy luận Gộp 63 Tỉnh trên OOF (`n=366`), Chẩn đoán Phần dư & Conformal Thích nghi (`results/rigor_regression_inference_conformal.csv`)

1. **Kiểm định cặp `ΔMAE` & `ΔMSE` có gộp cụm 63 tỉnh (`G=63, df=62`, `WCR B=1999`, `Province Block-Bootstrap B=2000, seed=11`):**
   - **`Ridge (8F) vs Carry-Forward`:** `ΔMAE = -0.004765` (`se_iid = 0.001724`, **`se_cr1 = 0.001469`**, `se_inf = 0.852×`, `p_iid = 0.00600`, **`p_cr1 = 0.00191`**, **`p_wcr = 0.0040`**, **`p_boot = 0.0020`**, `boot CI95 [-0.007492, -0.001956]`, `p_wilcoxon = 0.01939`, thắng `4/6` fold); `ΔMSE = -0.001114` (`p_cr1 = 0.00110`, `p_wcr = 0.0020`, `p_boot = 0.0030`). Khẳng định cải thiện của Ridge trước Carry-Forward trên chuỗi OOF `n=366` **bền vững dưới cả suy luận gộp tỉnh lẫn bootstrap khối**, dù kiểm định trên riêng `6` giá trị trung bình theo năm không đủ lực (`p = 0.1530`, sign `p = 0.6875`).
   - **`Delta6.1 Ridge vs Carry-Forward`:** `ΔMAE = -0.005126` (`p_cr1 = 0.000187`, `p_wcr = 0.0010`, `p_boot = 0.0010`, thắng `5/6` fold).
   - **Nhưng `Panel FE`, `Delta6.1 Ridge`, và `ElasticNet` KHÔNG vượt `Ridge (8F)` có ý nghĩa thống kê:** `Panel FE vs Ridge` có `ΔMAE = +0.000349` (`p_cr1 = 0.6328`, `p_wcr = 0.6490`, `p_boot = 0.6087`), `ΔMSE = -0.000053` (`p_cr1 = 0.6723`); `Delta6.1 Ridge vs Ridge` có `ΔMAE = -0.000361` (`p_cr1 = 0.1811`, `p_wcr = 0.1875`, `p_boot = 0.1629`, thắng `2/6` fold); `ElasticNet vs Ridge` có `ΔMAE = -0.000006` (`p_cr1 = 0.9790`, `p_wcr = 0.9840`, `p_boot = 0.9795`). Do đó, giữ `Ridge (8F)` làm mô hình tuyến tính chuẩn trong pipeline là hoàn toàn có cơ sở thống kê!
2. **Chẩn đoán phần dư chuẩn mực (`Ridge 8F`):**
   - Trên OOF (`n=366`): Không bác bỏ đồng phương sai Koenker BP trên 8F (`LM = 12.715, p = 0.1220`) lẫn `log(pop)` (`LM = 1.210, p = 0.2713`), phần dư phù hợp phân phối chuẩn (`Shapiro–Wilk W = 0.9967, p = 0.6675`; `Jarque–Bera = 0.654, p = 0.7209`; `skew = -0.061, ex_kurt = 0.167`). Tuy nhiên **kiểm định tự tương quan bậc 1 trong từng tỉnh phát hiện tương quan âm có ý nghĩa** (`n = 301` cặp: `r1 = -0.1533`, `rho_hat = -0.1551`, `SE_CR1 = 0.0590`, **`p_CR1 = 0.0108`**, `DW_panel = 2.1591`) — phản ánh hiện tượng hồi quy về trung bình (mean-reversion) giữa các năm liên tiếp của khảo sát PAPI.
   - Trên Holdout 2024 (`n=59`): `BP_8F LM = 15.409 (p = 0.0517, F p = 0.0423)` tiệm cận ngưỡng phương sai thay đổi nhẹ; `SW W = 0.9804 (p = 0.4566)`; tương quan trễ vs OOF 2022 (`n=57`): `r1 = -0.2460`, `spearman_r = -0.2611 (p = 0.0497)`.
3. **Conformal Prediction thích nghi (`5` mốc out-of-time `2019..2023 → 2020..2024`):**
   - Ở mức danh nghĩa `90%`: `Pooled_Split` đạt trung bình `91.01%` phủ, rộng `0.2820` (`Winkler = 0.3487`), nhưng **tụt xuống `81.67%` tại năm sốc COVID `2020→2021`**. `Rolling_W2` đạt trung bình `91.67%` phủ (`0.2822` rộng) và đặc biệt **thu hẹp khoảng năm 2024 xuống `0.2437` (so với `0.2806` của Pooled) trong khi giữ `93.2%` độ phủ**. `ExpWeighted_rho0.7` đạt `92.01%` phủ (`0.2836`), `Normalized_Split` đạt `92.05%` phủ (rộng `0.3334`), còn **`OOF_CQR` đạt độ nhạy cảnh báo cao nhất (`alert_recall = 0.8571` = `18/21` ca so với `17/21 = 0.8095` của Split)** với `91.68%` độ phủ. Ở mức `80%`, chỉ `Rolling_W3`, `ExpWeighted`, `Pooled_Split` (`82.42%`), `OOF_CQR` (`83.41%`) và `Normalized_Split` (`87.10%`) giữ phủ $\ge 80\%$, còn `Rolling_W2` giảm nhẹ xuống `78.69%`.

### 4.4 Exp D — Baseline Phân cụm Đa Thuật toán, Mẫu Chung `631/680` & `200` Bootstrap Cụm Tỉnh (`results/rigor_unsupervised_baselines.csv`)

1. **Xuất tường minh mẫu chung (`631` ở `2011–2023` & `680` ở `2011–2024`):**
   - Trên `631` điểm chung (`2011–2023`): STING (`k=3`) `0.3658` vs `KMeans k=2` (`0.4565`), `KMeans k=3` (`0.3485`), `KMeans k=4` (`0.3772`), `Agglomerative Ward k=3` (`0.3716`), `GMM full k=3` (`0.3403`), `DBSCAN eps=0.2` (`0.2575`). Trên `680` điểm chung (`2011–2024`): STING `0.3802` vs `KMeans k=2` `0.4605`, `GMM full k=3` `0.3487`, `Ward k=3` `0.3158`, `DBSCAN` `0.2740`.
2. **Phân tích Agglomerative (4 linkage) & GMM (`BIC/AIC`) trên `n=808`:**
   - `Agglomerative Ward (k=2)` đạt Silh `0.4261`, `Ward (k=3)` đạt `0.3390` (kích thước `[474, 171, 163]`, `ARI_vs_STING = 0.2088`). Ngược lại `average` và `single` bộc lộ hiệu ứng kết chuỗi (`chaining`): `single k=2..4` tạo các cụm đơn lẻ `[807, 1]`, `[806, 1, 1]`, còn `average k=3` cho `[622, 185, 1]`.
   - `GMM` (`k=2..5`, `full/diag`): **`GMM full (k=2)` tối ưu cả BIC (`4300.25`) lẫn AIC (`4248.61`)** với `Silh = 0.4301` — củng cố bằng chứng hình học rằng dữ liệu 2D `sd_4_2 × sd_6_1` có cấu trúc lõi–rìa chứ không phân tách nhiều tâm cầu rời rạc.
3. **Ổn định trên `200` lần Bootstrap Cụm 63 Tỉnh (`seed=11`):**
   - **`KMeans (k=2)`:** ổn định nhất (`label retention = 0.9767`, `CI95 [0.9255, 1.0000]`, `ARI = 0.9105`, `sil_boot = 0.4434`).
   - **`STING (3/4/5/2)`:** **`retention = 0.8742`, `CI95 [0.8138, 0.9407]`, `ARI = 0.6371`**, `sil_boot = 0.1675` (tương đương `KMeans k=3`: `0.8721 [0.6856, 0.9888]`, `ARI = 0.6931` và `DBSCAN eps=0.2`: `0.8656`, `ARI = 0.6724`, nhưng **vượt trội rõ rệt so với `Agglomerative Ward k=3`**: `retention = 0.7071 [0.5185, 0.9269]`, `ARI = 0.4746`). Điều này giải thích trực diện vì sao chọn lưới mật độ STING thay vì phân cấp Ward cho nhiệm vụ tách vùng lõi–biên.

### 4.5 Exp E — Cửa sổ Trượt vs Mở rộng, `significance_z` & Benchmark `query_top_down` (`results/rigor_regime_and_sting_bench.csv`)

1. **Cửa sổ trượt vs mở rộng (`2018–2023`):**
   - Trong hồi quy, `expanding` đạt CV `MAE = 0.0669, R² = 0.2958` (`Ridge`) và `0.0666, 0.3108` (`ElasticNet tuned`), nhưng trên Holdout 2024 mang độ lệch dương `+0.0304` (`MAE = 0.0640`). Cửa sổ quá ngắn `rolling_W3` quá thiếu mẫu (`n=184`), làm 2024 tệ đi (`MAE = 0.0762`, `bias = +0.0514`). Ngược lại, **`rolling_W7` (`2016–2022` cho 2024, loại bỏ giai đoạn `2011–2015`)** đạt kết quả Holdout 2024 tốt nhất: `Ridge tuned` **`MAE = 0.0601, R² = 0.4153, bias = +0.0221`** và `ElasticNet tuned` **`MAE = 0.0589, R² = 0.4383, bias = +0.0184`** — chứng minh độ lệch `+0.0304` của mô hình chính chủ yếu bắt nguồn từ dịch chuyển mức nền trước/sau giai đoạn 2016–2021.
   - Ở phân cụm STING, tách thời kỳ cho thấy dịch chuyển rõ: `2011–2018 (n=500)` có `k=2 [312, 5]`, nhiễu `36.6%`, còn `2019–2023 (n=308)` có `k=3 [130, 6, 5]`, nhiễu `54.2%`; dùng STING cửa sổ trượt 5 năm làm tụt độ phủ thực nghiệm (`34.4%–60.7%` vs `42.9%–90.2%` của `expanding`), củng cố quyết định fit STING trên toàn khung `2011–2023`.
2. **Quét `STING.significance_z` (`n=808`):**
   - Khi tăng `z` từ `None → 1.0 → 1.5 → 2.0 → 2.5 → 3.0`: số ô dày giảm đơn điệu `56 → 53 → 50 → 47 → 39 → 32`, tỷ lệ nhiễu tăng **`19.55% → 22.40% → 25.37% → 31.81% → 40.35% → 48.89%`**, độ phủ 2024 rơi từ **`78.69% → 49.18%`**, và Silhouette đổ vỡ tại `z ≥ 2.5` (`-0.0701` tại `z=2.5`, `k=6`). Dù Kruskal–Wallis gộp `PCI_dm` ở `z=3.0` cho `p = 0.0252`, kiểm định chuẩn **`PCI_cr1_p` đạt `0.65–0.98` ở mọi mức `z`** (cụ thể `0.9796` tại `z=3.0`) — bác bỏ hoàn toàn giả thuyết rằng dùng `significance_z` sẽ tạo ra phân tầng ngoại lai thực sự.
3. **Benchmark `STING.query_top_down` vs `query_rect`:**
   - Độ khớp đếm tuyệt đối `exact_match = 1.0` ở toàn bộ `12/12` truy vấn PAPI (`n=808`) và `12/12` truy vấn tổng hợp `64×64` (`L=4, f=4, lv=3, n=5000`). Lưu ý theo cơ chế tỉa nhánh xác suất (Wang 1997), kiểm tra mở rộng trên `1.000` hộp ngẫu nhiên ghi nhận khớp **`999/1000`** ở `conf <= 0.95` và **`1000/1000`** ở `conf = 0.99` (không tuyệt đối mọi hộp bất kỳ khi `conf < 1.0`).
   - Trên vùng truy vấn hẹp (`tight_core`), **`query_top_down` đạt tỷ lệ tỉa nhánh `79.61%` trên PAPI (`31/152` ô, nhanh hơn `1.50×–1.53×`: `1.5222×, 1.5306×, 1.5011×`) và `82.75%` trên lưới `64×64` (`273/1583` ô, nhanh hơn `1.51×–1.92×`: `1.5067×, 1.8778×, 1.9159×`)**; ngược lại trên truy vấn toàn miền (`full_box`, tỉa `0%`), `query_top_down` chậm hơn (`0.41×–0.50×`, cụ thể `0.44×–0.50×` trên PAPI và `0.41×–0.46×` trên `64×64`) so với `query_rect` phẳng do chi phí duyệt cây và tính hàm $\Phi$ chuẩn (thời gian đo thực tế phụ thuộc tải CPU).

---

## 5. Danh sách Kiểm tra Hành động cho M2 (`.docx`) & M3 (`.pptx`)

### 5.1 Quy trình Dựng & Kiểm chứng Bắt buộc (theo `builder_and_crosscheck_report.md`)

- **Cho M2 (`reports/Nhom15_BaoCao_STING_PAPI.docx`):**
  1. Chỉnh sửa `scripts/deliverables/build_report.py` (sinh toàn bộ từ đầu) và `scripts/deliverables/report_style.py` (sửa run `12 pt` ở `Normal` bullets nếu muốn đồng nhất `13 pt`). Thêm hàm dựng OMML (`<m:oMath>`) thay cho công thức text thuần.
  2. Chạy `python scripts/deliverables/build_report.py` → `python scripts/deliverables/update_report_fields.py` (Word COM trên Windows).
  3. **Cập nhật bộ test & packaging bị ràng buộc cứng:**
     - `tests/test_submission_artifacts.py:55-86`: cập nhật tuple các hình nhúng (`figures`) và `len(shapes)` khi thêm hình từ Slides 9, 10, 12, `supervised_confusion.png`, và 2 hình M1.
     - `scripts/deliverables/build_submission_packages.py:420`: cập nhật `expected_catalog = (("Hình", N_FIG), ("Bảng", N_TAB))` trong `verify_report_fields()` khớp đúng số Hình/Bảng mới.
  4. Kiểm tra trực quan bằng `python scripts/deliverables/render_check.py`.
- **Cho M3 (`slides/Nhom15_STING_PAPI.pptx`):**
  1. Chỉnh sửa `scripts/deliverables/slides_author.py` (giữ nguyên Slides 1, 3, 4 bar chart Excel, 5, 6 scatter chart Excel, 7, 13; tái dựng Slides 2, 8, 9, 10, 11, 12, 14, 15; chuẩn hóa tiêu đề `31.5 pt` hoặc `33.0 pt` trên toàn deck và đồng bộ `build_slides.mjs` nếu cần).
  2. Chạy `python scripts/deliverables/slides_author.py` và kiểm tra trực quan từng trang PNG qua `python scripts/deliverables/render_check.py`.
  3. **Bắt buộc đóng băng snapshot:** chạy `python scripts/deliverables/slides_portable.py --freeze slides/Nhom15_STING_PAPI.pptx` để cập nhật `assets/sting_papi_slides_template.pptx` và `assets/sting_papi_slides_evidence.json` (nếu không chạy bước này, `tests/test_slides_portable.py` sẽ báo lỗi!).
  4. Cập nhật các chuỗi kiểm tra cứng trong `tests/test_submission_artifacts.py:250-295` (ví dụ tổng số test `311`, độ phủ, chữ trên Slide 8–12/14).
  5. Chạy lại `python scripts/deliverables/build_submission_packages.py` + `--verify` ở bước cuối (M4/M3) để `submissions/Nhom15_STING_PAPI.zip` đồng bộ `1-1`.

### 5.2 Bảng Hành động Theo Mục `.docx` (M2) & Theo Slide `.pptx` (M3)

| Đích | Mục / Slide | Gap ID liên quan | Công việc cần thực hiện cụ thể |
|---|---|---|---|
| **`.docx` (M2)** | Style & OMML | `GAP-DOC-02`, `GAP-DOC-13` | Bổ sung hàm dựng OMML `<m:oMath>` trong `build_report.py`; đồng bộ `bullets()` về `13 pt` để loại lệch `12 pt` vs `13 pt`. |
| **`.docx` (M2)** | Ch. 1–2 (`§1.2`, `§2.2–2.4`) | `GAP-DOC-02`, `GAP-DOC-08`, `GAP-DOC-09` | Thêm phương trình OMML cho STING, affine z-score, WCSS/Silh/DB/CH/ARI/Macro-F1; bổ sung ví dụ lưới `3×3` và khung lý thuyết Hierarchical Clustering (Ward/Average/Single) & GMM. |
| **`.docx` (M2)** | Ch. 3 (`§3.1–3.2`, `Bảng 2`) | `GAP-DOC-10` | Bổ sung số liệu `109` ô `0.0 → NaN`, tác động `19.6% → 24.6%` khi bỏ 7 `\|z\|>3`, nguồn GSO nghèo `V14.47`, và lý do loại trừ biến rác thải (`305/882`). |
| **`.docx` (M2)** | Ch. 4 (`PHƯƠNG PHÁP`) | `GAP-DOC-02`, `GAP-DOC-03` | Bổ sung phương pháp + phương trình cho `QuantileSTING`, `Subspace CLIQUE`, hồi quy 17 cấu hình + Conformal + caveat khả hoán, cân bằng lớp `C3/C1`, quy tắc 4 nhóm `Q25 - 0.5*IQR`, `FWL/CR1/WCR/TWFE/FDR/Moran's I`, và tóm tắt giao thức `Exp A–E`. |
| **`.docx` (M2)** | Ch. 5 (`§5.3–5.6`, `§5.9`) | `GAP-DOC-01`, `04`, `05`, `06`, `07`, `08`, `09`, `11`, `12` | (1) `§5.3`: thêm `869/869` bất biến z-score, đối chứng HC/GMM & 200 bootstrap tỉnh (Exp D), benchmark `significance_z` & `query_top_down` (Exp E). (2) `§5.4`: đổi đúng tiêu đề mở rộng đa chiều, thêm `Silh 0.133 / cov24 32.8%` của `2D Quantile`, nhúng `high_dim_sting_analysis.png`. (3) `§5.5`: đổi đúng tiêu đề hồi quy 17 cấu hình / Conformal, hiển thị đủ 17 dòng trong `Bảng 11`, giải thích `0.0641` vs `0.0640`, thêm truy vết Lạng Sơn `(13,9)→(12,10)`, đưa `4/28` Conformal + Exp C (CR1/Bootstrap/BP/lag-1/Rolling Conformal) + Exp E (`rolling_W7` `0.0589–0.0601`) + nhúng `regression_diagnostics_deep.png` & `rigor_inference_conformal_and_sting.png`. (4) `§5.6`: cập nhật `Bảng 12` có `C3`, `C1`, `always-1`, sàn hoán vị/drift, Nested CV Exp A, Calibration/ROC-AUC/PR-AUC₀/RF `50..500` Exp B + nhúng `supervised_confusion.png` & `rigor_calibration_and_nested_cv.png`. (5) `§5.9`: ghi rõ `311` pytest (`98%` `src/`), `ruff`, `265` Q&A, `29` sheet Excel, `23 & 9` code cell, `185` tệp ZIP; bổ sung 100% trích dẫn thân bài cho cả `19 Hình` & `24 Bảng`. |
| **`.docx` (M2)** | Ch. 6 (`§6.5.2`, `§6.7`) & `B.3` | `GAP-DOC-03`, `04`, `11` | Chuyển `E1–E4` từ `§6.7 [P335]` lên Chương 5; nhúng `panel_inference_diagnostics.png` vào `§6.5.2`; giải thích cú rơi 2020 trong `Phụ lục B.3` bằng kết quả regime-shift Exp E. |
| **`.pptx` (M3)** | **Slide 2, 4, 6 & Tiêu đề chung** | `GAP-PPTX-08`, `GAP-PPTX-09` | Cố định cỡ chữ tiêu đề đồng bộ trên toàn bộ 15 slide; nới `feature-heading` Slide 2 khỏi wrap đè bảng `features`; kiểm tra legend hai native chart Slide 4 & 6. |
| **`.pptx` (M3)** | **Slide 8 & Slide 9** | `GAP-PPTX-04`, `GAP-PPTX-05` | Ghi rõ phân biệt `0,0641` (2 mục tiêu) vs `0,0640` (1 mục tiêu); tách dòng `Panel FE` và `Ablation bỏ 6.1` trên Slide 9 (đủ `0,0658 (0,289)`); chuẩn hóa 4 chữ số thập phân; bổ sung phát hiện M1 (Nested CV `GNB 0,556 > RF_bal 0,480`, `ROC-AUC` & `Platt 0,705`, `CR1 p=0,0019`, Rolling Conformal `W=2`, `W=7`). |
| **`.pptx` (M3)** | **Slide 10** | `GAP-PPTX-01` | Tách cột `Silh.` khỏi `Phủ 2024`; bỏ `(mc=5: 42,6%)` ra khỏi dòng `mc=4` (hoặc tạo dòng riêng cho `n=369, k=4` time-split); sửa `87%` → `87,4%`; bổ sung ngắn gọn `significance_z` & `query_top_down` (`~80–83%` pruning). |
| **`.pptx` (M3)** | **Slide 11 & Slide 12** | `GAP-PPTX-02`, `GAP-PPTX-03` | Slide 11: ghi rõ hai mẫu số `747/726`, `430/429`, `805/793` trong bảng/notes. Slide 12: điền đủ `β` (`−23,204 / −3,908`), `TWFE` (`0,1084 / 0,7249`) và `Holm 6 = 0,3309`; đưa dòng `383 KGC` ra callout box dưới bảng để tránh lệch cột; xóa `image3.png` mồ côi. |
| **`.pptx` (M3)** | **Slide 14 & Slide 15** | `GAP-PPTX-06`, `GAP-PPTX-07` | Tăng khoảng hở dọc `sys-p1-b` ↔ `sys-p2-t` (Slide 14, từ `0,02 in` lên `≥ 0,15 in`), cập nhật `311` pytest, `29 sheet`, `23 & 9 code cell`; kéo `future-body` Slide 15 lên hoặc rút gọn để hết đè `thanks` (`T=6,52 in`); chạy `render_check.py` và `slides_portable.py --freeze`. |
