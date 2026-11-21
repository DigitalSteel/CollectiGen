"""Exercise public staging without freezing or executing a component."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path

import pytest


@pytest.fixture
def preparer():
    path = Path(os.environ["COLLECTIGEN_MANAGER_PREPARER"]).resolve(strict=True)
    spec = importlib.util.spec_from_file_location("reviewed_manager_preparer", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.mark.parametrize(
    ("tool", "declared", "listed", "changed", "error"),
    [
        ("training_preflight_worker.py", True, True, False, None),
        ("training_dataset_package.json", True, True, False, None),
        ("unrelated.json", False, True, False, "outside_stock_application_source_scope"),
        ("training_dataset_package.json", True, False, False, "frozen_subset_not_declared_public_source"),
        ("training_preflight_worker.py", True, True, True, "reviewed_public_source_changed"),
        ("private_worker.py", True, True, False, "private_QA_source_excluded"),
    ],
)
def test_runtime_tools_need_exact_public_admission(
    tmp_path, preparer, tool, declared, listed, changed, error
):
    root = tmp_path / "export"
    name = f"tools/{tool}"
    entries = [
        "core/manager_launch_owner.py",
        "suite_core/manager/bootstrap_entry.py",
        "suite_core/manager/entry_binding.py",
        "suite_core/manager/frozen_entry.py",
        "suite_core/manager/launcher_main.py",
    ]
    files = {entry: b"# synthetic source\n" for entry in entries}
    files[name] = b"{}\n" if tool.endswith(".json") else b"# synthetic tool\n"
    manifest_name = "suite_core/manager/MODULE_MANIFEST.json"
    files[manifest_name] = json.dumps({
        "software_version": "0.5.1-alpha.1",
        "runtime_files": entries + ([name] if declared else []),
    }).encode()
    for relative, raw in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    inventory = json.dumps({
        "schema_version": 1,
        "manifest_excludes_self": True,
        "files": {
            relative: {"size_bytes": len(raw), "sha256": digest(raw)}
            for relative, raw in files.items() if listed or relative != name
        },
    }).encode()
    (root / "public-source.json").write_bytes(inventory)
    subset = json.dumps({
        "schema": 1,
        "source_rows": [
            {"path": relative, "bytes": len(raw), "sha256": digest(raw)}
            for relative, raw in files.items()
        ],
    }).encode()
    subset_path = tmp_path / "subset.json"
    subset_path.write_bytes(subset)
    if changed:
        (root / name).write_bytes(b"# different bytes\n")
    output = tmp_path / "prepared"
    args = dict(
        public_inventory_sha256=digest(inventory),
        frozen_sources=subset_path,
        frozen_sources_sha256=digest(subset),
        manifest_sha256=digest(files[manifest_name]),
    )
    if error:
        with pytest.raises(ValueError, match=error):
            preparer.prepare_public_stage(root, output, **args)
        assert not output.exists()
    else:
        stage = preparer.prepare_public_stage(root, output, **args)
        assert (stage / "source" / name).read_bytes() == files[name]
        assert json.loads((stage / "STAGE.json").read_bytes())["root_package_pin_bound"] is False
    if not tool.startswith("private_"):
        with pytest.raises(ValueError, match="outside_stock_application_source_scope"):
            preparer.safe_source(root, name)
