from __future__ import annotations

import json
import time
from threading import Event
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry, ResourceRecoveryRequired


def _model(path):
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    path.write_bytes(len(header).to_bytes(8, "little") + header + b"1234")
    return path


def _wait(app, predicate):
    deadline = time.monotonic() + 5
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.005)
    app.processEvents()
    assert predicate()


@pytest.fixture
def ui(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.model_resource_dialog import ModelResourceDialog
    app = QApplication.instance() or QApplication([])
    jobs = BackgroundJobManager()
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    dialogs = []
    def create():
        dialog = ModelResourceDialog(registry, jobs, "SDXL")
        dialogs.append(dialog)
        dialog.show()
        app.processEvents()
        _wait(app, lambda: dialog._task is None)
        return dialog
    yield SimpleNamespace(app=app, jobs=jobs, registry=registry, create=create)
    for dialog in dialogs:
        dialog.reject()
    jobs.shutdown()
    app.processEvents()


def test_family_selector_uses_canonical_choices_and_preserves_explicit_custom_value(ui):
    dialog = ui.create()
    family = dialog.family
    assert not family.isEditable()
    assert family.findData("Anima") >= 0 and family.findData("SDXL") >= 0
    changes = []
    family.textChanged.connect(changes.append)
    family.setText("Anima")
    assert changes == ["Anima"]
    family.setText("My explicit architecture")
    assert family.text() == "My explicit architecture"
    assert family.currentText().endswith("(custom)")
    family.clear()
    assert family.text() == "" and family.findData("SDXL") >= 0


def test_inspection_is_read_only_then_explicit_registration_returns_exact_identity(ui, tmp_path):
    from PySide6.QtWidgets import QDialog
    dialog = ui.create()
    source = _model(tmp_path / "base.safetensors")
    before = source.read_bytes()
    dialog.inspect_path(source)
    _wait(ui.app, lambda: dialog._task is None)
    assert dialog._inspection is not None
    assert not ui.registry.path.exists()
    assert dialog.use_button.isEnabled()
    dialog.use_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert dialog.result() == QDialog.Accepted
    assert dialog.selected_resource_id.startswith("sha256:")
    assert source.read_bytes() == before
    cached = ui.create()
    assert cached.models.topLevelItemCount() == 1
    cached.models.setCurrentItem(cached.models.topLevelItem(0))
    cached.use_button.click()
    _wait(ui.app, lambda: cached._task is None)
    assert cached.selected_resource_id == dialog.selected_resource_id


def test_changed_preview_and_missing_registered_location_hold_selection(ui, tmp_path):
    from core.model_resource_registry import inspect_model_resource
    source = _model(tmp_path / "base.safetensors")
    dialog = ui.create()
    dialog.inspect_path(source)
    _wait(ui.app, lambda: dialog._task is None)
    source.write_bytes(source.read_bytes()[:-4] + b"5678")
    dialog.use_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert not dialog.selected_resource_id and not ui.registry.path.exists()
    assert "changed" in dialog.status.text()
    ui.registry.register(inspect_model_resource(source), role="checkpoint", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    dialog._load()
    _wait(ui.app, lambda: dialog._task is None)
    source.unlink()
    dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
    dialog.use_button.click()
    _wait(ui.app, lambda: dialog._task is None)
    assert not dialog.selected_resource_id and "missing" in dialog.status.text()


def test_close_waits_for_cooperative_worker_cancellation(ui, tmp_path, monkeypatch):
    import qt_app.model_resource_dialog as module
    entered = Event()
    def slow(_path, *, progress, should_cancel):
        entered.set()
        deadline = time.monotonic() + 4
        while not should_cancel() and time.monotonic() < deadline:
            time.sleep(.005)
        assert should_cancel()
        raise InterruptedError("Synthetic cancellation")
    monkeypatch.setattr(module, "inspect_model_resource", slow)
    dialog = ui.create()
    dialog.inspect_path(tmp_path / "synthetic.safetensors")
    _wait(ui.app, entered.is_set)
    dialog.reject()
    _wait(ui.app, lambda: dialog._task is None and not dialog.isVisible())
    assert not ui.registry.path.exists() and not dialog.selected_resource_id


def test_recovery_action_uses_typed_failure_and_explicit_retry(ui, monkeypatch):
    original = ui.registry.snapshot
    monkeypatch.setattr(ui.registry, "snapshot", lambda: (_ for _ in ()).throw(ResourceRecoveryRequired("Synthetic pending write")))
    dialog = ui.create()
    assert dialog.recover_button.isVisible()
    assert not dialog.use_button.isEnabled()
    calls = []
    def recover():
        calls.append(True)
        monkeypatch.setattr(ui.registry, "snapshot", original)
        return "unchanged"
    monkeypatch.setattr(ui.registry, "recover", recover)
    dialog.recover_button.click()
    _wait(ui.app, lambda: bool(calls) and dialog._task is None)
    assert not dialog.recover_button.isVisible()


@pytest.mark.parametrize("resource_count", [251, 20_000])
def test_registered_list_is_paged_searchable_and_rendered_as_plain_text(ui, resource_count):
    snapshot = {"schema_version": 1, "resources": {}}
    for number in range(resource_count):
        key = "sha256:" + f"{number:064x}"
        snapshot["resources"][key] = {"identity": {"resource_id": key},
            "declarations": [{"role": "checkpoint", "family": "SDXL"}], "lineage": [],
            "locations": [{"path": str(ui.registry.path.parent / f"model_{number:03}.safetensors")}]}
    ui.registry.path.parent.mkdir()
    ui.registry.path.write_text(json.dumps(snapshot), encoding="utf-8")
    dialog = ui.create()
    assert dialog.models.topLevelItemCount() == 100
    dialog.next.click()
    assert dialog.models.topLevelItem(0).text(0) == "model_100.safetensors"
    dialog.search.setText("model_250")
    assert dialog.models.topLevelItemCount() == (11 if resource_count == 20_000 else 1)
    assert not dialog.next.isEnabled() and not dialog.previous.isEnabled()


def test_large_file_progress_fits_qt_integer_signal():
    from qt_app.model_resource_dialog import ModelResourceDialog
    values = []
    callback = ModelResourceDialog._progress(SimpleNamespace(update=lambda *args: values.append(args)))
    callback(12 * 2**30, 24 * 2**30, "Verifying")
    assert values == [(12288, 24576, "Verifying")]


def test_training_handoff_uses_selected_hash_without_serializing_local_location(ui, monkeypatch):
    from core.training_configuration import TrainingConfiguration
    from PySide6.QtWidgets import QDialog
    import qt_app.model_selector_dialog as module
    from qt_app.training_candidate_plan_dialog import TrainingConfigurationDialog
    class Selection:
        selected_resource_id = "sha256:" + "a" * 64
        selected_family = "SDXL"
        def __init__(self, registry, jobs, family, parent, **kwargs):
            assert registry is ui.registry and jobs is ui.jobs
            assert kwargs["role"] == "checkpoint"
        def exec(self):
            return QDialog.Accepted
    monkeypatch.setattr(module, "ModelSelectorDialog", Selection)
    from core.export_profile import export_profile_by_id
    plan = SimpleNamespace(configuration=TrainingConfiguration(), profile=export_profile_by_id("collectigen.sdxl.tags-only"), permission_ready=False)
    dialog = TrainingConfigurationDialog(plan, resource_registry=ui.registry, jobs=ui.jobs)
    try:
        dialog.choose_model_button.click()
        assert dialog.configuration().base_model_id == Selection.selected_resource_id
        assert str(ui.registry.path.parent) not in json.dumps(dialog.configuration().to_dict())
    finally:
        dialog.reject()
