"""Selected image to fresh video draft, with exact source and saved evidence."""
from types import SimpleNamespace
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtWidgets import QApplication, QWidget

from core.annotation import GenerationRecord
from core.image_record import ImageRecord
from qt_app.video_generation_dialog import VideoGenerationDialog


class Jobs:
    def get(self, _job_id):
        return None


class Registry:
    def snapshot(self):
        return {"resources": {}}, "synthetic"


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


def source_image(path, *, format_name="PNG"):
    Image.new("RGB", (24, 16), (41, 53, 67)).save(path, format=format_name)
    return path


def save_record(path, records):
    record = ImageRecord(path, auto_load=False)
    record.loaded = True
    record.annotation.generation_records = records
    record.modified = True
    assert record.save_sidecar()


def immediate(dialog):
    dialog._run = lambda label, operation, completed, **kwargs: completed(operation())


def test_jpeg_handoff_keeps_original_and_derived_lineage_and_saved_prompt(app, tmp_path):
    path = source_image(tmp_path / "selected.jpg", format_name="JPEG")
    save_record(path, [GenerationRecord(positive_prompt="original still", negative_prompt="avoid haze",
        model="SDXL source model", raw={"original": "exact synthetic metadata"})])
    dialog = VideoGenerationDialog(Jobs(), Registry(), None, tmp_path / "video")
    immediate(dialog)
    dialog.task_choice.setCurrentIndex(dialog.task_choice.findData("i2v"))
    opened = []
    dialog.attach_source(path, on_attached=opened.append)
    assert opened == [dialog]
    assert dialog.positive.toPlainText() == "original still"
    assert dialog.negative.toPlainText() == "avoid haze"
    assert dialog._models == {"transformer": "", "text_encoder": "", "vae": ""}
    assert dialog._source_ref.sha256 != dialog._source_conversion.original_sha256
    assert dialog._source_provider(dialog._source_ref) == dialog._source_raw
    lineage = dialog._source_state_provider(dialog._source_ref)
    assert lineage["source_conversion"]["original_image_sha256"] == dialog._source_conversion.original_sha256
    assert lineage["source_conversion"]["source_png_sha256"] == dialog._source_ref.sha256
    assert lineage["generation_records"][0]["model"] == "SDXL source model"
    assert lineage["generation_records"][0]["raw"] == {"original": "exact synthetic metadata"}
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="source image changed"):
        dialog._source_provider(dialog._source_ref)
    dialog.deleteLater()


def test_multiple_saved_records_do_not_choose_prompt_and_existing_manual_text_survives(app, tmp_path):
    path = source_image(tmp_path / "selected.png")
    save_record(path, [GenerationRecord(positive_prompt="one"), GenerationRecord(positive_prompt="two")])
    dialog = VideoGenerationDialog(Jobs(), Registry(), None, tmp_path / "video")
    immediate(dialog)
    dialog.positive.setPlainText("manual video idea")
    dialog.attach_source(path)
    assert dialog.positive.toPlainText() == "manual video idea"
    assert len(dialog._source_snapshot["generation_records"]) == 2
    dialog.deleteLater()


def test_derived_frame_reference_is_frozen_and_rechecked_in_i2v_source_state(app, tmp_path):
    from hashlib import sha256
    from core.video_generation import DerivedFrameReference

    path = source_image(tmp_path / "frame.png")
    original_sha = sha256(path.read_bytes()).hexdigest()
    reference = DerivedFrameReference("video:synthetic", "a" * 64, "0", 17, 2,
        "PyAV", "b" * 64, original_sha)
    current = [reference]
    dialog = VideoGenerationDialog(Jobs(), Registry(), None, tmp_path / "video")
    immediate(dialog)
    dialog.attach_source(path, frame_reference_provider=lambda: current[0])
    assert dialog._source_snapshot["derived_frame"] == reference.to_dict()
    assert dialog._source_state_provider(dialog._source_ref)["derived_frame"] == reference.to_dict()
    current[0] = DerivedFrameReference("video:synthetic", "c" * 64, "0", 17, 2,
        "PyAV", "b" * 64, original_sha)
    with pytest.raises(ValueError, match="Source Image Knowledge changed"):
        dialog._source_state_provider(dialog._source_ref)
    dialog.deleteLater()


def test_unsupported_large_raw_record_keeps_prior_source_and_original(app, tmp_path):
    first = source_image(tmp_path / "first.png")
    large = source_image(tmp_path / "large.png")
    save_record(large, [GenerationRecord(raw={"unmodified": "z" * 17_000})])
    original_sidecar = large.with_suffix(".tags.json").read_bytes()
    dialog = VideoGenerationDialog(Jobs(), Registry(), None, tmp_path / "video")
    immediate(dialog)
    dialog.attach_source(first)
    held_ref = dialog._source_ref
    opened = []
    with pytest.raises(ValueError, match="original record is unchanged"):
        dialog.attach_source(large, on_attached=opened.append)
    assert not opened and dialog._source_ref == held_ref
    assert large.with_suffix(".tags.json").read_bytes() == original_sidecar
    dialog.deleteLater()


def test_workflow_creates_fresh_hosted_draft_and_waits_for_async_source(app, tmp_path, monkeypatch):
    import qt_app.video_generation_workflow as workflow
    host = QWidget()
    host.state = SimpleNamespace(jobs=Jobs(), settings=None)
    page = SimpleNamespace(drafts=[], add_workspace=lambda dialog, **kwargs: page.drafts.append(dialog))
    window = SimpleNamespace(navigation=SimpleNamespace(setCurrentRow=lambda row: None),
                             generation_page=page)
    monkeypatch.setattr(workflow, "_host", lambda parent: host)
    monkeypatch.setattr(workflow, "_setup_window", lambda parent: window)
    monkeypatch.setattr(workflow, "ModelResourceRegistry", lambda path: Registry())
    monkeypatch.setattr(workflow, "USER_DATA_DIR", tmp_path)
    pending = []
    monkeypatch.setattr(VideoGenerationDialog, "_run",
        lambda self, label, operation, completed, **kwargs: pending.append((operation, completed)))
    first = workflow.open_video_generation_workspace(host)
    first.positive.setPlainText("previous draft")
    first._models["transformer"] = "sha256:" + "a" * 64
    path = source_image(tmp_path / "selected.png")
    opened = []
    second = workflow.open_video_generation_workspace(host, source_path=path, on_opened=opened.append)
    assert first is not second and page.drafts == [first, second]
    assert second.task_choice.currentData() == "i2v"
    assert not opened
    operation, completed = pending.pop()
    completed(operation())
    assert opened == [second] and second in page.drafts
    assert first.positive.toPlainText() == "previous draft"
    assert first._models["transformer"] == "sha256:" + "a" * 64
    assert second._models["transformer"] == ""
    third = workflow.open_video_generation_workspace(host)
    assert third is not second and len(page.drafts) == 3
    for dialog in page.drafts:
        dialog.deleteLater()
    host.deleteLater()


@pytest.fixture
def ingest_handoff(app, tmp_path, monkeypatch):
    import qt_app.video_generation_workflow as workflow
    from PySide6.QtWidgets import QListWidget

    host = QWidget(); host.state = SimpleNamespace(jobs=Jobs(), settings=None)
    navigation = QListWidget(); navigation.addItems([str(n) for n in range(8)])
    navigation.setCurrentRow(7)
    window = SimpleNamespace(navigation=navigation,
        generation_page=SimpleNamespace(add_workspace=lambda *args, **kwargs: None))
    calls = []
    page = SimpleNamespace(_batch_task=None,
        _start_video_ingest_preview=lambda *args: calls.append(("video", args)) or object(),
        _start_ingest_import_preview=lambda *args, **kwargs: calls.append(("frame", args, kwargs)) or True)
    navigation.currentRowChanged.connect(
        lambda row: setattr(window, "ingest_page", page) if row == 1 else None)
    monkeypatch.setattr(workflow, "_host", lambda parent: host)
    monkeypatch.setattr(workflow, "_setup_window", lambda parent: window)
    monkeypatch.setattr(workflow, "ModelResourceRegistry", lambda path: Registry())
    monkeypatch.setattr(workflow, "USER_DATA_DIR", tmp_path)
    dialog = workflow.open_video_generation_workspace(host)
    immediate(dialog)
    video = {"receipt_path": tmp_path / "receipt.json", "source_path": tmp_path / "video.mp4",
             "receipt": {"job": "exact"}, "verified_outputs": lambda path: ["verified"]}
    frame = {"path": tmp_path / "frame.png", "verify_handoff": lambda: None}
    yield dialog, window, page, calls, video, frame
    dialog.deleteLater(); navigation.deleteLater(); host.deleteLater(); app.processEvents()


@pytest.mark.parametrize("kind", ["video", "frame"])
def test_ingest_handoff_materializes_lazy_page_once_and_preserves_exact_scope(app, ingest_handoff, kind):
    dialog, window, page, calls, video, frame = ingest_handoff
    signal = dialog.ingest_requested if kind == "video" else dialog.frame_ingest_requested
    payload = video if kind == "video" else frame
    assert not hasattr(window, "ingest_page")
    signal.emit(payload); signal.emit(payload)
    assert not calls
    app.processEvents()
    assert len(calls) == 1 and calls[0][0] == kind
    assert window.navigation.currentRow() == 1
    if kind == "frame":
        assert calls[0][1:] == (("files", [frame["path"].absolute()]), {"preserve_source": True})
    else:
        receipt, source, verifier = calls[0][1]
        assert (receipt, source) == (video["receipt_path"], video["source_path"])
        assert verifier(Path(receipt).absolute()) == ["verified"]
        with pytest.raises(ValueError, match="differs"):
            verifier(Path(receipt).with_name("another.json"))


@pytest.mark.parametrize("kind", ["video", "frame"])
@pytest.mark.parametrize("failure", ["busy", "rejected", "error", "navigation"])
def test_ingest_handoff_retains_result_on_failure_and_retries(app, ingest_handoff, kind, failure):
    dialog, window, page, calls, video, frame = ingest_handoff
    signal = dialog.ingest_requested if kind == "video" else dialog.frame_ingest_requested
    payload = video if kind == "video" else frame
    method = "_start_video_ingest_preview" if kind == "video" else "_start_ingest_import_preview"
    original = getattr(page, method)
    if failure == "busy":
        page._batch_task = object()
    elif failure == "rejected":
        setattr(page, method, lambda *args, **kwargs: None)
    elif failure == "error":
        def fail(*args, **kwargs):
            raise ValueError("synthetic preview error")
        setattr(page, method, fail)
    signal.emit(payload)
    if failure == "navigation":
        window.navigation.setCurrentRow(2)
    app.processEvents()
    assert not calls
    assert window.navigation.currentRow() == (2 if failure == "navigation" else 7)
    assert "remains" in dialog.status.text()
    page._batch_task = None; setattr(page, method, original)
    signal.emit(payload); app.processEvents()
    assert len(calls) == 1


def test_frame_verification_does_not_steal_navigation_or_admit_stale_result(app, ingest_handoff):
    dialog, window, page, calls, video, frame = ingest_handoff
    pending = []
    dialog._run = lambda label, operation, completed: pending.append((operation, completed))
    dialog.frame_ingest_requested.emit(frame)
    window.navigation.setCurrentRow(2)
    operation, completed = pending.pop()
    completed(operation()); app.processEvents()
    assert not calls and window.navigation.currentRow() == 2
    assert "Navigation changed" in dialog.status.text()


def test_video_handoff_freezes_selected_paths_before_deferred_admission(app, ingest_handoff):
    dialog, window, page, calls, video, frame = ingest_handoff
    original = video["receipt_path"], video["source_path"]
    dialog.ingest_requested.emit(video)
    video["receipt_path"] = video["receipt_path"].with_name("other.json")
    video["source_path"] = video["source_path"].with_name("other.mp4")
    app.processEvents()
    assert calls[0][1][:2] == original


def test_failed_attachment_does_not_call_opened_or_mutate_previous_draft(app, tmp_path, monkeypatch):
    import qt_app.video_generation_workflow as workflow
    host = QWidget(); host.state = SimpleNamespace(jobs=Jobs(), settings=None)
    page = SimpleNamespace(drafts=[], add_workspace=lambda dialog, **kwargs: page.drafts.append(dialog))
    window = SimpleNamespace(navigation=SimpleNamespace(setCurrentRow=lambda row: None),
                             generation_page=page)
    monkeypatch.setattr(workflow, "_host", lambda parent: host)
    monkeypatch.setattr(workflow, "_setup_window", lambda parent: window)
    monkeypatch.setattr(workflow, "ModelResourceRegistry", lambda path: Registry())
    monkeypatch.setattr(workflow, "USER_DATA_DIR", tmp_path)
    def failed_read(self, label, operation, completed, **kwargs):
        try:
            completed(operation())
        except Exception as exc:
            self._set_status(exc)
    monkeypatch.setattr(VideoGenerationDialog, "_run", failed_read)
    first = workflow.open_video_generation_workspace(host)
    first.positive.setPlainText("keep me")
    opened = []
    second = workflow.open_video_generation_workspace(host,
        source_path=tmp_path / "missing.png", on_opened=opened.append)
    assert "missing" in second.status.text().casefold() or "cannot find" in second.status.text().casefold()
    assert not opened and first.positive.toPlainText() == "keep me"
    assert second is not first
    for dialog in page.drafts:
        dialog.deleteLater()
    host.deleteLater()
