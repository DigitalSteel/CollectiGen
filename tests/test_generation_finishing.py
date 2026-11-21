from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image
import pytest

from core.generation_finishing import (execute_generation_finish,
    discover_generation_finishes, inspect_generation_finish_source, preview_generation_finish,
    verified_generation_refinement, verify_generation_finish)


def source(tmp_path):
    root = tmp_path / "generation"
    path = root / ("gen-" + "a" * 32) / "result.png"
    path.parent.mkdir(parents=True)
    Image.new("RGB", (64, 32), "navy").save(path)
    sidecar = path.with_suffix(".tags.json")
    sidecar.write_text(json.dumps({"schema_version": 6, "image": "result.png",
        "review_status": "unreviewed", "future": {"keep": [1, 2]}}), encoding="utf-8")
    expected = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (path, sidecar)}
    def verified():
        for member, digest in expected.items():
            if hashlib.sha256(member.read_bytes()).hexdigest() != digest:
                raise ValueError("Exact generation receipt changed")
        return [path]
    return root, path, verified


def test_faithful_finish_keeps_source_and_sidecar_and_requires_receipts(tmp_path):
    root, path, verified = source(tmp_path)
    original = path.read_bytes(), path.with_suffix(".tags.json").read_bytes()
    plan = preview_generation_finish(path, 128, 64, storage_root=root, verified_source=verified)
    assert not (root / "finishing").exists()
    assert plan["recipe"]["resampling"] == "LANCZOS"
    result = execute_generation_finish(plan, storage_root=root, verified_source=verified)
    assert result["state"] == "verified"
    assert (path.read_bytes(), path.with_suffix(".tags.json").read_bytes()) == original
    output = verify_generation_finish(result, storage_root=root, verified_source=verified)
    with Image.open(output) as image:
        assert image.size == (128, 64)
        assert image.info["collectigen_derivative"]
    assert json.loads(output.with_suffix(".tags.json").read_text())["future"] == {"keep": [1, 2]}
    assert output.parent.parent == root / "finishing"
    assert execute_generation_finish(plan, storage_root=root, verified_source=verified)["reused"]


def test_rejects_unrelated_path_wrong_ratio_and_stale_source(tmp_path):
    root, path, verified = source(tmp_path)
    other = tmp_path / "other.png"
    Image.new("RGB", (64, 32)).save(other)
    with pytest.raises(ValueError, match="retained generated result"):
        inspect_generation_finish_source(other, storage_root=root, verified_source=verified)
    with pytest.raises(ValueError, match="aspect ratio"):
        preview_generation_finish(path, 128, 65, storage_root=root, verified_source=verified)
    with pytest.raises(ValueError, match="different from the native"):
        preview_generation_finish(path, 64, 32, storage_root=root, verified_source=verified)
    plan = preview_generation_finish(path, 128, 64, storage_root=root, verified_source=verified)
    path.with_suffix(".tags.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="receipt changed"):
        execute_generation_finish(plan, storage_root=root, verified_source=verified)
    assert not (root / "finishing").exists()


def test_recheck_derivative_and_parent_before_ingest(tmp_path):
    root, path, verified = source(tmp_path)
    plan = preview_generation_finish(path, 128, 64, storage_root=root, verified_source=verified)
    result = execute_generation_finish(plan, storage_root=root, verified_source=verified)
    Path(result["output"]).write_bytes(b"tampered")
    with pytest.raises(ValueError, match="changed|differs"):
        verify_generation_finish(result, storage_root=root, verified_source=verified)


def test_refinement_is_only_a_source_bound_remix_intent(tmp_path):
    root, path, verified = source(tmp_path)
    intent = verified_generation_refinement(path, 256, 128,
        storage_root=root, verified_source=verified)
    assert intent["task"] == "remix" and intent["strength"] == .25
    assert intent["output_goal"] == {"schema_id": "collectigen.output-goal.v1",
        "final_width": 256, "final_height": 128, "detail_preference": "generative"}
    assert intent["source_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert not (root / "finishing").exists()


def test_native_size_refinement_is_remix_without_a_resize_plan(tmp_path):
    root, path, verified = source(tmp_path)
    with Image.open(path) as image:
        image.resize((128, 64)).save(path)
    expected = hashlib.sha256(path.read_bytes()).hexdigest()
    verified = lambda: [path] if hashlib.sha256(path.read_bytes()).hexdigest() == expected else []
    intent = verified_generation_refinement(path, 128, 64,
        storage_root=root, verified_source=verified)
    assert intent["task"] == "remix"
    assert intent["output_goal"]["final_width"] == 128
    assert intent["output_goal"]["final_height"] == 64
    with pytest.raises(ValueError, match="different from the native"):
        preview_generation_finish(path, 128, 64, storage_root=root, verified_source=verified)
    assert not (root / "finishing").exists()


def test_bounded_saved_version_discovery_rechecks_exact_source(tmp_path):
    root, path, verified = source(tmp_path)
    plan = preview_generation_finish(path, 128, 64,
        storage_root=root, verified_source=verified)
    result = execute_generation_finish(plan, storage_root=root,
                                       verified_source=verified)
    found = discover_generation_finishes(root, (path,), verified)
    assert [item["fingerprint"] for item in found["versions"][path]] == [result["fingerprint"]]
    with pytest.raises(InterruptedError, match="cancelled"):
        discover_generation_finishes(root, (path,), verified, cancelled=lambda: True)
    Path(result["output"]).write_bytes(b"stale")
    stale = discover_generation_finishes(root, (path,), verified)
    assert not stale["versions"][path] and stale["unavailable"] == 1
