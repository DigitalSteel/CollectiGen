"""Real cache/Anima services behind Qt with tiny files and no native execution."""
from pathlib import Path

import pytest

from core.background_jobs import BackgroundJobManager
from core.model_use_leases import cache_state
from qt_app.training_anima_dialog import AnimaTrainingDialog
from tests.test_training_anima_ui import settle
from tests.test_training_anima_cache import fixture


@pytest.fixture
def jobs():
    manager = BackgroundJobManager()
    yield manager
    manager.shutdown()


def ready_dialog(scope, jobs, tmp_path, monkeypatch, *, tiered=True):
    service, selection, settings = fixture(tmp_path, monkeypatch, tiered=tiered)
    (tmp_path / "runs").mkdir()
    # Retain the real service, replacing only runtime selection with its synthetic inventory.
    monkeypatch.setattr(service, "prepare_selection", lambda *args, **kwargs: selection)
    dialog = AnimaTrainingDialog(service.packages.verify(selection.package_path), service.registry,
        jobs, service=service, qualification_path=tmp_path / "qualification.json")
    scope.show(dialog, size=(1100, 950))
    for key, value in (("source_root", selection.source_path),
            ("environment_root", selection.environment_root), ("python_base_root", selection.python_base_root),
            ("output_root", tmp_path / "runs")):
        dialog.fields[key].setText(str(value))
    dialog.run_name.setText("synthetic-cache-run")
    dialog.preview_button.click(); settle(scope, lambda: dialog._task is None)
    assert dialog._preview is not None and dialog._preview.ready, dialog.status.text()
    assert dialog._cache_review is not None, dialog.status.text()
    return dialog, service, selection


@pytest.mark.parametrize("tiered", [True, False])
def test_review_prepare_close_reopen_discard_keeps_original_files(
        qt_test_scope, jobs, tmp_path, monkeypatch, tiered):
    from PySide6.QtWidgets import QMessageBox
    dialog, service, selection = ready_dialog(qt_test_scope, jobs, tmp_path, monkeypatch, tiered=tiered)
    originals = [row.source for row in dialog._cache_review.rows]
    assert not (tmp_path / "fast").exists()
    dialog.prepare_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog._prepared is not None, dialog.status.text()
    receipt = dialog._resource_receipt
    bound = dialog._selection
    assert receipt.exists() and not dialog.start_button.isEnabled()
    assert not dialog.fields["source_root"].isEnabled()
    assert all(path.exists() for path in originals)
    assert all(Path(path).exists() for _, path in bound.resource_bindings)
    if tiered:
        assert cache_state(service.registry.snapshot()[0])["leases"][bound.execution_id]["state"] == "active"
    dialog.reject()
    reopened = AnimaTrainingDialog(service.packages.verify(selection.package_path), service.registry,
        jobs, service=service, qualification_path=tmp_path / "qualification.json")
    # The explicit receipt choice can select another valid package than the one displayed.
    from copy import copy
    reopened.package = copy(reopened.package)
    reopened.package.destination = tmp_path / "other-package"
    qt_test_scope.show(reopened, size=(1100, 950))
    reopened.open_resource_preparation(receipt)
    settle(qt_test_scope, lambda: reopened._task is None)
    assert reopened._prepared is not None, reopened.status.text()
    assert reopened._outcome is None and not reopened.start_button.isEnabled()
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    reopened.discard_resources_button.click(); settle(qt_test_scope, lambda: reopened._task is None)
    assert reopened._resource_receipt is None, reopened.status.text()
    assert all(path.exists() for path in originals)
    assert all(Path(path).exists() for _, path in bound.resource_bindings)


@pytest.mark.parametrize("interrupted_stage", ["prepare_resources", "prepare"])
def test_partial_preparation_stays_visible_and_can_retry_without_launch(
        qt_test_scope, jobs, tmp_path, monkeypatch, interrupted_stage):
    dialog, service, _ = ready_dialog(qt_test_scope, jobs, tmp_path, monkeypatch)
    actual = getattr(service, interrupted_stage)
    def interrupted(*args, **kwargs):
        actual(*args, **kwargs)
        raise InterruptedError("Synthetic interruption after retained copy")
    monkeypatch.setattr(service, interrupted_stage, interrupted)
    dialog.prepare_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog._resource_receipt.exists() and dialog._prepared is None
    assert dialog.sections.tabText(dialog.sections.currentIndex()) == "Model Preparation"
    assert dialog.retry_resources_button.isVisible()
    assert dialog.retry_resources_button.isEnabled()
    assert not dialog.start_button.isEnabled()
    dialog.retry_resources_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog._resource_preparation.status == "ready", dialog.status.text()
    if interrupted_stage == "prepare_resources":
        assert dialog.prepare_button.isEnabled() and dialog._prepared is None
        dialog.prepare_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog._prepared is not None and dialog._outcome is None, dialog.status.text()


def test_busy_gpu_can_retry_same_preparation_without_recopy(qt_test_scope, jobs, tmp_path, monkeypatch):
    from core.training_process import TrainingProcessResult
    dialog, service, _ = ready_dialog(qt_test_scope, jobs, tmp_path, monkeypatch)
    dialog.prepare_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    prepared = dialog._prepared; calls = []
    def busy(plan, *args, **kwargs):
        calls.append(plan.fingerprint)
        return TrainingProcessResult("held", plan.destination, "Synthetic GPU busy")
    monkeypatch.setattr(service.process, "execute", busy)
    dialog.acknowledge.setChecked(True)
    for _ in range(2):
        dialog.start_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
        assert dialog.start_button.isEnabled() and dialog._prepared is prepared, dialog.status.text()
    assert calls == [prepared.plan.fingerprint] * 2


def test_absent_journal_does_not_clear_uncertain_owner(qt_test_scope, jobs, tmp_path, monkeypatch):
    dialog, service, _ = ready_dialog(qt_test_scope, jobs, tmp_path, monkeypatch)
    dialog.prepare_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    prepared = dialog._prepared
    def uncertain(plan, *args, invocation_observer=None, **kwargs):
        invocation_observer()
        raise RuntimeError("Synthetic lost process observation")
    monkeypatch.setattr(service.process, "execute", uncertain)
    dialog.acknowledge.setChecked(True); dialog.start_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    dialog.recover_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog._prepared is prepared and dialog._run_attempted
    assert not dialog.start_button.isEnabled() and dialog.recover_button.isEnabled()
    assert "uncertain" in dialog.status.text().lower()


def test_shell_model_boundaries_reach_default_anima_service(qt_test_scope, jobs, tmp_path):
    from types import SimpleNamespace
    from PySide6.QtWidgets import QWidget
    from core.model_resource_registry import ModelResourceRegistry
    from qt_app.training_anima_dialog import anima_service_for_owner
    shell = QWidget()
    shell.settings = SimpleNamespace(ingest_directory=str(tmp_path / "private-library"),
        ai_models_directory=str(tmp_path / "managed-models"))
    child = QWidget(shell)
    service = anima_service_for_owner(ModelResourceRegistry(tmp_path / "registry.json"), child)
    assert str(tmp_path / "private-library") in service._execution_cache.protected_roots
    assert service._execution_cache.managed_roots
    assert not (tmp_path / "private-library").exists()
