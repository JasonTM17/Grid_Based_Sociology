# Thống kê kết quả phân cụm STING trên 63 tỉnh năm 2024

Sau khi gán nhãn trên lưới tham chiếu dựng đến hết năm 2023, nhóm thống kê điểm PAPI gốc, tỷ lệ dưới mốc nội bộ 6.1 và sự thay đổi nhãn giữa hai năm. Mỗi tỉnh là một đơn vị quan sát.

Mọi số liệu dưới đây được tính tất định từ bộ nhãn đóng băng (`results/papi_observed_grid_2024.csv`, `results/predict_all_years.csv`, `results/papi_forecast_provinces_2024.csv`) và dữ liệu độc lập (`PCI 2022`, `GRDP/người 2024`, `Nghèo GSO 2024`).

## 1. So sánh điểm quan sát theo vị trí trên lưới

Trên 48 tỉnh thuộc Cụm 2 năm 2024, trung vị 4.2 là 2.03168142 (Q25–Q75 từ 1.99278593 đến 2.08442831). Trung vị 6.1 là 1.96286917 (Q25–Q75 từ 1.92296842 đến 2.01067507). Mốc nội bộ 6.1 bằng `Q25 − 0.5 × (Q75 − Q25)` và xấp xỉ 1.87911509. Các phép đếm dùng điểm và mốc trước khi làm tròn.

| Vị trí trên lưới tham chiếu | Số tỉnh đủ hai điểm | Trung vị 4.2 | Trung vị 6.1 | Số dưới mốc | Tỷ lệ dưới mốc |
|---|---:|---:|---:|---:|---:|
| Trong vùng dày (Cụm 2) | 48 | 2.03168142 | 1.96286917 | 7/48 | 14.58333333% |
| Ngoài vùng dày | 13 | 2.17678213 | 1.88912916 | 5/13 | 38.46153846% |

Tỷ lệ dưới mốc 6.1 cao hơn ở nhóm ngoài vùng dày. Bảy trong 12 tỉnh dưới mốc vẫn thuộc Cụm 2, nên cần đối chiếu điểm 6.1 ở cả hai nhóm. Chênh lệch trung vị mô tả các nhóm được hình thành từ chính hai điểm 4.2 và 6.1. Mốc 6.1 được tính hồi cứu trên đặc trưng của Cụm 2 năm 2024.

### Độ nhạy của mốc 6.1 năm 2024

Giữ nguyên nhãn và đếm điểm 6.1 dưới Q1 − k × IQR. Q1 và IQR lấy từ Cụm 2. Nhóm chọn nửa IQR làm khoảng đệm dưới Q1 để rà soát hồi cứu. Đây là quy ước mô tả.

| k | Mốc 6.1 | Trong Cụm 2 | Ngoài vùng dày |
|---:|---:|---:|---:|
| 0.25 | 1.9010 | 9/48 | 7/13 |
| 0.50 | 1.8791 | 7/48 | 5/13 |
| 0.75 | 1.8572 | 7/48 | 5/13 |
| 1.00 | 1.8353 | 3/48 | 5/13 |

### Bốn nhóm mô tả trên 63 tỉnh

Trong 13 tỉnh ngoài vùng dày, 12 tỉnh vào ô có 1–3 quan sát tham chiếu và một tỉnh vào ô trống. Hai tỉnh thiếu điểm có dòng riêng trong bảng cơ cấu.

| Nhóm mô tả | Số tỉnh | Tỉ lệ /63 | Trung vị 4.2 | Trung vị 6.1 | Trung vị số năm Cụm 2 | Trung vị kịch bản ngoài vùng 2024 (%) | Trung vị GRDP 2024 (tr.đ) | Trung vị PCI 2022 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Ngoài vùng dày phía điểm cao** | 8 | 12.7% | 2.2353 | 1.9631 | 10.0 | 39.8% | 87.38 | 64.78 |
| **Trong vùng dày (Cụm 2)** | 48 | 76.2% | 2.0317 | 1.9629 | 11.5 | 18.5% | 80.97 | 65.25 |
| **Ngoài vùng dày, 6.1 thấp** | 5 | 7.9% | 2.0496 | 1.7875 | 8.0 | 31.3% | 104.26 | 66.74 |
| **Thiếu dữ liệu 2024** | 2 | 3.2% | — | — | 11.5 | 22.3% | 108.94 | 66.04 |

### Các tỉnh ngoài vùng dày hoặc thiếu điểm

#### Ngoài vùng dày phía điểm cao (`n = 8`)

| Tỉnh | 4.2 | 6.1 | Ô lưới 2024 | Đặc điểm điểm số | Gợi ý đối chiếu |
|---|---:|---:|:---:|---|---|
| Cà Mau | 2.178 | 1.888 | `(13, 9)` | 4.2 từ trung vị trở lên; 6.1 quanh vùng dày | Đối chiếu các thành phần 4.2 và khảo sát tại địa phương trước khi đề xuất áp dụng kinh nghiệm. |
| Quảng Ninh | 2.260 | 1.889 | `(14, 9)` | 4.2 từ trung vị trở lên; 6.1 quanh vùng dày | Đối chiếu các thành phần 4.2 và khảo sát tại địa phương trước khi đề xuất áp dụng kinh nghiệm. |
| An Giang | 2.159 | 1.911 | `(13, 9)` | 4.2 từ trung vị trở lên; 6.1 quanh vùng dày | Đối chiếu các thành phần 4.2 và khảo sát tại địa phương trước khi đề xuất áp dụng kinh nghiệm. |
| Tây Ninh | 2.285 | 1.924 | `(15, 10)` | 4.2 từ trung vị trở lên; 6.1 quanh vùng dày | Đối chiếu các thành phần 4.2 và khảo sát tại địa phương trước khi đề xuất áp dụng kinh nghiệm. |
| Bà Rịa - Vũng Tàu | 2.258 | 2.002 | `(14, 11)` | Cả hai điểm từ trung vị vùng dày trở lên | Chọn ca đối sánh hai chỉ tiêu và xác minh bối cảnh trước khi rút ra bài học quản lý. |
| Sóc Trăng | 2.252 | 2.048 | `(14, 12)` | Cả hai điểm từ trung vị vùng dày trở lên | Chọn ca đối sánh hai chỉ tiêu và xác minh bối cảnh trước khi rút ra bài học quản lý. |
| Bình Thuận | 2.218 | 2.112 | `(14, 13)` | Cả hai điểm từ trung vị vùng dày trở lên | Chọn ca đối sánh hai chỉ tiêu và xác minh bối cảnh trước khi rút ra bài học quản lý. |
| Hà Tĩnh | 2.050 | 2.191 | `(11, 15)` | Cả hai điểm từ trung vị vùng dày trở lên | Chọn ca đối sánh hai chỉ tiêu và xác minh bối cảnh trước khi rút ra bài học quản lý. |

#### Ngoài vùng dày, 6.1 thấp (`n = 5`)

| Tỉnh | 4.2 | 6.1 | Ô lưới 2024 | Đặc điểm điểm số | Gợi ý đối chiếu |
|---|---:|---:|:---:|---|---|
| Hà Nội | 1.931 | 1.686 | `(10, 5)` | 4.2 dưới trung vị; 6.1 dưới mốc rà soát | Đối chiếu các thành phần 4.2 và 6.1 với dữ liệu địa phương để xác định nội dung cần rà soát. |
| Cần Thơ | 2.016 | 1.698 | `(11, 5)` | 4.2 dưới trung vị; 6.1 dưới mốc rà soát | Đối chiếu các thành phần 4.2 và 6.1 với dữ liệu địa phương để xác định nội dung cần rà soát. |
| Gia Lai | 2.050 | 1.787 | `(11, 7)` | 4.2 từ trung vị trở lên; 6.1 dưới mốc rà soát | Rà soát các thành phần của chỉ tiêu y tế công lập 6.1 và xác minh bằng dữ liệu địa phương. |
| Long An | 2.074 | 1.807 | `(12, 7)` | 4.2 từ trung vị trở lên; 6.1 dưới mốc rà soát | Rà soát các thành phần của chỉ tiêu y tế công lập 6.1 và xác minh bằng dữ liệu địa phương. |
| Bình Dương | 2.177 | 1.808 | `(13, 7)` | 4.2 từ trung vị trở lên; 6.1 dưới mốc rà soát | Rà soát các thành phần của chỉ tiêu y tế công lập 6.1 và xác minh bằng dữ liệu địa phương. |

#### Thiếu dữ liệu 2024 (`n = 2`)

| Tỉnh | 4.2 | 6.1 | Ô lưới 2024 | Đặc điểm điểm số | Gợi ý đối chiếu |
|---|---:|---:|:---:|---|---|
| Vĩnh Phúc | — | — | `—` | Thiếu chỉ tiêu 4.2 hoặc 6.1 | Kiểm tra lại mẫu khảo sát PAPI 2024 và thu thập bổ sung trước khi xếp nhóm. |
| Tiền Giang | — | — | `—` | Thiếu chỉ tiêu 4.2 hoặc 6.1 | Kiểm tra lại mẫu khảo sát PAPI 2024 và thu thập bổ sung trước khi xếp nhóm. |

#### 5 tỉnh giữ nhãn Cụm 2 ở 14/14 năm

**Phú Thọ** (`4.2=2.205`, `6.1=1.947`), **Đà Nẵng** (`4.2=2.023`, `6.1=1.923`), **Bình Định** (`4.2=2.113`, `6.1=2.009`), **Ninh Thuận** (`4.2=2.194`, `6.1=1.995`), **Vĩnh Long** (`4.2=2.071`, `6.1=1.924`).

#### 7 tỉnh trong Cụm 2 có 6.1 dưới mốc 1.8791

**TP. Hồ Chí Minh** (`4.2=2.005`, `6.1=1.759`, ô `(11, 6)`), **Đồng Nai** (`4.2=2.009`, `6.1=1.764`, ô `(11, 6)`), **Lâm Đồng** (`4.2=1.853`, `6.1=1.826`, ô `(9, 8)`), **Bình Phước** (`4.2=1.940`, `6.1=1.840`, ô `(10, 8)`), **Hải Phòng** (`4.2=1.897`, `6.1=1.842`, ô `(9, 8)`), **Điện Biên** (`4.2=2.053`, `6.1=1.846`, ô `(11, 8)`), **Trà Vinh** (`4.2=2.027`, `6.1=1.856`, ô `(11, 8)`).

## 2. Dịch chuyển trạng thái 2023 → 2024

Có 59 tỉnh đủ điểm cả hai năm để so sánh nhãn. Bốn tỉnh thiếu điểm ở một năm được liệt kê để đối chiếu tổng 63 tỉnh.

| Xu hướng dịch chuyển 2023 → 2024 | Số tỉnh | Danh sách tỉnh |
|---|---:|---|
| Giữ nhãn Cụm 2 | 43 | TP. Hồ Chí Minh, Hải Phòng, Điện Biên, Trà Vinh, Kon Tum, Lào Cai, Lai Châu, Bến Tre, Quảng Ngãi, Đà Nẵng, Vĩnh Long, Bạc Liêu, Hà Giang, Hà Nam, Kiên Giang, Bắc Giang, Đồng Tháp, Phú Thọ, Đắk Lắk, Cao Bằng, Ninh Bình, Sơn La, Yên Bái, Hải Dương, Hậu Giang, Nghệ An, Thái Nguyên, Nam Định, Khánh Hòa, Ninh Thuận, Quảng Nam, Bình Định, Bắc Ninh, Phú Yên, Quảng Trị, Hưng Yên, Thanh Hóa, Đắk Nông, Thái Bình, Quảng Bình, Tuyên Quang, Bắc Kạn, Hòa Bình |
| Vào Cụm 2 từ ngoài vùng dày | 5 | Đồng Nai, Lâm Đồng, Bình Phước, Lạng Sơn, Thừa Thiên Huế |
| Rời Cụm 2 về phía điểm cao | 5 | Cà Mau, An Giang, Bà Rịa - Vũng Tàu, Bình Thuận, Hà Tĩnh |
| Ngoài vùng dày ở cả hai năm (−1) | 4 | Tây Ninh, Sóc Trăng, Hà Nội, Cần Thơ |
| Thiếu dữ liệu 2023 | 2 | Quảng Ninh, Bình Dương |
| Rời Cụm 2; 6.1 dưới mốc rà soát | 2 | Gia Lai, Long An |
| Thiếu dữ liệu 2024 | 2 | Vĩnh Phúc, Tiền Giang |

## 3. Kịch bản ngoài vùng năm 2024 (Top 10 `outside_scenario_share`)

Trong hồi kiểm 2023→2024, gán nhãn từ dự báo điểm phát hiện 0/11 tỉnh ngoài vùng dày trong 59 tỉnh đối chiếu được. Tỉ lệ kịch bản dùng phần dư lịch sử xếp hạng thăm dò các trường hợp ngoài vùng dày (AUC năm 2024 bằng `0.816`). Kết quả đi kèm kỳ hồi kiểm 2024 và chưa có hiệu chỉnh xác suất hay kiểm chứng tiền cứu.

| Hạng | Tỉnh | Nhóm 2024 | 4.2 | 6.1 | Tỉ lệ kịch bản ngoài vùng (%) |
|---:|---|---|---:|---:|---:|
| 1 | Sóc Trăng | Ngoài vùng dày phía điểm cao | 2.252 | 2.048 | 71.4% |
| 2 | Tây Ninh | Ngoài vùng dày phía điểm cao | 2.285 | 1.924 | 60.4% |
| 3 | Bạc Liêu | Trong vùng dày (Cụm 2) | 2.155 | 1.927 | 47.5% |
| 4 | Thừa Thiên Huế | Trong vùng dày (Cụm 2) | 2.149 | 2.118 | 46.2% |
| 5 | Đồng Nai | Trong vùng dày (Cụm 2) | 2.009 | 1.764 | 42.6% |
| 6 | Cà Mau | Ngoài vùng dày phía điểm cao | 2.178 | 1.888 | 42.6% |
| 7 | Hà Nội | Ngoài vùng dày, 6.1 thấp | 1.931 | 1.686 | 40.7% |
| 8 | An Giang | Ngoài vùng dày phía điểm cao | 2.159 | 1.911 | 39.8% |
| 9 | Đồng Tháp | Trong vùng dày (Cụm 2) | 2.036 | 1.940 | 38.7% |
| 10 | Hà Tĩnh | Ngoài vùng dày phía điểm cao | 2.050 | 2.191 | 37.6% |

## 4. Đối chiếu bối cảnh kinh tế–xã hội

Nhóm 8 tỉnh phía điểm cao có trung vị 4.2 bằng 2.2353 và trung vị GRDP/người 2024 bằng 87.38 triệu đồng. Nhóm 5 tỉnh ngoài vùng dày có 6.1 thấp có trung vị 6.1 bằng 1.7875 và trung vị GRDP/người bằng 104.26 triệu đồng. Trung vị GRDP/người ở Cụm 2 bằng 80.97 triệu đồng. Các so sánh này mô tả sự khác biệt giữa các nhóm trong mẫu năm 2024.

Xem [CSV chi tiết 63 tỉnh](stakeholder_province_summary_2024.csv) và [hình phân bố điểm PAPI](figs/stakeholder_quadrants_2024.png).
