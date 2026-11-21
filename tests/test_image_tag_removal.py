from __future__ import annotations

from core import (
    ImageRecord,
    ImageTagRemovalService,
    OperationJournal,
    TagDatabase,
)


def _knowledge(tmp_path):
    knowledge = TagDatabase(tmp_path / "tags.json")
    target = knowledge.add_known_tag("blue eyes", category="appearance")
    target.aliases = ["azure eyes"]
    other = knowledge.add_known_tag("smile", category="expression")
    knowledge.save()
    return knowledge, target, other


def _image(tmp_path, name, knowledge, target, other):
    image = tmp_path / name
    image.write_bytes(b"image bytes")
    image.with_suffix(".txt").write_text("blue eyes, smile", encoding="utf-8")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["azure eyes", other.display]
    record.annotation.global_tags["other"] = ["blue eyes"]
    record.annotation.source["raw_test_evidence"] = {
        "observed": "blue eyes",
        "kind": "exact raw evidence",
    }
    record.annotation.tag_identities = {
        "azure eyes": target.id,
        "blue eyes": target.id,
        "smile": other.id,
    }
    record.modified = True
    record.save_sidecar(force=True, knowledge=knowledge)
    return image


def test_remove_everywhere_changes_only_reviewed_image_knowledge_and_is_undoable(tmp_path):
    knowledge, target, other = _knowledge(tmp_path)
    first = _image(tmp_path, "first.png", knowledge, target, other)
    second = _image(tmp_path, "second.png", knowledge, target, other)
    captions = {path: path.with_suffix(".txt").read_bytes() for path in (first, second)}
    images = {path: path.read_bytes() for path in (first, second)}
    service = ImageTagRemovalService(
        knowledge,
        OperationJournal(tmp_path / "operation_journal.jsonl"),
    )

    preview = service.preview((first, second), (target.id,))

    assert preview.ready
    assert preview.will_remove == 2
    assert preview.removable_facts == 4
    result = service.apply(preview)
    assert result.complete and result.changed == 2
    assert target.id in knowledge.tags
    for path in (first, second):
        restored = ImageRecord(path)
        assert restored.annotation.all_structured_tags() == [other.display]
        assert restored.annotation.tag_identities == {"smile": other.id}
        assert restored.annotation.source["raw_test_evidence"]["observed"] == "blue eyes"
        assert path.with_suffix(".txt").read_bytes() == captions[path]
        assert path.read_bytes() == images[path]

    undone = service.undo(result.operation_id)
    assert undone.complete and undone.changed == 2
    for path in (first, second):
        restored = ImageRecord(path)
        assert set(restored.annotation.all_structured_tags()) == {
            "azure eyes",
            "blue eyes",
            other.display,
        }
        assert restored.annotation.tag_identities["azure eyes"] == target.id
        assert restored.annotation.tag_identities["blue eyes"] == target.id


def test_remove_everywhere_refuses_system_knowledge_completion_after_stale_image(tmp_path):
    knowledge, target, other = _knowledge(tmp_path)
    image = _image(tmp_path, "stale.png", knowledge, target, other)
    service = ImageTagRemovalService(
        knowledge,
        OperationJournal(tmp_path / "operation_journal.jsonl"),
    )
    preview = service.preview((image,), (target.id,))
    record = ImageRecord(image)
    record.annotation.plain_language.append("A newer reviewed description.")
    record.modified = True
    record.save_sidecar(force=True, knowledge=knowledge)

    result = service.apply(preview)

    assert not result.complete
    assert result.stale == 1
    assert target.id in knowledge.tags
    assert "blue eyes" in ImageRecord(image).annotation.all_structured_tags()


def test_remove_everywhere_can_continue_after_uncertain_candidate_is_confirmed_absent(tmp_path):
    knowledge, target, other = _knowledge(tmp_path)
    image = tmp_path / "already-absent.png"
    image.write_bytes(b"image bytes")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = [other.display]
    record.annotation.tag_identities = {"smile": other.id}
    record.modified = True
    record.save_sidecar(force=True, knowledge=knowledge)
    service = ImageTagRemovalService(
        knowledge,
        OperationJournal(tmp_path / "operation_journal.jsonl"),
    )

    preview = service.preview((image,), (target.id,))

    assert preview.ready
    assert preview.will_remove == 0
    assert preview.already_absent == 1
    result = service.apply(preview)
    assert result.complete
    assert result.already_absent == 1
    assert target.id in knowledge.tags
