from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import (
    CharacterAnnotation,
    ImageIdentityCorrectionService,
    ImageIdentityCorrectionStaleError,
    ImageRecord,
    ObjectAnnotation,
    OperationJournal,
    TagDatabase,
)
from core.knowledge_relationships import (
    IDENTITY_ALIAS,KnowledgeRelationship,RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore
from core.tag_alias_relationships import TagAliasRelationshipService


def _knowledge(tmp_path):
    knowledge = TagDatabase(tmp_path / "tags.json")
    canonical = knowledge.add_known_tag(
        "bright blue eyes", category="appearance_body",
    )
    canonical.aliases = ["blue eyes", "azure eyes"]
    knowledge.merged_tag_ids["retired_blue_eyes"] = canonical.id
    knowledge.removed_tag_ids.add("retired_blue_eyes")
    knowledge._rebuild_lookup()
    knowledge.save()
    return knowledge, canonical


def _service(tmp_path, knowledge):
    return ImageIdentityCorrectionService(
        knowledge,
        OperationJournal(tmp_path / "operation_journal.jsonl"),
        tmp_path / "image_identity_correction_checkpoint.json",
    )


def _image(tmp_path, name="sample.png"):
    image = tmp_path / name
    image.write_bytes(b"image")
    return image


def _alias_relationship(alias,record,*,disabled=False):
    return KnowledgeRelationship(
        id="alias."+"_".join(alias.casefold().split()),kind=IDENTITY_ALIAS,
        endpoints=(
            RelationshipEndpoint("alias_text",alias.casefold(),alias),
            RelationshipEndpoint("tag",record.id,record.display),
        ),
        disabled=disabled,
    )


def _save_record(image, *, values, identities=None):
    record = ImageRecord(image)
    record.annotation.sdxl_tags = list(values)
    record.annotation.tag_identities = dict(identities or {})
    record.annotation.source = {
        "raw_metadata": {"prompt": "azure eyes, exact source"},
        "rejected_tags": ["keep exact rejection"],
    }
    record.annotation.extra_fields["future_field"] = {
        "nested": ["preserve", 7],
    }
    record.modified = True
    record.save_sidecar(force=True)
    return record


def test_preview_normalizes_redirect_alias_and_same_identity_duplicate_in_place(
    tmp_path,
):
    knowledge, canonical = _knowledge(tmp_path)
    image = _image(tmp_path)
    record = _save_record(
        image,
        values=("azure eyes", "bright blue eyes"),
        identities={
            "azure eyes": "retired_blue_eyes",
            "bright blue eyes": canonical.id,
        },
    )
    record.annotation.characters = [
        CharacterAnnotation(
            slot=1,
            tags={
                "appearance": ["blue eyes"],
                "clothing": [],
                "pose": [],
                "expression": [],
                "actions": [],
                "other": [],
            },
        )
    ]
    record.annotation.objects = [
        ObjectAnnotation(
            slot=1,
            identity_tag_id="retired_blue_eyes",
            identity_tag="azure eyes",
            tags=["blue eyes", "bright blue eyes"],
        )
    ]
    record.annotation.excluded = ["azure eyes"]
    record.modified = True
    record.save_sidecar(force=True)
    payload=json.loads(record.sidecar_path.read_text(encoding="utf-8"))
    payload["tag_identities"]["unrelated stale link"]="legacy_identity"
    record.sidecar_path.write_text(
        json.dumps(payload,indent=2,ensure_ascii=False)+"\n",
        encoding="utf-8",
    )
    original = ImageRecord(image).annotation.to_dict()

    preview = _service(tmp_path, knowledge).preview((image,))

    assert preview.will_change == 1
    item = preview.items[0]
    assert item.after["sdxl_tags"] == ["bright blue eyes"]
    assert item.after["characters"][0]["tags"]["appearance"] == [
        "bright blue eyes"
    ]
    assert item.after["objects"][0]["identity_tag"] == "bright blue eyes"
    assert item.after["objects"][0]["identity_tag_id"] == canonical.id
    assert item.after["objects"][0]["tags"] == ["bright blue eyes"]
    assert item.after["export_excluded"] == ["bright blue eyes"]
    assert item.after["tag_identities"] == {
        "bright blue eyes": canonical.id,
        "unrelated stale link": "legacy_identity",
    }
    assert {change.reason for change in item.changes} == {
        "canonical_spelling",
        "stable_id_redirect",
        "same_identity_duplicate",
        "missing_identity_link",
    }
    assert item.after["source"] == original["source"]
    assert item.after["future_field"] == original["future_field"]


def test_unscoped_preview_holds_unknown_identity_without_partial_guess(tmp_path):
    knowledge, _canonical = _knowledge(tmp_path)
    image = _image(tmp_path)
    _save_record(image, values=("not in system knowledge",))

    preview = _service(tmp_path, knowledge).preview((image,))

    assert preview.unresolved == 1
    assert preview.will_change == 0
    assert "no current reusable System Knowledge identity" in (
        preview.items[0].message
    )


def test_correction_uses_canonical_aliases_and_suppresses_stale_inline_aliases(tmp_path):
    knowledge=TagDatabase(tmp_path/"user"/"tags.json")
    canonical=knowledge.add_known_tag("preferred identity",category="test")
    canonical.aliases=["retired spelling"]; knowledge.save()
    default=tmp_path/"defaults"/"relationships.json"
    user=tmp_path/"user"/"relationships.json"
    default.parent.mkdir(parents=True)
    RelationshipStore(default).save_verified()
    store=RelationshipStore(user)
    store.replace((
        _alias_relationship("retired spelling",canonical,disabled=True),
        _alias_relationship("current spelling",canonical),
    )); store.save_verified()
    TagAliasRelationshipService(knowledge,default_path=default,user_path=user)
    current=_image(tmp_path,"current.png")
    retired=_image(tmp_path,"retired.png")
    _save_record(current,values=("current spelling",))
    _save_record(retired,values=("retired spelling",))

    preview=_service(tmp_path,knowledge).preview((current,retired))

    assert preview.items[0].status=="will_change"
    assert preview.items[0].after["sdxl_tags"]==[canonical.display]
    assert preview.items[1].status=="unresolved"


def test_prefilled_scope_changes_only_requested_identity(tmp_path):
    knowledge, canonical = _knowledge(tmp_path)
    other = knowledge.add_known_tag("solo", category="subject")
    other.aliases = ["one person"]
    knowledge._rebuild_lookup()
    knowledge.save()
    image = _image(tmp_path)
    _save_record(
        image,
        values=("azure eyes", "one person"),
        identities={"azure eyes": canonical.id, "one person": other.id},
    )

    preview = _service(tmp_path, knowledge).preview(
        (image,), target_ids=(canonical.id,),
    )

    assert preview.will_change == 1
    assert preview.items[0].after["sdxl_tags"] == [
        "bright blue eyes", "one person",
    ]
    assert all(
        change.stable_id == canonical.id
        for change in preview.items[0].changes
    )


def test_prefilled_scope_holds_conflicting_stored_identity(tmp_path):
    knowledge, canonical = _knowledge(tmp_path)
    other = knowledge.add_known_tag("other eyes", category="appearance_body")
    knowledge._rebuild_lookup()
    knowledge.save()
    image = _image(tmp_path)
    _save_record(
        image,
        values=("azure eyes",),
        identities={"azure eyes": other.id},
    )

    preview = _service(tmp_path, knowledge).preview(
        (image,),
        target_ids=(canonical.id,),
        source_names=("azure eyes",),
    )

    assert preview.will_change == 0
    assert preview.unresolved == 1
    assert other.id in preview.items[0].message
    assert ImageRecord(image).annotation.sdxl_tags == ["azure eyes"]


def test_apply_is_journaled_verified_image_knowledge_only_and_exactly_undoable(
    tmp_path,
):
    knowledge, canonical = _knowledge(tmp_path)
    image = _image(tmp_path)
    image_before = image.read_bytes()
    txt = image.with_suffix(".txt")
    txt.write_text("azure eyes, exact external text", encoding="utf-8")
    txt_before = txt.read_bytes()
    record = _save_record(
        image,
        values=("azure eyes",),
        identities={"azure eyes": "retired_blue_eyes"},
    )
    sidecar_before = record.sidecar_path.read_bytes()
    service = _service(tmp_path, knowledge)
    preview = service.preview((image,))

    result = service.apply(preview)

    assert result.changed == 1
    saved = ImageRecord(image).annotation
    assert saved.sdxl_tags == ["bright blue eyes"]
    assert saved.tag_identities == {"bright blue eyes": canonical.id}
    assert saved.source["raw_metadata"]["prompt"] == (
        "azure eyes, exact source"
    )
    assert image.read_bytes() == image_before
    assert txt.read_bytes() == txt_before
    operation = service.latest_undoable()
    assert operation is not None
    assert operation.id == result.operation_id
    assert operation.metadata["writes"] == "image_knowledge_only"

    undo = service.undo(operation.id)

    assert undo.changed == 1
    assert record.sidecar_path.read_bytes() == sidecar_before
    assert image.read_bytes() == image_before
    assert txt.read_bytes() == txt_before


def test_apply_rejects_stale_preview_without_overwriting_newer_work(tmp_path):
    knowledge, canonical = _knowledge(tmp_path)
    image = _image(tmp_path)
    _save_record(
        image,
        values=("azure eyes",),
        identities={"azure eyes": canonical.id},
    )
    service = _service(tmp_path, knowledge)
    preview = service.preview((image,))
    newer = ImageRecord(image)
    newer.annotation.plain_language.append("A later reviewed description.")
    newer.modified = True
    newer.save_sidecar(force=True)
    newer_bytes = newer.sidecar_path.read_bytes()

    result = service.apply(preview)

    assert result.stale == 1
    assert result.changed == 0
    assert newer.sidecar_path.read_bytes() == newer_bytes


def test_interrupted_write_is_reconciled_from_checkpoint_and_remains_undoable(
    tmp_path, monkeypatch,
):
    knowledge, canonical = _knowledge(tmp_path)
    image = _image(tmp_path)
    _save_record(
        image,
        values=("azure eyes",),
        identities={"azure eyes": canonical.id},
    )
    service = _service(tmp_path, knowledge)
    preview = service.preview((image,))
    original_append = service.journal.append_change

    def interrupt(*_args, **_kwargs):
        raise KeyboardInterrupt("simulated process interruption")

    monkeypatch.setattr(service.journal, "append_change", interrupt)
    with pytest.raises(KeyboardInterrupt):
        service.apply(preview)
    assert ImageRecord(image).annotation.sdxl_tags == ["bright blue eyes"]

    recovered_service = _service(tmp_path, knowledge)
    monkeypatch.setattr(
        recovered_service.journal, "append_change", original_append,
    )
    recovery = recovered_service.recover_interrupted()

    assert recovery is not None
    assert recovery.applied == 1
    assert not recovery.conflicts
    operation = recovered_service.latest_undoable()
    assert operation is not None
    recovered_service.undo(operation.id)
    assert ImageRecord(image).annotation.sdxl_tags == ["azure eyes"]


def test_recovery_does_not_duplicate_a_change_journaled_before_checkpoint(
    tmp_path, monkeypatch,
):
    knowledge, canonical = _knowledge(tmp_path)
    image = _image(tmp_path)
    _save_record(
        image,
        values=("azure eyes",),
        identities={"azure eyes": canonical.id},
    )
    service = _service(tmp_path, knowledge)
    preview = service.preview((image,))
    original_checkpoint = service._write_checkpoint
    checkpoint_writes = 0

    def interrupt_after_journal(payload):
        nonlocal checkpoint_writes
        checkpoint_writes += 1
        if checkpoint_writes == 3:
            raise KeyboardInterrupt("simulated post-journal interruption")
        original_checkpoint(payload)

    monkeypatch.setattr(service, "_write_checkpoint", interrupt_after_journal)
    with pytest.raises(KeyboardInterrupt):
        service.apply(preview)
    operation = service._operation(
        service.journal.operations()[-1].id
    )
    assert len(operation.changes) == 1

    recovered_service = _service(tmp_path, knowledge)
    recovery = recovered_service.recover_interrupted()

    assert recovery is not None
    operation = recovered_service._operation(recovery.operation_id)
    assert len(operation.changes) == 1
    undo = recovered_service.undo(operation.id)
    assert undo.changed == 1
    assert ImageRecord(image).annotation.sdxl_tags == ["azure eyes"]


def test_undo_refuses_newer_image_knowledge_without_partial_restore(tmp_path):
    knowledge, canonical = _knowledge(tmp_path)
    first = _image(tmp_path, "first.png")
    second = _image(tmp_path, "second.png")
    for image in (first, second):
        _save_record(
            image,
            values=("azure eyes",),
            identities={"azure eyes": canonical.id},
        )
    service = _service(tmp_path, knowledge)
    result = service.apply(service.preview((first, second)))
    first_after = first.with_suffix(".tags.json").read_bytes()
    changed = ImageRecord(second)
    changed.annotation.plain_language.append("newer work")
    changed.modified = True
    changed.save_sidecar(force=True)
    second_after = second.with_suffix(".tags.json").read_bytes()

    with pytest.raises(ImageIdentityCorrectionStaleError, match="newer work"):
        service.undo(result.operation_id)

    assert first.with_suffix(".tags.json").read_bytes() == first_after
    assert second.with_suffix(".tags.json").read_bytes() == second_after


def test_undo_journal_failure_rolls_back_the_restore(tmp_path, monkeypatch):
    knowledge, canonical = _knowledge(tmp_path)
    image = _image(tmp_path)
    _save_record(
        image,
        values=("azure eyes",),
        identities={"azure eyes": canonical.id},
    )
    service = _service(tmp_path, knowledge)
    result = service.apply(service.preview((image,)))
    corrected = image.with_suffix(".tags.json").read_bytes()
    monkeypatch.setattr(
        service.journal,
        "append_change",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            RuntimeError("simulated undo journal failure")
        ),
    )

    with pytest.raises(RuntimeError, match="undo journal failure"):
        service.undo(result.operation_id)

    assert image.with_suffix(".tags.json").read_bytes() == corrected
    assert ImageRecord(image).annotation.sdxl_tags == ["bright blue eyes"]


def test_undo_verification_failure_rolls_back_the_current_restore(
    tmp_path, monkeypatch,
):
    knowledge, canonical = _knowledge(tmp_path)
    image = _image(tmp_path)
    _save_record(
        image,
        values=("azure eyes",),
        identities={"azure eyes": canonical.id},
    )
    service = _service(tmp_path, knowledge)
    result = service.apply(service.preview((image,)))
    corrected = image.with_suffix(".tags.json").read_bytes()
    original_restore = service._restore_snapshot
    calls = 0

    def fail_after_first_write(target, snapshot):
        nonlocal calls
        calls += 1
        original_restore(target, snapshot)
        if calls == 1:
            raise RuntimeError("simulated restore verification failure")

    monkeypatch.setattr(service, "_restore_snapshot", fail_after_first_write)

    with pytest.raises(RuntimeError, match="restore verification failure"):
        service.undo(result.operation_id)

    assert image.with_suffix(".tags.json").read_bytes() == corrected
    assert ImageRecord(image).annotation.sdxl_tags == ["bright blue eyes"]


def test_cancel_stops_before_unprocessed_images_and_keeps_verified_changes(
    tmp_path,
):
    knowledge, canonical = _knowledge(tmp_path)
    images = []
    for index in range(3):
        image = _image(tmp_path, f"{index}.png")
        _save_record(
            image,
            values=("azure eyes",),
            identities={"azure eyes": canonical.id},
        )
        images.append(image)
    service = _service(tmp_path, knowledge)
    preview = service.preview(images)
    calls = 0

    def should_cancel():
        nonlocal calls
        calls += 1
        return calls > 1

    result = service.apply(preview, should_cancel=should_cancel)

    assert result.cancelled
    assert result.changed == 1
    assert result.not_processed == 2
    assert ImageRecord(images[0]).annotation.sdxl_tags == [
        "bright blue eyes"
    ]
    assert ImageRecord(images[1]).annotation.sdxl_tags == ["azure eyes"]


def test_preview_cancellation_returns_bounded_read_only_partial_results(tmp_path):
    knowledge, canonical = _knowledge(tmp_path)
    images = []
    for index in range(3):
        image = _image(tmp_path, f"preview-{index}.png")
        _save_record(
            image,
            values=("azure eyes",),
            identities={"azure eyes": canonical.id},
        )
        images.append(image)
    calls = 0

    def should_cancel():
        nonlocal calls
        calls += 1
        return calls > 1

    preview = _service(tmp_path, knowledge).preview(
        images, should_cancel=should_cancel,
    )

    assert preview.cancelled
    assert preview.checked_count == 1
    assert preview.candidate_count == 3
    assert preview.will_change == 1


def test_cached_discovery_is_bounded_and_does_not_open_image_files(tmp_path):
    knowledge, canonical = _knowledge(tmp_path)
    records = [
        SimpleNamespace(
            path=f"missing-{index}.png",
            sidecar_exists=True,
            tags=["azure eyes" if index % 5 == 0 else "unrelated"],
            tag_sources={
                "azure eyes": ["Confirmed Image Knowledge"],
                "unrelated": ["Confirmed Image Knowledge"],
            },
        )
        for index in range(10_000)
    ]
    service = _service(tmp_path, knowledge)
    started = time.perf_counter()

    discovery = service.discover(
        records, target_ids=(canonical.id,),
    )

    assert discovery.image_count == 10_000
    assert len(discovery.candidate_paths) == 2_000
    assert time.perf_counter() - started < 1.0
    assert not (tmp_path / "operation_journal.jsonl").exists()
    assert not (tmp_path / "image_identity_correction_checkpoint.json").exists()


def test_read_only_preview_shows_exact_held_change_without_writing(
    tmp_path, monkeypatch,
):
    knowledge, canonical = _knowledge(tmp_path)
    image = _image(tmp_path)
    record = _save_record(
        image,
        values=("azure eyes",),
        identities={"azure eyes": canonical.id},
    )
    before = record.sidecar_path.read_bytes()
    service = _service(tmp_path, knowledge)
    monkeypatch.setattr(service, "_writable", lambda _path: False)

    preview = service.preview((image,))

    assert preview.count("read_only") == 1
    assert preview.will_change == 0
    assert preview.items[0].changes
    assert preview.items[0].after["sdxl_tags"] == ["bright blue eyes"]
    assert record.sidecar_path.read_bytes() == before
