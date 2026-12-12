"""Giải phẫu lưới STING trên cấu hình đóng băng: ô thống kê, tầng lưới, độ tin cậy truy vấn và bậc tăng trưởng.

Script chỉ đọc cấu hình đóng băng và kết quả đã lưu; không đổi mô hình, không đo thời gian mới.
Bốn nhóm dòng trong ``results/sting_grid_anatomy.csv``:

- ``level_stats``: mỗi tầng lưới giữ bao nhiêu ô có điểm, bao nhiêu ô dày, và điểm nằm trong
  hay ngoài ô dày; ô rỗng là ô của lưới chưa từng nhận điểm nào.
- ``cell_example``: ba ô dày đại diện (nhỏ nhất, cỡ giữa, lớn nhất) với đúng những thống kê
  STING lưu thay cho điểm: count, mean, std, min, max theo từng chiều.
- ``confidence_tradeoff``: cùng một vùng hỏi, đổi độ tin cậy của ``query_top_down``
  (0,90 / 0,95 / 0,99 / 1,00) rồi đối chiếu số điểm trả về với cách quét từng điểm;
  số ô thăm và số ô bị tỉa cho thấy cơ chế tỉa nhánh xác suất của Wang (1997).
- ``growth_order``: hệ số góc log–log của thời gian theo số điểm, đọc từ
  ``results/sting_efficiency.csv`` đã lưu; góc gần 1 nghĩa là tăng gần tuyến tính.
- ``merge_invariants``: thống kê ô cha phải bằng phép gộp Chan của các ô con
  (count, mean, std); sai lệch lớn nhất theo từng tầng là bằng chứng số của tính đúng đắn.
- ``pruning_recall``: trên các hộp ngẫu nhiên không trùng vạch ô, tỷ lệ điểm trả về
  so với quét điểm (recall) và so với mức trần hình học ở confidence=1, theo từng độ tin cậy.
- ``step_growth``: hệ số góc log–log riêng cho từng bước của STING (dựng lưới, tạo cụm,
  gán nhãn) để tách phần chi phí tăng theo số điểm và phần tăng theo số ô.

Chạy từ gốc repo: python scripts/analysis/sting_grid_anatomy.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.common.papi_pred_common import load_config, load_panel  # noqa: E402
from sting import STING  # noqa: E402

RESULTS = ROOT / "results"
OUT_ANATOMY = RESULTS / "sting_grid_anatomy.csv"
EFFICIENCY = RESULTS / "sting_efficiency.csv"
# Cùng ba vùng hỏi trùng vạch ô với phép đo truy vấn ở cluster_evaluation.py.
QUERY_CELLS = (
    ("4 × 4 ô ở tâm", 6, 10),
    ("8 × 8 ô ở góc trên phải", 8, 16),
    ("Toàn lưới", 0, 16),
    # Vùng thưa không trùng vạch ô: để lộ tác dụng thật của độ tin cậy lên việc tỉa nhánh.
    ("Vùng thưa lệch ô (0,5–2,5)", 0.5, 2.5),
    # Vùng tâm lệch nửa ô lá: cho thấy giới hạn chỉ trả ô lá nằm trọn của truy vấn từ trên xuống.
    ("Hộp lệch nửa ô ở tâm", 6.5, 10.5),
)
CONFIDENCES = (0.90, 0.95, 0.99, 1.00)


def frozen_model(cfg: dict) -> tuple[STING, np.ndarray]:
    """Lưới tham chiếu trên 808 quan sát 2011–2023 đã chuẩn hóa, đúng cấu hình đóng băng."""
    feats = list(cfg["features"])
    panel = load_panel()
    train = panel.loc[panel.year <= 2023].dropna(subset=feats)
    points = StandardScaler().fit(train[feats]).transform(train[feats])
    params = cfg["sting"]
    model = STING(
        n_levels=params["n_levels"], factor=params["factor"], min_count=params["min_count"],
    ).fit(points)
    return model, points


def level_table(model: STING) -> pd.DataFrame:
    """Mỗi tầng: ô có điểm, ô dày, điểm trong/ngoài ô dày và ô rỗng của lưới."""
    rows = []
    for level in range(model.n_levels):
        cells = model.cell_stats(level)
        # _is_dense là luật đánh dấu ô dày của chính mô hình (ngưỡng và kiểm định z nếu bật).
        dense = [cell for cell in cells if model._is_dense(cell, level)]
        side = model.factor**level
        in_dense = sum(cell.count for cell in dense)
        rows.append({
            "section": "level_stats",
            "level": level,
            "side": side,
            "cells_with_points": len(cells),
            "dense_cells": len(dense),
            "points_in_dense": in_dense,
            "points_in_sparse": sum(cell.count for cell in cells) - in_dense,
            "empty_cells": side**model.n_dims_ - len(cells),
        })
    return pd.DataFrame(rows)


def cell_examples(model: STING, level: int) -> pd.DataFrame:
    """Ba ô dày đại diện với đúng thống kê STING lưu thay cho điểm gốc."""
    dense = sorted(
        (cell for cell in model.cell_stats(level) if model._is_dense(cell, level)),
        key=lambda cell: cell.count,
    )
    picks = (
        ("Ô dày nhỏ nhất", dense[0]),
        ("Ô dày cỡ giữa", dense[len(dense) // 2]),
        ("Ô dày lớn nhất", dense[-1]),
    )
    rows = []
    for name, cell in picks:
        row = {
            "section": "cell_example",
            "pick": name,
            "level": level,
            "index_0": int(cell.index[0]),
            "index_1": int(cell.index[1]),
            "count": int(cell.count),
        }
        for axis, tag in enumerate(("4.2", "6.1")):
            row[f"mean_{tag}"] = float(cell.mean[axis])
            row[f"std_{tag}"] = float(cell.std[axis])
            row[f"min_{tag}"] = float(cell.min_[axis])
            row[f"max_{tag}"] = float(cell.max_[axis])
        rows.append(row)
    return pd.DataFrame(rows)


def cell_aligned_box(model: STING, level: int, first: float, stop: float) -> list[tuple[float, float]]:
    """Vùng hỏi chạy từ vạch ô ``first`` đến vạch ô ``stop`` trên mọi trục (cho phép lệch nửa ô)."""
    side = model.factor**level
    step = (model.bounds_max_ - model.bounds_min_) / side
    return [
        (
            float(model.bounds_min_[axis] + first * step[axis]),
            float(model.bounds_max_[axis]) if stop == side else float(model.bounds_min_[axis] + stop * step[axis]),
        )
        for axis in range(model.n_dims_)
    ]


def confidence_table(model: STING, points: np.ndarray, level: int) -> pd.DataFrame:
    """Đổi độ tin cậy của truy vấn từ trên xuống và đối chiếu với cách quét từng điểm."""
    rows = []
    for box_name, first, stop in QUERY_CELLS:
        rect = cell_aligned_box(model, level, first, stop)
        low = np.array([bound[0] for bound in rect])
        high = np.array([bound[1] for bound in rect])
        exact = int(((points >= low) & (points <= high)).all(axis=1).sum())
        aligned = float(first).is_integer() and float(stop).is_integer()
        previous_returned, previous_visited = -1, -1
        for confidence in CONFIDENCES:
            answer = model.query_top_down(rect, confidence=confidence, level=level)
            returned = int(answer["count"])
            visited = int(answer["visited_cells"])
            # Tỉa nhánh xác suất chỉ được bỏ sót, không được đếm thừa điểm ngoài vùng.
            assert returned <= exact, "query_top_down trả nhiều điểm hơn cách quét từng điểm"
            # Nâng độ tin cậy không được tỉa nhiều hơn: số điểm trả về và số ô thăm không giảm.
            assert returned >= previous_returned and visited >= previous_visited
            previous_returned, previous_visited = returned, visited
            if aligned:
                # Vùng trùng vạch ô: mọi ô lá hoặc nằm trọn hoặc nằm ngoài, nên phải đếm đúng.
                assert returned == exact, "vùng trùng vạch ô phải trả đúng số điểm của cách quét"
            rows.append({
                "section": "confidence_tradeoff",
                "box": box_name,
                "confidence": confidence,
                "returned_count": returned,
                "exact_count": exact,
                "visited_cells": visited,
                "pruned_cells": int(answer["pruned_cells"]),
                "leaf_cells_matched": int(answer["leaf_cells_matched"]),
                "exact_match": returned == exact,
            })
    return pd.DataFrame(rows)


def growth_table(efficiency: pd.DataFrame) -> pd.DataFrame:
    """Hệ số góc log–log của thời gian theo số điểm cho từng thuật toán, từ số đo đã lưu."""
    rows = []
    totals = efficiency.loc[efficiency["step"].str.startswith("Tổng")]
    for algorithm, frame in totals.groupby("algorithm"):
        frame = frame.dropna(subset=["seconds_median"]).sort_values("n")
        x = np.log(frame["n"].to_numpy(dtype=float))
        y = np.log(frame["seconds_median"].to_numpy(dtype=float))
        slope, intercept = np.polyfit(x, y, 1)
        residual = float(((y - (slope * x + intercept)) ** 2).sum())
        spread = float(((y - y.mean()) ** 2).sum())
        # Góc riêng cho dải mẫu lớn (từ 10⁴ điểm): chi phí cố định đã loãng nên góc gần bậc thật.
        tail = frame.loc[frame["n"] >= 10_000]
        xt = np.log(tail["n"].to_numpy(dtype=float))
        yt = np.log(tail["seconds_median"].to_numpy(dtype=float))
        slope_tail = float(np.polyfit(xt, yt, 1)[0]) if len(tail) >= 2 else float("nan")
        rows.append({
            "section": "growth_order",
            "algorithm": algorithm,
            "n_sizes": int(len(frame)),
            "slope": float(slope),
            "r2": 1.0 - residual / spread if spread > 0 else 1.0,
            "slope_tail": slope_tail,
        })
    return pd.DataFrame(rows)


def merge_invariants(model: STING) -> pd.DataFrame:
    """Ô cha phải bằng phép gộp thống kê của các ô con; ghi sai lệch lớn nhất mỗi tầng."""
    rows = []
    for level in range(1, model.n_levels):
        by_parent: dict[tuple[int, ...], list] = {}
        for cell in model.cell_stats(level):
            by_parent.setdefault(tuple(i // model.factor for i in cell.index), []).append(cell)
        checked, count_diff, mean_diff, std_diff = 0, 0, 0.0, 0.0
        for parent in model.cell_stats(level - 1):
            children = by_parent.get(parent.index)
            if not children:
                continue
            merged = model._merge_cells(children)
            checked += 1
            count_diff = max(count_diff, abs(int(merged["count"]) - parent.count))
            mean_diff = max(mean_diff, float(np.abs(merged["mean"] - parent.mean).max()))
            std_diff = max(std_diff, float(np.abs(merged["std"] - parent.std).max()))
        rows.append({
            "section": "merge_invariants",
            "level": level,
            "parents_checked": checked,
            "max_count_diff": count_diff,
            "max_mean_diff": mean_diff,
            "max_std_diff": std_diff,
        })
    return pd.DataFrame(rows)


def pruning_recall(
    model: STING, points: np.ndarray, level: int, n_boxes: int = 200, seed: int = 42,
) -> pd.DataFrame:
    """Recall của truy vấn tỉa nhánh trên hộp ngẫu nhiên lệch vạch ô, theo độ tin cậy.

    ``mean_recall`` là tỷ lệ điểm trả về so với quét điểm; ``mean_share_of_conf1`` là
    tỷ lệ so với mức trần hình học (confidence=1, chỉ ô lá nằm trọn được trả).
    """
    rng = np.random.default_rng(seed)
    boxes = []
    while len(boxes) < n_boxes:
        a = rng.uniform(model.bounds_min_, model.bounds_max_)
        b = rng.uniform(model.bounds_min_, model.bounds_max_)
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        exact = int(((points >= lo) & (points <= hi)).all(axis=1).sum())
        if exact == 0:
            continue
        rect = list(zip(lo, hi, strict=True))
        ceiling = int(model.query_top_down(rect, confidence=1.0, level=level)["count"])
        boxes.append((rect, exact, ceiling))
    rows = []
    for confidence in CONFIDENCES:
        recalls, shares, visits = [], [], []
        for rect, exact, ceiling in boxes:
            answer = model.query_top_down(rect, confidence=confidence, level=level)
            returned = int(answer["count"])
            recalls.append(returned / exact)
            shares.append(returned / ceiling if ceiling else 1.0)
            visits.append(int(answer["visited_cells"]))
        rows.append({
            "section": "pruning_recall",
            "confidence": confidence,
            "n_boxes": len(boxes),
            "mean_recall": float(np.mean(recalls)),
            "min_recall": float(np.min(recalls)),
            "mean_share_of_conf1": float(np.mean(shares)),
            "mean_visited": float(np.mean(visits)),
        })
    return pd.DataFrame(rows)


def step_growth(efficiency: pd.DataFrame) -> pd.DataFrame:
    """Góc log–log riêng cho từng bước của STING: bước nào tăng theo điểm, bước nào theo ô."""
    rows = []
    sting = efficiency.loc[efficiency["algorithm"].eq("STING")]
    for step in ("Dựng lưới (fit)", "Tạo cụm (cluster)", "Gán nhãn (predict)"):
        frame = sting.loc[sting["step"].eq(step)].dropna(subset=["seconds_median"]).sort_values("n")
        x = np.log(frame["n"].to_numpy(dtype=float))
        y = np.log(frame["seconds_median"].to_numpy(dtype=float))
        tail = frame.loc[frame["n"] >= 10_000]
        xt = np.log(tail["n"].to_numpy(dtype=float))
        yt = np.log(tail["seconds_median"].to_numpy(dtype=float))
        rows.append({
            "section": "step_growth",
            "step": step,
            "n_sizes": int(len(frame)),
            "slope": float(np.polyfit(x, y, 1)[0]),
            "slope_tail": float(np.polyfit(xt, yt, 1)[0]) if len(tail) >= 2 else float("nan"),
        })
    return pd.DataFrame(rows)


def main() -> int:
    cfg = load_config()
    model, points = frozen_model(cfg)
    level = cfg["sting"]["cluster_level"]
    efficiency = pd.read_csv(EFFICIENCY)
    table = pd.concat(
        [
            level_table(model),
            cell_examples(model, level),
            confidence_table(model, points, level),
            growth_table(efficiency),
            merge_invariants(model),
            pruning_recall(model, points, level),
            step_growth(efficiency),
        ],
        ignore_index=True,
    )
    table.to_csv(OUT_ANATOMY, index=False, encoding="utf-8-sig")
    levels = table.loc[table["section"].eq("level_stats")]
    trade = table.loc[table["section"].eq("confidence_tradeoff")]
    growth = table.loc[table["section"].eq("growth_order")]
    print(f"Đã ghi {OUT_ANATOMY.relative_to(ROOT)} ({len(table)} dòng).")
    for row in levels.itertuples():
        print(
            f"Tầng {row.level} ({row.side}×{row.side}): {row.cells_with_points} ô có điểm, "
            f"{row.dense_cells} ô dày, {row.points_in_dense} điểm trong ô dày, {row.empty_cells} ô rỗng."
        )
    for box, frame in trade.groupby("box", sort=False):
        visits = ", ".join(f"{row.confidence:.2f}→{row.visited_cells}" for row in frame.itertuples())
        print(f"{box}: ô thăm theo độ tin cậy {visits}; đúng số quét ở confidence=1: {bool(frame['exact_match'].iloc[-1])}.")
    for row in growth.itertuples():
        print(
            f"{row.algorithm}: góc log–log {row.slope:.3f} (R² {row.r2:.3f}) trên {row.n_sizes} cỡ mẫu; "
            f"góc dải từ 10⁴ điểm: {row.slope_tail:.3f}."
        )
    for row in table.loc[table["section"].eq("merge_invariants")].itertuples():
        print(
            f"Tầng {row.level}: gộp {row.parents_checked} ô cha từ ô con, lệch lớn nhất "
            f"count={row.max_count_diff}, mean={row.max_mean_diff:.2e}, std={row.max_std_diff:.2e}."
        )
    for row in table.loc[table["section"].eq("pruning_recall")].itertuples():
        print(
            f"confidence {row.confidence:.2f}: recall trung bình {row.mean_recall:.3f} "
            f"(thấp nhất {row.min_recall:.3f}), đạt {row.mean_share_of_conf1:.3f} mức trần hình học, "
            f"ô thăm trung bình {row.mean_visited:.1f} trên {row.n_boxes} hộp."
        )
    for row in table.loc[table["section"].eq("step_growth")].itertuples():
        print(f"STING {row.step}: góc toàn dải {row.slope:.3f}, góc dải từ 10⁴ điểm {row.slope_tail:.3f}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
