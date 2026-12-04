from __future__ import annotations

from dataclasses import replace
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
import subprocess
import threading
import time

import pytest

from core.background_jobs import BackgroundJobManager
from core.training_process import (
    PENDING_NAME, ProcessInput, TrainingProcessError, TrainingProcessPlan,
    TrainingProcessService, TrainingRunJournal, _bytes, _write_new,
)
from core.training_process_windows import WindowsTrainingJob


FIXTURE = Path(__file__).with_name("training_process_fixture.py")
WINDOWS = pytest.mark.skipif(os.name != "nt", reason="Windows process containment")


def test_stable_evidence_read_can_stop_between_blocks_and_retry(tmp_path):
    from core.training_process import _read

    path = tmp_path / "preview.bin"
    raw = b"x" * (1024 * 1024) + b"y"
    path.write_bytes(raw)
    checks = 0

    def stop_after_one_block():
        nonlocal checks
        checks += 1
        return checks == 2

    with pytest.raises(InterruptedError, match="Evidence read cancelled"):
        _read(path, len(raw), should_cancel=stop_after_one_block)
    assert checks == 2 and path.read_bytes() == raw
    assert _read(path, len(raw), should_cancel=lambda: False) == raw


@pytest.fixture
def setup(tmp_path):
    root = tmp_path / "synthetic jobs ü"
    root.mkdir()
    service = TrainingProcessService()
    jobs = BackgroundJobManager()
    def plan(mode="success", **kwargs):
        return service.prepare(root, "run ü " + mode, (sys.executable, "-I", "-S", str(FIXTURE), mode),
            inputs=(FIXTURE,), preview_fingerprint="a"*64, **kwargs)
    yield service, jobs, plan, root
    jobs.shutdown()
    wait(lambda: not jobs.active())


def wait(predicate, seconds=6):
    deadline = time.monotonic() + seconds
    while not predicate() and time.monotonic() < deadline:
        time.sleep(.015)
    assert predicate()


def launch(service, jobs, plan):
    results, errors = [], []
    def run():
        try:
            results.append(service.execute(plan, plan.fingerprint, jobs))
        except BaseException as exc:
            errors.append(exc)
    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread, results, errors


@WINDOWS
def test_process_success_is_unverified_and_leaves_exact_receipt_and_output(setup):
    service, jobs, make, _ = setup
    plan = make()
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "exited_unverified", result
    assert result.exit_code == 0 and result.tree_stopped and not jobs.active()
    assert (plan.destination/"work"/"result.bin").read_bytes() == b"synthetic result; not a model"
    log = json.loads((plan.destination/"process.log").read_bytes())
    assert log["policy"] == "opaque_child_output" and log["complete"] and log["bytes_hashed"] > 0
    rows, tip = TrainingRunJournal(plan.destination).read()
    assert [r["state"] for r in rows] == ["reserved", "starting", "running", "exited_unverified"]
    assert rows[-1]["details"]["outputs_verified"] is False and tip == result.journal_tip
    assert not (Path(plan.root)/PENDING_NAME).exists()
    before = {p: p.read_bytes() for p in plan.destination.rglob("*") if p.is_file()}
    recovered = service.recover(plan.destination, tip)
    assert recovered.status == "exited_unverified"
    assert all(p.read_bytes() == raw for p, raw in before.items())


@WINDOWS
@pytest.mark.parametrize("fail_cleanup", [False, True])
def test_ai_cleanup_precedes_native_launch_and_failure_releases_admission(setup, fail_cleanup):
    service, jobs, make, _ = setup
    plan = make()
    reclaimed = []
    def reclaim():
        assert len(jobs.active()) == 1
        assert not plan.destination.exists()
        reclaimed.append(True)
        if fail_cleanup:
            raise RuntimeError("synthetic cleanup failure")
    jobs.set_ai_runtime_reclaimer(reclaim)
    if fail_cleanup:
        with pytest.raises(RuntimeError, match="synthetic cleanup failure"):
            service.execute(plan, plan.fingerprint, jobs)
        assert not plan.destination.exists()
    else:
        result = service.execute(plan, plan.fingerprint, jobs)
        assert result.status == "exited_unverified" and result.tree_stopped
    assert reclaimed == [True]
    assert not jobs.active()


@WINDOWS
@pytest.mark.parametrize("mode,reason", [("failure","exit code 7"),("prompt","exit code"),("flood","log capacity"),("orphan","descendant"),("wait","deadline")])
def test_failures_stop_the_entire_tree_and_never_verify_outputs(setup, mode, reason):
    service, jobs, make, _ = setup
    plan = make(mode, timeout_seconds=.8 if mode == "wait" else 6, log_limit=4096)
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "failed" and reason in result.message, result
    assert result.tree_stopped and not jobs.active()
    assert WindowsTrainingJob.active_named(plan.owner_name) == 0
    assert (plan.destination/"process.log").stat().st_size <= 4096


@WINDOWS
def test_environment_and_stdin_do_not_inherit_parent_credentials(setup, monkeypatch):
    monkeypatch.setenv("COLLECTIGEN_SYNTHETIC_SECRET", "do-not-inherit")
    monkeypatch.setenv("HTTPS_PROXY", "synthetic-private-proxy")
    monkeypatch.setenv("HF_TOKEN", "synthetic-token")
    service, jobs, make, _ = setup
    plan = make("environment")
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "exited_unverified", result
    environment = json.loads((plan.destination/"work"/"environment.json").read_text(encoding="utf-8"))
    assert not {"COLLECTIGEN_SYNTHETIC_SECRET", "HTTPS_PROXY", "HF_TOKEN"} & set(environment)
    assert environment["HF_HUB_OFFLINE"] == "1" and environment["HOME"].startswith(str(plan.destination))
    assert not (plan.destination/"work"/"stdin.txt").read_bytes()


@WINDOWS
@pytest.mark.parametrize("shutdown", [False, True])
def test_cancel_and_shutdown_retain_gpu_until_child_tree_stops(setup, shutdown):
    service, jobs, make, _ = setup
    plan = make("child")
    thread, results, errors = launch(service, jobs, plan)
    wait(lambda: (plan.destination/"work"/"child.pid").exists())
    # The venv launcher can introduce additional contained Python processes.
    assert WindowsTrainingJob.active_named(plan.owner_name) >= 2
    if shutdown:
        jobs.shutdown(wait=False)
    else:
        jobs.cancel(jobs.active()[0].id)
    thread.join(6)
    assert not thread.is_alive() and not errors
    assert results[0].status == ("interrupted" if shutdown else "cancelled"), results
    assert results[0].tree_stopped and not jobs.active()
    assert WindowsTrainingJob.active_named(plan.owner_name) == 0


@WINDOWS
def test_admission_and_cross_instance_root_lease_do_not_launch_a_second_process(setup):
    service, jobs, make, _ = setup
    plan = make("wait")
    thread, results, errors = launch(service, jobs, plan)
    wait(lambda: (plan.destination/"work"/"started.pid").exists())
    second = make("success")
    assert service.execute(second, second.fingerprint, jobs).status == "held"
    other = BackgroundJobManager()
    try:
        with pytest.raises(TrainingProcessError, match="Another process owner"):
            service.execute(second, second.fingerprint, other)
        assert not other.active() and not second.destination.exists()
    finally:
        other.shutdown()
        jobs.cancel(jobs.active()[0].id)
        thread.join(6)
    assert results[0].tree_stopped and not errors


def test_plan_and_input_guards_are_read_only(setup, tmp_path):
    service, jobs, make, root = setup
    plan = make()
    with pytest.raises(TrainingProcessError, match="exact process plan"):
        service.execute(plan, "b"*64, jobs)
    assert not list(root.iterdir())
    for values in ({"name":"../outside"},{"name":"CON"},{"timeout_seconds":float("inf")},{"log_limit":0},{"schema_version":2}):
        with pytest.raises(TrainingProcessError):
            replace(plan, **values).validate()
    source = tmp_path/"input.json"; source.write_bytes(b"original")
    captured = ProcessInput.capture(source)
    source.write_bytes(b"changed")
    with pytest.raises(TrainingProcessError, match="changed after review"):
        service._verify_inputs(replace(plan, inputs=(captured,)))


def test_journal_refuses_unknown_partial_changed_or_stale_events(tmp_path):
    run = tmp_path/"run"; (run/"events").mkdir(parents=True)
    journal = TrainingRunJournal(run)
    tip = journal.append("reserved", {"synthetic":True}, "")
    with pytest.raises(TrainingProcessError, match="state changed"):
        journal.append("starting", {}, "wrong")
    with pytest.raises(TrainingProcessError, match="state changed"):
        journal.append("exited_unverified", {}, tip)
    (run/"events"/"001.json").write_bytes(b'{"partial":')
    before = (run/"events"/"000.json").read_bytes()
    with pytest.raises(TrainingProcessError, match="invalid"):
        journal.read()
    assert (run/"events"/"000.json").read_bytes() == before


@WINDOWS
def test_stale_input_and_occupied_workspace_never_start(setup, tmp_path):
    service, jobs, make, _ = setup
    plan = make()
    source = tmp_path/"input.txt"; source.write_bytes(b"before")
    plan = replace(plan, inputs=(*plan.inputs, ProcessInput.capture(source)))
    source.write_bytes(b"after")
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "failed" and result.tree_stopped
    assert not (plan.destination / "work" / "started.pid").exists()
    rows, _ = TrainingRunJournal(plan.destination).read()
    assert [row["state"] for row in rows] == ["reserved", "failed"]
    plan = make("environment")
    plan.destination.mkdir(); (plan.destination/"user.txt").write_bytes(b"user data")
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "recovery_required" and (plan.destination/"user.txt").read_bytes() == b"user data"
    assert set(p.name for p in plan.destination.iterdir()) == {"user.txt"}


@WINDOWS
def test_abrupt_owner_exit_kills_children_and_recovery_never_restarts(setup, tmp_path):
    service, _jobs, _make, root = setup
    driver = tmp_path/"crash_driver.py"
    driver.write_text(
        "import os, sys, threading, time\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {str(Path(__file__).resolve().parents[1])!r})\n"
        "from core.training_process import TrainingProcessService\n"
        "from core.background_jobs import BackgroundJobManager\n"
        f"root=Path({str(root)!r})\n"
        "def crash():\n"
        "    end=time.monotonic()+8\n"
        "    while time.monotonic()<end:\n"
        "        if (root/'crashed'/'work'/'child.pid').exists(): os._exit(23)\n"
        "        time.sleep(.01)\n"
        "    os._exit(24)\n"
        "threading.Thread(target=crash,daemon=True).start()\n"
        "service=TrainingProcessService()\n"
        f"plan=service.prepare(root,'crashed',(sys.executable,'-I','-S',{str(FIXTURE)!r},'child'),inputs=({str(FIXTURE)!r},),preview_fingerprint='a'*64)\n"
        "service.execute(plan,plan.fingerprint,BackgroundJobManager())\n", encoding="utf-8")
    driver_result = subprocess.run([sys.executable,"-I",str(driver)], stdin=subprocess.DEVNULL,
        capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
    assert driver_result.returncode == 23, driver_result.stderr
    destination = root/"crashed"
    journal = TrainingRunJournal(destination)
    rows, tip = journal.read()
    assert rows[-1]["state"] == "running"
    owner = "Local\\CollectiGen.Trainer." + rows[0]["details"]["plan"]["run_id"]
    wait(lambda: WindowsTrainingJob.active_named(owner) == 0)
    before = {path:path.read_bytes() for path in (destination/"work").iterdir() if path.is_file()}
    with pytest.raises(TrainingProcessError, match="changed"):
        service.recover(destination, "wrong")
    recovered = service.recover(destination, tip)
    assert recovered.status == "interrupted" and recovered.tree_stopped
    assert not (root/PENDING_NAME).exists()
    assert all(path.read_bytes() == raw for path,raw in before.items())
    assert service.recover(destination, recovered.journal_tip).journal_tip == recovered.journal_tip


@WINDOWS
@pytest.mark.parametrize("phase", ["000.json","001.json","002.json","003.json",PENDING_NAME])
def test_full_disk_at_each_receipt_phase_preserves_failure_evidence(setup, monkeypatch, phase):
    import core.training_process as module
    service, jobs, make, root = setup
    plan = make()
    original = module._write_new
    failed = False
    def fail_once(path, raw):
        nonlocal failed
        if path.name == phase and not failed:
            failed = True
            raise OSError("Synthetic disk full")
        original(path, raw)
    monkeypatch.setattr(module, "_write_new", fail_once)
    result = service.execute(plan, plan.fingerprint, jobs)
    assert failed and result.status in {"failed", "recovery_required"}
    assert result.tree_stopped and WindowsTrainingJob.active_named(plan.owner_name) == 0
    if phase in {"000.json","001.json","002.json",PENDING_NAME}:
        assert not (plan.destination/"work"/"started.pid").exists()


@WINDOWS
def test_partial_receipt_cannot_be_repaired_by_overwriting_it(setup, monkeypatch):
    import core.training_process as module
    service, jobs, make, root = setup
    plan = make()
    original = module._write_new
    def partial(path, raw):
        if path.name == "003.json":
            path.write_bytes(b'{"partial":')
            raise OSError("Synthetic interrupted receipt write")
        original(path, raw)
    monkeypatch.setattr(module, "_write_new", partial)
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "recovery_required" and result.tree_stopped
    damaged = plan.destination/"events"/"003.json"
    before = damaged.read_bytes()
    with pytest.raises(TrainingProcessError, match="invalid"):
        service.recover(plan.destination, result.journal_tip)
    assert damaged.read_bytes() == before and (root/PENDING_NAME).exists()
    second = make("environment")
    with pytest.raises(TrainingProcessError, match="previous process requires recovery"):
        service.execute(second, second.fingerprint, jobs)
    assert not second.destination.exists()


@WINDOWS
def test_failure_after_suspended_creation_never_executes_child_code(setup):
    _service, jobs, make, _ = setup
    class FailAfterSpawn(WindowsTrainingJob):
        def spawn_suspended(self, *args):
            super().spawn_suspended(*args)
            raise OSError("Synthetic owner failure after contained creation")
    service = TrainingProcessService(backend=FailAfterSpawn)
    plan = make()
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "failed" and result.tree_stopped
    assert WindowsTrainingJob.active_named(plan.owner_name) == 0
    assert not (plan.destination/"work"/"started.pid").exists()


@WINDOWS
def test_workspace_loss_stops_process_and_holds_original_evidence(setup):
    service, jobs, make, root = setup
    plan = make("wait")
    thread, results, errors = launch(service, jobs, plan)
    wait(lambda: (plan.destination/"work"/"started.pid").exists())
    events = plan.destination/"events"
    moved = plan.destination/"retained-events"
    events.rename(moved)
    thread.join(6)
    assert not errors and not thread.is_alive()
    assert results[0].status == "recovery_required" and results[0].tree_stopped
    assert moved.is_dir() and not events.exists() and (root/PENDING_NAME).exists()
    # Test-controlled restoration does not change any evidence bytes.
    moved.rename(events)
    _rows, tip = TrainingRunJournal(plan.destination).read()
    assert service.recover(plan.destination, tip).status == "interrupted"


@WINDOWS
@pytest.mark.parametrize("change", ["cancel", "input"])
def test_pre_resume_guard_prevents_any_trainer_code_after_changed_authority(setup, tmp_path, change):
    _service, jobs, make, _ = setup
    selected = tmp_path/"selected-config.json"
    selected.write_bytes(b"reviewed config")
    plan = make()
    plan = replace(plan, inputs=(*plan.inputs, ProcessInput.capture(selected)))
    class ChangeBeforeResume(WindowsTrainingJob):
        def spawn_suspended(self, *args):
            super().spawn_suspended(*args)
            if change == "cancel":
                jobs.cancel(jobs.active()[0].id)
            else:
                selected.write_bytes(b"changed after creation")
    result = TrainingProcessService(backend=ChangeBeforeResume).execute(plan, plan.fingerprint, jobs)
    assert result.status == ("cancelled" if change == "cancel" else "failed"), result
    assert result.tree_stopped and not (plan.destination/"work"/"started.pid").exists()


@WINDOWS
def test_inputs_changed_by_a_running_process_cannot_produce_a_success_receipt(setup, tmp_path):
    service, jobs, make, _ = setup
    selected = tmp_path/"selected.txt"; selected.write_bytes(b"before")
    script = tmp_path/"change_input.py"
    script.write_text(f"from pathlib import Path\nPath({str(selected)!r}).write_bytes(b'after')\n", encoding="utf-8")
    original = make()
    plan = service.prepare(original.root,"changed-input",(sys.executable,"-I","-S",str(script)),
        inputs=(script,selected),preview_fingerprint="b"*64)
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "failed" and "inputs changed" in result.message
    assert selected.read_bytes() == b"after"  # Never conceal an external change with rollback.


@WINDOWS
@pytest.mark.parametrize("short_write", [False, True])
def test_process_log_disk_failure_is_not_a_success(setup, monkeypatch, short_write):
    service, jobs, make, _ = setup
    original_open = Path.open
    class FailedLog:
        def __init__(self, file): self.file = file
        def __enter__(self): return self
        def __exit__(self, *args): self.file.close()
        def fileno(self): return self.file.fileno()
        def write(self, raw):
            if short_write:
                self.file.write(raw[:1]); return 1
            raise OSError("Synthetic log disk full")
    def open_path(path, mode="r", *args, **kwargs):
        file = original_open(path, mode, *args, **kwargs)
        return FailedLog(file) if path.name == "process.log" and mode == "ab" else file
    monkeypatch.setattr(Path, "open", open_path)
    plan = make()
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "failed" and "log" in result.message
    assert result.tree_stopped and not jobs.active()


@WINDOWS
def test_completed_journal_with_uncleared_pending_receipt_recovers_exactly(setup, monkeypatch):
    service, jobs, make, root = setup
    plan = make()
    original_clear = service._clear_pending
    def fail_clear(*args): raise OSError("Synthetic crash before pending clear")
    monkeypatch.setattr(service, "_clear_pending", fail_clear)
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "recovery_required" and result.tree_stopped
    rows, tip = TrainingRunJournal(plan.destination).read()
    assert rows[-1]["state"] == "exited_unverified" and (root/PENDING_NAME).exists()
    monkeypatch.setattr(service, "_clear_pending", original_clear)
    assert service.recover(plan.destination, tip).status == "exited_unverified"
    assert not (root/PENDING_NAME).exists()


@WINDOWS
def test_unobserved_termination_retains_capacity_and_pending_evidence(setup, monkeypatch):
    # Fail only the observation, while the real backend still kills its tree.
    service, jobs, make, root = setup
    plan = make("wait", timeout_seconds=.4)
    monkeypatch.setattr(service, "_wait_stopped", lambda owner, **kwargs: False)
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "recovery_required" and not result.tree_stopped
    assert len(jobs.active()) == 1 and (root/PENDING_NAME).exists()
    ordinary, acquired = jobs.try_acquire("Synthetic ordinary I/O", resource="io")
    assert acquired
    jobs.release(ordinary.id)
    wait(lambda: WindowsTrainingJob.active_named(plan.owner_name) == 0)
    rows, tip = TrainingRunJournal(plan.destination).read()
    assert service.recover(plan.destination, tip).status == "interrupted"
    assert not jobs.active()  # Recovery also reconciles this owner's held slot.


@WINDOWS
def test_argument_input_path_and_child_secret_are_absent_from_durable_evidence(setup, tmp_path):
    service, jobs, _make, root = setup
    secret = "synthetic-credential-do-not-record"
    selected = tmp_path/"synthetic-private-input-name.json"
    selected.write_bytes(b"private synthetic input")
    plan = service.prepare(root,"redacted",(sys.executable,"-I","-S",str(FIXTURE),"secret",secret),
        inputs=(FIXTURE,selected),preview_fingerprint="c"*64)
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "exited_unverified", result
    evidence = b"\n".join(path.read_bytes() for path in (plan.destination/"events").iterdir())
    evidence += (plan.destination/"process.log").read_bytes()
    for raw in (secret, selected.name, str(FIXTURE), str(sys.executable)):
        assert raw.encode() not in evidence
    rows,_ = TrainingRunJournal(plan.destination).read()
    assert rows[0]["details"]["plan"]["process_fingerprint"] == plan.fingerprint


@WINDOWS
def test_one_recovery_releases_held_slot_before_execute_finishes_returning(setup, monkeypatch):
    import core.training_process as module
    service, jobs, make, root = setup
    plan = make("wait", timeout_seconds=.3)
    monkeypatch.setattr(service, "_wait_stopped", lambda owner, **kwargs: False)
    original = module._lease
    released, finish = threading.Event(), threading.Event()
    @contextmanager
    def pause_after_owner_lease(path):
        with original(path):
            yield
        if threading.current_thread() is not threading.main_thread():
            released.set()
            assert finish.wait(5)
    monkeypatch.setattr(module, "_lease", pause_after_owner_lease)
    thread, results, errors = launch(service, jobs, plan)
    try:
        assert released.wait(5)
        wait(lambda: WindowsTrainingJob.active_named(plan.owner_name) == 0)
        _rows, tip = TrainingRunJournal(plan.destination).read()
        assert service.recover(plan.destination, tip).status == "interrupted"
        assert not jobs.active() and not (root/PENDING_NAME).exists()
    finally:
        finish.set(); thread.join(5)
    assert not errors and not thread.is_alive()


@WINDOWS
def test_network_volume_is_rejected_before_reading_inputs(setup, monkeypatch):
    import core.training_process as module
    _service, _jobs, _make, root = setup
    monkeypatch.setattr(module, "is_local_volume", lambda anchor: False)
    with pytest.raises(TrainingProcessError, match="available local volume"):
        ProcessInput.capture(root/"unread-network-input")


@pytest.mark.parametrize("change", [{"schema_version":2},{"new_authority":True},{"inputs":"unknown"}])
def test_future_or_unknown_recovery_plan_is_held_without_changes(setup, change):
    import core.training_process as module
    service, _jobs, make, root = setup
    plan = make()
    (plan.destination/"events").mkdir(parents=True)
    receipt = service._receipt(plan)
    receipt.update(change)
    journal = TrainingRunJournal(plan.destination)
    tip = journal.append("reserved", {"plan":receipt,"fingerprint":module._sha(_bytes(receipt))}, "")
    before = (plan.destination/"events"/"000.json").read_bytes()
    with pytest.raises(TrainingProcessError, match="unsupported|invalid"):
        service.recover(plan.destination, tip)
    assert (plan.destination/"events"/"000.json").read_bytes() == before
    assert len(list((plan.destination/"events").iterdir())) == 1


@WINDOWS
def test_log_summary_read_back_must_match_the_exact_written_summary(setup, monkeypatch):
    import core.training_process as module
    service, jobs, make, _ = setup
    original = module._read
    def changed_log(path, *args):
        raw = original(path, *args)
        return b"changed" + raw[7:] if path.name == "process.log" and raw else raw
    monkeypatch.setattr(module, "_read", changed_log)
    plan = make()
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "failed" and "exact read-back" in result.message
    assert result.tree_stopped and not jobs.active()


@WINDOWS
def test_signaled_root_allows_short_job_accounting_drain_before_failure(setup):
    _service, jobs, make, _ = setup
    class DelayedAccounting(WindowsTrainingJob):
        observed_exit = None
        def poll(self):
            code = super().poll()
            if code is not None and self.observed_exit is None:
                self.observed_exit = time.monotonic()
            return code
        def active(self):
            if self.observed_exit is not None and time.monotonic() - self.observed_exit < .12:
                return 1
            return super().active()
    plan = make()
    result = TrainingProcessService(backend=DelayedAccounting).execute(plan, plan.fingerprint, jobs)
    assert result.status == "exited_unverified" and result.tree_stopped, result
