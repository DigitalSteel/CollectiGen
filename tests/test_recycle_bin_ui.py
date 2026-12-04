from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core import (
    AppSettings,LibraryProfile,LibraryProfileRegistry,LibraryRole,
    MoveHistoryService,OrphanCompanionAuditor,RecycleBinService,
)


@pytest.fixture
def qapp(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _family(root: Path) -> Path:
    root.mkdir(parents=True,exist_ok=True)
    image=root/"sample.png"; image.write_bytes(b"synthetic")
    image.with_suffix(".tags.json").write_text("{}",encoding="utf-8")
    image.with_suffix(".txt").write_text("caption",encoding="utf-8")
    return image


def _state(tmp_path):
    recycle=tmp_path/"recycle"; recycle.mkdir()
    ingest=tmp_path/"ingest"; ingest.mkdir()
    settings=AppSettings(
        recycle_directory=str(recycle),ingest_directory=str(ingest),
        gallery_page_size=12,
    )
    moves=MoveHistoryService(tmp_path/"user"/"move_history.json")
    service=RecycleBinService(settings,moves,tmp_path/"user"/"recycle_records")
    return SimpleNamespace(
        settings=settings,moves=moves,recycle=service,
        begin_long_operation=Mock(return_value=(True,"")),
        update_long_operation=Mock(),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),
    )


def test_recycle_dialog_pages_records_and_renders_report_only_orphan_results(
    qapp,tmp_path,
):
    from qt_app.recycle_bin_dialog import RecycleBinDialog

    state=_state(tmp_path)
    state.recycle.apply_recycle(state.recycle.preview_recycle(_family(tmp_path/"library")))
    orphan_root=tmp_path/"audit"; orphan_root.mkdir()
    orphan=orphan_root/"missing.tags.json"; orphan.write_text("{}",encoding="utf-8")
    dialog=RecycleBinDialog(state); dialog.show(); qapp.processEvents()
    try:
        assert dialog.records.rowCount()==1
        assert dialog.page_label.text()=="Page 1 of 1"
        assert "Recoverable items: 1" in dialog.recycle_status.text()
        dialog.records.selectRow(0); qapp.processEvents()
        assert dialog.restore_button.isEnabled()
        assert dialog.ingest_button.isEnabled()
        assert dialog.library_button.isEnabled()
        assert dialog.purge_button.isEnabled()

        before=orphan.read_bytes()
        dialog._audit_report=OrphanCompanionAuditor().scan((orphan_root,))
        dialog.render_audit(); qapp.processEvents()
        assert dialog.audit_table.rowCount()==1
        assert dialog.audit_table.item(0,1).text()=="Image missing or moved externally"
        assert orphan.read_bytes()==before
        assert "Report items: 1" in dialog.audit_status.text()
    finally:
        dialog.close(); qapp.processEvents()


def test_exact_completion_scope_pages_only_recorded_items_without_automatic_selection(qapp,tmp_path):
    from qt_app.recycle_bin_dialog import RecycleBinDialog
    state=_state(tmp_path)
    records=[state.recycle.apply_recycle(state.recycle.preview_recycle(_family(tmp_path/f"library-{i}"))) for i in range(3)]
    dialog=RecycleBinDialog(state); dialog.show(); qapp.processEvents()
    try:
        dialog.focus_record_ids((records[0].id,records[2].id))
        assert dialog.records.rowCount()==2
        from PySide6.QtCore import Qt
        assert {dialog.records.item(i,0).data(Qt.UserRole) for i in range(2)}=={records[0].id,records[2].id}
        assert not dialog.records.selectedItems() and not dialog.restore_button.isEnabled()
        assert "2 exact items" in dialog.recycle_status.text()
        dialog.all_records_button.click()
        assert dialog.records.rowCount()==3 and dialog._record_scope is None
    finally:
        dialog.close(); qapp.processEvents()


def test_shared_gallery_file_actions_keep_exact_active_or_selected_scope(qapp,tmp_path):
    from qt_app.gallery import ImageCard,ImageCardGrid

    image=_family(tmp_path/"library")
    card=ImageCard(image)
    card.set_file_actions((
        ("add_to_collection","Add to Collection…","Add Selected to Collection…"),
        ("reorganize","Reorganize This Image…","Reorganize Selected Images…"),
        ("recycle","Move This Image to Recycle Bin…","Move Selected Images to Recycle Bin…"),
        ("ingest","Move This Image to Ingest…","Move Selected Images to Ingest…"),
    ),read_only_actions=("add_to_collection",))
    card._marked_selected=True; card.gallery_selection_count=3
    menu,actions=card._build_context_menu()
    try:
        labels={action.text() for action in actions["file_actions"]}
        assert "Reorganize Selected Images…" in labels
        assert "Add Selected to Collection…" in labels
        assert "Recycle Bin…" in labels and "Ingest…" in labels
        move=next(action.menu() for action in menu.actions()
                  if action.text()=="Move 3 Selected Images to…")
        assert {action.text() for action in move.actions()}=={"Recycle Bin…","Ingest…"}
        assert all(actions["file_actions"][action][1]=="selected" for action in move.actions())
        assert all(action not in menu.actions() for action in move.actions())
        card._marked_selected=False
        single,single_actions=card._build_context_menu()
        try:
            single_move=next(action.menu() for action in single.actions()
                             if action.text()=="Move This Image to…")
            assert all(single_actions["file_actions"][action][1]=="this"
                       for action in single_move.actions())
        finally:
            single.close()
    finally:
        menu.close(); card.close(); qapp.processEvents()

    grid=ImageCardGrid(); grid._all_selected={str(image),str(tmp_path/"library"/"second.png")}
    emitted=[]; grid.file_action_requested.connect(lambda paths,action:emitted.append((paths,action)))
    grid._file_action(str(image),"recycle","selected")
    grid._file_action(str(image),"ingest","this")
    grid._file_action(str(image),"reorganize","selected")
    assert emitted[0][1]=="recycle" and len(emitted[0][0])==2
    assert emitted[1]==([image],"ingest")
    assert emitted[2][1]=="reorganize" and len(emitted[2][0])==2


def test_collection_action_reads_images_without_requiring_image_write_access(qapp,tmp_path):
    from qt_app.gallery import ImageCard
    card=ImageCard(tmp_path/"synthetic.png")
    card.set_file_actions((
        ("add_to_collection","Add to Collection…","Add Selected to Collection…"),
        ("recycle","Recycle","Recycle selected"),
    ),read_only_actions=("add_to_collection",))
    card.storage_writable=False
    card.storage_readable=True
    menu,actions=card._build_context_menu()
    try:
        by_id={value[0]:action for action,value in actions["file_actions"].items()}
        assert by_id["add_to_collection"].isEnabled()
        assert not by_id["recycle"].isEnabled()
    finally:
        menu.deleteLater()
    card.storage_readable=False
    menu,actions=card._build_context_menu()
    try:
        assert not any(action.isEnabled() for action in actions["file_actions"])
    finally:
        menu.deleteLater(); card.deleteLater(); qapp.processEvents()


def test_permanent_delete_dialog_defaults_to_cancel(qapp,tmp_path,monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from qt_app.recycle_bin_dialog import RecycleBinDialog

    state=_state(tmp_path); dialog=RecycleBinDialog(state)
    captured={}

    def inspect_exec(box):
        captured["default"]=box.defaultButton().text()
        captured["escape"]=box.escapeButton().text()
        captured["detail"]=box.detailedText()
        return 0

    monkeypatch.setattr(QMessageBox,"exec",inspect_exec)
    try:
        accepted=dialog._confirm_exact(
            "Permanent","Cannot be undone","one\ntwo","Permanently Delete",
            destructive=True,
        )
        assert not accepted
        assert "Cancel" in captured["default"] and "Cancel" in captured["escape"]
        assert captured["detail"]=="one\ntwo"
    finally:
        dialog.close(); qapp.processEvents()


def test_recycle_route_rejects_unconfigured_ingest_and_boundary_preview_defaults_cancel(
    qapp,tmp_path,monkeypatch,
):
    from PySide6.QtWidgets import QMessageBox
    from qt_app import recycle_bin_dialog as recycle_module
    from qt_app.recycle_bin_dialog import RecycleBinDialog

    state=_state(tmp_path)
    source=tmp_path/"library"
    record=state.recycle.apply_recycle(state.recycle.preview_recycle(_family(source)))
    dialog=RecycleBinDialog(state); dialog.records.selectRow(0)
    state.settings.ingest_directory=""
    notices=[]
    monkeypatch.setattr(
        recycle_module.QMessageBox,"information",
        lambda *args:notices.append(args[2] if len(args)>2 else ""),
    )
    dialog.route_selected_ingest()
    assert notices and "Choose an available Ingest" in notices[-1]
    assert dialog._task is None

    shared_root=tmp_path/"shared"; shared_root.mkdir()
    shared=LibraryProfile.create("Shared",shared_root,LibraryRole.NETWORK_SHARED)
    state.settings.set_library_registry(LibraryProfileRegistry((shared,)))
    plan=state.recycle.preview_route(
        record.id,shared_root,route="library",destination_profile=shared,
    )
    captured={}

    def inspect_exec(box):
        captured["default"]=box.defaultButton().text()
        captured["check"]=box.checkBox()
        captured["accept_enabled"]=next(
            button.isEnabled() for button in box.buttons()
            if button.text()=="Move Exact Files"
        )
        return 0

    monkeypatch.setattr(QMessageBox,"exec",inspect_exec)
    try:
        accepted,confirmed=dialog._confirm_route(
            "Route",(plan,),shared_root,
        )
        assert not accepted and not confirmed
        assert captured["check"] is not None
        assert not captured["accept_enabled"]
        assert "Cancel" in captured["default"]
    finally:
        dialog.close(); qapp.processEvents()


def test_gallery_duplicate_shortcut_is_opt_in_and_keeps_explicit_scope(qapp,tmp_path):
    from qt_app.gallery import ImageCard,ImageCardGrid

    image=_family(tmp_path/"incoming")
    card=ImageCard(image)
    menu,actions=card._build_context_menu()
    assert not actions["duplicate_actions"]
    menu.close()
    card.allow_duplicate_check=True; card.selection_enabled=True
    card.gallery_selection_count=3; card._marked_selected=False
    menu,actions=card._build_context_menu()
    try:
        assert set(actions["duplicate_actions"].values())=={"this","selected"}
        submenu=next(action.menu() for action in menu.actions()
                     if action.text()=="Check for Duplicates…")
        assert {action.text() for action in submenu.actions()}=={
            "This image…","All 3 selected images…",
        }
        grid=ImageCardGrid()
        grid._all_selected={str(tmp_path/"other.png"),str(tmp_path/"third.png")}
        emitted=[]; grid.duplicate_check_requested.connect(emitted.append)
        grid._check_duplicates(str(image),"this")
        grid._check_duplicates(str(image),"selected")
        assert emitted[0]==[image]
        assert set(emitted[1])=={Path(value) for value in grid._all_selected}
        grid._all_selected.clear()
        grid._check_duplicates(str(image),"selected")
        assert len(emitted)==2
        grid.close()
    finally:
        menu.close(); card.close(); qapp.processEvents()
