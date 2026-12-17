"""Build the submission ZIP and folder, and replay all notebooks in isolation.

Run from the project root:
    python scripts/deliverables/build_submission_packages.py
Then replay & verify in complete isolation:
    python scripts/deliverables/build_submission_packages.py --verify
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.common.csv_checks import validate_csv  # noqa: E402
from scripts.common.notebook_checks import notebook_issues  # noqa: E402
from scripts.data.build_panel import NEW_FILES, OLD_FILES  # noqa: E402
from scripts.deliverables.export_excel_csv import excel_csv, excel_path  # noqa: E402

OUTPUT = ROOT / "submissions"
PACKAGE_NAME = "Nhom15_STING_PAPI"
ANALYSIS_NOTEBOOK = "Nhom15_STING_PAPI.ipynb"
EXTENDED_NOTEBOOK = "Nhom15_STING_PAPI_MoRong.ipynb"
PREPROCESSING_NOTEBOOK = "Nhom15_TienXuLy_PAPI.ipynb"
NOTEBOOKS = (PREPROCESSING_NOTEBOOK, ANALYSIS_NOTEBOOK, EXTENDED_NOTEBOOK)
REPORT_NAME = "Nhom15_BaoCao_STING_PAPI.docx"
REPORT_PDF = "Nhom15_BaoCao_STING_PAPI.pdf"
SLIDES_NAME = "Nhom15_STING_PAPI.pptx"

PACKAGES = {
    "final": (PACKAGE_NAME, ANALYSIS_NOTEBOOK),
}
PREPROCESSING_SOURCE = f"notebooks/{PREPROCESSING_NOTEBOOK}"
MANIFEST_REL = "results/MANIFEST.json"

VISIBLE = {
    "reports/Nhom15_BaoCao_STING_PAPI.docx": REPORT_NAME,
    f"reports/{REPORT_PDF}": REPORT_PDF,
    **{f"notebooks/{name}": name for name in NOTEBOOKS},
    "slides/Nhom15_STING_PAPI.pptx": SLIDES_NAME,
}

PACKAGE_SCRIPTS = (
    "common/cluster_evaluation",
    "common/fig_style",
    "common/midterm_clustering",
    "common/notebook_checks",
    "common/papi_forecast",
    "common/csv_checks",
    "common/papi_pred_common",
    "common/papi_quality",
    "data/build_external_master",
    "data/build_panel",
    "data/build_scale_metadata",
    "data/check_data",
    "data/crosscheck_mendeley",
    "data/preprocessing_audit",
    "data/preprocessing_sensitivity",
    "analysis/academic_rigor_experiments",
    "analysis/cluster_evaluation",
    "analysis/cluster_profile",
    "analysis/client_product",
    "analysis/dashboard_data",
    "analysis/external_validation",
    "analysis/first_real_cluster",
    "analysis/future_work",
    "analysis/high_dim_sting",
    "analysis/panel_inference",
    "analysis/poverty_validation",
    "analysis/predict_demo",
    "analysis/predict_sweep",
    "analysis/protocol_sensitivity",
    "analysis/run_analysis",
    "analysis/stakeholder_summary",
    "analysis/sting_2d_deep_dive",
    "analysis/sting_grid_anatomy",
    "analysis/sting_walkthrough",
    "supervised/classifier_label_baselines",
    "supervised/course_supervised_baselines",
    "supervised/predict_supervised",
    "supervised/regression_deep_analysis",
    "supervised/supervised_depth",
    "figures/fig_grid_levels_and_elbow",
    "figures/forecast_papi_grid",
    "deliverables/demo_smoke",
)

# Keep cited evidence and dashboard dependencies. Secondary summaries can be rebuilt from the scripts.
PACKAGE_RESULTS = (
    "KetQua_STING_PAPI.xlsx",
    "academic_rigor_summary.md",
    "analysis_summary.md",
    "classifier_label_baselines.csv",
    "cluster_evaluation.md",
    "cluster_evaluation_metrics.csv",
    "cluster_label_crosstab.csv",
    "cluster_labels.csv",
    "cluster_profile.csv",
    "cluster_silhouette_by_cluster.csv",
    "course_supervised_baselines.csv",
    "course_supervised_sensitivity.csv",
    "external_master_summary.md",
    "external_validation.csv",
    "external_validation.md",
    "future_work.md",
    "future_work_backtest.csv",
    "future_work_rank.csv",
    "future_work_spatial.csv",
    "future_work_trajectory.csv",
    "high_dim_sting.csv",
    "high_dim_sting.md",
    "high_dim_sting_subspaces.csv",
    "metrics.csv",
    "panel_inference.csv",
    "panel_inference.md",
    "papi_forecast_2024.json",
    "papi_forecast_cv.csv",
    "papi_forecast_provinces_2024.csv",
    "papi_observed_grid_2024.csv",
    "per_year.csv",
    "poverty_validation.csv",
    "poverty_validation.md",
    "predict_all_years.csv",
    "predict_config_search.csv",
    "predict_summary.md",
    "preprocessing_audit.csv",
    "preprocessing_sensitivity.csv",
    "protocol_sensitivity.csv",
    "regression_conformal_2024.csv",
    "regression_deep_analysis.csv",
    "regression_deep_analysis.md",
    "rigor_classification_calibration.csv",
    "rigor_nested_cv.csv",
    "rigor_regime_and_sting_bench.csv",
    "rigor_regression_inference_conformal.csv",
    "rigor_unsupervised_baselines.csv",
    "robustness.csv",
    "stakeholder_province_summary_2024.csv",
    "stakeholder_summary.md",
    "sting_2d_deep_dive.csv",
    "sting_2d_deep_dive.md",
    "sting_2d_trajectories_63.csv",
    "sting_stability_2024.csv",
    "sting_ablation.csv",
    "sting_efficiency.csv",
    "sting_grid_anatomy.csv",
    "sting_query_benchmark.csv",
    "supervised_depth.csv",
    "supervised_metrics.csv",
    "supervised_summary.md",
)

PACKAGE_FIGURES = (
    "00_synthetic_sting",
    "cluster_evaluation",
    "evolution",
    "external_grdp_by_cluster",
    "external_health_density_2020",
    "external_pci_by_cluster",
    "external_poverty_by_cluster",
    "external_wdi_panel",
    "future_work_overview",
    "high_dim_sting_analysis",
    "map_2020",
    "map_2024",
    "panel_inference_diagnostics",
    "papi_forecast_grid",
    "papi_forecast_values",
    "papi_zscore_comparison",
    "predict_2024",
    "regression_diagnostics_deep",
    "rigor_calibration_and_nested_cv",
    "rigor_inference_conformal_and_sting",
    "stakeholder_quadrants_2024",
    "sting_2d_deep_dive",
    "sting_first_real",
    "supervised_regression",
    "supervised_confusion",
)

PACKAGE_FILES_CATALOG = {
    "reports/Nhom15_BaoCao_STING_PAPI.docx": "Báo cáo đồ án thống nhất (Word có mục lục và danh mục tự động)",
    f"reports/{REPORT_PDF}": "Bản PDF của báo cáo Word, có dấu trang để tra cứu",
    f"notebooks/{ANALYSIS_NOTEBOOK}": "Notebook phân tích chính STING × PAPI và thống kê 63 tỉnh năm 2024",
    f"notebooks/{EXTENDED_NOTEBOOK}": "Notebook phân tích mở rộng STING × PAPI",
    f"notebooks/{PREPROCESSING_NOTEBOOK}": "Notebook tiền xử lý PAPI 6 bước từ 14 Excel gốc đã lưu kết quả",
    "slides/Nhom15_STING_PAPI.pptx": "Slide trình bày thống nhất (12 trang 16:9)",
    "app.py": "Dashboard Streamlit tương tác gồm 6 tab",
    "src/sting.py": "Mã nguồn thuật toán STING cài đặt từ đầu",
    "src/preprocessing.py": "Mã nguồn pipeline tiền xử lý dữ liệu PAPI 6 bước",
    "src/high_dim.py": "Mã nguồn mở rộng STING đa chiều: QuantileSTING, SubspaceCLIQUE và thang thưa lưới",
    **{f"scripts/{name}.py": "Mã tái lập dữ liệu, phân tích, hình vẽ và dashboard" for name in PACKAGE_SCRIPTS},
    **{
        f"data/raw/papi/{name}": "Bảng tính PAPI gốc"
        for name in (*OLD_FILES.values(), *NEW_FILES.values())
    },
    "data/raw/papi/PROVENANCE.md": "Nguồn và mã kiểm tra dữ liệu PAPI",
    **{
        f"data/raw/mendeley/Replication_package/data/{name}": "Bảng tra mã tỉnh và dữ liệu đối chiếu Mendeley"
        for name in (
            "centroids_63_naturalearth.csv",
            "papi_panel_63_2011_2022.csv",
            "province_crosswalk_63.csv",
            "SHA256_PAPI_ORIGINALS.txt",
        )
    },
    "data/raw/mendeley/PROVENANCE.md": "Nguồn và giấy phép dữ liệu đối chiếu Mendeley",
    "data/raw/mendeley/README.md": "Hướng dẫn sử dụng gói đối chiếu Mendeley đã kèm theo",
    "data/raw/boundaries/diaphantinh.geojson": "Ranh giới hành chính cấp tỉnh Việt Nam",
    "data/raw/gso/BangNguon_GSO.xlsx": "Trích bảng PX-Web và Niên giám thống kê 2020, 2021",
    "data/raw/pci/XepHang_PCI.xlsx": "Bảng xếp hạng PCI trích từ trang VCCI theo năm",
    **{
        f"data/raw/pci/{name}": "Bảng chỉ tiêu PCI gốc của VCCI và USAID"
        for name in (
            "Indicator_PCI2011_EN.xls",
            "Appendix_1_Table_Indicator_PCI2023_VN_web.xlsx",
            "Appendix_1_Table_Indicator_PCI_2024_EN_web.xlsx",
        )
    },
    "data/raw/odmekong/health/mekong_countries_hospitals_dump.csv": "Dữ liệu gốc cơ sở y tế OD Mekong 2020",
    **{
        f"data/raw/worldbank/{code}.csv": "Bảng WDI gốc của World Bank cho Việt Nam"
        for code in ("NY.GDP.PCAP.CD", "SH.MED.BEDS.ZS", "SH.XPD.CHEX.GD.ZS", "SP.URB.TOTL.IN.ZS")
    },
    **{
        f"data/raw/{source}/PROVENANCE.md": "Nguồn và giấy phép dữ liệu ngoài"
        for source in ("boundaries", "pci", "gso", "odmekong", "worldbank")
    },
    "data/processed/DuLieu_STING_PAPI.xlsx": "Bản Excel của 12 bảng CSV đã xử lý, có mục lục và bộ lọc",
    "data/processed/external_provenance.md": "Nguồn và quy trình xử lý dữ liệu đối chiếu",
    **{
        f"data/processed/{name}.csv": "Dữ liệu đã chuẩn hóa để chạy lại"
        for name in (
            "papi_panel_63_2011_2024",
            "papi_panel_v1_LOCKED",
            "papi_panel_scale_metadata",
            "papi_sting_coverage",
            "external_master_63_2011_2024",
            "external_poverty_63",
            "external_pci_63_full",
            "external_gso_population_63_full",
            "external_gso_grdp_63",
            "external_gso_waste_63",
            "external_odm_health_63",
            "external_worldbank_vnm",
        )
    },
    **{
        f"models/{name}": "Mô hình, scaler, cấu hình đóng băng và hướng dẫn"
        for name in (
            "predict_config.json",
            "sting_predict_model.pkl",
            "sting_predict_scaler.json",
            "sup_ridge.joblib",
            "sup_rf.joblib",
            "sup_classifier.joblib",
            "README.md",
        )
    },
    **{f"results/{name}": "Bảng kết quả thực nghiệm và thống kê bàn giao" for name in PACKAGE_RESULTS},
    **{f"results/figs/{name}.png": "Hình minh họa trong báo cáo, slide và notebook" for name in PACKAGE_FIGURES},
    # Nhóm đánh giá sau phân cụm có mô tả riêng; ghi sau ba dòng gom ở trên nên đè mô tả chung.
    "scripts/common/cluster_evaluation.py": (
        "Mã tính dùng chung của phần đánh giá sau phân cụm: Silhouette từng điểm và từng cụm, "
        "Rand index đếm theo cặp, ARI và đồng hồ đo thời gian"
    ),
    "scripts/analysis/cluster_evaluation.py": (
        "Mã tái lập phần đánh giá sau phân cụm: chỉ số trong, chỉ số ngoài, ablation từng thành phần "
        "của STING, hiệu năng tính toán và truy vấn vùng"
    ),
    "results/cluster_evaluation_metrics.csv": (
        "Chỉ số trong (WCSS, Silhouette, Davies–Bouldin, Calinski–Harabasz) và chỉ số ngoài "
        "(Rand index, ARI, NMI) của STING, K-Means và DBSCAN trên 808 quan sát 2011–2023"
    ),
    "results/cluster_silhouette_by_cluster.csv": (
        "Silhouette theo từng cụm: số điểm, s(i) trung bình, nhỏ nhất, lớn nhất và số điểm âm của từng phương pháp"
    ),
    "results/cluster_label_crosstab.csv": (
        "Số quan sát của từng cặp nhãn STING × nhãn phương pháp đối chứng, kể cả nhãn ngoài vùng dày"
    ),
    "results/sting_ablation.csv": (
        "Ablation từng thành phần của STING: số cụm, tỷ lệ ngoài vùng dày, ARI so với cấu hình đầy đủ "
        "và số tỉnh vào cụm năm 2024"
    ),
    "results/sting_efficiency.csv": (
        "Thời gian dựng lưới, tạo cụm, gán nhãn của STING, K-Means và DBSCAN theo số điểm; "
        "trung vị các lần lặp, phụ thuộc máy đo"
    ),
    "results/sting_query_benchmark.csv": (
        "Thời gian trả lời truy vấn vùng bằng thống kê ô, bằng duyệt từ trên xuống và bằng quét từng điểm "
        "theo số điểm"
    ),
    "scripts/analysis/sting_grid_anatomy.py": (
        "Giải phẫu lưới STING đóng băng: thống kê ô và tầng lưới, độ tin cậy của truy vấn từ trên xuống, "
        "hệ số góc log–log của thời gian theo số điểm, kiểm chứng gộp thống kê ô cha/con, recall tỉa nhánh "
        "và góc tăng trưởng từng bước"
    ),
    "results/sting_grid_anatomy.csv": (
        "Bảy nhóm dòng level_stats, cell_example, confidence_tradeoff, growth_order, merge_invariants, "
        "pruning_recall, step_growth của lưới đóng băng; đọc ở Mục 12 notebook phân tích mở rộng"
    ),
    "results/cluster_evaluation.md": (
        "Bản tóm tắt đọc được của bốn phần đánh giá sau phân cụm, số liệu lấy từ các CSV cùng nhóm"
    ),
    "results/figs/cluster_evaluation.png": (
        "Hình đánh giá sau phân cụm: Silhouette từng cụm của STING và K-Means k = 2, ARI/NMI so với STING "
        "và thời gian chạy theo số điểm"
    ),
    "reports/panel_lock.md": "Phiên bản và mã kiểm tra bảng PAPI",
    "reports/huong-dan-dashboard-papi.md": "Hướng dẫn mở dashboard, đọc nhóm tỉnh và xuất kết quả",
    "reports/thong-ke-63-tinh-2024.md": "Thống kê điểm và cách diễn giải kết quả phân cụm 63 tỉnh",
    "reports/crosscheck_mendeley.md": "Kết quả đối chiếu PAPI với Mendeley",
    "reports/external_data_expansion.md": "Phạm vi và nguồn dữ liệu đối chiếu bổ sung",
}

PAPI_REFERENCE_PDF = "data/raw/papi/PAPI_2024_REPORT_VIE_final.pdf"

RAW_REFERENCES = {
    PAPI_REFERENCE_PDF: "Báo cáo PAPI 2024 (bản tiếng Việt)",
    "data/raw/mendeley/mendeley_replication.zip": (
        "Dữ liệu và mã đối chiếu của Le và cộng sự (2026), Mendeley Data, DOI 10.17632/wbk42j9wc8.1, CC BY 4.0"
    ),
}

PACKAGED_REQUIREMENTS = (
    "numpy",
    "pandas",
    "scikit-learn",
    "matplotlib",
    "scipy",
    "joblib",
    "jupyter",
    "nbformat",
    "nbconvert",
    "ipykernel",
    "openpyxl",
    "tabulate",
    "plotly",
    "streamlit",
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def archive_path(relative: str, milestone: str = "final") -> str:
    if relative == "MANIFEST.json":
        return MANIFEST_REL
    if relative == "data/raw/mendeley/Replication_package/data/SHA256_PAPI_ORIGINALS.txt":
        return str(PurePosixPath(relative).with_suffix(".sha256"))
    return VISIBLE.get(relative, relative)


def package_files(
    root: Path, milestone: str = "final", *, include_reference_pdf: bool = False
) -> dict[str, str]:
    """Collect required files; the large reference PDF is an explicit opt-in."""
    files = PACKAGE_FILES_CATALOG.copy()
    files.update(
        {
            relative: description
            for relative, description in RAW_REFERENCES.items()
            if (root / relative).is_file()
            and (include_reference_pdf or relative != PAPI_REFERENCE_PDF)
        }
    )
    for relative in files:
        if not (root / relative).is_file():
            raise FileNotFoundError(f"Thiếu dependency: {relative}")
    return files


def instructions(*, root: Path = ROOT, source_references: tuple[str, ...] = ()) -> str:
    reference_lines = ""
    if source_references:
        listed = "\n".join(f"├── {relative}  {RAW_REFERENCES[relative]}" for relative in source_references)
        reference_lines = f"\nTài liệu đối chiếu kèm theo:\n{listed}\n"
    reference_pdf_note = ""
    if PAPI_REFERENCE_PDF not in source_references:
        reference_pdf_note = (
            "\nGói mặc định không kèm PDF báo cáo PAPI 2024. Đây là tài liệu tham khảo, "
            "không cần khi chạy notebook. Bản nguồn vẫn được giữ trong repo:\n"
            f"{PAPI_REFERENCE_PDF}\n"
            "Tùy chọn --include-reference-pdf của script đóng gói trong repo tạo gói kèm PDF này.\n"
        )
    return f"""# Đồ án Học máy · STING và thống kê PAPI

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
| Xem ngay | Mở [báo cáo PDF]({REPORT_PDF}), bản Word, 12 slide hoặc hai bảng Excel bên dưới. Các notebook đã lưu kết quả. |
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
{PACKAGE_NAME}/
├── {REPORT_NAME}       Báo cáo đồ án (Word có mục lục và danh mục tự động)
├── {REPORT_PDF}        Báo cáo PDF có dấu trang
├── {SLIDES_NAME}              Slide thuyết trình 12 trang 16:9
├── {ANALYSIS_NOTEBOOK}             Notebook phân tích chính STING × PAPI (31 ô mã)
├── {EXTENDED_NOTEBOOK}      Notebook phân tích mở rộng (17 ô mã, gồm khởi tạo)
├── {PREPROCESSING_NOTEBOOK}          Notebook tiền xử lý PAPI 6 bước từ 14 Excel gốc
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
{reference_lines}{reference_pdf_note}
2. CHẠY NHANH TRÊN BẢN GIẢI NÉN NGUYÊN GỐC
--------------------------------------------------------------------------------
Giải nén toàn bộ ZIP và mở terminal tại thư mục {PACKAGE_NAME}/.
Dùng Python 3.14. Cần kết nối mạng khi cài nếu máy chưa có các thư viện.

### 2A. Kiểm tra và mở dashboard

Tạo môi trường bằng `python -m venv .venv`. Kích hoạt trong PowerShell bằng
`.\\.venv\\Scripts\\Activate.ps1` hoặc trên macOS/Linux bằng `source .venv/bin/activate`.
Hướng dẫn chi tiết ở reports/huong-dan-dashboard-papi.md.

~~~sh
python --version
python -m pip install {" ".join(_package_pins(root))}
python scripts/deliverables/demo_smoke.py
python -m streamlit run app.py
~~~

Dừng dashboard bằng Ctrl+C trước khi nhập lệnh tiếp theo trong cùng cửa sổ.

### 2B. Chạy lại ba notebook

Dùng môi trường ở mục 2A. Các lệnh lưu bản mới có hậu tố `_chay_lai`, giữ nguyên tệp nộp.

~~~sh
python -m nbconvert --to notebook --execute {PREPROCESSING_NOTEBOOK} --output {Path(PREPROCESSING_NOTEBOOK).stem}_chay_lai
python -m nbconvert --to notebook --execute {ANALYSIS_NOTEBOOK} --output {Path(ANALYSIS_NOTEBOOK).stem}_chay_lai
python -m nbconvert --to notebook --execute {EXTENDED_NOTEBOOK} --output {Path(EXTENDED_NOTEBOOK).stem}_chay_lai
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
  reports/{REPORT_NAME} -> {REPORT_NAME}
  reports/{REPORT_PDF} -> {REPORT_PDF}
  slides/{SLIDES_NAME} -> {SLIDES_NAME}
  notebooks/{ANALYSIS_NOTEBOOK} -> {ANALYSIS_NOTEBOOK}
  notebooks/{EXTENDED_NOTEBOOK} -> {EXTENDED_NOTEBOOK}
  notebooks/{PREPROCESSING_NOTEBOOK} -> {PREPROCESSING_NOTEBOOK}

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
"""


def verify_report_fields(data: bytes) -> None:
    """Reject a draft DOCX whose Word TOC/caption catalogs are empty or out of sync.

    Compare the numbered titles to the cached Word fields in document order.
    Word places the page reference after the first tab in each catalog entry.
    """
    word = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    namespace = f"{{{word['w']}}}"

    def title(paragraph, stop_at_tab):
        parts = []
        for run in paragraph.findall(".//w:r", word):
            for item in run:
                if stop_at_tab and item.tag == namespace + "tab":
                    return " ".join("".join(parts).split())
                if item.tag == namespace + "t":
                    parts.append(item.text or "")
        return " ".join("".join(parts).split())

    with zipfile.ZipFile(io.BytesIO(data)) as docx:
        document = ElementTree.fromstring(docx.read("word/document.xml"))
    toc_chapters = []
    body_chapters = []
    catalog_titles = []
    body_titles = []
    for paragraph in document.findall(".//w:p", word):
        style = paragraph.find("w:pPr/w:pStyle", word)
        name = style.get(namespace + "val") if style is not None else None
        if name in {"TOC1", "Heading1"}:
            content = title(paragraph, stop_at_tab=name == "TOC1")
            if re.match(r"CHƯƠNG \d+\.", content):
                (toc_chapters if name == "TOC1" else body_chapters).append(content)
        elif name in {"TableofFigures", "Caption"}:
            content = title(paragraph, stop_at_tab=name == "TableofFigures")
            if re.match(r"(?:Hình|Bảng) \d+\.", content):
                (catalog_titles if name == "TableofFigures" else body_titles).append(content)
    if (
        len(body_chapters) != 7
        or toc_chapters != body_chapters
        or any(
            not (titles := [line for line in body_titles if line.startswith(label)])
            or titles != [line for line in catalog_titles if line.startswith(label)]
            for label in ("Hình ", "Bảng ")
        )
    ):
        raise ValueError("Mục lục hoặc danh mục Word chưa đầy đủ/không khớp thân bài; chạy update_report_fields.py để cập nhật trường và số trang.")


def _package_pins(root: Path) -> list[str]:
    lines = (root / "requirements.txt").read_text(encoding="utf-8").splitlines()
    pins = {line.split("==", 1)[0]: line for line in lines if "==" in line}
    return [pins[pkg] for pkg in PACKAGED_REQUIREMENTS]


def build_package(
    root: Path,
    output: Path,
    milestone: str = "final",
    *,
    report_source: Path | None = None,
    include_reference_pdf: bool = False,
) -> Path:
    sources = package_files(root, milestone, include_reference_pdf=include_reference_pdf)
    files = {archive_path(p, milestone): role for p, role in sources.items()}
    # Archive source bytes so provenance and the loose mirror use the same hashes.
    payload = {archive_path(p, milestone): (root / p).read_bytes() for p in sources}
    now_dt = time.localtime()[:6]
    mtimes = {
        archive_path(p, milestone): time.localtime((root / p).stat().st_mtime)[:6]
        for p in sources
    }
    for filename in NOTEBOOKS:
        issues = notebook_issues(json.loads(payload[filename]))
        if issues:
            raise ValueError(f"{filename}: " + "; ".join(issues))
    for path, data in list(payload.items()):
        verify_result_csv(path, data)
        if path.endswith(".csv"):
            view = excel_path(path)
            payload[view] = excel_csv(path, data)
            files[view] = f"Bản xem Excel Việt Nam của {path}"
            mtimes[view] = mtimes[path]

    report = REPORT_NAME
    if report_source is not None:
        payload[report] = report_source.read_bytes()
        mtimes[report] = time.localtime(report_source.stat().st_mtime)[:6]
    verify_report_fields(payload[report])

    refs = tuple(relative for relative in RAW_REFERENCES if relative in sources)
    payload["README.md"] = instructions(root=root, source_references=refs).encode("utf-8")
    files["README.md"] = "Hướng dẫn mở và chạy lại đồ án"
    mtimes["README.md"] = now_dt

    manifest = {
        "schema_version": 2,
        "milestone": milestone,
        "root": PACKAGE_NAME,
        "files": [
            {
                "path": p,
                "bytes": len(payload[p]),
                "sha256": sha256(payload[p]),
                "role": files[p],
            }
            for p in sorted(payload)
        ],
    }
    if report_source is not None:
        manifest["report_source"] = report_source.name
    payload[MANIFEST_REL] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    mtimes[MANIFEST_REL] = now_dt

    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"{PACKAGE_NAME}.zip"
    with tempfile.TemporaryDirectory(prefix=".sting-papi-zip-", dir=output) as directory:
        staged = Path(directory) / archive.name
        with zipfile.ZipFile(staged, "w", compression=zipfile.ZIP_DEFLATED) as zipped:
            for path, data in sorted(payload.items(), key=lambda item: ("/" not in item[0], item[0])):
                info = zipfile.ZipInfo(f"{PACKAGE_NAME}/{path}", date_time=mtimes.get(path, now_dt))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                zipped.writestr(info, data)
        verify_package(staged, milestone)
        staged.replace(archive)
    return archive


def check_member(name: str) -> None:
    parts = PurePosixPath(name).parts
    if (
        not parts
        or PurePosixPath(name).is_absolute()
        or ".." in parts
        or "\\" in name
        or ":" in name
        or name != PurePosixPath(name).as_posix()
    ):
        raise ValueError(f"Đường dẫn ZIP không an toàn: {name}")


def verify_result_csv(path: str, data: bytes) -> None:
    """Kiểm tra cấu trúc CSV do dự án xuất và giữ định dạng của dữ liệu nguồn."""
    if path.endswith(".csv") and path.startswith(("data/processed/", "results/")):
        validate_csv(path, data)


def verify_package(archive: Path, milestone: str = "final") -> dict:
    manifest_path = f"{PACKAGE_NAME}/{MANIFEST_REL}"
    with zipfile.ZipFile(archive) as zipped:
        names = zipped.namelist()
        if len(names) != len({p.casefold() for p in names}):
            raise ValueError("ZIP có đường dẫn trùng")
        for info in zipped.infolist():
            check_member(info.filename)
            if stat.S_ISLNK(info.external_attr >> 16):
                raise ValueError("Không chấp nhận symlink trong ZIP")
            if info.date_time[0] <= 1980:
                raise ValueError(f"Timestamp chưa chuẩn (1980): {info.filename}")
        manifest = json.loads(zipped.read(manifest_path))
        if manifest.get("milestone") != milestone or manifest.get("root") != PACKAGE_NAME:
            raise ValueError("Manifest không khớp cấu hình gói nộp")
        rows = manifest["files"]
        expected = {f"{PACKAGE_NAME}/{r['path']}" for r in rows} | {manifest_path}
        if len(expected) != len(rows) + 1 or set(names) != expected:
            raise ValueError("ZIP thiếu/thừa file so với manifest")
        delivery = {f"{PACKAGE_NAME}/{archive_path(p, milestone)}" for p in PACKAGE_FILES_CATALOG}
        views = {
            excel_path(archive_path(p, milestone)): archive_path(p, milestone)
            for p in PACKAGE_FILES_CATALOG if p.endswith(".csv")
        }
        delivery.update(f"{PACKAGE_NAME}/{view}" for view in views)
        delivery.update((manifest_path, f"{PACKAGE_NAME}/README.md"))
        raw_references = {f"{PACKAGE_NAME}/{archive_path(p, milestone)}" for p in RAW_REFERENCES}
        if not delivery <= expected <= (delivery | raw_references):
            raise ValueError("ZIP lệch danh mục tệp nộp")
        verify_report_fields(zipped.read(f"{PACKAGE_NAME}/{REPORT_NAME}"))
        for row in rows:
            data = zipped.read(f"{PACKAGE_NAME}/{row['path']}")
            if len(data) != row["bytes"] or sha256(data) != row["sha256"]:
                raise ValueError(f"Checksum sai: {row['path']}")
            if row["path"] not in views:
                verify_result_csv(row["path"], data)
        for view, source in views.items():
            original = zipped.read(f"{PACKAGE_NAME}/{source}")
            if zipped.read(f"{PACKAGE_NAME}/{view}") != excel_csv(source, original):
                raise ValueError(f"Bản xem {view} không khớp {source}")
        for filename in NOTEBOOKS:
            issues = notebook_issues(json.loads(zipped.read(f"{PACKAGE_NAME}/{filename}")))
            if issues:
                raise ValueError(f"{filename} trong ZIP chưa hoàn tất: " + "; ".join(issues))
        return manifest


def replay_notebook(path: Path, guard: str, log: Path) -> tuple[int, bool]:
    import nbformat
    # Populate the real font cache before the fresh kernel starts. On a first
    # macOS run the cache-build notice otherwise lands in a notebook cell's
    # stderr. Keep the strict stderr gate; do not suppress or remove warnings.
    import matplotlib.font_manager  # noqa: F401

    nb = nbformat.read(path, as_version=4)
    nb.cells.insert(0, nbformat.v4.new_code_cell(guard))
    for cell in nb.cells:
        if cell.cell_type == "code":
            cell.execution_count = None
            cell.outputs = []
    replay_input = path.with_suffix(".replay-input.ipynb")
    replay_output = path.with_suffix(".replayed.ipynb")
    nbformat.write(nb, replay_input)
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in {
            "PYTHONPATH",
            "PYTHONSTARTUP",
            "STING_REPO_ROOT",
            "SUBMISSION_DEMO_NB_PATH",
            "JPY_STARTUP_PATH",
            "MPLBACKEND",
        }
    }
    # Pin the worker count strictly below os.cpu_count() so joblib/loky skips
    # its physical-core probe (`wmic`, absent on some Windows builds); that
    # probe's warning traceback would land in a cell's stderr.
    env.setdefault("LOKY_MAX_CPU_COUNT", str(max((os.cpu_count() or 2) - 1, 1)))
    proc = subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "nbconvert",
            "--to",
            "notebook",
            "--execute",
            str(replay_input),
            "--output",
            replay_output.name,
            "--ExecutePreprocessor.timeout=300",
        ],
        cwd=path.parent,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=600,
    )
    if proc.returncode:
        log.write_text(proc.stdout + proc.stderr, encoding="utf-8")
        raise RuntimeError(f"Chạy lại {path.name} thất bại, xem {log.name}")
    executed = nbformat.read(replay_output, as_version=4)
    issues = notebook_issues(executed)
    if issues:
        diagnostics = [f"Chạy lại {path.name}. Danh sách kiểm tra tính cả ô cách ly đầu tiên.", *issues]
        code_cells = (cell for cell in executed.cells if cell.cell_type == "code")
        for number, cell in enumerate(code_cells):
            for output in cell.outputs:
                if output.output_type == "stream" and output.name == "stderr":
                    detail = "".join(output.text).rstrip()
                    position = f"ô code gốc {number}" if number else "ô cách ly"
                    diagnostics.extend((f"stderr ở {position}", detail))
        content = "\n".join(diagnostics) + "\n"
        for home_path in {str(Path.home()), Path.home().as_posix()}:
            content = content.replace(home_path, "<HOME>")
        log.write_text(content, encoding="utf-8")
        raise ValueError(f"Chạy lại {path.name} chưa đạt. Xem {log.name}. " + "; ".join(issues))
    return sum(c.cell_type == "code" for c in executed.cells[1:]), bool(proc.stderr.strip())


def replay_package(archive: Path, output: Path) -> dict:
    """Extract the ZIP and replay all notebooks with the audit isolation guard."""
    manifest = verify_package(archive)
    scratch = Path(tempfile.gettempdir()).resolve()
    with tempfile.TemporaryDirectory(prefix="kiểm tra gói ", dir=scratch) as temporary:
        temporary_path = Path(temporary).resolve()
        if temporary_path.parent != scratch:
            raise ValueError("Scratch ngoài vùng cho phép")
        with zipfile.ZipFile(archive) as zipped:
            zipped.extractall(temporary_path)
        package = temporary_path / PACKAGE_NAME
        guard = f'''import os, sys
from pathlib import Path
_allowed = Path({str(package)!r}).resolve()
_blocked = [Path(p).resolve() for p in {list(map(str, [ROOT, Path.home() / "Downloads"]))!r}]
def _isolation_guard(event, args):
    if event not in ("open", "os.listdir", "os.scandir") or not args:
        return
    if not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    try:
        target = Path(os.fsdecode(args[0])).resolve()
    except (OSError, ValueError):
        return
    if target.is_relative_to(_allowed):
        return
    if any(target.is_relative_to(p) for p in _blocked):
        raise PermissionError("Isolated replay attempted to read original workspace/Downloads")
sys.addaudithook(_isolation_guard)
print("Isolation guard enabled")
'''
        preprocessing_cells, preprocessing_messages = replay_notebook(
            package / PREPROCESSING_NOTEBOOK, guard, output / "replay-preprocessing.log"
        )
        code_cells, messages = replay_notebook(
            package / ANALYSIS_NOTEBOOK, guard, output / "replay-analysis.log"
        )
        extended_cells, extended_messages = replay_notebook(
            package / EXTENDED_NOTEBOOK, guard, output / "replay-extended.log"
        )
        return {
            "package": PACKAGE_NAME,
            "status": "PASS",
            "sha256": sha256(archive.read_bytes()),
            "code_cells": code_cells,
            "appendix_code_cells": extended_cells,
            "preprocessing_code_cells": preprocessing_cells,
            "isolation_guard": True,
            "python": sys.version.split()[0],
            "system": platform.system(),
            "launcher_messages": messages or extended_messages or preprocessing_messages,
            "engine": "nbconvert.ExecutePreprocessor",
            "external_jupyter_kernel_replay": True,
            "fresh_subprocess_per_notebook": True,
            "input_outputs_cleared": True,
            "manifest_files": len(manifest["files"]),
            "archive_bytes": archive.stat().st_size,
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }


def sync_loose_deliverable(archive: Path, output: Path) -> Path:
    """Keep submissions/Nhom15_STING_PAPI/ an exact unpacked mirror of the verified ZIP."""
    output = output.resolve()
    target_dir = output / PACKAGE_NAME
    if target_dir.is_symlink() or target_dir.resolve() != target_dir:
        raise ValueError("Thư mục gói giải nén phải nằm trực tiếp trong thư mục đầu ra.")
    with tempfile.TemporaryDirectory(prefix=".sting-papi-mirror-", dir=output) as directory:
        staging = Path(directory)
        with zipfile.ZipFile(archive) as zipped:
            zipped.extractall(staging)
        staged = staging / PACKAGE_NAME
        backup = output / f"{staging.name}-previous"
        if target_dir.exists():
            target_dir.replace(backup)
        try:
            staged.replace(target_dir)
        except OSError:
            if backup.exists():
                backup.replace(target_dir)
            raise
        if backup.exists() and backup.resolve().parent == output:
            shutil.rmtree(backup)
    return target_dir


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--report-source", type=Path, help="Báo cáo DOCX tùy chọn đóng gói theo tên chuẩn")
    parser.add_argument(
        "--include-reference-pdf", action="store_true",
        help="Kèm PDF báo cáo PAPI 2024 tham khảo trong ZIP (mặc định giữ PDF ở repo)",
    )
    parser.add_argument("--verify", action="store_true", help="Kiểm tra ZIP và chạy lại cả ba notebook trong môi trường cách ly")
    args = parser.parse_args()
    args.output_dir = args.output_dir.resolve()
    archive = args.output_dir / f"{PACKAGE_NAME}.zip"

    if args.verify:
        # Never leave an earlier PASS receipt after a failed replay attempt.
        (args.output_dir / "verification.json").unlink(missing_ok=True)
        receipt = replay_package(archive, args.output_dir)
        (args.output_dir / "verification.json").write_text(
            json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(
            f"{PACKAGE_NAME}: PASS ({receipt['preprocessing_code_cells']} preprocessing, "
            f"{receipt['code_cells']} analysis, {receipt['appendix_code_cells']} extended analysis code cells, "
            f"Python {receipt['python']}, {receipt['system']})"
        )
        return 0

    (args.output_dir / "verification.json").unlink(missing_ok=True)
    archive = build_package(
        ROOT, args.output_dir, "final", report_source=args.report_source,
        include_reference_pdf=args.include_reference_pdf,
    )
    manifest = verify_package(archive, "final")
    if args.output_dir == OUTPUT.resolve():
        sync_loose_deliverable(archive, args.output_dir)
    print(f"{archive.name}: {len(manifest['files']) + 1} files, {archive.stat().st_size / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
