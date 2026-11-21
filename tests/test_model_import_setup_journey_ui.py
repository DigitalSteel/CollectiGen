"""Synthetic Setup-to-SwarmUI model import through visible controls only."""

from __future__ import annotations

import time
import json
import os
import hashlib
from pathlib import Path
from threading import Event

import pytest

from tests.test_model_workspace import model_bytes


def test_unenrolled_swarm_import_opens_setup_and_returns_to_explicit_source_read(
    monkeypatch,tmp_path,qt_test_scope,
):
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QScrollArea
    import core.paths as paths
    from core.model_import_actions import ImportActionEnvironment
    from core.model_resource_registry import ModelResourceRegistry
    from core.settings import AppSettings
    from core.swarm_model_paths import ModelPathInventory,ROLE_FIELDS
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_import_plan_dialog import ModelImportPlanDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    registry_path=tmp_path/"profile"/"model_resources.json"
    monkeypatch.setattr(paths,"MODEL_RESOURCES_PATH",registry_path)
    folder=tmp_path/"swarm-models"; folder.mkdir()
    connected=[False]; reads=[]
    binding={"server_id":"synthetic","source_revision":"setup-return"}
    class Paths:
        def read(self):
            reads.append("folders")
            if not connected[0]:
                raise ValueError("No enrolled SwarmUI source is available")
            return ModelPathInventory(str(folder),{key:"" for key in ROLE_FIELDS},dict(binding),"a"*64)
    original_init=ModelImportPlanDialog.__init__
    def synthetic_import(self,registry,jobs,parent=None,**kwargs):
        environment=ImportActionEnvironment(registry,Paths(),source_binding_reader=lambda:dict(binding))
        original_init(self,registry,jobs,parent,environment=environment,**kwargs)
    monkeypatch.setattr(ModelImportPlanDialog,"__init__",synthetic_import)
    settings=AppSettings(ai_models_directory=str(folder))
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    window=qt_test_scope.show(TagManagerWindow(settings=settings,genuinely_new_profile=False))
    window.resize(1920,1080)
    def choose_list(view,label):
        item=next(view.item(index) for index in range(view.count()) if label in view.item(index).text())
        view.scrollToItem(item)
        QTest.mouseClick(view.viewport(),Qt.LeftButton,pos=view.visualItemRect(item).center())
    choose_list(window.navigation,"Setup"); qt_test_scope.settle()
    page=window.setup_page
    choose_list(page.navigator.section_list,"AI Tools & Models"); qt_test_scope.settle()
    tabs=page.ai_sections.tabBar()
    index=next(index for index in range(tabs.count()) if tabs.tabText(index)=="Model Locations")
    QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(index).center())
    parent=page.models_workspace_button.parentWidget()
    while parent is not None:
        if isinstance(parent,QScrollArea): parent.ensureWidgetVisible(page.models_workspace_button)
        parent=parent.parentWidget()
    qt_test_scope.settle()

    phase=["models"]; errors=[]; retained=[None,None]
    deadline=time.monotonic()+35
    def drive():
        try:
            assert time.monotonic()<deadline,(phase[0],reads)
            widgets=QApplication.topLevelWidgets()
            workspace=next((item for item in widgets if isinstance(item,ModelWorkspaceDialog)
                            and not item.collect_for_import),None)
            plan=next((item for item in widgets if isinstance(item,ModelImportPlanDialog)),None)
            if phase[0]=="models" and workspace is not None and workspace.isVisible():
                if workspace._task is not None or not workspace._registry_loaded:return
                retained[0]=workspace
                if workspace.start_panel.isVisible():
                    phase[0]="add"; QTest.mouseClick(workspace.start_add_button,Qt.LeftButton)
                else:
                    phase[0]="import"; QTest.mouseClick(workspace.empty_swarm_button,Qt.LeftButton)
            elif phase[0]=="add" and workspace is not None:
                phase[0]="import"; QTest.mouseClick(workspace.start_swarm_button,Qt.LeftButton)
            elif phase[0]=="import" and plan is not None and plan.isVisible():
                retained[1]=plan
                assert plan.open_setup.isVisible() and plan.open_setup.isEnabled()
                phase[0]="failed"; QTest.mouseClick(plan.read_source,Qt.LeftButton)
            elif phase[0]=="failed" and plan is not None and plan._task is None:
                assert "No enrolled SwarmUI source" in plan.status.text()
                assert not plan.choose_swarm_folder.isEnabled()
                phase[0]="setup"; QTest.mouseClick(plan.open_setup,Qt.LeftButton)
            elif phase[0]=="setup":
                assert retained[0] is workspace and retained[1] is plan
                assert not workspace.isVisible() and not plan.isVisible()
                panel=window.setup_page.swarm_runtime
                if not panel.return_to_request_button.isEnabled():return
                assert panel.return_to_request_button.text()=="Return to Model Import"
                assert getattr(window,"_model_import_setup_return",None) is not None
                phase[0]="setup_reentry"
                QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(index).center())
                QTest.mouseClick(page.models_workspace_button,Qt.LeftButton)
            elif phase[0]=="setup_reentry":
                panel=window.setup_page.swarm_runtime
                assert retained[0] is workspace and retained[1] is plan
                assert not workspace.isVisible() and not plan.isVisible()
                assert page.ai_sections.tabText(page.ai_sections.currentIndex()).replace("&&","&")=="Generate & Remix"
                connected[0]=True
                phase[0]="returned"; QTest.mouseClick(panel.return_to_request_button,Qt.LeftButton)
            elif phase[0]=="returned" and plan is not None and plan.isVisible():
                assert workspace.isVisible() and retained==[workspace,plan]
                assert window._model_import_setup_return is None
                assert plan._source_binding is None and not plan.choose_swarm_folder.isEnabled()
                assert reads==["folders"]
                phase[0]="read_again"; QTest.mouseClick(plan.read_source,Qt.LeftButton)
            elif phase[0]=="read_again" and plan is not None and plan._source_binding is not None:
                assert reads==["folders","folders"]
                assert plan.choose_swarm_folder.isEnabled()
                assert not ModelResourceRegistry(registry_path).snapshot()[0]["resources"]
                phase[0]="done"; driver.stop(); plan.reject(); workspace.reject()
        except Exception as exc:
            errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            if retained[1] is not None:retained[1].reject()
            if retained[0] is not None:retained[0].reject()

    driver=qt_test_scope.own_timer(QTimer()); driver.setInterval(25); driver.timeout.connect(drive)
    try:
        driver.start()
        QTest.mouseClick(page.models_workspace_button,Qt.LeftButton)
        while phase[0]!="done" and not errors and time.monotonic()<deadline:
            qt_test_scope.settle()
        assert not errors,"\n".join(errors)
        assert phase[0]=="done"
    finally:
        driver.stop()
        for dialog in reversed(retained):
            if dialog is not None and dialog.isVisible(): dialog.reject()
        for section in tuple(page._dirty_sections):
            page._discard_section(section)


@pytest.mark.parametrize("mode", ("in_place", "in_place_from_unenrolled", "video_organization", "video_interrupted", "video_mixed", "selected_recovery", "saved_organized_recovery", "saved_fast_recovery", "saved_fast_owner_recovery", "saved_sharing_omission"))
def test_setup_recorded_swarm_folder_import_and_saved_result(monkeypatch, tmp_path, qt_test_scope, mode):
    from PySide6.QtCore import Qt, QTimer, QPoint
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog, QScrollArea, QFileDialog
    import core.paths as paths
    from core.model_import_actions import ImportActionEnvironment
    from core.model_cache import ModelCacheService
    from core.model_use_leases import cache_state
    from core.model_resource_registry import ModelResourceRegistry
    from core.model_workspace import ModelWorkspace
    from core.settings import AppSettings
    from core.swarm_model_paths import ModelPathInventory, ROLE_FIELDS
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_import_plan_dialog import ModelImportPlanDialog, SavedModelImportPicker, SplitModelImportChoiceDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog, SelectedModelFilesDialog

    selected_recovery = mode == "selected_recovery"
    fast_owner_recovery = mode == "saved_fast_owner_recovery"
    sharing_omission = mode == "saved_sharing_omission"
    fast_recovery = mode in ("saved_fast_recovery", "saved_fast_owner_recovery", "saved_sharing_omission")
    saved_recovery = mode in ("saved_organized_recovery", "saved_fast_recovery", "saved_fast_owner_recovery", "saved_sharing_omission")
    organize_video = mode not in ("in_place", "in_place_from_unenrolled", "selected_recovery")
    from_unenrolled = mode == "in_place_from_unenrolled"
    connected = [not from_unenrolled]
    interrupt = mode == "video_interrupted"
    mixed = mode == "video_mixed"
    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    folder = tmp_path / "swarm-models"; folder.mkdir()
    model = folder / "selected.safetensors"; content = model_bytes(); model.write_bytes(content)
    image_model = folder / "image.safetensors"
    image_content = model_bytes()[:-1] + b"5"
    if mixed or selected_recovery or saved_recovery: image_model.write_bytes(image_content)
    registry_path = tmp_path / "profile" / "model_resources.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    registry = ModelResourceRegistry(registry_path)
    video_root = tmp_path / "video-destination"
    video_model = video_root / "Main Models" / model.name
    image_target = [None]
    if organize_video:
        ModelWorkspace(registry).save_destinations(str(tmp_path / "image-default"), {},
            expected_registry=registry.snapshot()[1], family_destinations={"Video:Wan2.2": str(video_root)},
            storage_policy=({"mode": "tiered", "fast_root": str(tmp_path / "fast"),
                "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0} if fast_recovery else None))
    source = {"server_id": "synthetic", "source_revision": "setup-journey"}
    reads = []

    class Paths:
        def read(self):
            reads.append("folders")
            if not connected[0]:
                raise ValueError("No enrolled SwarmUI source is available")
            return ModelPathInventory(str(folder), {key: "" for key in ROLE_FIELDS}, dict(source), "a" * 64)

    original_init = ModelImportPlanDialog.__init__

    def synthetic_import(self, registry, jobs, parent=None, **kwargs):
        environment = ImportActionEnvironment(registry, Paths(), source_binding_reader=lambda: dict(source))
        original_init(self, registry, jobs, parent, environment=environment, **kwargs)

    monkeypatch.setattr(ModelImportPlanDialog, "__init__", synthetic_import)
    move_reached, release_move = Event(), Event()
    original_progress = ModelImportPlanDialog._progress
    pause_once = [False]
    def pause_after_recorded_registration(job):
        report = original_progress(job)
        def update(done, total, label):
            report(done, total, label)
            if interrupt and label == "Import: move" and not pause_once[0]:
                pause_once[0] = True
                move_reached.set()
                assert release_move.wait(10), "The visible Stop action did not release the paused step"
        return update
    monkeypatch.setattr(ModelImportPlanDialog, "_progress", staticmethod(pause_after_recorded_registration))
    native_finish_prepare = ModelCacheService._finish_prepare
    interrupted_fast_once = [False]
    def interrupt_bound_fast(self, *args, **kwargs):
        if fast_owner_recovery and not interrupted_fast_once[0]:
            interrupted_fast_once[0] = True
            raise InterruptedError("Synthetic interruption after exact Fast owner binding")
        return native_finish_prepare(self, *args, **kwargs)
    monkeypatch.setattr(ModelCacheService, "_finish_prepare", interrupt_bound_fast)
    settings = AppSettings(ai_models_directory=str(folder))
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    native_dialogs = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    step = ["models"]
    done = [False]
    errors = []
    deadline = time.monotonic() + (120 if fast_owner_recovery else 90 if interrupt or selected_recovery or saved_recovery else 45)
    saved_path = [None]
    fast_operation = [None]
    reports = []
    capture_dir = os.environ.get("COLLECTIGEN_MODEL_IMPORT_JOURNEY_CAPTURE_DIR")
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, "dark", False)
        output = Path(capture_dir) / (mode if organize_video or from_unenrolled else "")
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name, width, height):
        if capture_dir:
            reports.append(visual.capture(app, widget, name, width, height))

    def click(button):
        assert button is not None and button.isVisible() and button.isEnabled(), step[0]
        QTest.mouseClick(button, Qt.LeftButton)

    def drive():
        try:
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            workspace = next((widget for widget in visible
                              if isinstance(widget, ModelWorkspaceDialog) and not widget.collect_for_import), None)
            plan = next((widget for widget in visible if isinstance(widget, ModelImportPlanDialog)), None)
            child = plan._child if plan is not None and isinstance(plan._child, ModelWorkspaceDialog) else None
            review = next((widget for widget in visible if isinstance(widget, SelectedModelFilesDialog)), None)
            chooser = next((widget for widget in visible if isinstance(widget, QFileDialog)), None)
            saved_picker = next((widget for widget in visible if isinstance(widget, SavedModelImportPicker)), None)
            split_picker = next((widget for widget in visible if isinstance(widget, SplitModelImportChoiceDialog)), None)
            from qt_app.model_cache_dialog import ModelCacheDialog
            cache_dialog = next((widget for widget in visible if isinstance(widget, ModelCacheDialog)), None)
            assert time.monotonic() < deadline, (step[0],
                chooser.selectedFiles() if chooser is not None else None,
                plan.status.text() if plan is not None else None,
                plan._approval_id if plan is not None else None)
            if step[0] == "models" and workspace is not None:
                if workspace._task is not None or not workspace._registry_loaded: return
                if workspace.start_panel.isVisible():
                    step[0] = "add"
                    click(workspace.start_add_button)
                else:
                    assert workspace.empty_models_panel.isVisible()
                    step[0] = "import"
                    click(workspace.empty_swarm_button)
            elif step[0] == "add" and workspace is not None:
                step[0] = "import"
                click(workspace.start_swarm_button)
            elif step[0] == "import" and plan is not None:
                assert plan.start_hint.isVisible() and not plan.splitter.isVisible()
                assert not reads and not ModelResourceRegistry(registry_path).snapshot()[0]["resources"]
                capture(plan, "setup_swarm_start", 1220, 390)
                step[0] = "unconnected" if from_unenrolled else "read"
                click(plan.read_source)
            elif step[0] == "unconnected" and plan is not None:
                if plan._task is not None: return
                assert "No enrolled SwarmUI source" in plan.status.text()
                assert not plan.choose_swarm_folder.isEnabled()
                capture(plan, "setup_swarm_unenrolled", 1220, 390)
                step[0] = "in_setup"
                click(plan.open_setup)
            elif step[0] == "in_setup":
                panel = window.setup_page.swarm_runtime
                if not panel.return_to_request_button.isEnabled(): return
                assert panel.return_to_request_button.text() == "Return to Model Import"
                capture(window, "setup_swarm_connection_return", 1920, 1080)
                connected[0] = True
                step[0] = "returned"
                click(panel.return_to_request_button)
            elif step[0] == "returned" and plan is not None:
                assert plan._source_binding is None and not plan.choose_swarm_folder.isEnabled()
                assert reads == ["folders"]
                capture(plan, "setup_swarm_return_requires_read", 1220, 390)
                step[0] = "read"
                click(plan.read_source)
            elif step[0] == "read" and plan is not None:
                if plan._task is not None or plan._source_binding is None: return
                assert reads == (["folders", "folders"] if from_unenrolled else ["folders"])
                step[0] = "folder_picker"
                click(plan.choose_swarm_folder)
            elif step[0] == "folder_picker" and child is not None:
                picker = getattr(child, "_known_folders_dialog", None)
                if picker is None or not picker.isVisible(): return
                assert not picker.read_swarm.isVisible()
                item = next(picker.folders.topLevelItem(index)
                            for index in range(picker.folders.topLevelItemCount())
                            if Path(picker.folders.topLevelItem(index).text(0)) == folder)
                QTest.mouseClick(picker.folders.viewport(), Qt.LeftButton,
                                 pos=picker.folders.visualItemRect(item).center())
                capture(picker, "setup_swarm_folder", 1000, 700)
                step[0] = "assign"
                click(picker.preview)
            elif step[0] == "assign" and child is not None:
                if child._task is not None or child._index_preview is None: return
                assert not ModelResourceRegistry(registry_path).snapshot()[0]["resources"]
                click(child.folder_advanced_button)
                if mixed:
                    for position, (path, role, family) in enumerate(((image_model, "lora", "SDXL"), (model, "checkpoint", "Wan2.2"))):
                        if position: click(child.clear_files_button)
                        item = next(child.folder_files.topLevelItem(index)
                            for index in range(child.folder_files.topLevelItemCount())
                            if child.folder_files.topLevelItem(index).data(0, Qt.UserRole) == path)
                        QTest.mouseClick(child.folder_files.viewport(), Qt.LeftButton,
                            pos=QPoint(child.folder_files.visualItemRect(item).left() + 15,
                                child.folder_files.visualItemRect(item).center().y()))
                        assert path in child._folder_checked
                        child.role.setCurrentText(role); child.family.setText(family)
                        click(child.assign_files_button)
                else:
                    child.role.setCurrentText("checkpoint" if organize_video else "lora")
                    child.family.setText("Wan2.2" if organize_video else "SDXL")
                    click(child.assign_folder_button)
                click(child.select_page_button)
                step[0] = "confirm_scope"
                QTimer.singleShot(0, lambda: click(child.apply_index_button))
            elif step[0] == "confirm_scope" and review is not None:
                assert review.files.topLevelItemCount() == (2 if mixed or selected_recovery or saved_recovery else 1)
                if mixed:
                    assert "checkpoint / Wan2.2: 1" in review.type_summary.text()
                    assert "lora / SDXL: 1" in review.type_summary.text()
                else:
                    expected_type = f"checkpoint / Wan2.2: {2 if saved_recovery else 1}" if organize_video else f"lora / SDXL: {2 if selected_recovery else 1}"
                    assert expected_type in review.type_summary.text()
                capture(review, "setup_swarm_file_scope", 1000, 700)
                step[0] = "combined"
                click(review.confirm_button)
            elif step[0] == "combined" and plan is not None:
                if plan._task is not None or not plan._choices: return
                assert plan.splitter.isVisible() and plan.review_plan.isEnabled()
                assert not ModelResourceRegistry(registry_path).snapshot()[0]["resources"]
                if organize_video:
                    click(plan.optional_toggle)
                    QTest.mouseClick(plan.organize, Qt.LeftButton,
                                     pos=QPoint(12, plan.organize.height() // 2))
                    assert plan.organize.isChecked()
                    if fast_recovery:
                        QTest.mouseClick(plan.prepare_fast, Qt.LeftButton,
                                         pos=QPoint(12, plan.prepare_fast.height() // 2))
                        assert plan.prepare_fast.isChecked()
                    if sharing_omission:
                        QTest.mouseClick(plan.share_fast, Qt.LeftButton,
                                         pos=QPoint(12, plan.share_fast.height() // 2))
                        assert plan.share_fast.isChecked()
                    if mixed:
                        assert "Split Selected Choice" in plan.organization_readiness.text()
                        step[0] = "split_cancel"
                        QTimer.singleShot(0, lambda: click(plan.split_choice))
                        return
                    assert "Choose Images or Video" in plan.organization_readiness.text()
                    plan.media_type.setFocus()
                    QTest.keyClick(plan.media_type, Qt.Key_End)
                    assert plan._choices[0]["media_type"] == "Video"
                    assert plan.review_plan.isEnabled(), plan.organization_readiness.text()
                if selected_recovery:
                    model.write_bytes(model_bytes()[:-1] + b"8")
                    step[0] = "selected_held"
                else:
                    step[0] = "reviewed"
                click(plan.review_plan)
            elif step[0] == "selected_held" and plan is not None:
                if plan._task is not None or plan._review is None: return
                assert not plan.apply_plan.isEnabled() and not registry.snapshot()[0]["resources"]
                capture(plan, "setup_swarm_changed_selected_held", 1220, 850)
                step[0] = "selected_open"
                click(plan.review_choice)
            elif step[0] == "selected_open" and child is not None:
                if child._task is not None or child._scan_review_draft is None: return
                assert child._review_requires_check and len(child._folder_checked) == 2
                step[0] = "selected_rechecked"
                click(child.recheck_review_button)
            elif step[0] == "selected_rechecked" and child is not None:
                if child._task is not None or child._review_requires_check: return
                assert len(child._index_preview.held) == 1
                click(child.review_held_button)
                held = child.folder_files.currentItem()
                assert held.text(1) == "Held" and held.data(0, Qt.UserRole) == model
                capture(child, "setup_swarm_changed_selected_reason", 1050, 850)
                held.setCheckState(0, Qt.Unchecked)
                step[0] = "selected_scope"
                QTimer.singleShot(0, lambda: click(child.apply_index_button))
            elif step[0] == "selected_scope" and review is not None:
                assert review.files.topLevelItemCount() == 1
                assert "Update Choice" in review.confirm_button.text()
                capture(review, "setup_swarm_corrected_scope", 1000, 700)
                step[0] = "selected_returned"
                click(review.confirm_button)
            elif step[0] == "selected_returned" and plan is not None:
                if child is not None or plan._task is not None: return
                assert len(plan._choice_files(plan._choices[0])) == 1
                assert not plan.apply_plan.isEnabled() and plan._review is None
                assert not registry.snapshot()[0]["resources"]
                step[0] = "reviewed"
                click(plan.review_plan)
            elif step[0] == "split_cancel" and split_picker is not None:
                assert split_picker.files.topLevelItemCount() == 2
                assert not split_picker.confirm.isEnabled()
                capture(split_picker, "setup_swarm_split_cancel", 1000, 450)
                step[0] = "split_reopen"
                click(split_picker.cancel)
            elif step[0] == "split_reopen" and plan is not None:
                if split_picker is not None: return
                assert len(plan._choices) == 1 and len(plan._choice_files(plan._choices[0])) == 2
                step[0] = "split_confirm"
                QTimer.singleShot(0, lambda: click(plan.split_choice))
            elif step[0] == "split_confirm" and split_picker is not None:
                item = next(split_picker.files.topLevelItem(index)
                    for index in range(split_picker.files.topLevelItemCount())
                    if split_picker.files.topLevelItem(index).data(0, Qt.UserRole) == str(model))
                QTest.mouseClick(split_picker.files.viewport(), Qt.LeftButton,
                    pos=QPoint(split_picker.files.visualItemRect(item).left() + 15,
                        split_picker.files.visualItemRect(item).center().y()))
                assert len(split_picker.new_paths) == 1 and split_picker.confirm.isEnabled()
                capture(split_picker, "setup_swarm_split_groups", 1000, 450)
                step[0] = "split_done"
                click(split_picker.confirm)
            elif step[0] == "split_done" and plan is not None:
                if split_picker is not None: return
                assert len(plan._choices) == 2
                assert {tuple(row["path"] for row in plan._choice_files(choice))
                    for choice in plan._choices} == {(str(image_model),), (str(model),)}
                for index, media in ((0, "Images"), (1, "Video")):
                    item = plan.choices.topLevelItem(index)
                    QTest.mouseClick(plan.choices.viewport(), Qt.LeftButton,
                        pos=plan.choices.visualItemRect(item).center())
                    plan.media_type.setFocus()
                    QTest.keyClick(plan.media_type, Qt.Key_Down if media == "Images" else Qt.Key_End)
                    assert plan._choices[index]["media_type"] == media
                assert plan.review_plan.isEnabled(), plan.organization_readiness.text()
                capture(plan, "setup_swarm_mixed_media", 1220, 850)
                step[0] = "reviewed"
                click(plan.review_plan)
            elif step[0] == "reviewed" and plan is not None:
                if plan._task is not None or plan._review is None: return
                assert plan.apply_plan.isEnabled()
                assert plan.selected_step_summary.isVisible() and not plan.details.isVisible()
                assert plan.choices.isVisible() and plan.choices.height() > 50 and plan.choices.topLevelItemCount() == (2 if mixed else 1), (
                    plan.selection_panel.isVisible(), plan.choices.isVisible(),
                    plan.choices.geometry(), plan.splitter.sizes())
                if organize_video:
                    assert not plan.optional_panel.isVisible()
                    assert plan.organize.isChecked()
                    if fast_recovery: assert plan.prepare_fast.isChecked()
                    assert [choice["media_type"] for choice in plan._choices] == (["Images", "Video"] if mixed else ["Video"])
                assert "Register" in plan.selected_step_summary.text()
                assert not ModelResourceRegistry(registry_path).snapshot()[0]["resources"]
                if organize_video:
                    click(plan.show_exact_details)
                    assert plan.details.isVisible()
                if mixed:
                    assert [row.kind for row in plan._plan.steps] == ["registration", "registration", "move", "move"]
                    moves = {row.choices["selection"]["source"]: Path(row.choices["destination"])
                        for row in plan._plan.steps if row.kind == "move"}
                    assert moves[str(model)] == video_model
                    image_target[0] = moves[str(image_model)]
                    assert image_target[0] != video_model and image_target[0].parent != video_model.parent
                    for index in (2, 3):
                        move_item = plan.steps.topLevelItem(index)
                        plan.steps.scrollToItem(move_item)
                        QTest.mouseClick(plan.steps.viewport(), Qt.LeftButton,
                            pos=plan.steps.visualItemRect(move_item).center())
                        assert str(plan._plan.steps[index].choices["selection"]["source"]) in plan.details.toPlainText()
                    assert model.read_bytes() == content and image_model.read_bytes() == image_content
                elif organize_video:
                    expected_steps = ["registration", "move", "move"] if saved_recovery else ["registration", "move"]
                    if fast_recovery: expected_steps.append("manual_cache")
                    if sharing_omission: expected_steps.append("paths")
                    assert [row.kind for row in plan._plan.steps] == expected_steps
                    move_index = next(index for index, row in enumerate(plan._plan.steps)
                        if row.kind == "move" and row.choices["selection"]["source"] == str(model))
                    move_item = plan.steps.topLevelItem(move_index)
                    QTest.mouseClick(plan.steps.viewport(), Qt.LeftButton,
                                     pos=plan.steps.visualItemRect(move_item).center())
                    details = plan.details.toPlainText()
                    assert str(model) in details and str(video_model) in details
                    assert model.read_bytes() == content and not video_model.exists()
                    if saved_recovery:
                        model.write_bytes(model_bytes()[:-1] + b"8")
                    else:
                        source["source_revision"] = "changed-before-approval"
                capture(plan, "setup_swarm_combined_review", 1220, 850)
                step[0] = "saved_held" if saved_recovery else "source_rejected" if organize_video and not mixed else "completed"
                click(plan.apply_plan)
            elif step[0] == "saved_held" and plan is not None:
                if plan._task is not None or not plan.has_changed: return
                assert plan._approval_id is not None and plan.steps.topLevelItem(0).text(1) == "Held"
                if sharing_omission:
                    assert "leave SwarmUI folder settings unchanged" in plan.status.text()
                assert not registry.snapshot()[0]["resources"]
                saved_path[0] = Path(plan.saved_location.text().removeprefix("Saved import: "))
                capture(plan, "setup_swarm_saved_held", 1220, 850)
                step[0] = "reopen_launch"
                plan.reject()
            elif step[0] == "source_rejected" and plan is not None:
                if plan._task is not None: return
                assert "source changed" in plan.status.text().lower()
                assert model.read_bytes() == content and not video_model.exists()
                assert not ModelResourceRegistry(registry_path).snapshot()[0]["resources"]
                assert not (registry_path.parent / "model-imports").exists()
                capture(plan, "setup_swarm_source_changed", 1220, 850)
                step[0] = "reread"
                click(plan.read_source)
            elif step[0] == "reread" and plan is not None:
                if plan._task is not None or plan._source_binding is None: return
                assert plan._source_binding["source_revision"] == "changed-before-approval"
                assert plan._choices[0]["media_type"] == "Video"
                assert plan.organize.isChecked() and plan.review_plan.isEnabled()
                step[0] = "reviewed_again"
                click(plan.review_plan)
            elif step[0] == "reviewed_again" and plan is not None:
                if plan._task is not None or plan._review is None: return
                assert plan.apply_plan.isEnabled()
                assert not plan.details.isVisible()
                click(plan.show_exact_details)
                move_item = plan.steps.topLevelItem(1)
                QTest.mouseClick(plan.steps.viewport(), Qt.LeftButton,
                                 pos=plan.steps.visualItemRect(move_item).center())
                details = plan.details.toPlainText()
                assert str(model) in details and str(video_model) in details
                assert model.read_bytes() == content and not video_model.exists()
                capture(plan, "setup_swarm_rereview", 1220, 850)
                step[0] = "pause_move" if interrupt else "completed"
                click(plan.apply_plan)
            elif step[0] == "pause_move" and plan is not None:
                if not move_reached.is_set(): return
                assert plan.stop.isVisible() and plan.stop.isEnabled()
                assert len(ModelResourceRegistry(registry_path).snapshot()[0]["resources"]) == 1
                assert model.read_bytes() == content and not video_model.exists()
                step[0] = "paused"
                click(plan.stop)
                release_move.set()
            elif step[0] == "paused" and plan is not None:
                if plan._task is not None: return
                assert plan._approval_id is not None and plan.resume.isEnabled()
                assert model.read_bytes() == content and not video_model.exists()
                saved_path[0] = Path(plan.saved_location.text().removeprefix("Saved import: "))
                assert saved_path[0].exists()
                capture(plan, "setup_swarm_paused", 1220, 850)
                step[0] = "reopen_launch"
                plan.reject()
            elif step[0] == "reopen_launch" and workspace is not None:
                if plan is not None or workspace._task is not None or not workspace._registry_loaded: return
                tabs = workspace.dialog_commands.bar.tabs
                start_index = next(index for index in range(tabs.count()) if tabs.tabText(index) == "Start")
                step[0] = "reopen_home"
                QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(start_index).center())
            elif step[0] == "reopen_home" and workspace is not None:
                assert workspace.start_panel.isVisible()
                step[0] = "reopen_add"
                click(workspace.start_add_button)
            elif step[0] == "reopen_add" and workspace is not None:
                step[0] = "new_plan"
                click(workspace.start_swarm_button)
            elif step[0] == "new_plan" and plan is not None:
                assert plan._approval_id is None and plan.open_saved.isVisible()
                step[0] = "saved_picker"
                click(plan.open_saved)
            elif step[0] == "completed" and plan is not None:
                if plan._task is not None or not plan.has_changed: return
                assert "completed" in plan.summary.text().lower(), plan.status.text()
                resources = ModelResourceRegistry(registry_path).snapshot()[0]["resources"]
                assert len(resources) == (2 if mixed else 1)
                saved = Path(plan.saved_location.text().removeprefix("Saved import: "))
                expected_reads = (["folders", "folders"] if organize_video and not mixed else ["folders"])
                if from_unenrolled: expected_reads = ["folders", *expected_reads]
                assert saved.exists() and reads == expected_reads
                if organize_video:
                    assert video_model.read_bytes() == content
                    assert not model.exists()
                    assert any(Path(row["locations"][0]["path"]) == video_model for row in resources.values())
                    if mixed:
                        assert image_target[0].read_bytes() == image_content and not image_model.exists()
                        assert any(Path(row["locations"][0]["path"]) == image_target[0] for row in resources.values())
                else:
                    if selected_recovery:
                        assert not any(str(model) == location["path"] for row in resources.values() for location in row["locations"])
                        assert image_model.read_bytes() == image_content
                    else:
                        assert model.read_bytes() == content
                capture(plan, "setup_swarm_completed", 1220, 850)
                if organize_video and not interrupt:
                    saved_path[0] = saved
                    step[0] = "saved_picker"
                    QTimer.singleShot(0, lambda: click(plan.open_saved))
                else:
                    done[0] = True
                    step[0] = "done"
                    driver.stop()
                    plan.reject(); workspace.reject()
            elif step[0] == "saved_picker" and saved_picker is not None:
                assert saved_picker.imports.topLevelItemCount() == 1
                item = saved_picker.imports.topLevelItem(0)
                assert item.data(0, Qt.UserRole) == saved_path[0].parent.name
                if not saved_recovery:
                    assert item.text(1) == ("1 of 2 recorded complete" if interrupt else "Recorded complete · needs recheck")
                capture(saved_picker, "setup_swarm_saved_picker", 900, 460)
                QTest.mouseClick(saved_picker.imports.viewport(), Qt.LeftButton,
                                 pos=saved_picker.imports.visualItemRect(item).center())
                step[0] = "saved_opened"
                click(saved_picker.open_selected)
            elif step[0] == "saved_opened" and plan is not None:
                if saved_picker is not None and saved_picker.isVisible(): return
                if plan._task is not None or plan._approval_id is None: return
                assert plan._approval_id == saved_path[0].parent.name
                assert plan.resume.isEnabled()
                assert not plan.selection_panel.isVisible() and plan.steps.isVisible()
                assert plan.review_remaining.isVisible() and not plan.review_plan.isVisible()
                if saved_recovery:
                    plan.steps.setCurrentItem(plan.steps.topLevelItem(0))
                    assert plan.correct_saved_files.isVisible()
                    if sharing_omission:
                        assert plan.omit_saved_sharing.isVisible() and not plan.omit_saved_sharing.isChecked()
                        assert not plan.correct_saved_files.isEnabled()
                        capture(plan, "setup_swarm_share_choice", 1220, 650)
                        QTest.mouseClick(plan.omit_saved_sharing, Qt.LeftButton,
                            pos=QPoint(12, plan.omit_saved_sharing.height() // 2))
                        assert plan.omit_saved_sharing.isChecked() and plan.correct_saved_files.isEnabled()
                    assert plan.selected_step_summary.isVisible() and not plan.details.isVisible()
                    capture(plan, "setup_swarm_saved_opened", 1220, 850)
                    step[0] = "saved_correct_open"
                    click(plan.correct_saved_files)
                    return
                if interrupt:
                    assert plan.steps.topLevelItem(0).text(1) == "Complete · recorded"
                    assert plan.steps.topLevelItem(1).text(1) != "Complete · recorded"
                    assert model.read_bytes() == content and not video_model.exists()
                    step[0] = "remaining_review"
                    click(plan.review_remaining)
                    return
                before = (video_model.stat().st_mtime_ns, ModelResourceRegistry(registry_path).snapshot()[1])
                step[0] = "resumed"
                click(plan.resume)
                saved_path.append(before)
            elif step[0] == "saved_correct_open" and child is not None:
                if child._task is not None or child._scan_review_draft is None: return
                assert child._review_requires_check and len(child._folder_checked) == 2
                step[0] = "saved_correct_rechecked"
                click(child.recheck_review_button)
            elif step[0] == "saved_correct_rechecked" and child is not None:
                if child._task is not None or child._review_requires_check: return
                assert len(child._index_preview.held) == 1
                click(child.review_held_button)
                held = child.folder_files.currentItem()
                assert held.data(0, Qt.UserRole) == model and held.text(1) == "Held"
                capture(child, "setup_swarm_saved_changed_reason", 1050, 850)
                held.setCheckState(0, Qt.Unchecked)
                step[0] = "saved_correct_scope"
                QTimer.singleShot(0, lambda: click(child.apply_index_button))
            elif step[0] == "saved_correct_scope" and review is not None:
                assert review.files.topLevelItemCount() == 1
                capture(review, "setup_swarm_saved_corrected_scope", 1000, 700)
                step[0] = "saved_revision"
                click(review.confirm_button)
            elif step[0] == "saved_revision" and plan is not None:
                if child is not None or plan._task is not None: return
                assert plan._revision_review is not None, plan.status.text()
                expected_steps = ["registration", "move", "manual_cache"] if fast_recovery else ["registration", "move"]
                assert [row.kind for row in plan._revision_review.plan.steps] == expected_steps
                assert "Excluded files: 1; their moves removed: 1" in plan.summary.text()
                if fast_recovery:
                    assert "Planned Fast preparation omitted for 1 excluded file" in plan.summary.text()
                    assert "no existing Fast copy removed" in plan.summary.text()
                    assert len(plan._revision_review.plan.steps[-1].choices["requirements"]["resources"]) == 1
                if sharing_omission:
                    assert "SwarmUI folder sharing omitted" in plan.summary.text()
                    assert all(row.kind != "paths" for row in plan._revision_review.plan.steps)
                retained_move = plan._revision_review.plan.steps[1]
                assert retained_move.choices["selection"]["source"] == str(image_model)
                image_target[0] = Path(retained_move.choices["destination"])
                assert not registry.snapshot()[0]["resources"]
                capture(plan, "setup_swarm_saved_revised", 1220, 650 if sharing_omission else 850)
                step[0] = "saved_recovered"
                click(plan.apply_plan)
            elif step[0] == "saved_recovered" and plan is not None:
                if fast_owner_recovery and plan._approval_id is not None:
                    if plan._task is not None or not plan.has_changed: return
                    assert interrupted_fast_once[0]
                    cache_item = next(plan.steps.topLevelItem(index) for index in range(plan.steps.topLevelItemCount())
                        if plan.steps.topLevelItem(index).data(0, Qt.UserRole)[0].kind == "manual_cache")
                    cache_result = cache_item.data(0, Qt.UserRole)[1]
                    assert cache_result.receipt is not None and cache_result.status == "recoverable"
                    fast_operation[0] = cache_result.receipt.operation_id
                    assert plan.review_fast_recovery.isVisible() and plan.review_fast_recovery.isEnabled()
                    assert plan.resume.isEnabled()
                    capture(plan, "setup_swarm_fast_owner_held", 1220, 850)
                    step[0] = "fast_open_cancel"
                    click(plan.review_fast_recovery)
                    return
                if plan._task is not None or plan._approval_id is not None: return
                assert "completed" in plan.summary.text().lower(), plan.status.text()
                resources = registry.snapshot()[0]["resources"]
                assert len(resources) == 1 and image_target[0].read_bytes() == image_content
                assert model.exists() and not video_model.exists() and not image_model.exists()
                assert any(Path(location["path"]) == image_target[0]
                    for row in resources.values() for location in row["locations"])
                assert any(event["event"] == "revision" for event in plan._store.events(saved_path[0].parent.name))
                if fast_recovery:
                    cache = cache_state(registry.snapshot()[0])
                    assert len(cache["entries"]) == 1
                    assert next(iter(cache["entries"].values()))["resource_id"] == "sha256:" + hashlib.sha256(image_content).hexdigest()
                    assert Path(next(iter(cache["entries"].values()))["path"]).read_bytes() == image_content
                capture(plan, "setup_swarm_saved_recovered", 1220, 850)
                done[0] = True
                step[0] = "done"
                driver.stop()
                plan.reject(); workspace.reject()
            elif step[0] == "fast_open_cancel" and cache_dialog is not None:
                if cache_dialog._task is not None or cache_dialog._token is None: return
                assert cache_dialog.tabs.tabText(cache_dialog.tabs.currentIndex()) == "Recovery"
                assert cache_dialog.operations.currentData() == fast_operation[0]
                assert cache_dialog._recovery is None and not cache_dialog.recover_button.isEnabled()
                capture(cache_dialog, "setup_swarm_fast_exact_open", 1080, 620)
                step[0] = "fast_cancelled"
                click(cache_dialog.close_button)
            elif step[0] == "fast_cancelled" and plan is not None:
                if cache_dialog is not None or plan._child is not None: return
                assert plan._approval_id is not None and plan.resume.isEnabled()
                assert "no import step restarted automatically" in plan.status.text()
                step[0] = "fast_open_review"
                click(plan.review_fast_recovery)
            elif step[0] == "fast_open_review" and cache_dialog is not None:
                if cache_dialog._task is not None or cache_dialog._token is None: return
                assert cache_dialog.operations.currentData() == fast_operation[0]
                step[0] = "fast_reviewed"
                click(cache_dialog.inspect_recovery)
            elif step[0] == "fast_reviewed" and cache_dialog is not None:
                if cache_dialog._task is not None or cache_dialog._recovery is None: return
                if not cache_dialog.recovery_exact_toggle.isChecked():
                    QTest.mouseClick(cache_dialog.recovery_exact_toggle, Qt.LeftButton,
                        pos=QPoint(12, cache_dialog.recovery_exact_toggle.height() // 2))
                assert cache_dialog.recovery_details.isVisible(), (
                    cache_dialog.recovery_exact_toggle.isChecked(), cache_dialog.recovery_details.isHidden(),
                    cache_dialog.tabs.currentIndex(), cache_dialog.recovery_details.parentWidget().isVisible())
                assert fast_operation[0] in cache_dialog.recovery_details.toPlainText()
                assert cache_dialog.recover_button.isEnabled()
                capture(cache_dialog, "setup_swarm_fast_exact_review", 1080, 620)
                step[0] = "fast_native_completed"
                click(cache_dialog.recover_button)
            elif step[0] == "fast_native_completed" and cache_dialog is not None:
                if cache_dialog._task is not None or not cache_dialog.outcomes: return
                assert cache_dialog.outcomes[-1].status == "complete"
                assert cache_dialog.outcomes[-1].operation_id == fast_operation[0]
                capture(cache_dialog, "setup_swarm_fast_native_completed", 1080, 620)
                step[0] = "fast_returned"
                click(cache_dialog.close_button)
            elif step[0] == "fast_returned" and plan is not None:
                if cache_dialog is not None or plan._child is not None or workspace._task is not None: return
                assert plan._approval_id is not None and plan.resume.isEnabled()
                assert fast_operation[0] in cache_state(registry.snapshot()[0])["operations"]
                assert cache_state(registry.snapshot()[0])["operations"][fast_operation[0]]["phase"] == "complete"
                capture(plan, "setup_swarm_fast_returned", 1220, 850)
                step[0] = "saved_recovered"
                click(plan.resume)
            elif step[0] == "remaining_review" and plan is not None:
                if plan._task is not None: return
                assert plan._revision_review is None and not plan._pending_revision
                assert plan._plan.steps[1].kind == "move"
                assert "No changed choices need approval" in plan.status.text()
                assert plan.resume.isEnabled() and not plan.apply_plan.isVisible()
                assert model.read_bytes() == content and not video_model.exists()
                click(plan.show_exact_details)
                move_item = plan.steps.topLevelItem(1)
                QTest.mouseClick(plan.steps.viewport(), Qt.LeftButton,
                                 pos=plan.steps.visualItemRect(move_item).center())
                assert str(model) in plan.details.toPlainText() and str(video_model) in plan.details.toPlainText()
                capture(plan, "setup_swarm_remaining_review", 1220, 850)
                step[0] = "recovered"
                click(plan.resume)
            elif step[0] == "recovered" and plan is not None:
                if plan._task is not None or plan._approval_id is not None: return
                assert "completed" in plan.summary.text().lower(), plan.status.text()
                assert video_model.read_bytes() == content and not model.exists()
                assert len(ModelResourceRegistry(registry_path).snapshot()[0]["resources"]) == 1
                capture(plan, "setup_swarm_recovered", 1220, 850)
                done[0] = True
                step[0] = "done"
                driver.stop()
                plan.reject(); workspace.reject()
            elif step[0] == "resumed" and plan is not None:
                if plan._task is not None or plan._approval_id is not None: return
                assert "completed" in plan.summary.text().lower(), plan.status.text()
                assert plan.source.text().startswith("Import complete.")
                assert not plan.selection_panel.isVisible() and plan.steps.isVisible()
                assert not plan.review_plan.isVisible()
                assert video_model.read_bytes() == content and not model.exists()
                if mixed: assert image_target[0].read_bytes() == image_content and not image_model.exists()
                assert (video_model.stat().st_mtime_ns, ModelResourceRegistry(registry_path).snapshot()[1]) == saved_path[1]
                capture(plan, "setup_swarm_resumed", 1220, 850)
                done[0] = True
                step[0] = "done"
                driver.stop()
                plan.reject(); workspace.reject()
        except Exception as exc:
            errors.append(f"{step[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()

    driver = qt_test_scope.own_timer(QTimer()); driver.setInterval(25); driver.timeout.connect(drive)
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))

        def choose_list(view, label):
            item = next(view.item(index) for index in range(view.count()) if label in view.item(index).text())
            view.scrollToItem(item)
            QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualItemRect(item).center())

        choose_list(window.navigation, "Setup")
        qt_test_scope.settle()
        page = window.setup_page
        choose_list(page.navigator.section_list, "AI Tools & Models")
        qt_test_scope.settle()
        tabs = page.ai_sections.tabBar()
        index = next(index for index in range(tabs.count()) if tabs.tabText(index) == "Model Locations")
        QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(index).center())
        parent = page.models_workspace_button.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea): parent.ensureWidgetVisible(page.models_workspace_button)
            parent = parent.parentWidget()
        qt_test_scope.settle()
        driver.start()
        click(page.models_workspace_button)
        while from_unenrolled and not done[0] and not errors and time.monotonic() < deadline:
            qt_test_scope.settle()
        assert not errors, "\n".join(errors)
        assert done[0] and step[0] == "done"
        if capture_dir:
            assert len(reports) == (16 if fast_owner_recovery else 12 if sharing_omission else 11 if saved_recovery else 8 if selected_recovery or from_unenrolled else 10 if interrupt or mixed else 9 if organize_video else 5)
            issues = {Path(report["file"]).name: report["issues"]
                      for report in reports if report["issues"]}
            assert not issues, issues
            (output / "report.json").write_text(json.dumps({"scope": "Setup to synthetic SwarmUI folder import",
                "captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        release_move.set()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native_dialogs)
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()
        if 'page' in locals():
            for section in tuple(page._dirty_sections): page._discard_section(section)
