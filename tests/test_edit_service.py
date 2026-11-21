from __future__ import annotations

from core import ChangeRecord, ImageAnnotation, ImageRecord, TagDatabase, TagEditService


def _record(
    tmp_path,
    *,
    tags: tuple[str, ...] = (),
    absent: tuple[str, ...] = (),
    excluded: tuple[str, ...] = (),
    rejected: tuple[str, ...] = (),
) -> str:
    image_path = tmp_path / "image.png"
    image_path.write_bytes(b"synthetic image")
    record = ImageRecord(image_path)
    record.annotation = ImageAnnotation(image_path.name, sdxl_tags=list(tags))
    record.annotation.confirmed_absent = list(absent)
    record.annotation.export_excluded = list(excluded)
    record.annotation.source["rejected_tags"] = list(rejected)
    record.modified = True
    record.save_sidecar(force=True)
    return str(image_path)


def _load(image_path: str) -> ImageRecord:
    record = ImageRecord(image_path)
    record.load()
    return record


def _knowledge(tmp_path, *values):
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value in values:
        knowledge.add_known_tag(value,category="uncategorized")
    knowledge.save()
    return knowledge


def test_apply_keeps_distinct_decision_states_coherent(tmp_path) -> None:
    image_path = _record(
        tmp_path,
        tags=("red shirt", "blue hair"),
        absent=("green eyes", "new tag"),
        excluded=("red shirt", "orphan"),
        rejected=("new tag", "noise"),
    )
    service = TagEditService(
        tmp_path / "history.json",
        _knowledge(
            tmp_path,
            "red shirt","blue hair","green eyes","new tag","azure hair",
        ),
    )

    change = service.apply(
        image_path,
        add=("new tag",),
        remove=("red shirt",),
        replacements={"blue hair": "azure hair"},
        reject=("bad",),
        reason="test edit",
    )

    record = _load(image_path)
    assert record.annotation.sdxl_tags == ["azure hair", "new tag"]
    assert record.annotation.confirmed_absent == ["green eyes"]
    assert record.annotation.export_excluded == []
    assert record.annotation.source["rejected_tags"] == ["noise", "bad"]

    assert change.before_confirmed_absent == ["green eyes", "new tag"]
    assert change.after_confirmed_absent == ["green eyes"]
    assert change.before_export_excluded == ["red shirt", "orphan"]
    assert change.after_export_excluded == []

    operation = service.journal.latest(kind="tag_edit")
    assert operation is not None
    before = service.journal.load_snapshot(operation.changes[0]["before"])
    after = service.journal.load_snapshot(operation.changes[0]["after"])
    assert before["confirmed_absent"] == ["green eyes", "new tag"]
    assert before["export_excluded"] == ["red shirt", "orphan"]
    assert after["confirmed_absent"] == ["green eyes"]
    assert after["export_excluded"] == []


def test_replacement_carries_export_exclusion_to_new_tag(tmp_path) -> None:
    image_path = _record(
        tmp_path,
        tags=("red shirt",),
        excluded=("red shirt",),
    )
    service = TagEditService(
        tmp_path / "history.json",
        _knowledge(tmp_path,"red shirt","blue shirt"),
    )

    service.apply(
        image_path,
        replacements={"red shirt": "blue shirt"},
        reason="rename confirmed fact",
    )

    record = _load(image_path)
    assert record.annotation.sdxl_tags == ["blue shirt"]
    assert record.annotation.export_excluded == ["blue shirt"]


def test_restore_recovers_all_modern_decision_states(tmp_path) -> None:
    image_path = _record(
        tmp_path,
        tags=("red shirt", "blue hair"),
        absent=("green eyes",),
        excluded=("red shirt",),
        rejected=("noise",),
    )
    service = TagEditService(
        tmp_path / "history.json",
        _knowledge(
            tmp_path,
            "red shirt","blue hair","green eyes","new tag","azure hair",
        ),
    )
    change = service.apply(
        image_path,
        add=("new tag",),
        remove=("red shirt",),
        replacements={"blue hair": "azure hair"},
        reject=("bad",),
        reason="test edit",
    )

    service.restore(change)

    record = _load(image_path)
    assert record.annotation.sdxl_tags == ["red shirt", "blue hair"]
    assert record.annotation.confirmed_absent == ["green eyes"]
    assert record.annotation.export_excluded == ["red shirt"]
    assert record.annotation.source["rejected_tags"] == ["noise"]


def test_restore_from_legacy_change_preserves_unrecorded_decisions(tmp_path) -> None:
    image_path = _record(
        tmp_path,
        tags=("current tag",),
        absent=("current absent",),
        excluded=("current tag",),
        rejected=("current reject",),
    )
    service = TagEditService(tmp_path / "history.json")
    legacy_change = ChangeRecord(
        image=image_path,
        before=["old tag"],
        after=["current tag"],
        reason="legacy edit",
        timestamp="2026-07-26T00:00:00+00:00",
        before_rejected=["old reject"],
        after_rejected=["current reject"],
    )

    service.restore(legacy_change)

    record = _load(image_path)
    assert record.annotation.sdxl_tags == ["old tag"]
    assert record.annotation.source["rejected_tags"] == ["old reject"]
    assert record.annotation.confirmed_absent == ["current absent"]
    assert record.annotation.export_excluded == ["current tag"]
