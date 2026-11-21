from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import threading
import time

import pytest
from PIL import Image,ImageDraw
from PySide6.QtCore import Qt

from core import (
    AppSettings,BackgroundJobManager,DuplicateDecisionStore,
    DuplicateFinderService,DuplicateIndex,ImageRecord,LibraryProfile,
    LibraryProfileRegistry,LibraryRole,MoveHistoryService,RecycleBinService,
)


@pytest.fixture
def qapp(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _image(path: Path,variant=0):
    image=Image.new("RGB",(96,80),(35+variant,75,145))
    draw=ImageDraw.Draw(image); draw.rectangle((8,8,84,68),outline=(240,210,20),width=5); draw.ellipse((20,20,55,56),fill=(210,35,90))
    image.save(path); return path


def _state(tmp_path,paths):
    root=paths[0].parent
    profile=LibraryProfile.create("Synthetic",root,LibraryRole.LOCAL_ONLY,stable_id="library-synthetic")
    settings=AppSettings(gallery_page_size=12,recycle_directory=str(tmp_path/"recycle"))
    (tmp_path/"recycle").mkdir()
    settings.set_library_registry(LibraryProfileRegistry((profile,)),active_library_id=profile.stable_id)
    manager=SimpleNamespace(
        readable_images=list(paths),validated_records={},index=None,
    )
    dataset=SimpleNamespace(
        readable_images=list(paths),
        scoped_profile_managers=lambda:((profile,manager),),
        profile_manager=lambda identity:(profile,manager) if identity==profile.stable_id else (None,None),
        library_availability=lambda _identity:"current",
    )
    moves=MoveHistoryService(tmp_path/"user"/"move-history.json")
    return SimpleNamespace(
        settings=settings,dataset=dataset,knowledge=SimpleNamespace(find=lambda _value:None),
        jobs=BackgroundJobManager(limits={"cpu":1,"io":1}),moves=moves,
        recycle=RecycleBinService(settings,moves,tmp_path/"user"/"recycle-records"),
        duplicates=DuplicateFinderService(
            DuplicateIndex(tmp_path/"cache"/"duplicates.sqlite3"),
            DuplicateDecisionStore(tmp_path/"user"/"duplicate-decisions.json"),
        ),
    )


def _settle(qapp,condition,limit=300):
    for _index in range(limit):
        qapp.processEvents()
        if condition():return
        __import__("time").sleep(.005)
    raise AssertionError("Qt work did not settle")


def test_duplicate_dialog_uses_pair_sets_and_explicit_keep_recycle_choices(qapp,tmp_path):
    root=tmp_path/"library"; root.mkdir()
    first=_image(root/"first.png"); second=root/"second.png"; second.write_bytes(first.read_bytes())
    third=root/"third.png"; third.write_bytes(first.read_bytes())
    first_record=ImageRecord(first)
    first_record.annotation.sdxl_tags=["person"]
    first_record.annotation.plain_language=["A person in a synthetic test image."]
    first_record.save_sidecar()
    state=_state(tmp_path,(first,second,third))
    state.knowledge=None
    from qt_app.duplicate_finder_dialog import DuplicateFinderDialog

    dialog=DuplicateFinderDialog(
        state,current_paths=(first,second,third),selected_paths=(first,second),
        current_library_id="library-synthetic",
    )
    dialog.show(); qapp.processEvents()
    try:
        assert dialog.reference.currentData() is None
        labels=[
            label.text().casefold()
            for label in dialog.findChildren(
                __import__("PySide6.QtWidgets",fromlist=["QLabel"]).QLabel
            )
        ]
        intro=next(value for value in labels if "separate evidence" in value)
        assert "removed automatically" in intro
        dialog.start_search()
        _settle(qapp,lambda:dialog._task is None and dialog.report is not None)
        _settle(qapp,lambda:
            not dialog.left_preview.viewer._source.isNull()
            and not dialog.right_preview.viewer._source.isNull()
        )
        assert dialog.groups.rowCount()>=1
        assert dialog.report.matched_images>=2
        assert dialog.groups.columnCount()==1
        assert dialog.groups.rowCount()==sum(
            len(group.relations) for group in dialog.report.groups
        )
        assert any(len(group.member_identities)>2 for group in dialog.report.groups)
        assert dialog.groups.rowCount()==3
        assert all(
            len(dialog.groups.item(row,0).data(Qt.UserRole))==3
            for row in range(dialog.groups.rowCount())
        )
        assert dialog.groups.horizontalHeaderItem(0).text()=="Sets"
        assert dialog.groups.cellWidget(0,0) is not None
        assert not hasattr(dialog,"result_tabs")
        assert dialog.evidence.isHidden()
        assert dialog.group_previous.isHidden() and dialog.group_next.isHidden()
        assert dialog.reference.isHidden() and dialog.left_choice.isHidden()
        assert dialog.right_choice.isHidden()
        assert dialog.left_keep.isChecked() and dialog.right_keep.isChecked()
        assert dialog.resolve.text()=="Mark Distinct" and dialog.resolve.isEnabled()

        dialog.right_recycle.setChecked(True); qapp.processEvents()
        assert dialog.resolve.text()=="Review Recycle Plan…"
        assert dialog.resolve.isEnabled()
        assert dialog.left_preview_frame.property("visualStatus")=="green"
        assert dialog.right_preview_frame.property("visualStatus")=="red"
        recommendation=(
            dialog.recommendation.text()+" "+dialog.recommendation.toolTip()
        ).casefold()
        assert "green image will be kept" in recommendation
        assert dialog.left_preview.path is not None and dialog.right_preview.path is not None
        assert "Byte-identical" in dialog.pair_evidence.text() or "Decoded pixels identical" in dialog.pair_evidence.text()
        assert dialog.reveal_pair.isVisible()
        assert dialog.left_preview.reveal_button.isHidden() and dialog.right_preview.reveal_button.isHidden()
        assert dialog.left_preview.viewer.image_label.graphicsEffect() is not None
        assert dialog.right_preview.viewer.image_label.graphicsEffect() is not None
        dialog.reveal_pair.click(); qapp.processEvents()
        assert dialog.left_preview.viewer.image_label.graphicsEffect() is None
        assert dialog.right_preview.viewer.image_label.graphicsEffect() is None
        assert dialog.reveal_pair.text()=="Hide Previews"
        dialog.prepare_for_privacy_capture(); qapp.processEvents()
        assert dialog.left_preview.viewer.image_label.graphicsEffect() is not None
        assert dialog.right_preview.viewer.image_label.graphicsEffect() is not None
        first_row=next(
            row for row in range(dialog.groups.rowCount())
            if first in {
                dialog.report.records[identity].path
                for identity in dialog.groups.item(row,0).data(Qt.UserRole)[1:]
            }
        )
        dialog.groups.selectRow(first_row)
        _settle(qapp,lambda:
            first in {dialog.left_preview.path,dialog.right_preview.path}
            and dialog._details_task is None
        )
        dialog.details_toggle.click(); qapp.processEvents()
        assert not dialog.evidence.isHidden()
        assert dialog.left_detail_values["dimensions"].text()
        assert dialog.right_detail_values["image_knowledge"].text()
        knowledge_by_path={
            dialog.left_preview.path:(
                dialog.left_knowledge_frame.property("visualStatus"),
                dialog.left_knowledge_badge.coverage,
            ),
            dialog.right_preview.path:(
                dialog.right_knowledge_frame.property("visualStatus"),
                dialog.right_knowledge_badge.coverage,
            ),
        }
        assert knowledge_by_path[first][0] in {"green","orange"},dialog._details
        assert knowledge_by_path[first][1].tags_stored is True
        assert knowledge_by_path[first][1].descriptions_stored is True
        other_path=next(path for path in knowledge_by_path if path!=first)
        assert knowledge_by_path[other_path][1].tags_stored is False
        assert knowledge_by_path[other_path][1].descriptions_stored is False
        assert not any("delete" in button.text().casefold() for button in dialog.findChildren(__import__("PySide6.QtWidgets",fromlist=["QPushButton"]).QPushButton))
    finally:
        dialog.close(); qapp.processEvents()


def test_duplicate_dialog_supports_library_tag_ingest_folder_and_selected_scope_controls(qapp,tmp_path):
    root=tmp_path/"library"; root.mkdir(); first=_image(root/"first.png"); second=_image(root/"second.png")
    state=_state(tmp_path,(first,second))
    from qt_app.duplicate_finder_dialog import DuplicateFinderDialog

    dialog=DuplicateFinderDialog(state,current_paths=(first,second),selected_paths=(first,second))
    try:
        labels={dialog.scope.itemData(index):dialog.scope.itemText(index) for index in range(dialog.scope.count())}
        assert {"current_filter","selected","included_libraries","named_library","tag","ingest","folder"}<=set(labels)
        selected=dialog.scope.findData("selected"); dialog.scope.setCurrentIndex(selected)
        scope=dialog._build_scope_value()
        assert scope.label=="Selected Dataset images" and len(scope.items)==2
        assert all(item.source_profile_id=="library-synthetic" for item in scope.items)
        dialog.scope.setCurrentIndex(dialog.scope.findData("named_library"))
        library_scope=dialog._build_scope_value()
        assert "Synthetic" in library_scope.label
    finally:dialog.close()


def test_find_click_prepares_scope_off_the_qt_thread(qapp,tmp_path,monkeypatch):
    root=tmp_path/"library"; root.mkdir()
    first=_image(root/"first.png"); second=root/"second.png"; second.write_bytes(first.read_bytes())
    state=_state(tmp_path,(first,second))
    from qt_app.duplicate_finder_dialog import DuplicateFinderDialog
    dialog=DuplicateFinderDialog(state,current_paths=(first,second))
    original=dialog._build_scope_value; started=threading.Event(); release=threading.Event(); worker_threads=[]
    def delayed(**kwargs):
        worker_threads.append(threading.get_ident()); started.set()
        release.wait(2)
        return original(**kwargs)
    monkeypatch.setattr(dialog,"_build_scope_value",delayed)
    main_thread=threading.get_ident()
    try:
        before=time.perf_counter(); dialog.start_search(); click_seconds=time.perf_counter()-before
        assert click_seconds<.25
        assert dialog._task is not None and not dialog.progress.isHidden()
        _settle(qapp,started.is_set)
        assert worker_threads and worker_threads[0]!=main_thread
        release.set()
        _settle(qapp,lambda:dialog._task is None and dialog.report is not None)
    finally:
        release.set(); dialog.close(); qapp.processEvents()


def test_reopening_duplicate_dialog_restores_latest_session_report(qapp,tmp_path):
    root=tmp_path/"library"; root.mkdir()
    first=_image(root/"first.png")
    second=root/"second.png"; second.write_bytes(first.read_bytes())
    state=_state(tmp_path,(first,second))
    from qt_app.duplicate_finder_dialog import DuplicateFinderDialog

    first_dialog=DuplicateFinderDialog(state,current_paths=(first,second))
    first_dialog.start_search()
    _settle(qapp,lambda:first_dialog._task is None and first_dialog.report is not None)
    report=first_dialog.report; first_dialog.close(); qapp.processEvents()

    reopened=DuplicateFinderDialog(state,current_paths=(first,second))
    try:
        reopened.show()
        _settle(qapp,lambda:reopened._restore_task is None and reopened.report is not None)
        assert reopened.report is report
        assert reopened.lower.value()==95
        assert "restored the latest completed results" in reopened.search_status.text().casefold()
    finally:
        reopened.close(); qapp.processEvents()


def test_linked_comparison_zoom_and_mark_distinct_history_do_not_change_images(qapp,tmp_path,monkeypatch):
    root=tmp_path/"library"; root.mkdir(); first=_image(root/"first.png"); second=root/"second.png"; second.write_bytes(first.read_bytes())
    before={path:path.read_bytes() for path in (first,second)}
    state=_state(tmp_path,(first,second))
    from qt_app.duplicate_finder_dialog import DuplicateFinderDialog
    from PySide6.QtWidgets import QMessageBox
    dialog=DuplicateFinderDialog(state,current_paths=(first,second))
    report=state.duplicates.search(dialog._build_scope_value())
    dialog._search_complete(report); qapp.processEvents()
    try:
        _settle(qapp,lambda:
            not dialog.left_preview.viewer._source.isNull()
            and not dialog.right_preview.viewer._source.isNull()
        )
        original_scale=dialog.left_preview.viewer.zoom_scale; dialog._zoom_both(1.15)
        assert dialog.left_preview.viewer.zoom_scale>original_scale
        assert dialog.right_preview.viewer.zoom_scale==pytest.approx(dialog.left_preview.viewer.zoom_scale)
        records=[report.records[value] for value in report.groups[0].member_identities]
        dialog.left_choice.setCurrentIndex(dialog.left_choice.findData(records[0].identity)); dialog.right_choice.setCurrentIndex(dialog.right_choice.findData(records[1].identity))
        monkeypatch.setattr(QMessageBox,"exec",lambda self: (self.button(QMessageBox.Cancel).click() if False else next(button.click() for button in self.buttons() if button.text()=="Mark Distinct")))
        dialog._mark_distinct()
        _settle(qapp,lambda:dialog._task is None)
        assert dialog.history.isEnabled()
        history=state.duplicates.decisions.history()
        assert len(history)==1
        assert {history[0].first_path,history[0].second_path}=={first,second}
        assert {path:path.read_bytes() for path in (first,second)}==before
    finally:dialog.close(); qapp.processEvents()


def test_distinct_history_can_review_and_remove_any_mark(qapp,tmp_path,monkeypatch):
    root=tmp_path/"library"; root.mkdir()
    first=_image(root/"first.png")
    second=root/"second.png"; second.write_bytes(first.read_bytes())
    state=_state(tmp_path,(first,second))
    from qt_app.duplicate_finder_dialog import DistinctHistoryDialog
    from PySide6.QtWidgets import QMessageBox
    seed=__import__("qt_app.duplicate_finder_dialog",fromlist=["DuplicateFinderDialog"]).DuplicateFinderDialog(
        state,current_paths=(first,second),
    )
    report=state.duplicates.search(seed._build_scope_value()); seed.close()
    records=[report.records[value] for value in report.groups[0].member_identities]
    state.duplicates.decisions.mark_distinct(records[0],records[1])
    dialog=DistinctHistoryDialog(state); changed=[]; dialog.changed.connect(changed.append)
    monkeypatch.setattr(
        QMessageBox,"exec",
        lambda box:next(button.click() for button in box.buttons() if button.text()=="Remove Mark"),
    )
    try:
        dialog.show(); qapp.processEvents()
        assert dialog.table.rowCount()==1 and dialog.remove.isEnabled()
        dialog._remove_selected()
        _settle(qapp,lambda:dialog._task is None and dialog.table.rowCount()==0)
        assert changed and not state.duplicates.decisions.history()
    finally:dialog.close(); qapp.processEvents()


def test_mark_distinct_slow_validation_and_regroup_leave_the_qt_thread(qapp,tmp_path,monkeypatch):
    root=tmp_path/"library"; root.mkdir(); first=_image(root/"first.png"); second=root/"second.png"; second.write_bytes(first.read_bytes())
    state=_state(tmp_path,(first,second))
    from qt_app.duplicate_finder_dialog import DuplicateFinderDialog
    from PySide6.QtWidgets import QMessageBox
    dialog=DuplicateFinderDialog(state,current_paths=(first,second))
    report=state.duplicates.search(dialog._build_scope_value())
    dialog._search_complete(report); qapp.processEvents()
    records=[report.records[value] for value in report.groups[0].member_identities]
    dialog.left_choice.setCurrentIndex(dialog.left_choice.findData(records[0].identity)); dialog.right_choice.setCurrentIndex(dialog.right_choice.findData(records[1].identity))
    started=threading.Event(); release=threading.Event(); worker_threads=[]
    original_current=state.duplicates.index.is_current
    original_regroup=state.duplicates.regroup
    def delayed_current(record):
        worker_threads.append(threading.get_ident()); started.set(); release.wait(2)
        return original_current(record)
    def delayed_regroup(value,**kwargs):
        worker_threads.append(threading.get_ident())
        return original_regroup(value,**kwargs)
    monkeypatch.setattr(state.duplicates.index,"is_current",delayed_current)
    monkeypatch.setattr(state.duplicates,"regroup",delayed_regroup)
    monkeypatch.setattr(QMessageBox,"exec",lambda self:next(button.click() for button in self.buttons() if button.text()=="Mark Distinct"))
    main_thread=threading.get_ident()
    try:
        before=time.perf_counter(); dialog._mark_distinct(); click_seconds=time.perf_counter()-before
        assert click_seconds<.25
        assert dialog._task is not None and not dialog.progress.isHidden()
        assert "checking both current files" in dialog.search_status.text().casefold()
        _settle(qapp,started.is_set)
        assert not state.duplicates.decisions.is_distinct(records[0],records[1])
        release.set(); _settle(qapp,lambda:dialog._task is None)
        assert state.duplicates.decisions.is_distinct(records[0],records[1])
        assert worker_threads and all(value!=main_thread for value in worker_threads)
        assert dialog.history.isEnabled()
    finally:
        release.set(); dialog.close(); qapp.processEvents()


def test_comparison_preview_decode_leaves_the_qt_thread(qapp,tmp_path,monkeypatch):
    root=tmp_path/"library"; root.mkdir(); first=_image(root/"first.png"); second=root/"second.png"; second.write_bytes(first.read_bytes())
    state=_state(tmp_path,(first,second))
    import qt_app.duplicate_finder_dialog as duplicate_dialog_module
    dialog=duplicate_dialog_module.DuplicateFinderDialog(
        state,current_paths=(first,second),
    )
    report=state.duplicates.search(dialog._build_scope_value())
    started=threading.Event(); release=threading.Event(); worker_threads=[]
    original_image=duplicate_dialog_module.QImage
    def delayed_image(path):
        worker_threads.append(threading.get_ident()); started.set(); release.wait(2)
        return original_image(path)
    monkeypatch.setattr(duplicate_dialog_module,"QImage",delayed_image)
    main_thread=threading.get_ident()
    try:
        before=time.perf_counter(); dialog._search_complete(report); render_seconds=time.perf_counter()-before
        assert render_seconds<.25
        _settle(qapp,started.is_set)
        assert dialog.left_preview.path is not None and dialog.right_preview.path is not None
        assert dialog.left_preview.viewer.image_label.text()=="Loading preview…"
        release.set(); _settle(qapp,lambda:
            not dialog.left_preview.viewer._source.isNull()
            and not dialog.right_preview.viewer._source.isNull()
        )
        assert worker_threads and all(value!=main_thread for value in worker_threads)
        assert not dialog.left_preview.viewer._source.isNull()
        assert not dialog.right_preview.viewer._source.isNull()
    finally:
        release.set(); dialog.close(); qapp.processEvents()


def test_duplicate_recycle_moves_only_explicit_non_reference_family_through_org01(qapp,tmp_path,monkeypatch):
    root=tmp_path/"library"; root.mkdir(); reference=_image(root/"reference.png"); selected=root/"selected.png"; selected.write_bytes(reference.read_bytes())
    selected.with_suffix(".tags.json").write_text('{"schema_version":6}',encoding="utf-8")
    state=_state(tmp_path,(reference,selected))
    from qt_app.duplicate_finder_dialog import DuplicateFinderDialog
    from PySide6.QtWidgets import QMessageBox
    dialog=DuplicateFinderDialog(state,current_paths=(reference,selected))
    report=state.duplicates.search(dialog._build_scope_value()); dialog._search_complete(report); qapp.processEvents()
    changed=[]; dialog.changed.connect(changed.append)
    try:
        records={value.path.name:value for value in report.records.values()}
        dialog.reference.setCurrentIndex(dialog.reference.findData(records["reference.png"].identity))
        dialog._selected={str(selected)}; dialog._update_actions(); assert dialog.resolve.isEnabled()
        def accept_move(box):
            next(button for button in box.buttons() if button.text()=="Move to Recycle Bin").click()
        monkeypatch.setattr(QMessageBox,"exec",accept_move)
        dialog._preview_recycle()
        _settle(qapp,lambda:dialog._task is None and not selected.exists())
        assert reference.is_file()
        assert not selected.exists() and not selected.with_suffix(".tags.json").exists()
        assert len(state.recycle.page().items)==1
        assert changed and str(selected) in changed[-1]
        assert state.recycle.page().items[0].status=="active"
    finally:dialog.close(); qapp.processEvents()


def test_frozen_preflight_authority_is_rechecked_inside_write_workers(
    qapp,tmp_path,monkeypatch,
):
    root=tmp_path/"library"; root.mkdir()
    first=_image(root/"first.png")
    second=root/"second.png"; second.write_bytes(first.read_bytes())
    state=_state(tmp_path,(first,second))
    import qt_app.duplicate_finder_dialog as module

    seed=module.DuplicateFinderDialog(state,current_paths=(first,second))
    scope=seed._build_scope_value(); seed.close()
    report=state.duplicates.search(scope)
    authority_calls=[]; main_thread=threading.get_ident()
    def authority_current():
        authority_calls.append(threading.get_ident())
        return False
    dialog=module.DuplicateFinderDialog(
        state,frozen_scope=scope,frozen_mode="preflight",
        initial_report=report,frozen_currentness=lambda:True,
        frozen_authority_currentness=authority_current,
    )
    records=[report.records[value] for value in report.groups[0].member_identities]
    dialog.left_choice.setCurrentIndex(
        dialog.left_choice.findData(records[0].identity)
    )
    dialog.right_choice.setCurrentIndex(
        dialog.right_choice.findData(records[1].identity)
    )
    monkeypatch.setattr(
        module.QMessageBox,"exec",
        lambda box:next(
            button.click() for button in box.buttons()
            if button.text()=="Mark Distinct"
        ),
    )
    monkeypatch.setattr(module.QMessageBox,"warning",Mock())
    try:
        dialog._mark_distinct()
        _settle(qapp,lambda:dialog._task is None)
        assert not state.duplicates.decisions.is_distinct(records[0],records[1])

        dialog.reference.setCurrentIndex(
            dialog.reference.findData(records[0].identity)
        )
        dialog._selected={str(records[1].path)}; dialog._update_actions()
        dialog._preview_recycle()
        _settle(qapp,lambda:dialog._task is None)
        assert first.exists() and second.exists()
        assert authority_calls and all(value!=main_thread for value in authority_calls)
    finally:
        dialog.close(); qapp.processEvents()
        assert state.jobs.shutdown(wait=True)


def test_closing_frozen_review_detaches_from_active_coordinated_search(
    qapp,tmp_path,monkeypatch,
):
    root=tmp_path/"library"; root.mkdir()
    first=_image(root/"first.png")
    second=root/"second.png"; second.write_bytes(first.read_bytes())
    state=_state(tmp_path,(first,second))
    from PySide6.QtWidgets import QDialog
    from qt_app.duplicate_finder_dialog import DuplicateFinderDialog

    seed=DuplicateFinderDialog(state,current_paths=(first,second))
    scope=seed._build_scope_value(); seed.close()
    report=state.duplicates.search(scope)
    started=threading.Event(); release=threading.Event()
    def delayed_search(*_args,**_kwargs):
        started.set(); release.wait(3); return report
    monkeypatch.setattr(state.duplicates,"search",delayed_search)
    dialog=DuplicateFinderDialog(
        state,frozen_scope=scope,frozen_mode="preflight",
        initial_report=report,frozen_currentness=lambda:True,
    )
    try:
        dialog.show(); dialog.start_search()
        _settle(qapp,started.is_set)
        assert dialog._task is not None
        dialog.reject(); qapp.processEvents()
        assert dialog._task is None
        assert dialog.result()==QDialog.Rejected
        assert dialog.isHidden()
    finally:
        release.set(); dialog.close(); qapp.processEvents()
        assert state.jobs.shutdown(wait=True)
