# Báo cáo, Hồ sơ kỹ thuật & Ôn tập Vấn đáp (`reports/`)

## Báo cáo & Tài liệu kỹ thuật (thư mục gốc `reports/`)

| Tệp | Vai trò |
|---|---|
| `Nhom15_BaoCao_STING_PAPI.docx` | Báo cáo đồ án thống nhất (gộp giữa kỳ, cuối kỳ & thống kê bàn giao 63 tỉnh), có mục lục và danh mục hình, bảng tự động. Mục 4.5 trình bày quy trình thí nghiệm và các loại đánh giá; mục 5.9 trình bày đánh giá sau phân cụm (chỉ số trong: WCSS, Silhouette, Davies–Bouldin, Calinski–Harabasz; chỉ số ngoài: Rand index đếm theo cặp, ARI, NMI so với phân hoạch STING đóng băng); mục 6.8 trình bày ablation từng thành phần của STING; mục 6.9 trình bày hiệu năng tính toán và truy vấn vùng. Báo cáo có 21 hình, 13 bảng và 18 tài liệu tham khảo, trong đó [15]–[18] bổ sung cho phần đánh giá |
| [Thống kê kết quả phân cụm STING–PAPI năm 2024](thong-ke-63-tinh-2024.md) | Trung vị hai điểm, tỷ lệ dưới mốc 6.1, dịch chuyển nhãn và giới hạn hồi kiểm |
| [Hướng dẫn sử dụng dashboard & phiếu tỉnh](huong-dan-dashboard-papi.md) | Cách cài đặt, lọc 63 tỉnh, đọc nhãn hiển thị, xuất CSV và in HTML Phiếu rà soát tỉnh |
| [Ứng dụng và phát triển STING–PAPI](ung-dung-va-phat-trien-sting-papi.md) | Hồi kiểm ba cách chọn ca, độ ổn định theo năm và quy trình thẩm định độc lập |
| [Thẩm định độc lập danh sách rà soát PAPI](quy-trinh-tham-dinh-danh-sach-papi.md) | Hướng dẫn mù đôi hai chuyên viên chấm phiếu ca rà soát 6.1 từ bằng chứng địa phương |
| `course_requirements.md` | Đối chiếu yêu cầu môn học, tiêu chí chấm, tài liệu bài giảng và các chỉ số dùng ở phần đánh giá sau phân cụm |
| `crosscheck_mendeley.md` | Bằng chứng đối chiếu 756 dòng giao PAPI–Mendeley (độ lệch 0.0) |
| `external_data_expansion.md` | Tổng hợp nguồn dữ liệu ngoại lai (PCI, GSO GRDP/dân số/nghèo/rác, ODM, WDI) |
| `model_deep_dive.md` | Phân tích chuyên sâu độ ổn định mô hình và kết quả đối chiếu |
| `panel_lock.md` | Bản ghi khóa SHA-256 của panel chuẩn `papi_panel_v1_LOCKED.csv` |
| `report_format_notes.md` | Thông số định dạng bìa, font, mục lục, bảng, phân trang và cách đối chiếu danh mục với chú thích trong thân bài cho `build_report.py` |
| `submission_checklist.md` | Checklist rà soát trước khi nộp bài và thuyết trình |
| `academic_audit_report.md` | Báo cáo kiểm toán học thuật & nhật ký khắc phục `28/28` lỗ hổng (`M1–M4`) |

## Ôn tập & Vấn đáp (`reports/on-tap/`)

- `qa_midterm.md` — 24 câu hỏi đáp đánh số cùng phần tổng hợp phản biện giữa kỳ (đã hoàn thành giữa kỳ và hợp nhất mạch vào bộ thống nhất).
- `qa_final.md` — 55 câu hỏi đáp đánh số cùng 4 câu trọng tâm dự báo (+ mở rộng dự báo, STING đa chiều, hồi quy chuyên sâu, suy luận bảng CR1/FDR/Moran's I và đánh giá sau phân cụm: câu 51–55).
- `qa_course_concepts.md` — 66 câu hỏi đáp về các phương pháp học máy, 6 câu chuyên sâu về nhãn nhiễu STING, mở rộng STING đa chiều (`QuantileSTING` / `Subspace CLIQUE`), suy luận bảng CR1/TWFE/FDR & 3 câu về đánh giá sau phân cụm, ablation và hiệu năng tính toán (câu 64–66).
- [Bản luyện thuyết trình ngoại tuyến](on-tap/Luyen_thuyet_trinh_STING_PAPI.html) — Trên GitHub, chọn **Download raw file** rồi mở tệp HTML trong trình duyệt để xem slide, bấm giờ và luyện trả lời.
- `presentation_script.md` — [Lời nói và chỉ hình theo 12 slide](on-tap/presentation_script.md) trong 15 phút, kèm [14 câu về STING gốc và cách nhóm triển khai](on-tap/presentation_script.md#hoi-dap-sting) để luyện 5 phút vấn đáp.
- `rehearsal_log.md`, `midterm_feedback.md`, `mock_defense_log.md` — Nhật ký luyện tập và ghi nhận góp ý.

Danh sách tệp gửi giảng viên và hướng dẫn chạy lại nằm trong [thư mục nộp bài](../submissions/).
