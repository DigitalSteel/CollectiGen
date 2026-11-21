from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "docs" / "UI_JOURNEYS.json"
JOURNEY_ID = re.compile(r"^[a-z][a-z0-9-]+$")
ROADMAP_ID = re.compile(r"^[A-Z][A-Z0-9]*-[A-Z0-9]+$")
TEST_REFERENCE = re.compile(r"^(?P<path>[^:]+\.py)::(?P<test>test_[A-Za-z0-9_\[\]-]+)$")
PRIVATE_SHORTCUTS = (
    "setcurrentindex",
    "setcurrentitem",
    "_open_",
    "_loaded",
    "._",
    "qdialog",
)
AUTOMATION_STATES = {"planned", "partial", "passing"}
CAPTURE_STAGES = ("start", "decision", "completion", "recovery")


class JourneyContractError(ValueError):
    pass


@dataclass(frozen=True)
class JourneyContractReport:
    path: str
    journey_ids: tuple[str, ...]
    states: dict[str, int]
    errors: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": 1,
            "path": self.path,
            "journey_count": len(self.journey_ids),
            "journey_ids": list(self.journey_ids),
            "automation_states": dict(sorted(self.states.items())),
            "errors": list(self.errors),
            "status": "passed" if not self.errors else "failed",
        }


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise JourneyContractError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _read_manifest(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    except json.JSONDecodeError as error:
        raise JourneyContractError(f"Invalid journey JSON: {error}") from error


def _object(
    value: object, label: str, required: set[str], *, optional: tuple[str, ...] = ()
) -> tuple[dict[str, Any], list[str]]:
    if not isinstance(value, dict):
        return {}, [f"{label} must be an object"]
    missing = sorted(required - set(value))
    extra = sorted(set(value).difference(required, optional))
    errors = [f"{label} is missing {name}" for name in missing]
    errors.extend(f"{label} has unknown field {name}" for name in extra)
    return value, errors


def _text(value: object, label: str) -> list[str]:
    if not isinstance(value, str) or not value.strip():
        return [f"{label} must be non-empty text"]
    return []


def _repo_path(root: Path, value: str, label: str) -> tuple[Path | None, list[str]]:
    candidate = Path(value)
    if candidate.is_absolute() or ".." in candidate.parts:
        return None, [f"{label} must be a repository-relative path"]
    resolved = (root / candidate).resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError:
        return None, [f"{label} resolves outside the repository"]
    if not resolved.is_file():
        return resolved, [f"{label} does not exist: {value}"]
    return resolved, []


def _visible_action(value: object, label: str) -> list[str]:
    errors = _text(value, label)
    if errors:
        return errors
    normalized = str(value).casefold().replace(" `", " ")
    for shortcut in PRIVATE_SHORTCUTS:
        if shortcut in normalized:
            errors.append(f"{label} uses implementation shortcut {shortcut!r}")
    return errors


def _validate_test_reference(root: Path, reference: object, label: str) -> list[str]:
    errors = _text(reference, label)
    if errors:
        return errors
    match = TEST_REFERENCE.match(str(reference))
    if not match:
        return [f"{label} must use path.py::test_name"]
    path, path_errors = _repo_path(root, match.group("path"), label)
    errors.extend(path_errors)
    if path is not None and path.is_file():
        source = path.read_text(encoding="utf-8")
        if f"def {match.group('test').split('[', 1)[0]}(" not in source:
            errors.append(f"{label} names a missing test: {reference}")
    return errors


def _validate_module_delivery(root: Path, value: object, label: str) -> list[str]:
    """Validate retained delivery references without granting journey acceptance."""
    path_fields = ("receipt", "source_review", "packaged_static_review")
    text_fields = ("component_version", "manager_version", "broader_journey_status")
    delivery, errors = _object(value, label, {*path_fields, *text_fields, "accepted_scopes"})
    for field in path_fields:
        reference = delivery.get(field)
        reference_label = f"{label}.{field}"
        if isinstance(reference, str) and reference.strip():
            _, path_errors = _repo_path(root, reference.replace("\\", "/"), reference_label)
            errors.extend(path_errors)
        else:
            errors.extend(_text(reference, reference_label))
    for field in text_fields:
        errors.extend(_text(delivery.get(field), f"{label}.{field}"))
    scopes = delivery.get("accepted_scopes")
    if not isinstance(scopes, list) or not scopes:
        errors.append(f"{label}.accepted_scopes must be a non-empty list")
    else:
        for index, scope in enumerate(scopes):
            errors.extend(_text(scope, f"{label}.accepted_scopes[{index}]"))
    return errors


def _validate_journey(root: Path, value: object, index: int) -> tuple[str | None, str | None, list[str]]:
    label = f"journeys[{index}]"
    required = {"id", "roadmap_ids", "goal", "start", "audiences", "consistency", "steps", "completion", "recovery", "automation"}
    journey, errors = _object(value, label, required, optional=("qualified_module_delivery",))
    journey_id = journey.get("id")
    if not isinstance(journey_id, str) or not JOURNEY_ID.fullmatch(journey_id):
        errors.append(f"{label}.id must be lowercase hyphenated text")
        journey_id = None
    prefix = journey_id or label
    if "qualified_module_delivery" in journey:
        errors.extend(_validate_module_delivery(
            root, journey["qualified_module_delivery"], f"{prefix}.qualified_module_delivery"
        ))

    roadmap_ids = journey.get("roadmap_ids")
    if not isinstance(roadmap_ids, list) or not roadmap_ids:
        errors.append(f"{prefix}.roadmap_ids must be a non-empty list")
    else:
        seen: set[str] = set()
        for item in roadmap_ids:
            if not isinstance(item, str) or not ROADMAP_ID.fullmatch(item):
                errors.append(f"{prefix}.roadmap_ids contains an invalid stable ID")
            elif item in seen:
                errors.append(f"{prefix}.roadmap_ids repeats {item}")
            else:
                seen.add(item)

    errors.extend(_text(journey.get("goal"), f"{prefix}.goal"))
    start, start_errors = _object(journey.get("start"), f"{prefix}.start", {"surface", "action"})
    errors.extend(start_errors)
    errors.extend(_text(start.get("surface"), f"{prefix}.start.surface"))
    errors.extend(_visible_action(start.get("action"), f"{prefix}.start.action"))

    audiences, audience_errors = _object(
        journey.get("audiences"), f"{prefix}.audiences", {"new_user", "advanced_user"}
    )
    errors.extend(audience_errors)
    new_user, new_user_errors = _object(
        audiences.get("new_user"),
        f"{prefix}.audiences.new_user",
        {"default_route", "ease_check", "overload_guard"},
    )
    errors.extend(new_user_errors)
    errors.extend(_visible_action(new_user.get("default_route"), f"{prefix}.audiences.new_user.default_route"))
    errors.extend(_text(new_user.get("ease_check"), f"{prefix}.audiences.new_user.ease_check"))
    errors.extend(_text(new_user.get("overload_guard"), f"{prefix}.audiences.new_user.overload_guard"))
    advanced_user, advanced_user_errors = _object(
        audiences.get("advanced_user"),
        f"{prefix}.audiences.advanced_user",
        {"entry", "customization", "continuity"},
    )
    errors.extend(advanced_user_errors)
    errors.extend(_visible_action(advanced_user.get("entry"), f"{prefix}.audiences.advanced_user.entry"))
    errors.extend(_text(advanced_user.get("customization"), f"{prefix}.audiences.advanced_user.customization"))
    errors.extend(_text(advanced_user.get("continuity"), f"{prefix}.audiences.advanced_user.continuity"))

    consistency, consistency_errors = _object(
        journey.get("consistency"),
        f"{prefix}.consistency",
        {"reference", "shared_patterns", "departures"},
    )
    errors.extend(consistency_errors)
    errors.extend(_text(consistency.get("reference"), f"{prefix}.consistency.reference"))
    shared_patterns = consistency.get("shared_patterns")
    if not isinstance(shared_patterns, list) or not shared_patterns:
        errors.append(f"{prefix}.consistency.shared_patterns must be a non-empty list")
    else:
        for pattern_index, pattern in enumerate(shared_patterns):
            errors.extend(_text(pattern, f"{prefix}.consistency.shared_patterns[{pattern_index}]"))
    departures = consistency.get("departures")
    if not isinstance(departures, list):
        errors.append(f"{prefix}.consistency.departures must be a list")
    else:
        for departure_index, departure in enumerate(departures):
            errors.extend(_text(departure, f"{prefix}.consistency.departures[{departure_index}]"))

    steps = journey.get("steps")
    if not isinstance(steps, list) or not steps:
        errors.append(f"{prefix}.steps must be a non-empty list")
    else:
        for step_index, step_value in enumerate(steps):
            step_label = f"{prefix}.steps[{step_index}]"
            step, step_errors = _object(step_value, step_label, {"action", "expected"})
            errors.extend(step_errors)
            errors.extend(_visible_action(step.get("action"), f"{step_label}.action"))
            errors.extend(_text(step.get("expected"), f"{step_label}.expected"))

    completion, completion_errors = _object(
        journey.get("completion"), f"{prefix}.completion", {"visible", "authority"}
    )
    errors.extend(completion_errors)
    errors.extend(_text(completion.get("visible"), f"{prefix}.completion.visible"))
    errors.extend(_text(completion.get("authority"), f"{prefix}.completion.authority"))

    recovery = journey.get("recovery")
    if not isinstance(recovery, list) or not recovery:
        errors.append(f"{prefix}.recovery must be a non-empty list")
    else:
        for recovery_index, recovery_value in enumerate(recovery):
            recovery_label = f"{prefix}.recovery[{recovery_index}]"
            item, item_errors = _object(recovery_value, recovery_label, {"trigger", "expected"})
            errors.extend(item_errors)
            errors.extend(_text(item.get("trigger"), f"{recovery_label}.trigger"))
            errors.extend(_text(item.get("expected"), f"{recovery_label}.expected"))

    automation, automation_errors = _object(
        journey.get("automation"),
        f"{prefix}.automation",
        {"status", "visible_controls_only", "tests", "visual_runner", "captures", "notes"},
    )
    errors.extend(automation_errors)
    status = automation.get("status")
    if status not in AUTOMATION_STATES:
        errors.append(f"{prefix}.automation.status must be planned, partial, or passing")
        status = None
    if automation.get("visible_controls_only") is not True:
        errors.append(f"{prefix}.automation.visible_controls_only must be true")
    errors.extend(_text(automation.get("notes"), f"{prefix}.automation.notes"))

    tests = automation.get("tests")
    if not isinstance(tests, list):
        errors.append(f"{prefix}.automation.tests must be a list")
        tests = []
    for test_index, reference in enumerate(tests):
        errors.extend(_validate_test_reference(root, reference, f"{prefix}.automation.tests[{test_index}]"))

    captures = automation.get("captures")
    capture_stages: list[str] = []
    if not isinstance(captures, list):
        errors.append(f"{prefix}.automation.captures must be a list")
        captures = []
    else:
        for capture_index, capture_value in enumerate(captures):
            capture_label = f"{prefix}.automation.captures[{capture_index}]"
            capture, capture_errors = _object(capture_value, capture_label, {"stage", "path"})
            errors.extend(capture_errors)
            stage = capture.get("stage")
            if stage not in CAPTURE_STAGES:
                errors.append(
                    f"{capture_label}.stage must be start, decision, completion, or recovery"
                )
            elif stage in capture_stages:
                errors.append(f"{prefix}.automation.captures repeats stage {stage}")
            else:
                capture_stages.append(stage)
            path_errors = _text(capture.get("path"), f"{capture_label}.path")
            errors.extend(path_errors)
            if not path_errors:
                _, repository_path_errors = _repo_path(
                    root, str(capture["path"]), f"{capture_label}.path"
                )
                errors.extend(repository_path_errors)
        expected_order = [stage for stage in CAPTURE_STAGES if stage in capture_stages]
        if capture_stages != expected_order:
            errors.append(f"{prefix}.automation.captures are not in journey order")

    runner = automation.get("visual_runner")
    if runner is not None:
        runner_errors = _text(runner, f"{prefix}.automation.visual_runner")
        errors.extend(runner_errors)
        if not runner_errors:
            _, path_errors = _repo_path(root, str(runner), f"{prefix}.automation.visual_runner")
            errors.extend(path_errors)

    if status == "planned" and (tests or captures or runner is not None):
        errors.append(f"{prefix} is planned but declares executable evidence")
    if status == "partial" and not (tests or captures or runner is not None):
        errors.append(f"{prefix} is partial but declares no executable evidence")
    if status == "passing" and (
        not tests or tuple(capture_stages) != CAPTURE_STAGES or runner is None
    ):
        errors.append(
            f"{prefix} cannot be passing without tests, a visual runner, and "
            "ordered start/decision/completion/recovery captures"
        )
    return journey_id, status, errors


def audit_manifest(path: Path = DEFAULT_MANIFEST, *, root: Path = ROOT) -> JourneyContractReport:
    payload = _read_manifest(path)
    manifest, errors = _object(payload, "manifest", {"schema_version", "journeys"})
    if manifest.get("schema_version") != 1:
        errors.append("manifest.schema_version must be 1")
    journeys = manifest.get("journeys")
    if not isinstance(journeys, list) or not journeys:
        errors.append("manifest.journeys must be a non-empty list")
        journeys = []

    ids: list[str] = []
    states = {state: 0 for state in sorted(AUTOMATION_STATES)}
    seen: set[str] = set()
    for index, journey in enumerate(journeys):
        journey_id, status, journey_errors = _validate_journey(root, journey, index)
        errors.extend(journey_errors)
        if journey_id is not None:
            if journey_id in seen:
                errors.append(f"Duplicate journey ID: {journey_id}")
            else:
                seen.add(journey_id)
                ids.append(journey_id)
        if status is not None:
            states[status] += 1
    return JourneyContractReport(str(path), tuple(ids), states, tuple(errors))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate goal-led UI journey contracts and their evidence state.")
    parser.add_argument("--file", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--require-passing", action="append", default=[], metavar="JOURNEY_ID")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    args = _parser().parse_args(argv)
    try:
        report = audit_manifest(args.file, root=args.root)
    except (OSError, UnicodeError, JourneyContractError) as error:
        print(str(error), file=sys.stderr)
        return 2
    result = report.to_dict()
    if args.require_passing:
        payload = _read_manifest(args.file)
        journeys = payload.get("journeys", []) if isinstance(payload, dict) else []
        by_id = {item.get("id"): item for item in journeys if isinstance(item, dict)}
        required_errors = []
        for journey_id in args.require_passing:
            item = by_id.get(journey_id)
            if item is None:
                required_errors.append(f"Required journey is missing: {journey_id}")
            elif not isinstance(item.get("automation"), dict) or item["automation"].get("status") != "passing":
                required_errors.append(f"Required journey is not passing: {journey_id}")
        result["errors"] = [*result["errors"], *required_errors]
        result["status"] = "passed" if not result["errors"] else "failed"
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
