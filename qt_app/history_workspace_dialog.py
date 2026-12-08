"""One saved-history surface with explicit typed domain panels and shared lifetime."""
from contextlib import contextmanager
from PySide6.QtCore import Qt, QTimer, Signal, QSignalBlocker
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout
from shiboken6 import isValid

from .modal_feedback import FeedbackEnabledDialog
from .components import ContextHelpButton
from .help_content import section_help


class HistoryWorkspaceDialog(FeedbackEnabledDialog):
    feedback_workflow = "History & Versions"
    restorationFinished = Signal(object)
    busyChanged = Signal(bool)

    def __init__(self, jobs, parent=None, *, image_browser=None, recovery_handler=None,
                 domains=(), initial_domain=None):
        super().__init__(parent)
        self.jobs = jobs
        self._closing = False
        self._closed = False
        self._history_completing = False
        self._history_delivered = False
        self._history_routing = False
        self._pending_close = False
        self._active = ""
        self._panels = {}
        self._factories = {}
        self.setWindowTitle("History & Versions")
        self.resize(1540, 930)
        self.setModal(False)
        layout = QVBoxLayout(self)
        choice = QHBoxLayout()
        choice.addWidget(QLabel("Saved history for"))
        self.domain = QComboBox()
        self.domain.setAccessibleName("History domain")
        choice.addWidget(self.domain, 1)
        self.help_button = ContextHelpButton('Saved History Workspace',
            section_help('saved-history-workspace'), self,
            learning_context='saved-history-workspace', focus_scope=self)
        self.help_button.setText('Workspace Help')
        choice.addWidget(self.help_button)
        layout.addLayout(choice)
        self.routing_status = QLabel("Choose which saved history to review. Switching sections clears the previous comparison; it restores no data.")
        self.routing_status.setTextFormat(Qt.PlainText)
        self.routing_status.setWordWrap(True)
        layout.addWidget(self.routing_status)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        if image_browser is not None:
            def image_panel():
                from .history_versions_dialog import HistoryVersionsDialog
                panel = HistoryVersionsDialog(image_browser, jobs, self,
                    recovery_handler=recovery_handler, close_callback=self.reject)
                panel.setWindowFlags(Qt.Widget)
                # The workspace owns one F1 dispatch;it resolves the nearest
                # nested Help scope. A second window shortcut becomes ambiguous
                # after the original image dialog is embedded as a widget.
                panel._context_help_shortcut.setEnabled(False)
                for binding in getattr(panel, "_status_footer_bindings", ()):
                    binding.follow_visibility = True
                panel.finished.connect(lambda _result: self._finish_close())
                return panel
            self._factories["image_knowledge"] = image_panel
            self.domain.addItem("Image Knowledge", "image_knowledge")
        for key, label, factory in domains:
            if not key or key in self._factories:
                raise ValueError("History domains must have distinct explicit identities.")
            self._factories[key] = lambda create=factory: create(jobs, self)
            self.domain.addItem(label, key)
        if not self._factories:
            raise ValueError("Choose at least one exact saved-history scope.")
        if initial_domain is not None:
            if initial_domain not in self._factories:
                raise ValueError("The requested history domain is outside this scope.")
            self.domain.setCurrentIndex(self.domain.findData(initial_domain))
        from .components import guard_scrollable_value_controls
        guard_scrollable_value_controls(self)
        # Initial construction has no independent reading or previous domain.
        self._select_ready()
        self.domain.currentIndexChanged.connect(self._select)

    @property
    def _task(self):
        for panel in self._panels.values():
            task = getattr(panel, "history_busy_task", panel._task)
            if task is not None:
                return task
        return None

    @property
    def active_panel(self):
        return self._panels[self._active]

    def _workspace_context(self):
        refs = [self.jobs, self.stack, self.stack.currentWidget(), self._task]
        values = [self._active, self.domain.currentData(), self._closing, self._closed,
            self._history_delivered, self._history_completing, self._pending_close,
            tuple((self.domain.itemText(i), self.domain.itemData(i)) for i in range(self.domain.count())),
            tuple(self._panels), tuple(self._factories)]
        refs.extend(self._factories.values())
        for panel in self._panels.values():
            if not isValid(panel):
                refs.append(panel);values.append("Deleted history panel")
                continue
            refs.extend((panel, panel._task, getattr(panel, "history_busy_task", panel._task),
                getattr(panel, "jobs", None), getattr(panel, "browser", None),
                getattr(panel, "_comparison", None), getattr(panel, "_observation", None),
                getattr(panel, "_version", None)))
            values.append(getattr(panel, "_closing", False))
            reading = getattr(panel, "_history_reading_context", None)
            typed = getattr(panel, "_history_context", None)
            if reading is not None:
                context = reading()
                refs.extend(context['refs']); refs.extend(context['records']); refs.extend(context['rows'])
                values.append((len(context['refs']), len(context['records']), len(context['rows']), context['values']))
            elif typed is not None:
                values.append(typed())
        return tuple(refs), tuple(values)

    def _workspace_matches(self, context):
        if not isValid(self):return False
        refs, values = self._workspace_context()
        return (len(refs) == len(context[0]) and all(a is b for a, b in zip(refs, context[0]))
            and values == context[1])

    @contextmanager
    def _workspace_intent(self, *, allow_busy=False, allow_closing=False):
        if (not isValid(self) or self._history_routing or self._history_completing
                or self._history_delivered or self._closed or self._closing and not allow_closing
                or self._task is not None and not allow_busy):
            yield False
            return
        self._history_routing = True
        try:
            context = self._workspace_context()
            if self._pending_close:self.busyChanged.emit(True)
            if not isValid(self):
                yield False
                return
            from .learning_help_search import close_learning_libraries
            if not close_learning_libraries(self):
                if isValid(self):self.routing_status.setText("Finish or save independent reading, then choose the history section or Close again. Your current view stays open.")
                yield False
                return
            matches = self._workspace_matches(context)
            if not matches and isValid(self):
                self.routing_status.setText("Saved history changed while reading was settled. Review the current history and choose the action again.")
            yield matches
        finally:
            self._history_routing = False

    def _select(self, *_args):
        selected = self.domain.currentData()
        with QSignalBlocker(self.domain):
            self.domain.setCurrentIndex(self.domain.findData(self._active))
        if selected == self._active or selected not in self._factories:return
        with self._workspace_intent() as ready:
            if not ready:return
            index = self.domain.findData(selected)
            if index < 0:return
            with QSignalBlocker(self.domain):self.domain.setCurrentIndex(index)
            self._select_ready()

    def _select_ready(self):
        selected = self.domain.currentData()
        if selected not in self._factories or self._task is not None or self._closing:
            return
        if selected == self._active:
            return
        if any(not isValid(panel) for panel in self._panels.values()):
            with QSignalBlocker(self.domain):self.domain.setCurrentIndex(self.domain.findData(self._active))
            self.routing_status.setText("A history view is no longer available. Close this workspace and reopen the same history.")
            return
        previous_key = self._active
        factory = self._factories[selected]
        if self._active:
            previous = self.active_panel
            if hasattr(previous, "invalidate_comparison"):
                previous.invalidate_comparison()
            else:
                previous.invalidate()
            if (not isValid(self) or self._task is not None or self._closing
                    or self._active != previous_key or self._factories.get(selected) is not factory):
                if isValid(self):
                    with QSignalBlocker(self.domain):self.domain.setCurrentIndex(self.domain.findData(self._active))
                return
        if selected not in self._panels:
            panel = factory()
            if not isValid(self):return
            panel.busyChanged.connect(self._busy_changed)
            panel.restorationFinished.connect(self.restorationFinished)
            if hasattr(panel, "closeRequested"):
                panel.closeRequested.connect(self.reject)
            self._panels[selected] = panel
            self.stack.addWidget(panel)
        self._active = selected
        self.stack.setCurrentWidget(self.active_panel)
        if hasattr(self.active_panel, "activate"):
            self.active_panel.activate()
        self.routing_status.setText("Choose which saved history to review. Switching sections clears the previous comparison; it restores no data.")
        self._busy_changed()

    def _busy_changed(self, *_args):
        self.domain.setEnabled(self._task is None and not self._closing)
        self.busyChanged.emit(self._task is not None or self._pending_close)
        if self._closing and self._task is None:
            QTimer.singleShot(0, self._finish_close)

    def _finish_close(self):
        if isValid(self) and self._closing and not self._closed and not self._history_routing and self._task is None:
            super().reject()

    def reject(self):
        if (not isValid(self) or self._history_routing or self._history_completing
                or self._closed or self._history_delivered):return
        # This owns a requested close for callers;it is not permission to
        # cancel work or shut down a child before independent reading settles.
        self._pending_close = True
        accepted = False
        with self._workspace_intent(allow_busy=True, allow_closing=True) as ready:
            if ready:
                self._request_close_ready()
                accepted = True
        if accepted and isValid(self):self._finish_close()

    def _request_close_ready(self):
        self._closing = True
        self.domain.setEnabled(False)
        for panel in tuple(self._panels.values()):
            if not isValid(self):return
            if not isValid(panel):continue
            if hasattr(panel, "shutdown"):
                panel.shutdown()
            else:
                panel._closing = True
                panel.reject()
        self._finish_close()

    def closeEvent(self, event):
        event.ignore()
        self.reject()

    def done(self, result):
        if (not isValid(self) or self._task is not None
                or self._history_routing or self._history_completing or self._history_delivered):return
        self._history_completing=True
        try:
            context=self._workspace_context()
            from .learning_help_search import close_learning_libraries
            if not close_learning_libraries(self):return
            if not isValid(self):return
            if (not self._workspace_matches(context) or self._task is not None
                    or self._history_delivered):return
            self._history_delivered=True
            self._closed=True
            self._pending_close=False
            QDialog.done(self,result)
        finally:self._history_completing=False
