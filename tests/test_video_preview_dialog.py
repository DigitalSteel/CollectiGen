"""Synthetic in-app playback of exact temporal evidence, without user media."""
from fractions import Fraction
from threading import Event
import time
from types import SimpleNamespace

import av
from PIL import Image
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QDialog, QGraphicsBlurEffect

from core.video_decoder import VideoPreviewFrame, verify_video_output
from core.video_generation import Rational, TemporalTiming, VideoGenerationRequest, VideoSourceAsset
from qt_app.gallery import ProtectedImageView
from qt_app.video_preview_dialog import VideoPreviewDialog


def asset(points=(0, 1, 2, 3)):
    timing = TemporalTiming(Rational(1, 24), 0, 4, Rational(24, 1),
        Rational(24, 1), points[-1] + 1, points)
    return VideoSourceAsset("video:synthetic", "a" * 64, 100, "1", timing,
        {}, {"width": 64, "height": 64}, "local_only")


def frame_source(path, source_asset, *, allowed_root, start_pts=None, should_cancel=None):
    del path, allowed_root
    for point in source_asset.timing.frame_pts:
        if should_cancel():
            raise InterruptedError()
        if start_pts is None or point >= start_pts:
            yield VideoPreviewFrame(point, 64, 64, bytes([point * 30, 10, 180]) * 64 * 64)


def until(scope, predicate):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        scope.settle(2)
        if predicate():
            return
        time.sleep(.005)
    assert predicate()


def test_play_pause_seek_and_end_follow_observed_pts(qt_test_scope, tmp_path):
    dialog = VideoPreviewDialog(tmp_path / "synthetic.mp4", asset(),
        allowed_root=tmp_path, frame_source=frame_source)
    qt_test_scope.show(dialog, size=(960, 680))
    until(qt_test_scope, lambda: dialog._shown_pts == 0)
    assert not dialog._playing
    assert dialog.timeline.value() == 0
    dialog.toggle_playback()
    until(qt_test_scope, lambda: dialog._shown_pts == 3)
    until(qt_test_scope, lambda: dialog._ended)
    assert dialog.timeline.value() == 3
    assert dialog.play_button.text() == "Play Again"
    dialog.seek_to_index(2)
    until(qt_test_scope, lambda: dialog._shown_pts == 2)
    assert dialog.position.text().startswith(f"{float(Fraction(2, 24)):.2f} s")
    dialog.toggle_playback()
    until(qt_test_scope, lambda: dialog._shown_pts == 3)
    until(qt_test_scope, lambda: dialog._ended)
    dialog.toggle_playback()
    until(qt_test_scope, lambda: dialog._shown_pts == 0)
    assert dialog._playing
    dialog.toggle_playback()
    assert not dialog._playing


def test_vfr_seek_uses_observed_timestamp_not_frame_number(qt_test_scope, tmp_path):
    dialog = VideoPreviewDialog(tmp_path / "synthetic-vfr.mp4", asset((0, 1, 3, 4)),
        allowed_root=tmp_path, frame_source=frame_source)
    qt_test_scope.show(dialog, size=(960, 680))
    until(qt_test_scope, lambda: dialog._shown_pts == 0)
    dialog.seek_to_index(2)
    until(qt_test_scope, lambda: dialog._shown_pts == 3)
    assert dialog.timeline.value() == 2
    assert dialog.position.text().startswith(f"{float(Fraction(3, 24)):.2f} s")


def test_close_cancels_worker_and_finishes_without_late_frames(qt_test_scope, tmp_path):
    entered = Event()

    def blocked_source(path, source_asset, *, allowed_root, start_pts, should_cancel):
        del path, source_asset, allowed_root, start_pts
        entered.set()
        while not should_cancel():
            time.sleep(.005)
        raise InterruptedError()
        yield  # keep a generator so the worker owns the wait

    dialog = VideoPreviewDialog(tmp_path / "synthetic.mp4", asset(),
        allowed_root=tmp_path, frame_source=blocked_source)
    finished = []
    rejected = []
    dialog.finished.connect(finished.append)
    dialog.rejected.connect(lambda: rejected.append(True))
    background_done = []
    dialog.background_work_finished.connect(lambda: background_done.append(True))
    qt_test_scope.show(dialog, size=(960, 680))
    until(qt_test_scope, entered.is_set)
    dialog.close()
    until(qt_test_scope, lambda: not dialog.has_active_background_work())
    until(qt_test_scope, lambda: not dialog.isVisible())
    assert dialog._shown_pts is None
    assert background_done == [True]
    assert finished == [QDialog.Rejected]
    assert rejected == [True]
    dialog.close()
    qt_test_scope.settle()
    assert finished == [QDialog.Rejected]


def test_worker_finishing_before_close_timer_still_reports_shutdown(qt_test_scope, tmp_path):
    entered = Event()

    def blocked_source(path, source_asset, *, allowed_root, start_pts, should_cancel):
        del path, source_asset, allowed_root, start_pts
        entered.set()
        while not should_cancel():
            time.sleep(.005)
        raise InterruptedError()
        yield

    dialog = VideoPreviewDialog(tmp_path / "synthetic.mp4", asset(),
        allowed_root=tmp_path, frame_source=blocked_source)
    background_done = []
    dialog.background_work_finished.connect(lambda: background_done.append(True))
    qt_test_scope.show(dialog, size=(960, 680))
    until(qt_test_scope, entered.is_set)
    assert dialog.request_background_shutdown()
    # Let the worker exit without pumping Qt events. The zero-delay close
    # callback must not race past the fifteen-millisecond completion timer.
    deadline = time.monotonic() + 5
    while dialog.has_active_background_work() and time.monotonic() < deadline:
        time.sleep(.005)
    assert not dialog.has_active_background_work()
    dialog.close()
    until(qt_test_scope, lambda: not dialog.isVisible())
    assert background_done == [True]


def test_decoder_error_is_visible_and_original_still_is_separate(qt_test_scope, tmp_path):
    def broken_source(path, source_asset, *, allowed_root, start_pts, should_cancel):
        del path, source_asset, allowed_root, start_pts, should_cancel
        raise RuntimeError("synthetic corrupt clip")
        yield

    still = QImage(64, 64, QImage.Format_RGB888)
    still.fill(0xff123456)
    dialog = VideoPreviewDialog(tmp_path / "synthetic.mp4", asset(),
        allowed_root=tmp_path, source_image=still, frame_source=broken_source)
    qt_test_scope.show(dialog, size=(960, 680))
    until(qt_test_scope, lambda: "synthetic corrupt clip" in dialog.status.text())
    assert not dialog.source.viewer.image_label.pixmap().isNull()
    assert dialog._shown_pts is None


def test_late_decode_error_removes_previously_shown_frame(qt_test_scope, tmp_path):
    def fails_after_frame(path, source_asset, *, allowed_root, start_pts, should_cancel):
        del path, allowed_root, should_cancel
        if start_pts == source_asset.timing.frame_pts[0]:
            yield VideoPreviewFrame(0, 64, 64, bytes([20, 20, 20]) * 64 * 64)
            return
        yield VideoPreviewFrame(1, 64, 64, bytes([30, 30, 30]) * 64 * 64)
        raise RuntimeError("synthetic late decode error")

    dialog = VideoPreviewDialog(tmp_path / "synthetic.mp4", asset(),
        allowed_root=tmp_path, frame_source=fails_after_frame)
    finished = []
    rejected = []
    dialog.finished.connect(finished.append)
    dialog.rejected.connect(lambda: rejected.append(True))
    qt_test_scope.show(dialog, size=(960, 680))
    until(qt_test_scope, lambda: dialog._shown_pts == 0)
    dialog.toggle_playback()
    until(qt_test_scope, lambda: "synthetic late decode error" in dialog.status.text())
    assert dialog._shown_pts is None
    assert dialog.video.viewer.image_label.pixmap().isNull()
    until(qt_test_scope, lambda: not dialog.has_active_background_work())
    dialog.close()
    until(qt_test_scope, lambda: not dialog.isVisible() and not dialog.has_active_background_work())
    assert finished == [QDialog.Rejected]
    assert rejected == [True]
    dialog.close()
    qt_test_scope.settle()
    assert finished == [QDialog.Rejected]


def test_second_preview_stops_first_decoder(qt_test_scope, tmp_path):
    active = []
    maximum = [0]

    def tracked_source(path, source_asset, *, allowed_root, start_pts, should_cancel):
        del path, source_asset, allowed_root, start_pts
        active.append(True)
        maximum[0] = max(maximum[0], len(active))
        try:
            while not should_cancel():
                time.sleep(.005)
        finally:
            active.pop()
        yield

    first = VideoPreviewDialog(tmp_path / "first.mp4", asset(),
        allowed_root=tmp_path, frame_source=tracked_source)
    qt_test_scope.show(first, size=(960, 680))
    until(qt_test_scope, lambda: first.has_active_background_work())
    second = VideoPreviewDialog(tmp_path / "second.mp4", asset(),
        allowed_root=tmp_path, frame_source=tracked_source)
    qt_test_scope.show(second, size=(960, 680))
    until(qt_test_scope, lambda: second.has_active_background_work())
    until(qt_test_scope, lambda: not first.has_active_background_work())
    assert maximum == [1]
    assert "another video" in first.status.text()
    second.close()
    until(qt_test_scope, lambda: not second.has_active_background_work())


def test_changed_file_during_pause_cannot_show_cached_frames(qt_test_scope, tmp_path):
    path = tmp_path / "generated.mp4"
    with av.open(str(path), "w", format="mp4") as output:
        stream = output.add_stream("libx264", rate=24)
        stream.width, stream.height, stream.pix_fmt = 64, 64, "yuv420p"
        stream.options = {"preset": "ultrafast", "bf": "0"}
        for point in range(4):
            frame = av.VideoFrame.from_image(Image.new("RGB", (64, 64), (point * 40, 0, 0)))
            frame.pts, frame.time_base = point, Fraction(1, 24)
            for packet in stream.encode(frame):
                output.mux(packet)
        for packet in stream.encode(None):
            output.mux(packet)
    request = VideoGenerationRequest(task="t2v", model_resource_id="sha256:" + "a" * 64,
        positive_prompt="synthetic", negative_prompt="", goal="test", motion="move",
        camera="still", width=64, height=64, frame_count=4, fps=Rational(24, 1), seed=1)
    verified = verify_video_output(path, request, allowed_root=tmp_path)
    dialog = VideoPreviewDialog(path, verified.asset, allowed_root=tmp_path)
    qt_test_scope.show(dialog, size=(960, 680))
    until(qt_test_scope, lambda: dialog._shown_pts == verified.asset.timing.frame_pts[0])
    until(qt_test_scope, lambda: not dialog.has_active_background_work())
    path.write_bytes(b"changed during pause")
    dialog.toggle_playback()
    until(qt_test_scope, lambda: "unavailable" in dialog.status.text())
    assert dialog._shown_pts is None
    assert dialog.video.viewer.image_label.pixmap().isNull()


def test_unknown_video_and_source_are_protected_by_default(qt_test_scope, tmp_path):
    still = QImage(64, 64, QImage.Format_RGB888)
    still.fill(0xff123456)
    dialog = VideoPreviewDialog(tmp_path / "synthetic.mp4", asset(),
        allowed_root=tmp_path, source_image=still, frame_source=frame_source)
    qt_test_scope.show(dialog, size=(960, 680))
    until(qt_test_scope, lambda: dialog._shown_pts == 0)
    assert isinstance(dialog.video, ProtectedImageView)
    assert isinstance(dialog.source, ProtectedImageView)
    assert dialog.video.rating == dialog.source.rating == "unknown"
    assert isinstance(dialog.video.viewer.image_label.graphicsEffect(), QGraphicsBlurEffect)
    assert isinstance(dialog.source.viewer.image_label.graphicsEffect(), QGraphicsBlurEffect)
    assert dialog.source.path is None
    assert dialog.video.path == tmp_path / "synthetic.mp4"
    assert dialog.video.reveal_button.isVisible()
    assert dialog.source.reveal_button.isVisible()


def test_settings_can_allow_unknown_video_and_source(qt_test_scope, tmp_path):
    still = QImage(64, 64, QImage.Format_RGB888)
    still.fill(0xff123456)
    settings = SimpleNamespace(gallery_blur_unknown=False)
    dialog = VideoPreviewDialog(tmp_path / "synthetic.mp4", asset(),
        allowed_root=tmp_path, source_image=still, settings=settings,
        frame_source=frame_source)
    qt_test_scope.show(dialog, size=(960, 680))
    until(qt_test_scope, lambda: dialog._shown_pts == 0)
    assert dialog.video.rating == dialog.source.rating == "unknown"
    assert dialog.video.viewer.image_label.graphicsEffect() is None
    assert dialog.source.viewer.image_label.graphicsEffect() is None
    assert not dialog.video.reveal_button.isVisible()
    assert not dialog.source.reveal_button.isVisible()


def test_temporary_reveal_survives_frames_then_seek_and_capture_reprotect(qt_test_scope, tmp_path):
    continue_frames = Event()

    def gated_frames(path, source_asset, *, allowed_root, start_pts, should_cancel):
        del path, allowed_root
        for point in source_asset.timing.frame_pts:
            if point < start_pts:
                continue
            if point == 2:
                while not continue_frames.is_set() and not should_cancel():
                    time.sleep(.005)
            if should_cancel():
                raise InterruptedError()
            yield VideoPreviewFrame(point, 64, 64, bytes([point * 30, 10, 180]) * 64 * 64)

    still = QImage(64, 64, QImage.Format_RGB888)
    still.fill(0xff123456)
    source_path = tmp_path / "original.png"
    dialog = VideoPreviewDialog(tmp_path / "synthetic.mp4", asset(),
        allowed_root=tmp_path, source_image=still, source_path=source_path,
        frame_source=gated_frames)
    qt_test_scope.show(dialog, size=(960, 680))
    until(qt_test_scope, lambda: dialog._shown_pts == 0)
    assert dialog.source.path == source_path  # The caller supplied pixels; no path read.
    dialog.toggle_playback()
    until(qt_test_scope, lambda: dialog._shown_pts == 1)
    dialog.video.reveal_temporarily()
    dialog.source.reveal_temporarily()
    assert dialog.video.viewer.image_label.graphicsEffect() is None
    assert dialog.source.viewer.image_label.graphicsEffect() is None
    continue_frames.set()
    until(qt_test_scope, lambda: dialog._shown_pts == 2)
    assert dialog.video._temporarily_revealed
    assert dialog.video.viewer.image_label.graphicsEffect() is None
    dialog.prepare_for_privacy_capture()
    assert isinstance(dialog.video.viewer.image_label.graphicsEffect(), QGraphicsBlurEffect)
    assert isinstance(dialog.source.viewer.image_label.graphicsEffect(), QGraphicsBlurEffect)
    dialog.video.reveal_temporarily()
    dialog.source.reveal_temporarily()
    dialog.seek_to_index(0)
    assert not dialog.video._temporarily_revealed
    assert not dialog.source._temporarily_revealed
    until(qt_test_scope, lambda: dialog._shown_pts == 0)
    assert isinstance(dialog.video.viewer.image_label.graphicsEffect(), QGraphicsBlurEffect)
