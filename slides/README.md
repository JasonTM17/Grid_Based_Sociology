# Phân cụm STING và thống kê PAPI

[Bản PowerPoint cuối kỳ](Nhom15_STING_PAPI.pptx) gồm 12 trang khổ 16:9. Hai biểu đồ ở trang 4 và 6 có dữ liệu Excel nhúng. Có thể chỉnh các bảng và thanh biểu diễn số lần vào vùng dày ngay trong PowerPoint.

## Nội dung

| Trang | Trọng tâm |
|---|---|
| 1–3 | Câu hỏi nghiên cứu, hai chỉ tiêu PAPI và thứ tự DFS khi nối các ô dày |
| 4–5 | Phân bố 808 quan sát lịch sử và so sánh thuật toán trên mẫu chung |
| 6–7 | 63 tỉnh năm 2024, ma trận chuyển trạng thái và phép tính ô của Lạng Sơn |
| 8 | Thay đổi điểm của 59 tỉnh đủ dữ liệu hai năm |
| 9–10 | Hai cặp ô chéo, sai số đếm trên 200 vùng truy vấn, dịch lưới 16 vị trí và bỏ lịch sử từng tỉnh |
| 11–12 | Trung vị, khoảng tứ phân vị, mốc y tế và kết luận |

[Kịch bản 15 phút](../reports/on-tap/presentation_script.md) đi theo thứ tự trên. Ghi chú trang 8 và 10 dành cho câu hỏi về dự báo, hồi quy, PCI và kiểm định thống kê.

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

Người trình bày có thể sửa trực tiếp PPTX bằng PowerPoint, chạy tác giả 12 trang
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

Kiểm tra toàn bộ 12 trang, số liệu, chú thích và ghi chú sau khi dựng. Khi bản mới
đã được duyệt, lưu mẫu và đồng bộ lại gói nộp:

```bash
python scripts/deliverables/slides_portable.py --freeze slides/Nhom15_STING_PAPI.pptx
python scripts/deliverables/build_submission_packages.py
python scripts/deliverables/build_submission_packages.py --verify
```

`--freeze` ghi nhận một phiên bản mới, không tự đánh giá chất lượng hình thức.
Không dùng lệnh đó để bỏ qua bước kiểm tra dữ liệu hoặc bố cục.
