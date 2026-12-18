"""Save the user's verified trainer and chosen local training-resource folders."""
from pathlib import Path

from PySide6.QtWidgets import QDialog
from .components import ContextHelpButton
from .help_content import section_help
from .dialog_lifetime import settle_learning_action,learning_dialog_choices

from PySide6.QtWidgets import QDialogButtonBox,QFileDialog,QFormLayout,QHBoxLayout,QLabel,QLineEdit,QPushButton,QVBoxLayout,QWidget

from core.training_setup_selection import TrainingSetupSelectionService
from .modal_feedback import FeedbackEnabledDialog
from .workers import CoordinatedCallTask


class TrainingSetupResourcesDialog(FeedbackEnabledDialog):
    feedback_workflow='Saved local training resources'

    def __init__(self,executor,reference,selection_path,jobs,*,default_tokenizers='',default_output='',parent=None, validate_paths=None):
        super().__init__(parent)
        self._instruction_initializing=True
        self._instruction_returned=False
        self.finished.connect(lambda _result:setattr(self,"_instruction_returned",True))
        self.executor,self.reference,self.selection_path,self.jobs=executor,dict(reference),Path(selection_path),jobs
        self.validate_paths = validate_paths
        self._task=None;self._revision=None;self._closing=False
        self.setWindowTitle('Save Local Training Setup');self.resize(780,350)
        layout=QVBoxLayout(self)
        heading=QHBoxLayout()
        heading.addWidget(QLabel(self.windowTitle()),1)
        self.help_button=ContextHelpButton(self.windowTitle(),section_help('training-saved-resources'),self,
            learning_context='training-saved-resources',focus_scope=self,window_modal=False)
        heading.addWidget(self.help_button)
        layout.addLayout(heading)
        note=QLabel('Choose the original SDXL text-encoding files and where to save training runs. The selected trainer is already verified; each training run still requires its own review.')
        note.setWordWrap(True);layout.addWidget(note)
        form=QFormLayout();layout.addLayout(form)
        self.fields={};self.choose_buttons=[]
        for key,label,initial in [('tokenizers','SDXL tokenizer folder',default_tokenizers),('output','Save training runs in',default_output)]:
            row=QWidget();line=QHBoxLayout(row);line.setContentsMargins(0,0,0,0)
            text=QLineEdit(str(initial));text.setAccessibleName(label);self.fields[key]=text
            choose=QPushButton('Choose…');self.choose_buttons.append(choose);choose.clicked.connect(lambda checked=False,k=key:self._choose(k))
            line.addWidget(text,1);line.addWidget(choose);form.addRow(label,row)
        help_text=QLabel('The tokenizer folder contains tokenizer and tokenizer_2. Advanced users can select another verified copy. Existing outputs are preserved; new runs use separate destinations.')
        help_text.setWordWrap(True);layout.addWidget(help_text)
        self.status=QLabel('Loading the saved Setup selection…');self.status.setWordWrap(True);layout.addWidget(self.status)
        buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel);layout.addWidget(buttons)
        self.save_button=buttons.button(QDialogButtonBox.Save);self.save_button.setText('Verify and Save Setup')
        buttons.accepted.connect(self._save);buttons.rejected.connect(self.reject)
        for field in self.fields.values():
            field.textChanged.connect(self._update_save)
        def load(job):
            if self.validate_paths is not None:
                self.validate_paths(self.selection_path)
            return TrainingSetupSelectionService(self.selection_path).snapshot()
        self._start('Loading saved trainer resources',load,self._loaded)
        self._instruction_origin=self._instruction_source()
        self._instruction_initializing=False

    def _choose(self,key):
        if not self._instruction_allowed():return
        seal=self._instruction_context()
        selected=QFileDialog.getExistingDirectory(self,'Choose '+('SDXL tokenizer folder' if key=='tokenizers' else 'training output folder'),self.fields[key].text())
        if not self._instruction_allowed(expected_context=seal):return
        if selected:self.fields[key].setText(selected)

    def _start(self,label,work,complete):
        if self._task is not None:return
        task=CoordinatedCallTask(self.jobs,label,work,resource='io');self._task=task
        self.save_button.setEnabled(False)
        for field in (*self.fields.values(),*self.choose_buttons):field.setEnabled(False)
        task.signals.complete.connect(lambda result:self._finish(task,complete,result))
        task.signals.failed.connect(lambda error:self._finish(task,self._failed,error))
        task.signals.cancelled.connect(lambda:self._finish(task,self._failed,'Setup saving cancelled. The verified trainer is retained.'))
        try:task.start()
        except Exception as exc:self._finish(task,self._failed,str(exc))

    def _finish(self,task,complete,result):
        if self._task is not task:return
        self._task=None
        if self._closing:super().reject();return
        complete(result)
        self._update_save()
        for field in (*self.fields.values(),*self.choose_buttons):field.setEnabled(True)

    def _update_save(self):
        ready = all(Path(field.text().strip()).is_absolute() for field in self.fields.values())
        self.save_button.setEnabled(ready and self._task is None and self._revision is not None and not self._closing)

    def _loaded(self,result):
        selected,self._revision=result
        if selected is not None:
            self.fields['tokenizers'].setText(selected.tokenizers_root)
            self.fields['output'].setText(selected.output_root)
        self.status.setText('Choose both folders or review the saved locations, then verify and save this trainer for future runs.')

    def _failed(self,error):self.status.setText(str(error)[:2000])

    def _save(self):
        if not self.save_button.isEnabled():return
        tokens=self.fields['tokenizers'].text().strip();output=self.fields['output'].text().strip();revision=self._revision
        def work(job):
            if not tokens or not output or not Path(tokens).is_absolute() or not Path(output).is_absolute():
                raise ValueError('Choose absolute tokenizer and training output folders.')
            if job.cancel_requested:raise InterruptedError('Setup saving cancelled.')
            if self.validate_paths is not None:
                self.validate_paths(self.selection_path, tokens, output)
            from core.training_source_io import _assert_unredirected
            _assert_unredirected(Path(output));Path(output).mkdir(parents=True,exist_ok=True)
            return self.executor.save_resources(self.reference,self.selection_path,tokens,output,revision,
                should_cancel=lambda:job.cancel_requested or self.jobs.shutting_down)
        self.status.setText('Verifying the selected trainer, text-encoding files, and output location…')
        self._start('Verifying and saving local training Setup',work,lambda _:super(TrainingSetupResourcesDialog,self).accept())

    def reject(self):
        if not self._instruction_allowed():return
        self._closing=True
        if self._task is not None:
            self.jobs.cancel(self._task.job_id);self.status.setText('Stopping at the current verification boundary…');return
        super().reject()

    def closeEvent(self,event):
        if not self._instruction_allowed():
            event.ignore()
            return
        if self._task is not None:event.ignore();self.reject()
        else:super().closeEvent(event)

    def _instruction_source(self):
        return (tuple((name,id(getattr(self,name,None))) for name in ('executor', 'jobs', 'selection_path')),
                tuple((name,getattr(self,name,None)) for name in ()))

    def _instruction_context(self):
        semantic=[]
        for name in ('reference', '_revision'):
            value=getattr(self,name,None)
            # Immutable typed plans/results are identity-bound; compact authored
            # maps/scalars retain their values without serializing full manifests.
            detail=repr(value) if isinstance(value,(str,int,float,bool,dict)) else None
            semantic.append((name,id(value),getattr(value,"__dict__",{}).get("fingerprint"),detail))
        return (self._instruction_source(),learning_dialog_choices(self),tuple(semantic))

    def _instruction_allowed(self,expected_context=None):
        if self._instruction_initializing:return True
        if self._instruction_returned:return False
        return settle_learning_action(self,self._instruction_context,
            is_current=lambda:self._instruction_source()==self._instruction_origin,
            expected_context=expected_context)

    def done(self,result):
        if any(getattr(self,name,None) for name in ("_task","_draft_save_task","_review_busy")):return
        if self._instruction_allowed():super().done(result)
