# DEMO.md — Hướng dẫn trình diễn trước khi thi (15′ + 5′ Q&A)

Hướng dẫn trình bày kết quả đã lưu và chạy dashboard sau khi cài đủ thư viện.
Các đường dẫn trong Mục 1 dùng cấu trúc repo đầy đủ. Khi dùng ZIP giải nén,
Word, PowerPoint và ba notebook nằm ngay ở thư mục gốc. Xem bảng đối chiếu
trong `HUONG_DAN.txt`. Tài liệu ôn tập và các ứng viên mô hình vẫn nằm trên repo.

## 0. Một lệnh kiểm tra sẵn sàng (làm trước giờ thi 15′)

```powershell
python scripts/deliverables/demo_smoke.py
```

Lệnh hỗ trợ cả repo và ZIP giải nén, in **KET LUAN: SAN SANG DEMO (N/N muc dat)**
khi tài liệu, 15 slide, bảng kết quả và outputs notebook đã lưu đều đạt kiểm tra.
Trong bản giải nén, lệnh còn đối chiếu checksum với manifest. Lệnh này không
thực thi lại các ô mã; dùng các lệnh `nbconvert` bên dưới để kiểm tra chạy lại.
Sửa các mục FAIL rồi kiểm tra lại; nếu đã chủ động tái tạo dữ liệu làm đổi
checksum, dùng một bản giải nén mới để kiểm tra gói bàn giao ban đầu.

## 1. Chuẩn bị môi trường demo từ repo đầy đủ

```powershell
# Cài thư viện trên máy trình diễn
python -m pip install -r requirements.txt

# Bật UTF-8 trong terminal Windows
chcp 65001

# Đối chiếu nội dung môn học và thống kê kết quả phân cụm trước phần hỏi đáp
results\stakeholder_summary.md               # thống kê 63 tỉnh theo 4 nhóm mô tả
results\stakeholder_province_summary_2024.csv
results\preprocessing_audit.md              # bảng kiểm tra tiền xử lý PAPI
results\preprocessing_sensitivity.md        # đối chiếu độ nhạy dropna vs SimpleImputer vs Winsorizer
submissions\Nhom15_STING_PAPI\Nhom15_TienXuLy_PAPI.ipynb  # notebook tiền xử lý 6 bước từ workbook gốc
results\course_supervised_baselines.md      # bảng NB/KNN/SVM/cây/RF (pseudo-label STING)
results\classifier_label_baselines.md       # sàn hoán vị nhãn + drift năm (exploratory)
results\regression_deep_analysis.md         # đối chiếu 17 cấu hình hồi quy 6.1, β/VIF & Conformal 90%
results\high_dim_sting.md                   # mở rộng STING đa chiều (QuantileSTING / CLIQUE)
results\panel_inference.md                  # suy luận bảng Year-FE CR1 / TWFE / 117 BH-FDR / Moran's I
results\academic_rigor_summary.md           # kiểm toán chuẩn mực học thuật M1 (Exp A–E)
results\sting_2d_deep_dive.md               # đào sâu 2D: dịch pha lưới, kề 4/8, 4.2, Conformal elip & 63 quỹ đạo
results\figs\course_confusion_matrix.png    # 6 panel confusion (học phần)
results\figs\rigor_calibration_and_nested_cv.png      # tổng hợp Exp A & Exp B
results\figs\rigor_inference_conformal_and_sting.png  # tổng hợp Exp C, D & E
reports\on-tap\qa_course_concepts.md        # hỏi đáp về học máy và nhãn nhiễu STING
reports\on-tap\qa_final.md                  # hỏi đáp tổng hợp và thống kê trên 63 tỉnh
```

Mở tài liệu theo đường dẫn của bộ đang dùng. Notebook đã lưu bảng, số liệu và biểu đồ để trình chiếu ngay.

| Tài liệu | Trong kho mã nguồn | Trong thư mục gói ZIP giải nén |
|---|---|---|
| Slide | `slides/Nhom15_STING_PAPI.pptx` | `Nhom15_STING_PAPI.pptx` |
| Báo cáo Word | `reports/Nhom15_BaoCao_STING_PAPI.docx` | `Nhom15_BaoCao_STING_PAPI.docx` |
| Notebook phân tích | `notebooks/Nhom15_STING_PAPI.ipynb` | `Nhom15_STING_PAPI.ipynb` |
| Notebook phân tích mở rộng | `notebooks/Nhom15_STING_PAPI_MoRong.ipynb` | `Nhom15_STING_PAPI_MoRong.ipynb` |
| Notebook tiền xử lý | `notebooks/Nhom15_TienXuLy_PAPI.ipynb` | `Nhom15_TienXuLy_PAPI.ipynb` |

### Chạy gói nộp thống nhất trên Windows, Linux và macOS

Giải nén toàn bộ `submissions/Nhom15_STING_PAPI.zip`. Mở terminal trong thư mục giải nén chứa ba notebook,
`requirements.txt`, `src/` và `data/`. Tạo môi trường bằng
`python -m venv .venv` với Python 3.14. Dùng trình thông dịch trong môi trường
này để cài thư viện và chạy notebook.

```sh
python -m pip install -r requirements.txt
python scripts/deliverables/demo_smoke.py
python -m nbconvert --to notebook --execute Nhom15_TienXuLy_PAPI.ipynb --output TienXuLy_chay_lai
python -m nbconvert --to notebook --execute Nhom15_STING_PAPI.ipynb --output STING_PAPI_chay_lai
python -m nbconvert --to notebook --execute Nhom15_STING_PAPI_MoRong.ipynb --output STING_PAPI_MoRong_chay_lai
```

Sau khi kích hoạt môi trường, chạy các lệnh trên với `python`. Có thể dùng
đường dẫn trực tiếp `./.venv/Scripts/python.exe` trong PowerShell hoặc
`./.venv/bin/python` trên Linux và macOS. Trong Jupyter hoặc VS Code, chọn
kernel của môi trường vừa cài rồi dùng **Restart Kernel → Run All**.
Từ thư mục repo, có thể kiểm tra riêng ZIP thống nhất bằng
`python scripts/deliverables/build_submission_packages.py --verify`.

## 2. Kịch bản 15 phút

Kịch bản đầy đủ nằm trong `reports/on-tap/presentation_script.md` của kho mã nguồn.
- Slide 1: đề tài, mục tiêu và thông số lõi STING × PAPI.
- Slide 2: dữ liệu 882×41, tiền xử lý 6 bước (`109 ô 0→NaN`) và kiểm tra độ nhạy.
- Slide 3–5: cơ chế + 5 công thức + điểm custom STING 3×3/giả lập (ARI 0,950), kết quả lịch sử 2011–2023 và đối chứng 5 thuật toán (STING/K-Means/Ward/GMM/DBSCAN) + Bootstrap 200 + bất biến z-score.
- Slide 6–7: gán nhãn 61 tỉnh năm 2024 trên lưới cố định, dịch chuyển 59 tỉnh và phép tính ô cho Lạng Sơn `(13,9)→(12,10)`.
- Slide 8–10: dự báo và phân loại cân bằng `C3/C1` + Nested CV & hiệu chỉnh Platt/Isotonic (Slide 8); hồi quy 17 cấu hình/`Conformal 90%`/`E3` (Slide 9); STING đa chiều `QuantileSTING`/`CLIQUE` & `query_top_down` (Slide 10).
- Slide 11–12: đối chiếu nguồn ngoài PCI/Y tế/GRDP/Nghèo + cột `Year-FE CR1` (Slide 11) và suy luận bảng `CR1/TWFE/BH-FDR 117/383` + `Moran's I` (Slide 12).
- Slide 13–15: thống kê và nhận xét 63 tỉnh (Slide 13), so sánh phân vị và tỷ lệ tỉnh dưới mốc điểm y tế công lập 6.1 giữa Cụm 2 và nhóm ngoài vùng dày trên 61 tỉnh đủ dữ liệu (Slide 14), kết luận và hỏi đáp (Slide 15).

Khi cần minh họa trực quan hoặc đối chiếu PCI/hồi quy/Exp A–E, mở dashboard bằng
`python -m streamlit run app.py` rồi mở phần thống kê 63 tỉnh để xem bản đồ, lọc nhóm mô tả và tải **Phiếu rà soát tỉnh** dạng HTML. Mở HTML trong trình duyệt để in hoặc lưu PDF. Các tab **Kiểm chứng ngoại lai**, **STING theo năm** và **Hồi quy 2023 → 2024** trình bày các nguồn đối chiếu và thực nghiệm mở rộng.

Người nhận có thể làm theo [hướng dẫn dashboard](reports/huong-dan-dashboard-papi.md) và [giải thích kết quả bàn giao](reports/thong-ke-63-tinh-2024.md); cả hai tài liệu nằm trong ZIP.

## 3. Dự phòng sự cố

| Sự cố | Xử lý |
|---|---|
| Máy chiếu thiếu Python hoặc thư viện | Mở slide PPTX 15 trang, báo cáo Word và notebook đã lưu sẵn kết quả. |
| Chạy nbconvert báo lỗi | Mở notebook đã lưu; chạy `python scripts/deliverables/demo_smoke.py` để xác định tệp hoặc đầu ra chưa đạt kiểm tra. |
| Hình phân cụm không hiện trong notebook | Mở hình cùng số liệu tương ứng trên slide 3–6 hoặc `results/figs/`. |
| Chữ tiếng Việt hiển thị lạ | Đặt terminal ở UTF-8. PowerPoint dùng phông Arial và notebook dùng DejaVu. |
| Mất mạng | Sau khi cài đủ thư viện, có thể trình diễn bằng dữ liệu, mô hình và hình đã lưu trong repo. |
| Hỏi về nguồn dữ liệu | Chỉ vào `data/raw/*/PROVENANCE.md` (URL + hash SHA-256) |

## 4. Bảng số liệu dùng khi hỏi đáp

| Chủ đề | Số liệu |
|---|---|
| Dataset | 882 × 41 (đáp ứng ≥500×10) · 63 tỉnh × 14 năm · 39 cột số |
| Nguồn | PAPI 2011–2024 (papi.org.vn) · Mendeley CC BY 4.0 (DOI 10.17632/wbk42j9wc8.1, crosscheck lệch 0.0) |
| STING trên dữ liệu giả lập | ARI = **0.950**, tỷ lệ nhiễu 2.5%. Bộ kiểm thử thuật toán ở `tests/test_sting.py`. |
| Phân cụm STING PAPI | 869 quan sát đủ hai chỉ tiêu (`808` train 2011–2023 + `61` năm 2024). Trên 2011–2023: 3 cụm `629 / 16 / 5` và `158` điểm nhiễu (`19,6%`); toàn kỳ 869: `677 / 16 / 5` và `171` nhiễu (`19,7%`). |
| Tiền xử lý PAPI | `results/preprocessing_audit.md` — 0 trùng khóa / 882 dòng; không nội suy; outlier giữ + đánh dấu |
| Thống kê bàn giao 63 tỉnh (2024) | Ngoài vùng dày phía điểm cao: 8 tỉnh (trung vị `4.2` là 2,235, `6.1` là 1,963; GRDP/người trung vị 87,38 triệu đồng). Trong vùng dày (Cụm 2): 48 tỉnh, gồm 5 tỉnh giữ nhãn Cụm 2 trong 14/14 năm (Phú Thọ, Đà Nẵng, Bình Định, Ninh Thuận, Vĩnh Long) và 7 tỉnh có `6.1` dưới mốc rà soát nội bộ. Ngoài vùng dày, `6.1` thấp theo quy tắc rà soát: 5 tỉnh (Hà Nội, Cần Thơ, Gia Lai, Long An, Bình Dương; GRDP/người trung vị 104,26 triệu đồng). Thiếu dữ liệu 2024: 2 tỉnh (Vĩnh Phúc, Tiền Giang). Đây là các nhóm mô tả, không phải chuẩn chất lượng chính thức. (`results/stakeholder_summary.md`) |
| Classifier học phần | `results/course_supervised_baselines.csv` — CV macro-F1; đối chiếu tại **một mốc** 2023→2024; so **khớp pseudo-label STING**, không ground truth xã hội (NB CV cao nhất ≠ “tốt nhất” tổng quát — xem `qa_course_concepts.md` câu 7) |
| Panel | 0.0→NaN (khớp Mendeley) · d7/d8 chỉ có từ 2018 · 23/37 cột bị cờ heuristic audit (`check_data.py`; chưa chứng minh đổi thang) |
| Gán quan sát 2024 bằng lưới cố định | Slide 6 & mục 4 notebook dùng lưới dựng từ 2011–2023. Trong 61 tỉnh có đủ hai chỉ tiêu năm 2024, 48 nằm ở 21 ô dày thuộc Cụm 2, 12 ở ô thưa và Quảng Ninh ở ô rỗng. Trong 59 tỉnh ghép được hai năm, 7 tỉnh rời Cụm 2, gồm 5 tỉnh tới nhóm phía điểm cao và 2 tỉnh tới nhóm rà soát `6.1`. |
| Kiểm chứng bên ngoài | PCI theo cụm STING: ANOVA F(3,743)=9.04, p=6.9e-06 · Kruskal–Wallis H=31.78, p=5.8e-07 · nhóm {nhiễu: 149, cụm 0: 5, cụm 1: 16, cụm 2: 577} · không chứng minh nhân quả (`results/external_validation.md`) |
| Thí nghiệm dự báo hai điểm | Chọn Ridge theo MAE kiểm định trước 2024. Đối chiếu 59 tỉnh, MAE của 4.2 là 0,0736 vs 0,0763 và của 6.1 là 0,0641 vs 0,0683 khi giữ điểm 2023. Dự báo điểm nhận ra 0/11 tỉnh ngoài vùng dày → phân tích bổ sung kịch bản sai số với AUC hồi cứu thăm dò 0,816, chưa phải xác suất cảnh báo. Xem slide 8 và mục 6.1 notebook. |
| Độ bền của phân cụm | PCA d1–d6 giữ 63,2% phương sai nhưng chỉ cho 1 cụm, không đạt tiêu chí số cụm. Với 8 chiều trong 2018–2024, cấu hình gốc có 3 cụm và 60,5% nhiễu; thay lần lượt từng tham số cho kết quả: factor=3 còn 1 cụm/91,9% nhiễu; levels=2 không có cụm/100% nhiễu; min_count=2 đạt 2 cụm/10,9% nhiễu nhưng silhouette = −0,089, cho thấy mức tách cụm yếu. (`results/robustness.csv`) |
| Đối chứng thuật toán | Trên cùng 680 điểm giao (869): silhouette 0,380 (STING), 0,461 (K-means k=2), 0,274 (DBSCAN); trên 631 điểm giao (808): 0,366 vs 0,457 vs 0,258. |
| Vai trò z-score | Dựng lại lưới theo biên từng trục giữ nguyên 869/869 chỉ số ô STING. Cùng k = 2, có 68 điểm đổi cụm K-means sau khi ghép tên cụm. |
| Bài học lớn | Audit gãy thang đo: sd_5_4 đổi 0.25–2.5 → 0.33–3.33 tại 2021; mean 2020 = 1.897, bước nhảy +0.576, còn ×1.333 cộng +0.632 — cùng hướng đổi thang, workbook không chứng minh chỉ do hệ số đó |
| Hồi quy 17 cấu hình & Conformal 90% | Với `6.1` (740 cặp), AR(1) có `R² CV = 0,2679`. Ridge sai phân `Δ6.1` đạt `R² CV = 0,2732` và `MAE 2024 = 0,0645`. Ridge 8 đặc trưng đạt `MAE 2024 = 0,0640`. Panel FE đạt `R² CV = 0,2686`. So sánh MAE ngoài fold với Ridge 8 đặc trưng cho `p CR1 = 0,6328`. Conformal 90% phủ `94,9%` trong 59 tỉnh, với 4/28 cảnh báo đúng. Cửa sổ trượt 7 năm cho `MAE 2024` là `0,0589` (ElasticNet) và `0,0601` (Ridge). (`results/regression_deep_analysis.md`) |
| STING đa chiều | `QuantileSTING` + `Subspace CLIQUE` (`src/high_dim.py`, fit `≤2023`): hạ nhiễu `8D d1..d8` từ `60,5%` xuống `44,7%` (`Silh +0,161`); `8D` sàng lọc `mc=7` tách `k=4` phủ `56,6%` train / `60,7%` 2024; `CLIQUE 4D Quantile` đạt `Silh 0,772`; `2D` giữ lưới đều (`19,6%` vs `49,0%` quantile). (`results/high_dim_sting.md`) |
| Suy luận bảng CR1/TWFE/FDR & Moran's I | PCI trên STING 2D có `p CR1 = 0,7007` khi so Cụm 2 với nhãn `−1`. Kiểm định Wald bốn nhóm cho `F = 0,1586`, `p = 0,9237`. Với 8D Quantile mc=7, `β = +1,561`, `p CR1 = 0,0156` và Holm nội họ `0,0468`. Holm 6 phép (`0,0937`) và TWFE (`0,3420`) chưa đạt 5%. Sàng lọc thăm dò giữ `117/383` phép theo BH-FDR. Chưa phát hiện tự tương quan không gian trên phần dư Ridge ở mức 5% (`I = −0,0431`, `p = 0,7930`). (`results/panel_inference.md`) |
| Kiểm toán chuẩn mực (Exp A–E) | Exp A Nested CV (`GNB 0,556 > RF_bal 0,480`, `Δ_opt = +0,0511`); Exp B Platt (`HO ROC-AUC 0,705`) & `RF 50..500` (`OOF AUC ~0,663`); Exp C `CR1` OOF `p = 0,00191`, `lag-1 r₁ = −0,153 (p=0,0108)`; Exp D Bootstrap 200 tỉnh (`STING 0,8742 > Ward 0,7071`); Exp E `query_top_down` cắt `79,6–82,8%` lá (`exact_match = 1,0`). (`results/academic_rigor_summary.md`) |
| Đào sâu STING 2D (`4.2 × 6.1`) | Dịch pha lưới `16×16` (`ARI TB = 0,6565`, đồng thuận 2024 `>= 88,5%`); kề 4 vs 8 hướng (`mc=5`: `k=3→1`, `ARI = 0,9087`); 13 cấu hình hồi quy `4.2` (`Δ4.2 p_CR1 = 0,00015`, `HistGB HO 0,0697`); Joint 2D Conformal 90% (`Elip Mahalanobis` phủ `98,3%`, giảm `23,5%` diện tích vs Bonferroni) & `53/63` tỉnh cải thiện kép. (`results/sting_2d_deep_dive.md`) |
| Bộ hồ sơ & kiểm chứng kỹ thuật | Báo cáo Word có bảy chương, 11 bảng đánh số và 17 hình lấy từ ba notebook. Chương 2 phân tích mã STING và đối chiếu bài báo gốc. Chương 3–4 trình bày tiền xử lý và cách chọn cặp 4.2–6.1. Chương 5 phân tích kết quả, thống kê theo nhóm, truy vết Lạng Sơn và đánh giá sau phân cụm (mục 5.9). Chương 6 kiểm tra độ nhạy của lưới, thêm ablation từng thành phần (6.8) và hiệu năng tính toán (6.9). PPTX 15 slide, Excel 35 sheet, ba notebook và dashboard Streamlit 6 tab. Xem `submissions/verification.json` để đối chiếu SHA-256 và kết quả chạy lại notebook từ ZIP. |

## 5. Sau khi tập luyện & bảo vệ cuối kỳ

1. Điền `reports/on-tap/rehearsal_log.md` (thời gian thực tế từng slide trong khung 15 phút và các điểm cần chỉnh sửa).
2. Chạy thử hỏi đáp và ghi biên bản các câu cần ôn tại `reports/on-tap/mock_defense_log.md` (đối chiếu `qa_final.md`, `qa_course_concepts.md`, `qa_midterm.md`).
3. Rà soát và đánh dấu hoàn tất các mục còn lại trong `reports/submission_checklist.md` trước khi nộp `submissions/Nhom15_STING_PAPI.zip` lên LMS.
