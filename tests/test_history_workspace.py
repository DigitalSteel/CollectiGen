"""Shared workspace history launch and exact saved-batch review integration."""
from types import SimpleNamespace

import pytest

from test_history_browser import fixture_history
from test_history_tag_batch import tag_history
from test_history_workflow import capture_rig
from test_history_versions_ui import settle


def test_workspace_browser_freezes_selection_and_refreshes_only_completed_images(qt_test_scope, tmp_path):
    from PySide6.QtWidgets import QWidget
    from core.background_jobs import BackgroundJobManager
    from core.history_browser import BrowserOutcome
    from qt_app.history_workflow import open_history, close_history_dialogs, history_dialogs_busy
    browser, _, records, _ = fixture_history(tmp_path)
    jobs = BackgroundJobManager()
    page = QWidget()
    page.settings = browser.configuration.settings
    page.state = SimpleNamespace(history_configuration=browser.configuration, knowledge=None, jobs=jobs)
    original = [records[0].image_path, records[1].image_path]
    refreshed, recovery, finished = [], [], []
    page._notify_background_work_finished = lambda: finished.append(True)
    try:
        dialog = open_history(page, original, operation_target="selected-batch",
            on_complete=refreshed.append, recovery_handler=recovery.append)
        original.clear()
        settle(qt_test_scope, dialog)
        assert len(dialog.active_panel.browser.members) == 2
        assert dialog.active_panel.browser.operation_target == "selected-batch"
        assert not dialog.isModal() and dialog in page._history_dialogs
        dialog.restorationFinished.emit((BrowserOutcome(records[0].image_path, "complete"),
            BrowserOutcome(records[1].image_path, "interrupted")))
        assert refreshed == [(records[0].image_path,)]
        dialog.restorationFinished.emit((BrowserOutcome(records[0].image_path, "kept-current"),))
        assert len(refreshed) == 1
        assert not history_dialogs_busy(page)
        assert not close_history_dialogs(page)
        assert not page._history_dialogs
        assert finished == [True]
    finally:
        jobs.shutdown()
        page.close()
        qt_test_scope.settle(2)


def test_tag_batch_reviews_frozen_native_operation_without_blind_undo(qt_test_scope, tag_history, monkeypatch):
    from qt_app.image_tag_batch_dialog import ImageTagBatchDialog
    t = tag_history
    opened = []
    monkeypatch.setattr(t.service, "undo", lambda *a: pytest.fail("Saved UI review must not call blind undo"))
    dialog = ImageTagBatchDialog(t.service, t.rig.images[:2], t.tag.id,
        history_operation_factory=lambda images: t.operation,
        history_opener=lambda images, operation_id: opened.append((images, operation_id)))
    qt_test_scope.show(dialog, size=(940, 680)); settle(qt_test_scope, dialog)
    assert dialog.preview is not None
    dialog._apply(); settle(qt_test_scope, dialog)
    assert dialog.result.changed == 2
    assert dialog.details.topLevelItem(0).text(1) == "Saved"
    assert dialog.undo_button.text() == "Review Batch Changes…"
    dialog.undo_button.click()
    assert opened == [(t.rig.images[:2], t.operation.operation_id)]


def test_tag_batch_admission_failure_keeps_preview_and_saved_state(qt_test_scope, tag_history, monkeypatch):
    from qt_app import image_tag_batch_dialog as module
    t = tag_history
    errors = []
    def held(images):
        raise ValueError("Review history locations in Setup")
    monkeypatch.setattr(module.QMessageBox, "warning", lambda parent, title, message: errors.append(message))
    dialog = module.ImageTagBatchDialog(t.service, t.rig.images[:1], t.tag.id, history_operation_factory=held)
    qt_test_scope.show(dialog, size=(940, 680)); settle(qt_test_scope, dialog)
    preview = dialog.preview
    dialog._apply()
    assert dialog.preview is preview and dialog._task is None and dialog.result is None
    assert errors == ["Review history locations in Setup"]
    assert not t.rig.images[0].with_suffix(".tags.json").exists()


def test_legacy_batch_review_without_launcher_never_restores(qt_test_scope, tmp_path, monkeypatch):
    from core import ImageTagBatchApplyResult, ImageTagBatchApplyItem
    from qt_app import image_tag_batch_dialog as module
    monkeypatch.setattr(module.QTimer, "singleShot", lambda *a: None)
    messages = []
    monkeypatch.setattr(module.QMessageBox, "information", lambda parent, title, message: messages.append(message))
    dialog = module.ImageTagBatchDialog(SimpleNamespace(undo=lambda *a: pytest.fail("Blind legacy restore")), [tmp_path / "old.png"], "tag")
    qt_test_scope.show(dialog, size=(940, 680))
    dialog.result = ImageTagBatchApplyResult("old-exact-operation", [ImageTagBatchApplyItem(tmp_path / "old.png", "changed")])
    dialog._undo()
    assert messages and "without proven saved history" in messages[0]


def test_tag_batch_escape_retains_worker_and_cancelled_native_target(qt_test_scope, tag_history):
    from qt_app.image_tag_batch_dialog import ImageTagBatchDialog
    t = tag_history
    tasks, opened = [], []
    dialog = ImageTagBatchDialog(t.service, t.rig.images[:1], t.tag.id,
        pool=SimpleNamespace(start=tasks.append), history_operation_factory=lambda images:t.operation,
        history_opener=lambda images, operation_id:opened.append((images,operation_id)))
    qt_test_scope.show(dialog, size=(940,680))
    tasks.pop().run()
    qt_test_scope.settle(2)
    dialog._apply()
    task = dialog._task
    dialog.reject()
    assert dialog.isVisible() and dialog._task is task and task.is_cancelled()
    task.signals.cancelled.emit()
    assert dialog._task is None and not dialog.apply_button.isEnabled()
    assert dialog.cancel_button.isEnabled()
    assert not dialog.undo_button.isHidden()
    dialog._undo()
    assert opened == [(t.rig.images[:1],t.operation.operation_id)]
