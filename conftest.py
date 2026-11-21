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
if "PYTEST_DEBUG_TEMPROOT" not in os.environ:
    _REPOSITORY_TEMP_ROOT.mkdir(parents=True,exist_ok=True)
    os.environ["PYTEST_DEBUG_TEMPROOT"]=str(_REPOSITORY_TEMP_ROOT)
    os.environ["TAG_MANAGER_PYTEST_TEMP_USING_DEFAULT"]="1"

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
