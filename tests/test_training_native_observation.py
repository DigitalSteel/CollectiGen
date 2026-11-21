from __future__ import annotations

from dataclasses import replace
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest

from core.background_jobs import BackgroundJobManager
from core.training_file_inventory import SoftwareInventoryService
from core.training_process import TrainingProcessService, TrainingRunJournal, TrainingProcessError
from core.training_process_windows import WindowsTrainingJob, windows_directory
from core import training_native_protocol as protocol
from core import training_native_observation as native

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows owned native observation")
PROTOCOL = Path(protocol.__file__)


@pytest.fixture
def observation(tmp_path):
    software = []
    for role in ("environment", "python_base"):
        root = tmp_path / role
        root.mkdir()
        (root / "python.exe").write_bytes(b"synthetic executable, never loaded")
        (root / "module.pyd").write_bytes(b"synthetic module, never loaded")
        software.append((role, SoftwareInventoryService().capture(root)))
    nonce = uuid4().hex
    request = {"schema_version": 3, "nonce": nonce,
        "runtime_roots": {role: item.root for role, item in software},
        "native_observation": {"mapping": "Local\\CollectiGen.Native." + nonce}}
    request_path = tmp_path / "request.json"
    request_path.write_bytes(protocol.canonical(request))
    manifests = []
    for role, item in software:
        path = tmp_path / (role + ".json")
        SoftwareInventoryService.save(item, path)
        manifests.append((item.root, path))
    jobs_root = tmp_path / "jobs"
    jobs_root.mkdir()
    script = tmp_path / "generated_probe.py"
    script.write_text(
        "import runpy, os, sys, json\nfrom pathlib import Path\n"
        f"protocol=runpy.run_path({str(PROTOCOL)!r})\n"
        f"request=json.loads(Path({str(request_path)!r}).read_bytes())\n"
        "import hashlib\n"
        "ready={'schema_version':1,'phase':'parser_ready','nonce':request['nonce'],"
        "'request_sha256':hashlib.sha256(protocol['canonical'](request)).hexdigest(),"
        "'pid':os.getpid(),'checks_sha256':'c'*64}\n"
        "value=protocol['wait_for_observation'](request['native_observation']['mapping'],ready)\n"
        "Path('received.sha').write_text(value)\n", encoding="utf-8")
    service = TrainingProcessService()
    plan = service.prepare(jobs_root, "run", (sys.executable, "-I", "-S", "-B", str(script)),
        inputs=(script, PROTOCOL, request_path), inventories=manifests, preview_fingerprint="b" * 64)
    observer = native.NativeModuleObserver(request, software)
    yield service, plan, observer
    observer.close()


def fake_paths(observer):
    return (str(Path(observer.roots["python_base"]) / "python.exe"),
            str(Path(observer.roots["environment"]) / "module.pyd"),
            "C:\\external-synthetic-secret\\module.dll")


def ready_for(observer, pid=11):
    return {"schema_version": 1, "nonce": observer.request["nonce"], "phase": "parser_ready",
        "request_sha256": observer.request_hash, "pid": pid, "checks_sha256": "c" * 64}


@pytest.mark.parametrize("fault", ["schema", "nonce", "request", "phase", "pid", "extra", "checks", "oversize", "ack", "missing_module", "duplicate_module", "interpreter", "membership", "exited", "cancel"])
def test_barrier_or_observation_fault_never_acknowledges(observation, fault):
    _, plan, observer = observation
    plan.destination.mkdir()
    ready = ready_for(observer)
    changes = {"schema": {"schema_version": True}, "nonce": {"nonce": "0" * 32},
        "request": {"request_sha256": "0" * 64}, "phase": {"phase": "future"},
        "pid": {"pid": True}, "extra": {"extra": "synthetic secret"}, "checks": {"checks_sha256": "bad"}}
    ready.update(changes.get(fault, {}))
    if fault == "oversize":
        observer.barrier.mapping[:4] = (1025).to_bytes(4, "little")
        observer.barrier.api.SetEvent(observer.barrier.events[0])
    else:
        observer.barrier.write(0, ready)
    if fault == "ack":
        observer.barrier.write(1, {"unexpected": True})
    paths = fake_paths(observer)
    if fault == "missing_module":
        paths += (str(Path(observer.roots["environment"]) / "missing.dll"),)
    if fault == "duplicate_module":
        paths += (paths[0],)
    if fault == "interpreter":
        paths = (paths[2],)
    owner = SimpleNamespace(pid=11, poll=lambda: 0 if fault == "exited" else None,
        process_ids=lambda: {11, 12} if fault == "membership" else {11},
        module_paths=lambda *args: paths)
    with pytest.raises((TrainingProcessError, ValueError, InterruptedError)):
        observer.poll(plan, owner, lambda: fault == "cancel")
    assert observer.receipt is None
    assert not (plan.destination / "native-observation.json").exists()
    if fault != "ack":
        assert observer.barrier.read(1) is None


@pytest.mark.parametrize("fault", ["success", "observer_error", "cancel", "deadline", "early_exit", "changed_reply"])
def test_contained_barrier_integrates_termination_receipts_and_capacity(observation, monkeypatch, fault):
    service, plan, observer = observation
    jobs = BackgroundJobManager()
    calls = []
    def paths(owner, pid, cancel):
        calls.append(pid)
        if fault == "observer_error":
            raise OSError("synthetic private error")
        if fault == "cancel":
            jobs.cancel(jobs.active()[0].id)
            if cancel():
                raise InterruptedError("Native observation was cancelled.")
        if pid not in {owner.pid, observer.barrier.read(0)["pid"]}:
            return (str(Path(windows_directory()) / "System32/conhost.exe"),)
        return fake_paths(observer)
    monkeypatch.setattr(WindowsTrainingJob, "module_paths", paths)
    if fault == "deadline":
        monkeypatch.setattr(observer, "poll", lambda *args: None)
        plan = replace(plan, timeout_seconds=.3)
    if fault == "early_exit":
        plan = replace(plan, command=(sys.executable, "-I", "-S", "-c", "pass"))
    if fault == "changed_reply":
        original = observer.finish
        def corrupt(plan):
            observer.barrier.mapping[protocol.SLOT + 4] = ord('x')
            return original(plan)
        monkeypatch.setattr(observer, "finish", corrupt)
    try:
        result = service.execute(plan, plan.fingerprint, jobs, running_observer=observer)
        assert result.tree_stopped and not jobs.active(), result
        rows, _ = TrainingRunJournal(plan.destination).read()
        assert not (Path(plan.root) / ".trainer-active.json").exists()
        if fault == "success":
            assert result.status == "exited_unverified", result.message
            assert calls
            assert rows[-1]["details"]["native_observation_sha256"] == native.sha(observer.receipt)
            assert (plan.destination / "work/received.sha").read_text() == native.sha(observer.receipt)
            summary = observer.receipt["observation"]
            assert summary["module_count"] == 3 * (summary["process_count"] - summary["console_host_count"]) + summary["console_host_count"]
            assert summary["outside_selected_count"] == summary["process_count"]
            raw = (plan.destination / "native-observation.json").read_bytes()
            assert b"external-synthetic-secret" not in raw and str(Path(plan.root).parent).encode() not in raw
        else:
            assert result.status == ("cancelled" if fault == "cancel" else "failed"), result.message
            assert "native_observation_sha256" not in rows[-1]["details"]
            assert "synthetic private error" not in json.dumps(rows)
    finally:
        jobs.shutdown()


def test_real_owned_module_api_never_opens_an_unrelated_process(tmp_path):
    signal = tmp_path / "ready.txt"
    owner = WindowsTrainingJob("Local\\CollectiGen.Test." + uuid4().hex)
    try:
        owner.spawn_suspended((sys.executable, "-I", "-S", "-c",
            f"import os,time; from pathlib import Path; Path({str(signal)!r}).write_text(str(os.getpid())); time.sleep(15)"),
            str(tmp_path), TrainingProcessService._environment(tmp_path))
        owner.resume()
        deadline = time.monotonic() + 6
        while not signal.exists() and time.monotonic() < deadline:
            time.sleep(.01)
        assert signal.exists()
        pid = int(signal.read_text())
        assert pid in owner.process_ids()
        paths = owner.module_paths(pid)
        assert len(paths) > 1 and all(Path(path).is_absolute() for path in paths)
        with pytest.raises(OSError, match="owned process"):
            owner.module_paths(os.getpid())
    finally:
        owner.terminate()
        assert TrainingProcessService._wait_stopped(owner)
        owner.close()


@pytest.mark.parametrize("fault", ["overflow", "unaligned", "path_truncated", "path_failed", "duplicate", "changed", "cancel", "case_alias", "main_mismatch"])
def test_native_api_bounds_and_main_executable_identity(fault):
    closed, snapshots = [], []
    def modules(process, buffer, size, needed, flags):
        snapshots.append(1)
        C.cast(needed, C.POINTER(W.DWORD))[0] = 4097 * C.sizeof(W.HMODULE) if fault == "overflow" else 3 if fault == "unaligned" else 2 * C.sizeof(W.HMODULE)
        buffer[0], buffer[1] = 1, 1 if fault == "duplicate" else 2
        return True
    def filename(process, module, buffer, size):
        buffer.value = "C:\\generated\\" + ("changed" if fault == "changed" and len(snapshots) == 2 else str(module)) + ".dll"
        if module is None and fault == "case_alias":
            buffer.value = "C:/GENERATED/1.DLL"
        return size if fault == "path_truncated" else 0 if fault == "path_failed" else len(buffer.value)
    def in_job(process, job, value):
        C.cast(value, C.POINTER(W.BOOL))[0] = True
        return True
    owner = object.__new__(WindowsTrainingJob)
    owner.handle = 1
    owner.process_ids = lambda: {11}
    owner.api = SimpleNamespace(OpenProcess=lambda *args: 17, IsProcessInJob=in_job,
        WaitForSingleObject=lambda *args: 258, K32EnumProcessModulesEx=modules,
        K32GetModuleFileNameExW=filename, CloseHandle=closed.append)
    if fault == "case_alias":
        assert owner.module_paths(11) == ("C:\\generated\\1.dll", "C:\\generated\\2.dll")
    else:
        with pytest.raises((OSError, InterruptedError)):
            owner.module_paths(11, lambda: fault == "cancel")
    assert closed == [17]


@pytest.mark.parametrize("fault", ["schema", "nonce", "request", "ready", "plan", "observation", "extra", "preexisting", "missing", "oversize"])
def test_child_rejects_stale_incomplete_or_missing_acknowledgement(fault):
    nonce = uuid4().hex
    name = "Local\\CollectiGen.Native." + nonce
    ready = {"schema_version": 1, "phase": "parser_ready", "nonce": nonce,
             "request_sha256": "a" * 64, "pid": 11, "checks_sha256": "c" * 64}
    outcomes = []
    def child():
        try:
            outcomes.append(protocol.wait_for_observation(name, ready, timeout=.5))
        except (ValueError, OSError):
            outcomes.append("held")
    with protocol.Barrier(name, create=True) as barrier:
        if fault == "preexisting":
            barrier.write(1, {"schema_version": 1})
        thread = threading.Thread(target=child)
        thread.start()
        if fault != "preexisting":
            deadline = time.monotonic() + 2
            while barrier.read(0) is None and time.monotonic() < deadline:
                time.sleep(.01)
            assert barrier.read(0) == ready
            ack = {"schema_version": 1, "nonce": nonce, "request_sha256": "a" * 64,
                "ready_sha256": native.sha(ready), "process_fingerprint": "b" * 64, "observation_sha256": "d" * 64}
            ack.update({"schema": {"schema_version": True}, "nonce": {"nonce": "0" * 32},
                "request": {"request_sha256": "0" * 64}, "ready": {"ready_sha256": "0" * 64},
                "plan": {"process_fingerprint": "bad"}, "observation": {"observation_sha256": False},
                "extra": {"secret": "synthetic"}}.get(fault, {}))
            if fault == "oversize":
                barrier.mapping[protocol.SLOT:protocol.SLOT + 4] = (1025).to_bytes(4, "little")
                barrier.api.SetEvent(barrier.events[1])
            elif fault != "missing":
                barrier.write(1, ack)
        thread.join(2)
        assert not thread.is_alive() and outcomes == ["held"]


def test_bound_native_artifact_is_independently_validated(observation):
    _, plan, observer = observation
    plan.destination.mkdir()
    checks = {"synthetic": True}
    ready = {**ready_for(observer), "checks_sha256": native.sha(checks)}
    observer.barrier.write(0, ready)
    owner = SimpleNamespace(pid=11, poll=lambda: None, process_ids=lambda: {11}, module_paths=lambda *args: fake_paths(observer))
    observer.poll(plan, owner, lambda: False)
    path = plan.destination / "native-observation.json"
    original = path.read_bytes()
    expected_hash = native.sha(observer.receipt)
    assert native.verify_observation(plan, observer.request, checks, expected_hash) == observer.receipt["observation"]
    changes = [{"schema_version": True}, {"nonce": "0" * 32}, {"checks_sha256": "0" * 64},
               {"process_fingerprint": "0" * 64}, {"request_sha256": "0" * 64}, {"extra": "synthetic"}]
    for changed in changes:
        value = {**observer.receipt, **changed}
        path.write_bytes(protocol.canonical(value))
        with pytest.raises(ValueError):
            native.verify_observation(plan, observer.request, checks, native.sha(value))
    for changed in ({"scope": "whole_runtime"}, {"limitations": []}, {"module_count": True},
                    {"console_host_count": 2}, {"selected_counts": {"environment": 0, "python_base": 0}},
                    {"inventory_sha256": {}}, {"selected_identity_sha256": "bad"}):
        value = {**observer.receipt, "observation": {**observer.receipt["observation"], **changed}}
        path.write_bytes(protocol.canonical(value))
        with pytest.raises(ValueError):
            native.verify_observation(plan, observer.request, checks, native.sha(value))
    path.write_bytes(original)
    with pytest.raises(ValueError):
        native.verify_observation(plan, observer.request, checks, "0" * 64)
    with pytest.raises(ValueError):
        native.verify_observation(plan, observer.request, {"stale": True}, expected_hash)


def test_barrier_reuse_and_unsignalled_partial_messages_do_not_gain_authority():
    name = "Local\\CollectiGen.Native." + uuid4().hex
    with protocol.Barrier(name, create=True) as owner:
        with pytest.raises(ValueError):
            protocol.Barrier(name, create=True)
        # Memory writes alone never signal a complete ready message.
        protocol.write_message(owner.mapping, 0, {"schema_version": 1})
        assert owner.read(0) is None
