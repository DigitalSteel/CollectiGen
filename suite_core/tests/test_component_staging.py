import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import zipfile

import pytest
from suite_core.installation import ComponentId
from suite_core.discovery.component_staging import (
    create_disposable_root, stage_and_activate, finish_or_recover, active_token,
    verify_directory, StagingHold, INVENTORY, extract_component_archive,
)

COMPONENT = ComponentId("collectigen.suite-manager")
KEY = json.loads((Path(__file__).parent / "fixtures/disposable_rsa_key.json").read_text())
N = int.from_bytes(base64.urlsafe_b64decode(KEY["modulus"] + "=" * (-len(KEY["modulus"]) % 4)), "big")
D = int.from_bytes(base64.b64decode(KEY["private_exponent"]), "big")
TRUST = json.dumps(dict(schema_version=1, keys=[dict(key_id="disposable-test-only", algorithm="rsa-pkcs1v15-sha256",
    status="active", modulus=KEY["modulus"], exponent=65537)])).encode()


def raw(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":")).encode()


def profile(version, contents):
    return raw(dict(schema_version=1, component_id=COMPONENT.value, software_version=version,
        platform=dict(os="windows", architecture="x86_64"), runtime_kind="frozen-portable",
        files=[dict(path=name, size_bytes=len(data), sha256=sha256(data).hexdigest()) for name, data in contents.items()]))


def sign(message):
    length = (N.bit_length() + 7) // 8
    info = bytes.fromhex("3031300d060960864801650304020105000420") + sha256(message).digest()
    encoded = b"\0\1" + b"\xff" * (length - len(info) - 3) + b"\0" + info
    signed = pow(int.from_bytes(encoded, "big"), D, N).to_bytes(length, "big")
    return raw(dict(schema_version=1, key_id="disposable-test-only", algorithm="rsa-pkcs1v15-sha256",
        manifest_sha256=sha256(message).hexdigest(), signature=base64.b64encode(signed).decode()))


def package(folder, *, version="0.1.0-alpha.2", contents=None, extra=None, profile_override=None):
    contents = contents or {"bin/manager.txt": b"INERT NEW CODE; DO NOT EXECUTE"}
    inventory = profile_override or profile(version, contents)
    archive = folder / ("fixture-" + version + ".zip")
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr(INVENTORY, inventory)
        for name, data in contents.items():
            z.writestr(name, data)
        if extra:
            for name, data in extra:
                z.writestr(name, data)
    m = raw(dict(schema_version=1, product="collectigen", component_id=COMPONENT.value, version=version,
        channel="beta", published_at="2026-10-06T00:00:00Z", supported_from="0.1.0-alpha.1",
        release_notes="Synthetic package only.", platform=dict(os="windows", architecture="x86_64"),
        artifacts=[dict(name=archive.name, kind="component-package", sha256=sha256(archive.read_bytes()).hexdigest(),
            size_bytes=archive.stat().st_size, portable_manifest_sha256=sha256(inventory).hexdigest())]))
    return archive, m, sign(m)


def setup_root(tmp_path):
    root = create_disposable_root(tmp_path / "synthetic-install")
    old = root / "Apps" / COMPONENT.value / "0.1.0-alpha.1"
    old.mkdir(parents=True)
    (old / "old.txt").write_bytes(b"INERT OLD CODE")
    inventory = profile("0.1.0-alpha.1", {"old.txt": b"INERT OLD CODE"})
    (old / INVENTORY).write_bytes(inventory)
    ref = dict(component_id=COMPONENT.value, version="0.1.0-alpha.1",
        directory=old.relative_to(root).as_posix(), inventory_sha256=sha256(inventory).hexdigest())
    base = root / "State" / COMPONENT.value
    base.mkdir(parents=True)
    (base / "active.json").write_bytes(raw(ref))
    data = root / "Data" / "catalogs"
    data.mkdir(parents=True)
    (data / "own-catalog.txt").write_bytes(b"SYNTHETIC USER OVERRIDE AND IMAGE ASSIGNMENTS")
    return root, ref, old


def data_hash(root):
    return sha256((root / "Data/catalogs/own-catalog.txt").read_bytes()).hexdigest()


def activate(root, before, pkg, **changes):
    archive, manifest, signature = pkg
    kw = dict(component=COMPONENT, version="0.1.0-alpha.2", os_name="windows", architecture="x86_64",
        manifest_bytes=manifest, signature_bytes=signature, trust_bytes=TRUST,
        expected_active_token=active_token(before), operator_approved=True, idle=True)
    kw.update(changes)
    return stage_and_activate(root, archive, **kw)


def read_active(root):
    return json.loads((root / "State" / COMPONENT.value / "active.json").read_bytes())


def test_real_extract_activate_health_rollback_readback_and_data_preserved(tmp_path):
    root, before, old = setup_root(tmp_path)
    saved = data_hash(root)
    target = activate(root, before, package(tmp_path))
    assert read_active(root) == target
    assert (root / target["directory"] / "bin/manager.txt").read_bytes() == b"INERT NEW CODE; DO NOT EXECUTE"
    assert (old / "old.txt").read_bytes() == b"INERT OLD CODE"
    assert finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST, health_verified=True) == target
    assert finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST) == target
    assert finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST, rollback_approved=True) == before
    assert read_active(root) == before and data_hash(root) == saved
    assert (root / target["directory"]).is_dir()  # retained, not overwritten/deleted


@pytest.mark.skipif(os.name != "nt", reason="exercises the Windows legacy path limit")
@pytest.mark.parametrize("interrupt", [False, True])
def test_long_windows_payload_activates_or_recovers(tmp_path, interrupt):
    root, before, _ = setup_root(tmp_path)
    prefix = root / "State" / COMPONENT.value / ("staging-" + "0" * 32)
    name = "bin/" + "/".join(["a" * 49, "b" * 49, "c" * 49, "d" * 38 + ".txt"])
    assert len(str(prefix / name)) >= 260
    pkg = package(tmp_path, contents={name: b"inert long-path fixture"})

    def failpoint(phase):
        if phase == "before_version_publish":
            raise RuntimeError("interrupted before publish")

    if interrupt:
        with pytest.raises(RuntimeError, match="interrupted before publish"):
            activate(root, before, pkg, failpoint=failpoint)
        assert finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST) == before
        assert not list(prefix.parent.glob("staging-*"))
    else:
        target = activate(root, before, pkg)
        assert finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST, health_verified=True) == target
        assert read_active(root) == target


@pytest.mark.parametrize("phase", ["staging_created", "member_extracted", "before_version_publish", "version_published", "active_reference_replaced"])
def test_interrupted_filesystem_staging_or_activation_recovers_old_reference(tmp_path, phase):
    root, before, old = setup_root(tmp_path)
    saved = data_hash(root)
    def failpoint(observed):
        if observed == phase:
            raise RuntimeError("INJECTED INTERRUPTION")
    with pytest.raises(RuntimeError, match="INTERRUPTION"):
        activate(root, before, package(tmp_path), failpoint=failpoint)
    result = finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST)
    assert result == before and read_active(root) == before and data_hash(root) == saved
    assert not list((root / "State" / COMPONENT.value).glob("staging-*"))
    assert (old / "old.txt").read_bytes() == b"INERT OLD CODE"
    assert finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST) == before


@pytest.mark.parametrize("name", ["../outside.txt", "/absolute.txt", "C:/drive.txt", "bin\\escape", "bin/../escape", "bin//alias", "CON.txt", "Data/user.txt"])
def test_malicious_archive_paths_or_mutable_payload_rejected_without_escape(tmp_path, name):
    root, before, _ = setup_root(tmp_path)
    saved = data_hash(root)
    pkg = package(tmp_path, contents={name: b"INERT"})
    with pytest.raises(ValueError):
        activate(root, before, pkg)
    assert read_active(root) == before and data_hash(root) == saved
    assert not (tmp_path / "outside.txt").exists()
    finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST)


@pytest.mark.parametrize("extra", [[("BIN/MANAGER.TXT", b"alias")], [("unexpected.txt", b"unlisted")]])
def test_case_alias_or_unlisted_archive_bytes_rejected(tmp_path, extra):
    root, before, _ = setup_root(tmp_path)
    with pytest.raises(ValueError):
        activate(root, before, package(tmp_path, extra=extra))
    assert read_active(root) == before
    finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST)


@pytest.mark.parametrize("members", [
    ("Bin/child.txt", "bin"), ("bin", "bin/child.txt"),
])
def test_archive_file_directory_conflict_refused_before_extraction(tmp_path, members):
    source = tmp_path / "conflict.zip"
    with zipfile.ZipFile(source, "w") as archive:
        for name in members:
            archive.writestr(name, b"INERT")
    destination = tmp_path / "stage"
    destination.mkdir()

    with pytest.raises(StagingHold, match="archive_file_directory_conflict"):
        extract_component_archive(source, destination)

    assert list(destination.iterdir()) == []


def test_zip_symlink_entry_rejected(tmp_path):
    root, before, _ = setup_root(tmp_path)
    info = zipfile.ZipInfo("link")
    info.create_system = 3
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    pkg = package(tmp_path, extra=[(info, b"../outside")])
    with pytest.raises(StagingHold, match="archive_link"):
        activate(root, before, pkg)
    assert read_active(root) == before


@pytest.mark.parametrize("change", [dict(operator_approved=False), dict(idle=False),
    dict(expected_active_token="0" * 64), dict(trust_bytes=b'{"schema_version":1,"keys":[]}')])
def test_real_mutation_requires_approval_idle_stale_guard_and_signature(tmp_path, change):
    root, before, _ = setup_root(tmp_path)
    with pytest.raises(ValueError):
        activate(root, before, package(tmp_path), **change)
    assert read_active(root) == before
    assert not (root / "Apps" / COMPONENT.value / "0.1.0-alpha.2").exists()


def test_archive_hash_and_payload_inventory_hash_rejected(tmp_path):
    root, before, _ = setup_root(tmp_path)
    pkg = package(tmp_path)
    pkg[0].write_bytes(pkg[0].read_bytes() + b"tamper")
    with pytest.raises(ValueError, match="size"):
        activate(root, before, pkg)
    mismatch = json.loads(profile("0.1.0-alpha.2", {"bin/manager.txt": b"wrong bytes"}))
    pkg = package(tmp_path, profile_override=raw(mismatch))
    with pytest.raises(StagingHold):
        activate(root, before, pkg)
    assert read_active(root) == before


def test_wrong_journal_owner_and_unexpected_active_ref_hold(tmp_path):
    root, before, _ = setup_root(tmp_path)
    activate(root, before, package(tmp_path))
    journal = root / "State" / COMPONENT.value / "transaction.json"
    original = json.loads(journal.read_bytes())
    changed = dict(original, owner="0" * 32)
    journal.write_bytes(raw(changed))
    with pytest.raises(StagingHold, match="ownership"):
        finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST)
    journal.write_bytes(raw(original))
    (journal.parent / "active.json").write_bytes(raw(dict(before, version="0.9.0")))
    with pytest.raises(StagingHold, match="unexpected_active"):
        finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST)


def test_prior_code_corruption_blocks_rollback(tmp_path):
    root, before, old = setup_root(tmp_path)
    target = activate(root, before, package(tmp_path))
    (old / "old.txt").write_bytes(b"CORRUPTED OLD")
    with pytest.raises(StagingHold):
        finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST)
    assert read_active(root) == target


def test_busy_lock_and_existing_version_are_not_overwritten(tmp_path):
    root, before, _ = setup_root(tmp_path)
    lock = root / "State" / COMPONENT.value / "exclusive.lock"
    lock.write_bytes(b"another owner")
    with pytest.raises(StagingHold, match="busy"):
        activate(root, before, package(tmp_path))
    lock.unlink()
    destination = root / "Apps" / COMPONENT.value / "0.1.0-alpha.2"
    destination.mkdir()
    (destination / "keep.txt").write_bytes(b"OTHER OWNED CONTENT")
    with pytest.raises(StagingHold, match="already_exists"):
        activate(root, before, package(tmp_path))
    assert (destination / "keep.txt").read_bytes() == b"OTHER OWNED CONTENT"


def test_hardlink_and_unmarked_or_nonempty_roots_rejected(tmp_path):
    root, before, old = setup_root(tmp_path)
    import os
    os.link(old / "old.txt", tmp_path / "other-link.txt")
    with pytest.raises(StagingHold, match="multiply_linked"):
        activate(root, before, package(tmp_path))
    with pytest.raises(StagingHold, match="empty_disposable"):
        create_disposable_root(root)
    other = tmp_path / "unmarked"
    other.mkdir()
    with pytest.raises(FileNotFoundError):
        activate(other, before, package(tmp_path))


def test_authenticated_supported_from_excludes_existing_installation_before_writes(tmp_path):
    root, before, _ = setup_root(tmp_path)
    archive, message, _ = package(tmp_path)
    m = json.loads(message)
    m["supported_from"] = "0.1.0-alpha.2"
    message = raw(m)
    with pytest.raises(ValueError, match="supports automatic upgrades"):
        activate(root, before, (archive, message, sign(message)))
    assert read_active(root) == before
    assert not (root / "State" / COMPONENT.value / "transaction.json").exists()


def test_archive_contained_python_is_extracted_as_bytes_never_executed(tmp_path, monkeypatch):
    import subprocess
    import os
    def deny(*a, **kw):
        raise AssertionError("archive-contained code must never run")
    monkeypatch.setattr(subprocess, "run", deny)
    monkeypatch.setattr(subprocess, "Popen", deny)
    monkeypatch.setattr(os, "system", deny)
    root, before, _ = setup_root(tmp_path)
    code = b'raise RuntimeError("ARCHIVE_CODE_MUST_NOT_RUN")\n'
    target = activate(root, before, package(tmp_path, contents={"runme.py": code}))
    assert (root / target["directory"] / "runme.py").read_bytes() == code
    assert finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST) == before


def test_atomic_reference_replace_failure_leaves_old_active_and_recovers(tmp_path, monkeypatch):
    from suite_core.discovery import component_staging as module
    root, before, _ = setup_root(tmp_path)
    saved = data_hash(root)
    replace = module.os.replace
    def fail(source, target):
        if Path(target).name == "active.json":
            raise OSError("INJECTED ATOMIC REPLACE FAILURE")
        return replace(source, target)
    monkeypatch.setattr(module.os, "replace", fail)
    with pytest.raises(OSError, match="ATOMIC"):
        activate(root, before, package(tmp_path))
    assert read_active(root) == before
    monkeypatch.setattr(module.os, "replace", replace)
    assert finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST) == before
    assert data_hash(root) == saved


def test_retained_platform_mismatch_blocks_replacement(tmp_path):
    root, before, old = setup_root(tmp_path)
    profile_data = json.loads((old / INVENTORY).read_bytes())
    profile_data["platform"]["os"] = "linux"
    changed = raw(profile_data)
    (old / INVENTORY).write_bytes(changed)
    before["inventory_sha256"] = sha256(changed).hexdigest()
    (root / "State" / COMPONENT.value / "active.json").write_bytes(raw(before))
    with pytest.raises(StagingHold, match="retained_inventory_platform"):
        activate(root, before, package(tmp_path))
    assert read_active(root) == before
