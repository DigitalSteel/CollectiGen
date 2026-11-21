"""Shared exact-selection saved Image Knowledge comparison and restoration."""
from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager
from functools import wraps
import json
from shiboken6 import isValid

from PySide6.QtCore import Qt, QTimer, Signal, QSignalBlocker
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem, QPlainTextEdit,
    QProgressBar, QPushButton, QSplitter, QTabWidget, QTableWidget, QTableWidgetItem,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from core.history_browser import BrowserSelection
from core.image_knowledge_history import RestoreUnit, ImageKnowledgeHistory
from .components import ContextHelpButton, EmptyStatePanel, bind_status_footer, guard_scrollable_value_controls
from .help_content import section_help
from .modal_feedback import FeedbackEnabledDialog
from .history_task_lifetime import HistoryTaskLifetime


UNIT_LABELS = {"descriptions": "Descriptions and their decisions", "tags": "Tags and required tag state",
    "absence": "Confirmed absences", "exclusion": "Export exclusions", "characters": "Characters",
    "objects": "Objects", "contexts": "Contexts", "decisions": "Image decisions", "review": "Review status",
    "record": "Complete saved Image Knowledge", "record_absence": "Recorded absence of Image Knowledge"}
MAX_VISIBLE_RECORDS = 2000
MAX_VALUE_TEXT = 6000
FIELD_LABELS = {"plain_language": "Descriptions", "sdxl_tags": "Confirmed Tags",
    "confirmed_absent": "Confirmed absences", "export_excluded": "Export exclusions",
    "source": "Review evidence", "rejected_descriptions": "Rejected descriptions",
    "finding_decisions": "Finding decisions", "dismissed_findings": "Deferred findings",
    "locations": "Tag locations", "identity": "Tag identity", "absence": "Confirmed absences",
    "exclusion": "Export exclusions", "rejected": "Rejected Tags", "id": "ID"}


def comparison_label(unit):
    kind, _, key = unit.partition(":")
    labels = {**UNIT_LABELS, "descriptions": "Descriptions", "tags": "Tags",
        "characters": "Characters", "contexts": "Image contexts"}
    label = labels.get(kind, kind.replace("_", " ").capitalize())
    return label + (": " + key if key else "")


def comparison_value_text(raw, unit):
    """Bounded display only; exact serialized values stay on the comparison row."""
    try:
        value = json.loads(raw)
    except (ValueError, TypeError, RecursionError):
        return "Unavailable display; inspect exact saved data."
    kind = unit.partition(":")[0]
    remaining = 120
    def text(value, depth=0):
        nonlocal remaining
        remaining -= 1
        if remaining < 0 or depth > 5:
            return "… (more in exact saved data)"
        if value is None: return "None"
        if isinstance(value, bool): return "Yes" if value else "No"
        if isinstance(value, str): return value[:MAX_VALUE_TEXT] or "Empty text"
        if isinstance(value, dict):
            if not value: return "No fields"
            parts = []
            for key, child in value.items():
                if remaining <= 0:
                    parts.append("… (more in exact saved data)"); break
                label = FIELD_LABELS.get(key, key.replace("_", " ").capitalize())
                parts.append(label + ": " + text(child, depth + 1))
            return "\n".join(parts)[:MAX_VALUE_TEXT]
        if isinstance(value, list):
            if not value: return "No entries"
            parts = []
            for child in value:
                if remaining <= 0:
                    parts.append("… (more in exact saved data)"); break
                parts.append(text(child, depth + 1))
            return "\n".join(parts)[:MAX_VALUE_TEXT]
        return str(value)
    if kind == "descriptions" and isinstance(value, dict):
        result = text(value["plain_language"]) if "plain_language" in value else "Missing (not recorded)"
        other = {key: child for key, child in value.items() if key != "plain_language"}
        if other: result += "\n" + text(other)
    elif kind == "review" and isinstance(value, list) and len(value) == 2 and isinstance(value[0], bool):
        result = text(value[1]) if value[0] else "Missing (not recorded)"
    elif value is None and kind in {"record", "record_absence", "characters", "objects", "contexts"}:
        result = "No saved Image Knowledge (record absent)" if kind in {"record", "record_absence"} else "Missing (not recorded)"
    else:
        result = text(value)
    return result[:MAX_VALUE_TEXT] + ("\n… (more in exact saved data)" if len(result) >= MAX_VALUE_TEXT else "")


@dataclass(frozen=True)
class _Delivery:
    serial: int
    action: str
    value: object = None
    error: str = ""


def _history_reading_action(method):
    @wraps(method)
    def guarded(self, *args, **kwargs):
        with self._history_intent() as ready:
            if ready:
                return method(self, *args, **kwargs)
    return guarded


class HistoryVersionsDialog(FeedbackEnabledDialog):
    feedback_workflow = "History & Versions"
    restorationFinished = Signal(object)
    busyChanged = Signal(bool)

    def __init__(self, browser, jobs, parent=None, *, recovery_handler=None, close_callback=None):
        super().__init__(parent)
        self.browser, self.jobs = browser, jobs
        self.recovery_handler = recovery_handler
        self._close_callback = close_callback
        self._reported_busy = False
        self._task = None
        self._history_completing = False
        self._history_delivered = False
        self._history_intending = False
        self._history_attempts = []
        self._history_attention = False
        self._last_history_return = None
        self._serial = 0
        self._closing = False
        self._cancel_requested = False
        self._cursor = None
        self._records = []
        self._states = []
        self._selected = {}
        self._comparison = None
        self._choices = {}
        self._choice_rows = []
        self._rendering = False
        self._choice_reviewed = False
        self._index_image = None
        self._metadata_complete = False
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.timeout.connect(self.render_records)
        self.setWindowTitle("History & Versions")
        self.resize(1520, 920)
        self.setModal(False)
        layout = QVBoxLayout(self)
        self.scope = self._label(f"{len(browser.members):,} exact selected images · Saved Image Knowledge only" +
            (f" · Fixed operation: {browser.operation_target}" if browser.operation_target else ""))
        heading = QHBoxLayout()
        heading.addWidget(self.scope, 1)
        self.help_button = ContextHelpButton("Image Knowledge History & Versions",
            section_help("image-knowledge-history"), self,
            learning_context="image-knowledge-history", focus_scope=self)
        heading.addWidget(self.help_button)
        layout.addLayout(heading)
        layout.addWidget(self._label("Browse recorded changes, select one target per image, and compare the data before restoring. Pixels, TXT, embedded Metadata, global knowledge and frozen training packages are outside this restoration."))

        controls = QHBoxLayout()
        self.refresh = QPushButton("Reload History")
        self.refresh.clicked.connect(lambda: self.load_page(reset=True))
        controls.addWidget(self.refresh)
        self.next_page = QPushButton("Load More")
        self.next_page.clicked.connect(lambda: self.load_page())
        controls.addWidget(self.next_page)
        self.index_button = QPushButton("Update Selected History List")
        self.index_button.setToolTip("Refresh one bounded portion of the existing history index. No versions are restored or repaired.")
        self.index_button.clicked.connect(self.update_index)
        controls.addWidget(self.index_button)
        self.recovery_button = QPushButton("Open Selected Image Recovery…")
        self.recovery_button.clicked.connect(self.open_recovery)
        self.recovery_button.setVisible(recovery_handler is not None)
        controls.addWidget(self.recovery_button)
        controls.addStretch(1)
        self.counts = self._label("Not loaded")
        controls.addWidget(self.counts)
        layout.addLayout(controls)

        self.tabs = QTabWidget()
        self.changes = self._tree(("Change / selected image", "Recorded time", "Origin / producer", "Reason / coverage"))
        self.tabs.addTab(self.changes, "Changes")
        version_page = QWidget()
        version_layout = QVBoxLayout(version_page)
        version_layout.setContentsMargins(0, 0, 0, 0)
        self.image_filter = QComboBox()
        self.image_filter.setAccessibleName("Selected image versions")
        self.image_filter.addItem("All selected images", None)
        for member in browser.members:
            self.image_filter.addItem(str(member.image), member.image)
        version_layout.addWidget(self.image_filter)
        self.versions = self._tree(("Image / version", "Recorded time", "Origin / producer", "Recorded coverage"))
        version_layout.addWidget(self.versions)
        self.tabs.addTab(version_page, "Versions")
        self.empty = EmptyStatePanel("Load history for the fixed image selection. No new history will be registered.", "History not loaded", minimum_height=90)
        self.browse_split = QSplitter(Qt.Vertical)
        browse = QWidget()
        browse_layout = QVBoxLayout(browse)
        browse_layout.setContentsMargins(0, 0, 0, 0)
        browse_layout.addWidget(self.tabs)
        browse_layout.addWidget(self.empty)
        self.browse_split.addWidget(browse)

        compare_panel = QWidget()
        compare_layout = QVBoxLayout(compare_panel)
        compare_layout.setContentsMargins(0, 0, 0, 0)
        select_row = QHBoxLayout()
        self.units = QComboBox()
        self.units.setAccessibleName("Data category to compare")
        for key, label in UNIT_LABELS.items():
            self.units.addItem(label, key)
        select_row.addWidget(QLabel("Data to compare"))
        select_row.addWidget(self.units)
        self.companions = QPushButton("Select Additional Categories…")
        self.companions.clicked.connect(self.toggle_categories)
        select_row.addWidget(self.companions)
        self.compare_button = QPushButton("Compare Selected Data")
        self.compare_button.clicked.connect(self.compare)
        select_row.addStretch(1)
        select_row.addWidget(self.compare_button)
        compare_layout.addLayout(select_row)
        self.additional = QListWidget()
        self.additional.setAccessibleName("Additional restore categories and dependencies")
        self.additional.setMaximumHeight(130)
        for key, label in UNIT_LABELS.items():
            if key in {"record", "record_absence"}: continue
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, key)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            self.additional.addItem(item)
        self.additional.hide()
        compare_layout.addWidget(self.additional)
        self.comparison = QTableWidget(0, 7)
        self.comparison.setAccessibleName("Historical current and proposed saved data")
        self.comparison.setHorizontalHeaderLabels(("Image", "Data unit", "Change / dependencies", "Historical", "Current", "Proposed", "Your choice"))
        self.comparison.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.comparison.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.comparison.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.comparison.verticalHeader().setVisible(False)
        self.comparison.itemSelectionChanged.connect(self.show_detail)
        compare_layout.addWidget(self.comparison, 1)
        self.exact_data = QCheckBox("Show exact saved data (advanced)")
        self.exact_data.setToolTip("Show the original serialized comparison, including unknown fields. This does not change restoration choices.")
        self.exact_data.toggled.connect(self.show_detail)
        compare_layout.addWidget(self.exact_data)
        self.detail = QPlainTextEdit()
        self.detail.setAccessibleName("Selected data comparison details")
        self.detail.setReadOnly(True)
        self.detail.setMaximumHeight(140)
        self.detail.setPlaceholderText("Select a comparison row to read its values. Exact saved data is available above.")
        compare_layout.addWidget(self.detail)
        choose = QHBoxLayout()
        self.keep = QPushButton("Keep Current for Selected Rows")
        self.historical = QPushButton("Use Historical for Selected Rows")
        self.keep.clicked.connect(lambda: self.choose_rows("current"))
        self.historical.clicked.connect(lambda: self.choose_rows("historical"))
        choose.addWidget(self.keep)
        choose.addWidget(self.historical)
        choose.addStretch(1)
        self.review_choices = QPushButton("Review Proposed Changes")
        self.review_choices.clicked.connect(self.review)
        choose.addWidget(self.review_choices)
        compare_layout.addLayout(choose)
        self.browse_split.addWidget(compare_panel)
        self.browse_split.setSizes([350, 400])
        layout.addWidget(self.browse_split, 1)

        self.status = self._label("History has not loaded yet.")
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        self.cancel = QPushButton("Cancel")
        self.cancel.clicked.connect(self.cancel_work)
        self.cancel.hide()
        layout.addWidget(self.status)
        layout.addWidget(self.progress)
        actions = QHBoxLayout()
        actions.addWidget(self.cancel)
        self.clear_selection = QPushButton("Clear Selected Targets")
        self.clear_selection.clicked.connect(self.clear_targets)
        actions.addWidget(self.clear_selection)
        actions.addStretch(1)
        close = QDialogButtonBox(QDialogButtonBox.Close)
        close.rejected.connect(self.reject)
        actions.addWidget(close)
        self.apply_button = QPushButton("Restore Selected Data")
        self.apply_button.setProperty("primary", True)
        self.apply_button.clicked.connect(self.apply)
        actions.addWidget(self.apply_button)
        layout.addLayout(actions)
        bind_status_footer(self, self.status, self.progress, self.cancel, title="History & Versions")
        self.changes.itemChanged.connect(self.target_changed)
        self.versions.itemChanged.connect(self.target_changed)
        self.changes.itemSelectionChanged.connect(self.index_selection)
        self.versions.itemSelectionChanged.connect(self.index_selection)
        self._history_selector_values = {name: getattr(self, name).currentIndex()
            for name in ("units", "image_filter", "tabs")}
        self._history_additional_states = {self.additional.item(i).data(Qt.UserRole): self.additional.item(i).checkState()
            for i in range(self.additional.count())}
        self.units.currentIndexChanged.connect(lambda: self._history_selector_changed("units"))
        self.additional.itemChanged.connect(self._history_additional_changed)
        self.image_filter.currentIndexChanged.connect(lambda: self._history_selector_changed("image_filter"))
        self.tabs.currentChanged.connect(lambda: self._history_selector_changed("tabs"))
        guard_scrollable_value_controls(self)
        for button in self.findChildren(QPushButton): button.setAutoDefault(False)
        self.update_actions()
        QTimer.singleShot(0, lambda: self.load_page(reset=True))

    def _history_reading_context(self):
        return dict(refs=(self.browser, self.jobs, self.recovery_handler, self._close_callback,
            self._comparison, self._task, self.tabs.currentWidget()),
            records=tuple(self._records), rows=tuple(self._choice_rows),
            values=(self._serial, self._closing, self._history_attention, self._choice_reviewed,
                self._history_delivered, self._history_completing,
                self._cursor, self._index_image, tuple(self._selected.items()),
                tuple((key, tuple(value.items())) for key, value in self._choices.items()),
                self.tabs.currentIndex(), self.image_filter.currentIndex(), self.units.currentIndex(),
                tuple(self.image_filter.itemData(i) for i in range(self.image_filter.count())),
                tuple(self.units.itemData(i) for i in range(self.units.count())),
                tuple((self.additional.item(i).data(Qt.UserRole), self.additional.item(i).checkState())
                    for i in range(self.additional.count())),
                tuple((item.row(), item.column()) for item in self.comparison.selectedItems())))

    @contextmanager
    def _history_reading_boundary(self):
        owner = self
        parent = self.parentWidget()
        while parent is not None:
            if hasattr(parent, '_workspace_context'):
                owner = parent
                break
            parent = parent.parentWidget()
        routing = getattr(owner, '_history_routing', None)
        if routing is not None:owner._history_routing = True
        try:
            context = owner._workspace_context() if owner is not self else None
            from .learning_help_search import close_learning_libraries
            if not close_learning_libraries(owner):
                if isValid(self):
                    self.status.setText("Finish or save independent reading, then choose this action again. No history choice or action was changed.")
                yield False
                return
            ready = (isValid(self) and isValid(owner)
                and (context is None or owner._workspace_matches(context)))
            if not ready and isValid(self):
                self.status.setText("History changed while reading was settled. Review the current scope and choices, then choose this action again.")
            yield ready
        finally:
            if routing is not None and isValid(owner):owner._history_routing = routing

    @contextmanager
    def _history_intent(self):
        if (not isValid(self) or self._task is not None or self._closing or self._history_attention
                or self._history_intending or self._history_completing or self._history_delivered):
            yield False
            return
        self._history_intending = True
        try:
            context = self._history_reading_context()
            with self._history_reading_boundary() as ready:
                if not ready:
                    yield False
                    return
                current = self._history_reading_context()
                matches = (all(a is b for a, b in zip(context['refs'], current['refs']))
                    and context['values'] == current['values']
                    and len(context['records']) == len(current['records'])
                    and all(a is b for a, b in zip(context['records'], current['records']))
                    and len(context['rows']) == len(current['rows'])
                    and all(a is b for a, b in zip(context['rows'], current['rows'])))
                if not matches:
                    self.status.setText("History changed while reading was settled. Review the current scope and choices, then choose this action again.")
                yield matches
        finally:
            self._history_intending = False

    def _history_selector_changed(self, name):
        control = getattr(self, name)
        requested = control.currentIndex()
        identity = control.widget(requested) if name == "tabs" else control.itemData(requested)
        with QSignalBlocker(control):
            control.setCurrentIndex(self._history_selector_values[name])
        with self._history_intent() as ready:
            if not ready:return
            current = control.widget(requested) if name == "tabs" else control.itemData(requested)
            if current != identity:return
            with QSignalBlocker(control):control.setCurrentIndex(requested)
            self._history_selector_values[name] = requested
            if name == "units":self.invalidate_comparison()
            else:self._load_page_ready(reset=True)

    def _history_additional_changed(self, item):
        key, requested = item.data(Qt.UserRole), item.checkState()
        with QSignalBlocker(self.additional):item.setCheckState(self._history_additional_states[key])
        with self._history_intent() as ready:
            if not ready or not isValid(item) or item.data(Qt.UserRole) != key:return
            with QSignalBlocker(self.additional):item.setCheckState(requested)
            self._history_additional_states[key] = requested
            self.invalidate_comparison()

    @staticmethod
    def _label(text):
        label = QLabel(text)
        label.setTextFormat(Qt.PlainText)
        label.setWordWrap(True)
        return label

    @staticmethod
    def _tree(headers):
        tree = QTreeWidget()
        tree.setHeaderLabels(headers)
        tree.setUniformRowHeights(True)
        tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        tree.header().setSectionResizeMode(QHeaderView.Stretch)
        tree.setMinimumHeight(130)
        return tree

    def _launch(self, action, operation, *, _predecessor=None):
        if self._closing or self._history_attention: return
        if _predecessor is not None:
            previous = next((a for a in self._history_attempts if a.task is _predecessor), None)
            if (action != "review choices" or self._task is not _predecessor
                    or previous is None or not previous.settled
                    or previous.receipt['action'] != "compare"
                    or not previous.scope.physically_drained()):return
        elif self._task is not None:return
        self._serial += 1
        serial = self._serial
        self._cancel_requested = False
        context=(self.browser,self.jobs,self.recovery_handler,self._close_callback,
            self._comparison,tuple(self._selected.items()),tuple((k,tuple(v.items())) for k,v in self._choices.items()))
        def drained(attempt):
            if self._task is not attempt.task:return
            receipt=attempt.receipt
            self._last_history_return=(serial,action,receipt)
            current=(self.browser,self.jobs,self.recovery_handler,self._close_callback,
                self._comparison,tuple(self._selected.items()),tuple((k,tuple(v.items())) for k,v in self._choices.items()))
            if (serial!=self._serial or not all(a is b for a,b in zip(current[:5],context[:5]))
                    or current[5:]!=context[5:]):
                self._hold_history_return("The history context changed. Its original result is retained; do not repeat the action.")
                return
            error=receipt['error']
            if not receipt['returned']:
                terminal=receipt.get('terminal',('',""))
                error=error or receipt.get('admission_error') or terminal[1] or (
                    "Stopped before this history action started." if terminal[0]=="cancelled" and receipt['job'] is None
                    else "History work returned no result.")
            message=(str(error) or type(error).__name__) if error is not None else ""
            delivery=_Delivery(serial,action,receipt['value'],message)
            if message and action=="restore" and receipt['job'] is not None:
                self._hold_history_return("The restoration result is uncertain. Its original return is retained; review the exact history before repeating it.")
                return
            try:self._finish(attempt.task,delivery)
            except Exception as exc:
                receipt['presentation_error']=exc
                self._hold_history_return("The original history result is retained, but its display needs attention. Do not repeat the action.")
        def notice(message):
            if attempt.settled and 'presentation_error' in attempt.receipt:self._hold_history_return(message)
            else:self.status.setText(message)
        try:
            attempt=HistoryTaskLifetime(self,self.jobs,"History: "+action,
                lambda job,cancelled:operation(cancelled),drained,notice)
        except Exception as exc:
            self.status.setText("History work could not be prepared: "+str(exc));return
        attempt.receipt.update(context=context,serial=serial,action=action)
        self._history_attempts.append(attempt);self._task=attempt.task
        self.status.setText("Working: " + action)
        self.update_actions()
        attempt.start()

    def _hold_history_return(self,message):
        self._history_attention=True
        self.status.setText(message);self.update_actions()
        self.progress.setRange(0,1);self.progress.setValue(1);self.progress.setFormat("Review required")

    def _finish(self, task, delivery, error=""):
        if self._task is not task: return
        attempt=next((a for a in self._history_attempts if a.task is task),None)
        if attempt is None or not attempt.settled or not attempt.scope.physically_drained():return
        if isinstance(delivery, _Delivery) and delivery.serial == self._serial:
            if delivery.error: self.status.setText(delivery.error)
            elif self._cancel_requested and delivery.action != "restore":
                self.status.setText("Cancelled; no new comparison was authorized.")
            elif delivery.action == "browse": self.loaded(delivery.value)
            elif delivery.action == "compare":
                self._comparison = delivery.value
                self._choices = {}
                self.render_comparison(_predecessor=task)
            elif delivery.action == "review choices":
                self.render_choice_review(delivery.value)
            elif delivery.action == "restore":
                counts = {}
                for outcome in delivery.value: counts[outcome.status] = counts.get(outcome.status, 0) + 1
                self.status.setText(" · ".join(f"{key}: {value}" for key, value in counts.items()) + ". Each image is a separate transaction; reload to inspect the new versions.")
                self.detail.setPlainText("\n".join(f"{row.image.name}: {row.status}. {row.message}" for row in delivery.value))
                self._comparison = None
                self._choice_reviewed = False
                self.restorationFinished.emit(delivery.value)
            elif delivery.action == "update index":
                self.status.setText("Index is ready. Reload History." if delivery.value else "Index update is incomplete. Run another bounded update for this selected image.")
        else: self.status.setText(error or "A stale result was ignored.")
        # A drained Compare can transfer custody directly to its choice review.
        # Its older consumer must never clear the replacement task.
        if self._task is task:self._task = None
        if not isValid(self):return
        self.update_actions()
        if self._closing: super().reject()

    @_history_reading_action
    def load_page(self, *, reset=False):
        self._load_page_ready(reset=reset)

    def _load_page_ready(self, *, reset=False):
        if self._task is not None or self._closing: return
        if reset:
            self._records, self._states = [], []
            self._cursor = None
            self.invalidate_comparison()
        elif self._cursor is None: return
        if len(self._records) + len(self._states) >= MAX_VISIBLE_RECORDS:
            self.status.setText("This view reached 2000 records. Choose one image in Versions to narrow the page; selected targets stay explicit.")
            return
        cursor = self._cursor
        image = self.image_filter.currentData() if self.tabs.currentIndex() == 1 else None
        browser=self.browser
        self._launch("browse", lambda cancelled: browser.page(cursor, image=image, cancelled=cancelled))

    def loaded(self, page):
        self._records.extend(page.versions)
        self._states.extend(page.states)
        self._cursor = page.next_cursor
        self._metadata_complete = page.complete and not any(state.status not in {"no_record", "not_recorded"} for state in self._states)
        self.render_records()
        self.empty.setVisible(not self._records)
        self.empty.setTitle("No versions loaded" if self._states else "No recorded versions")
        self.empty.setText("Review the per-image states above. Opening history never registers missing records." if self._states else "No committed versions were recorded for this scope.")
        self.status.setText("All matching selected-image metadata loaded." if self._metadata_complete else
            "Partial metadata page. Load More to see remaining versions and selected operation members." if self._cursor else
            "Some selected images are held or not loaded. Review their states; operation membership remains partial.")

    def render_records(self):
        self._rendering = True
        self.changes.clear(); self.versions.clear()
        groups, members = {}, set()
        for row in self._records:
            version = row.version
            timestamp = version.source_timestamp or version.committed_at or version.observed_at or "Not recorded"
            producer = " / ".join(value for value in (version.origin, version.producer) if value) or "Not recorded"
            coverage = ", ".join(version.coverage) or "Not recorded"
            item = QTreeWidgetItem([row.image.name + " · " + version.version_id[:10], timestamp, producer, coverage])
            selection = BrowserSelection(row.image, version_id=version.version_id)
            supported = bool(ImageKnowledgeHistory.restore_capabilities(version))
            self._add_target(item, selection, supported=supported)
            if not supported: item.setText(3, "Unsupported saved schema or restoration coverage; retained read-only")
            item.setToolTip(0, str(row.image) + "\nVersion: " + version.version_id)
            self.versions.addTopLevelItem(item)
            key = (version.scope_key, version.operation_id)
            if key not in groups:
                group = QTreeWidgetItem([version.operation_kind or version.operation_id or "Operation not recorded", timestamp, producer, version.reason or "Reason not recorded"])
                group.setFlags(group.flags() & ~Qt.ItemIsUserCheckable)
                group.setToolTip(0, "Operation: " + version.operation_id + "\nMembers are limited to the fixed image selection and loaded metadata pages.")
                self.changes.addTopLevelItem(group)
                groups[key] = group
            member_key = (key, row.image)
            if member_key not in members:
                members.add(member_key)
                child = QTreeWidgetItem([row.image.name, timestamp, producer, coverage])
                self._add_target(child, BrowserSelection(row.image, operation_id=version.operation_id), supported=supported)
                if not supported: child.setText(3, "Unsupported saved schema or restoration coverage; retained read-only")
                groups[key].addChild(child)
        for state in self._states:
            for tree in (self.changes, self.versions):
                item = QTreeWidgetItem([state.image.name, state.status.replace("_", " ").title(), "", state.message])
                item.setFlags(item.flags() & ~Qt.ItemIsUserCheckable)
                item.setData(0, Qt.UserRole + 1, state.image)
                item.setToolTip(3, state.message)
                tree.addTopLevelItem(item)
        self.changes.expandAll()
        self._rendering = False
        self.counts.setText(f"{len(self._records):,} versions loaded · {len(self._selected):,} exact targets selected · " + ("Loaded scope complete" if self._metadata_complete else "Partial scope"))

    def _add_target(self, item, selection, *, supported=True):
        item.setData(0, Qt.UserRole, selection)
        item.setData(0, Qt.UserRole + 1, selection.image)
        item.setFlags(item.flags() & ~Qt.ItemIsUserCheckable)
        if not supported or self.browser.operation_target and selection.operation_id != self.browser.operation_target:
            return
        item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
        item.setCheckState(0, Qt.Checked if self._selected.get(str(selection.image)) == selection else Qt.Unchecked)

    def target_changed(self, item, column):
        if self._rendering: return
        selection = item.data(0, Qt.UserRole)
        if selection is None: return
        key = str(selection.image)
        requested = item.checkState(0)
        tree = item.treeWidget()
        with QSignalBlocker(tree):
            item.setCheckState(0, Qt.Checked if self._selected.get(key) == selection else Qt.Unchecked)
        with self._history_intent() as ready:
            if not ready or not isValid(item) or item.data(0, Qt.UserRole) != selection:return
            with QSignalBlocker(tree):item.setCheckState(0, requested)
            if requested == Qt.Checked:self._selected[key] = selection
            elif self._selected.get(key) == selection:self._selected.pop(key, None)
            self.invalidate_comparison()
            # Do not destroy an item while Qt is delivering its change signal.
            self._render_timer.start(0)

    @_history_reading_action
    def clear_targets(self):
        self._selected.clear()
        self.invalidate_comparison()
        self.render_records()

    @_history_reading_action
    def toggle_categories(self):
        self.additional.setVisible(self.additional.isHidden())

    def selected_units(self):
        primary = self.units.currentData()
        if primary in {"record", "record_absence"}: return (RestoreUnit(primary),)
        keys = [primary] + [self.additional.item(index).data(Qt.UserRole) for index in range(self.additional.count()) if self.additional.item(index).checkState() == Qt.Checked]
        return tuple(RestoreUnit(key) for key in dict.fromkeys(keys))

    def invalidate_comparison(self, *args):
        self._comparison = None
        self._choices = {}
        self._choice_rows = []
        self._choice_reviewed = False
        self.comparison.setRowCount(0)
        self.detail.clear()
        self.update_actions()

    @_history_reading_action
    def compare(self):
        units = self.selected_units()
        selections = tuple(BrowserSelection(item.image, item.version_id, item.operation_id, units) for item in self._selected.values())
        self.invalidate_comparison()
        browser=self.browser
        self._launch("compare", lambda cancelled: browser.preview(selections, cancelled=cancelled))

    def render_comparison(self, *, _predecessor=None):
        # Choice-aware values are resolved by the shared typed core, not Qt.
        self._choice_reviewed = False
        browser = self.browser
        comparison = self._comparison
        choices = {key: dict(value) for key, value in self._choices.items()}
        self._launch("review choices", lambda cancelled: browser.review_choices(comparison, choices=choices, cancelled=cancelled),
            _predecessor=_predecessor)

    def render_choice_review(self, review):
        self._choice_rows = list(review.rows)
        self.comparison.setRowCount(len(self._choice_rows))
        self._rendering = True
        for index, row in enumerate(self._choice_rows):
            label = comparison_label(row.label)
            values = [row.image.name, label, row.status, *(comparison_value_text(value, row.label) for value in (row.historical, row.current, row.proposed))]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value[:350])
                item.setToolTip(value[:4000])
                self.comparison.setItem(index, column, item)
            combo = QComboBox()
            combo.setAccessibleName("Restore choice for " + label + " on " + row.image.name)
            for text, value in (("Choose…", ""), ("Keep current", "current"), ("Use historical", "historical")):
                combo.addItem(text, value)
            combo.setCurrentIndex(max(0, combo.findData(self._choices.get(str(row.image), {}).get(row.choice_key, ""))))
            combo.setEnabled(row.changed)
            combo.currentIndexChanged.connect(lambda _, r=row, c=combo: self.choice_changed(r, c.currentData()))
            self.comparison.setCellWidget(index, 6, combo)
        self._rendering = False
        self._choice_reviewed = bool(review.ready)
        self.status.setText(review.message)
        self.show_detail()
        self.update_actions()

    def choice_changed(self, row, value):
        if self._rendering: return
        index = next((i for i, candidate in enumerate(self._choice_rows) if candidate is row), None)
        if index is None:return
        combo = self.comparison.cellWidget(index, 6)
        previous = self._choices.get(str(row.image), {}).get(row.choice_key, "")
        with QSignalBlocker(combo):combo.setCurrentIndex(combo.findData(previous))
        with self._history_intent() as ready:
            if not ready:return
            with QSignalBlocker(combo):combo.setCurrentIndex(combo.findData(value))
            self._set_choice_ready(row, value)

    def _set_choice_ready(self, row, value):
        self._choices.setdefault(str(row.image), {})[row.choice_key] = value
        self._choice_reviewed = False
        self.status.setText("Choices changed. Review Proposed Changes to recompute the exact result and dependency checks.")
        self.update_actions()

    @_history_reading_action
    def choose_rows(self, choice):
        for index in {item.row() for item in self.comparison.selectedItems()}:
            combo = self.comparison.cellWidget(index, 6)
            if combo.isEnabled():
                with QSignalBlocker(combo):combo.setCurrentIndex(combo.findData(choice))
                self._set_choice_ready(self._choice_rows[index], choice)

    @_history_reading_action
    def review(self):
        browser=self.browser;comparison=self._comparison;choices={key:dict(value) for key,value in self._choices.items()}
        self._launch("review choices", lambda cancelled: browser.review_choices(comparison, choices=choices, cancelled=cancelled))

    def show_detail(self):
        index = self.comparison.currentRow()
        if 0 <= index < len(self._choice_rows):
            row = self._choice_rows[index]
            values = (row.historical, row.current, row.proposed)
            if not self.exact_data.isChecked():
                values = tuple(comparison_value_text(value, row.label) for value in values)
            self.detail.setPlainText(f"{row.image}\n{comparison_label(row.label)}: {row.status}\nHistorical:\n{values[0]}\nCurrent:\n{values[1]}\nProposed:\n{values[2]}")

    @_history_reading_action
    def apply(self):
        if not self._choice_reviewed or self._comparison is None: return
        comparison, choices = self._comparison, {key: dict(value) for key, value in self._choices.items()}
        self._choice_reviewed = False
        browser=self.browser
        self._launch("restore", lambda cancelled: browser.apply(comparison, choices=choices, cancelled=cancelled))

    def index_selection(self):
        tree = self.changes if self.tabs.currentIndex() == 0 else self.versions
        selected = tree.selectedItems()
        self._index_image = selected[0].data(0, Qt.UserRole + 1) if len(selected) == 1 else None
        self.update_actions()

    @_history_reading_action
    def update_index(self):
        image = self._index_image
        browser=self.browser
        if image is not None: self._launch("update index", lambda cancelled: browser.update_index(image, cancelled=cancelled))

    @_history_reading_action
    def open_recovery(self):
        if self._task is None and self.recovery_handler is not None and self._index_image is not None:
            self.recovery_handler(self._index_image)

    def update_actions(self):
        idle = self._task is None and not self._closing
        busy = self._task is not None
        if busy != self._reported_busy:
            self._reported_busy = busy
            self.busyChanged.emit(busy)
        for control in (self.refresh, self.tabs, self.units, self.additional, self.companions, self.clear_selection): control.setEnabled(idle)
        self.next_page.setEnabled(idle and self._cursor is not None and len(self._records) + len(self._states) < MAX_VISIBLE_RECORDS)
        self.index_button.setEnabled(idle and self._index_image is not None)
        self.index_button.setVisible(any(state.status == "not_loaded" for state in self._states))
        self.recovery_button.setVisible(self.recovery_handler is not None and any(state.status == "needs_recovery" for state in self._states))
        self.recovery_button.setEnabled(idle and self.recovery_handler is not None and
            any(state.image == self._index_image and state.status == "needs_recovery" for state in self._states))
        self.compare_button.setEnabled(idle and bool(self._selected))
        for control in (self.comparison, self.keep, self.historical, self.review_choices): control.setEnabled(idle and self._comparison is not None)
        self.apply_button.setEnabled(idle and self._choice_reviewed and self._comparison is not None)
        self.apply_button.setText("Restore Complete Version" if self.units.currentData() == "record" else "Restore Recorded Absence" if self.units.currentData() == "record_absence" else "Restore Selected Data")
        self.cancel.setVisible(not idle and not self._closing)
        self.cancel.setEnabled(busy and not self._history_attention and not self._cancel_requested)
        self.progress.setVisible(not idle)

    def cancel_work(self):
        self._cancel_requested = True
        if self._task is not None:
            attempt=next((a for a in self._history_attempts if a.task is self._task),None)
            if attempt is not None:attempt.cancel()
            elif self._task.job_id:self.jobs.cancel(self._task.job_id)

    def reject(self):
        if self._history_intending:return
        if self._close_callback is not None and not self._closing:
            self._close_callback()
            return
        self._closing = True
        if self._task is not None:
            self.cancel_work()
            self.update_actions()
            return
        super().reject()

    def closeEvent(self, event):
        event.ignore()
        self.reject()

    def done(self, result):
        if (not isValid(self) or self._task is not None
                or self._history_intending or self._history_completing or self._history_delivered):return
        refs=(self.browser,self.jobs,self.recovery_handler,self._close_callback,self._comparison)
        values=(self._serial,tuple(self._selected.items()),tuple(self._choices.items()))
        self._history_completing=True
        try:
            with self._history_reading_boundary() as ready:
                if not ready:return
                current=(self.browser,self.jobs,self.recovery_handler,self._close_callback,self._comparison)
                if (self._task is not None or self._history_delivered
                        or not all(a is b for a,b in zip(refs,current))
                        or values!=(self._serial,tuple(self._selected.items()),tuple(self._choices.items()))):return
                self._history_delivered=True
                QDialog.done(self,result)
        finally:self._history_completing=False
