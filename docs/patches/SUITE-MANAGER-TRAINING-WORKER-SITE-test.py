import ast
import importlib
from pathlib import Path
from types import SimpleNamespace

import pytest
from core import training_source_io


def worker_site():
    source = Path(training_source_io.__file__).resolve().parents[1] / "tools/training_dataset_profile_worker.py"
    tree = ast.parse(source.read_bytes(), filename=str(source))
    function = next(node for node in tree.body
                    if isinstance(node, ast.FunctionDef) and node.name == "_worker_site")
    # Import only the pure path function. The worker's process protocol is not run.
    scope = dict(Path=Path, importlib=importlib, package=SimpleNamespace(__name__="core"))
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), "exec"), scope)
    return scope["_worker_site"]


@pytest.mark.parametrize("relative", ["Scripts/python.exe", "python.exe"])
def test_worker_site_accepts_only_expected_layout(tmp_path, relative):
    site = tmp_path / "Lib" / "site-packages"
    site.mkdir(parents=True)
    assert worker_site()(tmp_path / relative) == site


def test_worker_site_refuses_missing_or_non_python_path(tmp_path):
    wrong_site = tmp_path / "other" / "Lib" / "site-packages"
    wrong_site.mkdir(parents=True)
    with pytest.raises(ValueError, match="package site is missing"):
        worker_site()(tmp_path / "python.exe")
    with pytest.raises(ValueError, match="exact Windows worker Python"):
        worker_site()(tmp_path / "CollectiGenManager.exe")
    with pytest.raises(ValueError, match="exact Windows worker Python"):
        worker_site()("python.exe")
