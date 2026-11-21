"""Real synthetic PyAV resize without user media, model runtime or GPU."""
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import av
import pytest

from core.video_decoder import VideoDecodeError, verify_video_output, iter_video_preview_frames
from core.video_output_processing import (
    VideoOutputProcessingError, resize_verified_video,
)
from core.video_temporal import DerivedClipMapping
from test_video_decoder import make_clip, request


def test_frozen_video_encoder_refuses_before_process_launch(monkeypatch):
    from core import video_output_processing as processing

    def unexpected_launch(*args, **kwargs):
        pytest.fail("The installed application must not be launched as Python.")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(subprocess, "Popen", unexpected_launch)
    with pytest.raises(VideoOutputProcessingError, match="admitted worker interpreter"):
        processing._launch_worker()


def _source(tmp_path: Path, *, pts=(0, 1, 2, 3)):
    source = make_clip(tmp_path / "source.mp4", pts=pts)
    with av.open(str(source), "r") as container:
        stream = container.streams.video[0]
        fps = Fraction(len(pts), 1) / (Fraction(stream.duration) * Fraction(stream.time_base))
    reviewed = request(fps=fps)
    asset = verify_video_output(source, reviewed, allowed_root=tmp_path).asset
    return source, reviewed, asset


@pytest.mark.parametrize("pts", [(0, 1, 2, 3), (0, 1, 3, 4)])
def test_faithful_resize_preserves_exact_presentation_and_original(tmp_path, pts):
    source, reviewed, asset = _source(tmp_path, pts=pts)
    original = source.read_bytes()
    destination = tmp_path / "resized.mp4"
    result = resize_verified_video(source, asset, reviewed, destination,
        allowed_root=tmp_path, width=96, height=64)
    assert source.read_bytes() == original
    assert result.output_path == destination
    assert result.receipt_path.is_file()
    assert result.source_sha256 == asset.sha256
    assert result.output_sha256 == result.verification.asset.sha256
    assert result.verification.asset.sha256 != asset.sha256
    assert result.verification.decoder_evidence["full_decode"] is True
    assert result.recipe["aspect_policy"] == "fit_center_black_pad"
    assert result.recipe["fitted_width"] == 64 and result.recipe["fitted_height"] == 64
    assert result.recipe["pad_left"] == 16 and result.recipe["pad_top"] == 0
    assert isinstance(result.lineage, DerivedClipMapping)
    assert result.lineage.source_asset.sha256 == asset.sha256
    assert result.lineage.output_asset.sha256 == result.output_sha256
    assert tuple(item.source_pts for item in result.lineage.frames) == tuple(
        (point,) for point in asset.timing.frame_pts)
    output = result.verification.asset
    assert tuple(asset.timing.seconds_at(point) for point in asset.timing.frame_pts) == tuple(
        output.timing.seconds_at(point) for point in output.timing.frame_pts)
    frames = list(iter_video_preview_frames(destination, output, allowed_root=tmp_path))
    assert len(frames) == reviewed.frame_count
    # The 64x64 original is fitted centrally in a 96x64 frame, leaving black bars.
    assert all(frame.width == 96 and frame.height == 64 for frame in frames)
    assert all(max(frame.rgb[:3]) < 12 for frame in frames)


def test_resize_rejects_stale_corrupt_and_existing_destination(tmp_path):
    source, reviewed, asset = _source(tmp_path)
    destination = tmp_path / "resized.mp4"
    destination.write_bytes(b"existing output")
    with pytest.raises(VideoOutputProcessingError, match="new MP4 destination"):
        resize_verified_video(source, asset, reviewed, destination,
            allowed_root=tmp_path, width=96, height=64)
    assert destination.read_bytes() == b"existing output"
    with pytest.raises(VideoOutputProcessingError, match="new MP4 destination"):
        resize_verified_video(source, asset, reviewed, source,
            allowed_root=tmp_path, width=96, height=64)
    destination.unlink()
    source.write_bytes(source.read_bytes() + b"stale")
    with pytest.raises(VideoOutputProcessingError, match="changed"):
        resize_verified_video(source, asset, reviewed, destination,
            allowed_root=tmp_path, width=96, height=64)
    assert not destination.exists()
    source.write_bytes(b"corrupt")
    with pytest.raises(VideoOutputProcessingError, match="changed"):
        resize_verified_video(source, asset, reviewed, destination,
            allowed_root=tmp_path, width=96, height=64)


def test_resize_rejects_external_destination_and_tiny_output_budget(tmp_path):
    source, reviewed, asset = _source(tmp_path)
    external = tmp_path.parent / "outside.mp4"
    with pytest.raises(VideoOutputProcessingError, match="allowed output root"):
        resize_verified_video(source, asset, reviewed, external,
            allowed_root=tmp_path, width=96, height=64)
    limited = replace(reviewed, expected_output_bytes=100,
        storage_budget_bytes=1000)
    destination = tmp_path / "limited.mp4"
    with pytest.raises(VideoOutputProcessingError, match="byte budget"):
        resize_verified_video(source, asset, limited, destination,
            allowed_root=tmp_path, width=96, height=64)
    assert not destination.exists()
    assert not list(tmp_path.glob(".*.staging.mp4"))


def test_resize_admits_one_output_stage_and_reserve_without_double_charging_source(
    tmp_path, monkeypatch,
):
    from core import video_output_processing as processing
    source, reviewed, asset = _source(tmp_path)
    capped = replace(reviewed, expected_output_bytes=8 * 1024 * 1024,
        storage_budget_bytes=16 * 1024 * 1024)
    threshold = 8 * 1024 * 1024 + processing.FREE_SPACE_RESERVE_BYTES
    monkeypatch.setattr(processing.shutil, "disk_usage",
                        lambda _path: SimpleNamespace(free=threshold - 1))
    with pytest.raises(VideoOutputProcessingError, match="one bounded output stage"):
        resize_verified_video(source, asset, capped, tmp_path / "low-space.mp4",
            allowed_root=tmp_path, width=96, height=64)
    assert not (tmp_path / "low-space.mp4").exists()


def test_unverified_encoder_output_never_publishes(tmp_path, monkeypatch):
    from core import video_output_processing as processing
    source, reviewed, asset = _source(tmp_path)
    destination = tmp_path / "unverified.mp4"

    def corrupt(spec, **_kwargs):
        Path(spec["stage"]).write_bytes(b"not an MP4")
        return {"status": "ok", "source_sha256": asset.sha256,
                "fitted_width": 64, "fitted_height": 64}

    monkeypatch.setattr(processing, "_encode_child", corrupt)
    with pytest.raises(VideoDecodeError):
        resize_verified_video(source, asset, reviewed, destination,
            allowed_root=tmp_path, width=96, height=64)
    assert not destination.exists()
    assert not list(tmp_path.glob(".*.staging.mp4"))


def test_postpublish_crash_reuses_only_exact_durable_receipt(tmp_path, monkeypatch):
    from core import video_output_processing as processing
    source, reviewed, asset = _source(tmp_path)
    destination = tmp_path / "resized.mp4"
    receipt = tmp_path / ".resized.mp4.collectigen-resize.json"
    binding, lifetime = object(), object()
    verified_paths = []

    def verify_with_binding(path, request, *, runtime_binding, decoder_lifetime, **options):
        assert runtime_binding is binding
        assert decoder_lifetime is lifetime
        verified_paths.append(path)
        return verify_video_output(path, request, **options)

    def crash_after_link(_path):
        raise RuntimeError("synthetic crash after publication")

    monkeypatch.setattr(processing, "verify_video_output", verify_with_binding)
    monkeypatch.setattr(processing, "_after_publish", crash_after_link)
    with pytest.raises(RuntimeError, match="synthetic crash"):
        resize_verified_video(source, asset, reviewed, destination,
            allowed_root=tmp_path, width=96, height=64,
            runtime_binding=binding, decoder_lifetime=lifetime)
    assert verified_paths[0] == source
    assert verified_paths[1].name.endswith(".staging.mp4")
    assert destination.is_file() and receipt.is_file()
    original_output = destination.read_bytes()
    original_receipt = receipt.read_bytes()
    assert not list(tmp_path.glob(".*.staging.mp4"))

    monkeypatch.setattr(processing, "_encode_child",
                        lambda *_a, **_k: pytest.fail("retry encoded a second clip"))
    result = resize_verified_video(source, asset, reviewed, destination,
        allowed_root=tmp_path, width=96, height=64,
        runtime_binding=binding, decoder_lifetime=lifetime)
    assert verified_paths[2:] == [source, destination]
    assert result.output_path == destination and result.receipt_path == receipt
    assert result.output_sha256 == result.verification.asset.sha256
    assert destination.read_bytes() == original_output
    assert receipt.read_bytes() == original_receipt
    with pytest.raises(VideoOutputProcessingError, match="different exact work"):
        resize_verified_video(source, asset, reviewed, destination,
            allowed_root=tmp_path, width=128, height=64,
            runtime_binding=binding, decoder_lifetime=lifetime)
    assert destination.read_bytes() == original_output


def test_retained_verified_stage_can_publish_without_reencoding(tmp_path, monkeypatch):
    from core import video_output_processing as processing
    source, reviewed, asset = _source(tmp_path)
    destination = tmp_path / "resized.mp4"
    first = resize_verified_video(source, asset, reviewed, destination,
        allowed_root=tmp_path, width=96, height=64)
    receipt = json.loads(first.receipt_path.read_text(encoding="utf-8"))
    stage = tmp_path / receipt["stage_name"]
    os.link(destination, stage)
    destination.unlink()
    monkeypatch.setattr(processing, "_encode_child",
                        lambda *_a, **_k: pytest.fail("retained stage was re-encoded"))
    recovered = resize_verified_video(source, asset, reviewed, destination,
        allowed_root=tmp_path, width=96, height=64)
    assert recovered.output_sha256 == first.output_sha256
    assert destination.is_file() and not stage.exists()
    assert recovered.lineage.to_dict() == first.lineage.to_dict()


def test_corrupt_published_output_with_receipt_is_never_overwritten(tmp_path, monkeypatch):
    from core import video_output_processing as processing
    source, reviewed, asset = _source(tmp_path)
    destination = tmp_path / "resized.mp4"
    first = resize_verified_video(source, asset, reviewed, destination,
        allowed_root=tmp_path, width=96, height=64)
    destination.write_bytes(b"foreign bytes replaced the reviewed output")
    monkeypatch.setattr(processing, "_encode_child",
                        lambda *_a, **_k: pytest.fail("corrupt result was re-encoded"))
    with pytest.raises(VideoDecodeError):
        resize_verified_video(source, asset, reviewed, destination,
            allowed_root=tmp_path, width=96, height=64)
    assert destination.read_bytes() == b"foreign bytes replaced the reviewed output"
    assert first.receipt_path.is_file()


def test_resize_cancellation_and_timeout_kill_only_owned_child(tmp_path, monkeypatch):
    from core import video_output_processing as processing
    source, reviewed, asset = _source(tmp_path)
    children = []
    launches = []

    def blocked_child():
        child = subprocess.Popen([sys.executable, "-c",
            "import sys,time; sys.stdin.buffer.readline(); time.sleep(60)"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        children.append(child)
        launches.append(time.monotonic())
        return child

    monkeypatch.setattr(processing, "_launch_worker", blocked_child)
    with pytest.raises(InterruptedError, match="cancelled"):
        processing._encode_child({"test": "blocked"},
            should_cancel=lambda: bool(launches) and time.monotonic() - launches[-1] > .1,
            deadline=time.monotonic() + 2)
    assert children[-1].poll() is not None
    with pytest.raises(InterruptedError, match="cancelled"):
        resize_verified_video(source, asset, reviewed, tmp_path / "cancelled.mp4",
            allowed_root=tmp_path, width=96, height=64,
            should_cancel=lambda: True)
    assert not (tmp_path / "cancelled.mp4").exists()
    with pytest.raises(VideoOutputProcessingError, match="time limit"):
        processing._encode_child({"test": "blocked"}, should_cancel=None,
            deadline=time.monotonic() + .1)
    assert children[-1].poll() is not None
    assert not (tmp_path / "timed-out.mp4").exists()
