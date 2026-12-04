from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
from pathlib import Path

from PIL import Image, PngImagePlugin
import pytest

from core.image_derivatives import DerivativeIngestHandoff, DerivativeStore, preview_resize
from core.resolution_policy import ResolutionPolicy
from core.resolution_workflow import execute_resize_batch, load_resolution_settings, save_resolution_settings


def source(tmp_path, name="source.png", mode="RGBA"):
    image = tmp_path / name
    png = PngImagePlugin.PngInfo()
    png.add_itxt("parameters", "exact raw generator payload \nunknown: preserved")
    png.add_itxt("workflow", '{"unknown":[1,2]}')
    Image.new(mode, (40, 20), 123).save(image, pnginfo=png)
    image.with_suffix(".tags.json").write_text(json.dumps({"schema_version": 6, "image": name,
        "sdxl_tags": ["synthetic"], "plain_language": ["Synthetic only."], "review_status": "reviewed",
        "source": {"raw": "unknown"}, "future": {"retain": [1, 2]}, "file_identity": {"old": True},
        "projection_state": {"txt": {"old": True}}}), encoding="utf-8")
    image.with_suffix(".txt").write_bytes(b"exact synthetic caption\r\n")
    return image


def plan(path, **kwargs):
    return preview_resize(path, (80, 40), asdict(ResolutionPolicy()), **kwargs)


def snapshot(path):
    return {p.name: p.read_bytes() for p in path.parent.iterdir() if p.is_file()}


def test_exact_source_protection_metadata_knowledge_alpha_and_inventory_family(tmp_path):
    path = source(tmp_path)
    original = snapshot(path)
    preview = plan(path)
    assert preview["recipe"]["review_policy"] == "new-image-unreviewed-v1"
    store = DerivativeStore(tmp_path / "versions")
    result = store.execute(preview)
    assert result["state"] == "verified" and not result["reused"]
    assert snapshot(path) == original
    output = Path(result["output"])
    with Image.open(output) as image:
        assert image.size == (80, 40) and image.mode == "RGBA"
        assert image.info["parameters"] == "exact raw generator payload \nunknown: preserved"
        lineage = json.loads(image.info["collectigen_derivative"])
        assert lineage["parent_sha256"] == hashlib.sha256(original["source.png"]).hexdigest()
        assert str(tmp_path) not in json.dumps(lineage)
    annotation = json.loads(output.with_suffix(".tags.json").read_text())
    assert json.loads(original["source.tags.json"])["review_status"] == "reviewed"
    assert annotation["review_status"] == "unreviewed"
    assert annotation["sdxl_tags"] == ["synthetic"]
    assert annotation["future"] == {"retain": [1, 2]}
    assert annotation["projection_state"] == {} and annotation["file_identity"] == {}
    assert output.with_suffix(".txt").read_bytes() == original["source.txt"]
    from core.verified_transfer import VerifiedTransferEngine
    assert set(VerifiedTransferEngine.related_files(output)) == {output, output.with_suffix(".tags.json"), output.with_suffix(".txt")}
    assert store.execute(preview)["reused"]
    assert DerivativeStore(store.root).recover(preview["fingerprint"])["state"] == "verified"


def test_legacy_reviewed_derivative_remains_recoverable_but_cannot_return_as_new(tmp_path):
    path = source(tmp_path)
    store = DerivativeStore(tmp_path / "versions")
    result = store.execute(plan(path))
    output = Path(result["output"])
    sidecar = output.with_suffix(".tags.json")
    annotation = json.loads(sidecar.read_text(encoding="utf-8"))
    annotation["review_status"] = "reviewed"
    sidecar.write_text(json.dumps(annotation), encoding="utf-8")
    receipt_path = output.parent / "receipt.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    receipt["files"][sidecar.name] = hashlib.sha256(sidecar.read_bytes()).hexdigest()
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    legacy = store.recover(result["fingerprint"])
    assert legacy["state"] == "verified"
    handoff = DerivativeIngestHandoff.from_verified_result(legacy)
    before = snapshot(output)
    with pytest.raises(ValueError, match="earlier review status"):
        handoff.check_review_status()
    with pytest.raises(ValueError, match="earlier review status"):
        handoff.verify()
    assert snapshot(output) == before
    assert store.undo(result["fingerprint"])["state"] == "undone"
    assert store.restore(result["fingerprint"])["state"] == "verified"
    assert snapshot(output) == before


@pytest.mark.parametrize("member", ("image", "sidecar", "text", "receipt"))
def test_saved_version_handoff_never_adopts_changed_bytes(tmp_path, member):
    path = source(tmp_path)
    store = DerivativeStore(tmp_path / "versions")
    result = store.execute(plan(path))
    handoff = DerivativeIngestHandoff.from_verified_result(result)
    assert len(handoff.verify()) == 3
    output = Path(result["output"])
    target = {"image": output, "sidecar": output.with_suffix(".tags.json"),
              "text": output.with_suffix(".txt"), "receipt": output.parent / "receipt.json"}[member]
    if member == "receipt":
        target.write_text(json.dumps(json.loads(target.read_text(encoding="utf-8")), indent=2),
                          encoding="utf-8")
        assert store.recover(result["fingerprint"])["state"] == "verified"
    else:
        target.write_bytes(target.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="changed after verification"):
        handoff.verify()


@pytest.mark.parametrize("suffix", [".png", ".tags.json", ".txt", ".xmp"])
def test_stale_family_refuses_without_output(tmp_path, suffix):
    path = source(tmp_path)
    preview = plan(path)
    path.with_suffix(suffix).write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed after preview"):
        DerivativeStore(tmp_path / "versions").execute(preview)
    assert not (tmp_path / "versions").exists()


def test_stale_after_transform_and_cancel_leave_original_unchanged(tmp_path):
    path = source(tmp_path)
    preview = plan(path)
    store = DerivativeStore(tmp_path / "versions")
    count = 0
    def guard():
        nonlocal count
        count += 1
        if count == 2:
            path.with_suffix(".txt").write_bytes(b"external edit")
    with pytest.raises(ValueError, match="changed while resizing"):
        store.execute(preview, guard=guard)
    assert not store.destination(preview).exists()
    assert path.with_suffix(".txt").read_bytes() == b"external edit"
    assert list(store.root.iterdir()) == []
    preview = plan(path)
    result = store.execute(preview, cancelled=lambda: True)
    assert result["state"] == "cancelled"
    assert store.recover(preview["fingerprint"])["state"] == "unpublished"


def test_collision_and_changed_result_fail_closed(tmp_path):
    path = source(tmp_path)
    preview = plan(path)
    store = DerivativeStore(tmp_path / "versions")
    result = store.execute(preview)
    Path(result["output"]).write_bytes(b"external new bytes")
    with pytest.raises(ValueError, match="changed"):
        store.execute(preview)
    with pytest.raises(ValueError, match="changed"):
        store.undo(preview["fingerprint"])
    assert Path(result["output"]).read_bytes() == b"external new bytes"


def test_undo_restore_and_force_are_independent_versions(tmp_path):
    path = source(tmp_path)
    preview = plan(path)
    store = DerivativeStore(tmp_path / "versions")
    first = store.execute(preview)
    assert store.undo(preview["fingerprint"])["state"] == "undone"
    assert not Path(first["output"]).exists()
    assert store.restore(preview["fingerprint"])["state"] == "verified"
    forced = plan(path, force=True)
    assert forced["fingerprint"] != preview["fingerprint"]
    second = store.execute(forced)
    assert Path(first["output"]).is_file() and Path(second["output"]).is_file()
    assert len(store.history()) == 2


def test_derivative_chaining_requires_explicit_review(tmp_path):
    path = source(tmp_path)
    result = DerivativeStore(tmp_path / "versions").execute(plan(path))
    output = Path(result["output"])
    with pytest.raises(ValueError, match="already a derivative"):
        preview_resize(output, (160, 80), {})
    assert preview_resize(output, (160, 80), {}, allow_derivative=True)["allow_derivative"]


def test_full_destination_and_write_failure_preserve_source(tmp_path, monkeypatch):
    import core.image_derivatives as module
    path = source(tmp_path)
    before = snapshot(path)
    store = DerivativeStore(tmp_path / "versions")
    monkeypatch.setattr(module.shutil, "disk_usage", lambda _: type("Usage", (), {"free": 0})())
    with pytest.raises(ValueError, match="Insufficient space"):
        store.execute(plan(path))
    assert snapshot(path) == before


def test_tampered_plan_and_unsafe_receipt_rejected(tmp_path):
    path = source(tmp_path)
    preview = plan(path)
    preview["target_size"] = [1, 1]
    with pytest.raises(ValueError, match="preview changed"):
        DerivativeStore(tmp_path / "versions").execute(preview)
    store = DerivativeStore(tmp_path / "versions")
    preview = plan(path)
    result = store.execute(preview)
    receipt_path = Path(result["output"]).parent / "receipt.json"
    receipt = json.loads(receipt_path.read_text())
    receipt["files"]["../outside"] = "0" * 64
    receipt_path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="unsafe"):
        store.recover(preview["fingerprint"])


def test_animated_palette_and_bad_aspect_refused(tmp_path):
    path = tmp_path / "animated.gif"
    Image.new("RGB", (10, 10)).save(path, save_all=True, append_images=[Image.new("RGB", (10, 10), "white")])
    with pytest.raises(ValueError, match="multi-frame"):
        preview_resize(path, (20, 20), {})
    path = source(tmp_path)
    with pytest.raises(ValueError, match="aspect ratio"):
        preview_resize(path, (80, 80), {})


def test_exif_orientation_and_jpeg_explicit_png_conversion(tmp_path):
    path = tmp_path / "oriented.jpg"
    exif = Image.Exif()
    exif[274] = 6
    exif[305] = "Synthetic software evidence"
    exif[40962], exif[40963] = (40, 20)
    Image.new("RGB", (40, 20), "red").save(path, exif=exif)
    preview = preview_resize(path, (40, 80), {})
    assert preview["source_size"] == [20, 40]
    result = DerivativeStore(tmp_path / "versions").execute(preview)
    with Image.open(result["output"]) as image:
        assert image.size == (40, 80)
        assert image.getexif().get(274, 1) == 1
        assert image.getexif()[305] == "Synthetic software evidence"
        assert (image.getexif()[40962], image.getexif()[40963]) == (40, 80)


def test_missing_protected_manifest_member_and_unlisted_file_refuse_recovery(tmp_path):
    path = source(tmp_path)
    store = DerivativeStore(tmp_path / "versions")
    preview = plan(path)
    result = store.execute(preview)
    receipt_path = Path(result["output"]).parent / "receipt.json"
    original = receipt_path.read_bytes()
    receipt = json.loads(original)
    receipt["files"].pop("original.txt")
    receipt_path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="Protected source family"):
        store.recover(preview["fingerprint"])
    receipt_path.write_bytes(original)
    (receipt_path.parent / "unexpected.txt").write_text("external")
    with pytest.raises(ValueError, match="unexpected files"):
        store.undo(preview["fingerprint"])


def test_policy_stale_save_does_not_replace_newer_preferences(tmp_path):
    settings = tmp_path / "settings.json"
    original = load_resolution_settings(settings)
    updated = {**original, "policy": {**original["policy"], "lower_mp": 2}}
    save_resolution_settings(updated, settings, expected=original)
    with pytest.raises(ValueError, match="changed elsewhere"):
        save_resolution_settings(original, settings, expected=original)
    assert load_resolution_settings(settings)["policy"]["lower_mp"] == 2


def test_batch_partial_failure_and_settings_off_by_default(tmp_path):
    first = source(tmp_path, "first.png")
    second = source(tmp_path, "second.png")
    plans = [plan(first), plan(second)]
    second.with_suffix(".txt").write_bytes(b"external edit")
    results = execute_resize_batch(plans, tmp_path / "versions")
    assert [r["state"] for r in results] == ["verified", "failed"]
    settings = tmp_path / "settings.json"
    value = load_resolution_settings(settings)
    assert not value["automatic_upscale"] and not value["automatic_downscale"]
    value["automatic_upscale"] = True
    with pytest.raises(ValueError, match="destination"):
        save_resolution_settings(value, settings)
    value["upscale_output_root"] = str(tmp_path / "versions")
    save_resolution_settings(value, settings)
    assert load_resolution_settings(settings)["automatic_upscale"]


def test_two_versions_return_through_normal_ingest_without_name_collisions(tmp_path):
    from core import IngestImportPlanningService, MoveHistoryService, LibraryProfile, LibraryProfileRegistry, LibraryRole
    ingest = tmp_path / "ingest"
    ingest.mkdir()
    store = DerivativeStore(tmp_path / "versions")
    sources = [source(tmp_path, "first.png"), source(tmp_path, "second.png")]
    results = [store.execute(plan(p)) for p in sources]
    outputs = [Path(r["output"]) for r in results]
    assert all(json.loads(path.with_suffix(".tags.json").read_text())["review_status"] == "unreviewed"
               for path in outputs)
    assert outputs[0].name != outputs[1].name
    registry = LibraryProfileRegistry((LibraryProfile.create("Synthetic test scope", tmp_path, LibraryRole.NETWORK_SHARED),))
    moves = MoveHistoryService(tmp_path / "move-history.json")
    planner = IngestImportPlanningService(ingest, library_registry=registry, transfers=moves)
    preview = planner.preview_files(outputs)
    assert len(preview.items) == 2 and not preview.errors
    for item in preview.items:
        assert item.ready_for("copy")
        moves.copy(item.source, ingest, preview=item.copy_plan, collision_policy="error", boundary_decision=preview.boundary_decision)
        copied = ingest / item.source.name
        assert copied.read_bytes() == item.source.read_bytes()
        annotation = json.loads(copied.with_suffix(".tags.json").read_text())
        assert annotation["derivative_lineage"]["parent_sha256"]
    assert all(p.is_file() for p in sources + outputs)
