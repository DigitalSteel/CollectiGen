"""Synthetic Video workspace shutdown; no local process or model is started."""
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication

from qt_app.video_generation_dialog import VideoGenerationDialog


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


class Jobs:
    def __init__(self):
        self.entries = {}
        self.cancelled = []

    def get(self, job_id):
        return self.entries.get(job_id)

    def cancel(self, job_id):
        self.cancelled.append(job_id)


class Registry:
    def snapshot(self):
        return {"resources": {}}, "synthetic"


def dialog(tmp_path):
    return VideoGenerationDialog(Jobs(), Registry(), None, tmp_path)


def immediate(dialog):
    calls = []
    def run(label, operation, completed, **kwargs):
        calls.append(label)
        completed(operation())
        dialog._advance_shutdown()
    dialog._run = run
    return calls


def test_idle_held_runtime_stops_exact_process_before_finished(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    receipt = object()
    value._runtime_receipt = receipt
    calls = immediate(value)
    stopped, finished = [], []
    monkeypatch.setattr(module, "stop_runtime",
        lambda held, confirmed=False: stopped.append((held, confirmed)))
    value.background_work_finished.connect(lambda: finished.append(True))
    assert value.has_active_background_work()
    value.request_background_shutdown()
    assert calls == ["Stop owned Comfy runtime"]
    assert stopped == [(receipt, True)] and finished == [True]
    assert not value.has_active_background_work()
    assert value.resume_after_cancelled_shutdown()
    assert value.positive.isEnabled()
    value.positive.setPlainText("editable after canceled app close")
    assert value.positive.toPlainText() == "editable after canceled app close"
    assert value._runtime_receipt is None and not value._shutdown_requested
    value.deleteLater()


def test_cancelable_read_keeps_observer_until_terminal_then_stops(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    receipt = object(); value._runtime_receipt = receipt
    stopped, finished = [], []
    monkeypatch.setattr(module, "stop_runtime",
        lambda held, confirmed=False: stopped.append((held, confirmed)))
    immediate(value)
    task = SimpleNamespace(job_id="exact-read", cancel=lambda: pytest.fail("observer detached"))
    value._task = task; value._task_label = "Read selected video source"; value._task_cancelable = True
    value.background_work_finished.connect(lambda: finished.append(True))
    value.request_background_shutdown()
    assert value.jobs.cancelled == ["exact-read"]
    assert value._task is task and not stopped and not finished
    value._failed_task(task, "Cancelled")
    assert stopped == [(receipt, True)] and finished == [True]
    value.deleteLater()


def test_non_cancelable_start_receipt_is_drained_without_losing_process(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    receipt = object()
    stopped, finished = [], []
    monkeypatch.setattr(module, "stop_runtime",
        lambda held, confirmed=False: stopped.append((held, confirmed)))
    immediate(value)
    task = SimpleNamespace(job_id="exact-start")
    value._task = task; value._task_label = "Start isolated Comfy runtime"
    value._task_cancelable = False
    value.background_work_finished.connect(lambda: finished.append(True))
    value.request_background_shutdown()
    assert not value.jobs.cancelled and not finished
    value._finished_task(task, value._runtime_started, receipt)
    assert stopped == [(receipt, True)] and finished == [True]
    value.deleteLater()


def test_exact_running_job_is_cancelled_then_reconciled_before_runtime_stop(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    receipt = object(); value._runtime_receipt = receipt; value._adapter = object()
    job = SimpleNamespace(id="owned-video", state="running")
    value.jobs.entries[job.id] = job
    value._submitted_job = job; value._job_id = job.id
    adapter = value._adapter
    value._job_adapter = adapter
    sequence = []
    value.service = SimpleNamespace(recover=lambda job_id, adapter:
        sequence.append(("recover", job_id, adapter)) or {"state": "cancelled"})
    monkeypatch.setattr(module, "stop_runtime",
        lambda held, confirmed=False: sequence.append(("stop", held, confirmed)))
    immediate(value)
    finished = []
    value.background_work_finished.connect(lambda: finished.append(True))
    value.request_background_shutdown()
    assert value.jobs.cancelled == [job.id] and not sequence and not finished
    job.state = "cancelled"
    value._advance_shutdown()
    assert sequence[0] == ("recover", job.id, adapter)
    assert sequence[-1] == ("stop", receipt, True)
    assert finished == [True]
    value.deleteLater()


def test_submit_wrapper_finishes_before_exact_job_cancellation(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    receipt = object(); value._runtime_receipt = receipt; value._adapter = object()
    job = SimpleNamespace(id="submitted-after-close", state="running")
    value.jobs.entries[job.id] = job
    value.service = SimpleNamespace(recover=lambda job_id, adapter: {"state": "cancelled"})
    stopped = []
    monkeypatch.setattr(module, "stop_runtime",
        lambda held, confirmed=False: stopped.append((held, confirmed)))
    immediate(value)
    task = SimpleNamespace(job_id="submission-wrapper")
    value._task = task; value._task_label = "Submit reviewed video"; value._task_cancelable = False
    value.request_background_shutdown()
    assert not value.jobs.cancelled and not stopped
    def submitted(result):
        value._submitted_job = result
        value._job_id = result.id
        value._job_adapter = value._adapter
    value._finished_task(task, submitted, job)
    assert value.jobs.cancelled == [job.id] and not stopped
    job.state = "cancelled"
    value._advance_shutdown()
    assert stopped == [(receipt, True)]
    value.deleteLater()


def test_failed_stop_never_claims_shutdown_finished(app, tmp_path):
    value = dialog(tmp_path)
    value._runtime_receipt = object()
    finished = []
    value.background_work_finished.connect(lambda: finished.append(True))
    value.request_background_shutdown()  # Synthetic Jobs has no worker launcher.
    assert value._shutdown_stop_failed
    assert value.has_active_background_work()
    assert not finished
    value._shutdown_timer.stop()
    value.deleteLater()


def test_failed_owned_stop_retries_only_on_explicit_shutdown_request(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    receipt = object(); value._runtime_receipt = receipt
    attempts, finished = [], []
    def stop(held, *, confirmed=False):
        attempts.append((held, confirmed))
        if len(attempts) == 1:
            raise RuntimeError("synthetic owned stop failed")
    monkeypatch.setattr(module, "stop_runtime", stop)
    def run(label, operation, completed, **kwargs):
        task = SimpleNamespace(job_id="stop-attempt")
        value._task = task; value._task_label = label; value._task_cancelable = False
        try:
            result = operation()
        except Exception as exc:
            value._failed_task(task, str(exc))
        else:
            value._finished_task(task, completed, result)
    value._run = run
    value.background_work_finished.connect(lambda: finished.append(True))
    value.request_background_shutdown()
    assert attempts == [(receipt, True)] and not finished
    assert value._shutdown_stop_failed and value._runtime_receipt is receipt
    assert not value.resume_after_cancelled_shutdown()
    value._advance_shutdown(); value._advance_shutdown()  # Timer behavior never retries.
    assert len(attempts) == 1 and not finished
    value.request_background_shutdown()  # Deliberate retry of the same held process.
    assert attempts == [(receipt, True), (receipt, True)]
    assert value._runtime_receipt is None and finished == [True]
    value.deleteLater()


def test_preview_decoder_must_finish_before_shutdown_signal(app, tmp_path):
    value = dialog(tmp_path)
    player = SimpleNamespace(_finished_close=False, requested=0)
    def request():
        player.requested += 1
    player.request_background_shutdown = request
    value._preview_player = player
    finished = []
    value.background_work_finished.connect(lambda: finished.append(True))
    value.request_background_shutdown()
    assert player.requested == 1 and not finished
    player._finished_close = True
    value._advance_shutdown()
    assert finished == [True]
    value.deleteLater()


def test_failed_start_retains_matching_runtime_and_allows_explicit_stop(app, tmp_path, monkeypatch):
    import core.comfy_video_runtime as runtime
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    preview = object()
    receipt = object()
    seen, stopped = [], []
    def held(expected):
        seen.append(expected)
        return receipt
    monkeypatch.setattr(runtime, "get_held_runtime_recovery", held)
    monkeypatch.setattr(module, "stop_runtime",
                        lambda exact, confirmed=False: stopped.append((exact, confirmed)))
    value._runtime_start_preview = preview
    task = SimpleNamespace(job_id="startup")
    value._task = task; value._task_label = "Start isolated Comfy runtime"
    value._failed_task(task, "Receipt write failed; stop timed out")
    assert seen == [preview] and value._runtime_receipt is receipt
    assert value.has_active_background_work() and value.stop_button.isEnabled()
    assert not value.prepare_button.isEnabled()
    with pytest.raises(ValueError, match="failed startup"):
        value._typed_request()
    assert "Stop Runtime" in value.status.text()
    immediate(value)
    value.stop_runtime()
    assert stopped == [(receipt, True)]
    assert value._runtime_receipt is None
    value.deleteLater()
