"""Visible Add Images pause, saved review and exact continuation route."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from threading import Event

import pytest


def test_visible_saved_add_recovery_then_deliberate_remainder(monkeypatch,tmp_path,qt_test_scope):
    """Persisted fixture -> real recovery controls -> separate remainder review."""
    import shutil
    from PIL import Image
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtGui import QFont,QFontDatabase
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QAbstractButton,QDialog,QDialogButtonBox,QLabel,QMessageBox,QTreeWidget
    from core.app_state import AppState
    from core.edit_service import MoveHistoryService
    from core.ingest_add_batch import AddBatchIntentStore
    from core.ingest_import import IngestImportPlanningService
    from core.library_profiles import LibraryProfile,LibraryProfileRegistry,LibraryRole
    from core.settings import AppSettings
    from qt_app.components import DisclosureButton
    from qt_app.ingest_add_batch_dialog import SavedAddBatchDialog
    from qt_app.ingest_import_dialog import IngestImportPreviewDialog
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    incoming=tmp_path / "Synthetic Ingest";incoming.mkdir()
    library=tmp_path / "Synthetic Library";library.mkdir()
    source_dir=tmp_path / "Synthetic Sources";source_dir.mkdir()
    sources=[]
    for name,color in (("completed","blue"),("recoverable","red"),("untouched","green")):
        source=source_dir / f"{name}.png"
        Image.new("RGB",(32,32),color).save(source)
        source.with_suffix(".txt").write_text(f"synthetic {name}",encoding="utf-8")
        sources.append(source)
    originals={path:path.read_bytes() for source in sources
               for path in (source,source.with_suffix(".txt"))}
    previous=MoveHistoryService(tmp_path / "history" / "moves.json",recover=False)
    plan=IngestImportPlanningService(incoming,transfers=previous).preview_exact_selection(
        sources,source_root=None,preserves_subfolders=False)
    assert len(plan.ready("copy"))==3
    transfers=[item.copy_plan for item in plan.items]
    store=AddBatchIntentStore(previous.journal)
    group="ingest-add-synthetic-recovery-remainder"
    parent=store.begin(plan,"copy",group)
    first=store.read(parent).items[0]
    attempt=store.reserve(parent,first.item_id)
    first_record=previous.copy(first.source,first.destination,preview=transfers[0],
        collision_policy="error",group_id=group,batch_parent_id=parent,
        batch_item_id=first.item_id,batch_attempt_id=attempt.attempt_id,
        batch_item_fingerprint=first.fingerprint)
    second=store.read(parent).items[1]
    attempt=store.reserve(parent,second.item_id)
    hashes=previous._engine.prepare_hashes(transfers[1])
    held_id=previous.journal.begin("file_copy",expected=len(transfers[1].members),metadata={
        "engine_version":2,"timestamp":"2026-09-29T12:00:00","transfer_kind":"copy",
        "group_id":group,"image":str(second.source),"destination":str(second.destination),
        "batch_parent_id":parent,"batch_item_id":second.item_id,
        "batch_attempt_id":attempt.attempt_id,"batch_item_fingerprint":second.fingerprint,
    })
    previous.journal.append_change(held_id,item=str(second.source),before={"files":[]},
        after=transfers[1].journal_payload(hashes))
    for member in transfers[1].members:
        shutil.copy2(member.source,member.target)
    # Simulate a completed copy interrupted before its receipt, with a changed
    # source preventing startup reconciliation. This is test-owned evidence.
    sources[1].write_bytes(b"synthetic changed source")
    settings=AppSettings()
    profile=LibraryProfile.create("Synthetic Library",library,LibraryRole.CLOUD_SYNCED)
    settings.set_library_registry(LibraryProfileRegistry([profile]),active_library_id=profile.stable_id)
    settings.library_scope_ids=[profile.stable_id]
    settings.restore_last_dataset=False
    settings.ingest_directory=str(incoming)
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.gallery_content_level="explicit"
    settings.gallery_hidden_ratings=[]
    settings.gallery_blur_unknown=False
    settings.save()
    moves=MoveHistoryService(previous.history_path,recover=False)
    state=AppState(settings=settings,moves=moves)
    assert [(result.operation_id,result.status) for result in moves.startup_add_recovery_results]==[(held_id,"held")]
    initial=AddBatchIntentStore(moves.journal).read(parent)
    assert (initial.completed,initial.remaining,initial.held)==(1,1,1)
    copied=[]
    original_copy=MoveHistoryService.copy
    def tracked_copy(service,source,destination,**kwargs):
        copied.append(Path(source))
        return original_copy(service,source,destination,**kwargs)
    monkeypatch.setattr(MoveHistoryService,"copy",tracked_copy)
    app=qt_test_scope.app
    capture_root=os.environ.get("COLLECTIGEN_SAVED_ADD_RECOVERY_CAPTURE_DIR")
    captures=[]
    if capture_root:
        import qt_visual_test as visual
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name=="nt":
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"])/"Fonts"/name))>=0
            app.setFont(QFont("Segoe UI",10))
        apply_theme(app,os.environ.get("COLLECTIGEN_SAVED_ADD_THEME","dark"),False)
        visual.OUTPUT=claim_output_directory(Path(capture_root))
    def capture(widget,name,width=1920,height=1080):
        if capture_root:
            import qt_visual_test as visual
            running=driver.isActive()
            driver.stop()
            try:
                captures.append(visual.capture(app,widget,name,width,height))
            finally:
                if running:driver.start()
    def shown(kind,title=None):
        return next((widget for widget in app.topLevelWidgets() if isinstance(widget,kind)
            and widget.isVisible() and (title is None or widget.windowTitle()==title)),None)
    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled()
        QTest.mouseClick(widget,Qt.LeftButton)
    def button(dialog,text):
        return next(widget for widget in dialog.findChildren(QAbstractButton)
                    if widget.isVisible() and widget.text().replace("&","")==text)
    phase=["entry"];errors=[];deadline=time.monotonic()+120
    cancel_journal=[None]
    preview_cancelled=[False]
    last_phase=[None];phase_since=[time.monotonic()]
    window=qt_test_scope.show(TagManagerWindow(state=state,genuinely_new_profile=False),size=(1920,1080))
    driver=qt_test_scope.own_timer(QTimer());driver.setInterval(25)
    def later(next_phase,action):
        phase[0]=next_phase
        def invoke():
            try:action()
            except Exception as exc:fail(exc)
        QTimer.singleShot(0,invoke)
    def fail(exc):
        errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
        driver.stop()
        for widget in app.topLevelWidgets():
            if isinstance(widget,QDialog) and widget.isVisible() and not getattr(widget,"recovery_busy",False):
                QTimer.singleShot(0,widget.reject)
    def drive():
        try:
            assert time.monotonic()<deadline,phase[0]
            page=getattr(window,"ingest_page",None)
            if last_phase[0]!=phase[0]:
                last_phase[0]=phase[0];phase_since[0]=time.monotonic()
                print(f"Saved recovery journey: {phase[0]}",flush=True)
            question=shown(QMessageBox)
            if phase[0] not in {"cancel_confirm","accept_confirm"}:
                assert question is None,(question.windowTitle(),question.text()) if question else ""
            recovery=shown(QDialog,"Add Images recovery after restart")
            review=shown(SavedAddBatchDialog)
            preview=shown(IngestImportPreviewDialog)
            if phase[0]=="entry":
                item=next(window.navigation.item(i) for i in range(window.navigation.count())
                          if window.navigation.item(i).text()=="Ingest")
                QTest.mouseClick(window.navigation.viewport(),Qt.LeftButton,
                    pos=window.navigation.visualItemRect(item).center())
                phase[0]="recover_entry"
            elif phase[0]=="recover_entry" and page is not None and page.isVisible():
                assert page.review_add_recovery_button.isVisible()
                assert not page.review_saved_add_button.isVisible()
                assert not page.add_images_button.isEnabled()
                capture(window,"01_held_saved_batch_entry")
                later("blocked_check",lambda:click(page.review_add_recovery_button))
            elif phase[0]=="blocked_check" and recovery is not None:
                assert recovery.findChild(QTreeWidget).topLevelItemCount()==1
                later("blocked_result",lambda:click(button(recovery,"Check This Family")))
            elif phase[0]=="blocked_result" and recovery is not None and page._batch_task is None:
                if not any("fresh check still found a blocker" in label.text() for label in recovery.findChildren(QLabel)):return
                assert not button(recovery,"Recover This Family…").isEnabled()
                sources[1].write_bytes(originals[sources[1]])
                later("ready_check",lambda:click(button(recovery,"Check This Family")))
            elif phase[0]=="ready_check" and recovery is not None and page._batch_task is None:
                if not button(recovery,"Recover This Family…").isEnabled():return
                capture(recovery,"02_exact_family_ready",820,460)
                cancel_journal[0]=moves.journal.operations()
                later("cancel_confirm",lambda:click(button(recovery,"Recover This Family…")))
            elif phase[0]=="cancel_confirm":
                question=shown(QMessageBox,"Recover this Add Images family?")
                if question is None:return
                later("cancelled",lambda:click(question.button(QMessageBox.No)))
            elif phase[0]=="cancelled" and shown(QMessageBox) is None and recovery is not None:
                assert moves.journal.operations()==cancel_journal[0]
                assert not copied and not (incoming/sources[2].name).exists()
                later("accept_confirm",lambda:click(button(recovery,"Recover This Family…")))
            elif phase[0]=="accept_confirm":
                question=shown(QMessageBox,"Recover this Add Images family?")
                if question is None:return
                later("recovered",lambda:click(question.button(QMessageBox.Yes)))
            elif phase[0]=="recovered" and recovery is not None and page._batch_task is None:
                if recovery.findChild(QTreeWidget).topLevelItem(0).text(0)!="Added successfully":return
                current=AddBatchIntentStore(moves.journal).read(parent)
                assert (current.completed,current.remaining,current.held)==(2,1,0)
                assert current.items[0].operation_id==first_record.operation_id
                assert current.items[1].operation_id==held_id
                assert not copied and not (incoming/sources[2].name).exists()
                later("returned",lambda:click(recovery.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)))
            elif phase[0]=="returned" and recovery is None:
                if page._scan_task is not None or page._state_scan_task is not None:return
                saved=page._saved_add_state
                assert saved is not None and (saved.completed,saved.remaining,saved.held)==(2,1,0),saved
                assert "2 completed" in page.completion_note.text(),page.completion_note.text()
                assert page.review_saved_add_button.isVisible() and not page.add_images_button.isEnabled()
                capture(window,"03_recovered_saved_parent")
                later("saved_cancel",lambda:click(page.review_saved_add_button))
            elif phase[0]=="saved_cancel" and review is not None:
                assert review.review_button.isVisible()
                assert (review.state.completed,review.state.remaining,review.state.held)==(2,1,0)
                later("saved_closed",lambda:click(review.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)))
            elif phase[0]=="saved_closed" and review is None:
                assert not copied and not (incoming/sources[2].name).exists()
                later("saved_review",lambda:click(page.review_saved_add_button))
            elif phase[0]=="saved_review" and review is not None:
                disclosure=next(widget for widget in review.findChildren(DisclosureButton)
                                if "Exact Saved Files" in widget.text())
                click(disclosure)
                assert disclosure.isChecked()
                click(disclosure)
                if not preview_cancelled[0]:
                    capture(review,"04_saved_remainder_review",720,400)
                later("remaining",lambda:click(review.review_button))
            elif phase[0]=="remaining" and preview is not None:
                assert [item.source for item in preview.plan.ready("copy")]==[sources[2]]
                assert preview.action_combo.currentData()=="copy" and not preview.action_combo.isEnabled()
                click(preview.show_exact_paths)
                assert str(sources[2]) in preview.exact_paths.toPlainText()
                assert all(str(source) not in preview.exact_paths.toPlainText() for source in sources[:2])
                if not preview_cancelled[0]:
                    preview_cancelled[0]=True
                    later("remaining_cancelled",lambda:click(
                        preview.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel)))
                    return
                capture(preview,"05_exact_untouched_family",1100,750)
                assert not copied
                later("completed",lambda:click(preview.add_button))
            elif phase[0]=="remaining" and page._batch_task is None:
                assert time.monotonic()-phase_since[0]<10,(
                    "No remaining preview",window.statusBar().currentMessage(),
                    [(type(widget).__name__,widget.windowTitle()) for widget in app.topLevelWidgets() if widget.isVisible()],
                )
            elif phase[0]=="remaining_cancelled" and preview is None and page._batch_task is None:
                assert not copied and not (incoming/sources[2].name).exists()
                saved=AddBatchIntentStore(moves.journal).read(parent)
                assert (saved.completed,saved.remaining,saved.held)==(2,1,0)
                later("saved_review",lambda:click(page.review_saved_add_button))
            elif phase[0]=="completed" and page._batch_task is None and preview is None:
                if page._scan_task is not None or page._state_scan_task is not None:return
                assert page._saved_add_state is None
                assert AddBatchIntentStore(moves.journal).active()==()
                operations=moves.journal.operations()
                finished=next(operation for operation in operations if operation.id==parent)
                children=[operation for operation in operations if operation.metadata.get("batch_parent_id")==parent]
                assert finished.status=="complete" and finished.result.get("completed")==3
                assert len(children)==3 and all(operation.status=="complete" for operation in children)
                assert copied==[sources[2]]
                assert all(path.read_bytes()==original for path,original in originals.items())
                assert all((incoming/path.name).read_bytes()==original for path,original in originals.items())
                assert page.add_images_button.isEnabled() and not page.review_saved_add_button.isVisible()
                phase[0]="final_result"
            elif phase[0]=="final_result":
                if page._batch_task is not None or page._scan_task is not None or page._state_scan_task is not None:return
                assert not any(isinstance(widget,QDialog) and widget.isVisible() for widget in app.topLevelWidgets())
                capture(window,"06_all_receipts_saved")
                print("Saved recovery journey: terminal capture returned",flush=True)
                phase[0]="done";driver.stop()
        except Exception as exc:fail(exc)
    driver.timeout.connect(drive);driver.start()
    while phase[0]!="done" and not errors:
        QTest.qWait(30)
        time.sleep(.001)
    print("Saved recovery journey: outer wait returned",flush=True)
    assert not errors,"\n".join(errors)
    assert phase[0]=="done"
    if capture_root:
        from tools.test_evidence import build_test_evidence
        from version import VERSION
        assert len(captures)==6 and all(not capture["issues"] for capture in captures)
        report=build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__))
        report["scope"]="saved-add-recovery-remainder"
        report["captures"]=captures
        (Path(capture_root)/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        print("Saved recovery journey: report saved",flush=True)


def test_visible_saved_add_continues_in_fresh_process(tmp_path):
    """The saved parent must survive an actual Python process boundary."""
    case_root = tmp_path / "two-process-saved-add"
    case_root.mkdir()
    env = os.environ.copy()
    env.update({
        "TAG_MANAGER_UI_TEST": "1",
        "TAG_MANAGER_UI_TEST_USER_DATA_DIR": str(case_root / "user"),
        "TAG_MANAGER_UI_TEST_CACHE_DIR": str(case_root / "cache"),
        "COLLECTIGEN_SAVED_ADD_PROCESS_ROOT": str(case_root),
        "QT_QPA_PLATFORM": "offscreen",
    })
    env.pop("COLLECTIGEN_SAVED_ADD_CAPTURE_DIR", None)
    node = "tests/test_ingest_saved_batch_journey_ui.py::test_visible_add_pause_review_and_continue[True-False-False]"
    pids = []
    for phase in ("pause", "resume"):
        env["COLLECTIGEN_SAVED_ADD_PROCESS_PHASE"] = phase
        result = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "-s", node],
            cwd=Path(__file__).resolve().parents[1], env=env,
            capture_output=True, text=True, timeout=300,
        )
        assert result.returncode == 0, (
            f"Saved Add {phase} process failed ({result.returncode}):\n"
            f"{result.stdout[-5000:]}\n{result.stderr[-5000:]}"
        )
        marker = f"Saved Add {phase} process pid="
        pid_line = next((line for line in result.stdout.splitlines() if line.startswith(marker)), None)
        assert pid_line is not None, result.stdout[-5000:]
        pids.append(int(pid_line.removeprefix(marker)))
    assert pids[0] != pids[1]


@pytest.mark.parametrize(("restart_after_pause", "discard_after_pause", "changed_after_pause"), [
    (False, False, False), (True, False, False), (True, True, False),
    (False, False, True),
])
def test_visible_add_pause_review_and_continue(
    monkeypatch, tmp_path, qt_test_scope, restart_after_pause, discard_after_pause,
    changed_after_pause,
):
    process_phase = os.environ.get("COLLECTIGEN_SAVED_ADD_PROCESS_PHASE", "")
    process_root = os.environ.get("COLLECTIGEN_SAVED_ADD_PROCESS_ROOT", "")
    assert process_phase in {"", "pause", "resume"}
    if process_phase:
        assert restart_after_pause and not discard_after_pause and not changed_after_pause and process_root
        assert os.environ.get("TAG_MANAGER_UI_TEST") == "1"
        assert os.environ.get("TAG_MANAGER_UI_TEST_USER_DATA_DIR")
        assert os.environ.get("TAG_MANAGER_UI_TEST_CACHE_DIR")
        print(f"Saved Add {process_phase} process pid={os.getpid()}", flush=True)
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QAbstractButton, QApplication, QDialog, QDialogButtonBox, QFileDialog, QLineEdit, QMenu, QMessageBox, QPlainTextEdit

    from core.edit_service import MoveHistoryService
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from core.settings import AppSettings
    from qt_app.components import DisclosureButton
    from qt_app.ingest_add_batch_dialog import SavedAddBatchDialog
    from qt_app.ingest_import_dialog import IngestImportPreviewDialog
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    case_root = Path(process_root) if process_root else tmp_path
    identity_path = case_root / "synthetic_saved_add_identity.json"
    incoming = case_root / "Synthetic Ingest"
    source_folder = case_root / "Synthetic Source"
    library = case_root / "Synthetic Library"
    if process_phase != "resume":
        for folder in (incoming, source_folder, library):
            folder.mkdir()
    else:
        assert all(folder.is_dir() for folder in (incoming, source_folder, library))
    originals = []
    for name, color in (("first.png", "#527aab"), ("second.png", "#ab7352")):
        source = source_folder / name
        if process_phase != "resume":
            image = QImage(320, 240, QImage.Format_RGB32)
            image.fill(QColor(color))
            assert image.save(str(source))
            source.with_suffix(".txt").write_text(f"synthetic {name}", encoding="utf-8")
        else:
            assert source.is_file() and source.with_suffix(".txt").is_file()
        originals.append(source)

    if process_phase == "resume":
        settings = AppSettings.load()
        assert settings.ingest_directory == str(incoming)
    else:
        profile = LibraryProfile.create("Synthetic Library", library, LibraryRole.CLOUD_SYNCED)
        settings = AppSettings()
        settings.set_library_registry(LibraryProfileRegistry([profile]), active_library_id=profile.stable_id)
        settings.ingest_directory = str(incoming)
        settings.library_scope_ids = [profile.stable_id]
        settings.restore_last_dataset = False
        settings.check_dependencies_on_startup = False
        settings.check_updates_on_startup = False
        settings.gallery_content_level = "explicit"
        settings.gallery_hidden_ratings = []
        settings.gallery_blur_unknown = False
        settings.save()

    first_started = Event()
    release_first = Event()
    original_copy = MoveHistoryService.copy
    copied = []

    def pause_first_copy(service, source, destination, **kwargs):
        if kwargs.get("reason") == "Add Images: Copy to Ingest":
            copied.append(Path(source))
            if len(copied) == 1 and process_phase != "resume":
                first_started.set()
                assert release_first.wait(20), "The first transfer did not receive the visible pause"
        return original_copy(service, source, destination, **kwargs)

    monkeypatch.setattr(MoveHistoryService, "copy", pause_first_copy)
    app = qt_test_scope.app
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    capture_root = os.environ.get("COLLECTIGEN_SAVED_ADD_CAPTURE_DIR")
    captures = []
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
        theme = os.environ.get("COLLECTIGEN_SAVED_ADD_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(app, theme, False)
        visual.OUTPUT = claim_output_directory(Path(capture_root))

    def capture(widget, name, width, height):
        if capture_root:
            import qt_visual_test as visual
            captures.append(visual.capture(app, widget, name, width, height))

    step = ["entry"]
    last_step = [""]
    errors = []
    deadline = time.monotonic() + 240
    add_ready_since = [0.0]
    paused_since = [0.0]
    remaining_since = [0.0]
    canceled_saved_review = [False]
    changed_warning_seen = [False]
    changed_discard_canceled = [False]
    fresh_preview_canceled = [False]
    first_receipt = [""]
    saved_parent_id = [""]
    parents_before_fresh = [set()]
    window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False), size=(1920, 1080))

    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled(), step[0]
        QTest.mouseClick(widget, Qt.LeftButton)

    def shown(kind):
        return next((widget for widget in QApplication.topLevelWidgets()
                     if isinstance(widget, kind) and widget.isVisible()), None)

    def fail(exc):
        errors.append(f"{step[0]}: {type(exc).__name__}: {exc}")
        driver.stop()
        popup = QApplication.activePopupWidget()
        if popup is not None:
            popup.close()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                widget.reject()

    def menu_choice(menu, text):
        action = next(action for action in menu.actions() if text in action.text())
        assert action.isEnabled()
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())

    def later(next_step, action):
        step[0] = next_step
        def invoke():
            try:
                action()
            except Exception as exc:
                fail(exc)
        QTimer.singleShot(0, invoke)

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(25)

    def drive():
        nonlocal window
        try:
            page = getattr(window, "ingest_page", None)
            assert time.monotonic() < deadline, (
                f"Saved Add journey timed out at {step[0]}; "
                f"batch={getattr(page, '_batch_task', None)}; "
                f"visible={[(type(widget).__name__, widget.windowTitle()) for widget in QApplication.topLevelWidgets() if widget.isVisible()]}; "
                f"summary={page.batch_summary.text() if page else ''}; "
                f"status={window.statusBar().currentMessage()}"
            )
            if step[0] != last_step[0]:
                print(f"Saved Add journey: {step[0]}", flush=True)
                last_step[0] = step[0]
            warning = shown(QMessageBox)
            if step[0] not in {"discard_confirm", "remaining_preview", "changed_discard_confirm"}:
                assert warning is None, (warning.windowTitle(), warning.text()) if warning else ""
            if step[0] == "entry":
                item = next(window.navigation.item(i) for i in range(window.navigation.count())
                            if window.navigation.item(i).text() == "Ingest")
                QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                                 pos=window.navigation.visualItemRect(item).center())
                step[0] = "reopen_scan" if process_phase == "resume" else "add"
            elif step[0] == "add" and page is not None and page.isVisible():
                if page._scan_task is not None or page._batch_task is not None:
                    add_ready_since[0] = 0.0
                    return
                if not add_ready_since[0]:
                    add_ready_since[0] = time.monotonic()
                if time.monotonic() - add_ready_since[0] < 5:
                    return
                if not page.add_images_button.isEnabled():
                    return
                capture(window, "01_ingest_add_entry", 1920, 1080)
                add = next(button for button in window.findChildren(QAbstractButton)
                           if button.isVisible() and button.text().replace("&", "") == "Add Images…")
                later("menu", lambda: click(add))
            elif step[0] == "menu":
                menu = QApplication.activePopupWidget()
                if not isinstance(menu, QMenu):
                    return
                later("folder", lambda: menu_choice(menu, "Choose Folder"))
            elif step[0] == "folder":
                chooser = shown(QFileDialog)
                if chooser is None:
                    return
                field = chooser.findChild(QLineEdit, "fileNameEdit")
                assert field is not None
                field.setText(str(source_folder))
                later("preview", lambda: click(chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Open)))
            elif step[0] == "preview":
                preview = shown(IngestImportPreviewDialog)
                if preview is None:
                    return
                assert len(preview.plan.ready("copy")) == 2
                assert preview.action_combo.currentData() == "copy"
                capture(preview, "02_two_image_preview", 1100, 750)
                step[0] = "pause"
                click(preview.add_button)
            elif step[0] == "pause" and first_started.is_set():
                assert page.cancel_batch_button.text() == "Pause After Current Image"
                click(page.cancel_batch_button)
                release_first.set()
                step[0] = "paused"
            elif step[0] == "paused" and page._batch_task is None:
                if not paused_since[0]:
                    paused_since[0] = time.monotonic()
                if (time.monotonic() - paused_since[0] < 3
                        or page._scan_task is not None
                        or page.state.jobs.active()):
                    return
                state = page._saved_add_state
                assert state is not None and (state.completed, state.remaining, state.held) == (1, 1, 0)
                saved_parent_id[0] = state.operation_id
                receipt = next(item.operation_id for item in state.items if item.state == "completed")
                if first_receipt[0]:
                    assert receipt == first_receipt[0]
                first_receipt[0] = receipt
                assert copied == [originals[0]]
                assert (incoming / originals[0].name).exists()
                assert (incoming / originals[0].with_suffix(".txt").name).exists()
                assert not (incoming / originals[1].name).exists()
                assert not (incoming / originals[1].with_suffix(".txt").name).exists()
                assert not page.add_images_button.isEnabled()
                if process_phase == "pause":
                    identity_path.write_text(json.dumps({
                        "parent": state.operation_id, "first_receipt": receipt,
                    }), encoding="utf-8")
                if changed_after_pause:
                    originals[1].with_suffix(".txt").write_text(
                        "intentionally changed synthetic companion", encoding="utf-8")
                capture(window, "03_saved_paused_add", 1920, 1080)
                if process_phase == "pause":
                    later("process_close", lambda: window.close())
                elif restart_after_pause:
                    later("reopen", lambda: window.close())
                else:
                    later("saved_dialog", lambda: click(page.review_saved_add_button))
            elif step[0] == "process_close" and not window.isVisible():
                assert not page.state.jobs.active()
                step[0] = "done"
                driver.stop()
            elif step[0] == "reopen" and not window.isVisible():
                window = qt_test_scope.show(
                    TagManagerWindow(settings=settings, genuinely_new_profile=False),
                    size=(1920, 1080),
                )
                step[0] = "reopen_ingest"
            elif step[0] == "reopen_ingest":
                item = next(window.navigation.item(i) for i in range(window.navigation.count())
                            if window.navigation.item(i).text() == "Ingest")
                QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                                 pos=window.navigation.visualItemRect(item).center())
                step[0] = "reopen_scan"
            elif step[0] == "reopen_scan" and page is not None and page.isVisible():
                # The synthetic shell suppresses the normal first-visit scan.
                # Exercise its visible equivalent before judging gallery state.
                scan = next(button for button in window.findChildren(QAbstractButton)
                            if button.isVisible() and button.text().replace("&", "") == "Scan Again")
                later("reopen_saved", lambda: click(scan))
            elif step[0] == "reopen_saved" and page is not None and page.isVisible():
                if page._scan_task is not None or page._batch_task is not None:
                    return
                assert page.images == [incoming / originals[0].name]
                state = page._saved_add_state
                assert state is not None and (state.completed, state.remaining, state.held) == (1, 1, 0)
                if process_phase == "resume":
                    first_receipt[0] = next(item.operation_id for item in state.items
                                            if item.state == "completed")
                    identity = json.loads(identity_path.read_text(encoding="utf-8"))
                    assert (state.operation_id, first_receipt[0]) == (
                        identity["parent"], identity["first_receipt"])
                assert page._batch_progress_unit == "image" and page._batch_progress_scope == ""
                assert not page.add_images_button.isEnabled()
                assert page.review_saved_add_button.isVisible()
                capture(window, "03b_reopened_saved_add", 1920, 1080)
                later("saved_dialog", lambda: click(page.review_saved_add_button))
            elif step[0] == "saved_dialog":
                review = shown(SavedAddBatchDialog)
                if review is None:
                    return
                assert review.review_button.isVisible()
                if restart_after_pause and not canceled_saved_review[0]:
                    canceled_saved_review[0] = True
                    later("canceled_review", lambda: click(
                        review.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)))
                    return
                disclosure = next(widget for widget in review.findChildren(DisclosureButton)
                                  if "Exact Saved Files" in widget.text())
                click(disclosure)
                exact = review.findChildren(QPlainTextEdit)[0]
                assert exact.isVisible() and str(originals[1]) in exact.toPlainText()
                click(disclosure)
                capture(review, "04c_review_after_discard_cancel" if changed_discard_canceled[0]
                        else "04b_review_changed_selection" if changed_warning_seen[0]
                        else "04_review_saved_add", 720, 400)
                if changed_after_pause and changed_warning_seen[0]:
                    assert "fresh preview" in review.discard_button.toolTip()
                    later("changed_discard_confirm", lambda: click(review.discard_button))
                    return
                if discard_after_pause:
                    later("discard_confirm", lambda: click(review.discard_button))
                    return
                remaining_since[0] = time.monotonic()
                later("remaining_preview", lambda: click(review.review_button))
            elif step[0] == "canceled_review" and shown(SavedAddBatchDialog) is None:
                assert page._saved_add_state is not None
                assert (page._saved_add_state.completed, page._saved_add_state.remaining) == (1, 1)
                assert not page.add_images_button.isEnabled()
                later("saved_dialog", lambda: click(page.review_saved_add_button))
            elif step[0] == "discard_confirm":
                question = shown(QMessageBox)
                if question is None:
                    return
                assert "Discard only" in question.text()
                later("discard_complete", lambda: click(question.button(QMessageBox.Yes)))
            elif step[0] == "changed_discard_confirm":
                question = shown(QMessageBox)
                if question is None:
                    return
                assert "Discard only" in question.text()
                if not changed_discard_canceled[0]:
                    changed_discard_canceled[0] = True
                    later("changed_discard_canceled", lambda: click(question.button(QMessageBox.No)))
                else:
                    later("discard_complete", lambda: click(question.button(QMessageBox.Yes)))
            elif step[0] == "changed_discard_canceled" and shown(QMessageBox) is None:
                assert page._saved_add_state is not None
                assert (page._saved_add_state.completed, page._saved_add_state.remaining) == (1, 1)
                later("saved_dialog", lambda: click(page.review_saved_add_button))
            elif step[0] == "discard_complete":
                if page._saved_add_state is not None:
                    return
                assert page._saved_add_executor.store.active() == ()
                assert copied == [originals[0]]
                assert first_receipt[0] in {
                    operation.id for operation in page.state.moves.journal.operations()
                }
                assert (incoming / originals[0].name).exists()
                assert not (incoming / originals[1].name).exists()
                assert page.images == [incoming / originals[0].name]
                assert all(source.exists() for source in originals)
                assert page.add_images_button.isEnabled()
                capture(window, "05_discarded_unstarted", 1920, 1080)
                if changed_after_pause:
                    parents_before_fresh[0] = {
                        item.id for item in page.state.moves.journal.operations()
                        if item.kind == "ingest_add_batch"
                    }
                    step[0] = "fresh_add"
                else:
                    step[0] = "done"
                    driver.stop()
            elif step[0] == "fresh_add":
                if page._batch_task is not None or page._scan_task is not None or page.state.jobs.active():
                    return
                add = next((button for command,button in window.command_bar._buttons
                            if command.source is page.add_images_button and button.isVisible()),None)
                if add is None or not add.isEnabled():
                    return
                assert page._saved_add_state is None
                assert shown(QDialog) is None
                if not fresh_preview_canceled[0]:
                    capture(window,"06_fresh_add_available",1920,1080)
                later("fresh_menu",lambda: click(add))
            elif step[0] == "fresh_menu":
                menu=QApplication.activePopupWidget()
                if not isinstance(menu,QMenu):
                    return
                later("fresh_chooser",lambda: menu_choice(menu,"Choose Image Files"))
            elif step[0] == "fresh_chooser":
                chooser=shown(QFileDialog)
                if chooser is None:
                    return
                field=chooser.findChild(QLineEdit,"fileNameEdit")
                assert field is not None
                field.setText(str(originals[1]))
                later("fresh_preview",lambda: click(
                    chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Open)))
            elif step[0] == "fresh_preview":
                preview=shown(IngestImportPreviewDialog)
                if preview is None:
                    return
                ready=preview.plan.ready("copy")
                assert len(ready)==1 and ready[0].source==originals[1]
                assert originals[1].with_suffix(".txt").read_text(encoding="utf-8")==(
                    "intentionally changed synthetic companion"
                )
                assert not (incoming / originals[1].name).exists()
                capture(preview,"07_fresh_changed_preview" if not fresh_preview_canceled[0]
                        else "09_fresh_changed_preview_again",1100,750)
                if not fresh_preview_canceled[0]:
                    fresh_preview_canceled[0]=True
                    later("fresh_cancelled",lambda: click(
                        preview.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel)))
                else:
                    later("fresh_complete",lambda: click(preview.add_button))
            elif step[0] == "fresh_cancelled" and shown(IngestImportPreviewDialog) is None:
                assert page._saved_add_executor.store.active()==()
                assert not (incoming / originals[1].name).exists()
                capture(window,"08_fresh_preview_cancelled",1920,1080)
                step[0] = "fresh_add"
            elif step[0] == "fresh_complete" and page._batch_task is None:
                if page._scan_task is not None or page.state.jobs.active():
                    return
                if set(page.images)!={incoming / source.name for source in originals}:
                    return
                operations=page.state.moves.journal.operations()
                old_parent=next(item for item in operations if item.id==saved_parent_id[0])
                assert old_parent.status=="cancelled"
                assert old_parent.result.get("discarded_remaining")==1
                assert first_receipt[0] in {item.id for item in operations}
                new_parents=[item for item in operations if item.kind=="ingest_add_batch"
                             and item.id not in parents_before_fresh[0]]
                assert len(new_parents)==1 and new_parents[0].status=="complete"
                assert new_parents[0].result.get("completed")==1
                assert (incoming / originals[1].name).read_bytes()==originals[1].read_bytes()
                assert (incoming / originals[1].with_suffix(".txt").name).read_bytes()==(
                    originals[1].with_suffix(".txt").read_bytes()
                )
                assert page._saved_add_executor.store.active()==()
                assert page.add_images_button.isEnabled()
                capture(window,"10_fresh_readd_complete",1920,1080)
                step[0] = "done"
                driver.stop()
            elif step[0] == "remaining_preview":
                preview = shown(IngestImportPreviewDialog)
                if changed_after_pause and not changed_warning_seen[0]:
                    if page._batch_task is not None:
                        return
                    notice = window.statusBar().currentMessage()
                    assert "discard all unstarted families" in notice, notice
                    assert "Add Images" in notice
                    assert "never retry a held attempt" in notice
                    assert "discard all unstarted files" in page.completion_note.text()
                    footer = window.statusBar().footer
                    assert footer.notice.completeText() == (
                        "Error: Saved Add review stopped. Choose Review Saved Add."
                    )
                    assert "discard all unstarted families" in footer.details.toPlainText()
                    assert copied == [originals[0]]
                    assert not (incoming / originals[1].name).exists()
                    capture(window, "05_changed_source_refused", 1920, 1080)
                    click(footer.details_button)
                    assert footer.details.isVisible()
                    capture(window, "05b_error_details", 1920, 1080)
                    click(footer.details_button)
                    changed_warning_seen[0] = True
                    step[0] = "changed_warning_closed"
                    return
                if preview is None:
                    assert not (page._batch_task is None and time.monotonic()-remaining_since[0] > 5), (
                        "Saved review returned without a remaining preview; "
                        f"status={window.statusBar().currentMessage()}"
                    )
                    return
                assert len(preview.plan.ready("copy")) == 1
                assert not preview.action_combo.isEnabled()
                assert preview.action_combo.currentData() == "copy"
                click(preview.show_exact_paths)
                assert str(originals[1]) in preview.exact_paths.toPlainText()
                assert str(originals[0]) not in preview.exact_paths.toPlainText()
                capture(preview, "05_exact_remaining_preview", 1100, 750)
                step[0] = "complete"
                click(preview.add_button)
            elif step[0] == "changed_warning_closed" and shown(QMessageBox) is None:
                assert page._saved_add_state is not None
                assert (page._saved_add_state.completed, page._saved_add_state.remaining,
                        page._saved_add_state.held) == (1, 1, 0)
                assert not page.add_images_button.isEnabled()
                assert page.review_saved_add_button.isVisible()
                later("saved_dialog", lambda: click(page.review_saved_add_button))
            elif step[0] == "complete" and page._batch_task is None:
                assert page._saved_add_state is None
                assert page._saved_add_executor.store.active() == ()
                assert copied == ([originals[1]] if process_phase == "resume" else originals)
                assert first_receipt[0] in {
                    operation.id for operation in page.state.moves.journal.operations()
                }
                if process_phase == "resume":
                    identity = json.loads(identity_path.read_text(encoding="utf-8"))
                    operations = page.state.moves.journal.operations()
                    parent = next(item for item in operations if item.id == identity["parent"])
                    receipts = [item.id for item in operations
                                if item.metadata.get("batch_parent_id") == identity["parent"]
                                and item.status == "complete"]
                    assert parent.kind == "ingest_add_batch" and parent.status == "complete"
                    assert parent.result.get("completed") == 2
                    assert len(set(receipts)) == 2 and identity["first_receipt"] in receipts
                assert all((incoming / source.name).exists() for source in originals)
                assert all((incoming / source.name).read_bytes() == source.read_bytes()
                           for source in originals)
                assert all((incoming / source.with_suffix(".txt").name).read_bytes()
                           == source.with_suffix(".txt").read_bytes() for source in originals)
                assert all(source.exists() for source in originals)
                assert set(page.images) == {incoming / source.name for source in originals}
                assert page.add_images_button.isEnabled()
                capture(window, "06_add_complete", 1920, 1080)
                step[0] = "done"
                driver.stop()
        except Exception as exc:
            fail(exc)

    try:
        driver.timeout.connect(drive)
        driver.start()
        while step[0] != "done" and not errors:
            QTest.qWait(25)
        assert not errors, "\n".join(errors)
        assert step[0] == "done"
        if capture_root:
            assert len(captures) == (14 if changed_after_pause else 6 if discard_after_pause
                                     else 7 if restart_after_pause else 6)
            assert all(not report["issues"] for report in captures), [
                (report["name"], report["issues"]) for report in captures if report["issues"]
            ]
    finally:
        release_first.set()
        driver.stop()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)
