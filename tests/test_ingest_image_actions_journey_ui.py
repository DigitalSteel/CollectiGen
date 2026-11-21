"""Visible Ingest inspected-image actions to separate source-bound drafts."""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox


@pytest.mark.parametrize("route", ("remix", "animate", "guided_transform"))
def test_ingest_inspected_image_actions_open_exact_drafts(
    monkeypatch, tmp_path, qt_test_scope, route,
):
    from core import ImageRecord
    from core.generation_execution import SwarmLocalAdapter
    from core.generation_planning import load_plan
    from core.video_generation_draft import VideoAuthoringDraft, load_video_draft
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from core.settings import AppSettings
    from qt_app import generation_workflow, video_generation_workflow, video_generation_dialog
    from qt_app.image_change_goal_dialog import ImageChangeGoalDialog
    import qt_app.main_window as main_window

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    profile_root=tmp_path/"profile"
    for module in (generation_workflow,video_generation_workflow,main_window):
        monkeypatch.setattr(module,"USER_DATA_DIR",profile_root)
    monkeypatch.setattr(generation_workflow,"MODEL_RESOURCES_PATH",tmp_path/"models.json")
    monkeypatch.setattr(video_generation_workflow,"MODEL_RESOURCES_PATH",tmp_path/"models.json")
    monkeypatch.setattr(SwarmLocalAdapter,"probe",lambda *_a,**_k:
        (_ for _ in ()).throw(AssertionError("Opening a draft must not probe a generator")))
    incoming=tmp_path/"Synthetic Ingest"; incoming.mkdir()
    library=tmp_path/"Synthetic Dataset"; library.mkdir()
    source=incoming/"favorite.png"; other=incoming/"checked.png"
    pixels=QImage(320,240,QImage.Format_RGB32); pixels.fill(QColor("#426d93"))
    assert pixels.save(str(source)) and pixels.save(str(other))
    record=ImageRecord(source); record.annotation.sdxl_tags=["synthetic"]
    record.annotation.plain_language=["small blue image"]
    record.save_sidecar()
    source_bytes=source.read_bytes(); sidecar=source.with_suffix(".tags.json")
    sidecar_bytes=sidecar.read_bytes(); source_hash=hashlib.sha256(source_bytes).hexdigest()
    profile=LibraryProfile.create("Synthetic Dataset",library,LibraryRole.CLOUD_SYNCED)
    settings=AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([profile]),active_library_id=profile.stable_id)
    settings.ingest_directory=str(incoming)
    settings.library_scope_ids=[profile.stable_id]
    settings.restore_last_dataset=False
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.gallery_content_level="explicit"
    settings.gallery_hidden_ratings=[]
    settings.gallery_blur_unknown=False
    settings.save()
    app=qt_test_scope.app
    capture_root=os.environ.get("COLLECTIGEN_INGEST_IMAGE_ACTIONS_CAPTURE_DIR")
    captures=[]
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name=="nt":
            font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
            app.setFont(QFont("Segoe UI",10))
        theme=os.environ.get("COLLECTIGEN_INGEST_IMAGE_ACTIONS_THEME","dark")
        assert theme in {"dark","light"}
        apply_theme(app,theme,False)
        visual.OUTPUT=claim_output_directory(Path(capture_root)/route)

    def capture(widget,name):
        if capture_root:
            import qt_visual_test as visual
            captures.append(visual.capture(app,widget,name,
                                           1920 if widget is window else
                                           680 if isinstance(widget,ImageChangeGoalDialog) else 1220,
                                           1080 if widget is window else
                                           470 if isinstance(widget,ImageChangeGoalDialog) else 850))

    def wait(predicate,label,seconds=55):
        deadline=time.monotonic()+seconds
        while not predicate() and time.monotonic()<deadline:
            QTest.qWait(20)
        assert predicate(),label

    def click(button):
        assert button.isVisible() and button.isEnabled(),button.text()
        QTest.mouseClick(button,Qt.LeftButton)

    window=qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings,genuinely_new_profile=False,
    ),size=(1920,1080))
    navigation=window.navigation
    item=next(navigation.item(index) for index in range(navigation.count())
              if navigation.item(index).text()=="Ingest")
    QTest.mouseClick(navigation.viewport(),Qt.LeftButton,
                     pos=navigation.visualItemRect(item).center())
    wait(lambda: hasattr(window,"ingest_page") and window.ingest_page.isVisible(),"Ingest entry")
    page=window.ingest_page
    scan_command=next(command for command in window.command_bar._commands
                      if command.source is page.refresh_button)
    scan_button=next(button for command,button in window.command_bar._buttons
                     if command is scan_command)
    click(scan_button)
    wait(lambda: page._scan_task is None and page._state_scan_task is None
         and source in page.images and other in page.images,"Ingest scan")
    for index in range(page.stage_tabs.count()):
        if str(source) in page.cards:break
        QTest.mouseClick(page.stage_tabs,Qt.LeftButton,
                         pos=page.stage_tabs.tabRect(index).center())
        QTest.qWait(30)
    wait(lambda: str(source) in page.cards and page.cards[str(source)].preview.isVisible(),
         "Source card")
    click(page.cards[str(source)].preview)
    wait(lambda: page.current_path==source and page.inspector_actions.isVisible(),
         "Inspected source")
    page.selected={other}; page.update_selection()
    capture(window,"01_inspected_ingest_image")
    menu=page.inspector_actions.menu(); selected=[]
    def choose_goal():
        chooser=next((widget for widget in app.topLevelWidgets()
                      if isinstance(widget,ImageChangeGoalDialog) and widget.isVisible()),None)
        if chooser is None:
            QTimer.singleShot(20,choose_goal); return
        button=chooser.buttons["transform"]
        assert button.isVisible() and button.isEnabled()
        button.setFocus()
        QTest.keyClick(button,Qt.Key_Space)
        assert button.isChecked()
        capture(chooser,"02_goal_choice")
        click(chooser.continue_button)
    def choose():
        if not menu.isVisible():
            QTimer.singleShot(20,choose); return
        label=("Choose How to Change This Image…" if route=="guided_transform" else
               "Remix This Image…" if route=="remix" else "Animate This Image…")
        action=next(item for item in menu.actions() if item.text()==label)
        selected.append(action.isEnabled())
        if capture_root:
            import qt_visual_test as visual
            assert menu.grab().save(str(Path(visual.OUTPUT)/"02_image_actions_menu.png"))
        if route=="guided_transform":
            QTimer.singleShot(20,choose_goal)
        QTest.mouseClick(menu,Qt.LeftButton,pos=menu.actionGeometry(action).center())
    QTimer.singleShot(0,lambda: click(page.inspector_actions))
    QTimer.singleShot(20,choose)
    wait(lambda:bool(selected),"Visible Image Actions choice",5)
    assert selected==[True]
    if route in {"remix","guided_transform"}:
        wait(lambda:getattr(window,"_generation_dialog",None) is not None,
             "Source-bound Remix draft")
        draft=window._generation_dialog
        wait(lambda:draft.remix_source and draft.plan.source_identity,
             "Exact Remix source")
        assert draft.plan.source_identity["collection"][0]["image_sha256"]==source_hash
        assert draft.plan.request.stages[0].extras["image_task"]=="remix"
        if route=="guided_transform":
            assert draft.plan.target_context["image_origin_intent"]=="transform"
            assert abs(draft.plan.request.denoising_strength-.65)<.001
            assert not draft.repair_intent.isVisible()
        assert draft.seed_mode.currentData()=="random"
        capture(draft,"03_source_bound_remix_draft")
        if route=="remix":
            advanced_index=next(index for index in range(draft.tabs.count())
                                if draft.tabs.tabText(index)=="Advanced")
            QTest.mouseClick(draft.tabs.tabBar(),Qt.LeftButton,
                             pos=draft.tabs.tabBar().tabRect(advanced_index).center())
            assert draft.fragment_tree.isVisible()
            tag=draft.fragment_tree.topLevelItem(0)
            description=draft.fragment_tree.topLevelItem(1)
            assert tag.text(1)=="synthetic" and tag.text(2)=="Tag"
            assert description.text(1)=="small blue image" and description.text(2)=="Description"
            assert tag.data(0,Qt.UserRole)["id"]=="image-0-0"
            assert not draft.apply_fragments_button.isEnabled()
            rect=draft.fragment_tree.visualItemRect(tag)
            QTest.mouseClick(draft.fragment_tree.viewport(),Qt.LeftButton,
                             pos=rect.topLeft()+QPoint(12,rect.height()//2))
            assert tag.checkState(0)==Qt.Checked
            assert draft.apply_fragments_button.isEnabled()
            capture(draft,"04_reviewed_image_fragments")
            click(draft.apply_fragments_button)
            assert "synthetic" in draft.plan.request.positive_prompt
            assert "small blue image" not in draft.plan.request.positive_prompt
            capture(draft,"05_applied_image_fragment")
        saved_path=draft._draft_path
        click(draft.close_button)
        wait(lambda:getattr(window,"_generation_dialog",None) is None,"Remix close")
        saved=load_plan(saved_path)
        assert saved.source_identity["collection"][0]["image_sha256"]==source_hash
        assert saved.request.seed==draft.plan.request.seed
        if route=="remix":
            assert "synthetic" in saved.request.positive_prompt
            assert "small blue image" not in saved.request.positive_prompt
            assert saved.knowledge_fragments[0]["id"]=="image-0-0"
        if route=="guided_transform":
            assert saved.target_context["image_origin_intent"]=="transform"
    else:
        wait(lambda:getattr(window,"_video_generation_dialog",None) is not None,
             "Source-bound Animate draft")
        draft=window._video_generation_dialog
        wait(lambda:draft._source_ref is not None and draft._source_path==source.absolute(),
             "Exact Animate source")
        assert draft._source_snapshot["source_image_sha256"]==source_hash
        capture(draft,"03_source_bound_animate_draft")
        draft.positive.setPlainText("Synthetic character turns toward the camera")
        saved_video=profile_root/"video_generation"/"animate-incomplete.json"
        monkeypatch.setattr(video_generation_dialog.QFileDialog,"getSaveFileName",
                            lambda *_a,**_k:(str(saved_video),""))
        click(draft.save_button)
        wait(lambda:saved_video.is_file() and draft._task is None,"Unfinished Animate save")
        saved=load_video_draft(saved_video)
        assert isinstance(saved,VideoAuthoringDraft)
        assert saved.controls["source_image"]["source_state_sha256"]==draft._source_ref.source_state_sha256
        assert saved.controls["positive"]==draft.positive.toPlainText()
        assert saved.controls["models"]["transformer"]==""
        capture(draft,"04_saved_incomplete_animate_draft")
        click(draft.close_button)
        wait(lambda:getattr(window,"_video_generation_dialog",None) is None,"Animate close")
    assert page.current_path==source and page.selected=={other}
    assert source.read_bytes()==source_bytes and sidecar.read_bytes()==sidecar_bytes
    if capture_root:
        assert all(not report["issues"] for report in captures)
        (Path(capture_root)/route/"report.json").write_text(
            json.dumps({"captures":captures},indent=2),encoding="utf-8",
        )
    wait(lambda:not page.has_active_background_work(),"Ingest settled before close")
    assert window.close()
