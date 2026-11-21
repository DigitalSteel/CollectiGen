from __future__ import annotations

from copy import deepcopy

from PySide6.QtCore import Qt,QSignalBlocker
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QTreeWidgetItem,
    QVBoxLayout,
)

from .components import RangeCheckTreeWidget
from .modal_feedback import FeedbackEnabledDialog


class KnowledgeSafeFixReviewDialog(FeedbackEnabledDialog):
    """Review deterministic System Knowledge changes before applying a subset."""

    feedback_workflow = "Knowledge safe-fix review"

    def __init__(self, report, categories, parent=None):
        super().__init__(parent)
        self.report = report
        self.categories = categories
        self._fix_busy=False;self._fix_delivered=False;self._fix_stale=False
        self._fix_notice="";self._fix_result=None
        self.setWindowTitle("Review Safe Fixes")
        self.resize(980, 620)
        layout = QVBoxLayout(self)
        heading = QLabel("Review deterministic System Knowledge fixes")
        heading.setObjectName("sectionTitle")
        from .components import ContextHelpButton
        from .help_content import section_help
        header=QHBoxLayout();header.addWidget(heading,1)
        self.help_button=ContextHelpButton(
            "Review checked safe fixes",section_help("safe-fix-review"),self,
            learning_context="safe-fix-review",focus_scope=self,
        )
        header.addWidget(self.help_button);layout.addLayout(header)
        intro = QLabel(
            "Check the exact records to change. Nothing is written until Apply Checked "
            "Fixes. The write creates a backup first and never changes Image Knowledge, "
            "captions, Metadata, raw evidence, or image files."
        )
        intro.setWordWrap(True)
        intro.setObjectName("mutedLabel")
        layout.addWidget(intro)
        scope = QLabel(
            "Proposed safe fixes are listed below. Findings that require interpretation "
            "are not automatic and remain in their dedicated Tag Encyclopedia review views."
        )
        scope.setWordWrap(True)
        scope.setObjectName("mutedLabel")
        layout.addWidget(scope)
        self.tree = RangeCheckTreeWidget()
        self.tree.setHeaderLabels(
            ("Apply", "Area", "SDXL Tag or entry", "Proposed change")
        )
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.header().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tree.header().setSectionResizeMode(3, QHeaderView.Stretch)
        by_tag = {}
        for change in report.changes:
            if not change.tag_id:
                continue
            entry = by_tag.setdefault(
                change.tag_id,
                {"display": change.display, "areas": [], "details": []},
            )
            if change.area not in entry["areas"]:
                entry["areas"].append(change.area)
            detail = change.detail
            if change.area == "Category" and change.target_id:
                detail = (
                    f"Assign reviewed category "
                    f"{categories.path_label(change.target_id)}"
                )
            if detail not in entry["details"]:
                entry["details"].append(detail)
        for tag_id, entry in sorted(
            by_tag.items(), key=lambda item: item[1]["display"].casefold()
        ):
            item = QTreeWidgetItem(
                (
                    "",
                    ", ".join(entry["areas"]),
                    entry["display"],
                    "; ".join(entry["details"]),
                )
            )
            item.setData(0, Qt.UserRole, ("tag", tag_id))
            item.setCheckState(0, Qt.Checked)
            self.tree.addTopLevelItem(item)
        for name in sorted(report.discovery_names, key=str.casefold):
            item = QTreeWidgetItem(
                (
                    "",
                    "Discovery",
                    name,
                    "Remove duplicate discovery entry; the SDXL Tag is already known",
                )
            )
            item.setData(0, Qt.UserRole, ("discovery", name))
            item.setCheckState(0, Qt.Checked)
            self.tree.addTopLevelItem(item)
        layout.addWidget(self.tree, 1)
        self.summary = QLabel()
        self.summary.setObjectName("mutedLabel")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.apply_button = buttons.addButton(
            "Apply Checked Fixes", QDialogButtonBox.AcceptRole
        )
        self.apply_button.setProperty("primary", True)
        self.apply_button.clicked.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        # The report is an in-memory review, not saved-authority validation.
        # The existing maintenance owner still revalidates and applies it.
        self._fix_report=report;self._fix_categories=categories;self._fix_parent=self.parent()
        self._fix_report_snapshot=deepcopy(report)
        self._fix_category_labels=self._fix_labels()
        self._fix_rows=tuple((self.tree.topLevelItem(i),self.tree.topLevelItem(i).data(0,Qt.UserRole),tuple(self.tree.topLevelItem(i).text(c) for c in range(4))) for i in range(self.tree.topLevelItemCount()))
        self._fix_checks=self._fix_states()
        self.tree.itemChanged.connect(self._fix_checks_changed)
        self._update_summary()

    def _fix_labels(self):
        return tuple((change.target_id,self.categories.path_label(change.target_id)) for change in self.report.changes if change.area=="Category" and change.target_id)

    def _fix_states(self):
        return tuple(self.tree.topLevelItem(i).checkState(0) for i in range(self.tree.topLevelItemCount()))

    def _fix_restore(self,states):
        # Never reconstruct an item that is currently emitting itemChanged.
        with QSignalBlocker(self.tree):
            for index,state in enumerate(states):
                item=self.tree.topLevelItem(index)
                if item is not None:item.setCheckState(0,state)

    def _fix_current(self):
        try:
            if self._fix_stale or self.report is not self._fix_report or self.categories is not self._fix_categories or self.parent() is not self._fix_parent:return False
            if getattr(self._fix_parent,"_report",self._fix_report) is not self._fix_report or getattr(self._fix_parent,"_task",None) is not None:return False
            if self.report!=self._fix_report_snapshot or self._fix_labels()!=self._fix_category_labels:return False
            if self.tree.topLevelItemCount()!=len(self._fix_rows):return False
            return all(self.tree.topLevelItem(i) is item and item.data(0,Qt.UserRole)==data and tuple(item.text(c) for c in range(4))==texts for i,(item,data,texts) in enumerate(self._fix_rows))
        except (RuntimeError,AttributeError,KeyError,TypeError):return False

    def _fix_hold(self,message,*,stale=False):
        self._fix_notice=message;self._fix_stale=self._fix_stale or stale;self._update_summary()

    def _fix_guard(self,*,require_current=True):
        if self._fix_busy or self._fix_delivered:return False
        if require_current and not self._fix_current():
            self._fix_hold("This report changed. Cancel this review, rescan System Knowledge and review the new proposals.",stale=True);return False
        self._fix_busy=True
        try:
            from .learning_help_search import close_learning_libraries
            if not close_learning_libraries(self):
                self._fix_hold("Finish or save independent reading, then deliberately choose this action again. Nothing will apply automatically.");return False
            if require_current and not self._fix_current():
                self._fix_hold("This report changed while reading. Cancel this review, rescan System Knowledge and review the new proposals.",stale=True);return False
            self._fix_notice="";return True
        finally:self._fix_busy=False

    def _fix_checks_changed(self,*_):
        proposed=self._fix_states()
        self._fix_restore(self._fix_checks)
        if self._fix_guard():
            self._fix_restore(proposed);self._fix_checks=proposed
        self._update_summary()

    def done(self,result):
        if result not in (QDialog.Accepted,QDialog.Rejected) or self._fix_busy or self._fix_delivered:return
        before=self._fix_states()
        if result==QDialog.Accepted and not any(self._checked_values()):
            self._fix_hold("Check at least one exact proposal before applying. Cancel leaves this review without requesting changes.");return
        if not self._fix_guard(require_current=result==QDialog.Accepted):return
        if result==QDialog.Accepted and (self._fix_states()!=before or before!=self._fix_checks):
            self._fix_hold("The checked subset changed while reading. Review it and deliberately choose the action again.");return
        if result==QDialog.Accepted:
            tags,discoveries=self._checked_values();self._fix_result=(frozenset(tags),frozenset(discoveries))
        self._fix_delivered=True
        # Canonical reading was settled above, with reentry and currentness checks.
        QDialog.done(self,result)

    def _checked_values(self):
        tag_ids = set()
        discoveries = set()
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            if item.checkState(0) != Qt.Checked:
                continue
            kind, value = item.data(0, Qt.UserRole)
            (tag_ids if kind == "tag" else discoveries).add(str(value))
        return tag_ids, discoveries

    def selected_tag_ids(self):
        if self._fix_result is not None:return set(self._fix_result[0])
        return self._checked_values()[0]

    def selected_discovery_names(self):
        if self._fix_result is not None:return set(self._fix_result[1])
        return self._checked_values()[1]

    def _update_summary(self, *_):
        tag_ids, discoveries = self._checked_values()
        count = len(tag_ids) + len(discoveries)
        self.summary.setText(
            f"{len(tag_ids):,} SDXL Tag record(s) and {len(discoveries):,} duplicate "
            "discovery entry or entries selected. Unchecked changes remain untouched."
            +("\n"+self._fix_notice if self._fix_notice else "")
        )
        self.apply_button.setEnabled(bool(count) and not self._fix_stale)
