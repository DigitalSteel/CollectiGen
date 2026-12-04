"""Synthetic Anima review flow; never starts a native trainer or reads user media."""
from __future__ import annotations

from pathlib import Path
from threading import Event, get_ident
from types import SimpleNamespace
import time

import pytest

from core.background_jobs import BackgroundJobManager
from core.training_anima import AnimaSelection,AnimaPreview,AnimaPrepared,AnimaSettings,AnimaVerifiedResult,OUTPUT_NAME
from core.training_process import TrainingProcessPlan,TrainingProcessResult
from qt_app.training_anima_dialog import AnimaTrainingDialog


def settle(scope, predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        scope.settle(2)
        if predicate(): return
        time.sleep(.005)
    assert predicate(), "Anima dialog did not settle"


@pytest.fixture
def jobs():
    value = BackgroundJobManager()
    yield value
    value.shutdown()


def package(tmp_path, *, training=8, epochs=12, accumulation=4, repeats=2):
    folder = tmp_path / "package"; folder.mkdir()
    return SimpleNamespace(valid=True, destination=folder,package_fingerprint='a'*64,
        manifest={"candidate_plan": {"goal": {"text": "Synthetic Anima shapes"}},
            "counts": {"training": training},
            "training_configuration": {"target": {"model_family": "Anima", "model_version": "Base v1.0"},
                "image_preparation": {"target_resolution": 256},
                "weighting": {"repeats": repeats, "epochs": epochs},
                "optimization_request": {"batch_size": 1, "gradient_accumulation": accumulation,
                    "learning_rate": 0.00002, "seed": 77}}})


def setup(tmp_path):
    return {"source_root": str(tmp_path / "source"), "environment_root": str(tmp_path / "env"),
        "python_base_root": str(tmp_path / "python"),
        "python": str(tmp_path / "env/Scripts/python.exe"), "tokenizers_root": str(tmp_path / "tokens"),
        "output_root": str(tmp_path / "runs"), "run_name": "anima-reviewed-01", "checkpoint_interval": 0}


class Service:
    def __init__(self, *, ready=True):
        self.ready = ready
        self.calls = []
        self.entered, self.release = Event(), Event()
        self.wait = False

    def prepare_selection(self, package_path, request, receipt_root, *, should_cancel):
        self.calls.append(("selection", package_path, request.copy(), get_ident()))
        self.entered.set()
        while self.wait and not self.release.is_set():
            if should_cancel(): raise InterruptedError("cancelled")
            time.sleep(.005)
        return synthetic_selection(package_path,request)

    def preview(self, selection, settings, *, qualification_path, should_cancel):
        self.calls.append(("preview", settings, qualification_path, get_ident()))
        return AnimaPreview(selection,settings,self.ready,'normal',
            () if self.ready else ('anima_runtime_not_qualified',),'a'*64,'a'*64)

    def prepare(self, preview, root, name, *, qualification_path, should_cancel):
        self.calls.append(("prepare", root, name, get_ident()))
        return synthetic_prepared(preview,root,name)

    def execute(self, prepared, fingerprint, jobs, *, qualification_path, should_cancel):
        self.calls.append(("execute", fingerprint, get_ident()))
        if self.wait:
            self.entered.set()
            while not should_cancel(): time.sleep(.005)
            return TrainingProcessResult('cancelled',prepared.plan.destination,'Stopped and retained.',0,True,'d'*64)
        return TrainingProcessResult('exited_unverified',prepared.plan.destination,'Process stopped.',0,True,'d'*64)

    def recover(self, prepared, tip):
        self.calls.append(("recover", tip, get_ident()))
        return TrainingProcessResult('interrupted',prepared.plan.destination,'Tree stopped; output retained.',0,True,'e'*64)

    def verify_result(self, prepared, outcome, *, should_cancel):
        self.calls.append(("verify", outcome.status, get_ident()))
        return AnimaVerifiedResult(prepared,outcome,'sha256:'+'f'*64,
            prepared.plan.destination/'work'/'output'/OUTPUT_NAME,outcome.journal_tip,'e'*64,42)

    def register(self, verified, expected, *, qualification_path, should_cancel):
        self.calls.append(("register", expected, get_ident()))
        return "sha256:" + "f" * 64


def synthetic_selection(package_path,values):
    return AnimaSelection(Path(package_path),Path(values['source_root']),Path(values['environment_root']),
        Path(values['python_base_root']),Path(values['environment_root'])/'synthetic-inventory.json',
        Path(values['python_base_root'])/'synthetic-inventory.json')


def synthetic_prepared(preview,root,name,*,preparation_root=None):
    plan=TrainingProcessPlan('c'*32,str(root),(1,2),name,('D:/Synthetic/python.exe',),(),'b'*64)
    preparation_root=Path(preparation_root) if preparation_root is not None else Path(root)/('.'+name+'.anima-preparation')
    return AnimaPrepared(preview,plan,preparation_root/'anima-contract.json',preparation_root)


def display(scope, tmp_path, jobs, service, *, saved=True):
    registry = SimpleNamespace(snapshot=lambda: ({}, "1" * 64))
    dialog = AnimaTrainingDialog(package(tmp_path), registry, jobs,
        saved_setup=(lambda **_kwargs: setup(tmp_path)) if saved else None,
        service=service, qualification_path=tmp_path / "anima-qualification.json")
    scope.show(dialog, size=(940, 760))
    return dialog


def test_named_anima_tasks_keep_setup_and_settings_separate(qt_test_scope, jobs, tmp_path):
    dialog = display(qt_test_scope, tmp_path, jobs, Service())
    assert dialog.sections.tabText(dialog.sections.currentIndex()) == "Local Setup"
    assert dialog.saved_button.isVisible() and not dialog.rank.isVisible()
    assert dialog.run_name.isVisible() and not dialog.fields["source_root"].isVisible()
    assert not dialog.preview_button.isEnabled()
    assert "Use Saved Training Setup" in dialog.preview_button.toolTip()
    dialog.manual_locations_button.click()
    assert dialog.fields["source_root"].isVisible() and dialog.run_name.isVisible()
    values = setup(tmp_path)
    for key in dialog.fields: dialog.fields[key].setText(values[key])
    dialog.run_name.setText(values["run_name"])
    assert dialog.preview_button.isEnabled()
    dialog.manual_locations_button.click()
    assert not dialog.fields["source_root"].isVisible()
    dialog.sections.setCurrentIndex(1)
    qt_test_scope.settle(2)
    assert dialog.rank.isVisible() and not dialog.saved_button.isVisible()
    assert not dialog.steps.isVisible()
    assert dialog.fixed_settings_button.isVisible()
    dialog.fixed_settings_button.click()
    assert dialog.steps.isVisible() and dialog.rank.isVisible()
    dialog.fixed_settings_button.click()
    assert not dialog.steps.isVisible() and dialog.rank.isVisible()
    assert not dialog.sections.isTabVisible(2)  # No cache authority in this service.


def test_package_settings_initialize_steps_and_missing_qualification_is_visible(qt_test_scope, jobs, tmp_path):
    service = Service(ready=False)
    dialog = display(qt_test_scope, tmp_path, jobs, service)
    assert dialog.steps.value() == 48  # 8 images × 2 repeats × 12 epochs / 4 accumulation
    assert dialog.seed.value() == 77
    assert not dialog.start_button.isEnabled()
    dialog.saved_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and bool(dialog.run_name.text()))
    dialog.preview_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and dialog._preview is not None)
    assert "qualification is missing" in dialog.review.text()
    assert not dialog.prepare_button.isEnabled() and not dialog.start_button.isEnabled()
    assert service.calls[0][0] == "selection" and service.calls[0][-1] != get_ident()


def test_saved_anima_trainer_keeps_pending_run_choices(qt_test_scope, jobs, tmp_path):
    import os
    output = os.environ.get("COLLECTIGEN_ANIMA_PRESERVE_CAPTURE_DIR")
    reports = []
    if output:
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        import qt_visual_test as visual
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, os.environ.get("COLLECTIGEN_ANIMA_PRESERVE_THEME", "dark"), False)
        visual.OUTPUT = claim_output_directory(Path(output))
        def capture(name):
            reports.append(visual.capture(qt_test_scope.app, dialog, name, 940, 760))
    else:
        def capture(_name):
            return
    service = Service()
    dialog = display(qt_test_scope, tmp_path, jobs, service)
    pending_output = str(tmp_path / "my-output")
    dialog.fields["output_root"].setText(pending_output)
    dialog.run_name.setText("my-anima-run")
    dialog.trainer_setup_saved()
    assert dialog.setup_guidance.isVisible()
    assert "Use Saved Training Setup" in dialog.setup_guidance.text()
    assert "No trainer is loaded" in dialog.review.text()
    assert dialog.fields["output_root"].text() == pending_output
    assert dialog.run_name.text() == "my-anima-run"
    capture("01_setup_saved_return")
    dialog.trainer_setup_cancelled()
    assert "not saved" in dialog.setup_guidance.text()
    assert "Readiness was not checked" in dialog.review.text()
    assert dialog.run_name.text() == "my-anima-run"
    capture("02_setup_cancelled_return")
    dialog.trainer_setup_saved()
    dialog.saved_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog.fields["output_root"].text() == pending_output
    assert dialog.run_name.text() == "my-anima-run"
    assert dialog.fields["source_root"].text() == setup(tmp_path)["source_root"]
    assert "were kept" in dialog.status.text()
    assert not dialog.setup_guidance.isVisible()
    assert not service.calls
    capture("03_saved_anima_pending_run")
    if output:
        assert all(not report["issues"] for report in reports), [
            (report["name"], report["issues"]) for report in reports if report["issues"]]


def test_exact_catalog_base_version_and_unknown_memory_guidance(qt_test_scope, jobs, tmp_path):
    selected = package(tmp_path)
    selected.manifest["training_configuration"]["target"]["model_version"] = "Base-v1.0"
    dialog = AnimaTrainingDialog(selected, SimpleNamespace(), jobs, service=Service())
    qt_test_scope.show(dialog, size=(940, 760))
    assert dialog._package_issue == ""
    assert dialog.steps.value() == 48
    assert "Unknown" in dialog.memory_note.text()
    assert "do not guarantee" in dialog.memory_note.text()


def test_full_uint32_seed_survives_package_review_and_retained_reopen(qt_test_scope, jobs, tmp_path):
    selected = package(tmp_path)
    selected.manifest["training_configuration"]["optimization_request"]["seed"] = 4_294_967_295
    service = Service()
    dialog = AnimaTrainingDialog(selected, SimpleNamespace(), jobs, service=service)
    qt_test_scope.show(dialog, size=(940, 760))
    assert dialog._package_issue == "" and dialog.seed.value() == 4_294_967_295
    assert dialog._settings().seed == 4_294_967_295
    values = setup(tmp_path)
    selection = AnimaSelection(package_path=selected.destination, source_path=Path(values['source_root']), environment_root=Path(values['environment_root']), python_base_root=Path(values['python_base_root']), environment_inventory=Path(Path(values['environment_root'])) / 'synthetic-inventory.json', python_base_inventory=Path(Path(values['python_base_root'])) / 'synthetic-inventory.json')
    preview = AnimaPreview(selection=selection, settings=AnimaSettings(max_steps=48, resolution=256, rank=4, seed=4294967295, learning_rate=2e-05, timeout_seconds=28800, batch_size=1, gradient_accumulation=4, repeats=2), ready=True, mode='normal', issues=(), fingerprint='aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', package_fingerprint='aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa')
    prepared = synthetic_prepared(preview=preview, root=values['output_root'], name=values['run_name'], preparation_root=tmp_path)
    service.open_review = lambda path: (prepared, None, tmp_path / "qualification.json")
    dialog.open_retained_review(tmp_path / "anima-review.json")
    settle(qt_test_scope, lambda: dialog._task is None and dialog._prepared is not None)
    assert dialog.seed.value() == 4_294_967_295 and dialog._settings().seed == 4_294_967_295


def test_seed_beyond_uint32_is_rejected_before_readiness(qt_test_scope, jobs, tmp_path):
    selected = package(tmp_path)
    selected.manifest["training_configuration"]["optimization_request"]["seed"] = 4_294_967_296
    dialog = AnimaTrainingDialog(selected, SimpleNamespace(), jobs, service=Service())
    qt_test_scope.show(dialog, size=(940, 760))
    assert dialog._package_issue
    assert not dialog.preview_button.isEnabled()


def test_package_explains_per_epoch_accumulation_rounding(qt_test_scope, jobs, tmp_path):
    dialog = AnimaTrainingDialog(package(tmp_path, training=2, repeats=1,
        epochs=10, accumulation=4), SimpleNamespace(), jobs, service=Service())
    qt_test_scope.show(dialog, size=(940, 760))
    assert dialog.steps.value() == 10
    assert "2 batches per epoch" in dialog.package_note.text()
    assert "1 optimizer step per epoch × 10 epochs = 10 requested steps" in dialog.package_note.text()
    assert "10" in dialog.package_note.text() and "5 requested steps" not in dialog.package_note.text()


def test_explicit_review_start_verify_and_register_are_separate(qt_test_scope, jobs, tmp_path):
    service = Service()
    dialog = display(qt_test_scope, tmp_path, jobs, service)
    dialog.saved_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and bool(dialog.run_name.text()))
    dialog.preview_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and dialog._preview is not None)
    assert dialog.prepare_button.isEnabled() and not dialog.start_button.isEnabled()
    dialog.prepare_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and dialog._prepared is not None)
    assert not dialog.start_button.isEnabled()
    dialog.acknowledge.setChecked(True)
    assert dialog.start_button.isEnabled()
    dialog.start_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and dialog._outcome is not None)
    assert dialog.verify_button.isEnabled() and not dialog.register_button.isEnabled()
    dialog.verify_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and dialog._verified is not None)
    registered = []
    dialog.resourceRegistered.connect(registered.append)
    dialog.register_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and bool(registered))
    assert registered == ["sha256:" + "f" * 64]
    assert not dialog.register_button.isEnabled()
    assert [row[0] for row in service.calls if row[0] in {"execute", "verify", "register"}] == [
        "execute", "verify", "register"]


@pytest.mark.parametrize("recovery", ["no_launch", "stopped", "active"])
def test_failed_start_requires_exact_retained_recheck_before_any_new_run(
        qt_test_scope, jobs, tmp_path, recovery):
    class FailedStart(Service):
        def execute(self, prepared, fingerprint, jobs, *, qualification_path, should_cancel):
            self.calls.append(("failed_execute", fingerprint, get_ident()))
            raise RuntimeError("Synthetic launch outcome unavailable")

    service = FailedStart()
    dialog = display(qt_test_scope, tmp_path, jobs, service)
    retained = []
    dialog.reviewRetained.connect(retained.append)
    dialog.saved_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and bool(dialog.run_name.text()))
    dialog.preview_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and dialog._preview is not None)
    dialog.prepare_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and dialog._prepared is not None)
    prepared = dialog._prepared
    assert retained[-1] == {"prepared": prepared, "outcome": None, "registered": False}
    dialog.acknowledge.setChecked(True)
    dialog.start_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and dialog._run_attempted)
    assert dialog._outcome is None and not dialog.start_button.isEnabled()
    assert not dialog.start_button.isVisible()
    assert dialog.recover_button.isEnabled() and "Start remains held" in dialog.status.text()
    assert "Check Recovery" in dialog.review.text()
    dialog._start_run()
    assert len([call for call in service.calls if call[0] == "failed_execute"]) == 1

    opened = []
    def open_review(path):
        opened.append((path, get_ident()))
        assert path == prepared.preparation_root / "anima-review.json"
        if recovery == "no_launch":
            return prepared, None, tmp_path / "qualification.json"
        return prepared, TrainingProcessResult(status='recovery_required', destination=prepared.plan.destination, message='Retained process metadata', tree_stopped=False, journal_tip='d' * 64), tmp_path / "qualification.json"
    service.open_review = open_review
    if recovery == "active":
        def still_active(_prepared, _tip):
            raise RuntimeError("The exact process tree is still active")
        service.recover = still_active
    dialog.recover_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and bool(opened))
    assert opened[0][1] != get_ident()
    assert not dialog.start_button.isEnabled()
    if recovery == "no_launch":
        assert dialog._prepared is None and not dialog._run_attempted
        assert dialog.preview_button.isEnabled() and dialog.run_name.isEnabled()
        assert not dialog.recover_button.isEnabled()
        assert "No run launched" in dialog.status.text()
        assert retained[-1] == {"prepared": prepared, "outcome": None, "registered": False}
    elif recovery == "stopped":
        assert dialog._outcome.status == "interrupted"
        assert retained[-1]["outcome"] is dialog._outcome
        assert dialog.recover_button.isEnabled() and not dialog.verify_button.isEnabled()
    else:
        assert dialog._outcome is None and dialog.recover_button.isEnabled()
        assert "still active" in dialog.status.text()
        assert "still active" in dialog.review.text()


def test_close_during_run_retains_terminal_outcome_for_history(qt_test_scope, jobs, tmp_path):
    service = Service()
    dialog = display(qt_test_scope, tmp_path, jobs, service)
    retained = []
    dialog.reviewRetained.connect(retained.append)
    dialog.saved_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and bool(dialog.run_name.text()))
    dialog.preview_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and dialog._preview is not None)
    dialog.prepare_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and dialog._prepared is not None)
    service.wait = True
    service.entered.clear()
    dialog.acknowledge.setChecked(True)
    dialog.start_button.click()
    settle(qt_test_scope, lambda: service.entered.is_set())
    dialog.reject()
    assert dialog._closing and dialog.isVisible()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert not dialog.isVisible()
    assert retained[-1]["outcome"].status == "cancelled"
    assert retained[-1]["prepared"] is not None and retained[-1]["registered"] is False


def test_close_waits_for_background_read_and_stop_preserves_recovery(qt_test_scope, jobs, tmp_path):
    service = Service(); service.wait = True
    dialog = display(qt_test_scope, tmp_path, jobs, service, saved=False)
    values = setup(tmp_path)
    for key in dialog.fields: dialog.fields[key].setText(values[key])
    dialog.run_name.setText(values["run_name"])
    dialog.preview_button.click()
    settle(qt_test_scope, lambda: service.entered.is_set())
    dialog.reject()
    assert dialog._closing and dialog.isVisible()
    service.release.set()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert not dialog.isVisible()


def test_foreground_preparation_progress_can_cancel_without_closing_review(qt_test_scope, jobs, tmp_path):
    service = Service(); service.wait = True
    dialog = display(qt_test_scope, tmp_path, jobs, service, saved=False)
    values = setup(tmp_path)
    for key in dialog.fields: dialog.fields[key].setText(values[key])
    dialog.run_name.setText(values["run_name"])
    dialog.preview_button.click()
    settle(qt_test_scope, lambda: service.entered.is_set())
    binding = dialog._window_job_progress
    binding.refresh()
    assert binding.task is dialog._task and binding.phase.isVisible()
    assert "Anima readiness" in binding.phase.text()
    assert binding.stop.isVisible() and not dialog.stop_button.isVisible()
    binding.stop.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog.isVisible() and not dialog._closing
    assert dialog.preview_button.isEnabled() and binding.task is None


def test_unsupported_package_step_scope_is_held_without_clamping(qt_test_scope, jobs, tmp_path):
    original = package(tmp_path, training=1000, epochs=100)
    dialog = AnimaTrainingDialog(original, SimpleNamespace(), jobs, service=Service())
    qt_test_scope.show(dialog, size=(940, 760))
    assert "more than 2,000" in dialog.package_note.text()
    assert not dialog.preview_button.isEnabled()


def test_open_retained_review_restores_recovery_without_launch(qt_test_scope, jobs, tmp_path):
    service = Service()
    dialog = display(qt_test_scope, tmp_path, jobs, service, saved=False)
    selected_package = dialog.package.destination
    values = setup(tmp_path)
    selection = AnimaSelection(package_path=selected_package, source_path=Path(values['source_root']), environment_root=Path(values['environment_root']), python_base_root=Path(values['python_base_root']), environment_inventory=Path(Path(values['environment_root'])) / 'synthetic-inventory.json', python_base_inventory=Path(Path(values['python_base_root'])) / 'synthetic-inventory.json')
    preview = AnimaPreview(selection=selection, settings=AnimaSettings(max_steps=48, resolution=256, rank=4, seed=77, learning_rate=2e-05, timeout_seconds=28800, batch_size=1, gradient_accumulation=4, repeats=2), ready=True, mode='normal', issues=(), fingerprint='aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', package_fingerprint='aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa')
    prepared = synthetic_prepared(preview=preview, root=values['output_root'], name=values['run_name'], preparation_root=tmp_path)
    outcome = TrainingProcessResult(status='recovery_required', destination=prepared.plan.destination, message='Synthetic interrupted run', tree_stopped=False, journal_tip='d' * 64)
    service.open_review = lambda path: (prepared, outcome, tmp_path / "qualification.json")
    dialog.open_retained_review(tmp_path / "anima-review.json")
    settle(qt_test_scope, lambda: dialog._task is None and dialog._outcome is not None)
    assert dialog.recover_button.isEnabled() and not dialog.start_button.isEnabled()
    assert not any(row[0] == "execute" for row in service.calls)
    dialog.recover_button.click()
    settle(qt_test_scope, lambda: dialog._task is None and dialog._outcome.status == "interrupted")
    assert [row[0] for row in service.calls if row[0] in {"recover", "execute"}] == ["recover"]


@pytest.mark.parametrize("valid", [True, False])
def test_standalone_retained_review_verifies_original_package_before_use(
        qt_test_scope, jobs, tmp_path, valid):
    service = Service()
    frozen = package(tmp_path)
    frozen.package_fingerprint = "a" * 64
    selected = AnimaSelection(package_path=frozen.destination, source_path=tmp_path / 'trainer', environment_root=tmp_path / 'venv', python_base_root=tmp_path / 'python', environment_inventory=Path(tmp_path / 'venv') / 'synthetic-inventory.json', python_base_inventory=Path(tmp_path / 'python') / 'synthetic-inventory.json')
    preview = AnimaPreview(selection=selected, package_fingerprint='a' * 64, settings=AnimaSettings(max_steps=48, resolution=256, rank=4, seed=77, learning_rate=2e-05, timeout_seconds=28800, batch_size=1, gradient_accumulation=4, repeats=2), ready=True, mode='normal', issues=(), fingerprint='aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa')
    prepared = synthetic_prepared(preview=preview, root=str(tmp_path / 'runs'), name='reopened', preparation_root=tmp_path)
    service.open_review = lambda path: (prepared, TrainingProcessResult(status='recovery_required', destination=prepared.plan.destination, message='Retained', tree_stopped=False, journal_tip='c' * 64),
        tmp_path / "qualification.json")
    verified = []
    service.packages = SimpleNamespace(verify=lambda path, **_kwargs: (
        verified.append((path, get_ident())) or frozen) if valid else
        (verified.append((path, get_ident())) or SimpleNamespace(valid=False)))
    dialog = AnimaTrainingDialog.from_retained_review(tmp_path / "anima-review.json",
        SimpleNamespace(), jobs, service=service)
    qt_test_scope.show(dialog, size=(940, 760))
    settle(qt_test_scope, lambda: dialog._task is None)
    assert verified and verified[0][0] == frozen.destination and verified[0][1] != get_ident()
    assert (dialog._prepared is prepared) is valid
    assert not any(row[0] == "execute" for row in service.calls)
    if not valid:
        assert "unavailable or changed" in dialog.status.text()
