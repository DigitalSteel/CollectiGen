"""EDIT-01 centered landscape 4:3 crop: one exact box, no resampling, no writes on preview.

The Manual resize surface keeps its centered square crop unchanged and gains a
second, explicit landscape 4:3 crop. These tests pin the retained box and
margins for landscape and portrait sources, the byte-exact retained pixels,
the untouched original family, the no-op and undersized refusals, the retained
square recipe identity, preview-write silence, and the Qt action.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PIL import Image

from core.image_derivatives import (
    CROP_ADAPTER_ID,
    LANDSCAPE_4_3_CROP_ADAPTER_ID,
    DerivativeStore,
    _centered_landscape_4_3_box,
    preview_centered_landscape_4_3_crop,
    preview_centered_square_crop,
)

POLICY = {"lower_enabled": False, "lower_mp": 3.0, "upscale_target_mp": 4.0,
          "upper_enabled": False, "upper_mp": 9.0, "downscale_target_mp": 6.0}


def _short_work():
    return Path(tempfile.mkdtemp(prefix="c43-", dir=Path.home().anchor))


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _family(base, size=(11, 7)):
    """Every pixel is distinct, so a retained box is provable pixel by pixel."""
    base.mkdir(parents=True, exist_ok=True)
    image = base / "asymmetric.png"
    picture = Image.new("RGB", size)
    for y in range(size[1]):
        for x in range(size[0]):
            picture.putpixel((x, y), (20 + x * 20, 30 + y * 25, 5 + x * 3 + y * 11))
    picture.save(image)
    (base / "asymmetric.txt").write_text("asymmetric, centered 4:3 crop\n", encoding="utf-8")
    (base / "asymmetric.tags.json").write_text(json.dumps({"tags": ["crop43"]}), encoding="utf-8")
    return image


def _snapshot(folder):
    return {p.name: (p.stat().st_size, _digest(p))
            for p in sorted(Path(folder).iterdir()) if p.is_file()}


def test_box_is_exactly_four_by_three_and_centered_with_floored_margins():
    assert _centered_landscape_4_3_box((11, 7)) == (1, 0, 9, 6)
    assert _centered_landscape_4_3_box((12, 9)) == (0, 0, 12, 9)
    assert _centered_landscape_4_3_box((5, 8)) == (0, 2, 4, 5)
    assert _centered_landscape_4_3_box((15, 10)) == (1, 0, 13, 9)
    with pytest.raises(ValueError, match="too small"):
        _centered_landscape_4_3_box((3, 2))


def test_preview_binds_the_exact_box_and_writes_nothing():
    root = _short_work()
    try:
        source = _family(root / "source", size=(11, 7))
        before = _snapshot(source.parent)
        root_names = sorted(p.name for p in root.iterdir())
        versions = root / "versions"

        plan = preview_centered_landscape_4_3_crop(source, POLICY)

        assert sorted(p.name for p in root.iterdir()) == root_names
        assert not versions.exists()
        assert _snapshot(source.parent) == before
        assert plan["recipe"]["operation"] == "crop"
        assert plan["recipe"]["adapter"] == LANDSCAPE_4_3_CROP_ADAPTER_ID
        assert plan["recipe"]["anchor"] == "center"
        assert plan["recipe"]["aspect"] == "4:3"
        assert plan["recipe"]["output_format"] == "PNG"
        assert plan["source_size"] == [11, 7]
        assert plan["recipe"]["box"] == [1, 0, 9, 6]
        assert plan["recipe"]["retained_size"] == [8, 6]
        assert plan["recipe"]["discarded_margins"] == {
            "left": 1, "top": 0, "right": 2, "bottom": 1}
        assert plan["target_size"] == [8, 6]
        assert plan["target_size"][0] * 3 == plan["target_size"][1] * 4
        assert "4:3" in plan["effects"]
        assert "No resampling" in plan["effects"]
        assert DerivativeStore(versions).destination(plan).name.startswith("cropped-")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_execute_is_pixel_exact_and_the_original_family_is_untouched():
    root = _short_work()
    try:
        source = _family(root / "source", size=(11, 7))
        before = _snapshot(source.parent)
        store = DerivativeStore(root / "versions")
        plan = preview_centered_landscape_4_3_crop(source, POLICY)
        result = store.execute(plan, cancelled=lambda: False, guard=lambda: None)

        assert result["state"] == "verified"
        assert _snapshot(source.parent) == before
        with Image.open(source) as original, Image.open(result["output"]) as produced:
            produced.load()
            assert produced.size == (8, 6)
            assert produced.tobytes() == original.crop((1, 0, 9, 6)).tobytes()
            assert produced.getpixel((0, 0)) == original.getpixel((1, 0))
            assert produced.getpixel((7, 5)) == original.getpixel((8, 5))
            assert produced.getpixel((0, 0)) != original.getpixel((0, 0))
        version = Path(result["output"]).parent
        assert (version / "original.png").read_bytes() == source.read_bytes()
        annotation = json.loads(Path(result["output"]).with_suffix(".tags.json").read_text(encoding="utf-8"))
        assert annotation["review_status"] == "unreviewed"
        lineage = annotation["derivative_lineage"]["recipe"]
        assert lineage["aspect"] == "4:3"
        assert lineage["box"] == [1, 0, 9, 6]
        assert lineage["adapter"] == LANDSCAPE_4_3_CROP_ADAPTER_ID
        receipt = json.loads((version / "receipt.json").read_text(encoding="utf-8"))
        assert receipt["plan"]["recipe"]["box"] == [1, 0, 9, 6]
        assert receipt["plan"]["target_size"] == [8, 6]
        assert store.recover(plan["fingerprint"])["state"] == "verified"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_portrait_source_keeps_full_width_and_crops_top_and_bottom():
    root = _short_work()
    try:
        source = _family(root / "source", size=(5, 8))
        plan = preview_centered_landscape_4_3_crop(source, POLICY)
        assert plan["recipe"]["box"] == [0, 2, 4, 5]
        assert plan["recipe"]["discarded_margins"] == {
            "left": 0, "top": 2, "right": 1, "bottom": 3}
        result = DerivativeStore(root / "versions").execute(
            plan, cancelled=lambda: False, guard=lambda: None)
        with Image.open(source) as original, Image.open(result["output"]) as produced:
            produced.load()
            assert produced.size == (4, 3)
            assert produced.tobytes() == original.crop((0, 2, 4, 5)).tobytes()
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_exact_4_3_source_is_refused_instead_of_a_no_op_version():
    root = _short_work()
    try:
        source = _family(root / "source", size=(12, 9))
        with pytest.raises(ValueError, match="already 4:3"):
            preview_centered_landscape_4_3_crop(source, POLICY)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_undersized_source_is_refused():
    root = _short_work()
    try:
        source = _family(root / "source", size=(3, 2))
        with pytest.raises(ValueError, match="too small"):
            preview_centered_landscape_4_3_crop(source, POLICY)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_square_recipe_identity_is_retained_and_the_two_crops_differ():
    root = _short_work()
    try:
        source = _family(root / "source", size=(11, 7))
        square = preview_centered_square_crop(source, POLICY)
        wide = preview_centered_landscape_4_3_crop(source, POLICY)

        assert square["recipe"] == {
            "operation": "crop", "adapter": CROP_ADAPTER_ID,
            "revision": square["recipe"]["revision"], "model": None,
            "anchor": "center", "box": [2, 0, 9, 7],
            "retained_size": [7, 7],
            "discarded_margins": {"left": 2, "top": 0, "right": 2, "bottom": 0},
            "target_size": [7, 7],
            "policy": dict(POLICY), "output_format": "PNG",
            "review_policy": "new-image-unreviewed-v1",
        }
        assert "aspect" not in square["recipe"]
        assert wide["recipe"]["adapter"] != square["recipe"]["adapter"]
        assert wide["fingerprint"] != square["fingerprint"]
        store = DerivativeStore(root / "versions")
        assert store.destination(wide) != store.destination(square)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_tampered_box_is_rejected_before_any_write():
    root = _short_work()
    try:
        source = _family(root / "source", size=(11, 7))
        plan = preview_centered_landscape_4_3_crop(source, POLICY)
        tampered = json.loads(json.dumps(plan))
        tampered["recipe"]["box"] = [0, 0, 8, 6]
        with pytest.raises(ValueError, match="preview changed"):
            DerivativeStore(root / "versions").execute(
                tampered, cancelled=lambda: False, guard=lambda: None)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _wait(app, predicate, message, timeout=30.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError(message)


def test_qt_4_3_action_previews_the_retained_area_and_creates_the_crop():
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog

    root = _short_work()
    try:
        source = _family(root / "source", size=(11, 7))
        before = _snapshot(source.parent)
        app = _app()
        dialog = ResolutionDialog(
            BackgroundJobManager(), (source,), purpose="resize",
            settings_file=root / "resolution.json", guard=lambda *a, **k: None,
        )
        dialog.output_root.setText(str(root / "versions"))
        dialog.show()
        app.processEvents()

        assert dialog.crop_button.text() == "Square Crop (Center)"
        assert dialog.crop_43_button.isEnabled()
        assert "4:3" in dialog.crop_43_button.text()
        QTest.mouseClick(dialog.crop_43_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.plans), "4:3 crop preview never finished")

        plan = dialog.plans[0]
        assert plan["recipe"]["adapter"] == LANDSCAPE_4_3_CROP_ADAPTER_ID
        assert plan["target_size"] == [8, 6]
        preview = dialog.preview_text.toPlainText()
        assert "centered 4:3 landscape crop" in preview
        assert "11 × 7 → 8 × 6" in preview
        assert "retains x 1..9, y 0..6" in preview
        assert "1 px left, 2 px right, 0 px top, 1 px bottom" in preview
        assert LANDSCAPE_4_3_CROP_ADAPTER_ID in preview
        assert "centered square crop" not in preview
        assert dialog.execute_button.text() == "Create 4:3 Crops"
        assert dialog.execute_button.isEnabled()

        QTest.mouseClick(dialog.execute_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.results), "4:3 crop creation never finished")

        assert [row["state"] for row in dialog.results] == ["verified"]
        assert dialog.ingest_button.isEnabled()
        handed = []
        dialog.ingest_requested.connect(handed.append)
        QTest.mouseClick(dialog.ingest_button, Qt.LeftButton)
        app.processEvents()
        assert len(handed) == 1 and len(handed[0]) == 1
        exported = dict(handed[0][0].verify())
        assert Path(dialog.results[0]["output"]) in {Path(name) for name in exported}
        assert _snapshot(source.parent) == before
        with Image.open(source) as original, Image.open(dialog.results[0]["output"]) as produced:
            produced.load()
            assert produced.size == (8, 6)
            assert produced.tobytes() == original.crop((1, 0, 9, 6)).tobytes()

        # The square action still previews its own square, not the 4:3 box.
        QTest.mouseClick(dialog.crop_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.plans) and dialog.plans[0]["target_size"] == [7, 7],
              "square crop preview never replaced the 4:3 plan")
        assert dialog.plans[0]["recipe"]["adapter"] == CROP_ADAPTER_ID
        assert dialog.execute_button.text() == "Create Square Crops"
        assert _snapshot(source.parent) == before
    finally:
        shutil.rmtree(root, ignore_errors=True)
