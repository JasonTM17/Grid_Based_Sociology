"""Kiểm thử chỉ số đánh giá phân cụm, ablation và phần hiệu năng của STING.

Phần đầu là unit test thuần (không cần artifact). Các test ghi ``slow`` đọc panel
PAPI và đối chiếu với các bảng kết quả đã công bố.

Chạy: python -m pytest tests/test_cluster_evaluation.py -q
"""
from __future__ import annotations

import itertools
import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from sklearn.metrics import adjusted_rand_score, silhouette_samples  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

import sys  # noqa: E402

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.analysis import cluster_evaluation as ce  # noqa: E402
from scripts.common.cluster_evaluation import (  # noqa: E402
    MAX_PAIR_TABLE_POINTS,
    adjusted_rand_index,
    expected_rand_index,
    median_time,
    overall_silhouette,
    pair_agreement,
    pair_table,
    rand_index,
    silhouette_by_cluster,
    silhouette_figure,
    silhouette_terms,
)

RNG = np.random.default_rng(2026)


def _random_partitions(count: int, max_points: int = 40) -> list[tuple[np.ndarray, np.ndarray]]:
    cases = []
    for _ in range(count):
        n = int(RNG.integers(2, max_points))
        classes = int(RNG.integers(1, 5))
        clusters = int(RNG.integers(1, 6))
        cases.append((RNG.integers(0, classes, n), RNG.integers(-1, clusters, n)))
    return cases


def test_pair_agreement_matches_enumerating_every_pair():
    for true, pred in _random_partitions(150):
        counts = pair_agreement(true, pred)
        together = apart = 0
        for i, j in itertools.combinations(range(len(true)), 2):
            same_class, same_cluster = true[i] == true[j], pred[i] == pred[j]
            together += same_class and same_cluster
            apart += (not same_class) and (not same_cluster)
        total = len(true) * (len(true) - 1) // 2
        assert counts == {
            "pairs": total, "together": together, "apart": apart,
            "disagree": total - together - apart,
        }


def test_pair_table_lists_each_pair_once_with_matching_verdicts():
    true = np.array([0, 0, 0, 1, 1, 2])
    pred = np.array([0, 1, 1, 1, 2, 2])
    table = pair_table(true, pred)
    assert len(table) == 15
    assert set(zip(table["first"], table["second"], strict=True)) == set(itertools.combinations(range(6), 2))
    counts = pair_agreement(true, pred)
    assert int(table["agree"].sum()) == counts["together"] + counts["apart"]


def test_pair_table_rejects_large_inputs():
    labels = np.zeros(MAX_PAIR_TABLE_POINTS + 1, dtype=int)
    with pytest.raises(ValueError, match="tối đa"):
        pair_table(labels, labels)


def test_adjusted_rand_index_matches_sklearn_including_degenerate_cases():
    cases = _random_partitions(200)
    cases += [
        (np.zeros(5, dtype=int), np.zeros(5, dtype=int)),
        (np.arange(6), np.arange(6)),
        (np.zeros(6, dtype=int), np.arange(6)),
        (np.arange(6), np.zeros(6, dtype=int)),
        (np.array([-1, -1, 2, 2]), np.array([0, 0, 0, 1])),
    ]
    for true, pred in cases:
        np.testing.assert_allclose(adjusted_rand_index(true, pred), adjusted_rand_score(true, pred), rtol=0, atol=1e-12)


def test_ari_follows_rand_index_expected_and_maximum_formula():
    true = np.array([0, 0, 0, 1, 1, 2])
    pred = np.array([0, 1, 1, 1, 2, 2])
    rand = rand_index(true, pred)
    expected = expected_rand_index(true, pred)
    assert adjusted_rand_index(true, pred) == pytest.approx((rand - expected) / (1.0 - expected))


def test_rand_index_is_high_for_merging_everything_into_one_cluster():
    """Gộp tất cả vào một cụm cho RI khá cao nhưng ARI bằng 0: lý do cần hiệu chỉnh."""
    true = np.array([0] * 6 + [1] * 6)
    merged = np.zeros(12, dtype=int)
    assert rand_index(true, merged) == pytest.approx(30 / 66)
    assert adjusted_rand_index(true, merged) == pytest.approx(0.0)


def test_identical_partitions_share_ri_and_ari_of_one():
    true = np.array([0, 0, 1, 1, 2, -1, -1, 2])
    assert rand_index(true, true) == 1.0
    assert 0.0 < expected_rand_index(true, true) < 1.0
    assert adjusted_rand_index(true, true) == pytest.approx(1.0)


def test_mismatched_lengths_are_rejected():
    with pytest.raises(ValueError, match="cùng độ dài"):
        pair_agreement([0, 1, 2], [0, 1])
    with pytest.raises(ValueError, match="ít nhất 2 điểm"):
        adjusted_rand_index([0], [0])


def test_silhouette_terms_match_sklearn_for_every_point():
    points = RNG.normal(size=(45, 3))
    labels = RNG.integers(0, 4, 45)
    expected = silhouette_samples(points, labels)
    for position in range(len(points)):
        _, _, value = silhouette_terms(points, labels, position)
        assert value == pytest.approx(expected[position], abs=1e-12)
    assert overall_silhouette(points, labels) == pytest.approx(expected.mean())


def test_silhouette_ignores_noise_and_rejects_a_single_cluster():
    points = np.array([[0.0, 0.0], [0.1, 0.0], [5.0, 5.0], [5.1, 5.0], [9.0, 9.0]])
    labels = np.array([0, 0, 1, 1, -1])
    table = silhouette_by_cluster(points, labels)
    assert table["n"].tolist() == [2, 2]
    assert table["n_negative"].tolist() == [0, 0]
    with pytest.raises(ValueError, match="ít nhất 3 điểm"):
        silhouette_by_cluster(points, np.array([0, 0, 0, 0, -1]))
    with pytest.raises(ValueError, match="chỉ nhận điểm đã vào cụm"):
        silhouette_terms(points, labels, 4)


def test_median_time_runs_warmup_and_repeats_then_reports_ordered_statistics():
    calls = []

    def work():
        calls.append(1)

    timing = median_time(work, repeats=5, warmup=2)
    assert len(calls) == 7
    assert set(timing) == {"median", "min", "max"}
    assert 0.0 < timing["min"] <= timing["median"] <= timing["max"]
    with pytest.raises(ValueError, match="repeats"):
        median_time(lambda: None, repeats=0)


def test_silhouette_figure_draws_one_panel_per_part():
    points = RNG.normal(size=(30, 2))
    labels = np.array([0] * 10 + [1] * 20)
    figure = silhouette_figure(
        [("A", points[:, 0], labels), ("B", points[:, 1], labels)], xlabel="s(i)",
    )
    assert len(figure.axes) == 2
    assert figure.axes[0].get_xlabel() == "s(i)"
    matplotlib.pyplot.close(figure)


def test_scaled_sample_keeps_base_and_stays_finite():
    base = RNG.normal(size=(50, 2))
    assert ce.scaled_sample(50, base, RNG) is base
    grown = ce.scaled_sample(500, base, RNG)
    assert grown.shape == (500, 2) and np.isfinite(grown).all()
    assert not np.shares_memory(grown, base)


def test_label_crosstab_keeps_noise_as_a_label_and_skips_the_reference():
    reference = np.array([0, 0, 1, -1, -1, 2])
    table = ce.label_crosstab({ce.STING_NAME: reference, "A": np.array([0, 1, 0, -1, -1, 0])})
    assert table.values.tolist() == [
        ["A", -1, -1, 2],
        ["A", 0, 0, 1],
        ["A", 0, 1, 1],
        ["A", 1, 0, 1],
        ["A", 2, 0, 1],
    ]


@pytest.fixture(scope="module")
def evaluation():
    cfg = ce.load_config()
    feats, scaler, points, holdout = ce.reference_frames(ce.load_panel(), cfg)
    metrics, cluster_silhouette, partitions = ce.run_metrics(cfg, points)
    return cfg, points, holdout, metrics, cluster_silhouette, partitions


@pytest.mark.slow
def test_reference_frames_match_the_frozen_sample_sizes(evaluation):
    cfg, points, holdout, *_ = evaluation
    assert cfg["sting"] == {"n_levels": 3, "factor": 4, "min_count": 5, "cluster_level": 2, "connectivity": 1}
    assert points.shape == (808, 2) and holdout.shape == (61, 2)
    assert abs(points.mean()) < 1e-12 and abs(points.std() - 1.0) < 1e-12


@pytest.mark.slow
def test_metrics_agree_with_the_published_comparison_table(evaluation):
    _, points, _, metrics, *_ = evaluation
    published = pd.read_csv(ROOT / "results/metrics.csv")
    published = published.loc[published["scope"].eq("pooled 2011-2023") & published["silhouette"].notna()]
    names = {
        "STING (frozen)": ce.STING_NAME, ce.DBSCAN_NAME.replace("DBSCAN", "DBSCAN"): ce.DBSCAN_NAME,
        **{f"k-means k={k}": f"K-Means k={k}" for k in (2, 3, 4, 5)},
        "DBSCAN eps=0.2": ce.DBSCAN_NAME,
    }
    for row in published.itertuples():
        mine = metrics.loc[metrics["method"] == names[row.method]].iloc[0]
        assert round(float(mine["silhouette"]), 3) == row.silhouette
        assert round(float(mine["davies_bouldin"]), 3) == row.davies_bouldin
        assert round(float(mine["calinski_harabasz"]), 1) == row.calinski_harabasz
        if not pd.isna(row.ari_vs_sting):
            assert round(float(mine["ari_vs_sting"]), 3) == row.ari_vs_sting
    sting = metrics.loc[metrics["method"] == ce.STING_NAME].iloc[0]
    assert sting["cluster_sizes"] == "[629, 16, 5]" and int(sting["n_noise"]) == 158
    assert sting["ari_vs_sting"] == 1.0 and sting["nmi_vs_sting"] == 1.0
    assert int(sting["pairs_together"] + sting["pairs_apart"] + sting["pairs_disagree"]) == 808 * 807 // 2


@pytest.mark.slow
def test_raw_rand_index_never_falls_below_its_expectation_by_more_than_ari(evaluation):
    """ARI phải nằm trong [-1, 1] và cùng thứ tự với RI sau khi trừ phần kỳ vọng."""
    _, _, _, metrics, *_ = evaluation
    others = metrics.loc[~metrics["method"].eq(ce.STING_NAME)]
    assert others["ari_vs_sting"].between(-1.0, 1.0).all()
    assert others["nmi_vs_sting"].between(0.0, 1.0).all()
    assert (others["expected_rand_index"] < others["rand_index"]).all()
    np.testing.assert_allclose(
        others["ari_vs_sting"],
        (others["rand_index"] - others["expected_rand_index"]) / (1.0 - others["expected_rand_index"]),
        rtol=0, atol=1e-12,
    )


@pytest.mark.slow
def test_silhouette_by_cluster_sums_to_the_clustered_points(evaluation):
    _, _, _, metrics, cluster_silhouette, partitions = evaluation
    for name, labels in partitions.items():
        table = cluster_silhouette.loc[cluster_silhouette["method"] == name]
        assert int(table["n"].sum()) == int((labels >= 0).sum())
        assert len(table) == len(np.unique(labels[labels >= 0]))
        overall = float((table["n"] * table["mean"]).sum() / table["n"].sum())
        assert overall == pytest.approx(float(metrics.loc[metrics["method"] == name, "silhouette"].iat[0]))


@pytest.mark.slow
def test_ablation_changes_one_component_at_a_time(evaluation):
    cfg, points, holdout, *_ = evaluation
    ablation = ce.run_ablation(cfg, points, holdout)
    baseline = ablation.loc[ablation["is_baseline"]].iloc[0]
    assert len(ablation) == len(ce.ABLATION_VARIANTS) and int(ablation["is_baseline"].sum()) == 1
    assert baseline["n_clusters"] == 3 and baseline["n_dense_cells"] == 56 and baseline["ari_vs_full"] == 1.0
    assert baseline["holdout_in_cluster"] == 48 and baseline["holdout_status_kept"] == 61
    varied_columns = ("grid_side", "min_count", "connectivity", "significance_z")
    for row in ablation.loc[~ablation["is_baseline"]].itertuples():
        changed = [
            column for column in varied_columns
            if not (pd.isna(getattr(row, column)) and pd.isna(baseline[column]))
            and getattr(row, column) != baseline[column]
        ]
        assert len(changed) == 1, f"{row.component} đổi nhiều hơn một thành phần: {changed}"


@pytest.mark.slow
def test_ablation_matches_the_earlier_sweeps(evaluation):
    cfg, points, holdout, *_ = evaluation
    ablation = ce.run_ablation(cfg, points, holdout).set_index("option")

    deep = pd.read_csv(ROOT / "results/sting_2d_deep_dive.csv")
    sweep = deep.loc[deep["section"].eq("connectivity_mc_sweep")]
    for min_count, option in ((3, "3 điểm"), (4, "4 điểm"), (6, "6 điểm"), (7, "7 điểm"), (8, "8 điểm")):
        earlier = sweep.loc[sweep["param_or_model"] == f"mc={min_count}, conn=1 (4-huong)"].iloc[0]
        mine = ablation.loc[option]
        assert int(mine["n_clusters"]) == int(earlier["k_or_dense"])
        assert mine["noise_ratio"] == pytest.approx(earlier["metric_3"], abs=1e-12)
        assert mine["holdout_coverage"] == pytest.approx(earlier["metric_2"], abs=1e-12)
        assert mine["ari_vs_full"] == pytest.approx(earlier["metric_1"], abs=1e-12)
    earlier = sweep.loc[sweep["param_or_model"] == "mc=5, conn=2 (8-huong)"].iloc[0]
    mine = ablation.loc["Kề 8 hướng (thêm ô chạm góc)"]
    assert int(mine["n_clusters"]) == int(earlier["k_or_dense"]) == 1
    assert mine["ari_vs_full"] == pytest.approx(earlier["metric_1"], abs=1e-12)
    assert int(mine["train_status_changed"]) == 0

    rigor = pd.read_csv(ROOT / "results/rigor_regime_and_sting_bench.csv")
    earlier = rigor.loc[
        rigor["section"].eq("significance_z_sweep") & rigor["window_or_param"].eq("2.0")
    ].iloc[0]
    mine = ablation.loc["Bật với z = 2,0"]
    assert int(mine["n_dense_cells"]) == int(earlier["mae"]) == 47
    assert int(mine["n_clusters"]) == int(earlier["k_or_dense"])
    assert mine["noise_ratio"] == pytest.approx(earlier["noise_or_pruned"], abs=1e-12)
    assert mine["holdout_coverage"] == pytest.approx(earlier["coverage"], abs=1e-12)


@pytest.mark.slow
def test_connectivity_only_merges_clusters_and_never_moves_points_out(evaluation):
    cfg, points, holdout, *_ = evaluation
    ablation = ce.run_ablation(cfg, points, holdout).set_index("option")
    merged = ablation.loc["Kề 8 hướng (thêm ô chạm góc)"]
    baseline = ablation.loc[ce.ABLATION_VARIANTS[0][1]]
    assert merged["noise_ratio"] == pytest.approx(baseline["noise_ratio"])
    assert merged["cluster_sizes"] == "[650]"


@pytest.mark.slow
def test_efficiency_runs_every_algorithm_and_sums_the_steps(evaluation):
    cfg, points, *_ = evaluation
    efficiency = ce.run_efficiency(cfg, points, sizes=(808, 1_000))
    assert efficiency["algorithm"].iat[0] == "Môi trường đo" and "scikit-learn" in efficiency["step"].iat[0]
    timed = efficiency.loc[efficiency["algorithm"].ne("Môi trường đo")]
    assert (timed["seconds_median"] > 0).all() and (timed["repeats"] >= 1).all()
    assert set(timed.loc[timed["n"].eq(808), "algorithm"]) == {"STING", "K-Means k=3", "DBSCAN"}
    for n in (808, 1_000):
        sting = timed.loc[timed["algorithm"].eq("STING") & timed["n"].eq(n)].set_index("step")
        total = sting.loc["Tổng: fit + cluster", "seconds_median"]
        assert total == pytest.approx(sting.loc["Dựng lưới (fit)", "seconds_median"] + sting.loc["Tạo cụm (cluster)", "seconds_median"])


@pytest.mark.slow
def test_cell_aligned_query_answers_the_same_as_scanning_points(evaluation):
    cfg, points, *_ = evaluation
    query = ce.run_query_benchmark(cfg, points, sizes=(808, 2_000))
    assert (query["count"] == query["scanned_count"]).all()
    full = query.loc[query["box"].eq("Toàn lưới")].groupby("n")["count"].first()
    assert full.to_dict() == {808: 808, 2000: 2000}
    rect_rows = query.loc[query["method"].eq("Quét ô (query_rect)")]
    assert rect_rows["visited_cells"].isna().all()
    top_down = query.loc[query["method"].str.contains("trên xuống")]
    assert (top_down["visited_cells"] <= top_down["populated_cells"]).all()


@pytest.mark.slow
def test_saved_evaluation_artifacts_exist():
    for relative in (
        "results/cluster_evaluation_metrics.csv",
        "results/cluster_silhouette_by_cluster.csv",
        "results/cluster_label_crosstab.csv",
        "results/sting_ablation.csv",
        "results/sting_efficiency.csv",
        "results/sting_query_benchmark.csv",
        "results/cluster_evaluation.md",
        "results/figs/cluster_evaluation.png",
    ):
        path = ROOT / relative
        assert path.is_file() and path.stat().st_size > 0, f"Thiếu hoặc rỗng: {relative}"
    saved = pd.read_csv(ROOT / "results/cluster_evaluation_metrics.csv")
    assert set(saved["method"]) == {
        ce.STING_NAME, ce.DBSCAN_NAME, "K-Means k=2", "K-Means k=3", "K-Means k=4", "K-Means k=5",
    }
    efficiency = pd.read_csv(ROOT / "results/sting_efficiency.csv")
    totals = efficiency.loc[efficiency["step"].str.startswith("Tổng")]
    assert set(totals["n"]) == set(ce.SIZES)
    assert not ((totals["algorithm"] == "DBSCAN") & (totals["n"] > ce.DBSCAN_MAX_N)).any()


@pytest.mark.slow
def test_label_crosstab_counts_every_point_once(evaluation):
    _, points, _, _, _, partitions = evaluation
    table = ce.label_crosstab(partitions)
    saved = pd.read_csv(ROOT / "results/cluster_label_crosstab.csv")
    pd.testing.assert_frame_equal(table, saved)
    reference = partitions[ce.STING_NAME]
    assert set(table["method"]) == set(partitions) - {ce.STING_NAME}
    for name, labels in partitions.items():
        if name == ce.STING_NAME:
            continue
        part = table.loc[table["method"].eq(name)]
        assert int(part["n"].sum()) == len(reference)
        # Mỗi ô của bảng chéo phải đúng bằng số điểm mang đồng thời hai nhãn.
        for row in part.itertuples():
            assert row.n == int(((reference == row.sting_label) & (labels == row.label)).sum())
    assert points.shape[0] == len(reference)


@pytest.mark.slow
def test_excel_sync_adds_sheets_and_table_of_contents_rows(tmp_path):
    source = ROOT / "results/KetQua_STING_PAPI.xlsx"
    if not source.is_file():
        pytest.skip("Thiếu results/KetQua_STING_PAPI.xlsx")
    import openpyxl

    workbook = tmp_path / "KetQua_STING_PAPI.xlsx"
    shutil.copyfile(source, workbook)
    frame = pd.DataFrame({"method": ["a", "b"], "value": [1.5, np.nan]})
    ce.update_excel_workbook(
        [{"csv": "probe_new_table.csv", "sheet": "Probe đánh giá", "table": "PapiProbeEvaluation",
          "title": "Kiểm thử", "subtitle": "Kiểm thử", "note": "Kiểm thử", "group": "Nhóm",
          "description": "Mô tả", "frame": frame}],
        workbook,
    )
    wb = openpyxl.load_workbook(workbook)
    try:
        assert "Probe đánh giá" in wb.sheetnames
        ws = wb["Probe đánh giá"]
        assert ws.freeze_panes == "A6" and "PapiProbeEvaluation" in ws.tables
        assert ws.cell(6, 1).value == "a" and ws.cell(7, 2).value is None
        toc = wb["Mục lục"]
        rows = [r for r in range(6, toc.max_row + 1) if toc.cell(r, 6).value == "probe_new_table.csv"]
        assert len(rows) == 1
        assert "#'Probe đánh giá'!A2" in toc.cell(rows[0], 2).value
    finally:
        wb.close()
