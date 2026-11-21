"""Generated read-only input review; no model, destination or writer execution."""
from pathlib import Path
import json

import pytest

from core import training_merge_files as files
from core import training_merge_inspection as inspection
from test_training_experiments_merge import adapter_file


@pytest.mark.parametrize("operation", ["combine_loras", "blend_checkpoints", "bake_loras"])
def test_read_only_review_matches_existing_comparisons_without_destination(tmp_path, monkeypatch, operation):
    left = adapter_file(tmp_path, "left.safetensors")
    right = adapter_file(tmp_path, "right.safetensors", rank=2)
    before = [p.read_bytes() for p in (left, right)]
    preflight = files.preflight_merge([left, right], tmp_path / "not-created", operation=operation)
    monkeypatch.setattr(files.shutil, "disk_usage", lambda *_: pytest.fail("Inspection has no destination/capacity query"))
    monkeypatch.setattr(files, "execute_component_merge", lambda *_a, **_k: pytest.fail("Inspection must never execute"))
    review = inspection.inspect_merge_inputs([left, right], operation=operation)
    assert review.issues == preflight.issues
    assert review.output_ranks == preflight.output_ranks
    assert review.output_data_bytes == preflight.output_data_bytes
    assert review.inputs == preflight.inputs
    assert [p.read_bytes() for p in (left, right)] == before
    assert not (tmp_path / "not-created").exists()


@pytest.mark.parametrize("change,needle", [
    ({"module": "networks.lora_krea2"}, "Cross-family"),
    ({"base": "f" * 64}, "SHA-256 declarations"),
    ({"extra_metadata": {"source": r"D:\generated\private-model.safetensors"}}, "machine-local paths"),
    ({"module": "unsupported.module"}, "family declaration"),
])
def test_structural_holds_are_explicit_and_read_only(tmp_path, change, needle):
    left = adapter_file(tmp_path, "left.safetensors")
    right = adapter_file(tmp_path, "right.safetensors", rank=2, **change)
    before = [p.read_bytes() for p in (left, right)]
    review = inspection.inspect_merge_inputs([left, right])
    assert needle in "; ".join(review.issues)
    assert [p.read_bytes() for p in (left, right)] == before


@pytest.mark.parametrize("count", [0, 1, 5])
def test_invalid_count_refuses_before_file_access(count, monkeypatch):
    monkeypatch.setattr(inspection, "inspect_merge_file", lambda *_a, **_k: pytest.fail("Invalid scope must not read"))
    with pytest.raises(ValueError, match="two to four"):
        inspection.inspect_merge_inputs([Path("generated-no-read.safetensors")] * count)


def test_sources_changed_between_reads_are_refused(tmp_path, monkeypatch):
    left = adapter_file(tmp_path, "left.safetensors")
    right = adapter_file(tmp_path, "right.safetensors", rank=2)
    original = inspection.inspect_merge_file
    def inspect(path, **kwargs):
        result = original(path, **kwargs)
        if path == right:
            adapter_file(tmp_path, "left.safetensors", up_value=9.0)
        return result
    monkeypatch.setattr(inspection, "inspect_merge_file", inspect)
    with pytest.raises(ValueError, match="changed during inspection"):
        inspection.inspect_merge_inputs([left, right])
    assert sorted(p.name for p in tmp_path.iterdir()) == ["left.safetensors", "right.safetensors"]


def test_cancellation_refuses_before_read(monkeypatch):
    monkeypatch.setattr(inspection, "inspect_merge_file", lambda *_a, **_k: pytest.fail("Cancelled scope must not read"))
    with pytest.raises(InterruptedError):
        inspection.inspect_merge_inputs(["generated-a", "generated-b"], should_cancel=lambda: True)


@pytest.mark.parametrize("variant,needle", [("half", "F32 only"), ("targets", "target sets")])
def test_precision_and_target_layout_holds_reach_inspection(tmp_path, variant, needle):
    left = adapter_file(tmp_path, "left.safetensors")
    right = adapter_file(tmp_path, "right.safetensors", rank=2)
    raw = right.read_bytes(); length = int.from_bytes(raw[:8], "little")
    header = json.loads(raw[8:8 + length]); payload = raw[8 + length:]
    if variant == "half":
        for name, row in header.items():
            if name != "__metadata__":
                row["dtype"] = "F16"
                row["data_offsets"] = [offset // 2 for offset in row["data_offsets"]]
        payload = payload[:len(payload) // 2]
    else:
        header = {name.replace("blocks_0_attention_wq", "other_target"): row for name, row in header.items()}
    encoded = json.dumps(header).encode()
    right.write_bytes(len(encoded).to_bytes(8, "little") + encoded + payload)
    before = [p.read_bytes() for p in (left, right)]
    review = inspection.inspect_merge_inputs([left, right])
    assert needle in "; ".join(review.issues)
    assert [p.read_bytes() for p in (left, right)] == before
