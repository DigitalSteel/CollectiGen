from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from qt_app.ingest_page import IngestPage
from core.organization_history_scope import OrganizationHistoryScope


@pytest.mark.parametrize("outcome", ("late_cancel", "shutdown", "failure_cancel", "failure_shutdown"))
def test_move_preview_late_result_does_not_open_review_or_block_shutdown(monkeypatch, outcome):
    from core.library_move_plan import LibraryMovePlan
    from qt_app import ingest_page as module

    page = Mock()
    page._batch_task = module._BatchTask(lambda *_: None, ())
    page._shutdown_requested = outcome.endswith("shutdown")
    if "cancel" in outcome:
        page._batch_task.cancel()
    page._finish_move_preview_task.side_effect = lambda: setattr(page, "_batch_task", None)
    monkeypatch.setattr(module, "_MovePreviewDialog", Mock(
        side_effect=AssertionError("A cancelled or closing preview cannot open review")))
    monkeypatch.setattr(module.QMessageBox, "critical", Mock(
        side_effect=AssertionError("A cancelled or closing preview cannot interrupt shutdown")))

    if outcome.startswith("failure"):
        module.IngestPage._move_preview_failed(page, "synthetic late failure")
    else:
        module.IngestPage._move_preview_complete(page, LibraryMovePlan())

    page._notify_background_work_finished.assert_called_once_with()
    if not page._shutdown_requested:
        assert "Move to Library again" in page.batch_summary.setText.call_args.args[0]


def test_move_preview_failure_still_explains_genuine_error(monkeypatch):
    from qt_app import ingest_page as module

    page = Mock()
    page._batch_task = module._BatchTask(lambda *_: None, ())
    page._shutdown_requested = False
    page._finish_move_preview_task.side_effect = lambda: setattr(page, "_batch_task", None)
    critical = Mock()
    monkeypatch.setattr(module.QMessageBox, "critical", critical)
    module.IngestPage._move_preview_failed(page, "synthetic preview error")
    critical.assert_called_once_with(page, "Could not preview Move to Library", "synthetic preview error")
    page._notify_background_work_finished.assert_called_once_with()


@pytest.mark.parametrize("action,method", [
    ("library", "batch_organize"), ("problems", "batch_problems"),
    ("recycle", "batch_recycle"), ("folder", "move_active_to_folder"),
])
def test_context_move_preserves_requested_scope_and_blocks_busy_work(action, method):
    page = SimpleNamespace(
        _batch_task=None, batch_organize=Mock(), batch_problems=Mock(),
        batch_recycle=Mock(), move_active_to_folder=Mock(),
    )
    paths = [Path("synthetic-one.png"), Path("synthetic-two.png")]
    IngestPage._gallery_file_action(page, paths, action)
    getattr(page, method).assert_called_once_with(paths)
    page._batch_task = object()
    IngestPage._gallery_file_action(page, paths, action)
    getattr(page, method).assert_called_once_with(paths)


def test_context_review_uses_the_exact_selected_scope_and_blocks_busy_work():
    page = SimpleNamespace(_batch_task=None, review_selected_data=Mock())
    paths = [Path("synthetic-one.png"), Path("synthetic-two.png")]

    IngestPage._gallery_file_action(page, paths, "review_selection")
    page.review_selected_data.assert_called_once_with(paths=paths)

    page._batch_task = object()
    IngestPage._gallery_file_action(page, paths, "review_selection")
    page.review_selected_data.assert_called_once_with(paths=paths)


def test_context_resize_uses_exact_selected_paths_and_blocks_busy_work(monkeypatch):
    from qt_app import resolution_dialog
    open_workspace=Mock()
    monkeypatch.setattr(resolution_dialog,"open_resolution_workspace",open_workspace)
    page=SimpleNamespace(_batch_task=None)
    paths=[Path("synthetic-one.png"),Path("synthetic-two.png")]
    IngestPage._gallery_file_action(page,paths,"resize")
    open_workspace.assert_called_once_with(page,paths=tuple(paths))
    page._batch_task=object()
    IngestPage._gallery_file_action(page,paths,"resize")
    open_workspace.assert_called_once_with(page,paths=tuple(paths))


def test_completion_row_keeps_exact_result_and_history_across_stage_changes(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QPushButton
    app = QApplication.instance() or QApplication([])
    panel = QFrame()
    page = SimpleNamespace(
        completion_panel=panel, completion_layout=QHBoxLayout(panel),
        organize_button=QPushButton(), _move_undo_context=False,
        _completed_library_paths=(),
    )
    stage = ["unprepared"]
    page.stage_tabs = SimpleNamespace(currentIndex=lambda: 0, tabData=lambda _: stage[0])
    try:
        for name in ("unprepared", "partial", "complete", "partial", "complete"):
            stage[0] = name
            for undo in (False, True):
                page._move_undo_context = undo
                IngestPage._sync_completion_panel(page)
                assert panel.isHidden() is (not undo)
                assert page.organize_button.isHidden() is (name != "complete")
        page._completed_library_paths=(Path("synthetic-completed.png"),)
        page._move_undo_context=False
        IngestPage._sync_completion_panel(page)
        assert not panel.isHidden()
        assert page.completion_layout.indexOf(page.organize_button)==-1
        page._completed_library_paths=()
        page._organization_action="add"
        page._organization_scope=OrganizationHistoryScope("ingest-add-test",(),(),"op_"+"a"*32)
        IngestPage._sync_completion_panel(page)
        assert not panel.isHidden(), "A first-family recovery must not disappear with zero completed operations"
    finally:
        panel.close()
        app.processEvents()


def test_populated_complete_ingest_layout_keeps_move_below_summary_without_actions(
    monkeypatch,tmp_path,
):
    import json
    import os

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QPoint,QThreadPool
    from PySide6.QtGui import QColor,QFont,QFontDatabase,QFontMetrics,QImage
    from PySide6.QtWidgets import QApplication,QAbstractButton,QPushButton
    from core import TagDatabase
    from core.ingest_gallery_projection import RevisionDict
    from core.settings import AppSettings
    from qt_app import ingest_page as module
    from qt_app.theme import apply_theme

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    if os.name=="nt" and app.platformName()=="offscreen":
        font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        if "Segoe UI" not in QFontDatabase.families():
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
        app.setFont(QFont("Segoe UI",10))
    apply_theme(app,"dark",False)
    font_metrics=QFontMetrics(app.font())
    assert all(font_metrics.inFontUcs4(ord(value)) for value in "A•…")
    incoming=tmp_path/"incoming"; incoming.mkdir()
    user=tmp_path/"user"; user.mkdir()
    monkeypatch.setattr(module,"USER_DATA_DIR",user)
    monkeypatch.setattr(module,"CATEGORIES_PATH",user/"categories.json")
    monkeypatch.setattr(module.IngestPage,"_start_conflict_preparation",lambda self:None)
    monkeypatch.setattr(module,"content_safety_policy",lambda:None)

    settings=AppSettings(ingest_directory=str(incoming))
    settings.suggest_wd_for_missing_tags=False
    settings.suggest_joycaption_for_missing_descriptions=False
    settings.gallery_content_level="explicit"
    settings.gallery_hidden_ratings=[]
    settings.gallery_blur_unknown=False
    settings.save=Mock()
    state=SimpleNamespace(
        settings=settings,
        knowledge=TagDatabase(user/"tags.json"),
        duplicates=SimpleNamespace(badge_for_path=lambda _path:None),
        moves=SimpleNamespace(
            last_available=lambda:None,can_undo=lambda:False,
        ),
    )
    images=[]
    for index,color in enumerate(("#617a8b","#8b6b61"),1):
        path=incoming/f"complete-{index}.png"
        image=QImage(320,240,QImage.Format_ARGB32)
        image.fill(QColor(color)); assert image.save(str(path))
        images.append(path)

    page=module.IngestPage(state,defer_expensive_initialization=True)
    page.resize(1920,1040)
    page.images=list(images)
    page._state_cache=RevisionDict({
        path:(
            (),
            ("reviewed","green","Complete","Ready for organization"),
            ("2026-09-13T00:00:00+00:00","2026-09-13T00:00:00+00:00"),
            "complete",None,None,
        )
        for path in images
    })
    page.selected=set(images)
    page.stage_tabs.setCurrentIndex(2)
    page.show(); page.render_page(); page.update_responsive_layout()
    QThreadPool.globalInstance().waitForDone(5000); app.processEvents()
    for path,card in page.cards.items():
        card.set_thumbnail(QImage(str(path)))
    app.processEvents()
    try:
        assert (page.width(),page.height())==(1920,1040)
        prep=page.preparation_controls
        move=page.organize_button
        batch=page.batch_actions
        summary=prep.summary
        move_top=move.mapTo(batch,QPoint()).y()
        move_right=move.mapTo(batch,QPoint()).x()+move.width()
        prep_bottom=prep.mapTo(batch,QPoint()).y()+prep.height()
        summary_bottom=summary.mapTo(batch,QPoint()).y()+summary.height()
        right_margin=batch.layout().contentsMargins().right()
        expected_right=batch.width()-right_margin
        visible_actions=[
            button for button in page.findChildren(QAbstractButton)
            if button.isVisible() and button.text().strip()=="Actions"
        ]

        assert not hasattr(page,"selection_actions")
        assert visible_actions==[]
        assert isinstance(move,QPushButton)
        assert move.text()=="Move to…"
        assert move.property("primary") is True
        assert move.isVisible() and move.isEnabled()
        assert move.menu() is not None
        assert prep.action_button.height()==prep.action_button.sizeHint().height()
        assert move.height()<=prep.action_button.height()<=move.height()+4
        assert page.completion_layout.indexOf(move)==-1
        assert prep.action_row.indexOf(move)==-1
        assert move_top>=max(prep_bottom,summary_bottom)
        assert abs(move_right-expected_right)<=2
        assert not prep.summary.wordWrap()
        assert all(
            sum(action[0]=="review_selection" for action in card._file_actions)==1
            for card in page.cards.values()
        )
        assert all(
            card.preview.pixmap() is not None and not card.preview.pixmap().isNull()
            for card in page.cards.values()
        )

        selected_before=set(page.selected)
        cache_before=dict(page._state_cache)
        page.stage_tabs.setCurrentIndex(1); app.processEvents()
        assert move.isHidden()
        page.stage_tabs.setCurrentIndex(2); app.processEvents()
        assert move.isVisible() and move.isEnabled()
        assert page.selected==selected_before
        assert dict(page._state_cache)==cache_before
        for path,card in page.cards.items():
            card.set_thumbnail(QImage(str(path)))
        app.processEvents()
        assert all(
            card.preview.pixmap() is not None and not card.preview.pixmap().isNull()
            for card in page.cards.values()
        )

        artifact_root=Path(
            os.environ.get("COLLECTIGEN_LAYOUT_ARTIFACT_ROOT",str(tmp_path))
        )
        artifact_root.mkdir(parents=True,exist_ok=True)
        screenshot=artifact_root/"layout-ingest-complete-selection.png"
        measurements=artifact_root/"layout-ingest-measurements.json"
        assert page.grab().save(str(screenshot))
        measurements.write_text(json.dumps({
            "viewport":{"width":page.width(),"height":page.height()},
            "image_actions":{
                "x":batch.mapTo(page,QPoint()).x(),
                "y":batch.mapTo(page,QPoint()).y(),
                "width":batch.width(),"height":batch.height(),
            },
            "preparation":{
                "bottom":prep_bottom,"summary_bottom":summary_bottom,
                "launcher_rendered_height":prep.action_button.height(),
                "launcher_size_hint":prep.action_button.sizeHint().height(),
                "launcher_minimum_size_hint":(
                    prep.action_button.minimumSizeHint().height()
                ),
                "undo_declared_min_height":prep.undo_button.minimumHeight(),
            },
            "move":{
                "top":move_top,"right":move_right,
                "expected_right":expected_right,
                "width":move.width(),"height":move.height(),
            },
            "visible_actions_button_count":len(visible_actions),
            "selected_count":len(page.selected),
            "font":app.font().family(),
            "font_point_size":app.font().pointSizeF(),
            "font_pixel_size":app.font().pixelSize(),
            "font_metrics_height":font_metrics.height(),
            "required_glyphs_present":True,
        },indent=2),encoding="utf-8")
        page.resize(1000,1040); page.update_responsive_layout(); app.processEvents()
        assert prep.summary.wordWrap()
    finally:
        page.close(); QThreadPool.globalInstance().waitForDone(5000)
        app.processEvents()
