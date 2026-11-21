"""Acknowledged preference outcomes with injected memory-only writers."""
from threading import Event
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry
from core.model_usage import ModelUsageService
from tests.test_model_storage_recommendations import synthetic_placement_snapshot
from tests.test_model_usage_ui import show,wait

def capture(widget,group,name):pass

@pytest.fixture
def jobs():
    manager=BackgroundJobManager()
    yield manager
    manager.shutdown()

def forbidden(*args,**kwargs):raise AssertionError('No actual preference,reset,model or space operation admitted')

@pytest.mark.parametrize('route',['button','window','parent','global_cancel'])
@pytest.mark.parametrize('outcome',['success','failure'])
def test_acknowledged_preference_outcome_survives_close(qt_test_scope,jobs,tmp_path,monkeypatch,route,outcome,theme='dark'):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    registry=ModelResourceRegistry(tmp_path/'explicit-registry.json');registry._save(synthetic_placement_snapshot(tmp_path),registry.snapshot()[1]);before=registry.path.read_bytes()
    service=ModelUsageService(registry);summary=service.summary;reads=[]
    def read():reads.append(True);return summary()
    monkeypatch.setattr(service,'summary',read);monkeypatch.setattr(service,'set_enabled',forbidden);monkeypatch.setattr(service,'reset',forbidden);monkeypatch.setattr(registry,'_save',forbidden)
    entered,release=Event(),Event();writes=[]
    def writer(changes,token):
        writes.append((changes,token));entered.set();assert release.wait(6)
        if outcome=='failure':raise OSError('Synthetic preference save failed after confirmation')
    dialog=show(qt_test_scope,jobs,registry,service=service,space_reader=forbidden,policy_writer=writer)
    dialog.rows.setCurrentItem(dialog.rows.topLevelItem(0))
    dialog.retention.setCurrentIndex(dialog.retention.findData('keep_fast'))
    QTest.mouseClick(dialog.review_retention,Qt.LeftButton)
    callbacks=[];group=theme+'-usage-'+route+'-'+outcome
    try:
        QTest.mouseClick(dialog.confirm,Qt.LeftButton);wait(qt_test_scope,entered.is_set)
        assert writes[0][0]['resource_policies'] and set(writes[0][0]['resource_policies'].values())=={'keep_fast'}
        task=dialog._task;binding=dialog._window_job_progress
        assert dialog._task_is_write and not binding.stop.isVisible()
        assert binding._external_cancel is dialog.close_button and 'does not undo' in dialog.close_button.toolTip()
        capture(dialog,group,'01_confirmed_write')
        if route=='window':assert not dialog.close()
        elif route=='parent':assert not dialog.request_parent_close(lambda:callbacks.append('continued'))
        else:
            if route=='global_cancel':jobs.cancel(task.job_id)
            QTest.mouseClick(dialog.close_button,Qt.LeftButton)
        assert dialog.isVisible() and dialog._closing
        assert 'Finishing the confirmed preference change before closing' in dialog.status.text()
        if route!='global_cancel':assert not jobs.get(task.job_id).cancel_requested
        if route=='button' and outcome=='success':
            QTest.qWait(1100);binding.refresh()
            assert 'Elapsed 1s' in binding.bar.accessibleDescription()
            assert binding.activity.active and binding.activity.isVisible() and binding.timer.isActive()
            assert 'Saving reviewed model usage preference' in binding.phase.text()
        capture(dialog,group,'02_waiting_for_exact_result')
        release.set();wait(qt_test_scope,lambda:not dialog.isVisible())
        assert dialog._task is None and not dialog._task_is_write and len(writes)==1
        assert reads==[True] # No new read starts after completion was requested.
        assert callbacks==(['continued'] if route=='parent' else [])
        if outcome=='success':
            assert dialog.changed and dialog._save_notice==('retention','Retention preference saved.')
            assert dialog.status.text()=='Retention preference saved.' and not dialog._status_error
        else:
            assert not dialog.changed and dialog._save_notice is None and dialog._status_error
            assert dialog.status.text()=='Synthetic preference save failed after confirmation'
        assert registry.path.read_bytes()==before
    finally:release.set()
