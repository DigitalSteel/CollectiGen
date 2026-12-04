from dataclasses import replace
import hashlib

import pytest

from core import resolution_models as models
from core.model_resource_registry import ModelResourceRegistry, ModelResourceError
from tests.test_resolution_ai import _fixture, _status


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    source = tmp_path / "source.safetensors"
    _fixture(source)
    model = replace(models.UPSCALERS[0], sha256=hashlib.sha256(source.read_bytes()).hexdigest(), size=source.stat().st_size)
    monkeypatch.setattr(models, "UPSCALERS", (model,))
    monkeypatch.setattr("core.resolution_ai.runtime_status", _status)
    return ModelResourceRegistry(tmp_path / "registry.json"), model, source


def test_offline_file_verifies_registers_and_is_selectable(catalog, monkeypatch):
    registry, model, source = catalog
    monkeypatch.setattr(models, "acquire_model", lambda *a, **k: pytest.fail("offline path accessed network"))
    plan = models.preview_upscaler(registry, model, source)
    assert not registry.path.exists() and plan.acquisition is None
    spec = models.install_upscaler(registry, plan, confirmed=True)
    assert spec["runtime"]["ready"]
    record = registry.snapshot()[0]["resources"]["sha256:" + model.sha256]
    assert record["declarations"][0]["role"] == "upscaler"
    assert record["declarations"][0]["license_note"] == models.MODEL_LICENSE
    from core.model_selection import ModelSelectionService
    rows, _ = ModelSelectionService(registry).project(role="upscaler")
    assert len(rows) == 1


def test_no_confirmation_no_download_or_registration(catalog, monkeypatch, tmp_path):
    registry, model, _ = catalog
    plan = models.preview_upscaler(registry, model, tmp_path / "new.safetensors")
    monkeypatch.setattr(models, "acquire_model", lambda *a, **k: pytest.fail("download before consent"))
    with pytest.raises(ModelResourceError, match="confirm"):
        models.install_upscaler(registry, plan)
    assert not registry.path.exists()


def test_exact_download_uses_shared_safe_acquisition(catalog, monkeypatch, tmp_path):
    registry, model, source = catalog
    import core.model_workspace as workspace
    payload = source.read_bytes()
    monkeypatch.setattr(workspace, "_stream", lambda *_: iter((payload,)))
    destination = tmp_path / "download.safetensors"
    plan = models.preview_upscaler(registry, model, destination)
    spec = models.install_upscaler(registry, plan, confirmed=True)
    assert spec["sha256"] == model.sha256 and destination.read_bytes() == payload


def test_changed_existing_bytes_are_not_registered_or_overwritten(catalog):
    registry, model, source = catalog
    plan = models.preview_upscaler(registry, model, source)
    changed = source.read_bytes()[:-4] + b"ABCD"
    source.write_bytes(changed)
    with pytest.raises(ModelResourceError, match="does not match"):
        models.install_upscaler(registry, plan, confirmed=True)
    assert source.read_bytes() == changed and not registry.path.exists()


def test_protected_destination_rejected_before_probe(catalog, monkeypatch, tmp_path):
    registry, model, _ = catalog
    protected = tmp_path / "protected"
    with pytest.raises(ModelResourceError, match="separate"):
        models.preview_upscaler(registry, model, protected / "model.safetensors", protected_roots=(protected,))


def test_missing_runtime_still_registers_model_for_later_use(catalog, monkeypatch):
    registry, model, source = catalog
    monkeypatch.setattr("core.resolution_ai.runtime_status", lambda: dict(_status(), ready=False, device="unavailable", error="Unavailable"))
    spec = models.install_upscaler(registry, models.preview_upscaler(registry, model, source), confirmed=True)
    assert not spec["runtime"]["ready"] and registry.path.exists()


def test_custom_local_variant_is_verified_without_catalog_or_network(catalog, monkeypatch):
    registry, model, source = catalog
    monkeypatch.setattr(models, "acquire_model", lambda *a, **k: pytest.fail("custom model downloaded"))
    spec = models.install_upscaler(registry, models.preview_upscaler(registry, None, source), confirmed=True)
    assert spec["config"]["architecture"] == "RRDBNet"
    record = registry.snapshot()[0]["resources"]["sha256:" + model.sha256]
    assert "not verified" in record["declarations"][0]["license_note"]


def test_cancel_and_stale_registry_do_not_register(catalog):
    registry, model, source = catalog
    plan = models.preview_upscaler(registry, model, source)
    with pytest.raises((InterruptedError, ModelResourceError)):
        models.install_upscaler(registry, plan, confirmed=True, should_cancel=lambda: True)
    assert not registry.path.exists()
    models.install_upscaler(registry, plan, confirmed=True)
    with pytest.raises(ModelResourceError, match="changed after preview"):
        models.install_upscaler(registry, plan, confirmed=True)
