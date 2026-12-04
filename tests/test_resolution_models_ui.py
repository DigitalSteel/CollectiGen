import json
import os
import time
from pathlib import Path

import pytest
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QLabel

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry
from core import resolution_models as models
from tests.test_resolution_models import catalog


def settle(app, dialog):
    deadline = time.monotonic() + 10
    while dialog._task is not None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    assert dialog._task is None, dialog.status.text()


@pytest.fixture
def ui(qt_test_scope, catalog, monkeypatch):
    from qt_app import resolution_models_dialog as module
    registry, model, source = catalog
    monkeypatch.setattr(module, "UPSCALERS", (model,))
    jobs = BackgroundJobManager()
    capture_root = os.environ.get("COLLECTIGEN_UPSCALER_CATALOG_CAPTURE_DIR")
    if capture_root and os.name == "nt":
        font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
        qt_test_scope.app.setFont(QFont("Segoe UI", 10))
    dialog = module.UpscalerModelsDialog(registry, jobs)
    dialog.show()
    if capture_root:
        import qt_visual_test as visual
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        apply_theme(qt_test_scope.app, os.environ.get("COLLECTIGEN_UPSCALER_CATALOG_THEME", "dark"), False)
        visual.OUTPUT = claim_output_directory(Path(capture_root))
        report = visual.capture(qt_test_scope.app, dialog, "upscaler_catalog", 820, 630)
        (Path(capture_root) / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        assert not report["issues"], report["issues"]
    yield qt_test_scope.app, dialog, source
    dialog.close()
    jobs.shutdown()


def test_offline_install_and_explicit_use(ui):
    app, dialog, source = ui
    intro = next(label for label in dialog.findChildren(QLabel)
                 if "ESRGAN models are optional" in label.text())
    assert "generative upscale" in intro.text()
    assert "Generate reviews its model and runtime" in intro.text()
    assert "not available yet" not in intro.text()
    assert not dialog.install_button.isEnabled() and not dialog.use_button.isEnabled()
    assert not dialog.registry.path.exists()
    dialog.destination.setText(str(source))
    dialog.review_button.click()
    assert "No download" in dialog.review.text()
    assert dialog.install_button.isEnabled()
    dialog.install_button.click()
    settle(app, dialog)
    assert dialog.registry.path.exists(), dialog.status.text()
    assert dialog.use_button.isEnabled() and not dialog.selected_path
    dialog.use_button.click()
    settle(app, dialog)
    assert dialog.selected_path == str(source)


def test_edit_invalidates_confirmation_and_close_never_installs(ui):
    app, dialog, source = ui
    dialog.destination.setText(str(source))
    dialog._review()
    dialog.destination.setText(str(source.parent / "another.safetensors"))
    assert not dialog.install_button.isEnabled()
    dialog.reject()
    assert not dialog.registry.path.exists()


def test_runtime_missing_has_clear_installed_state_and_recovery(ui, monkeypatch):
    app, dialog, source = ui
    from tests.test_resolution_ai import _status
    monkeypatch.setattr("core.resolution_ai.runtime_status", lambda: dict(_status(), ready=False, device="unavailable", error="Synthetic runtime unavailable"))
    dialog.destination.setText(str(source))
    dialog._review()
    dialog._install()
    settle(app, dialog)
    assert "Installed and registered" in dialog.installed.text()
    assert "runtime needs attention" in dialog.status.text() and "Setup" in dialog.status.text()


def test_resize_and_automation_apply_only_explicit_catalog_selection(qt_test_scope, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QDialog
    from qt_app.resolution_dialog import ResolutionDialog
    import qt_app.resolution_models_dialog as module
    calls = []
    class Catalog:
        selected_path = str(tmp_path / "chosen.safetensors")
        result = QDialog.Rejected
        def __init__(self, registry, jobs, parent=None, **kwargs):
            calls.append(kwargs)
        def exec(self): return self.result
    monkeypatch.setattr(module, "UpscalerModelsDialog", Catalog)
    jobs = BackgroundJobManager()
    for purpose in ("resize", "settings"):
        dialog = ResolutionDialog(jobs, settings_file=tmp_path / "settings.json", purpose=purpose,
            model_registry=ModelResourceRegistry(tmp_path / "models.json"), protected_model_roots=(tmp_path / "private",))
        monkeypatch.setattr(dialog, "_check_model", lambda: None)
        dialog.model_path.setText("previous")
        Catalog.result = QDialog.Rejected
        dialog._manage_upscalers()
        assert dialog.model_path.text() == "previous"
        Catalog.result = QDialog.Accepted
        dialog._manage_upscalers()
        assert dialog.model_path.text() == Catalog.selected_path
        assert calls[-1]["protected_roots"] == (tmp_path / "private",)
        dialog.close()
    jobs.shutdown()
