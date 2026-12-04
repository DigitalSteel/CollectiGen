from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry


pytestmark = pytest.mark.usefixtures("qt_test_scope")


class _Catalog:
    calls = []
    result = 0
    selected_path = ""

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
        type(self).calls.append(self)

    def exec(self):
        return type(self).result


@pytest.fixture
def ui(monkeypatch, tmp_path, qt_test_scope):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    jobs = BackgroundJobManager()
    registry = ModelResourceRegistry(tmp_path / "models.json")
    yield SimpleNamespace(app=app, jobs=jobs, registry=registry, root=tmp_path / "protected")
    jobs.shutdown()
    app.processEvents()


def _catalog_patch(monkeypatch):
    import qt_app.resolution_models_dialog as catalog_module

    _Catalog.calls = []
    _Catalog.result = 0
    _Catalog.selected_path = ""
    monkeypatch.setattr(catalog_module, "UpscalerModelsDialog", _Catalog)
    return _Catalog


def _wait_for(app, predicate, timeout_ms=2000):
    """Process the Qt event loop until a small background registry read completes."""
    from PySide6.QtTest import QTest

    elapsed = 0
    while not predicate() and elapsed < timeout_ms:
        app.processEvents()
        QTest.qWait(10)
        elapsed += 10
    assert predicate()


def test_setup_upscaler_entry_uses_shared_catalog_without_selection_or_network(ui, monkeypatch):
    from core.settings import AppSettings
    from core.paths import MODEL_RESOURCES_PATH
    import core.model_resource_registry as registry_module
    import qt_app.dependency_dialog as module

    catalog = _catalog_patch(monkeypatch)
    registry = object()
    monkeypatch.setattr(registry_module, "ModelResourceRegistry", lambda path: registry)
    settings = AppSettings(
        ingest_directory=str(ui.root / "ingest"),
        problems_directory=str(ui.root / "problems"),
        recycle_directory=str(ui.root / "recycle"),
        external_write_backup_directory=str(ui.root / "backup"),
    )
    panel = module.DependencyDialog(settings, state=SimpleNamespace(jobs=ui.jobs), embedded=True)
    try:
        panel.open_upscaler_models()
        assert len(catalog.calls) == 1
        call = catalog.calls[0]
        assert call.args[:3] == (registry, ui.jobs, panel)
        assert MODEL_RESOURCES_PATH.name == "model_resources.json"
        assert call.kwargs["allow_select"] is False
        assert set(call.kwargs["protected_roots"]) >= {
            str(ui.root / "ingest"), str(ui.root / "problems"),
            str(ui.root / "recycle"), str(ui.root / "backup"),
        }
        assert catalog.result == 0
        assert panel._task is None
        panel.set_busy(True)
        assert not panel.upscaler_models_button.isEnabled()
        panel.set_busy(False)
        assert panel.upscaler_models_button.isEnabled()
    finally:
        panel.close()


def test_setup_standalone_catalog_stays_disabled(ui):
    from core.settings import AppSettings
    from qt_app.dependency_dialog import DependencyDialog

    panel = DependencyDialog(AppSettings(), embedded=True)
    try:
        assert not panel.upscaler_models_button.isEnabled()
        panel.set_busy(True)
        panel.set_busy(False)
        assert not panel.upscaler_models_button.isEnabled()
    finally:
        panel.close()


def test_models_workspace_dispatches_non_selecting_catalog_and_respects_busy_gate(ui, monkeypatch):
    import qt_app.model_workspace_dialog as module

    catalog = _catalog_patch(monkeypatch)
    dialog = module.ModelWorkspaceDialog(ui.registry, ui.jobs, protected_roots=(ui.root,))
    try:
        assert dialog._task is None
        dialog._load = Mock()
        dialog._open_upscaler_models()
        assert len(catalog.calls) == 1
        assert catalog.calls[0].args[:3] == (ui.registry, ui.jobs, dialog)
        assert catalog.calls[0].kwargs == {"protected_roots": (ui.root,), "allow_select": False}
        dialog._task = object()
        dialog._update_actions()
        assert not dialog.upscaler_models_button.isEnabled()
        dialog._open_upscaler_models()
        assert len(catalog.calls) == 1
    finally:
        dialog._task = None
        dialog.reject()


def test_selector_keeps_generic_manage_and_applies_explicit_catalog_selection(ui, monkeypatch):
    from PySide6.QtWidgets import QDialog
    import qt_app.model_selector_dialog as module

    catalog = _catalog_patch(monkeypatch)
    selector = module.ModelSelectorDialog(ui.registry, ui.jobs, role="upscaler", allow_manage=True)
    try:
        _wait_for(ui.app, lambda: selector._task is None)
        selector._load = Mock()
        assert selector.manage_button.text() == "Manage or Index Models…"
        assert not selector.upscaler_models_button.isHidden()
        generic = Mock()
        monkeypatch.setattr("qt_app.model_workspace_dialog.ModelWorkspaceDialog", generic)
        generic.return_value.exec.return_value = QDialog.Rejected
        selector._manage_models()
        generic.assert_called_once()

        previous = SimpleNamespace(resource_id="previous", role="upscaler", family="rrdb")
        selector._current_row = Mock(return_value=previous)
        catalog.result = QDialog.Rejected
        selector._open_upscaler_models()
        assert selector._reload_selected_resource_id == "previous"
        assert selector._reload_selected_declaration == ("upscaler", "rrdb")
        assert selector._load.call_count == 2  # Generic manager and catalog close both refresh.

        selector.search.setText("hidden chosen pack")
        selector.family_filter.setText("hidden-family")
        selector.favorite_only.setChecked(True)
        selector.recent_only.setChecked(True)
        selector._load.reset_mock()
        catalog.result = QDialog.Accepted
        catalog.selected_path = str(ui.root / "chosen.safetensors")
        selector._open_upscaler_models()
        assert selector._reload_apply_path == catalog.selected_path
        selector._load.assert_called_once()
        assert selector.search.text() == ""
        assert selector.family_filter.text() == ""
        assert not selector.favorite_only.isChecked()
        assert not selector.recent_only.isChecked()

        row = SimpleNamespace(resource_id="resource", role="upscaler", family="rrdb",
            display_name="Chosen upscaler", favorite=False, locations=(catalog.selected_path,))
        selector._rows = (row,)
        selector._revision = "revision"
        selector._page = 0
        selector._reload_apply_path = catalog.selected_path
        selector._render = Mock()
        selector._current_row = Mock(return_value=row)
        selector._use = Mock()
        selector._loaded(((row,), "revision"))
        selector._use.assert_called_once()

        selector.selected_resource_id = "previous"
        selector.selected_role = "upscaler"
        selector.selected_family = "rrdb"
        selector._use.reset_mock()
        selector._reload_apply_path = str(ui.root / "unregistered.safetensors")
        selector._loaded(((), "revision"))
        selector._use.assert_not_called()
        assert (selector.selected_resource_id, selector.selected_role, selector.selected_family) == (
            "previous", "upscaler", "rrdb",
        )

        selector._task = object()
        selector._update_actions()
        assert not selector.upscaler_models_button.isEnabled()
    finally:
        selector._task = None
        selector.reject()
