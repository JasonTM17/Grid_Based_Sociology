# Yêu cầu môn học và hồ sơ nộp bài

_Cập nhật ngày 11/12/2026 · Nhóm 15._

## Tiêu chí chấm và nội dung môn học

### Tiêu chí chấm giữa kỳ

| Hạng mục | Điểm |
|---|---|
| Tiền xử lý (preprocessing) | 1.5 |
| Học model (model learning) | 2 |
| Đánh giá (evaluation) | 2 |
| Báo cáo (report) | 2.5 |
| Q&A | 2 |

_Liên hệ đồ án thống nhất:_ phần cơ chế thuật toán giữa kỳ (định nghĩa, lưới 3×3,
tiền xử lý, kết quả STING trên PAPI, bất biến z-score trên 869
quan sát và đối chứng lịch sử trên 808 quan sát, với silhouette cùng mẫu 631 điểm) đã được hợp nhất trực tiếp vào `slides/Nhom15_STING_PAPI.pptx` (slide 2–5)
và `notebooks/Nhom15_STING_PAPI.ipynb` (Phần 1–3; Phần 3.3–3.4 là phần đánh giá sau phân cụm và hiệu năng tính toán). Kiểm tra tiền xử lý tham chiếu bảng
`results/preprocessing_audit.md`.

### Tiêu chí chấm cuối kỳ

Các **hạng mục** (tên category) đọc được từ text trích PDF bài giảng:

- Tiền xử lý (preprocessing)
- Học model (model learning)
- Đánh giá & thảo luận (evaluation & discussion)
- Quy ước code + cảnh báo (coding conventions + warnings)
- Báo cáo (report)
- Thi vấn đáp (oral test)

Trang 10 của tài liệu `data/raw/course/bai-giang-nhap-mon-hoc-may.pdf` ghi điểm tiền xử lý **1.5**, học model **1**, đánh giá & thảo luận **2**, quy ước code + cảnh báo **1**, báo cáo **2.5** (nhóm, tổng 8); thi vấn đáp **2** (cá nhân). Chia theo Group/Individual nên phần Q&A mỗi thành viên phải tự trả lời được.

Bộ trình bày gồm 15 slide về cơ chế STING, tiền xử lý PAPI, thực nghiệm phân cụm và dự báo, mở rộng đa chiều và đối chiếu thống kê với nguồn ngoài. Slide 5 có hai dòng về đánh giá sau phân cụm, ablation và hiệu năng tính toán. Slide 13 tổng hợp 63 tỉnh. Slide 14 so trung vị 4.2, trung vị 6.1 và tỷ lệ dưới mốc y tế giữa hai nhóm trên 61 tỉnh đủ dữ liệu. Slide 15 tổng kết, nêu giới hạn và chuyển sang hỏi đáp.

_Liên hệ với hạng mục Đánh giá & thảo luận:_ Phần 3.3 của `notebooks/Nhom15_STING_PAPI.ipynb` và mục 5.9 báo cáo tính bốn chỉ số trong (WCSS, Silhouette, Davies–Bouldin, Calinski–Harabasz) và ba chỉ số ngoài (Rand index đếm theo cặp, ARI, NMI) của STING, K-Means k=2–5 và DBSCAN (ε = 0,2) trên cùng 808 quan sát 2011–2023. ARI và NMI đo mức khớp với phân hoạch STING đóng băng, không đo độ đúng. Phần 3.4 của notebook và mục 6.9 báo cáo đo hiệu năng tính toán của STING, K-Means, DBSCAN và thời gian trả lời truy vấn vùng theo số điểm. Mục 10 của `notebooks/Nhom15_STING_PAPI_MoRong.ipynb` và mục 6.8 báo cáo là ablation đổi từng thành phần của STING (ngưỡng ô dày, tầng lưới, quy tắc nối ô, bộ lọc ô cha–con). Mục 11 của notebook mở rộng và mục 4.5 báo cáo nêu quy trình thí nghiệm sáu bước và năm loại đánh giá. Kết quả đọc ở `results/cluster_evaluation.md`.

### Bài thực hành tiền xử lý dữ liệu

1. **Cleaning** — theo thứ tự: **dedup trước** → imputation → consistency → **outlier removal cuối cùng**
2. **Integration** — merge, xử lý xung đột, cardinality một-nhiều / nhiều-nhiều, tránh data leakage
3. **Transformation** — scaling và biến đổi thang

Nguyên tắc: **với mỗi giai đoạn: Test → Decide** (có bằng chứng trước khi chốt).

_Áp dụng trong repo:_ `scripts/data/preprocessing_audit.py` ghi bảng Test | Result | Decision | Evidence vào `results/preprocessing_audit.{md,csv}`; quyết định “cứng” nằm trong `scripts/data/build_panel.py`, `predict_demo.py`, `predict_supervised.py`, v.v.

Trang 17 của bài giảng về tiền xử lý yêu cầu bài nhóm chạy pipeline tiền xử lý, in kết quả và ghi lại các bước đã chọn. Bài thực hành `notebooks/Nhom15_TienXuLy_PAPI.ipynb` dựng panel từ 14 workbook gốc, đối chiếu panel 882 × 41 và chạy chuẩn hóa bằng thống kê của tập 2011–2023. Tệp này nằm trực tiếp ở cấp đầu của gói nộp thống nhất [Nhom15_STING_PAPI.zip](../submissions/Nhom15_STING_PAPI.zip).

### Mẫu bìa báo cáo của giảng viên

Bìa dùng mẫu `Report-proj.pdf.docx` được cung cấp ngày 27/11/2026, với khung đen một nét, ba dòng tên trường/khoa/bộ môn, logo, sinh viên, đề tài, tên môn, giảng viên hướng dẫn và niên khóa 2024–2028. Thông tin của Nhóm 15 thay cho các vùng tô vàng trong mẫu.

Thân báo cáo có bảy chương. Chương 2 giải thích các bước STING bằng hình, đoạn mã và ca kiểm chứng. Mục 4.5 nêu quy trình thí nghiệm sáu bước và năm loại đánh giá. Mục 5.3–5.4 đối chiếu kết quả gán nhãn, chuyển trạng thái và cách tính ô của Lạng Sơn. Mục 5.9 trình bày đánh giá sau phân cụm; mục 6.8 trình bày ablation từng thành phần của STING; mục 6.9 trình bày hiệu năng tính toán. Chương 6 tóm tắt độ nhạy của lưới và giới hạn diễn giải. Báo cáo có 17 hình, 11 bảng và 18 tài liệu tham khảo, trong đó [15]–[18] bổ sung cho phần đánh giá sau phân cụm. [Ghi chú định dạng](report_format_notes.md) lưu thông số bìa và cách dựng lại tài liệu.

## Hồ sơ theo yêu cầu môn học

| Mốc | Yêu cầu đề | Tệp bàn giao | Trạng thái |
|---|---|---|---|
| Đồ án thống nhất (giữa kỳ, cuối kỳ và báo cáo kết quả) | Báo cáo DOCX tiếng Việt, slide PPTX, notebook thực thi sạch (Jupyter), dataset vượt mốc 500 dòng và 10 cột, kiểm chứng và thống kê trên 63 tỉnh | Báo cáo Word, 15 slide và ba notebook phân tích chính, phân tích mở rộng và tiền xử lý trong [gói thống nhất](../submissions/Nhom15_STING_PAPI.zip) | Hoàn thiện, đồng bộ 1-1 (`submissions/Nhom15_STING_PAPI/`). [Kết quả chạy lại](../submissions/verification.json) |

## Thông tin đã chốt và mục cần xác nhận

- [x] **Định dạng `.docx`** theo mẫu đã chọn (`reports/report_format_notes.md`). Báo cáo gồm **7 chương**, với thống kê và nhận xét 63 tỉnh ở mục 5.3–5.4 và đề xuất kiểm chứng ở Chương 7.
- [x] **Đánh giá sau phân cụm** — `scripts/analysis/cluster_evaluation.py` tạo `results/cluster_evaluation_metrics.csv`, `results/cluster_silhouette_by_cluster.csv`, `results/cluster_label_crosstab.csv`, `results/sting_ablation.csv`, `results/sting_efficiency.csv`, `results/sting_query_benchmark.csv`, `results/cluster_evaluation.md` và `results/figs/cluster_evaluation.png`; `scripts/analysis/sting_grid_anatomy.py` tạo `results/sting_grid_anatomy.csv` (thống kê ô và tầng lưới, độ tin cậy truy vấn từ trên xuống, bậc tăng trưởng); trình bày ở Phần 3.3–3.4 notebook chính, Mục 10–12 notebook mở rộng, mục 4.5, 5.9, 6.8, 6.9 báo cáo, slide 5 và năm sheet `Đánh giá phân cụm`, `Silhouette từng cụm`, `Ablation STING`, `Hiệu năng STING`, `Truy vấn vùng STING` trong `results/KetQua_STING_PAPI.xlsx` (35 sheet).
- [x] **Số slide.** 15 slide thống nhất (`slides/Nhom15_STING_PAPI.pptx`). Slide 13 trình bày cơ cấu 63 tỉnh và slide 14 diễn giải điểm 6.1 của 61 tỉnh đủ dữ liệu.
- [x] **Nhóm: 2 người** — Nguyễn Tiến Sơn (24110054), Trần Thị Ngọc Quyên (24110051).
- [x] **Phản hồi giữa kỳ đã xử lý** — đã trình bày giữa kỳ và bổ sung thống kê, nhận xét từ kết quả phân cụm (`scripts/analysis/stakeholder_summary.py`).
- [x] **Trọng số cuối kỳ** — bài giảng nhập môn học máy, trang 10 ghi 8 điểm nhóm và 2 điểm vấn đáp cá nhân.
- [ ] **Hạn và cổng nộp cuối kỳ chính thức** — theo thông báo của giảng viên trên LMS.
- [ ] **Phân công vấn đáp cuối kỳ** — nhóm rà soát trước buổi vấn đáp bằng `reports/on-tap/qa_final.md`.

## Định dạng gói nộp thống nhất

Trong kho dự án, gói nộp duy nhất được sinh bằng
`python scripts/deliverables/build_submission_packages.py`
vào `submissions/Nhom15_STING_PAPI.zip` (kèm thư mục giải nén sẵn `submissions/Nhom15_STING_PAPI/`) và kiểm tra bằng `python scripts/deliverables/build_submission_packages.py --verify`.

- Thành phần trọng tâm gồm báo cáo Word, slide và [ba notebook](../notebooks/) cho phân tích chính, phân tích mở rộng và tiền xử lý.
- Mã nguồn, dữ liệu, model và kết quả đi kèm: `src/`, `data/`, `scripts/`, `models/`, `results/`, `reports/`.

`submissions/Nhom15_STING_PAPI/HUONG_DAN.txt` chỉ cách chạy lại các notebook và phân tích. `submissions/Nhom15_STING_PAPI/results/MANIFEST.json` (bên trong gói ZIP) liệt kê tệp kèm theo và mã SHA-256. [Kịch bản thuyết trình 15 slide](on-tap/presentation_script.md)

## Liêm chính học thuật

- Trích dẫn: PAPI (CECODES/VFF-CRT/RTA/UNDP); Mendeley CC BY 4.0 (DOI 10.17632/wbk42j9wc8.1);
  GeoJSON (Open Development Vietnam, CC-BY-SA 4.0) — bằng chứng trong các `PROVENANCE.md`.
- Khai báo công cụ hỗ trợ theo quy định môn; mọi thành viên giải thích được phần mình đã làm.


## Nội dung tham khảo về phân cụm

Trong bài giảng về phân cụm, phương pháp grid-based được liệt kê ở tr.8; đánh giá
unsupervised bằng goodness of fit/WCSS/elbow ở tr.25–31; HC/linkage/dendrogram
ở tr.32–47. Tr.48 ghi rõ bài tập **cá nhân** trên dữ liệu tổng hợp hai cột,
KMeans + HC + dendrogram. Không có yêu cầu mới trong PDF này buộc đồ án nhóm
Topic 6 đổi thuật toán hoặc bổ sung dataset thật. Quy mô PAPI 882×41 vẫn đủ
ngưỡng hiện có. Xem Q&A 39–45 trong `reports/on-tap/qa_course_concepts.md`.

Quy trình chính gom các ô dày liên thông ở mức lưới được chọn. Notebook minh
họa thêm `query_top_down`, phép truy vấn theo mô hình phân phối chuẩn từng
chiều. Hai thao tác trả về kết quả khác nhau. Phân cụm trả về nhãn điểm,
còn truy vấn trả về thống kê của các ô nằm trọn trong vùng yêu cầu.

## Chỉ số dùng ở phần đánh giá sau phân cụm

Phần bổ sung của đồ án dùng sáu chỉ số, mỗi chỉ số lấy từ bài báo gốc:
Silhouette (Rousseeuw, 1987), Rand index (Rand, 1971), ARI (Hubert & Arabie,
1985), Davies–Bouldin (Davies & Bouldin, 1979), Calinski–Harabasz (Caliński &
Harabasz, 1974) và NMI (Vinh, Epps & Bailey, 2010). Trong báo cáo, đây là các
tài liệu tham khảo [5], [6] và [15]–[18]. WCSS và elbow đã có từ trước; bốn
chỉ số trong tính trên các điểm đã vào cụm, còn ARI và NMI so với phân hoạch
STING đóng băng nên chỉ đo mức khớp, không đo độ đúng. Quy cách tính nằm ở
`scripts/common/cluster_evaluation.py` (Silhouette từng điểm, đếm cặp, RI kỳ
vọng, ARI, đồng hồ bấm giờ) và `scripts/analysis/cluster_evaluation.py` (WCSS
tính từ tâm cụm, Davies–Bouldin, Calinski–Harabasz và NMI gọi từ scikit-learn,
ablation, các phép đo hiệu năng). Câu hỏi ôn tập liên quan: 51–55
trong `reports/on-tap/qa_final.md` và 64–66 trong
`reports/on-tap/qa_course_concepts.md`.
