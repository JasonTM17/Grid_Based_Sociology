"""Negative controls for the saved-notebook readiness gate."""

import copy
import json
import re
import runpy
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts.common.notebook_checks import notebook_issues

ROOT = Path(__file__).resolve().parents[1]
_HOST_PATH_RE = re.compile(r"(?:D:\\|C:\\Users|c:/msys64)", re.IGNORECASE)


def executed_notebook():
    return {"cells": [{
        "cell_type": "code", "source": "print('ok')", "execution_count": 1,
        "outputs": [{"output_type": "stream", "name": "stdout", "text": "ok\n"}],
    }]}


def test_complete_run_passes():
    assert not notebook_issues(executed_notebook())


def test_failed_preprocessing_execution_keeps_published_notebook(tmp_path, monkeypatch):
    from scripts.notebooks import gen_preprocessing_notebook as prep

    previous = tmp_path / "preprocessing.ipynb"
    previous.write_text("previous publication", encoding="utf-8")
    monkeypatch.setattr(prep, "OUT", previous)
    monkeypatch.setattr(prep, "_execute_and_check", lambda path: 1)

    assert prep.main() == 1
    assert previous.read_text(encoding="utf-8") == "previous publication"


@pytest.mark.parametrize("count", [None, 0, 7])
def test_outputs_without_a_complete_run_are_rejected(count):
    notebook = executed_notebook()
    notebook["cells"][0]["execution_count"] = count

    assert all(o["output_type"] != "error" for o in notebook["cells"][0]["outputs"])
    assert notebook_issues(notebook)


def test_out_of_order_run_is_rejected():
    notebook = executed_notebook()
    notebook["cells"].append(copy.deepcopy(notebook["cells"][0]))
    assert notebook_issues(notebook)


@pytest.mark.parametrize("outputs", [
    [],
    [{"output_type": "error", "ename": "ValueError"}],
    [{"output_type": "stream", "name": "stderr", "text": "warning"}],
])
def test_missing_or_failed_outputs_are_rejected(outputs):
    notebook = executed_notebook()
    notebook["cells"][0]["outputs"] = outputs
    assert notebook_issues(notebook)


def test_empty_notebook_is_rejected():
    assert notebook_issues({"cells": []})


def test_warning_suppression_is_rejected():
    notebook = executed_notebook()
    notebook["cells"][0]["source"] = 'warnings.filterwarnings("ignore")'
    assert notebook_issues(notebook)


@pytest.mark.parametrize("failure", ["appendix-execution", "publication", "contention"])
def test_unified_generator_preserves_published_notebook_on_failure(tmp_path, monkeypatch, failure):
    script = tmp_path / "scripts/notebooks/gen_final_analysis.py"
    script.parent.mkdir(parents=True)
    shutil.copy2(ROOT / "scripts/notebooks/gen_final_analysis.py", script)
    shutil.copytree(ROOT / "scripts/common", tmp_path / "scripts/common")
    for rel in ("data/processed", "models", "results"):
        shutil.copytree(ROOT / rel, tmp_path / rel)
    destination = tmp_path / "notebooks/Nhom15_STING_PAPI.ipynb"
    destination.parent.mkdir()
    original = (ROOT / "notebooks/Nhom15_STING_PAPI.ipynb").read_bytes()
    destination.write_bytes(original)
    appendix = destination.with_name("Nhom15_STING_PAPI_MoRong.ipynb")
    executed_appendix = (ROOT / "notebooks" / appendix.name).read_bytes()
    prior_appendix = b"previous-appendix"
    appendix.write_bytes(prior_appendix)
    image = tmp_path / "results/figs/papi_zscore_comparison.png"
    image.write_bytes(b"previous-image")

    def execute(argv, **kwargs):
        target = Path(argv[-1])
        if failure == "appendix-execution" and target.name == appendix.name:
            return subprocess.CompletedProcess(argv, 1, stdout="", stderr="kernel error")
        target.write_bytes(executed_appendix if target.name == appendix.name else original)
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(subprocess, "run", execute)
    namespace = runpy.run_path(str(script))
    if failure == "publication":
        replace_file = Path.replace

        def fail_notebook_replace(source, target):
            if target == destination:
                raise PermissionError("notebook locked")
            return replace_file(source, target)

        monkeypatch.setattr(Path, "replace", fail_notebook_replace)
        with pytest.raises(PermissionError, match="notebook locked"):
            namespace["main"]()
    elif failure == "contention":
        with namespace["_publication_lock"](destination):
            with pytest.raises(RuntimeError, match="khóa cập nhật"):
                namespace["main"]()
    else:
        assert namespace["main"]() == 1
    assert destination.read_bytes() == original
    assert appendix.read_bytes() == prior_appendix
    assert image.read_bytes() == b"previous-image"

    if failure == "contention":
        assert namespace["main"]() == 0
        assert appendix.read_bytes() == executed_appendix
        assert image.read_bytes() == (ROOT / "results/figs/papi_zscore_comparison.png").read_bytes()


def _has_host_path(value):
    """Scan decoded strings so the JSON newline after 'visited:' is not a drive separator."""
    if isinstance(value, str):
        return bool(_HOST_PATH_RE.search(value))
    if isinstance(value, dict):
        return any(_has_host_path(k) or _has_host_path(v) for k, v in value.items())
    if isinstance(value, list):
        return any(_has_host_path(v) for v in value)
    return False


def test_host_check_distinguishes_code_newlines_from_real_paths():
    notebook = executed_notebook()
    notebook["cells"][0]["source"] = ["if start in visited:\n", "    continue\n"]
    assert not _has_host_path(json.loads(json.dumps(notebook)))
    for path in (r"D:\notebooks\demo", r"C:\Users\example", "c:/msys64/tmp"):
        for section in ({"source": [path]}, {"outputs": [{"text": path}]}, {"metadata": {path: True}}):
            assert _has_host_path(json.loads(json.dumps({"cells": [section]})))


def test_repo_notebooks_are_clean_and_portable():
    """All tracked notebooks in notebooks/ must be cleanly executed without host paths."""
    paths = [
        p
        for p in sorted((ROOT / "notebooks").rglob("*.ipynb"))
        if ".ipynb_checkpoints" not in p.parts
    ]
    assert {p.name for p in paths} == {
        "Nhom15_STING_PAPI.ipynb",
        "Nhom15_STING_PAPI_MoRong.ipynb",
        "Nhom15_TienXuLy_PAPI.ipynb",
    }
    assert not (ROOT / "study").exists()
    for path in paths:
        notebook = json.loads(path.read_bytes())
        assert not _has_host_path(notebook), f"{path.relative_to(ROOT)} chứa đường dẫn host"
        issues = notebook_issues(notebook)
        assert not issues, f"{path.relative_to(ROOT)}: {issues}"
