from types import SimpleNamespace
from unittest.mock import Mock


class DeferredPool:
    def __init__(self):
        self.tasks=[]

    def start(self,task):
        self.tasks.append(task)


def _dialog(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.problems_dialog import ProblemsDialog

    app=QApplication.instance() or QApplication([])
    settings=SimpleNamespace(
        problems_directory="",working_directory=str(tmp_path),
        gallery_page_size=24,gallery_card_width=168,
        gallery_hidden_ratings=(),gallery_content_level="explicit",
        gallery_blur_unknown=True,
        organization_profile="default",
    )
    moves=SimpleNamespace(record_for_path=lambda _path:None)
    state=SimpleNamespace(settings=settings,moves=moves,knowledge=object())
    monkeypatch.setattr(ProblemsDialog,"refresh",lambda self:None)
    dialog=ProblemsDialog(state); dialog.pool=DeferredPool(); dialog.show(); app.processEvents()
    return app,dialog,moves


def test_problems_scan_keeps_gallery_count_and_moves_activity_to_footer(
    monkeypatch,tmp_path,
):
    from qt_app import problems_dialog as module

    refresh=module.ProblemsDialog.refresh
    app,dialog,_moves=_dialog(monkeypatch,tmp_path)
    problems=tmp_path/"problems"; problems.mkdir()
    dialog.settings.problems_directory=str(problems)
    gallery_count=dialog.count.text()
    try:
        refresh(dialog)

        assert dialog.count.text()==gallery_count
        assert dialog.activity_status.text()=="Scanning Problems in the background…"
        assert dialog.activity_status in dialog._activity_footer.widgets
        assert dialog.activity_status.parentWidget() is dialog._activity_footer.row
        assert dialog._activity_footer.row.isVisible()

        dialog.pool.tasks.pop().run(); app.processEvents()

        assert dialog.activity_status.isHidden()
        assert dialog.count.text()=="0 image group(s)"
        assert dialog.page_label.text()=="No problem images"
        assert "checking" not in dialog.count.text().casefold()
        assert "checking" not in dialog.page_label.text().casefold()
    finally:
        dialog.close(); app.processEvents()


def test_problems_editor_load_is_queued_and_stale_selection_cannot_open_dialog(
    monkeypatch,tmp_path,
):
    from qt_app import problems_dialog as module

    app,dialog,_moves=_dialog(monkeypatch,tmp_path)
    first=tmp_path/"first.png"; second=tmp_path/"second.png"; calls=[]
    monkeypatch.setattr(module,"ImageRecord",lambda path:calls.append(path) or object())
    monkeypatch.setattr(
        module,"ImageDataEditor",
        lambda *_args,**_kwargs:(_ for _ in ()).throw(AssertionError("stale editor opened")),
    )
    dialog.current_path=first
    try:
        gallery_count=dialog.count.text()
        dialog.edit_current()

        assert calls==[]
        assert len(dialog.pool.tasks)==1
        assert dialog.count.text()==gallery_count
        assert dialog.activity_status.text()=="Loading image data in the background…"
        assert dialog.progress.isVisible()
        assert not dialog.edit_button.isEnabled()
        dialog.current_path=second
        dialog.pool.tasks.pop().run(); app.processEvents()

        assert calls==[first]
        assert dialog._operation_task is None
        assert dialog.activity_status.isHidden()
        assert not dialog.edit_button.isEnabled()

        dialog.current_path=second
        dialog.edit_current(); dialog.reject()
        assert dialog.isVisible()
        dialog.pool.tasks.pop().run(); app.processEvents()
        assert calls==[first,second]
        assert not dialog.isVisible()
    finally:
        dialog.close(); app.processEvents()


def test_problems_organize_work_stays_off_the_interface_thread(
    monkeypatch,tmp_path,
):
    from PySide6.QtWidgets import QMessageBox
    from qt_app import problems_dialog as module

    app,dialog,moves=_dialog(monkeypatch,tmp_path)
    path=tmp_path/"problem.png"; destination=tmp_path/"library"
    move_record=SimpleNamespace(operation_id="recorded-move",files=[{"from":"original","to":str(path)}])
    restore=Mock(); move=Mock()
    moves.record_for_path=lambda _path:move_record
    moves.restore_path=restore; moves.move=move
    dialog.changed.connect(Mock())
    refreshed=Mock(); dialog.refresh=refreshed
    monkeypatch.setattr(QMessageBox,"question",lambda *_args,**_kwargs:QMessageBox.Yes)
    dialog.current_path=path
    try:
        database=Mock(); database.load=Mock()
        suggestion=SimpleNamespace(destination=destination,confidence=.9)
        monkeypatch.setattr(module,"CharacterDatabase",lambda _root:database)
        monkeypatch.setattr(
            module,"OrganizationRouter",
            lambda *_args:SimpleNamespace(suggest=lambda _record:suggestion),
        )
        monkeypatch.setattr(module,"ImageRecord",lambda value:SimpleNamespace(image_path=value))
        dialog.current_path=path
        dialog.organize()

        assert not database.load.called and not move.called
        assert len(dialog.pool.tasks)==1
        dialog.pool.tasks.pop().run(); app.processEvents()
        assert database.load.called
        assert not move.called and len(dialog.pool.tasks)==1
        dialog.pool.tasks.pop().run(); app.processEvents()
        assert move.call_args.args==(path,destination)
        assert move.call_args.kwargs["reason"]=="organize from Problems"
        assert move.call_args.kwargs["group_id"].startswith("problems-")
        assert refreshed.call_count==1
    finally:
        dialog.close(); app.processEvents()


def test_problems_close_waits_for_recovery_write_then_refreshes_and_closes(
    monkeypatch,tmp_path,
):
    from PySide6.QtWidgets import QMessageBox

    app,dialog,moves=_dialog(monkeypatch,tmp_path)
    path=tmp_path/"problem.png"
    moves.record_for_path=lambda _path:SimpleNamespace(
        files=[{"from":"original","to":str(path)}],
    )
    restore=Mock(); moves.restore_path=restore
    refreshed=Mock(); dialog.refresh=refreshed
    dialog.previous.setEnabled(False); dialog.next.setEnabled(False)
    monkeypatch.setattr(QMessageBox,"question",lambda *_args,**_kwargs:QMessageBox.Yes)
    dialog.current_path=path
    try:
        dialog._start_background_operation(path,"Restoring image group in the background…",
            lambda:restore(path),dialog._restore_complete,dialog._restore_failed)
        dialog.reject()

        assert dialog.isVisible()
        assert dialog._close_after_operation
        assert dialog.activity_status.text()=="Finishing the current recovery action before closing…"
        assert dialog.count.text()==dialog._operation_previous_count
        dialog.pool.tasks.pop().run(); app.processEvents()

        assert restore.call_args.args==(path,)
        assert refreshed.call_count==0
        assert not dialog.isVisible()
        assert not dialog.previous.isEnabled()
        assert not dialog.next.isEnabled()
    finally:
        dialog.close(); app.processEvents()
