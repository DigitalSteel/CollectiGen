"""Owning Recycle page through native file-family history, on synthetic storage."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import Qt

from qt_app.recycle_bin_dialog import RecycleBinDialog
from core.history_versions import HistoryStore
from test_history_moves import rig
from test_organization_recycle_history import ordinary, enter
from test_history_versions_ui import jobs, settle
from test_recycle_history_ui import compare_selected


def owner(scope, jobs, t):
    state=SimpleNamespace(settings=t.settings,recycle=t.recycle,jobs=jobs,
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        update_long_operation=Mock(),request_long_operation_cancel=Mock())
    dialog=RecycleBinDialog(state)
    scope.show(dialog,size=(1180,760))
    return dialog


def apply_review(scope, window, panel):
    assert panel._comparison.ready, panel.detail.toPlainText()
    if panel._comparison.needs_confirmation:
        assert not panel.apply_button.isEnabled()
        panel.confirm.setChecked(True)
    panel.apply_button.click();settle(scope,window)
    assert "complete: 1" in panel.status.text(),panel.status.text()


@pytest.mark.parametrize("action",["restore","library"])
def test_native_owner_round_trip_and_exact_departure_arrival(qt_test_scope,jobs,ordinary,action):
    t=ordinary;record=enter(t);retained=Path(record.current_path)
    dialog=owner(qt_test_scope,jobs,t)
    refreshed=[];dialog.library_paths_changed.connect(refreshed.append)
    dialog._restore_legacy_selected=Mock(side_effect=AssertionError("Native fallback"))
    kwargs={} if action=="restore" else dict(destination=t.target,
        destination_profile=t.settings.library_registry().get("target"))
    dialog._review_record_action(action,(record,),**kwargs)
    settle(qt_test_scope,dialog)
    window=dialog._history_dialogs[0]
    panel=compare_selected(qt_test_scope,window)
    assert retained.exists() and not t.image.exists()
    destination=t.image if action=="restore" else t.target/t.image.name
    apply_review(qt_test_scope,window,panel)
    assert destination.exists() and not retained.exists()
    assert refreshed==[(retained,destination)]
    identity=HistoryStore(t.config.resolve(path=destination).scope()).lookup(destination).entity_id
    assert identity==t.context.entity.entity_id
    for expected_path in (retained,destination):
        panel.reload_button.click();settle(qt_test_scope,window)
        assert not panel._selected
        panel.tree.topLevelItem(0).setCheckState(0,Qt.Checked)
        panel.compare_button.click();settle(qt_test_scope,window)
        apply_review(qt_test_scope,window,panel)
        assert expected_path.exists()
        if expected_path==destination:
            assert HistoryStore(t.config.resolve(path=destination).scope()).lookup(destination).entity_id==identity
        else:
            assert t.recycle.store.load_strict(record.id)._extra["recycle_lifecycle"]["member_id"]==identity
    assert refreshed==[(retained,destination),(destination,retained),(retained,destination)]
    assert not dialog._restore_legacy_selected.called


def test_retained_copy_uses_same_frozen_review_and_preserves_original(qt_test_scope,jobs,ordinary):
    t=ordinary;original=t.image.read_bytes();copied=t.moves.copy(t.image,t.target)
    preview=t.history.preview_restore(copied.operation_id)
    result=t.history.apply_restore(preview,boundary_confirmed=True)[0]
    assert result.status=="complete",result
    record=t.recycle.store.load_strict(result.recycle_record_id)
    retained=Path(record.current_path)
    dialog=owner(qt_test_scope,jobs,t)
    dialog._review_record_action("restore",(record,));settle(qt_test_scope,dialog)
    window=dialog._history_dialogs[0];panel=compare_selected(qt_test_scope,window)
    assert panel._comparison.previews[0].provider=="copy_recycle"
    apply_review(qt_test_scope,window,panel)
    assert (t.target/t.image.name).exists() and not retained.exists()
    assert t.image.read_bytes()==original
