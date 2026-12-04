from __future__ import annotations

from contextlib import nullcontext
import io
import json
import stat
import struct
import zipfile

import pytest

from core import trainer_environment_pack as module
from core.trainer_environment import TrainerEnvironmentError, TrainerEnvironmentService, TrainerHealth, TrainerProfile
from core.trainer_environment_pack import PACK_MANIFEST, TrainerEnvironmentPack
from core.training_file_inventory import canonical
from test_trainer_environment import make_software


@pytest.fixture
def packed(tmp_path):
    source, profile = make_software(tmp_path)
    calls = []
    def health(root, checked_profile):
        calls.append((root, checked_profile.sha256))
        return TrainerHealth(True, "Synthetic local health")
    service = TrainerEnvironmentService(tmp_path / "managed", profile, health_probe=health)
    generation = service.install(source, activate=True)
    pack = TrainerEnvironmentPack(service)
    destination = tmp_path / "trainer.zip"
    pack.export(generation.generation_id, destination)
    return pack, generation, destination, calls


def _rewrite(source, destination, edit):
    with zipfile.ZipFile(source) as package:
        entries = [(item, package.read(item)) for item in package.infolist()]
    entries = edit(entries)
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_STORED) as package:
        for item, data in entries:
            package.writestr(item, data)


def test_offline_round_trip_has_fresh_health_and_separate_activation(packed, tmp_path):
    pack, original, archive, calls = packed
    before = len(calls)
    info = pack.inspect(archive)
    assert info.profile_sha256 == pack.service.profile.sha256
    assert info.byte_count == pack.service.profile.byte_count
    assert len(calls) == before
    imported_service = TrainerEnvironmentService(tmp_path / "imported", pack.service.profile,
                                                 health_probe=pack.service.health_probe)
    imported = TrainerEnvironmentPack(imported_service).import_pack(archive)
    assert len(calls) == before + 1
    assert imported.generation_id != original.generation_id
    assert imported.health_inventory_sha256 != original.health_inventory_sha256
    assert imported_service.status().state == "not_selected"
    assert not imported.execution_ready
    imported_service.activate(imported.generation_id)
    assert len(calls) == before + 2
    assert imported_service.status().state == "installed"
    assert pack.service.status().generation.generation_id == original.generation_id
    with zipfile.ZipFile(archive) as package:
        assert set(package.namelist()) == {PACK_MANIFEST, *(item["path"] for item in pack.service.profile.files)}
        payload = json.loads(package.read(PACK_MANIFEST))
        assert "health" not in payload and "generation_id" not in payload


def test_import_without_new_health_preserves_active_and_retains_recovery(packed):
    pack, generation, archive, _ = packed
    pack.service.health_probe = None
    with pytest.raises(TrainerEnvironmentError, match="fresh"):
        pack.import_pack(archive, activate=True)
    assert pack.service.status().generation.generation_id == generation.generation_id
    assert len(pack.service.recover_interrupted()) == 1


@pytest.mark.parametrize("name", ["../escape.py", "C:/escape.py", "/escape", "a\\b", "CON", "folder/../escape", "a//b", "python/python.exe:stream"])
def test_archive_traversal_rejected_before_any_software_can_activate(packed, tmp_path, name):
    pack, generation, archive, _ = packed
    bad = tmp_path / "bad.zip"
    _rewrite(archive, bad, lambda entries: [*entries, (zipfile.ZipInfo(name), b"escape")])
    with pytest.raises(TrainerEnvironmentError):
        pack.import_pack(bad, activate=True)
    assert pack.service.status().generation.generation_id == generation.generation_id
    assert not (tmp_path / "escape.py").exists()


@pytest.mark.parametrize("fault", ["case", "duplicate", "prefix", "unlisted", "missing", "directory", "symlink", "fifo", "hash", "size", "profile", "forged_health", "manifest_duplicate"])
def test_malformed_and_foreign_packs_never_replace_existing_generation(packed, tmp_path, fault):
    pack, generation, archive, calls = packed
    bad = tmp_path / "bad.zip"
    def edit(entries):
        item, data = entries[-1]
        if fault == "case":
            return [*entries, (zipfile.ZipInfo(item.filename.upper()), data)]
        if fault == "duplicate":
            return [*entries, (zipfile.ZipInfo(item.filename), data)]
        if fault == "prefix":
            return [*entries, (zipfile.ZipInfo("python"), b"collision")]
        if fault == "unlisted":
            return [*entries, (zipfile.ZipInfo("unknown.py"), b"unlisted")]
        if fault == "missing":
            return entries[:-1]
        if fault == "directory":
            return [*entries, (zipfile.ZipInfo("folder/"), b"")]
        if fault in {"symlink", "fifo"}:
            item.external_attr = ((stat.S_IFLNK if fault == "symlink" else stat.S_IFIFO) | 0o644) << 16
        elif fault == "hash":
            data = b"x" * len(data)
        elif fault == "size":
            data += b"x"
        elif fault in {"profile", "forged_health"}:
            manifest, raw = entries[0]
            payload = json.loads(raw)
            if fault == "profile":
                payload["profile"]["backend"]["version"] = "changed"
                payload["profile_sha256"] = TrainerProfile.from_dict(payload["profile"]).sha256
            else:
                payload["health"] = {"healthy": True}
            return [(manifest, canonical(payload)), *entries[1:]]
        elif fault == "manifest_duplicate":
            manifest, raw = entries[0]
            raw = raw[:-1] + b',"schema_version":1}'
            return [(manifest, raw), *entries[1:]]
        return [*entries[:-1], (item, data)]
    with pytest.warns(UserWarning) if fault == "duplicate" else nullcontext():
        _rewrite(archive, bad, edit)
    before = len(calls)
    with pytest.raises(TrainerEnvironmentError):
        pack.import_pack(bad, activate=True)
    assert len(calls) == before
    assert pack.service.status().generation.generation_id == generation.generation_id


def test_pack_rejects_overcompression_before_extracting(packed, tmp_path, monkeypatch):
    pack, _, archive, _ = packed
    monkeypatch.setattr(module, "MAX_COMPRESSION_RATIO", 0)
    with pytest.raises(TrainerEnvironmentError, match="over-compressed"):
        pack.inspect(archive)


def test_pack_bounds_zip_directory_before_constructing_zipfile(packed, monkeypatch):
    pack, _, archive, _ = packed
    monkeypatch.setattr(module, "MAX_CENTRAL_DIRECTORY_BYTES", 1)
    def no_allocation(*args, **kwargs):
        raise AssertionError("ZipFile should not be constructed")
    monkeypatch.setattr(module.zipfile, "ZipFile", no_allocation)
    with pytest.raises(TrainerEnvironmentError, match="directory bounds"):
        pack.inspect(archive)


def test_pack_rejects_oversized_manifest(packed, monkeypatch):
    pack, _, archive, _ = packed
    monkeypatch.setattr(module, "MAX_MANIFEST_BYTES", 20)
    with pytest.raises(TrainerEnvironmentError, match="bounded manifest"):
        pack.inspect(archive)


def test_cancelled_import_preserves_current_and_retains_partial_stage(packed, monkeypatch):
    pack, generation, archive, _ = packed
    original = module._copy_entry
    copied = []
    def stop_after_one(*args):
        result = original(*args)
        copied.append(True)
        return result
    monkeypatch.setattr(module, "_copy_entry", stop_after_one)
    with pytest.raises(InterruptedError):
        pack.import_pack(archive, activate=True, cancel=lambda: bool(copied))
    assert pack.service.status().generation.generation_id == generation.generation_id
    assert len(pack.service.recover_interrupted()) == 1


def test_export_no_overwrite_no_managed_destination_and_cancel_preserves_destination(packed, tmp_path):
    pack, generation, archive, _ = packed
    unchanged = archive.read_bytes()
    with pytest.raises(TrainerEnvironmentError, match="overwrites"):
        pack.export(generation.generation_id, archive)
    with pytest.raises(TrainerEnvironmentError, match="outside"):
        pack.export(generation.generation_id, pack.service.root / "pack.zip")
    destination = tmp_path / "cancelled.zip"
    with pytest.raises(InterruptedError):
        pack.export(generation.generation_id, destination, cancel=lambda: True)
    assert not destination.exists()
    assert archive.read_bytes() == unchanged


def test_export_hash_readback_failure_does_not_publish(packed, tmp_path, monkeypatch):
    pack, generation, _, _ = packed
    destination = tmp_path / "failed.zip"
    def fail_readback(*args, **kwargs):
        raise TrainerEnvironmentError("Synthetic failed readback")
    monkeypatch.setattr(pack, "inspect", fail_readback)
    with pytest.raises(TrainerEnvironmentError, match="readback"):
        pack.export(generation.generation_id, destination)
    assert not destination.exists()
    assert pack.service.verify_generation(generation.generation_id).generation_id == generation.generation_id


def test_zip64_directory_is_bounded_before_entry_allocation():
    # A generated empty ZIP64 directory tests the preflight parser, not software.
    end64 = struct.pack("<4sQ2H2L4Q", b"PK\x06\x06", 44, 45, 45, 0, 0, 0, 0, 0, 0)
    locator = struct.pack("<4sLQL", b"PK\x06\x07", 0, 0, 1)
    end = struct.pack("<4s4H2LH", b"PK\x05\x06", 0, 0, 0xFFFF, 0xFFFF, 0xFFFFFFFF, 0xFFFFFFFF, 0)
    raw = end64 + locator + end
    module._check_zip_directory(io.BytesIO(raw), len(raw))
    unsafe = bytearray(raw)
    struct.pack_into("<Q", unsafe, 40, module.MAX_CENTRAL_DIRECTORY_BYTES + 1)
    with pytest.raises(TrainerEnvironmentError):
        module._check_zip_directory(io.BytesIO(unsafe), len(unsafe))
