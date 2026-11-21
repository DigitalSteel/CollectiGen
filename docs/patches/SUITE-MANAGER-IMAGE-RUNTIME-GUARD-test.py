from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication

from qt_app.generation_dialog import GenerationDialog


@pytest.mark.parametrize("action", ["bind_local_model", "find_selected_model", "prepare_request"])
def test_offline_image_actions_refuse_retained_adapter(tmp_path, monkeypatch, action):
    app = QApplication.instance() or QApplication([])
    dialog = GenerationDialog(SimpleNamespace(), storage_root=tmp_path, runtime_allowed=False)
    dialog.adapter = object()
    dialog.binding = {"resource_id": "sha256:" + "a" * 64}
    dialog.local_model_name.setText("Synthetic model")
    dialog.local_model_path.setText(str(tmp_path / "model.safetensors"))
    original_plan = dialog.plan.digest
    def unexpected(*args, **kwargs):
        pytest.fail("An offline workspace attempted to dispatch generator work")
    monkeypatch.setattr(dialog, "_run", unexpected)
    try:
        getattr(dialog, action)()
        assert "Generator access is unavailable here" in dialog.status.text()
        assert dialog.plan.digest == original_plan
        assert not list(tmp_path.iterdir())
    finally:
        dialog.deleteLater()
        app.processEvents()
