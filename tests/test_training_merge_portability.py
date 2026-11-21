"""Generated Merge metadata only; no installed model or runtime access."""
import json

import pytest

from core.training_merge import capability
from core.training_merge_files import inspect_merge_file, preflight_merge, execute_component_merge
from test_training_experiments_merge import adapter_file


@pytest.mark.parametrize("metadata", [
    {"source": r"D:\generated-workspace\source\model.safetensors"},
    {"source": r"\\generated-host\share\model.safetensors"},
    {"source": "/generated-workspace/source/model.safetensors"},
    {r"D:\generated-workspace\metadata-key": "portable value"},
    {"nested": json.dumps({"source": r"D:\generated-workspace\source\model.safetensors"})},
])
def test_local_metadata_holds_before_output_without_echoing_values(tmp_path, metadata):
    left = adapter_file(tmp_path, "left.safetensors", extra_metadata=metadata)
    right = adapter_file(tmp_path, "right.safetensors", rank=2)
    before = [p.read_bytes() for p in (left, right)]
    inspection = inspect_merge_file(left)
    assert any("machine-local paths" in issue for issue in inspection.issues)
    plan = preflight_merge([left, right], tmp_path / "new")
    assert not plan.component_ready
    assert "generated-workspace" not in "; ".join(plan.issues)
    assert "generated-host" not in "; ".join(plan.issues)
    with pytest.raises(ValueError, match="held"):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint)
    assert not plan.destination.exists()
    assert [p.read_bytes() for p in (left, right)] == before


def test_portable_unknown_metadata_and_source_url_remain_lossless(tmp_path):
    metadata = {"unknown": "retain exact generated note", "source": "https://example.invalid/models/generated/file"}
    left = adapter_file(tmp_path, "left.safetensors", extra_metadata=metadata)
    right = adapter_file(tmp_path, "right.safetensors", rank=2)
    before = [p.read_bytes() for p in (left, right)]
    plan = preflight_merge([left, right], tmp_path / "new")
    assert plan.component_ready
    output = execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint)
    inspection = inspect_merge_file(output)
    header = json.loads(inspection.header)
    embedded = json.loads(header["__metadata__"]["collectigen_merge_provenance"])
    prepared = json.loads((output.parent / "prepared.json").read_bytes())
    complete = json.loads((output.parent / "complete.json").read_bytes())
    assert embedded == prepared
    assert {k:v for k,v in complete.items() if k != "output_id"} == prepared
    for key, value in metadata.items():
        assert embedded["inputs"][0]["metadata"][key] == value
    assert [p.read_bytes() for p in (left, right)] == before
    assert capability("anima", "combine_loras").status == "unqualified"
    assert capability("krea2", "combine_loras").status == "unqualified"


def test_bounded_reader_holds_oversize_changed_source(tmp_path):
    from core.training_merge_files import _load_small, MAX_FILE_BYTES
    left = adapter_file(tmp_path, "left.safetensors")
    inspection = inspect_merge_file(left)
    left.write_bytes(left.read_bytes() + b"x" * MAX_FILE_BYTES)
    before = left.read_bytes()
    with pytest.raises(RuntimeError, match="size bound"):
        _load_small(inspection)
    assert left.read_bytes() == before
