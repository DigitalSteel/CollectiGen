"""EDIT-01 PNG conversion: one lossless separate copy, no writes on preview.

The Manual resize surface gains an explicit conversion action. These tests pin
the exact recipe identity, the unchanged dimensions, the byte-exact decoded
pixels, the untouched original family, the refusals for sources that would be a
no-op or an ambiguous color/frame case, the explicit derivative permission, the
tamper gate, and the Qt action through preview, creation and Ingest handoff.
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
from PIL import Image, ImageOps

from core.image_derivatives import (
    PNG_CONVERSION_ADAPTER_ID,
    DerivativeStore,
    preview_png_conversion,
)

POLICY = {"lower_enabled": False, "lower_mp": 3.0, "upscale_target_mp": 4.0,
          "upper_enabled": False, "upper_mp": 9.0, "downscale_target_mp": 6.0}


def _short_work():
    return Path(tempfile.mkdtemp(prefix="pngc-", dir=Path.home().anchor))


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _snapshot(folder):
    return {p.name: (p.stat().st_size, _digest(p))
            for p in sorted(Path(folder).iterdir()) if p.is_file()}


def _pixels(path):
    with Image.open(path) as image:
        image.load()
        return image.size, image.mode, image.tobytes()


def _jpeg_family(base, size=(13, 9)):
    """A JPEG with a comment and both sidecars, so the family is provable."""
    base.mkdir(parents=True, exist_ok=True)
    image = base / "photo.jpg"
    picture = Image.new("RGB", size)
    for y in range(size[1]):
        for x in range(size[0]):
            picture.putpixel((x, y), (15 + x * 17, 25 + y * 23, 5 + x * 7 + y * 13))
    picture.save(image, format="JPEG", quality=92, comment=b"camera note 42")
    (base / "photo.txt").write_text("photo, png conversion\n", encoding="utf-8")
    (base / "photo.tags.json").write_text(
        json.dumps({"tags": ["convert"], "schema_version": 6}), encoding="utf-8")
    return image


def test_preview_binds_the_source_and_writes_nothing():
    root = _short_work()
    try:
        source = _jpeg_family(root / "source")
        before, names_before = _snapshot(source.parent), sorted(p.name for p in root.iterdir())
        plan = preview_png_conversion(source, POLICY)

        assert plan["recipe"]["operation"] == "convert"
        assert plan["recipe"]["adapter"] == PNG_CONVERSION_ADAPTER_ID
        assert plan["recipe"]["output_format"] == "PNG"
        assert plan["recipe"]["source_format"] == "JPEG"
        assert plan["recipe"]["source_mode"] == "RGB"
        assert plan["target_size"] == plan["source_size"] == [13, 9]
        assert plan["scale"] == 1.0
        assert plan["recipe"]["source_format"] in plan["effects"]

        store = DerivativeStore(root / "versions")
        assert store.destination(plan).name == f"converted-{plan['fingerprint']}.png"
        # Preview must not touch the source family or the version folder.
        assert _snapshot(source.parent) == before
        assert sorted(p.name for p in root.iterdir()) == names_before
        assert not (root / "versions").exists()
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_created_copy_is_lossless_at_the_same_dimensions_and_keeps_the_original():
    root = _short_work()
    try:
        source = _jpeg_family(root / "source")
        source_bytes = source.read_bytes()
        source_size, source_mode, source_pixels = _pixels(source)
        family_before = _snapshot(source.parent)

        plan = preview_png_conversion(source, POLICY)
        result = DerivativeStore(root / "versions").execute(
            plan, cancelled=lambda: False, guard=lambda: None)

        assert result["state"] == "verified"
        output = Path(result["output"])
        assert output.name == f"converted-{plan['fingerprint']}.png"
        assert output.suffix == ".png"

        with Image.open(output) as produced:
            produced.load()
            assert produced.format == "PNG"
            assert produced.size == source_size
            assert produced.mode == source_mode
            # The decoded pixel stream is exactly the source decode: no resampling.
            assert produced.tobytes() == source_pixels
            # The source comment survives as recorded source metadata bytes.
            import base64
            carried = json.loads(produced.info["collectigen_source_metadata_bytes"])
            assert base64.b64decode(carried["comment"]["bytes"]) == b"camera note 42"

        # The original file and its sidecars are byte-identical.
        assert source.read_bytes() == source_bytes
        assert _snapshot(source.parent) == family_before
        # The copy carries its own Image Knowledge linked to the source.
        sidecar = output.with_suffix(".tags.json")
        assert sidecar.exists()
        annotation = json.loads(sidecar.read_text(encoding="utf-8"))
        assert annotation["image"] == output.name
        assert annotation["review_status"] == "unreviewed"
        assert annotation["derivative_lineage"]["parent_sha256"] == hashlib.sha256(source_bytes).hexdigest()
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_webp_with_alpha_keeps_every_alpha_pixel():
    root = _short_work()
    try:
        base = root / "source"
        base.mkdir(parents=True, exist_ok=True)
        source = base / "badge.webp"
        picture = Image.new("RGBA", (8, 5))
        for y in range(5):
            for x in range(8):
                picture.putpixel((x, y), (10 + x * 9, 20 + y * 11, 40, 255 - x * 7))
        picture.save(source, format="WEBP", lossless=True)
        size, mode, pixels = _pixels(source)
        assert mode == "RGBA"

        plan = preview_png_conversion(source, POLICY)
        result = DerivativeStore(root / "versions").execute(
            plan, cancelled=lambda: False, guard=lambda: None)

        assert result["state"] == "verified"
        produced_size, produced_mode, produced_pixels = _pixels(result["output"])
        assert (produced_size, produced_mode) == (size, "RGBA")
        assert produced_pixels == pixels
        assert source.read_bytes() == (base / "badge.webp").read_bytes()
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_a_png_source_is_refused_instead_of_duplicating_itself():
    root = _short_work()
    try:
        base = root / "source"
        base.mkdir(parents=True, exist_ok=True)
        source = base / "already.png"
        Image.new("RGB", (6, 4), (1, 2, 3)).save(source, format="PNG")
        with pytest.raises(ValueError, match="already PNG"):
            preview_png_conversion(source, POLICY)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_frames_and_ambiguous_color_modes_are_refused():
    root = _short_work()
    try:
        base = root / "source"
        base.mkdir(parents=True, exist_ok=True)

        animated = base / "spin.webp"
        first = Image.new("RGB", (6, 4), (200, 10, 10))
        second = Image.new("RGB", (6, 4), (10, 200, 10))
        first.save(animated, format="WEBP", save_all=True, append_images=[second])
        with pytest.raises(ValueError, match="Animated and multi-frame"):
            preview_png_conversion(animated, POLICY)

        cmyk = base / "print.jpg"
        Image.new("CMYK", (6, 4), (0, 120, 200, 10)).save(cmyk, format="JPEG")
        with pytest.raises(ValueError, match="RGB, RGBA, L or LA"):
            preview_png_conversion(cmyk, POLICY)

        # A palette source is out of the readable set for the same reason.
        palette = base / "indexed.png"
        Image.new("P", (6, 4)).save(palette, format="PNG")
        with pytest.raises(ValueError, match="already PNG|RGB, RGBA, L or LA"):
            preview_png_conversion(palette, POLICY)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_an_existing_derivative_needs_explicit_permission():
    root = _short_work()
    try:
        source = _jpeg_family(root / "source")
        # A recorded derivative lineage is honoured even when the source is JPEG.
        (source.parent / "photo.tags.json").write_text(
            json.dumps({"tags": ["convert"], "derivative_lineage": {"parent_sha256": "0" * 64}}),
            encoding="utf-8")
        with pytest.raises(ValueError, match="already a derivative"):
            preview_png_conversion(source, POLICY)
        plan = preview_png_conversion(source, POLICY, allow_derivative=True)
        assert plan["allow_derivative"] is True

        # A created PNG copy is itself an immutable PNG: converting it again is a no-op.
        first = DerivativeStore(root / "versions").execute(
            preview_png_conversion(_jpeg_family(root / "plain"), POLICY),
            cancelled=lambda: False, guard=lambda: None)
        assert first["state"] == "verified"
        with pytest.raises(ValueError, match="already PNG"):
            preview_png_conversion(Path(first["output"]), POLICY, allow_derivative=True)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_a_tampered_recipe_is_rejected_before_any_write():
    root = _short_work()
    try:
        source = _jpeg_family(root / "source")
        plan = preview_png_conversion(source, POLICY)
        tampered = json.loads(json.dumps(plan))
        tampered["recipe"]["source_format"] = "PNG"
        with pytest.raises(ValueError, match="preview changed"):
            DerivativeStore(root / "versions").execute(
                tampered, cancelled=lambda: False, guard=lambda: None)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_grayscale_with_exif_orientation_is_stored_upright_and_lossless():
    root = _short_work()
    try:
        base = root / "source"
        base.mkdir(parents=True, exist_ok=True)
        source = base / "gray.jpg"
        picture = Image.new("L", (13, 9))
        for y in range(9):
            for x in range(13):
                picture.putpixel((x, y), (x * 11 + y * 5) % 256)
        exif = picture.getexif()
        exif[274] = 6
        picture.save(source, format="JPEG", quality=95, exif=exif.tobytes())
        with Image.open(source) as original:
            original.load()
            upright = ImageOps.exif_transpose(original)
            expected = (upright.size, upright.mode, upright.tobytes())
        source_bytes = source.read_bytes()

        plan = preview_png_conversion(source, POLICY)
        assert plan["source_size"] == plan["target_size"] == [9, 13]
        result = DerivativeStore(root / "versions").execute(
            plan, cancelled=lambda: False, guard=lambda: None)

        assert result["state"] == "verified"
        assert _pixels(result["output"]) == expected
        # The copy never asserts a second rotation and the original is untouched.
        with Image.open(result["output"]) as produced:
            assert produced.getexif().get(274) in (None, 1)
        assert source.read_bytes() == source_bytes
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_a_source_changed_after_preview_is_refused():
    root = _short_work()
    try:
        source = _jpeg_family(root / "source")
        plan = preview_png_conversion(source, POLICY)
        # A different file lands on the same path after the preview.
        replacement = Image.new("RGB", (13, 9), (250, 250, 250))
        replacement.save(source, format="JPEG", quality=92)
        with pytest.raises(ValueError, match="changed after preview"):
            DerivativeStore(root / "versions").execute(
                plan, cancelled=lambda: False, guard=lambda: None)
        assert not any((root / "versions").glob("*/converted-*.png")) if (root / "versions").exists() else True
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


def test_qt_png_action_previews_then_creates_a_separate_copy():
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog

    root = _short_work()
    try:
        source = _jpeg_family(root / "source")
        before = _snapshot(source.parent)
        app = _app()
        dialog = ResolutionDialog(
            BackgroundJobManager(), (source,), purpose="resize",
            settings_file=root / "resolution.json", guard=lambda *a, **k: None,
        )
        dialog.output_root.setText(str(root / "versions"))
        dialog.show()
        app.processEvents()

        assert dialog.convert_png_button.text() == "Convert to PNG Copy"
        assert dialog.convert_png_button.isEnabled()
        QTest.mouseClick(dialog.convert_png_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.plans), "PNG conversion preview never finished")

        plan = dialog.plans[0]
        assert plan["recipe"]["adapter"] == PNG_CONVERSION_ADAPTER_ID
        assert plan["target_size"] == [13, 9]
        preview = dialog.preview_text.toPlainText()
        assert "JPEG → PNG" in preview
        assert "13 × 9 → 13 × 9" in preview
        assert PNG_CONVERSION_ADAPTER_ID in preview
        assert dialog.execute_button.text() == "Create PNG Copies"
        assert dialog.execute_button.isEnabled()
        # Preview created nothing: the source family and version folder are untouched.
        assert _snapshot(source.parent) == before
        assert not (root / "versions").exists()

        QTest.mouseClick(dialog.execute_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.results), "PNG copy creation never finished")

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
            original.load()
            produced.load()
            assert produced.format == "PNG"
            assert produced.size == original.size
            assert produced.tobytes() == original.tobytes()

        # The JPEG source still previews as a conversion, not as a resize.
        QTest.mouseClick(dialog.convert_png_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.plans), "second conversion preview never finished")
        assert dialog.execute_button.text() == "Create PNG Copies"
        assert _snapshot(source.parent) == before
    finally:
        shutil.rmtree(root, ignore_errors=True)
