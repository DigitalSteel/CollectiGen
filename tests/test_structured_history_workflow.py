"""Synthetic saved-settings authority for application Collection writers."""
from copy import deepcopy
import json
import multiprocessing
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.concept_groups import ConceptGroupError, ConceptGroupStore
from core.settings import AppSettings, SettingsRecoveryReport, SettingsRecoveryState
from core.structured_history_configuration import StructuredHistoryConfigurationService, authority_signature, stage_binding
from core.structured_history_workflow import collection_history_factory


def setup(tmp_path, mode="off"):
    path = tmp_path / "profile" / "settings.json"
    settings = AppSettings(ingest_directory=str(tmp_path / "incoming"))
    settings.save(path)
    zone = tmp_path / "private"
    if mode != "off":
        domains = ("allowed_details",) if mode == "other_domain" else ("collections",)
        value = stage_binding(settings, {}, path, zone, zone / "global", domains=domains,
            private_local=True, enabled=mode != "disabled")
        settings.update_structured_history_storage(value, expected={},
            expected_authority=authority_signature(settings, path), path=path)
    service = StructuredHistoryConfigurationService(settings, settings_path=path)
    factory = collection_history_factory(service)
    store = ConceptGroupStore(path.parent / "concept_groups.json", history_factory=factory)
    return SimpleNamespace(settings=settings, path=path, zone=zone, service=service, factory=factory, store=store)


def disk_patch(rig, **values):
    payload = json.loads(rig.path.read_bytes())
    payload.update(values)
    rig.path.write_text(json.dumps(payload), encoding="utf-8")


def enable_disk(rig):
    saved = AppSettings._from_bytes(rig.path.read_bytes())
    before = deepcopy(saved.structured_history_storage)
    value = stage_binding(saved, before, rig.path, rig.zone, rig.zone / "global",
        domains=("collections",), private_local=True)
    saved.update_structured_history_storage(value, expected=before,
        expected_authority=authority_signature(saved, rig.path), path=rig.path)


@pytest.mark.parametrize("mode", ["off", "disabled", "other_domain"])
def test_exact_saved_off_permits_native_save_without_history_storage_io(tmp_path, mode, monkeypatch):
    rig = setup(tmp_path, mode)
    monkeypatch.setattr(rig.service, "store", lambda *args: pytest.fail("Off must not open a history store"))
    assert rig.factory() is None
    group = rig.store.create("Native Off", expected_revision=rig.store.snapshot()[1])
    assert group["name"] == "Native Off" and not rig.zone.exists()
    receipt = next((rig.path.parent / "concept-group-recovery").glob("*/receipt.json"))
    assert json.loads(receipt.read_bytes())["schema_version"] == 1
    assert rig.store.recover() == "No interrupted collection save."


@pytest.mark.parametrize("mode", ["off", "disabled", "other_domain"])
def test_stale_memory_off_cannot_bypass_saved_enabled_capture(tmp_path, mode):
    rig = setup(tmp_path, mode); enable_disk(rig)
    assert rig.factory() is None  # Metadata resolution alone is not write admission.
    with pytest.raises(ValueError, match="Off admission.*changed"):
        rig.store.create("Must hold", expected_revision=rig.store.snapshot()[1])
    assert not rig.store.path.exists() and not rig.store.pending.exists() and not rig.zone.exists()


def test_unsaved_memory_disable_does_not_override_enabled_disk(tmp_path):
    rig = setup(tmp_path, "configured")
    active = next(iter(rig.settings.structured_history_storage["bindings"].values()))
    active["enabled"] = False
    with pytest.raises(ValueError, match="Off admission.*changed"):
        rig.store.create("Must hold", expected_revision=rig.store.snapshot()[1])
    assert not rig.store.path.exists() and not rig.zone.exists()


def test_enable_between_factory_resolve_and_guard_is_rechecked(tmp_path):
    rig = setup(tmp_path)
    class RacingFactory:
        def __call__(self):
            adapter = rig.factory()
            enable_disk(rig)
            return adapter
        def off_guard(self): return rig.factory.off_guard()
    rig.store.history_factory = RacingFactory()
    with pytest.raises(ValueError, match="Off admission.*changed"):
        rig.store.create("Must hold", expected_revision=rig.store.snapshot()[1])
    assert not rig.store.path.exists()


@pytest.mark.parametrize("fault", ["missing", "invalid", "future_schema", "oversized", "unreadable", "recovery"])
def test_unavailable_saved_settings_never_become_off_authority(tmp_path, monkeypatch, fault):
    rig = setup(tmp_path)
    if fault == "missing": rig.path.unlink()
    elif fault == "invalid": rig.path.write_bytes(b"not json")
    elif fault == "future_schema": disk_patch(rig, structured_history_storage={"schema_version": 999})
    elif fault == "oversized": monkeypatch.setattr("core.structured_history_configuration.MAX_SETTINGS_BYTES", 64)
    elif fault == "unreadable":
        def denied(*args): raise PermissionError("synthetic settings unavailable")
        monkeypatch.setattr("core.model_resource_registry._bounded_read", denied)
    elif fault == "recovery":
        rig.settings._load_report = SettingsRecoveryReport(SettingsRecoveryState.DECISION_REQUIRED, "synthetic")
    with pytest.raises(ValueError, match="Off admission"):
        rig.store.create("Must hold", expected_revision=rig.store.snapshot()[1])
    assert not rig.store.path.exists() and not rig.store.pending.exists() and not rig.zone.exists()


def test_redirected_settings_hold_before_collection_or_history_io(tmp_path):
    rig = setup(tmp_path)
    target = tmp_path / "redirect-target.json"
    target.write_bytes(rig.path.read_bytes()); original = target.read_bytes()
    rig.path.unlink(); rig.path.symlink_to(target)
    with pytest.raises(RuntimeError, match="redirected"):
        rig.store.create("Must hold", expected_revision=rig.store.snapshot()[1])
    assert target.read_bytes() == original and not rig.store.path.exists() and not rig.zone.exists()


@pytest.mark.parametrize("change", ["authority", "history_declaration"])
def test_off_compares_profile_authority_and_complete_history_declarations(tmp_path, change):
    rig = setup(tmp_path, "disabled")
    if change == "authority": disk_patch(rig, ingest_directory=str(tmp_path / "changed-source"))
    else:
        declaration = deepcopy(rig.settings.structured_history_storage)
        next(iter(declaration["bindings"].values()))["profile_authority_id"] = "other-profile"
        disk_patch(rig, structured_history_storage=declaration)
    with pytest.raises(ValueError, match="Off admission.*changed"):
        rig.store.create("Must hold", expected_revision=rig.store.snapshot()[1])
    assert not rig.store.path.exists()


def test_unrelated_saved_preferences_do_not_invalidate_off_authority(tmp_path):
    rig = setup(tmp_path)
    disk_patch(rig, theme="light")
    group = rig.store.create("Allowed", expected_revision=rig.store.snapshot()[1])
    assert group["name"] == "Allowed"
    assert json.loads(rig.path.read_bytes())["theme"] == "light"


def test_configured_writer_uses_existing_guard_without_off_reacquisition(tmp_path, monkeypatch):
    rig = setup(tmp_path, "configured")
    monkeypatch.setattr(rig.service, "off_guard", lambda *args: pytest.fail("Configured writer must not enter Off guard"))
    group = rig.store.create("Captured", expected_revision=rig.store.snapshot()[1])
    adapter = rig.factory()
    assert adapter.history.current_head(adapter.entity(group["id"])) is not None
    assert not rig.store.pending.exists()


def test_recovery_also_refuses_stale_off_admission_and_preserves_native_receipt(tmp_path, monkeypatch):
    rig = setup(tmp_path)
    group = rig.store.create("Before", expected_revision=rig.store.snapshot()[1])
    real_write = rig.store._write_bytes
    def fail(path, raw):
        if path == rig.store.path: raise OSError("synthetic native interruption")
        real_write(path, raw)
    monkeypatch.setattr(rig.store, "_write_bytes", fail)
    with pytest.raises(OSError, match="synthetic native"):
        rig.store.edit(group["id"], "After", "after", expected_revision=rig.store.snapshot()[1])
    pending = rig.store.pending.read_bytes(); raw = rig.store.path.read_bytes()
    enable_disk(rig)
    with pytest.raises(ValueError, match="Off admission.*changed"):
        rig.store.recover()
    assert rig.store.path.read_bytes() == raw and rig.store.pending.read_bytes() == pending


def _try_enroll(path, zone, result):
    """Separate publisher proves the native write holds the real process lock."""
    path, zone = Path(path), Path(zone)
    settings = AppSettings._from_bytes(path.read_bytes())
    previous = deepcopy(settings.structured_history_storage)
    value = stage_binding(settings, previous, path, zone, zone / "global", domains=("collections",), private_local=True)
    try:
        settings.update_structured_history_storage(value, expected=previous,
            expected_authority=authority_signature(settings, path), path=path)
    except OSError:
        result.put("blocked")
    else:
        result.put("enabled")


def try_enroll_process(rig):
    context = multiprocessing.get_context("spawn")
    result = context.Queue()
    process = context.Process(target=_try_enroll, args=(str(rig.path), str(rig.zone), result))
    process.start()
    try:
        process.join(15)
        assert not process.is_alive(), "synthetic enrollment publisher did not finish"
        assert process.exitcode == 0
        return result.get(timeout=2)
    finally:
        if process.is_alive(): process.terminate(); process.join(5)
        result.close(); result.join_thread()


@pytest.mark.parametrize("fail_native", [False, True])
def test_off_guard_excludes_enabling_through_entire_native_write_and_releases_on_failure(tmp_path, monkeypatch, fail_native):
    rig = setup(tmp_path)
    real_commit = rig.store._commit
    def checked(value, expected):
        assert try_enroll_process(rig) == "blocked"
        if fail_native: raise OSError("synthetic publication failure")
        return real_commit(value, expected)
    monkeypatch.setattr(rig.store, "_commit", checked)
    if fail_native:
        with pytest.raises(OSError, match="synthetic publication"):
            rig.store.create("Off", expected_revision=rig.store.snapshot()[1])
    else:
        rig.store.create("Off", expected_revision=rig.store.snapshot()[1])
    assert try_enroll_process(rig) == "enabled"
    assert not rig.zone.exists()  # Enrollment is metadata; no captured Collection write.
