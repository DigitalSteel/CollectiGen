from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from tools.documentation_archival import apply_archive_plan, build_archive_plan
from tools.roadmap_slice import TASK_PATTERN


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "roadmap_slice.py"
ROADMAP_TASK_PATTERN = re.compile(TASK_PATTERN.pattern, re.MULTILINE)


def _run(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _fixture(path: Path, detail_count: int = 3) -> None:
    details = "\n".join(f"  detail {index}" for index in range(detail_count))
    path.write_text(
        "\n".join(
            [
                "# Roadmap",
                "",
                "## Status and planning rules",
                "",
                "- Work safely.",
                "",
                "## Beta execution board",
                "",
                "This routing table is loaded only when requested directly.",
                "",
                "## Knowledge terminology and authority",
                "",
                "## Queue",
                "",
                "- [ ] **AA-01 — First task.** Acceptance criteria.",
                details,
                "- [x] **BB-02 — Second task.** Completed.",
                "  final evidence",
                "",
                "## Later section",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def test_project_caps_parallel_subagents_at_two():
    config = tomllib.loads((ROOT / ".codex" / "config.toml").read_text(encoding="utf-8"))
    assert config["agents"]["max_concurrent_threads_per_session"] == 2


def test_project_config_activation_limits_are_documented():
    guidance = (ROOT / ".codex" / "README.md").read_text(encoding="utf-8")

    assert "trusted project" in guidance
    assert "newly started tasks" in guidance
    assert "runtime activation as **unverified**" in guidance


def test_root_instructions_stay_below_context_budget_and_route_details():
    instructions = (ROOT / "AGENTS.md").read_bytes()
    template = (ROOT / "docs" / "CODEX_TASK_TEMPLATE.md").read_text(encoding="utf-8")

    assert len(instructions) <= 24 * 1024
    assert len(template.encode("utf-8")) <= 4 * 1024
    assert b"roadmap_slice.py" in instructions
    assert b"docs/CODEX_EXECUTION_POLICY.md" in instructions
    assert instructions.count(b".codex/README.md") == 1
    assert "**Model / effort:**" in template
    assert "Do not inspect or record the active task's current settings" in template
    assert "**Next task / routing:**" in template
    assert "**UI journey (any UI change/inspection):**" in template
    assert b"docs/UI_JOURNEYS.json" in instructions


def test_slice_returns_planning_preface_and_only_requested_task(tmp_path):
    roadmap = tmp_path / "ROADMAP.md"
    _fixture(roadmap)

    result = _run("AA-01", "--roadmap", str(roadmap))

    assert result.returncode == 0, result.stderr
    assert "## Planning preface" in result.stdout
    assert "Work safely." in result.stdout
    assert "Beta execution board" not in result.stdout
    assert "routing table" not in result.stdout
    assert "AA-01 — First task" in result.stdout
    assert "BB-02 — Second task" not in result.stdout
    assert "Later section" not in result.stdout


def test_slice_bounds_large_task_with_head_and_tail(tmp_path):
    roadmap = tmp_path / "ROADMAP.md"
    _fixture(roadmap, detail_count=30)

    result = _run(
        "AA-01",
        "--roadmap",
        str(roadmap),
        "--max-lines",
        "20",
        "--no-preface",
    )

    assert result.returncode == 0, result.stderr
    assert "detail 0" in result.stdout
    assert "detail 29" in result.stdout
    assert "roadmap lines omitted for token safety" in result.stdout
    assert "detail 15" not in result.stdout


def test_slice_reports_unknown_task_without_dumping_roadmap(tmp_path):
    roadmap = tmp_path / "ROADMAP.md"
    _fixture(roadmap)

    result = _run("AA-99", "--roadmap", str(roadmap))

    assert result.returncode == 2
    assert "Roadmap task ID not found: AA-99" in result.stderr
    assert result.stdout == ""


def test_hierarchical_id_lookup_is_exact_and_duplicate_safe(tmp_path):
    roadmap = tmp_path / "ROADMAP.md"
    text = (
        "# Roadmap\n\n## Queue\n\n"
        "- [x] **AA-01 — Parent.**\n  parent evidence\n"
        "- [x] **AA-01-F1 — Child.**\n  child evidence 雪\n"
        "- [x] **AA-01-F2 — Sibling.**\n  sibling evidence\n"
    )
    roadmap.write_text(text, encoding="utf-8")

    child = _run("AA-01-F1", "--roadmap", str(roadmap), "--no-preface")
    parent = _run("AA-01", "--roadmap", str(roadmap), "--no-preface")
    missing = _run("AA-01-F3", "--roadmap", str(roadmap), "--no-preface")

    assert child.returncode == parent.returncode == 0
    assert "child evidence 雪" in child.stdout
    assert "parent evidence" not in child.stdout
    assert "sibling evidence" not in child.stdout
    assert "child evidence" not in parent.stdout
    assert missing.returncode == 2 and missing.stdout == ""
    assert "Roadmap task ID not found: AA-01-F3" in missing.stderr

    roadmap.write_text(text + "- [x] **AA-01-F1 — Duplicate.**\n", encoding="utf-8")
    duplicate = _run("AA-01-F1", "--roadmap", str(roadmap))
    assert duplicate.returncode == 2 and duplicate.stdout == ""
    assert "appears more than once: AA-01-F1" in duplicate.stderr


def test_preface_only_does_not_require_a_task_id(tmp_path):
    roadmap = tmp_path / "ROADMAP.md"
    _fixture(roadmap)

    result = _run("--preface-only", "--roadmap", str(roadmap))

    assert result.returncode == 0, result.stderr
    assert "Work safely." in result.stdout
    assert "AA-01 — First task" not in result.stdout


def test_large_preface_respects_budget_and_explicit_full_readback(tmp_path):
    roadmap = tmp_path / "ROADMAP.md"
    preface = ["# Roadmap", *(f"Planning rule {i}" for i in range(300))]
    roadmap.write_text(
        "\n".join([*preface, "## Beta execution board", "- [ ] **AA-01 — Task.**"])
        + "\n",
        encoding="utf-8",
    )

    bounded = _run("--preface-only", "--roadmap", str(roadmap), "--max-lines", "20")
    full = _run("--preface-only", "--roadmap", str(roadmap), "--full")
    with_task = _run("AA-01", "--roadmap", str(roadmap), "--max-lines", "20")
    no_preface = _run("AA-01", "--roadmap", str(roadmap), "--no-preface")

    assert bounded.returncode == full.returncode == with_task.returncode == no_preface.returncode == 0
    assert len(bounded.stdout.splitlines()) <= 27
    assert "Planning rule 0" in bounded.stdout
    assert "Planning rule 299" in bounded.stdout
    assert "Planning rule 150" not in bounded.stdout
    assert "281 roadmap lines omitted" in bounded.stdout
    assert "--preface-only --full" in bounded.stdout
    assert full.stdout.split("## Planning preface\n", 1)[1] == "\n".join(preface) + "\n"
    assert "Planning rule 150" not in with_task.stdout
    assert "AA-01 — Task." in with_task.stdout
    assert "Planning rule" not in no_preface.stdout
    assert "omitted" not in no_preface.stdout


def test_default_preface_limit_also_applies_without_board_marker(tmp_path):
    roadmap = tmp_path / "ROADMAP.md"
    roadmap.write_text(
        "# Roadmap\n" + "\n".join(f"Planning rule {i}" for i in range(300))
        + "\n- [ ] **AA-01 — Task.**\n",
        encoding="utf-8",
    )

    result = _run("--preface-only", "--roadmap", str(roadmap))

    assert result.returncode == 0, result.stderr
    assert len(result.stdout.splitlines()) <= 247
    assert "61 roadmap lines omitted" in result.stdout
    assert "Planning rule 299" in result.stdout
    assert "AA-01 — Task." not in result.stdout


def test_current_large_parent_is_bounded_by_default():
    result = _run("KM-04", "--max-lines", "24", "--no-preface")

    assert result.returncode == 0, result.stderr
    assert "KM-04 — Complete layered defaults" in result.stdout
    assert "roadmap lines omitted for token safety" in result.stdout
    assert len(result.stdout.splitlines()) <= 31


def test_current_named_baseline_id_is_supported():
    result = _run("MIG-BASE", "--max-lines", "24", "--no-preface")

    assert result.returncode == 0, result.stderr
    assert "MIG-BASE — Complete the Qt migration" in result.stdout


def test_all_current_roadmap_task_markers_use_supported_ids():
    roadmap = (ROOT / "docs" / "ROADMAP.md").read_text(encoding="utf-8")
    bold_task_lines = [
        line
        for line in roadmap.splitlines()
        if re.match(r"^\s*-\s+\[[ xX]\]\s+\*\*[^*]+—", line)
    ]
    parsed_ids = ROADMAP_TASK_PATTERN.findall(roadmap)

    assert len(parsed_ids) == len(bold_task_lines)
    assert len(parsed_ids) == len(set(parsed_ids))


def test_slice_rejects_more_than_three_task_ids(tmp_path):
    roadmap = tmp_path / "ROADMAP.md"
    roadmap.write_text(
        "\n".join(
            [
                "# Roadmap",
                "",
                "## Queue",
                "",
                *(f"- [ ] **AA-0{index} — Task {index}.**" for index in range(1, 5)),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    result = _run("AA-01", "AA-02", "AA-03", "AA-04", "--roadmap", str(roadmap))

    assert result.returncode == 2
    assert "request at most 3 roadmap task IDs per slice" in result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize("stable_id", ["BB-02", "BB-02-F1"])
def test_full_history_follows_validated_manifest_while_routine_slice_stays_live(tmp_path, stable_id):
    roadmap = tmp_path / "docs" / "ROADMAP.md"
    roadmap.parent.mkdir(parents=True)
    _fixture(roadmap)
    roadmap.write_text(roadmap.read_text(encoding="utf-8").replace("BB-02", stable_id), encoding="utf-8")
    manifest = tmp_path / "docs" / "history" / "index.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(
        '{\n  "entries": [],\n  "schema_version": 1\n}\n',
        encoding="utf-8",
        newline="\n",
    )
    retained = f"- [x] **{stable_id} — Second task.** Completed."
    request = {
        "schema_version": 1,
        "cohort": "roadmap-test",
        "archive_date": "2026-08-28",
        "records": [
            {
                "kind": "roadmap_task",
                "stable_id": stable_id,
                "source_file": "docs/ROADMAP.md",
                "source_anchor": "bb-02",
                "archive_file": "docs/history/roadmap/roadmap-test.md",
                "archive_anchor": "bb-02-history",
                "live_stub": (
                    f"{retained} "
                    "[Full history](history/roadmap/roadmap-test.md#bb-02-history).\n"
                ),
                "contains_local_only_data": False,
                "semantic_review": {
                    "reviewed": True,
                    "retained": [retained],
                    "archived": ["  final evidence"],
                    "rewritten": [],
                    "active_requirements": [retained],
                },
            }
        ],
    }
    plan = build_archive_plan(tmp_path, request, manifest_path=manifest)
    apply_archive_plan(tmp_path, plan)

    routine = _run(stable_id, "--roadmap", str(roadmap), "--root", str(tmp_path))
    history = _run(
        stable_id,
        "--roadmap",
        str(roadmap),
        "--root",
        str(tmp_path),
        "--manifest",
        str(manifest),
        "--full-history",
    )

    assert routine.returncode == 0, routine.stderr
    assert "final evidence" not in routine.stdout.casefold()
    assert history.returncode == 0, history.stderr
    assert f"## {stable_id} archived history" in history.stdout
    assert "final evidence" in history.stdout.casefold()
    assert "docs/history/roadmap/roadmap-test.md#bb-02-history" in history.stdout
