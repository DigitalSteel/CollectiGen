from __future__ import annotations

from types import SimpleNamespace

from PIL import Image
from PySide6.QtWidgets import QApplication

from qt_app.generation_finishing_dialog import GenerationFinishingDialog


class ImmediateJobs:
    def __init__(self):
        self.resources = []
        self.cancelled = []

    def submit_observed(self, name, worker, completed, *, resource, key, progress_listener):
        self.resources.append(resource)
        job = SimpleNamespace(id=f"job-{len(self.resources)}", state="running",
                              result=None, error="", cancel_requested=False)
        try:
            job.result = worker(job)
            job.state = "complete"
        except Exception as exc:
            job.error = str(exc); job.state = "failed"
        completed(job)
        return job, "observer"

    def cancel(self, job_id):
        self.cancelled.append(job_id)


def fixture(tmp_path):
    root = tmp_path / "generation"
    paths = []
    for char in ("a", "b"):
        path = root / ("gen-" + char * 32) / "result.png"
        path.parent.mkdir(parents=True)
        Image.new("RGB", (64, 32), "navy").save(path)
        paths.append(path)
    return root, paths, lambda: list(paths)


def test_selected_winners_finish_sequentially_and_emit_verified_ingest(tmp_path):
    app = QApplication.instance() or QApplication([])
    root, paths, verified = fixture(tmp_path)
    jobs = ImmediateJobs()
    dialog = GenerationFinishingDialog(jobs, root, paths, verified)
    emitted = []
    dialog.ingest_requested.connect(emitted.append)
    for index in range(2):
        dialog.winner.setCurrentIndex(index)
        dialog.inspect_winner()
        assert dialog.final_width.value() == 128
        assert dialog.final_height.value() == 64
        dialog.preview_finish()
        assert dialog.finish_button.isEnabled()
        dialog.create_version()
        assert dialog.ingest_button.isEnabled()
        dialog.send_to_ingest()
    assert len(emitted) == 2
    assert emitted[0][0] != emitted[1][0]
    assert all(path.is_file() for path in (emitted[0][0], emitted[1][0]))
    assert jobs.resources and set(jobs.resources) == {"io"}
    assert all(path.is_file() for path in paths)
    dialog.close(); app.processEvents()


def test_refine_emits_remix_goal_and_close_drains(tmp_path):
    app = QApplication.instance() or QApplication([])
    root, paths, verified = fixture(tmp_path)
    dialog = GenerationFinishingDialog(ImmediateJobs(), root, paths[:1], verified)
    emitted = []
    finished = []
    dialog.refine_requested.connect(emitted.append)
    dialog.background_work_finished.connect(lambda: finished.append(True))
    dialog.inspect_winner()
    dialog.refine_winner()
    assert emitted[0]["task"] == "remix"
    assert emitted[0]["path"] == paths[0]
    assert paths[0] in emitted[0]["verified_source"]()
    assert not dialog.has_active_background_work()
    assert len(finished) == 2  # inspect and refine both reached a terminal state
    dialog.request_background_shutdown()
    assert len(finished) == 3
    app.processEvents()


def test_deferred_goal_prefills_each_winner_after_exact_review(tmp_path):
    app = QApplication.instance() or QApplication([])
    root, paths, verified = fixture(tmp_path)
    dialog = GenerationFinishingDialog(ImmediateJobs(), root, paths, verified,
        initial_goals={paths[0]: {"final_width": 192, "final_height": 96},
                       paths[1]: {"final_width": 256, "final_height": 128}})
    dialog.inspect_winner()
    assert (dialog.final_width.value(), dialog.final_height.value()) == (192, 96)
    dialog.winner.setCurrentIndex(1)
    dialog.inspect_winner()
    assert (dialog.final_width.value(), dialog.final_height.value()) == (256, 128)
    dialog.winner.setCurrentIndex(0)
    dialog.inspect_winner()
    assert (dialog.final_width.value(), dialog.final_height.value()) == (192, 96)
    dialog.close(); app.processEvents()


def test_winner_switch_restores_edited_size_and_fixed_aspect(tmp_path):
    app = QApplication.instance() or QApplication([])
    root, paths, verified = fixture(tmp_path)
    dialog = GenerationFinishingDialog(ImmediateJobs(), root, paths, verified)
    dialog.inspect_winner()
    dialog.final_width.setValue(192)
    assert dialog.final_height.value() == 96
    assert dialog.scale_preset.currentText() == "Custom"
    assert "aspect ratio is preserved" in dialog.aspect_note.text()
    dialog.final_height.setValue(80)
    assert (dialog.final_width.value(), dialog.final_height.value()) == (160, 80)
    dialog.final_width.setValue(192)
    assert dialog.final_height.value() == 96
    dialog.scale_preset.setCurrentIndex(dialog.scale_preset.findText("Native 1× (reference)"))
    assert (dialog.final_width.value(), dialog.final_height.value()) == (192, 96)
    assert "bounds" in dialog.status.text()
    dialog.scale_preset.setCurrentIndex(dialog.scale_preset.findText("3× size"))
    dialog.winner.setCurrentIndex(1); app.processEvents()
    assert (dialog.final_width.value(), dialog.final_height.value()) == (128, 64)
    dialog.scale_preset.setCurrentIndex(dialog.scale_preset.findText("4× size"))
    assert (dialog.final_width.value(), dialog.final_height.value()) == (256, 128)
    dialog.winner.setCurrentIndex(0); app.processEvents()
    assert (dialog.final_width.value(), dialog.final_height.value()) == (192, 96)
    dialog.close(); app.processEvents()


def test_native_reference_preset_blocks_resize_but_opens_remix(tmp_path):
    app = QApplication.instance() or QApplication([])
    root = tmp_path / "generation"
    path = root / ("gen-" + "c" * 32) / "result.png"
    path.parent.mkdir(parents=True)
    Image.new("RGB", (128, 64), "navy").save(path)
    dialog = GenerationFinishingDialog(ImmediateJobs(), root, (path,), lambda: [path])
    dialog.inspect_winner()
    dialog.scale_preset.setCurrentIndex(dialog.scale_preset.findText("Native 1× (reference)"))
    assert (dialog.final_width.value(), dialog.final_height.value()) == (128, 64)
    assert not dialog.preview_button.isEnabled()
    assert dialog.refine_button.isEnabled()
    emitted = []
    dialog.refine_requested.connect(emitted.append)
    dialog.refine_winner()
    assert emitted[0]["output_goal"]["final_width"] == 128
    assert emitted[0]["output_goal"]["final_height"] == 64
    assert emitted[0]["task"] == "remix"
    dialog.close(); app.processEvents()


def test_oversized_default_uses_exact_bounded_fallback_not_previous_winner(tmp_path, monkeypatch):
    import qt_app.generation_finishing_dialog as finishing_ui
    app = QApplication.instance() or QApplication([])
    root, paths, verified = fixture(tmp_path)
    original_inspect = finishing_ui.inspect_generation_finish_source
    def inspect(path, **kwargs):
        if path == paths[1]:
            return {"source": str(path), "width": 5000, "height": 4000, "sha256": "a" * 64}
        return original_inspect(path, **kwargs)
    monkeypatch.setattr(finishing_ui, "inspect_generation_finish_source", inspect)
    dialog = GenerationFinishingDialog(ImmediateJobs(), root, paths, verified)
    dialog.inspect_winner()
    dialog.final_width.setValue(192)
    dialog.winner.setCurrentIndex(1); app.processEvents()
    width, height = dialog.final_width.value(), dialog.final_height.value()
    assert (width, height) != (192, 96)
    assert width * 4000 == height * 5000
    assert width <= 8192 and height <= 8192 and width * height <= 40_000_000
    assert "Native 5000" in dialog.review.text()
    dialog.close(); app.processEvents()


def test_saved_version_reopens_with_protected_preview(tmp_path):
    app = QApplication.instance() or QApplication([])
    root, paths, verified = fixture(tmp_path)
    settings = SimpleNamespace(gallery_blur_unknown=True)
    first = GenerationFinishingDialog(ImmediateJobs(), root, paths[:1], verified,
                                      settings=settings)
    first.inspect_winner(); first.preview_finish(); first.create_version()
    first.close(); app.processEvents()
    reopened = GenerationFinishingDialog(ImmediateJobs(), root, paths[:1], verified,
                                         settings=settings)
    reopened.inspect_winner(); reopened.load_saved_versions()
    assert reopened.saved_version.count() == 1
    assert reopened.ingest_button.isEnabled()
    reopened.preview_saved_image()
    assert reopened.image_preview._requires_blur
    reopened.image_preview.reveal_temporarily()
    assert reopened.image_preview._temporarily_revealed
    reopened.prepare_for_privacy_capture()
    assert not reopened.image_preview._temporarily_revealed
    emitted = []
    reopened.ingest_requested.connect(emitted.append)
    reopened.send_to_ingest()
    assert len(emitted) == 1 and emitted[0][0].is_file()
    reopened.close(); app.processEvents()
