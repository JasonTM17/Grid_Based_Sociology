# Danh sách kiểm tra trước khi nộp bài cuối kỳ — Topic 6 · STING × PAPI

_Cập nhật ngày 11/12/2026 · Nhóm 15._

## Hồ sơ của đồ án

- [x] **Báo cáo DOCX tiếng Việt** — `reports/Nhom15_BaoCao_STING_PAPI.docx` trình bày cách triển khai STING và sáu bước tiền xử lý và đối chiếu kết quả gán nhãn, thống kê theo nhóm, chuyển trạng thái và ví dụ Lạng Sơn ở Chương 5. Mục 4.5 nêu quy trình thí nghiệm sáu bước và năm loại đánh giá; mục 5.9 trình bày đánh giá sau phân cụm (chỉ số trong: WCSS, Silhouette, Davies–Bouldin, Calinski–Harabasz; chỉ số ngoài: Rand index đếm theo cặp, ARI, NMI so với phân hoạch STING đóng băng); mục 6.8 trình bày ablation từng thành phần của STING; mục 6.9 trình bày hiệu năng tính toán và truy vấn vùng. Báo cáo có bảy chương, 11 bảng, 17 hình và 18 tài liệu tham khảo có DOI hoặc URL hiển thị (tài liệu [15]–[18] bổ sung cho phần đánh giá). Xem [gói thống nhất](../submissions/Nhom15_STING_PAPI.zip).
- [x] **Notebook phân tích chính** — `notebooks/Nhom15_STING_PAPI.ipynb` có 20 ô mã cho Phần 1–7, từ cơ chế STING đến thống kê 63 tỉnh, dự báo thăm dò và kết luận. Phần 3.3 tính chỉ số trong và chỉ số ngoài của STING, K-Means và DBSCAN; Phần 3.4 đo hiệu năng tính toán và thời gian trả lời truy vấn vùng. [Kết quả chạy lại](../submissions/verification.json)
- [x] **Notebook phân tích mở rộng** — `notebooks/Nhom15_STING_PAPI_MoRong.ipynb` có 13 ô mã gồm khởi tạo và mười hai mục phân tích; Mục 10 là ablation từng thành phần của STING, Mục 11 là quy trình thí nghiệm và các loại đánh giá, Mục 12 là giải phẫu lưới STING (thống kê ô, tầng lưới, độ tin cậy truy vấn từ trên xuống, bậc tăng trưởng). [Kết quả chạy lại](../submissions/verification.json)
- [x] **Notebook tiền xử lý PAPI** — `notebooks/Nhom15_TienXuLy_PAPI.ipynb` chạy sạch 9 code cell trực tiếp từ 14 workbook PAPI gốc qua `PREPROCESSING_PIPELINE` 6 bước.
- [x] **Slide trình bày thống nhất (15 trang).** `slides/Nhom15_STING_PAPI.pptx` có bảng chỉnh sửa được và hai biểu đồ kèm workbook nhúng. Slide 6–7 trình bày quan sát 2024 và dịch chuyển, 8–12 trình bày thực nghiệm bổ sung, 13 thống kê 63 tỉnh, 14 đối chiếu trung vị 4.2 và 6.1 cùng tỷ lệ dưới mốc y tế theo nhóm và 15 tổng kết. Slide 5 có hai dòng đánh giá sau phân cụm (Silhouette và ARI/NMI so với phân hoạch STING), ablation và hiệu năng tính toán, lấy số liệu từ `results/cluster_evaluation_metrics.csv`, `results/cluster_label_crosstab.csv`, `results/sting_ablation.csv` và `results/sting_efficiency.csv`. Mã dựng nằm ở `scripts/deliverables/slides_author.py` và `build_slides.py`.
- [x] **Dataset thật ≥ 500 × ≥ 10** — panel 882×41 (`data/processed/papi_panel_63_2011_2024.csv`); check: `python scripts/data/check_data.py` → PASS.
- [x] **Gỡ bỏ phân mảnh & thư mục `study/`** — bỏ các bản tách giữa kỳ/cuối kỳ rời, thư mục `study/` và `notebooks/exploratory/` để giữ 1 cấu trúc đồ án hoàn thiện duy nhất.

## Đối chiếu môn học và thống kê kết quả phân cụm

- [x] **Thống kê trên 63 tỉnh năm 2024** — `scripts/analysis/stakeholder_summary.py --with-excel` tạo các tệp `results/stakeholder_province_summary_2024.csv`, `results/stakeholder_summary.md`, `results/figs/stakeholder_quadrants_2024.png` và cập nhật bảng Excel `results/KetQua_STING_PAPI.xlsx`. Kết quả hiển thị trong phần thống kê trên `app.py`.
- [x] **Bộ tiền xử lý PAPI** — gói `submissions/Nhom15_STING_PAPI.zip` chứa `Nhom15_TienXuLy_PAPI.ipynb` ở cấp đầu cùng `src/preprocessing.py` và 14 workbook gốc. Word dẫn `results/preprocessing_audit.csv` ở Chương 3. Bảng độ nhạy tiền xử lý nằm trong `results/preprocessing_sensitivity.csv`.
- [x] **Classifier học phần (NB, KNN, SVM, cây, RF)** — `scripts/supervised/course_supervised_baselines.py` + `results/course_supervised_baselines.{csv,md}` + `results/figs/course_confusion_matrix.png` (pseudo-label STING; một holdout).
- [x] **Phân tích hồi quy chuyên sâu (17 cấu hình, AR(1) vs Δ6.1, VIF, Wilcoxon & Conformal 90%)** — `scripts/supervised/regression_deep_analysis.py` + `results/regression_deep_analysis.{csv,md}` + `results/regression_conformal_2024.csv` + `results/figs/regression_diagnostics_deep.png` + sheet `Hồi quy chuyên sâu` trong Excel & Tab 2 trên `app.py`.
- [x] **Mở rộng STING đa chiều (Thang thưa, Subspace CLIQUE & QuantileSTING)** — `src/high_dim.py` + `scripts/analysis/high_dim_sting.py` + `results/high_dim_sting.{csv,md}` + `results/high_dim_sting_subspaces.csv` + `results/figs/high_dim_sting_analysis.png` + sheet `STING đa chiều` trong Excel, Mục 6 của notebook phân tích mở rộng & Tab 2 trên `app.py`.
- [x] **Suy luận bảng CR1/TWFE, Kiểm soát Đa kiểm định (Holm/BH/BY FDR) & Moran's I** — `scripts/analysis/panel_inference.py` + `results/panel_inference.{csv,md}` + `results/figs/panel_inference_diagnostics.png` + sheet `Suy luận bảng & FDR` trong Excel, Mục 7 của notebook phân tích mở rộng và Tab 4 trên `app.py`. Mục 6.2 báo cáo giải thích riêng kết quả PCI của STING 2D.
- [x] **Baseline đánh giá nhãn (hoán vị / drift năm)** — `scripts/supervised/classifier_label_baselines.py` + `results/classifier_label_baselines.{csv,md}` (exploratory; không thay bảng primary).
- [x] **Mở rộng chuẩn mực học thuật (`Exp A–E`)** — `scripts/analysis/academic_rigor_experiments.py` + `results/rigor_*.csv` (`5` tệp) + `results/academic_rigor_summary.md` + `results/figs/rigor_*.png` (`2` hình) + sheet `Kiểm toán chuẩn mực Exp A-E` (`35` sheet Excel) + Mục 8 của notebook phân tích mở rộng + Tab 2–3 trên `app.py` + `tests/test_academic_rigor.py` (`11` test chống rò rỉ).
- [x] **Đào sâu STING 2D (`4.2 × 6.1`)** — `scripts/analysis/sting_2d_deep_dive.py` + `results/sting_2d_deep_dive.{csv,md}` + `results/sting_2d_trajectories_63.csv` + `results/figs/sting_2d_deep_dive.png` + sheet `Phân tích sâu 2D (4.2×6.1)`, Mục 9 của notebook phân tích mở rộng, Slide 5 ghi chú và Tab 2 `app.py`. Báo cáo dùng kết quả quỹ đạo ở Mục 5.4 và độ nhạy lưới ở Mục 6.2.
- [x] **Đánh giá sau phân cụm: chỉ số trong và chỉ số ngoài** — `scripts/analysis/cluster_evaluation.py` + `scripts/common/cluster_evaluation.py` + `results/cluster_evaluation_metrics.csv` + `results/cluster_silhouette_by_cluster.csv` + `results/cluster_label_crosstab.csv` + `results/cluster_evaluation.md` + `results/figs/cluster_evaluation.png` + sheet `Đánh giá phân cụm` và `Silhouette từng cụm` trong Excel; trình bày ở Phần 3.3 của notebook phân tích chính, Mục 5.9 báo cáo và dòng đánh giá của Slide 5. Bốn chỉ số trong (WCSS, Silhouette, Davies–Bouldin, Calinski–Harabasz) tính trên các điểm đã vào cụm; ARI và NMI đo mức khớp với phân hoạch STING đóng băng trên 808 quan sát (326.028 cặp), không đo độ đúng.
- [x] **Ablation từng thành phần của STING** — `results/sting_ablation.csv` + sheet `Ablation STING` trong Excel; trình bày ở Mục 10 của notebook phân tích mở rộng và Mục 6.8 báo cáo. Mỗi cấu hình đổi đúng một thành phần (ngưỡng ô dày, tầng lưới, quy tắc nối ô, bộ lọc ô cha–con) trên 808 quan sát lịch sử và 61 tỉnh đủ điểm năm 2024.
- [x] **Hiệu năng tính toán và truy vấn vùng** — `results/sting_efficiency.csv` + `results/sting_query_benchmark.csv` + sheet `Hiệu năng STING` và `Truy vấn vùng STING` trong Excel; trình bày ở Phần 3.4 của notebook phân tích chính, Mục 6.9 báo cáo và dòng hiệu năng của Slide 5. Thời gian là trung vị các lần lặp trên một máy của nhóm, chỉ dùng để so tốc độ tăng theo số điểm.
- [x] **Quy trình thí nghiệm và các loại đánh giá** — Mục 11 của notebook phân tích mở rộng và Mục 4.5 báo cáo (Bảng 3): sáu bước từ xác định mục đích đến thảo luận, năm loại thí nghiệm (ablation, đánh giá kết quả, hiệu năng tính toán, khả năng diễn giải, độ bền); chia dữ liệu theo thời gian trước khi ước lượng bộ chuẩn hóa.
- [x] **Q&A theo khái niệm bài giảng & phản biện GV** — `reports/on-tap/qa_course_concepts.md`, `qa_midterm.md`, `qa_final.md`. Phần đánh giá sau phân cụm có lời thuyết trình cho hai dòng mới của Slide 5 trong `reports/on-tap/presentation_script.md`, năm câu hỏi 51–55 trong `qa_final.md` và ba câu 64–66 trong `qa_course_concepts.md`; tham chiếu nguồn của các câu hỏi kiểm tra bằng `python scripts/deliverables/check_qa_sources.py`.

## Tái lập / chất lượng mã

- [x] Bộ kiểm thử bao phủ thuật toán STING, thống kê 63 tỉnh, UI dashboard 6 tab, các notebook, tính đồng bộ giữa tệp gốc và gói nộp, cùng các chỉ số đánh giá sau phân cụm, ablation và truy vấn vùng (`tests/test_cluster_evaluation.py`: đếm cặp và ARI khớp scikit-learn, Silhouette bỏ điểm nhiễu, ablation đổi đúng một thành phần, truy vấn ô trả cùng đáp số với quét điểm, đồng bộ năm sheet vào Excel) (`python -m pytest tests -q`).
- [x] Smoke demo (`python scripts/deliverables/demo_smoke.py` → SAN SANG DEMO, toàn bộ mục PASS)
- [x] Từ ZIP giải nén, dựng lại panel và metadata thang đo trùng từng byte. Đối chiếu Mendeley cho 5.118 cặp giá trị có độ lệch bằng 0 trên 756 khóa tỉnh–năm.
- [x] Gói thống nhất có đủ mã ghép nguồn và CSV rác thải/nghèo GSO. Bảng ghép 882 × 59 trùng từng byte khi dựng lại.
- [x] Mọi số liệu trong báo cáo/slide truy được về `results/*.csv` và `results/stakeholder_*.{csv,md}`
- [x] PROVENANCE + SHA-256 cho các nguồn dữ liệu (`data/raw/*/PROVENANCE.md`)
- [x] Model lưu local `models/` (STING pkl + scaler JSON + joblib Ridge/RF)
- [x] Panel v1 khóa với hash (`reports/panel_lock.md`)

## Rà soát hình thức và nội dung

- Bìa theo mẫu giảng viên cung cấp ngày 27/11/2026. Các bảng Word dùng nền trắng, chữ và đường viền đen. Mục lục, danh mục 17 hình và 11 bảng có số trang và liên kết nội bộ.
- Mục 5.4 truy vết điểm PAPI, ô và nhãn STING của Lạng Sơn. Chương 6 tóm tắt độ nhạy của lưới và giới hạn của các phép đối chiếu. Mục 5.9 trình bày đánh giá sau phân cụm, mục 6.8 ablation từng thành phần của STING và mục 6.9 hiệu năng tính toán; các số đo thời gian ghi rõ môi trường đo và chỉ dùng để so tốc độ tăng theo số điểm. Gói nộp kèm hướng dẫn chạy lại.
- Bộ slide gồm 15 trang với ghi chú, số liệu có nguồn và giới hạn đi cùng kết quả; trang cuối gộp kết luận và hỏi đáp. Kịch bản thuyết trình và tài liệu ôn tập dùng cùng số thứ tự slide.
- Người nhận có [hướng dẫn sử dụng dashboard](huong-dan-dashboard-papi.md) và [giải thích thống kê năm 2024](thong-ke-63-tinh-2024.md), cùng nằm trong ZIP. Nhóm mô tả và chỉ số thăm dò không được trình bày như xếp hạng chất lượng chính thức.
- Word, PowerPoint, notebook và các bản sao trong gói được đối chiếu từng byte. `results/MANIFEST.json` trong ZIP liệt kê tệp, vai trò và mã kiểm tra; [verification.json](../submissions/verification.json) gắn kết quả chạy lại với SHA-256 của đúng ZIP.
- [GitHub Actions](https://github.com/JasonTM17/Grid_Based_Sociology/actions/workflows/ci.yml) cấu hình bộ kiểm thử, Ruff, kiểm tra dữ liệu và chạy lại ba notebook bằng kernel Jupyter trên Ubuntu, Windows và macOS.

## Các bước nhóm cần thực hiện trước khi nộp bài

- [x] Báo cáo xong giữa kỳ + ghi nhận phản hồi thầy tại `reports/on-tap/midterm_feedback.md`. Bản hiện tại có bảng thống kê điểm PAPI theo nhóm tỉnh và ghi rõ mẫu số.
- [x] Điền họ tên và MSSV ở trang Nhóm thực hiện (Nguyễn Tiến Sơn — 24110054 · Trần Thị Ngọc Quyên — 24110051).
- [ ] Luyện trình bày cuối kỳ ≤ 15' + Q&A 5' (`reports/on-tap/rehearsal_log.md`)
- [ ] Tập hỏi đáp bảo vệ cuối kỳ (`reports/on-tap/mock_defense_log.md`)
- [ ] Nộp gói `submissions/Nhom15_STING_PAPI.zip` lên cổng LMS theo thông báo giảng viên

## Tạo & kiểm chứng gói thống nhất

```powershell
python scripts/deliverables/update_report_fields.py
python scripts/deliverables/build_submission_packages.py
python scripts/deliverables/build_submission_packages.py --verify
```

Nếu dữ liệu hoặc cấu hình đã đổi, chạy lại `python scripts/analysis/stakeholder_summary.py --with-excel` rồi `python scripts/analysis/cluster_evaluation.py --with-excel` trước khi dựng lại notebook, báo cáo và slide, để năm sheet đánh giá trong Excel khớp với các tệp CSV đã lưu.

Đầu ra tại `submissions/`:

- `Nhom15_STING_PAPI.zip` và thư mục giải nén sẵn đặt báo cáo, slide, ba notebook `Nhom15_STING_PAPI.ipynb`, `Nhom15_STING_PAPI_MoRong.ipynb` và `Nhom15_TienXuLy_PAPI.ipynb`, cùng `HUONG_DAN.txt`, `requirements.txt`, `src/`, `data/`, `scripts/`, `models/`, `results/` và `reports/` ở cấp đầu.
- `SHA256SUMS.txt`: hash gói ZIP; trong thư mục giải nén có `results/MANIFEST.json` ghi hash/vai trò từng file.
- `verification.json` ghi kết quả chạy lại cả ba notebook từ gói giải nén.

Verifier xóa output cũ ở bản sao notebook, dùng kernel mới, kiểm tra đếm lần chạy
và chặn đọc kho mã gốc. Cách mở tệp và chạy lại được ghi trong [hướng dẫn nộp bài](../submissions/HUONG-DAN.txt).
Kịch bản 15 slide: `reports/on-tap/presentation_script.md`.

## Git tag

- [x] `v1.0` — trạng thái hoàn thiện về mặt kỹ thuật của repo tại 2026-11-04.
