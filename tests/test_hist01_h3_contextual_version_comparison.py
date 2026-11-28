"""HIST-01 H3: the contextual protected-backup inspection now shows the selected
retained version beside the explicitly admitted current image.

The path exercised here is the ordinary single-image menu journey
(Dataset -> right-click one image -> Inspect Back Up Image): select one of the
recorded protected versions, see its own pixels next to the current file, and
reopen the same surface later. Everything is read-only; an unavailable selected
version is never replaced by the current image.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image

from core.external_write_policy import ExternalWritePolicy
from core.external_write_transaction import file_fingerprint
from core.image_backup import (
    execute_image_backup,
    find_source_backups,
    preview_image_backup,
)
from core.library_profiles import LibraryProfileRegistry


class _Settings:
    external_write_backup_mode = "always"

    def __init__(self, root):
        self.external_write_backup_directory = str(root)

    def library_registry(self):
        return LibraryProfileRegistry(())


def _app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _family(tmp_path: Path, color=(30, 90, 160)) -> Path:
    image = tmp_path / "shots" / "hero.png"
    image.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (24, 18), color).save(image)
    image.with_suffix(".tags.json").write_text(
        json.dumps({"tags": ["hero", "blue"]}), encoding="utf-8",
    )
    image.with_suffix(".txt").write_text("hero, blue\n", encoding="utf-8")
    return image


def _policy(root) -> ExternalWritePolicy:
    return ExternalWritePolicy("always", str(root))


def _back_up(image: Path, root: Path):
    plan = preview_image_backup(image, _policy(root), LibraryProfileRegistry(()))
    return execute_image_backup(plan, confirmation=plan.fingerprint)


def _inspections(image: Path, root: Path):
    return find_source_backups(image, _policy(root), LibraryProfileRegistry(()))


def _hash_tree(root: Path) -> dict:
    return {
        str(path.relative_to(root)): file_fingerprint(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _open(inspections, admitted_current):
    from qt_app.image_backup_dialog import ImageBackupInspectionDialog

    app = _app()
    dialog = ImageBackupInspectionDialog(
        inspections, admitted_current=admitted_current,
    )
    dialog.show()
    app.processEvents()
    return app, dialog


def test_selected_version_is_compared_with_the_current_image_read_only(tmp_path):
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    result = _back_up(image, root)
    # The user edits the current file after the protected version was retained.
    Image.new("RGB", (24, 18), (200, 20, 20)).save(image)
    before = _hash_tree(tmp_path)

    app, dialog = _open(_inspections(image, root), image)
    try:
        shown, caption, status = dialog.retained_preview_state()
        assert shown is True
        assert result.destination.name in caption
        assert "Verified retained image" in status
        assert dialog.retained_center_color() == (30, 90, 160)

        shown, caption, status = dialog.current_preview_state()
        assert shown is True
        assert "hero.png" in caption
        assert "different bytes from the retained version" in status
        assert dialog.current_center_color() == (200, 20, 20)

        assert dialog.comparison_verdict().startswith(
            "Different bytes: the current file differs from this retained version."
        )
        assert "look different" in dialog.comparison_verdict()
        # Both families stay visible: the retained family table is intact.
        assert dialog.family.rowCount() == 3
    finally:
        dialog.close()
        app.processEvents()

    assert _hash_tree(tmp_path) == before


def test_same_bytes_are_reported_and_the_version_is_named(tmp_path):
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    result = _back_up(image, root)

    app, dialog = _open(_inspections(image, root), image)
    try:
        assert result.destination.name in dialog.retained_preview_state()[1]
        assert dialog.retained_center_color() == (30, 90, 160)
        assert dialog.current_center_color() == (30, 90, 160)
        assert dialog.comparison_verdict() == (
            "Same bytes: the current file matches this retained version. "
            "The two previews look identical at thumbnail size."
        )
    finally:
        dialog.close()
        app.processEvents()


def test_reopen_from_the_menu_shows_the_same_selected_version(tmp_path, monkeypatch):
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    result = _back_up(image, root)
    Image.new("RGB", (24, 18), (10, 180, 60)).save(image)
    settings = _Settings(root)
    import qt_app.image_backup_dialog as dialog_module
    from PySide6.QtWidgets import QDialog

    captured = []

    def fake_exec(self):
        captured.append(
            (
                self.current_inspection.destination,
                self.retained_preview_state(),
                self.current_center_color(),
                self.comparison_verdict(),
            )
        )
        return QDialog.Accepted

    monkeypatch.setattr(
        dialog_module.ImageBackupInspectionDialog, "exec", fake_exec,
    )
    before = _hash_tree(tmp_path)
    first = dialog_module.open_image_backup_inspection(None, settings, image)
    # Reopen: only the saved settings and folders remain on disk.
    second = dialog_module.open_image_backup_inspection(
        None, _Settings(root), image,
    )
    try:
        assert first is not None and second is not None
        assert first.destination == second.destination == result.destination
        assert len(captured) == 2
        for destination, retained, current_color, verdict in captured:
            assert destination == result.destination
            assert result.destination.name in retained[1]
            assert retained[0] is True
            assert current_color == (10, 180, 60)
            assert verdict.startswith("Different bytes")
    finally:
        assert _hash_tree(tmp_path) == before


def test_selecting_another_version_switches_only_the_retained_family(tmp_path):
    image = _family(tmp_path, (30, 90, 160))
    root = tmp_path / "protected backups"
    first = _back_up(image, root)
    Image.new("RGB", (24, 18), (12, 200, 220)).save(image)
    second = _back_up(image, root)
    assert first.destination != second.destination

    app, dialog = _open(_inspections(image, root), image)
    try:
        assert dialog.chooser.count() == 2
        colors = {}
        captions = {}
        for index in range(2):
            dialog.chooser.setCurrentIndex(index)
            app.processEvents()
            captions[dialog.current_inspection.destination.name] = (
                dialog.retained_preview_state()[1]
            )
            colors[dialog.current_inspection.destination.name] = (
                dialog.retained_center_color()
            )
        assert colors[first.destination.name] == (30, 90, 160)
        assert colors[second.destination.name] == (12, 200, 220)
        assert captions[first.destination.name].endswith(first.destination.name)
        assert captions[second.destination.name].endswith(second.destination.name)
        # The current side never follows the retained version under comparison.
        assert dialog.current_center_color() == (12, 200, 220)
    finally:
        dialog.close()
        app.processEvents()


def test_unavailable_selected_version_never_displays_the_current_image(tmp_path):
    image = _family(tmp_path, (30, 90, 160))
    root = tmp_path / "protected backups"
    first = _back_up(image, root)
    Image.new("RGB", (24, 18), (240, 150, 20)).save(image)
    second = _back_up(image, root)
    # One retained version loses its image member: it must not be substituted.
    (first.destination / "hero.png").unlink()
    before = _hash_tree(tmp_path)

    app, dialog = _open(_inspections(image, root), image)
    try:
        assert dialog.chooser.count() == 2
        dialog.chooser.setCurrentIndex(0)
        app.processEvents()
        assert dialog.current_inspection.destination == first.destination
        shown, caption, status = dialog.retained_preview_state()
        assert shown is False
        assert caption.endswith(first.destination.name)
        assert "Preview unavailable" in status
        assert dialog.comparison_verdict().startswith("Comparison unavailable:")
        assert "not substituted" in dialog.comparison_verdict()
        # The current side is not substituted for the unavailable version either.
        assert dialog.current_preview_state()[0] is False
        assert "not verified" in dialog.current_preview_state()[2]

        dialog.chooser.setCurrentIndex(1)
        app.processEvents()
        assert dialog.current_inspection.destination == second.destination
        assert dialog.retained_preview_state()[0] is True
        assert dialog.retained_center_color() == (240, 150, 20)
        assert dialog.comparison_verdict().startswith("Same bytes")
    finally:
        dialog.close()
        app.processEvents()

    assert _hash_tree(tmp_path) == before


def test_without_an_admitted_current_file_only_the_retained_side_is_shown(tmp_path):
    image = _family(tmp_path)
    root = tmp_path / "protected backups"
    _back_up(image, root)

    app, dialog = _open(_inspections(image, root), None)
    try:
        shown, caption, status = dialog.retained_preview_state()
        assert shown is True
        assert dialog.retained_center_color() == (30, 90, 160)
        current_shown, current_caption, current_status = dialog.current_preview_state()
        assert current_shown is False
        assert "not selected" in current_caption
        assert "No current image" in current_status
        assert dialog.comparison_verdict() == (
            "Current image not selected · the retained version is shown alone."
        )
    finally:
        dialog.close()
        app.processEvents()
