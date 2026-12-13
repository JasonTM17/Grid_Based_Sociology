# Ứng dụng thuật toán phân cụm dựa trên lưới STING để phân tích đặc điểm và sự biến động của các chỉ số quản trị, hành chính công tại 63 tỉnh, thành phố Việt Nam dựa trên dữ liệu PAPI giai đoạn 2011–2024

*Application of STING grid-based clustering to analyze governance and public administration performance patterns and temporal changes across 63 Vietnamese provinces using PAPI data (2011–2024)*

Đồ án môn Học máy — Nhóm 15.

[![CI](https://github.com/JasonTM17/Grid_Based_Sociology/actions/workflows/ci.yml/badge.svg)](https://github.com/JasonTM17/Grid_Based_Sociology/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Nhóm 15 · Môn Học máy · Chủ đề 6 — Grid-based clustering · Sociology / History

Luồng chính của cài đặt dựa trên STING gồm ba bước. `fit()` dựng lưới nhiều mức và đếm điểm theo ô.
`cluster()` giữ các ô đủ điểm ở mức được chọn, rồi dùng DFS nối các ô dày chung cạnh.
`predict()` tra ô và nhãn trên lưới đã học. Trong cấu hình PAPI, hai trục là chỉ tiêu 4.2
và 6.1, lưới có 16 × 16 ô và ngưỡng là 5 quan sát mỗi ô. Chương 2 của báo cáo giải thích mã dựng lưới,
chọn ô dày, nối ô, gán nhãn và truy vấn, đồng thời đối chiếu với STING gốc.
Mục 5.1 trình bày các ca kiểm chứng. Mục 5.9, 6.8 và 6.9 trình bày đánh giá sau phân cụm,
việc thay từng thành phần của STING và hiệu năng tính toán.
[Báo cáo Word](submissions/Nhom15_STING_PAPI/Nhom15_BaoCao_STING_PAPI.docx)
Tham khảo: [STING — Wang, Yang & Muntz (VLDB 1997)](https://www.vldb.org/conf/1997/P186.PDF) · [CLIQUE — Agrawal et al. (SIGMOD 1998)](https://doi.org/10.1145/276304.276314).

## Phân cụm STING và độ nhạy theo tỉnh

Để theo dõi cách STING tạo cụm, xem Hình 1.2 trong notebook chính. Hình này ghi thứ tự DFS trên lưới 3 × 3. Trong notebook mở rộng, Hình 9.1 chỉ ra hai cặp ô chạm góc làm ba cụm nhập thành một. Hình 12.1 đối chiếu hai cách đếm với phép quét từng điểm trên 200 hộp có dữ liệu. Khi ước lượng thêm phần ô bị cắt, sai số tuyệt đối trung bình giảm từ 39,145 xuống 2,700 điểm mỗi hộp, nhưng có 71 hộp bị đếm thừa.

Trong [phân tích STING trên PAPI](notebooks/Nhom15_STING_PAPI.ipynb#cum-papi), **4/7 tỉnh rời Cụm 2 từ 2023 sang 2024 vẫn tăng cả hai điểm 4.2 và 6.1**. Vì vậy, cần xem điểm gốc khi diễn giải [dịch chuyển giữa các nhóm](notebooks/Nhom15_STING_PAPI.ipynb#dich-chuyen).

[Mục 9 của notebook mở rộng](notebooks/Nhom15_STING_PAPI_MoRong.ipynb#kiem-tra-tinh) kiểm tra 61 tỉnh đủ điểm năm 2024. Qua 16 vị trí lưới, **41 tỉnh luôn trong vùng dày, 8 luôn ngoài và 12 đổi trạng thái**. Khi lần lượt bỏ lịch sử của từng tỉnh, giữ cấu hình và tính lại tham số chuẩn hóa cùng lưới từ các tỉnh còn lại đến hết 2023, **60/61 tỉnh** giữ trạng thái. Chỉ Đồng Nai chuyển từ trong ra ngoài vùng dày.

Trong [CSV của 63 tỉnh](results/sting_stability_2024.csv), các cột `phase_*` và `inside_without_history` dùng `1` cho trong vùng dày, `0` cho ngoài vùng dày và để trống khi thiếu điểm. Số lần vào vùng dày phản ánh độ nhạy với các vị trí lưới đã thử, không dùng để ước lượng xác suất dự báo.

### Năm tỉnh nằm sát ngưỡng mật độ

[Kiểm tra độc lập](tests/test_sting_reference_grid.py) dùng `numpy.histogram2d` trên 808 cặp điểm gốc đến hết 2023 và `scipy.ndimage.label` để nối ô chung cạnh. Phép kiểm đối chiếu từng ô và tập ô của từng cụm với STING sau chuẩn hóa. Sau đó, 61 tỉnh đủ điểm năm 2024 được tra trên cùng lưới 16 × 16.

| Số quan sát lịch sử tối thiểu mỗi ô | Ô dày | Cụm lịch sử | Tỉnh trong vùng dày năm 2024 |
|---:|---:|---:|---:|
| 4 | 67 | 4 | 48/61 |
| **5 (đã chọn)** | **56** | **3** | **48/61** |
| 6 | 47 | 2 | 43/61 |

Hai ô (13, 10) và (11, 6) đều có đúng 5 quan sát lịch sử. Khi tăng ngưỡng lên 6, Hà Giang, Phú Thọ, Bạc Liêu ở ô thứ nhất và Đồng Nai, TP. Hồ Chí Minh ở ô thứ hai chuyển ra ngoài vùng dày dù điểm giữ nguyên. Khi giảm xuống 4, số cụm lịch sử thay đổi nhưng cả 61 tỉnh giữ trạng thái trong hoặc ngoài. Đây là phép kiểm độ nhạy với `min_count`. Hệ số k của mốc y tế 6.1 ở mục 5.3 được áp dụng sau khi phân cụm. Hai tỉnh thiếu điểm được tách riêng trong cả hai phép kiểm.

### Kiểm tra dữ liệu trước khi chạy STING

[Bảng số tỉnh đủ điểm theo năm](data/processed/papi_sting_coverage.csv) ghi số tỉnh có đủ cặp 4.2 và 6.1, số tỉnh thiếu từng chỉ tiêu và tên tỉnh bị loại khỏi phân cụm. Trong 882 dòng tỉnh–năm, 9 dòng thiếu cả hai điểm, 4 dòng chỉ thiếu 4.2. Còn 869 dòng dùng được, gồm 808 dòng đến hết 2023 và 61 dòng năm 2024. Vĩnh Phúc và Tiền Giang thiếu điểm năm 2024 nên vẫn có dòng trong bảng 63 tỉnh và để trống nhãn.

Chạy `python scripts/data/check_data.py` để kiểm tra khóa tỉnh–năm, tên tỉnh, 37 cột điểm, bản khóa và các bảng kết quả STING. Chương trình cũng kiểm tra 16 vị trí lưới và đối chiếu nhãn 2024 theo mã tỉnh. Các năm bị ngắt quãng không được dùng để tính bước nhảy trung bình liền năm.

Để tạo lại riêng bảng số tỉnh, chạy `python scripts/data/check_data.py --write-coverage`. Lệnh này chỉ ghi bảng dẫn xuất sau khi đối chiếu dữ liệu với bản khóa. Nếu có sai khác, kiểm tra workbook và quy trình tiền xử lý trước khi thay đổi dữ liệu.

## Hồ sơ nộp và thống kê kết quả phân cụm

Trong [hướng dẫn bản nộp](submissions/Nhom15_STING_PAPI/README.md), mục 2 dùng bản giải nén nguyên gốc để kiểm tra nhanh và chạy notebook. Mục 3 dùng bản sao để tái tạo bảng và đo hiệu năng. Mã băm chỉ khớp khi tệp còn nguyên vẹn.

Ô code 28 của notebook chính, mục 5.3 trong Word, ghi chú slide 11 và dòng 70 của trang “Thống kê 63 tỉnh 2024” đối chiếu bốn hệ số của mốc 6.1 trên cùng 48 tỉnh trong cụm và 13 tỉnh ngoài vùng dày.

Bộ hồ sơ trong [`submissions/`](submissions/) gồm báo cáo Word, 12 slide, ba notebook và các tệp dữ liệu, mã nguồn cần để chạy lại. Các notebook đã lưu kết quả để mở xem và đối chiếu với báo cáo.

| Thành phần | Tệp chuẩn trong repo | Bản đồng bộ đóng gói & chạy lại |
|---|---|---|
| Báo cáo Word (DOCX) | [Báo cáo chính thức](submissions/Nhom15_STING_PAPI/Nhom15_BaoCao_STING_PAPI.docx) | Có trong gói ZIP bên dưới |
| Slide trình bày (12 trang) | [`slides/Nhom15_STING_PAPI.pptx`](slides/Nhom15_STING_PAPI.pptx) | [`submissions/Nhom15_STING_PAPI/Nhom15_STING_PAPI.pptx`](submissions/Nhom15_STING_PAPI/Nhom15_STING_PAPI.pptx) |
| Notebook phân tích chính | [`notebooks/Nhom15_STING_PAPI.ipynb`](notebooks/Nhom15_STING_PAPI.ipynb) | [`submissions/Nhom15_STING_PAPI/Nhom15_STING_PAPI.ipynb`](submissions/Nhom15_STING_PAPI/Nhom15_STING_PAPI.ipynb) |
| Notebook phân tích mở rộng | [`notebooks/Nhom15_STING_PAPI_MoRong.ipynb`](notebooks/Nhom15_STING_PAPI_MoRong.ipynb) | [`submissions/Nhom15_STING_PAPI/Nhom15_STING_PAPI_MoRong.ipynb`](submissions/Nhom15_STING_PAPI/Nhom15_STING_PAPI_MoRong.ipynb) |
| Notebook tiền xử lý PAPI | [`notebooks/Nhom15_TienXuLy_PAPI.ipynb`](notebooks/Nhom15_TienXuLy_PAPI.ipynb) | [`submissions/Nhom15_STING_PAPI/Nhom15_TienXuLy_PAPI.ipynb`](submissions/Nhom15_STING_PAPI/Nhom15_TienXuLy_PAPI.ipynb) |
| Gói ZIP tự chứa toàn đồ án | [`submissions/Nhom15_STING_PAPI.zip`](submissions/Nhom15_STING_PAPI.zip) | [Cách mở và chạy](submissions/Nhom15_STING_PAPI/README.md) · [Kiểm tra ZIP](submissions/verification.json) |

Xem [12 bảng dữ liệu trong Excel](data/processed/DuLieu_STING_PAPI.xlsx). Chạy `python scripts/deliverables/build_processed_workbook.py` sau khi cập nhật CSV để tạo lại bản xem. Trong ZIP, mở `README.md` trước. Kịch bản demo dành cho nhóm và các bản diễn giải trùng với bảng CSV được giữ riêng trong kho mã nguồn.

ZIP kèm 4 CSV World Bank, dữ liệu cơ sở y tế OD Mekong, 3 tệp chỉ tiêu PCI gốc và hai bảng Excel trích từ nguồn [GSO](data/raw/gso/BangNguon_GSO.xlsx) và [PCI](data/raw/pci/XepHang_PCI.xlsx). Khi cần dựng lại hai bảng trích từ kho đầy đủ, cài thêm `xlrd` và `PyMuPDF` rồi chạy `python -m scripts.deliverables.build_source_workbooks` trước bước đóng gói. Ba notebook không cần các thư viện bổ sung này.

Gói nộp kèm bằng chứng cho phần mở rộng được dẫn trong Word/slide: bốn bảng
`future_work_*.csv`, bản diễn giải, hình tổng hợp và mã tái lập. Đây vẫn là
thực nghiệm thăm dò; các mốc sớm chưa đánh giá độc lập toàn bộ quá trình chọn
đặc trưng và cấu hình. `README.md` đối chiếu đường dẫn repo với tài liệu
ở cấp đầu ZIP và phân biệt lệnh chạy phân tích với lệnh dựng lại
Word/PowerPoint từ repo đầy đủ.

Sau khi giải nén và cài thư viện, có thể chạy
`python scripts/deliverables/demo_smoke.py` ngay trong gói. Lệnh kiểm tra tệp,
outputs đã lưu và checksum; dùng `nbconvert --execute` để thực thi lại notebook.

`scripts/analysis/stakeholder_summary.py` kết hợp nhãn lưới với mức điểm để tạo 4 nhóm mô tả và gợi ý rà soát trên 63 tỉnh theo địa giới của dữ liệu năm 2024. Kết quả có trong phần thống kê 63 tỉnh trên Streamlit. [Bảng CSV](results/stakeholder_province_summary_2024.csv) · [Báo cáo tổng hợp](results/stakeholder_summary.md) · [Excel](results/KetQua_STING_PAPI.xlsx)

- **Ngoài vùng dày phía điểm cao (8 tỉnh):** Hà Tĩnh, Quảng Ninh, Bình Thuận, Bà Rịa – Vũng Tàu, Sóc Trăng, Tây Ninh, Cà Mau, An Giang (trung vị `4.2 = 2.235`, `6.1 = 1.963`, GRDP `87.38` tr.đ/người). Đây là các ca để đối sánh sâu hơn, chưa có căn cứ gọi là vượt một chuẩn quốc gia hay khẳng định tăng trưởng theo thời gian.
- **Trong vùng dày — Cụm 2 (48 tỉnh):** Có **5 tỉnh được gán Cụm 2 ở 14/14 năm** trên cùng lưới tham chiếu (Phú Thọ, Đà Nẵng, Bình Định, Ninh Thuận, Vĩnh Long) và 7 tỉnh có `6.1` dưới mốc rà soát nội bộ. Giữ nhãn cụm không có nghĩa điểm số hay chất lượng dịch vụ ổn định.
- **Ngoài vùng dày, 6.1 thấp theo quy tắc rà soát (5 tỉnh):** Hà Nội (`1.686`), Cần Thơ (`1.698`), Gia Lai (`1.787`), Long An (`1.807`), Bình Dương (`1.808`). GRDP/người trung vị là `104.26` triệu đồng, so với `80.97` triệu đồng trong vùng dày. Đây là đối chiếu mô tả, không chứng minh quá tải y tế hoặc quan hệ nhân quả.
- **Thiếu dữ liệu 2024 (2 tỉnh):** Vĩnh Phúc, Tiền Giang (cần kiểm toán thu thập dữ liệu, không nội suy).
- **Phân tách 7 tỉnh rời Cụm 2 (2023→2024):** 5 tỉnh chuyển tới nhóm ngoài vùng dày phía điểm cao và 2 tỉnh (Gia Lai, Long An) tới nhóm rà soát `6.1`. Rời cụm không mặc nhiên là suy giảm. Xếp hạng từ kịch bản sai số đạt AUC thăm dò `0.816` trong hồi kiểm 2024; chưa xác nhận khả năng cảnh báo vận hành.

CSV nguồn giữ các tên nhóm lịch sử để tái lập. Bảng Excel tổng hợp 63 tỉnh, dashboard và phiếu dùng cùng tên mô tả ở trên. Mốc `6.1 = 1.8791` phục vụ rà soát hồi cứu và được tính từ 48 tỉnh trong vùng dày năm 2024.

Bộ trình bày gồm **12 slide**. Trang 1–5 giới thiệu dữ liệu, cơ chế STING, cụm lịch sử và đối chứng thuật toán. Trang 6–8 trình bày 63 tỉnh, ví dụ Lạng Sơn và thay đổi điểm của 59 tỉnh đủ dữ liệu hai năm. Trang 9–11 kiểm tra cách chia ô, độ nhạy theo tỉnh và thống kê hai chỉ tiêu PAPI. Trang 12 kết luận và mở phần hỏi đáp. Dự kiến 15 phút trình bày và 5 phút hỏi đáp.

### Hướng dẫn cho người nhận bàn giao

Đọc [hướng dẫn sử dụng dashboard](reports/huong-dan-dashboard-papi.md) để cài môi trường, lọc tỉnh và xuất bảng hoặc phiếu rà soát. [Tài liệu bàn giao 2024](reports/thong-ke-63-tinh-2024.md) giải thích các nhóm, mẫu số và giới hạn diễn giải. Hai tài liệu đều có trong ZIP.

### Đọc đúng mẫu số và loại thực nghiệm

| Phạm vi | Số quan sát | Ý nghĩa |
|---|---:|---|
| Panel đầy đủ | 882 dòng, 41 cột | 63 tỉnh × 14 năm; giữ cả dòng thiếu dữ liệu. |
| Đủ hai chỉ tiêu trong 2011–2024 | 869 | Dùng cho các minh họa mô tả trên toàn giai đoạn, không phải tập huấn luyện dự báo. |
| Lưới tham chiếu 2011–2023 | 808 | Fit scaler và STING trước khi gán quan sát 2024. |
| Quan sát 2024 đủ hai chỉ tiêu | 61 | 48 tỉnh vào vùng dày, 12 tỉnh ở ô thưa và Quảng Ninh ở ô rỗng. Bảng bàn giao 63 tỉnh ghi riêng hai tỉnh thiếu điểm. |
| Ghép được 2023 với 2024 | 59 | Mẫu đối chiếu dịch chuyển và sai số dự báo; không dùng mẫu số 61 hoặc 63 cho các metric này. |

Nguồn: [panel đã kiểm tra](data/processed/papi_panel_63_2011_2024.csv), [gán lưới quan sát 2024](results/papi_observed_grid_2024.csv), [kết quả dự báo](results/papi_forecast_2024.json). Nhãn do STING sinh là nhãn tham chiếu của mô hình, chưa phải nhãn xã hội do chuyên gia xác nhận. Các phân tích bổ sung trên năm 2024 mang tính hồi cứu; một năm đánh giá không đủ kết luận khả năng tổng quát hóa.

Tài liệu ôn tập hỏi đáp, kịch bản thuyết trình và ghi nhận phản biện nằm trong `reports/on-tap/`: [`qa_midterm.md`](reports/on-tap/qa_midterm.md), [`qa_final.md`](reports/on-tap/qa_final.md), [`qa_course_concepts.md`](reports/on-tap/qa_course_concepts.md) và [`presentation_script.md`](reports/on-tap/presentation_script.md). Các lệnh kiểm tra sau khi giải nén nằm trong [hướng dẫn của gói nộp](submissions/Nhom15_STING_PAPI/README.md).

### Đánh giá sau phân cụm

Phần này kiểm tra kết quả của lưới tham chiếu sau khi đã phân cụm. Mã tính nằm ở
`scripts/common/cluster_evaluation.py` (Silhouette từng điểm, Rand index đếm theo cặp, ARI, đồng hồ bấm giờ)
và `scripts/analysis/cluster_evaluation.py`. Bảng tổng hợp đọc được ở
[`results/cluster_evaluation.md`](results/cluster_evaluation.md); hình bốn khung ở
[`results/figs/cluster_evaluation.png`](results/figs/cluster_evaluation.png).

- **Chỉ số trong** (WCSS, Silhouette, Davies–Bouldin, Calinski–Harabasz): bốn chỉ số chỉ tính trên các điểm đã vào cụm. Trên 808 quan sát 2011–2023, STING cho 3 cụm `[629, 16, 5]` và 158 điểm ngoài vùng dày; WCSS 686,8, Silhouette 0,361, Davies–Bouldin 0,472 (thấp nhất trong sáu phân hoạch) và Calinski–Harabasz 62,0. K-Means k=2 có Silhouette 0,445 và Calinski–Harabasz 812,3 cao hơn. Nguồn: [`cluster_evaluation_metrics.csv`](results/cluster_evaluation_metrics.csv), [`cluster_silhouette_by_cluster.csv`](results/cluster_silhouette_by_cluster.csv).
- **Chỉ số ngoài** (Rand index đếm theo cặp, ARI, NMI): so K-Means k=2–5 và DBSCAN (ε = 0,2) với phân hoạch STING đóng băng; 808 điểm có 326.028 cặp. K-Means k=2 đạt ARI 0,166 và NMI 0,122. DBSCAN đạt ARI 0,647 và NMI 0,457 vì có nhãn nhiễu như STING: 96 trong 158 điểm ngoài vùng dày của STING cũng là nhiễu của DBSCAN. ARI và NMI đo mức khớp với phân hoạch STING dùng làm chuẩn đối chiếu, không đo độ đúng. Nguồn: [`cluster_label_crosstab.csv`](results/cluster_label_crosstab.csv).
- **Ablation từng thành phần** (ngưỡng ô dày, tầng lưới, quy tắc nối ô, bộ lọc ô cha–con): cấu hình đầy đủ đưa 48/61 tỉnh năm 2024 vào cụm. Hạ ngưỡng ô dày từ 5 xuống 3 điểm: 50/61. Dùng tầng 1 (lưới 4×4): 61/61 nhưng 802 trong 808 quan sát lịch sử gộp thành một cụm. Bật bộ lọc ô cha–con với z = 2,0: 40/61 và 31,8% điểm rơi ra ngoài vùng dày. Nguồn: [`sting_ablation.csv`](results/sting_ablation.csv).
- **Hiệu năng tính toán** của STING, K-Means k=3 và DBSCAN theo số điểm, cùng thời gian trả lời truy vấn vùng. Trên máy của nhóm, ở 808 điểm DBSCAN khoảng 4,0 ms, STING khoảng 5,4 ms và K-Means khoảng 32,5 ms (DBSCAN nhanh nhất ở mẫu nhỏ); từ 10.000 điểm STING nhanh nhất (10⁶ điểm: khoảng 1,2 giây so với 2,3 giây của K-Means; DBSCAN không đo ở 10⁶ điểm vì giữ ε cố định khiến chi phí tăng nhanh theo mật độ điểm). Truy vấn vùng 4 × 4 ô bằng thống kê ô mất 0,70–2,31 ms tùy cỡ mẫu, quét từng điểm tới khoảng 51,0 ms ở 10⁶ điểm; ở 808 đến 10.000 điểm quét điểm vẫn nhanh hơn. Thời gian phụ thuộc máy, chỉ dùng để so tốc độ tăng theo số điểm. Nguồn: [`sting_efficiency.csv`](results/sting_efficiency.csv), [`sting_query_benchmark.csv`](results/sting_query_benchmark.csv).

Nội dung này có trong Phần 3.3–3.4 của `notebooks/Nhom15_STING_PAPI.ipynb`, Mục 10–12 của `notebooks/Nhom15_STING_PAPI_MoRong.ipynb`, mục 4.5, 5.9, 6.8, 6.9 của báo cáo, hai dòng đánh giá ở slide 5 và năm sheet trong Excel: `Đánh giá phân cụm`, `Silhouette từng cụm`, `Ablation STING`, `Hiệu năng STING`, `Truy vấn vùng STING`.

## Cấu trúc dự án

```text
Grid_Based_Sociology/
├── app.py                     # Dashboard Streamlit (thống kê 63 tỉnh và kiểm chứng ngoại lai)
├── src/                       # Cài đặt lõi STING (sting.py) & tiền xử lý PAPI (preprocessing.py)
├── scripts/                   # Mã tái lập pipeline (chi tiết trong scripts/README.md)
│   ├── data/                  #   Dựng panel, đối chiếu Mendeley, kiểm tra tiền xử lý
│   ├── analysis/              #   Sweep cấu hình, gán cụm, thống kê 63 tỉnh, PCI/GRDP/nghèo, đánh giá sau phân cụm
│   ├── supervised/            #   Hồi quy & phân loại đối chứng theo nội dung môn học
│   ├── figures/               #   Sinh hình phân tích & sơ đồ lưới
│   ├── notebooks/             #   Sinh notebook phân tích chính, phân tích mở rộng và tiền xử lý
│   ├── deliverables/          #   Sinh báo cáo Word, slide PPTX 12 trang, ZIP thống nhất & smoke test
│   └── common/                #   Hàm dùng chung (fig_style, midterm_clustering, cluster_evaluation, ...)
├── notebooks/                 # Notebook phân tích chính, phân tích mở rộng và tiền xử lý
├── slides/                    # Slide PowerPoint thống nhất (Nhom15_STING_PAPI.pptx — 12 trang)
├── reports/                   # Báo cáo Word thống nhất (Nhom15_BaoCao_STING_PAPI.docx) & hồ sơ kỹ thuật
│   └── on-tap/                #   Hỏi đáp, phản hồi giữa kỳ và kịch bản thuyết trình
├── submissions/               # Sản phẩm đóng gói thống nhất
│   ├── Nhom15_STING_PAPI/     #   Thư mục giải nén sẵn 1-1 với gói ZIP
│   └── Nhom15_STING_PAPI.zip  #   Gói ZIP tự chứa duy nhất để nộp bài & chạy lại
├── data/
│   ├── raw/                   #   Dữ liệu gốc & PROVENANCE.md từng nguồn (course/ lưu local)
│   └── processed/             #   Panel PAPI 882×41 & các bảng dữ liệu ngoài đã làm sạch
├── models/                             # Model STING (.pkl), scaler JSON và joblib hồi quy/phân loại
├── results/                            # Kết quả CSV/MD/JSON, KetQua_STING_PAPI.xlsx (35 sheet) & figs/
└── tests/                              # Bộ kiểm thử pytest toàn dự án
```

| Khi cần | Mở thư mục |
|---|---|
| Gửi bài hoặc chạy lại toàn đồ án | `submissions/Nhom15_STING_PAPI/` hoặc gói tự chứa `submissions/Nhom15_STING_PAPI.zip`. |
| Xem thuật toán và cách chạy | `src/` chứa STING tự cài đặt. [`scripts/`](scripts/README.md) chia theo chức năng; chạy từ thư mục gốc, ví dụ `python scripts/data/check_data.py`. |
| Xem thống kê 63 tỉnh | `python scripts/analysis/stakeholder_summary.py`, bảng `results/stakeholder_province_summary_2024.csv` hoặc phần thống kê trên `app.py` (kèm bản đồ Choropleth 63 tỉnh và Phiếu rà soát tỉnh từ `scripts/analysis/client_product.py`). |
| Tìm dữ liệu | [`data/`](data/README.md): `data/raw/` chứa workbook và nguồn tham chiếu; `data/processed/` chứa panel PAPI và dữ liệu đã xử lý. |
| Xem kết quả đã lưu | `models/` chứa model và cấu hình. [`results/`](results/README.md) chứa bảng CSV/MD/JSON, Excel và hình `figs/`. |
| Tái tạo bài nộp & ôn tập | [`notebooks/`](notebooks/), `slides/` và [`reports/`](reports/README.md) chứa ba notebook, slide, báo cáo nguồn và tài liệu ôn tập. |
| Kiểm tra hoặc chỉnh tài liệu | `tests/` có bộ kiểm thử. `scripts/deliverables/resources/` chứa các mẫu dựng bài nộp. |

Tư liệu bài giảng của giảng viên được lưu cục bộ trong `data/raw/course/` để nhóm ôn tập.

## Nguồn dữ liệu & giấy phép

- **PAPI 2011–2024** — CECODES / VFF-CRT / RTA / UNDP. Tải từ <https://papi.org.vn/du-lieu-papi/>.
- Báo cáo tường thuật PAPI 2024 nêu khảo sát 18.894 người dân ở 61 tỉnh, thành phố (trang 10), trong khi panel của repo này là workbook 63 tỉnh theo câu “toàn bộ 63 tỉnh/thành phố từ năm 2011” (trang 15; data/raw/papi/PROVENANCE.md).
- **Gói replication** — Le et al., Mendeley Data, CC BY 4.0. DOI: 10.17632/wbk42j9wc8.1.
- **GeoJSON tỉnh** — Open Development Vietnam (OD Mekong), CC-BY-SA 4.0.
- **PCI (Chỉ số Năng lực cạnh tranh cấp tỉnh)** — VCCI – USAID, dữ liệu công khai <https://pcivietnam.vn>; tái sử dụng ghi nguồn VCCI–USAID ([chính sách trích dẫn dữ liệu](https://pcivietnam.vn/gioi-thieu/chinh-sach-trich-dan-du-lieu.html)).
- **GSO/NSO** — PX-Web <https://pxweb.nso.gov.vn> và Niên giám Thống kê <https://www.nso.gov.vn>; dữ liệu thống kê chính thức công khai (trang bảng ghi "Bản quyền: Không").
- **Nghèo cấp tỉnh (pxweb GSO V14.47 "Tỷ lệ hộ nghèo phân theo địa phương")** — Cục Thống kê, database "Y tế, văn hóa và MSDC" trên <https://pxweb.nso.gov.vn> (database này không mở qua API `/api/v1` — tải qua giao diện PX-Web); cùng điều kiện GSO: dữ liệu thống kê chính thức công khai, trang bảng ghi "Bản quyền: Không" (cập nhật lần cuối 21/08/2026). Độ phủ 63 tỉnh × 14 năm trên bảng pxweb (2006, 2008, 2010, 2012–2016, 2020–2025); 2017–2019 pxweb không công bố — điền từ Niên giám Thống kê 2020/2021 (2026-11-08); lưu ý chuẩn nghèo theo thu nhập (2010–2016) khác chuẩn đa chiều — chi tiết `reports/external_data_expansion.md` §3.6.
- **OD Mekong (thêm)** — nghèo theo 6 vùng 1998–2016 và COVID: CC BY-SA 4.0 (<https://vietnam.opendevelopmentmekong.net/terms-of-use/>); *Health Facilities in Mekong Countries 2020*: ODbL.
- **World Bank WDI** — CC BY 4.0 ([Terms of Use for Datasets](https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets)).
- Chi tiết từng nguồn (cách tải, schema, độ phủ, hạn chế) và ma trận độ phủ: [`reports/external_data_expansion.md`](reports/external_data_expansion.md).
- Kết quả kiểm chứng bên ngoài bằng các nguồn này (ANOVA/Kruskal–Wallis PCI theo cụm STING, mật độ y tế 2020, GRDP 2018–2024, WDI): [`results/external_validation.md`](results/external_validation.md).
- Bằng chứng nguồn gốc (URL, ngày tải, giấy phép, SHA-256): các file `PROVENANCE.md` trong `data/raw/*/` và [`data/processed/external_provenance.md`](data/processed/external_provenance.md).

## Chạy nhanh

Chạy từ thư mục gốc repo với **Python 3.14**. Cài các phiên bản đã khóa trước khi chạy:

```powershell
# Cài thư viện
python -m pip install -r requirements.txt

# Kiểm tra môi trường
python -c "import pandas, openpyxl, plotly, sklearn, streamlit; print('ok')"

# Chạy bộ kiểm thử
python -m pytest tests -q

# Lint (tùy chọn): python -m pip install -r scripts/requirements-dev.txt
python -m ruff check .

# Kiểm tra panel PAPI đã lưu
python scripts/data/check_data.py
```

Nếu lệnh `jupyter` chưa có trong PATH, dùng `python -m jupyter` hoặc `python -m nbconvert`.

## Đối chiếu nội dung môn học

Bảng liên kết các nội dung học máy với mã nguồn, kết quả và notebook của đồ án. Số liệu classifier là **mức khớp với pseudo-label STING**, đối chiếu tại **một mốc** 2023→2024 — không có kết luận “vượt trội” so với ground truth xã hội.

| Nội dung học máy | Trong repo |
|---|---|
| Ý tưởng ML, học có/không giám sát, clustering grid-based | `src/sting.py`; demo synthetic + PAPI + test: `notebooks/Nhom15_STING_PAPI.ipynb`, `tests/test_sting.py`; PAPI thật: `scripts/analysis/predict_demo.py`, `results/predict_summary.md` |
| Regression vs classification | Hồi quy: `scripts/supervised/predict_supervised.py` → `results/supervised_metrics.csv`; phân loại pseudo-label: cùng script + `results/supervised_summary.md` |
| Naive Bayes, KNN, đánh giá accuracy / F1 | `scripts/supervised/course_supervised_baselines.py` → `results/course_supervised_baselines.{csv,md}`; sàn chance/drift: `scripts/supervised/classifier_label_baselines.py` → `results/classifier_label_baselines.{csv,md}`; pipeline chọn `random forest (balanced)` theo CV: `scripts/supervised/predict_supervised.py` |
| Confusion matrix, precision/recall | Ma trận 6 model học phần: `results/figs/course_confusion_matrix.png`; classifier CV-chọn `random forest (balanced)` (một model): `results/figs/supervised_confusion.png` |
| SVM tuyến tính + kernel RBF | Trong run `course_supervised_baselines` (cùng bảng CSV/MD và hình confusion gộp) |
| Decision Tree, Random Forest | Cùng `scripts/supervised/course_supervised_baselines.py`; RF hồi quy thử trong `scripts/supervised/predict_supervised.py` (chọn model theo CV, không theo holdout) |
| Tiền xử lý PAPI (làm sạch, tích hợp và chuẩn hóa) | Mô-đun `src/preprocessing.py` (`PREPROCESSING_PIPELINE` 6 bước, đọc trực tiếp 14 workbook PAPI + thử nghiệm Cleaning/Transformation) được nhập trực tiếp vào `notebooks/Nhom15_TienXuLy_PAPI.ipynb` và `notebooks/Nhom15_STING_PAPI.ipynb` (§2). `scripts/data/preprocessing_audit.py` và `scripts/data/preprocessing_sensitivity.py` tạo bảng kiểm tra và đối chiếu độ nhạy. |
| Hồi quy, phân loại có giám sát & Nested CV / Calibration | Mục 2 và 5 của `notebooks/Nhom15_STING_PAPI_MoRong.ipynb` (Ridge `6.1`, Logistic BCE & balanced `C3/C1`), `scripts/supervised/regression_deep_analysis.py` (17 cấu hình, `AR(1)` vs `Δ6.1`, Conformal `90%`) và `scripts/analysis/academic_rigor_experiments.py` (`Exp A–C`: Nested CV, hiệu chỉnh Platt/Isotonic, CR1 OOF & Conformal thích nghi) |
| K-Means, TRAP, Phân cụm phân cấp (HC/Linkage) & GMM vs STING | Mục 1–3 của `notebooks/Nhom15_STING_PAPI.ipynb` (lưới `3×3`, phản biện nhãn `−1`, đối chứng K-Means/DBSCAN), `scripts/analysis/academic_rigor_experiments.py` (`Exp D`: Agglomerative Ward/Average/Complete/Single, GMM BIC/AIC & `200` bootstrap cụm tỉnh) và `hc_linkage_and_dendrogram_figure()` (`scripts/common/midterm_clustering.py`). Đối chiếu nghèo GSO `V14.47` nằm ở Mục 3 của `notebooks/Nhom15_STING_PAPI_MoRong.ipynb`. |
| Đánh giá sau phân cụm: chỉ số trong, chỉ số ngoài, ablation, hiệu năng tính toán | Chỉ số trong (WCSS, Silhouette, Davies–Bouldin, Calinski–Harabasz) và chỉ số ngoài (Rand index đếm theo cặp, ARI, NMI so với phân hoạch STING đóng băng) ở Phần 3.3, hiệu năng của STING/K-Means/DBSCAN và truy vấn vùng ở Phần 3.4 của `notebooks/Nhom15_STING_PAPI.ipynb`; ablation từng thành phần ở Mục 10, quy trình thí nghiệm và các loại đánh giá ở Mục 11, giải phẫu lưới STING (thống kê ô, tầng lưới, độ tin cậy truy vấn từ trên xuống, bậc tăng trưởng) ở Mục 12 của `notebooks/Nhom15_STING_PAPI_MoRong.ipynb`. Mã: `scripts/analysis/cluster_evaluation.py`, `scripts/common/cluster_evaluation.py` và `scripts/analysis/sting_grid_anatomy.py` → `results/cluster_evaluation_metrics.csv`, `results/cluster_silhouette_by_cluster.csv`, `results/cluster_label_crosstab.csv`, `results/sting_ablation.csv`, `results/sting_efficiency.csv`, `results/sting_query_benchmark.csv`, `results/cluster_evaluation.md`, `results/figs/cluster_evaluation.png`, `results/sting_grid_anatomy.csv`. Báo cáo: mục 4.5, 5.9, 6.8, 6.9. |
| Thống kê trên 63 tỉnh năm 2024 | `scripts/analysis/stakeholder_summary.py`, Mục 5 của `notebooks/Nhom15_STING_PAPI.ipynb`, Mục 5.3–5.4 báo cáo Word và Slide 6–8, 10–11 |
| Q&A thi / vấn đáp theo slide | `reports/on-tap/qa_course_concepts.md`, `reports/on-tap/qa_midterm.md`, `reports/on-tap/qa_final.md` |

Tái tạo audit, bảng classifier và thí nghiệm bổ sung chuẩn mực (`Exp A–E`):

```powershell
python scripts/data/preprocessing_audit.py
python scripts/supervised/course_supervised_baselines.py
python scripts/supervised/classifier_label_baselines.py   # tùy chọn — sàn hoán vị / drift thời gian
python scripts/analysis/academic_rigor_experiments.py     # tạo results/rigor_*.csv và 2 hình rigor_*.png
python scripts/analysis/cluster_evaluation.py             # đánh giá sau phân cụm, ablation, hiệu năng -> results/cluster_evaluation*.{csv,md}
```

## Tái tạo bộ hồ sơ nộp và ZIP thống nhất

Cài thêm công cụ phát triển bằng `python -m pip install -r scripts/requirements-dev.txt`.
Để cập nhật phân trang và mục lục Word, máy cần Microsoft Word trên Windows hoặc
LibreOffice trên Linux/macOS; xem [hướng dẫn dựng báo cáo](reports/report_format_notes.md).
Các tệp Word và slide đã có sẵn trong repo để mở trực tiếp.

```powershell
# Tiền xử lý, thống kê kết quả phân cụm và dự báo lưới
python scripts/notebooks/gen_preprocessing_notebook.py
python scripts/analysis/stakeholder_summary.py --with-excel
python scripts/analysis/cluster_evaluation.py --with-excel
python scripts/figures/forecast_papi_grid.py
python scripts/notebooks/gen_final_analysis.py

# Báo cáo Word, cập nhật mục lục/danh mục và slide 12 trang
python scripts/deliverables/build_report.py
python scripts/deliverables/update_report_fields.py
python scripts/deliverables/build_slides.py

# Đóng gói ZIP và chạy thử cả ba notebook từ bản giải nén
python scripts/deliverables/build_submission_packages.py
python scripts/deliverables/build_submission_packages.py --verify
```

Lệnh dựng slide mặc định tái tạo bản đã duyệt sau khi kiểm tra lại dữ liệu. Khi đổi dữ liệu hoặc bố cục, xem [hướng dẫn tái sinh slide](slides/README.md). Trình cập nhật trường Word hỗ trợ Word trên Windows và đường LibreOffice trên Linux; không cần tự điền số trang.

ZIP lấy các bản gốc trong `notebooks/`, `slides/` và `reports/`, đồng thời đồng bộ 1-1 ra thư mục `submissions/Nhom15_STING_PAPI/`.
Slide 6–8, 10–11 và mục 4–5 của `Nhom15_STING_PAPI.ipynb` cùng đọc kết quả quan sát 2024, ví dụ Lạng Sơn và thống kê 63 tỉnh; slide 12 tóm tắt kết quả và giới hạn. Khi cập nhật panel, chạy `python scripts/analysis/predict_demo.py`, `python scripts/analysis/stakeholder_summary.py --with-excel` và `python scripts/analysis/cluster_evaluation.py --with-excel` trước khi tạo lại notebook, báo cáo và slide. Notebook chính, báo cáo và slide đọc chỉ số đánh giá, ablation và hiệu năng từ các bảng do `cluster_evaluation.py` ghi ra.

Gói mặc định có đủ Word, slide, ba notebook, mã nguồn, 14 workbook PAPI và dữ liệu để chạy lại. ZIP Mendeley được kèm nếu có sẵn. [PDF báo cáo PAPI gốc](data/raw/papi/PAPI_2024_REPORT_VIE_final.pdf) vẫn được giữ trong repo; để giảm dung lượng nộp bài, tài liệu tham khảo này chỉ được đưa vào ZIP khi chọn:

```powershell
python scripts/deliverables/build_submission_packages.py --include-reference-pdf
python scripts/deliverables/build_submission_packages.py --verify
```

`README.md` trong gói liệt kê các tài liệu tham khảo đi kèm. Notebook chạy với dữ liệu có sẵn trong gói.

## Dự báo hai chỉ tiêu và đối chiếu trên lưới STING

Chạy `python scripts/figures/forecast_papi_grid.py` để tạo dự báo 2024 từ tám điểm PAPI năm 2023. Quy trình chọn mô hình cho hai chỉ tiêu bằng sáu lượt kiểm định có đích 2018–2023, rồi đánh giá trên cùng các tỉnh đối chiếu được năm 2024. Dùng chung lưới STING dựng từ dữ liệu đến 2023 cho điểm dự báo và điểm thực tế.

Ridge đạt MAE 0,0736 và 0,0641 trên 59 tỉnh, so với 0,0763 và 0,0683 khi giữ điểm 2023. RMSE ở chỉ tiêu 4.2 tăng nhẹ. Dự báo điểm đưa cả 59 tỉnh vào cụm lớn và bỏ sót 11 tỉnh có quan sát ngoài vùng dày. Tỷ lệ kịch bản ngoài vùng dày từ 364 cặp sai số kiểm định là phân tích độ nhạy, với AUC xếp hạng thăm dò 0,816 trên năm 2024. [Kết quả từng tỉnh](results/papi_forecast_provinces_2024.csv) · [Số liệu tổng hợp](results/papi_forecast_2024.json)

### Phân tích gán vùng quan sát và đối chứng học phần

Toàn bộ chạy **local, không cần dịch vụ ngoài**. Ba bước:

```powershell
python scripts/analysis/predict_sweep.py        # 1) chốt cấu hình (train-only, KHÔNG nhìn 2024)
python scripts/analysis/predict_demo.py         # 2) đặt điểm đã quan sát lên lưới STING
python scripts/supervised/predict_supervised.py   # 3) model ML có giám sát (scikit-learn)
```

1. **`predict_sweep.py`** — quét cặp sub-dimension trong allowlist đã sàng lọc;
   mean-jump heuristic chỉ dùng giai đoạn train ≤2020 để xét eligibility, sau đó
   chọn cấu hình bằng train/validation 2021–2022. Dimension-level `d1–d6` chưa vào
   sweep vì thang 1–10 không tự chứng minh tính tương đương xuyên năm. Bảng đầy đủ:
   `results/predict_config_search.csv`. Giao thức, nói trung thực: hàm điểm
   (coverage − 0.5·noise − 0.15·largest − 0.02·|k−3| + 0.03·stable) là heuristic
   chỉnh tay, không có dẫn xuất — cấu hình thoái hóa k=1 đạt điểm cao hơn (0.84 so
   với 0.6213) và chỉ bị chặn bởi bộ lọc cứng (k 2–6, noise ≤ 25%, largest ≤ 85%,
   coverage ≥ 75%); margin top-1/top-2 = 0.018; `stable_mc_pm1` của cấu hình thắng
   là false (được đo, không dùng làm gate); allowlist gồm cả kiến thức ngoại sinh
   PAPI 2021 (loại sd_5_1/5_3/5_4 vì bước nhảy 2021 nằm ngoài giai đoạn train).
2. **`predict_demo.py`** — STING `fit → save → load → predict`: lưu model local
   (`models/sting_predict_model.pkl`) rồi nạp lại để gán cụm ngoài mẫu năm 2024.
   Chỉ hàng đủ hai điểm PAPI được gán nhãn (61/63 tỉnh năm 2024; tỉnh thiếu bị loại,
   không nội suy). `-1` nghĩa là điểm nằm ngoài ô dày đã học, không phải cụm thường.
   Kết quả: `results/predict_all_years.csv`,
   `results/predict_summary.md` (gồm độ nhạy theo `min_count` và chuyển cụm tách riêng
   "chuyển thật" vs "chuyển sang/từ nhiễu"), `results/figs/predict_2024.png`.
3. **`predict_supervised.py`** — model có giám sát, lưu local bằng joblib:
   - **Đối chứng đơn chỉ tiêu:** dự báo *6.1 Y tế công lập* năm t+1 từ 8 sub-dimension năm t.
     Chọn model bằng metric `r2 (expanding origin 2017–2022)` train-only (warm-up 2011–2016):
     hiện Ridge được chọn với R²=0.265; MAE holdout 2023→2024 là 0.0640 so với
     carry-forward 0.0683 (giảm 6.3%). Random Forest có R² CV thấp hơn (0.197) và
     MAE holdout thấp hơn (0.0616); việc chọn model không dựa vào holdout. Đây vẫn
     chỉ là một năm holdout.
     Lưu `models/sup_ridge.joblib`, `models/sup_rf.joblib` (hồi quy) và
     `models/sup_classifier.joblib` (classifier được CV chọn); kết quả
     `results/supervised_metrics.csv` + `results/supervised_summary.md`.
   - **Phân tích hồi quy chuyên sâu (`regression_deep_analysis.py`):** đối chiếu `17` cấu hình
     trên cùng `6` fold expanding origin `2017–2022` (`OLS`, `Ridge`, `Lasso`, `ElasticNet`,
     `Decision Tree`, `RF`, `KNN`, `SVR`, `HistGB`, `Panel FE 63 tỉnh`), phân rã cơ chế `AR(1)` (`0.2679`)
     vs sai phân `Δ6.1` (`0.2732` cho Ridge α=50) vs bỏ `sd_6_1` (`-0.2637`), hệ số chuẩn hóa β và
     VIF (`1.34–5.00`, κ `5.09`), kiểm định cặp Wilcoxon (`p = 0.01939` trên `366` cặp OOF CV `Ridge vs carry-forward`,
     `p = 0.3937` trên `59` cặp holdout `2024`) và hiệu chỉnh Conformal `90%` thuần `≤ 2022` (`±0.1403` cho độ
     phủ thực tế `94.9%` năm `2024`). Nguồn: `results/regression_deep_analysis.{csv,md}`,
     `results/regression_conformal_2024.csv`, `results/figs/regression_diagnostics_deep.png` và sheet
     `Hồi quy chuyên sâu` trong Excel.
   - **Mở rộng STING đa chiều (`src/high_dim.py`, `scripts/analysis/high_dim_sting.py`):** giải quyết
     hạn chế `60,5%` nhiễu ở `8` chiều đều và `k=1` ở `PCA(2) d1–d6` (`results/robustness.csv`) bằng
     bốn hướng thuần `<= 2023` không rò rỉ holdout `2024`: (i) thang thưa lưới `d=2..8` (`24,1% → 93,9% → 100%` ở `f=4` trên `sd_1_3..`; `19,6%` trên `4.2, 6.1`);
     (ii) chọn `C(8,2)/C(8,3)` xác nhận cấu trúc 1 lõi chi phối (`0/28` cặp có cụm chính `≤ 90%`);
     (iii) **Subspace CLIQUE Apriori** đến `5D–6D` (`5D` đều phủ `41,0%`, `4D` Quantile đạt Silhouette `0,772`);
     và (iv) **QuantileSTING** hiệu chuẩn `n/res^d` (`8D` sàng lọc `mc=7` tách `k=4 [222, 219, 8, 8]`,
     phủ `56,6%` train / `60,7%` `2024`, PCI khử năm `p = 0,0005`, và giữ `k=3 [232, 217, 7]` ngay cả sau chuẩn hóa `within-year z`; trên `d1–d8` hạ nhiễu còn `44,7%`, Silh. `+0,161`).
     Trên lưới mịn `2D 16×16` (`4.2, 6.1`), lưới đều vẫn ưu thế (`19,6%` vs `49,0%`), nên STING `2D`
     `3/4/5/2` giữ nguyên làm chuẩn chính. Nguồn: `results/high_dim_sting.{csv,md}`,
     `results/high_dim_sting_subspaces.csv`, `results/figs/high_dim_sting_analysis.png` và sheet `STING đa chiều`.
   - **Phân tích chuyên sâu STING 2 chiều (`scripts/analysis/sting_2d_deep_dive.py`):** đào sâu 4 trụ cột
     không rò rỉ 2024 trên `sd_4_2 × sd_6_1`: (i) dịch pha lưới `16×16` qua 15 pha `(dx, dy)` (`ARI TB = 0,6565`,
     đồng thuận nhị phân 2024 `>= 88,5%`); (ii) liên thông 4 vs 8 hướng (`mc=5`: `k=3→1`, `ARI = 0,9087`);
     (iii) 13 cấu hình hồi quy `sd_4_2` (`Δ4.2 Ridge α=50 CV R² = -0,2299, p_CR1 = 0,00015`, `HistGB HO MAE = 0,0697`);
     (iv) `Joint 2D Conformal 90%` (`Elip Mahalanobis` phủ `98,3%`, giảm `23,5%` diện tích vs Bonferroni) và
     quỹ đạo 63 tỉnh (`53` cải thiện kép `(+,+)`). Nguồn: `results/sting_2d_deep_dive.{csv,md}`,
     `results/sting_2d_trajectories_63.csv`, `results/figs/sting_2d_deep_dive.png` và sheet `Phân tích sâu 2D (4.2×6.1)`.
   - **Phân loại phụ:** dự báo pseudo-label STING cutoff-local cho năm sau, với expanding
     CV theo origin 2017–2022 (warm-up 2011–2016). CV chọn **`random forest (balanced)`**
     (`macro-F1 0.524`, so với `logistic regression (balanced)` `0.486`, `logistic regression` `0.434`,
     `random forest` `0.397` và majority baseline `0.228`). Trên holdout 2023→2024, `random forest (balanced)`
     đạt Acc `0.712` / macro-F1 `0.569` (`logistic regression (balanced)` đạt `0.746` / `0.595`) so với baseline `0.186` / `0.157`.
     Đây là mức khớp với nhãn do STING sinh, không phải accuracy so với ground truth xã hội; một holdout không chứng minh tổng quát hóa.

## Dashboard phân tích local

Cài dependency và chạy từ thư mục gốc dự án:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Dashboard chỉ đọc panel, cấu hình, kết quả và model local đã lưu; không huấn luyện lại,
không sửa artifact và không gửi dữ liệu ra ngoài. Nếu artifact bị thiếu, app báo file và
lệnh pipeline cần chạy để tạo lại. Bộ lọc năm/tỉnh/cụm ở phần STING không áp dụng cho hồi
quy: holdout luôn là 2023→2024; phần hồi quy chỉ lọc theo tỉnh và assignment cụm ở năm gốc
2023. Kết quả 2024 của STING là assignment vào lưới train trước đó, không phải accuracy có
nhãn chuẩn. Metric hồi quy có một năm holdout; classifier đo khớp pseudo-label STING.

Nạp mô hình để gán điểm lên lưới hoặc dự báo giá trị năm sau:

```python
import json, sys
sys.path.insert(0, "src")
import numpy as np
from sting import STING

model = STING.load("models/sting_predict_model.pkl")
info = json.load(open("models/sting_predict_scaler.json", encoding="utf-8"))
mean, scale = np.array(info["mean"]), np.array(info["scale"])

x = np.array([[1.9, 1.9]])           # [sd_4_2, sd_6_1] của tỉnh mới
z = (x - mean) / scale
print(model.predict(z))               # -> nhãn ô lưới hoặc -1 nếu ở ngoài vùng dày

import joblib
ridge = joblib.load("models/sup_ridge.joblib")
print(ridge.predict(np.array([[1.5, 2.6, 2.0, 2.1, 1.9, 1.7, 1.9, 1.8]])))  # dự báo 6.1 năm sau
```

**Lưu ý thang đo:** `scripts/data/check_data.py` đánh dấu cột có bước nhảy mean năm >0.25;
đây là heuristic cần đối chiếu workbook/codebook, không tự chứng minh đổi thang. Ví dụ
`sd_5_4` có thay đổi khoảng điểm được ghi trong workbook. Sweep chỉ dùng allowlist
sub-dimension không bị flag trong giai đoạn train; dimension-level scores không được
đưa vào cho tới khi chứng minh được tính so sánh xuyên năm. Thang dimension 1–10 và các đánh dấu thay đổi năm 2021 đều có trong workbook gốc:
`data/raw/papi/2024PAPI_ProvincialIndicators_BangChiTieuCapTinh.xlsx` sheet `2024_PAPI_VIE_ENG`
cột C (dòng 7, 31, 55, 72, 92, 108, 134, 148 ghi `1-10 điểm`) và sheet `2021_VIE_ENG` dòng 166
(`* Những nội dung có thay đổi năm 2021`; dòng 98 đánh dấu Dimension 5);
[`PAPI 2024 One Pager`](https://papi.org.vn/wp-content/uploads/2025/04/26_Thanh_Hoa_ENG.pdf)
chỉ là tham khảo ngoài (máy chủ chặn truy cập tự động; chưa kiểm tự động).

Metadata thang đo theo từng cột của panel (khoảng thang 2011–2020 so với 2021–2024, năm đổi thang, năm ngừng thu thập, nguồn đối chiếu) được lưu kèm panel để bộ dữ liệu tự mô tả:
[`data/processed/papi_panel_scale_metadata.csv`](data/processed/papi_panel_scale_metadata.csv).
Panel giữ nguyên giá trị của cột đổi thang (`sd_5_1`/`sd_5_3`/`sd_5_4`) và cột ngừng thu thập
(`sd_5_2`) trong cùng một tên cột, không có tín hiệu nào trong CSV — đọc metadata này trước
khi học xuyên năm trên panel.

## Khai báo sử dụng công cụ hỗ trợ

Nhóm sử dụng trợ lý AI lập trình cho một số phần của đồ án: khung code ban đầu cho một số script dữ liệu/trực quan, gỡ lỗi, rà soát nội dung và bố cục Word/PowerPoint, kiểm thử và chạy thử kỹ thuật chuẩn bị demo. Mục A của `reports/on-tap/rehearsal_log.md` mô tả các lệnh kiểm tra và nơi đối chiếu kết quả; không xác nhận hai thành viên đã luyện thuyết trình hoặc hỏi đáp. Hai thành viên chịu trách nhiệm rà soát nguồn, chạy lại kết quả và giải thích phương pháp, lựa chọn cấu hình cùng giới hạn của đồ án. Nhóm ghi nhận việc sử dụng công cụ hỗ trợ và chịu trách nhiệm về nội dung bài nộp.

## Giấy phép

- **Mã nguồn** (`src/`, `scripts/`, `notebooks/`, `tests/`): **MIT** — xem [`LICENSE`](LICENSE).
- **Dữ liệu** (`data/raw/*/`): giữ giấy phép gốc từng nguồn — xem `PROVENANCE.md` trong từng thư mục (PAPI: dữ liệu công khai CECODES/VFF-CRT/RTA/UNDP; Mendeley: CC BY 4.0, DOI 10.17632/wbk42j9wc8.1; GeoJSON: CC-BY-SA 4.0) — không thuộc MIT.
- **Tác giả:** Nguyễn Tiến Sơn (MSSV 24110054) · Trần Thị Ngọc Quyên (MSSV 24110051) — đồ án môn Học máy, Topic 6.
