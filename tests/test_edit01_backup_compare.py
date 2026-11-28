"""EDIT-01 comparison: current pixels beside the selected retained version.

The browser must let a user tell the current image apart from a retained
version, label a missing or unsafe current image as unavailable while keeping
the retained preview intact, and never read a current path the receipt names on
its own. Everything stays read-only and bounded.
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
    compare_current_image_bytes,
    execute_image_backup,
    inspect_backup,
    list_retained_backups,
    preview_image_backup,
)
from core.library_profiles import LibraryProfileRegistry
import core.training_source_io as training_source_io
import qt_app.retained_image_preview as preview_module
from qt_app.backup_browser_dialog import BackupBrowserDialog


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


def test_changed_current_is_shown_beside_the_retained_version(tmp_path):
    app = _app()
    image = _family(tmp_path / "first", color=(30, 90, 160))
    root = tmp_path / "protected backups"
    _backed_up(image, root)
    # The user keeps editing: the current file is now visibly different.
    Image.new("RGB", (24, 18), (200, 40, 40)).save(image)

    dialog = BackupBrowserDialog(_listing(root), admitted_source=image)
    dialog.show()
    app.processEvents()
    try:
        _select(dialog, str(image.parent))
        app.processEvents()

        assert dialog.current_inspection.source_state == "changed"
        retained_shown, retained_status = dialog.preview_state()
        current_shown, current_status = dialog.current_state()
        assert retained_shown, retained_status
        assert current_shown, current_status
        assert dialog.retained_center_color() == (30, 90, 160)
        assert dialog.current_center_color() == (200, 40, 40)
        assert "different bytes" in current_status
        verdict = dialog.compare_verdict()
        assert verdict.startswith("Different bytes:")
        assert "look different" in verdict
        assert dialog.current_accessible_state() == (
            "Current image preview",
            "Thumbnail of the admitted current source image hero.png.",
        )
    finally:
        dialog.close()


def test_missing_current_is_unavailable_and_retained_preview_survives(tmp_path):
    app = _app()
    image = _family(tmp_path / "first", color=(30, 90, 160))
    root = tmp_path / "protected backups"
    _backed_up(image, root)
    for owned in (image, image.with_suffix(".tags.json"), image.with_suffix(".txt")):
        owned.unlink()

    dialog = BackupBrowserDialog(_listing(root), admitted_source=image)
    dialog.show()
    app.processEvents()
    try:
        _select(dialog, str(image.parent))
        app.processEvents()

        assert dialog.current_inspection.source_state == "missing"
        visible, status = dialog.current_state()
        assert not visible
        assert status.startswith("Current unavailable:")
        assert "missing" in status
        assert dialog.current_preview.accessibleDescription() == status

        retained_shown, retained_status = dialog.preview_state()
        assert retained_shown, retained_status
        assert dialog.retained_center_color() == (30, 90, 160)
        assert dialog.compare_verdict().startswith("Retained version shown alone")
    finally:
        dialog.close()


def test_selection_switch_compares_each_retained_version(tmp_path):
    app = _app()
    image = _family(tmp_path / "first", color=(30, 90, 160))
    root = tmp_path / "protected backups"
    first_folder = _backed_up(image, root)
    Image.new("RGB", (24, 18), (200, 40, 40)).save(image)
    second_folder = _backed_up(image, root)
    assert first_folder != second_folder

    dialog = BackupBrowserDialog(_listing(root), admitted_source=image)
    dialog.show()
    app.processEvents()
    try:
        assert dialog.versions.rowCount() == 2

        dialog.search.setText(str(first_folder.name))
        app.processEvents()
        dialog.versions.selectRow(0)
        app.processEvents()
        assert dialog.retained_center_color() == (30, 90, 160)
        assert dialog.current_center_color() == (200, 40, 40)
        assert dialog.compare_verdict().startswith("Different bytes:")

        dialog.search.setText(str(second_folder.name))
        app.processEvents()
        dialog.versions.selectRow(0)
        app.processEvents()
        assert dialog.retained_center_color() == (200, 40, 40)
        assert dialog.current_center_color() == (200, 40, 40)
        verdict = dialog.compare_verdict()
        assert verdict.startswith("Same bytes:")
        assert "look identical" in verdict
    finally:
        dialog.close()


def test_unsafe_or_foreign_current_is_refused_with_retained_intact(tmp_path, monkeypatch):
    app = _app()
    image = _family(tmp_path / "first", color=(30, 90, 160))
    root = tmp_path / "protected backups"
    _backed_up(image, root)
    foreign = _family(tmp_path / "elsewhere", color=(10, 200, 90))

    dialog = BackupBrowserDialog(_listing(root))
    dialog.show()
    app.processEvents()
    try:
        _select(dialog, str(image.parent))
        app.processEvents()

        # Nothing is admitted yet: the retained preview still shows.
        assert dialog.current_state() == (
            False, "Choose the current image file to compare it with this retained version."
        )
        assert dialog.preview_state()[0]

        # A file the user might pick that is not the recorded source identity.
        assert dialog.admit_current_source(foreign) is False
        shown, status = dialog.current_state()
        assert not shown
        assert "not the current source image" in status
        assert "Current unavailable" in dialog.current_preview.accessibleDescription()
        assert dialog.retained_center_color() == (30, 90, 160)

        # The recorded path exists but is not a regular file any more.
        image.unlink()
        image.mkdir()
        assert dialog.admit_current_source(image) is False
        assert "missing" in dialog.current_state()[1]
        image.rmdir()
        Image.new("RGB", (24, 18), (30, 90, 160)).save(image)

        # A redirected (link/reparse) current path is refused before any read.
        monkeypatch.setattr(training_source_io, "_redirected", lambda path: True)
        assert dialog.admit_current_source(image) is False
        assert "redirected path" in dialog.current_state()[1]
        monkeypatch.undo()

        # The admitted file itself is fine again, and the retained side never moved.
        assert dialog.admit_current_source(image) is True
        assert dialog.current_center_color() == (30, 90, 160)
        assert dialog.retained_center_color() == (30, 90, 160)
    finally:
        dialog.close()


def test_compare_reads_are_bounded_identity_checked_and_on_demand(tmp_path):
    app = _app()
    image = _family(tmp_path / "first", color=(30, 90, 160))
    root = tmp_path / "protected backups"
    backup = _backed_up(image, root)
    inspection = inspect_backup(backup, root=root)
    before_root = _snapshot(root)
    current_stat = image.stat()

    with pytest.raises(ImageBackupRefusal) as none_given:
        compare_current_image_bytes(inspection, admitted_source=None)
    assert "No current image file was selected" in str(none_given.value)

    with pytest.raises(ImageBackupRefusal) as foreign:
        compare_current_image_bytes(
            inspection, admitted_source=tmp_path / "nope" / "hero.png",
        )
    assert "not the current source image" in str(foreign.value)

    with pytest.raises(ImageBackupRefusal) as oversized:
        compare_current_image_bytes(inspection, admitted_source=image, max_bytes=32)
    assert "bounded comparison read limit" in str(oversized.value)

    preview_module.decode_invocations = 0
    dialog = BackupBrowserDialog(
        _listing(root), admitted_source=image,
    )
    dialog.show()
    app.processEvents()
    try:
        assert preview_module.decode_invocations == 0
        dialog.search.setText("hero.png")
        app.processEvents()
        assert preview_module.decode_invocations == 0

        dialog.versions.selectRow(0)
        app.processEvents()
        # Exactly one bounded decode per side, on the single selection.
        assert preview_module.decode_invocations == 2
        assert dialog.current_state()[0]
    finally:
        dialog.close()

    after = image.stat()
    assert (after.st_size, after.st_mtime_ns) == (
        current_stat.st_size, current_stat.st_mtime_ns,
    )
    assert image.read_bytes() == (backup / "hero.png").read_bytes()
    assert _snapshot(root) == before_root
