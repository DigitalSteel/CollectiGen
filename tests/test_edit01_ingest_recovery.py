"""EDIT-01 C11: one verified retained backup version returns as a new Ingest item.

The recovery path is the ordinary Add Images admission/copy route, never an
overwrite restore. These tests exercise success, cancel, changed retained bytes,
a same-name collision with existing Ingest input, unsupported cases, and the two
UI entry points, while checking that originals, the protected backup and
existing Ingest items stay untouched.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from core.edit_service import MoveHistoryService
from core.external_write_policy import ExternalWritePolicy
from core.image_backup import (
    ImageBackupRefusal,
    RetainedIngestHandoff,
    execute_image_backup,
    inspect_backup,
    preview_image_backup,
)
from core.ingest_add_execution import AddImagesBatchExecutor
from core.ingest_import import IngestImportPlanningService
from core.library_profiles import LibraryProfileRegistry
from qt_app.backup_browser_dialog import BackupBrowserDialog
from qt_app.ingest_page import IngestPage


def _app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _family(base: Path, color=(30, 90, 160), name="hero", suffix=".png") -> Path:
    image = base / f"{name}{suffix}"
    image.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (24, 18), color).save(image)
    (base / f"{name}.tags.json").write_text(
        json.dumps({"tags": [name, "blue"]}), encoding="utf-8",
    )
    (base / f"{name}.txt").write_text(f"{name}, blue\n", encoding="utf-8")
    return image


def _policy(root: Path) -> ExternalWritePolicy:
    return ExternalWritePolicy("always", str(root))


def _registry() -> LibraryProfileRegistry:
    return LibraryProfileRegistry(())


def _backed_up(image: Path, root: Path):
    plan = preview_image_backup(image, _policy(root), _registry())
    result = execute_image_backup(plan, confirmation=plan.fingerprint)
    return inspect_backup(result.destination, root=root)


def _handoff(image: Path, root: Path) -> RetainedIngestHandoff:
    return RetainedIngestHandoff.from_inspection(_backed_up(image, root))


def _planner(ingest: Path, handoff: RetainedIngestHandoff, moves, *, registry=None):
    return IngestImportPlanningService(
        ingest,
        library_registry=registry or _registry(),
        transfers=moves,
        preserve_source=True,
        verified_versions=(handoff,),
    )


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _snapshot(folder: Path) -> dict[str, tuple[int, str]]:
    return {
        path.name: (path.stat().st_size, _digest(path))
        for path in sorted(folder.iterdir())
        if path.is_file()
    }


def test_verified_retained_family_copies_as_a_distinct_ingest_item(tmp_path):
    source = _family(tmp_path / "source")
    root = tmp_path / "protected"
    handoff = _handoff(source, root)
    backup_before = _snapshot(handoff.destination)

    # The current source is no longer the retained bytes: recovery is the point.
    Image.new("RGB", (24, 18), (200, 40, 40)).save(source)
    source_before = _snapshot(source.parent)

    ingest = tmp_path / "ingest"
    ingest.mkdir()
    moves = MoveHistoryService(tmp_path / "history.json")
    planner = _planner(ingest, handoff, moves)
    plan = planner.preview_files([handoff.output], should_cancel=lambda: False)

    assert plan.errors == () and plan.copy_errors == ()
    ready = plan.ready("copy")
    assert len(ready) == 1
    item = ready[0]
    assert item.destination == ingest
    assert all(item.destination == ingest for item in plan.items)
    expected = dict(handoff.verify())
    assert {str(member.source) for member in item.copy_plan.members} == set(expected)

    batch = AddImagesBatchExecutor(moves).run_initial(
        plan, "copy", origin="ordinary_files", boundary_confirmed=True,
        progress=lambda *_: None, should_pause=lambda: False,
    )
    assert batch.status == "complete" and batch.completed == 1 and batch.errors == ()

    # A distinct Ingest item exists, byte-for-byte the retained family.
    assert _snapshot(ingest) == {
        name: value for name, value in backup_before.items()
        if name != "backup-receipt.json"
    }
    assert _digest(ingest / "hero.png") == expected[str(handoff.output)]

    # Source, backup and the exact retained bytes were never rewritten.
    assert _snapshot(source.parent) == source_before
    assert _snapshot(handoff.destination) == backup_before

    # The same family cannot be imported twice as if it were new.
    again = planner.preview_files([handoff.output], should_cancel=lambda: False)
    assert again.ready("copy") == []
    assert len(again.duplicates) == 1


def test_cancel_and_changed_retained_bytes_write_nothing(tmp_path):
    source = _family(tmp_path / "source")
    root = tmp_path / "protected"
    handoff = _handoff(source, root)
    backup_before = _snapshot(handoff.destination)
    source_before = _snapshot(source.parent)
    ingest = tmp_path / "ingest"
    ingest.mkdir()
    moves = MoveHistoryService(tmp_path / "history.json")
    planner = _planner(ingest, handoff, moves)

    with pytest.raises(InterruptedError):
        planner.preview_files([handoff.output], should_cancel=lambda: True)
    assert list(ingest.iterdir()) == []

    plan = planner.preview_files([handoff.output], should_cancel=lambda: False)
    assert plan.ready("copy")
    with pytest.raises(InterruptedError):
        AddImagesBatchExecutor(moves).run_initial(
            plan, "copy", origin="ordinary_files", boundary_confirmed=True,
            progress=lambda *_: None, should_pause=lambda: True,
        )
    assert list(ingest.iterdir()) == []
    assert _snapshot(handoff.destination) == backup_before
    assert _snapshot(source.parent) == source_before

    # Rewriting the retained image after review is refused before any copy.
    Image.new("RGB", (12, 9), (1, 2, 3)).save(handoff.output)
    with pytest.raises(ValueError, match="changed"):
        AddImagesBatchExecutor(moves).run_initial(
            plan, "copy", origin="ordinary_files", boundary_confirmed=True,
            progress=lambda *_: None, should_pause=lambda: False,
        )
    assert list(ingest.iterdir()) == []
    with pytest.raises(ImageBackupRefusal):
        handoff.verify()
    assert _snapshot(source.parent) == source_before


def test_same_name_collision_with_existing_ingest_input_is_refused(tmp_path):
    source = _family(tmp_path / "source")
    root = tmp_path / "protected"
    handoff = _handoff(source, root)
    ingest = tmp_path / "ingest"
    ingest.mkdir()
    existing = _family(ingest, color=(90, 200, 40))  # same names, other bytes
    existing_before = _snapshot(ingest)
    backup_before = _snapshot(handoff.destination)

    moves = MoveHistoryService(tmp_path / "history.json")
    plan = _planner(ingest, handoff, moves).preview_files(
        [handoff.output], should_cancel=lambda: False,
    )
    assert plan.ready("copy") == []
    item = next(item for item in plan.items if item.source == handoff.output)
    assert item.duplicate_of is None
    assert any("Destination collision" in error for error in item.errors)
    with pytest.raises(ValueError, match="No reviewed image families"):
        AddImagesBatchExecutor(moves).run_initial(
            plan, "copy", origin="ordinary_files", boundary_confirmed=True,
            progress=lambda *_: None, should_pause=lambda: False,
        )
    assert _snapshot(ingest) == existing_before
    assert _digest(existing) == existing_before["hero.png"][1]
    assert _snapshot(handoff.destination) == backup_before


def test_unsupported_or_unverified_retained_versions_are_refused(tmp_path):
    root = tmp_path / "protected"
    bitmap = _family(tmp_path / "source", suffix=".bmp")
    with pytest.raises(ImageBackupRefusal, match="supported Ingest image type"):
        _handoff(bitmap, root)

    image = _family(tmp_path / "other")
    inspection = _backed_up(image, root)
    Image.new("RGB", (10, 10), (5, 5, 5)).save(inspection.destination / "hero.png")
    changed = inspect_backup(inspection.destination, root=root)
    assert not changed.verified
    with pytest.raises(ImageBackupRefusal, match="not verified"):
        RetainedIngestHandoff.from_inspection(changed)


def test_browser_offers_recovery_only_for_a_verified_selection(tmp_path, monkeypatch):
    _app()
    source = _family(tmp_path / "source")
    root = tmp_path / "protected"
    _backed_up(source, root)
    ingest = tmp_path / "ingest"
    ingest.mkdir()
    from core.image_backup import list_retained_backups

    listing = list_retained_backups(_policy(root), _registry())
    read_only = BackupBrowserDialog(listing)
    assert not read_only.send_to_ingest.isVisibleTo(read_only)
    assert not read_only.send_to_ingest.isEnabled()
    read_only.close()

    dialog = BackupBrowserDialog(
        listing, allow_ingest_recovery=True, ingest_target=ingest,
    )
    assert dialog.send_to_ingest.isVisibleTo(dialog)
    assert not dialog.send_to_ingest.isEnabled()
    dialog.versions.selectRow(0)
    assert dialog.current_inspection is not None and dialog.current_inspection.verified
    assert dialog.send_to_ingest.isEnabled()

    from qt_app.backup_browser_dialog import QMessageBox as BrowserMessageBox

    monkeypatch.setattr(
        "qt_app.backup_browser_dialog.QMessageBox.question",
        lambda *a, **k: BrowserMessageBox.Yes,
    )
    dialog._offer_ingest_recovery()
    assert isinstance(dialog.recovery_handoff, RetainedIngestHandoff)
    assert dialog.recovery_handoff.output == dialog.current_inspection.destination / "hero.png"
    assert dialog.result() == dialog.DialogCode.Accepted
    assert list(ingest.iterdir()) == []
    dialog.close()


def test_browser_cancel_returns_no_handoff(tmp_path, monkeypatch):
    _app()
    source = _family(tmp_path / "source")
    root = tmp_path / "protected"
    _backed_up(source, root)
    ingest = tmp_path / "ingest"
    ingest.mkdir()
    from core.image_backup import list_retained_backups

    listing = list_retained_backups(_policy(root), _registry())
    dialog = BackupBrowserDialog(
        listing, allow_ingest_recovery=True, ingest_target=ingest,
    )
    dialog.versions.selectRow(0)
    monkeypatch.setattr(
        "qt_app.backup_browser_dialog.QMessageBox.question",
        lambda *a, **k: False,
    )
    dialog._offer_ingest_recovery()
    assert dialog.recovery_handoff is None
    assert list(ingest.iterdir()) == []
    dialog.close()


def test_ingest_entry_binds_the_normal_add_images_route(tmp_path, monkeypatch):
    source = _family(tmp_path / "source")
    root = tmp_path / "protected"
    handoff = _handoff(source, root)
    ingest = tmp_path / "ingest"
    ingest.mkdir()
    calls = []

    def fake_open(*args, **kwargs):
        assert kwargs["allow_ingest_recovery"] is True
        assert Path(kwargs["ingest_target"]) == ingest
        return handoff

    monkeypatch.setattr("qt_app.backup_browser_dialog.open_backup_browser", fake_open)
    page = SimpleNamespace(
        _batch_task=None,
        settings=SimpleNamespace(ingest_directory=str(ingest)),
        _start_ingest_import_preview=lambda *args, **kwargs: calls.append((args, kwargs)),
    )
    IngestPage.choose_retained_backup_for_ingest(page)
    assert calls
    args, kwargs = calls[0]
    assert args == ("files", [handoff.output])
    assert kwargs["preserve_source"] is True
    assert kwargs["verified_versions"] == (handoff,)
    assert kwargs["ordinary_user_selection"] is True
