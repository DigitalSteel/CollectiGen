"""Connected Rules route for independently saved export and file protection policies."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest


def test_rules_export_and_file_protection_keep_independent_save_boundaries(
    monkeypatch,tmp_path,qt_test_scope,
):
    from core import AppSettings,ReviewTaskDatabase,TagDatabase
    from core.app_state import AppState
    from qt_app import automation_page,main_window
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    user=tmp_path/"user"; user.mkdir()
    cache=tmp_path/"cache"; cache.mkdir()
    import core.app_state as app_state_module
    monkeypatch.setattr(app_state_module,"USER_DATA_DIR",user)
    monkeypatch.setattr(app_state_module,"CACHE_DIR",cache)
    monkeypatch.setattr(automation_page,"USER_DATA_DIR",user)
    settings_path=tmp_path/"settings.json"
    monkeypatch.setattr(main_window,"SETTINGS_PATH",settings_path)
    settings=AppSettings()
    settings.restore_last_dataset=False
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.save(settings_path)
    fail_next=[False]
    def save_settings():
        if fail_next[0]:
            fail_next[0]=False
            raise OSError("synthetic settings write failure")
        return AppSettings.save(settings,settings_path)
    settings.save=save_settings
    tags=TagDatabase(user/"tags.json"); tags.save()
    reviews=ReviewTaskDatabase(user/"reviews.json"); reviews.save()
    state=AppState(settings=settings,knowledge=tags,reviews=reviews)
    capture_root=os.environ.get("COLLECTIGEN_RULES_EXPORT_CAPTURE_DIR")
    reports=[]
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        for name in ("segoeui.ttf","segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
        qt_test_scope.app.setFont(QFont("Segoe UI",10))
        apply_theme(qt_test_scope.app,
                    os.environ.get("COLLECTIGEN_RULES_EXPORT_THEME","dark"),False)
        visual.OUTPUT=claim_output_directory(Path(capture_root))
    def capture(stage):
        if capture_root:
            reports.append(visual.capture(qt_test_scope.app,window,stage,1920,1080))
    window=qt_test_scope.show(TagManagerWindow(
        settings=settings,state=state,genuinely_new_profile=False,
    ),size=(1920,1080))
    navigation=window.navigation
    item=next(navigation.item(i) for i in range(navigation.count())
              if navigation.item(i).text()=="Rules & Automation")
    QTest.mouseClick(navigation.viewport(),Qt.LeftButton,
                     pos=navigation.visualItemRect(item).center())
    qt_test_scope.settle(2)
    page=window.automation_page
    capture("01_rules_start")
    sections=page.settings_navigation.section_list
    def choose(label):
        item=next(sections.item(i) for i in range(sections.count())
                  if sections.item(i).text()==label)
        QTest.mouseClick(sections.viewport(),Qt.LeftButton,
                         pos=sections.visualItemRect(item).center())
        qt_test_scope.settle(2)
    def click(widget):
        assert widget.isVisible() and widget.isEnabled()
        QTest.mouseClick(widget,Qt.LeftButton)
        qt_test_scope.settle(2)

    choose("Export Content")
    assert page.export_content_rating.isVisible()
    assert not page.external_write_backup_mode.isVisible()
    QTest.keyClick(page.export_content_rating,Qt.Key_Up)
    qt_test_scope.settle(2)
    assert page.export_content_rating.currentData()=="questionable"
    assert page.save_export_content_policy.isEnabled()
    assert AppSettings.load(settings_path).export_content_level!="questionable"
    capture("02_export_staged")

    choose("File Protection")
    assert page.external_write_backup_mode.isVisible()
    assert not page.export_content_rating.isVisible()
    assert "saves this policy immediately" in page.external_write_save_note.text()
    QTest.keyClick(page.external_write_backup_mode,Qt.Key_Down)
    qt_test_scope.settle(2)
    assert page.external_write_backup_mode.currentData()=="ask"
    saved=AppSettings.load(settings_path)
    assert saved.external_write_backup_mode=="ask"
    assert saved.export_content_level!="questionable"
    capture("03_protection_saved_export_staged")

    choose("Export Content")
    assert page.export_content_rating.currentData()=="questionable"
    assert page.save_export_content_policy.isEnabled()
    fail_next[0]=True
    click(page.save_export_content_policy)
    assert page.save_export_content_policy.isEnabled()
    assert "prior verified export content policy remains active" in page.export_content_status.text()
    assert window.statusBar().currentMessage().startswith(
        "Export content policy was not saved\n"
    )
    assert AppSettings.load(settings_path).export_content_level!="questionable"
    capture("04_export_save_failed")
    click(page.save_export_content_policy)
    saved=AppSettings.load(settings_path)
    assert saved.export_content_level=="questionable"
    assert saved.external_write_backup_mode=="ask"
    assert not page.save_export_content_policy.isEnabled()
    assert "Export content policy was not saved" not in window.statusBar().currentMessage()
    choose("File Protection")
    choose("Export Content")
    assert page.export_content_rating.currentData()=="questionable"
    assert not page.save_export_content_policy.isEnabled()
    capture("05_export_saved_after_return")
    if capture_root:
        assert all(report["issues"]==[] for report in reports)
