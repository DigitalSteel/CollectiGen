"""Fixture-signed Root continuation, with both freezer calls simulated."""
import struct
from zipfile import ZipInfo

import pytest

from suite_core.discovery.manager_runtime_detached_admission import (
    PACKAGE_STUB, PREFIX, PROFILE, manager_inventory_json, produce_detached_inventory,
)
from suite_core.tests import test_manager_runtime_detached_admission as archive_fixture
from tests.test_manager_distribution_builder import fake_freeze, inputs, save
from tools import build_manager_distribution as build


@pytest.mark.parametrize("fault", (None, "signature", "updater", "signed_updater"))
def test_root_continuation_authenticates_checkpoint_archive(inputs, monkeypatch, fault):
    args, calls = inputs
    value = dict(schema=1, trust_hex="61", trust_sha256=build.digest(b"a"),
                 stock_review_hex="62", stock_review_sha256=build.digest(b"b"),
                 channel="beta", transport_id="github-release-assets-https",
                 initial_prior=None, updater_sha256="b"*64)
    version = "0.3.1-alpha.1"
    baseline = args["output"].with_name("baseline")
    recovery = baseline / "Recovery"
    recovery.mkdir(parents=True)
    monkeypatch.setattr(archive_fixture, "VERSION", version)
    archive, evidence = archive_fixture.inert_pair(recovery)
    value.update(trust_hex=evidence["trust_bytes"].hex(),
                 trust_sha256=evidence["expected_trust_sha256"])
    updater = bytearray(256)
    updater[:2] = b"MZ"
    struct.pack_into("<I", updater, 60, 128)
    updater[128:132] = b"PE" + bytes(2)
    struct.pack_into("<H", updater, 132, 0x8664)
    struct.pack_into("<H", updater, 152, 0x20b)
    updater_path = baseline / "stock-updater.exe"
    updater_path.write_bytes(updater)
    value["updater_sha256"] = build.digest(updater)
    profile_path = baseline / "profile.json"
    save(profile_path, value)
    args.update(compiled_profile_input=profile_path,
                compiled_profile_sha256=build.digest(profile_path.read_bytes()),
                profile_renderer_sha256=build.digest(args["root_renderer"].read_bytes()))
    fake_freeze(monkeypatch, calls)
    child = build.build_distribution(**args, prepare_compiled_child_only=True)
    checkpoint = args["output"] / "COMPILED_CHILD_CHECKPOINT.json"
    checkpoint_pin = build.digest(checkpoint.read_bytes())
    child_tree = build.tree_inventory(child)

    def pack_frozen_child(entries):
        name = PREFIX + "Squirrel.exe"
        member, _ = entries[name]
        entries[name] = (member, b"other updater" if fault == "signed_updater" else bytes(updater))
        for name, item in child_tree.items():
            if item == {"directory": True}:
                continue
            member = ZipInfo(PREFIX + name)
            entries[member.filename] = (member, (child / name).read_bytes())

    archive_fixture.rewrite(archive, pack_frozen_child)
    proof = produce_detached_inventory(archive, inventory_profile=PROFILE,
                                       expected_version=version, expected_channel="beta")
    archive_fixture.resign_proof(archive, evidence, proof)
    files = {}

    def retain(role, path, raw):
        path.write_bytes(raw)
        files[role] = dict(path=path.relative_to(baseline).as_posix(),
                           size=len(raw), sha256=build.digest(raw))

    retain("archive", archive, archive.read_bytes())
    retain("manifest", recovery / "manifest.json", evidence["manifest_bytes"])
    retain("signature", recovery / "manifest.sig", b"{}" if fault == "signature" else evidence["signature_bytes"])
    retain("trust", recovery / "trust.json", evidence["trust_bytes"])
    retain("proof", recovery / "proof.json", proof)
    retain("inventory", recovery / "inventory.json", proof)
    retain("executable", recovery / "retained.exe", (child / "CollectiGenManager.exe").read_bytes())

    value["initial_prior"] = dict(version=version, channel="beta", files=files,
                                  platform=dict(os="windows", architecture="x86_64"))
    value["enable_training_baseline"] = True
    save(profile_path, value)
    args.update(output=args["output"].with_name("resumed"),
                child_checkpoint=checkpoint.parent, child_checkpoint_sha256=checkpoint_pin,
                baseline_root=baseline, stock_updater=updater_path, compiled_profile_sha256=build.digest(profile_path.read_bytes()))
    if fault == "updater":
        updater_path.write_bytes(b"changed updater")
    if fault:
        expected = {"signature": "signature", "updater": "digest",
                    "signed_updater": "compiled_baseline_stock_updater_changed"}
        with pytest.raises(ValueError, match=expected[fault]):
            build.build_distribution(**args)
        assert not args["output"].exists()
        assert calls == ["tools-inspected-synthetically", "CollectiGenManager"]
    else:
        suite = build.build_distribution(**args)
        assert calls == ["tools-inspected-synthetically", "CollectiGenManager",
                         "tools-inspected-synthetically", "CollectiGen"]
        current = build.tree_inventory(suite / "Apps/Manager/current")
        generated = {PACKAGE_STUB, "Squirrel.exe", "sq.version"}
        for row in manager_inventory_json(proof)["files"]:
            if row["path"] in generated:
                assert current.pop(row["path"]) == dict(bytes=row["size_bytes"], sha256=row["sha256"])
        assert current == child_tree
        assert (suite / "Apps/Manager/Update.exe").read_bytes() == updater
        assert (suite / "Apps/Manager/.portable").read_bytes() == b""
        for spec in files.values():
            assert build.digest((suite / spec["path"]).read_bytes()) == spec["sha256"]
        assert not (suite / "Data").exists()
        sealed = build.decode((args["output"] / "SEALED_INPUTS.json").read_bytes())
        assert sealed["baseline_artifact_sha256"] == files["archive"]["sha256"]
    assert build.digest(checkpoint.read_bytes()) == checkpoint_pin
    assert build.tree_inventory(child) == child_tree
