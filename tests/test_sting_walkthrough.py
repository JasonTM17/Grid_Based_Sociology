"""Cross-check the worked STING examples in the submitted files."""
import json
from pathlib import Path

import pytest
from docx import Document
from pptx import Presentation

from scripts.analysis.sting_walkthrough import walkthrough_evidence

ROOT = Path(__file__).resolve().parents[1]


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
    dfs = " ".join(sh.text for sh in deck.slides[2].shapes if sh.has_text_frame)
    for path in ("(0, 2) → (1, 2)", "(2, 0) → (2, 1)"):
        assert path in dfs
        start, end = path.split(" → ")
        assert start in body and end in body
    shapes = deck.slides[8].shapes
    tables = [[[cell.text for cell in row.cells] for row in sh.table.rows] for sh in shapes if sh.has_table]
    assert evidence["detail"] in tables
    visible = " ".join(sh.text for sh in shapes if sh.has_text_frame)
    visible += " " + " ".join(cell for table in tables for row in table for cell in row)
    for term in (*evidence["links"], "39,145", "2,700", "187,027"):
        assert term in body and term in visible
    assert "71/200" in visible
