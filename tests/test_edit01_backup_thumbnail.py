"""EDIT-01 thumbnails: show the verified retained pixels, bounded and read-only.

The browser must make it possible to tell two retained versions apart by their
pixels even when the current image is gone, without ever rendering an
unverified member or falling back to the current file.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image

from core.external_write_policy import ExternalWritePolicy
from core.image_backup import (
    ImageBackupRefusal,
    execute_image_backup,
    inspect_backup,
    list_retained_backups,
    preview_image_backup,
    retained_image_bytes,
)
from core.library_profiles import LibraryProfileRegistry
import qt_app.retained_image_preview as preview_module
from qt_app.backup_browser_dialog import BackupBrowserDialog
from qt_app.retained_image_preview import (
    MAX_THUMBNAIL_EDGE,
    RetainedPreviewUnavailable,
    decode_retained_thumbnail,
)


class _Settings:
    external_write_backup_mode = "always"

    def __init__(self, root):
        self.external_write_backup_directory = str(root)

    def library_registry(self):
        return LibraryProfileRegistry(())


def _app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _family(base: Path, color=(30, 90, 160), size=(24, 18)) -> Path:
    image = base / "hero.png"
    image.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(image)
    (base / "hero.tags.json").write_text(
        json.dumps({"tags": ["hero"]}), encoding="utf-8",
    )
    (base / "hero.txt").write_text("hero\n", encoding="utf-8")
    return image


def _policy(root) -> ExternalWritePolicy:
    return ExternalWritePolicy("always", str(root))


def _backed_up(image: Path, root: Path) -> Path:
    plan = preview_image_backup(image, _policy(root), LibraryProfileRegistry(()))
    return execute_image_backup(plan, confirmation=plan.fingerprint).destination


def _listing(root):
    return list_retained_backups(_policy(root), LibraryProfileRegistry(()))


def _snapshot(root: Path) -> dict[str, tuple[int, int, str]]:
    result = {}
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        stat = path.stat()
        result[str(path)] = (
            stat.st_size,
            stat.st_mtime_ns,
            hashlib.sha256(path.read_bytes()).hexdigest(),
        )
    return result


def _select(dialog, query: str):
    dialog.search.setText(query)
    assert dialog.versions.rowCount() == 1
    dialog.versions.selectRow(0)


def _center_color(dialog):
    pixmap = dialog.preview.pixmap()
    assert pixmap is not None and not pixmap.isNull()
    image = pixmap.toImage()
    return image.pixelColor(image.width() // 2, image.height() // 2).getRgb()[:3]


def test_same_name_versions_preview_their_own_retained_pixels(tmp_path):
    app = _app()
    first = _family(tmp_path / "first", color=(30, 90, 160))
    second = _family(tmp_path / "second", color=(160, 60, 30))
    root = tmp_path / "protected backups"
    _backed_up(first, root)
    _backed_up(second, root)
    # The current images are gone: only the retained pixels remain.
    for path in (first, second):
        for owned in (path, path.with_suffix(".tags.json"), path.with_suffix(".txt")):
            owned.unlink()

    dialog = BackupBrowserDialog(_listing(root))
    dialog.show()
    app.processEvents()
    try:
        assert dialog.versions.rowCount() == 2
        assert dialog.preview_state() == (
            False, "Select one verified version to preview its retained image."
        )
        assert dialog.preview_accessible_state()[0] == "Retained image preview"

        _select(dialog, str(first.parent))
        app.processEvents()
        assert dialog.current_inspection.source_state == "missing"
        shown, status = dialog.preview_state()
        assert shown, status
        assert "missing" in status
        assert _center_color(dialog) == (30, 90, 160)

        _select(dialog, str(second.parent))
        app.processEvents()
        shown, status = dialog.preview_state()
        assert shown, status
        assert _center_color(dialog) == (160, 60, 30)
        assert dialog.preview_accessible_state() == (
            "Retained image preview",
            "Thumbnail of the verified retained copy of hero.png.",
        )
    finally:
        dialog.close()


def test_changed_retained_image_is_never_rendered(tmp_path):
    app = _app()
    image = _family(tmp_path / "first", color=(30, 90, 160))
    root = tmp_path / "protected backups"
    backup = _backed_up(image, root)
    frozen = inspect_backup(backup, root=root)
    assert frozen.verified

    # Same name, different retained pixels: the receipt no longer matches.
    Image.new("RGB", (24, 18), (20, 200, 40)).save(backup / "hero.png")
    before = preview_module.decode_invocations

    dialog = BackupBrowserDialog(_listing(root))
    dialog.show()
    app.processEvents()
    try:
        dialog.versions.selectRow(0)
        app.processEvents()
        assert dialog.current_inspection.integrity == "changed"
        shown, status = dialog.preview_state()
        assert not shown
        assert status.startswith("Preview unavailable:")
        assert "not verified" in status
        assert preview_module.decode_invocations == before
    finally:
        dialog.close()

    # A verified inspection frozen before the change also refuses the bytes.
    with pytest.raises(ImageBackupRefusal) as refused:
        retained_image_bytes(frozen)
    assert "changed after it was verified" in str(refused.value)


def test_oversized_unsupported_and_empty_inputs_refuse_safely(tmp_path):
    app = _app()
    image = _family(tmp_path / "first")
    root = tmp_path / "protected backups"
    backup = _backed_up(image, root)
    inspection = inspect_backup(backup, root=root)

    with pytest.raises(ImageBackupRefusal) as oversized:
        retained_image_bytes(inspection, max_bytes=32)
    assert "larger than the bounded preview read limit" in str(oversized.value)

    with pytest.raises(RetainedPreviewUnavailable):
        decode_retained_thumbnail(b"not an image at all")
    with pytest.raises(RetainedPreviewUnavailable):
        decode_retained_thumbnail(b"")

    # A receipt-verified member that is not decodable stays unavailable, with an
    # accessible status, instead of crashing or substituting another file.
    junk = tmp_path / "junk"
    junk_image = junk / "hero.png"
    junk_image.parent.mkdir(parents=True)
    junk_image.write_bytes(b"still not a decodable image")
    junk_root = tmp_path / "junk backups"
    junk_backup = _backed_up(junk_image, junk_root)
    assert inspect_backup(junk_backup, root=junk_root).verified

    dialog = BackupBrowserDialog(_listing(junk_root))
    dialog.show()
    app.processEvents()
    try:
        dialog.versions.selectRow(0)
        app.processEvents()
        shown, status = dialog.preview_state()
        assert not shown
        assert status.startswith("Preview unavailable:")
        assert dialog.preview.accessibleDescription().startswith("Preview unavailable:")
    finally:
        dialog.close()


def test_thumbnail_is_on_demand_bounded_and_read_only(tmp_path):
    app = _app()
    big = _family(tmp_path / "big", color=(90, 40, 170), size=(1600, 1200))
    small = _family(tmp_path / "small", color=(10, 180, 90))
    root = tmp_path / "protected backups"
    _backed_up(big, root)
    _backed_up(small, root)
    before_root = _snapshot(root)

    preview_module.decode_invocations = 0
    dialog = BackupBrowserDialog(_listing(root))
    dialog.show()
    app.processEvents()
    try:
        # Opening and filtering the browser decodes nothing.
        assert preview_module.decode_invocations == 0
        dialog.search.setText("hero.png")
        app.processEvents()
        assert dialog.versions.rowCount() == 2
        assert preview_module.decode_invocations == 0

        _select(dialog, str(big.parent))
        app.processEvents()
        assert preview_module.decode_invocations == 1
        pixmap = dialog.preview.pixmap()
        assert max(pixmap.width(), pixmap.height()) <= MAX_THUMBNAIL_EDGE

        _select(dialog, str(small.parent))
        app.processEvents()
        assert preview_module.decode_invocations == 2
        assert _center_color(dialog) == (10, 180, 90)
    finally:
        dialog.close()

    assert _snapshot(root) == before_root
