from __future__ import annotations

import json
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.conflict_rules import ConflictRule, ConflictRuleEngine
from core.knowledge_relationships import (
    ENTAILMENT,
    SCOPED_CONSTRAINT,
    SPECIFICITY,
    KnowledgeRelationship,
    KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore
from core.relationship_workspace import (
    RelationshipWorkspaceService,
    effective_constraint_tag_ids,
    relationship_fingerprint,
)
from core.tag_database import TagDatabase
from core.automation_rule_conversion import RulePairAdmission, RuleConversionAdmissionError
from core.tag_order_workspace import CategoryWorkspaceSession


def _workspace(tmp_path):
    return RelationshipWorkspaceService(
        "data/defaults/relationships.json",
        tmp_path / "relationships.json",
    )


def _bound_constraint_workspace(tmp_path, *,workspace_bound=True):
    default=tmp_path/"default-relationships.json"
    default.write_text('{"schema_version":1,"relationships":[]}\n',encoding="utf-8")
    tags=TagDatabase(tmp_path/"tags.json",rule_pair_admission=RulePairAdmission(tmp_path))
    first=tags.add_known_tag("dull",category="style")
    second=tags.add_known_tag("iridescent",category="style")
    first.conflicts=[second.id]; tags.save()
    current=KnowledgeRelationshipRegistry.from_legacy(tags,kinds=(SCOPED_CONSTRAINT,)).relationships[0]
    service=RelationshipWorkspaceService(default,tmp_path/"relationships.json",tags=tags if workspace_bound else None)
    return service,tags,current


@pytest.mark.parametrize("mode",["workspace_only","supplied_only","matching","unbound_snapshot"])
def test_relationship_workspace_retains_selected_binding_through_save_reset_and_readback(tmp_path,monkeypatch,mode):
    import core.relationship_workspace as module
    service,tags,current=_bound_constraint_workspace(tmp_path,workspace_bound=mode!="supplied_only")
    supplied=None if mode=="workspace_only" else TagDatabase(tags.path) if mode=="unbound_snapshot" else tags
    binding=tags.rule_pair_admission; original=RulePairAdmission.admit; depth=0
    @contextmanager
    def tracked(owner):
        nonlocal depth
        with original(owner):
            depth+=1
            try:yield
            finally:depth-=1
    monkeypatch.setattr(RulePairAdmission,"admit",tracked)
    original_atomic=module._atomic_json; reads=[]
    def checked_atomic(*args,**kwargs):
        assert depth>0
        return original_atomic(*args,**kwargs)
    monkeypatch.setattr(module,"_atomic_json",checked_atomic)
    def checked_tags(path,**kwargs):
        assert depth>0 and kwargs.get("rule_pair_admission")==binding
        reads.append(path)
        return TagDatabase(path,**kwargs)
    monkeypatch.setattr(module,"TagDatabase",checked_tags)
    service.save_override(replace(current,scope="same_character"),compatibility_tags=supplied,
        legacy_relationship=current if supplied is not None else None)
    assert depth==0
    if supplied is not None:assert len(reads)==2
    service.reset_override(current.id,compatibility_tags=supplied)
    assert depth==0 and tags.rule_pair_admission==binding


@pytest.mark.parametrize("action",["save","reset","recover"])
def test_constraint_pending_refuses_before_work(tmp_path,monkeypatch,action):
    service,tags,current=_bound_constraint_workspace(tmp_path)
    before=tags.path.read_bytes(); pending=tags.rule_pair_admission.pending_root
    pending.mkdir(); (pending/"opaque").write_bytes(b"pending")
    for method in ("_save_override_admitted","_reset_override_admitted"):
        monkeypatch.setattr(service,method,lambda *_a,**_k:pytest.fail("Work started"))
    monkeypatch.setattr(RelationshipWorkspaceService,"_recover_interrupted_constraint_transactions_admitted",
        classmethod(lambda *_a,**_k:pytest.fail("Recovery started")))
    with pytest.raises(RuleConversionAdmissionError,match="pending"):
        if action=="save":service.save_override(current,compatibility_tags=tags)
        elif action=="reset":service.reset_override(current.id,compatibility_tags=tags)
        else:service.recover_interrupted_constraint_transactions(tmp_path)
    assert tags.path.read_bytes()==before and not service.user_store.path.exists()
    assert not (tmp_path/"backups").exists()


@pytest.mark.parametrize("change",["remove_binding","replace_tags","missing_tags","destination","foreign_snapshot"])
def test_relationship_workspace_refuses_changed_profile_before_work(tmp_path,monkeypatch,change):
    service,tags,current=_bound_constraint_workspace(tmp_path)
    supplied=tags
    if change=="remove_binding":tags.rule_pair_admission=None
    elif change=="replace_tags":service.tags=TagDatabase(tmp_path/"foreign"/"tags.json")
    elif change=="missing_tags":service.tags=None
    elif change=="destination":service.user_store.path=tmp_path/"foreign"/"relationships.json"
    else:supplied=TagDatabase(tmp_path/"foreign"/"tags.json",rule_pair_admission=RulePairAdmission(tmp_path/"foreign"))
    monkeypatch.setattr(service,"_save_override_admitted",lambda *_a,**_k:pytest.fail("Save started"))
    with pytest.raises(RuleConversionAdmissionError):service.save_override(current,compatibility_tags=supplied)
    assert not service.user_store.path.exists() and not (tmp_path/"backups").exists()


def test_effective_workspace_resolves_merged_tag_endpoints_without_rewriting_user_file(
    tmp_path,
):
    default_path = tmp_path / "default-relationships.json"
    default_path.write_text(
        '{"schema_version": 1, "relationships": []}\n', encoding="utf-8"
    )
    user_path = tmp_path / "relationships.json"
    user_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "relationships": [
                    KnowledgeRelationship(
                        id="historical",
                        kind="entailment",
                        endpoints=(
                            RelationshipEndpoint("tag", "donor", "donor"),
                            RelationshipEndpoint("tag", "other", "other"),
                        ),
                        directed=True,
                    ).to_dict()
                ],
            }
        ),
        encoding="utf-8",
    )
    tag_path = tmp_path / "tags.json"
    tag_path.write_text(
        json.dumps(
            {
                "schema_version": TagDatabase.SCHEMA_VERSION,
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
    original = user_path.read_bytes()

    effective = RelationshipWorkspaceService(
        default_path, user_path, tags=TagDatabase(tag_path),
    ).effective

    relationship = next(item for item in effective if item.id == "historical")
    assert tuple(endpoint.id for endpoint in relationship.endpoints) == (
        "survivor", "other",
    )
    assert user_path.read_bytes() == original


def test_user_override_is_additive_recoverable_and_resettable(tmp_path):
    service = _workspace(tmp_path)
    original = next(item for item in service.effective if item.id == "hair.allowed.length")
    changed = replace(original, label="Reviewed Hair Length")

    manifest = service.save_override(
        changed,
        expected_fingerprint=relationship_fingerprint(original),
        backup_root=tmp_path / "backups",
    )

    assert manifest.exists()
    effective = next(item for item in service.effective if item.id == original.id)
    assert effective.label == "Reviewed Hair Length"
    assert effective.layer == "user"
    assert RelationshipStore(tmp_path / "relationships.json").relationships[original.id]

    reset_manifest = service.reset_override(
        original.id,
        expected_fingerprint=relationship_fingerprint(effective),
        backup_root=tmp_path / "backups",
    )
    assert reset_manifest.exists()
    restored = next(item for item in service.effective if item.id == original.id)
    assert restored == original


def test_relationship_override_rejects_stale_editor(tmp_path):
    service = _workspace(tmp_path)
    original = service.effective[0]
    service.save_override(
        replace(original, label="First"),
        expected_fingerprint=relationship_fingerprint(original),
    )

    with pytest.raises(RuntimeError, match="changed after it was opened"):
        service.save_override(
            replace(original, label="Stale"),
            expected_fingerprint=relationship_fingerprint(original),
        )


def test_migration_assessment_maps_replaced_hair_conflict_without_writing(tmp_path):
    service = _workspace(tmp_path)
    tags = TagDatabase(tmp_path / "tags.json")
    for value in ("short hair", "long hair", "very long hair"):
        tags.add_known_tag(value, category="appearance_hair_length")
    legacy = KnowledgeRelationshipRegistry.from_legacy(
        tags,
        conflicts=ConflictRuleEngine([
            ConflictRule(
                "hair_length_same_character",
                ["short hair", "long hair", "very long hair"],
                scope="same_character",
                label="Conflicting hair lengths on one character",
                relationship_id="hair.length.contrary_branches",
            )
        ]),
    )

    before = (tmp_path / "relationships.json").exists()
    assessment = service.assess_legacy_migration(legacy)

    assert assessment.legacy_total > 0
    assert assessment.already_represented >= 1
    assert not before
    assert not (tmp_path / "relationships.json").exists()


def test_projection_free_shipped_conflict_rules_do_not_reenter_migration(tmp_path):
    service = _workspace(tmp_path)
    conflicts = ConflictRuleEngine.load("data/defaults/conflicts.json")
    legacy = KnowledgeRelationshipRegistry.from_legacy(
        TagDatabase(tmp_path / "tags.json"),
        conflicts=conflicts,
        kinds=("scoped_constraint",),
    )

    assessment = service.assess_legacy_migration(legacy)

    assert len(conflicts.rules) == 61
    assert assessment.legacy_total == 0
    assert assessment.already_represented == 0
    assert not assessment.additions


def test_subject_count_inline_projection_resolves_to_shipped_canonical_family(tmp_path):
    service = _workspace(tmp_path)
    tags = TagDatabase(tmp_path / "tags.json")
    one = tags.add_known_tag("1girl", category="image_subject_count")
    two = tags.add_known_tag("2girls", category="image_subject_count")
    one.conflicts = [two.id]
    tags._rebuild_lookup()
    legacy = KnowledgeRelationshipRegistry.from_legacy(
        tags, kinds=("scoped_constraint",)
    )

    entries = service.workspace_entries(legacy)
    entry = next(
        item
        for item in entries
        if item.relationship.id == "subject_count.female.exact.contrary"
    )

    assert entry.authority == "default"
    assert entry.migration_state == "compatibility_projection"
    assert entry.compatibility_sources == ("tag.relations.conflicts",)

    assessment = service.assess_legacy_migration(legacy)
    assert assessment.already_represented == assessment.legacy_total == 1
    assert assessment.additions == ()


def test_modifier_value_projection_matches_one_canonical_tag_value_by_name(tmp_path):
    default_path = tmp_path / "default-relationships.json"
    user_path = tmp_path / "relationships.json"
    tags = TagDatabase(tmp_path / "tags.json")
    shirt = tags.add_known_tag("blue shirt", category="shirt")
    shirt.attributes = ["blue"]
    blue = tags.add_known_tag("blue", category="modifier_color")
    blue.id = "foundation_blue"
    tags.tags.pop("blue")
    tags.tags[blue.id] = blue
    tags._rebuild_lookup()
    canonical = KnowledgeRelationship(
        id="modifier.blue-shirt.color",
        kind="modifier_value",
        endpoints=(
            RelationshipEndpoint("tag", shirt.id, shirt.display),
            RelationshipEndpoint("tag", blue.id, blue.display),
        ),
        source="reviewed",
        layer="default",
    )
    store = RelationshipStore(default_path)
    store.replace((canonical,))
    store.save_verified()
    legacy = KnowledgeRelationshipRegistry.from_legacy(
        tags, kinds=("modifier_value",),
    )

    assessment = RelationshipWorkspaceService(
        default_path, user_path,
    ).assess_legacy_migration(legacy)

    assert assessment.already_represented == assessment.legacy_total == 1
    assert assessment.additions == ()

    store.replace((replace(canonical, disabled=True),))
    store.save_verified()
    disabled_assessment = RelationshipWorkspaceService(
        default_path, user_path,
    ).assess_legacy_migration(legacy)
    assert disabled_assessment.already_represented == 1
    assert disabled_assessment.additions == ()

    ambiguous = replace(
        canonical,
        id="modifier.blue-shirt.other-family",
        endpoints=(
            canonical.endpoints[0],
            RelationshipEndpoint("tag", "other_blue", "blue"),
        ),
    )
    store.replace((replace(canonical, disabled=True), ambiguous))
    store.save_verified()
    active_assessment = RelationshipWorkspaceService(
        default_path, user_path,
    ).assess_legacy_migration(legacy)
    assert active_assessment.already_represented == 1
    assert active_assessment.additions == ()

    store.replace((canonical, ambiguous))
    store.save_verified()
    ambiguous_assessment = RelationshipWorkspaceService(
        default_path, user_path,
    ).assess_legacy_migration(legacy)
    assert ambiguous_assessment.already_represented == 0
    assert len(ambiguous_assessment.additions) == 1


def test_migration_assessment_indexes_exact_representatives_once(monkeypatch):
    import core.relationship_workspace as workspace_module

    relationships = tuple(
        KnowledgeRelationship(
            id=f"relationship.{index:05d}",
            kind="usually_related",
            endpoints=(
                RelationshipEndpoint("tag", f"source.{index:05d}"),
                RelationshipEndpoint("tag", "shared.target"),
            ),
            source="synthetic_scale",
        )
        for index in range(20_000)
    )

    class SyntheticService(RelationshipWorkspaceService):
        @property
        def effective(self):
            return relationships

    semantic_calls = 0
    original_semantic_key = workspace_module._semantic_key

    def count_semantic_key(relationship):
        nonlocal semantic_calls
        semantic_calls += 1
        return original_semantic_key(relationship)

    monkeypatch.setattr(workspace_module, "_semantic_key", count_semantic_key)
    service = object.__new__(SyntheticService)

    assessment = service.assess_legacy_migration(
        SimpleNamespace(relationships=relationships)
    )

    assert assessment.already_represented == assessment.legacy_total == 20_000
    assert assessment.additions == ()
    assert semantic_calls == 20_000


def test_scoped_inventory_allocates_compatibility_sets_only_for_legacy_matches(monkeypatch):
    import core.relationship_workspace as workspace_module

    endpoints=(RelationshipEndpoint("tag","left"),RelationshipEndpoint("tag","right"))
    scoped=KnowledgeRelationship("scoped",SCOPED_CONSTRAINT,endpoints,directed=False)
    relationships=tuple(
        KnowledgeRelationship(str(index),"usually_related",endpoints)
        for index in range(20_000)
    )+(scoped,)

    class SyntheticService(RelationshipWorkspaceService):
        @property
        def effective(self):
            return relationships

    service=object.__new__(SyntheticService)
    service.user_store=SimpleNamespace(relationships={})
    empty_sets=0

    def counted_set(*args):
        nonlocal empty_sets
        if not args:
            empty_sets+=1
        return set(*args)

    monkeypatch.setattr(workspace_module,"set",counted_set,raising=False)
    legacy=SimpleNamespace(relationships=tuple(
        KnowledgeRelationship(
            "legacy."+source,SCOPED_CONSTRAINT,endpoints,source=source,
            details=(("canonical_relationship_id",scoped.id),),
        ) for source in ("legacy.b","legacy.a")
    ))
    entries=service.workspace_entries(legacy,kinds=(SCOPED_CONSTRAINT,))
    assert empty_sets==2
    assert len(entries)==1 and entries[0].relationship is scoped
    assert entries[0].migration_state=="compatibility_projection"
    assert entries[0].compatibility_sources==("legacy.a","legacy.b")
    empty_sets=0
    canonical=service.workspace_entries(kinds=(SCOPED_CONSTRAINT,))
    assert empty_sets==0
    assert canonical[0].migration_state=="canonical"
    assert canonical[0].compatibility_sources==()


def test_scoped_workspace_entries_match_exhaustive_filter_with_cross_kind_representative(
    tmp_path,
):
    default_path = tmp_path / "default-relationships.json"
    user_path = tmp_path / "relationships.json"
    red = RelationshipEndpoint("tag", "red", "red")
    blue = RelationshipEndpoint("tag", "blue", "blue")
    green = RelationshipEndpoint("tag", "green", "green")
    yellow = RelationshipEndpoint("tag", "yellow", "yellow")
    canonical = KnowledgeRelationship(
        "scoped.canonical", SCOPED_CONSTRAINT, (red, blue), directed=False,
        details=(("compatibility_projection", "tag.relations.conflicts"),),
    )
    disabled = KnowledgeRelationship(
        "scoped.disabled", SCOPED_CONSTRAINT, (green, yellow), directed=False,
        disabled=True,
    )
    redirected = KnowledgeRelationship(
        "cross.kind.typed", ENTAILMENT, (red, green), directed=True,
    )
    default_store = RelationshipStore(default_path)
    default_store.replace((canonical, disabled, redirected))
    default_store.save_verified()
    user = KnowledgeRelationship(
        "scoped.personal", SCOPED_CONSTRAINT, (blue, green), directed=False,
        layer="user", source="user_review",
    )
    user_store = RelationshipStore(user_path)
    user_store.replace((user,))
    user_store.save_verified()
    service = RelationshipWorkspaceService(default_path, user_path)
    legacy = KnowledgeRelationshipRegistry((
        KnowledgeRelationship(
            "legacy.inline", SCOPED_CONSTRAINT, (red, blue), directed=False,
            source="tag.relations.conflicts",
        ),
        KnowledgeRelationship(
            "legacy.needs-review", SCOPED_CONSTRAINT, (green, yellow), directed=False,
            source="tag.relations.conflicts",
        ),
        KnowledgeRelationship(
            "legacy.cross-kind", SCOPED_CONSTRAINT, (red, green), directed=False,
            source="tag.relations.conflicts",
            details=(("canonical_relationship_id", redirected.id),),
        ),
    ))

    exhaustive = tuple(
        entry for entry in service.workspace_entries(legacy)
        if entry.relationship.kind == SCOPED_CONSTRAINT
    )
    scoped = service.workspace_entries(legacy, kinds=(SCOPED_CONSTRAINT,))

    assert scoped == exhaustive
    assert next(item for item in scoped if item.relationship.id == canonical.id).migration_state == (
        "compatibility_projection"
    )
    assert next(item for item in scoped if item.relationship.id == user.id).authority == "personal"
    assert next(item for item in scoped if item.relationship.id == disabled.id).relationship.disabled
    assert all(item.relationship.id != "legacy.cross-kind" for item in scoped)


def test_representative_index_limits_semantic_indexes_without_changing_matches(monkeypatch):
    import core.relationship_workspace as workspace_module

    source = RelationshipEndpoint("tag", "source", "source")
    target = RelationshipEndpoint("tag", "target", "target")
    constraint_left = RelationshipEndpoint("tag", "left", "left")
    constraint_right = RelationshipEndpoint("tag", "right", "right")
    specificity = KnowledgeRelationship(
        "typed.specificity", SPECIFICITY, (source, target), directed=True,
    )
    cross_kind = KnowledgeRelationship(
        "typed.cross-kind", "usually_related", (source, constraint_left),
        directed=False,
    )
    scoped = KnowledgeRelationship(
        "typed.scoped", SCOPED_CONSTRAINT, (constraint_left, constraint_right),
        directed=False,
    )
    unrelated = tuple(
        KnowledgeRelationship(
            f"typed.unrelated.{index}", "usually_related",
            (RelationshipEndpoint("tag", f"u{index}"), target), directed=False,
        )
        for index in range(20)
    )
    typed = (specificity, cross_kind, scoped, *unrelated)
    entailment = KnowledgeRelationship(
        "legacy.entailment", ENTAILMENT, (source, target), directed=True,
        source="tag.relations.implies",
    )
    malformed_conflict = KnowledgeRelationship(
        "legacy.conflict", SCOPED_CONSTRAINT, (source, constraint_left),
        directed=False, source="tag.relations.conflicts",
        details=(("canonical_relationship_id", cross_kind.id),),
    )
    legacy = (entailment, malformed_conflict)
    exhaustive = workspace_module._LegacyRepresentativeIndex(typed)
    expected = tuple(exhaustive.representative(item) for item in legacy)
    calls = []
    original_semantic_key = workspace_module._semantic_key

    def counted_semantic_key(relationship):
        calls.append(relationship.id)
        return original_semantic_key(relationship)

    monkeypatch.setattr(workspace_module, "_semantic_key", counted_semantic_key)
    optimized = workspace_module._LegacyRepresentativeIndex(
        typed, legacy_kinds={item.kind for item in legacy},
    )

    assert tuple(optimized.representative(item) for item in legacy) == expected
    assert expected == (specificity, cross_kind)
    assert calls == [specificity.id, scoped.id]


def test_inline_constraint_migrates_to_symmetric_canonical_authority(tmp_path):
    default_path = tmp_path / "default-relationships.json"
    default_path.write_text(
        '{"schema_version": 1, "relationships": []}\n', encoding="utf-8"
    )
    user_path = tmp_path / "relationships.json"
    tags = TagDatabase(tmp_path / "tags.json")
    dull = tags.add_known_tag("dull", category="style")
    iridescent = tags.add_known_tag("iridescent", category="style")
    iridescent.conflicts = [dull.id]
    tags._rebuild_lookup()
    tags.save()
    service = RelationshipWorkspaceService(default_path, user_path)
    legacy = KnowledgeRelationshipRegistry.from_legacy(
        tags, kinds=("scoped_constraint",)
    )
    current = next(
        item
        for item in legacy.relationships
        if {endpoint.id for endpoint in item.endpoints} == {dull.id, iridescent.id}
    )

    entries = service.workspace_entries(legacy)
    entry = next(item for item in entries if item.relationship.id == current.id)
    assert entry.authority == "compatibility"
    assert entry.migration_state == "migration_required"
    assert effective_constraint_tag_ids(
        tags,
        dull.id,
        default_path=default_path,
        user_path=user_path,
    ) == (iridescent.id,)

    migrated = replace(current, scope="same_character", label="Contrary finishes")
    manifest = service.save_override(
        migrated,
        expected_fingerprint=relationship_fingerprint(current),
        backup_root=tmp_path / "backups",
        compatibility_tags=tags,
        legacy_relationship=current,
    )

    assert manifest.exists()
    stored = RelationshipStore(user_path).relationships[current.id]
    assert stored.scope == "same_character"
    assert dict(stored.details)["compatibility_projection"] == "tag.relations.conflicts"
    reloaded = TagDatabase(tags.path)
    assert reloaded.tags[dull.id].conflicts == []
    assert reloaded.tags[iridescent.id].conflicts == []
    stored_tags = json.loads(tags.path.read_text(encoding="utf-8"))
    assert stored_tags["schema_version"] == TagDatabase.SCHEMA_VERSION
    assert all(
        "conflicts" not in item.get("relations", {})
        for item in stored_tags["tags"]
    )
    assert effective_constraint_tag_ids(
        reloaded,
        iridescent.id,
        default_path=default_path,
        user_path=user_path,
    ) == (dull.id,)

    service.save_override(
        replace(stored, disabled=True),
        expected_fingerprint=relationship_fingerprint(stored),
        backup_root=tmp_path / "backups",
        compatibility_tags=reloaded,
    )
    disabled_tags = TagDatabase(tags.path)
    assert disabled_tags.tags[dull.id].conflicts == []
    assert disabled_tags.tags[iridescent.id].conflicts == []
    assert effective_constraint_tag_ids(
        disabled_tags,
        dull.id,
        default_path=default_path,
        user_path=user_path,
    ) == ()

    disabled = RelationshipStore(user_path).relationships[current.id]
    service.reset_override(
        disabled.id,
        expected_fingerprint=relationship_fingerprint(disabled),
        backup_root=tmp_path / "backups",
        compatibility_tags=disabled_tags,
    )
    reset_tags = TagDatabase(tags.path)
    assert reset_tags.tags[dull.id].conflicts == []
    assert reset_tags.tags[iridescent.id].conflicts == [dull.id]


@pytest.mark.parametrize("bound",[False,True])
def test_constraint_transaction_rolls_back_both_authority_files(tmp_path, monkeypatch,bound):
    import core.relationship_workspace as workspace_module

    data_root = tmp_path / "user"
    default_path = tmp_path / "default-relationships.json"
    default_path.write_text(
        '{"schema_version": 1, "relationships": []}\n', encoding="utf-8"
    )
    tags = TagDatabase(data_root / "tags.json",rule_pair_admission=RulePairAdmission(data_root) if bound else None)
    dull = tags.add_known_tag("dull", category="style")
    iridescent = tags.add_known_tag("iridescent", category="style")
    iridescent.conflicts = [dull.id]
    tags._rebuild_lookup()
    tags.save()
    original_tags = tags.path.read_bytes()
    service = RelationshipWorkspaceService(
        default_path, data_root / "relationships.json"
    )
    legacy = KnowledgeRelationshipRegistry.from_legacy(
        tags, kinds=("scoped_constraint",)
    )
    current = legacy.relationships[0]
    real_atomic_json = workspace_module._atomic_json
    failed = False

    def fail_first_tag_write(path, payload):
        nonlocal failed
        if Path(path) == tags.path and not failed:
            failed = True
            raise OSError("simulated tag write failure")
        real_atomic_json(path, payload)

    monkeypatch.setattr(workspace_module, "_atomic_json", fail_first_tag_write)
    with pytest.raises(OSError, match="simulated tag write failure"):
        service.save_override(
            replace(current, scope="same_character"),
            expected_fingerprint=relationship_fingerprint(current),
            compatibility_tags=tags,
            legacy_relationship=current,
        )

    assert tags.path.read_bytes() == original_tags
    assert not service.user_store.path.exists()
    manifest_path = next(
        (data_root / "backups" / "relationship-constraint").glob(
            "*/recovery.json"
        )
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["status"] == "restored"


def test_pending_constraint_transaction_is_restored_before_startup_load(tmp_path):
    data_root = tmp_path / "user"
    data_root.mkdir()
    relationship_path = data_root / "relationships.json"
    tag_path = data_root / "tags.json"
    old_relationships = b'{"schema_version": 1, "relationships": []}\n'
    old_tags = b'{"schema_version": 1, "tags": [], "merge_rules": []}\n'
    relationship_path.write_bytes(b'{"interrupted": true}\n')
    tag_path.write_bytes(b'{"interrupted": true}\n')
    backup = data_root / "backups" / "relationship-constraint" / "pending"
    backup.mkdir(parents=True)
    (backup / "0_relationships.json").write_bytes(old_relationships)
    (backup / "1_tags.json").write_bytes(old_tags)
    manifest_path = backup / "recovery.json"
    manifest_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "status": "pending",
                "files": [
                    {
                        "target": str(relationship_path.resolve()),
                        "backup": "0_relationships.json",
                        "existed": True,
                    },
                    {
                        "target": str(tag_path.resolve()),
                        "backup": "1_tags.json",
                        "existed": True,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    restored = RelationshipWorkspaceService.recover_interrupted_constraint_transactions(
        data_root
    )

    assert restored == (manifest_path,)
    assert relationship_path.read_bytes() == old_relationships
    assert tag_path.read_bytes() == old_tags
    assert json.loads(manifest_path.read_text(encoding="utf-8"))["status"] == "restored"


def test_startup_recovers_relationship_transactions_before_default_sync(monkeypatch):
    import core.app_state as app_state_module
    from core.allowed_dimension_policy import AllowedDimensionPolicyService
    from core.modifier_composition import ModifierCompositionService
    from core.tag_identity_merge import TagIdentityMergeService

    events = []
    monkeypatch.setattr(
        TagIdentityMergeService,
        "recover_interrupted",
        classmethod(lambda _cls, _root: events.append("identity_merge_recover")),
    )
    monkeypatch.setattr(
        RelationshipWorkspaceService,
        "recover_interrupted_constraint_transactions",
        classmethod(lambda _cls, _root: events.append("constraint_recover")),
    )
    monkeypatch.setattr(
        CategoryWorkspaceSession,
        "recover_interrupted",
        classmethod(lambda _cls, _root: events.append("category_workspace_recover")),
    )
    monkeypatch.setattr(
        ModifierCompositionService,
        "recover_interrupted",
        classmethod(lambda _cls, _root: events.append("composition_recover")),
    )
    monkeypatch.setattr(
        AllowedDimensionPolicyService,
        "recover_interrupted",
        classmethod(lambda _cls, _root: events.append("allowed_policy_recover")),
    )

    def stop_after_order_check(_defaults, _user):
        assert events == [
            "identity_merge_recover",
            "category_workspace_recover",
            "constraint_recover",
            "composition_recover",
            "allowed_policy_recover",
        ]
        raise RuntimeError("order checked")

    monkeypatch.setattr(
        app_state_module, "sync_promoted_defaults", stop_after_order_check
    )

    with pytest.raises(RuntimeError, match="order checked"):
        app_state_module._load_knowledge()
