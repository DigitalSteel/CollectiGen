"""EDIT-01: the Dataset header reuses an explicitly selected Dataset image for
the protected-backup comparison instead of asking the user for the same path a
second time, and keeps the generic browser when the selection is absent,
multiple, stale or unsafe."""

from __future__ import annotations

import os
from pathlib import Path
from time import perf_counter, sleep
from types import SimpleNamespace
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from core import AppSettings, AppState, ImageWorkflowState, TagDatabase
from core.dataset_index import DatasetIndex
from qt_app import dataset_page as module


def _image(path: Path, color: str = "#205072") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    pixels = QImage(8, 8, QImage.Format_RGB32)
    pixels.fill(QColor(color))
    assert pixels.save(str(path))
    path.with_suffix(".tags.json").write_text('{"schema_version":6}', encoding="utf-8")
    return path


def _wait(app, predicate, seconds: float = 20) -> None:
    deadline = perf_counter() + seconds
    while not predicate() and perf_counter() < deadline:
        app.processEvents()
        sleep(.01)
    assert predicate()


def _page(tmp_path: Path, monkeypatch, paths):
    """A real DatasetPage whose gallery holds exactly ``paths``."""
    app = QApplication.instance() or QApplication([])
    library = tmp_path / "library"
    library.mkdir(parents=True, exist_ok=True)
    state = AppState(settings=AppSettings(), knowledge=TagDatabase(tmp_path / "tags.json"))
    profile = state.settings.select_library_root(library)
    dataset = state.dataset
    dataset.configure(
        state.settings.library_registry(),
        preferred_library_id=profile.stable_id, scope_library_ids=(profile.stable_id,),
    )
    manager = dataset.manager(profile.stable_id)
    manager.root = library
    manager.images = list(paths)
    manager.index = DatasetIndex(library, tmp_path / "index")
    for image in paths:
        manager.index.put(image, ["hero"])
    dataset.set_library_availability(profile.stable_id, "current")
    ready = ImageWorkflowState("reviewed", "#16a34a", "Complete", "Ready", 100, True)
    monkeypatch.setattr(module.ImageWorkflowStateService, "assess", Mock(return_value=ready))

    page = module.DatasetPage(state, defer_expensive_initialization=True)
    page.resize(1200, 800)
    page.show()
    page.set_dataset(dataset)
    page.apply_filters()
    page.apply_filters()
    _wait(app, page._dataset_search_results_ready)
    _wait(app, lambda: tuple(page.filtered) == tuple(paths))
    return page


def _spy_browser(monkeypatch):
    """Capture every header-initiated browser call with its exact keywords."""
    import qt_app.backup_browser_dialog as browser_module

    calls = []

    def fake_open(parent, settings, *, source_filter="", admitted_source=None):
        calls.append({
            "parent": parent, "settings": settings,
            "source_filter": source_filter, "admitted_source": admitted_source,
        })
        return "browser"

    monkeypatch.setattr(browser_module, "open_backup_browser", fake_open)
    return calls


def test_header_passes_the_single_selected_dataset_image(tmp_path, monkeypatch):
    first = _image(tmp_path / "library" / "hero.png")
    second = _image(tmp_path / "library" / "other.png", "#a03030")
    page = _page(tmp_path, monkeypatch, (first, second))
    calls = _spy_browser(monkeypatch)
    try:
        # No selection: the generic browser keeps its manual choice.
        assert page.open_protected_backups() == "browser"
        assert calls[-1]["admitted_source"] is None

        # One selected Dataset image: the header hands that exact file over.
        page.replace_batch_selection([first])
        assert page.selected_paths() == [first]
        assert page.open_protected_backups() == "browser"
        assert calls[-1]["admitted_source"] == first

        # The selection changed: the new one is used, not the old one.
        page.replace_batch_selection([second])
        assert page.open_protected_backups() == "browser"
        assert calls[-1]["admitted_source"] == second

        # The real header button runs the same route, not just the method.
        page.protected_backups_button.click()
        assert calls[-1]["admitted_source"] == second
        assert calls[-1]["parent"] is page

        # Two selected images are not a single admitted source.
        page.replace_batch_selection([first, second])
        assert page.open_protected_backups() == "browser"
        assert calls[-1]["admitted_source"] is None

        assert all(call["source_filter"] == "" for call in calls)
        assert all(call["parent"] is page for call in calls)
        assert all(call["settings"] is page.settings for call in calls)
    finally:
        page.close()


def test_header_keeps_generic_browse_when_the_selection_is_missing_or_unsafe(
    tmp_path, monkeypatch,
):
    image = _image(tmp_path / "library" / "hero.png")
    page = _page(tmp_path, monkeypatch, (image,))
    calls = _spy_browser(monkeypatch)
    try:
        page.replace_batch_selection([image])
        image.unlink()
        assert page.selected_paths() == [image]
        assert page.open_protected_backups() == "browser"
        assert calls[-1]["admitted_source"] is None

        # Restored file, but the selection points at a directory now.
        _image(image)
        assert page.open_protected_backups() == "browser"
        assert calls[-1]["admitted_source"] == image

        page.replace_batch_selection([tmp_path / "library"])
        assert page.open_protected_backups() == "browser"
        assert calls[-1]["admitted_source"] is None
    finally:
        page.close()


def test_admitted_source_refuses_a_redirected_or_non_file_selection(tmp_path):
    target = _image(tmp_path / "library" / "hero.png")
    link = tmp_path / "library" / "hero-link.png"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("this platform cannot create the symlink under test")

    def _fake(selected):
        return SimpleNamespace(
            dataset=SimpleNamespace(images=list(selected)),
            selected_paths=lambda: list(selected),
        )

    # A link that resolves to an admitted image is still not the local file
    # itself, so the header leaves the choice to the browser.
    assert module.DatasetPage._protected_backup_admitted_source(_fake([link])) is None
    # The same bytes without the redirect are admitted.
    assert module.DatasetPage._protected_backup_admitted_source(_fake([target])) == target
    # A directory is never a comparable current image.
    folder = tmp_path / "library" / "nested"
    folder.mkdir()
    assert module.DatasetPage._protected_backup_admitted_source(_fake([folder])) is None


def test_admitted_source_ignores_a_selection_the_dataset_no_longer_holds():
    page = SimpleNamespace(
        dataset=SimpleNamespace(images=[Path("C:/library/hero.png")]),
        selected_paths=lambda: [Path("C:/library/moved-away.png")],
    )
    assert module.DatasetPage._protected_backup_admitted_source(page) is None


def test_admitted_source_never_reads_a_path_from_anything_but_the_selection():
    page = SimpleNamespace(
        dataset=SimpleNamespace(images=[Path("C:/library/hero.png")]),
        selected_paths=lambda: [],
        current_path=Path("C:/library/hero.png"),
    )
    assert module.DatasetPage._protected_backup_admitted_source(page) is None


def _protected_root_with_backup(tmp_path: Path, image: Path) -> Path:
    from core.external_write_policy import ExternalWritePolicy
    from core.image_backup import execute_image_backup, preview_image_backup
    from core.library_profiles import LibraryProfileRegistry

    root = tmp_path / "protected backups"
    policy = ExternalWritePolicy("always", str(root))
    plan = preview_image_backup(image, policy, LibraryProfileRegistry(()))
    execute_image_backup(plan, confirmation=plan.fingerprint)
    return root


def test_header_button_reaches_the_real_browser_without_a_second_pick(
    tmp_path, monkeypatch,
):
    """The real button opens the real browser; the selected image arrives as the
    admitted current source, and no selection leaves that choice to the user."""
    image = _image(tmp_path / "library" / "hero.png")
    page = _page(tmp_path, monkeypatch, (image,))
    root = _protected_root_with_backup(tmp_path, image)
    page.settings.external_write_backup_mode = "always"
    page.settings.external_write_backup_directory = str(root)

    import qt_app.backup_browser_dialog as browser_module

    seen = []

    def fake_exec(self):
        self.versions.selectRow(0)
        seen.append({
            "admitted": self.admitted_current,
            "source": self.current_inspection.source,
        })
        return 0

    monkeypatch.setattr(browser_module.BackupBrowserDialog, "exec", fake_exec)
    try:
        page.replace_batch_selection([])
        page.protected_backups_button.click()
        assert seen[-1]["admitted"] is None

        page.replace_batch_selection([image])
        page.protected_backups_button.click()
        assert seen[-1]["admitted"] == image.absolute()
        assert seen[-1]["source"] == image.absolute()
    finally:
        page.close()
