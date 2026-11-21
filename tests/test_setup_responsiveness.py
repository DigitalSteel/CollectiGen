from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch


def test_embedded_components_inventory_does_not_measure_sizes_while_setup_opens(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import AppSettings,DependencyService
    from qt_app.dependency_dialog import DependencyDialog

    app=QApplication.instance() or QApplication([])
    settings=AppSettings(ai_models_directory=str(tmp_path/"models"))
    with patch.object(
        DependencyService,"_directory_size",
        side_effect=AssertionError("model sizes must be lazy"),
    ), patch.object(
        DependencyService,"_distribution_size",
        side_effect=AssertionError("package sizes must be lazy"),
    ), patch.object(
        DependencyService,"_installed_distribution_size",
        side_effect=AssertionError("package sizes must be lazy"),
    ), patch.object(
        DependencyService,"removal_plan",
        side_effect=AssertionError("removal previews must be lazy"),
    ), patch(
        "core.dependencies.WDEva02Backend.device_label",
        side_effect=AssertionError("AI runtimes must not load while Setup opens"),
    ):
        panel=DependencyDialog(settings,embedded=True)
        panel.show()
        app.processEvents()
        assert panel.table.topLevelItemCount()==0
        assert "background" in panel.status.text().casefold()
        panel.refresh()
        assert panel.table.topLevelItemCount()>0
        assert panel.status.text()
        panel.close()


def test_lightweight_component_inventory_can_be_upgraded_to_measured_sizes(
    tmp_path,
):
    from core import AppSettings,DependencyService

    model_dir=Path(tmp_path)/"models"/"joycaption"
    model_dir.mkdir(parents=True)
    (model_dir/"config.json").write_bytes(b"model")
    service=DependencyService(
        AppSettings(ai_models_directory=str(Path(tmp_path)/"models")),
    )

    lightweight=service.components(include_sizes=False)
    light_joy=next(item for item in lightweight if item.name=="JoyCaption model")
    measured=service.components(include_sizes=True)
    measured_joy=next(item for item in measured if item.name=="JoyCaption model")

    assert light_joy.size_bytes==0
    assert measured_joy.size_bytes==5


def test_global_unknown_progress_separates_phase_detail_and_timing(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    window=SimpleNamespace(
        _library_scan_active=False,
        _pending_content_safety_paths=[],
        _content_safety_task=None,
        activity_label=QLabel(),
        progress=QProgressBar(),
    )

    TagManagerWindow._show_long_operation(
        window,True,"dependencies","Setting up JoyCaption",
        1,0,"Rebuilding the combined AI environment from verified local packages…",
    )
    app.processEvents()

    assert window.activity_label.text()=="Active task • Setting up JoyCaption"
    assert window.progress.format()=="1 processed • Elapsed 0s"
    assert "1 processed" in window.activity_label.toolTip()
    assert "Rebuilding the combined AI environment" in window.activity_label.toolTip()
    assert "Elapsed: 0s" in window.activity_label.accessibleDescription()
    assert "ETA unavailable" in window.progress.accessibleDescription()


def test_scan_status_bar_elides_one_summary_without_repeating_live_detail(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QMainWindow,QStatusBar
    from qt_app.components import GlobalStatusStrip
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    shell=QMainWindow(); shell.resize(1600,950)
    status=QStatusBar(shell); shell.setStatusBar(status)
    strip=GlobalStatusStrip(); status.addPermanentWidget(strip)
    scope=strip.library_scope_button; scope.setText("Libraries: All (2)")
    activity=strip.activity_label; progress=strip.progress
    cancel=strip.cancel_button
    status.showMessage("Folder organization profile saved",5000)
    phase="Saving Image Knowledge batch 5 of 94: 4_Inputs & Assets"
    window=SimpleNamespace(
        statusBar=lambda:status,_scan_worker=object(),
        _pending_content_safety_paths=[],_content_safety_task=None,
        _long_operation_events={},_long_operation_timings={},
        _displayed_long_operation_owner="",
        _long_operation_cancel_pending_owner="",_scan_phase_label=phase,
        activity_label=activity,progress=progress,scan_cancel_button=cancel,
    )
    shell.show(); app.processEvents()
    with patch("qt_app.main_window.time.monotonic",return_value=100.0):
        TagManagerWindow._show_long_operation(
            window,True,"library","Opening remembered libraries",3814,9537,
            "Saving Image Knowledge batch 5 of 94: 4_Inputs & Assets",
        )
    with patch("qt_app.main_window.time.monotonic",return_value=112.0):
        TagManagerWindow._refresh_activity_timing(window)
    app.processEvents()

    assert activity.completeText()=="Active task • Saving data"
    assert activity.text()==activity.completeText()
    assert activity.fontMetrics().horizontalAdvance(activity.text())<=activity.contentsRect().width()
    assert "3,814 of 9,537" not in activity.text()
    assert progress.format()=="40% • 3,814/9,537 • Elapsed 12s"
    assert progress.fontMetrics().horizontalAdvance(progress.format())<=progress.contentsRect().width()
    assert status.currentMessage()=="Folder organization profile saved"
    assert phase in activity.accessibleDescription()
    assert "3,814 of 9,537" in activity.accessibleDescription()
    assert "Elapsed: 12s" in activity.accessibleDescription()
    assert "Current-phase ETA: Estimating…" in activity.accessibleDescription()
    assert "since progress" not in activity.accessibleDescription()
    assert progress.accessibleDescription()==activity.accessibleDescription()
    assert activity.geometry().right()<progress.geometry().left()
    assert scope.geometry().right()<cancel.geometry().left()
    assert abs(scope.geometry().center().y()-progress.geometry().center().y())<=3
    assert strip.contentsRect().right()-cancel.geometry().right()<=8
    assert cancel.geometry().right()<=strip.contentsRect().right()
    shell.close(); app.processEvents()


def test_stable_rate_gets_labelled_phase_eta_without_resetting_total_elapsed(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    phase_one="Saving Image Knowledge: Shared Library"
    progress=QProgressBar(); progress.setFixedWidth(600)
    window=SimpleNamespace(
        _pending_content_safety_paths=[],_content_safety_task=None,
        _long_operation_events={},_long_operation_timings={},
        _displayed_long_operation_owner="",
        _long_operation_cancel_pending_owner="",_scan_phase_label=phase_one,
        activity_label=QLabel(),progress=progress,
    )
    for now,current in ((100.0,0),(102.0,10),(104.0,20),(106.0,30)):
        with patch("qt_app.main_window.time.monotonic",return_value=now):
            TagManagerWindow._show_long_operation(
                window,True,"library","Opening remembered libraries",current,100,
                f"Saved checkpoint {current}",
            )

    assert "Elapsed 6s" in progress.format()
    assert "ETA est. 14s" in progress.format()
    accessible=window.activity_label.accessibleDescription()
    assert phase_one in accessible
    assert "30 of 100" in accessible
    assert "Elapsed: 6s" in accessible
    assert "Current-phase ETA (estimate): 14s" in accessible

    phase_two="Verifying Image Knowledge: Shared Library"
    window._scan_phase_label=phase_two
    with patch("qt_app.main_window.time.monotonic",return_value=108.0):
        TagManagerWindow._show_long_operation(
            window,True,"library","Opening remembered libraries",30,100,
            "Verifying saved checkpoints",
        )
    assert "Elapsed: 8s" in window.activity_label.toolTip()
    assert "Current-phase ETA: Estimating…" in window.activity_label.toolTip()
    assert "Current-phase ETA (estimate)" not in window.activity_label.toolTip()
    assert not window._long_operation_timings["library"].rates

    with patch("qt_app.main_window.time.monotonic",return_value=112.0):
        TagManagerWindow._refresh_activity_timing(window)
    assert "Elapsed: 12s" in window.activity_label.toolTip()
    assert "since progress" not in window.activity_label.toolTip()
    progress.close(); window.activity_label.close(); app.processEvents()


def test_unstable_rate_withholds_visible_eta_instead_of_fabricating_one(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    progress=QProgressBar(); progress.setFixedWidth(600)
    window=SimpleNamespace(
        _pending_content_safety_paths=[],_content_safety_task=None,
        _long_operation_events={},_long_operation_timings={},
        _displayed_long_operation_owner="",
        _long_operation_cancel_pending_owner="",
        activity_label=QLabel(),progress=progress,
    )
    for now,current in ((100.0,0),(102.0,10),(104.0,30),(106.0,31)):
        with patch("qt_app.main_window.time.monotonic",return_value=now):
            TagManagerWindow._show_long_operation(
                window,True,"dataset","Preparing selected images",current,100,
                f"Prepared {current}",
            )

    assert "Estimating…" not in progress.format()
    assert "Elapsed 6s" in progress.format()
    assert "Current-phase ETA: Estimating…" in progress.accessibleDescription()
    assert "ETA (estimate)" not in progress.accessibleDescription()
    progress.close(); window.activity_label.close(); app.processEvents()


def test_startup_phase_publishes_the_exact_named_phase(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QProgressBar
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    state=SimpleNamespace(update_long_operation=Mock())
    status=Mock()
    window=SimpleNamespace(
        state=state,statusBar=lambda:status,
        _library_refresh_current=SimpleNamespace(name="Shared Library"),
        _update_recommended=Mock(),progress=QProgressBar(),
    )

    TagManagerWindow._scan_phase(
        window,"Reading Metadata batch 1 of 2 (12 image(s))",
    )

    expected="Reading Metadata batch 1 of 2 (12 image(s)): Shared Library"
    state.update_long_operation.assert_called_once_with("library",0,0,expected)
    status.showMessage.assert_not_called()
    TagManagerWindow._scan_progress(window,5,94,"4_Inputs & Assets")
    state.update_long_operation.assert_called_with(
        "library",5,94,"4_Inputs & Assets",
    )
    assert window.progress.format()=="%p%"
    status.showMessage.assert_not_called()
    window.progress.close(); app.processEvents()


def test_startup_elapsed_changes_without_advancing_known_progress(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    window=SimpleNamespace(
        _library_scan_active=True,_scan_worker=object(),
        _pending_content_safety_paths=[],_content_safety_task=None,
        _long_operation_events={},_long_operation_timings={},
        _displayed_long_operation_owner="",
        _long_operation_cancel_pending_owner="",
        _scan_phase_label="Reading Metadata batch 1 of 3 (24 image(s)): Shared Library",
        activity_label=QLabel(),progress=QProgressBar(),
    )
    with patch("qt_app.main_window.time.monotonic",return_value=100.0):
        TagManagerWindow._show_long_operation(
            window,True,"library","Opening remembered libraries",0,24,
            "Reading Metadata batch 1 of 3 (24 image(s))",
        )
    with patch("qt_app.main_window.time.monotonic",return_value=104.2):
        TagManagerWindow._refresh_activity_timing(window)
    first=window.progress.format()
    assert first.startswith("0% • ") and first.endswith("Elapsed 4s")
    assert "ETA" not in first
    assert "0 of 24" in window.progress.accessibleDescription()
    assert "since progress" not in window.activity_label.text()
    assert window.progress.maximum()==24 and window.progress.value()==0

    with patch("qt_app.main_window.time.monotonic",return_value=106.4):
        TagManagerWindow._refresh_activity_timing(window)
    second=window.progress.format()
    assert second.startswith("0% • ") and second.endswith("Elapsed 6s")
    assert "ETA" not in second and second!=first
    assert window.progress.maximum()==24 and window.progress.value()==0
    window.progress.close(); window.activity_label.close(); app.processEvents()


def test_unknown_shared_storage_phase_keeps_exact_label_and_total_elapsed(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    phase="Checking the library for changes: Shared Library"
    window=SimpleNamespace(
        _pending_content_safety_paths=[],_content_safety_task=None,
        _long_operation_events={},_long_operation_timings={},
        _displayed_long_operation_owner="",
        _long_operation_cancel_pending_owner="",_scan_phase_label=phase,
        activity_label=QLabel(),progress=QProgressBar(),
    )
    with patch("qt_app.main_window.time.monotonic",return_value=20.0):
        TagManagerWindow._show_long_operation(
            window,True,"library","Opening remembered libraries",0,0,phase,
        )
    with patch("qt_app.main_window.time.monotonic",return_value=25.8):
        TagManagerWindow._refresh_activity_timing(window)

    assert window.activity_label.text()=="Active task • Checking files"
    assert phase in window.activity_label.toolTip()
    assert "5s elapsed" not in window.activity_label.text()
    assert window.progress.value()==0 and window.progress.maximum()==100
    assert window.progress.format()=="Elapsed 5s"
    assert phase in window.activity_label.toolTip()
    assert "ETA unavailable until this phase reports a bounded total" in (
        window.activity_label.accessibleDescription()
    )

    safe_stop="Stopping safely after the current Metadata batch"
    window._long_operation_cancel_pending_owner="library"
    with patch("qt_app.main_window.time.monotonic",return_value=26.0):
        TagManagerWindow._show_long_operation(
            window,True,"library","Opening remembered libraries",0,0,safe_stop,
        )
    with patch("qt_app.main_window.time.monotonic",return_value=31.8):
        TagManagerWindow._refresh_activity_timing(window)
    assert window.progress.format()=="Stopping • Elapsed 11s"
    assert safe_stop in window.activity_label.toolTip()
    assert "since progress" not in window.activity_label.toolTip()
    window.progress.close(); window.activity_label.close(); app.processEvents()


def test_metadata_wait_cancel_and_close_name_the_safe_batch_boundary(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar,QPushButton
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    phase="Reading Metadata batch 2 of 4 (64 image(s)): Shared Library"
    def make_window():
        state=SimpleNamespace(
            request_long_operation_cancel=Mock(),update_long_operation=Mock(),
        )
        worker=SimpleNamespace(cancel=Mock())
        thread=SimpleNamespace(
            isRunning=Mock(return_value=True),wait=Mock(return_value=True),
            deleteLater=Mock(),finished=SimpleNamespace(connect=Mock()),
        )
        status=Mock()
        return SimpleNamespace(
            state=state,statusBar=lambda:status,close=Mock(),
            _scan_worker=worker,_scan_thread=thread,_close_after_scan=False,
            _library_refresh_queue=["pending"],
            _long_operation_events={
                "library":("Opening remembered libraries",64,256,phase),
            },
            _long_operation_timings={},
            _displayed_long_operation_owner="library",
            _long_operation_cancel_pending_owner="",_scan_phase_label=phase,
            _pending_content_safety_paths=[],_content_safety_task=None,
            activity_label=QLabel(),progress=QProgressBar(),
            scan_cancel_button=QPushButton(),
        ),status

    cancel_window,cancel_status=make_window()
    TagManagerWindow._cancel_library_scan(cancel_window)
    cancel_window._scan_worker.cancel.assert_called_once_with()
    cancel_detail=cancel_window.state.update_long_operation.call_args.args[3]
    assert "current Metadata batch" in cancel_detail
    assert "completed checkpoints will be kept" in cancel_detail
    assert "current Metadata batch" in cancel_status.showMessage.call_args.args[0]

    close_window,close_status=make_window(); event=Mock()
    TagManagerWindow.closeEvent(close_window,event)
    close_window._scan_worker.cancel.assert_called_once_with()
    close_detail=close_window.state.update_long_operation.call_args.args[3]
    assert close_detail.startswith("Closing safely after the current Metadata batch")
    assert close_window._close_after_scan
    close_window._scan_thread.finished.connect.assert_not_called()
    assert close_status.showMessage.call_args.args[0].startswith("Closing safely")
    event.ignore.assert_called_once_with()

    # QThread.finished may already have fired while its owner slot is queued.
    # Closing must still wait for that slot instead of tearing down Dataset.
    stopped_window,stopped_status=make_window();stopped_event=Mock()
    stopped_window._scan_thread.isRunning.return_value=False
    TagManagerWindow.closeEvent(stopped_window,stopped_event)
    assert stopped_window._close_after_scan
    stopped_window.state.request_long_operation_cancel.assert_not_called()
    stopped_window._scan_worker.cancel.assert_not_called()
    assert "Finishing the library refresh" in stopped_status.showMessage.call_args.args[0]
    stopped_event.ignore.assert_called_once_with()
    for pending in (close_window,stopped_window):
        TagManagerWindow._scan_thread_finished(pending)
    app.processEvents()
    for pending in (close_window,stopped_window):
        assert pending._scan_thread is None and pending._scan_worker is None
        assert pending._library_refresh_queue==[]
        pending.close.assert_called_once_with()

    from PySide6.QtTest import QTest
    delayed_window,_=make_window()
    delayed_window._close_after_scan=True
    delayed_window._scan_thread_finished=lambda:TagManagerWindow._scan_thread_finished(delayed_window)
    delayed_window._scan_thread.wait.side_effect=[False,True]
    TagManagerWindow._scan_thread_finished(delayed_window)
    assert delayed_window._scan_thread is not None
    delayed_window._scan_thread.deleteLater.assert_not_called()
    delayed_window.close.assert_not_called()
    QTest.qWait(30)
    assert delayed_window._scan_thread is None
    delayed_window.close.assert_called_once_with()

    for window in (cancel_window,close_window,stopped_window,delayed_window):
        window.progress.close(); window.activity_label.close()
        window.scan_cancel_button.close()
    app.processEvents()


def test_global_activity_restores_the_remaining_operation_and_cancel_owner(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar,QPushButton
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    state=SimpleNamespace(
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    content_task=SimpleNamespace(cancel=Mock())
    library_worker=SimpleNamespace(cancel=Mock())
    status=Mock()
    window=SimpleNamespace(
        state=state,statusBar=lambda:status,
        _library_scan_active=True,_scan_worker=library_worker,
        _pending_content_safety_paths=[],_content_safety_task=content_task,
        _long_operation_events={},_displayed_long_operation_owner="",
        _long_operation_cancel_pending_owner="",
        activity_label=QLabel(),progress=QProgressBar(),
        scan_cancel_button=QPushButton(),
    )

    TagManagerWindow._show_long_operation(
        window,True,"library","Opening remembered libraries",10,100,"Checking saved rows",
    )
    TagManagerWindow._show_long_operation(
        window,True,"content_safety","Checking content ratings for 24 image(s)",24,24,"last.png",
    )
    assert window.activity_label.text().startswith("Active task • Checking content ratings")
    assert window._displayed_long_operation_owner=="content_safety"
    assert window.progress.maximum()==24 and window.progress.value()==24
    assert window.activity_label.toolTip().startswith("Checking content ratings")
    assert "Also active: Opening remembered libraries" in window.activity_label.toolTip()
    TagManagerWindow._cancel_library_scan(window)
    content_task.cancel.assert_called_once_with()
    library_worker.cancel.assert_not_called()
    state.request_long_operation_cancel.assert_called_once_with("content_safety")

    TagManagerWindow._show_long_operation(
        window,False,"content_safety","Checking content ratings for 24 image(s)",0,0,"",
    )
    app.processEvents()
    assert window.activity_label.text().startswith("Active task • Opening remembered libraries")
    assert "10 of 100" not in window.activity_label.text()
    assert "10 of 100" in window.progress.accessibleDescription()
    assert "Elapsed" in window.progress.format()
    assert window._displayed_long_operation_owner=="library"
    assert window.progress.maximum()==100 and window.progress.value()==10
    assert "content ratings" not in window.activity_label.toolTip()
    assert window.scan_cancel_button.isVisible()

    TagManagerWindow._cancel_library_scan(window)
    library_worker.cancel.assert_called_once_with()
    state.request_long_operation_cancel.assert_called_with("library")
    assert "image-record checkpoint" in state.update_long_operation.call_args.args[3]
    assert "completed checkpoints will be kept" in status.showMessage.call_args.args[0]


def test_global_activity_restores_content_check_when_library_finishes(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar,QPushButton
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    window=SimpleNamespace(
        _library_scan_active=True,_scan_worker=object(),
        _pending_content_safety_paths=[],_content_safety_task=object(),
        _long_operation_events={},_displayed_long_operation_owner="",
        _long_operation_cancel_pending_owner="",
        activity_label=QLabel(),progress=QProgressBar(),
        scan_cancel_button=QPushButton(),
    )
    TagManagerWindow._show_long_operation(
        window,True,"content_safety","Checking content ratings",3,24,"three.png",
    )
    TagManagerWindow._show_long_operation(
        window,True,"library","Opening remembered libraries",50,100,"Checking files",
    )
    assert window._displayed_long_operation_owner=="library"

    window._library_scan_active=False
    TagManagerWindow._show_long_operation(
        window,False,"library","Opening remembered libraries",0,0,"",
    )
    app.processEvents()
    assert window.activity_label.text().startswith("Active task • Checking content ratings")
    assert "3 of 24" not in window.activity_label.text()
    assert "3 of 24" in window.progress.accessibleDescription()
    assert "Elapsed" in window.progress.format()
    assert window._displayed_long_operation_owner=="content_safety"


def test_concurrent_owner_restore_keeps_each_total_clock_and_completion_clears_it(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from types import SimpleNamespace
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    phase="Opening remembered libraries: Shared Library"
    window=SimpleNamespace(
        _pending_content_safety_paths=[],_content_safety_task=None,
        _long_operation_events={},_long_operation_timings={},
        _displayed_long_operation_owner="",
        _long_operation_cancel_pending_owner="",_scan_phase_label=phase,
        activity_label=QLabel(),progress=QProgressBar(),
    )
    with patch("qt_app.main_window.time.monotonic",return_value=100.0):
        TagManagerWindow._show_long_operation(
            window,True,"library","Opening remembered libraries",10,100,
            "Checking saved rows",
        )
    with patch("qt_app.main_window.time.monotonic",return_value=104.0):
        TagManagerWindow._show_long_operation(
            window,True,"content_safety","Checking content ratings",0,24,
            "Starting content checks",
        )
    with patch("qt_app.main_window.time.monotonic",return_value=109.0):
        TagManagerWindow._show_long_operation(
            window,True,"content_safety","Checking content ratings",24,24,
            "Content checks complete",
        )
    assert "Elapsed: 5s" in window.activity_label.toolTip()
    assert "ETA" not in window.activity_label.toolTip()

    with patch("qt_app.main_window.time.monotonic",return_value=112.0):
        TagManagerWindow._show_long_operation(
            window,False,"content_safety","Checking content ratings",0,0,"",
        )
    assert window._displayed_long_operation_owner=="library"
    assert "Elapsed: 12s" in window.activity_label.toolTip()
    assert set(window._long_operation_timings)=={"library"}

    with patch("qt_app.main_window.time.monotonic",return_value=115.0):
        TagManagerWindow._show_long_operation(
            window,False,"library","Opening remembered libraries",0,0,"",
        )
    assert not window._long_operation_timings
    assert not window.activity_label.isVisible()
    assert not window.progress.isVisible()
    window.progress.close(); window.activity_label.close(); app.processEvents()


def test_setup_inventory_worker_probes_component_pack_before_ui_delivery(monkeypatch):
    """The metadata probe belongs to the worker result, never its UI consumer."""
    import qt_app.pages as module

    service=Mock()
    profile=object()
    created=[]

    class Task:
        def __init__(self,_manager,_name,callable_,**_kwargs):
            self.callable=callable_; self.signals=SimpleNamespace(
                complete=Mock(),failed=Mock(),
            )
            created.append(self)

        def start(self):
            pass

    page=SimpleNamespace(
        _component_inventory_task=None,
        header=Mock(),state=SimpleNamespace(jobs=object()),
        settings=SimpleNamespace(joycaption_gpu_index=0),
        _component_inventory_complete=Mock(),_component_inventory_failed=Mock(),
    )
    monkeypatch.setattr(module,"CoordinatedCallTask",Task)
    monkeypatch.setattr(module,"DependencyService",Mock(return_value=service))
    monkeypatch.setattr(module,"nvidia_gpu_profile",Mock(return_value=profile))

    module.SetupPage._start_component_inventory(page)
    result=created[0].callable()

    assert result==(service,profile,service.component_pack_available.return_value)
    service.components.assert_called_once_with(include_sizes=False)
    service.component_pack_available.assert_called_once_with()
    module.nvidia_gpu_profile.assert_called_once()


def test_setup_inventory_delivery_reuses_worker_service_and_preserves_dirty_draft(
    monkeypatch,
):
    import qt_app.pages as module

    service=Mock()
    panel=SimpleNamespace(service=None,refresh=Mock())
    committed={"ai":{"before":"save"}}
    page=SimpleNamespace(
        _component_inventory_task=object(),_dirty_sections={"ai"},
        _component_inventory_ready=False,_joy_gpu_profile=None,
        hardware_status_label=Mock(),_suppress_dirty=False,
        dependency_panel=panel,_refresh_ai_availability=Mock(),
        sections=SimpleNamespace(currentIndex=Mock(return_value=-1)),
        _section_indexes={"ai_models_runtime":0},
        _refresh_joy_memory_recommendation=Mock(),
        _ai_control_values=Mock(return_value={"after":"delivery"}),
        _committed_section_values=committed,_clear_dirty=Mock(),
        _update_automation_example=Mock(),header=Mock(),
    )
    monkeypatch.setattr(
        module,"DependencyService",
        Mock(side_effect=AssertionError("UI delivery must reuse the worker service")),
    )
    service.component_pack_available.side_effect=AssertionError(
        "UI delivery must use the worker metadata result"
    )

    module.SetupPage._component_inventory_complete(page,(service,None,False))

    assert page._component_inventory_task is None
    assert panel.service is service
    panel.refresh.assert_called_once_with(component_pack_available=False)
    service.component_pack_available.assert_not_called()
    page._refresh_ai_availability.assert_not_called()
    page._refresh_joy_memory_recommendation.assert_not_called()
    assert page._dirty_sections=={"ai"}
    assert committed=={"ai":{"before":"save"}}
    page._clear_dirty.assert_not_called()


def test_embedded_refresh_honors_worker_pack_result_and_default_rechecks(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import AppSettings
    from qt_app.dependency_dialog import DependencyDialog

    app=QApplication.instance() or QApplication([])
    panel=DependencyDialog(AppSettings(ai_models_directory=str(tmp_path/"models")),embedded=True)
    panel.service.component_pack_available=Mock(side_effect=(True,False))
    try:
        panel.refresh(component_pack_available=False)
        assert not panel.export_components_button.isEnabled()
        assert panel.service.component_pack_available.call_count==0

        panel.refresh()
        assert panel.export_components_button.isEnabled()
        panel.service.component_pack_available.assert_called_once_with()
    finally:
        panel.close(); app.processEvents()
