# Kịch bản thuyết trình 12 slide STING và PAPI

Dùng [PowerPoint cuối kỳ](../../slides/Nhom15_STING_PAPI.pptx) cho 15 phút trình bày và 5 phút hỏi đáp. Ghi chú trang 8 và 10 có kết quả mở rộng để trả lời khi cần.

Các kết quả chính cần phân biệt xuyên suốt bài nói:

| Phạm vi | Mẫu số | Ý nghĩa |
|---|---:|---|
| Panel gốc | 882 tỉnh–năm | 63 tỉnh × 14 năm, giữ cả dòng thiếu |
| Mẫu đủ hai đặc trưng toàn kỳ | 869 | Thí nghiệm mô tả 2011–2024 và kiểm tra bất biến z-score |
| Lưới tham chiếu | 808 | Fit trên các năm 2011–2023 |
| Quan sát đủ hai đặc trưng năm 2024 | 61 | Gán điểm đã quan sát lên lưới cố định, 48 trong vùng dày, 12 ở ô thưa và 1 ở ô rỗng |
| Mẫu giao 2023–2024 / đánh giá dự báo | 59 | Có dữ liệu đối chiếu, gồm 11 tỉnh ngoài vùng dày |
| Bảng mô tả bàn giao | 63 | Bao gồm cả 2 tỉnh thiếu dữ liệu, không gán thiếu thành nhiễu |

## Lời trình bày theo slide

**1 · Mở đầu (0:00–0:30)**

Thưa thầy và các bạn, nhóm 15 dùng STING để tìm những vùng tập trung nhiều quan sát PAPI. Nhóm đặt một câu hỏi cụ thể. Khi một tỉnh rời vùng dày, liệu cả hai điểm quản trị có giảm?

**2 · Dữ liệu (0:30–1:45)**

Mỗi dòng là một tỉnh trong một năm. Trục ngang đo kiểm soát tham nhũng trong cung ứng dịch vụ công, trục dọc đo y tế công lập. Trong 882 dòng, 869 dòng đủ hai điểm. Nhóm dùng 808 dòng đến hết 2023 để dựng lưới rồi đặt 61 quan sát năm 2024 lên lưới đó.

**3 · Cách tạo cụm (1:45–3:15)**

Trong bài gốc, tác giả lọc ô theo câu hỏi truy vấn rồi mở rộng vùng bằng BFS dựa vào mật độ lân cận. Nhóm giữ cách gộp thống kê từ ô con lên ô cha. Để phân cụm PAPI, nhóm chọn ô theo số điểm và dùng DFS nối các ô chung cạnh. Cùng đồ thị thì hai cách duyệt cho cùng cụm. Điều làm thay đổi kết quả là ngưỡng và cách nối ô.

Bắt đầu từ góc trái dưới, ta đánh số ô theo cột và hàng, từ 0. Ô (0, 2) ở góc trái trên có 4 điểm. Ô (1, 2) bên cạnh có 3 điểm. Cả hai đều đạt ngưỡng minh họa là 3. DFS đưa ô thứ hai vào ngăn xếp rồi lấy ra để xét tiếp. Khi ngăn xếp rỗng, cụm đầu kết thúc với 7 điểm. Ta bắt đầu cụm mới ở (2, 0), đi lên (2, 1) và cũng có 7 điểm. Hai cụm chỉ chạm góc nên vẫn tách riêng. Một điểm ở ô thưa nhận nhãn −1. Với PAPI, nhóm áp dụng cùng cách nối cạnh trên lưới 16 × 16 với ngưỡng 5.

**4 · Phân bố lịch sử (3:15–4:15)**

Trong 808 quan sát có 158 điểm ngoài vùng dày. Cụm 2 chiếm 629 trên 650 điểm được gán cụm. Tỷ lệ 96,8% dùng mẫu số 650. Một tỉnh có thể xuất hiện nhiều năm, nên đây là số lượt quan sát.

**5 · Đối chứng (4:15–5:45)**

Để so sánh công bằng, nhóm tính Silhouette trên 631 điểm chung. K-Means đạt 0,457 và STING đạt 0,366. Điểm mạnh của STING trong bài này là có thể chỉ ra ô nào chứa một tỉnh và có bao nhiêu quan sát lịch sử ở đó. Khi hạ ngưỡng từ 5 xuống 3, số tỉnh vào vùng dày tăng từ 48 lên 50. Điều này dẫn đến câu hỏi về độ nhạy.

**6 · Năm 2024 (5:45–7:00)**

Biểu đồ có 61 điểm, còn bảng giữ cả 63 tỉnh. Trong 13 tỉnh ngoài vùng dày, 8 tỉnh ở phía điểm cao và 5 tỉnh có điểm y tế dưới mốc nội bộ. Hai tỉnh thiếu dữ liệu được ghi riêng. Bốn dòng trong bảng là nhóm mô tả sau phân cụm.

**7 · Lạng Sơn (7:00–8:30)**

Trong 59 tỉnh có đủ hai năm, 7 tỉnh đi ra và 5 tỉnh đi vào vùng dày. Lạng Sơn chuyển từ ô có 2 quan sát sang ô có 12 quan sát. Chỉ tiêu 4.2 giảm từ 2,140 xuống 2,073 trong khi 6.1 tăng từ 1,892 lên 1,960. Trạng thái đổi vì ô mới vượt ngưỡng 5.

**8 · Thay đổi điểm (8:30–10:00)**

Nhóm lấy điểm 2024 trừ điểm 2023 của từng tỉnh rồi mới tính trung vị theo nhóm. Trong 7 tỉnh rời Cụm 2, có 4 tỉnh tăng cả hai điểm. Theo chiều ngược lại, một tỉnh vào cụm dù cả hai điểm giảm. Vì vậy, muốn biết chiều thay đổi, ta phải đọc điểm gốc.

**9 · Nối góc và đếm phần ô cắt biên (10:00–11:00)**

Nhìn bên trái, ô dưới cùng bên trái có tọa độ (5, 4). Ô cam có 5 điểm chạm góc với ô 7 điểm. Ô xanh phía dưới có 6 điểm cũng chạm góc với ô 6 điểm phía trên bên phải. Nếu nối cả góc, hai cụm nhỏ nhập vào cụm lớn. Số ô dày vẫn là 56 và số điểm trong cụm vẫn là 650.

Bên phải, vùng truy vấn ở tâm chứa 190 điểm. Chỉ đếm các ô nằm trọn thì được 108. Ước lượng thêm phần ô bị cắt cho khoảng 187 điểm. Trên 200 vùng có dữ liệu, sai số tuyệt đối trung bình giảm từ khoảng 39 xuống 2,7 điểm. Tuy vậy, có 71 vùng bị đếm thừa. Khi cần số chính xác, ta phải kiểm tra từng điểm trong các ô bị cắt.

**10 · Độ nhạy theo tỉnh (11:00–12:45)**

Khi thử 16 vị trí lưới, 41 tỉnh luôn ở trong và 8 tỉnh luôn ở ngoài. Biểu đồ chỉ vẽ 12 tỉnh đổi trạng thái. Ví dụ, Đồng Nai ở trong 8 lần. Ở phép thử riêng, nhóm bỏ toàn bộ lịch sử từng tỉnh rồi dựng lại lưới với cùng cấu hình. Chỉ Đồng Nai đổi trạng thái. Hai phép thử tác động vào hai yếu tố khác nhau là vị trí đường chia và dữ liệu dựng lưới.

**11 · Thống kê PAPI (12:45–14:00)**

Nhóm ngoài vùng dày có trung vị 4.2 cao hơn nhưng trung vị 6.1 thấp hơn. Tỷ lệ dưới mốc y tế nội bộ là 5/13 so với 7/48. Dù tỷ lệ trong Cụm 2 thấp hơn, cụm này vẫn có 7 trong 12 tỉnh dưới mốc. Chỉ nhìn nhãn −1 sẽ bỏ qua cả 7 tỉnh đó.

**12 · Kết luận (14:00–15:00)**

Có 48 trong 61 tỉnh đủ điểm thuộc Cụm 2. Có 4 trong 7 tỉnh rời cụm vẫn tăng cả hai điểm. Có 49 trong 61 tỉnh giữ trạng thái ở cả 16 vị trí lưới. STING giúp tìm vùng tập trung. Để hiểu một tỉnh cụ thể, nhóm đối chiếu thêm điểm từng năm và độ nhạy của ô. Nhóm cảm ơn thầy và các bạn, xin nhận câu hỏi.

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
  sót toàn bộ lớp ít, như dự báo điểm Ridge trong ghi chú slide 8.
- Đây là nhãn tham chiếu của mô hình, chưa phải đánh giá chất lượng quản trị do
  chuyên gia xác nhận. Hai fold cuối trùng một phần các năm đã dùng để chọn
  cấu hình STING, nên kết quả CV phân loại chưa độc lập hoàn toàn với lựa chọn nhãn.

Mô hình dự báo nhận diện 0/11 tỉnh ngoài vùng dày. Nhánh Ridge trong ghi chú slide 8 chọn theo MAE qua sáu lượt kiểm định có đích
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
