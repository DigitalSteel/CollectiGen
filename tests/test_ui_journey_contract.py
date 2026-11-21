from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from tools.ui_journey_contract import audit_manifest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "ui_journey_contract.py"


def _write(path: Path, journeys: list[dict]) -> Path:
    path.write_text(json.dumps({"schema_version": 1, "journeys": journeys}), encoding="utf-8")
    return path


def _journey(journey_id: str = "models-example") -> dict:
    return {
        "id": journey_id,
        "roadmap_ids": ["MOD-01", "UI-06"],
        "goal": "Complete one visible user goal.",
        "start": {"surface": "Main window > Models", "action": "Choose Add Models."},
        "audiences": {
            "new_user": {
                "default_route": "Choose the recommended Add Models action.",
                "ease_check": "The purpose, scope, next action, and completion are understandable without model-management vocabulary.",
                "overload_guard": "Advanced identity and storage controls do not crowd the default route.",
            },
            "advanced_user": {
                "entry": "Choose Advanced Options.",
                "customization": "Exact identity, family, role, and storage choices can be changed deliberately.",
                "continuity": "Opening, applying, restoring, or cancelling advanced options preserves the same draft and return context.",
            },
        },
        "consistency": {
            "reference": "Ingest review",
            "shared_patterns": ["One visible next action", "Selection beside its actions"],
            "departures": ["Model identity detail stays behind disclosure because it is longer-lived than an ingest candidate."],
        },
        "steps": [{"action": "Choose one visible model.", "expected": "The choice is visible."}],
        "completion": {"visible": "The result is visible.", "authority": "Only the reviewed record changes."},
        "recovery": [{"trigger": "The source changes.", "expected": "The operation is held for review."}],
        "automation": {
            "status": "planned",
            "visible_controls_only": True,
            "tests": [],
            "visual_runner": None,
            "captures": [],
            "notes": "Journey automation has not been implemented.",
        },
    }


def test_canonical_ui_journeys_are_valid_and_honestly_staged():
    report = audit_manifest()

    assert not report.errors
    assert len(report.journey_ids) >= 39
    assert {
        "models-register-existing-model",
        "generate-image-from-request",
        "dataset-collection-to-training",
        "trainer-setup-retained-generation-recovery",
        "components-offline-transfer",
    } <= set(report.journey_ids)
    assert sum(report.states.values()) == len(report.journey_ids)


def test_qualified_delivery_keeps_workflow_acceptance_separate(tmp_path):
    journey = _journey()
    delivery = {
        "receipt": "delivery.json",
        "source_review": "evidence\\source.json",
        "packaged_static_review": "evidence/packaged.json",
        "component_version": "0.1.0-alpha.1",
        "manager_version": "0.8.0-alpha.1",
        "accepted_scopes": ["Open and close the installed module."],
        "broader_journey_status": "Full workflow acceptance remains open.",
    }
    (tmp_path / "evidence").mkdir()
    for path in ("delivery.json", "evidence/source.json", "evidence/packaged.json"):
        (tmp_path / path).write_text("{}", encoding="utf-8")
    journey["qualified_module_delivery"] = delivery
    path = _write(tmp_path / "journeys.json", [journey])
    report = audit_manifest(path, root=tmp_path)
    assert not report.errors
    assert report.states == {"partial": 0, "passing": 0, "planned": 1}

    delivery["accepted_scopes"] = []
    delivery["packaged_static_review"] = "../outside.json"
    report = audit_manifest(_write(path, [journey]), root=tmp_path)
    assert any("accepted_scopes must be a non-empty list" in error for error in report.errors)
    assert any("packaged_static_review must be a repository-relative path" in error for error in report.errors)


def test_rejects_duplicate_ids_private_shortcuts_and_missing_recovery(tmp_path):
    first = _journey()
    first["start"]["action"] = "Call dialog._open_selector()."
    first["audiences"]["advanced_user"]["entry"] = "Use setCurrentIndex to reveal controls."
    del first["audiences"]["new_user"]["overload_guard"]
    first["consistency"]["shared_patterns"] = []
    first["recovery"] = []
    path = _write(tmp_path / "journeys.json", [first, _journey()])

    report = audit_manifest(path)

    assert "Duplicate journey ID: models-example" in report.errors
    assert any("implementation shortcut" in error for error in report.errors)
    assert "models-example.audiences.new_user is missing overload_guard" in report.errors
    assert "models-example.consistency.shared_patterns must be a non-empty list" in report.errors
    assert "models-example.recovery must be a non-empty list" in report.errors


def test_passing_requires_resolvable_tests_runner_and_captures(tmp_path):
    item = _journey()
    item["automation"].update({"status": "passing", "notes": "Claimed complete without evidence."})
    path = _write(tmp_path / "journeys.json", [item])

    report = audit_manifest(path)

    assert (
        "models-example cannot be passing without tests, a visual runner, and "
        "ordered start/decision/completion/recovery captures"
    ) in report.errors


def test_passing_accepts_existing_visible_control_evidence(tmp_path):
    root = tmp_path / "repo"
    tests = root / "tests"
    tools = root / "tools"
    tests.mkdir(parents=True)
    tools.mkdir()
    evidence = root / "evidence"
    evidence.mkdir()
    (tests / "test_journey.py").write_text("def test_visible_goal():\n    pass\n", encoding="utf-8")
    (tools / "journey_visual.py").write_text("# synthetic visual runner\n", encoding="utf-8")
    for name in ("start", "decision", "completion", "recovery"):
        (evidence / f"{name}.png").write_bytes(b"synthetic capture")
    item = _journey()
    item["automation"].update(
        {
            "status": "passing",
            "tests": ["tests/test_journey.py::test_visible_goal"],
            "visual_runner": "tools/journey_visual.py",
            "captures": [
                {"stage": name, "path": f"evidence/{name}.png"}
                for name in ("start", "decision", "completion", "recovery")
            ],
            "notes": "The runner uses visible controls from the declared entry point.",
        }
    )
    path = _write(root / "journeys.json", [item])

    report = audit_manifest(path, root=root)

    assert not report.errors
    assert report.states["passing"] == 1


def test_capture_evidence_must_exist_and_follow_journey_order(tmp_path):
    item = _journey()
    item["automation"].update(
        {
            "status": "partial",
            "captures": [
                {"stage": "completion", "path": "evidence/completion.png"},
                {"stage": "start", "path": "evidence/start.png"},
            ],
            "notes": "Capture work is incomplete.",
        }
    )
    path = _write(tmp_path / "journeys.json", [item])

    report = audit_manifest(path, root=tmp_path)

    assert "models-example.automation.captures are not in journey order" in report.errors
    assert any("does not exist: evidence/start.png" in error for error in report.errors)


def test_cli_require_passing_fails_for_planned_canonical_journey():
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--require-passing",
            "models-register-existing-model",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert result.returncode == 1
    report = json.loads(result.stdout)
    assert report["status"] == "failed"
    assert report["errors"] == [
        "Required journey is not passing: models-register-existing-model"
    ]
