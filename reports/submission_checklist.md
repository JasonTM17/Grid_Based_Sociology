# Danh sách kiểm tra trước khi nộp bài cuối kỳ — Topic 6 · STING × PAPI

_Cập nhật ngày 28/11/2026 · Nhóm 15._

## Hồ sơ của đồ án

- [x] **Báo cáo DOCX tiếng Việt** — `reports/Nhom15_BaoCao_STING_PAPI.docx` (bảy chương, có Mục 5.3.1 đào sâu STING 2D `4.2 × 6.1`, Mục 5.4 mở rộng STING đa chiều, Mục 5.5 mở rộng hồi quy 17 cấu hình / Conformal 90%, Mục 5.8 **Thống kê mô tả và gợi ý rà soát 63 tỉnh** và Mục 6.5.2 **Suy luận bảng CR1/TWFE, FDR & Moran's I**, mục lục và danh mục 20 hình, 25 bảng, 18 công thức OMML có số trang đã cập nhật), đồng bộ trong [gói thống nhất](../submissions/Nhom15_STING_PAPI.zip).
- [x] **Notebook phân tích thống nhất** — `notebooks/Nhom15_STING_PAPI.ipynb` chạy sạch 25 code cell từ gói giải nén (gộp demo 3×3 giữa kỳ, 240 điểm giả lập, phân cụm PAPI, thống kê bàn giao 63 tỉnh, dự báo, kiểm chứng ngoại lai & Phụ lục A–I: học phần, mở rộng `E2–E4`, hồi quy chuyên sâu, STING đa chiều, suy luận bảng CR1/FDR/không gian, kiểm toán chuẩn mực `Exp A–E` và đào sâu 2D `4.2 × 6.1`). [Kết quả chạy lại](../submissions/verification.json)
- [x] **Notebook tiền xử lý PAPI** — `notebooks/Nhom15_TienXuLy_PAPI.ipynb` chạy sạch 9 code cell trực tiếp từ 14 workbook PAPI gốc qua `PREPROCESSING_PIPELINE` 6 bước.
- [x] **Slide trình bày thống nhất (15 trang)** — `slides/Nhom15_STING_PAPI.pptx` (bảng có thể chỉnh sửa, hai biểu đồ với workbook dữ liệu nhúng + 4 hình chẩn đoán nhúng không tệp ảnh mồ côi; Slide 6–7 quan sát 2024 & dịch chuyển; Slide 8–12 dự báo/hồi quy 17 cấu hình/STING đa chiều/CR1-FDR-Moran's I; Slide 13 thống kê 63 tỉnh; Slide 14–15 hệ thống tích hợp & kết luận; sinh bằng `python scripts/deliverables/slides_author.py` / `build_slides.py`).
- [x] **Dataset thật ≥ 500 × ≥ 10** — panel 882×41 (`data/processed/papi_panel_63_2011_2024.csv`); check: `python scripts/data/check_data.py` → PASS.
- [x] **Gỡ bỏ phân mảnh & thư mục `study/`** — bỏ các bản tách giữa kỳ/cuối kỳ rời, thư mục `study/` và `notebooks/exploratory/` để giữ 1 cấu trúc đồ án hoàn thiện duy nhất.

## Đối chiếu môn học & Thống kê khách hàng

- [x] **Thống kê bàn giao cho khách hàng (63 tỉnh)** — `scripts/analysis/stakeholder_summary.py --with-excel`, tạo `results/stakeholder_province_summary_2024.csv`, `results/stakeholder_summary.md`, `results/figs/stakeholder_quadrants_2024.png`, sheet **Thống kê khách hàng 2024** trong `results/KetQua_STING_PAPI.xlsx` và tab **Thống kê khách hàng** trên `app.py`.
- [x] **Bộ tiền xử lý PAPI** — gói `submissions/Nhom15_STING_PAPI.zip` chứa cả `Nhom15_TienXuLy_PAPI.ipynb` ở cấp đầu cùng `src/preprocessing.py` và 14 workbook gốc; báo cáo Word dùng kết quả `results/preprocessing_audit.csv` và `results/preprocessing_sensitivity.csv`.
- [x] **Classifier học phần (NB, KNN, SVM, cây, RF)** — `scripts/supervised/course_supervised_baselines.py` + `results/course_supervised_baselines.{csv,md}` + `results/figs/course_confusion_matrix.png` (pseudo-label STING; một holdout).
- [x] **Phân tích hồi quy chuyên sâu (17 cấu hình, AR(1) vs Δ6.1, VIF, Wilcoxon & Conformal 90%)** — `scripts/supervised/regression_deep_analysis.py` + `results/regression_deep_analysis.{csv,md}` + `results/regression_conformal_2024.csv` + `results/figs/regression_diagnostics_deep.png` + sheet `Hồi quy chuyên sâu` trong Excel & Tab 2 trên `app.py`.
- [x] **Mở rộng STING đa chiều (Thang thưa, Subspace CLIQUE & QuantileSTING)** — `src/high_dim.py` + `scripts/analysis/high_dim_sting.py` + `results/high_dim_sting.{csv,md}` + `results/high_dim_sting_subspaces.csv` + `results/figs/high_dim_sting_analysis.png` + sheet `STING đa chiều` trong Excel, Phụ lục F notebook & Tab 2 trên `app.py`.
- [x] **Suy luận bảng CR1/TWFE, Kiểm soát Đa kiểm định (Holm/BH/BY FDR) & Moran's I** — `scripts/analysis/panel_inference.py` + `results/panel_inference.{csv,md}` + `results/figs/panel_inference_diagnostics.png` + sheet `Suy luận bảng & FDR` trong Excel, Mục 6.5.2 báo cáo, Phụ lục G notebook & Tab 4 trên `app.py`.
- [x] **Baseline đánh giá nhãn (hoán vị / drift năm)** — `scripts/supervised/classifier_label_baselines.py` + `results/classifier_label_baselines.{csv,md}` (exploratory; không thay bảng primary).
- [x] **Mở rộng chuẩn mực học thuật (`Exp A–E`)** — `scripts/analysis/academic_rigor_experiments.py` + `results/rigor_*.csv` (`5` tệp) + `results/academic_rigor_summary.md` + `results/figs/rigor_*.png` (`2` hình) + sheet `Kiểm toán chuẩn mực Exp A-E` (`30` sheet Excel) + `Phụ lục H` notebook (`25` code cell) + Tab 2–3 trên `app.py` + `tests/test_academic_rigor.py` (`11` test chống rò rỉ).
- [x] **Đào sâu STING 2D (`4.2 × 6.1`)** — `scripts/analysis/sting_2d_deep_dive.py` + `results/sting_2d_deep_dive.{csv,md}` + `results/sting_2d_trajectories_63.csv` + `results/figs/sting_2d_deep_dive.png` + sheet `STING 2D chuyên sâu` + Mục 5.3.1 báo cáo + `Phụ lục I` notebook + Slide 5 ghi chú + Tab 2 `app.py` + `tests/test_sting_2d_deep_dive.py` (`6` test).
- [x] **Q&A theo khái niệm bài giảng & phản biện GV** — `reports/on-tap/qa_course_concepts.md`, `qa_midterm.md`, `qa_final.md`.

## Tái lập / chất lượng mã

- [x] Bộ kiểm thử bao phủ thuật toán STING, thống kê khách hàng 63 tỉnh, UI dashboard 6 tab, notebook thống nhất và tính đồng bộ giữa tệp gốc và gói nộp (`python -m pytest tests -q`).
- [x] Smoke demo (`python scripts/deliverables/demo_smoke.py` → SAN SANG DEMO, toàn bộ mục PASS)
- [x] Từ ZIP giải nén, dựng lại panel và metadata thang đo trùng từng byte. Đối chiếu Mendeley cho 5.118 cặp giá trị có độ lệch bằng 0 trên 756 khóa tỉnh–năm.
- [x] Gói thống nhất có đủ mã ghép nguồn và CSV rác thải/nghèo GSO. Bảng ghép 882 × 59 trùng từng byte khi dựng lại.
- [x] Mọi số liệu trong báo cáo/slide truy được về `results/*.csv` và `results/stakeholder_*.{csv,md}`
- [x] PROVENANCE + SHA-256 cho các nguồn dữ liệu (`data/raw/*/PROVENANCE.md`)
- [x] Model lưu local `models/` (STING pkl + scaler JSON + joblib Ridge/RF)
- [x] Panel v1 khóa với hash (`reports/panel_lock.md`)

## Rà soát hình thức và nội dung

- Bìa theo mẫu giảng viên cung cấp ngày 27/11/2026; giữ thông tin hai thành viên và đề tài. Các bảng Word dùng nền trắng, chữ và đường viền đen; mục lục và danh mục có 104 mục điều hướng (20 hình, 25 bảng, 18 công thức OMML).
- Báo cáo dùng cách diễn đạt học thuật, giải thích CV, MAE, RMSE, AUC và OFAT; giữ khai báo công cụ AI và phân biệt kết quả mô tả với kết luận đã được kiểm chứng.
- Bộ slide gồm 15 trang với ghi chú, số liệu có nguồn và giới hạn đi cùng kết quả; trang cuối gộp kết luận và hỏi đáp. Kịch bản thuyết trình và tài liệu ôn tập dùng cùng số thứ tự slide.
- Người nhận có [hướng dẫn sử dụng dashboard](customer_guide.md) và [giải thích bảng bàn giao 2024](ban-giao-khach-hang-2024.md), cùng nằm trong ZIP. Nhóm mô tả và chỉ số thăm dò không được trình bày như xếp hạng chất lượng chính thức.
- Word, PowerPoint, notebook và các bản sao trong gói được đối chiếu từng byte. `results/MANIFEST.json` trong ZIP liệt kê tệp, vai trò và mã kiểm tra; [verification.json](../submissions/verification.json) gắn kết quả chạy lại với SHA-256 của đúng ZIP.
- Bộ kiểm thử, Ruff, kiểm tra dữ liệu và thực thi lại hai notebook bằng kernel Jupyter tiêu chuẩn trên Ubuntu, Windows, macOS được chạy trong [GitHub Actions](https://github.com/JasonTM17/Grid_Based_Sociology/actions/workflows/ci.yml).

## Các bước nhóm cần thực hiện trước khi nộp bài

- [x] Báo cáo xong giữa kỳ + ghi nhận phản hồi thầy tại `reports/on-tap/midterm_feedback.md` (*"em phân cụm vậy nhưng cuối cùng thống kê với khách hàng cái gì á"*) → đã bổ sung đầy đủ trước khi chốt bản thống nhất.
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

Đầu ra tại `submissions/`:

- `Nhom15_STING_PAPI.zip` (và thư mục giải nén sẵn `Nhom15_STING_PAPI/`) đặt báo cáo `Nhom15_BaoCao_STING_PAPI.docx`, slide `Nhom15_STING_PAPI.pptx`, bộ đôi notebook `Nhom15_STING_PAPI.ipynb` & `Nhom15_TienXuLy_PAPI.ipynb`, `HUONG_DAN.txt`, `requirements.txt` cùng `src/`, `data/`, `scripts/`, `models/`, `results/`, `reports/` ở cấp đầu.
- `SHA256SUMS.txt`: hash gói ZIP; trong thư mục giải nén có `results/MANIFEST.json` ghi hash/vai trò từng file.
- `verification.json` ghi kết quả chạy lại cả hai notebook từ gói giải nén.

Verifier xóa output cũ ở bản sao notebook, dùng kernel mới, kiểm tra đếm lần chạy
và chặn đọc kho mã gốc. Cách mở tệp và chạy lại được ghi trong [hướng dẫn nộp bài](../submissions/HUONG-DAN.txt).
Kịch bản 15 slide: `reports/on-tap/presentation_script.md`.

## Git tag

- [x] `v1.0` — trạng thái hoàn thiện về mặt kỹ thuật của repo tại 2026-11-04.
