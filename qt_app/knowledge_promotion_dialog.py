from __future__ import annotations

from copy import deepcopy

from PySide6.QtCore import Qt,QSignalBlocker
from PySide6.QtWidgets import (
    QDialog,QDialogButtonBox,QHBoxLayout,QLabel,QLineEdit,QMessageBox,QPushButton,
    QTreeWidget,QTreeWidgetItem,QVBoxLayout,
)
from .status_notifications import FooterMessageBox as QMessageBox

from core.knowledge_promotion import KnowledgePromotionService
from .components import RangeCheckTreeWidget
from .modal_feedback import FeedbackEnabledDialog


class KnowledgePromotionDialog(FeedbackEnabledDialog):
    """Maintainer review for portable local knowledge becoming release defaults."""

    feedback_workflow = "Knowledge promotion review"

    def __init__(self,app_root,parent=None,*,candidates=None,selected_fields_only=False):
        super().__init__(parent); self.service=KnowledgePromotionService(app_root); self.candidates=list(candidates) if candidates is not None else self.service.candidates(); self.by_id={item.id:item for item in self.candidates}; self.selected_fields_only=bool(selected_fields_only)
        self.setWindowTitle("Review selected values for future releases" if self.selected_fields_only else "Propose Local Changes as Future Defaults"); self.resize(1180,760)
        layout=QVBoxLayout(self)
        heading=QLabel(
            "Review selected future defaults"
            if self.selected_fields_only else
            "Propose local changes as future defaults"
        )
        heading.setObjectName("sectionTitle")
        from .components import ContextHelpButton
        from .help_content import section_help
        header=QHBoxLayout(); header.addWidget(heading,1)
        self.help_button=ContextHelpButton(
            "Review future defaults",section_help("future-defaults-review"),self,
            learning_context="future-defaults-review",focus_scope=self,
        )
        header.addWidget(self.help_button); layout.addLayout(header)
        intro=QLabel(
            "Review the selected working values that should become shipped defaults for future CollectiGen releases. Only the selected settings are overlaid on each current shipped record; other local differences stay local. Nothing changes until you apply the checked promotion."
            if self.selected_fields_only else
            "Choose eligible local System Knowledge changes that should become defaults in future CollectiGen releases. Image paths, observation history, and machine-specific Metadata are removed. Nothing changes until you apply the checked proposal."
        )
        intro.setWordWrap(True); layout.addWidget(intro)
        self.summary=QLabel(); self.summary.setObjectName("mutedLabel"); layout.addWidget(self.summary)
        self.search=QLineEdit(); self.search.setPlaceholderText("Search candidates by name, type, or change…"); self.search.textChanged.connect(self.filter_rows); layout.addWidget(self.search)
        selection_controls=QHBoxLayout(); recommended=QPushButton("Check Recommended"); recommended.clicked.connect(self.check_recommended); clear=QPushButton("Clear Selection"); clear.clicked.connect(lambda:self.set_all(False)); selection_controls.addWidget(recommended); selection_controls.addWidget(clear); selection_controls.addStretch(1); layout.addLayout(selection_controls)
        self.tree=RangeCheckTreeWidget(); self.tree.setHeaderLabels(("Include","Type","Name","Change","Review note")); self.tree.setRootIsDecorated(False); self.tree.setAlternatingRowColors(True); layout.addWidget(self.tree,1); self.tree.blockSignals(True)
        items=[]
        for candidate in self.candidates:
            note=" ".join(candidate.warnings)
            item=QTreeWidgetItem(("",candidate.detail,candidate.label,candidate.change,note)); item.setData(0,Qt.UserRole,candidate.id); item.setFlags(item.flags()|Qt.ItemIsUserCheckable); item.setCheckState(0,Qt.Checked if candidate.selected_by_default else Qt.Unchecked); items.append(item)
        self.tree.addTopLevelItems(items); self.tree.blockSignals(False); self.tree.itemChanged.connect(self.selection_changed)
        for column,width in enumerate((90,170,280,145,360)): self.tree.setColumnWidth(column,width)
        self.validation=QLabel(); self.validation.setWordWrap(True); self.validation.setObjectName("mutedLabel"); layout.addWidget(self.validation)
        controls=QHBoxLayout(); controls.addStretch(1)
        self.exclude_button=QPushButton("Exclude Unchecked…"); self.exclude_button.clicked.connect(self.record_exclusions); controls.addWidget(self.exclude_button)
        self.exclude_button.setVisible(not self.selected_fields_only)
        self.apply_button=QPushButton("Apply to Future Defaults…"); self.apply_button.setProperty("primary",True); self.apply_button.clicked.connect(self.apply); controls.addWidget(self.apply_button); layout.addLayout(controls)
        buttons=QDialogButtonBox(QDialogButtonBox.Close); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
        self._promotion_busy=False; self._promotion_delivered=False
        self._promotion_stale=False; self._promotion_uncertain=False
        self._promotion_outcome=None; self._promotion_query=""; self._promotion_receipt=""
        self._promotion_selection_buttons=(recommended,clear)
        self._promotion_service_paths=tuple(getattr(self.service,name,None) for name in ('root','user','defaults'))
        self._promotion_source=(self.candidates,tuple(self.candidates),deepcopy(self.candidates),
            self.by_id,self.service,self.parent(),self.selected_fields_only)
        self._promotion_rows=tuple((item,tuple(item.text(i) for i in range(5)),
            item.data(0,Qt.UserRole),item.flags()) for item in self._items())
        self._promotion_checks=self._check_states()
        self._refresh_selection()

    def _check_states(self):
        return tuple(item.checkState(0) for item in self._items())

    def _restore_checks(self,states):
        # Keep the Qt sender alive, including stock range/Space interactions.
        blocker=QSignalBlocker(self.tree)
        for item,state in zip(self._items(),states): item.setCheckState(0,state)
        del blocker

    def _promotion_current(self):
        candidates,objects,content,by_id,service,parent,mode=self._promotion_source
        try:
            return (self.candidates is candidates and len(self.candidates)==len(objects)
                and all(a is b for a,b in zip(self.candidates,objects))
                and self.candidates==content and self.by_id is by_id
                and len(by_id)==len(objects) and all(by_id.get(item.id) is item for item in objects)
                and self.service is service and self.parent() is parent
                and tuple(getattr(service,name,None) for name in ('root','user','defaults'))==self._promotion_service_paths
                and self.selected_fields_only==mode
                and tuple((item,tuple(item.text(i) for i in range(5)),item.data(0,Qt.UserRole),item.flags())
                    for item in self._items())==self._promotion_rows)
        except (AttributeError,RuntimeError,TypeError): return False

    def _promotion_view(self):
        return (self._check_states(),self.search.text(),tuple(item.isHidden() for item in self._items()))

    def _promotion_settle_reading(self,message):
        from .learning_help_search import close_learning_libraries
        try:ready=close_learning_libraries(self)
        except Exception:
            self._promotion_hold("Independent reading could not finish. Review its open windows, then deliberately retry the action.")
            return False
        if not ready:self._promotion_hold(message)
        return ready

    def _promotion_hold(self,message,*,stale=False):
        self._promotion_stale |= stale
        if self._promotion_outcome is not None:
            self.summary.setText("This review is completed. Close it before starting another proposal.")
            self.validation.setText(self._promotion_receipt+("\n"+message if message!=self._promotion_receipt else ""))
        else:self.validation.setText(message)
        if self._promotion_stale or self._promotion_uncertain or self._promotion_outcome is not None:
            self.apply_button.setEnabled(False); self.exclude_button.setEnabled(False)
            self.tree.setEnabled(False); self.search.setEnabled(False)
            for button in self._promotion_selection_buttons:button.setEnabled(False)

    def _promotion_begin(self):
        if self._promotion_busy or self._promotion_delivered:return False
        if self._promotion_stale or self._promotion_uncertain or self._promotion_outcome is not None:return False
        self._promotion_busy=True
        before=self._promotion_view()
        if not self._promotion_settle_reading("Finish or save independent reading first, then deliberately choose this action again."):
            self._promotion_busy=False; return False
        if not self._promotion_current():
            self._promotion_hold("This proposal changed during review. Close and open a fresh review before changing future defaults or exclusions.",stale=True)
            self._promotion_busy=False; return False
        if self._promotion_view()!=before or self._check_states()!=self._promotion_checks:
            self._promotion_hold("The reviewed selection changed while reading. Review it and deliberately choose the action again.",stale=True)
            self._promotion_busy=False; return False
        return True

    def _promotion_confirmed(self,before):
        # Confirmation runs a nested event loop. New reading and source drift
        # must be settled before the original service receives the frozen subset.
        if not self._promotion_settle_reading("Finish or save independent reading first, then deliberately choose this action again."):return False
        if not self._promotion_current() or self._promotion_view()!=before:
            self._promotion_hold("This proposal changed during confirmation. Close and open a fresh review before applying it.",stale=True); return False
        return True

    def done(self,result):
        if self._promotion_busy or self._promotion_delivered:return
        self._promotion_busy=True
        try:
            if not self._promotion_settle_reading("Finish or save independent reading before closing. Completed changes will not run again."):return
        finally:self._promotion_busy=False
        self._promotion_delivered=True
        QDialog.done(self,result)

    def checked(self):
        return [self.by_id[str(item.data(0,Qt.UserRole))] for item in self._items() if item.checkState(0)==Qt.Checked]

    def unchecked(self):
        return [self.by_id[str(item.data(0,Qt.UserRole))] for item in self._items() if item.checkState(0)!=Qt.Checked]

    def _items(self): return [self.tree.topLevelItem(index) for index in range(self.tree.topLevelItemCount())]

    def filter_rows(self,text: str):
        blocker=QSignalBlocker(self.search); self.search.setText(self._promotion_query); del blocker
        if not self._promotion_begin():return
        try:
            self.tree.reset_range_anchor()
            query=text.strip().casefold()
            for item in self._items(): item.setHidden(bool(query and query not in " ".join(item.text(column) for column in range(1,5)).casefold()))
            self._promotion_query=text
            blocker=QSignalBlocker(self.search); self.search.setText(text); del blocker
        finally:self._promotion_busy=False

    def set_all(self,checked: bool):
        if not self._promotion_begin():return
        try:
            self._restore_checks(tuple(Qt.Checked if checked else Qt.Unchecked for item in self._items()))
            self._promotion_checks=self._check_states(); self._refresh_selection()
        finally:self._promotion_busy=False

    def check_recommended(self):
        if not self._promotion_begin():return
        try:
            self._restore_checks(tuple(Qt.Checked if self.by_id[str(item.data(0,Qt.UserRole))].selected_by_default else Qt.Unchecked for item in self._items()))
            self._promotion_checks=self._check_states(); self._refresh_selection()
        finally:self._promotion_busy=False

    def selection_changed(self,*_):
        proposed=self._check_states(); self._restore_checks(self._promotion_checks)
        if not self._promotion_begin():return
        try:
            self._restore_checks(proposed); self._promotion_checks=proposed; self._refresh_selection()
        finally:self._promotion_busy=False

    def _refresh_selection(self):
        chosen=self.checked(); warnings=self.service.validate(chosen)
        candidate_word="change" if len(self.candidates)==1 else "changes"
        self.summary.setText(f"{len(self.candidates):,} eligible local {candidate_word} • {len(chosen):,} checked")
        if not chosen:
            self.validation.setText(
                "Check one or more candidates to validate and apply as future defaults."
            )
        elif warnings:
            preview="\n".join(f"• {value}" for value in warnings[:6]); extra=f"\n• …and {len(warnings)-6:,} more" if len(warnings)>6 else ""
            self.validation.setText("Resolve these references by checking their related knowledge or excluding the dependent record:\n"+preview+extra)
        else: self.validation.setText("Checked knowledge passes portable-reference validation.")
        self.apply_button.setEnabled(bool(chosen) and not warnings)
        self.exclude_button.setEnabled(bool(self.unchecked()))

    def record_exclusions(self):
        if self.selected_fields_only or not self._promotion_begin():return
        try:
            rejected=self.unchecked()
            if not rejected:return
            before=self._promotion_view()
            if QMessageBox.question(self,"Record reviewed exclusions",f"Remember these {len(rejected):,} unchecked versions as deliberately excluded from release defaults?\n\nOnly candidate and payload hashes are stored. Names, captions, image paths, and observation Metadata are not copied into the exclusion ledger. A later edited version will appear for review again.")!=QMessageBox.Yes:return
            if not self._promotion_confirmed(before):return
            try: count=self.service.record_exclusions(rejected)
            except Exception as exc:
                self._promotion_uncertain=True
                self._promotion_hold("Exclusions could not be confirmed. Close and review the exclusion ledger before opening a new proposal.")
                QMessageBox.critical(self,"Could not record exclusions",str(exc)); return
            self._promotion_outcome=("exclusions",count)
            self._promotion_receipt=f"Recorded {count:,} exact reviewed exclusion(s). Close this completed review;the operation will not run again."
            self._promotion_hold(self._promotion_receipt)
            QMessageBox.information(self,"Exclusions recorded",f"Recorded {count:,} exact reviewed exclusion(s). Later corrected versions will still return for review.")
        finally:self._promotion_busy=False
        self.accept()

    def apply(self):
        if not self._promotion_begin():return
        try:
            chosen=self.checked(); warnings=self.service.validate(chosen)
            if not chosen: return
            if warnings: QMessageBox.warning(self,"Resolve references","The checked knowledge still contains unresolved references."); return
            before=self._promotion_view()
            if QMessageBox.question(self,"Apply checked future defaults",f"Write {len(chosen):,} checked reusable record(s) into versioned application defaults?\n\nA timestamped backup of every changed default file will be created first.")!=QMessageBox.Yes:return
            if not self._promotion_confirmed(before):return
            try: report=self.service.apply(chosen)
            except Exception as exc:
                self._promotion_uncertain=True
                self._promotion_hold("Promotion could not be confirmed. Close and review the saved defaults and backup before opening a new proposal.")
                QMessageBox.critical(self,"Promotion failed",str(exc)); return
            self._promotion_outcome=("promotion",report)
            self._promotion_receipt=f"Applied {sum(report.promoted.values()):,} reusable record(s). Backup: {report.backup}. Close this completed review;the operation will not run again."
            self._promotion_hold(self._promotion_receipt)
            details="\n".join(f"{kind.replace('_',' ').title()}: {count:,}" for kind,count in sorted(report.promoted.items()))
            QMessageBox.information(self,"Future defaults applied",f"Applied {sum(report.promoted.values()):,} reusable record(s) to future defaults.\n\n{details}\n\nBackup: {report.backup}")
        finally:self._promotion_busy=False
        self.accept()
