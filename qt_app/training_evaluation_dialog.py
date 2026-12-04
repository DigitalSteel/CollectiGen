"""Saved, deliberate comparisons over the canonical Generate workflow."""
from __future__ import annotations

from pathlib import Path
import hashlib
import io
from copy import deepcopy

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QMessageBox, QComboBox,
    QSizePolicy, QSplitter, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from core.generation_planning import load_plan, save_plan, recover_plan
from core.training_evaluation import (KEY, create_evaluation, evaluation_cells, matched_results,
    review_cell, template_summary, prepare_missing_batch)
from core.training_process import _read
from .gallery import ProtectedImageView
from .modal_feedback import FeedbackEnabledDialog
from .workers import CoordinatedCallTask


class TrainingEvaluationDialog(FeedbackEnabledDialog):
    generationRequested = Signal(object)
    templateRequested = Signal()
    batchRequested = Signal(object)
    editorCloseReady = Signal()

    def __init__(self, jobs, service, template_provider, *, settings=None, run_id="", parent=None, batch_review_only=False):
        super().__init__(parent)
        self.jobs, self.service, self.template_provider = jobs, service, template_provider
        self.run_id = run_id
        self.session = None
        self.path = None
        self.digest = None
        self.cells = ()
        self.results = {}
        self._task = None
        self._evaluation_outcomes = ()
        self._evaluation_finishing = False
        self._evaluation_outcome_held = False
        self._saved_evaluation = None
        self._prepared_comparison = None
        self._evaluation_reading_busy = False
        self._evaluation_completion_busy = False
        self._evaluation_observation_busy = False
        self._evaluation_completion_refused = False
        self._evaluation_result_delivered = False
        self._evaluation_cancel_requested = False
        self._evaluation_shell_close_pending = False
        self._evaluation_saved_continuation = None
        self._evaluation_intent_busy = False
        self._evaluation_source_held = False
        self._closing = False
        self._serial = 0
        self._editor_selection = []
        self._evaluation_source_held = False
        self._observation_baseline = (False, '')
        self._restoring_selection = False
        self._template_plan = None
        self.setWindowTitle("Training Evaluation")
        self.resize(1180, 790)
        layout = QVBoxLayout(self)
        from .components import ContextHelpButton
        from .help_content import section_help
        header=QHBoxLayout();header.addWidget(QLabel('Compare training results'));header.addStretch()
        self.help_button=ContextHelpButton('Training comparison',section_help('training-comparison'),
            self,learning_context='training-comparison',focus_scope=self)
        header.addWidget(self.help_button);layout.addLayout(header)
        intro = QLabel("Freeze reviewed Generate settings, create samples there, then compare verified results. Personal observations do not measure model quality.")
        intro.setWordWrap(True); layout.addWidget(intro)
        self.workflow_step=QLabel();self.workflow_step.setWordWrap(True)
        self.workflow_step.setTextFormat(Qt.PlainText);layout.addWidget(self.workflow_step)
        top = QHBoxLayout()
        self.open_generate = QPushButton("Set Up Template in Generate…")
        self.open_generate.clicked.connect(self._open_template)
        self.open_saved = QPushButton("Open Saved Evaluation…")
        self.open_saved.clicked.connect(self._open)
        self.recover_saved = QPushButton("Recover Interrupted Save…")
        self.recover_saved.clicked.connect(self._recover)
        top.addWidget(self.open_saved); top.addStretch()
        layout.addLayout(top)
        self.spec = QWidget(); form = QFormLayout(self.spec)
        self.spec.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Maximum)
        self.prompts = QPlainTextEdit(); self.prompts.setPlaceholderText("One evaluation prompt per line, up to eight")
        self.prompts.setMaximumHeight(82)
        self.prompts.setAccessibleName("Fixed evaluation prompts")
        self.seeds = QLineEdit("42"); self.seeds.setAccessibleName("Fixed evaluation seeds")
        self.strengths = QLineEdit("0.5, 1.0"); self.strengths.setAccessibleName("LoRA strengths")
        self.template_details = QLabel('No template selected. Set up Generate, then use its settings here.')
        self.template_details.setWordWrap(True); self.template_details.setTextFormat(Qt.PlainText)
        self.use_template = QPushButton('Use Reviewed Generate Settings')
        self.use_template.clicked.connect(self._use_template)
        template_actions=QWidget();template_row=QHBoxLayout(template_actions);template_row.setContentsMargins(0,0,0,0)
        template_row.addWidget(self.open_generate);template_row.addWidget(self.use_template)
        form.addRow('1. Reviewed template',template_actions);form.addRow(self.template_details)
        form.addRow('2. Fixed prompts',self.prompts);form.addRow('Seeds',self.seeds)
        form.addRow('LoRA strengths',self.strengths)
        self.create = QPushButton("Save Fixed Comparison…")
        self.create.clicked.connect(self._create)
        form.addRow(self.create); layout.addWidget(self.spec)
        self.summary = QLabel("Set up the base model, LoRAs, size, sampler and other fixed settings in Generate first.")
        self.summary.setWordWrap(True); self.summary.setTextFormat(Qt.PlainText); layout.addWidget(self.summary)
        self.no_results = QLabel(
            "No verified comparison images yet. Queue missing samples in Generate, "
            "review and start that queue there, then refresh verified results here."
        )
        self.no_results.setWordWrap(True)
        self.no_results.setTextFormat(Qt.PlainText)
        layout.addWidget(self.no_results)
        splitter = QSplitter(Qt.Horizontal)
        self.results_splitter = splitter
        self.items = QTreeWidget(); self.items.setRootIsDecorated(False)
        self.items.setHeaderLabels(["Variant", "Prompt / seed", "Result"])
        self.items.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.items.header().setSectionResizeMode(QHeaderView.Stretch)
        self.items.setAccessibleName("Evaluation images; select two rows to compare")
        self.items.itemSelectionChanged.connect(self._selected)
        splitter.addWidget(self.items)
        previews = QWidget(); previews_layout = QHBoxLayout(previews)
        self.preview_panel = previews
        self.previews = [ProtectedImageView(settings=settings), ProtectedImageView(settings=settings)]
        self.preview_titles = []
        for view in self.previews:
            column=QWidget();column_layout=QVBoxLayout(column);column_layout.setContentsMargins(0,0,0,0)
            title=QLabel('Select a verified result');title.setWordWrap(True);title.setTextFormat(Qt.PlainText)
            self.preview_titles.append(title);column_layout.addWidget(title);column_layout.addWidget(view,1)
            previews_layout.addWidget(column)
        splitter.addWidget(previews); splitter.setSizes([440,700]); layout.addWidget(splitter,1)
        self.empty_space=QWidget();layout.addWidget(self.empty_space,1)
        note_panel = QWidget()
        note_row = QHBoxLayout(note_panel)
        note_row.setContentsMargins(0, 0, 0, 0)
        self.note_panel = note_panel
        self.favorite = QCheckBox("Favorite")
        self.notes = QLineEdit(); self.notes.setMaxLength(4000); self.notes.setPlaceholderText("Personal note about the selected verified result")
        self.save_note = QPushButton("Save Observation"); self.save_note.clicked.connect(self._save_note)
        note_row.addWidget(self.favorite); note_row.addWidget(self.notes,1); note_row.addWidget(self.save_note)
        layout.addWidget(note_panel)
        actions = QHBoxLayout()
        self.refresh = QPushButton("Refresh Verified Results"); self.refresh.clicked.connect(self.refresh_results)
        self.generate = QPushButton("Review Selected Image in Generate…")
        self.generate.clicked.connect(self._generate)
        self.batch = QComboBox(); self.batch.setAccessibleName('Comparison queue batch')
        self.batch.setMinimumContentsLength(14)
        self.batch.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.batch_review_only = batch_review_only
        self.queue_missing = QPushButton('Review Missing Samples…' if batch_review_only else 'Queue Missing Samples…')
        self.queue_missing.setToolTip(
            'Save or reopen the comparison batch and open its first sample in Generate.'
            if batch_review_only else
            'Prepare or reopen this batch in Generate. Review readiness and explicitly start its sequential queue there.'
        )
        self.queue_missing.clicked.connect(self._queue_missing)
        self.cancel = QPushButton("Cancel Check"); self.cancel.clicked.connect(self._cancel)
        self.preview_button=QPushButton('Preview Comparison');self.preview_button.clicked.connect(self.preview_selected)
        close = QDialogButtonBox(QDialogButtonBox.Close); close.rejected.connect(self.reject)
        for control in (self.refresh,self.batch,self.queue_missing,self.cancel,close): actions.addWidget(control)
        layout.addLayout(actions)
        self.expert_toggle = QCheckBox("Show selected-image tools")
        self.expert_toggle.setToolTip(
            "Select one row to review its exact prompt and seed in Generate. "
            "Opening the draft does not start generation."
        )
        self.expert_toggle.toggled.connect(self._update)
        layout.addWidget(self.expert_toggle)
        layout.addWidget(self.generate, 0, Qt.AlignLeft)
        self.status = QLabel("No evaluation loaded."); self.status.setWordWrap(True); self.status.setTextFormat(Qt.PlainText)
        layout.addWidget(self.status)
        footer=QHBoxLayout();footer.addWidget(self.cancel);footer.addStretch();footer.addWidget(close)
        layout.addLayout(footer)
        self.notes.textChanged.connect(self._update);self.favorite.toggled.connect(self._update)
        self._update()

    def _launch(self, label, work, done, *, operation=None, acknowledge=None):
        if (self._task is not None or self._closing or self._evaluation_finishing
                or self._evaluation_outcome_held or self._evaluation_reading_busy
                or self._evaluation_result_delivered or self._evaluation_source_held): return
        context=self.evaluation_handoff_context()
        returned=[]
        def run(job):
            value=work(job)
            if operation is not None:returned.append(value)
            return value
        task = CoordinatedCallTask(self.jobs,label,run,resource="io")
        self._evaluation_cancel_requested=False
        self._task = task; self.status.setText(label); self._update()
        def finish(value=None,error=""):
            self._finished(task,done,value,error,operation=operation,
                           returned=returned,acknowledge=acknowledge,context=context)
        task.signals.complete.connect(lambda value:finish(value))
        task.signals.failed.connect(lambda error:finish(error=str(error)))
        task.signals.cancelled.connect(lambda:finish(error="Check cancelled."))
        try: task.start()
        except Exception as exc:
            if self._task is task:
                # Admission may already have happened. Retain the observer rather
                # than inventing a terminal signal and permitting a duplicate save.
                self.status.setText('Work startup remains unconfirmed. Keep this window open '
                    'until the original work settles; do not retry. '+str(exc)[:2000])
                self._update()

    def _finished(self,task,done,value,error="",*,operation=None,returned=(),acknowledge=None,context=None):
        if self._task is not task:return
        self._task=None
        self._evaluation_finishing=True
        try:
            source_ready=context is None or self._evaluation_context_current(context,finishing=True)
            if operation is not None and returned:
                value=returned[0]
                outcome={'kind':operation,'result':value,'acknowledged':False,
                         'error':'','terminal_error':str(error)[:2000]}
                self._evaluation_outcomes=(*self._evaluation_outcomes,outcome)
                try:
                    acknowledge(value)
                    outcome['acknowledged']=True
                except Exception as exc:
                    outcome['error']=str(exc)[:2000]
                    self._evaluation_outcome_held=True;self._closing=False
                    self.status.setText('A saved comparison outcome was returned but could not be '
                        'acknowledged. Its exact result is retained; nothing was retried. '+outcome['error'])
                    return
            elif operation is not None and not error:
                self._evaluation_outcome_held=True;self._closing=False
                self.status.setText('Work ended without a confirmed saved outcome. Keep the original '
                    'comparison for review; nothing was retried.')
                return
            if not source_ready:
                self._closing=False;self._evaluation_shell_close_pending=False
                return
            settled=self.evaluation_handoff_context()
            if not self._finish_evaluation_reading():
                self._closing=False;self._evaluation_shell_close_pending=False
                return
            if not self._evaluation_context_current(settled,finishing=True):return
            if self._closing:
                return
            if error:
                known=('The comparison queue is retained. Choose Queue Missing Samples to reopen '
                    'it for review in Generate; starting generation is a separate decision. '
                    if operation=='batch' else
                    f'The saved comparison is retained at {value[1]}. Open that saved comparison to review it. '
                    if operation in ('create','recover') and returned else
                    'Your submitted observation is saved. Any newer edits still need Save. '
                    if operation=='observation' and returned else '') if returned else ''
                self.status.setText(known+('Work also reported: ' if known else '')+str(error)[:2000])
            else:
                # Acknowledgement is complete. Explicit continuations may now
                # start their own task (for example Save then Open Another).
                self._evaluation_finishing=False
                try:done(value)
                except Exception as exc:
                    if operation is not None:self._evaluation_outcome_held=True
                    self.status.setText(('The saved comparison outcome is retained; its display or '
                        'handoff failed. Nothing was retried. ' if operation is not None else '')+str(exc)[:2000])
        finally:
            self._evaluation_finishing=False
            self._update()
            self._flush_evaluation_continuation()
            self._drain_evaluation_close()

    def _acknowledge_saved_evaluation(self,value):
        self._saved_evaluation=value

    def _acknowledge_prepared_comparison(self,value):
        self._prepared_comparison=value

    def evaluation_handoff_context(self):
        refs=(self.session,self._template_plan,self.service,self.jobs,self.template_provider,
              self._evaluation_outcomes,self.parent())
        values=deepcopy((self.session.to_dict() if self.session is not None else None,
            self._template_plan.to_dict() if self._template_plan is not None else None,
            self.path,self.digest,self.run_id,getattr(self,'required_resource',''),self.results,
            tuple(self._editor_selection),tuple(self._selection()),self._observation_baseline,
            self.favorite.isChecked(),self.notes.text(),self.prompts.toPlainText(),
            self.seeds.text(),self.strengths.text(),self.batch.currentData()))
        return refs,values

    def _evaluation_context_current(self,context,*,finishing=False):
        now=self.evaluation_handoff_context()
        if (self._evaluation_source_held or self._evaluation_result_delivered
                or self._task is not None or (self._closing and not finishing)
                or any(a is not b for a,b in zip(now[0],context[0])) or now[1]!=context[1]):
            self._evaluation_source_held=True;self._closing=False
            self._evaluation_shell_close_pending=False;self._evaluation_saved_continuation=None
            self.status.setText('The comparison source changed while choosing this action. '
                'Known saves and queues are retained. Close and reopen the exact comparison '
                'before another action; your current observation draft is preserved.')
            self._update();return False
        return True

    def confirm_evaluation_handoff(self,context):
        if self._evaluation_reading_busy or self._evaluation_result_delivered:return False
        return self._finish_evaluation_reading() and self._evaluation_context_current(context)

    def _evaluation_intent(self,action):
        if (self._evaluation_intent_busy or self._evaluation_reading_busy
                or self._evaluation_completion_busy or self._evaluation_observation_busy
                or self._evaluation_finishing or self._evaluation_result_delivered
                or self._evaluation_source_held or self._evaluation_outcome_held
                or self._closing or self._task is not None):return False
        self._evaluation_intent_busy=True
        try:
            context=self.evaluation_handoff_context();self._update()
            if not self.confirm_evaluation_handoff(context):return False
            action();return True
        finally:
            self._evaluation_intent_busy=False;self._update()
            self._flush_evaluation_continuation();self._drain_evaluation_close()

    def _open_template(self):
        if self.session is None:
            self._evaluation_intent(lambda:self.templateRequested.emit())

    def _use_template(self):
        if self.session is None:self._evaluation_intent(self._use_template_after_reading)

    def _use_template_after_reading(self):
        context=self.evaluation_handoff_context()
        try:
            template=self.template_provider()
            if template is None:raise ValueError("Open Generate and review a template with exact registered resources first.")
            if not self.confirm_evaluation_handoff(context):return
            summary=template_summary(template)
            self._template_plan=template.fork()
            self.template_details.setText(summary)
            self.summary.setText('Enter fixed prompts, seeds and LoRA strengths, then save this comparison.')
            self.status.setText('Template selected. These settings stay fixed even if Generate changes.')
        except Exception as exc:self.status.setText(str(exc)[:2000])
        self._update()

    def _create(self):
        if self.session is None:self._evaluation_intent(self._create_after_reading)

    def _create_after_reading(self):
        if not self._allow_observation_change(self._create):return
        context=self.evaluation_handoff_context()
        try:
            template=self._template_plan
            if template is None:raise ValueError('Use Reviewed Generate Settings before saving the comparison.')
            session=create_evaluation(template,prompts=self.prompts.toPlainText().splitlines(),
                seeds=[int(s.strip()) for s in self.seeds.text().split(',')],
                strengths=[float(s.strip()) for s in self.strengths.text().split(',')],
                loras=[r for r in template.request.resources if r.role=='lora'],run_id=self.run_id)
        except Exception as exc:self.status.setText(str(exc)[:2000]); return
        destination,_=QFileDialog.getSaveFileName(self,"Save Training Evaluation","","Evaluation plan (*.json)")
        if not destination:return
        if not self.confirm_evaluation_handoff(context):return
        path=Path(destination)
        # Creation never overwrites another evaluation or ordinary generation plan.
        def work(job):
            if job.cancel_requested:raise InterruptedError("Saving evaluation cancelled.")
            if path.exists():raise ValueError("Choose a new evaluation filename; existing plans are preserved.")
            digest=save_plan(path,session,expected_digest=hashlib.sha256(b'<absent>').hexdigest())
            return session,path,digest
        self._launch("Save evaluation specification",work,self._loaded,
                     operation='create',acknowledge=self._acknowledge_saved_evaluation)

    def _open(self):
        self._evaluation_intent(self._open_after_reading)

    def _open_after_reading(self):
        if not self._allow_observation_change(self._open):return
        context=self.evaluation_handoff_context()
        path,_=QFileDialog.getOpenFileName(self,"Open Training Evaluation","","Evaluation plan (*.json)")
        if not path:return
        if not self.confirm_evaluation_handoff(context):return
        def work(job):
            if job.cancel_requested:raise InterruptedError("Opening evaluation cancelled.")
            session=load_plan(path); evaluation_cells(session)
            self._check_saved_scope(session)
            return session,Path(path),session.storage_digest
        self._launch("Open saved evaluation",work,self._loaded)

    def _loaded(self,value):
        self._check_saved_scope(value[0])
        self.session,self.path,self.digest=value
        self._template_plan=None
        self.cells=evaluation_cells(self.session); self.results={}
        self.batch.clear()
        for start in range(0,len(self.cells),32):
            self.batch.addItem(f'Images {start+1}–{min(start+32,len(self.cells))}',start//32)
        self.spec.hide()
        count = len(self.cells)
        image_label = "1 fixed image" if count == 1 else f"{count} fixed images"
        preview_hint = ("Select a verified row to preview it, or two to compare."
                        if count > 1 else "Select the verified row to preview it.")
        batch_hint = ("Review Missing Samples saves the batch and opens its first sample in offline Generate."
                      if self.batch_review_only else
                      "Queue batches contain at most 32 images and require review in Generate.")
        self.summary.setText(f"{image_label} · {self.path.name}\n{template_summary(self.session)}\n"
                             f"{preview_hint} {batch_hint}")
        self._render()
        self.status.setText(
            "Saved comparison ready. Choose Review Missing Samples to open the first sample for review."
            if self.batch_review_only else
            "Saved comparison ready. Queue missing samples in Generate, then refresh verified results here."
        )
        self._update()

    def _recover(self):
        self._evaluation_intent(self._recover_after_reading)

    def _recover_after_reading(self):
        if not self._allow_observation_change(self._recover):return
        context=self.evaluation_handoff_context()
        path,_=QFileDialog.getOpenFileName(self,"Select Evaluation Plan to Recover","","Evaluation plan (*.json)")
        if not path:return
        if not self.confirm_evaluation_handoff(context):return
        def work(job):
            if job.cancel_requested:raise InterruptedError('Recovery cancelled before changes.')
            if self.run_id or getattr(self, 'required_resource', ''):
                try:
                    prior=load_plan(path); evaluation_cells(prior)
                except (OSError, ValueError, RuntimeError) as exc:
                    raise ValueError('This scoped review cannot establish the saved plan identity before recovery. Use the general Training evaluation recovery to inspect it.') from exc
                self._check_saved_scope(prior)
            recover_plan(path)
            session=load_plan(path);evaluation_cells(session)
            self._check_saved_scope(session)
            return session,Path(path),session.storage_digest
        self._launch('Recover interrupted evaluation save',work,self._loaded,
                     operation='recover',acknowledge=self._acknowledge_saved_evaluation)

    def _check_saved_scope(self, session):
        spec = session.target_context.get(KEY, {})
        if self.run_id and spec.get('run_id') != self.run_id:
            raise ValueError('This saved evaluation belongs to another training run. Open it from the general Training evaluation workspace.')
        required = getattr(self, 'required_resource', '')
        if required and required not in {row.get('resource', {}).get('id')
                for row in spec.get('variants', ()) if isinstance(row, dict)
                and isinstance(row.get('resource'), dict)}:
            raise ValueError('This saved evaluation does not include the selected training LoRA. Choose its exact comparison or use the general Training evaluation workspace.')

    def _render(self):
        self._editor_selection=[]; self._observation_baseline=(False,'')
        self.items.clear()
        for cell in self.cells:
            rows=self.results.get(cell.key,[])
            ready=[r for r in rows if r['path']]
            state=("Verified" if ready else "Check in Generate History"
                   if any(r['state']=="Check in Generate History" for r in rows)
                   else "Settings changed" if any(not r['comparable'] for r in rows)
                   else rows[-1]['state'] if rows else "Not generated")
            item=QTreeWidgetItem([cell.label,f"{cell.prompt[:80]} / {cell.seed}",state])
            item.setToolTip(1,cell.prompt); item.setData(0,Qt.UserRole,cell.key); self.items.addTopLevelItem(item)

    def _selection(self):
        return [item.data(0,Qt.UserRole) for item in self.items.selectedItems()]

    def _result(self,key):
        ready=[r for r in self.results.get(key,[]) if r['path']]
        review=self.session.target_context[KEY]['reviews'].get(key,{}) if self.session else {}
        return next((r for r in ready if r['job_id']==review.get('job_id')
                     and r['sha256']==review.get('output_sha256')),ready[-1] if ready else None)

    def _selected_observation(self, selected):
        if len(selected) != 1 or self.session is None:
            return {}
        key = selected[0]
        result = self._result(key)
        review = self.session.target_context[KEY]['reviews'].get(key, {})
        if (result and result['job_id'] == review.get('job_id')
                and result['sha256'] == review.get('output_sha256')):
            return review
        return {}

    def _selected(self):
        if self._restoring_selection:return
        if not self._evaluation_intent(self._selected_after_reading):
            self._select_keys(self._editor_selection,notify=False)

    def _selected_after_reading(self):
        selected=self._selection()
        if self.has_unsaved_changes():
            # A save belongs to the old cell. Capture its visible selection
            # before starting the worker so its source guard sees the same cell
            # at completion.
            self._select_keys(self._editor_selection,notify=False)
        if not self._allow_observation_change(lambda:self._select_keys(selected)):
            self._select_keys(self._editor_selection,notify=False)
            return
        if self._selection()!=selected:
            self._select_keys(selected,notify=False)
        self._editor_selection=selected
        self._serial+=1
        for view in self.previews:view.hide()
        for title in self.preview_titles:title.setText('Select a verified result')
        selected=self._selection()
        review=self._selected_observation(selected)
        self.favorite.setChecked(review.get('favorite',False)); self.notes.setText(review.get('notes',''))
        self._observation_baseline=(self.favorite.isChecked(),self.notes.text())
        self._update()

    def refresh_results(self):
        self._evaluation_intent(self._refresh_after_reading)

    def _refresh_after_reading(self):
        if not self._allow_observation_change(self.refresh_results):return
        if self.session is None:return
        session=self.session
        def work(job):return matched_results(session,self.service,should_cancel=lambda:job.cancel_requested)
        def show(rows):
            self.results=rows; self._render(); self.status.setText("Verified results refreshed. Select one or two rows, then Preview Comparison.")
        self._launch("Verify evaluation results",work,show)

    def preview_selected(self):
        self._evaluation_intent(self._preview_after_reading)

    def _preview_after_reading(self):
        selected=self._selection()
        if not 1<=len(selected)<=2:return
        rows=[self._result(key) for key in selected]
        if any(row is None for row in rows):return
        serial=self._serial
        def work(job):
            images=[]
            # Recheck receipts and bytes immediately before exposing preview pixels.
            current=matched_results(self.session,self.service,should_cancel=lambda:job.cancel_requested)
            for key,row in zip(selected,rows):
                if row not in current[key]:raise ValueError("The selected result changed; refresh before previewing.")
                raw=_read(Path(row['path']),limit=64*1024**2,
                          should_cancel=lambda:job.cancel_requested)
                if hashlib.sha256(raw).hexdigest()!=row['sha256']:raise ValueError("The evaluation image changed.")
                from PIL import Image
                if len(raw)>64*1024**2:raise ValueError("The evaluation preview exceeds its size limit.")
                with Image.open(io.BytesIO(raw)) as probe:
                    if probe.width*probe.height>32_000_000:
                        raise ValueError("The evaluation preview exceeds its pixel limit.")
                if job.cancel_requested:raise InterruptedError("Evaluation preview cancelled.")
                images.append((raw,row['path']))
            return images
        def show(images):
            if serial!=self._serial:return
            decoded=[]
            for raw,path in images:
                image=QImage.fromData(raw)
                if image.isNull():raise ValueError("A verified evaluation image cannot be decoded.")
                decoded.append((image,path))
            for title,view,key,(image,path) in zip(self.preview_titles,self.previews,selected,decoded):
                cell=next(cell for cell in self.cells if cell.key==key)
                title.setText(f'{cell.label} · Seed {cell.seed}');title.setToolTip(cell.prompt)
                view.set_image(QPixmap.fromImage(image),path); view.show()
            self.status.setText("Fixed-setting comparison. Use temporary reveal for protected images.")
        self._launch("Load verified comparison",work,show)

    def _generate(self):
        self._evaluation_intent(self._generate_after_reading)

    def _generate_after_reading(self):
        if not self._allow_observation_change(self._generate):return
        selected=self._selection()
        if len(selected)!=1:return
        cell=next(c for c in self.cells if c.key==selected[0])
        self.generationRequested.emit(cell.plan)

    def _save_note(self, _checked=False, *, after_save=None):
        self._evaluation_intent(lambda:self._save_note_after_reading(after_save=after_save))

    def _save_note_after_reading(self, *, after_save=None):
        selected=list(self._editor_selection)
        if len(selected)!=1:return
        result=self._result(selected[0])
        if result is None:return
        try:
            updated=review_cell(self.session,selected[0],job_id=result['job_id'],output_sha256=result['sha256'],
                favorite=self.favorite.isChecked(),notes=self.notes.text())
        except Exception as exc:self.status.setText(str(exc));return
        session, path, expected = self.session, self.path, self.digest
        submitted = self.favorite.isChecked(), self.notes.text()
        def work(job):
            if job.cancel_requested:raise InterruptedError("Saving observation cancelled.")
            current=matched_results(session,self.service,should_cancel=lambda:job.cancel_requested)
            if result not in current[selected[0]]:raise ValueError("The reviewed result changed.")
            if job.cancel_requested:raise InterruptedError("Saving observation cancelled.")
            return save_plan(path,updated,expected_digest=expected)
        def saved(digest):
            same_source = self.session is session and self.path == path and self.digest == expected
            same_editor = (list(self._editor_selection) == selected
                           and (self.favorite.isChecked(), self.notes.text()) == submitted)
            if same_source:
                self.session, self.digest = updated, digest
                if list(self._editor_selection) == selected:
                    self._observation_baseline = submitted
            if not same_source or not same_editor:
                self._evaluation_source_held = True
                self.status.setText("The observation was saved to its original comparison. "
                                    "The current view changed. Close and reopen before continuing.")
                return
            self.status.setText("Personal observation saved.")
            if after_save is not None:after_save()
        self._launch("Save evaluation observation",work,saved)

    def _update(self):
        idle=self._task is None and not self._closing and not self._evaluation_source_held
        selected=self._selection()
        has_verified_result=any(row.get('path') for rows in self.results.values() for row in rows)
        selected_result=(self._result(selected[0]) if self.session is not None and len(selected)==1
                         else None)
        self.open_generate.setVisible(self.session is None)
        self.open_generate.setEnabled(idle and self.session is None)
        self.open_saved.setText("Open Another Comparison…" if self.session is not None
                                else "Open Saved Evaluation…")
        for button in (self.open_saved,self.recover_saved):button.setEnabled(idle)
        self.use_template.setEnabled(idle and self.session is None)
        self.create.setEnabled(idle and self.session is None and self._template_plan is not None)
        for control in (self.prompts,self.seeds,self.strengths):
            control.setEnabled(idle and self.session is None)
        self.queue_missing.setEnabled(idle and self.session is not None)
        self.batch.setEnabled(idle and self.session is not None)
        self.batch.setVisible(self.session is not None and self.batch.count()>1)
        self.results_splitter.setVisible(self.session is not None)
        self.empty_space.setVisible(self.session is None)
        self.preview_panel.setVisible(self.session is not None and has_verified_result)
        self.no_results.setVisible(self.session is not None and not has_verified_result)
        if self.session is not None and not has_verified_result:
            if self.results and all(self.results.get(cell.key) for cell in self.cells):
                self.no_results.setText("No verified comparison images yet. Review the existing jobs "
                                        "in Generate History, then refresh verified results here.")
            elif self.batch_review_only:
                self.no_results.setText("No verified comparison images yet. Review Missing Samples opens "
                                        "the first sample for review. Batch submission is unavailable here.")
            else:
                self.no_results.setText("No verified comparison images yet. Queue missing samples in Generate, "
                                        "review and start that queue there, then refresh verified results here.")
        self.note_panel.setVisible(selected_result is not None)
        self.items.setEnabled(idle)
        self.refresh.setEnabled(idle and self.session is not None)
        self.generate.setEnabled(idle and len(selected)==1)
        self.expert_toggle.setVisible(self.session is not None)
        self.generate.setVisible(self.session is not None and self.expert_toggle.isChecked()
                                 and len(selected) == 1)
        for control in (self.refresh, self.queue_missing):
            control.setVisible(self.session is not None)
        self.save_note.setEnabled(idle and selected_result is not None)
        self.favorite.setEnabled(self.save_note.isEnabled());self.notes.setEnabled(self.save_note.isEnabled())
        self.cancel.setVisible(self._task is not None and not self._closing)
        if not hasattr(self,'preview_button'):
            self.preview_button=QPushButton("Preview Comparison")
            self.preview_button.clicked.connect(self.preview_selected)
            self.layout().insertWidget(self.layout().count()-2,self.preview_button)
        self.preview_button.setVisible(self.session is not None and has_verified_result)
        self.preview_button.setEnabled(idle and 1<=len(selected)<=2 and all(self._result(k) for k in selected))
        for index,(title,view) in enumerate(zip(self.preview_titles,self.previews)):
            if view.isHidden():
                title.setText('Choose Preview Comparison to load this result'
                    if index<len(selected) and self._result(selected[index]) is not None
                    else 'Select another verified row for a second preview')
        primary=None
        if self._evaluation_source_held:
            instruction='This comparison source changed. Known outcomes and the current draft are retained; close and reopen the exact comparison.'
        elif self._evaluation_outcome_held:
            instruction='A returned outcome needs acknowledgement review. Preserve its details; new operations are held.'
        elif not idle:
            instruction='Wait for the original work or current decision to settle. A stop request is not an undo.'
        elif self.session is None:
            if self._template_plan is not None:
                instruction='2. Enter fixed prompts and seeds, then Save Fixed Comparison. Saving does not generate images.'
                primary=self.create
            elif self.property('trainingComparisonTemplateReturned'):
                instruction='1. Choose Use Reviewed Generate Settings to freeze this request. Later Generate edits do not change it.'
                primary=self.use_template
            else:
                instruction='1. Set up a template in Generate, then return and choose Use Reviewed Generate Settings.'
                primary=self.open_generate
        elif self.has_unsaved_changes() and selected_result is not None:
            instruction='Save your personal observation before leaving it. This is separate from Save Note in the Learning Library.'
            primary=self.save_note
        elif not has_verified_result:
            instruction='3. Queue missing samples, review and start them in Generate, then return and Refresh Verified Results.'
            primary=self.queue_missing
        elif self.preview_button.isEnabled():
            instruction='4. Preview the selected verified results. Observations remain personal; they are not a quality grade.'
            primary=self.preview_button
        else:
            instruction='4. Select one or two verified rows, then Preview Comparison. Use Ctrl to select a second row.'
        self.workflow_step.setText(instruction)
        for button in (self.open_generate,self.use_template,self.create,self.queue_missing,
                       self.preview_button,self.refresh,self.save_note,self.generate):
            if button.property('primary')!=(button is primary):
                button.setProperty('primary',button is primary)
                button.style().unpolish(button);button.style().polish(button)

    def _cancel(self, *, _reading_ready=False):
        # Keep the completion observer until the worker has actually stopped.
        # CoordinatedCallTask.cancel detaches it and is unsuitable for owned close.
        if not _reading_ready and not self._finish_evaluation_reading():return
        if (self._task is not None and self._task.job_id
                and not self._evaluation_cancel_requested):
            self._evaluation_cancel_requested=True
            self.jobs.cancel(self._task.job_id)

    def reject(self):
        self.done(QDialog.Rejected)

    def done(self,result):
        self._complete_evaluation(result)

    def request_shell_close(self):
        self._complete_evaluation(QDialog.Rejected,shell=True)

    def confirm_shell_close(self):
        if (self._evaluation_completion_busy or self._evaluation_observation_busy
                or self._evaluation_intent_busy):return False
        return self._finish_evaluation_reading()

    def has_refused_shell_close(self):
        return (self._evaluation_completion_refused or self._evaluation_completion_busy
                or self._evaluation_observation_busy or self._evaluation_intent_busy) and not self._evaluation_result_delivered

    def _finish_evaluation_reading(self):
        if self._evaluation_reading_busy:return False
        from .learning_help_search import close_learning_libraries
        self._evaluation_reading_busy=True
        try:
            def readers():
                return tuple(child for child in self.findChildren(QDialog)
                    if child.property('collectigenLearningLibraryOwner')
                    or child.property('collectigenLearningSearchOwner'))
            before=readers()
            try:
                ready=bool(close_learning_libraries(self))
                if any(child not in before for child in readers()):ready=False
            except Exception:ready=False
        finally:self._evaluation_reading_busy=False
        self._evaluation_completion_refused=not ready
        if not ready:
            self._closing=False;self._evaluation_shell_close_pending=False
            self._evaluation_saved_continuation=None
            self.status.setText('Finish or save independent reading, then choose the comparison '
                'action or Close again. Returned saves and queues are retained;closing is not an undo.')
        return ready

    def _complete_evaluation(self,result,*,shell=False):
        if (self._evaluation_result_delivered or self._evaluation_reading_busy
                or self._evaluation_completion_busy or self._evaluation_observation_busy
                or self._evaluation_finishing or self._evaluation_intent_busy):return
        self._evaluation_completion_busy=True
        shell=shell or self._evaluation_shell_close_pending
        self._closing=False;self._evaluation_shell_close_pending=False
        try:
            if not self._allow_observation_change(lambda:self._complete_evaluation(result,shell=shell)):
                self._evaluation_completion_refused=True
                return
            if self._task is not None:
                if result==QDialog.Rejected:
                    self._closing=True;self._evaluation_shell_close_pending=shell
                    self.status.setText('Stopping at a safe comparison boundary. Keep this window '
                        'open until the original work settles;returned saves and queues are retained.')
                    self._cancel(_reading_ready=True)
                else:
                    self.status.setText('Comparison work is active. Wait, or choose Close to request a safe stop.')
                return
            self._closing=False;self._evaluation_shell_close_pending=False
            self._evaluation_result_delivered=True
            QDialog.done(self,result)
            if shell:self.editorCloseReady.emit()
        finally:
            self._evaluation_completion_busy=False;self._update()
            self._flush_evaluation_continuation()
            self._drain_evaluation_close()

    def _flush_evaluation_continuation(self):
        if (self._evaluation_saved_continuation is None or self._task is not None
                or self._evaluation_reading_busy or self._evaluation_observation_busy
                or self._evaluation_completion_busy or self._evaluation_finishing
                or self._evaluation_intent_busy):return
        action=self._evaluation_saved_continuation
        self._evaluation_saved_continuation=None
        if not self._evaluation_result_delivered and self._finish_evaluation_reading():action()

    def _drain_evaluation_close(self):
        if (self._closing and self._task is None and not self._evaluation_completion_busy
                and not self._evaluation_finishing and not self._evaluation_result_delivered):
            if self._evaluation_intent_busy:return
            self._complete_evaluation(QDialog.Rejected,shell=self._evaluation_shell_close_pending)

    def closeEvent(self,event):
        self.reject()
        if self._evaluation_result_delivered:event.accept()
        else:event.ignore()

    def _select_keys(self,selected,*,notify=True):
        self._restoring_selection=True
        for index in range(self.items.topLevelItemCount()):
            item=self.items.topLevelItem(index)
            item.setSelected(item.data(0,Qt.UserRole) in selected)
        self._restoring_selection=False
        if notify:self._selected()

    def _allow_observation_change(self,after_save=None):
        if (self._evaluation_reading_busy or self._evaluation_observation_busy
                or self._evaluation_result_delivered):return False
        if not self._finish_evaluation_reading():return False
        if not self.has_unsaved_changes():
            return True
        if self._task is not None:return False
        buttons = QMessageBox.Discard | QMessageBox.Cancel
        if not self._evaluation_source_held:
            buttons |= QMessageBox.Save
        prompt = ("Discard the unsaved edit and close this comparison?"
                  if self._evaluation_source_held else "Save this observation before leaving it?")
        answer=QMessageBox.question(self,'Unsaved observation',prompt,buttons,QMessageBox.Cancel)
        if answer==QMessageBox.Save:
            self._save_note(after_save=after_save)
            return False
        if answer!=QMessageBox.Discard:return False
        self.favorite.setChecked(self._observation_baseline[0]);self.notes.setText(self._observation_baseline[1])
        return True

    def has_unsaved_changes(self):
        return len(self._editor_selection)==1 and (self.favorite.isChecked(),self.notes.text())!=self._observation_baseline

    def _queue_missing(self):
        self._evaluation_intent(self._queue_missing_after_reading)

    def _queue_missing_after_reading(self):
        if self.session is None or not self._allow_observation_change(self._queue_missing):return
        session=self.session;batch=self.batch.currentData()
        def work(job):
            return prepare_missing_batch(session,self.service,self.service.root,
                batch=batch,should_cancel=lambda:job.cancel_requested)
        def ready(value):
            self.status.setText(
                'Comparison batch saved. Opening the first sample for review…' if self.batch_review_only else
                'Comparison queue retained. Review readiness and start it in Generate; reopening uses this same batch.'
            )
            self.batchRequested.emit(value)
        self._launch('Prepare missing comparison samples',work,ready,
                     operation='batch',acknowledge=self._acknowledge_prepared_comparison)
