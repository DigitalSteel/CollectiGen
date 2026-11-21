from pathlib import Path
from types import SimpleNamespace

import pytest

from core.annotation import AIEvidence, CharacterAnnotation, ImageAnnotation
from core.character_database import CharacterDatabase, CharacterRecord, OutfitRecord
from core.dataset_index import DatasetIndex
from core.image_record import ImageRecord
from core.source_inspection import (
    ImageEvidenceInspector,
    ImageEvidenceReport,
    workflow_source_lookup_names,
)
from core.tag_database import RemovedTagArchive, TagDatabase
from core.workflow_semantic_proof import WorkflowSemanticProof


def _record(annotation):
    return SimpleNamespace(annotation=annotation)


@pytest.fixture
def engine(monkeypatch):
    """Use an inert evaluator so tests exercise proof inputs, not user rules."""
    value = SimpleNamespace(
        rules={},
        conflicts=SimpleNamespace(
            rules=(), relationship_evaluator=None, relationship_error="",
        ),
    )
    monkeypatch.setattr(
        "core.workflow_semantic_proof.active_automation_engine",
        lambda _knowledge: value,
    )
    return value


@pytest.fixture
def databases(tmp_path):
    return TagDatabase(tmp_path / "tags.json"), CharacterDatabase(tmp_path / "characters")


def _service(knowledge, characters, ignored=()):
    # Recreate the service after an authority edit, as production restoration
    # does, rather than retaining a process-local lookup memo.
    return WorkflowSemanticProof(knowledge, characters, None, ignored)


def test_default_subject_clues_preserve_pre_update_receipts(engine, databases):
    from dataclasses import fields, make_dataclass
    from core.conflict_rules import ConflictRule
    from core.conflict_policy import ConflictSubjectPolicy
    from core.image_authority_initialization import _rules_fingerprint

    knowledge, characters = databases
    rule = ConflictRule("synthetic-conflict", ["blue eyes", "green eyes"])
    legacy_type = make_dataclass("LegacyConflictRule", [
        (item.name, item.type) for item in fields(rule)
        if item.name != "subject_matching"
    ])
    engine.conflicts.rules = [legacy_type(**{
        item.name: getattr(rule, item.name) for item in fields(rule)
        if item.name != "subject_matching"
    })]
    record = _record(ImageAnnotation("sample.png", sdxl_tags=["blue eyes"]))
    old_fingerprint = _rules_fingerprint(engine, knowledge)
    old_proof = _service(knowledge, characters).build(record)

    engine.conflicts.rules = [rule]
    assert _rules_fingerprint(engine, knowledge) == old_fingerprint
    assert _service(knowledge, characters).matches(old_proof)

    # A real fallback-policy edit must not inherit default-policy validity.
    rule.subject_matching = ConflictSubjectPolicy(single_tags=("one subject",))
    assert _rules_fingerprint(engine, knowledge) != old_fingerprint
    assert not _service(knowledge, characters).matches(old_proof)


@pytest.mark.parametrize("scoped", [False, True])
@pytest.mark.parametrize("legacy", [False, True])
def test_explicit_default_receipts_survive_update(engine, databases, monkeypatch, scoped, legacy):
    import json
    from dataclasses import asdict
    from core.conflict_rules import ConflictRule
    from core.conflict_policy import ConflictSubjectPolicy
    from core import workflow_semantic_proof as module

    knowledge, characters = databases
    first = knowledge.add_known_tag("blue eyes", category="appearance")
    second = knowledge.add_known_tag("green eyes", category="appearance")
    relationship = _edge(first.id, second.id, kind="scoped_constraint", directed=False)
    rule = ConflictRule("synthetic-conflict", [first.display, second.display],
                        relationship_id=relationship.id if scoped else "")
    _graph(engine, [relationship] if scoped else [], [rule])
    record = _record(ImageAnnotation("sample.png", sdxl_tags=[first.display]))
    # Reconstruct the exact serialization shipped by 1361a7b5, then reopen it
    # through JSON as a later build would. Do not derive expected hashes from
    # the compatibility serializer under test.
    with monkeypatch.context() as previous_build:
        previous_build.setattr(module, "conflict_rule_cache_payload",
                               lambda value, **_kwargs: asdict(value))
        proof = _service(knowledge, characters).build(record)
    if legacy:
        for key in ("relationship_scope", "scoped_hard", "relationship_digest"):
            proof.pop(key)
    proof = json.loads(json.dumps(proof))
    assert _service(knowledge, characters).matches(proof)
    rule.subject_matching = ConflictSubjectPolicy(single_tags=("one subject",))
    assert not _service(knowledge, characters).matches(proof)


def test_future_default_policy_change_is_not_legacy_compatible():
    from core.conflict_rules import ConflictRule
    from core.conflict_policy import ConflictSubjectPolicy, conflict_rule_cache_payload
    rule = ConflictRule("future", [])
    assert "subject_matching" not in conflict_rule_cache_payload(rule)
    rule.subject_matching = ConflictSubjectPolicy(multiple_tags=("crowd",))
    assert "subject_matching" in conflict_rule_cache_payload(rule)


def test_conflict_edit_after_update_keeps_unrelated_image_proof(engine, databases, monkeypatch):
    from dataclasses import asdict
    from core.conflict_rules import ConflictRule
    from core.conflict_policy import ConflictSubjectPolicy
    from core import workflow_semantic_proof as module
    knowledge, characters = databases
    first = knowledge.add_known_tag("blue eyes", category="appearance")
    second = knowledge.add_known_tag("green eyes", category="appearance")
    unrelated = knowledge.add_known_tag("portrait", category="appearance")
    relation = _edge(first.id, second.id, kind="scoped_constraint", directed=False)
    changed = ConflictRule(relation.id, [], relationship_id=relation.id)
    # Include an ordinary unscoped rule: adding the new default field to this
    # unaffected rule was enough to defeat every image's old scoped proof.
    _graph(engine, [relation], [changed, ConflictRule("other-rule", ["left", "right"])])
    with monkeypatch.context() as old_build:
        old_build.setattr(module, "conflict_rule_cache_payload", lambda value, **_kwargs: asdict(value))
        service = _service(knowledge, characters)
        affected = service.build(_record(ImageAnnotation("affected.png", sdxl_tags=[first.display])))
        retained = service.build(_record(ImageAnnotation("other.png", sdxl_tags=[unrelated.display])))
    changed.subject_matching = ConflictSubjectPolicy(single_tags=("one subject",))
    current = _service(knowledge, characters)
    assert current.matches(retained)
    assert not current.matches(affected)


def test_unrelated_tag_edit_retains_complete_proof(engine, databases):
    knowledge, characters = databases
    knowledge.add_known_tag("blue eyes", category="appearance")
    proof = _service(knowledge, characters).build(
        _record(ImageAnnotation("sample.png", sdxl_tags=["blue eyes"]))
    )

    knowledge.add_known_tag("unrelated prop", category="objects")

    assert _service(knowledge, characters).matches(proof)


def test_unknown_tag_becoming_known_invalidates_proof(engine, databases):
    knowledge, characters = databases
    proof = _service(knowledge, characters).build(
        _record(ImageAnnotation("sample.png", sdxl_tags=["newly reviewed tag"]))
    )

    knowledge.add_known_tag("newly reviewed tag", category="appearance")

    assert not _service(knowledge, characters).matches(proof)


def test_alias_ambiguity_and_removed_identity_invalidate_proof(engine, databases):
    knowledge, characters = databases
    first = knowledge.add_known_tag("first meaning", category="appearance")
    first.aliases = ["shared meaning"]
    knowledge._rebuild_lookup()
    proof = _service(knowledge, characters).build(
        _record(ImageAnnotation("sample.png", sdxl_tags=["shared meaning"]))
    )

    second = knowledge.add_known_tag("second meaning", category="objects")
    second.aliases = ["shared meaning"]
    knowledge._rebuild_lookup()

    assert not _service(knowledge, characters).matches(proof)

    # A complete removal archive is also an identity outcome, even where no
    # live tag currently owns the raw name.
    removed = knowledge.tags.pop(first.id)
    knowledge.removed_tag_ids.add(first.id)
    knowledge.removed_tag_archives["retired_first"] = RemovedTagArchive(
        id="retired_first",
        removed_at="2026-09-09T00:00:00+00:00",
        source="test",
        reason="proof fixture",
        removed_tags=[removed.to_dict()],
        recovery_kinds={first.id: "archived_user"},
    )
    knowledge.tags.pop(second.id)
    knowledge.removed_tag_ids.add(second.id)
    knowledge.removed_tag_archives["retired_second"] = RemovedTagArchive(
        id="retired_second",
        removed_at="2026-09-09T00:00:01+00:00",
        source="test",
        reason="proof fixture",
        removed_tags=[second.to_dict()],
        recovery_kinds={second.id: "archived_user"},
    )
    knowledge._rebuild_lookup()

    assert not _service(knowledge, characters).matches(proof)


def test_stored_identity_redirect_invalidates_proof(engine, databases):
    knowledge, characters = databases
    old = knowledge.add_known_tag("old name", category="appearance")
    target = knowledge.add_known_tag("current name", category="appearance")
    annotation = ImageAnnotation(
        "sample.png", sdxl_tags=["old name"], tag_identities={"old name": old.id},
    )
    proof = _service(knowledge, characters).build(_record(annotation))

    knowledge.tags.pop(old.id)
    knowledge.merged_tag_ids[old.id] = target.id
    knowledge._rebuild_lookup()

    assert not _service(knowledge, characters).matches(proof)


def test_negative_ai_source_pending_and_decision_values_are_captured(engine, databases):
    knowledge, characters = databases
    annotation = ImageAnnotation(
        "sample.png",
        sdxl_tags=["confirmed"],
        confirmed_absent=["confirmed absent"],
        source={
            "rejected_tags": ["source rejected"],
            "candidate_findings": [
                {"kind": "tag", "value": "source candidate", "sources": ["Exif"]},
            ],
        },
        ai_evidence=[AIEvidence(
            kind="sdxl_tags",
            tags=[{"tag": "ai pending"}],
            decisions={"ai pending": "deferred"},
        )],
    )
    proof = _service(knowledge, characters).build(
        _record(annotation),
        candidate_findings=[{"kind": "tag", "value": "current pending"}],
    )

    assert {
        "confirmed", "confirmed absent", "source rejected", "source candidate",
        "ai pending", "current pending",
    }.issubset(proof["inputs"]["names"])
    knowledge.add_known_tag("ai pending", category="appearance")

    assert not _service(knowledge, characters).matches(proof)


def test_ignored_sentence_change_only_invalidates_rows_containing_sentence(engine, databases):
    knowledge, characters = databases
    proof = _service(knowledge, characters).build(
        _record(ImageAnnotation("sample.png", plain_language=["Golden hour light."]))
    )

    assert _service(knowledge, characters, {"another sentence"}).matches(proof)
    assert not _service(knowledge, characters, {"golden hour light."}).matches(proof)


def test_outfit_existence_changes_are_exact(engine, databases):
    knowledge, characters = databases
    annotation = ImageAnnotation("sample.png")
    annotation.characters = [CharacterAnnotation(slot=1, outfit_ids=["look_a"])]
    proof = _service(knowledge, characters).build(_record(annotation))

    characters.outfits["unrelated"] = OutfitRecord("unrelated", "Unrelated")
    assert _service(knowledge, characters).matches(proof)

    characters.outfits["look_a"] = OutfitRecord("look_a", "Reviewed outfit")
    assert not _service(knowledge, characters).matches(proof)


def test_output_projection_tracks_referenced_character_but_not_unrelated_one(engine, databases):
    knowledge, characters = databases
    characters.characters["hero"] = CharacterRecord("hero", "Original Hero")
    annotation = ImageAnnotation("sample.png")
    annotation.characters = [CharacterAnnotation(slot=1, character_id="hero")]
    proof = _service(knowledge, characters).build(
        _record(annotation), include_output_health=True,
    )

    characters.characters["other"] = CharacterRecord("other", "Unrelated Character")
    assert _service(knowledge, characters).matches(proof)

    characters.characters["hero"].name = "Renamed Hero"
    assert not _service(knowledge, characters).matches(proof)


def test_hard_rule_contract_and_malformed_or_unknown_proofs_fail_closed(engine, databases):
    knowledge, characters = databases
    proof = _service(knowledge, characters).build(
        _record(ImageAnnotation("sample.png", sdxl_tags=["blue eyes"]))
    )

    engine.rules["new_rule"] = {"source": "blue eyes"}
    assert not _service(knowledge, characters).matches(proof)
    assert not _service(knowledge, characters).matches(None)
    assert not _service(knowledge, characters).matches({"version": 1})
    assert not _service(knowledge, characters).matches({
        "version": 999, "hard": proof["hard"], "inputs": proof["inputs"],
        "digest": proof["digest"],
    })


def test_source_inspection_requires_explicit_complete_coverage(engine, databases):
    knowledge, characters = databases
    record = _record(ImageAnnotation("sample.png", sdxl_tags=["blue eyes"]))
    proof_service = WorkflowSemanticProof(
        knowledge, characters, None, (), inspect_sources=True,
    )

    # No TXT source is complete coverage and must be represented by an empty
    # list; ``None`` continues to mean that the source lookup outcome is not
    # known, and therefore cannot safely be reused.
    assert proof_service.build(record) is None
    assert proof_service.build(record, source_lookup_names=[]) is not None


def test_index_reuses_only_semantically_valid_unchanged_families_without_reads(
    engine, tmp_path, monkeypatch,
):
    knowledge = TagDatabase(tmp_path / "tags.json")
    characters = CharacterDatabase(tmp_path / "characters")
    known = knowledge.add_known_tag("blue eyes", category="appearance")
    library = tmp_path / "library"
    library.mkdir()
    images = [library / f"sample_{index}.png" for index in range(3)]
    annotations = [
        ImageAnnotation(image.name, sdxl_tags=["blue eyes"], tag_identities={"blue eyes": known.id})
        for image in images
    ]
    annotations[1].source = {
        "candidate_findings": [{"kind": "tag", "value": "pending exact tag"}],
    }
    for image, annotation in zip(images, annotations):
        image.write_bytes(b"synthetic image")
        image.with_suffix(".txt").write_text("saved caption", encoding="utf-8")
        image.with_suffix(".tags.json").write_text("{}", encoding="utf-8")

    index = DatasetIndex(library, tmp_path / "cache")
    for image, annotation in zip(images, annotations):
        index.put(image, annotation.all_structured_tags())
    initial = _service(knowledge, characters)
    payloads = {
        image: {
            "version": 3,
            "ready": True,
            "rating_tags": annotation.all_structured_tags(),
            "workflow_dependencies": initial.build(_record(annotation)),
        }
        for image, annotation in zip(images, annotations)
    }
    index.record_workflow_states(payloads, context_fingerprint="old-context")

    # A context change caused by an unrelated vocabulary row permits every
    # exact proof to survive; cached recovery does not reopen image authority.
    knowledge.add_known_tag("unrelated vocabulary", category="objects")
    after_unrelated = _service(knowledge, characters)
    validator = lambda payload: after_unrelated.matches(payload.get("workflow_dependencies"))
    fail_read = lambda *_args, **_kwargs: pytest.fail("workflow cache reuse reopened image authority")
    with monkeypatch.context() as blocked:
        blocked.setattr(ImageRecord, "load", fail_read)
        blocked.setattr(Path, "read_bytes", fail_read)
        blocked.setattr(Path, "read_text", fail_read)
        restored = index.cached_workflow_states(
            context_fingerprint="after-unrelated", context_validator=validator,
        )
    assert set(restored) == set(images)

    # A newly known pending candidate changes only the dependent row.
    knowledge.add_known_tag("pending exact tag", category="appearance")
    after_pending = _service(knowledge, characters)
    pending_validator = lambda payload: after_pending.matches(payload.get("workflow_dependencies"))
    retained = index.cached_workflow_states(
        context_fingerprint="after-pending", context_validator=pending_validator,
    )
    assert set(retained) == {images[0], images[2]}

    # Same-context index validation checks the current file-family signature
    # only; it must reject the edited TXT without parsing it.
    images[0].with_suffix(".txt").write_text("changed saved caption", encoding="utf-8")
    with monkeypatch.context() as blocked:
        blocked.setattr(ImageRecord, "load", fail_read)
        blocked.setattr(Path, "read_bytes", fail_read)
        blocked.setattr(Path, "read_text", fail_read)
        current = index.validated_workflow_states(
            images,
            context_fingerprint="after-pending",
            context_validator=pending_validator,
        )
    assert set(current) == {images[2]}


def test_txt_negative_lookup_trace_invalidates_when_name_becomes_known(
    engine, databases, tmp_path,
):
    knowledge, characters = databases
    caption = tmp_path / "sample.txt"
    caption.write_text("newly discovered exact tag", encoding="utf-8")
    source = ImageEvidenceInspector(knowledge=knowledge)._read_txt(caption)
    report = ImageEvidenceReport(tmp_path / "sample.png", [source])
    lookup_names = workflow_source_lookup_names(report)

    # TXT classification deliberately does not depend on vocabulary. Its proof
    # still must retain every emitted semantic input, including a tag currently
    # unknown to System Knowledge, so a later vocabulary addition is checked.
    assert "newly discovered exact tag" in lookup_names
    proof = WorkflowSemanticProof(
        knowledge, characters, None, (), inspect_sources=True,
    ).build(
        _record(ImageAnnotation("sample.png")), source_lookup_names=lookup_names,
    )
    knowledge.add_known_tag("newly discovered exact tag", category="appearance")

    assert not WorkflowSemanticProof(
        knowledge, characters, None, (), inspect_sources=True,
    ).matches(proof)


def test_ten_thousand_cached_matches_reuse_lookup_outcomes(engine, databases, monkeypatch):
    knowledge, characters = databases
    known = knowledge.add_known_tag("blue eyes", category="appearance")
    annotation = ImageAnnotation(
        "sample.png", sdxl_tags=["blue eyes"], tag_identities={"blue eyes": known.id},
    )
    service = _service(knowledge, characters)
    proof = service.build(_record(annotation))
    calls = {"find": 0, "owners": 0, "removed": 0, "resolved": 0}
    for name, method in (
        ("find", knowledge.find),
        ("identity_owner_ids", knowledge.identity_owner_ids),
        ("removed_identity_ids", knowledge.removed_identity_ids),
        ("resolve_tag_id", knowledge.resolve_tag_id),
    ):
        key = {
            "find": "find",
            "identity_owner_ids": "owners",
            "removed_identity_ids": "removed",
            "resolve_tag_id": "resolved",
        }[name]

        def counted(*args, _method=method, _key=key, **kwargs):
            calls[_key] += 1
            return _method(*args, **kwargs)

        monkeypatch.setattr(knowledge, name, counted)

    for _ in range(10_000):
        assert service.matches(proof)

    # All three lookup families are bounded by the one unique confirmed value;
    # a restart validator must not turn 10,000 saved rows into 10,000 lookups.
    assert calls == {"find": 0, "owners": 0, "removed": 0, "resolved": 0}


@pytest.mark.parametrize("key,value",[("names",["x"]*4097),("present","not a list"),
    ("stored_ids",{"x":[]}), ("outfits",[None]),("sentences",["x"*262145])])
def test_unbounded_or_malformed_cached_inputs_are_rejected_before_lookup(engine,databases,monkeypatch,key,value):
    import copy
    from unittest.mock import Mock
    service=_service(*databases)
    proof=service.build(_record(ImageAnnotation("sample.png",sdxl_tags=["blue eyes"])))
    proof=copy.deepcopy(proof);proof["inputs"][key]=value
    lookup=Mock(side_effect=AssertionError("invalid cache must not query knowledge"))
    monkeypatch.setattr(service,"_lookup",lookup)
    assert not service.matches(proof)
    lookup.assert_not_called()


def test_semantic_lookup_memo_has_a_fixed_bound(engine,databases):
    service=_service(*databases)
    service.MAX_LOOKUPS=8
    for index in range(32):service._lookup(f"unknown candidate {index}")
    assert len(service._lookups)==8
    assert "unknown candidate 0" not in service._lookups


def test_workflow_validator_refreshes_when_active_rule_engine_changes(engine,databases,monkeypatch):
    from core.image_workflow_state import ImageWorkflowStateService
    knowledge,characters=databases
    service=ImageWorkflowStateService(knowledge,characters)
    old=service.semantic_validator()
    proof=service._semantic_proof.build(_record(ImageAnnotation("sample.png")))
    payload={"workflow_dependencies":proof,"rating_tags":[],"score_issues":[]}
    assert old(payload)
    replacement=SimpleNamespace(rules={"new_rule":True},conflicts=engine.conflicts)
    monkeypatch.setattr("core.workflow_semantic_proof.active_automation_engine",lambda _:replacement)
    assert not service.semantic_validator()(payload)

def _graph(engine, relationships, conflicts=()):
    from core.knowledge_relationships import KnowledgeRelationshipRegistry
    from core.relationship_evaluator import RelationshipEvaluator
    engine.conflicts.relationship_evaluator = RelationshipEvaluator(
        KnowledgeRelationshipRegistry(relationships)
    )
    engine.conflicts.rules = conflicts


def _edge(source, target, *, kind="specificity", disabled=False, directed=True):
    from core.knowledge_relationships import KnowledgeRelationship, RelationshipEndpoint
    return KnowledgeRelationship(
        f"{kind}:{source}:{target}", kind,
        (RelationshipEndpoint("tag", source), RelationshipEndpoint("tag", target)),
        directed=directed, disabled=disabled,
    )


@pytest.mark.parametrize("kind", ["specificity", "entailment", "scoped_constraint"])
def test_restored_relationship_retains_unrelated_status(engine, databases, kind):
    from core.conflict_rules import ConflictRule
    knowledge, characters = databases
    unrelated = knowledge.add_known_tag("blue eyes", category="appearance")
    original = knowledge.add_known_tag("retired garment", category="appearance")
    target = knowledge.add_known_tag("garment", category="appearance")
    relation = _edge(original.id, target.id, kind=kind, directed=kind!="scoped_constraint")
    _graph(engine, [])
    before = _service(knowledge, characters)
    unrelated_proof = before.build(_record(ImageAnnotation("other.png", sdxl_tags=[unrelated.display])))
    affected_proof = before.build(_record(ImageAnnotation("affected.png", sdxl_tags=[original.display])))
    conflicts = [ConflictRule(relation.id, [], relationship_id=relation.id)] if kind=="scoped_constraint" else ()
    _graph(engine, [relation], conflicts)
    after = _service(knowledge, characters)
    assert after.hard != before.hard
    assert after.matches(unrelated_proof)
    assert not after.matches(affected_proof)


def test_added_transitive_relationship_and_absent_input_are_dependencies(engine, databases):
    knowledge, characters = databases
    first = knowledge.add_known_tag("specific garment", category="appearance")
    middle = knowledge.add_known_tag("garment", category="appearance")
    broad = knowledge.add_known_tag("clothing", category="appearance")
    _graph(engine, [_edge(first.id, middle.id)])
    proof = _service(knowledge, characters).build(_record(ImageAnnotation(
        "sample.png", confirmed_absent=[first.display],
    )))
    _graph(engine, [_edge(first.id, middle.id), _edge(middle.id, broad.id)])
    assert not _service(knowledge, characters).matches(proof)


def test_constraint_activation_checks_ancestor_without_connecting_other_branches(engine, databases):
    from dataclasses import replace
    knowledge, characters = databases
    child = knowledge.add_known_tag("narrow tag", category="appearance")
    parent = knowledge.add_known_tag("broad tag", category="appearance")
    other = knowledge.add_known_tag("opposing tag", category="appearance")
    constraint = _edge(parent.id, other.id, kind="scoped_constraint", directed=False, disabled=True)
    _graph(engine, [_edge(child.id, parent.id), constraint])
    proof = _service(knowledge, characters).build(_record(ImageAnnotation("sample.png", sdxl_tags=[child.display])))
    _graph(engine, [_edge(child.id, parent.id), replace(constraint, disabled=False)])
    assert not _service(knowledge, characters).matches(proof)


def test_unknown_relationship_policy_stays_a_hard_guard(engine, databases):
    knowledge, characters = databases
    known = knowledge.add_known_tag("blue eyes", category="appearance")
    proof = _service(knowledge, characters).build(_record(ImageAnnotation("sample.png", sdxl_tags=[known.display])))
    _graph(engine, [_edge("unrelated", "other", kind="future_policy")])
    assert not _service(knowledge, characters).matches(proof)


def test_legacy_proof_survives_install_and_incomplete_scope_fails_closed(engine, databases):
    knowledge, characters = databases
    service = _service(knowledge, characters)
    proof = service.build(_record(ImageAnnotation("sample.png")))
    legacy = {key:value for key,value in proof.items()
              if key not in {"relationship_scope", "scoped_hard", "relationship_digest"}}
    assert _service(knowledge, characters).matches(legacy)
    assert not service.matches({**legacy, "relationship_scope":1})
    _graph(engine, [_edge("unrelated", "other")])
    assert not _service(knowledge, characters).matches(legacy)

def test_deferred_source_validation_returns_receipts_and_reports_progress(engine, tmp_path, monkeypatch):
    library=tmp_path/"library"; library.mkdir()
    images=[library/f"sample_{i}.png" for i in range(65)]
    index=DatasetIndex(library,tmp_path/"cache")
    for image in images:
        image.write_bytes(b"synthetic")
        image.with_suffix(".tags.json").write_text("{}",encoding="utf-8")
        index.put(image,[])
    index.record_workflow_states({image:{"ready":True} for image in images},context_fingerprint="old")
    receipts={};progress=[]
    with monkeypatch.context() as blocked:
        blocked.setattr(index,"fingerprint",lambda _path:pytest.fail("redundant up-front filesystem probe"))
        values=index.validated_workflow_states(images,context_fingerprint="new",
            context_validator=lambda _payload:True,source_fingerprints=receipts,
            validate_sources=False,progress=lambda current,total:progress.append((current,total)))
    assert set(values)==set(receipts)==set(images)
    assert progress==[(0,65),(32,65),(64,65),(65,65)]
    # The caller's immediate check still refuses a changed source receipt.
    images[0].with_suffix(".tags.json").write_text('{"changed":true}',encoding="utf-8")
    assert index.fingerprint(images[0])!=receipts[images[0]]
    assert index.fingerprint(images[1])==receipts[images[1]]

def test_archived_relationship_restore_preserves_unrelated_proof(tmp_path):
    import json
    from core import CategoryRegistry, CategoryWorkspaceSession, PatternRegistry
    defaults=tmp_path/"defaults"; defaults.mkdir()
    (defaults/"categories.json").write_text(json.dumps({"schema_version":2,
        "categories":[{"id":"appearance","name":"Appearance"}]}),encoding="utf-8")
    (defaults/"patterns.json").write_text('{"schema_version":1,"patterns":[]}',encoding="utf-8")
    categories=CategoryRegistry(defaults/"categories.json",tmp_path/"categories.json")
    tags=TagDatabase(tmp_path/"tags.json"); tags.apply_category_ordering(categories)
    retired=tags.add_known_tag("retired tag",category="appearance")
    related=tags.add_known_tag("related tag",category="appearance")
    tags.add_known_tag("unrelated tag",category="appearance"); tags.save()
    relationship=_edge(related.id,retired.id,kind="entailment")
    (defaults/"relationships.json").write_text(json.dumps({"schema_version":1,
        "relationships":[relationship.to_dict()]}),encoding="utf-8")
    patterns=PatternRegistry(defaults/"patterns.json",tmp_path/"patterns.json")
    removal=CategoryWorkspaceSession(tags,categories,patterns)
    removal.remove_tags((retired.id,),reason="Synthetic retirement"); removal.save()

    def snapshot():
        current_categories=CategoryRegistry(defaults/"categories.json",tmp_path/"categories.json")
        current_tags=TagDatabase(tags.path); current_tags.apply_category_ordering(current_categories)
        session=CategoryWorkspaceSession(current_tags,current_categories,patterns)
        relationships=dict(session.default_relationships.relationships)
        relationships.update(session._state.relationships)
        engine=SimpleNamespace(rules={},conflicts=SimpleNamespace(rules=(),relationship_error="",
            relationship_evaluator=SimpleNamespace(registry=SimpleNamespace(relationships=tuple(relationships.values())))))
        return session,WorkflowSemanticProof(current_tags,None,current_categories,(),engine=engine)

    restore,before=snapshot()
    unrelated=before.build(_record(ImageAnnotation("other.png",sdxl_tags=["unrelated tag"])))
    affected=before.build(_record(ImageAnnotation("related.png",sdxl_tags=[related.display])))
    restore.restore_tags((retired.id,),source="synthetic_image_editor"); restore.save()
    _,after=snapshot()
    assert before.hard!=after.hard
    assert before.scoped_hard==after.scoped_hard
    assert after.matches(unrelated)
    assert not after.matches(affected)


@pytest.mark.parametrize("change", ["unrelated", "referenced", "source", "late_invalidation", "legacy"])
def test_startup_rule_result_rebinding_is_scoped_and_durable(tmp_path, monkeypatch, change):
    import hashlib,json
    from core.automation_rules import AutomationEngine
    from core.conflict_rules import ConflictRuleEngine
    from core.image_authority_initialization import ImageAuthorityInitializationService
    library=tmp_path/"library"; library.mkdir()
    image=library/"image.png"; image.write_bytes(b"synthetic")
    knowledge=TagDatabase(tmp_path/"tags.json")
    tag=knowledge.add_known_tag("blue eyes",category="appearance")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=[tag.display])
    raw=json.dumps(record.annotation.to_dict()).encode("utf-8")
    record.sidecar_path.write_bytes(raw)
    engine=AutomationEngine({},knowledge,ConflictRuleEngine())
    service=ImageAuthorityInitializationService(knowledge=knowledge,automation_engine=engine,gather_source_evidence=False)
    old=service.current_rules_fingerprint(); job=service.current_job_fingerprint()
    result=service.derive_rule_result(record,authority_sha256=hashlib.sha256(raw).hexdigest())
    if change=="legacy":result.pop("semantic_dependencies")
    index=DatasetIndex(library,tmp_path/"cache"); index.put(image,[tag.display])
    index.record_managed_completion(image,rules_fingerprint=old,job_fingerprint=job,derived_result=result)
    index.record_managed_dependencies(image,tag_ids=[tag.id])
    knowledge.add_known_tag("unrelated prop",category="appearance")
    if change=="referenced":
        tag.display="renamed eyes"; knowledge._rebuild_lookup()
    if change=="source":
        record.sidecar_path.write_text('{"changed":true}',encoding="utf-8")
        index.put(image,[])
    current=ImageAuthorityInitializationService(knowledge=knowledge,automation_engine=engine,gather_source_evidence=False)
    new=current.current_rules_fingerprint(); assert old!=new
    def rebind(payload):
        if change=="late_invalidation":index.invalidate_managed_image(image)
        return current.reusable_derived_result(payload)
    with monkeypatch.context() as blocked:
        blocked.setattr(ImageRecord,"load",lambda *_args:pytest.fail("reopened image authority"))
        blocked.setattr(index,"fingerprint",lambda *_args:pytest.fail("repeated source validation"))
        kept=index.rebind_managed_rule_results([image],rules_fingerprint=new,job_fingerprint=job,
            validated_images={image},rebind=rebind)
    expected={image} if change=="unrelated" else set()
    assert kept==expected
    restarted=DatasetIndex(library,tmp_path/"cache")
    assert restarted.trusted_managed_images([image],rules_fingerprint=new,job_fingerprint=job,
        validated_images={image},require_rule_results=True)==expected
    if expected:
        assert restarted.managed_dependency_refresh_images([image])==set()
        saved=restarted.managed_rule_result(image,rules_fingerprint=new)
        assert saved["candidate_findings"]==result["candidate_findings"]
        assert saved["automatic_rule_state"]["fingerprint"]==new
    assert record.sidecar_path.read_bytes()==raw if change!="source" else record.sidecar_path.read_text()== '{"changed":true}'

def test_startup_rebinding_cancels_between_durable_batches(tmp_path):
    import hashlib,json
    from core.automation_rules import AutomationEngine
    from core.conflict_rules import ConflictRuleEngine
    from core.image_authority_initialization import ImageAuthorityInitializationService
    library=tmp_path/"library"; library.mkdir()
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")
    images=[library/f"image_{i:03}.png" for i in range(130)]
    record=ImageRecord(images[0],auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation("synthetic.png",sdxl_tags=["blue eyes"])
    raw=json.dumps(record.annotation.to_dict()).encode("utf-8")
    engine=AutomationEngine({},knowledge,ConflictRuleEngine())
    before=ImageAuthorityInitializationService(knowledge=knowledge,automation_engine=engine,gather_source_evidence=False)
    old=before.current_rules_fingerprint();job=before.current_job_fingerprint()
    result=before.derive_rule_result(record,authority_sha256=hashlib.sha256(raw).hexdigest())
    index=DatasetIndex(library,tmp_path/"cache")
    with index.connect() as db:
        for image in images:
            image.write_bytes(b"synthetic");image.with_suffix(".tags.json").write_bytes(raw)
            index.put(image,[],db=db)
            index.record_managed_completion(image,rules_fingerprint=old,job_fingerprint=job,derived_result=result,db=db)
    knowledge.add_known_tag("unrelated prop",category="appearance")
    current=ImageAuthorityInitializationService(knowledge=knowledge,automation_engine=engine,gather_source_evidence=False)
    new=current.current_rules_fingerprint();calls=[]
    def rebind(payload):
        calls.append(1)
        return current.reusable_derived_result(payload)
    kept=index.rebind_managed_rule_results(images,rules_fingerprint=new,job_fingerprint=job,
        validated_images=set(images),rebind=rebind,should_continue=lambda:len(calls)<70)
    assert kept==set(images[:64]) and len(calls)==70
    restarted=DatasetIndex(library,tmp_path/"cache")
    assert restarted.trusted_managed_images(images,rules_fingerprint=new,job_fingerprint=job,
        validated_images=set(images),require_rule_results=True)==kept
    # Resume only the requested remainder; unrelated old rows stay untouched.
    resumed=restarted.rebind_managed_rule_results(images[64:66],rules_fingerprint=new,job_fingerprint=job,
        validated_images=set(images),rebind=current.reusable_derived_result)
    assert resumed==set(images[64:66])
    assert restarted.trusted_managed_images(images,rules_fingerprint=new,job_fingerprint=job,
        validated_images=set(images),require_rule_results=True)==set(images[:66])


def test_small_status_refresh_fetches_only_requested_rows(tmp_path, monkeypatch):
    library=tmp_path/"library"
    index=DatasetIndex(library,tmp_path/"cache")
    images=[library/f"synthetic_{i}.png" for i in range(513)]
    index.record_workflow_states({path:{"ready":True} for path in images},context_fingerprint="old")
    fetched=[];connect=index.connect
    def observed_connect():
        db=connect()
        def row_factory(cursor,row):
            if any(column[0]=="state_json" for column in cursor.description):
                fetched.append(Path(row[0]))
            return row
        db.row_factory=row_factory
        return db
    monkeypatch.setattr(index,"connect",observed_connect)
    selected=[images[7],images[-1]]
    values=index.validated_workflow_states(selected,context_fingerprint="new",
        context_validator=lambda _payload:True,validate_sources=False)
    assert set(values)==set(selected)
    assert set(fetched)==set(selected) and len(fetched)==2
    fetched.clear();validated=0
    def validate(_payload):
        nonlocal validated
        validated+=1
        return True
    with pytest.raises(InterruptedError,match="cancelled"):
        index.validated_workflow_states(images,context_fingerprint="new",
            context_validator=validate,validate_sources=False,
            should_continue=lambda:validated<256)
    assert validated==256 and len(fetched)==256
