"""Exact window progress follows real coordinator jobs and retains cancellation."""
import threading
import time
from types import SimpleNamespace

import pytest
from tools.qt_test_support import QtTestScope


@pytest.fixture(scope="module", autouse=True)
def qt_scope():
    with QtTestScope():
        yield


def settle(app, predicate=lambda: True):
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        app.processEvents()
        if predicate():
            for _ in range(3):app.processEvents()
            return
        time.sleep(.005)
    assert predicate()


@pytest.fixture
def ui(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QVBoxLayout,QLabel
    from core.background_jobs import BackgroundJobManager
    app=QApplication.instance() or QApplication([])
    parent=QDialog();QVBoxLayout(parent).addWidget(QLabel("Main window"))
    owner=QDialog(parent);QVBoxLayout(owner).addWidget(QLabel("Foreground model review"))
    parent.show();owner.show();settle(app)
    jobs=BackgroundJobManager(limits={"cpu":1})
    yield SimpleNamespace(app=app,owner=owner,parent=parent,jobs=jobs)
    jobs.shutdown(wait=True);settle(app)
    owner.close();parent.close();settle(app)


def worker(ui, name="Scan selected folder"):
    from qt_app.workers import CoordinatedCallTask
    release=threading.Event()
    def run(job):
        while not release.wait(.005):
            if not job.checkpoint():raise InterruptedError("Stopped safely")
        return name
    return CoordinatedCallTask(ui.jobs,name,run),release


def test_foreground_progress_shows_unknown_then_exact_file_scope(ui):
    from qt_app.job_progress import bind_job_progress
    task,release=worker(ui)
    binding=bind_job_progress(ui.owner,task,title="Scan Models",unit="files")
    try:
        task.start();settle(ui.app,lambda:ui.jobs.get(task.job_id).state=="running")
        binding.refresh();settle(ui.app)
        assert binding.binding.footer.window() is ui.owner
        assert binding.bar.isVisibleTo(ui.owner)
        assert "Total not yet known" in binding.bar.format()
        assert binding.activity.isVisibleTo(ui.owner)
        ui.jobs.get(task.job_id).update(3,50,"Checking 4 of 50: SDXL/example.safetensors")
        binding.refresh();settle(ui.app)
        assert "3 of 50 files" in binding.bar.format()
        assert "SDXL/example.safetensors" in binding.phase.toolTip()
        assert binding.activity.isHidden()
        release.set();settle(ui.app,lambda:binding.task is None)
        assert binding.bar.isHidden() and not binding.timer.isActive()
    finally:release.set()


def test_queued_job_waits_for_exact_owner_then_runs(ui):
    from qt_app.job_progress import bind_job_progress
    first,first_release=worker(ui,"Capacity holder")
    second,second_release=worker(ui,"Selected folder")
    try:
        first.start();settle(ui.app,lambda:ui.jobs.get(first.job_id).state=="running")
        binding=bind_job_progress(ui.owner,second,title="Scan Models",unit="files")
        second.start();binding.refresh()
        assert "Waiting for background capacity" in binding.phase.toolTip()
        assert ui.jobs.get(second.job_id).state=="queued"
        first_release.set();settle(ui.app,lambda:ui.jobs.get(second.job_id).state=="running")
        binding.refresh()
        assert "Waiting for background capacity" not in binding.phase.toolTip()
        assert binding.task is second
    finally:first_release.set();second_release.set()


def test_cancel_keeps_owner_terminal_delivery(ui):
    from qt_app.job_progress import bind_job_progress
    task,release=worker(ui)
    cancelled=[]
    task.signals.cancelled.connect(lambda:cancelled.append(True))
    binding=bind_job_progress(ui.owner,task,title="Scan Models")
    try:
        task.start();settle(ui.app,lambda:ui.jobs.get(task.job_id).state=="running")
        binding.cancel()
        settle(ui.app,lambda:bool(cancelled) and binding.task is None)
        assert cancelled==[True]
        assert not task._cancelled, "UI observer must survive a safe job cancellation"
    finally:release.set()


def test_old_completion_does_not_hide_chained_job(ui):
    from qt_app.job_progress import bind_job_progress
    first,first_release=worker(ui,"Inspect file")
    second,second_release=worker(ui,"Reload registered models")
    # The owner's callback can start the next phase before the shared binding's
    # callback receives completion of the first phase.
    def start_next(_result):
        bind_job_progress(ui.owner,second,title="Reload Models")
        second.start()
    first.signals.complete.connect(start_next)
    binding=bind_job_progress(ui.owner,first,title="Inspect Model")
    try:
        first.start();first_release.set()
        settle(ui.app,lambda:bool(second.job_id))
        assert binding.task is second and binding.timer.isActive()
        assert binding.bar.isVisibleTo(ui.owner)
        assert binding._title=="Reload Models"
    finally:first_release.set();second_release.set()


def test_failure_delivers_reason_and_clears_local_activity(ui):
    from qt_app.job_progress import bind_job_progress
    from qt_app.workers import CoordinatedCallTask
    def fail(_job):raise ValueError("Synthetic unreadable model")
    task=CoordinatedCallTask(ui.jobs,"Inspect",fail)
    messages=[];task.signals.failed.connect(messages.append)
    binding=bind_job_progress(ui.owner,task,title="Inspect Model")
    task.start();settle(ui.app,lambda:bool(messages) and binding.task is None)
    assert "Synthetic unreadable model" in messages[0]
    assert binding.bar.isHidden() and binding.stop.isHidden()


def test_binding_refuses_competing_active_owner(ui):
    from qt_app.job_progress import bind_job_progress
    first,first_release=worker(ui)
    second,second_release=worker(ui)
    binding=bind_job_progress(ui.owner,first,title="Scan Models")
    try:
        first.start()
        with pytest.raises(RuntimeError,match="active operation"):
            bind_job_progress(ui.owner,second,title="Another operation")
        assert binding.task is first
    finally:first_release.set();second_release.set()


@pytest.mark.parametrize('custom',[False,True])
def test_external_action_hint_defaults_override_refresh_and_restoration(ui,custom):
    from PySide6.QtWidgets import QPushButton
    from qt_app.job_progress import bind_job_progress
    button=QPushButton('Close After Work',ui.owner);button.setToolTip('Original close hint')
    hint='Wait for publication; this action does not stop the write.'
    task,release=worker(ui)
    drained={'ready':not custom}
    binding=bind_job_progress(ui.owner,task,title='Publish',cancel_button=button,
        cancel_tooltip=hint if custom else None,drain_guard=lambda:drained['ready'])
    try:
        task.start();settle(ui.app,lambda:ui.jobs.get(task.job_id).state=='running')
        for _ in range(3):
            binding.refresh()
            assert button.toolTip()==(hint if custom else 'Stop this operation at its next safe boundary.')
        release.set();settle(ui.app,lambda:ui.jobs.get(task.job_id).state=='complete')
        if custom:
            assert binding.task is task and button.toolTip()==hint
            second,second_release=worker(ui,'Next operation')
            with pytest.raises(RuntimeError,match='active operation'):
                binding.attach(second,title='Next',unit='items',cancel_button=button)
            assert button.toolTip()==hint
            drained['ready']=True
        binding.refresh();settle(ui.app,lambda:binding.task is None)
        assert button.toolTip()==('Original close hint' if custom else 'Stop this operation at its next safe boundary.')
        if custom:
            binding.attach(second,title='Next',unit='items',cancel_button=button)
            assert button.toolTip()=='Stop this operation at its next safe boundary.'
            binding.finish(second);second_release.set()
    finally:release.set()
