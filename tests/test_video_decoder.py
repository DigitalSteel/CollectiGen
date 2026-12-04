"""Synthetic local MP4 qualification; no model, network or user media."""
from fractions import Fraction
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import av
from PIL import Image
import pytest

from core.video_decoder import (
    VideoDecodeError, _frame_duration_ticks, iter_video_preview_frames, verify_video_output,
)
from core.video_generation import Rational, VideoGenerationRequest


def request(frames=4, fps=Fraction(24, 1)):
    return VideoGenerationRequest(
        task="t2v", model_resource_id="sha256:" + "a" * 64,
        positive_prompt="synthetic moving squares", negative_prompt="",
        goal="decoder test", motion="move right", camera="still",
        width=64, height=64, frame_count=frames,
        fps=Rational(fps.numerator, fps.denominator), seed=1,
    )


def make_clip(path: Path, pts=(0, 1, 2, 3), *, faststart=False):
    options = {"movflags": "+faststart"} if faststart else None
    with av.open(str(path), "w", format="mp4", options=options) as output:
        stream = output.add_stream("libx264", rate=24)
        stream.width, stream.height = 64, 64
        stream.pix_fmt = "yuv420p"
        stream.options = {"preset": "ultrafast", "bf": "0"}
        for index, point in enumerate(pts):
            image = Image.new("RGB", (64, 64), (index * 40, 20, 180))
            frame = av.VideoFrame.from_image(image)
            frame.pts = point
            frame.time_base = Fraction(1, 24)
            for packet in stream.encode(frame):
                output.mux(packet)
        for packet in stream.encode(None):
            output.mux(packet)
    return path


def test_full_decode_retains_exact_cfr_pts_and_playable_frames(tmp_path):
    path = make_clip(tmp_path / "result.mp4")
    verified = verify_video_output(path, request(), allowed_root=tmp_path)
    asset = verified.asset
    assert asset.sha256 and asset.byte_length == path.stat().st_size
    assert asset.timing.frame_count == 4
    assert tuple(asset.timing.seconds_at(point) for point in asset.timing.frame_pts) == (
        Fraction(0), Fraction(1, 24), Fraction(2, 24), Fraction(3, 24))
    assert asset.timing.duration == Fraction(1, 6)
    assert verified.decoder_evidence["full_decode"] is True
    assert verified.decoder_evidence["codec"] == "h264"
    frames = list(iter_video_preview_frames(path, asset, allowed_root=tmp_path))
    assert [item.pts for item in frames] == list(asset.timing.frame_pts)
    assert all(len(item.rgb) == 64 * 64 * 3 for item in frames)
    later = list(iter_video_preview_frames(path, asset, allowed_root=tmp_path,
        start_pts=asset.timing.frame_pts[2]))
    assert [item.pts for item in later] == list(asset.timing.frame_pts[2:])


def test_actual_vfr_pts_are_retained_independently_of_frame_index(tmp_path):
    path = make_clip(tmp_path / "vfr.mp4", pts=(0, 1, 3, 4))
    with av.open(str(path), "r") as container:
        stream = container.streams.video[0]
        points = [frame.pts for frame in container.decode(video=0)]
        duration = Fraction(stream.duration) * Fraction(stream.time_base)
        observed_fps = Fraction(len(points), 1) / duration
    assert points[2] - points[1] > points[1] - points[0]
    verified = verify_video_output(path, request(fps=observed_fps), allowed_root=tmp_path)
    timing = verified.asset.timing
    assert timing.frame_pts == tuple(points)
    assert timing.seconds_at(points[2]) != Fraction(2, 1) / observed_fps
    assert timing.duration == duration


@pytest.mark.parametrize("damage", ["garbage", "truncated"])
def test_corrupt_or_partial_mp4_never_qualifies(tmp_path, damage):
    path = make_clip(tmp_path / "result.mp4")
    if damage == "garbage":
        path.write_bytes(b"not an MP4")
    else:
        raw = path.read_bytes()
        path.write_bytes(raw[:len(raw) // 2])
    with pytest.raises(VideoDecodeError):
        verify_video_output(path, request(), allowed_root=tmp_path)


def test_moov_intact_but_incomplete_frame_payload_fails_full_decode(tmp_path):
    path = make_clip(tmp_path / "faststart.mp4", faststart=True)
    raw = path.read_bytes()
    assert raw.find(b"moov") < raw.find(b"mdat")
    path.write_bytes(raw[:raw.find(b"mdat") + 20])
    with pytest.raises(VideoDecodeError):
        verify_video_output(path, request(), allowed_root=tmp_path)


def test_containment_stale_bytes_request_mismatch_and_cancel(tmp_path):
    root = tmp_path / "retained"
    root.mkdir()
    path = make_clip(root / "result.mp4")
    with pytest.raises(VideoDecodeError, match="outside"):
        verify_video_output(path, request(), allowed_root=tmp_path / "other")
    with pytest.raises(InterruptedError):
        verify_video_output(path, request(), allowed_root=root, should_cancel=lambda: True)
    with pytest.raises(VideoDecodeError, match="frame count"):
        verify_video_output(path, request(frames=5), allowed_root=root)
    asset = verify_video_output(path, request(), allowed_root=root).asset
    path.write_bytes(path.read_bytes() + b"changed")
    with pytest.raises(VideoDecodeError, match="changed"):
        list(iter_video_preview_frames(path, asset, allowed_root=root))


def test_audio_or_extra_stream_is_rejected_before_decode(tmp_path):
    path = make_clip(tmp_path / "result.mp4")
    real_open = av.open
    class FakeAV:
        __version__ = av.__version__
        def open(self, fileobj, **kwargs):
            container = real_open(fileobj, **kwargs)
            stream = container.streams.video[0]
            return SimpleNamespace(format=container.format,
                streams=[stream, SimpleNamespace(type="audio")],
                close=container.close)
    with pytest.raises(VideoDecodeError, match="exactly one video stream"):
        verify_video_output(path, request(), allowed_root=tmp_path, av_module=FakeAV())


def test_frame_duration_uses_frame_time_base_before_stream_endpoint_check():
    frame = SimpleNamespace(duration=1, time_base=Fraction(1, 24))
    assert _frame_duration_ticks(frame, Fraction(1, 12288)) == 512
    with pytest.raises(VideoDecodeError, match="frame duration"):
        _frame_duration_ticks(frame, Fraction(1, 1000))


@pytest.mark.parametrize("cancel", [False, True])
def test_blocked_native_child_is_terminated_by_deadline_or_cancel(tmp_path, monkeypatch, cancel):
    from core import video_decoder

    children = []
    def blocked_child():
        child = subprocess.Popen([sys.executable, "-c",
            "import sys,time; sys.stdin.buffer.readline(); time.sleep(60)"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        children.append(child)
        return child

    monkeypatch.setattr(video_decoder, "_launch_worker", blocked_child)
    started = time.monotonic()
    if cancel:
        with pytest.raises(InterruptedError, match="cancelled"):
            verify_video_output(tmp_path / "synthetic.mp4", request(), allowed_root=tmp_path,
                should_cancel=lambda: time.monotonic() - started > .1, max_seconds=2)
    else:
        with pytest.raises(VideoDecodeError, match="time limit"):
            verify_video_output(tmp_path / "synthetic.mp4", request(), allowed_root=tmp_path,
                max_seconds=.1)
    assert len(children) == 1
    assert children[0].poll() is not None


def test_child_that_never_reads_request_cannot_block_parent(tmp_path, monkeypatch):
    from core import video_decoder

    children = []
    def unread_child():
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        children.append(child)
        return child

    monkeypatch.setattr(video_decoder, "_launch_worker", unread_child)
    spec = {"operation": "verify", "large_but_bounded": "x" * (1024 * 1024)}
    with pytest.raises(VideoDecodeError, match="time limit"):
        list(video_decoder._worker_messages(spec, should_cancel=None,
            max_seconds=.1, max_frame_bytes=1024))
    assert children[0].poll() is not None
