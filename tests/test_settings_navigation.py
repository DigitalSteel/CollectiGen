from unittest.mock import Mock

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QTabWidget, QVBoxLayout, QWidget

from qt_app.components import DisclosureButton
from qt_app.settings_navigation import SettingsNavigator

pytestmark=pytest.mark.usefixtures("qt_test_scope")


def test_setup_history_search_reveals_shared_group_without_saving(tmp_path):
    from core.settings import AppSettings
    from qt_app.pages import SetupPage
    settings = AppSettings()
    settings.save = Mock()
    page = SetupPage(settings)
    page.resize(1760, 900)
    page.show()
    page.navigator.search.setText("history folder")
    QApplication.processEvents()
    matches = [page.navigator.section_list.item(index).text() for index in range(page.navigator.section_list.count())]
    assert any("History & Versions" in text for text in matches)
    page.navigator.search.setFocus()
    QTest.keyClick(page.navigator.search, Qt.Key_Return)
    QApplication.processEvents()
    assert page.folder_locations.groups["history"].isVisible()
    assert page.navigator.current_section == "libraries_storage"
    settings.save.assert_not_called()
    page.close()


def test_setup_swarm_search_reveals_the_owning_task_without_saving():
    from core.settings import AppSettings
    from qt_app.pages import SetupPage
    settings = AppSettings()
    settings.save = Mock()
    page = SetupPage(settings)
    page.resize(1760, 900)
    page.show()
    try:
        page.navigator.search.setText("Review SwarmUI Update")
        QApplication.processEvents()
        page.navigator.search.setFocus()
        QTest.keyClick(page.navigator.search, Qt.Key_Return)
        QApplication.processEvents()
        assert page.swarm_runtime.task_nav.currentRow() == 3
        assert page.swarm_runtime.update_button.isVisible()
        settings.save.assert_not_called()
    finally:
        page.close()


def test_setup_offline_search_opens_named_transfer_task_without_saving():
    import os
    from pathlib import Path
    from core.settings import AppSettings
    from qt_app.pages import SetupPage
    output = os.environ.get("COLLECTIGEN_COMPONENT_TASKS_CAPTURE_DIR")
    if output:
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(fonts / name)) >= 0
            QApplication.instance().setFont(QFont("Segoe UI", 10))
        apply_theme(QApplication.instance(),
                    os.environ.get("COLLECTIGEN_COMPONENT_TASKS_THEME", "dark"), False)
        import qt_visual_test as visual
        visual.OUTPUT = claim_output_directory(Path(output))
        reports = []
        def capture(name):
            reports.append(visual.capture(QApplication.instance(), page, name, 1920, 1080))
    else:
        def capture(_name):
            return
    settings = AppSettings()
    settings.save = Mock()
    page = SetupPage(settings)
    page.resize(1920 if output else 1760, 1080 if output else 900)
    page.show()
    try:
        page.navigator.search.setText("Import offline model pack")
        QApplication.processEvents()
        page.navigator.search.setFocus()
        QTest.keyClick(page.navigator.search, Qt.Key_Return)
        QApplication.processEvents()
        panel = page.dependency_panel
        assert page.navigator.current_section == "components_downloads"
        assert panel.task_tabs.currentIndex() == panel.task_indexes["offline"]
        assert panel.import_pack_button.isVisible()
        capture("02_offline_transfer")
        panel.select_task("install")
        capture("01_install_or_repair")
        page.navigator.search.setText("Technical component inventory")
        QApplication.processEvents()
        page.navigator.search.setFocus()
        QTest.keyClick(page.navigator.search, Qt.Key_Return)
        QApplication.processEvents()
        assert panel.task_tabs.currentIndex() == panel.task_indexes["inventory"]
        capture("03_technical_inventory")
        settings.save.assert_not_called()
        if output:
            assert all(not report["issues"] for report in reports), [
                (report["name"], report["issues"]) for report in reports if report["issues"]
            ]
    finally:
        page.close()


def test_search_reveals_exact_hidden_tab_and_disclosure_without_saving(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    app=QApplication.instance() or QApplication([])
    navigator=SettingsNavigator()
    tabs=QTabWidget(); tabs.tabBar().hide()
    first=QWidget(); tabs.addTab(first,"First")
    second=QWidget(); body=QVBoxLayout(second); tabs.addTab(second,"Second")
    advanced=QWidget(); advanced_body=QVBoxLayout(advanced)
    control=QLineEdit("pending value"); advanced_body.addWidget(control)
    toggle=DisclosureButton("Advanced…","Hide Advanced",advanced)
    body.addWidget(toggle); body.addWidget(advanced)
    navigator.set_content(tabs)
    opened=Mock()
    navigator.add_section("models","AI Models",lambda:(opened(),tabs.setCurrentIndex(0)))
    navigator.add_target("models","GPU memory",control,keywords=("VRAM device",))
    navigator.select_section("models")
    navigator.resize(900,600); navigator.show(); app.processEvents()
    assert not control.isVisible()
    opened.reset_mock()
    navigator.search.setText("vram")
    app.processEvents()
    assert opened.call_count==0
    assert navigator.section_list.count()==1
    navigator.search.setFocus()
    QTest.keyClick(navigator.search,Qt.Key_Return)
    app.processEvents()
    assert tabs.currentWidget() is second
    assert toggle.isChecked()
    assert control.isVisible() and control.hasFocus()
    assert control.text()=="pending value"
    navigator.close()


def test_no_search_result_preserves_current_editor_and_clear_restores_sections(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    app=QApplication.instance() or QApplication([])
    navigator=SettingsNavigator(); current=Mock()
    navigator.add_section("prepare","Prepare Images",current)
    navigator.select_section("prepare"); current.reset_mock()
    navigator.search.setText("unknown option")
    assert navigator.section_list.count()==0
    assert not navigator.empty.isHidden()
    assert navigator.current_section=="prepare"
    current.assert_not_called()
    navigator.search.clear()
    assert navigator.section_list.count()==1
    assert navigator.section_list.currentItem().text()=="Prepare Images"
    assert not navigator.select_section("missing")
    current.assert_not_called()
    navigator.close()


def test_specific_search_precedes_section_and_does_not_inherit_unrelated_keywords():
    app=QApplication.instance() or QApplication([])
    navigator=SettingsNavigator()
    navigator.add_section("prepare","Prepare Images",lambda:None,keywords=("reuse",))
    reuse=QLineEdit(); evidence=QLineEdit()
    navigator.add_target("prepare","Reuse matching AI results",reuse)
    navigator.add_target("prepare","Read adjacent evidence",evidence)
    navigator.search.setText("reuse")
    assert [navigator.section_list.item(i).text() for i in range(navigator.section_list.count())]==[
        "Reuse matching AI results\nPrepare Images","Prepare Images",
    ]
    navigator.close(); reuse.close(); evidence.close()


def test_search_accepts_conservative_typo_and_keeps_draft_unchanged():
    app=QApplication.instance() or QApplication([])
    navigator=SettingsNavigator(); opened=Mock()
    navigator.add_section("models","AI Models",opened)
    draft=QLineEdit("unsaved model choice")
    navigator.add_target("models","Memory settings",draft)
    navigator.search.setText("settigns")
    app.processEvents()
    assert navigator.section_list.count()==1
    assert navigator.section_list.item(0).text()=="Memory settings\nAI Models"
    opened.assert_not_called()
    assert draft.text()=="unsaved model choice"
    navigator.close(); draft.close()


def test_public_destinations_activate_only_objects_owned_by_navigator():
    app=QApplication.instance() or QApplication([])
    navigator=SettingsNavigator(); opened=Mock()
    control=QLineEdit("pending")
    navigator.add_section("models","AI Models",opened)
    navigator.add_target("models","GPU memory",control)
    section,target=navigator.destinations()
    assert navigator.destinations()==(section,target)
    navigator.activate_destination(target)
    opened.assert_called_once_with()
    assert control.text()=="pending"
    other=SettingsNavigator()
    other.add_section("models","AI Models",lambda:None)
    with pytest.raises(ValueError,match="does not belong"):
        navigator.activate_destination(other.destinations()[0])
    navigator.close(); other.close(); control.close()
