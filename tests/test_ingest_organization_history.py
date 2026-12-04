"""Ingest file history stays in the reviewed batch and retained job lifetime."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core.edit_service import MoveRecord
from core.organization_history import OrganizationRestoreOutcome
from core.organization_history_scope import (
    AddRecoveryResult, InterruptedAddReceipt, OrganizationHistoryScope,
)
from core.operation_journal import OperationJournal


@pytest.fixture
def module(monkeypatch):
    from qt_app import ingest_page
    for name in ("information","warning","critical"):monkeypatch.setattr(ingest_page.QMessageBox,name,Mock())
    monkeypatch.setattr(ingest_page,"show_operation_in_progress",Mock())
    return ingest_page


def page(tmp_path):
    root=tmp_path/"incoming";root.mkdir(exist_ok=True)
    moves=SimpleNamespace(last_available=Mock(side_effect=AssertionError("global latest")),
        undo_last=Mock(side_effect=AssertionError("global undo")),can_undo=Mock(side_effect=AssertionError("global can undo")))
    return SimpleNamespace(settings=SimpleNamespace(ingest_directory=str(root)),state=SimpleNamespace(moves=moves),
        _batch_task=None,_history_dialogs=[],_organization_scope=OrganizationHistoryScope(),_organization_members={},
        _organization_action="move",_recycle_record_ids=(),undo_move_button=Mock(),completion_note=Mock(),
        images=[],selected=set(),current_path=None,current_record=None,_state_cache={},_editor_prefetch_cache={},
        render_page=Mock(),library_paths_changed=Mock(),_start_state_scan=Mock(),select_image=Mock(),
        open_recycle_requested=Mock())


def completed(module,owner,tmp_path,*,count=2):
    records=[MoveRecord([{"from":str(tmp_path/f"old-{index}.png"),"to":str(tmp_path/f"new-{index}.png"),"sha256":"0"*64}],
        "synthetic move","",operation_id=f"op-{index}",group_id="exact-batch") for index in range(count)]
    result=module._organization_result("exact-batch",records)
    module.IngestPage._remember_organization_result(owner,result)
    return records


def test_completion_opens_frozen_exact_batch_without_reading_global_latest(module,tmp_path,monkeypatch):
    owner=page(tmp_path);records=completed(module,owner,tmp_path);opened=[]
    dialog=SimpleNamespace(busyChanged=Mock())
    monkeypatch.setattr(module,"open_organization_history",lambda parent,**kwargs:opened.append(kwargs) or dialog)
    assert module.IngestPage.undo_file_move(owner) is dialog
    assert opened[0]["operation_targets"]==tuple(record.operation_id for record in records)
    assert opened[0]["group_id"]=="exact-batch"
    owner.state.moves.last_available.assert_not_called();owner.state.moves.undo_last.assert_not_called()
    assert callable(opened[0]["on_outcomes"])


def test_missing_and_legacy_completion_never_fall_back_to_global_undo(module,tmp_path,monkeypatch):
    owner=page(tmp_path);opened=Mock();monkeypatch.setattr(module,"open_organization_history",opened)
    module.IngestPage._remember_organization_result(owner,{"moved":[str(tmp_path/"old.png")]})
    module.IngestPage.undo_file_move(owner)
    assert not owner._move_undo_context
    opened.assert_not_called();owner.state.moves.last_available.assert_not_called()
    assert "No exact" in module.QMessageBox.information.call_args.args[1]


def test_first_family_hold_exposes_receipt_entry_without_replaying(module,tmp_path):
    owner=page(tmp_path)
    owner.review_interrupted_add_button=Mock()
    owner.state.moves.journal=OperationJournal(tmp_path/"operation_journal.jsonl")
    owner.state.moves.recover_pending=Mock(side_effect=AssertionError("must not recover during review"))
    group="ingest-add-synthetic"
    held=owner.state.moves.journal.begin("file_copy",metadata={"group_id":group})
    source=tmp_path/"source.png";target=tmp_path/"incoming"/"source.png"
    owner.state.moves.journal.append_change(held,item="family",before={},after={"files":[
        {"source":str(source),"target":str(target),"sha256":"a"*64}]})
    recorded=owner.state.moves.journal.path.read_bytes()
    module.IngestPage._remember_organization_result(owner,{
        "organization_group_id":group,"organization_operation_ids":(),
        "recovery_operation_id":held,"organization_action":"add","recovery_not_attempted":2,
    })
    assert not owner._organization_scope.available
    owner.review_interrupted_add_button.setVisible.assert_called_with(True)
    assert "2 later families were not attempted" in owner.completion_note.setText.call_args.args[0]
    assert owner.state.moves.journal.path.read_bytes()==recorded
    owner.state.moves.recover_pending.assert_not_called()
    owner.state.moves.undo_last.assert_not_called()


def test_held_add_keeps_completed_history_separate_but_paused_until_recovery(module,tmp_path):
    owner=page(tmp_path)
    owner.review_interrupted_add_button=Mock()
    record=MoveRecord([{"from":str(tmp_path/"source.png"),"to":str(tmp_path/"incoming.png"),"sha256":"0"*64}],
        "synthetic copy","",operation_id="completed",group_id="ingest-add-synthetic")
    result=module._organization_result("ingest-add-synthetic",[record],action="add",
        recovery_operation_id="op_"+"a"*32)
    result["recovery_not_attempted"]=1
    module.IngestPage._remember_organization_result(owner,result)
    assert owner._organization_scope.operation_ids==("completed",)
    assert owner._organization_scope.recovery_operation_id=="op_"+"a"*32
    assert owner._organization_scope.browser_kwargs()["operation_targets"]==("completed",)
    owner.undo_move_button.setEnabled.assert_called_with(False)
    assert owner.review_interrupted_add_button.setVisible.call_args.args==(True,)


def test_completed_startup_add_opens_only_its_exact_history(module,tmp_path,qt_test_scope,monkeypatch):
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QAbstractButton,QDialog,QWidget

    operation_id="op_"+"a"*32
    group="ingest-add-restarted-complete"
    receipt=InterruptedAddReceipt(operation_id,group,"copy",((
        tmp_path/"source.png",tmp_path/"incoming"/"source.png","b"*64,
    ),))
    owner=qt_test_scope.show(QWidget())
    owner._batch_task=None
    owner._startup_add_recovery_results=(AddRecoveryResult(
        operation_id,group,"copy","completed",receipt,
    ),)
    opened=[]
    sentinel=object()
    monkeypatch.setattr(module,"open_organization_history",
        lambda _owner,**kwargs:opened.append(kwargs) or sentinel)
    def choose_history():
        dialog=next(widget for widget in qt_test_scope.app.topLevelWidgets()
            if isinstance(widget,QDialog) and widget.isVisible()
            and widget.windowTitle()=="Add Images recovery after restart")
        button=next(button for button in dialog.findChildren(QAbstractButton)
            if button.text().replace("&","")=="Review This Add History…")
        assert button.isEnabled()
        QTest.mouseClick(button,Qt.LeftButton)
    QTimer.singleShot(0,choose_history)
    assert module.IngestPage._review_add_recovery(owner) is sentinel
    assert opened==[{"operation_targets":(operation_id,),"group_id":group}]


def test_same_dialog_can_refresh_successive_inverse_operations(module,tmp_path,monkeypatch):
    owner=page(tmp_path);completed(module,owner,tmp_path,count=1);opened=[]
    monkeypatch.setattr(module,"open_organization_history",lambda parent,**kwargs:opened.append(kwargs))
    module.IngestPage.undo_file_move(owner)
    callback=opened[0]["on_outcomes"]
    root=Path(owner.settings.ingest_directory)
    first=root/"first.png";first.write_bytes(b"fixture")
    callback((OrganizationRestoreOutcome("op-0","member","complete",inverse_operation_id="inverse-one",current_path=first),))
    first.unlink();second=root/"second.png";second.write_bytes(b"fixture")
    callback((OrganizationRestoreOutcome("inverse-one","member","complete",inverse_operation_id="inverse-two",current_path=second),))
    assert owner._organization_scope.operation_ids==("inverse-two",)
    assert owner.images==[second]
    assert owner.library_paths_changed.emit.call_count==2


def test_malformed_recorded_members_clear_actionable_context(module,tmp_path):
    owner=page(tmp_path);completed(module,owner,tmp_path)
    module.IngestPage._remember_organization_result(owner,{"organization_operation_ids":("op",),"organization_members":(None,)})
    assert not owner._organization_scope.available and not owner._move_undo_context


def test_recycle_completion_hands_off_exact_records_without_generic_inverse(module,tmp_path,monkeypatch):
    owner=page(tmp_path);opened=Mock();monkeypatch.setattr(module,"open_organization_history",opened)
    module.IngestPage._remember_organization_result(owner,{"recycle_record_ids":["recycle_first","recycle_second"]})
    module.IngestPage.undo_file_move(owner)
    owner.open_recycle_requested.emit.assert_called_once_with(("recycle_first","recycle_second"))
    opened.assert_not_called();owner.state.moves.undo_last.assert_not_called()
    owner.undo_move_button.setText.assert_called_with("Open Recycle…")


def test_copy_history_returns_to_exact_recycle_records_only_when_the_whole_scope_moved(module,tmp_path):
    owner=page(tmp_path)
    recycle=tmp_path/"recycle"
    owner.settings.recycle_directory=str(recycle)
    owner.review_added_button=Mock()
    incoming=Path(owner.settings.ingest_directory)
    first_path,second_path=incoming/"first.png",incoming/"second.png"
    owner.images=[first_path,second_path]
    owner._recent_ingest_paths=(first_path,second_path)
    completed(module,owner,tmp_path)
    scope=owner._organization_scope
    first=OrganizationRestoreOutcome("op-0","first","complete",inverse_operation_id="inverse-one",
        current_path=recycle/"first.png",previous_path=first_path,
        recycle_record_id="recycle_first",provider="copy_recycle")
    held=OrganizationRestoreOutcome("op-1","second","held")
    module.IngestPage._organization_restored(owner,scope,owner._organization_members,(first,held))
    assert owner._recycle_record_ids==()
    assert owner._recent_ingest_paths==(second_path,)
    owner.review_added_button.setText.assert_called_with("Review Added Images (1)…")

    completed(module,owner,tmp_path)
    second=OrganizationRestoreOutcome("op-1","second","complete",inverse_operation_id="inverse-two",
        current_path=recycle/"second.png",previous_path=second_path,
        recycle_record_id="recycle_second",provider="copy_recycle")
    module.IngestPage._organization_restored(owner,owner._organization_scope,owner._organization_members,(first,second))
    owner.undo_move_button.setText.assert_called_with("Open Recycle…")
    assert owner._recent_ingest_paths==()
    owner.review_added_button.setVisible.assert_called_with(False)
    module.IngestPage.undo_file_move(owner)
    owner.open_recycle_requested.emit.assert_called_once_with(("recycle_first","recycle_second"))


def test_placement_outcomes_refresh_only_departure_arrival_and_preserve_selection(module,tmp_path):
    owner=page(tmp_path);root=Path(owner.settings.ingest_directory)
    existing=root/"unrelated.png";existing.write_bytes(b"unrelated")
    returning=root/"returned.png";returning.write_bytes(b"returned")
    departed=tmp_path/"library"/"returned.png"
    owner.images=[existing];owner.selected={existing};owner._state_cache={existing:"cached",departed:"old"}
    records=[MoveRecord([{"from":str(returning),"to":str(departed),"sha256":"0"*64}],"move","",operation_id="selected",group_id="batch")]
    module.IngestPage._remember_organization_result(owner,module._organization_result("batch",records))
    scope=owner._organization_scope;members=dict(owner._organization_members)
    owner._completed_library_paths=(departed,)
    outcomes=(OrganizationRestoreOutcome("selected","member","complete",inverse_operation_id="inverse",current_path=returning,previous_path=departed),)
    module.IngestPage._organization_restored(owner,scope,members,outcomes)
    assert owner.images==sorted((existing,returning),key=lambda path:str(path).casefold())
    assert owner.selected=={existing} and owner._state_cache[existing]=="cached"
    assert owner._organization_scope.operation_ids==("inverse",)
    assert owner._completed_library_paths==()
    assert owner._organization_members=={"inverse":(departed,returning)}
    owner.library_paths_changed.emit.assert_called_once_with(tuple(sorted((departed,returning),key=str)))
    owner._start_state_scan.assert_called_once_with((returning,))


def test_old_dialog_result_does_not_replace_newer_completion_context(module,tmp_path):
    owner=page(tmp_path);completed(module,owner,tmp_path,count=1)
    old=owner._organization_scope;members=dict(owner._organization_members)
    newer=OrganizationHistoryScope("newer",("newer-id",),())
    owner._organization_scope=newer
    owner._completed_library_paths=(tmp_path/"newer-result.png",)
    target=Path(owner.settings.ingest_directory)/"old-result.png";target.write_bytes(b"fixture")
    outcome=OrganizationRestoreOutcome("op-0","member","complete",inverse_operation_id="old-inverse",current_path=target)
    module.IngestPage._organization_restored(owner,old,members,(outcome,))
    assert owner._organization_scope is newer and target in owner.images
    assert owner._completed_library_paths==(tmp_path/"newer-result.png",)


def test_partial_outcomes_keep_held_ids_and_do_not_refresh_them(module,tmp_path):
    owner=page(tmp_path);completed(module,owner,tmp_path)
    scope=owner._organization_scope;members=dict(owner._organization_members)
    target=Path(owner.settings.ingest_directory)/"one.png";target.write_bytes(b"fixture")
    outcomes=(OrganizationRestoreOutcome("op-0","first","complete",inverse_operation_id="inverse",current_path=target),
        OrganizationRestoreOutcome("op-1","second","held","Changed outside this preview"))
    module.IngestPage._organization_restored(owner,scope,members,outcomes)
    assert owner._organization_scope.operation_ids==("inverse","op-1")
    emitted=owner.library_paths_changed.emit.call_args.args[0]
    assert members["op-1"][1] not in emitted


def test_active_history_job_blocks_new_file_work_and_history_launcher(module,tmp_path,monkeypatch):
    owner=page(tmp_path);completed(module,owner,tmp_path)
    owner._history_dialogs=[SimpleNamespace(_task=object())]
    opened=Mock();monkeypatch.setattr(module,"open_organization_history",opened)
    module.IngestPage.undo_file_move(owner)
    owner.state.begin_long_operation=Mock()
    assert module.IngestPage._run_batch(owner,Mock(),"Must not start",[tmp_path/"input.png"]) is False
    plan=SimpleNamespace(ready=Mock(side_effect=AssertionError("must not admit")))
    module.IngestPage._apply_ingest_import(owner,plan,"copy",True)
    owner.state.begin_long_operation.assert_not_called();opened.assert_not_called();plan.ready.assert_not_called()


def test_shutdown_retains_page_until_shared_history_job_drains(module,tmp_path,monkeypatch):
    owner=page(tmp_path);dialog=SimpleNamespace(_task=object(),reject=Mock())
    owner._history_dialogs=[dialog];owner.background_work_finished=Mock()
    owner.has_active_background_work=lambda:module.IngestPage.has_active_background_work(owner)
    owner._notify_background_work_finished=lambda:module.IngestPage._notify_background_work_finished(owner)
    monkeypatch.setattr(module.QTimer,"singleShot",lambda _delay,callback:callback())
    assert module.IngestPage.request_background_shutdown(owner)
    dialog.reject.assert_called_once();owner.background_work_finished.emit.assert_not_called()
    dialog._task=None;module.IngestPage._notify_background_work_finished(owner)
    owner.background_work_finished.emit.assert_called_once()
