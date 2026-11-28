"""EDIT-01 quarter turn: one manual clockwise 90° version, originals preserved.

The existing manual derivative surface gains exactly one deterministic action.
These tests pin the recipe, the exact pixels and swapped dimensions, the
immutable original family, cancellation, stale inputs, the neighbouring resize
path, the verified Ingest handoff, and the Qt action itself.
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
    preview_resize,
    preview_rotation,
)

POLICY = {"lower_enabled": False, "lower_mp": 3.0, "upscale_target_mp": 4.0,
          "upper_enabled": False, "upper_mp": 9.0, "downscale_target_mp": 6.0}


def _short_work():
    """A short absolute root: fingerprint folder names are 64 characters."""
    root = Path(tempfile.mkdtemp(prefix="q1-", dir=Path.home().anchor))
    return root


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _family(base, size=(5, 3), orientation=None):
    """Write a family whose every pixel is distinct, so a turn is provable."""
    base.mkdir(parents=True, exist_ok=True)
    image = base / "asymmetric.png"
    picture = Image.new("RGB", size)
    for y in range(size[1]):
        for x in range(size[0]):
            picture.putpixel((x, y), (x * 40, y * 90, 7))
    if orientation is not None:
        exif = picture.getexif()
        exif[274] = orientation
        picture.save(image, exif=exif.tobytes())
    else:
        picture.save(image)
    (base / "asymmetric.txt").write_text("asymmetric, quarter turn\n", encoding="utf-8")
    (base / "asymmetric.tags.json").write_text(
        json.dumps({"tags": ["quarter"]}), encoding="utf-8")
    return image


def _snapshot(folder):
    return {p.name: (p.stat().st_size, _digest(p))
            for p in sorted(Path(folder).iterdir()) if p.is_file()}


def test_clockwise_quarter_turn_swaps_dimensions_and_pixels():
    root = _short_work()
    try:
        source = _family(root / "source", size=(5, 4))
        store = DerivativeStore(root / "versions")
        plan = preview_rotation(source, POLICY)

        assert plan["recipe"]["operation"] == "rotate"
        assert plan["recipe"]["quarter_turns"] == 1
        assert plan["recipe"]["direction"] == "clockwise"
        assert plan["recipe"]["output_format"] == "PNG"
        assert plan["source_size"] == [5, 4]
        assert plan["target_size"] == [4, 5]
        assert store.destination(plan).name.startswith("rotated-")
        assert store.destination(plan).suffix == ".png"

        result = store.execute(plan, cancelled=lambda: False, guard=lambda: None)

        assert result["state"] == "verified"
        assert result["output"] == str(store.destination(plan))
        with Image.open(source) as original, Image.open(result["output"]) as produced:
            produced.load()
            assert produced.size == (4, 5)
            assert produced.tobytes() == original.transpose(Image.Transpose.ROTATE_270).tobytes()
            # (x, y) comes from (y, height - 1 - x): the top-left pixel of the
            # turned image is the source's bottom-left pixel.
            assert produced.getpixel((0, 0)) == original.getpixel((0, 3))
            assert produced.getpixel((3, 0)) == original.getpixel((0, 0))
        receipt = json.loads((Path(result["output"]).parent / "receipt.json").read_text(encoding="utf-8"))
        assert receipt["plan"]["recipe"]["adapter"] == "collectigen.pillow.rotate.v1"
        assert receipt["plan"]["target_size"] == [4, 5]
        assert DerivativeStore(root / "versions").recover(plan["fingerprint"])["state"] == "verified"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_source_orientation_is_applied_once_and_stored_upright():
    from PIL import ImageOps

    root = _short_work()
    try:
        source = _family(root / "source", size=(6, 4), orientation=6)
        plan = preview_rotation(source, POLICY)
        # EXIF orientation 6 is a 90° clockwise display turn: 6x4 shows as 4x6,
        # so the new clockwise version is 6x4 and must not claim a second turn.
        assert plan["source_size"] == [4, 6]
        assert plan["target_size"] == [6, 4]
        result = DerivativeStore(root / "versions").execute(
            plan, cancelled=lambda: False, guard=lambda: None)
        with Image.open(source) as original:
            upright = ImageOps.exif_transpose(original)
            expected = upright.transpose(Image.Transpose.ROTATE_270)
            with Image.open(result["output"]) as produced:
                produced.load()
                assert produced.size == (6, 4)
                assert produced.tobytes() == expected.tobytes()
                exif = produced.getexif()
                # Either no orientation claim is carried or it is explicitly
                # upright; the turned dimensions are never left as the old ones.
                assert exif.get(274) in (None, 1)
                if exif.get(256) is not None:
                    assert (exif.get(256), exif.get(257)) == (6, 4)
                if exif.get(40962) is not None:
                    assert (exif.get(40962), exif.get(40963)) == (6, 4)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_original_family_is_immutable():
    root = _short_work()
    try:
        source = _family(root / "source")
        before = _snapshot(source.parent)
        plan = preview_rotation(source, POLICY)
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
        assert annotation["derivative_lineage"]["recipe"]["operation"] == "rotate"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_cancel_leaves_no_published_version():
    root = _short_work()
    try:
        source = _family(root / "source")
        before = _snapshot(source.parent)
        store = DerivativeStore(root / "versions")
        plan = preview_rotation(source, POLICY)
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
        plan = preview_rotation(source, POLICY)
        Image.new("RGB", (5, 3), (200, 40, 40)).save(source)
        with pytest.raises(ValueError, match="changed after preview"):
            DerivativeStore(root / "versions").execute(
                plan, cancelled=lambda: False, guard=lambda: None)
        assert DerivativeStore(root / "versions").recover(plan["fingerprint"])["state"] == "unpublished"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_nearby_resize_still_behaves_alongside_the_turn():
    root = _short_work()
    try:
        source = _family(root / "source", size=(8, 4))
        before = _snapshot(source.parent)
        store = DerivativeStore(root / "versions")
        rotation = preview_rotation(source, POLICY)
        resize = preview_resize(source, (4, 2), POLICY)
        assert rotation["fingerprint"] != resize["fingerprint"]
        assert resize["recipe"]["operation"] == "resize"
        assert store.destination(resize).name.startswith("resized-")

        rotated = store.execute(rotation, cancelled=lambda: False, guard=lambda: None)
        shrunk = store.execute(resize, cancelled=lambda: False, guard=lambda: None)
        assert rotated["state"] == shrunk["state"] == "verified"
        with Image.open(rotated["output"]) as turned, Image.open(shrunk["output"]) as small:
            assert turned.size == (4, 8)
            assert small.size == (4, 2)
        assert _snapshot(source.parent) == before
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_verified_turn_hands_off_to_the_existing_ingest_route():
    root = _short_work()
    try:
        source = _family(root / "source")
        store = DerivativeStore(root / "versions")
        plan = preview_rotation(source, POLICY)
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


def test_qt_action_previews_and_creates_a_rotated_version():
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

        assert dialog.rotate_button.isEnabled()
        assert dialog.rotate_button.text() == "Rotate 90° Clockwise"
        QTest.mouseClick(dialog.rotate_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.plans), "quarter-turn preview never finished")

        assert dialog.plans[0]["recipe"]["operation"] == "rotate"
        preview = dialog.preview_text.toPlainText()
        assert "clockwise 90°" in preview
        assert "5 × 3 → 3 × 5" in preview
        assert dialog.execute_button.text() == "Create Rotated Versions"
        assert dialog.execute_button.isEnabled()

        QTest.mouseClick(dialog.execute_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.results), "quarter-turn creation never finished")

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
        with Image.open(dialog.results[0]["output"]) as produced:
            assert produced.size == (3, 5)
        dialog.close()
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_qt_resize_path_still_previews_and_creates():
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from core.background_jobs import BackgroundJobManager
    import qt_app.resolution_dialog as dialog_module

    root = _short_work()
    saved = (dialog_module.CACHE_DIR, dialog_module.USER_DATA_DIR)
    try:
        source = _family(root / "source", size=(8, 4))
        before = _snapshot(source.parent)
        app = _app()
        dialog_module.CACHE_DIR = root / "cache"
        dialog_module.USER_DATA_DIR = root / "userdata"
        dialog = dialog_module.ResolutionDialog(
            BackgroundJobManager(), (source,), purpose="resize",
            settings_file=root / "resolution.json", guard=lambda *a, **k: None,
        )
        dialog.output_root.setText(str(root / "versions"))
        dialog.use_target.setChecked(True)
        # 8x4 pixels is 0.000032 MP; ask for 0.000128 MP, still 2:1.
        dialog.manual_target.setValue(0.000128)
        dialog.show()
        app.processEvents()

        assert dialog.execute_button.text() == "Create Resized Versions"
        QTest.mouseClick(dialog.preview_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.plans), "resize preview never finished")
        assert dialog.plans[0]["recipe"]["operation"] == "resize"
        assert dialog.plans[0]["target_size"] == [16, 8]
        assert dialog.execute_button.text() == "Create Resized Versions"
        QTest.mouseClick(dialog.execute_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.results), "resize creation never finished")
        assert [row["state"] for row in dialog.results] == ["verified"]
        with Image.open(dialog.results[0]["output"]) as produced:
            assert produced.size == (16, 8)
        assert _snapshot(source.parent) == before
        dialog.close()
    finally:
        dialog_module.CACHE_DIR, dialog_module.USER_DATA_DIR = saved
        shutil.rmtree(root, ignore_errors=True)
