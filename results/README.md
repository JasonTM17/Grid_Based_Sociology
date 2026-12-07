# Kết quả Thực nghiệm & Hình minh họa (`results/`)

Toàn bộ bảng số liệu và hình ảnh trong báo cáo/slide được sinh tự động từ các script trong `scripts/`.

Mở [Bảng kết quả STING–PAPI trong Excel](KetQua_STING_PAPI.xlsx) để xem 30 sheet (Mục lục + 29 bảng kết quả trình bày theo cột, bao gồm **Thống kê 63 tỉnh 2024**, **Hồi quy chuyên sâu**, **STING đa chiều**, **Suy luận bảng & FDR**, **Kiểm toán chuẩn mực Exp A-E** và **STING 2D chuyên sâu**). Trang **Mục lục** dẫn đến từng bảng và ghi tên tệp nguồn. Bản Excel hiển thị dữ liệu tại thời điểm xuất.

## Nhóm kết quả chính

| Nhóm | Tệp tiêu biểu | Nội dung |
|---|---|---|
| Phân cụm STING & tổng hợp | `metrics.csv`, `per_year.csv`, `cluster_labels.csv`, `cluster_profile.{csv,md}`, `robustness.csv`, `analysis_summary.md` | Nhãn cụm 63 tỉnh (2011–2024), hồ sơ cụm, đối chiếu K-Means/DBSCAN & kiểm tra OFAT |
| Gán cụm & dự báo PAPI 2024 | `predict_config_search.csv`, `predict_all_years.csv`, `predict_summary.md`, `papi_observed_grid_2024.csv`, `papi_forecast_2024.json`, `papi_forecast_cv.csv`, `papi_forecast_provinces_2024.csv` | Tìm cấu hình train-only, gán quan sát 2024 (`48` tỉnh Cụm 2 / `12` tỉnh ở ô thưa / `1` tỉnh ở ô rỗng) và dự báo Ridge/xếp hạng rủi ro |
| Thống kê kết quả phân cụm 63 tỉnh | `stakeholder_province_summary_2024.csv`, `stakeholder_summary.md`, `KetQua_STING_PAPI.xlsx` | Phân loại mô tả 63 tỉnh 2024 (`Trong vùng dày 48` / `Ngoài vùng dày, phía điểm cao 8` / `Ngoài vùng dày, 6.1 thấp 5` / `Thiếu DL 2`; CSV nguồn giữ nhãn lịch sử để tái lập), 5 tỉnh giữ Cụm 2 suốt 14/14 năm & dịch chuyển rời Cụm 2 |
| Tiền xử lý & độ nhạy | `preprocessing_audit.{csv,md}`, `preprocessing_sensitivity.{csv,md}`, `protocol_sensitivity.{csv,md}` | Kiểm tra tiền xử lý và căn cứ chọn cách xử lý, độ nhạy giữ/loại outlier và cấu hình |
| Mô hình có giám sát | `supervised_metrics.csv`, `supervised_summary.md`, `supervised_depth.{csv,md}`, `regression_deep_analysis.{csv,md}`, `regression_conformal_2024.csv`, `course_supervised_baselines.{csv,md}`, `course_supervised_sensitivity.csv`, `classifier_label_baselines.{csv,md}` | Ridge/RF & 17 cấu hình hồi quy `6.1` (`AR(1)` vs `Δ6.1`, VIF, Wilcoxon, Conformal `90%`), Logistic cân bằng lớp & 6 classifier học phần |
| Kiểm chứng bên ngoài | `external_validation.{csv,md}`, `external_master_summary.md`, `poverty_validation.{csv,md}` | Đối chiếu ANOVA/Kruskal–Wallis cụm STING với PCI, nghèo GSO V14.47, GRDP & y tế |
| Khảo sát ứng viên | `model_improvement_candidates.md`, `candidates_clustering.{csv,md}`, `candidates_regression.{csv,md}`, `candidates_classification.{csv,md}` | Kết quả thử nghiệm tham khảo các ứng viên mở rộng mô hình |
| Hồi kiểm danh sách rà soát | `review_shortlist_backtest.json`, `review_shortlist_ranks.csv` | Hồi kiểm lịch sử ba cách chọn ca rà soát 6.1 và khung chuẩn bị phiếu thẩm định độc lập |
| Hướng phát triển (đã tích hợp `E2–E4`) | `future_work.md`, `future_work_rank.csv`, `future_work_trajectory.csv`, `future_work_backtest.csv`, `future_work_spatial.csv` | Các nhánh mở rộng: chuẩn hóa hạng trong năm (`E1`, giữ đối chiếu vì phân mảnh `25` cụm / `54,1%` nhiễu), quỹ đạo OLS 63 tỉnh (`E2`), backtest cuốn chiếu `2018–2023` (`E3`), Moran's I (`E4`) & đã áp dụng cân bằng lớp `C3/C1` vào `supervised_metrics.csv` |
| Mở rộng STING đa chiều | `high_dim_sting.{csv,md}`, `high_dim_sting_subspaces.csv` | Thang thưa lưới `d=2..8`, chọn tập con `2D/3D`, Subspace CLIQUE Apriori (`3D–6D`), QuantileSTING hiệu chuẩn `n/res^d` (`8D` sàng lọc & `d1–d8`), mở rộng `PCA(2–4)` và hình `figs/high_dim_sting_analysis.png` |
| Suy luận bảng CR1, FDR & Không gian | `panel_inference.{csv,md}`, `figs/panel_inference_diagnostics.png` | Year-FE + Liang–Zeger CR1 (`63` tỉnh), Wild Cluster Bootstrap (`B=1.999`), TWFE Tỉnh+Năm, Holm/BH/BY FDR trên `383` không gian con & Moran's I phần dư Ridge 2024 |
| Kiểm chứng chuẩn mực học thuật (`Exp A–E`) | `rigor_*.csv` (`5` tệp), `academic_rigor_summary.md`, `figs/rigor_*.png` (`2` hình), sheet `Kiểm toán chuẩn mực Exp A-E` | Nested temporal CV (`Exp A`), calibration/Platt/Isotonic + `PR-AUC₀` + `RF 50..500` (`Exp B`), paired CR1/WCR/Block-Bootstrap + Adaptive Conformal (`Exp C`), Agglomerative Ward/Average/Single + GMM BIC + `200` bootstrap cụm tỉnh (`Exp D`), rolling `W=3,5,7`, `significance_z` & `query_top_down` benchmark (`Exp E`) |
| Phân tích chuyên sâu STING 2D (`4.2 × 6.1`) | `sting_2d_deep_dive.{csv,md}`, `sting_2d_trajectories_63.csv`, `figs/sting_2d_deep_dive.png`, sheet `STING 2D chuyên sâu` | Độ nhạy 15 pha dịch gốc lưới `16×16` (`ARI TB 0,6565`), kề 4 vs 8 hướng (`mc=3..8`), 13 cấu hình hồi quy `sd_4_2` (`Δ4.2`, `HistGB`), `Joint 2D Conformal 90%` (Elip Mahalanobis phủ `98,3%`, giảm `23,5%` diện tích vs Bonferroni) & quỹ đạo 63 tỉnh `2011–2024` |

## Đọc các bảng CSV

Các bảng đầu ra dùng UTF-8 (có thể có BOM), dấu phẩy giữa các cột và dấu chấm thập phân. Dùng khóa `(province_code, year)` cho panel và bảng nhãn mọi năm, cùng khóa `province_code` cho bảng quan sát riêng năm 2024.

`predict_all_years.csv` lưu điểm 4.2 và 6.1 theo độ chính xác dùng để gán nhãn. Workbook có thể hiển thị điểm với ít chữ số thập phân hơn. Trong `papi_observed_grid_2024.csv`, `cluster=-1` là điểm đủ chỉ tiêu nằm ngoài vùng cụm. `grid_status=missing_score` đi cùng ô nhãn trống. Trong `rigor_regime_and_sting_bench.csv`, `disabled` ghi cấu hình tắt `significance_z`.

## Biểu đồ đã xuất (`results/figs/`)

Chứa các tệp `.png` phục vụ báo cáo Word, slide thuyết trình, thống kê bàn giao và dashboard (`00_synthetic_sting.png`, `evolution.png`, `map_2020.png`, `map_2024.png`, `predict_2024.png`, `stakeholder_quadrants_2024.png`, `papi_zscore_comparison.png`, `papi_forecast_*.png`, `external_*.png`, `future_work_overview.png`, `course_confusion_matrix.png`, `supervised_*.png`, ...).
