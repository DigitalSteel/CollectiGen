"""Visible Tag Encyclopedia category correction and saved readback."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from PySide6.QtCore import QPoint,Qt,QTimer
from PySide6.QtGui import QFont,QFontDatabase,QImage,QPainter
from PySide6.QtTest import QSignalSpy,QTest
from PySide6.QtWidgets import QApplication,QDialogButtonBox,QLabel,QMenu,QScrollArea


def test_category_details_from_tag_encyclopedia(monkeypatch,tmp_path,qt_test_scope):
    from core import CategoryRegistry,TagDatabase
    from core.app_state import AppState
    from core.settings import AppSettings
    from qt_app import knowledge_page,main_window
    from qt_app.category_workspace import CategoryDetailsDialog
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    for module in (knowledge_page,main_window):
        for name,relative in (
            ("USER_DATA_DIR","user"),("CATEGORIES_PATH","categories.json"),
            ("PATTERNS_PATH","patterns.json"),("RELATIONSHIPS_PATH","relationships.json"),
            ("CONSUMER_POLICIES_PATH","consumer_policies.json"),
        ):
            if hasattr(module,name):monkeypatch.setattr(module,name,tmp_path/relative)
    tag_path=tmp_path/"user"/"tags.json"
    tag_path.parent.mkdir()
    tags=TagDatabase(tag_path)
    tags.add_known_tag("synthetic category example",category="image")
    tags.save()
    settings=AppSettings()
    settings.restore_last_dataset=False
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    capture_root=os.environ.get("COLLECTIGEN_CATEGORY_DETAILS_CAPTURE_DIR")
    captures=[]
    if capture_root:
        from qt_app.theme import apply_theme
        font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        for filename in ("segoeui.ttf","segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root/filename))>=0
        qt_test_scope.app.setFont(QFont("Segoe UI",10))
        apply_theme(qt_test_scope.app,"dark",False)
        output=Path(capture_root)
        output.mkdir(parents=True,exist_ok=True)
    window=qt_test_scope.show(TagManagerWindow(
        settings=settings,state=AppState(settings=settings,knowledge=tags),
        genuinely_new_profile=False,
    ))
    window.resize(1920,1080)
    qt_test_scope.settle()

    def capture(stage,dialog=None):
        if not capture_root:return
        import qt_visual_test as visual
        qt_test_scope.settle(3)
        canvas=QImage(1920,1080,QImage.Format_ARGB32)
        canvas.fill(Qt.black)
        painter=QPainter(canvas)
        painter.drawPixmap(0,0,window.grab())
        if dialog is not None:
            painter.drawPixmap(QPoint((1920-dialog.width())//2,(1080-dialog.height())//2),dialog.grab())
        painter.end()
        path=output/f"{len(captures)+1:02d}_{stage}.png"
        assert canvas.save(str(path))
        captures.append({"stage":stage,"file":str(path),"issues":visual.inspect(dialog or window)})

    item=next(window.navigation.item(index) for index in range(window.navigation.count())
              if window.navigation.item(index).text()=="Tag Encyclopedia")
    window.navigation.scrollToItem(item)
    QTest.mouseClick(window.navigation.viewport(),Qt.LeftButton,
                     pos=window.navigation.visualItemRect(item).center())
    deadline=time.monotonic()+35
    while time.monotonic()<deadline and not hasattr(window,"knowledge_page"):
        qt_test_scope.settle(2)
    assert hasattr(window,"knowledge_page")
    workspace=window.knowledge_page.category_workspace
    tree=workspace.structure_tree
    while time.monotonic()<deadline and not workspace.initial_actions.isVisible():
        qt_test_scope.settle(2)
    assert workspace.initial_actions.isVisible()
    browse_clicks=QSignalSpy(workspace.browse_categories_button.clicked)
    QTest.mouseClick(workspace.browse_categories_button,Qt.LeftButton)
    qt_test_scope.settle()
    assert browse_clicks.count()==1 and workspace.selected_key is None
    def first_category():
        pending=[tree.topLevelItem(index) for index in range(tree.topLevelItemCount())]
        while pending:
            item=pending.pop(0)
            key=item.data(0,Qt.UserRole)
            if isinstance(key,tuple) and key[0]=="category":return item
            pending.extend(item.child(index) for index in range(item.childCount()))
        return None
    while time.monotonic()<deadline and first_category() is None:
        qt_test_scope.settle(2)
    category_item=first_category()
    assert category_item is not None
    category_id=category_item.data(0,Qt.UserRole)[1]
    tree.scrollToItem(category_item)
    QTest.mouseClick(tree.viewport(),Qt.LeftButton,pos=tree.visualItemRect(category_item).center())
    assert workspace.selected_key==("category",category_id)
    capture("selected_category")

    phase=["edit"]
    errors=[]
    journey_deadline=time.monotonic()+25
    driver=qt_test_scope.own_timer(QTimer())
    driver.setInterval(20)

    def drive():
        try:
            dialog=next((widget for widget in QApplication.topLevelWidgets()
                         if isinstance(widget,CategoryDetailsDialog) and widget.isVisible()),None)
            if dialog is None:return
            feedback=dialog.findChild(QLabel,"categoryEditStatus")
            assert feedback is not None
            assert time.monotonic()<journey_deadline, (
                f"phase={phase[0]}; feedback={feedback.text()!r}; "
                f"pending={workspace._automatic_save_task is not None}; "
                f"staged={workspace.session.has_changes}; "
                f"timer={workspace._details_timer.isActive()}; "
                f"checked={workspace.reusable_modifier_family.isChecked()}; "
                f"session={workspace.session.get(category_id).extras!r}; "
                f"live={workspace.categories.get(category_id).extras!r}"
            )
            if phase[0]=="edit":
                assert workspace.category_advanced_group.isHidden()
                assert "Reusable collection:" in workspace.category_effective_summary.text()
                capture("open_category",dialog)
                QTest.mouseClick(workspace.category_description,Qt.LeftButton)
                QTest.keyClicks(workspace.category_description,"Synthetic category guidance.")
                capture("description_pending",dialog)
                phase[0]="saving"
            elif phase[0]=="saving" and "Saved category details" in feedback.text():
                assert "Synthetic category guidance." in workspace.category_description.toPlainText()
                capture("saved_category",dialog)
                QTest.mouseClick(workspace.category_advanced_toggle,Qt.LeftButton)
                assert workspace.reusable_group.isVisible()
                assert workspace.base_group.isVisible()
                assert workspace.sensitivity_group.isVisible()
                phase[0]="expert_saving"
                qt_test_scope.settle(2)
                dialog.findChild(QScrollArea).ensureWidgetVisible(workspace.reusable_modifier_family)
                dialog.raise_(); dialog.activateWindow()
                qt_test_scope.settle(2)
                assert workspace.reusable_modifier_family.isEnabled(), (
                    workspace.reusable_modifier_family.toolTip(),
                    workspace.session.get(category_id).extras,
                )
                capture("expert_open_before_choice",dialog)
                workspace.reusable_modifier_family.setFocus()
                QTest.keyClick(workspace.reusable_modifier_family,Qt.Key_Space)
                assert workspace.reusable_modifier_family.isChecked()
            elif (phase[0]=="expert_saving" and "Saved category details" in feedback.text()
                  and workspace._automatic_save_task is None
                  and workspace.categories.get(category_id).extras.get("reusable_modifier_family") is True):
                assert workspace.reusable_modifier_family.isChecked()
                capture("expert_saved_collection",dialog)
                dialog.findChild(QScrollArea).ensureWidgetVisible(workspace.category_advanced_toggle)
                QTest.mouseClick(workspace.category_advanced_toggle,Qt.LeftButton)
                assert workspace.category_advanced_group.isHidden()
                assert "Reusable collection: On" in workspace.category_effective_summary.text()
                capture("saved_collapsed_summary",dialog)
                phase[0]="closed"
                QTest.mouseClick(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
            elif phase[0]=="reopen":
                assert "Synthetic category guidance." in workspace.category_description.toPlainText()
                assert workspace.category_advanced_group.isHidden()
                assert "Reusable collection: On" in workspace.category_effective_summary.text()
                capture("reopened_category",dialog)
                phase[0]="finished"
                QTest.mouseClick(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
        except BaseException as error:
            errors.append(f"{phase[0]}: {type(error).__name__}: {error}")
            driver.stop()
            dialog=next((widget for widget in QApplication.topLevelWidgets()
                         if isinstance(widget,CategoryDetailsDialog) and widget.isVisible()),None)
            if dialog is not None:dialog.done(0)

    def open_through_actions():
        button=workspace.context_actions_button
        assert button.isVisible() and button.isEnabled()
        menu=button.menu()
        menu.popup(button.mapToGlobal(button.rect().bottomLeft()))
        assert isinstance(menu,QMenu) and menu.isVisible()
        action=next(action for action in menu.actions() if action.text()=="Edit Category Details…")
        assert action.isEnabled()
        QTest.mouseClick(menu,Qt.LeftButton,pos=menu.actionGeometry(action).center())

    driver.timeout.connect(drive)
    try:
        driver.start()
        open_through_actions()
        assert not errors, "\n".join(errors)
        assert phase[0]=="closed"
        assert not workspace.has_unsaved_changes()
        saved=CategoryRegistry(workspace.categories.default_path,workspace.categories.user_path)
        assert "Synthetic category guidance." in saved.get(category_id).description
        assert saved.get(category_id).extras.get("reusable_modifier_family") is True
        phase[0]="reopen"
        open_through_actions()
        assert not errors, "\n".join(errors)
        assert phase[0]=="finished"
        if capture_root:
            assert all(not item["issues"] for item in captures)
            (output/"report.json").write_text(json.dumps({
                "route":"Main window > Tag Encyclopedia > category > Actions > Edit Category Details",
                "theme":"dark","viewport":[1920,1080],"captures":captures,
            },indent=2),encoding="utf-8")
    finally:
        driver.stop()
        window.close()
