from __future__ import annotations

import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from core import (
    AutomationRuleRepository,ReusableValueAuthorityAuditService,
    ReusableValueBindingMigrationService,VARIABLE_AUTHORITY_DECISIONS_KEY,
    VARIABLE_AUTHORITY_DECISION_KIND,VARIABLE_AUTHORITY_DECISION_UNDO_KIND,
    VARIABLE_IDENTITY_BINDINGS_KEY,VARIABLE_IDENTITY_MIGRATION_KIND,
)


class _Tags:
    def __init__(self,records,owners,removed=()):
        self.tags={record.id:record for record in records}
        self._owners=owners; self._removed=set(removed)

    def identity_owner_ids(self,value):
        return tuple(self._owners.get(value,()))

    def removed_identity_ids(self,value):
        return (value,) if value in self._removed else ()


class _Categories:
    paths={
        "colors":("modifier","modifier_color","colors"),
        "materials":("modifier","modifier_material","materials"),
        "species":("subjects","animal","species"),
    }

    def path_ids(self,value):return self.paths.get(value,(value,))


def _record(stable_id,display,category):
    return SimpleNamespace(id=stable_id,display=display,category=category)


def _migration_fixture(tmp_path):
    tmp_path.mkdir(parents=True,exist_ok=True)
    defaults=tmp_path/"defaults.json"
    user=tmp_path/"user.json"
    defaults.write_text(json.dumps({
        "schema_version":1,
        "variables":{"color":["blue","red"]},
        "merge_rules":[],
        "wildcard_rules":[{
            "pattern":"{color} shirt","remove":"shirt",
        }],
        "combine_rules":[],"ignore_rules":[],"disabled_rules":[],
        "variable_overrides":{},"tag_templates":[],
    }),encoding="utf-8")
    user.write_text(json.dumps({
        "schema_version":1,"future_owner":{"keep":True},
        "variables":{},"merge_rules":[],"wildcard_rules":[],
        "combine_rules":[],"ignore_rules":[],"disabled_rules":[],
        "variable_overrides":{},"tag_templates":[],
    }),encoding="utf-8")
    repository=AutomationRuleRepository(defaults,user)
    tags=_Tags(
        (_record("blue","blue","colors"),_record("red","red","colors")),
        {"blue":("blue",),"red":("red",)},
    )
    service=ReusableValueBindingMigrationService(
        repository,tags,_Categories(),journal_path=tmp_path/"journal.jsonl",
    )
    family=service.audit_service.audit(
        repository.combined(),repository.variables_with_origin(),
    ).families[0]
    preview=service.audit_service.preview_migration(
        repository.combined(),family,
    )
    return repository,tags,service,preview


def _stable_migration_fixture(tmp_path):
    tmp_path.mkdir(parents=True,exist_ok=True)
    defaults=tmp_path/"defaults.json"; user=tmp_path/"user.json"
    defaults.write_text(json.dumps({
        "schema_version":1,"variables":{"animal":["cat","dog"]},
        "merge_rules":[],"wildcard_rules":[{
            "pattern":"{animal} ears","remove":"animal ears",
        }],"combine_rules":[],"ignore_rules":[],"disabled_rules":[],
        "variable_overrides":{},"tag_templates":[],
    }),encoding="utf-8")
    user.write_text(json.dumps({"schema_version":1}),encoding="utf-8")
    repository=AutomationRuleRepository(defaults,user)
    tags=_Tags(
        (_record("cat","cat","species"),_record("dog","dog","species")),
        {"cat":("cat",),"dog":("dog",)},
    )
    service=ReusableValueBindingMigrationService(
        repository,tags,_Categories(),journal_path=tmp_path/"journal.jsonl",
    )
    family=service.audit_service.audit(
        repository.combined(),repository.variables_with_origin(),
    ).families[0]
    preview=service.audit_service.preview_migration(
        repository.combined(),family,
    )
    return repository,service,preview


def _authority_fixture(tmp_path,*,consumer=False):
    tmp_path.mkdir(parents=True,exist_ok=True)
    defaults=tmp_path/"defaults.json"; user=tmp_path/"user.json"
    defaults.write_text(json.dumps({
        "schema_version":1,"variables":{"height":["short","tall"]},
        "merge_rules":[],"wildcard_rules":([{
            "pattern":"{height} person","remove":"person",
        }] if consumer else []),
        "combine_rules":[],"ignore_rules":[],"disabled_rules":[],
        "variable_overrides":{},"tag_templates":[],
    }),encoding="utf-8")
    user.write_text(json.dumps({
        "schema_version":1,"future_owner":{"keep":True},
        "variables":{},"merge_rules":[],"wildcard_rules":[],
        "combine_rules":[],"ignore_rules":[],"disabled_rules":[],
        "variable_overrides":{},"tag_templates":[],
    }),encoding="utf-8")
    repository=AutomationRuleRepository(defaults,user)
    tags=_Tags((),{})
    service=ReusableValueBindingMigrationService(
        repository,tags,_Categories(),journal_path=tmp_path/"journal.jsonl",
    )
    family=service.audit_service.audit(
        repository.combined(),repository.variables_with_origin(),
    ).families[0]
    return repository,tags,service,family


def test_audit_classifies_scoped_stable_and_held_values_and_consumers():
    tags=_Tags(
        (
            _record("blue","blue","colors"),
            _record("red","red","colors"),
            _record("cat","cat","species"),
            _record("dog","dog","species"),
            _record("shared-a","shared","species"),
            _record("shared-b","shared other","species"),
        ),
        {
            "blue":("blue",),"red":("red",),"cat":("cat",),
            "dog":("dog",),"kitty":("cat",),
            "shared":("shared-a","shared-b"),
        },
        removed=("retired",),
    )
    rules={
        "variables":{},
        "merge_rules":[{"remove":["{color} shirt","{animal} ears"],"replace":"{color} animal shirt"}],
        "wildcard_rules":[{"pattern":"{material} coat","remove":"coat"}],
        "combine_rules":[],"ignore_rules":[],
        "tag_templates":[{"template":"{material} coat"}],
    }
    rows=(
        ("Default","color",("blue","red")),
        ("Default","animal",("kitty","dog")),
        ("User","material",("missing","retired","shared")),
        ("User","unused",("cat",)),
    )

    report=ReusableValueAuthorityAuditService(tags,_Categories()).audit(rules,rows)
    by_name={item.name:item for item in report.families}

    assert by_name["color"].classification=="typed_tag_review"
    assert by_name["color"].consumers==("Merge Rules 1",)
    assert by_name["animal"].classification=="stable_tag_review"
    assert by_name["animal"].values[0].identity_basis=="declared_alias"
    assert by_name["material"].classification=="review_required"
    assert [item.outcome for item in by_name["material"].values]==[
        "missing","tombstoned","collision",
    ]
    assert by_name["material"].consumers==(
        "Wildcard Rules 1","Tag Templates 1",
    )
    assert by_name["unused"].classification=="unused_review"


def test_audit_preserves_placeholder_identifier_separators():
    tags=_Tags((_record("book","book","objects"),),{"book":("book",)})
    rules={
        "variables":{},"merge_rules":[],
        "wildcard_rules":[{"pattern":"holding {held_item}","remove":"holding"}],
        "combine_rules":[],"ignore_rules":[],"tag_templates":[],
    }
    report=ReusableValueAuthorityAuditService(tags,_Categories()).audit(
        rules,(("Default","held_item",("book",)),),
    )
    assert report.families[0].name=="held_item"
    assert report.families[0].consumers==("Wildcard Rules 1",)


def test_preview_proposes_companion_stable_ids_and_proves_projection_parity():
    tags=_Tags(
        (_record("blue","blue","colors"),_record("red","red","colors")),
        {"blue":("blue",),"red":("red",)},
    )
    rules={
        "variables":{"color":["blue","red"]},
        "merge_rules":[],
        "wildcard_rules":[{"pattern":"{color} shirt","remove":"shirt"}],
        "combine_rules":[],"ignore_rules":[],"tag_templates":[],
    }
    service=ReusableValueAuthorityAuditService(tags,_Categories())
    family=service.audit(
        rules,(("Default","color",("blue","red")),),
    ).families[0]
    original=repr(rules)

    preview=service.preview_migration(rules,family)

    assert preview.ready_for_later_review
    assert preview.proposed_bindings==(
        ("blue","blue","blue","canonical"),
        ("red","red","red","canonical"),
    )
    assert len(preview.parity_cases)==2
    assert all(item.unchanged for item in preview.parity_cases)
    assert preview.parity_cases[0].input_tags==("blue shirt","shirt")
    assert len(preview.plan_fingerprint)==64
    assert preview.plan_fingerprint==service.preview_migration(
        rules,family,
    ).plan_fingerprint
    assert repr(rules)==original


def test_preview_holds_unscoped_and_bounded_families_without_a_write():
    tags=_Tags(
        (_record("cat","cat","species"),_record("dog","dog","species")),
        {"cat":("cat",),"dog":("dog",)},
    )
    rules={
        "variables":{"animal":["cat","dog"]},"merge_rules":[],
        "wildcard_rules":[{"pattern":"{animal} ears","remove":"animal ears"}],
        "combine_rules":[],"ignore_rules":[],"tag_templates":[],
    }
    service=ReusableValueAuthorityAuditService(tags,_Categories())
    family=service.audit(
        rules,(("Default","animal",("cat","dog")),),
    ).families[0]

    preview=service.preview_migration(rules,family,max_cases=1)

    assert not preview.ready_for_later_review
    assert preview.bounded_cases==1
    assert any("per-value meaning review" in reason for reason in preview.held_reasons)
    assert any("exceeded" in reason for reason in preview.held_reasons)


def test_stable_tag_family_requires_every_explicit_meaning_review(tmp_path):
    repository,service,preview=_stable_migration_fixture(tmp_path)
    assert preview.family.classification=="stable_tag_review"
    assert not preview.ready_for_later_review
    assert not preview.proposed_bindings

    partial=service.audit_service.preview_migration(
        repository.combined(),preview.family,
        reviewed_stable_values=("cat",),
    )
    assert not partial.ready_for_later_review
    assert partial.proposed_bindings==(("cat","cat","cat","canonical"),)

    reviewed=service.audit_service.preview_migration(
        repository.combined(),preview.family,
        reviewed_stable_values=("cat","dog"),
    )
    assert reviewed.ready_for_later_review
    operation_id=service.apply(reviewed)
    record=service.binding_record("animal")
    assert record["operation_id"]==operation_id
    assert record["authority_kind"]=="stable_tag_identity"
    assert record["family_id"]==""
    assert record["reviewed_consumers"]==["Wildcard Rules 1"]
    assert repository.combined()["variables"]["animal"]==["cat","dog"]


def test_legacy_authority_plan_requires_exact_review_and_blocks_used_retirement(
    tmp_path,
):
    repository,_tags,service,family=_authority_fixture(
        tmp_path,consumer=True,
    )
    incomplete=service.plan_authority_decision(
        repository.combined(),family,decision="retain_distinct",
        rationale="too short",reviewed_values=("short",),
    )
    assert not incomplete.ready
    assert any("at least 20" in item for item in incomplete.blockers)
    assert any("every current lexical value" in item for item in incomplete.blockers)

    retired=service.plan_authority_decision(
        repository.combined(),family,decision="retire_unused",
        rationale="This list still has an active wildcard consumer.",
        reviewed_values=("short","tall"),
    )
    assert not retired.ready
    assert any("active consumers" in item for item in retired.blockers)

    defaults=json.loads(repository.defaults.path.read_text(encoding="utf-8"))
    defaults["wildcard_rules"]=[]
    defaults["tag_templates"]=[{
        "id":"height-template","template":"{height} person",
    }]
    repository.defaults.path.write_text(json.dumps(defaults),encoding="utf-8")
    repository.load()
    template_family=service.audit_service.audit(
        repository.combined(),repository.variables_with_origin(),
    ).families[0]
    assert template_family.consumers==("Tag Templates 1",)
    template_preview=service.audit_service.preview_migration(
        repository.combined(),template_family,
    )
    assert template_preview.parity_cases[0].consumer=="Tag Templates 1"
    assert template_preview.parity_cases[0].input_tags==("short person",)
    template_retirement=service.plan_authority_decision(
        repository.combined(),template_family,decision="retire_unused",
        rationale="This template consumer means retirement must remain blocked.",
        reviewed_values=("short","tall"),
    )
    assert not template_retirement.ready
    assert any("active consumers" in item for item in template_retirement.blockers)


def test_retain_distinct_legacy_authority_is_verified_and_idempotent(tmp_path):
    repository,_tags,service,family=_authority_fixture(tmp_path)
    preview=service.plan_authority_decision(
        repository.combined(),family,decision="retain_distinct",
        rationale="These strings describe lexical height wording only.",
        reviewed_values=("short","tall"),
    )
    assert preview.ready
    existing=service._decision_record_for_preview(preview,"older-operation")
    existing["plan_fingerprint"]="older-plan"
    existing["future_record"]={"keep":True}
    payload=json.loads(repository.user.path.read_text(encoding="utf-8"))
    payload[VARIABLE_AUTHORITY_DECISIONS_KEY]={"height":existing}
    repository.user.path.write_text(json.dumps(payload),encoding="utf-8")
    repository.load()

    operation_id=service.apply_authority_decision(preview)

    record=service.authority_decision("height")
    assert record["operation_id"]==operation_id
    assert record["decision"]=="retain_distinct"
    assert record["authority_kind"]=="legacy_lexical_wildcard"
    assert record["retained_type_id"]=="legacy_lexical_wildcard"
    assert record["legacy_values"]==["short","tall"]
    assert record["reviewed_consumers"]==[]
    assert record["future_record"]=={"keep":True}
    assert repository.combined()["variables"]["height"]==["short","tall"]
    saved=repository.user.path.read_bytes()
    assert service.apply_authority_decision(preview)==operation_id
    assert repository.user.path.read_bytes()==saved


def test_retire_unused_legacy_authority_has_exact_undo_and_no_binding(tmp_path):
    repository,_tags,service,family=_authority_fixture(tmp_path)
    preview=service.plan_authority_decision(
        repository.combined(),family,decision="retire_unused",
        rationale="No rule consumes this obsolete height vocabulary.",
        reviewed_values=("short","tall"),
    )
    before=repository.user.path.read_bytes()

    operation_id=service.apply_authority_decision(preview)

    assert repository.combined()["variables"]["height"]==[]
    record=service.authority_decision("height")
    assert record["decision"]=="retire_unused"
    assert record["authority_kind"]=="retired_legacy_wildcard"
    assert record["retained_type_id"]==""
    assert service.binding_record("height") is None
    saved=repository.user.path.read_bytes()
    assert service.apply_authority_decision(preview)==operation_id
    assert repository.user.path.read_bytes()==saved
    assert service.undoable_operation().kind==VARIABLE_AUTHORITY_DECISION_KIND
    assert service.undo_last()==operation_id
    assert json.loads(repository.user.path.read_text(encoding="utf-8"))==json.loads(
        before.decode("utf-8")
    )
    assert service.journal.latest(
        kind=VARIABLE_AUTHORITY_DECISION_UNDO_KIND,statuses=("complete",),
    ) is not None


def test_legacy_authority_decision_rejects_stale_sources_and_rolls_back_faults(
    tmp_path,monkeypatch,
):
    repository,tags,service,family=_authority_fixture(tmp_path/"stale")
    preview=service.plan_authority_decision(
        repository.combined(),family,decision="retain_distinct",
        rationale="These are reviewed lexical-only height descriptions.",
        reviewed_values=("short","tall"),
    )
    tags.tags["short"]=_record("short","short","descriptors")
    tags._owners["short"]=("short",)
    before=repository.user.path.read_bytes()
    with pytest.raises(RuntimeError,match="changed after this decision"):
        service.apply_authority_decision(preview)
    assert repository.user.path.read_bytes()==before

    repository,_tags,service,family=_authority_fixture(tmp_path/"fault")
    preview=service.plan_authority_decision(
        repository.combined(),family,decision="retire_unused",
        rationale="No current consumer needs this obsolete legacy list.",
        reviewed_values=("short","tall"),
    )
    before=repository.user.path.read_bytes()
    monkeypatch.setattr(
        repository.user,"save_verified",
        lambda **_kwargs:(_ for _ in ()).throw(RuntimeError("save fault")),
    )
    with pytest.raises(RuntimeError,match="save fault"):
        service.apply_authority_decision(preview)
    assert repository.user.path.read_bytes()==before
    assert service.journal.operations()[-1].status=="failed"

    repository,_tags,service,family=_authority_fixture(tmp_path/"verify")
    preview=service.plan_authority_decision(
        repository.combined(),family,decision="retain_distinct",
        rationale="These values remain a reviewed lexical-only vocabulary.",
        reviewed_values=("short","tall"),
    )
    before=repository.user.path.read_bytes()
    original=service.authority_decision
    calls=0
    def fail_second_read(name):
        nonlocal calls
        calls+=1
        return None if calls>=2 else original(name)
    monkeypatch.setattr(service,"authority_decision",fail_second_read)
    with pytest.raises(RuntimeError,match="read-back verification"):
        service.apply_authority_decision(preview)
    assert repository.user.path.read_bytes()==before
    assert service.journal.operations()[-1].status=="failed"


def test_legacy_authority_decision_holds_future_schema_and_recovers_interruption(
    tmp_path,
):
    repository,_tags,service,family=_authority_fixture(tmp_path/"schema")
    preview=service.plan_authority_decision(
        repository.combined(),family,decision="retain_distinct",
        rationale="These values remain a separate lexical wildcard vocabulary.",
        reviewed_values=("short","tall"),
    )
    payload=json.loads(repository.user.path.read_text(encoding="utf-8"))
    payload[VARIABLE_AUTHORITY_DECISIONS_KEY]={
        "height":{"schema_version":99,"future":"keep"},
    }
    repository.user.path.write_text(json.dumps(payload),encoding="utf-8")
    repository.load(); before=repository.user.path.read_bytes()
    with pytest.raises(RuntimeError,match="unsupported version"):
        service.apply_authority_decision(preview)
    assert repository.user.path.read_bytes()==before

    repository,_tags,service,family=_authority_fixture(tmp_path/"recovery")
    preview=service.plan_authority_decision(
        repository.combined(),family,decision="retire_unused",
        rationale="No rule uses this reviewed obsolete vocabulary anymore.",
        reviewed_values=("short","tall"),
    )
    before=json.loads(repository.user.path.read_text(encoding="utf-8"))
    operation_id=service.journal.begin(
        VARIABLE_AUTHORITY_DECISION_KIND,expected=1,reason="test interruption",
    )
    after=deepcopy(before)
    after[VARIABLE_AUTHORITY_DECISIONS_KEY]={
        "height":service._decision_record_for_preview(preview,operation_id),
    }
    after["variable_overrides"]={"height":[]}
    service.journal.append_change(
        operation_id,item=str(repository.user.path.resolve()),
        before=before,after=after,metadata={"existed_before":True},
    )
    repository.user.path.write_text(json.dumps(after),encoding="utf-8")
    assert service.recover_interrupted()==(operation_id,)
    assert json.loads(repository.user.path.read_text(encoding="utf-8"))==before


def test_audit_fails_closed_above_tag_bound():
    tags=_Tags((),{})
    tags.tags={str(index):object() for index in range(3)}
    with pytest.raises(ValueError,match="at most 2 current Tags"):
        ReusableValueAuthorityAuditService(
            tags,_Categories(),max_tags=2,
        ).audit({},())


def test_audit_fails_closed_above_value_and_rule_bounds():
    tags=_Tags((_record("blue","blue","colors"),),{"blue":("blue",)})
    with pytest.raises(ValueError,match="at most 1 effective values"):
        ReusableValueAuthorityAuditService(
            tags,_Categories(),max_values=1,
        ).audit({},(("User","custom",("one","two")),))
    with pytest.raises(ValueError,match="at most 1 effective rules"):
        ReusableValueAuthorityAuditService(
            tags,_Categories(),max_rules=1,
        ).audit(
            {"merge_rules":[{},{}]},
            (("User","custom",("blue",)),),
        )


def test_binding_migration_persists_companion_only_and_is_idempotent(tmp_path):
    repository,_tags,service,preview=_migration_fixture(tmp_path)
    before_projection=AutomationRuleRepository(
        repository.defaults.path,repository.user.path,
    ).combined()

    operation_id=service.apply(preview)

    payload=json.loads(repository.user.path.read_text(encoding="utf-8"))
    record=payload[VARIABLE_IDENTITY_BINDINGS_KEY]["color"]
    assert record["schema_version"]==1
    assert record["family_id"]=="modifier_color"
    assert record["legacy_values"]==["blue","red"]
    assert [item["tag_id"] for item in record["bindings"]]==["blue","red"]
    assert record["plan_fingerprint"]==preview.plan_fingerprint
    assert record["operation_id"]==operation_id
    assert payload["future_owner"]=={"keep":True}
    assert repository.combined()["variables"]["color"]==["blue","red"]
    assert repository.combined()["wildcard_rules"]==(
        before_projection["wildcard_rules"]
    )
    assert service.journal.latest(
        kind=VARIABLE_IDENTITY_MIGRATION_KIND,statuses=("complete",),
    ).id==operation_id
    saved=repository.user.path.read_bytes()
    assert service.apply(preview)==operation_id
    assert repository.user.path.read_bytes()==saved


def test_binding_migration_rejects_stale_rules_and_tag_authority(tmp_path):
    repository,tags,service,preview=_migration_fixture(tmp_path)
    before=repository.user.path.read_bytes()
    repository.set_variable("color",("green",))
    changed=repository.user.path.read_bytes()
    with pytest.raises(RuntimeError,match="changed after this review"):
        service.apply(preview)
    assert repository.user.path.read_bytes()==changed
    assert VARIABLE_IDENTITY_BINDINGS_KEY not in json.loads(
        repository.user.path.read_text(encoding="utf-8")
    )

    repository,tags,service,preview=_migration_fixture(tmp_path/"authority")
    before=repository.user.path.read_bytes()
    tags._owners["blue"]=()
    with pytest.raises(RuntimeError,match="authority changed"):
        service.apply(preview)
    assert repository.user.path.read_bytes()==before

    repository,_tags,service,preview=_migration_fixture(tmp_path/"rules")
    defaults=json.loads(repository.defaults.path.read_text(encoding="utf-8"))
    defaults["wildcard_rules"][0]["future_note"]="changed after review"
    repository.defaults.path.write_text(json.dumps(defaults),encoding="utf-8")
    before=repository.user.path.read_bytes()
    with pytest.raises(RuntimeError,match="Rules, reusable values"):
        service.apply(preview)
    assert repository.user.path.read_bytes()==before


def test_binding_migration_save_and_post_verify_failures_restore_exact_bytes(
    tmp_path,monkeypatch,
):
    repository,_tags,service,preview=_migration_fixture(tmp_path/"save")
    before=repository.user.path.read_bytes()
    monkeypatch.setattr(
        repository.user,"save_verified",
        lambda **_kwargs:(_ for _ in ()).throw(RuntimeError("save fault")),
    )
    with pytest.raises(RuntimeError,match="save fault"):
        service.apply(preview)
    assert repository.user.path.read_bytes()==before
    assert service.journal.operations()[-1].status=="failed"

    repository,_tags,service,preview=_migration_fixture(tmp_path/"verify")
    before=repository.user.path.read_bytes()
    original=service.binding_record
    calls=0
    def fail_second_read(name):
        nonlocal calls
        calls+=1
        return None if calls>=2 else original(name)
    monkeypatch.setattr(service,"binding_record",fail_second_read)
    with pytest.raises(RuntimeError,match="read-back verification"):
        service.apply(preview)
    assert repository.user.path.read_bytes()==before
    assert service.journal.operations()[-1].status=="failed"


def test_binding_migration_holds_unsupported_companion_schema(tmp_path):
    repository,_tags,service,preview=_migration_fixture(tmp_path)
    payload=json.loads(repository.user.path.read_text(encoding="utf-8"))
    payload[VARIABLE_IDENTITY_BINDINGS_KEY]={
        "color":{"schema_version":99,"future":"keep"},
    }
    repository.user.path.write_text(json.dumps(payload),encoding="utf-8")
    repository.load(); before=repository.user.path.read_bytes()

    with pytest.raises(RuntimeError,match="unsupported version"):
        service.apply(preview)

    assert repository.user.path.read_bytes()==before
    assert not service.journal.operations()


def test_binding_migration_preserves_future_companion_fields(tmp_path):
    repository,_tags,service,preview=_migration_fixture(tmp_path)
    existing=service._record_for_preview(preview,"op_old")
    existing["plan_fingerprint"]="older-plan"
    existing["future_record"]={"keep":True}
    existing["bindings"][0]["future_binding"]="keep"
    payload=json.loads(repository.user.path.read_text(encoding="utf-8"))
    payload[VARIABLE_IDENTITY_BINDINGS_KEY]={"color":existing}
    repository.user.path.write_text(json.dumps(payload),encoding="utf-8")
    repository.load()

    service.apply(preview)

    saved=service.binding_record("color")
    assert saved["future_record"]=={"keep":True}
    assert saved["bindings"][0]["future_binding"]=="keep"
    assert saved["plan_fingerprint"]==preview.plan_fingerprint
    saved_bytes=repository.user.path.read_bytes()
    assert service.apply(preview)==saved["operation_id"]
    assert repository.user.path.read_bytes()==saved_bytes


def test_binding_migration_recovers_interruption_and_undo_refuses_newer_edit(
    tmp_path,
):
    repository,_tags,service,preview=_migration_fixture(tmp_path)
    before=json.loads(repository.user.path.read_text(encoding="utf-8"))
    operation_id=service.journal.begin(
        VARIABLE_IDENTITY_MIGRATION_KIND,expected=1,reason="test interruption",
    )
    after=deepcopy(before)
    after[VARIABLE_IDENTITY_BINDINGS_KEY]={
        "color":service._record_for_preview(preview,operation_id),
    }
    service.journal.append_change(
        operation_id,item=str(repository.user.path.resolve()),
        before=before,after=after,metadata={"existed_before":True},
    )
    repository.user.path.write_text(json.dumps(after),encoding="utf-8")

    assert service.recover_interrupted()==(operation_id,)
    assert json.loads(repository.user.path.read_text(encoding="utf-8"))==before
    assert service.journal.operations()[-1].status=="failed"

    repository.load()
    completed=service.apply(preview)
    migrated=repository.user.path.read_bytes()
    assert service.undo_last()==completed
    assert json.loads(repository.user.path.read_text(encoding="utf-8"))==before

    repository.load(); service.apply(preview)
    payload=json.loads(repository.user.path.read_text(encoding="utf-8"))
    payload["future_owner"]["newer"]=True
    repository.user.path.write_text(json.dumps(payload),encoding="utf-8")
    with pytest.raises(RuntimeError,match="Rules changed after"):
        service.undo_last()
    assert json.loads(repository.user.path.read_text(encoding="utf-8"))[
        "future_owner"
    ]["newer"] is True


def test_binding_migration_recovery_accepts_before_and_refuses_third_state(
    tmp_path,
):
    repository,_tags,service,preview=_migration_fixture(tmp_path/"before")
    before=json.loads(repository.user.path.read_text(encoding="utf-8"))
    operation_id=service.journal.begin(
        VARIABLE_IDENTITY_MIGRATION_KIND,expected=1,reason="before-state crash",
    )
    after=deepcopy(before)
    after[VARIABLE_IDENTITY_BINDINGS_KEY]={
        "color":service._record_for_preview(preview,operation_id),
    }
    service.journal.append_change(
        operation_id,item=str(repository.user.path.resolve()),
        before=before,after=after,metadata={"existed_before":True},
    )
    assert service.recover_interrupted()==(operation_id,)
    assert json.loads(repository.user.path.read_text(encoding="utf-8"))==before

    repository,_tags,service,preview=_migration_fixture(tmp_path/"third")
    before=json.loads(repository.user.path.read_text(encoding="utf-8"))
    operation_id=service.journal.begin(
        VARIABLE_IDENTITY_MIGRATION_KIND,expected=1,reason="third-state crash",
    )
    after=deepcopy(before)
    after[VARIABLE_IDENTITY_BINDINGS_KEY]={
        "color":service._record_for_preview(preview,operation_id),
    }
    service.journal.append_change(
        operation_id,item=str(repository.user.path.resolve()),
        before=before,after=after,metadata={"existed_before":True},
    )
    third=deepcopy(after); third["future_owner"]["newer"]=True
    repository.user.path.write_text(json.dumps(third),encoding="utf-8")
    with pytest.raises(RuntimeError,match="Recovery refused"):
        service.recover_interrupted()
    assert json.loads(repository.user.path.read_text(encoding="utf-8"))==third
    assert service.journal.operations()[-1].status=="applying"
