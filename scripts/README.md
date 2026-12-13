# Hệ thống Mã nguồn Pipeline (`scripts/`)

Tất cả script được chạy từ thư mục gốc dự án (ví dụ: `python scripts/data/check_data.py`).

| Thư mục | Vai trò | Tệp tiêu biểu |
|---|---|---|
| `scripts/data/` | Dựng panel PAPI, metadata thang đo, đối chiếu Mendeley, kiểm tra tiền xử lý & nạp nguồn ngoại lai | `build_panel.py`, `build_scale_metadata.py`, `build_external_master.py`, `check_data.py`, `crosscheck_mendeley.py`, `preprocessing_audit.py`, `preprocessing_sensitivity.py` |
| `scripts/analysis/` | Chạy STING theo cấu hình chốt, quét tham số, kiểm chứng PCI/nghèo, thống kê bàn giao 63 tỉnh, hồi kiểm rà soát, thực nghiệm hướng phát triển, STING đa chiều, suy luận bảng CR1/FDR, kiểm toán Exp A–E & đánh giá sau phân cụm (chỉ số trong, chỉ số ngoài, ablation, hiệu năng) | `first_real_cluster.py`, `predict_sweep.py`, `predict_demo.py`, `run_analysis.py`, `cluster_profile.py`, `protocol_sensitivity.py`, `external_validation.py`, `poverty_validation.py`, `stakeholder_summary.py`, `client_product.py`, `dashboard_data.py`, `review_shortlist_backtest.py`, `future_work.py`, `high_dim_sting.py`, `panel_inference.py`, `sting_2d_deep_dive.py`, `academic_rigor_experiments.py`, `cluster_evaluation.py`, `sting_grid_anatomy.py` |
| `scripts/supervised/` | Huấn luyện hồi quy & phân loại đối chứng theo bài giảng (Ridge, ElasticNet, RF, Logistic, NB, KNN, SVM, DT), chẩn đoán chuyên sâu & sàng lọc ứng viên | `predict_supervised.py`, `course_supervised_baselines.py`, `classifier_label_baselines.py`, `supervised_depth.py`, `regression_deep_analysis.py`, `candidates_regression.py`, `candidates_classification.py`, `candidates_clustering.py` |
| `scripts/figures/` | Sinh hình ảnh minh họa chất lượng cao cho báo cáo, dự báo lưới & ảnh bìa repo | `fig_grid_levels_and_elbow.py`, `forecast_papi_grid.py`, `build_banner.py` |
| `scripts/notebooks/` | Tạo notebook tiền xử lý, phân tích chính và phân tích mở rộng | `gen_preprocessing_notebook.py`, `gen_final_analysis.py` |
| `scripts/deliverables/` | Đóng gói báo cáo DOCX, slide PPTX 12 trang, ZIP nộp bài thống nhất, kiểm tra kết xuất và chạy thử. Kiểm tra nguồn Q&A chỉ áp dụng khi có tài liệu riêng trên máy. | `build_report.py`, `report_style.py`, `slides_author.py`, `build_slides.py`, `build_slides.mjs`, `slides_chart_workbooks.py`, `slides_portable.py`, `build_submission_packages.py`, `check_qa_sources.py`, `demo_smoke.py`, `render_check.py`, `update_report_fields.py` |
| `scripts/common/` | Module tiện ích dùng chung (style hình, kiểm tra CSV, sơ đồ STING/nhiễu 2D, dự báo lưới, kiểm tra notebook, chỉ số đánh giá phân cụm) | `fig_style.py`, `csv_checks.py`, `midterm_clustering.py`, `papi_pred_common.py`, `papi_forecast.py`, `notebook_checks.py`, `cluster_evaluation.py` |

## Đánh giá sau phân cụm

`python scripts/analysis/cluster_evaluation.py` tính lại bốn phần sau trên cùng một mẫu với lưới tham chiếu của notebook chính (808 quan sát đủ hai chỉ tiêu đến hết 2023; 61 tỉnh đủ điểm năm 2024), dùng lại cấu hình đóng băng trong `models/predict_config.json`:

1. Chỉ số trong (WCSS, Silhouette, Davies–Bouldin, Calinski–Harabasz) và chỉ số ngoài (Rand index đếm theo cặp, ARI, NMI so với phân hoạch STING đóng băng) của STING, K-Means k=2–5 và DBSCAN, cùng bảng đếm cặp nhãn.
2. Silhouette từng cụm để vẽ hình theo từng cụm.
3. Ablation: đổi từng thành phần của STING (ngưỡng ô dày, tầng lưới, quy tắc nối ô, bộ lọc ô cha–con), giữ nguyên phần còn lại.
4. Hiệu năng: thời gian dựng lưới, tạo cụm, gán nhãn của STING, K-Means và DBSCAN theo số điểm (808 đến 10⁶ điểm), và thời gian trả lời truy vấn vùng bằng thống kê ô so với quét từng điểm.

Kết quả ghi vào `results/cluster_evaluation_metrics.csv`, `results/cluster_silhouette_by_cluster.csv`, `results/cluster_label_crosstab.csv`, `results/sting_ablation.csv`, `results/sting_efficiency.csv`, `results/sting_query_benchmark.csv`, `results/cluster_evaluation.md` và `results/figs/cluster_evaluation.png`. Các chỉ số ở phần 1–3 là tất định; thời gian ở phần 4 phụ thuộc máy và đổi giữa các lần chạy. `python scripts/analysis/sting_grid_anatomy.py` ghi thêm `results/sting_grid_anatomy.csv`: thống kê ô và tầng lưới của cấu hình đóng băng, tác dụng của độ tin cậy lên truy vấn từ trên xuống, hệ số góc log–log của thời gian theo số điểm đọc từ `sting_efficiency.csv`, kiểm chứng thống kê ô cha bằng phép gộp Chan của ô con, recall của tỉa nhánh trên hộp ngẫu nhiên lệch vạch ô, và góc tăng trưởng riêng từng bước của STING; notebook mở rộng đọc ở Mục 12.

- `--with-excel`: cập nhật thêm năm sheet `Đánh giá phân cụm`, `Silhouette từng cụm`, `Ablation STING`, `Hiệu năng STING`, `Truy vấn vùng STING` và các dòng tương ứng trong trang Mục lục của `results/KetQua_STING_PAPI.xlsx` (bỏ qua nếu chưa có tệp Excel).
- `--skip-timing`: chỉ chạy phần chỉ số và ablation, bỏ đo thời gian; khi đó không có hình, bản tóm tắt và cập nhật Excel.

Hàm tính dùng chung (Silhouette từng điểm, đếm cặp, RI kỳ vọng, ARI, đồng hồ bấm giờ lấy trung vị) nằm ở `scripts/common/cluster_evaluation.py`; notebook chính nhập các hàm này ở ô [Khởi tạo] và tự tính lại để đối chiếu với bảng đã lưu, notebook mở rộng đọc `results/sting_ablation.csv`. Thứ tự chạy lại đầy đủ: `stakeholder_summary.py --with-excel` → `cluster_evaluation.py --with-excel` → `sting_grid_anatomy.py` → `gen_final_analysis.py` → `build_report.py` → `build_slides.py`.
