"""Synthetic source/category/identity and partial-publication onboarding checks."""
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import replace
import json

import pytest

from core.model_resource_registry import ModelResourceError
from core.model_selection import ModelSelectionService
from core.settings import AppSettings
from core.swarm_onboarding import (FavoriteTarget, ImportCategories, ReadConsent,
    SwarmOnboardingService, project_appearance, project_favorites)
from tests.test_swarm_model_import import setup as model_setup


def onboarding_rig(tmp_path, monkeypatch=None):
    """Real synthetic service: service, registry, paths, transport, ID, model path."""
    importer, registry, paths, transport, identity, selected = model_setup.__wrapped__(tmp_path)
    transport.user_data = {"user_name": "synthetic-private-account", "starred_models": {"LoRA": ["nested/chosen.safetensors"]},
        "presets": [{"param_map": {"prompt": "synthetic-never-retain"}}], "permissions": ["never-retain"]}
    transport.user_settings = {"settings": {"theme": {"type": "text", "is_secret": False, "value": "modern_dark"},
        "secret": {"type": "text", "is_secret": True, "value": "synthetic-secret"}},
        "themes": {"modern_dark": {"is_dark": True, "css_paths": ["https://example.invalid/no-fetch"]}}}
    describe_model = transport.post
    def post(route, payload, *, max_bytes):
        if route == "DescribeModel": return describe_model(route, payload, max_bytes=max_bytes)
        transport.calls.append((route, deepcopy(payload)))
        assert max_bytes == 2 * 1024 * 1024
        return deepcopy({"GetMyUserData": transport.user_data, "GetUserSettings": transport.user_settings}[route])
    transport.post = post
    settings_path = tmp_path / "settings.json"
    settings = AppSettings(); settings.save(settings_path)
    service = SwarmOnboardingService(importer.workspace, paths, settings,
        settings_path=settings_path, receipt_directory=tmp_path / "receipts")
    if monkeypatch is not None:
        monkeypatch.setattr("core.swarm_onboarding._pinned_model_file", lambda *a: nullcontext())
    return service, registry, paths, transport, identity, selected


@pytest.fixture
def onboarding(tmp_path, monkeypatch):
    return onboarding_rig(tmp_path, monkeypatch)


def source_and_target(onboarding, *, appearance=False, overwrite=False):
    service, registry, paths, transport, identity, selected = onboarding
    source = service.read_categories(ImportCategories(True, appearance), ReadConsent(True, appearance))
    target = FavoriteTarget(source.favorites[0], identity, str(selected), overwrite)
    return source, target


def test_reads_require_disclosed_consent_and_only_project_selected_categories(onboarding, monkeypatch):
    service, registry, paths, transport, identity, selected = onboarding
    monkeypatch.setattr(registry, "resolve", lambda *a, **kw: pytest.fail("A category read must not hash files"))
    for categories, consent in [(ImportCategories(True), ReadConsent()), (ImportCategories(False, True), ReadConsent(True))]:
        with pytest.raises(ModelResourceError, match="disclosed"):
            service.read_categories(categories, consent)
    assert transport.calls == []
    source = service.read_categories(ImportCategories(True), ReadConsent(True))
    assert [row[0] for row in transport.calls] == ["GetMyUserData"]
    assert source.favorites and source.theme == ""
    assert "synthetic-private-account" not in repr(source) and "synthetic-never-retain" not in repr(source)
    transport.calls.clear()
    source = service.read_categories(ImportCategories(False, True), ReadConsent(True, True))
    assert source.favorites == () and source.theme == "dark"
    assert [row[0] for row in transport.calls] == ["GetMyUserData", "GetUserSettings"]
    assert "synthetic-secret" not in repr(source) and "no-fetch" not in repr(source)


def test_source_parsers_bound_unknown_and_malformed_evidence():
    rows = project_favorites({"starred_models": {"LoRA": ["a.safetensors", "../a.safetensors"], "Other": ["b.safetensors"]}})
    assert len(rows) == 3 and sum(bool(row.held) for row in rows) == 2
    for raw in ({"starred_models": None}, {"starred_models": {"LoRA": ["a"] * 257}}, {"starred_models": {"LoRA": [None]}}):
        with pytest.raises(ModelResourceError): project_favorites(raw)
    for field in ({"type": "text", "is_secret": True, "value": "dark"}, {"type": "text", "value": "dark"}):
        assert project_appearance({"settings": {"theme": field}, "themes": {"dark": {"is_dark": True}}})[2]
    assert project_appearance({"settings": {"theme": {"type": "text", "is_secret": False, "value": "dark"}}, "themes": {"dark": {"is_dark": "false"}}})[2]


def test_source_version_principal_and_enrollment_changes_hold(onboarding):
    service, registry, paths, transport, identity, selected = onboarding
    source, target = source_and_target(onboarding)
    preview = service.preview(source, favorites=(target,))
    transport.user_data["user_name"] = "another-account"
    with pytest.raises(ModelResourceError, match="account"):
        service.apply(preview, confirmed=True)
    assert not registry.snapshot()[0]["resources"][identity].get("user", {}).get("favorite")
    transport.user_data["user_name"] = ""
    with pytest.raises(ModelResourceError, match="account identity"):
        service.read_categories(ImportCategories(True), ReadConsent(True))
    paths.record["source_revision"] = "unsupported"
    with pytest.raises(ModelResourceError, match="revision"):
        service.read_categories(ImportCategories(True), ReadConsent(True))


def test_exact_file_review_apply_reopen_and_repeat_noop(onboarding):
    service, registry, paths, transport, identity, selected = onboarding
    source, target = source_and_target(onboarding, appearance=True)
    preview = service.preview(source, favorites=(target,), appearance=True, overwrite_appearance=True)
    assert [op.action for op in preview.operations] == ["import", "import"]
    with pytest.raises(ModelResourceError, match="Confirm"): service.apply(preview)
    result = service.apply(preview, confirmed=True)
    assert [row.status for row in result.outcomes] == ["completed", "completed"] and result.appearance == "dark"
    record = registry.snapshot()[0]["resources"][identity]
    assert record["user"]["favorite"] and "last_selected" not in record.get("user", {})
    assert AppSettings.load(service.settings_path).ui_theme == "dark"
    assert all(row.status == "completed" for row in service.review_receipts()[0].outcomes)
    for path in service.receipts.directory.glob("*.json"):
        raw = path.read_text(encoding="utf-8")
        assert "synthetic-private-account" not in raw and "synthetic-never-retain" not in raw and "synthetic-secret" not in raw
    before = registry.path.read_bytes(), service.settings_path.read_bytes()
    source, target = source_and_target(onboarding, appearance=True)
    again = service.preview(source, favorites=(target,), appearance=True)
    assert all(op.action != "import" for op in again.operations)
    service.apply(again, confirmed=True)
    assert before == (registry.path.read_bytes(), service.settings_path.read_bytes())


def test_preserves_explicit_local_false_and_requires_selected_overwrite(onboarding):
    service, registry, paths, transport, identity, selected = onboarding
    selector = ModelSelectionService(registry)
    selector.save_preferences(identity, display_name="My corrected name", favorite=False, expected_registry=registry.snapshot()[1])
    source, target = source_and_target(onboarding, appearance=True)
    preview = service.preview(source, favorites=(target,), appearance=True)
    assert [op.action for op in preview.operations] == ["keep_local", "keep_local"]
    result = service.apply(preview, confirmed=True)
    assert not result.receipt_id and not registry.snapshot()[0]["resources"][identity]["user"]["favorite"]
    changed = service.preview(source, favorites=(replace(target, overwrite=True),))
    service.apply(changed, confirmed=True)
    assert registry.snapshot()[0]["resources"][identity]["user"]["display_name"] == "My corrected name"
    selector.save_preferences(identity, display_name="Later correction", favorite=False, expected_registry=registry.snapshot()[1])
    assert service.review_receipts()[0].outcomes[0].status == "local_correction_preserved"
    again = service.preview(source, favorites=(target,))
    assert again.operations[0].action == "keep_local"
    explicit = service.preview(source, favorites=(replace(target, overwrite=True),))
    service.apply(explicit, confirmed=True)
    assert registry.snapshot()[0]["resources"][identity]["user"]["favorite"]


def test_wrong_correspondence_changed_bytes_and_stale_destination_hold(onboarding):
    service, registry, paths, transport, identity, selected = onboarding
    source, target = source_and_target(onboarding)
    with pytest.raises(ModelResourceError):
        service.preview(source, favorites=(replace(target, selected_path=str(selected.parent / "other.safetensors")),))
    preview = service.preview(source, favorites=(target,))
    service.workspace.save_notes(identity, tags=["mine"], notes="preserve", expected_registry=registry.snapshot()[1])
    with pytest.raises(ModelResourceError, match="changed after review"): service.apply(preview, confirmed=True)
    selected.write_bytes(selected.read_bytes()[:-4] + b"5678")
    with pytest.raises(ModelResourceError, match="full-file identity"): service.preview(source, favorites=(target,))


def test_partial_write_reconciles_destination_even_if_outcome_receipt_fails(onboarding, monkeypatch):
    service, registry, paths, transport, identity, selected = onboarding
    source, target = source_and_target(onboarding, appearance=True)
    preview = service.preview(source, favorites=(target,), appearance=True, overwrite_appearance=True)
    monkeypatch.setattr(service.receipts, "complete", lambda *a: (_ for _ in ()).throw(OSError("synthetic receipt fault")))
    result = service.apply(preview, confirmed=True)
    assert result.issue and [row.status for row in result.outcomes] == ["completed", "waiting"]
    assert [row.status for row in service.review_receipts()[0].outcomes] == ["completed", "waiting"]
    assert service.settings.ui_theme == "system"
    source, target = source_and_target(onboarding, appearance=True)
    next_review = service.preview(source, favorites=(target,), appearance=True, overwrite_appearance=True)
    assert [op.action for op in next_review.operations] == ["already_imported", "import"]


def test_source_change_between_steps_preserves_completed_work(onboarding, monkeypatch):
    service, registry, paths, transport, identity, selected = onboarding
    source, target = source_and_target(onboarding, appearance=True)
    preview = service.preview(source, favorites=(target,), appearance=True, overwrite_appearance=True)
    complete = service.receipts.complete
    def change(*args):
        complete(*args); transport.user_data["user_name"] = "changed-between-steps"
    monkeypatch.setattr(service.receipts, "complete", change)
    result = service.apply(preview, confirmed=True)
    assert [row.status for row in result.outcomes] == ["completed", "held"]
    assert service.settings.ui_theme == "system" and result.issue


def test_cancellation_before_writes_and_unselected_favorites_preserved(onboarding):
    service, registry, paths, transport, identity, selected = onboarding
    source, target = source_and_target(onboarding)
    before = registry.path.read_bytes()
    with pytest.raises(InterruptedError): service.preview(source, favorites=(target,), should_cancel=lambda: True)
    assert registry.path.read_bytes() == before
    transport.user_data["starred_models"] = {}
    source = service.read_categories(ImportCategories(True), ReadConsent(True))
    assert source.favorites == ()
    with pytest.raises(ModelResourceError): service.preview(source, favorites=(target,))
    assert registry.path.read_bytes() == before
