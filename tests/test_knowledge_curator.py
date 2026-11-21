from __future__ import annotations

import json
from pathlib import Path

import pytest

import core.knowledge_curator as curator_module
from core.discovery_registry import DiscoveryRegistry
from core.knowledge_curator import (
    KnowledgeCurationStaleError,KnowledgeCurator,
)
from core.tag_database import TagDatabase


def test_subject_semantics_no_longer_create_inline_conflict_relationships(tmp_path):
    tags = TagDatabase(tmp_path / "tags.json")
    one = tags.add_known_tag("1girl", category="uncategorized")
    two = tags.add_known_tag("2girls", category="uncategorized")
    solo = tags.add_known_tag("solo", category="uncategorized")

    report = KnowledgeCurator(tags).apply(backup=False)

    assert one.properties == {"subject_kind": "female", "count": "1"}
    assert two.properties == {"subject_kind": "female", "count": "2"}
    assert solo.properties == {"subject_kind": "all", "count": "1"}
    assert not one.conflicts and not two.conflicts and not solo.conflicts
    assert not report.relations_added
    assert not report.relation_change_ids


def _reviewed_fixture(tmp_path):
    tag_path=tmp_path/"tags.json"
    discovery_path=tmp_path/"discovered.json"
    guard_path=tmp_path/"reviewed.json"
    guard_path.write_text('{"reviewed": true}\n',encoding="utf-8")
    tags=TagDatabase(tag_path)
    record=tags.add_known_tag("hat",category="uncategorized")
    tags.save()
    discovery=DiscoveryRegistry(discovery_path)
    discovery.observe("hat")
    discovery.observe("unreviewed name")
    discovery.save()
    curator=KnowledgeCurator(tags,guard_paths=(guard_path,))
    preview=curator.preview(discovery_registry=discovery)
    return record,tag_path,discovery_path,guard_path,preview


def test_reviewed_apply_is_stale_guarded_verified_and_recoverable(tmp_path):
    record,tag_path,discovery_path,guard_path,preview=_reviewed_fixture(tmp_path)

    result=KnowledgeCurator(
        TagDatabase(tag_path),guard_paths=(guard_path,),
    ).apply_reviewed(
        preview,discovery_registry=DiscoveryRegistry(discovery_path),
        selected_tag_ids={record.id},selected_discovery_names={"hat"},
    )

    saved=TagDatabase(tag_path)
    assert saved.tags[record.id].category=="clothing_accessories"
    assert "hat" not in DiscoveryRegistry(discovery_path).items
    assert "unreviewed name" in DiscoveryRegistry(discovery_path).items
    assert result.backup and result.backup.is_dir()
    manifest=json.loads((result.backup/"recovery.json").read_text(encoding="utf-8"))
    assert manifest["status"]=="complete"
    assert len(manifest["files"])==2


def test_reviewed_apply_rejects_changes_not_presented_for_review(tmp_path):
    _record,tag_path,discovery_path,guard_path,preview=_reviewed_fixture(tmp_path)

    with pytest.raises(ValueError,match="reviewed safe-fix report"):
        KnowledgeCurator(
            TagDatabase(tag_path),guard_paths=(guard_path,),
        ).apply_reviewed(
            preview,discovery_registry=DiscoveryRegistry(discovery_path),
            selected_tag_ids={"not_in_the_report"},
        )

    assert not (tag_path.parent/"backups"/"system-knowledge-curation").exists()


@pytest.mark.parametrize("changed_source",("tags","discovery","guard"))
def test_reviewed_apply_rejects_every_changed_preview_authority(
    tmp_path,changed_source,
):
    record,tag_path,discovery_path,guard_path,preview=_reviewed_fixture(tmp_path)
    before_tags=tag_path.read_bytes()
    before_discovery=discovery_path.read_bytes()
    target={
        "tags":tag_path,"discovery":discovery_path,"guard":guard_path,
    }[changed_source]
    target.write_bytes(target.read_bytes()+b" \n")

    with pytest.raises(KnowledgeCurationStaleError,match="Scan and review"):
        KnowledgeCurator(
            TagDatabase(tag_path),guard_paths=(guard_path,),
        ).apply_reviewed(
            preview,discovery_registry=DiscoveryRegistry(discovery_path),
            selected_tag_ids={record.id},selected_discovery_names={"hat"},
        )

    if changed_source!="tags":
        assert tag_path.read_bytes()==before_tags
    if changed_source!="discovery":
        assert discovery_path.read_bytes()==before_discovery
    assert not (tag_path.parent/"backups"/"system-knowledge-curation").exists()


def test_reviewed_apply_restores_tag_write_when_discovery_write_fails(
    monkeypatch,tmp_path,
):
    record,tag_path,discovery_path,guard_path,preview=_reviewed_fixture(tmp_path)
    before_tags=tag_path.read_bytes()
    before_discovery=discovery_path.read_bytes()
    real_atomic_json=curator_module._atomic_json

    def fail_discovery(path,payload):
        if Path(path)==discovery_path and "discovered_tags" in payload:
            raise OSError("synthetic discovery write failure")
        return real_atomic_json(path,payload)

    monkeypatch.setattr(curator_module,"_atomic_json",fail_discovery)

    with pytest.raises(RuntimeError,match="original files were restored"):
        KnowledgeCurator(
            TagDatabase(tag_path),guard_paths=(guard_path,),
        ).apply_reviewed(
            preview,discovery_registry=DiscoveryRegistry(discovery_path),
            selected_tag_ids={record.id},selected_discovery_names={"hat"},
        )

    assert tag_path.read_bytes()==before_tags
    assert discovery_path.read_bytes()==before_discovery
    manifests=list((
        tag_path.parent/"backups"/"system-knowledge-curation"
    ).glob("*/recovery.json"))
    assert len(manifests)==1
    assert json.loads(manifests[0].read_text(encoding="utf-8"))["status"]=="restored"


def test_reviewed_apply_restores_both_stores_when_completion_record_fails(
    monkeypatch,tmp_path,
):
    record,tag_path,discovery_path,guard_path,preview=_reviewed_fixture(tmp_path)
    before_tags=tag_path.read_bytes()
    before_discovery=discovery_path.read_bytes()
    real_atomic_json=curator_module._atomic_json
    failed=False

    def fail_completion_once(path,payload):
        nonlocal failed
        if (
            Path(path).name=="recovery.json"
            and payload.get("status")=="complete"
            and not failed
        ):
            failed=True
            raise OSError("synthetic completion-record failure")
        return real_atomic_json(path,payload)

    monkeypatch.setattr(curator_module,"_atomic_json",fail_completion_once)

    with pytest.raises(RuntimeError,match="original files were restored"):
        KnowledgeCurator(
            TagDatabase(tag_path),guard_paths=(guard_path,),
        ).apply_reviewed(
            preview,discovery_registry=DiscoveryRegistry(discovery_path),
            selected_tag_ids={record.id},selected_discovery_names={"hat"},
        )

    assert tag_path.read_bytes()==before_tags
    assert discovery_path.read_bytes()==before_discovery
    manifests=list((
        tag_path.parent/"backups"/"system-knowledge-curation"
    ).glob("*/recovery.json"))
    assert len(manifests)==1
    assert json.loads(manifests[0].read_text(encoding="utf-8"))["status"]=="restored"


def test_preview_rejects_authority_change_during_scan(monkeypatch,tmp_path):
    _record,tag_path,discovery_path,guard_path,_preview=_reviewed_fixture(tmp_path)
    original_apply=KnowledgeCurator.apply
    changed=False

    def changing_apply(self,*args,**kwargs):
        nonlocal changed
        result=original_apply(self,*args,**kwargs)
        if not changed:
            guard_path.write_bytes(guard_path.read_bytes()+b" \n")
            changed=True
        return result

    monkeypatch.setattr(KnowledgeCurator,"apply",changing_apply)
    with pytest.raises(KnowledgeCurationStaleError,match="being prepared"):
        KnowledgeCurator(
            TagDatabase(tag_path),guard_paths=(guard_path,),
        ).preview(discovery_registry=DiscoveryRegistry(discovery_path))
