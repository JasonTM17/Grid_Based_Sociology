# Đồ án Học máy · STING và thống kê PAPI

Nhóm 15 · Chủ đề 6 · Phân cụm dựa trên lưới (Grid-based Clustering — STING)

Kính gửi Thầy Lê Minh Tân,
Đây là gói bài nộp hoàn chỉnh của Nhóm 15, hợp nhất toàn bộ phần cơ chế STING,
quy trình tiền xử lý 6 bước, phân tích PAPI 2011–2024, thống kê 63 tỉnh năm 2024,
đánh giá sau phân cụm, đối chiếu nguồn ngoài và dashboard tương tác.

Sinh viên thực hiện:
  - Nguyễn Tiến Sơn     (MSSV: 24110054)
  - Trần Thị Ngọc Quyên (MSSV: 24110051)

## Chọn cách xem bài

| Mục đích | Cách thực hiện |
|---|---|
| Xem ngay | Mở [báo cáo PDF](Nhom15_BaoCao_STING_PAPI.pdf), bản Word, 12 slide hoặc hai bảng Excel bên dưới. Các notebook đã lưu kết quả. |
| Chạy nhanh | Mục 2A kiểm tra bản giải nén và mở dashboard. Mục 2B chạy 57 ô trên dữ liệu có sẵn. |
| Tái tạo kết quả | Mục 3 chạy trên **bản giải nén thứ hai**. Các lệnh ghi lại dữ liệu, mô hình và thời gian đo. |

> Giữ một bản giải nén nguyên gốc để kiểm tra mã băm (checksum). Nếu bản nguyên gốc báo lỗi, kiểm tra lại tệp tải về trước khi chạy phân tích.

## Xem dữ liệu trong Excel

**Mở bảng bằng Excel trong thư mục `data/Excel/`.** Các tệp có đuôi `_Excel.csv`
được tách riêng để tránh ghi đè lên dữ liệu đầu vào của notebook.

| Thư mục | Nội dung |
|---|---|
| `data/Excel/processed/` | 12 bảng đã xử lý, gồm [PAPI](data/Excel/processed/papi_panel_63_2011_2024_Excel.csv), [GRDP](data/Excel/processed/external_gso_grdp_63_Excel.csv) và [PCI](data/Excel/processed/external_pci_63_full_Excel.csv) |
| `data/Excel/raw/` | 8 bảng nguồn của Mendeley, OD Mekong và World Bank |
| `data/Excel/results/` | 45 bảng kết quả phân tích |

Các bản xem có dấu UTF-8 BOM, dùng dấu chấm phẩy giữa các cột và dấu phẩy thập phân.
Nếu máy dùng thiết lập vùng khác, chọn **Dữ liệu → Từ Văn bản/CSV**, UTF-8,
dấu chấm phẩy và vùng Việt Nam hoặc mở các tệp Excel bên dưới.

Mở [DuLieu_STING_PAPI.xlsx](data/processed/DuLieu_STING_PAPI.xlsx) và chọn tên bảng trong mục lục.
Tệp gồm 12 trang dữ liệu tương ứng với 12 CSV gốc trong cùng thư mục.
Ví dụ, trang GRDP có 441 dòng dữ liệu và 7 cột. Trang PAPI gồm 882 dòng và 41 cột.
Để xem kết quả phân cụm, mở [KetQua_STING_PAPI.xlsx](results/KetQua_STING_PAPI.xlsx).
Trong trang “Thống kê 63 tỉnh 2024”, bấm dòng 4 để xem độ nhạy của mốc 6.1 ở dòng 70.
Đối chiếu bốn mốc với mục 5.3 của báo cáo và phần 5c của notebook chính.
Slide 11 minh họa mốc 1,8791.

Ba trang “Thử thuật toán phân cụm”, “Thử mô hình hồi quy” và “Thử mô hình phân loại”
đã chứa bảng thử nghiệm. Các tệp `candidates_*.csv` ghi ở mục lục được lưu trong kho
mã nguồn, không cần tải thêm để xem Excel hoặc chạy ba notebook.
Notebook đọc các CSV gốc trong `data/` và `results/`. Giữ nguyên những tệp đó.
Các bản xem giữ mã có số 0 đầu và tỷ lệ như 3/6 ở dạng chữ bằng ký tự không độ rộng.
Ở bốn bảng World Bank, nguồn và ngày cập nhật nằm ở hai cột cuối.

## Dữ liệu đối chiếu trong gói

PAPI có đủ 14 bảng Excel gốc để chạy lại tiền xử lý. Các nguồn ngoài dùng để
đối chiếu sau phân cụm. Mỗi thư mục nguồn có tệp PROVENANCE.md ghi xuất xứ.

- **GSO** · [Bảng nguồn GSO](data/raw/gso/BangNguon_GSO.xlsx) gồm 5 bảng PX-Web và phần trích từ Niên giám 2020, 2021 cho tỷ lệ hộ nghèo 2017–2019. Ký hiệu `..` theo nguồn là thiếu số liệu.
- **PCI** · [Xếp hạng PCI](data/raw/pci/XepHang_PCI.xlsx) kèm 3 bảng chỉ tiêu gốc trong cùng thư mục. Năm 2023 lấy điểm tổng từ bảng xếp hạng vì phụ lục chỉ có các chỉ số thành phần. Điểm không được công bố để trống.
- **OD Mekong** · [Cơ sở y tế](data/raw/odmekong/health/mekong_countries_hospitals_dump.csv) là dữ liệu gốc trước khi lọc theo ranh giới tỉnh.
- **World Bank** · Bốn CSV gốc trong `data/raw/worldbank/` gồm [GDP bình quân](data/raw/worldbank/NY.GDP.PCAP.CD.csv), [tỷ lệ dân số đô thị](data/raw/worldbank/SP.URB.TOTL.IN.ZS.csv), [chi y tế](data/raw/worldbank/SH.XPD.CHEX.GD.ZS.csv) và [giường bệnh](data/raw/worldbank/SH.MED.BEDS.ZS.csv).

Hai bảng Excel trích từ web và niên giám giữ thông tin nguồn ở đầu mỗi trang.
Các trang web và PDF toàn văn được lưu riêng trong kho dự án. Một số bảng
nguồn có cả năm 2025. Phân tích STING chỉ dùng PAPI giai đoạn 2011–2024.
Dữ liệu nền PCI 2012–2022, dân số và rác thải có trong gói Mendeley tại `data/raw/mendeley/`.

| Nguồn | Tệp trong data/processed/ | Trang Excel |
| --- | --- | --- |
| GSO | external_gso_grdp_63.csv, external_gso_population_63_full.csv, external_gso_waste_63.csv, external_poverty_63.csv | GRDP, Dân số, Rác thải, Nghèo |
| PCI | external_pci_63_full.csv | PCI |
| OD Mekong | external_odm_health_63.csv | Y tế |
| World Bank | external_worldbank_vnm.csv | World Bank |

Xem [nguồn và cách ghép](data/processed/external_provenance.md). Chỉ tiêu World Bank ở cấp quốc gia.
Bảng đối chiếu theo tỉnh dùng khóa mã tỉnh và năm. Ô trống biểu thị dữ liệu thiếu.
Danh sách mã kiểm tra workbook của Mendeley được giữ nguyên nội dung trong
`data/raw/mendeley/Replication_package/data/SHA256_PAPI_ORIGINALS.sha256` thay cho đuôi .txt ở nguồn.

## 1. Cấu trúc thư mục

~~~text
Nhom15_STING_PAPI/
├── Nhom15_BaoCao_STING_PAPI.docx       Báo cáo đồ án (Word có mục lục và danh mục tự động)
├── Nhom15_BaoCao_STING_PAPI.pdf        Báo cáo PDF có dấu trang
├── Nhom15_STING_PAPI.pptx              Slide thuyết trình 12 trang 16:9
├── Nhom15_STING_PAPI.ipynb             Notebook phân tích chính STING × PAPI (31 ô mã)
├── Nhom15_STING_PAPI_MoRong.ipynb      Notebook phân tích mở rộng (17 ô mã, gồm khởi tạo)
├── Nhom15_TienXuLy_PAPI.ipynb          Notebook tiền xử lý PAPI 6 bước từ 14 Excel gốc
├── app.py                              Dashboard Streamlit (chạy: streamlit run app.py)
├── README.md                           Tệp hướng dẫn này
├── src/                                Mã nguồn lõi STING, tiền xử lý & mở rộng đa chiều
├── scripts/                            Script tái lập panel, phân tích và dự báo
├── reports/                            Hướng dẫn sử dụng, nguồn dữ liệu và phân tích bổ sung
├── data/                               14 workbook PAPI gốc, Mendeley & nguồn đối chiếu ngoài
│   └── Excel/                          Bản xem riêng cho Excel (processed, raw, results)
├── models/                             Cấu hình, scaler & model đã khóa
└── results/                            Bảng CSV/MD/Excel (KetQua_STING_PAPI.xlsx) & hình PNG
~~~

Tài liệu đối chiếu kèm theo:
├── data/raw/mendeley/mendeley_replication.zip  Dữ liệu và mã đối chiếu của Le và cộng sự (2026), Mendeley Data, DOI 10.17632/wbk42j9wc8.1, CC BY 4.0

Gói mặc định không kèm PDF báo cáo PAPI 2024. Đây là tài liệu tham khảo, không cần khi chạy notebook. Bản nguồn vẫn được giữ trong repo:
data/raw/papi/PAPI_2024_REPORT_VIE_final.pdf
Tùy chọn --include-reference-pdf của script đóng gói trong repo tạo gói kèm PDF này.

2. CHẠY NHANH TRÊN BẢN GIẢI NÉN NGUYÊN GỐC
--------------------------------------------------------------------------------
Giải nén toàn bộ ZIP và mở terminal tại thư mục Nhom15_STING_PAPI/.
Dùng Python 3.14. Cần kết nối mạng khi cài nếu máy chưa có các thư viện.

### 2A. Kiểm tra và mở dashboard

Tạo môi trường bằng `python -m venv .venv`. Kích hoạt trong PowerShell bằng
`.\.venv\Scripts\Activate.ps1` hoặc trên macOS/Linux bằng `source .venv/bin/activate`.
Hướng dẫn chi tiết ở reports/huong-dan-dashboard-papi.md.

~~~sh
python --version
python -m pip install numpy==2.4.1 pandas==2.3.3 scikit-learn==1.8.0 matplotlib==3.10.8 scipy==1.16.3 joblib==1.5.3 jupyter==1.1.1 nbformat==5.11.1 nbconvert==7.17.2 ipykernel==7.4.0 openpyxl==3.1.5 tabulate==0.10.0 plotly==6.5.0 streamlit==1.58.0
python scripts/deliverables/demo_smoke.py
python -m streamlit run app.py
~~~

Dừng dashboard bằng Ctrl+C trước khi nhập lệnh tiếp theo trong cùng cửa sổ.

### 2B. Chạy lại ba notebook

Dùng môi trường ở mục 2A. Các lệnh lưu bản mới có hậu tố `_chay_lai`, giữ nguyên tệp nộp.

~~~sh
python -m nbconvert --to notebook --execute Nhom15_TienXuLy_PAPI.ipynb --output Nhom15_TienXuLy_PAPI_chay_lai
python -m nbconvert --to notebook --execute Nhom15_STING_PAPI.ipynb --output Nhom15_STING_PAPI_chay_lai
python -m nbconvert --to notebook --execute Nhom15_STING_PAPI_MoRong.ipynb --output Nhom15_STING_PAPI_MoRong_chay_lai
~~~

Mỗi notebook có thể chạy từ kernel mới. Mục 7.2 của báo cáo ghi số ô mã của từng
tệp: 31 ô thuộc notebook chính, 17 ô thuộc notebook phân tích mở rộng và 9 ô thuộc
notebook tiền xử lý.

Hướng dẫn sử dụng dashboard: reports/huong-dan-dashboard-papi.md.
Ý nghĩa các nhóm, mẫu số và giới hạn: reports/thong-ke-63-tinh-2024.md.
Hai tài liệu này đi kèm trong ZIP; có thể đọc trước khi mở ứng dụng.

Bảng data/processed/papi_sting_coverage.csv ghi số tỉnh đủ hai điểm theo năm
và tên các tỉnh thiếu điểm. Có 9 dòng thiếu cả hai và 4 dòng chỉ thiếu 4.2.
Dùng python scripts/data/check_data.py --write-coverage để tạo lại bảng này.

3. TÁI LẬP SỐ LIỆU VÀ THỐNG KÊ KẾT QUẢ PHÂN CỤM
--------------------------------------------------------------------------------
**Chạy đầy đủ trên bản sao.** Giải nén ZIP vào thư mục khác, mở terminal ở thư mục
chứa app.py của bản sao và dùng lại môi trường Python đã cài ở mục 2A.
Các lệnh dưới đây ghi lại kết quả. Sau đó, demo_smoke.py sẽ báo khác checksum
nếu tệp đã thay đổi. Hãy kiểm tra checksum trên bản nguyên gốc ở mục 2A.
Không sửa MANIFEST.json để bỏ qua cảnh báo.

Bước đo hiệu năng thử đến 1.000.000 điểm. Muốn bỏ phép đo này, thay lệnh
`python scripts/analysis/cluster_evaluation.py` trong khối dưới bằng
`python scripts/analysis/cluster_evaluation.py --skip-timing`. Khi đó, các bảng
thời gian vẫn là kết quả đã lưu của nhóm.

~~~sh
python scripts/data/build_panel.py
python scripts/data/build_scale_metadata.py
python scripts/data/check_data.py
python scripts/data/build_external_master.py
python scripts/data/preprocessing_audit.py
python scripts/data/preprocessing_sensitivity.py
python scripts/data/crosscheck_mendeley.py
python scripts/analysis/predict_demo.py
python -E scripts/analysis/stakeholder_summary.py --with-excel
python -E scripts/analysis/sting_2d_deep_dive.py
python scripts/figures/forecast_papi_grid.py
python scripts/analysis/cluster_evaluation.py
python scripts/analysis/sting_grid_anatomy.py
~~~

Các CSV gốc do nhóm xuất cho Python dùng UTF-8, dấu phẩy giữa cột và dấu chấm
thập phân. Để xem trong Excel, mở bản `_Excel.csv` trong `data/Excel/` hoặc chọn
results/KetQua_STING_PAPI.xlsx để xem các bảng đã định dạng. Bản xem ghi lại
dữ liệu ở thời điểm đóng gói và không tự cập nhật khi chạy lại notebook.

Panel dùng khóa (province_code, year). predict_all_years.csv giữ độ chính xác
của điểm 4.2 và 6.1 dùng để gán nhãn. Trong papi_observed_grid_2024.csv, nhãn
-1 chỉ điểm đủ chỉ tiêu ở ngoài vùng cụm. Ô nhãn trống với trạng thái
missing_score chỉ tỉnh thiếu điểm. Trong bảng quét significance_z, disabled
ghi cấu hình tắt bộ lọc.

Lệnh python scripts/analysis/cluster_evaluation.py tạo lại nhóm kết quả đánh giá
sau phân cụm từ cấu hình đóng băng trong models/predict_config.json: chỉ số trong
(WCSS, Silhouette, Davies–Bouldin, Calinski–Harabasz), chỉ số ngoài (Rand index,
ARI, NMI), ablation từng thành phần của STING, hiệu năng tính toán và truy vấn
vùng. Rand index, ARI và NMI của K-Means và DBSCAN đo mức khớp với phân hoạch STING,
là phân hoạch dùng làm chuẩn đối chiếu; chúng không đo độ đúng của phương pháp.
Thời gian trong sting_efficiency.csv và sting_query_benchmark.csv phụ thuộc máy nên
mỗi lần đo cho số khác. Thêm --skip-timing để bỏ phần đo thời gian: khi đó chỉ bốn
bảng cluster_evaluation_metrics.csv, cluster_silhouette_by_cluster.csv,
cluster_label_crosstab.csv và sting_ablation.csv được ghi lại, còn hai bảng thời
gian, hình figs/cluster_evaluation.png và cluster_evaluation.md giữ nguyên bản có
sẵn. Thêm --with-excel để cập nhật năm sheet tương ứng trong
results/KetQua_STING_PAPI.xlsx; tùy chọn này chỉ có tác dụng khi chạy đủ, không dùng
cùng --skip-timing.

4. ĐỐI CHIẾU NGUỒN TRONG WORD VÀ SLIDE
--------------------------------------------------------------------------------
Các số trong ngoặc vuông trên slide dẫn đến danh mục tài liệu tham khảo trong Word.
Đường dẫn trong báo cáo dùng cấu trúc thư mục gốc của dự án. Trong ZIP,
Word, slide và ba notebook được chuyển lên cấp đầu để mở thuận tiện:
  reports/Nhom15_BaoCao_STING_PAPI.docx -> Nhom15_BaoCao_STING_PAPI.docx
  reports/Nhom15_BaoCao_STING_PAPI.pdf -> Nhom15_BaoCao_STING_PAPI.pdf
  slides/Nhom15_STING_PAPI.pptx -> Nhom15_STING_PAPI.pptx
  notebooks/Nhom15_STING_PAPI.ipynb -> Nhom15_STING_PAPI.ipynb
  notebooks/Nhom15_STING_PAPI_MoRong.ipynb -> Nhom15_STING_PAPI_MoRong.ipynb
  notebooks/Nhom15_TienXuLy_PAPI.ipynb -> Nhom15_TienXuLy_PAPI.ipynb

results/future_work.md, bốn CSV future_work_*, kết quả hồi quy chuyên sâu
(regression_deep_analysis.*), mở rộng STING đa chiều (high_dim_sting.*,
src/high_dim.py, scripts/analysis/high_dim_sting.py), suy luận bảng CR1/FDR
(panel_inference.*, scripts/analysis/panel_inference.py), đào sâu STING 2D
(sting_2d_deep_dive.*, sting_2d_trajectories_63.csv, sting_stability_2024.csv,
scripts/analysis/sting_2d_deep_dive.py)
và thí nghiệm chuẩn mực học thuật
(academic_rigor_summary.md, rigor_*.csv, scripts/analysis/academic_rigor_experiments.py) được kèm để đối chiếu
Mục 5.2–5.5, 6.1–6.7, 7.1–7.3 và kết luận slide. Đây là thực nghiệm thăm dò, không thay
thế kết quả chính hay kiểm chứng độc lập.

Nhóm kết quả đánh giá sau phân cụm gồm results/cluster_evaluation_metrics.csv,
results/cluster_silhouette_by_cluster.csv, results/cluster_label_crosstab.csv,
results/sting_ablation.csv, results/sting_efficiency.csv,
results/sting_query_benchmark.csv, results/cluster_evaluation.md và
results/figs/cluster_evaluation.png, kèm scripts/analysis/cluster_evaluation.py
và scripts/common/cluster_evaluation.py. Nhóm này cùng với Phần 3.3–3.4 của notebook
chính và Mục 10–11 của notebook phân tích mở rộng được kèm để đối chiếu Mục 4.5, 5.9,
6.8, 6.9 của báo cáo; các ô mã của notebook chính và Mục 10 đọc trực tiếp các bảng
kết quả này khi chạy lại. Riêng giải phẫu lưới STING (thống kê ô, tầng lưới, độ tin
cậy truy vấn từ trên xuống và bậc tăng trưởng) nằm ở results/sting_grid_anatomy.csv
do scripts/analysis/sting_grid_anatomy.py ghi, đọc ở Mục 12 của notebook mở rộng.
Bảng kiểm tra tiền xử lý và độ nhạy nằm trong results/preprocessing_audit.csv
và results/preprocessing_sensitivity.csv. Các script phân tích có thể tạo lại
bản diễn giải Markdown từ dữ liệu kèm theo.

Để dựng lại Word và PowerPoint, dùng kho mã nguồn đầy đủ. Kho này chứa scripts/deliverables/build_report.py, build_slides.py, mẫu và công cụ
định dạng; ZIP tập trung vào mở tài liệu đã hoàn thiện và chạy lại phân tích.
Lệnh demo_smoke.py ở trên hỗ trợ cả cấu trúc repo và thư mục ZIP giải nén.
Lệnh này kiểm tra tài liệu đã lưu và checksum. Dùng các lệnh nbconvert ở Mục 2
để chạy lại notebook. Nếu chủ động tái tạo dữ liệu trong bản giải nén,
checksum sẽ đổi; giữ một bản giải nén mới để đối chiếu với gói đã bàn giao.

Trân trọng,
Nhóm 15
