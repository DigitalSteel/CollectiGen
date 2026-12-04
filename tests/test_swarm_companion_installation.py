"""Detached companion workflow: synthetic roots, no runtime or network access."""
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import swarm_companion_installation as module
from core.swarm_companion_installation import (
    FILES, INTENT, MANIFEST, PackageError, QualificationEvidence, SwarmCompanionInstallation,
)


class Verifier:
    evidence = "b" * 64

    def verify(self, files):
        hashes = tuple((f.role, f.sha256) for f in files)
        return QualificationEvidence(hashes, "a" * 64, self.evidence,
            qualified_artifact_hashes=tuple(row for row in hashes if row[0] != FILES[2]),
            reviewed_support_hashes=(hashes[2],))


@pytest.fixture
def rig(tmp_path):
    source = tmp_path / "artifacts"
    source.mkdir()
    artifacts = {name: source / name for name in FILES}
    for index, path in enumerate(artifacts.values()):
        path.write_bytes(b"synthetic\x00\xff" + bytes([index]))
    record = tmp_path / "enrollment.json"
    record.write_text(json.dumps({
        "schema_version": 1, "endpoint": "http://127.0.0.1:7801", "server_id": "synthetic-server",
        "adopted_at": "synthetic", "install_root": str(tmp_path / "host"),
        "model_root": str(tmp_path / "models"), "output_root": str(tmp_path / "outputs"),
    }), encoding="utf-8")
    parent = tmp_path / "packages"
    parent.mkdir()
    verifier = Verifier()
    service = SwarmCompanionInstallation(record, verifier=verifier)
    return SimpleNamespace(service=service, record=record, artifacts=artifacts,
                           target=parent / "new", verifier=verifier)


def create(rig):
    return rig.service.materialize(rig.service.preview(rig.artifacts, rig.target))


def test_complete_reopen_and_independently_anchored_recovery(rig):
    preview = rig.service.preview(rig.artifacts, rig.target)
    assert not rig.target.exists()
    receipt = rig.service.materialize(preview)
    before = {p.name: p.read_bytes() for p in rig.target.iterdir()}
    for name, path in rig.artifacts.items():
        assert before[name] == path.read_bytes()
        path.unlink()
    rig.record.unlink()
    reopened = SwarmCompanionInstallation()
    assert reopened.verify(rig.target).state == "verified-bytes"
    assert not reopened.preview_recovery(rig.target).recovery_candidates
    trusted = SwarmCompanionInstallation(receipt_lookup=lambda _: receipt)
    recovery = trusted.preview_recovery(rig.target)
    assert set(recovery.recovery_candidates) == set(FILES)
    assert recovery.empty_directory_candidate
    assert not recovery.execution_supported
    assert {p.name: p.read_bytes() for p in rig.target.iterdir()} == before


def test_default_and_dictionary_claims_cannot_attest(rig):
    with pytest.raises(PackageError, match="qualification"):
        SwarmCompanionInstallation(rig.record).preview(rig.artifacts, rig.target)
    rig.verifier.verify = lambda _: {"level": "isolated-dispatch"}
    with pytest.raises(PackageError, match="qualification"):
        rig.service.preview(rig.artifacts, rig.target)
    assert not rig.target.exists()


def test_json_receipt_is_not_independent_ownership(rig):
    receipt = create(rig)
    reopened = SwarmCompanionInstallation(receipt_lookup=lambda _: asdict(receipt))
    assert not reopened.preview_recovery(rig.target).recovery_candidates


@pytest.mark.parametrize("field", ["destination", "qualification", "enrollment", "fingerprint"])
def test_forged_and_consumed_previews_rejected(rig, field):
    preview = rig.service.preview(rig.artifacts, rig.target)
    values = {"destination": str(rig.target.with_name("other")),
              "qualification": replace(preview.qualification, evidence_sha256="c" * 64),
              "enrollment": replace(preview.enrollment, sha256="c" * 64), "fingerprint": "c" * 64}
    with pytest.raises(PackageError, match="changed or expired"):
        rig.service.materialize(replace(preview, **{field: values[field]}))
    with pytest.raises(PackageError, match="changed or expired"):
        rig.service.materialize(preview)
    assert not rig.target.exists()


def test_cross_session_and_replay_rejected(rig):
    preview = rig.service.preview(rig.artifacts, rig.target)
    with pytest.raises(PackageError, match="expired"):
        SwarmCompanionInstallation(rig.record, verifier=rig.verifier).materialize(preview)
    rig.service.materialize(preview)
    with pytest.raises(PackageError, match="expired"):
        rig.service.materialize(preview)


@pytest.mark.parametrize("change", ["source", "enrollment", "qualification", "source_replace", "parent_replace"])
def test_stale_authority_rejected_before_destination(rig, change):
    preview = rig.service.preview(rig.artifacts, rig.target)
    source = rig.artifacts[FILES[0]]
    if change == "qualification":
        rig.verifier.evidence = "c" * 64
    elif change == "parent_replace":
        old = source.parent.with_name("old")
        source.parent.rename(old)
        source.parent.mkdir()
        for name in FILES:
            (source.parent / name).write_bytes((old / name).read_bytes())
    elif change == "source_replace":
        replacement = source.with_suffix(".replacement")
        replacement.write_bytes(source.read_bytes())
        os.replace(replacement, source)
    else:
        path = source if change == "source" else rig.record
        path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(PackageError):
        rig.service.materialize(preview)
    assert not rig.target.exists()


@pytest.mark.parametrize("kind", ["file", "directory"])
def test_collision_never_overwritten(rig, kind):
    preview = rig.service.preview(rig.artifacts, rig.target)
    if kind == "file":
        rig.target.write_bytes(b"user-owned")
    else:
        rig.target.mkdir()
        (rig.target / "mine").write_bytes(b"user-owned")
    with pytest.raises(PackageError):
        rig.service.materialize(preview)
    assert (rig.target if kind == "file" else rig.target / "mine").read_bytes() == b"user-owned"


@pytest.mark.parametrize("key", ["install_root", "model_root", "output_root"])
def test_protected_root_rejected(rig, key):
    root = Path(json.loads(rig.record.read_text())[key])
    root.mkdir()
    with pytest.raises(PackageError, match="outside"):
        rig.service.preview(rig.artifacts, root / "new")


def test_source_folder_destination_rejected(rig):
    with pytest.raises(PackageError, match="artifact folders"):
        rig.service.preview(rig.artifacts, rig.artifacts[FILES[0]].parent / "package")


@pytest.mark.parametrize("kind", ["hardlink", "symlink"])
def test_source_links_rejected(rig, kind):
    source = rig.artifacts[FILES[0]]
    other = source.with_suffix(".actual")
    source.rename(other)
    try:
        os.link(other, source) if kind == "hardlink" else source.symlink_to(other)
    except OSError as exc:
        pytest.skip(f"Synthetic link creation unavailable: {exc}")
    with pytest.raises(PackageError):
        rig.service.preview(rig.artifacts, rig.target)


def test_cancel_before_and_during_copy_preserves_partial(rig):
    with pytest.raises(InterruptedError):
        rig.service.preview(rig.artifacts, rig.target, should_cancel=lambda: True)
    preview = rig.service.preview(rig.artifacts, rig.target)
    cancelled = False

    def progress(*_):
        nonlocal cancelled
        cancelled = True

    with pytest.raises(InterruptedError):
        rig.service.materialize(preview, progress=progress, should_cancel=lambda: cancelled)
    assert (rig.target / INTENT).exists()
    assert not (rig.target / MANIFEST).exists()
    before = {p.name: p.read_bytes() for p in rig.target.iterdir()}
    assert rig.service.verify(rig.target).state == "incomplete"
    assert not rig.service.preview_recovery(rig.target).recovery_candidates
    assert {p.name: p.read_bytes() for p in rig.target.iterdir()} == before


def test_copy_collision_preserves_other_writer(rig):
    preview = rig.service.preview(rig.artifacts, rig.target)

    def progress(role, *_):
        if role == FILES[0]:
            (rig.target / FILES[0]).write_bytes(b"other-writer")

    with pytest.raises(PackageError):
        rig.service.materialize(preview, progress=progress)
    assert (rig.target / FILES[0]).read_bytes() == b"other-writer"
    assert not (rig.target / MANIFEST).exists()


@pytest.mark.parametrize("stage", ["preview", "materialize"])
def test_low_space_rejected(rig, monkeypatch, stage):
    preview = rig.service.preview(rig.artifacts, rig.target) if stage == "materialize" else None
    monkeypatch.setattr(module.safe.shutil, "disk_usage", lambda _: SimpleNamespace(free=0))
    with pytest.raises(PackageError):
        rig.service.materialize(preview) if preview else rig.service.preview(rig.artifacts, rig.target)
    assert not rig.target.exists()


def test_total_bound_checked_before_artifact_hashing(rig, monkeypatch):
    for path in rig.artifacts.values():
        with path.open("wb") as stream:
            stream.truncate(9 * 1024 * 1024)
    scan = module.safe._scan

    def bounded(role, path, **kwargs):
        assert role == "enrollment", "oversized artifact set must not be hashed"
        return scan(role, path, **kwargs)

    monkeypatch.setattr(module.safe, "_scan", bounded)
    with pytest.raises(PackageError, match="budget"):
        rig.service.preview(rig.artifacts, rig.target)


def test_modified_unknown_and_missing_payloads_are_retained(rig):
    create(rig)
    (rig.target / FILES[0]).write_bytes(b"modified")
    (rig.target / FILES[1]).unlink()
    extra = rig.target / "user-directory"
    extra.mkdir()
    (extra / "private.bin").write_bytes(b"do-not-read")
    report = rig.service.verify(rig.target)
    assert report.state == "needs-review"
    assert "retain-unknown" in {r.state for r in report.files}
    recovery = rig.service.preview_recovery(rig.target)
    assert set(recovery.recovery_candidates) == set(FILES[2:])
    assert not recovery.empty_directory_candidate
    assert (rig.target / FILES[0]).read_bytes() == b"modified"
    assert (extra / "private.bin").read_bytes() == b"do-not-read"


@pytest.mark.parametrize("marker", [INTENT, MANIFEST])
def test_missing_markers_have_controlled_outcomes(rig, marker):
    create(rig)
    (rig.target / marker).unlink()
    if marker == MANIFEST:
        assert rig.service.verify(rig.target).state == "incomplete"
        assert not rig.service.preview_recovery(rig.target).recovery_candidates
    else:
        with pytest.raises(PackageError):
            rig.service.preview_recovery(rig.target)


def test_missing_enrollment_is_controlled(rig):
    rig.record.unlink()
    with pytest.raises(PackageError, match="missing"):
        rig.service.preview(rig.artifacts, rig.target)


@pytest.mark.parametrize("field,value", [("schema_version", True), ("model_root", 123), ("server_id", "")])
def test_invalid_enrollment_is_controlled(rig, field, value):
    record = json.loads(rig.record.read_text())
    record[field] = value
    rig.record.write_text(json.dumps(record))
    with pytest.raises(PackageError):
        rig.service.preview(rig.artifacts, rig.target)


def test_marker_changes_during_verify_are_rejected(rig, monkeypatch):
    create(rig)
    scan = module.safe._scan

    def changing(role, path, **kwargs):
        result = scan(role, path, **kwargs)
        if role == FILES[-1]:
            marker = rig.target / INTENT
            marker.write_bytes(marker.read_bytes() + b" ")
        return result

    monkeypatch.setattr(module.safe, "_scan", changing)
    with pytest.raises(PackageError, match="changed"):
        rig.service.verify(rig.target)


def test_replaced_marker_does_not_confer_ownership(rig):
    create(rig)
    marker = rig.target / MANIFEST
    other = rig.target / "replacement"
    other.write_bytes(marker.read_bytes())
    os.replace(other, marker)
    assert rig.service.verify(rig.target).state == "verified-bytes"
    assert not rig.service.preview_recovery(rig.target).recovery_candidates


def test_entry_limit_and_untrusted_manifest_path(rig):
    create(rig)
    marker = rig.target / MANIFEST
    data = json.loads(marker.read_text())
    data["files"][0]["name"] = "../outside.dll"
    marker.write_text(json.dumps(data))
    with pytest.raises(PackageError, match="identity"):
        rig.service.verify(rig.target)
    for index in range(module.MAX_ENTRIES):
        (rig.target / f"unknown-{index}").touch()
    with pytest.raises(PackageError, match="entry limit"):
        rig.service.verify(rig.target)


@pytest.mark.parametrize("change", ["level_type", "nested", "intent_mismatch"])
def test_malformed_provenance_is_controlled(rig, change):
    create(rig)
    marker = rig.target / MANIFEST
    data = json.loads(marker.read_text())
    if change == "nested":
        marker.write_text("[" * 1500 + "0" + "]" * 1500)
    elif change == "level_type":
        data["qualification"]["level"] = []
        marker.write_text(json.dumps(data))
    else:
        (rig.target / INTENT).write_text("{}")
    with pytest.raises(PackageError):
        rig.service.preview_recovery(rig.target)


def test_source_change_after_copy_blocks_completion(rig, monkeypatch):
    preview = rig.service.preview(rig.artifacts, rig.target)
    copy = module.safe.SwarmConfigurationBackup._copy

    def change_after_copy(self, source, target, **kwargs):
        copy(self, source, target, **kwargs)
        if source.role == FILES[-1]:
            first = rig.artifacts[FILES[0]]
            stamp = first.stat()
            first.write_bytes(b"x" * stamp.st_size)
            os.utime(first, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))

    monkeypatch.setattr(module.safe.SwarmConfigurationBackup, "_copy", change_after_copy)
    with pytest.raises(PackageError):
        rig.service.materialize(preview)
    assert not (rig.target / MANIFEST).exists()


def test_payload_change_before_receipt_prevents_ownership(rig, monkeypatch):
    verify = rig.service.verify

    def change_after_verify(*args, **kwargs):
        report = verify(*args, **kwargs)
        (rig.target / FILES[0]).write_bytes(b"unexpected")
        return report

    monkeypatch.setattr(rig.service, "verify", change_after_verify)
    with pytest.raises(PackageError, match="receipt"):
        create(rig)
    assert not rig.service._receipts
    assert not SwarmCompanionInstallation().preview_recovery(rig.target).recovery_candidates


def test_recovery_rejects_change_during_owned_file_scan(rig, monkeypatch):
    create(rig)
    scan = module.safe._scan
    seen_last = 0

    def changing(role, path, **kwargs):
        nonlocal seen_last
        result = scan(role, path, **kwargs)
        if role == FILES[-1]:
            seen_last += 1
            if seen_last == 2:  # verification then recovery scan
                first = rig.target / FILES[0]
                first.write_bytes(first.read_bytes() + b"changed")
        return result

    monkeypatch.setattr(module.safe, "_scan", changing)
    with pytest.raises(PackageError, match="changed"):
        rig.service.preview_recovery(rig.target)


def test_canonical_runtime_adoption_record_is_consumed_without_live_io(rig, tmp_path):
    from core.swarm_runtime import SwarmRuntimeManager

    class SyntheticAdapter:
        def __init__(self, endpoint):
            pass

        def probe(self):
            return {"healthy": True, "server_id": "synthetic-server", "version": "synthetic"}

    root = tmp_path / "synthetic-host"
    (root / "src").mkdir(parents=True)
    (root / "src" / "SwarmUI.csproj").write_text("<Project />")
    (root / "launch-windows.bat").write_text("synthetic-not-executable")
    record = tmp_path / "canonical.json"
    manager = SwarmRuntimeManager(record, adapter_factory=SyntheticAdapter)
    manager.adopt(manager.inspect_existing(root, "http://127.0.0.1:7801"))
    service = SwarmCompanionInstallation(record, verifier=rig.verifier)
    receipt = service.materialize(service.preview(rig.artifacts, rig.target))
    assert service.verify(receipt.directory).state == "verified-bytes"
