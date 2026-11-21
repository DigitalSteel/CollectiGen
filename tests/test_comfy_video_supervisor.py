"""Synthetic exact tree ownership, replay and retained stop proof."""
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from core import comfy_video_supervisor as supervisor


def contract(tmp_path, command=None):
    value = {"schema": supervisor.SCHEMA, "run_id": "a" * 32, "nonce": "b" * 32,
        "runtime_fingerprint": "c" * 64, "command": command or [sys.executable, "synthetic.py"],
        "cwd": str(tmp_path), "environment": {"PATH": os.environ.get("PATH", "")}, "helper_sha256": "d" * 64}
    supervisor.publish(tmp_path / "supervisor-launch.json", value)
    return value


class FakeOwner:
    pid = 123
    def __init__(self, name):
        self.name, self.count, self.resumed, self.terminated = name, 0, False, False
        self.stdout = BytesIO(b"synthetic log")
    def spawn_suspended(self, command, cwd, environment): self.count = 2
    def resume(self): self.resumed = True
    def active(self): return self.count
    def poll(self): return 0  # Parent exit does not empty descendants.
    def terminate(self): self.terminated = True; self.count = 0
    def close(self): pass


def test_parent_exit_requires_descendant_stop_before_terminal_witness(tmp_path):
    value = contract(tmp_path)
    owned = []
    def backend(name):
        item = FakeOwner(name); owned.append(item); return item
    supervisor.supervise(tmp_path / "supervisor-launch.json", backend=backend)
    evidence = supervisor.terminal_evidence(tmp_path, value)
    assert evidence["tree_empty"] and owned[0].terminated and owned[0].resumed
    with pytest.raises(ValueError, match="never relaunch"):
        supervisor.supervise(tmp_path / "supervisor-launch.json", backend=backend)
    assert len(owned) == 1


def test_missing_or_changed_terminal_is_not_stop_proof(tmp_path):
    value = contract(tmp_path)
    with pytest.raises(FileNotFoundError): supervisor.terminal_evidence(tmp_path, value)
    supervisor.supervise(tmp_path / "supervisor-launch.json", backend=FakeOwner)
    path = tmp_path / "supervisor-terminal.json"
    altered = json.loads(path.read_bytes()); altered["nonce"] = "e" * 32
    path.write_bytes(supervisor.encoded(altered))
    with pytest.raises(ValueError, match="terminal evidence"):
        supervisor.terminal_evidence(tmp_path, value)


def test_existing_stop_or_claim_prevents_any_launch(tmp_path):
    contract(tmp_path)
    (tmp_path / "supervisor.claim").write_text("interrupted", encoding="utf-8")
    with pytest.raises(FileExistsError):
        supervisor.supervise(tmp_path / "supervisor-launch.json", backend=lambda _: pytest.fail("replayed"))


def test_malformed_stop_does_not_become_successful_stop_receipt(tmp_path):
    value = contract(tmp_path)
    class ForeignStop(FakeOwner):
        def resume(self):
            super().resume()
            supervisor.publish(tmp_path / "supervisor-stop.json", {"action": "stop", "nonce": "foreign"})
    with pytest.raises(ValueError, match="stop request"):
        supervisor.supervise(tmp_path / "supervisor-launch.json", backend=ForeignStop)
    assert supervisor.terminal_evidence(tmp_path, value)["reason"] == "failed"


def test_unconfirmed_tree_never_publishes_terminal(tmp_path, monkeypatch):
    contract(tmp_path)
    class Hung(FakeOwner):
        def terminate(self): pass
    ticks = iter([0, 1, 100])
    monkeypatch.setattr(supervisor.time, "monotonic", lambda: next(ticks, 100))
    with pytest.raises(RuntimeError, match="uncertain"):
        supervisor.supervise(tmp_path / "supervisor-launch.json", backend=Hung)
    assert not (tmp_path / "supervisor-terminal.json").exists()


def test_early_exact_stop_closes_empty_owner_without_spawning(tmp_path):
    value = contract(tmp_path)
    supervisor.publish(tmp_path / 'supervisor-stop.json', {
        'action': 'stop', 'nonce': value['nonce'], 'launch_digest': supervisor.digest(value)})
    class Unstarted(FakeOwner):
        pid = None
        def spawn_suspended(self, *args): pytest.fail('early stop cannot launch')
    supervisor.supervise(tmp_path / 'supervisor-launch.json', backend=Unstarted)
    evidence = supervisor.terminal_evidence(tmp_path, value)
    assert evidence['reason'] == 'not_started' and evidence['child_pid'] == 0


@pytest.mark.skipif(os.name != "nt", reason="Windows contained synthetic native qualification")
def test_native_supervisor_survives_controller_exit_and_stops_owned_grandchild(tmp_path):
    """Only fresh 90-second sleepers; no Comfy, models, APIs, network or GPU."""
    import hashlib
    source = Path(supervisor.__file__).parent
    for origin, target in ((source / "comfy_video_supervisor.py", "supervisor.py"),
                           (source / "training_process_windows.py", "windows-owner.py")):
        (tmp_path / target).write_bytes(origin.read_bytes())
    sleeper = tmp_path / "sleeper.py"
    sleeper.write_text("import subprocess,sys,time\nsubprocess.Popen([sys.executable,'-c','import time; time.sleep(90)'])\ntime.sleep(90)\n", encoding="utf-8")
    value = {"schema": supervisor.SCHEMA, "run_id": __import__('uuid').uuid4().hex,
        "nonce": __import__('uuid').uuid4().hex, "runtime_fingerprint": "c" * 64,
        "command": [sys.executable, "-I", str(sleeper)], "cwd": str(tmp_path),
        "environment": {k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP"}},
        "helper_sha256": hashlib.sha256((tmp_path / "windows-owner.py").read_bytes()).hexdigest()}
    launch = tmp_path / "supervisor-launch.json"
    supervisor.publish(launch, value)
    # The short controller exits independently while its new supervisor remains.
    controller = tmp_path / "controller.py"
    controller.write_text("import subprocess,sys\nsubprocess.Popen([sys.executable,'-I',sys.argv[1],sys.argv[2],sys.argv[3],'30'], creationflags=0x08000000)\n", encoding="utf-8")
    log = tmp_path / "synthetic-native.log"
    with log.open("wb") as output:
        subprocess.run([sys.executable, "-I", str(controller), str(tmp_path / "supervisor.py"), str(launch), supervisor.digest(value)],
            cwd=tmp_path, stdout=output, stderr=subprocess.STDOUT, timeout=10, check=True,
            creationflags=subprocess.CREATE_NO_WINDOW)
    deadline = time.monotonic() + 40
    try:
        while not (tmp_path / "supervisor-started.json").exists():
            if time.monotonic() >= deadline: pytest.fail("Synthetic supervisor did not publish contained startup")
            time.sleep(.05)
        from core.training_process_windows import WindowsTrainingJob
        while WindowsTrainingJob.active_named("Local\\CollectiGen.Comfy." + value["run_id"]) < 2:
            if time.monotonic() >= deadline: pytest.fail("Synthetic root did not create its contained grandchild")
            time.sleep(.05)
        supervisor.publish(tmp_path / "supervisor-stop.json", {
            "action": "stop", "nonce": value["nonce"], "launch_digest": supervisor.digest(value)})
        while not (tmp_path / "supervisor-terminal.json").exists():
            if time.monotonic() >= deadline: pytest.fail("Synthetic contained stop did not complete")
            time.sleep(.05)
        evidence = supervisor.terminal_evidence(tmp_path, value)
        assert evidence["tree_empty"] and evidence["reason"] == "stopped"
        assert WindowsTrainingJob.active_named("Local\\CollectiGen.Comfy." + value["run_id"]) == 0
    finally:
        # No broad process termination. Even a failed assertion leaves the fresh
        # exact supervisor stop request and its independent 30-second deadline.
        stop = tmp_path / "supervisor-stop.json"
        if not stop.exists():
            supervisor.publish(stop, {"action": "stop", "nonce": value["nonce"], "launch_digest": supervisor.digest(value)})
