from __future__ import annotations

import configparser
import os
from pathlib import Path


def test_pytest_temporary_files_use_the_configured_root(tmp_path,pytestconfig):
    explicit=pytestconfig.getoption("basetemp")
    if explicit:
        expected=Path(explicit).resolve()
    else:
        expected=Path(os.environ["PYTEST_DEBUG_TEMPROOT"]).resolve()
        if os.environ.get("TAG_MANAGER_PYTEST_TEMP_USING_DEFAULT")=="1":
            repository_default=Path(__file__).resolve().parents[1]/"logs"/"pytest-temp"
            assert expected==repository_default.resolve()
    assert tmp_path.resolve().is_relative_to(expected)


def test_pytest_temp_root_stays_inside_windows_path_limit():
    """A deep checkout must not push pytest's numbered paths past MAX_PATH.

    Twenty-six acquisition tests used to fail with ENOENT because their signed
    ``.part`` leaf reached 265 characters beneath ``logs/pytest-temp``.
    """
    if os.name!="nt":
        return
    root=Path(os.environ["PYTEST_DEBUG_TEMPROOT"]).resolve()
    repository_default=(Path(__file__).resolve().parents[1]/"logs"/"pytest-temp").resolve()
    if len(str(repository_default))>90:
        assert root!=repository_default,"deep checkout must select the short fallback root"
    assert len(str(root))<=90,root


def test_pytest_ignores_disposable_release_exports():
    repository_root=Path(__file__).resolve().parents[1]
    parser=configparser.ConfigParser()
    parser.read(repository_root/"pytest.ini",encoding="utf-8")

    excluded_roots=set(parser["pytest"]["norecursedirs"].split())

    assert ".tmp" in excluded_roots
