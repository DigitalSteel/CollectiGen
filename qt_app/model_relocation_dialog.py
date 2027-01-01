"""Explicit physical organization of a bounded selection of registered models."""
from __future__ import annotations

from pathlib import Path
from copy import deepcopy
from itertools import islice

from PySide6.QtCore import Qt, QTimer, QEvent
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
    QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from core.model_relocation import (
    COMPANIONS_NOTICE, ENGINE_NOTICE, MAX_OPERATIONS, MAX_SELECTION,
    ModelRelocationService, RelocationSelection, RelocationOutcome,
)
from core.model_resource_registry import ModelResourceError

RECOVERY_LABELS = {
    "prepared": "Source retained; incomplete copy",
    "verified_staged": "Verified copy ready",
    "admitted": "Destination registered",
    "retiring_source": "Finishing source removal",
    "source_retired": "Source removed; finishing registry update",
    "complete": "Complete", "abandoned": "Abandoned; source retained",
}


class ModelRelocationDialog(QDialog):
    """Task-local preview/apply/recovery; browsing and folder policy stay shared.

    The caller supplies exact registered identities (at most MAX_SELECTION).
    No constructor filesystem work, discovery, automatic source selection among
    copies, inferred declarations, or engine configuration writes occur here.
    """

    def __init__(self, registry, jobs, resource_ids=(), parent=None, *, service=None,
                 protected_roots=(), managed_roots=(), recorded_engine_roots=(),
                 setup_folders=None, service_factory=None):
        super().__init__(parent)
        identities = tuple(islice(iter(resource_ids), MAX_SELECTION + 1))
        if len(identities) > MAX_SELECTION or any(not isinstance(identity, str) for identity in identities) or len(set(identities)) != len(identities):
            raise ModelResourceError(f"Choose at most {MAX_SELECTION} distinct registered models.")
        self.registry, self.jobs = registry, jobs
        self.service = service or ModelRelocationService(registry, protected_roots=protected_roots,
            managed_roots=managed_roots, recorded_engine_roots=recorded_engine_roots)
        self.resource_ids = identities
        self.setup_folders = setup_folders
        self.service_factory = service_factory
        self._policy_snapshot = None
        self._task = None
        self._closing = False
        self._preview = self._recovery = None
        self._token = None
        self._sources = {}
        self.outcomes = ()
        self._relocation_returns = ()
        self._relocation_known_changes = ()
        self._relocation_active = None
        self._relocation_hold = False
        self._relocation_finishing = False
        self._relocation_reading_busy = False
        self._relocation_intent_busy = False
        self._relocation_result_delivered = False
        self._relocation_parent_context = None
        self._relocation_parent_request = None
        self.changed = False
        self.setWindowTitle("Organize Model Files")
        self.setWindowModality(Qt.WindowModal)
        self.resize(1380, 880)
        body = QVBoxLayout(self)
        from .components import ContextHelpButton
        from .help_content import section_help
        heading = QHBoxLayout()
        title = QLabel('Organize exact model files'); title.setObjectName('sectionTitle')
        heading.addWidget(title, 1)
        self.help_button = ContextHelpButton('Organize model files', section_help('model-relocation'),
            self, learning_context='model-relocation', focus_scope=self)
        heading.addWidget(self.help_button); body.addLayout(heading)
        self.workflow = QLabel('Choose exact copies, then preview their destinations before moving files.')
        self.workflow.setWordWrap(True);self.workflow.setTextFormat(Qt.PlainText);body.addWidget(self.workflow)
        intro = QLabel("Choose the exact registered copies to organize. Preview uses your saved Folder Locations; only checked ready files move after you apply the review.")
        intro.setWordWrap(True); body.addWidget(intro)
        self.notices = QLabel(COMPANIONS_NOTICE + "\n" + ENGINE_NOTICE)
        self.notices.setWordWrap(True); self.notices.setTextFormat(Qt.PlainText)
        body.addWidget(self.notices)
        self.tabs = QTabWidget(); body.addWidget(self.tabs, 1)
        self.tabs.currentChanged.connect(self._update_actions)

        choices = QWidget(); choice_body = QVBoxLayout(choices)
        choice_help = QLabel("Check each model and choose its source, recorded Model Type / Family, and Images or Video. Multiple locations remain separate copies.")
        choice_help.setWordWrap(True); choice_body.addWidget(choice_help)
        self.files = QTreeWidget(); self.files.setRootIsDecorated(False)
        self.files.setHeaderLabels(["Model", "Source copy", "Recorded Model Type / Family", "Media"])
        self.files.setColumnWidth(0, 250); self.files.setColumnWidth(1, 530); self.files.setColumnWidth(2, 260)
        self.files.itemChanged.connect(self._choices_changed)
        choice_body.addWidget(self.files, 1)
        choice_actions = QHBoxLayout()
        self.check_files = QPushButton("Check Listed Models")
        self.check_files.clicked.connect(self._check_files)
        self.preview_button = QPushButton("Preview Checked Files")
        self.preview_button.clicked.connect(self._preview_files)
        choice_actions.addWidget(self.check_files); choice_actions.addStretch(1)
        choice_actions.addWidget(self.preview_button); choice_body.addLayout(choice_actions)
        self.tabs.addTab(choices, "Choose Files")

        review = QWidget(); review_body = QVBoxLayout(review)
        self.review_summary = QLabel("No move preview. Choose files first.")
        self.review_summary.setWordWrap(True); review_body.addWidget(self.review_summary)
        self.rows = QTreeWidget(); self.rows.setRootIsDecorated(False)
        self.rows.setHeaderLabels(["Source", "Destination", "State / result"])
        self.rows.setColumnWidth(0, 430); self.rows.setColumnWidth(1, 430)
        self.rows.itemSelectionChanged.connect(self._row_details)
        self.rows.itemChanged.connect(lambda *_: self._update_actions())
        review_body.addWidget(self.rows, 1)
        self.details = QPlainTextEdit(); self.details.setReadOnly(True); self.details.setMaximumHeight(180)
        self.details.setAccessibleName("Selected source destination and move consequences")
        review_body.addWidget(self.details)
        review_actions = QHBoxLayout()
        self.check_ready = QPushButton("Check Ready Files"); self.check_ready.clicked.connect(self._check_ready)
        self.apply_button = QPushButton("Move Checked Files"); self.apply_button.setProperty("primary", True)
        self.apply_button.clicked.connect(self._apply)
        self.result_recovery = QPushButton("Review Recovery for Selected Result")
        self.result_recovery.clicked.connect(self._review_result_recovery)
        review_actions.addWidget(self.check_ready); review_actions.addWidget(self.result_recovery); review_actions.addStretch(1)
        review_actions.addWidget(self.apply_button); review_body.addLayout(review_actions)
        self.tabs.addTab(review, "Move Review")

        recovery = QWidget(); recovery_body = QVBoxLayout(recovery)
        recovery_help = QLabel("Interrupted operations retain their original source and destination. Review an exact operation before recovery; a changed folder layout does not retarget it.")
        recovery_help.setWordWrap(True); recovery_body.addWidget(recovery_help)
        self.operations = QComboBox(); self.operations.setAccessibleName("Recorded model move operation")
        self.operations.currentIndexChanged.connect(self._clear_recovery)
        recovery_body.addWidget(self.operations)
        self.recovery_details = QPlainTextEdit(); self.recovery_details.setReadOnly(True)
        self.recovery_details.setAccessibleName("Exact recorded relocation recovery preview")
        recovery_body.addWidget(self.recovery_details, 1)
        recovery_actions = QHBoxLayout()
        self.inspect_recovery = QPushButton("Review Selected Recovery")
        self.inspect_recovery.clicked.connect(self._preview_recovery)
        self.recover_button = QPushButton("Apply Reviewed Recovery")
        self.recover_button.clicked.connect(self._recover)
        recovery_actions.addWidget(self.inspect_recovery); recovery_actions.addStretch(1)
        recovery_actions.addWidget(self.recover_button); recovery_body.addLayout(recovery_actions)
        self.tabs.addTab(recovery, "Recovery")

        self.status = QLabel("Loading the exact registered selection…")
        self.status.setWordWrap(True); self.status.setTextFormat(Qt.PlainText); body.addWidget(self.status)
        actions = QHBoxLayout()
        self.reload = QPushButton("Reload Recorded State"); self.reload.clicked.connect(self._load)
        self.setup = QPushButton("Edit Folder Locations…"); self.setup.clicked.connect(self._setup)
        self.stop = QPushButton("Cancel Safely"); self.stop.clicked.connect(self._stop)
        self.close_button = QPushButton("Back to Models"); self.close_button.clicked.connect(self.reject)
        self.review_return = QPushButton('Review Original Result')
        self.review_return.clicked.connect(self._review_original_result)
        for widget in (self.reload, self.setup, self.stop): actions.addWidget(widget)
        actions.addStretch(1); actions.addWidget(self.review_return); actions.addWidget(self.close_button); body.addLayout(actions)
        for widget in (self.files, self.files.viewport(), self.rows, self.rows.viewport(), self.operations):
            widget.installEventFilter(self)
        self._update_actions(); QTimer.singleShot(0, self._load)

    def _update_actions(self):
        if not hasattr(self, "close_button"): return
        idle = not self._relocation_busy()
        for control in (self.files, self.rows, self.operations, self.reload, self.check_files):
            control.setEnabled(idle)
        self.setup.setEnabled(idle and self.setup_folders is not None)
        checked = [identity for identity, (item, *_rest) in self._sources.items() if item.checkState(0) == Qt.Checked]
        self.preview_button.setEnabled(idle and bool(checked) and self._token is not None)
        selected = self._checked_rows()
        self.apply_button.setText(f"Move {len(selected):,} Checked Files" if selected else "Move Checked Files")
        self.apply_button.setVisible(self._preview is not None)
        self.apply_button.setEnabled(idle and self._preview is not None and bool(selected))
        self.check_ready.setVisible(self._preview is not None)
        self.check_ready.setEnabled(idle and self._preview is not None)
        all_complete = not self._relocation_hold and bool(self.outcomes) and all(outcome.status == "complete" for outcome in self.outcomes)
        self.close_button.setText("Done — Back to Models" if all_complete else "Back to Models")
        result_item = self.rows.currentItem()
        result = result_item.data(0, Qt.UserRole) if result_item else None
        needs_recovery = bool(result and getattr(result, "operation_id", "") and result.status not in {"complete", "abandoned"})
        self.result_recovery.setVisible(needs_recovery)
        self.result_recovery.setEnabled(idle and needs_recovery)
        self.inspect_recovery.setEnabled(idle and bool(self.operations.currentData()))
        self.recover_button.setEnabled(idle and self._recovery is not None and self._recovery.status not in {"complete", "abandoned"})
        self.stop.setVisible(self._task is not None)
        held = self._relocation_hold and bool(self._relocation_returns)
        self.review_return.setVisible(self._original_relocation_row() is not None)
        self.review_return.setEnabled(self._original_relocation_row() is not None and self._task is None and not self._relocation_reading_busy
            and not self._relocation_intent_busy and not self._relocation_finishing and not self._relocation_result_delivered)
        self.reload.setEnabled(idle or self._held_reload_allowed() and not self._relocation_reading_busy
            and not self._relocation_intent_busy and not self._relocation_finishing and not self._relocation_result_delivered)
        primary=None
        if held:
            self.review_summary.setText('Previous move preview — read-only. The original operation returned; inspect its retained evidence before another action.')
            reviewed=self._relocation_returns[-1].get('reviewed',False)
            self.workflow.setText('Choose Reload Recorded State if available, or Back to Models. No move will replay.' if reviewed else
                'Review Original Result before leaving this held operation. Viewing it repeats no move.')
            primary=self.reload if reviewed and self.reload.isEnabled() else self.close_button if reviewed else self.review_return
        elif self._task is not None:self.workflow.setText('Wait for the original work, or Cancel Safely. Keep this review until it settles.')
        elif idle:
            if self.tabs.currentIndex()==0:
                self.workflow.setText('Choose an exact source copy, recorded type/family and media for each checked model, then Preview Checked Files.')
                primary=self.preview_button if self.preview_button.isEnabled() else self.check_files if self._sources else self.reload
            elif self.tabs.currentIndex()==1:
                self.workflow.setText('Review source, destination and consequence. Only checked ready files move after your explicit action.')
                primary=self.apply_button if self.apply_button.isEnabled() else self.check_ready if self.check_ready.isEnabled() else None
            else:
                self.workflow.setText('Choose one recorded operation and review its original source and destination before recovery.')
                primary=self.recover_button if self.recover_button.isEnabled() else self.inspect_recovery if self.inspect_recovery.isEnabled() else None
            if all_complete and self._preview is None:
                self.workflow.setText('Original outcomes are retained. Review Original Result if needed, then choose Done — Back to Models.')
                primary=self.close_button
        for button in (self.review_return,self.reload,self.check_files,self.preview_button,self.check_ready,
                self.apply_button,self.inspect_recovery,self.recover_button,self.close_button):
            value=button is primary and button.isEnabled()
            if bool(button.property('primary'))!=value:
                button.setProperty('primary',value);button.style().unpolish(button);button.style().polish(button)

    def _relocation_refs(self):
        return self.registry, self.service, self.jobs, self.parent()

    def _relocation_busy(self):
        return self._relocation_intent_busy or self._relocation_work_busy()

    def _relocation_work_busy(self):
        return (self._task is not None or self._relocation_hold or self._relocation_finishing or self._closing
            or self._relocation_reading_busy or self._relocation_result_delivered)

    def _run(self, title, function, complete, *, known=None, expected=()):
        if self._relocation_work_busy(): return
        from .workers import CoordinatedCallTask
        from .job_progress import bind_job_progress
        row = {'title': title, 'refs': self._relocation_refs(), 'returned': {},
            'known': known, 'expected': expected, 'outer_error': '', 'presentation_error': '',
            'cancel_attempted': False, 'start_error': '', 'presented': False}
        row['task_context']=self._relocation_task_context()
        def capture(job):
            try:
                value = function(job)
                row['returned']['value'] = value
                return value
            except Exception as exc:
                row['returned']['error'] = str(exc)
                raise
        task = CoordinatedCallTask(row['refs'][2], title, capture, resource="io")
        self._relocation_active = row
        self._task = task; self.status.setText(title)
        binding = bind_job_progress(self, task, title=title, unit="MiB", cancel_button=self.stop)
        task.signals.complete.connect(lambda _result: self._finish(task, complete, row))
        task.signals.failed.connect(lambda message: self._finish(task, complete, row, str(message)))
        task.signals.cancelled.connect(lambda: self._finish(task, complete, row,
            "The original task reported cancellation. Keep its returned outcomes and review Recovery before another move."))
        self.destroyed.connect(task.cancel)
        self._update_actions()
        try: task.start()
        except Exception as exc:
            if self._task is task:
                row['start_error'] = str(exc)
                self.status.setText('Startup is unconfirmed; keep the original relocation task until it settles. Do not repeat the operation. ' + str(exc)[:300])
                self._update_actions()

    def _finish(self, task, complete, row, outer_error=''):
        from shiboken6 import isValid
        if not isValid(self): task.cancel(); return
        if self._task is not task: return
        row['outer_error'] = str(outer_error)
        self._relocation_returns = (*self._relocation_returns, row)
        self.destroyed.disconnect(task.cancel); self._task = None
        self._relocation_active = None; self._relocation_finishing = True
        try:
            outcomes = self._checked_relocation_outcomes(row)
            if outcomes is not None:
                row['checked_outcomes'] = outcomes
                if outcomes:self._relocation_known_changes = (*self._relocation_known_changes, row)
            if not self._finish_relocation_reading():
                raise ValueError('Finish independent reading, then review the original result or choose Close again. No request will replay.')
            if any(a is not b for a, b in zip(row['refs'], self._relocation_refs())):
                raise ValueError('The original relocation source changed. Its return is retained without adoption; reopen the exact source.')
            if not self._relocation_task_context_current(row['task_context']):
                raise ValueError('The selected source or choices changed during the original task. Review its original evidence; no result was adopted.')
            if outcomes is not None: self.outcomes = outcomes
            if 'value' not in row['returned']:
                raise ValueError(row['returned'].get('error') or 'No actual relocation return was received; no checked result is inferred.')
            if not self._closing:
                complete(row['returned']['value'])
                if (any(row['refs'][i] is not self._relocation_refs()[i] for i in (0,2,3))
                        or self.resource_ids!=row['task_context'][1][1]
                        or self.service_factory is not row['task_context'][0][5]
                        or self.setup_folders is not row['task_context'][0][4]):
                    raise ValueError('The registry, job owner or parent changed during result display; keep the original return.')
                row['presented'] = True
                if outer_error:self.status.setText('Actual relocation return retained. Later task diagnostic: ' + str(outer_error)[:500])
        except Exception as exc:
            row['presentation_error'] = str(exc); self._relocation_hold = True
            count = len(row.get('checked_outcomes', ()))
            self.status.setText((f'{count} original move outcome(s) retained. ' if count else '')
                + 'Relocation result held; keep the original recovery evidence. No operation was repeated. ' + str(exc)[:600])
        finally:
            self._relocation_finishing = False; self._update_actions()
        if self._closing and not self._relocation_intent_busy:self.done(QDialog.Rejected)

    @staticmethod
    def _checked_relocation_outcomes(row):
        known = row['known']
        if known is None or 'outcomes' not in known: return None
        outcomes = known['outcomes']
        if type(outcomes) is not tuple or len(outcomes) > MAX_SELECTION:
            raise ValueError('No bounded typed relocation outcomes returned.')
        seen = set()
        for outcome in outcomes:
            if not isinstance(outcome, RelocationOutcome): raise ValueError('An unsupported relocation outcome was retained.')
            if not all(type(getattr(outcome, k)) is str for k in ('row_id','operation_id','status','message')):
                raise ValueError('A relocation outcome has invalid fields.')
            if outcome.row_id in seen: raise ValueError('A relocation outcome was repeated.')
            seen.add(outcome.row_id)
            if not any((outcome.row_id == row_id or row_id is None)
                    and outcome.source == source and outcome.destination == destination
                    and (operation is None or outcome.operation_id == operation)
                    for row_id, source, destination, operation in row['expected']):
                raise ValueError('A relocation outcome belongs to another reviewed source or operation.')
        return outcomes

    @staticmethod
    def _write_then_read(write, registry, known):
        outcomes = write()
        known['outcomes'] = outcomes
        return outcomes, registry.snapshot()

    @staticmethod
    def _progress(job):
        def report(done, total, label):
            units = max(1, (total + 2**20 - 1) // 2**20)
            job.update(units if done == total else done // 2**20, units, label)
        return report

    def _failed(self, message):
        self._preview = self._recovery = None
        self.status.setText(str(message))

    def _load_after_reading(self):
        if self._relocation_work_busy(): return
        registry = self.registry
        self._preview = self._recovery = None
        self._run("Reading recorded model locations", lambda _job: registry.snapshot(), self._loaded)

    def _loaded(self, result):
        snapshot, self._token = result
        self._policy_snapshot = snapshot
        if self.service_factory is not None: self.service = self.service_factory(snapshot)
        self._preview = self._recovery = None
        self.rows.clear();self.details.clear()
        self.review_summary.setText('No current move preview. Choose exact copies and preview again before another move.')
        previous = {identity: (item.checkState(0), source.currentData(), declaration.currentData(), media.currentData())
            for identity, (item, source, declaration, media) in self._sources.items()}
        self._sources.clear(); self.files.clear()
        for identity in self.resource_ids:
            record = snapshot["resources"].get(identity)
            if record is None: continue
            locations, declarations = record.get("locations", ()), record.get("declarations", ())
            if len(locations) > 256 or len(declarations) > 100:
                raise ModelResourceError("A selected model exceeds the bounded location/declaration review. Narrow its recorded copies first.")
            filename = Path(locations[0]["path"]).name if locations else identity
            title = str(record.get("user", {}).get("display_name") or filename)
            item = QTreeWidgetItem([title, "", "", ""])
            item.setToolTip(0, identity); item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(0, Qt.Unchecked); self.files.addTopLevelItem(item)
            source, declaration, media = QComboBox(), QComboBox(), QComboBox()
            source.addItem("Choose exact source copy…", None)
            for location in locations:
                source.addItem(str(location["path"]), str(location["path"]))
                source.setItemData(source.count() - 1, str(location["path"]), Qt.ToolTipRole)
            declaration.addItem("Choose recorded Model Type / Family…", None)
            for entry in declarations:
                declaration.addItem(f"{entry['role']} / {entry['family']}", (entry["role"], entry["family"]))
            media.addItem("Choose media…", None)
            for name in ("Images", "Video"): media.addItem(name, name)
            if identity in previous:
                checked, *values = previous[identity]
                item.setCheckState(0, checked)
                for widget, value in zip((source, declaration, media), values):
                    widget.setCurrentIndex(next((index for index in range(widget.count()) if widget.itemData(index) == value), 0))
            for column, widget in enumerate((source, declaration, media), 1):
                widget.installEventFilter(self)
                self.files.setItemWidget(item, column, widget)
                widget.currentIndexChanged.connect(self._choices_changed)
            self._sources[identity] = item, source, declaration, media
        operations = snapshot.get("model_relocations", {})
        if not isinstance(operations, dict) or len(operations) > MAX_OPERATIONS:
            raise ModelResourceError("Relocation history is invalid or exceeds its supported bound; preserve it for review.")
        self.operations.clear(); self.operations.addItem("Choose recorded operation…", "")
        for operation, marker in reversed(tuple(operations.items())):
            if not isinstance(marker, dict): continue
            self.operations.addItem(f"{RECOVERY_LABELS.get(marker.get('phase'), 'Unknown state')} · {operation}", operation)
        self.status.setText(f"{len(self._sources):,} selected registered models; {len(operations):,} recorded operations. Nothing has been moved by this read.")

    def _choices_changed(self, *_):
        if self._preview is not None:
            self._preview = None
            self.review_summary.setText("File choices changed. Preview Checked Files again before moving anything.")
        self._update_actions()

    def _check_files_after_reading(self):
        if self._task is None:
            for item, *_rest in self._sources.values(): item.setCheckState(0, Qt.Checked)

    def _preview_files_after_reading(self):
        if self._relocation_work_busy(): return
        if not self._policy_current(): return
        selections = []
        for identity, (item, source, declaration, media) in self._sources.items():
            if item.checkState(0) != Qt.Checked: continue
            if not source.currentData() or not declaration.currentData() or not media.currentData():
                self._failed("Choose an exact source copy, recorded Model Type / Family and Images or Video for every checked model.")
                self._update_actions(); return
            role, family = declaration.currentData()
            selections.append(RelocationSelection(identity, Path(source.currentData()), role, family, media.currentData()))
        if not selections: return
        token = self._token
        service = self.service
        self._preview = self._recovery = None
        self._run("Previewing model file destinations", lambda job: service.preview(tuple(selections),
            expected_registry=token, should_cancel=lambda: job.cancel_requested, progress=self._progress(job)), self._previewed)

    def _previewed(self, preview):
        self._preview = preview; self.outcomes = ()
        self.rows.clear(); self.details.clear()
        for row in preview.rows:
            item = QTreeWidgetItem([str(row.selection.source), str(row.destination or "Unavailable"), f"{row.status}: {row.reason}"])
            item.setData(0, Qt.UserRole, row)
            if row.status == "ready":
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable); item.setCheckState(0, Qt.Unchecked)
            for column in range(3): item.setToolTip(column, item.text(column))
            self.rows.addTopLevelItem(item)
        ready = sum(row.status == "ready" for row in preview.rows)
        self.review_summary.setText(f"{len(preview.rows):,} reviewed · {ready:,} ready. Check the exact moves to apply. Originals at those source locations retire only after verified destination publication.")
        self.tabs.setCurrentIndex(1)
        self.status.setText("Preview only. No model files moved. Review destinations, holds and sidecar/engine notices.")
        if self.rows.topLevelItemCount(): self.rows.setCurrentItem(self.rows.topLevelItem(0))

    def _row_details(self):
        item = self.rows.currentItem()
        if item is None: return
        row = item.data(0, Qt.UserRole)
        if row is None: return
        if hasattr(row, "selection"):
            selection = row.selection
            self.details.setPlainText(f"Source: {selection.source}\nDestination: {row.destination or 'Unavailable'}\n"
                f"Model Type / Family: {selection.role} / {selection.family} · {selection.media_type}\n"
                f"Destination rule: {row.destination_reason}\n{row.status}: {row.reason}\n{row.companions_notice}\n{row.engine_notice}")
        else:
            self.details.setPlainText(f"Source: {row.source}\nDestination: {row.destination}\n{row.status}: {row.message}\nRecovery operation: {row.operation_id or 'Not started'}")
        self._update_actions()

    def _review_result_recovery_after_reading(self):
        item = self.rows.currentItem()
        result = item.data(0, Qt.UserRole) if item else None
        if self._task is not None or not result or not getattr(result, "operation_id", ""): return
        index = self.operations.findData(result.operation_id)
        if index < 0:
            self.status.setText("Reload Recorded State to find this recovery operation."); return
        self.operations.setCurrentIndex(index); self.tabs.setCurrentIndex(2)
        self._preview_recovery_after_reading()

    def _checked_rows(self):
        return tuple(self.rows.topLevelItem(index).data(0, Qt.UserRole).row_id
            for index in range(self.rows.topLevelItemCount())
            if self.rows.topLevelItem(index).checkState(0) == Qt.Checked)

    def _check_ready_after_reading(self):
        if self._task is not None or self._preview is None: return
        for index in range(self.rows.topLevelItemCount()):
            item = self.rows.topLevelItem(index)
            if item.data(0, Qt.UserRole).status == "ready": item.setCheckState(0, Qt.Checked)

    def _apply_after_reading(self):
        if self._relocation_work_busy() or self._preview is None: return
        if not self._policy_current(): return
        selected, preview = self._checked_rows(), self._preview
        if not selected: return
        service, registry, known = self.service, self.registry, {}
        expected = tuple((row.row_id, row.selection.source, row.destination, None)
            for row in preview.rows if row.row_id in selected)
        self._preview = None
        self.changed = True  # A cancelled result may still have published some files.
        self._run("Moving reviewed model files", lambda job: self._write_then_read(lambda: service.apply(preview, selected, confirmed=True,
            should_cancel=lambda: job.cancel_requested, progress=self._progress(job)), registry, known), self._applied,
            known=known, expected=expected)

    def _applied(self, result):
        outcomes, snapshot = result
        self._loaded(snapshot); self.outcomes = tuple(outcomes)
        self.rows.clear(); self.details.clear()
        for outcome in outcomes:
            item = QTreeWidgetItem([str(outcome.source), str(outcome.destination or "Unavailable"), f"{outcome.status}: {outcome.message}"])
            item.setData(0, Qt.UserRole, outcome)
            for column in range(3): item.setToolTip(column, item.text(column))
            self.rows.addTopLevelItem(item)
        complete = sum(outcome.status == "complete" for outcome in outcomes)
        if complete == len(outcomes) and outcomes:
            self.review_summary.setText(
                f"All {complete:,} selected model {'file' if complete == 1 else 'files'} moved. "
                "Review the saved results, then choose Done — Back to Models."
            )
        else:
            self.review_summary.setText(
                f"{complete:,} complete of {len(outcomes):,} selected files. Review each result; held or interrupted work may need Recovery."
            )
        self.status.setText("Recorded state reloaded. Other source copies and engine folder settings remain unchanged.")
        self.tabs.setCurrentIndex(1)
        if self.rows.topLevelItemCount(): self.rows.setCurrentItem(self.rows.topLevelItem(0))

    def _clear_recovery(self, *_):
        self._recovery = None
        self.recovery_details.clear(); self._update_actions()

    def _preview_recovery_after_reading(self):
        operation = self.operations.currentData()
        if self._relocation_work_busy() or not operation: return
        if not self._policy_current(): return
        self._preview = self._recovery = None
        service = self.service
        self._run("Reviewing exact move recovery", lambda job: service.preview_recovery(operation,
            should_cancel=lambda: job.cancel_requested, progress=self._progress(job)), self._recovery_previewed)

    def _recovery_previewed(self, preview):
        self._recovery = preview
        self.recovery_details.setPlainText(f"Operation: {preview.operation_id}\nState: {RECOVERY_LABELS.get(preview.status, 'Unknown state')}\n"
            f"Original source: {preview.source}\nOriginal destination: {preview.destination}\n{preview.message}\n"
            + ("Folder layout changed: this action keeps the original destination above.\n" if preview.layout_changed else "")
            + COMPANIONS_NOTICE + "\n" + ENGINE_NOTICE)
        self.status.setText("Recovery preview only. Apply this reviewed recovery to reconcile the exact recorded operation.")

    def _recover_after_reading(self):
        if self._relocation_work_busy() or self._recovery is None: return
        if not self._policy_current(): return
        preview, self._recovery = self._recovery, None
        service, registry, known = self.service, self.registry, {}
        expected = ((None, preview.source, preview.destination, preview.operation_id),)
        self.changed = True
        self._run("Recovering reviewed model move", lambda job: self._write_then_read(lambda: (service.recover(preview, confirmed=True,
            should_cancel=lambda: job.cancel_requested, progress=self._progress(job)),), registry, known), self._applied,
            known=known, expected=expected)

    def _setup_after_reading(self):
        if self._relocation_work_busy() or self.setup_folders is None: return
        refs = self._relocation_refs()
        setup, factory, identities = self.setup_folders, self.service_factory, self.resource_ids
        self._preview = self._recovery = None
        try: setup()
        except Exception as exc:
            if (any(a is not b for a,b in zip(refs,self._relocation_refs()))
                    or self.setup_folders is not setup or self.service_factory is not factory or self.resource_ids!=identities):
                self._relocation_hold=True
                self.status.setText('The owner changed while folder setup failed. Reopen the current review; no reload was submitted.');return
            self._failed(str(exc)); self._update_actions(); return
        if not self._finish_relocation_reading():
            self.status.setText('Folder setup returned. Finish reading, then choose Reload Recorded State explicitly. Setup was not undone.'); return
        if (any(a is not b for a,b in zip(refs,self._relocation_refs()))
                or self.setup_folders is not setup or self.service_factory is not factory or self.resource_ids!=identities):
            self._relocation_hold = True
            self.status.setText('The relocation owner changed after folder setup. Reopen the current review; no reload was submitted.');return
        self._load_after_reading()

    def _policy_current(self):
        if self.service_factory is None: return True
        context=self._relocation_context()
        try: current = self.service_factory(self._policy_snapshot)
        except Exception as exc:
            if not self._relocation_context_current(context):
                self._relocation_hold=True;self.status.setText('The source changed during folder-policy review. Reopen the current review; no operation was submitted.');return False
            self._failed(str(exc)); self._update_actions(); return False
        if not self._relocation_context_current(context):
            self._relocation_hold=True;self.status.setText('The source changed during folder-policy review. Reopen the current review; no operation was submitted.');return False
        keys = ("protected_roots", "managed_roots", "recorded_engine_roots")
        if any(getattr(current, key) != getattr(self.service, key) for key in keys):
            self.service = current
            self._failed("Protected or managed folder boundaries changed. Review the files or recovery again before applying anything.")
            self._update_actions(); return False
        return True

    def request_parent_close(self, continuation):
        if self._relocation_result_delivered or self._relocation_reading_busy or self._relocation_intent_busy:return False
        refs=self._relocation_refs()
        if not self._finish_relocation_reading():return False
        if any(a is not b for a,b in zip(refs,self._relocation_refs())):
            self._abandon_relocation_close();self._relocation_hold=True
            self.status.setText('The owner changed during reading. The parent-close request was abandoned.');return False
        self._parent_closing = True
        pending = self._task is not None or self._relocation_finishing
        self._relocation_parent_context = self._relocation_refs()
        request=object();self._relocation_parent_request=request if pending else None
        def finish_parent():
            if (self._relocation_parent_request is not request or not self._relocation_result_delivered
                    or self._task is not None or self._relocation_reading_busy or self._relocation_finishing):return
            if any(a is not b for a,b in zip(refs,self._relocation_refs())):
                self._abandon_relocation_close();return
            self._relocation_parent_request=None;self._close_parent=None
            continuation()
        self._close_parent = finish_parent if pending else None
        self.reject()
        return self._relocation_result_delivered if not pending else False

    def _stop(self):
        if self._relocation_intent_busy or self._relocation_finishing or self._relocation_result_delivered:return
        if not self._finish_relocation_reading():return
        self._request_relocation_stop()

    def _request_relocation_stop(self):
        if self._task is not None and self._task.job_id and not self._relocation_active['cancel_attempted']:
            self._relocation_active['cancel_attempted'] = True
            try:self._relocation_active['refs'][2].cancel(self._task.job_id)
            except Exception as exc:
                self._relocation_active['cancel_error'] = str(exc)
                self.status.setText('The stop request failed; original work remains owned. ' + str(exc)[:500])
                return
            self.status.setText("Stopping at the next safe boundary. Keep this window open until work settles.")

    def reject(self):
        self.done(QDialog.Rejected)

    def done(self, result):
        if self._relocation_result_delivered or self._relocation_reading_busy or self._relocation_intent_busy:return
        if not self._finish_relocation_reading():return
        if self._task is not None or self._relocation_finishing:
            if result==QDialog.Rejected:
                self._closing=True;self._request_relocation_stop()
            else:self.status.setText('Original relocation work is still owned. Wait, or choose Back to Models to request cancellation.')
            return
        if self._relocation_hold and self._relocation_returns and not self._relocation_returns[-1].get('reviewed'):
            self._abandon_relocation_close()
            self.status.setText('Review Original Result before leaving this held operation. No move or recovery will be repeated.');return
        if self._relocation_hold and result!=QDialog.Rejected:
            self.status.setText('The held operation is not a completed current review. Use Back to Models after reviewing its original evidence.');return
        if self._relocation_hold and self._relocation_returns and any(a is not b for a,b in zip(self._relocation_returns[-1]['refs'],self._relocation_refs())):
            self._parent_closing=True;self._close_parent=None;self._relocation_parent_request=None
        context=self._relocation_parent_context
        if context is not None and any(a is not b for a,b in zip(context,self._relocation_refs())):
            self._abandon_relocation_close()
            self.status.setText('The owner changed; the earlier parent-close request was abandoned. Choose Back to Models again.');return
        self._closing=False;self._relocation_result_delivered=True
        QDialog.done(self,result)

    def closeEvent(self, event):
        event.ignore();self.reject()

    def _abandon_relocation_close(self):
        self._closing=False;self._parent_closing=False;self._close_parent=None;self._relocation_parent_context=None;self._relocation_parent_request=None

    def _finish_relocation_reading(self):
        if self._relocation_reading_busy:return False
        from .learning_help_search import close_learning_libraries
        def readers():return tuple(c for c in self.findChildren(QDialog)
            if c.property('collectigenLearningLibraryOwner') or c.property('collectigenLearningSearchOwner'))
        self._relocation_reading_busy=True
        try:
            before=readers()
            try:ready=bool(close_learning_libraries(self)) and not any(c not in before for c in readers())
            except Exception:ready=False
        finally:self._relocation_reading_busy=False
        if not ready:
            self._abandon_relocation_close()
            self.status.setText('Finish or save independent reading, then deliberately choose this action again. Closing a reader will not replay it.')
        return ready

    def _relocation_context(self):
        refs=(*self._relocation_refs(),self.setup_folders,self.service_factory,self._preview,self._recovery,
            self._policy_snapshot,self._task,self._relocation_returns)
        values=(self._token,self.resource_ids,self.operations.currentData(),self._checked_rows(),
            self.rows.currentItem().data(0,Qt.UserRole) if self.rows.currentItem() is not None else None,
            tuple(getattr(self.service,k,None) for k in ('protected_roots','managed_roots','recorded_engine_roots')),
            tuple((identity,item.checkState(0),source.currentData(),declaration.currentData(),media.currentData())
                for identity,(item,source,declaration,media) in self._sources.items()))
        return refs,deepcopy(values)

    def _relocation_task_context(self):
        context=self._relocation_context()
        # Task identity and retained-return history change on terminal delivery.
        return context[0][:9],context[1]

    def _relocation_task_context_current(self,context):
        now=self._relocation_task_context()
        return all(a is b for a,b in zip(context[0],now[0])) and context[1]==now[1]

    def _relocation_context_current(self,context):
        now=self._relocation_context()
        return all(a is b for a,b in zip(context[0],now[0])) and context[1]==now[1]

    def _relocation_intent(self,action,*,allow_hold=False):
        if self._relocation_intent_busy or self._relocation_reading_busy or self._relocation_finishing or self._relocation_result_delivered or self._task is not None or self._closing:return
        if self._relocation_hold and not allow_hold:return
        context=self._relocation_context();self._relocation_intent_busy=True
        try:
            self._update_actions();ready=self._finish_relocation_reading()
            if not self._relocation_context_current(context):
                self._relocation_hold=True
                self.status.setText('The source or choices changed during reading. The earlier request was abandoned; reopen the current review.');return
            if ready:return action()
        finally:
            self._relocation_intent_busy=False;self._update_actions()
            if self._closing:self.done(QDialog.Rejected)

    def _held_reload_allowed(self):
        if not self._relocation_hold or self._task is not None or not self._relocation_returns:return False
        row=self._relocation_returns[-1]
        return (row.get('reviewed',False) and 'checked_outcomes' in row
            and all(a is b for a,b in zip(row['refs'],self._relocation_refs()))
            and self._relocation_task_context_current(row['task_context']))

    def _load(self):
        def load():
            if self._relocation_hold:
                if not self._held_reload_allowed():return
                self._relocation_hold=False
            self._load_after_reading()
        self._relocation_intent(load,allow_hold=self._held_reload_allowed())

    def _check_files(self):self._relocation_intent(self._check_files_after_reading)
    def _preview_files(self):self._relocation_intent(self._preview_files_after_reading)
    def _check_ready(self):self._relocation_intent(self._check_ready_after_reading)
    def _apply(self):self._relocation_intent(self._apply_after_reading)
    def _preview_recovery(self):self._relocation_intent(self._preview_recovery_after_reading)
    def _recover(self):self._relocation_intent(self._recover_after_reading)
    def _review_result_recovery(self):self._relocation_intent(self._review_result_recovery_after_reading)
    def _setup(self):self._relocation_intent(self._setup_after_reading)

    def _review_original_result(self):
        def review():
            row=self._original_relocation_row()
            if row is None:return
            lines=['Original returned relocation evidence — read-only','Viewing this result does not repeat a move, recovery or registry read.']
            for outcome in row.get('checked_outcomes',()):
                lines.extend([f'Row: {outcome.row_id} · Operation: {outcome.operation_id}',
                    f'Source: {outcome.source}',f'Destination: {outcome.destination}',f'{outcome.status}: {outcome.message}'])
            if 'checked_outcomes' not in row:lines.append('No checked move outcome is inferred from this diagnostic.')
            lines.extend(dict.fromkeys(v for v in (row['returned'].get('error',''),row['outer_error'],row['presentation_error']) if v))
            self.recovery_details.setPlainText('\n'.join(lines));self.tabs.setCurrentIndex(2);row['reviewed']=True
            self.status.setText('Original evidence reviewed. Choose Reload Recorded State explicitly if available, or Back to Models. No operation was repeated.')
        self._relocation_intent(review,allow_hold=True)

    def _original_relocation_row(self):
        if self._relocation_hold and self._relocation_returns:return self._relocation_returns[-1]
        return next((r for r in reversed(self._relocation_returns) if r.get('checked_outcomes')),None)

    def eventFilter(self,watched,event):
        if event.type() in (QEvent.MouseButtonPress,QEvent.MouseButtonDblClick,QEvent.KeyPress,QEvent.Wheel):
            if event.type()==QEvent.Wheel and not isinstance(watched,QComboBox):return super().eventFilter(watched,event)
            # The old native gesture is consumed even when reading closes successfully.
            if any(c.isVisible() and (c.property('collectigenLearningLibraryOwner') or c.property('collectigenLearningSearchOwner'))
                    for c in self.findChildren(QDialog)):
                self._finish_relocation_reading();event.accept();return True
        return super().eventFilter(watched,event)
