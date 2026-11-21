"""Visible Rules legacy-value edit, collision recovery and saved readback."""

from __future__ import annotations

import json
import os
from pathlib import Path

from PySide6.QtCore import QPoint,Qt,QTimer
from PySide6.QtGui import QImage,QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialogButtonBox


def test_rules_legacy_list_collision_retry_and_reopen(monkeypatch,tmp_path,qt_test_scope):
    from core import AutomationRuleRepository,TagDatabase
    from core.app_state import AppState
    from core.settings import AppSettings
    from core.automation_rule_conversion import RulePairAdmission
    from qt_app import automation_page,main_window
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    defaults=tmp_path/"defaults";defaults.mkdir()
    user=tmp_path/"user";user.mkdir()
    default_path=defaults/"automation_rules.json"
    user_path=user/"automation_rules.json"
    default_path.write_text("{}",encoding="utf-8")
    user_path.write_text(json.dumps({"variables":{
        "fabric_test":["linen"],"finish_test":["matte"],
    }}),encoding="utf-8")
    for module in (automation_page,main_window):
        monkeypatch.setattr(module,"USER_DATA_DIR",user)
        monkeypatch.setattr(module,"DEFAULTS_DIR",defaults)
    admission=RulePairAdmission(user)
    knowledge=TagDatabase(user/"tags.json",rule_pair_admission=admission)
    knowledge.save()
    settings=AppSettings()
    settings.restore_last_dataset=False
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    state=AppState(settings=settings,knowledge=knowledge)
    app=qt_test_scope.app
    capture_root=os.environ.get("COLLECTIGEN_RULES_VALUES_CAPTURE_DIR")
    captures=[]
    if capture_root:
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name=="nt":
            font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
            app.setFont(QFont("Segoe UI",10))
        apply_theme(app,os.environ.get("COLLECTIGEN_RULES_VALUES_THEME","dark"),False)
        output=claim_output_directory(Path(capture_root))

    window=qt_test_scope.show(TagManagerWindow(
        settings=settings,state=state,genuinely_new_profile=False,
    ))
    window.resize(1920,1080);qt_test_scope.settle(3)

    def capture(stage,dialog=None):
        if not capture_root:return
        import qt_visual_test as visual
        qt_test_scope.settle(2)
        canvas=QImage(1920,1080,QImage.Format_ARGB32);canvas.fill(Qt.black)
        painter=QPainter(canvas);painter.drawPixmap(0,0,window.grab())
        if dialog is not None:
            painter.drawPixmap(QPoint((1920-dialog.width())//2,(1080-dialog.height())//2),dialog.grab())
        painter.end()
        path=output/f"{len(captures)+1:02d}_{stage}.png"
        assert canvas.save(str(path))
        captures.append({"stage":stage,"file":str(path),"issues":visual.inspect(dialog or window)})

    def click(widget):
        assert widget.isVisible() and widget.isEnabled(),widget
        QTest.mouseClick(widget,Qt.LeftButton)

    def choose_tab(tabs,label):
        index=next(i for i in range(tabs.count()) if label in tabs.tabText(i))
        assert tabs.tabBar().isVisible() and tabs.tabBar().isEnabled()
        QTest.mouseClick(tabs.tabBar(),Qt.LeftButton,pos=tabs.tabBar().tabRect(index).center())

    def row(page,name):
        return next(page.value_tree.topLevelItem(i)
            for i in range(page.value_tree.topLevelItemCount())
            if page.value_tree.topLevelItem(i).text(0)==name)

    def open_editor(page,action):
        errors=[]
        def drive():
            dialog=QApplication.activeModalWidget()
            try:
                assert isinstance(dialog,automation_page.ReusableValueEditorDialog)
                action(dialog)
            except BaseException as exc:
                errors.append(f"{type(exc).__name__}: {exc}")
                if dialog is not None:dialog.reject()
        QTimer.singleShot(0,drive)
        click(page.edit_value_button)
        assert not errors,"\n".join(errors)

    item=next(window.navigation.item(i) for i in range(window.navigation.count())
        if window.navigation.item(i).text()=="Rules & Automation")
    window.navigation.scrollToItem(item)
    QTest.mouseClick(window.navigation.viewport(),Qt.LeftButton,
        pos=window.navigation.visualItemRect(item).center())
    page=window.automation_page
    assert page.template_organization_operations.rule_pair_admission is admission
    assert page.template_generation_operations.organization is page.template_organization_operations
    sections=page.settings_navigation.section_list
    assert sections.isVisible() and sections.isEnabled()
    section=next(sections.item(i) for i in range(sections.count())
        if sections.item(i).text()=="Reusable Tags")
    sections.scrollToItem(section)
    QTest.mouseClick(sections.viewport(),Qt.LeftButton,
        pos=sections.visualItemRect(section).center())
    qt_test_scope.settle(2)
    assert page.settings_navigation.current_section=="reusable"
    choose_tab(page.value_sections,"Legacy Compatibility")
    qt_test_scope.settle(3)
    selected=row(page,"fabric_test")
    page.value_tree.scrollToItem(selected)
    QTest.mouseClick(page.value_tree.viewport(),Qt.LeftButton,
        pos=page.value_tree.visualItemRect(selected).center())
    assert page.selected_variable()[2]=="fabric_test"
    capture("selected_legacy_list")
    original=user_path.read_bytes()

    def cancel_draft(dialog):
        dialog.name_input.setText("discarded_name")
        dialog.values_input.setText("discarded value")
        capture("draft_before_cancel",dialog)
        click(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
    open_editor(page,cancel_draft)
    assert user_path.read_bytes()==original
    assert page.selected_variable()[2]=="fabric_test"

    def recover_and_save(dialog):
        dialog.name_input.setText("finish_test")
        dialog.values_input.setText("silk")
        click(dialog.save_button)
        assert dialog.isVisible()
        assert "already exist" in dialog.error.text()
        assert user_path.read_bytes()==original
        capture("collision_retains_draft",dialog)
        click(dialog.scope_toggle)
        assert dialog.scope_details.isVisible()
        capture("expert_scope",dialog)
        newer=AutomationRuleRepository(default_path,user_path)
        newer.set_variable("from_newer",("kept",))
        external=user_path.read_bytes()
        dialog.name_input.setText("fabric_renamed")
        click(dialog.save_button)
        assert dialog.isVisible()
        assert "newer saved rules were left unchanged" in dialog.error.text()
        assert dialog.name_input.text()=="fabric_renamed" and dialog.values_input.text()=="silk"
        assert user_path.read_bytes()==external
        capture("stale_save_retains_draft",dialog)
        click(dialog.save_button)
    open_editor(page,recover_and_save)
    payload=json.loads(user_path.read_text(encoding="utf-8"))
    assert payload["variables"]=={"finish_test":["matte"],"from_newer":["kept"]}
    assert payload["variable_overrides"]=={"fabric_renamed":["silk"]}
    assert page.selected_variable()[2]=="fabric_renamed"
    assert row(page,"finish_test").text(1)=="matte"
    capture("saved_selected_list")

    def reopen(dialog):
        assert dialog.name_input.text()=="fabric_renamed"
        assert dialog.values_input.text()=="silk"
        capture("reopened_saved_list",dialog)
        click(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
    open_editor(page,reopen)
    assert json.loads(user_path.read_text(encoding="utf-8"))==payload
    if capture_root:
        assert len(captures)==7
        assert all(not item["issues"] for item in captures),captures
        (output/"report.json").write_text(json.dumps({
            "scope":"synthetic real-shell Rules legacy list edit and recovery",
            "captures":captures,
        },indent=2),encoding="utf-8")
