"""Connected user-facing generation result/readiness and frame transfer checks."""
import time
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
from PySide6.QtWidgets import QListWidget, QWidget

from core.background_jobs import BackgroundJobManager
from core.generation_planning import GenerationPlan
from qt_app.generation_dialog import GenerationDialog


def wait(app, predicate):
    deadline = time.monotonic() + 8
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    assert predicate()


def test_single_result_finishing_is_on_results_and_preserves_goal(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from core.generation_execution import GenerationExecutionService
    app = QApplication.instance(); jobs = BackgroundJobManager()
    root = tmp_path / "generation"
    path = root / ("gen-" + "a" * 32) / "result.png"; path.parent.mkdir(parents=True)
    Image.new("RGB", (128, 128), "navy").save(path)
    goal = {"schema_id": "collectigen.output-goal.v1", "final_width": 384,
            "final_height": 384, "detail_preference": "generative"}
    plan = GenerationPlan.create(None).revise({"seed": 42, "target_context": {"output_goal": goal}})
    receipt = {"state": "verified", "prepared": {"plan": plan.to_dict()}, "outputs": [{"path": str(path)}]}
    def verified(_service, expected):
        assert expected == receipt
        return [path]
    monkeypatch.setattr(GenerationExecutionService, "verified_output_paths", verified)
    dialog = GenerationDialog(jobs, storage_root=root)
    try:
        dialog.receive_receipt(receipt)
        assert dialog.tabs.tabText(3) == "Results && Queue"
        assert dialog.tabs.widget(3).isAncestorOf(dialog.finish_result_button)
        assert dialog.tabs.widget(4).isAncestorOf(dialog.check_button)
        assert not dialog.next_step_button.isHidden()
        dialog.next_step_button.click()
        assert dialog.tabs.currentIndex() == 3
        assert dialog.next_step_button.isHidden()
        dialog.finish_result_button.click()
        wait(app, lambda: len(dialog._finishing_dialogs) == 1 and not dialog.has_active_background_work())
        child = dialog._finishing_dialogs[0]
        assert (child.final_width.value(), child.final_height.value()) == (384, 384)
        assert path.exists() and dialog.receipt == receipt
        child.close()
    finally:
        dialog.request_background_shutdown(); wait(app, lambda: not dialog.has_active_background_work())
        dialog.close(); jobs.shutdown(); app.processEvents()


def test_extracted_frame_ingest_verifies_then_preserves_sources(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from qt_app import video_generation_workflow as workflow
    app = QApplication.instance(); jobs = BackgroundJobManager(); host = QWidget()
    host.state = SimpleNamespace(jobs=jobs, settings=None)
    host.navigation = QListWidget(); host.navigation.addItems(["Home", "Ingest", "Generate"])
    host.navigation.setCurrentRow(2)
    calls = []; allow = [False]
    host.ingest_page = SimpleNamespace(_start_ingest_import_preview=lambda *args, **kwargs:
        (calls.append((args, kwargs)) or allow[0]))
    monkeypatch.setattr(workflow, "_setup_window", lambda _host: host)
    monkeypatch.setattr(workflow, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    dialog = workflow.open_video_generation_workspace(host)
    path = tmp_path / "frame.png"; Image.new("RGB", (64, 64), "red").save(path)
    checked = []; payload = {"path": path, "verify_handoff": lambda: checked.append(True)}
    try:
        dialog.frame_ingest_requested.emit(payload)
        wait(app, lambda: dialog._task is None and len(calls) == 1)
        assert checked == [True] and host.navigation.currentRow() == 2
        assert not dialog._closed and "remains saved" in dialog.status.text()
        allow[0] = True
        dialog.frame_ingest_requested.emit(payload)
        wait(app, lambda: dialog._task is None and len(calls) == 2)
        assert calls[-1] == (("files", [path]), {"preserve_source": True})
        assert host.navigation.currentRow() == 1 and path.exists()
        payload["verify_handoff"] = lambda: (_ for _ in ()).throw(ValueError("Synthetic stale frame"))
        dialog.frame_ingest_requested.emit(payload)
        wait(app, lambda: dialog._task is None)
        assert len(calls) == 2 and "stale frame" in dialog.status.text()
    finally:
        dialog.close(); jobs.shutdown(); host.close(); app.processEvents()
