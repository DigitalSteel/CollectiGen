"""Real selector widgets over explicit memory metadata; no model/store jobs."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QMessageBox
from shiboken6 import isValid

from core.model_selection import ModelSelectionRow, VerifiedModelSelection, ModelSelectionService
from qt_app import model_selector_dialog as owner
from test_learning_focused_help_ui import library, wait_for, capture


@contextmanager
def actor(scope, tmp, monkeypatch, mode="ordinary", theme="dark", *, empty=False, role="checkpoint"):
    from qt_app.theme import apply_theme
    apply_theme(scope.app, theme, False)
    state = SimpleNamespace(revision="initial", records=0, retries=0, saves=0, source_current=True,
        task_list=[], forbidden=[], cancelled=[], defer_metadata=False)
    identities = ("sha256:" + "a" * 64, "sha256:" + "b" * 64)
    paths = (tmp / "synthetic" / "model-a.safetensors", tmp / "synthetic" / "model-b.safetensors")
    rows = tuple(ModelSelectionRow(resource_id=i, role=role, family="SDXL",
        display_name="Synthetic model " + str(n+1), default_name="synthetic-" + str(n+1), locations=(str(p),),
        tags=(), notes="Synthetic metadata only; no model file exists.", favorite=False, last_used_at="", use_count=0,
        cached_status="stored", verification_status="unverified", compatibility="unknown", recommendation_status="not_assessed",
        ready_to_run=False, search_text="synthetic model") for n,(i,p) in enumerate(zip(identities, paths)))
    state.project_rows = rows
    state.data = {"resources": {row.resource_id: {"identity": {"resource_id": row.resource_id},
        "declarations": [{"role": row.role, "family": row.family}], "locations": [{"path": row.locations[0]}]}
        for row in rows}}
    def forbidden(*args, **kwargs):
        state.forbidden.append(True); raise AssertionError("Actual model/registry/provider/child operation forbidden")
    registry = SimpleNamespace(path=tmp/'synthetic-registry.json', snapshot=lambda: (deepcopy(state.data), state.revision),
        register_managed_pack=forbidden)
    def inspection(path):
        def check():
            if not state.source_current: raise ValueError("synthetic source changed")
        return SimpleNamespace(path=Path(path), check_current=check)
    class Service:
        protected_roots = ()
        component_source = None
        summarize = staticmethod(ModelSelectionService.summarize)
        def project(self, **options):
            selected = () if empty else state.project_rows
            if options.get('role'): selected = tuple(row for row in selected if row.role == options['role'])
            return selected, state.revision
        def verify_and_record(self, identity, role, family, **options):
            state.records += 1; state.revision = 'after-record-' + str(state.records)
            row = next(row for row in rows if row.resource_id == identity)
            return VerifiedModelSelection(identity,role,family,row.locations[0],verified_inspection=inspection(row.locations[0]),registry_revision=state.revision)
        def reverify_recorded_selection(self, result, **options):
            state.retries += 1
            if options['expected_registry'] != state.revision or not state.source_current:
                raise ValueError('synthetic held selection changed')
            return replace(result, verified_inspection=inspection(result.path), registry_revision=state.revision)
        def save_preferences(self, identity, **options):
            state.saves += 1; state.revision = 'saved-pref-' + str(state.saves)
            state.project_rows = tuple(replace(row,display_name=options['display_name'] or row.default_name,
                favorite=options['favorite']) if row.resource_id==identity else row for row in state.project_rows)
            return state.revision
    class Signals(QObject):
        complete = Signal(object)
        failed = Signal(str)
        cancelled = Signal()
    class Task:
        def __init__(self, manager, label, callable_, **options):
            self.label=label; self.callable=callable_; self.job_id='memory-'+str(len(state.task_list)); self.signals=Signals()
            self.manager=manager
            self.job=SimpleNamespace(state='queued',current=0,total=0,message=label,cancel_requested=False)
            state.task_list.append(self)
        def start(self):
            self.job.state='running'
            if self.label == 'Reading model choices' and not state.defer_metadata: self.deliver()
        def deliver(self):
            def update(current,total,message):
                self.job.current,self.job.total,self.job.message=current,total,message
            try: value=self.callable(SimpleNamespace(cancel_requested=self.job.cancel_requested,update=update))
            except Exception as exc:
                self.job.state='failed';self.signals.failed.emit(str(exc));return
            self.job.state='cancelled' if self.job.cancel_requested else 'complete'
            if self.job.cancel_requested:self.signals.cancelled.emit()
            else:self.signals.complete.emit(value)
    monkeypatch.setattr(owner,'ModelSelectionService',lambda *a,**k:Service())
    monkeypatch.setattr(owner,'CoordinatedCallTask',Task)
    monkeypatch.setattr(owner.QFileDialog if hasattr(owner,'QFileDialog') else __import__('PySide6.QtWidgets',fromlist=['QFileDialog']).QFileDialog,'getOpenFileName',forbidden)
    def cancel(job_id):
        state.cancelled.append(job_id)
        task=next((task for task in state.task_list if task.job_id==job_id),None)
        if task is not None:task.job.cancel_requested=True
    jobs = SimpleNamespace(cancel=cancel,get=lambda job_id:next((task.job for task in state.task_list if task.job_id==job_id),None))
    from core.model_organization import normalize_model_family
    allowed = ((identities[0], 'checkpoint', normalize_model_family('SDXL')),) if mode == 'recipe' else ()
    d=owner.ModelSelectorDialog(registry,jobs,'SDXL',role=role,settings=None,
        task_focused=mode=='task',collect_for_import=mode=='import',allowed_declarations=allowed,
        choice_scope_label='Synthetic exact recipe' if allowed else '')
    scope.show(d,size=(1180,800)); scope.settle(2)
    if d.models.topLevelItemCount(): d.models.setCurrentItem(d.models.topLevelItem(0))
    scope.settle(2)
    result=SimpleNamespace(d=d,state=state,rows=rows,registry=registry,jobs=jobs,inspection=inspection)
    try: yield result
    finally:
        state.source_current=True
        d._selector_admission_unconfirmed=False
        if d._task is not None: d._task.signals.cancelled.emit()
        for child in d.findChildren(Reading): child.refuse=False; child.close()
        for child in d.findChildren(QDialog):
            if isValid(child) and (child.property('collectigenLearningLibraryOwner') or child.property('collectigenLearningSearchOwner')):
                child.close()
                wait_for(lambda child=child:not isValid(child) or not child.isVisible())
        for child in d.findChildren(QDialog):
            if isValid(child): child.close()
        d._preference_drafts.clear(); d.reject(); scope.settle(2)
        assert not state.forbidden


class Reading(QDialog):
    def __init__(self,parent):
        super().__init__(parent); self.setProperty('collectigenLearningLibraryOwner',True); self.refuse=True
    def closeEvent(self,event):
        if self.refuse: event.ignore()
        else: event.accept()


@pytest.mark.parametrize('mode',['ordinary','task','import','recipe'])
def test_real_selector_modes_construct_with_contextual_help_and_no_jobs_beyond_metadata(qt_test_scope,tmp_path,monkeypatch,mode):
    with actor(qt_test_scope,tmp_path,monkeypatch,mode) as o:
        assert o.d.help_button.learning_context=='model-selection'
        assert o.d._task is None and o.d._current_row() is not None
        assert o.state.records==o.state.saves==0
        if mode=='import': assert o.d.use_button.isEnabled() and not o.d.save_preferences_button.isEnabled()
        if mode=='task': assert not o.d.more_options_button.isChecked()
        if mode=='recipe': assert o.d.models.topLevelItemCount()==1


@pytest.mark.parametrize('action',['_save_preferences','_discard_pending_preferences','_use','_preview_managed_pack',
 '_register_managed_pack','_locate_exact_copy','_open_artwork','_manage_models','_find_model_metadata',
 '_open_upscaler_models','_collect_file_choice','_open_required_resources','reject','close'])
def test_refused_reading_precedes_consequential_selector_actions(qt_test_scope,tmp_path,monkeypatch,action):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d; reading=Reading(d); reading.show(); qt_test_scope.settle(2)
        before=(len(o.state.task_list),deepcopy(d._preference_drafts),d._closing,d._pack_preview,d._current_row())
        getattr(d,action)()
        assert before==(len(o.state.task_list),d._preference_drafts,d._closing,d._pack_preview,d._current_row())
        assert reading.isVisible() and d.isVisible() and o.state.records==o.state.saves==0


def test_refused_filter_reload_keeps_drafts_and_cannot_save_old_editors_on_another_row(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d; first=o.rows[0].resource_id
        d.display_name.setText('Pending first name'); assert first in d._preference_drafts
        reading=Reading(d); reading.show()
        d.search.setText('new pending filter')
        assert d._filter_reload_held and d._current_row() is None and first in d._preference_drafts
        assert not d.save_preferences_button.isEnabled()
        reading.refuse=False; reading.close(); d._load(); qt_test_scope.settle(2)
        d.models.setCurrentItem(d.models.topLevelItem(1)); qt_test_scope.settle(1)
        assert d._active_preference_id==o.rows[1].resource_id
        assert d.display_name.text()!='Pending first name' and first in d._preference_drafts


def test_reading_may_remain_open_during_passive_cached_row_editor_reconciliation(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d; d.display_name.setText('First model draft'); first=o.rows[0].resource_id
        reading=Reading(d); reading.show(); d.models.setCurrentItem(d.models.topLevelItem(1))
        assert reading.isVisible() and d._active_preference_id==o.rows[1].resource_id
        assert d._preference_drafts[first][0]=='First model draft'
        assert d.display_name.text()!='First model draft'
        d._active_preference_id=first  # Defensive mismatch must never dispatch a save.
        reading.refuse=False; reading.close(); calls=len(o.state.task_list)
        d._save_preferences(); assert len(o.state.task_list)==calls and o.state.saves==0


def test_normal_use_returns_at_single_guarded_signal_without_second_verification(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d; observed=[]; d.accepted.connect(lambda:observed.append((d.selected_resource_id,d.selected_path)))
        QTest.mouseClick(d.use_button,Qt.LeftButton); task=d._task; assert task is not None
        task.deliver(); qt_test_scope.settle(2)
        assert observed==[(o.rows[0].resource_id,o.rows[0].locations[0])]
        assert o.state.records==1 and o.state.retries==0
        d.accept(); assert len(observed)==1


def test_usage_fact_survives_reading_refusal_and_retry_is_readonly(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d; QTest.mouseClick(d.use_button,Qt.LeftButton); task=d._task
        reading=Reading(d); reading.show(); task.deliver(); qt_test_scope.settle(2)
        assert o.state.records==1 and d.selected_resource_id=='' and d._selector_ui_held
        assert d._selector_operation_outcomes[-1]['acknowledged']
        reading.refuse=False; reading.close()
        QTest.mouseClick(d.use_button,Qt.LeftButton); assert d._task is not None
        d._task.deliver(); qt_test_scope.settle(2)
        assert o.state.records==1 and o.state.retries==1 and d.selected_resource_id==o.rows[0].resource_id


def test_import_collection_does_not_write_usage_or_preferences(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch,'import') as o:
        d=o.d; QTest.mouseClick(d.use_button,Qt.LeftButton); d._task.deliver(); qt_test_scope.settle(2)
        assert d.selected_resource_id==o.rows[0].resource_id and d.selected_path==o.rows[0].locations[0]
        assert o.state.records==o.state.retries==o.state.saves==0


@pytest.mark.parametrize('mode',['ordinary','task','import','recipe'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_selector_help_reaches_shared_library_source_guide(qt_test_scope,tmp_path,monkeypatch,library,mode,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,mode,theme) as o:
        d=o.d
        capture(d,f'{theme}-selector-{mode}','01_selector')
        QTest.mouseClick(d.help_button,Qt.LeftButton)
        help_dialog=d.help_button._help_dialog; assert help_dialog is not None and help_dialog.isVisible()
        buttons=help_dialog.findChildren(QDialogButtonBox)
        library_button=next(b for box in buttons for b in box.buttons() if b.text()=='Learning Library…')
        QTest.mouseClick(library_button,Qt.LeftButton)
        created=library[1]; wait_for(lambda:bool(created) and created[-1].isVisible())
        reader=created[-1]; wait_for(lambda:reader._task is None and reader._reader is not None)
        assert reader._context=='model-selection' and reader._current.topic.topic_id=='learning:model-selection'
        capture(reader._reader,f'{theme}-selector-{mode}','03_article')
        if mode == 'ordinary':
            guide = reader._reader.guide
            bar = guide.verticalScrollBar()
            page = 0
            while bar.value() < bar.maximum():
                bar.setValue(min(bar.maximum(), bar.value() + max(1, bar.pageStep() - 24)))
                QTest.qWait(15)
                capture(reader._reader, f'{theme}-selector-{mode}', f'04_article_scroll_{page:02d}')
                page += 1
        reader._reader.close()
        qt_test_scope.settle(2)
        capture(reader,f'{theme}-selector-{mode}','02_library')
        if mode == 'ordinary':
            QTest.mouseClick(reader.details_button, Qt.LeftButton)
            capture(reader, f'{theme}-selector-{mode}', '05_source_review')
        QTest.mouseClick(reader.buttons.button(QDialogButtonBox.Close),Qt.LeftButton)
        wait_for(lambda:not isValid(reader) or not reader.isVisible())
        help_dialog.close()


@pytest.mark.parametrize('mode',['ordinary','task'])
def test_f1_from_primary_action_reaches_the_selector_context(qt_test_scope,tmp_path,monkeypatch,mode):
    with actor(qt_test_scope,tmp_path,monkeypatch,mode) as o:
        d=o.d; d.activateWindow(); d.use_button.setFocus(); wait_for(d.use_button.hasFocus)
        QTest.keyClick(d.use_button,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
        assert d.help_button.learning_context=='model-selection'
        assert d.help_button._help_dialog.windowTitle()=='Model selection Help'
        d.help_button._help_dialog.close()


@pytest.mark.parametrize('child_name',['_artwork_dialog','_companion_dialog','_exact_copy_dialog'])
def test_deferred_child_close_never_accepts_and_explicit_retry_does_not_double_count(qt_test_scope,tmp_path,monkeypatch,child_name):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d
        class Review(QDialog):
            continuation=None
            def request_parent_close(self,continuation):self.continuation=continuation;return False
        child=Review(d); child.show(); setattr(d,child_name,child)
        d._use(); d._task.deliver(); qt_test_scope.settle(2)
        assert d.isVisible() and d.selected_resource_id=='' and o.state.records==1
        child.hide(); callback=child.continuation; callback(); callback()
        assert d.selected_resource_id=='' and d.isVisible()
        d._use(); d._task.deliver(); qt_test_scope.settle(2)
        assert d.selected_resource_id==o.rows[0].resource_id and o.state.records==1 and o.state.retries==1
        callback(); assert d.selected_resource_id==o.rows[0].resource_id


@pytest.mark.parametrize('change',['revision','source','selection','location','constraint'])
def test_final_acceptance_rechecks_after_review_teardown(qt_test_scope,tmp_path,monkeypatch,change):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d
        def changed():
            if change=='revision':o.state.revision='external'
            elif change=='source':o.state.source_current=False
            elif change=='selection':d.models.setCurrentItem(d.models.topLevelItem(1))
            elif change=='location':o.state.data['resources'][o.rows[0].resource_id]['locations']=[]
            else:d.allowed_declarations=frozenset({(o.rows[1].resource_id,'checkpoint','SDXL')})
        monkeypatch.setattr(d.browser,'close_artwork',changed)
        d._use(); d._task.deliver(); qt_test_scope.settle(2)
        assert d.isVisible() and d.selected_resource_id=='' and o.state.records==1
        monkeypatch.setattr(d.browser,'close_artwork',lambda:None)


def test_reading_refusal_precedes_preference_discard_prompt_and_cancel(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d; d.display_name.setText('Pending name'); before=deepcopy(d._preference_drafts)
        answers=[]; monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:answers.append(True) or QMessageBox.No)
        reading=Reading(d); reading.show(); d.reject()
        assert answers==[] and d._preference_drafts==before and not d._closing
        reading.refuse=False; reading.close(); d.reject()
        assert len(answers)==1 and d._preference_drafts==before and d.isVisible()
        monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:QMessageBox.Yes)
        d.reject(); assert not d.isVisible() and o.state.saves==0


def test_completed_use_fact_stays_rejected_when_close_wins_after_reading(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d; d._use(); task=d._task
        value=task.callable(SimpleNamespace(cancel_requested=False,update=lambda *a:None))
        reading=Reading(d); reading.show(); d.reject()
        assert not d._closing and o.state.cancelled==[]
        reading.refuse=False; reading.close(); d.reject(); task.signals.cancelled.emit()
        assert not d.isVisible() and d.result()==QDialog.Rejected and d.selected_resource_id==''
        assert d._selector_operation_outcomes[-1]['acknowledged'] and o.state.records==1
        task.signals.complete.emit(value); assert d.selected_resource_id==''


def test_new_preference_draft_survives_saved_result_and_passive_reload(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d; d.display_name.setText('Submitted name'); d._save_preferences(); task=d._task
        d.display_name.setText('Later unsaved name')
        task.deliver(); qt_test_scope.settle(2)
        assert d._preference_drafts[o.rows[0].resource_id][0]=='Later unsaved name'
        assert d.display_name.text()=='Later unsaved name' and o.state.saves==1
        assert not d.save_preferences_button.isEnabled()


@pytest.mark.parametrize('reason',['Background work is shutting down.',
 'Background work queue is at capacity; retry after active work finishes.'])
def test_known_preenrollment_rejection_does_not_latch_busy_or_invent_effects(qt_test_scope,tmp_path,monkeypatch,reason):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        base=type(o.state.task_list[-1])
        class Rejected(base):
            def __init__(self,*a,**k):super().__init__(*a,**k);self.job_id=''
            def start(self):raise RuntimeError(reason)
        monkeypatch.setattr(owner,'CoordinatedCallTask',Rejected)
        o.d._use(); assert o.d._task is None and o.state.records==0
        assert 'not admitted' in o.d.status.text() and not getattr(o.d,'_selector_operation_outcomes',())


def test_unknown_admission_failure_is_an_explicit_owner_hold_not_false_drain(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        base=type(o.state.task_list[-1])
        class Unknown(base):
            def __init__(self,*a,**k):super().__init__(*a,**k);self.job_id=''
            def start(self):raise RuntimeError('synthetic unconfirmed admission')
        monkeypatch.setattr(owner,'CoordinatedCallTask',Unknown)
        o.d._use(); task=o.d._task; calls=len(o.state.task_list)
        o.d.reject(); o.d._use()
        assert o.d._task is task and o.d.isVisible() and o.d._selector_admission_unconfirmed
        assert len(o.state.task_list)==calls and o.state.records==0 and o.state.cancelled==[]
        assert 'Feedback' in o.d.status.text()
        assert not o.d.stop_work_button.isEnabled() and not o.d.cancel_button.isEnabled()


def test_recipe_empty_state_has_no_invented_choice(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch,'recipe',empty=True) as o:
        assert o.d._current_row() is None and not o.d.use_button.isEnabled()
        o.d.done(QDialog.Accepted)
        assert o.d.isVisible() and o.d.selected_resource_id=='' and o.state.records==0


def test_browser_layout_persistence_is_separate_and_guarded_by_reading(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d; writes=[]; d._view_preferences_writable=True; d._view_preferences_saved={}
        d.settings=SimpleNamespace(update_resource_browser_view=lambda *a,**k:writes.append((a,k)) or {'saved':True})
        reading=Reading(d); reading.show(); d._save_browser_view({'card_size':128})
        assert writes==[] and 'window only' in d.view_preferences_notice.text()
        reading.refuse=False; reading.close(); d._save_browser_view({'card_size':128})
        assert len(writes)==1 and d._view_preferences_saved=={'saved':True}


def test_stale_held_recheck_never_counts_again_until_explicit_fresh_review(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d; d._use(); task=d._task
        reading=Reading(d); reading.show(); task.deliver()
        reading.refuse=False; reading.close(); o.state.revision='external change'
        d._use(); d._task.deliver()
        assert o.state.records==1 and o.state.retries==1 and d.selected_resource_id==''
        assert d._held_recheck_failed
        d._load(); d.models.setCurrentItem(d.models.topLevelItem(0)); d._use(); d._task.deliver()
        assert o.state.records==2 and d.selected_resource_id==o.rows[0].resource_id


def test_missing_postsave_revision_keeps_history_fact_but_holds_choice(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d; original=d.service.verify_and_record
        monkeypatch.setattr(d.service,'verify_and_record',lambda *a,**k:replace(original(*a,**k),
            registry_revision='',verification_error='synthetic saved revision unavailable'))
        d._use(); d._task.deliver()
        assert o.state.records==1 and d.selected_resource_id=='' and d._selector_operation_outcomes[-1]['acknowledged']
        assert 'saved revision unavailable' in d.status.text()


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('phase',['metadata','verification','held_retry'])
def test_delayed_selector_widgets_show_phase_elapsed_activity_and_real_totals(qt_test_scope,tmp_path,monkeypatch,library,phase,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,theme=theme) as o:
        d=o.d
        if phase=='metadata':
            o.state.defer_metadata=True
            QTest.mouseClick(d.reload_button,Qt.LeftButton)
        elif phase=='held_retry':
            QTest.mouseClick(d.use_button,Qt.LeftButton)
            reading=Reading(d);reading.show();d._task.deliver()
            reading.refuse=False;reading.close()
            QTest.mouseClick(d.use_button,Qt.LeftButton)
        else:QTest.mouseClick(d.use_button,Qt.LeftButton)
        task=d._task;binding=d._window_job_progress
        assert task is not None and binding.task is task and d.stop_work_button.isVisible()
        assert binding.bar.value()==0 and 'Total not yet known' in binding.bar.format() and binding.activity.active
        assert task.label in binding.phase.toolTip()
        before=binding.activity._phase
        QTest.qWait(1100);binding.refresh()
        assert 'Elapsed 1s' in binding.bar.toolTip() or 'Elapsed 1s' in binding.bar.accessibleDescription()
        if binding.activity._motion_enabled():assert binding.activity._phase!=before
        assert d.isVisible() and d._task is task
        group=f'{theme}-selector-delayed-{phase}'
        capture(d,group,'01_unknown_total')
        if phase!='metadata':
            task.job.current,task.job.total,task.job.message=25,100,'Synthetic exact-file progress: 25 of 100 MiB'
            binding.refresh();qt_test_scope.settle(2)
            assert binding.bar.value()==25 and binding.bar.maximum()==100
            assert not binding.activity.active and 'MiB' in binding.bar.toolTip()
            capture(d,group,'02_measured_total')
        task.deliver();qt_test_scope.settle(2)
        assert binding.task is None and not binding.timer.isActive() and not binding.activity.active
        if phase=='metadata':assert d.isVisible() and not d.stop_work_button.isVisible()
        else:assert d.result()==QDialog.Accepted and o.state.records==1


@pytest.mark.parametrize('theme',['dark','light'])
def test_stop_settles_reading_retains_observer_and_completed_effect_then_needs_explicit_retry(qt_test_scope,tmp_path,monkeypatch,library,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,theme=theme) as o:
        d=o.d;QTest.mouseClick(d.use_button,Qt.LeftButton);task=d._task
        reading=Reading(d);reading.show()
        d._stop_selector_work()
        assert not o.state.cancelled and not d._selector_stop_requested and d._task is task
        reading.refuse=False;reading.close()
        QTest.mouseClick(d.stop_work_button,Qt.LeftButton)
        assert o.state.cancelled==[task.job_id] and d._task is task and not d._closing
        assert not d.stop_work_button.isEnabled() and d.isVisible()
        assert d.cancel_button.text()=='Stop and Close'
        capture(d,f'{theme}-selector-stop','01_requested_stop')
        d._stop_selector_work();assert len(o.state.cancelled)==1
        task.deliver();qt_test_scope.settle(2)
        assert d._task is None and d.isVisible() and d.selected_resource_id==''
        assert o.state.records==1 and d._selector_operation_outcomes[-1]['acknowledged']
        assert not d._window_job_progress.timer.isActive()
        assert d.cancel_button.text()=='Cancel'
        assert 'history was already recorded' in d.status.text() and 'without recording it twice' in d.status.text()
        capture(d,f'{theme}-selector-stop','02_stopped_effects_retained')
        footer=d._window_status_footer
        QTest.mouseClick(footer.details_button,Qt.LeftButton);qt_test_scope.settle(2)
        assert footer.context.isVisible() and d.status.isVisible() and 'history was already recorded' in d.status.text()
        capture(d,f'{theme}-selector-stop','03_stopped_details')
        QTest.mouseClick(footer.details_button,Qt.LeftButton)
        QTest.mouseClick(d.use_button,Qt.LeftButton);d._task.deliver()
        assert o.state.records==1 and o.state.retries==1 and d.result()==QDialog.Accepted


@pytest.mark.parametrize('theme',['dark','light'])
def test_failed_task_releases_progress_and_retry_has_one_binding(qt_test_scope,tmp_path,monkeypatch,library,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,theme=theme) as o:
        d=o.d;QTest.mouseClick(d.use_button,Qt.LeftButton);task=d._task;binding=d._window_job_progress
        task.job.state='failed';task.signals.failed.emit('Synthetic verification failure')
        assert d._task is None and binding.task is None and not binding.timer.isActive()
        assert d.isVisible() and 'Synthetic verification failure' in d.status.text()
        assert not d.stop_work_button.isVisible() and d.cancel_button.text()=='Cancel'
        capture(d,f'{theme}-selector-failure','01_failure')
        QTest.mouseClick(d.use_button,Qt.LeftButton)
        assert d._window_job_progress is binding and binding.task is d._task
        d._task.deliver();assert d.result()==QDialog.Accepted and o.state.records==1


@pytest.mark.parametrize('kind',['preferences','managed_pack'])
def test_stop_reports_other_acknowledged_effects_without_replaying_writes(qt_test_scope,tmp_path,monkeypatch,kind):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d
        if kind=='preferences':
            operation=(kind,(o.rows[0].resource_id,('New',True,'Saved',False),'New',True,'initial'))
            value='saved revision';message='already saved'
        else:
            operation=(kind,('synthetic-pack','synthetic-component','synthetic/path','initial'))
            value='synthetic-pack';message='already registered'
        d._run('Synthetic returned effect',lambda job:value,lambda result:None,operation=operation)
        QTest.mouseClick(d.stop_work_button,Qt.LeftButton);d._task.deliver()
        assert message in d.status.text() and d._selector_operation_outcomes[-1]['acknowledged']
        assert d.isVisible() and d.selected_resource_id=='' and o.state.saves==o.state.records==0
