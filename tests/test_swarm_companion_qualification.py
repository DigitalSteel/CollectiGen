"""Pinned producer and canonical durable detached workflow, synthetic by default."""
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import swarm_companion_qualification as q
from core import swarm_configuration_backup as backup
from core.swarm_companion_installation import FILES, MANIFEST, PackageError, SwarmCompanionInstallation


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def qualified_rig(tmp_path, monkeypatch):
    # Synthetic pins are test policy only. The production constructor takes no
    # pin/manifest/verifier arguments and uses the reviewed source constants.
    monkeypatch.setattr(q, "_ROOT", tmp_path)
    provider = q.PinnedCompanionQualification()
    paths = provider.artifacts()
    for index, path in enumerate(paths.values()):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"synthetic artifact" + bytes([index]))
    hashes = tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in paths.values())
    monkeypatch.setattr(q, "_HASHES", hashes)
    preparation = {"schema": 1, "status": "compiled-not-executed", "companion": {"sha256": hashes[3]},
                   "host": [{"name": "SwarmUI.dll", "sha256": q._HOST}],
                   "sources": [{"name": name, "sha256": digest} for name, digest in zip(FILES[:2], hashes[:2])]}
    result = {"status": "passed", "requests": 12, "checks": 45, "processId": 123,
              "realDispatch": True, "normalLoaderQualified": False, "installed": False}
    preparation_hash = write_json(tmp_path / q._PROOFS[0][0], preparation)
    result_hash = write_json(tmp_path / q._PROOFS[2][0], result)
    outcome = {"status": "passed", "approved_runs": 1, "execution_mode": "ExecuteReviewed",
               "owned_process_exit_code": 0, "owned_process_exit_observed": True,
               "source_hashes_unchanged": True, "existing_runtime_contacted": False,
               "preparation_sha256": preparation_hash, "result_sha256": result_hash,
               "owned_process_id": 123, "requests": 12, "checks": 45,
               "normal_loader_qualified": False, "installed": False}
    outcome_hash = write_json(tmp_path / q._PROOFS[1][0], outcome)
    monkeypatch.setattr(q, "_PROOFS", tuple((row[0], pin) for row, pin in
                                         zip(q._PROOFS, (preparation_hash, outcome_hash, result_hash))))
    record = tmp_path / "profile" / "swarm_runtime.json"
    write_json(record, {"schema_version": 1, "ownership": "adopted", "adopted_at": "synthetic",
        "endpoint": "http://127.0.0.1:7801", "server_id": "synthetic", "install_root": str(tmp_path / "host")})
    manager = SimpleNamespace(record_path=record)
    destination = tmp_path / "packages"
    destination.mkdir()
    return SimpleNamespace(root=tmp_path, provider=provider, paths=paths, manager=manager,
        target=destination / "new", service=SwarmCompanionInstallation.for_manager(manager))


def scan(rig):
    return tuple(backup._scan(name, path) for name, path in rig.paths.items())


def create(rig, target=None):
    return rig.service.materialize(rig.service.preview_qualified(target or rig.target))


def test_real_pinned_service_to_restart_and_disconnected_recovery(qualified_rig):
    rig = qualified_rig
    preview = rig.service.preview_qualified(rig.target)
    evidence = preview.qualification
    assert set(n for n, _ in evidence.qualified_artifact_hashes) == set(FILES) - {FILES[2]}
    assert [n for n, _ in evidence.reviewed_support_hashes] == [FILES[2]]
    assert not evidence.normal_loader_qualified and not evidence.install_supported
    assert not rig.service._archive.backup_dir.exists()
    receipt = rig.service.materialize(preview)
    rig.manager.record_path.unlink()  # canonical disconnect removes just this record
    for path in rig.paths.values():
        path.unlink()
    for path, _ in q._PROOFS:
        (rig.root / path).unlink()
    reopened = SwarmCompanionInstallation.for_manager(rig.manager)
    assert reopened.verify(rig.target).state == "verified-bytes"
    assert set(reopened.preview_recovery(rig.target).recovery_candidates) == set(FILES)
    assert reopened._archive.companion_receipt(receipt.package_id) == receipt
    assert reopened._archive.list_backups() == ()
    # Re-adoption/reconnection cannot erase independent recovery evidence.
    write_json(rig.manager.record_path, {"unrelated": "new enrollment"})
    assert reopened.preview_recovery(rig.target).empty_directory_candidate


@pytest.mark.parametrize("kind", ["proof", "candidate", "source", "project", "proof_replaced"])
def test_absent_changed_or_forged_candidate_proof_is_unavailable(qualified_rig, kind):
    rig = qualified_rig
    if kind in {"proof", "proof_replaced"}:
        path = rig.root / q._PROOFS[1][0]
    else:
        path = rig.paths[FILES[{"candidate": 3, "source": 0, "project": 2}[kind]]]
    if kind == "proof_replaced":
        value = json.loads(path.read_text())
        value["checks"] = 900
        path.write_text(json.dumps(value))
    else:
        path.unlink()
    with pytest.raises(PackageError):
        rig.service.preview_qualified(rig.target)
    assert not rig.target.exists()


def test_manifest_hash_claim_cannot_replace_pin(qualified_rig):
    rig = qualified_rig
    path = rig.paths[FILES[-1]]
    path.write_bytes(b"unreviewed dll")
    preparation = rig.root / q._PROOFS[0][0]
    value = json.loads(preparation.read_text())
    value["companion"]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    write_json(preparation, value)
    with pytest.raises(PackageError, match="unavailable"):
        rig.provider.verify(scan(rig))


def test_support_file_cannot_claim_dispatch_or_loader_qualification(qualified_rig):
    rig = qualified_rig
    preview = rig.service.preview_qualified(rig.target)
    with pytest.raises(PackageError, match="expired"):
        rig.service.materialize(replace(preview, qualification=replace(preview.qualification, normal_loader_qualified=True)))
    create(rig)
    path = rig.target / MANIFEST
    value = json.loads(path.read_text())
    value["qualification"]["qualified_artifact_hashes"] = value["qualification"]["artifact_hashes"]
    write_json(path, value)
    with pytest.raises(PackageError, match="unsupported"):
        rig.service.verify(rig.target)


def test_repository_project_declares_framework_and_matches_reviewed_support_pin():
    from tools.prepare_swarm_companion_loader import validate_project

    path = Path(__file__).resolve().parents[1] / q._SOURCE / FILES[2]
    raw = path.read_bytes()  # repository project only; no retained proof or host read
    validate_project(raw)
    assert hashlib.sha256(raw).hexdigest() == q._HASHES[2]


def test_new_support_pin_preserves_old_package_reopen_and_execution_evidence(qualified_rig, monkeypatch):
    rig = qualified_rig
    receipt = create(rig)
    old_project = rig.paths[FILES[2]].read_bytes()
    old_hashes = q._HASHES
    old_proofs = q._PROOFS
    rig.paths[FILES[2]].write_bytes(b"new reviewed project with explicit framework")
    new_support = hashlib.sha256(rig.paths[FILES[2]].read_bytes()).hexdigest()
    monkeypatch.setattr(q, "_HASHES", (*old_hashes[:2], new_support, old_hashes[3]))

    fresh = SwarmCompanionInstallation.for_manager(rig.manager)
    preview = fresh.preview_qualified(rig.target.with_name("new-support"))
    assert preview.qualification.reviewed_support_hashes == ((FILES[2], new_support),)
    assert preview.qualification.qualified_artifact_hashes == tuple(
        (name, digest) for name, digest in zip(FILES, old_hashes) if name != FILES[2])
    assert q._PROOFS == old_proofs
    assert not preview.qualification.normal_loader_qualified
    assert not preview.qualification.install_supported
    assert fresh.verify(rig.target).state == "verified-bytes"
    assert set(fresh.preview_recovery(rig.target).recovery_candidates) == set(FILES)
    assert fresh._archive.companion_receipt(receipt.package_id) == receipt
    assert (rig.target / FILES[2]).read_bytes() == old_project
    new_receipt = fresh.materialize(preview)
    reopened = SwarmCompanionInstallation.for_manager(rig.manager)
    assert reopened.verify(Path(new_receipt.directory)).state == "verified-bytes"
    assert (Path(new_receipt.directory) / FILES[2]).read_bytes() == rig.paths[FILES[2]].read_bytes()
    assert reopened.verify(rig.target).state == "verified-bytes"


@pytest.mark.parametrize("kind", ["missing", "corrupt", "schema", "hardlink"])
def test_missing_or_damaged_receipt_never_recreated_from_package(qualified_rig, kind):
    rig = qualified_rig
    receipt = create(rig)
    path = rig.service._archive.backup_dir / backup._COMPANION_RECEIPTS
    if kind == "missing":
        path.unlink()
    elif kind == "corrupt":
        path.write_bytes(b"broken")
    elif kind == "schema":
        write_json(path, {"schema": 1, "kind": "package-claims", "receipts": []})
    else:
        os.link(path, path.with_name("untrusted-link"))
    reopened = SwarmCompanionInstallation.for_manager(rig.manager)
    assert reopened.verify(rig.target).state == "verified-bytes"
    if kind == "missing":
        assert not reopened.preview_recovery(rig.target).recovery_candidates
        assert not path.exists()
    else:
        with pytest.raises(PackageError):
            reopened.preview_recovery(rig.target)
        assert any(row.status == "invalid" for row in reopened._archive.list_backups())
    assert receipt.package_id not in reopened._receipts


def test_receipt_write_failure_retains_package_without_memory_authority(qualified_rig, monkeypatch):
    rig = qualified_rig

    def fail(_):
        raise PackageError("synthetic write failure")

    monkeypatch.setattr(rig.service._archive, "record_companion_receipt", fail)
    with pytest.raises(PackageError, match="receipt was not confirmed"):
        create(rig)
    assert rig.service.verify(rig.target).state == "verified-bytes"
    assert not rig.service._receipts
    assert not rig.service.preview_recovery(rig.target).recovery_candidates


def test_receipts_append_without_replacing_previous_package_authority(qualified_rig):
    rig = qualified_rig
    first = create(rig)
    second_target = rig.target.with_name("second")
    second = create(rig, second_target)
    reopened = SwarmCompanionInstallation.for_manager(rig.manager)
    assert reopened._archive.companion_receipt(first.package_id) == first
    assert reopened._archive.companion_receipt(second.package_id) == second
    assert reopened.preview_recovery(rig.target).empty_directory_candidate
    assert reopened.preview_recovery(second_target).empty_directory_candidate
    with pytest.raises(PackageError, match="already exists"):
        reopened._archive.record_companion_receipt(first)


def test_canonical_archive_lock_excludes_an_independent_receipt_writer(qualified_rig):
    rig = qualified_rig
    receipt = create(rig)
    independent = backup.SwarmConfigurationBackup(rig.manager)
    before = (independent.backup_dir / backup._COMPANION_RECEIPTS).read_bytes()
    with rig.service._archive._exclusive():
        with pytest.raises(PackageError, match="Another configuration backup"):
            independent.record_companion_receipt(receipt)
    assert (independent.backup_dir / backup._COMPANION_RECEIPTS).read_bytes() == before


def test_changed_receipt_during_append_is_preserved(qualified_rig, monkeypatch):
    rig = qualified_rig
    create(rig)
    original = backup._publish_recovery_json
    marker = rig.service._archive.backup_dir / backup._COMPANION_RECEIPTS

    def concurrent_change(folder, name, value, **kwargs):
        original(folder, name, value, **kwargs)
        if name.startswith(".companion-receipts."):
            marker.write_bytes(b"other writer")

    monkeypatch.setattr(backup, "_publish_recovery_json", concurrent_change)
    second = rig.target.with_name("second")
    with pytest.raises(PackageError, match="receipt was not confirmed"):
        create(rig, second)
    assert marker.read_bytes() == b"other writer"
    assert rig.service.verify(second).state == "verified-bytes"
    with pytest.raises(PackageError):
        rig.service.preview_recovery(second)


def test_moved_package_cannot_gain_receipt_after_creation(qualified_rig):
    rig = qualified_rig
    receipt = create(rig)
    destination = rig.target.with_name("moved")
    rig.target.rename(destination)
    assert not SwarmCompanionInstallation.for_manager(rig.manager).preview_recovery(destination).recovery_candidates
    with pytest.raises(PackageError):
        rig.service._archive.record_companion_receipt(replace(receipt, package_id="a" * 32))


def test_receipt_replay_into_another_directory_is_rejected(qualified_rig):
    import shutil
    rig = qualified_rig
    create(rig)
    other = rig.target.with_name("copy")
    shutil.copytree(rig.target, other)
    assert not rig.service.preview_recovery(other).recovery_candidates


def test_unrelated_reserved_filename_not_hidden_and_private_destination_rejected(qualified_rig):
    rig = qualified_rig
    archive = rig.service._archive
    archive.backup_dir.mkdir()
    fake = archive.backup_dir / (backup._COMPANION_RECEIPTS + ".extra")
    fake.write_text("{}")
    assert archive.list_backups()[0].status == "invalid"
    with pytest.raises(PackageError, match="private recovery archive"):
        rig.service.preview_qualified(archive.backup_dir / "new")


def test_receipt_capacity_blocks_new_package_before_creation(qualified_rig, monkeypatch):
    rig = qualified_rig
    create(rig)
    monkeypatch.setattr(backup, "_MAX_COMPANION_RECEIPTS", 1)
    target = rig.target.with_name("second")
    with pytest.raises(PackageError, match="limit"):
        rig.service.preview_qualified(target)
    assert not target.exists()


def test_partial_package_recovery_with_canonical_lookup_is_read_only(qualified_rig):
    rig = qualified_rig
    preview = rig.service.preview_qualified(rig.target)
    stop = False

    def progress(*_):
        nonlocal stop
        stop = True

    with pytest.raises(InterruptedError):
        rig.service.materialize(preview, progress=progress, should_cancel=lambda: stop)
    assert not rig.service.preview_recovery(rig.target).recovery_candidates


@pytest.mark.skipif(os.environ.get("COLLECTIGEN_APPROVED_COMPANION_PROOF_CHECK") != "1",
                    reason="Separately authorized retained candidate read-only qualification check")
def test_exact_approved_retained_candidate_read_only():
    provider = q.PinnedCompanionQualification()
    files = tuple(backup._scan(name, path) for name, path in provider.artifacts().items())
    result = provider.verify(files)
    assert result.level == "isolated-dispatch"
    assert len(result.qualified_artifact_hashes) == 3
    assert len(result.reviewed_support_hashes) == 1
    assert result.normal_loader_qualified is False and result.install_supported is False
