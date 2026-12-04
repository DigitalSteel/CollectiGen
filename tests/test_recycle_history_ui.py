"""Recycle owning-page entry, frozen shared comparison and retained job lifetime."""
from dataclasses import replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtCore import Qt

from core.organization_history import OrganizationFileChange
from core.settings import AppSettings
from qt_app.recycle_bin_dialog import RecycleBinDialog
from test_recycle_history_browser import Service
from test_history_versions_ui import jobs, settle


class UIService(Service):
    def record(self,key):
        record=super().record(key)
        record.kind="image";record.recovery=""
        return record

    def page(self,*,record_ids=("1","2"),**kwargs):
        items=tuple(self.record(key) for key in record_ids if self.statuses.get(key,"active")=="active")
        return SimpleNamespace(page=0,items=items,total=len(items),page_size=24,issues=())

    def validate_root(self):return self.root/"Recycle"

    def preview_history(self,key,**kwargs):
        preview=super().preview_history(key,**kwargs)
        if preview is None:return None
        family=(OrganizationFileChange(self.root/"Recycle"/(key+".png"),self.root/(key+".png"),
            "a"*64,"a"*64,"synthetic-instance",20),)
        return replace(preview,family=family)


def show(scope,jobs,root):
    service=UIService(root)
    state=SimpleNamespace(settings=AppSettings(recycle_directory=str(root/"Recycle")),recycle=service,jobs=jobs,
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        update_long_operation=Mock(),request_long_operation_cancel=Mock())
    dialog=RecycleBinDialog(state)
    scope.show(dialog,size=(1180,760))
    return dialog,service


def compare_selected(scope,window):
    settle(scope,window)
    panel=window.active_panel
    assert panel.tree.topLevelItem(0).checkState(0)==Qt.Checked
    assert panel.compare_button.isVisible() and panel.compare_button.isEnabled()
    assert panel.more.isHidden() and panel.table.isHidden() and panel.apply_button.isHidden()
    panel.compare_button.click();settle(scope,window)
    return panel


def test_exact_native_restore_opens_comparison_before_any_move(qt_test_scope,jobs,tmp_path):
    dialog,service=show(qt_test_scope,jobs,tmp_path)
    dialog._restore_legacy_selected=Mock()
    dialog.records.selectRow(0)
    paths=[];dialog.library_paths_changed.connect(paths.append)
    dialog.restore_selected();settle(qt_test_scope,dialog)
    window=dialog._history_dialogs[0]
    panel=compare_selected(qt_test_scope,window)
    assert window.active_panel.browser.record_ids==("1",)
    assert not service.applied and not dialog._restore_legacy_selected.called
    assert panel.table.isVisible() and panel.apply_button.isVisible()
    admitted=panel._comparison.previews[0]
    panel.apply_button.click();settle(qt_test_scope,window)
    assert service.applied==[admitted]
    assert panel.table.isHidden() and panel.apply_button.isHidden()
    assert paths==[(tmp_path/"Recycle"/"1.png",tmp_path/"1.png")]
    panel.reload_button.click();settle(qt_test_scope,window)
    assert panel.tree.topLevelItem(0).text(2)=="return to recycle"


def test_all_legacy_recovery_keeps_explicit_existing_path(qt_test_scope,jobs,tmp_path):
    dialog,service=show(qt_test_scope,jobs,tmp_path)
    service.legacy.add("1")
    dialog._restore_legacy_selected=Mock()
    dialog.records.selectRow(0)
    dialog.restore_selected();settle(qt_test_scope,dialog)
    assert dialog._restore_legacy_selected.call_args.args[0][0].id=="1"
    assert not getattr(dialog,"_history_dialogs",()) and not service.applied


def test_mixed_legacy_and_native_batch_is_held_without_broadening(qt_test_scope,jobs,tmp_path):
    dialog,service=show(qt_test_scope,jobs,tmp_path)
    service.legacy.add("2")
    dialog._restore_legacy_selected=Mock()
    dialog._review_record_action("restore",(service.record("1"),service.record("2")))
    settle(qt_test_scope,dialog)
    assert "separately" in dialog.operation_status.text()
    assert not service.applied and not dialog._restore_legacy_selected.called
    assert not getattr(dialog,"_history_dialogs",())


def test_held_native_preview_never_falls_back_to_legacy(qt_test_scope,jobs,tmp_path):
    dialog,service=show(qt_test_scope,jobs,tmp_path)
    original=service.preview_history
    service.preview_history=lambda *args,**kwargs:replace(original(*args,**kwargs),held=("Exact lifecycle needs recovery.",))
    dialog._restore_legacy_selected=Mock()
    dialog.records.selectRow(0)
    dialog.restore_selected();settle(qt_test_scope,dialog)
    panel=compare_selected(qt_test_scope,dialog._history_dialogs[0])
    assert not panel.apply_button.isEnabled()
    assert "needs recovery" in panel.detail.toPlainText()
    assert not service.applied and not dialog._restore_legacy_selected.called


def test_close_waits_for_native_write_result_and_refresh(qt_test_scope,jobs,tmp_path):
    dialog,service=show(qt_test_scope,jobs,tmp_path)
    dialog.records.selectRow(0)
    dialog.restore_selected();settle(qt_test_scope,dialog)
    window=dialog._history_dialogs[0]
    panel=compare_selected(qt_test_scope,window)
    entered,release=Event(),Event()
    original=service.apply_history
    def write(*args,**kwargs):
        entered.set()
        assert release.wait(5)
        return original(*args,**kwargs)
    service.apply_history=write
    closed=[];paths=[]
    dialog.finished.connect(closed.append);dialog.library_paths_changed.connect(paths.append)
    panel.apply_button.click()
    try:
        assert entered.wait(2)
        assert not dialog.tabs.isEnabled()
        dialog.reject();qt_test_scope.settle(2)
        assert not closed and dialog.isVisible()
    finally:release.set()
    settle(qt_test_scope,window)
    qt_test_scope.settle(5)
    assert closed and len(paths)==1
