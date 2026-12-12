"""Shared provincial statistics for the final Word report and PowerPoint deck."""
from pathlib import Path

import pandas as pd


def province_evidence(root: Path) -> dict:
    results = root / "results"
    labels = pd.read_csv(results / "predict_all_years.csv")
    history = labels[labels.year.le(2023)]
    profiles = []
    for label in (0, 1, 2, -1):
        group = history[history.pred_cluster.eq(label)]
        profiles.append([
            f"Cụm {label}" if label >= 0 else "Ngoài vùng dày",
            len(group), group.province_code.nunique(), group.year.nunique(), int(group.year.max()),
            *(f"{group[f].median():.3f}".replace(".", ",") for f in ["sd_4_2", "sd_6_1"]),
        ])

    pairs = labels[labels.year.eq(2023)].merge(
        labels[labels.year.eq(2024)], on="province_code", suffixes=("_23", "_24"), validate="1:1"
    )
    moves = []
    for start, end in ((2, 2), (2, -1), (-1, 2), (-1, -1)):
        group = pairs[pairs.pred_cluster_23.eq(start) & pairs.pred_cluster_24.eq(end)]
        diff = pd.DataFrame({f: group[f + "_24"] - group[f + "_23"] for f in ("sd_4_2", "sd_6_1")})
        moves.append([
            ("Cụm 2" if start == 2 else "Ngoài") + " → " + ("Cụm 2" if end == 2 else "Ngoài"),
            len(group), *(f"{v:+.3f}".replace(".", ",").replace("-", "−") for v in diff.median()),
            int(diff.gt(0).all(axis=1).sum()), int(diff.lt(0).all(axis=1).sum()),
        ])

    audit = pd.read_csv(results / "sting_stability_2024.csv").set_index("province_code", verify_integrity=True)
    valid = audit.dropna(subset=["reference_cluster"])
    observed = labels[labels.year.eq(2024)].set_index("province_code").pred_cluster
    pd.testing.assert_series_equal(valid.reference_cluster.sort_index(), observed.sort_index(),
                                   check_names=False, check_dtype=False)
    phases = valid.filter(regex="^phase_")
    inside = valid.reference_cluster.ge(0)
    changed = valid[inside.ne(valid.inside_without_history)]
    border = valid[valid.phases_inside.between(1, 15)].sort_values(
        ["phases_inside", "province_vi"], ascending=False
    )
    if (len(history) != 808 or len(pairs) != sum(m[1] for m in moves) or len(pairs) != 59
            or len(audit) != 63 or phases.shape != (61, 16) or not phases.isin([0, 1]).all().all()
            or not phases.sum(axis=1).eq(valid.phases_inside).all()
            or not phases["phase_0.00_0.00"].eq(inside).all()
            or not valid.inside_without_history.isin([0, 1]).all()
            or changed.province_vi.tolist() != ["Đồng Nai"]):
        raise ValueError("Kiểm tra lại mẫu và diễn giải độ nhạy của STING trước khi xuất tài liệu.")
    return {
        "profiles": profiles, "moves": moves,
        "always_in": int(valid.phases_inside.eq(16).sum()),
        "always_out": int(valid.phases_inside.eq(0).sum()),
        "from_in": int(border.reference_cluster.ge(0).sum()),
        "from_out": int(border.reference_cluster.lt(0).sum()),
        "kept": len(valid) - len(changed),
        "dong_nai": int(changed.phases_inside.iat[0]),
        "border": [[r.province_vi, int(r.phases_inside), r.reference_cluster >= 0]
                   for r in border.itertuples()],
    }
