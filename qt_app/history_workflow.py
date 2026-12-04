"""Shared workspace admission and exact-selection history launchers."""
from __future__ import annotations

from threading import Event

from PySide6.QtCore import QObject, QTimer, Qt
from shiboken6 import isValid

from core.history_configuration import HistoryConfigurationService
from core.history_workflow import configured_capture
from .workers import CoordinatedCallTask


def history_configuration(page):
    configured = getattr(page.state, "history_configuration", None)
    return configured if configured is not None else HistoryConfigurationService(page.settings)


def capture_operation(page, images, *, operation_kind, reason="", cancelled=lambda: False):
    """Freeze optional capture; callers retain their draft when admission fails."""
    return configured_capture(history_configuration(page), images,
        operation_kind=operation_kind, reason=reason, cancelled=cancelled)


def structured_history_configuration(page):
    from core.structured_history_configuration import StructuredHistoryConfigurationService
    image_configuration = history_configuration(page)
    return StructuredHistoryConfigurationService(page.settings,
        settings_path=image_configuration.settings_path)


def history_dialogs_busy(page):
    """Keep work and a requested-but-unsettled close owned by the caller."""
    return any(dialog._task is not None or getattr(dialog, "_pending_close", False)
        for dialog in getattr(page, "_history_dialogs", ()))


def close_history_dialogs(page):
    """Hold the caller until every original workspace actually completes."""
    for dialog in tuple(getattr(page, "_history_dialogs", ())):
        dialog.reject()
    return any(not getattr(dialog, "_closed", False)
        for dialog in getattr(page, "_history_dialogs", ()))


def open_history(page, images, *, operation_target=None, on_complete=None, recovery_handler=None, on_organization_outcomes=None):
    """Open a retained nonmodal browser for exact images and an optional exact ID."""
    from core.history_browser import HistoryBrowser
    from .history_workspace_dialog import HistoryWorkspaceDialog

    images = tuple(images)
    browser = HistoryBrowser(history_configuration(page), images,
        operation_target=operation_target, knowledge=page.state.knowledge,
        characters=getattr(page, "characters", None))
    domains = ()
    if not operation_target and images and getattr(page.state, "moves", None) is not None:
        domains = (_organization_domain(page, paths=images),)
    dialog = HistoryWorkspaceDialog(page.state.jobs, page, image_browser=browser,
        recovery_handler=recovery_handler, domains=domains)
    if on_organization_outcomes is not None:
        dialog.restorationFinished.connect(lambda outcomes: on_organization_outcomes(tuple(
            value for value in outcomes if hasattr(value, "inverse_operation_id"))))
    return _retain_dialog(page, dialog, on_complete, image_only=on_organization_outcomes is not None)


def _organization_domain(page, **scope):
    from core.organization_history import OrganizationHistoryService
    from core.organization_history_browser import OrganizationHistoryBrowser
    from .history_domain_panel import OrganizationHistoryPanel
    service = getattr(page.state, "organization_history", None)
    if service is None:
        service = OrganizationHistoryService(page.state.moves)
    browser = OrganizationHistoryBrowser(service, **scope)
    return (browser.domain_key, browser.label, lambda jobs, parent: OrganizationHistoryPanel(browser, jobs, parent))


def open_organization_history(page, *, paths=(), entity_ids=(), operation_targets=(), group_id="", on_complete=None, on_outcomes=None):
    from .history_workspace_dialog import HistoryWorkspaceDialog
    domain = _organization_domain(page, paths=paths, entity_ids=entity_ids,
        operation_targets=operation_targets, group_id=group_id)
    dialog = HistoryWorkspaceDialog(page.state.jobs, page, domains=(domain,), initial_domain="organization")
    if on_outcomes is not None:
        dialog.restorationFinished.connect(on_outcomes)
    return _retain_dialog(page, dialog, on_complete)


def open_collection_history(page, configuration, canonical, group_id, dataset, *, scope_current, on_complete, observation_only=False):
    from core.collection_history_browser import CollectionHistoryBrowser
    from .collection_history_panel import CollectionHistoryPanel
    from .history_workspace_dialog import HistoryWorkspaceDialog
    browser = CollectionHistoryBrowser(configuration, canonical, group_id, dataset,
        scope_current=scope_current, observation_only=observation_only)
    domain = (browser.domain_key, browser.label,
        lambda jobs, parent: CollectionHistoryPanel(browser, jobs, parent))
    dialog = HistoryWorkspaceDialog(page.state.jobs, page, domains=(domain,), initial_domain="collections")
    dialog.restorationFinished.connect(on_complete)
    return _retain_dialog(page, dialog, None)


def open_recycle_history(page, record_ids, *, action="restore_origin", destination=None, destination_profile=None, initial_previews=None, on_outcomes=None):
    from core.recycle_history_browser import RecycleHistoryBrowser
    from .history_domain_panel import OrganizationHistoryPanel
    from .history_workspace_dialog import HistoryWorkspaceDialog

    browser = RecycleHistoryBrowser(page.state.recycle, record_ids, action=action,
        destination=destination, destination_profile=destination_profile, initial_previews=initial_previews)
    domain = (browser.domain_key, browser.label,
        lambda jobs, parent: OrganizationHistoryPanel(browser, jobs, parent,
            select_initial_scope=len(initial_previews or {}) == len(browser.record_ids)))
    dialog = HistoryWorkspaceDialog(page.state.jobs, page, domains=(domain,), initial_domain="recycle")
    if on_outcomes is not None:
        dialog.restorationFinished.connect(on_outcomes)
    return _retain_dialog(page, dialog, None)


def _retain_dialog(page, dialog, on_complete, *, image_only=False):
    dialog.setAttribute(Qt.WA_DeleteOnClose, True)
    dialogs = getattr(page, "_history_dialogs", None)
    if dialogs is None:
        dialogs = page._history_dialogs = []
    dialogs.append(dialog)
    def finished(_result):
        if dialog in dialogs:
            dialogs.remove(dialog)
        notify = getattr(page, "_notify_background_work_finished", None)
        if callable(notify):
            notify()
    dialog.finished.connect(finished)
    if on_complete is not None:
        def restored(outcomes):
            images = tuple(dict.fromkeys(getattr(item, "image", getattr(item, "current_path", None))
                for item in outcomes if item.status == "complete" and (not image_only or hasattr(item, "image"))))
            images = tuple(image for image in images if image is not None)
            if images:
                on_complete(images)
        dialog.restorationFinished.connect(restored)
    dialog.show()
    return dialog


class HistoryTaskLifetime(QObject):
    """Retain one original return until its scoped worker physically drains."""

    def __init__(self,owner,manager,title,operation,on_drained,on_hold):
        super().__init__(owner)
        self.owner=owner;self.manager=manager;self.on_drained=on_drained;self.on_hold=on_hold
        self.scope=manager.create_execution_scope()
        self.receipt=dict(returned=False,value=None,error=None,job=None)
        self.stop_requested=Event()
        self.started=False;self.submitting=False;self.settled=False;self.blocked=False
        self._notice_text=None
        receipt,stop=self.receipt,self.stop_requested
        def work(job):
            receipt['job']=job;receipt['job_id']=job.id
            try:value=operation(job,lambda:stop.is_set() or job.cancel_requested)
            except BaseException as exc:
                receipt['error']=exc
                raise
            receipt['value']=value;receipt['returned']=True
            return value
        self.task=CoordinatedCallTask(manager,title,work,resource="io",execution_scope=self.scope)
        self.task.signals.complete.connect(lambda _:self._terminal("complete"),Qt.QueuedConnection)
        self.task.signals.failed.connect(lambda error:self._terminal("failed",error),Qt.QueuedConnection)
        self.task.signals.cancelled.connect(lambda:self._terminal("cancelled"),Qt.QueuedConnection)
        self.timer=QTimer(self);self.timer.setInterval(25);self.timer.timeout.connect(self.poll)

    def _notice(self,message):
        if message==self._notice_text:return
        self._notice_text=message
        if isValid(self.owner):
            try:self.on_hold(message)
            except Exception as exc:self.receipt['notice_error']=exc

    def start(self):
        if self.started:return
        self.started=True;self.submitting=True;self.timer.start()
        try:self.task.start()
        except Exception as exc:
            self.receipt['admission_error']=exc
            self._notice("History work could not be confirmed. Keep this window open; no retry will run.")
        finally:
            if self.task.job_id:self.receipt.setdefault('job_id',self.task.job_id)
            try:self.scope.pause_admission()
            except Exception as exc:
                self.receipt['scope_error']=exc;self.blocked=True;self.timer.stop()
                self._notice("History work status needs attention. Keep this window open; no retry will run.")
            self.submitting=False
        self.poll()

    def cancel(self):
        self.stop_requested.set()
        self._send_cancel()

    def _send_cancel(self):
        job_id=self.receipt.get('job_id')
        if not job_id or self.receipt.get('cancel_sent'):return
        self.receipt['cancel_sent']=True
        try:self.manager.cancel(job_id)
        except Exception as exc:self.receipt['cancel_error']=exc

    def _terminal(self,kind,error=""):
        self.receipt['terminal']=(kind,error)
        if self.settled:return
        self.poll()

    def poll(self):
        if (not isValid(self) or not isValid(self.owner) or not self.started
                or self.submitting or self.settled or self.blocked):return
        if self.stop_requested.is_set():self._send_cancel()
        try:drained=self.scope.physically_drained()
        except Exception as exc:
            self.receipt['scope_error']=exc;self.blocked=True;self.timer.stop()
            self._notice("History work status needs attention. Keep this window open; no retry will run.")
            return
        if not drained:
            if 'terminal' in self.receipt:
                self._notice("Finishing the original history work. Keep this window open until it finishes.")
            return
        if (not self.receipt['returned'] and self.receipt['error'] is None
                and 'terminal' not in self.receipt and 'admission_error' not in self.receipt):return
        self.settled=True;self.timer.stop()
        try:self.on_drained(self)
        except Exception as exc:
            self.receipt['presentation_error']=exc
            self._notice("The original history result is retained, but its display needs attention. Do not repeat the action.")
