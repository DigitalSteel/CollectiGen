"""Synthetic verified-clip finishing; no user media or model runtime."""
from fractions import Fraction

import av
import pytest

from core.video_decoder import verify_video_output
from core.video_finishing import (discover_finished_video, extract_verified_frame,
    prepare_frame_ingest, trim_verified_video, verify_prepared_frame_ingest)
from core.video_output_processing import VideoOutputProcessingError
from test_video_decoder import make_clip, request


def _source(tmp_path, pts=(0, 1, 2, 3)):
    path = make_clip(tmp_path / "source.mp4", pts=pts)
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        fps = Fraction(len(pts), 1) / (Fraction(stream.duration) * Fraction(stream.time_base))
    reviewed = request(frames=len(pts), fps=fps)
    return path, reviewed, verify_video_output(path, reviewed, allowed_root=tmp_path).asset


def test_extract_exact_observed_frame_retains_original_and_lineage(tmp_path):
    source, reviewed, asset = _source(tmp_path)
    original = source.read_bytes()
    target = tmp_path / "frame.png"
    result = extract_verified_frame(source, asset, reviewed, 2, target, allowed_root=tmp_path)
    assert source.read_bytes() == original
    assert result.output_path == target and result.receipt_path.is_file()
    assert result.reference.pts == asset.timing.frame_pts[2]
    assert result.reference.ordinal == 2
    assert result.reference.source_sha256 == asset.sha256
    from hashlib import sha256
    assert result.reference.output_sha256 == sha256(target.read_bytes()).hexdigest()
    with pytest.raises(VideoOutputProcessingError, match="new output name"):
        extract_verified_frame(source, asset, reviewed, 2, target, allowed_root=tmp_path)
    assert source.read_bytes() == original


def test_trim_exact_cfr_interval_verifies_new_timeline_and_lineage(tmp_path):
    source, reviewed, asset = _source(tmp_path)
    original = source.read_bytes()
    target = tmp_path / "trim.mp4"
    result = trim_verified_video(source, asset, reviewed, 1, 3, target, allowed_root=tmp_path)
    assert source.read_bytes() == original
    assert result.output_path == target and result.receipt_path.is_file()
    assert result.verification.asset.timing.frame_count == 2
    assert result.lineage.source_start_pts == asset.timing.frame_pts[1]
    assert tuple(item.source_pts for item in result.lineage.frames) == (
        (asset.timing.frame_pts[1],), (asset.timing.frame_pts[2],))
    assert result.lineage.output_asset.sha256 == result.verification.asset.sha256
    with pytest.raises(VideoOutputProcessingError, match="new output name"):
        trim_verified_video(source, asset, reviewed, 1, 3, target, allowed_root=tmp_path)


def test_finishing_rejects_variable_timing_stale_source_and_cancel(tmp_path):
    source, reviewed, asset = _source(tmp_path, (0, 1, 3, 4))
    with pytest.raises(VideoOutputProcessingError, match="variable observed frame timing"):
        trim_verified_video(source, asset, reviewed, 1, 3, tmp_path / "trim.mp4",
            allowed_root=tmp_path)
    assert not (tmp_path / "trim.mp4").exists()
    with pytest.raises(InterruptedError):
        extract_verified_frame(source, asset, reviewed, 1, tmp_path / "frame.png",
            allowed_root=tmp_path, should_cancel=lambda: True)
    source.write_bytes(source.read_bytes() + b"stale")
    with pytest.raises(VideoOutputProcessingError, match="changed"):
        extract_verified_frame(source, asset, reviewed, 1, tmp_path / "frame.png",
            allowed_root=tmp_path)
    assert not (tmp_path / "frame.png").exists()


def test_extracted_frame_lineage_enters_image_and_video_source_identity(tmp_path):
    from qt_app.generation_workflow import _source_identity
    from qt_app.video_generation_dialog import VideoGenerationDialog
    from core.video_finishing import verify_extracted_frame
    from core.video_source_image import prepare_video_source

    source, reviewed, asset = _source(tmp_path)
    frame = extract_verified_frame(source, asset, reviewed, 1,
        tmp_path / "frame.png", allowed_root=tmp_path)
    descriptor = {"path": str(source), "sha256": asset.sha256,
                  "source_asset": asset.to_dict()}
    provider = lambda: verify_extracted_frame(frame, descriptor, reviewed)
    image_identity = _source_identity((frame.output_path,), frame_reference_provider=provider)
    assert image_identity["derived_frame"]["source_sha256"] == asset.sha256
    assert image_identity["derived_frame"]["output_sha256"] == frame.reference.output_sha256
    converted = prepare_video_source(frame.output_path.read_bytes(), ".png")
    video_identity, lineage = VideoGenerationDialog._selected_source_snapshot(
        frame.output_path, converted, frame_reference_provider=provider)
    assert video_identity["derived_frame"] == image_identity["derived_frame"]
    assert lineage["derived_frame"] == image_identity["derived_frame"]
    frame.output_path.write_bytes(frame.output_path.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="changed"):
        _source_identity((frame.output_path,), frame_reference_provider=provider)


def test_finished_frame_actions_forward_exact_provider_to_both_workflows(monkeypatch, tmp_path):
    from qt_app.video_generation_dialog import VideoGenerationDialog
    import qt_app.generation_workflow as image_workflow
    import qt_app.video_generation_workflow as video_workflow

    calls = []
    monkeypatch.setattr(image_workflow, "open_generation_workspace",
        lambda parent, **kwargs: calls.append(("image", parent, kwargs)))
    monkeypatch.setattr(video_workflow, "open_video_generation_workspace",
        lambda parent, **kwargs: calls.append(("video", parent, kwargs)))
    from types import SimpleNamespace
    owner = SimpleNamespace(_finishing_dialog=None)
    path = tmp_path / "frame.png"
    provider = lambda: None
    handoff = {"path": path, "frame_reference_provider": provider}
    VideoGenerationDialog._remix_finished_frame(owner, handoff)
    VideoGenerationDialog._animate_finished_frame(owner, handoff)
    assert calls[0][0:2] == ("image", owner)
    assert {key: value for key, value in calls[0][2].items() if key != "on_opened"} == {
        "paths": (path,), "remix": True, "force_new": True, "initial_task": "remix",
        "source_context": {"frame_reference_provider": provider}}
    assert callable(calls[0][2]["on_opened"])
    assert calls[1][0:2] == ("video", owner)
    assert {key: value for key, value in calls[1][2].items() if key != "on_opened"} == {
        "source_path": path, "frame_reference_provider": provider}
    assert callable(calls[1][2]["on_opened"])


def test_frame_ingest_sidecar_is_no_clobber_unreviewed_and_rechecked(tmp_path):
    from core.image_record import ImageRecord
    source, reviewed, asset = _source(tmp_path)
    frame = extract_verified_frame(source, asset, reviewed, 1,
        tmp_path / "frame.png", allowed_root=tmp_path)
    descriptor = {"path": str(source), "sha256": asset.sha256,
                  "source_asset": asset.to_dict()}
    prepared = prepare_frame_ingest(frame, descriptor, reviewed)
    assert prepared.output_path.read_bytes()
    assert prepare_frame_ingest(frame, descriptor, reviewed) == prepared
    record = ImageRecord(frame.output_path)
    assert record.annotation.review_status == "needs_review"
    assert record.annotation.extra_fields["derived_frame"] == frame.reference.to_dict()
    assert verify_prepared_frame_ingest(prepared, frame, descriptor, reviewed) == prepared
    prepared.sidecar_path.write_text("{}", encoding="utf-8")
    with pytest.raises(VideoOutputProcessingError, match="Image Knowledge changed"):
        verify_prepared_frame_ingest(prepared, frame, descriptor, reviewed)
    with pytest.raises(VideoOutputProcessingError, match="different Image Knowledge"):
        prepare_frame_ingest(frame, descriptor, reviewed)


def test_discover_reopens_only_exact_source_finishes(tmp_path):
    source, reviewed, asset = _source(tmp_path)
    root = tmp_path / "finishing"; root.mkdir()
    from uuid import uuid4
    frame = extract_verified_frame(source, asset, reviewed, 1,
        root / f"frame-{asset.sha256[:12]}-2-{uuid4().hex[:12]}.png", allowed_root=root)
    trim = trim_verified_video(source, asset, reviewed, 1, 3,
        root / f"trim-{asset.sha256[:12]}-2-3-{uuid4().hex[:12]}.mp4", allowed_root=root)
    descriptor = {"path": str(source), "sha256": asset.sha256,
                  "source_asset": asset.to_dict(), "generation": {}, "output_receipt": {}}
    found = discover_finished_video(root, asset, reviewed, descriptor)
    assert found["frames"] == (frame,) and found["trims"][0].output_path == trim.output_path
    assert found["unavailable"] == 0
    with pytest.raises(InterruptedError, match="cancelled"):
        discover_finished_video(root, asset, reviewed, descriptor,
                                should_cancel=lambda: True)
    frame.receipt_path.write_bytes(frame.receipt_path.read_bytes() + b"tampered")
    stale = discover_finished_video(root, asset, reviewed, descriptor)
    assert not stale["frames"] and stale["unavailable"] == 1
