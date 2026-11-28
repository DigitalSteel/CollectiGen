"""EDIT-01 protected backup browser: find retained versions by source without
locating the current file first, filter same-name sources by identity, and
inspect one verified version read-only."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from core.external_write_policy import ExternalWritePolicy
from core.image_backup import (
    RECEIPT_NAME,
    execute_image_backup,
    filter_retained_backups,
    list_retained_backups,
    preview_image_backup,
)
from core.library_profiles import LibraryProfileRegistry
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


def _family(base: Path, color=(30, 90, 160)) -> Path:
    image = base / "hero.png"
    image.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (24, 18), color).save(image)
    (base / "hero.tags.json").write_text(
        json.dumps({"tags": ["hero", "blue"]}), encoding="utf-8",
    )
    (base / "hero.txt").write_text("hero, blue\n", encoding="utf-8")
    return image


def _policy(root) -> ExternalWritePolicy:
    return ExternalWritePolicy("always", str(root))


def _backed_up(image: Path, root: Path) -> Path:
    plan = preview_image_backup(image, _policy(root), LibraryProfileRegistry(()))
    return execute_image_backup(plan, confirmation=plan.fingerprint).destination


def _two_same_name(tmp_path):
    first = _family(tmp_path / "first")
    second = _family(tmp_path / "second", color=(160, 60, 30))
    root = tmp_path / "protected backups"
    first_backup = _backed_up(first, root)
    second_backup = _backed_up(second, root)
    return first, second, root, first_backup, second_backup


def _listing(root):
    return list_retained_backups(_policy(root), LibraryProfileRegistry(()))


def test_listing_finds_backups_without_the_current_image_and_keeps_identity(
    tmp_path,
):
    first, second, root, _, _ = _two_same_name(tmp_path)
    assert first.name == second.name == "hero.png"

    for path in (first, second):
        for owned in (path, path.with_suffix(".tags.json"), path.with_suffix(".txt")):
            owned.unlink()

    listing = _listing(root)
    assert len(listing.backups) == 2
    assert {item.source for item in listing.backups} == {
        first.absolute(), second.absolute(),
    }
    assert all(item.source.name == "hero.png" for item in listing.backups)
    assert all(item.source_present is False for item in listing.backups)
    assert all(item.total_bytes > 0 for item in listing.backups)

    by_name = filter_retained_backups(listing, "hero.png")
    assert len(by_name) == 2
    by_first_folder = filter_retained_backups(listing, str(first.parent))
    assert [item.source for item in by_first_folder] == [first.absolute()]
    by_second_folder = filter_retained_backups(listing, second.parent.name)
    assert [item.source for item in by_second_folder] == [second.absolute()]
    assert filter_retained_backups(listing, "no such source") == ()


def test_browser_shows_versions_sizes_and_verifies_missing_and_changed(
    tmp_path,
):
    app = _app()
    first, second, root, first_backup, _ = _two_same_name(tmp_path)
    for path in (first, second):
        for owned in (path, path.with_suffix(".tags.json"), path.with_suffix(".txt")):
            owned.unlink()

    dialog = BackupBrowserDialog(_listing(root))
    dialog.show()
    app.processEvents()
    try:
        assert dialog.versions.rowCount() == 2
        assert dialog.versions.horizontalHeaderItem(3).text() == "Retained size"
        assert dialog.versions.horizontalHeaderItem(0).text() == "Source identity"
        before = {
            path: (path.stat().st_size, path.stat().st_mtime_ns)
            for path in root.rglob("*")
            if path.is_file()
        }
        shown = {
            dialog.versions.item(row, 0).text(): dialog.versions.item(row, 3).text()
            for row in range(dialog.versions.rowCount())
        }
        assert set(shown) == {str(first.absolute()), str(second.absolute())}
        assert all(text for text in shown.values())
        assert all(
            dialog.versions.item(row, 4).text() == "Missing"
            for row in range(dialog.versions.rowCount())
        )

        # Filter by one same-named source's identity, then select it.
        dialog.search.setText(str(first.parent))
        app.processEvents()
        assert dialog.versions.rowCount() == 1
        dialog.versions.selectRow(0)
        app.processEvents()
        inspection = dialog.current_inspection
        assert inspection is not None
        assert inspection.destination == first_backup
        assert inspection.integrity == "verified"
        assert inspection.source_state == "missing"
        assert inspection.source == first.absolute()
        assert dialog.family.rowCount() == 3
        assert "Verified" in dialog.status_label.text()
        assert "no longer at its original location" in dialog.source_status_label.text()
        assert before == {
            path: (path.stat().st_size, path.stat().st_mtime_ns)
            for path in root.rglob("*")
            if path.is_file()
        }

        # A retained byte that changes is reported, not hidden.
        (first_backup / "hero.txt").write_text("tampered\n", encoding="utf-8")
        dialog.versions.clearSelection()
        dialog.versions.selectRow(0)
        app.processEvents()
        assert dialog.current_inspection is not None
        assert dialog.current_inspection.integrity == "changed"
        assert "Review it yourself" in dialog.status_label.text()
        assert "no longer matches" in dialog.issue_label.text()
    finally:
        dialog.close()

    # Reopen: the saved root is scanned again, no index or cache required.
    reopened = BackupBrowserDialog(_listing(root))
    reopened.show()
    app.processEvents()
    try:
        assert reopened.versions.rowCount() == 2
        assert reopened.current_inspection is None
    finally:
        reopened.close()


def test_unverifiable_folders_are_labelled_and_never_claimed(tmp_path):
    app = _app()
    first, second, root, _, _ = _two_same_name(tmp_path)
    lookalike = root / "hero-lookalike"
    lookalike.mkdir()
    (lookalike / "hero.png").write_bytes(b"not a receipt-backed backup")
    foreign = root / "unrelated-backup"
    foreign.mkdir()
    receipt = json.loads(
        (next(root.glob("hero-*")) / RECEIPT_NAME).read_text(encoding="utf-8")
    )
    receipt["kind"] = "metadata-backup"
    receipt["destination"] = foreign.name
    (foreign / RECEIPT_NAME).write_text(json.dumps(receipt), encoding="utf-8")

    listing = _listing(root)
    assert len(listing.backups) == 2
    assert {item.source for item in listing.backups} == {
        first.absolute(), second.absolute(),
    }
    assert {item.destination.name for item in listing.unverifiable} == {
        "hero-lookalike", "unrelated-backup",
    }
    assert all(item.reason for item in listing.unverifiable)

    dialog = BackupBrowserDialog(listing)
    dialog.show()
    app.processEvents()
    try:
        assert not dialog.unverified.isHidden()
        assert dialog.unverified.rowCount() == 2
        dialog.unverified.selectRow(0)
        app.processEvents()
        assert "Unverifiable record" in dialog.status_label.text()
        assert dialog.current_inspection is None
        assert dialog.family.rowCount() == 0
        assert dialog.versions.rowCount() == 2
    finally:
        dialog.close()


def test_page_entry_opens_one_browser_without_a_selection(tmp_path, monkeypatch):
    first, _, root, _, _ = _two_same_name(tmp_path)
    settings = _Settings(root)
    import qt_app.backup_browser_dialog as browser_module
    from qt_app.dataset_page import DatasetPage

    warnings = []
    monkeypatch.setattr(
        browser_module.QMessageBox, "warning",
        staticmethod(lambda parent, title, text: warnings.append(text)),
    )
    missing = _Settings(tmp_path / "not configured yet")
    assert browser_module.open_backup_browser(None, missing) is None
    assert "missing" in warnings[-1]
    assert not (tmp_path / "not configured yet").exists()

    # And the real entry point resolves the retained version through the
    # browser, even though the current image no longer exists.
    first.unlink()
    seen = {}

    def fake_exec(self):
        self.versions.selectRow(0)
        seen["source"] = self.current_inspection.source
        return 0

    monkeypatch.setattr(browser_module.BackupBrowserDialog, "exec", fake_exec)
    result = browser_module.open_backup_browser(None, settings)
    assert result is not None
    assert seen["source"] == first.absolute()

    calls = []

    def fake_open(parent, active_settings):
        calls.append((parent, active_settings))
        return "browser"

    monkeypatch.setattr(browser_module, "open_backup_browser", fake_open)
    fake_page = SimpleNamespace(settings=settings)
    assert DatasetPage.open_protected_backups(fake_page) == "browser"
    assert calls == [(fake_page, settings)]
