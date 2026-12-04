"""Problems opens one frozen move and refreshes only successful placements."""
from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtCore import QObject, Signal

from core.organization_history import OrganizationRestoreOutcome
from test_problems_responsiveness import _dialog


class Window(QObject):
    busyChanged = Signal(bool)


def test_problems_freezes_selected_operation_and_never_restores_latest_path(monkeypatch, tmp_path):
    app, dialog, moves = _dialog(monkeypatch, tmp_path)
    path = tmp_path / "problem.png"
    moves.record_for_path = lambda _path: SimpleNamespace(operation_id="exact-first", files=[{"from": str(tmp_path / "old.png"), "to": str(path)}])
    moves.restore_path = Mock()
    opened = []
    window = Window()
    monkeypatch.setattr("qt_app.problems_dialog.open_organization_history", lambda page, **kwargs: opened.append(kwargs) or window)
    try:
        dialog.current_path = path
        dialog.restore_original()
        moves.record_for_path = lambda _path: SimpleNamespace(operation_id="newer-unrelated")
        assert opened[0]["operation_targets"] == ("exact-first",)
        moves.restore_path.assert_not_called()
        dialog._operation_task = object()
        dialog.restore_original()
        assert len(opened) == 1
        dialog._operation_task = None
    finally:
        dialog.close(); app.processEvents()


def test_problems_history_keeps_held_images_and_emits_exact_placements(monkeypatch, tmp_path):
    app, dialog, _moves = _dialog(monkeypatch, tmp_path)
    root = tmp_path / "problems"; root.mkdir()
    moved = root / "moved.png"; held = root / "held.png"; destination = tmp_path / "library" / "moved.png"
    dialog.settings.problems_directory = str(root)
    dialog.images = [moved, held]
    dialog.current_path = held
    dialog.render_page = Mock()
    changed = []
    dialog.library_paths_changed.connect(changed.append)
    try:
        dialog._location_restored((OrganizationRestoreOutcome("one", "id1", "complete", current_path=destination, previous_path=moved),
            OrganizationRestoreOutcome("two", "id2", "held")))
        assert dialog.images == [held] and dialog.current_path == held
        assert changed == [(moved, destination)]
        dialog.render_page.assert_called_once()
    finally:
        dialog.close(); app.processEvents()
