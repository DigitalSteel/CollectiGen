from __future__ import annotations

import shiboken6
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,QDialog,QLabel,QMainWindow,QMessageBox,QVBoxLayout,
)

from qt_app.components import WindowStatusBar
from qt_app import status_notifications
from qt_app.status_notifications import FooterMessageBox


def _application(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    return QApplication.instance() or QApplication([])


def _main_window(app):
    window=QMainWindow()
    status=WindowStatusBar()
    window.setStatusBar(status)
    window.show()
    window.activateWindow()
    app.processEvents()
    return window,status.footer


def test_single_ok_information_uses_main_footer_with_full_accessible_details(monkeypatch):
    app=_application(monkeypatch)
    window,footer=_main_window(app)
    child=QLabel("content",window)
    announcements=[]
    monkeypatch.setattr(
        status_notifications,"announce_accessibly",
        lambda widget,message,**options:announcements.append(
            (widget,message,options),
        ),
    )
    detail="First detail line\n"+("complete selectable detail "*20)

    result=FooterMessageBox.information(child,"Import complete",detail)

    expected=f"Import complete\n{detail}"
    assert result==QMessageBox.Ok
    assert footer.details.toPlainText()==expected
    assert footer.details.isReadOnly()
    assert footer.details_button.isVisible()
    assert footer.notice.toolTip()==expected
    assert announcements==[(footer.notice,expected,{"assertive":False})]
    window.close()


def test_single_ok_warning_uses_dialog_footer_with_warning_emphasis(monkeypatch):
    app=_application(monkeypatch)
    dialog=QDialog()
    layout=QVBoxLayout(dialog)
    child=QLabel("content")
    layout.addWidget(child)
    dialog.show()
    app.processEvents()
    announcements=[]
    monkeypatch.setattr(
        status_notifications,"announce_accessibly",
        lambda widget,message,**options:announcements.append(
            (widget,message,options),
        ),
    )

    result=FooterMessageBox.warning(
        child,"Review needed","Nothing changed.\nChoose a current item and retry.",
    )

    footer=dialog._window_status_footer
    for _ in range(4):app.processEvents()
    expected="Review needed\nNothing changed.\nChoose a current item and retry."
    assert result==QMessageBox.Ok
    assert footer.details.toPlainText()==expected
    assert footer.notice.text().startswith("Attention: ")
    assert footer.notice.accessibleDescription()==expected
    assert announcements==[(footer.notice,expected,{"assertive":True})]
    dialog.close()


def test_single_ok_critical_uses_footer_with_full_assertive_details(monkeypatch):
    app=_application(monkeypatch)
    window,footer=_main_window(app)
    published=[]
    original_show_message=type(footer).show_message

    def capture_show_message(instance,text,*,severity="info"):
        published.append((text,severity))
        original_show_message(instance,text,severity=severity)

    monkeypatch.setattr(type(footer),"show_message",capture_show_message)
    announcements=[]
    monkeypatch.setattr(
        status_notifications,"announce_accessibly",
        lambda widget,message,**options:announcements.append(
            (widget,message,options),
        ),
    )
    detail="The operation failed.\n"+("Retained diagnostic detail "*20)

    result=FooterMessageBox.critical(window,"Save failed",detail)

    expected=f"Save failed\n{detail}"
    assert result==QMessageBox.Ok
    assert published==[(expected,"error")]
    assert footer.details.toPlainText()==expected
    assert footer.notice.toolTip()==expected
    assert footer.notice.accessibleDescription()==expected
    assert announcements==[(footer.notice,expected,{"assertive":True})]
    window.close()


def test_multiline_notice_shows_title_without_losing_full_status(monkeypatch):
    app=_application(monkeypatch)
    window,footer=_main_window(app)
    announced=[]
    monkeypatch.setattr(
        status_notifications,"announce_accessibly",
        lambda widget,message,**options:announced.append((message,options)),
    )
    result=FooterMessageBox.critical(
        window,"Import stopped","A source changed.\nRestore it and review again.",
    )

    full="Import stopped\nA source changed.\nRestore it and review again."
    assert result==QMessageBox.Ok
    assert footer.notice.completeText()=="Error: Import stopped"
    assert footer.details.toPlainText()==full
    assert footer.notice.toolTip()==full
    assert footer.notice.accessibleDescription()==full
    assert window.statusBar().currentMessage()==full
    assert announced==[(full,{"assertive":True})]
    assert footer.details_button.isVisible()
    footer.details_button.click()
    app.processEvents()
    assert footer.details.isVisible()
    window.close()


def test_authored_summary_survives_dialog_handoff_and_status_replacement(monkeypatch):
    app=_application(monkeypatch)
    window,footer=_main_window(app)
    status=window.statusBar()
    messages=[]
    status.messageChanged.connect(messages.append)
    dialog=QDialog(window)
    QVBoxLayout(dialog)
    dialog.show()
    app.processEvents()

    FooterMessageBox.critical(
        dialog,"Saved Add review stopped",
        "A source changed.\nRestore it or discard the unstarted selection.",
        summary="Saved Add stopped. Review the remaining selection.",
    )
    full=("Saved Add review stopped\nA source changed.\n"
          "Restore it or discard the unstarted selection.")
    own_footer=dialog._window_status_footer
    assert own_footer.notice.completeText()=="Error: Saved Add stopped. Review the remaining selection."
    assert own_footer.details.toPlainText()==full
    dialog.accept()
    app.processEvents()

    assert footer.notice.completeText()=="Error: Saved Add stopped. Review the remaining selection."
    assert footer.details.toPlainText()==full
    assert status.currentMessage()==full
    assert messages[-1]==full
    status.showMessage("New status with exact detail",summary="New status")
    assert footer.notice.completeText()=="New status"
    assert status.currentMessage()=="New status with exact detail"
    status.clearMessage()
    assert footer.notice.text()==""
    assert footer.details.toPlainText()==""
    assert status.currentMessage()==""
    window.close()


def test_short_notice_does_not_offer_redundant_more_status(monkeypatch):
    app=_application(monkeypatch)
    window,footer=_main_window(app)
    status=window.statusBar()
    status.showMessage("Ready")
    app.processEvents()
    assert footer.notice.completeText()=="Ready"
    assert not footer.details_button.isVisible()

    status.showMessage("Task stopped. Restore the exact source and review again.",summary="Task stopped")
    app.processEvents()
    assert footer.details_button.isVisible()
    status.showMessage("Done")
    app.processEvents()
    assert footer.notice.completeText()=="Done"
    assert not footer.details_button.isVisible()
    window.resize(850,180)
    status.showMessage("The selected task completed and saved its exact reviewed result")
    for _ in range(3):app.processEvents()
    assert not footer.details_button.isVisible()
    window.resize(210,180)
    for _ in range(5):app.processEvents()
    assert footer.notice.text()!=footer.notice.completeText()
    assert footer.details_button.isVisible()
    window.resize(850,180)
    for _ in range(5):app.processEvents()
    assert footer.notice.text()==footer.notice.completeText()
    assert not footer.details_button.isVisible()
    window.close()


def test_new_footer_notice_survives_an_older_statusbar_timeout(monkeypatch):
    app=_application(monkeypatch)
    window,footer=_main_window(app)
    window.statusBar().showMessage("Old transient operation",40)

    result=FooterMessageBox.critical(
        window,"Save failed","The newer full error must remain visible.",
    )
    expected="Save failed\nThe newer full error must remain visible."
    QTest.qWait(80)
    app.processEvents()

    assert result==QMessageBox.Ok
    assert footer.details.toPlainText()==expected
    assert window.statusBar().currentMessage()==expected
    window.close()


def test_dialog_notice_forwards_to_parent_footer_after_accept(monkeypatch):
    app=_application(monkeypatch)
    window,main_footer=_main_window(app)
    dialog=QDialog(window)
    layout=QVBoxLayout(dialog)
    child=QLabel("content")
    layout.addWidget(child)
    dialog.show()
    app.processEvents()
    detail="Saved all selected records.\nThe verified backup remains available."
    announcements=[]
    monkeypatch.setattr(
        status_notifications,"announce_accessibly",
        lambda widget,message,**options:announcements.append(
            (widget,message,options),
        ),
    )

    result=FooterMessageBox.information(child,"Import complete",detail)

    dialog_footer=dialog._window_status_footer
    expected=f"Import complete\n{detail}"
    assert result==QMessageBox.Ok
    assert dialog_footer.details.toPlainText()==expected
    assert main_footer.details.toPlainText()==""

    dialog.accept()
    for _ in range(4):app.processEvents()

    assert dialog_footer.details.toPlainText()==expected
    assert main_footer.details.toPlainText()==expected
    assert not main_footer.notice.text().startswith("Attention: ")
    assert announcements==[
        (dialog_footer.notice,expected,{"assertive":False}),
        (main_footer.notice,expected,{"assertive":False}),
    ]
    window.close()


def test_dialog_warning_forward_preserves_severity(monkeypatch):
    app=_application(monkeypatch)
    window,main_footer=_main_window(app)
    dialog=QDialog(window)
    QVBoxLayout(dialog)
    dialog.show()
    app.processEvents()

    FooterMessageBox.warning(
        dialog,"Review needed","One saved item needs attention.",
    )
    dialog.accept()
    app.processEvents()

    assert main_footer.details.toPlainText()==(
        "Review needed\nOne saved item needs attention."
    )
    assert main_footer.notice.text().startswith("Attention: ")
    window.close()


def test_dialog_critical_forward_preserves_error_severity(monkeypatch):
    app=_application(monkeypatch)
    window,main_footer=_main_window(app)
    published=[]
    original_show_message=type(main_footer).show_message

    def capture_show_message(instance,text,*,severity="info"):
        published.append((instance.window(),text,severity))
        original_show_message(instance,text,severity=severity)

    monkeypatch.setattr(type(main_footer),"show_message",capture_show_message)
    dialog=QDialog(window)
    QVBoxLayout(dialog)
    dialog.show()
    app.processEvents()

    FooterMessageBox.critical(
        dialog,"Save failed","No saved data was changed.",
    )
    dialog.accept()
    app.processEvents()

    expected="Save failed\nNo saved data was changed."
    assert published==[
        (dialog,expected,"error"),
        (window,expected,"error"),
    ]
    assert main_footer.details.toPlainText()==expected
    window.close()


def test_nested_dialog_notice_forwards_once_through_each_surviving_footer(monkeypatch):
    app=_application(monkeypatch)
    window,main_footer=_main_window(app)
    published=[]
    original_show_message=type(main_footer).show_message

    def capture_show_message(instance,text,*,severity="info"):
        published.append((instance.window(),text,severity))
        original_show_message(instance,text,severity=severity)

    monkeypatch.setattr(type(main_footer),"show_message",capture_show_message)
    parent=QDialog(window); QVBoxLayout(parent); parent.show()
    child=QDialog(parent); QVBoxLayout(child); child.show()
    app.processEvents()

    FooterMessageBox.critical(
        child,"Nested save failed","The verified saved state remains unchanged.",
    )
    expected=(
        "Nested save failed\nThe verified saved state remains unchanged."
    )
    child.accept(); app.processEvents()
    child.accept(); app.processEvents()

    assert parent._window_status_footer.details.toPlainText()==expected
    assert main_footer.details.toPlainText()==""
    assert published==[
        (child,expected,"error"),
        (parent,expected,"error"),
    ]

    parent.accept(); app.processEvents()
    parent.accept(); app.processEvents()

    assert main_footer.details.toPlainText()==expected
    assert published==[
        (child,expected,"error"),
        (parent,expected,"error"),
        (window,expected,"error"),
    ]
    window.close()


def test_authored_summary_survives_nested_dialog_handoff(monkeypatch):
    app=_application(monkeypatch)
    window,main_footer=_main_window(app)
    parent=QDialog(window); QVBoxLayout(parent); parent.show()
    child=QDialog(parent); QVBoxLayout(child); child.show()
    app.processEvents()
    FooterMessageBox.critical(
        child,"Review stopped","Source changed.\nNo saved files were removed.",
        summary="Review stopped. Check the saved selection.",
    )
    full="Review stopped\nSource changed.\nNo saved files were removed."
    child.accept(); app.processEvents()
    assert parent._window_status_footer.notice.completeText()==(
        "Error: Review stopped. Check the saved selection."
    )
    assert parent._window_status_footer.details.toPlainText()==full
    parent.accept(); app.processEvents()
    assert main_footer.notice.completeText()==(
        "Error: Review stopped. Check the saved selection."
    )
    assert main_footer.details.toPlainText()==full
    assert window.statusBar().currentMessage()==full
    window.close()


def test_missing_or_unusable_parent_uses_active_window_footer(monkeypatch):
    app=_application(monkeypatch)
    window,footer=_main_window(app)

    assert FooterMessageBox.information(
        None,"Background scan","The current scan is complete.",
    )==QMessageBox.Ok
    assert footer.details.toPlainText()==(
        "Background scan\nThe current scan is complete."
    )

    unusable=QLabel("deleted parent")
    shiboken6.delete(unusable)
    assert FooterMessageBox.warning(
        unusable,"Background scan","Some items need attention.",
    )==QMessageBox.Ok
    assert footer.details.toPlainText()==(
        "Background scan\nSome items need attention."
    )
    window.close()


def test_missing_window_falls_back_to_native_static_message(monkeypatch):
    app=_application(monkeypatch)
    for window in app.topLevelWidgets():
        window.hide()
    app.processEvents()
    calls=[]

    class NativeProxy:
        StandardButton=QMessageBox.StandardButton

        @staticmethod
        def information(parent,title,text,buttons,default_button):
            calls.append((parent,title,text,buttons,default_button))
            return QMessageBox.Cancel

    monkeypatch.setattr(status_notifications,"_QMessageBox",NativeProxy)

    result=FooterMessageBox.information(None,"No window","Keep this notice")

    assert result==QMessageBox.Cancel
    assert calls==[(
        None,"No window","Keep this notice",QMessageBox.Ok,
        QMessageBox.NoButton,
    )]


def test_critical_without_available_footer_falls_back_to_native(monkeypatch):
    app=_application(monkeypatch)
    for window in app.topLevelWidgets():
        window.hide()
    app.processEvents()
    calls=[]

    class NativeProxy:
        StandardButton=QMessageBox.StandardButton

        @staticmethod
        def critical(parent,title,text,buttons,default_button):
            calls.append((parent,title,text,buttons,default_button))
            return QMessageBox.Abort

    monkeypatch.setattr(status_notifications,"_QMessageBox",NativeProxy)

    result=FooterMessageBox.critical(None,"Startup failed","Cannot continue")

    assert result==QMessageBox.Abort
    assert calls==[(
        None,"Startup failed","Cannot continue",QMessageBox.Ok,
        QMessageBox.NoButton,
    )]


def test_multi_button_notices_keep_native_decisions(monkeypatch):
    app=_application(monkeypatch)
    window,footer=_main_window(app)
    calls=[]

    class NativeProxy:
        StandardButton=QMessageBox.StandardButton

        @staticmethod
        def information(parent,title,text,buttons,default_button):
            calls.append(("information",parent,title,text,buttons,default_button))
            return QMessageBox.No

        @staticmethod
        def warning(parent,title,text,buttons,default_button):
            calls.append(("warning",parent,title,text,buttons,default_button))
            return QMessageBox.Cancel

        @staticmethod
        def critical(parent,title,text,buttons,default_button):
            calls.append(("critical",parent,title,text,buttons,default_button))
            return QMessageBox.Abort

    monkeypatch.setattr(status_notifications,"_QMessageBox",NativeProxy)

    information_result=FooterMessageBox.information(
        window,"Choose","Continue?",QMessageBox.Yes|QMessageBox.No,
        QMessageBox.No,
    )
    warning_result=FooterMessageBox.warning(
        window,"Confirm","Apply?",QMessageBox.Ok|QMessageBox.Cancel,
        QMessageBox.Cancel,
    )
    critical_result=FooterMessageBox.critical(
        window,"Failed","Close or retry?",QMessageBox.Retry|QMessageBox.Abort,
        QMessageBox.Abort,summary="Brief failure",
    )

    assert information_result==QMessageBox.No
    assert warning_result==QMessageBox.Cancel
    assert critical_result==QMessageBox.Abort
    assert [call[0] for call in calls]==["information","warning","critical"]
    assert calls[0][4:]==(QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
    assert calls[1][4:]==(QMessageBox.Ok|QMessageBox.Cancel,QMessageBox.Cancel)
    assert calls[2][4:]==(QMessageBox.Retry|QMessageBox.Abort,QMessageBox.Abort)
    assert footer.notice.text()=="" and footer.notice.isHidden()
    window.close()


def test_question_remains_inherited_native_method():
    assert "question" not in FooterMessageBox.__dict__
    assert FooterMessageBox.question is QMessageBox.question
