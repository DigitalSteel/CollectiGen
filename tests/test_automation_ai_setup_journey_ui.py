"""Visible Rules policy to Setup prerequisite and back, without implicit policy writes."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest


def test_rules_preset_setup_return_keeps_review_until_deliberate_save(
    monkeypatch,tmp_path,qt_test_scope,
):
    from core import settings as settings_module
    from core.settings import AppSettings
    from qt_app import automation_page,main_window
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    settings_path=tmp_path/"settings.json"
    monkeypatch.setattr(settings_module,"DEFAULT_SETTINGS_PATH",settings_path)
    monkeypatch.setattr(main_window,"SETTINGS_PATH",settings_path)
    monkeypatch.setattr(
        automation_page.AutomationPage,"_inspect_behavior_capabilities",
        staticmethod(lambda _settings:(False,False,0)),
    )
    settings=AppSettings()
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.restore_last_dataset=False
    settings.ai_models_directory=str(tmp_path/"synthetic-models")
    settings.enabled_wd_taggers=[]
    settings.auto_run_wd_on_managed_images=True
    settings.save(settings_path)
    original_save=AppSettings.save
    def save_in_fixture(self,path=None,**kwargs):
        return original_save(self,settings_path if path is None else path,**kwargs)
    monkeypatch.setattr(AppSettings,"save",save_in_fixture)

    capture_root=os.environ.get("COLLECTIGEN_AUTOMATION_SETUP_CAPTURE_DIR")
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
        apply_theme(qt_test_scope.app,"dark",False)
        visual.OUTPUT=claim_output_directory(Path(capture_root))
    def capture(window,name):
        if capture_root:
            reports.append(visual.capture(qt_test_scope.app,window,name,1920,1080))
    def click(widget):
        assert widget.isVisible() and widget.isEnabled()
        QTest.mouseClick(widget,Qt.LeftButton)
        qt_test_scope.settle(2)

    window=qt_test_scope.show(
        TagManagerWindow(settings=settings,genuinely_new_profile=False),
        size=(1920,1080),
    )
    navigation=window.navigation
    item=next(navigation.item(i) for i in range(navigation.count())
              if navigation.item(i).text()=="Rules & Automation")
    QTest.mouseClick(navigation.viewport(),Qt.LeftButton,
                     pos=navigation.visualItemRect(item).center())
    qt_test_scope.settle(2)
    page=window.automation_page
    sections=page.settings_navigation.section_list
    ai_item=next(sections.item(i) for i in range(sections.count())
                 if sections.item(i).text()=="AI Analysis Defaults")
    QTest.mouseClick(sections.viewport(),Qt.LeftButton,
                     pos=sections.visualItemRect(ai_item).center())
    qt_test_scope.settle(2)
    assert page.choose_ai_models.isVisible()
    page.behavior_preset.setCurrentIndex(page.behavior_preset.findData("review"))
    qt_test_scope.settle(2)
    assert page.stage_behavior_preset.isEnabled()
    assert "Nothing changes until" in page.behavior_preset_preview.text()
    capture(window,"01_rules_preset_prerequisite")

    click(page.choose_ai_models)
    setup=window.setup_page
    assert window.stack.currentWidget() is setup
    assert setup.automation_return_panel.isVisible()
    assert setup.navigator.current_section=="ai_models_runtime"
    assert setup.ai_sections.currentIndex()==setup._subsection_indexes["ai"]["sdxl"]
    assert AppSettings.load(settings_path).auto_run_wd_on_managed_images
    capture(window,"02_setup_model_controls")

    original_confirm_leave=setup.confirm_leave
    monkeypatch.setattr(setup,"confirm_leave",lambda:False)
    click(setup.automation_return_panel.action_button)
    assert window.stack.currentWidget() is setup
    assert setup.automation_return_panel.isVisible()
    assert page.behavior_preset.currentData()=="review"
    monkeypatch.setattr(setup,"confirm_leave",original_confirm_leave)
    click(setup.automation_return_panel.action_button)
    assert window.stack.currentWidget() is page
    assert setup.automation_return_panel.isHidden()
    assert page.behavior_preset.currentData()=="review"
    assert page.stage_behavior_preset.isEnabled()
    assert AppSettings.load(settings_path).auto_run_wd_on_managed_images
    capture(window,"03_rules_review_retained")

    click(page.stage_behavior_preset)
    assert page.save_behavior.isEnabled()
    click(page.save_behavior)
    assert not AppSettings.load(settings_path).auto_run_wd_on_managed_images
    assert "no job was started" in page.behavior_status.text()
    capture(window,"04_rules_deliberate_save")
    if capture_root:
        # Keep geometry traversal and subsequent Qt editing in separate runs.
        # The ordinary no-capture route below still exercises expert readback.
        assert all(report["issues"]==[] for report in reports)
        return

    expert_item=next(sections.item(i) for i in range(sections.count())
                     if sections.item(i).text()=="Tag Suggestions")
    QTest.mouseClick(sections.viewport(),Qt.LeftButton,
                     pos=sections.visualItemRect(expert_item).center())
    qt_test_scope.settle(2)
    threshold=page.behavior_general_threshold
    assert threshold.isVisible() and threshold.isEnabled()
    QTest.mouseClick(threshold,Qt.LeftButton)
    QTest.keyClick(threshold,Qt.Key_A,Qt.ControlModifier)
    QTest.keyClicks(threshold,"0.60")
    QTest.keyClick(threshold,Qt.Key_Return)
    qt_test_scope.settle(2)
    assert threshold.value()==.6
    assert page.save_behavior.isEnabled()
    click(page.save_behavior)
    assert AppSettings.load(settings_path).wd_general_threshold==.6
