"""EDIT-01 vertical flip: one manual top-to-bottom mirror, originals preserved.

The manual resize surface gains exactly one additional deterministic action,
distinct from the existing horizontal mirror and the clockwise quarter turn.
These tests pin the recipe, the exact mirrored pixels with unchanged
dimensions, the immutable original family, cancellation, stale inputs, the
distinct horizontal/vertical identities, the verified Ingest handoff, and the
Qt action itself.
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
    preview_horizontal_flip,
    preview_resize,
    preview_rotation,
    preview_vertical_flip,
)

POLICY = {"lower_enabled": False, "lower_mp": 3.0, "upscale_target_mp": 4.0,
          "upper_enabled": False, "upper_mp": 9.0, "downscale_target_mp": 6.0}


def _short_work():
    """A short absolute root: fingerprint folder names are 64 characters."""
    return Path(tempfile.mkdtemp(prefix="fv-", dir=Path.home().anchor))


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _family(base, size=(4, 6), orientation=None):
    """Write a family whose every pixel is distinct, so a row mirror is provable."""
    base.mkdir(parents=True, exist_ok=True)
    image = base / "asymmetric.png"
    picture = Image.new("RGB", size)
    for y in range(size[1]):
        for x in range(size[0]):
            picture.putpixel((x, y), (x * 30 + 3, y * 35 + 11, 7))
    if orientation is not None:
        exif = picture.getexif()
        exif[274] = orientation
        picture.save(image, exif=exif.tobytes())
    else:
        picture.save(image)
    (base / "asymmetric.txt").write_text("asymmetric, vertical flip\n", encoding="utf-8")
    (base / "asymmetric.tags.json").write_text(
        json.dumps({"tags": ["mirror"]}), encoding="utf-8")
    return image


def _snapshot(folder):
    return {p.name: (p.stat().st_size, _digest(p))
            for p in sorted(Path(folder).iterdir()) if p.is_file()}


def test_vertical_flip_reverses_rows_and_keeps_dimensions():
    root = _short_work()
    try:
        source = _family(root / "source", size=(5, 4))
        store = DerivativeStore(root / "versions")
        plan = preview_vertical_flip(source, POLICY)

        assert plan["recipe"]["operation"] == "flip"
        assert plan["recipe"]["axis"] == "vertical"
        assert plan["recipe"]["adapter"] == "collectigen.pillow.mirror.v1"
        assert plan["recipe"]["output_format"] == "PNG"
        assert plan["source_size"] == [5, 4]
        assert plan["target_size"] == [5, 4]
        assert "top to bottom" in plan["effects"]
        assert store.destination(plan).name.startswith("flipped-")
        assert store.destination(plan).suffix == ".png"

        result = store.execute(plan, cancelled=lambda: False, guard=lambda: None)

        assert result["state"] == "verified"
        assert result["output"] == str(store.destination(plan))
        with Image.open(source) as original:
            original.load()
            with Image.open(result["output"]) as produced:
                produced.load()
                assert produced.size == (5, 4)
                assert produced.tobytes() == original.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
                # (x, y) comes from (x, height - 1 - y): only rows reverse.
                for x in range(5):
                    for y in range(4):
                        assert produced.getpixel((x, y)) == original.getpixel((x, 3 - y))
                # Marked rows prove the mapping is not a column mirror.
                assert produced.getpixel((0, 0)) == original.getpixel((0, 3))
                assert produced.getpixel((4, 0)) == original.getpixel((4, 3))
                assert produced.getpixel((0, 0)) != original.getpixel((4, 0))
                assert produced.tobytes() != original.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes()
        receipt = json.loads((Path(result["output"]).parent / "receipt.json").read_text(encoding="utf-8"))
        assert receipt["plan"]["recipe"]["adapter"] == "collectigen.pillow.mirror.v1"
        assert receipt["plan"]["recipe"]["operation"] == "flip"
        assert receipt["plan"]["recipe"]["axis"] == "vertical"
        assert receipt["plan"]["target_size"] == [5, 4]
        assert DerivativeStore(root / "versions").recover(plan["fingerprint"])["state"] == "verified"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_vertical_and_horizontal_mirrors_keep_distinct_identities():
    root = _short_work()
    try:
        source = _family(root / "source", size=(6, 4))
        store = DerivativeStore(root / "versions")
        vertical = preview_vertical_flip(source, POLICY)
        horizontal = preview_horizontal_flip(source, POLICY)
        assert vertical["fingerprint"] != horizontal["fingerprint"]
        assert vertical["recipe"]["axis"] == "vertical"
        assert horizontal["recipe"]["axis"] == "horizontal"
        assert store.destination(vertical) != store.destination(horizontal)

        down = store.execute(vertical, cancelled=lambda: False, guard=lambda: None)
        across = store.execute(horizontal, cancelled=lambda: False, guard=lambda: None)
        assert down["state"] == across["state"] == "verified"
        assert down["output"] != across["output"]
        with Image.open(source) as original:
            with Image.open(down["output"]) as down_image, Image.open(across["output"]) as across_image:
                down_image.load()
                across_image.load()
                assert down_image.size == across_image.size == (6, 4)
                assert down_image.tobytes() == original.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
                assert across_image.tobytes() == original.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes()
                assert down_image.tobytes() != across_image.tobytes()
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_source_orientation_is_applied_once_and_stored_upright():
    from PIL import ImageOps

    root = _short_work()
    try:
        source = _family(root / "source", size=(6, 4), orientation=6)
        plan = preview_vertical_flip(source, POLICY)
        # EXIF orientation 6 displays as 4x6; the mirror keeps those dimensions
        # and the new file must not claim a second turn or the old size.
        assert plan["source_size"] == [4, 6]
        assert plan["target_size"] == [4, 6]
        result = DerivativeStore(root / "versions").execute(
            plan, cancelled=lambda: False, guard=lambda: None)
        with Image.open(source) as original:
            upright = ImageOps.exif_transpose(original)
            expected = upright.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            with Image.open(result["output"]) as produced:
                produced.load()
                assert produced.size == (4, 6)
                assert produced.tobytes() == expected.tobytes()
                exif = produced.getexif()
                assert exif.get(274) in (None, 1)
                if exif.get(256) is not None:
                    assert (exif.get(256), exif.get(257)) == (4, 6)
                if exif.get(40962) is not None:
                    assert (exif.get(40962), exif.get(40963)) == (4, 6)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_original_family_is_immutable():
    root = _short_work()
    try:
        source = _family(root / "source")
        before = _snapshot(source.parent)
        plan = preview_vertical_flip(source, POLICY)
        result = DerivativeStore(root / "versions").execute(
            plan, cancelled=lambda: False, guard=lambda: None)
        assert result["state"] == "verified"
        assert _snapshot(source.parent) == before
        version = Path(result["output"]).parent
        assert (version / "original.png").read_bytes() == source.read_bytes()
        assert (version / "original.txt").read_bytes() == (source.parent / "asymmetric.txt").read_bytes()
        assert (version / "original.tags.json").read_bytes() == (source.parent / "asymmetric.tags.json").read_bytes()
        sidecar = Path(result["output"]).with_suffix(".tags.json")
        annotation = json.loads(sidecar.read_text(encoding="utf-8"))
        assert annotation["review_status"] == "unreviewed"
        assert annotation["derivative_lineage"]["recipe"]["operation"] == "flip"
        assert annotation["derivative_lineage"]["recipe"]["axis"] == "vertical"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_cancel_leaves_no_published_version():
    root = _short_work()
    try:
        source = _family(root / "source")
        before = _snapshot(source.parent)
        store = DerivativeStore(root / "versions")
        plan = preview_vertical_flip(source, POLICY)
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
        plan = preview_vertical_flip(source, POLICY)
        Image.new("RGB", (4, 6), (200, 40, 40)).save(source)
        with pytest.raises(ValueError, match="changed after preview"):
            DerivativeStore(root / "versions").execute(
                plan, cancelled=lambda: False, guard=lambda: None)
        assert DerivativeStore(root / "versions").recover(plan["fingerprint"])["state"] == "unpublished"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_neighbouring_rotate_and_resize_stay_distinct_from_the_vertical_mirror():
    root = _short_work()
    try:
        source = _family(root / "source", size=(4, 8))
        before = _snapshot(source.parent)
        store = DerivativeStore(root / "versions")
        mirror = preview_vertical_flip(source, POLICY)
        rotation = preview_rotation(source, POLICY)
        resize = preview_resize(source, (2, 4), POLICY)
        assert len({mirror["fingerprint"], rotation["fingerprint"], resize["fingerprint"]}) == 3
        assert rotation["recipe"]["operation"] == "rotate"
        assert rotation["target_size"] == [8, 4]
        assert mirror["target_size"] == [4, 8]
        assert store.destination(mirror).name.startswith("flipped-")
        assert store.destination(rotation).name.startswith("rotated-")
        assert store.destination(resize).name.startswith("resized-")

        mirrored = store.execute(mirror, cancelled=lambda: False, guard=lambda: None)
        turned = store.execute(rotation, cancelled=lambda: False, guard=lambda: None)
        shrunk = store.execute(resize, cancelled=lambda: False, guard=lambda: None)
        assert mirrored["state"] == turned["state"] == shrunk["state"] == "verified"
        assert len({mirrored["output"], turned["output"], shrunk["output"]}) == 3
        with Image.open(source) as original:
            expected_mirror = original.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            with Image.open(mirrored["output"]) as flip_image, Image.open(turned["output"]) as turn_image:
                flip_image.load()
                turn_image.load()
                assert flip_image.size == (4, 8)
                assert turn_image.size == (8, 4)
                assert flip_image.tobytes() == expected_mirror.tobytes()
                assert flip_image.tobytes() != turn_image.tobytes()
        assert _snapshot(source.parent) == before
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_derivative_guard_requires_explicit_allow_for_a_second_vertical_mirror():
    root = _short_work()
    try:
        source = _family(root / "source")
        store = DerivativeStore(root / "versions")
        first = store.execute(preview_vertical_flip(source, POLICY),
                              cancelled=lambda: False, guard=lambda: None)
        assert first["state"] == "verified"
        with pytest.raises(ValueError, match="already a derivative"):
            preview_vertical_flip(Path(first["output"]), POLICY)
        second = preview_vertical_flip(Path(first["output"]), POLICY, allow_derivative=True)
        assert second["recipe"]["operation"] == "flip"
        assert second["recipe"]["axis"] == "vertical"
        assert second["fingerprint"] != preview_vertical_flip(source, POLICY)["fingerprint"]
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_verified_vertical_flip_hands_off_to_the_existing_ingest_route():
    root = _short_work()
    try:
        source = _family(root / "source")
        store = DerivativeStore(root / "versions")
        plan = preview_vertical_flip(source, POLICY)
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


def test_qt_vertical_flip_action_previews_and_creates_a_verified_mirror():
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog

    root = _short_work()
    try:
        source = _family(root / "source")
        before = _snapshot(source.parent)
        app = _app()
        dialog = ResolutionDialog(
            BackgroundJobManager(), (source,), purpose="resize",
            settings_file=root / "resolution.json", guard=lambda *a, **k: None,
        )
        dialog.output_root.setText(str(root / "versions"))
        dialog.show()
        app.processEvents()

        assert dialog.flip_vertical_button.isEnabled()
        assert dialog.flip_vertical_button.text() == "Flip Vertical"
        assert dialog.flip_button.text() == "Flip Horizontal"
        QTest.mouseClick(dialog.flip_vertical_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.plans), "vertical flip preview never finished")

        assert dialog.plans[0]["recipe"]["operation"] == "flip"
        assert dialog.plans[0]["recipe"]["axis"] == "vertical"
        assert dialog.plans[0]["target_size"] == [4, 6]
        preview = dialog.preview_text.toPlainText()
        assert "vertical mirror" in preview
        assert "horizontal mirror" not in preview
        assert "4 × 6 → 4 × 6" in preview
        assert "collectigen.pillow.mirror.v1" in preview
        assert "clockwise 90°" not in preview
        assert dialog.execute_button.text() == "Create Flipped Versions"
        assert dialog.execute_button.isEnabled()

        QTest.mouseClick(dialog.execute_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.results), "vertical flip creation never finished")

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
            assert produced.size == (4, 6)
            assert produced.tobytes() == original.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
            assert produced.tobytes() != original.tobytes()

        # The neighbouring horizontal action must switch the preview back to a
        # column mirror, not reuse the vertical plan.
        QTest.mouseClick(dialog.flip_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.plans) and dialog.plans[0]["recipe"].get("axis") == "horizontal",
              "horizontal preview never replaced the vertical plan")
        assert dialog.plans[0]["target_size"] == [4, 6]
        assert "horizontal mirror" in dialog.preview_text.toPlainText()
        assert dialog.execute_button.text() == "Create Flipped Versions"
        dialog.close()
    finally:
        shutil.rmtree(root, ignore_errors=True)
