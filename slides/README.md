# Slide bảo vệ STING trên dữ liệu PAPI

[Nhom15_STING_PAPI.pptx](Nhom15_STING_PAPI.pptx) gồm 15 trang khổ 16:9, có ghi chú
thuyết trình và nguồn cho từng trang. Văn bản, bảng và biểu đồ chính là đối tượng
PowerPoint có thể chỉnh sửa. Nội dung dự kiến trình bày trong 15 phút, thêm 5 phút
hỏi đáp. Xem [kịch bản theo từng slide](../reports/on-tap/presentation_script.md).

## Nội dung

| Slide | Chủ đề |
|---:|---|
| 1 | Đề tài, câu hỏi phân tích, mục tiêu và nhóm thực hiện |
| 2 | Hai chỉ tiêu PAPI, 882 × 41, tiền xử lý 6 bước, kiểm toán thang đo & độ nhạy B/C vs A |
| 3 | Cơ chế gom ô dày STING, ví dụ 3 × 3 và kiểm chứng 240 điểm giả lập |
| 4 | Phân bố cụm trên 808 quan sát lịch sử và giới hạn cụm lớn chiếm ưu thế |
| 5 | Đối chứng STING, K-means, DBSCAN trên cùng mẫu và bất biến z-score; hai dòng đánh giá sau phân cụm (Silhouette, ARI/NMI so với STING), ablation và hiệu năng tính toán |
| 6 | Đồ thị quan sát 2024 cùng bảng mô tả đủ 63 tỉnh |
| 7 | Dịch chuyển trên 59 tỉnh và phép tính chỉ số ô của Lạng Sơn |
| 8 | Ridge phát hiện 0/11 tỉnh ngoài vùng dày, AUC kịch bản 0,816 và phân loại C3/C1 |
| 9 | Hồi quy 17 cấu hình 6.1 (AR(1), Δ6.1, Panel FE), VIF, Wilcoxon, Conformal 90% & E3 |
| 10 | Độ bền số chiều: điểm nghẽn lưới đều (16^d, 0/28 cặp) → QuantileSTING & Subspace CLIQUE |
| 11 | Đối chiếu PCI, GRDP, ODM và nghèo. Phân biệt CR1 nhị phân với Wald bốn nhóm |
| 12 | Suy luận bảng FWL + CR1/TWFE, Wild Bootstrap, FDR 383 không gian con & Moran's I |
| 13 | Số lượng, tỷ lệ và nhận xét về bốn nhóm mô tả năm 2024 trên 63 tỉnh |
| 14 | Phân vị điểm 6.1 và tỷ lệ dưới mốc rà soát theo nhóm. Cụm 2 có 7/48 tỉnh, nhóm ngoài vùng dày có 5/13 tỉnh dưới mốc |
| 15 | Kết luận 4 trụ cột, giới hạn phương pháp luận, bước tiếp theo và hỏi đáp |

Bản 15 trang giữ nguyên 2 biểu đồ PowerPoint nhúng workbook dữ liệu (Slide 4 & Slide 6)
và mở rộng phần học thuật (hồi quy 17 cấu hình, Conformal 90%, QuantileSTING/CLIQUE,
suy luận bảng CR1/TWFE/Holm/FDR, Moran's I) cùng phần thống kê theo nhóm tỉnh thành các slide
trực quan kèm các biểu đồ PNG chẩn đoán. Toàn bộ bảng dữ liệu đều là đối tượng PowerPoint có
thể chỉnh sửa; chi tiết tham số và đường dẫn kiểm chứng nằm trong ghi chú từng trang.

Slide 5 có thêm hai dòng dưới bảng đối chứng. Dòng thứ nhất ghi Silhouette của STING,
K-means k = 2 và DBSCAN tính trên số điểm mỗi thuật toán tự gán vào cụm (0,361; 0,445;
0,218) và ARI/NMI so với phân hoạch STING (K-means k = 2: 0,166/0,122; DBSCAN:
0,647/0,457). Các số này khác cột Silh./631 ở trên vì cột đó tính trên cùng tập giao 631
điểm. Dòng thứ hai ghi kết quả ablation của STING (hạ ngưỡng ô dày còn 3 điểm: 50/61 tỉnh
vào cụm; dùng tầng 1: 61/61; cấu hình đầy đủ: 48/61) và thuật toán nào nhanh nhất ở mỗi
cỡ mẫu; thời gian đo trên một máy của nhóm. Ghi chú của trang 5 giải thích cách đọc và dẫn
nguồn. Hai dòng này lấy số liệu từ `results/cluster_evaluation_metrics.csv`,
`results/cluster_label_crosstab.csv`, `results/sting_ablation.csv` và
`results/sting_efficiency.csv`; như mọi số liệu khác của bộ slide, chúng nằm trong bản đối
chiếu dữ liệu mà `build_slides.py` kiểm tra trước khi xuất PPTX.

## Tái tạo bản đã chốt

Từ thư mục gốc repo, với các thư viện Python trong `requirements.txt`:

```bash
python scripts/deliverables/build_slides.py
python scripts/deliverables/build_submission_packages.py
```

Lệnh đầu tính lại dữ liệu dùng cho slide rồi đối chiếu với bản đã duyệt trong
`scripts/deliverables/resources/sting_papi_slides_evidence.json`. Nếu dữ liệu và nguồn bố cục còn khớp,
lệnh xuất bản PPTX từ mẫu đã kiểm tra. Cách này không cần Node hay phần mềm Office
để tái tạo đúng bản đã chốt. Đây là đường tái tạo một phiên bản đã duyệt, không
tự thiết kế lại slide khi đổi dữ liệu.

Nếu nguồn dữ liệu, cấu hình hoặc mã bố cục thay đổi, lệnh dừng với thông báo cụ thể
để tránh xuất slide chứa số liệu cũ. Có thể chỉ xuất dữ liệu để đối chiếu:

```bash
python scripts/deliverables/build_slides.py --data-only evidence.json
```

## Thay đổi nội dung hoặc bố cục

Người trình bày có thể sửa trực tiếp PPTX bằng PowerPoint, chạy tác giả 15 trang
`scripts/deliverables/slides_author.py` hoặc đồng bộ nguồn JS tại
`scripts/deliverables/build_slides.mjs` (dùng `@oai/artifact-tool` khi có runtime hỗ trợ).
Thư viện `@oai/artifact-tool` không nằm trong `requirements.txt` và không cần thiết để
mở hoặc tái tạo snapshot bài nộp qua Python (`build_slides.py`).

```bash
python scripts/deliverables/build_slides.py --engine artifact --render-dir slide-previews
```

Nhánh này tự nhúng hai workbook Excel vào biểu đồ và đối chiếu từng giá trị với
dữ liệu hiển thị trước khi ghi tệp đích. Các bảng, biểu đồ và dữ liệu biểu đồ vẫn
có thể chỉnh sửa trong PowerPoint; không cần bước đóng gói workbook riêng.

Kiểm tra toàn bộ 15 trang, số liệu, chú thích và ghi chú sau khi dựng. Khi bản mới
đã được duyệt, lưu mẫu và đồng bộ lại gói nộp:

```bash
python scripts/deliverables/slides_portable.py --freeze slides/Nhom15_STING_PAPI.pptx
python scripts/deliverables/build_submission_packages.py
python scripts/deliverables/build_submission_packages.py --verify
```

`--freeze` ghi nhận một phiên bản mới, không tự đánh giá chất lượng hình thức.
Không dùng lệnh đó để bỏ qua bước kiểm tra dữ liệu hoặc bố cục.
