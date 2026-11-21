from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tools.documentation_archival import apply_archive_plan, build_archive_plan


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "bug_backlog_status.py"
SPEC = importlib.util.spec_from_file_location("bug_backlog_status", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
module = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = module
SPEC.loader.exec_module(module)


def _write_backlog(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "BUG_BACKLOG.md"
    path.write_text(body.strip() + "\n", encoding="utf-8")
    return path


def test_current_backlog_has_consistent_explicit_statuses():
    # A tracked open report is valid project state. Release readiness belongs
    # to the roadmap/release gate; this structural check must not pressure an
    # agent to mark unverified work resolved merely to make pytest pass.
    audit = module.audit_backlog(
        ROOT / "docs" / "BUG_BACKLOG.md",require_all_status=True,
        manifest_path=ROOT / "docs" / "history" / "index.json",root=ROOT,
    )

    assert not audit.errors
    assert audit.entries
    assert not audit.missing_resolved_status
    assert all(entry.status in module.KNOWN_STATUSES for entry in audit.entries)


def test_audit_rejects_missing_unknown_and_contradictory_open_statuses(tmp_path):
    path = _write_backlog(
        tmp_path,
        """
## Open findings

### BUG-001 — Missing status

No explicit status.

### BUG-002 — Unknown status

- **Status:** Maybe

### BUG-003 — Contradictory status

- **Status:** Resolved
""",
    )

    audit = module.audit_backlog(path)

    assert audit.errors == (
        "BUG-001 is open but has no Status field",
        "BUG-002 has unknown status 'Maybe'",
        "BUG-003 is in an open section but is Resolved",
    )


def test_audit_rejects_duplicate_ids_and_multiple_status_fields(tmp_path):
    duplicate = _write_backlog(
        tmp_path,
        """
## Open findings
### BUG-001 — First
- **Status:** Open
### BUG-001 — Duplicate
- **Status:** Open
""",
    )
    with pytest.raises(module.BacklogFormatError, match="Duplicate bug ID"):
        module.audit_backlog(duplicate)

    multiple = _write_backlog(
        tmp_path,
        """
## Open findings
### BUG-001 — Multiple states
- **Status:** Open
- **Status:** Fixed — awaiting verification
""",
    )
    with pytest.raises(module.BacklogFormatError, match="more than one"):
        module.audit_backlog(multiple)


def test_strict_mode_reports_unmigrated_resolved_status_and_cli_is_json(tmp_path):
    path = _write_backlog(
        tmp_path,
        """
## Recently resolved findings
### BUG-001 — Legacy resolved record
Resolved before explicit statuses were required.
## Open findings
### BUG-002 — Current open record
- **Status:** Open
""",
    )
    ordinary = module.audit_backlog(path)
    strict = module.audit_backlog(path, require_all_status=True)

    assert not ordinary.errors
    assert ordinary.missing_resolved_status == ("BUG-001",)
    assert strict.errors == (
        "BUG-001 is resolved but has no Status field",
    )

    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--backlog", str(path)],
        check=True,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    report = json.loads(completed.stdout)
    assert report["status"] == "passed"
    assert report["open_ids"] == ["BUG-002"]
    assert report["missing_resolved_status"] == ["BUG-001"]


def test_archive_route_hash_and_reopened_placement_are_validated(tmp_path):
    root = tmp_path
    backlog = root / "docs" / "BUG_BACKLOG.md"
    backlog.parent.mkdir(parents=True)
    backlog.write_text(
        """# Bugs

## Resolved findings

### BUG-001 — Resolved once

- **Status:** Resolved
- **Disposition:** Corrected with synthetic evidence.
- **Verification:** Historical detail.
""",
        encoding="utf-8",
    )
    manifest = root / "docs" / "history" / "index.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(
        '{\n  "entries": [],\n  "schema_version": 1\n}\n',
        encoding="utf-8",
        newline="\n",
    )
    disposition = "- **Disposition:** Corrected with synthetic evidence."
    heading = "### BUG-001 — Resolved once"
    status = "- **Status:** Resolved"
    request = {
        "schema_version": 1,
        "cohort": "bug-test",
        "archive_date": "2026-08-28",
        "records": [
            {
                "kind": "bug",
                "stable_id": "BUG-001",
                "source_file": "docs/BUG_BACKLOG.md",
                "source_anchor": "bug-001-resolved-once",
                "archive_file": "docs/history/bugs/bug-test.md",
                "archive_anchor": "bug-001-history",
                "live_stub": (
                    "### BUG-001 — Resolved once\n\n"
                    "- **Status:** Resolved\n"
                    f"{disposition}\n"
                    "- **Archived history:** [Full record]"
                    "(history/bugs/bug-test.md#bug-001-history).\n"
                ),
                "contains_local_only_data": False,
                "semantic_review": {
                    "reviewed": True,
                    "retained": [heading, status, disposition],
                    "archived": ["- **Verification:** Historical detail."],
                    "rewritten": [],
                    "active_requirements": [],
                },
            }
        ],
    }
    plan = build_archive_plan(root, request, manifest_path=manifest)
    apply_archive_plan(root, plan)

    resolved = module.audit_backlog(backlog, manifest_path=manifest, root=root)
    assert not resolved.errors

    backlog.write_text(
        """# Bugs

## Open findings

### BUG-001 — Resolved once

- **Status:** Open
- **Archived history:** [Full record](history/bugs/bug-test.md#bug-001-history).
- **Observed:** A distinct recurrence is under review.
""",
        encoding="utf-8",
    )
    reopened = module.audit_backlog(backlog, manifest_path=manifest, root=root)
    assert not reopened.errors
    assert reopened.open_ids == ("BUG-001",)

    backlog.write_text(
        backlog.read_text(encoding="utf-8").replace(
            "Archived history", "Prior record"
        ),
        encoding="utf-8",
    )
    broken = module.audit_backlog(backlog, manifest_path=manifest, root=root)
    assert "Reopened bug must retain an Archived history link: BUG-001" in broken.errors


def test_archive_route_rejects_wrong_hash(tmp_path):
    root = tmp_path
    backlog = root / "docs" / "BUG_BACKLOG.md"
    backlog.parent.mkdir(parents=True)
    backlog.write_text(
        """# Bugs

## Resolved findings

### BUG-001 — Resolved once
- **Status:** Resolved
- **Verification:** Historical detail.
""",
        encoding="utf-8",
    )
    manifest = root / "docs" / "history" / "index.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(
        '{\n  "entries": [],\n  "schema_version": 1\n}\n',
        encoding="utf-8",
        newline="\n",
    )
    request = {
        "schema_version": 1,
        "cohort": "bug-test",
        "archive_date": "2026-08-28",
        "records": [
            {
                "kind": "bug",
                "stable_id": "BUG-001",
                "source_file": "docs/BUG_BACKLOG.md",
                "source_anchor": "bug-001-resolved-once",
                "archive_file": "docs/history/bugs/bug-test.md",
                "archive_anchor": "bug-001-history",
                "live_stub": (
                    "### BUG-001 — Resolved once\n"
                    "- **Status:** Resolved\n"
                    "- **Archived history:** [Full record]"
                    "(history/bugs/bug-test.md#bug-001-history).\n"
                ),
                "contains_local_only_data": False,
                "semantic_review": {
                    "reviewed": True,
                    "retained": [
                        "### BUG-001 — Resolved once",
                        "- **Status:** Resolved",
                    ],
                    "archived": ["- **Verification:** Historical detail."],
                    "rewritten": [],
                    "active_requirements": [],
                },
            }
        ],
    }
    plan = build_archive_plan(root, request, manifest_path=manifest)
    apply_archive_plan(root, plan)
    archive = root / "docs" / "history" / "bugs" / "bug-test.md"
    archive.write_bytes(archive.read_bytes().replace(b"Resolved once", b"Resolved ever", 1))

    audit = module.audit_backlog(backlog, manifest_path=manifest, root=root)

    assert any("hash is wrong" in error for error in audit.errors)
