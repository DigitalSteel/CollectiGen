"""Source staging only. Synthetic inputs are copied or rejected, never executed."""
import json

import pytest

from tools import prepare_manager_production_stage as stager
from test_manager_production_stage import H, public_inputs


@pytest.mark.parametrize(
    "name, declared, reason",
    [
        ("tools/training_dataset_package.json", True, None),
        ("tools/training_dataset_package.json", False, "frozen_subset_not_declared_public_source"),
        ("tools/arbitrary_training_input.json", True, "outside_stock_application_source_scope"),
    ],
)
def test_public_training_input_needs_inventory_subset_and_runtime_declaration(
    public_inputs, name, declared, reason
):
    root = public_inputs["source_root"]
    manifest_name = "suite_core/manager/MODULE_MANIFEST.json"
    manifest = root / manifest_name
    inventory = root / "public-source.json"
    subset = public_inputs["frozen_sources"]
    source = root / name
    source.parent.mkdir()
    source.write_bytes(b"{}")
    manifest_value = json.loads(manifest.read_bytes())
    if declared:
        manifest_value["runtime_files"].append(name)
    manifest.write_text(json.dumps(manifest_value), encoding="utf-8")
    inventory_value = json.loads(inventory.read_bytes())
    for entry in (name, manifest_name):
        inventory_value["files"][entry] = {"size_bytes": (root / entry).stat().st_size, "sha256": H(root / entry)}
    inventory.write_text(json.dumps(inventory_value), encoding="utf-8")
    subset_value = json.loads(subset.read_bytes())
    subset_value["source_rows"].append({"path": name, "bytes": source.stat().st_size, "sha256": H(source)})
    subset.write_text(json.dumps(subset_value), encoding="utf-8")
    public_inputs.update(public_inventory_sha256=H(inventory), manifest_sha256=H(manifest),
                         frozen_sources_sha256=H(subset))

    if reason is not None:
        with pytest.raises(ValueError, match=reason):
            stager.prepare_public_stage(**public_inputs)
        assert not public_inputs["output"].exists()
        return

    with pytest.raises(ValueError, match="outside_stock_application_source_scope"):
        stager.safe_source(root, name)
    stage = stager.prepare_public_stage(**public_inputs)
    assert (stage / "source" / name).read_bytes() == source.read_bytes()
    assert json.loads((stage / "STAGE.json").read_bytes())["root_package_pin_bound"] is False
