from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch


def test_notification_trace_records_alert_severity_without_logging_title(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMessageBox
    from qt_app.notification_trace import install_notification_trace

    app=QApplication.instance() or QApplication([])
    logger=Mock()
    trace=install_notification_trace(app,logger)
    app.setProperty("collectigenNotificationPhase","library_completion")
    box=QMessageBox(
        QMessageBox.Warning,"private-image-name.png",
        "A recoverable test warning",QMessageBox.Ok,
    )
    try:
        box.show(); app.processEvents()
        alert=next(
            record for record in trace.records
            if record["event"]=="message_box_show"
        )
        assert alert["severity"]=="warning"
        assert alert["phase"]=="library_completion"
        assert "title" not in alert
        assert alert["title_id"]
        assert "private-image-name.png" not in repr(logger.info.call_args_list)
    finally:
        box.close(); app.removeEventFilter(trace); trace.deleteLater()
        app.processEvents()


def test_notification_trace_records_one_top_level_block_event_per_dialog(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication,QDialog,QLabel,QWidget
    from qt_app.notification_trace import install_notification_trace

    app=QApplication.instance() or QApplication([]); logger=Mock()
    trace=install_notification_trace(app,logger)
    top=QWidget(); child=QLabel(top); modal=QDialog(top)
    with patch.object(app,"activeModalWidget",return_value=modal):
        trace.eventFilter(child,QEvent(QEvent.Type.WindowBlocked))
        trace.eventFilter(top,QEvent(QEvent.Type.WindowBlocked))
    blocked=[record for record in trace.records if record["event"]=="window_blocked"]
    assert blocked==[{"event":"window_blocked","window":"QWidget","modal":"QDialog","phase":"application_start"}]
    app.removeEventFilter(trace); modal.deleteLater(); top.deleteLater(); trace.deleteLater(); app.processEvents()


def test_accessible_announcement_uses_polite_announcement_not_alert(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtGui import QAccessible
    from PySide6.QtWidgets import QApplication,QLabel
    from qt_app.accessibility import announce_accessibly

    app=QApplication.instance() or QApplication([]); label=QLabel("Routine status")
    events=[]
    with patch.object(QAccessible,"updateAccessibility",side_effect=events.append):
        announce_accessibly(label,"Routine status changed")
    assert len(events)==1
    assert events[0].type()==QAccessible.Event.Announcement
    assert events[0].message()=="Routine status changed"
    assert events[0].politeness()==QAccessible.AnnouncementPoliteness.Polite
    label.deleteLater(); app.processEvents()


def test_startup_authority_metadata_warning_is_inline_but_blocker_stays_modal():
    from qt_app.main_window import TagManagerWindow

    metadata=SimpleNamespace(
        image=Path("synthetic.png"),code="metadata_unavailable",
        message="Metadata support is unavailable",recovery="Open Setup",
        blocking=False,
    )
    blocking=SimpleNamespace(
        image=Path("synthetic.png"),code="invalid_sidecar",
        message="Image Knowledge could not be read",recovery="Restore the backup",
        blocking=True,
    )
    page=SimpleNamespace()
    with patch("qt_app.main_window.QMessageBox.warning") as warning:
        TagManagerWindow._show_authority_issues(
            page,SimpleNamespace(issues=[metadata]),
        )
        warning.assert_not_called()

        TagManagerWindow._show_authority_issues(
            page,SimpleNamespace(issues=[blocking]),
        )
        warning.assert_called_once()
