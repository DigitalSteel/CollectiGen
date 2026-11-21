"""Isolated synthetic 1080p review of protected local video playback."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _synthetic_clip(path: Path) -> None:
    import av
    from PIL import Image, ImageDraw

    with av.open(str(path), "w", format="mp4") as output:
        stream = output.add_stream("libx264", rate=24)
        stream.width, stream.height, stream.pix_fmt = 512, 288, "yuv420p"
        stream.options = {"preset": "ultrafast", "bf": "0"}
        for point in range(4):
            picture = Image.new("RGB", (512, 288), (24, 57, 88))
            pen = ImageDraw.Draw(picture)
            pen.rectangle((30 + point * 85, 64, 190 + point * 85, 224),
                          fill=(232, 134, 67), outline=(255, 240, 192), width=8)
            pen.text((20, 18), f"SYNTHETIC FRAME {point + 1}", fill=(255, 255, 255))
            frame = av.VideoFrame.from_image(picture)
            frame.pts, frame.time_base = point, Fraction(1, 24)
            for packet in stream.encode(frame):
                output.mux(packet)
        for packet in stream.encode(None):
            output.mux(packet)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    from tools.test_evidence import build_test_evidence, claim_output_directory

    output = claim_output_directory(args.output)
    os.environ.update(
        QT_QPA_PLATFORM="offscreen",
        TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"),
    )

    import qt_visual_test as visual
    from PySide6.QtGui import QFont, QFontDatabase, QImage
    from PySide6.QtWidgets import QApplication, QDialogButtonBox, QGraphicsBlurEffect
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from qt_app.video_preview_dialog import VideoPreviewDialog
    from core.video_decoder import verify_video_output
    from core.video_generation import Rational, VideoGenerationRequest
    from version import VERSION

    visual.OUTPUT = output
    visual.assert_test_paths_isolated()
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
    for font in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + font) < 0:
            raise RuntimeError("Segoe UI is required for supported captures")
    app.setFont(QFont("Segoe UI", 10))
    settings = SimpleNamespace(gallery_blur_unknown=True)
    still = QImage(512, 288, QImage.Format_RGB32)
    still.fill(0xff356285)  # Caller-supplied synthetic original still, never read from a path.
    views = []
    closed = {}

    def wait(ready, label):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            app.processEvents()
            if ready():
                return
            time.sleep(.01)
        raise RuntimeError(f"Synthetic video playback did not reach {label}.")

    def capture(dialog, name):
        view = visual.capture(app, dialog, name, 1600, 900)
        if view["actual_size"][1] > 900:
            view["issues"].append("Video player exceeded the 1080p shell-content height.")
        views.append(view)

    for theme in ("dark", "light"):
        apply_theme(app, theme)
        media_dir = output / f"synthetic-{theme}"
        media_dir.mkdir()
        path = media_dir / "owned-result.mp4"
        _synthetic_clip(path)
        request = VideoGenerationRequest(task="t2v", model_resource_id="sha256:" + "a" * 64,
            positive_prompt="Synthetic colored square", negative_prompt="",
            goal="Playback visual review", motion="Move square", camera="Fixed",
            width=512, height=288, frame_count=4, fps=Rational(24, 1), seed=1)
        asset = verify_video_output(path, request, allowed_root=media_dir).asset
        dialog = VideoPreviewDialog(path, asset, allowed_root=media_dir,
            source_image=still, settings=settings)
        dialog.show()
        wait(lambda: dialog._shown_pts == asset.timing.frame_pts[0]
             and not dialog.has_active_background_work(), "initial protected frame")
        for viewer in (dialog.video, dialog.source):
            if not isinstance(viewer.viewer.image_label.graphicsEffect(), QGraphicsBlurEffect):
                raise RuntimeError("Unknown synthetic content was not protected initially.")
        capture(dialog, f"initial_protected_{theme}")

        # These captures intentionally reveal only generated synthetic pixels.
        dialog.video.reveal_temporarily()
        dialog.source.reveal_temporarily()
        if any(viewer.viewer.image_label.graphicsEffect() is not None
               for viewer in (dialog.video, dialog.source)):
            raise RuntimeError("Temporary reveal did not expose the synthetic comparison.")
        capture(dialog, f"temporary_reveal_{theme}")

        dialog.seek_to_index(2)
        wait(lambda: dialog._shown_pts == asset.timing.frame_pts[2]
             and not dialog.has_active_background_work(), "reprotected seek")
        for viewer in (dialog.video, dialog.source):
            if not isinstance(viewer.viewer.image_label.graphicsEffect(), QGraphicsBlurEffect):
                raise RuntimeError("Seeking did not restore protection.")
        capture(dialog, f"seek_reprotected_{theme}")

        path.write_bytes(b"synthetic changed bytes after visual seek")
        dialog.toggle_playback()
        wait(lambda: "unavailable" in dialog.status.text(), "stale-media error")
        buttons = dialog.findChild(QDialogButtonBox)
        if buttons is None or not buttons.button(QDialogButtonBox.Close).isVisible():
            raise RuntimeError("The close action is inaccessible in the playback error state.")
        if not dialog.video.viewer.image_label.pixmap().isNull():
            raise RuntimeError("Stale media pixels remained visible after failure.")
        capture(dialog, f"changed_media_error_{theme}")
        dialog.close()
        try:
            wait(lambda: not dialog.isVisible() and not dialog.has_active_background_work(),
                 "safe close")
        except RuntimeError as exc:
            raise RuntimeError(f"{exc} visible={dialog.isVisible()} "
                f"active={dialog.has_active_background_work()} closing={dialog._closing} "
                f"timer={dialog._timer.isActive()} status={dialog.status.text()}") from exc
        closed[theme] = True

    report = dict(
        build_test_evidence(ROOT, VERSION, Path(__file__)),
        source_fixture="PyAV-authored synthetic silent H.264 MP4 and caller-supplied QImage",
        viewport=[1920, 1080],
        reveal_capture_scope="Synthetic pixels only; temporary reveal intentionally captured",
        views=views,
        closed_safely=closed,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review",
    )
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views),
        "issues": {view["name"]: view["issues"] for view in views if view["issues"]},
        "output": str(output)}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
