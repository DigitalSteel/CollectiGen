"""Main import reading over supplied metadata/memory tasks; no import effects."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from threading import Event
import ast,copy,json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QFileDialog
from core.background_jobs import BackgroundJobManager
from core.model_import_plan import ImportPlan,ImportStep,ImportReview,StepResult
from qt_app import model_import_plan_dialog as owner
from tests.test_learning_ingest_import_review_ui import Reading,scroll,open_library
from test_learning_focused_help_ui import library,wait_for,capture

INTENTS=['_read_source','_request_setup','_folder_locations','_review_folders',
    '_review_choice','_open_collection','_split_choice','_required_resources',
    '_review_plan','_apply_plan','_apply_revision','_review_saved_files',
    '_review_fast_recovery','_review_remaining','_open_saved','_browse_saved_import','open_saved_import']


@contextmanager
def actor(scope,tmp,m,mode='initial',theme='dark'):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False);forbidden_calls=[];scheduled=[];native=[]
    def forbidden(*a,**k):forbidden_calls.append(True);raise AssertionError('Actual receipt/model/source/import/native operation forbidden')
    registry=SimpleNamespace(path=tmp/'synthetic-registry.json',snapshot=forbidden)
    for name in ['ModelImportPlanService','ImportReceiptStore']:m.setattr(owner,name,forbidden)
    m.setattr(QFileDialog,'getOpenFileName',forbidden)
    jobs=BackgroundJobManager()
    def no_native(*a):native.append(True);return forbidden()
    d=owner.ModelImportPlanDialog(registry,jobs,environment_factory=forbidden,open_fast_recovery=no_native)
    store=SimpleNamespace(directory=tmp/'synthetic-records')
    m.setattr(d,'_receipt_store',lambda:store);m.setattr(d,'_ensure_environment',forbidden)
    step=ImportStep('synthetic-registration','registration',(),{},dict(files=[dict(path=str(tmp/'synthetic-model.safetensors'),resource_id='synthetic-id')]))
    plan=ImportPlan({'synthetic':'source-binding'},'synthetic-token',(step,))
    review=ImportReview('synthetic-review',plan,(StepResult(step.step_id,'ready',message='Supplied synthetic review;no file inspected'),),'synthetic-fingerprint')
    if mode!='initial':
        d._source_binding=copy.deepcopy(plan.source_binding);d._reviewed(review)
        if mode=='saved':
            d._approval_id='synthetic-approval';d._displayed_revision='synthetic-revision';d._approved_plan=plan;d._review=None
            d._saved_step_states={step.step_id:'not_started'};d._show_steps(saved=True);d._show_saved_location()
        d._update_actions()
    scope.show(d,size=(d.width(),d.height()))
    o=SimpleNamespace(d=d,jobs=jobs,plan=plan,review=review,step=step,native=native,scheduled=scheduled,forbidden=forbidden_calls)
    try:yield o
    finally:
        for child in d.findChildren(Reading):child.refuse=False;child.close()
        d.reject();jobs.shutdown();scope.settle(2);assert not forbidden_calls and not native


def state(d):
    return (copy.deepcopy(d._choices),d._review,d._plan,d._approval_id,d._displayed_revision,d._revision_review,
        d._pending_revision,d._child,d._folder_editor_open,d._closing,d._closed,d._close_parent)


def memory_dispatch(o,m):
    m.setattr(o.d,'_run',lambda title,function,callback:o.scheduled.append((title,callback)))


def test_main_constructor_is_metadata_only(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        assert o.d._service is None and o.d._store is None and o.d._task is None
        assert o.d.isVisible() and not o.forbidden


def test_parent_refusal_precedes_close_flags(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d;before=state(d);child=Reading(d);continued=[]
        assert not d.request_parent_close(lambda:continued.append(True))
        assert state(d)==before and d.isVisible() and not continued


@pytest.mark.parametrize('revision',[False,True])
def test_acknowledged_approval_waits_before_new_execution(qt_test_scope,tmp_path,monkeypatch,revision):
    with actor(qt_test_scope,tmp_path,monkeypatch,'saved' if revision else 'review') as o:
        d=o.d;memory_dispatch(o,monkeypatch);child=Reading(d)
        if revision:d._revision_review=o.review;d._pending_revision=True;d._revision_approved(('synthetic-new-revision',False))
        else:d._approved(('synthetic-approval',False))
        d._update_actions()  # Normally supplied by _finish after this callback.
        assert d._approval_id=='synthetic-approval' and d._approved_plan is o.plan
        assert not o.scheduled and 'Finish reading' in d.status.text()
        assert d._displayed_revision==('synthetic-new-revision' if revision else 'synthetic-approval')
        child.refuse=False;child.close();QTest.qWait(20);assert not o.scheduled
        QTest.mouseClick(d.resume,Qt.LeftButton);assert len(o.scheduled)==1


@pytest.mark.parametrize('intent',INTENTS)
def test_new_intents_settle_reading_before_state_or_job(qt_test_scope,tmp_path,monkeypatch,intent):
    with actor(qt_test_scope,tmp_path,monkeypatch,'saved') as o:
        d=o.d;memory_dispatch(o,monkeypatch);before=state(d);child=Reading(d)
        action=getattr(d,intent);action(tmp_path/'synthetic-records/synthetic-approval/plan.json') if intent=='open_saved_import' else action()
        assert state(d)==before and not o.scheduled and not o.native
        # Ordering is unconditional,including public/file-dialog entry methods;
        # source AST ensures a failed prerequisite did not produce a false pass.
        cls=next(n for n in ast.parse(Path('qt_app/model_import_plan_dialog.py').read_text()).body if isinstance(n,ast.ClassDef) and n.name=='ModelImportPlanDialog')
        method=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name==intent)
        assert isinstance(method.body[0],ast.If) and 'close_learning_libraries' in ast.unparse(method.body[0].test)
        child.refuse=False;child.close();QTest.qWait(20);assert state(d)==before and not o.scheduled


@pytest.mark.parametrize('route',['accept','reject','close','done','parent'])
def test_completion_routes_wait_for_reading(qt_test_scope,tmp_path,monkeypatch,route):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d;before=state(d);child=Reading(d);continued=[]
        def finish():
            if route=='done':d.done(QDialog.Accepted)
            elif route=='parent':return d.request_parent_close(lambda:continued.append(True))
            else:getattr(d,route)()
        finish();assert state(d)==before and d.isVisible() and not continued
        child.refuse=False;child.close();QTest.qWait(20);assert d.isVisible();finish()
        assert not d.isVisible() and d._closed and not continued


@pytest.mark.parametrize('handoff',['saved-list','saved-files','fast-recovery'])
@pytest.mark.parametrize('closing',[False,True])
def test_late_handoffs_never_open_during_hold_or_close(qt_test_scope,tmp_path,monkeypatch,handoff,closing):
    with actor(qt_test_scope,tmp_path,monkeypatch,'saved') as o:
        d=o.d;memory_dispatch(o,monkeypatch);child=Reading(d);d._closing=closing
        # Child constructors/actual native bridge are forbidden in either case.
        def forbidden(*a,**k):raise AssertionError('Late child must not open')
        monkeypatch.setattr(owner,'SavedModelImportPicker',forbidden)
        if handoff=='saved-list':d._saved_imports_listed([])
        elif handoff=='saved-files':d._saved_files_proven(d._approval_id,d._displayed_revision,o.step)
        else:d._fast_recovery_ready('synthetic-operation')
        assert d._child is None and not o.native and not o.scheduled
        if not closing:assert 'Finish reading' in d.status.text()
        d._closing=False


@pytest.mark.parametrize('late_reading',[False,True])
def test_task_drain_retains_callback_and_continuation_once(qt_test_scope,tmp_path,monkeypatch,late_reading):
    entered,release=Event(),Event()
    try:
        with actor(qt_test_scope,tmp_path,monkeypatch) as o:
            d=o.d;continued=[];delivered=[]
            def work(job):entered.set();assert release.wait(6);return 'synthetic acknowledged result'
            d._run('Synthetic import metadata hold',work,delivered.append);wait_for(entered.is_set);task=d._task;child=Reading(d)
            assert not d.request_parent_close(lambda:continued.append(True))
            assert not d._closing and d._close_parent is None and not o.jobs.get(task.job_id).cancel_requested
            child.refuse=False;child.close();assert not d.request_parent_close(lambda:continued.append(True))
            assert d._closing and not d.help_button.isEnabled() and o.jobs.get(task.job_id).cancel_requested
            if late_reading:child=Reading(d)
            release.set();wait_for(lambda:d._task is None)
            assert delivered==['synthetic acknowledged result']
            if late_reading:
                assert d.isVisible() and not d._closed and not continued and d.close_button.isEnabled()
                child.refuse=False;child.close();QTest.qWait(20);assert not continued;QTest.mouseClick(d.close_button,Qt.LeftButton)
            wait_for(lambda:not d.isVisible());assert continued==[True]
    finally:release.set()


def test_direct_done_drains_active_memory_task(qt_test_scope,tmp_path,monkeypatch):
    entered,release=Event(),Event()
    try:
        with actor(qt_test_scope,tmp_path,monkeypatch) as o:
            d=o.d;delivered=[]
            def work(job):entered.set();assert release.wait(6);return 'retained'
            d._run('Synthetic done hold',work,delivered.append);wait_for(entered.is_set)
            d.done(QDialog.Accepted);assert d.isVisible() and d._closing and not d._closed
            release.set();wait_for(lambda:not d.isVisible());assert delivered==['retained']
    finally:release.set()


def test_cancel_safely_and_delayed_feedback_ignore_reading_hold(qt_test_scope,tmp_path,monkeypatch):
    entered,release=Event(),Event()
    try:
        with actor(qt_test_scope,tmp_path,monkeypatch) as o:
            d=o.d;delivered=[]
            def work(job):entered.set();assert release.wait(6);return 'retained after safe cancel'
            d._run('Synthetic import metadata hold',work,delivered.append);wait_for(entered.is_set)
            QTest.qWait(1100);binding=d._window_job_progress;binding.refresh()
            assert 'Elapsed 1s' in binding.bar.accessibleDescription() and binding.activity.active and binding.timer.isActive()
            capture(d,'dark-import-delayed','01_phase_wait');child=Reading(d)
            QTest.mouseClick(d.stop,Qt.LeftButton);assert o.jobs.get(d._task.job_id).cancel_requested and child.isVisible()
            release.set();wait_for(lambda:d._task is None);assert delivered==['retained after safe cancel']
            capture(d,'dark-import-delayed','02_cancelled_result_retained')
    finally:release.set()


def test_failure_retains_context_and_requires_retry(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d
        def fail(job):raise OSError('Synthetic metadata unavailable')
        d._run('Synthetic failed metadata',fail,lambda result:None);wait_for(lambda:d._task is None)
        assert 'Synthetic metadata unavailable' in d.status.text()
        memory_dispatch(o,monkeypatch);child=Reading(d);QTest.mouseClick(d.open_saved,Qt.LeftButton);assert not o.scheduled
        child.refuse=False;child.close();QTest.qWait(20);assert not o.scheduled
        QTest.mouseClick(d.open_saved,Qt.LeftButton);assert len(o.scheduled)==1


def test_accepted_review_delivery_is_independent(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        child=Reading(o.d);o.d._reviewed(o.review);o.d._update_actions()
        assert o.d._review is o.review and o.d._plan is o.plan and child.isVisible()


@pytest.mark.parametrize('delivery',['saved-opened','executed'])
def test_accepted_context_and_result_delivery_is_independent(qt_test_scope,tmp_path,monkeypatch,delivery):
    with actor(qt_test_scope,tmp_path,monkeypatch,'review') as o:
        d=o.d;child=Reading(d);changed=[];completed=[];d.changed.connect(changed.append);d.completed.connect(completed.append)
        if delivery=='saved-opened':
            d._saved_opened(('synthetic-approval',o.plan,'synthetic-revision',{o.step.step_id:'not_started'}))
            assert d._plan is o.plan and d._approval_id=='synthetic-approval' and not changed and not completed
        else:
            result=SimpleNamespace(status='completed',steps=(StepResult(o.step.step_id,'completed'),),message='Synthetic acknowledged completion')
            d._executed(result);assert changed==[result] and completed==[result] and d.has_changed
        assert child.isVisible() and not o.forbidden


def test_draft_controls_remain_independent(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d;monkeypatch.setattr(d,'_organization_status',lambda:True)  # No policy/readiness projection claim.
        d._inventory=SimpleNamespace(model_root='synthetic-metadata');d._source_binding={'synthetic':'source'}
        for i in range(2):
            d.add_import_choice(dict(kind='acquisition',role='checkpoint',family='synthetic',
                plan=dict(destination=str(tmp_path/f'synthetic-{i}.safetensors'),sha256='0'*64,size=1),media_type='Images'))
        child=Reading(d);QTest.mouseClick(d.optional_toggle,Qt.LeftButton)
        assert d.prepare_fast.isVisible() and d.prepare_fast.isEnabled()
        d.prepare_fast.setFocus();QTest.keyClick(d.prepare_fast,Qt.Key_Space);assert d.prepare_fast.isChecked()
        d.media_type.setCurrentIndex(d.media_type.findData('Video'));assert d._choices[-1]['media_type']=='Video'
        QTest.mouseClick(d.remove_choice,Qt.LeftButton);assert len(d._choices)==1 and child.isVisible()
        capture(d,'dark-main-draft','01_independent_optional_draft')


def test_external_child_drain_preserves_once_only_continuation(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d;child=QDialog(d);child.setWindowTitle('Synthetic external child');requests=[];continued=[]
        monkeypatch.setattr(child,'request_parent_close',lambda cont:requests.append(cont) or False,raising=False)
        child.finished.connect(lambda result:d._fast_recovery_closed(child));child.show();d._child=child;d._update_actions();reading=Reading(d)
        assert not d.request_parent_close(lambda:continued.append(True)) and not requests and not d._closing
        reading.refuse=False;reading.close();assert not d.request_parent_close(lambda:continued.append(True))
        assert len(requests)==1 and d.isVisible() and not d._closed
        child.reject();wait_for(lambda:not d.isVisible());assert continued==[True]
        requests[0]();assert continued==[True]


def test_removal_to_empty_has_no_stale_selection_callback(qt_test_scope,tmp_path,monkeypatch):
    import sys
    errors=[];monkeypatch.setattr(sys,'excepthook',lambda kind,value,tb:errors.append((kind.__name__,str(value))))
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d
        for i in range(2):
            d.add_import_choice(dict(kind='acquisition',role='checkpoint',family='synthetic',
                plan=dict(destination=str(tmp_path/f'synthetic-{i}.safetensors'),sha256='0'*64,size=1)))
        for remaining in [1,0]:
            QTest.mouseClick(d.remove_choice,Qt.LeftButton);qt_test_scope.settle(2)
            assert len(d._choices)==remaining and d.choices.topLevelItemCount()==remaining and not errors
        assert d.choices.currentItem() is None
        capture(d,'dark-main-removal','01_empty_after_removal')


def test_stale_saved_file_proof_does_not_settle_current_reading(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch,'saved') as o:
        d=o.d;reading=Reading(d);before=state(d);status=d.status.text();attempts=[];original_close=reading.close
        monkeypatch.setattr(reading,'close',lambda:attempts.append(True) or False)
        d._saved_files_proven('synthetic-stale-approval',d._displayed_revision,o.step)
        assert state(d)==before and d.status.text()==status and not attempts and reading.isVisible()
        monkeypatch.setattr(reading,'close',original_close)


def test_late_memory_approval_waits_for_explicit_resume(qt_test_scope,tmp_path,monkeypatch):
    entered,release=Event(),Event()
    try:
        with actor(qt_test_scope,tmp_path,monkeypatch,'review') as o:
            d=o.d
            def work(job):entered.set();assert release.wait(6);return ('synthetic-approval',False)
            d._run('Synthetic approval acknowledgement hold',work,d._approved);wait_for(entered.is_set)
            capture(d,'dark-import-approval','01_waiting_memory_ack');reading=Reading(d);release.set();wait_for(lambda:d._task is None)
            assert d._approval_id=='synthetic-approval' and d._approved_plan is o.plan and 'Finish reading' in d.status.text()
            assert d.resume.isEnabled();capture(d,'dark-import-approval','02_acknowledged_execution_held')
            reading.refuse=False;reading.close();QTest.qWait(20);assert d._task is None
            memory_dispatch(o,monkeypatch);QTest.mouseClick(d.resume,Qt.LeftButton);assert len(o.scheduled)==1
            capture(d,'dark-import-approval','03_explicit_resume_dispatch')
    finally:release.set()


def test_guide_and_standard_boundary_match():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    from tests.test_learning_bundled_topics import _assert_source_boundary,_defines_source_symbol
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(t for t in d['topics'] if t['topic_id']=='learning:model-import-review')
    assert t['body']==SECTION_HELP['model-import-review'] and LEARNING_CONTEXT_TOPICS['model-import-review']==t['topic_id'];_assert_source_boundary(t)
    for ref in t['source'].split('; '):
        path,symbol=ref.split('::');assert _defines_source_symbol(Path(path).read_text(),symbol)
    for text in ['Cancel Safely','Resume Saved Import','no whole-import rollback','never replayed']:assert text in t['body']


@pytest.mark.parametrize('theme',['dark','light'])
def test_full_reading_returns_exact_main_review(qt_test_scope,tmp_path,monkeypatch,library,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,'review',theme) as o:
        d=o.d;before=state(d);group=theme+'-main-review';capture(d,group,'01_review')
        d.activateWindow();d.steps.setFocus();wait_for(d.steps.hasFocus);QTest.keyClick(d.steps,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
        guide=d.help_button._help_dialog;scroll(guide.guide,guide,group,'02_help');guide.close();guide,lib=open_library(d,library)
        assert lib._context=='model-import-review';reader=lib._reader;scroll(reader.guide,reader,group,'03_reader')
        QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'no whole-import rollback');QTest.keyClick(reader.find_text,Qt.Key_Return);assert reader.guide.textCursor().hasSelection();reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic independent main import note');QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
        wait_for(lambda:lib._task is None and not lib._note_dirty());assert library[0].note('learning:model-import-review')=='Synthetic independent main import note';capture(lib,group,'04_note')
        lib.close();guide.close();assert state(d)==before;capture(d,group,'05_exact_return')


@pytest.mark.parametrize('mode',['initial','saved'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_main_modes_help_preserves_context(qt_test_scope,tmp_path,monkeypatch,mode,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,mode,theme) as o:
        d=o.d;before=state(d);group=theme+'-main-'+mode;capture(d,group,'01_context')
        QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog;assert guide.windowTitle()==d.windowTitle()+' Help';guide.close();assert state(d)==before
        capture(d,group,'02_exact_return')
