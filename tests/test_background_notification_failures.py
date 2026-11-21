"""Diagnostic notification must not become operation or ownership authority."""
from threading import Event
import time

import pytest
from core.background_jobs import BackgroundJobManager, JobProgress


def wait_for(predicate):
    deadline=time.monotonic()+2
    while not predicate() and time.monotonic()<deadline:Event().wait(.005)
    assert predicate()


@pytest.mark.parametrize('phase',['before_work','progress','after_result','every_change'])
def test_notification_fault_preserves_exact_result_and_completion_then_queue_progress(phase):
    effects=[];results=[];progress=[];ran=Event();release=Event()
    def changed(job):
        fail=(phase=='every_change' or phase=='before_work' and job.state=='running' and job.current==0
            or phase=='progress' and job.current==1 or phase=='after_result' and job.state=='complete')
        if fail:raise ValueError('synthetic notification unavailable')
    manager=BackgroundJobManager(changed,limits={'cpu':1})
    original=object()
    def work(job):
        ran.set();assert release.wait(2)
        effects.append(job.id);job.update(1,2,'Synthetic measured work')
        return original
    try:
        job,token=manager.submit_observed('Original memory work',work,
            lambda job:results.append((job.id,job.state,job.result,job.error)),
            progress_listener=lambda job:progress.append((job.current,job.total)),key='original')
        assert ran.wait(1)
        next_ran=Event();next_job=manager.submit('Queued next intent',lambda job:next_ran.set())
        assert not next_ran.is_set()
        release.set();wait_for(lambda:len(results)==1);assert next_ran.wait(1)
        assert effects==[job.id] and results==[(job.id,'complete',original,'')] and progress==[(1,2)]
        assert job.notification_error=='synthetic notification unavailable' and job.notification_failures>=1
        assert 'synthetic notification unavailable' not in repr(job)
        wait_for(lambda:job.id not in manager._threads and next_job.id not in manager._threads)
        assert job.result is None and not manager.active() and 'original' not in manager._key_jobs
    finally:release.set();assert manager.shutdown(wait=True,timeout=2)


@pytest.mark.parametrize('outcome',['failed','cancelled'])
def test_notification_error_never_replaces_the_worker_failure_or_cancellation(outcome):
    def changed(job):raise RuntimeError('diagnostic-only failure')
    manager=BackgroundJobManager(changed);seen=[]
    def work(job):
        if outcome=='failed':raise ValueError('original worker failure')
        raise InterruptedError()
    try:
        job,_=manager.submit_observed('Original outcome',work,
            lambda job:seen.append((job.state,job.error,job.result)))
        wait_for(lambda:bool(seen))
        assert seen==[(outcome,'original worker failure' if outcome=='failed' else '',None)]
        assert job.notification_error=='diagnostic-only failure' and job.notification_failures==2
        wait_for(lambda:job.id not in manager._threads)
    finally:assert manager.shutdown(wait=True,timeout=2)


@pytest.mark.parametrize('action',['cancel','unobserve','shutdown'])
def test_queued_cancellation_notifications_and_shutdown_survive_diagnostic_failure(action):
    manager=BackgroundJobManager(lambda job:(_ for _ in ()).throw(RuntimeError('notification fault')),
        limits={'cpu':1})
    started,release=Event(),Event();seen=[];forbidden=[]
    def first(job):started.set();assert release.wait(2)
    try:
        original,_=manager.submit_observed('Original waiting memory job',first,lambda job:seen.append(('first',job.state)))
        assert started.wait(1)
        queued,token=manager.submit_observed('Cancelled before work',lambda job:forbidden.append(True),
            lambda job:seen.append(('queued',job.state)))
        if action=='cancel':manager.cancel(queued.id)
        elif action=='unobserve':assert manager.unobserve(queued.id,token,cancel_if_orphaned=True)
        else:assert manager.shutdown(wait=False) is False
        assert queued.state=='cancelled' and queued.id not in manager._listeners
        assert ('queued','cancelled') in seen if action!='unobserve' else ('queued','cancelled') not in seen
        assert queued.notification_failures and queued.notification_error=='notification fault'
        release.set();wait_for(lambda:original.id not in manager._threads)
        assert not forbidden and seen.count(('first','cancelled' if action=='shutdown' else 'complete'))==1
        if action!='shutdown':
            next_job=manager.submit('New explicit work',lambda job:None)
            wait_for(lambda:next_job.state=='complete')
    finally:release.set();assert manager.shutdown(wait=True,timeout=2)


def test_external_reservation_update_pause_resume_and_release_keep_original_observer():
    manager=BackgroundJobManager(lambda job:(_ for _ in ()).throw(ValueError('status unavailable')))
    seen=[];progress=[]
    try:
        job,acquired=manager.try_acquire('Synthetic external reservation')
        assert acquired and job.state=='running'
        manager.observe(job.id,lambda job:seen.append((job.id,job.state,job.error)))
        manager.update(job.id,2,4,'Memory progress');manager.pause(job.id);manager.resume(job.id)
        assert job.state=='running' and not job.error and job.current==2
        manager.release(job.id)
        assert seen==[(job.id,'complete','')] and not manager.active()
        assert job.notification_failures==5 and job.notification_error=='status unavailable'
    finally:
        for job in manager.active():manager.release(job.id,state='cancelled')
        assert manager.shutdown(wait=True,timeout=2)


def test_raising_and_reentrant_observers_cannot_hide_original_effect_or_thread_exit():
    manager=None;followup=Event();gate=Event();started=Event();observed=[]
    def changed(job):
        if job.name=='Original' and job.state=='complete':
            manager.submit('Followup from notification',lambda job:followup.set())
            raise RuntimeError('original diagnostic failed after reentrant submit')
    manager=BackgroundJobManager(changed,limits={'cpu':1})
    result=object()
    def work(job):started.set();assert gate.wait(2);return result
    try:
        job,_=manager.submit_observed('Original',work,
            lambda job:(_ for _ in ()).throw(ValueError('one completion observer failed')))
        assert started.wait(1)
        manager.observe(job.id,lambda job:observed.append(job.result))
        gate.set();assert followup.wait(1);wait_for(lambda:observed==[result])
        wait_for(lambda:job.id not in manager._threads)
        assert not job.error and job.notification_failures==1 and manager.get(job.id) is job
    finally:gate.set();assert manager.shutdown(wait=True,timeout=2)


def test_callback_failure_is_not_physical_thread_drain():
    manager=BackgroundJobManager(lambda job:(_ for _ in ()).throw(RuntimeError('callback failed')))
    scope=manager.create_execution_scope();observer_entered,release=Event(),Event()
    def observed(job):observer_entered.set();assert release.wait(2)
    try:
        job,_=manager.submit_observed('Original owned memory scope',lambda job:None,observed,execution_scope=scope)
        assert observer_entered.wait(1) and job.state=='complete'
        assert not scope.physically_drained() and job.id in manager._threads
        release.set();wait_for(scope.physically_drained)
        assert job.notification_failures==2 and not job.error
    finally:release.set();assert manager.shutdown(wait=True,timeout=2)


def test_faulty_exception_formatting_cannot_escape_diagnostic_boundary():
    class UnformattableNotification(Exception):
        def __str__(self):raise ValueError('synthetic formatter failure')
    manager=BackgroundJobManager(lambda job:(_ for _ in ()).throw(UnformattableNotification()))
    seen=[]
    try:
        job,_=manager.submit_observed('Exact outcome',lambda job:'completed',lambda job:seen.append(job.result))
        wait_for(lambda:bool(seen));assert seen==['completed']
        assert job.notification_error=='UnformattableNotification' and job.notification_failures==2
        assert not job.error
    finally:assert manager.shutdown(wait=True,timeout=2)


def test_diagnostic_fields_do_not_change_job_identity_or_worker_error():
    from copy import copy
    first=JobProgress('same','Original');second=copy(first)
    second.notification_error='synthetic diagnostic';second.notification_failures=2
    assert first==second and not second.error and second.state=='queued'
    assert 'synthetic diagnostic' not in repr(second)


def test_selector_keeps_original_verified_choice_when_status_callback_raises(monkeypatch,qt_test_scope,tmp_path):
    from qt_app import model_selector_dialog as selector
    from qt_app.workers import CoordinatedCallTask
    from test_learning_model_selector_guards_ui import actor
    from test_learning_focused_help_ui import wait_for as qt_wait
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog
    manager=BackgroundJobManager(lambda job:(_ for _ in ()).throw(RuntimeError('synthetic status receiver failed')))
    try:
        with actor(qt_test_scope,tmp_path,monkeypatch) as o:
            o.d.jobs=manager;monkeypatch.setattr(selector,'CoordinatedCallTask',CoordinatedCallTask)
            QTest.mouseClick(o.d.use_button,Qt.LeftButton)
            qt_wait(lambda:o.d.result()==QDialog.Accepted)
            assert o.state.records==1 and o.d.selected_resource_id==o.rows[0].resource_id
            job=next(iter(manager.jobs.values()))
            assert job.state=='complete' and not job.error and job.notification_failures==2
            assert o.d._selector_operation_outcomes[-1]['acknowledged']
    finally:assert manager.shutdown(wait=True,timeout=2)


def test_constructor_failure_still_notifies_when_diagnostic_receiver_raises(monkeypatch):
    from core import background_jobs as owner
    manager=BackgroundJobManager(lambda job:(_ for _ in ()).throw(ValueError('diagnostic receiver failed')))
    seen=[];effects=[]
    def no_thread(*args,**kwargs):raise RuntimeError('synthetic constructor refusal')
    monkeypatch.setattr(owner.threading,'Thread',no_thread)
    try:
        job,_=manager.submit_observed('No worker ran',lambda job:effects.append(True),
            lambda job:seen.append((job.id,job.state,job.error,job.result)))
        assert seen==[(job.id,'failed','Background thread creation failed: synthetic constructor refusal',None)]
        assert job.notification_error=='diagnostic receiver failed' and job.notification_failures==1
        assert not effects and not manager.active() and job.id not in manager._listeners
    finally:assert manager.shutdown(wait=True,timeout=2)
