"""Background opening and explicit process recovery for retained run reviews."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QProgressBar
from time import monotonic

from core.training_run_recovery import (restore_training_context, recover_plan_process, note_outcome,
    RestoredTrainingContext, IndexedTrainingReview)
from core.training_process import TrainingProcessService, TrainingRunJournal, TrainingProcessPlan, TrainingProcessResult
from core.training_run_index import TrainingRunRecord
from .modal_feedback import FeedbackEnabledDialog
from .workers import CoordinatedCallTask


class TrainingRestoreDialog(FeedbackEnabledDialog):
    restored = Signal(object)

    def __init__(self, index, run_id, revision, jobs, parent=None):
        super().__init__(parent)
        self.index, self.run_id, self.revision, self.jobs = index, run_id, revision, jobs
        self._task = None
        self._closing = False
        self._readiness = None
        self._package_error = ''
        self._restore_finish_busy = False
        self._restore_reading_busy = False
        self._restore_result_delivered = False
        self._restore_acknowledgement_held = False
        self._restore_source_held = False
        self._restore_cancel_requested = False
        self._restore_admission_unconfirmed = False
        self._restore_start_errors = ()
        self._restore_returns = ()
        self._restore_active_return = None
        self._restore_pending_result = None
        self._restore_intent_busy = False
        self._restore_intent_result_pending = None
        self._restore_historical_reviewed = None
        self.setWindowTitle('Open Retained Training Review')
        self.resize(660, 360)
        layout = QVBoxLayout(self)
        from .components import ContextHelpButton
        from .help_content import section_help
        heading = QHBoxLayout()
        title = QLabel('Open a saved Training review'); title.setObjectName('sectionTitle')
        heading.addWidget(title, 1)
        self.help_button = ContextHelpButton('Saved Training review', section_help('training-retained-review'),
            self, learning_context='training-retained-review', focus_scope=self)
        heading.addWidget(self.help_button); layout.addLayout(heading)
        self.workflow = QLabel('Check one selected review without starting training.')
        self.workflow.setWordWrap(True); self.workflow.setTextFormat(Qt.PlainText)
        layout.addWidget(self.workflow)
        self.message = QLabel('The selected review has not been checked. Check Selected Review opens its saved context without starting training.')
        self.message.setTextFormat(Qt.PlainText); self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.destination = QLabel('')
        self.destination.setTextFormat(Qt.PlainText); self.destination.setWordWrap(True)
        self.destination.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.destination)
        self.activity = QLabel('')
        self.activity.hide()
        layout.addWidget(self.activity)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        layout.addWidget(self.progress)
        self._activity_timer = QTimer(self)
        self._activity_timer.timeout.connect(self._show_activity)
        layout.addStretch(1)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.buttons = buttons
        buttons.rejected.connect(self.reject)
        self.open_button = QPushButton('Check Selected Review')
        self.open_button.clicked.connect(self._open)
        buttons.addButton(self.open_button, QDialogButtonBox.ActionRole)
        self.recover_button = QPushButton('Check Process Recovery')
        self.recover_button.clicked.connect(self._recover)
        self.recover_button.hide()
        buttons.addButton(self.recover_button, QDialogButtonBox.ActionRole)
        self.review_return_button = QPushButton('Review Returned Result')
        self.review_return_button.setToolTip('Review the retained result without repeating recovery.')
        self.review_return_button.clicked.connect(self._review_restore_return)
        self.review_return_button.hide()
        buttons.addButton(self.review_return_button, QDialogButtonBox.ActionRole)
        self.original_return_button = QPushButton('Review Original Result')
        self.original_return_button.clicked.connect(self._review_original_restore_result)
        self.original_return_button.hide()
        buttons.addButton(self.original_return_button, QDialogButtonBox.ActionRole)
        layout.addWidget(buttons)
        self._update_restore_actions()
        QTimer.singleShot(0, self._open)

    def _launch(self, label, operation, complete):
        if (self._closing or self._task is not None or self._restore_finish_busy
                or self._restore_reading_busy or self._restore_acknowledgement_held
                or self._restore_source_held or self._restore_result_delivered): return
        receipt = {'label': label, 'context': self._restore_context(), 'returned': False,
            'result': None, 'callback': complete, 'validated': False, 'acknowledged': False,
            'resume_context': None, 'notification_attempted': False, 'error': ''}
        def work(job):
            value = operation(job)
            receipt['result'] = value; receipt['returned'] = True
            return value
        task = CoordinatedCallTask(self.jobs, label, work, resource='io')
        self._task = task
        self._activity_started = monotonic()
        self._activity_label = label
        self.activity.show(); self.progress.show()
        self._show_activity(); self._activity_timer.start(250)
        self.recover_button.setEnabled(False)
        task.signals.complete.connect(lambda value: self._finish(task, complete, value))
        task.signals.failed.connect(lambda error: self._finish(task, complete, None, str(error)))
        task.signals.cancelled.connect(lambda: self._finish(task, complete, None, 'Review check cancelled.'))
        try: task.start()
        except Exception as exc:
            if self._task is task:
                self._restore_admission_unconfirmed = True
                self._restore_start_errors = (*self._restore_start_errors, (task, str(exc)))
                self.message.setText('The check may have started. Keep this window open until '
                    'it finishes. Do not repeat it. ' + str(exc)[:300])
                self._update_restore_actions()

    def _finish(self, task, receipt, error=''):
        if self._task is not task: return
        self._task = None
        self._restore_finish_busy = True
        self._restore_admission_unconfirmed = False
        self._restore_returns = (*self._restore_returns, receipt)
        receipt['terminal_error'] = error
        try:
            if receipt['returned']:
                self._project_restore_return(receipt)
            elif error:
                self.message.setText(str(error)[:2000] + ' No returned result was received; no stopped or saved outcome is inferred.')
            else:
                raise ValueError('Completion had no actual operation return. Keep this review; no checked outcome is inferred.')
        except Exception as exc:
            receipt['error'] = str(exc)
            self._restore_acknowledgement_held = True; self._closing = False
            self._restore_pending_result = None
            self.message.setText('The returned review is held. Nothing was repeated. ' + str(exc)[:1200])
        finally:
            self._restore_finish_busy = False
            self._update_restore_actions()
        result = self._restore_pending_result
        self._restore_pending_result = None
        if self._restore_intent_busy:
            self._restore_intent_result_pending = QDialog.Rejected if self._closing else result
            return
        if self._closing: self.done(QDialog.Rejected)
        elif result is not None: self.done(result)

    def _restore_context(self):
        return ((self.index, self.jobs, self.parent(), self._readiness),
            (self.run_id, self.revision, self._package_error))

    def _restore_context_current(self, context):
        now = self._restore_context()
        return all(a is b for a, b in zip(now[0], context[0])) and now[1] == context[1]

    def _validate_restore_return(self, receipt):
        value = receipt['result']; selected = receipt['context'][1][0]
        if receipt['label'] == 'Open retained training review':
            if type(value) is not RestoredTrainingContext or type(value.review) is not IndexedTrainingReview:
                raise ValueError('No typed retained Training context returned.')
            review = value.review
        elif receipt['label'] == 'Check retained trainer process':
            if type(value) is not tuple or len(value) != 2 or type(value[0]) is not TrainingProcessResult or type(value[1]) is not bool:
                raise ValueError('No typed process result and literal saved-index outcome returned.')
            review = receipt['context'][0][3]
            if type(review) is not IndexedTrainingReview or value[0].destination != review.plan.destination or type(value[0].tree_stopped) is not bool:
                raise ValueError('The process return does not match this selected run and stopped evidence.')
        else: raise ValueError('Unknown retained Training operation.')
        if (type(review.record) is not TrainingRunRecord or type(review.plan) is not TrainingProcessPlan
                or review.record.kind not in {'execution', 'readiness'}
                or review.record.run_id != selected or review.plan.run_id != selected
                or review.record.plan_fingerprint != review.plan.fingerprint
                or review.record.destination != str(review.plan.destination)):
            raise ValueError('The returned review belongs to another selected run.')

    def _project_restore_return(self, receipt, *, retry=False, reading_settled=False):
        # Original fact validity is independent of adopting it for today's
        # selection. Keep the historical review label honest on a source hold.
        self._validate_restore_return(receipt); receipt['validated'] = True
        context = receipt['resume_context'] if retry else receipt['context']
        if not self._restore_context_current(context):
            self._restore_source_held = True
            raise ValueError('The selected source changed; the actual return remains retained without adoption.')
        try:
            if not reading_settled and not self._finish_restore_reading():
                raise ValueError('Finish independent reading, then choose Review Returned Result. Closing a reader never replays the request.')
            if not self._restore_context_current(context):
                self._restore_source_held = True
                raise ValueError('The selected source changed while finishing reading; the actual return is retained.')
            self._restore_active_return = receipt
            # Cancelled opening is not a request to open the next run dialog.
            # Recovery facts and its saved-index flag still project after Close.
            if not (self._closing and receipt['label'] == 'Open retained training review'):
                receipt['callback'](receipt['result'])
            now = self._restore_context()
            if (any(a is not b for a, b in zip(now[0][:3], context[0][:3]))
                    or now[1][:2] != context[1][:2] or not self._restore_projection_matches(receipt, context)):
                self._restore_source_held = True
                raise ValueError('The original selected source changed during presentation; the returned fact is retained.')
            receipt['acknowledged'] = True; receipt['error'] = ''
            self._restore_acknowledgement_held = False
        finally:
            self._restore_active_return = None
            # A failed reader or callback may have changed the source before it
            # raised. Never bless that changed state as a fresh retry context.
            if not receipt['acknowledged'] and not self._restore_context_current(context):
                self._restore_source_held = True
            receipt['resume_context'] = (None if self._restore_source_held else
                self._restore_context() if receipt['acknowledged'] else context)

    def _restore_projection_matches(self, receipt, context):
        if self._closing and receipt['label'] == 'Open retained training review':
            return self._readiness is context[0][3] and self._package_error == context[1][2]
        value = receipt['result']
        if receipt['label'] == 'Open retained training review':
            restored = value.review.record.kind != 'execution' or bool(value.package_error)
            return (self._readiness is (value.review if restored else context[0][3])
                and self._package_error == (value.package_error if restored else context[1][2]))
        from dataclasses import replace
        previous = context[0][3]; current = self._readiness
        return (type(current) is IndexedTrainingReview and current.plan is previous.plan
            and current.value is previous.value and current.record == replace(previous.record,
                latest_journal_tip=value[0].journal_tip) and self._package_error == context[1][2])

    def _reviewable_restore_return(self):
        if self._restore_source_held: return None
        return next((r for r in reversed(self._restore_returns) if r['returned'] and r['validated']
            and not r['acknowledged'] and r['resume_context'] is not None
            and self._restore_context_current(r['resume_context'])), None)

    def _review_restore_return(self):
        return self._restore_intent(self._review_restore_return_after_reading, allow_hold=True)

    def _review_restore_return_after_reading(self):
        if self._task is not None or self._restore_finish_busy: return
        receipt = self._reviewable_restore_return()
        if receipt is None: return
        self._restore_finish_busy = True
        try: self._project_restore_return(receipt, retry=True, reading_settled=True)
        except Exception as exc:
            self._restore_acknowledgement_held = True; self._closing = False
            self.message.setText('The returned result is still held; no operation was repeated. ' + str(exc)[:1200])
        finally: self._restore_finish_busy = False; self._update_restore_actions()
        result = self._restore_pending_result; self._restore_pending_result = None
        if result is not None: self._restore_intent_result_pending = result

    def _review_original_restore_result(self):
        return self._restore_intent(self._review_original_restore_result_after_reading,
            allow_hold=True, protect_source=False)

    def _review_original_restore_result_after_reading(self):
        if not self._restore_acknowledgement_held or not self._restore_returns: return
        receipt = self._restore_returns[-1]
        try:
            if not receipt['returned']: raise ValueError('No actual operation return was received.')
            self._validate_restore_return(receipt)
            if receipt['label'] == 'Open retained training review':
                review = receipt['result'].review
                text = ('Original checked review: ' + str(review.record.run_id)
                    + '. This is the earlier operation result, not a fresh check or an onward run request.')
            else:
                result, saved = receipt['result']; review = receipt['context'][0][3]
                text = ('Original process result: ' + result.status + '. Stopped tree: '
                    + ('confirmed' if result.tree_stopped is True else 'not confirmed')
                    + '. Saved run-list update: ' + ('recorded' if saved is True else 'needs recovery')
                    + '. These are separate facts about the original run.')
            self.destination.setText('Original workspace: ' + str(review.plan.destination))
            receipt['fact_acknowledged'] = True
            receipt['historical_review_kind'] = 'original_fact'
        except Exception:
            text = ('No checked original outcome can be adopted from this return. This is a diagnostic, '
                'not proof of a stopped process, saved update or valid package. Keep the original workspace.')
            receipt['diagnostic_reviewed'] = True
            receipt['historical_review_kind'] = 'diagnostic'
        self._restore_historical_reviewed = receipt
        self._restore_source_held = True
        self._restore_pending_result = None
        self.message.setText(text + ' Choose Close, then select the current entry from saved Training history. '
            'No run was reopened and recovery was not repeated.')
        self._update_restore_actions()

    def _update_restore_actions(self):
        busy = (self._task is not None or self._restore_finish_busy or self._restore_reading_busy
            or self._restore_intent_busy)
        held = self._restore_acknowledgement_held or self._restore_source_held
        self.open_button.setEnabled(not busy and not held and not self._restore_result_delivered and self._readiness is None)
        self.open_button.setVisible(self._readiness is None and not held)
        self.recover_button.setEnabled(not busy and not held and self._readiness is not None)
        reviewable = self._reviewable_restore_return() if self._restore_acknowledgement_held else None
        self.review_return_button.setVisible(reviewable is not None)
        self.review_return_button.setEnabled(not busy and reviewable is not None)
        historical = held and bool(self._restore_returns) and self._restore_historical_reviewed is not self._restore_returns[-1]
        self.original_return_button.setVisible(historical)
        self.original_return_button.setEnabled(not busy and historical)
        self.original_return_button.setText('Review Held Result' if self._restore_returns
            and not self._restore_returns[-1]['validated'] else 'Review Original Result')
        if busy:
            text = 'Wait for the original review or recovery result. Close requests one safe cancellation.'; target = None
        elif self._restore_historical_reviewed is not None and held:
            text = 'Original result or diagnostic reviewed. Close, then choose the current saved run again.'; target = self.buttons.button(QDialogButtonBox.Close)
        elif self.review_return_button.isEnabled():
            text = 'Review the unchanged result, or inspect the original result and leave without reopening.'; target = self.review_return_button
        elif held and not self._restore_returns:
            text = 'The selected source changed. Close, then select the current saved run again.'; target = self.buttons.button(QDialogButtonBox.Close)
        elif held:
            text = 'The old request is held. Review its original facts or diagnostic; do not repeat recovery.'; target = self.original_return_button
        elif self.recover_button.isEnabled():
            text = 'Review this retained workspace. Check process recovery separately; no training will start.'; target = self.recover_button
        else:
            text = 'Check the selected saved review and exact package; no training will start.'; target = self.open_button
        self.workflow.setText(text)
        for button in (self.open_button, self.recover_button, self.review_return_button,
                self.original_return_button, self.buttons.button(QDialogButtonBox.Close)):
            primary = button is target and button.isEnabled()
            if bool(button.property('primary')) != primary:
                button.setProperty('primary', primary)
                button.style().unpolish(button); button.style().polish(button)

    def _show_activity(self):
        if self._task is not None:
            self.activity.setText(f'{self._activity_label} · Elapsed {int(monotonic() - self._activity_started)}s')

    def _open(self):
        return self._restore_intent(self._open_after_reading)

    def _open_after_reading(self):
        self._launch('Open retained training review', lambda job:
            restore_training_context(self.index, self.run_id, self.revision,
                should_cancel=lambda: job.cancel_requested, allow_process_only=True), self._opened)

    def _opened(self, context):
        if context.review.record.kind == 'execution' and not context.package_error:
            receipt = self._restore_active_return
            if receipt is None: raise ValueError('No accepted return owns this Training handoff.')
            if not receipt['notification_attempted']:
                receipt['notification_attempted'] = True
                self.restored.emit(context)
            self._restore_pending_result = QDialog.Accepted
            return
        self._readiness = context.review
        self._package_error = context.package_error
        if self._package_error:
            self.setWindowTitle('Recover Retained Training Process')
            self.destination.setText('Workspace: ' + str(context.review.plan.destination))
            self.message.setText(self._package_error + ' You can still check process recovery. Output verification and resume remain unavailable until the exact package is restored.')
            self.recover_button.show()
            return
        self.setWindowTitle('Retained Trainer Readiness Check')
        self.destination.setText('Workspace: ' + str(context.review.plan.destination))
        self.message.setText('This is a retained setup check. Check process recovery to reconcile an interrupted trainer. Prepare a fresh training review to check current readiness.')
        self.recover_button.show()

    def _recover(self):
        return self._restore_intent(self._recover_after_reading)

    def _recover_after_reading(self):
        if self._readiness is None: return
        plan = self._readiness.plan
        def work(job):
            if job.cancel_requested: raise InterruptedError('Recovery check cancelled.')
            tip = self._readiness.record.latest_journal_tip or TrainingRunJournal(plan.destination).read()[1]
            result = recover_plan_process(plan, TrainingProcessService(), tip)
            phase = ('recovery_required' if not result.tree_stopped or result.status == 'recovery_required'
                     else result.status if result.status in {'failed', 'cancelled', 'interrupted'} else 'stopped')
            saved = note_outcome(self.index, plan, phase, result.journal_tip)
            return result, saved
        def done(value):
            from dataclasses import replace
            result, saved = value
            self._readiness = replace(self._readiness,
                record=replace(self._readiness.record, latest_journal_tip=result.journal_tip))
            self.message.setText(('The trainer process has stopped. Its workspace is retained. Restore the exact package and reopen this run before output verification or resume.' if self._package_error else
                'The readiness process has stopped. Its workspace is retained. Prepare a fresh training review to verify current resources.') if result.tree_stopped and result.status != 'recovery_required' else
                'Process recovery still needs attention. Keep this workspace and check recovery again.')
            if not saved:
                self.message.setText(self.message.text() + ' The saved run list needs recovery; keep this workspace and review.')
        self._launch('Check retained trainer process', work, done)

    def reject(self):
        self.done(QDialog.Rejected)

    def done(self, result):
        if self._restore_result_delivered or self._restore_reading_busy or self._restore_intent_busy: return
        if not self._finish_restore_reading(): return
        if self._task is not None or self._restore_finish_busy:
            if result == QDialog.Rejected:
                self._closing = True
                if self._task is not None and self._task.job_id and not self._restore_cancel_requested:
                    self._restore_cancel_requested = True
                    try: self.jobs.cancel(self._task.job_id)
                    except Exception as exc: self.message.setText('Stop request failed; original work is still owned. ' + str(exc)[:300])
            return
        historical_reviewed = (bool(self._restore_returns)
            and self._restore_historical_reviewed is self._restore_returns[-1])
        if (self._restore_source_held and result != QDialog.Rejected
                or self._restore_acknowledgement_held and not (result == QDialog.Rejected and historical_reviewed)):
            self._closing = False
            self.message.setText('The selected source changed. Keep this exact review and its returned evidence; '
                'the old request cannot be adopted or repeated.' if self._restore_source_held else
                'The actual return is retained. Review Returned Result before closing; no recovery was repeated.')
            self._update_restore_actions(); return
        self._closing = False; self._restore_result_delivered = True
        QDialog.done(self, result)

    def _restore_intent(self, action, *, allow_hold=False, protect_source=True):
        if (self._task is not None or self._restore_intent_busy or self._restore_reading_busy
                or self._restore_finish_busy or self._restore_result_delivered or self._closing
                or (self._restore_acknowledgement_held or self._restore_source_held) and not allow_hold):
            return False
        context = self._restore_context()
        self._restore_intent_busy = True
        try:
            self._update_restore_actions()
            if not self._finish_restore_reading(): return False
            if protect_source and not self._restore_context_current(context):
                self._restore_source_held = True
                self.message.setText('The selected source changed while reading. The earlier request was '
                    'abandoned. Close and select the current saved run again; no operation was repeated.')
                return False
            action(); return True
        finally:
            self._restore_intent_busy = False; self._update_restore_actions()
            result = self._restore_intent_result_pending
            self._restore_intent_result_pending = None
            if result is not None: self.done(result)

    def _finish_restore_reading(self):
        if self._restore_reading_busy: return False
        from .learning_help_search import close_learning_libraries
        self._restore_reading_busy = True
        try:
            def readers():
                return tuple(c for c in self.findChildren(QDialog)
                    if c.property('collectigenLearningLibraryOwner') or c.property('collectigenLearningSearchOwner'))
            before = readers()
            try: ready = bool(close_learning_libraries(self)) and not any(c not in before for c in readers())
            except Exception: ready = False
        finally: self._restore_reading_busy = False
        if not ready:
            self._closing = False
            self.message.setText('Finish or save independent reading, then choose the action or Close again. '
                'Known results remain retained; closing a reader never replays the earlier request.')
        return ready

    def closeEvent(self, event):
        event.ignore(); self.reject()
