"""Scoped history job custody with memory work only; no history service calls."""
from contextlib import contextmanager
from pathlib import Path
from threading import Event,get_ident
from types import SimpleNamespace
import pytest
from PySide6.QtTest import QTest
from shiboken6 import delete,isValid
from core.background_jobs import BackgroundJobManager
from qt_app.history_versions_dialog import _Delivery
from qt_app.history_versions_dialog import HistoryVersionsDialog
from test_learning_history_completion_ui import actor
from test_learning_focused_help_ui import wait_for
from test_learning_guided_review_completion_ui import guided_source_font

ORIGINAL_LOAD_PAGE=HistoryVersionsDialog.load_page


@contextmanager
def coordinated(scope,monkeypatch):
    with actor(scope,monkeypatch,'versions') as o:
        manager=BackgroundJobManager();o.d.jobs=manager
        try:yield o,manager
        finally:
            assert manager.shutdown(wait=True,timeout=3),'Owned memory coordinator did not shut down'
            if isValid(o.d):
                for a in o.d._history_attempts:
                    wait_for(a.scope.physically_drained)
                    a.timer.stop()
                o.d._task=None;o.d._history_attention=False


def memory_outcome():
    return [SimpleNamespace(image=Path('memory-history-image'),status='restored',message='Synthetic return only')]


def launch(o,operation,action='restore'):
    o.d._launch(action,operation)
    assert o.d._history_attempts
    return o.d._history_attempts[-1]


def test_terminal_signal_is_not_original_thread_drain(qt_test_scope,monkeypatch):
    emitted=Event();release=Event();raw=memory_outcome();finished=[]
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        original=manager._notify_listeners
        def notify(job,listeners):
            original(job,listeners);emitted.set();assert release.wait(3),'memory release timeout'
        monkeypatch.setattr(manager,'_notify_listeners',notify)
        o.d.restorationFinished.connect(finished.append)
        try:
            attempt=launch(o,lambda cancelled:raw)
            assert emitted.wait(3);qt_test_scope.settle()
            assert attempt.receipt['value'] is raw and not attempt.scope.physically_drained()
            assert o.d._task is attempt.task and not finished
            o.d._finish(attempt.task,_Delivery(o.d._serial,'restore',raw))
            o.d.accept();assert not o.results and o.d._task is attempt.task
        finally:release.set()
        wait_for(lambda:attempt.settled)
        assert attempt.scope.physically_drained() and finished==[raw] and o.d._task is None
        attempt._terminal('complete');attempt.poll();assert finished==[raw]


@pytest.mark.parametrize('phase',['before','after'])
def test_submission_error_never_loses_or_replays_original_work(qt_test_scope,monkeypatch,phase):
    entered=Event();release=Event();raw=memory_outcome();effects=[];finished=[]
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        original=manager.submit_observed
        def submit(*a,**kw):
            if phase=='after':original(*a,**kw)
            raise RuntimeError('ambiguous memory submit')
        monkeypatch.setattr(manager,'submit_observed',submit)
        def work(cancelled):
            effects.append(True);entered.set();assert release.wait(3);return raw
        o.d.restorationFinished.connect(finished.append)
        try:
            attempt=launch(o,work)
            assert 'admission_error' in attempt.receipt
            if phase=='after':
                assert entered.wait(3);o.d.accept();assert not o.results
                assert not attempt.scope.physically_drained() and o.d._task is attempt.task
            else:
                assert not effects and attempt.settled and not o.d._history_attention and o.d._task is None
        finally:release.set()
        if phase=='after':
            wait_for(lambda:attempt.settled)
            assert effects==[True] and finished==[raw] and attempt.receipt['value'] is raw
        attempt.start();assert len(effects)==(phase=='after')


@pytest.mark.parametrize('when',['during','after-return'])
def test_cancellation_keeps_returned_restore_facts(qt_test_scope,monkeypatch,when):
    entered=Event();release=Event();terminal=Event();raw=memory_outcome();finished=[]
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        original=manager._notify_listeners
        def notify(job,listeners):
            original(job,listeners)
            if when=='after-return':terminal.set();assert release.wait(3)
        monkeypatch.setattr(manager,'_notify_listeners',notify)
        def work(cancelled):
            entered.set()
            if when=='during':assert release.wait(3);assert cancelled()
            return raw
        o.d.restorationFinished.connect(finished.append)
        try:
            attempt=launch(o,work);assert (entered if when=='during' else terminal).wait(3)
            o.d.cancel_work();qt_test_scope.settle()
            assert o.d._task is attempt.task and not finished
        finally:release.set()
        wait_for(lambda:attempt.settled)
        assert attempt.receipt['value'] is raw and finished==[raw] and o.d._task is None


@pytest.mark.parametrize('change',['browser','manager','serial','selection','comparison'])
def test_stale_context_retains_raw_return_and_owner(qt_test_scope,monkeypatch,change):
    entered=Event();release=Event();raw=memory_outcome();finished=[]
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        original_browser=o.d.browser
        def work(cancelled):entered.set();assert release.wait(3);return raw
        o.d.restorationFinished.connect(finished.append)
        try:
            attempt=launch(o,work);assert entered.wait(3)
            if change=='browser':o.d.browser=object()
            elif change=='manager':o.d.jobs=SimpleNamespace(cancel=lambda *_:pytest.fail('Wrong coordinator'))
            elif change=='serial':o.d._serial+=1
            elif change=='selection':o.d._selected={'memory':object()}
            else:o.d._comparison=object()
        finally:release.set()
        wait_for(lambda:attempt.settled)
        assert attempt.receipt['value'] is raw and not finished
        assert o.d._history_attention and o.d._task is attempt.task
        o.d.accept();assert not o.results
        assert attempt.receipt['context'][0] is original_browser
        o.d.jobs=manager


def test_consumer_failure_retains_return_before_display_and_refuses_replay(qt_test_scope,monkeypatch):
    raw=object();effects=[]
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        attempt=launch(o,lambda cancelled:(effects.append(True) or raw))
        wait_for(lambda:attempt.settled)
        assert attempt.receipt['value'] is raw and 'presentation_error' in attempt.receipt
        assert o.d._last_history_return[2] is attempt.receipt and o.d._history_attention
        assert o.d._task is attempt.task and 'retained' in o.d.status.text()
        o.d._launch('restore',lambda cancelled:effects.append(False))
        attempt._terminal('complete');assert effects==[True]


def test_writer_exception_is_held_without_claiming_rollback(qt_test_scope,monkeypatch):
    error=RuntimeError('memory writer result unknown')
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        def work(cancelled):raise error
        attempt=launch(o,work);wait_for(lambda:attempt.settled)
        assert attempt.receipt['error'] is error and not attempt.receipt['returned']
        assert o.d._history_attention and o.d._task is attempt.task
        assert 'uncertain' in o.d.status.text()


def test_cancel_uses_original_job_identity_and_coordinator(qt_test_scope,monkeypatch):
    entered=Event();release=Event();raw=memory_outcome();cancelled=[]
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        original=manager.cancel
        monkeypatch.setattr(manager,'cancel',lambda key:(cancelled.append(key),original(key)))
        def work(stop):entered.set();assert release.wait(3);assert stop();return raw
        try:
            attempt=launch(o,work);assert entered.wait(3);job_id=attempt.receipt['job_id']
            attempt.task.job_id='foreign-memory-job'
            o.d.jobs=SimpleNamespace(cancel=lambda *_:pytest.fail('Wrong coordinator'))
            o.d.cancel_work();o.d.cancel_work();assert cancelled==[job_id]
        finally:release.set()
        wait_for(lambda:attempt.settled);assert attempt.receipt['value'] is raw
        o.d.jobs=manager


def test_original_return_survives_forced_qt_owner_deletion(qt_test_scope,monkeypatch):
    entered=Event();release=Event();raw=memory_outcome()
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        def work(stop):entered.set();assert release.wait(3);return raw
        try:
            attempt=launch(o,work);receipt=attempt.receipt;execution=attempt.scope
            assert entered.wait(3);delete(o.d)
        finally:release.set()
        wait_for(execution.physically_drained)
        assert receipt['returned'] and receipt['value'] is raw


def test_stale_terminal_cannot_consume_replacement(qt_test_scope,monkeypatch):
    raw=memory_outcome();finished=[];entered=Event();release=Event()
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        o.d.restorationFinished.connect(finished.append)
        first=launch(o,lambda c:raw);wait_for(lambda:first.settled)
        def work(stop):entered.set();assert release.wait(3);return raw
        try:
            second=launch(o,work);assert entered.wait(3)
            first._terminal('complete');o.d._finish(first.task,_Delivery(first.receipt['serial'],'restore',raw))
            assert o.d._task is second.task and finished==[raw]
        finally:release.set()
        wait_for(lambda:second.settled);assert finished==[raw,raw]


@pytest.mark.parametrize('action',['browse','compare','review choices','restore','update index'])
def test_public_entry_freezes_original_memory_browser_and_reviewed_inputs(qt_test_scope,monkeypatch,action):
    entered=Event();release=Event();raw=memory_outcome();calls=[]
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        manager.limits['io']=1
        def block(job):entered.set();assert release.wait(3)
        manager.submit('Memory queue blocker',block,resource='io');assert entered.wait(3)
        browser=o.d.browser;comparison=object();o.d._comparison=comparison
        o.d._choices={'memory':{'value':'before'}};o.d._choice_reviewed=True
        image=Path('memory-history-image');o.d._index_image=image
        o.d._selected={image:SimpleNamespace(image=image,version_id='memory-version',operation_id='memory-operation')}
        browser.page=lambda *a,**kw:(calls.append(('browse',a,kw)) or raw)
        browser.preview=lambda *a,**kw:(calls.append(('compare',a,kw)) or raw)
        browser.review_choices=lambda *a,**kw:(calls.append(('review choices',a,kw)) or raw)
        browser.apply=lambda *a,**kw:(calls.append(('restore',a,kw)) or raw)
        browser.update_index=lambda *a,**kw:(calls.append(('update index',a,kw)) or raw)
        try:
            if action=='browse':ORIGINAL_LOAD_PAGE(o.d,reset=True)
            elif action=='compare':o.d.compare()
            elif action=='review choices':o.d.review()
            elif action=='restore':o.d.apply()
            else:o.d.update_index()
            attempt=o.d._history_attempts[-1];assert not calls and attempt.receipt['job'] is None
            o.d.browser=object()
            if action in ['review choices','restore']:
                o.d._comparison=object();o.d._choices['memory']['value']='after'
        finally:release.set()
        wait_for(lambda:attempt.settled)
        assert len(calls)==1 and calls[0][0]==action and attempt.receipt['value'] is raw
        if action in ['review choices','restore']:
            assert calls[0][1][0] is comparison and calls[0][2]['choices']=={'memory':{'value':'before'}}
        assert o.d._history_attention and o.d._task is attempt.task


def test_queued_cancellation_proves_no_operation_started(qt_test_scope,monkeypatch):
    entered=Event();release=Event();effects=[]
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        manager.limits['io']=1
        def block(job):entered.set();assert release.wait(3)
        manager.submit('Memory queue blocker',block,resource='io');assert entered.wait(3)
        try:
            attempt=launch(o,lambda stopped:effects.append(True));o.d.cancel_work()
            wait_for(lambda:attempt.settled)
            assert not effects and attempt.receipt['job'] is None
            assert o.d._task is None and not o.d._history_attention
            assert 'before this history action started' in o.d.status.text()
        finally:release.set()


def test_scope_observation_error_holds_without_repeated_polling(qt_test_scope,monkeypatch):
    entered=Event();release=Event();calls=[]
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        def work(stop):entered.set();assert release.wait(3);return memory_outcome()
        try:
            attempt=launch(o,work);assert entered.wait(3)
            def unavailable():calls.append(True);raise RuntimeError('memory scope unavailable')
            with monkeypatch.context() as m:
                m.setattr(attempt.scope,'physically_drained',unavailable)
                attempt.poll();attempt.poll();assert calls==[True] and attempt.blocked
                assert o.d._task is attempt.task and not o.results
        finally:release.set()


def test_delivery_projection_failure_keeps_raw_return(qt_test_scope,monkeypatch):
    from qt_app import history_versions_dialog as module
    raw=memory_outcome()
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        def unavailable(*a,**kw):raise RuntimeError('memory delivery projection failed')
        monkeypatch.setattr(module,'_Delivery',unavailable)
        attempt=launch(o,lambda stop:raw);wait_for(lambda:attempt.settled)
        assert attempt.receipt['value'] is raw and 'presentation_error' in attempt.receipt
        assert o.d._history_attention and o.d._task is attempt.task


def test_source_result_consumption_stays_on_gui_thread(qt_test_scope,monkeypatch):
    workers=[];consumers=[];main=get_ident()
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        o.d.restorationFinished.connect(lambda _:consumers.append(get_ident()))
        def work(stop):workers.append(get_ident());return memory_outcome()
        attempt=launch(o,work);wait_for(lambda:attempt.settled)
        assert workers and workers[0]!=main and consumers==[main]


def test_definite_thread_construction_failure_keeps_exact_reason(qt_test_scope,monkeypatch):
    from core import background_jobs as module
    effects=[]
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        def unavailable(*a,**kw):raise RuntimeError('memory thread construction unavailable')
        with monkeypatch.context() as m:
            m.setattr(module.threading,'Thread',unavailable)
            attempt=launch(o,lambda stop:effects.append(True));wait_for(lambda:attempt.settled)
        assert not effects and attempt.receipt['job'] is None and not o.d._history_attention
        assert o.d._task is None and 'memory thread construction unavailable' in o.d.status.text()


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_memory_scope_wait_return_and_attention(qt_test_scope,monkeypatch,guided_source_font,theme):
    from qt_app.theme import apply_theme
    from test_learning_focused_help_ui import capture
    apply_theme(qt_test_scope.app,theme)
    emitted=Event();release=Event();raw=memory_outcome()
    with coordinated(qt_test_scope,monkeypatch) as (o,manager):
        qt_test_scope.show(o.d,size=(1800,1000));group=theme+'-history-task'
        capture(o.d,group,'01_original_empty')
        original=manager._notify_listeners
        def notify(job,listeners):
            original(job,listeners);emitted.set();assert release.wait(3)
        with monkeypatch.context() as m:
            m.setattr(manager,'_notify_listeners',notify)
            try:
                attempt=launch(o,lambda stop:raw);assert emitted.wait(3)
                qt_test_scope.settle();attempt.poll()
                assert o.d._task is attempt.task and not attempt.settled
                capture(o.d,group,'02_finishing_original_work')
            finally:release.set()
            wait_for(lambda:attempt.settled)
        capture(o.d,group,'03_memory_return_displayed')
        attempt=launch(o,lambda stop:object());wait_for(lambda:attempt.settled)
        assert o.d._history_attention and not o.d.cancel.isEnabled()
        capture(o.d,group,'04_retained_result_attention')
