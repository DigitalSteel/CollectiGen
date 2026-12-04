from __future__ import annotations

import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock
import pytest

from tools.qt_test_support import QtTestScope


@pytest.fixture(scope="module")
def footer_qt_scope():
    """Opt in this Qt-heavy module without affecting the rest of pytest."""
    with QtTestScope() as scope:
        yield scope


pytestmark = pytest.mark.usefixtures("footer_qt_scope")


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _settle(app):
    for _ in range(4):
        app.processEvents()


def test_global_activity_wakes_hidden_footer_on_child_visibility(monkeypatch):
    from PySide6.QtWidgets import QMainWindow
    from qt_app.components import GlobalStatusStrip, WindowStatusBar

    app = _app(monkeypatch)
    window = QMainWindow(); window.setStatusBar(WindowStatusBar())
    footer = window.statusBar().footer
    strip = GlobalStatusStrip(); footer.set_global_activity(strip)
    window.show(); _settle(app)
    footer._refresh_activity(); _settle(app)
    assert strip.isHidden() and strip.progress.isHidden()
    footer._refresh_timer.stop()

    strip.activity_label.setText("Active task • Synthetic work")
    strip.activity_label.show(); strip.progress.show()
    assert footer._refresh_timer.isActive(), "ShowToParent must schedule the footer refresh"
    app.processEvents()
    assert strip.isVisible() and strip.activity_label.isVisible() and strip.progress.isVisible()

    strip.activity_label.hide(); strip.progress.hide()
    assert footer._refresh_timer.isActive(), "HideToParent must schedule the footer refresh"
    app.processEvents()
    assert strip.isHidden()
    window.close(); _settle(app)


def test_main_window_footer_reparents_activity_and_keeps_cancel_signal(monkeypatch):
    from PySide6.QtWidgets import (
        QMainWindow, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget,
    )
    from qt_app.components import WindowStatusBar, bind_status_footer

    app = _app(monkeypatch)
    window = QMainWindow(); window.resize(1080, 700)
    window.setStatusBar(WindowStatusBar())
    page = QWidget(); layout = QVBoxLayout(page)
    notice = QLabel("Preparing selected images")
    progress = QProgressBar(); progress.setRange(0, 12); progress.setValue(3)
    cancel = QPushButton("Cancel Safely")
    layout.addWidget(notice); layout.addWidget(progress); layout.addWidget(cancel)
    window.setCentralWidget(page)
    clicked = Mock(); cancel.clicked.connect(clicked)
    binding = bind_status_footer(page, notice, progress, cancel, title="Preparation")
    window.show(); _settle(app)

    footer = window.statusBar().footer
    assert binding.footer is footer
    assert notice.parentWidget() is binding.row
    assert progress.parentWidget() is binding.row
    assert cancel.parentWidget() is binding.action_host
    assert footer.isAncestorOf(cancel)
    assert progress.isVisible() and cancel.isVisible()
    assert cancel.isVisibleTo(footer)
    cancel.click(); clicked.assert_called_once_with()
    window.statusBar().showMessage("Two background tasks are waiting")
    _settle(app)
    assert footer.notice.text() == "Two background tasks are waiting"
    window.close(); _settle(app)


def test_footer_keeps_full_status_behind_brief_visible_summary(monkeypatch):
    from PySide6.QtGui import QAccessible
    from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout
    from qt_app.components import bind_status_footer, refresh_status_footer

    app = _app(monkeypatch)
    dialog = QDialog(); dialog.resize(680, 350)
    layout = QVBoxLayout(dialog)
    status = QLabel("Saving Tag")
    layout.addWidget(status)
    binding = bind_status_footer(dialog, status, title="Tag Details")
    dialog.show(); _settle(app)

    full = "Tag saved. Current: confirmed Image Knowledge and source images. Update Matching Images is available."
    status.setProperty("footerSummary", "Tag saved. Full status under More Status.")
    status.setText(full); _settle(app)
    footer = binding.footer
    assert footer.context_summary.completeText() == "Tag Details • Tag saved. Full status under More Status."
    summary_accessible = QAccessible.queryAccessibleInterface(footer.context_summary)
    assert summary_accessible.text(QAccessible.Text.Name) == footer.context_summary.completeText()
    assert full in footer.context_summary.toolTip()
    assert footer.details_button.text() == "More Status"
    footer.details_button.click(); _settle(app)
    assert footer.details_button.text() == "Less Status"
    assert status.isVisibleTo(footer)
    assert status.text() == full
    footer.details_button.click(); _settle(app)
    assert footer.details_button.text() == "More Status"
    status.setProperty("footerSummary", "Setup saved")
    status.setText("Setup saved")
    refresh_status_footer(dialog)
    _settle(app)
    assert footer.context_summary.completeText().startswith("Tag Details")
    assert footer.context_summary.completeText().endswith("Setup saved")
    assert summary_accessible.text(QAccessible.Text.Name) == footer.context_summary.completeText()
    dialog.close(); _settle(app)


def test_dialog_gets_its_own_footer_and_page_status_hides_with_old_page(monkeypatch):
    from PySide6.QtWidgets import (
        QDialog, QMainWindow, QLabel, QProgressBar, QStackedWidget,
        QVBoxLayout, QWidget,
    )
    from qt_app.components import PageHeader, WindowStatusBar, bind_status_footer

    app = _app(monkeypatch)
    window = QMainWindow(); window.setStatusBar(WindowStatusBar())
    stack = QStackedWidget(); window.setCentralWidget(stack)
    first = QWidget(); first_layout = QVBoxLayout(first)
    header = PageHeader("Dataset"); first_layout.addWidget(header)
    progress = QProgressBar(); progress.setRange(0, 9); progress.setValue(1)
    first_layout.addWidget(progress)
    progress_binding = bind_status_footer(first, progress, title="Classifying")
    second = QLabel("Other page")
    stack.addWidget(first); stack.addWidget(second)
    window.show(); _settle(app)
    header.set_title_visible(False)
    header.set_status("Checking saved image status")
    _settle(app)

    assert header.status.parentWidget() is header._status_footer_binding.row
    assert not header._status_footer_binding.row.isVisible()
    assert "Checking saved image status" in window.statusBar().footer.context_summary.completeText()
    window.statusBar().footer.details_button.click(); _settle(app)
    assert header._status_footer_binding.row.isVisible()
    stack.setCurrentWidget(second); _settle(app)
    assert not header._status_footer_binding.row.isVisible()
    assert progress_binding.row.isVisible()

    dialog = QDialog(window); dialog_layout = QVBoxLayout(dialog)
    detail = QLabel("Scanning selected files")
    dialog_progress = QProgressBar(); dialog_progress.setRange(0, 5); dialog_progress.setValue(2)
    dialog_layout.addWidget(detail); dialog_layout.addWidget(dialog_progress)
    dialog_binding = bind_status_footer(dialog, detail, dialog_progress, title="Dialog scan")
    dialog.show(); _settle(app)
    assert dialog_binding.footer.window() is dialog
    assert dialog_binding.footer is not window.statusBar().footer
    assert dialog_progress.parentWidget() is dialog_binding.row
    dialog.close(); window.close(); _settle(app)


def test_sync_job_activity_includes_direct_and_queued_work_without_submission(monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QPushButton, QTreeWidget
    from core.background_jobs import BackgroundJobManager
    from qt_app.main_window import TagManagerWindow

    app = _app(monkeypatch)
    jobs = BackgroundJobManager(limits={"cpu": 1})
    started = threading.Event(); release = threading.Event()

    def running(job):
        started.set()
        while not release.wait(.01):
            if not job.checkpoint():
                return "cancelled"
        return "done"

    first = jobs.submit("Synthetic shared label", running, key="first")
    assert started.wait(2)
    second = jobs.submit("Synthetic shared label", lambda _job: "done", key="second")
    assert second.state == "queued"
    calls = []
    shell = SimpleNamespace(
        state=SimpleNamespace(jobs=jobs, setup_queue=None),
        _managed_activity_snapshots={}, _queued_activity_owners=set(),
        _activity_queue_rows=None, activity_queue=QTreeWidget(),
        activity_queue_button=QPushButton(), _long_operation_events={},
        _show_long_operation=lambda *args,**kwargs:calls.append((args,kwargs)),
        _render_long_operation=Mock(),
    )
    try:
        TagManagerWindow._sync_job_activity(shell)
        assert any(call[0][2] == "Queued: Synthetic shared label" for call in calls)
        assert any(call[0][2] == "Synthetic shared label" for call in calls)
        assert shell.activity_queue.topLevelItemCount() == 2
        assert shell.activity_queue_button.text() == "Tasks (2)…"
        assert shell._queued_activity_owners == {f"job:{second.id}"}

        first_item = next(
            shell.activity_queue.topLevelItem(index)
            for index in range(shell.activity_queue.topLevelItemCount())
            if shell.activity_queue.topLevelItem(index).data(0, Qt.UserRole)
            == f"job:{first.id}"
        )
        shell.activity_queue.setCurrentItem(first_item)
        first_item.setSelected(True)
        shell.activity_queue.resize(480, 48); shell.activity_queue.show(); app.processEvents()
        scrollbar = shell.activity_queue.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
        first.reason="Saved results need current rules"
        first.update(2, 10, "Second synthetic step")
        TagManagerWindow._sync_job_activity(shell)
        assert shell.activity_queue.currentItem().data(0, Qt.UserRole) == f"job:{first.id}"
        assert [
            item.data(0, Qt.UserRole) for item in shell.activity_queue.selectedItems()
        ] == [f"job:{first.id}"]
        assert scrollbar.value() == scrollbar.maximum()
        detail=shell.activity_queue.currentItem().text(2)
        assert "2 / 10" in detail and first.reason in detail and first.message in detail
        assert shell.activity_queue.currentItem().toolTip(2)==detail

        release.set()
        deadline = time.monotonic() + 2
        while jobs.active() and time.monotonic() < deadline:
            time.sleep(.01)
        TagManagerWindow._sync_job_activity(shell)
        assert shell.activity_queue.topLevelItemCount() == 0
        assert any(call[0][1] == f"job:{first.id}" and call[0][0] is False for call in calls)
        assert any(call[0][1] == f"job:{second.id}" and call[0][0] is False for call in calls)
    finally:
        release.set(); jobs.shutdown(wait=True); app.processEvents()


def test_sync_job_activity_renders_each_complete_owner_snapshot_once(monkeypatch):
    from PySide6.QtWidgets import QPushButton,QTreeWidget
    from qt_app.main_window import TagManagerWindow

    app=_app(monkeypatch)
    first=SimpleNamespace(
        id="first",name="First scope",current=1,total=10,
        message="First phase",state="running",external=False,reason="",
    )
    second=SimpleNamespace(
        id="second",name="Second scope",current=2,total=20,
        message="Second phase",state="running",external=False,reason="",
    )
    jobs=SimpleNamespace(active=Mock(return_value=[first,second]))
    rendered=[]
    render=Mock(side_effect=lambda:rendered.append(dict(shell._long_operation_events)))
    shell=SimpleNamespace(
        state=SimpleNamespace(jobs=jobs,setup_queue=None),
        _managed_activity_snapshots={},_queued_activity_owners=set(),
        _activity_queue_rows=None,_activity_queue_items={},
        activity_queue=QTreeWidget(),activity_queue_button=QPushButton(),
        _long_operation_events={},_long_operation_timings={},
        _displayed_long_operation_owner="manual:scope",
        _long_operation_cancel_pending_owner="library",
        _footer_cancel_owner="library",
        _pending_content_safety_paths=[],_content_safety_task=None,
        _render_long_operation=render,
    )
    shell._show_long_operation=lambda *args,**kwargs:TagManagerWindow._show_long_operation(
        shell,*args,**kwargs,
    )

    TagManagerWindow._sync_job_activity(shell)

    render.assert_called_once_with()
    assert set(rendered[-1])=={"job:first","job:second"}
    assert rendered[-1]["job:first"][1:]==(1,10,"First phase")
    assert rendered[-1]["job:second"][1:]==(2,20,"Second phase")
    assert shell._displayed_long_operation_owner=="manual:scope"
    assert shell._long_operation_cancel_pending_owner=="library"
    assert shell._footer_cancel_owner=="library"

    first.current=3; first.message="First updated"
    second.current=4; second.message="Second updated"
    TagManagerWindow._sync_job_activity(shell)
    assert render.call_count==2
    assert rendered[-1]["job:first"][1:]==(3,10,"First updated")
    assert rendered[-1]["job:second"][1:]==(4,20,"Second updated")

    jobs.active.return_value=[]
    TagManagerWindow._sync_job_activity(shell)
    assert render.call_count==3
    assert rendered[-1]=={}
    assert shell._displayed_long_operation_owner=="manual:scope"
    assert shell._long_operation_cancel_pending_owner=="library"
    assert shell._footer_cancel_owner=="library"
    shell.activity_queue.close(); shell.activity_queue_button.close()
    app.processEvents()


def test_concurrent_progress_updates_keep_rows_and_values_with_their_owners(monkeypatch):
    from qt_app.components import GlobalStatusStrip
    from qt_app.main_window import TagManagerWindow

    app = _app(monkeypatch)
    strip = GlobalStatusStrip()
    shell = SimpleNamespace(
        global_status_strip=strip, activity_label=strip.activity_label,
        progress=strip.progress, _long_operation_events={},
        _pending_content_safety_paths=[], _content_safety_task=None,
    )

    def update(owner, count, active=True):
        TagManagerWindow._show_long_operation(
            shell, active, owner, owner, count, 100, f"{owner} phase",
        )

    update("Refresh results", 10)
    update("Classify Ingest", 20)
    for refresh, classify in [(11, 20), (11, 21), (12, 22)]:
        update("Refresh results", refresh)
        update("Classify Ingest", classify)
        # Check after either task publishes, not just after a paired update.
        for owner, count in [("Classify Ingest", classify), ("Refresh results", refresh)]:
            update(owner, count)
            assert shell._displayed_long_operation_owner == "Classify Ingest"
            assert strip.activity_label.text() == "Active task • Classify Ingest"
            assert strip.progress.value() == classify
            assert strip.secondary_label.completeText() == "Active task • Refresh results"
            assert strip.secondary_progress.value() == refresh

    update("Classify Ingest", 100, active=False)
    assert shell._displayed_long_operation_owner == "Refresh results"
    assert strip.progress.value() == 12
    assert strip.secondary_row.isHidden()
    update("Refresh results", 100, active=False)
    assert not shell._long_operation_events
    assert strip.progress.isHidden()
    strip.close(); _settle(app)


def test_footer_progress_dialog_reports_scope_and_cancels_once(monkeypatch):
    from qt_app.components import FooterProgressDialog

    app = _app(monkeypatch)
    dialog = FooterProgressDialog("Checking 12 selected images", "Cancel Safely", 0, 12)
    cancelled = Mock(); dialog.canceled.connect(cancelled)
    dialog.setMinimumDuration(0); _settle(app)

    assert dialog.isVisible()
    assert dialog.label.text() == "Checking 12 selected images"
    assert dialog.progress.minimum() == 0 and dialog.progress.maximum() == 12
    assert dialog.cancel_button.isVisible()
    assert dialog.cancel_button.geometry().left() >= dialog.progress.geometry().left()

    dialog.setLabelText("Checking image 3 of 12")
    dialog.setValue(3)
    assert dialog.label.text() == "Checking image 3 of 12"
    assert dialog.value() == 3 and not dialog.wasCanceled()
    dialog.cancel(); dialog.cancel()
    cancelled.assert_called_once_with()
    assert dialog.wasCanceled() and not dialog.isVisible()

    complete = FooterProgressDialog("Saving review", "Cancel Safely", 0, 2)
    complete_cancelled = Mock(); complete.canceled.connect(complete_cancelled)
    complete.show(); _settle(app); complete.setValue(2); _settle(app)
    assert not complete.isVisible()
    assert not complete.wasCanceled()
    complete_cancelled.assert_not_called()


def test_embedded_footer_activity_survives_transient_dialog_reparent(monkeypatch):
    """A reusable embedded panel must not lose its controls with its old host."""
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtWidgets import (
        QDialog, QLabel, QMainWindow, QVBoxLayout, QWidget,
    )
    from qt_app.components import WindowStatusBar, bind_status_footer

    app = _app(monkeypatch)
    main = QMainWindow(); main.setStatusBar(WindowStatusBar())
    main_host = QWidget(); main_layout = QVBoxLayout(main_host)
    main.setCentralWidget(main_host)
    transient = QDialog(main); transient_layout = QVBoxLayout(transient)
    owner = QWidget(); owner_layout = QVBoxLayout(owner)
    status = QLabel("Saving reviewed tag relationships")
    owner_layout.addWidget(status); transient_layout.addWidget(owner)
    binding = bind_status_footer(owner, status, title="Tag relationships")

    main.show(); transient.show(); _settle(app)
    old_footer = binding.footer
    assert old_footer.window() is transient
    assert status.parentWidget() is binding.row

    main_layout.addWidget(owner)
    _settle(app)
    assert binding.footer is main.statusBar().footer
    assert binding.footer.isAncestorOf(binding.row)
    transient.close(); transient.deleteLater()
    QCoreApplication.sendPostedEvents(None, 0); _settle(app)

    assert status.parentWidget() is binding.row
    assert main.statusBar().footer.isAncestorOf(binding.row)
    main.statusBar().footer.details_button.click(); _settle(app)
    assert binding.row.isVisible()
    main.close(); _settle(app)


def test_footer_controls_survive_old_window_deleted_before_attach_timer(monkeypatch):
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QDialog, QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget
    from shiboken6 import isValid
    from qt_app.components import WindowStatusBar, bind_status_footer

    app = _app(monkeypatch)
    main = QMainWindow(); main.setStatusBar(WindowStatusBar())
    host = QWidget(); target = QVBoxLayout(host); main.setCentralWidget(host)
    transient = QDialog(main); source = QVBoxLayout(transient)
    owner = QWidget(); layout = QVBoxLayout(owner); source.addWidget(owner)
    notice = QLabel("Synthetic active work"); cancel = QPushButton("Cancel Safely")
    layout.addWidget(notice); layout.addWidget(cancel)
    clicked = Mock(); cancel.clicked.connect(clicked)
    binding = bind_status_footer(owner, notice, cancel)
    main.show(); transient.show(); _settle(app)

    target.addWidget(owner)
    transient.close(); transient.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    assert isValid(notice) and isValid(cancel) and isValid(binding.row)
    _settle(app)
    assert binding.footer is main.statusBar().footer
    assert notice.parentWidget() is binding.row
    assert cancel.isVisibleTo(main)
    cancel.click(); clicked.assert_called_once_with()
    main.close(); _settle(app)


def test_feedback_dialog_actions_share_the_right_aligned_footer(monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import (
        QDialogButtonBox, QLabel, QVBoxLayout,
    )
    from qt_app.modal_feedback import FeedbackEnabledDialog

    app = _app(monkeypatch)

    class FeedbackDialog(FeedbackEnabledDialog):
        def __init__(self):
            super().__init__()
            layout = QVBoxLayout(self)
            layout.addWidget(QLabel("Review the pending relationship."))
            self.buttons = QDialogButtonBox(
                QDialogButtonBox.Cancel | QDialogButtonBox.Ok
            )
            layout.addWidget(self.buttons)

    dialog = FeedbackDialog(); dialog.resize(700, 340); dialog.show(); _settle(app)
    footer = dialog._window_status_footer
    feedback = dialog._feedback_button
    assert feedback is not None
    assert dialog.buttons.parentWidget() is footer
    assert feedback.parentWidget() is footer
    assert footer.actions.itemAt(0).spacerItem() is not None
    assert feedback.geometry().left() >= footer.geometry().left()
    assert dialog.buttons.geometry().right() <= footer.geometry().right()
    assert feedback.geometry().left() < dialog.buttons.geometry().left()
    feedback_clicks = Mock(); feedback.clicked.connect(feedback_clicks)
    dialog.buttons.button(QDialogButtonBox.Ok).setDefault(True)
    assert not feedback.autoDefault() and not feedback.isDefault()
    QTest.keyClick(dialog, Qt.Key_Return); _settle(app)
    feedback_clicks.assert_not_called()
    dialog.close(); _settle(app)


def test_feedback_dialog_keeps_nested_button_box_beside_footer(monkeypatch):
    from PySide6.QtWidgets import (
        QDialogButtonBox, QHBoxLayout, QLabel, QVBoxLayout,
    )
    from qt_app.modal_feedback import FeedbackEnabledDialog

    app = _app(monkeypatch)

    class NestedActionsDialog(FeedbackEnabledDialog):
        def __init__(self):
            super().__init__()
            layout = QVBoxLayout(self)
            layout.addWidget(QLabel("Install the selected components."))
            actions = QHBoxLayout(); actions.addStretch(1)
            self.buttons = QDialogButtonBox(
                QDialogButtonBox.Cancel | QDialogButtonBox.Ok
            )
            actions.addWidget(self.buttons); layout.addLayout(actions)

    dialog = NestedActionsDialog(); dialog.resize(700, 340); dialog.show(); _settle(app)
    footer = dialog._window_status_footer
    feedback = dialog._feedback_button
    assert feedback is not None
    assert dialog.buttons.parentWidget() is dialog
    assert feedback.parentWidget() is footer
    assert footer.geometry().right() < dialog.buttons.geometry().left()
    assert dialog.buttons.geometry().right() <= dialog.contentsRect().right()
    dialog.close(); _settle(app)


def _mixed_footer_action_dialog():
    """Build the standalone Components-style bottom action row."""
    from PySide6.QtWidgets import (
        QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QProgressBar,
        QPushButton, QVBoxLayout,
    )
    from qt_app.components import bind_status_footer

    dialog = QDialog(); layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("Synthetic component inventory"))
    footer = QHBoxLayout()
    status = QLabel("Checking components…")
    progress = QProgressBar(); progress.hide()
    check_again = QPushButton("Check Again")
    buttons = QDialogButtonBox(QDialogButtonBox.Close)
    buttons.rejected.connect(dialog.reject)
    close_button = buttons.button(QDialogButtonBox.Close)
    footer.addWidget(status, 1); footer.addWidget(progress)
    footer.addWidget(check_again); footer.addWidget(buttons)
    layout.addLayout(footer)
    bind_status_footer(dialog, status, progress, check_again, title="Components")
    return dialog, close_button


def test_status_footer_preserves_mixed_bottom_close_button_identity(monkeypatch):
    from PySide6.QtWidgets import QDialogButtonBox
    from shiboken6 import isValid

    app = _app(monkeypatch)
    dialog, close_button = _mixed_footer_action_dialog()
    rejected = Mock(); dialog.rejected.connect(rejected)
    dialog.show(); _settle(app)

    assert isValid(close_button)
    boxes = dialog.findChildren(QDialogButtonBox)
    assert len(boxes) == 1
    assert boxes[0].button(QDialogButtonBox.Close) is close_button
    assert boxes[0].parentWidget() is dialog
    assert dialog._window_status_footer.geometry().right() < boxes[0].geometry().left()
    close_button.click(); rejected.assert_called_once_with()
    dialog.close(); _settle(app)


def test_bound_progress_cancel_uses_the_activity_row_right_edge(monkeypatch):
    from PySide6.QtWidgets import (
        QDialog, QLabel, QProgressBar, QPushButton, QVBoxLayout,
    )
    from qt_app.components import bind_status_footer

    app = _app(monkeypatch)
    dialog = QDialog(); dialog.resize(620, 300)
    layout = QVBoxLayout(dialog)
    phase = QLabel("Classifying a large image selection")
    progress = QProgressBar(); progress.setRange(0, 9_630); progress.setValue(320)
    progress.setMaximumWidth(260)
    cancel = QPushButton("Cancel Safely")
    layout.addWidget(phase); layout.addWidget(progress); layout.addWidget(cancel)
    binding = bind_status_footer(dialog, phase, progress, cancel, title="Dataset")
    dialog.show(); _settle(app)

    assert progress.width() < binding.row.width()
    assert cancel.geometry().right() <= binding.action_host.contentsRect().right()
    assert cancel.isVisibleTo(binding.footer)
    dialog.close(); _settle(app)


def test_visible_raw_dialog_adopts_final_actions_after_early_footer(monkeypatch):
    from PySide6.QtWidgets import (
        QDialog, QDialogButtonBox, QLabel, QLineEdit, QVBoxLayout,
    )
    from qt_app.components import window_status_footer

    app = _app(monkeypatch)
    dialog = QDialog(); dialog.resize(640, 360)
    layout = QVBoxLayout(dialog)
    field = QLineEdit("Keep this staged decision")
    layout.addWidget(field)
    footer = window_status_footer(dialog)
    footer.show_message("Saving cannot start until review is complete.")
    body = QLabel("The selected record remains available for review.")
    buttons = QDialogButtonBox(QDialogButtonBox.Cancel | QDialogButtonBox.Ok)
    layout.addWidget(body); layout.addWidget(buttons)

    dialog.show(); _settle(app)
    assert window_status_footer(dialog) is footer
    assert layout.itemAt(layout.count() - 1).widget() is footer
    assert layout.indexOf(field) == 0
    assert layout.indexOf(body) == 1
    assert field.parentWidget() is dialog and body.parentWidget() is dialog
    assert buttons.parentWidget() is footer
    action_count = footer.actions.count()
    assert window_status_footer(dialog) is footer
    assert footer.actions.count() == action_count
    assert len(dialog.findChildren(QDialogButtonBox)) == 1
    dialog.close(); _settle(app)


def test_task_batch_counts_waiting_setup_once_and_retains_finished_count(monkeypatch):
    from PySide6.QtWidgets import QPushButton, QTreeWidget
    from qt_app.components import GlobalStatusStrip
    from qt_app.main_window import TagManagerWindow

    _app(monkeypatch)
    def job(identity, state):
        return SimpleNamespace(id=identity, name=identity, state=state, external=False,
                               current=0, total=12, message="Preparing")
    jobs=[job("scan", "running"), job("setup-job", "queued"), job("inspect", "queued")]
    operations=[SimpleNamespace(id="setup-a",job_id="setup-job",label="Setup A",state="waiting",detail="Waiting for scan"),
                SimpleNamespace(id="setup-b",job_id="",label="Setup B",state="waiting",detail="Waiting for Setup A")]
    strip=GlobalStatusStrip()
    shell=SimpleNamespace(
        state=SimpleNamespace(jobs=SimpleNamespace(active=lambda:jobs),setup_queue=SimpleNamespace(snapshot=lambda:operations)),
        global_status_strip=strip,_managed_activity_snapshots={},_queued_activity_owners=set(),
        _activity_queue_rows=None,activity_queue=QTreeWidget(),activity_queue_button=QPushButton(),
        _long_operation_events={"dependencies":("Setup A",0,12,"")},
        _show_long_operation=Mock(),_render_long_operation=Mock(),
    )
    sync=lambda:TagManagerWindow._sync_job_activity(shell)
    sync()
    assert shell.activity_queue_button.text()=="Tasks (4)…"
    assert strip.overall_progress.maximum()==4 and strip.overall_progress.value()==0
    assert {row[0] for row in shell._activity_queue_rows}=={"job:scan","job:inspect","setup:setup-a","setup:setup-b"}
    assert all(row[2]=="Waiting" and "Waiting" in row[3] for row in shell._activity_queue_rows if row[0]!="job:scan")
    assert all(call.args[1]!="job:setup-job" for call in shell._show_long_operation.call_args_list)
    setup_item=shell._activity_queue_items["setup:setup-a"]
    jobs.pop(0); sync()
    assert strip.overall_progress.value()==1 and strip.overall_progress.maximum()==4
    operations[0].state="running"; jobs[0].state="running"; sync()
    assert shell._activity_queue_items["setup:setup-a"] is setup_item
    assert strip.overall_progress.value()==1 and strip.overall_progress.maximum()==4
    jobs.append(job("new-work","queued")); sync()
    assert strip.overall_progress.value()==1 and strip.overall_progress.maximum()==5
    operations[0].state="failed"; operations[1].state="cancelled"
    jobs.clear(); sync()
    assert shell.activity_queue_button.text()=="Tasks (0)…"
    assert strip.overall_row.isHidden()
    jobs.append(job("next-batch","running")); sync()
    assert strip.overall_progress.maximum()==1 and strip.overall_progress.value()==0
    strip.close()


@pytest.mark.parametrize("theme,color_blind",[("system",False),("light",False),("dark",False),("midnight",True)])
def test_busy_footer_stays_bounded_and_uses_matching_action_heights(monkeypatch,request,theme,color_blind):
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QLabel, QMainWindow, QProgressBar, QPushButton, QVBoxLayout, QWidget
    from qt_app.components import GlobalStatusStrip, WindowStatusBar, bind_status_footer
    from qt_app.theme import apply_theme

    app=_app(monkeypatch)
    original_style=app.styleSheet(); original_palette=app.palette()
    request.addfinalizer(lambda:(app.setPalette(original_palette),app.setStyleSheet(original_style)))
    apply_theme(app,theme,color_blind)
    window=QMainWindow(); window.resize(1920,1040); window.setStatusBar(WindowStatusBar())
    page=QWidget(); layout=QVBoxLayout(page); window.setCentralWidget(page)
    footer=window.statusBar().footer; strip=GlobalStatusStrip(); footer.set_global_activity(strip)
    strip.library_scope_button.setText("Libraries: All (2)")
    tasks=QPushButton("Tasks (4)…"); strip.button_layout.addWidget(tasks)
    strip.activity_label.setText("Active task • Classifying image data"); strip.activity_label.show()
    strip.progress.setRange(0,9630); strip.progress.setValue(3352); strip.progress.show()
    strip.overall_label.setText("Overall work • 1 active • 3 waiting")
    strip.overall_progress.setRange(0,4); strip.overall_progress.setValue(0); strip.overall_row.show()
    passive=[]
    for index in range(8):
        label=QLabel(f"Status {index}: "+"Supporting information "*25); layout.addWidget(label)
        passive.append(bind_status_footer(page,label,title="Dataset",follow_visibility=True))
    local=QProgressBar(); local.setRange(0,100); layout.addWidget(local)
    cancel=QPushButton("Cancel Safely"); layout.addWidget(cancel)
    binding=bind_status_footer(page,local,cancel,title="Dataset task")
    window.show(); _settle(app)
    assert footer.height()<=110
    assert not local.isVisible() and strip.progress.isVisible()
    assert cancel.isVisible() and tasks.isVisible()
    assert len({button.height() for button in (cancel,tasks,strip.library_scope_button,footer.details_button)})==1
    assert strip.progress.mapTo(footer,QPoint()).x()==strip.overall_progress.mapTo(footer,QPoint()).x()
    footer.details_button.click(); _settle(app)
    assert all(item.row.isVisible() for item in passive)
    assert binding.row.isVisible() and local.isVisible()
    footer.details_button.click(); _settle(app)
    assert footer.height()<=110
    strip.progress.hide(); strip.overall_row.hide(); _settle(app)
    assert local.isVisible() and cancel.isVisible()
    window.close(); _settle(app)


def test_footer_reparent_keeps_promoted_cancel_and_replacement_cancel(monkeypatch):
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtWidgets import QDialog, QLabel, QMainWindow, QProgressBar, QPushButton, QVBoxLayout, QWidget
    from qt_app.components import FooterProgressDialog, WindowStatusBar, bind_status_footer

    app=_app(monkeypatch)
    main=QMainWindow(); main.setStatusBar(WindowStatusBar())
    host=QWidget(); target=QVBoxLayout(host); main.setCentralWidget(host)
    dialog=QDialog(main); source=QVBoxLayout(dialog)
    owner=QWidget(); layout=QVBoxLayout(owner); source.addWidget(owner)
    progress=QProgressBar(); cancel=QPushButton("Cancel Safely")
    layout.addWidget(QLabel("Synthetic work")); layout.addWidget(progress); layout.addWidget(cancel)
    clicked=Mock(); cancel.clicked.connect(clicked)
    binding=bind_status_footer(owner,progress,cancel)
    main.show(); dialog.show(); _settle(app)
    target.addWidget(owner); _settle(app)
    dialog.close(); dialog.deleteLater(); QCoreApplication.sendPostedEvents(); _settle(app)
    assert binding.footer is main.statusBar().footer and cancel.isVisible()
    cancel.click(); clicked.assert_called_once_with()
    replacement=FooterProgressDialog("Synthetic progress","Cancel",0,10,main)
    custom=QPushButton("Stop Safely"); stopped=Mock(); replacement.canceled.connect(stopped)
    replacement.setCancelButton(custom); replacement.show(); _settle(app)
    assert custom.isVisibleTo(replacement)
    custom.click(); stopped.assert_called_once_with()
    main.close(); _settle(app)


def test_footer_keeps_decision_queue_visible_and_does_not_repeat_selected_phase(monkeypatch):
    from PySide6.QtWidgets import QDialog, QGroupBox, QLabel, QProgressBar, QPushButton, QVBoxLayout
    from qt_app.components import bind_status_footer
    app=_app(monkeypatch)
    dialog=QDialog(); dialog.resize(820,400); layout=QVBoxLayout(dialog)
    phase=QLabel("Installing the selected components")
    progress=QProgressBar(); layout.addWidget(phase); layout.addWidget(progress)
    active=bind_status_footer(dialog,phase,progress,title="Setup")
    queue=QGroupBox("Confirmed setup decisions"); controls=QVBoxLayout(queue)
    retry=QPushButton("Retry Failed Setup"); controls.addWidget(retry); layout.addWidget(queue)
    bind_status_footer(dialog,queue)
    dialog.show(); _settle(app)
    assert progress.isVisible() and retry.isVisible()
    assert active.footer.context_summary.isHidden()
    assert active.footer.details_button.isHidden()
    dialog.close(); _settle(app)


def test_secondary_library_scan_keeps_its_exact_cancel_target(monkeypatch):
    from PySide6.QtWidgets import QPushButton
    from qt_app.main_window import TagManagerWindow
    _app(monkeypatch)
    requested=[]; worker=Mock()
    shell=SimpleNamespace(
        scan_cancel_button=QPushButton(),_scan_worker=worker,_content_safety_task=None,
        _long_operation_events={"library":("Library scan",2,10,"")},
        _displayed_long_operation_owner="job:parallel",_long_operation_cancel_pending_owner="",
        state=SimpleNamespace(request_long_operation_cancel=requested.append),
    )
    TagManagerWindow._render_long_operation_cancel(shell,"job:parallel")
    assert shell.scan_cancel_button.text()=="Cancel Library Scan"
    assert not shell.scan_cancel_button.isHidden()
    with pytest.MonkeyPatch.context() as patcher:
        publish=Mock(); patcher.setattr(TagManagerWindow,"_publish_library_stop_boundary",publish)
        TagManagerWindow._cancel_library_scan(shell)
    assert requested==["library"]
    worker.cancel.assert_called_once_with()
    publish.assert_called_once_with(shell,closing=False)


def test_footer_adoption_preserves_explicit_hidden_action_state(monkeypatch):
    from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout
    from qt_app.components import window_status_footer

    app = _app(monkeypatch)
    dialog = QDialog(); layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("Review the exact operation."))
    actions = QHBoxLayout()
    visible = QPushButton("Continue")
    hidden = QPushButton("Unavailable"); hidden.hide()
    actions.addWidget(visible); actions.addWidget(hidden)
    layout.addLayout(actions)
    dialog.show(); _settle(app)

    footer = window_status_footer(dialog); _settle(app)
    assert visible.parentWidget() is footer and visible.isVisible()
    assert hidden.parentWidget() is footer and hidden.isHidden()
    assert layout.itemAt(layout.count() - 1).widget() is footer
    dialog.close(); _settle(app)


def test_footer_row_handles_action_host_deleted_before_queued_row_cleanup(monkeypatch):
    import sys
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QWidget,QVBoxLayout,QLabel,QPushButton
    from shiboken6 import delete,isValid
    from qt_app.components import bind_status_footer
    app=_app(monkeypatch); errors=[]
    monkeypatch.setattr(sys,"excepthook",lambda *error:errors.append(error))
    for _ in range(4):
        owner=QWidget(); layout=QVBoxLayout(owner)
        notice=QLabel('Synthetic status'); button=QPushButton('Cancel')
        layout.addWidget(notice); layout.addWidget(button)
        binding=bind_status_footer(owner,notice,button)
        owner.show()
        # Attach explicitly before the footer's queued layout pass adopts row.
        binding._attach()
        assert binding.row.parentWidget() is owner
        delete(binding.action_host)
        assert not isValid(binding.row.button_layout)
        app.sendEvent(binding.row,QEvent(QEvent.LayoutRequest))
        assert errors==[]
        owner.close(); owner.deleteLater()
        app.sendPostedEvents(None,QEvent.DeferredDelete)
        assert not isValid(binding.row)
