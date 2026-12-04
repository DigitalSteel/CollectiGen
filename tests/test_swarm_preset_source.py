"""Bounded enrolled source projection using fabricated account/preset responses."""
from copy import deepcopy
import json

import pytest

from core.model_resource_registry import ModelResourceError
from core.swarm_preset_source import SwarmPresetSource
from tests.test_swarm_onboarding import onboarding_rig


@pytest.fixture
def source(tmp_path):
    service, registry, paths, transport, identity, selected = onboarding_rig(tmp_path)
    transport.user_data["presets"] = [{"author": "Synthetic author", "title": "Style/Blue",
        "description": "Fabricated example", "preview_image": "https://example.invalid/no-fetch",
        "is_starred": True, "param_map": {"prompt": "blue sculpture", "steps": "20"},
        "future_field": {"retained": True}}]
    return SwarmPresetSource(paths), paths, transport


def test_source_is_passive_requires_consent_and_projects_only_presets(source):
    reader, paths, transport = source
    assert not transport.calls
    for consent in (False, None, "yes", 1):
        with pytest.raises(ModelResourceError, match="disclosed"):
            reader(consent=consent)
    assert not transport.calls
    projection = reader(consent=True)
    assert projection["presets"] == transport.user_data["presets"]
    assert len(projection["account_fingerprint"]) == len(projection["server_fingerprint"]) == 64
    serialized = json.dumps(projection)
    assert "synthetic-private-account" not in serialized and "permissions" not in serialized
    assert "starred_models" not in serialized and "model_preset_links" not in serialized
    assert [call[0] for call in transport.calls] == ["GetMyUserData"]
    projection["presets"][0]["title"] = "Changed local projection"
    assert transport.user_data["presets"][0]["title"] == "Style/Blue"


def test_identity_changes_are_visible_and_enrollment_changes_during_read_hold(source):
    reader, paths, transport = source
    first = reader(consent=True)
    transport.user_data["user_name"] = "Another synthetic account"
    second = reader(consent=True)
    assert first["account_fingerprint"] != second["account_fingerprint"]
    assert first["server_fingerprint"] == second["server_fingerprint"]
    post = transport.post
    def changed(*args, **kwargs):
        result = post(*args, **kwargs)
        paths.binding["record_sha256"] = "changed"
        return result
    transport.post = changed
    with pytest.raises(ModelResourceError, match="enrollment changed"):
        reader(consent=True)


@pytest.mark.parametrize("presets", [None, {}, [None], [{}] * 257])
def test_category_shape_is_bounded(source, presets):
    reader, paths, transport = source
    transport.user_data["presets"] = presets
    with pytest.raises(ModelResourceError, match="bound"):
        reader(consent=True)


def test_revision_account_size_and_cancel_hold_without_extra_reads(source):
    reader, paths, transport = source
    with pytest.raises(InterruptedError): reader(consent=True, cancelled=lambda: True)
    assert not transport.calls
    original = paths.record["source_revision"]
    paths.record["source_revision"] = "unsupported"
    with pytest.raises(ModelResourceError, match="revision"): reader(consent=True)
    assert not transport.calls
    paths.record["source_revision"] = original
    transport.user_data["user_name"] = ""
    with pytest.raises(ModelResourceError, match="account identity"): reader(consent=True)
    transport.user_data["user_name"] = "synthetic"
    transport.user_data["presets"][0]["description"] = "x" * (1024 * 1024)
    with pytest.raises(ModelResourceError, match="size limit"): reader(consent=True)


def test_connection_errors_do_not_surface_raw_payload(source):
    reader, paths, transport = source
    def fail(*a, **kw): raise RuntimeError("synthetic-secret-prompt")
    transport.post = fail
    with pytest.raises(ModelResourceError) as error: reader(consent=True)
    assert "synthetic-secret-prompt" not in str(error.value)


def test_midbatch_source_failure_retains_completed_collection_outcome(source, tmp_path, monkeypatch):
    from core.generation_saved_work import PromptPresetCollection
    from core.swarm_preset_import import SwarmPresetImportService
    reader, paths, transport = source
    transport.user_data["presets"].append({**deepcopy(transport.user_data["presets"][0]), "title": "Style/Red"})
    service = SwarmPresetImportService(PromptPresetCollection(tmp_path / "collection"), reader)
    projection = service.read(consent=True)
    review = service.preview(projection, [row["source_key"] for row in service.candidates(projection)])
    apply = service.collection.apply
    def apply_then_change(*args, **kwargs):
        result = apply(*args, **kwargs)
        paths.record["source_revision"] = "unsupported-after-first-write"
        return result
    monkeypatch.setattr(service.collection, "apply", apply_then_change)
    result = service.apply(review, confirmed=True)
    assert result["state"] == "partial" and len(result["outcomes"]) == 1
    saved = result["outcomes"][0]
    assert saved["state"] == "saved" and service.collection.load(saved["item_id"])["preset"].name == "Style/Blue"
