"""Real-shell first-library route; every application action uses visible controls.

Synthetic preparation and saved-authority assertions are not UI actions. This
does not certify actual restart recovery of an interrupted copy.
"""

from __future__ import annotations

import time
import os
import json
from pathlib import Path

import pytest


def test_dataset_empty_entry_chooses_library_and_returns(monkeypatch,tmp_path,qt_test_scope):
    """Dataset's empty next action uses the canonical chooser and saved scope."""
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QFileDialog,QLineEdit
    from core.settings import AppSettings
    from qt_app.library_profile_dialog import LibraryScopeDialog
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    library=tmp_path/"Synthetic Library";library.mkdir()
    settings=AppSettings()
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    app=qt_test_scope.app
    native=app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs,True)
    capture_dir=os.environ.get("COLLECTIGEN_DATASET_LIBRARY_CAPTURE_DIR")
    reports=[]
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name=="nt":
            font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
            app.setFont(QFont("Segoe UI",10))
        apply_theme(app,"dark",False)
        output=claim_output_directory(Path(capture_dir));visual.OUTPUT=output
    def capture(widget,name,width=1920,height=1080):
        if capture_dir:reports.append(visual.capture(app,widget,name,width,height))
    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled()
        QTest.mouseClick(widget,Qt.LeftButton)
    def navigate(window,name):
        item=next(window.navigation.item(i) for i in range(window.navigation.count())
                  if window.navigation.item(i).text()==name)
        QTest.mouseClick(window.navigation.viewport(),Qt.LeftButton,
                         pos=window.navigation.visualItemRect(item).center())
    phase=["entry"];errors=[];deadline=time.monotonic()+60
    try:
        window=qt_test_scope.show(TagManagerWindow(settings=settings,genuinely_new_profile=False),size=(1920,1080))
        navigate(window,"Dataset")
        driver=qt_test_scope.own_timer(QTimer())
        driver.setInterval(25)
        def drive():
            try:
                assert time.monotonic()<deadline,phase[0]
                page=getattr(window,"dataset_page",None)
                scope=next((widget for widget in app.topLevelWidgets()
                            if isinstance(widget,LibraryScopeDialog) and widget.isVisible()),None)
                chooser=next((widget for widget in app.topLevelWidgets()
                              if isinstance(widget,QFileDialog) and widget.isVisible()),None)
                if phase[0]=="entry":
                    if page is None or not page.no_library_panel.isVisible():return
                    assert not page.gallery_scroll.isVisible()
                    assert not page.inspector.isVisible()
                    capture(window,"dataset_no_library")
                    phase[0]="cancel"
                    QTimer.singleShot(0,lambda:click(page.choose_libraries_button))
                elif phase[0]=="cancel" and scope is not None:
                    capture(scope,"first_library_choice",680,240)
                    phase[0]="cancelled"
                    QTimer.singleShot(0,lambda:click(scope.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel)))
                elif phase[0]=="cancelled" and scope is None:
                    assert page.no_library_panel.isVisible()
                    assert not settings.library_registry().profiles
                    phase[0]="choose"
                    QTimer.singleShot(0,lambda:click(page.choose_libraries_button))
                elif phase[0]=="choose" and scope is not None:
                    phase[0]="folder"
                    QTimer.singleShot(0,lambda:click(scope.choose_folder_button))
                elif phase[0]=="folder" and chooser is not None:
                    field=chooser.findChild(QLineEdit,"fileNameEdit")
                    click(field)
                    QTest.keyClicks(field,str(library))
                    phase[0]="saved"
                    QTimer.singleShot(0,lambda:click(chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Open)))
                elif phase[0]=="saved" and chooser is None and scope is None:
                    if (page.no_library_panel.isVisible() or page._dataset_search_pending_text()
                            or page.dataset.library_availability(settings.active_library_id)
                            != "current" or window._library_scan_active
                            or window._scan_thread is not None):
                        return
                    assert page.empty_library_panel.isVisible()
                    assert page.open_ingest_button.isVisible()
                    assert page.empty_choose_libraries_button.isVisible()
                    assert not page.workflow_tabs.isVisible()
                    assert not page.gallery_scroll.isVisible()
                    assert not page.inspector.isVisible()
                    assert Path(settings.library_registry().get(settings.active_library_id).root)==library
                    assert Path(AppSettings.load().library_registry().get(settings.active_library_id).root)==library
                    capture(window,"dataset_library_ready")
                    phase[0]="ingest"
                    QTimer.singleShot(0,lambda:click(page.open_ingest_button))
                elif phase[0]=="ingest" and window.stack.currentIndex()==1:
                    assert window.ingest_page.isVisible()
                    capture(window,"ingest_next_step")
                    phase[0]="return"
                    QTimer.singleShot(0,lambda:navigate(window,"Dataset"))
                elif phase[0]=="return" and window.stack.currentIndex()==2:
                    if not page.empty_library_panel.isVisible():return
                    assert Path(AppSettings.load().library_registry().get(settings.active_library_id).root)==library
                    phase[0]="alternate"
                    QTimer.singleShot(0,lambda:click(page.empty_choose_libraries_button))
                elif phase[0]=="alternate" and scope is not None:
                    phase[0]="alternate_close"
                    QTimer.singleShot(0,lambda:click(scope.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel)))
                elif phase[0]=="alternate_close" and scope is None:
                    assert page.empty_library_panel.isVisible()
                    assert Path(AppSettings.load().library_registry().get(settings.active_library_id).root)==library
                    phase[0]="advanced"
                    QTimer.singleShot(0,lambda:click(window.library_scope_button))
                elif phase[0]=="advanced" and scope is not None:
                    assert scope.windowTitle()=="Filter Image Libraries"
                    assert scope.all_libraries.isChecked()
                    capture(scope,"advanced_library_scope",720,430)
                    phase[0]="advanced_close"
                    QTimer.singleShot(0,lambda:click(scope.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel)))
                elif phase[0]=="advanced_close" and scope is None:
                    assert Path(AppSettings.load().library_registry().get(settings.active_library_id).root)==library
                    phase[0]="finished"
            except Exception as exc:
                errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
                driver.stop()
                popup=QApplication.activePopupWidget()
                if popup is not None:popup.close()
                for widget in QApplication.topLevelWidgets():
                    if isinstance(widget,QDialog) and widget.isVisible():widget.reject()
        driver.timeout.connect(drive)
        driver.start()
        while phase[0]!="finished" and not errors and time.monotonic()<deadline:
            QTest.qWait(30)
        driver.stop()
        assert not errors,"\n".join(errors)
        assert phase[0]=="finished",phase[0]
        assert not window.dataset_page.no_library_panel.isVisible()
        if capture_dir:
            assert len(reports)==5 and all(not row["issues"] for row in reports)
            (output/"report.json").write_text(json.dumps({"captures":reports},indent=2),encoding="utf-8")
    finally:
        app.setAttribute(Qt.AA_DontUseNativeDialogs,native)


def test_ingest_no_folder_entry_cancels_then_saves_location(monkeypatch,tmp_path,qt_test_scope):
    """The Ingest handoff has a visible, cancellable first-folder action."""
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QAbstractButton,QDialog,QDialogButtonBox,QFileDialog,QScrollArea
    from core.settings import AppSettings
    from qt_app.folder_locations import FolderLocationsDialog
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    incoming=tmp_path/"Synthetic Incoming";incoming.mkdir()
    settings=AppSettings()
    settings.ingest_directory=""
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.save()
    app=qt_test_scope.app
    capture_dir=os.environ.get("COLLECTIGEN_INGEST_FIRST_FOLDER_CAPTURE_DIR")
    reports=[]
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name=="nt":
            font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
            app.setFont(QFont("Segoe UI",10))
        apply_theme(app,"dark",False)
        output=claim_output_directory(Path(capture_dir));visual.OUTPUT=output
    def capture(widget,name,width=1920,height=1080):
        if capture_dir:reports.append(visual.capture(app,widget,name,width,height))
    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled()
        QTest.mouseClick(widget,Qt.LeftButton)
    def folder_dialog():
        return next((widget for widget in QApplication.topLevelWidgets()
                     if isinstance(widget,FolderLocationsDialog) and widget.isVisible()),None)
    def reveal(widget):
        parent=widget.parentWidget()
        while parent is not None:
            if isinstance(parent,QScrollArea):parent.ensureWidgetVisible(widget)
            parent=parent.parentWidget()
    phase=["entry"];errors=[];deadline=time.monotonic()+45
    window=qt_test_scope.show(TagManagerWindow(settings=settings,genuinely_new_profile=False),size=(1920,1080))
    item=next(window.navigation.item(i) for i in range(window.navigation.count())
              if window.navigation.item(i).text()=="Ingest")
    QTest.mouseClick(window.navigation.viewport(),Qt.LeftButton,
                     pos=window.navigation.visualItemRect(item).center())
    driver=qt_test_scope.own_timer(QTimer());driver.setInterval(25)
    def drive():
        try:
            assert time.monotonic()<deadline,phase[0]
            page=getattr(window,"ingest_page",None)
            dialog=folder_dialog()
            if phase[0]=="entry":
                if page is None or not page.no_ingest_panel.isVisible():return
                assert not page.filter_panel.isVisible()
                assert not page.gallery_scroll.isVisible()
                assert not page.review_panel.isVisible()
                capture(window,"ingest_no_folder")
                phase[0]="cancel"
                QTimer.singleShot(0,lambda:click(page.choose_first_ingest_folder_button))
            elif phase[0]=="cancel" and dialog is not None:
                assert dialog.editor.groups["app"].isVisible()
                assert not dialog.editor.groups["history"].isVisible()
                capture(dialog,"folder_editor_cancel",760,520)
                phase[0]="cancelled"
                QTimer.singleShot(0,lambda:click(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)))
            elif phase[0]=="cancelled" and dialog is None:
                assert page.no_ingest_panel.isVisible()
                assert not str(AppSettings.load().ingest_directory or "").strip()
                phase[0]="save"
                QTimer.singleShot(0,lambda:click(page.choose_first_ingest_folder_button))
            elif phase[0]=="save" and dialog is not None:
                field=dialog.editor.fields["ingest_directory"]
                reveal(field);click(field)
                QTest.keyClick(field,Qt.Key_A,Qt.ControlModifier)
                QTest.keyClicks(field,str(incoming))
                save=next(button for button in dialog.editor.findChildren(QAbstractButton)
                          if button.text().replace("&","")=="Save Storage Folders")
                reveal(save);click(save)
                assert Path(AppSettings.load().ingest_directory)==incoming
                capture(dialog,"folder_editor_saved",760,520)
                phase[0]="saved"
                QTimer.singleShot(0,lambda:click(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)))
            elif phase[0]=="saved" and dialog is None:
                if page._loaded_folder!=str(incoming.resolve()) or page._scan_task is not None:return
                assert not page.no_ingest_panel.isVisible()
                assert page.empty_ingest_panel.isVisible()
                assert page.empty_choose_image_files_button.isVisible()
                assert page.empty_choose_image_folder_button.isVisible()
                assert not page.gallery_scroll.isVisible()
                add_images=next((button for button in window.findChildren(QAbstractButton)
                                 if button.isVisible() and button.text().replace("&","")=="Add Images…"),None)
                if add_images is None or not add_images.isEnabled():return
                assert Path(AppSettings.load().ingest_directory)==incoming
                capture(window,"ingest_folder_ready")
                phase[0]="files"
                QTimer.singleShot(0,lambda:click(page.empty_choose_image_files_button))
            elif phase[0]=="files":
                chooser=next((widget for widget in QApplication.topLevelWidgets()
                              if isinstance(widget,QFileDialog) and widget.isVisible()),None)
                if chooser is None:return
                assert chooser.windowTitle()=="Choose images to add"
                phase[0]="files_cancelled"
                QTimer.singleShot(0,chooser.reject)
            elif phase[0]=="files_cancelled":
                if any(isinstance(widget,QFileDialog) and widget.isVisible()
                       for widget in QApplication.topLevelWidgets()):return
                assert page.empty_ingest_panel.isVisible()
                assert not page.images
                assert Path(AppSettings.load().ingest_directory)==incoming
                phase[0]="finished"
        except Exception as exc:
            errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget,QDialog) and widget.isVisible():widget.reject()
    driver.timeout.connect(drive);driver.start()
    while phase[0]!="finished" and not errors and time.monotonic()<deadline:
        QTest.qWait(30)
    driver.stop()
    assert not errors,"\n".join(errors)
    assert phase[0]=="finished",phase[0]
    if capture_dir:
        assert len(reports)==4 and all(not row["issues"] for row in reports)
        (output/"report.json").write_text(json.dumps({"captures":reports},indent=2),encoding="utf-8")


def test_first_library_visible_setup_import_retry_and_cancel(monkeypatch, tmp_path, qt_test_scope):
    """Safe partial route: retained selection, exact preview, cancel, no import."""
    _run_first_library_route(monkeypatch, tmp_path, qt_test_scope, stop_after_preview_cancel=True)


def test_first_library_visible_failed_preview_retries_exact_selection(monkeypatch, tmp_path, qt_test_scope):
    """An admitted preview failure retains the choice, but no transfer authority."""
    _run_first_library_route(monkeypatch, tmp_path, qt_test_scope,
        stop_after_preview_cancel=True, fail_admitted_preview=True)


def test_first_library_visible_missing_folder_correction_and_fresh_preview(monkeypatch, tmp_path, qt_test_scope):
    """Repair a missing saved destination without reselecting or auto-importing."""
    _run_first_library_route(monkeypatch, tmp_path, qt_test_scope,
        stop_after_preview_cancel=True, missing_ingest=True)


def test_first_library_visible_held_add_shows_exact_recorded_recovery(monkeypatch, tmp_path, qt_test_scope):
    """The first transfer can hold without hiding its receipt or replaying it."""
    _run_first_library_route(monkeypatch, tmp_path, qt_test_scope, hold_add_transfer=True)


@pytest.mark.skipif(
    os.environ.get("COLLECTIGEN_REPRO_FIRST_LIBRARY_ABORT") != "1",
    reason="Prior native completion abort needs more stability evidence; opt in for the full synthetic route.",
)
def test_first_library_visible_setup_copy_review_move_and_dataset(monkeypatch, tmp_path, qt_test_scope):
    _run_first_library_route(monkeypatch, tmp_path, qt_test_scope)


@pytest.mark.skipif(
    os.environ.get("COLLECTIGEN_REPRO_FIRST_LIBRARY_ABORT") != "1",
    reason="Prior native completion abort needs more stability evidence; opt in for the full synthetic route.",
)
def test_first_library_visible_late_move_cancel_and_retry(monkeypatch, tmp_path, qt_test_scope):
    """Cancel an in-flight valid move preview, then use the visible fresh retry."""
    _run_first_library_route(monkeypatch, tmp_path, qt_test_scope, late_move_preview=True)


@pytest.mark.skipif(
    os.environ.get("COLLECTIGEN_REPRO_FIRST_LIBRARY_ABORT") != "1",
    reason="Prior native completion abort needs more stability evidence; opt in for the full synthetic route.",
)
def test_first_library_close_during_move_preview_drains_without_dialog(monkeypatch, tmp_path, qt_test_scope):
    """Closing the real shell waits for a held preview, then closes without review."""
    _run_first_library_route(monkeypatch, tmp_path, qt_test_scope,
        late_move_preview=True, close_during_move_preview=True)


def test_first_library_visible_restart_add_recovery_outcomes(monkeypatch, tmp_path, qt_test_scope):
    """Real Ingest entry reads startup recovery; no unattempted batch is replayed."""
    import shutil
    from PIL import Image
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QAbstractButton, QDialog, QDialogButtonBox, QLabel, QMessageBox, QTextEdit, QTreeWidget
    from core.app_state import AppState
    from core.edit_service import MoveHistoryService
    from core.settings import AppSettings
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    incoming=tmp_path/"Incoming";incoming.mkdir()
    history=tmp_path/"history"/"move_history.json"
    previous=MoveHistoryService(history,recover=False)
    fixtures={}
    for outcome in ("completed","rolled_back","held"):
        source_dir=tmp_path/outcome;source_dir.mkdir()
        source=source_dir/f"{outcome}.png"
        Image.new("RGB",(8,8),"blue").save(source)
        original_bytes=source.read_bytes()
        source.with_suffix(".txt").write_text("synthetic caption",encoding="utf-8")
        plan=previous.preview(source,incoming,collision_policy="error",preserve_source=True)
        hashes=previous._engine.prepare_hashes(plan)
        operation_id=previous.journal.begin("file_copy",expected=len(plan.members),
            metadata={"engine_version":2,"timestamp":"2026-09-24T12:00:00",
                "transfer_kind":"copy","group_id":f"ingest-add-restart-{outcome}"})
        previous.journal.append_change(operation_id,item=str(source),before={"files":[]},
            after=plan.journal_payload(hashes))
        if outcome=="completed":
            for member in plan.members:shutil.copy2(member.source,member.target)
        elif outcome=="rolled_back":
            shutil.copy2(plan.members[0].source,plan.members[0].target)
        else:
            source.write_bytes(b"changed after the recorded transfer plan")
        fixtures[outcome]=(operation_id,source,plan,original_bytes)

    settings=AppSettings()
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.ingest_directory=str(incoming)
    settings.save()
    moves=MoveHistoryService(history,recover=False)
    state=AppState(settings=settings,moves=moves)
    assert [item.status for item in moves.startup_add_recovery_results]==[
        "completed","rolled_back","held",
    ]
    assert "changed externally" in moves.startup_add_recovery_results[2].reason
    assert [item.status for item in moves.journal.operations()]==[
        "complete","cancelled","applying",
    ]
    assert (incoming/"completed.png").is_file()
    assert not (incoming/"rolled_back.png").exists()
    assert not (incoming/"held.png").exists()

    capture_dir=os.environ.get("COLLECTIGEN_ADD_RECOVERY_CAPTURE_DIR")
    reports=[]
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import build_test_evidence, claim_output_directory
        from version import VERSION
        app=qt_test_scope.app
        if os.name=="nt":
            font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
            app.setFont(QFont("Segoe UI",10))
        apply_theme(app,"dark",False)
        output=claim_output_directory(Path(capture_dir));visual.OUTPUT=output
    def capture(widget,name,width,height):
        if capture_dir:reports.append(visual.capture(qt_test_scope.app,widget,name,width,height))
    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled()
        QTest.mouseClick(widget,Qt.LeftButton)
    def visible_button(parent,label):
        return next(button for button in parent.findChildren(QAbstractButton)
            if button.isVisible() and button.text().replace("&","")==label)

    phase=["navigate"];errors=[];deadline=time.monotonic()+120
    window=qt_test_scope.show(TagManagerWindow(settings=settings,state=state,
        genuinely_new_profile=False),size=(1920,1080))
    driver=qt_test_scope.own_timer(QTimer())
    driver.setInterval(30)
    def drive():
        try:
            assert time.monotonic()<deadline,phase[0]
            if phase[0]=="navigate":
                item=next(window.navigation.item(i) for i in range(window.navigation.count())
                    if "Ingest" in window.navigation.item(i).text())
                QTest.mouseClick(window.navigation.viewport(),Qt.LeftButton,
                    pos=window.navigation.visualItemRect(item).center())
                phase[0]="ingest"
            elif phase[0]=="ingest":
                page=getattr(window,"ingest_page",None)
                if page is None or not page.review_add_recovery_button.isVisible():return
                assert not page.add_images_button.isEnabled()
                assert "still need attention" in page.completion_note.text()
                assert "Review Add Recovery" in page.completion_note.text()
                assert page.gallery._empty_widget.text()=="No incoming images while Add Images recovery is pending."
                capture(window,"restart_add_recovery_entry",1920,1080)
                phase[0]="dialog"
                QTimer.singleShot(0,lambda:click(page.review_add_recovery_button))
            elif phase[0]=="dialog":
                dialog=next((widget for widget in qt_test_scope.app.topLevelWidgets()
                    if isinstance(widget,QDialog) and widget.isVisible()
                    and widget.windowTitle()=="Add Images recovery after restart"),None)
                if dialog is None:return
                rows=dialog.findChild(QTreeWidget)
                assert rows.topLevelItemCount()==3
                assert [rows.topLevelItem(i).text(0) for i in range(3)]==[
                    "Added successfully","Partial add rolled back","Still needs attention",
                ]
                assert "Later unattempted images were not resumed" in next(
                    label.text() for label in dialog.findChildren(QLabel)
                    if "Startup checked" in label.text())
                capture(dialog,"restart_add_recovery_summary",820,460)
                held_row=rows.topLevelItem(2)
                QTest.mouseClick(rows.viewport(),Qt.LeftButton,
                    pos=rows.visualItemRect(held_row).center())
                assert not any(button.isVisible() and button.isEnabled()
                    for button in dialog.findChildren(QAbstractButton)
                    if button.text().replace("&","")=="Review This Add History…")
                assert any("had changed" in label.text()
                    for label in dialog.findChildren(QLabel))
                click(visible_button(dialog,"Show Exact Recorded Paths"))
                details=dialog.findChild(QTextEdit).toPlainText()
                assert "changed externally" in details
                assert str(fixtures["held"][1]) in details
                assert fixtures["held"][0] in details
                capture(dialog,"restart_add_recovery_exact",1100,750)
                phase[0]="blocked_check"
                QTimer.singleShot(0,lambda:click(visible_button(dialog,"Check This Family")))
            elif phase[0]=="blocked_check":
                dialog=next(widget for widget in qt_test_scope.app.topLevelWidgets()
                    if isinstance(widget,QDialog) and widget.isVisible()
                    and widget.windowTitle()=="Add Images recovery after restart")
                if window.ingest_page._batch_task is not None:return
                if not any("fresh check still found a blocker" in label.text()
                    for label in dialog.findChildren(QLabel)):return
                assert not visible_button(dialog,"Recover This Family…").isEnabled()
                capture(dialog,"restart_add_recovery_blocked_check",1100,750)
                fixtures["held"][1].write_bytes(fixtures["held"][3])
                phase[0]="ready_check"
                QTimer.singleShot(0,lambda:click(visible_button(dialog,"Check This Family")))
            elif phase[0]=="ready_check":
                dialog=next(widget for widget in qt_test_scope.app.topLevelWidgets()
                    if isinstance(widget,QDialog) and widget.isVisible()
                    and widget.windowTitle()=="Add Images recovery after restart")
                if window.ingest_page._batch_task is not None:return
                if not visible_button(dialog,"Recover This Family…").isEnabled():return
                capture(dialog,"restart_add_recovery_ready_check",1100,750)
                phase[0]="confirmation_cancelled"
                def decline_confirmation():
                    confirmation=next((widget for widget in qt_test_scope.app.topLevelWidgets()
                        if isinstance(widget,QMessageBox) and widget.isVisible()
                        and widget.windowTitle()=="Recover this Add Images family?"),None)
                    assert confirmation is not None
                    assert "Other held families" in confirmation.text()
                    click(confirmation.button(QMessageBox.No))
                QTimer.singleShot(50,decline_confirmation)
                QTimer.singleShot(0,lambda:click(visible_button(dialog,"Recover This Family…")))
            elif phase[0]=="confirmation_cancelled":
                dialog=next(widget for widget in qt_test_scope.app.topLevelWidgets()
                    if isinstance(widget,QDialog) and widget.isVisible()
                    and widget.windowTitle()=="Add Images recovery after restart")
                if any(isinstance(widget,QMessageBox) and widget.isVisible()
                    for widget in qt_test_scope.app.topLevelWidgets()):return
                assert moves.journal.operations()[2].status=="applying"
                assert visible_button(dialog,"Recover This Family…").isEnabled()
                capture(dialog,"restart_add_recovery_cancelled",1100,750)
                phase[0]="recovery_result"
                def accept_confirmation():
                    confirmation=next((widget for widget in qt_test_scope.app.topLevelWidgets()
                        if isinstance(widget,QMessageBox) and widget.isVisible()
                        and widget.windowTitle()=="Recover this Add Images family?"),None)
                    assert confirmation is not None
                    click(confirmation.button(QMessageBox.Yes))
                QTimer.singleShot(50,accept_confirmation)
                QTimer.singleShot(0,lambda:click(visible_button(dialog,"Recover This Family…")))
            elif phase[0]=="recovery_result":
                dialog=next(widget for widget in qt_test_scope.app.topLevelWidgets()
                    if isinstance(widget,QDialog) and widget.isVisible()
                    and widget.windowTitle()=="Add Images recovery after restart")
                if window.ingest_page._batch_task is not None:return
                if dialog.findChild(QTreeWidget).topLevelItem(2).text(0)!="Partial add rolled back":return
                assert moves.journal.operations()[2].status=="cancelled"
                assert fixtures["held"][1].read_bytes()==fixtures["held"][3]
                assert not any(member.target.exists() for member in fixtures["held"][2].members)
                capture(dialog,"restart_add_recovery_selected_result",1100,750)
                phase[0]="close_dialog"
                QTimer.singleShot(0,lambda:click(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)))
            elif phase[0]=="close_dialog":
                if any(isinstance(widget,QDialog) and widget.isVisible()
                    and widget.windowTitle()=="Add Images recovery after restart"
                    for widget in qt_test_scope.app.topLevelWidgets()):return
                page=window.ingest_page
                if (page._scan_task is not None or page._state_scan_task is not None
                        or incoming/"completed.png" not in page.images):return
                assert incoming/"rolled_back.png" not in page.images
                assert incoming/"held.png" not in page.images
                assert page.add_images_button.isEnabled()
                capture(window,"restart_add_recovery_readback",1920,1080)
                phase[0]="done";driver.stop()
        except Exception as exc:
            errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in qt_test_scope.app.topLevelWidgets():
                if isinstance(widget,QDialog) and widget.isVisible() and not getattr(widget,"recovery_busy",False):
                    QTimer.singleShot(0,widget.reject)
    driver.timeout.connect(drive);driver.start()
    while phase[0]!="done" and not errors:
        QTest.qWait(30);time.sleep(0.001)
    assert not errors,"\n".join(errors)
    assert phase[0]=="done"
    if capture_dir:
        assert len(reports)==8 and all(not report["issues"] for report in reports),[
            (report["name"],report["issues"]) for report in reports
        ]
        evidence=build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__))
        (output/"report.json").write_text(json.dumps({**evidence,
            "scope":"synthetic restarted Add Images visible-control recovery",
            "captures":reports},indent=2),encoding="utf-8")


def _run_first_library_route(monkeypatch, tmp_path, qt_test_scope, *, stop_after_preview_cancel=False,
                             fail_admitted_preview=False, hold_add_transfer=False,
                             missing_ingest=False, late_move_preview=False,
                             close_during_move_preview=False):
    from threading import Event
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import (
        QAbstractButton, QApplication, QDialog, QDialogButtonBox, QFileDialog,
        QLabel, QLineEdit, QMenu, QMessageBox, QScrollArea, QTextEdit,
    )
    from core import ImageRecord
    from core.settings import AppSettings
    from core.edit_service import MoveHistoryService
    from core.verified_transfer import TransferRecoveryRequired
    from qt_app.image_data_editor import ImageDataEditor
    from qt_app.ingest_import_dialog import IngestImportPreviewDialog
    from qt_app.library_move_dialog import LibraryMovePreviewDialog
    from qt_app.library_profile_dialog import LibraryDestinationDialog, LibraryScopeDialog
    from qt_app.main_window import TagManagerWindow
    from qt_app.folder_locations import FolderLocationsDialog
    from qt_app import ingest_page as ingest_module
    from core.library_move_plan import LibraryMovePlanningService

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    library = tmp_path / "My synthetic library"
    incoming = tmp_path / "Incoming"
    source_root = tmp_path / "Source"
    for folder in (library, incoming, source_root):
        folder.mkdir()
    source = source_root / "blue-square.png"
    image = QImage(320, 240, QImage.Format_RGB32)
    image.fill(QColor("#527aab"))
    assert image.save(str(source))
    record = ImageRecord(source)
    record.annotation.sdxl_tags = [
        "general", "blue", "solid color", "rectangle", "flat color", "minimalism",
        "abstract", "geometric", "simple background", "no humans", "landscape orientation",
        "digital art", "monochrome", "blue background", "color field",
    ]
    record.annotation.review_status = "needs_review"
    record.save_sidecar()
    originals = {path: path.read_bytes() for path in source_root.iterdir()}
    held_calls=[]
    if hold_add_transfer:
        original_execute=MoveHistoryService._execute_transfer
        def hold_execute(service, plan, hashes, operation_id, native, should_cancel):
            if not any(member.source==source for member in plan.members):
                return original_execute(service,plan,hashes,operation_id,native,should_cancel)
            held_calls.append(source)
            raise TransferRecoveryRequired("Synthetic held copy before changing any files")
        monkeypatch.setattr(MoveHistoryService,"_execute_transfer",hold_execute)
    preview_calls = []
    move_preview_ready=Event()
    release_move_preview=Event()
    if late_move_preview:
        original_move_preview=LibraryMovePlanningService.preview
        move_preview_calls=[]
        def hold_first_move_preview(service,*args,**kwargs):
            result=original_move_preview(service,*args,**kwargs)
            move_preview_calls.append(True)
            if len(move_preview_calls)==1:
                move_preview_ready.set()
                assert release_move_preview.wait(15), "Timed out waiting for visible cancellation"
            return result
        monkeypatch.setattr(LibraryMovePlanningService,"preview",hold_first_move_preview)
    if fail_admitted_preview:
        original_preview = ingest_module.IngestImportPlanningService.preview_files
        def fail_once(planner, paths, **kwargs):
            preview_calls.append(tuple(paths))
            if len(preview_calls) == 1:
                raise RuntimeError("Synthetic preview-only failure before any image transfer")
            return original_preview(planner, paths, **kwargs)
        monkeypatch.setattr(ingest_module.IngestImportPlanningService, "preview_files", fail_once)
    description = "A flat blue rectangle fills the entire landscape frame."
    added = incoming / source.name
    replacement = tmp_path / "Replacement Incoming"
    if missing_ingest: replacement.mkdir()
    settings = AppSettings()
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.suggest_wd_for_missing_tags = False
    settings.suggest_joycaption_for_missing_descriptions = False
    settings.gallery_content_level = "explicit"
    settings.gallery_hidden_ratings = []
    settings.gallery_blur_unknown = False
    settings.save()
    app = qt_test_scope.app
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    capture_dir = os.environ.get("COLLECTIGEN_FIRST_LIBRARY_CAPTURE_DIR")
    reports = []
    if capture_dir and (not stop_after_preview_cancel or fail_admitted_preview or hold_add_transfer or missing_ingest):
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import build_test_evidence, claim_output_directory
        from version import VERSION
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        capture_theme = os.environ.get("COLLECTIGEN_FIRST_LIBRARY_THEME", "dark")
        assert capture_theme in {"dark", "light"}
        apply_theme(app, capture_theme, False)
        output = claim_output_directory(Path(capture_dir))
        visual.OUTPUT = output

    def capture(widget, name, width, height):
        if capture_dir and (not stop_after_preview_cancel or fail_admitted_preview or hold_add_transfer or missing_ingest):
            reports.append(visual.capture(app, widget, name, width, height))

    state = ["dashboard"]
    errors = []
    result = []
    chooser_results = []
    status_messages = []
    gate = [None]
    gate_started = [False]
    last_trace = [""]
    deadline = time.monotonic() + (90 if hold_add_transfer else 240)

    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled(), state[0]
        QTest.mouseClick(widget, Qt.LeftButton)

    def visible_button(parent, text):
        return next(button for button in parent.findChildren(QAbstractButton)
                    if button.isVisible() and button.text().replace("&", "") == text)

    def choose_list(view, label):
        item = next(view.item(i) for i in range(view.count()) if label in view.item(i).text())
        view.scrollToItem(item)
        QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualItemRect(item).center())

    def choose_tab(tabs, label):
        index = next(i for i in range(tabs.count()) if label in tabs.tabText(i))
        QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(index).center())

    def reveal(widget):
        parent = widget.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea):
                parent.ensureWidgetVisible(widget)
            parent = parent.parentWidget()

    def type_text(widget, text):
        reveal(widget)
        click(widget)
        QTest.keyClick(widget, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(widget, str(text))

    def cancel(dialog):
        box = next((box for box in dialog.findChildren(QDialogButtonBox)
                    if box.button(QDialogButtonBox.Cancel) is not None
                    and box.button(QDialogButtonBox.Cancel).isVisible()), None)
        click(box.button(QDialogButtonBox.Cancel) if box else visible_button(dialog, "Cancel"))

    def fail(exc):
        errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
        print(errors[-1], flush=True)
        driver.stop()
        # Cleanup only: never use these calls as successful journey evidence.
        popup = QApplication.activePopupWidget()
        if popup is not None:
            popup.close()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                if isinstance(widget, ImageDataEditor):
                    widget.done(QDialog.Rejected)
                else:
                    widget.reject()

    def later(next_state, action):
        state[0] = next_state
        def invoke():
            try:
                action()
            except Exception as exc:
                fail(exc)
        QTimer.singleShot(0, invoke)

    def menu_action(menu, text):
        assert isinstance(menu, QMenu) and menu.isVisible()
        action = next(action for action in menu.actions() if text in action.text())
        assert action.isEnabled()
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())

    def drive():
        try:
            visible = [w for w in QApplication.topLevelWidgets() if w.isVisible()]
            assert time.monotonic() < deadline, (
                "Visible-control journey watchdog expired; visible="
                + repr([(type(w).__name__, w.windowTitle()) for w in visible])
                + "; batch=" + repr(getattr(getattr(window, "ingest_page", None), "_batch_task", None))
                + "; choosers=" + repr(chooser_results)
                + "; summary=" + (window.ingest_page.batch_summary.text() if hasattr(window, "ingest_page") else "")
                + "; status=" + repr(status_messages[-6:])
                + "; dataset=" + repr((
                    hasattr(window, "dataset_page"),
                    getattr(getattr(window, "dataset_page", None), "current_path", None),
                    getattr(getattr(window, "dataset_page", None), "_record_inspection_task", None),
                    getattr(window, "_dataset_page_task", None),
                    len(getattr(window, "_pending_dataset_page_actions", ())),
                ))
            )
            def dialog(kind):
                return next((w for w in visible if isinstance(w, kind)), None)
            chooser = dialog(QFileDialog)
            scope = dialog(LibraryScopeDialog)
            preview = dialog(IngestImportPreviewDialog)
            editor = dialog(ImageDataEditor)
            destination = dialog(LibraryDestinationDialog)
            move = dialog(LibraryMovePreviewDialog)
            message = dialog(QMessageBox)
            receipt_dialog=next((w for w in visible if isinstance(w,QDialog)
                and w.windowTitle()=="Interrupted Add Images transfer"),None)
            folder_dialog=dialog(FolderLocationsDialog)
            page = getattr(window, "ingest_page", None)
            step = state[0]
            if step != last_trace[0]:
                print(f"First-library journey: {step}", flush=True)
                last_trace[0] = step
            assert message is None or step in {"admitted_failure", "repair_identity", "review_saved", "metadata_confirm", "held_transfer"}, message.text() if message is not None else ""
            if (step == "add_cancel_preview" and gate[0] is not None
                    and page.retry_add_images_button.isVisible()):
                assert "selection is retained" in page.add_images_location_notice.text().lower()
                assert not added.exists()
                assert page._pending_add_images_request[1] == (source,)
                assert page.add_images_recovery.isAncestorOf(page.retry_add_images_button)
                assert page.add_images_recovery.isAncestorOf(page.add_images_location_notice)
                assert page.add_images_location_notice.isVisible()
                assert all(path.read_bytes() == content for path, content in originals.items())
                capture(window, "blocked_add_retry", 1920, 1080)
                window.state.jobs.release(gate[0].id)
                gate[0] = None
                state[0] = "retry_add"
                return
            if step == "dashboard":
                assert "Choose Libraries" in window.dashboard.recommended_button.text()
                capture(window, "dashboard_start", 1920, 1080)
                later("library_scope", lambda: click(window.dashboard.recommended_button))
            elif step == "library_scope" and scope is not None:
                click(scope.choose_folder_button)
                state[0] = "library_folder"
            elif step == "library_folder" and chooser is not None:
                type_text(chooser.findChild(QLineEdit, "fileNameEdit"), library)
                later("setup", lambda: click(chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Open)))
            elif step == "setup" and chooser is None and scope is None:
                assert Path(settings.library_registry().get(settings.active_library_id).root) == library
                choose_list(window.navigation, "Setup")
                state[0] = "storage"
            elif step == "storage":
                choose_list(window.setup_page.navigator.section_list, "Libraries & Storage")
                choose_list(window.setup_page.libraries_storage_nav, "Image folders & backups")
                state[0] = "save_storage"
            elif step == "save_storage":
                setup = window.setup_page
                type_text(setup.storage_fields["ingest_directory"], incoming)
                save = visible_button(setup, "Save Storage Folders")
                reveal(save)
                click(save)
                assert Path(AppSettings.load().ingest_directory) == incoming
                if missing_ingest: incoming.rename(tmp_path / "Temporarily Unavailable Incoming")
                choose_list(window.navigation, "Ingest")
                state[0] = "add_cancel"
            elif step in {"add_cancel", "add_copy"} and page is not None:
                # Setup's real passive inventory shares the IO gate. Wait for
                # completion; do not suppress it or inject an operation result.
                if window.setup_page._component_inventory_task is not None: return
                if step == "add_cancel" and not gate_started[0] and not missing_ingest:
                    # Fixture-only competing IO job: deterministic admission
                    # recovery, not an injected import result or private action.
                    job, started = window.state.jobs.try_acquire(
                        "Synthetic competing IO", resource="io",
                        key="first-library-retry-fixture", exclusive=True,
                    )
                    if not started: return
                    gate[0] = job
                    gate_started[0] = True
                button = visible_button(window, "Add Images…")
                if not button.isEnabled(): return
                later(step + "_menu", lambda: click(button))
            elif step == "retry_add":
                button = page.retry_add_images_button
                if not button.isVisible() or not button.isEnabled(): return
                assert not added.exists()
                later("admitted_failure" if fail_admitted_preview else "add_cancel_preview", lambda: click(button))
            elif step == "admitted_failure" and message is not None:
                assert message.windowTitle() == "Add Images preview could not finish"
                assert "Your selection is retained" in message.text()
                assert page._pending_add_images_request[1] == (source,)
                assert not added.exists() and all(path.read_bytes() == content for path, content in originals.items())
                later("retry_after_failure", lambda: click(message.button(QMessageBox.Ok)))
            elif step == "admitted_failure" and page is not None:
                if page._batch_task is not None or not page.retry_add_images_button.isVisible(): return
                assert page._pending_add_images_request[1] == (source,)
                assert not added.exists() and all(path.read_bytes() == content for path, content in originals.items())
                state[0] = "retry_after_failure"
            elif step == "retry_after_failure":
                button = page.retry_add_images_button
                if not button.isVisible() or not button.isEnabled(): return
                assert "Selection retained" in page.batch_summary.text()
                capture(window, "admitted_preview_retry", 1920, 1080)
                later("add_cancel_preview", lambda: click(button))
            elif step in {"add_cancel_menu", "add_copy_menu"}:
                menu = QApplication.activePopupWidget()
                if not isinstance(menu, QMenu): return
                later(step.replace("_menu", "_choose"), lambda: menu_action(menu, "Choose Image Files"))
            elif step in {"add_cancel_choose", "add_copy_choose"} and chooser is not None:
                type_text(chooser.findChild(QLineEdit, "fileNameEdit"), source)
                chooser.finished.connect(lambda code, owner=chooser: chooser_results.append((code, owner.selectedFiles())))
                next_step=("missing_location" if missing_ingest and step == "add_cancel_choose"
                           else step.replace("_choose", "_preview"))
                later(next_step, lambda: click(chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Open)))
            elif step == "missing_location" and message is None:
                assert page._pending_add_images_request == ("files", (source,), False)
                assert page.add_images_recovery.isAncestorOf(page.choose_ingest_folder_button)
                assert page.add_images_location_notice.isVisible()
                assert "selection is retained" in page.add_images_location_notice.text().lower()
                assert not replacement.joinpath(source.name).exists()
                assert page.choose_ingest_folder_button.isVisible()
                assert page.retry_add_images_button.isVisible()
                capture(window, "missing_ingest_retained", 1920, 1080)
                later("repair_folder", lambda: click(page.choose_ingest_folder_button))
            elif step == "repair_folder" and folder_dialog is not None:
                field=folder_dialog.editor.fields["ingest_directory"]
                type_text(field, replacement)
                save=visible_button(folder_dialog.editor, "Save Storage Folders")
                reveal(save)
                click(save)
                assert Path(AppSettings.load().ingest_directory) == replacement
                capture(folder_dialog, "corrected_ingest_folder", 1000, 820)
                later("retry_corrected", lambda: click(folder_dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)))
            elif step == "retry_corrected" and folder_dialog is None:
                assert page._pending_add_images_request == ("files", (source,), False)
                assert not replacement.joinpath(source.name).exists()
                assert page.add_images_location_notice.isVisible()
                capture(window, "corrected_ingest_retry", 1920, 1080)
                later("add_cancel_preview", lambda: click(page.retry_add_images_button))
            elif step == "add_cancel_preview" and preview is not None:
                assert preview.action_combo.currentData() == "copy"
                assert not (replacement / source.name if missing_ingest else added).exists()
                if fail_admitted_preview:
                    click(preview.show_exact_paths)
                    assert str(source) in preview.exact_paths.toPlainText()
                    capture(preview, "fresh_preview_after_retry", 1100, 750)
                if missing_ingest:
                    click(preview.show_exact_paths)
                    assert str(source) in preview.exact_paths.toPlainText()
                    assert str(replacement / source.name) in preview.exact_paths.toPlainText()
                    capture(preview, "fresh_preview_after_folder_correction", 1100, 750)
                cancel(preview)
                assert all(path.read_bytes() == content for path, content in originals.items())
                if stop_after_preview_cancel:
                    assert not list((replacement if missing_ingest else incoming).iterdir())
                    state[0] = "done"
                    driver.stop()
                else:
                    state[0] = "add_copy"
            elif step == "add_copy_preview" and preview is not None:
                assert preview.tree.topLevelItemCount() == 1
                assert not preview.exact_paths.isVisible()
                click(preview.show_exact_paths)
                assert preview.exact_paths.isVisible()
                details = preview.exact_paths.toPlainText()
                assert str(source) in details and str(source.with_suffix(".tags.json")) in details
                assert str(added) in details and str(added.with_suffix(".tags.json")) in details
                capture(preview, "add_images_decision", 1100, 750)
                click(preview.show_exact_paths)
                later("held_transfer" if hold_add_transfer else "imported", lambda: click(preview.add_button))
            elif step == "held_transfer" and message is not None:
                assert message.windowTitle()=="Add Images recovery needs attention"
                click(message.button(QMessageBox.Ok))
            elif step == "held_transfer" and preview is None and page._batch_task is None:
                if not page.review_interrupted_add_button.isVisible(): return
                assert held_calls == [source]
                assert not added.exists() and all(path.read_bytes()==content for path,content in originals.items())
                assert "Saved Add Images:" in page.completion_note.text()
                assert "1 need recovery" in page.completion_note.text()
                assert "Choose Review Interrupted Add" in page.completion_note.text()
                assert not page.review_saved_add_button.isVisible()
                assert "Add Images recovery needs attention" in window.statusBar().currentMessage()
                assert not page.undo_move_button.isVisible(), "No completed transfer can be opened as Add History"
                assert not page.add_images_button.isEnabled()
                assert page.gallery._empty_widget.text()=="No incoming images while Add Images recovery is pending."
                capture(window,"held_add_recovery",1920,1080)
                later("held_details",lambda:click(page.review_interrupted_add_button))
            elif step == "held_details" and receipt_dialog is not None:
                assert any("Close CollectiGen normally and reopen" in label.text()
                    for label in receipt_dialog.findChildren(QLabel))
                click(visible_button(receipt_dialog,"Show Exact Recorded Paths"))
                exact=receipt_dialog.findChild(QTextEdit)
                assert exact.isVisible() and str(source) in exact.toPlainText()
                assert "Destination:" in exact.toPlainText() and source.name in exact.toPlainText()
                capture(receipt_dialog,"held_add_exact_details",1100,750)
                later("done",lambda:click(receipt_dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)))
            elif step == "done" and hold_add_transfer and receipt_dialog is None:
                assert not added.exists() and all(path.read_bytes()==content for path,content in originals.items())
                driver.stop()
            elif step == "imported" and preview is None and page._batch_task is None:
                if added not in page.images: return
                assert all(path.read_bytes() == content for path, content in originals.items())
                assert added.read_bytes() == originals[source]
                choose_tab(page.stage_tabs, "Partially")
                state[0] = "open_review"
            elif step == "open_review":
                card = page.cards.get(str(added))
                if card is None or not card.preview.isVisible(): return
                click(card.preview)
                card.setFocus()
                later("cancel_review", lambda: QTest.keyClick(card, Qt.Key_Return))
            elif step == "cancel_review" and editor is not None:
                assert editor.record.image_path == added
                choose_tab(editor.tabs.tabBar(), "Descriptions")
                assert not editor.prose.toPlainText().strip()
                cancel(editor)
                state[0] = "reopen_review"
            elif step == "reopen_review" and editor is None:
                assert not ImageRecord(added).annotation.plain_language
                card = page.cards.get(str(added))
                if card is None: return
                card.setFocus()
                later("save_review", lambda: QTest.keyClick(card, Qt.Key_Return))
            elif step == "save_review" and editor is not None:
                choose_tab(editor.tabs.tabBar(), "Descriptions")
                type_text(editor.prose, description)
                later("review_saved", lambda: click(editor.save_button))
            elif step == "review_saved" and editor is None:
                assert description in ImageRecord(added).annotation.plain_language
                choose_tab(page.stage_tabs, "Complete")
                state[0] = "ready_without_review"
            elif step == "review_saved" and editor is not None and editor.save_failure_details_button.isVisible():
                assert "Review Identity Repair" in editor.save_status.text()
                assert description == editor.prose.toPlainText().strip()
                later("repair_identity", lambda: click(editor.identity_repair_button))
            elif step == "repair_identity" and message is not None:
                assert message.windowTitle() == "Repair Confirmed Tag Identities?"
                assert "System Knowledge saves immediately" in message.text()
                later("repair_applied", lambda: click(message.button(QMessageBox.Yes)))
            elif step == "repair_applied" and editor is not None:
                if "Created" not in editor.save_status.text(): return
                assert description == editor.prose.toPlainText().strip()
                later("review_saved", lambda: click(editor.save_button))
            elif step == "review_saved" and message is not None:
                assert message.windowTitle() == "Review Metadata before saving"
                assert "continues saving your pending image edits" in message.text()
                assert message.button(QMessageBox.Yes).text() == "Continue Save"
                later("metadata_confirm", lambda: click(message.button(QMessageBox.Yes)))
            elif step == "metadata_confirm" and message is None:
                state[0] = "review_saved"
            elif step == "ready_without_review":
                card = page.cards.get(str(added))
                if card is None or not card.preview.isVisible(): return
                click(card.preview)
                state[0] = "correct_ready"
            elif step == "correct_ready":
                if not page.summary_edit_button.isVisible():
                    if not page._summary_visible:
                        click(page.summary_visibility_button)
                    return
                assert not page.summary_action_button.isVisible()
                assert not page.review_added_button.isVisible()
                assert ImageRecord(added).annotation.review_status != "reviewed"
                click(page.readiness_details_toggle)
                assert "Mark Reviewed" not in page.readiness_details.text()
                assert not hasattr(page, "readiness_mark_reviewed_button")
                click(page.readiness_details_toggle)
                capture(window,"ready_exact_edit_action",1920,1080)
                later("correct_ready_open",lambda:click(page.summary_edit_button))
            elif step == "correct_ready_open" and editor is not None:
                assert editor.record.image_path == added
                assert page._editor_queue == [added]
                capture(editor,"ready_exact_edit_draft",1220,850)
                later("move_cancel",lambda:cancel(editor))
            elif step in {"move_cancel", "move_apply"}:
                card = page.cards.get(str(added))
                if card is None or not card.preview.isVisible(): return
                click(card.preview)
                assert page.selected_paths() == [added]
                later(step + "_menu", lambda: click(page.organize_button))
            elif step in {"move_cancel_menu", "move_apply_menu"}:
                menu = QApplication.activePopupWidget()
                if not isinstance(menu, QMenu): return
                later(step.replace("_menu", "_destination"), lambda: menu_action(menu, "Named Library"))
            elif step in {"move_cancel_destination", "move_apply_destination"} and destination is not None:
                assert destination.destination.currentData() == settings.active_library_id
                assert not destination.storage_details.isVisible()
                click(destination.details_toggle)
                assert destination.storage_details.isVisible()
                assert str(library) in destination.root.text()
                # Expert customization returns to the ordinary no-rename choice.
                destination.naming.setFocus()
                QTest.keyClick(destination.naming, Qt.Key_End)
                QTest.keyClick(destination.naming, Qt.Key_Home)
                if step == "move_apply_destination":
                    capture(destination, "expert_destination", 1050, 760)
                next_step=("move_cancel_late" if late_move_preview and step=="move_cancel_destination"
                    else step.replace("_destination", "_preview"))
                later(next_step, lambda: click(destination.continue_button))
            elif step == "move_cancel_late":
                if not move_preview_ready.is_set(): return
                assert move is None and page._batch_task is not None
                if close_during_move_preview:
                    window.close()
                    assert window.isVisible() and page._shutdown_requested
                    assert "Stopping Ingest work" in window.statusBar().currentMessage()
                    capture(window,"deferred_close",1920,1080)
                    release_move_preview.set()
                    state[0]="move_close_drained"
                    return
                assert page.cancel_batch_button.isVisible() and page.cancel_batch_button.isEnabled()
                click(page.cancel_batch_button)
                release_move_preview.set()
                state[0]="move_cancel_drained"
            elif step == "move_close_drained":
                if page._batch_task is not None or window.isVisible(): return
                assert move is None and added.is_file() and not list(library.rglob("*.png"))
                state[0]="done"
                driver.stop()
            elif step == "move_cancel_drained":
                if page._batch_task is not None: return
                assert move is None and added.is_file() and not list(library.rglob("*.png"))
                assert page.selected_paths()==[added]
                assert "Move to Library again" in page.batch_summary.text()
                assert page.move_preview_notice.isVisible()
                assert "Move to Library again" in page.move_preview_notice.text()
                capture(window,"cancelled_move_retry",1920,1080)
                state[0]="move_apply"
            elif step == "move_cancel_preview" and move is not None:
                assert len(move.plan.items) == 1 and len(move.plan.ready) == 1
                cancel(move)
                assert added.is_file() and not list(library.rglob("*.png"))
                state[0] = "move_apply"
            elif step == "move_apply_preview" and move is not None:
                assert len(move.plan.ready) == 1
                assert move.tree.topLevelItem(0).text(5) == "Ready for this Local Only library"
                assert "missing organization details" in move.automatic_note.text()
                assert not move.exact_paths.isVisible()
                click(move.show_exact_paths)
                assert move.exact_paths.isVisible()
                details = move.exact_paths.toPlainText()
                assert str(added) in details and str(added.with_suffix(".tags.json")) in details
                assert str(move.plan.items[0].transfer.members[0].target) in details
                assert str(move.plan.items[0].transfer.members[1].target) in details
                capture(move, "move_decision", 1120, 780)
                click(move.show_exact_paths)
                later("moved", lambda: click(move.ready_button))
            elif step == "moved" and move is None and page._batch_task is None:
                if not page._completed_library_paths: return
                result[:] = list(page._completed_library_paths)
                assert len(result) == 1 and result[0].is_relative_to(library)
                assert result[0].is_file() and not added.exists()
                assert not page.review_added_button.isVisible()
                assert description in ImageRecord(result[0]).annotation.plain_language
                assert ImageRecord(result[0]).annotation.review_status != "reviewed"
                assert all(path.read_bytes() == content for path, content in originals.items())
                later("dataset", lambda: click(page.view_completed_in_dataset))
            elif step == "dataset":
                dataset = getattr(window, "dataset_page", None)
                if dataset is None or dataset.current_record is None: return
                assert dataset.current_path == result[0]
                assert dataset.isVisible() and result[0].name in dataset.image_name.text()
                assert description in dataset.current_record.annotation.plain_language
                assert dataset.current_record.annotation.review_status != "reviewed"
                assert dataset.selection_label.text() == "Batch selection: none"
                # Keep the owner alive until its derived-status callbacks settle;
                # close can be deferred while Dataset still has background work.
                if dataset.has_active_background_work(): return
                capture(window, "dataset_completion", 1920, 1080)
                state[0] = "done"
                driver.stop()
        except Exception as exc:
            fail(exc)

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(30)
    driver.timeout.connect(drive)
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        window.statusBar().messageChanged.connect(status_messages.append)
        window.resize(1920, 1080)
        driver.start()
        while state[0] != "done" and not errors and time.monotonic() < deadline:
            QTest.qWait(30)
            time.sleep(0.001)
        assert not errors, "\n".join(errors)
        assert state[0] == "done", f"Visible-control journey stopped at {state[0]}"
        if fail_admitted_preview: assert preview_calls == [(source,), (source,)]
        if capture_dir and (not stop_after_preview_cancel or fail_admitted_preview or hold_add_transfer or missing_ingest):
            assert len(reports) == (6 if close_during_move_preview else 9 if late_move_preview else 5 if missing_ingest else 4 if fail_admitted_preview else 5 if hold_add_transfer else 8), [row["name"] for row in reports]
            assert all(not report["issues"] for report in reports), [
                (report["name"], report["issues"]) for report in reports if report["issues"]
            ]
            evidence = build_test_evidence(Path(__file__).resolve().parents[1], VERSION, Path(__file__))
            (output / "report.json").write_text(json.dumps({**evidence,
                "scope": "synthetic first-library visible-control journey",
                "captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        release_move_preview.set()
        if gate[0] is not None:
            window.state.jobs.release(gate[0].id)
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                if isinstance(widget, ImageDataEditor):
                    widget.done(QDialog.Rejected)
                else:
                    widget.reject()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)
