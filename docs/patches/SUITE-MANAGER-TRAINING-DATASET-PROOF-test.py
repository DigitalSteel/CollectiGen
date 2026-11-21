"""Contained inert canonical admission tests; no runtime host or execution."""
from hashlib import sha256
import json
import stat
import zipfile

import pytest

from suite_core.discovery import component_staging as staging
from suite_core.discovery.manager_runtime_admission_support import _metadata
from suite_core.discovery.manager_runtime_detached_admission import (
    MANAGER, PREFIX, PROFILE, PAYLOAD_ENTRY, PACKAGE_STUB, PORTABLE_LAUNCHER,
    admit_detached, produce_detached_inventory,
)
from suite_core.tests.test_component_release_signature import raw, signature, trust

VERSION = "0.2.1-alpha.3"


@pytest.fixture(autouse=True)
def zero_executors(monkeypatch):
    import os
    import socket
    import subprocess
    calls = []
    def deny(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("executor/network/extraction invoked")
    for owner, name in [(subprocess, "Popen"), (subprocess, "run"),
                        (os, "system"), (os, "replace"), (socket, "socket"),
                        (staging, "lock"), (staging, "owned"),
                        (staging, "stage_and_activate"), (staging, "finish_or_recover"),
                        (zipfile.ZipFile, "extract"), (zipfile.ZipFile, "extractall")]:
        monkeypatch.setattr(owner, name, deny)
    original_import = __import__
    def no_sdk(name, *args, **kwargs):
        if name.split(".")[0] == "velopack":
            return deny(name)
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr("builtins.__import__", no_sdk)
    yield calls
    assert calls == []


def inert_pair(root):
    values = dict(id=MANAGER.value, version=VERSION, channel="beta-win-x64",
                  mainExe=PAYLOAD_ENTRY, os="win", rid="win-x64", machineArchitecture="x64")
    xml = ('<package xmlns="http://schemas.microsoft.com/packaging/2010/07/nuspec.xsd">'
           '<metadata>' + ''.join(f'<{k}>{v}</{k}>' for k, v in values.items())
           + '</metadata></package>').encode()
    members = {MANAGER.value + ".nuspec": xml, "[Content_Types].xml": b"<Types/>",
               "_rels/.rels": b"<Relationships/>", PREFIX + "sq.version": xml,
               PREFIX + PAYLOAD_ENTRY: b"INERT PAYLOAD; NOT PE",
               PREFIX + PACKAGE_STUB: b"INERT STUB; NOT PE",
               PREFIX + "Squirrel.exe": b"INERT UPDATER; NOT PE"}
    package = root / (MANAGER.value + "-" + VERSION + "-beta-win-x64-full.nupkg")
    with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in members.items():
            z.writestr(name, content)
    proof = produce_detached_inventory(package, inventory_profile=PROFILE,
                                       expected_version=VERSION, expected_channel="beta")
    manifest = dict(schema_version=1, product="collectigen", component_id=MANAGER.value,
                    version=VERSION, channel="beta", published_at="2026-10-08T00:00:00Z",
                    supported_from="0.2.1-alpha.2", release_notes="Synthetic fixture only.",
                    platform=dict(os="windows", architecture="x86_64"), artifacts=[dict(
                        name=package.name, kind="component-package", size_bytes=package.stat().st_size,
                        sha256=sha256(package.read_bytes()).hexdigest(),
                        portable_manifest_sha256=sha256(proof).hexdigest())])
    message, trusted = raw(manifest), raw(trust())
    kwargs = dict(inventory_profile=PROFILE, detached_inventory_bytes=proof,
                  manifest_bytes=message, signature_bytes=raw(signature(message)), trust_bytes=trusted,
                  expected_trust_sha256=sha256(trusted).hexdigest(),
                  expected_inventory_sha256=sha256(proof).hexdigest(),
                  expected_version=VERSION, expected_channel="beta", current_version="0.2.1-alpha.2")
    return package, kwargs


def rewrite(package, change):
    with zipfile.ZipFile(package) as z:
        entries = {i.filename: (i, z.read(i)) for i in z.infolist()}
    change(entries)
    with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as z:
        for info, content in entries.values():
            z.writestr(info, content)


def resign_artifact(package, kwargs):
    manifest = json.loads(kwargs["manifest_bytes"])
    manifest["artifacts"][0].update(size_bytes=package.stat().st_size,
                                    sha256=sha256(package.read_bytes()).hexdigest())
    kwargs.update(manifest_bytes=raw(manifest), signature_bytes=raw(signature(raw(manifest))))


def test_complete_canonical_import_and_exact_inert_pair(tmp_path):
    package, kwargs = inert_pair(tmp_path)
    before = package.read_bytes()
    plan = admit_detached(package, **kwargs)
    assert plan.production_install_authorized is False and plan.detached_proof_is_payload is False
    assert plan.payload_entrypoint == PAYLOAD_ENTRY
    assert plan.packaged_execution_stub == PACKAGE_STUB and plan.portable_launcher == PORTABLE_LAUNCHER
    assert len(plan.payload_mapping) == 4 and not hasattr(plan, "execute")
    assert package.read_bytes() == before
    assert not (tmp_path / "BOOTSTRAP_INVENTORY.json").exists()


@pytest.mark.parametrize("changes", [dict(inventory_profile="auto"), dict(expected_version="0.2.1-alpha.4"),
    dict(expected_channel="stable"), dict(expected_os="linux"), dict(expected_architecture="aarch64"),
    dict(current_version=VERSION), dict(expected_trust_sha256="0" * 64),
    dict(expected_inventory_sha256="0" * 64)])
def test_canonical_selection_and_pin_refusal(tmp_path, changes):
    package, kwargs = inert_pair(tmp_path)
    kwargs.update(changes)
    with pytest.raises(ValueError):
        admit_detached(package, **kwargs)


@pytest.mark.parametrize("operation", ["missing-target", "swapped-target-stub", "extra-payload", "extra-wrapper", "wrapper-change", "case-alias"])
def test_canonical_stale_pair_and_member_refusal(tmp_path, operation):
    package, kwargs = inert_pair(tmp_path)
    def change(entries):
        if operation == "missing-target":
            entries.pop(PREFIX + PAYLOAD_ENTRY)
        elif operation == "swapped-target-stub":
            target, a = entries[PREFIX + PAYLOAD_ENTRY]
            stub, b = entries[PREFIX + PACKAGE_STUB]
            entries[target.filename], entries[stub.filename] = (target, b), (stub, a)
        elif operation == "wrapper-change":
            info, content = entries["_rels/.rels"]
            entries[info.filename] = (info, content + b" ")
        else:
            name = {"extra-payload": PREFIX + "extra.txt", "extra-wrapper": "extra.txt",
                    "case-alias": PREFIX + PAYLOAD_ENTRY.upper()}[operation]
            entries[name] = (zipfile.ZipInfo(name), b"inert extra")
    rewrite(package, change)
    resign_artifact(package, kwargs)
    with pytest.raises(ValueError):
        admit_detached(package, **kwargs)


@pytest.mark.parametrize("encoding", ["utf-16", "utf-16-be"])
def test_canonical_encoded_entity_probe_refuses(tmp_path, encoding):
    package, kwargs = inert_pair(tmp_path)
    def change(entries):
        info, content = entries[MANAGER.value + ".nuspec"]
        xml = content.decode().replace('<id>' + MANAGER.value + '</id>', '<id>&id;</id>')
        xml = '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE package [<!ENTITY id "' + MANAGER.value + '">]>' + xml
        encoded = xml.encode(encoding)
        if encoding == "utf-16-be":
            encoded = b"\xfe\xff" + encoded
        entries[info.filename] = (info, encoded)
        sq, _ = entries[PREFIX + "sq.version"]
        entries[sq.filename] = (sq, encoded)
    rewrite(package, change)
    resign_artifact(package, kwargs)
    with pytest.raises(ValueError, match="xml_declarations_refused"):
        admit_detached(package, **kwargs)


# Ported verbatim from the accepted 54 independent inert boundary probes.
XML = ('<package xmlns="http://schemas.microsoft.com/packaging/2010/07/nuspec.xsd">'
       '<metadata><id>collectigen.suite-manager</id><description>caf\u00e9 &amp; \u6d4b\u8bd5</description>'
       '<!-- <!DOCTYPE ignored> --></metadata></package>')

@pytest.mark.parametrize('declaration', ['', '<?xml version="1.0"?>', '<?xml version="1.0" encoding="utf-8"?>', '<?xml version="1.0" encoding="UTF-8"?>'])
@pytest.mark.parametrize('bom', [b'', b'\xef\xbb\xbf'])
def test_allowed_utf8_policy(declaration, bom):
    assert _metadata(bom + (declaration + XML).encode())['description'] == 'caf\u00e9 & \u6d4b\u8bd5'

@pytest.mark.parametrize('encoding', ['UTF-16', 'UTF-16LE', 'UTF-16BE', 'UTF-32', 'ISO-8859-1', 'US-ASCII', 'UTF8', 'windows-1252'])
def test_declared_alias_refusal(encoding):
    with pytest.raises(ValueError, match='xml_declarations_refused'):
        _metadata(('<?xml version="1.0" encoding="' + encoding + '"?>' + XML).encode())

@pytest.mark.parametrize('encoding', ['utf-16-le', 'utf-16-be', 'utf-32-le', 'utf-32-be'])
def test_wide_without_bom_refusal(encoding):
    with pytest.raises(ValueError, match='xml_declarations_refused'):
        _metadata(XML.encode(encoding))

@pytest.mark.parametrize('prefix', ['<!DOCTYPE package>', '<!DOCTYPE\npackage [<!ENTITY id "collectigen.suite-manager">]>', '<!DOCTYPE package SYSTEM "file:///never-read.dtd">', '<!DOCTYPE package SYSTEM "https://invalid.example/never-fetch.dtd">', '<!DOCTYPE package [<!ENTITY % parameter "never">%parameter;]>', '<!DOCTYPE package [<!ENTITY external SYSTEM "file:///never-read.txt">]>'])
def test_dtd_entity_refusal(prefix):
    with pytest.raises(ValueError, match='xml_declarations_refused'):
        _metadata((prefix + XML).encode())

@pytest.mark.parametrize('bad', [b'\xff', b'\x00'])
def test_invalid_utf8_nul_refusal(bad):
    with pytest.raises(ValueError, match='xml_declarations_refused'):
        _metadata(XML.encode().replace(b'<metadata>', b'<metadata>' + bad))

def resign_proof(package, kwargs, proof):
    manifest = json.loads(kwargs['manifest_bytes'])
    manifest['artifacts'][0].update(size_bytes=package.stat().st_size, sha256=sha256(package.read_bytes()).hexdigest(), portable_manifest_sha256=sha256(proof).hexdigest())
    kwargs.update(detached_inventory_bytes=proof, expected_inventory_sha256=sha256(proof).hexdigest(), manifest_bytes=raw(manifest), signature_bytes=raw(signature(raw(manifest))))

def test_resigned_cross_pair(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir(); b.mkdir()
    package, kwargs = inert_pair(a)
    other, _ = inert_pair(b)
    rewrite(other, lambda entries: entries.update({PREFIX + 'support.txt': (zipfile.ZipInfo(PREFIX + 'support.txt'), b'inert extra support')}))
    proof = produce_detached_inventory(other, inventory_profile=PROFILE, expected_version='0.2.1-alpha.3', expected_channel='beta')
    resign_proof(package, kwargs, proof)
    with pytest.raises(ValueError, match='exact_detached_proof_equality'):
        admit_detached(package, **kwargs)

@pytest.mark.parametrize('field', ['profile', 'component', 'platform', 'version', 'row-hash', 'row-size', 'archive-hash'])
def test_resigned_forged_proof(tmp_path, field):
    package, kwargs = inert_pair(tmp_path)
    p = json.loads(kwargs['detached_inventory_bytes'])
    if field == 'profile': p['inventory_profile'] = 'embedded'
    elif field == 'component': p['component_id'] = 'collectigen.tag-encyclopedia'
    elif field == 'platform': p['platform']['os'] = 'linux'
    elif field == 'version': p['software_version'] = '0.2.1-alpha.4'
    elif field == 'row-hash': p['files'][0]['sha256'] = '0' * 64
    elif field == 'row-size': p['files'][0]['size_bytes'] += 1
    else: p['archive_sha256'] = '0' * 64
    resign_proof(package, kwargs, raw(p))
    with pytest.raises(ValueError, match='exact_detached_proof_equality'):
        admit_detached(package, **kwargs)

@pytest.mark.parametrize('name', ['../escape.txt', 'Data/private.txt', 'models/private.txt', 'logs/private.txt', 'BOOTSTRAP_INVENTORY.json', 'support//alias.txt', 'CollectiGenManager.exe/child.txt'])
def test_path_inventory_refusal(tmp_path, name):
    package, kwargs = inert_pair(tmp_path)
    key = PREFIX + name
    rewrite(package, lambda entries: entries.update({key: (zipfile.ZipInfo(key), b'inert')}))
    resign_artifact(package, kwargs)
    with pytest.raises(ValueError):
        admit_detached(package, **kwargs)

@pytest.mark.parametrize('main_exe', [PACKAGE_STUB, PORTABLE_LAUNCHER, 'arbitrary.exe'])
def test_metadata_entry_refusal(tmp_path, main_exe):
    package, kwargs = inert_pair(tmp_path)
    def change(entries):
        info, content = entries[MANAGER.value + '.nuspec']
        content = content.replace(PAYLOAD_ENTRY.encode(), main_exe.encode())
        entries[info.filename] = (info, content)
        sq, _ = entries[PREFIX + 'sq.version']
        entries[sq.filename] = (sq, content)
    rewrite(package, change)
    resign_artifact(package, kwargs)
    with pytest.raises(ValueError, match='nuspec_mainExe_binding'):
        admit_detached(package, **kwargs)

@pytest.mark.parametrize('name', [PACKAGE_STUB, 'Squirrel.exe', 'sq.version'])
def test_missing_generated_member(tmp_path, name):
    package, kwargs = inert_pair(tmp_path)
    rewrite(package, lambda entries: entries.pop(PREFIX + name))
    resign_artifact(package, kwargs)
    with pytest.raises(ValueError, match='required_generated_payload'):
        admit_detached(package, **kwargs)

@pytest.mark.parametrize('mode', [stat.S_IFLNK, stat.S_IFDIR, stat.S_IFIFO])
def test_special_member_refusal(tmp_path, mode):
    package, kwargs = inert_pair(tmp_path)
    def change(entries):
        info, content = entries[PREFIX + 'Squirrel.exe']
        info.create_system = 3
        info.external_attr = (mode | 0o644) << 16
    rewrite(package, change)
    resign_artifact(package, kwargs)
    with pytest.raises(ValueError, match='archive_link_special_or_encrypted'):
        admit_detached(package, **kwargs)

def test_missing_explicit_profile(tmp_path):
    package, kwargs = inert_pair(tmp_path)
    kwargs.pop('inventory_profile')
    with pytest.raises(TypeError):
        admit_detached(package, **kwargs)

def test_invalid_signature_refuses(tmp_path):
    package, kwargs = inert_pair(tmp_path)
    sig = json.loads(kwargs['signature_bytes'])
    sig['signature'] = 'AA=='
    kwargs['signature_bytes'] = raw(sig)
    with pytest.raises(ValueError):
        admit_detached(package, **kwargs)

def test_training_worker_rows_are_bound_to_signed_admission(tmp_path):
    from types import SimpleNamespace

    from core.training_process import TrainingProcessError
    from suite_core.manager.bootstrap_entry import EntryHold
    from suite_core.manager.entry_binding import _bind_training_worker

    package, kwargs = inert_pair(tmp_path)
    empty = admit_detached(package, **kwargs)
    assert empty.training_worker_file_rows(kwargs["detached_inventory_bytes"]) is None
    python = b"inert synthetic Python file"
    dependency = b"inert synthetic worker dependency"
    with zipfile.ZipFile(package, "a") as archive:
        archive.writestr(PREFIX + "training-worker/python/python.exe", python)
        archive.writestr(PREFIX + "training-worker/python/Lib/worker.py", dependency)
    proof = produce_detached_inventory(package, inventory_profile=PROFILE,
                                       expected_version=VERSION, expected_channel="beta")
    manifest = json.loads(kwargs["manifest_bytes"])
    manifest["artifacts"][0]["portable_manifest_sha256"] = sha256(proof).hexdigest()
    kwargs.update(detached_inventory_bytes=proof, expected_inventory_sha256=sha256(proof).hexdigest(),
                  manifest_bytes=raw(manifest))
    resign_artifact(package, kwargs)
    admitted = admit_detached(package, **kwargs)
    assert admitted.training_worker_file_rows(proof) == {
        "python.exe": {"bytes": len(python), "sha256": sha256(python).hexdigest()},
        "Lib/worker.py": {"bytes": len(dependency), "sha256": sha256(dependency).hexdigest()},
        "Lib": {"directory": True},
    }
    with pytest.raises(ValueError, match="detached_inventory_pin"):
        admitted.training_worker_file_rows(proof + b" ")
    with pytest.raises(ValueError, match="detached_inventory_pin"):
        empty.training_worker_file_rows(proof)

    code = tmp_path / "Apps" / "Manager" / "current"
    data = tmp_path / "Data"
    work = data / "Manager" / "TrainingReview"
    work.mkdir(parents=True)
    runtime = code / "training-worker" / "python"
    (runtime / "Lib").mkdir(parents=True)
    executable = code / PAYLOAD_ENTRY
    executable.write_bytes(b"changed Manager")
    (runtime / "Lib" / "worker.py").write_bytes(dependency)
    (runtime / "python.exe").write_bytes(b"changed interpreter")
    entry = SimpleNamespace(layout=SimpleNamespace(code_root=tmp_path, data_root=data), manager_arguments=())
    with pytest.raises(EntryHold, match="training_worker_inventory_pin_changed"):
        _bind_training_worker(entry, (admitted, proof + b" "))
    with pytest.raises(EntryHold, match="training_worker_manager_identity_changed"):
        _bind_training_worker(entry, (admitted, proof))
    assert not list(work.iterdir())
    with zipfile.ZipFile(package) as archive:
        executable.write_bytes(archive.read(PREFIX + PAYLOAD_ENTRY))
    with pytest.raises(TrainingProcessError, match="differs"):
        _bind_training_worker(entry, (admitted, proof))
    assert not list(work.iterdir())
    (runtime / "python.exe").write_bytes(python)
    verifier = _bind_training_worker(entry, (admitted, proof))
    assert verifier.inventory.file_count == 2
    assert len(list(work.rglob("worker-inventory.json"))) == 1
    assert not admitted.production_install_authorized


@pytest.mark.parametrize("scenario", ["absent", "workerless", "signed", "invalid"])
def test_frozen_training_proof_handoff(monkeypatch, tmp_path, scenario):
    from types import SimpleNamespace

    from suite_core.manager import entry_binding, frozen_entry
    from suite_core.manager.bootstrap_entry import EntryHold, NormalEntrySession

    archive, inputs = inert_pair(tmp_path)
    proof = inputs["detached_inventory_bytes"]
    if scenario == "signed":
        with zipfile.ZipFile(archive, "a") as payload:
            payload.writestr(PREFIX + "training-worker/python/python.exe", b"inert worker")
        proof = produce_detached_inventory(archive, inventory_profile=PROFILE,
                                           expected_version=VERSION, expected_channel="beta")
        resign_proof(archive, inputs, proof)
    worker = (admit_detached(archive, **inputs), proof)
    admitted = object()
    session = SimpleNamespace(state="offered")
    events = []
    channel = SimpleNamespace(close=lambda: events.append("close"))
    monkeypatch.setattr(entry_binding, "validate_normal_launch", lambda *args, **kwargs: admitted)
    monkeypatch.setattr(NormalEntrySession, "accept", lambda *args, **kwargs: session)
    monkeypatch.setattr(frozen_entry, "_HELD_NORMAL_SESSIONS", [])

    def sdk_options(enabled):
        assert enabled is False
        return SimpleNamespace(run=lambda: events.append("sdk"))

    def provider(*, session, admitted):
        assert session.state == "offered"
        assert admitted is not None
        events.append("proof")
        return worker if scenario == "signed" else None

    def launch(**options):
        events.append("launch")
        assert options["normal_entry_session"] is session
        if scenario == "signed":
            assert options["signed_training_worker"] is worker
        else:
            assert "signed_training_worker" not in options
        session.state = "local_accepted"
        return 17

    options = dict(channel_factory=lambda: channel, expected_launcher_sha256="a" * 64,
                   sdk_factory=lambda: SimpleNamespace(set_auto_apply_on_startup=sdk_options),
                   manager_launch=launch)
    if scenario == "invalid":
        with pytest.raises(EntryHold, match="trusted_training_proof_provider_required"):
            frozen_entry.run([], training_proof_provider=object(), **options)
        assert events == ["sdk"]
        assert frozen_entry._HELD_NORMAL_SESSIONS == [session]
    else:
        assert frozen_entry.run([], training_proof_provider=None if scenario == "absent" else provider,
                                **options) == 17
        expected = ["sdk", "launch", "close"] if scenario == "absent" else ["sdk", "proof", "launch", "close"]
        assert events == expected
