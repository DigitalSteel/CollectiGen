"""EDIT-01 centered square crop: one manual square version, originals preserved.

The Manual resize surface gains exactly one explicit crop action: the largest
square that fits, anchored at the center. These tests pin the retained box and
margins for both landscape and portrait sources, the byte-exact retained pixels,
the immutable original family, the neighbouring rotate/flip/resize distinction,
cancellation, stale inputs, the derivative guard and the Qt action.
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
    DerivativeIngestHandoff,
    DerivativeStore,
    _centered_square_box,
    preview_centered_square_crop,
    preview_horizontal_flip,
    preview_resize,
    preview_rotation,
)

POLICY = {"lower_enabled": False, "lower_mp": 3.0, "upscale_target_mp": 4.0,
          "upper_enabled": False, "upper_mp": 9.0, "downscale_target_mp": 6.0}


def _short_work():
    """A short absolute root: fingerprint folder names are 64 characters."""
    return Path(tempfile.mkdtemp(prefix="cc-", dir=Path.home().anchor))


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _family(base, size=(8, 5), orientation=None):
    """Write a family whose every pixel is distinct, so a crop is provable."""
    base.mkdir(parents=True, exist_ok=True)
    image = base / "asymmetric.png"
    picture = Image.new("RGB", size)
    for y in range(size[1]):
        for x in range(size[0]):
            picture.putpixel((x, y), (20 + x * 25, 30 + y * 25, 5 + x * 3 + y * 11))
    if orientation is not None:
        exif = picture.getexif()
        exif[274] = orientation
        picture.save(image, exif=exif.tobytes())
    else:
        picture.save(image)
    (base / "asymmetric.txt").write_text("asymmetric, centered square crop\n", encoding="utf-8")
    (base / "asymmetric.tags.json").write_text(
        json.dumps({"tags": ["crop"]}), encoding="utf-8")
    return image


def _snapshot(folder):
    return {p.name: (p.stat().st_size, _digest(p))
            for p in sorted(Path(folder).iterdir()) if p.is_file()}


def test_landscape_crop_keeps_the_centered_square_and_floored_left_margin():
    root = _short_work()
    try:
        source = _family(root / "source", size=(8, 5))
        store = DerivativeStore(root / "versions")
        plan = preview_centered_square_crop(source, POLICY)

        assert plan["recipe"]["operation"] == "crop"
        assert plan["recipe"]["adapter"] == "collectigen.pillow.centersquarecrop.v1"
        assert plan["recipe"]["anchor"] == "center"
        assert plan["recipe"]["output_format"] == "PNG"
        assert plan["source_size"] == [8, 5]
        assert plan["target_size"] == [5, 5]
        # 3 extra columns split as one left and two right: floor, not round.
        assert plan["recipe"]["box"] == [1, 0, 6, 5]
        assert plan["recipe"]["retained_size"] == [5, 5]
        assert plan["recipe"]["discarded_margins"] == {
            "left": 1, "top": 0, "right": 2, "bottom": 0}
        assert "1 px left, 2 px right" in plan["effects"]
        assert store.destination(plan).name.startswith("cropped-")
        assert store.destination(plan).suffix == ".png"

        result = store.execute(plan, cancelled=lambda: False, guard=lambda: None)

        assert result["state"] == "verified"
        with Image.open(source) as original, Image.open(result["output"]) as produced:
            produced.load()
            assert produced.size == (5, 5)
            assert produced.tobytes() == original.crop((1, 0, 6, 5)).tobytes()
            # The first retained column is source x=1, not x=0 or x=2.
            assert produced.getpixel((0, 0)) == original.getpixel((1, 0))
            assert produced.getpixel((4, 4)) == original.getpixel((5, 4))
            assert produced.getpixel((0, 0)) != original.getpixel((0, 0))
        receipt = json.loads((Path(result["output"]).parent / "receipt.json").read_text(encoding="utf-8"))
        assert receipt["plan"]["recipe"]["operation"] == "crop"
        assert receipt["plan"]["recipe"]["box"] == [1, 0, 6, 5]
        assert receipt["plan"]["target_size"] == [5, 5]
        assert DerivativeStore(root / "versions").recover(plan["fingerprint"])["state"] == "verified"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_portrait_crop_uses_the_same_floor_rule_on_rows():
    root = _short_work()
    try:
        source = _family(root / "source", size=(5, 8))
        store = DerivativeStore(root / "versions")
        plan = preview_centered_square_crop(source, POLICY)
        assert plan["source_size"] == [5, 8]
        assert plan["target_size"] == [5, 5]
        assert plan["recipe"]["box"] == [0, 1, 5, 6]
        assert plan["recipe"]["discarded_margins"] == {
            "left": 0, "top": 1, "right": 0, "bottom": 2}

        result = store.execute(plan, cancelled=lambda: False, guard=lambda: None)
        assert result["state"] == "verified"
        with Image.open(source) as original, Image.open(result["output"]) as produced:
            produced.load()
            assert produced.size == (5, 5)
            assert produced.tobytes() == original.crop((0, 1, 5, 6)).tobytes()
            assert produced.getpixel((0, 0)) == original.getpixel((0, 1))
            assert produced.getpixel((4, 4)) == original.getpixel((4, 5))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_centered_box_helper_is_symmetric_for_even_margins():
    assert _centered_square_box((8, 5)) == (1, 0, 6, 5)
    assert _centered_square_box((7, 5)) == (1, 0, 6, 5)
    assert _centered_square_box((5, 8)) == (0, 1, 5, 6)
    assert _centered_square_box((10, 10)) == (0, 0, 10, 10)


def test_original_family_is_immutable_and_lineage_records_the_crop():
    root = _short_work()
    try:
        source = _family(root / "source")
        before = _snapshot(source.parent)
        plan = preview_centered_square_crop(source, POLICY)
        result = DerivativeStore(root / "versions").execute(
            plan, cancelled=lambda: False, guard=lambda: None)
        assert result["state"] == "verified"
        assert _snapshot(source.parent) == before
        version = Path(result["output"]).parent
        assert (version / "original.png").read_bytes() == source.read_bytes()
        assert (version / "original.txt").read_bytes() == (source.parent / "asymmetric.txt").read_bytes()
        assert (version / "original.tags.json").read_bytes() == (source.parent / "asymmetric.tags.json").read_bytes()
        annotation = json.loads(Path(result["output"]).with_suffix(".tags.json").read_text(encoding="utf-8"))
        assert annotation["review_status"] == "unreviewed"
        lineage = annotation["derivative_lineage"]["recipe"]
        assert lineage["operation"] == "crop"
        assert lineage["anchor"] == "center"
        assert lineage["box"] == [1, 0, 6, 5]
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_already_square_source_is_refused_instead_of_a_no_op_version():
    root = _short_work()
    try:
        source = _family(root / "source", size=(5, 5))
        with pytest.raises(ValueError, match="already square"):
            preview_centered_square_crop(source, POLICY)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_cancel_leaves_no_published_version():
    root = _short_work()
    try:
        source = _family(root / "source")
        before = _snapshot(source.parent)
        store = DerivativeStore(root / "versions")
        plan = preview_centered_square_crop(source, POLICY)
        result = store.execute(plan, cancelled=lambda: True, guard=lambda: None)
        assert result["state"] == "cancelled"
        assert _snapshot(source.parent) == before
        folders = [p for p in (root / "versions").iterdir() if p.is_dir()] if (root / "versions").exists() else []
        assert folders == []
        assert store.recover(plan["fingerprint"])["state"] == "unpublished"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_stale_source_after_preview_is_rejected():
    root = _short_work()
    try:
        source = _family(root / "source")
        plan = preview_centered_square_crop(source, POLICY)
        Image.new("RGB", (8, 5), (200, 40, 40)).save(source)
        with pytest.raises(ValueError, match="changed after preview"):
            DerivativeStore(root / "versions").execute(
                plan, cancelled=lambda: False, guard=lambda: None)
        assert DerivativeStore(root / "versions").recover(plan["fingerprint"])["state"] == "unpublished"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_tampered_crop_box_is_rejected_before_any_write():
    root = _short_work()
    try:
        source = _family(root / "source")
        plan = preview_centered_square_crop(source, POLICY)
        tampered = json.loads(json.dumps(plan))
        tampered["recipe"]["box"] = [0, 0, 5, 5]
        with pytest.raises(ValueError, match="preview changed"):
            DerivativeStore(root / "versions").execute(
                tampered, cancelled=lambda: False, guard=lambda: None)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_neighbouring_flip_rotate_and_resize_stay_distinct_from_the_crop():
    root = _short_work()
    try:
        source = _family(root / "source", size=(8, 5))
        before = _snapshot(source.parent)
        store = DerivativeStore(root / "versions")
        crop = preview_centered_square_crop(source, POLICY)
        mirror = preview_horizontal_flip(source, POLICY)
        rotation = preview_rotation(source, POLICY)
        resize = preview_resize(source, (4, 2), POLICY)
        assert len({crop["fingerprint"], mirror["fingerprint"],
                    rotation["fingerprint"], resize["fingerprint"]}) == 4
        assert store.destination(crop).name.startswith("cropped-")
        assert store.destination(mirror).name.startswith("flipped-")
        assert store.destination(rotation).name.startswith("rotated-")
        assert store.destination(resize).name.startswith("resized-")

        cropped = store.execute(crop, cancelled=lambda: False, guard=lambda: None)
        flipped = store.execute(mirror, cancelled=lambda: False, guard=lambda: None)
        turned = store.execute(rotation, cancelled=lambda: False, guard=lambda: None)
        shrunk = store.execute(resize, cancelled=lambda: False, guard=lambda: None)
        assert {cropped["state"], flipped["state"], turned["state"], shrunk["state"]} == {"verified"}
        assert len({cropped["output"], flipped["output"], turned["output"], shrunk["output"]}) == 4
        with Image.open(cropped["output"]) as crop_image, \
                Image.open(flipped["output"]) as flip_image, \
                Image.open(turned["output"]) as turn_image:
            crop_image.load(); flip_image.load(); turn_image.load()
            assert crop_image.size == (5, 5)
            assert flip_image.size == (8, 5)
            assert turn_image.size == (5, 8)
            assert crop_image.tobytes() != flip_image.tobytes()
            assert crop_image.tobytes() != turn_image.tobytes()
        assert _snapshot(source.parent) == before
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_cropping_a_derivative_requires_explicit_allow():
    root = _short_work()
    try:
        source = _family(root / "source")
        store = DerivativeStore(root / "versions")
        first = store.execute(preview_horizontal_flip(source, POLICY),
                              cancelled=lambda: False, guard=lambda: None)
        assert first["state"] == "verified"
        with pytest.raises(ValueError, match="already a derivative"):
            preview_centered_square_crop(Path(first["output"]), POLICY)
        second = preview_centered_square_crop(Path(first["output"]), POLICY, allow_derivative=True)
        assert second["recipe"]["operation"] == "crop"
        # Flipping the 8x5 source is already 8x5; the crop of it is 5x5.
        assert second["source_size"] == [8, 5]
        assert second["target_size"] == [5, 5]
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_source_orientation_is_applied_once_and_stored_upright():
    from PIL import ImageOps

    root = _short_work()
    try:
        source = _family(root / "source", size=(8, 5), orientation=6)
        plan = preview_centered_square_crop(source, POLICY)
        # EXIF orientation 6 displays as 5x8; the crop keeps a 5x5 square.
        assert plan["source_size"] == [5, 8]
        assert plan["target_size"] == [5, 5]
        assert plan["recipe"]["box"] == [0, 1, 5, 6]
        result = DerivativeStore(root / "versions").execute(
            plan, cancelled=lambda: False, guard=lambda: None)
        with Image.open(source) as original:
            expected = ImageOps.exif_transpose(original).crop((0, 1, 5, 6))
            with Image.open(result["output"]) as produced:
                produced.load()
                assert produced.size == (5, 5)
                assert produced.tobytes() == expected.tobytes()
                exif = produced.getexif()
                assert exif.get(274) in (None, 1)
                if exif.get(256) is not None:
                    assert (exif.get(256), exif.get(257)) == (5, 5)
                if exif.get(40962) is not None:
                    assert (exif.get(40962), exif.get(40963)) == (5, 5)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_verified_crop_hands_off_to_the_existing_ingest_route():
    root = _short_work()
    try:
        source = _family(root / "source")
        store = DerivativeStore(root / "versions")
        plan = preview_centered_square_crop(source, POLICY)
        result = store.execute(plan, cancelled=lambda: False, guard=lambda: None)
        handoff = DerivativeIngestHandoff.from_verified_result(result)
        exported = dict(handoff.verify())
        output = Path(result["output"])
        assert set(exported) == {str(output), str(output.with_suffix(".tags.json")),
                                 str(output.with_suffix(".txt"))}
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


def test_qt_crop_action_previews_the_retained_area_and_creates_a_square():
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog

    root = _short_work()
    try:
        source = _family(root / "source", size=(8, 5))
        before = _snapshot(source.parent)
        app = _app()
        dialog = ResolutionDialog(
            BackgroundJobManager(), (source,), purpose="resize",
            settings_file=root / "resolution.json", guard=lambda *a, **k: None,
        )
        dialog.output_root.setText(str(root / "versions"))
        dialog.show()
        app.processEvents()

        assert dialog.crop_button.isEnabled()
        assert dialog.crop_button.text() == "Square Crop (Center)"
        QTest.mouseClick(dialog.crop_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.plans), "square crop preview never finished")

        plan = dialog.plans[0]
        assert plan["recipe"]["operation"] == "crop"
        assert plan["target_size"] == [5, 5]
        preview = dialog.preview_text.toPlainText()
        assert "centered square crop" in preview
        assert "8 × 5 → 5 × 5" in preview
        assert "retains x 1..6, y 0..5" in preview
        assert "1 px left, 2 px right, 0 px top, 0 px bottom" in preview
        assert "collectigen.pillow.centersquarecrop.v1" in preview
        assert "horizontal mirror" not in preview
        assert "clockwise 90°" not in preview
        assert dialog.execute_button.text() == "Create Square Crops"
        assert dialog.execute_button.isEnabled()

        QTest.mouseClick(dialog.execute_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.results), "square crop creation never finished")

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
            assert produced.size == (5, 5)
            assert produced.tobytes() == original.crop((1, 0, 6, 5)).tobytes()

        # The neighbouring flip must still preview a same-size mirror, not a crop.
        QTest.mouseClick(dialog.flip_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.plans) and dialog.plans[0]["recipe"]["operation"] == "flip",
              "flip preview never replaced the crop plan")
        assert dialog.plans[0]["target_size"] == [8, 5]
        assert "horizontal mirror" in dialog.preview_text.toPlainText()
        assert dialog.execute_button.text() == "Create Flipped Versions"
        dialog.close()
    finally:
        shutil.rmtree(root, ignore_errors=True)
