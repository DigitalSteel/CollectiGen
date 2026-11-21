from __future__ import annotations

import gc
import json
from pathlib import Path
from math import ceil
from statistics import median
from time import perf_counter, sleep
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QDialog

from core import (
    CharacterDatabase,
    ImageAnnotation,
    ImageRecord,
    ImageRecordEditSnapshot,
    ImageRecordRecoveryService,
    TagDatabase,
    TagRecord,
)
from qt_app.ingest_page import IngestPage
from qt_app.dataset_page import DatasetPage


def _p95(values):
    return sorted(values)[max(0, ceil(len(values) * 0.95) - 1)]


def test_dataset_review_queue_uses_the_background_editor_loader(tmp_path,monkeypatch):
    image=tmp_path/"queued.png"; image.write_bytes(b"image")
    queued=Mock()
    page=SimpleNamespace(
        _editor_queue=[image],_editor_queue_index=0,
        _batch_conflict_context={},_queue_data_editor_load=queued,
        _advance_editor_queue=Mock(),
    )
    monkeypatch.setattr(
        "qt_app.dataset_page.ImageRecord",
        Mock(side_effect=AssertionError("queue opened a record on the UI thread")),
    )

    DatasetPage._show_editor_queue(page)

    queued.assert_called_once_with(image,queue=True)


def test_dataset_delayed_editor_result_is_discarded_after_view_changes():
    page=SimpleNamespace(
        _editor_load_generation=4,_editor_load_task=object(),header=Mock(),
        _editor_request_current=Mock(return_value=False),
        _run_data_editor_dialog=Mock(),_run_editor_queue_dialog=Mock(),
    )

    DatasetPage._gallery_editor_loaded(
        page,(4,Path("old.png"),False,-1,(object(),),Mock(),None,None,None),
    )

    page._run_data_editor_dialog.assert_not_called()
    page._run_editor_queue_dialog.assert_not_called()


def _editor(monkeypatch, tmp_path, *, tags=(), initial_tab_index=0, legacy_tags=(), before_open=None):
    import qt_app.image_data_editor as editor_module

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    image = tmp_path / "sample.png"
    image.write_bytes(b"synthetic image")
    knowledge = TagDatabase(tmp_path / "tags.json")
    for tag in tags:
        knowledge.add_known_tag(tag, category="uncategorized")
    knowledge.save()
    record = ImageRecord(image)
    record.annotation.sdxl_tags = list(tags)
    record.modified = True
    record.save(knowledge=knowledge)
    if legacy_tags:
        payload=json.loads(record.sidecar_path.read_text(encoding="utf-8"))
        payload["sdxl_tags"].extend(legacy_tags)
        record.sidecar_path.write_text(json.dumps(payload),encoding="utf-8")
        record=ImageRecord(image)
        record.load()
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    if before_open is not None:
        before_open(record)
    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
        preview_image=QImage(1, 1, QImage.Format_RGB32),
        queue_count=2,
        initial_tab_index=initial_tab_index,
    )
    return app, editor_module, editor


def _register_editor_tags(editor, values):
    for value in values:
        editor.knowledge.add_known_tag(value, category="uncategorized")
    editor.knowledge.save()
    resolution = editor._identity_service.require_existing(values)
    editor._remember_identity_resolution(resolution)


def test_metadata_preview_discloses_xmp_portability_replacements(monkeypatch):
    import qt_app.image_data_editor as editor_module

    messages=[]

    class SyntheticService:
        def __init__(self, *_args, **_kwargs):
            pass

        @staticmethod
        def preview(*_args, **_kwargs):
            difference=SimpleNamespace(
                will_write=True,added_tags=["blue fur"],removed_tags=[],
                added_descriptions=["A fox stands nearby."],
                removed_descriptions=[],order_changed=False,
            )
            return SimpleNamespace(
                errors=[],metadata_portability_replacements=2,
                difference=lambda _target:difference,
            )

        @staticmethod
        def apply(*_args, **_kwargs):
            return SimpleNamespace(errors=[])

    class SyntheticMessageBox:
        Question=1
        Yes=2
        No=4

        def __init__(self, *_args):
            pass

        def setWindowTitle(self, _value):
            pass

        def setIcon(self, _value):
            pass

        def setText(self, value):
            messages.append(value)

        def setDetailedText(self, _value):
            pass

        def setStandardButtons(self, _value):
            pass

        def setDefaultButton(self, _value):
            pass

        def button(self, _value):
            return SimpleNamespace(setText=lambda _text: None)

        def exec(self):
            return self.Yes

    monkeypatch.setattr(
        editor_module,"ImageKnowledgeReconciliationService",SyntheticService,
    )
    monkeypatch.setattr(editor_module,"QMessageBox",SyntheticMessageBox)

    assert editor_module.reconcile_embedded_with_preview(
        None,SimpleNamespace(image_path=Path("synthetic.png")),object(),
    )
    assert "replace 2 unsupported control characters" in messages[0]
    assert "exact Image Knowledge remains unchanged" in messages[0]


def test_edit_snapshot_distinguishes_noop_edits_and_external_changes(tmp_path):
    image = tmp_path / "snapshot.png"
    image.write_bytes(b"synthetic image")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["blue eyes"]
    record.modified = True
    record.save()
    snapshot = ImageRecordEditSnapshot.capture(record)

    unchanged = snapshot.assess(record)
    assert not unchanged.changed
    assert not unchanged.stale

    record.annotation.sdxl_tags.append("smile")
    edited = snapshot.assess(record)
    assert edited.changed
    assert not edited.stale

    record.sidecar_path.write_text("newer external content", encoding="utf-8")
    stale = snapshot.assess(record)
    assert stale.changed
    assert stale.stale_sidecar
    assert not stale.stale_caption


@pytest.mark.parametrize("sidecar_exists", [False, True])
def test_edit_snapshot_retains_loaded_version_when_disk_changes_before_capture(
    tmp_path, sidecar_exists,
):
    image = tmp_path / "prefetched.png"
    image.write_bytes(b"synthetic image")
    record = ImageRecord(image)
    if sidecar_exists:
        record.save_sidecar(force=True)
    loaded_fingerprint = dict(record._loaded_sidecar_fingerprint)
    original = record.annotation.to_dict()
    current = ImageRecord(image)
    current.set_caption("Newer saved description.")
    current.save_sidecar()

    snapshot = ImageRecordEditSnapshot.capture(record)

    assert snapshot.annotation == original
    assert snapshot.sidecar_fingerprint == loaded_fingerprint
    assert snapshot.assess(record).stale_sidecar
    assert not snapshot.assess(record).changed
    record.load(force=True)
    assert snapshot.sidecar_fingerprint == loaded_fingerprint
    assert not ImageRecordEditSnapshot.capture(record).assess(record).stale


@pytest.mark.parametrize("change_timing", ["before_open", "during_save"])
@pytest.mark.parametrize("recovery_action", ["apply", "keep_editing", "change_again"])
def test_prepare_image_recovers_newer_authority_before_launching(
    monkeypatch, tmp_path, change_timing, recovery_action,
):
    external_bytes = []

    def write_newer(record):
        current = ImageRecord(record.image_path)
        current.annotation.source["synthetic_refresh"] = {"raw": "exact saved evidence"}
        current.save_sidecar(force=True)
        external_bytes.append(current.sidecar_path.read_bytes())

    app, editor_module, editor = _editor(
        monkeypatch, tmp_path, tags=("blue eyes",),
        before_open=write_newer if change_timing == "before_open" else None,
    )
    editor.image_knowledge_only = True
    editor.prose.setPlainText("My staged description.")
    original = editor.record.annotation.to_dict()
    original_fingerprint = dict(editor.record._loaded_sidecar_fingerprint)
    image_bytes = editor.record.image_path.read_bytes()
    caption_bytes = editor.record.caption_path.read_bytes()
    knowledge_bytes = (tmp_path / "tags.json").read_bytes()
    launched = []
    plans = []
    options = editor_module.PreparationOptions()

    def on_launch(request):
        assert request is options
        assert not editor.has_unsaved_changes()
        saved = ImageRecord(editor.record.image_path)
        assert saved.annotation.plain_language == ["My staged description."]
        assert saved.annotation.source["synthetic_refresh"] == {"raw": "exact saved evidence"}
        launched.append(request)

    editor.preparation_requested.connect(on_launch)
    if change_timing == "during_save":
        save = editor.record.save

        def save_after_change(**kwargs):
            write_newer(editor.record)
            return save(**kwargs)

        monkeypatch.setattr(editor.record, "save", save_after_change)

    class ReviewRecovery:
        APPLY = QDialog.Accepted
        DISCARD_LOCAL = 2

        def __init__(self, plan, _parent):
            plans.append(plan)
            assert not plan.conflicts and plan.sidecar_changed
            assert plan.base_annotation == editor._edit_snapshot.annotation

        def exec(self):
            if recovery_action == "change_again":
                current = ImageRecord(editor.record.image_path)
                current.annotation.source["second_writer"] = "preserve this too"
                current.save_sidecar(force=True)
                external_bytes.append(current.sidecar_path.read_bytes())
            return QDialog.Rejected if recovery_action == "keep_editing" else self.APPLY

        def choices(self):
            return {}

    monkeypatch.setattr(editor_module, "ImageRecordRecoveryDialog", ReviewRecovery)
    monkeypatch.setattr(editor_module.QMessageBox, "question", Mock(return_value=editor_module.QMessageBox.Save))
    critical = Mock()
    monkeypatch.setattr(editor_module.QMessageBox, "critical", critical)
    monkeypatch.setattr(editor_module.QMessageBox, "warning", Mock())
    try:
        editor.resize(1600, 900)
        editor._request_preparation(options)
        assert len(plans) == 1
        critical.assert_not_called()
        assert editor.record.image_path.read_bytes() == image_bytes
        assert editor.record.caption_path.read_bytes() == caption_bytes
        assert (tmp_path / "tags.json").read_bytes() == knowledge_bytes
        if recovery_action == "apply":
            assert launched == [options]
            assert editor.persisted_changes
            manifests = list(tmp_path.glob(".tagmanager-backups/image-record-recovery/*/recovery.json"))
            assert len(manifests) == 1
        else:
            assert not launched and not getattr(editor, "_ai_busy", False)
            assert not editor.persisted_changes and editor.has_unsaved_changes()
            assert editor.prose.toPlainText() == "My staged description."
            assert editor.record.annotation.to_dict() == original
            assert editor.record._loaded_sidecar_fingerprint == original_fingerprint
            assert editor.record.sidecar_path.read_bytes() == external_bytes[-1]
    finally:
        QDialog.done(editor, QDialog.Rejected)
        app.processEvents()


def test_prepare_image_does_not_retry_recovery_after_partial_save(monkeypatch, tmp_path):
    app, editor_module, editor = _editor(monkeypatch, tmp_path, tags=("blue eyes",))
    editor.image_knowledge_only = True
    editor.prose.setPlainText("My staged description.")
    original_fingerprint = dict(editor.record._loaded_sidecar_fingerprint)
    newest_bytes = []
    launched = []
    editor.preparation_requested.connect(launched.append)

    def partially_saved(**_kwargs):
        editor.record.save_sidecar(force=True, knowledge=editor.knowledge)
        current = ImageRecord(editor.record.image_path)
        current.annotation.source["newer_writer"] = "preserve this"
        current.save_sidecar(force=True)
        newest_bytes.append(current.sidecar_path.read_bytes())
        editor.record.save_sidecar(force=True, knowledge=editor.knowledge)

    monkeypatch.setattr(editor.record, "save", partially_saved)
    recovery = Mock(side_effect=AssertionError("Do not recover a partially saved record automatically"))
    monkeypatch.setattr(editor, "_recover_stale_record", recovery)
    monkeypatch.setattr(editor_module.QMessageBox, "question", Mock(return_value=editor_module.QMessageBox.Save))
    critical = Mock()
    monkeypatch.setattr(editor_module.QMessageBox, "critical", critical)
    try:
        editor._request_preparation(editor_module.PreparationOptions())
        recovery.assert_not_called()
        critical.assert_called_once()
        assert not launched and not getattr(editor, "_ai_busy", False)
        assert editor.has_unsaved_changes()
        assert editor.record._loaded_sidecar_fingerprint != original_fingerprint
        assert editor.record.annotation.plain_language == ["My staged description."]
        assert editor.record.sidecar_path.read_bytes() == newest_bytes[0]
    finally:
        QDialog.done(editor, QDialog.Rejected)
        app.processEvents()


def test_editor_noop_save_skips_metadata_and_file_writes(monkeypatch, tmp_path):
    app, editor_module, editor = _editor(monkeypatch, tmp_path, tags=("blue eyes",))
    before_sidecar = editor.record.sidecar_path.read_bytes()
    before_caption = editor.record.caption_path.read_bytes()
    before_sidecar_stamp = editor.record.sidecar_path.stat().st_mtime_ns
    before_caption_stamp = editor.record.caption_path.stat().st_mtime_ns

    class UnexpectedMetadataSync:
        def __init__(self, *_args, **_kwargs):
            raise AssertionError("A no-op save must not probe Metadata")

    monkeypatch.setattr(editor_module, "MetadataSyncService", UnexpectedMetadataSync)
    editor.record.save = Mock(side_effect=AssertionError("A no-op save must not write"))
    try:
        timings = []
        for _ in range(15):
            started = perf_counter()
            assert editor._save_record()
            timings.append((perf_counter() - started) * 1000)
            app.processEvents()

        assert not editor.persisted_changes
        assert median(timings) < 20
        assert sorted(timings)[-1] < 50
        assert editor.record.sidecar_path.read_bytes() == before_sidecar
        assert editor.record.caption_path.read_bytes() == before_caption
        assert editor.record.sidecar_path.stat().st_mtime_ns == before_sidecar_stamp
        assert editor.record.caption_path.stat().st_mtime_ns == before_caption_stamp
    finally:
        QDialog.done(editor, QDialog.Rejected)
        app.processEvents()


def test_editor_changed_save_uses_non_forced_record_save(monkeypatch, tmp_path):
    app, editor_module, editor = _editor(monkeypatch, tmp_path, tags=("blue eyes",))

    class UnavailableMetadata:
        def __init__(self, *_args, **_kwargs):
            pass

        @staticmethod
        def is_available():
            return False

    save = Mock(return_value=True)
    editor.record.save = save
    monkeypatch.setattr(editor_module, "MetadataSyncService", UnavailableMetadata)
    _register_editor_tags(editor, ("smile",))
    editor.current_tags.add("smile")
    try:
        assert editor._save_record()
        assert editor.persisted_changes
        save.assert_called_once_with(
            character_db=editor.characters,
            knowledge=editor.knowledge,
            export_txt=True,
            force=False,
        )
    finally:
        editor.close()
        app.processEvents()


@pytest.mark.parametrize("metadata_available", (False, True))
@pytest.mark.parametrize(
    ("write_delay", "median_budget", "p95_budget"),
    ((0.0, 20.0, 50.0), (0.025, 55.0, 80.0)),
)
def test_edited_save_latency_matrix(
    monkeypatch,
    tmp_path,
    metadata_available,
    write_delay,
    median_budget,
    p95_budget,
):
    app, editor_module, editor = _editor(
        monkeypatch,
        tmp_path,
        tags=("blue eyes",),
    )

    class SyntheticMetadata:
        def __init__(self, *_args, **_kwargs):
            pass

        @staticmethod
        def is_available():
            return metadata_available

    def save_with_storage_latency(**_kwargs):
        if write_delay:
            sleep(write_delay)
        return True

    monkeypatch.setattr(editor_module, "MetadataSyncService", SyntheticMetadata)
    monkeypatch.setattr(
        editor_module,
        "reconcile_embedded_with_preview",
        lambda *_args, **_kwargs: True,
    )
    editor.record.save = Mock(side_effect=save_with_storage_latency)
    synthetic_tags=tuple(f"synthetic queue tag {index}" for index in range(12))
    _register_editor_tags(editor,synthetic_tags)
    try:
        timings = []
        for value in synthetic_tags:
            editor.current_tags.add(value)
            started = perf_counter()
            assert editor._save_record()
            timings.append((perf_counter() - started) * 1000)
            app.processEvents()

        assert editor.persisted_changes
        assert median(timings) < median_budget
        assert _p95(timings) < p95_budget
    finally:
        editor.close()
        app.processEvents()


def test_editor_write_failure_keeps_queue_and_pending_edits_open(
    monkeypatch, tmp_path
):
    app, editor_module, editor = _editor(monkeypatch, tmp_path, tags=("blue eyes",))

    class UnavailableMetadata:
        def __init__(self, *_args, **_kwargs):
            pass

        @staticmethod
        def is_available():
            return False

    monkeypatch.setattr(editor_module, "MetadataSyncService", UnavailableMetadata)
    monkeypatch.setattr(editor_module.QMessageBox, "critical", lambda *_args: None)
    editor.record.save = Mock(side_effect=OSError("synthetic write failure"))
    _register_editor_tags(editor, ("smile",))
    editor.current_tags.add("smile")
    result_before = editor.result()
    try:
        editor.save_and_next()

        assert editor.result() == result_before
        assert editor.has_unsaved_changes()
        assert not editor.save_status.isHidden()
        assert "synthetic write failure" in editor.save_status.toolTip()
        assert "synthetic write failure" in editor.save_status.text()
        assert "restore write access" not in editor.save_status.text()
    finally:
        editor.close()
        app.processEvents()


def test_editor_identity_hold_repair_and_save_preserve_pending_edits(
    monkeypatch,tmp_path,
):
    app,module,editor=_editor(
        monkeypatch,tmp_path,tags=("blue eyes",),
        legacy_tags=("legacy unlinked tag",),initial_tab_index=2,
    )
    editor.image_knowledge_only=True
    editor.prose.setPlainText("A deliberately edited synthetic portrait.")
    editor.show(); app.processEvents()
    sidecar_before=editor.record.sidecar_path.read_bytes()
    caption_before=editor.record.caption_path.read_bytes()
    image_before=editor.record.image_path.read_bytes()
    original_save=editor.record.save
    save=Mock(wraps=original_save)
    monkeypatch.setattr(editor.record,"save",save)
    try:
        editor.save_and_next()
        app.processEvents()

        save.assert_not_called()
        assert editor.isVisible()
        assert editor.has_unsaved_changes()
        assert editor.tabs.currentWidget() is editor.image_data_tab
        assert editor.identity_repair_button.hasFocus()
        assert "legacy unlinked tag" in editor.identity_repair_status.text()
        assert "Review Identity Repair" in editor.save_status.text()
        assert "restore write access" not in editor.save_status.text()
        assert editor.record.sidecar_path.read_bytes()==sidecar_before

        monkeypatch.setattr(module.QMessageBox,"question",lambda *_a:module.QMessageBox.Cancel)
        assert not editor._review_confirmed_identity_repair()
        assert editor.has_unsaved_changes()
        assert editor.knowledge.find("legacy unlinked tag") is None
        assert editor.record.sidecar_path.read_bytes()==sidecar_before

        monkeypatch.setattr(module.QMessageBox,"question",lambda *_a:module.QMessageBox.Yes)
        assert editor._review_confirmed_identity_repair()
        assert editor.record.sidecar_path.read_bytes()==sidecar_before
        assert editor.has_unsaved_changes()
        assert editor._save_record()
        reloaded=ImageRecord(editor.record.image_path)
        reloaded.load()
        assert set(reloaded.annotation.sdxl_tags)=={"blue eyes","legacy unlinked tag"}
        assert reloaded.annotation.plain_language==["A deliberately edited synthetic portrait."]
        assert reloaded.annotation.tag_identities["legacy unlinked tag"]==editor.knowledge.find("legacy unlinked tag").id
        assert editor.record.caption_path.read_bytes()==caption_before
        assert editor.record.image_path.read_bytes()==image_before
        assert not editor.has_unsaved_changes()
    finally:
        QDialog.done(editor,QDialog.Rejected)
        app.processEvents()


def test_retired_tag_replacement_is_one_undoable_staged_save(monkeypatch,tmp_path):
    app,module,editor=_editor(monkeypatch,tmp_path,tags=("old footwear","yellow shoes","blue eyes"))
    old=editor.knowledge.find("old footwear"); target=editor.knowledge.find("yellow shoes")
    editor.knowledge.tags.pop(old.id); editor.knowledge.removed_tag_ids.add(old.id)
    editor.knowledge._rebuild_lookup(); editor.image_knowledge_only=True
    before_tags=editor.current_tags.to_list(); before_ids=dict(editor._working_tag_identities)
    before_bytes=editor.record.sidecar_path.read_bytes()
    editor.prose.setPlainText("My pending description.")
    try:
        editor._refresh_tag_lists()
        assert editor.identity_repair_button.text()=="Review Retired Tags…"
        assert "retired" in editor.tabs.tabText(editor.tabs.indexOf(editor.image_data_tab))
        entry=next(item for item in editor._confirmed_identity_plan().blockers if item.stable_id==old.id)
        assert editor._stage_retired_tag_replacement(entry,(target.id,))
        assert "old footwear" not in editor.current_tags
        assert editor.record.sidecar_path.read_bytes()==before_bytes
        assert old.id in editor.knowledge.removed_tag_ids
        editor._undo_tag_change()
        assert editor.current_tags.to_list()==before_tags
        assert editor.save_status.isHidden()
        assert editor._working_tag_identities==before_ids
        assert editor.prose.toPlainText()=="My pending description."
        assert editor._stage_retired_tag_replacement(entry,(target.id,))
        assert editor._save_record()
        loaded=ImageRecord(editor.record.image_path)
        assert "old footwear" not in loaded.annotation.all_structured_tags()
        assert "old footwear" not in loaded.annotation.tag_identities
        assert old.id not in loaded.annotation.tag_identities.values()
        assert loaded.annotation.plain_language==["My pending description."]
        assert not editor.has_unsaved_changes()
    finally:
        QDialog.done(editor,QDialog.Rejected); app.processEvents()


def test_retired_tag_replacement_failure_and_cancel_keep_original(monkeypatch,tmp_path):
    app,module,editor=_editor(monkeypatch,tmp_path,tags=("old footwear","yellow shoes"))
    editor.image_knowledge_only=True
    old=editor.knowledge.find("old footwear"); target=editor.knowledge.find("yellow shoes")
    editor.knowledge.tags.pop(old.id); editor.knowledge.removed_tag_ids.add(old.id); editor.knowledge._rebuild_lookup()
    before=editor.record.annotation.to_dict(); before_bytes=editor.record.sidecar_path.read_bytes()
    try:
        entry=editor._confirmed_identity_plan().blockers[0]
        with monkeypatch.context() as patch:
            patch.setattr(editor,"_prepare_tag_additions",lambda *_a,**_k:())
            assert not editor._stage_retired_tag_replacement(entry,(target.id,))
        assert "old footwear" in editor.current_tags
        assert not editor._pending_retired_tag_replacements
        assert editor._stage_retired_tag_replacement(entry,(target.id,))
        monkeypatch.setattr(editor.record,"save",Mock(side_effect=OSError("synthetic replacement write failure")))
        monkeypatch.setattr(module.QMessageBox,"critical",lambda *_a:None)
        assert not editor._save_record()
        assert editor.record.annotation.to_dict()==before
        assert editor.record.sidecar_path.read_bytes()==before_bytes
        assert "old footwear" not in editor.current_tags
        assert editor._pending_retired_tag_replacements
    finally:
        QDialog.done(editor,QDialog.Rejected); app.processEvents()


def test_retired_replacement_preserves_scopes_and_respects_absence(monkeypatch,tmp_path):
    from core import CharacterAnnotation
    app,module,editor=_editor(monkeypatch,tmp_path,tags=("old footwear","blue eyes"))
    knowledge=editor.knowledge; record=editor.record; characters=editor.characters
    QDialog.done(editor,QDialog.Rejected)
    old=knowledge.find("old footwear")
    target=knowledge.add_known_tag("yellow shoes",category="uncategorized")
    knowledge.save()
    record.annotation.sdxl_tags=["blue eyes"]
    record.annotation.characters=[CharacterAnnotation(1,tags={"outfit":["old footwear"]})]
    record.annotation.scene={"setting":["old footwear"]}
    record.annotation.excluded=["old footwear"]
    record.annotation.confirmed_absent=["yellow shoes"]
    record.annotation.source["raw_fixture"]={"old footwear":"unchanged"}
    record.modified=True; record.save(knowledge=knowledge)
    knowledge.tags.pop(old.id); knowledge.removed_tag_ids.add(old.id); knowledge._rebuild_lookup()
    editor=module.ImageDataEditor(record,knowledge=knowledge,characters=characters,
        allow_ai=False,preview_image=QImage(1,1,QImage.Format_RGB32))
    editor.image_knowledge_only=True
    before_ids=dict(editor._working_tag_identities)
    try:
        entry=editor._confirmed_identity_plan().blockers[0]
        monkeypatch.setattr(editor,"_confirm_restore_absent_tags",lambda _values:False)
        assert not editor._stage_retired_tag_replacement(entry,(target.id,))
        assert editor._working_tag_identities==before_ids
        assert "old footwear" in editor.current_tags
        monkeypatch.setattr(editor,"_confirm_restore_absent_tags",lambda _values:True)
        assert editor._stage_retired_tag_replacement(entry,(target.id,))
        assert "yellow shoes" in editor.pending_restored_absent_tags
        editor._undo_tag_change()
        assert not editor.pending_restored_absent_tags
        assert editor._working_characters[0].tags["outfit"]==["old footwear"]
        assert editor._stage_retired_tag_replacement(entry,(target.id,))
        assert editor._save_record()
        loaded=ImageRecord(record.image_path).annotation
        assert loaded.characters[0].tags["outfit"]==["yellow shoes"]
        assert loaded.scene["setting"]==["yellow shoes"]
        assert loaded.excluded==["yellow shoes"]
        assert not loaded.confirmed_absent
        assert loaded.source["raw_fixture"]=={"old footwear":"unchanged"}
        assert old.id not in loaded.tag_identities.values()
    finally:
        QDialog.done(editor,QDialog.Rejected); app.processEvents()


def test_retired_tag_removal_clears_last_tag_without_global_restoration(monkeypatch,tmp_path):
    app,module,editor=_editor(monkeypatch,tmp_path,tags=("old footwear",))
    old=editor.knowledge.find("old footwear")
    editor.knowledge.tags.pop(old.id); editor.knowledge.removed_tag_ids.add(old.id); editor.knowledge._rebuild_lookup()
    editor.image_knowledge_only=True
    try:
        entry=editor._confirmed_identity_plan().blockers[0]
        assert editor._stage_retired_tag_replacement(entry,())
        assert not editor.current_tags.to_list()
        assert editor._save_record()
        loaded=ImageRecord(editor.record.image_path).annotation
        assert not loaded.all_structured_tags() and not loaded.tag_identities
        assert old.id in editor.knowledge.removed_tag_ids
    finally:
        QDialog.done(editor,QDialog.Rejected); app.processEvents()


def test_retired_replacement_waits_for_active_preparation(monkeypatch,tmp_path):
    app,module,editor=_editor(monkeypatch,tmp_path,tags=("old footwear",))
    old=editor.knowledge.find("old footwear")
    editor.knowledge.tags.pop(old.id); editor.knowledge.removed_tag_ids.add(old.id); editor.knowledge._rebuild_lookup()
    try:
        entry=editor._confirmed_identity_plan().blockers[0]
        editor.set_ai_busy(True)
        assert not editor.identity_repair_button.isEnabled()
        assert not editor._stage_retired_tag_replacement(entry,())
        assert "old footwear" in editor.current_tags
        assert not editor._pending_retired_tag_replacements
        editor.refresh_ai_evidence(ImageRecord(editor.record.image_path))
        assert editor.identity_repair_button.isEnabled()
        assert editor._stage_retired_tag_replacement(entry,())
    finally:
        QDialog.done(editor,QDialog.Rejected); app.processEvents()


@pytest.mark.parametrize("action",["replace","remove","cancel"])
def test_retired_review_routes_image_choices_without_restoring_globally(monkeypatch,tmp_path,action):
    app,module,editor=_editor(monkeypatch,tmp_path,tags=("old footwear",))
    knowledge=editor.knowledge; old=knowledge.find("old footwear")
    target=knowledge.add_known_tag("yellow shoes",category="uncategorized")
    knowledge.tags.pop(old.id); knowledge.removed_tag_ids.add(old.id); knowledge._rebuild_lookup()
    before=knowledge.path.read_bytes()
    selected_action=action
    class Review:
        action=selected_action
        replacement_ids=(target.id,)
        def __init__(self,*_args,**_kwargs):pass
        def exec(self):return QDialog.Rejected if action=="cancel" else QDialog.Accepted
    monkeypatch.setattr(module,"RetiredImageTagDialog",Review)
    monkeypatch.setattr(module,"removed_identity_record",lambda *_:old)
    try:
        assert editor._review_confirmed_identity_repair()==(action!="cancel")
        assert old.id in knowledge.removed_tag_ids and old.id not in knowledge.tags
        assert knowledge.path.read_bytes()==before
        if action=="cancel":
            assert "old footwear" in editor.current_tags
            assert not editor._pending_retired_tag_replacements
        else:
            assert "old footwear" not in editor.current_tags
            assert bool(editor.current_tags.to_list())==(action=="replace")
            editor._undo_tag_change()
            assert "old footwear" in editor.current_tags
    finally:
        QDialog.done(editor,QDialog.Rejected); app.processEvents()


def test_large_editor_chip_actions_are_bounded_and_create_no_windows(
    monkeypatch,
    tmp_path,
):
    import qt_app.image_data_editor as editor_module
    from shiboken6 import getCppPointer

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,
        "CATEGORIES_PATH",
        tmp_path / "categories.json",
    )
    image = tmp_path / "large-chip-editor.png"
    image.write_bytes(b"synthetic image")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = [
        f"large editor tag {index:05d}" for index in range(56)
    ]
    record.annotation.source["candidate_findings"] = [
        {
            "kind": "tag",
            "value": f"pending editor tag {index:02d}",
            "sources": ["Synthetic evidence"],
        }
        for index in range(7)
    ]
    knowledge = TagDatabase(tmp_path / "large-tags.json")
    knowledge.tags = {
        f"large_editor_tag_{index:05d}": TagRecord(
            id=f"large_editor_tag_{index:05d}",
            display=f"large editor tag {index:05d}",
            category="appearance_body",
        )
        for index in range(11_050)
    }
    for index in range(7):
        stable_id = f"pending_editor_tag_{index:02d}"
        knowledge.tags[stable_id] = TagRecord(
            id=stable_id,
            display=f"pending editor tag {index:02d}",
            category="appearance_body",
        )
    knowledge._rebuild_lookup()
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    editor = editor_module.ImageDataEditor(
        record,
        knowledge=knowledge,
        characters=characters,
        allow_ai=False,
        image_knowledge_only=True,
        preview_image=QImage(1, 1, QImage.Format_RGB32),
        queue_count=2,
    )
    editor.show()
    app.processEvents()
    try:
        # Unrelated windows may be destroyed by deferred Qt cleanup; actions
        # must not introduce any new native top-level window.
        top_levels = {
            getCppPointer(widget)[0] for widget in app.topLevelWidgets()
        }
        # Pytest retains the complete collected suite while this benchmark runs.
        # Clear unrelated cyclic garbage before measuring the editor's own UI
        # work so collection pressure cannot become part of one random action.
        gc.collect()
        timings = []
        for action in (
            lambda: editor._add_palette_tag("large editor tag 10000"),
            lambda: editor._remove_chip_tag("large editor tag 00010"),
            editor._undo_tag_change,
        ):
            started = perf_counter()
            action()
            timings.append(perf_counter() - started)
            app.processEvents()
            assert {
                getCppPointer(widget)[0] for widget in app.topLevelWidgets()
            } <= top_levels

        assert max(timings) < 0.2
        assert len(editor.pending_tag_chips._chips) == 7
        assert len(editor.tag_palette._buttons) == 80
        assert all(
            chip.parent() is editor.tag_chips.container
            for chip in editor.tag_chips._chips
        )
        assert all(
            chip.parent() is editor.pending_tag_chips.container
            for chip in editor.pending_tag_chips._chips
        )
        assert all(
            chip.parent() is editor.tag_palette.container
            for chip in editor.tag_palette._buttons
        )

        def save_without_storage_io():
            editor._mark_saved_state(
                editor.current_tags,
                editor._descriptions(editor.prose.toPlainText()),
            )
            return True

        editor._save_record = Mock(side_effect=save_without_storage_io)
        editor.save_and_next()
        app.processEvents()
        assert editor.result() == editor.SAVE_AND_NEXT
        assert not editor.has_unsaved_changes()
        assert {
            getCppPointer(widget)[0] for widget in app.topLevelWidgets()
        } <= top_levels
    finally:
        # This is test teardown after the dialog has already completed with
        # SAVE_AND_NEXT. Calling close() again re-enters the user-facing reject
        # confirmation and can block the suite behind an invisible modal.
        QDialog.done(editor, QDialog.Rejected)
        app.processEvents()


def test_prepared_large_vocabulary_editor_opens_within_interaction_budget(
    monkeypatch,tmp_path,
):
    import qt_app.image_data_editor as editor_module

    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    image=tmp_path/"prepared-open.png"; image.write_bytes(b"synthetic image")
    record=ImageRecord(image)
    knowledge=TagDatabase(tmp_path/"prepared-tags.json")
    knowledge.tags={
        f"prepared_tag_{index:05d}":TagRecord(
            id=f"prepared_tag_{index:05d}",
            display=f"prepared tag {index:05d}",
            category="appearance_body",
        )
        for index in range(20_000)
    }
    knowledge._rebuild_lookup()
    characters=CharacterDatabase(tmp_path/"prepared-characters")
    characters.load()
    context=editor_module.prepare_image_data_editor_context(
        knowledge,characters,
    )

    started=perf_counter()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        preview_image=QImage(32,24,QImage.Format_RGB32),
        prepared_context=context,
    )
    elapsed=perf_counter()-started
    try:
        assert elapsed<0.25
        assert len(editor.tag_palette._ordered_entries)==20_000
        assert len(editor.tag_palette._buttons)==80
    finally:
        editor.close(); app.processEvents()


def test_prefetched_preview_supplies_dimensions_without_second_decode(
    monkeypatch,tmp_path,
):
    app,editor_module,editor=_editor(monkeypatch,tmp_path)

    class UnexpectedPixmap:
        def __init__(self,*_args,**_kwargs):
            raise AssertionError("prefetched preview was decoded a second time")

    monkeypatch.setattr(editor_module,"QPixmap",UnexpectedPixmap)
    try:
        assert "Dimensions: 1 × 1" in editor._image_overview_lines()
    finally:
        editor.close(); app.processEvents()


def test_editor_restores_active_tab_for_next_review_item(monkeypatch, tmp_path):
    app, _editor_module, editor = _editor(
        monkeypatch,
        tmp_path,
        tags=("blue eyes",),
        initial_tab_index=1,
    )
    try:
        assert editor.tabs.currentWidget() is editor.description_tab
        assert editor.tabs.tabText(editor.tabs.currentIndex()) == "Descriptions"
    finally:
        editor.close()
        app.processEvents()


def test_editor_keep_editing_preserves_stale_files_and_pending_edits(
    monkeypatch, tmp_path
):
    app, editor_module, editor = _editor(monkeypatch, tmp_path, tags=("blue eyes",))
    external = b'{"newer": "external authority"}\n'
    editor.record.sidecar_path.write_bytes(external)
    _register_editor_tags(editor, ("smile",))
    editor.current_tags.add("smile")
    class KeepEditing:
        APPLY = QDialog.Accepted
        DISCARD_LOCAL = 2

        def __init__(self, _plan, _parent):
            pass

        def exec(self):
            return QDialog.Rejected

        def choices(self):
            return {}

    monkeypatch.setattr(editor_module, "ImageRecordRecoveryDialog", KeepEditing)
    editor.record.save = Mock(side_effect=AssertionError("Stale data must not be written"))
    try:
        assert not editor._save_record()
        assert editor.record.sidecar_path.read_bytes() == external
        assert "smile" in editor.current_tags
        assert editor.has_unsaved_changes()
        assert not editor.save_status.isHidden()
        assert "nothing was saved" in editor.save_status.text().casefold()
    finally:
        QDialog.done(editor, QDialog.Rejected)
        app.processEvents()


def test_recovery_dialog_requires_each_conflict_choice_and_explains_write_scope(
    monkeypatch, tmp_path,
):
    app, editor_module, editor = _editor(monkeypatch, tmp_path, tags=("blue eyes",))
    editor.record.annotation.plain_language = ["Base description."]
    editor.record.modified = True
    editor.record.save_sidecar(force=True)
    editor._edit_snapshot = ImageRecordEditSnapshot.capture(editor.record)
    editor.original_prose = ["Base description."]
    editor.prose.setPlainText("My description.")
    editor.record.annotation.plain_language = ["My description."]
    current = ImageRecord(editor.record.image_path)
    current.annotation.plain_language = ["Current description."]
    current.modified = True
    current.save_sidecar(force=True)
    editor.record.caption_path.write_text("changed training txt", encoding="utf-8")
    plan = editor._recovery_service.plan(editor._edit_snapshot, editor.record)
    dialog = editor_module.ImageRecordRecoveryDialog(plan)
    try:
        assert len(plan.conflicts) == 1 and plan.caption_changed
        assert not dialog.apply_button.isEnabled()
        assert dialog.conflicts.accessibleName() == "1 overlapping Image Knowledge changes"
        assert dialog.use_local_all_button.text().endswith("…")
        choice = next(iter(dialog.choice_boxes.values()))
        assert choice.accessibleName().startswith("Choice for Descriptions")
        assert "Current description" in choice.accessibleDescription()
        assert "My description" in choice.accessibleDescription()
        choice.setCurrentIndex(choice.findData("current"))
        app.processEvents()
        assert dialog.apply_button.isEnabled()
        assert dialog.choices() == {plan.conflicts[0].id: "current"}
        labels = [
            child.text()
            for child in dialog.findChildren(editor_module.QLabel)
        ]
        assert any("Training TXT also changed" in value for value in labels)
        assert any("Metadata and image pixels remain unchanged" in value for value in labels)
        for box in dialog.choice_boxes.values():
            box.setCurrentIndex(0)
        monkeypatch.setattr(
            editor_module.QMessageBox, "question",
            lambda *_args, **_kwargs: editor_module.QMessageBox.Yes,
        )
        dialog._use_local_for_all()
        assert dialog.result() == QDialog.Accepted
        assert set(dialog.choices().values()) == {"local"}
    finally:
        dialog.close()
        QDialog.done(editor, QDialog.Rejected)
        app.processEvents()


def test_editor_recovery_combines_disjoint_changes_and_clears_pending_state(
    monkeypatch, tmp_path,
):
    app, editor_module, editor = _editor(monkeypatch, tmp_path, tags=("blue eyes",))
    _register_editor_tags(editor, ("smile", "solo"))
    editor.current_tags.add("smile")
    current = ImageRecord(editor.record.image_path)
    current.annotation.sdxl_tags.append("solo")
    current.modified = True
    current.save_sidecar(force=True, knowledge=editor.knowledge)
    image_bytes = editor.record.image_path.read_bytes()
    caption_bytes = editor.record.caption_path.read_bytes()

    class UnexpectedMetadataSync:
        def __init__(self, *_args, **_kwargs):
            raise AssertionError("Recovery must not inspect or write Metadata")

    class ApplyRecovery:
        APPLY = QDialog.Accepted
        DISCARD_LOCAL = 2

        def __init__(self, plan, _parent):
            self.plan = plan
            assert plan.conflicts == () and plan.sidecar_changed

        def exec(self):
            return self.APPLY

        def choices(self):
            return {}

    monkeypatch.setattr(editor_module, "ImageRecordRecoveryDialog", ApplyRecovery)
    monkeypatch.setattr(editor_module, "MetadataSyncService", UnexpectedMetadataSync)
    try:
        assert editor._save_record()
        assert editor.persisted_changes
        assert not editor.has_unsaved_changes()
        assert editor.current_tags.to_list() == ["blue eyes", "solo", "smile"]
        assert ImageRecord(editor.record.image_path).annotation.sdxl_tags == [
            "blue eyes", "solo", "smile",
        ]
        assert editor.record.image_path.read_bytes() == image_bytes
        assert editor.record.caption_path.read_bytes() == caption_bytes
        manifests = list(
            editor.record.image_path.parent.glob(
                ".tagmanager-backups/image-record-recovery/*/recovery.json"
            )
        )
        assert len(manifests) == 1
    finally:
        editor.close()
        app.processEvents()


def test_editor_recovery_saves_tag_removal_and_description_after_failed_retry(
    monkeypatch, tmp_path,
):
    app, editor_module, editor = _editor(
        monkeypatch, tmp_path, tags=("blue eyes", "smile"),
    )
    _register_editor_tags(editor, ("solo",))
    editor.current_tags.remove("smile")
    editor.prose.setPlainText("A person looks toward the camera.")
    current = ImageRecord(editor.record.image_path)
    current.annotation.sdxl_tags.append("solo")
    current.annotation.source["raw_evidence"] = {"exact": ["synthetic", 42]}
    current.modified = True
    current.save_sidecar(force=True, knowledge=editor.knowledge)
    newest_bytes = current.sidecar_path.read_bytes()
    image_bytes = current.image_path.read_bytes()
    caption_bytes = current.caption_path.read_bytes()
    knowledge_bytes = editor.knowledge.path.read_bytes()

    class ApplyRecovery:
        APPLY = QDialog.Accepted
        DISCARD_LOCAL = 2

        def __init__(self, plan, _parent):
            assert plan.conflicts == () and plan.sidecar_changed

        def exec(self):
            return self.APPLY

        def choices(self):
            return {}

    monkeypatch.setattr(editor_module, "ImageRecordRecoveryDialog", ApplyRecovery)
    monkeypatch.setattr(editor_module.QMessageBox, "warning", Mock())
    monkeypatch.setattr(
        editor_module, "MetadataSyncService",
        Mock(side_effect=AssertionError("Recovery must not inspect Metadata")),
    )
    apply = editor._recovery_service.apply
    try:
        # A failed attempt must retain the draft so the same deletion can retry.
        with monkeypatch.context() as failure:
            failure.setattr(
                editor._recovery_service, "apply",
                Mock(side_effect=RuntimeError("Synthetic recovery failure")),
            )
            assert not editor._save_record()
        assert current.sidecar_path.read_bytes() == newest_bytes
        assert "smile" not in editor.current_tags
        assert editor.has_unsaved_changes()
        assert editor.prose.toPlainText() == "A person looks toward the camera."
        assert editor._recovery_service.apply == apply
        assert editor._save_record(), editor.save_status.text()
        assert editor.persisted_changes and not editor.has_unsaved_changes()
        reopened = ImageRecord(current.image_path)
        assert reopened.annotation.sdxl_tags == ["blue eyes", "solo"]
        assert reopened.annotation.plain_language == ["A person looks toward the camera."]
        assert reopened.annotation.source["raw_evidence"] == {"exact": ["synthetic", 42]}
        assert set(reopened.annotation.tag_identities) == {"blue eyes", "solo"}
        assert current.image_path.read_bytes() == image_bytes
        assert current.caption_path.read_bytes() == caption_bytes
        assert editor.knowledge.path.read_bytes() == knowledge_bytes
    finally:
        QDialog.done(editor, QDialog.Rejected)
        app.processEvents()


def test_editor_recovery_leaves_changed_training_txt_untouched(
    monkeypatch, tmp_path,
):
    app, editor_module, editor = _editor(monkeypatch, tmp_path, tags=("blue eyes",))
    _register_editor_tags(editor, ("smile",))
    editor.current_tags.add("smile")
    external_txt = b"external training txt stays exact"
    editor.record.caption_path.write_bytes(external_txt)

    class ApplyRecovery:
        APPLY = QDialog.Accepted
        DISCARD_LOCAL = 2

        def __init__(self, plan, _parent):
            self.plan = plan
            assert plan.caption_changed and not plan.sidecar_changed

        def exec(self):
            return self.APPLY

        def choices(self):
            return {}

    monkeypatch.setattr(editor_module, "ImageRecordRecoveryDialog", ApplyRecovery)
    try:
        assert editor._save_record()
        assert editor.record.caption_path.read_bytes() == external_txt
        assert "smile" in ImageRecord(editor.record.image_path).annotation.sdxl_tags
    finally:
        editor.close()
        app.processEvents()


def test_editor_recovery_can_reload_current_and_discard_staged_changes(
    monkeypatch, tmp_path,
):
    app, editor_module, editor = _editor(monkeypatch, tmp_path, tags=("blue eyes",))
    _register_editor_tags(editor, ("smile", "solo"))
    editor.current_tags.add("smile")
    current = ImageRecord(editor.record.image_path)
    current.annotation.sdxl_tags.append("solo")
    current.modified = True
    current.save_sidecar(force=True, knowledge=editor.knowledge)

    class DiscardRecovery:
        APPLY = QDialog.Accepted
        DISCARD_LOCAL = 2

        def __init__(self, _plan, _parent):
            pass

        def exec(self):
            return self.DISCARD_LOCAL

        def choices(self):
            return {}

    monkeypatch.setattr(editor_module, "ImageRecordRecoveryDialog", DiscardRecovery)
    try:
        assert not editor._save_record()
        assert editor.current_tags.to_list() == ["blue eyes", "solo"]
        assert not editor.has_unsaved_changes()
        assert "Reloaded the newest Image Knowledge" in editor.save_status.text()
    finally:
        editor.close()
        app.processEvents()


def test_editor_verifies_interrupted_recovery_before_opening(
    monkeypatch, tmp_path,
):
    import json
    import qt_app.image_data_editor as editor_module
    import core.image_record_recovery as recovery_module

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(editor_module, "CATEGORIES_PATH", tmp_path / "categories.json")
    image = tmp_path / "interrupted.png"
    image.write_bytes(b"synthetic image")
    base = ImageRecord(image)
    base.annotation.sdxl_tags = ["blue eyes"]
    base.modified = True
    base.save_sidecar(force=True)
    snapshot = ImageRecordEditSnapshot.capture(base)
    base.annotation.sdxl_tags.append("smile")
    current = ImageRecord(image)
    current.annotation.sdxl_tags.append("solo")
    current.modified = True
    current.save_sidecar(force=True)
    service = ImageRecordRecoveryService()
    plan = service.plan(snapshot, base)
    intended = ImageAnnotation.from_dict(plan.materialize(), image.name).to_dict()
    _directory, manifest = service._create_backup(plan, intended)
    recovery_module._atomic_write_text(
        base.sidecar_path,
        json.dumps(intended, indent=2, ensure_ascii=False) + "\n",
    )
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    editor = editor_module.ImageDataEditor(
        ImageRecord(image),
        knowledge=TagDatabase(tmp_path / "tags.json"),
        characters=characters,
        allow_ai=False,
        image_knowledge_only=True,
        preview_image=QImage(1, 1, QImage.Format_RGB32),
    )
    try:
        assert editor._startup_recovered and not editor._startup_recovery_error
        assert editor.current_tags.to_list() == ["blue eyes", "solo", "smile"]
        assert "Verified interrupted" in editor.save_status.text()
        assert json.loads(manifest.read_text(encoding="utf-8"))["status"] == (
            "complete_after_interruption"
        )
    finally:
        editor.close()
        app.processEvents()


class _QueueHarness:
    _continue_editor_queue = IngestPage._continue_editor_queue
    _take_editor_prefetch = IngestPage._take_editor_prefetch
    _editor_source_signature = staticmethod(IngestPage._editor_source_signature)


def test_save_and_next_reuses_prefetched_adjacent_record(tmp_path):
    first = tmp_path / "first.png"
    second = tmp_path / "second.png"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    prefetched_record = ImageRecord(second)
    prefetched_report = object()
    prefetched_preview = QImage(1, 1, QImage.Format_RGB32)
    signature = IngestPage._editor_source_signature(second)

    harness = _QueueHarness()
    harness._editor_queue = [first, second]
    harness._editor_queue_index = 0
    harness._editor_prefetch_cache = {
        second: (signature, prefetched_record, prefetched_report, prefetched_preview)
    }
    harness._reopen_editor_after_inspection = False
    harness._pending_editor_prefetch = None
    harness._batch_conflict_context = {}
    harness.select_image = Mock()
    harness._schedule_editor_prefetch = Mock(
        side_effect=AssertionError("A valid prefetch must not re-inspect the image")
    )
    harness._clear_editor_prefetch = Mock()

    harness._continue_editor_queue(1)

    assert harness._editor_queue_index == 1
    assert harness._reopen_editor_after_inspection
    harness.select_image.assert_called_once_with(
        str(second),
        prefetched=(prefetched_record, prefetched_report, prefetched_preview),
    )
    assert second not in harness._editor_prefetch_cache


def test_save_and_next_rejects_stale_prefetch_and_schedules_fresh_load(tmp_path):
    first = tmp_path / "first.png"
    second = tmp_path / "second.png"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    stale_signature = IngestPage._editor_source_signature(second)
    prefetched = (ImageRecord(second), object(), QImage(1, 1, QImage.Format_RGB32))
    second.write_bytes(b"changed after prefetch")

    harness = _QueueHarness()
    harness._editor_queue = [first, second]
    harness._editor_queue_index = 0
    harness._editor_prefetch_cache = {second: (stale_signature, *prefetched)}
    harness._reopen_editor_after_inspection = False
    harness._pending_editor_prefetch = None
    harness._batch_conflict_context = {}
    harness.recommendation = SimpleNamespace(setText=Mock())
    harness.select_image = Mock()
    harness._schedule_editor_prefetch = Mock()
    harness._clear_editor_prefetch = Mock()

    harness._continue_editor_queue(1)

    assert harness._pending_editor_prefetch == second
    harness.select_image.assert_not_called()
    harness._schedule_editor_prefetch.assert_called_once_with(second)


def test_end_of_queue_clears_prefetch_and_does_not_reopen(tmp_path):
    only = tmp_path / "only.png"
    only.write_bytes(b"only")
    harness = _QueueHarness()
    harness._editor_queue = [only]
    harness._editor_queue_index = 0
    harness._editor_prefetch_cache = {}
    harness._reopen_editor_after_inspection = False
    harness._pending_editor_prefetch = None
    harness._batch_conflict_context = {"synthetic": object()}
    harness.select_image = Mock()
    harness._schedule_editor_prefetch = Mock()
    harness._clear_editor_prefetch = Mock()

    harness._continue_editor_queue(1)

    harness._clear_editor_prefetch.assert_called_once_with()
    harness.select_image.assert_not_called()
    harness._schedule_editor_prefetch.assert_not_called()
    assert harness._editor_queue == []
    assert harness._batch_conflict_context == {}
