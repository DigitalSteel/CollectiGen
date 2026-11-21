from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from core.model_resource_registry import ModelResourceError, ModelResourceRegistry, inspect_model_resource
from core.model_selection import ModelLocationUnavailable, ModelSelectionService, protected_model_roots
from tests.test_swarm_model_import import setup as swarm_import_setup


def _model(path, payload=b"1234"):
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    path.write_bytes(len(header).to_bytes(8, "little") + header + payload)
    return path


def _register(registry, path, role="checkpoint", family="SDXL", source=""):
    return registry.register(
        inspect_model_resource(path),
        role=role,
        family=family,
        source=source,
        expected_registry=registry.snapshot()[1],
    )


def test_artwork_projection_is_metadata_only_and_does_not_promote_compatibility(tmp_path, monkeypatch):
    from core.model_artwork import ModelArtworkService
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    identity = _register(registry, _model(tmp_path / "model.safetensors"))
    selection = ModelSelectionService(registry)
    assert selection.project()[0][0].artwork_status == "absent"
    descriptor = {"schema_version": 1, "resource_id": identity, "operation_id": "a" * 32,
        "source": {"kind": "local_file", "path": str(tmp_path / "never-read.png"), "sha256": "b" * 64,
                   "size": 100, "width": 80, "height": 40, "format": "PNG"},
        "thumbnail": {"sha256": "c" * 64, "size": 90, "width": 80, "height": 40, "format": "PNG"},
        "content_rating": "unknown", "future_note": {"retain": True}}
    value, token = registry.snapshot(); value["resources"][identity]["artwork"] = descriptor
    registry._save(value, token)
    def forbidden(*_args, **_kwargs): pytest.fail("Projection attempted artwork/model inspection")
    monkeypatch.setattr(ModelArtworkService, "resolve", forbidden)
    monkeypatch.setattr(ModelArtworkService, "_source", forbidden)
    monkeypatch.setattr("core.model_resource_registry.inspect_model_resource", forbidden)
    row = selection.project()[0][0]
    assert row.artwork_status == "recorded" and row.artwork == descriptor
    assert not row.ready_to_run and row.compatibility == "unverified"
    row.artwork["source"]["path"] = "changed in detached projection"
    assert registry.snapshot()[0]["resources"][identity]["artwork"] == descriptor
    value, token = registry.snapshot(); value["resources"][identity]["artwork"]["schema_version"] = 9
    registry._save(value, token)
    before = registry.path.read_bytes()
    row = selection.project()[0][0]
    assert row.artwork_status == "unsupported" and row.artwork is None
    assert registry.path.read_bytes() == before


def test_guarded_favorite_import_preserves_other_preferences_and_stale_state(tmp_path):
    from core.swarm_onboarding_receipts import digest
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    identity = _register(registry, _model(tmp_path / "one.safetensors"))
    service = ModelSelectionService(registry)
    token = registry.snapshot()[1]
    service.save_preferences(identity, display_name="My name", favorite=False, expected_registry=token)
    marker = {"schema_version": 1, "operation_id": digest("operation"), "source_digest": digest("source"),
        "account_fingerprint": digest("account"), "category": "favorites", "destination": identity, "before": False, "after": True}
    before = registry.path.read_bytes()
    for invalid in ({**marker, "destination": "sha256:" + "0" * 64}, {**marker, "before": None},
                    {**marker, "category": "appearance", "destination": "ui_theme", "before": "system", "after": "dark"}):
        with pytest.raises((ModelResourceError, ValueError)):
            service.import_favorite(identity, expected_registry=registry.snapshot()[1], expected_favorite=False, marker=invalid)
        assert registry.path.read_bytes() == before
    with pytest.raises(ModelResourceError):
        service.import_favorite(identity, expected_registry=token, expected_favorite=False, marker=marker)
    assert registry.path.read_bytes() == before
    service.import_favorite(identity, expected_registry=registry.snapshot()[1], expected_favorite=False, marker=marker)
    record = registry.snapshot()[0]["resources"][identity]
    assert record["user"] == {"display_name": "My name", "favorite": True}
    service.save_preferences(identity, display_name="My correction", favorite=False, expected_registry=registry.snapshot()[1])
    before = registry.path.read_bytes()
    with pytest.raises(ModelResourceError, match="correction"):
        service.import_favorite(identity, expected_registry=registry.snapshot()[1], expected_favorite=False, marker=marker)
    assert registry.path.read_bytes() == before


def test_projection_is_declaration_specific_and_searches_user_and_source_fields(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    source = _model(tmp_path / "shared.safetensors")
    identity = _register(registry, source, source="public/example")
    registry.register(
        inspect_model_resource(source),
        role="lora",
        family="Anima",
        expected_registry=registry.snapshot()[1],
    )
    service = ModelSelectionService(registry)
    revision = registry.snapshot()[1]
    service.save_preferences(identity, display_name="My Exact Model", favorite=True, expected_registry=revision)
    value, token = registry.snapshot()
    value["resources"][identity]["user"].update(tags=["portrait"], notes="soft lighting")
    registry._save(value, token)

    rows, _ = service.project(query="soft lighting")
    assert {(row.role, row.family) for row in rows} == {("checkpoint", "SDXL"), ("lora", "Anima")}
    assert all(row.resource_id == identity and row.favorite and row.display_name == "My Exact Model" for row in rows)
    exact, _ = service.project(query="public/example", role="checkpoint", family="sdxl")
    assert len(exact) == 1 and exact[0].cached_status == "stored" and exact[0].compatibility == "unverified"
    assert exact[0].verification_status == "recheck_required"
    assert exact[0].recommendation_status == "not_assessed" and not exact[0].ready_to_run
    assert service.project(favorite_only=True)[0] == rows
    assert service.project(recent_only=True)[0] == ()


def test_provider_display_requires_exact_file_and_preserves_declarations(tmp_path):
    registry=ModelResourceRegistry(tmp_path/"registry.json")
    identity=_register(registry,_model(tmp_path/"model.safetensors"))
    snapshot,token=registry.snapshot()
    claim={"provider":"civitai","currentness":"stale","source":{"retrieved_at":"2026-09-17"},
        "item":{"model_name":"Provider Title","base_model":"Anima","trigger_words":["a trigger"],
            "files":[{"hash_scope":"full_file","sha256":identity.removeprefix("sha256:")}]}}
    snapshot["resources"][identity]["provider_evidence"]=[claim]
    registry._save(snapshot,token)
    row=ModelSelectionService(registry).project(family="Stable Diffusion XL")[0][0]
    assert row.family=="SDXL" and row.provider_title=="Provider Title"
    assert "stale" in row.provider_details[0] and "a trigger" in row.provider_details[0]
    assert row.provider_triggers == ("a trigger",)
    assert row.derivative_label == ""
    assert not row.ready_to_run and row.compatibility=="unverified"
    snapshot,token=registry.snapshot()
    snapshot["resources"][identity]["provider_evidence"][0]["item"]["files"][0]["sha256"]="0"*64
    registry._save(snapshot,token)
    assert not ModelSelectionService(registry).project()[0][0].provider_details
    assert not ModelSelectionService(registry).project()[0][0].provider_triggers


def test_imported_swarm_metadata_is_searchable_attribution_without_user_or_run_authority(swarm_import_setup, monkeypatch):
    from tests.test_swarm_model_import import _preview
    importer, registry, _, transport, identity, _ = swarm_import_setup
    service = ModelSelectionService(registry)
    service.save_preferences(identity, display_name="My chosen name", favorite=True,
        expected_registry=registry.snapshot()[1])
    importer.apply(_preview(swarm_import_setup), confirmed=True)
    before = registry.path.read_bytes(); calls = len(transport.calls)
    rows, _ = service.project(query="Swarm title")
    assert len(rows) == 1
    row = rows[0]
    assert row.display_name == "My chosen name" and row.favorite
    assert row.family == "SDXL" and row.role == "lora"
    assert "Source author" in "\n".join(row.provider_details)
    assert "unsupported source fields" in "\n".join(row.provider_details)
    assert not row.ready_to_run and row.compatibility == "unverified"
    assert not row.provider_triggers and not row.provider_title
    assert registry.path.read_bytes() == before and len(transport.calls) == calls


def test_contextual_additions_need_exact_role_specific_evidence(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    main = _register(registry, _model(tmp_path / "main.safetensors", b"main"))
    lora = _register(registry, _model(tmp_path / "lora.safetensors", b"lora"), role="lora")
    vae = _register(registry, _model(tmp_path / "vae.safetensors", b"vaee"), role="vae", family="Shared")
    service = ModelSelectionService(registry)
    assert service.project(role="lora", main_model_resource_id=main)[0] == ()
    assert service.project(role="lora", main_model_resource_id=main, compatibility_scope="unknown")[0][0].resource_id == lora
    assert service.project(role="vae", main_model_resource_id=main, compatibility_scope="unknown")[0][0].resource_id == vae
    claims = (
        {"main_model_resource_id": main, "resource_id": lora, "role": "lora", "status": "compatible", "authority": "tested_adapter"},
        {"main_model_resource_id": main, "resource_id": vae, "role": "vae", "status": "compatible", "authority": "documented_catalog"},
    )
    chosen = service.project(role="lora", main_model_resource_id=main, qualified_compatibility=claims)[0]
    assert len(chosen) == 1 and chosen[0].context_compatibility == "compatible"
    assert chosen[0].context_evidence == "tested_adapter"
    assert service.project(role="vae", main_model_resource_id=main, qualified_compatibility=claims)[0][0].resource_id == vae
    wrong = ({**claims[0], "main_model_resource_id": "sha256:" + "0" * 64},
             {**claims[0], "role": "vae"},
             {**claims[0], "authority": "provider_claim"})
    assert service.project(role="lora", main_model_resource_id=main, qualified_compatibility=wrong)[0] == ()
    assert service.project(role="lora", main_model_resource_id=main,
        compatibility_scope="all", qualified_compatibility=wrong)[0][0].context_compatibility == "unknown"


def test_contextual_conflicting_qualified_evidence_stays_unknown(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    main = _register(registry, _model(tmp_path / "main.safetensors", b"main"))
    lora = _register(registry, _model(tmp_path / "lora.safetensors", b"lora"), role="lora")
    claims = tuple({"main_model_resource_id": main, "resource_id": lora, "role": "lora",
                    "status": status, "authority": "tested_adapter"}
                   for status in ("compatible", "incompatible"))
    service = ModelSelectionService(registry)
    assert service.project(role="lora", main_model_resource_id=main, qualified_compatibility=claims)[0] == ()
    row = service.project(role="lora", main_model_resource_id=main,
        compatibility_scope="unknown", qualified_compatibility=claims)[0][0]
    assert row.context_compatibility == "unknown"


def test_browser_details_are_stored_claims_and_never_read_model_files(tmp_path, monkeypatch):
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    path = tmp_path / "display.safetensors"
    header = json.dumps({"__metadata__": {"modelspec.title": "Watercolor base",
        "modelspec.author": "Fixture author", "modelspec.description": "<b>Untrusted claim</b>",
        "modelspec.resolution": "1024x1024", "modelspec.architecture": "SDXL",
        "modelspec.variant": "Watercolor derivative"},
        "w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    path.write_bytes(len(header).to_bytes(8, "little") + header + b"1234")
    identity = _register(registry, path, source="Declared local source")
    path.unlink()
    monkeypatch.setattr(registry, "resolve", lambda *args, **kwargs: pytest.fail("Browsing must not verify bytes"))
    rows, _ = ModelSelectionService(registry).project(query="fixture author")
    assert len(rows) == 1
    row = rows[0]
    assert row.resource_id == identity and row.title == "Watercolor base"
    assert row.description == "<b>Untrusted claim</b>"
    assert row.resolution == "1024x1024" and row.size_bytes > 0
    assert row.architecture_claim == "SDXL" and row.derivative_label == "Watercolor derivative"
    assert row.source == "Declared local source"
    assert row.compatibility == "unverified" and not row.ready_to_run


@pytest.mark.parametrize("container", [None, [], {"metadata": None}, {"metadata": []}])
def test_browser_tolerates_unavailable_embedded_display_fields(tmp_path, container):
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    identity = _register(registry, _model(tmp_path / "legacy.safetensors"))
    snapshot, revision = registry.snapshot()
    snapshot["resources"][identity]["identity"].update(container=container, size="unknown")
    registry._save(snapshot, revision)
    rows, _ = ModelSelectionService(registry).project()
    assert len(rows) == 1 and rows[0].title == "" and rows[0].size_bytes == 0


def test_verified_choice_returns_exact_path_and_records_recent_use_only_after_recheck(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    source = _model(tmp_path / "base.safetensors")
    identity = _register(registry, source)
    service = ModelSelectionService(registry)
    revision = registry.snapshot()[1]
    selected = service.verify_and_record(identity, "checkpoint", "SDXL", expected_registry=revision)
    assert (selected.resource_id, selected.role, selected.family, selected.path) == (
        identity, "checkpoint", "SDXL", str(source.absolute()))
    row = service.project(recent_only=True)[0][0]
    assert row.last_used_at and row.use_count == 1

    stale = registry.snapshot()[1]
    service.save_preferences(identity, display_name="Renamed", favorite=False, expected_registry=stale)
    with pytest.raises(ModelResourceError, match="changed"):
        service.verify_and_record(identity, "checkpoint", "SDXL", expected_registry=stale)
    assert service.project()[0][0].use_count == 1


def test_changed_or_protected_location_cannot_record_recent_use(tmp_path, monkeypatch):
    protected = tmp_path / "library"
    protected.mkdir()
    source = _model(protected / "base.safetensors")
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    identity = _register(registry, source)
    service = ModelSelectionService(registry, protected_roots=(protected,))
    calls = []
    resolve = registry.resolve
    monkeypatch.setattr(registry, "resolve", lambda *args, **kwargs: calls.append(args))
    with pytest.raises(ModelResourceError, match="separate from image libraries"):
        service.verify_and_record(identity, "checkpoint", "SDXL", expected_registry=registry.snapshot()[1])
    assert not calls and service.project(recent_only=True)[0] == ()

    monkeypatch.setattr(registry, "resolve", resolve)
    unprotected = ModelSelectionService(registry)
    source.write_bytes(source.read_bytes()[:-4] + b"5678")
    with pytest.raises(ModelResourceError, match="matches|changed|unavailable"):
        unprotected.verify_and_record(identity, "checkpoint", "SDXL", expected_registry=registry.snapshot()[1])
    assert unprotected.project(recent_only=True)[0] == ()


def test_unavailable_exact_choice_has_typed_recovery_without_recording_use(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    source = _model(tmp_path / "base.safetensors")
    identity = _register(registry, source)
    source.unlink()
    service = ModelSelectionService(registry)
    with pytest.raises(ModelLocationUnavailable, match="missing, changed or unsupported"):
        service.verify_and_record(identity, "checkpoint", "SDXL",
                                  expected_registry=registry.snapshot()[1])
    assert service.project(recent_only=True)[0] == ()


def test_cancel_or_post_hash_change_prevents_recent_use_publication(tmp_path, monkeypatch):
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    source = _model(tmp_path / "base.safetensors")
    identity = _register(registry, source)
    service = ModelSelectionService(registry)
    revision = registry.snapshot()[1]
    resolution = registry.resolve(identity, role="checkpoint", family="SDXL")
    monkeypatch.setattr(registry, "resolve", lambda *args, **kwargs: resolution)
    with pytest.raises(InterruptedError):
        service.verify_and_record(
            identity, "checkpoint", "SDXL", expected_registry=revision,
            should_cancel=lambda: True)
    assert service.project(recent_only=True)[0] == ()

    source.write_bytes(source.read_bytes()[:-4] + b"5678")
    with pytest.raises(ModelResourceError, match="changed"):
        service.verify_and_record(identity, "checkpoint", "SDXL", expected_registry=revision)
    assert service.project(recent_only=True)[0] == ()


def test_summary_never_promotes_stored_choices_to_compatibility_or_readiness():
    service = ModelSelectionService(SimpleNamespace())
    summary = service.summarize(
        (("sha256:" + "a" * 64, "checkpoint", "SDXL"),),
        required_roles=("checkpoint", "vae"),
    )
    assert summary.missing_roles == ("vae",)
    assert summary.compatibility == "unknown" and not summary.ready_to_run
    complete = service.summarize(
        (("sha256:" + "a" * 64, "checkpoint", "SDXL"),),
        required_roles=("checkpoint",),
        candidate=("sha256:" + "b" * 64, "lora", "Anima"),
    )
    assert complete.conflicting_families == ("Anima", "SDXL")
    assert "adapter" in complete.message
    assert service.summarize(("sha256:" + "c" * 64,)).selections == (("sha256:" + "c" * 64, "", ""),)


def test_protected_model_roots_reuses_existing_setup_authorities():
    settings = SimpleNamespace(
        library_registry=lambda: SimpleNamespace(profiles=(SimpleNamespace(root="D:/Library"),)),
        ingest_directory="D:/Incoming",
        problems_directory="D:/Problems",
        recycle_directory="D:/Recycle",
        external_write_backup_directory="D:/Backups",
    )
    assert protected_model_roots(settings) == (
        "D:/Library", "D:/Incoming", "D:/Problems", "D:/Recycle", "D:/Backups")
