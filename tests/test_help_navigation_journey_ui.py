"""Visible current-page Help route over an unchanged synthetic Dataset selection."""
import json
import os
from pathlib import Path
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor,QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton,QDialogButtonBox


def test_dataset_help_topics_search_close_preserve_selection(monkeypatch,tmp_path,qt_test_scope):
    from core import ImageRecord
    from core.library_profiles import LibraryProfile,LibraryProfileRegistry,LibraryRole
    from core.settings import AppSettings
    from qt_app.components import ContextHelpDialog,PageHeader
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    library=tmp_path/"Synthetic Help Library"; library.mkdir()
    path=library/"selected.png"
    pixels=QImage(320,240,QImage.Format_RGB32); pixels.fill(QColor("#527aab"))
    assert pixels.save(str(path))
    record=ImageRecord(path); record.annotation.sdxl_tags=["blue","shirt"]
    record.save_sidecar()
    profile=LibraryProfile.create("Synthetic Help Library",library,LibraryRole.LOCAL_ONLY)
    settings=AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([profile]),active_library_id=profile.stable_id)
    settings.library_scope_ids=[profile.stable_id]; settings.restore_last_dataset=True
    settings.check_dependencies_on_startup=False; settings.check_updates_on_startup=False
    settings.suggest_wd_for_missing_tags=False; settings.suggest_joycaption_for_missing_descriptions=False
    settings.gallery_content_level="explicit"; settings.gallery_hidden_ratings=[]
    settings.gallery_blur_unknown=False; settings.save()
    app=qt_test_scope.app
    reports=[]; capture_root=os.environ.get("COLLECTIGEN_HELP_JOURNEY_CAPTURE_DIR")
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import build_test_evidence,claim_output_directory
        from version import VERSION
        for name in ("segoeui.ttf","segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/name))>=0
        app.setFont(QFont("Segoe UI",10))
        apply_theme(app,os.environ.get("COLLECTIGEN_HELP_JOURNEY_THEME","dark"),False)
        output=claim_output_directory(Path(capture_root)); monkeypatch.setattr(visual,"OUTPUT",output)

    def wait_for(predicate,label):
        deadline=time.monotonic()+25
        while not predicate() and time.monotonic()<deadline:QTest.qWait(20)
        assert predicate(),label

    def capture(widget,name):
        if capture_root:
            width,height=(1920,1080) if widget is window else (640,520)
            reports.append(visual.capture(app,widget,name,width,height))

    window=qt_test_scope.show(TagManagerWindow(settings=settings,genuinely_new_profile=False))
    window.resize(1920,1080)
    nav=window.navigation
    item=next(nav.item(i) for i in range(nav.count()) if nav.item(i).text()=="Dataset")
    QTest.mouseClick(nav.viewport(),Qt.LeftButton,pos=nav.visualItemRect(item).center())
    refresh=next(b for b in window.findChildren(QAbstractButton) if b.isVisible() and b.text()=="Refresh Libraries")
    QTest.mouseClick(refresh,Qt.LeftButton)
    page=window.dataset_page
    wait_for(lambda:window._scan_thread is None and not page.has_active_background_work()
             and path in page.dataset.images,"Synthetic library scan")
    if page.browse_stage_button.isVisible():QTest.mouseClick(page.browse_stage_button,Qt.LeftButton)
    wait_for(lambda:not page.has_active_background_work() and str(path) in page.cards,"Synthetic Dataset card")
    QTest.mouseClick(page.cards[str(path)].preview,Qt.LeftButton)
    assert page.selected_paths()==[path] or tuple(page.selected_paths())==(path,)
    baseline={p:p.read_bytes() for p in (path,path.with_suffix(".tags.json"))}
    capture(window,"01_dataset_selection")
    window.activateWindow(); window.setFocus()
    QTest.keyClick(window,Qt.Key_F1)
    header=page.findChild(PageHeader)
    wait_for(lambda:isinstance(header._help_dialog,ContextHelpDialog) and header._help_dialog.isVisible(),"F1 Help")
    dialog=header._help_dialog
    before=dialog.guide.toPlainText()
    capture(dialog,"02_help_start")

    def choose_topic(label):
        index=next(i for i in range(dialog.topics.count()) if dialog.topics.itemText(i).strip()==label)
        dialog.topics.setFocus(); QTest.keyClick(dialog.topics,Qt.Key_Home)
        for _ in range(index):QTest.keyClick(dialog.topics,Qt.Key_Down)
        assert dialog.guide.textCursor().block().text()==label

    choose_topic("Review training captions")
    assert "Retry Preview" in before and "Review Exact Training TXT Export" in before
    capture(dialog,"03_caption_topic")
    dialog.activateWindow(); QTest.keyClick(dialog,Qt.Key_F,Qt.ControlModifier)
    assert dialog.find_text.hasFocus()
    QTest.keyClicks(dialog.find_text,"scope")
    assert len(dialog._matches)>1 and dialog.find_status.text().startswith("Match 1 of")
    QTest.keyClick(dialog.find_text,Qt.Key_Return)
    assert dialog.find_status.text().startswith("Match 2 of")
    QTest.mouseClick(dialog.find_previous,Qt.LeftButton)
    assert dialog.find_status.text().startswith("Match 1 of")
    capture(dialog,"04_find_scope")
    dialog.find_text.setFocus(); dialog.find_text.selectAll(); QTest.keyClicks(dialog.find_text,"deliberately-unmatched")
    assert dialog.find_status.text()=="No matches in this guide."
    assert dialog.isVisible() and not dialog.find_next.isEnabled()
    capture(dialog,"05_no_match")
    dialog.find_text.selectAll(); QTest.keyClick(dialog.find_text,Qt.Key_Backspace)
    choose_topic("Prepare selected images")
    assert "Uncheck it for a one-run change" in before
    assert dialog.guide.toPlainText()==before
    capture(dialog,"06_preparation_topic")
    close=dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)
    assert close.isVisible() and close.isEnabled()
    QTest.mouseClick(close,Qt.LeftButton)
    wait_for(lambda:header._help_dialog is None,"Help closed")
    assert tuple(page.selected_paths())==(path,)
    assert {p:p.read_bytes() for p in baseline}==baseline
    capture(window,"07_dataset_return")
    if capture_root:
        assert not {r["name"]:r["issues"] for r in reports if r["issues"]}
        evidence=build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__))
        (output/"report.json").write_text(json.dumps({**evidence,"scope":"Dataset F1 Help topic/search/no-match/close with selection preserved","captures":reports},indent=2),encoding="utf-8")
