from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.annotation import (
    CharacterAnnotation,ImageAnnotation,ImageContextAnnotation,ObjectAnnotation,
)
from core.dataset_export import DatasetCaptionExportService
from core.automation_rules import AutomationEngine
from core.character_database import CharacterDatabase
from core.export_profile import (
    HIERARCHY_AS_CONFIRMED,
    HIERARCHY_INCLUDE_BROADER,
    ExportProfile,
    builtin_export_profiles,
    export_profile_by_id,
)
from core.export_profile_store import (
    EXPORT_PROFILE_FORMAT_VERSION,ExportProfileStore,ExportProfileStoreError,
)
from core.image_record import ImageRecord
from core.federated_dataset import LibraryImageIdentity
from core.knowledge_relationships import KnowledgeRelationshipRegistry
from core.relationship_evaluator import RelationshipEvaluator
from core.relationship_store import RelationshipStore
from core.tag_database import TagDatabase


def test_export_profile_round_trip_and_fingerprint_are_deterministic():
    profile = ExportProfile(
        profile_id="user.example",
        version=3,
        name="Example",
        target_model_family="Example family",
        token_budget=225,
        character_groups={"appearance", "pose"},
        vocabulary_assumptions=("reviewed vocabulary",),
    )

    restored = ExportProfile.from_dict(profile.to_dict())

    assert restored == profile
    assert restored.fingerprint() == profile.fingerprint()
    assert restored.provenance()["profile_id"] == "user.example"
    assert restored.provenance()["profile_version"] == 3


def test_repeated_knowledge_projection_reuses_identity_and_relationship_indexes(
    tmp_path,
):
    knowledge = TagDatabase(tmp_path / "tags.json")
    knowledge.add_known_tag("blue eyes", category="appearance")
    knowledge.save()
    image = tmp_path / "image.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["blue eyes"]
    record.modified = True

    assert record.export_caption(knowledge=knowledge, force=True)
    tracked = (record.caption_path, record.sidecar_path)
    mtimes = {path: path.stat().st_mtime_ns for path in tracked}
    assert not ImageRecord(image).export_caption(knowledge=knowledge)

    assert all(path.stat().st_mtime_ns == mtimes[path] for path in tracked)


def test_builtin_export_profiles_have_stable_identity_and_distinct_strategies():
    annotation = ImageAnnotation("example.png")
    annotation.sdxl_tags = ["blue eyes", "solo"]
    annotation.plain_language = ["A person stands beside a window."]
    profiles = builtin_export_profiles()

    assert [profile.profile_id for profile in profiles] == [
        "collectigen.sdxl.tags-and-descriptions",
        "collectigen.sdxl.tags-only",
        "collectigen.plain-language.descriptions-only",
        "collectigen.sdxl.context-aware",
    ]
    assert [profile.effective_format_version for profile in profiles] == [6, 6, 4, 6]
    assert profiles[0].render(annotation) == (
        "blue eyes, solo, A person stands beside a window."
    )
    assert profiles[1].render(annotation) == "blue eyes, solo"
    assert profiles[2].render(annotation) == "A person stands beside a window."
    assert export_profile_by_id("missing").profile_id == profiles[0].profile_id


def test_export_profile_omits_unresolved_template_and_explains_review():
    annotation = ImageAnnotation(
        "template.png",
        sdxl_tags=["solo", "{color} thighhighs"],
    )

    projection = ExportProfile(apply_automation_rules=False).project(annotation)

    assert projection.sdxl_tags == ("solo",)
    decision = next(
        item for item in projection.decisions
        if item.source_value == "{color} thighhighs"
    )
    assert decision.action == "omitted"
    assert "explicit review" in decision.reason


def test_profile_v3_structured_group_order_is_stable_across_round_trip():
    annotation = ImageAnnotation("example.png")
    annotation.global_tags = {
        "rating": ["general"],
        "subject_count": ["1girl", "solo"],
    }
    annotation.scene = {
        "style": ["anime"],
        "action": ["standing"],
    }
    annotation.custom_groups = {
        "Zeta": ["zeta detail"],
        "Alpha": ["alpha detail"],
    }
    profile = ExportProfile(
        version=3,
        hierarchy_policy=HIERARCHY_AS_CONFIRMED,
        apply_system_ordering=False,
        apply_automation_rules=False,
    )

    before = profile.render(annotation)
    restored = ImageAnnotation.from_dict(annotation.to_dict(), annotation.image)
    after = profile.render(restored)

    assert profile.version == 3
    assert before == after
    assert before == (
        "1girl, solo, general, standing, anime, alpha detail, zeta detail"
    )


def test_user_profile_revision_is_separate_from_projection_format():
    annotation = ImageAnnotation("example.png")
    annotation.custom_groups = {
        "Zeta": ["zeta detail"],
        "Alpha": ["alpha detail"],
    }
    profile = ExportProfile(
        profile_id="user.example-profile",
        version=1,
        format_version=3,
        apply_system_ordering=False,
        apply_automation_rules=False,
    )

    restored = ExportProfile.from_dict(profile.to_dict())

    assert restored.version == 1
    assert restored.effective_format_version == 3
    assert restored.render(annotation) == "alpha detail, zeta detail"
    assert restored == profile
    assert restored.fingerprint() == profile.fingerprint()


def test_context_projection_is_explicit_in_format_v5_and_historical_v4_is_unchanged():
    annotation = ImageAnnotation("context.png")
    annotation.scene["location"] = ["indoors"]
    annotation.sdxl_tags = ["window"]
    annotation.tag_identities = {"window": "tag_window"}
    annotation.contexts = [
        ImageContextAnnotation(
            id="ctx_window",
            kind="seen_through",
            owner_kind="tag",
            owner_id="tag_window",
            owner_label="window",
            tags=["beach", "ocean"],
        )
    ]
    historical = ExportProfile(
        version=4, format_version=4, apply_automation_rules=False,
        apply_system_ordering=False,
    )
    current = replace(
        export_profile_by_id("collectigen.sdxl.context-aware"),
        apply_automation_rules=False, apply_system_ordering=False,
    )

    assert historical.render(annotation) == "indoors, window"
    projection = current.project(annotation)
    assert projection.sdxl_tags == ("indoors", "beach", "ocean", "window")
    assert projection.plain_language == ("Beach and ocean are seen through window.",)
    context_decisions = [
        decision for decision in projection.decisions
        if decision.source == "Context / Seen Through Window"
    ]
    assert {decision.source_value for decision in context_decisions} == {
        "beach", "ocean", "Beach and ocean are seen through window.",
    }


@pytest.mark.parametrize(
    ("version", "expected"),
    (
        (1, "long hair, absurdly long hair, window"),
        (2, "long hair, absurdly long hair, lantern, paper lantern, window"),
        (3, "long hair, absurdly long hair, lantern, paper lantern, window"),
        (4, "absurdly long hair, lantern, paper lantern, window"),
    ),
)
def test_historical_projection_formats_keep_exact_relationship_behavior(
    tmp_path, version, expected,
):
    knowledge, evaluator = _hair_relationship_fixture(tmp_path)
    annotation = ImageAnnotation("historical-relationships.png")
    character = CharacterAnnotation(slot=1)
    character.tags["appearance"] = ["long hair", "absurdly long hair"]
    annotation.characters = [character]
    annotation.objects = [
        ObjectAnnotation(slot=1, identity_tag="lantern", tags=["paper lantern"])
    ]
    annotation.sdxl_tags = ["window"]
    annotation.contexts = [
        ImageContextAnnotation(
            id="ctx_window",
            kind="seen_through",
            owner_kind="tag",
            owner_id="window",
            owner_label="window",
            tags=["beach"],
        )
    ]
    profile = ExportProfile.from_dict(
        {
            "version": version,
            "apply_system_ordering": False,
            "apply_automation_rules": False,
        }
    )

    projection = profile.project(
        annotation,
        knowledge=knowledge,
        relationship_evaluator=evaluator,
    )
    restored = ExportProfile.from_dict(profile.to_dict())

    assert projection.render() == expected
    assert "beach" not in projection.sdxl_tags
    assert not any(
        decision.source.startswith("Context /")
        for decision in projection.decisions
    )
    assert restored.fingerprint() == profile.fingerprint()
    assert restored.project(
        annotation,
        knowledge=knowledge,
        relationship_evaluator=evaluator,
    ).render() == expected


def test_builtin_sdxl_profiles_include_object_facts_and_plain_language_omits_them():
    annotation = ImageAnnotation("example.png")
    annotation.objects = [
        ObjectAnnotation(
            slot=1,
            identity_tag="lantern",
            tags=["paper lantern", "blue lantern"],
        )
    ]
    annotation.plain_language = ["A blue paper lantern hangs nearby."]
    profiles = builtin_export_profiles()

    assert profiles[0].version == 6
    assert profiles[0].render(annotation) == (
        "lantern, paper lantern, blue lantern, "
        "A blue paper lantern hangs nearby."
    )
    assert profiles[1].render(annotation) == "lantern, paper lantern, blue lantern"
    assert profiles[2].render(annotation) == (
        "A blue paper lantern hangs nearby."
    )

    object_decisions = [
        decision
        for decision in profiles[0].project(annotation).decisions
        if decision.source.startswith("Object ")
    ]
    assert {decision.source for decision in object_decisions} == {
        "Object 1 / Identity",
        "Object 1 / Traits",
    }
    assert {decision.action for decision in object_decisions} == {"emitted"}


def _assigned_outfit_projection_fixture(tmp_path):
    knowledge = TagDatabase(tmp_path / "tags.json")
    outfit_tag = knowledge.add_known_tag(
        "black rock shooter outfit", category="character_outfit"
    )
    knowledge.add_known_tag("black coat", category="clothing")
    knowledge.save()
    characters = CharacterDatabase(tmp_path / "characters")
    source = characters.add_series("Example Work")
    native = characters.add_character("Native Character", series_id=source.id)
    wearer = characters.add_character("Different Character", series_id=source.id)
    outfit = characters.add_outfit(
        "Black Rock Shooter Outfit",
        character_ids=[native.id],
        series_id=source.id,
        sdxl_tags=["black coat"],
    )
    outfit.knowledge_tag = {"tag_id": outfit_tag.id, "status": "reviewed"}
    annotation = ImageAnnotation("outfit.png")
    annotation.characters = [
        CharacterAnnotation(
            slot=1,
            character_id=wearer.id,
            outfit_ids=[outfit.id],
        )
    ]
    return knowledge, characters, annotation, outfit_tag


def test_format_v6_emits_reviewed_outfit_tag_for_actual_wearer(tmp_path):
    knowledge, characters, annotation, outfit_tag = (
        _assigned_outfit_projection_fixture(tmp_path)
    )
    profile = ExportProfile(
        include_character_names=False,
        include_plain_language=False,
        apply_system_ordering=False,
        apply_automation_rules=False,
    )

    projection = profile.project(annotation, characters, knowledge)

    assert projection.sdxl_tags == (outfit_tag.display, "black coat")
    outfit_identity = next(
        item for item in projection.decisions
        if item.source == "Character 1 / Outfit SDXL Tag"
    )
    assert outfit_identity.action == "emitted"
    assert outfit_identity.output == outfit_tag.display


def test_outfit_projection_is_versioned_optional_and_deduplicated(tmp_path):
    knowledge, characters, annotation, outfit_tag = (
        _assigned_outfit_projection_fixture(tmp_path)
    )
    historical = ExportProfile(
        version=5,
        format_version=5,
        include_character_names=False,
        include_plain_language=False,
        apply_system_ordering=False,
        apply_automation_rules=False,
    )
    disabled = replace(
        ExportProfile(),
        include_character_names=False,
        include_outfit_tags=False,
        include_plain_language=False,
        apply_system_ordering=False,
        apply_automation_rules=False,
    )
    annotation.sdxl_tags = [outfit_tag.display]
    current = replace(disabled, include_outfit_tags=True)

    assert historical.project(annotation, characters, knowledge).sdxl_tags == (
        "black coat",
        outfit_tag.display,
    )
    disabled_projection = disabled.project(annotation, characters, knowledge)
    assert disabled_projection.sdxl_tags == (outfit_tag.display,)
    assert any(
        item.source == "Character 1 / Outfit SDXL Tag"
        and item.action == "omitted"
        for item in disabled_projection.decisions
    )
    current_projection = current.project(annotation, characters, knowledge)
    assert current_projection.sdxl_tags.count(outfit_tag.display) == 1
    assert any(
        item.source_value == outfit_tag.display and item.action == "combined"
        for item in current_projection.decisions
    )


def test_training_txt_preview_emits_assigned_outfit_representative(tmp_path):
    knowledge, characters, annotation, outfit_tag = (
        _assigned_outfit_projection_fixture(tmp_path)
    )
    image = tmp_path / "outfit.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    record.annotation = annotation
    record.modified = True
    record.save_sidecar(force=True, knowledge=knowledge)
    profile = ExportProfile(
        include_character_names=False,
        include_plain_language=False,
        apply_system_ordering=False,
        apply_automation_rules=False,
    )

    plan = DatasetCaptionExportService(knowledge, characters).preview(
        (image,), tmp_path / "training", profile=profile
    )

    assert len(plan.items) == 1
    assert plan.items[0].caption == f"{outfit_tag.display}, black coat"
    decisions = plan.items[0].manifest_entry["projection_decisions"]
    assert any(
        item["source"] == "Character 1 / Outfit SDXL Tag"
        and item["output"] == outfit_tag.display
        for item in decisions
    )


def test_outfit_projection_holds_an_unlinked_name_instead_of_inventing_a_tag(
    tmp_path,
):
    knowledge, characters, annotation, _outfit_tag = (
        _assigned_outfit_projection_fixture(tmp_path)
    )
    outfit_id = annotation.characters[0].outfit_ids[0]
    characters.outfits[outfit_id].knowledge_tag = {}
    profile = ExportProfile(
        include_character_names=False,
        include_plain_language=False,
        apply_system_ordering=False,
        apply_automation_rules=False,
    )

    projection = profile.project(annotation, characters, knowledge)

    assert projection.sdxl_tags == ("black coat",)
    held = next(
        item for item in projection.decisions
        if item.source == "Character 1 / Outfit SDXL Tag"
    )
    assert held.action == "held"
    assert held.source_value == "Black Rock Shooter Outfit"
    assert "did not invent" in held.reason


def test_legacy_profile_snapshot_preserves_object_omission_and_fingerprint():
    legacy = ExportProfile(
        version=1,
        include_object_identities=False,
        include_object_tags=False,
        apply_automation_rules=False,
    )
    payload = legacy.to_dict()
    annotation = ImageAnnotation("example.png")
    annotation.objects = [
        ObjectAnnotation(slot=1, identity_tag="lantern", tags=["paper lantern"])
    ]

    assert "include_object_identities" not in payload
    assert "include_object_tags" not in payload

    restored = ExportProfile.from_dict(payload)

    assert restored == legacy
    assert restored.fingerprint() == legacy.fingerprint()
    assert restored.project(annotation).sdxl_tags == ()
    assert {
        decision.reason for decision in restored.project(annotation).decisions
    } == {
        "Object identities are disabled in the selected profile.",
        "Object traits are disabled in the selected profile.",
    }


def _hair_relationship_fixture(tmp_path):
    knowledge = TagDatabase(tmp_path / "hair-tags.json")
    for value in (
        "short hair",
        "medium hair",
        "long hair",
        "very long hair",
        "absurdly long hair",
    ):
        knowledge.add_known_tag(value, category="appearance_hair_length")
    store = RelationshipStore("data/defaults/relationships.json")
    evaluator = RelationshipEvaluator(
        KnowledgeRelationshipRegistry(store.relationships.values())
    )
    return knowledge, evaluator


def test_relationship_aware_export_keeps_most_specific_hair_per_character(tmp_path):
    knowledge, evaluator = _hair_relationship_fixture(tmp_path)
    annotation = ImageAnnotation("example.png")
    character = CharacterAnnotation(slot=1)
    character.tags["appearance"] = [
        "long hair",
        "very long hair",
        "absurdly long hair",
    ]
    annotation.characters = [character]

    projection = ExportProfile(apply_automation_rules=False).project(
        annotation,
        knowledge=knowledge,
        relationship_evaluator=evaluator,
    )

    assert projection.sdxl_tags == ("absurdly long hair",)
    omitted = [item for item in projection.decisions if item.action == "omitted"]
    assert {item.source_value for item in omitted} == {"long hair", "very long hair"}
    assert all(item.owner_scope == "Character 1" for item in omitted)
    assert all(item.relationship_path for item in omitted)
    assert projection.relationship_fingerprint == evaluator.registry.fingerprint()


def test_relationship_aware_export_holds_same_character_conflict(tmp_path):
    knowledge, evaluator = _hair_relationship_fixture(tmp_path)
    annotation = ImageAnnotation("example.png")
    character = CharacterAnnotation(slot=1)
    character.tags["appearance"] = ["short hair", "very long hair"]
    annotation.characters = [character]

    projection = ExportProfile(apply_automation_rules=False).project(
        annotation,
        knowledge=knowledge,
        relationship_evaluator=evaluator,
    )

    assert set(projection.sdxl_tags) == {"short hair", "very long hair"}
    assert projection.decision_counts()["held"] == 2
    assert {
        item.owner_scope for item in projection.decisions if item.action == "held"
    } == {"Character 1"}


def test_relationship_aware_export_never_crosses_character_or_guesses_owner(tmp_path):
    knowledge, evaluator = _hair_relationship_fixture(tmp_path)
    annotation = ImageAnnotation("example.png")
    first = CharacterAnnotation(slot=1)
    first.tags["appearance"] = ["short hair"]
    second = CharacterAnnotation(slot=2)
    second.tags["appearance"] = ["very long hair"]
    annotation.characters = [first, second]
    annotation.sdxl_tags = ["long hair", "very long hair"]

    projection = ExportProfile(apply_automation_rules=False).project(
        annotation,
        knowledge=knowledge,
        relationship_evaluator=evaluator,
    )

    assert not any(item.action == "held" for item in projection.decisions)
    assert set(projection.sdxl_tags) == {
        "short hair",
        "long hair",
        "very long hair",
    }
    assert any(
        item.source == "General SDXL Tags" and item.source_value == "long hair"
        for item in projection.decisions
    )


def test_include_broader_policy_emits_reviewed_hair_ancestors(tmp_path):
    knowledge, evaluator = _hair_relationship_fixture(tmp_path)
    annotation = ImageAnnotation("example.png")
    character = CharacterAnnotation(slot=1)
    character.tags["appearance"] = ["absurdly long hair"]
    annotation.characters = [character]

    projection = ExportProfile(
        hierarchy_policy=HIERARCHY_INCLUDE_BROADER,
        apply_automation_rules=False,
    ).project(
        annotation,
        knowledge=knowledge,
        relationship_evaluator=evaluator,
    )

    assert set(projection.sdxl_tags) == {
        "long hair",
        "very long hair",
        "absurdly long hair",
    }
    assert {
        item.source_value
        for item in projection.decisions
        if item.source == "Character 1 / Hierarchy"
    } == {"long hair", "very long hair"}


def test_v3_snapshot_defaults_to_as_confirmed_without_fingerprint_drift():
    historical = ExportProfile(
        version=3,
        hierarchy_policy=HIERARCHY_AS_CONFIRMED,
    )
    payload = historical.to_dict()

    assert "hierarchy_policy" not in payload
    restored = ExportProfile.from_dict(payload)
    assert restored == historical
    assert restored.fingerprint() == historical.fingerprint()


def test_relationship_aware_export_keeps_legacy_parent_links_until_migration(tmp_path):
    knowledge = TagDatabase(tmp_path / "legacy-parent-tags.json")
    broader = knowledge.add_known_tag("textured hair", category="appearance_hair")
    detailed = knowledge.add_known_tag("shaggy textured hair", category="appearance_hair")
    detailed.parent_id = broader.id
    knowledge.save()
    annotation = ImageAnnotation("example.png")
    character = CharacterAnnotation(slot=1)
    character.tags["appearance"] = [broader.display, detailed.display]
    annotation.characters = [character]

    projection = ExportProfile(apply_automation_rules=False).project(
        annotation,
        knowledge=knowledge,
    )

    assert projection.sdxl_tags == ("shaggy textured hair",)
    omitted = next(
        item for item in projection.decisions if item.source_value == "textured hair"
    )
    assert omitted.action == "omitted"
    assert omitted.relationship_path[0].startswith("legacy.specificity.")


def test_projection_audits_every_confirmed_fact_source_and_per_image_omission():
    annotation = ImageAnnotation("example.png")
    annotation.global_tags["subject_count"] = ["solo"]
    annotation.visual_style.style_tags = ["anime style"]
    character = CharacterAnnotation(slot=1)
    character.tags["appearance"] = ["blue eyes"]
    annotation.characters = [character]
    annotation.objects = [
        ObjectAnnotation(slot=1, identity_tag="lantern", tags=["paper lantern"])
    ]
    annotation.scene["lighting"] = ["night lighting"]
    annotation.custom_groups = {"reviewed detail": ["glowing"]}
    annotation.sdxl_tags = ["standing", "confirmed absent", "export excluded"]
    annotation.uncategorized = ["rare reviewed fact"]
    annotation.plain_language = ["A person holds a paper lantern."]
    annotation.confirmed_absent = ["confirmed absent"]
    annotation.export_excluded = ["export excluded"]

    projection = ExportProfile(apply_automation_rules=False).project(annotation)
    source_actions = {
        (decision.source, decision.source_value): decision.action
        for decision in projection.decisions
    }

    assert source_actions == {
        ("Global / Subject Count", "solo"): "emitted",
        ("Visual style", "anime style"): "emitted",
        ("Character 1 / Appearance", "blue eyes"): "emitted",
        ("Object 1 / Identity", "lantern"): "emitted",
        ("Object 1 / Traits", "paper lantern"): "emitted",
        ("Scene / Lighting", "night lighting"): "emitted",
        ("Custom / reviewed detail", "glowing"): "emitted",
        ("General SDXL Tags", "standing"): "emitted",
        ("General SDXL Tags", "confirmed absent"): "omitted",
        ("General SDXL Tags", "export excluded"): "omitted",
        ("Uncategorized SDXL Tags", "rare reviewed fact"): "emitted",
        (
            "Plain Language Descriptions",
            "A person holds a paper lantern.",
        ): "emitted",
    }


def test_projection_explains_each_emitted_combined_and_omitted_fact(tmp_path):
    knowledge = TagDatabase(tmp_path / "tags.json")
    canonical = knowledge.add_known_tag(
        "blue striped shirt", category="clothing"
    )
    canonical.aliases.append("azure striped shirt")
    knowledge.add_known_tag("excluded fact", category="other")
    knowledge.add_known_tag("custom fact", category="other")
    knowledge._rebuild_lookup()
    annotation = ImageAnnotation("example.png")
    annotation.sdxl_tags = [
        "azure striped shirt",
        "blue striped shirt",
        "excluded fact",
    ]
    annotation.custom_groups = {"private notes": ["custom fact"]}
    annotation.plain_language = ["A person wears a striped shirt."]
    annotation.export_excluded = ["excluded fact"]
    profile = ExportProfile(
        include_custom_groups=False,
        apply_automation_rules=False,
    )

    projection = profile.project(annotation, knowledge=knowledge)
    by_value = {}
    for decision in projection.decisions:
        by_value.setdefault(decision.source_value, []).append(decision)

    assert projection.sdxl_tags == ("blue striped shirt",)
    assert projection.plain_language == ("A person wears a striped shirt.",)
    assert by_value["azure striped shirt"][0].action == "emitted"
    assert by_value["azure striped shirt"][0].output == "blue striped shirt"
    assert "Canonicalized" in by_value["azure striped shirt"][0].reason
    assert by_value["blue striped shirt"][0].action == "combined"
    assert by_value["excluded fact"][0].action == "omitted"
    assert "explicit training-export exclusion" in by_value["excluded fact"][0].reason
    assert by_value["custom fact"][0].action == "omitted"
    assert by_value["A person wears a striped shirt."][0].action == "emitted"
    assert projection.decision_counts() == {
        "emitted": 2,
        "combined": 1,
        "omitted": 2,
    }


def test_projection_uses_structured_automation_steps_for_combination_explanations(
    monkeypatch,
):
    annotation = ImageAnnotation("example.png")
    annotation.sdxl_tags = ["shirt", "blue shirt"]
    engine = AutomationEngine(
        {
            "variables": {},
            "merge_rules": [
                {
                    "remove": ["shirt", "blue shirt"],
                    "replace": "blue shirt",
                    "confidence": 1.0,
                }
            ],
            "combine_rules": [],
            "wildcard_rules": [],
            "ignore_rules": [],
        }
    )
    monkeypatch.setattr(
        "core.automation_repository.active_automation_engine",
        lambda _knowledge=None: engine,
    )

    projection = ExportProfile().project(annotation)

    assert projection.sdxl_tags == ("blue shirt",)
    assert {decision.action for decision in projection.decisions} == {"combined"}
    assert {decision.output for decision in projection.decisions} == {"blue shirt"}
    assert all(
        "Training automation combined this fact" in decision.reason
        for decision in projection.decisions
    )


def test_app_written_txt_records_exact_projection_profile(tmp_path):
    image = tmp_path / "profiled.png"
    image.write_bytes(b"image")
    profile = export_profile_by_id("collectigen.sdxl.tags-only")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["solo"]
    record.annotation.plain_language = ["A person stands beside a window."]

    record.export_caption(profile=profile, force=True)

    saved = ImageRecord(image)
    state = saved.annotation.projection_state["txt"]
    assert saved.caption_path.read_text(encoding="utf-8") == "solo"
    assert state["profile_id"] == profile.profile_id
    assert state["profile_version"] == profile.version
    assert state["profile_fingerprint"] == profile.fingerprint()
    assert ExportProfile.from_dict(state["profile"]) == profile


def test_separate_training_txt_export_writes_reproducible_profile_manifest(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    image = source / "example.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["solo"]
    record.annotation.plain_language = ["A person stands beside a window."]
    record.modified = True
    record.save_sidecar(force=True)
    profile = export_profile_by_id("collectigen.sdxl.tags-only")
    output = tmp_path / "training"
    result = DatasetCaptionExportService(
        TagDatabase(tmp_path / "tags.json")
    ).export([image], output, dataset_root=source, profile=profile)

    assert (output / "example.txt").read_text(encoding="utf-8") == "solo"
    assert not image.with_suffix(".txt").exists()
    assert result.manifest_path == output / "collectigen-training-export.json"
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["profile_id"] == profile.profile_id
    assert manifest["profile_version"] == profile.version
    assert manifest["profile_fingerprint"] == profile.fingerprint()
    assert manifest["counts"] == {
        "exported": 1,
        "excluded_by_rating": 0,
        "empty": 0,
        "failed": 0,
    }
    assert manifest["captions"][0]["caption"] == "example.txt"
    assert manifest["captions"][0]["decision_counts"] == {
        "emitted": 1,
        "combined": 0,
        "omitted": 1,
    }
    assert {
        item["source_value"]: item["action"]
        for item in manifest["captions"][0]["projection_decisions"]
    } == {
        "solo": "emitted",
        "A person stands beside a window.": "omitted",
    }


def test_training_export_keeps_duplicate_relative_names_distinct_by_library_identity(tmp_path):
    first=tmp_path/"personal"/"same.png"
    second=tmp_path/"friends"/"same.png"
    first.parent.mkdir(); second.parent.mkdir()
    for image,tag in ((first,"solo"),(second,"group")):
        image.write_bytes(b"image")
        record=ImageRecord(image); record.annotation.sdxl_tags=[tag]
        record.modified=True; record.save_sidecar(force=True)
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    output=tmp_path/"training"
    identities={
        first:LibraryImageIdentity("library-personal","same.png"),
        second:LibraryImageIdentity("library-friends","same.png"),
    }

    result=DatasetCaptionExportService(
        TagDatabase(tmp_path/"tags.json")
    ).export(
        [first,second],output,profile=profile,image_identities=identities,
    )

    manifest=json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert len(result.exported)==2
    assert len({path.parent for path in result.exported})==2
    assert {item["source"]["library_id"] for item in manifest["captions"]}=={
        "library-personal","library-friends",
    }
    assert all(
        item["source"]["relative_image_path"]=="same.png"
        for item in manifest["captions"]
    )


def _training_image(path,tag):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(b"image")
    record=ImageRecord(path)
    record.annotation.sdxl_tags=[tag]
    record.modified=True
    record.save_sidecar(force=True)
    return path


def test_training_export_preview_discloses_create_replace_current_and_collision(
    tmp_path,
):
    first=_training_image(tmp_path/"source"/"first.png","solo")
    second=_training_image(tmp_path/"source"/"second.png","group")
    third=_training_image(tmp_path/"elsewhere"/"third.png","outdoors")
    output=tmp_path/"training"
    output.mkdir()
    (output/"first.txt").write_text("old",encoding="utf-8")
    (output/"second.txt").write_text("group",encoding="utf-8")
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")

    plan=service.preview(
        (first,second,third),output,dataset_root=tmp_path/"source",
        profile=profile,
    )

    assert [item.disposition for item in plan.items]==[
        "replace","current","create",
    ]
    assert plan.write_count==2
    assert plan.available_count==3
    assert plan.manifest_disposition=="create"
    assert not (output/"third.txt").exists()
    assert (output/"first.txt").read_text(encoding="utf-8")=="old"

    identities={
        first:LibraryImageIdentity("same-library","same.png"),
        second:LibraryImageIdentity("same-library","same.png"),
    }
    collision=service.preview(
        (first,second),output,profile=profile,image_identities=identities,
    )
    assert [item.disposition for item in collision.items]==[
        "collision","collision",
    ]
    assert collision.write_count==0


def test_training_export_is_backup_first_restorable_and_stale_safe(tmp_path):
    image=_training_image(tmp_path/"source"/"sample.png","solo")
    output=tmp_path/"training"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    first=service.export(
        (image,),output,dataset_root=image.parent,profile=profile,
    )
    assert first.created==[output/"sample.txt"]
    before_manifest=(output/service.MANIFEST_NAME).read_bytes()
    before_caption_mtime=(output/"sample.txt").stat().st_mtime_ns
    before_manifest_mtime=(output/service.MANIFEST_NAME).stat().st_mtime_ns

    record=ImageRecord(image)
    record.annotation.sdxl_tags=["group"]
    record.modified=True
    record.save_sidecar(force=True)
    plan=service.preview(
        (image,),output,dataset_root=image.parent,profile=profile,
    )
    assert plan.items[0].disposition=="replace"
    result=service.apply(plan)

    assert result.replaced==[output/"sample.txt"]
    assert (output/"sample.txt").read_text(encoding="utf-8")=="group"
    assert result.recovery_manifest is not None
    assert result.recovery_manifest.parent.parent==service.backup_root(output)
    recovery=json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    assert recovery["status"]=="complete"
    assert all(entry["state"]=="written" for entry in recovery["entries"])
    operation=service._journal(output).latest(
        kind="training_txt_export",statuses=("complete",),
    )
    assert operation is not None and len(operation.changes)==2
    recovery_after={
        entry["target"]:entry["after"] for entry in recovery["entries"]
    }
    assert all(
        service._journal(output).load_snapshot(change["after"])
        ==recovery_after[change["item"]]
        for change in operation.changes
    )
    recovery["status"]="applying"
    result.recovery_manifest.write_text(
        json.dumps(recovery),encoding="utf-8",
    )

    restored=service.restore_latest(output)
    assert set(restored.restored)=={
        output/"sample.txt",output/service.MANIFEST_NAME,
    }
    assert (output/"sample.txt").read_text(encoding="utf-8")=="solo"
    assert (output/service.MANIFEST_NAME).read_bytes()==before_manifest
    assert (output/"sample.txt").stat().st_mtime_ns==before_caption_mtime
    assert (output/service.MANIFEST_NAME).stat().st_mtime_ns==before_manifest_mtime

    stale_plan=service.preview(
        (image,),output,dataset_root=image.parent,profile=profile,
    )
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["outdoors"]
    record.modified=True
    record.save_sidecar(force=True)
    stale=service.apply(stale_plan)
    assert stale.stale==[image]
    assert stale.exported==[]
    assert (output/"sample.txt").read_text(encoding="utf-8")=="solo"


def test_training_export_noop_preserves_caption_and_manifest_timestamps(tmp_path):
    image=_training_image(tmp_path/"source"/"sample.png","solo")
    output=tmp_path/"training"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    service.export((image,),output,dataset_root=image.parent,profile=profile)
    caption=output/"sample.txt"
    manifest=output/service.MANIFEST_NAME
    fixed_ns=1_700_000_000_000_000_000
    os.utime(caption,ns=(fixed_ns,fixed_ns))
    os.utime(manifest,ns=(fixed_ns,fixed_ns))
    recovery_count=len(service.recovery_manifests(output))

    plan=service.preview(
        (image,),output,dataset_root=image.parent,profile=profile,
    )
    result=service.apply(plan)

    assert plan.items[0].disposition=="current"
    assert plan.manifest_disposition=="current"
    assert result.exported==[]
    assert result.current==[caption]
    assert caption.stat().st_mtime_ns==fixed_ns
    assert manifest.stat().st_mtime_ns==fixed_ns
    assert len(service.recovery_manifests(output))==recovery_count


def test_training_export_cancel_keeps_verified_partial_result_and_can_restore(
    tmp_path,
):
    first=_training_image(tmp_path/"source"/"first.png","solo")
    second=_training_image(tmp_path/"source"/"second.png","group")
    output=tmp_path/"training"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    plan=service.preview(
        (first,second),output,dataset_root=first.parent,profile=profile,
    )
    checks=iter((False,True))

    result=service.apply(plan,should_cancel=lambda:next(checks))

    assert result.cancelled
    assert result.created==[output/"first.txt"]
    assert result.not_processed==[second]
    assert not (output/service.MANIFEST_NAME).exists()
    assert json.loads(
        result.recovery_manifest.read_text(encoding="utf-8")
    )["status"]=="cancelled"

    restored=service.restore_latest(output)
    assert output/"first.txt" in restored.restored
    assert not (output/"first.txt").exists()


def test_training_export_restore_refuses_newer_output_without_partial_restore(
    tmp_path,
):
    image=_training_image(tmp_path/"source"/"sample.png","solo")
    output=tmp_path/"training"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    service.export((image,),output,dataset_root=image.parent,profile=profile)
    target=output/"sample.txt"
    target.write_text("newer external work",encoding="utf-8")

    restored=service.restore_latest(output)

    assert restored.restored==[]
    assert restored.held==[target]
    assert target.read_text(encoding="utf-8")=="newer external work"
    assert (output/service.MANIFEST_NAME).exists()


def test_training_export_insufficient_space_stops_before_backup_or_write(
    monkeypatch,tmp_path,
):
    image=_training_image(tmp_path/"source"/"sample.png","solo")
    output=tmp_path/"training"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    monkeypatch.setattr(
        "core.dataset_export.shutil.disk_usage",
        lambda _path:SimpleNamespace(free=0),
    )

    plan=service.preview(
        (image,),output,dataset_root=image.parent,profile=profile,
    )
    result=service.apply(plan)

    assert not plan.space_sufficient
    assert result.exported==[]
    assert result.not_processed==[image]
    assert result.failed and "required free space" in result.failed[0][1]
    assert not output.exists()
    assert not service.backup_root(output).exists()


def test_training_export_lost_free_space_check_stops_before_backup_or_write(
    monkeypatch,tmp_path,
):
    image=_training_image(tmp_path/"source"/"sample.png","solo")
    output=tmp_path/"training"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    plan=service.preview(
        (image,),output,dataset_root=image.parent,profile=profile,
    )
    assert plan.space_sufficient
    monkeypatch.setattr(service,"_available_space",lambda _path:None)

    result=service.apply(plan)

    assert result.exported==[]
    assert result.not_processed==[image]
    assert result.failed and "required free space" in result.failed[0][1]
    assert not output.exists()
    assert not service.backup_root(output).exists()


def test_training_export_backup_failure_stops_before_write_and_cleans_preflight(
    monkeypatch,tmp_path,
):
    import core.dataset_export as export_module

    image=_training_image(tmp_path/"source"/"sample.png","solo")
    output=tmp_path/"training"
    output.mkdir()
    target=output/"sample.txt"
    target.write_text("previous caption",encoding="utf-8")
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    plan=service.preview(
        (image,),output,dataset_root=image.parent,profile=profile,
    )
    real_copy2=export_module.shutil.copy2

    def fail_backup(source,destination,*args,**kwargs):
        if Path(source)==target:
            raise PermissionError("synthetic backup failure")
        return real_copy2(source,destination,*args,**kwargs)

    monkeypatch.setattr(export_module.shutil,"copy2",fail_backup)
    result=service.apply(plan)

    assert result.exported==[]
    assert result.not_processed==[image]
    assert result.failed and "synthetic backup failure" in result.failed[0][1]
    assert target.read_text(encoding="utf-8")=="previous caption"
    assert service.recovery_manifests(output)==[]
    backup_root=service.backup_root(output)
    assert not backup_root.exists() or not list(backup_root.glob("export_*"))


def test_training_export_refuses_redirected_backup_root(monkeypatch,tmp_path):
    image=_training_image(tmp_path/"source"/"sample.png","solo")
    output=tmp_path/"training"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    plan=service.preview(
        (image,),output,dataset_root=image.parent,profile=profile,
    )
    backup_root=service.backup_root(output)
    real_is_symlink=Path.is_symlink
    monkeypatch.setattr(
        Path,"is_symlink",
        lambda path:path==backup_root or real_is_symlink(path),
    )

    result=service.apply(plan)

    assert result.exported==[]
    assert result.not_processed==[image]
    assert result.failed and "redirects outside" in result.failed[0][1]
    assert not output.exists()


def test_training_export_write_failure_restores_verified_previous_target(
    monkeypatch,tmp_path,
):
    import core.dataset_export as export_module

    image=_training_image(tmp_path/"source"/"sample.png","solo")
    output=tmp_path/"training"
    output.mkdir()
    target=output/"sample.txt"
    target.write_text("previous caption",encoding="utf-8")
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    plan=service.preview(
        (image,),output,dataset_root=image.parent,profile=profile,
    )
    original=export_module._write_verified_text

    def fail_target(path,value):
        if Path(path)==target:
            target.write_text("incomplete replacement",encoding="utf-8")
            raise RuntimeError("synthetic verification failure")
        return original(path,value)

    monkeypatch.setattr(export_module,"_write_verified_text",fail_target)
    result=service.apply(plan)

    assert result.exported==[]
    assert result.failed and "synthetic verification failure" in result.failed[0][1]
    assert target.read_text(encoding="utf-8")=="previous caption"
    recovery=json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    caption_entry=next(
        entry for entry in recovery["entries"]
        if entry["target"]=="sample.txt"
    )
    assert caption_entry["state"]=="restored_after_failure"


def test_training_export_holds_manifest_changed_after_caption_write(
    monkeypatch,tmp_path,
):
    import core.dataset_export as export_module

    image=_training_image(tmp_path/"source"/"sample.png","solo")
    output=tmp_path/"training"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    service.export((image,),output,dataset_root=image.parent,profile=profile)
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["group"]
    record.modified=True
    record.save_sidecar(force=True)
    plan=service.preview(
        (image,),output,dataset_root=image.parent,profile=profile,
    )
    manifest=output/service.MANIFEST_NAME
    target=output/"sample.txt"
    original=export_module._write_verified_text

    def change_manifest_after_caption(path,value):
        original(path,value)
        if Path(path)==target:
            manifest.write_text('{"external": true}\n',encoding="utf-8")

    monkeypatch.setattr(
        export_module,"_write_verified_text",change_manifest_after_caption,
    )
    result=service.apply(plan)

    assert result.replaced==[target]
    assert result.stale==[manifest]
    assert not result.manifest_updated
    assert target.read_text(encoding="utf-8")=="group"
    assert json.loads(manifest.read_text(encoding="utf-8"))=={
        "external":True,
    }
    recovery=json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    assert recovery["status"]=="failed"
    restored=service.restore_latest(output)
    assert restored.restored==[]
    assert restored.held==[manifest]
    assert target.read_text(encoding="utf-8")=="group"


def test_adjacent_training_export_is_one_profiled_backup_first_plan(tmp_path):
    first=_training_image(tmp_path/"library-a"/"first.png","solo")
    second=_training_image(tmp_path/"library-b"/"second.png","group")
    first_txt=first.with_suffix(".txt")
    first_txt.write_text("previous first",encoding="utf-8")
    backup=tmp_path/"protected-external-writes"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")

    plan=service.preview(
        (first,second),None,profile=profile,destination_mode="adjacent",
        backup_enabled=True,backup_directory=backup,
        external_policy_fingerprint="policy-fingerprint",
        privacy_confirmation_required=True,
        privacy_message="Synthetic cross-zone confirmation.",
    )

    assert plan.destination_mode=="adjacent"
    assert plan.manifest_path is None
    assert plan.manifest_disposition=="none"
    assert [item.target for item in plan.items]==[
        first.with_suffix(".txt"),second.with_suffix(".txt"),
    ]
    assert [item.disposition for item in plan.items]==["replace","create"]
    refused=service.apply(
        plan,external_policy_fingerprint="policy-fingerprint",
    )
    assert refused.exported==[]
    assert "cross-zone" in refused.failed[0][1]
    stale_policy=service.apply(
        plan,privacy_confirmed=True,
        external_policy_fingerprint="changed-policy",
    )
    assert stale_policy.exported==[]
    assert "policy changed" in stale_policy.failed[0][1]

    result=service.apply(
        plan,privacy_confirmed=True,
        external_policy_fingerprint="policy-fingerprint",
    )

    assert result.replaced==[first.with_suffix(".txt")]
    assert result.created==[second.with_suffix(".txt")]
    assert first_txt.read_text(encoding="utf-8")=="solo"
    assert second.with_suffix(".txt").read_text(encoding="utf-8")=="group"
    assert result.recovery_manifest is not None
    assert result.recovery_manifest.parent.parent==(
        backup/"training-txt-export"
    )
    recovery=json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    assert recovery["destination_mode"]=="adjacent"
    assert recovery["scope_fingerprint"]==plan.scope_fingerprint

    restored=service.restore_latest_for_plan(plan)
    assert set(restored.restored)=={
        first.with_suffix(".txt"),second.with_suffix(".txt"),
    }
    assert first_txt.read_text(encoding="utf-8")=="previous first"
    assert not second.with_suffix(".txt").exists()


def test_adjacent_training_export_can_run_without_backup_when_policy_is_off(
    tmp_path,
):
    image=_training_image(tmp_path/"library"/"sample.png","solo")
    target=image.with_suffix(".txt")
    target.write_text("previous",encoding="utf-8")
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    plan=service.preview(
        (image,),None,profile=profile,destination_mode="adjacent",
        backup_enabled=False,
    )

    result=service.apply(plan)

    assert result.replaced==[target]
    assert target.read_text(encoding="utf-8")=="solo"
    assert result.recovery_manifest is None
    assert service.recovery_manifests_for_plan(plan)==[]
    assert service.restore_latest_for_plan(plan).recovery_manifest is None


def test_policy_off_does_not_hide_prior_protected_adjacent_recovery(tmp_path):
    image=_training_image(tmp_path/"library"/"sample.png","solo")
    target=image.with_suffix(".txt")
    target.write_text("previous",encoding="utf-8")
    backup=tmp_path/"protected-external-writes"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    protected=service.preview(
        (image,),None,profile=profile,destination_mode="adjacent",
        backup_enabled=True,backup_directory=backup,
    )
    result=service.apply(protected)
    off=service.preview(
        (image,),None,profile=profile,destination_mode="adjacent",
        backup_enabled=False,backup_directory=backup,
    )

    assert service.latest_recovery_for_plan(off)==result.recovery_manifest
    restored=service.restore_latest_for_plan(off)
    assert restored.restored==[target]
    assert target.read_text(encoding="utf-8")=="previous"


def test_shared_policy_keeps_legacy_separate_folder_recovery_discoverable(
    tmp_path,
):
    image=_training_image(tmp_path/"library"/"sample.png","solo")
    output=tmp_path/"training"
    output.mkdir()
    target=output/"sample.txt"
    target.write_text("previous",encoding="utf-8")
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    legacy_plan=service.preview(
        (image,),output,dataset_root=image.parent,profile=profile,
    )
    legacy_result=service.apply(legacy_plan)
    recovery=json.loads(
        legacy_result.recovery_manifest.read_text(encoding="utf-8")
    )
    recovery.pop("destination_mode",None)
    recovery.pop("scope_fingerprint",None)
    recovery.pop("backup_directory",None)
    legacy_result.recovery_manifest.write_text(
        json.dumps(recovery),encoding="utf-8",
    )
    current_plan=service.preview(
        (image,),output,dataset_root=image.parent,profile=profile,
        backup_enabled=True,
        backup_directory=tmp_path/"shared-external-write-backups",
    )

    assert service.latest_recovery_for_plan(current_plan)==(
        legacy_result.recovery_manifest
    )
    restored=service.restore_latest_for_plan(current_plan)
    assert target in restored.restored
    assert target.read_text(encoding="utf-8")=="previous"


def test_plan_scoped_recovery_inspection_refuses_unreadable_record(
    monkeypatch,tmp_path,
):
    image=_training_image(tmp_path/"library"/"sample.png","solo")
    backup=tmp_path/"protected-external-writes"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    plan=service.preview(
        (image,),None,profile=profile,destination_mode="adjacent",
        backup_enabled=True,backup_directory=backup,
    )
    result=service.apply(plan)
    current=service.preview(
        (image,),None,profile=profile,destination_mode="adjacent",
        backup_enabled=True,backup_directory=backup,
    )
    real_read_text=Path.read_text

    def refuse_recovery(path,*args,**kwargs):
        if path==result.recovery_manifest:
            raise PermissionError("synthetic recovery denial")
        return real_read_text(path,*args,**kwargs)

    monkeypatch.setattr(Path,"read_text",refuse_recovery)

    with pytest.raises(RuntimeError,match="could not be verified"):
        service.latest_recovery_for_plan(current)


def test_adjacent_training_restore_rejects_target_outside_frozen_scope(tmp_path):
    image=_training_image(tmp_path/"library"/"sample.png","solo")
    backup=tmp_path/"protected-external-writes"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    plan=service.preview(
        (image,),None,profile=profile,destination_mode="adjacent",
        backup_enabled=True,backup_directory=backup,
    )
    result=service.apply(plan)
    recovery=json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    recovery["entries"][0]["target"]=str(tmp_path/"outside.txt")
    result.recovery_manifest.write_text(
        json.dumps(recovery),encoding="utf-8",
    )

    with pytest.raises(RuntimeError,match="frozen adjacent scope"):
        service.restore_latest_for_plan(plan)

    assert image.with_suffix(".txt").read_text(encoding="utf-8")=="solo"
    assert not (tmp_path/"outside.txt").exists()


def test_adjacent_training_cancel_keeps_verified_partial_result_and_restores(
    tmp_path,
):
    first=_training_image(tmp_path/"library"/"first.png","solo")
    second=_training_image(tmp_path/"library"/"second.png","group")
    first_txt=first.with_suffix(".txt")
    first_txt.write_text("previous",encoding="utf-8")
    backup=tmp_path/"protected-external-writes"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    plan=service.preview(
        (first,second),None,
        profile=export_profile_by_id("collectigen.sdxl.tags-only"),
        destination_mode="adjacent",backup_enabled=True,
        backup_directory=backup,
    )
    checks=iter((False,True))

    result=service.apply(plan,should_cancel=lambda:next(checks))

    assert result.cancelled
    assert result.replaced==[first_txt]
    assert result.not_processed==[second]
    assert first_txt.read_text(encoding="utf-8")=="solo"
    assert not second.with_suffix(".txt").exists()
    assert json.loads(
        result.recovery_manifest.read_text(encoding="utf-8")
    )["status"]=="cancelled"

    restored=service.restore_latest_for_plan(plan)
    assert restored.restored==[first_txt]
    assert first_txt.read_text(encoding="utf-8")=="previous"


def test_adjacent_training_restore_holds_all_when_one_target_is_newer(tmp_path):
    first=_training_image(tmp_path/"library"/"first.png","solo")
    second=_training_image(tmp_path/"library"/"second.png","group")
    first_txt=first.with_suffix(".txt")
    second_txt=second.with_suffix(".txt")
    first_txt.write_text("old first",encoding="utf-8")
    second_txt.write_text("old second",encoding="utf-8")
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    plan=service.preview(
        (first,second),None,
        profile=export_profile_by_id("collectigen.sdxl.tags-only"),
        destination_mode="adjacent",backup_enabled=True,
        backup_directory=tmp_path/"protected-external-writes",
    )
    service.apply(plan)
    second_txt.write_text("newer external work",encoding="utf-8")

    restored=service.restore_latest_for_plan(plan)

    assert restored.restored==[]
    assert restored.held==[second_txt]
    assert first_txt.read_text(encoding="utf-8")=="solo"
    assert second_txt.read_text(encoding="utf-8")=="newer external work"


def test_adjacent_training_backup_failure_stops_before_every_write(
    monkeypatch,tmp_path,
):
    import core.dataset_export as export_module

    first=_training_image(tmp_path/"library"/"first.png","solo")
    second=_training_image(tmp_path/"library"/"second.png","group")
    first_txt=first.with_suffix(".txt")
    second_txt=second.with_suffix(".txt")
    first_txt.write_text("old first",encoding="utf-8")
    second_txt.write_text("old second",encoding="utf-8")
    backup=tmp_path/"protected-external-writes"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    plan=service.preview(
        (first,second),None,
        profile=export_profile_by_id("collectigen.sdxl.tags-only"),
        destination_mode="adjacent",backup_enabled=True,
        backup_directory=backup,
    )
    real_copy2=export_module.shutil.copy2

    def fail_second(source,destination,*args,**kwargs):
        if Path(source)==second_txt:
            raise PermissionError("synthetic adjacent backup failure")
        return real_copy2(source,destination,*args,**kwargs)

    monkeypatch.setattr(export_module.shutil,"copy2",fail_second)
    result=service.apply(plan)

    assert result.exported==[]
    assert result.not_processed==[first,second]
    assert "synthetic adjacent backup failure" in result.failed[0][1]
    assert first_txt.read_text(encoding="utf-8")=="old first"
    assert second_txt.read_text(encoding="utf-8")=="old second"
    root=backup/"training-txt-export"
    assert not root.exists() or not list(root.glob("export_*"))


def test_adjacent_training_refuses_backup_root_redirected_after_preview(
    monkeypatch,tmp_path,
):
    image=_training_image(tmp_path/"library"/"sample.png","solo")
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    plan=service.preview(
        (image,),None,
        profile=export_profile_by_id("collectigen.sdxl.tags-only"),
        destination_mode="adjacent",backup_enabled=True,
        backup_directory=tmp_path/"protected-external-writes",
    )
    selected=plan.backup_directory
    real_is_symlink=Path.is_symlink
    monkeypatch.setattr(
        Path,"is_symlink",
        lambda path:path==selected or real_is_symlink(path),
    )

    result=service.apply(plan)

    assert result.exported==[]
    assert result.not_processed==[image]
    assert "redirects" in result.failed[0][1]
    assert not image.with_suffix(".txt").exists()


def test_adjacent_training_noop_preserves_timestamp_and_adds_no_recovery(
    tmp_path,
):
    image=_training_image(tmp_path/"library"/"sample.png","solo")
    backup=tmp_path/"protected-external-writes"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    first=service.preview(
        (image,),None,profile=profile,destination_mode="adjacent",
        backup_enabled=True,backup_directory=backup,
    )
    service.apply(first)
    target=image.with_suffix(".txt")
    timestamp=target.stat().st_mtime_ns
    recovery_count=len(service.recovery_manifests_for_plan(first))

    current=service.preview(
        (image,),None,profile=profile,destination_mode="adjacent",
        backup_enabled=True,backup_directory=backup,
    )
    result=service.apply(current)

    assert current.items[0].disposition=="current"
    assert result.current==[target]
    assert result.exported==[]
    assert target.stat().st_mtime_ns==timestamp
    assert len(service.recovery_manifests_for_plan(current))==recovery_count


@pytest.mark.parametrize("mutation",("escape","duplicate"))
def test_training_export_recovery_rejects_unsafe_or_duplicate_targets(
    tmp_path,mutation,
):
    image=_training_image(tmp_path/"source"/"sample.png","solo")
    output=tmp_path/"training"
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    result=service.export(
        (image,),output,dataset_root=image.parent,profile=profile,
    )
    recovery=json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    if mutation=="escape":
        recovery["entries"][0]["target"]="../outside.txt"
    else:
        recovery["entries"][1]["target"]=recovery["entries"][0]["target"]
    result.recovery_manifest.write_text(
        json.dumps(recovery),encoding="utf-8",
    )

    with pytest.raises((ValueError,RuntimeError)):
        service.restore_latest(output)

    assert (output/"sample.txt").read_text(encoding="utf-8")=="solo"
    assert not (tmp_path/"outside.txt").exists()


def test_user_profile_store_creates_versions_and_preserves_future_fields(tmp_path):
    path = tmp_path / "export_profiles.json"
    source = export_profile_by_id("collectigen.sdxl.tags-only")
    initial = replace(
        source,
        profile_id="user.example-profile",
        version=1,
        format_version=3,
        name="Example profile",
    )
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "future_store_field": {"keep": True},
                "profiles": [
                    {
                        **initial.to_dict(),
                        "future_profile_field": ["keep", "exactly"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    store = ExportProfileStore(path)
    before = store.resolve(initial.profile_id)

    result = store.save_profile(
        replace(before, description="A deliberately revised profile."),
        expected_fingerprint=before.fingerprint(),
    )

    assert result.changed
    assert result.profile.version == 2
    assert result.profile.format_version == 3
    assert result.backup_directory is not None
    assert (result.backup_directory / path.name).exists()
    manifest = json.loads(
        (result.backup_directory / "recovery.json").read_text(encoding="utf-8")
    )
    assert manifest["status"] == "complete"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["future_store_field"] == {"keep": True}
    assert payload["profiles"][0]["future_profile_field"] == ["keep", "exactly"]
    assert ExportProfileStore(path).resolve(initial.profile_id).version == 2


def test_user_profile_store_duplicate_delete_and_stale_guards(tmp_path):
    path = tmp_path / "export_profiles.json"
    first = ExportProfileStore(path)
    stale = ExportProfileStore(path)

    created = first.duplicate(
        export_profile_by_id("collectigen.sdxl.tags-and-descriptions"),
        "Character training",
    ).profile

    assert created.version == 1
    assert created.format_version == 6
    assert first.resolve(created.profile_id) == created
    with pytest.raises(ExportProfileStoreError, match="changed"):
        stale.duplicate(created, "Stale copy")

    backup = first.delete_profile(
        created.profile_id,
        expected_fingerprint=created.fingerprint(),
    )

    assert backup.exists()
    assert created.profile_id not in ExportProfileStore(path).profiles_by_id
    assert len(ExportProfileStore(path).all_profiles()) == 4


def test_user_profile_store_rolls_back_failed_readback(tmp_path, monkeypatch):
    import core.export_profile_store as profile_store_module

    path = tmp_path / "export_profiles.json"
    path.write_text(
        json.dumps({"schema_version": 1, "profiles": []}) + "\n",
        encoding="utf-8",
    )
    original = path.read_bytes()
    store = ExportProfileStore(path)
    real_atomic_json = profile_store_module._atomic_json

    def corrupt_target(target, payload):
        if target == path:
            profile_store_module._atomic_bytes(target, b"{}\n")
        else:
            real_atomic_json(target, payload)

    monkeypatch.setattr(profile_store_module, "_atomic_json", corrupt_target)

    with pytest.raises(ExportProfileStoreError, match="read-back"):
        store.duplicate(
            export_profile_by_id("collectigen.sdxl.tags-only"),
            "Rollback profile",
        )

    assert path.read_bytes() == original
    manifests = list((tmp_path / "backups" / "export-profiles").glob("*/recovery.json"))
    assert len(manifests) == 1
    assert json.loads(manifests[0].read_text(encoding="utf-8"))["status"] == "rolled_back"


def test_unreadable_user_profile_store_keeps_builtins_and_refuses_changes(tmp_path):
    path = tmp_path / "export_profiles.json"
    path.write_text("{broken", encoding="utf-8")
    original = path.read_bytes()
    store = ExportProfileStore(path)

    assert len(store.all_profiles()) == 4
    assert store.load_error
    assert not store.writable
    with pytest.raises(ExportProfileStoreError, match="left unchanged"):
        store.duplicate(
            export_profile_by_id("collectigen.sdxl.tags-only"),
            "Must not save",
        )
    assert path.read_bytes() == original


def test_unavailable_user_profile_store_keeps_builtins_and_reports_error(
    tmp_path, monkeypatch
):
    path = tmp_path / "export_profiles.json"
    path.write_text('{"schema_version": 1, "profiles": []}\n', encoding="utf-8")
    real_read_bytes = type(path).read_bytes

    def unavailable(target):
        if target == path:
            raise PermissionError("synthetic unavailable file")
        return real_read_bytes(target)

    monkeypatch.setattr(type(path), "read_bytes", unavailable)
    store = ExportProfileStore(path)

    assert len(store.all_profiles()) == 4
    assert "synthetic unavailable file" in store.load_error
    with pytest.raises(ExportProfileStoreError, match="left unchanged"):
        store.duplicate(
            export_profile_by_id("collectigen.sdxl.tags-only"),
            "Must not save",
        )


def test_future_user_profile_is_preserved_but_not_selected_or_edited(tmp_path):
    path = tmp_path / "export_profiles.json"
    future = {
        **ExportProfile(
            profile_id="user.future-profile",
            version=7,
            format_version=99,
            name="Future profile",
        ).to_dict(),
        "future_renderer_option": {"mode": "new"},
    }
    path.write_text(
        json.dumps({"schema_version": 1, "profiles": [future]}) + "\n",
        encoding="utf-8",
    )
    store = ExportProfileStore(path)

    assert "user.future-profile" not in store.profiles_by_id
    assert len(store.all_profiles()) == 4
    assert any("newer projection format" in issue.message for issue in store.issues)

    store.duplicate(
        export_profile_by_id("collectigen.sdxl.tags-only"),
        "Current profile",
    )
    payload = json.loads(path.read_text(encoding="utf-8"))
    preserved = next(
        item for item in payload["profiles"] if item["profile_id"] == "user.future-profile"
    )
    assert preserved == future


def test_training_txt_dialog_selects_a_named_profile_and_updates_exact_preview(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.dataset_page import _TrainingTXTExportDialog

    app = QApplication.instance() or QApplication([])
    image = tmp_path / "preview.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["solo"]
    record.annotation.plain_language = ["A person stands beside a window."]
    dialog = _TrainingTXTExportDialog(
        record,
        None,
        TagDatabase(tmp_path / "tags.json"),
        "explicit",
        current_profile_id="collectigen.sdxl.tags-only",
    )
    app.processEvents()

    assert dialog.selected_profile().profile_id == "collectigen.sdxl.tags-only"
    assert "CollectiGen profile" in dialog.profile_choice.currentText()
    assert "Built-in" not in dialog.profile_choice.currentText()
    assert dialog.preview.toPlainText() == "solo"
    dialog.profile_choice.setCurrentIndex(2)
    app.processEvents()
    assert dialog.selected_profile().profile_id == (
        "collectigen.plain-language.descriptions-only"
    )
    assert dialog.preview.toPlainText() == "A person stands beside a window."
    assert "Stable ID:" in dialog.identity.text()
    assert dialog.explanations.topLevelItemCount() == 2
    dialog.close()


def test_training_txt_dialog_and_manager_use_saved_user_profile(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.dataset_page import _TrainingTXTExportDialog
    from qt_app.export_profile_dialog import ExportProfileManagerDialog

    app = QApplication.instance() or QApplication([])
    image = tmp_path / "custom-preview.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["solo"]
    record.annotation.plain_language = ["A person stands beside a window."]
    store = ExportProfileStore(tmp_path / "export_profiles.json")
    custom = store.duplicate(
        export_profile_by_id("collectigen.sdxl.tags-and-descriptions"),
        "My concise profile",
    ).profile
    knowledge = TagDatabase(tmp_path / "tags.json")

    dialog = _TrainingTXTExportDialog(
        record,
        None,
        knowledge,
        "explicit",
        current_profile_id=custom.profile_id,
        profile_store=store,
    )
    app.processEvents()

    assert dialog.selected_profile().profile_id == custom.profile_id
    assert "My profile" in dialog.profile_choice.currentText()
    assert dialog.preview.toPlainText() == (
        "solo, A person stands beside a window."
    )

    manager = ExportProfileManagerDialog(
        store,
        record,
        None,
        knowledge,
        "explicit",
        current_profile_id=custom.profile_id,
    )
    assert manager.hierarchy_choice.currentText() == "Keep Most Specific"
    assert "most detailed compatible value" in manager.hierarchy_choice.toolTip()
    assert manager.hierarchy_status.text() == (
        "Training Output: no owner-scoped hierarchy changes for this image."
    )
    manager.inclusion_checks["include_plain_language"].setChecked(False)
    manager._save_profile()
    app.processEvents()

    saved = store.resolve(custom.profile_id)
    assert saved.version == 2
    assert not saved.include_plain_language
    assert manager.preview.toPlainText() == "solo"
    assert manager.save_status.text() == "Saved My concise profile v2."
    manager.profile_list.setCurrentRow(0)
    app.processEvents()
    assert "CollectiGen profile" in manager.profile_list.currentItem().text()
    assert "Built-in" not in manager.profile_list.currentItem().text()
    assert manager.identity_label.text().startswith("CollectiGen profile")
    assert not manager.save_button.isEnabled()
    assert not manager.delete_button.isEnabled()
    assert not manager.hierarchy_choice.isEnabled()
    assert manager.duplicate_button.isEnabled()
    manager.close()
    dialog.close()


def test_profile_manager_identifies_legacy_outfit_projection_and_upgrades_by_copy(
    tmp_path,monkeypatch,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication,QInputDialog
    from qt_app.export_profile_dialog import ExportProfileManagerDialog

    app=QApplication.instance() or QApplication([])
    path=tmp_path/"export_profiles.json"
    legacy=ExportProfile(
        profile_id="user.legacy-outfit",version=3,format_version=5,
        name="Legacy outfit profile",
    )
    path.write_text(json.dumps({
        "schema_version":1,"profiles":[legacy.to_dict()],
    })+"\n",encoding="utf-8")
    store=ExportProfileStore(path)
    image=tmp_path/"legacy-preview.png"; image.write_bytes(b"image")
    manager=ExportProfileManagerDialog(
        store,ImageRecord(image),None,TagDatabase(tmp_path/"tags.json"),
        "explicit",current_profile_id=legacy.profile_id,
    )
    app.processEvents()
    try:
        assert not manager.legacy_format_label.isHidden()
        assert "assigned Outfit identity Tags are not emitted" in (
            manager.legacy_format_label.text()
        )
        assert "Legacy projection" in manager.profile_list.currentItem().text()
        assert manager.duplicate_button.text()=="Duplicate to Current Format…"
        monkeypatch.setattr(
            QInputDialog,"getText",staticmethod(
                lambda *_args,**_kwargs:("Current outfit profile",True)
            ),
        )

        manager.duplicate_button.click(); app.processEvents()

        upgraded=store.resolve(manager.selected_profile_id())
        assert upgraded.effective_format_version==EXPORT_PROFILE_FORMAT_VERSION
        assert manager.legacy_format_label.isHidden()
        assert manager.duplicate_button.text()=="Duplicate Profile…"
    finally:
        manager.close()


def test_export_profile_applies_owner_scoped_parameterized_template_projection(
    tmp_path,monkeypatch,
):
    from core.tag_template_projection import (
        TagTemplateProjectionReport,TagTemplateProjectionScope,
    )
    import core.tag_template_projection as projection_module

    knowledge=TagDatabase(tmp_path/"tags.json")
    for value in (
        "panties","blue panties","striped panties","blue striped panties",
    ):
        knowledge.add_known_tag(value,category="misc")
    knowledge.save()
    annotation=ImageAnnotation("example.png")
    annotation.objects=[ObjectAnnotation(
        slot=1,identity_tag="panties",
        tags=["blue panties","striped panties"],
    )]
    original=json.loads(json.dumps(annotation.to_dict()))

    class _Service:
        templates=(SimpleNamespace(
            projection_rule={"fingerprint":"template-projection"},
        ),)

        @staticmethod
        def preview(facts):
            relevant=tuple(item for item in facts if item.owner_kind=="object")
            assert {item.owner_id for item in relevant}=={"1"}
            return TagTemplateProjectionReport((TagTemplateProjectionScope(
                "tag_template.panties",3,"object","1",
                ("panties","blue_panties","striped_panties"),
                "blue_striped_panties","blue striped panties",
                (("modifier_color","blue"),("modifier_pattern","striped")),
                ("panties","blue_panties","striped_panties"),(),
                (("specificity.combo",),("modifier.blue",),("modifier.striped",)),
            ),),len(relevant),0)

    monkeypatch.setattr(
        projection_module,"active_tag_template_projection_service",
        lambda _knowledge,**_kwargs:_Service(),
    )
    profile=ExportProfile(
        hierarchy_policy=HIERARCHY_AS_CONFIRMED,include_plain_language=False,
    )

    projected=profile.project(annotation,knowledge=knowledge)

    assert projected.sdxl_tags==("blue striped panties",)
    assert annotation.to_dict()==original
    combined={
        item.source_value for item in projected.decisions
        if item.action=="combined"
    }
    assert combined=={"panties","blue panties","striped panties"}
    assert any(
        item.output=="blue striped panties"
        and "maximal compatible typed modifier set" in item.reason
        for item in projected.decisions
    )

    annotation.export_excluded=["blue striped panties"]
    held=profile.project(annotation,knowledge=knowledge)
    assert "blue striped panties" not in held.sdxl_tags
    assert {"blue panties","striped panties"}.issubset(held.sdxl_tags)
    assert any(
        item.action=="held" and "protected confirmed-absent or export-excluded" in item.reason
        for item in held.decisions
    )
