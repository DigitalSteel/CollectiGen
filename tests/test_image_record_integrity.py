from __future__ import annotations

import json

import pytest
from PIL import Image, PngImagePlugin

import core.image_record as image_record_module
from core import ImageRecordStaleWriteError
from core.annotation import GenerationRecord, ImageAnnotation
from core.image_record import ImageRecord


def test_reading_image_record_does_not_create_sidecar(tmp_path):
    image = tmp_path / "synthetic.jpg"
    Image.new("RGB", (8, 8)).save(image)
    original = image.read_bytes()

    record = ImageRecord(image)

    assert record.annotation.generation_records == []
    assert not record.sidecar_path.exists()
    assert image.read_bytes() == original


def test_normal_sidecar_save_preserves_generation_metadata(tmp_path):
    image = tmp_path / "synthetic.png"
    parameters = "synthetic landscape\nSteps: 8, Seed: 42"
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("parameters", parameters)
    Image.new("RGB", (8, 8)).save(image, pnginfo=metadata)
    original = image.read_bytes()

    record = ImageRecord(image)
    generation = GenerationRecord(generator_name="synthetic", seed=42, extras={"fixture": "preserved"})
    record.annotation.generation_records = [generation]
    record.modified = True
    assert record.save_sidecar()

    reopened = ImageRecord(image)
    reopened.annotation.plain_language = ["new caption"]
    reopened.modified = True
    assert reopened.save_sidecar()

    saved = ImageRecord(image)
    assert saved.annotation.plain_language == ["new caption"]
    assert [item.to_dict() for item in saved.annotation.generation_records] == [generation.to_dict()]
    assert image.read_bytes() == original
    with Image.open(image) as embedded:
        assert embedded.info["parameters"] == parameters


def _history_context(tmp_path, image):
    from core.history_versions import HistoryScope, HistoryStore
    from core.image_knowledge_history import ImageKnowledgeHistory
    store = HistoryStore(HistoryScope("synthetic", "test", tmp_path.parent, tmp_path, tmp_path.parent / (tmp_path.name + "-history")))
    return ImageKnowledgeHistory(store).context(image)


def test_opt_in_history_records_create_and_semantic_noop(tmp_path):
    image = _image(tmp_path)
    context = _history_context(tmp_path, image)
    record = ImageRecord(image, history_context=context)
    assert record.create_sidecar()
    versions = context.store.query(context.entity).versions
    assert len(versions) == 2
    assert context.store.payload(context.entity, versions[-1].snapshot) is None
    original = record.sidecar_path.read_bytes()
    assert record.save_sidecar(force=True) is False
    assert record.sidecar_path.read_bytes() == original
    assert context.store.query(context.entity).versions == versions


def test_history_failure_before_write_preserves_current(tmp_path, monkeypatch):
    record = _saved_record(tmp_path)
    context = _history_context(tmp_path, record.image_path)
    record.history_context = context
    before = record.sidecar_path.read_bytes()
    original_append = context.store.journal._append

    def fail_prepare(event):
        if event.get("event") == "prepare":
            raise OSError("synthetic prepare failure")
        original_append(event)

    monkeypatch.setattr(context.store.journal, "_append", fail_prepare)
    record.annotation.plain_language = ["pending"]
    with pytest.raises(OSError, match="prepare failure"):
        record.save_sidecar(force=True)
    assert record.sidecar_path.read_bytes() == before


def test_history_failure_after_write_retains_recoverable_exact_state(tmp_path, monkeypatch):
    from core.history_versions import HistoryError, HistoryStore
    record = _saved_record(tmp_path)
    context = _history_context(tmp_path, record.image_path)
    record.history_context = context
    original_append = context.store.journal._append

    def fail_commit(event):
        if event.get("event") == "version" and event.get("origin") == "save":
            raise OSError("synthetic commit failure")
        original_append(event)

    monkeypatch.setattr(context.store.journal, "_append", fail_commit)
    record.annotation.plain_language = ["saved but interrupted"]
    with pytest.raises(HistoryError, match="was written"):
        record.save_sidecar(force=True)
    assert ImageRecord(record.image_path).caption == ["saved but interrupted"]
    restarted = HistoryStore(context.store.scope)
    assert len(restarted.reconcile(context.entity)) == 1
    latest = restarted.query(context.entity).versions[0]
    assert restarted.payload(context.entity, latest.snapshot) == record.sidecar_path.read_bytes()


def test_external_writer_during_capture_is_preserved(tmp_path, monkeypatch):
    record = _saved_record(tmp_path)
    context = _history_context(tmp_path, record.image_path)
    record.history_context = context
    prepare = context.store.prepare
    competing = b'{"newer_external":"retain exact"}\n'

    def external_change(*args, **kwargs):
        intent = prepare(*args, **kwargs)
        record.sidecar_path.write_bytes(competing)
        return intent

    monkeypatch.setattr(context.store, "prepare", external_change)
    record.annotation.plain_language = ["pending"]
    with pytest.raises(ImageRecordStaleWriteError, match="competing"):
        record.save_sidecar(force=True)
    assert record.sidecar_path.read_bytes() == competing


def _image(tmp_path, name="integrity.png"):
    image = tmp_path / name
    image.write_bytes(b"synthetic image")
    return image


def _saved_record(tmp_path, name="integrity.png"):
    record = ImageRecord(_image(tmp_path, name))
    record.annotation.sdxl_tags = ["initial authority"]
    record.modified = True
    record.save_sidecar(force=True)
    return record


def test_save_sidecar_preserves_a_concurrent_change_after_record_load(tmp_path):
    local = _saved_record(tmp_path)
    competing = ImageRecord(local.image_path)
    competing.annotation.sdxl_tags = ["newer shared authority"]
    competing.modified = True
    competing.save_sidecar(force=True)
    competing_bytes = local.sidecar_path.read_bytes()

    local.annotation.sdxl_tags = ["stale local edit"]
    local.modified = True

    with pytest.raises(ImageRecordStaleWriteError, match="newer sidecar was preserved"):
        local.save_sidecar(force=True)

    assert local.sidecar_path.read_bytes() == competing_bytes
    assert ImageRecord(local.image_path).annotation.sdxl_tags == [
        "newer shared authority"
    ]


def test_save_sidecar_never_replaces_authority_that_appears_after_load(tmp_path):
    image = _image(tmp_path, "appeared.png")
    local = ImageRecord(image)
    competing = ImageAnnotation(image.name, sdxl_tags=["appeared authority"])
    local.sidecar_path.write_text(
        json.dumps(competing.to_dict(), indent=2) + "\n", encoding="utf-8"
    )
    competing_bytes = local.sidecar_path.read_bytes()
    local.annotation.sdxl_tags = ["stale new record"]
    local.modified = True

    with pytest.raises(ImageRecordStaleWriteError, match="newer sidecar was preserved"):
        local.save_sidecar(force=True)

    assert local.sidecar_path.read_bytes() == competing_bytes


def test_save_sidecar_checks_again_after_storage_readiness(tmp_path, monkeypatch):
    local = _saved_record(tmp_path, "readiness-race.png")
    original_readiness = local._assert_storage_write_ready
    competing = ImageAnnotation(
        local.image_path.name, sdxl_tags=["change during readiness check"]
    )

    def change_during_readiness():
        original_readiness()
        local.sidecar_path.write_text(
            json.dumps(competing.to_dict(), indent=2) + "\n", encoding="utf-8"
        )

    monkeypatch.setattr(local, "_assert_storage_write_ready", change_during_readiness)
    local.annotation.sdxl_tags = ["stale local edit"]
    local.modified = True

    with pytest.raises(ImageRecordStaleWriteError):
        local.save_sidecar(force=True)

    assert ImageRecord(local.image_path).annotation.sdxl_tags == [
        "change during readiness check"
    ]


def test_new_sidecar_publication_refuses_a_writer_after_the_final_check(
    tmp_path, monkeypatch
):
    image = _image(tmp_path, "publication-race.png")
    local = ImageRecord(image)
    local.annotation.sdxl_tags = ["local new record"]
    local.modified = True
    competing = ImageAnnotation(image.name, sdxl_tags=["publication winner"])
    original_create = image_record_module._atomic_create_text

    def publish_competing_first(path, value):
        path.write_text(
            json.dumps(competing.to_dict(), indent=2) + "\n", encoding="utf-8"
        )
        original_create(path, value)

    monkeypatch.setattr(
        image_record_module, "_atomic_create_text", publish_competing_first
    )

    with pytest.raises(ImageRecordStaleWriteError, match="appeared while"):
        local.save_sidecar(force=True)

    assert ImageRecord(image).annotation.sdxl_tags == ["publication winner"]


def test_save_sidecar_verifies_exact_persisted_bytes(tmp_path, monkeypatch):
    local = _saved_record(tmp_path, "readback.png")
    competing = ImageAnnotation(
        local.image_path.name, sdxl_tags=["post-write competing authority"]
    )

    def replace_with_competing(path, _value):
        path.write_text(
            json.dumps(competing.to_dict(), indent=2) + "\n", encoding="utf-8"
        )

    monkeypatch.setattr(image_record_module, "_atomic_write_text", replace_with_competing)
    local.annotation.sdxl_tags = ["local edit"]
    local.modified = True

    with pytest.raises(RuntimeError, match="read-back verification"):
        local.save_sidecar(force=True)

    assert ImageRecord(local.image_path).annotation.sdxl_tags == [
        "post-write competing authority"
    ]


def test_successful_sidecar_save_refreshes_the_next_write_baseline(tmp_path):
    record = _saved_record(tmp_path, "repeat.png")
    record.annotation.sdxl_tags.append("first edit")
    record.modified = True
    record.save_sidecar(force=True)
    record.annotation.sdxl_tags.append("second edit")
    record.modified = True

    record.save_sidecar(force=True)

    assert ImageRecord(record.image_path).annotation.sdxl_tags == [
        "initial authority",
        "first edit",
        "second edit",
    ]
