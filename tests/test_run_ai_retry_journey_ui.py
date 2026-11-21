"""Real Ingest and Dataset entries return from Setup and retry only failed AI work."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from PySide6.QtCore import QPoint,Qt,QTimer
from PySide6.QtGui import QColor,QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QAbstractButton,QDialog,QMessageBox


@pytest.mark.parametrize("from_ingest",[True,False],ids=["ingest","dataset"])
@pytest.mark.parametrize("setup_outcome",["normal","scope-changed","setup-cancelled"])
def test_selected_run_ai_failed_retry_and_editor_return(monkeypatch,tmp_path,qt_test_scope,from_ingest,setup_outcome):
    from core import AppState,ImageRecord,InterrogationResult,TagDatabase,TagPrediction
    from core.history_configuration import HistoryConfigurationService,source_signature,stage_binding
    from core.library_profiles import LibraryProfile,LibraryProfileRegistry,LibraryRole
    from core.settings import AppSettings
    from qt_app import ai_run_dialog,dependency_dialog
    from core.dependencies import DependencyComponent,DependencyService
    from qt_app.ai_run_dialog import RunAIDialog
    from qt_app.image_data_editor import ImageDataEditor
    from qt_app.main_window import TagManagerWindow

    scope_changed=setup_outcome=="scope-changed"
    setup_cancelled=setup_outcome=="setup-cancelled"
    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    library=tmp_path/"Synthetic Dataset"; library.mkdir()
    source=tmp_path/"Synthetic Ingest" if from_ingest else library
    source.mkdir(exist_ok=True)
    images=(source/"first.png",source/"second.png")
    for path in images:
        pixels=QImage(160,120,QImage.Format_RGB32)
        pixels.fill(QColor("#527aab"))
        assert pixels.save(str(path))
        record=ImageRecord(path)
        record.annotation.plain_language=["A synthetic blue rectangle."]
        record.save_sidecar()
    profile=LibraryProfile.create("Synthetic Dataset",library,LibraryRole.LOCAL_ONLY,stable_id="synthetic")
    settings=AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([profile]),active_library_id=profile.stable_id)
    if from_ingest:
        settings.ingest_directory=str(source)
    settings.library_scope_ids=[profile.stable_id]
    # The Dataset route starts its scan through Refresh Libraries below.
    settings.restore_last_dataset=from_ingest
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.suggest_wd_for_missing_tags=False
    settings.suggest_joycaption_for_missing_descriptions=False
    settings.gallery_content_level="explicit"
    settings.gallery_hidden_ratings=[]
    settings.gallery_blur_unknown=False
    settings.auto_merge_ai_tags=False
    settings_path=tmp_path/"settings.json"
    settings.save(settings_path)
    assert settings.history_storage=={},settings.history_storage
    zone=tmp_path/"synthetic-history"
    binding=stage_binding(settings,{},"ingest" if from_ingest else "library:synthetic",
                          zone,zone/"history",private_local=True)
    settings.update_history_storage(binding,expected={},expected_sources=source_signature(settings),path=settings_path)
    state=AppState(settings=settings,knowledge=TagDatabase(tmp_path/"tags.json"))
    state.history_configuration=HistoryConfigurationService(settings,settings_path=settings_path)

    class Backend:
        model_id="synthetic/retry-tagger"
        batch_size=1
        def __init__(self): self.calls={path:0 for path in images}
        def evidence_identity(self):
            return {"model_id":self.model_id,"model_revision":"v1","kind":"sdxl_tags","prompt":"","settings":{}}
        def analyze(self,image):
            path=Path(image)
            self.calls[path]+=1
            if path==images[0] and self.calls[path]==1:
                raise ValueError("Synthetic first-attempt failure")
            return InterrogationResult(
                self.model_id,"sdxl_tags",tags=[TagPrediction("blue eyes",0.99)],
                model_revision="v1",raw_output={"synthetic":True},
            )
    backend=Backend()
    monkeypatch.setattr(ai_run_dialog,"configured_wd_backends",lambda _settings:[backend])
    # Keep the actual Setup-required question and nested Setup dialog in both
    # page journeys. Only the component inventory is synthetic; no install runs.
    model_ready=[False]
    class SyntheticDependencyService(DependencyService):
        def __init__(self,settings):
            self.settings=settings
            self.recovered_removals=[]
            self.recovered_installs=[]
        def components(self,*,include_sizes=True):
            names=set().union(*(dependency_dialog.capability_components(key,self)
                                for key in ("application","metadata","wd","joy")))
            return [DependencyComponent(
                name,"Synthetic components","UI journey fixture",
                model_ready[0] or name not in dependency_dialog.capability_components("wd",self),
                "Synthetic fixture",
            ) for name in sorted(names)]
        def component(self,name):
            return next((item for item in self.components(include_sizes=False)
                         if item.name==name),None)
        def component_pack_available(self): return False
    monkeypatch.setattr(dependency_dialog,"DependencyService",SyntheticDependencyService)

    app=qt_test_scope.app
    capture_root=os.environ.get("COLLECTIGEN_RUN_AI_RETRY_JOURNEY_CAPTURE_DIR")
    capture_theme=os.environ.get("COLLECTIGEN_RUN_AI_RETRY_JOURNEY_THEME","dark")
    assert capture_theme in {"dark","light"}
    reports=[]
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import build_test_evidence,claim_output_directory
        from version import VERSION
        if os.name=="nt":
            font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
            app.setFont(QFont("Segoe UI",10))
        apply_theme(app,capture_theme,False)
        case=("ingest" if from_ingest else "dataset")+(
            "-scope-changed" if scope_changed else "-setup-cancelled" if setup_cancelled else ""
        )
        output=claim_output_directory(Path(capture_root)/case)
        monkeypatch.setattr(visual,"OUTPUT",output)

    def capture(widget,name):
        if capture_root:
            width,height=(1920,1080) if widget is window else (980,700)
            if isinstance(widget,dependency_dialog.DependencyDialog) and not widget.show_all_setup_button.isChecked():
                width,height=980,520
            reports.append(visual.capture(app,widget,name,width,height))

    phase=["start"]; errors=[]; active=[False]
    recovery=scope_changed or setup_cancelled
    journey_timeout=(75 if capture_root else 45) if recovery else (150 if capture_root else 90)
    deadline=time.monotonic()+(journey_timeout if from_ingest else 90)
    root_dialog=[None]; retry_dialog=[None]; successful_sidecar=[None]
    retry_attempts=[1]
    window=None

    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled(),phase[0]
        QTest.mouseClick(widget,Qt.LeftButton)

    def later(next_phase,action):
        phase[0]=next_phase
        QTimer.singleShot(0,action)

    def drive():
        nonlocal deadline
        if active[0]: return
        active[0]=True
        visible=[]
        try:
            assert time.monotonic()<deadline,phase[0]
            visible=[widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            page=getattr(window,"ingest_page" if from_ingest else "dataset_page",None)
            dialogs=[widget for widget in visible if isinstance(widget,RunAIDialog)]
            setup=next((widget for widget in visible if isinstance(widget,dependency_dialog.DependencyDialog)),None)
            setup_question=next((widget for widget in visible if isinstance(widget,QMessageBox)
                                 and widget.windowTitle()=="Setup required"),None)
            retry=next((widget for widget in dialogs if widget.scope=="retry"),None)
            original=next((widget for widget in dialogs if widget.scope!="retry"),None)
            editor=next((widget for widget in visible if isinstance(widget,ImageDataEditor)),None)
            if phase[0]=="start" and page is not None and page.isVisible():
                if from_ingest:
                    owner=next(item for item in window.command_bar._commands
                               if item.source is page.refresh_button)
                    command=next(button for item,button in window.command_bar._buttons
                                 if item is owner)
                else:
                    command=next(button for button in window.findChildren(QAbstractButton)
                                 if button.text()=="Refresh Libraries" and button.isVisible())
                later("scan",lambda:click(command))
            elif phase[0]=="scan":
                if from_ingest:
                    if page._scan_task is not None or page._state_scan_task is not None: return
                    if not all(path in page.images for path in images): return
                else:
                    if window._scan_thread is not None or page.has_active_background_work(): return
                    if not all(path in page.dataset.images for path in images): return
                    deadline=time.monotonic()+journey_timeout
                tabs=page.stage_tabs
                index=next(index for index in range(tabs.count()) if tabs.tabData(index)=="partial")
                later("stage",lambda:QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(index).center()))
            elif phase[0]=="stage":
                if page.current_stage()!="partial" or page.has_active_background_work(): return
                if not all(str(path) in page.cards for path in images): return
                capture(window,"two_images")
                later("selected",lambda:click(page.select_all_button))
            elif phase[0]=="selected":
                if set(page.selected_paths())!=set(images): return
                card=page.cards[str(images[0])]
                assert card.isVisible() and card._marked_selected
                action=page.run_ai_selected_action
                assert action.text()=="Choose AI tags or descriptions for selected images…"
                assert "skips reading existing text files" in action.toolTip()
                assert action.isEnabled() and action.isVisible()
                capture(window,"exact_selection")
                launcher=page.preparation_controls.action_button
                launcher.setFocus()
                assert "Alt+Down" in launcher.accessibleDescription()
                later("preparation_menu",lambda:QTest.keyClick(launcher,Qt.Key_Down,Qt.AltModifier))
            elif phase[0]=="preparation_menu":
                menu=page.preparation_controls.action_button.menu()
                if not menu.isVisible(): return
                for _ in menu.actions():
                    if menu.activeAction() is page.run_ai_selected_action:
                        break
                    QTest.keyClick(menu,Qt.Key_Down)
                assert menu.activeAction() is page.run_ai_selected_action
                later("initial_dialog",lambda:QTest.keyClick(menu,Qt.Key_Return))
            elif phase[0]=="initial_dialog" and original is not None:
                root_dialog[0]=original
                assert set(original.images)==set(images) and original.scope=="selection"
                assert original.tags.isChecked() and original.descriptions.isChecked()
                QTest.mouseClick(original.descriptions,Qt.LeftButton,
                                 pos=QPoint(10,original.descriptions.height()//2))
                assert not original.descriptions.isChecked()
                capture(original,"run_ai_exact_scope")
                later("setup_question",lambda:click(original.run_button))
            elif phase[0]=="setup_question" and setup_question is not None:
                assert "AI Tags" in setup_question.text()
                capture(setup_question,"model_setup_required")
                later("setup_open",lambda:click(setup_question.button(QMessageBox.Yes)))
            elif phase[0]=="setup_open" and setup is not None:
                assert setup.capability_status["wd"].text().startswith("Not set up")
                assert setup.wd_button.hasFocus()
                assert setup.capability_rows["wd"].isVisible()
                assert not setup.capability_rows["joy"].isVisible()
                assert not setup.capability_groups["application"].isVisible()
                assert not setup.offline_group.isVisible()
                assert setup.show_all_setup_button.isVisible()
                capture(setup,"model_setup_focus")
                later("setup_all_options",lambda:click(setup.show_all_setup_button))
            elif phase[0]=="setup_all_options" and setup is not None:
                assert setup.capability_rows["wd"].isVisible()
                assert setup.capability_rows["joy"].isVisible()
                assert setup.capability_groups["application"].isVisible()
                assert setup.offline_group.isVisible()
                assert setup.details_toggle.isVisible()
                capture(setup,"model_setup_all_options")
                later("setup_focused_again",lambda:click(setup.show_all_setup_button))
            elif phase[0]=="setup_focused_again" and setup is not None:
                assert setup.capability_rows["wd"].isVisible()
                assert not setup.offline_group.isVisible()
                def return_from_setup():
                    if not setup_cancelled:
                        model_ready[0]=True
                    if scope_changed:
                        assert images[0].is_file()
                        images[0].unlink()
                    click(setup.close_button)
                later("scope_warning" if scope_changed else "setup_cancel_return" if setup_cancelled else "setup_return",return_from_setup)
            elif phase[0]=="setup_cancel_return" and original is not None:
                assert original.result_data is None and original._task is None
                assert original._history_operation is None
                assert backend.calls=={images[0]:0,images[1]:0}
                assert original.tags.isChecked() and not original.descriptions.isChecked()
                assert "AI model setup is still needed" in original.summary.text()
                assert "No AI run started" in original.summary.text()
                assert "reopen Setup" in original.summary.text()
                capture(original,"model_setup_cancel_no_run")
                later("setup_cancel_options",lambda:click(original.details_button))
            elif phase[0]=="setup_cancel_options" and original is not None and original.force.isVisible():
                later("setup_cancel_custom",lambda:click(original.force))
            elif phase[0]=="setup_cancel_custom" and original is not None:
                assert original.force.isChecked() and original.tags.isChecked()
                capture(original,"model_setup_cancel_custom_choices")
                later("setup_cancel_options_closed",lambda:click(original.details_button))
            elif phase[0]=="setup_cancel_options_closed" and original is not None and not original.force.isVisible():
                assert original._options().force_all_ai
                later("setup_cancel_done",lambda:click(original.cancel_button))
            elif phase[0]=="setup_cancel_done" and original is None:
                assert set(page.selected_paths())==set(images)
                phase[0]="done"
                driver.stop()
            elif phase[0]=="scope_warning":
                warning=next((widget for widget in visible if isinstance(widget,QMessageBox)
                              and widget is not setup_question),None)
                if warning is not None:
                    capture(warning,"scope_changed_warning")
                    later("scope_hold",lambda:click(warning.button(QMessageBox.Ok)))
                elif original is not None and "scope changed during model setup" in original.summary.text():
                    phase[0]="scope_hold"
            elif phase[0]=="scope_hold" and original is not None:
                assert original.result_data is None and original._task is None
                assert original._history_operation is None
                assert backend.calls=={images[0]:0,images[1]:0}
                assert "scope changed during model setup" in original.summary.text()
                assert "refresh the image workspace" in original.summary.text()
                assert "No AI run started" in original._window_status_footer.notice.toolTip()
                capture(original,"scope_changed_no_run")
                later("scope_done",lambda:click(original.cancel_button))
            elif phase[0]=="scope_done" and original is None:
                phase[0]="done"
                driver.stop()
            elif phase[0]=="setup_return" and original is not None:
                assert original.result_data is None and original._task is None
                assert original._history_operation is None
                assert backend.calls=={images[0]:0,images[1]:0}
                assert "choose Run AI again" in original.summary.text()
                assert original.tags.isChecked() and not original.descriptions.isChecked()
                capture(original,"model_setup_return_no_run")
                later("mixed",lambda:click(original.run_button))
            elif phase[0]=="mixed" and original is not None and original.result_data is not None:
                assert original.result_data.outcome_counts()["failed"]==1
                assert original.result_data.outcome_counts()["completed"]==1
                assert original.retry_button.isVisible()
                assert backend.calls=={images[0]:1,images[1]:1}
                successful_sidecar[0]=images[1].with_suffix(".tags.json").read_bytes()
                capture(original,"mixed_result")
                later("cancel_retry",lambda:click(original.retry_button))
            elif phase[0]=="cancel_retry" and retry is not None:
                assert retry.images==(images[0],) and retry.tags.isChecked()
                assert not retry.descriptions.isChecked()
                capture(retry,"failed_only_review")
                later("retry_cancelled",lambda:click(retry.cancel_button))
            elif phase[0]=="retry_cancelled" and retry is None and original is not None:
                assert original.retry_button.isVisible() and original.latest_retry_result is None
                assert backend.calls=={images[0]:1,images[1]:1}
                capture(original,"cancelled_retry_return")
                later("run_retry",lambda:click(original.retry_button))
            elif phase[0]=="run_retry" and retry is not None:
                retry_dialog[0]=retry
                assert retry.images==(images[0],)
                QTest.mouseClick(retry.force,Qt.LeftButton,
                                 pos=QPoint(10,retry.force.height()//2))
                assert retry.force.isChecked()
                capture(retry,"customized_retry")
                later("retry_result",lambda:click(retry.run_button))
            elif phase[0]=="retry_result" and retry is not None and retry.result_data is None:
                if retry._task is None:
                    assert "No retry started" in retry.summary.text(),retry.summary.text()
                    assert backend.calls=={images[0]:1,images[1]:1}
                    if window.state.jobs.active(): return
                    retry_attempts[0]+=1
                    assert retry_attempts[0]<=3
                    capture(retry,"retry_waited_for_refresh")
                    later("retry_restarting",lambda:click(retry.run_button))
            elif phase[0]=="retry_restarting" and retry is not None:
                phase[0]="retry_result"
            elif phase[0]=="retry_result" and retry is not None and retry.result_data is not None:
                assert retry.result_data.outcome_counts()["completed"]==1
                assert retry.result_data.review_paths==[images[0]]
                assert "Already working" not in retry._window_status_footer.notice.text()
                assert backend.calls=={images[0]:2,images[1]:1}
                assert images[1].with_suffix(".tags.json").read_bytes()==successful_sidecar[0]
                capture(retry,"retry_saved_result")
                later("editor",lambda:click(retry.review_button))
            elif phase[0]=="editor" and editor is not None:
                assert editor.record.image_path==images[0]
                assert not any(widget.isVisible() for widget in dialogs)
                assert set(page.selected_paths())==set(images)
                capture(editor,"review_failed_image_findings")
                cancel=next(button for button in editor.findChildren(QAbstractButton)
                            if button.text()=="Cancel" and button.isVisible())
                later("editor_closed",lambda:click(cancel))
            elif phase[0]=="editor_closed" and editor is None:
                assert page.isVisible() and set(page.selected_paths())==set(images)
                phase[0]="done"
                driver.stop()
        except Exception as exc:
            errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in visible:
                if isinstance(widget,QDialog): widget.done(QDialog.Rejected)
        finally:
            active[0]=False

    driver=qt_test_scope.own_timer(QTimer());driver.setInterval(30);driver.timeout.connect(drive)
    try:
        window=qt_test_scope.show(TagManagerWindow(settings=settings,state=state,genuinely_new_profile=False))
        item=next(window.navigation.item(i) for i in range(window.navigation.count())
                  if window.navigation.item(i).text()==("Ingest" if from_ingest else "Dataset"))
        window.navigation.scrollToItem(item)
        QTest.mouseClick(window.navigation.viewport(),Qt.LeftButton,
                         pos=window.navigation.visualItemRect(item).center())
        driver.start()
        while phase[0]!="done" and not errors and time.monotonic()<deadline:
            QTest.qWait(20)
            time.sleep(.002)
        assert not errors,"\n".join(errors)
        assert phase[0]=="done",(phase[0],backend.calls)
        if recovery:
            assert backend.calls=={images[0]:0,images[1]:0}
            assert root_dialog[0] is not None and root_dialog[0]._history_operation is None
            assert not ImageRecord(images[1]).annotation.ai_evidence
            if capture_root:
                (output/"report.json").write_text(json.dumps({
                    "route":"Selected Run AI > model setup > "+("changed-image hold" if scope_changed else "cancelled setup"),
                    "theme":capture_theme,"captures":reports,
                    "provenance":build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__)),
                },indent=2),encoding="utf-8")
            return
        assert backend.calls=={images[0]:2,images[1]:1}
        original=root_dialog[0];retry=retry_dialog[0]
        assert original is not None and retry is not None
        assert original._history_operation.operation_id!=retry._history_operation.operation_id
        for operation,path in ((original._history_operation,images[1]),(retry._history_operation,images[0])):
            context=operation.context_for(path)
            versions=context.store.query(context.entity,operation_id=operation.operation_id,limit=50).versions
            assert any(version.origin=="save" for version in versions)
        assert images[1].with_suffix(".tags.json").read_bytes()==successful_sidecar[0]
        assert len(ImageRecord(images[0]).annotation.ai_evidence)==1
        assert len(ImageRecord(images[1]).annotation.ai_evidence)==1
        if capture_root:
            (output/"report.json").write_text(json.dumps({
                "route":"Selected Run AI > model setup return > failed-only retry",
                "theme":capture_theme,"captures":reports,
                "provenance":build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__)),
            },indent=2),encoding="utf-8")
    finally:
        driver.stop()
