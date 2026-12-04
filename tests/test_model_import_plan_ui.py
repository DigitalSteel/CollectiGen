"""Synthetic combined import UI; no installed model, Swarm, or user settings reads."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from threading import Event
import json
import os
import hashlib
import time
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core.model_import_actions import ImportActionEnvironment
from core.model_import_plan import ImportPlan, ImportStep, ImportRun, OwnerReceipt, StepResult, RevisionReview, ModelImportPlanService
from core.model_resource_registry import ModelResourceRegistry
from core.model_scan_review import ModelScanReviewService
from core.model_workspace import IndexDeclaration
from core.swarm_model_paths import ModelPathInventory, ROLE_FIELDS
from tests.test_model_workspace import model_bytes


def wait(app, predicate):
    deadline = time.monotonic() + 10
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents(); assert predicate()


@pytest.fixture
def ui(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.model_import_plan_dialog import ModelImportPlanDialog
    app = QApplication.instance() or QApplication([])
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    source = {"server_id": "synthetic", "source_revision": "test"}
    inventory = ModelPathInventory(str(tmp_path / "models"), {key: "" for key in ROLE_FIELDS}, dict(source), "a" * 64)
    reads = []
    class Paths:
        def read(self): reads.append("folders"); return inventory
    env = ImportActionEnvironment(registry, Paths(), source_binding_reader=lambda: dict(source))
    jobs = BackgroundJobManager(); dialogs = []
    def open_dialog(**kwargs):
        dialog = ModelImportPlanDialog(registry, jobs, environment=kwargs.pop("environment", env), **kwargs)
        dialogs.append(dialog); dialog.show(); app.processEvents(); return dialog
    def choice():
        folder = tmp_path / "models"; folder.mkdir(exist_ok=True)
        model = folder / "synthetic.safetensors"; model.write_bytes(model_bytes())
        preview = env.workspace.preview_folder(folder)
        draft = ModelScanReviewService(env.workspace).capture(preview,
            declarations=(IndexDeclaration(model, "lora", "SDXL"),), selected_paths=(model,))
        return {"kind": "registration", "review": draft}
    yield SimpleNamespace(app=app, registry=registry, env=env, jobs=jobs, open=open_dialog,
        choice=choice, source=source, inventory=inventory, reads=reads, tmp=tmp_path, dialogs=dialogs)
    for dialog in dialogs: dialog.reject()
    jobs.shutdown(); app.processEvents()


def setup_review(ui):
    dialog = ui.open()
    dialog.read_source.click(); wait(ui.app, lambda: dialog._task is None)
    dialog.add_import_choice(ui.choice())
    dialog.review_plan.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._review is not None, dialog.status.text()
    return dialog


def test_constructor_is_passive_and_options_start_off(ui, monkeypatch):
    def forbidden(*args, **kwargs): raise AssertionError("passive construction must not inspect")
    monkeypatch.setattr(ui.registry, "snapshot", forbidden)
    monkeypatch.setattr(ui.env, "ports", forbidden)
    dialog = ui.open()
    assert not ui.reads and dialog._service is None and dialog._store is None
    assert not dialog.organize.isChecked() and not dialog.prepare_fast.isChecked() and not dialog.share_fast.isChecked()
    assert not dialog.optional_panel.isVisible()
    assert dialog.start_hint.isVisible() and not dialog.splitter.isVisible()
    assert not dialog.add_download.isVisible()
    assert dialog.choose_swarm_folder.isVisible() and dialog.choose_files.isVisible()
    dialog.optional_toggle.click(); assert dialog.optional_panel.isVisible()
    assert dialog.add_download.isVisible()
    assert not dialog.choose_files.isEnabled() and not dialog.apply_plan.isEnabled() and not dialog.resume.isEnabled()
    assert not (ui.tmp / "model-imports").exists()


def test_setup_return_keeps_unsaved_import_choices_but_requires_fresh_source_read(ui):
    dialog=setup_review(ui)
    before=deepcopy(dialog._choices)
    source_reads=list(ui.reads)
    registry_before=ui.registry.snapshot()[0]
    requested=[]
    dialog.setup_requested.connect(lambda:requested.append(True))
    assert dialog.open_setup.isVisible() and dialog.open_setup.isEnabled()
    dialog.open_setup.click()
    assert requested==[True]
    assert ui.reads==source_reads

    dialog.resume_from_setup()
    assert dialog._choices==before
    assert dialog._inventory is None and dialog._source_binding is None
    assert dialog._review is None and dialog._plan is None
    assert not dialog.choose_swarm_folder.isEnabled()
    assert not dialog.review_plan.isEnabled()
    assert "Read Source / Folders" in dialog.summary.text()
    assert ui.reads==source_reads
    assert ui.registry.snapshot()[0]==registry_before

    dialog.read_source.click(); wait(ui.app,lambda:dialog._task is None)
    assert len(ui.reads)==len(source_reads)+1
    assert dialog._choices==before and dialog._review is None
    assert dialog.review_plan.isEnabled()


def test_explicit_read_review_apply_and_saved_reopen(ui, monkeypatch):
    dialog = setup_review(ui)
    assert ui.reads == ["folders"] and dialog.apply_plan.isEnabled()
    assert not ui.registry.snapshot()[0]["resources"]
    assert "Source files: unchanged" in dialog.details.toPlainText()
    changes = []; dialog.changed.connect(changes.append)
    dialog.apply_plan.click(); wait(ui.app, lambda: dialog._task is None and bool(changes))
    assert changes[-1].status == "completed"
    assert len(ui.registry.snapshot()[0]["resources"]) == 1
    saved = Path(dialog.saved_location.text().removeprefix("Saved import: "))
    assert saved.exists() and not dialog.resume.isEnabled()
    reopened = ui.open(environment=None, environment_factory=lambda snapshot: (_ for _ in ()).throw(AssertionError("No environment on open")))
    monkeypatch.setattr(ui.registry, "snapshot", lambda: (_ for _ in ()).throw(AssertionError("No registry on open")))
    reopened.open_saved_import(saved); wait(ui.app, lambda: reopened._task is None)
    assert reopened._approval_id == saved.parent.name and reopened.resume.isEnabled()
    assert reopened._service is None and reopened.environment is None
    assert reopened.steps.topLevelItem(0).text(1) == "Complete · recorded"
    assert ui.reads == ["folders"]


def test_saved_import_picker_opens_validated_plan_without_source_or_registry_read(ui, monkeypatch):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from qt_app.model_import_plan_dialog import SavedModelImportPicker

    dialog = setup_review(ui)
    approval = dialog._service.approve(dialog._review, confirmed=True)
    reopened = ui.open(environment=None,
        environment_factory=lambda _snapshot: pytest.fail("Picker must not create an environment"))
    monkeypatch.setattr(ui.registry, "snapshot", lambda: pytest.fail("Picker must not read the registry"))
    observed = []
    def choose():
        picker = next((widget for widget in QApplication.topLevelWidgets()
            if isinstance(widget, SavedModelImportPicker) and widget.isVisible()), None)
        if picker is None:
            QTimer.singleShot(10, choose)
            return
        observed.append(picker)
        assert picker.imports.topLevelItemCount() == 1
        item = picker.imports.topLevelItem(0)
        assert item.data(0, Qt.UserRole) == approval
        assert item.text(1) == "Approved · not started"
        QTest.mouseClick(picker.imports.viewport(), Qt.LeftButton,
            pos=picker.imports.visualItemRect(item).center())
        picker.open_selected.click()
    QTimer.singleShot(0, choose)
    reopened.open_saved.click()
    wait(ui.app, lambda: reopened._approval_id == approval)
    assert observed and ui.reads == ["folders"]


def test_saved_import_picker_keeps_exact_plan_browse_available(ui, monkeypatch):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QFileDialog
    from qt_app.model_import_plan_dialog import SavedModelImportPicker

    dialog = setup_review(ui)
    approval = dialog._service.approve(dialog._review, confirmed=True)
    saved = dialog._store.directory / approval / "plan.json"
    reopened = ui.open(environment=None,
        environment_factory=lambda _snapshot: pytest.fail("Browsing must not create an environment"))
    seen = []
    def choose():
        picker = next((widget for widget in QApplication.topLevelWidgets()
            if isinstance(widget, SavedModelImportPicker) and widget.isVisible()), None)
        if picker is None:
            QTimer.singleShot(10, choose)
            return
        picker.browse.click()
    def exact_file(_parent, _title, directory, _filter):
        seen.append(directory)
        return str(saved), "Saved import (plan.json)"
    monkeypatch.setattr(QFileDialog, "getOpenFileName", exact_file)
    QTimer.singleShot(0, choose)
    reopened.open_saved.click()
    wait(ui.app, lambda: reopened._approval_id == approval)
    assert seen == [str(saved.parent.parent)]


def test_changed_source_before_apply_holds_without_saved_approval(ui):
    dialog = setup_review(ui)
    ui.source["source_revision"] = "changed"
    dialog.apply_plan.click(); wait(ui.app, lambda: dialog._task is None)
    assert "source changed" in dialog.status.text().lower()
    assert not ui.registry.snapshot()[0]["resources"] and not (ui.tmp / "model-imports").exists()


def test_changed_file_after_review_holds_before_registration(ui):
    dialog = setup_review(ui)
    path = ui.tmp / "models" / "synthetic.safetensors"
    path.write_bytes(model_bytes()[:-1] + b"5")
    dialog.apply_plan.click(); wait(ui.app, lambda: dialog._task is None and dialog.has_changed)
    assert "held" in dialog.summary.text().lower() and dialog.resume.isEnabled()
    assert not ui.registry.snapshot()[0]["resources"]


def test_selected_file_rereview_excludes_changed_file_without_losing_other_choices(ui):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QApplication
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog, SelectedModelFilesDialog

    dialog = ui.open()
    dialog.read_source.click(); wait(ui.app, lambda: dialog._task is None)
    first = ui.choice()
    changed = ui.tmp / "models" / "synthetic.safetensors"
    unchanged = changed.with_name("unchanged.safetensors")
    unchanged.write_bytes(model_bytes()[:-1] + b"6")
    preview = ui.env.workspace.preview_folder(changed.parent)
    first["review"] = ModelScanReviewService(ui.env.workspace).capture(preview,
        declarations=tuple(IndexDeclaration(row.path, "lora", "SDXL") for row in preview.inspections),
        selected_paths=tuple(row.path for row in preview.inspections))
    second_folder = ui.tmp / "other"; second_folder.mkdir()
    other = second_folder / "other.safetensors"; other.write_bytes(model_bytes()[:-1] + b"7")
    other_preview = ui.env.workspace.preview_folder(second_folder)
    second = {"kind": "registration", "review": ModelScanReviewService(ui.env.workspace).capture(other_preview,
        declarations=(IndexDeclaration(other, "vae", "FLUX"),), selected_paths=(other,))}
    dialog.add_import_choice(first); dialog.add_import_choice(second)
    original_other = deepcopy(dialog._choices[1])
    dialog.review_plan.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.apply_plan.isEnabled()
    changed.write_bytes(model_bytes()[:-1] + b"8")
    dialog.choices.setCurrentItem(dialog.choices.topLevelItem(0))
    assert dialog.review_choice.isVisible() and dialog.review_choice.isEnabled()
    dialog.review_choice.click()
    child = dialog._child
    assert isinstance(child, ModelWorkspaceDialog)
    wait(ui.app, lambda: child._scan_review_draft is not None and child._task is None)
    assert child._review_requires_check and dialog._choices[0] == first
    child.reject(); ui.app.processEvents()
    assert dialog._choices[0] == first and dialog._choices[1] == original_other
    assert dialog.apply_plan.isEnabled()

    dialog.review_choice.click(); child = dialog._child
    wait(ui.app, lambda: child._scan_review_draft is not None and child._task is None)
    assert child.recheck_review_button.isEnabled()
    child.recheck_review_button.click(); wait(ui.app, lambda: child._task is None and not child._review_requires_check)
    assert changed in child._folder_checked and len(child._index_preview.held) == 1
    child.review_held_button.click()
    held = child.folder_files.currentItem()
    assert held is not None and held.text(1) == "Held" and "differ" in child.status.text()
    held.setCheckState(0, Qt.Unchecked)
    assert child.apply_index_button.isEnabled()

    def confirm():
        review = next((widget for widget in QApplication.topLevelWidgets()
            if isinstance(widget, SelectedModelFilesDialog) and widget.isVisible()), None)
        if review is None:
            QTimer.singleShot(10, confirm); return
        assert "Update Choice" in review.confirm_button.text()
        review.confirm_button.click()
    QTimer.singleShot(0, confirm)
    child.apply_index_button.click()
    wait(ui.app, lambda: dialog._child is None)
    assert dialog._choices[1] == original_other
    assert {row["path"] for row in dialog._choice_files(dialog._choices[0])} == {str(unchanged)}
    assert not dialog.apply_plan.isEnabled() and dialog._review is None
    assert not ui.registry.snapshot()[0]["resources"]
    dialog.review_plan.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.apply_plan.isEnabled()
    dialog.apply_plan.click(); wait(ui.app, lambda: dialog._task is None and dialog.has_changed)
    resources = ui.registry.snapshot()[0]["resources"]
    assert len(resources) == 2
    assert all(str(changed) != location["path"] for row in resources.values() for location in row["locations"])


@pytest.mark.parametrize("organize", [False, True])
def test_saved_registration_only_import_revises_held_suffix_without_repeating_prefix(ui, monkeypatch, organize):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QApplication
    from qt_app.model_workspace_dialog import SelectedModelFilesDialog

    dialog = ui.open()
    dialog.read_source.click(); wait(ui.app, lambda: dialog._task is None)
    dialog.add_import_choice(ui.choice())
    second_folder = ui.tmp / "second"; second_folder.mkdir()
    unchanged = second_folder / "unchanged.safetensors"
    changed = second_folder / "changed.safetensors"
    unchanged.write_bytes(model_bytes()[:-1] + b"6")
    changed.write_bytes(model_bytes()[:-1] + b"7")
    preview = ui.env.workspace.preview_folder(second_folder)
    draft = ModelScanReviewService(ui.env.workspace).capture(preview,
        declarations=tuple(IndexDeclaration(row.path, "lora", "SDXL") for row in preview.inspections),
        selected_paths=tuple(row.path for row in preview.inspections))
    dialog.add_import_choice({"kind": "registration", "review": draft})
    if organize:
        ui.env.workspace.save_destinations(str(ui.tmp / "organized"), {},
            expected_registry=ui.registry.snapshot()[1])
        dialog.organize.setChecked(True)
        for index in range(2):
            dialog.choices.setCurrentItem(dialog.choices.topLevelItem(index))
            dialog.media_type.setCurrentIndex(dialog.media_type.findData("Images"))
        assert dialog.review_plan.isEnabled(), dialog.organization_readiness.text()
    dialog.review_plan.click(); wait(ui.app, lambda: dialog._task is None)
    changed.write_bytes(model_bytes()[:-1] + b"8")
    dialog.apply_plan.click(); wait(ui.app, lambda: dialog._task is None and dialog.has_changed)
    assert dialog._approval_id is not None and dialog.resume.isEnabled()
    assert len(ui.registry.snapshot()[0]["resources"]) == 1
    assert dialog.steps.topLevelItem(0).text(1) == "Completed"
    assert dialog.steps.topLevelItem(1).text(1) == "Held"
    saved = Path(dialog.saved_location.text().removeprefix("Saved import: "))
    dialog.steps.setCurrentItem(dialog.steps.topLevelItem(0))
    assert not dialog.correct_saved_files.isVisible()
    dialog.steps.setCurrentItem(dialog.steps.topLevelItem(1))
    assert dialog.correct_saved_files.isVisible() and dialog.correct_saved_files.isEnabled()
    if os.environ.get("COLLECTIGEN_IMPORT_UI_CAPTURE_DIR"):
        import qt_visual_test as visual
        from qt_app.theme import apply_theme
        from PySide6.QtGui import QFont, QFontDatabase
        previous_font, previous_style = ui.app.font(), ui.app.styleSheet()
        previous_palette = ui.app.palette()
        previous_contrast = ui.app.property("collectigenHighContrast")
        font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
        ui.app.setFont(QFont("Segoe UI", 10)); apply_theme(ui.app, "dark", False)
        capture_dir = Path(os.environ["COLLECTIGEN_IMPORT_UI_CAPTURE_DIR"])
        capture_dir.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", capture_dir)
        try:
            report = visual.capture(ui.app, dialog,
                "saved_organized_file_hold" if organize else "saved_selected_file_hold", 1220, 850)
        finally:
            ui.app.setFont(previous_font); ui.app.setPalette(previous_palette)
            ui.app.setStyleSheet(previous_style)
            ui.app.setProperty("collectigenHighContrast", previous_contrast)
        assert not report["issues"], report["issues"]
    dialog.correct_saved_files.click()
    wait(ui.app, lambda: dialog._child is not None and dialog._child._scan_review_draft is not None)
    child = dialog._child
    child.reject(); ui.app.processEvents()
    assert dialog._revision_review is None and dialog._displayed_revision == saved.parent.name
    assert len(ui.registry.snapshot()[0]["resources"]) == 1
    dialog.correct_saved_files.click()
    wait(ui.app, lambda: dialog._child is not None and dialog._child._scan_review_draft is not None)
    child = dialog._child
    child.recheck_review_button.click(); wait(ui.app, lambda: child._task is None and not child._review_requires_check)
    child.review_held_button.click()
    held = child.folder_files.currentItem()
    assert held.data(0, Qt.UserRole) == changed
    held.setCheckState(0, Qt.Unchecked)

    def confirm():
        review = next((widget for widget in QApplication.topLevelWidgets()
            if isinstance(widget, SelectedModelFilesDialog) and widget.isVisible()), None)
        if review is None:
            QTimer.singleShot(10, confirm); return
        review.confirm_button.click()
    QTimer.singleShot(0, confirm)
    child.apply_index_button.click()
    wait(ui.app, lambda: dialog._child is None and dialog._task is None)
    assert dialog._revision_review is not None, dialog.status.text()
    assert dialog._revision_review.prefix_length == 1
    assert dialog._revision_review.plan.steps[0] == dialog._approved_plan.steps[0]
    if organize:
        revised = dialog._revision_review.plan
        kept_moves = [step for step in dialog._approved_plan.steps if step.kind == "move"
            and step.choices["selection"]["source"] != str(changed)]
        assert [step.step_id for step in revised.steps] == ["register_1", "register_2", *[step.step_id for step in kept_moves]]
        assert "Excluded files: 1; their moves removed: 1" in dialog.summary.text()
        assert all(step.choices["destination"] == original.choices["destination"]
            for step, original in zip(revised.steps[2:], kept_moves))
    assert dialog.apply_plan.isEnabled()
    dialog.apply_plan.click(); wait(ui.app, lambda: dialog._task is None and dialog._approval_id is None)
    assert len(ui.registry.snapshot()[0]["resources"]) == 2
    assert all(str(changed) != loc["path"] for row in ui.registry.snapshot()[0]["resources"].values()
        for loc in row["locations"])
    assert len([event for event in dialog._store.events(saved.parent.name)
        if event["event"] == "started" and event["step_id"] == "register_1"]) == 1
    assert any(event["event"] == "revision" for event in dialog._store.events(saved.parent.name))
    if organize:
        assert not unchanged.exists()
        assert Path(revised.steps[3].choices["destination"]).exists()
        assert changed.exists()
        assert len([event for event in dialog._store.events(saved.parent.name)
            if event["event"] == "started" and event["step_id"] == kept_moves[-1].step_id]) == 1


def test_options_and_removing_choices_invalidate_review(ui):
    dialog = setup_review(ui)
    dialog.prepare_fast.setChecked(True)
    assert dialog._review is None and not dialog.apply_plan.isEnabled() and dialog.share_fast.isEnabled()
    dialog.share_fast.setChecked(True); dialog.prepare_fast.setChecked(False)
    assert not dialog.share_fast.isChecked() and not dialog.share_fast.isEnabled()
    dialog._remove_choice()
    assert not dialog._choices and not dialog.review_plan.isEnabled()
    assert dialog.start_hint.isVisible() and not dialog.splitter.isVisible()


def test_open_saved_rejects_other_registry_and_changed_receipt_chain(ui):
    dialog = setup_review(ui)
    approval = dialog._service.approve(dialog._review, confirmed=True)
    saved = dialog._store.directory / approval / "plan.json"
    dialog.open_saved_import(ui.tmp / "elsewhere" / approval / "plan.json")
    assert "exact saved" in dialog.status.text()
    (saved.parent / "000002.json").write_text("{}", encoding="utf-8")
    dialog.open_saved_import(saved); wait(ui.app, lambda: dialog._task is None)
    assert dialog._approval_id is None and not dialog.resume.isEnabled()


def test_all_step_effects_are_visible_with_recovery_status(ui):
    dialog = ui.open()
    steps = tuple(ImportStep(kind, kind, (), {}, {"source": "C:/synthetic/source", "destination": "D:/synthetic/destination",
        "cleanup": [{"path": "D:/synthetic/victim", "size": 42}]}) for kind in
        ("registration", "move", "acquisition", "companions", "manual_cache", "paths"))
    dialog._plan = ImportPlan(ui.source, "a" * 64, steps)
    results = tuple(StepResult(step.step_id, status, message="Synthetic status explanation") for step, status in zip(steps,
        ("completed", "recoverable", "waiting", "held", "not_started", "uncertain")))
    dialog._show_steps(results)
    assert dialog.steps.topLevelItemCount() == 6
    assert dialog.show_exact_details.isVisible() and not dialog.details.isVisible()
    for index in range(6):
        dialog.steps.setCurrentItem(dialog.steps.topLevelItem(index))
        assert "Synthetic status explanation" in dialog.selected_step_summary.text()
        assert "sha256:" not in dialog.selected_step_summary.text()
        assert "D:/synthetic/victim" in dialog.details.toPlainText()
        assert "Synthetic status explanation" in dialog.details.toPlainText()
    dialog.show_exact_details.click()
    assert dialog.details.isVisible()
    dialog.steps.setCurrentItem(dialog.steps.topLevelItem(0))
    assert dialog.details.isVisible()


def test_retained_cancelled_result_is_delivered_and_close_waits(ui):
    dialog = ui.open(); entered, release = Event(), Event(); delivered = []
    def work(job):
        entered.set(); release.wait(5)
        return ImportRun("recoverable", (), "a" * 64, "Synthetic retained operation")
    dialog._run("Synthetic cancellable work", work, delivered.append)
    wait(ui.app, entered.is_set)
    finished = []; assert not dialog.request_parent_close(lambda: finished.append(True))
    assert dialog.isVisible() and dialog.has_active_background_work()
    release.set(); wait(ui.app, lambda: dialog._task is None)
    assert delivered[0].status == "recoverable" and finished == [True]
    assert not dialog.isVisible()


def test_cancel_arriving_after_saved_approval_does_not_start_execution(ui, monkeypatch):
    dialog = setup_review(ui); entered, release = Event(), Event()
    original = dialog._service.approve
    def approve(*args, **kwargs):
        result = original(*args, **kwargs); entered.set(); release.wait(5); return result
    monkeypatch.setattr(dialog._service, "approve", approve)
    calls = []; monkeypatch.setattr(dialog._service, "execute", lambda *args, **kwargs: calls.append(True))
    dialog.apply_plan.click(); wait(ui.app, entered.is_set)
    dialog._stop(); release.set(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._approval_id and dialog.resume.isEnabled() and not calls
    assert "saved" in dialog.status.text().lower()


def test_shutdown_waits_for_child_to_settle(ui):
    from PySide6.QtWidgets import QDialog
    dialog = ui.open()
    class Child(QDialog):
        def request_parent_close(self, continuation): self.continuation = continuation; return False
    child = Child(dialog); dialog._child = child; child.show()
    child.finished.connect(lambda _: (setattr(dialog, "_child", None), dialog._finish_close()))
    dialog.request_background_shutdown()
    assert dialog.has_active_background_work() and dialog.isVisible()
    child.accept(); ui.app.processEvents()
    assert not dialog.has_active_background_work() and not dialog.isVisible()


def test_collection_uses_choice_mode_exact_inventory_and_provider_tab(ui, monkeypatch):
    from PySide6.QtWidgets import QDialog, QTabWidget, QWidget
    import qt_app.model_workspace_dialog as module
    captured = []
    class Child(QDialog):
        def __init__(self, registry, jobs, parent, **kwargs):
            super().__init__(parent); captured.append(kwargs); self.selected_import_choice = None
            self.tabs = QTabWidget(self)
            for name in ("Models", "Notes", "Provider Evidence"): self.tabs.addTab(QWidget(), name)
    monkeypatch.setattr(module, "ModelWorkspaceDialog", Child)
    dialog = ui.open(); dialog.read_source.click(); wait(ui.app, lambda: dialog._task is None)
    child = dialog._open_collection(True)
    assert captured[0]["collect_for_import"] is True
    assert captured[0]["swarm_folder_reader"]() is ui.inventory
    assert child.tabs.tabText(child.tabs.currentIndex()) == "Provider Evidence"
    child.selected_import_choice = ui.choice(); child.accept(); ui.app.processEvents()
    assert len(dialog._choices) == 1 and not ui.registry.snapshot()[0]["resources"]


def test_choose_swarm_folder_reuses_explicit_source_read(ui, monkeypatch):
    from PySide6.QtWidgets import QDialog, QTabWidget, QWidget
    import qt_app.model_workspace_dialog as module
    captured = []
    class Child(QDialog):
        def __init__(self, registry, jobs, parent, **kwargs):
            super().__init__(parent); captured.append(kwargs); self.selected_import_choice = None
            self.tabs = QTabWidget(self); self.tabs.addTab(QWidget(), "Models")
    monkeypatch.setattr(module, "ModelWorkspaceDialog", Child)
    dialog = ui.open()
    assert not dialog.choose_swarm_folder.isEnabled()
    dialog.read_source.click(); wait(ui.app, lambda: dialog._task is None)
    assert ui.reads == ["folders"] and dialog.choose_swarm_folder.isEnabled()
    dialog.choose_swarm_folder.click()
    assert captured[0]["initial_known_swarm_folders"] is True
    assert captured[0]["swarm_folder_reader"]() is ui.inventory
    assert ui.reads == ["folders"]
    dialog._child.reject(); ui.app.processEvents()


def test_swarm_folder_picker_shows_only_read_source_folders(ui):
    ui.env.workspace.save_destinations(str(ui.tmp / "different-saved-folder"), {},
        expected_registry=ui.registry.snapshot()[1])
    dialog = ui.open(); dialog.read_source.click(); wait(ui.app, lambda: dialog._task is None)
    dialog.choose_swarm_folder.click()
    child = dialog._child
    wait(ui.app, lambda: child._task is None and getattr(child, "_known_folders_dialog", None) is not None)
    picker = child._known_folders_dialog
    assert not picker.read_swarm.isVisible()
    assert picker.review.candidates
    assert all(row.uses_swarm for row in picker.review.candidates)
    assert not any("different-saved-folder" in row.path for row in picker.review.candidates)
    picker.reject(); child.reject(); ui.app.processEvents()


def test_recorded_swarm_folder_choice_reaches_combined_review_without_early_write(ui):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from qt_app.model_workspace_dialog import SelectedModelFilesDialog

    folder = ui.tmp / "models"; folder.mkdir()
    model = folder / "from-swarm.safetensors"; model.write_bytes(model_bytes())
    dialog = ui.open()
    QTest.mouseClick(dialog.read_source, Qt.LeftButton)
    wait(ui.app, lambda: dialog._task is None)
    assert ui.reads == ["folders"]
    QTest.mouseClick(dialog.choose_swarm_folder, Qt.LeftButton)
    child = dialog._child
    wait(ui.app, lambda: child._task is None and getattr(child, "_known_folders_dialog", None) is not None)
    picker = child._known_folders_dialog
    item = next(picker.folders.topLevelItem(index)
                for index in range(picker.folders.topLevelItemCount())
                if Path(picker.folders.topLevelItem(index).text(0)) == folder)
    QTest.mouseClick(picker.folders.viewport(), Qt.LeftButton, pos=picker.folders.visualItemRect(item).center())
    assert picker.preview.isEnabled()
    QTest.mouseClick(picker.preview, Qt.LeftButton)
    wait(ui.app, lambda: child._task is None and child._index_preview is not None)
    assert not picker.isVisible() and child._index_preview.root == folder
    assert not ui.registry.snapshot()[0]["resources"]
    child.role.setCurrentText("lora")
    child.family.setText("SDXL")
    QTest.mouseClick(child.assign_folder_button, Qt.LeftButton)
    QTest.mouseClick(child.select_page_button, Qt.LeftButton)
    assert child.apply_index_button.isEnabled()

    reviewed = []
    def confirm_file_scope():
        review = child._selection_review_dialog
        assert isinstance(review, SelectedModelFilesDialog)
        assert review.files.topLevelItemCount() == 1
        assert "lora / SDXL: 1" in review.type_summary.text()
        reviewed.append(True)
        QTest.mouseClick(review.confirm_button, Qt.LeftButton)

    QTimer.singleShot(0, confirm_file_scope)
    QTest.mouseClick(child.apply_index_button, Qt.LeftButton)
    wait(ui.app, lambda: dialog._child is None and bool(dialog._choices))
    assert reviewed == [True]
    assert dialog._choices[0]["kind"] == "registration"
    assert dialog._choice_files(dialog._choices[0])[0]["path"] == str(model)
    assert model.read_bytes() == model_bytes()
    assert not ui.registry.snapshot()[0]["resources"]
    QTest.mouseClick(dialog.review_plan, Qt.LeftButton)
    wait(ui.app, lambda: dialog._task is None)
    assert dialog.apply_plan.isEnabled(), dialog.status.text()
    assert "Source files: unchanged" in dialog.details.toPlainText()
    assert not ui.registry.snapshot()[0]["resources"]
    QTest.mouseClick(dialog.apply_plan, Qt.LeftButton)
    wait(ui.app, lambda: dialog._task is None)
    assert "completed" in dialog.summary.text().lower(), dialog.status.text()
    assert model.read_bytes() == model_bytes()
    assert len(ui.registry.snapshot()[0]["resources"]) == 1
    assert Path(dialog.saved_location.text().removeprefix("Saved import: ")).exists()


def test_organization_waits_for_saved_destinations_and_keeps_media_choice(ui):
    dialog = ui.open(); dialog._source_read(ui.inventory)
    dialog.add_import_choice(ui.choice())
    assert dialog.splitter.isVisible() and not dialog.start_hint.isVisible()
    dialog.organize.setChecked(True)
    assert not dialog.review_plan.isEnabled()
    assert "Choose Images or Video" in dialog.organization_readiness.text()
    dialog.media_type.setCurrentIndex(dialog.media_type.findData("Images"))
    assert dialog._choices[0]["media_type"] == "Images"
    assert not dialog.review_plan.isEnabled()
    assert "Folder Locations" in dialog.organization_readiness.text()
    ui.env.workspace.save_destinations(str(ui.tmp / "organized"), {}, expected_registry=ui.registry.snapshot()[1])
    dialog._update_actions()
    assert dialog.review_plan.isEnabled()
    assert "saved preferences" in dialog.organization_readiness.text()


def test_media_assignment_keeps_the_choice_being_edited_selected(ui):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    dialog = ui.open(); dialog._source_read(ui.inventory)
    dialog.add_import_choice(ui.choice())
    dialog.add_import_choice(ui.choice())
    dialog.optional_toggle.click(); dialog.organize.click()
    first = dialog.choices.topLevelItem(0)
    QTest.mouseClick(dialog.choices.viewport(), Qt.LeftButton,
                     pos=dialog.choices.visualItemRect(first).center())
    assert dialog.choices.currentItem().data(0, Qt.UserRole) == 0
    dialog.media_type.setFocus()
    QTest.keyClick(dialog.media_type, Qt.Key_Down)
    assert dialog._choices[0]["media_type"] == "Images"
    assert dialog.choices.currentItem().data(0, Qt.UserRole) == 0


def test_share_fast_inventory_is_passed_to_combined_builder(ui, monkeypatch):
    import core.model_import_builder as builder
    dialog = setup_review(ui); captured = []
    original = builder.build_import_plan
    def build(environment, source, choices, **kwargs):
        captured.append(kwargs)
        return original(environment, source, choices)  # keep synthetic file-only actions
    monkeypatch.setattr(builder, "build_import_plan", build)
    dialog.prepare_fast.setChecked(True); dialog.share_fast.setChecked(True)
    assert not dialog.review_plan.isEnabled()
    dialog.media_type.setCurrentIndex(dialog.media_type.findData("Images"))
    dialog.review_plan.click(); wait(ui.app, lambda: dialog._task is None)
    assert captured[-1]["share_fast_inventory"] is ui.inventory
    assert captured[-1]["prepare_fast"] and not captured[-1]["organize"]


def test_companion_choices_survive_review_and_removal_clears_dependencies(ui):
    from core.model_companion_readiness import CompanionChoice, CompanionReadinessRequest
    dialog = setup_review(ui)
    row = dialog._choice_files(dialog._choices[0])[0]
    request = CompanionReadinessRequest(row["resource_id"], choices=(CompanionChoice("main", row["resource_id"], row["path"], row["role"], row["family"]),))
    dialog.set_companion_choices(request)
    assert len(dialog._companion_requests) == 1 and dialog._review is None
    dialog.set_companion_choices(replace(request, target_id="test-profile"))
    assert len(dialog._companion_requests) == 1
    assert dialog._companion_requests[0]["request"]["target_id"] == "test-profile"
    dialog._remove_choice(); assert not dialog._companion_requests


def test_failed_source_read_retains_choices_without_old_source_authority(ui, monkeypatch):
    dialog = setup_review(ui)
    monkeypatch.setattr(ui.env.paths, "read", lambda: (_ for _ in ()).throw(OSError("Synthetic connection unavailable")))
    dialog.read_source.click(); wait(ui.app, lambda: dialog._task is None)
    assert len(dialog._choices) == 1 and dialog._source_binding is None and dialog._review is None
    assert not dialog.review_plan.isEnabled() and "unavailable" in dialog.status.text()


def test_folder_locations_is_canonical_and_requires_fresh_source_review(ui, monkeypatch):
    import qt_app.folder_locations as module
    dialog = setup_review(ui); calls = []
    monkeypatch.setattr(module, "open_folder_locations", lambda parent, **kwargs: calls.append((parent, kwargs)))
    dialog.folder_locations.click()
    assert calls[0][0] is dialog and calls[0][1]["registry"] is ui.registry
    assert calls[0][1]["focus"] == "default_destination"
    assert dialog._review is None and dialog._inventory is None and len(dialog._choices) == 1
    assert not dialog.apply_plan.isEnabled() and dialog.read_source.isEnabled()


def test_missing_destination_recovery_uses_visible_folder_editor_and_fresh_review(ui):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialogButtonBox, QPushButton
    from core.settings import AppSettings
    from qt_app.folder_locations import FolderLocationsDialog

    source_file = ui.tmp / "models" / "synthetic.safetensors"
    destination = ui.tmp / "organized"
    original = model_bytes()
    settings = AppSettings(ai_models_directory=str(ui.tmp / "models"))
    dialog = ui.open(settings=settings)
    dialog.read_source.click(); wait(ui.app, lambda: dialog._task is None)
    dialog.add_import_choice(ui.choice())
    dialog.optional_toggle.click()
    dialog.organize.click()
    assert "Choose Images or Video" in dialog.organization_readiness.text()
    dialog.media_type.setCurrentIndex(dialog.media_type.findData("Images"))
    assert not dialog.review_plan.isEnabled()
    assert "Folder Locations" in dialog.organization_readiness.text()

    visited = []
    def configure_folder():
        editor_dialog = next((widget for widget in QApplication.topLevelWidgets()
                              if isinstance(widget, FolderLocationsDialog) and widget.isVisible()), None)
        if editor_dialog is None:
            QTimer.singleShot(10, configure_folder)
            return
        visited.append(editor_dialog.windowTitle())
        editor = editor_dialog.editor
        assert editor.task_nav.currentItem().text() == "New model folders"
        assert editor.fields["default_destination"].isVisible()
        editor.fields["default_destination"].setText(str(destination))
        save = next(button for button in editor.findChildren(QPushButton)
                    if button.text() == "Save Model Settings")
        QTest.mouseClick(save, Qt.LeftButton)
        assert ui.registry.snapshot()[0]["workspace"]["default_destination"] == str(destination)
        close = editor_dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)
        QTest.mouseClick(close, Qt.LeftButton)

    QTimer.singleShot(0, configure_folder)
    QTest.mouseClick(dialog.folder_locations, Qt.LeftButton)
    assert visited == ["Setup · Libraries & Storage"]
    assert len(dialog._choices) == 1 and dialog._choices[0]["media_type"] == "Images"
    assert not dialog.review_plan.isEnabled() and dialog._source_binding is None
    assert source_file.read_bytes() == original
    assert not ui.registry.snapshot()[0]["resources"]

    dialog.read_source.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.review_plan.isEnabled(), dialog.organization_readiness.text()
    dialog.review_plan.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.apply_plan.isEnabled(), dialog.status.text()
    assert any(step.kind == "move" for step in dialog._plan.steps)
    assert source_file.read_bytes() == original
    assert not ui.registry.snapshot()[0]["resources"]

    dialog.apply_plan.click(); wait(ui.app, lambda: dialog._task is None)
    assert "completed" in dialog.summary.text().lower(), dialog.status.text()
    saved = Path(dialog.saved_location.text().removeprefix("Saved import: "))
    assert saved.exists()
    assert (destination / source_file.name).read_bytes() == original
    resources = list(ui.registry.snapshot()[0]["resources"].values())
    assert len(resources) == 1
    reopened = ui.open(settings=settings)
    reopened.open_saved_import(saved); wait(ui.app, lambda: reopened._task is None)
    assert reopened._approval_id == saved.parent.name
    assert reopened.steps.topLevelItemCount() == dialog.steps.topLevelItemCount()


def test_visible_folder_change_collection_retains_exact_choices_and_no_write(ui, monkeypatch):
    from PySide6.QtWidgets import QDialog
    import qt_app.swarm_model_paths_dialog as module
    from dataclasses import asdict
    dialog = setup_review(ui); calls = []
    class Child(QDialog):
        def __init__(self, manager, parent, **kwargs):
            super().__init__(parent); calls.append(kwargs)
            self.selected_import_choice = {"mode": "single", "inventory": asdict(ui.inventory),
                "values": dict(ui.inventory.values), "model_root": ui.inventory.model_root, "prepared_steps": []}
    monkeypatch.setattr(module, "SwarmModelPathsDialog", Child)
    dialog.review_folders.click(); child = dialog._child
    assert calls[0]["collect_for_import"] is True and calls[0]["service"] is ui.env.paths
    assert calls[0]["model_registry"] is ui.registry and calls[0]["jobs"] is ui.jobs
    child.accept(); ui.app.processEvents()
    assert dialog._path_choice["inventory"] == asdict(ui.inventory) and dialog._review is None
    assert not ui.registry.snapshot()[0]["resources"]
    dialog._storage_mode = "tiered"; dialog._update_actions()
    assert not dialog.review_folders.isEnabled() and "Share prepared Fast" in dialog.review_folders.toolTip()


def test_import_dialog_1080p_states(ui, monkeypatch):
    import qt_visual_test as visual
    from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics
    from qt_app.theme import apply_theme
    previous_font, previous_palette = ui.app.font(), ui.app.palette()
    previous_style = ui.app.styleSheet()
    previous_contrast = ui.app.property("collectigenHighContrast")
    if os.name == "nt":
        # Match the established visual harness's Windows offscreen font setup.
        font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
        ui.app.setFont(QFont("Segoe UI", 10))
        assert QFontMetrics(ui.app.font()).inFontUcs4(ord("A"))
    output = Path(os.environ.get("COLLECTIGEN_IMPORT_UI_CAPTURE_DIR", ui.tmp / "captures"))
    output.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(visual, "OUTPUT", output)
    reports = []
    selected_states = set(filter(None, os.environ.get("COLLECTIGEN_IMPORT_UI_CAPTURE_STATES", "").split(",")))
    def capture(dialog, name, width=1220, height=850):
        if selected_states and name not in selected_states: return
        reports.append(visual.capture(ui.app, dialog, "1080p_import_" + name, width, height))
    try:
        apply_theme(ui.app, "dark", False)
        dialog = ui.open(); capture(dialog, "empty_dark", height=390)
        dialog.read_source.click(); wait(ui.app, lambda: dialog._task is None); capture(dialog, "source_read", height=390)
        dialog.add_import_choice(ui.choice())
        dialog.review_plan.click(); wait(ui.app, lambda: dialog._task is None); capture(dialog, "review_dark")
        from core import training_anima as anima
        from core.model_companion_readiness import CompanionChoice, CompanionReadinessRequest
        from qt_app.model_companion_readiness_dialog import ModelCompanionReadinessDialog
        row = dialog._choice_files(dialog._choices[0])[0]
        with monkeypatch.context() as scoped:
            scoped.setattr(anima, "BASE_ID", row["resource_id"])
            request = CompanionReadinessRequest(row["resource_id"], "training", anima.RESOURCE_PROFILE_ID,
                anima.RESOURCE_ADAPTER_ID, anima.SOURCE_REVISION,
                (CompanionChoice("main", row["resource_id"], row["path"], "unet", "Anima"),))
            planned = ModelCompanionReadinessDialog(ui.registry, ui.jobs, row["resource_id"], dialog,
                collect_for_import=True, initial_request=request)
            planned.show(); wait(ui.app, lambda: planned._task is None and planned.report is not None)
            capture(planned, "planned_resources_dark", 1360, 880)
            apply_theme(ui.app, "light", False); capture(planned, "planned_resources_light", 1360, 880)
            planned.reject(); ui.app.processEvents()
        apply_theme(ui.app, "light", False); capture(dialog, "review_light")
        apply_theme(ui.app, "dark", False)
        review = dialog._review
        service = dialog._service
        original_execute = service.execute
        entered, release = Event(), Event()
        def working(_identity, *, progress=None, **kwargs):
            entered.set()
            if progress: progress(1, 3, "Synthetic model verification")
            release.wait(5)
            return ImportRun("recoverable", (StepResult(review.plan.steps[0].step_id, "recoverable",
                message="Synthetic interrupted operation; exact saved receipt remains available."),), "a" * 64, "Stopped at a safe boundary.")
        monkeypatch.setattr(service, "execute", working)
        dialog.apply_plan.click()
        wait(ui.app, entered.is_set); capture(dialog, "working")
        dialog._stop(); release.set(); wait(ui.app, lambda: dialog._task is None); capture(dialog, "recoverable")
        monkeypatch.setattr(service, "execute", original_execute)
        dialog.resume.click(); wait(ui.app, lambda: dialog._task is None)
        capture(dialog, "completed")
        saved = Path(dialog.saved_location.text().removeprefix("Saved import: "))
        reopened = ui.open(); reopened.open_saved_import(saved); wait(ui.app, lambda: reopened._task is None)
        capture(reopened, "saved_open")
        reopened._failed("Synthetic source settings changed. Read Source / Folders and review the affected choices again.")
        capture(reopened, "held")
        revised = synthetic_revision(reopened, ui)
        reopened._pending_revision = True; reopened._remaining_reviewed(revised); reopened._update_actions()
        capture(reopened, "remaining_cleanup_dark")
        apply_theme(ui.app, "light", False); capture(reopened, "remaining_cleanup_light")
        apply_theme(ui.app, "dark", False)
        from qt_app.model_workspace_dialog import ModelWorkspaceDialog
        for collect, name in ((False, "models_import_launcher"), (True, "choice_only_models")):
            workspace = ModelWorkspaceDialog(ui.registry, ui.jobs, collect_for_import=collect)
            workspace.show(); wait(ui.app, lambda: workspace._task is None and hasattr(workspace, "_settings_snapshot"))
            capture(workspace, name, 1560, 900)
            workspace._allow_note_close = True; workspace.reject(); ui.app.processEvents()
        from qt_app.model_selector_dialog import ModelSelectorDialog
        selector = ModelSelectorDialog(ui.registry, ui.jobs, role="lora", collect_for_import=True)
        selector.show(); wait(ui.app, lambda: selector._task is None and bool(selector._rows))
        selector.models.setCurrentItem(selector.models.topLevelItem(0))
        capture(selector, "registered_choice_dark", 1360, 900)
        apply_theme(ui.app, "light", False); capture(selector, "registered_choice_light", 1360, 900)
        selector.reject(); ui.app.processEvents()
        paths = ("qt_app/model_import_plan_dialog.py", "tests/test_model_import_plan_ui.py",
            "core/model_import_plan.py", "core/model_import_receipts.py", "core/model_import_actions.py",
            "core/model_import_builder.py", "core/model_import_storage_actions.py",
            "core/model_companion_readiness.py", "qt_app/model_companion_readiness_dialog.py",
            "tests/test_model_companion_readiness.py", "tests/test_model_companion_readiness_ui.py",
            "qt_app/model_selector_dialog.py", "tests/test_model_selector_ui.py")
        (output / "report.json").write_text(json.dumps({"scope": "synthetic combined import dialog",
            "font": ui.app.font().family(), "source_sha256": {path: hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in paths},
            "captures": reports}, indent=2), encoding="utf-8")
        assert reports and all(not row["issues"] for row in reports), reports
        assert all(row["actual_size"][0] <= 1920 and row["actual_size"][1] <= 1000 for row in reports)
    finally:
        ui.app.setFont(previous_font)
        ui.app.setPalette(previous_palette)
        ui.app.setStyleSheet(previous_style)
        ui.app.setProperty("collectigenHighContrast", previous_contrast)


def saved_dialog(ui):
    dialog = setup_review(ui)
    dialog._approval_id = dialog._service.approve(dialog._review, confirmed=True)
    dialog._displayed_revision = dialog._approval_id
    dialog._approved_plan = dialog._plan
    dialog._review = None; dialog._show_saved_location(); dialog._update_actions()
    return dialog


def test_saved_import_focuses_recorded_steps_without_empty_draft(ui):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    dialog = setup_review(ui)
    plan = dialog._plan
    identity = dialog._service.approve(dialog._review, confirmed=True)
    dialog._saved_opened((identity, plan, identity, {}))
    dialog._update_actions()
    assert not dialog.selection_panel.isVisible()
    assert dialog.steps.isVisible() and dialog.selected_step_summary.isVisible()
    assert dialog.show_exact_details.isVisible() and not dialog.details.isVisible()
    dialog.show_exact_details.setFocus()
    QTest.keyClick(dialog.show_exact_details, Qt.Key_Space)
    assert dialog.details.isVisible()
    assert dialog.review_remaining.isVisible() and dialog.resume.isVisible()
    assert not dialog.review_plan.isVisible()
    assert dialog.open_saved.isEnabled()

    dialog._invalidate("Starting another import.")
    dialog.add_import_choice(ui.choice())
    assert dialog.selection_panel.isVisible() and dialog.review_plan.isVisible()


def synthetic_revision(dialog, ui):
    """Issued-DTO UI fixture; canonical proof/eligibility is tested in core."""
    first = dialog._plan.steps[0]
    victim = {"entry_id": "synthetic-victim", "resource_id": "sha256:" + "b" * 64,
        "path": str(ui.tmp / "fast" / "least-used.safetensors"), "size": 1024,
        "file_state": [1, 2, 3], "last_successful_use": "2026-09-01"}
    cache = ImportStep("prepare_fast", "manual_cache", (first.step_id,), {},
        {"action": "prepare_cache", "cleanup": [victim], "archive_originals": "retained",
         "manual_external_use_pin": True, "destinations": [str(ui.tmp / "fast" / "selected.safetensors")]})
    plan = replace(dialog._plan, steps=(first, cache))
    rows = (StepResult(first.step_id, "completed", first.expected_effects, message="Exact earlier operation reverified; it will not repeat."),
        StepResult(cache.step_id, "ready", cache.expected_effects, message="Remove only the displayed least-used Fast copy, then prepare the complete selected set."))
    return RevisionReview("synthetic-review", dialog._approval_id, dialog._displayed_revision,
        "c" * 64, 1, ui.registry.snapshot()[1], plan, rows, "d" * 64)


def test_saved_revision_token_is_sent_unchanged_to_resume(ui, monkeypatch):
    dialog = saved_dialog(ui); seen = []
    displayed = dialog._displayed_revision
    def resume(identity, *, expected_revision, **kwargs):
        seen.append((identity, expected_revision))
        raise RuntimeError("The displayed import revision is stale. Reopen it before continuing.")
    monkeypatch.setattr(dialog._service, "resume", resume)
    dialog.resume.click(); wait(ui.app, lambda: dialog._task is None)
    assert seen == [(dialog._approval_id, displayed)]
    assert dialog._displayed_revision == displayed and "stale" in dialog.status.text()
    assert not ui.registry.snapshot()[0]["resources"]


def test_remaining_review_shows_exact_victims_and_approval_resumes_new_token(ui, monkeypatch):
    import core.model_import_builder as builder
    dialog = saved_dialog(ui); revised = synthetic_revision(dialog, ui); calls = []
    baseline = dialog._approved_plan
    def propose(environment, service, identity, **kwargs):
        calls.append(("propose", kwargs["expected_revision"]))
        return revised.plan
    monkeypatch.setattr(builder, "propose_remaining_import_plan", propose, raising=False)
    monkeypatch.setattr(dialog._service, "review_remaining", lambda identity, plan, **kwargs: revised)
    def approve(review, *, confirmed, **kwargs):
        assert confirmed and review is revised
        calls.append(("approve", review.plan.steps[0]))
        return "e" * 64
    def resume(identity, *, expected_revision, **kwargs):
        calls.append(("resume", expected_revision))
        return ImportRun("completed", tuple(replace(row, status="completed") for row in revised.steps), "a" * 64, "Synthetic remaining work complete.")
    monkeypatch.setattr(dialog._service, "approve_revision", approve)
    monkeypatch.setattr(dialog._service, "resume", resume)
    dialog.review_remaining.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._revision_review is revised and not dialog.resume.isEnabled()
    assert dialog._plan.steps[0] == baseline.steps[0]
    assert "Fast copies proposed for removal: 1" in dialog.summary.text()
    assert dialog.show_exact_details.isChecked() and dialog.details.isVisible()
    assert "least-used.safetensors" in dialog.details.toPlainText() and "Size: 1024" in dialog.details.toPlainText()
    assert "least-used.safetensors" in dialog.details.toPlainText().splitlines()[3]
    assert dialog.prepare_fast.isChecked()
    assert "Keep Warm" in dialog.status.text() and "Archive originals" in dialog.status.text()
    assert calls == [("propose", dialog._displayed_revision)]
    dialog.apply_plan.click(); wait(ui.app, lambda: dialog._task is None and dialog._approval_id is None)
    assert calls[-2:] == [("approve", baseline.steps[0]), ("resume", "e" * 64)]
    assert dialog._displayed_revision == "e" * 64


def test_saved_revision_names_omitted_fast_work_separately_from_cleanup(ui):
    dialog = saved_dialog(ui)
    registration = dialog._approved_plan.steps[0]
    selected = [
        {"resource_id": "sha256:" + marker * 64, "archive_path": str(ui.tmp / f"{marker}.safetensors"),
         "role": "lora", "family": "SDXL", "media_type": "Images"}
        for marker in ("a", "b")]
    cache = ImportStep("prepare_fast", "manual_cache", (registration.step_id,),
        {"requirements": {"resources": selected, "qualification": "unknown"}, "approved_cleanup": []},
        {"action": "prepare_cache", "cleanup": [], "destinations": []})
    original = replace(dialog._approved_plan, steps=(registration, cache))
    revised_cache = replace(cache, choices={"requirements": {"resources": selected[:1],
        "qualification": "unknown"}, "approved_cleanup": []})
    revised = replace(original, steps=(registration, revised_cache))
    dialog._approved_plan = original
    review = RevisionReview("synthetic-fast-correction", dialog._approval_id, dialog._displayed_revision,
        "c" * 64, 0, ui.registry.snapshot()[1], revised,
        (StepResult(registration.step_id, "ready", registration.expected_effects),
         StepResult(cache.step_id, "ready", revised_cache.expected_effects)), "d" * 64)

    dialog._remaining_reviewed(review)

    assert "Planned Fast preparation omitted for 1 excluded file" in dialog.summary.text()
    assert "no existing Fast copy removed" in dialog.summary.text()
    assert "No Fast copies are proposed for removal" in dialog.summary.text()


def test_reopened_saved_fast_hold_opens_exact_native_review_without_resuming(ui, monkeypatch):
    from PySide6.QtWidgets import QDialog
    dialog = saved_dialog(ui)
    registration = dialog._approved_plan.steps[0]
    cache = ImportStep("prepare_fast", "manual_cache", (registration.step_id,),
        {"requirements": {"resources": [], "qualification": "unknown"}, "approved_cleanup": []},
        {"action": "prepare_cache", "cleanup": []})
    plan = replace(dialog._approved_plan, steps=(registration, cache))
    operation = "a" * 32
    reference = {"operation_id": operation}
    receipt = OwnerReceipt("manual_cache", operation, "synthetic", "b" * 64,
        {"canonical_reference": reference})
    children = []
    def open_exact(operation_id, parent):
        child = QDialog(parent); child.show(); children.append((operation_id, child)); return child
    dialog._open_fast_recovery = open_exact
    monkeypatch.setattr(ModelImportPlanService, "recorded_fast_recovery",
        lambda _self, identity, *, expected_revision: receipt)
    monkeypatch.setattr(ui.env, "check_reference", lambda saved, locator: reference)
    monkeypatch.setattr(ui.env.cache, "_operation_reference", lambda snapshot, operation_id: reference)
    monkeypatch.setattr(ModelImportPlanService, "resume", lambda *_args, **_kwargs:
        pytest.fail("opening Fast Recovery must not resume the import"))
    dialog._saved_opened((dialog._approval_id, plan, dialog._displayed_revision,
        {registration.step_id: "completed", cache.step_id: "recoverable"}))
    dialog._update_actions()

    assert dialog.review_fast_recovery.isVisible() and dialog.review_fast_recovery.isEnabled()
    dialog.review_fast_recovery.click()
    wait(ui.app, lambda: dialog._task is None and bool(children))
    assert children[0][0] == operation and dialog._child is children[0][1]
    assert not dialog.resume.isEnabled()  # Native review is still open.
    children[0][1].reject(); ui.app.processEvents()
    assert dialog.resume.isEnabled()
    assert "no import step restarted automatically" in dialog.status.text()


def test_optional_saved_sharing_omission_needs_fresh_explicit_choice(ui, monkeypatch):
    import core.model_import_builder as builder
    from core.model_resource_registry import ModelResourceError
    dialog = saved_dialog(ui)
    registration = dialog._approved_plan.steps[0]
    paths = ImportStep("share_paths", "paths", (registration.step_id,),
        {"mode": "tiered"}, {"action": "share_model_paths"})
    plan = replace(dialog._approved_plan, steps=(registration, paths))
    def capability(_plan, _step_id, *, allow_omit_terminal_paths=False):
        if not allow_omit_terminal_paths:
            raise ModelResourceError("Optional sharing needs an explicit omission choice.")
        return {}
    monkeypatch.setattr(builder, "saved_file_correction_moves", capability)
    dialog._saved_opened((dialog._approval_id, plan, dialog._displayed_revision,
        {registration.step_id: "not_started", paths.step_id: "not_started"}))
    dialog.steps.setCurrentItem(dialog.steps.topLevelItem(0))
    assert dialog.omit_saved_sharing.isVisible() and not dialog.omit_saved_sharing.isChecked()
    assert dialog.correct_saved_files.isVisible() and not dialog.correct_saved_files.isEnabled()
    dialog.omit_saved_sharing.click()
    assert dialog.correct_saved_files.isEnabled()
    dialog.steps.setCurrentItem(dialog.steps.topLevelItem(1))
    assert not dialog.omit_saved_sharing.isChecked() and not dialog.correct_saved_files.isVisible()
    dialog.steps.setCurrentItem(dialog.steps.topLevelItem(0))
    assert dialog.omit_saved_sharing.isVisible() and not dialog.correct_saved_files.isEnabled()


def test_saved_fast_recovery_refuses_canonical_owner_mismatch(ui, monkeypatch):
    dialog = saved_dialog(ui)
    operation = "a" * 32
    receipt = OwnerReceipt("manual_cache", operation, "synthetic", "b" * 64,
        {"canonical_reference": {"operation_id": operation}})
    opened = []
    dialog._open_fast_recovery = lambda operation_id, parent: opened.append(operation_id)
    monkeypatch.setattr(ModelImportPlanService, "recorded_fast_recovery",
        lambda _self, identity, *, expected_revision: receipt)
    monkeypatch.setattr(ui.env, "check_reference", lambda saved, locator: {"operation_id": operation})
    monkeypatch.setattr(ui.env.cache, "_operation_reference", lambda snapshot, operation_id: {"operation_id": "foreign"})
    dialog._review_fast_recovery()
    wait(ui.app, lambda: dialog._task is None)
    assert not opened
    assert "no longer matches its exact native operation" in dialog.status.text()


def test_failed_remaining_review_restores_approved_plan_for_owner_recovery(ui, monkeypatch):
    import core.model_import_builder as builder
    dialog = saved_dialog(ui); baseline, token = dialog._plan, dialog._displayed_revision
    monkeypatch.setattr(builder, "propose_remaining_import_plan", lambda *args, **kwargs:
        (_ for _ in ()).throw(RuntimeError("Resolve the existing bound owner before revising remaining work.")), raising=False)
    dialog.review_remaining.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._plan == baseline and dialog._displayed_revision == token
    assert dialog.resume.isEnabled() and not dialog.apply_plan.isEnabled()
    assert "bound owner" in dialog.status.text()


def test_folder_editor_preserves_saved_prefix_and_revision(ui, monkeypatch):
    import qt_app.folder_locations as module
    dialog = saved_dialog(ui); saved = (dialog._approval_id, dialog._displayed_revision, dialog._plan)
    monkeypatch.setattr(module, "open_folder_locations", lambda *args, **kwargs: None)
    dialog.folder_locations.click()
    assert (dialog._approval_id, dialog._displayed_revision, dialog._plan) == saved
    assert dialog.review_remaining.isEnabled() and not dialog.resume.isEnabled()
    assert not dialog.remove_choice.isEnabled() and not dialog.choose_files.isEnabled()


def test_late_cancel_after_revision_save_retains_token_without_auto_resume(ui, monkeypatch):
    dialog = saved_dialog(ui); review = synthetic_revision(dialog, ui)
    dialog._pending_revision = True; dialog._remaining_reviewed(review); dialog._update_actions()
    entered, release = Event(), Event(); resumed = []
    def approve(*args, **kwargs): entered.set(); release.wait(5); return "e" * 64
    monkeypatch.setattr(dialog._service, "approve_revision", approve)
    monkeypatch.setattr(dialog._service, "resume", lambda *args, **kwargs: resumed.append(True))
    dialog.apply_plan.click(); wait(ui.app, entered.is_set)
    dialog.stop.click(); release.set(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._displayed_revision == "e" * 64 and not resumed and dialog.resume.isEnabled()
    assert dialog._approved_plan == review.plan and "saved" in dialog.status.text()


def test_revision_approval_failure_never_resumes_unapproved_candidate(ui, monkeypatch):
    dialog = saved_dialog(ui); old_plan, old_token = dialog._plan, dialog._displayed_revision
    revised = synthetic_revision(dialog, ui)
    dialog._pending_revision = True; dialog._remaining_reviewed(revised); dialog._update_actions()
    monkeypatch.setattr(dialog._service, "approve_revision", lambda *args, **kwargs:
        (_ for _ in ()).throw(RuntimeError("Exact cleanup victims changed after review.")))
    dialog.apply_plan.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._plan == old_plan and dialog._displayed_revision == old_token
    assert dialog._revision_review is None and not dialog.apply_plan.isEnabled()
    assert "victims changed" in dialog.status.text()


def test_required_resources_for_new_exact_model_uses_planning_collector(ui, monkeypatch):
    from core import training_anima as anima
    dialog = setup_review(ui)
    identity = dialog._choice_files(dialog._choices[0])[0]["resource_id"]
    monkeypatch.setattr(anima, "BASE_ID", identity)
    dialog.required_resources.click(); child = dialog._child
    wait(ui.app, lambda: child._task is None and child.report is not None)
    assert child.collect_for_import and not child.recheck.isVisible()
    child.goal.setCurrentIndex(child.goal.findData("training"))
    profile = next(index for index in range(child.profile.count()) if child.profile.itemData(index)[2] == anima.RESOURCE_ADAPTER_ID)
    child.profile.setCurrentIndex(profile)
    assert child.report.held and child.report.qualification == "unknown"
    child.prepare.click(); ui.app.processEvents()
    assert dialog._child is None and len(dialog._companion_requests) == 1
    assert dialog._companion_requests[0]["request"]["adapter_id"] == anima.RESOURCE_ADAPTER_ID
    assert not ui.registry.snapshot()[0]["resources"]
