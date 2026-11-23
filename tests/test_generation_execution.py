from copy import deepcopy
import base64
import io
import json
from pathlib import Path
import stat
from types import SimpleNamespace

import pytest
from PIL import Image

from core.generation_execution import GenerationExecutionService, digest
from core.generation_transport import local_endpoint, strict_json


class ImmediateJobs:
    def __init__(self, cancel=False):
        self.cancel = cancel
    def submit(self, name, worker, **kwargs):
        assert kwargs["resource"] == "gpu" and kwargs["recover_on_shutdown"]
        assert kwargs["reclaim_ai_runtime"]
        job = SimpleNamespace(cancel_requested=self.cancel, update=lambda *a: None)
        job.result = worker(job)
        return job


def test_history_stops_collecting_after_first_excess_receipt(tmp_path, monkeypatch):
    service = GenerationExecutionService(tmp_path, ImmediateJobs())

    def matching_receipts(_root, pattern):
        assert pattern == "gen-*/receipt.json"
        for index in range(1001):
            yield tmp_path / f"gen-{index:032x}" / "receipt.json"
        pytest.fail("History continued collecting after its first excess receipt")

    monkeypatch.setattr(Path, "glob", matching_receipts)
    with pytest.raises(ValueError, match="Generation history exceeds this bounded view"):
        service.history()


@pytest.mark.parametrize("redirect_job_folder", [True, False])
def test_history_refuses_redirects_before_counting_receipt_bytes(tmp_path, monkeypatch, redirect_job_folder):
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    folder = tmp_path / ("gen-" + "a" * 32)
    receipt = folder / "receipt.json"
    redirected = folder if redirect_job_folder else receipt
    original_stat = Path.stat

    def guarded_stat(path, *, follow_symlinks=True):
        if path == redirected:
            assert not follow_symlinks
            return SimpleNamespace(st_mode=stat.S_IFLNK)
        if path == receipt:
            pytest.fail("Receipt metadata must not be read through a redirected folder")
        return original_stat(path, follow_symlinks=follow_symlinks)

    monkeypatch.setattr(Path, "glob", lambda *_args: iter([receipt]))
    monkeypatch.setattr(Path, "stat", guarded_stat)
    with pytest.raises(RuntimeError, match="redirected source path"):
        service.history()


def test_history_refuses_receipt_growth_after_size_check(tmp_path, monkeypatch):
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    job = "gen-" + "a" * 32
    folder = tmp_path / job
    folder.mkdir()
    receipt = folder / "receipt.json"
    receipt.write_bytes(b"{}")
    original = service._read

    def grow_then_read(job_id, **kwargs):
        receipt.write_bytes(b'{"grew": true}')
        return original(job_id, **kwargs)

    monkeypatch.setattr(service, "_read", grow_then_read)
    with pytest.raises(ValueError, match="exceeds the requested byte limit"):
        service.history()


def prepared():
    result = {"plan": {"goal": "simple test"}, "request": {},
              "payload": {"prompt": "synthetic cube", "negativeprompt": "", "model": "fixture.safetensors",
                          "width": 64, "height": 64, "seed": 12, "steps": 2, "cfgscale": 1.0,
                          "sampler": "euler", "scheduler": "normal"},
              "binding": {"resource_id": "sha256:" + "a" * 64, "tensor_sha256": "b" * 64},
              "capabilities": {"version": "fixture-v1"}}
    result["fingerprint"] = digest(result)
    return result


class FakeAdapter:
    def __init__(self, *, mismatch=False, drop=False, discard=False, missing=False, tensor_hash="b" * 64):
        self.transport = self
        self.mismatch, self.drop, self.discard, self.missing = mismatch, drop, discard, missing
        self.tensor_hash = tensor_hash
        self.calls = 0
    def revalidate(self, prepared):
        return {"session_id": "synthetic-session"}
    def events(self, payload, **kwargs):
        self.calls += 1
        if self.missing: return
        out = io.BytesIO(); Image.new("RGB", (payload["width"], payload["height"])).save(out, format="PNG")
        params = {k: v for k, v in payload.items() if k not in {"session_id", "extra_metadata"}}
        if self.mismatch: params["seed"] += 1
        yield {"image": "data:image/png;base64," + base64.b64encode(out.getvalue()).decode(),
               "metadata": json.dumps({"sui_image_params": params, "sui_extra_data": payload["extra_metadata"],
                   "sui_models":[{"param":"model","name":params['model'],'hash':'0x'+self.tensor_hash}]}),
               "batch_index": "0"}
        if self.drop: raise ConnectionError("simulated lost response")
        if self.discard: yield {"discard_indices": [0]}
        else: yield {"discard_indices": []}


def test_generator_progress_stays_measured_between_backend_events(tmp_path):
    from core.background_jobs import JobProgress

    progress = JobProgress("synthetic", "Generate image")

    class ProgressJobs(ImmediateJobs):
        def submit(self, _name, worker, **_options):
            progress.result = worker(progress)
            return progress

    class ProgressAdapter(FakeAdapter):
        def events(self, payload, **callbacks):
            report_wait = callbacks["progress"]
            report_wait("Waiting for the local generator")
            assert (progress.current, progress.total) == (0, 0)
            for invalid in (None, {}, {"overall_percent": True}, {"overall_percent": 3}):
                yield {"gen_progress": invalid}
                assert progress.total == 0
            yield {"gen_progress": {"overall_percent": 0.25}}
            assert (progress.current, progress.total) == (25, 100)
            report_wait("Waiting for the local generator")
            assert (progress.current, progress.total) == (25, 100)
            yield {"gen_progress": {"overall_percent": 0.75}}
            report_wait("Waiting for the local generator")
            assert (progress.current, progress.total, progress.message) == (
                75, 100, "Local generator progress",
            )
            yield from super().events(payload, **callbacks)

    service = GenerationExecutionService(tmp_path / "jobs", ProgressJobs())
    result = service.submit(ProgressAdapter(), prepared(), confirmed=True).result
    assert result["state"] == "verified" and len(result["outputs"]) == 1


@pytest.mark.parametrize("confirmation", [False, None, 1, "false"])
def test_generation_submission_requires_exact_confirmation(tmp_path, confirmation):
    root = tmp_path / "jobs"
    service = GenerationExecutionService(root, ImmediateJobs())
    adapter = FakeAdapter()
    with pytest.raises(ValueError, match="Explicit reviewed generation submission"):
        service.submit(adapter, prepared(), confirmed=confirmation)
    assert adapter.calls == 0
    assert not root.exists()


def test_verified_generation_preserves_raw_never_confirms_prompt_and_deduplicates(tmp_path):
    from core.image_record import ImageRecord
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    adapter = FakeAdapter()
    result = service.submit(adapter, prepared(), confirmed=True).result
    assert result["state"] == "verified"
    record = ImageRecord(result["outputs"][0]["path"])
    assert not record.annotation.sdxl_tags and not record.annotation.plain_language
    assert record.annotation.review_status == "needs_review"
    assert "synthetic cube" in record.annotation.generation_records[0].raw
    with pytest.raises(ValueError, match="already exists"):
        service.submit(adapter, prepared(), confirmed=True)
    assert adapter.calls == 1
    assert service.recover(result["job_id"])["state"] == "verified"


def test_verified_remix_retains_exact_source_lineage(tmp_path):
    from core.image_record import ImageRecord
    reviewed = prepared()
    sha = "c" * 64
    reviewed["source_image"] = {"sha256": sha, "size": 10, "task": "remix"}
    reviewed["payload"]["initimage"] = "data:image/png;base64,c3ludGhldGlj"
    reviewed["payload"]["initimagecreativity"] = 0.6
    reviewed["fingerprint"] = digest({key: value for key, value in reviewed.items() if key != "fingerprint"})
    result = GenerationExecutionService(tmp_path, ImmediateJobs()).submit(
        FakeAdapter(), reviewed, confirmed=True).result
    assert result["state"] == "verified"
    annotation = ImageRecord(result["outputs"][0]["path"]).annotation
    assert annotation.source["source_image_sha256"] == sha
    assert annotation.generation_records[0].extra_fields["collectigen_execution"]["source_image_sha256"] == sha


@pytest.mark.parametrize("option", ["mismatch", "drop", "discard", "missing"])
def test_failure_never_auto_retries_or_accepts_unverified_outputs(tmp_path, option):
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    adapter = FakeAdapter(**{option: True})
    with pytest.raises((ValueError, ConnectionError)):
        service.submit(adapter, prepared(), confirmed=True)
    receipt = service.history()[0]
    assert receipt["state"] == "outcome_unknown" and not receipt["outputs"]
    if option in {"drop", "discard", "missing"}:
        assert service.recover(receipt["job_id"])["state"] == "outcome_unknown"
    assert adapter.calls == 1


def test_explicit_submission_and_immutable_review_guards(tmp_path):
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    with pytest.raises(ValueError, match="Explicit"):
        service.submit(FakeAdapter(), prepared())
    changed = prepared(); changed["payload"]["seed"] = 99
    with pytest.raises(ValueError, match="changed"):
        service.submit(FakeAdapter(), changed, confirmed=True)
    assert service.history() == []


def test_cancel_before_start_never_submits(tmp_path):
    adapter = FakeAdapter()
    result = GenerationExecutionService(tmp_path, ImmediateJobs(True)).submit(adapter, prepared(), confirmed=True).result
    assert result["state"] == "cancelled" and adapter.calls == 0
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    assert service.submit(adapter, prepared(), confirmed=True).result["state"] == "verified"


def test_output_mutation_blocks_recovery_and_outcome(tmp_path):
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    result = service.submit(FakeAdapter(), prepared(), confirmed=True).result
    Path(result["outputs"][0]["path"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        service.recover(result["job_id"])
    with pytest.raises(ValueError, match="changed"):
        service.record_outcome(result["job_id"], "useful", "reason", ingest_identity={})


@pytest.mark.parametrize("changed", ["image", "sidecar", "receipt"])
def test_ingest_handoff_rechecks_retained_receipt_and_files(tmp_path, changed):
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    result = service.submit(FakeAdapter(), prepared(), confirmed=True).result
    source = Path(result["outputs"][0]["path"])
    receipt_digest = digest(result)
    receiver = GenerationExecutionService(tmp_path, None)
    assert receiver.review_verified_result(result["job_id"], receipt_digest) == result
    assert service.verified_output_paths(result) == [str(source)]
    if changed == "receipt":
        replaced = deepcopy(result)
        replaced["state"] = "outcome_unknown"
        service._write(replaced)
    else:
        target = source if changed == "image" else source.with_suffix(".tags.json")
        target.write_bytes(b"externally changed")
    with pytest.raises(ValueError, match="changed"):
        service.verified_output_paths(result)
    with pytest.raises(ValueError, match="changed"):
        receiver.review_verified_result(result["job_id"], receipt_digest)


def test_ingest_handoff_refuses_receipt_growth_at_open(tmp_path, monkeypatch):
    import os
    from core import generation_execution

    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    result = service.submit(FakeAdapter(), prepared(), confirmed=True).result
    receipt_path = service._path(result["job_id"]) / "receipt.json"
    original = receipt_path.read_bytes()
    monkeypatch.setattr(generation_execution, "_MAX_RECEIPT_BYTES", len(original) + 1)
    open_descriptor = os.open

    def grow_then_open(path, flags, *args, **kwargs):
        if Path(path) == receipt_path:
            with receipt_path.open("ab") as handle:
                handle.write(b"  ")
        return open_descriptor(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", grow_then_open)
    with pytest.raises(ValueError, match="byte limit"):
        service.verified_output_paths(result)
    assert receipt_path.read_bytes() == original + b"  "


def test_ingest_handoff_refuses_result_changed_while_reading_sidecar(tmp_path, monkeypatch):
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    result = service.submit(FakeAdapter(), prepared(), confirmed=True).result
    image = Path(result["outputs"][0]["path"])
    sidecar = image.with_suffix(".tags.json")
    open_file = Path.open

    def change_image_when_reading_sidecar(path, *args, **kwargs):
        if path == sidecar:
            image.write_bytes(b"replaced during sidecar verification")
        return open_file(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", change_image_when_reading_sidecar)
    with pytest.raises(ValueError, match="changed during verification"):
        service.verified_output_paths(result)


@pytest.mark.parametrize("changed", ["image", "sidecar"])
def test_dialog_keeps_changed_generation_result_out_of_ingest(tmp_path, changed, monkeypatch):
    import time
    from PySide6.QtWidgets import QApplication
    from core.background_jobs import BackgroundJobManager
    from qt_app.generation_dialog import GenerationDialog

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    result = GenerationExecutionService(tmp_path, ImmediateJobs()).submit(
        FakeAdapter(), prepared(), confirmed=True).result
    source = Path(result["outputs"][0]["path"])
    target = source if changed == "image" else source.with_suffix(".tags.json")
    target.write_bytes(b"externally changed")
    jobs = BackgroundJobManager()
    dialog = GenerationDialog(jobs, storage_root=tmp_path)
    received = []
    dialog.ingest_requested.connect(received.append)
    try:
        dialog.show()
        dialog.receive_receipt(result)
        dialog.tabs.setCurrentIndex(dialog._results_tab_index)
        dialog.send_verified_to_ingest()
        assert not dialog.ingest_button.isEnabled()
        deadline = time.monotonic() + 5
        while dialog._pending and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.005)
        assert not dialog._pending
        assert not received and dialog.isVisible()
        assert dialog.result_notice.isVisible()
        assert "verified output changed" in dialog.result_notice.text()
        assert not dialog.ingest_button.isEnabled()
        assert dialog._ingest_issue
        assert dialog.receipt == result
    finally:
        jobs.shutdown(wait=True, timeout=5)
        dialog.close()
        app.processEvents()


def test_observation_is_scoped_and_only_after_matching_ingest_lineage(tmp_path):
    from core.edit_service import MoveHistoryService

    service = GenerationExecutionService(tmp_path / "jobs", ImmediateJobs())
    result = service.submit(FakeAdapter(), prepared(), confirmed=True).result
    source = Path(result["outputs"][0]["path"])
    ingest = tmp_path / "ingest"; ingest.mkdir()
    moves = MoveHistoryService(tmp_path / "move-history.json")
    moves.copy(source, ingest, reason="Add Images: Copy to Ingest", collision_policy="error")
    destination = ingest / source.name
    sidecar = destination.with_suffix(".tags.json")
    before = sidecar.read_bytes()
    sidecar.unlink()
    with pytest.raises(ValueError, match="lineage"):
        service.record_outcome(result["job_id"], "mixed", "not enough",
                               ingest_identity={"path": str(destination)}, ingest_history=moves)
    sidecar.write_bytes(before)
    with pytest.raises(ValueError, match="transfer history"):
        service.record_outcome(result["job_id"], "mixed", "not enough",
                               ingest_identity={"path": str(destination)})
    observation = service.record_outcome(result["job_id"], "mixed", "shape useful; lighting failed",
                                         ingest_identity={"path": str(destination)}, ingest_history=moves)
    assert observation["authority"] == "reviewed_generation_observation"
    assert destination.with_suffix(".tags.json").read_bytes() == before
    assert service.guidance(resource_id="sha256:" + "a" * 64, adapter_version="fixture-v1", goal="simple test")["sample_size"] == 1
    assert service.guidance(resource_id="sha256:" + "a" * 64, adapter_version="fixture-v2", goal="simple test")["sample_size"] == 0
    service.record_outcome(result["job_id"], "useful", "updated review",
                           ingest_identity={"path": str(destination)}, ingest_history=moves)
    assert service.guidance(resource_id="sha256:" + "a" * 64, adapter_version="fixture-v1", goal="simple test")["sample_size"] == 1
    changed = json.loads(sidecar.read_text(encoding="utf-8"))
    changed["source"]["request_fingerprint"] = "different"
    sidecar.write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(ValueError, match="lineage"):
        service.record_outcome(result["job_id"], "useful", "forged",
                               ingest_identity={"path": str(destination)}, ingest_history=moves)


@pytest.mark.parametrize("candidate_kind", ["retained", "generation_store_copy", "hardlink_alias"])
def test_outcome_refuses_retained_generation_files_without_ingest_transfer(tmp_path, candidate_kind):
    import os
    import shutil

    service = GenerationExecutionService(tmp_path / "generation", ImmediateJobs())
    result = service.submit(FakeAdapter(), prepared(), confirmed=True).result
    retained = Path(result["outputs"][0]["path"])
    if candidate_kind == "retained":
        candidate = retained
    elif candidate_kind == "generation_store_copy":
        candidate = service.root / "copied-result.png"
        shutil.copy2(retained, candidate)
        shutil.copy2(retained.with_suffix(".tags.json"), candidate.with_suffix(".tags.json"))
    else:
        candidate = tmp_path / "hardlink-result.png"
        try:
            os.link(retained, candidate)
        except OSError as exc:
            pytest.skip(f"Hard links unavailable in the synthetic test folder: {exc}")
        shutil.copy2(retained.with_suffix(".tags.json"), candidate.with_suffix(".tags.json"))
    with pytest.raises(ValueError, match="not Ingested results"):
        service.record_outcome(result["job_id"], "useful", "Synthetic review",
                               ingest_identity={"path": str(candidate)})
    assert not service.history()[0].get("observations")


def test_outcome_requires_current_exact_normal_ingest_transfer(tmp_path):
    import shutil
    from core.edit_service import MoveHistoryService

    service = GenerationExecutionService(tmp_path / "generation", ImmediateJobs())
    result = service.submit(FakeAdapter(), prepared(), confirmed=True).result
    source = Path(result["outputs"][0]["path"])
    moves = MoveHistoryService(tmp_path / "move-history.json")

    untracked = tmp_path / "untracked"; untracked.mkdir()
    shutil.copy2(source, untracked / source.name)
    shutil.copy2(source.with_suffix(".tags.json"), untracked / source.with_suffix(".tags.json").name)
    with pytest.raises(ValueError, match="exact completed normal Ingest transfer"):
        service.record_outcome(result["job_id"], "useful", "Synthetic review",
            ingest_identity={"path": str(untracked / source.name)}, ingest_history=moves)

    clone = tmp_path / "clone" / source.name; clone.parent.mkdir()
    shutil.copy2(source, clone)
    shutil.copy2(source.with_suffix(".tags.json"), clone.with_suffix(".tags.json"))
    wrong_source = tmp_path / "wrong-source"; wrong_source.mkdir()
    moves.copy(clone, wrong_source, reason="Add Images: Copy to Ingest", collision_policy="error")
    with pytest.raises(ValueError, match="exact completed normal Ingest transfer"):
        service.record_outcome(result["job_id"], "useful", "Synthetic review",
            ingest_identity={"path": str(wrong_source / source.name)}, ingest_history=moves)

    wrong_reason = tmp_path / "wrong-reason"; wrong_reason.mkdir()
    moves.copy(source, wrong_reason, reason="Manual synthetic copy", collision_policy="error")
    with pytest.raises(ValueError, match="exact completed normal Ingest transfer"):
        service.record_outcome(result["job_id"], "useful", "Synthetic review",
            ingest_identity={"path": str(wrong_reason / source.name)}, ingest_history=moves)

    undone = tmp_path / "undone"; undone.mkdir()
    undo_moves = MoveHistoryService(tmp_path / "undo-history.json")
    undo_moves.copy(source, undone, reason="Add Images: Copy to Ingest", collision_policy="error")
    undo_moves.undo_last()
    shutil.copy2(source, undone / source.name)
    shutil.copy2(source.with_suffix(".tags.json"), undone / source.with_suffix(".tags.json").name)
    with pytest.raises(ValueError, match="exact completed normal Ingest transfer"):
        service.record_outcome(result["job_id"], "useful", "Synthetic review",
            ingest_identity={"path": str(undone / source.name)}, ingest_history=undo_moves)
    assert not service.history()[0].get("observations")


@pytest.mark.parametrize("endpoint", ["https://example.com", "http://192.168.1.3:1", "http://127.0.0.1@localhost",
                                     "http://127.0.0.1:7801/private", "http://127.0.0.1?token=secret"])
def test_remote_credentials_and_redirect_paths_rejected(endpoint):
    with pytest.raises(ValueError): local_endpoint(endpoint)


def test_loopback_normalized_and_strict_json():
    assert local_endpoint("http://localhost:7801/") == "http://127.0.0.1:7801"
    with pytest.raises(ValueError): strict_json('{"a":1,"a":2}')
    with pytest.raises(ValueError): strict_json('{"a":NaN}')


def test_oversized_receipt_rejected_before_creating_claim(tmp_path):
    request = prepared(); request['large'] = 'x' * (8 * 1024 * 1024)
    request.pop('fingerprint'); request['fingerprint'] = digest(request)
    with pytest.raises(ValueError, match='limits'):
        GenerationExecutionService(tmp_path, ImmediateJobs()).submit(FakeAdapter(), request, confirmed=True)
    assert list(tmp_path.iterdir()) == []


def test_websocket_fragment_ping_and_masked_client(monkeypatch):
    import hashlib
    from core import generation_transport as transport
    class Socket:
        def __init__(self): self.buffer = b''; self.sent = []; self.closed = False
        def sendall(self, data):
            self.sent.append(data)
            if data.startswith(b'GET'):
                key = data.split(b'Sec-WebSocket-Key: ')[1].split(b'\r\n')[0]
                accept = base64.b64encode(hashlib.sha1(key + b'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest())
                self.buffer = b'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nSec-WebSocket-Accept: ' + accept + b'\r\n\r\n'
                self.buffer += b'\x01\x05{"ok"' + b'\x89\x01p' + b'\x80\x06:true}' + b'\x88\x02\x03\xe8'
        def recv(self, count):
            out, self.buffer = self.buffer[:count], self.buffer[count:]; return out
        def close(self): self.closed = True
    sock = Socket()
    monkeypatch.setattr(transport.socket, 'create_connection', lambda *a, **k: sock)
    monkeypatch.setattr(transport.select, 'select', lambda *a: ([sock], [], []))
    events = list(transport.LocalTransport('http://127.0.0.1:7801').events({'test':'x'*130},
                  cancelled=lambda:False, interrupt=lambda:None, progress=lambda _:None))
    assert events == [{'ok': True}] and sock.closed
    assert sock.sent[1][1] & 0x80  # Client frames must be masked.
    assert any(frame[0] == 0x8a for frame in sock.sent[2:])  # Ping answered with masked pong.


@pytest.fixture
def adapter_contract(tmp_path):
    from core.generation_execution import SwarmLocalAdapter, _tensor_hash
    from core.generation_planning import GenerationPlan
    from core.model_resource_registry import ModelResourceRegistry
    model_path = tmp_path/'model.safetensors'
    header = json.dumps({'weight':{'dtype':'F32','shape':[1],'data_offsets':[0,4]}}).encode()
    model_path.write_bytes(len(header).to_bytes(8,'little')+header+b'\x00'*4)
    class ContractTransport:
        endpoint = 'http://127.0.0.1:7801'
        family = 'sdxl'
        def post(self, route, payload):
            if route == 'GetNewSession': return {'session_id':'s','version':'v1','server_id':'server'}
            if route == 'GetCurrentStatus': return {'backend_status':{'status':'running'}}
            if route == 'ListBackends': return {'0':{'id':'0','type':'comfyui_selfstart','enabled':True,'status':'running'}}
            if route == 'DescribeModel': return {'model':{'name':'model.safetensors','local':True,'compat_class':self.family,
                'is_supported_model_format':True,'hash_sha256':_tensor_hash(model_path)}}
            if route == 'ListModels': return {'folders': [], 'files': [{'name': 'model.safetensors', 'local': True,
                'compat_class': self.family, 'is_supported_model_format': True, 'hash_sha256': _tensor_hash(model_path)}]}
            if route == 'ListT2IParams':
                return {'list':[{'id':key,'values':['euler'] if key=='sampler' else ['normal']} for key in
                    ('prompt','negativeprompt','model','width','height','seed','steps','cfgscale','sampler','scheduler','donotsave','exactbackendid','automaticvae','initimage','initimagecreativity','maskimage')]}
            raise AssertionError(route)
    adapter = SwarmLocalAdapter(ContractTransport.endpoint, transport=ContractTransport()); adapter.probe()
    registry = ModelResourceRegistry(tmp_path/'registry.json')
    binding = adapter.bind_model('model.safetensors', model_path, registry)
    plan = GenerationPlan.create(None, goal='test').revise({'positive_prompt':'blue cube', 'model':'model.safetensors',
        'model_hash':binding['resource_id'].removeprefix('sha256:'), 'width':64,'height':64,'seed':4,'steps':2,
        'cfg_scale':1.0,'sampler':'euler','scheduler':'normal',
        'safety_policy':{'policy_version':1,'state':'allowed','reviewed':True}})
    return adapter, registry, binding, plan


def test_prepare_rejects_protected_checkpoint_before_registry_resolution(adapter_contract, monkeypatch):
    from core.annotation import GenerationResource

    adapter, registry, binding, plan = adapter_contract
    resource = GenerationResource(role="checkpoint", name=binding["name"],
        hashes={"sha256": binding["resource_id"].removeprefix("sha256:")},
        provenance={"protected": True})
    plan = plan.revise({"resources": [resource.to_dict()]})

    def deny_resolution(*args, **kwargs):
        pytest.fail("A protected checkpoint must not reach registry resolution")

    monkeypatch.setattr(registry, "resolve", deny_resolution)
    with pytest.raises(ValueError, match="explicitly permitted model resources"):
        adapter.prepare(plan, binding, registry)


def test_direct_diffusion_canvas_cannot_exceed_family_base_budget(adapter_contract):
    adapter, registry, binding, plan = adapter_contract
    oversized = plan.revise({'width': 1536, 'height': 1024})
    with pytest.raises(ValueError, match='base canvas exceeds'):
        adapter.prepare(oversized, binding, registry)


def test_reviewed_faithful_final_resize_retains_raw_and_exact_lineage(adapter_contract, tmp_path):
    from core.image_record import ImageRecord
    adapter, registry, binding, base = adapter_contract
    goal = {"schema_id": "collectigen.output-goal.v1", "final_width": 128,
            "final_height": 128, "detail_preference": "faithful"}
    output_plan = {"schema_id": "collectigen.output-plan.v1", "kind": "faithful_resize",
                   "base_width": 64, "base_height": 64, "final_width": 128,
                   "final_height": 128, "filter": "lanczos", "reviewed": True}
    plan = base.revise({"target_context": {"output_goal": goal, "output_plan": output_plan}})
    prepared = adapter.prepare(plan, binding, registry)
    assert prepared["payload"]["width"] == 64
    assert prepared["output_plan"] == output_plan
    assert adapter.revalidate(prepared)["session_id"] == "s"
    service = GenerationExecutionService(tmp_path / "jobs", ImmediateJobs())
    receipt = service.submit(FakeAdapter(tensor_hash=binding["tensor_sha256"]),
        prepared, confirmed=True).result
    output = receipt["outputs"][0]
    assert output["raw_generator_sha256"]
    with Image.open(output["path"]) as image:
        assert image.size == (128, 128)
    with Image.open(Path(output["path"]).parent / "raw-result.png") as image:
        assert image.size == (64, 64)
    gen = ImageRecord(output["path"]).annotation.generation_records[0]
    assert gen.width == 64 and gen.height == 64
    lineage = gen.extra_fields["collectigen_execution"]["final_size"]
    assert lineage == {"plan": output_plan, "raw_generator_sha256": output["raw_generator_sha256"],
                       "final_sha256": output["sha256"]}
    assert service.verified_output_paths(receipt) == [output["path"]]
    (Path(output["path"]).parent / "raw-result.png").write_bytes(b"changed")
    with pytest.raises(ValueError, match="raw generator output changed"):
        service.verified_output_paths(receipt)


def test_output_goal_needs_executable_reviewed_stage(adapter_contract):
    adapter, registry, binding, base = adapter_contract
    goal = {"schema_id": "collectigen.output-goal.v1", "final_width": 128,
            "final_height": 128, "detail_preference": "faithful"}
    plan = base.revise({"target_context": {"output_goal": goal}})
    with pytest.raises(ValueError, match="reviewed executable"):
        adapter.prepare(plan, binding, registry)


def test_selected_registry_model_discovers_backend_name_and_checks_expected_identity(adapter_contract):
    adapter, registry, binding, plan = adapter_contract
    found = adapter.discover_registered_model(binding['resource_id'], registry)
    assert found['path'] == binding['path']
    assert [row['name'] for row in found['candidates']] == ['model.safetensors']
    with pytest.raises(ValueError, match='no longer matches'):
        adapter.bind_model('model.safetensors', binding['path'], registry, expected_resource_id='sha256:' + '0' * 64)


@pytest.mark.parametrize('changed', [None, 'tensor', 'weight'])
def test_bound_lora_output_verifies_exact_components_and_preserves_full_identities(adapter_contract, tmp_path, changed):
    from core.annotation import GenerationResource
    from core.generation_execution import _tensor_hash
    from core.image_record import ImageRecord
    adapter, registry, main, plan = adapter_contract
    lora_path = tmp_path / 'detail.safetensors'
    header = json.dumps({'weight': {'dtype': 'F32', 'shape': [1], 'data_offsets': [0, 4]}}).encode()
    lora_path.write_bytes(len(header).to_bytes(8, 'little') + header + b'\x01' * 4)
    original_post = adapter.transport.post
    def post(route, payload):
        if route == 'ListT2IParams':
            value = original_post(route, payload)
            value['list'] += [{'id': key} for key in ('loras', 'loraweights', 'loratencweights')]
            return value
        if route == 'DescribeModel' and payload['modelName'] == lora_path.name:
            return {'model': {'name': lora_path.name, 'local': True, 'compat_class': 'sdxl',
                'architecture': '', 'is_supported_model_format': True, 'hash_sha256': _tensor_hash(lora_path)}}
        return original_post(route, payload)
    adapter.transport.post = post
    adapter.probe()
    main = adapter.bind_model(main['name'], main['path'], registry)
    lora = adapter.bind_model(lora_path.name, lora_path, registry, role='lora')
    resources = [GenerationResource(id='main', role='checkpoint', hashes={'sha256':main['resource_id'][7:]}),
        GenerationResource(id='detail', role='lora', hashes={'sha256':lora['resource_id'][7:]},
                           weights={'model':0.5, 'text_encoder':0})]
    plan = plan.revise({'resources':[item.to_dict() for item in resources]})
    reviewed = adapter.prepare(plan, {**main, 'components': {'main':main, 'detail':lora}}, registry)
    assert adapter.revalidate(reviewed)['session_id'] == 's'

    class ComponentResult(FakeAdapter):
        def events(self, payload, **kwargs):
            for event in super().events(payload, **kwargs):
                if 'metadata' in event:
                    data = json.loads(event['metadata'])
                    data['sui_image_params'].update(reviewed['components']['expected_params'])
                    data['sui_models'] = [{'param':row['param'], 'name':row['name'], 'hash':row['tensor_sha256']}
                        for row in reviewed['components']['expected_models']]
                    if changed == 'tensor': data['sui_models'][-1]['hash'] = 'f' * 64
                    if changed == 'weight': data['sui_image_params']['loraweights'] = ['1']
                    event['metadata'] = json.dumps(data)
                yield event
    service = GenerationExecutionService(tmp_path / 'jobs', ImmediateJobs())
    if changed:
        with pytest.raises(ValueError, match='component identities|loraweights'):
            service.submit(ComponentResult(tensor_hash=main['tensor_sha256']), reviewed, confirmed=True)
        assert service.history()[0]['state'] == 'outcome_unknown'
    else:
        result = service.submit(ComponentResult(tensor_hash=main['tensor_sha256']), reviewed, confirmed=True).result
        gen = ImageRecord(result['outputs'][0]['path']).annotation.generation_records[0]
        assert [(r.role, r.hashes['sha256']) for r in gen.resources] == [(r.role, r.hashes['sha256']) for r in resources]


def test_adapter_rebuilds_request_instead_of_trusting_recomputed_checksum(adapter_contract):
    adapter, registry, binding, plan = adapter_contract
    p = adapter.prepare(plan,binding,registry)
    assert adapter.revalidate(p)['session_id'] == 's'
    p['payload']['prompt']='unreviewed change'; p.pop('fingerprint'); p['fingerprint']=digest(p)
    with pytest.raises(ValueError, match='validated neutral plan'):
        adapter.revalidate(p)


def test_revalidate_observes_fresh_vram_without_changing_capability_fingerprint(adapter_contract):
    adapter, registry, binding, plan = adapter_contract
    reviewed = adapter.prepare(plan, binding, registry)
    expected_fingerprint = adapter.capabilities["fingerprint"]
    original_post = adapter.transport.post
    observations = []
    def post(route, payload):
        if route == "GetServerResourceInfo":
            observations.append(payload["session_id"])
            return {"gpus": {"private GPU": {"total_memory": 16 << 30,
                    "used_memory": 6 << 30, "free_memory": 10 << 30}},
                    "private": "must not persist"}
        return original_post(route, payload)
    adapter.transport.post = post
    assert adapter.revalidate(reviewed)["session_id"] == "s"
    assert observations == ["s"]
    assert adapter.capabilities["fingerprint"] == expected_fingerprint
    assert reviewed["fingerprint"] == digest({key: value for key, value in reviewed.items() if key != "fingerprint"})
    assert adapter.resource_observation["available_vram_gib"] == 10.0
    assert "private" not in str(adapter.resource_observation)


def test_passive_completed_cost_observation_is_reusable_only_for_matching_request(adapter_contract, tmp_path):
    adapter, registry, binding, plan = adapter_contract
    original_post = adapter.transport.post
    def post(route, payload):
        if route == "GetServerResourceInfo":
            return {"gpus": {"0": {"name": "Synthetic GPU", "total_memory": 16 << 30,
                    "used_memory": 6 << 30, "free_memory": 10 << 30}}}
        return original_post(route, payload)
    adapter.transport.post = post
    native = FakeAdapter(tensor_hash=binding["tensor_sha256"])
    adapter.transport.events = native.events
    reviewed = adapter.prepare(plan, binding, registry)
    service = GenerationExecutionService(tmp_path / "jobs", ImmediateJobs())
    receipt = service.submit(adapter, reviewed, confirmed=True).result
    observed = receipt["observed_cost"]
    assert observed["elapsed_seconds"] > 0 and observed["retained_bytes"] > 0
    assert observed["sampled_device_used_gib"] == 6 and observed["memory_samples"] >= 1
    assert "Synthetic GPU" not in str(observed) and "blue cube" not in str(observed)
    assert service.resource_guidance(reviewed, adapter.resource_observation)["status"] == "observed"
    other = adapter.prepare(plan.revise({"steps": 3}), binding, registry)
    assert service.resource_guidance(other, adapter.resource_observation)["status"] == "unknown"
    assert service.recover(receipt["job_id"])["observed_cost"] == observed


@pytest.mark.parametrize("returned_factor", [None, .5, .6])
def test_typed_regional_prompts_are_exact_guarded_and_retained(adapter_contract, tmp_path, returned_factor):
    from core.generation_regions import empty_region_spec
    adapter, registry, binding, plan = adapter_contract
    original_post = adapter.transport.post
    def post(route, payload):
        response = original_post(route, payload)
        if route == "ListBackends":
            response["0"]["features"] = ["comfyui"]
        if route == "ListT2IParams":
            response["list"].append({"id": "globalregionfactor"})
        return response
    spec = empty_region_spec(64, 64)
    spec["regions"] = [{"x": 0, "y": 0, "width": .5, "height": 1,
                        "strength": .75, "prompt": "a red sphere"}]
    regional = plan.revise({"target_context": {"regional_prompt": spec}})
    with pytest.raises(ValueError, match="supported local Swarm"):
        adapter.prepare(regional, binding, registry)
    adapter.transport.post = post
    adapter.probe()
    binding = adapter.bind_model(binding["name"], binding["path"], registry)
    reviewed = adapter.prepare(regional, binding, registry)
    assert reviewed["regional_prompt"] == spec
    assert "<region:0.0,0.0,0.5,1.0,0.75>a red sphere<region:end>" in reviewed["payload"]["prompt"]
    assert reviewed["request"]["positive_prompt"] == "blue cube"
    assert reviewed["payload"]["globalregionfactor"] == .5
    assert adapter.revalidate(reviewed)["session_id"] == "s"
    with pytest.raises(ValueError, match="canvas changed"):
        adapter.prepare(regional.revise({"width": 128}), binding, registry)
    with pytest.raises(ValueError, match="directives"):
        adapter.prepare(regional.revise({"positive_prompt": "<lora:foreign:1>"}), binding, registry)
    service = GenerationExecutionService(tmp_path / "jobs", ImmediateJobs())
    native = FakeAdapter(tensor_hash=binding["tensor_sha256"])
    original_events = native.events
    def events(payload, **kwargs):
        for event in original_events(payload, **kwargs):
            if "metadata" in event:
                metadata = json.loads(event["metadata"])
                if returned_factor is None:
                    metadata["sui_image_params"].pop("globalregionfactor")
                else:
                    metadata["sui_image_params"]["globalregionfactor"] = returned_factor
                event["metadata"] = json.dumps(metadata)
            yield event
    native.events = events
    if returned_factor == .6:
        with pytest.raises(ValueError, match="regional prompts"):
            service.submit(native, reviewed, confirmed=True)
        assert not service.history()[0]["outputs"]
        assert native.calls == 1
        return
    result = service.submit(native, reviewed, confirmed=True).result
    assert result["state"] == "verified"
    assert service.recover(result["job_id"])["prepared"]["regional_prompt"] == spec


def test_advisory_resource_transport_has_short_socket_and_payload_limits(monkeypatch):
    from core import generation_transport as transport
    observed = {}
    class Response:
        status = 200
        def read(self, limit):
            observed["limit"] = limit
            return b'{}'
    class Connection:
        def __init__(self, *args, timeout): observed["timeout"] = timeout
        def request(self, *args): pass
        def getresponse(self): return Response()
        def close(self): observed["closed"] = True
    monkeypatch.setattr(transport.http.client, "HTTPConnection", Connection)
    native = transport.LocalTransport("http://127.0.0.1:7801")
    from core.generation_execution import SwarmLocalAdapter
    adapter = SwarmLocalAdapter(native.endpoint, transport=native)
    adapter.capabilities = {"fingerprint": "synthetic"}
    assert adapter.observe_resources("synthetic-session", quick=True)["status"] == "unknown"
    assert observed == {"timeout": .25, "limit": 64 * 1024 + 1, "closed": True}


def test_measured_zero_vram_fails_before_submission_and_keeps_safe_receipt(adapter_contract, tmp_path):
    from core.generation_execution import GenerationMemoryLimitedError
    adapter, registry, binding, plan = adapter_contract
    reviewed = adapter.prepare(plan, binding, registry)
    original_post = adapter.transport.post
    def post(route, payload):
        if route == "GetServerResourceInfo":
            return {"gpus": {"private GPU": {"total_memory": 16 << 30,
                    "used_memory": 16 << 30, "free_memory": 0}},
                    "private": "must not persist"}
        return original_post(route, payload)
    adapter.transport.post = post
    service = GenerationExecutionService(tmp_path / "jobs", ImmediateJobs())
    with pytest.raises(GenerationMemoryLimitedError, match="memory is zero"):
        service.submit(adapter, reviewed, confirmed=True)
    receipt = service.history()[0]
    assert receipt["state"] == "failed" and receipt["proven_unsubmitted"]
    assert receipt["failure_class"] == "resource_limited"
    assert receipt["resource_observation"]["available_vram_gib"] == 0.0
    assert "private" not in str(receipt["resource_observation"])


def test_exact_memory_profile_is_rechecked_at_send_then_recovers_to_unreviewed_ingest(adapter_contract, tmp_path):
    from datetime import datetime, timezone
    from core.generation_resource_guard import memory_request_key
    from core.generation_execution import GenerationMemoryLimitedError
    from core.image_record import ImageRecord
    from core import MoveHistoryService
    adapter, registry, binding, plan = adapter_contract
    reviewed = adapter.prepare(plan, binding, registry)
    observation = {"status": "measured", "available_vram_gib": 16, "total_vram_gib": 16,
                   "observed_at": datetime.now(timezone.utc).isoformat(),
                   "gpu_fingerprint": "synthetic-gpu", "competing_gpu_jobs": 0}
    context = {"identity_verified": True, "request_fingerprint": memory_request_key(reviewed),
               "runtime_fingerprint": "b" * 64, "hardware_fingerprint": "c" * 64,
               "reported_gpu_fingerprint": "synthetic-gpu"}
    record = {**context, "schema_id": "collectigen.generation-memory-evidence.v1",
              "qualified": True, "kind": "measured", "scope": "request_process",
              "coverage": "complete_request", "completed": True, "successful": True,
              "competing_gpu_jobs": 0, "measurement_sha256": "d" * 64,
              "stages_fingerprint": digest(reviewed["plan"]["request"]["stages"]),
              "peak_vram_gib": 6, "observed_at": observation["observed_at"]}
    calls = []
    def provider(prepared, observed):
        calls.append(memory_request_key(prepared))
        return {"context": context, "records": [record]}
    adapter.memory_evidence_provider = provider
    def observe(*args, **kwargs):
        adapter.resource_observation = deepcopy(observation)
        return deepcopy(observation)
    adapter.observe_resources = observe
    assert adapter.assess_resources(reviewed, observe())["assessment"] == "not_proven"
    observation["available_vram_gib"] = 5  # Change after Readiness, before queued send.
    native = FakeAdapter(tensor_hash=binding["tensor_sha256"])
    adapter.transport.events = native.events
    service = GenerationExecutionService(tmp_path / "jobs", ImmediateJobs())
    with pytest.raises(GenerationMemoryLimitedError, match="qualified exact-request"):
        service.submit(adapter, reviewed, confirmed=True)
    failed = service.history()[0]
    assert failed["proven_unsubmitted"] and failed["failure_class"] == "resource_limited"
    assert native.calls == 0 and len(calls) == 2
    changed = deepcopy(reviewed); changed["payload"]["steps"] += 1
    assert adapter.assess_resources(changed, observe())["evidence"] == "unknown"
    observation["available_vram_gib"] = 16
    completed = service.submit(adapter, reviewed, confirmed=True).result
    assert completed["state"] == "verified" and native.calls == 1
    assert service.recover(completed["job_id"])["state"] == "verified"
    source = Path(completed["outputs"][0]["path"])
    ingest = tmp_path / "ingest"; ingest.mkdir()
    MoveHistoryService(tmp_path / "moves.json").copy(source, ingest,
        reason="Add Images: Copy to Ingest", collision_policy="error")
    result = ImageRecord(ingest / source.name).annotation
    assert result.review_status == "needs_review"
    assert result.source["request_fingerprint"] == reviewed["fingerprint"]


def _memory_evidence_job(tmp_path):
    from test_generation_memory_evidence import memory_fixture
    request = prepared()
    request["capabilities"]["fingerprint"] = "synthetic-reported-runtime"
    request.pop("fingerprint"); request["fingerprint"] = digest(request)
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    receipt = service.submit(FakeAdapter(), request, confirmed=True).result
    _, observation, trace = memory_fixture(request, receipt["outputs"][0]["sha256"])
    return service, receipt, observation, trace


def test_memory_evidence_persists_reopens_and_requires_independent_verifier(tmp_path):
    from test_generation_memory_evidence import FixtureVerifier
    from core.generation_resource_guard import assess_memory_evidence
    service, receipt, observation, trace = _memory_evidence_job(tmp_path)
    trace["future_fields"] = {"retained": True}
    trace["qualified"] = True  # A persisted assertion is never qualification.
    saved = service.record_memory_evidence(receipt["job_id"], trace,
                                          expected_receipt_digest=digest(receipt))
    assert saved["memory_evidence"][0]["measurement"] == trace
    assert service._read(receipt["job_id"]) == saved
    previous = service._path(receipt["job_id"]) / "receipt.previous.json"
    assert json.loads(previous.read_text(encoding="utf-8")) == receipt
    reopened = GenerationExecutionService(tmp_path, ImmediateJobs())
    assert reopened.memory_evidence_provider()(receipt["prepared"], observation)["records"] == []
    verifier = FixtureVerifier(receipt["prepared"], observation, trace)
    result = reopened.memory_evidence_provider(verifier)(receipt["prepared"], observation)
    reviewed = assess_memory_evidence([], result["context"], observation, result["records"])
    assert reviewed["evidence"] == "measured" and reviewed["assessment"] == "limited"
    assert reopened.recover(receipt["job_id"])["memory_evidence"] == saved["memory_evidence"]
    assert reopened.record_memory_evidence(receipt["job_id"], trace,
        expected_receipt_digest=digest(saved)) == saved  # Exact idempotent retention.
    with pytest.raises(ValueError, match="receipt changed"):
        service.record_memory_evidence(receipt["job_id"], trace, expected_receipt_digest=digest(receipt))


@pytest.mark.parametrize("change", ["request", "output", "tampered", "unknown_schema"])
def test_memory_history_cannot_bypass_exact_receipt_and_output_boundaries(tmp_path, change):
    from test_generation_memory_evidence import FixtureVerifier
    service, receipt, observation, trace = _memory_evidence_job(tmp_path)
    if change == "unknown_schema": trace["schema_id"] = "future.trace"
    verifier = FixtureVerifier(receipt["prepared"], observation, trace)
    saved = service.record_memory_evidence(receipt["job_id"], trace, expected_receipt_digest=digest(receipt))
    current = deepcopy(receipt["prepared"])
    if change == "request": current["payload"]["seed"] += 1
    elif change == "output": Path(receipt["outputs"][0]["path"]).write_bytes(b"changed synthetic output")
    elif change == "tampered":
        saved["memory_evidence"][0]["measurement"]["events"][-1]["peak_bytes"] += 1
        service._write(saved)
    result = service.memory_evidence_provider(verifier)(current, observation)
    assert not result["context"] and not any(row.get("qualified") for row in result["records"])
    assert service._read(receipt["job_id"])["memory_evidence"] == saved["memory_evidence"]


def test_memory_retention_bounds_and_keeps_unqualified_records_without_pruning(tmp_path):
    service, receipt, _, trace = _memory_evidence_job(tmp_path)
    trace["schema_id"] = "future.trace"
    for index in range(8):
        trace["note"] = index
        receipt = service.record_memory_evidence(receipt["job_id"], trace,
                                                expected_receipt_digest=digest(receipt))
    trace["note"] = 9
    with pytest.raises(ValueError, match="history limit"):
        service.record_memory_evidence(receipt["job_id"], trace, expected_receipt_digest=digest(receipt))
    assert len(service._read(receipt["job_id"])["memory_evidence"]) == 8


def test_memory_retention_write_failure_preserves_previous_receipt_and_recovery(tmp_path, monkeypatch):
    from core import generation_execution as execution
    service, receipt, _, trace = _memory_evidence_job(tmp_path)
    writer = execution.write_verified_json
    def interrupted(*args, **kwargs):
        raise OSError("Synthetic publication interrupted")
    monkeypatch.setattr(execution, "write_verified_json", interrupted)
    with pytest.raises(OSError, match="interrupted"):
        service.record_memory_evidence(receipt["job_id"], trace, expected_receipt_digest=digest(receipt))
    monkeypatch.setattr(execution, "write_verified_json", writer)
    assert service._read(receipt["job_id"]) == receipt
    previous = service._path(receipt["job_id"]) / "receipt.previous.json"
    assert json.loads(previous.read_text(encoding="utf-8")) == receipt
    assert service.recover(receipt["job_id"]) == receipt
    saved = service.record_memory_evidence(receipt["job_id"], trace, expected_receipt_digest=digest(receipt))
    assert len(saved["memory_evidence"]) == 1


def test_memory_retention_rechecks_stale_writer_and_structured_readback(tmp_path, monkeypatch):
    service, receipt, _, trace = _memory_evidence_job(tmp_path)
    original = service._read
    reads = []
    def stale(job_id):
        row = original(job_id)
        reads.append(True)
        if len(reads) == 2: row["unrelated_new_field"] = True
        return row
    monkeypatch.setattr(service, "_read", stale)
    with pytest.raises(ValueError, match="changed during"):
        service.record_memory_evidence(receipt["job_id"], trace, expected_receipt_digest=digest(receipt))
    assert original(receipt["job_id"]) == receipt
    monkeypatch.setattr(service, "_read", original)
    writer = service._write
    def corrupt_readback(row):
        writer(row)
        changed = deepcopy(row); changed["memory_evidence"][0]["measurement_sha256"] = "0" * 64
        writer(changed)
    monkeypatch.setattr(service, "_write", corrupt_readback)
    with pytest.raises(ValueError, match="read-back"):
        service.record_memory_evidence(receipt["job_id"], trace, expected_receipt_digest=digest(receipt))
    with pytest.raises(ValueError, match="measurement changed"):
        service._memory_evidence_history(receipt["prepared"])


@pytest.mark.parametrize("count", [16, 17])
def test_memory_history_bounds_matching_jobs_before_any_output_hash(tmp_path, monkeypatch, count):
    service, receipt, _, trace = _memory_evidence_job(tmp_path)
    saved = service.record_memory_evidence(receipt["job_id"], trace, expected_receipt_digest=digest(receipt))
    monkeypatch.setattr(service, "history", lambda: [saved] * count)
    calls = []
    original = service._check_outputs
    def checked(*args, **kwargs):
        calls.append(kwargs["max_verification_bytes"])
        return original(*args, **kwargs)
    monkeypatch.setattr(service, "_check_outputs", checked)
    if count == 17:
        with pytest.raises(ValueError, match="16-job"):
            service._memory_evidence_history(receipt["prepared"])
        assert calls == []
    else:
        assert len(service._memory_evidence_history(receipt["prepared"])) == 16
        assert len(calls) == 16 and all(a > b for a, b in zip(calls, calls[1:]))


@pytest.mark.parametrize("reported_size", [32 * 1024 * 1024, 32 * 1024 * 1024 + 1])
def test_memory_history_aggregate_byte_limit_precedes_content_reads(tmp_path, monkeypatch, reported_size):
    service, receipt, observation, trace = _memory_evidence_job(tmp_path)
    saved = service.record_memory_evidence(receipt["job_id"], trace, expected_receipt_digest=digest(receipt))
    monkeypatch.setattr(service, "history", lambda: [saved])
    result = Path(receipt["outputs"][0]["path"])
    targets = {result, result.with_suffix(".tags.json")}
    original_stat, original_check = Path.stat, service._check_outputs
    checks = []
    def small_fixture_large_stat(path, *args, **kwargs):
        state = original_stat(path, *args, **kwargs)
        if path in targets:
            values = {name: getattr(state, name) for name in dir(state) if name.startswith("st_")}
            values["st_size"] = reported_size
            return SimpleNamespace(**values)
        return state
    def checked(*args, **kwargs):
        checks.append(True)
        return original_check(*args, **kwargs)
    monkeypatch.setattr(Path, "stat", small_fixture_large_stat)
    monkeypatch.setattr(service, "_check_outputs", checked)
    if reported_size > 32 * 1024 * 1024:
        with pytest.raises(ValueError, match="64 MiB"):
            service._memory_evidence_history(receipt["prepared"])
        assert not checks
    else:
        assert len(service._memory_evidence_history(receipt["prepared"])) == 1 and checks == [True]


def test_recovery_refuses_changed_review_before_stopping_or_writing(tmp_path, monkeypatch):
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    reviewed = {"fingerprint": "synthetic", "state": "running"}
    current = dict(reviewed, state="outcome_unknown")
    monkeypatch.setattr(service, "_read", lambda _job_id: current)

    def unexpected(*args):
        pytest.fail("Stale recovery must not inspect output, stop the job or persist changes")

    monkeypatch.setattr(service, "_path", unexpected)
    monkeypatch.setattr(service, "_stop_session", unexpected)
    monkeypatch.setattr(service, "_write", unexpected)
    with pytest.raises(ValueError, match="Refresh Recent Jobs"):
        service.recover("synthetic", adapter=object(), expected_receipt_digest=digest(reviewed))
    assert current == dict(reviewed, state="outcome_unknown")


@pytest.mark.parametrize("state, prior_stop, new_stop, writes", [
    ("outcome_unknown", False, False, 0),
    ("outcome_unknown", False, True, 1),
    ("running", False, False, 1),
])
def test_recovery_persists_only_changed_outcome_evidence(
        tmp_path, monkeypatch, state, prior_stop, new_stop, writes):
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    receipt = {"fingerprint": "synthetic", "state": state, "server_stopped": prior_stop,
               "prepared": {"capabilities": {"endpoint": "http://127.0.0.1:7801"}}}
    monkeypatch.setattr(service, "_path", lambda _job_id: tmp_path)
    monkeypatch.setattr(service, "_read", lambda _job_id: receipt)
    monkeypatch.setattr(service, "_stop_session", lambda _adapter, _receipt: new_stop)
    saved = []
    monkeypatch.setattr(service, "_write", lambda value: saved.append(deepcopy(value)))

    assert service.recover("synthetic", adapter=SimpleNamespace(endpoint="http://127.0.0.1:7801"))["state"] == "outcome_unknown"
    assert len(saved) == writes
    if saved:
        assert saved[0]["server_stopped"] is new_stop


def test_recovery_refuses_unstable_response_before_verifying_or_writing(tmp_path, monkeypatch):
    from core import generation_execution

    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    returned = tmp_path / "returned.json"
    returned.write_bytes(b"{}")
    receipt = {"fingerprint": "synthetic", "state": "outcome_unknown", "stream_completed": True}
    monkeypatch.setattr(service, "_path", lambda _job_id: tmp_path)
    monkeypatch.setattr(service, "_read", lambda _job_id: receipt)

    def refuse_unstable(path, *, max_bytes):
        assert path == returned and max_bytes == 96 * 1024 * 1024
        raise ValueError("unstable response")

    def unexpected(*args):
        pytest.fail("Unstable responses must not be verified or persisted")

    monkeypatch.setattr(generation_execution, "read_stable_training_source", refuse_unstable)
    monkeypatch.setattr(service, "_verify_result", unexpected)
    monkeypatch.setattr(service, "_write", unexpected)
    with pytest.raises(ValueError, match="unstable response"):
        service.recover("synthetic")
    assert receipt["state"] == "outcome_unknown"


def test_output_verification_bounded_read_refuses_post_stat_growth(tmp_path, monkeypatch):
    service, receipt, _, _ = _memory_evidence_job(tmp_path)
    output = Path(receipt["outputs"][0]["path"])
    budget = output.stat().st_size + 1
    original_open = Path.open
    reads = []
    class Growing(io.BytesIO):
        def read(self, size=-1):
            reads.append(size)
            return super().read(size)
    def opened(path, *args, **kwargs):
        if path == output and args == ("rb",):
            return Growing(b"x" * (budget + 100))
        return original_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, "open", opened)
    with pytest.raises(ValueError, match="grew beyond"):
        service._check_outputs(receipt, max_verification_bytes=budget)
    assert reads == [budget + 1]


def test_output_verification_cancels_between_hash_blocks_and_can_retry(tmp_path):
    service, receipt, _, _ = _memory_evidence_job(tmp_path)
    output = Path(receipt["outputs"][0]["path"])
    original = output.read_bytes()
    checks = 0

    def stop_after_first_block():
        nonlocal checks
        checks += 1
        return checks == 2

    with pytest.raises(InterruptedError, match="Evaluation result check cancelled"):
        service.verified_output_paths(receipt, should_cancel=stop_after_first_block)
    assert checks == 2 and output.read_bytes() == original
    assert service.verified_output_paths(receipt) == [str(output)]


def test_swarm_oom_event_is_classified_without_raw_error_or_retry(tmp_path):
    class OOMAdapter(FakeAdapter):
        def events(self, payload, **kwargs):
            self.calls += 1
            yield {"error": "CUDA out of memory", "private": "do not retain"}
    adapter = OOMAdapter()
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    with pytest.raises(RuntimeError, match="Generator reported a failure"):
        service.submit(adapter, prepared(), confirmed=True)
    receipt = service.history()[0]
    assert receipt["state"] == "outcome_unknown" and not receipt["outputs"]
    assert receipt["failure_class"] == "out_of_memory" and adapter.calls == 1
    assert "CUDA" not in str(receipt) and "private" not in str(receipt)


def test_real_job_observer_receives_failed_receipt_without_changing_manager_state(tmp_path):
    from threading import Event
    from core.background_jobs import BackgroundJobManager
    class PreflightOOM(FakeAdapter):
        def revalidate(self, _prepared):
            raise MemoryError("Synthetic out of memory")
    jobs = BackgroundJobManager()
    completed = Event(); delivered = []
    service = GenerationExecutionService(tmp_path, jobs)
    try:
        job = service.submit(PreflightOOM(), prepared(), confirmed=True,
            listener=lambda progress: (delivered.append(progress), completed.set()))
        assert completed.wait(5)
        receipt = delivered[0].result
        assert delivered[0] is not job and delivered[0].state == "failed"
        assert receipt["state"] == "failed" and receipt["failure_class"] == "out_of_memory"
        assert receipt == service._read(receipt["job_id"])
        assert jobs.get(job.id).state == "failed" and jobs.get(job.id).result is None
    finally:
        jobs.shutdown()


@pytest.mark.parametrize("revoked_at", [1, 2, 3])
def test_submission_authority_is_rechecked_before_dispatch(tmp_path, revoked_at):
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    adapter = FakeAdapter()
    checks = 0

    def check_authority():
        nonlocal checks
        checks += 1
        if checks == revoked_at:
            raise ValueError("Saved generator authorization changed")

    with pytest.raises(ValueError, match="Saved generator authorization changed"):
        service.submit(adapter, prepared(), confirmed=True, check_authority=check_authority)

    assert adapter.calls == 0
    assert not list(tmp_path.glob("*.claim"))
    receipts = service.history()
    if revoked_at == 1:
        assert receipts == []
    else:
        assert len(receipts) == 1
        assert receipts[0]["state"] == "failed"
        assert receipts[0]["proven_unsubmitted"] is True


def test_cancel_during_final_authority_check_never_submits(tmp_path):
    from threading import Event
    from core.background_jobs import BackgroundJobManager

    jobs = BackgroundJobManager()
    entered, release, completed = Event(), Event(), Event()
    checks = 0

    def check_authority():
        nonlocal checks
        checks += 1
        if checks == 3:
            entered.set()
            assert release.wait(10)

    try:
        service = GenerationExecutionService(tmp_path, jobs)
        adapter = FakeAdapter()
        job = service.submit(adapter, prepared(), confirmed=True,
            check_authority=check_authority, listener=lambda _progress: completed.set())
        assert entered.wait(5)
        jobs.cancel(job.id)
        release.set()
        assert completed.wait(5)
        receipt, = service.history()
        assert receipt["state"] == "cancelled" and receipt["proven_unsubmitted"]
        assert not (service.root / (receipt["fingerprint"] + ".claim")).exists()
        assert adapter.calls == 0
    finally:
        release.set()
        jobs.shutdown()


def test_queued_cancel_reconciles_only_unsubmitted_receipt(tmp_path):
    from threading import Event
    from core.background_jobs import BackgroundJobManager
    jobs = BackgroundJobManager()
    entered = Event(); release = Event(); completed = Event(); delivered = []
    blocker = jobs.submit("Synthetic GPU blocker",
        lambda _job: (entered.set(), release.wait(5)), resource="gpu")
    try:
        assert entered.wait(5)
        service = GenerationExecutionService(tmp_path, jobs)
        adapter = FakeAdapter()
        job = service.submit(adapter, prepared(), confirmed=True,
            listener=lambda progress: (delivered.append(progress), completed.set()))
        assert jobs.get(job.id).state == "queued"
        jobs.cancel(job.id)
        assert completed.wait(5)
        receipt = delivered[0].result
        assert receipt["state"] == "cancelled" and receipt["proven_unsubmitted"]
        assert receipt == service._read(receipt["job_id"])
        assert jobs.get(job.id).state == "cancelled" and jobs.get(job.id).result is None
        assert adapter.calls == 0
    finally:
        release.set()
        jobs.shutdown()


def test_failed_receipt_read_still_notifies_original_terminal_progress(tmp_path, monkeypatch):
    from threading import Event
    from core.background_jobs import BackgroundJobManager
    class PreflightFailure(FakeAdapter):
        def revalidate(self, _prepared):
            raise RuntimeError("Synthetic preflight failure")
    jobs = BackgroundJobManager()
    completed = Event(); delivered = []
    service = GenerationExecutionService(tmp_path, jobs)
    monkeypatch.setattr(service, "_read", lambda _job_id: (_ for _ in ()).throw(ValueError("corrupt receipt")))
    try:
        job = service.submit(PreflightFailure(), prepared(), confirmed=True,
            listener=lambda progress: (delivered.append(progress), completed.set()))
        assert completed.wait(5)
        assert delivered == [job]
        assert delivered[0].state == "failed" and delivered[0].result is None
    finally:
        jobs.shutdown()


def _remix_plan(base, raw, *, strength=0.6, mask=None, task="remix", dimensions=None, protected=False):
    from core.annotation import GenerationInput, GenerationStage
    from core.generation_planning import GenerationPlan
    sha = __import__("hashlib").sha256(raw).hexdigest()
    identity = {"collection": [{"image_sha256": sha, "knowledge_sha256": None}],
                "fingerprint": digest([sha]), "protected": protected}
    inputs = [GenerationInput(kind="init_image", reference="sha256:" + sha,
        strength=strength, extras={"sha256": sha})]
    if mask is not None:
        inputs.append(GenerationInput(kind="mask", reference="sha256:" + mask.mask_sha256,
            extras={"mask_payload": mask.to_dict()}))
    first_pass = GenerationStage(denoising_strength=strength, inputs=inputs,
        extras={"image_task": task}).to_dict()
    request = {key: getattr(base.request, key) for key in
        ("positive_prompt", "model", "model_hash", "width", "height", "seed", "steps",
         "cfg_scale", "sampler", "scheduler")}
    request.update(denoising_strength=strength, stages=[first_pass])
    if dimensions is not None:
        request["width"], request["height"] = dimensions
    if not protected:
        request["safety_policy"] = {"policy_version": 1, "state": "allowed", "reviewed": True}
    plan = GenerationPlan.create(None, intent="variation", source_identity=identity,
        goal="Remix synthetic source").revise(request)
    return plan, identity, sha


def _guided_plan(base, raw, kind, control=None):
    from core.annotation import GenerationInput, GenerationResource, GenerationStage
    from core.generation_planning import GenerationPlan
    from hashlib import sha256
    source_hash = sha256(raw).hexdigest()
    identity = {"collection": [{"image_sha256": source_hash, "knowledge_sha256": None}],
                "fingerprint": digest([source_hash]), "protected": False}
    extras = {"sha256": source_hash, "source_width": 64, "source_height": 64,
              "target_width": 64, "target_height": 64, "resize": None, "extras": {}}
    if control:
        extras.update(resource_id=control["resource_id"], strength=0.5, start=0,
                      end=1, preprocessor="None")
    stage = GenerationStage(inputs=[GenerationInput(kind=kind,
        reference="sha256:" + source_hash, extras=extras)],
        extras={"image_task": "guided"}).to_dict()
    resources = [GenerationResource(id="main", role="checkpoint",
        hashes={"sha256": base.request.model_hash})]
    if control:
        resources.append(GenerationResource(id="control", role="controlnet",
            hashes={"sha256": control["resource_id"].removeprefix("sha256:")}))
    request = {key: getattr(base.request, key) for key in
        ("positive_prompt", "model", "model_hash", "width", "height", "seed", "steps",
         "cfg_scale", "sampler", "scheduler")}
    plan = GenerationPlan.create(None, intent="variation", source_identity=identity,
        goal="Guide a synthetic image").revise({**request,
        "resources": [item.to_dict() for item in resources], "stages": [stage],
        "safety_policy": {"policy_version": 1, "state": "allowed", "reviewed": True}})
    return plan, identity, source_hash


def test_reference_only_requires_real_backend_feature_and_retains_source(adapter_contract, tmp_path):
    from core.image_record import ImageRecord
    adapter, registry, binding, base = adapter_contract
    original = adapter.transport.post
    def post(route, payload):
        if route == "ListBackends":
            value = original(route, payload)
            value["0"]["features"] = ["comfyui", "controlnet"]
            return value
        if route == "ListT2IParams":
            value = original(route, payload)
            value["list"] += [{"id": key} for key in
                ("promptimages", "usereferenceonly", "revisionstrength", "smartimagepromptresizing")]
            return value
        return original(route, payload)
    adapter.transport.post = post
    adapter.probe()
    assert "supports_reference_only" not in adapter.capabilities["features"]
    assert adapter.capabilities["derived_features"]["supports_reference_only"]
    binding = adapter.bind_model(binding["name"], binding["path"], registry)
    stream = io.BytesIO(); Image.new("RGB", (64, 64), "blue").save(stream, format="PNG")
    raw = stream.getvalue()
    plan, identity, sha = _guided_plan(base, raw, "reference_image")
    adapter.source_image_provider = lambda: {"bytes": raw, "sha256": sha}
    adapter.source_current_provider = lambda: identity
    reviewed = adapter.prepare(plan, binding, registry, source_current=identity)
    assert reviewed["payload"]["usereferenceonly"] is True
    assert "initimage" not in reviewed["payload"]
    assert reviewed["conditioning"]["source_summary"]["source_sha256"] == sha
    assert adapter.revalidate(reviewed)["session_id"] == "s"
    class ReferenceResult(FakeAdapter):
        def events(self, payload, **kwargs):
            for event in super().events(payload, **kwargs):
                if "metadata" in event:
                    data = json.loads(event["metadata"])
                    data["sui_image_params"].update(reviewed["conditioning"]["expectedparams"])
                    event["metadata"] = json.dumps(data)
                yield event
    result = GenerationExecutionService(tmp_path / "jobs", ImmediateJobs()).submit(
        ReferenceResult(tensor_hash=binding["tensor_sha256"]), reviewed, confirmed=True).result
    assert result["state"] == "verified"
    gen = ImageRecord(result["outputs"][0]["path"]).annotation.generation_records[0]
    assert gen.extra_fields["collectigen_conditioning"]["source_sha256"] == sha


def test_reference_only_multiple_exact_sources_have_ordered_lineage(adapter_contract, tmp_path):
    from core.annotation import GenerationInput, GenerationStage
    from core.generation_planning import GenerationPlan
    from core.image_record import ImageRecord
    from hashlib import sha256
    adapter, registry, binding, base = adapter_contract
    original = adapter.transport.post
    def post(route, payload):
        if route == "ListBackends":
            value = original(route, payload)
            value["0"]["features"] = ["comfyui", "controlnet"]
            return value
        if route == "ListT2IParams":
            value = original(route, payload)
            value["list"] += [{"id": key} for key in
                ("promptimages", "usereferenceonly", "revisionstrength", "smartimagepromptresizing")]
            return value
        return original(route, payload)
    adapter.transport.post = post
    adapter.probe()
    binding = adapter.bind_model(binding["name"], binding["path"], registry)
    images = []
    for color in ("blue", "green"):
        stream = io.BytesIO()
        Image.new("RGB", (64, 64), color).save(stream, format="PNG")
        images.append(stream.getvalue())
    hashes = [sha256(raw).hexdigest() for raw in images]
    identity = {"collection": [{"image_sha256": sha, "knowledge_sha256": None}
                               for sha in hashes],
                "fingerprint": digest(hashes), "protected": False}
    inputs = [GenerationInput(kind="reference_image", reference="sha256:" + sha,
        extras={"sha256": sha, "source_width": 64, "source_height": 64,
                "target_width": 64, "target_height": 64, "resize": None, "extras": {}})
        for sha in hashes]
    stage = GenerationStage(inputs=inputs, extras={"image_task": "guided"}).to_dict()
    request = {key: getattr(base.request, key) for key in
        ("positive_prompt", "model", "model_hash", "width", "height", "seed", "steps",
         "cfg_scale", "sampler", "scheduler")}
    plan = GenerationPlan.create(None, intent="variation", source_identity=identity,
        goal="Two general synthetic references").revise({**request, "stages": [stage],
        "safety_policy": {"policy_version": 1, "state": "allowed", "reviewed": True}})
    adapter.source_image_provider = lambda: {"bytes": images[0], "sha256": hashes[0]}
    adapter.source_current_provider = lambda: identity
    with pytest.raises(ValueError, match="hash-addressed"):
        adapter.prepare(plan, binding, registry, source_current=identity)
    adapter.reference_image_provider = lambda sha: {"bytes": images[hashes.index(sha)], "sha256": sha}
    reviewed = adapter.prepare(plan, binding, registry, source_current=identity)
    assert reviewed["conditioning"]["source_summary"]["reference_count"] == 2
    assert reviewed["payload"]["promptimages"].count("data:image/png;base64,") == 2
    class ReferenceResult(FakeAdapter):
        def events(self, payload, **kwargs):
            for event in super().events(payload, **kwargs):
                if "metadata" in event:
                    data = json.loads(event["metadata"])
                    data["sui_image_params"].update(reviewed["conditioning"]["expectedparams"])
                    event["metadata"] = json.dumps(data)
                yield event
    result = GenerationExecutionService(tmp_path / "multi-jobs", ImmediateJobs()).submit(
        ReferenceResult(tensor_hash=binding["tensor_sha256"]), reviewed, confirmed=True).result
    assert result["state"] == "verified"
    gen = ImageRecord(result["outputs"][0]["path"]).annotation.generation_records[0]
    assert [row["source_sha256"] for row in gen.extra_fields["collectigen_conditioning"]["references"]] == hashes


def test_reference_only_source_contract_requires_managed_comfy_feature(adapter_contract):
    adapter, _, _, _ = adapter_contract
    original = adapter.transport.post
    def post(route, payload):
        if route == 'ListT2IParams':
            value = original(route, payload)
            value['list'] += [{'id': key} for key in
                ('promptimages', 'usereferenceonly', 'revisionstrength', 'smartimagepromptresizing')]
            return value
        return original(route, payload)
    adapter.transport.post = post
    capabilities = adapter.probe()
    assert 'reference_image' not in capabilities['input_kinds']
    assert 'derived_features' not in capabilities


def test_controlnet_exact_binding_and_output_tensor_checked(adapter_contract, tmp_path):
    from core.generation_execution import _tensor_hash
    adapter, registry, main, base = adapter_contract
    control_path = tmp_path / "control.safetensors"
    header = json.dumps({"weight": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    control_path.write_bytes(len(header).to_bytes(8, "little") + header + b"\x05" * 4)
    original = adapter.transport.post
    def post(route, payload):
        if route == "ListBackends":
            value = original(route, payload); value["0"]["features"] = ["controlnet"]
            return value
        if route == "ListT2IParams":
            value = original(route, payload)
            value["list"] += [{"id": key} for key in
                ("controlnetmodel", "controlnetimageinput", "controlnetstrength",
                 "controlnetstart", "controlnetend", "controlnetpreprocessor")]
            return value
        if route == "DescribeModel" and payload["modelName"] == control_path.name:
            return {"model": {"name": control_path.name, "local": True, "compat_class": "sdxl",
                "is_supported_model_format": True, "hash_sha256": _tensor_hash(control_path)}}
        return original(route, payload)
    adapter.transport.post = post
    adapter.probe()
    main = adapter.bind_model(main["name"], main["path"], registry)
    control = adapter.bind_model(control_path.name, control_path, registry, role="control_model")
    stream = io.BytesIO(); Image.new("RGB", (64, 64), "green").save(stream, format="PNG")
    raw = stream.getvalue()
    plan, identity, sha = _guided_plan(base, raw, "control_image", control)
    adapter.source_image_provider = lambda: {"bytes": raw, "sha256": sha}
    adapter.source_current_provider = lambda: identity
    reviewed = adapter.prepare(plan, {**main, "conditioning": control}, registry, source_current=identity)
    assert reviewed["payload"]["controlnetpreprocessor"] == "None"
    assert reviewed["payload"]["controlnetmodel"] == control_path.name
    assert adapter.revalidate(reviewed)["session_id"] == "s"
    class ControlResult(FakeAdapter):
        def events(self, payload, **kwargs):
            for event in super().events(payload, **kwargs):
                if "metadata" in event:
                    data = json.loads(event["metadata"])
                    data["sui_image_params"].update(reviewed["conditioning"]["expectedparams"])
                    data["sui_models"].append({"param": "controlnetmodel", "name": control_path.name,
                        "hash": "f" * 64})
                    event["metadata"] = json.dumps(data)
                yield event
    with pytest.raises(ValueError, match="ControlNet tensor"):
        GenerationExecutionService(tmp_path / "jobs", ImmediateJobs()).submit(
            ControlResult(tensor_hash=main["tensor_sha256"]), reviewed, confirmed=True)


def test_adapter_freezes_and_revalidates_exact_image_conditioning(adapter_contract):
    adapter, registry, binding, base = adapter_contract
    stream = io.BytesIO(); Image.new("RGB", (64, 64), "blue").save(stream, format="PNG")
    raw = stream.getvalue()
    plan, identity, sha = _remix_plan(base, raw)
    current = {"bytes": raw, "sha256": sha}
    adapter.source_image_provider = lambda: current
    adapter.source_current_provider = lambda: identity
    assert "init_image" in adapter.capabilities["input_kinds"]
    prepared_remix = adapter.prepare(plan, binding, registry, source_current=identity)
    assert prepared_remix["payload"]["initimage"].startswith("data:image/png;base64,")
    assert prepared_remix["payload"]["initimagecreativity"] == 0.6
    assert prepared_remix["source_image"]["sha256"] == sha
    assert adapter.revalidate(prepared_remix)["session_id"] == "s"
    current["bytes"] = raw + b"changed"
    with pytest.raises(ValueError, match="changed"):
        adapter.revalidate(prepared_remix)


@pytest.mark.parametrize("has_current_source", [False, True])
def test_adapter_refuses_stale_guidance_before_reading_source(adapter_contract, has_current_source):
    adapter, registry, binding, base = adapter_contract
    plan, identity, _ = _guided_plan(base, b"synthetic guidance", "reference_image")

    def deny_read(*args):
        pytest.fail("Unverified guidance must not reach the image provider")

    adapter.source_image_provider = deny_read
    current = {**identity, "fingerprint": "0" * 64} if has_current_source else None
    with pytest.raises(ValueError, match="Recheck the source"):
        adapter.prepare(plan, binding, registry, source_current=current)


@pytest.mark.parametrize("protected_when_saved", [True, False])
def test_adapter_refuses_protected_remix_before_reading_source(adapter_contract, protected_when_saved):
    adapter, registry, binding, base = adapter_contract
    plan, identity, _ = _remix_plan(base, b"synthetic source", protected=protected_when_saved)

    def deny_read(*args):
        pytest.fail("Protected Remix sources must not reach the image provider")

    adapter.source_image_provider = deny_read
    with pytest.raises(ValueError, match="explicitly permitted source image"):
        adapter.prepare(plan, binding, registry, source_current={**identity, "protected": not protected_when_saved})


def test_adapter_rejects_remix_without_matching_source_and_explicit_strength(adapter_contract):
    adapter, registry, binding, base = adapter_contract
    stream = io.BytesIO(); Image.new("RGB", (64, 64)).save(stream, format="PNG")
    raw = stream.getvalue()
    plan, identity, sha = _remix_plan(base, raw)
    adapter.source_image_provider = lambda: {"bytes": raw, "sha256": sha}
    with pytest.raises(ValueError, match="Recheck the source"):
        adapter.prepare(plan, binding, registry, source_current={})
    bad, _, _ = _remix_plan(base, raw, strength=0)
    with pytest.raises(ValueError, match="strength"):
        adapter.prepare(bad, binding, registry, source_current=identity)
    changed = plan.revise({"stages": [{**plan.request.stages[0].to_dict(),
        "inputs": [{**plan.request.stages[0].inputs[0].to_dict(), "reference": "sha256:" + "0" * 64}]}]})
    with pytest.raises(ValueError, match="reviewed source"):
        adapter.prepare(changed, binding, registry, source_current=identity)


@pytest.mark.parametrize("crop_context", [False, True])
def test_masked_remix_preserves_raw_output_and_exact_protected_pixels(adapter_contract, tmp_path, crop_context):
    from core.generation_masks import create_mask_payload
    adapter, registry, binding, base = adapter_contract
    source = io.BytesIO(); Image.new("RGB", (64, 64), "blue").save(source, format="PNG")
    raw = source.getvalue()
    mask_image = Image.new("L", (64, 64), 0)
    for x in range(16, 48):
        for y in range(16, 48):
            mask_image.putpixel((x, y), 255)
    mask_stream = io.BytesIO(); mask_image.save(mask_stream, format="PNG")
    mask = create_mask_payload(raw, mask_stream.getvalue(), crop_context=crop_context, crop_padding_px=3 if crop_context else 0)
    plan, identity, sha = _remix_plan(base, raw, mask=mask, task="masked")
    adapter.source_image_provider = lambda: {"bytes": raw, "sha256": sha}
    adapter.source_current_provider = lambda: identity
    reviewed = adapter.prepare(plan, binding, registry, source_current=identity)
    assert reviewed["payload"]["maskimage"].startswith("data:image/png;base64,")
    assert adapter.revalidate(reviewed)["session_id"] == "s"
    if crop_context:
        assert reviewed["mask"]["crop_region"] == [13, 13, 51, 51]
        assert reviewed["source_image"]["full_source_data_url"].startswith("data:image/png;base64,")
    result = GenerationExecutionService(tmp_path / "jobs", ImmediateJobs()).submit(
        FakeAdapter(tensor_hash=binding["tensor_sha256"]), reviewed, confirmed=True).result
    output = result["outputs"][0]
    assert output["raw_generator_sha256"]
    with Image.open(output["path"]) as composed:
        assert composed.size == (64, 64)
        assert composed.convert("RGB").getpixel((0, 0)) == (0, 0, 255)
        assert composed.convert("RGB").getpixel((32, 32)) == (0, 0, 0)
    assert (Path(output["path"]).parent / "raw-result.png").exists()


def test_large_protected_source_uses_only_small_paint_area_diffusion_canvas(adapter_contract):
    from core.generation_masks import create_mask_payload
    adapter, registry, binding, base = adapter_contract
    source = io.BytesIO()
    Image.new('RGB', (1152, 1024), 'blue').save(source, format='PNG')
    raw = source.getvalue()
    mask_image = Image.new('L', (1152, 1024), 0)
    mask_image.paste(255, (480, 448, 608, 576))
    mask_stream = io.BytesIO()
    mask_image.save(mask_stream, format='PNG')
    mask = create_mask_payload(raw, mask_stream.getvalue(), crop_context=True, crop_padding_px=16)
    plan, identity, sha = _remix_plan(base, raw, mask=mask, task='masked', dimensions=(1152, 1024))
    adapter.source_image_provider = lambda: {'bytes': raw, 'sha256': sha}
    adapter.source_current_provider = lambda: identity
    prepared = adapter.prepare(plan, binding, registry, source_current=identity)
    assert prepared['payload']['width'] == 160
    assert prepared['payload']['height'] == 160
    assert prepared['source_image']['width'] == 1152


def test_generative_upscale_requires_explicit_larger_target(adapter_contract):
    adapter, registry, binding, base = adapter_contract
    source = io.BytesIO(); Image.new("RGB", (64, 64)).save(source, format="PNG")
    raw = source.getvalue()
    plan, identity, sha = _remix_plan(base, raw, task="upscale", dimensions=(128, 128))
    adapter.source_image_provider = lambda: {"bytes": raw, "sha256": sha}
    reviewed = adapter.prepare(plan, binding, registry, source_current=identity)
    assert reviewed["source_image"]["task"] == "upscale"
    assert reviewed["payload"]["width"] == reviewed["payload"]["height"] == 128
    small, _, _ = _remix_plan(base, raw, task="upscale", dimensions=(64, 64))
    with pytest.raises(ValueError, match="above the source"):
        adapter.prepare(small, binding, registry, source_current=identity)


def test_outpaint_adapter_protects_original_at_offset_and_retains_lineage(adapter_contract, tmp_path):
    from hashlib import sha256
    from core.generation_outpainting import CanvasExpansion, expanded_canvas
    from core.image_record import ImageRecord
    adapter, registry, binding, base = adapter_contract
    stream = io.BytesIO(); Image.new("RGB", (64, 64), "blue").save(stream, format="PNG")
    raw = stream.getvalue()
    expansion = CanvasExpansion(sha256(raw).hexdigest(), 64, 64, left=8, top=8, right=24, bottom=8)
    canvas = expanded_canvas(raw, expansion)
    plan, identity, sha = _remix_plan(base, raw, mask=canvas["mask"], task="outpaint", dimensions=(96, 80))
    stages = [item.to_dict() for item in plan.request.stages]
    stages[0]["inputs"][0]["extras"]["canvas_expansion"] = expansion.to_dict()
    plan = plan.revise({"stages": stages}, source="test")
    adapter.source_image_provider = lambda: {"bytes": raw, "sha256": sha}
    adapter.source_current_provider = lambda: identity
    reviewed = adapter.prepare(plan, binding, registry, source_current=identity)
    assert adapter.revalidate(reviewed)["session_id"] == "s"
    receipt = GenerationExecutionService(tmp_path / "jobs", ImmediateJobs()).submit(
        FakeAdapter(tensor_hash=binding["tensor_sha256"]), reviewed, confirmed=True).result
    with Image.open(receipt["outputs"][0]["path"]) as image:
        assert image.size == (96, 80)
        assert image.convert("RGB").crop((8, 8, 72, 72)).tobytes() == Image.open(io.BytesIO(raw)).tobytes()
        assert image.convert("RGB").getpixel((0, 0)) == (0, 0, 0)
    annotation = ImageRecord(receipt["outputs"][0]["path"]).annotation
    assert annotation.source["source_image_sha256"] == sha
    assert annotation.generation_records[0].extra_fields["collectigen_execution"]["canvas_expansion"] == expansion.to_dict()


def test_masked_task_rejects_missing_or_changed_mask(adapter_contract):
    from core.generation_masks import create_mask_payload
    adapter, registry, binding, base = adapter_contract
    source = io.BytesIO(); Image.new("RGB", (64, 64)).save(source, format="PNG")
    raw = source.getvalue()
    mask_image = Image.new("L", (64, 64), 255)
    mask_stream = io.BytesIO(); mask_image.save(mask_stream, format="PNG")
    mask = create_mask_payload(raw, mask_stream.getvalue())
    plan, identity, sha = _remix_plan(base, raw, task="masked")
    adapter.source_image_provider = lambda: {"bytes": raw, "sha256": sha}
    with pytest.raises(ValueError, match="requires an exact saved mask"):
        adapter.prepare(plan, binding, registry, source_current=identity)
    plan, _, _ = _remix_plan(base, raw, mask=mask, task="masked")
    stage = plan.request.stages[0].to_dict()
    stage["inputs"][1]["extras"]["mask_payload"]["mask_sha256"] = "0" * 64
    changed = plan.revise({"stages": [stage]})
    with pytest.raises(ValueError, match="mask payload is invalid"):
        adapter.prepare(changed, binding, registry, source_current=identity)


@pytest.mark.parametrize(
    ("route", "response"),
    [
        ("GetNewSession", {"session_id": "s", "version": 1, "server_id": "server", "private": "do-not-report"}),
        ("GetNewSession", {"session_id": "s", "version": "v1\nprivate", "server_id": "server"}),
        ("GetCurrentStatus", {"backend_status": {"status": 3}, "private": "do-not-report"}),
        ("ListT2IParams", {"list": [{"id": 3}], "private": "do-not-report"}),
        ("ListBackends", {"0": {"id": "0", "type": "comfyui_selfstart", "enabled": "yes", "status": "running"}}),
    ],
)
def test_adapter_probe_marks_malformed_identified_schema_as_compatibility(route, response):
    from core.generation_execution import SwarmCompatibilityError, SwarmLocalAdapter

    required = ('prompt', 'negativeprompt', 'model', 'width', 'height', 'seed', 'steps', 'cfgscale',
                'sampler', 'scheduler', 'donotsave', 'exactbackendid', 'automaticvae')
    class Transport:
        endpoint = 'http://127.0.0.1:7801'
        def post(self, called_route, payload):
            if called_route == route:
                return response
            if called_route == 'GetNewSession': return {'session_id': 's', 'version': 'v1', 'server_id': 'server'}
            if called_route == 'GetCurrentStatus': return {'backend_status': {'status': 'running'}}
            if called_route == 'ListT2IParams': return {'list': [{'id': key} for key in required]}
            if called_route == 'ListBackends': return {'0': {'id': '0', 'type': 'comfyui_selfstart', 'enabled': True, 'status': 'running'}}
            raise AssertionError(called_route)

    with pytest.raises(SwarmCompatibilityError) as raised:
        SwarmLocalAdapter(Transport.endpoint, transport=Transport()).probe()
    assert raised.value.reason_code == 'api_malformed'
    assert raised.value.missing_parameters == ()
    assert 'do-not-report' not in str(raised.value)


def test_adapter_probe_reports_only_allowlisted_missing_parameters_and_keeps_backend_unready_retryable():
    from core.generation_execution import SwarmCompatibilityError, SwarmLocalAdapter

    required = ('prompt', 'negativeprompt', 'model', 'width', 'height', 'seed', 'steps', 'cfgscale',
                'sampler', 'scheduler', 'donotsave', 'exactbackendid', 'automaticvae')
    class Transport:
        endpoint = 'http://127.0.0.1:7801'
        missing = False
        enabled = True
        def post(self, route, payload):
            if route == 'GetNewSession': return {'session_id': 's', 'version': 'v1', 'server_id': 'server'}
            if route == 'GetCurrentStatus': return {'backend_status': {'status': 'running'}}
            if route == 'ListT2IParams':
                return {'list': [{'id': key} for key in required if not self.missing or key not in {'steps', 'not-allowed'}]}
            if route == 'ListBackends': return {'0': {'id': '0', 'type': 'comfyui_selfstart', 'enabled': self.enabled, 'status': 'running'}}
            raise AssertionError(route)

    transport = Transport(); transport.missing = True
    with pytest.raises(SwarmCompatibilityError) as raised:
        SwarmLocalAdapter(transport.endpoint, transport=transport).probe()
    assert raised.value.reason_code == 'parameter_missing'
    assert raised.value.missing_parameters == ('steps',)
    assert 'not-allowed' not in str(raised.value)

    transport = Transport(); transport.enabled = False
    with pytest.raises(ValueError, match='No running local managed Comfy backend') as raised:
        SwarmLocalAdapter(transport.endpoint, transport=transport).probe()
    assert not isinstance(raised.value, SwarmCompatibilityError)


def test_expected_swarm_server_identity_refuses_replaced_loopback_before_probe():
    from core.generation_execution import SwarmLocalAdapter

    class Transport:
        endpoint = "http://127.0.0.1:7803"

        def __init__(self):
            self.server_id = "reviewed-server"
            self.calls = []

        def post(self, route, payload):
            self.calls.append(route)
            assert route == "GetNewSession"
            return {"session_id": "fixture", "version": "synthetic", "server_id": self.server_id}

    transport = Transport()
    adapter = SwarmLocalAdapter(transport.endpoint, transport=transport, expected_server_id="reviewed-server")
    assert adapter._session()["server_id"] == "reviewed-server"
    adapter.capabilities = {"synthetic": "previous check"}
    adapter.resource_observation = {"synthetic": "previous resources"}
    transport.server_id = "replacement-server"
    with pytest.raises(ValueError, match="server identity changed"):
        adapter.probe()
    assert adapter.capabilities is None and adapter.resource_observation is None
    assert transport.calls == ["GetNewSession", "GetNewSession"]


def test_adapter_probe_failure_revokes_prior_capabilities_before_any_model_access(monkeypatch, tmp_path):
    from core.generation_execution import SwarmCompatibilityError, SwarmLocalAdapter

    required = ('prompt', 'negativeprompt', 'model', 'width', 'height', 'seed', 'steps', 'cfgscale',
                'sampler', 'scheduler', 'donotsave', 'exactbackendid', 'automaticvae')
    class Transport:
        endpoint = 'http://127.0.0.1:7801'
        mode = 'ready'
        def post(self, route, payload):
            if self.mode == 'offline': raise ConnectionError('synthetic refusal')
            if route == 'GetNewSession': return {'session_id': 's', 'version': 'v1', 'server_id': 'server'}
            if route == 'GetCurrentStatus': return {'backend_status': {'status': 'running'}}
            if route == 'ListT2IParams': return {'list': [] if self.mode == 'malformed' else [{'id': key} for key in required]}
            if route == 'ListBackends': return {'0': {'id': '0', 'type': 'comfyui_selfstart', 'enabled': True, 'status': 'running'}}
            raise AssertionError(route)

    transport = Transport()
    adapter = SwarmLocalAdapter(transport.endpoint, transport=transport)
    assert adapter.probe()['healthy']
    monkeypatch.setattr('core.generation_execution.inspect_model_resource', lambda *_args, **_kwargs: pytest.fail('model access'))
    for mode, error in (('malformed', SwarmCompatibilityError), ('offline', ConnectionError)):
        transport.mode = mode
        with pytest.raises(error):
            adapter.probe()
        assert adapter.capabilities is None
        with pytest.raises(ValueError, match='Check the local connection first'):
            adapter.bind_model('unreadable.safetensors', tmp_path / 'unreadable.safetensors', object())


def test_random_seed_choice_prepares_exact_payload_with_matching_stage_seed(adapter_contract):
    from core.annotation import GenerationStage
    adapter, registry, binding, plan = adapter_contract
    plan = plan.revise({'stages': [GenerationStage(seeds=[4]).to_dict()]})
    random = plan.choose_seed('random')
    prepared = adapter.prepare(random, binding, registry)
    assert random.request.seed != 4
    assert prepared['payload']['seed'] == random.request.seed
    assert random.request.stages[0].seeds == [random.request.seed]
    assert adapter.revalidate(prepared)['server_id'] == 'server'
    assert prepared['payload']['seed'] == random.request.seed


def test_adapter_safety_unknown_resources_stage_and_family_guards(adapter_contract):
    from core.annotation import GenerationStage
    adapter, registry, binding, plan = adapter_contract
    with pytest.raises(ValueError, match='readiness'):
        adapter.prepare(plan.revise({'safety_policy':{'policy_version':1,'state':'review_required','reviewed':False}}),binding,registry)
    with pytest.raises(ValueError, match='directives'):
        adapter.prepare(plan.revise({'positive_prompt':'<lora:unknown:1>'}),binding,registry)
    with pytest.raises(ValueError, match='seeds'):
        adapter.prepare(plan.revise({'stages':[GenerationStage(seeds=[99]).to_dict()]}),binding,registry)
    prepared_request = adapter.prepare(plan,binding,registry)
    adapter.transport.family = 'sd1'
    with pytest.raises(ValueError, match='identity changed'):
        adapter.revalidate(prepared_request)


def test_normal_ingest_transfer_keeps_generation_family_then_records_outcome(tmp_path):
    from core import IngestImportPlanningService, LibraryProfile, LibraryProfileRegistry, LibraryRole, MoveHistoryService
    service=GenerationExecutionService(tmp_path/'generation',ImmediateJobs())
    result=service.submit(FakeAdapter(),prepared(),confirmed=True).result
    source=Path(result['outputs'][0]['path'])
    ingest=tmp_path/'ingest'; ingest.mkdir()
    registry=LibraryProfileRegistry((LibraryProfile.create('Synthetic test scope',tmp_path,LibraryRole.LOCAL_ONLY),))
    moves=MoveHistoryService(tmp_path/'move-history.json')
    planner=IngestImportPlanningService(ingest,library_registry=registry,transfers=moves)
    plan=planner.preview_files([source])
    assert not plan.errors and len(plan.ready('copy'))==1
    item=plan.ready('copy')[0]
    moves.copy(source,item.destination,reason='Add Images: Copy to Ingest',preview=item.copy_plan,collision_policy='error',
               boundary_decision=plan.boundary_decision,boundary_confirmed=True,
               source_profile_ids=(item.source_profile.stable_id,),destination_profile_id=plan.destination_profile.stable_id)
    observation=service.record_outcome(result['job_id'],'mixed','Synthetic review only',
        ingest_identity={'path':str(ingest/source.name)},ingest_history=moves)
    assert observation['request_fingerprint']==result['fingerprint']


def test_dashboard_job_reopen_durable_recovery_and_normal_ingest(tmp_path, monkeypatch):
    """One real shared-job/receipt/Qt path; only the generator transport is fake."""
    from threading import Event
    import time
    from PySide6.QtWidgets import QApplication, QWidget, QListWidget
    from core import IngestImportPlanningService, LibraryProfile, LibraryProfileRegistry, LibraryRole, MoveHistoryService
    from core.background_jobs import BackgroundJobManager
    from core.image_record import ImageRecord
    from core.swarm_runtime import SwarmSnapshot, SwarmRuntimeManager
    from qt_app import generation_workflow as workflow
    from qt_app.main_window import TagManagerWindow
    from qt_app.pages import DashboardPage

    app = QApplication.instance() or QApplication([])
    release = Event()
    entered = Event()

    class PausedAdapter(FakeAdapter):
        def events(self, payload, **kwargs):
            entered.set()
            if not release.wait(10):
                raise TimeoutError("Synthetic test did not release its generator")
            yield from super().events(payload, **kwargs)

    def until(condition):
        deadline = time.monotonic() + 6
        while not condition() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.005)
        assert condition()

    jobs = BackgroundJobManager()
    host = QWidget()
    profile = LibraryProfile.create("Synthetic local fixture", tmp_path, LibraryRole.LOCAL_ONLY)
    registry = LibraryProfileRegistry((profile,))
    host.state = SimpleNamespace(jobs=jobs, settings=SimpleNamespace(library_registry=lambda: registry))
    host.open_swarm_setup = lambda: pytest.fail("No Setup or runtime action is expected")
    host.navigation = QListWidget(); host.navigation.addItems(["Dashboard", "Ingest"])
    ingest = tmp_path / "ingest"; ingest.mkdir()
    transfers = MoveHistoryService(tmp_path / "transfers.json")
    host.state.moves = transfers
    planner = IngestImportPlanningService(ingest, library_registry=registry, transfers=transfers)
    previews = []
    def preview(kind, paths, *, preserve_source=False, verified_versions=()):
        assert kind == "files"
        assert preserve_source
        assert len(verified_versions) == 1
        planner.preserve_source = preserve_source
        planner.verified_versions = verified_versions
        previews.append(planner.preview_files(paths))
        return True
    host.ingest_page = SimpleNamespace(_start_ingest_import_preview=preview)
    monkeypatch.setattr(workflow, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    ready = SwarmSnapshot("ready", "Ready", "Synthetic ready backend", True)
    monkeypatch.setattr(SwarmRuntimeManager, "snapshot", lambda self: ready)
    dashboard = DashboardPage(host)
    dashboard.generation_requested.connect(lambda: TagManagerWindow.open_generation_workspace(host))
    adapter = PausedAdapter()
    dialog = None
    try:
        workflow.open_generation_workspace(host)
        dialog = host._generation_dialog
        until(lambda: not dialog._pending)
        assert dialog.ingest_history is transfers
        assert adapter.calls == 0 and not dialog.receipt and not dialog._submitted_job_id
        dialog.seed_mode.setCurrentIndex(dialog.seed_mode.findData("specific"))
        dialog.seed.setText("12")
        dialog.adapter = adapter
        dialog.safety_ack.setChecked(True)
        dialog.prepared = prepared()
        dialog.submit_reviewed()
        until(lambda: entered.is_set() and bool(dialog._submitted_job_id) and not dialog._pending)
        manager_id = dialog._submitted_job_id
        dialog.close()
        assert not dialog._closed and not dialog.isVisible()
        release.set()
        until(lambda: bool(dialog.receipt) and dialog.receipt.get("state") == "verified")
        receipt = deepcopy(dialog.receipt)
        assert adapter.calls == 1
        dashboard.set_swarm_status(SwarmSnapshot("busy", "Busy", "Synthetic server work", True, active_jobs=1))
        workflow.open_generation_workspace(host)
        assert host._generation_dialog is dialog and dialog.isVisible()
        assert dialog._submitted_job_id == manager_id and dialog.receipt == receipt
        until(lambda: jobs.get(manager_id).state == "complete")
        dialog.close()
        # Valid draft retention is asynchronous; closing completes after save.
        until(lambda: dialog._closed)

        # A new workspace discovers durable history while offline. Opening and
        # local verified recovery must never contact the old generator again.
        dashboard.set_swarm_status(SwarmSnapshot("offline", "Offline", "Synthetic offline", True))
        workflow.open_generation_workspace(host)
        reopened = host._generation_dialog
        assert reopened is not dialog
        dialog = reopened
        until(lambda: not dialog._pending and dialog.history_choice.count() == 1)
        assert dialog.adapter is None and dialog.receipt is None and adapter.calls == 1
        assert dialog.tabs.currentIndex() == 3
        service = GenerationExecutionService(dialog.storage_root, jobs)
        current = service._read(receipt["job_id"])
        current["external_review_note"] = "Updated after Recent Jobs loaded"
        service._write(current)
        dialog.recover_button.click()
        until(lambda: not dialog._pending and "Refresh Recent Jobs" in dialog.status.text())
        assert dialog.receipt is None and adapter.calls == 1
        assert service._read(receipt["job_id"]) == current
        dialog.history_button.click()
        until(lambda: not dialog._pending and dialog.history_choice.currentData() == current)
        dialog.recover_button.click()
        until(lambda: not dialog._pending and bool(dialog.receipt))
        assert dialog.receipt["state"] == "verified" and adapter.calls == 1
        dialog.preview_verified_result()
        until(lambda: not dialog._pending)
        assert not dialog.result_preview.viewer.image_label.pixmap().isNull()
        dialog.send_verified_to_ingest()
        until(lambda: len(previews) == 1)
        assert host.navigation.currentRow() == 1
        plan = previews[0]
        assert not plan.errors and len(plan.ready("copy")) == 1 and not plan.ready("move")
        item = plan.ready("copy")[0]
        assert len(item.copy_plan.expected_hashes) == 2
        source = Path(receipt["outputs"][0]["path"])
        assert item.source == source
        transfers.copy(source, item.destination, preview=item.copy_plan, collision_policy="error",
            reason="Add Images: Copy to Ingest",
            boundary_decision=plan.boundary_decision, boundary_confirmed=True,
            source_profile_ids=(item.source_profile.stable_id,), destination_profile_id=plan.destination_profile.stable_id)
        imported = ImageRecord(item.destination / source.name)
        assert imported.annotation.review_status == "needs_review"
        assert imported.annotation.source["generation_job"] == receipt["job_id"]
        assert not imported.annotation.sdxl_tags and not imported.annotation.plain_language
        assert source.is_file()
        service = GenerationExecutionService(tmp_path / "generation", jobs)
        observation = service.record_outcome(receipt["job_id"], "useful", "Synthetic end-to-end review",
            ingest_identity={"path": str(imported.image_path)}, ingest_history=transfers)
        assert observation["authority"] == "reviewed_generation_observation"
    finally:
        release.set()
        jobs.shutdown(wait=True, timeout=5)
        app.processEvents()
        if dialog is not None:
            # Cleanup must not open a modal and hide an earlier assertion.
            dialog.confirm_draft_loss = lambda *args, **kwargs: True
            dialog.close()
        dashboard.close(); host.navigation.close(); host.close(); app.processEvents()
