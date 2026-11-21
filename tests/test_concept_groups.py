from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import json

import pytest

from core.concept_groups import ConceptGroupStore, ConceptGroupError, capture_members, resolve_members, group_fingerprint
from core.federated_dataset import LibraryImageIdentity


def member(name="one.png",hash="a"*64):
    return {"library_id":"synthetic-library","relative_path":name,"image_sha256":hash}


def create(store,name="Mira"):
    return store.create(name,"Character study",expected_revision=store.snapshot()[1])


def test_groups_overlap_and_edits_do_not_mutate_frozen_membership(tmp_path):
    store=ConceptGroupStore(tmp_path/"concepts.json")
    a=create(store,"Mira — 青"); b=create(store,"Watercolor")
    a=store.add_members(a["id"],[member(),member()],expected_revision=store.snapshot()[1])
    frozen=deepcopy(a); fingerprint=group_fingerprint(frozen)
    b=store.add_members(b["id"],[member()],expected_revision=store.snapshot()[1])
    assert len(a["members"])==1 and b["members"]==a["members"]
    store.remove_members(a["id"],[member()],expected_revision=store.snapshot()[1])
    payload,revision=ConceptGroupStore(store.path).snapshot()
    assert not payload["groups"][a["id"]]["members"]
    assert len(payload["groups"][b["id"]]["members"])==1
    assert frozen==a and group_fingerprint(frozen)==fingerprint
    assert list((tmp_path/"concept-group-recovery").glob("*/before.json"))
    store.edit(a["id"],"Mira v2","New goal note",expected_revision=revision)
    assert frozen["name"]=="Mira — 青"


def test_stale_duplicate_and_changed_image_writes_preserve_current_bytes(tmp_path):
    store=ConceptGroupStore(tmp_path/"concepts.json"); old=store.snapshot()[1]
    group=create(store); raw=store.path.read_bytes()
    with pytest.raises(ConceptGroupError,match="changed"):
        store.create("Second",expected_revision=old)
    with pytest.raises(ConceptGroupError,match="already exists"):
        create(store,"mira")
    assert store.path.read_bytes()==raw

    store.add_members(group["id"],[member()],expected_revision=store.snapshot()[1]); raw=store.path.read_bytes()
    with pytest.raises(ConceptGroupError,match="member image changed"):
        store.add_members(group["id"],[member(hash="b"*64)],expected_revision=store.snapshot()[1])
    assert store.path.read_bytes()==raw


def test_removed_members_are_ignored_only_here_and_explicit_restore_is_durable(tmp_path):
    store=ConceptGroupStore(tmp_path/"collections.json")
    first=create(store,"First"); second=create(store,"Second")
    image=member(); image["future_detail"]={"preserve":True}
    first=store.add_members(first["id"],[image],expected_revision=store.snapshot()[1])
    store.add_members(second["id"],[image],expected_revision=store.snapshot()[1])
    before_remove=store.path.read_bytes()
    removed=store.remove_members(first["id"],[image],expected_revision=store.snapshot()[1])
    assert removed["members"]==[] and removed["ignored_members"]==[image]
    payload,revision=ConceptGroupStore(store.path).snapshot()
    assert payload["schema_version"]==2
    assert payload["groups"][second["id"]]["members"]==[image]
    assert any(path.read_bytes()==before_remove for path in (tmp_path/"concept-group-recovery").glob("*/before.json"))
    restored=store.restore_members(first["id"],[image],expected_revision=revision)
    assert restored["ignored_members"]==[] and restored["members"]==[image]
    store.add_members(first["id"],[member()],expected_revision=store.snapshot()[1])
    assert store.snapshot()[0]["groups"][first["id"]]["members"][0]["future_detail"]=={"preserve":True}


def test_restore_refuses_replacement_but_explicit_add_can_review_new_bytes(tmp_path):
    store=ConceptGroupStore(tmp_path/"collections.json"); group=create(store)
    group=store.add_members(group["id"],[member()],expected_revision=store.snapshot()[1])
    store.remove_members(group["id"],group["members"],expected_revision=store.snapshot()[1])
    before=store.path.read_bytes(); replacement=member(hash="b"*64)
    with pytest.raises(ConceptGroupError,match="ignored image changed"):
        store.restore_members(group["id"],[replacement],expected_revision=store.snapshot()[1])
    assert store.path.read_bytes()==before
    group=store.add_members(group["id"],[replacement],expected_revision=store.snapshot()[1])
    assert group["members"]==[replacement] and not group["ignored_members"]


@pytest.mark.parametrize("after_write",[False,True])
def test_ignore_schema_upgrade_recovers_exact_old_or_new_membership(tmp_path,monkeypatch,after_write):
    store=ConceptGroupStore(tmp_path/"collections.json"); group=create(store)
    group=store.add_members(group["id"],[member()],expected_revision=store.snapshot()[1])
    before=store.path.read_bytes(); revision=store.snapshot()[1]
    real=store._write_bytes
    def fail(path,raw):
        if path==store.path:
            if after_write: real(path,raw)
            raise OSError("synthetic ignore interruption")
        real(path,raw)
    monkeypatch.setattr(store,"_write_bytes",fail)
    with pytest.raises(OSError):
        store.remove_members(group["id"],group["members"],expected_revision=revision)
    monkeypatch.setattr(store,"_write_bytes",real)
    assert store.recover()==("committed" if after_write else "unchanged")
    payload,_=store.snapshot(); saved=payload["groups"][group["id"]]
    if after_write:
        assert not saved["members"] and saved["ignored_members"]==[member()]
    else:
        assert store.path.read_bytes()==before and payload["schema_version"]==1


@pytest.mark.parametrize("relative",["../escape.png","/absolute.png","C:/absolute.png","dir\\a.png","a/./b.png","a//b.png"])
def test_unsafe_member_identity_never_written(tmp_path,relative):
    store=ConceptGroupStore(tmp_path/"concepts.json"); group=create(store); before=store.path.read_bytes()
    with pytest.raises(ConceptGroupError,match="relative"):
        store.add_members(group["id"],[member(relative)],expected_revision=store.snapshot()[1])
    assert store.path.read_bytes()==before


def test_unknown_fields_preserved_and_future_schema_refused(tmp_path):
    store=ConceptGroupStore(tmp_path/"concepts.json"); group=create(store)
    data,_=store.snapshot(); data["future"]={"opaque":True}; data["groups"][group["id"]]["future"]=[1,2]
    store.path.write_text(json.dumps(data),encoding="utf-8")
    store.edit(group["id"],"Updated","",expected_revision=store.snapshot()[1])
    assert store.snapshot()[0]["groups"][group["id"]]["future"]==[1,2]
    assert store.snapshot()[0]["future"]=={"opaque":True}
    data=store.snapshot()[0]; data["schema_version"]=3; store.path.write_text(json.dumps(data),encoding="utf-8"); raw=store.path.read_bytes()
    with pytest.raises(ConceptGroupError,match="unsupported"):
        store.snapshot()
    assert store.path.read_bytes()==raw


@pytest.mark.parametrize("after_write",[False,True])
def test_interrupted_save_recovers_exact_before_or_after(tmp_path,monkeypatch,after_write):
    store=ConceptGroupStore(tmp_path/"concepts.json"); create(store); revision=store.snapshot()[1]
    real=store._write_bytes
    def fault(path,raw):
        if path==store.path:
            if after_write: real(path,raw)
            raise OSError("synthetic publication failure")
        real(path,raw)
    monkeypatch.setattr(store,"_write_bytes",fault)
    with pytest.raises(OSError): store.create("Second",expected_revision=revision)
    with pytest.raises(ConceptGroupError,match="interrupted"): store.snapshot()
    monkeypatch.setattr(store,"_write_bytes",real)
    assert store.recover()==("committed" if after_write else "unchanged")
    assert len(store.snapshot()[0]["groups"])==(2 if after_write else 1)


def test_recovery_never_overwrites_third_state(tmp_path,monkeypatch):
    store=ConceptGroupStore(tmp_path/"concepts.json"); create(store)
    monkeypatch.setattr(store,"_recover_locked",lambda:(_ for _ in ()).throw(OSError("lost reply")))
    with pytest.raises(OSError): create(store,"Second")
    third=b'{"different":true}'; store.path.write_bytes(third)
    recovered=ConceptGroupStore(store.path)
    with pytest.raises(ConceptGroupError,match="both recovery states"): recovered.recover()
    assert store.path.read_bytes()==third and store.pending.exists()


def test_process_lock_refuses_concurrent_writer(tmp_path):
    store=ConceptGroupStore(tmp_path/"concepts.json")
    with store._writer():
        with pytest.raises(ConceptGroupError,match="active"):
            create(ConceptGroupStore(store.path))


def dataset(root):
    def identity(path):
        try: return LibraryImageIdentity("synthetic-library",Path(path).relative_to(root).as_posix())
        except ValueError: return None
    def resolve(value):
        if value.library_id!="synthetic-library": raise KeyError("Library is unavailable")
        return root/value.relative_path
    return SimpleNamespace(identity_for_path=identity,path_for_identity=resolve)


def rule_fixture(root):
    from unittest.mock import Mock
    scope=dataset(root)
    paths=tuple(root/name for name in ("manual.png","auto.png","other.png"))
    for path in paths: path.write_bytes(path.name.encode())
    rows={path:SimpleNamespace(tags=["blue"],tag_sources={"blue":["Confirmed Image Knowledge"]},
                              plain_language=[],sidecar_exists=True,error="") for path in paths[1:]}
    rows[paths[0]]=SimpleNamespace(tags=[],tag_sources={},plain_language=[],sidecar_exists=True,error="")
    scope.images=paths
    scope.index=SimpleNamespace(_records_revision=0,records_by_path=Mock(side_effect=lambda:dict(rows)),
                                evidence_snapshot_token=lambda:("test",scope.index._records_revision))
    scope.profile=lambda value:SimpleNamespace(stable_id=value) if value=="synthetic-library" else None
    scope.library_availability=lambda value:"current"
    scope.availability_for_path=lambda path:"current"
    scope.storage_availability=lambda path:SimpleNamespace(readable=True)
    rules={"schema_version":1,"library_ids":["synthetic-library"],"match_mode":"all",
           "include_tags":["blue"],"exclude_tags":[],"include_words":[],"exclude_words":[]}
    return scope,paths,rows,rules


def test_rules_ignore_restart_restore_and_manual_membership(tmp_path):
    from core.concept_groups import prepare_rule_update
    scope,paths,rows,rules=rule_fixture(tmp_path)
    store=ConceptGroupStore(tmp_path/"collections.json"); group=create(store)
    group=store.add_members(group["id"],capture_members(paths[:1],scope),expected_revision=store.snapshot()[1])
    def refresh(group,rules=rules):
        preview=prepare_rule_update(group,rules,scope)
        return store.apply_rule_update(preview,scope,expected_revision=store.snapshot()[1])
    group=refresh(group)
    assert len(group["members"])==3
    ignored=next(row for row in group["members"] if row["relative_path"]=="auto.png")
    frozen=deepcopy(group)
    group=store.remove_members(group["id"],[ignored],expected_revision=store.snapshot()[1])
    store=ConceptGroupStore(store.path)
    group=refresh(store.snapshot()[0]["groups"][group["id"]])
    assert [row["relative_path"] for row in group["members"]]==["manual.png","other.png"]
    assert group["ignored_members"]==[ignored]
    group=store.restore_members(group["id"],capture_members([paths[1]],scope),expected_revision=store.snapshot()[1])
    group=refresh(group,{**rules,"include_tags":["green"]})
    assert {row["relative_path"] for row in group["members"]}=={"manual.png","auto.png"}
    assert not group["ignored_members"] and all(row.get("membership_source","manual")=="manual" for row in group["members"])
    assert len(frozen["members"])==3


def test_rule_publication_rejects_stale_evidence_group_replacements_and_incomplete_cache(tmp_path):
    from core.concept_groups import prepare_rule_update
    scope,paths,rows,rules=rule_fixture(tmp_path)
    store=ConceptGroupStore(tmp_path/"collections.json"); group=create(store)
    prepared=prepare_rule_update(group,rules,scope); before=store.path.read_bytes()
    scope.index._records_revision+=1
    with pytest.raises(ConceptGroupError,match="evidence changed"):
        store.apply_rule_update(prepared,scope,expected_revision=store.snapshot()[1])
    assert store.path.read_bytes()==before
    prepared=prepare_rule_update(group,rules,scope)
    group=store.edit(group["id"],"Changed","",expected_revision=store.snapshot()[1]); before=store.path.read_bytes()
    with pytest.raises(ConceptGroupError,match="changed after the preview"):
        store.apply_rule_update(prepared,scope,expected_revision=store.snapshot()[1])
    assert store.path.read_bytes()==before
    group=store.apply_rule_update(prepare_rule_update(group,rules,scope),scope,expected_revision=store.snapshot()[1])
    paths[1].write_bytes(b"replacement"); before=store.path.read_bytes()
    with pytest.raises(ConceptGroupError,match="automatic member image changed"):
        store.apply_rule_update(prepare_rule_update(group,rules,scope),scope,expected_revision=store.snapshot()[1])
    assert store.path.read_bytes()==before
    rows[paths[1]].sidecar_exists=False; scope.index._records_revision+=1
    with pytest.raises(ConceptGroupError,match="existing membership was kept"):
        prepare_rule_update(group,rules,scope)
    assert store.path.read_bytes()==before
    with pytest.raises(InterruptedError):
        prepare_rule_update(group,rules,scope,should_cancel=lambda:True)
    assert store.path.read_bytes()==before


@pytest.mark.parametrize("mutate",["rules","members"])
def test_mutated_prepared_rules_or_capture_cannot_be_published(tmp_path,mutate):
    from core.concept_groups import prepare_rule_update
    scope,paths,rows,rules=rule_fixture(tmp_path)
    store=ConceptGroupStore(tmp_path/"collections.json"); group=create(store)
    prepared=prepare_rule_update(group,rules,scope); before=store.path.read_bytes()
    if mutate=="rules": prepared.preview.rules["include_tags"]=["different"]
    else: prepared.members[0]["image_sha256"]="f"*64
    with pytest.raises(ConceptGroupError,match="preview changed after image checks"):
        store.apply_rule_update(prepared,scope,expected_revision=store.snapshot()[1])
    assert store.path.read_bytes()==before


@pytest.mark.parametrize("after_write",[False,True])
def test_rule_schema_upgrade_recovers_exact_before_or_after(tmp_path,monkeypatch,after_write):
    from core.concept_groups import prepare_rule_update
    scope,paths,rows,rules=rule_fixture(tmp_path)
    store=ConceptGroupStore(tmp_path/"collections.json"); group=create(store)
    prepared=prepare_rule_update(group,rules,scope); before=store.path.read_bytes()
    revision=store.snapshot()[1]; real=store._write_bytes
    def fail(path,raw):
        if path==store.path:
            if after_write: real(path,raw)
            raise OSError("synthetic rule publication interruption")
        real(path,raw)
    monkeypatch.setattr(store,"_write_bytes",fail)
    with pytest.raises(OSError): store.apply_rule_update(prepared,scope,expected_revision=revision)
    monkeypatch.setattr(store,"_write_bytes",real)
    assert store.recover()==("committed" if after_write else "unchanged")
    saved,revision=store.snapshot()
    if after_write:
        assert saved["schema_version"]==2 and len(saved["groups"][group["id"]]["members"])==2
        saved_group=saved["groups"][group["id"]]
        raw=store.path.read_bytes()
        receipts=len(list((tmp_path/"concept-group-recovery").iterdir()))
        store.apply_rule_update(prepare_rule_update(saved_group,rules,scope),scope,expected_revision=revision)
        assert store.path.read_bytes()==raw
        assert len(list((tmp_path/"concept-group-recovery").iterdir()))==receipts
    else:
        assert store.path.read_bytes()==before and saved["schema_version"]==1


def test_capture_and_resolution_are_exact_nonwriting_and_cancellable(tmp_path):
    first=tmp_path/"first.png"; first.write_bytes(b"synthetic image one")
    second=tmp_path/"second.png"; second.write_bytes(b"synthetic image two")
    scope=dataset(tmp_path)
    rows=capture_members([first,second,first],scope)
    group={"members":rows}
    result=resolve_members(group,scope)
    assert result["paths"]==(first,second) and not result["issues"]
    assert first.read_bytes()==b"synthetic image one"
    second.write_bytes(b"replacement")
    result=resolve_members(group,scope)
    assert len(result["issues"])==1 and "changed" in result["issues"][0]
    first.unlink()
    assert len(resolve_members(group,scope)["issues"])==2
    with pytest.raises(ConceptGroupError,match="cancelled"):
        capture_members([second],scope,should_cancel=lambda:True)


def test_real_training_plan_keeps_concept_snapshot_after_membership_edits(tmp_path):
    from PIL import Image
    from core.image_record import ImageRecord
    from core.training_candidate_selection import TrainingCandidateSelectionService,TrainingGoal
    from core.concept_groups import verify_plan_membership
    root=tmp_path/"library"; root.mkdir()
    image=root/"one.png"; Image.new("RGB",(1024,1024),"blue").save(image)
    record=ImageRecord(image); record.annotation.sdxl_tags=["blue"]; record.modified=True; record.save_sidecar()
    original=(image.read_bytes(),record.sidecar_path.read_bytes())
    scope=dataset(root); store=ConceptGroupStore(tmp_path/"concepts.json")
    group=create(store); group=store.add_members(group["id"],capture_members([image],scope),expected_revision=store.snapshot()[1])
    resolution=resolve_members(group,scope)
    plan=TrainingCandidateSelectionService().plan(resolution["paths"],TrainingGoal("Teach blue"),
        identities=resolution["identities"],source_label=f"Concept {group['id']} snapshot {group_fingerprint(group)}")
    verify_plan_membership(group,plan)
    manifest=deepcopy(plan.to_manifest_dict())
    store.remove_members(group["id"],group["members"],expected_revision=store.snapshot()[1])
    assert plan.to_manifest_dict()==manifest and len(plan.candidates)==1
    assert (image.read_bytes(),record.sidecar_path.read_bytes())==original
    replacement=deepcopy(group); replacement["members"][0]["image_sha256"]="f"*64
    with pytest.raises(ConceptGroupError,match="bytes changed"):
        verify_plan_membership(replacement,plan)
