from __future__ import annotations

import json
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from core.ai_interrogation import (MODEL_ACQUISITIONS, MODEL_INSTALLATION_MANIFEST,
    WD_EVA02_MODEL, JOYCAPTION_MODEL, FLORENCE2_MODEL, WD_TAGGER_MODELS)
from core.managed_model_identity import InstalledComponentModelSource, inspect_managed_pack
from core.model_resource_registry import ModelResourceError, ModelResourceRegistry, ResourceRecoveryRequired
from core.model_selection import ModelSelectionService


def pack(root, model_id=WD_EVA02_MODEL):
    root.mkdir(parents=True)
    (root / MODEL_INSTALLATION_MANIFEST).write_text(json.dumps({"schema_version": 1,
        "model_id": model_id, "revision": MODEL_ACQUISITIONS[model_id].revision}), encoding="utf-8")
    files = {"model.onnx": b"synthetic ONNX", "selected_tags.csv": b"name,category\nfixture,0\n"}
    if model_id not in WD_TAGGER_MODELS:
        files = {"config.json": b"{}", "tokenizer_config.json": b"{}", "preprocessor_config.json": b"{}",
            "tokenizer.json": b"{}", "model-00001-of-00001.safetensors": b"synthetic weights",
            "model.safetensors.index.json": b'{"weight_map":{"w":"model-00001-of-00001.safetensors"}}'}
    for name, raw in files.items():
        (root / name).write_bytes(raw)
    return root


@pytest.mark.parametrize("model_id", [WD_EVA02_MODEL, JOYCAPTION_MODEL, FLORENCE2_MODEL])
def test_pack_identity_is_location_independent_and_selectable(tmp_path, model_id):
    a = inspect_managed_pack(pack(tmp_path / "a", model_id), model_id)
    b = inspect_managed_pack(pack(tmp_path / "b", model_id), model_id)
    assert a.resource_id == b.resource_id
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    registry.register_managed_pack(a, expected_registry=registry.snapshot()[1])
    registry.register_managed_pack(b, expected_registry=registry.snapshot()[1])
    value, token = registry.snapshot()
    assert value["schema_version"] == 2
    assert len(value["resources"][a.resource_id]["locations"]) == 2
    service = ModelSelectionService(registry)
    rows, token = service.project()
    assert len(rows) == 1
    result = service.verify_and_record(rows[0].resource_id, rows[0].role, rows[0].family, expected_registry=token)
    assert result.component_model_id == model_id
    assert not rows[0].ready_to_run


def test_registration_preserves_schema_one_unknown_fields_and_preferences(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    registry.path.write_text(json.dumps({"schema_version": 1, "resources": {}, "future": {"x": 1},
        "workspace": {"future": 2}}), encoding="utf-8")
    inspection = inspect_managed_pack(pack(tmp_path / "pack"), WD_EVA02_MODEL)
    token = registry.snapshot()[1]
    registry.register_managed_pack(inspection, expected_registry=token)
    value, token = registry.snapshot()
    assert value["future"] == {"x": 1} and value["workspace"] == {"future": 2}
    service = ModelSelectionService(registry)
    service.save_preferences(inspection.resource_id, display_name="My tagger", favorite=True, expected_registry=token)
    registry.register_managed_pack(inspection, expected_registry=registry.snapshot()[1])
    assert service.project()[0][0].display_name == "My tagger"


def test_replaced_missing_and_added_files_invalidate_registered_identity(tmp_path):
    root = pack(tmp_path / "pack")
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    inspection = inspect_managed_pack(root, WD_EVA02_MODEL)
    registry.register_managed_pack(inspection, expected_registry=registry.snapshot()[1])
    original = (root / "model.onnx").read_bytes()
    (root / "model.onnx").write_bytes(b"replacement")
    assert registry.resolve(inspection.resource_id).status == "unavailable"
    (root / "model.onnx").write_bytes(original)
    (root / "additional.json").write_text("{}")
    assert registry.resolve(inspection.resource_id).status == "unavailable"
    (root / "selected_tags.csv").unlink()
    with pytest.raises(ModelResourceError, match="missing"):
        inspect_managed_pack(root, WD_EVA02_MODEL)


def test_caption_pack_rejects_missing_shards_and_unpinned_revision(tmp_path):
    root = pack(tmp_path / "pack", JOYCAPTION_MODEL)
    (root / "model.safetensors.index.json").write_text('{"weight_map":{"w":"missing.safetensors"}}')
    with pytest.raises(ModelResourceError, match="shards"):
        inspect_managed_pack(root, JOYCAPTION_MODEL)
    (root / MODEL_INSTALLATION_MANIFEST).write_text('{"model_id":"fake","revision":"main"}')
    with pytest.raises(ModelResourceError, match="pinned"):
        inspect_managed_pack(root, JOYCAPTION_MODEL)


def test_cancel_and_protected_path_never_publish_or_read(tmp_path, monkeypatch):
    import core.managed_model_identity as module
    root = pack(tmp_path / "pack")
    inspection = inspect_managed_pack(root, WD_EVA02_MODEL)
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    with pytest.raises(InterruptedError):
        registry.register_managed_pack(inspection, expected_registry=registry.snapshot()[1], should_cancel=lambda: True)
    assert not registry.path.exists()
    monkeypatch.setattr(module, "_bounded_read", lambda *args: pytest.fail("protected read"))
    with pytest.raises(ModelResourceError, match="separate"):
        inspect_managed_pack(root, WD_EVA02_MODEL, protected_roots=(root,))


def test_stale_preview_and_registry_are_rejected(tmp_path):
    root = pack(tmp_path / "pack")
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    inspection = inspect_managed_pack(root, WD_EVA02_MODEL)
    token = registry.snapshot()[1]
    (root / "model.onnx").write_bytes(b"changed")
    with pytest.raises(ModelResourceError, match="changed after preview"):
        registry.register_managed_pack(inspection, expected_registry=token)
    inspection = inspect_managed_pack(root, WD_EVA02_MODEL)
    registry.path.write_text('{"schema_version":1,"resources":{},"future":true}')
    with pytest.raises(ModelResourceError, match="registry changed"):
        registry.register_managed_pack(inspection, expected_registry=token)


def test_pack_schema_upgrade_uses_existing_interrupted_recovery(tmp_path, monkeypatch):
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    inspection = inspect_managed_pack(pack(tmp_path / "pack"), WD_EVA02_MODEL)
    original = registry._finish_recovery
    monkeypatch.setattr(registry, "_finish_recovery", lambda receipt: (_ for _ in ()).throw(OSError("synthetic interruption")))
    with pytest.raises(OSError, match="synthetic"):
        registry.register_managed_pack(inspection, expected_registry=registry.snapshot()[1])
    with pytest.raises(ResourceRecoveryRequired):
        registry.snapshot()
    monkeypatch.setattr(registry, "_finish_recovery", original)
    assert registry.recover() == "committed"
    assert registry.resolve(inspection.resource_id).status == "identity_verified"


def test_component_setting_change_does_not_select_old_location(tmp_path):
    settings = SimpleNamespace(ai_models_directory=str(tmp_path / "models"))
    source = InstalledComponentModelSource(settings)
    root = pack(source.target(WD_EVA02_MODEL))
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    registry.register_managed_pack(source.inspect(WD_EVA02_MODEL), expected_registry=registry.snapshot()[1])
    service = ModelSelectionService(registry, component_source=source)
    rows, token = service.project()
    settings.ai_models_directory = str(tmp_path / "changed")
    with pytest.raises(ModelResourceError, match="location changed"):
        service.verify_and_record(rows[0].resource_id, rows[0].role, rows[0].family, expected_registry=token)
    assert root.is_dir()


def test_pack_unknown_identity_and_location_fields_survive_reverification(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    inspection = inspect_managed_pack(pack(tmp_path / "pack"), WD_EVA02_MODEL)
    registry.register_managed_pack(inspection, expected_registry=registry.snapshot()[1])
    value, _ = registry.snapshot()
    record = value["resources"][inspection.resource_id]
    record["identity"]["future"] = {"keep": True}
    record["identity"]["files"][0]["future"] = [1, 2]
    record["locations"][0]["future"] = "preserve"
    registry.path.write_text(json.dumps(value), encoding="utf-8")
    assert registry.resolve(inspection.resource_id).status == "identity_verified"
    registry.register_managed_pack(inspection, expected_registry=registry.snapshot()[1])
    after = registry.snapshot()[0]["resources"][inspection.resource_id]
    assert after["identity"] == record["identity"]
    assert after["locations"][0]["future"] == "preserve"


def test_component_selection_verifies_only_configured_copy(tmp_path, monkeypatch):
    settings = SimpleNamespace(ai_models_directory=str(tmp_path / "models"))
    source = InstalledComponentModelSource(settings)
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    old = inspect_managed_pack(pack(tmp_path / "old"), WD_EVA02_MODEL)
    current = inspect_managed_pack(pack(source.target(WD_EVA02_MODEL)), WD_EVA02_MODEL)
    for inspection in (old, current):
        registry.register_managed_pack(inspection, expected_registry=registry.snapshot()[1])
    import core.managed_model_identity as module
    original = module.inspect_managed_pack
    reads = []
    def inspect(root, *args, **kwargs):
        reads.append(root)
        return original(root, *args, **kwargs)
    monkeypatch.setattr(module, "inspect_managed_pack", inspect)
    service = ModelSelectionService(registry, component_source=source)
    rows, token = service.project()
    result = service.verify_and_record(rows[0].resource_id, rows[0].role, rows[0].family, expected_registry=token)
    assert result.path == str(current.path)
    assert reads == [str(current.path)]
