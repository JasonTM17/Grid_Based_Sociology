# Định dạng báo cáo cuối kỳ

Trang bìa theo mẫu giảng viên `Report-proj.pdf.docx` do người dùng gửi ngày
27/11/2026, SHA-256
`1d5ccf67b3a5abd3b9876b2367cb2671852a69dac72bb64fbe23d2957c9ec67d`.
Bìa giữ thứ tự trường, khoa, bộ môn, logo FIT HCM-UTE, sinh viên, đề tài, tên môn
và giảng viên hướng dẫn của mẫu. Dòng niên khóa ghi **KHÓA 2024–2028**, bên dưới
là nhóm, mã học phần và thời điểm báo cáo. Thông tin của Nhóm 15 thay cho các
vùng tô vàng trong mẫu.

Thân bài tiếp tục dùng thể thức đã áp dụng từ `Báo cáo cuối kì .docx` do người
dùng gửi ngày 18/11/2026, SHA-256
`c10f9b2c8dfe456283374a2b99ce402ebe877a9bd38ba4448b478f295ed28313`.
Bản Học máy giữ cấu trúc bảy chương nghiên cứu STING trên PAPI.

| Thành phần | Thể thức áp dụng |
|---|---|
| Bìa | Khung đen một nét 0,5 pt, cách mép trang 24 pt; logo FIT HCM-UTE từ mẫu, giữ tỷ lệ vuông; ba dòng đơn vị Tahoma 13 pt; sinh viên Times New Roman 14 pt; đề tài Tahoma 20 pt, dòng PAPI 16 pt; tên môn và giảng viên 14 pt; bỏ tô vàng của nội dung mẫu |
| Trang đầu | Nhóm thực hiện và tóm tắt cùng trang. Mục lục, danh mục chữ viết tắt, hình và bảng giữ các trường tự động |
| Khổ và lề | A4 11906 × 16838 twip; riêng bìa theo mẫu mới, trái 1699 twip (khoảng 3 cm), phải/trên/dưới 1138 twip (khoảng 2 cm); thân bài giữ lề trái 1417 twip (2,5 cm), phải/trên/dưới 1134 twip (2 cm) |
| Thân bài | Times New Roman 13 pt, giãn dòng 1,5, cách đoạn 2 pt, căn đều hai lề, dòng đầu thụt 1,27 cm. Các đoạn có tên hàm hoặc tên cột dài gây giãn chữ được căn trái |
| Mã nguồn | Khối mã dùng Consolas 10,5 pt, căn trái. Với dòng dài hơn 76 ký tự, dùng 9,5 pt và bỏ thụt lề cả khối để giữ nguyên câu lệnh |
| Tiêu đề | Trang đầu 20 pt, chương 16 pt, đề mục 14 pt, tiểu mục 12 pt; chữ đen |
| Bảng | Nền trắng, chữ và đường viền đen. Bảng nhỏ dùng 12 pt, bảng bốn cột dùng 11 pt, bảng từ năm cột dùng 10,5 pt. Hàng tiêu đề lặp khi bảng sang trang. Mỗi hàng dữ liệu nằm trọn trên một trang. Bảng thử nghiệm từng thành phần gộp dọc nhãn chung của các mức ngưỡng liên tiếp |
| Chú thích | Đậm nghiêng 12 pt, đặt dưới hình hoặc bảng; trường SEQ giữ số thứ tự có thể cập nhật |
| Mục lục và danh mục | Chữ 12 pt, liên kết nội bộ đến từng tiêu đề/chú thích, số trang có dấu chấm dẫn |
| Phân trang | Phần đầu dùng số La Mã. Chương 1 bắt đầu lại từ trang 1. Các chương sau và tài liệu tham khảo nối tiếp theo dung lượng trang, với tiêu đề đi cùng đoạn đầu. Giới hạn 50 trang tính cả bìa, mục lục và tài liệu tham khảo |

`scripts/deliverables/resources/report-cover.xml` lưu các đoạn bìa, khổ trang, lề và khung đã điền
thông tin. Định dạng được ghi trực tiếp để bìa không phụ thuộc vào các kiểu
chữ của thân bài. `scripts/deliverables/resources/report-cover-logo.png` là ảnh logo trích nguyên vẹn
từ mẫu giảng viên. Hai tệp này đủ để dựng lại bìa trong dự án.

## Dựng và cập nhật mục lục

Chạy từ thư mục gốc dự án:

```bash
python scripts/deliverables/build_report.py
python scripts/deliverables/update_report_fields.py
```

- Trên Windows, chế độ mặc định dùng Microsoft Word và `pywin32` để cập nhật
  TOC, danh mục hình/bảng, SEQ và phân trang.
- Trên Linux/macOS, chế độ mặc định dùng LibreOffice và PyMuPDF. Có thể chọn rõ
  bằng `--engine libreoffice`; nếu LibreOffice chưa có trên PATH, truyền
  `--soffice /duong/dan/soffice`.
- Nhánh LibreOffice xuất PDF tạm để đo trang, điền cache của các trường Word và
  lặp đến khi số trang ổn định. Các trường TOC/SEQ/PAGE và liên kết nội bộ vẫn
  còn trong DOCX để Word cập nhật tiếp. Quy trình không chạy macro trong tài
  liệu và không thay hồ sơ Office của người dùng.
- Chỉ ghi lại bản DOCX khi xác định được vị trí của mọi mục và phân trang hội tụ.
  Bản xuất PDF cùng tệp tạm phục vụ kiểm tra, không phải thành phần bài nộp.

PyMuPDF và `pywin32` theo nền tảng được khai báo trong [tệp thư viện phát triển](../scripts/requirements-dev.txt).
LibreOffice là ứng dụng hệ thống cài riêng khi dùng nhánh Linux/macOS.

## Kiểm tra bản nộp

Bộ đóng gói đối chiếu danh mục với chú thích trong thân bài. Báo cáo có bảy chương, 21 hình từ ba notebook và 14 bảng đánh số. Mục 2.3 đối chiếu cài đặt của nhóm với STING gốc. Mục 2.5–2.8 giải thích các khối mã dựng lưới, duyệt ô, gán nhãn và truy vấn. Mục 5.1 trình bày các ca kiểm chứng. Chương 3–4 trình bày tiền xử lý và cách chọn cặp 4.2–6.1. Chương 5 trình bày gán nhãn, thống kê theo nhóm, chuyển trạng thái và ví dụ Lạng Sơn. Chương 6 kiểm tra độ nhạy của lưới tham chiếu, kèm ablation từng thành phần và hiệu năng tính toán; chương 5 có mục đánh giá sau phân cụm. Bảng nhóm thực hiện và danh mục chữ viết tắt nằm ở phần đầu. Danh mục 18 tài liệu tham khảo đánh số theo thứ tự trích dẫn đầu tiên theo kiểu IEEE. URL và DOI mở trực tiếp. Ghi chú thuyết trình dùng cùng số nguồn với Word.
Chương 6 tóm tắt độ nhạy của lưới và các phép đối chiếu. Chương 7 ghi đường dẫn tái lập và hướng kiểm tra kết quả theo tỉnh.

Đối chiếu mục lục với trang nội dung sau mỗi lần thay đổi bố cục. Số trang có
thể thay đổi giữa các trình soạn thảo hoặc khi máy thiếu phông chữ; khi chỉnh
sửa tiếp bằng Word, cập nhật toàn bộ trường rồi kiểm tra lại trước khi in.
