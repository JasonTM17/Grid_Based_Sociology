# Kịch bản bảo vệ STING và PAPI · Nhóm 15

[Luyện tập ngoại tuyến](Luyen_thuyet_trinh_STING_PAPI.html) · [PowerPoint 12 slide](../../slides/Nhom15_STING_PAPI.pptx) · [Báo cáo Word](../Nhom15_BaoCao_STING_PAPI.docx) · [Hỏi đáp STING](#hoi-dap-sting) · [Demo dự phòng](#demo)

**15 phút trình bày, 5 phút hỏi đáp.** Chữ nghiêng là thao tác chỉ hình hoặc gợi ý dừng. Khi tập, đọc các đoạn văn và dành thời gian cho người nghe nhìn bảng. Nếu chia đôi bài, người thứ nhất trình bày slide 1–6, người thứ hai tiếp từ ví dụ Lạng Sơn ở slide 7.

**Ba mốc để canh giờ** · [Slide 3](#s03) bắt đầu lúc 01:45 · [Slide 7](#s07) lúc 07:00 · [Slide 9](#s09) lúc 09:40. Nếu chậm, rút phần so sánh tốc độ ở slide 5 và phép tính tứ phân vị ở slide 11. Giữ ví dụ DFS, Lạng Sơn và hai cặp ô chéo.

| Khi thầy hỏi về mẫu số | Cách nhớ |
|---|---|
| 882 và 869 | 63 tỉnh × 14 năm. Có 13 dòng thiếu ít nhất một trong hai chỉ tiêu. |
| 808 và 61 | 869 dòng đủ điểm gồm 808 dòng lịch sử dựng lưới và 61 dòng năm 2024 để gán nhãn. |
| 650 và 629 | 650 điểm lịch sử vào một trong ba cụm. Riêng Cụm 2 có 629 điểm. |
| 63, 61 và 59 | Bảng mô tả đủ 63 tỉnh, 61 tỉnh có điểm năm 2024, 59 tỉnh có đủ điểm cả hai năm 2023–2024. |

## Lời trình bày theo slide

<a id="s01"></a>
### 1. Phân cụm dựa trên lưới STING
**00:00–00:30** · *Nhìn người nghe. Dừng một nhịp sau câu hỏi.*

Thưa thầy và các bạn, chúng em là nhóm 15. Nếu cả hai điểm PAPI của một tỉnh cùng tăng, tỉnh đó có thể rời cụm hay không?

Để trả lời, nhóm em dùng STING để xem những cặp điểm nào thường xuất hiện cùng nhau trong 14 năm. Sau đó, nhóm theo dõi từng tỉnh trên cùng một lưới để xem khi nào nhãn thay đổi.

<a id="s02"></a>
### 2. Từ 882 quan sát PAPI đến lưới tham chiếu
**00:30–01:45** · *Chỉ hai chỉ tiêu bên trái, sau đó lần theo các năm bên phải.*

Mỗi điểm trên lưới là một tỉnh trong một năm. Trục ngang là chỉ tiêu 4.2, kiểm soát tham nhũng trong cung ứng dịch vụ công. Trục dọc là 6.1, y tế công lập. Hai tỉnh cách xa nhau về địa lý vẫn có thể nằm cạnh nhau trên lưới điểm này.

Với 63 tỉnh qua 14 năm, nhóm có 882 dòng. Sau khi kiểm tra dữ liệu, 869 dòng đủ cả hai điểm. Nhóm giữ các dòng thiếu để thống kê và chỉ đưa những cặp đủ điểm lên lưới.

Nhóm thử cấu hình bằng dữ liệu đến hết 2020, rồi dùng hai năm 2021 và 2022 để chọn. Sau khi chốt, nhóm dựng lại lưới từ 808 quan sát đến hết 2023. Có 61 tỉnh đủ điểm năm 2024. Ta đặt từng điểm mới lên lưới đã dựng, giữ nguyên cách chuẩn hóa và các đường chia ô.

<a id="s03"></a>
### 3. STING tạo cụm từ những ô nào?
**01:45–03:45** · *Bắt đầu ở cột trái. Khi chuyển sang ví dụ, chỉ hai ô hàng trên rồi hai ô cột phải.*

STING viết tắt của Statistical Information Grid, nghĩa là lưới thông tin thống kê. Trong bài năm 1997, Wang, Yang và Muntz chia không gian thành các ô nhiều mức. Thống kê được tính ở ô nhỏ rồi gộp lên ô lớn. Khi có truy vấn, tác giả đi từ trên xuống, dùng khoảng tin cậy hoặc khoảng ước lượng để giữ những ô có thể liên quan, rồi dùng BFS, tức duyệt theo chiều rộng, để tìm vùng đạt yêu cầu mật độ.

Nhóm em giữ cách tổ chức lưới và gộp thống kê. Để phân cụm PAPI, nhóm đặt một quy tắc cụ thể. Trên lưới 16 × 16, ô có ít nhất 5 quan sát lịch sử là ô dày. Hai ô dày có chung cạnh thì được nối. Nhóm dùng DFS, tức duyệt theo chiều sâu, để tìm hết các ô nối được với nhau.

*Mời người nghe nhìn lưới 3 × 3. Nhấn rõ ngưỡng 3 chỉ dùng cho ví dụ này.*

Ô trên cùng bên trái có 4 điểm. Ô kế bên có 3 điểm. DFS đi từ ô (0, 2) sang (1, 2). Hết ô chờ xét, ta có cụm đầu gồm 7 điểm. Bắt đầu lại từ ô (2, 0), đi lên (2, 1), ta có cụm thứ hai cũng gồm 7 điểm. Hai vùng chỉ chạm góc nên vẫn tách riêng. Điểm lẻ ở ô có số 1 nhận nhãn âm một.

Vậy khi áp dụng ngưỡng 5 vào dữ liệu PAPI, ba cụm thực tế lớn đến đâu?

<a id="s04"></a>
### 4. Một cụm lớn chiếm ưu thế trong dữ liệu lịch sử
**03:45–04:40** · *Chỉ lần lượt thanh Cụm 2, hai thanh ngắn và thanh −1.*

Trong 808 lượt quan sát, có 158 điểm ở ngoài vùng dày. Còn 650 điểm thuộc ba cụm, lần lượt có 5, 16 và 629 điểm. Vì vậy, tỷ lệ 96,8% trên màn hình được tính bằng 629 chia cho 650.

Cả 63 tỉnh đều từng vào Cụm 2 ở ít nhất một năm. Hai cụm nhỏ chỉ xuất hiện đến năm 2015 và 2018. Vì thế, ý nghĩa chính ở đây là một vùng tập trung rất lớn trong lịch sử. Mã cụm chỉ giúp ta theo dõi vùng đó qua các năm.

<a id="s05"></a>
### 5. So sánh STING với bốn cách phân cụm khác
**04:40–06:00** · *Chỉ cột Silh. / 631. Chọn hai dòng STING và K-Means để so, không đọc cả bảng.*

Nhóm cùng thử năm phương pháp trên 808 điểm. STING và DBSCAN có thể để một số điểm ngoài cụm. Để so trên cùng mẫu, nhóm lấy 631 điểm mà cả hai phương pháp đều gán vào cụm. Trên mẫu này, Silhouette của K-Means là 0,457, cao hơn mức 0,366 của STING.

Ở đoạn dưới, nhóm tính riêng trên tập điểm được mỗi phương pháp gán vào cụm. Vì mẫu thay đổi, Silhouette của STING là 0,361. Trong hai đối chứng bên dưới, cách chia của DBSCAN gần STING hơn. Mức khớp này cho biết hai cách chia giống nhau đến đâu.

Nhóm giữ STING vì có thể giải thích nhãn từng tỉnh bằng vị trí ô và số điểm trong ô. Khi hạ ngưỡng từ 5 xuống 3, số tỉnh năm 2024 vào cụm tăng từ 48 lên 50. Về tốc độ, DBSCAN nhanh nhất ở 808 điểm. Trong các lần đo của nhóm, STING nhanh nhất từ 10.000 điểm.

<a id="s06"></a>
### 6. Quan sát 2024 và bảng mô tả 63 tỉnh
**06:00–07:00** · *Chỉ hình tròn, hình thoi, hình vuông rồi dòng cuối bảng.*

Biểu đồ có 61 điểm vì hai tỉnh thiếu dữ liệu. Trong đó, 48 tỉnh thuộc Cụm 2. Có 12 tỉnh rơi vào ô thưa và một tỉnh vào ô rỗng. Cả 13 tỉnh này nhận nhãn âm một.

Trong bảng, nhóm vẫn giữ đủ 63 tỉnh. Vì vậy, 48 chia 63 cho ra 76,2%. Nhóm tách 13 tỉnh ngoài vùng dày thành 8 tỉnh phía điểm cao và 5 tỉnh có điểm y tế dưới mốc nội bộ. Đây là cách mô tả sau phân cụm. Hai tỉnh thiếu dữ liệu được ghi riêng.

Để hiểu rõ một tỉnh chuyển từ ngoài vào trong như thế nào, mời thầy và các bạn xem trường hợp Lạng Sơn.

<a id="s07"></a>
### 7. Dịch chuyển 2023–2024 trên cùng lưới
**07:00–08:35** · *Đọc hàng là năm 2023, cột là năm 2024. Sau đó chỉ ô và số điểm tham chiếu bên phải.*

Có 59 tỉnh đủ cả hai chỉ tiêu trong hai năm. Trong số này, 43 tỉnh vẫn ở trong, 4 tỉnh vẫn ở ngoài, 7 tỉnh đi ra và 5 tỉnh đi vào. Lạng Sơn là một trong năm tỉnh đi vào.

Năm 2023, điểm 4.2 và 6.1 của Lạng Sơn lần lượt là 2,140 và 1,892. Hai điểm này đặt tỉnh vào ô (13, 9). Ô đó có 2 quan sát lịch sử, dưới ngưỡng 5.

Sang năm 2024, điểm 4.2 giảm còn 2,073, còn điểm y tế tăng lên 1,960. Để tính chỉ số cột, ta lấy 2,073 trừ cận dưới 1,175, chia cho bề rộng ô khoảng 0,0738 rồi lấy phần nguyên, được 12. Làm tương tự với trục y tế, ta được hàng 10.

*Chỉ riêng hai số 12 ở dòng 2024.*

Số 12 trong tọa độ là chỉ số cột. Số 12 ở cột cuối là số quan sát lịch sử trong ô mới. Ô này đủ dày và thuộc Cụm 2. Lạng Sơn đã đổi ô trên cùng một lưới.

<a id="s08"></a>
### 8. Rời Cụm 2 có đồng nghĩa với giảm điểm?
**08:35–09:40** · *Chỉ hàng thứ hai, cột “Cả hai tăng”. Dừng ở 4/7.*

Bây giờ em xin quay lại câu hỏi mở đầu. Một tỉnh hoàn toàn có thể tăng cả hai điểm mà vẫn rời cụm. Trong 7 tỉnh đi ra, 4 tỉnh tăng cả hai chỉ tiêu và không có tỉnh nào giảm cả hai.

Nhóm lấy điểm năm 2024 trừ điểm năm 2023 của từng tỉnh trước, sau đó mới tính trung vị của các chênh lệch. Ở hàng này, hai trung vị đều dương. Theo chiều ngược lại, có một tỉnh vào Cụm 2 dù cả hai điểm đều giảm.

Nhãn cụm cho biết cặp điểm mới nằm ở vùng tập trung hay vùng thưa. Muốn biết điểm tăng hay giảm, ta phải xem lại từng chỉ tiêu. Tiếp theo, nhóm thử thay đổi chính quy tắc nối ô.

<a id="s09"></a>
### 9. Nối thêm góc và đếm phần ô cắt biên
**09:40–11:30** · *Nói xong thử nghiệm bên trái mới chuyển sang bên phải.*

Ở bên trái, nhóm giữ nguyên 808 điểm, lưới 16 × 16 và ngưỡng 5. Thay đổi duy nhất là cho phép nối cả ô chạm góc. Ô trái dưới của phần phóng to có tọa độ (5, 4).

*Chỉ từ ô cam số 5 lên ô số 7, rồi từ ô xanh số 6 dưới cùng lên ô số 6 bên phải.*

Cặp (5, 6) và (6, 7) nối Cụm 0 với Cụm 2. Cặp (6, 4) và (7, 5) nối Cụm 1 với Cụm 2. Nhờ hai kết nối này, ba cụm nhập thành một. Ta vẫn có 56 ô dày chứa 650 điểm. Điều thay đổi là các ô nào đi tới được nhau.

Bên phải là một câu hỏi khác. Nếu vẽ một hình chữ nhật cắt ngang các ô, làm sao đếm số điểm bên trong? Quét từng điểm cho kết quả đúng là 190. Chỉ cộng ô nằm trọn thì được 108. Ước lượng thêm phần ô bị cắt cho khoảng 187 điểm.

Trên 200 vùng có dữ liệu, sai số tuyệt đối trung bình giảm từ khoảng 39 xuống 2,7 điểm mỗi vùng. Tuy nhiên, 71 vùng bị đếm thừa. Khi cần con số chính xác, nhóm phải kiểm tra từng điểm trong các ô bị cắt. Phép thử này được làm riêng, nên nhãn các tỉnh vẫn giữ nguyên.

<a id="s10"></a>
### 10. Tỉnh nào đổi trạng thái khi dịch lưới?
**11:30–12:45** · *Chỉ bảng bên phải trước, sau đó tìm thanh Đồng Nai bên trái.*

Ở slide trước nhóm đổi cách nối. Bây giờ nhóm giữ quy tắc chung cạnh và dịch vị trí đường chia. Trên mỗi trục có bốn vị trí, kết hợp thành 16 cách đặt lưới, tính cả vị trí ban đầu.

Trong 61 tỉnh đủ điểm, 41 tỉnh luôn ở trong và 8 tỉnh luôn ở ngoài. Còn 12 tỉnh đổi trạng thái ít nhất một lần, nên biểu đồ bên trái chỉ vẽ 12 tỉnh này. Đồng Nai nằm trong vùng dày ở 8 trên 16 vị trí. Con số đó cho thấy nhãn nhạy với vạch chia.

Ở phép thử thứ hai, nhóm lần lượt bỏ lịch sử của từng tỉnh, dựng lại lưới từ 62 tỉnh còn lại rồi gán điểm năm 2024 của tỉnh vừa bỏ. Có 60 trên 61 tỉnh giữ trạng thái. Riêng Đồng Nai chuyển ra ngoài. Đây là trường hợp cần xem kỹ trước khi diễn giải.

<a id="s11"></a>
### 11. Thống kê 4.2 và 6.1 theo nhóm tỉnh
**12:45–14:00** · *So hai cột trung vị. Chuyển sang hai thanh phía dưới và đọc cả tử số lẫn mẫu số.*

Nhóm quay về lưới ban đầu. So với 48 tỉnh trong Cụm 2, nhóm 13 tỉnh ngoài vùng dày có trung vị 4.2 cao hơn, còn trung vị y tế thấp hơn. Riêng y tế, hai mức lần lượt là 1,963 trong cụm và 1,889 ngoài cụm.

Nhóm dùng mốc nội bộ 1,8791 để xem các tỉnh có điểm y tế thấp. Mốc này được tính từ tứ phân vị thứ nhất trừ đi nửa khoảng tứ phân vị của 48 tỉnh trong cụm.

Ở ngoài vùng dày có 5 trên 13 tỉnh dưới mốc, tương ứng 38,5%. Trong cụm chỉ có 14,6%, nhưng vì nhóm này lớn nên có tới 7 tỉnh dưới mốc. Nếu chỉ xem các tỉnh nhận nhãn âm một, ta sẽ bỏ qua 7 trong 12 trường hợp cần xem thêm.

<a id="s12"></a>
### 12. Kết luận từ lưới STING trên dữ liệu PAPI
**14:00–15:00** · *Chỉ lần lượt ba con số lớn. Kết thúc bằng câu trả lời cho câu hỏi mở đầu.*

Nhóm em xin kết lại bằng ba kết quả. Thứ nhất, 48 trong 61 tỉnh đủ điểm năm 2024 thuộc Cụm 2. Đây là vùng có nhiều quan sát lịch sử tập trung.

Thứ hai, 4 trong 7 tỉnh rời cụm vẫn tăng cả hai điểm. Vì vậy, khi đánh giá một tỉnh, cần nhìn cả hướng thay đổi của từng chỉ tiêu.

Thứ ba, 49 trong 61 tỉnh giữ trạng thái qua cả 16 vị trí lưới. Với 12 tỉnh còn lại, nhóm cần xem thêm số điểm trong ô và khoảng cách tới đường chia.

Điều nhóm muốn nhấn mạnh là mỗi nhãn đều có thể truy lại đến một ô cụ thể. Đó cũng là cách nhóm giải thích được trường hợp Lạng Sơn. Nhóm em cảm ơn thầy và các bạn. Chúng em xin nhận câu hỏi.

<a id="hoi-dap-sting"></a>
## Hỏi đáp STING gốc và STING của nhóm

**Nếu chỉ còn 5 phút ôn, ưu tiên câu 1, 4, 6, 8 và 10.** Khi trả lời, nói phần đầu trước. Dùng dòng in nghiêng khi thầy yêu cầu giải thích kỹ hoặc chứng minh bằng số liệu.

### 1. Nhóm có cài đặt đúng nguyên bản STING năm 1997 không?

Thưa thầy, nhóm em triển khai một biến thể dựa trên STING. Nhóm giữ lưới phân cấp và cách gộp thống kê từ ô con lên ô cha. Bài gốc tìm vùng thỏa điều kiện truy vấn. Nhóm đặt ngưỡng số điểm, nối ô chung cạnh rồi dùng lưới lịch sử để gán nhãn cho năm sau.

*Chỉ slide 3. Nêu ba quyết định của nhóm gồm lưới 16 × 16, ngưỡng 5 và nối cạnh. Bảng 1 ở mục 2.3 của báo cáo đối chiếu sáu khía cạnh.*

### 2. Bài gốc chọn ô liên quan bằng cách nào? Ô liên quan có giống ô dày không?

Bài gốc xét điều kiện người dùng hỏi. Ví dụ, cần tìm một vùng có mật độ đủ lớn và có đủ tỷ lệ đối tượng thỏa một khoảng giá trị. Tác giả dùng thống kê ô để ước lượng tỷ lệ đó. Nếu ngay cả cận trên cũng quá thấp thì có thể loại nhánh. Trong bài PAPI, ô dày được chọn theo số quan sát lịch sử trong ô.

*Ví dụ một ô có 20 điểm sẽ qua ngưỡng 5 của nhóm. Với truy vấn của bài gốc, 20 điểm vẫn chưa đủ thông tin để kết luận vì còn phải xét thuộc tính mà người dùng yêu cầu.*

### 3. Nhóm giữ phần nào của lưới phân cấp? Tại sao vừa nói đi lên vừa nói đi xuống?

Khi dựng lưới, nhóm tính thống kê ở ô nhỏ rồi gộp lên ô cha. Khi truy vấn, nhóm đi từ ô lớn xuống các ô con còn khả năng giao với vùng hỏi. Hai hướng này phục vụ hai bước khác nhau. Riêng lúc phân cụm PAPI, nhóm lấy trực tiếp các ô đạt ngưỡng ở tầng 16 × 16.

*Ba mức là 1 × 1, 4 × 4 và 16 × 16. Mỗi lần chia, mỗi trục tách thành 4 khoảng nên một ô cha có tối đa 16 ô con. Nếu hai ô con có 2 và 8 điểm, trung bình của ô cha phải tính theo trọng số 2 và 8.*

### 4. Tác giả dùng BFS, nhóm dùng DFS. Đổi cách duyệt có làm đổi số cụm không?

Nếu giữ cùng tập ô và cùng quan hệ nối thì số cụm giữ nguyên. BFS dùng hàng đợi, DFS dùng ngăn xếp. Hai cách có thể thăm các ô theo thứ tự khác nhau nhưng đều đi hết phần liên thông. Bài gốc còn xét mật độ trung bình trong lân cận. Nhóm em chọn ô theo ngưỡng đếm rồi nối cạnh.

*Chỉ slide 9. Ba cụm nhập thành một khi thêm hai kết nối chéo. Nếu vẫn nối cạnh rồi chỉ thay DFS bằng BFS thì vẫn có ba cụm. Mã số gán cho từng cụm có thể phụ thuộc thứ tự duyệt.*

### 5. Nếu chỉ đếm điểm theo ô thì khác gì lập bảng tần số hai chiều?

Bảng tần số cho biết mỗi ô có bao nhiêu điểm. Để tạo cụm, nhóm còn xác định ô dày và tìm những ô dày đi tới được nhau qua các cạnh. Hai ô xa nhau vẫn cùng cụm nếu có một chuỗi ô dày nối giữa chúng. Nhóm lưu thống kê nhiều tầng để phục vụ thêm truy vấn vùng.

*Chỉ slide 3. Bốn ô đạt ngưỡng tạo hai cụm, mỗi cụm 7 điểm. Số ô dày và số cụm là hai đại lượng khác nhau.*

### 6. Vì sao nhóm chọn ngưỡng 5 nếu ngưỡng 3 có điểm thử cao hơn?

Ngưỡng 5 đứng đầu trong tập cấu hình dò ban đầu sau khi lọc, với điểm 0,6213. Trên lưới 16 × 16, lượt dò đó chỉ thử ngưỡng 5 và 8. Khi thử bổ sung ngưỡng 3 trên cùng cặp chỉ tiêu, nhóm thu được 0,6811, cao hơn. Nhóm giữ cấu hình đã chốt để báo cáo nhất quán và ghi nhận giới hạn của phạm vi dò.

*Trên 121 điểm kiểm tra năm 2021–2022, độ phủ của ngưỡng 3, 5, 8 lần lượt là 106, 103, 83 điểm. Không thể kết luận 5 tối ưu toàn cục. Muốn chọn lại, cần mở rộng tập ứng viên từ đầu và dành một giai đoạn độc lập để đánh giá.*

### 7. Vì sao chia 16 × 16? Có phải tác giả quy định độ phân giải này không?

Độ phân giải là tham số nhóm chọn trên dữ liệu lịch sử. Lưới thô có thể ghép nhiều vùng, còn lưới quá mịn làm nhiều ô thiếu điểm. Nhóm dựng thử đến hết 2020, chấm trên 2021–2022, xét độ phủ, tỷ lệ ngoài cụm, mức tập trung vào cụm lớn và độ ổn định. Năm 2024 chỉ được đưa vào sau khi chốt cấu hình.

*Trên lưới lịch sử có 256 ô, gồm 119 ô rỗng, 81 ô có từ 1 đến 4 điểm và 56 ô dày. Cấu hình 3/4/5/2 lần lượt là số tầng, số khoảng chia mỗi trục ở mỗi bước, ngưỡng đếm và chỉ số tầng phân cụm tính từ 0.*

### 8. Vì sao chỉ hai cặp ô chạm góc đã làm ba cụm thành một?

Ở lưới gốc, Cụm 0 và Cụm 1 tách khỏi Cụm 2. Khi thêm kết nối chéo, cặp (5, 6) ↔ (6, 7) nối Cụm 0 với Cụm 2, cặp (6, 4) ↔ (7, 5) nối Cụm 1 với Cụm 2. Từ cụm nhỏ này có thể đi qua cụm lớn để tới cụm nhỏ kia.

*Chỉ hai góc ở slide 9. Số điểm trong cụm vẫn là 5 + 16 + 629 = 650. Cả 158 điểm ngoài vùng dày giữ nhãn −1. Trường hợp này cho thấy số cụm nhạy với cách định nghĩa lân cận.*

### 9. Hàm predict của STING có dự báo được điểm PAPI năm sau không?

Hàm này nhận một cặp điểm đã có, tìm ô rồi tra nhãn của ô trên lưới đã học. Để dự báo điểm, nhóm thử riêng hồi quy Ridge rồi mới đưa cặp điểm dự báo qua lưới. Hai bước phải được đánh giá riêng.

*Slide 8 dùng 59 tỉnh có điểm quan sát ở hai năm. Trong thí nghiệm Ridge, mô hình nhận diện 0/11 tỉnh ngoài vùng dày. Tỷ lệ trùng nhãn 48/59, tức 81,4%, bằng cách luôn chọn Cụm 2.*

### 10. Đặt confidence bằng 1 rồi, vì sao vẫn đếm thiếu? Số 187,027 nghĩa là gì?

Trong mã của nhóm, đặt tham số này bằng 1 tắt việc tỉa theo xác suất. Cách đếm mặc định vẫn chỉ cộng những ô nằm trọn trong vùng. Vì vậy, với vùng ở tâm trên slide 9, kết quả chỉ là 108 trong khi quét từng điểm cho 190. Cộng phần ước lượng ở các ô biên cho 187,027. Số lẻ xuất hiện vì ta cộng các số điểm kỳ vọng.

*Bài gốc dùng khoảng tin cậy hoặc khoảng ước lượng cho điều kiện truy vấn. Mã nhóm ước lượng xác suất theo từng trục rồi nhân lại với giả định độc lập. Khi cần kết quả chính xác, cộng các ô trọn và kiểm tra riêng từng điểm trong ô bị cắt.*

### 11. Có 71 vùng đếm thừa thì tại sao lại nói sai số giảm?

Đếm thừa chỉ xét hướng sai lệch, còn MAE xét độ lớn sai lệch. Ví dụ, nếu thực tế có 10 điểm thì ước lượng 11 thừa 1 điểm, vẫn gần hơn kết quả 6 thiếu 4 điểm. Trên 200 vùng thử có dữ liệu, MAE giảm từ 39,145 xuống 2,700 điểm mỗi vùng.

*Có 71 vùng vượt số thật, nhưng chỉ 3 vùng có sai số tuyệt đối lớn hơn cách đếm ô trọn. Đây là kết quả trên mẫu đã thử, chưa bảo đảm cho mọi vùng khác.*

### 12. Lạng Sơn vào ô (12, 10) thì vì sao có chỗ ghi 12, có chỗ ghi 17 điểm?

Slide 7 dùng lưới tham chiếu dựng từ 808 quan sát đến hết năm 2023. Ô này có 12 điểm lịch sử. Phần mô tả toàn kỳ dùng 869 quan sát đến hết năm 2024, ô cùng chỉ số có 17 điểm. Hai lưới dùng hai tập dữ liệu khác nhau. Khi so sánh chuyển trạng thái, nhóm giữ cố định lưới 808 điểm.

*Đọc đủ ba đại lượng. Tọa độ là (12, 10), số quan sát tham chiếu là 12, nhãn là Cụm 2. Không lấy 17 trừ 12 để kết luận có thêm 5 tỉnh chuyển vào.*

### 13. Có thể nói STING gốc chạy O(K) nên mô hình nhóm luôn nhanh hơn K-Means không?

Bài gốc phân tích chi phí xử lý truy vấn trên lưới đã dựng, với K là số ô tầng đáy. Tạo lưới vẫn cần đọc dữ liệu. Nếu cần truy xuất điểm để kiểm tra chính xác thì còn chi phí xử lý các điểm đó. Khi so thời gian phải nêu rõ đang đo bước nào.

*Ở slide 5, phép đo tạo nhãn cho mọi điểm cho thấy DBSCAN nhanh nhất ở 808 điểm. Trong các cỡ mẫu nhóm đã đo, STING nhanh nhất từ 10.000 điểm. Đây là kết quả thực nghiệm theo cấu hình và máy thử.*

### 14. Vậy đóng góp của nhóm nằm ở đâu? Nhóm có chứng minh đã cải tiến STING gốc không?

Đóng góp của nhóm là chuyển cơ chế lưới thống kê sang bài toán PAPI, truy vết nhãn từng tỉnh và đo độ nhạy với ngưỡng, cách nối, vị trí lưới và dữ liệu lịch sử. Nhóm chưa có thí nghiệm so trực tiếp với một bản cài đặt nguyên mẫu trên cùng truy vấn để khẳng định vượt trội.

*Dùng một dẫn chứng cụ thể. Đồng Nai vào vùng dày ở 8/16 vị trí và đổi trạng thái khi bỏ lịch sử của tỉnh. Đây là lý do cần báo cáo độ nhạy cùng với nhãn.*

### Mở đâu khi thầy yêu cầu chứng minh?

| Cần kiểm tra | Mở nhanh |
|---|---|
| STING gốc | [Wang, Yang và Muntz, VLDB 1997](https://www.vldb.org/conf/1997/P186.PDF) · Mục 3 về thống kê ô, mục 5 và Hình 2 về truy vấn, mục 6 về chi phí |
| Ví dụ DFS và Lạng Sơn | [Notebook chính](../../notebooks/Nhom15_STING_PAPI.ipynb) · Hình 1.2 và 4.1 |
| Hai góc nối cụm và 200 vùng truy vấn | [Notebook mở rộng](../../notebooks/Nhom15_STING_PAPI_MoRong.ipynb) · Hình 9.1 và 12.1 |
| Mã tạo cụm và truy vấn | [STING](../../src/sting.py) · `fit`, `cluster`, `predict`, `query_top_down` · [Phép thử](../../scripts/analysis/sting_walkthrough.py) |
| Chọn ngưỡng | [Cấu hình đã chốt](../../models/predict_config.json) · [Tập ứng viên và phép thử bổ sung](../../scripts/analysis/predict_sweep.py) · `CONFIGS` và `compare_min_counts` |
| Đếm ô ở từng tầng | [Kết quả thống kê lưới](../../results/sting_grid_anatomy.csv) · các dòng `level_stats` |

<a id="demo"></a>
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
