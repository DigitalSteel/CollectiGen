"""Repository-wide pytest configuration."""

from __future__ import annotations

import os
from pathlib import Path
import shutil

import pytest


# Windows can leave the shared user temp root unreadable after interrupted or
# cross-environment runs. Pytest still supplies numbered-directory isolation,
# locking, and retention beneath this repository-local root. An explicit
# --basetemp or PYTEST_DEBUG_TEMPROOT remains authoritative.
_REPOSITORY_TEMP_ROOT=Path(__file__).resolve().parent/"logs"/"pytest-temp"

# Acquisition tests descend several numbered directories below that root and
# write signed ``.part`` artifacts at the bottom. In a deep checkout the leaf
# path passed the legacy Windows MAX_PATH limit (measured at 265 characters),
# so file writes failed with ENOENT and 26 tests failed while the product code
# was correct. Keep the documented root wherever it fits; use a short dedicated
# root when it does not. This changes only where temp files land, never the
# behavior under test.
_WINDOWS_MAX_PATH=260
_WINDOWS_PATH_RESERVE=170
def _temp_root_fits_windows_limit(root: Path) -> bool:
    return os.name!="nt" or len(str(root))+_WINDOWS_PATH_RESERVE<=_WINDOWS_MAX_PATH

if "PYTEST_DEBUG_TEMPROOT" not in os.environ:
    _temp_root=_REPOSITORY_TEMP_ROOT
    _using_repository_default=True
    if not _temp_root_fits_windows_limit(_temp_root):
        for _candidate in (
            Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"cgpytest",
            Path(_REPOSITORY_TEMP_ROOT.anchor)/"_cgpytest",
        ):
            try:
                _candidate.mkdir(parents=True,exist_ok=True)
            except OSError:
                continue
            if _temp_root_fits_windows_limit(_candidate):
                _temp_root=_candidate
                _using_repository_default=False
                break
    _temp_root.mkdir(parents=True,exist_ok=True)
    os.environ["PYTEST_DEBUG_TEMPROOT"]=str(_temp_root)
    os.environ["TAG_MANAGER_PYTEST_TEMP_USING_DEFAULT"]="1" if _using_repository_default else "0"

# Import-time application constants otherwise resolve pytest's default
# AppSettings/AppState instances to the live development profile. Keep the
# complete suite hermetic before any test module imports ``core``.
_PYTEST_PROFILE_ROOT=_REPOSITORY_TEMP_ROOT/f"isolated-profile-{os.getpid()}"
os.environ["TAG_MANAGER_PYTEST"]="1"
os.environ["TAG_MANAGER_PYTEST_USER_DATA_DIR"]=str(_PYTEST_PROFILE_ROOT/"user")
os.environ["TAG_MANAGER_PYTEST_CACHE_DIR"]=str(_PYTEST_PROFILE_ROOT/"cache")

# QApplication chooses its platform backend once per process. Select the
# headless backend before test collection can import PySide6 so module order
# cannot make later widget geometry depend on whichever test created the first
# application instance.
os.environ["QT_QPA_PLATFORM"]="offscreen"


def pytest_sessionfinish(session, exitstatus) -> None:
    """Remove only the exact synthetic profile allocated to this pytest process."""
    del session,exitstatus
    try:
        target=_PYTEST_PROFILE_ROOT.resolve()
        parent=_REPOSITORY_TEMP_ROOT.resolve()
        if target.parent==parent and target.name.startswith("isolated-profile-"):
            shutil.rmtree(target,ignore_errors=True)
    except OSError:
        pass


@pytest.fixture
def qt_test_scope():
    """Provide opt-in ownership and restoration for a Qt widget test."""
    from tools.qt_test_support import QtTestScope

    with QtTestScope() as scope:
        yield scope
