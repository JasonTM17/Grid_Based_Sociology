"""Cross-check the worked STING examples in the submitted files."""
import json
from pathlib import Path

import numpy as np
import pytest
from docx import Document
from pptx import Presentation

from scripts.analysis.sting_walkthrough import walkthrough_evidence
from scripts.analysis import sting_walkthrough as walk
from sting import STING

ROOT = Path(__file__).resolve().parents[1]


def test_diagonal_experiment_preserves_the_reference_partition():
    points = np.repeat([[0., 0.], [1., 1.]], 5, axis=0)
    grid = STING(n_levels=3, factor=2, min_count=5).fit(
        np.vstack([points, [3., 3.]])
    )
    labels = grid.cluster(level=2, connectivity=1)
    ids, links, merged = walk.connectivity(grid)
    assert links == [((0, 0), (1, 1))] and merged == 1
    assert grid.label_of_ == ids and grid.n_clusters_ == 2
    np.testing.assert_array_equal(grid.predict(points), labels[:len(points)])


@pytest.mark.parametrize("level", [0, 1, 2])
def test_refinement_matches_direct_count_on_closed_edges_and_empty_boxes(level):
    points = np.array([[0., 0.], [.5, .5], [.5, .5], [.55, .55], [.6, .52], [1., 1.]])
    model = STING(n_levels=3, factor=2).fit(points)
    index = walk.BoundaryCounter(model, points, level)
    assert index.count([(0, 1), (0, 1)]) == (len(points), 0)
    assert index.count([(2, 3), (2, 3)]) == (0, 0)
    for lo, hi in [(0, .5), (.5, .5), (.5, 1), (.51, .54), (.55, .6), (1, 1)]:
        count, checked = index.count([(lo, hi)] * 2)
        assert count == sum(lo <= x <= hi and lo <= y <= hi for x, y in points)
        assert 0 <= checked <= len(points)
    with pytest.raises(ValueError):
        index.count([(0, 1), (.7, .6)])
    with pytest.raises(ValueError):
        index.count([(0, 1), (np.nan, 1)])


def test_refinement_rechecks_only_ambiguous_points_on_the_reference_grid():
    model, points = walk.frozen_model(walk.load_config())
    index = walk.BoundaryCounter(model, points)
    assert index.count(walk.cell_aligned_box(model, 2, 6.5, 10.5)) == (190, 166)
    with pytest.raises(ValueError):
        walk.BoundaryCounter(model, points[::-1])
    # Lượt kiểm độc lập, không chọn hộp theo số điểm.
    rng = np.random.default_rng(2024)
    for _ in range(100):
        bounds = np.sort(rng.uniform(-4, 4, (2, 2)), axis=1)
        expected = sum(all(lo <= x <= hi for x, (lo, hi) in zip(p, bounds, strict=True)) for p in points)
        assert index.count(bounds)[0] == expected


def notebook(suffix):
    path = ROOT / "notebooks" / f"Nhom15_STING_PAPI{suffix}.ipynb"
    return [c for c in json.loads(path.read_bytes())["cells"] if c["cell_type"] == "code"]


@pytest.mark.parametrize("suffix", ["", "_MoRong"])
def test_analysis_steps_are_short_and_executed(suffix):
    for cell in notebook(suffix):
        source = "".join(cell["source"])
        assert len(source.splitlines()) <= 75, source.splitlines()[0]
        assert cell["execution_count"] and cell["outputs"]
        assert all(out["output_type"] != "error" for out in cell["outputs"])


def test_dfs_and_real_grid_examples_match_deliverables():
    evidence = walkthrough_evidence()
    assert evidence["links"] == ["(5, 6) ↔ (6, 7)", "(6, 4) ↔ (7, 5)"]
    assert (evidence["exact"], evidence["whole"]) == (190, 108)
    assert evidence["estimate"] == pytest.approx(187.026529, abs=1e-6)
    assert (evidence["n"], evidence["over"], evidence["worse"]) == (200, 71, 3)
    assert evidence["mae_whole"] == pytest.approx(39.145)
    assert evidence["mae_est"] == pytest.approx(2.699745, abs=1e-6)

    deck = Presentation(ROOT / "slides/Nhom15_STING_PAPI.pptx")
    report = Document(ROOT / "reports/Nhom15_BaoCao_STING_PAPI.docx")
    body = " ".join(p.text for p in report.paragraphs)
    # The worked 3 × 3 DFS trace remains in the report and main notebook.
    trace, = (p.text for p in report.paragraphs if "DFS lấy ô (0, 2)" in p.text)
    path = ["(0, 2)", "(1, 2)", "(2, 0)", "(2, 1)"]
    positions = [trace.index(cell) for cell in path]
    assert positions == sorted(positions)
    example, = (c for c in notebook("") if "dfs_figure(counts_3x3, trace)" in "".join(c["source"]))
    assert any(out.get("data", {}).get("image/png") for out in example["outputs"])

    # Slide 3 now shows the actual fitted grid. PowerPoint rows run from top to bottom.
    shapes = deck.slides[2].shapes
    grid, = (sh.table for sh in shapes if sh.name == "reference-grid")
    colors = {
        sh.text: sh.text_frame.paragraphs[0].runs[0].font.color.rgb
        for sh in shapes if sh.name.startswith("grid-key-")
    }
    model, _ = walk.frozen_model(walk.load_config())
    ids, _, _ = walk.connectivity(model)
    assert len(grid.rows) == len(grid.columns) == 16
    assert len(ids) == 56 and len(set(colors.values())) == 3
    for row, line in enumerate(grid.rows):
        for x, cell in enumerate(line.cells):
            key = (x, 15 - row)
            stats = model.cells_[2].get(key)
            assert cell.text == (str(stats.count) if stats else "")
            color = cell.fill.fore_color.rgb
            if key in ids:
                assert color == colors[f"Cụm {ids[key]}"]
            else:
                assert color not in colors.values()

    shapes = deck.slides[8].shapes
    tables = [[[cell.text for cell in row.cells] for row in sh.table.rows] for sh in shapes if sh.has_table]
    assert evidence["detail"] in tables
    visible = " ".join(sh.text for sh in shapes if sh.has_text_frame)
    visible += " " + " ".join(cell for table in tables for row in table for cell in row)
    for term in (*evidence["links"], "39,145", "2,700", "187,027"):
        assert term in body and term in visible
    assert "71/200" in visible
