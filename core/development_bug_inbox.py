from __future__ import annotations

from pathlib import Path


def development_bug_inbox(app_root: str | Path) -> Path:
    """Private-checkout destination; this module is excluded from public source/package manifests."""
    return Path(app_root) / ".codex-bug-inbox"
