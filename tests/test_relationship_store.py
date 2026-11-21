from __future__ import annotations

import json
import os

import pytest

from core.knowledge_relationships import (
    CATEGORY_BASE,
    CHARACTER_SOURCE,
    ENTAILMENT,
    IDENTITY_ALIAS,
    SCOPED_CONSTRAINT,
    SPECIFICITY,
    KnowledgeRelationship,
    KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.relationship_store import (
    RelationshipStore,
    apply_relationship_migration,
    canonicalize_relationship_tag_endpoints,
    load_effective_relationship_registry,
    plan_legacy_relationship_migration,
    validate_relationships,
)
from core.tag_database import TagDatabase


def _relationship(
    relationship_id,
    kind,
    source,
    target,
    *,
    directed=True,
    extras=None,
):
    return KnowledgeRelationship(
        relationship_id,
        kind,
        (RelationshipEndpoint("tag", source), RelationshipEndpoint("tag", target)),
        directed=directed,
        layer="user",
        extras=dict(extras or {}),
    )


def test_relationship_store_round_trips_unknown_fields(tmp_path):
    path = tmp_path / "relationships.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 3,
                "future_top": {"kept": True},
                "relationships": [
                    {
                        "id": "specific",
                        "version": 2,
                        "kind": SPECIFICITY,
                        "endpoints": [
                            {"kind": "tag", "id": "very_long", "future_endpoint": 1},
                            {"kind": "tag", "id": "long"},
                        ],
                        "directed": True,
                        "scope": "same_character",
                        "future_relationship": ["kept"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    store = RelationshipStore(path)
    payload = store.payload()

    assert store.schema_version == 3
    assert payload["future_top"] == {"kept": True}
    assert payload["relationships"][0]["future_relationship"] == ["kept"]
    assert payload["relationships"][0]["endpoints"][0]["future_endpoint"] == 1


def test_parsed_default_cache_uses_exact_bytes_and_isolates_store_maps(tmp_path):
    path=tmp_path/"relationships.json"
    first_record=_relationship("cached",ENTAILMENT,"source","target")

    def write(label):
        payload={
            "schema_version":1,
            "relationships":[{
                **first_record.to_dict(),
                "label":label,
            }],
        }
        path.write_text(
            json.dumps(payload,sort_keys=True,separators=(",",":")),
            encoding="utf-8",
        )

    write("first")
    first=RelationshipStore(path,cache_parsed=True)
    second=RelationshipStore(path,cache_parsed=True)

    assert first.relationships["cached"] is second.relationships["cached"]
    assert first._loaded_bytes is second._loaded_bytes
    first.relationships.clear()
    assert "cached" in second.relationships

    timestamps=path.stat()
    write("other")
    os.utime(path,ns=(timestamps.st_atime_ns,timestamps.st_mtime_ns))
    changed=RelationshipStore(path,cache_parsed=True)

    assert changed.relationships["cached"].label=="other"
    assert changed.relationships["cached"] is not second.relationships["cached"]


def test_parsed_default_cache_is_bounded_by_store_path(tmp_path,monkeypatch):
    import core.relationship_store as store_module

    monkeypatch.setattr(store_module,"_PARSED_STORE_CACHE",store_module.OrderedDict())
    for index in range(store_module._PARSED_STORE_CACHE_LIMIT+3):
        path=tmp_path/f"relationships-{index}.json"
        path.write_text(
            json.dumps({"schema_version":1,"relationships":[]}),encoding="utf-8",
        )
        RelationshipStore(path,cache_parsed=True)

    assert len(store_module._PARSED_STORE_CACHE)==store_module._PARSED_STORE_CACHE_LIMIT


def test_relationship_validation_rejects_cycles_overlap_and_invalid_aliases():
    values = (
        _relationship("a_b", SPECIFICITY, "a", "b"),
        _relationship("b_a", SPECIFICITY, "b", "a"),
        _relationship("conflict", SCOPED_CONSTRAINT, "a", "b", directed=False),
        _relationship("bad_alias", IDENTITY_ALIAS, "alias", "a"),
    )

    codes = {issue.code for issue in validate_relationships(values)}

    assert {"cycle", "semantic_constraint_overlap", "invalid_alias"} <= codes


def test_disabled_relationships_do_not_create_active_cycles_or_constraints():
    values = (
        _relationship("a_b", SPECIFICITY, "a", "b"),
        KnowledgeRelationship(
            "b_a_disabled",
            SPECIFICITY,
            (RelationshipEndpoint("tag", "b"), RelationshipEndpoint("tag", "a")),
            layer="user",
            disabled=True,
        ),
        KnowledgeRelationship(
            "constraint_disabled",
            SCOPED_CONSTRAINT,
            (RelationshipEndpoint("tag", "a"), RelationshipEndpoint("tag", "b")),
            directed=False,
            layer="user",
            disabled=True,
        ),
    )

    codes = {issue.code for issue in validate_relationships(values)}

    assert "cycle" not in codes
    assert "semantic_constraint_overlap" not in codes


def test_active_other_name_cannot_target_two_live_tags():
    relationships=(
        KnowledgeRelationship(
            id="alias.one",kind=IDENTITY_ALIAS,
            endpoints=(
                RelationshipEndpoint("alias_text","shared name","Shared Name"),
                RelationshipEndpoint("tag","tag_one","Tag One"),
            ),
        ),
        KnowledgeRelationship(
            id="alias.two",kind=IDENTITY_ALIAS,
            endpoints=(
                RelationshipEndpoint("alias_text","shared name","shared name"),
                RelationshipEndpoint("tag","tag_two","Tag Two"),
            ),
        ),
    )

    codes={issue.code for issue in validate_relationships(relationships)}

    assert "alias_collision" in codes


def test_relationship_validation_rejects_malformed_portable_endpoint_shapes():
    values = (
        KnowledgeRelationship(
            "bad_category_base",
            CATEGORY_BASE,
            (
                RelationshipEndpoint("tag", "a"),
                RelationshipEndpoint("tag", "b"),
            ),
        ),
        KnowledgeRelationship(
            "bad_character_source",
            CHARACTER_SOURCE,
            (
                RelationshipEndpoint("character", "hero"),
                RelationshipEndpoint("tag", "a"),
            ),
        ),
        KnowledgeRelationship(
            "bad_constraint",
            SCOPED_CONSTRAINT,
            (
                RelationshipEndpoint("character", "hero"),
                RelationshipEndpoint("tag", "a"),
            ),
            directed=False,
        ),
    )

    codes = {issue.code for issue in validate_relationships(values)}

    assert {
        "invalid_category_base",
        "invalid_character_source",
        "invalid_constraint",
    } <= codes


def test_migration_is_additions_first_stale_guarded_and_recoverable(tmp_path):
    tags = TagDatabase(tmp_path / "tags.json")
    broad = tags.add_known_tag("long hair", category="hair")
    specific = tags.add_known_tag("very long hair", category="hair")
    specific.parent_id = broad.id
    tags.save()
    source_before = tags.path.read_bytes()
    registry = KnowledgeRelationshipRegistry.from_legacy(tags)
    plan = plan_legacy_relationship_migration(
        registry, source_paths=(tags.path,), destination_layer="user"
    )
    store = RelationshipStore(tmp_path / "relationships.json")

    manifest = apply_relationship_migration(
        plan, store, backup_root=tmp_path / "backups"
    )

    assert tags.path.read_bytes() == source_before
    assert RelationshipStore(store.path).relationships
    assert '"status": "complete"' in manifest.read_text(encoding="utf-8")

    stale_plan = plan_legacy_relationship_migration(
        registry, source_paths=(tags.path,), destination_layer="user"
    )
    tags.tags[broad.id].notes = "changed"
    tags.save()
    with pytest.raises(RuntimeError, match="source changed"):
        apply_relationship_migration(stale_plan, RelationshipStore(tmp_path / "other.json"))


def test_store_rejects_stale_destination_and_restores_failed_readback(monkeypatch, tmp_path):
    path = tmp_path / "relationships.json"
    store = RelationshipStore(path)
    store.replace((_relationship("a_b", ENTAILMENT, "a", "b"),))
    store.save_verified(backup_root=tmp_path / "backups")

    opened = RelationshipStore(path)
    external = json.loads(path.read_text(encoding="utf-8"))
    external["external"] = True
    path.write_text(json.dumps(external), encoding="utf-8")
    with pytest.raises(RuntimeError, match="changed after"):
        opened.save_verified(backup_root=tmp_path / "backups")

    retry = RelationshipStore(path)
    before = path.read_bytes()
    normal_payload = retry.payload

    def corrupt_payload():
        payload = normal_payload()
        payload["relationships"] = [{"id": "broken", "kind": "x", "endpoints": []}]
        return payload

    monkeypatch.setattr(retry, "payload", corrupt_payload)
    with pytest.raises(ValueError):
        retry.save_verified(backup_root=tmp_path / "backups")
    assert path.read_bytes() == before
def test_effective_relationships_resolve_merged_tag_ids_without_rewriting_user_file(
    tmp_path,
):
    tag_path = tmp_path / "tags.json"
    tag_path.write_text(
        json.dumps(
            {
                "schema_version": 7,
                "tags": [
                    {"id": "survivor", "display": "survivor"},
                    {"id": "other", "display": "other"},
                ],
                "removed_tag_ids": ["donor"],
                "merged_tag_ids": {"donor": "survivor"},
            }
        ),
        encoding="utf-8",
    )
    default_path = tmp_path / "defaults.json"
    default_path.write_text(
        json.dumps({"schema_version": 1, "relationships": []}),
        encoding="utf-8",
    )
    user_path = tmp_path / "user.json"
    user_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "relationships": [
                    _relationship(
                        "historical", ENTAILMENT, "donor", "other"
                    ).to_dict()
                ],
            }
        ),
        encoding="utf-8",
    )
    original = user_path.read_bytes()
    tags = TagDatabase(tag_path)

    registry = load_effective_relationship_registry(
        tags=tags,
        default_path=default_path,
        user_path=user_path,
    )

    relationship = next(
        item for item in registry.relationships if item.id == "historical"
    )
    assert relationship.endpoints[0].id == "survivor"
    assert relationship.endpoints[0].label == "survivor"
    assert user_path.read_bytes() == original


def test_runtime_redirect_disables_relationship_that_collapses_to_self(tmp_path):
    tag_path = tmp_path / "tags.json"
    tag_path.write_text(
        json.dumps(
            {
                "schema_version": 7,
                "tags": [{"id": "survivor", "display": "survivor"}],
                "removed_tag_ids": ["donor"],
                "merged_tag_ids": {"donor": "survivor"},
            }
        ),
        encoding="utf-8",
    )
    tags = TagDatabase(tag_path)
    original = _relationship("collapsed", SPECIFICITY, "donor", "survivor")

    resolved = canonicalize_relationship_tag_endpoints((original,), tags)[0]

    assert resolved.disabled
    assert resolved.endpoints == original.endpoints
    assert dict(resolved.details)["runtime_redirect_state"] == (
        "collapsed_after_identity_merge"
    )


def test_scoped_constraint_validates_subject_matching_before_persistence(tmp_path):
    from core.conflict_policy import ConflictSubjectPolicy
    good = _relationship("subject.good", SCOPED_CONSTRAINT, "red", "blue", directed=False,
                         extras={"subject_matching": ConflictSubjectPolicy().to_dict()})
    assert not validate_relationships((good,))
    bad = _relationship("subject.bad", SCOPED_CONSTRAINT, "red", "blue", directed=False,
                        extras={"subject_matching": {"schema_version": 999}})
    assert "invalid_subject_matching" in {issue.code for issue in validate_relationships((bad,))}
    store = RelationshipStore(tmp_path / "relationships.json")
    with pytest.raises(ValueError):
        store.replace((bad,))
    assert not store.path.exists()
