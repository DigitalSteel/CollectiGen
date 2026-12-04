from __future__ import annotations

from dataclasses import dataclass
from copy import deepcopy
from pathlib import Path

from PySide6.QtCore import QEvent, QItemSelectionModel, Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTabWidget,
    QTabBar,
    QTreeView,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)
from .status_notifications import FooterMessageBox as QMessageBox

from core.allowed_dimension_policy import (
    AllowedDimensionValueScope,
    VALUE_SCOPE_ALL,
    VALUE_SCOPE_ALL_EXCEPT,
    VALUE_SCOPE_ONLY,
)
from core.conflict_rules import ConflictRuleEngine
from core.knowledge_engine import FoundationKnowledge
from core.knowledge_relationships import (
    ALLOWED_DIMENSION,
    ASSOCIATED_CHARACTER,
    CHARACTER_SOURCE,
    ENTITY_TAG,
    IDENTITY_ALIAS,
    MODIFIER_ROLE,
    MODIFIER_VALUE,
    OTHER_APPEARANCE,
    SCOPED_CONSTRAINT,
    SPECIES_TRAIT,
    SPECIFICITY,
    ENTAILMENT,
    VERSION_OF,
    KnowledgeRelationshipRegistry,
)
from core.modifier_role_decisions import ModifierRoleDecisionService
from core.paths import DEFAULTS_DIR, RELATIONSHIPS_PATH
from core.relationship_batch import (
    RelationshipBatchPlan,
    RelationshipBatchResult,
    RelationshipBatchService,
    RelationshipBatchUndo,
    RelationshipBatchCompletionError,
)
from .components import (
    BoundedSearchableComboBox,
    IncrementalResultModel,
    IncrementalResultRow,
)
from .modal_feedback import FeedbackEnabledDialog
from .relationship_workspace import RelationshipMigrationReportDialog
from .tag_relationship_editor import TokenChipEditor


_CHARACTER_KINDS = {
    ENTITY_TAG,
    CHARACTER_SOURCE,
    ASSOCIATED_CHARACTER,
    OTHER_APPEARANCE,
    VERSION_OF,
    SPECIES_TRAIT,
}


def _display(record) -> str:
    return str(getattr(record, "display", "") or getattr(record, "name", ""))


class RelationshipBatchPreviewDialog(FeedbackEnabledDialog):
    """Exact before/after review for one atomic multi-Tag action."""

    feedback_workflow = "Relationship batch preview"

    def __init__(self, plan: RelationshipBatchPlan, parent=None) -> None:
        super().__init__(parent)
        self.plan = plan
        self._preview_original_plan=plan
        self._preview_plan_snapshot=deepcopy(plan)
        self._preview_busy=False
        self._preview_closed=False
        self._preview_errors=[]
        self._preview_owner=self._preview_source_refs()
        self.setWindowTitle(f"Preview — {plan.title}")
        self.resize(940, 620)
        root = QVBoxLayout(self)
        title = QLabel(plan.title)
        title.setObjectName("dialogTitle")
        from .components import ContextHelpButton
        from .help_content import section_help
        heading = QHBoxLayout()
        heading.addWidget(title, 1)
        self.help_button = ContextHelpButton("Relationship batch preview", section_help("relationship-batch-preview"),
            self, learning_context="relationship-batch-preview", focus_scope=self)
        self.help_button.setAutoDefault(False)
        heading.addWidget(self.help_button)
        root.addLayout(heading)
        summary = QLabel(plan.summary)
        summary.setWordWrap(True)
        summary.setAccessibleName("Batch outcome summary")
        root.addWidget(summary)
        note = QLabel(
            "Apply saves every listed change as one recoverable transaction. "
            "Unchanged and held rows are not written."
        )
        note.setObjectName("mutedLabel")
        note.setWordWrap(True)
        root.addWidget(note)
        self.model = IncrementalResultModel(
            ("Tag", "Before", "After", "Outcome"), page_size=200, parent=self,
        )
        self._preview_model=self.model
        self._preview_fetch_more=self.model.fetch_more
        rows = []
        for item in plan.rows:
            outcome = {
                "change": "Will change",
                "unchanged": "Already matches",
                "hold": "Held for review",
            }.get(item.outcome, item.outcome)
            detail = f"{outcome}. {item.reason}" if item.reason else outcome
            rows.append(IncrementalResultRow(
                item.tag_id,
                (item.display, item.before, item.after, detail),
                tooltip=item.reason,
                accessible_text=(
                    f"{item.display}; before {item.before}; after {item.after}; {detail}"
                ),
            ))
        self.model.set_rows(rows)
        view = QTreeView()
        self.preview_view=view
        view.setModel(self.model)
        view.setRootIsDecorated(False)
        view.setUniformRowHeights(True)
        view.setSelectionBehavior(QAbstractItemView.SelectRows)
        view.setAccessibleName("Relationship batch outcomes")
        header = view.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        root.addWidget(view, 1)
        count_row = QHBoxLayout()
        self.count = QLabel()
        self.count.setObjectName("mutedLabel")
        more = QPushButton("Load 200 More…")
        self.more_button=more
        more.setProperty("compact", True)
        more.clicked.connect(self._load_more_preview)
        self.model.counts_changed.connect(
            lambda loaded, total: (
                self.count.setText(f"Showing {loaded:,} of {total:,} outcomes."),
                more.setVisible(loaded < total),
            )
        )
        count_row.addWidget(self.count, 1)
        count_row.addWidget(more)
        root.addLayout(count_row)
        self.model.counts_changed.emit(
            self.model.loaded_count, self.model.total_count,
        )
        self.reading_status=QLabel()
        self.reading_status.setWordWrap(True)
        self.reading_status.setObjectName("mutedLabel")
        self.reading_status.hide();root.addWidget(self.reading_status)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.cancel_button=buttons.button(QDialogButtonBox.Cancel)
        self.apply_button = buttons.addButton(
            f"Apply {len(plan.changed_rows):,} Change"
            f"{'s' if len(plan.changed_rows) != 1 else ''}",
            QDialogButtonBox.AcceptRole,
        )
        self.apply_button.setEnabled(bool(plan.changed_rows))
        self.apply_button.setAutoDefault(False)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        self.cancel_button.setDefault(True)

    def _preview_source_refs(self):
        parent=self.parentWidget()
        batch=getattr(parent,"batch",None)
        apply=getattr(batch,"apply",None)
        return (parent,*(getattr(parent,name,None) for name in ("knowledge","categories","characters","batch")),
                getattr(apply,"__self__",None),getattr(apply,"__func__",apply))

    def _preview_reading_windows(self):
        from shiboken6 import isValid
        return tuple(child for child in self.findChildren(QDialog) if isValid(child) and
            (child.property("collectigenLearningLibraryOwner") or child.property("collectigenLearningSearchOwner")))

    def _preview_notice(self,text):
        self.reading_status.setText(text);self.reading_status.show()

    def _preview_intent(self,action,*,accepting=False):
        if self._preview_busy or self._preview_closed:return
        self._preview_busy=True
        try:
            if accepting and (self.plan is not self._preview_original_plan or self.plan!=self._preview_plan_snapshot
                    or self.model is not self._preview_model or not all(a is b for a,b in zip(self._preview_owner,self._preview_source_refs()))):
                self.apply_button.setEnabled(False)
                self._preview_notice("The original preview or source changed. Cancel and reopen the intended batch; no changes were applied.");return
            if accepting and not self._preview_plan_snapshot.changed_rows:return
            refs=(self.plan,self.model,*self._preview_source_refs())
            plan=deepcopy(self.plan);counts=(self.model.loaded_count,self.model.total_count)
            readers=self._preview_reading_windows()
            from .learning_help_search import close_learning_libraries
            if not close_learning_libraries(self) or any(c not in readers for c in self._preview_reading_windows()):
                self._preview_notice("Finish or save independent reading, then choose the action again. Closing a reader will not replay it.");return
            current=(self.plan,self.model,*self._preview_source_refs())
            if (not all(a is b for a,b in zip(refs,current)) or self.plan!=plan
                    or counts!=(self.model.loaded_count,self.model.total_count)):
                self._preview_notice("The plan, source or visible outcomes changed during reading. Review them and choose again; the earlier request will not replay.");return
            self.reading_status.clear();self.reading_status.hide()
            return action()
        except Exception as error:
            self._preview_errors.append(str(error))
            self._preview_notice("The review could not finish safely. Original choices and reading remain independent; cancel or choose the intended action again.")
        finally:self._preview_busy=False

    def _load_more_preview(self):
        if self.model is not self._preview_model:
            self._preview_notice("The original outcome view changed. Cancel and reopen the intended preview.");return
        return self._preview_intent(self._preview_fetch_more)

    def done(self,result):
        def finish():
            self._preview_closed=True
            try:QDialog.done(self,result)
            except Exception:
                self._preview_closed=False
                raise
        return self._preview_intent(finish,accepting=result==QDialog.Accepted)

    def accept(self):
        self.done(QDialog.Accepted)

    def reject(self):
        self.done(QDialog.Rejected)


@dataclass(frozen=True)
class _TagListEntry:
    tag_id: str
    display: str
    category: str
    search_text: str


class _TagBatchTab(QWidget):
    """Shared selection-first table used by the three batch sections."""

    PAGE_SIZE = 200

    def __init__(
        self,
        workbench,
        *,
        title: str,
        description: str,
        status_header: str = "",
        status_getter=None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.workbench = workbench
        self._initializing = True
        self._entries = workbench.tag_entries
        self._filtered = self._entries
        self._status_header = str(status_header)
        self._status_getter = status_getter
        root = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        root.addWidget(heading)
        intro = QLabel(description)
        intro.setWordWrap(True)
        root.addWidget(intro)
        filter_row = QHBoxLayout()
        self.filter_row = filter_row
        self.search = QLineEdit()
        self.search.setPlaceholderText("Find Tags or Categories…")
        self.search.setClearButtonEnabled(True)
        self.search.setProperty("collectigenWorkbenchFilter", True)
        self.search.setAccessibleName(f"Find Tags for {title}")
        self.scope = QComboBox()
        self.scope.setAccessibleName("Batch scope")
        self.scope.addItem("Selected Tags", "selected")
        self.scope.addItem("All filtered Tags", "filtered")
        filter_row.addWidget(self.search, 1)
        filter_row.addWidget(QLabel("Apply to"))
        filter_row.addWidget(self.scope)
        root.addLayout(filter_row)
        headers = ("Tag", "Category", self._status_header) if self._status_header else ("Tag", "Category")
        self.model = IncrementalResultModel(
            headers, page_size=self.PAGE_SIZE, parent=self,
        )
        self.view = QTreeView()
        self.view.setModel(self.model)
        self.view.setRootIsDecorated(False)
        self.view.setUniformRowHeights(True)
        self.view.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.view.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.view.setAccessibleName(f"Tags for {title}")
        self.view.setAccessibleDescription(
            "Use Ctrl or Shift to select several Tags. Actions use the selection "
            "unless Apply to All filtered Tags is explicitly chosen."
        )
        self.view.setMinimumHeight(100)
        header = self.view.header()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        if self._status_header:
            header.setSectionResizeMode(2, QHeaderView.Stretch)
        root.addWidget(self.view, 1)
        counts = QHBoxLayout()
        self.selection_status = QLabel("No Tags selected")
        self.selection_status.setObjectName("mutedLabel")
        self.result_status = QLabel()
        self.result_status.setObjectName("mutedLabel")
        self.more = QPushButton("Load 200 More…")
        self.more.setProperty("compact", True)
        self.more.clicked.connect(self._load_more)
        counts.addWidget(self.selection_status)
        counts.addStretch(1)
        counts.addWidget(self.result_status)
        counts.addWidget(self.more)
        root.addLayout(counts)
        self.action_frame = QFrame()
        self.action_layout = QVBoxLayout(self.action_frame)
        self.action_layout.setContentsMargins(0, 8, 0, 0)
        root.addWidget(self.action_frame)
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(120)
        self._filter_ticket = None
        self.search_timer.timeout.connect(self._queued_filter)
        self.search.returnPressed.connect(self._filter)
        self.search.textChanged.connect(self._queue_filter)
        self.scope.currentIndexChanged.connect(self._update_status)
        self.model.counts_changed.connect(self._model_counts_changed)
        self.view.selectionModel().selectionChanged.connect(self._update_status)
        self._filter()
        self._initializing = False

    def _accept_entry(self, _entry: _TagListEntry) -> bool:
        return True

    def _row_columns(self, entry: _TagListEntry) -> tuple[str, ...]:
        columns = (entry.display, entry.category)
        if self._status_header:
            columns += (str(self._status_getter(entry.tag_id)),)
        return columns

    def _model_row(self, entry: _TagListEntry) -> IncrementalResultRow:
        columns = self._row_columns(entry)
        return IncrementalResultRow(
            entry.tag_id,
            columns,
            tooltip=columns[-1] if self._status_header else "",
            accessible_text="; ".join(columns),
        )

    def _queue_filter(self, *_args):
        self.search_timer.stop()
        if (self.workbench._workbench_busy or self.workbench._workbench_closed
                or any(child.isVisible() for child in self.workbench._workbench_reading_windows())):
            self._filter()
            return
        self._filter_ticket = (self.workbench._workbench_context(), self.search.text(),
                               self.workbench._workbench_reading_windows(), self.workbench._workbench_reading_epoch)
        self.search_timer.start()

    def _queued_filter(self):
        ticket = self._filter_ticket
        if (ticket is None or not self.workbench._workbench_context_current(ticket[0])
                or self.search.text() != ticket[1] or self.workbench._workbench_new_reading(ticket[2])
                or self.workbench._workbench_reading_epoch != ticket[3]):
            self.workbench._workbench_pending_views.setdefault(self, set()).add("filter")
            self.workbench._workbench_pending_notice()
            return
        self._filter()

    def _filter(self) -> None:
        self.search_timer.stop()
        self._filter_ticket = None
        if self._initializing:
            return self._filter_after_reading()
        self.workbench._workbench_view_intent(self, "filter", self._filter_after_reading)

    def _filter_after_reading(self):
        terms = tuple(self.search.text().casefold().split())
        self._filtered = tuple(
            entry for entry in self._entries
            if all(term in entry.search_text for term in terms)
            and self._accept_entry(entry)
        )
        selected = set(self.selected_ids())
        self.model.set_rows(
            tuple(
                self._model_row(entry)
                for entry in self._filtered
            ),
            ensure_ids=selected,
        )
        selection = self.view.selectionModel()
        for tag_id in selected:
            index = self.model.index_for_id(tag_id)
            if index.isValid():
                selection.select(
                    index,
                    QItemSelectionModel.Select | QItemSelectionModel.Rows,
                )
        self._update_status()

    def refresh_summaries(self) -> None:
        self.workbench._workbench_refresh_view(self, self._refresh_summaries_after_reading)

    def _refresh_summaries_after_reading(self):
        self._filter_after_reading()

    def _load_more(self):
        self.workbench._workbench_view_intent(self, "paging", self.model.fetch_more)

    def _model_counts_changed(self, loaded: int, total: int) -> None:
        self.result_status.setText(f"Showing {loaded:,} of {total:,} filtered Tags")
        self.more.setVisible(loaded < total)

    def selected_ids(self) -> tuple[str, ...]:
        selection = self.view.selectionModel()
        if selection is None:
            return ()
        return tuple(
            dict.fromkeys(
                self.model.stable_id(index)
                for index in selection.selectedRows(0)
                if self.model.stable_id(index)
            )
        )

    def target_ids(self) -> tuple[str, ...]:
        if self.scope.currentData() == "filtered":
            return tuple(entry.tag_id for entry in self._filtered)
        ids = self.selected_ids()
        if not ids:
            raise ValueError(
                "Select one or more Tags, or explicitly choose All filtered Tags."
            )
        return ids

    def _update_status(self, *_args) -> None:
        selected = len(self.selected_ids())
        if self.scope.currentData() == "filtered":
            self.selection_status.setText(
                f"Batch scope: all {len(self._filtered):,} filtered Tags "
                f"({selected:,} selected)"
            )
        else:
            self.selection_status.setText(
                f"Batch scope: {selected:,} selected Tag"
                f"{'s' if selected != 1 else ''}"
            )

    def focus_tag(self, tag_id: str) -> None:
        self.workbench._workbench_view_intent(self, "focus", lambda: self._focus_tag_after_reading(tag_id))

    def _focus_tag_after_reading(self, tag_id):
        index = self.model.index_for_id(tag_id)
        if not index.isValid():
            return
        self.view.selectionModel().select(
            index,
            QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows,
        )
        self.view.scrollTo(index)

    def open_selected_tag(self) -> None:
        if any(getattr(self.workbench,key,False) for key in ("_workbench_busy","_workbench_write_hold","_workbench_apply_hold")):return
        self.workbench._workbench_return(QDialog.Accepted, build=self._selected_tag_handoff)

    def _selected_tag_handoff(self):
        selected = self.selected_ids()
        if len(selected) != 1:
            QMessageBox.information(
                self, "Choose One Tag", "Select exactly one Tag to open its details."
            )
            return
        return {"review_tag_id": selected[0]}


class _NamesMeaningTab(_TagBatchTab):
    def __init__(self, workbench) -> None:
        super().__init__(
            workbench,
            title="Names & Meaning",
            description=(
                "Set one Broader Tag or add/remove one Also Means link across a "
                "selection. Edit aliases and one-off relationships in Tag Details."
            ),
            status_header="Current Meaning",
            status_getter=self._meaning_summary,
        )
        form = QFormLayout()
        self.action = QComboBox()
        self.action.addItem("Set Broader Tag", "broader")
        self.action.addItem("Add Also Means", "add_meaning")
        self.action.addItem("Remove Also Means", "remove_meaning")
        self.target = workbench.tag_choice(
            "Find the Broader or meaning Tag…", allow_none=True,
        )
        form.addRow("Batch action", self.action)
        form.addRow("Target Tag", self.target)
        self.action_layout.addLayout(form)
        buttons = QHBoxLayout()
        preview = QPushButton("Preview Batch…")
        preview.clicked.connect(self._preview)
        details = QPushButton("Open Selected Tag Details")
        details.clicked.connect(self.open_selected_tag)
        buttons.addWidget(preview)
        buttons.addWidget(details)
        buttons.addStretch(1)
        self.action_layout.addLayout(buttons)

    def _meaning_summary(self, tag_id: str) -> str:
        current = self.workbench.batch.semantic.effective_for_tag(tag_id)
        parent = self.workbench.knowledge.tags.get(current.parent_id)
        broader = _display(parent) if parent is not None else "None"
        return f"Broader: {broader} • Also Means: {len(current.implies):,}"

    def _preview(self) -> None:
        self.workbench.plan_preview(self, self._build_plan_after_reading)

    def _build_plan_after_reading(self):
        ids = self.target_ids()
        target_id = str(self.target.currentData() or "")
        action = self.action.currentData()
        if action == "broader":
            plan = self.workbench.batch.plan_set_broader_tag(ids, target_id)
        else:
            if not target_id:
                raise ValueError("Choose a meaning Tag first.")
            plan = self.workbench.batch.plan_also_means(
                ids, target_id, remove=action == "remove_meaning",
            )
        return plan


class _ReusableDetailsTab(_TagBatchTab):
    def __init__(self, workbench) -> None:
        self._resolution_cache = {}
        super().__init__(
            workbench,
            title="Reusable Details",
            description=(
                "Allow a reusable value collection broadly, narrow it to exact "
                "Tags or Category branches, remove it, or reset personal policies."
            ),
            status_header="Current Effective Policy",
            status_getter=self._policy_summary,
        )
        self.policy_filter = QComboBox()
        self.policy_filter.setAccessibleName("Reusable policy filter")
        self.policy_filter.addItem("All policies", "")
        self.policy_filter.addItem("Needs review", "needs_review")
        self.policy_filter.addItem("All values", "all")
        self.policy_filter.addItem("Narrow values", "narrow")
        self.policy_filter.addItem("No collections", "none")
        self.filter_row.addWidget(QLabel("Policies"))
        self.filter_row.addWidget(self.policy_filter)
        self.policy_filter.currentIndexChanged.connect(self._filter)
        self.policy_filter.activated.connect(lambda *_: self.workbench._workbench_retry_view(self, "filter", self._filter))
        form = QFormLayout()
        self.action_form = form
        self.action = QComboBox()
        self.action.addItem("Allow or update a collection", "set")
        self.action.addItem("Remove a collection", "remove")
        self.action.addItem("Reset personal policies", "reset")
        self.family = BoundedSearchableComboBox(
            placeholder="Find a reusable value collection…", max_visible=12,
        )
        definitions = workbench.foundation.modifier_group_definitions(
            workbench.knowledge, workbench.categories,
        )
        self._definitions = definitions
        for family_id in workbench.categories.reusable_modifier_family_ids():
            label = workbench.foundation.modifier_group_label(
                family_id, workbench.categories,
            )
            self.family.addItem(
                f"{label} — {len(definitions.get(family_id, ())):,} reviewed values",
                family_id,
                search_terms=(label, family_id),
            )
        self.family.setCurrentIndex(-1)
        self.mode = QComboBox()
        self.mode.addItem("All values in the collection", VALUE_SCOPE_ALL)
        self.mode.addItem("Only chosen values or branches", VALUE_SCOPE_ONLY)
        self.mode.addItem(
            "All except chosen values or branches", VALUE_SCOPE_ALL_EXCEPT,
        )
        form.addRow("Batch action", self.action)
        form.addRow("Reusable collection", self.family)
        form.addRow("Value scope", self.mode)
        self.action_layout.addLayout(form)
        self.choices_label = QLabel("Chosen values or Category branches")
        self.choices = TokenChipEditor(
            kind="value or branch",
            allow_text=False,
            placeholder="Find a Tag or Category branch…",
        )
        self.choices.add_button.setText("Add Value or Branch")
        self.choices.set_remove_guard(lambda _value: self.workbench._workbench_native_permission())
        self.choices.add_button.clicked.disconnect(self.choices._add)
        self.choices.add_button.clicked.connect(self._add_choice)
        self.action_layout.addWidget(self.choices_label)
        self.action_layout.addWidget(self.choices)
        buttons = QHBoxLayout()
        preview = QPushButton("Preview Batch…")
        preview.clicked.connect(self._preview)
        details = QPushButton("Open Selected Tag Details")
        details.clicked.connect(self.open_selected_tag)
        buttons.addWidget(preview)
        buttons.addWidget(details)
        buttons.addStretch(1)
        self.action_layout.addLayout(buttons)
        self.action.currentIndexChanged.connect(self._action_changed)
        self.mode.currentIndexChanged.connect(self._action_changed)
        self.family.currentIndexChanged.connect(self._family_changed)
        self.action.activated.connect(lambda *_: self.workbench._workbench_retry_view(self, "action", self._action_changed))
        self.mode.activated.connect(lambda *_: self.workbench._workbench_retry_view(self, "action", self._action_changed))
        self.family.activated.connect(lambda *_: self.workbench._workbench_retry_view(self, "family", self._family_changed))
        self._action_changed_after_reading()

    def _resolution(self, tag_id: str):
        if tag_id not in self._resolution_cache:
            self._resolution_cache[tag_id] = (
                self.workbench.batch.allowed.effective_for_tag(tag_id)
            )
        return self._resolution_cache[tag_id]

    def _policy_summary(self, tag_id: str) -> str:
        resolution = self._resolution(tag_id)
        if resolution.blocked_reason:
            return "Needs review — " + resolution.blocked_reason
        if not resolution.groups:
            return "No reusable collections"
        parts = []
        for family_id in resolution.groups:
            label = self.workbench.foundation.modifier_group_label(
                family_id, self.workbench.categories,
            )
            scope = resolution.scope_for(family_id)
            scope_label = {
                "all": "All",
                "only": "Only chosen",
                "all_except": "All except chosen",
                "unreviewed": "Needs review",
            }.get(scope.mode, scope.mode)
            parts.append(f"{label}: {scope_label}")
        authority = resolution.authority.replace("_", " ").title()
        return " • ".join((*parts, authority))

    def _accept_entry(self, entry: _TagListEntry) -> bool:
        policy_filter = getattr(self, "policy_filter", None)
        wanted = str(policy_filter.currentData() or "") if policy_filter else ""
        if not wanted:
            return True
        resolution = self._resolution(entry.tag_id)
        scopes = tuple(resolution.value_scopes)
        if wanted == "needs_review":
            return bool(
                resolution.blocked_reason
                or resolution.authority == "compatibility"
                or any(scope.mode == "unreviewed" for scope in scopes)
            )
        if wanted == "all":
            return any(scope.mode == "all" for scope in scopes)
        if wanted == "narrow":
            return any(scope.mode in {"only", "all_except"} for scope in scopes)
        if wanted == "none":
            return not resolution.groups
        return True

    def refresh_summaries(self) -> None:
        super().refresh_summaries()

    def _refresh_summaries_after_reading(self):
        self._resolution_cache.clear()
        super()._refresh_summaries_after_reading()

    def _add_choice(self):
        self.workbench._workbench_view_intent(self, "token add", self.choices._add)

    def _family_changed(self, *_args) -> None:
        self.workbench._workbench_view_intent(self, "family", self._family_changed_after_reading)

    def _family_changed_after_reading(self):
        family_id = str(self.family.currentData() or "")
        choices = []
        if family_id:
            for category in self.workbench.categories.categories.values():
                if (
                    category.id != family_id
                    and self.workbench.categories.modifier_family_source(category.id)
                    == family_id
                ):
                    choices.append((
                        f"category:{category.id}",
                        f"Category: {category.name}",
                        self.workbench.categories.path_label(category.id),
                    ))
            for value in self._definitions.get(family_id, ()):
                record = self.workbench.knowledge.tags.get(value.id)
                choices.append((
                    f"tag:{value.id}",
                    f"Tag: {value.display}",
                    self.workbench.categories.path_label(
                        getattr(record, "category", "")
                    ),
                ))
        choices.sort(key=lambda item: (item[1].casefold(), item[0]))
        self.choices.set_values(())
        self.choices.set_choices(choices)

    def _action_changed(self, *_args) -> None:
        self.workbench._workbench_view_intent(self, "action", self._action_changed_after_reading)

    def _action_changed_after_reading(self):
        action = self.action.currentData()
        is_reset = action == "reset"
        is_narrow = action == "set" and self.mode.currentData() != VALUE_SCOPE_ALL
        for widget, visible in (
            (self.family, not is_reset),
            (self.mode, action == "set"),
        ):
            widget.setVisible(visible)
            label = self.action_form.labelForField(widget)
            if label is not None:
                label.setVisible(visible)
        self.choices_label.setVisible(is_narrow)
        self.choices.setVisible(is_narrow)

    def _preview(self) -> None:
        self.workbench.plan_preview(self, self._build_plan_after_reading)

    def _build_plan_after_reading(self):
        ids = self.target_ids()
        action = self.action.currentData()
        if action == "reset":
            plan = self.workbench.batch.plan_reset_reusable_policy(ids)
        else:
            family_id = str(self.family.currentData() or "")
            if not family_id:
                raise ValueError("Choose a reusable value collection first.")
            if action == "remove":
                plan = self.workbench.batch.plan_reusable_collection(
                    ids, family_id, remove=True,
                )
            else:
                mode = str(self.mode.currentData())
                tag_ids = []
                category_ids = []
                for choice in self.choices.values():
                    kind, stable_id = choice.split(":", 1)
                    (tag_ids if kind == "tag" else category_ids).append(stable_id)
                if mode != VALUE_SCOPE_ALL and not (tag_ids or category_ids):
                    raise ValueError(
                        "Choose at least one exact Tag or Category branch for this scope."
                    )
                if mode == VALUE_SCOPE_ONLY:
                    scope = AllowedDimensionValueScope(
                        family_id, mode,
                        value_ids=tuple(tag_ids),
                        category_ids=tuple(category_ids),
                    )
                elif mode == VALUE_SCOPE_ALL_EXCEPT:
                    scope = AllowedDimensionValueScope(
                        family_id, mode,
                        exception_value_ids=tuple(tag_ids),
                        exception_category_ids=tuple(category_ids),
                    )
                else:
                    scope = AllowedDimensionValueScope(family_id, mode)
                plan = self.workbench.batch.plan_reusable_collection(
                    ids, family_id, scope=scope,
                )
        return plan


class _CompatibilityTab(_TagBatchTab):
    def __init__(self, workbench) -> None:
        super().__init__(
            workbench,
            title="Compatibility",
            description=(
                "Create one reviewed Contrary Values set from the selected Tags. "
                "Every selected value becomes contrary to every other selected value."
            ),
        )
        form = QFormLayout()
        self.label = QLineEdit()
        self.label.setPlaceholderText("Example: mutually exclusive hair colors")
        self.context = QComboBox()
        self.context.addItem("Same Character", "same_character")
        self.context.addItem("Same Object", "same_object")
        self.context.addItem("Same Image", "image")
        self.context.addItem("Same Context", "same_context")
        form.addRow("Set label", self.label)
        form.addRow("Applies within", self.context)
        self.action_layout.addLayout(form)
        buttons = QHBoxLayout()
        preview = QPushButton("Preview Contrary Set…")
        preview.clicked.connect(self._preview)
        details = QPushButton("Open Selected Tag Details")
        details.clicked.connect(self.open_selected_tag)
        buttons.addWidget(preview)
        buttons.addWidget(details)
        buttons.addStretch(1)
        self.action_layout.addLayout(buttons)

    def _preview(self) -> None:
        self.workbench.plan_preview(self, self._build_plan_after_reading)

    def _build_plan_after_reading(self):
        plan = self.workbench.batch.plan_contrary_set(
            self.target_ids(),
            label=self.label.text().strip(),
            scope=str(self.context.currentData()),
        )
        return plan


class _AuditTab(QWidget):
    PAGE_SIZE = 200

    def __init__(self, workbench, *, title: str, description: str) -> None:
        super().__init__()
        self.workbench = workbench
        self._rows: tuple[IncrementalResultRow, ...] = ()
        root = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setObjectName("sectionTitle")
        root.addWidget(heading)
        intro = QLabel(description)
        intro.setWordWrap(True)
        root.addWidget(intro)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter this audit…")
        self.search.setClearButtonEnabled(True)
        self.search.setProperty("collectigenWorkbenchFilter", True)
        root.addWidget(self.search)
        self.model = IncrementalResultModel(
            ("Relationship", "Type", "State"), page_size=200, parent=self,
        )
        self.view = QTreeView()
        self.view.setModel(self.model)
        self.view.setRootIsDecorated(False)
        self.view.setUniformRowHeights(True)
        self.view.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.view.setSelectionMode(QAbstractItemView.SingleSelection)
        header = self.view.header()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        root.addWidget(self.view, 1)
        row = QHBoxLayout()
        self.count = QLabel()
        self.count.setObjectName("mutedLabel")
        self.more = QPushButton("Load 200 More…")
        self.more.setProperty("compact", True)
        self.more.clicked.connect(self._load_more)
        row.addWidget(self.count, 1)
        row.addWidget(self.more)
        root.addLayout(row)
        self.actions = QHBoxLayout()
        root.addLayout(self.actions)
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._filter)
        self.model.counts_changed.connect(self._counts)

    def set_rows(self, rows) -> None:
        self._rows = tuple(rows)
        self._filter_after_reading()

    def _filter(self, *_args) -> None:
        self.workbench._workbench_view_intent(self, "filter", self._filter_after_reading)

    def _load_more(self):
        self.workbench._workbench_view_intent(self, "paging", self.model.fetch_more)

    def _filter_after_reading(self):
        terms = tuple(self.search.text().casefold().split())
        rows = tuple(
            row for row in self._rows
            if all(term in " ".join(row.columns).casefold() for term in terms)
        )
        self.model.set_rows(rows)

    def _counts(self, loaded: int, total: int) -> None:
        self.count.setText(f"Showing {loaded:,} of {total:,} matching relationships")
        self.more.setVisible(loaded < total)

    def selected_relationship_id(self) -> str:
        indexes = self.view.selectionModel().selectedRows(0)
        return self.model.stable_id(indexes[0]) if indexes else ""


class _CharactersTab(_AuditTab):
    def __init__(self, workbench) -> None:
        super().__init__(
            workbench,
            title="Characters",
            description=(
                "Audit character identity, source, version, appearance, and trait "
                "links here. Use the focused Character editor for individual changes."
            ),
        )
        review = QPushButton("Review Character Links…")
        review.clicked.connect(self._review_characters)
        record = QPushButton("Open Selected Record")
        record.clicked.connect(self._open_record)
        tag = QPushButton("Open Related Tag Details")
        tag.clicked.connect(self._open_tag)
        self.actions.addWidget(record)
        self.actions.addWidget(review)
        self.actions.addWidget(tag)
        self.actions.addStretch(1)

    def _review_characters(self) -> None:
        if any(getattr(self.workbench,key,False) for key in ("_workbench_busy","_workbench_write_hold","_workbench_apply_hold")):return
        self.workbench._workbench_return(QDialog.Accepted, build=self._character_links_handoff)

    def _character_links_handoff(self):
        return {"review_character_links": True}

    def _open_record(self) -> None:
        if any(getattr(self.workbench,key,False) for key in ("_workbench_busy","_workbench_write_hold","_workbench_apply_hold")):return
        self.workbench._workbench_return(QDialog.Accepted, build=self._record_handoff)

    def _record_handoff(self):
        relationship_id = self.selected_relationship_id()
        relationship = self.workbench.relationship_by_id.get(relationship_id)
        endpoint = next(
            (
                item for item in getattr(relationship, "endpoints", ())
                if item.kind in {"character_source", "character", "outfit"}
            ),
            None,
        )
        if endpoint is None:
            QMessageBox.information(
                self,
                "No Focused Record",
                "This relationship has no Character Source, character, or outfit record to open.",
            )
            return
        return {"review_character_kind": endpoint.kind, "review_character_id": endpoint.id}

    def _open_tag(self) -> None:
        if any(getattr(self.workbench,key,False) for key in ("_workbench_busy","_workbench_write_hold","_workbench_apply_hold")):return
        self.workbench._workbench_return(QDialog.Accepted, build=self._related_tag_handoff)

    def _related_tag_handoff(self):
        relationship_id = self.selected_relationship_id()
        relationship = self.workbench.relationship_by_id.get(relationship_id)
        tag_id = next(
            (endpoint.id for endpoint in getattr(relationship, "endpoints", ())
             if endpoint.kind == "tag"),
            "",
        )
        if not tag_id:
            QMessageBox.information(
                self, "No Related Tag", "This relationship has no Tag endpoint to open."
            )
            return
        return {"review_tag_id": tag_id}


class _MigrationTab(_AuditTab):
    def __init__(self, workbench) -> None:
        super().__init__(
            workbench,
            title="Migration & History",
            description=(
                "Review compatibility records that still need canonical authority "
                "and inspect disabled history without mixing them into active batch work."
            ),
        )
        review = QPushButton("Review Migration…")
        review.clicked.connect(workbench.review_migration)
        self.actions.addWidget(review)
        self.actions.addStretch(1)


class RelationshipWorkspaceDialog(FeedbackEnabledDialog):
    """Task-focused relationship batch and audit workbench."""

    feedback_workflow = "System Knowledge relationship workbench"

    def __init__(
        self,
        knowledge,
        categories,
        characters,
        parent=None,
        *,
        focus_tag_id: str = "",
        initial_kind: str = "",
    ) -> None:
        super().__init__(parent)
        self.knowledge = knowledge
        self.categories = categories
        self.characters = characters
        self.foundation = FoundationKnowledge(
            DEFAULTS_DIR / "modifiers.json", DEFAULTS_DIR / "concepts.json",
        )
        self.batch = RelationshipBatchService(
            knowledge,
            categories,
            self.foundation,
            default_path=DEFAULTS_DIR / "relationships.json",
            user_path=RELATIONSHIPS_PATH,
        )
        self.changed = False
        self.review_tag_id = ""
        self.review_character_links = False
        self.review_character_kind = ""
        self.review_character_id = ""
        self.last_result: RelationshipBatchResult | None = None
        self._workbench_busy=False
        self._workbench_controls_ready=False
        self._workbench_pending_views={}
        self._workbench_view_return_status=None
        self._workbench_reading_epoch=0
        self._workbench_refresh_context=None
        self._workbench_refresh_readers=()
        self._workbench_closed=False
        self._workbench_write_hold=False
        self._workbench_apply_hold=False
        self._workbench_returns=[]
        self._workbench_errors=[]
        self._workbench_last_saved=None
        self._workbench_return_attempts=[]
        self._workbench_return_hold=False
        self._workbench_audit_reads=[]
        self._workbench_audit_hold=False
        self._workbench_migration_returns=[]
        self._workbench_migration_hold=False
        self.finished.connect(lambda _result:setattr(self,"_workbench_closed",True))
        self.relationship_by_id = {}
        self._audit_loaded = False
        self.tag_entries = tuple(
            _TagListEntry(
                record.id,
                record.display,
                categories.path_label(record.category),
                " ".join((
                    record.display,
                    *knowledge.effective_aliases(record),
                    categories.path_label(record.category),
                )).casefold(),
            )
            for record in sorted(
                knowledge.tags.values(),
                key=lambda item: (item.display.casefold(), item.id),
            )
        )
        self.setWindowTitle("Manage Relationships")
        self.resize(1320, 820)
        root = QVBoxLayout(self)
        from .components import ContextHelpButton
        from .help_content import section_help
        heading = QHBoxLayout()
        title = QLabel("Review relationship changes")
        title.setObjectName("sectionTitle")
        heading.addWidget(title, 1)
        self.help_button = ContextHelpButton("Relationship workbench", section_help("relationship-workbench"),
            self, learning_context="relationship-workbench", focus_scope=self)
        heading.addWidget(self.help_button)
        root.addLayout(heading)
        intro = QLabel(
            "Make broad, reviewed relationship changes by task. Batch actions "
            "default to the selected Tags, show exact before/after outcomes, and "
            "save once with recovery. Individual edits remain in Tag Details or "
            "the focused Character editor."
        )
        intro.setWordWrap(True)
        root.addWidget(intro)
        self.tabs = QTabWidget()
        self.tabs.setMinimumHeight(0)
        self.tabs.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        self.names_tab = _NamesMeaningTab(self)
        self.reusable_tab = _ReusableDetailsTab(self)
        self.compatibility_tab = _CompatibilityTab(self)
        self.characters_tab = _CharactersTab(self)
        self.migration_tab = _MigrationTab(self)
        self.tabs.addTab(self.names_tab, "Names && Meaning")
        self.tabs.addTab(self.reusable_tab, "Reusable Details")
        self.tabs.addTab(self.compatibility_tab, "Compatibility")
        self.tabs.addTab(self.characters_tab, "Characters")
        self.tabs.addTab(self.migration_tab, "Migration && History")
        self.original_panel = QWidget()
        evidence_layout = QVBoxLayout(self.original_panel)
        evidence_heading = QLabel("Original outcomes — read-only")
        evidence_heading.setObjectName("sectionTitle")
        evidence_header = QHBoxLayout()
        evidence_header.addWidget(evidence_heading, 1)
        self.evidence_review = QPushButton("Read Captured Outcomes")
        self.evidence_review.clicked.connect(self._review_original_outcomes)
        evidence_header.addWidget(self.evidence_review)
        evidence_layout.addLayout(evidence_header)
        evidence_intro = QLabel("Inspect retained facts from this window. This repeats no plan, write, audit or migration review and creates no new backup.")
        evidence_intro.setWordWrap(True)
        evidence_layout.addWidget(evidence_intro)
        self.original_details = QTextBrowser()
        self.original_details.setAccessibleName("Original relationship outcomes, read-only")
        self.original_details.setOpenLinks(False)
        self.original_details.setOpenExternalLinks(False)
        evidence_layout.addWidget(self.original_details, 1)
        pages = QHBoxLayout()
        self.evidence_previous = QPushButton("Previous Evidence Page")
        self.evidence_next = QPushButton("Next Evidence Page")
        self.evidence_page_label = QLabel()
        pages.addWidget(self.evidence_previous)
        pages.addWidget(self.evidence_page_label, 1)
        pages.addWidget(self.evidence_next)
        evidence_layout.addLayout(pages)
        self._original_evidence = ()
        self._original_evidence_page = 0
        self.evidence_previous.clicked.connect(lambda: self._change_workbench_evidence_page(-1))
        self.evidence_next.clicked.connect(lambda: self._change_workbench_evidence_page(1))
        self.tabs.addTab(self.original_panel, "Original Outcomes")
        self.tabs.currentChanged.connect(self._tab_changed)
        root.addWidget(self.tabs, 1)
        bottom = QHBoxLayout()
        self.status = QLabel("No batch changes in this session.")
        self.status.setObjectName("mutedLabel")
        self.status.setAccessibleName("Relationship workbench status")
        self.undo_button = QPushButton("Undo Last Batch")
        self.undo_button.setEnabled(False)
        self.undo_button.clicked.connect(self.undo_last_batch)
        self.close_button = QPushButton("Close")
        self.close_button.clicked.connect(self.accept)
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.undo_button)
        bottom.addWidget(self.close_button)
        root.addLayout(bottom)
        self._workbench_owner=self._workbench_refs()
        initial_index = 0
        if initial_kind == ALLOWED_DIMENSION:
            initial_index = 1
        elif initial_kind == SCOPED_CONSTRAINT:
            initial_index = 2
        elif initial_kind in _CHARACTER_KINDS:
            initial_index = 3
        elif initial_kind == MODIFIER_ROLE:
            initial_index = 4
        self.tabs.setCurrentIndex(initial_index)
        if focus_tag_id:
            (self.names_tab, self.reusable_tab, self.compatibility_tab)[
                min(initial_index, 2)
            ].focus_tag(str(focus_tag_id))
        self._workbench_controls_ready = True
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
        if initial_kind == MODIFIER_ROLE:
            QTimer.singleShot(0,self.review_migration)

    def tag_choice(self, placeholder: str, *, allow_none: bool = False):
        choice = BoundedSearchableComboBox(
            placeholder=placeholder, max_visible=12,
        )
        if allow_none:
            choice.addItem("None — clear this relationship", "")
        for entry in self.tag_entries:
            choice.addItem(
                f"{entry.display} — {entry.category}",
                entry.tag_id,
                search_terms=(entry.display, entry.category),
            )
        choice.setCurrentIndex(0 if allow_none else -1)
        return choice

    def _workbench_pending(self, tab):
        return bool(self._workbench_pending_views.get(tab)) or bool(
            getattr(tab, "search_timer", None) and tab.search_timer.isActive())

    def _workbench_pending_notice(self):
        if self._workbench_view_return_status is None:
            self._workbench_view_return_status = self.status.text()
        self._workbench_notice("Finish the filter with Enter, or choose the held option again, before Preview or opening an editor. Nothing will replay.")

    def _workbench_retry_view(self, tab, key, call):
        if key in self._workbench_pending_views.get(tab, ()):
            call()

    def _workbench_restore_view_notice(self):
        if self._workbench_view_return_status is not None and not self._workbench_pending_views:
            self._workbench_notice(self._workbench_view_return_status)
            self._workbench_view_return_status = None

    def _workbench_native_permission(self, *, allow_stale=False):
        if not getattr(self, "_workbench_controls_ready", False):return True
        if self._workbench_busy or self._workbench_closed:return False
        try:
            if not allow_stale and not all(a is b for a,b in zip(self._workbench_owner,self._workbench_refs())):
                self._workbench_notice("The original relationship source changed. Reopen the intended source before changing its choices.")
                return False
            if any(child.isVisible() for child in self._workbench_reading_windows()):
                if self._workbench_view_return_status is None:
                    self._workbench_view_return_status = self.status.text()
                self._workbench_busy = True
                try:
                    if self._finish_workbench_reading():
                        self._workbench_notice("Reading finished. Choose the intended action again; nothing will replay.")
                finally:
                    self._workbench_busy = False
                return False
            self._workbench_restore_view_notice()
            return True
        except Exception as error:
            self._workbench_errors.append(str(error))
            return False

    def eventFilter(self, watched, event):
        if not getattr(self, "_workbench_controls_ready", False) or self._workbench_closed:
            return False
        if not isinstance(watched, QWidget):return False
        if (isinstance(watched, QDialog) and self.isAncestorOf(watched)
                and (watched.property("collectigenLearningLibraryOwner") or watched.property("collectigenLearningSearchOwner"))
                and event.type() in (QEvent.Show, QEvent.Hide)):
            self._workbench_reading_epoch += 1
        owner = watched
        while owner is not None and owner is not self and not isinstance(owner, QDialog):
            owner = owner.parentWidget()
        if owner is not self:return False
        kind = event.type()
        if kind == QEvent.KeyPress and event.key() == Qt.Key_F1:return False
        gesture = kind in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick, QEvent.KeyPress)
        if kind == QEvent.Wheel:
            widget = watched
            while widget is not None and widget is not self:
                if isinstance(widget, (QComboBox, QTabBar)):
                    gesture = True
                    break
                widget = widget.parentWidget()
        inspection = (watched is self.original_panel or self.original_panel.isAncestorOf(watched)
                      or watched is self.tabs.tabBar())
        if gesture and not self._workbench_native_permission(allow_stale=inspection):return True
        if (kind == QEvent.KeyPress and event.key() in (Qt.Key_Return, Qt.Key_Enter)
                and isinstance(watched, QLineEdit) and watched.property("collectigenWorkbenchFilter")):
            watched.returnPressed.emit()
            return True
        return False

    def _workbench_view_intent(self, tab, key, call):
        if not self._workbench_controls_ready:
            call()
            return True
        persistent = key in {"filter", "family", "action"}
        if persistent:self._workbench_pending_views.setdefault(tab, set()).add(key)
        if self._workbench_busy or self._workbench_closed:
            return False
        if not self.isAncestorOf(tab):
            self._workbench_notice("The original view is no longer in this workbench. Reopen the intended source.")
            return False
        if any(child.isVisible() for child in self._workbench_reading_windows()):
            self._workbench_native_permission()
            if persistent and not (self._workbench_write_hold or self._workbench_migration_hold):
                self._workbench_pending_notice()
            return False
        choices = self._workbench_return_choices()
        def project(context):
            if choices != self._workbench_return_choices():return False
            readers = self._workbench_reading_windows()
            call()
            if not self._workbench_source_current(context) or self._workbench_new_reading(readers):return False
            if persistent:
                pending = self._workbench_pending_views.get(tab, set())
                pending.discard(key)
                if not pending:self._workbench_pending_views.pop(tab, None)
            self._workbench_restore_view_notice()
            return True
        result = self._workbench_intent(project, action="read")
        if not result and persistent and not (self._workbench_write_hold or self._workbench_migration_hold):
            self._workbench_pending_notice()
        return bool(result)

    def _workbench_refresh_view(self, tab, call):
        if not self._workbench_controls_ready:
            return call()
        context = self._workbench_refresh_context
        if self._workbench_busy and context is not None:
            if (self._workbench_pending(tab) or not self._workbench_source_current(context)
                    or self._workbench_new_reading(self._workbench_refresh_readers)):
                raise RuntimeError("The original summary or filter needs a fresh explicit review.")
            return call()
        return self._workbench_view_intent(tab, "filter", call)

    def _workbench_plan_choices(self, tab):
        """Retain only the initiating tab's draft, never independent Note fields."""
        from shiboken6 import isValid
        if not isValid(tab) or not self.isAncestorOf(tab):
            raise RuntimeError("The original plan tab is no longer available in this workbench.")
        controls = []
        for widget in tab.findChildren(QWidget):
            owner = widget.parentWidget()
            while owner is not None and owner is not tab and not isinstance(owner, QDialog):
                owner = owner.parentWidget()
            if owner is not tab:
                continue
            if isinstance(widget, QLineEdit):
                value = widget.text()
            elif isinstance(widget, QComboBox):
                value = (widget.currentIndex(), deepcopy(widget.currentData()), widget.currentText())
            elif isinstance(widget, TokenChipEditor):
                value = tuple(widget.values())
            elif isinstance(widget, QTreeView):
                model = widget.model()
                value = (model, model.rowCount(), tuple(tab.selected_ids()))
            else:
                continue
            if not isValid(widget):
                raise RuntimeError("The original plan control is unavailable.")
            controls.append((widget, value))
        return tuple(controls)

    def plan_preview(self, tab, build):
        """Settle independent reading before constructing a plan from the draft."""
        if self._workbench_busy or self._workbench_closed:
            return
        if self._workbench_pending(tab):
            self._workbench_pending_notice()
            return
        try:
            choices = self._workbench_plan_choices(tab)
            planner_names = (
                "plan_set_broader_tag", "plan_also_means", "plan_reset_reusable_policy",
                "plan_reusable_collection", "plan_contrary_set",
            )
            def callbacks():
                return tuple((getattr(value, "__self__", None), getattr(value, "__func__", value))
                             for value in (getattr(self.batch, name, None) for name in planner_names))
            planners = callbacks()
            def current(context):
                return (self._workbench_context_current(context)
                        and choices == self._workbench_plan_choices(tab) and planners == callbacks())
            def review(context):
                if not current(context):
                    self._workbench_notice("The batch choices changed during reading. Choose Preview again; nothing will replay.")
                    return
                readers = self._workbench_reading_windows()
                try:
                    plan = build()
                except Exception as error:
                    self._workbench_errors.append(str(error))
                    self._workbench_notice(f"Batch cannot be previewed: {error}. Review the choices and choose Preview again.")
                    return
                if (not current(context) or self._workbench_new_reading(readers)
                        or not isinstance(plan, RelationshipBatchPlan)):
                    self._workbench_notice("The batch choices or reading changed while building the plan. Choose Preview again; nothing will replay.")
                    return
                sealed = deepcopy(plan)
                if (self._workbench_new_reading(readers) or not current(context)
                        or not self._finish_workbench_reading() or not current(context)):
                    return
                # The same draft must survive consent too, before any writer dispatch.
                self._review_workbench_plan(plan, sealed, context, choices_current=lambda: current(context))
            self._workbench_intent(review, action="apply")
        except Exception as error:
            self._workbench_errors.append(str(error))
            self._workbench_notice("The batch could not be prepared. Review the choices and choose Preview again.")

    def preview(self, plan: RelationshipBatchPlan) -> None:
        if self._workbench_busy or self._workbench_closed:return
        try:
            sealed=deepcopy(plan)
        except Exception as exc:
            self._workbench_errors.append(str(exc));self._workbench_notice("The exact batch could not be retained for review. No Apply was requested.")
            return
        self._workbench_intent(
            lambda context: self._review_workbench_plan(plan, sealed, context),
            action="apply",
        )

    def _review_workbench_plan(self, plan, sealed, context, *, choices_current=lambda: True):
        if not choices_current() or plan!=sealed:self.status.setText("The exact batch changed during reading. Review a fresh preview; nothing will replay.");return
        readers = self._workbench_reading_windows()
        dialog=RelationshipBatchPreviewDialog(plan,self)
        if (self._workbench_new_reading(readers) or not choices_current()
                or not self._workbench_context_current(context) or plan!=sealed):return
        if dialog.exec()!=QDialog.Accepted:return
        if (not choices_current() or not self._workbench_context_current(context) or getattr(dialog,"plan",None) is not plan or plan!=sealed
                or not self._finish_workbench_reading() or not choices_current() or not self._workbench_context_current(context) or plan!=sealed):
            self.status.setText("The original batch or source changed. Review it and choose Apply again; the earlier request will not replay.");return
        if not sealed.changed_rows:
            self.status.setText("This preview has no changed rows to Apply.");return
        self._call_workbench_writer("apply",plan,sealed.operation,sealed.changed_tag_ids,context)

    def undo_last_batch(self) -> None:
        if self.last_result is None or self._workbench_busy or self._workbench_closed:return
        original=self.last_result;saved=self._workbench_last_saved
        def undo(context):
            if (saved is None or saved.get("raw_return") is not original or self.last_result is not original
                    or original!=saved.get("snapshot")):
                self._workbench_write_hold=True
                self.status.setText("The original Undo receipt changed or is unconfirmed. Retain its evidence and review the saved state; no Undo was requested.");return
            self._call_workbench_writer("undo",original,original.operation,original.tag_ids,context)
        self._workbench_intent(undo,action="undo")

    def _tab_changed(self, index: int) -> None:
        page = self.tabs.widget(index)
        if page is self.original_panel:
            self._review_original_outcomes()
        elif page in (self.characters_tab, self.migration_tab) and not self._audit_loaded:
            self._load_audits()

    def _workbench_evidence_refs(self):
        return tuple(tuple(id(row) for row in rows) for rows in
                     (self._workbench_returns, self._workbench_audit_reads, self._workbench_migration_returns))

    def _workbench_evidence_context(self):
        return (self._workbench_refs(), self._workbench_evidence_refs(), self.original_panel,
                self.original_details, self.evidence_previous, self.evidence_next, self.tabs.currentIndex())

    def _workbench_evidence_current(self, context):
        try:
            now = self._workbench_evidence_context()
            return (all(a is b for a,b in zip(context[0],now[0])) and context[1] == now[1]
                    and all(a is b for a,b in zip(context[2:6],now[2:6])) and context[6] == now[6])
        except Exception:return False

    def _workbench_evidence_intent(self, call):
        # Original inspection remains available for a held/stale owner. It only
        # projects captured facts;it never calls a current source or old callback.
        if self._workbench_busy or self._workbench_closed:return
        context = self._workbench_evidence_context()
        self._workbench_busy = True
        try:
            if not self._finish_workbench_reading():return
            if not self._workbench_evidence_current(context):
                self._workbench_notice("The source or retained outcomes changed during reading. Choose Original Outcomes again.")
                return
            readers = self._workbench_reading_windows()
            call()
            if not self._workbench_evidence_current(context) or self._workbench_new_reading(readers):
                self.original_details.clear()
                self._workbench_notice("The source or reading changed during inspection. Original outcomes remain retained; choose the tab again.")
        except Exception as error:
            self._workbench_errors.append(str(error))
            self.original_details.clear()
            self._workbench_notice("Original outcomes remain retained, but their inspection could not be displayed. No operation was repeated.")
        finally:self._workbench_busy = False

    def _review_original_outcomes(self):
        self._workbench_evidence_intent(self._show_workbench_original_outcomes)

    def _show_workbench_original_outcomes(self):
        entries = []
        for index,row in enumerate(self._workbench_returns,1):
            entries.append(f"Original {row['action']} attempt {index}\nActual service return captured: {'yes' if 'raw_return' in row else 'no'}\nChecked receipt fields: {'yes' if row.get('shape_checked') else 'no'}\nIsolated snapshot retained: {'yes' if 'snapshot' in row else 'no'}")
            fields = row.get("receipt_fields")
            if fields:
                operation, identities, manifest = fields
                entries.append(f"Checked original operation: {operation}\nOriginal recovery manifest: {manifest}\nTag count: {len(identities):,}")
                entries.extend("Original Tag identity: " + identity for identity in identities)
            else:
                entries.append("No checked transaction receipt is inferred from this diagnostic.")
            if row.get("carried_return") is not None:
                entries.append("The producer carried an original returned result with a following completion error;this is not a new writer call.")
            for key in ("error","receipt_error","publication_error","presentation_error","outer_error"):
                if row.get(key):entries.append(key.replace('_',' ') + ": " + str(row[key]))
            held = [key.replace('_',' ') for key in ("unconfirmed","adoption_held","presentation_held") if row.get(key)]
            if held:entries.append("Original disposition: " + ", ".join(held))
        for index,row in enumerate(self._workbench_audit_reads,1):
            entries.append(f"Original read-only audit {index}\nRead return captured: {'yes' if 'raw_return' in row else 'no'}\nComplete entry tuple captured: {'yes' if 'entries' in row else 'no'}\nRecorded entry count: {len(row['entries']) if 'entries' in row else 'unconfirmed'}\nPresented: {'yes' if row.get('presented') else 'no'}\nThis is not a refreshed audit or a write receipt.")
            if row.get("error"):entries.append("Audit diagnostic: " + str(row["error"]))
        for index,row in enumerate(self._workbench_migration_returns,1):
            changed = row.get("reported_changed")
            reported = str(changed) if type(changed) is bool else "unconfirmed"
            entries.append(f"Original migration child {index}\nDialog return captured: {'yes' if 'raw_return' in row else 'no'}\nReported changed flag: {reported}\nThis reported child fact is not an independently checked transaction receipt.")
            for key in ("error","changed_error","visibility_error","publication_error"):
                if row.get(key):entries.append(key.replace('_',' ') + ": " + str(row[key]))
            held = [key.replace('_',' ') for key in ("unconfirmed","adoption_held","construction_held") if row.get(key)]
            if held:entries.append("Original child disposition: " + ", ".join(held))
        entries.extend("Retained diagnostic: " + error for error in self._workbench_errors)
        self._original_evidence = tuple(entries or ["No original operation outcome is captured in this window. No operation was repeated."])
        self._original_evidence_page = 0
        self._render_workbench_evidence()

    def _change_workbench_evidence_page(self, direction):
        def change():
            pages = max(1,(len(self._original_evidence)+49)//50)
            self._original_evidence_page = max(0,min(pages-1,self._original_evidence_page+direction))
            self._render_workbench_evidence()
        self._workbench_evidence_intent(change)

    def _render_workbench_evidence(self):
        pages = max(1,(len(self._original_evidence)+49)//50)
        start = self._original_evidence_page*50
        self.original_details.setPlainText("Original relationship outcomes — read-only\nCaptured facts are transient,not a new backup or a current safety assessment. No plan,write,audit,migration or Undo is repeated.\n\n" + "\n\n".join(self._original_evidence[start:start+50]))
        self.evidence_page_label.setText(f"Evidence page {self._original_evidence_page+1:,} of {pages:,}")
        self.evidence_previous.setEnabled(self._original_evidence_page>0)
        self.evidence_next.setEnabled(self._original_evidence_page+1<pages)
        self.evidence_previous.setVisible(pages>1)
        self.evidence_next.setVisible(pages>1)
        self._workbench_notice("Original outcomes are shown without refreshing sources or repeating operations.")

    def _legacy_registry(self):
        return KnowledgeRelationshipRegistry.from_legacy(
            self.knowledge,
            categories=self.categories,
            conflicts=ConflictRuleEngine.load(DEFAULTS_DIR / "conflicts.json"),
            characters=self.characters,
            include_advisory=True,
        )

    @staticmethod
    def _workbench_callback_key(value):
        return (getattr(value, "__self__", None), getattr(value, "__func__", value))

    def _load_audits(self) -> None:
        self._workbench_intent(self._load_audits_after_reading, action="read")

    def _load_audits_after_reading(self, context):
        workspace = self.batch.workspace
        legacy_reader = self._legacy_registry
        entry_reader = workspace.workspace_entries
        publications = (self.characters_tab.set_rows, self.migration_tab.set_rows)
        keys = tuple(self._workbench_callback_key(value) for value in (legacy_reader, entry_reader, *publications))
        choices = self._workbench_return_choices(include_tables=False)
        readers = self._workbench_reading_windows()
        row = {"context": context, "workspace": workspace}
        self._workbench_audit_reads.append(row)
        self._audit_loaded = False
        def current():
            callbacks = (self._legacy_registry, workspace.workspace_entries,
                         self.characters_tab.set_rows, self.migration_tab.set_rows)
            return (self._workbench_context_current(context) and self.batch.workspace is workspace
                    and keys == tuple(self._workbench_callback_key(value) for value in callbacks)
                    and choices == self._workbench_return_choices(include_tables=False)
                    and not self._workbench_new_reading(readers))
        try:
            legacy = legacy_reader()
            if not current():
                row["held"] = True
                return
            entries = entry_reader(legacy)
            row["raw_return"] = entries
            entries = tuple(entries)
            row["entries"] = entries
            character_rows, migration_rows, by_id = [], [], {}
            for entry in entries:
                relationship = entry.relationship
                by_id[relationship.id] = relationship
                label = relationship.label or " → ".join(item.label or item.id for item in relationship.endpoints)
                state = ("Disabled history" if relationship.disabled else
                         "Needs migration" if entry.migration_state == "migration_required" else "Active")
                item = IncrementalResultRow(
                    relationship.id, (label, relationship.kind.replace("_", " ").title(), state),
                    tooltip=f"{entry.authority_layer}; {entry.migration_state}",
                )
                if relationship.kind in _CHARACTER_KINDS:
                    character_rows.append(item)
                if relationship.disabled or entry.migration_state == "migration_required":
                    migration_rows.append(item)
            row["rows"] = (tuple(character_rows), tuple(migration_rows))
            if not current():
                row["held"] = True
                return
            self._audit_loaded = False
            self.relationship_by_id = by_id
            row["publication_started"] = True
            for publish, rows in zip(publications, row["rows"]):
                if not current():
                    row["held"] = True
                    self._workbench_audit_hold = True
                    return
                publish(rows)
            if not current():
                row["held"] = True
                self._workbench_audit_hold = True
                return
            self._audit_loaded = True
            self._workbench_audit_hold = False
            row["presented"] = True
        except Exception as error:
            row["error"] = str(error)
            self._workbench_errors.append(str(error))
            if row.get("publication_started"):
                self._workbench_audit_hold = True
            self._workbench_notice(f"Relationship audit could not finish: {error}. Retain the original rows and choose a fresh review; no read will replay.")
        finally:
            if row.get("held"):
                self._workbench_notice("The audit source, choices or reading changed. Original read evidence is retained; choose a fresh review.")

    def review_migration(self) -> None:
        if self._workbench_busy or self._workbench_write_hold or self._workbench_apply_hold:return
        self._workbench_intent(self._review_migration_after_reading, action="migration")

    def _review_migration_after_reading(self, context):
        workspace = self.batch.workspace
        legacy_reader = self._legacy_registry
        assess = workspace.assess_legacy_migration
        reload_services = self.batch._reload_services
        decision_factory = ModifierRoleDecisionService
        report_factory = RelationshipMigrationReportDialog
        keys = tuple(self._workbench_callback_key(value) for value in
                     (legacy_reader, assess, reload_services, decision_factory, report_factory))
        choices = self._workbench_return_choices()
        readers = self._workbench_reading_windows()
        def current(*, before_reload=True, check_state=True):
            try:
                callbacks = (self._legacy_registry, workspace.assess_legacy_migration,
                             self.batch._reload_services, ModifierRoleDecisionService, RelationshipMigrationReportDialog)
                now = self._workbench_context()
                state_current = (self._workbench_context_current(context) if check_state else
                                 self._workbench_source_current(context) and now[2][0] is context[2][0]
                                 and now[2][2:] == context[2][2:])
                return (state_current and (not before_reload or self.batch.workspace is workspace)
                        and keys == tuple(self._workbench_callback_key(value) for value in callbacks)
                        and choices == self._workbench_return_choices()
                        and not self._workbench_new_reading(readers))
            except Exception:
                return False
        registry = legacy_reader()
        if not current():return
        assessment = assess(registry)
        if not current():return
        decisions = decision_factory(self.knowledge, self.categories, self.foundation, workspace=workspace)
        if not current():return
        inventory = decisions.inventory()
        if not current():return
        report = report_factory(
            assessment, inventory, self, decision_service=decisions,
            relationship_review_count=sum(1 for row in self.migration_tab._rows if "Needs migration" in row.columns),
        )
        row = {"context": context, "report": report, "workspace": workspace}
        self._workbench_migration_returns.append(row)
        if not current():
            row["construction_held"] = True
            self._workbench_migration_hold = True
            self._workbench_notice("The migration source or reading changed while opening its report. The original child is retained; no review will replay.")
            return
        try:
            row["raw_return"] = report.exec()
        except Exception as error:
            row["error"] = error
            self._workbench_errors.append(str(error))
        # This child reports a bool, not an attributable transaction receipt.
        # Capture it before reload/status;never infer no write from False/error.
        try:
            row["reported_changed"] = report.changed
        except Exception as error:
            row["changed_error"] = str(error)
        if (type(row.get("reported_changed")) is bool and row["reported_changed"]
                and self._workbench_source_current(context)):
            self.changed = True
            row["reported_change_retained"] = True
        if not current(check_state=not row.get("reported_change_retained", False)):
            row["adoption_held"] = True
            self._workbench_write_hold = True
            self._workbench_migration_hold = True
            self._workbench_notice("The migration child returned after its source, choices or reading changed. Its original report is retained without adopting another owner's changes.")
            return
        try:
            visible = getattr(report, "isVisible", lambda: False)()
        except Exception as error:
            row["visibility_error"] = str(error)
            visible = True
        if ("error" in row or "changed_error" in row or type(row.get("reported_changed")) is not bool or visible):
            row["unconfirmed"] = True
            self._workbench_write_hold = True
            self._workbench_migration_hold = True
            self._workbench_notice("The migration child completion is unconfirmed. Its reported changes and original evidence are retained; no review or writer will replay.")
            return
        if not row["reported_changed"]:
            row["reported_unchanged"] = True
            return
        try:
            reload_services()
            row["reloaded"] = True
            if not current(before_reload=False, check_state=False):
                raise RuntimeError("The original source or choices changed during migration reload.")
            self._audit_loaded = False
            self._load_audits_after_reading(self._workbench_context())
        except Exception as error:
            row["publication_error"] = str(error)
            self._workbench_errors.append(str(error))
            self._workbench_write_hold = True
            self._workbench_notice("The child's reported change is retained, but the following reload could not finish. Do not repeat the migration review automatically.")

    def _workbench_refs(self):
        parent=self.parentWidget()
        return (self.knowledge,self.categories,self.characters,self.foundation,self.batch,parent,
                *(getattr(parent,key,None) for key in ("tags","categories","characters","state")),
                self.status,self.undo_button,self.names_tab,self.reusable_tab,
                self.compatibility_tab,self.characters_tab,self.migration_tab,self.tabs)

    def _workbench_context(self):
        def key(value):return (getattr(value,"__self__",None),getattr(value,"__func__",value))
        return (self._workbench_refs(),tuple(key(getattr(self.batch,name)) for name in ("apply","undo"))+(key(RelationshipBatchPreviewDialog),),
                (self.last_result,self.changed,self.review_tag_id,self.review_character_links,self.review_character_kind,self.review_character_id,self.tabs.currentIndex()))

    def _workbench_source_current(self,context):
        try:
            now=self._workbench_context()
            return all(a is b for a,b in zip(context[0],now[0])) and context[1]==now[1]
        except Exception:return False

    def _workbench_context_current(self,context):
        try:
            now=self._workbench_context()
            return (self._workbench_source_current(context) and context[2][0] is now[2][0]
                    and context[2][1:]==now[2][1:])
        except Exception:return False

    def _workbench_notice(self,text):
        try:self.status.setText(text)
        except Exception as error:self._workbench_errors.append(str(error))

    def _workbench_reading_windows(self):
        from shiboken6 import isValid
        return tuple(child for child in self.findChildren(QDialog) if isValid(child) and
            (child.property("collectigenLearningLibraryOwner") or child.property("collectigenLearningSearchOwner")))

    def _workbench_new_reading(self,before):
        return any(child.isVisible() or child not in before for child in self._workbench_reading_windows())

    def _finish_workbench_reading(self):
        from .learning_help_search import close_learning_libraries
        before=self._workbench_reading_windows()
        if not close_learning_libraries(self) or self._workbench_new_reading(before):
            self.status.setText("Finish or save independent reading,then deliberately choose the action again. Closing a reader will not replay it.");return False
        return True

    def _workbench_intent(self,call,*,action):
        if self._workbench_busy or self._workbench_closed:return
        if self._workbench_migration_hold or (action != "read" and self._workbench_write_hold) or (action=="apply" and self._workbench_apply_hold):
            self._workbench_notice("The original outcome needs review before more changes. Retained receipts are not a reason to repeat the writer.");return
        if not all(a is b for a,b in zip(self._workbench_owner,self._workbench_refs())):
            self._workbench_write_hold=True;self._workbench_notice("The original relationship source changed. Retain original evidence and reopen the intended source.");return
        try:context=self._workbench_context()
        except Exception as error:
            self._workbench_errors.append(str(error));self._workbench_write_hold=True
            self._workbench_notice("The original relationship callbacks are unavailable. Retain original evidence and reopen the intended source.");return
        self._workbench_busy=True
        try:
            if not self._finish_workbench_reading():return
            if not self._workbench_context_current(context):
                self.status.setText("The original source or choices changed during reading. Choose the intended action again;no request will replay.");return
            return call(context)
        except Exception as error:
            self._workbench_errors.append(str(error))
            if self._workbench_returns and self._workbench_returns[-1]["context"] is context:
                self._workbench_returns[-1]["outer_error"]=str(error)
            self._workbench_notice("The review or following display could not finish. Original outcomes and choices remain retained;no operation will replay.")
        finally:self._workbench_busy=False

    @staticmethod
    def _validate_workbench_result(value,operation,tag_ids):
        if (type(value) is not RelationshipBatchResult or value.operation!=operation
                or type(value.tag_ids) is not tuple or not value.tag_ids
                or any(type(key) is not str or not key for key in value.tag_ids)
                or len(set(value.tag_ids))!=len(value.tag_ids) or set(value.tag_ids)!=set(tag_ids)
                or not isinstance(value.manifest_path,Path) or type(value.undo) is not RelationshipBatchUndo
                or value.undo.operation!=operation):
            raise ValueError("No exact checked relationship batch receipt was returned.")
        return value

    def _call_workbench_writer(self,action,argument,operation,tag_ids,context):
        writer=getattr(self.batch,action)
        row={"action":action,"argument":argument,"context":context,
             "readers":self._workbench_reading_windows(),"operation":operation,"tag_ids":tuple(tag_ids)}
        self._workbench_returns.append(row)
        publication_error=None
        try:
            value=writer(argument)
            row["raw_return"]=value
        except Exception as error:
            row["error"]=error
            if isinstance(error,RelationshipBatchCompletionError):
                row["carried_return"]=error.result
                if error.action==action:
                    value=error.result;row["raw_return"]=value;publication_error=error
                else:value=None
            else:value=None
            if "raw_return" not in row:
                row["unconfirmed"]=True;self._workbench_write_hold=True
                self.undo_button.setEnabled(False)
                self.status.setText("Completion could not be confirmed. Keep original recovery records and backups;review the saved state before any retry.\n\n"+str(error))
                QMessageBox.warning(self,"Batch completion not confirmed" if action=="apply" else "Undo completion not confirmed",
                    "Completion could not be confirmed. Keep any recovery records and backups. "
                    "Review the current saved state before retrying.\n\n"+str(error))
                return
        finally:
            self._workbench_view_return_status = None
        try:
            self._validate_workbench_result(value,operation,tag_ids)
            row["shape_checked"]=True
            row["receipt_fields"]=(value.operation,value.tag_ids,value.manifest_path)
            row["snapshot"]=deepcopy(value)
        except Exception as error:
            row["receipt_error"]=str(error)
            if row.get("shape_checked"):
                # A projection failure does not erase the actual typed return
                # or the confirmed immutable receipt fields. Undo stays held
                # without an isolated payload snapshot.
                if self._workbench_context_current(context):
                    self.changed=True;self.last_result=value if action=="apply" else None
                    self._workbench_last_saved=row if action=="apply" else None
                else:row["adoption_held"]=True
            self._workbench_write_hold=True;self.undo_button.setEnabled(False)
            self.status.setText("The returned outcome could not be checked. Its raw evidence is retained;further changes are held.\n\n"+str(error));return
        if not self._workbench_context_current(context):
            row["adoption_held"]=True;self._workbench_write_hold=True
            self.status.setText("An original transaction receipt is retained,but the source or current result changed. No result was adopted by the changed owner.");return
        # Publish known saved metadata before any widget,summary or warning can
        # fail. Preserve the actual original object as the canonical Undo input.
        self.changed=True
        self.last_result=value if action=="apply" else None
        self._workbench_last_saved=row if action=="apply" else None
        if publication_error is not None:self._workbench_write_hold=True
        refresh=(self.names_tab.refresh_summaries,self.reusable_tab.refresh_summaries)
        try:
            self.undo_button.setEnabled(action=="apply" and publication_error is None)
            if publication_error is not None:
                row["publication_error"]=str(publication_error)
                self.status.setText("The original returned transaction receipt is retained;following reload or cleanup is unconfirmed. Do not repeat Apply or Undo automatically.\n\n"+str(publication_error))
                QMessageBox.warning(self,"Original batch result needs review",str(publication_error));return
            if self._workbench_new_reading(row["readers"]):
                row["presentation_held"]=True
                self.status.setText("The original transaction receipt is retained. Finish reading and deliberately choose the next action;no operation will replay.");return
            count=len(row["snapshot"].tag_ids)
            self.status.setText(f"{'Saved' if action=='apply' else 'Undid'} {count:,} Tag relationship change{'s' if count!=1 else ''};original transaction receipt retained.")
            for update in refresh:
                if not self._workbench_source_current(context) or self._workbench_new_reading(row["readers"]):
                    self._hold_workbench_presentation(row,context);return
                self._workbench_refresh_context = context
                self._workbench_refresh_readers = row["readers"]
                try:
                    update()
                finally:
                    self._workbench_refresh_context = None
                    self._workbench_refresh_readers = ()
            if not self._workbench_source_current(context) or self._workbench_new_reading(row["readers"]):
                self._hold_workbench_presentation(row,context)
            else:
                row["presented"]=True;self._workbench_apply_hold=False
        except Exception as error:
            row["presentation_error"]=str(error);self._workbench_apply_hold=True
            try:self.status.setText(("Original transaction receipt retained;the following display failed. Do not repeat Apply. Original Undo remains available when its source is unchanged." if action=="apply" else
                "Original Undo receipt retained;the following display failed. The earlier batch will not be undone again.")+"\n\n"+str(error))
            except Exception:pass

    def _hold_workbench_presentation(self,row,context):
        row["presentation_held"]=True
        if not self._workbench_source_current(context):
            self._workbench_write_hold=True
            self._workbench_notice("Original transaction evidence is retained,but the source changed during display. No further changes will replay.")
        else:self._workbench_notice("Original transaction evidence is retained. Finish reading and deliberately choose the next action;no operation will replay.")

    def _workbench_return_choices(self, *, include_tables=True):
        """Retain owner controls, excluding independent reading and child dialogs."""
        choices = []
        for widget in self.findChildren(QWidget):
            owner = widget.parentWidget()
            while owner is not None and owner is not self and not isinstance(owner, QDialog):
                owner = owner.parentWidget()
            if owner is not self:
                continue
            if isinstance(widget, QComboBox):
                value = (widget.currentIndex(), deepcopy(widget.currentData()), widget.currentText())
            elif isinstance(widget, QLineEdit):
                value = widget.text()
            elif isinstance(widget, TokenChipEditor):
                value = tuple(widget.values())
            elif isinstance(widget, QTreeView):
                if not include_tables:
                    continue
                model = widget.model()
                selected = []
                for index in widget.selectionModel().selectedRows(0):
                    stable_id = model.stable_id(index)
                    relationship = self.relationship_by_id.get(stable_id)
                    selected.append((stable_id, id(relationship), deepcopy(relationship)))
                value = (model, model.rowCount(), tuple(selected))
            else:
                continue
            choices.append((widget, value))
        return tuple(choices)

    def _workbench_return(self, result, *, build=None):
        if (self._workbench_busy or self._workbench_closed or self._workbench_return_hold
                or self._workbench_migration_hold):
            return
        if build is not None and self._workbench_pending(getattr(build, "__self__", None)):
            self._workbench_pending_notice()
            return
        if build is not None and (self._workbench_write_hold or self._workbench_apply_hold or self._workbench_audit_hold):
            self._workbench_notice("Review the original outcome before opening another editor.")
            return
        if (self.changed or self._workbench_returns or self._workbench_migration_returns) and (
                not all(a is b for a,b in zip(self._workbench_owner,self._workbench_refs()))
                or any(row.get("adoption_held") for row in self._workbench_returns)):
            self._workbench_notice("The original source or result owner changed. Keep this window and its original evidence;completion will not switch owners.")
            return
        if build is not None and not all(a is b for a,b in zip(self._workbench_owner,self._workbench_refs())):
            self._workbench_notice("The relationship source changed. Close this unchanged review and reopen the intended source before choosing an editor.")
            return
        self._workbench_busy = True
        try:
            context = self._workbench_context()
            choices = self._workbench_return_choices()
            if not self._finish_workbench_reading():
                return
            def current():
                return self._workbench_context_current(context) and choices == self._workbench_return_choices()
            if not current():
                self._workbench_notice("The source or choices changed during reading. Choose the intended return again; nothing will replay.")
                return
            readers = self._workbench_reading_windows()
            flags = build() if build is not None else {}
            if flags is None:
                return
            if not current() or self._workbench_new_reading(readers):
                self._workbench_notice("The source, selection or reading changed. Choose the editor again; no return flags were changed.")
                return
            allowed = {"review_tag_id", "review_character_links", "review_character_kind", "review_character_id"}
            if type(flags) is not dict or not flags.keys() <= allowed:
                raise ValueError("The editor return fields are invalid.")
            original = {name: getattr(self, name) for name in flags}
            attempt = {"result": result, "flags": dict(flags), "original": original, "context": context}
            self._workbench_return_attempts.append(attempt)
            # Reading/source preflight has already run under the owner guard.
            # Avoid a second close pass after staging flags, which could reenter
            # Note Save or change choices before the caller receives them.
            try:
                for name, value in flags.items():
                    setattr(self, name, value)
                QDialog.done(self, result)
                attempt["finished"] = self._workbench_closed
                if not self._workbench_closed:
                    raise RuntimeError("Dialog completion did not report a finished result.")
            except Exception as error:
                attempt["error"] = str(error)
                attempt["finished"] = self._workbench_closed
                self._workbench_errors.append(str(error))
                if not self._workbench_closed:
                    # Restore only our staged routing intent, never child-saved
                    # state or a field changed by another observer.
                    for name, value in flags.items():
                        if getattr(self, name) == value:
                            setattr(self, name, original[name])
                    self._workbench_return_hold = True
                    self._workbench_notice("The editor return could not be confirmed. Original intent is retained; no return will replay automatically.")
        except Exception as error:
            self._workbench_errors.append(str(error))
            self._workbench_notice("The return could not be prepared. Keep the original choices and review the diagnostic before trying again.")
        finally:
            self._workbench_busy = False

    def done(self,result):
        if not hasattr(self, "_workbench_busy"):
            return super().done(result)
        self._workbench_return(result)

    def accept(self):self.done(QDialog.Accepted)

    def reject(self):self.done(QDialog.Rejected)
