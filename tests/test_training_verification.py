from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

import pytest

from core.background_jobs import BackgroundJobManager
from core import training_process as process
from core import training_verification as verification
from core.training_process import TrainingProcessService, TrainingRunJournal, ProcessInput
from core.training_process_windows import WindowsTrainingJob


pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows contained verification")
FIXTURE = Path(__file__).with_name("training_process_fixture.py")
REAL_WORKER = verification.WORKER


def wait(predicate, seconds=6):
    deadline = time.monotonic() + seconds
    while not predicate() and time.monotonic() < deadline:
        time.sleep(.01)
    assert predicate()


def start(service, jobs, plan):
    results = []
    thread = threading.Thread(target=lambda: results.append(service.execute(plan, plan.fingerprint, jobs)), daemon=True)
    thread.start()
    return thread, results


@pytest.fixture
def selected(tmp_path):
    root = tmp_path / "owned jobs ü"
    root.mkdir()
    private_input = tmp_path / "generated-private-input.txt"
    private_input.write_bytes(b"synthetic private marker")
    service, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = service.prepare(root, "run", (sys.executable, "-I", "-S", str(FIXTURE), "success"),
        inputs=(FIXTURE, private_input), preview_fingerprint="c" * 64)
    yield service, jobs, plan, private_input
    jobs.shutdown()
    assert not jobs.active()


def blocked_worker(tmp_path, target):
    ready = tmp_path / "helper-ready.txt"
    wrapper = tmp_path / "generated_blocked_verifier.py"
    wrapper.write_text(
        "from pathlib import Path\nimport os, runpy, time\n"
        "original = Path.open\n"
        "def stalled(self, *args, **kwargs):\n"
        f"    if self.absolute() == Path({str(target)!r}):\n"
        f"        with original(Path({str(ready)!r}), 'w') as signal: signal.write(str(os.getpid()))\n"
        "        time.sleep(120)\n"
        "    return original(self, *args, **kwargs)\n"
        "Path.open = stalled\n"
        f"runpy.run_path({str(REAL_WORKER)!r}, run_name='__main__')\n", encoding="utf-8")
    return wrapper, ready


def use_worker_for_phase(monkeypatch, service, wrapper, phase):
    original = service._verify_owned_inputs
    def invoke(plan, owner, current, cancel, deadline):
        monkeypatch.setattr(verification, "WORKER", wrapper if current == phase else REAL_WORKER)
        return original(plan, owner, current, cancel, deadline)
    monkeypatch.setattr(service, "_verify_owned_inputs", invoke)


@pytest.mark.parametrize("phase", verification.PHASES)
@pytest.mark.parametrize("action", ["cancel", "deadline"])
def test_blocked_input_read_cannot_block_controller_or_leak_its_job(selected, tmp_path, monkeypatch, phase, action):
    service, jobs, plan, private_input = selected
    wrapper, ready = blocked_worker(tmp_path, private_input)
    use_worker_for_phase(monkeypatch, service, wrapper, phase)
    if action == "deadline":
        monkeypatch.setattr(process, "VERIFICATION_SECONDS", 1.5)
    began = time.monotonic()
    thread, results = start(service, jobs, plan)
    wait(ready.exists)
    assert WindowsTrainingJob.active_named(plan.owner_name) >= 1
    if action == "cancel":
        jobs.cancel(jobs.active()[0].id)
    thread.join(6)
    assert not thread.is_alive() and len(results) == 1
    result = results[0]
    assert result.status == ("cancelled" if action == "cancel" else "failed"), result
    assert result.tree_stopped and WindowsTrainingJob.active_named(plan.owner_name) == 0
    assert not jobs.active() and time.monotonic() - began < 7
    assert not (Path(plan.root) / process.PENDING_NAME).exists()
    if phase != "after-exit":
        assert not (plan.destination / "work" / "started.pid").exists()
    for path in plan.destination.rglob("*.json"):
        raw = path.read_bytes()
        assert private_input.name.encode() not in raw and b"synthetic private marker" not in raw


@pytest.mark.parametrize("fault", ["schema", "nonce", "phase", "plan", "request", "extra", "oversize", "empty", "truncated", "bad_json", "flood", "crash", "descendant"])
def test_untrusted_helper_evidence_and_descendants_never_allow_launch(selected, tmp_path, monkeypatch, fault):
    service, jobs, plan, _ = selected
    wrapper = tmp_path / "generated_reply.py"
    script = "import json, mmap, sys, os, subprocess\n"
    if fault == "crash":
        script += "os._exit(29)\n"
    elif fault == "flood":
        monkeypatch.setattr(process, "VERIFICATION_SECONDS", 1.5)
        script += "sys.stdout.write('synthetic-private-marker'*65536); sys.stdout.flush()\n"
    elif fault == "descendant":
        script += "subprocess.Popen([sys.executable, '-I', '-S', '-c', 'import time; time.sleep(120)'], creationflags=subprocess.CREATE_NO_WINDOW)\n"
        script += f"import runpy; runpy.run_path({str(REAL_WORKER)!r}, run_name='__main__')\n"
    else:
        script += "with mmap.mmap(-1,int(sys.argv[2]),tagname=sys.argv[1],access=mmap.ACCESS_READ) as mapping: value=json.loads(mapping[:])\n"
        script += "report={key:value[key] for key in ('schema_version','nonce','phase','process_fingerprint')}\n"
        script += "report.update(request_sha256=sys.argv[3],status='verified')\n"
        script += {"schema": "report['schema_version']=True\n", "nonce": "report['nonce']='0'*32\n",
            "phase": "report['phase']='after-exit'\n", "plan": "report['process_fingerprint']='0'*64\n",
            "request": "report['request_sha256']='0'*64\n", "extra": "report['extra']='synthetic-private-marker'\n"}.get(fault, "")
        script += "reply=json.dumps(report,sort_keys=True,separators=(',',':')).encode(); size=len(reply)\n"
        script += {"oversize": "size=4097\n", "empty": "size=0\n", "truncated": "reply=reply[:-1]\n", "bad_json": "reply=b'x'*len(reply)\n"}.get(fault, "")
        script += "with mmap.mmap(-1,int(sys.argv[2])+4+4096,tagname=sys.argv[1],access=mmap.ACCESS_WRITE) as mapping:\n"
        script += "    offset=int(sys.argv[2]); mapping[offset+4:offset+4+len(reply)]=reply; mapping[offset:offset+4]=size.to_bytes(4,'little')\n"
    wrapper.write_text(script, encoding="utf-8")
    monkeypatch.setattr(verification, "WORKER", wrapper)
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "failed" and result.tree_stopped, result
    assert not (plan.destination / "work" / "started.pid").exists()
    assert WindowsTrainingJob.active_named(plan.owner_name) == 0 and not jobs.active()
    assert not list(plan.destination.glob("verification-*.json"))
    assert b"synthetic-private-marker" not in b"".join(p.read_bytes() for p in plan.destination.rglob("*.json"))


def test_success_receipts_bind_each_phase_without_selected_paths(selected):
    service, jobs, plan, private_input = selected
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == "exited_unverified" and result.tree_stopped
    receipts = [json.loads((plan.destination / f"verification-{phase}.json").read_bytes()) for phase in verification.PHASES]
    assert len({row["nonce"] for row in receipts}) == 3
    for row, phase in zip(receipts, verification.PHASES):
        assert row["phase"] == phase and row["status"] == "verified" and row["process_fingerprint"] == plan.fingerprint
        assert private_input.name not in json.dumps(row)
    rows, _ = TrainingRunJournal(plan.destination).read()
    assert rows[-1]["details"]["input_verification_sha256"] == verification.verified_receipt_hashes(plan)
    path = plan.destination / "verification-before-create.json"
    original = path.read_bytes()
    for changed in ({"schema_version": True}, {"phase": "after-exit"}, {"nonce": "a" * 32},
                    {"request_sha256": "0" * 64}, {"status": "held"}, {"extra": True}):
        path.write_bytes(process._bytes({**json.loads(original), **changed}))
        with pytest.raises(process.TrainingProcessError):
            verification.verified_receipt_hashes(plan)
    path.write_bytes(original)
    assert rows[-1]["details"]["input_verification_sha256"] == verification.verified_receipt_hashes(plan)


def test_abrupt_owner_exit_during_verification_kills_helper_and_recovers(selected, tmp_path):
    service, _jobs, plan, private_input = selected
    wrapper, ready = blocked_worker(tmp_path, private_input)
    driver = tmp_path / "generated_crash_owner.py"
    driver.write_text(
        "import os, sys, threading, time\nfrom pathlib import Path\n"
        f"sys.path.insert(0,{str(Path(__file__).resolve().parents[1])!r})\n"
        "from core.training_process import TrainingProcessService\n"
        "from core.background_jobs import BackgroundJobManager\n"
        "from core import training_verification as verification\n"
        f"verification.WORKER=Path({str(wrapper)!r})\n"
        "def crash():\n"
        "    end=time.monotonic()+8\n"
        "    while time.monotonic()<end:\n"
        f"        if Path({str(ready)!r}).exists(): os._exit(23)\n"
        "        time.sleep(.01)\n"
        "    os._exit(24)\n"
        "threading.Thread(target=crash,daemon=True).start()\n"
        "service=TrainingProcessService()\n"
        f"plan=service.prepare({plan.root!r},'crashed',(sys.executable,'-I','-S',{str(FIXTURE)!r},'success'),inputs=({str(FIXTURE)!r},{str(private_input)!r}),preview_fingerprint='c'*64)\n"
        "service.execute(plan,plan.fingerprint,BackgroundJobManager())\n", encoding="utf-8")
    result = subprocess.run([sys.executable, "-I", str(driver)], stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode == 23  # No raw child output is reported.
    destination = Path(plan.root) / "crashed"
    rows, tip = TrainingRunJournal(destination).read()
    assert rows[-1]["state"] == "reserved"
    name = "Local\\CollectiGen.Trainer." + rows[0]["details"]["plan"]["run_id"]
    wait(lambda: WindowsTrainingJob.active_named(name) == 0)
    recovered = service.recover(destination, tip)
    assert recovered.status == "interrupted" and recovered.tree_stopped
    assert not (destination / "work" / "started.pid").exists()
    assert not (Path(plan.root) / process.PENDING_NAME).exists()


def test_unobserved_helper_death_retains_slot_until_exact_recovery(selected, tmp_path, monkeypatch):
    service, jobs, plan, private_input = selected
    wrapper, ready = blocked_worker(tmp_path, private_input)
    monkeypatch.setattr(verification, "WORKER", wrapper)
    monkeypatch.setattr(service, "_wait_stopped", lambda owner, **kwargs: False)
    thread, results = start(service, jobs, plan)
    wait(ready.exists)
    jobs.cancel(jobs.active()[0].id)
    thread.join(6)
    assert not thread.is_alive() and results[0].status == "recovery_required"
    assert not results[0].tree_stopped and jobs.active()
    assert (Path(plan.root) / process.PENDING_NAME).exists()
    wait(lambda: WindowsTrainingJob.active_named(plan.owner_name) == 0)
    recovered = service.recover(plan.destination, results[0].journal_tip)
    assert recovered.tree_stopped and not jobs.active()
