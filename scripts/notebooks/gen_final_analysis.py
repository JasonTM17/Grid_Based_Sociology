"""Sinh và chạy notebook phân tích chính và notebook phân tích mở rộng STING–PAPI.

Cách dùng:
    python scripts/notebooks/gen_final_analysis.py
"""
from __future__ import annotations

import ast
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
EXTENDED_OUT = OUT.with_name("Nhom15_STING_PAPI_MoRong.ipynb")
KERNELSPEC = {"display_name": "Python 3", "language": "python", "name": "python3"}

PROJECT_ROOT_SETUP = """import sys
from pathlib import Path

# Kiểm tra đủ mã nguồn, dữ liệu và cấu hình khi nhận diện thư mục gốc.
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

_SIZE_NAMES = {808: "808", 1_000: "`10³`", 10_000: "`10⁴`", 100_000: "`10⁵`", 1_000_000: "`10⁶`"}


def _vn(value: float, digits: int) -> str:
    """Số thập phân theo quy tắc tiếng Việt: dấu phẩy ngăn phần thập phân."""
    return f"{float(value):.{digits}f}".replace(".", ",")


def _performance_facts() -> dict[str, str]:
    """Đọc các bảng đo hiệu năng đã lưu để dựng markdown khi sinh notebook.

    Số liệu hiệu năng phụ thuộc từng lần đo nên không được hardcode trong
    generator: mọi con số trong phần 3.4 lấy trực tiếp từ `results/`.
    """
    efficiency = pd.read_csv(ROOT / "results/sting_efficiency.csv")
    query = pd.read_csv(ROOT / "results/sting_query_benchmark.csv")
    totals = (
        efficiency.loc[efficiency["step"].str.startswith("Tổng")]
        .pivot(index="n", columns="algorithm", values="seconds_median") * 1000
    )
    core = query.loc[query["box"].eq("4 × 4 ô ở tâm")].pivot(index="n", columns="method", values="seconds") * 1000
    scan, rect, top = "Quét từng điểm", "Quét ô (query_rect)", "Từ trên xuống (query_top_down)"
    slowdown = [totals.loc[size, "STING"] / totals.loc[size, "DBSCAN"] for size in (808, 1_000)]
    earlier = pd.read_csv(ROOT / "results/rigor_regime_and_sting_bench.csv")
    tight = earlier.loc[earlier["section"].eq("query_top_down_papi") & earlier["regime_or_box"].eq("tight_core")]
    assert not tight.empty
    visited, visited_total = (int(v) for v in str(tight["note"].iat[0]).split(", ")[0].removeprefix("visited=").split("/"))
    tight_low, tight_high = _vn(tight["speedup"].min(), 1), _vn(tight["speedup"].max(), 1)
    scan_faster = [_SIZE_NAMES[int(size)] for size in core.index if core.loc[size, scan] < core.loc[size, rect]]
    facts = {
        "sting_808": _vn(totals.loc[808, "STING"], 1),
        "kmeans_808": _vn(totals.loc[808, "K-Means k=3"], 1),
        "db_808": _vn(totals.loc[808, "DBSCAN"], 1),
        "sting_1k": _vn(totals.loc[1_000, "STING"], 1),
        "kmeans_1k": _vn(totals.loc[1_000, "K-Means k=3"], 1),
        "db_1k": _vn(totals.loc[1_000, "DBSCAN"], 1),
        "slowdown_low": _vn(min(slowdown), 1),
        "slowdown_high": _vn(max(slowdown), 1),
        "sting_10k": _vn(totals.loc[10_000, "STING"], 1),
        "kmeans_10k": _vn(totals.loc[10_000, "K-Means k=3"], 1),
        "db_10k": _vn(totals.loc[10_000, "DBSCAN"], 1),
        "sting_1m_s": _vn(totals.loc[1_000_000, "STING"] / 1000, 2),
        "kmeans_1m_s": _vn(totals.loc[1_000_000, "K-Means k=3"] / 1000, 2),
        "growth_sting": _vn(totals.loc[1_000_000, "STING"] / totals.loc[10_000, "STING"], 0),
        "growth_kmeans": _vn(totals.loc[1_000_000, "K-Means k=3"] / totals.loc[10_000, "K-Means k=3"], 0),
        "growth_dbscan": _vn(totals.loc[100_000, "DBSCAN"] / totals.loc[10_000, "DBSCAN"], 0),
        "rect_min": _vn(core[rect].min(), 2),
        "rect_max": _vn(core[rect].max(), 2),
        "scan_808": _vn(core.loc[808, scan], 3),
        "scan_1m": _vn(core.loc[1_000_000, scan], 1),
        "scan_faster_list": ", ".join(scan_faster[:-1]) + " và " + scan_faster[-1],
        "top_down_faster": str(int((core[top] < core[rect]).sum())),
        "n_sizes": str(len(core)),
        "populated": str(int(query.loc[query["n"].eq(808), "populated_cells"].iat[0])),
        "tight_visited": str(visited),
        "tight_total": str(visited_total),
        "tight_speed": tight_low if tight_low == tight_high else f"{tight_low} đến {tight_high}",
    }
    return facts


def _ablation_facts() -> dict[str, str]:
    """Đọc bảng ablation đã lưu để dựng markdown Mục 10; không hardcode số phân hoạch."""
    frame = pd.read_csv(ROOT / "results/sting_ablation.csv").set_index("option")
    base = frame.loc["Tầng 2 · ngưỡng 5 · kề 4 hướng · không lọc"]
    mc3, mc6, mc7 = frame.loc["3 điểm"], frame.loc["6 điểm"], frame.loc["7 điểm"]
    lv1 = frame.loc["Tầng 1 (lưới 4×4)"]
    cn8 = frame.loc["Kề 8 hướng (thêm ô chạm góc)"]
    zf = frame.loc["Bật với z = 2,0"]

    def sizes(row) -> list[int]:
        return ast.literal_eval(row["cluster_sizes"])

    def pct(value: float) -> str:
        return f"{value:.1%}".replace(".", ",")

    return {
        "base_clusters": str(int(base["n_clusters"])),
        "base_dense": str(int(base["n_dense_cells"])),
        "base_noise": pct(base["noise_ratio"]),
        "base_sil": _vn(base["silhouette"], 2),
        "holdout_n": str(int(base["holdout_n"])),
        "mc3_dense": str(int(mc3["n_dense_cells"])),
        "mc3_noise": pct(mc3["noise_ratio"]),
        "mc3_in": str(int(mc3["train_moved_in"])),
        "mc6_clusters": str(int(mc6["n_clusters"])),
        "mc6_clustered": str(sum(sizes(mc6))),
        "mc6_sil": _vn(mc6["silhouette"], 2),
        "mc6_out": str(int(mc6["train_moved_out"])),
        "mc6_out_sil": _vn(mc6["moved_out_baseline_silhouette"], 2),
        "mc678_in": str(int(mc6["holdout_in_cluster"])),
        "gap": str(int(base["holdout_in_cluster"]) - int(mc6["holdout_in_cluster"])),
        "mc7_clusters": str(int(mc7["n_clusters"])),
        "mc7_largest": str(max(sizes(mc7))),
        "mc7_out": str(int(mc7["train_moved_out"])),
        "lv1_largest": str(max(sizes(lv1))),
        "lv1_ari": _vn(lv1["ari_vs_full"], 3),
        "lv1_in": str(int(lv1["train_moved_in"])),
        "lv1_in_holdout": str(int(lv1["holdout_in_cluster"])),
        "lv1_kept": str(int(lv1["holdout_status_kept"])),
        "cn8_clusters": str(int(cn8["n_clusters"])),
        "cn8_largest": str(max(sizes(cn8))),
        "cn8_changed": str(int(cn8["train_status_changed"])),
        "cn8_in": str(int(cn8["holdout_in_cluster"])),
        "z_removed": str(int(base["n_dense_cells"]) - int(zf["n_dense_cells"])),
        "z_noise": pct(zf["noise_ratio"]),
        "z_out": str(int(zf["train_moved_out"])),
        "z_in": str(int(zf["holdout_in_cluster"])),
        "z_kept": str(int(zf["holdout_status_kept"])),
    }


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
    perf = _performance_facts()

    md(nbf.v4.new_markdown_cell(r"""# Phân cụm STING trên dữ liệu PAPI (2011–2024)

**Đồ án môn Học máy (`MALE431984`) · Nhóm 15 · Chủ đề 6: Phân cụm dựa trên lưới**<br>
Nguyễn Tiến Sơn (`24110054`) · Trần Thị Ngọc Quyên (`24110051`) · GVHD ThS. Lê Minh Tân

Nhóm dùng STING để tìm vùng dày của các quan sát tỉnh–năm trên hai trục PAPI. Chỉ tiêu **4.2** đo kiểm soát tham nhũng trong cung ứng dịch vụ công. Chỉ tiêu **6.1** đo y tế công lập.

| Số quan sát | Dùng để làm gì |
|---:|---|
| 882 | Bảng dữ liệu 63 tỉnh × 14 năm, gồm cả dòng thiếu điểm |
| 869 | Dòng đủ hai điểm để mô tả toàn kỳ 2011–2024 |
| 808 | Dòng đủ hai điểm để dựng lưới tham chiếu 2011–2023 |
| 61 | Tỉnh đủ hai điểm để STING gán lên lưới năm 2024 |
| 59 | Tỉnh ghép được dữ liệu 2023–2024 để đối chiếu chuyển nhóm và dự báo |

[Bài báo STING của Wang, Yang & Muntz](https://www.vldb.org/conf/1997/P186.PDF) · [Dữ liệu PAPI](https://papi.org.vn/du-lieu-papi/) · [Dữ liệu đối chiếu trên Mendeley](https://doi.org/10.17632/wbk42j9wc8.1)"""))

    cd(nbf.v4.new_code_cell("""# [Khởi tạo] Nạp thư viện, mã nguồn STING và bảng PAPI
import json
import math
from collections import Counter
""" + PROJECT_ROOT_SETUP + """

# Nạp các phụ thuộc một lần để các ô phân tích dùng cùng môi trường.
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from IPython.display import HTML, Image, Markdown, display
from matplotlib.patches import Rectangle
from sklearn.cluster import DBSCAN, KMeans
from sklearn.datasets import make_blobs
from sklearn.metrics import (
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    normalized_mutual_info_score,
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
from scripts.common.cluster_evaluation import (
    adjusted_rand_index,
    clustered_silhouette_samples,
    expected_rand_index,
    median_time,
    pair_agreement,
    pair_table,
    rand_index,
    silhouette_by_cluster,
    silhouette_figure,
    silhouette_terms,
)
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
    reference_grid_trace_figure,
    scaling_comparison_figure,
    sensitivity_grid_figure,
    sting_steps_figure,
)
from scripts.common.papi_forecast import (
    ORIGIN_YEAR,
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


def show_md(text: str) -> None:
    display(Markdown(text))


# Kiểm tra kích thước và tính duy nhất của khóa tỉnh–năm trước khi dùng bảng.
panel = load_panel()
assert panel.shape == (882, 41)
assert not panel.duplicated(["province_code", "year"]).any()
print(f"Bảng PAPI có {len(panel)} quan sát tỉnh–năm và {panel.shape[1]} cột.")
print(
    f"Phạm vi gồm {panel.province_code.nunique()} tỉnh, thành phố giai đoạn "
    f"{panel.year.min()}–{panel.year.max()}."
)"""))

    md(nbf.v4.new_markdown_cell(r"""## Phần 1. Lý thuyết STING và kiểm tra trên dữ liệu giả lập

### 1.1 Chia lưới, chọn ô dày và nối ô

1. **Chia lưới.** `fit()` chia đều mỗi trục và lưu số điểm trong từng ô. Cấu hình PAPI có ba tầng `1×1 → 4×4 → 16×16`.
2. **Tạo cụm.** `cluster()` chọn ô có ít nhất `min_count` điểm rồi nối các ô dày chung cạnh. Mỗi vùng liên thông cho một nhãn cụm.
3. **Gán điểm mới.** `predict()` tra ô trên lưới đã dựng. Điểm ngoài vùng dày nhận nhãn `−1`.

Với `R` ô trên trục `j` có biên dưới $l_j$ và biên trên $u_j>l_j$, chỉ số ô của điểm trong biên được tính như sau.

$$\Delta_j=\frac{u_j-l_j}{R},\qquad c_j(x)=\min\!\left(\left\lfloor\frac{x_j-l_j}{\Delta_j}\right\rfloor,\,R-1\right).$$

**Cài đặt của Nhóm 15 so với STING gốc**

| Khâu | Wang, Yang và Muntz (1997) | Cài đặt của nhóm trên PAPI |
|---|---|---|
| Thống kê ô | Tính thống kê ở ô lá rồi tổng hợp lên ô cha, có lưu loại phân phối. | `fit()` tính đếm, trung bình, độ lệch chuẩn và cực trị trực tiếp ở mỗi tầng, lưu các ô có điểm. |
| Chọn và ghép ô | Chọn ô liên quan theo điều kiện truy vấn và khoảng tin cậy hoặc khoảng ước lượng. Bài báo dùng BFS để mở rộng vùng. | `cluster()` chọn ô có ít nhất 5 quan sát ở tầng `16×16`, rồi dùng DFS nối ô chung cạnh. Tùy chọn `significance_z` được tắt trong cấu hình chính. |
| Truy vấn và gán nhãn | Duyệt từ trên xuống để trả vùng thỏa điều kiện truy vấn. | `query_top_down()` tỉa nhánh theo xác suất có điểm trong hộp. Khi phân cụm PAPI, `predict()` tra nhãn trên lưới đã dựng từ lịch sử. |

Xem Mục 2.3 của báo cáo và [Mục 3, 5 của bài báo STING](https://www.vldb.org/conf/1997/P186.PDF).

Ví dụ lưới `3×3` có hai nhóm ô dày chỉ chạm góc. Với kề chung cạnh, STING tìm hai cụm, mỗi cụm bảy điểm, và một điểm ngoài vùng dày."""))

    cd(nbf.v4.new_code_cell("""# [Phần 1.1] Minh họa cách nối ô dày trên lưới 3×3
# 1. Tạo 15 điểm sao cho hai nhóm ô dày chỉ chạm góc khi min_count = 3.
counts_3x3 = np.array([[4, 3, 0], [1, 0, 4], [0, 0, 3]])
positions_3x3 = [(col, 2 - row) for row in range(3) for col in range(3)]
points_3x3 = np.repeat(positions_3x3, counts_3x3.ravel(), axis=0)
model_3x3 = STING(n_levels=2, factor=3, min_count=3).fit(points_3x3)
labels_3x3 = model_3x3.cluster(level=1, connectivity=1)

# 2. Đối chiếu số điểm trong ô, kích thước cụm và điểm lẻ ở ô thưa.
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

# 3. Kiểm tra kề chéo trên cùng các ô dày và giữ nguyên trạng thái của điểm lẻ.
labels_8 = model_3x3.cluster(level=1, connectivity=2)
assert model_3x3.n_clusters_ == 1 and (labels_8 == 0).sum() == 14
np.testing.assert_array_equal(labels_8 == -1, labels_3x3 == -1)
print("Nếu nối cả ô chạm góc: một cụm 14 điểm và một điểm ngoài vùng dày.")
fig_steps = sting_steps_figure()
show_md("**Hình 1.1.** Minh họa quy trình 4 bước STING trên lưới tối giản `3×3` (`min_count = 3`, kề 4 hướng).")
plt.show()"""))

    md(nbf.v4.new_markdown_cell(r"""### 1.2 Kiểm tra trên 240 điểm giả lập

Nhóm sinh 240 điểm từ hai nhóm Gauss và tính ARI trên toàn bộ mẫu, kể cả điểm nhận nhãn `−1`. Kết quả **ARI 0,950** đo mức khớp với nhãn sinh mẫu. Các ca có đáp án biết trước bên dưới kiểm tra riêng tọa độ ô, đếm điểm, gán nhãn và hành vi truy vấn. Đối chiếu với Mục 5.1 của báo cáo."""))

    cd(nbf.v4.new_code_cell("""# [Phần 1.2] Kiểm tra STING trên dữ liệu mô phỏng và ở biên lưới
# 1. Sinh 240 điểm từ hai nhóm Gauss và so sánh nhãn STING với nhãn sinh mẫu bằng ARI.
X_syn, y_syn_true = make_blobs(
    n_samples=240, centers=[(-6, -6), (6, 6)], cluster_std=0.6, random_state=42
)
m_syn = STING(n_levels=3, factor=4, min_count=3).fit(X_syn)
lab_syn = m_syn.cluster(level=2, connectivity=1)
for cells_at_level in m_syn.cells_.values():
    assert sum(cell.count for cell in cells_at_level.values()) == len(y_syn_true)
ari_syn = adjusted_rand_score(y_syn_true, lab_syn)
assert ari_syn >= 0.9

# 2. Kiểm tra tổng số điểm khi truy vấn toàn miền lưới.
full_box = [(float(m_syn.bounds_min_[j]), float(m_syn.bounds_max_[j])) for j in range(2)]
whole_grid_count = m_syn.query_rect(full_box, level=2)["count"]
assert whole_grid_count == len(X_syn)
assert m_syn.query_top_down(full_box, level=2)["count"] == len(X_syn)

# Kiểm tra cận trên và điểm mới bằng cấu hình nhỏ, có đáp án tính được bằng tay.
test_points = np.repeat([[0.0, 0.0], [1.0, 1.0]], 4, axis=0)
boundary_grid = STING(n_levels=2, factor=3, min_count=4).fit(test_points)
boundary_grid.cluster()
last_cell = boundary_grid.cells_[1][(2, 2)]
assert last_cell.count == 4
np.testing.assert_allclose(last_cell.mean, [1.0, 1.0])
np.testing.assert_array_equal(boundary_grid.predict([[0.9, 0.9], [0.5, 0.5], [1.01, 1.01]]), [1, -1, -1])

# Một ô hiếm có thể bị cắt khi ước lượng xác suất, dù nằm trọn trong vùng hỏi.
rare_grid = STING(n_levels=3, factor=2, min_count=1).fit(
    np.vstack([np.zeros((100, 2)), [[0.95, 0.95], [1.0, 1.0]]])
)
rare_box = [(0.75, 1.0)] * 2
rare_counts = [
    rare_grid.query_rect(rare_box, level=2)["count"],
    rare_grid.query_top_down(rare_box, confidence=0.95, level=2)["count"],
    rare_grid.query_top_down(rare_box, confidence=1.0, level=2)["count"],
]
assert rare_counts == [2, 0, 2]
show_md("**Bảng 1.1.** Các ca kiểm chứng có kết quả biết trước.")
display(pd.DataFrame([
    ["Cận trên (1, 1)", "4 điểm ở ô cuối (2, 2), trung bình (1, 1)"],
    ["Gán điểm mới", "Ô dày → 1, ô rỗng và ngoài miền → −1"],
    ["Hộp phủ toàn lưới Gauss", f"Hai hàm cùng đếm {whole_grid_count}/240 điểm"],
    ["Hộp chứa ô hiếm", f"Quét ô {rare_counts[0]}, tỉa 0,95: {rare_counts[1]}, tắt tỉa xác suất: {rare_counts[2]}"],
], columns=["Ca thử", "Kết quả thực thi"]))

# Khi xác suất rất nhỏ, log1p và expm1 giảm sai số do phép trừ hai số gần nhau.
p_test, n_test = 1e-18, 10**18
p_naive = 1.0 - (1.0 - p_test) ** n_test
p_stable = -math.expm1(n_test * math.log1p(-p_test))
assert p_naive == 0.0 and abs(p_stable - (1.0 - math.exp(-1.0))) < 1e-9
print(
    f"Dữ liệu giả lập 240 điểm: ARI = {ari_syn:.3f} | {m_syn.n_clusters_} cụm | "
    f"Tỷ lệ nhiễu {(lab_syn == -1).mean():.1%} | Truy vấn toàn lưới đếm {whole_grid_count}/{len(X_syn)} điểm | "
    f"p_any(1e-18, 1e18): naive={p_naive:.1f} vs expm1={p_stable:.4f}."
)

# 3. Vẽ nhãn sinh mẫu và nhãn STING trên cùng hệ tọa độ để đối chiếu.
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

    md(nbf.v4.new_markdown_cell(r"""## Phần 2. Dữ liệu PAPI và chuẩn hóa hai chỉ tiêu

### 2.1 Tiền xử lý từ 14 bảng tính gốc

Mỗi dòng trong bảng `882×41` là một tỉnh trong một năm. Từ 14 bảng tính gốc, nhóm xử lý dòng trùng, mã thiếu, thang điểm và cờ cực trị, rồi ghép theo khóa tỉnh–năm và chuẩn hóa trên mẫu phù hợp. Bảng giữ lại 4.284 ô thiếu ngoài kỳ thu thập và 365 ô thiếu trong kỳ, tính trên 37 cột chỉ tiêu. Đối chiếu Mendeley khớp 5.118 giá trị số trên 756 khóa tỉnh–năm có trong cả hai nguồn.

Hai chỉ tiêu `4.2–6.1` giữ nguyên thang điểm trong dữ liệu đã kiểm tra. Trong phép quét 224 tổ hợp cặp chỉ tiêu và cấu hình lưới, 4 tổ hợp đạt bộ lọc về số cụm, tỷ lệ ngoài vùng dày, tỷ trọng cụm lớn nhất và độ phủ. Cấu hình được chọn đạt điểm tổng hợp cao nhất trong nhóm này, **0,6213**. Lưới thử học trên 626 dòng đủ hai chỉ tiêu đến hết 2020 và đưa 103/121 quan sát của giai đoạn 2021–2022 vào cụm. Sau khi chốt cặp chỉ tiêu và cấu hình, nhóm dựng lại lưới tham chiếu trên 808 dòng đủ điểm đến hết 2023 để gán cho năm 2024. Xem Bảng 3.2 và 4.3 của notebook tiền xử lý, cùng Mục 3.2 và 4.1 trong báo cáo.

Bảng gốc giữ các ô thiếu. STING dùng các dòng đủ điểm 4.2 và 6.1. [Notebook tiền xử lý](Nhom15_TienXuLy_PAPI.ipynb)"""))

    cd(nbf.v4.new_code_cell("""# [Phần 2.1a] Tái lập tiền xử lý và rà soát thang đo PAPI
# 1. Dùng cặp chỉ tiêu đã chốt để chạy lại quy trình từ 14 bảng tính gốc.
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
print(f"Đã chạy lại {len(PREPROCESSING_PIPELINE)} bước từ 14 bảng tính. Bảng 882×41 khớp trong dung sai 1e-12.")
show_md("**Bảng 2.1.** Nhật ký tái lập 6 bước `PREPROCESSING_PIPELINE` từ 14 workbook PAPI gốc.")
display(pd.DataFrame(prep_state["log"], columns=["Bước trong PREPROCESSING_PIPELINE", "Kết quả thực thi"]))

# 2. Đối chiếu nhật ký kiểm tra và thông tin thang đo của 37 chỉ tiêu.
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

# 3. Kiểm tra phép ghép một–một và rà soát tám chỉ tiêu ứng viên đến năm 2023.
ext_info = check_external_integration(panel, ROOT / "data/processed/external_master_63_2011_2024.csv")
assert ext_info["shape"] == (882, 59) and ext_info["cardinality"] == "one_to_one" and ext_info["same_keys"]

fs_summary, _ = feature_selection_summary(
    panel, prep_state["score_cols"], candidate_features=ALLOWLIST_FEATURES,
    flagged_names=prep_state["training_flagged_names"],
)
show_md("**Bảng 2.3.** Tổng hợp phương sai, tương quan và cờ `scale_audit` của 8 tiểu chỉ tiêu sạch (`≤ 2023`).")
display(fs_summary[["Tên chỉ tiêu", "Min (≤cutoff)", "Max (≤cutoff)", "Phương sai (ddof=0)", "|r| max với biến khác", "Bị cờ scale_audit"]].round(4))

# 4. Đối chiếu độ nhạy của kết quả STING theo phương án tiền xử lý trên dữ liệu huấn luyện.
exp_df, _ = run_sting_preprocessing_experiments(panel, sting_cfg=cfg["sting"], features=feats)
show_md("**Bảng 2.4.** Thực nghiệm độ nhạy tiền xử lý trên lưới STING `16×16` (`2011–2023`).")
display(exp_df)"""))

    md(nbf.v4.new_markdown_cell(r"""#### Đọc hình tiền xử lý

Khung trái phân biệt ô thiếu ngoài kỳ thu thập và ô thiếu trong kỳ. Khung giữa cho thấy `sd_5_4` có thay đổi thang đo được ghi trong bảng tính và `sd_2_1` có bước nhảy trung bình cần đối chiếu. Khung phải so sánh ba phương án tiền xử lý qua kiểm định chéo, dùng R² cho Ridge và F1 vĩ mô cho hai mô hình phân loại. So trong từng mô hình, biến thể có độ lệch tuyệt đối lớn nhất so với A là điền trung vị ở Ridge (**0,015** điểm R²)."""))

    cd(nbf.v4.new_code_cell(r"""# [Phần 2.1b] Minh họa dữ liệu thiếu, bước nhảy và độ nhạy tiền xử lý
sens = pd.read_csv(ROOT / "results/preprocessing_sensitivity.csv")
by_year = prep_state["missing_summary"]["by_year"]
yearly_means = panel.groupby("year")[["sd_5_4", "sd_2_1", "sd_4_2", "sd_6_1"]].mean()

with style_context():
    fig, (ax_m, ax_s, ax_cv) = plt.subplots(1, 3, figsize=(13.6, 3.95), dpi=140, layout="constrained")
    # 1. Phân biệt ô thiếu ngoài giai đoạn thu thập và ô thiếu trong giai đoạn đó.
    yrs = by_year["Năm"].to_numpy()
    s_miss = by_year["Thiếu cấu trúc (ngoài cửa sổ)"].to_numpy()
    w_miss = by_year["Thiếu trong cửa sổ"].to_numpy()
    ax_m.bar(yrs, s_miss, color="#CBD5E1", label=f"Ngoài cửa sổ ({int(s_miss.sum())})")
    ax_m.bar(yrs, w_miss, bottom=s_miss, color="#D55E00", label=f"Trong cửa sổ ({int(w_miss.sum())})")
    ax_m.set_title("1. Giá trị thiếu theo giai đoạn thu thập", fontsize=10.2)
    ax_m.set_xlabel("Năm")
    ax_m.set_ylabel("Số ô thiếu / 37 cột")
    ax_m.set_xticks(yrs[::3])
    ax_m.grid(axis="y", alpha=0.18)
    ax_m.legend(loc="upper right", fontsize=7.8, framealpha=0.92)

    # 2. Đối chiếu những chỉ tiêu có bước nhảy với cặp 4.2 và 6.1.
    ax_s.plot(yearly_means.index, yearly_means["sd_5_4"], "o-", color="#D55E00", lw=1.6, label="sd_5_4 (đổi thang 2021)")
    ax_s.plot(yearly_means.index, yearly_means["sd_2_1"], "s--", color=PALETTE["purple"], lw=1.5, label="sd_2_1 (bước nhảy 2018)")
    ax_s.plot(yearly_means.index, yearly_means["sd_4_2"], "o-", color=PALETTE["blue"], lw=1.9, label="sd_4_2 (chọn)")
    ax_s.plot(yearly_means.index, yearly_means["sd_6_1"], "^-", color=PALETTE["green"], lw=1.9, label="sd_6_1 (chọn)")
    ax_s.axvline(2021, color="#94A3B8", linestyle=":", lw=1.1)
    ax_s.set_title("2. Bước nhảy trung bình năm", fontsize=10.2)
    ax_s.set_xlabel("Năm")
    ax_s.set_ylabel("Trung bình các tỉnh có điểm")
    ax_s.set_xticks(yrs[::3])
    ax_s.grid(alpha=0.18)
    ax_s.legend(loc="upper left", fontsize=7.6, framealpha=0.92)

    # 3. Dùng các kết quả kiểm định chéo đã lưu để đối chiếu phương án A, B và C.
    #    Thanh sai số biểu thị độ lệch chuẩn của điểm kiểm định chéo ở phương án A.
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

    md(nbf.v4.new_markdown_cell(r"""### 2.2 Chuẩn hóa z-score và ví dụ Lạng Sơn

Chuẩn hóa đưa hai trục về cùng cách đo độ lệch so với trung bình.

$$z_j(x)=\frac{x_j-\mu_j}{\sigma_j}.$$

Trên mẫu mô tả toàn kỳ, Lạng Sơn năm 2024 có z-score khoảng `0,9005` ở 4.2 và `0,3737` ở 6.1. Phần 4 dùng bộ chuẩn hóa học đến năm 2023 để tính ô trên lưới tham chiếu."""))

    cd(nbf.v4.new_code_cell("""# [Phần 2.2] Đối chiếu phép tính z-score cho Lạng Sơn năm 2024
# 1. Ước lượng bộ chuẩn hóa toàn kỳ trên 869 quan sát để minh họa mô tả.
#    Lưới tham chiếu cho năm 2024 dùng bộ chuẩn hóa riêng ở Phần 3.1a.
complete = panel.dropna(subset=feats).copy()
Xraw = complete[feats].to_numpy(dtype=float)
full_scaler = StandardScaler().fit(complete[feats])
Xz = full_scaler.transform(complete[feats])

total_2024 = int(panel.year.eq(2024).sum())
eligible_2024_cnt = int(complete.year.eq(2024).sum())
missing_cells = int(panel[feats].isna().sum().sum())
print(f"869 quan sát đủ hai chỉ tiêu ({len(complete)}/882); năm 2024 đóng góp {eligible_2024_cnt}/{total_2024} quan sát.")
print(f"Hai chỉ tiêu có {missing_cells} ô thiếu trên {len(panel) - len(complete)} dòng tỉnh–năm.")

# 2. Tính z-score thủ công cho Lạng Sơn rồi đối chiếu với StandardScaler.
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

    md(nbf.v4.new_markdown_cell(r"""## Phần 3. Phân cụm STING trên PAPI

### 3.1 Lưới mô tả và lưới tham chiếu

- **Lưới mô tả 2011–2024.** Trên 869 quan sát, STING nối 56 ô dày thành 3 cụm. Cụm lớn có 677 quan sát và 171 quan sát nằm ngoài vùng dày.
- **Lưới tham chiếu 2011–2023.** Nhóm giữ cố định lưới dựng từ 808 quan sát để gán năm 2024. Bảng 3.1 cho biết mỗi cụm gồm bao nhiêu ô liên thông và có trung vị điểm gốc ra sao. Mã cụm là thứ tự duyệt các thành phần liên thông."""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.1a] Dựng lưới mô tả toàn kỳ và lưới tham chiếu
# 1. Dựng lưới toàn kỳ và kiểm tra sự khác nhau giữa nhãn −1 và cờ |z| > 3.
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

# 2. Dùng biên và bước lưới toàn kỳ để định vị ô của Lạng Sơn năm 2024.
step_grid = (grid_model.bounds_max_ - grid_model.bounds_min_) / grid_width
rel_pos = (z_example - grid_model.bounds_min_) / step_grid
example_cell = tuple(np.clip(np.floor(rel_pos).astype(int), 0, grid_width - 1).tolist())
example_label = grid_model.label_of_.get(example_cell, -1)
print(f"Trên lưới mô tả 2011–2024, Lạng Sơn 2024 vào ô {example_cell} có {cell_stats[example_cell].count} quan sát và nhãn {example_label}.")

# 3. Ước lượng bộ chuẩn hóa và lưới tham chiếu trên 808 quan sát từ 2011 đến 2023.
#    Đối chiếu nhãn gán với CSV và mô hình đã lưu.
params = cfg["sting"]
train = panel[panel.year <= 2023].dropna(subset=feats)
scaler = StandardScaler().fit(train[feats])
train_scaled = scaler.transform(train[feats])
sting = STING(n_levels=params["n_levels"], factor=params["factor"], min_count=params["min_count"]).fit(train_scaled)
train_labels = sting.cluster(level=params["cluster_level"], connectivity=params["connectivity"])

reference_cells = Counter(sting.label_of_.values())
reference_order = [*sorted(reference_cells), -1]
reference_cells[-1] = len(sting.cells_[sting.cluster_level_]) - len(sting.label_of_)
reference_groups = train.assign(label=train_labels).groupby("label")
reference_medians = reference_groups[feats].median()
reference_sizes = reference_groups.size()
reference_summary = pd.DataFrame([
    {
        "Nhóm STING": f"Cụm {label}" if label >= 0 else "Ngoài vùng dày (−1)",
        "Ô có điểm": reference_cells[label],
        "Số quan sát": int(reference_sizes.get(label, 0)),
        "Trung vị 4.2": reference_medians[feats[0]].get(label, np.nan),
        "Trung vị 6.1": reference_medians[feats[1]].get(label, np.nan),
    }
    for label in reference_order
])
show_md("**Bảng 3.1.** Số ô, số quan sát và trung vị điểm gốc theo nhóm trên lưới tham chiếu 2011–2023.")
show_md(reference_summary.to_markdown(index=False, floatfmt=".4f"))
show_md("STING giữ ô có ít nhất 5 điểm và nối các ô dày chung cạnh. "
        "Dòng nhãn −1 đếm các ô thưa có điểm trên lưới lịch sử.")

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

    md(nbf.v4.new_markdown_cell(r"""#### Truy vấn theo ô lưới

Trong ví dụ bên dưới, hai hàm truy vấn tổng hợp điểm từ các ô nằm trọn trong vùng hỏi. Đếm trực tiếp từng điểm còn tính những điểm trong vùng hỏi nằm ở các ô cắt qua biên. Hai hàm khớp trên hộp đang minh họa. Ca ô hiếm ở Bảng 1.1 cho thấy tỉa xác suất có thể bỏ sót ở hộp khác."""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.1b] Kiểm tra cây lưới, truy vấn vùng và nhãn nhiễu
# 1. Hiển thị ba tầng để thấy cách mỗi ô cha được chia thành các ô con.
fig_h = hierarchy_levels_figure(Xz)
show_md("**Hình 3.1.** Cấu trúc cây phân cấp 3 tầng STING (`1×1 → 4×4 → 16×16`) trên `869` quan sát PAPI.")
plt.show()

# 2. Đối chiếu số điểm và trung bình do hai hàm truy vấn trả về trên một hộp.
#    Đếm trực tiếp theo điểm còn tính cả các quan sát thuộc ô giao biên.
q_box = [(0.0, 2.5), (0.0, 2.5)]
res_full = grid_model.query_rect(q_box, level=grid_model.cluster_level_)
res_td = grid_model.query_top_down(q_box, confidence=0.95, level=grid_model.cluster_level_)
assert res_td["count"] == res_full["count"]
np.testing.assert_allclose(res_td["mean"], res_full["mean"])
exact_q = int(((Xz >= [0.0, 0.0]) & (Xz <= [2.5, 2.5])).all(axis=1).sum())
print(f"Truy vấn từ trên xuống tổng hợp {res_td['count']} điểm trong các ô nằm trọn vùng [0; 2,5]².")
print(f"Đếm trực tiếp từng điểm trong vùng: {exact_q} điểm.")
print(f"Có {exact_q - res_full['count']} điểm trong vùng hỏi nằm ở các ô cắt biên.")

# 3. Minh họa riêng nhãn −1 trên lưới và cờ cực trị theo từng trục.
fig_n = noise_and_trap_figure(Xz, grid_model, lab, title_prefix="PAPI 2011–2024")
show_md("**Hình 3.2.** Nhãn `−1` và cờ `|z| > 3` trên 869 quan sát toàn kỳ (trái), dựng lại lưới sau khi bỏ 9 điểm có cờ (giữa) và nối cả ô chạm góc trên đủ 869 điểm (phải).")
plt.show()"""))

    md(nbf.v4.new_markdown_cell(r"""### 3.2 So sánh kết quả phân cụm

K-Means và DBSCAN dùng để đối chiếu cấu trúc cụm. Bảng 3.2 so Silhouette trên cùng 680 quan sát được cả STING và DBSCAN gán vào cụm. Silhouette cao hơn cho thấy các điểm trong cụm gần nhau và tách khỏi cụm khác rõ hơn theo thước đo này. Hình 3.4 đặt cạnh nhau vùng ô dày của STING và ranh giới của K-Means trên toàn bộ 869 quan sát.

#### 3.2.1 Đối chiếu K-Means và DBSCAN trên cùng tập điểm"""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.2a] Đối chiếu STING, K-Means và DBSCAN
# 1. Chọn k có Silhouette cao nhất trong các giá trị thử từ 2 đến 5.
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

# 2. Tính Silhouette trên cùng tập điểm được cả STING và DBSCAN gán vào cụm.
#    Số cụm và số điểm nhiễu vẫn mô tả toàn bộ 869 quan sát.
db_all = DBSCAN(**DBSCAN_OPTIONS).fit(Xz)
assign_869 = {"STING": lab, f"K-means k={best_k}": km_all.labels_, "DBSCAN": db_all.labels_, "K-means k=3": models_km[3].labels_}
common_680 = (lab >= 0) & (db_all.labels_ >= 0)
print(f"Silhouette trên cùng {common_680.sum()}/{len(lab)} điểm (toàn kỳ 869):")
rows_cmp = []
for mname, lbls in assign_869.items():
    sil_c = silhouette_score(Xz[common_680], lbls[common_680])
    print(f"  {mname} | silhouette cùng tập = {sil_c:.4f}")
    rows_cmp.append((mname, len(set(lbls[lbls >= 0])), int((lbls == -1).sum()), clustered_silhouette(Xz, lbls), sil_c))
show_md("**Bảng 3.2.** Đối chiếu phân cụm STING, K-Means và DBSCAN trên toàn kỳ (`869`) và tập giao không nhiễu (`680`).")
display(pd.DataFrame(rows_cmp, columns=["Phương pháp (869)", "Số cụm", "Điểm nhiễu", "Silhouette riêng", "Silhouette trên 680 điểm"]).round(4))

biggest_cid = max(cells_per_cluster, key=points_per_cluster.get)
for k_val in (2, 3):
    ct = pd.crosstab(lab, models_km[k_val].labels_)
    sizes = sorted(ct.loc[biggest_cid].tolist(), reverse=True)
    print(f"K-means k={k_val} chia {points_per_cluster[biggest_cid]} điểm Cụm lớn STING thành {' + '.join(map(str, sizes))}.")

# 3. Minh họa quá trình chọn k và đối chiếu hình dạng cụm của STING với K-Means.
fig_elb = kmeans_elbow_figure(Xz)
show_md("**Hình 3.3.** Tổng bình phương khoảng cách trong cụm (WCSS) với `k = 1..6` và Silhouette với `k = 2..5` trên 869 quan sát PAPI đã chuẩn hóa.")
plt.show()
fig_cmp_mid = comparison_figure(Xz, grid_model, lab, km_all)
show_md("**Hình 3.4.** Đối chiếu vùng ô dày của STING với phân hoạch K-Means (`k = 2`) trên 869 quan sát PAPI đã chuẩn hóa.")
plt.show()"""))

    md(nbf.v4.new_markdown_cell(r"""#### 3.2.2 Ảnh hưởng của chuẩn hóa lên chỉ số ô

Khi dựng lại lưới đều trên cùng 869 điểm, phép z-score theo từng trục giữ nguyên vị trí tương đối của điểm giữa hai biên. Phép thử cho kết quả **869/869** chỉ số ô và nhãn STING trùng nhau."""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.2b] Đối chiếu phân cụm trước và sau chuẩn hóa
# 1. Đối chiếu chỉ số ô và nhãn khi dựng lưới đều trên cùng mẫu PAPI ở hai thang đo.
raw_grid, raw_labels = fit_grid(Xraw)
idx_raw = raw_grid.point_cell_index(grid_model.cluster_level_)
idx_z = grid_model.point_cell_index(grid_model.cluster_level_)
print(f"STING: {int((idx_raw == idx_z).all(axis=1).sum())}/{len(lab)} điểm cùng chỉ số ô, {int((raw_labels == lab).sum())}/{len(lab)} nhãn trùng.")

# 2. Ghép lại tên hai cụm K-Means trước khi đếm quan sát đổi nhóm.
km2_raw = KMeans(n_clusters=2, **KMEANS_OPTIONS).fit_predict(Xraw)
km2_z = models_km[2].labels_
same_ids = int((km2_raw == km2_z).sum())
km2_disp = km2_z if same_ids >= len(km2_z) - same_ids else 1 - km2_z
km_changed = km2_raw != km2_disp
print(f"K-means k=2: {int(km_changed.sum())}/{len(km2_z)} điểm đổi nhóm sau ghép tên cụm. ARI = {adjusted_rand_score(km2_raw, km2_z):.4f}.")

# Quy đổi bán kính DBSCAN trên thang gốc bằng diện tích lân cận tương đương.
eps_raw = raw_dbscan_radius(full_scaler.scale_)
db_raw = DBSCAN(eps=eps_raw, min_samples=DBSCAN_OPTIONS["min_samples"]).fit_predict(Xraw)
db_changed = (db_raw == -1) != (db_all.labels_ == -1)
print(
    f"DBSCAN: ε gốc = {eps_raw:.4f}, {len(set(db_raw[db_raw >= 0]))} cụm, {(db_raw == -1).sum()} nhiễu → "
    f"sau chuẩn hóa {len(set(db_all.labels_[db_all.labels_ >= 0]))} cụm, {(db_all.labels_ == -1).sum()} nhiễu, "
    f"{int(db_changed.sum())}/{len(db_raw)} điểm đổi trạng thái nhiễu "
    f"({int(((db_raw >= 0) & (db_all.labels_ == -1)).sum())} sang nhiễu, {int(((db_raw == -1) & (db_all.labels_ >= 0)).sum())} vào cụm)."
)

# 3. Dùng cùng tọa độ hiển thị để đối chiếu những điểm đổi cụm hoặc trạng thái nhiễu.
fig_scale = scaling_comparison_figure(Xz, grid_model, (
    ("STING", raw_labels, lab, raw_labels != lab),
    ("K-means k = 2", km2_raw, km2_disp, km_changed),
    ("DBSCAN", db_raw, db_all.labels_, db_changed),
))
show_md("**Hình 3.5.** Phân cụm trên điểm gốc (hàng trên) và sau z-score (hàng dưới) với 869 quan sát. Hai hàng dùng cùng tọa độ z-score để hiển thị.")
plt.show()""", metadata={"tags": ["papi-zscore-comparison"]}))

    md(nbf.v4.new_markdown_cell(r"""#### 3.2.3 Thay ngưỡng và cách chia lưới

Hình 3.6 đổi số điểm tối thiểu mỗi ô và độ phân giải trên cùng 869 quan sát toàn kỳ. Kết quả thử nối cả ô chạm góc và thêm bộ lọc ô được in riêng trong ô mã. Bảng 3.3 trình bày phần đối chiếu thuật toán trên 808 quan sát lịch sử."""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.2c] Kiểm tra độ nhạy theo cấu hình lưới STING
# 1. Thay lần lượt ngưỡng mật độ, độ phân giải, quy tắc kề và bộ lọc ô.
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

# 2. Vẽ các cấu hình cạnh nhau để đối chiếu hình học cụm.
fig_sens = sensitivity_grid_figure(Xz)
show_md("**Hình 3.6.** Độ nhạy của STING theo ngưỡng ô dày và độ phân giải trên 869 quan sát toàn kỳ. Bốn khung đều dùng kề cạnh.")
plt.show()

# 3. Đọc riêng chỉ số đã lưu trên 808 quan sát huấn luyện giai đoạn 2011–2023.
metrics_csv = pd.read_csv(ROOT / "results/metrics.csv")
show_md("**Bảng 3.3.** Bảng tổng hợp chỉ số phân cụm đối chứng trên 808 điểm huấn luyện (`2011–2023`).")
show_md(metrics_csv[metrics_csv.scope == "pooled 2011-2023"].to_markdown(index=False))"""))

    md(nbf.v4.new_markdown_cell(r"""### 3.3 Đánh giá sau phân cụm: chỉ số trong và chỉ số ngoài

Chỉ số **trong** chỉ dùng tọa độ điểm và nhãn cụm. Chỉ số **ngoài** cần một phân hoạch tham chiếu để đối chiếu. Trong đồ án, phân hoạch tham chiếu là nhãn của lưới STING đóng băng. ARI và NMI của K-Means và DBSCAN do đó đo mức khớp với phân hoạch STING, không đo độ đúng của phương pháp.

**Silhouette.** Với điểm $i$ đã vào cụm, $a(i)$ là khoảng cách trung bình từ $i$ đến các điểm cùng cụm. $b(i)$ là khoảng cách trung bình nhỏ nhất từ $i$ đến các điểm của một cụm khác.

$$s(i)=\frac{b(i)-a(i)}{\max\{a(i),b(i)\}}.$$

Giá trị gần 1 cho điểm nằm gọn trong cụm, gần 0 cho điểm ở ranh giới, âm cho điểm gần cụm khác hơn cụm của mình. Điểm ngoài vùng dày nhận nhãn `−1` và không thuộc cụm nào nên không tham gia các chỉ số trong.

**WCSS, Davies–Bouldin và Calinski–Harabasz.** Ba chỉ số trong này cũng chỉ tính trên các điểm đã vào cụm và đều dựa trên tâm cụm. Ký hiệu $x_i$ là điểm thứ $i$, $\mu_c$ là tâm của cụm $c$, $n_c$ là số điểm của cụm $c$, $S_c$ là khoảng cách trung bình từ các điểm của cụm $c$ tới $\mu_c$ và $M_{cd}=\|\mu_c-\mu_d\|$ là khoảng cách giữa hai tâm. Trong các công thức, $c(i)$ là cụm chứa điểm $x_i$, $k$ là số cụm và $n$ là số điểm đã vào cụm.

$$WCSS=W=\sum_{i}\|x_i-\mu_{c(i)}\|^2,\qquad DB=\frac{1}{k}\sum_{c}\max_{d\neq c}\frac{S_c+S_d}{M_{cd}},\qquad CH=\frac{B/(k-1)}{W/(n-k)}.$$

WCSS đo độ gọn của các cụm nhưng luôn giảm khi số cụm tăng, nên chỉ so được giữa các phân hoạch có cùng số cụm. Davies–Bouldin lấy trung bình của tỷ lệ xấu nhất ở mỗi cụm, nên càng nhỏ càng tốt. Với $CH$, $B=\sum_c n_c\|\mu_c-\bar{x}\|^2$ là tổng có trọng số của bình phương khoảng cách từ tâm mỗi cụm tới vị trí trung bình chung $\bar{x}$; chỉ số này càng lớn càng tốt. Ở $k$ cố định thì $B+W$ không đổi, nên K-Means, vốn tối ưu $W$, có lợi thế về $CH$.

**Chỉ số ngoài: Rand index và ARI.** Mỗi cặp điểm rơi vào một trong ba trường hợp: cùng nhóm và cùng cụm, khác nhóm và khác cụm, hoặc hai phân hoạch không đồng ý về cặp đó.

$$RI=\frac{\text{số cặp đồng ý}}{\text{tổng số cặp}},\qquad ARI=\frac{RI-E[RI]}{RI_{\max}-E[RI]},\qquad RI_{\max}=1.$$

$E[RI]$ là RI kỳ vọng khi các nhãn cụm được xếp ngẫu nhiên nhưng vẫn giữ nguyên kích thước của các nhóm và của các cụm. RI thô thường cao kể cả khi hai phân hoạch khớp yếu, vì với nhiều nhóm, số cặp khác nhóm và khác cụm chiếm đa số. ARI bằng 0 nghĩa là mức khớp ngang với xếp ngẫu nhiên, và ARI có thể âm.

**NMI** đo lượng thông tin chung giữa hai cách gán nhãn, quy về khoảng từ 0 đến 1.

Khác với các chỉ số trong, phép đếm cặp cùng ARI và NMI dùng nhãn của mọi điểm, kể cả nhãn `−1`: điểm ngoài vùng dày của STING được xem là một nhóm riêng và nhiễu của DBSCAN được xem là một cụm riêng, nên hai điểm cùng nhãn `−1` được tính là cùng nhóm và cùng cụm.

Các bảng trong mục này dùng cùng mẫu với Bảng 3.3, trừ Bảng 3.5, Bảng 3.8 và dòng cuối của Bảng 3.6 lấy từ các ví dụ nhỏ."""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.3a] Tính chỉ số trong và chỉ số ngoài của STING và các phương pháp đối chứng
# 1. Dựng lại các phân hoạch trên cùng 808 điểm của lưới tham chiếu ở Phần 3.1a.
reference_labels = train_labels
partitions = {"STING (đóng băng)": reference_labels}
for k_val in K_CANDIDATES:
    partitions[f"K-Means k={k_val}"] = KMeans(n_clusters=k_val, **KMEANS_OPTIONS).fit_predict(train_scaled)
partitions[f"DBSCAN eps={DBSCAN_OPTIONS['eps']}"] = DBSCAN(**DBSCAN_OPTIONS).fit_predict(train_scaled)
saved_evaluation = pd.read_csv(ROOT / "results/cluster_evaluation_metrics.csv").set_index("method")

# 2. Tính các chỉ số, đối chiếu với scikit-learn và với bảng đã lưu.
#    Bốn chỉ số trong chỉ tính trên các điểm đã vào cụm.
def centroid_arrays(points, ids):
    centroids = np.array([points[ids == c].mean(axis=0) for c in sorted(set(ids.tolist()))])
    spread = np.linalg.norm(points - centroids[ids], axis=1)  # khoảng cách từ mỗi điểm tới tâm cụm của nó
    return centroids, spread

evaluation_rows = []
for name, labels in partitions.items():
    in_cluster = labels >= 0
    ari_value = adjusted_rand_index(reference_labels, labels)
    nmi_value = normalized_mutual_info_score(reference_labels, labels)
    sil_value = silhouette_score(train_scaled[in_cluster], labels[in_cluster])
    db_value = davies_bouldin_score(train_scaled[in_cluster], labels[in_cluster])
    ch_value = calinski_harabasz_score(train_scaled[in_cluster], labels[in_cluster])
    wcss_value = float((centroid_arrays(train_scaled[in_cluster], labels[in_cluster])[1] ** 2).sum())
    assert abs(ari_value - adjusted_rand_score(reference_labels, labels)) < 1e-9
    saved = saved_evaluation.loc[name]
    assert abs(ari_value - saved["ari_vs_sting"]) < 1e-9 and abs(nmi_value - saved["nmi_vs_sting"]) < 1e-9
    assert abs(sil_value - saved["silhouette"]) < 1e-9
    assert abs(db_value - saved["davies_bouldin"]) < 1e-9 and abs(ch_value - saved["calinski_harabasz"]) < 1e-9
    assert abs(wcss_value - saved["wcss"]) < 1e-9
    evaluation_rows.append((name, len(set(labels[in_cluster])), int((~in_cluster).sum()), wcss_value, sil_value, db_value, ch_value, ari_value, nmi_value))
show_md("**Bảng 3.4.** Chỉ số trong và chỉ số ngoài trên 808 quan sát huấn luyện (`2011–2023`). Bốn chỉ số trong tính trên các điểm đã vào cụm; WCSS bằng tổng bình phương khoảng cách tới tâm cụm nên giảm khi số cụm tăng. Davies–Bouldin càng nhỏ càng tốt; Silhouette và Calinski–Harabasz càng lớn càng tốt. ARI và NMI đo mức khớp với phân hoạch của lưới STING đóng băng: giá trị lớn hơn nghĩa là khớp hơn với phân hoạch tham chiếu, không đo độ đúng của phương pháp.")
show_md(pd.DataFrame(evaluation_rows, columns=[
    "Phương pháp", "Số cụm", "Ngoài vùng dày", "WCSS", "Silhouette", "Davies–Bouldin", "Calinski–Harabasz", "ARI so với STING", "NMI so với STING",
]).to_markdown(index=False, floatfmt=["", ".0f", ".0f", ".1f", ".3f", ".3f", ".1f", ".3f", ".3f"]))
sting_saved = saved_evaluation.loc["STING (đóng băng)"]
km_saved = saved_evaluation.loc["K-Means k=2"]
print(
    f"K-Means k=2 có Silhouette {km_saved['silhouette']:.3f}, cao hơn STING ({sting_saved['silhouette']:.3f}), "
    f"nhưng chỉ khớp với phân hoạch STING ở ARI {km_saved['ari_vs_sting']:.3f} và NMI {km_saved['nmi_vs_sting']:.3f}."
)

# 3. Tính tay Davies–Bouldin và Calinski–Harabasz theo định nghĩa, rồi so với thư viện.
for name in ("STING (đóng băng)", "K-Means k=2"):
    clustered = partitions[name] >= 0
    ids = partitions[name][clustered]
    centroids, spread = centroid_arrays(train_scaled[clustered], ids)
    k_value = len(centroids)
    within = float((spread ** 2).sum())
    overall = train_scaled[clustered].mean(axis=0)
    between = float(sum((ids == c).sum() * ((centroids[i] - overall) ** 2).sum() for i, c in enumerate(range(k_value))))
    ch_again = (between / (k_value - 1)) / (within / (len(ids) - k_value))
    per_cluster = [float(spread[ids == c].mean()) for c in range(k_value)]
    gap = np.linalg.norm(centroids[:, None, :] - centroids[None, :, :], axis=2)
    db_again = float(np.mean([max((per_cluster[c] + per_cluster[d]) / gap[c, d] for d in range(k_value) if d != c) for c in range(k_value)]))
    saved_row = saved_evaluation.loc[name]
    assert abs(ch_again - saved_row["calinski_harabasz"]) < 1e-9 and abs(db_again - saved_row["davies_bouldin"]) < 1e-9
    print(
        f"{name}: độ tỏa giữa các cụm B = {between:.1f}, độ tỏa trong cụm W = {within:.1f}, "
        f"độ tỏa từng cụm {np.round(per_cluster, 3).tolist()}, khoảng cách giữa các tâm {np.round(gap[np.triu_indices(k_value, 1)], 3).tolist()}."
    )"""))

    md(nbf.v4.new_markdown_cell(r"""#### Đọc bảng chỉ số

Silhouette của STING là trung bình trên 650 điểm đã vào cụm. Hai cụm nhỏ chỉ có 5 và 16 điểm nên ít ảnh hưởng tới trung bình; Bảng 3.7 tách riêng từng cụm.

Ba chỉ số trong còn lại, tức WCSS, Davies–Bouldin và Calinski–Harabasz, không xếp các phương pháp theo cùng một thứ tự. Davies–Bouldin của STING là 0,472, thấp nhất trong sáu phân hoạch. Tâm của cụm lớn cách tâm hai cụm nhỏ 2,25 và 2,63 đơn vị z-score, khoảng gấp đôi tổng độ tỏa $S_c+S_d$ của cặp cụm tương ứng, nên tỷ lệ xấu nhất của mỗi cụm đều chỉ quanh 0,47. Calinski–Harabasz của STING lại chỉ có 62,0 so với 812,3 của K-Means `k = 2`. Độ tỏa giữa các cụm của STING là 131,7, nhỏ hơn 811,2 của K-Means, vì hai cụm nhỏ quá ít điểm để kéo vị trí trung bình chung ra khỏi tâm của cụm lớn. K-Means tối ưu chính độ tỏa trong cụm `W` nên có lợi thế về chỉ số này.

Về chỉ số ngoài, NMI của các phân hoạch K-Means nằm trong khoảng 0,114 đến 0,150, thấp hơn 0,457 của DBSCAN. Đây là kết quả đối chiếu trên dữ liệu của đồ án, không phải xếp hạng các phương pháp."""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.3b] Tính Rand index và ARI bằng cách đếm từng cặp điểm
# 1. Lấy bảy điểm từ ví dụ lưới 3×3 ở Phần 1.1: ba điểm nhóm trái và bốn điểm nhóm phải.
#    Trong ba điểm nhóm trái có một điểm ở ô thưa nên nhận nhãn −1.
subset = np.array([0, 4, 7, 8, 12, 13, 14])
true_toy = np.where(points_3x3[subset, 0] <= 1, "Nhóm trái", "Nhóm phải")
cluster_toy = labels_3x3[subset]
np.testing.assert_array_equal(cluster_toy == -1, [False, False, True, False, False, False, False])
pairs = pair_table(true_toy, cluster_toy)
counts = pair_agreement(true_toy, cluster_toy)
assert counts == {"pairs": 21, "together": 7, "apart": 12, "disagree": 2}
show_md("**Bảng 3.5.** Đếm 21 cặp điểm của bảy điểm lấy từ ví dụ lưới `3×3` (Phần 1.1). Điểm 1, 2, 3 thuộc nhóm trái, bốn điểm còn lại thuộc nhóm phải. Điểm 3 nằm ở ô thưa nên nhận nhãn `−1`; khi đếm cặp, nhãn `−1` được tính như một cụm riêng.")
show_md(pd.DataFrame({
    "Cặp": [f"{first + 1}–{second + 1}" for first, second in zip(pairs["first"], pairs["second"], strict=True)],
    "Cùng nhóm?": np.where(pairs["same_class"], "Có", "Không"),
    "Cùng cụm?": np.where(pairs["same_cluster"], "Có", "Không"),
    "Hai bên đồng ý?": np.where(pairs["agree"], "Có", "Không"),
}).to_markdown(index=False))

# 2. RI là tỷ lệ cặp đồng ý. ARI trừ đi RI kỳ vọng, với RI tối đa bằng 1.
ri_toy = rand_index(true_toy, cluster_toy)
expected_toy = expected_rand_index(true_toy, cluster_toy)
ari_toy = adjusted_rand_index(true_toy, cluster_toy)
print(
    f"Bảy điểm: {counts['together']} cặp cùng nhóm cùng cụm, {counts['apart']} cặp khác nhóm khác cụm, "
    f"{counts['disagree']} cặp không đồng ý. RI = ({counts['together']} + {counts['apart']})/{counts['pairs']} = {ri_toy:.3f}, "
    f"RI kỳ vọng = {expected_toy:.3f}, ARI = {ari_toy:.3f}."
)

# 3. Đếm cặp trên dữ liệu lớn: 808 điểm và 240 điểm Gaussian ở Phần 1.2.
pair_rows = []
for name, labels, truth in (
    ("K-Means k=2", partitions["K-Means k=2"], reference_labels),
    ("K-Means k=5", partitions["K-Means k=5"], reference_labels),
    ("DBSCAN eps=0.2", partitions["DBSCAN eps=0.2"], reference_labels),
    ("STING trên 240 điểm Gaussian", lab_syn, y_syn_true),
):
    counts = pair_agreement(truth, labels)
    ri_value = rand_index(truth, labels)
    expected_value = expected_rand_index(truth, labels)
    ari_value = adjusted_rand_index(truth, labels)
    assert counts["together"] + counts["apart"] + counts["disagree"] == counts["pairs"]
    assert abs(ari_value - adjusted_rand_score(truth, labels)) < 1e-9
    pair_rows.append((name, counts["together"], counts["apart"], counts["disagree"], ri_value, expected_value, ari_value))
assert counts["pairs"] == 28_680 and pair_rows[0][1] + pair_rows[0][2] + pair_rows[0][3] == 326_028
pair_frame = pd.DataFrame(pair_rows, columns=[
    "Phân hoạch được so", "Cùng nhóm, cùng cụm", "Khác nhóm, khác cụm", "Không đồng ý", "RI", "RI kỳ vọng", "ARI",
])
for column in ("Cùng nhóm, cùng cụm", "Khác nhóm, khác cụm", "Không đồng ý"):
    pair_frame[column] = pair_frame[column].map(lambda value: f"{value:,}".replace(",", "."))
for column in ("RI", "RI kỳ vọng", "ARI"):
    pair_frame[column] = pair_frame[column].map(lambda value: f"{value:.3f}")
show_md("**Bảng 3.6.** Đếm cặp: ba phân hoạch đối chứng so với phân hoạch STING trên 808 điểm, và phân hoạch STING so với nhãn sinh mẫu trên 240 điểm Gaussian. Có 326.028 cặp trên 808 điểm và 28.680 cặp trên 240 điểm. Nhãn `−1` được giữ nguyên khi đếm cặp: các điểm cùng ngoài vùng dày của STING tính là cùng nhóm, và nhiễu của DBSCAN tính là cùng cụm.")
show_md(pair_frame.to_markdown(index=False, disable_numparse=True, colalign=["left"] + ["right"] * 6))

# 4. Vì sao DBSCAN khớp với STING hơn K-Means: đếm từng cặp nhãn (STING, DBSCAN) rồi so với bảng đã lưu.
dbscan_labels = partitions["DBSCAN eps=0.2"]
offset = int(dbscan_labels.max()) + 2  # khóa = nhãn STING × offset + nhãn DBSCAN + 1
keys, counts = np.unique(reference_labels * offset + dbscan_labels + 1, return_counts=True)
computed = pd.DataFrame({"sting_label": keys // offset, "label": keys % offset - 1, "n": counts})
saved_crosstab = pd.read_csv(ROOT / "results/cluster_label_crosstab.csv")
saved_dbscan = saved_crosstab.loc[
    saved_crosstab["method"].eq("DBSCAN eps=0.2"), ["sting_label", "label", "n"]
].reset_index(drop=True)
pd.testing.assert_frame_equal(computed, saved_dbscan)
shared_noise = int(computed.loc[computed["sting_label"].eq(-1) & computed["label"].eq(-1), "n"].iat[0])
big_cluster = int(np.argmax(np.bincount(reference_labels[reference_labels >= 0])))  # nhãn của cụm lớn nhất của STING
dbscan_big = int(np.argmax(np.bincount(dbscan_labels[dbscan_labels >= 0])))  # nhãn của cụm lớn nhất của DBSCAN
big_kept = int(computed.loc[computed["sting_label"].eq(big_cluster) & computed["label"].eq(dbscan_big), "n"].iat[0])
print(
    f"{shared_noise} trong {int((reference_labels < 0).sum())} điểm ngoài vùng dày của STING cũng là nhiễu của DBSCAN. "
    f"{big_kept} trong {int((reference_labels == big_cluster).sum())} điểm của cụm lớn nhất của STING nằm chung một cụm của DBSCAN."
)"""))

    md(nbf.v4.new_markdown_cell(r"""#### Đọc bảng đếm cặp

Với K-Means `k = 5`, 98.548 trong 326.028 cặp được tính là đồng ý chỉ vì hai điểm khác nhóm và khác cụm. RI của phép so này là 0,457, trong khi RI kỳ vọng đã là 0,416. ARI sau hiệu chỉnh còn 0,070, tức hai phân hoạch khớp nhau gần như ngang với mức xếp ngẫu nhiên.

ARI của DBSCAN với STING là 0,647, cao hơn ARI của các phân hoạch K-Means (0,070 đến 0,166). Trong 158 điểm ngoài vùng dày của STING có 96 điểm cũng là nhiễu của DBSCAN; vì nhãn `−1` được đếm như một nhóm khi đếm cặp, riêng 96 điểm này góp 4.560 cặp cùng nhóm, cùng cụm. Ngoài ra, 610 trong 629 điểm của cụm lớn nhất của STING nằm chung một cụm của DBSCAN. K-Means không có nhãn nhiễu và gán mọi điểm vào một cụm nào đó, nên không giữ riêng được các điểm ngoài vùng dày này."""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.3c] Xem Silhouette của từng cụm và tính tay a(i), b(i)
# 1. Tính s(i) của từng điểm đã vào cụm rồi vẽ theo từng cụm.
sting_values, sting_clusters = clustered_silhouette_samples(train_scaled, reference_labels)
km_values, km_clusters = clustered_silhouette_samples(train_scaled, partitions["K-Means k=2"])
fig_silhouette = silhouette_figure(
    [("STING", sting_values, sting_clusters), ("K-Means k=2", km_values, km_clusters)],
    xlabel="Hệ số silhouette s(i) của từng điểm",
)
show_md("**Hình 3.7.** Silhouette từng cụm của STING và K-Means `k = 2` trên 808 quan sát huấn luyện. Mỗi cụm chiếm một dải thanh có độ dày tỷ lệ với số điểm, trong cụm thanh xếp từ thấp đến cao. Vạch liền là s(i) trung bình của cụm, vạch đứt là trung bình của toàn bộ điểm đã vào cụm. Điểm ngoài vùng dày không tham gia.")
plt.show()

# 2. Tổng hợp theo từng cụm và đối chiếu với bảng đã lưu.
saved_silhouette = pd.read_csv(ROOT / "results/cluster_silhouette_by_cluster.csv")
silhouette_tables = []
for name, labels in (("STING (đóng băng)", reference_labels), ("K-Means k=2", partitions["K-Means k=2"])):
    table = silhouette_by_cluster(train_scaled, labels)
    np.testing.assert_allclose(
        table["mean"].to_numpy(), saved_silhouette.loc[saved_silhouette["method"].eq(name), "mean"].to_numpy(), atol=1e-9,
    )
    table.insert(0, "Phương pháp", name)
    silhouette_tables.append(table)
show_md("**Bảng 3.7.** Silhouette theo từng cụm: số điểm, s(i) trung bình, nhỏ nhất, lớn nhất và số điểm có s(i) âm.")
show_md(pd.concat(silhouette_tables, ignore_index=True).rename(columns={
    "cluster": "Cụm", "n": "Số điểm", "mean": "s(i) trung bình", "min": "Nhỏ nhất", "max": "Lớn nhất",
    "n_negative": "Số điểm s(i) < 0",
}).to_markdown(index=False, floatfmt=".3f"))

# 3. Tính a(i), b(i), s(i) theo định nghĩa cho điểm có s(i) thấp nhất.
in_cluster = reference_labels >= 0
clustered_points = train_scaled[in_cluster]
worst = int(np.argmin(sting_values))
own_cluster = sting_clusters[worst]
a_value, b_value, s_value = silhouette_terms(clustered_points, sting_clusters, worst)
assert abs(s_value - sting_values[worst]) < 1e-12
nearest_cluster = min(
    (cluster for cluster in set(sting_clusters.tolist()) if cluster != own_cluster),
    key=lambda cluster: float(np.linalg.norm(
        clustered_points[sting_clusters == cluster] - clustered_points[worst], axis=1,
    ).mean()),
)
worst_row = train.loc[in_cluster].iloc[worst]
print(
    f"Điểm có s(i) thấp nhất: {worst_row['province_vi']} năm {int(worst_row['year'])}, Cụm {int(own_cluster)}. "
    f"a(i) = {a_value:.3f}, b(i) = {b_value:.3f} tính tới Cụm {int(nearest_cluster)}, s(i) = {s_value:.3f}."
)"""))

    md(nbf.v4.new_markdown_cell(r"""#### Đọc hình và bảng Silhouette

Một cách đọc thường dùng cho Silhouette của một cụm: trung bình cao nghĩa là các điểm nằm gọn trong cụm và ở xa cụm gần nhất; quanh 0,5 nghĩa là cụm lỏng hoặc chồng lấn một phần với cụm láng giềng; lớn hơn 0 nhưng sát 0 nghĩa là cụm không tách biệt được; âm nghĩa là phần lớn điểm của cụm gần một cụm khác hơn. Với cả phân hoạch, giá trị quanh 0,5 cho cấu trúc tương đối nhưng còn chồng lấn, và giá trị sát 0 cho các cụm chồng lấn hoặc nhiều điểm nằm trên ranh giới.

Theo cách đọc đó, hai cụm nhỏ của STING với 0,797 và 0,589 là những cụm gọn và tách rõ. Cụm lớn 629 điểm với 0,352 là cụm lỏng và chồng lấn với cụm láng giềng: nó chứa 106 điểm có s(i) âm, tức gần một cụm khác hơn cụm của mình. Silhouette tổng 0,361 phản ánh chủ yếu cụm lớn này vì cụm đó chiếm 629 trong 650 điểm đã vào cụm. K-Means `k = 2` có 14 điểm với s(i) âm và không cụm nào có trung bình dưới 0,347.

Trung bình cao hơn của K-Means cho thấy hai cụm của nó tách nhau rõ hơn theo khoảng cách. Kết quả này không thay thế mục đích của STING trong đồ án là xác định vùng dày và chỉ ra các điểm ở ô thưa hay ô rỗng."""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.3d] Kiểm tra cách tính Silhouette và ARI trên hai ví dụ nhỏ
# 1. Bảy điểm trên trục số thuộc ba cụm. Số điểm ít nên a(i), b(i) kiểm tra được bằng tay.
axis_points = np.array([1, 2, 4, 8, 10, 20, 22], dtype=float).reshape(-1, 1)
axis_labels = np.array([0, 0, 0, 1, 1, 2, 2])
axis_rows = []
for position in range(len(axis_points)):
    a_small, b_small, s_small = silhouette_terms(axis_points, axis_labels, position)
    axis_rows.append((int(axis_points[position, 0]), int(axis_labels[position]), a_small, b_small, s_small))
axis_frame = pd.DataFrame(axis_rows, columns=["Giá trị", "Cụm", "a(i)", "b(i)", "s(i)"])
show_md("**Bảng 3.8.** a(i), b(i) và s(i) của bảy điểm trên trục số. Cụm 0 gồm ba điểm 1, 2, 4; Cụm 1 gồm 8, 10; Cụm 2 gồm 20, 22. Khoảng cách giữa hai điểm là hiệu hai giá trị trên trục.")
show_md(axis_frame.to_markdown(index=False, floatfmt=[".0f", ".0f", ".3f", ".3f", ".3f"]))
np.testing.assert_allclose(axis_frame["s(i)"], [3 / 4, 11 / 14, 1 / 2, 11 / 17, 17 / 23, 9 / 11, 11 / 13], rtol=0, atol=1e-12)
cluster_means = axis_frame.groupby("Cụm")["s(i)"].mean()
np.testing.assert_allclose(cluster_means, [19 / 28, 271 / 391, 119 / 143], rtol=0, atol=1e-12)
assert abs(axis_frame["s(i)"].mean() - silhouette_score(axis_points, axis_labels)) < 1e-12
lowest = axis_frame.loc[axis_frame["s(i)"].idxmin()]
print(
    f"Cụm 0 có s(i) trung bình {cluster_means[0]:.3f}, thấp nhất trong ba cụm. "
    f"Cả phân hoạch có s(i) trung bình {axis_frame['s(i)'].mean():.3f}. "
    f"Điểm thấp nhất là điểm có giá trị {int(lowest['Giá trị'])} với s(i) = {lowest['s(i)']:.3f}."
)

# 2. Sáu điểm thuộc ba nhóm A, A, A, B, B, C và ba cụm 0, 0, 1, 1, 1, 2.
small_true = np.array(["A", "A", "A", "B", "B", "C"])
small_cluster = np.array([0, 0, 1, 1, 1, 2])
small_counts = pair_agreement(small_true, small_cluster)
assert small_counts == {"pairs": 15, "together": 2, "apart": 9, "disagree": 4}
small_ri = rand_index(small_true, small_cluster)
small_expected = expected_rand_index(small_true, small_cluster)
small_ari = adjusted_rand_index(small_true, small_cluster)
np.testing.assert_allclose([small_ri, small_expected, small_ari], [11 / 15, 137 / 225, 7 / 22], rtol=0, atol=1e-12)
assert abs(small_ari - adjusted_rand_score(small_true, small_cluster)) < 1e-12
print(
    f"Sáu điểm: {small_counts['together']} cặp cùng nhóm cùng cụm, {small_counts['apart']} cặp khác nhóm khác cụm, "
    f"{small_counts['disagree']} cặp không đồng ý. RI = 11/15 = {small_ri:.3f}, RI kỳ vọng = 137/225 = {small_expected:.3f}, "
    f"ARI = 7/22 = {small_ari:.3f}."
)"""))

    md(nbf.v4.new_markdown_cell(r"""#### Đọc hai ví dụ nhỏ

Ở ví dụ bảy điểm, điểm có s(i) thấp nhất là điểm có giá trị 4, với s(i) bằng 0,500. Điểm này nằm ở rìa của Cụm {1, 2, 4}: khoảng cách tới hai điểm cùng cụm là 3 và 2 đơn vị, còn khoảng cách trung bình tới Cụm {8, 10} là 5 đơn vị. Cụm 0 có s(i) trung bình 0,679, thấp nhất trong ba cụm, và s(i) trung bình của cả phân hoạch là 0,727.

Ở ví dụ sáu điểm, RI là 0,733 nhưng ARI chỉ còn 0,318 vì RI kỳ vọng đã là 0,609. Trong bốn cặp cùng nhóm chỉ có hai cặp ở cùng cụm: điểm thứ ba thuộc nhóm A nhưng bị xếp sang Cụm 1."""))

    md(nbf.v4.new_markdown_cell(rf"""### 3.4 Hiệu năng tính toán của STING, K-Means và DBSCAN

Ở 808 điểm thật, theo bảng đo đã lưu của nhóm thì DBSCAN cần {perf['db_808']} mili giây, STING cần {perf['sting_808']} mili giây và K-Means `k = 3` cần {perf['kmeans_808']} mili giây để có nhãn. Để xem thời gian tăng thế nào theo số điểm, nhóm lấy lại mẫu từ 808 điểm z-score để có `10³`, `10⁴`, `10⁵` và `10⁶` điểm, cộng thêm nhiễu Gauss nhỏ để các điểm không trùng tọa độ. Tham số giữ như trong đồ án: STING lưới `16×16`, ngưỡng 5, kề 4 hướng; K-Means `k = 3`, `n_init = 10`; DBSCAN `ε = 0,2`, `min_samples = 5`. Mỗi phép đo lấy trung vị của 3 đến 11 lần lặp; STING và K-Means chạy ấm một lượt trước khi bấm giờ, còn DBSCAN được bấm giờ ngay từ lượt chạy đầu và chỉ lặp 3 lần ở `10⁵` điểm. Số liệu trong `results/sting_efficiency.csv` đo trên máy của nhóm và sẽ khác khi chạy trên máy khác.

Hai cách trả lời một truy vấn vùng cũng được so sánh: đọc thống kê từ các ô nằm trong vùng, hoặc quét từng điểm. Vùng hỏi được chọn trùng với vạch ô để hai cách cho cùng đáp số."""))

    cd(nbf.v4.new_code_cell("""# [Phần 3.4a] Đo thời gian chạy và thời gian trả lời truy vấn
# 1. Đo trên máy đang mở notebook với 808 điểm thật. Thời gian phụ thuộc máy.
def timed_sting():
    return STING(n_levels=params["n_levels"], factor=params["factor"], min_count=params["min_count"]).fit(train_scaled)

def timed_cluster():
    return sting.cluster(level=params["cluster_level"], connectivity=params["connectivity"])

def timed_kmeans():
    return KMeans(n_clusters=3, **KMEANS_OPTIONS).fit(train_scaled)

def timed_dbscan():
    return DBSCAN(**DBSCAN_OPTIONS).fit(train_scaled)

local_timing = {
    "STING": median_time(timed_sting)["median"] + median_time(timed_cluster)["median"],
    "K-Means k=3": median_time(timed_kmeans)["median"],
    "DBSCAN": median_time(timed_dbscan)["median"],
}
print(
    "Thời gian để có nhãn của 808 điểm trên máy đang mở notebook: "
    + ", ".join(f"{name} {1000 * seconds:.1f} ms" for name, seconds in local_timing.items())
    + "."
)
# Chạy lại cluster với cùng tham số phải giữ nguyên lưới và nhãn.
assert sting.n_clusters_ == 3 and np.array_equal(sting.predict(train_scaled), reference_labels)

# 2. Đọc bảng đo của nhóm, từ 808 điểm đến 10^6 điểm.
efficiency = pd.read_csv(ROOT / "results/sting_efficiency.csv")
totals = efficiency.loc[efficiency["step"].str.startswith("Tổng")]
timing_table = (totals.pivot(index="n", columns="algorithm", values="seconds_median") * 1000)[["STING", "K-Means k=3", "DBSCAN"]]
timing_table.index = timing_table.index.astype(int)
show_md("**Bảng 3.9.** Thời gian để có nhãn của mọi điểm theo số điểm (mili giây, trung vị các lần lặp). Với STING là thời gian dựng lưới cộng tạo cụm, với K-Means và DBSCAN là thời gian học. Dòng 808 dùng điểm thật, các dòng còn lại lấy lại mẫu từ 808 điểm đó. Chỗ ghi `không đo` là phép đo không được thực hiện vì quá lâu.")
show_md(timing_table.round(1).map(lambda value: "không đo" if pd.isna(value) else f"{value:.1f}")
        .rename_axis("Số điểm").reset_index().to_markdown(index=False, floatfmt=".1f", colalign=["right"] * 4))

# 3. Vẽ thời gian chạy theo số điểm và thời gian trả lời truy vấn vùng 4 × 4 ô ở tâm.
query = pd.read_csv(ROOT / "results/sting_query_benchmark.csv")
assert (query["count"] == query["scanned_count"]).all()
core_box = query.loc[query["box"].eq("4 × 4 ô ở tâm")]
with style_context():
    fig_time, (ax_time, ax_query) = plt.subplots(1, 2, figsize=(12.6, 4.4), dpi=140, layout="constrained")
    for name, color in (("STING", PALETTE["green"]), ("K-Means k=3", PALETTE["blue"]), ("DBSCAN", PALETTE["orange"])):
        part = totals.loc[totals["algorithm"].eq(name)]
        ax_time.plot(part["n"], part["seconds_median"] * 1000, "o-", color=color, label=name)
    ax_time.set_xscale("log")
    ax_time.set_yscale("log")
    ax_time.set_xlabel("Số điểm (thang log)")
    ax_time.set_ylabel("Thời gian để có nhãn của mọi điểm (ms)")
    ax_time.set_title("Thời gian chạy theo số điểm")
    ax_time.legend()
    ax_time.grid(alpha=0.18, which="both")
    for method, line, color, label in (
        ("Quét từng điểm", "s-", PALETTE["gray"], "Quét từng điểm"),
        ("Quét ô (query_rect)", "o-", PALETTE["blue"], "Đọc thống kê ô (query_rect)"),
        ("Từ trên xuống (query_top_down)", "^--", PALETTE["purple"], "Duyệt từ trên xuống (query_top_down)"),
    ):
        part = core_box.loc[core_box["method"].eq(method)]
        ax_query.plot(part["n"], part["seconds"] * 1000, line, color=color, label=label)
    ax_query.set_xscale("log")
    ax_query.set_yscale("log")
    ax_query.set_xlabel("Số điểm (thang log)")
    ax_query.set_ylabel("Thời gian trả lời truy vấn (ms)")
    ax_query.set_title("Truy vấn vùng 4 × 4 ô ở tâm lưới 16×16")
    ax_query.legend(fontsize=8.5)
    ax_query.grid(alpha=0.18, which="both")
    show_md("**Hình 3.8.** Thời gian chạy theo số điểm trên thang log. Trái: thời gian để có nhãn của mọi điểm; DBSCAN chỉ đo đến `10⁵` điểm. Phải: thời gian trả lời một truy vấn vùng bằng ba cách; ba cách đều trả về cùng số điểm.")
    plt.show()

# 4. So sánh trực tiếp: quét điểm tăng theo số điểm, đọc thống kê ô gần như không đổi.
#    Tỉ lệ "Nhanh hơn (lần)" chia số mili giây đầy đủ rồi mới làm tròn một lần,
#    để khớp với cách tính của báo cáo và tránh sai lệch do làm tròn hai lần.
query_pivot = core_box.pivot(index="n", columns="method", values="seconds") * 1000
scan_over_cells = query_pivot["Quét từng điểm"] / query_pivot["Quét ô (query_rect)"]
query_table = query_pivot.round(3)
query_table["Cách nhanh hơn"] = np.where(scan_over_cells > 1, "Đọc thống kê ô", "Quét từng điểm")
query_table["Nhanh hơn (lần)"] = np.maximum(scan_over_cells, 1 / scan_over_cells).round(1)
query_table.index = query_table.index.astype(int)
show_md("**Bảng 3.10.** Thời gian trả lời truy vấn vùng 4 × 4 ô ở tâm (mili giây) và cách nhanh hơn giữa quét điểm và đọc thống kê ô. Cả ba cách đều trả về cùng số điểm vì vùng hỏi trùng với vạch ô.")
show_md(query_table.rename(columns={
    "Quét ô (query_rect)": "Đọc thống kê ô", "Từ trên xuống (query_top_down)": "Duyệt từ trên xuống",
}).rename_axis("Số điểm").reset_index().to_markdown(index=False, floatfmt=[".0f", ".3f", ".3f", ".3f", ".1f"]))
smallest_n, largest_n = int(query_table.index.min()), int(query_table.index.max())
faster_at = int((scan_over_cells > 1).sum())
print(
    f"Ở {smallest_n} điểm, quét từng điểm mất {query_table.loc[smallest_n, 'Quét từng điểm']:.3f} ms "
    f"còn đọc thống kê ô mất {query_table.loc[smallest_n, 'Quét ô (query_rect)']:.2f} ms. "
    f"Ở {largest_n} điểm, đọc thống kê ô nhanh hơn quét điểm khoảng {query_table.loc[largest_n, 'Nhanh hơn (lần)']:.0f} lần. "
    f"Đọc thống kê ô nhanh hơn ở {faster_at}/{len(query_table)} mốc số điểm."
)
top_down_faster = int((query_table["Từ trên xuống (query_top_down)"] < query_table["Quét ô (query_rect)"]).sum())
print(f"Duyệt từ trên xuống nhanh hơn đọc thống kê ô ở {top_down_faster}/{len(query_table)} mốc số điểm.")

# 5. Đối chiếu với phép đo trước đây trên lưới 808 điểm: duyệt từ trên xuống chỉ nhanh hơn khi vùng hỏi nhỏ.
earlier = pd.read_csv(ROOT / "results/rigor_regime_and_sting_bench.csv")
earlier = earlier.loc[earlier["section"].eq("query_top_down_papi")]
def box_cells(note: str) -> tuple[int, int, int]:
    # Ghi chú có dạng "visited=31/152, pruned=25, matched_leaves=4".
    visited_part, pruned_part, _ = note.split(", ")
    visited, total = (int(value) for value in visited_part.removeprefix("visited=").split("/"))
    return visited, total, int(pruned_part.removeprefix("pruned="))

assert earlier["exact_match"].eq(1).all()  # vùng hỏi trùng vạch ô nên hai cách trả cùng đáp số
tight_box = earlier.loc[earlier["regime_or_box"].eq("tight_core")]
wide_boxes = earlier.loc[~earlier["regime_or_box"].eq("tight_core")]
tight_visited, tight_total, tight_pruned = box_cells(tight_box["note"].iat[0])
tight_low, tight_high = f"{tight_box['speedup'].min():.1f}", f"{tight_box['speedup'].max():.1f}"
print(
    f"Phép đo trước đây trên cùng lưới: vùng hỏi nhỏ thăm {tight_visited}/{tight_total} ô (tỉa {tight_pruned} ô) và nhanh hơn "
    f"{tight_low if tight_low == tight_high else tight_low + ' đến ' + tight_high} lần; ba vùng hỏi lớn hơn chỉ đạt "
    f"{wide_boxes['speedup'].min():.2f} đến {wide_boxes['speedup'].max():.2f} lần tốc độ của cách đọc thống kê ô, tức là chậm hơn."
)

# 6. Thời gian tăng bao nhiêu lần khi số điểm tăng. Lấy trực tiếp từ bảng đo đã lưu.
by_size = totals.pivot(index="algorithm", columns="n", values="seconds_median")
for name, small, big in (("STING", 10_000, 1_000_000), ("K-Means k=3", 10_000, 1_000_000), ("DBSCAN", 10_000, 100_000)):
    print(f"{name}: thời gian ở {big} điểm gấp {by_size.loc[name, big] / by_size.loc[name, small]:.0f} lần thời gian ở {small} điểm.")"""))

    md(nbf.v4.new_markdown_cell(rf"""#### Đọc kết quả hiệu năng

Ở 808 và `10³` điểm, DBSCAN nhanh nhất ({perf['db_808']} và {perf['db_1k']} mili giây) còn K-Means `k = 3` chậm nhất ({perf['kmeans_808']} và {perf['kmeans_1k']} mili giây); STING cần {perf['sting_808']} và {perf['sting_1k']} mili giây, tức chậm hơn DBSCAN khoảng {perf['slowdown_low']} đến {perf['slowdown_high']} lần. Từ `10⁴` điểm trở lên, STING nhanh nhất trong ba phương pháp: ở `10⁴` điểm STING cần {perf['sting_10k']} mili giây, K-Means {perf['kmeans_10k']} mili giây và DBSCAN {perf['db_10k']} mili giây. Ở `10⁶` điểm, STING cần {perf['sting_1m_s']} giây còn K-Means {perf['kmeans_1m_s']} giây. DBSCAN chỉ được đo đến `10⁵` điểm vì ở `10⁶` điểm thời gian chạy quá lâu. Các số trên là trung vị của lần đo đã lưu, được in lại đầy đủ trong Bảng 3.9.

Khi số điểm tăng 100 lần (từ `10⁴` lên `10⁶`), thời gian của STING tăng {perf['growth_sting']} lần và của K-Means tăng {perf['growth_kmeans']} lần. Cả hai tăng gần tuyến tính theo số điểm. DBSCAN giữ `ε` cố định nên số láng giềng của mỗi điểm tăng theo mật độ; thời gian của nó tăng {perf['growth_dbscan']} lần khi số điểm chỉ tăng 10 lần (từ `10⁴` lên `10⁵`).

Thời gian trả lời truy vấn bằng thống kê ô gần như không đổi, từ {perf['rect_min']} đến {perf['rect_max']} mili giây, vì vùng hỏi luôn gồm 16 ô, bất kể mỗi ô chứa bao nhiêu điểm. Thời gian quét điểm tăng tuyến tính, từ {perf['scan_808']} mili giây ở 808 điểm lên {perf['scan_1m']} mili giây ở `10⁶` điểm. Ở {perf['scan_faster_list']} điểm, quét điểm bằng NumPy vẫn nhanh hơn: với ít điểm, chi phí cố định cho từng ô của cài đặt này lớn hơn chi phí quét toàn bộ điểm.

Duyệt từ trên xuống (`query_top_down`) không nhanh hơn rõ rệt so với cách đọc thống kê ô ở vùng 4 × 4 ô này: trong lần đo đã lưu, nó chỉ nhanh hơn ở {perf['top_down_faster']}/{perf['n_sizes']} mốc số điểm. Lưới dựng từ 808 quan sát, tính gộp cả ba tầng, chỉ có {perf['populated']} ô không rỗng, nên phần việc tiết kiệm được nhỏ hơn chi phí ước lượng xác suất cho từng ô. Cách này phát huy khi vùng hỏi nhỏ: trong phép đo trước đây trên cùng lưới, một vùng hỏi chỉ trùng bốn ô lá chỉ cần thăm {perf['tight_visited']} trong {perf['tight_total']} ô và nhanh hơn khoảng {perf['tight_speed']} lần, còn ba vùng hỏi lớn hơn thì chậm hơn."""))

    md(nbf.v4.new_markdown_cell(r"""## Phần 4. STING theo từng năm và gán nhãn năm 2024

Bảng 4.1 trình bày kết quả dùng lưới riêng cho từng năm, với `60–63` điểm/năm. Bảng 4.2 và 4.3 dùng cùng lưới tham chiếu `16×16` dựng từ 808 quan sát 2011–2023. Bảng 4.2 có đủ 63 tỉnh. Bảng 4.3 lấy 59 tỉnh đủ điểm cả hai năm.

**Ví dụ Lạng Sơn.** Sau khi chuẩn hóa điểm theo lưới tham chiếu, năm 2023 vào ô `(13, 9)` có hai quan sát lịch sử và nhận nhãn `−1`. Năm 2024 vào ô `(12, 10)` có 12 quan sát lịch sử và thuộc Cụm 2. Bảng tính và Hình 4.1 bên dưới cho thấy hai lần gán."""))

    cd(nbf.v4.new_code_cell("""# [Phần 4] Đối chiếu dịch chuyển theo năm và truy vết Lạng Sơn
# 1. Đọc kết quả phân cụm đã lưu trên các lưới 3×3 được dựng riêng cho từng năm.
per_year = pd.read_csv(ROOT / "results/per_year.csv")
show_md("**Bảng 4.1.** Kết quả phân cụm STING độc lập từng năm giai đoạn `2011–2024` (`lưới 3×3`, `min_count = 3`).")
show_md(per_year.to_markdown(index=False))
single_cluster_years = int(per_year["k"].eq(1).sum())
print(f"{single_cluster_years}/{len(per_year)} năm có một cụm với lưới 3 × 3 và min_count=3.")

# 2. Ghi trạng thái gán của 63 tỉnh và lập ma trận chuyển tiếp cho 59 tỉnh đủ cả hai năm.
#    Hai năm được so sánh trên cùng lưới tham chiếu 2011–2023.
observed_grid = describe_grid_assignment(panel.loc[panel.year.eq(2024)], feats, scaler, sting)
empty = observed_grid.grid_status.eq("sparse_cell") & observed_grid.reference_count.eq(0)
status = observed_grid.grid_status.mask(empty, "empty_cell")
status_order = ["in_cluster", "sparse_cell", "empty_cell", "outside_grid", "filtered_cell", "missing_score", "nonfinite_score"]
status_names = {**GRID_ASSIGNMENT_LABELS, "sparse_cell": "Ô thưa có điểm", "empty_cell": "Ô rỗng"}
status_counts = status.value_counts().reindex(status_order).dropna().astype(int).rename(index=status_names)
show_md("**Bảng 4.2.** Phân bố kết quả gán 63 tỉnh năm 2024 lên lưới tham chiếu cố định `16×16`.")
show_md(status_counts.rename("Số tỉnh").rename_axis("Kết quả gán 2024").reset_index().to_markdown(index=False))

paired = (
    rebuilt[rebuilt.year.isin([2023, 2024])]
    .pivot(index="province_code", columns="year", values="pred_cluster")
    .dropna()
    .astype(int)
)
transition = pd.crosstab(paired[2023], paired[2024], rownames=["Năm 2023"], colnames=["Năm 2024"])
transition_names = {2: "Cụm 2", -1: "Ngoài vùng dày"}
transition = transition.rename(index=transition_names, columns=transition_names)
print(
    f"Đối chiếu {len(paired)} tỉnh ghép cặp 2023→2024. "
    f"{transition.loc['Cụm 2', 'Ngoài vùng dày']} tỉnh ra ngoài vùng dày, "
    f"{transition.loc['Ngoài vùng dày', 'Cụm 2']} tỉnh vào Cụm 2."
)
show_md("**Bảng 4.3.** Ma trận dịch chuyển `59` tỉnh đủ điểm cả hai năm `2023 → 2024` trên lưới cố định.")
display(transition)

# 3. Dùng bộ chuẩn hóa và biên lưới tham chiếu để tính lại ô của Lạng Sơn.
#    Kiểm tra chỉ số ô và nhãn bằng kết quả đã gán cho hai năm.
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
show_md("**Truy vết Lạng Sơn trên lưới tham chiếu.**")
show_md(trace_table.to_markdown(index=False))
show_md("**Hình 4.1.** Lạng Sơn chuyển từ ô thưa năm 2023 vào Cụm 2 năm 2024.")
trace_figure = reference_grid_trace_figure(sting, scaler, trace, feats, trace_indices)
endpoints = " đến ".join(f"điểm năm {row.year} ở ô {row.grid_cell}" for row in trace.itertuples())
display(trace_figure, metadata={"image/png": {"alt": f"Mũi tên nối {endpoints} trên lưới tham chiếu."}})
plt.close(trace_figure)
show_md("Nền tô màu biểu thị ô thuộc cụm. Mũi tên nối hai quan sát theo thứ tự 2023 đến 2024.")

# 4. Đọc bản đồ và hình diễn biến đã lưu theo cùng hệ nhãn tham chiếu.
fig_captions_p4 = (
    ("map_2020.png", "**Hình 4.2.** Tâm địa lý của 63 tỉnh đủ điểm PAPI năm 2020, tô theo nhãn STING trên lưới tham chiếu 2011–2023 (`results/figs/map_2020.png`)."),
    ("map_2024.png", "**Hình 4.3.** Tâm địa lý của 61 tỉnh đủ điểm PAPI năm 2024, tô theo nhãn STING (`results/figs/map_2024.png`)."),
    ("evolution.png", "**Hình 4.4.** Nhãn STING của 63 tỉnh từ `2011–2024` trên lưới tham chiếu 2011–2023. Xám là ngoài vùng dày, trắng là thiếu điểm (`results/figs/evolution.png`)."),
    ("predict_2024.png", "**Hình 4.5.** Phân bố 61 tỉnh đủ điểm năm 2024 trên lưới tham chiếu `16×16` (`results/figs/predict_2024.png`)."),
)
for fig_name, cap in fig_captions_p4:
    show_md(cap)
    display(Image(filename=str(ROOT / "results/figs" / fig_name)))""", metadata={"tags": ["papi-reference-grid-trace"]}))

    md(nbf.v4.new_markdown_cell(r"""<a id="thong-ke-sting-2024"></a>

## Phần 5. Thống kê trên 63 tỉnh năm 2024

Trên lưới tham chiếu dựng đến hết năm 2023, STING gán **48 tỉnh vào Cụm 2** và **13 tỉnh ngoài vùng dày**. Hai tỉnh thiếu điểm là Vĩnh Phúc và Tiền Giang. Bảng 5.1 tính tỷ trọng trên cả 63 tỉnh. Bảng 5.2 cho phép tra điểm và vị trí ô của từng tỉnh.

Bảng 5.5 đối chiếu trung vị và khoảng tứ phân vị của hai chỉ tiêu trên **61 tỉnh đủ điểm**. Điểm 4.2 và điểm y tế công lập 6.1 đều lấy trên thang PAPI gốc. Mốc rà soát 6.1 được tính bằng cách lấy tứ phân vị dưới của Cụm 2 năm 2024 rồi trừ nửa khoảng tứ phân vị. Nhóm dùng mốc này để đọc kết quả quan sát cùng năm."""))

    cd(nbf.v4.new_code_cell("""# [Phần 5] Tổng hợp kết quả mô tả 63 tỉnh năm 2024
# 1. Tổng hợp điểm quan sát theo kết quả gán của lưới tham chiếu ở Phần 4.
stake = build_stakeholder_tables(ROOT)
s_df = stake["summary"]
g_df = stake["group_stats"]
bench = stake["bench"]
transitions_df = stake["transitions"]
benchmarks_14y = stake["benchmarks_14y"]
core_low_61 = stake["core_low_61"]
density_stats = stake["density_stats"]

def format_stat(value, decimals=3):
    if pd.isna(value):
        return "—"
    return f"{value:.{decimals}f}".replace(".", ",")

# 2. Tỷ trọng các nhóm mô tả tính trên đủ 63 tỉnh. Trung vị dùng điểm gốc.
group_view = customer_display_frame(g_df[[
    "action_group", "n_provinces", "share_63_pct", "median_sd_4_2", "median_sd_6_1",
]]).sort_values("n_provinces", ascending=False)
group_view["share_63_pct"] = group_view["share_63_pct"].map(lambda value: format_stat(value, 1))
median_columns = ["median_sd_4_2", "median_sd_6_1"]
group_view.loc[group_view["action_group"].eq("Thiếu dữ liệu 2024"), median_columns] = np.nan
for column in median_columns:
    group_view[column] = group_view[column].map(format_stat)
show_md("**Bảng 5.1.** Quy mô và trung vị điểm PAPI của bốn nhóm mô tả năm 2024.")
show_md(group_view.rename(columns={
    "action_group": "Nhóm mô tả", "n_provinces": "Số tỉnh", "share_63_pct": "Tỷ trọng trên 63 tỉnh (%)",
    "median_sd_4_2": "Trung vị 4.2", "median_sd_6_1": "Trung vị 6.1",
}).to_markdown(index=False))
show_md(
    "Hai dòng ngoài vùng dày cùng mang nhãn STING −1. Nhóm chia tiếp theo điểm PAPI để mô tả "
    "các trường hợp về phía điểm cao và các trường hợp có điểm 6.1 dưới mốc rà soát."
)

province_view = customer_display_frame(s_df[[
    "province_vi", "cluster", "action_group", "sd_4_2", "sd_6_1", "grid_cell", "reference_count",
]])
for column in ("sd_4_2", "sd_6_1"):
    province_view[column] = province_view[column].map(format_stat)
for column in ("cluster", "reference_count"):
    province_view[column] = province_view[column].map(lambda value: format_stat(value, 0))
province_view["grid_cell"] = province_view["grid_cell"].fillna("—")
province_view = province_view.rename(columns={
    "province_vi": "Tỉnh", "cluster": "Nhãn STING", "action_group": "Nhóm mô tả",
    "sd_4_2": "Điểm 4.2", "sd_6_1": "Điểm 6.1", "grid_cell": "Ô lưới",
    "reference_count": "Số điểm tham chiếu",
})
show_md("**Bảng 5.2.** Điểm, ô lưới và nhãn STING của từng tỉnh năm 2024.")
display(HTML(
    "<details><summary>Mở bảng tra cứu 63 tỉnh</summary>"
    + province_view.to_html(index=False, border=0)
    + "</details>"
))
show_md(
    "Cột số điểm tham chiếu đếm quan sát lịch sử trong ô. Ô của Quảng Ninh có số đếm bằng 0. "
    "Dấu — chỉ giá trị thiếu. Bảng nguồn nằm tại `results/stakeholder_province_summary_2024.csv`."
)

# 3. Dùng cùng lưới cho hai năm. Ghi riêng những tỉnh thiếu điểm ở một năm.
show_md("**Bảng 5.3.** Chuyển trạng thái 2023 → 2024 và các dòng thiếu điểm.")
show_md(customer_display_frame(transitions_df).rename(columns={
    "transition_2023_2024": "Trạng thái giữa hai năm", "n_provinces": "Số tỉnh",
}).to_markdown(index=False))
matched = s_df.dropna(subset=["cluster_2023", "cluster"])
left_core = matched.loc[matched["cluster_2023"].eq(2) & matched["cluster"].eq(-1)]
entered_core = matched["cluster_2023"].eq(-1) & matched["cluster"].eq(2)
show_md(
    f"Trong **{len(matched)} tỉnh đủ điểm hai năm**, {len(left_core)} tỉnh rời Cụm 2 và "
    f"{entered_core.sum()} tỉnh vào Cụm 2. Các tỉnh rời cụm nằm ở cả hai nhóm mô tả ngoài vùng dày."
)
print(f"{len(benchmarks_14y)} tỉnh giữ nhãn Cụm 2 ở 14/14 năm gồm", ", ".join(benchmarks_14y["province_vi"]) + ".")

fence = format_stat(bench["lower_61_fence"], 4)
show_md(
    f"**Bảng 5.4.** {len(core_low_61)}/{int(bench['n_core'])} tỉnh thuộc Cụm 2 có điểm "
    f"6.1 dưới mốc rà soát {fence}."
)
show_md(core_low_61.astype({"reference_count": int}).assign(
    sd_4_2=core_low_61["sd_4_2"].map(format_stat),
    sd_6_1=core_low_61["sd_6_1"].map(format_stat),
).rename(columns={
    "province_vi": "Tỉnh", "sd_4_2": "Điểm 4.2", "sd_6_1": "Điểm 6.1",
    "grid_cell": "Ô lưới", "reference_count": "Số điểm tham chiếu",
}).to_markdown(index=False))

# 4. So hai nhóm theo nhãn STING trên các tỉnh đủ điểm, gồm cả ô rỗng mang nhãn −1.
eligible_2024 = s_df.loc[s_df["grid_status"].isin(density_stats.index)].dropna(subset=feats)
quantiles = eligible_2024.groupby("grid_status")[feats].quantile([0.25, 0.75]).unstack()
comparison = {"Thống kê": [
    "Số tỉnh", "Trung vị 4.2", "Khoảng Q1–Q3 của 4.2", "Trung vị 6.1",
    "Khoảng Q1–Q3 của 6.1", "Tỉnh dưới mốc 6.1",
]}
zone_names = {"in_cluster": "Cụm 2", "sparse_cell": "Ngoài vùng dày (−1)"}
for status, name in zone_names.items():
    row = density_stats.loc[status]
    q1_42, q3_42 = quantiles.loc[status, "sd_4_2"]
    q1_61, q3_61 = quantiles.loc[status, "sd_6_1"]
    n, low = int(row["n_provinces"]), int(row["n_below_61"])
    pct = format_stat(row["share_below_61_pct"], 1)
    comparison[name] = [
        n, format_stat(row["median_sd_4_2"]), f"{format_stat(q1_42)}–{format_stat(q3_42)}",
        format_stat(row["median_sd_6_1"]), f"{format_stat(q1_61)}–{format_stat(q3_61)}",
        f"{low}/{n} ({pct}%)",
    ]
show_md(f"**Bảng 5.5.** So sánh điểm gốc của {len(eligible_2024)} tỉnh đủ hai chỉ tiêu.")
show_md(pd.DataFrame(comparison).to_markdown(index=False))
core = density_stats.loc["in_cluster"]
outside = density_stats.loc["sparse_cell"]
gap_42 = format_stat(outside["median_sd_4_2"] - core["median_sd_4_2"])
gap_61 = format_stat(core["median_sd_6_1"] - outside["median_sd_6_1"])
show_md(
    f"Nhóm ngoài vùng dày có trung vị 4.2 cao hơn Cụm 2 khoảng **{gap_42} điểm** "
    f"và trung vị 6.1 thấp hơn khoảng **{gap_61} điểm**. Khoảng Q1–Q3 chứa nửa giữa của "
    "phân bố và cho thấy điểm 6.1 phân tán hơn ở nhóm ngoài vùng dày."
)
show_md(
    f"Có tỉnh dưới mốc rà soát {fence} ở cả hai nhóm. Khi chọn tỉnh để đối chiếu hồ sơ y tế, "
    "cần xem điểm 6.1 cùng với nhãn STING. Bảng 5.4 cho phép tra các trường hợp này trong Cụm 2."
)
show_md(
    f"**Hình 5.1.** Phân bố {len(eligible_2024)} tỉnh đủ điểm và mốc rà soát 6.1 (trái), "
    "trung vị hai điểm PAPI theo nhóm (phải trên) và trung vị GRDP/người theo nhóm (phải dưới)."
)
display(Image(filename=str(ROOT / "results/figs/stakeholder_quadrants_2024.png")))""", metadata={"tags": ["papi-2024-statistics"]}))

    md(nbf.v4.new_markdown_cell(r"""## Phần 6. Thí nghiệm dự báo 2024 và đối chiếu nguồn ngoài

### 6.1 Dự báo hai chỉ tiêu rồi đưa điểm lên lưới STING

Nhóm dùng Ridge để dự báo hai điểm PAPI từ dữ liệu năm trước, sau đó đặt điểm dự báo và điểm quan sát lên cùng lưới STING. Trên 59 tỉnh ghép cặp, Ridge giảm sai số tuyệt đối trung bình ở cả hai trục so với giữ điểm năm 2023. Cả 59 điểm dự báo rơi vào vùng dày, nên dự báo điểm nhận ra **0/11 tỉnh ngoài vùng dày**.

Các kịch bản sai số lịch sử giúp xếp tỉnh theo mức cần đối chiếu trong hồi kiểm. AUC khoảng **0,816** đo khả năng xếp hạng trên mẫu năm 2024."""))

    cd(nbf.v4.new_code_cell("""# [Phần 6.1] Hồi kiểm dự báo Ridge và xếp hạng kịch bản sai số
# 1. Dùng dữ liệu đến năm 2023 để tạo dự báo, sau đó đối chiếu với quan sát 2024.
#    So sánh các giá trị số với CSV công bố trong dung sai 1e-9.
history = panel.loc[panel.year <= ORIGIN_YEAR].copy()
run_fc = forecast_from_history(history, params)
observed_2024 = panel.loc[panel.year == ORIGIN_YEAR + 1].copy()
scored_fc, errors_fc, zones_fc = score_forecast(run_fc, observed_2024)
archive_fc = pd.read_csv(ROOT / "results/papi_forecast_provinces_2024.csv")
pd.testing.assert_frame_equal(
    scored_fc.astype({"actual_cluster": "float64"}), archive_fc,
    check_dtype=False, check_exact=False, atol=1e-9, rtol=1e-9,
)

# 2. Báo cáo riêng sai số dự báo điểm và mức khớp khi gán vào lưới cố định.
show_md("**Bảng 6.1.** Sai số dự báo hai chỉ tiêu `4.2` và `6.1` năm 2024 trên `59` tỉnh (`Ridge` vs giữ nguyên `2023`).")
display(errors_fc.round(4))
show_md("**Bảng 6.2.** Mức khớp giữa vùng dự báo và vùng quan sát trên cùng lưới STING.")
display(zones_fc[[
    "method", "n", "out_correct", "missed_out", "exact_label_agreement", "out_recall", "balanced_zone_accuracy",
]].round(4))
print(f"Kịch bản sai số lịch sử ({run_fc.scenario_count} kịch bản/tỉnh): AUC = {scenario_auc(scored_fc):.4f}.")
matched_forecast = scored_fc.dropna(subset=["actual_cluster"])
watchlist_df = matched_forecast.sort_values(
    ["outside_scenario_share", "province_code"], ascending=[False, True],
).head(10)[["province_vi", "actual_cluster", "outside_scenario_share"]].copy()
watchlist_df["outside_scenario_share"] = watchlist_df["outside_scenario_share"].map(
    lambda share: f"{share:.1%}".replace(".", ",")
)
show_md(
    f"**Bảng 6.3.** {len(watchlist_df)} tỉnh có tỷ lệ kịch bản ngoài vùng dày cao nhất "
    f"trong {len(matched_forecast)} tỉnh đối chiếu được khi hồi kiểm."
)
show_md(watchlist_df.rename(columns={
    "province_vi": "Tỉnh", "actual_cluster": "Nhãn STING quan sát",
    "outside_scenario_share": "Tỷ lệ kịch bản ngoài vùng dày",
}).to_markdown(index=False))
show_md(f"**Hình 6.1.** Đối chiếu dự báo điểm Ridge, phương án giữ điểm năm 2023 và điểm quan sát năm 2024 trên {len(matched_forecast)} tỉnh hồi kiểm.")
display(Image(filename=str(ROOT / "results/figs/papi_forecast_values.png")))
show_md(f"**Hình 6.2.** Điểm dự báo và điểm quan sát năm 2024 của cùng {len(matched_forecast)} tỉnh hồi kiểm trên lưới STING `16×16`.")
display(Image(filename=str(ROOT / "results/figs/papi_forecast_grid.png")))"""))

    md(nbf.v4.new_markdown_cell(r"""### 6.2 Đối chiếu nhóm STING với nguồn ngoài PAPI

Nhóm dùng PCI và GRDP/người để mô tả thêm Cụm 2 và nhóm ngoài vùng dày. Bảng 6.4 tóm tắt hai nguồn này. Bảng chi tiết `results/external_validation.csv` còn có PCI của mẫu Top 30, điểm cơ sở y tế ODM năm 2020 và bối cảnh cấp quốc gia từ WDI. Số 0 của ODM biểu thị nguồn chưa ghi nhận điểm cơ sở. Các bảng ghép dùng để mô tả, với số dòng và thời kỳ riêng cho từng nguồn."""))

    cd(nbf.v4.new_code_cell("""# [Phần 6.2] Đối chiếu Cụm 2 với nhóm ngoài vùng dày
# Minh họa bằng trung vị PCI của mẫu 2011–2022 và GRDP/người ở riêng năm 2024.
ext_val = pd.read_csv(ROOT / "results/external_validation.csv")
selected_source = ext_val.section.eq("pci_2011_2022") | (
    ext_val.section.eq("grdp_2018_2024") & ext_val.year.eq(2024)
)
groups = {"cụm 2": "Cụm 2", "nhiễu (–1)": "Ngoài vùng dày"}
view = ext_val.loc[selected_source & ext_val.group.isin(groups), ["section", "group", "n", "median"]]
view = view.replace({
    "section": {"pci_2011_2022": "PCI 2011–2022 (điểm)", "grdp_2018_2024": "GRDP/người 2024 (triệu đồng)"},
    "group": groups,
}).rename(columns={"section": "Chỉ số", "group": "Nhóm STING", "n": "Số quan sát", "median": "Trung vị"})
show_md("**Bảng 6.4.** Trung vị hai chỉ số đối chiếu theo nhóm STING.")
show_md(view.to_markdown(index=False, floatfmt=".2f"))"""))

    md(nbf.v4.new_markdown_cell(r"""## Phần 7. Kết luận tổng hợp

- Lưới `16×16` với ngưỡng 5 và kề chung cạnh cho ba cụm trên dữ liệu lịch sử. Cụm 2 chứa 629 trong 650 quan sát đã vào cụm.
- Trong 63 tỉnh năm 2024, STING gán 48 tỉnh vào Cụm 2 và 13 tỉnh ngoài vùng dày. Hai tỉnh thiếu điểm được ghi riêng.
- Kết quả phụ thuộc cách chia và nối ô. Phần dự báo là một lần hồi kiểm. Các nhóm và mốc điểm giúp mô tả dữ liệu PAPI của đồ án.

[Notebook mở rộng](Nhom15_STING_PAPI_MoRong.ipynb) trình bày thêm kết quả đổi lưới và thay đổi điểm theo tỉnh. Các nguồn được ghi trong mục **Tài liệu tham khảo** của báo cáo Word."""))

    return nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": KERNELSPEC})


def build_extended_notebook() -> nbf.NotebookNode:
    cells: list = []
    md = cells.append
    cd = cells.append
    abl = _ablation_facts()

    md(nbf.v4.new_markdown_cell("""# Phân tích mở rộng STING–PAPI (2011–2024)

**Nhóm 15 · Môn Học máy** · [Notebook phân tích chính](Nhom15_STING_PAPI.ipynb) · [Notebook tiền xử lý](Nhom15_TienXuLy_PAPI.ipynb)

Nhóm dùng STING để tìm vùng có nhiều quan sát gần nhau trên hai trục PAPI. Trục `4.2` là kiểm soát tham nhũng trong cung ứng dịch vụ công. Trục `6.1` là y tế công lập. Mục 2 và Mục 9 giải thích kết quả gán nhãn và cách nối ô. Phần 5 của notebook chính có bảng điểm và nhãn của 63 tỉnh. [Thống kê PAPI theo nhóm STING](Nhom15_STING_PAPI.ipynb#thong-ke-sting-2024)

| Mục | Nội dung |
|---|---|
| 1 | Thử thêm chỉ tiêu PAPI |
| 2 | Gán nhãn STING năm 2024 |
| 3 | Tỷ lệ hộ nghèo theo nhóm STING |
| 4 | Xu hướng, dự báo và địa bàn |
| 5 | Dự báo điểm y tế công lập |
| 6 | So sánh cách chia lưới |
| 7 | So sánh các nhóm theo nguồn ngoài PAPI |
| 8 | Kiểm tra lại kết quả STING |
| 9 | Kiểm tra lưới hai chiều và xem thay đổi điểm theo tỉnh |
| 10 | Thay từng thành phần của STING |
| 11 | Quy trình thí nghiệm và các loại đánh giá |
| 12 | Giải phẫu lưới STING: ô thống kê, tầng lưới và độ tin cậy truy vấn |

Giải nén gói nộp, cài thư viện theo `HUONG_DAN.txt` rồi chọn **Restart Kernel → Run All**. Số liệu và phép tính chi tiết nằm trong thư mục `results/` của gói nộp. [Bài báo STING của Wang, Yang & Muntz](https://www.vldb.org/conf/1997/P186.PDF)."""))

    cd(nbf.v4.new_code_cell("""# [Khởi tạo] Nạp bảng PAPI và cấu hình STING của nhóm
""" + PROJECT_ROOT_SETUP + """
import numpy as np
import pandas as pd
from IPython.display import Image, Markdown, display
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from scripts.common.papi_pred_common import REGRESSION_FEATURES, load_config, load_panel
from scripts.supervised.predict_supervised import build_classification_pairs

def show_md(text: str) -> None:
    display(Markdown(text))

# Mỗi dòng tương ứng với một tỉnh ở một năm khảo sát.
panel = load_panel()
assert panel.shape == (882, 41)
assert not panel.duplicated(["province_code", "year"]).any()
config = load_config()
results = ROOT / "results"
print(f"Đã nạp {len(panel)} dòng PAPI của {panel.province_code.nunique()} tỉnh giai đoạn {panel.year.min()}–{panel.year.max()}.")"""))

    md(nbf.v4.new_markdown_cell("""## 1. STING thay đổi thế nào khi dùng nhiều chỉ tiêu?

Nhóm chuẩn hóa các chỉ số tổng hợp theo từng năm. Nhánh PCA gộp sáu chiều `d1–d6` thành hai trục trên 869 dòng (2011–2024). Nhánh tám chiều dùng 430 dòng (2018–2024) và giữ ngưỡng 10 điểm mỗi ô để so độ phân giải. Chia mịn hơn trên cùng mẫu tám chiều làm tăng tỷ lệ điểm ngoài vùng dày.

Cặp `4.2–6.1` của lưới chính được chọn trong một phép thử riêng. Sau khi sàng lọc theo độ đầy đủ và tính nhất quán của thang điểm, nhóm dựng lưới thử trên dữ liệu đến hết 2020. Cấu hình được chọn gán được 85,1% quan sát đủ điểm của 2021–2022 vào cụm. Xem Bảng 3.2 và 4.3 của notebook tiền xử lý."""))

    cd(nbf.v4.new_code_cell("""# [Mục 1] Đối chiếu số cụm và tỷ lệ điểm ngoài vùng dày
robustness = pd.read_csv(results / "robustness.csv")
cases = (
    ("PCA(2)", "Sáu chiều tổng hợp qua PCA, lưới 9×9"),
    ("gốc OFAT", "Tám chiều tổng hợp, 2 ô mỗi trục"),
    ("OFAT f=3", "Tám chiều tổng hợp, 3 ô mỗi trục"),
    ("OFAT lv=2", "Tám chiều tổng hợp, 4 ô mỗi trục"),
)
# Ba cấu hình tám chiều dùng cùng mẫu và ngưỡng 10 điểm mỗi ô dày.
rows = []
for marker, label in cases:
    row = robustness.loc[robustness["branch"].str.contains(marker, regex=False)].iloc[0]
    rows.append((label, int(row["n"]), int(row["k"]), f"{row['noise_ratio']:.1%}"))
show_md("**Bảng 1.1.** Kết quả STING khi thay số trục hoặc số ô trên mỗi trục.")
show_md(pd.DataFrame(rows, columns=[
    "Cách đưa dữ liệu vào STING", "Số quan sát", "Số cụm", "Ngoài vùng dày",
]).to_markdown(index=False))"""))

    md(nbf.v4.new_markdown_cell("""## 2. Nhãn STING năm 2024 và đối chiếu dự báo

Nhóm dùng 808 quan sát đủ cả `4.2` và `6.1` giai đoạn `2011–2023` để tính tham số z-score và dựng lưới tham chiếu `16×16`. STING giữ các ô có ít nhất 5 quan sát lịch sử và nối những ô dày chung cạnh. Nhóm dùng lại bộ chuẩn hóa và lưới đó để gán nhãn cho 61 tỉnh đủ điểm năm 2024.

Bảng 2.1 đếm kết quả gán trên cả 63 tỉnh. Bảng 2.2 chấm trên 59 tỉnh có thể ghép hai năm. Trong hồi kiểm, tám đặc trưng năm trước dùng để dự báo trạng thái năm sau. Nhãn đích do lưới STING học đến hết năm trước sinh ra. Macro-F1 lấy trung bình F1 của hai nhóm, còn cột nhận diện cho biết bao nhiêu trong 11 tỉnh ngoài vùng dày trên tập ghép được nhận ra."""))

    cd(nbf.v4.new_code_cell("""# [Mục 2] Đếm nhãn STING và đánh giá dự báo nhóm từ năm trước
# Đọc trạng thái gán của toàn bộ 63 tỉnh trên lưới tham chiếu.
observed = pd.read_csv(results / "papi_observed_grid_2024.csv")
counts = pd.Series({
    "Thuộc cụm STING": observed["cluster"].ge(0).sum(),
    "Ngoài vùng dày (−1)": observed["cluster"].eq(-1).sum(),
    "Thiếu điểm PAPI": observed["grid_status"].eq("missing_score").sum(),
})
assert counts.sum() == len(observed)
show_md("**Bảng 2.1.** Kết quả gán 63 tỉnh năm 2024 theo điểm quan sát.")
show_md(counts.rename_axis("Kết quả gán").reset_index(name="Số tỉnh").to_markdown(index=False))
outside_sparse = observed["grid_status"].eq("sparse_cell")
n_empty = int((outside_sparse & observed["reference_count"].eq(0)).sum())
n_sparse = int(outside_sparse.sum()) - n_empty
show_md(f"Trong nhóm ngoài vùng dày có {n_sparse} tỉnh ở ô thưa có điểm và {n_empty} tỉnh ở ô rỗng.")

# Ghép dữ liệu năm trước với nhãn do STING gán ở năm kế tiếp.
pairs = build_classification_pairs(panel, config["features"], config["sting"])
train = pairs.loc[pairs.year_t < 2023]
test = pairs.loc[pairs.year_t == 2023]
X_train = train[REGRESSION_FEATURES].to_numpy()
X_test = test[REGRESSION_FEATURES].to_numpy()
y_train, y_test = train["y"].to_numpy(), test["y"].to_numpy()
outside = y_test == 0
models = (
    ("logistic regression", "Logistic Regression", make_pipeline(
        StandardScaler(), LogisticRegression(C=1.0, max_iter=3000, random_state=42)
    )),
    ("logistic regression (balanced)", "Logistic Regression cân bằng", make_pipeline(
        StandardScaler(), LogisticRegression(C=0.3, class_weight="balanced", max_iter=3000, random_state=42)
    )),
    ("random forest (balanced)", "Random Forest cân bằng", RandomForestClassifier(
        n_estimators=300, max_depth=6, min_samples_leaf=2, class_weight="balanced", random_state=42, n_jobs=1
    )),
)
historical = pd.read_csv(results / "supervised_metrics.csv")
historical = historical.loc[historical.task.eq("classification")].set_index("model")
rows = []
for key, name, model in models:
    prediction = model.fit(X_train, y_train).predict(X_test)
    recognized = np.count_nonzero(outside & (prediction == 0))
    score = f1_score(y_test, prediction, average="macro", labels=[0, 1], zero_division=0)
    rows.append((name, historical.at[key, "value_cv"], f"{recognized}/{outside.sum()}", score))
show_md(
    f"**Bảng 2.2.** Đối chiếu dự báo trên {len(test)} tỉnh ghép được dữ liệu hai năm. "
    f"STING gán {outside.sum()} trong số này vào nhóm ngoài vùng dày."
)
show_md(pd.DataFrame(rows, columns=[
    "Mô hình phụ", "Macro-F1 CV (gốc 2017–2022)", "Nhận ra ngoài vùng dày", "Macro-F1 2024",
]).to_markdown(index=False, floatfmt=".3f"))
show_md("Thứ tự theo Macro-F1 kiểm định chéo có thể khác thứ tự trong một năm hồi kiểm. Các thước đo ở đây xét mức khớp với nhãn tham chiếu do STING tạo.")"""))

    md(nbf.v4.new_markdown_cell("""## 3. Tỷ lệ hộ nghèo theo nhóm STING

Nhóm đối chiếu tỷ lệ hộ nghèo của Cụm 2 với nhóm ngoài vùng dày trong giai đoạn `2012–2024`. Bảng 3.1 trình bày tỷ lệ gốc và mức chênh so với trung vị của các tỉnh ghép được dữ liệu trong cùng năm. Một tỉnh có thể góp nhiều dòng, và giai đoạn này có thay đổi chuẩn nghèo. Mục 7 trình bày phép đối chiếu có xét năm và dữ liệu lặp theo tỉnh.

**Đọc Bảng 3.1.** Hai cột của bảng cho kết quả trái dấu. Trung vị gộp của nhóm ngoài vùng dày cao hơn (6,6 so với 6,2), nhưng sau khi trừ trung vị của từng năm thì lại thấp hơn (−1,05 so với 0). Sự khác nhau đến từ cơ cấu năm: nhóm ngoài vùng dày chiếm 25–43% số dòng của các năm 2012–2015 và chỉ 3–15% ở các năm 2017–2023, trong khi mức hộ nghèo chung giảm mạnh từ đầu kỳ. Cột đã trừ trung vị năm vì vậy phản ánh vị trí của nhóm trong từng năm, còn trung vị gộp bị ảnh hưởng bởi năm quan sát."""))

    cd(nbf.v4.new_code_cell("""# [Mục 3] Đối chiếu tỷ lệ hộ nghèo của hai nhóm chính
poverty = pd.read_csv(results / "poverty_validation.csv")
group_names = {"cụm 2": "Cụm 2", "nhiễu (–1)": "Ngoài vùng dày (−1)"}
pov_groups = poverty.loc[poverty["group"].isin(group_names)].set_index("group")
rates = pov_groups.loc[pov_groups.section.eq("poverty_pooled_raw"), ["n", "median"]].rename(columns={
    "n": "Số dòng tỉnh–năm", "median": "Trung vị hộ nghèo (%)",
})
# Ghép hai phép tính theo cùng nhóm STING để so được trên mỗi dòng.
rates["Sau khi trừ trung vị năm (điểm %)"] = pov_groups.loc[pov_groups.section.eq("poverty_pooled_demeaned"), "median"]
show_md("**Bảng 3.1.** Trung vị tỷ lệ hộ nghèo theo nhóm STING.")
show_md(rates.rename(index=group_names).rename_axis("Nhóm STING").reset_index().to_markdown(index=False))

# Hai cột của Bảng 3.1 khác dấu vì cơ cấu năm của hai nhóm khác nhau: đếm tỷ lệ dòng ngoài vùng dày theo năm.
by_year = poverty.loc[poverty["section"].eq("poverty_by_year_raw"), ["group", "year", "n"]]
yearly = by_year.pivot(index="year", columns="group", values="n").rename(columns=group_names)
yearly.index = yearly.index.astype(int)
outside_share = 100 * yearly["Ngoài vùng dày (−1)"] / yearly.sum(axis=1)
early, late = outside_share.loc[2012:2015], outside_share.loc[2017:2023]
print(
    f"Tỷ lệ dòng ngoài vùng dày chiếm {early.min():.0f}–{early.max():.0f}% số dòng của các năm 2012–2015 "
    f"và {late.min():.0f}–{late.max():.0f}% của các năm 2017–2023."
)"""))

    md(nbf.v4.new_markdown_cell("""## 4. STING theo thời gian và địa bàn

- **Xu hướng (E2).** Ước lượng độ dốc tuyến tính (OLS, điểm/năm) của `4.2` và `6.1` trên mỗi tỉnh có ít nhất tám năm đủ điểm. Chuẩn hóa hai độ dốc rồi gom tỉnh bằng STING `4×4`, ngưỡng 3.
- **Hồi kiểm (E3).** Với mỗi năm gốc `2018–2023`, nhóm dùng dữ liệu đến hết năm đó. Điểm dự báo và điểm quan sát của năm đích `2019–2024` được đặt lên cùng lưới đã dựng ở mốc tương ứng. Bảng 4.1 đếm số mốc dự báo có sai số tuyệt đối trung bình thấp hơn cách giữ điểm và báo riêng tỷ lệ nhận diện tỉnh ngoài vùng dày.
- **Địa bàn (E4).** Tính Moran’s I trên 61 tỉnh đủ điểm năm 2024. Ma trận Queen của bộ 63 tỉnh xét kề cạnh hoặc chạm đỉnh. Trạng thái STING trong phép này lấy từ lưới mô tả `2011–2024`.

Bảng 4.2 trình bày kết quả theo từng biến của E4. Các phép tính đầy đủ nằm trong `results/future_work.md`."""))

    cd(nbf.v4.new_code_cell("""# [Mục 4] Tóm tắt kết quả xu hướng, dự báo và địa bàn
trend = pd.read_csv(results / "future_work_trajectory.csv")
cluster_count = trend.loc[trend.sting_label >= 0, "sting_label"].nunique()
unassigned_count = trend.sting_label.eq(-1).sum()

# Mỗi mốc có hai hàng sai số điểm, nhưng chỉ có một tỷ lệ nhận diện theo lưới.
backtest = pd.read_csv(results / "future_work_backtest.csv")
by_origin = backtest.drop_duplicates("origin_year")
wins = backtest.groupby("target")["forecast_beats_carry"].sum()
recall = by_origin[["out_recall_forecast", "out_recall_carry"]].mean()

spatial = pd.read_csv(results / "future_work_spatial.csv").set_index("variable")
membership = spatial.loc["in_cluster"]
rows = [
    ("Xu hướng điểm PAPI", f"{len(trend)} tỉnh, {cluster_count} cụm, {unassigned_count} tỉnh ngoài vùng dày."),
    ("Dự báo sát hơn giữ điểm", f"{int(wins['sd_4_2'])}/{len(by_origin)} mốc với 4.2 và {int(wins['sd_6_1'])}/{len(by_origin)} mốc với 6.1."),
    ("Nhận diện ngoài vùng dày", f"Trung bình {recall['out_recall_forecast']:.1%} khi dự báo và {recall['out_recall_carry']:.1%} khi giữ điểm năm trước."),
    ("Trạng thái STING theo địa bàn", f"Trên {int(membership['n'])} tỉnh đủ điểm, chưa thấy trạng thái vào cụm giống nhau rõ rệt ở các tỉnh kề nhau."),
]
show_md("**Bảng 4.1.** Kết quả chính của ba phép đối chiếu.")
show_md(pd.DataFrame(rows, columns=["Nội dung", "Kết quả"]).to_markdown(index=False))
show_md("Hồi kiểm dùng lại cặp chỉ tiêu và cấu hình đã chấm trên 2021–2022, nên các mốc sớm chỉ có giá trị thăm dò.")

spatial_names = {"sd_4_2": "Điểm 4.2", "sd_6_1": "Điểm 6.1", "in_cluster": "Trạng thái vào cụm"}
show_md("**Bảng 4.2.** Moran’s I năm 2024. Giá trị p hai phía tính từ 999 hoán vị.")
show_md(spatial[["n", "moran_I", "p_perm"]].rename(index=spatial_names, columns={
    "n": "Số tỉnh", "moran_I": "Moran’s I", "p_perm": "p hoán vị",
}).rename_axis("Biến").reset_index().to_markdown(index=False, floatfmt=".3f"))
show_md("Điểm 6.1 có dấu hiệu tương đồng giữa các tỉnh kề nhau. Trạng thái vào cụm có p = 0,860. Các kết quả này mang tính thăm dò và chưa hiệu chỉnh nhiều phép thử.")"""))

    md(nbf.v4.new_markdown_cell("""## 5. Dự báo điểm y tế công lập

`6.1` là một trong hai trục của lưới STING. Nhóm dùng Ridge để thử dự báo riêng điểm này và đối chiếu với cách giữ điểm năm trước. Bảng 5.1 chấm trên cùng 59 tỉnh ghép được dữ liệu `2023 → 2024`. Sai số tuyệt đối trung bình càng nhỏ thì dự báo càng sát điểm quan sát."""))

    cd(nbf.v4.new_code_cell("""# [Mục 5] Tính sai số dự báo 6.1 trên cùng mẫu năm 2024
forecast = pd.read_csv(results / "regression_conformal_2024.csv")
actual = forecast["actual_2024"]
comparison = pd.Series({
    "Giữ điểm năm 2023": (actual - forecast["sd_6_1_2023"]).abs().mean(),
    "Dự báo Ridge": (actual - forecast["pred_ridge"]).abs().mean(),
})
show_md("**Bảng 5.1.** Sai số tuyệt đối trung bình của dự báo điểm 6.1.")
show_md(comparison.rename_axis("Cách dự báo").reset_index(name="Sai số (điểm)").to_markdown(index=False, floatfmt=".4f"))
# Độ phủ đếm số điểm quan sát nằm giữa hai cận của khoảng dự báo.
covered = forecast["covered_conformal_90"].sum()
show_md(
    f"Có {covered}/{len(forecast)} điểm quan sát nằm trong khoảng Conformal mức danh nghĩa 90%. "
    "Khoảng được hiệu chuẩn từ sai số ngoài mẫu của các năm đích 2018–2023. "
    "So sánh 17 cấu hình, VIF và kiểm định phần dư nằm trong `results/regression_deep_analysis.csv`. "
    "Bảng 6.1 của notebook chính báo 0,0641 cho cùng 59 tỉnh vì ở đó nhóm dùng hàm dự báo khác "
    "(`scripts/common/papi_forecast.py`); hai cách lệch nhau ở chữ số thập phân thứ tư."
)"""))


    md(nbf.v4.new_markdown_cell("""## 6. Lưới chia đều, lưới phân vị và CLIQUE

Nhóm thử đặt vạch chia theo phân vị học từ dữ liệu đến hết 2023 để các khoảng trên một trục có số điểm cân bằng hơn. Bảng 6.1 dùng cùng 808 dòng để dựng lưới và 61 tỉnh đủ điểm năm 2024 để so tỷ lệ vào cụm. Với cặp `4.2–6.1`, lưới chia đều cho tỷ lệ vào cụm cao hơn. Với tám chỉ tiêu, so hai hàng cùng ngưỡng 10 để đọc tác động của cách chia, rồi so hai hàng phân vị để đọc tác động của việc hạ ngưỡng xuống 7."""))

    cd(nbf.v4.new_code_cell("""# [Mục 6] Đối chiếu cách chia ô trên hai và tám chỉ tiêu
multi_dim = pd.read_csv(results / "high_dim_sting.csv")
cases = {
    "2D Uniform (4.2, 6.1) L=3 f=4 lv=2 mc=5 (chính thức)": "Hai chỉ tiêu, chia đều, ngưỡng 5",
    "2D Quantile (4.2, 6.1) L=3 f=4 lv=2 mc=5": "Hai chỉ tiêu, chia theo phân vị, ngưỡng 5",
    "8D Uniform L=3 f=2 lv=1 mc=10 (global 8 sd_*)": "Tám chỉ tiêu, chia đều, ngưỡng 10",
    "8D Quantile L=3 f=2 lv=1 mc=10 (3.2x exp)": "Tám chỉ tiêu, chia theo phân vị, ngưỡng 10",
    "8D Quantile L=3 f=2 lv=1 mc=7 (2.2x exp)": "Tám chỉ tiêu, chia theo phân vị, ngưỡng 7",
}
# Mỗi hàng dùng 808 quan sát đến năm 2023 và gán 61 quan sát năm 2024.
grid_comparison = multi_dim.set_index("method").loc[list(cases), [
    "n_clusters", "noise_ratio", "holdout_2024_cov",
]].rename(index=cases).rename_axis("Cấu hình").reset_index()
for column in ("noise_ratio", "holdout_2024_cov"):
    grid_comparison[column] = grid_comparison[column].map(lambda value: f"{value:.1%}")
show_md("**Bảng 6.1.** Số cụm, tỷ lệ ngoài vùng dày trên dữ liệu huấn luyện và tỷ lệ vào cụm năm 2024.")
show_md(grid_comparison.rename(columns={
    "n_clusters": "Số cụm", "noise_ratio": "Ngoài vùng dày khi huấn luyện",
    "holdout_2024_cov": "Vào cụm 2024",
}).to_markdown(index=False))

# CLIQUE tìm ô dày trong từng không gian con rồi nối các ô cùng không gian.
subspaces = pd.read_csv(results / "high_dim_sting_subspaces.csv")
clique = subspaces.loc[
    subspaces.kind.eq("clique_subspace") & subspaces.dataset.eq("8D sàng lọc <=2023")
    & ~subspaces.adaptive & subspaces.grid_spec.eq("bins=4,tau=0.03")
    & subspaces.features.eq("sd_1_3+sd_4_1+sd_4_2+sd_4_3+sd_4_4")
].iloc[0]
show_md(
    f"**CLIQUE trên một không gian con 5 chiều** (1.3 và 4.1–4.4, lưới đều 4 ô mỗi trục, ngưỡng tỷ phần 3%). "
    f"Tìm {int(clique['n_clusters'])} cụm và phủ {clique['coverage_train']:.1%} trên 808 dòng lịch sử. "
    f"Năm 2024, có {clique['holdout_2024_cov']:.1%} tỉnh đủ điểm vào cụm, so với "
    f"{grid_comparison.loc[0, 'holdout_2024_cov']} của STING hai trục. "
    "Các kết quả không gian con khác nằm trong `results/high_dim_sting_subspaces.csv`."
)"""))

    md(nbf.v4.new_markdown_cell("""## 7. So sánh nhóm STING với số liệu ngoài PAPI

Nhóm đối chiếu Cụm 2 với nhóm ngoài vùng dày trên PCI (điểm), GRDP/người (triệu đồng) và tỷ lệ hộ nghèo (điểm phần trăm). Hiệu ứng cố định theo năm điều chỉnh khác biệt mặt bằng theo thời gian. Sai số chuẩn CR1 gộp theo tỉnh để tính đến các quan sát lặp. Bảng 7.1 hiển thị cả p của từng phép thử và p Holm trong nhóm ba phép thử."""))

    cd(nbf.v4.new_code_cell("""# [Mục 7] Xem chênh lệch giữa Cụm 2 và nhóm ngoài vùng dày
comparisons = pd.read_csv(results / "panel_inference.csv")
# Lấy ba phép đối chiếu của lưới hai chỉ tiêu chính.
grid_comparisons = comparisons.loc[
    comparisons["section"].eq("primary_panel") & comparisons["family"].eq("2D STING chính thức"),
    ["outcome", "n_obs", "beta_yrfe", "p_cr1_yrfe", "holm_p_family"],
].rename(columns={
    "outcome": "Chỉ số đối chiếu", "n_obs": "Số dòng tỉnh–năm",
    "beta_yrfe": "Chênh lệch Cụm 2 so với nhóm −1", "p_cr1_yrfe": "p CR1", "holm_p_family": "p Holm",
})
show_md("**Bảng 7.1.** Chênh lệch theo từng chỉ số sau khi tính đến năm và dữ liệu lặp theo tỉnh.")
show_md(grid_comparisons.to_markdown(index=False, floatfmt=".4f"))
show_md("Ba phép so sánh trên chưa đủ bằng chứng về chênh lệch ở ngưỡng 0,05. Chi tiết nằm trong `results/panel_inference.csv`.")"""))

    md(nbf.v4.new_markdown_cell("""## 8. Kết quả STING có nhạy với cách lấy mẫu và lọc ô không?

Nhóm lấy mẫu lại theo tỉnh trên 808 quan sát lịch sử rồi đối chiếu cụm sau khi ghép nhãn theo độ trùng điểm. Tùy chọn `significance_z` chỉ giữ thêm những ô đủ điểm có trung bình khác ô cha đủ lớn ở ít nhất một trục, theo ngưỡng dựa trên độ lệch chuẩn ô cha và số điểm ô con. Cấu hình chính tắt tùy chọn này."""))

    cd(nbf.v4.new_code_cell("""# [Mục 8] Đối chiếu độ ổn định nhãn và số ô dày
# Mỗi lần lấy mẫu lại giữ các quan sát của cùng một tỉnh đi cùng nhau.
resampling = pd.read_csv(results / "rigor_unsupervised_baselines.csv")
sting_row = resampling.loc[
    resampling["section"].eq("province_bootstrap_200") & resampling["method"].eq("STING (3/4/5/2)")
].iloc[0]
show_md(
    f"Qua 200 lượt lấy mẫu lại theo tỉnh, trung bình {sting_row['retention_mean']:.1%} quan sát giữ nhãn. "
    f"Phân vị 2,5%–97,5% của tỷ lệ giữ nhãn qua các lượt là "
    f"{sting_row['retention_ci95_lo']:.1%}–{sting_row['retention_ci95_hi']:.1%}."
)

filter_results = pd.read_csv(results / "rigor_regime_and_sting_bench.csv")
filter_cases = {"disabled": "Chỉ xét số điểm", "2.0": "Thêm bộ lọc ô cha–con (z = 2)"}
filter_table = filter_results.loc[filter_results.section.eq("significance_z_sweep")].set_index("window_or_param")
filter_table = filter_table.loc[list(filter_cases), ["k_or_dense", "mae", "noise_or_pruned"]]
filter_table["noise_or_pruned"] = filter_table["noise_or_pruned"].map(lambda value: f"{value:.1%}")
filter_table = filter_table.astype({"k_or_dense": int, "mae": int}).rename(index=filter_cases, columns={
    "k_or_dense": "Số cụm", "mae": "Số ô dày", "noise_or_pruned": "Tỷ lệ ngoài vùng dày",
})
show_md("**Bảng 8.1.** So sánh hai cấu hình trên cùng lưới 16×16.")
show_md(filter_table.rename_axis("Cách chọn ô dày").reset_index().to_markdown(index=False))

# Giữ phép đối chiếu dự báo chính mà báo cáo dẫn từ ô này.
prediction_checks = pd.read_csv(results / "rigor_regression_inference_conformal.csv")
ridge_check = prediction_checks.loc[
    prediction_checks["section"].eq("paired_oof_inference")
    & prediction_checks["comparison"].eq("Ridge (8F) vs Carry-Forward")
    & prediction_checks["metric_or_test"].eq("delta_mae")
].iloc[0]
show_md(
    f"Trên {int(ridge_check['n'])} cặp kiểm tra lịch sử, dự báo Ridge giảm sai số điểm 6.1 trung bình "
    f"{-ridge_check['estimate']:.4f} điểm so với giữ điểm năm trước. Phép tính chi tiết nằm trong "
    "`results/academic_rigor_summary.md`."
)"""))

    md(nbf.v4.new_markdown_cell(r"""## 9. Kiểm tra lưới STING hai chiều

### 9.1 Dời vạch chia và đổi cách nối ô

Nhóm giữ bề rộng ô theo lưới tham chiếu `16×16` học từ 808 quan sát giai đoạn `2011–2023`. Gốc lưới trên mỗi trục lùi 0, 1/4, 1/2 hoặc 3/4 bề rộng ô. Có 16 tổ hợp, gồm pha gốc và 15 pha dịch, đều dùng ngưỡng 5 và kề 4 hướng. Để kiểm tra riêng quy tắc nối, nhóm giữ lưới gốc và so kề chung cạnh với kề thêm chạm góc.

$$\text{Tỷ lệ vào cụm năm 2024} = \frac{\text{số tỉnh được gán vào cụm}}{\text{số tỉnh đủ hai điểm PAPI}}.$$

Bảng 9.1 so lưới gốc với khoảng dao động của 15 pha dịch. Chỉ số Rand hiệu chỉnh (ARI) đo mức khớp của phân hoạch trên 808 quan sát, kể cả nhãn −1. Với 61 tỉnh năm 2024, cột giữ trạng thái đếm số tỉnh vẫn ở trong hoặc vẫn ở ngoài vùng dày so với pha gốc. Bảng 9.2 trình bày kết quả đổi quy tắc nối trên pha gốc."""))

    cd(nbf.v4.new_code_cell("""# [Mục 9.1] Kiểm tra tác động của vạch chia và cách nối ô
deep2d = pd.read_csv(results / "sting_2d_deep_dive.csv")
shifts = deep2d.loc[deep2d.section.eq("grid_shift_2d")]
unchanged = shifts.subgroup.eq("shift=(0.00,0.00)")
base = shifts.loc[unchanged].iloc[0]
moved = shifts.loc[~unchanged]
assert len(shifts) == 16 and len(moved) == 15
holdout_n = int(base["n_eval"])
assert shifts["n_eval"].eq(holdout_n).all()
into_cluster = (moved["metric_2"] * holdout_n).round().astype(int)
same_status = (moved["metric_4"] * holdout_n).round().astype(int)
shift_summary = pd.DataFrame([
    ("Lưới tham chiếu", int(base["k_or_dense"]), f"{base['metric_1']:.3f}",
     f"{round(base['metric_2'] * holdout_n)}/{holdout_n}", f"{holdout_n}/{holdout_n}"),
    ("15 pha dịch", f"{int(moved['k_or_dense'].min())}–{int(moved['k_or_dense'].max())}",
     f"{moved['metric_1'].min():.3f}–{moved['metric_1'].max():.3f}",
     f"{into_cluster.min()}–{into_cluster.max()}/{holdout_n}",
     f"{same_status.min()}–{same_status.max()}/{holdout_n}"),
], columns=["Vị trí gốc lưới", "Số cụm lịch sử", "ARI so với lưới gốc", "Vào cụm năm 2024", "Giữ trạng thái năm 2024"])
show_md("**Bảng 9.1.** Độ nhạy với vị trí gốc lưới khi giữ ngưỡng 5 và kề 4 hướng.")
show_md(shift_summary.to_markdown(index=False))

# Giữ nguyên ngưỡng 5 để chỉ so sánh tác động của quy tắc nối ô.
connections = deep2d.loc[
    deep2d.section.eq("connectivity_mc_sweep") & deep2d.subgroup.eq("mc=5")
].set_index("param_or_model")
rules = {"mc=5, conn=1 (4-huong)": "Kề 4 hướng", "mc=5, conn=2 (8-huong)": "Kề 8 hướng"}
joined = connections.loc[list(rules), ["k_or_dense", "metric_2"]].rename(index=rules)
joined["k_or_dense"] = joined["k_or_dense"].astype(int)
joined["metric_2"] = joined["metric_2"].map(lambda value: f"{value:.1%}")
show_md("**Bảng 9.2.** Cùng 56 ô dày, nối thêm ô chạm góc gộp ba cụm thành một. Cả hai cách đều gán 48/61 tỉnh năm 2024 vào cụm.")
show_md(joined.rename(columns={
    "k_or_dense": "Số cụm trên dữ liệu đến 2023", "metric_2": "Tỷ lệ vào cụm năm 2024",
}).rename_axis("Cách nối ô dày").reset_index().to_markdown(index=False))

show_md(
    f"ARI trung bình trên 15 pha dịch là {moved['metric_1'].mean():.3f}. Từng pha dịch và toàn bộ "
    "phép so sánh ngưỡng 3–8 nằm trong `results/sting_2d_deep_dive.csv`."
)""", metadata={"tags": ["sting-2d-deep-grid"]}))

    md(nbf.v4.new_markdown_cell("""### 9.2 Điểm của 63 tỉnh thay đổi thế nào?

Nhóm lấy trung bình `2011–2013` và `2022–2024` trên các năm đủ cả hai điểm rồi lấy cuối kỳ trừ đầu kỳ. Hai tỉnh thiếu điểm năm 2024 vẫn có thể tính từ các năm còn lại. Trong 53 tỉnh tăng cả hai điểm, 52 tỉnh có điểm năm 2024 và 11 trong số đó ở ngoài vùng dày."""))

    cd(nbf.v4.new_code_cell("""# [Mục 9.2] Tổng hợp hướng thay đổi điểm của 63 tỉnh
directions = {
    "Cải thiện kép (+,+)": "Cả hai chỉ tiêu tăng",
    "Tăng 4.2 / giảm 6.1 (+,−)": "4.2 tăng, 6.1 giảm",
    "Suy giảm kép (−,−)": "Cả hai chỉ tiêu giảm",
    "Giảm 4.2 / tăng 6.1 (−,+)": "4.2 giảm, 6.1 tăng",
}
# Nhóm dài hạn dựa trên hai giai đoạn, còn cột ngoài vùng dày lấy nhãn năm 2024.
summary = deep2d.loc[deep2d.section.eq("trajectories_quadrant_2d"), [
    "param_or_model", "n_eval", "metric_1", "metric_2", "k_or_dense",
]].replace({"param_or_model": directions}).rename(columns={
    "param_or_model": "Hướng thay đổi đầu kỳ → cuối kỳ",
    "n_eval": "Số tỉnh",
    "metric_1": "Mức đổi 4.2 trung bình",
    "metric_2": "Mức đổi 6.1 trung bình",
    "k_or_dense": "Trong đó ngoài vùng dày năm 2024",
})
summary = summary.astype({"Số tỉnh": int, "Trong đó ngoài vùng dày năm 2024": int})
assert summary["Số tỉnh"].sum() == panel.province_code.nunique()
show_md("**Bảng 9.3.** Hướng đổi điểm giữa hai giai đoạn và vị trí trên lưới năm 2024.")
show_md(summary.to_markdown(index=False, floatfmt=".3f"))

# Số cặp dùng để hiệu chuẩn vùng Conformal hai chiều lấy từ bảng đã lưu; đây là các cặp có đủ
# phần dư của cả hai chỉ tiêu nên khác với số cặp của phép so sánh một chỉ tiêu ở Mục 8.
conformal_pairs = int(deep2d.loc[deep2d.section.eq("joint_2d_conformal_90"), "k_or_dense"].iat[0])
show_md(
    "**Hình 9.1.** (A) ARI, số cụm và tỷ lệ vào cụm năm 2024 qua 16 pha lưới, gồm pha gốc. "
    "(B) Kết quả gán 61 tỉnh lên lưới 16×16 học từ 808 quan sát, với ngưỡng 5 và kề chung cạnh. "
    f"(C) Vùng Conformal hai chiều mức danh nghĩa 90% trên phần dư Ridge, hiệu chuẩn bằng {conformal_pairs} cặp sai số "
    "ngoài mẫu của cả hai chỉ tiêu (năm gốc 2017–2022, năm đích 2018–2023) và đánh giá trên 59 tỉnh ghép được 2023 → 2024. "
    "(D) Mũi tên của 63 tỉnh từ trung bình 2011–2013 đến trung bình 2022–2024."
)
display(Image(filename=str(results / "figs/sting_2d_deep_dive.png")))
show_md("Kết quả từng tỉnh nằm trong `results/sting_2d_trajectories_63.csv`. Các phép dự báo hai chỉ tiêu nằm trong `results/sting_2d_deep_dive.csv`.")""", metadata={"tags": ["sting-2d-deep-dive"]}))

    md(nbf.v4.new_markdown_cell("""## 10. Từng thành phần của STING góp phần thế nào?

Trong ablation, mỗi phép thử đổi một thành phần của STING, giữ nguyên phần còn lại rồi so kết quả với cấu hình đầy đủ: lưới `16×16`, ngưỡng 5, kề 4 hướng, không dùng bộ lọc ô. Bốn thành phần được thử là ngưỡng số điểm của ô dày, tầng lưới dùng để gán nhãn, quy tắc nối ô và bộ lọc ô cha–con. Mọi phép thử dùng lại 808 quan sát đến hết 2023 và 61 tỉnh đủ điểm năm 2024.

Cột ARI so với cấu hình đầy đủ tính trên 808 điểm lịch sử, kể cả nhãn `−1`. Cột đổi trạng thái đếm số quan sát lịch sử chuyển giữa trạng thái trong cụm và trạng thái ngoài vùng dày. Trên 61 tỉnh năm 2024, cột vào cụm là số tỉnh được gán vào cụm. Cột giữ trạng thái là số tỉnh vẫn ở trong cụm hoặc vẫn ở ngoài vùng dày như với cấu hình đầy đủ."""))

    cd(nbf.v4.new_code_cell("""# [Mục 10] So từng cấu hình đổi một thành phần với cấu hình đầy đủ
# 1. Đọc bảng đã lưu, kiểm tra cấu hình đầy đủ và việc mỗi dòng chỉ đổi một thành phần.
ablation = pd.read_csv(results / "sting_ablation.csv")
baseline = ablation.loc[ablation["is_baseline"]].iloc[0]
# Cấu hình đầy đủ phải cho đúng ba cụm, 56 ô dày và 48/61 tỉnh vào cụm như ở Mục 2.
assert int(baseline["n_clusters"]) == 3 and int(baseline["n_dense_cells"]) == 56
assert baseline["ari_vs_full"] == 1.0 and int(baseline["holdout_in_cluster"]) == 48
assert int(baseline["holdout_n"]) == 61
# Mỗi cấu hình còn lại chỉ đổi một thành phần (giá trị thiếu ở cả hai dòng xem như bằng nhau).
def differs(value, base_value):
    return not (pd.isna(value) and pd.isna(base_value)) and value != base_value

for row in ablation.loc[~ablation["is_baseline"]].itertuples():
    changed = sum(
        differs(getattr(row, column), baseline[column])
        for column in ("grid_side", "min_count", "connectivity", "significance_z")
    )
    assert changed == 1
ablation_view = ablation[[
    "component", "option", "n_clusters", "n_dense_cells", "noise_ratio",
    "ari_vs_full", "train_status_changed", "holdout_in_cluster", "holdout_status_kept",
]].copy()
ablation_view["noise_ratio"] = ablation_view["noise_ratio"].map(lambda value: f"{value:.1%}")
show_md("**Bảng 10.1.** Ablation: mỗi dòng đổi một thành phần của STING. Dòng đầu là cấu hình đầy đủ. Các cột ở giữa tính trên 808 quan sát đến hết 2023; hai cột cuối tính trên 61 tỉnh đủ điểm năm 2024.")
show_md(ablation_view.rename(columns={
    "component": "Thành phần", "option": "Lựa chọn", "n_clusters": "Số cụm", "n_dense_cells": "Số ô dày",
    "noise_ratio": "Ngoài vùng dày", "ari_vs_full": "ARI so với cấu hình đầy đủ",
    "train_status_changed": "Đổi trạng thái (trên 808)", "holdout_in_cluster": "Vào cụm 2024 (trên 61)",
    "holdout_status_kept": "Giữ trạng thái 2024",
}).to_markdown(index=False, floatfmt=".3f"))

# 2. Tách các điểm đổi trạng thái thành hai chiều, và xem các điểm bị đưa ra vốn gọn đến đâu.
status_view = ablation[["option", "train_status_changed", "train_moved_out", "train_moved_in", "moved_out_baseline_silhouette"]].copy()
assert (status_view["train_moved_out"] + status_view["train_moved_in"] == status_view["train_status_changed"]).all()
status_view["moved_out_baseline_silhouette"] = status_view["moved_out_baseline_silhouette"].map(
    lambda value: "—" if pd.isna(value) else f"{value:.3f}"
)
show_md("**Bảng 10.2.** Các quan sát lịch sử đổi trạng thái so với cấu hình đầy đủ. Cột cuối là s(i) trung bình trong cấu hình đầy đủ của các điểm bị đưa ra ngoài vùng dày.")
show_md(status_view.rename(columns={
    "option": "Lựa chọn", "train_status_changed": "Đổi trạng thái", "train_moved_out": "Đưa ra ngoài vùng dày",
    "train_moved_in": "Mới vào cụm", "moved_out_baseline_silhouette": "s(i) trung bình của điểm bị đưa ra",
}).to_markdown(index=False, colalign=["left"] + ["right"] * 4))

# 3. Khi ngưỡng lên 6 điểm, các điểm bị đưa ra ngoài vùng dày vốn gọn đến đâu.
six = ablation.loc[ablation["option"].eq("6 điểm")].iloc[0]
six_clustered = sum(int(part) for part in six["cluster_sizes"].strip("[]").split(", "))
print(
    f"Ngưỡng 6 điểm: {int(six['train_moved_out'])} điểm bị đưa ra ngoài vùng dày, "
    f"s(i) trung bình của chúng trong cấu hình đầy đủ là {six['moved_out_baseline_silhouette']:.3f} "
    f"so với {baseline['silhouette']:.3f} của cả phân hoạch đầy đủ. Còn {six_clustered} điểm trong {int(six['n_clusters'])} cụm."
)"""))

    md(nbf.v4.new_markdown_cell(rf"""**Đọc bảng ablation.** Ngưỡng số điểm của ô dày quyết định ô nào được giữ lại, nên đổi ngưỡng làm đổi cả số cụm lẫn độ phủ. Hạ ngưỡng từ 5 xuống 3 điểm làm số ô dày tăng từ {abl['base_dense']} lên {abl['mc3_dense']}, tỷ lệ ngoài vùng dày giảm từ {abl['base_noise']} còn {abl['mc3_noise']} và {abl['mc3_in']} quan sát lịch sử mới vào cụm. Nâng ngưỡng lên 7 điểm thì chỉ còn {abl['mc7_clusters']} cụm với {abl['mc7_largest']} điểm và {abl['mc7_out']} quan sát bị đưa ra ngoài vùng dày. Ở các ngưỡng 6, 7 và 8, có {abl['mc678_in']} trên {abl['holdout_n']} tỉnh năm 2024 vào cụm, ít hơn {abl['gap']} tỉnh so với cấu hình đầy đủ.

Silhouette tính trên các điểm còn lại tăng từ {abl['base_sil']} lên {abl['mc6_sil']} khi ngưỡng lên 6 điểm, nhưng khi đó chỉ còn {abl['mc6_clustered']} điểm trong {abl['mc6_clusters']} cụm nên giá trị này không so trực tiếp được với cấu hình đầy đủ. Các điểm bị đưa ra cũng không phải là những điểm kém gọn: s(i) trung bình của {abl['mc6_out']} điểm này trong cấu hình đầy đủ là {abl['mc6_out_sil']}, cao hơn mức {abl['base_sil']} của cả phân hoạch.

Dùng tầng 1 (lưới `4×4`) để gán nhãn là phép đổi làm phân hoạch khác xa cấu hình đầy đủ nhất: gần hết dữ liệu gộp thành một cụm {abl['lv1_largest']} điểm, ARI còn {abl['lv1_ari']} và {abl['lv1_in']} quan sát mới vào cụm. Cả {abl['lv1_in_holdout']} tỉnh năm 2024 đều vào cụm, nhưng chỉ {abl['lv1_kept']} tỉnh giữ nguyên trạng thái.

Nối thêm ô chạm góc gộp {abl['base_clusters']} cụm thành {abl['cn8_clusters']} cụm {abl['cn8_largest']} điểm và {abl['cn8_changed']} quan sát đổi trạng thái. Trên {abl['holdout_n']} tỉnh năm 2024 vẫn có {abl['cn8_in']} tỉnh vào cụm. Bộ lọc ô cha–con với `z = 2,0` loại {abl['z_removed']} ô dày, đưa tỷ lệ ngoài vùng dày lên {abl['z_noise']} và làm {abl['z_out']} quan sát lịch sử bị đưa ra ngoài vùng dày. Cấu hình này cho {abl['z_in']} trên {abl['holdout_n']} tỉnh năm 2024 vào cụm và giữ trạng thái của {abl['z_kept']} tỉnh.

Bảng đầy đủ trong `results/sting_ablation.csv` còn có kích thước từng cụm, Silhouette và mức ngưỡng của từng cấu hình."""))

    md(nbf.v4.new_markdown_cell("""## 11. Quy trình thí nghiệm và các loại đánh giá

Đồ án làm theo sáu bước của quy trình thí nghiệm. Bảng 11.1 trình bày từng bước, cách thực hiện trong đồ án và chỗ tìm bằng chứng.

| Bước | Cách thực hiện trong đồ án | Bằng chứng |
|---|---|---|
| 1. Xác định mục đích | Tìm vùng dày của các quan sát tỉnh–năm trên hai trục PAPI bằng STING, rồi mô tả các tỉnh theo vị trí trên lưới. | Mục 1.1 và 1.2 báo cáo; Phần 1 notebook chính |
| 2. Liệt kê mục đích | Nêu câu hỏi nghiên cứu và giả thuyết gốc trước khi xem kết quả. Phép so sánh nhóm dùng giả thuyết gốc là không có chênh lệch. | Mục 1.1 báo cáo; Mục 7 notebook này |
| 3. Tìm phương pháp đối chứng | K-Means và DBSCAN giải cùng bài toán trên cùng dữ liệu, mỗi phương pháp có thế mạnh riêng. CLIQUE và lưới phân vị dùng cho phần mở rộng. | Mục 4.2 báo cáo; Bảng 3.4 notebook chính; Mục 6 notebook này |
| 4. Chia dữ liệu | Chia theo thời gian, trước khi tiền xử lý: dữ liệu 2011–2023 để dựng lưới, năm 2024 chỉ dùng để gán nhãn. Việc chọn cấu hình dùng dữ liệu đến hết 2020 và chấm trên 2021–2022. | Mục 4.3 và 4.4 báo cáo |
| 5. Chạy thí nghiệm | Tham số đóng băng trong `models/predict_config.json`. Notebook chạy lại từ đầu cho cùng kết quả và đối chiếu bằng assert với các bảng đã lưu trong thư mục `results/`; các tệp kết quả do script phân tích ghi chứ notebook không ghi tệp nào. | Mục 7.2 báo cáo; `results/MANIFEST.json` trong gói nộp |
| 6. Thảo luận | Bảng so sánh ghi số đo, kể cả kết quả bất lợi. Nhóm tránh từ chỉ mức độ khi mô tả chênh lệch. | Chương 5 và 6 báo cáo |

Với bước chia dữ liệu, trung bình và độ lệch chuẩn của bộ chuẩn hóa chỉ tính trên 808 dòng đến hết 2023. Dữ liệu là chuỗi theo năm và chỉ có 14 năm, nên nhóm không chia ngẫu nhiên theo tỷ lệ mà giữ nguyên năm cuối làm phần kiểm tra.

Bảng 11.2 xếp các thí nghiệm của đồ án theo năm loại: ablation, đánh giá kết quả, hiệu năng tính toán, khả năng diễn giải và độ bền.

| Loại | Câu hỏi | Thí nghiệm trong đồ án |
|---|---|---|
| Ablation | Mỗi thành phần đóng góp bao nhiêu? | Mục 10: đổi ngưỡng ô dày, tầng lưới, quy tắc nối ô, bộ lọc ô cha–con |
| Đánh giá kết quả | Kết quả đọc thế nào theo từng chỉ số? | WCSS, Silhouette, Davies–Bouldin, Calinski–Harabasz, ARI, NMI ở Phần 3.2 và 3.3 notebook chính |
| Hiệu năng tính toán | Mất bao nhiêu thời gian? | Thời gian dựng lưới, tạo cụm, gán nhãn và truy vấn vùng theo số điểm ở Phần 3.4 notebook chính |
| Khả năng diễn giải | Vì sao một điểm nhận nhãn đó? | Thống kê từng ô và truy vết Lạng Sơn ở Phần 4, hồ sơ 63 tỉnh ở Phần 5 notebook chính |
| Độ bền | Kết quả đổi bao nhiêu khi thay cách làm? | 200 lượt lấy mẫu lại theo tỉnh ở Mục 8 và 15 pha dịch gốc lưới ở Mục 9 notebook này |"""))

    md(nbf.v4.new_markdown_cell("""## 12. Giải phẫu lưới STING: ô thống kê, tầng lưới và độ tin cậy truy vấn

STING không giữ điểm gốc sau khi dựng lưới: mỗi ô chỉ giữ `count`, `mean`, `std`, `min`, `max` theo từng chiều. Ô được đánh dấu dày khi `count >= min_count` (và vượt kiểm định z so với ô cha nếu bật bộ lọc); cụm là thành phần liên thông của các ô dày ở tầng gán nhãn. Truy vấn vùng từ trên xuống đi từ ô gốc xuống ô lá, tỉa nhánh khi xác suất có ít nhất một điểm của ô rơi vào vùng hỏi nhỏ hơn `1 - confidence`; xác suất đó xấp xỉ bằng phân phối chuẩn của từng chiều ô rồi gộp theo `1 - (1 - p)^count`.

Bảng 12.1 đếm ô và điểm theo từng tầng của lưới đóng băng. Bảng 12.2 mở ba ô dày đại diện để xem đúng những thống kê STING giữ thay cho điểm. Bảng 12.3 đổi độ tin cậy của truy vấn từ trên xuống trên năm vùng hỏi và đối chiếu với cách quét từng điểm. Bảng 12.4 ước lượng hệ số góc log–log của thời gian theo số điểm từ `results/sting_efficiency.csv`; góc riêng cho dải từ `10⁴` điểm phản ánh bậc tăng trưởng khi chi phí cố định đã loãng. Bảng 12.5 kiểm chứng thống kê ô cha bằng đúng phép gộp của các ô con. Bảng 12.6 đo recall của tỉa nhánh trên 200 hộp ngẫu nhiên lệch vạch ô. Bảng 12.7 tách hệ số góc tăng trưởng theo từng bước của STING."""))

    cd(nbf.v4.new_code_cell("""# [Mục 12] Giải phẫu lưới STING: ô thống kê, tầng lưới, độ tin cậy truy vấn và bậc tăng trưởng
# 1. Đọc bảng giải phẫu đã lưu và kiểm tra các bất biến của lưới đóng băng.
anatomy = pd.read_csv(results / "sting_grid_anatomy.csv")
levels = anatomy.loc[anatomy["section"].eq("level_stats")].copy()
examples = anatomy.loc[anatomy["section"].eq("cell_example")].copy()
trade = anatomy.loc[anatomy["section"].eq("confidence_tradeoff")].copy()
growth = anatomy.loc[anatomy["section"].eq("growth_order")].copy()
assert levels["side"].tolist() == [1, 4, 16]
assert (levels["points_in_dense"] + levels["points_in_sparse"] == 808).all()
cluster_level = int(config["sting"]["cluster_level"])
assert int(levels.loc[levels["level"].eq(cluster_level), "dense_cells"].iloc[0]) == 56
# 2. Truy vấn xác suất chỉ được bỏ sót, không được đếm thừa; nâng độ tin cậy không được tỉa nhiều hơn.
assert (trade["returned_count"] <= trade["exact_count"]).all()
for box, frame in trade.groupby("box", sort=False):
    assert frame["returned_count"].is_monotonic_increasing, box
    assert frame["visited_cells"].is_monotonic_increasing, box
sparse = trade.loc[trade["box"].eq("Vùng thưa lệch ô (0,5–2,5)")]
sparse_low = int(sparse.loc[sparse["confidence"].eq(0.90), "visited_cells"].iloc[0])
sparse_one = int(sparse.loc[sparse["confidence"].eq(1.00), "visited_cells"].iloc[0])
assert sparse_one > sparse_low
shifted = trade.loc[trade["box"].eq("Hộp lệch nửa ô ở tâm")].iloc[0]
sting_growth = growth.loc[growth["algorithm"].eq("STING")].iloc[0]
dbscan_growth = growth.loc[growth["algorithm"].eq("DBSCAN")].iloc[0]
assert 0.8 <= sting_growth["slope_tail"] <= 1.2 and dbscan_growth["slope_tail"] > 1.2
show_md("**Bảng 12.1.** Mỗi tầng của lưới đóng băng: ô có điểm, ô dày, điểm trong và ngoài ô dày, ô rỗng của lưới.")
show_md(levels[[
    "level", "side", "cells_with_points", "dense_cells", "points_in_dense", "points_in_sparse", "empty_cells",
]].rename(columns={
    "level": "Tầng", "side": "Số ô mỗi trục", "cells_with_points": "Ô có điểm", "dense_cells": "Ô dày",
    "points_in_dense": "Điểm trong ô dày", "points_in_sparse": "Điểm ngoài ô dày", "empty_cells": "Ô rỗng",
}).to_markdown(index=False))
show_md("**Bảng 12.2.** Ba ô dày đại diện ở tầng gán nhãn với đúng thống kê STING lưu thay cho điểm gốc.")
examples_view = examples[[
    "pick", "index_0", "index_1", "count",
    "mean_4.2", "std_4.2", "min_4.2", "max_4.2", "mean_6.1", "std_6.1", "min_6.1", "max_6.1",
]].copy()
for column in ("index_0", "index_1", "count"):
    examples_view[column] = examples_view[column].astype(int)
show_md(examples_view.rename(columns={
    "pick": "Ô đại diện", "index_0": "Chỉ số trục 4.2", "index_1": "Chỉ số trục 6.1", "count": "Số điểm",
    "mean_4.2": "Trung bình 4.2", "std_4.2": "Độ lệch 4.2", "min_4.2": "Nhỏ nhất 4.2", "max_4.2": "Lớn nhất 4.2",
    "mean_6.1": "Trung bình 6.1", "std_6.1": "Độ lệch 6.1", "min_6.1": "Nhỏ nhất 6.1", "max_6.1": "Lớn nhất 6.1",
}).to_markdown(index=False, floatfmt=".3f"))
show_md("**Bảng 12.3.** Cùng vùng hỏi, đổi độ tin cậy của truy vấn từ trên xuống; đối chiếu số điểm và số ô thăm với cách quét từng điểm.")
show_md(trade[[
    "box", "confidence", "returned_count", "exact_count", "visited_cells", "pruned_cells",
    "leaf_cells_matched", "exact_match",
]].rename(columns={
    "box": "Vùng hỏi", "confidence": "Độ tin cậy", "returned_count": "Điểm trả về", "exact_count": "Điểm quét được",
    "visited_cells": "Ô thăm", "pruned_cells": "Ô tỉa", "leaf_cells_matched": "Ô lá khớp", "exact_match": "Đúng số quét",
}).to_markdown(index=False))
show_md("**Bảng 12.4.** Hệ số góc log–log của thời gian theo số điểm, đọc từ số đo đã lưu; góc càng gần 1 càng gần tuyến tính.")
growth_view = growth[["algorithm", "n_sizes", "slope", "r2", "slope_tail"]].copy()
growth_view["n_sizes"] = growth_view["n_sizes"].astype(int)
show_md(growth_view.rename(columns={
    "algorithm": "Thuật toán", "n_sizes": "Số cỡ mẫu", "slope": "Góc toàn dải", "r2": "R²",
    "slope_tail": "Góc dải từ 10⁴ điểm",
}).to_markdown(index=False, floatfmt=".3f"))
# 3. Bất biến gộp thống kê ô cha/con, recall tỉa nhánh và góc tăng trưởng từng bước.
merge = anatomy.loc[anatomy["section"].eq("merge_invariants")]
recall = anatomy.loc[anatomy["section"].eq("pruning_recall")]
steps = anatomy.loc[anatomy["section"].eq("step_growth")]
assert (merge["max_count_diff"] == 0).all()
assert (merge["max_mean_diff"] < 1e-9).all() and (merge["max_std_diff"] < 1e-9).all()
assert recall["mean_recall"].is_monotonic_increasing
assert recall["mean_share_of_conf1"].is_monotonic_increasing
# Trên hộp ngẫu nhiên, độ tin cậy thấp nhất đã đạt mức trần hình học của confidence=1.
assert recall["mean_share_of_conf1"].iloc[0] >= 0.95
step_tail = steps.set_index("step")["slope_tail"]
assert 0.8 <= step_tail["Dựng lưới (fit)"] <= 1.2
assert 0.5 <= step_tail["Tạo cụm (cluster)"] <= 1.2
assert 0.8 <= step_tail["Gán nhãn (predict)"] <= 1.3
show_md("**Bảng 12.5.** Thống kê ô cha so với phép gộp Chan của các ô con: sai lệch lớn nhất mỗi tầng.")
merge_view = merge[[
    "level", "parents_checked", "max_count_diff", "max_mean_diff", "max_std_diff",
]].copy()
for column in ("level", "parents_checked", "max_count_diff"):
    merge_view[column] = merge_view[column].astype(int)
show_md(merge_view.rename(columns={
    "level": "Tầng", "parents_checked": "Ô cha kiểm tra", "max_count_diff": "Lệch count",
    "max_mean_diff": "Lệch mean", "max_std_diff": "Lệch std",
    # floatfmt dạng chuỗi áp lên cả cột số nguyên khi bảng toàn số; dùng list theo cột.
}).to_markdown(index=False, floatfmt=[".0f", ".0f", ".0f", ".2e", ".2e"]))
show_md("**Bảng 12.6.** Recall của truy vấn tỉa nhánh trên 200 hộp ngẫu nhiên lệch vạch ô; mức trần hình học là đáp số ở confidence=1.")
show_md(recall[[
    "confidence", "n_boxes", "mean_recall", "min_recall", "mean_share_of_conf1", "mean_visited",
]].rename(columns={
    "confidence": "Độ tin cậy", "n_boxes": "Số hộp", "mean_recall": "Recall trung bình",
    "min_recall": "Recall thấp nhất", "mean_share_of_conf1": "So với trần confidence=1",
    "mean_visited": "Ô thăm trung bình",
}).to_markdown(index=False, floatfmt=["g", ".0f", ".3f", ".3f", ".3f", ".1f"]))
show_md("**Bảng 12.7.** Hệ số góc log–log theo từng bước của STING: bước nào tăng theo số điểm.")
steps_view = steps[["step", "n_sizes", "slope", "slope_tail"]].copy()
steps_view["n_sizes"] = steps_view["n_sizes"].astype(int)
show_md(steps_view.rename(columns={
    "step": "Bước", "n_sizes": "Số cỡ mẫu", "slope": "Góc toàn dải", "slope_tail": "Góc dải từ 10⁴ điểm",
}).to_markdown(index=False, floatfmt=".3f"))
print(
    f"Gộp ô cha từ ô con lệch lớn nhất {merge['max_mean_diff'].max():.2e} (mean) và "
    f"{merge['max_std_diff'].max():.2e} (std): thống kê tầng trên đúng bằng gộp tầng dưới."
)
print(
    f"Recall trung bình trên {int(recall['n_boxes'].iloc[0])} hộp ngẫu nhiên: "
    f"{recall['mean_recall'].iloc[0]:.3f} ở confidence 0,90 và {recall['mean_recall'].iloc[-1]:.3f} ở 1,00; "
    "trần recall là hình học ô lá nằm trọn, không phải độ tin cậy."
)
print(
    f"Vùng thưa lệch ô: độ tin cậy 0,90–0,99 chỉ thăm {sparse_low} ô vì tỉa cả nhánh ngay ở gốc; "
    f"độ tin cậy 1,00 phải thăm {sparse_one} ô để chứng minh vùng không có điểm."
)
print(
    f"Hộp lệch nửa ô ở tâm trả {int(shifted['returned_count'])}/{int(shifted['exact_count'])} điểm: "
    "truy vấn từ trên xuống chỉ trả các ô lá nằm trọn trong vùng hỏi, nên vùng lệch vạch ô cần cách quét điểm nếu muốn đếm đúng."
)"""))

    md(nbf.v4.new_markdown_cell("""**Đọc bảng giải phẫu.** Tầng gốc giữ cả 808 điểm trong một ô; tầng `4×4` còn 14 ô có điểm với 12 ô dày giữ 802 điểm; tầng gán nhãn `16×16` có 137 ô có điểm, 56 ô dày giữ 650 điểm và 119 ô rỗng — phần còn lại của lưới chưa từng nhận điểm nào. Ba ô dày ở Bảng 12.2 cho thấy STING thay điểm gốc bằng năm thống kê mỗi chiều: từ trung bình và độ lệch có thể suy ra xác suất điểm rơi vào một vùng, đó là thứ phép tỉa nhánh dùng.

Ở Bảng 12.3, ba vùng trùng vạch ô trả đúng số điểm quét được ở mọi độ tin cậy, vì mọi ô lá hoặc nằm trọn hoặc nằm ngoài vùng. Vùng thưa lệch ô cho thấy tác dụng thật của độ tin cậy: ở 0,90–0,99 thuật toán tỉa cả nhánh ngay ở ô gốc nên chỉ thăm một ô, còn ở 1,00 nó phải đi hết các ô có điểm để chứng minh vùng rỗng. Hộp lệch nửa ô ở tâm trả thiếu điểm vì ô lá bị cắt đôi không nằm trọn trong vùng hỏi — giới hạn cố hữu của cách trả lời theo ô, không phải lỗi của độ tin cậy.

Ở Bảng 12.4, góc log–log toàn dải nhỏ hơn 1 với STING và K-Means vì chi phí cố định còn đáng kể ở cỡ mẫu nhỏ; trên dải từ `10⁴` điểm góc của STING gần 1 hơn, nghĩa là thời gian tăng gần tuyến tính theo số điểm. DBSCAN có góc lớn hơn 1 rõ rệt ở cả hai dải vì giữ `ε` cố định nên số láng giềng mỗi điểm tăng theo mật độ. Các góc này đọc từ số đo đã lưu nên đổi khi đo lại trên máy khác; thứ tự giữa ba thuật toán thì ổn định.

**Đọc bảng kiểm chứng.** Bảng 12.5 cho thấy thống kê ô cha bằng đúng phép gộp Chan của các ô con, sai lệch chỉ cỡ sai số dấu phẩy động: đi lên tầng không mất thông tin thống kê, đó là nền tảng để truy vấn trả lời bằng ô thay vì bằng điểm. Bảng 12.6 cho thấy trên hộp ngẫu nhiên lệch vạch ô, recall bị chặn bởi hình học (chỉ ô lá nằm trọn trong vùng hỏi được trả) chứ không bởi độ tin cậy: ngay ở 0,90 thuật toán đã đạt mức trần của confidence 1,00 với số ô thăm ít hơn; độ tin cậy chỉ thật sự tiết kiệm việc ở vùng thưa hoặc rỗng như Bảng 12.3. Bảng 12.7 tách chi phí STING theo bước: dựng lưới chiếm phần lớn thời gian và tăng gần tuyến tính theo số điểm; tạo cụm và gán nhãn cũng gần tuyến tính vì còn phải gán nhãn cho từng điểm — phần chi phí độc lập với số điểm là truy vấn vùng bằng thống kê ô ở Bảng 3.10 notebook chính."""))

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
    notebooks = {OUT: build_notebook, EXTENDED_OUT: build_extended_notebook}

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
                for target in (image, EXTENDED_OUT, OUT):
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
