"""Known-task completion guard only;no queue,decision,history or image IO."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog
from shiboken6 import delete,isValid
from qt_app import guided_review_dialog as owner
from test_learning_setup_export_review_ui import Reading


@contextmanager
def actor(scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    calls=[]
    def forbidden(*a,**kw):pytest.fail('No actual scan,decision,history,source or image operation')
    class Service:
        def __getattr__(self,name):return forbidden
    service=Service()
    monkeypatch.setattr(owner,'GuidedReviewService',lambda *a,**kw:service)
    monkeypatch.setattr(owner,'OperationJournal',lambda path:object())
    state=SimpleNamespace(knowledge=object(),selected_image=None,dataset=SimpleNamespace(images=[],index=None),
        begin_long_operation=forbidden,update_long_operation=forbidden,finish_long_operation=forbidden,
        request_long_operation_cancel=lambda *a:calls.append(('cancel',a)),events=SimpleNamespace(publish=forbidden))
    d=owner.GuidedTagReviewDialog(state,object(),object(),history_operation_factory=forbidden,history_opener=forbidden)
    results=[];d.finished.connect(results.append);scope.show(d,size=(1000,680))
    try:yield SimpleNamespace(d=d,state=state,service=service,results=results,calls=calls)
    finally:
        if isValid(d):
            for child in d.findChildren(QDialog):
                if hasattr(child,'refuse'):child.refuse=False;child.close()
            d._guided_poll.stop();d._guided_active=None
            d._scan_task=None;d._choice_timer.stop();d.reject();scope.settle(2)


def result(d,route):
    if route.startswith('done-'):d.done({'done-accept':QDialog.Accepted,'done-reject':QDialog.Rejected,'done-other':42}[route])
    elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()


@pytest.mark.parametrize('route',['accept','reject','close','escape','request_close','done-accept','done-reject','done-other'])
def test_every_result_keeps_known_task_owned(qt_test_scope,monkeypatch,route):
    with actor(qt_test_scope,monkeypatch) as o:
        cancels=[];task=SimpleNamespace(cancel=lambda:cancels.append(True));o.d._scan_task=task
        o.d._history_target=(('synthetic-image',),'synthetic-operation');before=o.d._history_target
        result(o.d,route)
        assert o.d._scan_task is task and o.d.isVisible() and not o.results
        assert o.d._history_target==before
        assert bool(cancels)==(route in ['reject','close','escape','request_close'])
        # Supplied owner release is component evidence,not actual task drain.
        o.d._scan_task=None;result(o.d,route);assert len(o.results)==1
        o.d.accept();o.d.reject();assert len(o.results)==1


@pytest.mark.parametrize('route',['accept','reject','close','escape','request_close','done-accept','done-reject','done-other'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_idle_results_preserve_original_reading(qt_test_scope,monkeypatch,route,marker):
    with actor(qt_test_scope,monkeypatch) as o:
        r=Reading(o.d,marker);result(o.d,route)
        assert o.d.isVisible() and not o.results
        r.refuse=False;r.close();result(o.d,route);assert len(o.results)==1


@pytest.mark.parametrize('change',['task','state','service','history','destroy','reentrant'])
def test_completion_rechecks_owner_after_reading(qt_test_scope,monkeypatch,change):
    from qt_app import learning_help_search as helper
    with actor(qt_test_scope,monkeypatch) as o:
        calls=[]
        def settle(_):
            calls.append(True)
            if change=='task':o.d._scan_task=SimpleNamespace(cancel=lambda:None)
            elif change=='state':o.d.state=object()
            elif change=='service':o.d.service=object()
            elif change=='history':o.d._history_target=(('changed-image',),'changed-operation')
            elif change=='destroy':delete(o.d)
            else:o.d.accept()
            return True
        with monkeypatch.context() as m:
            m.setattr(helper,'close_learning_libraries',settle);o.d.accept()
            assert len(calls)==1 and bool(o.results)==(change=='reentrant')
        if isValid(o.d):o.d.state=o.state;o.d.service=o.service;o.d._scan_task=None


def test_result_listener_can_destroy_owner_without_second_completion(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        o.d.finished.connect(lambda _:delete(o.d));o.d.accept()
        assert not isValid(o.d) and o.results==[QDialog.Accepted]


def task_actor(o,*,kind='decision'):
    """All leases, queues, decisions and notifications are memory stand-ins."""
    calls=[];queued=[]
    from threading import RLock
    jobs={};o.state._operation_lock=RLock();o.state._operation_gate={}
    o.state.jobs=SimpleNamespace(get=jobs.get)
    def begin(*a,**kw):
        calls.append(('begin',a));lease_id='memory-lease-'+str(len(calls))
        jobs[lease_id]=SimpleNamespace(key='visible:'+kw['dedupe_key'])
        o.state._operation_gate['guided_review']=lease_id
        return True,''
    def finish(*a):
        calls.append(('finish',a));o.state._operation_gate.pop('guided_review')
    o.state.begin_long_operation=begin
    o.state.finish_long_operation=finish
    o.state.update_long_operation=lambda *a:calls.append(('progress',a))
    o.state.request_long_operation_cancel=lambda *a:calls.append(('cancel',a))
    o.state.events.publish=lambda *a,**kw:calls.append(('event',a))
    o.d.pool=SimpleNamespace(start=lambda task:queued.append(task))
    entry=SimpleNamespace(image=Path('memory-image'),topic_id='character')
    raw=SimpleNamespace(image=entry.image,history_operation_id='memory-operation',operation_id='',
        status='complete',error='',txt_verified=True)
    if kind=='queue':
        raw=SimpleNamespace(entries=(),scanned=1,cancelled=False,already_complete=1,deferred=0,errors=0)
    else:o.d._history_target=((entry.image,),raw.history_operation_id)
    return SimpleNamespace(calls=calls,queued=queued,entry=entry,raw=raw)


@pytest.mark.parametrize('kind',['queue','decision'])
@pytest.mark.parametrize('stopping',[False,True])
def test_return_and_lease_wait_for_finished_marker(qt_test_scope,monkeypatch,kind,stopping):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o,kind=kind);delivered=[]
        monkeypatch.setattr(o.d,'_scan_complete',lambda raw:delivered.append(raw))
        monkeypatch.setattr(o.d,'_apply_complete',lambda raw,entry:delivered.append(raw))
        task=owner._GuidedReviewTask(lambda progress,cancelled:a.raw)
        original_emit=task._emit
        def terminal(signal,*args):
            assert task.receipt['returned'] and task.receipt['result'] is a.raw
            original_emit(signal,*args)
            assert not task.is_finished() and o.d._scan_task is task
            assert not any(c[0]=='finish' for c in a.calls)
            if stopping:o.d.request_close()
            else:o.d.accept()
            assert not o.results
        monkeypatch.setattr(task,'_emit',terminal)
        o.d._start_guided_task(task,kind,'Memory work',entry=a.entry if kind=='decision' else None)
        assert a.queued==[task] and not delivered
        task.run();assert task.is_finished() and not delivered
        o.d._poll_guided_task();o.d._poll_guided_task()
        assert delivered==[a.raw] and sum(c[0]=='finish' for c in a.calls)==1
        assert o.d._scan_task is None
        assert task.receipt['result'] is a.raw
        assert bool(o.results)==stopping


@pytest.mark.parametrize('phase',['before','after'])
def test_ambiguous_start_never_retries_or_loses_return(qt_test_scope,monkeypatch,phase):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);presented=[]
        monkeypatch.setattr(o.d,'_apply_complete',lambda raw,entry:presented.append(raw))
        task=owner._GuidedReviewTask(lambda progress,cancelled:a.raw)
        def start(t):
            a.queued.append(t)
            if phase=='after':t.run()
            raise RuntimeError('ambiguous start')
        o.d.pool.start=start
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        attempt=o.d._guided_attempts[-1]
        assert len(a.queued)==1 and 'submission_error' in attempt
        if phase=='before':
            o.d.accept();assert not o.results and o.d._scan_task is task
            assert not any(c[0]=='finish' for c in a.calls)
            task.run();o.d._poll_guided_task()
        assert presented==[a.raw] and attempt['released']
        assert attempt['task'].receipt['result'] is a.raw and len(a.queued)==1


@pytest.mark.parametrize('admission',['refused','throws','malformed'])
def test_unconfirmed_admission_never_dispatches_or_releases(qt_test_scope,monkeypatch,admission):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o)
        monkeypatch.setattr(owner,'show_operation_in_progress',lambda *a:None)
        def begin(*args,**kw):
            if admission=='throws':raise RuntimeError('ambiguous acquisition')
            return (False,'Other work') if admission=='refused' else object()
        o.state.begin_long_operation=begin
        task=owner._GuidedReviewTask(lambda p,c:a.raw)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        assert not a.queued and not any(c[0]=='finish' for c in a.calls)
        if admission=='refused':assert o.d._scan_task is None
        else:
            o.d.accept();assert not o.results and o.d._scan_task is task
            # A spurious terminal cannot settle an unconfirmed acquisition.
            task.run();o.d._poll_guided_task();assert not any(c[0]=='finish' for c in a.calls)


@pytest.mark.parametrize('change',['state','service','history'])
def test_original_lease_and_raw_return_survive_context_change(qt_test_scope,monkeypatch,change):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);presented=[]
        monkeypatch.setattr(o.d,'_apply_complete',lambda *args:presented.append(args))
        task=owner._GuidedReviewTask(lambda p,c:a.raw)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        if change=='state':o.d.state=SimpleNamespace(finish_long_operation=lambda *a:pytest.fail('wrong lease'))
        elif change=='service':o.d.service=object()
        else:o.d._history_target=(('other-image',),'other-operation')
        task.run();o.d._poll_guided_task();o.d.accept()
        assert sum(c[0]=='finish' for c in a.calls)==1 and not presented and not o.results
        assert o.d._scan_task is task and task.receipt['result'] is a.raw
        o.d.state=o.state;o.d.service=o.service


def test_release_exception_retains_facts_and_never_releases_twice(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);releases=[]
        def finish(*args):releases.append(True);raise RuntimeError('release notification failed')
        o.state.finish_long_operation=finish
        task=owner._GuidedReviewTask(lambda p,c:a.raw)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        task.run();o.d._poll_guided_task();o.d._poll_guided_task();o.d.request_close()
        assert releases==[True] and o.d._last_result is a.raw and o.d._scan_task is task
        assert not o.results and not any(c[0]=='cancel' for c in a.calls)


@pytest.mark.parametrize('failure',['presentation','wrong-image','wrong-operation'])
def test_saved_return_survives_presentation_failure_without_replay(qt_test_scope,monkeypatch,failure):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);presented=[]
        def present(*args):presented.append(args);raise RuntimeError('display failed')
        monkeypatch.setattr(o.d,'_apply_complete',present)
        if failure=='wrong-image':a.raw.image=Path('other-memory-image')
        elif failure=='wrong-operation':a.raw.history_operation_id='other-operation'
        task=owner._GuidedReviewTask(lambda p,c:a.raw)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        task.run();o.d._poll_guided_task();o.d._poll_guided_task()
        assert o.d._last_result is a.raw and a.entry.image in o.d._held_images
        assert sum(c[0]=='finish' for c in a.calls)==1 and o.d._scan_task is None
        assert len(presented)==(failure=='presentation')
        assert 'retained' in o.d.status.text()


def test_stale_terminal_cannot_settle_replacement(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);presented=[]
        monkeypatch.setattr(o.d,'_apply_complete',lambda *args:presented.append(args))
        first=owner._GuidedReviewTask(lambda p,c:a.raw)
        o.d._start_guided_task(first,'decision','Memory work',entry=a.entry)
        first.run();o.d._poll_guided_task();old=o.d._guided_attempts[-1]
        second=owner._GuidedReviewTask(lambda p,c:a.raw)
        o.d._start_guided_task(second,'decision','Memory work',entry=a.entry)
        second.run();o.d._poll_guided_task(old)
        assert o.d._scan_task is second and sum(c[0]=='finish' for c in a.calls)==1
        first.signals.complete.emit(a.raw)
        assert o.d._scan_task is second and sum(c[0]=='finish' for c in a.calls)==1
        o.d._poll_guided_task();assert sum(c[0]=='finish' for c in a.calls)==2


def test_worker_cancellation_keeps_partial_return_and_progress():
    received=[];progress=[];task=None
    raw=object()
    def work(report,cancelled):
        report(1,2,'Memory item');task.cancel();assert cancelled();return raw
    task=owner._GuidedReviewTask(work)
    task.signals.complete.connect(received.append)
    task.progress.progress.connect(lambda *args:progress.append(args))
    task.run()
    assert task.is_finished() and task.receipt['result'] is raw and received==[raw]
    assert progress==[(1,2,'Memory item')]


def test_raw_receipt_outlives_forced_qt_owner_deletion(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);task=owner._GuidedReviewTask(lambda p,c:a.raw)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        attempt=o.d._guided_active;delete(o.d);task.run()
        assert task.is_finished() and attempt['task'].receipt['result'] is a.raw
        assert not any(c[0]=='finish' for c in a.calls)


def test_visible_build_queue_uses_memory_service_and_finishes(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o,kind='queue');o.state.dataset.images=[Path('memory-image')]
        o.service.build_queue=lambda *args,**kw:a.raw
        QTest.mouseClick(o.d.build_queue,Qt.LeftButton)
        assert len(a.queued)==1 and not o.d.build_queue.isEnabled()
        a.queued[0].run();o.d._poll_guided_task()
        assert o.d.build_queue.isEnabled() and o.d._queue_built
        assert 'already complete' in o.d.status.text()


def test_real_memory_thread_terminal_precedes_execution_finish(qt_test_scope,monkeypatch):
    from threading import Event,Thread
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);emitted=Event();release=Event();presented=[]
        monkeypatch.setattr(o.d,'_apply_complete',lambda raw,entry:presented.append(raw))
        task=owner._GuidedReviewTask(lambda p,c:a.raw);original=task._emit
        def terminal(signal,*args):
            original(signal,*args);emitted.set()
            assert release.wait(3),'memory worker release timed out'
        monkeypatch.setattr(task,'_emit',terminal)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        thread=Thread(target=task.run)
        try:
            thread.start();assert emitted.wait(3)
            qt_test_scope.settle();o.d.request_close();o.d._poll_guided_task()
            assert thread.is_alive() and not task.is_finished()
            assert not presented and not o.results and not any(c[0]=='finish' for c in a.calls)
        finally:release.set();thread.join(3)
        assert not thread.is_alive() and task.is_finished()
        o.d._poll_guided_task();assert presented==[a.raw] and len(o.results)==1


@pytest.mark.parametrize('phase',['prepare','admit'])
def test_context_change_before_dispatch_cannot_launch_memory_work(qt_test_scope,monkeypatch,phase):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);task=owner._GuidedReviewTask(lambda p,c:pytest.fail('must not dispatch'))
        if phase=='prepare':
            original=o.d._set_scan_busy
            def busy(value):
                original(value)
                if value:o.d.service=object()
            monkeypatch.setattr(o.d,'_set_scan_busy',busy)
        else:
            original=o.state.begin_long_operation
            def begin(*args,**kw):
                value=original(*args,**kw);o.d.service=object();return value
            o.state.begin_long_operation=begin
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        assert not a.queued and not task.is_finished()
        assert sum(c[0]=='finish' for c in a.calls)==(phase=='admit')
        o.d.service=o.service


def test_preparation_error_never_acquires_lease(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);original=o.d._set_scan_busy
        def busy(value):
            if value:raise RuntimeError('preparation failed')
            original(value)
        monkeypatch.setattr(o.d,'_set_scan_busy',busy)
        o.d._start_guided_task(owner._GuidedReviewTask(lambda p,c:a.raw),'decision','Memory work',entry=a.entry)
        assert not a.queued and not a.calls and o.d._scan_task is None
        assert o.d.build_queue.isEnabled()


def test_worker_error_is_retained_after_finish(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);errors=[];error=RuntimeError('memory failure')
        monkeypatch.setattr(o.d,'_apply_failed',errors.append)
        def work(p,c):raise error
        task=owner._GuidedReviewTask(work)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        task.run();o.d._poll_guided_task()
        assert task.receipt['error'] is error and errors==['memory failure']
        assert a.entry.image in o.d._held_images
        assert o.d._scan_task is None and sum(c[0]=='finish' for c in a.calls)==1


@pytest.mark.parametrize('status',['complete','projection_failed','interrupted','cancelled','stale','held'])
def test_real_decision_presenter_keeps_exact_memory_return(qt_test_scope,monkeypatch,status):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);a.raw.status=status;a.raw.error='Memory result requires review.'
        task=owner._GuidedReviewTask(lambda p,c:a.raw)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        task.run();o.d._poll_guided_task()
        assert o.d._last_result is a.raw and o.d._last_entry is a.entry
        assert o.d._history_target==((a.entry.image,),'memory-operation')
        assert o.d._scan_task is None
        assert (a.entry.image in o.d._held_images)==(status in ['projection_failed','interrupted'])
        assert any(c[0]=='event' for c in a.calls)==(status=='complete')


@pytest.fixture
def guided_source_font(qt_test_scope):
    from PySide6.QtGui import QFont,QFontDatabase
    font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10))
    try:yield
    finally:assert QFontDatabase.removeApplicationFont(font)


@pytest.mark.parametrize('theme',['dark','light'])
def test_memory_task_visible_states(qt_test_scope,monkeypatch,guided_source_font,theme):
    from qt_app.theme import apply_theme
    from test_learning_focused_help_ui import capture
    apply_theme(qt_test_scope.app,theme)
    with actor(qt_test_scope,monkeypatch) as o:
        qt_test_scope.show(o.d,size=(1800,1000))
        def frame(name):
            qt_test_scope.settle();capture(o.d,'guided-task',theme+'_'+name)
        frame('idle')
        a=task_actor(o,kind='queue');o.state.dataset.images=[Path('memory-image')]
        o.service.build_queue=lambda *args,**kw:a.raw
        QTest.mouseClick(o.d.build_queue,Qt.LeftButton);frame('queue_busy')
        assert o.d.empty_panel.title()=='Building Queue'
        assert o.d.progress.format()=='Building queue…'
        a.queued[0].run();o.d._poll_guided_task();frame('queue_complete')
        a=task_actor(o);a.raw.status='projection_failed'
        a.raw.error='The saved image decision is retained. Training TXT is not verified; open this exact image in the editor before continuing.'
        task=owner._GuidedReviewTask(lambda p,c:a.raw)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        task.run();o.d._poll_guided_task();frame('partial_return')
        def failed(*args):raise RuntimeError('memory presentation failure')
        monkeypatch.setattr(o.d,'_apply_complete',failed)
        task=owner._GuidedReviewTask(lambda p,c:a.raw)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        task.run();o.d._poll_guided_task();frame('display_error')
        def uncertain(task):raise RuntimeError('ambiguous memory submission')
        o.d.pool.start=uncertain
        o.d._start_guided_task(owner._GuidedReviewTask(lambda p,c:a.raw),'decision','Memory work',entry=a.entry)
        frame('submission_hold')
        assert o.d.empty_panel.title()=='Review Work Needs Attention'
        assert 'no retry' in o.d.status.text()
        assert o.d._scan_task is not None and not o.results


def test_replaced_lease_is_never_updated_cancelled_or_released(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);task=owner._GuidedReviewTask(lambda p,c:a.raw)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        attempt=o.d._guided_active;o.state._operation_gate['guided_review']='foreign-memory-lease'
        o.d._guided_progress(attempt,1,2,'Memory item');o.d.cancel_scan()
        task.run();o.d._poll_guided_task();o.d._poll_guided_task()
        assert o.state._operation_gate['guided_review']=='foreign-memory-lease'
        assert not any(c[0] in ['progress','cancel','finish'] for c in a.calls)
        assert o.d._last_result is a.raw and o.d._scan_task is task and not o.results


def test_begin_return_cannot_adopt_another_attempts_lease(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);original=o.state.begin_long_operation
        def begin(*args,**kw):
            result=original(*args,**kw)
            job=o.state.jobs.get(o.state._operation_gate['guided_review']);job.key='visible:foreign-attempt'
            return result
        o.state.begin_long_operation=begin
        task=owner._GuidedReviewTask(lambda p,c:pytest.fail('foreign lease cannot dispatch'))
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        assert not a.queued and not any(c[0]=='finish' for c in a.calls)
        assert o.d._scan_task is task and 'admission_error' in o.d._guided_active


def test_stock_state_lease_methods_match_exact_memory_attempt(qt_test_scope,monkeypatch):
    from core.app_state import AppState
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);jobs={};released=[]
        def acquire(name,**kw):
            job=SimpleNamespace(id='stock-method-memory-lease',key=kw['key'],name=name,resource=kw['resource'])
            jobs[job.id]=job;return job,True
        o.state.jobs=SimpleNamespace(get=jobs.get,try_acquire=acquire,release=lambda key:released.append(jobs.pop(key)))
        o.state._ai_lease_owners=set();o.state._derived_yield_owners=set()
        o.state.begin_long_operation=lambda *a,**kw:AppState.begin_long_operation(o.state,*a,**kw)
        o.state.finish_long_operation=lambda *a:AppState.finish_long_operation(o.state,*a)
        presented=[];monkeypatch.setattr(o.d,'_apply_complete',lambda raw,entry:presented.append(raw))
        task=owner._GuidedReviewTask(lambda p,c:a.raw)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        assert o.d._guided_active['lease_id']=='stock-method-memory-lease'
        task.run();o.d._poll_guided_task()
        assert len(released)==1 and not jobs and not o.state._operation_gate and presented==[a.raw]


@pytest.mark.parametrize('phase',['progress','cleanup'])
def test_progress_or_cleanup_error_keeps_return_without_replay(qt_test_scope,monkeypatch,phase):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);presented=[]
        monkeypatch.setattr(o.d,'_apply_complete',lambda raw,entry:presented.append(raw))
        if phase=='progress':
            def update(*args):raise RuntimeError('memory progress failed')
            o.state.update_long_operation=update
        else:
            original=o.d._set_scan_busy
            def busy(value):
                if not value:raise RuntimeError('memory cleanup failed')
                original(value)
            monkeypatch.setattr(o.d,'_set_scan_busy',busy)
        def work(report,cancelled):
            report(1,1,'Memory item')
            return a.raw
        task=owner._GuidedReviewTask(work)
        o.d._start_guided_task(task,'decision','Memory work',entry=a.entry)
        attempt=o.d._guided_active;task.run();o.d._poll_guided_task();o.d._poll_guided_task()
        assert task.receipt['result'] is a.raw and presented==[a.raw]
        assert phase+'_error' in attempt and sum(c[0]=='finish' for c in a.calls)==1


def test_history_decision_entry_retains_exact_memory_operation_and_return(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch) as o:
        a=task_actor(o);a.raw.status='projection_failed';a.raw.error='Memory projection unverified.'
        operation=SimpleNamespace(operation_id='memory-operation');reserved=[];effects=[]
        monkeypatch.setattr(o.d,'current_entry',lambda:a.entry)
        o.d._history_operation_factory=lambda images:(reserved.append(images) or operation)
        def callback(entry,*,history_operation,should_cancel):
            effects.append((entry,history_operation,should_cancel()));return a.raw
        o.d._apply(callback);assert reserved==[(a.entry.image,)] and len(a.queued)==1
        task=a.queued[0];o.d.cancel_scan();task.run();o.d._poll_guided_task()
        assert effects==[(a.entry,operation,True)] and task.receipt['result'] is a.raw
        assert o.d._last_result is a.raw and a.entry.image in o.d._held_images
        o.d._apply(callback);assert len(effects)==1 and len(reserved)==1
