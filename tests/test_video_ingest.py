"""Synthetic receipt-bound MP4 returns use the shared complete-family journal."""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import replace

import pytest

from core.edit_service import MoveHistoryService
from core.external_write_policy import ExternalWritePolicy
from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
from core.video_asset import VideoAssetRecord, companion_path
from core.video_generation import Rational, TemporalTiming, VideoSourceAsset
from core.video_ingest import VideoIngestService
from core.video_temporal import DerivedClipMapping, FrameCorrespondence


def _fixture(tmp_path, *, shared_destination=False):
    source = tmp_path / "generated" / "clip.mp4"
    source.parent.mkdir()
    source.write_bytes(b"synthetic retained mp4 bytes")
    receipt = source.parent / "job-receipt.json"
    receipt.write_text(json.dumps({"status": "verified", "job_id": "synthetic"}), encoding="utf-8")
    ingest = tmp_path / "ingest"
    ingest.mkdir()
    raw = source.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    timing = TemporalTiming(Rational(1, 24), 0, 2, Rational(24, 1),
                            duration_ticks=2, frame_pts=(0, 1))
    asset = VideoSourceAsset(
        "synthetic", sha, len(raw), "stream:0", timing,
        {"opaque": "preserved"}, {"decoder": "synthetic fixture"}, "local_only",
    )
    descriptor = {
        "media_type": "video", "path": str(source), "sha256": sha,
        "byte_length": len(raw), "source_asset": asset.to_dict(),
        "generation": {
            "job_id": "job-1", "prompt_id": "prompt-1",
            "request_fingerprint": "a" * 64, "graph_fingerprint": "b" * 64,
            "request": {"mode": "t2v", "unknown": {"preserved": True}},
            "resource_bindings": [{"role": "transformer", "sha256": "c" * 64}],
            "source_image": None, "raw_runtime_history": {"raw": "kept"},
        },
        "review_status": "needs_review",
        "output_receipt": {
            "path": str(receipt), "sha256": hashlib.sha256(receipt.read_bytes()).hexdigest(),
        },
    }

    def verified_outputs(selected):
        assert selected == receipt
        assert json.loads(selected.read_text(encoding="utf-8"))["status"] == "verified"
        return (descriptor,)

    source_profile = LibraryProfile.create("Generated", source.parent, LibraryRole.LOCAL_ONLY)
    destination_profile = LibraryProfile.create(
        "Ingest", ingest,
        LibraryRole.NETWORK_SHARED if shared_destination else LibraryRole.LOCAL_ONLY,
    )
    registry = LibraryProfileRegistry((source_profile, destination_profile))
    history_path = tmp_path / "move-history.json"
    moves = MoveHistoryService(history_path)
    service = VideoIngestService(
        verified_outputs, moves, library_registry=registry,
        external_write_policy=ExternalWritePolicy(),
    )
    return service, receipt, source, ingest, history_path, descriptor


def test_video_result_preview_is_read_only_then_copies_complete_unreviewed_family(tmp_path):
    service, receipt, source, ingest, _history, descriptor = _fixture(tmp_path)
    before = source.read_bytes()

    plan = service.preview(receipt, source, ingest)

    assert plan.ready and not plan.boundary_decision.blocked_by_default
    assert plan.destination == ingest / source.name
    assert not companion_path(source).exists() and not companion_path(plan.destination).exists()
    result = service.transfer(plan)
    assert result.status == "transferred" and result.operation_id
    assert source.read_bytes() == plan.destination.read_bytes() == before
    companion = VideoAssetRecord.read(plan.destination)
    assert companion.asset.sha256 == descriptor["sha256"]
    assert companion.to_dict()["generation"] == descriptor["generation"]
    assert companion.to_dict()["review_status"] == "needs_review"
    assert companion_path(source).read_bytes() == companion_path(plan.destination).read_bytes()
    assert service.transfer(plan).status == "already_present"


def test_video_transfer_reopens_canonical_native_derivative_mapping(tmp_path):
    service, receipt, source, ingest, _history, descriptor = _fixture(tmp_path)
    output = VideoSourceAsset.from_dict(descriptor["source_asset"])
    native = replace(output, asset_id="native", sha256="e" * 64, byte_length=99)
    mapping = DerivedClipMapping(native, output,
        native.timing.start_pts, native.timing.end_pts,
        output.timing.start_pts, output.timing.end_pts,
        "synthetic-test", "f" * 64,
        tuple(FrameCorrespondence(pts, (pts,)) for pts in output.timing.frame_pts))
    descriptor["generation"]["native_output"] = {
        "sha256": native.sha256, "byte_length": native.byte_length,
        "source_asset": native.to_dict(), "timeline": mapping.to_dict(),
    }
    plan = service.preview(receipt, source, ingest)
    assert plan.ready
    result = service.transfer(plan)
    assert result.status == "transferred"
    assert VideoAssetRecord.read(result.destination).temporal_derivations == (mapping,)
    assert VideoAssetRecord.read(source).temporal_derivations == (mapping,)
    assert service.transfer(plan).status == "already_present"


def test_video_transfer_refuses_stale_receipt_source_and_collision(tmp_path):
    service, receipt, source, ingest, _history, _descriptor = _fixture(tmp_path)
    plan = service.preview(receipt, source, ingest)
    source.write_bytes(b"changed after preview")
    assert service.transfer(plan).status == "failed"
    assert not companion_path(source).exists()
    source.write_bytes(b"synthetic retained mp4 bytes")
    receipt.write_text('{"status":"verified","job_id":"changed"}', encoding="utf-8")
    assert not service.preview(receipt, source, ingest).ready
    assert not companion_path(source).exists()
    receipt.write_text(json.dumps({"status": "verified", "job_id": "synthetic"}), encoding="utf-8")
    occupied = ingest / source.name
    occupied.write_bytes(b"someone else's video")
    collision = service.preview(receipt, source, ingest)
    assert not collision.ready
    assert occupied.read_bytes() == b"someone else's video"


def test_video_transfer_requires_exact_local_only_crossing_confirmation(tmp_path):
    service, receipt, source, ingest, _history, _descriptor = _fixture(
        tmp_path, shared_destination=True,
    )
    plan = service.preview(receipt, source, ingest)
    assert plan.ready and plan.boundary_decision.blocked_by_default
    assert plan.external_boundary.confirmation_required
    assert service.transfer(plan).status == "failed"
    assert not companion_path(source).exists()
    confirmed = service.transfer(plan, boundary_confirmed=True)
    assert confirmed.status == "transferred"
    assert confirmed.destination.is_file()


def test_video_transfer_recovers_journal_after_post_copy_history_failure(tmp_path, monkeypatch):
    service, receipt, source, ingest, history_path, _descriptor = _fixture(tmp_path)
    plan = service.preview(receipt, source, ingest)
    monkeypatch.setattr(
        service.moves, "_append_record",
        lambda _record: (_ for _ in ()).throw(OSError("synthetic history interruption")),
    )
    interrupted = service.transfer(plan)
    assert interrupted.status == "recovery_required"
    assert source.is_file() and companion_path(source).is_file()
    assert plan.destination.is_file() and companion_path(plan.destination).is_file()

    restarted_moves = MoveHistoryService(history_path)
    restarted = VideoIngestService(
        service.verified_outputs, restarted_moves,
        library_registry=service.library_registry,
        external_write_policy=service.external_write_policy,
    )
    assert not restarted_moves.recovery_issues
    assert restarted.transfer(plan).status == "already_present"
    assert VideoAssetRecord.read(plan.destination).asset.sha256 == plan.source_sha256


def test_video_transfer_rolls_back_partial_family_copy_without_touching_source(tmp_path, monkeypatch):
    service, receipt, source, ingest, _history, _descriptor = _fixture(tmp_path)
    plan = service.preview(receipt, source, ingest)
    original_copy = service.moves._engine._copy_verified
    calls = 0

    def interrupt_second_member(source_file, target_file, expected_hash):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("synthetic second-member copy failure")
        return original_copy(source_file, target_file, expected_hash)

    monkeypatch.setattr(service.moves._engine, "_copy_verified", interrupt_second_member)
    result = service.transfer(plan)
    assert result.status == "failed"
    assert source.read_bytes() == b"synthetic retained mp4 bytes"
    assert companion_path(source).is_file()
    assert not plan.destination.exists()
    assert not companion_path(plan.destination).exists()


def test_video_preview_cancellation_never_creates_companion(tmp_path):
    service, receipt, source, ingest, _history, _descriptor = _fixture(tmp_path)
    with pytest.raises(InterruptedError):
        service.preview(receipt, source, ingest, should_cancel=lambda: True)
    assert not companion_path(source).exists()


def test_cancel_after_committed_copy_reports_actual_transfer(tmp_path, monkeypatch):
    service, receipt, source, ingest, _history, _descriptor = _fixture(tmp_path)
    plan = service.preview(receipt, source, ingest)
    original_copy = service.moves.copy
    cancelled = False

    def copy_then_cancel(*args, **kwargs):
        nonlocal cancelled
        result = original_copy(*args, **kwargs)
        cancelled = True
        return result

    monkeypatch.setattr(service.moves, "copy", copy_then_cancel)
    result = service.transfer(plan, should_cancel=lambda: cancelled)
    assert result.status == "transferred" and result.operation_id
    assert plan.destination.read_bytes() == source.read_bytes()
    assert VideoAssetRecord.read(plan.destination).asset.sha256 == plan.source_sha256



@pytest.mark.parametrize("member", ("video", "companion"))
def test_transfer_rejects_same_signature_mutation_at_shared_hash_gate(
    tmp_path, monkeypatch, member,
):
    service, receipt, source, ingest, _history, _descriptor = _fixture(tmp_path)
    plan = service.preview(receipt, source, ingest)
    original_prepare = service.moves._engine.prepare_hashes

    def change_before_hash(transfer, should_cancel=None):
        target = source if member == "video" else companion_path(source)
        original = target.read_bytes()
        prior = target.stat()
        target.write_bytes(bytes([original[0] ^ 1]) + original[1:])
        os.utime(target, ns=(prior.st_atime_ns, prior.st_mtime_ns))
        return original_prepare(transfer, should_cancel)

    monkeypatch.setattr(service.moves._engine, "prepare_hashes", change_before_hash)
    result = service.transfer(plan)
    assert result.status == "failed"
    assert "verified output identity" in result.message
    assert not plan.destination.exists()
    assert not companion_path(plan.destination).exists()
