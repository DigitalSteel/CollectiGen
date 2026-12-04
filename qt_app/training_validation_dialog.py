"""Retained review for a separate stopped-run SDXL held-out measurement."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import math
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QElapsedTimer, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core.training_validation import (TrainingValidationError, TrainingValidationService,
    MAX_REQUEST, _qualification_matches_request, _read, qualified_profile,
    request_for_checkpoint_export, request_for_verified, restore_prepared,
    TrainingValidationOutcome)
from core.training_result import VerifiedTrainingResult
from core.training_process import TrainingProcessResult
from .modal_feedback import FeedbackEnabledDialog
from .workers import CoordinatedCallTask


class ValidationLossChart(QWidget):
    """Mean epsilon denoising MSE at two fixed timesteps, never quality."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.values = ()
        self.setMinimumHeight(190)
        self.setAccessibleName('Held-out denoising MSE by timestep')

    def set_report(self, report):
        rows = report['values'] if report else ()
        self.values = tuple(math.fsum(row['mse_by_timestep'][index] for row in rows) / len(rows)
                            for index in range(2)) if rows else ()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(58, 22, -24, -35)
        foreground = self.palette().text().color()
        painter.setPen(QPen(foreground, 1))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())
        painter.drawLine(rect.bottomLeft(), rect.topLeft())
        if not self.values:
            painter.drawText(rect, Qt.AlignCenter, 'No measured validation loss yet')
            return
        ceiling = max(self.values) * 1.15 or 1.0
        points = []
        for index, value in enumerate(self.values):
            x = rect.left() + rect.width() * index
            y = rect.bottom() - rect.height() * value / ceiling
            points.append((int(x), int(y)))
            painter.drawText(int(x) - 30, rect.bottom() + 6, 60, 22,
                             Qt.AlignCenter, str((250, 750)[index]))
        painter.setPen(QPen(QColor('#3e89d3'), 3))
        painter.drawLine(*points[0], *points[1])
        painter.setBrush(QColor('#3e89d3'))
        for point in points:
            painter.drawEllipse(point[0] - 4, point[1] - 4, 8, 8)
        painter.setPen(QPen(foreground, 1))
        painter.drawText(0, 4, self.width(), 18, Qt.AlignCenter,
                         'Mean denoising MSE · lower is a smaller noise-prediction error')


class TrainingValidationDialog(FeedbackEnabledDialog):
    reviewRetained = Signal(object)

    @classmethod
    def open_retained(cls, review_path, review_sha256=None, jobs=None, *, service=None, parent=None):
        """Reopen an exact saved review without the original training dialog.

        Review and process receipts are read by the coordinated background task.
        This entrypoint only rechecks/reports; it never starts GPU evaluation.
        """
        if jobs is None:
            raise TypeError('A background job manager is required to reopen validation.')
        path = Path(review_path).absolute()
        dialog = cls(None, {'review': {'images': {'roles': {}}}}, None, jobs,
            evaluation_root=path.parent, service=service,
            retained_review=(path, review_sha256), parent=parent)
        dialog.detail.setText('Reopening the exact retained Validation review and process receipt.')
        dialog.status.setText('Checking the retained evaluation off the UI thread…')
        QTimer.singleShot(0, dialog._recover)
        return dialog

    @classmethod
    def from_saved_report(cls, report, jobs, *, evaluation_root, report_hash_verified=False, parent=None):
        """Present a canonically checked retained report without any process I/O."""
        dialog = cls(None, {'review': {'images': {'roles': {}}}}, None, jobs,
                     evaluation_root=evaluation_root, parent=parent)
        dialog._phase = 'report_only'
        dialog.setWindowTitle('Saved Held-out Validation')
        dialog.scope.setText('Saved held-out denoising MSE: a noise-prediction measurement, not image quality.')
        dialog.detail.setText('The original Training and evaluator inputs were not rechecked. '
                              'This review does not start or recover a process.')
        dialog._set_report(deepcopy(report))
        integrity = 'Saved report hash verified.' if report_hash_verified else 'This older History entry has no saved report hash.'
        qualification = 'Candidate measurement. ' if report.get('qualification') == 'candidate_only' else ''
        dialog.status.setText(qualification + integrity + ' Read-only saved measurement.')
        dialog._update()
        return dialog

    def __init__(self, plan, contract, selected, jobs, *, evaluation_root,
                 service=None, retained_review=None, parent=None):
        super().__init__(parent)
        self.plan, self.contract, self.selected = plan, deepcopy(contract), selected
        self.jobs, self.service = jobs, service or TrainingValidationService()
        self.evaluation_root = Path(evaluation_root).absolute()
        self.retained_review = retained_review
        self._request = None
        self._prepared = None
        self._report = None
        self._task = None
        self._closing = False
        self._phase = 'new'
        self._ever_started = False
        self._last_outcome_seen = False
        self._validation_outcomes = ()
        self._validation_finish_busy = False
        self._validation_acknowledgement_held = False
        self._validation_admission_unconfirmed = False
        self._validation_process_recovery_held = False
        self._validation_reading_busy=False
        self._validation_intent_busy=False
        self._validation_source_held=False
        self._validation_result_delivered=False
        self._validation_cancel_requested=False
        self._validation_elapsed_clock=QElapsedTimer()
        self._validation_activity_timer=QTimer(self)
        self._validation_activity_timer.setInterval(200)
        self._validation_activity_timer.timeout.connect(self._refresh_validation_activity)
        self.setWindowTitle('Held-out validation')
        self.resize(850, 650)
        layout = QVBoxLayout(self)
        from .components import ContextHelpButton
        from .help_content import section_help
        header=QHBoxLayout();header.addWidget(QLabel('Measure held-out validation'));header.addStretch()
        self.help_button=ContextHelpButton('Held-out validation',section_help('training-validation'),
            self,learning_context='training-validation',focus_scope=self)
        header.addWidget(self.help_button);layout.addLayout(header)
        self.scope = QLabel('Measure a stopped SDXL LoRA against package images marked Validation. '
            'This is deterministic denoising MSE, not training loss or an image-quality score.')
        self.scope.setWordWrap(True); self.scope.setTextFormat(Qt.PlainText)
        layout.addWidget(self.scope)
        declared = contract.get('review', {}).get('images', {}).get('roles', {}).get('validation', 0)
        self.detail = QLabel(f'Images in the frozen Validation role: {declared:,} · '
            'two fixed timesteps (250, 750) · deterministic seed per image. '
            'The exact package and model will be rechecked before execution.')
        self.detail.setWordWrap(True); self.detail.setTextFormat(Qt.PlainText)
        layout.addWidget(self.detail)
        self.workflow_step=QLabel();self.workflow_step.setWordWrap(True)
        self.workflow_step.setTextFormat(Qt.PlainText);layout.addWidget(self.workflow_step)
        actions = QHBoxLayout(); layout.addLayout(actions)
        self.check_button = QPushButton('Check Readiness')
        self.check_button.clicked.connect(self._check); actions.addWidget(self.check_button)
        self.prepare_button = QPushButton('Prepare Evaluation Review')
        self.prepare_button.clicked.connect(self._prepare); actions.addWidget(self.prepare_button)
        self.start_button = QPushButton('Start Evaluation')
        self.start_button.clicked.connect(self._start); actions.addWidget(self.start_button)
        self.expert_toggle=QCheckBox('Recovery and retained-review tools')
        layout.addWidget(self.expert_toggle)
        self.expert_tools=QWidget(self);recovery_actions=QHBoxLayout(self.expert_tools)
        recovery_actions.setContentsMargins(0,0,0,0);recovery_actions.addStretch();layout.addWidget(self.expert_tools)
        self.expert_tools.setVisible(False);self.expert_toggle.toggled.connect(self.expert_tools.setVisible)
        # Cancellation stays beside the live status,not inside optional tools.
        self.cancel_button = QPushButton('Cancel Evaluation')
        self.cancel_button.clicked.connect(self._cancel); layout.addWidget(self.cancel_button)
        self.recover_button = QPushButton('Reopen / Check Recovery')
        self.recover_button.clicked.connect(self._recover); recovery_actions.addWidget(self.recover_button)
        self.status = QLabel('Check readiness. GPU work starts only after an exact review is prepared and Start is selected.')
        self.status.setWordWrap(True); self.status.setTextFormat(Qt.PlainText)
        self.status.setAccessibleName('Held-out evaluation status')
        layout.addWidget(self.status)
        from .components import IndeterminateActivityBar
        self.activity=IndeterminateActivityBar(self)
        self.activity.setAccessibleName('Held-out validation owned-work activity')
        layout.addWidget(self.activity)
        self.elapsed_label=QLabel(self);self.elapsed_label.setWordWrap(True)
        self.elapsed_label.setTextFormat(Qt.PlainText)
        self.elapsed_label.setAccessibleName('Held-out validation elapsed UI wait')
        layout.addWidget(self.elapsed_label)
        self.chart = ValidationLossChart(self); layout.addWidget(self.chart)
        self.summary = QLabel('No validation measurement yet.')
        self.summary.setWordWrap(True); self.summary.setTextFormat(Qt.PlainText)
        layout.addWidget(self.summary)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(('Validation item', 'MSE at 250', 'MSE at 750'))
        self.table.setAccessibleName('Per-image held-out denoising MSE')
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject); layout.addWidget(buttons)
        self._update()

    def _update(self):
        if self._phase == 'report_only':
            for button in (self.check_button, self.prepare_button, self.start_button,
                           self.cancel_button, self.recover_button):
                button.setEnabled(False)
                button.hide()
            return
        idle = self._task is None and not self._closing
        self.check_button.setEnabled(idle and self.retained_review is None)
        self.prepare_button.setEnabled(idle and self._request is not None
                                       and self._prepared is None and self._phase == 'checked'
                                       and not self._needs_validation_recovery())
        self.start_button.setEnabled(idle and self._prepared is not None
                                     and not self._prepared.candidate and self._phase == 'prepared'
                                     and not self._needs_validation_recovery())
        self.cancel_button.setEnabled(self._task is not None)
        self.cancel_button.setVisible(self._task is not None)
        self.recover_button.setEnabled(idle and (self.retained_review is not None or self._prepared is not None))
        recovery=(self._task is None and self._needs_validation_recovery()) or self.retained_review is not None
        if recovery:self.expert_toggle.setChecked(True)
        primary=None
        if self._validation_source_held:step='Selection changed. Preserve this review;close and reopen the exact source before another operation.'
        elif self._task is not None:step='Work is active. Keep this window open;Cancel requests a stop and waits for the owned work.'
        elif self._validation_acknowledgement_held:step='Preparation acknowledgement is held. Preserve the exact retained review and errors;do not retry.'
        elif recovery:step='Check recovery for this exact retained review. This does not start a new evaluation.';primary=self.recover_button
        elif self._report is not None:step='Review the measured denoising MSE below. It is not an image-quality score.'
        elif self._prepared is not None:step='Review the exact prepared fingerprint. Choose Start only when you want GPU measurement.';primary=self.start_button
        elif self._phase=='checked':step='Readiness checked. Prepare the exact evaluation review before choosing Start.';primary=self.prepare_button
        elif self._phase=='unqualified':step='Evaluator qualification is unavailable for this selection. Review the guidance;GPU start remains unavailable.'
        else:step='Check the stopped model,Validation-role images and evaluator qualification first.';primary=self.check_button
        self.workflow_step.setText(step)
        for button in (self.check_button,self.prepare_button,self.start_button,self.recover_button):
            wanted=button is primary and button.isEnabled()
            if bool(button.property('primary'))!=wanted:
                button.setProperty('primary',wanted);button.style().unpolish(button);button.style().polish(button)
        self._refresh_validation_activity()

    def _refresh_validation_activity(self):
        # This measures the UI's owned request/acknowledgement wait,not native
        # execution or physical drain. A terminal result may hand off to an
        # explicit recovery hold;that hold remains governed by the process owner.
        pending=self._task is not None or self._validation_finish_busy
        if pending:
            seconds=max(0,self._validation_elapsed_clock.elapsed()//1000) if self._validation_elapsed_clock.isValid() else 0
            elapsed=f'{seconds//60}m {seconds%60:02d}s' if seconds>=60 else f'{seconds}s'
            self.elapsed_label.setText(f'Elapsed wait: {elapsed} · Total not measured.')
            detail=self.status.text()+' · '+self.elapsed_label.text()
            self.elapsed_label.setAccessibleDescription(detail)
            if not self._validation_activity_timer.isActive():self._validation_activity_timer.start()
        else:
            detail='No background request is currently observed here;this is not proof of a stopped process.'
            self._validation_activity_timer.stop()
        self.activity.set_active(pending,detail)
        self.activity.setVisible(pending);self.elapsed_label.setVisible(pending)

    def _launch(self, label, call, done, *, operation=None):
        if (self._task is not None or self._closing or self._validation_finish_busy
                or self._validation_acknowledgement_held or self._validation_source_held
                or self._validation_result_delivered):
            return
        returned=[]
        context=self._validation_context()
        def acknowledge(value):
            if not self._validation_context_current(context):
                raise ValueError('The source changed while evaluation work was owned;its return is retained.')
            done(value)
        def run(job):
            value=call(job)
            if operation is not None:returned.append(value)
            return value
        task = CoordinatedCallTask(self.jobs, label, run, resource='io')
        self._task = task
        self._validation_elapsed_clock.start()
        self._validation_admission_unconfirmed=False
        self._validation_cancel_requested=False
        self.status.setText(label + '…')
        self._update()
        def finish(value=None, error=''):
            if self._task is not task:
                return
            self._task = None
            self._validation_admission_unconfirmed=False
            self._validation_finish_busy=True
            try:
                if operation is not None:
                    outcome={'kind':operation,'result':returned[0] if returned else None,
                        'delivered_value':value,'confirmed_return':bool(returned),
                        'acknowledged':False,'error':'','terminal_error':str(error)[:2000]}
                    self._validation_outcomes=(*self._validation_outcomes,outcome)
                    if operation in {'execute','recover'}:
                        self._settle_process_return(outcome,acknowledge)
                    elif not returned:
                        self._validation_acknowledgement_held=True;self._closing=False
                        self.status.setText('No confirmed preparation return is available. Preserve the '
                            'original review and errors;reopen the exact retained review before another operation. '
                            'Nothing was retried. '+str(error)[:2000])
                    else:
                        try:
                            # Existing callback checks product scope and publishes the
                            # known saved review once. It never starts evaluation.
                            acknowledge(returned[0]);outcome['acknowledged']=True
                        except Exception as exc:
                            outcome['error']=str(exc)[:2000]
                            self._validation_acknowledgement_held=True;self._closing=False
                            self.status.setText('Preparation returned a review,but acknowledgement could not '
                                'finish. Its exact return is retained;new operations are held. Nothing was '
                                'retried. '+outcome['error'])
                        if outcome['acknowledged'] and error:
                            self.status.setText(self.status.text()+' Work also reported: '
                                +str(error)[:2000]+' The prepared review is retained; nothing was retried.')
                elif error:
                    self.status.setText(error[:2000])
                else:
                    try:acknowledge(value)
                    except (OSError,ValueError,RuntimeError) as exc:self.status.setText(str(exc)[:2000])
            finally:
                self._validation_finish_busy=False
                self._update()
            if self._closing:
                if self._needs_validation_recovery():
                    self._closing = False; self._update()
                    self.status.setText('The process outcome is uncertain. Keep this review and check recovery.')
                else:
                    self.done(QDialog.Rejected)
        task.signals.complete.connect(lambda value: finish(value))
        task.signals.failed.connect(lambda error: finish(error=error))
        task.signals.cancelled.connect(lambda: finish(error='Evaluation request cancelled; retained evidence remains available.'))
        try:
            task.start()
        except Exception as exc:
            if self._task is task:
                self._validation_admission_unconfirmed=True
                self.status.setText('Work startup remains unconfirmed. Keep this window open until '
                    'the original work settles;do not retry. '+str(exc)[:2000])
                self._update()

    def _settle_process_return(self, receipt, acknowledge):
        # The raw actual return is already in the custody ledger. Signal payloads
        # are diagnostics, never substitute process or report authority.
        if receipt['confirmed_return']:
            try:
                acknowledge(receipt['result'])
                receipt['acknowledged']=True
            except Exception as exc:
                receipt['error']=str(exc)[:2000]
        if not receipt['acknowledged']:
            self._validation_process_recovery_held=True
            self._closing=False
            self.status.setText('The evaluation return could not be fully acknowledged. '
                'Its exact return and any report are retained. Keep this review and choose '
                'Reopen / Check Recovery; nothing was retried. '
                +(receipt['error'] or receipt['terminal_error']))
        elif receipt['terminal_error']:
            self.status.setText(self.status.text()+' Work also reported: '
                +receipt['terminal_error']+' The returned outcome is retained; nothing was retried.')

    def _source_request(self, job):
        cancel = lambda: job.cancel_requested
        if type(self.selected) is VerifiedTrainingResult:
            return request_for_verified(self.plan, self.contract, self.selected, should_cancel=cancel)
        previous, export = self.selected
        return request_for_checkpoint_export(self.plan, self.contract, previous, export, should_cancel=cancel)

    def _check(self):
        if not self.check_button.isEnabled(): return
        self._validation_intent(self._check_after_reading)

    def _check_after_reading(self):
        def work(job):
            request = self._source_request(job)
            profile = qualified_profile()
            if profile is None:
                return request, 'unqualified'
            try:
                _qualification_matches_request(profile, request, self.contract)
            except TrainingValidationError:
                return request, 'selection_mismatch'
            return request, 'qualified'
        def done(value):
            self._request, readiness = value
            count = len(self._request['cases'])
            first = self._request['cases'][0]['seed']
            self.detail.setText(f'{count:,} exact Validation image(s) · timesteps 250 and 750 · '
                f'first per-image seed {first} · each image uses a stable seed bound to this run and item.')
            messages = {
                'qualified': 'Native held-out evaluator is qualified for this selection. Prepare the exact process review.',
                'unqualified': 'Held-out data is ready, but this evaluator has no independent native qualification. GPU start is unavailable.',
                'selection_mismatch': 'The native evaluator qualification does not cover this selected base, runtime, or software inventory. GPU start is unavailable.',
            }
            self.status.setText(messages[readiness])
            self._phase = 'checked' if readiness == 'qualified' else 'unqualified'
        self._launch('Checking package, model, and evaluator qualification', work, done)

    def _prepare(self):
        if not self.prepare_button.isEnabled() or self._phase != 'checked': return
        self._validation_intent(self._prepare_after_reading)

    def _prepare_after_reading(self):
        selected = self.selected
        inventory = {row['purpose']: row for row in self.contract['process']['inventories']}
        if set(inventory) != {'source_inventory', 'environment_inventory', 'python_base_inventory', 'package_inventory'}:
            self.status.setText('The original software inventory selection is incomplete.'); return
        name = 'heldout-' + uuid4().hex[:16]
        def work(job):
            return self.service.prepare(self.plan, self.contract, selected,
                root=self.evaluation_root, name=name, interpreter=self.plan.command[0],
                source_root=inventory['source_inventory']['root'],
                source_inventory=inventory['source_inventory']['manifest_path'],
                environment_root=inventory['environment_inventory']['root'],
                environment_inventory=inventory['environment_inventory']['manifest_path'],
                python_base_root=inventory['python_base_inventory']['root'],
                python_base_inventory=inventory['python_base_inventory']['manifest_path'],
                package_inventory=inventory['package_inventory']['manifest_path'],
                should_cancel=lambda: job.cancel_requested)
        def done(prepared):
            if prepared.candidate or prepared.request.get('qualification') != 'product':
                raise ValueError('A native candidate cannot authorize product evaluation.')
            self._prepared = prepared; self._phase = 'prepared'
            self.status.setText(f'Exact evaluation prepared: {prepared.plan.fingerprint}. '
                f'Retained review: {prepared.review_path}. Start explicitly to measure the selected stopped model.')
            self._publish_review(None)
        self._launch('Preparing exact held-out process review', work, done,operation='prepare')

    def _start(self):
        if not self.start_button.isEnabled(): return
        self._validation_intent(self._start_after_reading)

    def _start_after_reading(self):
        self._phase = 'running'
        self._ever_started = True
        self._last_outcome_seen = False
        prepared = self._prepared
        def done(outcome):
            if self._prepared is not prepared:
                raise ValueError('The prepared evaluation changed while execution was owned.')
            self._accept_outcome(outcome)
        self._launch('Measuring held-out denoising MSE', lambda job: self.service.execute(
            prepared, self.jobs, confirmed_fingerprint=prepared.plan.fingerprint,
            should_cancel=lambda: job.cancel_requested), done,operation='execute')

    def _validate_outcome(self, outcome, prepared):
        if type(outcome) is not TrainingValidationOutcome or type(outcome.process) is not TrainingProcessResult:
            raise ValueError('The evaluator returned no process-owned outcome.')
        if (prepared is None or outcome.process.destination != prepared.plan.destination
                or prepared.candidate and outcome.status == 'complete'
                or not prepared.candidate and outcome.status == 'candidate_complete'
                or prepared.request.get('qualification')!=('candidate_only' if prepared.candidate else 'product')):
            raise ValueError('The evaluator returned another process or promoted a candidate.')
        if outcome.report is not None or outcome.status in {'complete','candidate_complete'}:
            report=outcome.report
            if (outcome.status not in {'complete','candidate_complete'}
                    or outcome.process.tree_stopped is not True
                    or outcome.process.status!='exited_unverified'
                    or type(outcome.process.exit_code) is not int or outcome.process.exit_code!=0
                    or not outcome.process.journal_tip or type(report) is not dict
                    or report.get('process_fingerprint')!=prepared.plan.fingerprint
                    or report.get('request_sha256')!=prepared.request_sha256
                    or report.get('qualification')!=prepared.request.get('qualification')):
                raise ValueError('The measurement is not bound to this stopped evaluation review.')

    def _accept_outcome(self, outcome):
        self._validate_outcome(outcome,self._prepared)
        self._last_outcome_seen = True
        self._validation_process_recovery_held=(outcome.status=='recovery_required'
            or outcome.status not in {'held','complete','candidate_complete','cancelled','failed','interrupted','exited_unverified'}
            or getattr(outcome.process,'tree_stopped',False) is not True)
        self._phase = 'prepared' if outcome.status == 'held' else outcome.status
        errors=[]
        # Facts precede projection. A broken chart must not drop the exact report
        # or suppress the independent retained-review acknowledgement.
        if outcome.report is not None:
            self._report=outcome.report
        try:
            self.status.setText(outcome.message)
            if outcome.report is not None:self._set_report(outcome.report)
        except Exception as exc:errors.append(str(exc))
        try:self._publish_review(outcome)
        except Exception as exc:errors.append(str(exc))
        if errors:raise RuntimeError('; '.join(errors))

    def _publish_review(self, outcome):
        if (self._prepared is not None and self._prepared.review_path is not None
                and not self._prepared.candidate):
            context=self._validation_context()
            self.reviewRetained.emit({'prepared': self._prepared,
                'outcome': outcome, 'registered': False})
            self._validation_context_current(context)

    def _set_report(self, report):
        self._report = report
        self.chart.set_report(report)
        self.summary.setText(f"{len(report['values']):,} Validation image(s) · mean epsilon denoising MSE "
            f"{report['mean_mse']:.6g} · elapsed {report['elapsed_seconds']:.1f} s · "
            f"peak CUDA allocation {report['peak_cuda_memory_bytes'] / (1024**2):.1f} MiB. "
            'This is a held-out noise-prediction measurement, not image quality.')
        self.table.setRowCount(len(report['values']))
        for index, row in enumerate(report['values']):
            for column, value in enumerate((row['stable_id'], *row['mse_by_timestep'])):
                self.table.setItem(index, column, QTableWidgetItem(str(value)))
        self.table.resizeColumnsToContents()

    def _recover(self):
        if not self.recover_button.isEnabled(): return
        self._validation_intent(self._recover_after_reading)

    def _recover_after_reading(self):
        original_prepared=self._prepared
        original_review=self.retained_review
        self._validation_process_recovery_held=True
        def work(job):
            del job
            prepared = self._prepared
            resolved_review = self.retained_review
            if prepared is None:
                path, expected_sha256 = resolved_review
                if expected_sha256 is None:
                    expected_sha256 = hashlib.sha256(_read(path, limit=MAX_REQUEST)).hexdigest()
                prepared = restore_prepared(path, expected_sha256)
                resolved_review = (path, expected_sha256)
            return prepared, self.service.recover(prepared), resolved_review
        def done(value):
            if type(value) is not tuple or len(value)!=3:
                raise ValueError('The recovery returned no exact review and process outcome.')
            prepared,outcome,review=value
            if self._prepared is not original_prepared or self.retained_review!=original_review:
                raise ValueError('The selected retained review changed during recovery.')
            if original_prepared is None:
                from core.training_validation import PreparedValidation
                if (type(prepared) is not PreparedValidation or type(review) is not tuple
                        or len(review)!=2 or original_review is None
                        or review[0]!=original_review[0] or prepared.review_path!=review[0]
                        or prepared.review_sha256!=review[1]
                        or original_review[1] is not None and review[1]!=original_review[1]):
                    raise ValueError('Recovery returned another retained evaluation review.')
            elif (prepared.plan!=original_prepared.plan or prepared.request!=original_prepared.request
                    or getattr(prepared,'request_sha256',None)!=getattr(original_prepared,'request_sha256',None)
                    or prepared.review_path!=original_prepared.review_path
                    or prepared.review_sha256!=original_prepared.review_sha256
                    or prepared.candidate!=original_prepared.candidate
                    or review!=original_review):
                raise ValueError('Recovery changed the prepared evaluation identity.')
            self._validate_outcome(outcome,prepared)
            self._prepared=prepared
            self.retained_review=review
            self._accept_outcome(outcome)
        self._launch('Checking retained evaluator process and report', work, done,operation='recover')

    def _cancel(self, *, _reading_ready=False):
        if not _reading_ready and not self._finish_validation_reading():return
        if self._task is not None and self._task.job_id and not self._validation_cancel_requested:
            self._validation_cancel_requested=True
            self.jobs.cancel(self._task.job_id)
            self.status.setText('Cancellation requested. Waiting for the original work to settle or report recovery.')

    def reject(self):
        self.done(QDialog.Rejected)

    def done(self, result):
        if (self._validation_result_delivered or self._validation_reading_busy
                or self._validation_intent_busy):return
        if not self._finish_validation_reading():return
        if self._task is not None or self._validation_finish_busy:
            if result==QDialog.Rejected:
                self._closing=True
                self._cancel(_reading_ready=True)
                self._update()
            else:self.status.setText('Evaluation work is still owned. Wait,or choose Close to request cancellation.')
            return
        if self._needs_validation_recovery():
            self._closing=False
            self.status.setText('The process outcome is uncertain. Keep this review and check recovery.')
            self._update()
            return
        self._closing=False
        self._validation_result_delivered=True
        QDialog.done(self,result)

    def _validation_context(self):
        return ((self.plan,self.selected,self.service,self.jobs,self._prepared,self.parent()),
            deepcopy((self.plan,self.selected,self.contract,self._request,self._prepared,
                self.retained_review,self.evaluation_root,self._phase)))

    def _validation_context_current(self,context):
        now=self._validation_context()
        if (any(a is not b for a,b in zip(now[0],context[0])) or now[1]!=context[1]):
            self._validation_source_held=True;self._closing=False
            self.status.setText('The validation source changed while choosing or running this action. '
                'Known returns are retained. Close and reopen the exact source; nothing was retried.')
            self._update();return False
        return not self._validation_source_held and not self._validation_result_delivered

    def _validation_intent(self,action):
        if (self._task is not None or self._closing or self._validation_intent_busy
                or self._validation_reading_busy or self._validation_finish_busy
                or self._validation_source_held or self._validation_result_delivered):return False
        self._validation_intent_busy=True
        try:
            context=self._validation_context();self._update()
            if not self._finish_validation_reading() or not self._validation_context_current(context):return False
            action();return True
        finally:self._validation_intent_busy=False;self._update()

    def _finish_validation_reading(self):
        if self._validation_reading_busy:return False
        from .learning_help_search import close_learning_libraries
        self._validation_reading_busy=True
        try:
            def readers():
                return tuple(child for child in self.findChildren(QDialog)
                    if child.property('collectigenLearningLibraryOwner')
                    or child.property('collectigenLearningSearchOwner'))
            before=readers()
            try:ready=bool(close_learning_libraries(self)) and not any(c not in before for c in readers())
            except Exception:ready=False
        finally:self._validation_reading_busy=False
        if not ready:
            self._closing=False
            self.status.setText('Finish or save independent reading,then choose the validation action '
                'or Close again. Returned reviews and measurements are retained;closing is not an undo.')
        return ready

    def _needs_validation_recovery(self):
        return (self._validation_process_recovery_held or self._phase=='recovery_required'
                or self._ever_started and not self._last_outcome_seen)

    def closeEvent(self, event):
        event.ignore();self.reject()
