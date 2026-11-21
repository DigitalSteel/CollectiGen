from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace


class _Tags:
    def __init__(self):
        records=(
            SimpleNamespace(id="shirt",display="shirt",aliases=(),category=""),
            SimpleNamespace(id="blue",display="blue",aliases=("azure",),category=""),
        )
        self.tags={item.id:item for item in records}


class _Categories:
    categories={}


class _Foundation:
    @staticmethod
    def modifier_group_definitions(*_args):
        return {"modifier_color":(
            SimpleNamespace(id="blue",display="blue",group_display="Color"),
        )}


def test_structured_template_failure_reports_unchanged_authorities(monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from qt_app.automation_page import AutomationPage

    messages=[]
    page=SimpleNamespace(
        _rule_task_context="Structured reusable Tag template approval",
        _shutdown_requested=True,
        _finish_rule_task=messages.append,
        _notify_background_work_finished=lambda:None,
    )
    monkeypatch.setattr(QMessageBox,"critical",lambda *_args:None)
    AutomationPage._rule_task_failed(page,"synthetic save failure")
    assert len(messages)==1
    assert "repository was left or restored unchanged" in messages[0]
    assert "no Tags or Image Knowledge changed" in messages[0]


def test_structured_builder_uses_only_stable_chips_and_fits_1080p(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.tag_template_builder_dialog import TagTemplateBuilderDialog

    app=QApplication.instance() or QApplication([])
    dialog=TagTemplateBuilderDialog(_Tags(),_Categories(),_Foundation())
    dialog.show(); app.processEvents()
    try:
        dialog.anchor_choice.setCurrentIndex(dialog.anchor_choice.findData("shirt"))
        dialog.add_anchor.click(); dialog.add_slot.click(); app.processEvents()

        draft=dialog.draft()
        draft.validate()
        assert draft.display_template=="shirt {color}"
        assert draft.anchors[0].tag_id=="shirt"
        assert draft.slots[0].family_id=="modifier_color"
        assert draft.slots[0].included_value_ids==("blue",)
        assert dialog.preview_button.isEnabled()
        assert dialog.height()<=800
        assert dialog.anchor_choice.isEditable()
        assert dialog.anchor_choice._allow_custom is False
        assert dialog.add_slot.text()=="Add Variable Detail"
        assert dialog.required.text()=="Always include this detail in every generated Tag"
        assert [dialog.tasks.tabText(index) for index in range(dialog.tasks.count())] == [
            "Build Tag Pattern", "Limits and Exclusions",
        ]
        assert dialog.status.parentWidget() is dialog
    finally:
        dialog.close(); app.processEvents()


def test_builder_named_tasks_retain_one_draft_and_fixed_validation(monkeypatch, qt_test_scope):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog,QLabel
    from qt_app.tag_template_builder_dialog import TagTemplateBuilderDialog

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app=qt_test_scope.app
    dialog=TagTemplateBuilderDialog(_Tags(),_Categories(),_Foundation())
    dialog.show(); qt_test_scope.settle()
    try:
        assert dialog.status.text().startswith("Held:")
        assert not dialog.preview_button.isEnabled()
        assert not dialog.add_forbidden.isEnabled()
        assert not dialog.clear_forbidden.isEnabled()
        dialog.anchor_choice.setCurrentIndex(dialog.anchor_choice.findData("shirt"))
        QTest.mouseClick(dialog.add_anchor,Qt.LeftButton)
        QTest.mouseClick(dialog.add_slot,Qt.LeftButton)
        qt_test_scope.settle()
        assert dialog.tasks.currentIndex()==0
        assert dialog.preview_button.isEnabled()
        assert dialog.add_forbidden.isEnabled()
        assert dialog.status.isVisible()
        assert any(
            "identifying images and preparing training captions" in label.text()
            and "does not tag images" in label.text()
            for label in dialog.findChildren(QLabel)
        )
        dialog.required.setChecked(True)
        pattern=dialog.draft().display_template

        tab_bar=dialog.tasks.tabBar()
        QTest.mouseClick(tab_bar,Qt.LeftButton,pos=tab_bar.tabRect(1).center())
        qt_test_scope.settle()
        assert dialog.limits_task.isVisible()
        assert dialog.status.isVisible() and dialog.preview_button.isVisible()
        dialog.max_per_run.setValue(37)
        QTest.mouseClick(tab_bar,Qt.LeftButton,pos=tab_bar.tabRect(0).center())
        qt_test_scope.settle()
        assert dialog.draft().display_template==pattern
        assert dialog.draft().slots[0].required
        assert dialog.draft().max_per_run==37

        capture_root=os.environ.get("COLLECTIGEN_TAG_TEMPLATE_TASK_CAPTURE_DIR")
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
            apply_theme(app,os.environ.get("COLLECTIGEN_TAG_TEMPLATE_TASK_THEME","dark"),False)
            visual.OUTPUT=claim_output_directory(Path(capture_root))
            reports=[visual.capture(app,dialog,"01_pattern",1120,790)]
            QTest.mouseClick(tab_bar,Qt.LeftButton,pos=tab_bar.tabRect(1).center())
            reports.append(visual.capture(app,dialog,"02_limits",1120,790))
            assert not any(report["issues"] for report in reports),reports
        QTest.mouseClick(dialog.preview_button,Qt.LeftButton)
        assert dialog.result()==QDialog.Accepted
        assert dialog.draft().display_template==pattern
        assert dialog.draft().max_per_run==37
    finally:
        dialog.close(); qt_test_scope.settle()


def test_rules_entry_builder_preview_cancel_and_saved_template_readback(
    monkeypatch,tmp_path,qt_test_scope,
):
    import time
    import shutil
    from PySide6.QtCore import QPoint,QTimer,Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QDialogButtonBox,QLabel,QMessageBox
    from core import CategoryRegistry,FoundationKnowledge,ReviewTaskDatabase,TagDatabase
    from core.allowed_dimension_policy import (
        AllowedDimensionPolicyService,AllowedDimensionPolicyUpdate,
        AllowedDimensionValueScope,VALUE_SCOPE_ALL,
    )
    from core.app_state import AppState
    from core.automation_repository import AutomationRuleRepository
    from core.paths import DEFAULTS_DIR as SHIPPED_DEFAULTS_DIR
    from core.settings import AppSettings
    from core.tag_template_store import TagTemplateStoreService
    from qt_app import automation_page,main_window
    from qt_app.main_window import TagManagerWindow
    from qt_app.tag_template_builder_dialog import TagTemplateBuilderDialog
    from qt_app.tag_template_expansion_dialog import TagTemplateExpansionDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    user=tmp_path/"user"; user.mkdir()
    cache=tmp_path/"cache"; cache.mkdir()
    defaults=tmp_path/"defaults"; defaults.mkdir()
    for name in ("categories.json","modifiers.json","concepts.json"):
        shutil.copyfile(SHIPPED_DEFAULTS_DIR/name,defaults/name)
    (defaults/"relationships.json").write_text(
        '{"schema_version":1,"relationships":[]}\n',encoding="utf-8",
    )
    (defaults/"automation_rules.json").write_text("{}\n",encoding="utf-8")
    import core.app_state as app_state_module
    monkeypatch.setattr(app_state_module,"USER_DATA_DIR",user)
    monkeypatch.setattr(app_state_module,"CACHE_DIR",cache)
    for module in (automation_page,main_window):
        monkeypatch.setattr(module,"USER_DATA_DIR",user)
    monkeypatch.setattr(automation_page,"DEFAULTS_DIR",defaults)
    monkeypatch.setattr(automation_page,"CATEGORIES_PATH",user/"categories.json")
    monkeypatch.setattr(automation_page,"RELATIONSHIPS_PATH",user/"relationships.json")
    monkeypatch.setattr(main_window,"SETTINGS_PATH",tmp_path/"settings.json")
    tags=TagDatabase(user/"tags.json")
    shirt=tags.add_known_tag("shirt",category="clothing_tops")
    blue=tags.add_known_tag("blue",category="modifier_color")
    tags.save()
    categories=CategoryRegistry(defaults/"categories.json",user/"categories.json")
    foundation=FoundationKnowledge(defaults/"modifiers.json",defaults/"concepts.json")
    policy=AllowedDimensionPolicyService(
        tags,categories,foundation,
        default_path=defaults/"relationships.json",
        user_path=user/"relationships.json",
    )
    current=policy.effective_for_tag(shirt.id)
    policy.apply(
        {shirt.id:AllowedDimensionPolicyUpdate(
            ("modifier_color",),
            (AllowedDimensionValueScope("modifier_color",VALUE_SCOPE_ALL),),
        )},
        expected_fingerprints={shirt.id:current.record_fingerprint},
    )
    settings=AppSettings()
    settings.restore_last_dataset=False
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    reviews=ReviewTaskDatabase(user/"reviews.json"); reviews.save()
    state=AppState(settings=settings,knowledge=tags,reviews=reviews)
    capture_root=os.environ.get("COLLECTIGEN_TAG_TEMPLATE_JOURNEY_CAPTURE_DIR")
    captures=[]
    if capture_root:
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name=="nt":
            font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
            qt_test_scope.app.setFont(QFont("Segoe UI",10))
        apply_theme(qt_test_scope.app,
                    os.environ.get("COLLECTIGEN_TAG_TEMPLATE_JOURNEY_THEME","dark"),False)
        output=claim_output_directory(Path(capture_root))
    window=qt_test_scope.show(TagManagerWindow(
        settings=settings,state=state,genuinely_new_profile=False,
    ),size=(1920,1080))

    def capture(stage,dialog=None):
        if not capture_root:return
        from PySide6.QtGui import QImage,QPainter
        qt_test_scope.settle(2)
        canvas=QImage(1920,1080,QImage.Format_ARGB32); canvas.fill(Qt.black)
        painter=QPainter(canvas); painter.drawPixmap(0,0,window.grab())
        if dialog is not None:
            painter.drawPixmap(QPoint((1920-dialog.width())//2,(1080-dialog.height())//2),dialog.grab())
        painter.end()
        path=output/f"{len(captures)+1:02d}_{stage}.png"
        assert canvas.save(str(path))
        captures.append(path)

    def click(widget,*,pos=None):
        assert widget.isVisible() and widget.isEnabled(),widget
        QTest.mouseClick(widget,Qt.LeftButton,pos=pos or widget.rect().center())

    def choose_item(view,label):
        item=next(view.item(i) for i in range(view.count()) if view.item(i).text()==label)
        view.scrollToItem(item)
        click(view.viewport(),pos=view.visualItemRect(item).center())

    def choose_tab(tabs,label):
        index=next(i for i in range(tabs.count()) if label in tabs.tabText(i))
        bar=tabs.tabBar() if hasattr(tabs,"tabBar") else tabs
        assert bar.isVisible(),(label,tabs.isVisible(),QApplication.activeModalWidget())
        click(bar,pos=bar.tabRect(index).center())

    def until(predicate,seconds=25):
        deadline=time.monotonic()+seconds
        while not predicate() and time.monotonic()<deadline:
            qt_test_scope.settle(2); QTest.qWait(10)
        assert predicate(),"Timed out waiting for the visible template workflow"

    choose_item(window.navigation,"Rules & Automation")
    page=window.automation_page
    choose_item(page.settings_navigation.section_list,"Reusable Tags")
    assert page.settings_navigation.current_section=="reusable"
    assert page.tabs.currentWidget() is page.values_tab
    choose_tab(page.value_sections,"Reviewed Templates")
    ribbon=window.command_controller.bar
    choose_tab(ribbon.tabs,"Templates")
    template_action=next(button for command,button in ribbon._buttons
                         if command.key=="automation.build_template_button")
    assert template_action.isVisible()
    capture("rules_templates_entry")
    paths=[user/name for name in (
        "automation_rules.json","tags.json","categories.json","relationships.json",
    )]
    def saved_bytes():
        return tuple(path.read_bytes() if path.exists() else None for path in paths)
    original=saved_bytes()
    errors=[]

    def drive_builder(action):
        until(lambda:template_action.isEnabled())
        def drive():
            dialog=QApplication.activeModalWidget()
            try:
                assert isinstance(dialog,TagTemplateBuilderDialog)
                action(dialog)
            except BaseException as exc:
                errors.append(f"{type(exc).__name__}: {exc}")
                if dialog is not None:dialog.reject()
        QTimer.singleShot(0,drive)
        click(template_action)
        assert not errors,errors

    def cancel_builder(dialog):
        capture("empty_builder_before_cancel",dialog)
        click(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
    drive_builder(cancel_builder)
    assert saved_bytes()==original

    def configure_builder(dialog):
        choice=dialog.anchor_choice
        choice.setFocus()
        for _ in range(choice.count()):
            if choice.currentData()==shirt.id:break
            QTest.keyClick(choice,Qt.Key_Down)
        assert choice.currentData()==shirt.id
        click(dialog.add_anchor)
        family=dialog.family_choice.findData(("modifier_color","Colors"))
        if family>=0 and family!=dialog.family_choice.currentIndex():
            click(dialog.family_choice,pos=QPoint(dialog.family_choice.width()-8,dialog.family_choice.height()//2))
            click(dialog.family_choice.view().viewport(),pos=dialog.family_choice.view().visualRect(
                dialog.family_choice.model().index(family,0),
            ).center())
        assert dialog.family_choice.currentData()[0]=="modifier_color"
        click(dialog.add_slot)
        assert dialog.draft().slots[0].included_value_ids==(blue.id,)
        dialog.required.setFocus()
        QTest.keyClick(dialog.required,Qt.Key_Space)
        assert dialog.required.isChecked(),dialog._selected_index()
        assert dialog.draft().slots[0].required,dialog._selected_index()
        capture("reviewed_pattern",dialog)
        choose_tab(dialog.tasks,"Limits and Exclusions")
        spin=dialog.max_per_run
        click(spin)
        QTest.keyClick(spin,Qt.Key_A,Qt.ControlModifier)
        QTest.keyClicks(spin,"37")
        QTest.keyClick(spin,Qt.Key_Tab)
        assert spin.value()==37
        capture("expert_limits",dialog)
        choose_tab(dialog.tasks,"Build Tag Pattern")
        assert dialog.draft().slots[0].required
        click(dialog.preview_button)

    def handle_expansion(*,approve):
        progress={"preview":False,"confirmation":False}
        def drive():
            dialog=QApplication.activeModalWidget()
            try:
                if isinstance(dialog,TagTemplateExpansionDialog) and not progress["preview"]:
                    progress["preview"]=True
                    assert dialog.report.draft.display_template=="shirt {color}"
                    assert dialog.report.draft.max_per_run==37
                    assert any(
                        "identifying images and preparing training captions" in label.text()
                        and "creates no Tags" in label.text()
                        for label in dialog.findChildren(QLabel)
                    )
                    if approve:
                        click(dialog.select_ready)
                        capture("selected_expansion",dialog)
                        click(dialog.approve_button)
                    else:
                        capture("expansion_before_cancel",dialog)
                        click(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close))
                elif isinstance(dialog,QMessageBox) and approve and not progress["confirmation"]:
                    progress["confirmation"]=True
                    assert "disabled, versioned template" in dialog.text()
                    capture("approval_confirmation",dialog)
                    click(dialog.button(QMessageBox.Yes))
            except BaseException as exc:
                errors.append(f"{type(exc).__name__}: {exc}")
                if dialog is not None:dialog.reject()
        timer=QTimer(window); timer.timeout.connect(drive); timer.start(20)
        try:
            until(lambda:bool(errors) or (
                progress["preview"] and (not approve or progress["confirmation"])
                and (approve or page._task is None)
            ))
        finally:
            timer.stop()
        assert not errors,errors
        return progress

    drive_builder(configure_builder)
    assert handle_expansion(approve=False)["preview"]
    assert saved_bytes()==original
    capture("returned_without_write")

    drive_builder(configure_builder)
    assert handle_expansion(approve=True)["confirmation"]
    saved_rules=user/"automation_rules.json"
    try:
        until(lambda: saved_rules.exists() and b'"tag_templates"' in saved_rules.read_bytes()
              or "stopped" in page.template_task_status.text().casefold())
    except AssertionError as exc:
        raise AssertionError((
            page.template_task_status.text(),type(page._task).__name__,
            type(QApplication.activeModalWidget()).__name__,
            window.statusBar().currentMessage(),
            saved_rules.read_text(encoding="utf-8")[:300] if saved_rules.exists() else "missing rules file",
        )) from exc
    assert saved_rules.exists() and b'"tag_templates"' in saved_rules.read_bytes(),(
        page.template_task_status.text(),window.statusBar().currentMessage(),
    )
    until(lambda:page._task is None)
    repository=AutomationRuleRepository(
        defaults/"automation_rules.json",user/"automation_rules.json",
    )
    records=[record for origin,record in TagTemplateStoreService(repository).records_with_origin()
             if origin=="User"]
    assert len(records)==1
    record=records[0]
    assert record.anchor_ids==(shirt.id,)
    assert record.max_per_run==37
    assert record.selected_result_ids
    assert record.generation_enabled is False
    assert record.fact_expansion_enabled is False
    assert record.structured_slots[0]["required"] is True
    assert saved_bytes()[1:]==original[1:]
    until(lambda:page.template_tree.topLevelItemCount()>0)
    saved_item=next(
        page.template_tree.topLevelItem(i)
        for i in range(page.template_tree.topLevelItemCount())
        if page.template_tree.topLevelItem(i).data(0,Qt.UserRole)==(
            "tag_template","User",record.id,
        )
    )
    page.template_tree.scrollToItem(saved_item)
    click(page.template_tree.viewport(),pos=page.template_tree.visualItemRect(saved_item).center())
    assert page.template_tree.mapTo(
        page.template_tree.parentWidget(),QPoint(0,0),
    ).y()<120
    capture("saved_template_selected")
    assert page.edit_template_button.isEnabled() and page.edit_template_button.isVisible()
    saved_snapshot=saved_rules.read_bytes()
    def inspect_reopened():
        dialog=QApplication.activeModalWidget()
        try:
            assert isinstance(dialog,TagTemplateBuilderDialog)
            assert dialog.record is not None and dialog.record.id==record.id
            assert dialog.draft().display_template=="shirt {color}"
            assert dialog.draft().max_per_run==37
            assert dialog.draft().slots[0].required
            capture("reopened_saved_pattern",dialog)
            click(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))
        except BaseException as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
            if dialog is not None:dialog.reject()
    QTimer.singleShot(0,inspect_reopened)
    click(page.edit_template_button)
    assert not errors,errors
    assert saved_rules.read_bytes()==saved_snapshot
    if capture_root:
        assert len(captures)==12


def test_policy_dialog_reviews_generation_and_associations_separately(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core.tag_template_builder import (
        TagTemplateAnchor,TagTemplateBuildItem,TagTemplateBuildReport,
        TagTemplateBuilderService,TagTemplateDraft,TagTemplateSlot,TagTemplateToken,
    )
    from core.tag_template_expansion import TAG_TEMPLATE_MISSING
    from qt_app.tag_template_policy_dialog import TagTemplatePolicyDialog

    app=QApplication.instance() or QApplication([])
    draft=TagTemplateDraft(
        (TagTemplateAnchor("shirt","shirt"),),
        (TagTemplateSlot("color","modifier_color","Color","color",("blue",)),),
        (TagTemplateToken("anchor","shirt"),TagTemplateToken("modifier_slot","color")),
    )
    item=TagTemplateBuildItem(
        "tag_template_result.blue",("color",),
        (("color","modifier_color","blue","blue"),),
        "shirt blue","shirt blue",TAG_TEMPLATE_MISSING,"No active exact identity",
    )
    report=TagTemplateBuildReport(draft,(item,),1,0,"policy")
    record=TagTemplateBuilderService.record_from_report(
        report,selected_result_ids=(item.id,),
    )
    plan=SimpleNamespace(
        template_id=record.id,template_version=record.version,
        action_counts={"create_tag":1},held_count=0,items=(object(),),
        plan_fingerprint="plan",
    )
    dialog=TagTemplatePolicyDialog(record,plan)
    dialog.show(); app.processEvents()
    try:
        dialog.generation.setChecked(True)
        assert dialog.preview.generation_enabled
        assert not dialog.preview.fact_expansion_enabled
        dialog.fact_expansion.setChecked(True)
        assert dialog.preview.fact_expansion_enabled
        assert dialog.preview.ready_for_generation
        assert dialog.height()<=800
    finally:
        dialog.close(); app.processEvents()
