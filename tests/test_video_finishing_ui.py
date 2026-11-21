"""Synthetic video finishing controls, ownership and Ingest projection."""
from hashlib import sha256
from time import monotonic

from PySide6.QtTest import QTest
import pytest

from core.background_jobs import BackgroundJobManager
from core.video_decoder import verify_video_output
from core.video_finishing import verified_trimmed_output
from qt_app.video_finishing_dialog import VideoFinishingDialog
from test_video_decoder import make_clip, request


def _wait(scope, condition, seconds=12):
    deadline = monotonic() + seconds
    while not condition() and monotonic() < deadline:
        QTest.qWait(20)
        scope.app.processEvents()
    assert condition()


def _descriptor(path, asset, reviewed):
    return {"media_type": "video", "path": str(path), "sha256": asset.sha256,
        "byte_length": asset.byte_length, "source_asset": asset.to_dict(),
        "review_status": "needs_review", "generation": {
            "job_id": "job-1", "prompt_id": "prompt-1", "attempt_id": "attempt-1",
            "request_fingerprint": "a" * 64, "graph_fingerprint": "b" * 64,
            "request": reviewed.to_dict(), "resource_bindings": [
                {"role": "transformer", "sha256": "c" * 64}],
            "source_image": None, "raw_runtime_history": {}},
        "output_receipt": {"path": str(path.parent / "receipt.json"), "sha256": "d" * 64}}


def test_finishing_controls_extract_trim_handoff_and_keep_original(qt_test_scope, tmp_path):
    source = make_clip(tmp_path / "generated.mp4")
    reviewed = request()
    asset = verify_video_output(source, reviewed, allowed_root=tmp_path).asset
    original = source.read_bytes()
    descriptor = _descriptor(source, asset, reviewed)
    jobs = BackgroundJobManager()
    dialog = VideoFinishingDialog(jobs, source, asset, reviewed,
        allowed_root=tmp_path, storage_root=tmp_path,
        verified_source=lambda: [descriptor])
    qt_test_scope.show(dialog, size=(700, 500))
    assert "continuation" in dialog.findChild(type(dialog.status)).text() or "continuation" in (
        " ".join(label.text() for label in dialog.findChildren(type(dialog.status))))
    assert not dialog.remix_button.isEnabled() and not dialog.ingest_button.isEnabled()
    dialog.frame_slider.setValue(3)
    assert dialog.frame_index.value() == 3 and "0." in dialog.frame_time.text()
    dialog.extract_button.click()
    assert not dialog.frame_index.isEnabled()
    _wait(qt_test_scope, lambda: dialog._task is None and dialog._frame_result is not None)
    extracted = dialog._frame_result
    assert extracted.reference.ordinal == 2
    assert extracted.output_path.is_file() and extracted.receipt_path.is_file()
    selected = []
    dialog.remix_requested.connect(lambda path: selected.append(("remix", path)))
    dialog.animate_requested.connect(lambda path: selected.append(("animate", path)))
    dialog.remix_button.click()
    _wait(qt_test_scope, lambda: len(selected) == 1)
    dialog.animate_button.click()
    _wait(qt_test_scope, lambda: len(selected) == 2)
    assert [kind for kind, _ in selected] == ["remix", "animate"]
    assert all(item["path"] == extracted.output_path
               and item["frame_reference_provider"]().output_sha256 == extracted.reference.output_sha256
               for _, item in selected)

    kept = []
    dialog.frame_ingest_requested.connect(kept.append)
    dialog.frame_ingest_button.click()
    _wait(qt_test_scope, lambda: bool(kept))
    assert kept[0]["path"] == extracted.output_path
    assert kept[0]["verify_handoff"]().sidecar_sha256 == kept[0]["sidecar_sha256"]
    assert extracted.output_path.with_suffix(".tags.json").is_file()

    dialog.first_handle.setValue(2); dialog.last_handle.setValue(3)
    assert (dialog.first_frame.value(), dialog.last_frame.value()) == (2, 3)
    assert dialog.trim_button.isEnabled()
    dialog.trim_button.click()
    _wait(qt_test_scope, lambda: dialog._task is None and dialog._trim_result is not None)
    trimmed = dialog._trim_result
    assert trimmed.output_path.is_file() and trimmed.receipt_path.is_file()
    projected = verified_trimmed_output(trimmed, descriptor, reviewed)
    assert projected["source_asset"]["sha256"] == trimmed.verification.asset.sha256
    assert projected["generation"]["native_output"]["sha256"] == asset.sha256
    payloads = []
    dialog.ingest_requested.connect(payloads.append)
    dialog.ingest_button.click()
    _wait(qt_test_scope, lambda: dialog._task is None and bool(payloads))
    payload = payloads[0]
    assert payload["source_path"] == str(trimmed.output_path)
    assert payload["verified_outputs"](payload["receipt_path"])[0]["sha256"] == trimmed.verification.asset.sha256

    reopened = VideoFinishingDialog(BackgroundJobManager(), source, asset, reviewed,
        allowed_root=tmp_path, storage_root=tmp_path,
        verified_source=lambda: [descriptor])
    qt_test_scope.show(reopened, size=(790, 650))
    reopened.load_saved_finishes()
    _wait(qt_test_scope, lambda: reopened._task is None and bool(reopened._saved_frames)
          and bool(reopened._saved_trims))
    assert reopened.saved_frame.count() == 2 and reopened.saved_trim.count() == 2
    assert reopened.frame_ingest_button.isEnabled() and reopened.ingest_button.isEnabled()
    reopened.frame_slider.setValue(4)
    assert reopened.saved_frame.currentIndex() == 0 and not reopened.frame_ingest_button.isEnabled()
    reopened.saved_frame.setCurrentIndex(1)
    assert reopened.frame_index.value() == 3 and reopened.frame_ingest_button.isEnabled()
    reopened.close(); _wait(qt_test_scope, lambda: reopened._finished_close)
    from core.video_ingest import _descriptor as ingest_descriptor
    assert ingest_descriptor(payload["verified_outputs"], trimmed.receipt_path,
        trimmed.output_path, lambda: False)["sha256"] == trimmed.verification.asset.sha256
    with pytest.raises(ValueError, match="differs"):
        payload["verified_outputs"](tmp_path / "foreign-receipt.json")
    trimmed.receipt_path.write_bytes(trimmed.receipt_path.read_bytes() + b"stale")
    with pytest.raises(ValueError, match="receipt"):
        payload["verified_outputs"](payload["receipt_path"])
    extracted.output_path.write_bytes(extracted.output_path.read_bytes() + b"stale")
    dialog.remix_button.click()
    _wait(qt_test_scope, lambda: dialog._task is None)
    assert len(selected) == 2 and "changed" in dialog.status.text().lower()
    dialog.frame_index.setValue(4)
    assert not dialog.remix_button.isEnabled() and not dialog.animate_button.isEnabled()
    dialog.last_frame.setValue(4)
    assert not dialog.ingest_button.isEnabled()
    assert source.read_bytes() == original and sha256(original).hexdigest() == asset.sha256
    dialog.close()
    _wait(qt_test_scope, lambda: dialog._finished_close)


def test_finishing_interval_requires_shorter_clip(qt_test_scope, tmp_path):
    source = make_clip(tmp_path / "generated.mp4")
    reviewed = request()
    asset = verify_video_output(source, reviewed, allowed_root=tmp_path).asset
    dialog = VideoFinishingDialog(BackgroundJobManager(), source, asset, reviewed,
        allowed_root=tmp_path, storage_root=tmp_path,
        verified_source=lambda: [_descriptor(source, asset, reviewed)])
    qt_test_scope.show(dialog, size=(700, 500))
    assert not dialog.trim_button.isEnabled()
    dialog.first_frame.setValue(3); dialog.last_frame.setValue(2)
    assert not dialog.trim_button.isEnabled()
    dialog.last_frame.setValue(4)
    assert dialog.trim_button.isEnabled()
    handoffs = []
    finishing_task = object()
    dialog._task = finishing_task
    dialog._closing = True
    dialog._complete(finishing_task, handoffs.append, {"late": "frame handoff"})
    assert not handoffs and dialog._finished_close
    dialog.close()


def test_finishing_shutdown_waits_for_running_owned_extraction(qt_test_scope, tmp_path, monkeypatch):
    from threading import Event
    import qt_app.video_finishing_dialog as finishing_ui

    source = make_clip(tmp_path / "generated.mp4")
    reviewed = request()
    asset = verify_video_output(source, reviewed, allowed_root=tmp_path).asset
    entered, release = Event(), Event()
    def blocked(*_args, should_cancel=None, **_kwargs):
        entered.set()
        release.wait(5)
        if should_cancel and should_cancel():
            raise InterruptedError("Video extraction cancelled safely.")
        raise AssertionError("The cancelled extraction should not publish.")
    monkeypatch.setattr(finishing_ui, "extract_verified_frame", blocked)
    dialog = VideoFinishingDialog(BackgroundJobManager(), source, asset, reviewed,
        allowed_root=tmp_path, storage_root=tmp_path,
        verified_source=lambda: [_descriptor(source, asset, reviewed)])
    qt_test_scope.show(dialog, size=(700, 500))
    finished = []
    dialog.background_work_finished.connect(lambda: finished.append(True))
    dialog.extract_button.click()
    _wait(qt_test_scope, entered.is_set)
    assert dialog.request_background_shutdown()
    assert not finished and not dialog._finished_close
    release.set()
    _wait(qt_test_scope, lambda: dialog._finished_close)
    assert finished == [True]
    assert not list(tmp_path.glob("finishing/frame-*.png"))
