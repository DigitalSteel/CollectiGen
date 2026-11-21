"""Caption-rule diagnosis, correction and exact export through Dataset controls."""

import json
import os
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QAbstractButton


def test_dataset_caption_rule_review_failure_filters_retry_and_return(monkeypatch,tmp_path,qt_test_scope):
    _caption_rule_route(monkeypatch,tmp_path,qt_test_scope,save_and_export=False)


def test_dataset_caption_rule_saved_correction_then_exact_export(monkeypatch,tmp_path,qt_test_scope):
    _caption_rule_route(monkeypatch,tmp_path,qt_test_scope,save_and_export=True)


def _caption_rule_route(monkeypatch,tmp_path,qt_test_scope,*,save_and_export):
    from core import ImageRecord
    from core.automation_rules import AutomationEngine
    from core.library_profiles import LibraryProfile,LibraryProfileRegistry,LibraryRole
    from core.settings import AppSettings
    from qt_app.dataset_page import _TrainingTXTExportDialog
    from qt_app.image_data_editor import ImageDataEditor
    from qt_app.main_window import TagManagerWindow
    import qt_app.training_caption_projection_widget as projection_module

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    library=tmp_path/"Synthetic Caption Review"
    library.mkdir()
    paths=[]
    for index,name in enumerate(("first.png","second.png","unselected.png")):
        path=library/name
        image=QImage(320,240,QImage.Format_RGB32)
        image.fill(QColor(("#527aab","#ab7952","#52ab79")[index]))
        assert image.save(str(path))
        record=ImageRecord(path)
        record.annotation.sdxl_tags=["shirt","blue"]
        record.annotation.plain_language=["A synthetic solid-color rectangle."]
        record.save_sidecar()
        paths.append(path)
    first,second,unselected=paths
    source_pixels={path:QImage(str(path)).copy() for path in paths}
    baseline={path:path.read_bytes() for path in [*paths,*(path.with_suffix(".tags.json") for path in paths)]}
    profile=LibraryProfile.create("Synthetic Caption Review",library,LibraryRole.LOCAL_ONLY)
    settings=AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([profile]),active_library_id=profile.stable_id)
    settings.library_scope_ids=[profile.stable_id]
    settings.restore_last_dataset=True
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.suggest_wd_for_missing_tags=False
    settings.suggest_joycaption_for_missing_descriptions=False
    settings.gallery_content_level="explicit"
    settings.gallery_hidden_ratings=[]
    settings.gallery_blur_unknown=False
    if save_and_export:
        settings.export_content_level="explicit"
        settings.external_write_backup_directory=str(tmp_path/"Protected TXT Backups")
    settings.save()
    engine=AutomationEngine({"merge_rules":[{
        "remove":["shirt","blue"],"replace":"blue shirt",
        "confidence":.99,"intent":"training_projection",
    }]})
    original_preview=engine.preview
    failure=[True]
    checked=[]
    def preview(values,**kwargs):
        checked.extend(values)
        assert kwargs=={"automatic_only":True}
        if second in values and failure[0]:
            raise OSError("Synthetic image data could not be read. Check file access.")
        return original_preview(values,**kwargs)
    monkeypatch.setattr(engine,"preview",preview)
    if not save_and_export:
        monkeypatch.setattr(projection_module,"active_automation_engine",lambda _knowledge:engine)
    app=qt_test_scope.app
    capture_root=os.environ.get("COLLECTIGEN_CAPTION_RULE_CAPTURE_DIR")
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
        apply_theme(app,os.environ.get("COLLECTIGEN_CAPTION_RULE_THEME","dark"),False)
        output=claim_output_directory(Path(capture_root))
        monkeypatch.setattr(visual,"OUTPUT",output)

    def wait_for(predicate,label,timeout=25):
        deadline=time.monotonic()+timeout
        while not predicate() and time.monotonic()<deadline:
            QTest.qWait(20)
            time.sleep(.003)
        assert predicate(),label

    def click(widget,modifiers=Qt.NoModifier):
        assert widget is not None and widget.isVisible() and widget.isEnabled(),getattr(widget,"text",lambda:"")()
        QTest.mouseClick(widget,Qt.LeftButton,modifiers)

    def button(parent,text):
        result=next((widget for widget in parent.findChildren(QAbstractButton)
                     if widget.isVisible() and widget.text().replace("&","")==text),None)
        assert result is not None,text
        return result

    def select_tab(tabs,text):
        bar=tabs.tabBar()
        labels=[bar.tabText(index) for index in range(bar.count())]
        assert text in labels,labels
        index=labels.index(text)
        assert bar.isTabVisible(index)
        QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(index).center())

    def capture(widget,name):
        if capture_root:
            width,height=(1920,1080) if widget is window else (1180,820)
            reports.append(visual.capture(app,widget,name,width,height))

    window=qt_test_scope.show(TagManagerWindow(settings=settings,genuinely_new_profile=False))
    window.resize(1920,1080)
    navigation=window.navigation
    item=next(navigation.item(index) for index in range(navigation.count())
              if navigation.item(index).text()=="Dataset")
    navigation.scrollToItem(item)
    QTest.mouseClick(navigation.viewport(),Qt.LeftButton,pos=navigation.visualItemRect(item).center())
    page=window.dataset_page
    if save_and_export:
        from core import active_automation_engine
        window.state.knowledge.add_merge_rule(["shirt","blue"],"blue shirt",require_review=False)
        window.state.knowledge.save()
        engine=active_automation_engine(window.state.knowledge)
        original_preview=engine.preview
        monkeypatch.setattr(engine,"preview",preview)
    click(button(window,"Refresh Libraries"))
    wait_for(lambda:window._scan_thread is None and not page.has_active_background_work()
             and all(path in page.dataset.images for path in paths),"Synthetic Dataset scan")
    if page.empty_results_panel.isVisible() and page.browse_stage_button.isVisible():
        click(page.browse_stage_button)
    wait_for(lambda:not page.has_active_background_work() and all(str(path) in page.cards for path in paths),"Dataset cards")
    # Normal scanning records file identities; the read-only rule review begins here.
    baseline={path:path.read_bytes() for path in baseline}
    click(page.cards[str(first)].preview)
    click(page.cards[str(second)].preview,Qt.ControlModifier)
    assert set(page.selected_paths())=={first,second}
    command_tabs=window.command_bar.tabs
    training_index=next(index for index in range(command_tabs.count())
                        if command_tabs.tabData(index)=="Training")
    QTest.mouseClick(command_tabs,Qt.LeftButton,pos=command_tabs.tabRect(training_index).center())
    click(button(window,"Review Caption Rules…"))
    projection=page.training_caption_projection
    assert projection.isVisible() and projection._paths==(first,second)
    assert projection._task is None
    assert projection.filters_panel.isHidden()
    capture(window,"01_caption_rule_start")
    click(projection.preview_button)
    wait_for(lambda:projection._task is None and projection._preview_run,"Partial rule preview")
    assert checked==[first,second]
    assert projection.results.topLevelItemCount()==1
    assert projection._errors and projection.preview_button.text()=="Retry Preview"
    wait_for(lambda:"Review Read Problems" in window.statusBar().currentMessage(),"Partial preview footer")
    capture(window,"02_partial_preview")
    select_tab(projection.result_tabs,"Read Problems (1)")
    assert second.name in projection.errors_tree.topLevelItem(0).text(0)
    assert "Check file access" in projection.error_detail.toPlainText()
    capture(window,"03_read_problem")

    modal_errors=[]
    editor_seen=[]
    def cancel_editor():
        editor=next((widget for widget in QApplication.topLevelWidgets()
                     if isinstance(widget,ImageDataEditor) and widget.isVisible()),None)
        if editor is None:return
        try:
            assert editor.record.image_path==second
            editor_seen.append(True)
            click(button(editor,"Cancel"))
        except Exception as exc:
            modal_errors.append(str(exc)); editor.reject()
    editor_timer=qt_test_scope.own_timer(QTimer())
    editor_timer.setInterval(20); editor_timer.timeout.connect(cancel_editor)
    editor_timer.start()
    click(projection.error_edit_button)
    wait_for(lambda:bool(editor_seen) and not page.has_active_background_work(),"Image editor cancellation")
    editor_timer.stop()
    assert not modal_errors
    assert projection._paths==(first,second)
    select_tab(projection.result_tabs,"Rule Effects")
    click(projection.customize_filters)
    click(projection.search)
    QTest.keyClicks(projection.search,"deliberately-unmatched")
    assert projection.results.topLevelItemCount()==0
    capture(window,"04_expert_filters")
    click(projection.customize_filters)
    assert projection.clear_filters_button.isVisible()
    click(projection.clear_filters_button)
    assert projection.results.topLevelItemCount()==1
    assert projection._paths==(first,second)
    failure[0]=False
    click(projection.preview_button)
    wait_for(lambda:projection._task is None and not projection._errors and projection._preview_run,"Fresh retry")
    assert checked==[first,second,first,second]
    assert projection.results.topLevelItemCount()==2
    assert not projection.result_tabs.isTabVisible(1)
    assert "2 of 2 images checked" in projection.result_summary.text()
    wait_for(lambda:"Preview complete" in window.statusBar().currentMessage(),"Completed preview footer")
    capture(window,"05_preview_recovered")
    if save_and_export:
        from PySide6.QtWidgets import QDialog,QDialogButtonBox,QMessageBox
        from qt_app.training_txt_export_dialog import TrainingTXTExportDestinationDialog,TrainingTXTExportPlanDialog
        import qt_app.dataset_page as dataset_module
        from core import DatasetCaptionExportService
        output_folder=tmp_path/"Caption Outputs"
        output_folder.mkdir()
        monkeypatch.setattr(dataset_module.QFileDialog,"getExistingDirectory",lambda *_a,**_k:str(output_folder))
        corrected="A corrected synthetic rectangle for the training study."
        saved=[]
        metadata_returned=[]
        save_retried=[]
        editor_deadline=time.monotonic()+30
        def save_editor():
            visible=[widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            message=next((widget for widget in visible if isinstance(widget,QMessageBox)),None)
            editor=next((widget for widget in visible if isinstance(widget,ImageDataEditor)),None)
            try:
                assert time.monotonic()<editor_deadline,"Caption correction dialog did not complete"
                if message is not None:
                    assert message.windowTitle()=="Review Metadata before saving",message.windowTitle()
                    assert message.button(QMessageBox.Yes).text()=="Continue Save"
                    assert message.button(QMessageBox.No).text()=="Return to Editor"
                    if not metadata_returned:
                        capture(message,"06a_metadata_save_decision")
                        metadata_returned.append(True)
                        click(message.button(QMessageBox.No))
                    else:
                        click(message.button(QMessageBox.Yes))
                elif editor is not None and not saved:
                    assert editor.record.image_path==first
                    select_tab(editor.tabs,"Descriptions")
                    click(editor.prose)
                    QTest.keyClick(editor.prose,Qt.Key_A,Qt.ControlModifier)
                    QTest.keyClicks(editor.prose,corrected)
                    saved.append(True)
                    # Let this timer return before Save opens a nested modal;
                    # the same driver must remain able to answer Metadata review.
                    QTimer.singleShot(0,lambda:click(editor.save_button))
                elif editor is not None and metadata_returned and not save_retried:
                    assert editor.prose.toPlainText()==corrected
                    assert ImageRecord(first).annotation.plain_language==["A synthetic solid-color rectangle."]
                    assert first.read_bytes()==baseline[first]
                    capture(editor,"06b_metadata_return_preserves_edit")
                    save_retried.append(True)
                    QTimer.singleShot(0,lambda:click(editor.save_button))
                elif editor is not None and editor.save_failure_details_button.isVisible():
                    raise AssertionError(editor.save_status.text())
            except Exception as exc:
                modal_errors.append(str(exc)); editor_timer.stop()
                for widget in visible:
                    if isinstance(widget,QDialog):widget.done(QDialog.Rejected)
        editor_timer.timeout.disconnect()
        editor_timer.timeout.connect(save_editor); editor_timer.start()
        click(projection.edit_button)
        wait_for(lambda:bool(saved) and not page.has_active_background_work()
                 and not any(isinstance(widget,ImageDataEditor) and widget.isVisible()
                             for widget in QApplication.topLevelWidgets()),"Saved caption correction")
        editor_timer.stop()
        assert not modal_errors,modal_errors
        assert corrected in ImageRecord(first).annotation.plain_language
        assert projection._paths==(first,second)
        # The editor's saved return queues canonical Dataset reconciliation.
        # Dialog closure alone is not evidence that delivery has completed.
        wait_for(lambda:not projection._preview_run and not projection._impacts
                 and not page.has_active_background_work(),"Saved authority invalidates diagnosis")
        capture(window,"06_saved_correction_invalidated_preview")
        click(projection.preview_button)
        wait_for(lambda:projection._task is None and projection._preview_run,"Recomputed original scope")
        assert len(projection._impacts)==2 and not projection._errors
        assert "blue shirt" in projection._impacts[0].after
        reviewed=[]
        def export_exact(cancel):
            phase=["profile"]
            busy=[False]
            def drive():
                if busy[0]:return
                busy[0]=True
                visible=[widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
                try:
                    profile_dialog=next((widget for widget in visible if isinstance(widget,_TrainingTXTExportDialog)),None)
                    destination=next((widget for widget in visible if isinstance(widget,TrainingTXTExportDestinationDialog)),None)
                    review=next((widget for widget in visible if isinstance(widget,TrainingTXTExportPlanDialog)),None)
                    if phase[0]=="profile" and profile_dialog is not None:
                        choice=profile_dialog.profile_choice.findData("collectigen.sdxl.tags-and-descriptions")
                        assert choice>=0
                        profile_dialog.profile_choice.setFocus(); QTest.keyClick(profile_dialog.profile_choice,Qt.Key_Home)
                        for _ in range(choice):QTest.keyClick(profile_dialog.profile_choice,Qt.Key_Down)
                        phase[0]="destination"; click(button(profile_dialog,"Continue…"))
                    elif phase[0]=="destination" and destination is not None:
                        click(destination.separate)
                        phase[0]="plan"; click(destination.continue_button)
                    elif phase[0]=="plan" and review is not None:
                        assert {item.image for item in review.plan.items}=={first,second}
                        assert all("blue shirt" in item.caption for item in review.plan.items)
                        assert corrected in next(item.caption for item in review.plan.items if item.image==first)
                        reviewed.append(review.plan)
                        phase[0]="done"; export_timer.stop()
                        capture(review,"07_exact_caption_cancel" if cancel else "08_exact_caption_export")
                        if cancel:click(review.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
                        else:
                            if review.privacy_confirmation is not None:click(review.privacy_confirmation)
                            click(review.export_button)
                except Exception as exc:
                    modal_errors.append(f"{phase[0]}: {exc}"); export_timer.stop()
                    for widget in visible:
                        if isinstance(widget,QDialog):widget.reject()
                finally:busy[0]=False
            export_timer=qt_test_scope.own_timer(QTimer())
            export_timer.setInterval(20); export_timer.timeout.connect(drive); export_timer.start()
            click(projection.export_button)
            wait_for(lambda:phase[0]=="done" or bool(modal_errors),"Exact caption review")
            export_timer.stop()
            assert not modal_errors,modal_errors
        export_exact(True)
        assert not list(output_folder.iterdir())
        export_exact(False)
        wait_for(lambda:page._training_export_task is None and not page.has_active_background_work(),"Verified caption export")
        for item in reviewed[-1].items:
            assert item.target.read_text(encoding="utf-8")==item.caption
        assert len(list(output_folder.glob("*.txt")))==2
        assert (output_folder/DatasetCaptionExportService.MANIFEST_NAME).exists()
        click(projection.return_button)
        assert set(page.selected_paths())=={first,second}
        assert all(QImage(str(path))==source_pixels[path] for path in paths)
        assert second.read_bytes()==baseline[second] and unselected.read_bytes()==baseline[unselected]
        assert unselected.with_suffix(".tags.json").read_bytes()==baseline[unselected.with_suffix(".tags.json")]
        capture(window,"09_corrected_training_txt_complete")
        if capture_root:
            assert all(not report["issues"] for report in reports)
            evidence=build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__))
            (output/"report.json").write_text(json.dumps({**evidence,
                "scope":"Synthetic canonical caption rules, saved description and exact TXT export",
                "captures":reports},indent=2),encoding="utf-8")
        return
    exports=[]
    projection.export_requested.connect(lambda values:exports.append(tuple(values)))
    export_seen=[]
    def cancel_export():
        dialog=next((widget for widget in QApplication.topLevelWidgets()
                     if isinstance(widget,_TrainingTXTExportDialog) and widget.isVisible()),None)
        if dialog is None:return
        try:
            assert dialog.record.image_path==first
            export_seen.append(True)
            click(button(dialog,"Cancel"))
        except Exception as exc:
            modal_errors.append(str(exc)); dialog.reject()
    export_timer=qt_test_scope.own_timer(QTimer())
    export_timer.setInterval(20); export_timer.timeout.connect(cancel_export)
    export_timer.start()
    click(projection.export_button)
    export_timer.stop()
    assert export_seen and not modal_errors
    assert exports==[(first,second)]
    click(projection.return_button)
    wait_for(lambda:not page.has_active_background_work(),"Dataset return")
    assert set(page.selected_paths())=={first,second}
    assert {path:path.read_bytes() for path in baseline}==baseline
    assert not any(library.glob("*.txt"))
    capture(window,"06_dataset_return")
    if capture_root:
        assert not {Path(report["file"]).name:report["issues"] for report in reports if report["issues"]}
        evidence=build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__))
        (output/"report.json").write_text(json.dumps({**evidence,
            "scope":"Synthetic Dataset caption-rule partial failure, correction cancel, filters, retry and export cancel",
            "captures":reports},indent=2),encoding="utf-8")
