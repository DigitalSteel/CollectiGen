"""Visible preparation prerequisite recovery retains the exact pending review."""
from __future__ import annotations

import json
import os
import time
from threading import Event
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QAbstractButton, QDialog, QDialogButtonBox, QMessageBox, QProgressDialog


@pytest.mark.parametrize("from_ingest,complete,source_changed,cancel_check,runtime_failure", [
    (True, False, False, False, False), (True, True, False, False, False),
    (False, False, False, False, False), (False, True, False, False, False),
    (True, False, True, False, False), (False, False, True, False, False),
    (True, False, False, True, False),
    (True, True, False, False, True), (False, True, False, False, True),
], ids=["ingest-cancel", "ingest-saved-result", "dataset-cancel",
        "dataset-saved-result", "ingest-missing-source", "dataset-missing-source",
        "ingest-cancel-source-check", "ingest-runtime-recovery",
        "dataset-runtime-recovery"])
def test_preparation_missing_model_setup_return_keeps_review(
    monkeypatch, tmp_path, qt_test_scope, complete, from_ingest, source_changed,
    cancel_check, runtime_failure,
):
    from core import AppState, ImageRecord, InterrogationResult, TagDatabase, TagPrediction, WD_EVA02_MODEL
    from core import dependencies, settings as settings_module
    from core.history_configuration import HistoryConfigurationService
    from core.library_storage import LibraryStorageInspector
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from core.settings import AppSettings
    from qt_app import main_window
    from qt_app.main_window import TagManagerWindow
    from qt_app.preparation_controls import PreparationControls
    from qt_app.preparation_result_dialog import PreparationResultDialog
    from qt_app.capability_manager_dialog import CapabilityManagerDialog
    from qt_app.components import window_status_footer

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(dependencies, "OPTIONAL_COMPONENT_ROOT", tmp_path / "components")
    monkeypatch.setattr(dependencies, "LEGACY_OPTIONAL_COMPONENT_INVENTORY", tmp_path / "legacy.json")
    settings_path = tmp_path / "settings.json"
    monkeypatch.setattr(settings_module, "DEFAULT_SETTINGS_PATH", settings_path)
    monkeypatch.setattr(main_window, "SETTINGS_PATH", settings_path)
    source = tmp_path / ("Synthetic Incoming" if from_ingest else "Synthetic Dataset")
    source.mkdir()
    images = (source / "first.png", source / "second.png")
    for path in images:
        pixels = QImage(160, 120, QImage.Format_RGB32)
        pixels.fill(QColor("#527aab"))
        assert pixels.save(str(path))
        record = ImageRecord(path)
        record.annotation.plain_language = ["A synthetic blue rectangle."]
        record.save_sidecar()
    original_files = {path: path.read_bytes() for image in images
                      for path in (image, image.with_suffix(".tags.json"))}
    settings = AppSettings()
    if from_ingest:
        settings.ingest_directory = str(source)
    else:
        profile = LibraryProfile.create("Synthetic Dataset", source, LibraryRole.LOCAL_ONLY,
                                        stable_id="synthetic")
        settings.set_library_registry(LibraryProfileRegistry([profile]),
                                      active_library_id=profile.stable_id)
        settings.library_scope_ids = [profile.stable_id]
    settings.ai_models_directory = str(tmp_path / "missing-models")
    settings.enabled_wd_taggers = [WD_EVA02_MODEL]
    settings.restore_last_dataset = not from_ingest
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.auto_import_source_evidence = False
    settings.auto_run_wd_on_managed_images = False
    settings.auto_run_joy_on_managed_images = False
    settings.suggest_wd_for_missing_tags = False
    settings.suggest_joycaption_for_missing_descriptions = False
    settings.prepare_read_external_evidence = False
    settings.prepare_confirm_safe_tags = False
    settings.prepare_preferred_descriptions = False
    settings.ingest_create_duplicate_fingerprints = True
    settings.gallery_content_level = "explicit"
    settings.gallery_hidden_ratings = []
    settings.gallery_blur_unknown = False
    settings.save(settings_path)
    original_save = AppSettings.save

    def save_in_fixture(self, path=None, **kwargs):
        return original_save(self, settings_path if path is None else path, **kwargs)

    monkeypatch.setattr(AppSettings, "save", save_in_fixture)
    state = AppState(settings=settings, knowledge=TagDatabase(tmp_path / "tags.json"))
    state.history_configuration = HistoryConfigurationService(settings, settings_path=settings_path)
    forbidden_calls = []
    permit_analysis = [False]
    synthetic_ready = [runtime_failure]
    runtime_broken = [runtime_failure]

    class Backend:
        model_id = WD_EVA02_MODEL
        batch_size = 1

        def __init__(self):
            self.calls = []

        def evidence_identity(self):
            return {"model_id": self.model_id, "model_revision": "synthetic-v1",
                    "kind": "sdxl_tags", "prompt": "", "settings": {}}

        def analyze(self, image):
            if runtime_broken[0]:
                raise RuntimeError(
                    "DLL load failed while importing onnxruntime_pybind11_state: "
                    "The specified module could not be found."
                )
            assert permit_analysis[0], "No inference before an explicit returned-review Start"
            self.calls.append(Path(image))
            return InterrogationResult(self.model_id, "sdxl_tags",
                                       tags=[TagPrediction("blue eyes", .99)],
                                       model_revision="synthetic-v1", raw_output={"synthetic": True})

    backend = Backend()
    real_components = dependencies.DependencyService.components

    def components(self, **kwargs):
        values = real_components(self, **kwargs)
        if synthetic_ready[0]:
            # Model acquisition is outside this test. Simulate its readiness
            # boundary only; preparation and per-image writes stay real.
            wanted = {*self.WD_PACKAGES, self.wd_component_name(WD_EVA02_MODEL)}
            values = [replace(value, installed=True) if value.name in wanted else value for value in values]
        return values

    monkeypatch.setattr(dependencies.DependencyService, "components", components)
    monkeypatch.setattr("qt_app.ingest_page.configured_wd_backends", lambda _settings: [backend])
    monkeypatch.setattr("qt_app.dataset_page.configured_wd_backends", lambda _settings: [backend])

    def forbid_work(*_args, **_kwargs):
        forbidden_calls.append("acquisition or analysis")
        raise AssertionError("The prerequisite-return journey must not acquire or analyze anything")

    monkeypatch.setattr(dependencies.DependencyService, "setup_wd", forbid_work)
    monkeypatch.setattr(dependencies.DependencyService, "setup_joycaption", forbid_work)
    monkeypatch.setattr("core.duplicate_preflight.warm_duplicate_fingerprints", forbid_work)

    app = qt_test_scope.app
    capture_root = os.environ.get("COLLECTIGEN_PREPARATION_SETUP_CAPTURE_DIR")
    reports = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        theme = os.environ.get("COLLECTIGEN_PREPARATION_SETUP_CAPTURE_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(app, theme, False)
        output = claim_output_directory(Path(capture_root) /
            ("ingest" if from_ingest else "dataset") /
            ("runtime-recovery" if runtime_failure else
             "missing-source" if source_changed else "cancel-source-check" if cancel_check
             else "saved-result" if complete else "cancel"))
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_root:
            width, height = (1920, 1080) if widget is window else (900, 720)
            reports.append(visual.capture(app, widget, name, width, height))

    phase = ["start"]
    phase_since = [time.monotonic()]
    errors = []
    active = [False]
    accepted_options = [None]
    original_dialog = [None]
    manager_seen = [False]
    selected_files = {}
    inspection_gate = Event()
    original_inspect = LibraryStorageInspector.inspect_image
    deadline = time.monotonic() + (120 if capture_root else 75)
    window = None

    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled(), phase[0]
        QTest.mouseClick(widget, Qt.LeftButton, pos=QPoint(10, widget.height() // 2))

    def later(next_phase, action):
        phase[0] = next_phase
        phase_since[0] = time.monotonic()
        QTimer.singleShot(0, action)

    def drive():
        if active[0]:
            return
        active[0] = True
        visible = []
        try:
            assert time.monotonic() < deadline, phase[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            page = getattr(window, "ingest_page" if from_ingest else "dataset_page", None)
            review = next((widget for widget in visible if isinstance(widget, QDialog)
                           and hasattr(widget, "impact_context")
                           and hasattr(widget, "create_duplicate_fingerprints")), None)
            prompt = next((widget for widget in visible if isinstance(widget, QMessageBox)
                           and widget.windowTitle() == "Setup required"), None)
            runtime_prompt = next((widget for widget in visible if isinstance(widget,QMessageBox)
                                   and widget.windowTitle() == "AI Tag Runtime Could Not Load"),None)
            manager = next((widget for widget in visible
                            if isinstance(widget,CapabilityManagerDialog)),None)
            outcome = next((widget for widget in visible if isinstance(widget, PreparationResultDialog)), None)
            if phase[0] == "start" and page is not None and page.isVisible():
                if from_ingest:
                    owner = next(item for item in window.command_bar._commands
                                 if item.source is page.refresh_button)
                    command = next(button for item, button in window.command_bar._buttons if item is owner)
                else:
                    command = next(button for button in window.findChildren(QAbstractButton)
                                   if button.text() == "Refresh Libraries" and button.isVisible())
                later("scan", lambda: click(command))
            elif phase[0] == "scan":
                if from_ingest:
                    if page._scan_task is not None or page._state_scan_task is not None:
                        return
                    if not all(path in page.images for path in images):
                        return
                else:
                    if window._scan_thread is not None or page.has_active_background_work():
                        return
                    if not all(path in page.dataset.images for path in images):
                        return
                index = next(i for i in range(page.stage_tabs.count()) if page.stage_tabs.tabData(i) == "partial")
                later("stage", lambda: QTest.mouseClick(page.stage_tabs, Qt.LeftButton,
                                                       pos=page.stage_tabs.tabRect(index).center()))
            elif phase[0] == "stage":
                if page.current_stage() != "partial" or page.has_active_background_work():
                    return
                if not all(str(path) in page.cards for path in images):
                    return
                later("selected", lambda: click(page.select_all_button))
            elif phase[0] == "selected":
                if set(page.selected_paths()) != set(images):
                    return
                selected_files.update({path: path.read_bytes() for path in original_files})
                capture(window, "01_selected_images")
                later("initial_review", lambda: click(page.preparation_controls.action_button))
            elif phase[0] == "initial_review" and review is not None:
                original_dialog[0] = review
                editor = review.findChild(PreparationControls)
                assert tuple(review.impact_context.images) == images
                review.options_scroll.ensureWidgetVisible(editor.suggest_tags)
                click(editor.suggest_tags)
                assert editor.tuning_options.isHidden()
                assert editor.generation_group.title() == "AI Analysis"
                capture(review, "02_default_analysis_choices")
                review.options_scroll.ensureWidgetVisible(editor.tuning_toggle)
                editor.tuning_toggle.setFocus()
                QTest.keyClick(editor.tuning_toggle, Qt.Key_Space)
                assert editor.tuning_options.isVisible()
                review.options_scroll.ensureWidgetVisible(editor.force_all)
                click(editor.force_all)
                capture(review, "02_advanced_analysis_choices")
                click(editor.tuning_toggle)
                assert editor.tuning_options.isHidden()
                assert "Force: run every selected AI scan" in editor.tuning_summary.text()
                tabs = review.choice_sections.tabBar()
                QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(1).center())
                review.duplicates_scroll.ensureWidgetVisible(review.create_duplicate_fingerprints)
                click(review.create_duplicate_fingerprints)
                assert editor.options().suggest_sdxl_tags and editor.options().force_all_ai
                assert not review.create_duplicate_fingerprints.isChecked()
                assert "Skip fingerprints" in review.duplicate_summary.text()
                capture(review, "02_duplicate_choices")
                QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(0).center())
                accepted_options[0] = editor.options()
                capture(review, "02_review_customized_preparation")
                button = next(button for button in review.findChild(QDialogButtonBox).buttons()
                              if button.text() == "Start Preparation")
                later("runtime_result" if runtime_failure else "missing_prompt",
                      lambda: click(button))
            elif phase[0] == "missing_prompt" and prompt is not None:
                assert "AI" in prompt.text() and "Open Setup" in prompt.text()
                later("setup", lambda: click(prompt.button(QMessageBox.Yes)))
            elif phase[0] == "runtime_result":
                if outcome is not None:
                    assert not backend.calls
                    assert all(path.read_bytes() == original_files[path] for path in images)
                    capture(outcome,"03_runtime_partial_result")
                    later("runtime_prompt",lambda: click(
                        outcome.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)))
                elif runtime_prompt is not None:
                    phase[0] = "runtime_prompt"
            elif phase[0] == "runtime_prompt" and runtime_prompt is not None:
                assert "Open AI Tag Setup" in runtime_prompt.text()
                assert "will not survive a restart" in runtime_prompt.text()
                open_setup = next(button for button in runtime_prompt.buttons()
                                  if button.text() == "Open AI Tag Setup")
                capture(runtime_prompt,"03_runtime_recovery_choice")
                later("setup",lambda: click(open_setup))
            elif phase[0] == "setup":
                setup = getattr(window, "setup_page", None)
                if setup is None or window.stack.currentWidget() is not setup:
                    return
                if not setup.preparation_return_panel.isVisible():
                    return
                if not setup._component_inventory_ready or state.jobs.active():
                    return
                assert setup.dependency_panel.isVisible()
                assert setup.dependency_panel.requested_wd_models == [WD_EVA02_MODEL]
                if not runtime_failure:
                    assert not any(control.isChecked() for control in setup.wd_taggers.values())
                    assert not setup.wd_taggers[WD_EVA02_MODEL].isEnabled()
                panel = setup.dependency_panel
                assert panel.title_label.text() == "Set up AI Tags"
                if runtime_failure:
                    assert panel.capability_status["wd"].text().startswith("Needs repair")
                    assert "preparation could not load" in panel.status.text()
                assert panel.show_all_setup_button.isVisible()
                assert panel.capability_rows["wd"].isVisible()
                assert not panel.capability_rows["joy"].isVisible()
                assert not panel.offline_group.isVisible()
                assert (page._batch_task if from_ingest else page._preparation_task) is None
                assert not forbidden_calls
                capture(window, "03_missing_model_components_return")
                if runtime_failure and not manager_seen[0]:
                    later("runtime_manager",lambda: click(panel.wd_manage_button))
                    return
                click(panel.show_all_setup_button)
                assert panel.capability_rows["joy"].isVisible()
                task_bar = panel.task_tabs.tabBar()
                QTest.mouseClick(task_bar, Qt.LeftButton,
                                 pos=task_bar.tabRect(panel.task_indexes["offline"]).center())
                assert panel.offline_group.isVisible()
                capture(window, "03_optional_other_component_tools")
                QTest.mouseClick(task_bar, Qt.LeftButton,
                                 pos=task_bar.tabRect(panel.task_indexes["install"]).center())
                click(panel.show_all_setup_button)
                assert not panel.offline_group.isVisible()
                synthetic_ready[0] = complete
                runtime_broken[0] = False
                if source_changed:
                    assert images[1].is_file()
                    images[1].unlink()
                    assert tuple(page.preparation_paths()) == images
                if cancel_check:
                    def delayed_inspect(inspector,path,**kwargs):
                        assert inspection_gate.wait(10)
                        return original_inspect(inspector,path,**kwargs)
                    monkeypatch.setattr(LibraryStorageInspector,"inspect_image",delayed_inspect)
                later("source_warning" if source_changed else "cancel_check" if cancel_check
                      else "returned_review",
                      lambda: click(setup.preparation_return_panel.action_button))
            elif phase[0] == "runtime_manager" and manager is not None:
                assert "preparation could not load" in manager.runtime_check_status.text()
                assert manager.runtime_row.text(1) == "Needs repair"
                assert manager.runtime_check_button.isVisible()
                capture(manager,"03_observed_failure_in_manager")
                later("runtime_manager_closed",lambda: click(
                    manager.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)))
            elif phase[0] == "runtime_manager_closed" and manager is None:
                manager_seen[0] = True
                phase[0] = "setup"
            elif phase[0] == "cancel_check":
                progress = next((widget for widget in visible if isinstance(widget,QProgressDialog)),None)
                if progress is None:
                    return
                assert window.stack.currentWidget() is window.setup_page
                assert window.setup_page.preparation_return_panel.status_label.text() == "Checking images"
                capture(progress,"04_cancellable_source_check")
                cancel_button = next(button for button in progress.findChildren(QAbstractButton)
                                     if button.text() == "Cancel")
                def cancel_then_release():
                    click(cancel_button)
                    inspection_gate.set()
                later("cancelled_check",cancel_then_release)
            elif phase[0] == "cancelled_check":
                if page.preparation_controls._setup_return_task is not None:
                    return
                assert window.stack.currentWidget() is window.setup_page
                assert window.setup_page.preparation_return_panel.status_label.text() == "Return available"
                assert not backend.calls and not forbidden_calls
                capture(window,"04_cancelled_check_return_available")
                later("returned_review",lambda:click(window.setup_page.preparation_return_panel.action_button))
            elif phase[0] == "source_warning":
                notice = window_status_footer(window).notice.toolTip()
                if "Preparation Source Unavailable" not in notice:
                    if time.monotonic() - phase_since[0] > 10:
                        raise AssertionError("No source warning in the main footer: " + repr(notice))
                    return
                assert window.stack.currentWidget() is window.setup_page
                assert window.setup_page.preparation_return_panel.isVisible()
                assert window.setup_page.preparation_return_panel.status_label.text() == "Source unavailable"
                assert "Restore access" in window.setup_page.preparation_return_panel.detail_label.text()
                assert "Nothing started" in notice
                assert "Return to Preparation again" in notice
                assert (page._batch_task if from_ingest else page._preparation_task) is None
                assert not backend.calls and not forbidden_calls
                capture(window, "04_missing_source_recovery")
                phase[0] = "source_restored"
            elif phase[0] == "source_restored":
                assert window.stack.currentWidget() is window.setup_page
                assert window.setup_page.preparation_return_panel.isVisible()
                images[1].write_bytes(original_files[images[1]])
                assert tuple(page.preparation_paths()) == images
                later("returned_review", lambda: click(window.setup_page.preparation_return_panel.action_button))
            elif phase[0] == "returned_review" and review is not None:
                assert review is not original_dialog[0]
                assert window.stack.currentWidget() is page
                assert tuple(review.impact_context.images) == images
                editor = review.findChild(PreparationControls)
                assert editor.options() == accepted_options[0]
                assert editor.tuning_options.isHidden()
                assert "Force: run every selected AI scan" in editor.tuning_summary.text()
                review.options_scroll.ensureWidgetVisible(editor.tuning_toggle)
                click(editor.tuning_toggle)
                assert editor.force_all.isChecked()
                click(editor.tuning_toggle)
                assert not review.create_duplicate_fingerprints.isChecked()
                assert (page._batch_task if from_ingest else page._preparation_task) is None
                assert not forbidden_calls and not backend.calls
                capture(review, "04_fresh_review_retains_choices")
                if complete:
                    permit_analysis[0] = True
                    button = next(button for button in review.findChild(QDialogButtonBox).buttons()
                                  if button.text() == "Start Preparation")
                    later("saved_result", lambda: click(button))
                else:
                    later("cancelled", lambda: click(review.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel)))
            elif phase[0] == "saved_result" and outcome is not None:
                assert set(backend.calls) == set(images) and len(backend.calls) == 2
                assert outcome.result_data["outcome_counts"]["completed"] == 2
                for path in images:
                    assert path.read_bytes() == original_files[path]
                    record = ImageRecord(path)
                    assert record.annotation.plain_language == ["A synthetic blue rectangle."]
                    assert len(record.annotation.ai_evidence) == 1
                    assert record.annotation.ai_evidence[0].model_revision == "synthetic-v1"
                assert not forbidden_calls
                capture(outcome, "05_saved_preparation_results")
                later("result_closed", lambda: click(outcome.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)))
            elif phase[0] == "result_closed" and outcome is None:
                if page.has_active_background_work():
                    return
                assert window.stack.currentWidget() is page
                assert window.setup_page.preparation_return_panel.isHidden()
                assert (page._batch_task if from_ingest else page._preparation_task) is None
                assert len(backend.calls) == 2
                capture(window, "06_saved_results_return_to_workspace")
                phase[0] = "done"
                driver.stop()
            elif phase[0] == "cancelled" and review is None:
                assert window.stack.currentWidget() is page
                assert set(page.selected_paths()) == set(images)
                assert window.setup_page.preparation_return_panel.isHidden()
                assert (page._batch_task if from_ingest else page._preparation_task) is None
                assert not forbidden_calls
                assert not backend.calls
                assert {path: path.read_bytes() for path in selected_files} == selected_files
                capture(window, "05_cancelled_without_image_changes")
                phase[0] = "done"
                driver.stop()
        except Exception as exc:
            errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in visible:
                if isinstance(widget, QDialog):
                    widget.done(QDialog.Rejected)
        finally:
            active[0] = False

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(30)
    driver.timeout.connect(drive)
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, state=state, genuinely_new_profile=False))
        navigation = window.navigation
        section = "Ingest" if from_ingest else "Dataset"
        item = next(navigation.item(i) for i in range(navigation.count())
                    if navigation.item(i).text() == section)
        QTest.mouseClick(navigation.viewport(), Qt.LeftButton, pos=navigation.visualItemRect(item).center())
        driver.start()
        while phase[0] != "done" and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
            time.sleep(.002)
        assert not errors, "\n".join(errors)
        assert phase[0] == "done", phase[0]
        assert not forbidden_calls
        if capture_root:
            from tools.test_evidence import build_test_evidence
            from version import VERSION
            (output / "report.json").write_text(json.dumps({
                "route": ("Ingest" if from_ingest else "Dataset")
                         + " > Prepare Images > Setup > Return to Preparation",
                "theme": theme, "completed": complete,
                "source_changed": source_changed, "cancel_check": cancel_check,
                "runtime_failure": runtime_failure,
                "captures": reports,
                "provenance": build_test_evidence(Path(__file__).resolve().parents[1],
                                                   VERSION, Path(__file__)),
            }, indent=2), encoding="utf-8")
            assert all(report["issues"] == [] for report in reports)
    finally:
        inspection_gate.set()
        driver.stop()
