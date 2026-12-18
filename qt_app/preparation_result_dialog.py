from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize,Qt
from PySide6.QtWidgets import (
    QAbstractItemView,QDialog,QDialogButtonBox,QHeaderView,QHBoxLayout,QLabel,QPushButton,
    QTableView,QVBoxLayout,
)

from .components import (
    ContextHelpButton,IncrementalResultModel,IncrementalResultRow,bounded_window_size,
    compact_button,counted_noun,
)
from .modal_feedback import FeedbackEnabledDialog
from .help_content import section_help


_OUTCOME_LABELS={
    "completed":"Completed",
    "partial":"Partial",
    "skipped":"Already current",
    "conflicted":"Conflict held",
    "failed":"Failed",
}


def should_show_preparation_results(result) -> bool:
    """Keep routine one-image completion in its existing editing surface."""
    if "outcomes" not in result or result.get("preparation_undo_complete"):
        return False
    outcomes=result["outcomes"]
    return not (
        result.get("processed")==1
        and not result.get("cancelled")
        and not result.get("errors")
        and not result.get("recovery_required")
        and len(outcomes)==1
        and outcomes[0].get("status") in {"completed","skipped"}
    )


class PreparationResultDialog(FeedbackEnabledDialog):
    """Bounded, exact-scope result handoff shared by Prepare surfaces."""

    feedback_workflow="Prepare results"

    def __init__(self,result,*,parent=None):
        super().__init__(parent)
        self.result_data=dict(result or {})
        self.review_paths=tuple(dict.fromkeys(
            Path(value) for value in self.result_data.get("review_paths",())
        ))
        self.review_requested=False
        self._reading_completion_busy=False
        self._result_closed=False
        self.finished.connect(lambda _result:setattr(self,"_result_closed",True))
        self._result_origin=(self.result_data,self.review_paths)

        self.setWindowTitle("Prepare results")
        self.resize(980,700)
        layout=QVBoxLayout(self)

        heading=QLabel(
            "Preparation paused safely"
            if self.result_data.get("cancelled") else "Preparation complete"
        )
        heading.setObjectName("sectionTitle")
        heading_row=QHBoxLayout()
        heading_row.addWidget(heading,1)
        self.help_button=ContextHelpButton(
            "Prepare results",section_help("preparation-results"),self,
            learning_context="preparation-results",focus_scope=self,window_modal=True,
        )
        heading_row.addWidget(self.help_button)
        layout.addLayout(heading_row)

        summary_lines=[
            str(value) for value in self.result_data.get("summary_lines",())
            if str(value).strip()
        ]
        self.summary=QLabel(
            "\n".join(summary_lines)
            or f"Processed {counted_noun(self.result_data.get('processed',0),'image')}."
        )
        self.summary.setWordWrap(True)
        self.summary.setAccessibleName("Prepare outcome summary")
        layout.addWidget(self.summary)

        self.result_count=QLabel()
        self.result_count.setObjectName("mutedLabel")
        self.result_count.setAccessibleName("Loaded Prepare outcome count")
        layout.addWidget(self.result_count)

        self.results=QTableView()
        self.results.setAccessibleName("Per-image Prepare outcomes")
        self.results.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.results.setSelectionMode(QAbstractItemView.SingleSelection)
        self.results.setAlternatingRowColors(True)
        self.results.verticalHeader().hide()
        self.result_model=IncrementalResultModel(
            ("Image","Outcome","Details"),page_size=200,parent=self,
        )
        self.results.setModel(self.result_model)
        header=self.results.horizontalHeader()
        header.setSectionResizeMode(0,QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1,QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2,QHeaderView.Stretch)
        layout.addWidget(self.results,1)

        self.more_button=compact_button(QPushButton("Show More"))
        self.more_button.setAccessibleName("Show more Prepare outcomes")
        self.more_button.clicked.connect(self.result_model.fetch_more)
        layout.addWidget(self.more_button,0,Qt.AlignRight)

        self.reading_status=QLabel()
        self.reading_status.setWordWrap(True)
        self.reading_status.setTextFormat(Qt.PlainText)
        self.reading_status.setAccessibleName("Prepare results reading status")
        layout.addWidget(self.reading_status)
        buttons=QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.Close).clicked.connect(self.reject)
        self.review_button=compact_button(buttons.addButton(
            f"Review Remaining Images ({len(self.review_paths):,})…",
            QDialogButtonBox.ActionRole,
        ))
        self.review_button.setAccessibleName("Review remaining prepared images")
        self.review_button.setToolTip(
            "Open only the images from this Prepare run that still have review findings."
        )
        self.review_button.clicked.connect(self._review)
        self.review_button.setVisible(bool(self.review_paths))
        layout.addWidget(buttons)

        self.result_model.counts_changed.connect(self._counts_changed)
        self.result_model.set_rows(self._rows())

    def _rows(self):
        rows=[]
        outcomes=self.result_data.get("outcomes",())
        for index,outcome in enumerate(outcomes if isinstance(outcomes,list) else ()):
            if not isinstance(outcome,dict):
                continue
            image=Path(str(outcome.get("image") or ""))
            status=str(outcome.get("status") or "")
            label=_OUTCOME_LABELS.get(status,status.replace("_"," ").title() or "Unknown")
            detail=str(outcome.get("detail") or "No changes were needed.")
            stable_id=str(image) or f"outcome-{index}"
            rows.append(IncrementalResultRow(
                stable_id=stable_id,
                columns=(image.name or "Unknown image",label,detail),
                tooltip=f"{image}\n{detail}",
                accessible_text=f"{image.name or 'Unknown image'}; {label}; {detail}",
            ))
        return rows

    def _counts_changed(self,loaded: int,total: int):
        self.result_count.setText(
            f"Showing {loaded:,} of {total:,} per-image outcome(s)"
        )
        self.more_button.setVisible(loaded<total)

    def _review(self):
        self._finish_result(QDialog.Accepted,review=True)

    def _finish_result(self,result,*,review=False):
        if self._reading_completion_busy or self._result_closed:return
        from .learning_help_search import close_learning_libraries
        from shiboken6 import isValid
        def readers():
            return tuple(child for child in self.findChildren(QDialog)
                         if isValid(child) and (child.property("collectigenLearningLibraryOwner")
                                                or child.property("collectigenLearningSearchOwner")))
        self._reading_completion_busy=True
        previous=self.review_requested
        try:
            source=self.result_data
            paths=self.review_paths
            before=readers()
            if (not close_learning_libraries(self)
                    or any(child.isVisible() or child not in before for child in readers())):
                self.reading_status.setText("Finish or save independent reading, then choose the action again. No review is queued.")
                return
            if source is not self.result_data or paths!=self.review_paths:
                self.reading_status.setText("The original result or review scope changed while reading settled. Review the current report before continuing.")
                return
            if review:
                if (source is not self._result_origin[0]
                        or paths!=self._result_origin[1] or not paths):
                    self.reading_status.setText("The original review scope is unavailable. No other images will be substituted.")
                    return
                self.review_requested=True
            QDialog.done(self,result)
        except Exception as error:
            self.reading_status.setText("The result could not return safely. Original outcomes remain here; finish reading and review the problem before retrying.\n\n"+str(error))
        finally:
            if not self._result_closed:self.review_requested=previous
            self._reading_completion_busy=False

    def done(self,result):
        self._finish_result(result)

    def accept(self):
        self.done(QDialog.Accepted)

    def reject(self):
        self.done(QDialog.Rejected)

    def showEvent(self,event):
        super().showEvent(event)
        screen=self.screen()
        if screen is not None:
            self.resize(bounded_window_size(screen.availableGeometry(),QSize(980,700)))
