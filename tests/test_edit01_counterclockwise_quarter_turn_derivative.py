"""EDIT-01 counterclockwise quarter turn: one manual protected derivative.

The manual resize surface gains exactly one additional deterministic action,
distinct from the existing clockwise quarter turn, both mirrors and the crop.
These tests pin the recipe, the exact turned pixels with swapped dimensions,
the byte-identical clockwise plan identity, the immutable original family,
cancellation, stale inputs, the distinct clockwise/counterclockwise
identities, the verified Ingest handoff, and the Qt action itself.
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
    preview_counterclockwise_rotation,
    preview_rotation,
    preview_vertical_flip,
)

POLICY = {"lower_enabled": False, "lower_mp": 3.0, "upscale_target_mp": 4.0,
          "upper_enabled": False, "upper_mp": 9.0, "downscale_target_mp": 6.0}

# Copied verbatim from the alpha.17 clockwise receipt. The clockwise action must
# keep this exact text, so its plan identity cannot drift while the shared
# implementation learns a second direction.
CLOCKWISE_EFFECTS = (
    "Lossless PNG output; every pixel turns 90 degrees clockwise and the axes swap. "
    "No resampling or model is used. Alpha and ICC are retained; the source orientation is "
    "applied once and the new file is stored upright, so it does not assert a second rotation. "
    "EXIF pixel dimensions are updated to the turned size. Exact original bytes and sidecars "
    "remain protected. Confirmed Image Knowledge and TXT are linked to the new version; "
    "projection checks become stale. External XMP stays source evidence in the retained family."
)


def _short_work():
    """A short absolute root: fingerprint folder names are 64 characters."""
    return Path(tempfile.mkdtemp(prefix="ccw-", dir=Path.home().anchor))


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _family(base, size=(5, 4), orientation=None):
    """Write a family whose every pixel is distinct, so a turn is provable."""
    base.mkdir(parents=True, exist_ok=True)
    image = base / "asymmetric.png"
    picture = Image.new("RGB", size)
    for y in range(size[1]):
        for x in range(size[0]):
            picture.putpixel((x, y), (x * 25 + 7, y * 40 + 5, 3))
    if orientation is not None:
        exif = picture.getexif()
        exif[274] = orientation
        picture.save(image, exif=exif.tobytes())
    else:
        picture.save(image)
    (base / "asymmetric.txt").write_text("asymmetric, counterclockwise\n", encoding="utf-8")
    (base / "asymmetric.tags.json").write_text(
        json.dumps({"tags": ["turn"]}), encoding="utf-8")
    return image


def _snapshot(folder):
    return {p.name: (p.stat().st_size, _digest(p))
            for p in sorted(Path(folder).iterdir()) if p.is_file()}


def test_counterclockwise_turn_swaps_dimensions_and_turns_every_pixel():
    root = _short_work()
    try:
        source = _family(root / "source", size=(5, 4))
        store = DerivativeStore(root / "versions")
        plan = preview_counterclockwise_rotation(source, POLICY)

        assert plan["recipe"]["operation"] == "rotate"
        assert plan["recipe"]["direction"] == "counterclockwise"
        assert plan["recipe"]["quarter_turns"] == 1
        assert plan["recipe"]["adapter"] == "collectigen.pillow.rotate.v1"
        assert plan["recipe"]["output_format"] == "PNG"
        assert plan["source_size"] == [5, 4]
        assert plan["target_size"] == [4, 5]
        assert "counterclockwise" in plan["effects"]
        assert store.destination(plan).name.startswith("rotated-")

        result = store.execute(plan, cancelled=lambda: False, guard=lambda: None)

        assert result["state"] == "verified"
        assert result["output"] == str(store.destination(plan))
        with Image.open(source) as original:
            original.load()
            with Image.open(result["output"]) as produced:
                produced.load()
                assert produced.size == (4, 5)
                assert produced.tobytes() == original.transpose(Image.Transpose.ROTATE_90).tobytes()
                # (x, y) comes from (width - 1 - y, x): the top-left corner
                # lands at the bottom-left, which only a left turn does.
                for x in range(4):
                    for y in range(5):
                        assert produced.getpixel((x, y)) == original.getpixel((original.width - 1 - y, x))
                assert produced.getpixel((0, 0)) == original.getpixel((4, 0))
                assert produced.getpixel((3, 4)) == original.getpixel((0, 3))
                assert produced.tobytes() != original.transpose(Image.Transpose.ROTATE_270).tobytes()
                assert produced.tobytes() != original.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes()
        receipt = json.loads((Path(result["output"]).parent / "receipt.json").read_text(encoding="utf-8"))
        assert receipt["plan"]["recipe"]["direction"] == "counterclockwise"
        assert receipt["plan"]["recipe"]["quarter_turns"] == 1
        assert receipt["plan"]["target_size"] == [4, 5]
        assert DerivativeStore(root / "versions").recover(plan["fingerprint"])["state"] == "verified"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_clockwise_plan_identity_is_unchanged():
    root = _short_work()
    try:
        source = _family(root / "source", size=(6, 4))
        plan = preview_rotation(source, POLICY)
        assert plan["recipe"] == {
            "operation": "rotate", "adapter": "collectigen.pillow.rotate.v1",
            "revision": plan["recipe"]["revision"], "model": None,
            "quarter_turns": 1, "direction": "clockwise",
            "target_size": [4, 6], "policy": POLICY, "output_format": "PNG",
            "review_policy": "new-image-unreviewed-v1",
        }
        assert plan["effects"] == CLOCKWISE_EFFECTS
        assert plan["time"] == "One bounded decode and one quarter-turn transpose; not benchmarked."
        assert plan["gpu"] == "Not used (local CPU)"
        assert plan["scale"] == 1.0
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_clockwise_and_counterclockwise_turns_keep_distinct_identities():
    root = _short_work()
    try:
        source = _family(root / "source", size=(6, 4))
        store = DerivativeStore(root / "versions")
        left = preview_counterclockwise_rotation(source, POLICY)
        right = preview_rotation(source, POLICY)
        mirror = preview_vertical_flip(source, POLICY)
        assert len({left["fingerprint"], right["fingerprint"], mirror["fingerprint"]}) == 3
        assert left["target_size"] == right["target_size"] == [4, 6]
        assert store.destination(left) != store.destination(right)
        assert store.destination(left).name.startswith("rotated-")

        turned_left = store.execute(left, cancelled=lambda: False, guard=lambda: None)
        turned_right = store.execute(right, cancelled=lambda: False, guard=lambda: None)
        assert turned_left["state"] == turned_right["state"] == "verified"
        assert turned_left["output"] != turned_right["output"]
        with Image.open(source) as original:
            with Image.open(turned_left["output"]) as left_image, Image.open(turned_right["output"]) as right_image:
                left_image.load()
                right_image.load()
                assert left_image.size == right_image.size == (4, 6)
                assert left_image.tobytes() == original.transpose(Image.Transpose.ROTATE_90).tobytes()
                assert right_image.tobytes() == original.transpose(Image.Transpose.ROTATE_270).tobytes()
                assert left_image.tobytes() != right_image.tobytes()
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_source_orientation_is_applied_once_and_stored_upright():
    from PIL import ImageOps

    root = _short_work()
    try:
        source = _family(root / "source", size=(6, 4), orientation=6)
        plan = preview_counterclockwise_rotation(source, POLICY)
        # EXIF orientation 6 displays as 4x6, so the left turn produces 6x4.
        assert plan["source_size"] == [4, 6]
        assert plan["target_size"] == [6, 4]
        result = DerivativeStore(root / "versions").execute(
            plan, cancelled=lambda: False, guard=lambda: None)
        with Image.open(source) as original:
            upright = ImageOps.exif_transpose(original)
            expected = upright.transpose(Image.Transpose.ROTATE_90)
            with Image.open(result["output"]) as produced:
                produced.load()
                assert produced.size == (6, 4)
                assert produced.tobytes() == expected.tobytes()
                exif = produced.getexif()
                assert exif.get(274) in (None, 1)
                if exif.get(40962) is not None:
                    assert (exif.get(40962), exif.get(40963)) == (6, 4)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_original_family_is_immutable():
    root = _short_work()
    try:
        source = _family(root / "source")
        before = _snapshot(source.parent)
        plan = preview_counterclockwise_rotation(source, POLICY)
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
        assert annotation["derivative_lineage"]["recipe"]["direction"] == "counterclockwise"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_cancel_leaves_no_published_version():
    root = _short_work()
    try:
        source = _family(root / "source")
        before = _snapshot(source.parent)
        store = DerivativeStore(root / "versions")
        plan = preview_counterclockwise_rotation(source, POLICY)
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
        plan = preview_counterclockwise_rotation(source, POLICY)
        Image.new("RGB", (5, 4), (30, 200, 40)).save(source)
        with pytest.raises(ValueError, match="changed after preview"):
            DerivativeStore(root / "versions").execute(
                plan, cancelled=lambda: False, guard=lambda: None)
        assert DerivativeStore(root / "versions").recover(plan["fingerprint"])["state"] == "unpublished"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_derivative_guard_requires_explicit_allow_for_a_second_left_turn():
    root = _short_work()
    try:
        source = _family(root / "source")
        store = DerivativeStore(root / "versions")
        first = store.execute(preview_counterclockwise_rotation(source, POLICY),
                              cancelled=lambda: False, guard=lambda: None)
        assert first["state"] == "verified"
        with pytest.raises(ValueError, match="already a derivative"):
            preview_counterclockwise_rotation(Path(first["output"]), POLICY)
        second = preview_counterclockwise_rotation(Path(first["output"]), POLICY, allow_derivative=True)
        assert second["recipe"]["direction"] == "counterclockwise"
        assert second["target_size"] == [5, 4]
        assert second["fingerprint"] != preview_counterclockwise_rotation(source, POLICY)["fingerprint"]
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_verified_left_turn_hands_off_to_the_existing_ingest_route():
    root = _short_work()
    try:
        source = _family(root / "source")
        store = DerivativeStore(root / "versions")
        plan = preview_counterclockwise_rotation(source, POLICY)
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


def test_qt_counterclockwise_action_previews_and_creates_a_verified_turn():
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog

    root = _short_work()
    try:
        source = _family(root / "source", size=(5, 4))
        before = _snapshot(source.parent)
        app = _app()
        dialog = ResolutionDialog(
            BackgroundJobManager(), (source,), purpose="resize",
            settings_file=root / "resolution.json", guard=lambda *a, **k: None,
        )
        dialog.output_root.setText(str(root / "versions"))
        dialog.show()
        app.processEvents()

        assert dialog.rotate_button.text() == "Rotate 90° Clockwise"
        assert dialog.rotate_counterclockwise_button.text() == "Rotate 90° Counterclockwise"
        assert dialog.rotate_counterclockwise_button.isEnabled()
        QTest.mouseClick(dialog.rotate_counterclockwise_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.plans), "counterclockwise preview never finished")

        assert dialog.plans[0]["recipe"]["operation"] == "rotate"
        assert dialog.plans[0]["recipe"]["direction"] == "counterclockwise"
        assert dialog.plans[0]["target_size"] == [4, 5]
        preview = dialog.preview_text.toPlainText()
        assert "counterclockwise 90°" in preview
        assert "clockwise 90°" not in preview.replace("counterclockwise 90°", "")
        assert "5 × 4 → 4 × 5" in preview
        assert "collectigen.pillow.rotate.v1" in preview
        assert dialog.execute_button.text() == "Create Rotated Versions"
        assert dialog.execute_button.isEnabled()

        QTest.mouseClick(dialog.execute_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.results), "counterclockwise creation never finished")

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
            assert produced.size == (4, 5)
            assert produced.tobytes() == original.transpose(Image.Transpose.ROTATE_90).tobytes()
            assert produced.tobytes() != original.tobytes()

        # The neighbouring clockwise action must replace the plan with its own
        # direction, not reuse the left-turn plan.
        QTest.mouseClick(dialog.rotate_button, Qt.LeftButton)
        _wait(app, lambda: bool(dialog.plans)
              and dialog.plans[0]["recipe"].get("direction") == "clockwise",
              "clockwise preview never replaced the counterclockwise plan")
        assert dialog.plans[0]["target_size"] == [4, 5]
        assert "clockwise 90°" in dialog.preview_text.toPlainText()
        assert "counterclockwise 90°" not in dialog.preview_text.toPlainText()
        dialog.close()
    finally:
        shutil.rmtree(root, ignore_errors=True)
