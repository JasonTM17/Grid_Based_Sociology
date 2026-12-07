# Danh mục Notebook (`notebooks/`)

Mỗi notebook có thể chạy từ kernel mới. Các tệp đã lưu kết quả để mở và đọc ngay.

Trong tiền xử lý, cờ bước nhảy trên toàn panel phục vụ báo cáo chất lượng dữ liệu. Điều kiện kiểm tra chỉ tiêu đã chọn và bảng đặc trưng dùng dữ liệu đến năm chốt huấn luyện.

## Notebook trong gói nộp

| Thứ tự đọc | Tệp | Mục đích | Cách tái lập |
|---:|---|---|---|
| 1 | [Tiền xử lý PAPI](Nhom15_TienXuLy_PAPI.ipynb) | 9 ô mã cho quy trình sáu bước từ 14 bảng tính gốc (`882 × 41`), kiểm tra thang đo và mốc huấn luyện. | `python scripts/notebooks/gen_preprocessing_notebook.py` |
| 2 | [Phân tích chính](Nhom15_STING_PAPI.ipynb) | 15 ô mã cho Phần 1–7. Phần 1–4 trình bày STING, đối chiếu K-Means/DBSCAN và gán nhãn lên lưới tham chiếu. Phần 5 thống kê hai điểm PAPI và diễn giải kết quả theo nhóm tỉnh. Phần 6–7 trình bày hồi kiểm và kết luận. | `python scripts/notebooks/gen_final_analysis.py` |
| 3 | [Phân tích mở rộng](Nhom15_STING_PAPI_MoRong.ipynb) | 11 ô mã gồm khởi tạo, phân loại, hồi quy chuyên sâu, STING đa chiều, suy luận bảng và phân tích 2D. | `python scripts/notebooks/gen_final_analysis.py` |

Báo cáo đánh số ô từ ô khởi tạo của từng tệp. Mã `/15` thuộc notebook chính, `/11` thuộc notebook phân tích mở rộng và `/09` thuộc notebook tiền xử lý.

Phần 4 của notebook phân tích dùng Lạng Sơn 2023–2024 để minh họa cách tính từ hai điểm gốc đến nhãn STING. Bảng tính hiện z-score, vị trí chia ô và số quan sát trong ô. Hình phóng một phần lưới tham chiếu dựng đến hết 2023.

Ở ô 13/15, Bảng 5.4 liệt kê các tỉnh trong Cụm 2 có điểm 6.1 dưới mốc nội bộ. Bảng 5.5 đối chiếu trung vị 4.2, trung vị 6.1 và tỷ lệ dưới mốc trên 61 tỉnh đủ điểm. Bảng 5.6 dùng mẫu 59 tỉnh hồi kiểm. [CSV gán lưới năm 2024](../results/papi_observed_grid_2024.csv)
