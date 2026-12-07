"""Sinh và chạy notebook phân tích chính STING–PAPI cùng notebook phụ lục.

Cách dùng:
    python scripts/notebooks/gen_final_analysis.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from base64 import b64decode
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import nbformat as nbf
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "notebooks" / "Nhom15_STING_PAPI.ipynb"
APPENDIX_OUT = OUT.with_name("Nhom15_STING_PAPI_PhuLuc.ipynb")
KERNELSPEC = {"display_name": "Python 3", "language": "python", "name": "python3"}

PROJECT_ROOT_SETUP = """import sys
from pathlib import Path

_PROJECT_MARKERS = (
    "src/sting.py",
    "src/preprocessing.py",
    "scripts/common/midterm_clustering.py",
    "data/processed/papi_panel_63_2011_2024.csv",
    "models/predict_config.json",
)


def _find_project_root() -> Path:
    cwd = Path.cwd().resolve()
    for candidate in (cwd, *cwd.parents):
        if all((candidate / marker).is_file() for marker in _PROJECT_MARKERS):
            return candidate
    raise FileNotFoundError(
        "Không tìm thấy thư mục chứa mã nguồn và dữ liệu PAPI. "
        "Hãy mở notebook tại thư mục gốc đồ án hoặc thư mục gói đã giải nén."
    )


ROOT = _find_project_root()
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
"""


@contextmanager
def _publication_lock(target: Path) -> Iterator[None]:
    lock_path = target.parent / ".ipynb_checkpoints" / f".{target.name}.publish.lock"
    lock_path.parent.mkdir(exist_ok=True)
    with lock_path.open("a+b") as lock_file:
        try:
            if os.name == "nt":
                import msvcrt

                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError("Không giữ được khóa cập nhật notebook.") from error
        yield


def build_notebook() -> nbf.NotebookNode:
    cells: list = []
    md = cells.append
    cd = cells.append

    md(nbf.v4.new_markdown_cell("""# ỨNG DỤNG THUẬT TOÁN PHÂN CỤM DỰA TRÊN LƯỚI STING ĐỂ PHÂN TÍCH ĐẶC ĐIỂM VÀ SỰ BIẾN ĐỘNG CỦA CÁC CHỈ SỐ QUẢN TRỊ, HÀNH CHÍNH CÔNG TẠI 63 TỈNH, THÀNH PHỐ VIỆT NAM DỰA TRÊN DỮ LIỆU PAPI GIAI ĐOẠN 2011–2024

*APPLICATION OF STING GRID-BASED CLUSTERING TO ANALYZE GOVERNANCE AND PUBLIC ADMINISTRATION PERFORMANCE PATTERNS AND TEMPORAL CHANGES ACROSS 63 VIETNAMESE PROVINCES USING PAPI DATA (2011–2024)*

**Đồ án môn Học máy (`MALE431984`) · Nhóm 15 · Chủ đề 6 — Grid-based clustering (STING)**<br>
Nguyễn Tiến Sơn (`24110054`) · Trần Thị Ngọc Quyên (`24110051`) · **GVHD:** ThS. Lê Minh Tân<br>
**Tài liệu nền tảng & Nguồn dữ liệu:** [STING (Wang, Yang & Muntz, VLDB 1997)](https://www.vldb.org/conf/1997/P186.PDF) · [CLIQUE (Agrawal et al., SIGMOD 1998)](https://doi.org/10.1145/276304.276314) · [CECODES–UNDP PAPI](https://papi.org.vn/du-lieu-papi/) · [Mendeley Data (CC BY 4.0)](https://doi.org/10.17632/wbk42j9wc8.1) · [GitHub Repository](https://github.com/JasonTM17/Grid_Based_Sociology)

**Hướng dẫn chạy lại.** Giải nén toàn bộ gói nộp, cài thư viện theo `HUONG_DAN.txt` rồi chọn **Restart Kernel → Run All**. Notebook này có 15 ô mã. Các phần 1–5 và 6.1 có bước tính trực tiếp từ mã và dữ liệu. Phần 6.2 đọc bảng và hình đã tính từ `results/`.

**Tài liệu đi kèm.** [Notebook tiền xử lý](Nhom15_TienXuLy_PAPI.ipynb) trình bày 6 bước từ 14 tệp Excel gốc. [Notebook phụ lục A–I](Nhom15_STING_PAPI_PhuLuc.ipynb) trình bày các phân tích mở rộng. Mục 6.7 của `Nhom15_BaoCao_STING_PAPI.docx` giải thích cách tính ô, phép chiếu CLIQUE và dự báo Ridge.

**Đối chiếu số ô trong báo cáo.** Notebook chính dùng mã `01/15`–`15/15`, tính từ ô khởi tạo. Notebook phụ lục và notebook tiền xử lý có số ô riêng.

### Quy ước mẫu số và Mục lục điều hướng

Để tránh nhầm lẫn khi đọc bảng và biểu đồ, mọi phép thử giữ nguyên quy ước mẫu số dưới đây:
- Panel PAPI tích hợp có `882` dòng (`63` tỉnh × `14` năm `2011–2024`, giữ ô thiếu dữ liệu).
- `869`: Quan sát đủ cả hai chỉ tiêu chính (`4.2` & `6.1`) trong toàn kỳ `2011–2024` (dùng cho kiểm chứng bất biến z-score).
- `808`: Tập lịch sử huấn luyện `2011–2023` dùng để fit `StandardScaler` và lưới STING đóng băng (`16×16`, `min_count=5`, kề 4 hướng).
- `738`: Cặp chuyển tiếp `(t → t+1)` lịch sử `<= 2023` đủ 8 đặc trưng năm `t` và cả hai đích `4.2, 6.1` năm `t+1`.
- `61` tỉnh đủ hai điểm năm 2024 để gán lên lưới cố định. Có 48 vào Cụm 2, 12 vào ô thưa và 1 vào ô rỗng. Nhãn −1 áp dụng cho 13 tỉnh ở ô thưa hoặc ô rỗng. Hai tỉnh thiếu dữ liệu nằm ngoài mẫu 61 tỉnh.
- `59`: Số tỉnh đủ bộ cặp đối chiếu `2023→2024` trong nhánh dự báo điểm và Joint 2D Conformal `90%`.
- `63`: Toàn bộ 63 tỉnh, thành phố trong bảng tổng hợp và phân tích quỹ đạo `2011–2024`.

| Mục | Nội dung phân tích & kiểm chứng | Code cell | Chế độ thực thi | Đối chiếu Word / Slide |
|---|---|---|---|---|
| **Khởi tạo** | Định vị gốc dự án, tập trung toàn bộ import (`late_imp = 0`) & nạp `panel` | `#01` | Trực tiếp (`data/`) | Chuẩn tái lập |
| **Phần 1.1–1.2** | Lý thuyết STING, 5 công thức & 6 nhóm cải tiến; lưới `3×3` & 240 điểm Gauss (`ULP`, `expm1`) | `#02–#03` | Trực tiếp (`src/`) | Chương 2 · Slide 3 |
| **Phần 2.1–2.2** | Tiền xử lý 6 bước từ 14 Excel gốc, `scale_audit`, độ nhạy CV & chuẩn hóa z-score Lạng Sơn | `#04–#06` | Trực tiếp (`src/`) | Chương 3 · Slide 2 |
| **Phần 3.1–3.2** | Phân cụm STING `16×16`, cây 3 tầng, truy vấn top-down, K-Means/DBSCAN, bất biến z-score & độ nhạy | `#07–#11` | Trực tiếp (`src/`) | Chương 4–5 · Slide 4–5 |
| **Phần 4** | STING đơn năm (`2011–2024`), chuyển tiếp `2023→2024` (`59` tỉnh) & truy vết Lạng Sơn | `#12` | Trực tiếp (`src/`) | Chương 5.4 · Slide 7 |
| **Phần 5** | Thống kê 4 nhóm mô tả trên `63` tỉnh năm `2024` và `5` tỉnh giữ nhãn | `#13` | Trực tiếp (`scripts/`) | Mục 5.3 · Slide 6, 13 |
| **Phần 6.1–6.2** | Dự báo `2024` bằng Ridge (`364` kịch bản sai số) & đối chiếu nguồn ngoài (`PCI`, `ODM`, `GRDP`, `WDI`) | `#14–#15` | `6.1` Trực tiếp / `6.2` `results/` | Mục 6.1–6.2 · Slide 8, 11 |
| **Phần 7** | Kết luận tổng hợp, giới hạn diễn giải & danh mục tài liệu tham khảo (DOI/URL) | Tổng hợp | — | Chương 7 · Slide 15 |"""))

    cd(nbf.v4.new_code_cell("""# [Khởi tạo | Cell 01/15] Thư viện chuẩn, tìm gốc dự án & tập trung toàn bộ import (late_imp = 0)
import json
import math
from collections import Counter
""" + PROJECT_ROOT_SETUP + """

# 2. Nạp tập trung toàn bộ thư viện khoa học & module src/, scripts/ ngay tại Cell #01
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from IPython.display import Image, Markdown, display
from matplotlib.patches import FancyArrowPatch, Rectangle
from sklearn.cluster import DBSCAN, KMeans
from sklearn.datasets import make_blobs
from sklearn.metrics import (
    adjusted_rand_score,
    silhouette_score,
)
from sklearn.preprocessing import StandardScaler

from preprocessing import (
    ALLOWLIST_FEATURES,
    FEATURE_LABELS,
    PREPROCESSING_PIPELINE,
    check_external_integration,
    feature_selection_summary,
    run_preprocessing_pipeline,
    run_sting_preprocessing_experiments,
    scale_audit,
)
from scripts.analysis.stakeholder_summary import build_stakeholder_tables, customer_display_frame
from scripts.common.fig_style import CLUSTER_COLORS, PALETTE, apply_style, style_context
from scripts.common.midterm_clustering import (
    CELL_Z_EXAMPLE,
    DBSCAN_OPTIONS,
    FEATURES,
    GRID,
    K_CANDIDATES,
    KMEANS_OPTIONS,
    THRESHOLDS,
    clustered_silhouette,
    comparison_figure,
    fit_grid,
    hierarchy_levels_figure,
    kmeans_elbow_figure,
    noise_and_trap_figure,
    raw_dbscan_radius,
    reference_grid_assignments,
    reference_grid_trace_figure,
    scaling_comparison_figure,
    sensitivity_grid_figure,
    sting_steps_figure,
)
from scripts.common.papi_forecast import (
    ORIGIN_YEAR,
    TARGETS,
    forecast_from_history,
    scenario_auc,
    score_forecast,
)
from scripts.common.papi_pred_common import (
    GRID_ASSIGNMENT_LABELS,
    describe_grid_assignment,
    load_panel,
)
from sting import STING

apply_style()


# 3. Hàm hỗ trợ hiển thị Markdown và nạp panel PAPI 882×41 làm chuẩn chung
def show_md(text: str) -> None:
    display(Markdown(text))


panel = load_panel()
assert panel.shape == (882, 41)
assert not panel.duplicated(["province_code", "year"]).any()
print(f"Bảng PAPI có {len(panel)} quan sát tỉnh–năm và {panel.shape[1]} cột.")
print(
    f"Phạm vi gồm {panel.province_code.nunique()} tỉnh, thành phố giai đoạn "
    f"{panel.year.min()}–{panel.year.max()}."
)"""))

    md(nbf.v4.new_markdown_cell(r"""## Phần 1. Lý thuyết STING, cài đặt từ đầu và kiểm chứng giả lập

### 1.1 Phương pháp STING, hệ thống 5 công thức & 6 nhóm điểm custom cải tiến

**Thuật toán nền tảng STING** (*STatistical INformation Grid*) được **Wei Wang, Jiong Yang và Richard R. Muntz** công bố tại [Hội nghị VLDB 1997](https://www.vldb.org/conf/1997/P186.PDF) nhằm phân rã không gian đặc trưng $d$ chiều thành cấu trúc cây $L$ tầng phân cấp và trả lời truy vấn / gom cụm độc lập với cỡ mẫu khi đã tích lũy thống kê ô. Đối chiếu VLDB '97 với cài đặt trong `src/sting.py` và `src/high_dim.py`:

1. **Độ phân giải tầng & ánh xạ chỉ số ô (kẹp biên trên tránh hụt ULP):**
   $$R_\ell = f^\ell, \quad K_\ell = f^{d\ell}, \quad \Delta_j = \frac{u_j - l_j}{R}, \quad c_j(x) = \min\!\left(\left\lfloor \frac{x_j - l_j}{\Delta_j} \right\rfloor,\, R - 1\right)$$
2. **Tích lũy thống kê & truy hồi gộp đáy–lên.** `_accumulate()` sắp xếp mã ô và tính thống kê trực tiếp tại từng tầng. `_merge_cells()` chỉ gộp các ô đã được chọn trong truy vấn.
   $$n = \sum_{i\in C(c)} n_i, \quad \mu = \frac{\sum_i n_i \mu_i}{n}, \quad s = \sqrt{\frac{\sum_i n_i (s_i^2 + \mu_i^2)}{n} - \mu^2}, \quad \min = \min_i l_i, \quad \max = \max_i u_i$$
3. **Xác suất truy vấn hộp siêu chữ nhật $Q = \prod_{j=1}^d [a_j, b_j]$ (VLDB '97 dùng `NORMAL`/`UNIFORM`; `src/sting.py::_cell_rect_prob()` lược bỏ `dist`/`UNIFORM` và dùng $P_j^{(N)}$ khi $s_j > 0$, hoặc kiểm tra điểm $\mu_j \in [a_j, b_j]$ khi $s_j \le 0$):**
   $$P_j^{(N)} = \Phi\!\left(\frac{b_j - \mu_j}{s_j}\right) - \Phi\!\left(\frac{a_j - \mu_j}{s_j}\right), \quad P_j^{(U)} = \frac{\max(0, \min(b_j, \max_j) - \max(a_j, \min_j))}{\max_j - \min_j}, \quad P_1 = \prod_{j=1}^d P_j$$
4. **Cắt nhánh xác suất ổn định số học ở `query_top_down()` (khử triệt tiêu dấu phẩy động):**
   $$p_{\text{any}} = 1 - (1 - P_1)^n = -\operatorname{expm1}\!\bigl(n \cdot \operatorname{log1p}(-P_1)\bigr), \quad \hat{n}_{\text{rel}} = n \cdot P_1, \quad \text{giữ nhánh} \iff p_{\text{any}} \ge 1 - \text{conf}$$
5. **Kiểm định heuristic `significance_z` trong `_is_dense()` & quan hệ liên thông $L_\infty / L_1$ tổng quát ở chiều $d$:**
   $$z_{\text{sig}} = \frac{|\mu_{\text{con}} - \mu_{\text{cha}}|}{s_{\text{cha}} / \sqrt{n_{\text{con}}}}, \quad c \sim_k c' \iff \|c - c'\|_\infty = 1 \wedge \|c - c'\|_1 \le k, \quad |N_k| = \sum_{r=1}^k \binom{d}{r} 2^r$$

| Khía cạnh | STING gốc (Wang, Yang & Muntz, VLDB '97) | Cài đặt custom cải tiến của Nhóm 15 (`src/sting.py`, `src/high_dim.py`) |
|---|---|---|
| **1. Ánh xạ biên ô & thống kê ô** | Lưu thêm `dist` (`NORMAL/UNIFORM`); chia $[l_j, u_j]$ | Lược bỏ `dist`/`UNIFORM`, dùng CDF chuẩn (`s_j>0`); `_accumulate()` kẹp cứng `bounds_max_` chống hụt ULP |
| **2. Xác suất `p_any`** | $1 - (1 - P_1)^n$ | `query_top_down()`: dùng `-math.expm1(n * math.log1p(-P_1))` chống tràn về `0.0` khi $P_1 < 10^{-16}$ |
| **3. Duyệt con & lân cận** | Quét đủ $f^d$ ô con và $3^d$ độ lệch | Dùng `child_map` & `itertools.combinations`/`product` ($2d$ hoặc $\sum \binom{d}{r}2^r$), tránh bùng nổ $f^d, 3^d$ |
| **4. Kiến trúc & `NaN`** | Truy vấn vùng trên dữ liệu tĩnh | Tách API Học máy `fit() -> cluster() -> predict()`, loại thiếu cấu trúc trước `predict()` để không đánh đồng nhiễu `−1` |
| **5. Bộ lọc `significance_z`** | Xét chênh lệch con–cha | Giữ tùy chọn `significance_z` nhưng tắt mặc định (`None`) vì mẫu con $\subset$ ô cha vi phạm độc lập |
| **6. Dữ liệu 3D–8D** | Kích thước lưới tăng theo $R^d$. Ở phép thử 16 ô mỗi trục, cấu hình 4D không còn ô dày | Bổ sung `QuantileWarper`, `QuantileSTING` (hiệu chuẩn $\tau_{\text{eff}}$) & `SubspaceCLIQUE` ([Agrawal et al., SIGMOD '98](https://doi.org/10.1145/276304.276314)) |

Ví dụ tối thiểu 15 điểm trên lưới `3 × 3` với ngưỡng `min_count = 3` minh họa cơ chế: các ô dày của hai nhóm `7` điểm chỉ kề góc nên tách thành **2 cụm riêng**, còn `1` điểm lẻ ở `(0, 1)` mang nhãn nhiễu `−1`."""))

    cd(nbf.v4.new_code_cell("""# [Phần 1.1 | Cell 02/15] Minh họa cơ chế gom cụm STING trên lưới tối giản 3 × 3 (min_count = 3)
# 1. Tạo lưới 3x3 gồm 15 điểm (hai cụm x 7 điểm chỉ kề góc và 1 điểm lẻ ở (0, 1))
counts_3x3 = np.array([[4, 3, 0], [1, 0, 4], [0, 0, 3]])
positions_3x3 = [(col, 2 - row) for row in range(3) for col in range(3)]
points_3x3 = np.repeat(positions_3x3, counts_3x3.ravel(), axis=0)
model_3x3 = STING(n_levels=2, factor=3, min_count=3).fit(points_3x3)
labels_3x3 = model_3x3.cluster(level=1, connectivity=1)

# 2. Kiểm chứng số điểm từng ô, kích thước 2 cụm và vẽ sơ đồ 4 bước STING
cell_counts = np.zeros_like(counts_3x3)
for (x_idx, y_idx), cell in model_3x3.cells_[1].items():
    cell_counts[2 - y_idx, x_idx] = cell.count
print("Số điểm trong từng ô lưới 3×3:")
print(cell_counts)
assert np.array_equal(cell_counts, counts_3x3)

group_sizes = sorted(np.bincount(labels_3x3[labels_3x3 >= 0]).tolist())
noise_count_3x3 = int((labels_3x3 == -1).sum())
assert group_sizes == [7, 7] and noise_count_3x3 == 1
print(f"{model_3x3.n_clusters_} cụm, mỗi cụm {group_sizes[0]} điểm. {noise_count_3x3} điểm nhiễu.")
fig_steps = sting_steps_figure()
show_md("**Hình 1.1.** Minh họa quy trình 4 bước STING trên lưới tối giản `3×3` (`min_count = 3`, kề 4 hướng).")
plt.show()"""))

    md(nbf.v4.new_markdown_cell("""### 1.2 Kiểm chứng trên dữ liệu giả lập (240 điểm Gauss) & các cải tiến số học STING

Nhóm sinh 240 điểm từ 2 cụm Gauss (`make_blobs`) để kiểm chứng: (i) bảo toàn tổng số điểm qua mọi tầng lưới, (ii) mức khớp **ARI** ([Hubert & Arabie, 1985](https://doi.org/10.1007/BF01908075)) với nhãn tham chiếu, (iii) bảo toàn đủ 240/240 điểm nằm sát biên trên `bounds_max_` khi truy vấn toàn miền (`_accumulate`), và (iv) ổn định số học của `-expm1(n * log1p(-P_1))` ở vùng xác suất nhỏ."""))

    cd(nbf.v4.new_code_cell("""# [Phần 1.2 | Cell 03/15] Kiểm chứng giả lập 240 điểm Gauss, biên ULP & ổn định expm1/log1p
# 1. Sinh 240 điểm từ 2 cụm Gauss và phân cụm ở mức 2 (16x16)
X_syn, y_syn_true = make_blobs(
    n_samples=240, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=42
)
m_syn = STING(n_levels=3, factor=4, min_count=3).fit(X_syn)
lab_syn = m_syn.cluster(level=2, connectivity=1)
for cells_at_level in m_syn.cells_.values():
    assert sum(cell.count for cell in cells_at_level.values()) == len(y_syn_true)
ari_syn = adjusted_rand_score(y_syn_true, lab_syn)
assert ari_syn >= 0.9

# 2. Kiểm chứng 2 điểm custom số học: bảo toàn biên ULP toàn miền và log-expm1
full_box = [(float(m_syn.bounds_min_[j]), float(m_syn.bounds_max_[j])) for j in range(2)]
assert m_syn.query_rect(full_box, level=2)["count"] == len(X_syn)
p_test, n_test = 1e-18, 10**18
p_naive = 1.0 - (1.0 - p_test) ** n_test
p_stable = -math.expm1(n_test * math.log1p(-p_test))
assert p_naive == 0.0 and abs(p_stable - (1.0 - math.exp(-1.0))) < 1e-9
print(
    f"Dữ liệu giả lập 240 điểm: ARI = {ari_syn:.3f} | {m_syn.n_clusters_} cụm | "
    f"Tỷ lệ nhiễu {(lab_syn == -1).mean():.1%} | Bảo toàn full_box = 240/240 | "
    f"p_any(1e-18, 1e18): naive={p_naive:.1f} vs expm1={p_stable:.4f}."
)

# 3. Trực quan hóa nhãn tham chiếu và kết quả STING mức 2 (16x16)
res_syn = m_syn.factor ** 2
lo_s, hi_s = m_syn.bounds_min_, m_syn.bounds_max_
step_s = (hi_s - lo_s) / res_syn
with style_context():
    fig_s, axes_s = plt.subplots(1, 2, figsize=(9.6, 4.0), dpi=140, sharex=True, sharey=True, layout="constrained")
    for gid in sorted(set(y_syn_true)):
        mk = y_syn_true == gid
        axes_s[0].scatter(X_syn[mk, 0], X_syn[mk, 1], s=18, color=CLUSTER_COLORS[gid], label=f"Nhóm {gid} ({int(mk.sum())})")
    axes_s[0].set_title("Nhãn tham chiếu (240 điểm Gauss)")
    axes_s[0].set_xlabel("x1")
    axes_s[0].set_ylabel("x2")
    axes_s[0].grid(alpha=0.18)
    axes_s[0].legend(loc="upper left", fontsize=8.5)

    for i in range(1, res_syn):
        axes_s[1].axvline(lo_s[0] + i * step_s[0], color="#DCE4EC", linewidth=0.45, zorder=0.5)
        axes_s[1].axhline(lo_s[1] + i * step_s[1], color="#DCE4EC", linewidth=0.45, zorder=0.5)
    for idx_cell, cid in m_syn.label_of_.items():
        cell = m_syn.cells_[2][idx_cell]
        axes_s[1].add_patch(Rectangle(cell.bounds_min, *(cell.bounds_max - cell.bounds_min),
                                      facecolor="none", edgecolor=CLUSTER_COLORS[cid], linewidth=0.9, zorder=1.5))
    ns_s = lab_syn == -1
    axes_s[1].scatter(X_syn[ns_s, 0], X_syn[ns_s, 1], s=26, color=PALETTE["gray"], marker="x",
                      label=f"Nhiễu −1 ({int(ns_s.sum())})", zorder=3)
    for cid in sorted(set(lab_syn[lab_syn >= 0])):
        mk = lab_syn == cid
        axes_s[1].scatter(X_syn[mk, 0], X_syn[mk, 1], s=18, color=CLUSTER_COLORS[cid],
                          label=f"Cụm {cid} ({int(mk.sum())})", zorder=2.5)
    axes_s[1].set_title(f"STING mức 2 (16×16) · ARI = {ari_syn:.3f}")
    axes_s[1].set_xlabel("x1")
    axes_s[1].grid(alpha=0.18)
    axes_s[1].legend(loc="upper left", fontsize=8.5)
    show_md("**Hình 1.2.** Đối chiếu nhãn tham chiếu Gauss và kết quả gom cụm STING `16×16` trên `240` điểm giả lập.")
    plt.show()"""))

    md(nbf.v4.new_markdown_cell("""## Phần 2. Dữ liệu PAPI 2011–2024, tiền xử lý và chuẩn hóa z-score

### 2.1 Chuỗi tiền xử lý 6 bước và sàng lọc thang đo

- **Bảng PAPI 2011–2024** ([CECODES, VFF-CRT, RTA & UNDP](https://papi.org.vn/du-lieu-papi/), `papi_panel_63_2011_2024.csv`): **882 quan sát** (`63 tỉnh × 14 năm`) và **41 cột** (`39` cột số — đạt yêu cầu tối thiểu `≥ 500 × 10`), khớp tuyệt đối 0,0 sai lệch trên 5.118 ô giao với [Mendeley Data (Le et al., 2026)](https://doi.org/10.17632/wbk42j9wc8.1).
- **Chuỗi `PREPROCESSING_PIPELINE` (`src/preprocessing.py`)**:
  1. **Làm sạch:** khử trùng khóa `(province_code, year)` (`0` trùng), quy `109` ô `0.0 → NaN` khớp quy ước Mendeley, tách `4.284` ô thiếu cấu trúc (`d7/d8` từ 2018) khỏi `365` ô thiếu trong cửa sổ (`13` dòng thiếu `sd_4_2` hoặc `sd_6_1`), giữ `869` quan sát đủ cả hai chỉ tiêu (gồm `61/63` tỉnh năm 2024); kiểm tra miền `[0, 10]` và `scale_audit` (`23/37` cột có bước nhảy cần đối chiếu workbook); đánh dấu ngoại lai `|z| > 3` nhưng **giữ nguyên điểm thật** vì xóa làm co biên lưới.
  2. **Tích hợp & chống rò rỉ:** khớp `1–1` với `external_master_63_2011_2024.csv` (`882 × 59`); học `StandardScaler` duy nhất trên `2011–2023` khi dựng lưới dự báo/gán 2024.

#### 2.1.1 Thực thi chuỗi tiền xử lý & kiểm định thang đo"""))

    cd(nbf.v4.new_code_cell("""# [Phần 2.1a | Cell 04/15] Chạy lại PREPROCESSING_PIPELINE 6 bước & kiểm chứng scale_audit
# 1. Nạp cấu hình STING đã chốt và chạy lại trọn vẹn PREPROCESSING_PIPELINE từ 14 Excel gốc
cfg = json.loads((ROOT / "models/predict_config.json").read_text(encoding="utf-8"))
feats = list(FEATURES)
assert feats == list(cfg["features"])
print("Hai chỉ tiêu PAPI dùng cho STING:")
for feature in feats:
    print(f"  • {cfg['feature_labels'][feature]} ({feature})")
print("Cấu hình STING:", cfg["sting"])

prep_state = run_preprocessing_pipeline(ROOT, features=feats)
pd.testing.assert_frame_equal(
    prep_state["panel"],
    panel.sort_values(["province_code", "year"]).reset_index(drop=True),
    check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12,
)
print(f"Đã chạy lại {len(PREPROCESSING_PIPELINE)} bước PREPROCESSING_PIPELINE từ 14 Excel gốc — khớp 100% bảng 882×41.")
show_md("**Bảng 2.1.** Nhật ký tái lập 6 bước `PREPROCESSING_PIPELINE` từ 14 workbook PAPI gốc.")
display(pd.DataFrame(prep_state["log"], columns=["Bước trong PREPROCESSING_PIPELINE", "Kết quả thực thi"]))

# 2. Đối chiếu bảng kiểm tra tiền xử lý và metadata thang đo 37 chỉ tiêu
audit = pd.read_csv(ROOT / "results/preprocessing_audit.csv")
show_md("**Bảng 2.2.** Bảng kiểm toán tiền xử lý (`results/preprocessing_audit.csv`). Cleaning bỏ bản sao toàn dòng và báo lỗi với khóa trùng nhưng nội dung khác. Bước ghép bảng từ chối mọi khóa lặp còn lại.")
display(audit[["stage", "test", "result", "decision"]].rename(columns={
    "stage": "Giai đoạn", "test": "Kiểm tra", "result": "Kết quả", "decision": "Quyết định",
}))

scale_meta = pd.read_csv(ROOT / "data/processed/papi_panel_scale_metadata.csv")
scale_flags = scale_audit(panel)
assert len(scale_meta) == 37 and len(scale_flags) == 23
chosen_meta = scale_meta.loc[scale_meta["cot"].isin(feats)]
assert (chosen_meta["thang_2011_2020"] == chosen_meta["thang_2021_2024"]).all()

# 3. Kiểm tra khớp one_to_one với external_master và sàng lọc 8 tiểu chỉ tiêu trong allowlist
ext_info = check_external_integration(panel, ROOT / "data/processed/external_master_63_2011_2024.csv")
assert ext_info["shape"] == (882, 59) and ext_info["cardinality"] == "one_to_one" and ext_info["same_keys"]

fs_summary, _ = feature_selection_summary(
    panel, prep_state["score_cols"], candidate_features=ALLOWLIST_FEATURES,
    flagged_names=prep_state["training_flagged_names"],
)
show_md("**Bảng 2.3.** Tổng hợp phương sai, tương quan và cờ `scale_audit` của 8 tiểu chỉ tiêu sạch (`≤ 2023`).")
display(fs_summary[["Tên chỉ tiêu", "Min (≤cutoff)", "Max (≤cutoff)", "Phương sai (ddof=0)", "|r| max với biến khác", "Bị cờ scale_audit"]].round(4))

# 4. Đối chiếu tác động của các kịch bản làm sạch & biến đổi lên chính lưới STING 16x16
exp_df, _ = run_sting_preprocessing_experiments(panel, sting_cfg=cfg["sting"], features=feats)
show_md("**Bảng 2.4.** Thực nghiệm độ nhạy tiền xử lý trên lưới STING `16×16` (`2011–2023`).")
display(exp_df)"""))

    md(nbf.v4.new_markdown_cell("""#### 2.1.2 Trực quan hóa cấu trúc ô thiếu, bước nhảy thang đo và độ nhạy CV (2017–2022)

Ba biểu đồ sau tóm tắt kết quả kiểm chứng tiền xử lý: `(1)` phần lớn ô thiếu là thiếu cấu trúc ngoài cửa sổ thu thập (`4.284` ô), `(2)` các chỉ tiêu đổi thang như `sd_5_4` / `sd_2_1` bộc lộ bước nhảy rõ so với độ ổn định của `(sd_4_2, sd_6_1)`, và `(3)` phương án chọn **A (`dropna`)** không thua kém điền thiếu **B** hoặc cắt Winsorize **C** trên cross-validation `2017–2022`."""))

    cd(nbf.v4.new_code_cell(r"""# [Phần 2.1b | Cell 05/15] Trực quan hóa phân tách ô thiếu, bước nhảy thang đo & độ nhạy CV
sens = pd.read_csv(ROOT / "results/preprocessing_sensitivity.csv")
by_year = prep_state["missing_summary"]["by_year"]
yearly_means = panel.groupby("year")[["sd_5_4", "sd_2_1", "sd_4_2", "sd_6_1"]].mean()

with style_context():
    fig, (ax_m, ax_s, ax_cv) = plt.subplots(1, 3, figsize=(13.6, 3.95), dpi=140, layout="constrained")
    # 1. Ô thiếu cấu trúc vs trong giai đoạn thu thập
    yrs = by_year["Năm"].to_numpy()
    s_miss = by_year["Thiếu cấu trúc (ngoài cửa sổ)"].to_numpy()
    w_miss = by_year["Thiếu trong cửa sổ"].to_numpy()
    ax_m.bar(yrs, s_miss, color="#CBD5E1", label=f"Ngoài cửa sổ ({int(s_miss.sum())})")
    ax_m.bar(yrs, w_miss, bottom=s_miss, color="#D55E00", label=f"Trong cửa sổ ({int(w_miss.sum())})")
    ax_m.set_title("1. Ô thiếu cấu trúc vs trong giai đoạn", fontsize=10.2)
    ax_m.set_xlabel("Năm")
    ax_m.set_ylabel("Số ô thiếu / 37 cột")
    ax_m.set_xticks(yrs[::3])
    ax_m.grid(axis="y", alpha=0.18)
    ax_m.legend(loc="upper right", fontsize=7.8, framealpha=0.92)

    # 2. Quỹ đạo trung bình năm minh họa scale_audit
    ax_s.plot(yearly_means.index, yearly_means["sd_5_4"], "o-", color="#D55E00", lw=1.6, label="sd_5_4 (đổi thang 2021)")
    ax_s.plot(yearly_means.index, yearly_means["sd_2_1"], "s--", color=PALETTE["purple"], lw=1.5, label="sd_2_1 (nhảy 2018)")
    ax_s.plot(yearly_means.index, yearly_means["sd_4_2"], "o-", color=PALETTE["blue"], lw=1.9, label="sd_4_2 (chọn)")
    ax_s.plot(yearly_means.index, yearly_means["sd_6_1"], "^-", color=PALETTE["green"], lw=1.9, label="sd_6_1 (chọn)")
    ax_s.axvline(2021, color="#94A3B8", linestyle=":", lw=1.1)
    ax_s.set_title("2. Kiểm tra bước nhảy thang đo", fontsize=10.2)
    ax_s.set_xlabel("Năm")
    ax_s.set_ylabel("Trung bình 63 tỉnh")
    ax_s.set_xticks(yrs[::3])
    ax_s.grid(alpha=0.18)
    ax_s.legend(loc="upper left", fontsize=7.6, framealpha=0.92)

    # 3. Đối chiếu độ nhạy biến thể A / B / C trên CV 2017–2022
    models_order = [("regression", "ridge", "Ridge\n(R²)"), ("classification", "logistic regression", "Logistic\n(F1)"), ("classification", "gaussian naive bayes", "GNB\n(F1)")]
    x_m = np.arange(len(models_order))
    w_m = 0.25
    colors_v = {"A": PALETTE["blue"], "B": PALETTE["orange"], "C": PALETTE["green"]}
    labels_v = {"A": "A: dropna (chọn)", "B": "B: SimpleImputer(median)", "C": "C: Winsorize |z|≤3"}
    for idx_v, var in enumerate(("A", "B", "C")):
        vals = [float(sens.loc[(sens.task == t) & (sens.model == m) & (sens.variant == var), "value_cv"].iat[0]) for t, m, _ in models_order]
        errs = [float(sens.loc[(sens.task == t) & (sens.model == m) & (sens.variant == var), "cv_std"].iat[0]) for t, m, _ in models_order]
        ax_cv.bar(x_m + (idx_v - 1) * w_m, vals, width=w_m, color=colors_v[var], yerr=errs if var == "A" else None,
                  capsize=3, label=labels_v[var], alpha=0.9)
    ax_cv.set_xticks(x_m, [lbl for _, _, lbl in models_order], fontsize=8.8)
    ax_cv.set_ylim(0.0, 0.72)
    ax_cv.set_ylabel("Điểm CV (± std biến thể A)")
    ax_cv.set_title("3. Độ nhạy tiền xử lý (CV 2017–2022)", fontsize=10.2)
    ax_cv.grid(axis="y", alpha=0.18)
    ax_cv.legend(loc="upper left", fontsize=7.4, framealpha=0.92)
    fig.suptitle("Tổng hợp tiền xử lý PAPI: Làm sạch, Sàng lọc thang đo và Độ nhạy", fontsize=12.0)
    show_md("**Hình 2.1.** Tổng hợp trực quan phân tách ô thiếu, kiểm định thang đo và độ nhạy CV các phương án tiền xử lý.")
    plt.show()"""))

    md(nbf.v4.new_markdown_cell(r"""### 2.2 Chuẩn hóa z-score từ số liệu thật & bất biến affine STING (ví dụ Lạng Sơn 2024)

Trên `869` quan sát đủ hai chỉ tiêu giai đoạn 2011–2024 (trong đó năm 2024 đóng góp `61/63` tỉnh), mỗi trục được chuẩn hóa bằng phép biến đổi z-score (`StandardScaler`, chia $n$ tức `ddof=0`):

$$z_j(x) = \frac{x_j - \mu_j}{\sigma_j} \implies \frac{z_j(x) - z_j(l_j)}{z_j(u_j) - z_j(l_j)} = \frac{x_j - l_j}{u_j - l_j}$$

Nhờ triệt tiêu hoàn toàn hằng số tịnh tiến $\mu_j$ và hệ số co giãn $\sigma_j > 0$, STING chia lưới đều theo biên $[l_j, u_j]$ bảo toàn **100% chỉ số ô** trước/sau chuẩn hóa. Trên mẫu mô tả toàn kỳ, **Lạng Sơn năm 2024** đạt `z_4.2 = 0,9005` và `z_6.1 = 0,3737`. Phần 4 tính lại ví dụ với scaler và lưới tham chiếu fit đến hết năm 2023."""))

    cd(nbf.v4.new_code_cell("""# [Phần 2.2 | Cell 06/15] Kiểm chứng phép tính chuẩn hóa z-score trên Lạng Sơn 2024
# 1. Fit StandardScaler toàn kỳ 869 quan sát đủ cặp (4.2, 6.1)
complete = panel.dropna(subset=feats).copy()
Xraw = complete[feats].to_numpy(dtype=float)
full_scaler = StandardScaler().fit(complete[feats])
Xz = full_scaler.transform(complete[feats])

total_2024 = int(panel.year.eq(2024).sum())
eligible_2024_cnt = int(complete.year.eq(2024).sum())
missing_cells = int(panel[feats].isna().sum().sum())
print(f"869 quan sát đủ hai chỉ tiêu ({len(complete)}/882); năm 2024 đóng góp {eligible_2024_cnt}/{total_2024} quan sát.")
print(f"Hai chỉ tiêu có {missing_cells} ô thiếu trên {len(panel) - len(complete)} dòng tỉnh–năm.")

# 2. Kiểm chứng công thức thủ công z = (x - mu) / sigma trên Lạng Sơn 2024
example_mask = complete.province_vi.eq("Lạng Sơn") & complete.year.eq(2024)
example_raw = complete.loc[example_mask, feats].iloc[0].to_numpy()
means_full = complete[feats].mean().to_numpy()
stds_full = complete[feats].std(ddof=0).to_numpy()
z_example = (example_raw - means_full) / stds_full
np.testing.assert_allclose(z_example, full_scaler.transform(complete.loc[example_mask, feats])[0])
for feature, x_v, mu_v, sig_v, z_v in zip(feats, example_raw, means_full, stds_full, z_example, strict=True):
    print(f"Lạng Sơn 2024 · {feature}: ({x_v:.6f} − {mu_v:.6f}) / {sig_v:.6f} = {z_v:.4f}")
show_md("**Bảng 2.5.** Kiểm chứng chuẩn hóa z-score (`ddof=0`) của Lạng Sơn năm 2024 trên mẫu toàn kỳ `2011–2024`.")
display(pd.DataFrame({
    "Chỉ tiêu": [FEATURE_LABELS[f] for f in feats],
    "Điểm gốc x": example_raw,
    "Trung bình μ": means_full,
    "Độ lệch chuẩn σ": stds_full,
    "z-score": z_example,
}).round(4))"""))

    md(nbf.v4.new_markdown_cell("""## Phần 3. Phân cụm STING trên PAPI, đối chiếu K-Means/DBSCAN & độ nhạy

### 3.1 STING trên toàn kỳ 869 quan sát vs lưới tham chiếu 2011–2023 (808 quan sát)

- Trên toàn mẫu **869 quan sát (2011–2024)**, lưới `16 × 16` (`min_count = 5`, kề 4 hướng) tạo **56 ô dày thành 3 vùng liên thông**: cụm lớn **677 quan sát (52 ô dày)**, hai cụm nhỏ **16 (3 ô)** và **5 (1 ô)**, còn lại **171/869 điểm nhiễu (19,7%)**. Trong `171` điểm `−1`, có tới **`162/171` điểm nằm trong khung `|z| ≤ 3`** (nhiễu là ô thưa hợp lệ chứ không phải ngoại lai `|z| > 3`!). Nếu xóa `9` điểm `|z| > 3` rồi dựng lại lưới trên `860` điểm, biên co lại khiến số cụm thành `4` và nhiễu tăng lên `173/860 (20,1%)`.
- Để kiểm tra ngoài mẫu cho năm 2024, nhánh chính của đồ án tách rạch ròi: **fit `StandardScaler` và lưới STING duy nhất trên 808 quan sát giai đoạn 2011–2023** (tạo `629 + 16 + 5` điểm vào cụm, `158` điểm nhiễu `19,6%`) và khớp 100% nhãn đã khóa trong `results/predict_all_years.csv`.

#### 3.1.1 Phân cụm lưới 16×16 (869 điểm toàn kỳ) & tái lập lưới đóng băng (808 điểm)"""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.1a | Cell 07/15] Phân cụm STING 16×16 trên 869 điểm & kiểm tra tái lập artifact 2011–2023 (808 điểm)
# 1. Phân cụm STING 16x16 trên 869 quan sát toàn kỳ và phản biện việc cắt ngoại lai |z| > 3
grid_model, lab = fit_grid(Xz)
points_per_cluster = Counter(lab)
cells_per_cluster = Counter(grid_model.label_of_.values())
cell_stats = grid_model.cells_[grid_model.cluster_level_]
grid_width = GRID["factor"] ** GRID["cluster_level"]

print(f"{len(grid_model.label_of_)} ô dày tạo thành {grid_model.n_clusters_} vùng liên thông.")
for grp in sorted(cells_per_cluster):
    print(f"Cụm {grp}: {cells_per_cluster[grp]} ô dày, {points_per_cluster[grp]} quan sát.")
noise_all = points_per_cluster[-1]
print(f"Nhiễu: {noise_all}/{len(lab)} quan sát ({noise_all / len(lab):.1%}).")

z_flag = (np.abs(Xz) > 3).any(axis=1)
sparse_no_flag = int(((lab == -1) & ~z_flag).sum())
print(f"{sparse_no_flag}/{noise_all} điểm nhãn −1 có |z| ≤ 3 trên cả hai trục.")
trimmed_all, trimmed_all_lab = fit_grid(Xz[~z_flag])
trimmed_all_noise = int((trimmed_all_lab == -1).sum())
print(
    f"Nếu loại {z_flag.sum()} điểm |z| > 3 rồi dựng lại lưới trên {len(trimmed_all_lab)} điểm: "
    f"{trimmed_all.n_clusters_} cụm, {trimmed_all_noise}/{len(trimmed_all_lab)} điểm nhiễu "
    f"({trimmed_all_noise / len(trimmed_all_lab):.1%})."
)

# 2. Định vị ô lưới của Lạng Sơn 2024 trên lưới mô tả toàn kỳ
step_grid = (grid_model.bounds_max_ - grid_model.bounds_min_) / grid_width
rel_pos = (z_example - grid_model.bounds_min_) / step_grid
example_cell = tuple(np.clip(np.floor(rel_pos).astype(int), 0, grid_width - 1).tolist())
example_label = grid_model.label_of_.get(example_cell, -1)
print(f"Trên lưới mô tả 2011–2024, Lạng Sơn 2024 vào ô {example_cell} có {cell_stats[example_cell].count} quan sát và nhãn {example_label}.")

# 3. Dựng lưới đóng băng 2011-2023 (808 điểm) và kiểm tra tái lập artifact predict_all_years.csv & model .pkl
params = cfg["sting"]
train = panel[panel.year <= 2023].dropna(subset=feats)
scaler = StandardScaler().fit(train[feats])
train_scaled = scaler.transform(train[feats])
sting = STING(n_levels=params["n_levels"], factor=params["factor"], min_count=params["min_count"]).fit(train_scaled)
train_labels = sting.cluster(level=params["cluster_level"], connectivity=params["connectivity"])

eligible = panel.dropna(subset=feats)
keys = ["province_code", "year"]
rebuilt = eligible[keys + feats].assign(pred_cluster=sting.predict(scaler.transform(eligible[feats])))
saved = pd.read_csv(ROOT / "results/predict_all_years.csv")
comparison = rebuilt.merge(saved, on=keys, suffixes=("_rebuilt", "_saved"), validate="one_to_one")
assert len(comparison) == len(saved) == len(eligible)
np.testing.assert_array_equal(comparison.pred_cluster_rebuilt, comparison.pred_cluster_saved)
np.testing.assert_allclose(
    comparison[[f"{f}_rebuilt" for f in feats]], comparison[[f"{f}_saved" for f in feats]],
    rtol=0, atol=1e-14,
)
np.testing.assert_array_equal(sting.predict(scaler.transform(saved[feats])), saved.pred_cluster)
loaded_sting = STING.load(ROOT / "models/sting_predict_model.pkl")
scale_info = json.loads((ROOT / "models/sting_predict_scaler.json").read_text(encoding="utf-8"))
loaded_scaled = (eligible[feats].to_numpy() - np.array(scale_info["mean"])) / np.array(scale_info["scale"])
np.testing.assert_array_equal(loaded_sting.predict(loaded_scaled), rebuilt.pred_cluster.to_numpy())
print(f"Tái lập lưới 2011–2023: {len(comparison)}/{len(saved)} nhãn khớp tuyệt đối với results/predict_all_years.csv.")
print(f"Gán lại từ chính hai cột điểm trong CSV: {len(saved)}/{len(saved)} nhãn khớp.")"""))

    md(nbf.v4.new_markdown_cell(r"""#### 3.1.2 Cây phân cấp 3 tầng STING, truy vấn top-down vs query_rect và bản chất nhãn nhiễu −1

Kiểm chứng trực quan cấu trúc 3 tầng `1×1 → 4×4 → 16×16` của STING, đối chiếu kết quả truy vấn hộp $[0;\, 2{,}5]^2$ giữa cắt tỉa từ trên xuống `query_top_down(confidence=0.95)` và quét đáy `query_rect()`, đồng thời minh họa `162/171` điểm nhãn `−1` thực chất là điểm hợp lệ nằm trong ô thưa chứ không phải ngoại lai `|z| > 3`."""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.1b | Cell 08/15] Cây phân cấp 3 tầng STING & đối chứng truy vấn top-down vs query_rect
# 1. Trực quan hóa cây phân cấp 3 tầng của STING
fig_h = hierarchy_levels_figure(Xz)
show_md("**Hình 3.1.** Cấu trúc cây phân cấp 3 tầng STING (`1×1 → 4×4 → 16×16`) trên `869` quan sát PAPI.")
plt.show()

# 2. Kiểm chứng query_top_down khớp 100% query_rect trên hộp [0; 2.5]^2
q_box = [(0.0, 2.5), (0.0, 2.5)]
res_full = grid_model.query_rect(q_box, level=grid_model.cluster_level_)
res_td = grid_model.query_top_down(q_box, confidence=0.95, level=grid_model.cluster_level_)
assert res_td["count"] == res_full["count"]
np.testing.assert_allclose(res_td["mean"], res_full["mean"])
exact_q = int(((Xz >= [0.0, 0.0]) & (Xz <= [2.5, 2.5])).all(axis=1).sum())
print(f"Truy vấn từ trên xuống tổng hợp {res_td['count']} điểm trong các ô nằm trọn vùng [0; 2,5]².")
print(f"Đếm trực tiếp từng điểm trong vùng: {exact_q} điểm.")

# 3. Trực quan hóa bản chất nhãn nhiễu -1 vs bẫy ngoại lai |z| > 3
fig_n = noise_and_trap_figure(Xz, grid_model, lab, title_prefix="PAPI 2011–2024")
show_md("**Hình 3.2.** So sánh nhãn `−1` ngoài vùng dày với cờ ngoại lai `|z| > 3`.")
plt.show()"""))

    md(nbf.v4.new_markdown_cell(r"""### 3.2 Đối chiếu K-Means, DBSCAN, bất biến chuẩn hóa z-score và độ nhạy tham số

1. **Chọn `k = 2` cho K-Means** ([MacQueen, 1967](https://projecteuclid.org/bsmsp/1200512992); [Lloyd, 1982](https://doi.org/10.1109/TIT.1982.1056489)) qua cực đại [Silhouette](https://doi.org/10.1016/0377-0427(87)90125-7) (`k = 2: 0,4472` trên 869 điểm; `0,445` trên 808 điểm train):
   $$s(i) = \frac{b(i) - a(i)}{\max\bigl(a(i), b(i)\bigr)}, \qquad \text{ARI} = \frac{\text{RI} - \mathbb{E}[\text{RI}]}{\max(\text{RI}) - \mathbb{E}[\text{RI}]}$$
2. **So sánh công bằng trên cùng tập giao không nhiễu** (cả mẫu toàn kỳ `680/869` lẫn mẫu train `631/808`): đọc Silhouette, [Davies–Bouldin](https://doi.org/10.1109/TPAMI.1979.4766909) và [Calinski–Harabasz](https://doi.org/10.1080/03610927408827101) kèm tỷ lệ nhiễu của STING và [DBSCAN (Ester et al., KDD '96)](https://dl.acm.org/doi/10.5555/3001460.3001507).
3. **Vai trò z-score (`StandardScaler`):** Vì lưới chia đều theo biên `[min, max]` từng trục, biến đổi tuyến tính giữ nguyên **869/869 chỉ số ô** của STING, trong khi K-Means `k = 2` làm **68/869 điểm đổi nhóm** (`ARI = 0,7103`) và DBSCAN có bán kính tương đương làm **8/869 điểm đổi trạng thái nhiễu**.
4. **Độ nhạy cấu hình STING** theo ngưỡng `min_count` (3 / 5 / 8), mức lưới (0 / 1 / 2), quy tắc kề 8 hướng (`connectivity = 2`) và bộ lọc heuristic ô con–ô cha `significance_z = 2,0`. Bộ lọc này không phải kiểm định z độc lập ở mức tin cậy 95%, vì ô con nằm trong ô cha; cấu hình chính tắt mặc định (`None`).

#### 3.2.1 Đối chiếu K-Means (k=2..5) và DBSCAN trên cùng tập giao không nhiễu (680 điểm)"""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.2a | Cell 09/15] Đối chiếu K-Means (k=2..5) & DBSCAN trên tập giao không nhiễu
# 1. Quét K-Means k=2..5 và chọn k cực đại hóa Silhouette
models_km = {}
sil_by_k = {}
for k_val in K_CANDIDATES:
    fit_k = KMeans(n_clusters=k_val, **KMEANS_OPTIONS).fit(Xz)
    models_km[k_val] = fit_k
    sil_by_k[k_val] = silhouette_score(Xz, fit_k.labels_)
    print(f"k={k_val}  |  Silhouette = {sil_by_k[k_val]:.4f}")

best_k = max(sil_by_k, key=sil_by_k.get)
km_all = models_km[best_k]
print(f"K-means chọn k={best_k} trong các giá trị đã thử và gán đủ {len(km_all.labels_)} điểm.")

# 2. So sánh công bằng STING, K-Means và DBSCAN trên tập giao 680 điểm không nhiễu
db_all = DBSCAN(**DBSCAN_OPTIONS).fit(Xz)
assign_869 = {"STING": lab, f"K-means k={best_k}": km_all.labels_, "DBSCAN": db_all.labels_, "K-means k=3": models_km[3].labels_}
common_680 = (lab >= 0) & (db_all.labels_ >= 0)
print(f"Silhouette trên cùng {common_680.sum()}/{len(lab)} điểm (toàn kỳ 869):")
rows_cmp = []
for mname, lbls in assign_869.items():
    sil_c = silhouette_score(Xz[common_680], lbls[common_680])
    print(f"  {mname} | silhouette cùng tập = {sil_c:.4f}")
    rows_cmp.append((mname, len(set(lbls[lbls >= 0])), int((lbls == -1).sum()), clustered_silhouette(Xz, lbls), sil_c))
show_md("**Bảng 3.1.** Đối chiếu phân cụm STING, K-Means và DBSCAN trên toàn kỳ (`869`) và tập giao không nhiễu (`680`).")
display(pd.DataFrame(rows_cmp, columns=["Phương pháp (869)", "Số cụm", "Điểm nhiễu", "Silhouette riêng", "Silhouette trên 680 điểm"]).round(4))

biggest_cid = max(cells_per_cluster, key=points_per_cluster.get)
for k_val in (2, 3):
    ct = pd.crosstab(lab, models_km[k_val].labels_)
    sizes = sorted(ct.loc[biggest_cid].tolist(), reverse=True)
    print(f"K-means k={k_val} chia {points_per_cluster[biggest_cid]} điểm Cụm lớn STING thành {' + '.join(map(str, sizes))}.")

# 3. Trực quan hóa đường khuỷu K-Means và bản đồ 3 phương pháp
fig_elb = kmeans_elbow_figure(Xz)
show_md("**Hình 3.3.** Biểu đồ Inertia & Silhouette của K-Means theo `k = 2..5` trên PAPI chuẩn hóa.")
plt.show()
fig_cmp_mid = comparison_figure(Xz, grid_model, lab, km_all)
show_md("**Hình 3.4.** So sánh phân bố cụm giữa STING (`16×16`), K-Means (`k = 2`) và DBSCAN.")
plt.show()"""))

    md(nbf.v4.new_markdown_cell("""#### 3.2.2 Kiểm chứng bất biến chuẩn hóa z-score: STING vs K-Means & DBSCAN (869 điểm)

Đối chứng trực tiếp phân cụm trên **dữ liệu gốc chưa chuẩn hóa** (`Xraw`) và **dữ liệu đã chuẩn hóa z-score** (`Xz`): lưới STING bảo toàn **869/869 điểm giữ nguyên chỉ số ô và nhãn cụm**, trong khi K-Means (`k = 2`) đổi nhóm `68/869` điểm và DBSCAN (bán kính quy đổi $\\varepsilon_{\\text{raw}}$) làm `8/869` điểm đổi trạng thái nhiễu."""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.2b | Cell 10/15] Chứng minh bất biến chuẩn hóa z-score STING vs K-Means & DBSCAN (869 điểm)
# 1. Đối chứng chỉ số ô & nhãn STING trên Xraw vs Xz
raw_grid, raw_labels = fit_grid(Xraw)
idx_raw = raw_grid.point_cell_index(grid_model.cluster_level_)
idx_z = grid_model.point_cell_index(grid_model.cluster_level_)
print(f"STING: {int((idx_raw == idx_z).all(axis=1).sum())}/{len(lab)} điểm cùng chỉ số ô, {int((raw_labels == lab).sum())}/{len(lab)} nhãn trùng.")

# 2. K-Means k=2 và DBSCAN trước/sau chuẩn hóa z-score
km2_raw = KMeans(n_clusters=2, **KMEANS_OPTIONS).fit_predict(Xraw)
km2_z = models_km[2].labels_
same_ids = int((km2_raw == km2_z).sum())
km2_disp = km2_z if same_ids >= len(km2_z) - same_ids else 1 - km2_z
km_changed = km2_raw != km2_disp
print(f"K-means k=2: {int(km_changed.sum())}/{len(km2_z)} điểm đổi nhóm sau ghép tên cụm. ARI = {adjusted_rand_score(km2_raw, km2_z):.4f}.")

eps_raw = raw_dbscan_radius(full_scaler.scale_)
db_raw = DBSCAN(eps=eps_raw, min_samples=DBSCAN_OPTIONS["min_samples"]).fit_predict(Xraw)
db_changed = (db_raw == -1) != (db_all.labels_ == -1)
print(
    f"DBSCAN: ε gốc = {eps_raw:.4f}, {len(set(db_raw[db_raw >= 0]))} cụm, {(db_raw == -1).sum()} nhiễu → "
    f"sau chuẩn hóa {len(set(db_all.labels_[db_all.labels_ >= 0]))} cụm, {(db_all.labels_ == -1).sum()} nhiễu, "
    f"{int(db_changed.sum())}/{len(db_raw)} điểm đổi trạng thái nhiễu "
    f"({int(((db_raw >= 0) & (db_all.labels_ == -1)).sum())} sang nhiễu, {int(((db_raw == -1) & (db_all.labels_ >= 0)).sum())} vào cụm)."
)

# 3. Xuất biểu đồ đối chiếu (giữ tag papi-zscore-comparison cho pipeline kiểm chứng)
fig_scale = scaling_comparison_figure(Xz, grid_model, (
    ("STING", raw_labels, lab, raw_labels != lab),
    ("K-means k = 2", km2_raw, km2_disp, km_changed),
    ("DBSCAN", db_raw, db_all.labels_, db_changed),
))
show_md("**Hình 3.5.** So sánh mức độ bất biến chuẩn hóa z-score của STING (`869/869`) so với K-Means và DBSCAN.")
plt.show()""", metadata={"tags": ["papi-zscore-comparison"]}))

    md(nbf.v4.new_markdown_cell("""#### 3.2.3 Phân tích độ nhạy siêu tham số STING & tổng hợp đối chứng trên 808 điểm huấn luyện

Quét ngưỡng mật độ `min_count ∈ {3, 5, 8}`, độ phân giải tầng lưới (`1×1 → 4×4 → 16×16`), quy tắc liên thông 8 hướng (`connectivity = 2`) và bộ lọc `significance_z = 2.0`, sau đó đối chiếu bảng tổng hợp `results/metrics.csv` trên tập lịch sử `808` quan sát (`2011–2023`)."""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.2c | Cell 11/15] Độ nhạy min_count, độ phân giải 1×1..16×16, kề 8 hướng & significance_z
# 1. Quét độ nhạy min_count, độ phân giải tầng, kề 8 hướng và bộ lọc significance_z
for th in THRESHOLDS:
    t_m, t_l = fit_grid(Xz, min_count=th)
    t_n = int((t_l == -1).sum())
    print(f"Ngưỡng {th}  |  {t_m.n_clusters_} cụm  |  {t_n}/{len(t_l)} nhiễu ({t_n / len(t_l):.1%})")
lv_m = STING(n_levels=GRID["n_levels"], factor=GRID["factor"], min_count=GRID["min_count"]).fit(Xz)
for gl in range(lv_m.n_levels):
    gl_l = lv_m.cluster(level=gl, connectivity=GRID["connectivity"])
    w_g = lv_m.factor ** gl
    print(f"Lưới {w_g} × {w_g} | {len(lv_m.label_of_)} ô dày | {lv_m.n_clusters_} cụm | {int((gl_l == -1).sum())}/{len(gl_l)} nhiễu")
c8_l = lv_m.cluster(level=GRID["cluster_level"], connectivity=2)
print(f"Kề 8 hướng (connectivity=2) | {len(lv_m.label_of_)} ô dày | {lv_m.n_clusters_} cụm | {int((c8_l == -1).sum())}/{len(c8_l)} nhiễu")
flt_m, flt_l = fit_grid(Xz, significance_z=CELL_Z_EXAMPLE)
print(f"Thêm significance_z={CELL_Z_EXAMPLE:.1f}: {len(flt_m.label_of_)} ô đạt, {flt_m.n_clusters_} cụm, {int((flt_l == -1).sum())}/{len(lab)} điểm nhiễu.")

# 2. Biểu đồ độ nhạy lưới STING theo các cấu hình
fig_sens = sensitivity_grid_figure(Xz)
show_md("**Hình 3.6.** Độ nhạy hình học cụm STING theo `min_count`, độ phân giải lưới và quy tắc liên thông.")
plt.show()

# 3. Đối chiếu bảng metrics chính thức trên 808 điểm huấn luyện (2011–2023)
metrics_csv = pd.read_csv(ROOT / "results/metrics.csv")
show_md("**Bảng 3.2.** Bảng tổng hợp chỉ số phân cụm đối chứng trên 808 điểm huấn luyện (`2011–2023`).")
show_md(metrics_csv[metrics_csv.scope == "pooled 2011-2023"].to_markdown(index=False))"""))

    md(nbf.v4.new_markdown_cell(r"""## Phần 4. STING theo từng năm (2011–2024) & Dịch chuyển trên lưới cố định

Phân cụm độc lập từng năm (`60–63` điểm/năm trên lưới `3 × 3`, `min_count = 3`). Ma trận dịch chuyển 2023–2024 bên dưới dùng chung lưới tham chiếu `16 × 16` được dựng từ `808` quan sát 2011–2023.

Trong ví dụ truy vết Lạng Sơn, mỗi trục được chuẩn hóa thành `z` rồi ánh xạ vào chỉ số ô $(c_1, c_2)$ trên lưới cố định theo công thức kẹp biên trên:

$$u_j = \frac{z_j - l_j}{(u_j^{\max} - l_j)/16}, \qquad c_j = \min\bigl(\max(\lfloor u_j \rfloor, 0),\, 15\bigr), \qquad j \in \{4.2,\, 6.1\}$$

Bảng hiện số làm tròn để đọc, còn phép gán dùng độ chính xác dấu phẩy động đầy đủ; số đếm trên hình lấy từ `808` quan sát tham chiếu và có tính điểm lịch sử năm 2023."""))

    cd(nbf.v4.new_code_cell("""# [Phần 4 | Cell 12/15] Phân cụm đơn năm 2011–2024, dịch chuyển 59 tỉnh & truy vết Lạng Sơn
# 1. Kết quả phân cụm độc lập từng năm (2011–2024) trên lưới 3x3
per_year = pd.read_csv(ROOT / "results/per_year.csv")
show_md("**Bảng 4.1.** Kết quả phân cụm STING độc lập từng năm giai đoạn `2011–2024` (`lưới 3×3`, `min_count = 3`).")
show_md(per_year.to_markdown(index=False))
single_cluster_years = int(per_year["k"].eq(1).sum())
print(f"{single_cluster_years}/{len(per_year)} năm có một cụm với lưới 3 × 3 và min_count=3.")

# 2. Gán 63 tỉnh năm 2024 và ma trận dịch chuyển 59 tỉnh ghép cặp 2023->2024 trên lưới cố định 2011–2023
observed_grid = describe_grid_assignment(panel.loc[panel.year.eq(2024)], feats, scaler, sting)
status_counts = observed_grid.grid_status.value_counts().rename(index=GRID_ASSIGNMENT_LABELS)
show_md("**Bảng 4.2.** Phân bố kết quả gán 63 tỉnh năm 2024 lên lưới tham chiếu cố định `16×16`.")
display(status_counts.rename("Số tỉnh").rename_axis("Kết quả gán 2024").to_frame())

paired = (
    rebuilt[rebuilt.year.isin([2023, 2024])]
    .pivot(index="province_code", columns="year", values="pred_cluster")
    .dropna()
    .astype(int)
)
transition = pd.crosstab(paired[2023], paired[2024], rownames=["Năm 2023"], colnames=["Năm 2024"])
transition = transition.rename(index={2: "Cụm lớn", -1: "Nhiễu"}, columns={2: "Cụm lớn", -1: "Nhiễu"})
print(f"Đối chiếu {len(paired)} tỉnh ghép cặp 2023→2024: {transition.loc['Cụm lớn', 'Nhiễu']} tỉnh sang ô thưa, {transition.loc['Nhiễu', 'Cụm lớn']} tỉnh vào cụm.")
show_md("**Bảng 4.3.** Ma trận dịch chuyển `59` tỉnh đủ điểm cả hai năm `2023 → 2024` trên lưới cố định.")
display(transition)

# 3. Truy vết chi tiết tọa độ, chỉ số ô và đường đi của Lạng Sơn (2023 -> 2024)
lang_son_code = panel.loc[panel.province_vi.eq("Lạng Sơn"), "province_code"].iat[0]
lang_son = panel.loc[panel.province_code.eq(lang_son_code) & panel.year.isin([2023, 2024])].sort_values("year")
trace = describe_grid_assignment(lang_son, feats, scaler, sting)
trace_z = scaler.transform(trace[feats])
side = sting.factor ** sting.cluster_level_
width = (sting.bounds_max_ - sting.bounds_min_) / side
trace_pos = (trace_z - sting.bounds_min_) / width
assert trace.grid_cell.notna().all()
trace_indices = np.clip(np.floor(trace_pos).astype(int), 0, side - 1)
assert [str(tuple(map(int, cell))) for cell in trace_indices] == trace.grid_cell.tolist()
np.testing.assert_array_equal(trace.cluster.to_numpy(dtype=int), paired.loc[lang_son_code, [2023, 2024]])


def format_point_pairs(points):
    return [f"({x:.4f}, {y:.4f})" for x, y in points]


trace_table = pd.DataFrame({
    "Năm": trace.year,
    "Điểm gốc (4.2, 6.1)": format_point_pairs(trace[feats].to_numpy()),
    "z-score": format_point_pairs(trace_z),
    "Vị trí chia ô u": format_point_pairs(trace_pos),
    "Ô (i, j)": trace.grid_cell,
    "Điểm tham chiếu": trace.reference_count,
    "Nhãn STING": trace.cluster,
})
show_md("### Truy vết Lạng Sơn trên lưới tham chiếu")
show_md(trace_table.to_markdown(index=False))
trace_figure = reference_grid_trace_figure(sting, scaler, trace, feats, trace_indices)
endpoints = " đến ".join(f"điểm năm {row.year} ở ô {row.grid_cell}" for row in trace.itertuples())
display(trace_figure, metadata={"image/png": {"alt": f"Mũi tên nối {endpoints} trên lưới tham chiếu."}})
plt.close(trace_figure)
show_md("Nền tô màu biểu thị ô thuộc cụm. Mũi tên nối hai quan sát theo thứ tự 2023 đến 2024.")

# 4. Bản đồ hành chính và tiến trình dịch chuyển không gian PAPI qua các mốc năm
fig_captions_p4 = (
    ("map_2020.png", "**Hình 4.2.** Bản đồ nhãn STING năm 2020 của 63 tỉnh trên lưới tham chiếu 2011–2023 (`results/figs/map_2020.png`)."),
    ("map_2024.png", "**Hình 4.3.** Tâm địa lý của 61 tỉnh đủ điểm PAPI năm 2024, tô theo nhãn STING (`results/figs/map_2024.png`)."),
    ("evolution.png", "**Hình 4.4.** Nhãn STING của 63 tỉnh từ `2011–2024` trên lưới tham chiếu 2011–2023. Xám là ngoài vùng dày, trắng là thiếu điểm (`results/figs/evolution.png`)."),
    ("predict_2024.png", "**Hình 4.5.** Phân bố 61 tỉnh đủ điểm năm 2024 trên lưới tham chiếu `16×16` (`results/figs/predict_2024.png`)."),
)
for fig_name, cap in fig_captions_p4:
    show_md(cap)
    display(Image(filename=str(ROOT / "results/figs" / fig_name)))""", metadata={"tags": ["papi-reference-grid-trace"]}))

    md(nbf.v4.new_markdown_cell(r"""## Phần 5. Thống kê trên 63 tỉnh năm 2024

Phần này kết hợp nhãn STING (`-1, 0, 1, 2`), vị trí ô lưới `(i, j)` và điểm PAPI để mô tả kết quả năm 2024 trên 63 tỉnh, thành phố. Nhóm thống kê vị trí so với vùng dày và theo dõi sự thay đổi nhãn giữa các năm.

$$\tau_{6.1} = Q_{0{,}25}^{(C2)} - 0{,}5 \cdot \mathrm{IQR}^{(C2)} \approx 1{,}8791, \qquad m_{4.2} = \mathrm{Med}^{(C2)}(4.2) \approx 2{,}0317$$

1. **Mô tả 63 tỉnh bằng bốn nhóm:** 48 tỉnh trong vùng dày, 8 tỉnh ngoài vùng dày về phía điểm cao, 5 tỉnh ngoài vùng dày có điểm `6.1` thấp và 2 tỉnh thiếu dữ liệu. Ngưỡng $\tau_{6.1} \approx 1{,}8791$ tính từ 48 tỉnh trong Cụm 2 năm 2024. Đây là quy tắc hậu xử lý để mô tả điểm quan sát của năm 2024.
2. **Theo dõi việc giữ nhãn:** 5 tỉnh thuộc Cụm 2 ở cả 14 năm (`Phú Thọ, Đà Nẵng, Bình Định, Ninh Thuận, Vĩnh Long`) trên cùng lưới tham chiếu. Giữ nhãn không chứng minh chất lượng dịch vụ ổn định. Có 7 tỉnh trong Cụm 2 cũng thấp hơn ngưỡng `6.1` trên.
3. **Mô tả dịch chuyển 2023 → 2024:** trong 59 tỉnh đủ dữ liệu cả hai năm, 7 tỉnh rời vùng dày và 5 tỉnh đi vào. Trong 7 tỉnh rời vùng dày, 5 thuộc phía điểm cao và 2 có `6.1` thấp theo quy tắc 2024; nhãn không xác định nguyên nhân thay đổi.
4. **Kịch bản ngoài vùng năm 2024** (`outside_scenario_share`) là chỉ số xếp hạng hồi kiểm 2023→2024, chưa phải xác suất hiệu chỉnh hoặc bằng chứng dự báo tiền cứu. Chênh lệch GRDP/người và điểm `6.1` chỉ mang tính mô tả.

**Năm nội dung thống kê từ kết quả phân cụm STING**

| Nội dung | Kết quả quan sát (2024 hoặc 2011–2024) | Ý nghĩa và cách đọc |
|---|---|---|
| **1. Phân bố 4 nhóm 63 tỉnh** | `48` trong vùng dày (`76,2%`) · `8` phía điểm cao (`12,7%`) · `5` `6.1` thấp (`7,9%`) · `2` thiếu (`3,2%`) | Toàn bộ 63 tỉnh đều có dòng, không bỏ sót Vĩnh Phúc & Tiền Giang |
| **2. Hai nhóm mô tả trong nhãn `−1`** | `8` tỉnh phía điểm cao (`Med 4.2=2,235`, `6.1=1,963`) và `5` tỉnh rà soát `6.1` (`Med 6.1≈1,7875`, `GRDP=104,26` tr.đ) | Kết hợp nhãn lưới với điểm gốc khi đọc kết quả |
| **3. Dịch chuyển & giữ nhãn 14 năm** | `5` tỉnh giữ Cụm 2 cả `14/14` năm · `7` tỉnh rời Cụm 2 (`5` tới phía điểm cao, `2` tới nhóm điểm `6.1` thấp) | Xem điểm hai trục để xác định hướng thay đổi |
| **4. Danh sách theo dõi trong lõi Cụm 2** | `7/48` tỉnh vùng dày có `6.1 < 1,8791` (TP.HCM, Đồng Nai, Lâm Đồng, Bình Phước, Hải Phòng, Điện Biên, Trà Vinh) | Nhận diện các tỉnh có điểm 6.1 thấp trong vùng dày năm 2024 |
| **5. Quỹ đạo 2D dài hạn 2011–2024** | `53/63` (`84,1%`) có trung bình hai điểm cùng tăng `(+,+)`, `8` `(+,−)`, `1` `(−,−)` (Long An), `1` `(−,+)` (Tiền Giang) | So trung bình 2022–2024 với 2011–2013. Xem [Phụ lục I](Nhom15_STING_PAPI_PhuLuc.ipynb). |

**Đơn vị và mẫu số.** Mỗi tỉnh đóng góp một cặp điểm quan sát năm 2024. Bảng 5.1 tính cơ cấu trên 63 tỉnh. Bảng 5.5 so sánh trung vị điểm gốc và tỷ lệ dưới mốc theo vị trí trên lưới ở 61 tỉnh đủ hai điểm. Trong 13 tỉnh ngoài vùng dày, 12 tỉnh rơi vào ô có từ 1 đến 3 quan sát tham chiếu và một tỉnh rơi vào ô trống. Bảng 5.3 giữ dòng thiếu dữ liệu để giải thích vì sao so sánh hai năm chỉ có 59 tỉnh. Bảng 5.6 dùng 59 tỉnh có thể đối chiếu dự báo với điểm quan sát năm 2024.

**Diễn giải thống kê.** Nhãn cụm cho biết điểm PAPI nằm trong vùng dày của lưới tham chiếu dựng đến hết 2023. Các trung vị và tỷ lệ ở Bảng 5.5 mô tả dữ liệu của từng nhóm. Tỷ lệ điểm 6.1 dưới mốc nội bộ cao hơn ở ngoài vùng dày, trong khi 7 trong tổng số 12 tỉnh dưới mốc vẫn thuộc Cụm 2. Có thể dùng kết quả để chọn tỉnh đối chiếu ở cả hai nhóm. Điểm 4.2 và 6.1 đồng thời là đầu vào tạo lưới, nên chênh lệch trên hai trục được diễn giải như đặc điểm của các nhóm trong mẫu. Mốc 1,8791 phục vụ mô tả nội bộ trên dữ liệu 2024."""))

    cd(nbf.v4.new_code_cell("""# [Phần 5 | Cell 13/15] Tổng hợp bảng mô tả 63 tỉnh năm 2024 & lưu ý đọc kết quả
# 1. Tính các bảng thống kê mô tả 63 tỉnh và quy đổi nhãn thống nhất với Word/Slide
stake = build_stakeholder_tables(ROOT)
s_df = stake["summary"]
g_df = stake["group_stats"]
bench = stake["bench"]
transitions_df = stake["transitions"]
benchmarks_14y = stake["benchmarks_14y"]
watchlist_df = stake["watchlist"]
core_low_61 = stake["core_low_61"]
density_stats = stake["density_stats"]

# 2. Mô tả cơ cấu 63 tỉnh và liệt kê các ca ngoài vùng dày hoặc thiếu điểm
print(
    f"Tổng hợp 63 tỉnh năm 2024 | Trung vị Cụm 2: 4.2 = {bench['med_42']:.4f}, "
    f"6.1 = {bench['med_61']:.4f} | Ngưỡng tách dưới 6.1 = {bench['lower_61_fence']:.4f}."
)
show_md("**Bảng 5.1.** Thống kê 4 nhóm mô tả trên toàn bộ `63` tỉnh/thành năm `2024`.")
show_md(customer_display_frame(g_df[[
    "action_group", "n_provinces", "share_63_pct", "median_sd_4_2", "median_sd_6_1",
    "median_years_c2", "median_risk_outside_pct", "median_grdp_2024_mil", "median_pci_2022",
]]).to_markdown(index=False))

print("5 tỉnh giữ nhãn Cụm 2 ở 14/14 năm:", ", ".join(benchmarks_14y["province_vi"].tolist()))
show_md("**Bảng 5.2.** Danh sách 13 tỉnh ngoài vùng dày và 2 tỉnh thiếu dữ liệu năm 2024.")
display(customer_display_frame(s_df.loc[
    s_df["grid_status"].isin(["sparse_cell", "missing_score"]),
    ["province_vi", "action_group", "sd_4_2", "sd_6_1", "grid_cell", "reference_count", "grdp_2024_mil_vnd"],
]).round(4).reset_index(drop=True))

# 3. So sánh điểm quan sát theo nhóm, rồi lập bảng xếp hạng hồi kiểm riêng
show_md("**Bảng 5.3.** Chuyển tiếp `2023 → 2024` với 59 tỉnh đủ điểm cả hai năm và 4 tỉnh thiếu một năm.")
show_md(customer_display_frame(transitions_df).to_markdown(index=False))
show_md(
    f"**Bảng 5.4.** `{len(core_low_61)}/{int(bench['n_core'])}` tỉnh trong Cụm 2 có điểm "
    f"`6.1 < {bench['lower_61_fence']:.4f}` theo điểm quan sát năm 2024."
)
show_md(core_low_61.astype({"reference_count": int}).rename(columns={
    "province_vi": "Tỉnh", "sd_4_2": "Điểm 4.2", "sd_6_1": "Điểm 6.1",
    "grid_cell": "Ô lưới", "reference_count": "Số quan sát tham chiếu",
}).to_markdown(index=False, floatfmt=".8f"))
show_md("**Bảng 5.5.** Trung vị điểm gốc và tỷ lệ dưới mốc 6.1 trên 61 tỉnh đủ hai điểm.")
show_md(density_stats.rename(
    index={"in_cluster": "Trong vùng dày (Cụm 2)", "sparse_cell": "Ngoài vùng dày"},
    columns={
        "n_provinces": "Số tỉnh",
        "median_sd_4_2": "Trung vị 4.2",
        "median_sd_6_1": "Trung vị 6.1",
        "n_below_61": "Số dưới mốc 6.1",
        "share_below_61_pct": "Tỷ lệ dưới mốc (%)",
    },
).rename_axis("Nhóm trên lưới").to_markdown(floatfmt=".8f"))
show_md(
    f"**Bảng 5.6.** {len(watchlist_df)} tỉnh có tỷ lệ kịch bản ngoài vùng cao nhất trong "
    f"{stake['n_forecast_matched']} tỉnh đối chiếu được khi hồi kiểm 2023 → 2024. "
    "Tỷ lệ phản ánh thứ hạng thăm dò theo các kịch bản phần dư."
)
show_md(customer_display_frame(watchlist_df).to_markdown(index=False, floatfmt=".8f"))
show_md("**Hình 5.1.** Phân bố `61` tỉnh đủ điểm năm 2024 theo 3 nhóm có điểm và mốc nội bộ `τ_6.1 = 1,8791`.")
display(Image(filename=str(ROOT / "results/figs/stakeholder_quadrants_2024.png")))"""))

    md(nbf.v4.new_markdown_cell(r"""## Phần 6. Thí nghiệm dự báo 2024 (thăm dò) & Đối chiếu nguồn ngoài PAPI

### 6.1 Dự báo hai chỉ tiêu 2024 bằng Ridge & xếp hạng kịch bản rời vùng dày

Hồi quy phạt L2 ([Hoerl & Kennard, 1970](https://doi.org/10.1080/00401706.1970.10488634)) ước lượng mục tiêu $y_{i,t+1}$ với siêu tham số $\lambda$ chọn theo CV thời gian:

$$\hat{\beta}_{\text{Ridge}} = \arg\min_{\beta}\Bigl(\lVert y - X\beta\rVert_2^2 + \lambda\lVert\beta\rVert_2^2\Bigr)$$

- Ridge giảm MAE nhẹ hơn giữ nguyên điểm 2023 trên 59 tỉnh (`4.2`: `0,0736` vs `0,0763`; `6.1`: `0,0641` vs `0,0683`), nhưng RMSE của `4.2` cao hơn (`0,0972` vs `0,0953`). Tất cả dự báo điểm vào vùng dày, nên chỉ nhận ra **`0/11` tỉnh ngoài vùng dày** trong mẫu đối chiếu.
- Nhóm ghép `364` cặp phần dư CV lịch sử vào dự báo điểm để đo tỉ lệ kịch bản rời vùng (`outside_scenario_share`). `AUC = 0,816` là kết quả hồi cứu thăm dò, chưa phải xác suất hiệu chỉnh hay kiểm chứng tiền cứu; không dùng năm 2024 để chọn cấu hình trong mã nguồn không chứng minh rằng năm này chưa từng được xem trong quá trình làm đồ án."""))

    cd(nbf.v4.new_code_cell("""# [Phần 6.1 | Cell 14/15] Hồi kiểm dự báo hai chỉ tiêu 2024 bằng Ridge & AUC kịch bản sai số
# 1. Chạy lại dự báo 2024 thuần trên lịch sử <=2023 và kiểm tra khớp 100% file CSV công bố
history = panel.loc[panel.year <= ORIGIN_YEAR].copy()
run_fc = forecast_from_history(history, params)
observed_2024 = panel.loc[panel.year == ORIGIN_YEAR + 1].copy()
scored_fc, errors_fc, zones_fc = score_forecast(run_fc, observed_2024)
archive_fc = pd.read_csv(ROOT / "results/papi_forecast_provinces_2024.csv")
pd.testing.assert_frame_equal(
    scored_fc.astype({"actual_cluster": "float64"}), archive_fc,
    check_dtype=False, check_exact=False, atol=1e-9, rtol=1e-9,
)

# 2. Xuất sai số điểm, tỷ lệ khớp vùng dày và biểu đồ đối chiếu dự báo vs thực tế 2024
show_md("**Bảng 6.1.** Sai số dự báo hai chỉ tiêu `4.2` và `6.1` năm 2024 trên `59` tỉnh (`Ridge` vs giữ nguyên `2023`).")
display(errors_fc.round(4))
show_md("**Bảng 6.2.** Độ chính xác phân vùng cụm STING khi ánh xạ điểm dự báo lên lưới cố định.")
display(zones_fc[[
    "method", "n", "out_correct", "missed_out", "exact_label_agreement", "out_recall", "balanced_zone_accuracy",
]].round(4))
print(f"Kịch bản sai số lịch sử ({run_fc.scenario_count} kịch bản/tỉnh): AUC = {scenario_auc(scored_fc):.4f}.")
show_md("**Hình 6.1.** Đối chiếu giá trị dự báo Ridge và thực tế `2024` trên hai chỉ tiêu.")
display(Image(filename=str(ROOT / "results/figs/papi_forecast_values.png")))
show_md("**Hình 6.2.** Vị trí điểm dự báo vs điểm quan sát năm `2024` trên lưới STING `16×16`.")
display(Image(filename=str(ROOT / "results/figs/papi_forecast_grid.png")))"""))

    md(nbf.v4.new_markdown_cell("""### 6.2 Đối chiếu nguồn ngoài PAPI (PCI, Y tế ODM 2020, GRDP & WDI)

Đối chiếu nhãn STING đóng băng với nguồn thu thập bên ngoài PAPI ([VCCI–USAID PCI](https://pcivietnam.vn/), [Open Development Mekong](https://opendevelopmentmekong.net/), [GSO PX-Web](https://pxweb.gso.gov.vn/), [World Bank WDI](https://data.worldbank.org/)) để mô tả đặc trưng kinh tế–xã hội. Nguồn ngoài không cung cấp nhãn đúng cho các cụm. Quan sát lặp theo tỉnh, khác biệt năm và nhiều phép thử hạn chế ý nghĩa suy luận của p-value gộp. Số điểm cơ sở y tế ODM bằng 0 là nguồn không ghi nhận điểm, không chứng minh địa phương không có cơ sở y tế."""))

    cd(nbf.v4.new_code_cell("""# [Phần 6.2 | Cell 15/15] Đối chiếu nguồn ngoài PAPI (PCI, ODM, GRDP, WDI)
ext_val = pd.read_csv(ROOT / "results/external_validation.csv")
show_md("**Bảng 6.3.** Tổng hợp thống kê mô tả các nguồn ngoài PAPI theo nhóm cụm STING (`results/external_validation.csv`).")
show_md(ext_val[["section", "group", "n", "median", "mean", "note"]].fillna("").to_markdown(index=False))

ext_figs = (
    ("external_pci_by_cluster.png", "**Hình 6.3.** Phân bố điểm năng lực cạnh tranh cấp tỉnh `PCI` theo nhóm STING (`2011–2022`)."),
    ("external_health_density_2020.png", "**Hình 6.4.** Mật độ cơ sở y tế từ nguồn mở `ODM 2020` theo nhóm STING."),
    ("external_grdp_by_cluster.png", "**Hình 6.5.** Trung vị `GRDP/người` theo nhóm STING qua từng năm trong giai đoạn `2018–2024`."),
    ("external_wdi_panel.png", "**Hình 6.6.** Bối cảnh vĩ mô `World Bank WDI` cho Việt Nam, cửa sổ `2010–2024` với phạm vi từng chuỗi ghi trên hình."),
)
for fig_name, cap in ext_figs:
    show_md(cap)
    display(Image(filename=str(ROOT / "results/figs" / fig_name)))"""))

    md(nbf.v4.new_markdown_cell("""## Phần 7. Kết luận tổng hợp và giới hạn diễn giải

1. **Ý nghĩa thuật toán:** Biến thể STING (`16 × 16`, `min_count = 5`, kề 4 hướng) mô tả vùng dày chiếm ưu thế và các ô thưa. Khi dựng lại lưới đều trên cùng mẫu toàn kỳ, `869/869` điểm giữ nguyên chỉ số ô sau z-score; kết quả này không áp dụng cho mọi phép biến đổi hoặc mọi thuật toán.
2. **Kết quả trên 63 tỉnh:** Bảng mô tả gồm **48 trong vùng dày, 8 ngoài vùng dày về phía điểm cao, 5 ngoài vùng dày có điểm 6.1 thấp và 2 thiếu dữ liệu**. Bảng đi kèm dịch chuyển 2023→2024, chỉ số kịch bản hồi cứu và đối chiếu GRDP/PCI để gợi ý rà soát; chưa xếp hạng chất lượng hoặc xác định nguyên nhân.
3. **Giới hạn:** Trên 808 quan sát lịch sử, 629/650 điểm đã vào cụm thuộc Cụm 2; các cụm 0 (`n=5`) và 1 (`n=16`) nhỏ. Kết quả nhạy với tham số và biểu diễn, còn một giai đoạn đối chiếu `2023→2024` chưa xác lập khả năng dự báo dài hạn. Cần dữ liệu độc lập và đánh giá cuốn chiếu trước khi dùng để ra quyết định.
4. **Mở rộng học thuật, kiểm toán chuẩn mực & đào sâu STING 2D (Phụ lục E–I)** gồm 17 cấu hình hồi quy `6.1`, Conformal 90% và Rolling W7 (`ElasticNet MAE 0,0589`), phân cụm đa chiều với cấu hình học từ lịch sử, suy luận Year-FE CR1/TWFE và FDR, kiểm tra Exp A–E cùng các phân tích 2D. Trên 15 pha dịch lưới, ARI trung bình là 0,6565. Có 53/63 tỉnh có trung bình cả hai điểm cao hơn khi so 2022–2024 với 2011–2013. Chi tiết số liệu và điều kiện của từng phép thử nằm trong các phụ lục.

**Tài liệu tham khảo cốt lõi (có DOI/URL):**
- Wang, W., Yang, J., & Muntz, R. (1997). *STING: A Statistical Information Grid Approach to Spatial Data Mining*. VLDB '97, pp. 186–195. <https://www.vldb.org/conf/1997/P186.PDF>
- Agrawal, R., Gehrke, J., Gunopulos, D., & Raghavan, P. (1998). *Automatic Subspace Clustering of High Dimensional Data (CLIQUE)*. SIGMOD '98. <https://doi.org/10.1145/276304.276314>
- Rousseeuw, P. J. (1987). *Silhouettes*. J. Comput. Appl. Math., 20, 53–65. <https://doi.org/10.1016/0377-0427(87)90125-7> · Hubert, L., & Arabie, P. (1985). *ARI*. J. Classif., 2, 193–218. <https://doi.org/10.1007/BF01908075>
- Hoerl, A. E., & Kennard, R. W. (1970). *Ridge Regression*. Technometrics, 12(1). <https://doi.org/10.1080/00401706.1970.10488634> · Zou, H., & Hastie, T. (2005). *Elastic Net*. JRSS-B, 67(2). <https://doi.org/10.1111/j.1467-9868.2005.00503.x>
- Vovk, V., Gammerman, A., & Shafer, G. (2005). *Algorithmic Learning in a Random World*. Springer. <https://doi.org/10.1007/b106715>
- Frisch, R., & Waugh, F. V. (1933). *Partial Time Regressions*. Econometrica, 1(4). <https://doi.org/10.2307/1907330> · Liang, K.-Y., & Zeger, S. L. (1986). *CR1*. Biometrika, 73(1). <https://doi.org/10.1093/biomet/73.1.13>
- Holm, S. (1979). *Scand. J. Stat.*, 6(2), 65–70. <https://www.jstor.org/stable/4615733> · Benjamini, Y., & Hochberg, Y. (1995). *JRSS-B*, 57(1). <https://doi.org/10.1111/j.2517-6161.1995.tb02031.x> · Moran, P. A. P. (1950). *Biometrika*, 37(1–2). <https://doi.org/10.1093/biomet/37.1-2.17>
- PAPI (CECODES/VFF-CRT/RTA/UNDP): <https://papi.org.vn/du-lieu-papi/> · Mendeley Data (CC BY 4.0): <https://doi.org/10.17632/wbk42j9wc8.1> · Mã nguồn: <https://github.com/JasonTM17/Grid_Based_Sociology>

---
[Mở notebook phụ lục A–I](Nhom15_STING_PAPI_PhuLuc.ipynb)."""))

    return nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": KERNELSPEC})


def build_appendix_notebook() -> nbf.NotebookNode:
    cells: list = []
    md = cells.append
    cd = cells.append

    md(nbf.v4.new_markdown_cell("""# Phụ lục A–I. Phân tích mở rộng STING–PAPI (2011–2024)

**Nhóm 15 · Môn Học máy** · [Notebook phân tích chính](Nhom15_STING_PAPI.ipynb) · [Notebook tiền xử lý](Nhom15_TienXuLy_PAPI.ipynb)

**Chạy lại.** Giải nén toàn bộ gói nộp, cài thư viện theo `HUONG_DAN.txt` rồi chọn **Restart Kernel → Run All**. Tệp này có 11 ô mã, gồm một ô khởi tạo và 10 ô phân tích. Có thể chạy độc lập từ kernel mới. Báo cáo dẫn theo mã `01/11`–`11/11` của notebook này, tính từ ô khởi tạo.

| Phụ lục | Nội dung | Mã ô trong báo cáo |
|---|---|---|
| A | Kiểm tra STING trên không gian nhiều chiều bằng PCA và OFAT | 02/11 |
| B | Hồi quy, phân loại có giám sát và cân bằng lớp. Tính trực tiếp từ mã, dữ liệu và model đã lưu | 03/11 |
| C–D | Đối chiếu tỷ lệ hộ nghèo và thực nghiệm mở rộng E2–E4 | 04–05/11 |
| E–F | Hồi quy chuyên sâu, Conformal, Subspace CLIQUE và QuantileSTING | 06–07/11 |
| G–H | Suy luận bảng, đa kiểm định, chẩn đoán không gian và thí nghiệm A–E | 08–09/11 |
| I | Độ nhạy lưới, hồi quy 4.2, Conformal hai chiều và quỹ đạo 63 tỉnh | 10–11/11 |

Các phụ lục A và C–I trình bày và đối chiếu bảng, hình đã tính trong `results/`. [Bài báo STING của Wang, Yang & Muntz](https://www.vldb.org/conf/1997/P186.PDF)."""))

    cd(nbf.v4.new_code_cell("""# [Khởi tạo | Cell 01/11] Nạp cấu hình và bảng dữ liệu PAPI
import json
""" + PROJECT_ROOT_SETUP + """
import joblib
import numpy as np
import pandas as pd
from IPython.display import Image, Markdown, display
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    log_loss,
    mean_absolute_error,
    r2_score,
    recall_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from scripts.analysis.dashboard_data import select_classification_model
from scripts.common.papi_pred_common import REGRESSION_FEATURES, load_panel
from scripts.supervised.predict_supervised import (
    build_classification_pairs,
    build_regression_pairs,
    expanding_year_splits,
)


def show_md(text: str) -> None:
    display(Markdown(text))


panel = load_panel()
assert panel.shape == (882, 41)
assert not panel.duplicated(["province_code", "year"]).any()
cfg = json.loads((ROOT / "models/predict_config.json").read_text(encoding="utf-8"))
feats = cfg["features"]
params = cfg["sting"]
print(f"Đã nạp bảng PAPI với {len(panel)} quan sát và cấu hình lưới tham chiếu.")"""))

    rob = pd.read_csv(ROOT / "results/robustness.csv")
    pca_row = rob[rob["branch"].str.startswith("PCA")].iloc[0]
    goc_row = rob[rob["branch"].str.contains("(gốc OFAT)", regex=False)].iloc[0]
    md(nbf.v4.new_markdown_cell(f"""## Phụ lục A. Kiểm tra bổ sung trên nhiều chỉ tiêu (PCA & 8D OFAT)

Kiểm tra khả năng mở rộng từ không gian `2D` (`4.2 × 6.1`) sang không gian nhiều chiều hơn trên `results/robustness.csv` (`scripts/analysis/run_analysis.py`):
- **Nhánh giảm chiều PCA (`d1–d6`, 2011–2024):** Hai thành phần chính đầu giữ `{pca_row.explained_var_total:.1%}` tổng phương sai nhưng chỉ cho `{pca_row.k:.0f}` cụm duy nhất trên lưới `16×16` (mất cấu trúc tách rìa).
- **Nhánh 8 chiều gốc (`d1–d8`, 2018–2024):** Tại cấu hình gốc thu được `{goc_row.k:.0f}` cụm với tỷ lệ nhiễu `{goc_row.noise_ratio:.1%}` do lời nguyền số chiều $16^8$ ô.
- **Lưu ý nhãn `verdict`:** Quy tắc lọc theo số cụm và ngưỡng nhiễu chưa tự xác nhận chất lượng phân cụm; ví dụ giảm `min_count = 2` tuy hạ nhiễu nhưng làm Silhouette âm (`−0,089`), là động lực dẫn tới nhánh **Subspace CLIQUE** và **QuantileSTING** ở **Phụ lục F**."""))

    cd(nbf.v4.new_code_cell("""# [Phụ lục A | Cell 02/11] Kiểm chứng đa chiều PCA & 8D OFAT
rob_tbl = pd.read_csv(ROOT / "results/robustness.csv")
show_md("**Bảng A.1.** Tổng hợp độ nhạy STING khi mở rộng lên PCA (`d1–d6`) và không gian 8 chiều `OFAT` (`d1–d8`).")
show_md(rob_tbl.to_markdown(index=False))"""))

    md(nbf.v4.new_markdown_cell("""## Phụ lục B. Thí nghiệm học phần có giám sát trên 6.1, nhãn lưới và cân bằng lớp

Thí nghiệm đơn chỉ tiêu chọn mô hình hồi quy `6.1` theo CV R², bài toán phân loại đo mức khớp pseudo-label vùng dày STING (kèm `class_weight='balanced'` trên 6 fold expanding-origin 2017–2022) và đối chiếu 6 bộ phân loại chuẩn của học phần. Đây không phải nhãn chất lượng quản trị do chuyên gia cung cấp. Việc chọn tham số và báo cáo điểm trên cùng các fold có thể lạc quan; thông tin 2021–2022 từng dùng để chọn cấu hình STING còn chồng lấn các fold sau. Độ lớn thiên lệch lựa chọn (`+0,0511` ở RF balanced trên 2018–2022) và độ nhạy chọn lưới STING theo năm được định lượng trực tiếp tại **Phụ lục H (Exp A)**."""))

    cd(nbf.v4.new_code_cell(r"""# [Phụ lục B | Cell 03/11] Hồi quy & phân loại có giám sát 6.1, cân bằng lớp C3/C1 & 6 baseline học phần
# 1. Nạp bảng tổng hợp mô hình có giám sát đã lưu trên 6 fold CV (<=2022) và holdout 2024
sup_tbl = pd.read_csv(ROOT / "results/supervised_metrics.csv")
show_md("**Bảng B.1.** Tổng hợp kết quả hồi quy `6.1` và phân loại vùng dày STING (`results/supervised_metrics.csv`).")
show_md(sup_tbl.to_markdown(index=False))

# 2. Đánh giá model Ridge & Random Forest balanced đã lưu trên holdout 2023->2024
reg_pairs = build_regression_pairs(panel)
ridge_m = joblib.load(ROOT / "models/sup_ridge.joblib")
holdout_reg = reg_pairs[reg_pairs.year_t == 2023]
y_true_r = holdout_reg.y.to_numpy()
y_pred_r = ridge_m.predict(holdout_reg[REGRESSION_FEATURES].to_numpy())
print(
    f"Ridge holdout 2023→2024 ({len(holdout_reg)} cặp): MAE = {mean_absolute_error(y_true_r, y_pred_r):.4f}, "
    f"R² = {r2_score(y_true_r, y_pred_r):.4f}."
)

clf_m = joblib.load(ROOT / "models/sup_classifier.joblib")
clf_name = select_classification_model(sup_tbl)
clf_pairs = build_classification_pairs(panel, feats, params)
clf_hold = clf_pairs[clf_pairs.year_t == 2023]
Xc_te, yc_te = clf_hold[REGRESSION_FEATURES].to_numpy(), clf_hold["y"].to_numpy()
print(
    f"Classifier chính ({clf_name}) holdout 2023→2024 ({len(yc_te)} cặp): "
    f"LogLoss = {log_loss(yc_te, clf_m.predict_proba(Xc_te)[:, 1]):.4f}, "
    f"Acc = {accuracy_score(yc_te, clf_m.predict(Xc_te)):.3f}, "
    f"Macro-F1 = {f1_score(yc_te, clf_m.predict(Xc_te), average='macro', labels=[0, 1], zero_division=0):.3f}."
)

# 3. Đối chiếu tái cân bằng lớp (class_weight='balanced') trên 6 fold expanding-origin
clf_tr = clf_pairs[clf_pairs.year_t < 2023].reset_index(drop=True)
X_ctr, y_ctr = clf_tr[REGRESSION_FEATURES].to_numpy(), clf_tr["y"].to_numpy()
splits_cv = expanding_year_splits(clf_tr["year_t"].to_numpy(), y_ctr)
bal_rows = []
for bname, bfactory in (
    ("LR gốc", lambda: Pipeline([("sc", StandardScaler()), ("m", LogisticRegression(C=1.0, max_iter=3000, random_state=42))])),
    ("LR balanced (C=0,3)", lambda: Pipeline([("sc", StandardScaler()), ("m", LogisticRegression(C=0.3, class_weight="balanced", max_iter=3000, random_state=42))])),
    ("RF balanced (depth=6, leaf=2)", lambda: RandomForestClassifier(n_estimators=300, max_depth=6, min_samples_leaf=2, class_weight="balanced", random_state=42, n_jobs=1)),
):
    cv_mf1 = [
        f1_score(y_ctr[vi], bfactory().fit(X_ctr[ti], y_ctr[ti]).predict(X_ctr[vi]), average="macro", labels=[0, 1], zero_division=0)
        for ti, vi in splits_cv
    ]
    bfit = bfactory().fit(X_ctr, y_ctr)
    bpred = bfit.predict(Xc_te)
    bal_rows.append((bname, float(np.mean(cv_mf1)), accuracy_score(yc_te, bpred),
                     f1_score(yc_te, bpred, average="macro", labels=[0, 1], zero_division=0),
                     recall_score(yc_te, bpred, pos_label=0)))
show_md("**Bảng B.2.** Đối chiếu tác động của `class_weight='balanced'` lên Recall lớp `0` (ô thưa) trên CV & holdout `2024`.")
show_md(pd.DataFrame(bal_rows, columns=["Mô hình", "Macro-F1 CV (6 fold)", "Acc holdout", "Macro-F1 holdout", "Recall lớp 0"]).round(4).to_markdown(index=False))

# 4. Đối chiếu 6 bộ phân loại chuẩn của học phần và ma trận nhầm lẫn
course_tbl = pd.read_csv(ROOT / "results/course_supervised_baselines.csv")
show_md("**Bảng B.3.** Đối chiếu 6 thuật toán phân loại chuẩn của học phần Học máy trên pseudo-label STING.")
show_md(course_tbl.to_markdown(index=False))
show_md("**Hình B.1.** Ma trận nhầm lẫn của 6 mô hình học phần trên tập kiểm chứng `2023 → 2024`.")
display(Image(filename=str(ROOT / "results/figs/course_confusion_matrix.png")))"""))

    md(nbf.v4.new_markdown_cell("""## Phụ lục C. Đối chiếu tỷ lệ hộ nghèo cấp tỉnh GSO (2012–2024)

Đối chiếu thêm chỉ số tỷ lệ hộ nghèo cấp tỉnh từ [GSO PX-Web](https://pxweb.gso.gov.vn/) trên cả **dữ liệu gộp thô** (`poverty_pooled_raw`) lẫn **dữ liệu đã khử trung vị theo năm** (`poverty_pooled_demeaned`, nhằm loại dịch chuyển mặt bằng chung giữa các kỳ chuẩn nghèo đa chiều). Phép trừ trung vị năm không khử hoàn toàn phụ thuộc lặp theo tỉnh hoặc biến nhiễu vĩ mô; kiểm định `Mann–Whitney` giữa nhóm nhiễu `−1` và Cụm 2 chỉ mang tính mô tả thăm dò."""))

    cd(nbf.v4.new_code_cell("""# [Phụ lục C | Cell 04/11] Đối chiếu tỷ lệ hộ nghèo GSO (2012–2024)
pov = pd.read_csv(ROOT / "results/poverty_validation.csv")
pov_pool = pov[pov.section.isin(["poverty_pooled_raw", "poverty_pooled_demeaned", "test_mw_noise_vs_c2"])].copy()
has_stats = pov_pool["mean"].notna() & pov_pool["mean"].astype(str).str.strip().ne("")
show_md("**Bảng C.1.** Thống kê tỷ lệ hộ nghèo GSO (`2012–2024`) theo nhóm STING dạng thô và đã trừ trung vị theo năm.")
show_md(pov_pool[has_stats].to_markdown(index=False))
for _, r in pov[pov.section == "test_mw_noise_vs_c2"].iterrows():
    print(f"{r['group']}: {r['note']}")
show_md("**Hình C.1.** Phân bố tỷ lệ hộ nghèo GSO theo cụm STING trước và sau khi khử trung vị theo năm.")
display(Image(filename=str(ROOT / "results/figs/external_poverty_by_cluster.png")))"""))

    md(nbf.v4.new_markdown_cell(r"""## Phụ lục D. Thực nghiệm mở rộng tích hợp (E2–E4 & Hướng 5)

Tích hợp các kết quả từ `scripts/analysis/future_work.py`. E2 phân cụm quỹ đạo tuyến tính OLS của 63 tỉnh giai đoạn 2011–2024. E3 hồi kiểm cuốn chiếu theo sáu năm gốc 2018–2023. E4 dùng ma trận kề Queen tham chiếu 63 tỉnh, tính Moran’s I trên 61 tỉnh có đủ điểm năm 2024 ([Moran, 1950](https://doi.org/10.1093/biomet/37.1-2.17)). Chỉ báo trong vùng dày của E4 lấy từ lưới mô tả gộp 2011–2024.

$$I = \frac{n}{S_0}\,\frac{\sum_{i=1}^n \sum_{j=1}^n w_{ij}(x_i - \bar{x})(x_j - \bar{x})}{\sum_{i=1}^n (x_i - \bar{x})^2}, \qquad S_0 = \sum_{i=1}^n \sum_{j=1}^n w_{ij}$$

Nhánh `E1` (chuẩn hóa hạng trong năm) được giữ làm đối chiếu tham khảo do phân mảnh thành `25` cụm với `54,1%` nhiễu."""))

    cd(nbf.v4.new_code_cell("""# [Phụ lục D | Cell 05/11] Tích hợp thực nghiệm mở rộng E2–E4 & quỹ đạo OLS
fw_bt = pd.read_csv(ROOT / "results/future_work_backtest.csv")
fw_sp = pd.read_csv(ROOT / "results/future_work_spatial.csv")
fw_tr = pd.read_csv(ROOT / "results/future_work_trajectory.csv")
show_md("**Bảng D.1.** Backtest cuốn chiếu 6 mốc `2018 → 2023` trên hai chỉ tiêu (`E3`).")
show_md(fw_bt[["origin_year", "target_year", "target", "selected_method", "mae_forecast", "mae_carry", "mae_gain", "out_recall_forecast", "out_recall_carry"]].round(4).to_markdown(index=False))
show_md("**Bảng D.2.** Tự tương quan không gian `Moran's I` trên 61 tỉnh đủ điểm năm `2024` theo ma trận kề Queen (`E4`).")
show_md(fw_sp.round(4).to_markdown(index=False))
top_bot = pd.concat([fw_tr.nlargest(3, "slope_6_1"), fw_tr.nsmallest(3, "slope_6_1")])
show_md("**Bảng D.3.** Top 3 tỉnh tăng nhanh nhất và Top 3 tỉnh giảm mạnh nhất theo độ dốc OLS `6.1` (`E2`).")
show_md(top_bot[["province_vi", "n_years", "slope_4_2", "slope_6_1", "sting_label", "kmeans_label"]].round(4).to_markdown(index=False))
show_md("**Hình D.1.** Tổng quan bốn nhánh thực nghiệm `E1–E4` (`results/figs/future_work_overview.png`).")
display(Image(filename=str(ROOT / "results/figs/future_work_overview.png")))"""))

    md(nbf.v4.new_markdown_cell(r"""## Phụ lục E. Phân tích hồi quy chuyên sâu (17 cấu hình, AR(1) vs Δ6.1, VIF & Conformal 90%)

Tổng hợp nghiên cứu mở rộng nhánh hồi quy `6.1` trên `740` cặp huấn luyện (năm gốc `2011–2022`, năm đích `2012–2023`) và `59` tỉnh hồi kiểm `2023→2024` từ `scripts/supervised/regression_deep_analysis.py`. Sáu fold cuốn chiếu dùng năm gốc `2017–2022` và năm đích `2018–2023`. Nhóm đối chiếu OLS, Ridge, Lasso, [ElasticNet (Zou & Hastie, 2005)](https://doi.org/10.1111/j.1467-9868.2005.00503.x), Decision Tree, RF, KNN, SVR, HistGB, Panel FE, AR(1) và sai phân $\Delta 6.1 = y_{t+1} - y_t$. Phần phân tích dùng hệ số chuẩn hóa, VIF, Wilcoxon và bootstrap. Khoảng dự báo dùng phân vị sai số ngoài fold theo quy tắc [Conformal (Vovk et al., 2005)](https://doi.org/10.1007/b106715). Độ phủ được tính thực nghiệm cho năm 2024.

$$\mathcal{L}_{\mathrm{EN}}(\beta) = \lVert y - X\beta\rVert_2^2 + \lambda_1\lVert\beta\rVert_1 + \lambda_2\lVert\beta\rVert_2^2, \qquad C_{1-\alpha}(x_{\text{new}}) = \bigl[\hat{y}(x_{\text{new}}) - q_{1-\alpha},\; \hat{y}(x_{\text{new}}) + q_{1-\alpha}\bigr]$$

Quy tắc cảnh báo có **28/59** tỉnh với cận dưới thấp hơn mốc lịch sử `1,7848150730133057`. Trong `results/regression_conformal_2024.csv`, cột `actual_low61_2024` chỉ nhóm ngoài vùng dày có 6.1 thấp hơn mốc nội bộ 2024 `1,8791150897741313`. Bốn tỉnh thuộc nhóm này trên mẫu ghép là Hà Nội, Gia Lai, Long An và Cần Thơ. Bốn tỉnh có điểm quan sát thấp hơn mốc lịch sử là Hà Nội, Đồng Nai, TP. Hồ Chí Minh và Cần Thơ. Cả hai phép đối chiếu đều cho precision `4/28` và recall `4/4`, với hai tỉnh chung."""))

    cd(nbf.v4.new_code_cell("""# [Phụ lục E | Cell 06/11] Hồi quy 17 cấu hình, hệ số VIF, Wilcoxon/Bootstrap & Conformal 90%
reg_deep = pd.read_csv(ROOT / "results/regression_deep_analysis.csv")
reg_conf = pd.read_csv(ROOT / "results/regression_conformal_2024.csv")
print("So sánh các cấu hình hồi quy (CV R2, CV MAE, Holdout MAE/RMSE/R2):")
show_md("**Bảng E.1.** Đối chiếu 17 cấu hình hồi quy `6.1` qua 6 fold (năm đích 2018–2023) và hồi kiểm 2024.")
show_md(reg_deep[reg_deep["section"].str.startswith("model_")].drop(columns=["section"]).to_markdown(index=False))
print("Hệ số chuẩn hóa (beta_ridge, beta_elasticnet, beta_lasso, beta_ols) & VIF:")
show_md("**Bảng E.2.** Hệ số chuẩn hóa Z-score (`β`) và chỉ số đa cộng tuyến `VIF` trên 8 đặc trưng đầu vào.")
show_md(reg_deep[reg_deep["section"] == "coef_and_vif"][["item", "metric_primary", "metric_secondary", "holdout_mae", "holdout_rmse", "holdout_r2"]].rename(columns={
    "item": "Chỉ tiêu", "metric_primary": "β Ridge", "metric_secondary": "β ElasticNet",
    "holdout_mae": "β Lasso", "holdout_rmse": "β OLS", "holdout_r2": "VIF"
}).to_markdown(index=False))
print("Kiểm định cặp Wilcoxon + Bootstrap CI95 và hiệu chỉnh Conformal 80%/90%:")
show_md("**Bảng E.3.** Wilcoxon/Bootstrap và khoảng Conformal `80% / 90%` hiệu chuẩn trên phần dư năm đích 2018–2023.")
show_md(reg_deep[reg_deep["section"].isin(["paired_test", "conformal"])].to_markdown(index=False))
print(f"Độ phủ Conformal 90% trên 59 tỉnh holdout 2024: {reg_conf['covered_conformal_90'].mean():.1%}")
show_md("**Hình E.1.** Chẩn đoán phần dư, hệ số chuẩn hóa VIF và dải phủ Conformal `90%` (`results/figs/regression_diagnostics_deep.png`).")
display(Image(filename=str(ROOT / "results/figs/regression_diagnostics_deep.png")))"""))

    md(nbf.v4.new_markdown_cell(r"""## Phụ lục F. Mở rộng STING đa chiều (Thang thưa d=2..8, Chọn đặc trưng, Subspace CLIQUE & QuantileSTING)

Tổng hợp nghiên cứu giải quyết giới hạn nhiễu `60,5%` của nhánh 8 chiều đều và trạng thái `k=1` của `PCA(2) d1–d6` trong `results/robustness.csv` từ `scripts/analysis/high_dim_sting.py` và `src/high_dim.py`: (i) thang thưa lưới $d = 2..8$; (ii) rà soát vét cạn tập con `2D/3D` chỉ trên `year <= 2023`; (iii) khai phá không gian con từ dưới lên **Subspace [CLIQUE Apriori (Agrawal et al., SIGMOD 1998)](https://doi.org/10.1145/276304.276314)** (`3D–6D`); (iv) chia lưới thích nghi **QuantileSTING** hiệu chuẩn mật độ kỳ vọng $\mu_{\text{cell}} = n / r^d$ qua ngưỡng hiệu dụng:

$$\tau_{\mathrm{eff}} = \max\!\left(3,\; \Big\lceil \lambda\,\frac{n}{r^d} \Big\rceil\right), \qquad q_j(z) = \frac{N_{<}(z)+N_{\le}(z)}{2n} \in [0,1].$$

Công thức ngưỡng áp dụng khi có `density_multiplier=λ` và `min_count=None`. Giá trị `min_count` đặt trực tiếp luôn được ưu tiên. Nếu bỏ cả hai tham số, mã dùng `max(1, round(0.02*n))`. Với `n=808`, `r=2`, `d=8`, kỳ vọng là `3,15625` điểm mỗi ô. Nhánh `λ=2,2` dùng ngưỡng 7. Nhánh so sánh với lưới đều đặt trực tiếp ngưỡng 10. Cả hai nhánh khớp tới 2023 rồi gán 61 quan sát năm 2024. Bảng bên dưới cũng đối chiếu PCA và các thống kê mô tả PCI/GRDP."""))

    cd(nbf.v4.new_code_cell("""# [Phụ lục F | Cell 07/11] Mở rộng STING đa chiều: CLIQUE Apriori & QuantileSTING 8D
hd_sum = pd.read_csv(ROOT / "results/high_dim_sting.csv")
hd_sub = pd.read_csv(ROOT / "results/high_dim_sting_subspaces.csv")
print("Tổng hợp mở rộng STING đa chiều (trích các nhánh chính):")
keep_sec = ["baseline_robustness", "feature_selection", "subspace_clique", "adaptive_quantile", "pca_followup"]
disp_hd = hd_sum[hd_sum["section"].isin(keep_sec)][[
    "section", "dataset", "method", "dims_d", "n_clusters", "noise_ratio", "silhouette_orig", "holdout_2024_cov", "ext_pci_dm_p"
]].copy()
disp_hd["noise_ratio"] = disp_hd["noise_ratio"].map(lambda v: f"{100*v:.1f}%")
disp_hd["silhouette_orig"] = disp_hd["silhouette_orig"].map(lambda v: "—" if pd.isna(v) else f"{v:.3f}")
disp_hd["holdout_2024_cov"] = disp_hd["holdout_2024_cov"].map(lambda v: "—" if pd.isna(v) else f"{100*v:.1f}%")
disp_hd["ext_pci_dm_p"] = disp_hd["ext_pci_dm_p"].map(lambda v: "—" if pd.isna(v) else f"{v:.4g}")
show_md("**Bảng F.1.** Tổng hợp hiệu năng các nhánh mở rộng STING đa chiều (`QuantileSTING`, `SubspaceCLIQUE`, `PCA`).")
show_md(disp_hd.to_markdown(index=False))

top_clq = hd_sub[(hd_sub["kind"] == "clique_subspace") & (hd_sub["n_clusters"] >= 2)].sort_values(
    ["k_dim", "silhouette_orig"], ascending=[False, False]
).head(8).copy()
top_clq["coverage_train"] = top_clq["coverage_train"].map(lambda v: f"{100*v:.1f}%")
top_clq["silhouette_orig"] = top_clq["silhouette_orig"].map(lambda v: "—" if pd.isna(v) else f"{v:.3f}")
top_clq["holdout_2024_cov"] = top_clq["holdout_2024_cov"].map(lambda v: "—" if pd.isna(v) else f"{100*v:.1f}%")
top_clq["ext_pci_dm_p"] = top_clq["ext_pci_dm_p"].map(lambda v: "—" if pd.isna(v) else f"{v:.4g}")
print("Top 8 không gian con đa cụm nổi bật từ Subspace CLIQUE Apriori:")
show_md("**Bảng F.2.** Top 8 không gian con đa cụm nổi bật từ thuật toán `Subspace CLIQUE Apriori` (`k_dim = 3..6`).")
show_md(top_clq[["dataset", "adaptive", "k_dim", "features", "coverage_train", "silhouette_orig", "holdout_2024_cov", "ext_pci_dm_p", "cluster_sizes"]].to_markdown(index=False))
show_md("**Hình F.1.** Độ thưa, QuantileSTING và CLIQUE. Panel D có 29 dòng ghép từ mẫu PCI Top 30 năm 2023. Phần G chỉ dùng PCI 2011–2022 để suy luận (`results/figs/high_dim_sting_analysis.png`).")
display(Image(filename=str(ROOT / "results/figs/high_dim_sting_analysis.png")))"""))

    md(nbf.v4.new_markdown_cell(r"""## Phụ lục G. Suy luận Bảng (Year-FE CR1 / TWFE), Kiểm soát Đa kiểm định (Holm / BH / BY) & Chẩn đoán Không gian

Xử lý trực diện hạn chế p-value gộp khi các quan sát lặp lại theo 63 tỉnh và chịu tác động xu hướng thời gian (`scripts/analysis/panel_inference.py`):
1. **Year-FE ([Frisch & Waugh, 1933](https://doi.org/10.2307/1907330)), sai số chuẩn [Liang–Zeger CR1 (1986)](https://doi.org/10.1093/biomet/73.1.13) và Wild Cluster Bootstrap (`B = 1.999`):**

$$\widehat{\mathrm{Var}}_{\mathrm{CR1}}(\hat{\beta}) = \frac{G}{G-1}\,\frac{N-1}{N-k}\,(X^\top X)^{-1}\!\left(\sum_{g=1}^{G} X_g^\top \hat{u}_g \hat{u}_g^\top X_g\right)\!(X^\top X)^{-1}$$

Với PCI ở STING 2D, phép so sánh Cụm 2 với nhãn `−1` cho `p CR1 = 0,7007416416007461` trên 726 dòng từ 63 tỉnh. Khoảng tin cậy CR1 95% xấp xỉ từ `−1,073152706043` đến `+0,725701810008` điểm PCI. Kiểm định Wald đồng thời bốn nhóm cho `F = 0,1586` và `p = 0,9237`. Ở nhánh **8D QuantileSTING mc=7**, điều kiện tối thiểu 50 điểm giữ hai cụm có 222 và 219 điểm lịch sử. Thứ tự cao–thấp lấy từ trung vị theo cụm của PCI đã trừ trung vị năm. Trên 411 dòng ghép PCI, `β = +1,5612093597703793` và `p CR1 = 0,01561567972112522`. Holm trong họ 8D là `0,04684703916337566`, Holm trên sáu phép là `0,09369407832675132` và p TWFE là `0,342043563109407`. Đối chiếu này mang tính thăm dò. `within-year z` là phép kiểm tra độ nhạy riêng.
2. **Two-Way FE Tỉnh + Năm:** `TWFE` cho `p = 0,3420` (49 tỉnh chuyển cụm) nên **chưa đủ bằng chứng** cho dao động ngắn hạn nội tỉnh; không tự chứng minh phân tầng cấu trúc.
3. **Sàng lọc thăm dò PCI.** Trong 383 p-value Kruskal–Wallis trên 223 bộ đặc trưng, 161 p thô dưới 0,05. Có 117 p hiệu chỉnh dưới 0,05 theo [BH (Benjamini & Hochberg, 1995)](https://doi.org/10.1111/j.2517-6161.1995.tb02031.x) và 68 theo BY. Các phép thử gộp dòng lặp theo tỉnh, kể cả sau khi trừ trung vị năm. Số đếm dùng để tìm ứng viên cho các phân tích tiếp theo.
4. **[Moran's I (1950)](https://doi.org/10.1093/biomet/37.1-2.17) phần dư Holdout 2024 (hoán vị quanh `E[I]`):** `pred_ridge` còn cấu trúc không gian; `residual_ridge` **chưa phát hiện** tự tương quan ở ngưỡng 5% trên 59 tỉnh đối chiếu."""))

    cd(nbf.v4.new_code_cell("""# [Phụ lục G | Cell 08/11] Suy luận bảng Year-FE CR1/TWFE, Holm/BH-FDR & Moran's I
pi_df = pd.read_csv(ROOT / "results/panel_inference.csv")
prim_pi = pi_df[pi_df["section"] == "primary_panel"][[
    "branch", "outcome", "n_obs", "g_provinces", "naive_mwu_raw_p", "beta_yrfe", "se_cr1_yrfe", "p_cr1_yrfe", "p_wcr_yrfe", "p_cr1_twfe", "holm_p_family", "holm_p_global"
]].copy()
for c in ("naive_mwu_raw_p", "p_cr1_yrfe", "p_wcr_yrfe", "p_cr1_twfe", "holm_p_family", "holm_p_global"):
    prim_pi[c] = prim_pi[c].map(lambda v: "—" if pd.isna(v) else (f"{v:.2e}" if v < 1e-4 else f"{v:.4f}"))
prim_pi["beta_yrfe"] = prim_pi["beta_yrfe"].map(lambda v: f"{v:+.3f}")
prim_pi["se_cr1_yrfe"] = prim_pi["se_cr1_yrfe"].map(lambda v: f"{v:.3f}")
print("Bảng suy luận bảng chuẩn hóa năm (CR1 / WCR / TWFE / Holm):")
show_md("**Bảng G.1.** Suy luận thống kê bảng cố định theo năm & hai chiều (`CR1`, `WCR Bootstrap`, `TWFE`, hiệu chỉnh `Holm`).")
show_md(prim_pi.to_markdown(index=False))

spat_pi = pi_df[pi_df["section"] == "spatial_residual"][["outcome", "n_obs", "beta_yrfe", "p_cr1_yrfe", "verdict"]].copy()
spat_pi.columns = ["Chuỗi 2024", "n", "Moran's I", "p hoán vị (2 phía)", "Kết luận"]
spat_pi["Moran's I"] = spat_pi["Moran's I"].map(lambda v: f"{v:+.4f}")
spat_pi["p hoán vị (2 phía)"] = spat_pi["p hoán vị (2 phía)"].map(lambda v: f"{v:.4f}")
print("Chẩn đoán Moran's I phần dư Holdout 2024:")
show_md("**Bảng G.2.** Kiểm định tự tương quan không gian `Moran's I` trên chuỗi quan sát, dự báo và phần dư `Ridge 2024`.")
show_md(spat_pi.to_markdown(index=False))
show_md("**Hình G.1.** Chẩn đoán suy luận bảng `Year-FE CR1`, `BH-FDR` và `Moran's I` (`results/figs/panel_inference_diagnostics.png`).")
display(Image(filename=str(ROOT / "results/figs/panel_inference_diagnostics.png")))"""))

    md(nbf.v4.new_markdown_cell(r"""## Phụ lục H. Kiểm toán chuẩn mực học thuật (Thí nghiệm bổ sung Exp A–E)

Tổng hợp 5 thí nghiệm kiểm chứng chuẩn mực từ `scripts/analysis/academic_rigor_experiments.py` (không dùng dữ liệu 2024 để chọn tham số hay hiệu chỉnh):
- **Exp A:** Nested Temporal CV (outer `2018–2022` & `2019–2022`) đo thiên lệch lựa chọn và độ ổn định quét cấu hình STING theo thời gian.
- **Exp B:** Hình hiệu chỉnh vẽ ROC của lớp 1 và ghi Average Precision của lớp 0. Quy trình tính Brier, ECE, hiệu chỉnh [Platt (Lin et al., 2007)](https://doi.org/10.1007/s10994-007-5018-6)/Isotonic và chọn ngưỡng $\tau^\ast$ từ các fold quá khứ. Nhóm còn đối soát `RF n_estimators ∈ {50, 100, 300, 500}`.

$$\mathrm{ECE} = \sum_{b=1}^{B}\frac{|B_b|}{N}\bigl|\mathrm{acc}(B_b) - \mathrm{conf}(B_b)\bigr|, \qquad \mathrm{BIC} = -2\ln\hat{L} + p\ln N$$

- **Exp C:** Suy luận cặp OOF `n = 366` với `CR1 (G=63)`, Wild Cluster Bootstrap, Block Bootstrap, chẩn đoán phần dư `BP/SW/lag-1` và Conformal thích nghi.
- **Exp D:** Đối chiếu `Silhouette` trên đúng tập giao (`n = 631` / `680`), `Agglomerative` 4 linkage, `GMM` ([Schwarz BIC, 1978](https://doi.org/10.1214/aos/1176344136)) và `200` bootstrap cụm theo tỉnh.
- **Exp E:** Cửa sổ trượt `W = 3, 5, 7`, quét `STING.significance_z` và benchmark cắt tỉa `STING.query_top_down` vs `query_rect`."""))

    cd(nbf.v4.new_code_cell("""# [Phụ lục H | Cell 09/11] Kiểm toán chuẩn mực học thuật Exp A–E
r_a = pd.read_csv(ROOT / "results/rigor_nested_cv.csv", encoding="utf-8-sig")
r_b = pd.read_csv(ROOT / "results/rigor_classification_calibration.csv", encoding="utf-8-sig")
r_c = pd.read_csv(ROOT / "results/rigor_regression_inference_conformal.csv", encoding="utf-8-sig")
r_d = pd.read_csv(ROOT / "results/rigor_unsupervised_baselines.csv", encoding="utf-8-sig")
r_e = pd.read_csv(ROOT / "results/rigor_regime_and_sting_bench.csv", encoding="utf-8-sig")

print("Exp A — Nested vs Non-Nested Temporal CV (outer 2018–2022):")
a_show = r_a[r_a["section"].isin(["regression_summary", "classification_summary"]) & (r_a["window_label"] == "2018-2022")][
    ["task", "model", "nested_score", "non_nested_same_outer", "selection_optimism"]
]
show_md("**Bảng H.1.** **Exp A** — Đối chiếu `Nested` vs `Non-Nested Temporal CV` (đo thiên lệch lựa chọn mô hình).")
show_md(a_show.round(4).to_markdown(index=False))

print("Exp B — Đối soát RF n_estimators (50..500) & Platt Calibration (OOF/HO):")
b_rf = r_b[r_b["section"] == "rf_reconciliation"][["model", "fold_roc_auc_mean", "fold_roc_auc_std", "macro_f1", "roc_auc", "brier"]]
b_rf.columns = ["model", "cv_macro_f1", "oof_roc_auc", "ho_macro_f1", "ho_roc_auc", "ho_brier"]
show_md("**Bảng H.2.** **Exp B** — Đối soát `RF n_estimators ∈ {50..500}` và hiệu chỉnh xác suất theo chuỗi thời gian.")
show_md(b_rf.round(4).to_markdown(index=False))

print("Exp C — Suy luận cặp OOF CR1 / WCR / Block Bootstrap & Conformal 90%:")
c_show = r_c[r_c["section"] == "paired_oof_inference"][["comparison", "metric_or_test", "estimate", "se_cr1", "p_cr1", "p_wcr", "p_boot"]]
show_md("**Bảng H.3.** **Exp C** — Kiểm định cặp OOF (`n = 366`) bằng `CR1`, `WCR Bootstrap` và `Block Bootstrap`.")
show_md(c_show.round(5).to_markdown(index=False))

print("Exp D — Silhouette tập giao (n=631) & Bootstrap 200 tỉnh:")
d_show = r_d[r_d["section"] == "province_bootstrap_200"][["method", "k", "noise_ratio", "retention_mean", "ari_full_vs_sting", "sil_boot_mean"]]
show_md("**Bảng H.4.** **Exp D** — Độ ổn định cụm qua `200` lần Bootstrap theo cụm tỉnh (`STING` vs `Ward` / `DBSCAN` / `K-Means`).")
show_md(d_show.round(4).to_markdown(index=False))

print("Exp E — Quét STING.significance_z & Cửa sổ trượt W7 (2018–2023):")
e_sz = r_e[r_e["section"] == "significance_z_sweep"][["window_or_param", "k_or_dense", "mae", "noise_or_pruned", "silhouette", "pci_cr1_p"]]
e_sz.columns = ["significance_z", "k", "dense_cells", "noise_ratio", "silhouette", "pci_cr1_p"]
show_md("**Bảng H.5.** **Exp E** — Quét ảnh hưởng của bộ lọc `STING.significance_z` trên cấu hình `16×16`.")
show_md(e_sz.round(4).to_markdown(index=False))
print("disabled: cấu hình tắt bộ lọc significance_z.")

show_md("**Hình H.1.** Tổng quan `Nested CV` (`Exp A`) và hiệu chỉnh xác suất (`Exp B`).")
display(Image(filename=str(ROOT / "results/figs/rigor_calibration_and_nested_cv.png")))
show_md("**Hình H.2.** Tổng quan suy luận OOF `CR1` (`Exp C`), phân cụm đối chứng (`Exp D`) và cắt tỉa `STING` (`Exp E`).")
display(Image(filename=str(ROOT / "results/figs/rigor_inference_conformal_and_sting.png")))"""))

    md(nbf.v4.new_markdown_cell("""## Phụ lục I. Phân tích chuyên sâu không gian STING 2 chiều (`sd_4_2 × sd_6_1`)

### I.1 Độ nhạy dịch pha gốc lưới `16×16` và liên thông 4 hướng vs 8 hướng

Phụ lục này giải quyết câu hỏi cốt lõi về hình học lưới 2D trên cặp chỉ tiêu chính `(sd_4_2, sd_6_1)` với nguyên tắc **zero-leakage** (toàn bộ `StandardScaler`, biên lưới, ngưỡng và mô hình chỉ khớp trên dữ liệu lịch sử `<= 2023`):
1. **Dịch pha gốc lưới (`grid_shift_2d`).** Mỗi trục dịch 0, 1/4, 1/2 hoặc 3/4 bề rộng ô, tạo 16 tổ hợp trên lưới `16×16`. Phân tích so sánh 15 pha dịch với pha gốc `(0, 0)` để đo độ nhạy của kết quả với vị trí vạch chia.
2. **Liên thông 4 hướng vs 8 hướng (`connectivity ∈ {1, 2}`):** Khảo sát xem việc nới điều kiện chung cạnh sang chung đỉnh trên `min_count ∈ {3..8}` thay đổi cấu trúc cụm hay chỉ hợp nhất các cụm rìa nhỏ vào vùng lõi."""))

    cd(nbf.v4.new_code_cell("""# [Phụ lục I.1 | Cell 10/11] Độ nhạy 16 pha dịch lưới 16×16 & liên thông 4 vs 8 hướng
deep2d = pd.read_csv(ROOT / "results/sting_2d_deep_dive.csv", encoding="utf-8-sig")

# 1) Bảng độ nhạy 16 tổ hợp dịch lưới 16×16 (pha gốc và 15 pha dịch)
shift_tbl = deep2d[deep2d["section"] == "grid_shift_2d"][
    ["param_or_model", "k_or_dense", "metric_3", "metric_1", "metric_2", "metric_4"]
].copy()
shift_tbl.columns = ["Pha (dx, dy)", "Số cụm k", "Tỷ lệ nhiễu (%)", "ARI vs gốc", "Phủ 2024 (%)", "Đồng thuận nhị phân 2024 (%)"]
for col in ("Tỷ lệ nhiễu (%)", "Phủ 2024 (%)", "Đồng thuận nhị phân 2024 (%)"):
    shift_tbl[col] = (shift_tbl[col].astype(float) * 100.0).round(1)
shift_tbl["Số cụm k"] = shift_tbl["Số cụm k"].astype(int)
shift_tbl["ARI vs gốc"] = shift_tbl["ARI vs gốc"].astype(float).round(4)

print("Phân tích I.1a — 16 tổ hợp dịch lưới 16×16 (fit đến 2023, gán 61 tỉnh đủ điểm năm 2024)")
show_md("**Bảng I.1.** Kiểm định `16` pha dịch lưới `16×16` (fit `≤ 2023`, đánh giá đồng thuận trên `61` tỉnh `2024`).")
show_md(shift_tbl.to_markdown(index=False))

# Kiểm chứng tự động bất biến pha gốc và ngưỡng đồng thuận >= 88.5%
base_row = deep2d[(deep2d["section"] == "grid_shift_2d") & (deep2d["subgroup"] == "shift=(0.00,0.00)")].iloc[0]
assert int(base_row["k_or_dense"]) == 3 and abs(float(base_row["metric_1"]) - 1.0) < 1e-9
non_zero = deep2d[(deep2d["section"] == "grid_shift_2d") & (deep2d["subgroup"] != "shift=(0.00,0.00)")]
assert len(shift_tbl) == 16 and len(non_zero) == 15
assert float(non_zero["metric_4"].min()) >= 0.88

shift_sum = deep2d[deep2d["section"] == "grid_shift_summary"][
    ["param_or_model", "metric_1", "metric_5", "metric_2", "metric_4", "metric_3", "note"]
].copy()
shift_sum.columns = ["Tóm tắt 15 pha dịch", "ARI TB", "ARI min", "Phủ 2024 TB", "Đồng thuận 2024 min", "Nhiễu TB", "Ghi chú phạm vi"]
for col in ("Phủ 2024 TB", "Đồng thuận 2024 min", "Nhiễu TB"):
    shift_sum[col] = (shift_sum[col].astype(float) * 100.0).round(1)
shift_sum["ARI TB"] = shift_sum["ARI TB"].astype(float).round(4)
shift_sum["ARI min"] = shift_sum["ARI min"].astype(float).round(4)
show_md("**Bảng I.2.** Tóm tắt biên độ biến động `ARI`, tỷ lệ phủ và đồng thuận nhị phân qua `15` pha dịch lưới.")
show_md(shift_sum.to_markdown(index=False))

# 2) Bảng đối chiếu liên thông 4 hướng vs 8 hướng qua min_count = 3..8
conn_tbl = deep2d[deep2d["section"] == "connectivity_mc_sweep"][
    ["param_or_model", "k_or_dense", "metric_3", "metric_4", "metric_2", "metric_5", "note"]
].copy()
conn_tbl.columns = ["min_count & Liên thông", "Số cụm k", "Tỷ lệ nhiễu (%)", "ARI vs 4-hướng", "Phủ 2024 (%)", "Silhouette", "Kích thước cụm"]
conn_tbl["Số cụm k"] = conn_tbl["Số cụm k"].astype(int)
conn_tbl["Tỷ lệ nhiễu (%)"] = (conn_tbl["Tỷ lệ nhiễu (%)"].astype(float) * 100.0).round(1)
conn_tbl["Phủ 2024 (%)"] = (conn_tbl["Phủ 2024 (%)"].astype(float) * 100.0).round(1)
conn_tbl["ARI vs 4-hướng"] = conn_tbl["ARI vs 4-hướng"].astype(float).round(4)
conn_tbl["Silhouette"] = conn_tbl["Silhouette"].map(lambda v: "—" if pd.isna(v) else f"{float(v):.3f}")

print("Phân tích I.1b — Liên thông 4 hướng (conn=1) vs 8 hướng (conn=2) trên min_count 3..8:")
show_md("**Bảng I.3.** Đối chiếu liên thông 4 hướng (`conn=1`) vs 8 hướng (`conn=2`) qua ngưỡng `min_count = 3..8`.")
show_md(conn_tbl.to_markdown(index=False))

mc5_c1 = deep2d[(deep2d["section"] == "connectivity_mc_sweep") & (deep2d["param_or_model"] == "mc=5, conn=1 (4-huong)")].iloc[0]
mc5_c2 = deep2d[(deep2d["section"] == "connectivity_mc_sweep") & (deep2d["param_or_model"] == "mc=5, conn=2 (8-huong)")].iloc[0]
assert int(mc5_c1["k_or_dense"]) == 3 and int(mc5_c2["k_or_dense"]) == 1
assert abs(float(mc5_c1["metric_2"]) - float(mc5_c2["metric_2"])) < 1e-9""", metadata={"tags": ["sting-2d-deep-grid"]}))

    md(nbf.v4.new_markdown_cell(r"""### I.2 Hồi quy chuyên sâu `sd_4_2`, Joint 2D Conformal 90% và Quỹ đạo 63 tỉnh (2011–2024)

Ba trụ cột tiếp theo đào sâu đồng thời hai chiều `sd_4_2 × sd_6_1`:
1. **Hồi quy riêng chỉ tiêu `sd_4_2`.** 13 cấu hình dùng 738 cặp lịch sử, sáu fold năm gốc 2017–2022 và 59 tỉnh hồi kiểm 2024. Ridge sai phân có R² CV cao nhất trong 13 cấu hình, bằng `−0,2298700391743068`. Chênh lệch MAE ngoài fold so với giữ điểm dương (`+0,01045` trong CSV), với `p_CR1 = 0,00014656688910037074`. Trên mẫu 2024, HistGradientBoosting có MAE thấp nhất trong 13 cấu hình.
2. **Joint 2D Conformal 90% ([Vovk et al., 2005](https://doi.org/10.1007/b106715)):** So sánh hộp theo từng trục, hộp Bonferroni, hộp $L_\infty$ và elip Mahalanobis hiệu chuẩn từ `364` cặp phần dư ngoài fold (năm gốc `2017–2022`, đích `2018–2023`):

$$E_{1-\alpha} = \Bigl\{r \in \mathbb{R}^2 : (r - \hat{\mu})^\top \hat{\Sigma}^{-1}(r - \hat{\mu}) \le \bigl(q_{1-\alpha}^{\mathrm{Mahal}}\bigr)^2\Bigr\}.$$

Mã lấy căn bậc hai của dạng toàn phương để tính khoảng cách Mahalanobis trước khi lấy phân vị $q_{1-\alpha}^{\mathrm{Mahal}}$. Viết điều kiện theo dạng toàn phương vì vậy dùng bình phương của phân vị. Elip phủ thực nghiệm 58/59 tỉnh năm 2024 với diện tích `0,11780842451712954`.

3. **Quỹ đạo 63 tỉnh (`results/sting_2d_trajectories_63.csv`):** Đối chiếu giai đoạn đầu `2011–2013` với giai đoạn cuối `2022–2024` để tính $(\Delta 4.2, \Delta 6.1)$ và quãng đường 2D. Cột `group_2024` lấy nhóm mô tả theo mã tỉnh từ bảng thống kê năm 2024."""))

    cd(nbf.v4.new_code_cell("""# [Phụ lục I.2 | Cell 11/11] Hồi quy 13 cấu hình sd_4_2, Joint 2D Conformal & Quỹ đạo 63 tỉnh
if "deep2d" not in globals():
    deep2d = pd.read_csv(ROOT / "results/sting_2d_deep_dive.csv", encoding="utf-8-sig")
traj2d = pd.read_csv(ROOT / "results/sting_2d_trajectories_63.csv", encoding="utf-8-sig")

# 1) 13 cấu hình hồi quy sd_4_2
reg42 = deep2d[deep2d["section"] == "sd_4_2_regression_deep"][
    ["param_or_model", "metric_1", "metric_2", "metric_4", "metric_3", "p_value"]
].copy()
reg42.columns = ["Cấu hình dự báo sd_4_2", "CV R²", "HO MAE", "HO RMSE", "HO R²", "p CR1 (63 tỉnh)"]
reg42["CV R²"] = reg42["CV R²"].astype(float).round(4)
reg42["HO MAE"] = reg42["HO MAE"].astype(float).round(4)
reg42["HO RMSE"] = reg42["HO RMSE"].astype(float).round(4)
reg42["HO R²"] = reg42["HO R²"].astype(float).round(3)
reg42["p CR1 (63 tỉnh)"] = reg42["p CR1 (63 tỉnh)"].map(lambda v: "—" if pd.isna(v) else f"{float(v):.5f}")

print("Phân tích I.2a — Hồi quy chuyên sâu biến sd_4_2 (train=738, holdout=59):")
show_md("**Bảng I.4.** Tổng hợp `13` cấu hình hồi quy chuyên sâu cho chỉ tiêu `4.2 Kiểm soát tham nhũng`.")
show_md(reg42.to_markdown(index=False))

# 2) Joint 2D Conformal 90%
conf2d = deep2d[deep2d["section"] == "joint_2d_conformal_90"][
    ["param_or_model", "metric_1", "metric_2", "metric_4", "metric_5", "metric_3", "note"]
].copy()
conf2d.columns = ["Phương pháp vùng 2D (90%)", "Phủ 2024 (%)", "Diện tích 2D", "Bán kính 4.2", "Bán kính 6.1", "DT vs Bonferroni", "Ghi chú hiệu chỉnh"]
conf2d["Phủ 2024 (%)"] = (conf2d["Phủ 2024 (%)"].astype(float) * 100.0).round(1)
conf2d["Diện tích 2D"] = conf2d["Diện tích 2D"].astype(float).round(4)
conf2d["Bán kính 4.2"] = conf2d["Bán kính 4.2"].astype(float).round(4)
conf2d["Bán kính 6.1"] = conf2d["Bán kính 6.1"].astype(float).round(4)
conf2d["DT vs Bonferroni"] = conf2d["DT vs Bonferroni"].astype(float).round(3)

print("Phân tích I.2b — Joint 2D Conformal 90% (364 cặp hiệu chuẩn đích 2018–2023, 59 tỉnh đánh giá năm 2024)")
show_md("**Bảng I.5.** Đối chiếu `4` vùng dự báo `Joint 2D Conformal 90%` (tập hiệu chuẩn `364` cặp, holdout `59` tỉnh).")
show_md(conf2d.to_markdown(index=False))

bonf = deep2d[(deep2d["section"] == "joint_2d_conformal_90") & (deep2d["param_or_model"].str.startswith("Bonferroni"))].iloc[0]
mahal = deep2d[(deep2d["section"] == "joint_2d_conformal_90") & (deep2d["param_or_model"].str.startswith("Mahalanobis"))].iloc[0]
assert float(mahal["metric_1"]) >= 0.90
assert float(mahal["metric_2"]) < float(bonf["metric_2"])

# 3) Tóm tắt 4 góc phần tư & các tỉnh dẫn đầu / giảm điểm trên 63 tỉnh
quad2d = deep2d[deep2d["section"] == "trajectories_quadrant_2d"][
    ["param_or_model", "n_eval", "k_or_dense", "metric_1", "metric_2", "metric_4", "note"]
].copy()
quad2d.columns = ["Góc phần tư 2D (2011–13 → 2022–24)", "Số tỉnh", "Ngoài vùng 2024", "TB Δ4.2", "TB Δ6.1", "TB quãng đường 2D", "Đại diện & cấu trúc 2024"]
quad2d["Số tỉnh"] = quad2d["Số tỉnh"].astype(int)
quad2d["Ngoài vùng 2024"] = quad2d["Ngoài vùng 2024"].astype(int)
for c in ("TB Δ4.2", "TB Δ6.1", "TB quãng đường 2D"):
    quad2d[c] = quad2d[c].astype(float).round(4)

print("Phân tích I.2c — Phân rã 63 quỹ đạo 2D (2011–13 → 2022–24):")
show_md("**Bảng I.6.** Phân rã `63` quỹ đạo 2D dài hạn (`2011–2013 → 2022–2024`) theo 4 góc phần tư.")
show_md(quad2d.to_markdown(index=False))

assert len(traj2d) == 63 and int(quad2d["Số tỉnh"].sum()) == 63
assert traj2d["group_2024"].notna().all()
top_pos = traj2d[traj2d["quadrant_2d"] == "Cải thiện kép (+,+)"].nlargest(5, "vec_norm_2d")
neg_rows = traj2d[traj2d["quadrant_2d"].isin(["Suy giảm kép (−,−)", "Giảm 4.2 / tăng 6.1 (−,+)"])]
highlight_2d = pd.concat([top_pos, neg_rows], ignore_index=True)[
    ["province_vi", "quadrant_2d", "delta_4_2", "delta_6_1", "vec_norm_2d", "path_length_2d", "cell_2023", "cell_2024", "group_2024"]
].copy()
highlight_2d.columns = ["Tỉnh / Thành phố", "Góc phần tư", "Δ4.2", "Δ6.1", "Độ dài vector", "Tổng quãng đường", "Ô 2023", "Ô 2024", "Nhóm mô tả 2024"]
for c in ("Δ4.2", "Δ6.1", "Độ dài vector", "Tổng quãng đường"):
    highlight_2d[c] = highlight_2d[c].astype(float).round(4)
print("Top 5 Cải thiện kép (+,+) và 2 tỉnh có Δ4.2 âm:")
show_md("**Bảng I.7.** Top 5 tỉnh cải thiện kép mạnh nhất và 2 tỉnh có `Δ4.2` âm (`2011–2024`).")
show_md(highlight_2d.to_markdown(index=False))

show_md("**Hình I.1.** Tổng hợp trực quan 4 trụ cột phân tích chuyên sâu STING 2 chiều (`results/figs/sting_2d_deep_dive.png`).")
display(Image(filename=str(ROOT / "results/figs/sting_2d_deep_dive.png")))""", metadata={"tags": ["sting-2d-deep-dive"]}))

    return nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": KERNELSPEC})


def main() -> int:
    # Prepare the font cache before execution so first-run setup messages do
    # not become notebook stderr; actual cell warnings remain visible.
    import matplotlib.font_manager  # noqa: F401

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.path.insert(0, str(ROOT))
    from scripts.common.notebook_checks import notebook_issues

    OUT.parent.mkdir(parents=True, exist_ok=True)
    image = ROOT / "results/figs/papi_zscore_comparison.png"
    notebooks = {OUT: build_notebook, APPENDIX_OUT: build_appendix_notebook}

    with TemporaryDirectory(prefix=".sting-papi-", dir=OUT.parent) as directory:
        staging = Path(directory)
        code_counts = {}
        for target, build in notebooks.items():
            staged = staging / target.name
            nbf.write(build(), str(staged))
            env = {
                **os.environ,
                "STING_REPO_ROOT": str(ROOT),
                "SUBMISSION_DEMO_NB_PATH": str(staged),
            }
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", "-m", "nbconvert", "--to", "notebook", "--execute", "--inplace", str(staged)],
                cwd=ROOT,
                env=env,
                capture_output=True,
                encoding="utf-8",
                timeout=600,
            )
            if proc.returncode != 0:
                print(f"nbconvert FAILED ({target.name}):\n" + proc.stdout[-4000:])
                print("STDERR:\n" + proc.stderr[-4000:])
                return 1

            executed = staged.read_text(encoding="utf-8")
            checked = json.loads(executed)
            issues = notebook_issues(checked)
            if issues:
                print(f"{target.name} chưa đạt:", "; ".join(issues))
                return 1
            code_counts[target] = sum(cell["cell_type"] == "code" for cell in checked["cells"])
            staged.write_text(executed, encoding="utf-8", newline="\n")

        main_cells = json.loads((staging / OUT.name).read_text(encoding="utf-8"))["cells"]
        png = next(
            (
                output["data"]["image/png"]
                for cell in main_cells
                if "papi-zscore-comparison" in cell["metadata"].get("tags", [])
                for output in cell["outputs"]
                if "image/png" in output.get("data", {})
            ),
            None,
        )
        if png is None:
            print("Notebook thiếu hình đối chiếu z-score.")
            return 1

        staged_img = staging / image.name
        staged_img.write_bytes(b64decode("".join(png), validate=True))
        with _publication_lock(OUT):
            replaced = []
            try:
                for target in (image, APPENDIX_OUT, OUT):
                    backup = None
                    if target.exists():
                        backup = staging / f"{target.name}.previous"
                        shutil.copy2(target, backup)
                    (staging / target.name).replace(target)
                    replaced.append((target, backup))
            except OSError:
                for target, backup in reversed(replaced):
                    if backup is None:
                        target.unlink()
                    else:
                        backup.replace(target)
                raise

    for target, count in code_counts.items():
        print(f"notebook OK ({target.name}): {count} code cells, 0 error outputs, mọi ô có output")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
