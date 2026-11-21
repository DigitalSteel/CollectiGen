import json
import stat

import pytest

from core import (
    AIEvidence,
    ImageRecord,
    ImageRecordEditSnapshot,
    ImageRecordRecoveryError,
    ImageRecordRecoveryService,
    move_image_facts,
)
from core.annotation import ImageAnnotation
import core.image_record_recovery as recovery_module


def test_stale_recovery_participates_in_history_and_retains_newer_tags(tmp_path):
    from core.history_versions import HistoryScope, HistoryStore
    from core.image_knowledge_history import ImageKnowledgeHistory
    local = _record(tmp_path)
    snapshot = ImageRecordEditSnapshot.capture(local)
    local.annotation.plain_language = ["my description"]
    local.modified = True
    competing = ImageRecord(local.image_path)
    competing.annotation.sdxl_tags.append("newer tag")
    competing.save_sidecar(force=True)
    store = HistoryStore(HistoryScope("synthetic", "test", tmp_path.parent, tmp_path, tmp_path.parent / (tmp_path.name + "-history")))
    context = ImageKnowledgeHistory(store).context(local.image_path)
    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups", history_context=context)
    result = service.apply(service.plan(snapshot, local))
    assert result.record.caption == ["my description"]
    assert "newer tag" in result.record.annotation.sdxl_tags
    versions = store.query(context.entity).versions
    assert len(versions) == 2
    assert store.payload(context.entity, versions[0].snapshot) == result.record.sidecar_path.read_bytes()


def test_noop_history_recovery_closes_manifest_without_duplicate_version(tmp_path):
    from core.history_versions import HistoryScope, HistoryStore
    from core.image_knowledge_history import ImageKnowledgeHistory
    record = _record(tmp_path)
    store = HistoryStore(HistoryScope("synthetic", "test", tmp_path.parent, tmp_path, tmp_path.parent / (tmp_path.name + "-history")))
    context = ImageKnowledgeHistory(store).context(record.image_path)
    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups", history_context=context)
    before = record.sidecar_path.read_bytes()
    for _ in range(2):
        result = service.apply(service.plan(ImageRecordEditSnapshot.capture(record), record))
        manifest = json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
        assert manifest["status"] == "unchanged"
    assert len(store.query(context.entity).versions) == 1
    assert record.sidecar_path.read_bytes() == before
    assert service.recover_pending(record.image_path) == ()


def _absence_history(tmp_path):
    from core.history_versions import HistoryScope, HistoryStore
    from core.image_knowledge_history import ImageKnowledgeHistory, HistoryWriteContext
    root = tmp_path / "images"
    root.mkdir()
    image = root / "absence.png"
    image.write_bytes(b"synthetic absence source")
    store = HistoryStore(HistoryScope("synthetic", "test", tmp_path, root, tmp_path / "history"))
    context = ImageKnowledgeHistory(store).context(image)
    record = ImageRecord(image, history_context=context)
    record.annotation.plain_language = ["protected"]
    record.save_sidecar(force=True)
    absent = store.query(context.entity).versions[-1]
    restore = HistoryWriteContext(store, context.entity, "restore-absence", absent.version_id)
    service = ImageRecordRecoveryService(backup_root=store.scope.history_root / "recovery", history_context=restore)
    return record, store, restore, service


@pytest.mark.parametrize("failure", ["manifest-completion", "history-completion"])
def test_absence_restart_verifies_quarantine_at_both_completion_boundaries(tmp_path, monkeypatch, failure):
    from core.history_versions import HistoryStore
    from core.image_knowledge_history import HistoryWriteContext, HistoryWriteInterrupted
    record, store, context, service = _absence_history(tmp_path)
    before = record.sidecar_path.read_bytes()
    if failure == "manifest-completion":
        original = service._set_manifest_status

        def fail(path, status):
            if status == "complete":
                raise OSError("synthetic completion interruption")
            original(path, status)

        monkeypatch.setattr(service, "_set_manifest_status", fail)
    else:
        append = store.journal._append

        def fail(event):
            if event.get("event") == "version" and event.get("origin") == "restore":
                raise OSError("synthetic history interruption")
            append(event)

        monkeypatch.setattr(store.journal, "_append", fail)
    with pytest.raises(HistoryWriteInterrupted):
        service.restore_saved_record(record.image_path, expected=before, intended=None)
    assert not record.sidecar_path.exists()
    restarted = HistoryStore(store.scope)
    recovery = ImageRecordRecoveryService(backup_root=store.scope.history_root / "recovery", history_context=HistoryWriteContext(restarted, context.entity, "restart"))
    recovery.recover_pending(record.image_path)
    assert restarted.current_head(context.entity).restored_from == context.restored_from
    assert list(record.image_path.parent.glob("*.history-quarantine"))[0].read_bytes() == before


def test_completed_manifest_cannot_bypass_corrupt_quarantine_before_history_commit(tmp_path, monkeypatch):
    from core.history_versions import HistoryError, HistoryStore
    from core.image_knowledge_history import HistoryWriteInterrupted
    record, store, context, service = _absence_history(tmp_path)
    before = record.sidecar_path.read_bytes()
    append = store.journal._append

    def fail(event):
        if event.get("event") == "version" and event.get("origin") == "restore":
            raise OSError("synthetic history interruption")
        append(event)

    monkeypatch.setattr(store.journal, "_append", fail)
    with pytest.raises(HistoryWriteInterrupted):
        service.restore_saved_record(record.image_path, expected=before, intended=None)
    quarantine = list(record.image_path.parent.glob("*.history-quarantine"))[0]
    quarantine.write_bytes(b"unexpected changed quarantine")
    restarted = HistoryStore(store.scope)
    with pytest.raises(HistoryError, match="quarantine"):
        restarted.reconcile(context.entity)
    assert restarted.current_head(context.entity).restored_from != context.restored_from
    assert not record.sidecar_path.exists()


@pytest.mark.parametrize("reappears", [False, True])
def test_absence_racing_writer_is_restored_without_clobber_or_unlink(tmp_path, monkeypatch, reappears):
    from core.image_knowledge_history import HistoryWriteInterrupted
    record, store, context, service = _absence_history(tmp_path)
    before = record.sidecar_path.read_bytes()
    foreign = b'{"third_writer":"retained"}'
    newest = b'{"fourth_writer":"also retained"}'
    rename = service._rename_saved_no_replace

    def race(source, target):
        if source == record.sidecar_path:
            source.write_bytes(foreign)
        elif target == record.sidecar_path and reappears:
            target.write_bytes(newest)
        rename(source, target)

    monkeypatch.setattr(service, "_rename_saved_no_replace", race)
    with pytest.raises(HistoryWriteInterrupted):
        service.restore_saved_record(record.image_path, expected=before, intended=None)
    assert record.sidecar_path.read_bytes() == (newest if reappears else foreign)
    if reappears:
        assert list(record.image_path.parent.glob("*.history-quarantine"))[0].read_bytes() == foreign
    assert any(path.read_bytes() == before for path in (store.scope.history_root / "recovery").glob("*/before.bin"))


def test_absence_failure_before_move_aborts_without_changing_current(tmp_path, monkeypatch):
    record, store, context, service = _absence_history(tmp_path)
    before = record.sidecar_path.read_bytes()

    def fail(*args):
        raise OSError("synthetic pre-move failure")

    monkeypatch.setattr(service, "_rename_saved_no_replace", fail)
    with pytest.raises(OSError, match="pre-move"):
        service.restore_saved_record(record.image_path, expected=before, intended=None)
    assert record.sidecar_path.read_bytes() == before
    service.recover_pending(record.image_path)
    assert not store.has_pending(context.entity)
    assert record.sidecar_path.read_bytes() == before


def test_restore_missing_record_never_clobbers_a_newly_appeared_writer(tmp_path, monkeypatch):
    from core.image_knowledge_history import HistoryWriteContext, HistoryWriteInterrupted
    record, store, context, service = _absence_history(tmp_path)
    original = store.current_head(context.entity)
    before = record.sidecar_path.read_bytes()
    service.restore_saved_record(record.image_path, expected=before, intended=None)
    recreation = ImageRecordRecoveryService(backup_root=store.scope.history_root / "recovery", history_context=HistoryWriteContext(store, context.entity, "recreate", original.version_id))
    create = recovery_module._atomic_create_text
    foreign = b'{"appeared":"do not overwrite"}'

    def appeared(path, text):
        path.write_bytes(foreign)
        return create(path, text)

    monkeypatch.setattr(recovery_module, "_atomic_create_text", appeared)
    with pytest.raises(HistoryWriteInterrupted):
        recreation.restore_saved_record(record.image_path, expected=None, intended=before)
    assert record.sidecar_path.read_bytes() == foreign


def _record(tmp_path, name="recovery.png"):
    image = tmp_path / name
    image.write_bytes(b"synthetic image")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["blue eyes"]
    record.annotation.plain_language = ["A person looks toward the camera."]
    record.modified = True
    record.save_sidecar(force=True)
    return record


def test_recovery_merges_disjoint_current_and_local_changes_with_unknown_fields(tmp_path):
    local = _record(tmp_path)
    snapshot = ImageRecordEditSnapshot.capture(local)
    local.annotation.sdxl_tags.append("smile")
    local.annotation.source["rejected_tags"] = ["blurry"]
    local.modified = True

    current = ImageRecord(local.image_path)
    current.annotation.sdxl_tags.append("solo")
    current.annotation.extra_fields["future_authority"] = {
        "revision": 9,
        "values": ["preserve exactly"],
    }
    current.modified = True
    current.save_sidecar(force=True)

    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    assert plan.sidecar_changed and not plan.caption_changed
    assert plan.conflicts == ()

    result = service.apply(plan)
    restored = result.record.annotation
    assert restored.sdxl_tags == ["blue eyes", "solo", "smile"]
    assert restored.source["rejected_tags"] == ["blurry"]
    assert restored.extra_fields["future_authority"] == {
        "revision": 9,
        "values": ["preserve exactly"],
    }
    assert result.backup_directory.is_dir()
    manifest = json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    assert manifest["status"] == "complete"
    assert (result.backup_directory / manifest["backup"]).is_file()


@pytest.mark.parametrize("removed_by", ("current", "local", "both"))
def test_recovery_preserves_deletions_during_disjoint_merges(tmp_path, removed_by):
    local = _record(tmp_path)
    local.annotation.sdxl_tags.append("smile")
    local.annotation.extra_fields["future_data"] = {
        "removed": {"exact": [1, 2]}, "retained": {"raw": [3, 4]},
    }
    removed_character = local.annotation.add_character(character_id="old_identity")
    removed_id = removed_character.id
    local.modified = True
    local.save_sidecar(force=True)
    snapshot = ImageRecordEditSnapshot.capture(local)
    current = ImageRecord(local.image_path)

    for side, record, tag in (("current", current, "solo"), ("local", local, "portrait")):
        if removed_by in {side, "both"}:
            record.annotation.sdxl_tags.remove("smile")
            record.annotation.extra_fields["future_data"].pop("removed")
            record.annotation.characters.clear()
        record.annotation.sdxl_tags.append(tag)
        record.annotation.extra_fields["future_data"][side] = None
        record.annotation.add_character(character_id=side)
        record.modified = True
    current.save_sidecar(force=True)
    newest_bytes = current.sidecar_path.read_bytes()
    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    assert plan.conflicts == ()
    # Validate before annotation parsing can stringify an invalid internal value.
    merged = plan.materialize()
    assert json.loads(json.dumps(merged)) == merged
    assert merged["sdxl_tags"] == ["blue eyes", "solo", "portrait"]
    assert merged["future_data"] == {
        "retained": {"raw": [3, 4]}, "current": None, "local": None,
    }
    assert removed_id not in [item["id"] for item in merged["characters"]]
    assert {item["character_id"] for item in merged["characters"]} == {"current", "local"}
    # A preview consumer cannot mutate the frozen inputs used for application.
    merged["future_data"]["retained"]["raw"].append(99)
    result = service.apply(plan)
    assert result.record.annotation.extra_fields["future_data"]["retained"] == {"raw": [3, 4]}
    assert result.record.annotation.sdxl_tags == ["blue eyes", "solo", "portrait"]
    manifest = json.loads(result.recovery_manifest.read_text(encoding="utf-8"))
    assert (result.backup_directory / manifest["backup"]).read_bytes() == newest_bytes


@pytest.mark.parametrize("kind", ("field", "entity"))
@pytest.mark.parametrize("removed_by", ("current", "local"))
@pytest.mark.parametrize("choice", ("current", "local"))
def test_recovery_applies_explicit_delete_versus_edit_choice(
    tmp_path, kind, removed_by, choice,
):
    local = _record(tmp_path)
    if kind == "field":
        local.annotation.extra_fields["future_data"] = {"value": "base"}
    else:
        local.annotation.add_character(character_id="known_identity", role="subject")
    local.modified = True
    local.save_sidecar(force=True)
    snapshot = ImageRecordEditSnapshot.capture(local)
    current = ImageRecord(local.image_path)
    for side, record in (("current", current), ("local", local)):
        if kind == "field":
            if side == removed_by:
                record.annotation.extra_fields["future_data"].pop("value")
            else:
                record.annotation.extra_fields["future_data"]["value"] = "edited"
        elif side == removed_by:
            record.annotation.characters.clear()
        else:
            record.annotation.characters[0].role = "supporting"
        record.modified = True
    current.save_sidecar(force=True)
    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    assert len(plan.conflicts) == 1
    conflict = plan.conflicts[0]
    assert conflict.current_exists is (removed_by != "current")
    assert conflict.local_exists is (removed_by != "local")
    newest_bytes = current.sidecar_path.read_bytes()
    with pytest.raises(ImageRecordRecoveryError, match="Choose Use My Change"):
        service.apply(plan)
    assert current.sidecar_path.read_bytes() == newest_bytes
    choices = {conflict.id: choice}
    merged = plan.materialize(choices)
    assert json.loads(json.dumps(merged)) == merged
    result = service.apply(plan, choices=choices)
    if kind == "field":
        expected = {} if choice == removed_by else {"value": "edited"}
        assert result.record.annotation.extra_fields["future_data"] == expected
    elif choice == removed_by:
        assert result.record.annotation.characters == []
    else:
        assert result.record.annotation.characters[0].role == "supporting"


@pytest.mark.parametrize(
    ("choice", "expected"),
    (("current", "Current description."), ("local", "My description.")),
)
def test_recovery_requires_and_applies_explicit_same_description_choice(
    tmp_path, choice, expected,
):
    local = _record(tmp_path, f"description-{choice}.png")
    snapshot = ImageRecordEditSnapshot.capture(local)
    local.annotation.plain_language = ["My description."]
    local.modified = True
    current = ImageRecord(local.image_path)
    current.annotation.plain_language = ["Current description."]
    current.modified = True
    current.save_sidecar(force=True)

    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    assert len(plan.conflicts) == 1
    conflict = plan.conflicts[0]
    assert conflict.label == "Descriptions"
    with pytest.raises(ImageRecordRecoveryError, match="Choose Use My Change"):
        service.apply(plan)

    result = service.apply(plan, choices={conflict.id: choice})
    assert result.record.annotation.plain_language == [expected]


def test_recovery_merges_entities_but_holds_overlapping_character_field(tmp_path):
    local = _record(tmp_path)
    character = local.annotation.add_character(character_id="character_a", role="subject")
    character.tags["appearance"] = ["blue hair"]
    local.modified = True
    local.save_sidecar(force=True)
    snapshot = ImageRecordEditSnapshot.capture(local)

    local.annotation.characters[0].role = "background"
    local.annotation.objects.append(
        recovery_module.ImageAnnotation.from_dict({
            "image": local.image_path.name,
            "objects": [{
                "id": "obj_local", "slot": 1,
                "identity_tag_id": "tag_hat", "identity_tag": "hat",
                "tags": ["white hat"],
            }],
        }, local.image_path.name).objects[0]
    )
    current = ImageRecord(local.image_path)
    current.annotation.characters[0].role = "supporting"
    current.annotation.characters[0].tags["clothing"] = ["dress"]
    current.modified = True
    current.save_sidecar(force=True)

    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    assert len(plan.conflicts) == 1
    conflict = plan.conflicts[0]
    assert "Character" in conflict.label and conflict.label.endswith("Role")
    result = service.apply(plan, choices={conflict.id: "local"})
    assert result.record.annotation.characters[0].role == "background"
    assert result.record.annotation.characters[0].tags["clothing"] == ["dress"]
    assert result.record.annotation.objects[0].id == "obj_local"


def test_recovery_holds_overlapping_object_field_for_explicit_choice(tmp_path):
    local = _record(tmp_path, "object-conflict.png")
    local.annotation.add_object(
        identity_tag_id="tag_hat",
        identity_tag="hat",
    )
    local.modified = True
    local.save_sidecar(force=True)
    snapshot = ImageRecordEditSnapshot.capture(local)

    local.annotation.objects[0].identity_tag = "cap"
    current = ImageRecord(local.image_path)
    current.annotation.objects[0].identity_tag = "helmet"
    current.modified = True
    current.save_sidecar(force=True)

    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    conflicts = [
        conflict for conflict in plan.conflicts
        if conflict.label.endswith("Identity Tag")
    ]
    assert len(conflicts) == 1 and "Object" in conflicts[0].label
    result = service.apply(plan, choices={conflicts[0].id: "local"})
    assert result.record.annotation.objects[0].identity_tag == "cap"


@pytest.mark.parametrize(("choice", "contextual"), (("current", True), ("local", False)))
def test_recovery_holds_overlapping_secondary_context_move_for_explicit_choice(
    tmp_path,choice,contextual,
):
    local=_record(tmp_path,f"context-{choice}.png")
    local.annotation.sdxl_tags.extend(["window","mirror"])
    local.annotation.tag_identities.update({
        "blue eyes":"tag_blue_eyes","window":"tag_window","mirror":"tag_mirror",
    })
    first=local.annotation.add_context(
        kind="seen_through",owner_kind="tag",
        owner_id="tag_window",owner_label="window",
    )
    move_image_facts(local.annotation,("blue eyes",),context_id=first.id)
    local.modified=True; local.save_sidecar(force=True)
    snapshot=ImageRecordEditSnapshot.capture(local)

    move_image_facts(local.annotation,("blue eyes",),context_id=None)
    current=ImageRecord(local.image_path)
    move_image_facts(current.annotation,("blue eyes",),context_id=None)
    second=current.annotation.add_context(
        kind="reflected_in",owner_kind="tag",
        owner_id="tag_mirror",owner_label="mirror",
    )
    move_image_facts(current.annotation,("blue eyes",),context_id=second.id)
    current.modified=True; current.save_sidecar(force=True)

    service=ImageRecordRecoveryService(backup_root=tmp_path/"backups")
    plan=service.plan(snapshot,local)
    semantic=[
        conflict for conflict in plan.conflicts
        if conflict.path[0]=="confirmed_tag" and conflict.label.endswith("blue eyes")
    ]
    assert len(semantic)==1
    result=service.apply(plan,choices={semantic[0].id:choice})
    placements={
        value:context.id
        for context in result.record.annotation.contexts
        for value in context.tags
    }
    assert ("blue eyes" in placements) is contextual
    assert (
        "blue eyes" in result.record.annotation.all_structured_tags(
            include_contexts=False
        )
    ) is (not contextual)


@pytest.mark.parametrize(("choice", "present"), (("current", True), ("local", False)))
def test_recovery_holds_same_tag_scope_move_against_local_removal(
    tmp_path, choice, present,
):
    local = _record(tmp_path, f"scope-{choice}.png")
    snapshot = ImageRecordEditSnapshot.capture(local)
    local.annotation.sdxl_tags = []
    current = ImageRecord(local.image_path)
    current.annotation.sdxl_tags = []
    current.annotation.global_tags["other"] = ["blue eyes"]
    current.modified = True
    current.save_sidecar(force=True)

    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    semantic = [
        conflict for conflict in plan.conflicts
        if conflict.label == "Confirmed Tag › blue eyes"
    ]
    assert len(semantic) == 1
    result = service.apply(plan, choices={semantic[0].id: choice})
    assert ("blue eyes" in result.record.annotation.all_structured_tags()) is present
    assert result.record.annotation.sdxl_tags == []
    assert result.record.annotation.global_tags["other"] == (
        ["blue eyes"] if present else []
    )


def test_recovery_preserves_raw_ai_refresh_and_local_per_image_decision(tmp_path):
    local = _record(tmp_path)
    local.annotation.ai_evidence = [AIEvidence(
        id="ai_shared", model_id="test/tagger", kind="sdxl_tags",
        observed_tags=[{"tag": "smile", "confidence": .9}],
        tags=[{"tag": "smile", "confidence": .9}],
        raw_output={"exact": "base raw output"},
    )]
    local.modified = True
    local.save_sidecar(force=True)
    snapshot = ImageRecordEditSnapshot.capture(local)
    local.annotation.ai_evidence[0].decisions["smile"] = "rejected"

    current = ImageRecord(local.image_path)
    current.annotation.ai_evidence[0].raw_output = {
        "exact": "new raw output",
        "future": [1, 2, 3],
    }
    current.annotation.source["candidate_findings"] = [{
        "kind": "tag", "value": "solo", "sources": ["Current scan"],
    }]
    current.modified = True
    current.save_sidecar(force=True)

    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    assert plan.conflicts == ()
    result = service.apply(plan)
    evidence = result.record.annotation.ai_evidence[0]
    assert evidence.decisions == {"smile": "rejected"}
    assert evidence.raw_output == {
        "exact": "new raw output", "future": [1, 2, 3],
    }
    assert result.record.annotation.source["candidate_findings"][0]["value"] == "solo"


def test_recovery_holds_overlapping_ai_decision_for_explicit_choice(tmp_path):
    local = _record(tmp_path)
    local.annotation.ai_evidence = [AIEvidence(
        id="ai_shared", model_id="test/tagger", kind="sdxl_tags",
        observed_tags=[{"tag": "smile", "confidence": .9}],
        tags=[{"tag": "smile", "confidence": .9}],
        decisions={"smile": "dismissed"},
    )]
    local.modified = True
    local.save_sidecar(force=True)
    snapshot = ImageRecordEditSnapshot.capture(local)
    local.annotation.ai_evidence[0].decisions["smile"] = "rejected"
    current = ImageRecord(local.image_path)
    current.annotation.ai_evidence[0].decisions["smile"] = "accepted"
    current.modified = True
    current.save_sidecar(force=True)

    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    assert len(plan.conflicts) == 1
    conflict = plan.conflicts[0]
    assert "AI Evidence" in conflict.label and conflict.label.endswith("Smile")
    result = service.apply(plan, choices={conflict.id: "local"})
    assert result.record.annotation.ai_evidence[0].decisions == {
        "smile": "rejected",
    }


def test_recovery_rejects_change_after_plan_without_overwrite(tmp_path):
    local = _record(tmp_path)
    snapshot = ImageRecordEditSnapshot.capture(local)
    local.annotation.sdxl_tags.append("smile")
    current = ImageRecord(local.image_path)
    current.annotation.sdxl_tags.append("solo")
    current.modified = True
    current.save_sidecar(force=True)
    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)

    newest = ImageRecord(local.image_path)
    newest.annotation.sdxl_tags.append("looking at viewer")
    newest.modified = True
    newest.save_sidecar(force=True)
    before = newest.sidecar_path.read_bytes()
    with pytest.raises(ImageRecordRecoveryError, match="changed again"):
        service.apply(plan)
    assert newest.sidecar_path.read_bytes() == before
    assert not (tmp_path / "backups").exists()


def test_recovery_preserves_change_that_arrives_after_verified_backup(
    monkeypatch, tmp_path,
):
    local = _record(tmp_path)
    snapshot = ImageRecordEditSnapshot.capture(local)
    local.annotation.sdxl_tags.append("smile")
    current = ImageRecord(local.image_path)
    current.annotation.sdxl_tags.append("solo")
    current.modified = True
    current.save_sidecar(force=True)
    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    original_create = service._create_backup

    def create_then_change(recovery_plan, intended):
        transaction = original_create(recovery_plan, intended)
        newest = ImageRecord(local.image_path)
        newest.annotation.sdxl_tags.append("looking at viewer")
        newest.modified = True
        newest.save_sidecar(force=True)
        return transaction

    monkeypatch.setattr(service, "_create_backup", create_then_change)
    with pytest.raises(ImageRecordRecoveryError, match="changed again"):
        service.apply(plan)
    assert ImageRecord(local.image_path).annotation.sdxl_tags == [
        "blue eyes", "solo", "looking at viewer",
    ]
    manifests = list((tmp_path / "backups").glob("*/recovery.json"))
    assert len(manifests) == 1
    assert json.loads(manifests[0].read_text(encoding="utf-8"))["status"] == (
        "abandoned_after_concurrent_change"
    )
    assert service.recover_pending(local.image_path) == ()


def test_recovery_holds_overlapping_future_field_for_explicit_choice(tmp_path):
    local = _record(tmp_path)
    local.annotation.extra_fields["future_authority"] = {"mode": "base"}
    local.modified = True
    local.save_sidecar(force=True)
    snapshot = ImageRecordEditSnapshot.capture(local)
    local.annotation.extra_fields["future_authority"] = {"mode": "local"}
    current = ImageRecord(local.image_path)
    current.annotation.extra_fields["future_authority"] = {"mode": "current"}
    current.modified = True
    current.save_sidecar(force=True)
    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    assert len(plan.conflicts) == 1
    conflict = plan.conflicts[0]
    assert conflict.label == "Future Authority › Mode"
    result = service.apply(plan, choices={conflict.id: "current"})
    assert result.record.annotation.extra_fields["future_authority"] == {
        "mode": "current",
    }


def test_recovery_refuses_read_only_current_record_without_backup_or_write(tmp_path):
    local = _record(tmp_path)
    snapshot = ImageRecordEditSnapshot.capture(local)
    local.annotation.sdxl_tags.append("smile")
    local.sidecar_path.chmod(stat.S_IREAD)
    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    try:
        with pytest.raises(ImageRecordRecoveryError, match="[Rr]ead-only"):
            service.apply(plan)
        assert not (tmp_path / "backups").exists()
    finally:
        local.sidecar_path.chmod(stat.S_IREAD | stat.S_IWRITE)


def test_recovery_restores_verified_newest_record_after_write_failure(
    monkeypatch, tmp_path,
):
    local = _record(tmp_path)
    snapshot = ImageRecordEditSnapshot.capture(local)
    local.annotation.sdxl_tags.append("smile")
    current = ImageRecord(local.image_path)
    current.annotation.sdxl_tags.append("solo")
    current.modified = True
    current.save_sidecar(force=True)
    before = current.sidecar_path.read_bytes()
    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    original_write = recovery_module._atomic_write_text

    def fail_after_sidecar_write(path, value):
        original_write(path, value)
        if path == local.sidecar_path:
            raise OSError("synthetic post-write failure")

    monkeypatch.setattr(recovery_module, "_atomic_write_text", fail_after_sidecar_write)
    with pytest.raises(ImageRecordRecoveryError, match="was restored"):
        service.apply(plan)
    assert local.sidecar_path.read_bytes() == before
    manifests = list((tmp_path / "backups").glob("*/recovery.json"))
    assert len(manifests) == 1
    payload = json.loads(manifests[0].read_text(encoding="utf-8"))
    assert payload["status"] == "restored_after_failure"


def test_recovery_finishes_verified_interrupted_write_on_restart(tmp_path):
    local = _record(tmp_path)
    snapshot = ImageRecordEditSnapshot.capture(local)
    local.annotation.sdxl_tags.append("smile")
    current = ImageRecord(local.image_path)
    current.annotation.sdxl_tags.append("solo")
    current.modified = True
    current.save_sidecar(force=True)
    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")
    plan = service.plan(snapshot, local)
    intended = ImageAnnotation.from_dict(
        plan.materialize(), local.image_path.name,
    ).to_dict()
    _directory, manifest = service._create_backup(plan, intended)
    recovery_module._atomic_write_text(
        local.sidecar_path,
        json.dumps(intended, indent=2, ensure_ascii=False) + "\n",
    )

    recovered = service.recover_pending(local.image_path)
    assert recovered == (manifest,)
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["status"] == "complete_after_interruption"
    assert ImageRecord(local.image_path).annotation.sdxl_tags == [
        "blue eyes", "solo", "smile",
    ]


def test_recovery_ignores_damaged_manifest_for_unrelated_image(tmp_path):
    local = _record(tmp_path, "selected.png")
    unrelated = tmp_path / "backups" / "other_20260805_bad"
    unrelated.mkdir(parents=True)
    (unrelated / "recovery.json").write_text("not json", encoding="utf-8")

    service = ImageRecordRecoveryService(backup_root=tmp_path / "backups")

    assert service.recover_pending(local.image_path) == ()


def test_recovery_refuses_missing_or_invalid_newest_authority(tmp_path):
    missing = _record(tmp_path, "missing.png")
    missing_snapshot = ImageRecordEditSnapshot.capture(missing)
    missing.sidecar_path.unlink()
    with pytest.raises(ImageRecordRecoveryError, match="is missing"):
        ImageRecordRecoveryService().plan(missing_snapshot, missing)

    invalid = _record(tmp_path, "invalid.png")
    invalid_snapshot = ImageRecordEditSnapshot.capture(invalid)
    invalid.sidecar_path.write_text("not json", encoding="utf-8")
    with pytest.raises(ImageRecordRecoveryError, match="is invalid"):
        ImageRecordRecoveryService().plan(invalid_snapshot, invalid)
