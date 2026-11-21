"""Validate Manager source declarations without invoking a builder or freezer."""
import json

import pytest

from test_manager_distribution_builder import build, inputs, row, save


@pytest.mark.parametrize("declared", [True, False])
def test_distribution_source_checks_training_json_declaration(inputs, declared):
    args, calls = inputs
    stage = args["source_stage"]
    receipt_path = stage / "STAGE.json"
    subset_path = args["source_manifest"]
    inventory_path = args["public_inventory"]
    receipt, subset, inventory = [
        json.loads(path.read_bytes()) for path in (receipt_path, subset_path, inventory_path)
    ]
    manifest_name = "suite_core/manager/MODULE_MANIFEST.json"
    manifest = stage / "source" / manifest_name
    value = json.loads(manifest.read_bytes())
    name = "tools/training_dataset_package.json"
    source = stage / "source" / name
    save(source, {})
    if declared:
        value["runtime_files"].append(name)
    save(manifest, value)
    for relative in (manifest_name, name):
        raw = (stage / "source" / relative).read_bytes()
        item = row(relative, raw)
        inventory["files"][relative] = {"size_bytes": item["bytes"], "sha256": item["sha256"]}
        for document in (receipt, subset):
            rows = document["source_rows"]
            existing = next((candidate for candidate in rows if candidate["path"] == relative), None)
            if existing is None:
                rows.append(item)
            else:
                existing.update(item)
    save(subset_path, subset)
    save(inventory_path, inventory)
    receipt.update(frozen_sources_sha256=build.digest(subset_path.read_bytes()),
                   public_inventory_sha256=build.digest(inventory_path.read_bytes()),
                   manifest_sha256=build.digest(manifest.read_bytes()))
    save(receipt_path, receipt)
    args = (stage, build.digest(receipt_path.read_bytes()), subset_path.read_bytes(), inventory_path.read_bytes())
    if declared:
        _, _, admitted = build.validate_sources(*args)
        assert admitted[name] == source.read_bytes()
    else:
        with pytest.raises(build.BuildHold, match="undeclared_runtime_source"):
            build.validate_sources(*args)
    assert calls == []
