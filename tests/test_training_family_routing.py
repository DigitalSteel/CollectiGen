"""Synthetic package-family routing; no trainer or model resource reads."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QFileDialog, QWidget

from core.background_jobs import BackgroundJobManager
from core.training_package import TrainingPackageResult
from qt_app.dataset_page import DatasetPage
from qt_app.training_workflow_controller import TrainingWorkflowController


@pytest.fixture
def jobs():
    manager = BackgroundJobManager()
    yield manager
    manager.shutdown()


def _package(tmp_path: Path, *, valid=True, family="Anima"):
    verification = SimpleNamespace(valid=valid, artifact_count=2,
        destination=tmp_path / "package",
        manifest={"training_configuration": {"target": {"model_family": family}}})
    result = TrainingPackageResult(status="verified" if valid else "failed",
        destination=verification.destination, verification=verification)
    return result, verification


@pytest.mark.parametrize("valid,action", [(True, "trainer_preview"),
    (False, "trainer_preview"), (None, "trainer_preview"), (True, "close")])
def test_dataset_routes_only_reviewed_valid_anima_package(
        qt_test_scope, monkeypatch, tmp_path, valid, action):
    from qt_app import dataset_page, training_workflow_controller

    result, verified = _package(tmp_path, valid=valid)
    if valid is None:
        result = TrainingPackageResult(status="failed", destination=result.destination)
    events = []
    class ResultDialog:
        def __init__(self, selected, parent, *, candidate_plan_available):
            assert selected is result
            assert candidate_plan_available is False
            self.action = action
        def exec(self): events.append("review")
    monkeypatch.setattr(dataset_page, "TrainingPackageResultDialog", ResultDialog)
    monkeypatch.setattr(dataset_page, "ModelResourceRegistry",
        lambda _path: SimpleNamespace(synthetic=True))
    class ForbiddenPreview:
        def __init__(self, *_args, **_kwargs):
            pytest.fail("Anima and held packages must not enter SDXL adapter preview")
    from qt_app import training_adapter_preview_dialog
    monkeypatch.setattr(training_adapter_preview_dialog,
        "TrainingAdapterPreviewDialog", ForbiddenPreview)
    workflow = SimpleNamespace(prepare=lambda *args: events.append(("prepare", args)))
    monkeypatch.setattr(training_workflow_controller, "shared_training_workflow",
        lambda state, parent: (events.append("controller") or workflow))
    window = QWidget(); qt_test_scope.show(window)
    page = SimpleNamespace(_finish_training_package_task=lambda: events.append("finish"),
        _shutdown_requested=False,
        header=SimpleNamespace(set_status=lambda value: events.append(("status", value))),
        state=SimpleNamespace(), window=lambda: window,
        _notify_background_work_finished=lambda: events.append("notify"))
    DatasetPage._training_package_result_complete(page, result)
    assert events[0] == "finish" and "review" in events and events[-1] == "notify"
    preparations = [event for event in events if isinstance(event, tuple) and event[0] == "prepare"]
    if valid and action == "trainer_preview":
        assert len(preparations) == 1
        assert preparations[0][1][0] is verified
        assert preparations[0][1][1].synthetic and preparations[0][1][2] is None
    else:
        assert preparations == [] and "controller" not in events


class _AnimaDialog(QDialog):
    resourceRegistered = Signal(str)
    trainerSetupRequested = Signal()
    created = []

    def __init__(self, package, registry, jobs, *, saved_setup=None, parent=None):
        super().__init__(parent)
        self.created.append((package, registry, jobs, saved_setup, parent))

    @classmethod
    def from_retained_review(cls, path, registry, jobs, *, parent=None):
        dialog = cls(None, registry, jobs, parent=parent)
        dialog.retained_path = path
        return dialog


def _controller(qt_test_scope, monkeypatch, jobs):
    from qt_app import training_anima_dialog
    monkeypatch.setattr(training_anima_dialog, "AnimaTrainingDialog", _AnimaDialog)
    _AnimaDialog.created.clear()
    parent = QWidget(); qt_test_scope.show(parent)
    saved = object()
    controller = TrainingWorkflowController(jobs, parent, saved_setup=saved,
        run_service=object(), workflow_factory=lambda: pytest.fail("SDXL workflow used"))
    return controller, parent, saved


def test_controller_prepares_anima_with_saved_setup_and_refuses_resume(
        qt_test_scope, monkeypatch, jobs, tmp_path):
    controller, parent, saved = _controller(qt_test_scope, monkeypatch, jobs)
    _result, package = _package(tmp_path)
    registry = object()
    dialog = controller.prepare(package, registry, recipe=None)
    assert isinstance(dialog, _AnimaDialog) and dialog in controller.open_reviews()
    assert _AnimaDialog.created == [(package, registry, jobs, saved, parent)]
    with pytest.raises(ValueError, match="continuation is not qualified"):
        controller.prepare(package, registry, None, previous=object(), contract={})
    assert len(_AnimaDialog.created) == 1
    dialog.reject()


def test_controller_opens_standalone_retained_anima_review(
        qt_test_scope, monkeypatch, jobs, tmp_path):
    from core import model_resource_registry
    controller, parent, _saved = _controller(qt_test_scope, monkeypatch, jobs)
    review_path = tmp_path / "anima-review.json"
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
        lambda *_args: (str(review_path), ""))
    monkeypatch.setattr(model_resource_registry, "ModelResourceRegistry",
        lambda _path: SimpleNamespace(synthetic=True))
    dialog = controller.open_anima_run()
    assert dialog.retained_path == str(review_path)
    assert dialog in controller.open_reviews()
    assert _AnimaDialog.created[-1][0] is None
    assert _AnimaDialog.created[-1][1].synthetic
    dialog.reject()


def test_training_run_import_opens_real_anima_review_tasks(
        qt_test_scope, monkeypatch, jobs, tmp_path):
    """Visible Training entry; only synthetic retained receipts, never a native run."""
    from qt_app.training_page import TrainingPage
    from qt_app import training_anima_dialog
    from tests.test_training_page import Catalog, settle
    from tests.test_training_anima_ui import package
    from core import model_resource_registry

    reviewed = package(tmp_path)
    reviewed.package_fingerprint = "a" * 64
    settings, _ = training_anima_dialog._package_defaults(reviewed)
    receipt = tmp_path / "anima-resources.json"
    selected = SimpleNamespace(package_path=reviewed.destination,
        source_path=tmp_path / "source", environment_root=tmp_path / "env",
        python_base_root=tmp_path / "python", execution_receipt=str(receipt))
    preview = SimpleNamespace(selection=selected, settings=settings,
        package_fingerprint=reviewed.package_fingerprint, ready=True)
    prepared = SimpleNamespace(preview=preview,
        plan=SimpleNamespace(root=str(tmp_path / "runs"), name="reviewed-run",
            fingerprint="b" * 64))
    resources = SimpleNamespace(status="ready", phase="bound", message="Exact resources retained.")
    class RetainedService:
        packages = SimpleNamespace(verify=lambda *args, **kwargs: reviewed)
        def cache_review(self, *_args, **_kwargs):
            raise AssertionError("Retained review must not start a new cache review")
        def open_review(self, _path): return prepared, None, tmp_path / "qualification.json"
        def open_resources(self, _path, **_kwargs): return resources
    monkeypatch.setattr(training_anima_dialog, "anima_service_for_owner",
        lambda *_args: RetainedService())
    monkeypatch.setattr(model_resource_registry, "ModelResourceRegistry",
        lambda _path: SimpleNamespace(snapshot=lambda: ({}, "1" * 64)))
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
        lambda *_args: (str(tmp_path / "anima-review.json"), ""))

    owner = QWidget(); qt_test_scope.show(owner)
    controller = TrainingWorkflowController(jobs, owner, run_service=object())
    page = TrainingPage(jobs, Catalog(), controller, parent=owner)
    qt_test_scope.show(page, size=(1100, 900))
    settle(qt_test_scope, lambda: page._loaded and page._task is None)
    tabs = page.stages.tabBar()
    QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(1).center())
    assert page.anima_history_button.isVisible()
    page.anima_history_button.click()
    settle(qt_test_scope, lambda: bool(controller.open_reviews()) and
        controller.open_reviews()[0]._task is None)
    dialog = controller.open_reviews()[0]
    assert isinstance(dialog, training_anima_dialog.AnimaTrainingDialog)
    assert dialog.package.destination == reviewed.destination
    assert dialog.run_name.text() == "reviewed-run"
    assert dialog.sections.tabText(dialog.sections.currentIndex()) == "Local Setup"
    QTest.mouseClick(dialog.sections, Qt.LeftButton,
        pos=dialog.sections.tabRect(1).center())
    assert dialog.rank.isVisible() and dialog.rank.value() == settings.rank
    dialog.fixed_settings_button.click()
    assert dialog.steps.isVisible() and dialog.steps.value() == settings.max_steps
    QTest.mouseClick(dialog.sections, Qt.LeftButton,
        pos=dialog.sections.tabRect(2).center())
    assert dialog.storage_details.isVisible()
    assert "Exact resources retained" in dialog.storage_details.toPlainText()
    assert dialog._prepared is prepared and dialog._outcome is None
    assert not dialog.start_button.isEnabled()
    dialog.reject()
