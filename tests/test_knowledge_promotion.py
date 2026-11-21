from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path

import pytest

from core.automation_rule_conversion import RulePairAdmission, RuleConversionAdmissionError
from core.default_sync import resolve_effective_tag_defaults, sync_promoted_defaults
from core.default_overrides import DefaultOverrideItem
from core.knowledge_promotion import KnowledgePromotionService, PromotionCandidate
from core.knowledge_relationships import (
    CHARACTER_SOURCE,
    IDENTITY_ALIAS,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore
from core.tag_alias_relationships import (
    DEFAULT_ALIAS_COMPILER,
    load_tag_alias_source,
    tag_alias_relationship_id,
)


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _promotion_root(tmp_path: Path) -> Path:
    root = tmp_path / "app"
    defaults = root / "data" / "defaults"
    user = root / "data" / "user"
    defaults.mkdir(parents=True)
    user.mkdir(parents=True)
    _write(defaults / "categories.json", {
        "schema_version": 1,
        "categories": [
            {"id": "kept", "name": "Kept", "parent_id": None},
            {"id": "other", "name": "Other", "parent_id": None},
            {"id": "retired", "name": "Retired", "parent_id": None},
        ],
    })
    _write(defaults / "foundation_tags.json", {
        "schema_version": 1,
        "tags": [
            {"id": "base", "display": "base", "category": "other"},
            {"id": "removed", "display": "removed", "category": "retired"},
            {"id": "target", "display": "target", "category": "kept"},
        ],
    })
    _write(defaults / "community_tags.json", {"schema_version": 1, "tags": []})
    _write(defaults / "promoted_tags.json", {
        "schema_version": 1, "tags": [], "merge_rules": [],
        "removed_tag_ids": [], "merged_tag_ids": {},
    })
    _write(defaults / "concepts.json", {"schema_version": 1, "concepts": []})
    _write(defaults / "modifiers.json", {"schema_version": 1, "groups": {}})
    _write(defaults / "relationships.json", {"schema_version": 1, "relationships": []})
    _write(defaults / "tag_appearance.json", {
        "schema_version": 1, "revision": 0, "categories": {}, "tags": {}, "rules": [],
    })
    _write(user / "categories.json", {
        "schema_version": 1,
        "categories": [{"id": "kept", "name": "Kept and reviewed", "parent_id": None}],
        "disabled_default_ids": ["retired"],
    })
    _write(user / "tags.json", {
        "schema_version": 6,
        "tags": [{"id": "base", "display": "base", "category": "kept", "notes": "Reviewed"}],
        "merge_rules": [],
        "removed_tag_ids": ["removed"],
        "merged_tag_ids": {"removed": "target"},
    })
    _write(user / "relationships.json", {
        "schema_version": 1,
        "relationships": [{
            "id": "base.entails.target", "kind": "entailment",
            "endpoints": [
                {"kind": "tag", "id": "base"},
                {"kind": "tag", "id": "target"},
            ],
            "directed": True, "reviewed": True, "layer": "user",
        }],
    })
    _write(user / "tag_appearance.json", {
        "schema_version": 1, "revision": 4,
        "categories": {"kept": {"text": "#112233"}}, "tags": {}, "rules": [],
    })
    return root


def test_promotion_pending_refuses_before_validation_or_backup(tmp_path, monkeypatch):
    root = _promotion_root(tmp_path)
    service = KnowledgePromotionService(root)
    before = {path: path.read_bytes() for path in (
        service.user / "tags.json", service.defaults / "categories.json",
    )}
    pending = RulePairAdmission(service.user).pending_root
    pending.mkdir()
    (pending / "opaque").write_bytes(b"pending")
    monkeypatch.setattr(service, "_apply_admitted", lambda *_: pytest.fail("Promotion started"))
    with pytest.raises(RuleConversionAdmissionError, match="pending"):
        service.apply(())
    assert {path: path.read_bytes() for path in before} == before
    assert not (root / "backups").exists()
    assert not (service.defaults / "promotion_manifest.json").exists()


@pytest.mark.parametrize("failure", [None, "participant", "manifest"])
def test_promotion_actual_profile_admission_covers_terminal_publication_and_errors(
    tmp_path, monkeypatch, failure,
):
    import core.knowledge_promotion as module
    root = _promotion_root(tmp_path)
    service = KnowledgePromotionService(root)
    expected_root = service.user.absolute()
    # An unrelated profile's hold must neither authorize nor block this one.
    foreign_pending = RulePairAdmission(tmp_path / "foreign").pending_root
    foreign_pending.mkdir(parents=True)
    (foreign_pending / "opaque").write_bytes(b"pending")
    candidate = PromotionCandidate("category_kept", "category", "Kept", "Update",
        "Category", {"id": "kept", "name": "Reviewed category", "parent_id": None})
    local = json.loads((service.user / "tags.json").read_bytes())
    local["tags"][0]["notes"] = "Reviewed local enrichment"
    original_admit = RulePairAdmission.admit
    depth = 0
    @contextmanager
    def tracked(owner):
        nonlocal depth
        assert owner.root == expected_root
        with original_admit(owner):
            depth += 1
            try:
                yield
            finally:
                depth -= 1
    monkeypatch.setattr(RulePairAdmission, "admit", tracked)
    original_validate = service.validate
    def validate(chosen):
        assert depth > 0
        return original_validate(chosen)
    monkeypatch.setattr(service, "validate", validate)
    def enrichment(_chosen):
        assert depth > 0
        return local
    monkeypatch.setattr(service, "_build_local_enrichment", enrichment)
    before = {path: path.read_bytes() for path in (
        service.user / "tags.json", service.defaults / "categories.json",
    )}
    original_write = module._write_payload
    writes = []
    def write(path, payload):
        assert depth > 0
        writes.append((path, payload.get("status")))
        original_write(path, payload)
        if failure == "participant" and path == service.user / "tags.json":
            raise RuntimeError("Synthetic participant failure after write")
        if failure == "manifest" and path.name == "promotion_manifest.json":
            raise RuntimeError("Synthetic manifest failure after write")
    monkeypatch.setattr(module, "_write_payload", write)
    original_apply = service._apply_admitted
    def apply(chosen):
        result = original_apply(chosen)
        assert depth > 0
        return result
    monkeypatch.setattr(service, "_apply_admitted", apply)
    if failure == "participant":
        with pytest.raises(RuntimeError, match="Synthetic"):
            service.apply([candidate])
        assert {path: path.read_bytes() for path in before} == before
        assert any(status == "restored" for _path, status in writes)
    else:
        # A manifest error after the actual atomic write is resolved by exact
        # durable read-back, without replay; complete receipt is the last write.
        result = service.apply([candidate])
        assert result.promoted == {"category": 1}
        assert writes[-1] == (Path(result.backup) / "recovery.json", "complete")
        assert json.loads((service.user / "tags.json").read_bytes()) == local
    assert depth == 0


def test_effective_tag_defaults_overlay_exact_canonical_names_and_remap_links():
    effective = resolve_effective_tag_defaults((
        [{
            "id": "one_piece_swimsuit", "display": "one-piece swimsuit",
            "category": "underwear", "aliases": ["one piece"],
        }],
        [{
            "id": "one-piece_swimsuit", "display": "one-piece swimsuit",
            "category": "one_piece", "aliases": ["one piece swimsuit"],
            "relations": {"implies": ["one-piece_swimsuit"]},
        }],
    ))

    assert effective.findings == ()
    assert len(effective.tags) == 1
    assert effective.tags[0]["id"] == "one_piece_swimsuit"
    assert effective.tags[0]["category"] == "one_piece"
    assert effective.tags[0]["aliases"] == ["one piece swimsuit"]
    assert effective.tags[0]["relations"]["implies"] == ["one_piece_swimsuit"]
    assert effective.id_remap["one-piece_swimsuit"] == "one_piece_swimsuit"


def test_effective_tag_defaults_reject_alias_claimed_by_distinct_tags():
    effective = resolve_effective_tag_defaults(([
        {"id": "anthropomorphic", "display": "anthropomorphic", "aliases": ["anthro"]},
        {"id": "furry", "display": "furry", "aliases": ["anthro"]},
    ],))

    assert len(effective.tags) == 2
    assert any("alias 'anthro'" in finding for finding in effective.findings)


def test_exact_canonical_reviewed_override_seeds_fresh_profiles_and_preserves_corrections(tmp_path):
    defaults = tmp_path / "defaults"
    fresh = tmp_path / "fresh"
    corrected = tmp_path / "corrected"
    defaults.mkdir()
    _write(defaults / "community_tags.json", {"schema_version": 1, "tags": [{
        "id": "one_piece_swimsuit", "display": "one-piece swimsuit",
        "category": "underwear", "aliases": ["one piece"],
    }]})
    _write(defaults / "promoted_tags.json", {
        "schema_version": 1,
        "tags": [{
            "id": "one-piece_swimsuit", "display": "one-piece swimsuit",
            "category": "one_piece", "aliases": ["one piece swimsuit"],
        }],
        "removed_tag_ids": [], "merged_tag_ids": {},
    })

    sync_promoted_defaults(defaults, fresh)
    seeded = json.loads((fresh / "tags.json").read_text(encoding="utf-8"))["tags"]
    assert seeded == [{
        "id": "one_piece_swimsuit", "display": "one-piece swimsuit",
        "category": "one_piece", "aliases": ["one piece swimsuit"],
    }]

    sync_promoted_defaults(defaults, corrected)
    payload = json.loads((corrected / "tags.json").read_text(encoding="utf-8"))
    payload["tags"][0]["category"] = "personal_choice"
    _write(corrected / "tags.json", payload)
    promoted = json.loads((defaults / "promoted_tags.json").read_text(encoding="utf-8"))
    promoted["tags"][0]["category"] = "reviewed_update"
    _write(defaults / "promoted_tags.json", promoted)

    sync_promoted_defaults(defaults, corrected)
    retained = json.loads((corrected / "tags.json").read_text(encoding="utf-8"))["tags"]
    assert retained[0]["category"] == "personal_choice"


def test_exact_canonical_override_updates_untouched_legacy_local_id(tmp_path):
    defaults = tmp_path / "defaults"
    user = tmp_path / "user"
    defaults.mkdir()
    user.mkdir()
    _write(defaults / "community_tags.json", {"schema_version": 1, "tags": [{
        "id": "one_piece_swimsuit", "display": "one-piece swimsuit",
        "category": "underwear",
    }]})
    _write(defaults / "promoted_tags.json", {
        "schema_version": 1, "tags": [],
        "removed_tag_ids": [], "merged_tag_ids": {},
    })
    _write(user / "tags.json", {"schema_version": 6, "tags": [{
        "id": "one-piece_swimsuit", "display": "one-piece swimsuit",
        "category": "underwear",
    }]})

    sync_promoted_defaults(defaults, user)
    promoted = json.loads((defaults / "promoted_tags.json").read_text(encoding="utf-8"))
    promoted["tags"] = [{
        "id": "one-piece_swimsuit", "display": "one-piece swimsuit",
        "category": "one_piece",
    }]
    _write(defaults / "promoted_tags.json", promoted)

    sync_promoted_defaults(defaults, user)
    record = json.loads((user / "tags.json").read_text(encoding="utf-8"))["tags"][0]
    assert record["id"] == "one-piece_swimsuit"
    assert record["category"] == "one_piece"


def test_distribution_validation_blocks_duplicate_alias_ownership(tmp_path):
    root = _promotion_root(tmp_path)
    defaults = root / "data" / "defaults"
    foundation = json.loads((defaults / "foundation_tags.json").read_text(encoding="utf-8"))
    foundation["tags"].extend([
        {"id": "anthropomorphic", "display": "anthropomorphic", "aliases": ["anthro"]},
        {"id": "furry", "display": "furry", "aliases": ["anthro"]},
    ])
    _write(defaults / "foundation_tags.json", foundation)

    service = KnowledgePromotionService(root)

    assert any("alias 'anthro'" in issue for issue in service.validate([]))
    assert any("not load-safe" in issue for issue in service.distribution_findings())


def test_seeded_alias_removal_remains_a_promotion_candidate(tmp_path):
    root = _promotion_root(tmp_path)
    defaults = root / "data" / "defaults"
    user = root / "data" / "user"
    foundation = json.loads((defaults / "foundation_tags.json").read_text(encoding="utf-8"))
    foundation["tags"].append({
        "id": "furry", "display": "furry", "category": "other",
        "aliases": ["furries", "anthro"],
    })
    _write(defaults / "foundation_tags.json", foundation)
    local = json.loads((user / "tags.json").read_text(encoding="utf-8"))
    local["tags"].append({
        "id": "furry", "display": "furry", "category": "other",
        "aliases": ["furries"],
    })
    _write(user / "tags.json", local)
    _write(user / "default_knowledge_state.json", {
        "schema_version": 4,
        "records": {"tags": {"furry": {"local_id": "furry", "hash": "prior"}}},
    })

    candidate = next(
        item for item in KnowledgePromotionService(root).candidates()
        if item.kind == "tag" and item.label == "furry"
    )

    assert candidate.selected_by_default
    assert candidate.payload["aliases"] == ["furries"]


def test_alias_promotion_updates_source_and_compiler_without_tag_projection(tmp_path):
    root=_promotion_root(tmp_path)
    user=root/"data"/"user"
    relationship_path=user/"relationships.json"
    relationships=json.loads(relationship_path.read_text(encoding="utf-8"))
    relationships["relationships"].append({
        "id":tag_alias_relationship_id("base alternate"),
        "kind":IDENTITY_ALIAS,
        "endpoints":[
            {"kind":"alias_text","id":"base alternate","label":"base alternate"},
            {"kind":"tag","id":"base","label":"base"},
        ],
        "directed":True,
        "reviewed":True,
        "layer":"user",
        "details":{
            "compatibility_projection":"tag.aliases",
            "alias_order":"0",
        },
    })
    _write(relationship_path,relationships)

    service=KnowledgePromotionService(root)
    candidate=next(
        item for item in service.candidates()
        if item.kind=="tag" and item.label=="base"
    )
    assert candidate.payload["aliases"]==["base alternate"]
    assert not any(
        item.kind=="relationship"
        and item.payload.get("kind")==IDENTITY_ALIAS
        for item in service.candidates()
    )

    service.apply((candidate,))

    promoted=json.loads(
        (root/"data"/"defaults"/"promoted_tags.json").read_text(encoding="utf-8")
    )
    promoted_base=next(item for item in promoted["tags"] if item["id"]=="base")
    assert int(promoted["schema_version"])>=5
    assert "aliases" not in promoted_base
    assert load_tag_alias_source(
        root/"data"/"defaults"/"tag_aliases.json"
    )["base"]==("base alternate",)
    default_relationships=RelationshipStore(
        root/"data"/"defaults"/"relationships.json"
    ).relationships
    compiled=default_relationships[tag_alias_relationship_id("base alternate")]
    assert dict(compiled.details)["default_compiler"]==DEFAULT_ALIAS_COMPILER
    remaining=KnowledgePromotionService(root).candidates()
    assert not any(item.kind=="tag" and item.label=="base" for item in remaining)
    assert not any(
        item.kind=="relationship"
        and item.payload.get("kind")==IDENTITY_ALIAS
        for item in remaining
    )


def test_validation_rejects_noncanonical_cross_default_tag_reference(tmp_path):
    root = _promotion_root(tmp_path)
    defaults = root / "data" / "defaults"
    _write(defaults / "community_tags.json", {"schema_version": 1, "tags": [{
        "id": "one_piece_swimsuit", "display": "one-piece swimsuit",
        "category": "kept",
    }]})
    promoted = json.loads((defaults / "promoted_tags.json").read_text(encoding="utf-8"))
    promoted["tags"].append({
        "id": "one-piece_swimsuit", "display": "one-piece swimsuit",
        "category": "kept",
    })
    _write(defaults / "promoted_tags.json", promoted)
    categories = json.loads((defaults / "categories.json").read_text(encoding="utf-8"))
    categories["categories"][0]["base_tag_id"] = "one-piece_swimsuit"
    categories["categories"][0]["base_tag_policy"] = "own"
    _write(defaults / "categories.json", categories)

    issues = KnowledgePromotionService(root).validate([])

    assert any(
        "references noncanonical Tag 'one-piece_swimsuit'; use 'one_piece_swimsuit'"
        in issue for issue in issues
    )


def test_reviewed_distribution_tag_baseline_loads_without_identity_or_structure_findings(tmp_path):
    from core import CategoryRegistry, TagDatabase
    from core.default_sync import load_effective_tag_defaults
    from core.paths import DEFAULTS_DIR
    from core.tag_order_workspace import CategoryWorkspaceSession

    effective = load_effective_tag_defaults(DEFAULTS_DIR)
    sync_promoted_defaults(DEFAULTS_DIR, tmp_path)
    tags = TagDatabase(tmp_path / "tags.json")
    categories = CategoryRegistry(DEFAULTS_DIR / "categories.json", tmp_path / "categories.json")

    assert effective.findings == ()
    assert len(tags.tags) == len(effective.tags)
    assert tags.name_collisions() == {}
    assert CategoryWorkspaceSession(tags, categories).structural_issues() == ()


def test_saved_development_override_is_recommended_for_distribution(tmp_path):
    service = KnowledgePromotionService(_promotion_root(tmp_path))

    candidates = service.candidates()
    base = next(item for item in candidates if item.kind == "tag" and item.payload.get("id") == "base")

    assert base.selected_by_default
    assert any("deliberately changes" in warning for warning in base.warnings)
    assert service.distribution_findings()


def test_distribution_ignores_review_provenance_age_but_not_semantic_changes(tmp_path):
    root = _promotion_root(tmp_path)
    defaults_path = root / "data" / "defaults" / "foundation_tags.json"
    user_path = root / "data" / "user" / "tags.json"
    defaults = json.loads(defaults_path.read_text(encoding="utf-8"))
    local = json.loads(user_path.read_text(encoding="utf-8"))
    defaults["tags"][0]["notes"] = local["tags"][0]["notes"]
    defaults["tags"][0]["content_sensitivity"] = {
        "minimum_rating": "sensitive",
        "content_flags": ["suggestive clothing"],
        "classification_confidence": 1.0,
        "classification_status": "reviewed",
        "provenance": [{"source": "review", "reviewed_at": "new"}],
    }
    local["tags"][0]["category"] = "other"
    local["tags"][0]["content_sensitivity"] = {
        **defaults["tags"][0]["content_sensitivity"],
        "provenance": [{"source": "review", "reviewed_at": "old"}],
    }
    _write(defaults_path, defaults)
    _write(user_path, local)
    _write(root / "data" / "user" / "default_knowledge_state.json", {
        "records": {"tags": {"base": {"local_id": "base", "hash": "stale"}}},
    })

    candidates = KnowledgePromotionService(root).candidates()

    assert not any(
        item.kind == "tag" and item.payload.get("id") == "base"
        for item in candidates
    )

    local["tags"][0]["content_sensitivity"]["minimum_rating"] = "explicit"
    _write(user_path, local)
    changed = KnowledgePromotionService(root).candidates()
    assert any(
        item.kind == "tag" and item.payload.get("id") == "base"
        for item in changed
    )


def test_full_promotion_preserves_shipped_tag_id_for_legacy_local_identity(tmp_path):
    root = _promotion_root(tmp_path)
    user_path = root / "data" / "user" / "tags.json"
    payload = json.loads(user_path.read_text(encoding="utf-8"))
    payload["tags"][0]["id"] = "base-local"
    _write(user_path, payload)
    service = KnowledgePromotionService(root)

    candidate = next(item for item in service.candidates() if item.kind == "tag")

    assert candidate.payload["id"] == "base"
    service.apply((candidate,))
    promoted = json.loads(
        (root / "data" / "defaults" / "promoted_tags.json").read_text(
            encoding="utf-8"
        )
    )
    assert [item["id"] for item in promoted["tags"]] == ["base"]


def test_full_tag_promotion_preserves_shipped_evidence_and_future_fields(tmp_path):
    root = _promotion_root(tmp_path)
    defaults_path = root / "data" / "defaults" / "foundation_tags.json"
    user_path = root / "data" / "user" / "tags.json"
    defaults = json.loads(defaults_path.read_text(encoding="utf-8"))
    local = json.loads(user_path.read_text(encoding="utf-8"))
    defaults["tags"][0].update({
        "provenance": [{"source": "reviewed_default", "license": "CC-BY-SA-4.0"}],
        "promotion": {"reviewed": True, "reviewed_at": "reviewed-semantic-source"},
        "future_reviewed_field": {"status": "retained"},
    })
    local["tags"][0].update({
        "aliases": ["base alias"],
        "category": "other",
        "provenance": [{"source": "private_working_evidence"}],
    })
    local["tags"][0].pop("notes", None)
    _write(defaults_path, defaults)
    _write(user_path, local)
    service = KnowledgePromotionService(root)

    candidate = next(item for item in service.candidates() if item.kind == "tag")

    assert candidate.payload["display"] == "base"
    assert candidate.payload["aliases"] == ["base alias"]
    assert candidate.payload["provenance"] == defaults["tags"][0]["provenance"]
    assert candidate.payload["promotion"] == defaults["tags"][0]["promotion"]
    assert candidate.payload["future_reviewed_field"] == {"status": "retained"}
    service.apply((candidate,))
    promoted = json.loads(
        (root / "data" / "defaults" / "promoted_tags.json").read_text(
            encoding="utf-8"
        )
    )["tags"][0]
    assert promoted["provenance"] == defaults["tags"][0]["provenance"]
    assert promoted["promotion"] == defaults["tags"][0]["promotion"]
    assert promoted["future_reviewed_field"] == {"status": "retained"}
    assert all(
        item.get("source") != "private_working_evidence"
        for item in promoted["provenance"]
    )


def test_selected_default_candidate_promotes_only_selected_local_fields(tmp_path):
    root = _promotion_root(tmp_path)
    service = KnowledgePromotionService(root)
    selected = DefaultOverrideItem(
        "tag\x1fbase\x1fcategory",
        "tag",
        "Tag",
        "base",
        "base",
        "category",
        "Category",
        "Kept (kept)",
        "Other (other)",
        False,
        "base",
    )

    candidates = service.candidates_for_default_overrides((selected,))

    assert len(candidates) == 1
    assert candidates[0].kind == "tag"
    assert candidates[0].payload["category"] == "kept"
    assert "notes" not in candidates[0].payload
    assert candidates[0].warnings == ["Selected settings only: Category."]

    service.apply(candidates)
    promoted = json.loads(
        (root / "data" / "defaults" / "promoted_tags.json").read_text(
            encoding="utf-8"
        )
    )
    record = next(item for item in promoted["tags"] if item["id"] == "base")
    assert record["category"] == "kept"
    assert "notes" not in record


def test_selected_tag_promotion_preserves_shipped_provenance_and_unknown_fields(tmp_path):
    root = _promotion_root(tmp_path)
    defaults_path = root / "data" / "defaults" / "foundation_tags.json"
    defaults = json.loads(defaults_path.read_text(encoding="utf-8"))
    defaults["tags"][0].update({
        "provenance": [{"source": "reviewed_default"}],
        "promotion": {"reviewed": True, "reviewed_at": "reviewed-semantic-source"},
        "future_reviewed_field": {"version": 2},
    })
    _write(defaults_path, defaults)
    user_path = root / "data" / "user" / "tags.json"
    local = json.loads(user_path.read_text(encoding="utf-8"))
    local["tags"][0]["aliases"] = ["base alias"]
    _write(user_path, local)
    selected = DefaultOverrideItem(
        "tag\x1fbase\x1faliases", "tag", "Tag", "base", "base",
        "aliases", "Other Names", "base alias", "None", False, "base",
    )
    service = KnowledgePromotionService(root)

    candidate = service.candidates_for_default_overrides((selected,))[0]

    assert candidate.payload["provenance"] == [{"source": "reviewed_default"}]
    assert candidate.payload["promotion"] == defaults["tags"][0]["promotion"]
    assert candidate.payload["future_reviewed_field"] == {"version": 2}
    service.apply((candidate,))
    promoted = json.loads(
        (root / "data" / "defaults" / "promoted_tags.json").read_text(
            encoding="utf-8"
        )
    )["tags"][0]
    assert promoted["provenance"] == [{"source": "reviewed_default"}]
    assert promoted["promotion"] == defaults["tags"][0]["promotion"]
    assert promoted["future_reviewed_field"] == {"version": 2}


def test_selected_default_candidate_rejects_removed_default_decisions(tmp_path):
    service = KnowledgePromotionService(_promotion_root(tmp_path))
    selected = DefaultOverrideItem(
        "category\x1fretired\x1f__disabled__",
        "category",
        "Category",
        "retired",
        "Retired",
        "__disabled__",
        "Removed Default",
        "Removed",
        "Available",
        True,
        "retired",
    )

    import pytest

    with pytest.raises(ValueError, match="lifecycle changes"):
        service.candidates_for_default_overrides((selected,))


def test_selected_default_candidate_preserves_unselected_shipped_bridge(tmp_path):
    root = _promotion_root(tmp_path)
    defaults = root / "data" / "defaults"
    user = root / "data" / "user"
    shipped_bridge = {
        "tag_id": "base",
        "status": "reviewed",
        "source": "character_tag_bridge",
        "basis": "preferred_name",
    }
    _write(defaults / "characters.json", {
        "schema_version": 1,
        "characters": [{
            "id": "hero",
            "name": "Hero",
            "description": "Shipped description",
            "knowledge_tag": shipped_bridge,
        }],
    })
    _write(user / "characters.json", {
        "schema_version": 1,
        "characters": [{
            "id": "hero",
            "name": "Hero",
            "description": "Reviewed description",
            "knowledge_tag": shipped_bridge,
        }],
    })
    selected = DefaultOverrideItem(
        "character\x1fhero\x1fdescription",
        "character",
        "Character",
        "hero",
        "Hero",
        "description",
        "Description",
        "Reviewed description",
        "Shipped description",
        False,
        "hero",
    )

    candidate = KnowledgePromotionService(root).candidates_for_default_overrides(
        (selected,)
    )[0]

    assert candidate.payload["description"] == "Reviewed description"
    assert candidate.payload["knowledge_tag"] == shipped_bridge


def test_generated_legacy_character_bridge_does_not_override_newer_reviewed_collection(tmp_path):
    root = _promotion_root(tmp_path)
    defaults = root / "data" / "defaults"
    user = root / "data" / "user"
    reviewed = {
        "id": "hero_variant", "name": "hero variant", "series_id": "work",
        "sdxl_tags": [], "base_character_id": "hero", "variant_type": "form",
        "knowledge_tag": {"tag_id": "hero_variant", "status": "reviewed", "source": "reviewed_manifest"},
    }
    legacy = {
        "id": "hero_variant", "name": "hero variant", "series_id": "work",
        "sdxl_tags": ["hero variant"],
        "knowledge_tag": {
            "tag_id": "hero_variant", "status": "reviewed",
            "source": "character_tag_bridge", "basis": "preferred_name",
        },
    }
    _write(defaults / "characters.json", {"schema_version": 1, "characters": [reviewed]})
    _write(user / "characters.json", {"schema_version": 1, "characters": [legacy]})

    service = KnowledgePromotionService(root)
    assert not any(item.kind == "character" for item in service.candidates())

    legacy["aliases"] = ["deliberate alias"]
    _write(user / "characters.json", {"schema_version": 1, "characters": [legacy]})
    assert any(item.kind == "character" for item in service.candidates())


def test_promotion_validation_checks_the_complete_final_baseline(tmp_path):
    root = _promotion_root(tmp_path)
    defaults = root / "data" / "defaults"
    _write(defaults / "community_tags.json", {
        "schema_version": 1,
        "tags": [{"id": "orphan", "display": "orphan", "category": "missing"}],
    })
    _write(defaults / "characters.json", {
        "schema_version": 1,
        "characters": [{
            "id": "hero", "name": "hero", "series_id": None,
            "knowledge_tag": {"tag_id": "base", "status": "reviewed"},
            "sdxl_tags": ["base"],
        }],
    })

    warnings = KnowledgePromotionService(root).validate([])

    assert any("category 'missing'" in warning for warning in warnings)
    assert any("repeats its representative" in warning for warning in warnings)


def test_collection_lifecycle_removes_only_selected_shipped_records(tmp_path):
    root = _promotion_root(tmp_path)
    defaults = root / "data" / "defaults"
    _write(defaults / "characters.json", {
        "schema_version": 1,
        "characters": [{"id": "keep", "name": "keep"}, {"id": "remove", "name": "remove"}],
    })
    _write(defaults / "outfits.json", {
        "schema_version": 1,
        "outfits": [{"id": "keep_outfit", "name": "keep outfit"}, {"id": "remove_outfit", "name": "remove outfit"}],
    })
    service = KnowledgePromotionService(root)
    candidates = [
        PromotionCandidate(
            "remove_character", "character_lifecycle", "remove", "Remove", "Character lifecycle",
            {"removed_ids": ["remove"]},
        ),
        PromotionCandidate(
            "remove_outfit", "outfit_lifecycle", "remove outfit", "Remove", "Outfit lifecycle",
            {"removed_ids": ["remove_outfit"]},
        ),
    ]

    service.apply(candidates)

    characters = json.loads((defaults / "characters.json").read_text(encoding="utf-8"))
    outfits = json.loads((defaults / "outfits.json").read_text(encoding="utf-8"))
    assert [item["id"] for item in characters["characters"]] == ["keep"]
    assert [item["id"] for item in outfits["outfits"]] == ["keep_outfit"]


def test_collection_reconciliation_updates_defaults_and_working_layer_together(tmp_path):
    root = _promotion_root(tmp_path)
    defaults = root / "data" / "defaults"
    user = root / "data" / "user"
    for data_root in (defaults, user):
        _write(data_root / "characters.json", {
            "schema_version": 1,
            "characters": [{"id": "variant", "name": "hero outfit"}, {"id": "hero", "name": "hero"}],
        })
        _write(data_root / "outfits.json", {"schema_version": 1, "outfits": []})
    outfit = {
        "id": "variant", "name": "hero outfit", "character_ids": [],
        "series_id": None, "aliases": [], "sdxl_tags": [], "plain_language": [],
        "style_tags": [], "notes": "", "knowledge_tag": {"tag_id": "base", "status": "reviewed"},
    }
    candidate = PromotionCandidate(
        "reconcile_variant", "collection_reconciliation", "hero outfit",
        "Reconcile role", "Character/outfit role reconciliation",
        {"remove_character_ids": ["variant"], "remove_outfit_ids": [], "upsert_outfits": [outfit]},
    )

    KnowledgePromotionService(root).apply([candidate])

    for data_root in (defaults, user):
        characters = json.loads((data_root / "characters.json").read_text(encoding="utf-8"))
        outfits = json.loads((data_root / "outfits.json").read_text(encoding="utf-8"))
        assert [item["id"] for item in characters["characters"]] == ["hero"]
        assert [item["id"] for item in outfits["outfits"]] == ["variant"]


def test_bulk_promotion_covers_structure_lifecycle_relationships_and_appearance(tmp_path):
    root = _promotion_root(tmp_path)
    service = KnowledgePromotionService(root)
    candidates = service.candidates()
    selected = [item for item in candidates if item.selected_by_default]

    assert {
        "appearance_profile", "category", "category_lifecycle", "relationship",
        "tag", "tag_lifecycle",
    }.issubset({item.kind for item in selected})
    assert service.validate(selected) == []

    report = service.apply(selected)

    assert report.backup
    assert Path(report.backup, "recovery.json").is_file()
    assert service.candidates() == []
    defaults = root / "data" / "defaults"
    categories = json.loads((defaults / "categories.json").read_text(encoding="utf-8"))
    promoted = json.loads((defaults / "promoted_tags.json").read_text(encoding="utf-8"))
    relationships = json.loads((defaults / "relationships.json").read_text(encoding="utf-8"))
    appearance = json.loads((defaults / "tag_appearance.json").read_text(encoding="utf-8"))
    assert {item["id"] for item in categories["categories"]} == {"kept", "other"}
    assert promoted["removed_tag_ids"] == ["removed"]
    assert promoted["merged_tag_ids"] == {"removed": "target"}
    assert [item["id"] for item in relationships["relationships"]] == ["base.entails.target"]
    assert appearance["revision"] == 0
    assert appearance["categories"]["kept"]["text"] == "#112233"
    assert service.distribution_findings() == []


def test_cross_entity_relationship_promotion_requires_and_keeps_typed_dependencies(tmp_path):
    root = _promotion_root(tmp_path)
    defaults = root / "data" / "defaults"
    user = root / "data" / "user"
    _write(
        defaults / "series.json",
        {"schema_version": 1, "series": [{"id": "work", "name": "Work"}]},
    )
    _write(
        defaults / "characters.json",
        {
            "schema_version": 1,
            "characters": [{"id": "hero", "name": "Hero", "series_id": "work"}],
        },
    )
    relationship = KnowledgeRelationship(
        "character_source.hero",
        CHARACTER_SOURCE,
        (
            RelationshipEndpoint("character", "hero", "Hero"),
            RelationshipEndpoint("character_source", "work", "Work"),
        ),
        source="reviewed",
        layer="user",
    )
    _write(
        user / "relationships.json",
        {"schema_version": 1, "relationships": [relationship.to_dict()]},
    )
    service = KnowledgePromotionService(root)
    candidates = [item for item in service.candidates() if item.kind == "relationship"]

    assert len(candidates) == 1
    assert service.validate(candidates) == []
    service.apply(candidates)
    promoted = json.loads((defaults / "relationships.json").read_text(encoding="utf-8"))
    assert promoted["relationships"][0]["id"] == relationship.id

    missing = KnowledgeRelationship(
        "character_source.missing",
        CHARACTER_SOURCE,
        (
            RelationshipEndpoint("character", "missing", "Missing"),
            RelationshipEndpoint("character_source", "work", "Work"),
        ),
        source="reviewed",
        layer="user",
    )
    warnings = service.validate(
        [
            PromotionCandidate(
                "missing_relationship",
                "relationship",
                "Missing",
                "Add to defaults",
                "Relationship",
                missing.to_dict(),
            )
        ]
    )
    assert any("unknown Character 'missing'" in warning for warning in warnings)


def test_default_sync_applies_shipped_lifecycle_and_preserves_user_corrections(tmp_path):
    defaults = tmp_path / "defaults"
    user = tmp_path / "user"
    defaults.mkdir()
    user.mkdir()
    _write(defaults / "foundation_tags.json", {
        "schema_version": 1,
        "tags": [
            {"id": "removed", "display": "removed", "category": "uncategorized"},
            {"id": "target", "display": "target", "category": "uncategorized"},
        ],
    })
    _write(defaults / "promoted_tags.json", {
        "schema_version": 1, "tags": [], "merge_rules": [],
        "removed_tag_ids": ["removed"], "merged_tag_ids": {"removed": "target"},
    })
    _write(defaults / "tag_appearance.json", {
        "schema_version": 1, "revision": 0,
        "categories": {"one": {"text": "#111111"}}, "tags": {}, "rules": [],
    })

    first = sync_promoted_defaults(defaults, user)
    tags = json.loads((user / "tags.json").read_text(encoding="utf-8"))
    assert first["tag_appearance"] == 1
    assert {item["id"] for item in tags["tags"]} == {"target"}
    assert tags["removed_tag_ids"] == ["removed"]
    assert tags["merged_tag_ids"] == {"removed": "target"}

    appearance = json.loads((user / "tag_appearance.json").read_text(encoding="utf-8"))
    defaults_payload = json.loads((defaults / "tag_appearance.json").read_text(encoding="utf-8"))
    defaults_payload["categories"]["one"]["text"] = "#333333"
    _write(defaults / "tag_appearance.json", defaults_payload)
    updated = sync_promoted_defaults(defaults, user)
    appearance = json.loads((user / "tag_appearance.json").read_text(encoding="utf-8"))
    assert updated["tag_appearance_updated"] == 1
    assert appearance["categories"]["one"]["text"] == "#333333"

    appearance["categories"]["one"]["text"] = "#222222"
    _write(user / "tag_appearance.json", appearance)
    tags["removed_tag_ids"] = []
    tags["merged_tag_ids"] = {}
    tags["tags"].append({"id": "removed", "display": "restored", "category": "uncategorized"})
    _write(user / "tags.json", tags)
    defaults_payload = json.loads((defaults / "tag_appearance.json").read_text(encoding="utf-8"))
    defaults_payload["categories"]["one"]["text"] = "#444444"
    _write(defaults / "tag_appearance.json", defaults_payload)

    sync_promoted_defaults(defaults, user)

    restored = json.loads((user / "tags.json").read_text(encoding="utf-8"))
    retained_appearance = json.loads((user / "tag_appearance.json").read_text(encoding="utf-8"))
    assert any(item["id"] == "removed" and item["display"] == "restored" for item in restored["tags"])
    assert "removed" not in restored["removed_tag_ids"]
    assert "removed" not in restored["merged_tag_ids"]
    assert retained_appearance["categories"]["one"]["text"] == "#222222"


def test_default_sync_applies_retirement_but_preserves_explicit_restoration(tmp_path):
    defaults = tmp_path / "defaults"
    user = tmp_path / "user"
    defaults.mkdir()
    user.mkdir()
    _write(defaults / "foundation_tags.json", {
        "schema_version": 1,
        "tags": [{
            "id": "retired_router", "display": "retired router",
            "category": "uncategorized",
        }],
    })
    _write(defaults / "promoted_tags.json", {
        "schema_version": 1, "tags": [], "merge_rules": [],
        "removed_tag_ids": ["retired_router"], "merged_tag_ids": {},
    })

    sync_promoted_defaults(defaults, user)
    payload = json.loads((user / "tags.json").read_text(encoding="utf-8"))
    assert payload["tags"] == []
    assert payload["removed_tag_ids"] == ["retired_router"]
    assert payload["merged_tag_ids"] == {}

    payload["removed_tag_ids"] = []
    payload["tags"].append({
        "id": "retired_router", "display": "restored router",
        "category": "uncategorized",
    })
    _write(user / "tags.json", payload)

    sync_promoted_defaults(defaults, user)

    restored = json.loads((user / "tags.json").read_text(encoding="utf-8"))
    assert restored["removed_tag_ids"] == []
    assert restored["merged_tag_ids"] == {}
    assert restored["tags"] == [{
        "id": "retired_router", "display": "restored router",
        "category": "uncategorized",
    }]


def test_private_future_default_dialog_is_separate_and_task_focused(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QLabel
    from qt_app.knowledge_promotion_dialog import KnowledgePromotionDialog

    app = QApplication.instance() or QApplication([])
    candidate = PromotionCandidate(
        "category_example",
        "category",
        "Example Category",
        "Update",
        "Category",
        {"id": "example", "name": "Example"},
        selected_by_default=False,
    )
    dialog = KnowledgePromotionDialog(
        _promotion_root(tmp_path), candidates=[candidate]
    )
    dialog.show()
    app.processEvents()

    headings = [
        label.text()
        for label in dialog.findChildren(QLabel)
        if label.objectName() == "sectionTitle"
    ]
    assert headings == ["Propose local changes as future defaults"]
    assert dialog.tree.headerItem().text(0) == "Include"
    assert dialog.summary.text() == "1 eligible local change • 0 checked"
    assert "Check one or more candidates" in dialog.validation.text()
    assert dialog.apply_button.text() == "Apply to Future Defaults…"
    assert not dialog.apply_button.isEnabled()
    assert not any(
        "Reset" in button.text()
        for button in dialog.findChildren(type(dialog.apply_button))
    )
    assert dialog.tree.topLevelItem(0).checkState(0) == Qt.Unchecked
    dialog.close()


def test_future_default_dialog_retains_checked_proposal_when_recovery_holds_apply(
    monkeypatch, tmp_path, qt_test_scope,
):
    # Native dialog component evidence, not a shell-entry journey. Confirmation
    # is supplied here; the actual service and recovery admission are exercised.
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from qt_app import knowledge_promotion_dialog as module
    root = _promotion_root(tmp_path)
    candidate = PromotionCandidate("category_kept", "category", "Kept", "Update",
        "Category", {"id": "kept", "name": "Reviewed category", "parent_id": None})
    dialog = qt_test_scope.show(module.KnowledgePromotionDialog(root, candidates=[candidate]),
        size=(1180, 760))
    item = dialog.tree.topLevelItem(0)
    assert item.checkState(0) == Qt.Checked
    # Default proposals start checked; explicitly exclude and re-include through
    # the visible checkbox before applying, rather than injecting selection.
    rect = dialog.tree.visualItemRect(item)
    QTest.mouseClick(dialog.tree.viewport(), Qt.LeftButton,
        pos=QPoint(rect.left() + 9, rect.center().y()))
    assert item.checkState(0) == Qt.Unchecked
    QTest.mouseClick(dialog.tree.viewport(), Qt.LeftButton,
        pos=QPoint(rect.left() + 9, rect.center().y()))
    assert item.checkState(0) == Qt.Checked and dialog.apply_button.isEnabled()
    before = (root / "data" / "defaults" / "categories.json").read_bytes()
    pending = RulePairAdmission(root / "data" / "user").pending_root
    pending.mkdir()
    (pending / "opaque").write_bytes(b"pending")
    errors = []
    monkeypatch.setattr(module.QMessageBox, "question", lambda *_a, **_k: module.QMessageBox.Yes)
    monkeypatch.setattr(module.QMessageBox, "critical", lambda _parent, title, text: errors.append((title, text)))
    monkeypatch.setattr(module.QMessageBox, "information", lambda *_a, **_k: pytest.fail("False success"))
    QTest.mouseClick(dialog.apply_button, Qt.LeftButton)
    qt_test_scope.settle()
    assert errors and errors[0][0] == "Promotion failed"
    assert "recovery is pending" in errors[0][1]
    assert dialog.isVisible() and item.checkState(0) == Qt.Checked
    assert (root / "data" / "defaults" / "categories.json").read_bytes() == before
    assert not (root / "backups").exists()
