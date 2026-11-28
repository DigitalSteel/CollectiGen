"""Small path guards shared by storage-role settings."""

from __future__ import annotations

import os
from pathlib import Path


def is_remote_path(path: str | Path) -> bool:
    """Return True for UNC paths and mapped Windows network drives."""
    value = str(path)
    if value.startswith("\\\\"):
        return True
    candidate = Path(path)
    if os.name != "nt" or not candidate.drive:
        return False
    try:
        import ctypes

        return int(ctypes.windll.kernel32.GetDriveTypeW(f"{candidate.drive}\\")) == 4
    except (AttributeError, OSError, TypeError, ValueError):
        return False


def assert_machine_local_storage(path: str | Path, label: str) -> None:
    """Reject a network destination before any settings are changed."""
    if is_remote_path(path):
        raise ValueError(f"{label} must use machine-local storage, not a network path.")
