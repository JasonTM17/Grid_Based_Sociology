# Kịch bản thuyết trình 15 slide STING và PAPI

Bộ slide chính là [`slides/Nhom15_STING_PAPI.pptx`](../../slides/Nhom15_STING_PAPI.pptx). Nội dung đi từ bài toán và cơ chế thuật toán đến kết quả PAPI, mở rộng hồi quy/đa chiều/suy luận bảng, hệ thống bàn giao 63 tỉnh và giới hạn ứng dụng. Bộ trình chiếu có **15 slide**, dành khoảng **15 phút trình bày và 5 phút hỏi đáp**. Bảng thời gian dưới đây là kế hoạch luyện tập, chưa phải thời gian đã đo. Nội dung trên màn hình giữ các kết quả và giới hạn cần thiết; ghi chú slide cung cấp chi tiết để trả lời phản biện, không cần đọc nguyên văn.

Mạch bài nói đi từ **phân cụm**, qua **dự báo & mở rộng học thuật**, đến **suy luận thống kê & hệ thống bàn giao**.
Slide 3–5 giải thích cách dựng lưới, tạo cụm và đối chứng. Slide 6–7 đọc số liệu
quan sát và tính thử một ô thật. Slide 8–12 trình bày dự báo 6.1, 17 cấu hình hồi quy + Conformal 90%, STING đa chiều (`QuantileSTING`/`CLIQUE`) và suy luận bảng CR1/TWFE/FDR/Moran's I. Slide 13–15 tổng hợp 63 tỉnh, sản phẩm tích hợp và kết luận.

Các kết quả chính cần phân biệt xuyên suốt bài nói:

| Phạm vi | Mẫu số | Ý nghĩa |
|---|---:|---|
| Panel gốc | 882 tỉnh–năm | 63 tỉnh × 14 năm, giữ cả dòng thiếu |
| Mẫu đủ hai đặc trưng toàn kỳ | 869 | Thí nghiệm mô tả 2011–2024 và kiểm tra bất biến z-score |
| Lưới tham chiếu | 808 | Fit trên các năm 2011–2023 |
| Quan sát đủ hai đặc trưng năm 2024 | 61 | Gán điểm đã quan sát lên lưới cố định, 48 trong vùng dày, 12 ở ô thưa và 1 ở ô rỗng |
| Mẫu giao 2023–2024 / đánh giá dự báo | 59 | Có dữ liệu đối chiếu, gồm 11 tỉnh ngoài vùng dày |
| Bảng mô tả bàn giao | 63 | Bao gồm cả 2 tỉnh thiếu dữ liệu, không gán thiếu thành nhiễu |

## Lời mở đầu

> Thưa thầy và các bạn, nhóm 15 áp dụng STING lên hai chỉ tiêu PAPI giai đoạn 2011–2024. Nhóm sẽ giải thích cách STING gán một tỉnh vào ô lưới, thống kê vị trí của các tỉnh năm 2024, rồi đối chiếu số liệu để nhận xét các nhóm.

## Thời lượng và trọng tâm từng slide

| Slide | Thời gian | Nội dung cần nói |
|---|---|---|
| 1 | 0:00–0:40 | Giới thiệu nhóm, đề tài và mạch phân cụm → hồi quy/đa chiều → suy luận → bàn giao. |
| 2 | 0:40–1:40 | Hai chỉ tiêu 4.2/6.1 trên panel 882 × 41; tiền xử lý 6 bước `Test → Decide` (0/882 trùng, 109 ô 0→NaN, giữ 7/808 `|z|>3`, `|Δ CV| ≤ 0,015 < cv_std(A)`). Phân tách thời gian fit đến 2023 và giữ nguyên khi gán 2024. |
| 3 | 1:40–3:10 | Cơ chế `fit → cluster → predict`, 5 công thức STING cốt lõi & 4 điểm custom (`bounds_max_`, `expm1/log1p`, `child_map + combinations`, `QuantileSTING 8D`) trên ví dụ 3 × 3 và lưới PAPI 16 × 16, ngưỡng 5; giả lập 240 điểm đạt ARI 0,950. |
| 4 | 3:10–3:50 | Lưới 808 dòng: 629/650 điểm vào cụm thuộc Cụm 2 (96,8%) và 158 nhãn `−1`; nêu rõ hạn chế một cụm chi phối. |
| 5 | 3:50–4:35 | Đối chứng 5 thuật toán (STING/K-Means/Ward/GMM/DBSCAN) trên 631 điểm giao (`0,366 / 0,457 / 0,372 / 0,340 / 0,258`), Bootstrap 200 tỉnh (`0,874` vs Ward `0,707`) và bất biến z-score 869/869 ô. Hai dòng dưới bảng là phần đánh giá sau phân cụm, ablation và hiệu năng tính toán (lời nói ở mục kế tiếp). |
| 6 | 4:35–5:55 | Biểu đồ & bảng 63 tỉnh năm 2024: 48 Cụm 2, 8 rìa điểm cao, 5 rìa 6.1 thấp (`< 1,8791`), 2 thiếu dữ liệu. |
| 7 | 5:55–7:15 | Dịch chuyển 59 tỉnh (7 rời, 5 vào) và truy vết phép chia ô cho Lạng Sơn năm 2023 `(13, 9)` → 2024 `(12, 10)` với 12 ≥ 5. |
| 8 | 7:15–8:20 | Ridge hai đích giảm MAE trên 59 tỉnh. Khi đặt dự báo lên lưới, mô hình nhận diện 0/11 tỉnh ngoài vùng dày và bỏ sót cả 11. AUC 0,816 thuộc phân tích kịch bản sai số. Nếu thầy hỏi về phân loại, nêu macro-F1 CV 0,524 của C3 và 0,486 của C1, rồi giải thích giới hạn của nhãn STING. |
| 9 | 8:20–9:30 | Hồi quy 17 cấu hình `6.1`: cơ chế AR(1) (0,2679), sai phân `Δ6.1` Ridge (CV `0,2732`), `VIF = 3,76–5,00`, `Wilcoxon p = 0,01939` & `CR1 63 tỉnh p = 0,00191` (`lag-1 r₁ = −0,153, p = 0,0108`), `Conformal 90%` phủ `94,9%` (giả định hoán đổi, precision `4/28`, `Rolling W2` thu hẹp `0,2437`), `W7 EN 0,0589` & `E3` thắng 4/6 năm. |
| 10 | 9:30–10:40 | Điểm nghẽn lưới đều (`PCA k=1`, `8D 60,5%`, `16^d` `24,1%→100%`, `0/28` cặp `≤90%`); `QuantileSTING` hạ nhiễu 8D còn `44,7%` (`Silh +0,161`, tách riêng `mc=5` time-split phủ `42,6%`), `8D sàng lọc mc=7` tách `k=4` phủ `60,7%` 2024, `CLIQUE 5D/4D` (`59% / 87,4%`), `Exp E query_top_down` (cắt `79,6–82,8%` lá) và lý do giữ `2D 3/4/5/2`. |
| 11 | 10:40–11:25 | PCI có 747 dòng trong kiểm định Kruskal–Wallis bốn nhóm và 726 dòng trong so sánh Cụm 2 với nhãn `−1` (Year-FE CR1, `p = 0,7007`). Wald đồng thời bốn nhóm sau hiệu chỉnh năm cho `F = 0,1586`, `p = 0,9237`. Hai kết quả đã hiệu chỉnh đều chưa đủ bằng chứng khác biệt PCI ở mức 5%. |
| 12 | 11:25–12:35 | Suy luận bảng `FWL + CR1 + WCR Bootstrap (B=1.999) + TWFE`: `8D Quantile mc=7` đạt CR1 trên PCI (`β=+1,561, p=0,0156, WCR=0,0185`), Holm nội họ `0,0468`, Holm 6 phép `0,0937` (chưa đạt 5%), TWFE `p=0,3420` chưa bác bỏ 0; GRDP (`p=0,075`) & Nghèo (`p=0,104`); thăm dò `117/383 BH-FDR`; `residual_ridge` chưa phát hiện tự tương quan 5% (`I = −0,0431, p = 0,7930`). |
| 13 | 12:35–13:30 | Thống kê & nhận xét 63 tỉnh (76,2%, 12,7%, 7,9%, 3,2%), đối chiếu `2,235` vs `2,032` và `1,787` vs `1,963`, cùng `7` tỉnh trong Cụm 2 dưới mốc `6.1`. |
| 14 | 13:30–14:20 | So sánh 48 tỉnh Cụm 2 với 13 tỉnh ngoài vùng dày. Trung vị 4.2 lần lượt là 2,032 và 2,177, còn trung vị 6.1 là 1,963 và 1,889. Dưới mốc y tế nội bộ 1,8791 có 7/48 tỉnh trong Cụm 2 và 5/13 tỉnh ngoài vùng dày. Tỷ lệ dưới mốc cao hơn ở ngoài vùng dày. Xét số tỉnh, 7 trong 12 ca vẫn ở Cụm 2. Hai chênh lệch mô tả mẫu quan sát năm 2024. |
| 15 | 14:20–15:00 | Tổng kết STING 2D, dự báo, lưới đa chiều và suy luận bảng. Nêu kế hoạch chấm độc lập 16 hồ sơ đã chuẩn bị và đối chiếu địa giới, thang đo trước khi kiểm chứng trên kỳ PAPI tiếp theo. |

## Lời thuyết trình cho hai dòng mới ở slide 5

Hai dòng nằm dưới bảng đối chứng của slide 5: một dòng về đánh giá sau phân cụm, một dòng về ablation và hiệu năng. Thời lượng của phần thêm này chưa được bấm giờ. Bảng thời gian ở trên là kế hoạch luyện tập, chưa phải thời gian đã đo, nên hãy bấm giờ lại cả slide 5 và lược bớt phần Bootstrap 200 nếu cần giữ tổng 15 phút. Số liệu lấy từ `results/cluster_evaluation_metrics.csv`, `results/cluster_label_crosstab.csv`, `results/sting_ablation.csv` và `results/sting_efficiency.csv`; thời gian là số đo trên máy của nhóm.

> Dưới bảng là phần nhóm đánh giá sau khi đã phân cụm, với mỗi thuật toán được chấm trên số điểm mà chính nó gán vào cụm: Silhouette của STING là 0,361, của K-Means k = 2 là 0,445 và của DBSCAN là 0,218, khác cột Silh./631 ở trên vì cột đó tính trên cùng tập giao 631 điểm. ARI và NMI đo mức khớp với phân hoạch của STING chứ không đo độ đúng: K-Means k = 2 chỉ khớp ở ARI 0,166 và NMI 0,122, còn DBSCAN khớp ở 0,647 và 0,457 vì cả hai đều có nhãn nhiễu, với 96 trong 158 điểm ngoài vùng dày của STING cũng là nhiễu của DBSCAN. Dòng ablation cho thấy hạ ngưỡng ô dày từ 5 xuống 3 điểm đưa 50 trên 61 tỉnh vào cụm thay vì 48, còn dùng tầng 1 thì cả 61 tỉnh vào cụm nhưng 802 trong 808 quan sát lịch sử gộp thành một cụm. Về hiệu năng, trên máy của nhóm DBSCAN nhanh nhất ở mẫu nhỏ, khoảng 9,8 mili giây so với khoảng 23,9 mili giây của STING ở 808 điểm, nhưng từ 10.000 điểm STING nhanh nhất: ở một triệu điểm STING khoảng 1,6 giây còn K-Means khoảng 3,7 giây.

## Chuẩn bị demo

Chạy từ thư mục gốc dự án:

```bash
python scripts/deliverables/demo_smoke.py
python -m streamlit run app.py
```

Nếu cần kiểm tra một dòng khi hỏi đáp, mở sẵn bảng năm 2024 trên dashboard. Lọc Hà Nội để đối chiếu ô (10, 5), 3 điểm tham chiếu và điểm 6.1 = 1,686. Phiếu HTML có thể in thành một trang A4. [Hướng dẫn sử dụng](../huong-dan-dashboard-papi.md)

Nếu không chạy được ứng dụng tại phòng trình chiếu, mở [`results/stakeholder_province_summary_2024.csv`](../../results/stakeholder_province_summary_2024.csv) và [`notebooks/Nhom15_STING_PAPI.ipynb`](../../notebooks/Nhom15_STING_PAPI.ipynb) với outputs đã lưu. Không chạy lại toàn bộ pipeline khi đang thuyết trình. Xem thêm [hướng dẫn demo](../../submissions/Nhom15_STING_PAPI/DEMO.md).

## Nội dung học có giám sát dùng khi hỏi đáp slide 8

Hồi quy dự báo điểm liên tục, còn phân loại dự báo trạng thái trong/ngoài vùng dày
mà STING tạo ra. Các mô hình học phần gồm Gaussian Naive Bayes, KNN, SVM tuyến tính
và RBF, cây quyết định, Random Forest và Logistic Regression. Đọc kết quả tại
[`course_supervised_baselines.md`](../../results/course_supervised_baselines.md)
và các ma trận nhầm lẫn, với cùng dữ liệu đầu vào và các fold theo thời gian.

- Chọn mô hình bằng macro-F1 qua sáu fold expanding origin 2017–2022; giữ riêng
  mốc 2023→2024 gồm 59 tỉnh để đối chiếu.
- Naive Bayes có macro-F1 CV 0,514 và KNN 0,486. Khoảng cách 0,028 nhỏ hơn độ lệch
  fold của Naive Bayes 0,120, nên thứ hạng này chưa chứng minh mô hình vượt trội.
- Đọc macro-F1, recall từng lớp và ma trận nhầm lẫn; accuracy cao vẫn có thể bỏ
  sót toàn bộ lớp ít, như dự báo điểm Ridge ở slide 8.
- Đây là nhãn tham chiếu của mô hình, chưa phải đánh giá chất lượng quản trị do
  chuyên gia xác nhận. Hai fold cuối trùng một phần các năm đã dùng để chọn
  cấu hình STING, nên kết quả CV phân loại chưa độc lập hoàn toàn với lựa chọn nhãn.

Nhánh Ridge trên slide 8 chọn theo MAE qua sáu lượt kiểm định có đích
2018–2023. Mục 6.1 báo cáo trình bày đúng thí nghiệm hai chỉ tiêu. Kết quả
hồi quy một chỉ tiêu xem trong `results/regression_deep_analysis.md`.

## Các câu hỏi dễ nhầm và cách trả lời

**Có ba cụm thì tại sao chỉ nói về một cụm lớn?**

Ba nhãn kỹ thuật có kích thước 5, 16 và 629 trên 808 quan sát lịch sử. Hai cụm nhỏ chỉ xuất hiện trong các năm đầu và không nhận điểm năm 2024. Vì vậy dữ liệu chủ yếu tạo một vùng tập trung lớn; số nhãn không bảo đảm có ba nhóm quản trị có ý nghĩa.

**Tại sao 13 tỉnh ngoài vùng nhưng dự báo chỉ đánh giá 11?**

13 là số tỉnh ngoài vùng trong 61 tỉnh có điểm quan sát năm 2024. Dự báo cần thêm dữ liệu đầu vào năm 2023 và điểm thực tế 2024, nên chỉ đối chiếu được 59 tỉnh, trong đó 11 tỉnh ngoài vùng. Hai mẫu số phục vụ hai câu hỏi khác nhau.

**Nhãn −1 có phải lỗi dữ liệu hoặc tỉnh yếu kém?**

Nhãn −1 là kết quả của quy tắc mật độ và biên lưới. Nó khác cờ cực trị |z| > 3 và khác giá trị thiếu. Trong năm 2024, cả 13 điểm −1 đều nằm trong biên lưới. Có 12 điểm ở ô thưa và Quảng Ninh ở ô rỗng (14, 9). Tám tỉnh trong nhóm −1 thuộc phía điểm cao. Cần đọc tọa độ và nguồn dữ liệu trước khi diễn giải.

**Vì sao giữ các điểm cực trị?**

Các điểm vẫn hợp lệ theo miền dữ liệu. Xóa điểm có thể làm co biên lưới và thay đổi cách chia ô. Pipeline gắn cờ để kiểm tra, không tự xóa hoặc biến cờ đó thành nhãn cụm.

**AUC 0,816 có nghĩa dự báo đúng 81,6% không?**

Không. AUC đo khả năng xếp hạng giữa trường hợp ngoài và trong vùng trên tập đối chiếu, không phải tỷ lệ dự báo đúng. Đây là đánh giá hồi cứu một năm. Tỷ lệ kịch bản ngoài vùng chưa được hiệu chỉnh thành xác suất, và dự báo điểm thực tế bỏ sót cả 11 trường hợp ngoài vùng.

**STING có tốt hơn K-means không?**

Chưa có cơ sở kết luận tổng quát. K-means k = 2 có silhouette cao hơn trên cùng 631 điểm giao. Trên 808 điểm gốc, K-means k = 2 có Silhouette 0,445 so với 0,361 của STING nhưng ARI với phân hoạch STING chỉ 0,166 và NMI 0,122, vì K-means không có nhãn nhiễu. DBSCAN có ARI 0,647 và NMI 0,457 vì 96 trong 158 điểm ngoài vùng dày của STING cũng là nhiễu của DBSCAN. ARI và NMI ở đây đo mức khớp với phân hoạch STING dùng làm chuẩn đối chiếu, không đo độ đúng. STING có ưu điểm truy vết qua ô và ngưỡng đếm, nhưng hình học cụm và ý nghĩa sử dụng cần đánh giá riêng. ARI 0,950 chỉ là kiểm chứng trên bộ giả lập có nhãn tham chiếu.

**Kiểm định nguồn ngoài có chứng minh quan hệ nhân quả không?**

Các nguồn ngoài hỗ trợ đối chiếu mô tả. Nhiều quan sát thuộc cùng tỉnh qua các năm nên nhóm kiểm soát năm và dùng sai số gộp theo tỉnh. So sánh PCI giữa Cụm 2 và nhãn `−1` cho `p CR1 = 0,7007`. Kiểm định Wald đồng thời bốn nhóm cho `p = 0,9237`. Với **8D Quantile mc=7**, Holm nội họ là `0,0468`, còn Holm của 6 phép chính (`0,0937`) và TWFE (`0,3420`) chưa đạt ngưỡng 5%. [Kết quả suy luận bảng](../../results/panel_inference.md)

**8D Quantile tách được 4 cụm và kiểm định FDR đa chiều kết luận gì thêm?**

Trên `m = 383` phép thử sàng lọc thăm dò từ `high_dim_sting_subspaces.csv` (`223` bộ đặc trưng PCI), hiệu chỉnh đa kiểm định giữ lại **`117` BH-FDR 5%** (`68` BY-FDR, `34` Holm FWER), đồng thời chẩn đoán không gian 2024 cho thấy phần dư Ridge chưa phát hiện tự tương quan không gian ở ngưỡng 5% (`Moran's I = -0,0431, p = 0,7930`, hoán vị quanh `E[I]`). Tuy vậy, STING 2D `3/4/5/2` vẫn là cấu hình bàn giao chính vì chia quantile trên lưới mịn `2D 16×16` làm vỡ lõi lên `49,0%` nhiễu.

**Vì sao 8D lưới đều nhiễu 60,5% và PCA(2) chỉ còn 1 cụm; mở rộng STING đa chiều xử lý thế nào và có thay bản 2D không?**

Lưới đều mịn `16^d` bùng nổ số ô theo số chiều (`24,1% → 93,9%` ở `d=3` → `100%` ở `d=4`) nên các quan sát bị loãng thành nhiễu, còn `PCA(2)` trên `9×9` chỉ giữ `63,2%` phương sai nên gom vào `1` lõi. Mở rộng [`high_dim_sting.md`](../../results/high_dim_sting.md) giữ chống rò rỉ `<= 2023` và bổ sung hai hướng: (1) `Subspace CLIQUE` tìm không gian con dày từ dưới lên đến `5D` (`41,0%` phủ) và `4D Quantile` (`Silhouette 0,772`, `PCI_dm p = 6,99e-6`); (2) `QuantileSTING` chia ô theo phân vị kết hợp ngưỡng hiệu chuẩn `n/res^d`, hạ nhiễu `8D d1–d8` từ `60,5%` xuống `44,7%` (`Silh. +0,161`) và tách `k=4` trên 8 tiểu chỉ tiêu (phủ `56,6%` train / `60,7%` năm 2024, `PCI_dm p = 0,0005`, vẫn giữ `k=3` sau chuẩn hóa `within-year z`). Ngược lại, trên lưới mịn `2D 16×16` (`4.2, 6.1`), chia quantile cắt vụn vùng lõi (`49,0%` nhiễu vs `19,6%` lưới đều), nên cấu hình chính `2D 3/4/5/2` vẫn giữ nguyên làm chuẩn bàn giao 63 tỉnh.

Ghi người trình bày, thời gian đo được và điểm cần sửa vào [nhật ký luyện tập](rehearsal_log.md). Các câu hỏi chuyên sâu nằm trong [Q&A cuối kỳ](qa_final.md), [Q&A giữa kỳ](qa_midterm.md) và [khái niệm môn học](qa_course_concepts.md).
