"""Synthetic sequential group controller checks with early and delayed callbacks."""
from types import SimpleNamespace
import hashlib

from PIL import Image

from PySide6.QtCore import QObject, Signal, Qt
from PySide6.QtWidgets import QDialog

from core.generation_experiments import build_experiment
from core.annotation import GenerationResource
from core.generation_planning import GenerationPlan
from qt_app import generation_experiment_dialog as module


def test_open_saved_alternatives_acceptance_does_not_require_instance_enum(monkeypatch, tmp_path):
    # Proxy-only enum regression;real Qt reading guards have their own tests.
    monkeypatch.setattr(module, "close_learning_libraries", lambda _owner: True)
    from qt_app import generation_saved_work_dialog
    calls = []
    class Browser:
        selected_path = str(tmp_path / "saved-group.json")
        selected_digest = "a" * 64
        background_work_finished = SimpleNamespace(connect=lambda _callback: None)
        def __init__(self, *_args, **_kwargs): pass
        def exec(self): return QDialog.Accepted
    monkeypatch.setattr(generation_saved_work_dialog, "SavedGenerationWorkDialog", Browser)
    owner = SimpleNamespace(jobs=object(), storage_root=tmp_path,
                            _notify_background_work_finished=lambda: None)
    view = SimpleNamespace(busy=lambda: False, owner=owner, refresh_actions=lambda: None,
                           _run=lambda name, _prepare, _done: calls.append(name))
    module.GenerationExperimentDialog.open_group(view)
    assert calls == ["Open generation alternatives"]
    assert view._saved_work_dialog is None


class Signals(QObject):
    complete = Signal(object)
    failed = Signal(str)
    cancelled = Signal()


class ImmediateTask:
    def __init__(self, _jobs, _name, call, **_kwargs):
        self.call = call
        self.signals = Signals()

    def start(self):
        try:
            self.signals.complete.emit(self.call(None))
        except Exception as exc:
            self.signals.failed.emit(str(exc))


class Owner(QDialog):
    result_action_requested = Signal(object)
    ingest_requested = Signal(object)
    def __init__(self, root):
        super().__init__()
        self.storage_root = root
        self.jobs = SimpleNamespace(cancel=self.cancel)
        self.cancelled = []
        self.plan = GenerationPlan.create(None).revise({"seed": 7,
            "safety_policy": {"policy_version": 1, "state": "allowed", "reviewed": True}})
        self.binding = {"resource_id": "sha256:" + "a" * 64}
        self.adapter = object()
        self.registry = None
        self.settings = None
        self.source_current_provider = None
        self.source_image_provider = None
        self.source_current = {}
        self._shutdown_requested = False

    def cancel(self, job_id):
        self.cancelled.append(job_id)

    def _update_actions(self):
        pass

    def _notify_background_work_finished(self):
        pass

    def _reference_image(self, _sha):
        raise AssertionError("This source-free fixture has no reference images")


class FakeService:
    def __init__(self, *, early):
        self.early = early
        self.calls = []
        self.listeners = []

    def submit(self, _adapter, prepared, *, confirmed, listener):
        assert confirmed and prepared["marker"] == "reviewed"
        index = len(self.calls)
        self.calls.append(index)
        receipt = {"job_id": f"job-{index}", "state": "verified"}
        job = SimpleNamespace(id=f"job-{index}", result=receipt, error="", state="complete")
        if self.early:
            listener(job)
        else:
            self.listeners.append((listener, job))
        return job

    def finish(self):
        listener, job = self.listeners.pop(0)
        listener(job)


def reviewed_dialog(tmp_path, monkeypatch, *, early):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    owner = Owner(tmp_path)
    dialog = module.GenerationExperimentDialog(owner)
    dialog.service = FakeService(early=early)
    dialog.experiment = build_experiment(owner.plan, axis="seed", values=(11, 12))
    dialog.path = tmp_path / "experiments" / "group.json"
    dialog.digest = dialog._persist()
    dialog.prepared = {row["id"]: {"marker": "reviewed"}
                       for row in dialog.experiment["candidates"]}
    dialog.review_identity = dialog._identity()
    dialog.refresh_tree()
    dialog.workspaces.setCurrentIndex(1)
    dialog.ack.setChecked(True)
    return owner, dialog


def test_exact_group_open_checks_digest_and_resets_all_submission_reviews(
        qt_test_scope, tmp_path, monkeypatch):
    owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=True)
    original = dialog.experiment
    original_path = dialog.path
    original_digest = dialog.digest
    dialog.safety_review.setChecked(True)
    dialog.ack.setChecked(True)
    assert dialog.ack.isChecked()
    assert dialog.open_exact_group(original_path, '0' * 64, original['id'])
    # A valid pointer is queued but changed bytes never replace the live group.
    assert dialog.experiment == original
    assert 'changed' in dialog.status.text().lower()
    assert dialog.open_exact_group(original_path, original_digest, original['id'])
    assert dialog.experiment['id'] == original['id']
    assert not dialog.ack.isChecked() and not dialog.safety_review.isChecked()
    assert dialog.prepared == {} and dialog.review_identity is None
    assert dialog.service.calls == []
    owner._closed = True
    assert not dialog.open_exact_group(original_path, original_digest, original['id'])


def test_early_job_callbacks_run_each_candidate_once(qt_test_scope, tmp_path, monkeypatch):
    owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=True)
    assert dialog.options_form.labelForField(dialog.count).text() == "Alternatives (one at a time)"
    assert "sequentially" in dialog.sequence_note.text()
    assert dialog.start.isEnabled()
    assert dialog.result_panel.isHidden()
    assert not dialog.start.isHidden()
    dialog.workspaces.setCurrentIndex(0)
    assert dialog.start.isHidden()
    dialog.workspaces.setCurrentIndex(1)
    assert not dialog.start.isHidden()
    dialog.start_group()
    assert dialog.service.calls == [0, 1]
    assert [row["state"] for row in dialog.experiment["candidates"]] == ["verified", "verified"]
    assert [row["job_id"] for row in dialog.experiment["candidates"]] == ["job-0", "job-1"]
    assert not dialog.busy()
    assert not dialog.result_panel.isHidden()
    assert dialog.start.isHidden()
    assert owner.cancelled == []


def test_pause_after_current_and_changed_binding_stop_pending(qt_test_scope, tmp_path, monkeypatch):
    owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=False)
    dialog.start_group()
    assert dialog.service.calls == [0]
    dialog.pause_after_current()
    dialog.service.finish()
    assert dialog.service.calls == [0]
    assert [row["state"] for row in dialog.experiment["candidates"]] == ["verified", "pending"]
    assert not dialog.busy()
    owner.binding = {"resource_id": "sha256:" + "b" * 64}
    dialog.refresh_actions()
    assert not dialog.start.isEnabled()


def test_cancel_current_requests_only_current_job(qt_test_scope, tmp_path, monkeypatch):
    owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=False)
    dialog.start_group()
    dialog.cancel_current()
    assert owner.cancelled == ["job-0"]
    dialog.service.finish()
    assert dialog.service.calls == [0]


def test_reviewed_source_candidates_can_pass_safety_preflight(qt_test_scope, tmp_path, monkeypatch):
    owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=False)
    class Adapter:
        def prepare(self, plan, _binding, _registry, *, source_current):
            assert source_current == {}
            if not plan.safety_policy["reviewed"]:
                raise ValueError("Content safety has not been explicitly reviewed and allowed.")
            return {"valid": True, "plan": plan.to_dict()}
    owner.adapter = Adapter()
    dialog.prepared = {}
    dialog.safety_review.setChecked(True)
    dialog.prepare_group()
    assert len(dialog.prepared) == 2, dialog.status.text()
    assert all(row["plan"]["safety_policy"]["reviewed"]
               for row in dialog.experiment["candidates"])


def test_failed_review_save_cannot_authorize_unsaved_candidates(qt_test_scope, tmp_path, monkeypatch):
    owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=False)
    class Adapter:
        def prepare(self, plan, *_args, **_kwargs):
            return {"valid": True, "plan": plan.to_dict()}
    owner.adapter = Adapter()
    dialog.prepared = {}
    dialog.safety_review.setChecked(True)
    def fail_save():
        raise OSError("synthetic read-back failure")
    monkeypatch.setattr(dialog, "_persist", fail_save)
    dialog.prepare_group()
    dialog.ack.setChecked(True)
    assert not dialog.start.isEnabled()


def test_failed_new_group_save_keeps_opened_group_and_shows_error(qt_test_scope, tmp_path, monkeypatch):
    _owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=False)
    previous_id = dialog.experiment["id"]
    previous_path = dialog.path
    previous_digest = dialog.digest
    dialog.workspaces.setCurrentIndex(0)
    dialog.group_name.setText("Unsaved second group")

    def fail_save():
        raise OSError("synthetic new-group save failure")

    monkeypatch.setattr(dialog, "_persist", fail_save)
    dialog.create_group()
    assert "synthetic new-group save failure" in dialog.status.text()
    assert not dialog.status.isHidden()
    assert dialog.workspaces.currentIndex() == 0
    assert dialog.experiment["id"] == previous_id
    assert dialog.path == previous_path and dialog.digest == previous_digest


def test_saved_failed_label_cannot_retry_unreconciled_submission(qt_test_scope, tmp_path, monkeypatch):
    _owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=False)
    row = dialog.experiment["candidates"][0]
    row.update(state="failed", job_id="submitted-but-unknown")
    dialog.digest = dialog._persist()
    class UncertainService(FakeService):
        def recover(self, job_id, **_kwargs):
            assert job_id == "submitted-but-unknown"
            return {"job_id": job_id, "state": "outcome_unknown", "proven_unsubmitted": False}
    dialog.service = UncertainService(early=False)
    dialog.refresh_tree()
    dialog.tree.topLevelItem(0).setSelected(True)
    dialog.retry_selected()
    assert dialog.experiment["candidates"][0]["state"] != "pending"


def test_shutdown_during_submit_io_cancels_admitted_job(qt_test_scope, tmp_path, monkeypatch):
    owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=False)
    class ShutdownService(FakeService):
        def submit(self, *args, **kwargs):
            job = super().submit(*args, **kwargs)
            owner._shutdown_requested = True
            return job
    dialog.service = ShutdownService(early=False)
    dialog.start_group()
    assert dialog.service.calls == [0]
    assert owner.cancelled == ["job-0"]
    assert dialog.experiment["candidates"][1]["state"] == "pending"


def test_lora_choice_refresh_preserves_only_same_exact_resource(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    owner = Owner(tmp_path)
    def lora(identity, sha):
        return GenerationResource(id=identity, role="lora", name=identity + ".safetensors",
                                  hashes={"sha256": sha * 64},
                                  weights={"model": .5, "text_encoder": .5}).to_dict()
    owner.plan = owner.plan.revise({"resources": [lora("one", "a"), lora("two", "b")]})
    dialog = module.GenerationExperimentDialog(owner)
    dialog.axis.setCurrentIndex(dialog.axis.findData("lora_weight"))
    dialog.lora.setCurrentIndex(dialog.lora.findData("two"))
    assert dialog.lora.currentData() == "two"
    owner.plan = owner.plan.revise({"resources": [lora("one", "a"), lora("two", "b"), lora("three", "c")]})
    dialog.refresh_actions()
    assert dialog.lora.currentData() == "two"
    owner.plan = owner.plan.revise({"resources": [lora("one", "a"), lora("two", "d")]})
    dialog.refresh_actions()
    assert dialog.lora.currentData() == "one"
    owner.plan = owner.plan.revise({"resources": []})
    dialog.refresh_actions()
    assert dialog.lora.count() == 0
    assert not dialog.build.isEnabled()


def test_verified_selected_result_loads_bounded_protected_thumbnail(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=False)
    result = tmp_path / "result.png"
    Image.new("RGB", (512, 512), "navy").save(result)
    sha = hashlib.sha256(result.read_bytes()).hexdigest()
    row = dialog.experiment["candidates"][0]
    row.update(state="verified", job_id="synthetic-job")
    dialog.digest = dialog._persist()
    dialog._verified = lambda rows: [(rows[0], {"outputs": [{"sha256": sha}]}, [str(result)])]
    dialog.refresh_tree()
    dialog.tree.topLevelItem(0).setSelected(True)
    qt_test_scope.app.processEvents()
    assert dialog.result_view.path == result
    assert dialog.result_view.viewer._source.width() <= 320
    assert dialog.result_view.viewer._source.height() <= 240
    assert "protected thumbnail" in dialog.result_status.text()
    assert dialog.finish.isEnabled()


def test_named_group_creation_uses_friendly_name(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    owner = Owner(tmp_path)
    dialog = module.GenerationExperimentDialog(owner)
    dialog.axis.setCurrentIndex(dialog.axis.findData("seed"))
    dialog.values.setPlainText("11\n12")
    dialog.group_name.setText("Blue lighting options")
    dialog.create_group()
    assert dialog.experiment["name"] == "Blue lighting options"
    assert dialog.path.is_file()


def test_candidate_draft_action_names_separate_copy_and_waits_for_open(qt_test_scope, tmp_path, monkeypatch):
    from core.generation_experiments import load_experiment
    owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=True)
    original_request = owner.plan.to_dict()
    original = load_experiment(dialog.path)[0]
    captured = []
    owner.result_action_requested.connect(captured.append)
    qt_test_scope.show(owner)
    dialog.show()
    dialog.tree.topLevelItem(0).setSelected(True)
    dialog.refresh_actions()
    assert dialog.use.text() == "Create Draft from Candidate…"
    assert "complete request" in dialog.use.toolTip()
    dialog.use.click()
    assert dialog.isVisible() and len(captured) == 1
    candidate = original["candidates"][0]
    copied = captured[0]["plan"]
    assert copied.plan_id != candidate["plan"]["plan_id"]
    assert copied.request.seed == candidate["plan"]["request"]["seed"]
    assert copied.request.positive_prompt == candidate["plan"]["request"]["positive_prompt"]
    assert load_experiment(dialog.path)[0] == original
    assert owner.plan.to_dict() == original_request
    captured[0]["on_opened"](object())
    assert not dialog.isVisible()
    assert "separate Generate draft" in dialog.status.text()


def test_one_axis_values_explain_and_clear_invalid_choice_before_create(qt_test_scope, tmp_path):
    dialog = module.GenerationExperimentDialog(Owner(tmp_path))
    dialog.axis.setCurrentIndex(dialog.axis.findData("seed"))
    assert not dialog.build.isEnabled()
    assert "Enter between 1 and 32" in dialog.grid_summary.text()
    dialog.values.setPlainText("11\n11")
    assert not dialog.build.isEnabled()
    assert "distinct" in dialog.grid_summary.text()
    dialog.values.setPlainText("11\n12")
    assert dialog.build.isEnabled()
    assert "2 sequential candidates" in dialog.grid_summary.text()


def test_grid_preview_saved_coordinates_and_separate_review(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    owner = Owner(tmp_path)
    dialog = module.GenerationExperimentDialog(owner)
    dialog.axis.setCurrentIndex(dialog.axis.findData("seed"))
    dialog.values.setPlainText("11\n12")
    dialog.column_axis.setCurrentIndex(dialog.column_axis.findData("steps"))
    dialog.column_values.setPlainText("20\n30")
    assert "2 rows × 2 columns = 4" in dialog.grid_preview.toPlainText()
    assert "2 rows × 2 columns = 4" in dialog.grid_summary.text()
    assert "R2 C2" in dialog.grid_preview.toPlainText()
    dialog.create_group()
    assert dialog.path.is_file()
    assert len(dialog.experiment["candidates"]) == 4
    assert dialog.tree.topLevelItem(3).text(1).startswith("Row 2, column 2")
    assert dialog.prepared == {} and not dialog.start.isEnabled()
    path, digest, group_id = dialog.path, dialog.digest, dialog.experiment["id"]
    assert dialog.open_exact_group(path, digest, group_id)
    assert dialog.experiment["grid"]["columns"]["values"] == [20, 30]
    assert not dialog.ack.isChecked() and not dialog.start.isEnabled()


def test_grid_preview_blocks_oversize_before_group_creation(qt_test_scope, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    dialog = module.GenerationExperimentDialog(Owner(tmp_path))
    dialog.axis.setCurrentIndex(dialog.axis.findData("seed"))
    dialog.values.setPlainText("\n".join(str(n) for n in range(1, 7)))
    dialog.column_axis.setCurrentIndex(dialog.column_axis.findData("steps"))
    dialog.column_values.setPlainText("\n".join(str(n) for n in range(1, 7)))
    assert "at most 32" in dialog.grid_preview.toPlainText()
    assert "at most 32" in dialog.grid_summary.text()
    assert not dialog.build.isEnabled()
    dialog.column_values.setPlainText("20\n30")
    assert dialog.build.isEnabled()


def test_grid_setup_uses_available_height_without_losing_footer(qt_test_scope, tmp_path):
    dialog = module.GenerationExperimentDialog(Owner(tmp_path))
    dialog.axis.setCurrentIndex(dialog.axis.findData("cfg_scale"))
    dialog.values.setPlainText("4\n8")
    dialog.column_axis.setCurrentIndex(dialog.column_axis.findData("steps"))
    dialog.column_values.setPlainText("20\n30")
    dialog.resize(1500, 900)
    dialog.show()
    qt_test_scope.app.processEvents()
    try:
        assert dialog.height() <= 950
        assert dialog.setup_scroll.verticalScrollBar().maximum() == 0
        assert dialog.candidate_area.isHidden()
        dialog.setup_scroll.ensureWidgetVisible(dialog.grid_preview)
        qt_test_scope.app.processEvents()
        viewport = dialog.setup_scroll.viewport()
        preview_top = dialog.grid_preview.mapTo(viewport, dialog.grid_preview.rect().topLeft()).y()
        assert 0 <= preview_top < viewport.height()
        assert not dialog.start.isVisible() and not dialog.ack.isVisible()
        assert dialog.close_button.isVisible()
        assert dialog.close_button.mapTo(dialog, dialog.close_button.rect().bottomRight()).y() < dialog.height()
    finally:
        dialog.close()


def test_favorite_during_thumbnail_read_does_not_show_unsaved_choice(qt_test_scope, tmp_path, monkeypatch):
    owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=False)
    item = dialog.tree.topLevelItem(0)
    dialog._thumb_task = object()
    try:
        item.setCheckState(0, Qt.Checked)
        assert item.checkState(0) == Qt.Unchecked
        assert not dialog.experiment["candidates"][0]["favorite"]
    finally:
        dialog._thumb_task = None


def test_cancel_thumbnail_does_not_restart_until_a_new_selection(qt_test_scope, tmp_path, monkeypatch):
    owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=False)
    tasks = []
    class WaitingThumbnail(ImmediateTask):
        job_id = "thumbnail"
        def start(self): tasks.append(self)
    monkeypatch.setattr(module, "CoordinatedCallTask", WaitingThumbnail)
    dialog.experiment["candidates"][0]["state"] = "verified"
    dialog.tree.topLevelItem(0).setSelected(True)
    qt_test_scope.app.processEvents()
    assert len(tasks) == 1
    dialog.cancel_current()
    tasks[0].signals.cancelled.emit()
    qt_test_scope.app.processEvents()
    assert len(tasks) == 1 and dialog._thumb_task is None
    assert owner.cancelled == ["thumbnail"]
    dialog.tree.clearSelection()
    dialog.tree.topLevelItem(0).setSelected(True)
    qt_test_scope.app.processEvents()
    assert len(tasks) == 2
    dialog.cancel_current(); tasks[-1].signals.cancelled.emit()


def test_selected_winners_share_one_finishing_chooser_and_keep_goal(qt_test_scope, tmp_path, monkeypatch):
    from PIL import Image
    from qt_app import generation_finishing_dialog as finishing
    monkeypatch.setattr(finishing, "CoordinatedCallTask", ImmediateTask)
    owner, dialog = reviewed_dialog(tmp_path, monkeypatch, early=False)
    goal = {"schema_id": "collectigen.output-goal.v1", "final_width": 384,
            "final_height": 384, "detail_preference": "generative"}
    owner.plan = owner.plan.revise({"target_context": {"output_goal": goal}})
    dialog.experiment = build_experiment(owner.plan, axis="seed", values=(11, 12))
    paths = {}; receipts = {}
    for number, row in enumerate(dialog.experiment["candidates"]):
        job_id = "gen-" + str(number) * 32
        path = tmp_path / job_id / "result.png"; path.parent.mkdir()
        Image.new("RGB", (128, 128), "navy").save(path)
        row.update(state="verified", job_id=job_id)
        paths[job_id] = path
        receipts[job_id] = {"job_id": job_id, "prepared": {"plan": row["plan"]}}
    dialog.service = SimpleNamespace(recover=lambda job_id: receipts[job_id],
        verified_output_paths=lambda receipt: [paths[receipt["job_id"]]])
    dialog.refresh_tree()
    for index in range(2): dialog.tree.topLevelItem(index).setSelected(True)
    received = []; owner.result_action_requested.connect(received.append)
    dialog.finish_selected()
    assert len(dialog._finishing_dialogs) == 1
    child = dialog._finishing_dialogs[0]
    try:
        assert child.winner.count() == 2
        assert (child.final_width.value(), child.final_height.value()) == (384, 384)
        child.refine_winner()
        assert received[0]["action"] == "remix"
        assert received[0]["finish_context"]["output_goal"] == goal
        assert received[0]["finish_source_plan"].request.seed == 11
        assert set(received[0]["verified_source"]()) == set(paths.values())
    finally:
        child.close()
