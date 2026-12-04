"""Synthetic video generation-to-Ingest continuity across the real services."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
from pathlib import Path
from uuid import UUID

import av
from PIL import Image
import pytest

from core.edit_service import MoveHistoryService
from core.external_write_policy import ExternalWritePolicy
from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
from core.video_asset import VideoAssetRecord, companion_path
from core.video_decoder import iter_video_preview_frames, verify_video_output
from core.video_generation import ImageSourceReference, Rational, VideoGenerationRequest, VideoSourceAsset
from core.video_generation_execution import VideoExecutionService, _digest
from core.video_ingest import VideoIngestService


def _mp4(path: Path) -> bytes:
    with av.open(str(path), "w", format="mp4") as output:
        stream = output.add_stream("libx264", rate=24)
        stream.width, stream.height, stream.pix_fmt = 64, 64, "yuv420p"
        stream.options = {"preset": "ultrafast", "bf": "0"}
        for point in range(4):
            frame = av.VideoFrame.from_image(Image.new("RGB", (64, 64), (point * 40, 20, 90)))
            frame.pts, frame.time_base = point, Fraction(1, 24)
            for packet in stream.encode(frame):
                output.mux(packet)
        for packet in stream.encode(None):
            output.mux(packet)
    return path.read_bytes()


class _Job:
    cancel_requested = False

    def update(self, **kwargs):
        del kwargs


class _Jobs:
    def submit(self, title, work, **kwargs):
        del title, kwargs
        self.error = self.result = None
        try:
            self.result = work(_Job())
        except Exception as exc:
            self.error = exc
        return _Job()


class _NativeTransport:
    def __init__(self, raw: bytes):
        self.raw = raw
        self.submissions = []

    def submit(self, graph, *, prompt_id, client_id, manifest):
        self.submissions.append((deepcopy(graph), prompt_id, client_id, deepcopy(manifest)))

    def history(self, prompt_id):
        graph, submitted_id, _client, manifest = self.submissions[0]
        assert prompt_id == submitted_id
        return {prompt_id: {"prompt": [0, prompt_id, graph, {"collectigen": manifest}],
            "status": {"completed": True, "status_str": "success"},
            "outputs": {"7": {"images": [{"filename": "collectigen_ownedtoken_00001.mp4",
                "subfolder": "video", "type": "output"}]}}}}

    def download_output(self, descriptor, *, output_token):
        assert descriptor == {"filename": "collectigen_ownedtoken_00001.mp4",
            "subfolder": "video", "type": "output"}
        assert output_token == "ownedtoken"
        return self.raw


class _Adapter:
    def __init__(self, transport):
        self.transport = transport

    def revalidate(self, prepared):
        request = VideoGenerationRequest.from_dict(prepared["graph_plan"]["manifest"]["request"])
        bindings = prepared["graph_plan"]["manifest"]["resources"]
        assert request.model_resource_id == "sha256:" + "d" * 64
        assert {item["role"] for item in bindings} == {"transformer", "text_encoder", "vae"}
        assert all(len(item["sha256"]) == 64 for item in bindings)

    def upload_source(self, prepared):
        upload = prepared["graph_plan"]["manifest"]["uploaded_image"]
        return {"source_sha256": upload["source_sha256"]} if upload else None


def _prepared(tmp_path: Path, *, image: bool):
    source_file = tmp_path / "original.png"
    source_file.write_bytes(b"synthetic original image; must remain unchanged")
    original_bytes = source_file.read_bytes()
    lineage = {"asset_id": "synthetic-original", "revision": 3,
        "source_hash": hashlib.sha256(original_bytes).hexdigest()}
    source = ImageSourceReference(hashlib.sha256(original_bytes).hexdigest(),
        len(original_bytes), "b" * 64, "c" * 64,
        {"original_lineage": lineage}) if image else None
    request = VideoGenerationRequest(
        task="i2v" if image else "t2v", model_resource_id="sha256:" + "d" * 64,
        positive_prompt="A synthetic moving color square", negative_prompt="",
        goal="Test connected video return", motion="gentle motion", camera="fixed",
        width=64, height=64, frame_count=4, fps=Rational(24, 1), seed=7,
        source_image=source,
    )
    bindings = [{"role": role, "sha256": value * 64}
        for role, value in (("transformer", "d"), ("text_encoder", "e"), ("vae", "f"))]
    manifest = {"request": request.to_dict(), "resources": bindings,
        "uploaded_image": ({"source_sha256": source.sha256,
            "source_state_sha256": source.source_state_sha256,
            "byte_length": source.byte_length, "transform_sha256": source.transform_sha256}
            if source else None), "output_token": "ownedtoken"}
    graph = {"7": {"class_type": "SaveVideo", "inputs": {}}}
    plan = {"graph": graph, "manifest": manifest, "translation_report": {},
        "requires_review": False}
    plan["fingerprint"] = _digest({key: plan[key] for key in
        ("graph", "manifest", "translation_report")})
    return {"graph_plan": plan, "reviewed_loss": False}, request, source_file, original_bytes


def _verified_run(tmp_path: Path, *, image: bool):
    tmp_path.mkdir(parents=True, exist_ok=True)
    raw = _mp4(tmp_path / "native-result.mp4")
    prepared, request, source_file, original_bytes = _prepared(tmp_path, image=image)
    jobs = _Jobs()
    root = tmp_path / "retained-jobs"
    transport = _NativeTransport(raw)
    adapter = _Adapter(transport)
    service = VideoExecutionService(root, jobs,
        verify_output=lambda path, expected: verify_video_output(path, expected,
            allowed_root=Path(path).parent), poll_interval=0, timeout=1)
    service.submit(adapter, prepared, confirmed=True)
    assert jobs.error is None, jobs.error
    receipt = jobs.result
    assert receipt["state"] == "verified"
    assert len(transport.submissions) == 1
    return service, receipt, adapter, request, source_file, original_bytes, raw


def _ingest(service, receipt, root: Path, history_path: Path):
    output = service.verified_video_outputs(receipt)[0]
    receipt_path = Path(output["output_receipt"]["path"])
    ingest_root = root / "ingest"
    ingest_root.mkdir(exist_ok=True)
    registry = LibraryProfileRegistry((
        LibraryProfile.create("Generated", service.root, LibraryRole.LOCAL_ONLY),
        LibraryProfile.create("Ingest", ingest_root, LibraryRole.LOCAL_ONLY),
    ))

    def exact_output(selected_path):
        assert selected_path == receipt_path
        return service.verified_video_outputs(receipt)

    ingest = VideoIngestService(exact_output, MoveHistoryService(history_path),
        library_registry=registry, external_write_policy=ExternalWritePolicy())
    return ingest, receipt_path, Path(output["path"]), ingest_root, output


@pytest.mark.parametrize("image", [False, True], ids=["T2V", "I2V"])
def test_execution_receipt_ingest_restart_and_playback_agree(tmp_path, image):
    service, receipt, adapter, request, original, original_bytes, raw = _verified_run(
        tmp_path, image=image)
    history = tmp_path / "move-history.json"
    ingest, receipt_path, source, ingest_root, output = _ingest(service, receipt, tmp_path, history)
    generation = output["generation"]
    assert generation["job_id"] == receipt["job_id"]
    assert generation["prompt_id"] == str(UUID(receipt["job_id"]))
    assert generation["attempt_id"] == receipt["attempt_id"]
    assert generation["request"] == request.to_dict()
    assert generation["resource_bindings"] == receipt["prepared"]["graph_plan"]["manifest"]["resources"]
    assert generation["source_image"] == (request.source_image.to_dict() if image else None)
    if image:
        assert generation["source_image"]["original_lineage"]["source_hash"] == hashlib.sha256(original_bytes).hexdigest()
    assert original.read_bytes() == original_bytes
    assert source.read_bytes() == raw
    assert not companion_path(source).exists()

    plan = ingest.preview(receipt_path, source, ingest_root)
    assert plan.ready, plan.issues
    result = ingest.transfer(plan)
    assert result.status == "transferred", result.issues
    assert result.operation_id
    assert source.read_bytes() == plan.destination.read_bytes() == raw
    assert original.read_bytes() == original_bytes
    source_record = VideoAssetRecord.read(source)
    copied_record = VideoAssetRecord.read(plan.destination)
    assert copied_record.supported
    assert copied_record.to_dict() == source_record.to_dict()
    assert copied_record.to_dict()["review_status"] == "needs_review"
    assert copied_record.to_dict()["generation"] == generation
    assert copied_record.to_dict()["output_receipt"] == output["output_receipt"]

    restarted_service = VideoExecutionService(service.root, _Jobs(),
        verify_output=lambda path, expected: verify_video_output(path, expected,
            allowed_root=Path(path).parent))
    retained = restarted_service._load(receipt["job_id"])
    assert retained == receipt
    assert restarted_service.recover(receipt["job_id"], adapter) == receipt
    restarted_ingest, _, _, _, _ = _ingest(restarted_service, retained, tmp_path, history)
    assert restarted_ingest.moves.recovery_issues == []
    assert restarted_ingest.transfer(plan).status == "already_present"
    asset = VideoSourceAsset.from_dict(copied_record.to_dict()["source_asset"])
    frames = list(iter_video_preview_frames(plan.destination, asset, allowed_root=ingest_root))
    assert len(frames) == request.frame_count
    assert [frame.pts for frame in frames] == list(asset.timing.frame_pts)
    assert asset.timing.duration == request.requested_duration


def test_stale_receipt_and_corrupt_retained_output_cannot_enter_ingest(tmp_path):
    service, receipt, _adapter, _request, original, original_bytes, _raw = _verified_run(
        tmp_path, image=True)
    ingest, receipt_path, source, ingest_root, _output = _ingest(
        service, receipt, tmp_path, tmp_path / "history.json")
    stale = deepcopy(receipt)
    stale["updated_at"] = "stale"
    with pytest.raises(ValueError, match="Recheck"):
        service.verified_video_outputs(stale)
    source.write_bytes(b"synthetic corrupted MP4")
    with pytest.raises(ValueError, match="changed"):
        service.verified_video_outputs(receipt)
    plan = ingest.preview(receipt_path, source, ingest_root)
    assert not plan.ready
    assert ingest.transfer(plan).status == "failed"
    assert not companion_path(source).exists()
    assert not (ingest_root / source.name).exists()
    assert original.read_bytes() == original_bytes
