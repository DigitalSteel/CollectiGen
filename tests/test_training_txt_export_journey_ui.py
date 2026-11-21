"""Entire frozen TXT export review through the real Dataset entry."""
from __future__ import annotations

import json
import os
import time
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QColor,QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QAbstractButton,QDialog,QDialogButtonBox,QMessageBox


def test_dataset_entire_training_txt_review_and_export(monkeypatch,tmp_path,qt_test_scope):
    from core import AppSettings,ImageRecord,LibraryProfile,LibraryProfileRegistry,LibraryRole
    from core.dataset_export import DatasetCaptionExportService
    from qt_app.main_window import TagManagerWindow
    from qt_app.dataset_page import _TrainingTXTExportDialog
    from qt_app.training_txt_export_dialog import TrainingTXTExportDestinationDialog,TrainingTXTExportPlanDialog
    import qt_app.dataset_page as dataset_module
    from core.metadata_sync import MetadataSyncService

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    # This export journey exercises the real unavailable-Metadata path, not
    # installed ExifTool integration. Retain sidecar/TXT reads and classification.
    monkeypatch.setattr(MetadataSyncService,"is_available",lambda _self:False)
    library=tmp_path/"Synthetic Training Sources"
    library.mkdir()
    output=tmp_path/"Synthetic TXT Export"
    output.mkdir()
    paths=[]
    for index in range(201):
        path=library/f"image-{index:03}.png"
        pixels=QImage(32,32,QImage.Format_RGB32)
        pixels.fill(QColor("#527aab"))
        assert pixels.save(str(path))
        record=ImageRecord(path)
        record.annotation.sdxl_tags=["solo","blue"]
        record.save_sidecar()
        paths.append(path)
    settings=AppSettings()
    profile=LibraryProfile.create("Synthetic Training Sources",library,LibraryRole.LOCAL_ONLY)
    settings.set_library_registry(LibraryProfileRegistry([profile]),active_library_id=profile.stable_id)
    settings.library_scope_ids=[profile.stable_id]
    settings.restore_last_dataset=True
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.auto_import_source_evidence=False
    settings.auto_run_wd_on_managed_images=False
    settings.auto_run_joy_on_managed_images=False
    settings.suggest_wd_for_missing_tags=False
    settings.suggest_joycaption_for_missing_descriptions=False
    settings.gallery_content_level="explicit"
    settings.gallery_hidden_ratings=[]
    settings.gallery_blur_unknown=False
    settings.export_content_level="explicit"
    settings.external_write_backup_directory=str(tmp_path/"Protected TXT Backups")
    settings.save()
    monkeypatch.setattr(dataset_module.QFileDialog,"getExistingDirectory",lambda *_args,**_kwargs:str(output))

    app=qt_test_scope.app
    capture_root=os.environ.get("COLLECTIGEN_TRAINING_TXT_CAPTURE_DIR")
    reports=[]
    timings={}
    admission_metrics={}
    diagnostic_stage=["startup"]
    if os.environ.get("COLLECTIGEN_TRAINING_TXT_PROFILE_ADMISSION")=="1":
        from contextlib import contextmanager
        from threading import Lock
        from core.automation_rule_conversion import RulePairAdmission
        import core.automation_repository as repository
        metric_lock=Lock()
        original_admit=RulePairAdmission.admit
        original_engine=repository._active_automation_engine_admitted

        def record_metric(stage,kind,elapsed):
            with metric_lock:
                values=admission_metrics.setdefault(stage,{})
                metric=values.setdefault(kind,{"calls":0,"seconds":0.0,"maximum_seconds":0.0})
                metric["calls"]+=1
                metric["seconds"]+=elapsed
                metric["maximum_seconds"]=max(metric["maximum_seconds"],elapsed)

        @contextmanager
        def measured_admit(self):
            stage=diagnostic_stage[0]
            started=time.perf_counter()
            with original_admit(self):
                record_metric(stage,"admission_acquisition",time.perf_counter()-started)
                yield

        def measured_engine(*args,**kwargs):
            stage=diagnostic_stage[0]
            started=time.perf_counter()
            try:
                return original_engine(*args,**kwargs)
            finally:
                record_metric(stage,"admitted_engine_body",time.perf_counter()-started)

        monkeypatch.setattr(RulePairAdmission,"admit",measured_admit)
        monkeypatch.setattr(repository,"_active_automation_engine_admitted",measured_engine)
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory,build_test_evidence
        from version import VERSION
        if os.name=="nt":
            font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
            app.setFont(QFont("Segoe UI",10))
        apply_theme(app,os.environ.get("COLLECTIGEN_TRAINING_TXT_THEME","dark"),False)
        capture_output=claim_output_directory(Path(capture_root))
        monkeypatch.setattr(visual,"OUTPUT",capture_output)

    def wait_for(predicate,label,timeout=40):
        diagnostic_stage[0]=label
        started=time.monotonic()
        deadline=time.monotonic()+timeout
        while not predicate() and time.monotonic()<deadline:
            QTest.qWait(20)
            time.sleep(.003)
        if not predicate():
            active=[name for name,value in vars(page).items()
                    if name.endswith("_task") and value is not None]
            detail=(f"scan={window._scan_thread is not None}; "
                    f"loaded={len(page.dataset.images)}; "
                    f"expected loaded={sum(path in page.dataset.images for path in paths)}; "
                    f"tasks={active}; status={page.header.status.text()}; "
                    f"footer={window.statusBar().currentMessage()}")
            detail+="\n"+"\n".join("".join(traceback.format_stack(frame))
                for frame in sys._current_frames().values()
                if any(entry.filename.endswith("workers.py")
                       for entry in traceback.extract_stack(frame)))
            raise AssertionError(label+": "+detail)
        timings[label]=round(time.monotonic()-started,3)

    def click(widget):
        assert widget.isVisible() and widget.isEnabled(),widget.objectName()
        QTest.mouseClick(widget,Qt.LeftButton)

    def button(parent,text):
        return next(widget for widget in parent.findChildren(QAbstractButton)
                    if widget.isVisible() and widget.text().replace("&","")==text)

    def capture(widget,name):
        if capture_root:
            width,height=(1920,1080) if widget is window else (1180,820)
            reports.append(visual.capture(app,widget,name,width,height))

    window=qt_test_scope.show(TagManagerWindow(settings=settings,genuinely_new_profile=False))
    item=next(window.navigation.item(index) for index in range(window.navigation.count())
              if window.navigation.item(index).text()=="Dataset")
    window.navigation.scrollToItem(item)
    QTest.mouseClick(window.navigation.viewport(),Qt.LeftButton,
                     pos=window.navigation.visualItemRect(item).center())
    page=window.dataset_page
    click(button(window,"Refresh Libraries"))
    wait_for(lambda:window._scan_thread is None and not page.has_active_background_work()
             and all(path in page.dataset.images for path in paths),"Synthetic source scan",120)
    if page.empty_results_panel.isVisible() and page.browse_stage_button.isVisible():
        click(page.browse_stage_button)
    wait_for(lambda:page.select_all_button.isVisible() and page.select_all_button.isEnabled(),"Select all source results")
    confirmations=[]
    confirmation_timer=qt_test_scope.own_timer(QTimer())
    def confirm_all_results():
        question=next((widget for widget in QApplication.topLevelWidgets()
                       if isinstance(widget,QMessageBox) and widget.isVisible()
                       and widget.windowTitle()=="Check all results"),None)
        if question is not None:
            confirmation_timer.stop()
            confirmations.append(question.text())
            capture(question,"00_select_all_confirmation")
            click(question.button(QMessageBox.Yes))
    confirmation_timer.setInterval(20)
    confirmation_timer.timeout.connect(confirm_all_results)
    confirmation_timer.start()
    selection_started=time.monotonic()
    click(page.select_all_button)
    timings["Select All including confirmation"]=round(time.monotonic()-selection_started,3)
    confirmation_timer.stop()
    assert len(confirmations)==1 and "201" in confirmations[0]
    assert set(page.selected_paths())==set(paths)
    baseline={path:path.read_bytes() for image in paths for path in (image,image.with_suffix(".tags.json"))}
    tabs=window.command_bar.tabs
    index=next(index for index in range(tabs.count()) if tabs.tabData(index)=="Training")
    QTest.mouseClick(tabs,Qt.LeftButton,pos=tabs.tabRect(index).center())
    capture(window,"01_selected_training_scope")
    click(button(window,"Review Caption Rules…"))
    projection=page.training_caption_projection
    assert projection.isVisible()
    reviewed=[]

    def open_export(cancel):
        phase=["profile"]
        errors=[]
        busy=[False]
        deadline=time.monotonic()+50
        timer=qt_test_scope.own_timer(QTimer())

        def drive():
            if busy[0]:
                return
            busy[0]=True
            visible=[]
            try:
                assert time.monotonic()<deadline,phase[0]
                visible=[widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
                profile_dialog=next((widget for widget in visible if isinstance(widget,_TrainingTXTExportDialog)),None)
                destination=next((widget for widget in visible if isinstance(widget,TrainingTXTExportDestinationDialog)),None)
                review=next((widget for widget in visible if isinstance(widget,TrainingTXTExportPlanDialog)),None)
                if phase[0]=="profile" and profile_dialog is not None:
                    choice=profile_dialog.profile_choice.findData("collectigen.sdxl.tags-only")
                    assert choice>=0
                    profile_dialog.profile_choice.setFocus()
                    QTest.keyClick(profile_dialog.profile_choice,Qt.Key_Home)
                    for _ in range(choice):
                        QTest.keyClick(profile_dialog.profile_choice,Qt.Key_Down)
                    assert profile_dialog.profile_choice.currentData()=="collectigen.sdxl.tags-only"
                    phase[0]="destination"
                    click(button(profile_dialog,"Continue…"))
                elif phase[0]=="destination" and destination is not None:
                    click(destination.separate)
                    assert destination.destination_mode=="separate"
                    capture(destination,"02_choose_separate_destination" if cancel else "06_confirm_destination")
                    phase[0]="plan"
                    click(destination.continue_button)
                elif phase[0]=="plan" and review is not None:
                    assert len(review.plan.items)==201 and review.plan.write_count==201
                    assert review.tree.topLevelItemCount()==200
                    assert not list(output.glob("*.txt"))
                    capture(review,"03_full_plan_first_page" if cancel else "07_reopened_full_plan")
                    click(review.next)
                    assert review.tree.topLevelItemCount()==1
                    late=review.plan.items[200]
                    assert review.selected_target.text()==str(late.target)
                    assert review.caption.text.toPlainText()==late.caption
                    assert review.page_status.text()=="Results 201–201 of 201"
                    capture(review,"04_late_exact_caption" if cancel else "08_late_result_before_export")
                    QTest.keyClicks(review.search,late.image.name)
                    assert review.tree.topLevelItemCount()==1
                    assert review.export_button.text()=="Export 201 Changed TXT"
                    QTest.keyClicks(review.search," no match")
                    assert review.tree.topLevelItemCount()==0
                    assert "Clear search" in review.page_status.text()
                    assert review.export_button.text()=="Export 201 Changed TXT"
                    capture(review,"05_no_match_recovery" if cancel else "09_filtered_scope_still_full")
                    review.search.setFocus()
                    QTest.keyClick(review.search,Qt.Key_A,Qt.ControlModifier)
                    QTest.keyClick(review.search,Qt.Key_Backspace)
                    assert review.tree.topLevelItemCount()==200
                    click(review.next)
                    reviewed.append(review.plan)
                    phase[0]="done"
                    timer.stop()
                    if cancel:
                        click(review.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
                    else:
                        if review.privacy_confirmation is not None:
                            click(review.privacy_confirmation)
                        click(review.export_button)
            except Exception as exc:
                errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
                timer.stop()
                for widget in visible:
                    if isinstance(widget,QDialog):
                        widget.done(QDialog.Rejected)
            finally:
                busy[0]=False

        timer.setInterval(20)
        timer.timeout.connect(drive)
        timer.start()
        click(projection.export_button)
        wait_for(lambda:phase[0]=="done" or bool(errors),"Exact TXT review completion")
        timer.stop()
        assert not errors,"\n".join(errors)

    open_export(True)
    assert not list(output.glob("*.txt"))
    assert not (output/DatasetCaptionExportService.MANIFEST_NAME).exists()
    assert {path:path.read_bytes() for path in baseline}==baseline
    assert set(page.selected_paths())==set(paths)
    open_export(False)
    wait_for(lambda:page._training_export_task is None and not page.has_active_background_work(),"Verified TXT export")
    plan=reviewed[-1]
    assert len(list(output.glob("*.txt")))==201
    for result in plan.items:
        assert result.target.read_text(encoding="utf-8")==result.caption
    assert (output/DatasetCaptionExportService.MANIFEST_NAME).exists()
    assert {path:path.read_bytes() for path in baseline}==baseline
    assert not list(library.glob("*.txt"))
    assert set(page.selected_paths())==set(paths)
    wait_for(lambda:"Created 201" in window.statusBar().currentMessage(),"Visible saved export outcome")
    capture(window,"10_verified_export_return")
    if capture_root:
        assert not [report for report in reports if report["issues"]]
        evidence=build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__))
        (capture_output/"report.json").write_text(json.dumps({**evidence,
            "scope":"Dataset full-plan review, late caption, filter recovery, cancellation and exact separate TXT export",
            "timings_seconds":timings,"admission_metrics":admission_metrics,
            "metric_boundary":"Acquisition timers stop before admitted work; engine-body timers can contain nested admissions. Stage labels describe the test's current wait, not exclusive full phases. Do not sum overlapping totals.",
            "captures":reports},indent=2),encoding="utf-8")
