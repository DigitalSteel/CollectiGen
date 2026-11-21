from __future__ import annotations

import re

import pytest
from PIL import Image

import core.automation_repository as automation_repository
from core import (
    ImageRecord, LibraryImageIdentity, TagDatabase,
    TrainingCandidateSelectionService, TrainingGoal, TrainingPackageService,
    TrainingPermissionDisposition,
)
from core.automation_rules import AutomationEngine
from core.tag_database import normalize_tag


def _engine(*, variables=None, combine_rules=(), ignore_rules=()):
    return AutomationEngine({
        "variables": variables or {},
        "merge_rules": [],
        "wildcard_rules": [],
        "combine_rules": list(combine_rules),
        "ignore_rules": list(ignore_rules),
    })


def _reference_match(engine, template, value, bindings):
    """Frozen copy of the pre-local-preparation matcher contract."""
    template = engine._normalize_template(template)
    value = normalize_tag(value)
    bindings = {
        engine._variable_key(key): value
        for key, value in bindings.items()
    }
    if "{" not in template:
        return dict(bindings) if template == value else None
    parts = []
    position = 0
    names = []
    for match in engine.placeholder.finditer(template):
        parts.append(re.escape(template[position:match.start()]))
        name = engine._variable_key(match.group(1))
        names.append(name)
        if name in bindings:
            parts.append(re.escape(bindings[name]))
        else:
            choices = engine.variables.get(name, [])
            if not choices:
                return None
            parts.append(
                f"(?P<v{len(names) - 1}>"
                + "|".join(re.escape(item) for item in sorted(choices, key=len, reverse=True))
                + ")"
            )
        position = match.end()
    parts.append(re.escape(template[position:]))
    found = re.fullmatch("".join(parts), value, re.IGNORECASE)
    if not found:
        return None
    result = dict(bindings)
    for group_index, name in enumerate(names):
        if name not in result:
            captured = found.groupdict().get(f"v{group_index}")
            if captured:
                result[name] = normalize_tag(captured)
    return result


def _reference_find_sources(engine, templates, tags):
    if all("{" not in template for template in templates):
        available = {normalize_tag(tag): tag for tag in tags}
        keys = [normalize_tag(template) for template in templates]
        if len(set(keys)) == len(keys) and all(key in available for key in keys):
            return [available[key] for key in keys], {}
        return None

    def visit(index, used, bindings, matched):
        if index == len(templates):
            return matched, bindings
        for tag_index, tag in enumerate(tags):
            if tag_index in used:
                continue
            updated = _reference_match(engine, templates[index], tag, bindings)
            if updated is None:
                continue
            result = visit(index + 1, used | {tag_index}, updated, matched + [tag])
            if result:
                return result
        return None

    return visit(0, set(), {}, [])


@pytest.mark.parametrize(
    ("variables", "templates", "tags", "bindings"),
    [
        ({}, ["shirt", "blue shirt"], ["shirt", "blue shirt"], {}),
        ({}, ["shirt"], ["Shirt", " shirt "], {}),
        ({"color": ["red", "red blue"]}, ["{color} dress"], ["red blue dress"], {}),
        (
            {"color": ["blue", "red"]},
            ["{color} shirt", "{color} eyes"],
            ["blue shirt", "red shirt", "red eyes"],
            {},
        ),
        ({"color": ["blue"]}, ["{color} shirt", "{color} shirt"], ["blue shirt", "blue shirt"], {}),
        ({"color": ["blue"]}, ["{color} shirt"], [" Blue   Shirt "], {}),
        ({}, ["{missing} shirt"], ["blue shirt"], {}),
        ({"color": ["blue"]}, ["{color} shirt"], ["blue shirt"], {"Color": "BLUE"}),
    ],
)
def test_local_matcher_matches_frozen_reference_on_adversarial_cases(
    variables, templates, tags, bindings,
):
    engine = _engine(variables=variables)

    assert engine._find_sources(templates, tags) == _reference_find_sources(
        engine, templates, tags,
    )
    assert engine._match(templates[0], tags[0], bindings) == _reference_match(
        engine, templates[0], tags[0], bindings,
    )


def test_matcher_preserves_rule_order_display_values_and_automatic_filtering():
    engine = _engine(
        variables={"color": ["blue"]},
        combine_rules=(
            {
                "remove": ["{color} shirt", "{color} eyes"],
                "replace": "{color} person",
                "confidence": 1.0,
            },
            {
                "remove": ["{color} person", "hat"],
                "replace": "portrait",
                "confidence": 0.90,
                "requires_review": True,
            },
        ),
    )
    values = ["Blue Shirt", "BLUE EYES", "hat"]

    projected, steps = engine.project_tags_with_steps(values, automatic_only=True)

    assert projected == ["hat", "blue person"]
    assert [step.sources for step in steps] == [["Blue Shirt", "BLUE EYES"]]
    assert [step.target for step in steps] == ["blue person"]
    manual, manual_steps = engine.project_tags_with_steps(values, automatic_only=False)
    assert manual == ["portrait"]
    assert [step.target for step in manual_steps] == ["blue person", "portrait"]


def test_matcher_applies_training_ignore_before_merge_with_step_evidence():
    engine = _engine(
        combine_rules=({"remove": ["shirt", "hat"], "replace": "portrait", "confidence": 1.0},),
        ignore_rules=({"tag": "watermark"},),
    )

    projected, steps = engine.project_tags_with_steps(["shirt", "watermark", "hat"])

    assert projected == ["portrait"]
    assert [(step.kind, step.sources, step.target) for step in steps] == [
        ("omit", ["watermark"], ""),
        ("combine", ["shirt", "hat"], "portrait"),
    ]


def test_matcher_observes_rule_and_variable_edits_between_calls():
    engine = _engine(
        variables={"color": ["blue"]},
        combine_rules=({"remove": ["{color} shirt"], "replace": "shirt"},),
    )
    assert engine._find_sources(["{color} shirt"], ["blue shirt"]) == (
        ["blue shirt"], {"color": "blue"},
    )
    assert engine.project_tags(["blue shirt"])[0] == ["shirt"]

    # `variables` is the evaluator's current normalized authority, and rules are
    # read for each projection.  No compiled result may survive either edit.
    engine.variables["color"] = ["red"]
    engine.rules["combine_rules"][0]["replace"] = "red garment"

    assert engine._find_sources(["{color} shirt"], ["red shirt"]) == (
        ["red shirt"], {"color": "red"},
    )
    assert engine._find_sources(["{color} shirt"], ["blue shirt"]) is None
    assert engine.project_tags(["red shirt"])[0] == ["red garment"]


def test_matcher_prepares_once_for_many_nonmatching_tags(monkeypatch):
    engine = _engine(variables={"color": ["blue", "red"]})
    prepared = 0
    original = engine._prepare_match

    def counted(template, bindings):
        nonlocal prepared
        prepared += 1
        return original(template, bindings)

    monkeypatch.setattr(engine, "_prepare_match", counted)
    tags = [f"unrelated {index}" for index in range(512)]

    assert engine._find_sources(["{color} shirt"], tags) is None
    assert prepared == 1


def test_matcher_does_not_prepare_an_exhausted_dfs_branch(monkeypatch):
    engine = _engine(variables={"color": ["blue"]})
    prepared = 0
    original = engine._prepare_match

    def counted(template, bindings):
        nonlocal prepared
        prepared += 1
        return original(template, bindings)

    monkeypatch.setattr(engine, "_prepare_match", counted)

    assert engine._find_sources(["{color} shirt", "{color} eyes"], ["blue shirt"]) is None
    assert engine._find_sources(["{color} shirt"], []) is None
    assert prepared == 1


def test_local_matcher_matches_frozen_reference_on_generated_small_corpus():
    palettes = (("blue", "red"), ("red", "green"), ("green", "blue"))
    patterns = (
        ["{color} shirt", "{color} eyes"],
        ["{color} shirt", "{color} shirt"],
        ["literal", "{color} item"],
        ["{color} item", "hat"],
    )
    for index in range(100):
        colors = palettes[index % len(palettes)]
        templates = patterns[index % len(patterns)]
        chosen = colors[index % len(colors)]
        tags = [
            f"{chosen} shirt", f"{chosen} eyes", f"{chosen} item", "hat", "literal",
            f"unrelated {index}",
        ]
        if index % 5 == 0:
            tags.append(f" {chosen} shirt ")
        engine = _engine(variables={"color": list(colors)})
        assert engine._find_sources(templates, tags) == _reference_find_sources(
            engine, templates, tags,
        )


def _package_plan(tmp_path, *, source_root):
    images = []
    identities = {}
    for index, tags in enumerate((
        ["blue shirt", "blue eyes", "hat", "studio"],
        ["red shirt", "red eyes", "hat", "studio"],
    )):
        image = source_root / "library" / f"source-{index}.png"
        image.parent.mkdir(parents=True, exist_ok=True)
        if not image.exists():
            Image.new("RGB", (768 + index, 896), (20, 40, 80)).save(image)
            record = ImageRecord(image)
            record.annotation.sdxl_tags = tags
            record.modified = True
            record.save_sidecar(force=True)
        images.append(image)
        identities[image] = LibraryImageIdentity("synthetic", image.name)
    source_snapshot = {
        path: (path.read_bytes(), path.with_suffix(".tags.json").read_bytes())
        for path in images
    }
    knowledge = TagDatabase(source_root / "tags.json")
    selection = TrainingCandidateSelectionService(knowledge)
    plan = selection.plan(
        images,
        TrainingGoal("Teach a synthetic person", kind="character", base_model_id="sha256:" + "a" * 64),
        identities=identities,
    )
    plan = selection.apply_permission_disposition(
        plan,
        TrainingPermissionDisposition(
            "proceed", "Reviewed this exact synthetic scope for testing.", True,
        ),
    )
    service = TrainingPackageService(knowledge)
    (tmp_path / "exports").mkdir(parents=True)
    package = service.preview(plan, tmp_path / "exports" / "package")
    assert package.ready, package.issues
    result = service.apply(package, package.decision.execution())
    assert result.status == "created", result.issues
    assert {
        path: (path.read_bytes(), path.with_suffix(".tags.json").read_bytes())
        for path in images
    } == source_snapshot
    return plan, package, result, service, source_snapshot


def test_package_manifest_is_identical_to_frozen_matcher_reference(tmp_path, monkeypatch):
    rules = {
        "variables": {"color": ["blue", "red"]},
        "merge_rules": [{
            "remove": ["{color} person", "hat"],
            "replace": "{color} portrait",
            "confidence": 1.0,
        }],
        "wildcard_rules": [{
            "pattern": "{color} portrait",
            "remove": ["studio"],
            "confidence": 1.0,
        }],
        "combine_rules": [{
            "remove": ["{color} shirt", "{color} eyes"],
            "replace": "{color} person",
            "confidence": 1.0,
        }],
        "ignore_rules": [],
    }
    optimized = AutomationEngine(rules)
    monkeypatch.setattr(
        automation_repository, "active_automation_engine", lambda _knowledge=None: optimized,
    )
    optimized_plan, optimized_package, optimized_result, optimized_service, source_before = _package_plan(
        tmp_path / "optimized", source_root=tmp_path / "shared-source",
    )

    reference = AutomationEngine(rules)
    monkeypatch.setattr(
        automation_repository, "active_automation_engine", lambda _knowledge=None: reference,
    )
    with monkeypatch.context() as reference_patch:
        reference_patch.setattr(AutomationEngine, "_match", _reference_match)
        reference_patch.setattr(AutomationEngine, "_find_sources", _reference_find_sources)
        reference_plan, reference_package, reference_result, reference_service, source_after = _package_plan(
            tmp_path / "reference", source_root=tmp_path / "shared-source",
        )

    assert [candidate.caption for candidate in optimized_plan.candidates] == [
        "blue portrait", "red portrait",
    ]
    projected, steps = optimized.project_tags_with_steps(
        ["blue shirt", "blue eyes", "hat", "studio"], automatic_only=True,
    )
    assert projected == ["blue portrait"]
    assert [(step.kind, tuple(step.sources), step.target) for step in steps] == [
        ("combine", ("blue shirt", "blue eyes"), "blue person"),
        ("combine", ("blue person", "hat"), "blue portrait"),
        ("combine", ("blue portrait", "studio"), "blue portrait"),
    ]
    assert {
        (decision["action"], decision["output"])
        for decision in optimized_plan.candidates[0].projection_decisions
        if decision["fact_type"] == "sdxl_tag"
    } == {("combined", "blue portrait")}
    assert optimized_plan.to_manifest_dict() == reference_plan.to_manifest_dict()
    assert optimized_package.candidate_manifest == reference_package.candidate_manifest
    assert optimized_result.manifest_path.read_bytes() == reference_result.manifest_path.read_bytes()
    comparison = optimized_service.compare(
        optimized_result.destination, reference_result.destination,
    )
    assert comparison.identical, comparison.differences
    assert reference_service.verify(reference_result.destination).valid
    assert source_after == source_before
