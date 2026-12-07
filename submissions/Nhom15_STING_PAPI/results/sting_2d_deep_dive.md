# Phân tích chuyên sâu không gian 2 chiều STING (4.2 × 6.1 · PAPI 2011–2024)

Tái lập bằng `scripts/analysis/sting_2d_deep_dive.py`. Xem hình `results/figs/sting_2d_deep_dive.png`. Scaler, lưới và hồi quy chỉ dùng dữ liệu đến 2023. Phần dư ngoài fold dùng để hiệu chuẩn có năm gốc 2017–2022 và năm đích 2018–2023.

## 1. Độ nhạy dịch pha gốc lưới 16×16 (`grid_shift_2d`)

- **Pha gốc `(0.00, 0.00)`:** tái lập tuyệt đối cấu hình đóng băng (`k = 3`, nhiễu train `19.6%`, ARI = `1.0000`, phủ holdout 2024 = `78.7%`).
- **15 pha dịch.** Mỗi trục dịch 0, 1/4, 1/2 hoặc 3/4 bề rộng ô, tạo 16 tổ hợp tính cả pha gốc. Trên 15 pha dịch, ARI trung bình là **`0.6565`** (nhỏ nhất `0.6010`), độ phủ 2024 trung bình là **`75.2%`** và đồng thuận trong/ngoài vùng dày năm 2024 thấp nhất là **`88.5%`**. Phạm vi `ARI=[0.6010, 0.7663]; k=[2..4]; cov24=[0.672, 0.803]; noise=[0.171, 0.214]`.
- Cấu trúc một vùng lõi lớn và các ô thưa vẫn xuất hiện trong các pha đã thử. Số cụm và nhãn cụ thể thay đổi theo vị trí vạch chia.

## 2. Liên thông 4 hướng vs 8 hướng trên `min_count ∈ {3..8}`

- Tại chuẩn `mc = 5`: kề 4 hướng cho `k = 3` (nhiễu `19.6%`, phủ 2024 `78.7%`); nới sang kề 8 hướng cho `k = 1` (`ARI với conn=1` = **`0.9087`**, giữ nguyên 100% số lượng ô dày và tỷ lệ phủ 2024).

## 3. Hồi quy chuyên sâu biến `sd_4_2` (13 cấu hình) & Joint 2D Conformal 90%

| Cấu hình dự báo `sd_4_2` | CV R² | Holdout MAE | Holdout RMSE | Holdout R² | p CR1 (63 tỉnh) |
|---|---:|---:|---:|---:|---:|
| Carry-Forward (sd_4_2 năm t) | -0.6349 | 0.0763 | 0.0953 | -0.044 | — |
| AR(1) OLS (chỉ dùng sd_4_2) | -0.3527 | 0.0747 | 0.0962 | -0.064 | 0.12768 |
| OLS Linear (8 đặc trưng) | -0.2501 | 0.0736 | 0.0971 | -0.086 | 0.00542 |
| Ridge (alpha=0.1) | -0.2501 | 0.0736 | 0.0972 | -0.087 | 0.00545 |
| Ridge (alpha=1.0, chính thức 2D) | -0.2506 | 0.0736 | 0.0972 | -0.088 | 0.00570 |
| Ridge (alpha=10.0) | -0.2547 | 0.0741 | 0.0977 | -0.099 | 0.00864 |
| Lasso (alpha=0.005) | -0.2612 | 0.0782 | 0.1013 | -0.181 | 0.01537 |
| ElasticNet (alpha=0.005, l1=0.2) | -0.2512 | 0.0746 | 0.0982 | -0.111 | 0.00702 |
| Sai phân Δ4.2 (Ridge alpha=50) | -0.2299 | 0.0710 | 0.0942 | -0.021 | 0.00015 |
| Panel FE (63 tỉnh, Ridge + OHE) | -0.5575 | 0.0833 | 0.1026 | -0.212 | 0.46540 |
| Random Forest (max_depth=6) | -0.2905 | 0.0707 | 0.0923 | 0.019 | 0.07077 |
| HistGradientBoosting (max_depth=3) | -0.3589 | 0.0697 | 0.0900 | 0.067 | 0.12710 |
| Ablation Ridge (7F, bỏ sd_4_2) | -0.4026 | 0.0856 | 0.1095 | -0.380 | 0.66137 |

| Vùng Joint 2D Conformal (mục tiêu 90%) | Phủ 2024 (n=59) | Diện tích 2D | Tỷ lệ DT vs Bonferroni | Bán kính (4.2, 6.1) |
|---|---:|---:|---:|---|
| Marginal Box (90%/trục, không bảo đảm 2D) | 93.2% | 0.1133 | 0.736× | (±0.2043, ±0.1387) |
| Bonferroni Box (95%/trục -> >=90% đồng thời) | 96.6% | 0.1539 | 1.000× | (±0.2314, ±0.1663) |
| L-inf Standardized Box (đối xứng 2D) | 96.6% | 0.1549 | 1.006× | (±0.2312, ±0.1676) |
| Mahalanobis Ellipse 90% (khai thác tương quan 2D) | 98.3% | 0.1178 | 0.765× | (±0.2428, ±0.1760) |

## 4. Quỹ đạo 63 tỉnh giai đoạn 2011–2024 trên mặt phẳng 2D (`results/sting_2d_trajectories_63.csv`)

Cột `group_2024` ghép theo mã tỉnh từ bảng thống kê năm 2024 và dùng tên nhóm mô tả như trong báo cáo. Góc phần tư dựa trên hiệu điểm trung bình cuối kỳ trừ đầu kỳ.

| Góc phần tư dịch chuyển (2011–13 → 2022–24) | Số tỉnh | Ngoài vùng 2024 | TB Δ4.2 | TB Δ6.1 | TB quãng đường 2D | Tỉnh tiêu biểu |
|---|---:|---:|---:|---:|---:|---|
| Cải thiện kép (+,+) | 53 | 11 | +0.2840 | +0.1593 | 1.9540 | Quảng Ninh, Bắc Ninh, Hải Phòng |
| Tăng 4.2 / giảm 6.1 (+,−) | 8 | 1 | +0.1654 | -0.0725 | 2.0639 | Lai Châu, Lào Cai, Trà Vinh |
| Suy giảm kép (−,−) | 1 | 1 | -0.0568 | -0.0518 | 2.0838 | Long An |
| Giảm 4.2 / tăng 6.1 (−,+) | 1 | 0 | -0.0690 | +0.0173 | 1.7771 | Tiền Giang |
