"""Synthetic selected SwarmUI configuration backup and recovery boundaries."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace

import pytest

import core.swarm_configuration_backup as backup_module
from core.swarm_configuration_backup import BackupError, SwarmConfigurationBackup
from core.swarm_runtime import SwarmRuntimeManager


@pytest.fixture
def rig(tmp_path):
    record = tmp_path / "swarm_runtime.json"
    record.write_text(json.dumps({
        "schema_version": 1, "ownership": "adopted", "adopted_at": "synthetic-adoption",
        "endpoint": "http://127.0.0.1:7801", "server_id": "synthetic-server",
        "install_root": "synthetic-install", "model_root": "synthetic-model-root",
        "source_revision": "synthetic-revision",
    }), encoding="utf-8")
    manager = SwarmRuntimeManager(record_path=record)
    settings = tmp_path / "Custom Settings.fds"
    backends = tmp_path / "Backends.override.fds"
    settings.write_bytes(b"\x00\xff\x80password=TOP_SECRET\n")
    backends.write_bytes(b"backend\x00\xfe=synthetic\r\n")
    return SwarmConfigurationBackup(manager), record, settings, backends


def _preview(rig):
    service, _, settings, backends = rig
    return service.preview(settings, backends)


def _recovery_scope():
    from core.swarm_recovery_scope import PROTECTED
    return dict(schema_version=1, scope_id="synthetic-review", installation_ref="declared-only",
        excluded_categories=list(PROTECTED), open_questions=[], components=[
            dict(item_id=role, role=role, source="declared", ownership="unknown", treatment="preserve",
                 root="installation", relative_path=role + ".synthetic", classification="ordinary",
                 inspection="selected-artifact") for role in ("settings", "backends", "extension")])


def _scope_receipt_metadata(service, tmp_path):
    # Synthetic canonical record. No package exists; only recorded detached
    # ownership may be reported, never current package bytes or installation.
    from core.swarm_companion_installation import FILES, INTENT, MANIFEST
    service.backup_dir.mkdir(exist_ok=True)
    directory = tmp_path / "PRIVATE_PACKAGE_DIRECTORY_MUST_NOT_BE_OPENED"
    package_id = "a" * 32
    receipt = dict(package_id=package_id, directory=str(directory), directory_identity=[1, 2],
        files=[dict(role=name, path=str(directory / name), size=1, sha256="1" * 64,
                    mtime_ns=1, ctime_ns=1, device=1, inode=1) for name in (*FILES, INTENT, MANIFEST)])
    path = service.backup_dir / backup_module._COMPANION_RECEIPTS
    path.write_text(json.dumps(dict(schema=1, kind="collectigen-companion-ownership", receipts=[receipt])))
    return package_id, path


def test_recovery_scope_without_ids_is_inert_and_never_creates_storage(rig, monkeypatch):
    service, *_ = rig
    def forbidden(*_args, **_kwargs): raise AssertionError("No evidence selected")
    with monkeypatch.context() as patch:
        for name in ("_root", "_record", "_folder", "companion_receipt", "verify", "list_backups"):
            patch.setattr(service, name, forbidden)
        patch.setattr(Path, "open", forbidden)
        patch.setattr(Path, "stat", forbidden)
        report = service.review_recovery_scope(_recovery_scope())
    assert not report.observations and not report.mutation_allowed
    assert not service.backup_dir.exists()


def test_recovery_scope_selected_archive_and_receipt_are_read_only_and_partial(rig, tmp_path, monkeypatch):
    service, record, settings, backends = rig
    summary = service.create(_preview(rig))
    folder = service.safe_backup_path(summary.backup_id)
    package_id, metadata = _scope_receipt_metadata(service, tmp_path)
    allowed = {folder / name for name in ("intent.json", "manifest.json", "settings.fds", "backends.fds")} | {metadata}
    before = {path: path.read_bytes() for path in allowed}
    record.unlink()  # disconnected review must not read/recreate enrollment
    original_scan, original_digest = backup_module._scan, backup_module._file_digest
    def scan(role, path, **kwargs):
        assert path in allowed, "Only selected canonical archive paths may be scanned"
        return original_scan(role, path, **kwargs)
    def digest(path, **kwargs):
        assert path in allowed, "Never follow a recorded original path"
        return original_digest(path, **kwargs)
    def forbidden(*_args, **_kwargs): raise AssertionError("Out-of-scope operation")
    monkeypatch.setattr(backup_module, "_scan", scan)
    monkeypatch.setattr(backup_module, "_file_digest", digest)
    for name in ("_record", "list_backups", "compare", "create", "_exclusive"):
        monkeypatch.setattr(service, name, forbidden)
    monkeypatch.setattr(service.manager, "_load", forbidden)
    report = service.review_recovery_scope(_recovery_scope(), backup_id=summary.backup_id, companion_ids=(package_id,))
    assert [row.status for row in report.observations] == ["archive-integrity-verified", "detached-ownership-recorded"]
    assert {row.role for row in report.observations[0].files} == {"settings", "backends"}
    assert len(report.observations[0].metadata_hashes) == 2
    assert all(row.observed_at for row in report.observations)
    assert not report.installation_recovery_ready and not report.mutation_allowed
    assert "undeclared-account-database" in report.gaps
    assert "credentials" in " ".join(report.limitations)
    assert "TOP_SECRET" not in repr(report) and "PRIVATE_PACKAGE_DIRECTORY" not in repr(report)
    assert str(settings) not in repr(report) and str(backends) not in repr(report)
    assert {path: path.read_bytes() for path in allowed} == before and not record.exists()


@pytest.mark.parametrize("change", ["manifest", "intent", "payload", "missing"])
def test_recovery_scope_archive_mutation_during_verification_is_unavailable(rig, monkeypatch, change):
    service, *_ = rig
    summary = service.create(_preview(rig))
    folder = service.safe_backup_path(summary.backup_id)
    parse = service._parse_manifest
    def race(*args, **kwargs):
        result = parse(*args, **kwargs)
        if change in {"manifest", "intent"}:
            path = folder / (change + ".json")
            path.write_bytes(path.read_bytes() + b" ")
        elif change == "payload": (folder / "settings.fds").write_bytes(b"changed")
        else: (folder / "settings.fds").unlink()
        return result
    monkeypatch.setattr(service, "_parse_manifest", race)
    report = service.review_recovery_scope(_recovery_scope(), backup_id=summary.backup_id)
    assert report.observations[0].status == "unavailable"
    assert not report.observations[0].files and not report.installation_recovery_ready


def test_recovery_scope_archive_change_during_receipt_collection_is_rechecked(rig, tmp_path, monkeypatch):
    service, *_ = rig
    summary = service.create(_preview(rig))
    folder = service.safe_backup_path(summary.backup_id)
    package_id, _ = _scope_receipt_metadata(service, tmp_path)
    lookup = service.companion_receipt
    def race(*args):
        result = lookup(*args)
        (folder / "backends.fds").write_bytes(b"changed after archive observation")
        return result
    monkeypatch.setattr(service, "companion_receipt", race)
    report = service.review_recovery_scope(_recovery_scope(), backup_id=summary.backup_id, companion_ids=(package_id,))
    assert [row.status for row in report.observations] == ["unavailable", "detached-ownership-recorded"]


@pytest.mark.parametrize("kind", ["missing", "corrupt", "forged-schema", "changed", "unknown-id"])
def test_recovery_scope_receipt_missing_forged_or_changed_is_not_ownership(rig, tmp_path, monkeypatch, kind):
    service, *_ = rig
    package_id, path = _scope_receipt_metadata(service, tmp_path)
    if kind == "missing": path.unlink()
    elif kind == "corrupt": path.write_bytes(b"broken")
    elif kind == "forged-schema": path.write_text(json.dumps({"schema": 1, "kind": "package-claims", "receipts": []}))
    elif kind == "unknown-id": package_id = "b" * 32
    else:
        lookup = service.companion_receipt
        def race(*args):
            result = lookup(*args)
            path.write_bytes(path.read_bytes() + b" ")
            return result
        monkeypatch.setattr(service, "companion_receipt", race)
    report = service.review_recovery_scope(_recovery_scope(), companion_ids=(package_id,))
    assert report.observations[0].status == "unavailable"
    assert not report.observations[0].files


def test_recovery_scope_cancellation_propagates_without_partial_success(rig):
    service, *_ = rig
    summary = service.create(_preview(rig))
    cancelled = False
    def progress(*_args):
        nonlocal cancelled
        cancelled = True
    with pytest.raises(InterruptedError):
        service.review_recovery_scope(_recovery_scope(), backup_id=summary.backup_id,
                                      progress=progress, should_cancel=lambda: cancelled)
    assert service.verify(summary.backup_id).status == "verified"


@pytest.mark.parametrize("occurrence", [1, 2])
@pytest.mark.parametrize("moment", ["before-open", "during-read"])
def test_recovery_scope_marker_growth_is_bounded_on_initial_and_final_reads(rig, monkeypatch, occurrence, moment):
    service, *_ = rig
    summary = service.create(_preview(rig))
    marker = service.safe_backup_path(summary.backup_id) / "manifest.json"
    original_open = Path.open
    count, requested = 0, []
    class GrowingStream:
        def __init__(self, stream): self.stream = stream
        def __enter__(self): return self
        def __exit__(self, *args): return self.stream.__exit__(*args)
        def fileno(self): return self.stream.fileno()
        def read(self, size=-1):
            requested.append(size)
            with original_open(marker, "ab") as writer: writer.write(b" " * 65536)
            return self.stream.read(size)
    def open_with_growth(path, mode="r", *args, **kwargs):
        nonlocal count
        if path == marker and mode == "rb":
            count += 1
            if count == occurrence:
                if moment == "before-open":
                    with original_open(marker, "ab") as writer: writer.write(b" " * 65536)
                else:
                    return GrowingStream(original_open(path, mode, *args, **kwargs))
        return original_open(path, mode, *args, **kwargs)
    monkeypatch.setattr(Path, "open", open_with_growth)
    report = service.review_recovery_scope(_recovery_scope(), backup_id=summary.backup_id)
    assert report.observations[0].status == "unavailable"
    assert all(0 < size <= 32769 for size in requested)
    if moment == "during-read": assert requested == [32769]


def test_recovery_scope_has_no_unbounded_secondary_marker_read_or_target_binding(rig, monkeypatch):
    service, *_ = rig
    summary = service.create(_preview(rig))
    folder = service.safe_backup_path(summary.backup_id)
    markers = {folder / "intent.json", folder / "manifest.json"}
    original_open = Path.open
    requests = []
    class BoundedStream:
        def __init__(self, stream): self.stream = stream
        def __enter__(self): return self
        def __exit__(self, *args): return self.stream.__exit__(*args)
        def fileno(self): return self.stream.fileno()
        def read(self, size=-1):
            requests.append(size)
            assert 0 < size <= 32769, "Every marker read must be bounded"
            return self.stream.read(size)
    def bounded_open(path, mode="r", *args, **kwargs):
        if path in markers:
            assert mode == "rb", "No secondary text/read_bytes path"
            return BoundedStream(original_open(path, mode, *args, **kwargs))
        return original_open(path, mode, *args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", bounded_open)
        report = service.review_recovery_scope(_recovery_scope(), backup_id=summary.backup_id)
    assert len(requests) == 6  # initial snapshot, marker recheck, final evidence recheck
    assert report.observations[0].status == "archive-integrity-verified"
    assert "declaration-artifact-binding-unverified" in report.gaps
    assert service.verify(summary.backup_id).status == "verified"  # unchanged default parser route


def test_recovery_scope_frozen_reader_refuses_noncanonical_paths(rig, monkeypatch):
    service, *_ = rig
    summary = service.create(_preview(rig))
    original_parse = service._parse_manifest
    def parse(folder, *, marker_reader=None):
        assert marker_reader is not None
        for name in ("../manifest.json", "settings.fds", str(folder / "intent.json")):
            with pytest.raises(BackupError, match="Only frozen"):
                marker_reader(name)
        return original_parse(folder, marker_reader=marker_reader)
    monkeypatch.setattr(service, "_parse_manifest", parse)
    report = service.review_recovery_scope(_recovery_scope(), backup_id=summary.backup_id)
    assert report.observations[0].status == "archive-integrity-verified"


def test_recovery_scope_archive_directory_replacement_is_unavailable(rig, monkeypatch):
    import shutil
    service, *_ = rig
    summary = service.create(_preview(rig))
    folder = service.safe_backup_path(summary.backup_id)
    parse = service._parse_manifest
    def replace_directory(*args, **kwargs):
        result = parse(*args, **kwargs)
        retained = folder.with_name(folder.name + "-retained-synthetic")
        folder.rename(retained)
        shutil.copytree(retained, folder)
        return result
    monkeypatch.setattr(service, "_parse_manifest", replace_directory)
    report = service.review_recovery_scope(_recovery_scope(), backup_id=summary.backup_id)
    assert report.observations[0].status == "unavailable"


def test_recovery_scope_all_receipt_metadata_reads_are_bounded(rig, tmp_path, monkeypatch):
    service, *_ = rig
    package_id, marker = _scope_receipt_metadata(service, tmp_path)
    original_open = Path.open
    reads = []
    class BoundedStream:
        def __init__(self, stream): self.stream = stream
        def __enter__(self): return self
        def __exit__(self, *args): return self.stream.__exit__(*args)
        def fileno(self): return self.stream.fileno()
        def read(self, size=-1):
            reads.append(size)
            assert 0 < size <= 32769
            return self.stream.read(size)
    def bounded(path, mode="r", *args, **kwargs):
        if path == marker:
            assert mode == "rb"
            return BoundedStream(original_open(path, mode, *args, **kwargs))
        return original_open(path, mode, *args, **kwargs)
    monkeypatch.setattr(Path, "open", bounded)
    report = service.review_recovery_scope(_recovery_scope(), companion_ids=(package_id,))
    assert report.observations[0].status == "detached-ownership-recorded"
    assert len(reads) == 4


@pytest.mark.parametrize("kind", ["local-only", "excluded-backends", "unknown-classification", "forged-evidence", "bad-id"])
def test_recovery_scope_refuses_invalid_or_unadmitted_selection_before_any_read(rig, monkeypatch, kind):
    from core.swarm_recovery_scope import ScopeError
    service, *_ = rig
    declaration = _recovery_scope()
    backup_id = "a" * 32
    if kind == "local-only": declaration["components"][0]["local_only_path"] = "PRIVATE_SENTINEL"
    elif kind == "excluded-backends": declaration["components"][1]["treatment"] = "exclude"
    elif kind == "unknown-classification": declaration["components"][0]["classification"] = "unknown"
    elif kind == "forged-evidence": declaration["verified"] = True
    else: backup_id = "PRIVATE_SENTINEL/../target"
    def forbidden(*_args, **_kwargs): raise AssertionError("Refuse before evidence access")
    monkeypatch.setattr(service, "_root", forbidden)
    monkeypatch.setattr(service, "_folder", forbidden)
    with pytest.raises(ScopeError) as error:
        service.review_recovery_scope(declaration, backup_id=backup_id)
    assert "PRIVATE_SENTINEL" not in str(error.value)
    assert not service.backup_dir.exists()


def test_preview_and_cancel_are_read_only_and_opaque(rig):
    service, _, settings, backends = rig
    preview = service.preview(settings, backends)
    assert tuple(item.role for item in preview.files) == ("settings", "backends")
    assert preview.files[0].sha256 == hashlib.sha256(settings.read_bytes()).hexdigest()
    assert not service.backup_dir.exists()
    assert "TOP_SECRET" not in repr(preview)
    with pytest.raises(InterruptedError, match="cancelled"):
        service.preview(settings, backends, should_cancel=lambda: True)
    assert not service.backup_dir.exists()


def test_companion_receipt_metadata_never_hides_invalid_or_imported_claims(rig):
    service, *_ = rig
    with pytest.raises(BackupError, match="typed"):
        service.record_companion_receipt({"package_id": "a" * 32})
    assert not service.backup_dir.exists()
    summary = service.create(_preview(rig))
    metadata = service.backup_dir / backup_module._COMPANION_RECEIPTS
    metadata.write_text(json.dumps({"schema": 1, "kind": "wrong", "receipts": []}))
    rows = service.list_backups()
    assert any(row.status == "invalid" for row in rows)
    assert any(row.backup_id == summary.backup_id for row in rows)
    assert service.verify(summary.backup_id).status == "verified"
    with pytest.raises(BackupError, match="invalid"):
        service.companion_receipt("a" * 32)


def test_valid_empty_companion_record_coexists_with_configuration_archives(rig):
    service, *_ = rig
    summary = service.create(_preview(rig))
    metadata = service.backup_dir / backup_module._COMPANION_RECEIPTS
    metadata.write_text(json.dumps({"schema": 1, "kind": "collectigen-companion-ownership", "receipts": []}))
    assert [row.backup_id for row in service.list_backups()] == [summary.backup_id]
    assert service.companion_receipt("a" * 32) is None
    before = metadata.read_bytes()
    service.check_companion_receipt_capacity()
    assert metadata.read_bytes() == before


def test_create_exact_non_utf8_bytes_manifest_last_and_verify(rig):
    service, _, settings, backends = rig
    summary = service.create(_preview(rig))
    assert summary.status == "complete"
    folder = service.safe_backup_path(summary.backup_id)
    assert (folder / "settings.fds").read_bytes() == settings.read_bytes()
    assert (folder / "backends.fds").read_bytes() == backends.read_bytes()
    assert (folder / "manifest.json").is_file()
    assert "TOP_SECRET" not in (folder / "manifest.json").read_text(encoding="utf-8")
    report = service.verify(summary.backup_id)
    assert report.status == "verified"
    assert [item.status for item in report.files] == ["verified", "verified"]
    assert service.compare(summary.backup_id).status == "unchanged"


def test_custom_override_filenames_are_opaque(rig, tmp_path):
    service, _, settings, backends = rig
    custom = tmp_path / "backend-selection.custom"
    backends.rename(custom)
    summary = service.create(service.preview(settings, custom))
    assert summary.status == "complete"
    assert service.verify(summary.backup_id).status == "verified"
    assert summary.files[1].path == str(custom)


def test_stale_files_record_and_tampered_preview_fail_before_archive(rig):
    service, record, settings, _ = rig
    preview = _preview(rig)
    settings.write_bytes(settings.read_bytes() + b"changed")
    with pytest.raises(BackupError, match="changed") as error:
        service.create(preview)
    assert "TOP_SECRET" not in str(error.value)
    assert not any(item.is_dir() for item in service.backup_dir.iterdir())
    preview = _preview(rig)
    record.write_text(record.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(BackupError, match="enrollment changed"):
        service.create(preview)
    preview = _preview(rig)
    preview.binding["endpoint"] = "http://127.0.0.1:9999"
    with pytest.raises(BackupError, match="changed or expired"):
        service.create(preview)


def test_selected_file_rules_reject_aliases_and_oversized(rig, tmp_path):
    service, _, settings, backends = rig
    with pytest.raises(BackupError, match="distinct"):
        service.preview(settings, settings)
    with pytest.raises(BackupError, match="absolute file"):
        service.preview("relative.fds", backends)
    alias = tmp_path / "alias.fds"
    os.link(settings, alias)
    with pytest.raises(BackupError, match="single regular"):
        service.preview(settings, backends)
    alias.unlink()
    with settings.open("wb") as stream:
        stream.truncate(16 * 1024 * 1024 + 1)
    with pytest.raises(BackupError, match="16 MiB"):
        service.preview(settings, backends)


def test_redirected_selected_source_is_rejected(rig, tmp_path):
    service, _, settings, backends = rig
    redirected = tmp_path / "redirected.custom"
    try:
        os.symlink(settings, redirected)
    except (OSError, NotImplementedError):
        pytest.skip("Creating file symlinks is unavailable on this host")
    with pytest.raises(BackupError, match="redirected"):
        service.preview(redirected, backends)


def test_cancelled_copy_keeps_visible_incomplete_archive(rig):
    service, _, settings, _ = rig
    reached = False

    def progress(role, done, total):
        nonlocal reached
        if role == "settings" and done:
            reached = True

    with pytest.raises(InterruptedError, match="cancelled"):
        service.create(_preview(rig), progress=progress, should_cancel=lambda: reached)
    rows = service.list_backups()
    assert len(rows) == 1 and rows[0].status == "incomplete"
    folder = service.safe_backup_path(rows[0].backup_id)
    assert not (folder / "manifest.json").exists()
    assert (folder / "intent.json").exists()
    assert service.verify(rows[0].backup_id).status == "incomplete"
    assert settings.read_bytes().startswith(b"\x00\xff")


def test_source_change_during_copy_never_publishes_manifest(rig):
    service, _, settings, _ = rig
    changed = False

    def progress(role, done, total):
        nonlocal changed
        if role == "settings" and done and not changed:
            changed = True
            settings.write_bytes(settings.read_bytes() + b"synthetic-change")

    with pytest.raises(BackupError, match="changed"):
        service.create(_preview(rig), progress=progress)
    rows = service.list_backups()
    assert changed and len(rows) == 1 and rows[0].status == "incomplete"
    assert not (service.safe_backup_path(rows[0].backup_id) / "manifest.json").exists()


def test_enrollment_change_during_copy_never_publishes_manifest(rig):
    service, record, _, _ = rig
    changed = False

    def progress(role, done, total):
        nonlocal changed
        if role == "settings" and done and not changed:
            changed = True
            record.write_text(record.read_text(encoding="utf-8") + " ", encoding="utf-8")

    with pytest.raises(BackupError, match="enrollment changed"):
        service.create(_preview(rig), progress=progress)
    rows = service.list_backups()
    assert changed and len(rows) == 1 and rows[0].status == "incomplete"
    assert not (service.safe_backup_path(rows[0].backup_id) / "manifest.json").exists()


def test_cancel_immediately_before_manifest_publish(rig, monkeypatch):
    service, _, _, _ = rig
    preview = _preview(rig)
    original_scan = backup_module._scan
    scanned = 0
    cancelled = False

    def count_scan(*args, **kwargs):
        nonlocal scanned, cancelled
        result = original_scan(*args, **kwargs)
        scanned += 1
        if scanned == 6:
            cancelled = True
        return result

    monkeypatch.setattr(backup_module, "_scan", count_scan)
    with pytest.raises(InterruptedError, match="cancelled"):
        service.create(preview, should_cancel=lambda: cancelled)
    rows = service.list_backups()
    assert scanned == 6 and rows[0].status == "incomplete"
    assert not (service.safe_backup_path(rows[0].backup_id) / "manifest.json").exists()


def test_copy_fault_and_destination_collision_preserve_existing_archive(rig, monkeypatch):
    service, _, _, _ = rig
    preview = _preview(rig)

    def fail_copy(*args, **kwargs):
        raise BackupError("Synthetic copy fault; archive incomplete.")

    monkeypatch.setattr(service, "_copy", fail_copy)
    with pytest.raises(BackupError, match="incomplete"):
        service.create(preview)
    first = service.list_backups()[0]
    assert first.status == "incomplete"
    folder = service.safe_backup_path(first.backup_id)
    original_intent = (folder / "intent.json").read_bytes()
    monkeypatch.setattr(backup_module, "uuid4", lambda: SimpleNamespace(hex=first.backup_id))
    with pytest.raises(BackupError, match="reserve"):
        service.create(_preview(rig))
    assert (folder / "intent.json").read_bytes() == original_intent


def test_offline_verify_reopen_disconnect_and_compare_binding(rig):
    service, record, settings, backends = rig
    summary = service.create(_preview(rig))
    record.unlink()
    restarted = SwarmConfigurationBackup(service.manager)
    assert restarted.list_backups()[0].status == "complete"
    assert restarted.verify(summary.backup_id).status == "verified"
    with pytest.raises(BackupError, match="Enroll"):
        restarted.compare(summary.backup_id)
    record.write_text(json.dumps({
        "schema_version": 1, "ownership": "adopted", "adopted_at": "different-adoption",
        "endpoint": "http://127.0.0.1:7801", "server_id": "different-server",
        "install_root": "synthetic-install", "model_root": "synthetic-model-root",
    }), encoding="utf-8")
    with pytest.raises(BackupError, match="differs"):
        restarted.compare(summary.backup_id)
    assert settings.exists() and backends.exists()


def test_compare_changed_missing_and_unavailable(rig, tmp_path):
    service, _, settings, backends = rig
    summary = service.create(_preview(rig))
    settings.write_bytes(b"different synthetic data")
    backends.unlink()
    report = service.compare(summary.backup_id)
    assert report.status == "changed"
    assert [item.status for item in report.files] == ["changed", "missing"]
    try:
        os.symlink(tmp_path / "missing", backends)
    except (OSError, NotImplementedError):
        return
    report = service.compare(summary.backup_id)
    assert report.status == "unavailable"
    assert report.files[1].status == "unavailable"


def test_compare_rejects_enrollment_change_during_source_read(rig):
    service, record, _, _ = rig
    summary = service.create(_preview(rig))
    progress_calls = 0

    def progress(role, done, total):
        nonlocal progress_calls
        progress_calls += 1
        if progress_calls == 3:
            record.write_text(record.read_text(encoding="utf-8") + " ", encoding="utf-8")

    with pytest.raises(BackupError, match="enrollment changed during comparison"):
        service.compare(summary.backup_id, progress=progress)
    assert progress_calls >= 3


def test_corrupt_archive_and_manifest_traversal_are_invalid(rig):
    service, _, _, _ = rig
    summary = service.create(_preview(rig))
    folder = service.safe_backup_path(summary.backup_id)
    (folder / "settings.fds").write_bytes(b"corrupt")
    assert service.verify(summary.backup_id).status == "invalid"
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["archive_names"]["settings"] = "../private.fds"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert service.list_backups()[0].status == "invalid"
    assert service.verify(summary.backup_id).status == "invalid"
    with pytest.raises(BackupError, match="identifier"):
        service.safe_backup_path("../escape")


def test_hardlinked_archive_copy_fails_verification(rig, tmp_path):
    service, _, _, _ = rig
    summary = service.create(_preview(rig))
    copy = service.safe_backup_path(summary.backup_id) / "settings.fds"
    os.link(copy, tmp_path / "archive-alias")
    report = service.verify(summary.backup_id)
    assert report.status == "invalid"
    assert report.files[0].status == "unavailable"


def test_exclusive_creator_lock_releases_after_other_attempt(rig):
    service, _, _, _ = rig
    preview = _preview(rig)
    competing = SwarmConfigurationBackup(service.manager)
    with service._exclusive():
        with pytest.raises(BackupError, match="Another configuration backup"):
            competing.create(preview)
    summary = service.create(preview)
    assert summary.status == "complete"


def test_capacity_and_archive_count_bounds(rig, monkeypatch):
    service, _, settings, backends = rig
    monkeypatch.setattr(backup_module.shutil, "disk_usage", lambda path: SimpleNamespace(free=0))
    with pytest.raises(BackupError, match="Insufficient"):
        service.preview(settings, backends)
    monkeypatch.undo()
    first = service.create(_preview(rig))
    monkeypatch.setattr(backup_module, "_MAX_ARCHIVES", 1)
    with pytest.raises(BackupError, match="256-entry"):
        service.create(_preview(rig))
    assert service.verify(first.backup_id).status == "verified"


def _recovery(rig, tmp_path):
    service, _record, _settings, _backends = rig
    saved = service.create(_preview(rig))
    parent = tmp_path / "chosen-recovery-parent"
    parent.mkdir()
    return service, saved.backup_id, parent / "selected-config-copy"


def test_recovery_copy_exact_opaque_bytes_reopens_offline_and_leaves_originals(rig, tmp_path):
    service, record, settings, backends = rig
    original = (settings.read_bytes(), backends.read_bytes())
    service, backup_id, destination = _recovery(rig, tmp_path)
    preview = service.preview_materialization(backup_id, destination)
    assert not destination.exists() and preview.total_bytes == sum(map(len, original))
    assert tuple(item.role for item in preview.files) == ("settings", "backends")
    assert "TOP_SECRET" not in repr(preview)
    report = service.materialize(preview)
    assert report.status == "verified" and all(item.status == "verified" for item in report.files)
    assert (destination / "settings.fds").read_bytes() == original[0]
    assert (destination / "backends.fds").read_bytes() == original[1]
    assert (destination / "recovery-intent.json").is_file()
    assert (destination / "recovery-manifest.json").is_file()
    assert "TOP_SECRET" not in (destination / "recovery-manifest.json").read_text(encoding="utf-8")
    record.unlink()
    restarted = SwarmConfigurationBackup(service.manager)
    assert restarted.verify_materialization(backup_id, destination).status == "verified"
    assert (settings.read_bytes(), backends.read_bytes()) == original


def test_recovery_copy_stale_tampered_foreign_preview_and_parent_change(rig, tmp_path):
    service, backup_id, destination = _recovery(rig, tmp_path)
    preview = service.preview_materialization(backup_id, destination)
    tampered = replace(preview, total_bytes=preview.total_bytes + 1)
    with pytest.raises(BackupError, match="preview changed"):
        service.materialize(tampered)
    assert not destination.exists()
    preview = service.preview_materialization(backup_id, destination)
    foreign = SwarmConfigurationBackup(service.manager)
    with pytest.raises(BackupError, match="preview changed"):
        foreign.materialize(preview)
    assert not destination.exists()
    # A reviewed parent identity is invalidated even when the destination stays absent.
    (destination.parent / "new-sibling").write_bytes(b"synthetic")
    with pytest.raises(BackupError, match="changed"):
        service.materialize(preview)
    assert not destination.exists()
    preview = service.preview_materialization(backup_id, destination)
    (service.safe_backup_path(backup_id) / "settings.fds").write_bytes(b"archive changed")
    with pytest.raises(BackupError, match="Verify"):
        service.materialize(preview)
    assert not destination.exists()


def test_recovery_copy_refuses_collision_protected_paths_and_redirects(rig, tmp_path, monkeypatch):
    service, backup_id, destination = _recovery(rig, tmp_path)
    reviewed = service.preview_materialization(backup_id, destination)
    destination.mkdir()
    (destination / "preserve.txt").write_bytes(b"untouched")
    with pytest.raises(BackupError, match="already exists"):
        service.materialize(reviewed)
    with pytest.raises(BackupError, match="already exists"):
        service.preview_materialization(backup_id, destination)
    assert (destination / "preserve.txt").read_bytes() == b"untouched"
    with pytest.raises(BackupError, match="outside"):
        service.preview_materialization(backup_id, service.backup_dir / "unsafe-copy")
    source = rig[2]
    with pytest.raises(BackupError):
        service.preview_materialization(backup_id, source)
    with pytest.raises(BackupError, match="absolute"):
        service.preview_materialization(backup_id, "relative-copy")
    with pytest.raises(BackupError, match="unsupported component"):
        service.preview_materialization(backup_id, destination.parent / "CON")
    with pytest.raises(BackupError, match="unsupported component"):
        service.preview_materialization(backup_id, destination.parent / "copy:alternate")
    with pytest.raises(BackupError, match="unsupported component"):
        service.preview_materialization(backup_id, destination.parent / "trailing.")
    with pytest.raises(BackupError, match="absolute local"):
        service.preview_materialization(backup_id, Path(r"\\synthetic-host\share\copy"))
    if os.name == "nt":
        with monkeypatch.context() as patch:
            patch.setattr(backup_module, "_drive_type", lambda _anchor: 4)
            with pytest.raises(BackupError, match="local writable drive"):
                service.preview_materialization(backup_id, destination.parent / "network-copy")
    link = tmp_path / "redirected-parent"
    try:
        os.symlink(destination.parent, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        return
    with pytest.raises(BackupError, match="absolute local|redirected|ordinary"):
        service.preview_materialization(backup_id, link / "copy")


def test_recovery_copy_cancel_and_fault_leave_incomplete_intent(rig, tmp_path, monkeypatch):
    service, backup_id, destination = _recovery(rig, tmp_path)
    reached = False
    def progress(role, done, total):
        nonlocal reached
        if role == "settings" and done and (destination / "recovery-intent.json").is_file():
            reached = True
    with pytest.raises(InterruptedError, match="cancelled"):
        service.materialize(service.preview_materialization(backup_id, destination),
                            progress=progress, should_cancel=lambda: reached)
    assert reached and (destination / "recovery-intent.json").is_file()
    assert not (destination / "recovery-manifest.json").exists()
    assert service.verify_materialization(backup_id, destination).status == "incomplete"
    other = destination.parent / "fault-copy"
    preview = service.preview_materialization(backup_id, other)
    monkeypatch.setattr(service, "_copy", lambda *_args, **_kwargs: (_ for _ in ()).throw(BackupError("Synthetic copy failed")))
    with pytest.raises(BackupError, match="Synthetic copy failed"):
        service.materialize(preview)
    assert (other / "recovery-intent.json").is_file()
    assert service.verify_materialization(backup_id, other).status == "incomplete"


def test_recovery_copy_detects_archive_mutation_and_changed_destination(rig, tmp_path):
    service, backup_id, destination = _recovery(rig, tmp_path)
    archive = service.safe_backup_path(backup_id) / "settings.fds"
    changed = False
    def progress(role, done, total):
        nonlocal changed
        if role == "settings" and done and not changed:
            changed = True
            archive.write_bytes(archive.read_bytes() + b"changed")
    with pytest.raises(BackupError, match="changed|Verify"):
        service.materialize(service.preview_materialization(backup_id, destination), progress=progress)
    assert changed and not (destination / "recovery-manifest.json").exists()
    # A second, intact archive proves post-publication mutation is detectable.
    second = service.create(service.preview(rig[2], rig[3]))
    other = destination.parent / "intact-copy"
    assert service.materialize(service.preview_materialization(second.backup_id, other)).status == "verified"
    (other / "settings.fds").write_bytes(b"tampered opaque copy")
    report = service.verify_materialization(second.backup_id, other)
    assert report.status == "invalid" and report.files[0].status == "changed"
    os.link(other / "backends.fds", destination.parent / "alias")
    report = service.verify_materialization(second.backup_id, other)
    assert report.status == "invalid" and report.files[1].status == "unavailable"


def test_recovery_copy_verifier_rechecks_archive_after_destination_scan(rig, tmp_path):
    service, backup_id, destination = _recovery(rig, tmp_path)
    assert service.materialize(service.preview_materialization(backup_id, destination)).status == "verified"
    archive = service.safe_backup_path(backup_id) / "settings.fds"
    changed = False
    def progress(role, done, total):
        nonlocal changed
        if role == "settings" and done and not changed:
            changed = True
            archive.write_bytes(archive.read_bytes() + b"synthetic archive change")
    report = service.verify_materialization(backup_id, destination, progress=progress)
    assert changed and report.status == "invalid"


def test_recovery_copy_cancellation_before_final_manifest_keeps_intent(rig, tmp_path, monkeypatch):
    service, backup_id, destination = _recovery(rig, tmp_path)
    preview = service.preview_materialization(backup_id, destination)
    original_read = backup_module._read_recovery_json
    cancel = False
    def read_marker(path):
        nonlocal cancel
        result = original_read(path)
        if path.name.startswith('.recovery-manifest.json.'):
            cancel = True
        return result
    monkeypatch.setattr(backup_module, '_read_recovery_json', read_marker)
    with pytest.raises(InterruptedError, match="cancelled"):
        service.materialize(preview, should_cancel=lambda: cancel)
    assert (destination / "recovery-intent.json").is_file()
    assert not (destination / "recovery-manifest.json").exists()
    assert service.verify_materialization(backup_id, destination).status == "incomplete"


def test_recovery_copy_capacity_preflight_is_read_only(rig, tmp_path, monkeypatch):
    service, backup_id, destination = _recovery(rig, tmp_path)
    monkeypatch.setattr(backup_module.shutil, "disk_usage", lambda _path: SimpleNamespace(free=0))
    with pytest.raises(BackupError, match="Insufficient"):
        service.preview_materialization(backup_id, destination)
    assert not destination.exists()
