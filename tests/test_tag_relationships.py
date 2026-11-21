from __future__ import annotations

import pytest

from core import TagDatabase


def _tags(tmp_path):
    tags=TagDatabase(tmp_path/"tags.json")
    records={name:tags.add_known_tag(name,category="appearance") for name in ("tail","blue tail","animal tail","red tail")}
    tags.save()
    return tags,records


def test_tag_relationships_require_existing_non_self_stable_ids(tmp_path):
    tags,records=_tags(tmp_path); specific=records["blue tail"]
    parent,implies,conflicts=tags.validate_tag_relationships(
        specific.id,parent_id=records["tail"].id,
        implies=(records["animal tail"].id,),conflicts=(records["red tail"].id,),
    )
    assert parent==records["tail"].id
    assert implies==[records["animal tail"].id]
    assert conflicts==[records["red tail"].id]
    with pytest.raises(ValueError,match="no longer available"):
        tags.validate_tag_relationships(specific.id,parent_id="typed free text")
    with pytest.raises(ValueError,match="cannot link itself"):
        tags.validate_tag_relationships(specific.id,parent_id=specific.id)
    with pytest.raises(ValueError,match="already included under Also Means"):
        tags.validate_tag_relationships(specific.id,parent_id=records["tail"].id,implies=(records["tail"].id,))


def test_tag_relationships_reject_transitive_base_and_implication_cycles(tmp_path):
    tags,records=_tags(tmp_path)
    records["tail"].parent_id=records["animal tail"].id
    records["animal tail"].implies=[records["blue tail"].id]
    with pytest.raises(ValueError,match="cycle"):
        tags.validate_tag_relationships(records["blue tail"].id,parent_id=records["tail"].id)


def test_verified_tag_save_rejects_stale_file_and_rolls_back_failed_readback(monkeypatch,tmp_path):
    tags,records=_tags(tmp_path)
    records["blue tail"].parent_id=records["tail"].id

    external=TagDatabase(tags.path); external.tags[records["red tail"].id].notes="external edit"; external.save(); external_bytes=tags.path.read_bytes()
    with pytest.raises(RuntimeError,match="changed after this SDXL Tag was opened"):
        tags.save_verified()
    assert tags.path.read_bytes()==external_bytes

    tags.load(); tags.tags[records["blue tail"].id].parent_id=records["tail"].id; before_retry=tags.path.read_bytes(); normal_save=tags.save
    def corrupt_after_save():
        normal_save(); tags.path.write_text('{"schema_version":4,"tags":[],"merge_rules":[]}\n',encoding="utf-8")
    monkeypatch.setattr(tags,"save",corrupt_after_save)
    with pytest.raises(RuntimeError,match="read-back verification"):
        tags.save_verified()
    assert tags.path.read_bytes()==before_retry

    monkeypatch.setattr(tags,"save",normal_save); tags.load(); tags.tags[records["blue tail"].id].notes="manifest failure"; before_manifest=tags.path.read_bytes(); normal_atomic=tags._atomic_json
    def fail_complete_manifest(path,payload):
        if payload.get("status")=="complete":raise OSError("synthetic manifest failure")
        normal_atomic(path,payload)
    monkeypatch.setattr(tags,"_atomic_json",fail_complete_manifest)
    with pytest.raises(OSError,match="synthetic manifest failure"):
        tags.save_verified()
    assert tags.path.read_bytes()==before_manifest
    manifests=list((tmp_path/"backups"/"tag-autosave").glob("*/recovery.json"))
    assert manifests and '"status": "restored"' in manifests[-1].read_text(encoding="utf-8")
