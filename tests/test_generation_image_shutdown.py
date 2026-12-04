"""Synthetic image-workspace lifecycle checks; no generator or filesystem data."""
from __future__ import annotations

from types import SimpleNamespace

import pytest


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class Jobs:
    def __init__(self):
        self.jobs = {}
        self.listeners = {}
        self.workers = {}
        self.cancelled = []
        self.detached = []

    def submit_observed(self, name, worker, listener, **kwargs):
        job = SimpleNamespace(id=f"io-{len(self.jobs)}", state="running", result=None,
                              error="", message="", current=0, total=0)
        self.jobs[job.id] = job
        self.listeners[job.id] = listener
        self.workers[job.id] = worker
        return job, "observer"

    def get(self, job_id):
        return self.jobs.get(job_id)

    def cancel(self, job_id):
        self.cancelled.append(job_id)

    def unobserve(self, job_id, observer, **kwargs):
        self.detached.append((job_id, observer))

    def finish(self, job_id, result, state="complete"):
        job = self.jobs[job_id]
        job.result = result
        job.state = state
        self.listeners[job_id](job)


def _dialog(tmp_path, jobs):
    from qt_app.generation_dialog import GenerationDialog
    return GenerationDialog(jobs, storage_root=tmp_path)


def test_shutdown_waits_for_real_pending_io_and_close_only_hides(app, tmp_path):
    jobs = Jobs()
    dialog = _dialog(tmp_path, jobs)
    delivered = []
    finished = []
    dialog.background_work_finished.connect(lambda: finished.append(True))
    dialog._run("history", lambda: ["retained"], lambda result: delivered.append(result))
    assert dialog.has_active_background_work()
    dialog.show(); app.processEvents()
    dialog.close(); app.processEvents()
    assert dialog.has_active_background_work() and not dialog.isVisible()
    assert not dialog._closed and jobs.detached == []
    assert dialog.request_background_shutdown() is False
    assert jobs.cancelled == [] and jobs.detached == []
    jobs.finish("io-0", ["retained"]); app.processEvents()
    assert not dialog.has_active_background_work()
    assert delivered == []  # Shutdown does not activate a completed UI action.
    assert finished == [True]
    assert dialog.resume_after_cancelled_shutdown()
    assert not dialog._shutdown_requested and dialog.positive.isEnabled()
    dialog.reject()


def test_shutdown_waits_for_submitted_job_id_then_terminal_listener(app, tmp_path, monkeypatch):
    import core.generation_execution as execution
    jobs = Jobs()
    dialog = _dialog(tmp_path, jobs)
    dialog.safety_ack.setChecked(True)
    dialog.prepared = {"valid": True, "request": {"synthetic": True}}
    monkeypatch.setattr(dialog, "_seed_input_valid", lambda: True)
    submitted = SimpleNamespace(id="gpu-1", state="running", result=None,
                                error="", message="", current=0, total=0)

    class Service:
        def __init__(self, root, manager):
            assert manager is jobs

        def submit(self, adapter, prepared, *, confirmed, listener):
            assert confirmed and prepared == dialog.prepared
            jobs.jobs[submitted.id] = submitted
            jobs.listeners[submitted.id] = listener
            return submitted

    monkeypatch.setattr(execution, "GenerationExecutionService", Service)
    finished = []
    dialog.background_work_finished.connect(lambda: finished.append(True))
    dialog.submit_reviewed()
    assert "submit" in dialog._pending and dialog.has_active_background_work()
    assert dialog.request_background_shutdown() is False
    assert jobs.cancelled == []  # Service has not returned the exact GPU job ID.
    returned = jobs.workers["io-0"](jobs.jobs["io-0"])
    jobs.finish("io-0", returned); app.processEvents()
    assert jobs.cancelled == ["gpu-1"]
    assert dialog.has_active_background_work() and not finished
    assert dialog.request_background_shutdown() is False
    assert jobs.cancelled == ["gpu-1"]  # No duplicate cancellation.
    submitted.state = "cancelled"
    dialog._poll_submission()
    assert dialog.has_active_background_work() and not finished
    jobs.finish("gpu-1", {"job_id": "gen-synthetic", "state": "cancelled"}, state="cancelled")
    app.processEvents()
    assert not dialog.has_active_background_work() and finished == [True]
    assert dialog.receipt["state"] == "cancelled"
    submitted.state = "running"  # A copied/evicted progress object cannot reopen the barrier.
    dialog._poll_submission()
    assert not dialog.has_active_background_work()
    assert dialog.resume_after_cancelled_shutdown()
    assert not dialog._shutdown_requested and dialog.positive.isEnabled()
    assert jobs.cancelled == ["gpu-1"]
    dialog.reject()


def test_existing_user_cancel_is_not_repeated_during_shutdown(app, tmp_path):
    jobs = Jobs()
    dialog = _dialog(tmp_path, jobs)
    progress = SimpleNamespace(id="gpu-2", state="running", message="", current=0, total=0)
    jobs.jobs[progress.id] = progress
    dialog._submitted_progress = progress
    dialog._submitted_job_id = progress.id
    dialog._submission_terminal_seen = False
    dialog.cancel_submission()
    assert jobs.cancelled == ["gpu-2"]
    assert dialog.request_background_shutdown() is False
    assert jobs.cancelled == ["gpu-2"]
    dialog._submission_generation = 7
    progress.state = "cancelled"
    dialog._receive_submission_completion({"submission_generation": 7,
        "manager_job_id": "gpu-2", "state": "cancelled", "receipt": {"state": "cancelled"}})
    assert not dialog.has_active_background_work()
    dialog.reject()
