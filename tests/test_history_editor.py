"""Synthetic shared-editor persistence with explicitly admitted saved history."""
from contextlib import contextmanager
from dataclasses import replace
from types import SimpleNamespace

import pytest


@pytest.fixture
def editor_history(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from core import AppSettings, CharacterDatabase, ImageRecord, TagDatabase
    from core.history_versions import HistoryScope, HistoryStore
    from core.image_knowledge_history import ImageKnowledgeHistory
    from qt_app import image_data_editor as module

    source = tmp_path / "source"
    source.mkdir()
    image = source / "synthetic.png"
    image.write_bytes(b"synthetic identity; no image pixels")
    service = ImageKnowledgeHistory(HistoryStore(HistoryScope(
        "synthetic-zone", "synthetic-library", tmp_path / "private", source,
        tmp_path / "private" / "history", source_zone_root=source)))
    context = service.context(image, operation_kind="manual_edit", producer="synthetic-editor")
    record = ImageRecord(image, history_context=context)
    record.annotation.plain_language = ["Original description."]
    record.save_sidecar(force=True)
    knowledge = TagDatabase(tmp_path / "tags.json")
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    monkeypatch.setattr(module, "CATEGORIES_PATH", tmp_path / "categories.json")
    editor = module.ImageDataEditor(record, knowledge=knowledge, characters=characters,
        settings=AppSettings(), allow_ai=False, image_knowledge_only=True)
    monkeypatch.setattr(module.QMessageBox, "critical", lambda *a, **k: None)
    monkeypatch.setattr(module.QMessageBox, "warning", lambda *a, **k: None)
    yield SimpleNamespace(editor=editor, context=context, service=service, module=module,
        image=image, tmp=tmp_path)
    editor._confirm_discard = lambda: True
    editor.close()
    QApplication.instance().processEvents()


def test_editor_save_and_noop_use_the_supplied_history_context(editor_history):
    rig = editor_history
    editor = rig.editor
    old = rig.service.store.current_head(rig.context.entity)
    editor.prose.setPlainText("Saved editor description.")
    assert editor._save_record()
    new = rig.service.store.current_head(rig.context.entity)
    assert new.version_id != old.version_id
    assert new.operation_id == rig.context.operation_id
    assert new.producer == "synthetic-editor"
    assert editor._save_record()
    assert rig.service.store.current_head(rig.context.entity) == new


@pytest.mark.parametrize("route", ["ai", "recovery"])
def test_refreshed_record_retains_editor_operation_before_next_save(editor_history, route):
    from core import ImageRecord
    rig = editor_history
    fresh = ImageRecord(rig.image)
    if route == "ai":
        rig.editor.refresh_ai_evidence(fresh)
    else:
        rig.editor._adopt_recovered_record(fresh)
    assert rig.editor.record is fresh and fresh.history_context is rig.context
    rig.editor.prose.setPlainText("Saved after refreshed reader.")
    assert rig.editor._save_record()
    assert rig.service.store.current_head(rig.context.entity).operation_id == rig.context.operation_id


@pytest.mark.parametrize("route", ["ai", "recovery"])
def test_other_image_cannot_replace_admitted_editor_state(editor_history, route):
    from core import ImageRecord
    rig = editor_history
    original = rig.editor.record
    rig.editor.prose.setPlainText("Keep this pending draft.")
    foreign = ImageRecord(rig.tmp / "other.png", auto_load=False)
    with pytest.raises(ValueError, match="another image"):
        (rig.editor.refresh_ai_evidence if route == "ai" else rig.editor._adopt_recovered_record)(foreign)
    assert rig.editor.record is original
    assert rig.editor.prose.toPlainText() == "Keep this pending draft."
    assert foreign.history_context is None


def test_stale_editor_recovery_captures_merge_in_private_store(editor_history, monkeypatch):
    from core import ImageRecord
    rig = editor_history
    rig.editor.prose.setPlainText("Manual description.")
    concurrent = ImageRecord(rig.image)
    concurrent.annotation.extra_fields["unrelated_future_fact"] = {"retain": True}
    concurrent.save_sidecar(force=True)
    prior = rig.service.store.current_head(rig.context.entity)

    class ApplyRecovery:
        APPLY = 1
        DISCARD_LOCAL = 2
        def __init__(self, plan, parent):
            assert not plan.conflicts
        def exec(self): return self.APPLY
        def choices(self): return {}

    monkeypatch.setattr(rig.module, "ImageRecordRecoveryDialog", ApplyRecovery)
    assert rig.editor._save_record()
    assert rig.editor.record.history_context is rig.context
    assert rig.service.store.current_head(rig.context.entity).version_id != prior.version_id
    saved = ImageRecord(rig.image)
    assert saved.caption == ["Manual description."]
    assert saved.annotation.extra_fields["unrelated_future_fact"] == {"retain": True}
    manifests = list((rig.service.store.scope.history_root / "recovery").glob("*/recovery.json"))
    assert len(manifests) == 1
    assert not (rig.image.parent / ".tagmanager-backups").exists()


def test_revoked_admission_preserves_saved_bytes_and_editor_draft(editor_history):
    rig = editor_history
    @contextmanager
    def retired():
        raise ValueError("History configuration changed; reopen the operation.")
        yield
    guarded = replace(rig.context, authority_guard=retired)
    rig.editor._history_context = guarded
    rig.editor.record.history_context = guarded
    before = rig.image.with_suffix(".tags.json").read_bytes()
    rig.editor.prose.setPlainText("Pending after retirement.")
    assert not rig.editor._save_record()
    assert rig.image.with_suffix(".tags.json").read_bytes() == before
    assert rig.editor.prose.toPlainText() == "Pending after retirement."
    assert "configuration changed" in rig.editor.save_status.text().lower()


def test_written_record_with_interrupted_history_is_held_for_recovery(editor_history, monkeypatch):
    from core import ImageRecord
    rig = editor_history
    original_commit = rig.service.store.commit
    def interrupted(intent):
        raise OSError("Synthetic journal completion interruption")
    monkeypatch.setattr(rig.service.store, "commit", interrupted)
    rig.editor.prose.setPlainText("Written before journal interruption.")
    assert not rig.editor._save_record()
    assert ImageRecord(rig.image).caption == ["Written before journal interruption."]
    assert "may already be saved" in rig.editor.save_status.text()
    assert not rig.editor.save_button.isEnabled()
    assert rig.editor.save_button.text() == "Recovery Required"
    assert rig.editor.pending_status.text() == "Recovery required"
    journal = rig.service.store.journal.path.read_bytes()
    assert not rig.editor._save_record()
    assert "may already be saved" in rig.editor.save_status.text()
    assert rig.service.store.journal.path.read_bytes() == journal
    monkeypatch.setattr(rig.service.store, "commit", original_commit)
    rig.editor._recovery_service.recover_pending(rig.image)
    assert not rig.service.store.has_pending(rig.context.entity)
    assert rig.service.store.current_head(rig.context.entity).operation_id == rig.context.operation_id
