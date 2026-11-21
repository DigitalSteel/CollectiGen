from __future__ import annotations

from threading import Event,Thread
from types import SimpleNamespace

import pytest

from qt_app.workers import AsyncCallTask


class _CaptureSignal:
    def __init__(self,exception: Exception|None=None):
        self.exception=exception
        self.values=[]

    def emit(self,*args):
        self.values.append(args)
        if self.exception is not None:
            raise self.exception


def _signals(*,complete_error: Exception|None=None,failed_error: Exception|None=None):
    return SimpleNamespace(
        complete=_CaptureSignal(complete_error),
        failed=_CaptureSignal(failed_error),
    )


def test_async_call_task_reports_success_and_failure_states():
    successful=AsyncCallTask(lambda:"ready")
    successful.signals=_signals()

    successful.run()

    assert successful.state=="complete"
    assert successful.signals.complete.values==[("ready",)]
    assert not successful.signals.failed.values
    assert successful.is_finished()

    failed=AsyncCallTask(lambda:(_ for _ in ()).throw(ValueError("broken input")))
    failed.signals=_signals()

    failed.run()

    assert failed.state=="failed"
    assert failed.error=="broken input"
    assert failed.signals.failed.values==[("broken input",)]
    assert not failed.signals.complete.values
    assert failed.is_finished()


def test_async_call_task_cancel_discards_queued_and_running_results():
    queued_called=Event()
    queued=AsyncCallTask(lambda:queued_called.set())
    queued.signals=_signals()
    queued.cancel()

    queued.run()

    assert queued.state=="cancelled"
    assert queued.is_finished()
    assert not queued_called.is_set()
    assert not queued.signals.complete.values

    started=Event(); release=Event()
    running=AsyncCallTask(
        lambda:(started.set(),release.wait(2.0),"late result")[-1]
    )
    running.signals=_signals()
    thread=Thread(target=running.run)
    thread.start()
    assert started.wait(1.0)

    running.cancel()
    release.set()
    thread.join(2.0)

    assert not thread.is_alive()
    assert running.state=="cancelled"
    assert running.is_finished()
    assert not running.signals.complete.values
    assert not running.signals.failed.values


def test_async_call_task_does_not_turn_deleted_completion_signal_into_failure():
    task=AsyncCallTask(lambda:"ready")
    task.signals=_signals(
        complete_error=RuntimeError("Signal source has been deleted"),
        failed_error=AssertionError("deleted completion must not emit failure"),
    )

    task.run()

    assert task.state=="complete"
    assert task.signals.complete.values==[("ready",)]
    assert not task.signals.failed.values
    assert task.is_finished()


def test_async_call_task_preserves_unexpected_signal_errors():
    task=AsyncCallTask(lambda:"ready")
    task.signals=_signals(complete_error=RuntimeError("unexpected signal failure"))

    with pytest.raises(RuntimeError,match="unexpected signal failure"):
        task.run()

    assert task.state=="complete"
    assert not task.signals.failed.values
    assert task.is_finished()
