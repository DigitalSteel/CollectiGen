"""Synthetic original-thread admission; never run models, providers or native apps."""
from threading import Event, Thread as RealThread
from types import SimpleNamespace
import time

import pytest
from core import background_jobs as owner


def wait_for(predicate):
    deadline=time.monotonic()+2
    while not predicate() and time.monotonic()<deadline: Event().wait(.005)
    assert predicate()


def fail_constructor(*args,**kwargs):
    raise RuntimeError('synthetic thread construction failure')


@pytest.mark.parametrize('resource',['cpu','gpu'])
@pytest.mark.parametrize('exclusive',[False,True])
@pytest.mark.parametrize('failure_at',['event','thread'])
def test_constructor_failure_releases_once_without_worker_or_locked_observers(monkeypatch,resource,exclusive,failure_at):
    manager=owner.BackgroundJobManager(limits={resource:1});calls=[];seen=[];unlocked=[]
    def completed(job):
        done=Event()
        thread=RealThread(target=lambda:(manager.get(job.id),done.set()))
        thread.start();unlocked.append(done.wait(1));thread.join(1)
        seen.append((job.id,job.state,job.result))
    failed=[False]
    def fail_event_once(*args,**kwargs):
        if not failed[0]:failed[0]=True;return fail_constructor()
        return Event(*args,**kwargs)
    monkeypatch.setattr(owner.threading,'Event' if failure_at=='event' else 'Thread',
        fail_event_once if failure_at=='event' else fail_constructor)
    try:
        job,token=manager.submit_observed('Synthetic no launch',lambda job:calls.append(True),completed,
            resource=resource,exclusive=exclusive,key='same')
        assert seen==[(job.id,'failed',None)] and unlocked==[True] and not calls
        assert 'creation failed' in job.error and not job.admission_unconfirmed
        assert not manager.active() and job.id not in manager._threads and job.id not in manager._listeners
        assert 'same' not in manager._key_jobs and not manager._exclusive_id
        assert manager.scheduler_snapshot()['completed']==1
        monkeypatch.setattr(owner.threading,'Thread',RealThread)
        monkeypatch.setattr(owner.threading,'Event',Event)
        next_job=manager.submit('New reviewed intent',lambda job:'new',resource=resource,key='same')
        wait_for(lambda:next_job.state=='complete')
        assert next_job.id!=job.id
    finally: assert manager.shutdown(wait=True,timeout=2)


class DeferredStart:
    """Even negative public thread observations cannot prove future non-entry."""
    instances=[]
    def __init__(self,*,target,args,daemon):
        self.target,self.args,self.daemon=target,args,daemon;self.real=None
        type(self).instances.append(self)
    def start(self): raise RuntimeError('synthetic launch outcome unavailable')
    def is_alive(self):return self.real.is_alive() if self.real is not None else False
    def join(self,timeout=None):
        assert self.real is not None,'Unconfirmed start must not be joined as drained'
        self.real.join(timeout)
    def enter(self):
        self.real=RealThread(target=self.target,args=self.args,daemon=self.daemon);self.real.start()


@pytest.mark.parametrize('shutdown_mode',[None,False,True])
@pytest.mark.parametrize('recoverable',[False,True])
def test_unconfirmed_start_retains_identity_key_slot_scope_and_shutdown(monkeypatch,shutdown_mode,recoverable):
    manager=owner.BackgroundJobManager(limits={'cpu':1});scope=manager.create_execution_scope()
    DeferredStart.instances=[];calls=[];seen=[]
    monkeypatch.setattr(owner.threading,'Thread',DeferredStart)
    def work(job):
        calls.append(job.id)
        if job.cancel_requested: raise InterruptedError()
        return 'exact original result'
    try:
        job,token=manager.submit_observed('Unconfirmed synthetic start',work,
            lambda job:seen.append((job.id,job.state,job.result)),key='owned',execution_scope=scope,
            recover_on_shutdown=recoverable)
        assert token and job.admission_unconfirmed and job.state=='running' and not seen and not calls
        assert manager._threads[job.id] is DeferredStart.instances[0] and manager._key_jobs['owned']==job.id
        assert not scope.physically_drained() and not job._thread_start_entered.is_set()
        same=manager.submit('Same owned request',lambda job:pytest.fail('No duplicate'),key='owned')
        assert same is job and len(DeferredStart.instances)==1
        if shutdown_mode is not None:
            assert manager.shutdown(wait=shutdown_mode,timeout=.01) is False
            assert job.admission_unconfirmed and not scope.physically_drained()
        DeferredStart.instances[0].enter()
        wait_for(lambda:job.state in {'complete','cancelled'})
        DeferredStart.instances[0].join(2)
        assert calls==[job.id] and not job.admission_unconfirmed and scope.physically_drained()
        if shutdown_mode is None:
            assert seen==[(job.id,'complete','exact original result')]
        elif recoverable: assert seen==[]  # Existing recovery-owner observer policy.
        else: assert seen==[(job.id,'cancelled',None)]
    finally:
        if DeferredStart.instances and DeferredStart.instances[0].real is None:DeferredStart.instances[0].enter()
        assert manager.shutdown(wait=True,timeout=2)


def test_started_then_raised_retains_original_result_once(monkeypatch):
    manager=owner.BackgroundJobManager(limits={'cpu':1});entered,release=Event(),Event();seen=[]
    class StartedThenRaised(DeferredStart):
        def start(self):
            self.enter();assert entered.wait(1)
            raise RuntimeError('synthetic exception after original entry')
    def work(job):entered.set();assert release.wait(2);return 'retained result'
    monkeypatch.setattr(owner.threading,'Thread',StartedThenRaised)
    try:
        job,token=manager.submit_observed('Entered original',work,lambda job:seen.append((job.id,job.result)))
        assert job._thread_start_entered.is_set() and not job.admission_unconfirmed and not seen
        assert manager._threads[job.id] is not None
        release.set();wait_for(lambda:bool(seen))
        assert seen==[(job.id,'retained result')]
    finally:release.set();assert manager.shutdown(wait=True,timeout=2)


@pytest.mark.parametrize('trigger',['release','cancel','unobserve','worker_exit','foreground_timeout'])
def test_queued_constructor_failure_publishes_outside_lock_and_continues(monkeypatch,trigger):
    manager=owner.BackgroundJobManager(limits={'cpu':1,'gpu':1});gate=Event();entered=Event();finished=Event();seen=[];fail=[True]
    def factory(*args,**kwargs):
        if fail[0]:fail[0]=False;raise RuntimeError('synthetic queued constructor failure')
        return RealThread(*args,**kwargs)
    def observe(job):
        proof=Event();thread=RealThread(target=lambda:(manager.get(job.id),proof.set()));thread.start()
        seen.append((job.id,job.state,proof.wait(1)));thread.join(1)
        manager.submit('Reentrant observer',lambda job:None,resource='gpu')
    try:
        if trigger=='worker_exit':
            blocker=manager.submit('Original memory blocker',lambda job:(entered.set(),gate.wait(2)))
            assert entered.wait(1);resource='cpu';barrier=None
        else:
            blocker,_=manager.try_acquire('Original external memory reservation',resource='cpu')
            if trigger in {'cancel','unobserve'}:
                barrier,barrier_token=manager.submit_observed('Exclusive queue barrier',lambda job:None,lambda job:None,exclusive=True)
                resource='gpu'
            elif trigger=='foreground_timeout':
                assert manager.allow_foreground_yield(blocker.id)
                manager._reader_handoff=True;resource='gpu';barrier=None
            else:resource='cpu';barrier=None
        bad,_=manager.submit_observed('Queued bad',lambda job:pytest.fail('Constructor failure ran worker'),
            lambda job:(_ for _ in ()).throw(RuntimeError('synthetic raising observer')),resource=resource)
        manager.observe(bad.id,observe)
        good=manager.submit('Queued good',lambda job:finished.set(),resource=resource)
        monkeypatch.setattr(owner.threading,'Thread',factory)
        if trigger=='release':manager.release(blocker.id)
        elif trigger=='cancel':manager.cancel(barrier.id)
        elif trigger=='unobserve':assert manager.unobserve(barrier.id,barrier_token,cancel_if_orphaned=True)
        elif trigger=='worker_exit':gate.set()
        else:
            manager._reader_handoff=False
            manager.try_acquire_after_readers('Timed foreground',timeout=0)
        assert finished.wait(2);wait_for(lambda:bool(seen))
        assert seen==[(bad.id,'failed',True)] and bad.result is None
        assert bad.id not in manager._threads and bad.id not in manager._listeners
        wait_for(lambda:good.state=='complete')
    finally:
        gate.set();monkeypatch.setattr(owner.threading,'Thread',RealThread)
        for job in manager.active():
            if job.external:manager.release(job.id,state='cancelled')
        assert manager.shutdown(wait=True,timeout=2)


def test_qt_failure_signal_has_original_identity_before_synchronous_delivery(monkeypatch,qt_test_scope):
    from qt_app.workers import CoordinatedCallTask
    manager=owner.BackgroundJobManager();task=CoordinatedCallTask(manager,'No thread',lambda job:pytest.fail('No worker'))
    seen=[];task.signals.failed.connect(lambda error:seen.append((task.job_id,error)))
    monkeypatch.setattr(owner.threading,'Thread',fail_constructor)
    try:
        task.start()
        assert len(seen)==1 and seen[0][0]==task.job_id and task.job_id in manager.jobs
        assert manager.get(task.job_id).state=='failed' and not task._observer
        task.start();assert len(seen)==1
    finally:assert manager.shutdown(wait=True,timeout=2)


def test_qt_unconfirmed_start_retains_original_handle_and_observer(monkeypatch,qt_test_scope):
    from qt_app.workers import CoordinatedCallTask
    manager=owner.BackgroundJobManager();task=CoordinatedCallTask(manager,'Unconfirmed',lambda job:'original')
    seen=[];task.signals.complete.connect(seen.append);DeferredStart.instances=[]
    monkeypatch.setattr(owner.threading,'Thread',DeferredStart)
    try:
        with pytest.raises(RuntimeError,match='exact job'):task.start()
        assert task.job_id and task._observer and manager.get(task.job_id).admission_unconfirmed
        assert task._observer in manager._listeners[task.job_id] and not seen
        DeferredStart.instances[0].enter();wait_for(lambda:manager.get(task.job_id).state=='complete')
        qt_test_scope.settle(3);assert seen==['original']
    finally:
        if DeferredStart.instances[0].real is None:DeferredStart.instances[0].enter()
        assert manager.shutdown(wait=True,timeout=2)


def test_qt_existing_manager_without_new_observation_remains_compatible(qt_test_scope):
    from qt_app.workers import CoordinatedCallTask
    job=SimpleNamespace(id='original-compatible',state='running')
    manager=SimpleNamespace(submit_observed=lambda *a,**k:(job,'original-observer'))
    task=CoordinatedCallTask(manager,'Compatible metadata',lambda job:None)
    task.start();assert task.job_id==job.id and task._observer=='original-observer'


def test_selector_constructor_refusal_does_not_latch_busy_or_unknown_admission(monkeypatch,qt_test_scope,tmp_path):
    from qt_app.workers import CoordinatedCallTask
    from qt_app import model_selector_dialog as selector
    from test_learning_model_selector_guards_ui import actor
    from test_learning_focused_help_ui import wait_for as qt_wait
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog
    manager=owner.BackgroundJobManager()
    try:
        with actor(qt_test_scope,tmp_path,monkeypatch) as o:
            o.d.jobs=manager;monkeypatch.setattr(selector,'CoordinatedCallTask',CoordinatedCallTask)
            monkeypatch.setattr(owner.threading,'Thread',fail_constructor)
            QTest.mouseClick(o.d.use_button,Qt.LeftButton)
            assert o.d._task is None and not o.d._selector_admission_unconfirmed
            assert 'thread creation failed' in o.d.status.text() and o.state.records==0
            assert o.d.use_button.isEnabled() and not o.d.stop_work_button.isVisible()
            monkeypatch.setattr(owner.threading,'Thread',RealThread)
            QTest.mouseClick(o.d.use_button,Qt.LeftButton)
            qt_wait(lambda:o.d.result()==QDialog.Accepted)
            assert o.state.records==1 and o.d.selected_resource_id==o.rows[0].resource_id
    finally:assert manager.shutdown(wait=True,timeout=2)


def test_selector_uncertain_launch_keeps_exact_observer_until_original_completion(monkeypatch,qt_test_scope,tmp_path):
    from qt_app.workers import CoordinatedCallTask
    from qt_app import model_selector_dialog as selector
    from test_learning_model_selector_guards_ui import actor
    from test_learning_focused_help_ui import wait_for as qt_wait
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog
    manager=owner.BackgroundJobManager();DeferredStart.instances=[]
    try:
        with actor(qt_test_scope,tmp_path,monkeypatch) as o:
            o.d.jobs=manager;monkeypatch.setattr(selector,'CoordinatedCallTask',CoordinatedCallTask)
            monkeypatch.setattr(owner.threading,'Thread',DeferredStart)
            QTest.mouseClick(o.d.use_button,Qt.LeftButton);task=o.d._task
            assert task.job_id and task._observer and o.d._selector_admission_unconfirmed
            assert not o.d.cancel_button.isEnabled() and not o.d.stop_work_button.isEnabled()
            o.d._use();o.d.reject()
            assert o.d._task is task and o.state.records==0 and len(DeferredStart.instances)==1
            DeferredStart.instances[0].enter();qt_wait(lambda:o.d.result()==QDialog.Accepted)
            assert o.state.records==1 and o.d.selected_resource_id==o.rows[0].resource_id
    finally:
        if DeferredStart.instances and DeferredStart.instances[0].real is None:DeferredStart.instances[0].enter()
        assert manager.shutdown(wait=True,timeout=2)


@pytest.mark.parametrize('wait',[False,True])
def test_public_unconfirmed_shutdown_never_reports_drain_without_entry(monkeypatch,wait):
    manager=owner.BackgroundJobManager();DeferredStart.instances=[];seen=[]
    monkeypatch.setattr(owner.threading,'Thread',DeferredStart)
    try:
        job,_=manager.submit_observed('Public admission',lambda job:None,lambda job:seen.append(job.state))
        manager.release(job.id,state='failed',error='No false release of uncertain ownership')
        assert job.state=='running' and job.id in manager._active_ids and not seen
        assert job.admission_unconfirmed and manager.shutdown(wait=wait,timeout=.01) is False
        assert not seen and job.id in manager._threads
        DeferredStart.instances[0].enter();DeferredStart.instances[0].join(2)
        assert not job.admission_unconfirmed and seen==['cancelled']
    finally:
        if DeferredStart.instances[0].real is None:DeferredStart.instances[0].enter()
        assert manager.shutdown(wait=True,timeout=2)


def test_live_thread_before_original_entry_does_not_discharge_launch_uncertainty(monkeypatch):
    manager=owner.BackgroundJobManager();gate=Event();seen=[];effects=[];threads=[]
    class DelayedBootstrap:
        def __init__(self,*,target,args,daemon):
            self.real=RealThread(target=lambda:(gate.wait(2),target(*args)),daemon=daemon)
            threads.append(self)
        def start(self):self.real.start();raise RuntimeError('synthetic post-launch pre-entry failure')
        def is_alive(self):return self.real.is_alive()
        def join(self,timeout=None):self.real.join(timeout)
    def work(job):
        if not job.checkpoint():raise InterruptedError()
        effects.append(True)
    monkeypatch.setattr(owner.threading,'Thread',DelayedBootstrap)
    try:
        job,_=manager.submit_observed('Delayed original entry',work,lambda job:seen.append(job.state))
        assert threads[0].is_alive() and job.admission_unconfirmed
        assert manager.shutdown(wait=True,timeout=.01) is False and not seen and not effects
        gate.set();threads[0].join(2)
        assert not job.admission_unconfirmed and seen==['cancelled'] and not effects
    finally:gate.set();assert manager.shutdown(wait=True,timeout=2)
