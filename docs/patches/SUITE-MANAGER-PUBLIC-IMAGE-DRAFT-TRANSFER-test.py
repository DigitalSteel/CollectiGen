"""Visible Manager draft import, verified export and reopen with synthetic files."""

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QFileDialog

from core.generation_planning import GenerationPlan, load_plan, load_plan_with_digest, save_plan
from core.generation_saved_work import export_selected_saved_work
from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog
from suite_core.manager.window import create_window, unconfigured


def test_manager_imports_exports_and_reopens_an_image_draft(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    original = tmp_path / "original.json"
    exported = tmp_path / "portable.json"
    plan = GenerationPlan.create(None).revise({"positive_prompt": "synthetic lantern"})
    save_plan(original, plan)
    before = original.read_bytes()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: (str(original), ""))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(exported), ""))
    session = SimpleNamespace(state="ready", admitted=SimpleNamespace(
        layout=SimpleNamespace(data_root=tmp_path)))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    window.resize(1920, 1080)
    window.show()
    window.navigation.setCurrentRow(window.page_rows["Applications"])
    phase = "import"
    errors = []

    def drive():
        nonlocal phase
        browser = app.activeModalWidget()
        if not isinstance(browser, SavedGenerationWorkDialog) or browser.has_active_background_work():
            return
        try:
            if phase == "import":
                assert browser.import_button.isVisible() and browser.import_button.isEnabled()
                phase = "export"
                browser.import_button.click()
            elif phase == "export":
                assert "Draft imported and selected" in browser.status.text()
                assert browser.export_button.isEnabled()
                phase = "reopen"
                browser.export_button.click()
            elif phase == "reopen":
                assert load_plan(exported).digest == plan.digest
                assert browser.open_button.isEnabled()
                phase = "done"
                browser.open_button.click()
        except Exception as error:
            errors.append(error)
            browser.reject()

    def timeout():
        errors.append(AssertionError("Draft transfer did not finish"))
        browser = app.activeModalWidget()
        if isinstance(browser, SavedGenerationWorkDialog):
            browser.reject()

    timer = QTimer(window)
    timer.timeout.connect(drive)
    timer.start(15)
    deadline = QTimer(window)
    deadline.setSingleShot(True)
    deadline.timeout.connect(timeout)
    deadline.start(6000)
    try:
        assert window.generate_plan_button.isVisible()
        window.generate_plan_button.click()
        assert not errors and phase == "done", errors
        dialog = window._generation_dialog
        assert dialog.plan.digest == plan.digest and not dialog.runtime_allowed
        assert dialog._draft_path.parent == tmp_path / "Manager" / "generation" / "drafts"
        assert original.read_bytes() == before
    finally:
        timer.stop()
        deadline.stop()
        window.close()


def test_public_image_draft_export_refuses_stale_selection(tmp_path):
    folder = tmp_path / "drafts"
    folder.mkdir()
    source = folder / "draft.json"
    target = tmp_path / "export.json"
    save_plan(source, GenerationPlan.create(None))
    plan, digest = load_plan_with_digest(source)
    changed = plan.revise({"positive_prompt": "changed synthetic draft"})
    save_plan(source, changed, expected_digest=digest)
    with pytest.raises(ValueError, match="selected draft changed"):
        export_selected_saved_work(tmp_path, "drafts", source, target,
                                   selected_draft_digest=digest)
    assert not target.exists() and load_plan(source).digest == changed.digest
