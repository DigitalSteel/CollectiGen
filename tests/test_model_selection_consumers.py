from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QDialog

from core.annotation import GenerationRecord, GenerationResource
from core.training_configuration import TrainingConfiguration


pytestmark = pytest.mark.usefixtures("qt_test_scope")


def _training_plan(configuration=None):
    return SimpleNamespace(configuration=configuration or TrainingConfiguration(),
        profile=SimpleNamespace(target_model_family="SDXL", target_model_version="1.0"))


def _picker(monkeypatch, *, role="checkpoint", family="SDXL", accepted=True):
    calls = []
    class Picker:
        Accepted = QDialog.Accepted
        selected_resource_id = "sha256:" + "b" * 64
        selected_role = role
        selected_family = family
        selected_path = "synthetic.safetensors"
        def __init__(self, *args, **kwargs):
            calls.append((args, kwargs))
        def exec(self):
            return QDialog.Accepted if accepted else QDialog.Rejected
    monkeypatch.setattr("qt_app.model_selector_dialog.ModelSelectorDialog", Picker)
    return calls


def test_training_uses_shared_checkpoint_choice_without_launch(monkeypatch, qt_test_scope):
    from qt_app.training_candidate_plan_dialog import TrainingConfigurationDialog
    calls = _picker(monkeypatch)
    registry, jobs = object(), object()
    dialog = TrainingConfigurationDialog(_training_plan(),
        resource_registry=registry, jobs=jobs)
    qt_test_scope.show(dialog)
    dialog._choose_local_model()
    assert calls[0][0][:2] == (registry, jobs)
    assert calls[0][1]["role"] == "checkpoint"
    assert dialog.base_model_id.text() == "sha256:" + "b" * 64
    assert dialog.target_family.text() == "SDXL"
    assert dialog.result() != QDialog.Accepted


def test_cancelled_training_picker_preserves_expert_identity(monkeypatch, qt_test_scope):
    from qt_app.training_candidate_plan_dialog import TrainingConfigurationDialog
    _picker(monkeypatch, accepted=False)
    original = TrainingConfiguration(base_model_id="expert-selected-hash")
    dialog = TrainingConfigurationDialog(_training_plan(original))
    qt_test_scope.show(dialog)
    dialog._choose_local_model()
    assert dialog.base_model_id.text() == original.base_model_id


def test_generation_picker_keeps_source_and_exact_role_without_name_substitution(
    monkeypatch, tmp_path, qt_test_scope,
):
    from qt_app.generation_dialog import GenerationDialog
    calls = _picker(monkeypatch)
    identity = "sha256:" + "b" * 64
    registry = SimpleNamespace(snapshot=lambda: ({"resources": {identity: {
        "declarations": [{"role": "checkpoint", "family": "SDXL"},
                         {"role": "lora", "family": "Anima"}], "lineage": [],
    }}}, "revision"))
    source = GenerationRecord(model="original.safetensors", model_hash="a" * 64,
        positive_prompt="confirmed synthetic prompt", raw={"opaque": "preserved"})
    dialog = GenerationDialog(object(), registry=registry, storage_root=tmp_path,
        source_record=source, protected_model_roots=(tmp_path / "protected",))
    qt_test_scope.show(dialog)
    monkeypatch.setattr(dialog, "_run", lambda key, work, done: done(work()))
    dialog.resource_role.setCurrentIndex(dialog.resource_role.findData("checkpoint"))
    dialog.prepared = {"valid": True}
    dialog.choose_registered_resource()
    assert calls[0][1]["role"] == "checkpoint"
    assert calls[0][1]["protected_roots"] == (tmp_path / "protected",)
    assert dialog.plan.request.model_hash == "b" * 64
    assert dialog.plan.request.model == ""
    assert dialog.plan.source.model == "original.safetensors"
    assert dialog.plan.source.raw == {"opaque": "preserved"}
    assert dialog.plan.request.positive_prompt == source.positive_prompt
    assert dialog.plan.request.resources[-1].role == "checkpoint"
    assert dialog.plan.request.resources[-1].compatibility == ["SDXL"]
    assert dialog.local_model_name.text() == ""
    assert dialog.local_model_path.text() == "synthetic.safetensors"
    assert dialog.prepared is None and dialog.binding is None
    assert not dialog.submit_button.isEnabled()
    # This test asserts selection semantics, not the separate unsaved-draft close decision.
    monkeypatch.setattr(dialog, "confirm_draft_loss", lambda *_args, **_kwargs: True)
    dialog.reject()


def test_generation_companion_retains_checkpoint_and_requires_new_review(tmp_path, qt_test_scope, monkeypatch):
    from qt_app.generation_dialog import GenerationDialog
    dialog = GenerationDialog(object(), storage_root=tmp_path)
    qt_test_scope.show(dialog)
    checkpoint = GenerationResource(id="sha256:" + "a" * 64, role="checkpoint",
        hashes={"sha256": "a" * 64})
    lora = GenerationResource(id="sha256:" + "b" * 64, role="lora",
        hashes={"sha256": "b" * 64})
    dialog._apply_selected_resource(checkpoint, "base.safetensors")
    dialog._apply_selected_resource(lora, "adapter.safetensors")
    assert [item.role for item in dialog.plan.request.resources] == ["checkpoint", "lora"]
    assert dialog.plan.request.model_hash == "a" * 64
    assert dialog.resource_tree.topLevelItemCount() == 2
    assert not dialog.submit_button.isEnabled()
    monkeypatch.setattr(dialog, "confirm_draft_loss", lambda *_args, **_kwargs: True)
    dialog.reject()


def test_resolution_uses_same_picker_for_upscalers(monkeypatch, tmp_path, qt_test_scope):
    from qt_app.resolution_dialog import ResolutionDialog
    calls = _picker(monkeypatch, role="upscaler", family="ESRGAN")
    registry = object()
    dialog = ResolutionDialog(object(), settings_file=tmp_path / "resolution.json",
        model_registry=registry, protected_model_roots=(tmp_path / "protected",))
    qt_test_scope.show(dialog)
    dialog._choose_model()
    assert calls[0][0][0] is registry
    assert calls[0][1]["role"] == "upscaler"
    assert calls[0][1]["protected_roots"] == (tmp_path / "protected",)
    assert dialog.model_path.text() == "synthetic.safetensors"
    assert dialog.plans == [] and dialog.results == []
