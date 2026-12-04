"""Synthetic durable video submission tests; no native runtime or user assets."""
from __future__ import annotations

from copy import deepcopy
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.video_generation import (
    ImageSourceReference, Rational, TemporalTiming, VideoGenerationRequest, VideoSourceAsset,
)
from core.video_generation_execution import VideoExecutionService, _digest


RAW = b"synthetic video bytes"
SOURCE = ImageSourceReference("a" * 64, 24, "b" * 64, "c" * 64)


def prepared(*, image=False, review=False):
    request = VideoGenerationRequest(
        task="i2v" if image else "t2v", model_resource_id="sha256:" + "d" * 64,
        positive_prompt="A moving scene", negative_prompt="", goal="", motion="", camera="",
        width=64, height=64, frame_count=5, fps=Rational(24, 1), seed=7,
        source_image=SOURCE if image else None,
    )
    graph = {"7": {"class_type": "SaveVideo", "inputs": {}}}
    manifest = {"request": request.to_dict(), "resources": [],
                "uploaded_image": ({"source_sha256": SOURCE.sha256,
                    "source_state_sha256": SOURCE.source_state_sha256,
                    "byte_length": SOURCE.byte_length, "transform_sha256": SOURCE.transform_sha256}
                    if image else None), "output_token": "ownedtoken"}
    plan = {"graph": graph, "manifest": manifest, "translation_report": {},
            "requires_review": review}
    plan["fingerprint"] = _digest({key: plan[key] for key in
                                   ("graph", "manifest", "translation_report")})
    return {"graph_plan": plan, "reviewed_loss": False}


def verify(path, request):
    raw = Path(path).read_bytes()
    asset = VideoSourceAsset(
        "generated", hashlib.sha256(raw).hexdigest(), len(raw), "v:0",
        TemporalTiming(Rational(1, 24), 0, 5, Rational(24, 1), duration_ticks=5),
        {"synthetic": True}, {"decoder": "stub"}, "local_only",
    )
    return {"source_asset": asset.to_dict(), "decoder_evidence": {"stub": True}}


class Job:
    cancel_requested = False

    def update(self, **kwargs):
        pass


class Jobs:
    def submit(self, title, work, **kwargs):
        self.submit_options = kwargs
        self.job = Job()
        try:
            self.result = work(self.job)
            self.error = None
        except Exception as exc:
            self.result = None
            self.error = exc
        return self.job


class Transport:
    def __init__(self):
        self.submissions = []
        self.histories = []
        self.queues = []
        self.cancelled = []
        self.on_submit = None
        self.on_cancel = None

    def submit(self, graph, *, prompt_id, client_id, manifest):
        from uuid import UUID
        assert prompt_id == str(UUID(prompt_id))
        assert UUID(prompt_id).hex == manifest['job_id']
        self.submissions.append((deepcopy(graph), prompt_id, client_id, deepcopy(manifest)))
        if self.on_submit:
            self.on_submit()

    def history(self, prompt_id):
        if self.histories:
            return self.histories.pop(0)
        return {}

    def queue(self):
        if self.queues:
            return self.queues.pop(0)
        return {"queue_running": [], "queue_pending": []}

    def cancel(self, prompt_id, *, running):
        self.cancelled.append((prompt_id, running))
        if self.on_cancel:
            self.on_cancel()

    def download_output(self, descriptor, *, output_token):
        return RAW


class Adapter:
    def __init__(self, transport):
        self.transport = transport
        self.revalidated = []
        self.uploaded = []

    def revalidate(self, prepared):
        self.revalidated.append(deepcopy(prepared))

    def upload_source(self, prepared):
        self.uploaded.append(deepcopy(prepared))
        return {"uploaded": True} if prepared["graph_plan"]["manifest"]["uploaded_image"] else None


def service(tmp_path, verifier=verify):
    jobs = Jobs()
    return VideoExecutionService(tmp_path, jobs, verify_output=verifier,
                                 poll_interval=0, timeout=0.03), jobs


def success_history(transport, *, mutation=None):
    graph, job_id, _, manifest = transport.submissions[0]
    entry = {"prompt": [0, job_id, graph, {"collectigen": manifest}],
             "status": {"completed": True, "status_str": "success"},
             "outputs": {"7": {"images": [{"filename": "collectigen_ownedtoken_00001.mp4",
                "subfolder": "video", "type": "output"}]}}}
    if mutation:
        mutation(entry)
    return {job_id: entry}


def test_requires_explicit_confirmation_and_review(tmp_path):
    svc, _ = service(tmp_path)
    transport = Transport()
    adapter = Adapter(transport)
    with pytest.raises(ValueError, match="Explicit"):
        svc.submit(adapter, prepared())
    with pytest.raises(ValueError, match="Review"):
        svc.submit(adapter, prepared(review=True), confirmed=True)
    assert not transport.submissions


def test_receipt_precedes_upload_and_lost_ack_never_resubmits(tmp_path):
    svc, jobs = service(tmp_path)
    transport = Transport()
    adapter = Adapter(transport)

    def check_upload(frozen):
        job_id = frozen["execution_identity"]["job_id"]
        receipt = svc._load(job_id)
        assert receipt["state"] == "uploading"
        assert receipt["attempt_id"] == frozen["execution_identity"]["attempt_id"]
        return {"uploaded": True}

    adapter.upload_source = check_upload
    transport.on_submit = lambda: (_ for _ in ()).throw(ConnectionError("ACK lost"))
    svc.submit(adapter, prepared(image=True), confirmed=True)
    assert isinstance(jobs.error, ConnectionError)
    job_id = transport.submissions[0][3]["job_id"]
    assert svc._load(job_id)["state"] == "outcome_unknown"
    assert svc.recover(job_id, adapter)["state"] == "outcome_unknown"
    assert len(transport.submissions) == 1
    assert transport.submissions[0][3]["source_image"] == SOURCE.to_dict()


def test_exact_history_decoder_and_handoff(tmp_path):
    svc, jobs = service(tmp_path)
    transport = Transport()
    adapter = Adapter(transport)
    transport.on_submit = lambda: transport.histories.append(success_history(transport))
    svc.submit(adapter, prepared(image=True), confirmed=True)
    assert jobs.error is None
    receipt = jobs.result
    assert receipt["state"] == "verified"
    output = svc.verified_video_outputs(receipt)[0]
    assert output["generation"]["attempt_id"] == receipt["attempt_id"]
    assert output["generation"]["source_image"] == SOURCE.to_dict()
    assert Path(output["output_receipt"]["path"]).is_file()
    assert hashlib.sha256(Path(output["output_receipt"]["path"]).read_bytes()).hexdigest() == output["output_receipt"]["sha256"]
    assert "output_receipt" not in svc._load(receipt["job_id"])["outputs"][0]
    assert svc.recover(receipt["job_id"], adapter)["state"] == "verified"
    assert len(transport.submissions) == 1


def test_typed_decoder_result_is_accepted(tmp_path):
    def typed_verify(path, request):
        value = verify(path, request)
        return SimpleNamespace(asset=VideoSourceAsset.from_dict(value["source_asset"]),
                               decoder_evidence=value["decoder_evidence"])
    svc, jobs = service(tmp_path, verifier=typed_verify)
    transport = Transport()
    transport.on_submit = lambda: transport.histories.append(success_history(transport))
    svc.submit(Adapter(transport), prepared(), confirmed=True)
    assert jobs.error is None
    assert svc.verified_video_outputs(jobs.result)[0]["decoder_evidence"] == {"stub": True}


@pytest.mark.parametrize("mutation", [
    lambda h: h["prompt"][3]["collectigen"].update(attempt_id="foreign"),
    lambda h: h["prompt"].__setitem__(2, {}),
    lambda h: h["outputs"].update(foreign={"images": []}),
    lambda h: h["outputs"]["7"]["images"].append({"filename": "foreign.mp4"}),
    lambda h: h["outputs"]["7"]["images"][0].update(filename="foreign.mp4"),
])
def test_foreign_history_never_verifies(tmp_path, mutation):
    svc, jobs = service(tmp_path)
    transport = Transport()
    adapter = Adapter(transport)
    transport.on_submit = lambda: transport.histories.append(success_history(transport, mutation=mutation))
    svc.submit(adapter, prepared(), confirmed=True)
    assert jobs.error is not None
    job_id = transport.submissions[0][3]["job_id"]
    assert svc._load(job_id)["state"] == "outcome_unknown"
    assert not (tmp_path / job_id / "result.mp4").exists()


def test_decoder_failure_holds_output_and_stale_receipt_rejected(tmp_path):
    def fail(path, request):
        raise ValueError("bad decode")
    svc, jobs = service(tmp_path, verifier=fail)
    transport = Transport()
    transport.on_submit = lambda: transport.histories.append(success_history(transport))
    svc.submit(Adapter(transport), prepared(), confirmed=True)
    assert isinstance(jobs.error, ValueError)
    job_id = transport.submissions[0][3]["job_id"]
    receipt = svc._load(job_id)
    assert receipt["state"] == "outcome_unknown"
    assert (tmp_path / job_id / "result.mp4").read_bytes() == RAW
    with pytest.raises(ValueError, match="Recheck"):
        svc.verified_video_outputs(receipt)


def test_decoder_cannot_change_retained_bytes_during_verification(tmp_path):
    def mutate(path, request):
        value = verify(path, request)
        Path(path).write_bytes(b"mutated after decode")
        return value
    svc, jobs = service(tmp_path, verifier=mutate)
    transport = Transport()
    transport.on_submit = lambda: transport.histories.append(success_history(transport))
    svc.submit(Adapter(transport), prepared(), confirmed=True)
    assert isinstance(jobs.error, ValueError)
    assert svc._load(transport.submissions[0][3]["job_id"])["state"] == "outcome_unknown"


def test_queued_cancel_requires_absence_from_queue_and_history(tmp_path):
    svc, jobs = service(tmp_path)
    transport = Transport()
    def on_submit():
        job_id = transport.submissions[0][1]
        jobs.job.cancel_requested = True
        transport.queues = [
            {"queue_running": [], "queue_pending": [[0, job_id]]},
            {"queue_running": [], "queue_pending": []},
        ]
    transport.on_submit = on_submit
    svc.submit(Adapter(transport), prepared(), confirmed=True)
    assert jobs.error is None
    assert jobs.result["state"] == "cancelled"


def test_queued_cancel_race_does_not_claim_cancelled_when_running(tmp_path):
    svc, jobs = service(tmp_path)
    transport = Transport()
    adapter = Adapter(transport)
    transport.on_submit = lambda: setattr(jobs.job, "cancel_requested", True)
    transport.queues = [
        {"queue_running": [], "queue_pending": [[0, "placeholder"]]},
        {"queue_running": [], "queue_pending": [[0, "placeholder"]]},
    ]
    # Populate the exact prompt ID after the service saves and submits it.
    def on_submit():
        job_id = transport.submissions[0][1]
        jobs.job.cancel_requested = True
        transport.queues = [
            {"queue_running": [], "queue_pending": [[0, job_id]]},
            {"queue_running": [[0, job_id]], "queue_pending": []},
        ]
        transport.histories = [{}, {}]
    transport.on_submit = on_submit
    svc.submit(adapter, prepared(), confirmed=True)
    job_id = transport.submissions[0][1]
    assert transport.cancelled == [(job_id, False)]
    assert svc._load(transport.submissions[0][3]["job_id"])["state"] == "outcome_unknown"


def test_recovery_accepts_exact_later_history_without_resubmit(tmp_path):
    svc, jobs = service(tmp_path)
    transport = Transport()
    adapter = Adapter(transport)
    transport.on_submit = lambda: (_ for _ in ()).throw(ConnectionError("ACK lost"))
    svc.submit(adapter, prepared(), confirmed=True)
    job_id = transport.submissions[0][3]["job_id"]
    transport.histories = [success_history(transport)]
    recovered = svc.recover(job_id, adapter)
    assert recovered["state"] == "verified"
    assert len(transport.submissions) == 1
    handoff = svc.verified_video_outputs(recovered)
    changed = deepcopy(recovered)
    changed["updated_at"] = "stale"
    with pytest.raises(ValueError, match="Recheck"):
        svc.verified_video_outputs(changed)
    Path(handoff[0]["path"]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        svc.verified_video_outputs(recovered)


@pytest.mark.parametrize("exception_type,message", [
    ("torch.OutOfMemoryError", "CUDA out of memory"),
    ("RuntimeError", "CUDA out of memory"),
    ("OSError", "[Errno 28] No space left on device"),
])
def test_native_resource_failure_retains_evidence_without_resubmission(
        tmp_path, exception_type, message):
    svc, jobs = service(tmp_path)
    transport = Transport()
    adapter = Adapter(transport)

    def failed(entry):
        entry["status"] = {"completed": False, "status_str": "error", "messages": [
            ["execution_error", {"exception_type": exception_type,
                                 "exception_message": message}]]}
        entry["outputs"] = {}

    transport.on_submit = lambda: transport.histories.append(
        success_history(transport, mutation=failed))
    svc.submit(adapter, prepared(), confirmed=True)
    assert jobs.error is None
    receipt = jobs.result
    assert receipt["state"] == "failed"
    assert jobs.submit_options["reclaim_ai_runtime"] is True
    assert jobs.submit_options["resource"] == "gpu"
    assert receipt.get("failure_class") == ("out_of_memory" if "out of memory" in message else None)
    assert receipt["raw_runtime_history"]["status"]["messages"][0][1] == {
        "exception_type": exception_type, "exception_message": message}
    assert not receipt["outputs"]
    assert not (tmp_path / receipt["job_id"] / "result.mp4").exists()
    assert svc.recover(receipt["job_id"], adapter) == receipt
    assert len(transport.submissions) == 1
    if receipt.get("failure_class"):
        changed = deepcopy(receipt)
        changed["failure_class"] = "other"
        with pytest.raises(ValueError, match="failure classification"):
            svc._validate_receipt(changed)


def test_worker_observes_zero_vram_after_reclaim_and_blocks_before_native_submit(tmp_path):
    svc, jobs = service(tmp_path)
    transport = Transport()

    class MemoryAdapter(Adapter):
        def revalidate(self, exact_prepared):
            super().revalidate(exact_prepared)
            available = 8 if len(self.revalidated) == 1 else 0
            return {"status": "measured", "available_vram_gib": available,
                    "total_vram_gib": 16, "observed_at": "2026-09-17T00:00:00+00:00"}

    adapter = MemoryAdapter(transport)
    svc.submit(adapter, prepared(), confirmed=True)
    assert jobs.error is None
    receipt = jobs.result
    assert receipt["state"] == "failed"
    assert receipt["failure_class"] == "insufficient_vram"
    assert receipt["memory_at_execution"]["available_vram_gib"] == 0
    assert receipt["request_fingerprint"] == _digest(receipt["prepared"])
    assert not transport.submissions and not adapter.uploaded
    assert svc.recover(receipt["job_id"], adapter) == receipt


def test_local_disk_full_recovers_exact_output_without_resubmission(tmp_path, monkeypatch):
    import errno
    import core.video_generation_execution as execution

    svc, jobs = service(tmp_path)
    transport = Transport()
    adapter = Adapter(transport)
    transport.on_submit = lambda: transport.histories.append(success_history(transport))
    original = execution.atomic_verified_bytes

    def disk_full(path, raw, **kwargs):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(execution, "atomic_verified_bytes", disk_full)
    svc.submit(adapter, prepared(), confirmed=True)
    assert isinstance(jobs.error, OSError) and jobs.error.errno == errno.ENOSPC
    job_id = transport.submissions[0][3]["job_id"]
    assert svc._load(job_id)["state"] == "outcome_unknown"
    assert not (tmp_path / job_id / "result.mp4").exists()
    monkeypatch.setattr(execution, "atomic_verified_bytes", original)
    transport.histories = [success_history(transport)]
    recovered = svc.recover(job_id, adapter)
    assert recovered["state"] == "verified"
    assert Path(svc.verified_video_outputs(recovered)[0]["path"]).read_bytes() == RAW
    assert len(transport.submissions) == 1


def usage_fixture(tmp_path, *, enabled=True, verifier=verify):
    from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
    from core.model_usage import ModelUsageService
    from test_comfy_video_runtime import _tensor
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    bindings = []
    for index, (slot, role) in enumerate((("transformer", "unet"), ("text_encoder", "text_encoder"), ("vae", "vae"))):
        path = tmp_path / "models" / (slot + ".safetensors")
        _tensor(path, index)
        key = registry.register(inspect_model_resource(path), role=role, family="Wan2.2",
            expected_registry=registry.snapshot()[1])
        bindings.append({"role": slot, "resource_id": key, "file_name": path.name})
    control = ModelUsageService(registry)
    control.set_enabled(enabled)
    exact = prepared()
    plan = exact["graph_plan"]
    plan["manifest"]["resources"] = bindings
    plan["manifest"]["request"]["model_resource_id"] = bindings[0]["resource_id"]
    plan["manifest"]["request"]["resources"] = [row["resource_id"] for row in bindings[1:]]
    plan["fingerprint"] = _digest({key: plan[key] for key in ("graph", "manifest", "translation_report")})
    exact["runtime_fingerprint"] = "f" * 64
    context = {"owner_id": "collectigen.comfy-wan-runtime", "owner_version": "1", "protected_mode": True,
        "owner_locator": str(tmp_path / "owner" / "comfy-runtime-owner.json"), "execution_id": "1" * 32,
        "runtime_fingerprint": exact["runtime_fingerprint"], "resource_ids": sorted(row["resource_id"] for row in bindings),
        "required_set_digest": "2" * 64, "binding_digest": "3" * 64}
    class ProtectedAdapter(Adapter):
        def protected_usage_context(self, reviewed):
            return deepcopy(context)
    jobs, transport = Jobs(), Transport()
    adapter = ProtectedAdapter(transport)
    svc = VideoExecutionService(tmp_path / "jobs", jobs, verify_output=verifier,
        registry=registry, poll_interval=0, timeout=0.03)
    return svc, jobs, adapter, exact, control


def complete_usage(svc, jobs, adapter, exact):
    adapter.transport.on_submit = lambda: adapter.transport.histories.append(success_history(adapter.transport))
    svc.submit(adapter, exact, confirmed=True)
    assert jobs.error is None
    assert jobs.result["state"] == "verified"
    return jobs.result


def test_success_counts_complete_set_once_per_clip_and_recovery_does_not_resubmit(tmp_path):
    svc, jobs, adapter, exact, control = usage_fixture(tmp_path)
    receipt = complete_usage(svc, jobs, adapter, exact)
    assert receipt["model_usage"]["state"] == "recorded"
    assert control.summary()["retained_successes"] == 1
    assert {row["successful_use_count"] for row in control.summary()["resources"].values()} == {1}
    admission = deepcopy(receipt["model_usage"]["admission"])
    for _ in range(2):
        recovered = svc.recover(receipt["job_id"], adapter)
        assert recovered["model_usage"]["admission"] == admission
    assert len(adapter.transport.submissions) == 1
    adapter.transport = Transport()
    second = complete_usage(svc, jobs, adapter, exact)
    assert second["attempt_id"] != receipt["attempt_id"]
    assert second["model_usage"]["admission"] != admission
    assert control.summary()["retained_successes"] == 2


@pytest.mark.parametrize("action", ["disable", "reset", "disabled_then_enable"])
def test_usage_preferences_cannot_rebind_an_inflight_clip(tmp_path, action):
    svc, jobs, adapter, exact, control = usage_fixture(tmp_path, enabled=action != "disabled_then_enable")
    def submit():
        if action == "disable": control.set_enabled(False)
        elif action == "reset": control.reset()
        else: control.set_enabled(True)
        adapter.transport.histories.append(success_history(adapter.transport))
    adapter.transport.on_submit = submit
    svc.submit(adapter, exact, confirmed=True)
    assert jobs.error is None and jobs.result["state"] == "verified"
    original = deepcopy(jobs.result["model_usage"])
    control.set_enabled(True)
    svc.recover(jobs.result["job_id"], adapter)
    assert svc._load(jobs.result["job_id"])["model_usage"] == original
    assert control.summary()["retained_successes"] == 0


def test_manual_runtime_gets_no_usage_authority_even_with_registry(tmp_path):
    svc, jobs, adapter, exact, control = usage_fixture(tmp_path)
    manual = Adapter(adapter.transport)
    receipt = complete_usage(svc, jobs, manual, exact)
    assert "model_usage" not in receipt and "protected_usage_context" not in receipt["prepared"]
    assert control.summary()["retained_successes"] == control.summary()["pending_count"] == 0


@pytest.mark.parametrize("outcome", ["failed", "missing", "decoder", "cancelled"])
def test_non_successful_video_never_counts_usage(tmp_path, outcome):
    def decoder(path, request):
        if outcome == "decoder": raise ValueError("Synthetic decode failure")
        return verify(path, request)
    svc, jobs, adapter, exact, control = usage_fixture(tmp_path, verifier=decoder)
    def submit():
        if outcome == "missing": return
        if outcome == "cancelled":
            jobs.job.cancel_requested = True
            adapter.transport.queues = [{"queue_pending": [[0, adapter.transport.submissions[0][1]]], "queue_running": []},
                                        {"queue_pending": [], "queue_running": []}]
            return
        history = success_history(adapter.transport)
        if outcome == "failed": next(iter(history.values()))["status"] = {"completed": False, "status_str": "error"}
        adapter.transport.histories.append(history)
    adapter.transport.on_submit = submit
    svc.submit(adapter, exact, confirmed=True)
    job_id = adapter.transport.submissions[0][3]["job_id"]
    assert svc._load(job_id)["state"] in {"outcome_unknown", "failed", "cancelled"}
    assert control.summary()["retained_successes"] == 0
    assert len(adapter.transport.submissions) == 1


def test_lost_ack_recovery_uses_original_admission_and_exact_verified_output(tmp_path):
    svc, jobs, adapter, exact, control = usage_fixture(tmp_path)
    adapter.transport.on_submit = lambda: (_ for _ in ()).throw(ConnectionError("Synthetic lost ACK"))
    svc.submit(adapter, exact, confirmed=True)
    job_id = adapter.transport.submissions[0][3]["job_id"]
    original = deepcopy(svc._load(job_id)["model_usage"]["admission"])
    assert control.summary()["retained_successes"] == 0
    assert svc.recover(job_id, adapter)["state"] == "outcome_unknown"
    adapter.transport.histories.append(success_history(adapter.transport))
    recovered = svc.recover(job_id, adapter)
    assert recovered["state"] == "verified" and recovered["model_usage"]["admission"] == original
    assert control.summary()["retained_successes"] == 1 and len(adapter.transport.submissions) == 1


def test_usage_write_failure_preserves_verified_video_and_reconciles_once(tmp_path, monkeypatch):
    svc, jobs, adapter, exact, control = usage_fixture(tmp_path)
    monkeypatch.setattr(svc.model_usage, "record_success", lambda *a: (_ for _ in ()).throw(OSError("Synthetic registry busy")))
    receipt = complete_usage(svc, jobs, adapter, exact)
    assert receipt["model_usage"]["state"] == "retry_pending"
    assert svc.verified_video_outputs(receipt)
    assert control.summary()["retained_successes"] == 0
    reopened = VideoExecutionService(svc.root, Jobs(), verify_output=verify, registry=control.registry)
    recovered = reopened.recover(receipt["job_id"], adapter)
    assert recovered["model_usage"]["admission"] == receipt["model_usage"]["admission"]
    assert control.summary()["retained_successes"] == 1
    reopened.recover(receipt["job_id"], adapter)
    assert control.summary()["retained_successes"] == 1 and len(adapter.transport.submissions) == 1


def test_crash_after_usage_commit_does_not_double_count_on_recovery(tmp_path, monkeypatch):
    svc, jobs, adapter, exact, control = usage_fixture(tmp_path)
    transition = svc._transition
    def crash(receipt, state, **changes):
        if changes.get("model_usage", {}).get("state") == "recorded":
            raise OSError("Synthetic crash before local receipt update")
        return transition(receipt, state, **changes)
    monkeypatch.setattr(svc, "_transition", crash)
    adapter.transport.on_submit = lambda: adapter.transport.histories.append(success_history(adapter.transport))
    svc.submit(adapter, exact, confirmed=True)
    assert isinstance(jobs.error, OSError)
    job_id = adapter.transport.submissions[0][3]["job_id"]
    assert svc._load(job_id)["state"] == "verified" and control.summary()["retained_successes"] == 1
    reopened = VideoExecutionService(svc.root, Jobs(), verify_output=verify, registry=control.registry)
    result = reopened.recover(job_id, adapter)
    assert result["model_usage"]["state"] == "already_recorded"
    assert control.summary()["retained_successes"] == 1


def test_crash_before_admission_token_persistence_never_readmits_or_submits(tmp_path, monkeypatch):
    svc, jobs, adapter, exact, control = usage_fixture(tmp_path)
    transition = svc._transition
    def crash(receipt, state, **changes):
        if changes.get("model_usage", {}).get("admission") is not None:
            raise OSError("Synthetic crash before admission persistence")
        return transition(receipt, state, **changes)
    monkeypatch.setattr(svc, "_transition", crash)
    svc.submit(adapter, exact, confirmed=True)
    assert isinstance(jobs.error, OSError) and not adapter.transport.submissions
    job_id = adapter.revalidated[0]["execution_identity"]["job_id"]
    original = svc._load(job_id)
    assert original["model_usage"]["state"] == "attempting"
    control.reset()
    recovered = svc.recover(job_id, adapter)
    assert recovered == original and control.summary()["pending_count"] == 0


def test_original_admission_cannot_be_replaced_or_verified_bytes_changed(tmp_path, monkeypatch):
    svc, jobs, adapter, exact, control = usage_fixture(tmp_path)
    monkeypatch.setattr(svc.model_usage, "record_success", lambda *a: (_ for _ in ()).throw(OSError("Retry later")))
    receipt = complete_usage(svc, jobs, adapter, exact)
    changed = deepcopy(receipt["model_usage"])
    changed["admission"]["sequence"] += 1
    with pytest.raises(ValueError, match="original successful-use admission"):
        svc._transition(receipt, "verified", model_usage=changed)
    Path(receipt["outputs"][0]["path"]).write_bytes(b"modified output")
    reopened = VideoExecutionService(svc.root, Jobs(), verify_output=verify, registry=control.registry)
    with pytest.raises(ValueError, match="changed"):
        reopened.recover(receipt["job_id"], adapter)
    assert control.summary()["retained_successes"] == 0
