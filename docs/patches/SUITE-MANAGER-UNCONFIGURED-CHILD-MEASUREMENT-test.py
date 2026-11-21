"""Exercise the measurement boundary using the existing simulated freezer."""
import pytest

from tests.test_manager_distribution_builder import fake_freeze, inputs, row, save
from tools import build_manager_distribution as build


def add_config(args, raw):
    name = "suite_core/manager/compiled_update_config.py"
    stage = args["source_stage"]
    subset = build.decode(args["source_manifest"].read_bytes())
    inventory = build.decode(args["public_inventory"].read_bytes())
    stage_receipt = stage / "STAGE.json"
    receipt = build.decode(stage_receipt.read_bytes())
    for path, data in {
        name: raw,
        "suite_core/encyclopedia/RELEASE_HISTORY.json": b"{}",
        "suite_core/manager/public_release_trust.json": b"{}",
    }.items():
        target = stage / "source" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        subset["source_rows"].append(row(path, data))
        receipt["source_rows"].append({**row(path, data), "origin": "fixture"})
        inventory["files"][path] = {"size_bytes": len(data), "sha256": build.digest(data)}
    manifest_path = stage / "source/suite_core/manager/MODULE_MANIFEST.json"
    manifest = build.decode(manifest_path.read_bytes())
    manifest["runtime_files"].append(name)
    save(manifest_path, manifest)
    new_manifest = manifest_path.read_bytes()
    name = "suite_core/manager/MODULE_MANIFEST.json"
    for rows in (receipt["source_rows"], subset["source_rows"]):
        next(item for item in rows if item["path"] == name).update(row(name, new_manifest))
    inventory["files"][name] = {"size_bytes": len(new_manifest), "sha256": build.digest(new_manifest)}
    save(args["source_manifest"], subset)
    save(args["public_inventory"], inventory)
    receipt["frozen_sources_sha256"] = build.digest(args["source_manifest"].read_bytes())
    receipt["public_inventory_sha256"] = build.digest(args["public_inventory"].read_bytes())
    save(stage_receipt, receipt)
    args["stage_sha256"] = build.digest(stage_receipt.read_bytes())


def test_measurement_is_child_only_and_cannot_feed_continuation(inputs, monkeypatch):
    args, calls = inputs
    add_config(args, b'"""Unconfigured."""\nPROFILE = None\n')
    fake_freeze(monkeypatch, calls)
    child = build.build_distribution(**args, measure_unconfigured_child_only=True)
    assert child.name == "CollectiGenManager"
    assert calls == ["tools-inspected-synthetically", "CollectiGenManager"]
    output = args["output"]
    receipt = build.decode((output / "CHILD_MEASUREMENT_INPUT.json").read_bytes())
    assert receipt["status"] == "BUILD_ONLY_UNCONFIGURED_CHILD_MEASUREMENT"
    assert receipt["native_qualified"] is False and receipt["signed"] is False
    assert not (output / "MANAGER_PACKAGE.json").exists()
    assert not (output / "COMPILED_CHILD_CHECKPOINT.json").exists()
    assert not (output / "dist/CollectiGen").exists()


@pytest.mark.parametrize("choice", ["profile", "continuation", "compiled_mode", "active_source"])
def test_measurement_refuses_mixed_authority_before_build(inputs, choice):
    args, calls = inputs
    add_config(args, b"PROFILE = True\n" if choice == "active_source" else b"PROFILE = None\n")
    options = {
        "profile": {"compiled_profile_input": args["output"]},
        "continuation": {"child_checkpoint": args["output"]},
        "compiled_mode": {"prepare_compiled_child_only": True},
        "active_source": {},
    }
    with pytest.raises(build.BuildHold, match="unconfigured_"):
        build.build_distribution(**args, measure_unconfigured_child_only=True, **options[choice])
    assert calls == [] and not args["output"].exists()
