# Danh mục Notebook (`notebooks/`)

Mỗi notebook có thể chạy từ kernel mới. Các tệp đã lưu kết quả để mở và đọc ngay.

Trong tiền xử lý, cờ bước nhảy trên toàn panel phục vụ báo cáo chất lượng dữ liệu. Điều kiện kiểm tra chỉ tiêu đã chọn và bảng đặc trưng dùng dữ liệu đến năm chốt huấn luyện.

## Notebook trong gói nộp

| Tệp | Mục đích | Cách tái lập |
|---|---|---|
| [Phân tích chính](Nhom15_STING_PAPI.ipynb) | 15 ô mã cho Phần 1–7, từ cơ chế STING, đối chiếu K-Means/DBSCAN đến thống kê trên 63 tỉnh năm 2024, dự báo thăm dò và kết luận. | `python scripts/notebooks/gen_final_analysis.py` |
| [Phụ lục A–I](Nhom15_STING_PAPI_PhuLuc.ipynb) | 11 ô mã gồm khởi tạo, phân loại, hồi quy chuyên sâu, STING đa chiều, suy luận bảng và phân tích 2D. | `python scripts/notebooks/gen_final_analysis.py` |
| [Tiền xử lý PAPI](Nhom15_TienXuLy_PAPI.ipynb) | 9 ô mã cho quy trình sáu bước từ 14 bảng tính gốc (`882 × 41`) và thử nghiệm làm sạch, biến đổi. | `python scripts/notebooks/gen_preprocessing_notebook.py` |

Báo cáo đánh số ô từ ô khởi tạo của từng tệp. Mã `/15` thuộc notebook chính, `/11` thuộc notebook phụ lục và `/09` thuộc notebook tiền xử lý.

Phần 4 của notebook phân tích dùng Lạng Sơn 2023–2024 để minh họa cách tính từ hai điểm gốc đến nhãn STING. Bảng tính hiện z-score, vị trí chia ô và số quan sát trong ô. Hình phóng một phần lưới tham chiếu dựng đến hết 2023.
