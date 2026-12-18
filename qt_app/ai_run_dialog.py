from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize,Qt,QThreadPool,Signal
from PySide6.QtWidgets import (
    QAbstractItemView,QCheckBox,QComboBox,QDialog,QDialogButtonBox,QGridLayout,QGroupBox,
    QHeaderView,QHBoxLayout,QLabel,QProgressBar,QPushButton,QSpinBox,QTableView,
    QVBoxLayout,QWidget,
)

from core import (
    OperationJournal,PreparationOptions,PreparationRunResult,
    UnifiedPreparationService,USER_DATA_DIR,configured_plain_language_backend,
    configured_wd_backends,
)

from .components import (
    ContextHelpButton,DisclosureButton,IncrementalResultModel,IncrementalResultRow,ai_estimate_text,
    bounded_window_size,compact_button,set_progress_bar,show_operation_in_progress,
    window_status_footer,
)
from .dependency_dialog import ensure_capability
from .modal_feedback import FeedbackEnabledDialog
from .help_content import section_help
from .workers import CancelableProgressCallTask


RUN_AI_SELECTION_HINT = (
    "Review which checked images should get AI tags or descriptions before starting. "
    "Run AI skips reading existing text files and embedded metadata."
)


_OUTCOME_LABELS={
    "completed":"Completed",
    "partial":"Partial",
    "skipped":"Already current",
    "conflicted":"Conflict held",
    "failed":"Failed",
}


class RunAIDialog(FeedbackEnabledDialog):
    """One shared, cancellable AI-only workflow for every image surface."""

    feedback_workflow="Run AI"
    images_changed=Signal(object)

    def __init__(
        self,state,settings,images,*,owner: str,scope: str="selection",
        active_image: str | Path | None=None,pool=None,parent=None,
        preselect: str="",force: bool=False,journal=None,
        history_operation_factory=None,history_opener=None,
        initial_options: PreparationOptions | None=None,scope_admission=None,
    ):
        super().__init__(parent)
        self.state=state
        self.settings=settings
        self.images=tuple(dict.fromkeys(Path(value) for value in images))
        self.owner=str(owner)
        self.scope=str(scope)
        self.active_image=Path(active_image) if active_image else None
        self.pool=pool or QThreadPool.globalInstance()
        self.journal=journal or OperationJournal(
            USER_DATA_DIR/"operation_journal.jsonl"
        )
        self.result_data: PreparationRunResult | None=None
        self.review_requested=False
        self._task=None
        self.history_operation_factory=history_operation_factory
        self.history_opener=history_opener
        self._history_operation=None
        self._history_target=None
        self._setup_opened_for_run=False
        self._submitted_options: PreparationOptions | None=None
        self.scope_admission=scope_admission
        self.latest_retry_result: PreparationRunResult | None=None
        self._latest_retry_dialog: RunAIDialog | None=None
        self.review_paths_requested: tuple[Path,...]=()
        self._ai_reading_busy=False
        self._ai_finishing=False
        self._ai_closed=False
        self.finished.connect(lambda _result:setattr(self,"_ai_closed",True))

        self.setWindowTitle("Run AI")
        self.resize(730,300)
        layout=QVBoxLayout(self)

        heading=QLabel("Run AI on images")
        heading.setObjectName("sectionTitle")
        heading_row=QHBoxLayout()
        heading_row.addWidget(heading,1)
        self.help_button=ContextHelpButton(
            "Run AI",section_help("run-ai-review"),self,
            learning_context="run-ai-review",focus_scope=self,
        )
        heading_row.addWidget(self.help_button)
        layout.addLayout(heading_row)
        self.scope_label=QLabel(self._scope_text())
        self.scope_label.setWordWrap(True)
        self.scope_label.setAccessibleName(self.scope_label.text())
        layout.addWidget(self.scope_label)
        self.retry_context=QLabel(
            "Only images that failed in the previous run are included. "
            "Review the options; nothing starts until you choose Run AI."
        )
        self.retry_context.setWordWrap(True)
        self.retry_context.setVisible(self.scope=="retry")
        layout.addWidget(self.retry_context)

        choices=QGroupBox("Generate")
        choice_layout=QGridLayout(choices)
        self.tags=QCheckBox("AI Tags")
        self.tags.setChecked(preselect in {"","tags","both"})
        self.tags.setToolTip(
            "Run every enabled AI Tag model and save its typed findings as "
            "reviewable Image Knowledge evidence."
        )
        self.descriptions=QCheckBox("AI Descriptions")
        self.descriptions.setChecked(preselect in {"","description","descriptions","both"})
        self.descriptions.setToolTip(
            "Run the preferred AI Description model and save its result as a "
            "reviewable finding."
        )
        choice_layout.addWidget(self.tags,0,0)
        choice_layout.addWidget(self.descriptions,0,1)
        self.confirm_tags=QCheckBox("Confirm Matching Tags Automatically")
        self.confirm_tags.setChecked(bool(getattr(settings,"auto_merge_ai_tags",False)))
        self.confirm_tags.setToolTip(
            "Confirm only known Tags supported by the configured independent-vote "
            "minimum when they introduce no conflict. Ambiguous results stay in review."
        )
        choice_layout.addWidget(self.confirm_tags,1,0,1,2)
        layout.addWidget(choices)

        details=QWidget()
        details_layout=QVBoxLayout(details)
        details_layout.setContentsMargins(0,0,0,0)
        freshness=QWidget()
        freshness_layout=QGridLayout(freshness)
        freshness_layout.setContentsMargins(0,0,0,0)
        freshness_layout.addWidget(QLabel("Reuse results for"),0,0)
        self.age_value=QSpinBox()
        self.age_value.setRange(1,999)
        self.age_value.setValue(max(1,int(getattr(settings,"prepare_ai_skip_value",7))))
        freshness_layout.addWidget(self.age_value,0,1)
        self.age_unit=QComboBox()
        self.age_unit.addItem("Hours","hours")
        self.age_unit.addItem("Days","days")
        unit=str(getattr(settings,"prepare_ai_skip_unit","days"))
        self.age_unit.setCurrentIndex(max(0,self.age_unit.findData(unit)))
        freshness_layout.addWidget(self.age_unit,0,2)
        self.force=QCheckBox("Force a Fresh Run")
        self.force.setChecked(bool(force))
        self.force.setToolTip(
            "Ignore matching current AI results and replace them with a fresh run. "
            "Use this after changing models or generation settings."
        )
        freshness_layout.addWidget(self.force,0,3)
        freshness_layout.setColumnStretch(4,1)
        details_layout.addWidget(freshness)
        if initial_options is not None:
            self.tags.setChecked(initial_options.suggest_sdxl_tags)
            self.descriptions.setChecked(initial_options.suggest_plain_language)
            self.confirm_tags.setChecked(initial_options.confirms_safe_tags)
            self.age_value.setValue(initial_options.skip_ai_value)
            index=self.age_unit.findData(initial_options.skip_ai_unit)
            if index>=0:
                self.age_unit.setCurrentIndex(index)
            self.force.setChecked(initial_options.force_all_ai)

        self.policy=QLabel()
        self.policy.setObjectName("mutedLabel")
        self.policy.setWordWrap(True)
        layout.addWidget(self.policy)
        self.estimate=QLabel()
        self.estimate.setObjectName("mutedLabel")
        self.estimate.setWordWrap(True)
        details_layout.addWidget(self.estimate)
        from .ai_runtime_controls import runtime_policy_text
        self.runtime_memory_note=QLabel(runtime_policy_text(self.settings))
        self.runtime_memory_note.setWordWrap(True)
        self.runtime_memory_note.setAccessibleName("AI runtime memory policy")
        details_layout.addWidget(self.runtime_memory_note)
        self.details_button=DisclosureButton("Show Run Options","Hide Run Options",details)
        self.details_button.toggled.connect(self._resize_for_state)
        layout.addWidget(self.details_button,0,Qt.AlignLeft)
        layout.addWidget(details)

        self.summary=QLabel()
        self.summary.setWordWrap(True)
        self.summary.setAccessibleName("AI run outcome summary")
        self.summary.hide()
        layout.addWidget(self.summary)

        self.result_title=QLabel("Per-image outcomes")
        self.result_title.setObjectName("sectionTitle")
        self.result_title.hide()
        layout.addWidget(self.result_title)

        from .ai_runtime_controls import TaskMemoryHoldPanel
        self.memory_hold=TaskMemoryHoldPanel(self)
        layout.addWidget(self.memory_hold)
        self._memory_retry_options=None
        self.results=QTableView()
        self.results.setAccessibleName("Per-image AI outcomes")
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
        self.results.hide()
        layout.addWidget(self.results,1)
        self.more_button=compact_button(QPushButton("Show More"))
        self.more_button.clicked.connect(self.result_model.fetch_more)
        self.more_button.hide()
        layout.addWidget(self.more_button,0,Qt.AlignRight)
        self.result_model.counts_changed.connect(
            lambda loaded,total:self.more_button.setVisible(loaded<total)
        )

        self.progress=QProgressBar()
        self.progress.hide()
        layout.addWidget(self.progress)
        from .components import bind_status_footer
        bind_status_footer(self,self.progress,title="AI analysis")
        self.reading_status=QLabel()
        self.reading_status.setWordWrap(True)
        self.reading_status.setTextFormat(Qt.PlainText)
        self.reading_status.setObjectName("mutedLabel")
        self.reading_status.setAccessibleName("AI reading and return status")
        layout.addWidget(self.reading_status)
        self.buttons=QDialogButtonBox(QDialogButtonBox.Cancel)
        self.cancel_button=self.buttons.button(QDialogButtonBox.Cancel)
        self.cancel_button.clicked.connect(self._cancel_or_close)
        self.review_button=compact_button(
            self.buttons.addButton("Review Findings…",QDialogButtonBox.ActionRole)
        )
        self.review_button.clicked.connect(self._review)
        self.review_button.hide()
        self.history_button=compact_button(self.buttons.addButton("Review AI Changes…",QDialogButtonBox.ActionRole))
        self.history_button.clicked.connect(self._open_history)
        self.history_button.hide()
        self.retry_history_button=compact_button(self.buttons.addButton(
            "Review Retry AI Changes…",QDialogButtonBox.ActionRole,
        ))
        self.retry_history_button.clicked.connect(self._open_retry_history)
        self.retry_history_button.hide()
        self.retry_button=compact_button(self.buttons.addButton(
            "Review Failed Images for Retry…",QDialogButtonBox.ActionRole,
        ))
        self.retry_button.clicked.connect(self._open_failed_retry)
        self.retry_button.hide()
        self.run_button=compact_button(
            self.buttons.addButton("Run AI",QDialogButtonBox.AcceptRole),primary=True,
        )
        self.run_button.clicked.connect(self._start)
        layout.addWidget(self.buttons)

        self.tags.toggled.connect(self._choices_changed)
        self.descriptions.toggled.connect(self._choices_changed)
        self.confirm_tags.toggled.connect(self._choices_changed)
        self.force.toggled.connect(self._choices_changed)
        self.age_value.valueChanged.connect(self._choices_changed)
        self.age_unit.currentIndexChanged.connect(self._choices_changed)
        self._choices_changed()
        self._ai_source_origin=self._ai_reading_source()

    def _ai_reading_source(self):
        def callback(value):
            return (id(getattr(value,"__self__",None)),id(getattr(value,"__func__",value)))
        return (
            id(self.state),id(self.settings),id(getattr(self.state,"knowledge",None)),
            id(getattr(self.state,"ai",None)),id(self.pool),id(self.journal),
            tuple(self.images),self.owner,self.scope,self.active_image,
            callback(self.scope_admission),callback(self.history_operation_factory),callback(self.history_opener),
        )

    def _ai_readers(self):
        from shiboken6 import isValid
        return tuple(child for child in self.findChildren(QDialog)
                     if isValid(child) and (child.property("collectigenLearningLibraryOwner")
                                            or child.property("collectigenLearningSearchOwner")))

    def _ai_reading_context(self):
        return (self._ai_reading_source(),self._options(),id(self._task),id(self.result_data),
                id(self.latest_retry_result),self._history_target,
                tuple(id(child) for child in self._ai_readers()))

    def _ai_reading_notice(self,text):
        self.reading_status.setText(text)

    def _settle_ai_reading(self,*,require_origin=True):
        if self._ai_reading_busy or self._ai_closed:return False
        from .learning_help_search import close_learning_libraries
        self._ai_reading_busy=True
        try:
            context=self._ai_reading_context()
            before=self._ai_readers()
            if (not close_learning_libraries(self)
                    or any(child.isVisible() or child not in before for child in self._ai_readers())):
                self._ai_reading_notice("Finish or save independent reading, then choose the action again. No Run AI, retry or review is queued.")
                return False
            if (context!=self._ai_reading_context()
                    or require_origin and self._ai_source_origin!=self._ai_reading_source()):
                self._ai_reading_notice("The original AI source, options or result changed while reading settled. Review the current scope and choose again; nothing will replay.")
                return False
            return True
        except Exception as error:
            self._ai_reading_notice("Reading could not settle. Keep the original run/result and review the problem before a new action.\n\n"+str(error))
            return False
        finally:
            self._ai_reading_busy=False

    def showEvent(self,event):
        super().showEvent(event)
        self._resize_for_state()

    def _resize_for_state(self,*_):
        screen=self.screen()
        preferred=QSize(730,385 if self.details_button.isChecked() or self.result_data is not None else 300)
        if screen is not None:
            self.resize(bounded_window_size(screen.availableGeometry(),preferred))

    def _scope_text(self) -> str:
        count=len(self.images)
        images="image" if count==1 else "images"
        if self.scope=="retry":
            return f"Retry {count:,} failed {images}"
        if self.scope=="active" and self.active_image is not None:
            return f"Active image: {self.active_image.name}"
        return f"{count:,} selected {images}"

    def _model_ids(self):
        values=[]
        if self.tags.isChecked():
            values.extend(backend.model_id for backend in configured_wd_backends(self.settings))
        if self.descriptions.isChecked():
            values.append(str(getattr(self.settings,"plain_language_model","")))
        return [value for value in values if value]

    def _choices_changed(self,*_):
        enabled=self.tags.isChecked() or self.descriptions.isChecked()
        self.run_button.setEnabled(enabled and self._task is None)
        self.confirm_tags.setEnabled(self.tags.isChecked() and self._task is None)
        minimum=max(2,int(getattr(self.settings,"wd_consensus_minimum",2)))
        if self.tags.isChecked() and self.confirm_tags.isChecked():
            policy=(
                f"Known tags that receive at least {minimum:,} independent votes can be confirmed automatically. "
                "Conflicts and uncertain findings stay in review."
            )
        else:
            policy="Generated results remain review findings until you confirm them."
        if self.force.isChecked():
            policy+=" Matching results will be replaced by a fresh run."
        else:
            unit=self.age_unit.currentText().casefold()
            if self.age_value.value()==1:
                unit=unit.removesuffix("s")
            policy+=(
                f" Matching results up to {self.age_value.value():,} "
                f"{unit} old will be reused."
            )
        self.policy.setText(policy if enabled else "Choose AI Tags, AI Descriptions, or both.")
        self.estimate.setText(ai_estimate_text(
            self.settings,len(self.images),self._model_ids(),
        ) if enabled else "Choose AI Tags, AI Descriptions, or both.")

    def _options(self) -> PreparationOptions:
        return PreparationOptions(
            read_external_evidence=False,
            suggest_sdxl_tags=self.tags.isChecked(),
            suggest_plain_language=self.descriptions.isChecked(),
            confirm_safe_tags=self.tags.isChecked() and self.confirm_tags.isChecked(),
            prepare_preferred_descriptions=False,
            skip_ai_value=self.age_value.value(),
            skip_ai_unit=str(self.age_unit.currentData() or "days"),
            force_all_ai=self.force.isChecked(),
            minimum_tag_votes=max(2,int(getattr(self.settings,"wd_consensus_minimum",2))),
            count_external_evidence_vote=True,
        )

    def _start(self):
        if self._task is not None or not self.images:
            return
        if not self._settle_ai_reading():return
        reading_context=self._ai_reading_context()
        self._setup_opened_for_run=False
        if self.scope_admission is not None and not self.scope_admission(self.images,self):
            self.summary.setText("The exact image scope changed. No AI run started; correct the source and review this selection again.")
            self.summary.show()
            return
        try:
            # Preflight saved-history storage before offering model setup. This
            # object remains local until the later scope/readiness gates pass.
            pending_history=self.history_operation_factory(self.images) if self.history_operation_factory is not None else None
        except Exception as exc:
            self.summary.setText(f"Saved history needs attention: {exc}\nReview history storage in Settings or narrow the selection. No AI run started.")
            self.summary.show()
            return
        ready=self._ensure_capabilities()
        if (ready or self._setup_opened_for_run) and self.scope_admission is not None and not self.scope_admission(self.images,self):
            self.summary.setText(
                "The image scope changed during model setup or before launch. No AI run or "
                "history capture started. Cancel this review, refresh the image workspace, "
                "and select current images before opening Run AI again. If you restore this "
                "exact selection instead, choose Run AI again here."
            )
            self.summary.show()
            return
        if not ready:
            self.summary.setText(
                "AI model setup is still needed. No AI run started; this selection and its "
                "choices are retained. Choose Run AI again to reopen Setup. After the models "
                "are ready, review this scope and choose Run AI once more."
            )
            self.summary.show()
            return
        if self._setup_opened_for_run:
            self.summary.setText(
                "AI models are ready. No AI run started. Check the selected images and "
                "choices, then choose Run AI again."
            )
            self.summary.show()
            return
        if reading_context!=self._ai_reading_context():
            self._ai_reading_notice("The original source, choices or reading changed during admission. No AI run started; review this scope and choose Run AI again.")
            return
        self._history_operation=pending_history
        started,active=self.state.begin_long_operation(
            self.owner,f"Running AI for {len(self.images):,} image(s)",resource="gpu",
        )
        if not started:
            show_operation_in_progress(self,active)
            if self.scope=="retry":
                self.summary.setText(
                    f"Another task is still working: {active}. No retry started. "
                    "Keep this failed-only selection and choose Run AI again when it finishes."
                )
                self.summary.show()
            return
        if self.scope=="retry":
            self.summary.hide()
            window_status_footer(self).show_message("")
        self._history_target=(tuple(self.images),self._history_operation.operation_id) if self._history_operation is not None else None
        options=self._memory_retry_options or self._options()
        self._memory_retry_options=None
        self.memory_hold.clear()
        self._submitted_options=options
        import copy
        self._submitted_memory_settings=copy.deepcopy(vars(self.settings))
        tag_backends=configured_wd_backends(self.settings) if options.suggest_sdxl_tags else []
        description_backend=(
            configured_plain_language_backend(self.settings)
            if options.suggest_plain_language else None
        )
        service=UnifiedPreparationService(
            self.state.knowledge,self.state.ai,
            journal=self.journal,
        )

        def run(progress,should_cancel):
            return service.run(
                self.images,options,tag_backends=tag_backends,
                description_backend=description_backend,
                minimum_tag_agreement=max(
                    2,int(getattr(self.settings,"wd_consensus_minimum",2)),
                ),
                progress=progress,should_cancel=should_cancel,
                **({"history_operation":self._history_operation} if self._history_operation is not None else {}),
            )

        self._set_busy(True)
        task=CancelableProgressCallTask(run)
        self._task=task
        task.signals.progress.connect(self._progress)
        task.signals.complete.connect(self._complete)
        task.signals.cancelled.connect(self._cancelled)
        task.signals.failed.connect(self._failed)
        self.pool.start(task)

    def _ensure_capabilities(self) -> bool:
        if self.tags.isChecked() and not ensure_capability(
            self,self.settings,"wd","AI Tags",
            on_setup_opened=self._mark_model_setup_opened,
        ):
            return False
        if self.descriptions.isChecked() and not ensure_capability(
            self,self.settings,"joy","AI Descriptions",
            on_setup_opened=self._mark_model_setup_opened,
        ):
            return False
        return True

    def _mark_model_setup_opened(self):
        self._setup_opened_for_run=True

    def _set_busy(self,busy: bool):
        self.history_button.setEnabled(not busy)
        for widget in (
            self.tags,self.descriptions,self.confirm_tags,self.force,
            self.age_value,self.age_unit,
        ):
            widget.setEnabled(not busy)
        self.run_button.setEnabled(not busy and (
            self.tags.isChecked() or self.descriptions.isChecked()
        ))
        self.cancel_button.setText("Cancel Safely" if busy else "Close")
        self.cancel_button.setEnabled(True)
        if busy:
            set_progress_bar(
                self.progress,detail="Starting local AI…",unknown_text="Starting local AI…",
            )
            self.progress.show()
        else:
            self.progress.hide()
            self._choices_changed()

    def _progress(self,current: int,total: int,label: str):
        self.state.update_long_operation(self.owner,current,total,label)
        set_progress_bar(
            self.progress,current,total,detail=label,unit="work steps",
            scope=self.scope_label.text(),unknown_text="Running local AI…",
        )

    def _complete(self,result: PreparationRunResult):
        self.state.finish_long_operation(self.owner)
        self._task=None
        self.result_data=result
        self._set_busy(False)
        self._show_result(result)
        self.images_changed.emit(tuple(self.images))

    def _show_memory_hold(self,errors):
        from .ai_runtime_controls import memory_hold_detail
        from dataclasses import replace
        detail=memory_hold_detail(errors)
        options=self._submitted_options
        if not detail or options is None:
            self.memory_hold.clear();return False
        scope=tuple(self.images)
        baseline=self._options()
        self.memory_hold.hold(detail,self.settings,options,
            scope_description=f"{len(scope):,} reviewed image(s); selected AI stages and quality unchanged",
            retry=self._retry_memory_request,
            settings_snapshot=getattr(self,"_submitted_memory_settings",None),
            is_current=lambda:tuple(self.images)==scope and self._options()==baseline and self._task is None,
            before_action=self._settle_ai_reading,
        )
        return True

    def _retry_memory_request(self,options):
        if not self._settle_ai_reading():return
        self._memory_retry_options=options
        try:self._start()
        finally:self._memory_retry_options=None

    def _show_result(self,result: PreparationRunResult):
        from .ai_runtime_controls import ai_result_headline
        held=self._show_memory_hold([] if result.cancelled else [*result.errors,*(error for outcome in result.outcomes for error in outcome.errors)])
        counts=result.outcome_counts()
        prefix=("Saved history needs recovery; completed changes were kept. " if result.history_interrupted else
                "Paused safely. " if result.cancelled else ai_result_headline(result)+". ")
        self.summary.setText(
            prefix
            +f"{counts['completed']:,} completed  •  {counts['partial']:,} partial  •  "
            +f"{counts['skipped']:,} already current  •  "
            +f"{counts['conflicted']:,} conflicted  •  {counts['failed']:,} failed"
        )
        self.summary.show()
        rows=[]
        for outcome in result.outcomes:
            label=_OUTCOME_LABELS.get(outcome.status,outcome.status.title())
            detail=outcome.detail()
            rows.append(IncrementalResultRow(
                stable_id=str(outcome.image),
                columns=(outcome.image.name,label,detail),
                tooltip=f"{outcome.image}\n{detail}",
                accessible_text=f"{outcome.image.name}; {label}; {detail}",
            ))
        self.result_model.set_rows(rows)
        self.result_title.show()
        self.results.show()
        self._resize_for_state()
        self.review_button.setVisible(bool(result.review_paths))
        self.run_button.hide()
        self.history_button.setVisible(self._history_target is not None and self.history_opener is not None)
        self.retry_button.setVisible(bool(self._failed_retry_paths(result)))

    def _failed_retry_paths(self,result: PreparationRunResult) -> tuple[Path,...]:
        if result.cancelled or result.history_interrupted or result.images!=len(self.images):
            return ()
        if len(result.outcomes)!=len(self.images):
            return ()
        outcomes={outcome.image:outcome for outcome in result.outcomes}
        if len(outcomes)!=len(self.images) or set(outcomes)!=set(self.images):
            return ()
        return tuple(path for path in self.images if outcomes[path].status=="failed")

    def _open_failed_retry(self):
        if (self._task is not None or self.result_data is None
                or self.latest_retry_result is not None
                or (self._latest_retry_dialog is not None
                    and self._latest_retry_dialog._history_target is not None)):
            return
        if not self._settle_ai_reading():return
        reading_context=self._ai_reading_context()
        paths=self._failed_retry_paths(self.result_data)
        if not paths:
            self.retry_button.hide()
            return
        if self.scope_admission is not None and not self.scope_admission(paths,self):
            self.summary.setText(
                "The failed-image selection is not ready. The original report remains below; "
                "correct its source before opening another review."
            )
            return
        if reading_context!=self._ai_reading_context():
            self._ai_reading_notice("The original failed-only scope or reading changed during admission. No retry review opened; choose again after reviewing the result.")
            return
        child=RunAIDialog(
            self.state,self.settings,paths,owner=self.owner,scope="retry",
            pool=self.pool,parent=self,journal=self.journal,
            history_operation_factory=self.history_operation_factory,
            history_opener=self.history_opener,
            initial_options=self._submitted_options or self._options(),
            scope_admission=self.scope_admission,
        )
        self._latest_retry_dialog=child
        child.images_changed.connect(self.images_changed.emit)
        child.exec()
        latest=child.latest_retry_result or child.result_data
        if latest is None and child._history_target is None:
            return
        self.latest_retry_result=latest
        self.retry_button.hide()
        self.result_title.setText("Original run outcomes (before retry)")
        self.retry_history_button.setVisible(
            child._latest_history_dialog() is not None and self.history_opener is not None
        )
        if latest is not None:
            counts=latest.outcome_counts()
            self.summary.setText(self.summary.text()+
                f"\nLatest failed-only retry: {counts['completed']:,} completed, "
                f"{counts['partial']:,} partial, {counts['conflicted']:,} conflicted, "
                f"{counts['failed']:,} failed. Original per-image outcomes remain below."
            )
            self.review_button.setVisible(bool(latest.review_paths))
            self.review_button.setText("Review Retry Findings…")
        else:
            self.summary.setText(self.summary.text()+
                "\nThe retry stopped without a complete result. Review its saved changes "
                "before starting another run; the original report remains below."
            )
            self.review_button.hide()
        if child.review_requested and latest is not None and latest.review_paths:
            self._review()

    def _open_retry_history(self):
        if not self._settle_ai_reading():return
        child=self._latest_retry_dialog
        if child is not None:
            target=child._latest_history_dialog()
            if target is not None:
                target._open_history()

    def _latest_history_dialog(self):
        child=self._latest_retry_dialog
        if child is not None:
            latest=child._latest_history_dialog()
            if latest is not None:
                return latest
        return self if self._history_target is not None else None

    def _open_history(self):
        if self._task is None and self._history_target is not None and self.history_opener is not None:
            if not self._settle_ai_reading():return
            return self.history_opener(*self._history_target)

    def _cancelled(self):
        self.state.finish_long_operation(self.owner)
        self._task=None
        self._set_busy(False)
        self.summary.setText(
            "AI run cancelled safely. Completed image results remain saved; review saved changes before starting another run."
        )
        self.summary.show()
        self.history_button.setVisible(self._history_target is not None and self.history_opener is not None)
        self.images_changed.emit(tuple(self.images))

    def _failed(self,message: str):
        self.state.finish_long_operation(self.owner)
        self._task=None
        self._set_busy(False)
        held=self._show_memory_hold([message])
        self.summary.setText(
            ("AI held for GPU memory. Review the visible memory choices.\n\n" if held else "AI could not finish. Completed image results remain saved.\n\n")+str(message)
        )
        self.summary.show()
        self.history_button.setVisible(self._history_target is not None and self.history_opener is not None)
        self.images_changed.emit(tuple(self.images))

    def _review(self):
        self._finish_ai(QDialog.Accepted,review=True)

    def _finish_ai(self,result,*,review=False):
        if self._ai_finishing or self._ai_closed:return
        if self._task is not None:
            if result==QDialog.Rejected:self._cancel_or_close()
            return
        self._ai_finishing=True
        previous=(self.review_requested,self.review_paths_requested)
        try:
            if not self._settle_ai_reading(require_origin=review):return
            if review:
                returned=self.latest_retry_result or self.result_data
                paths=tuple(returned.review_paths) if returned is not None else ()
                if not paths:
                    self._ai_reading_notice("This returned run has no remaining review scope. No other images will be substituted.")
                    return
                self.review_paths_requested=paths
                self.review_requested=True
            QDialog.done(self,result)
        except Exception as error:
            self._ai_reading_notice("The original AI result could not return safely. Keep its outcomes and review this problem before retrying.\n\n"+str(error))
        finally:
            if not self._ai_closed:
                self.review_requested,self.review_paths_requested=previous
            self._ai_finishing=False

    def done(self,result):
        self._finish_ai(result)

    def accept(self):
        self.done(QDialog.Accepted)

    def _cancel_or_close(self):
        if self._task is not None:
            self.state.request_long_operation_cancel(self.owner)
            self._task.cancel()
            self.cancel_button.setText("Cancelling…")
            self.cancel_button.setEnabled(False)
            return
        self.reject()

    def reject(self):
        self.done(QDialog.Rejected)
