from pathlib import Path
from datetime import datetime, timezone
import time
from types import SimpleNamespace

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from core.generation_planning import GenerationPlan, load_plan_with_digest, save_plan
from qt_app import generation_workflow
from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog
from suite_core.manager.window import create_window, unconfigured


def test_visible_manager_recovers_interrupted_save(tmp_path, monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("Planning route attempted runtime lookup")

    monkeypatch.setattr(generation_workflow, "_saved_runtime_connection", denied)
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(
        layout=SimpleNamespace(data_root=tmp_path)))
    app = QApplication.instance() or QApplication([])
    from PySide6.QtGui import QFont, QFontDatabase
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    font = QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    assert font >= 0
    app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])

    def wait_until(predicate, timeout):
        deadline = time.monotonic() + timeout / 1000
        while not predicate() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.005)
        assert predicate()

    def pick(button_name):
        pressed = []
        timer = QTimer(window)
        timer.setInterval(20)
        def choose():
            browser = QApplication.activeModalWidget()
            if isinstance(browser, SavedGenerationWorkDialog):
                if button_name == "open_button" and browser.tree.topLevelItemCount():
                    browser.tree.setCurrentItem(browser.tree.topLevelItem(0))
                button = getattr(browser, button_name)
                if button.isEnabled():
                    pressed.append(True)
                    timer.stop()
                    button.click()
        timer.timeout.connect(choose)
        def expire():
            if timer.isActive():
                timer.stop()
                modal = QApplication.activeModalWidget()
                if isinstance(modal, SavedGenerationWorkDialog):
                    modal.reject()
        timeout = QTimer(window)
        timeout.setSingleShot(True)
        timeout.timeout.connect(expire)
        timer.start()
        timeout.start(3000)
        window.generate_plan_button.click()
        timeout.stop()
        timer.stop()
        assert pressed

    assert window.generate_plan_button.isVisible()
    export_path = tmp_path / "interrupted.json"
    expected = GenerationPlan.create(None, "new", "recovery fixture")
    digest = save_plan(export_path, expected)
    original = export_path.read_bytes()
    receipt = next((tmp_path / "generation-plan-recovery").iterdir()) / "receipt.json"
    pending = export_path.with_name(export_path.name + ".pending.json")
    pending.write_bytes(receipt.read_bytes())
    try:
        pick("create_setup_button")
        dialog = window._generation_dialog
        assert not dialog.runtime_allowed
        dialog.more_draft_actions_button.click()
        assert dialog.load_button.isVisible() and dialog.load_button.isEnabled()
        before = dialog.plan.to_dict()
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(export_path), ""))
        assert dialog.recover_draft_button.isVisible()
        monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Cancel)
        dialog.recover_draft_button.click()
        assert pending.exists() and dialog.plan.to_dict() == before
        monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
        changed = b"later bytes outside both receipt states"
        export_path.write_bytes(changed)
        dialog.recover_draft_button.click()
        wait_until(lambda: not dialog.has_active_background_work(), timeout=5000)
        assert "differs from both recovery states" in dialog.status.text()
        assert pending.read_bytes() == receipt.read_bytes()
        assert export_path.read_bytes() == changed and dialog.plan.to_dict() == before
        dialog.resize(1350, 850)
        app.processEvents()
        assert dialog.grab().save("generate-recovery-refusal.png")
        export_path.write_bytes(original)
        dialog.recover_draft_button.click()
        wait_until(lambda: not dialog.has_active_background_work(), timeout=5000)
        assert not pending.exists() and dialog.plan.to_dict() == before
        assert "Recovery verified the saved draft" in dialog.status.text()
        dialog.load_button.click()
        wait_until(lambda: not dialog.has_active_background_work(), timeout=5000)
        assert dialog.plan.to_dict() == expected.to_dict()
        assert dialog.plan.request.seed == expected.request.seed
        assert dialog.submit_button.isHidden()
        assert export_path.read_bytes() == original
        assert load_plan_with_digest(export_path)[1] == digest
        assert dialog.close()
        assert window.close()
    finally:
        window.close()
        app.processEvents()
