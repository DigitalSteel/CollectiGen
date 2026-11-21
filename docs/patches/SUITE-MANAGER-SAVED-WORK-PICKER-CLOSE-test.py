"""Offscreen Saved Work chooser shutdown with synthetic paths."""

import pytest
from datetime import datetime, timezone
from types import SimpleNamespace

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from core.background_jobs import BackgroundJobManager
from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog


@pytest.mark.parametrize("exporting", [False, True])
def test_saved_work_holds_shutdown_until_picker_returns(tmp_path, monkeypatch, exporting):
    app = QApplication.instance() or QApplication([])
    jobs = BackgroundJobManager()
    dialog = SavedGenerationWorkDialog(jobs, tmp_path, "drafts")
    for _ in range(200):
        if not dialog.has_active_background_work():
            break
        QTest.qWait(10)
    assert not dialog.has_active_background_work()
    finished = []
    dialog.background_work_finished.connect(lambda: finished.append(True))
    path = tmp_path / "selected.json"
    item = {"path": str(path), "available": True, "content_digest": "fixture"}
    monkeypatch.setattr(dialog, "_selected_item", lambda: item)

    def deny_work(*args):
        pytest.fail("A picker returning after shutdown must not dispatch work")

    def choose(*args, **kwargs):
        assert dialog.has_active_background_work()
        assert not dialog.close() and dialog.isVisible()
        assert dialog.request_background_shutdown()
        assert dialog.isVisible() and not finished
        return str(path), ""

    monkeypatch.setattr(dialog, "_run", deny_work)
    monkeypatch.setattr(QFileDialog, "getSaveFileName" if exporting else "getOpenFileName", choose)
    dialog.show()
    app.processEvents()
    dialog._update_actions()
    button = dialog.export_button if exporting else dialog.import_button
    try:
        assert button.isVisible() and button.isEnabled()
        QTest.mouseClick(button, Qt.LeftButton)
        assert finished == [True]
        assert not dialog.isVisible() and not dialog.has_active_background_work()
        assert not path.exists()
    finally:
        dialog.close()
        jobs.shutdown(wait=True)


def test_manager_applications_holds_close_during_saved_work_import(tmp_path, monkeypatch):
    from suite_core.manager.window import create_window, unconfigured

    app = QApplication.instance() or QApplication([])
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(
        layout=SimpleNamespace(data_root=tmp_path)))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    window.resize(1920, 1080)
    window.show()
    index = window.navigation.model().index(window.page_rows["Applications"], 0)
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualRect(index).center())
    errors = []
    opened = []

    def choose(browser, *args, **kwargs):
        try:
            assert browser.has_active_background_work()
            assert not window.close() and window.isVisible()
            assert "Finish or close the image chooser" in window.statusBar().currentMessage()
            assert not browser.close() and browser.isVisible()
            opened.append(True)
        except Exception as error:
            errors.append(error)
        return "", ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", choose)
    timer = QTimer(window)

    def drive():
        browser = app.activeModalWidget()
        if not isinstance(browser, SavedGenerationWorkDialog) or browser.has_active_background_work():
            return
        timer.stop()
        try:
            assert browser.import_button.isVisible() and browser.import_button.isEnabled()
            QTest.mouseClick(browser.import_button, Qt.LeftButton)
        except Exception as error:
            errors.append(error)
        finally:
            browser.reject()

    def timeout():
        errors.append(AssertionError("Saved Work browser did not settle"))
        browser = app.activeModalWidget()
        if isinstance(browser, SavedGenerationWorkDialog):
            browser.reject()

    deadline = QTimer(window)
    deadline.setSingleShot(True)
    deadline.timeout.connect(timeout)
    timer.timeout.connect(drive)
    timer.start(10)
    deadline.start(5000)
    try:
        assert window.generate_plan_button.isVisible()
        QTest.mouseClick(window.generate_plan_button, Qt.LeftButton)
        assert not errors, errors
        assert opened == [True]
        assert getattr(window, "_generation_dialog", None) is None
        assert not list(tmp_path.rglob("*.json"))
        assert window.close()
    finally:
        timer.stop()
        deadline.stop()
        window.close()
