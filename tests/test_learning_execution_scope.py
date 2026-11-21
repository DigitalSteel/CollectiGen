"""Original Python execution scopes; no native operations or admission trials."""
import importlib.util
from pathlib import Path
import sys
from threading import Event

import pytest


@pytest.fixture
def jobs_module(monkeypatch):
    source = Path(__file__).resolve().parents[1] / 'core/background_jobs.py'
    spec = importlib.util.spec_from_file_location('_learning_original_execution_scope', source)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


def test_unconfirmed_original_job_cannot_retire_from_terminal_label(jobs_module):
    m = jobs_module
    manager = m.BackgroundJobManager()
    scope = manager.create_execution_scope()
    job = m.JobProgress('synthetic-held', 'Synthetic admission receipt', state='failed')
    job._execution_owner = manager
    job._thread_start_error = 'retained unknown admission'
    job._thread_start_entered = Event()
    with manager._condition:
        scope._retain_locked(job)
    scope.pause_admission()
    assert not scope.physically_drained()
    job._thread_start_entered.set()  # Fabricated exact-entry evidence, no worker is launched.
    assert scope.physically_drained()


def test_real_python_worker_return_is_held_until_its_notification_finishes(jobs_module):
    manager = jobs_module.BackgroundJobManager()
    scope = manager.create_execution_scope()
    notified, release = Event(), Event()
    raw = object()
    def observer(job):
        notified.set()
        assert release.wait(4), 'Synthetic observer did not release'
    try:
        job, _ = manager.submit_observed('Synthetic Python return', lambda job: raw,
                                        listener=observer, execution_scope=scope)
        scope.pause_admission()
        assert notified.wait(4)
        assert job.result is raw and not scope.physically_drained()
        release.set()
        job._execution_thread.join(4)
        assert scope.physically_drained()
        with pytest.raises(RuntimeError):
            manager.submit_observed('Paused scope', lambda job: pytest.fail('Paused body'),
                                    listener=observer, execution_scope=scope)
    finally:
        release.set()
        assert manager.shutdown(wait=True, timeout=4)
