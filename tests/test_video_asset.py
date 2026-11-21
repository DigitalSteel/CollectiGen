"""Synthetic temporal companions stay separate from image records and decoding."""
from __future__ import annotations

import hashlib
import json
from dataclasses import replace

import pytest

from core.video_asset import (
    VideoAssetRecord, companion_path, list_videos,
)
import core.video_asset as video_asset_module
from core.video_generation import Rational, TemporalTiming, VideoSourceAsset
from core.video_temporal import DerivedClipMapping, FrameCorrespondence


def _descriptor(path):
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    timing = TemporalTiming(
        Rational(1, 30000), 9000, 3, Rational(30, 1),
        duration_ticks=3003, frame_pts=(9000, 10001, 12002),
    )
    asset = VideoSourceAsset(
        "synthetic-clip", sha, len(raw), "stream:0", timing,
        {"raw_probe_extension": {"kept": True}},
        {"decoder": "synthetic-test", "full_decode_verified": False},
        "local_only", {"future_source_field": "preserved"},
    )
    return {
        "media_type": "video", "path": str(path), "sha256": sha,
        "byte_length": len(raw), "source_asset": asset.to_dict(),
        "generation": {"job_id": "job", "prompt_id": "prompt", "request_fingerprint": "a" * 64,
                       "graph_fingerprint": "b" * 64, "request": {"mode": "t2v"},
                       "resource_bindings": [{"role": "transformer", "sha256": "c" * 64}],
                       "source_image": None, "raw_runtime_history": {"unknown": 1}},
        "review_status": "needs_review",
        "output_receipt": {"path": str(path.parent / "receipt.json"), "sha256": "d" * 64},
    }


def _derived_descriptor(path):
    descriptor = _descriptor(path)
    output = VideoSourceAsset.from_dict(descriptor["source_asset"])
    native = replace(output, asset_id="native", sha256="e" * 64, byte_length=99)
    mapping = DerivedClipMapping(native, output,
        native.timing.start_pts, native.timing.end_pts,
        output.timing.start_pts, output.timing.end_pts,
        "synthetic-test", "f" * 64,
        tuple(FrameCorrespondence(pts, (pts,)) for pts in output.timing.frame_pts),
        {"future_mapping_field": "preserved"})
    descriptor["generation"]["native_output"] = {
        "sha256": native.sha256, "byte_length": native.byte_length,
        "source_asset": native.to_dict(), "timeline": mapping.to_dict(),
    }
    return descriptor, mapping


def test_native_derivative_is_exposed_after_companion_reopen(tmp_path):
    path = tmp_path / "resized.mp4"
    path.write_bytes(b"synthetic resized video")
    descriptor, mapping = _derived_descriptor(path)
    record = VideoAssetRecord.from_descriptor(descriptor)
    record.write_new(path)
    reopened = VideoAssetRecord.read(path)
    assert reopened.temporal_derivations == (mapping,)
    assert reopened.to_dict()["generation"] == descriptor["generation"]


@pytest.mark.parametrize("changed", ["source", "output", "missing"])
def test_native_derivative_refuses_mismatched_or_missing_mapping(tmp_path, changed):
    path = tmp_path / "resized.mp4"
    path.write_bytes(b"synthetic resized video")
    descriptor, _ = _derived_descriptor(path)
    native = descriptor["generation"]["native_output"]
    if changed == "missing":
        native.pop("timeline")
    elif changed == "source":
        native["sha256"] = "a" * 64
    else:
        native["timeline"]["output_asset"]["sha256"] = "a" * 64
    with pytest.raises(ValueError, match="[Tt]emporal|derivation"):
        VideoAssetRecord.from_descriptor(descriptor)
    assert not companion_path(path).exists()


def test_video_companion_round_trips_unknowns_and_scoped_pts(tmp_path):
    path = tmp_path / "clip.mp4"
    path.write_bytes(b"synthetic mp4 metadata fixture")
    record = VideoAssetRecord.from_descriptor(_descriptor(path))
    payload = record.to_dict()
    payload["future_field"] = {"exact": [1, "two"]}
    payload["temporal_knowledge"] = [
        {"scope": {"kind": "frame", "pts": 10001}, "fact": "pose proposed"},
        {"scope": {"kind": "interval", "start_pts": 9000, "end_pts": 10001},
         "fact": "motion proposed"},
    ]
    payload["temporal_captions"] = [
        {"scope": {"kind": "whole_clip"}, "text": "draft caption"},
    ]
    record = VideoAssetRecord.from_dict(payload)

    sidecar = record.write_new(path)
    loaded = VideoAssetRecord.read(path)

    assert sidecar == companion_path(path)
    assert loaded.to_dict() == payload
    assert loaded.asset.timing.frame_pts == (9000, 10001, 12002)
    assert loaded.asset.raw_metadata == {"raw_probe_extension": {"kept": True}}
    assert record.write_new(path) == sidecar


def test_video_companion_rejects_unobserved_frame_and_preserves_unknown_version(tmp_path):
    path = tmp_path / "clip.mp4"
    path.write_bytes(b"synthetic mp4")
    payload = VideoAssetRecord.from_descriptor(_descriptor(path)).to_dict()
    payload["temporal_knowledge"] = [{"scope": {"kind": "frame", "pts": 10000}}]
    with pytest.raises(ValueError, match="observed presentation timestamp"):
        VideoAssetRecord.from_dict(payload)
    payload["schema_version"] = 9
    opaque = VideoAssetRecord.from_dict(payload)
    assert not opaque.supported and opaque.asset is None
    assert opaque.to_dict() == payload
    with pytest.raises(ValueError, match="unknown video companion"):
        opaque.write_new(path)


def test_video_companion_no_clobber_and_bounded_listing_without_media_reads(tmp_path, monkeypatch):
    for number in range(3):
        media = tmp_path / f"clip-{number}.mp4"
        media.write_bytes(f"synthetic-{number}".encode())
        VideoAssetRecord.from_descriptor(_descriptor(media)).write_new(media)
    first = tmp_path / "clip-0.mp4"
    changed = VideoAssetRecord.from_descriptor(_descriptor(first)).to_dict()
    changed["generation"]["job_id"] = "other-job"
    with pytest.raises(FileExistsError):
        VideoAssetRecord.from_dict(changed).write_new(first)
    (tmp_path / "corrupt.mp4.video.json").write_text("{broken", encoding="utf-8")
    original_read_bytes = type(first).read_bytes

    def deny_media_reads(path):
        if path.suffix.casefold() == ".mp4":
            pytest.fail("paged listing opened video bytes")
        return original_read_bytes(path)

    monkeypatch.setattr(type(first), "read_bytes", deny_media_reads)
    page = list_videos(tmp_path, offset=0, limit=2)
    next_page = list_videos(tmp_path, offset=2, limit=2)
    assert page.total == 4 and page.next_offset == 2
    assert next_page.next_offset is None
    assert len(page.rows) + len(next_page.rows) == 3
    assert page.issues or next_page.issues
    with pytest.raises(ValueError):
        list_videos(tmp_path, limit=101)
    with pytest.raises(InterruptedError):
        list_videos(tmp_path, should_cancel=lambda: True)


def test_direct_companion_read_rejects_nonregular_and_redirected_parent(tmp_path, monkeypatch):
    media = tmp_path / "clip.mp4"
    media.write_bytes(b"synthetic mp4")
    sidecar = companion_path(media)
    sidecar.mkdir()
    with pytest.raises(ValueError, match="regular file"):
        VideoAssetRecord.read(media)
    sidecar.rmdir()
    VideoAssetRecord.from_descriptor(_descriptor(media)).write_new(media)
    original = video_asset_module._redirected
    monkeypatch.setattr(
        video_asset_module, "_redirected",
        lambda path: path == sidecar or original(path),
    )
    with pytest.raises(ValueError, match="parent is redirected"):
        VideoAssetRecord.read(media)
