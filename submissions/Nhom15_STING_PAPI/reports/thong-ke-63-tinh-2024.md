# Thống kê kết quả phân cụm STING–PAPI năm 2024

Các bảng dưới đây mô tả điểm PAPI theo nhóm tỉnh, cho biết tỉnh nào cần đối chiếu thêm và ghi rõ mẫu dùng cho từng phép tính.

Cách cài đặt, lọc tỉnh, xuất CSV/phiếu và ý nghĩa từng cột được trình bày trong [Hướng dẫn sử dụng](huong-dan-dashboard-papi.md).

## 1. Thống kê hai chỉ tiêu theo vùng lưới

Bảng phân tích gồm 882 dòng tỉnh–năm, 41 cột, giai đoạn 2011–2024. Báo cáo dùng 63 đơn vị cấp tỉnh theo phạm vi dữ liệu lịch sử. Năm 2024, 61/63 tỉnh có đủ hai chỉ tiêu **4.2 về kiểm soát tham nhũng trong cung ứng dịch vụ công** và **6.1 về y tế công lập**. Trên lưới STING dựng đến hết năm 2023, 48/61 tỉnh nằm trong vùng dày (78,7%) và 13/61 tỉnh nằm ngoài vùng dày (21,3%), gồm 12 tỉnh vào ô có 1–3 quan sát tham chiếu và một tỉnh vào ô trống.

| Nhóm trong 61 tỉnh đủ điểm | Trung vị 4.2 | Trung vị 6.1 | Số dưới mốc nội bộ 6.1 | Tỷ lệ dưới mốc |
|---|---:|---:|---:|---:|
| Trong vùng dày (Cụm 2) | 2,03168142 | 1,96286917 | 7/48 | 14,58333333% |
| Ngoài vùng dày | 2,17678213 | 1,88912916 | 5/13 | 38,46153846% |

Trong 12 tỉnh có 6.1 dưới mốc, 7 tỉnh vẫn ở Cụm 2. Vị trí trên lưới giúp xác định nhóm so sánh, còn điểm 6.1 giúp chọn tỉnh cần đối chiếu ở cả hai nhóm. Trung vị 4.2 của 13 tỉnh ngoài vùng dày cao hơn trung vị Cụm 2. Cần đọc cùng 6.1 vì năm tỉnh ngoài vùng dày có 6.1 thấp có trung vị 4.2 bằng 2,04960060 và ba tỉnh trong số đó có 4.2 từ trung vị Cụm 2 trở lên.

| Nhóm mô tả | Số tỉnh (% trên 63) | Trung vị 4.2 | Trung vị 6.1 | Gợi ý đối chiếu |
|---|---:|---:|---:|---|
| Trong vùng dày (Cụm 2) | 48 (76,2%) | 2,032 | 1,963 | Duy trì theo dõi; chọn tỉnh tham chiếu có bối cảnh tương đồng. |
| Ngoài vùng dày phía điểm cao | 8 (12,7%) | 2,235 | 1,963 | Chọn ca đối sánh theo chỉ tiêu 4.2; kiểm tra tính phù hợp trước khi đề xuất áp dụng kinh nghiệm. |
| Ngoài vùng dày và 6.1 thấp theo quy tắc rà soát | 5 (7,9%) | 2,050 | 1,787 | Rà soát từng thành phần của chỉ tiêu 6.1 bằng dữ liệu và phản hồi tại địa phương. |
| Thiếu dữ liệu 2024 | 2 (3,2%) | — | — | Xác minh dữ liệu nguồn; chưa xếp nhóm theo kết quả quan sát. |

Các CSV nguồn giữ tên nhóm lịch sử ở cột `action_group` để tái lập. Sheet Excel **Thống kê 63 tỉnh 2024**, dashboard, CSV tải từ dashboard và phiếu HTML dùng tên mô tả như bảng trên. Các tên hiển thị dẫn về cùng nhãn lưới và số liệu theo tỉnh.

Mốc nội bộ 6.1 xấp xỉ **1,8791**, tính bằng `Q25 − 0,5 × (Q75 − Q25)` từ 48 tỉnh thuộc Cụm 2 năm 2024. Các phép đếm dùng mốc trước khi làm tròn. Hai điểm đồng thời là đầu vào của lưới nên các chênh lệch giữa nhóm có ý nghĩa mô tả trong mẫu. Mốc được dùng để đọc lại dữ liệu năm 2024.

## 2. Những trường hợp cần rà soát

- **Rà soát 6.1 trước:** Hà Nội (1,686), Cần Thơ (1,698), Gia Lai (1,787), Long An (1,807) và Bình Dương (1,808). Trung vị GRDP/người 2024 của nhóm là 104,26 triệu đồng so với 80,97 triệu đồng ở vùng lõi; đây là so sánh mô tả, không chứng minh quá tải hay quan hệ nhân quả.
- **Theo dõi trong vùng lõi:** có thêm 7 tỉnh thuộc Cụm 2 dưới ngưỡng 6.1. Đây là danh sách theo dõi, khác với 5 tỉnh ưu tiên ở ô thưa. Xem danh sách và tọa độ ô trong [bảng phân tích chi tiết](../results/stakeholder_summary.md).
- **Chọn điểm tham chiếu:** Phú Thọ, Đà Nẵng, Bình Định, Ninh Thuận và Vĩnh Long đều có đủ 14 năm và nằm trong Cụm 2 ở cả 14 năm trên cùng lưới dựng từ 2011–2023. Đây là mô tả hồi cứu của nhãn, chưa xác nhận ổn định điểm số hay chất lượng dịch vụ.
- **Đối soát dữ liệu thiếu:** Vĩnh Phúc và Tiền Giang không có đủ hai chỉ tiêu quan sát cho năm 2024. Không dùng giá trị dự báo để thay vào bảng phân nhóm quan sát.
- **Theo dõi dịch chuyển 2023→2024.** Trong 59 tỉnh đủ điểm cả hai năm, 43 giữ Cụm 2, 5 vào Cụm 2, 7 rời Cụm 2 và 4 ở ngoài vùng dày cả hai năm. Trong 7 tỉnh rời Cụm 2, 5 thuộc nhóm phía điểm cao và 2 dưới mốc nội bộ 6.1.

**Ví dụ Hà Nội.** Ô `(10, 5)` có 3 điểm tham chiếu, dưới ngưỡng 5 của STING nên nhận nhãn `−1`. Điểm 6.1 là 1,686, dưới mốc rà soát nội bộ 1,8791. Người nhận có thể dùng phiếu để đối chiếu các thành phần của 6.1 với dữ liệu địa phương.

## 3. Giới hạn của thí nghiệm dự báo

Thí nghiệm dùng dữ liệu đến 2023 để dự báo **năm 2024**, không dự báo sau năm 2024. Có 61 dự báo, trong đó 59 tỉnh đối chiếu được với quan sát thực tế.

| Điểm dự báo (59 tỉnh đối chiếu) | MAE Ridge | MAE giữ nguyên điểm 2023 | RMSE Ridge | RMSE giữ nguyên điểm 2023 |
|---|---:|---:|---:|---:|
| 4.2 | 0,0736 | 0,0763 | 0,0972 | 0,0953 |
| 6.1 | 0,0641 | 0,0683 | 0,0770 | 0,0875 |

Dự báo điểm nhận ra **0/11** tỉnh thực tế ngoài vùng dày trong 59 tỉnh đối chiếu. Tỉ lệ kịch bản ngoài vùng dùng 364 cặp phần dư lịch sử, đạt **AUC thăm dò 0,816** trên một kỳ hồi kiểm. Dùng chỉ số này để đọc thứ hạng trong thí nghiệm, **không** đọc như xác suất đã hiệu chỉnh, cảnh báo hiện tại hay căn cứ tự động cho phân bổ nguồn lực. Tương tự, các bộ phân loại học phần đo độ khớp với nhãn do STING sinh, không đo độ đúng của một phân loại xã hội độc lập.

## 4. Tệp đối chiếu kết quả

| Việc cần làm | Tệp hoặc công cụ |
|---|---|
| Lọc 63 tỉnh và chọn nhóm mô tả | [CSV cấp tỉnh](../results/stakeholder_province_summary_2024.csv) hoặc sheet **Thống kê 63 tỉnh 2024** trong [Excel](../results/KetQua_STING_PAPI.xlsx). |
| Xem mốc đối sánh, dịch chuyển, danh sách chi tiết và hình | [Bảng phân tích](../results/stakeholder_summary.md), [biểu đồ](../results/figs/stakeholder_quadrants_2024.png), [dự báo theo tỉnh](../results/papi_forecast_provinces_2024.csv). |
| Xuất Phiếu rà soát tỉnh | Vào tab **Thống kê 63 tỉnh**, tải phiếu HTML và in một trang A4. [Hướng dẫn sử dụng](huong-dan-dashboard-papi.md) |
| Xem phương pháp, báo cáo và cách chạy lại | Mở `Nhom15_BaoCao_STING_PAPI.docx`, `Nhom15_STING_PAPI.pptx` và `HUONG_DAN.txt` ở cấp đầu gói ZIP. Trong kho mã nguồn, xem bảng đường dẫn tương ứng tại [hướng dẫn sử dụng](huong-dan-dashboard-papi.md). |

## 5. Đối chiếu số liệu khi chạy lại

1. Kiểm tra 63 mã tỉnh duy nhất trong CSV và Excel, gồm hai dòng thiếu điểm quan sát.
2. Mở Phần 5 của notebook phân tích. Bảng 5.2 cho phép tra cứu 63 tỉnh. Bảng 5.4 liệt kê 7 tỉnh trong Cụm 2 dưới mốc 6.1. Bảng 5.5 so trung vị, khoảng Q1–Q3 và tỷ lệ dưới mốc trên 61 tỉnh đủ điểm. Phần dự báo dùng Bảng 6.3 để xếp hạng kịch bản trên 59 tỉnh hồi kiểm.
3. Đối chiếu số quan sát tham chiếu, nhãn, điểm 4.2 và điểm 6.1 theo mã tỉnh trong CSV, Excel và phiếu tỉnh.
