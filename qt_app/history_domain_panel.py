"""Provider-specific transactions inside the one History & Versions workspace."""
from dataclasses import dataclass
from contextlib import contextmanager
from functools import wraps

from PySide6.QtCore import Qt, Signal, QSignalBlocker
from shiboken6 import isValid
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QProgressBar, QTreeWidget, QTreeWidgetItem, QHeaderView, QAbstractItemView,
    QTableWidget, QTableWidgetItem, QPlainTextEdit, QCheckBox, QSplitter)

from .components import bind_status_footer
from .history_task_lifetime import HistoryTaskLifetime


def history_decision(method):
    """Settle independent reading before a command changes its proposal."""
    @wraps(method)
    def guarded(self, *args, **kwargs):
        with self.history_decision() as ready:
            if ready:
                return method(self, *args, **kwargs)
    return guarded


@dataclass(frozen=True)
class DomainDelivery:
    serial: int
    value: object = None
    error: str = ""


class HistoryDomainPanel(QWidget):
    """Shared bounded task lifetime; concrete panels retain typed domain choices."""
    busyChanged = Signal(bool)
    closeRequested = Signal()
    restorationFinished = Signal(object)

    def __init__(self, jobs, parent=None):
        super().__init__(parent)
        self.jobs = jobs
        self._task = None
        self._serial = 0
        self._closing = False
        self._cancel_requested = False
        self._history_attempts = []
        self._history_consuming = None
        self._history_attention = False
        self._last_history_return = None
        self._history_deciding = False
        self._history_effecting = False
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.status = self.label("History has not loaded yet.")
        self.body.addWidget(self.status)
        self.progress = QProgressBar(self)
        self.progress.setRange(0, 0)
        self.progress.hide()
        self.cancel = QPushButton("Cancel Safely", self)
        self.cancel.clicked.connect(self.cancel_work)
        self.cancel.hide()
        bind_status_footer(self, self.status, self.progress, self.cancel,
            title="History & Versions", follow_visibility=True)

    @staticmethod
    def label(text):
        result = QLabel(text)
        result.setTextFormat(Qt.PlainText)
        result.setWordWrap(True)
        return result

    @property
    def history_busy_task(self):
        # Consumers may start a follow-on member load. The workspace must still
        # retain the original result while its consumer is on the GUI stack.
        return self._task if self._task is not None else (
            self._history_consuming.task if self._history_consuming is not None else None)

    @staticmethod
    def _provider_key(browser):
        return (getattr(browser, "domain_key", None), getattr(browser, "group_id", None),
            tuple(getattr(browser, "paths", ())), tuple(getattr(browser, "entity_ids", ())),
            tuple(getattr(browser, "operation_targets", ())),
            *(id(getattr(browser, name, None)) for name in ("service", "configuration", "canonical", "dataset", "scope_current")),
            getattr(browser, "observation_only", False))

    def _history_context(self):
        return (id(self.jobs), id(self.browser), self._provider_key(self.browser),
            id(getattr(self, "_comparison", None)), id(getattr(self, "_observation", None)),
            id(getattr(self, "_version", None)), getattr(self, "_cursor", None),
            tuple((key, id(value)) for key, value in getattr(self, "_selected", {}).items()),
            tuple(sorted(getattr(self, "_member_keys", ()))),
            tuple((key, check.isChecked()) for key, check in getattr(self, "fields", {}).items()),
            tuple(getattr(self, name).isChecked() for name in ("overwrite", "confirm", "confirm_rules", "confirm_observation")
                if hasattr(self, name)),
            self._history_attention)

    def _hold_history_return(self, attempt, message):
        self._history_attention = True
        if self._task is None:
            self._task = attempt.task
        self.status.setText(message)
        self.update_actions()
        self.cancel.setEnabled(False)
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self.progress.setFormat("Review required")
        self.busyChanged.emit(True)

    def _decision_context(self):
        refs = [self, self.browser, self.jobs, self._task, self._history_consuming,
            getattr(self, '_comparison', None), getattr(self, '_observation', None),
            getattr(self, '_version', None), getattr(self, '_value_row', None)]
        refs.extend(getattr(self, '_rows', ()))
        refs.extend(getattr(self, '_selected', {}).values())
        values = [self._history_context(), self._closing, self._serial,
            *(getattr(self, n, None) for n in ('_loaded', '_member_offset', '_next_member',
                '_observation_offset', '_observation_next', '_value_offset', '_companion_offset'))]
        for tree in self.findChildren(QTreeWidget):
            refs.extend((tree, tree.currentItem()))
            rows = tuple(tree.topLevelItem(i) for i in range(tree.topLevelItemCount()))
            refs.extend(rows)
            values.append(tuple((r.checkState(0), r.isSelected()) for r in rows))
            for row in rows:
                for role in (Qt.UserRole, Qt.UserRole + 1):
                    data = row.data(0, role)
                    if isinstance(data, (str, int, float, bool, tuple, list, dict, type(None))):
                        values.append(data)
                    else:
                        refs.append(data)
        for check in self.findChildren(QCheckBox):
            refs.append(check)
            values.append(check.isChecked())
        return tuple(refs), tuple(values)

    def _decision_matches(self, context):
        if not isValid(self):return False
        current = self._decision_context()
        return (len(context[0]) == len(current[0])
            and all(a is b for a, b in zip(context[0], current[0])) and context[1] == current[1])

    @contextmanager
    def history_decision(self):
        if not isValid(self):
            yield False
            return
        if self._history_effecting:
            yield True
            return
        if (not isValid(self) or self._history_deciding or self.history_busy_task is not None
                or self._closing or self._history_attention):
            yield False
            return
        owner = self
        parent = self.parentWidget()
        while parent is not None:
            if hasattr(parent, '_workspace_context'):
                owner = parent
                break
            parent = parent.parentWidget()
        self._history_deciding = True
        routing = getattr(owner, '_history_routing', None)
        if routing is not None:owner._history_routing = True
        try:
            context = self._decision_context()
            workspace = owner._workspace_context() if owner is not self else None
            cached = tuple((panel, panel._decision_context())
                for panel in getattr(owner, '_panels', {}).values()
                if isinstance(panel, HistoryDomainPanel) and isValid(panel) and panel is not self)
            from .learning_help_search import close_learning_libraries
            if not close_learning_libraries(owner):
                if isValid(self):
                    self.status.setText('Finish or save independent reading, then choose this action again. Your history choices stay unchanged.')
                yield False
                return
            if not isValid(self) or not isValid(owner):
                yield False
                return
            matches = (self._decision_matches(context)
                and all(panel._decision_matches(before) for panel, before in cached)
                and (workspace is None or owner._workspace_matches(workspace)))
            if not matches:
                self.status.setText('Saved history changed while reading was settled. Review the current history and choose the action again.')
                yield False
                return
            self._history_effecting = True
            try:
                yield True
            finally:
                self._history_effecting = False
        finally:
            if routing is not None and isValid(owner):owner._history_routing = routing
            self._history_deciding = False

    def decide(self, callback, *args):
        with self.history_decision() as ready:
            if ready:
                return callback(*args)

    def choice_invalidating_toggled(self, checked):
        self.choice_toggled(checked, invalidate=True, check=self.sender())

    def choice_toggled(self, checked, *, invalidate=False, check=None):
        check = check if check is not None else self.sender()
        if self._history_effecting:
            self.invalidate() if invalidate else self.update_actions()
            return
        with QSignalBlocker(check):
            check.setChecked(not checked)
        with self.history_decision() as ready:
            if ready:
                with QSignalBlocker(check):
                    check.setChecked(checked)
                self.invalidate() if invalidate else self.update_actions()

    def launch(self, action, operation, consume, *, writes=False):
        if self._task is not None or self._closing or self._history_attention:
            return
        self._serial += 1
        serial = self._serial
        self._cancel_requested = False
        context = self._history_context()
        browser = self.browser
        provider_key = self._provider_key(browser)
        def work(job, cancelled):
            if self._provider_key(browser) != provider_key:
                raise RuntimeError("The original history provider scope changed before work started.")
            return operation(cancelled)
        def drained(attempt):
            receipt = attempt.receipt
            self._last_history_return = (serial, action, receipt)
            if self._task is not attempt.task:
                self._hold_history_return(attempt, "The original history result is retained; its task ownership changed. Do not repeat the action.")
                return
            if serial != self._serial or context != self._history_context():
                self._hold_history_return(attempt, "The history context changed. Its original result is retained; do not repeat the action.")
                return
            error = receipt['error']
            if not receipt['returned']:
                terminal = receipt.get('terminal', ('', ''))
                error = error or receipt.get('admission_error') or terminal[1] or "History work stopped without a result."
            if error is not None and (writes or action == "restore") and receipt['job'] is not None:
                self._hold_history_return(attempt, "The saved-history result is uncertain. Its original return is retained; review it before repeating the action.")
                return
            previous = self._history_consuming
            self._history_consuming = attempt
            self._task = None
            try:
                if error is not None:
                    self.status.setText(str(error) or type(error).__name__)
                elif attempt.stop_requested.is_set() and action != "restore" and not writes:
                    self.invalidate()
                    self.status.setText("Cancelled; no comparison was authorized.")
                else:
                    # Original result consumers retain their admitted internal
                    # follow-ons;they are not a new user command or proposal.
                    effecting = self._history_effecting
                    self._history_effecting = True
                    try:
                        consume(receipt['value'])
                    finally:
                        self._history_effecting = effecting
            except Exception as exc:
                receipt['presentation_error'] = exc
                self._hold_history_return(attempt, "The original history result is retained, but its display needs attention. Do not repeat the action.")
            finally:
                self._history_consuming = previous
                self.update_actions()
                self.busyChanged.emit(self.history_busy_task is not None)
        def notice(message):
            if attempt.settled and 'presentation_error' in attempt.receipt:
                self._hold_history_return(attempt, message)
            else:
                self.status.setText(message)
        try:
            attempt = HistoryTaskLifetime(self, self.jobs, "History: " + action, work, drained, notice)
        except Exception as exc:
            self.status.setText("History work could not be prepared: " + str(exc))
            return
        attempt.receipt.update(context=context, serial=serial, action=action, writes=writes, consume=consume)
        self._history_attempts.append(attempt)
        self._task = attempt.task
        self.status.setText("Working: " + action)
        self.progress.setRange(0, 0)
        self.cancel.setEnabled(True)
        self.update_actions()
        self.busyChanged.emit(True)
        attempt.start()

    def cancel_work(self):
        self._cancel_requested = True
        attempt = next((a for a in self._history_attempts if a.task is self._task), None)
        if attempt is not None:
            attempt.cancel()
        elif self._task is not None and self._task.job_id:
            self.jobs.cancel(self._task.job_id)

    def shutdown(self):
        self._closing = True
        self.cancel_work()
        self.update_actions()


class OrganizationHistoryPanel(HistoryDomainPanel):
    def __init__(self, browser, jobs, parent=None, *, select_initial_scope=False):
        super().__init__(jobs, parent)
        self.browser = browser
        self._cursor = None
        self._rows = []
        self._selected = {}
        self._comparison = None
        self._loaded = False
        self._rendering = False
        self._select_initial_scope = select_initial_scope
        self.body.addWidget(self.label(browser.scope_text))
        self.body.addWidget(self.label("Review the current and proposed locations before moving a complete image family. "
            "Later saved data is preserved."))
        controls = QHBoxLayout()
        self.reload_button = QPushButton("Reload History")
        self.reload_button.clicked.connect(lambda: self.load(reset=True))
        self.more = QPushButton("Load More")
        self.more.clicked.connect(lambda: self.load())
        controls.addWidget(self.reload_button)
        controls.addWidget(self.more)
        controls.addStretch(1)
        self.counts = self.label("No records loaded")
        controls.addWidget(self.counts)
        self.body.addLayout(controls)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(("Image / exact operation", "Recorded time", "Action", "Coverage / reason"))
        self.tree.header().setSectionResizeMode(QHeaderView.Stretch)
        self.tree.setUniformRowHeights(True)
        self.tree.setMinimumHeight(150)
        self.tree.itemChanged.connect(self.selected_changed)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(("Family member", "Recorded source image", "Current location", "Proposed location", "Data / boundary"))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().setVisible(False)
        split = QSplitter(Qt.Vertical)
        split.addWidget(self.tree)
        split.addWidget(self.table)
        split.setSizes([320, 280])
        self.table.hide()
        self.body.addWidget(split, 1)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setMaximumHeight(145)
        self.detail.hide()
        self.body.addWidget(self.detail)
        self.confirm = QCheckBox("I confirm the displayed complete families, destination roles and privacy boundary")
        self.confirm.toggled.connect(self.choice_toggled)
        self.confirm.hide()
        self.body.addWidget(self.confirm)
        actions = QHBoxLayout()
        self.clear = QPushButton("Clear Selected Operations")
        self.clear.clicked.connect(self.clear_selection)
        self.compare_button = QPushButton("Compare Selected Operations")
        self.compare_button.clicked.connect(self.compare)
        self.apply_button = QPushButton()
        self.apply_button.setProperty("primary", True)
        self.apply_button.clicked.connect(self.apply)
        close = QPushButton("Close")
        close.clicked.connect(self.closeRequested)
        actions.addWidget(self.clear)
        actions.addStretch(1)
        actions.addWidget(self.compare_button)
        actions.addWidget(close)
        actions.addWidget(self.apply_button)
        self.body.addLayout(actions)
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
        self.update_actions()

    def activate(self):
        if not self._loaded:
            self.load(reset=True)

    def invalidate(self):
        self._comparison = None
        self.browser.invalidate()
        self.table.setRowCount(0)
        self.table.hide()
        self.detail.clear()
        self.detail.hide()
        self.confirm.setChecked(False)
        self.confirm.hide()
        self.update_actions()

    @history_decision
    def clear_selection(self):
        self._selected.clear()
        self.invalidate()
        self.render()
        self.status.setText(self._selection_guidance())

    @history_decision
    def load(self, *, reset=False):
        if self._task is not None or self._closing:
            return
        if reset:
            self._rows = []
            self._selected.clear()
            self._cursor = None
            self.invalidate()
            self.render()
        elif self._cursor is None:
            return
        browser, cursor = self.browser, self._cursor
        self.launch("browse organization", lambda cancelled: browser.page(cursor, cancelled=cancelled), self.loaded)

    def loaded(self, page):
        if self._select_initial_scope and not page.issues and page.next_cursor is None:
            selected = {row.member_id: row for row in page.rows if self._can_select(row)}
            if len(selected) == len(page.rows):
                self._selected = selected
        self._select_initial_scope = False
        self._loaded = True
        self._rows.extend(page.rows)
        self._cursor = page.next_cursor
        self.render()
        self.status.setText(" · ".join(page.issues) or self._selection_guidance())

    def _selection_guidance(self):
        if self._selected:
            return "Choose Compare Selected Operations to review the selected files."
        if any(self._can_select(row) for row in self._rows):
            return "Select the recorded operations you want to compare."
        if self._cursor is not None and len(self._rows) < 2000:
            return "Choose Load More to see more recorded operations."
        if self._rows:
            return "The listed operations have no locations available to restore."
        return "No recorded organization operations in this scope."

    @staticmethod
    def _can_select(row):
        return bool(row.member_id and row.status != "reversed"
                    and row.coverage in {"native_relocation", "copy_recycle_provider", "recycle_provider"})

    def render(self):
        self._rendering = True
        self.tree.clear()
        for row in self._rows:
            name = row.current_path.name if row.current_path else row.member_id
            coverage = {"native_relocation": "Recorded image family", "copy_recycle_provider": "Copy with Recycle recovery",
                "copy_identity_unavailable": "Undo unavailable without saved copy history",
                "recycle_provider": "Recorded Recycle lifecycle"}.get(
                row.coverage, row.coverage.replace("_", " "))
            item = QTreeWidgetItem((name + " · " + row.operation_id[:12], row.timestamp,
                row.operation_kind.replace("_", " "), coverage + " · " + row.reason))
            item.setData(0, Qt.UserRole, row)
            item.setToolTip(0, "Operation: " + row.operation_id + "\nImage identity: " + row.member_id)
            item.setToolTip(3, coverage + "\n" + row.reason)
            if self._can_select(row):
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(0, Qt.Checked if self._selected.get(row.member_id) == row else Qt.Unchecked)
            self.tree.addTopLevelItem(item)
        self._rendering = False
        self.counts.setText(f"{len(self._rows):,} loaded · {len(self._selected):,} selected")

    def selected_changed(self, item, _column):
        if self._rendering:
            return
        row = item.data(0, Qt.UserRole)
        proposed = item.checkState(0)
        with QSignalBlocker(self.tree):
            item.setCheckState(0, Qt.Checked if self._selected.get(row.member_id) == row else Qt.Unchecked)
        with self.history_decision() as ready:
            if not ready:return
            with QSignalBlocker(self.tree):item.setCheckState(0, proposed)
            self._selected_changed_ready(item, row)

    def _selected_changed_ready(self, item, row):
        if item.checkState(0) == Qt.Checked:
            self._selected[row.member_id] = row
        elif self._selected.get(row.member_id) == row:
            self._selected.pop(row.member_id, None)
        self.invalidate()
        self.status.setText(self._selection_guidance())
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, self.render)

    @history_decision
    def compare(self):
        selections = tuple(self._selected.values())
        self.invalidate()
        browser = self.browser
        self.launch("compare organization", lambda cancelled: browser.preview(selections, cancelled=cancelled), self.compared)

    def compared(self, comparison):
        self._comparison = comparison
        undo_copies = self.undoing_copies()
        self.table.setRowCount(sum(len(preview.family) for preview in comparison.previews))
        details = []
        index = 0
        for row, preview in zip(comparison.selections, comparison.previews):
            details.append("Operation: " + row.operation_id)
            details.extend(preview.held)
            if preview.boundary_decision:
                message = preview.boundary_decision.message
                if (undo_copies and not preview.held and preview.boundary_decision.requires_explicit_confirmation
                        and "unclassified" in (preview.source_role, preview.destination_role)):
                    message = ("An unclassified location is involved. Its folder path does not establish Local Only storage. "
                               "Review the copied family and its Recycle destination before confirming.")
                details.append(f"{preview.source_role} → {preview.destination_role}: {message}")
            for member in preview.family:
                values = (member.current_path.name, str(row.original_path), str(member.current_path),
                    str(member.proposed_path), "Later saved data preserved" if member.newer_data else "Recorded family bytes preserved")
                for column, value in enumerate(values):
                    item = QTableWidgetItem(value[:500])
                    item.setToolTip(value)
                    self.table.setItem(index, column, item)
                details.append(str(member.current_path) + "\n  Current SHA-256: " + member.current_sha256)
                index += 1
        self.detail.setPlainText("\n".join(details)[:24000])
        self.table.setVisible(self.table.rowCount() > 0)
        self.detail.setVisible(bool(details))
        self.confirm.setChecked(False)
        self.confirm.setVisible(comparison.needs_confirmation)
        if not comparison.ready:
            self.status.setText("Some selected operations are held. Review the reasons before applying.")
        elif undo_copies:
            self.status.setText("Review the copied files and their Recycle destinations. The originals stay in place.")
        else:
            self.status.setText("Review every complete family and its destination before applying.")

    def undoing_copies(self):
        return (self.browser.domain_key == "organization" and self._comparison is not None
                and bool(self._comparison.selections)
                and all(row.operation_kind == "copy" for row in self._comparison.selections))

    @history_decision
    def apply(self):
        if self._comparison is None or not self._comparison.ready:
            return
        comparison = self._comparison
        confirmed = self.confirm.isChecked()
        self._comparison = None
        browser = self.browser
        self.launch("restore", lambda cancelled: browser.apply(comparison,
            boundary_confirmed=confirmed, cancelled=cancelled), self.restored)

    def restored(self, outcomes):
        self._comparison = None
        self.confirm.hide()
        self.table.hide()
        self.detail.setPlainText("\n".join(value.operation_id + ": " + value.status + ". " + value.message +
            ("\nNew operation: " + value.inverse_operation_id if value.inverse_operation_id else "") for value in outcomes))
        self.detail.setVisible(bool(outcomes))
        self.status.setText(" · ".join(f"{status}: {sum(row.status == status for row in outcomes)}"
            for status in dict.fromkeys(row.status for row in outcomes)) + ". Reload to inspect the new inverse operations.")
        self.restorationFinished.emit(outcomes)

    def update_actions(self, *_args):
        idle = self.history_busy_task is None and not self._closing
        for widget in (self.reload_button, self.tree, self.clear):
            widget.setEnabled(idle)
        has_more = self._cursor is not None and len(self._rows) < 2000
        if not has_more and self.more.hasFocus():
            self.tree.setFocus(Qt.OtherFocusReason)
        self.more.setVisible(has_more)
        self.more.setEnabled(idle and has_more)
        self.clear.setVisible(bool(self._selected))
        self.compare_button.setVisible(bool(self._selected))
        self.compare_button.setEnabled(idle and bool(self._selected))
        self.confirm.setEnabled(idle)
        copy_recovery = self.browser.domain_key != "recycle" and self.undoing_copies()
        self.confirm.setText("I confirm moving these copies to Recycle and the shown privacy boundary"
                             if copy_recovery else
                             "I confirm the displayed complete families, destination roles and privacy boundary")
        if self.browser.domain_key == "recycle":
            self.apply_button.setText("Apply Reviewed Locations")
        elif copy_recovery:
            self.apply_button.setText("Move Copies to Recycle")
        else:
            self.apply_button.setText("Restore Selected Locations")
        ready = self._comparison is not None and self._comparison.ready
        self.apply_button.setVisible(ready)
        self.apply_button.setEnabled(idle and ready
            and (not self._comparison.needs_confirmation or self.confirm.isChecked()))
        self.cancel.setVisible(not idle and not self._closing)
        self.progress.setVisible(not idle)
