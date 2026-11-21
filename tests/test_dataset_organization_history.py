"""Dataset exact move completion, partial recovery and bounded placement refresh."""
from pathlib import Path
from types import SimpleNamespace, MethodType
from unittest.mock import Mock

from core.organization_history import OrganizationRestoreOutcome
from core.organization_history_scope import OrganizationHistoryScope
from core.verified_transfer import TransferRecoveryRequired
from qt_app.dataset_page import DatasetPage


def page(tmp_path):
    value = SimpleNamespace(state=SimpleNamespace(moves=Mock()), undo_move_button=Mock(),
        header=Mock(), library_paths_changed=Mock(), refresh_requested=Mock(),
        batch_selected={str(tmp_path / "current.png"), str(tmp_path / "unrelated.png")},
        filtered=[tmp_path / "current.png", tmp_path / "unrelated.png"],
        current_path=tmp_path / "unrelated.png", current_record=object(),
        _readiness_cache={tmp_path / "current.png": "old", tmp_path / "unrelated.png": "keep"},
        audit_issues={}, _invalidate_inspection_cache=Mock(), render_page=Mock(), inspector=Mock(),
        open_recycle_bin=Mock())
    for name in ("_remember_organization_result", "_organization_history_restored", "undo_file_move"):
        setattr(value, name, MethodType(getattr(DatasetPage, name), value))
    return value


def test_move_completion_keeps_exact_scope_after_navigation_and_never_uses_latest(tmp_path, monkeypatch):
    p = page(tmp_path)
    p._remember_organization_result({"organization_group_id": "batch-selected",
        "organization_operation_ids": ["one", "two"], "organization_paths": [str(tmp_path / "current.png")]})
    opened = Mock()
    monkeypatch.setattr("qt_app.dataset_page.open_organization_history", opened)
    p.undo_file_move()
    assert opened.call_args.kwargs["operation_targets"] == ("one", "two")
    assert opened.call_args.kwargs["group_id"] == "batch-selected"
    callback=opened.call_args.kwargs["on_outcomes"]
    callback((OrganizationRestoreOutcome("one","id","complete",inverse_operation_id="inverse-one",
        current_path=tmp_path/"before.png",previous_path=tmp_path/"current.png"),))
    callback((OrganizationRestoreOutcome("inverse-one","id","complete",inverse_operation_id="inverse-two",
        current_path=tmp_path/"current.png",previous_path=tmp_path/"before.png"),))
    assert p._move_history_scope.operation_ids == ("inverse-two","two")
    p.state.moves.last_available.assert_not_called()
    p.state.moves.undo_last.assert_not_called()
    p._move_history_scope = None
    monkeypatch.setattr("qt_app.dataset_page.QMessageBox.information", Mock())
    p.undo_file_move()
    assert opened.call_count == 1


def test_restoration_refreshes_only_completed_departure_arrival_and_preserves_unrelated_selection(tmp_path):
    p = page(tmp_path)
    old = tmp_path / "current.png"; new = tmp_path / "returned.png"
    scope = OrganizationHistoryScope("batch", ("one", "two"), (old, tmp_path / "held.png"))
    p._move_history_scope = scope
    outcomes = (OrganizationRestoreOutcome("one", "id-one", "complete", inverse_operation_id="inverse-one",
        current_path=new, previous_path=old), OrganizationRestoreOutcome("two", "id-two", "held"))
    p._organization_history_restored(scope, scope.paths, outcomes)
    assert p._move_history_scope.operation_ids == ("inverse-one", "two")
    p.library_paths_changed.emit.assert_called_once_with((old, new))
    p.refresh_requested.emit.assert_not_called()
    assert p.batch_selected == {str(tmp_path / "unrelated.png")}
    assert p.filtered == [tmp_path / "unrelated.png"]
    assert p.current_path == tmp_path / "unrelated.png"
    assert p._readiness_cache == {tmp_path / "unrelated.png": "keep"}


def test_recycle_completion_opens_exact_record_lifecycle(tmp_path):
    p = page(tmp_path)
    p._remember_organization_result({"recycle_record_ids": ["recycle-1", "recycle-2"],
        "organization_paths": [str(tmp_path / "current.png")]})
    p.undo_file_move()
    p.open_recycle_bin.assert_called_once_with(record_ids=("recycle-1", "recycle-2"))
    p.state.moves.undo_last.assert_not_called()


def test_active_history_holds_dataset_move_admission(tmp_path, monkeypatch):
    p = page(tmp_path)
    p._history_dialogs = [SimpleNamespace(_task=object())]
    opened = Mock(); held = Mock()
    monkeypatch.setattr("qt_app.dataset_page.open_organization_history", opened)
    monkeypatch.setattr("qt_app.dataset_page.show_operation_in_progress", held)
    p.undo_file_move()
    DatasetPage.move_selected_to_library(p, paths=[tmp_path / "current.png"])
    opened.assert_not_called()
    assert held.call_count == 2


def test_partial_library_batch_records_actual_operations_and_stops_at_uncertain_transfer(tmp_path):
    paths = [tmp_path / f"source-{i}.png" for i in range(3)]
    items = [SimpleNamespace(image=path, destination=tmp_path / "target", transfer=object(),
        source_profile=None, route_ready=True) for path in paths]
    moved = SimpleNamespace(operation_id="completed", files=[{"from": str(paths[0]), "to": str(tmp_path / "renamed.png")}])
    calls = []
    def move(path, destination, **kwargs):
        calls.append((path, kwargs))
        if path == paths[1]:
            error=TransferRecoveryRequired("synthetic recovery required")
            error.operation_id="uncertain"
            raise error
        return moved
    p = SimpleNamespace(_library_move_planner=SimpleNamespace(is_current=lambda _item: True), state=SimpleNamespace(moves=SimpleNamespace(move=move)))
    plan = SimpleNamespace(destination_profile=None, protection=None, boundary_decision=None)
    result = DatasetPage._execute_library_move_items(p, items, plan, False, lambda *_: None, lambda: False)
    assert result["processed"] == 1 and result["recovery_required"] and len(calls) == 2
    assert result["organization_operation_ids"] == ("completed",)
    assert result["organization_paths"] == (str(paths[0]), str(tmp_path / "renamed.png"))
    assert result["recovery_operation_id"] == "uncertain"
    assert calls[0][1]["group_id"] == calls[1][1]["group_id"] == result["organization_group_id"]
