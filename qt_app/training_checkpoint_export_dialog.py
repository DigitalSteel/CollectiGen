"""Explicit checkpoint publication and registration, outside the original run."""
from copy import deepcopy
import hashlib

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from core.training_checkpoint_export import export_checkpoint, register_checkpoint_export
from core.training_process import _bytes
from .modal_feedback import FeedbackEnabledDialog
from .workers import CoordinatedCallTask


class TrainingCheckpointExportDialog(FeedbackEnabledDialog):
    resourceRegistered = Signal(str)
    generationRequested = Signal(str)
    evaluationRequested = Signal(str)
    validationRequested = Signal(object)

    def __init__(self, plan, contract, previous, registry, jobs, parent=None):
        super().__init__(parent)
        self.plan,self.contract,self.previous=plan,deepcopy(contract),deepcopy(previous)
        self.registry,self.jobs=registry,jobs
        self.export=None;self.revision='';self.resource_id=''
        self._task=None;self._closing=False
        self._checkpoint_outcomes=()
        self._checkpoint_finish_busy=False
        self._checkpoint_acknowledgement_held=False
        self._checkpoint_admission_unconfirmed=False
        self._checkpoint_cancel_requested=False
        self._checkpoint_reading_busy=False
        self._checkpoint_result_delivered=False
        self._checkpoint_completion_refused=False
        self._checkpoint_intent_busy=False
        self._checkpoint_source_held=False
        self._checkpoint_generation_dispatch=False
        self._checkpoint_generation_completion=False
        self.setWindowTitle('Export Training Checkpoint');self.resize(900,760)
        layout=QVBoxLayout(self)
        from .components import ContextHelpButton
        from .help_content import section_help
        header=QHBoxLayout()
        title=QLabel('Export a checkpoint for evaluation');title.setObjectName('sectionTitle')
        header.addWidget(title,1)
        self.help_button=ContextHelpButton('Training checkpoint export',section_help('training-checkpoint-export'),self,
            learning_context='training-checkpoint-export',focus_scope=self)
        header.addWidget(self.help_button);layout.addLayout(header)
        self.detail=QLabel(f"Step {previous['step']:,} · Epoch {previous['epoch']:,}\n"
            "Export this verified checkpoint as a separate FP32 LoRA for evaluation. "
            "The original run and its recovery snapshot are retained. Output quality is unmeasured.")
        self.detail.setWordWrap(True);self.detail.setTextFormat(Qt.PlainText);layout.addWidget(self.detail)
        export_title=QLabel('1. Export a separate LoRA');export_title.setObjectName('sectionTitle');layout.addWidget(export_title)
        self.export_button=QPushButton('Choose New Destination and Export…')
        self.export_button.clicked.connect(self._export);layout.addWidget(self.export_button)
        register_title=QLabel('2. Register the exported LoRA');register_title.setObjectName('sectionTitle');layout.addWidget(register_title)
        self.registration_step=QLabel();self.registration_step.setWordWrap(True)
        self.registration_step.setTextFormat(Qt.PlainText);layout.addWidget(self.registration_step)
        registration=QHBoxLayout()
        self.review_button=QPushButton('Review Model Registration')
        self.review_button.clicked.connect(self._review);registration.addWidget(self.review_button)
        self.register_button=QPushButton('Register This Evaluation LoRA')
        self.register_button.clicked.connect(self._register);registration.addWidget(self.register_button)
        layout.addLayout(registration)
        self.generate_button=QPushButton('Use in Generate…')
        self.generate_button.clicked.connect(self._generate);layout.addWidget(self.generate_button)
        self.optional_toggle=QCheckBox('Show optional comparison and held-out validation')
        layout.addWidget(self.optional_toggle)
        self.optional_actions=QWidget();optional=QVBoxLayout(self.optional_actions);optional.setContentsMargins(0,0,0,0)
        optional_intro=QLabel('These open separate reviews. Exporting or registering a LoRA does not measure its output quality.')
        optional_intro.setWordWrap(True);optional_intro.setTextFormat(Qt.PlainText);optional.addWidget(optional_intro)
        optional_buttons=QHBoxLayout()
        self.evaluation_button=QPushButton('Compare Checkpoint in Generate…')
        self.evaluation_button.clicked.connect(self._evaluate);optional_buttons.addWidget(self.evaluation_button)
        self.validation_button=QPushButton('Measure Held-Out Validation…')
        self.validation_button.clicked.connect(self._validate);optional_buttons.addWidget(self.validation_button)
        optional.addLayout(optional_buttons);layout.addWidget(self.optional_actions)
        self.optional_toggle.toggled.connect(self.optional_actions.setVisible);self.optional_actions.hide()
        self.status=QLabel('Choose a new filename outside the retained training run.')
        self.status.setTextFormat(Qt.PlainText);self.status.setWordWrap(True);layout.addWidget(self.status,1)
        buttons=QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject);layout.addWidget(buttons)
        self._update()

    def _update(self):
        idle=(self._task is None and not self._closing and not self._checkpoint_finish_busy
              and not self._checkpoint_acknowledgement_held and not self._checkpoint_result_delivered
              and not self._checkpoint_intent_busy and not self._checkpoint_source_held)
        self.export_button.setEnabled(idle)
        self.review_button.setEnabled(idle and self.export is not None)
        self.register_button.setEnabled(idle and bool(self.revision) and not self.resource_id)
        self.generate_button.setEnabled(idle and bool(self.resource_id))
        self.evaluation_button.setEnabled(idle and bool(self.resource_id))
        self.validation_button.setEnabled(idle and self.export is not None)
        self.registration_step.setText(
            'The checkpoint source changed. Known results remain retained; close and reopen the exact stopped-run review.' if self._checkpoint_source_held else
            'The returned result needs acknowledgement review. No new operation can start here.' if self._checkpoint_acknowledgement_held else
            'Wait for the current checkpoint work to settle before starting another action.' if self._task is not None else
            'This evaluation LoRA is registered. Use it in Generate; comparison and validation remain optional.' if self.resource_id else
            'Registration review is ready. Confirm registration only for this exported checkpoint and its exact lineage.' if self.revision else
            'The exported LoRA is retained. Review the current Models records before confirming registration.' if self.export is not None else
            'After export, review the Models records, then confirm registration of this checkpoint and its lineage.')
        primary=(self.generate_button if self.resource_id else self.register_button if self.revision else
                 self.review_button if self.export is not None else self.export_button) if idle else None
        for button in (self.export_button,self.review_button,self.register_button,self.generate_button):
            if button.property('primary')!=(button is primary):
                button.setProperty('primary',button is primary)
                button.style().unpolish(button);button.style().polish(button)

    def _launch(self,label,work,done,*,operation=None):
        if (self._task is not None or self._closing or self._checkpoint_finish_busy
                or self._checkpoint_acknowledgement_held or self._checkpoint_reading_busy
                or self._checkpoint_result_delivered or self._checkpoint_source_held):return
        returned=[]
        def run(job):
            value=work(job)
            if operation is not None:returned.append(value)
            return value
        task=CoordinatedCallTask(self.jobs,label,run,resource='io');self._task=task
        self._checkpoint_admission_unconfirmed=False
        self._checkpoint_cancel_requested=False
        self.status.setText(label);self._update()
        def finish(value=None,error=''):
            if self._task is not task:return
            self._task=None
            self._checkpoint_admission_unconfirmed=False
            self._checkpoint_finish_busy=True
            self._checkpoint_completion_refused=False
            try:
                if operation is not None and returned:
                    outcome={'kind':operation,'result':returned[0],
                             'acknowledged':False,'error':'','terminal_error':str(error)[:2000]}
                    self._checkpoint_outcomes=(*self._checkpoint_outcomes,outcome)
                    try:
                        done(returned[0]);outcome['acknowledged']=True
                    except Exception as exc:
                        outcome['error']=str(exc)[:2000]
                        self._checkpoint_acknowledgement_held=True;self._closing=False
                        self.status.setText('The operation returned a result, but this window could not show '
                            'its acknowledgement. The result is retained for review. Nothing was retried. '+outcome['error'])
                    if outcome['acknowledged'] and error:
                        known='The verified checkpoint export' if operation=='export' else 'The checkpoint registration'
                        self.status.setText(known+' was retained. Work also reported: '
                            +str(error)[:2000]+' Nothing was retried.')
                elif operation is not None and not error:
                    self._checkpoint_acknowledgement_held=True;self._closing=False
                    self.status.setText('No confirmed operation return is available. '
                        'Keep this result for review before another export or registration.')
                elif not self._closing:
                    if error:self.status.setText(str(error)[:2000])
                    elif self._finish_checkpoint_reading():done(value)
                if self._checkpoint_completion_refused:
                    self.status.setText(self._checkpoint_reading_hold_message())
            finally:
                self._checkpoint_finish_busy=False;self._update()
            if self._closing:self.reject()
        task.signals.complete.connect(lambda value:finish(value))
        task.signals.failed.connect(lambda error:finish(error=error))
        task.signals.cancelled.connect(lambda:finish(error='Checkpoint review cancelled. Retained files are preserved.'))
        try:task.start()
        except Exception as exc:
            if self._task is task:
                self._checkpoint_admission_unconfirmed=True
                self.status.setText('Could not confirm whether work started. Keep this window open until work settles; '
                    'do not retry export or registration. '+str(exc)[:2000])
                self._update()

    def _export(self):
        return self._checkpoint_intent(self._export_after_reading)

    def _export_after_reading(self):
        if (self._task is not None or self._closing or self._checkpoint_finish_busy
                or self._checkpoint_acknowledgement_held or self._checkpoint_reading_busy
                or self._checkpoint_result_delivered):return
        context=self._checkpoint_context()
        path,_=QFileDialog.getSaveFileName(self,'Export Evaluation LoRA','','LoRA (*.safetensors)')
        if not path:return
        if not self._finish_checkpoint_reading() or not self._checkpoint_context_current(context):return
        self.revision='';self.resource_id='';self.export=None
        def done(value):
            self.export=value
            self.status.setText(f'Export verified: {value.path}\nSHA-256: {value.sha256}\nReview registration to make this checkpoint available in Models and Generate.')
        self._launch('Rechecking checkpoint and exporting LoRA…',lambda job:export_checkpoint(
            self.plan,self.contract,self.previous,path,
            confirmed_selection=hashlib.sha256(_bytes(self.previous)).hexdigest(),
            should_cancel=lambda:job.cancel_requested),done,operation='export')

    def _review(self):
        return self._checkpoint_intent(self._review_after_reading)

    def _review_after_reading(self):
        if self.export is None:return
        def done(value):
            self.revision=value[1]
            self.status.setText('Confirm registration of the exported checkpoint with its exact package, base model and optimizer step lineage. Compatibility is rechecked by Generate before execution.')
        self._launch('Reading current Models registry…',lambda job:self.registry.snapshot(),done)

    def _register(self):
        return self._checkpoint_intent(self._register_after_reading)

    def _register_after_reading(self):
        if self.export is None or not self.revision:return
        def done(value):
            self.resource_id=value;self.resourceRegistered.emit(value)
            self.status.setText('Evaluation LoRA registered. Add it to a fixed-prompt comparison through Generate.')
        self._launch('Rechecking export and registering exact lineage…',lambda job:register_checkpoint_export(
            self.export,self.plan,self.contract,self.previous,self.registry,
            expected_registry=self.revision,should_cancel=lambda:job.cancel_requested),done,operation='register')

    def _generate(self):
        return self._checkpoint_intent(self._generate_after_reading)

    def _generate_after_reading(self):
        if not self.resource_id:return
        self._checkpoint_generation_dispatch=True
        try:self.generationRequested.emit(self.resource_id)
        finally:self._checkpoint_generation_dispatch=False

    def _evaluate(self):
        return self._checkpoint_intent(lambda:self.evaluationRequested.emit(self.resource_id) if self.resource_id else None)

    def _validate(self):
        return self._checkpoint_intent(lambda:self.validationRequested.emit((deepcopy(self.previous),self.export))
                                       if self.export is not None else None)

    def _checkpoint_context(self):
        refs=(self.plan,self.contract,self.previous,self.registry,self.jobs,self.export,
              self._checkpoint_outcomes,self.parent())
        values=deepcopy((self.plan,self.contract,self.previous,self.export,self.revision,self.resource_id))
        return refs,values

    def _checkpoint_context_current(self,context):
        current=self._checkpoint_context()
        if (any(now is not before for now,before in zip(current[0],context[0]))
                or current[1]!=context[1] or self._task is not None or self._closing
                or self._checkpoint_result_delivered):
            self._checkpoint_source_held=True
            self.status.setText('The checkpoint source changed while choosing this action. Known export and '
                'registration results are retained. Close and reopen the exact stopped-run checkpoint review before another action.')
            self._update()
            return False
        return True

    def _checkpoint_intent(self,action):
        if (self._checkpoint_intent_busy or self._checkpoint_reading_busy or self._checkpoint_finish_busy
                or self._checkpoint_result_delivered or self._checkpoint_acknowledgement_held
                or self._checkpoint_source_held or self._closing or self._task is not None):return
        self._checkpoint_intent_busy=True
        self._checkpoint_generation_completion=False
        try:
            self._update();context=self._checkpoint_context()
            if not self._finish_checkpoint_reading() or not self._checkpoint_context_current(context):return
            return action()
        finally:
            self._checkpoint_intent_busy=False;self._update()
            accepted=self._checkpoint_generation_completion
            self._checkpoint_generation_completion=False
            if accepted and self._checkpoint_context_current(context):self.accept()

    @staticmethod
    def _checkpoint_reading_hold_message():
        return ('Finish or save independent reading, then deliberately choose the intended checkpoint '
                'action or Close again. If work has returned, review its retained result before another '
                'operation. Closing is not an undo.')

    def _finish_checkpoint_reading(self):
        if self._checkpoint_reading_busy:return False
        from .learning_help_search import close_learning_libraries
        self._checkpoint_reading_busy=True
        try:
            try:ready=close_learning_libraries(self)
            except Exception:ready=False
        finally:self._checkpoint_reading_busy=False
        self._checkpoint_completion_refused=not ready
        if not ready:self.status.setText(self._checkpoint_reading_hold_message())
        return ready

    def reject(self):
        self.done(QDialog.Rejected)

    def confirm_shell_close(self):
        if self._checkpoint_intent_busy:return False
        return self._finish_checkpoint_reading()

    def has_refused_shell_close(self):
        return (self._checkpoint_completion_refused or self._checkpoint_intent_busy) and not self._checkpoint_result_delivered

    def done(self,result):
        if self._checkpoint_reading_busy or self._checkpoint_result_delivered:return
        if self._checkpoint_intent_busy:
            if result==QDialog.Accepted and self._checkpoint_generation_dispatch:
                self._checkpoint_generation_completion=True
            return
        if self._checkpoint_finish_busy:
            if result==QDialog.Rejected:
                self._closing=bool(self._finish_checkpoint_reading())
            return
        if not self._finish_checkpoint_reading():
            self._closing=False;self._update();return
        if self._task is not None:
            if result==QDialog.Rejected:
                task=self._task;self._closing=True
                job_id=getattr(task,'job_id',None)
                if job_id and not self._checkpoint_cancel_requested:
                    self._checkpoint_cancel_requested=True;self.jobs.cancel(job_id)
                if self._task is not task or self._checkpoint_result_delivered:return
                self.status.setText('Stopping at a safe checkpoint boundary. Keep this window open until '
                    'work returns; completed exports and registrations are retained.' if job_id else
                    'Work startup remains unconfirmed. Close is held until the original work settles; do not retry it.')
            else:self.status.setText('Checkpoint work is still active. Wait, or choose Close to request a safe stop.')
            self._update();return
        self._closing=False;self._checkpoint_result_delivered=True;self._update()
        QDialog.done(self,result)

    def closeEvent(self,event):
        self.reject()
        if self._checkpoint_result_delivered:event.accept()
        else:event.ignore()
