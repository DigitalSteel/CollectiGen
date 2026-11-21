from __future__ import annotations

import json
import hashlib
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from tools import documentation_archival as archival
from tools.documentation_archival import (
    DocumentationArchiveError,
    apply_archive_plan,
    audit_documentation,
    build_archive_plan,
    load_manifest,
    read_archived_payload,
    rollback_archive_plan,
)


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_SCRIPT = ROOT / "tools" / "archive_documentation.py"
AUDIT_SCRIPT = ROOT / "tools" / "documentation_audit.py"


def _write_exact(path: Path, text: str, newline: str = "\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    path.write_bytes(normalized.replace("\n", newline).encode("utf-8"))


def _empty_manifest(root: Path) -> Path:
    path = root / "docs" / "history" / "index.json"
    _write_exact(
        path,
        json.dumps({"entries": [], "schema_version": 1}, indent=2, ensure_ascii=False)
        + "\n",
    )
    return path


def _roadmap_fixture(root: Path, newline: str = "\n") -> tuple[Path, bytes]:
    path = root / "docs" / "ROADMAP.md"
    _write_exact(
        path,
        """# Roadmap

## Queue

- [x] **AA-01 — Completed Unicode milestone.** Keep this current requirement: café images remain supported.
  Historical run one passed.
  Historical run two preserved 雪.

- [ ] **BB-02 — Active milestone.** Do not archive this work.
""",
        newline,
    )
    return path, path.read_bytes()


def _roadmap_request() -> dict[str, object]:
    retained = (
        "- [x] **AA-01 — Completed Unicode milestone.** "
        "Keep this current requirement: café images remain supported."
    )
    return {
        "schema_version": 1,
        "cohort": "roadmap-pilot-001",
        "archive_date": "2026-08-28",
        "source_commit": "abc123",
        "records": [
            {
                "kind": "roadmap_task",
                "stable_id": "AA-01",
                "source_file": "docs/ROADMAP.md",
                "source_anchor": "aa-01",
                "archive_file": "docs/history/roadmap/roadmap-pilot-001.md",
                "archive_anchor": "aa-01-history",
                "live_stub": (
                    f"{retained} "
                    "[Full history](history/roadmap/roadmap-pilot-001.md#aa-01-history).\n\n"
                ),
                "contains_local_only_data": False,
                "semantic_review": {
                    "reviewed": True,
                    "retained": [retained],
                    "archived": [
                        "  Historical run one passed.",
                        "  Historical run two preserved 雪.",
                    ],
                    "rewritten": [],
                    "active_requirements": [retained],
                },
            }
        ],
    }


def _snapshot(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _refingerprint(plan: dict[str, object]) -> None:
    plan["plan_sha256"] = archival._plan_digest(plan)


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
@pytest.mark.parametrize("stable_id", ["AA-01", "AA-01-F1"])
def test_plan_apply_and_rollback_preserve_exact_unicode_and_newlines(tmp_path, newline, stable_id):
    manifest_path = _empty_manifest(tmp_path)
    roadmap_path, roadmap_before = _roadmap_fixture(tmp_path, newline)
    roadmap_before = roadmap_before.replace(b"AA-01", stable_id.encode())
    roadmap_path.write_bytes(roadmap_before)
    request = json.loads(json.dumps(_roadmap_request()).replace("AA-01", stable_id))
    original_tree = _snapshot(tmp_path)

    first = build_archive_plan(tmp_path, request, manifest_path=manifest_path)
    second = build_archive_plan(tmp_path, request, manifest_path=manifest_path)

    assert first == second
    assert roadmap_path.read_bytes() == roadmap_before
    result = apply_archive_plan(tmp_path, first)
    assert result["status"] == "applied"
    manifest = load_manifest(manifest_path, tmp_path)
    entry = manifest.find("roadmap_task", stable_id)
    assert entry is not None
    payload = read_archived_payload(tmp_path, entry)
    assert payload == roadmap_before[
        int(first["records"][0]["start_byte"]):int(first["records"][0]["end_byte"])
    ]
    assert (b"\r\n" in roadmap_path.read_bytes()) is (newline == "\r\n")
    assert "café" in roadmap_path.read_text(encoding="utf-8")

    rollback = rollback_archive_plan(tmp_path, first)

    assert rollback["status"] == "rolled_back"
    assert _snapshot(tmp_path) == original_tree


@pytest.mark.parametrize("stable_id", ["AA-01-", "AA--F1", "-AA-01", "AA-01-f1", "AA-01-F_1"])
def test_archive_rejects_malformed_hierarchical_id_without_writes(tmp_path, stable_id):
    manifest = _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    before = _snapshot(tmp_path)
    request = _roadmap_request()
    request["records"][0]["stable_id"] = stable_id

    with pytest.raises(DocumentationArchiveError, match="Invalid stable ID"):
        build_archive_plan(tmp_path, request, manifest_path=manifest)

    assert _snapshot(tmp_path) == before


def test_hierarchical_references_keep_the_whole_stable_id():
    references = archival.STABLE_REFERENCE_PATTERN.findall("`AA-01-F1` then `AA-01`, BUG-334.")
    assert references == ["AA-01-F1", "AA-01", "BUG-334"]


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_live_stub_validation_accepts_source_newline_conversion(tmp_path, newline):
    manifest_path = _empty_manifest(tmp_path)
    roadmap, _ = _roadmap_fixture(tmp_path, newline)
    plan = build_archive_plan(tmp_path, _roadmap_request(), manifest_path=manifest_path)
    apply_archive_plan(tmp_path, plan)
    manifest = load_manifest(manifest_path, tmp_path)
    entry = manifest.find("roadmap_task", "AA-01")
    archived_before = read_archived_payload(tmp_path, entry)
    _write_exact(roadmap, roadmap.read_text(encoding="utf-8"),
                 "\r\n" if newline == "\n" else "\n")

    assert archival.validate_manifest_topology(tmp_path, manifest) == ()
    assert read_archived_payload(tmp_path, entry) == archived_before
    roadmap.write_bytes(roadmap.read_bytes().replace(b"Completed Unicode milestone", b"Changed milestone"))
    assert archival.validate_manifest_topology(tmp_path, manifest)


@pytest.mark.parametrize(
    "phase",
    ["after_archive", "after_manifest", "after_live", "after_readback"],
)
def test_interrupted_apply_restores_complete_tree(tmp_path, phase):
    manifest_path = _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    plan = build_archive_plan(tmp_path, _roadmap_request(), manifest_path=manifest_path)
    before = _snapshot(tmp_path)

    def fail(current: str) -> None:
        if current == phase:
            raise RuntimeError(f"synthetic {phase}")

    with pytest.raises(DocumentationArchiveError, match="was rolled back"):
        apply_archive_plan(tmp_path, plan, failure_hook=fail)

    assert _snapshot(tmp_path) == before
    assert not (tmp_path / "docs" / "history" / "roadmap").exists()


def test_apply_rejects_stale_source_and_target_collision_without_writes(tmp_path):
    manifest_path = _empty_manifest(tmp_path)
    roadmap, _ = _roadmap_fixture(tmp_path)
    plan = build_archive_plan(tmp_path, _roadmap_request(), manifest_path=manifest_path)
    roadmap.write_bytes(roadmap.read_bytes() + b"Externally changed.\n")
    before = _snapshot(tmp_path)

    with pytest.raises(DocumentationArchiveError, match="changed after planning"):
        apply_archive_plan(tmp_path, plan)

    assert _snapshot(tmp_path) == before
    roadmap.write_bytes(_roadmap_fixture(tmp_path)[1])
    target = tmp_path / "docs" / "history" / "roadmap" / "roadmap-pilot-001.md"
    _write_exact(target, "collision\n")
    with pytest.raises(DocumentationArchiveError, match="target collision"):
        build_archive_plan(tmp_path, _roadmap_request(), manifest_path=manifest_path)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("source_file", "../ROADMAP.md", "Unsafe source_file"),
        ("source_file", "README.md", "must come from docs/ROADMAP.md"),
        ("archive_file", "docs/history/roadmap/../../escape.md", "Unsafe archive_file"),
        ("archive_file", "docs/history/bugs/wrong.md", "must remain under"),
    ],
)
def test_plan_rejects_path_escape_and_wrong_archive_root(tmp_path, field, value, message):
    manifest_path = _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    request = _roadmap_request()
    request["records"][0][field] = value

    with pytest.raises(DocumentationArchiveError, match=message):
        build_archive_plan(tmp_path, request, manifest_path=manifest_path)


def test_apply_rejects_recomputed_noncanonical_manifest_destination(tmp_path):
    manifest_path = _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    plan = build_archive_plan(tmp_path, _roadmap_request(), manifest_path=manifest_path)
    plan["manifest_file"] = "docs/ROADMAP.md"
    _refingerprint(plan)
    before = _snapshot(tmp_path)

    with pytest.raises(DocumentationArchiveError, match="manifest_file must be"):
        apply_archive_plan(tmp_path, plan)

    assert _snapshot(tmp_path) == before


def test_malformed_refingerprinted_plan_returns_concise_cli_error(tmp_path):
    manifest_path = _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    plan = build_archive_plan(tmp_path, _roadmap_request(), manifest_path=manifest_path)
    del plan["records"][0]["archive_anchor"]
    _refingerprint(plan)
    plan_path = tmp_path / "malformed-plan.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    before = _snapshot(tmp_path)

    result = subprocess.run(
        [
            sys.executable,
            str(ARCHIVE_SCRIPT),
            "--root",
            str(tmp_path),
            "--apply",
            str(plan_path),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert result.returncode == 2
    assert "archive_anchor" in result.stderr
    assert _snapshot(tmp_path) == before


def test_manifest_rejects_duplicate_routes_and_wrong_payload_hash(tmp_path):
    manifest_path = _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    plan = build_archive_plan(tmp_path, _roadmap_request(), manifest_path=manifest_path)
    apply_archive_plan(tmp_path, plan)
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    raw["entries"].append(dict(raw["entries"][0]))
    manifest_path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(DocumentationArchiveError, match="Duplicate archive stable ID"):
        load_manifest(manifest_path, tmp_path)

    manifest_path.write_bytes(
        json.dumps(
            {"entries": [raw["entries"][0]], "schema_version": 1},
            indent=2,
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
        + b"\n"
    )
    archive = tmp_path / "docs" / "history" / "roadmap" / "roadmap-pilot-001.md"
    archive.write_bytes(archive.read_bytes().replace(b"Historical run one", b"Historical run two"))
    entry = load_manifest(manifest_path, tmp_path).entries[0]
    with pytest.raises(DocumentationArchiveError, match="hash is wrong"):
        read_archived_payload(tmp_path, entry)

    archive.unlink()
    with pytest.raises(DocumentationArchiveError, match="target is missing"):
        read_archived_payload(tmp_path, entry)


def test_manifest_rejects_missing_stable_id(tmp_path):
    manifest_path = _empty_manifest(tmp_path)
    raw = {
        "schema_version": 1,
        "entries": [
            {
                "kind": "bug",
                "original_file": "docs/BUG_BACKLOG.md",
                "source_anchor": "bug-001-example",
                "archive_file": "docs/history/bugs/example.md",
                "archive_anchor": "bug-001-history",
                "source_commit": None,
                "payload_sha256": "0" * 64,
                "payload_size_bytes": 0,
                "cohort": "example",
                "archived_at": "2026-08-28",
                "live_stub": "stub",
            }
        ],
    }
    manifest_path.write_text(json.dumps(raw), encoding="utf-8")

    with pytest.raises(DocumentationArchiveError, match="stable_id"):
        load_manifest(manifest_path, tmp_path)


def test_dry_run_cli_is_deterministic_and_does_not_mutate_repository(tmp_path):
    _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    request_path = tmp_path / "request.json"
    request_path.write_text(
        json.dumps(_roadmap_request(), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    before = _snapshot(tmp_path)

    command = [
        sys.executable,
        str(ARCHIVE_SCRIPT),
        "--root",
        str(tmp_path),
        "--dry-run",
        str(request_path),
    ]
    first = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    second = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")

    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    assert first.stdout == second.stdout
    assert json.loads(first.stdout)["plan_sha256"]
    assert _snapshot(tmp_path) == before


def test_audit_cli_is_deterministic_and_read_only(tmp_path):
    _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    before = _snapshot(tmp_path)
    command = [
        sys.executable,
        str(AUDIT_SCRIPT),
        "--root",
        str(tmp_path),
        "--file",
        "docs/ROADMAP.md",
        "--json",
    ]

    first = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    second = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")

    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    assert first.stdout == second.stdout
    report = json.loads(first.stdout)
    assert report["status"] == "passed"
    assert report["files"][0]["historical_density"] > 0
    assert report["archive_candidates"][0]["estimated_reducible_bytes"] >= 0
    assert _snapshot(tmp_path) == before


def test_audit_reports_candidates_duplicates_links_and_is_read_only(tmp_path):
    _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    repeated = (
        "This deliberately repeated historical paragraph is long enough to be "
        "identified deterministically without treating short labels as duplicate prose."
    )
    _write_exact(
        tmp_path / "docs" / "BUG_BACKLOG.md",
        f"""# Bugs

## Resolved findings

### BUG-001 — Completed fix

- **Status:** Resolved

{repeated}
""",
    )
    _write_exact(
        tmp_path / "CHANGELOG.md",
        f"""# Changelog

## Unreleased

[Missing](docs/not-there.md)

## v1.2.3 — 2026-08-28

{repeated}
""",
    )
    before = _snapshot(tmp_path)

    report = audit_documentation(
        tmp_path,
        files=("docs/ROADMAP.md", "docs/BUG_BACKLOG.md", "CHANGELOG.md"),
    )

    assert {item["kind"] for item in report["archive_candidates"]} == {
        "roadmap_task", "bug", "changelog_release",
    }
    assert report["duplicate_paragraphs"]
    assert report["broken_links"] == [
        {"source": "CHANGELOG.md", "target": "docs/not-there.md", "reason": "missing target"}
    ]
    assert _snapshot(tmp_path) == before


def test_plan_rejects_unchecked_roadmap_and_open_bug(tmp_path):
    manifest_path = _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    request = _roadmap_request()
    request["records"][0]["stable_id"] = "BB-02"
    request["records"][0]["source_anchor"] = "bb-02"
    request["records"][0]["archive_anchor"] = "bb-02-history"
    request["records"][0]["live_stub"] = (
        "- [x] **BB-02 — Active milestone.** Keep this current requirement: café images "
        "remain supported. [Full history](history/roadmap/roadmap-pilot-001.md#bb-02-history).\n"
    )
    with pytest.raises(DocumentationArchiveError, match="Unchecked roadmap task"):
        build_archive_plan(tmp_path, request, manifest_path=manifest_path)

    _write_exact(
        tmp_path / "docs" / "BUG_BACKLOG.md",
        """# Bugs

## Open findings

### BUG-001 — Still open

- **Status:** Open
""",
    )
    bug_request = {
        "schema_version": 1,
        "cohort": "bugs-001",
        "archive_date": "2026-08-28",
        "records": [
            {
                "kind": "bug",
                "stable_id": "BUG-001",
                "source_file": "docs/BUG_BACKLOG.md",
                "source_anchor": "bug-001-still-open",
                "archive_file": "docs/history/bugs/bugs-001.md",
                "archive_anchor": "bug-001-history",
                "live_stub": (
                    "### BUG-001 — Still open\n\n- **Status:** Resolved\n\n"
                    "[Archived history](history/bugs/bugs-001.md#bug-001-history).\n"
                ),
                "contains_local_only_data": False,
                "semantic_review": {
                    "reviewed": True,
                    "retained": [],
                    "archived": ["Old details"],
                    "rewritten": [],
                    "active_requirements": [],
                },
            }
        ],
    }
    with pytest.raises(DocumentationArchiveError, match="resolved/closed Status"):
        build_archive_plan(tmp_path, bug_request, manifest_path=manifest_path)


def test_plan_requires_active_acceptance_language_in_live_stub(tmp_path):
    manifest_path = _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    request = _roadmap_request()
    request["records"][0]["live_stub"] = (
        "- [x] **AA-01 — Completed Unicode milestone.** "
        "[Full history](history/roadmap/roadmap-pilot-001.md#aa-01-history).\n"
    )

    with pytest.raises(DocumentationArchiveError, match="missing from the live stub"):
        build_archive_plan(tmp_path, request, manifest_path=manifest_path)


def test_semantic_review_counts_repeated_source_line_occurrences(tmp_path):
    manifest_path = _empty_manifest(tmp_path)
    roadmap, _ = _roadmap_fixture(tmp_path)
    text = roadmap.read_text(encoding="utf-8")
    text = text.replace(
        "  Historical run two preserved 雪.\n",
        "  Historical run one passed.\n",
    )
    roadmap.write_text(text, encoding="utf-8", newline="\n")
    request = _roadmap_request()
    request["records"][0]["semantic_review"]["archived"] = [
        "  Historical run one passed.",
        "  Historical run one passed.",
    ]

    plan = build_archive_plan(tmp_path, request, manifest_path=manifest_path)
    assert plan["records"][0]["semantic_review"]["archived"] == [
        "  Historical run one passed.",
        "  Historical run one passed.",
    ]

    request["records"][0]["semantic_review"]["archived"].pop()
    with pytest.raises(DocumentationArchiveError, match="classify every nonblank"):
        build_archive_plan(tmp_path, request, manifest_path=manifest_path)


def test_rollback_rejects_stale_applied_source(tmp_path):
    manifest_path = _empty_manifest(tmp_path)
    roadmap, _ = _roadmap_fixture(tmp_path)
    plan = build_archive_plan(tmp_path, _roadmap_request(), manifest_path=manifest_path)
    apply_archive_plan(tmp_path, plan)
    roadmap.write_bytes(roadmap.read_bytes() + b"New current requirement.\n")
    before = _snapshot(tmp_path)

    with pytest.raises(DocumentationArchiveError, match="changed before rollback"):
        rollback_archive_plan(tmp_path, plan)

    assert _snapshot(tmp_path) == before


def test_rollback_revalidates_manifest_topology_before_deleting_archive(tmp_path):
    manifest_path = _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    plan = build_archive_plan(tmp_path, _roadmap_request(), manifest_path=manifest_path)
    apply_archive_plan(tmp_path, plan)
    manifest_path.write_bytes(b'{\n  "entries": [],\n  "schema_version": 1\n}\n')
    plan["outputs"]["manifest_sha256"] = hashlib.sha256(
        manifest_path.read_bytes()
    ).hexdigest()
    _refingerprint(plan)
    before = _snapshot(tmp_path)

    with pytest.raises(DocumentationArchiveError, match="missing planned route"):
        rollback_archive_plan(tmp_path, plan)

    assert _snapshot(tmp_path) == before
    assert (tmp_path / "docs" / "history" / "roadmap" / "roadmap-pilot-001.md").exists()


def test_audit_rejects_external_manifest_before_reading_it(tmp_path):
    _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    external = tmp_path.parent / f"{tmp_path.name}-private-manifest.json"
    external.write_text("private marker that is not JSON", encoding="utf-8")
    try:
        with pytest.raises(DocumentationArchiveError, match="canonical") as raised:
            audit_documentation(
                tmp_path,
                files=("docs/ROADMAP.md",),
                manifest_path=external,
            )
        assert "private marker" not in str(raised.value)
    finally:
        external.unlink()


def test_topology_requires_exact_checked_roadmap_stub_and_allows_reopening(tmp_path):
    manifest_path = _empty_manifest(tmp_path)
    roadmap, _ = _roadmap_fixture(tmp_path)
    plan = build_archive_plan(tmp_path, _roadmap_request(), manifest_path=manifest_path)
    apply_archive_plan(tmp_path, plan)
    manifest = load_manifest(manifest_path, tmp_path)
    route = "[Full history](history/roadmap/roadmap-pilot-001.md#aa-01-history)."
    expanded = roadmap.read_text(encoding="utf-8").replace(
        route,
        f"A later current criterion was added.\n\n{route}",
    )
    roadmap.write_text(expanded, encoding="utf-8")

    checked_errors = archival.validate_manifest_topology(tmp_path, manifest)
    assert any("Expected exact live stub" in error for error in checked_errors)

    roadmap.write_text(
        expanded.replace("- [x] **AA-01", "- [ ] **AA-01"),
        encoding="utf-8",
    )
    assert not archival.validate_manifest_topology(tmp_path, manifest)


def test_archive_target_rejects_symlinked_history_parent(tmp_path, monkeypatch):
    manifest_path = _empty_manifest(tmp_path)
    _roadmap_fixture(tmp_path)
    redirected = tmp_path / "docs" / "history" / "roadmap"
    redirected.mkdir()
    original = Path.is_symlink

    def reports_redirect(path: Path) -> bool:
        return path == redirected or original(path)

    monkeypatch.setattr(Path, "is_symlink", reports_redirect)

    with pytest.raises(DocumentationArchiveError, match="symlink or junction"):
        build_archive_plan(tmp_path, _roadmap_request(), manifest_path=manifest_path)


def test_released_changelog_and_superseded_contract_use_separate_safe_roots(tmp_path):
    manifest_path = _empty_manifest(tmp_path)
    _write_exact(
        tmp_path / "CHANGELOG.md",
        """# Changelog

## Unreleased

Current work.

## v1.2.3 — 2026-08-28

- Historical released detail.
""",
    )
    _write_exact(
        tmp_path / "docs" / "DESIGN.md",
        """# Design

## Superseded rule

Old rule and dated evidence.

## Current rule

Keep current behavior.
""",
    )
    request = {
        "schema_version": 1,
        "cohort": "mixed-history-001",
        "archive_date": "2026-08-28",
        "records": [
            {
                "kind": "changelog_release",
                "stable_id": "v1.2.3",
                "source_file": "CHANGELOG.md",
                "source_anchor": "v123--2026-08-28",
                "archive_file": "docs/history/changelog/mixed-history-001.md",
                "archive_anchor": "v1.2.3-history",
                "live_stub": (
                    "## v1.2.3 — 2026-08-28\n\n"
                    "[Full history](docs/history/changelog/mixed-history-001.md#v1.2.3-history).\n\n"
                ),
                "contains_local_only_data": False,
                "semantic_review": {
                    "reviewed": True,
                    "retained": ["## v1.2.3 — 2026-08-28"],
                    "archived": ["- Historical released detail."],
                    "rewritten": [],
                    "active_requirements": [],
                },
            },
            {
                "kind": "contract",
                "stable_id": "superseded-rule",
                "source_file": "docs/DESIGN.md",
                "source_anchor": "superseded-rule",
                "archive_file": "docs/history/contracts/mixed-history-001.md",
                "archive_anchor": "superseded-rule-history",
                "live_stub": (
                    "## Superseded rule\n\n"
                    "The current rule below remains authoritative. "
                    "[Full history](history/contracts/mixed-history-001.md#superseded-rule-history).\n\n"
                ),
                "contains_local_only_data": False,
                "semantic_review": {
                    "reviewed": True,
                    "retained": ["## Superseded rule"],
                    "archived": ["Old rule and dated evidence."],
                    "rewritten": [],
                    "active_requirements": ["The current rule below remains authoritative."],
                },
            },
        ],
    }

    plan = build_archive_plan(tmp_path, request, manifest_path=manifest_path)
    result = apply_archive_plan(tmp_path, plan)

    assert result["status"] == "applied"
    manifest = load_manifest(manifest_path, tmp_path)
    assert {(entry.kind, entry.stable_id) for entry in manifest.entries} == {
        ("changelog_release", "v1.2.3"),
        ("contract", "superseded-rule"),
    }
    assert all(read_archived_payload(tmp_path, entry) for entry in manifest.entries)


def test_current_manifest_routes_archived_history_exactly():
    manifest = load_manifest(ROOT / "docs" / "history" / "index.json", ROOT)
    assert Counter(entry.kind for entry in manifest.entries) == {
        "bug": 9,
        "changelog_release": 142,
        "roadmap_task": 41,
    }
    expected = {
        "BUG-114": (
            "docs/history/bugs/resolved-bug-114-taxonomy-2026-09-01.md",
            "bug-114-history",
            3727,
            "16d2d7417383a501fe50093c41bfa648601a2232ac83533f80ede240fd1627b2",
            "Occupation Tags shared the Apparel > Uniform Category",
            "`subject_role`",
        ),
        "BUG-100": (
            "docs/history/bugs/resolved-bugs-pilot-001.md",
            "bug-100-history",
            2034,
            "6da59538cfe71a67d97981d584432843b96095369706b881bbce4ba6bc51ccb5",
            "Review Center retains obsolete unknown-tag questions",
            "- **Disposition:** Fixed",
        ),
        "BUG-131": (
            "docs/history/bugs/resolved-bugs-low-reference-002.md",
            "bug-131-history",
            1653,
            "278a1773b99c1c0b0589ad02879468e632c04293f2efff2eb8a7d6db24668bb1",
            "Find New Knowledge reports collection questions outside current scope",
            "`LIB-01` named-library scope semantics",
        ),
        "BUG-142": (
            "docs/history/bugs/resolved-bugs-ux-003.md",
            "bug-142-history",
            1921,
            "b1a8ae75890f3735b0d012ae1f14a42ee7575bfd671d7d7cb6c440720585b72a",
            "Guided Tag Review exposes a dense decision workspace before a queue exists",
            "ongoing `UX-01`",
        ),
        "BUG-149": (
            "docs/history/bugs/resolved-bugs-ux-003.md",
            "bug-149-history",
            1973,
            "0c095e89da4f92eba9ab18fb06f292c5aafe3cbfee3bc2abc36e6c779cba96cb",
            "Guided Setup final Review still offers skip and continue-later actions",
            "ongoing `UX-01`",
        ),
        "BUG-150": (
            "docs/history/bugs/resolved-bugs-ux-003.md",
            "bug-150-history",
            1993,
            "5ba167736d151c824bf44ed7b80c7478fdc841ef1993ac5584a5cfac6a8ceb92",
            "Dashboard presents current library status as a recommended action",
            "Ongoing `UX-01`",
        ),
    }
    for stable_id, details in expected.items():
        archive_file, archive_anchor, size, payload_hash, title, retained = details
        entry = manifest.find("bug", stable_id)
        assert entry is not None
        assert entry.archive_file == archive_file
        assert entry.archive_anchor == archive_anchor
        assert entry.payload_size_bytes == size
        assert entry.payload_sha256 == payload_hash
        assert retained in entry.live_stub
        assert read_archived_payload(ROOT, entry).decode("utf-8").startswith(
            f"### {stable_id} — {title}"
        )

    for entry in manifest.entries:
        source = (ROOT / entry.original_file).read_bytes()
        payload = read_archived_payload(ROOT, entry)
        assert len(payload) == entry.payload_size_bytes
        assert hashlib.sha256(payload).hexdigest() == entry.payload_sha256
        assert source.count(archival._stub_bytes(entry.live_stub, source)) == 1
