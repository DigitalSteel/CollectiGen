"""Native Image Editor observations with retained Qt delivery custody.

Post-choice decisions precede a fresh observation; only its verified continuation
enters the original prepared scoped stage body. There is no image/catalog writer.
"""
from copy import deepcopy
from PySide6.QtCore import QObject, QEvent, QTimer, Slot

from core.refinement_observation_request import prepare_native_observation, observe_native_request
from core.image_record import _path_fingerprint
from core.relation_rule_service import FrozenPayload
from .job_progress import bind_job_progress
from .refinement_preferences import EditorTagPreferencePublication
from .status_notifications import FooterMessageBox
from .workers import CoordinatedCallTask


def prepare_editor_observation(editor, value):
    plan=editor._identity_service.plan((value,),stored_ids=editor._working_tag_identities,confirmation=False)
    if not plan.resolved or len(plan.entries)!=1:
        raise ValueError('Source identity needs review.')
    entry=plan.entries[0];service=editor._related_tag_service
    if service is None or service.semantic_relationships is None:
        raise ValueError('Reviewed relationship authority is unavailable.')
    annotation=editor._related_annotation_state()
    annotation.sdxl_tags=editor._related_image_wide_tags(annotation)
    # The loaded graph, not a fresh disk read, supplies expected input values.
    from core.confirmed_tag_identity import active_refinement_inputs
    inputs=active_refinement_inputs(editor.knowledge,editor.categories,
                                   service.semantic_relationships.effective_relationships,entry.stable_id)
    request=prepare_native_observation(editor.knowledge,editor.categories,
        service.semantic_relationships,service.consumer_policies,annotation,
        source_id=entry.stable_id,source_value=value,
        extra_dependencies=dict(image_path=str(editor.record.image_path),
            negative=sorted(editor._confirmed_absent_tags()),ignored=sorted(editor._ignored_tags()),
            rejected={tid:editor.automation_engine.is_evidence_rejected(display)
                      for tid,display in inputs['displays'].items()},
            archive=getattr(editor.knowledge.removed_archive_for_tag(entry.stable_id),'to_dict',lambda:None)()))
    files=((str(editor.record.sidecar_path),FrozenPayload.capture(editor._edit_snapshot.sidecar_fingerprint)),
           (str(editor.record.caption_path),FrozenPayload.capture(editor._edit_snapshot.caption_fingerprint)))
    return entry,request,files


class EditorRefinementObservation(QObject):
    """Own one initial read until its exact scope physically drains."""
    def __init__(self, editor, manager):
        super().__init__(editor)
        self.editor=editor;self.manager=manager
        self._preferences=EditorTagPreferencePublication(editor,manager)
        self.busy=False;self._generation=0;self._task=None;self._outcome=None
        self._cancelled=False;self._close_pending=False;self._restore=[]
        self._poll=QTimer(self);self._poll.setInterval(20);self._poll.timeout.connect(self._deliver)
        editor.installEventFilter(self)

    def eventFilter(self,watched,event):
        if watched is self.editor and event.type()==QEvent.Close and self.busy:
            self.request_close();event.ignore();return True
        return super().eventFilter(watched,event)

    def request_close(self):
        if self._preferences.request_close():return True
        if not self.busy:return False
        self._close_pending=True;self.cancel()
        return True

    def cancel(self):
        if self.busy:
            self._cancelled=True;self._generation+=1
            if self._task.job_id:self.manager.cancel(self._task.job_id)

    def start(self,value,continuation,*,phase='Checking the saved image and reviewed knowledge'):
        if self.busy or self._preferences.busy:return False
        try:entry,request,files=prepare_editor_observation(self.editor,value)
        except (OSError,RuntimeError,ValueError) as exc:
            self._refuse_before_staging(str(exc));return False
        self._generation+=1;self._submitted_generation=self._generation
        self._entry=entry;self._request=request;self._files=files
        self._value=value;self._continuation=continuation
        self._cancelled=False;self._close_pending=False;self._outcome=None
        self._scope=self.manager.create_execution_scope()
        def read(job):
            job.update(0,0,phase)
            snapshot=observe_native_request(request,checkpoint=lambda:not job.cancel_requested)
            from pathlib import Path
            for path,expected in files:
                if job.cancel_requested:raise InterruptedError('Detail review cancelled')
                if _path_fingerprint(Path(path))!=expected.to_value():
                    raise ValueError('The saved image state changed. Reload before reviewing details.')
            return snapshot
        title=f'Review details for “{value}”'
        task=CoordinatedCallTask(self.manager,title,read,resource='io',execution_scope=self._scope)
        self._task=task
        self.busy=True
        self._restore=[(self._preferences.retry,self._preferences.retry.isEnabled())]
        self._preferences.retry.setEnabled(False)
        for name in ('tabs','save_button','save_next_button','previous_button','skip_button','undo_tag_button'):
            widget=getattr(self.editor,name,None)
            if widget is not None:self._restore.append((widget,widget.isEnabled()));widget.setEnabled(False)
        self._progress=None
        self._close_button=getattr(self.editor,'cancel_button',None)
        self._close_text=self._close_button.text() if self._close_button is not None else None
        if self._close_button is not None:self._close_button.setText('Cancel Review and Close')
        # Existing progress cancellation retains observation; local state is also
        # checked at delivery so a late complete result cannot open a dialog.
        task.signals.complete.connect(self._complete)
        task.signals.failed.connect(self._failed)
        task.signals.cancelled.connect(self._stopped)
        try:
            self._progress=bind_job_progress(self.editor,task,title=title,unit='participants',
                                              drain_guard=self._scope.physically_drained)
            self._cancel_text=self._progress.stop.text();self._progress.stop.setText('Cancel Review')
            if not getattr(self,'_wired_cancel',False):
                self._progress.stop.clicked.connect(self.cancel);self._wired_cancel=True
            task.start()
        except Exception as exc:
            self._outcome=('failed',str(exc));self._poll.start();return False
        self._poll.start()
        return True

    @Slot(object)
    def _complete(self,result):self._outcome=('complete',result)

    @Slot(str)
    def _failed(self,error):self._outcome=('failed',error)

    @Slot()
    def _stopped(self):self._outcome=('cancelled',None)

    def _notice(self,message):
        FooterMessageBox.warning(self.editor,'Tag Details Need Review',message)

    def _refuse_before_staging(self,reason):
        """Only for refusal paths that have not entered the staging mutation."""
        FooterMessageBox.warning(self.editor,'Tag Details Need Review',
            'This review stopped before adding a detail. Your existing draft is unchanged.\n\n'
            'Resolve the source issue described below. If saved image or System Knowledge '
            'has changed, preserve your unsaved edits before reopening this editor. '
            'Then select the Tag and choose Review Details again. No retry runs automatically.\n\n'
            'Reason: '+str(reason),
            summary='Detail not added. Resolve the source issue before reviewing again.')

    def stage_after_decisions(self,value,snapshot,suggestion,decisions):
        """Finish consequential decisions first; discard tentative flags until a fresh read passes."""
        editor=self.editor
        names=('_prepared_conflict_replacements','_prepared_absent_restores',
               '_diagnostic_conflict_context','_approved_conflict_states')
        def state():
            return {name:(hasattr(editor,name),deepcopy(getattr(editor,name,None))) for name in names}
        def restore(values):
            for name,(present,item) in values.items():
                if present:setattr(editor,name,deepcopy(item))
                elif hasattr(editor,name):delattr(editor,name)
        before=state();identities=deepcopy(editor._working_tag_identities);prepared=[]
        try:
            editor._prepare_tag_additions((suggestion.display,),scoped=True,
                defer_existing=lambda resolution:prepared.append((resolution,state())))
        finally:
            restore(before)
        if not prepared:return False
        resolution,approved=prepared[0]
        def stage(_value,_entry,_inputs,_occurrences,observed):
            if observed!=snapshot or state()!=before or editor._working_tag_identities!=identities:
                self._refuse_before_staging('The image or reviewed knowledge changed. Nothing was staged; review the detail again.')
                return
            relationships={row.id:row for row in observed.inputs()['relationships']}
            current=tuple(editor._related_tag_service._policy_decision(
                target_id=suggestion.tag_id,relationship_kind=relationships[rid].kind,
                relationship_id=rid,scope=suggestion.owner_kind,owner_kind=suggestion.owner_kind)
                for rid in suggestion.relationship_ids)
            if current!=decisions:
                self._refuse_before_staging('Consumer policy changed. Nothing was staged; review the detail again.')
                return
            restore(approved)
            editor._remember_identity_resolution(resolution)
            # Admission covered the observation, not this later UI mutation.
            # Do not describe this as an atomic native-file staging transaction.
            added=editor._stage_prepared_related_suggestions((suggestion,),resolution.values,remember_recent=False)
            if added:
                editor._remember_recent_tags(added,persist=False)
                editor._refresh_tag_lists(refresh_related=False);editor._refresh_suggestions()
                # The native preference writer retains separate physical custody.
                self._preferences.start()
        return self.start(value,stage,phase='Rechecking reviewed detail before staging')

    def _deliver(self):
        if self._outcome is None or not self._scope.physically_drained():return
        self._poll.stop()
        outcome,result=self._outcome;self._outcome=None
        cancelled=(self._cancelled or self._generation!=self._submitted_generation
                   or outcome=='cancelled')
        self.busy=False
        for widget,enabled in self._restore:widget.setEnabled(enabled)
        self._restore=[]
        # Complete progress cleanup even when its normal 200ms poll has not run.
        if self._progress is not None:
            self._progress.finish(self._task)
            self._progress.stop.setText(self._cancel_text)
        if self._close_button is not None:self._close_button.setText(self._close_text)
        self._task=None
        if self._close_pending:
            self._close_pending=False;self.editor.close();return
        if cancelled or not self.editor.isVisible():
            if self.editor.isVisible():self._notice('Detail review cancelled. Nothing was staged.')
            return
        if outcome=='failed':
            self._refuse_before_staging(str(result))
            return
        try:
            entry,current,files=prepare_editor_observation(self.editor,self._value)
            if current!=self._request or files!=self._files:
                raise ValueError('The image or System Knowledge changed. Review this fact again.')
        except (OSError,RuntimeError,ValueError) as exc:
            self._refuse_before_staging(str(exc));return
        try:self._continuation(self._value,entry,result.inputs(),result.occurrences,result)
        except (OSError,RuntimeError,ValueError) as exc:
            self._notice('Detail review could not finish. Inspect pending changes before saving. '+str(exc))
