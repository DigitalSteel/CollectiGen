from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core import (
    AppSettings,DatasetManager,EventBus,ExternalEvidenceImportPlan,TagDatabase,
)


def _page(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.automation_page as automation_module

    app=QApplication.instance() or QApplication([])
    user=tmp_path/"user"
    monkeypatch.setattr(automation_module,"USER_DATA_DIR",user)
    monkeypatch.setattr(automation_module,"CATEGORIES_PATH",user/"categories.json")
    monkeypatch.setattr(
        automation_module,"RELATIONSHIPS_PATH",user/"relationships.json",
    )
    knowledge=TagDatabase(user/"tags.json")
    knowledge.add_known_tag("example",category="image")
    knowledge.save()
    state=SimpleNamespace(
        knowledge=knowledge,
        dataset=DatasetManager(knowledge=knowledge),
        events=EventBus(),
        settings=AppSettings(),
        begin_long_operation=Mock(return_value=(True,"")),
        update_long_operation=Mock(),
        finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(return_value=True),
    )
    page=automation_module.AutomationPage(state)
    page.show(); app.processEvents()
    return app,page,state


def test_rules_and_automation_opens_as_focused_configuration_workspace(
    monkeypatch,tmp_path,
):
    app,page,state=_page(monkeypatch,tmp_path)
    try:
        assert page.header.title.text()=="Rules & Automation"
        assert not hasattr(page,"landing_tab")
        assert not hasattr(page,"history_tab")
        assert not hasattr(page,"image_facts_tab")
        assert not hasattr(page,"system_knowledge_tab")
        assert not hasattr(page,"preview_tab")
        assert page.tabs.currentWidget() is page.rules_tab
        assert page.diagnostic_conflict_tree.columnCount()==4
        # The reviewed feral/body-type defaults add ten scoped constraints; the
        # focused workspace must continue to expose every shipped rule.
        assert page.diagnostic_conflict_tree.topLevelItemCount()==61
        assert page.new_conflict_rule.text()=="New Conflict Rule…"
        assert page.edit_conflict_rule.text()=="Edit Conflict Rule…"
        assert page.diagnostic_conflict_tree.topLevelItem(0).data(0,256)
        assert page.tabs.tabText(page.tabs.indexOf(page.values_tab))==(
            "Reusable Values && Tags"
        )
        assert page.value_tree.accessibleName()==(
            "Legacy wildcard compatibility lists"
        )
        assert page.value_tree.headerItem().text(2)=="Authority review"
        assert page.template_tree.accessibleName()==(
            "Reviewed reusable Tag templates"
        )
        assert "Matching and persistence are unchanged" in (
            page.value_authority_status.text()
        )
        page.repository.user.save_verified=Mock()
        page.refresh()
        page.repository.user.save_verified.assert_not_called()

        destinations={
            "conflicts.guided_checks":page.rules_tab,
            "rules":page.rules_tab,
            "reusable_values":page.values_tab,
            "templates.discover":page.values_tab,
            "automation.settings":page.fact_expansion_tab,
            "automation.behavior.ai":page.fact_expansion_tab,
            "automation.library_checks":page.fact_expansion_tab,
            "automation.evidence.intake":page.fact_expansion_tab,
            "automation.export_content":page.fact_expansion_tab,
            "automation.organization":page.fact_expansion_tab,
            "automation.fact_expansion":page.fact_expansion_tab,
            "automation.external_writes":page.fact_expansion_tab,
        }
        for function_id,destination in destinations.items():
            assert page.open_function(function_id,{"origin":"test"})
            assert page.tabs.currentWidget() is destination

        policy_sections={
            "automation.behavior.ai":"ai",
            "automation.library_checks":"libraries",
            "automation.evidence.intake":"libraries",
            "automation.export_content":"exports",
            "automation.external_writes":"protection",
            "automation.organization":"organization",
            "automation.fact_expansion":"related_tags",
        }
        for function_id,key in policy_sections.items():
            assert page.open_function(function_id,{"origin":"test"})
            assert page.policy_sections.currentIndex()==(
                page.policy_section_indexes[key]
            )

        page.open_function("automation.behavior.ai")
        page.behavior_auto_confirm.setChecked(
            not page.behavior_auto_confirm.isChecked()
        )
        assert page.save_behavior.isEnabled()
        page.open_function("automation.evidence.intake")
        page.open_function("automation.behavior.ai")
        assert page.save_behavior.isEnabled()

        assert not page.open_function("import.refresh")
        assert not page.open_function("review_changes")
        assert not page.open_function("training_captions.preview")
        assert not page.open_function("dataset.training_captions.preview")
        assert not page.open_function("image_facts.update_matching")
        assert not page.open_function("dataset.image_facts.update_matching")
        assert not page.open_function("system_knowledge.maintenance")
        assert not page.open_function("system_knowledge.safe_fixes")
        assert not page.open_function("knowledge.system_knowledge.safe_fixes")
        assert not page.open_function("project.organize")
        assert not page.open_function("history.recovery")
        assert not state.begin_long_operation.called
    finally:
        page.close(); app.processEvents()


def test_scoped_conflict_handoff_clears_unrelated_rule_when_tag_has_no_match(
    monkeypatch,tmp_path,
):
    app,page,state=_page(monkeypatch,tmp_path)
    try:
        tree=page.diagnostic_conflict_tree
        assert tree.topLevelItemCount()>0
        unrelated=tree.topLevelItem(0)
        tree.setCurrentItem(unrelated); app.processEvents()
        assert page.edit_conflict_rule.isEnabled()
        tag=state.knowledge.add_known_tag("synthetic unmatched tag",category="image")
        state.knowledge.save()

        page.open_function("conflicts.guided_checks",{"tag_id":tag.id,"origin":"tag_details"})
        app.processEvents()

        assert tree.currentItem() is None
        assert not tree.selectedItems()
        assert not page.edit_conflict_rule.isEnabled()
        assert page.new_conflict_rule.isEnabled()
        assert page.conflict_search.text()==tag.display
        assert page.conflict_lifecycle.currentData()=="all"
        assert all(tree.topLevelItem(index).isHidden() for index in range(tree.topLevelItemCount()))
        assert "No conflict rule includes synthetic unmatched tag" in page.conflict_loading_status.text()
        assert page.conflict_loading_status.isVisible()
        assert page._conflict_focus_tag_id==tag.id
        assert tree.hasFocus()
        assert tree is page.focusWidget() or page.focusWidget() is not None
    finally:
        page.close(); app.processEvents()


def test_rule_commands_stay_beside_their_own_inventory(monkeypatch,tmp_path):
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QPushButton

    app,page,_state=_page(monkeypatch,tmp_path)
    try:
        page.rule_goal_buttons["all"].click()
        page.resize(1920,1040)
        app.processEvents()

        def top(widget):
            return widget.mapTo(page.rules_tab,QPoint(0,0)).y()

        assert top(page.add_rule_button)<top(page.rule_search)
        assert top(page.suggest_button)<top(page.rule_search)
        assert top(page.rule_tree)<top(page.rule_selection_status)
        assert top(page.rule_selection_status)<top(page.edit_rule_button)
        assert top(page.edit_rule_button)<top(page.diagnostic_conflict_tree)
        assert top(page.delete_rule_button)<top(page.diagnostic_conflict_tree)
        assert page.edit_rule_button.mapTo(page.rules_tab,QPoint(0,0)).x()>(page.rules_tab.width()//2)
        assert top(page.diagnostic_conflict_tree)<top(page.new_conflict_rule)
        assert top(page.diagnostic_conflict_tree)<top(page.edit_conflict_rule)
        assert page.new_conflict_rule.mapTo(page.rules_tab,QPoint(0,0)).x()<(page.rules_tab.width()//2)
        assert page.edit_conflict_rule.mapTo(page.rules_tab,QPoint(0,0)).x()>(page.rules_tab.width()//2)

        page.rule_suggestions_ready([SimpleNamespace(
            broad_tag="shirt",specific_tag="blue shirt",image_count=12,
            examples=("synthetic.png",),
        )])
        app.processEvents()
        assert page.suggestion_panel.isVisible()
        assert page.suggestion_tree.columnWidth(0)>=260
        assert page.suggestion_tree.columnWidth(3)>page.suggestion_tree.columnWidth(0)
        assert not page.rule_tree.isVisible()
        assert not page.rule_selection_status.isVisible()
        assert not page.edit_rule_button.isVisible()
        assert not page.delete_rule_button.isVisible()
        assert page.diagnostic_conflict_tree.isVisible()
        assert top(page.suggestion_panel)<top(page.diagnostic_conflict_tree)
        review_suggestion=next(button for button in page.suggestion_panel.findChildren(QPushButton) if button.text()=="Review Suggestion")
        assert review_suggestion.mapTo(page.rules_tab,QPoint(0,0)).x()>(page.rules_tab.width()//2)
        page.hide_rule_suggestions(); app.processEvents()
        assert page.rule_tree.isVisible()
        assert page.rule_selection_status.isVisible()
        assert page.edit_rule_button.isVisible()
        assert page.delete_rule_button.isVisible()
    finally:
        page.close(); app.processEvents()


def test_rules_goal_entry_scopes_visible_inventory_and_preserves_expert_access(monkeypatch,tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialog
    import qt_app.automation_page as automation_module

    app,page,state=_page(monkeypatch,tmp_path)
    try:
        assert page._rule_goal is None
        assert not page.rule_inventory.isVisible()
        assert not page.conflict_inventory.isVisible()
        assert not state.begin_long_operation.called
        page.repository.add_rule("ignore_rules",("example",),"")
        page.refresh(); app.processEvents()
        page.rule_goal_buttons["screen"].click(); app.processEvents()
        assert page.rule_inventory.isVisible() and not page.conflict_inventory.isVisible()
        assert "confirmed image facts are not deleted" in page.rule_goal_explanation.text()
        visible=[page.rule_tree.topLevelItem(index) for index in range(page.rule_tree.topLevelItemCount())
                 if not page.rule_tree.topLevelItem(index).isHidden()]
        assert visible and all(item.data(0,Qt.UserRole)[2]=="ignore_rules" for item in visible)
        assert page.add_rule_button.text()=="Add Screening Rule…"
        seeded=[]
        class CancelledEditor:
            def __init__(self,*_args,**kwargs):seeded.append(kwargs["rule_type"])
            def exec(self):return QDialog.Rejected
        monkeypatch.setattr(automation_module,"RuleEditorDialog",CancelledEditor)
        page.add_rule_button.click()
        assert seeded==["Always ignore SDXL Tag"]
        page.rule_tree.setCurrentItem(visible[0]); app.processEvents()
        assert page.selected_rule() is not None
        page.rule_goal_buttons["captions"].click(); app.processEvents()
        assert page.selected_rules()==[] and not page.edit_rule_button.isEnabled()
        assert page.add_rule_button.text()=="Add Caption Rule…"
        page.add_rule_button.click()
        assert seeded[-1]=="Merge SDXL Tags"
        page.rule_goal_buttons["conflicts"].click(); app.processEvents()
        assert page.conflict_inventory.isVisible() and not page.rule_inventory.isVisible()
        assert page.selected_rules()==[]
        assert page.open_function("rules") and page._rule_goal=="all"
        assert page.rule_inventory.isVisible() and page.conflict_inventory.isVisible()
        assert page.open_function("conflicts.guided_checks") and page._rule_goal=="conflicts"
        assert not state.begin_long_operation.called
    finally:
        page.close(); app.processEvents()


def test_caption_suggestions_stay_in_caption_goal_after_switch_and_late_result(monkeypatch,tmp_path):
    app,page,_state=_page(monkeypatch,tmp_path)
    candidate=SimpleNamespace(
        broad_tag="shirt",specific_tag="blue shirt",image_count=12,
        examples=("synthetic.png",),
    )
    try:
        page.rule_goal_buttons["captions"].click(); app.processEvents()
        page.rule_suggestions_ready([candidate]); app.processEvents()
        assert page.suggestion_panel.isVisible()
        page.rule_goal_buttons["screen"].click(); app.processEvents()
        assert not page.suggestion_panel.isVisible()
        assert page.rule_tree.isVisible()
        assert page.add_rule_button.text()=="Add Screening Rule…"
        assert "open Build Training Captions" in page.header.status.text()
        page.edit_rule=Mock()
        page.use_rule_suggestion()
        page.edit_rule.assert_not_called()
        page.rule_goal_buttons["captions"].click(); app.processEvents()
        assert page.suggestion_panel.isVisible()
        assert page.suggestion_tree.currentItem().data(0,256)==("shirt","blue shirt")
        page.hide_rule_suggestions(); app.processEvents()
        assert page.rule_tree.isVisible()
        page.rule_goal_buttons["screen"].click()
        page.rule_goal_buttons["captions"].click(); app.processEvents()
        assert not page.suggestion_panel.isVisible()

        page._task=SimpleNamespace(is_cancelled=lambda:False)
        page.rule_goal_buttons["screen"].click(); app.processEvents()
        page.rule_suggestions_ready([candidate]); app.processEvents()
        assert not page.suggestion_panel.isVisible()
        assert page.rule_tree.isVisible()
        assert "open Build Training Captions" in page.header.status.text()
        page.use_rule_suggestion()
        page.edit_rule.assert_not_called()
        page.rule_goal_buttons["all"].click(); app.processEvents()
        assert page.suggestion_panel.isVisible()
    finally:
        page.close(); app.processEvents()


def test_screening_rule_save_failure_keeps_visible_editor_for_retry(monkeypatch,tmp_path):
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from qt_app.components import window_status_footer
    from qt_app.automation_page import RuleEditorDialog

    app,page,_state=_page(monkeypatch,tmp_path)
    errors=[]; phase=["first_save"]; writes=[]
    try:
        page.repository.add_rule("ignore_rules",("example",),"")
        page.refresh(); app.processEvents()
        page.rule_goal_buttons["screen"].click(); app.processEvents()
        item=next(page.rule_tree.topLevelItem(index) for index in range(page.rule_tree.topLevelItemCount())
                  if page.rule_tree.topLevelItem(index).data(0,Qt.UserRole)[1]=="User"
                  and not page.rule_tree.topLevelItem(index).isHidden())
        page.rule_tree.setCurrentItem(item); app.processEvents()
        before=page.repository.user.path.read_bytes()
        original=page.repository.user.save_verified
        def fail_then_save(*args,**kwargs):
            writes.append(True)
            if len(writes)==1:raise OSError("synthetic storage interruption")
            return original(*args,**kwargs)
        monkeypatch.setattr(page.repository.user,"save_verified",fail_then_save)

        def drive():
            try:
                dialog=next(child for child in page.findChildren(RuleEditorDialog) if child.isVisible())
                assert dialog.rule_type.currentText()=="Always ignore SDXL Tag"
                assert not dialog.rule_type.isEnabled()
                assert dialog.values()[1]==["example"]
                if phase[0]=="first_save":
                    phase[0]="retry"
                    QTest.mouseClick(dialog.save_button,Qt.LeftButton)
                    assert dialog.isVisible() and dialog.values()[1]==["example"]
                    assert page.repository.user.path.read_bytes()==before
                    assert "Screening rule was not saved" in window_status_footer(dialog).notice.toolTip()
                elif phase[0]=="retry":
                    phase[0]="done"
                    QTest.mouseClick(dialog.save_button,Qt.LeftButton)
                    driver.stop()
            except Exception as exc:
                errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
                driver.stop()
                for child in page.findChildren(RuleEditorDialog):child.reject()

        driver=QTimer(page); driver.setInterval(10); driver.timeout.connect(drive)
        watchdog=QTimer(page); watchdog.setSingleShot(True)
        watchdog.timeout.connect(lambda:(errors.append(f"visible editor did not finish at {phase[0]}; writes={len(writes)}"),driver.stop(),
                                         [child.reject() for child in page.findChildren(RuleEditorDialog)]))
        watchdog.start(5000)
        driver.start(); QTest.mouseClick(page.edit_rule_button,Qt.LeftButton)
        watchdog.stop()
        assert not errors,"\n".join(errors)
        assert phase[0]=="done" and writes==[True,True]
        assert [record["tag"] for record in page.repository.user.data["ignore_rules"]]==["example"]
        assert page.repository.user.path.exists()
    finally:
        page.close(); app.processEvents()


def test_pending_rule_conversion_holds_visible_screening_edit_and_original(monkeypatch,tmp_path):
    import json
    import os
    from pathlib import Path
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialogButtonBox
    from qt_app.automation_page import RuleEditorDialog
    from qt_app.components import window_status_footer
    from core.automation_rule_conversion import RulePairAdmission

    capture_dir=os.environ.get("COLLECTIGEN_RULE_PENDING_CAPTURE_DIR")
    capture=None
    if capture_dir:
        from PySide6.QtGui import QFont,QFontDatabase
        from PySide6.QtWidgets import QApplication
        import qt_visual_test as visual
        from tools.test_evidence import claim_output_directory
        monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
        app=QApplication.instance() or QApplication([])
        font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        for name in ("segoeui.ttf","segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
        app.setFont(QFont("Segoe UI",10))
        output=claim_output_directory(Path(capture_dir))
        visual.OUTPUT=output
    app,page,_state=_page(monkeypatch,tmp_path)
    if capture_dir:
        visual.apply_theme(app,"dark",False)
        app.processEvents()
    errors=[]; phase=["save"]
    try:
        page.repository.add_rule("ignore_rules",("example",),"")
        page.refresh(); page.rule_goal_buttons["screen"].click(); app.processEvents()
        item=next(page.rule_tree.topLevelItem(index)
                  for index in range(page.rule_tree.topLevelItemCount())
                  if page.rule_tree.topLevelItem(index).data(0,Qt.UserRole)[1]=="User"
                  and not page.rule_tree.topLevelItem(index).isHidden())
        page.rule_tree.setCurrentItem(item); app.processEvents()
        before=page.repository.user.path.read_bytes()
        admission=RulePairAdmission(tmp_path/"user")
        admission.pending_root.mkdir()
        (admission.pending_root/"synthetic-pending.json").write_text("{}",encoding="utf-8")

        def drive():
            nonlocal capture
            try:
                editor=next(child for child in page.findChildren(RuleEditorDialog)
                            if child.isVisible())
                if phase[0]=="save":
                    phase[0]="held"
                    QTest.mouseClick(editor.save_button,Qt.LeftButton)
                    assert editor.isVisible() and editor.values()[1]==["example"]
                    assert page.repository.user.path.read_bytes()==before
                    assert "recovery is pending" in window_status_footer(editor).notice.toolTip()
                    if capture_dir:
                        capture=visual.capture(app,editor,"pending_conversion_retains_draft",820,620)
                        assert not capture["issues"],capture["issues"]
                    QTest.mouseClick(editor.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel),Qt.LeftButton)
                    driver.stop()
            except Exception as exc:
                errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
                driver.stop()
                for child in page.findChildren(RuleEditorDialog):child.reject()

        driver=QTimer(page); driver.setInterval(10); driver.timeout.connect(drive)
        watchdog=QTimer(page); watchdog.setSingleShot(True)
        watchdog.timeout.connect(lambda:(errors.append("visible editor did not reach held state"),
                                         driver.stop(),[child.reject() for child in page.findChildren(RuleEditorDialog)]))
        watchdog.start(5000)
        driver.start(); QTest.mouseClick(page.edit_rule_button,Qt.LeftButton)
        watchdog.stop()
        assert not errors,"\n".join(errors)
        assert phase[0]=="held"
        assert page.repository.user.path.read_bytes()==before
        if capture_dir:
            from tools.test_evidence import build_test_evidence
            from version import VERSION
            (output/"report.json").write_text(json.dumps({
                "state":"Rules edit blocked by synthetic pending conversion",
                "capture":capture,
                "provenance":build_test_evidence(Path(__file__).resolve().parents[1],
                                                 VERSION,Path(__file__)),
            },indent=2),encoding="utf-8")
    finally:
        page.close(); app.processEvents()


def test_screening_add_uses_visible_tag_picker_and_saves_exact_rule(monkeypatch,tmp_path):
    import time
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QPushButton
    from qt_app.automation_page import RuleEditorDialog
    from qt_app.rule_tag_editor import RuleTagPickerDialog

    app,page,_state=_page(monkeypatch,tmp_path)
    errors=[]; phase=["open_editor"]; deadline=time.monotonic()+8
    try:
        page.rule_goal_buttons["screen"].click(); app.processEvents()
        assert page.add_rule_button.isVisible()

        def click(button):
            assert button.isVisible() and button.isEnabled(),phase[0]
            QTest.mouseClick(button,Qt.LeftButton)

        def drive():
            try:
                assert time.monotonic()<deadline,phase[0]
                editor=next((child for child in page.findChildren(RuleEditorDialog) if child.isVisible()),None)
                picker=next((child for child in page.findChildren(RuleTagPickerDialog) if child.isVisible()),None)
                if phase[0]=="open_editor" and editor is not None:
                    assert editor.windowTitle()=="Screen Incoming Tag"
                    phase[0]="pick_tag"
                    QTimer.singleShot(0,lambda:click(editor.source_tags_editor.add_button))
                elif phase[0]=="pick_tag" and picker is not None:
                    phase[0]="search"; picker.palette.search.setText("example")
                elif phase[0]=="search" and picker is not None and picker.palette.query_outcome_action.isVisible():
                    assert "Add to This Rule List"==picker.palette.query_outcome_action.text()
                    phase[0]="use"; click(picker.palette.query_outcome_action)
                elif phase[0]=="use" and picker is not None:
                    assert picker.values()==("example",)
                    phase[0]="save"
                    click(next(button for button in picker.findChildren(QPushButton) if button.text()=="Use This List"))
                elif phase[0]=="save" and picker is None and editor is not None:
                    assert editor.values()[1]==["example"]
                    phase[0]="done"; driver.stop(); click(editor.save_button)
            except Exception as exc:
                errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
                driver.stop()
                for child in page.findChildren(RuleTagPickerDialog):child.reject()
                for child in page.findChildren(RuleEditorDialog):child.reject()

        driver=QTimer(page); driver.setInterval(20); driver.timeout.connect(drive)
        driver.start(); click(page.add_rule_button)
        driver.stop()
        assert not errors,"\n".join(errors)
        assert phase[0]=="done"
        page.repository.load()
        assert [record["tag"] for record in page.repository.user.data["ignore_rules"]]==["example"]
        assert not page.rule_inventory.isHidden() and "Screening" in page.rule_heading.text()
    finally:
        page.close(); app.processEvents()


def test_screening_retry_preserves_unrelated_newer_rule(monkeypatch,tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialog
    from core import AutomationRuleRepository
    import qt_app.automation_page as automation_module

    app,page,_state=_page(monkeypatch,tmp_path)
    try:
        page.repository.add_rule("ignore_rules",("example",),"")
        page.refresh(); page.rule_goal_buttons["screen"].click(); app.processEvents()
        selected=next(page.rule_tree.topLevelItem(index) for index in range(page.rule_tree.topLevelItemCount())
                      if page.rule_tree.topLevelItem(index).data(0,Qt.UserRole)[1]=="User"
                      and not page.rule_tree.topLevelItem(index).isHidden())
        page.rule_tree.setCurrentItem(selected); app.processEvents()
        class ScriptedEditor:
            def __init__(self,*_args,save_callback=None,**_kwargs):self.save_callback=save_callback
            def exec(self):
                newer=AutomationRuleRepository(page.repository.defaults.path,page.repository.user.path)
                newer.add_rule("ignore_rules",("newer unrelated",),"")
                assert self.save_callback("Always ignore SDXL Tag",["example"],"")
                return QDialog.Accepted
        monkeypatch.setattr(automation_module,"RuleEditorDialog",ScriptedEditor)
        page.edit_rule(); app.processEvents()
        assert {record["tag"] for record in page.repository.user.data["ignore_rules"]}=={"example","newer unrelated"}
    finally:
        page.close(); app.processEvents()


def test_screening_retry_refuses_retargeted_rule(monkeypatch,tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialog
    from core import AutomationRuleRepository
    import qt_app.automation_page as automation_module

    app,page,_state=_page(monkeypatch,tmp_path)
    notices=[]
    try:
        page.repository.add_rule("ignore_rules",("example",),"")
        page.refresh(); page.rule_goal_buttons["screen"].click(); app.processEvents()
        selected=next(page.rule_tree.topLevelItem(index) for index in range(page.rule_tree.topLevelItemCount())
                      if page.rule_tree.topLevelItem(index).data(0,Qt.UserRole)[1]=="User"
                      and not page.rule_tree.topLevelItem(index).isHidden())
        page.rule_tree.setCurrentItem(selected); app.processEvents()
        monkeypatch.setattr(automation_module.QMessageBox,"critical",lambda *args:notices.append(args))
        external=[]
        class ScriptedEditor:
            def __init__(self,*_args,save_callback=None,**_kwargs):self.save_callback=save_callback
            def exec(self):
                newer=AutomationRuleRepository(page.repository.defaults.path,page.repository.user.path)
                newer.delete_rule("User","ignore_rules",0)
                newer.add_rule("ignore_rules",("replacement at old index",),"")
                external.append(page.repository.user.path.read_bytes())
                assert not self.save_callback("Always ignore SDXL Tag",["example"],"")
                return QDialog.Rejected
        monkeypatch.setattr(automation_module,"RuleEditorDialog",ScriptedEditor)
        page.edit_rule(); app.processEvents()
        assert page.repository.user.path.read_bytes()==external[0]
        assert [record["tag"] for record in page.repository.user.data["ignore_rules"]]==["replacement at old index"]
        assert notices and "changed or is no longer available" in str(notices[0][2])
    finally:
        page.close(); app.processEvents()


def test_screening_visible_edit_cancel_stale_refusal_and_reopen(monkeypatch,tmp_path):
    import time
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialogButtonBox,QPushButton
    from core import AutomationRuleRepository
    from qt_app.automation_page import RuleEditorDialog
    from qt_app.components import window_status_footer
    from qt_app.rule_tag_editor import RuleTagPickerDialog

    app,page,state=_page(monkeypatch,tmp_path)
    for name in ("alternative","external","unrelated"):
        state.knowledge.add_known_tag(name,category="image")
    state.knowledge.save()
    page.repository.add_rule("ignore_rules",("example",),"")
    page.repository.add_rule("ignore_rules",("unrelated",),"")
    page.refresh(); page.rule_goal_buttons["screen"].click(); app.processEvents()
    knowledge_before=state.knowledge.path.read_bytes()

    def select_saved(name):
        item=next(
            page.rule_tree.topLevelItem(index)
            for index in range(page.rule_tree.topLevelItemCount())
            if page.rule_tree.topLevelItem(index).data(0,Qt.UserRole)[1]=="User"
            and page.rule_tree.topLevelItem(index).text(1)==name
            and not page.rule_tree.topLevelItem(index).isHidden()
        )
        page.rule_tree.setCurrentItem(item); app.processEvents()
        assert page.edit_rule_button.isEnabled()

    def click(button):
        assert button.isVisible() and button.isEnabled()
        QTest.mouseClick(button,Qt.LeftButton)

    def cancel_editor(editor):
        button=next(
            box.button(QDialogButtonBox.Cancel)
            for box in editor.findChildren(QDialogButtonBox)
            if box.button(QDialogButtonBox.Cancel) is not None
            and box.button(QDialogButtonBox.Cancel).isVisible()
        )
        click(button)

    def edit_to_alternative(outcome):
        phase=["editor"]; errors=[]; deadline=time.monotonic()+8
        def drive():
            try:
                assert time.monotonic()<deadline,phase[0]
                editor=next((child for child in page.findChildren(RuleEditorDialog) if child.isVisible()),None)
                picker=next((child for child in page.findChildren(RuleTagPickerDialog) if child.isVisible()),None)
                if phase[0]=="editor" and editor is not None:
                    assert editor.windowTitle()=="Screen Incoming Tag"
                    phase[0]="picker"; QTimer.singleShot(0,lambda:click(editor.source_tags_editor.add_button))
                elif phase[0]=="picker" and picker is not None:
                    assert len(picker.selected._chips)==1
                    click(picker.selected._chips[0].remove_button)
                    picker.palette.search.setText("alternative")
                    phase[0]="search"
                elif phase[0]=="search" and picker is not None and picker.palette.query_outcome_action.isVisible():
                    click(picker.palette.query_outcome_action); phase[0]="use"
                elif phase[0]=="use" and picker is not None:
                    assert picker.values()==("alternative",)
                    click(next(button for button in picker.findChildren(QPushButton) if button.text()=="Use This List"))
                    phase[0]="review"
                elif phase[0]=="review" and picker is None and editor is not None:
                    assert editor.values()[1]==["alternative"]
                    if outcome=="cancel":
                        phase[0]="done"; driver.stop()
                        cancel_editor(editor)
                    elif outcome=="stale":
                        newer=AutomationRuleRepository(page.repository.defaults.path,page.repository.user.path)
                        current=next(index for index,record in enumerate(newer.user.data["ignore_rules"])
                                     if record["tag"]=="example")
                        newer.delete_rule("User","ignore_rules",current)
                        newer.add_rule("ignore_rules",("external",),"")
                        saved_after_external.append(page.repository.user.path.read_bytes())
                        phase[0]="saving"
                        click(editor.save_button)
                        phase[0]="failed"
                    else:
                        phase[0]="done"; driver.stop(); click(editor.save_button)
                elif phase[0]=="failed" and editor is not None:
                    assert editor.isVisible() and editor.values()[1]==["alternative"]
                    assert page.repository.user.path.read_bytes()==saved_after_external[-1]
                    assert "changed or is no longer available" in window_status_footer(editor).notice.toolTip()
                    phase[0]="done"; driver.stop()
                    cancel_editor(editor)
            except Exception as exc:
                errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
                driver.stop()
                for child in page.findChildren(RuleTagPickerDialog):child.reject()
                for child in page.findChildren(RuleEditorDialog):child.reject()

        driver=QTimer(page); driver.setInterval(20); driver.timeout.connect(drive)
        driver.start(); click(page.edit_rule_button); driver.stop()
        assert not errors,"\n".join(errors)
        assert phase[0]=="done",phase[0]

    saved_after_external=[]
    try:
        select_saved("example")
        before=page.repository.user.path.read_bytes()
        edit_to_alternative("cancel")
        assert page.repository.user.path.read_bytes()==before
        select_saved("example")
        edit_to_alternative("stale")
        assert page.repository.user.path.read_bytes()==saved_after_external[-1]
        select_saved("external")
        edit_to_alternative("save")
        page.repository.load()
        assert {record["tag"] for record in page.repository.user.data["ignore_rules"]}=={
            "alternative","unrelated",
        }
        assert state.knowledge.path.read_bytes()==knowledge_before
        assert page.rule_inventory.isVisible()
    finally:
        page.close(); app.processEvents()


def test_modern_rule_failed_save_keeps_visible_correction_for_retry(monkeypatch,tmp_path):
    import time
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from core import MergeRule,TagDatabase
    from qt_app.automation_page import RuleEditorDialog
    from qt_app.components import window_status_footer

    app,page,state=_page(monkeypatch,tmp_path)
    for name in ("broad","specific","result","new result"):
        state.knowledge.add_known_tag(name,category="image")
    state.knowledge.merge_rules["stable"]=MergeRule(
        "stable",["broad","specific"],"result",require_review=False,
    )
    state.knowledge.save(); page.refresh(); page.rule_goal_buttons["all"].click(); app.processEvents()
    row=next(
        page.rule_tree.topLevelItem(index)
        for index in range(page.rule_tree.topLevelItemCount())
        if page.rule_tree.topLevelItem(index).data(0,Qt.UserRole)[0]=="modern"
    )
    page.rule_tree.setCurrentItem(row); app.processEvents()
    before=state.knowledge.path.read_bytes()
    save_verified=state.knowledge.save_verified; attempts=[]
    def fail_once(**kwargs):
        attempts.append(True)
        if len(attempts)==1:raise OSError("synthetic modern-rule write failure")
        return save_verified(**kwargs)
    monkeypatch.setattr(state.knowledge,"save_verified",fail_once)
    phase=["editor"]; errors=[]; deadline=time.monotonic()+8
    try:
        def drive():
            try:
                assert time.monotonic()<deadline,phase[0]
                editor=next((child for child in page.findChildren(RuleEditorDialog) if child.isVisible()),None)
                if editor is None:return
                if phase[0]=="editor":
                    line=editor.target.lineEdit(); line.setFocus()
                    QTest.keyClick(line,Qt.Key_A,Qt.ControlModifier)
                    QTest.keyClicks(line,"new result")
                    assert editor.values()[2]=="new result"
                    phase[0]="first_save"
                elif phase[0]=="first_save":
                    phase[0]="failed"
                    QTest.mouseClick(editor.save_button,Qt.LeftButton)
                elif phase[0]=="failed":
                    assert editor.isVisible() and editor.values()[2]=="new result"
                    assert state.knowledge.path.read_bytes()==before
                    assert "synthetic modern-rule write failure" in window_status_footer(editor).notice.toolTip()
                    phase[0]="retry"
                elif phase[0]=="retry":
                    phase[0]="done"; driver.stop()
                    QTest.mouseClick(editor.save_button,Qt.LeftButton)
            except Exception as exc:
                errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
                driver.stop()
                for child in page.findChildren(RuleEditorDialog):child.reject()
        driver=QTimer(page); driver.setInterval(20); driver.timeout.connect(drive)
        driver.start(); QTest.mouseClick(page.edit_rule_button,Qt.LeftButton); driver.stop()
        assert not errors,"\n".join(errors)
        assert phase[0]=="done" and attempts==[True,True]
        saved=TagDatabase(state.knowledge.path).merge_rules["stable"]
        assert saved.target_tag=="new result" and not saved.require_review
    finally:
        page.close(); app.processEvents()


def test_existing_modern_rule_explains_type_conversion_before_save(monkeypatch,tmp_path):
    import json
    import os
    import time
    from pathlib import Path
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialogButtonBox,QPushButton
    from core import MergeRule
    from qt_app.automation_page import RuleEditorDialog

    app,page,state=_page(monkeypatch,tmp_path)
    capture_root=os.environ.get("COLLECTIGEN_RULE_STORAGE_CAPTURE_DIR")
    captures=[]
    if capture_root:
        from PySide6.QtGui import QFont,QFontDatabase
        import qt_visual_test as visual
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        theme=os.environ.get("COLLECTIGEN_RULE_STORAGE_THEME","dark")
        assert theme in {"dark","light"}
        if os.name=="nt":
            font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
            app.setFont(QFont("Segoe UI",10))
        apply_theme(app,theme,False)
        output=claim_output_directory(Path(capture_root))
        visual.OUTPUT=output
    def capture(editor,name):
        if not capture_root:return
        report=visual.capture(app,editor,name,820,620)
        assert not report["issues"],report["issues"]
        captures.append(report)
    state.knowledge.merge_rules["stable"]=MergeRule(
        "stable",["broad","specific"],"result",
    )
    state.knowledge.save()
    page.repository.set_variable("color",["broad","specific"])
    page.refresh(); page.rule_goal_buttons["all"].click(); app.processEvents()
    row=next(
        page.rule_tree.topLevelItem(index)
        for index in range(page.rule_tree.topLevelItemCount())
        if page.rule_tree.topLevelItem(index).data(0,Qt.UserRole)[0]=="modern"
    )
    page.rule_tree.setCurrentItem(row); app.processEvents()
    before=state.knowledge.path.read_bytes()
    phase=["open"]; errors=[]; deadline=time.monotonic()+8
    try:
        def drive():
            try:
                assert time.monotonic()<deadline,phase[0]
                editor=next((child for child in page.findChildren(RuleEditorDialog) if child.isVisible()),None)
                if editor is None:return
                if phase[0]=="open":
                    assert not editor.type_change_notice.isVisible()
                    assert editor.save_button.isEnabled()
                    capture(editor,"ordinary_merge_edit")
                    assert "Reusable Values & Tags tab" in editor.help_text.text()
                    editor.rule_type.setFocus()
                    QTest.keyClick(editor.rule_type,Qt.Key_End)
                    phase[0]="changed"
                elif phase[0]=="changed":
                    assert editor.type_change_notice.isVisible()
                    assert "Safe conversion is not available yet" in editor.type_change_notice.text()
                    assert not editor.save_button.isEnabled()
                    QTest.keyClick(editor.rule_type,Qt.Key_Home)
                    phase[0]="restored"
                elif phase[0]=="restored":
                    assert not editor.type_change_notice.isVisible()
                    assert editor.save_button.isEnabled()
                    QTest.mouseClick(editor.template_edit_toggle,Qt.LeftButton)
                    assert editor.sources.isVisible() and editor.wildcard_panel.isVisible()
                    item=editor.sources.topLevelItem(0)
                    QTest.mouseClick(editor.sources.viewport(),Qt.LeftButton,
                        pos=editor.sources.visualItemRect(item).center())
                    add_match=next(button for button in editor.findChildren(QPushButton)
                                   if button.text()=="Add to Match")
                    QTest.mouseClick(add_match,Qt.LeftButton)
                    phase[0]="source_template"
                elif phase[0]=="source_template":
                    assert "{" in editor.values()[1][0]
                    assert editor.type_change_notice.isVisible()
                    assert "System Knowledge rule into Automation rules" in editor.type_change_notice.text()
                    assert not editor.save_button.isEnabled()
                    capture(editor,"source_template_storage_notice")
                    editor.sources.topLevelItem(0).setText(0,"broad")
                    assert not editor.type_change_notice.isVisible()
                    assert editor.save_button.isEnabled()
                    line=editor.target.lineEdit(); line.setFocus()
                    QTest.keyClick(line,Qt.Key_A,Qt.ControlModifier)
                    QTest.keyClicks(line,"{color} result")
                    phase[0]="result_template"
                elif phase[0]=="result_template":
                    assert editor.values()[2]=="{color} result"
                    assert editor.type_change_notice.isVisible()
                    assert not editor.save_button.isEnabled()
                    capture(editor,"result_template_storage_notice")
                    line=editor.target.lineEdit(); line.setFocus()
                    QTest.keyClick(line,Qt.Key_A,Qt.ControlModifier)
                    QTest.keyClicks(line,"result")
                    assert not editor.type_change_notice.isVisible()
                    assert editor.save_button.isEnabled()
                    phase[0]="done"; driver.stop()
                    cancel=next(
                        box.button(QDialogButtonBox.Cancel)
                        for box in editor.findChildren(QDialogButtonBox)
                        if box.button(QDialogButtonBox.Cancel) is not None
                    )
                    QTest.mouseClick(cancel,Qt.LeftButton)
            except Exception as exc:
                errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
                driver.stop()
                for child in page.findChildren(RuleEditorDialog):child.reject()
        driver=QTimer(page); driver.setInterval(20); driver.timeout.connect(drive)
        driver.start(); QTest.mouseClick(page.edit_rule_button,Qt.LeftButton); driver.stop()
        assert not errors,"\n".join(errors)
        assert phase[0]=="done"
        assert state.knowledge.path.read_bytes()==before
        if capture_root:
            from tools.test_evidence import build_test_evidence
            from version import VERSION
            (output/"report.json").write_text(json.dumps({
                **build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__)),
                "scope":"visible Rules editor storage-change guidance",
                "captures":captures,
            },indent=2),encoding="utf-8")
    finally:
        page.close(); app.processEvents()


def test_repository_rule_explains_current_storage_and_same_store_type_change(monkeypatch,tmp_path):
    import time
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialogButtonBox
    from qt_app.automation_page import RuleEditorDialog

    app,page,state=_page(monkeypatch,tmp_path)
    for name in ("broad","specific","result"):
        state.knowledge.add_known_tag(name,category="image")
    state.knowledge.save()
    page.repository.set_variable("color",["broad","specific"])
    page.repository.add_rule("merge_rules",("broad","specific"),"result")
    page.refresh(); page.rule_goal_buttons["all"].click(); app.processEvents()
    row=next(page.rule_tree.topLevelItem(index)
        for index in range(page.rule_tree.topLevelItemCount())
        if page.rule_tree.topLevelItem(index).data(0,Qt.UserRole)[:3]
        ==("repository","User","merge_rules"))
    page.rule_tree.setCurrentItem(row); app.processEvents()
    before_rules=page.repository.user.path.read_bytes()
    before_knowledge=state.knowledge.path.read_bytes()
    phase=["open"]; errors=[]; deadline=time.monotonic()+8
    try:
        def drive():
            try:
                assert time.monotonic()<deadline,phase[0]
                editor=next((child for child in page.findChildren(RuleEditorDialog) if child.isVisible()),None)
                if editor is None:return
                if phase[0]=="open":
                    assert editor.type_change_notice.isVisible()
                    assert "Automation rule into System Knowledge" in editor.type_change_notice.text()
                    assert not editor.save_button.isEnabled()
                    assert not editor.missing_tag_panel.isVisible()
                    QTest.mouseClick(editor.template_edit_toggle,Qt.LeftButton)
                    editor.sources.topLevelItem(0).setText(0,"{color}")
                    phase[0]="template"
                elif phase[0]=="template":
                    assert not editor.type_change_notice.isVisible()
                    assert editor.save_button.isEnabled()
                    editor.sources.topLevelItem(0).setText(0,"broad")
                    assert editor.type_change_notice.isVisible()
                    assert not editor.save_button.isEnabled()
                    assert not editor.missing_tag_panel.isVisible()
                    editor.rule_type.setFocus()
                    QTest.keyClick(editor.rule_type,Qt.Key_End)
                    phase[0]="ignore"
                elif phase[0]=="ignore":
                    assert editor.rule_type.currentText()=="Always ignore SDXL Tag"
                    assert not editor.type_change_notice.isVisible()
                    assert editor.save_button.isEnabled()
                    phase[0]="done"; driver.stop()
                    QTest.mouseClick(editor.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel),Qt.LeftButton)
            except Exception as exc:
                errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
                driver.stop()
                for child in page.findChildren(RuleEditorDialog):child.reject()
        driver=QTimer(page); driver.setInterval(20); driver.timeout.connect(drive)
        driver.start(); QTest.mouseClick(page.edit_rule_button,Qt.LeftButton); driver.stop()
        assert not errors,"\n".join(errors)
        assert phase[0]=="done"
        assert page.repository.user.path.read_bytes()==before_rules
        assert state.knowledge.path.read_bytes()==before_knowledge
    finally:
        page.close(); app.processEvents()


def test_rule_editor_does_not_save_twice_after_accept(monkeypatch,tmp_path):
    from qt_app.automation_page import RuleEditorDialog

    app,page,_state=_page(monkeypatch,tmp_path)
    saves=[]
    try:
        dialog=RuleEditorDialog(page,rule_type="Always ignore SDXL Tag",sources=("example",),
                                known_tags=("example",),save_callback=lambda *values:saves.append(values) or True)
        dialog.show(); app.processEvents()
        dialog.accept(); dialog.accept()
        assert saves==[("Always ignore SDXL Tag",["example"],"")]
    finally:
        page.close(); app.processEvents()


def test_legacy_value_compatibility_preview_is_explicit_and_read_only(
    monkeypatch,tmp_path,
):
    from dataclasses import replace
    from PySide6.QtCore import Qt
    import qt_app.automation_page as automation_module
    from qt_app.reusable_value_migration_dialog import (
        ReusableValueMigrationPreviewDialog,ReusableValueSemanticReviewDialog,
    )
    from core import (
        ReusableValueFamilyAudit,ReusableValueMigrationPreview,
        ReusableValueParityCase,ReusableValueResolution,
    )

    app,page,state=_page(monkeypatch,tmp_path)
    captured=[]
    class PreviewDialog:
        def __init__(self,preview,parent=None):captured.append((preview,parent))
        def exec(self):return 0
    monkeypatch.setattr(
        automation_module,"ReusableValueMigrationPreviewDialog",PreviewDialog,
    )
    page.repository.user.save_verified=Mock()
    state.settings.save=Mock()
    try:
        page.open_function("reusable_values")
        assert not page.preview_value_migration_button.isEnabled()
        item=next(
            page.value_tree.topLevelItem(index)
            for index in range(page.value_tree.topLevelItemCount())
            if page.value_tree.topLevelItem(index).data(0,Qt.UserRole)[2]=="color"
        )
        page.value_tree.setCurrentItem(item); app.processEvents()
        assert page.preview_value_migration_button.isEnabled()

        page.preview_value_migration_button.click(); app.processEvents()

        assert len(captured)==1 and captured[0][1] is page
        preview=captured[0][0]
        assert preview.family.name=="color"
        assert preview.parity_cases
        assert all(case.unchanged for case in preview.parity_cases)
        assert len(preview.plan_fingerprint)==64
        dialog=ReusableValueMigrationPreviewDialog(preview,page)
        assert dialog.value_tree.accessibleName()==(
            "Legacy wildcard compatibility review"
        )
        assert dialog.parity_tree.accessibleName()==(
            "Legacy rule before and after parity"
        )
        assert dialog.value_tree.topLevelItemCount()==len(preview.family.values)
        assert dialog.parity_tree.topLevelItemCount()==len(preview.parity_cases)
        assert dialog.apply_button is None
        dialog.reject()
        ready_family=replace(
            preview.family,classification="typed_tag_review",
            consumers=("Wildcard Rules 1",),
        )
        ready=replace(
            preview,family=ready_family,
            proposed_bindings=(("blue","blue","blue","canonical"),),
            held_reasons=(),bounded_cases=0,
        )
        assert ready.ready_for_later_review
        ready_dialog=ReusableValueMigrationPreviewDialog(ready,page)
        assert ready_dialog.apply_button is not None
        assert ready_dialog.apply_button.accessibleName()==(
            "Apply reviewed stable Tag bindings"
        )
        ready_dialog.reject()
        stable_family=ReusableValueFamilyAudit(
            "animal","Default","","stable_tag_review",
            (
                ReusableValueResolution(
                    "cat","stable_tag",("cat",),("cat",),("species",),
                    "canonical",
                ),
                ReusableValueResolution(
                    "dog","stable_tag",("dog",),("dog",),("species",),
                    "canonical",
                ),
            ),
            ("Wildcard Rules 1",),
        )
        stable_preview=ReusableValueMigrationPreview(
            stable_family,(),(
                ReusableValueParityCase(
                    "Wildcard Rules 1","cat",("cat ears",),
                    ("cat ears",),("cat ears",),
                ),
            ),("stable meanings require review",),"f"*64,
        )
        semantic=ReusableValueSemanticReviewDialog(stable_preview,page)
        assert not semantic.confirm_button.isEnabled()
        for index in range(semantic.value_tree.topLevelItemCount()):
            semantic.value_tree.topLevelItem(index).setCheckState(0,Qt.Checked)
        app.processEvents()
        assert semantic.reviewed_values()==("cat","dog")
        assert semantic.confirm_button.isEnabled()
        assert semantic.parity_tree.accessibleName()==(
            "Stable Tag meaning consumer examples"
        )
        semantic.reject()
        page.repository.user.save_verified.assert_not_called()
        state.settings.save.assert_not_called()
    finally:
        page.close(); app.processEvents()


def test_legacy_authority_dialog_requires_complete_review_and_gates_retirement(
    monkeypatch,tmp_path,
):
    from dataclasses import replace
    from PySide6.QtCore import Qt
    from qt_app.reusable_value_migration_dialog import (
        ReusableValueAuthorityDecisionDialog,
    )
    from core import ReusableValueFamilyAudit,ReusableValueResolution

    app,page,_state=_page(monkeypatch,tmp_path)
    family=ReusableValueFamilyAudit(
        "height","Default","","unused_review",
        (
            ReusableValueResolution("short","missing"),
            ReusableValueResolution("tall","missing"),
        ),(),
    )
    try:
        dialog=ReusableValueAuthorityDecisionDialog(family,page)
        assert dialog.value_tree.accessibleName()==(
            "Legacy authority value review"
        )
        assert dialog.decision_box.findData("retire_unused")>=0
        assert not dialog.apply_button.isEnabled()
        for index in range(dialog.value_tree.topLevelItemCount()):
            dialog.value_tree.topLevelItem(index).setCheckState(0,Qt.Checked)
        dialog.rationale_edit.setPlainText(
            "No current rule uses this obsolete lexical vocabulary."
        )
        dialog.review_assertion.setChecked(True); app.processEvents()
        assert dialog.reviewed_values()==("short","tall")
        assert dialog.apply_button.isEnabled()
        dialog.decision_box.setCurrentIndex(
            dialog.decision_box.findData("retire_unused")
        )
        assert dialog.decision()=="retire_unused"
        dialog.reject()

        active=ReusableValueAuthorityDecisionDialog(
            replace(family,consumers=("Wildcard Rules 1",)),page,
        )
        assert active.decision_box.findData("retire_unused")==-1
        assert active.decision()=="retain_distinct"
        active.reject()
    finally:
        page.close(); app.processEvents()


def test_reviewed_legacy_authority_requires_confirmation_then_applies(
    monkeypatch,tmp_path,
):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialog,QMessageBox
    import qt_app.automation_page as automation_module

    app,page,_state=_page(monkeypatch,tmp_path)
    captured=[]
    class AuthorityDialog:
        def __init__(self,family,parent=None):captured.append((family,parent))
        def exec(self):return QDialog.Accepted
        def decision(self):return "retain_distinct"
        def rationale(self):
            return "This vocabulary remains a distinct lexical wildcard type."
        def reviewed_values(self):
            return tuple(value.value for value in captured[0][0].values)
    monkeypatch.setattr(
        automation_module,"ReusableValueAuthorityDecisionDialog",
        AuthorityDialog,
    )
    monkeypatch.setattr(
        automation_module.QMessageBox,"question",
        lambda *_args,**_kwargs:QMessageBox.Yes,
    )
    page.value_binding_migration.authority_decision=Mock(return_value=None)
    page.value_binding_migration.apply_authority_decision=Mock(
        return_value="op_authority",
    )
    try:
        page.open_function("reusable_values")
        item=next(
            page.value_tree.topLevelItem(index)
            for index in range(page.value_tree.topLevelItemCount())
            if page.value_tree.topLevelItem(index).data(0,Qt.UserRole)[2]
                =="height"
        )
        page.value_tree.setCurrentItem(item); app.processEvents()
        assert page.review_value_authority_button.isEnabled()
        page.review_value_authority_button.click(); app.processEvents()

        assert captured and captured[0][1] is page
        applied=page.value_binding_migration.apply_authority_decision.call_args.args[0]
        assert applied.ready
        assert applied.decision=="retain_distinct"
        assert "Saved the reviewed {height} authority decision" in (
            page.header.status.text()
        )
    finally:
        page.close(); app.processEvents()


def test_ready_legacy_value_preview_requires_confirmation_then_applies(
    monkeypatch,tmp_path,
):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialog,QMessageBox
    import qt_app.automation_page as automation_module

    app,page,state=_page(monkeypatch,tmp_path)
    captured=[]
    class PreviewDialog:
        def __init__(self,preview,parent=None):captured.append(preview)
        def exec(self):return QDialog.Accepted
    monkeypatch.setattr(
        automation_module,"ReusableValueMigrationPreviewDialog",PreviewDialog,
    )
    monkeypatch.setattr(
        automation_module.QMessageBox,"question",
        lambda *_args,**_kwargs:QMessageBox.Yes,
    )
    page.value_binding_migration.binding_record=Mock(return_value=None)
    page.value_binding_migration.apply=Mock(return_value="op_ready")
    try:
        page.open_function("reusable_values")
        item=next(
            page.value_tree.topLevelItem(index)
            for index in range(page.value_tree.topLevelItemCount())
            if page.value_tree.topLevelItem(index).data(0,Qt.UserRole)[2]=="color"
        )
        page.value_tree.setCurrentItem(item); app.processEvents()
        page.preview_value_migration_button.click(); app.processEvents()

        assert captured and captured[0].family.name=="color"
        page.value_binding_migration.apply.assert_called_once_with(captured[0])
        assert "Legacy strings and Image Knowledge were unchanged" in (
            page.header.status.text()
        )
    finally:
        page.close(); app.processEvents()


def test_unscoped_stable_family_requires_all_value_meanings_before_preview(
    monkeypatch,tmp_path,
):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialog
    import qt_app.automation_page as automation_module

    app,page,state=_page(monkeypatch,tmp_path)
    for value in ("cat","dog","fox","wolf","rabbit","mouse","horse"):
        state.knowledge.add_known_tag(value,category="animal")
    state.knowledge.save(); page.refresh()
    semantic=[]; final=[]
    class SemanticDialog:
        def __init__(self,preview,parent=None):semantic.append(preview)
        def exec(self):return QDialog.Accepted
        def reviewed_values(self):
            return tuple(item.value for item in semantic[0].family.values)
    class PreviewDialog:
        def __init__(self,preview,parent=None):final.append(preview)
        def exec(self):return QDialog.Rejected
    monkeypatch.setattr(
        automation_module,"ReusableValueSemanticReviewDialog",SemanticDialog,
    )
    monkeypatch.setattr(
        automation_module,"ReusableValueMigrationPreviewDialog",PreviewDialog,
    )
    try:
        item=next(
            page.value_tree.topLevelItem(index)
            for index in range(page.value_tree.topLevelItemCount())
            if page.value_tree.topLevelItem(index).data(0,Qt.UserRole)[2]=="animal"
        )
        page.value_tree.setCurrentItem(item); app.processEvents()
        page.preview_value_migration_button.click(); app.processEvents()

        assert semantic and not semantic[0].ready_for_later_review
        assert final and final[0].ready_for_later_review
        assert len(final[0].proposed_bindings)==7
        assert all(case.unchanged for case in final[0].parity_cases)
    finally:
        page.close(); app.processEvents()


def test_reusable_family_discovery_starts_only_from_its_explicit_cancellable_action(
    monkeypatch,tmp_path,
):
    app,page,state=_page(monkeypatch,tmp_path)
    started=[]
    page.pool=SimpleNamespace(start=lambda task:started.append(task))
    try:
        page.open_function("templates.discover",{"origin":"test"})
        assert not state.begin_long_operation.called

        page.discover_templates_button.click(); app.processEvents()

        assert state.begin_long_operation.call_count==1
        assert len(started)==1
        assert page._task is started[0]
        assert page.template_cancel_button.isVisible()
        assert not page.discover_templates_button.isEnabled()
        assert "Preparing an exact reusable Tag family report" in page.template_task_status.text()

        page.cancel_rule_task(); app.processEvents()

        assert started[0].is_cancelled()
        state.request_long_operation_cancel.assert_called_once_with("automation")
        assert "System Knowledge Tag" in page.template_task_status.text()
        page._rule_task_cancelled()
        assert page.discover_templates_button.isEnabled()
        assert "No System Knowledge or Image Knowledge changed" in page.template_task_status.text()
    finally:
        page.close(); app.processEvents()


def test_ready_family_handoff_starts_one_revalidated_expansion_preview_job(
    monkeypatch,tmp_path,
):
    import qt_app.automation_page as automation_module

    app,page,state=_page(monkeypatch,tmp_path)
    started=[]; page.pool=SimpleNamespace(start=lambda task:started.append(task))
    candidate=SimpleNamespace(id="tag_template_candidate.ready")
    report=SimpleNamespace(candidates=(candidate,))

    class Dialog:
        selected_candidate=candidate
        def __init__(self,*_args):pass
        def exec(self):return automation_module.QDialog.Accepted

    monkeypatch.setattr(automation_module,"TagTemplateDiscoveryDialog",Dialog)
    page._task=SimpleNamespace(is_cancelled=lambda:False)
    page._rule_task_context="Reusable Tag family discovery"
    try:
        page._template_discovery_ready(report)

        assert len(started)==1
        assert page._task is started[0]
        assert page._rule_task_context=="Reusable Tag family expansion preview"
        assert "Revalidating the selected family" in page.template_task_status.text()
        assert state.finish_long_operation.call_count==1
        assert state.begin_long_operation.call_count==1

        page.cancel_rule_task(); page._rule_task_cancelled(); app.processEvents()
        assert "No System Knowledge or Image Knowledge changed" in page.template_task_status.text()
    finally:
        page.close(); app.processEvents()


def test_reviewed_expansion_handoff_requires_confirmation_then_starts_approval_job(
    monkeypatch,tmp_path,
):
    import qt_app.automation_page as automation_module

    app,page,state=_page(monkeypatch,tmp_path)
    started=[]; page.pool=SimpleNamespace(start=lambda task:started.append(task))
    candidate=SimpleNamespace(
        id="tag_template_candidate.0123456789abcdefabcd",
        template="{color} fur",
    )
    report=SimpleNamespace(
        candidate=candidate,items=(object(),),ready_count=1,bounded_values=0,
        included_value_ids=("blue","red"),excluded_value_ids=("white",),
        held_value_ids=("white",),approval_fingerprint="expansion-1",
    )
    existing=SimpleNamespace(
        id="tag_template.0123456789abcdefabcd",max_per_run=37,
        supported=True,
        selected_result_ids=("tag_template_expansion.red",),
    )
    monkeypatch.setattr(
        automation_module,"TagTemplateStoreService",
        lambda _repository:SimpleNamespace(
            records_with_origin=lambda:(("User",existing),),
        ),
    )
    dialog_kwargs={}

    class Dialog:
        approve_requested=True
        selected_result_ids=("tag_template_expansion.red",)
        def __init__(self,*_args,**kwargs):dialog_kwargs.update(kwargs)
        def exec(self):return automation_module.QDialog.Accepted

    monkeypatch.setattr(automation_module,"TagTemplateExpansionDialog",Dialog)
    confirmation=Mock(return_value=automation_module.QMessageBox.Yes)
    monkeypatch.setattr(automation_module.QMessageBox,"question",confirmation)
    page._task=SimpleNamespace(is_cancelled=lambda:False)
    page._rule_task_context="Reusable Tag family expansion preview"
    try:
        page._template_expansion_ready(report)

        assert confirmation.call_count==1
        assert dialog_kwargs=={
            "max_selected":37,
            "initial_selected_ids":("tag_template_expansion.red",),
        }
        assert "selected for later creation planning: 1" in confirmation.call_args.args[2]
        assert len(started)==1 and page._task is started[0]
        assert page._rule_task_context=="Reusable Tag template approval"
        assert "Revalidating and saving" in page.template_task_status.text()
        assert state.finish_long_operation.call_count==1
        assert state.begin_long_operation.call_count==1

        page.cancel_rule_task(); app.processEvents()
        assert "atomic save already in progress" in page.template_task_status.text()
        page._rule_task_cancelled(); app.processEvents()
        assert "No System Knowledge or Image Knowledge changed" in page.template_task_status.text()
    finally:
        page.close(); app.processEvents()


def test_structured_expansion_handoff_uses_draft_identity_and_saved_selection(
    monkeypatch,tmp_path,
):
    import qt_app.automation_page as automation_module

    app,page,_state=_page(monkeypatch,tmp_path)
    report=SimpleNamespace(
        draft=SimpleNamespace(
            template_id="tag_template.structured",max_per_run=73,
            display_template="{color} shirt",
        ),items=(object(),),
    )
    existing=SimpleNamespace(
        id="tag_template.structured",max_per_run=41,supported=True,
        selected_result_ids=("tag_template_result.blue",),
    )
    monkeypatch.setattr(
        automation_module,"TagTemplateStoreService",
        lambda _repository:SimpleNamespace(
            records_with_origin=lambda:(("User",existing),),
        ),
    )
    kwargs={}

    class Dialog:
        approve_requested=False
        def __init__(self,*_args,**dialog_kwargs):kwargs.update(dialog_kwargs)
        def exec(self):return automation_module.QDialog.Rejected

    monkeypatch.setattr(automation_module,"TagTemplateExpansionDialog",Dialog)
    page._task=SimpleNamespace(is_cancelled=lambda:False)
    page._rule_task_context="Structured reusable Tag expansion preview"
    try:
        page._template_expansion_ready(report)
        assert kwargs=={
            "max_selected":73,
            "initial_selected_ids":("tag_template_result.blue",),
        }
    finally:
        page.close(); app.processEvents()


def test_reusable_values_lists_reviewed_template_without_enabling_automation(
    monkeypatch,tmp_path,
):
    from core import ReviewedTagTemplate,tag_template_selection_fingerprint

    app,page,_state=_page(monkeypatch,tmp_path)
    record=ReviewedTagTemplate(
        id="tag_template.0123456789abcdefabcd",version=2,
        template="{color} fur",anchor_ids=("fur",),anchor_labels=("fur",),
        modifier_family_id="modifier_color",modifier_family="Color",
        placeholder="color",token_position="prefix",
        included_value_ids=("blue","red"),excluded_value_ids=("white",),
        held_value_ids=("white",),policy_fingerprint="policy-1",
        selected_result_ids=(
            "tag_template_expansion.blue","tag_template_expansion.red",
        ),selection_reviewed=True,selection_fingerprint=(
            tag_template_selection_fingerprint(
                "expansion-1",(
                    "tag_template_expansion.blue","tag_template_expansion.red",
                ),
            )
        ),
        candidate_fingerprint="candidate-1",expansion_fingerprint="expansion-1",
        reviewed_at="2026-08-26T12:00:00+00:00",
    )
    page.repository.user.data["tag_templates"]=[record.to_dict()]
    page.repository.user.save_verified(); page.refresh()
    page.resize(1280,800); page.tabs.setCurrentWidget(page.values_tab)
    app.processEvents()
    try:
        assert page.template_tree.topLevelItemCount()==1
        item=page.template_tree.topLevelItem(0)
        assert tuple(item.text(index) for index in range(5))==(
            "{color} fur","fur","Color","2","v2",
        )
        assert "2 ready results selected" in item.toolTip(0)
        assert "automatic generation and fact expansion are off" in item.toolTip(0)
        page.template_tree.setCurrentItem(item); app.processEvents()
        assert page.review_template_button.isEnabled()
        assert page.preview_template_organization_button.isEnabled()
        assert page.review_template_button.text()=="Review Saved Template…"
        assert page.preview_template_organization_button.text()==(
            "Preview Organization Plan…"
        )
        assert page.template_tree.maximumHeight()==180
        assert page.template_tree.horizontalScrollBar().maximum()==0
        assert page.height()<=800
    finally:
        page.close(); app.processEvents()


def test_saved_template_actions_start_only_their_cancellable_read_only_jobs(
    monkeypatch,tmp_path,
):
    import qt_app.automation_page as automation_module

    app,page,state=_page(monkeypatch,tmp_path)
    record=SimpleNamespace(
        id="tag_template.saved",supported=True,format_version=1,
        semantic_fingerprint="saved-fingerprint",
    )
    item=automation_module.QTreeWidgetItem(("{color} fur",))
    item.setData(
        0,automation_module.Qt.UserRole,("tag_template","User",record.id),
    )
    page.template_tree.addTopLevelItem(item)
    page._template_records_by_key[("User",record.id)]=record
    page.template_tree.setCurrentItem(item)
    started=[]; page.pool=SimpleNamespace(start=lambda task:started.append(task))
    app.processEvents()
    try:
        page.review_template_button.click(); app.processEvents()
        assert len(started)==1 and page._task is started[-1]
        assert page._rule_task_context=="Reusable Tag family expansion preview"
        assert "Revalidating the saved" in page.template_task_status.text()
        assert state.begin_long_operation.call_count==1

        page.cancel_rule_task(); page._rule_task_cancelled(); app.processEvents()
        page.preview_template_organization_button.click(); app.processEvents()
        assert len(started)==2 and page._task is started[-1]
        assert page._rule_task_context=="Reusable Tag organization preview"
        assert "read-only Category" in page.template_task_status.text()
        assert state.begin_long_operation.call_count==2

        page.cancel_rule_task(); page._rule_task_cancelled(); app.processEvents()
        assert "No System Knowledge or Image Knowledge changed" in page.template_task_status.text()
    finally:
        page.close(); app.processEvents()


def test_ready_organization_plan_requires_dialog_confirmation_then_starts_apply_job(
    monkeypatch,tmp_path,
):
    import qt_app.automation_page as automation_module

    app,page,state=_page(monkeypatch,tmp_path)
    started=[]; page.pool=SimpleNamespace(start=lambda task:started.append(task))
    record=SimpleNamespace(id="tag_template.saved",supported=True)
    item=automation_module.QTreeWidgetItem(("{color} fur",))
    item.setData(
        0,automation_module.Qt.UserRole,("tag_template","User",record.id),
    )
    page.template_tree.addTopLevelItem(item)
    page._template_records_by_key[("User",record.id)]=record
    page.template_tree.setCurrentItem(item)
    report=SimpleNamespace(
        template_id=record.id,items=(object(),),held_count=0,
    )

    class Dialog:
        create_requested=True
        def __init__(self,*_args):pass
        def exec(self):return automation_module.QDialog.Accepted

    monkeypatch.setattr(automation_module,"TagTemplateOrganizationDialog",Dialog)
    page._task=SimpleNamespace(is_cancelled=lambda:False)
    page._rule_task_context="Reusable Tag organization preview"
    try:
        page._template_organization_ready(report)

        assert len(started)==1 and page._task is started[0]
        assert page._rule_task_context=="Reusable Tag organization apply"
        assert "recoverable System Knowledge transaction" in page.template_task_status.text()
        assert state.finish_long_operation.call_count==1
        assert state.begin_long_operation.call_count==1

        page.cancel_rule_task(); app.processEvents()
        assert "atomic save already in progress" in page.template_task_status.text()
        page._rule_task_cancelled(); app.processEvents()
        assert "No System Knowledge or Image Knowledge changed" in page.template_task_status.text()
    finally:
        page.close(); app.processEvents()


def test_template_organization_restore_is_queued_off_the_ui_thread(
    monkeypatch,tmp_path,
):
    import qt_app.automation_page as automation_module

    app,page,state=_page(monkeypatch,tmp_path)
    started=[]; page.pool=SimpleNamespace(start=lambda task:started.append(task))
    service=SimpleNamespace(
        undoable_operation=lambda:SimpleNamespace(id="op_test"),
        undo_last=Mock(return_value="op_test"),
    )
    page.template_organization_operations=service
    monkeypatch.setattr(
        automation_module.QMessageBox,"question",
        lambda *_args:automation_module.QMessageBox.Yes,
    )
    try:
        page.undo_tag_template_organization(); app.processEvents()

        assert len(started)==1 and page._task is started[0]
        assert page._rule_task_context=="Reusable Tag organization restore"
        assert "Verifying and restoring" in page.template_task_status.text()
        assert service.undo_last.call_count==0
        assert started[0].callable(None,None)=="op_test"
        assert service.undo_last.call_count==1
        assert state.begin_long_operation.call_count==1
    finally:
        page._finish_rule_task(); page.close(); app.processEvents()


def test_saved_template_revalidation_accepts_only_ready_materialization_drift(
    monkeypatch,tmp_path,
):
    import qt_app.automation_page as automation_module
    from dataclasses import replace
    from core.tag_template_discovery import TagTemplateCandidate,TagTemplateMatch
    from core.tag_template_expansion import (
        TAG_TEMPLATE_EXACT_EXISTING,TAG_TEMPLATE_MISSING,
        TagTemplateExpansionItem,TagTemplateExpansionReport,
    )
    from core.tag_template_store import TagTemplateStoreService

    old_match=TagTemplateMatch(
        tag_id="red_fur",tag="red fur",matched_name="red fur",
        name_basis="Exact canonical name",value_id="red",value="red",
        category_id="fur",category="Fur",base_resolution="Reviewed Base Tag",
        modifier_resolution="Reviewed Color value",
    )
    candidate=TagTemplateCandidate(
        id="tag_template_candidate.materialized",template="{color} fur",
        anchor_ids=("fur",),anchor="fur",anchor_forms=("fur",),
        anchor_basis="Exact canonical anchor",modifier_family_id="modifier_color",
        modifier_family="Color",placeholder="color",token_position="prefix",
        policy_source="Reviewed Allowed Details",policy_fingerprint="policy-1",
        matches=(old_match,),
    )
    old_expansion=TagTemplateExpansionReport(candidate,(
        TagTemplateExpansionItem(
            "tag_template_expansion.blue","blue","blue","blue fur","blue fur",
            TAG_TEMPLATE_MISSING,"No active exact identity",
        ),
    ),1,0)
    record=TagTemplateStoreService.from_report(
        old_expansion,selected_result_ids=("tag_template_expansion.blue",),
        reviewed_at="2026-08-26T12:00:00+00:00",
    )
    new_match=replace(
        old_match,tag_id="blue_fur",tag="blue fur",matched_name="blue fur",
        value_id="blue",value="blue",
    )
    current_candidate=replace(candidate,matches=(old_match,new_match))
    current_expansion=TagTemplateExpansionReport(current_candidate,(
        replace(
            old_expansion.items[0],outcome=TAG_TEMPLATE_EXACT_EXISTING,
            identity_basis="One exact canonical owner",
            existing_tag_ids=("blue_fur",),existing_tags=("blue fur",),
        ),
    ),1,0)
    repository=SimpleNamespace(
        combined=lambda:{"ignore_rules":[]},
    )
    monkeypatch.setattr(automation_module,"AutomationRuleRepository",lambda *_,**_kwargs:repository)
    monkeypatch.setattr(
        automation_module,"TagTemplateStoreService",
        lambda _repository:SimpleNamespace(records_with_origin=lambda:(('User',record),)),
    )
    tags=SimpleNamespace()
    categories=SimpleNamespace()
    foundation=SimpleNamespace()
    policy=SimpleNamespace(workspace=object())
    monkeypatch.setattr(automation_module,"TagDatabase",lambda *_,**_kwargs:tags)
    monkeypatch.setattr(automation_module,"CategoryRegistry",lambda *_:categories)
    monkeypatch.setattr(automation_module,"FoundationKnowledge",lambda *_:foundation)
    monkeypatch.setattr(automation_module,"AllowedDimensionPolicyService",lambda *_args,**_kwargs:policy)
    monkeypatch.setattr(automation_module,"ModifierCompositionService",lambda *_args,**_kwargs:object())
    monkeypatch.setattr(
        automation_module,"TagTemplateDiscoveryService",
        lambda *_args,**_kwargs:SimpleNamespace(
            discover=lambda _progress,_cancelled:SimpleNamespace(
                candidates=(current_candidate,),
            ),
        ),
    )
    monkeypatch.setattr(
        automation_module,"TagTemplateExpansionService",
        lambda *_args,**_kwargs:SimpleNamespace(
            preview=lambda _candidate,_progress,_cancelled:current_expansion,
        ),
    )

    refreshed,expansion,returned_tags,returned_categories=(
        automation_module.AutomationPage._revalidated_saved_template_expansion(
            record,tmp_path/"tags.json",lambda *_:None,lambda:False,
        )
    )

    assert expansion is current_expansion
    assert returned_tags is tags and returned_categories is categories
    assert refreshed.version==record.version
    assert refreshed.candidate_fingerprint==current_candidate.review_fingerprint
    assert refreshed.expansion_fingerprint==current_expansion.approval_fingerprint
    assert refreshed.semantic_fingerprint!=record.semantic_fingerprint


def test_malformed_template_storage_exposes_a_safe_review_report(
    monkeypatch,tmp_path,
):
    import qt_app.automation_page as automation_module

    app,page,_state=_page(monkeypatch,tmp_path)
    page.repository.user.data["tag_templates"]=[{
        "id":"tag_template.needs_repair","format_version":1,
    }]
    page.repository.user.save_verified()
    warnings=[]
    monkeypatch.setattr(
        automation_module.QMessageBox,"warning",
        lambda *args:warnings.append(args),
    )
    page.refresh(); app.processEvents()
    try:
        assert not page.template_storage_review.isHidden()
        assert "tag_template.needs_repair" in page.template_tree.topLevelItem(0).toolTip(0)
        assert page.legacy_recovery_button.text()==(
            "Restore Historical Automation Batch…"
        )

        page.template_storage_review.click(); app.processEvents()
        assert len(warnings)==1
        assert "tag_template.needs_repair" in warnings[0][2]
        assert str(page.repository.user.path) in warnings[0][2]
        assert "will not write reviewed templates" in warnings[0][2]
    finally:
        page.close(); app.processEvents()


def test_conflict_authoring_opens_canonical_workspace_without_starting_a_job(
    monkeypatch,tmp_path,
):
    import qt_app.automation_page as automation_module

    app,page,state=_page(monkeypatch,tmp_path)
    opened=[]

    class Dialog:
        changed=False
        current=None
        def __init__(self,*_args,**kwargs):opened.append(kwargs)
        def exec(self):return 0

    monkeypatch.setattr(automation_module,"ConflictRuleWorkspaceDialog",Dialog)
    try:
        first=page.diagnostic_conflict_tree.topLevelItem(0)
        page.diagnostic_conflict_tree.setCurrentItem(first)
        relationship_id=str(first.data(0,automation_module.Qt.UserRole))

        page.open_conflict_rule_workspace()

        assert opened==[{
            "focus_relationship_id":relationship_id,
            "focus_tag_id":"",
            "start_new":False,
        }]
        assert not state.begin_long_operation.called
    finally:
        page.close(); app.processEvents()


def test_shell_names_the_configuration_workspace_by_its_actual_owner():
    from qt_app.main_window import TagManagerWindow

    assert TagManagerWindow.PAGE_NAMES[5]=="Rules & Automation"


def test_enabling_evidence_policy_reuses_existing_library_refresh():
    from qt_app.main_window import TagManagerWindow

    setup=SimpleNamespace(sync_evidence_intake=Mock())
    fake=SimpleNamespace(
        setup_page=setup,apply_source_automation_now=Mock(),
    )
    TagManagerWindow.external_evidence_policy_changed(fake,True)
    setup.sync_evidence_intake.assert_called_once_with()
    fake.apply_source_automation_now.assert_called_once_with()

    fake.apply_source_automation_now.reset_mock()
    TagManagerWindow.external_evidence_policy_changed(fake,False)
    fake.apply_source_automation_now.assert_not_called()


def test_guided_setup_syncs_canonical_policy_views_and_new_intake(
    monkeypatch,
):
    import qt_app.main_window as main_module

    settings=SimpleNamespace(auto_import_source_evidence=False)
    dialog=SimpleNamespace(open_components_requested=False)
    def execute():
        settings.auto_import_source_evidence=True
    dialog.exec=Mock(side_effect=execute)
    monkeypatch.setattr(
        main_module,"OnboardingDialog",
        lambda *_args,**_kwargs:dialog,
    )
    fake=SimpleNamespace(
        _onboarding_dialog=None,settings=settings,
        setup_page=SimpleNamespace(refresh_from_settings=Mock()),
        automation_page=SimpleNamespace(sync_reusable_settings=Mock()),
        refresh_preparation_defaults=Mock(),
        apply_source_automation_now=Mock(),
        _update_recommended=Mock(),
    )

    main_module.TagManagerWindow.open_guided_setup(fake,startup=False)

    fake.setup_page.refresh_from_settings.assert_called_once_with()
    fake.automation_page.sync_reusable_settings.assert_called_once_with()
    fake.refresh_preparation_defaults.assert_called_once_with()
    fake._update_recommended.assert_called_once_with()
    fake.apply_source_automation_now.assert_called_once_with()
    assert fake._onboarding_dialog is None


def test_dataset_external_evidence_import_starts_only_an_exact_reviewed_plan():
    import qt_app.main_window as main_module

    plan=ExternalEvidenceImportPlan(
        "selected Dataset images",("txt",),"changed",(),"fingerprint",
    )
    fake=SimpleNamespace(
        _scan_thread=None,
        refresh_library=Mock(),
    )

    main_module.TagManagerWindow.force_refresh_external_metadata(fake,plan)

    fake.refresh_library.assert_called_once_with(external_evidence_plan=plan)


def test_dataset_external_evidence_checkpoint_finishes_once():
    import qt_app.main_window as main_module

    service=Mock(); session=object()
    fake=SimpleNamespace(
        _library_refresh_evidence_checkpoint_service=service,
        _library_refresh_evidence_checkpoint_session=session,
    )

    main_module.TagManagerWindow._finish_external_evidence_checkpoint(
        fake,"cancelled",result={"processed":3},message="Synthetic stop",
    )
    main_module.TagManagerWindow._finish_external_evidence_checkpoint(
        fake,"complete",
    )

    service.finish.assert_called_once_with(
        session,"cancelled",result={"processed":3},message="Synthetic stop",
    )
    assert fake._library_refresh_evidence_checkpoint_service is None
    assert fake._library_refresh_evidence_checkpoint_session is None


def test_enabling_automatic_evidence_intake_requests_changed_sources_only():
    import qt_app.main_window as main_module

    status=Mock()
    fake=SimpleNamespace(
        state=SimpleNamespace(
            dataset=SimpleNamespace(scope_library_ids=("library-a",)),
        ),
        statusBar=Mock(return_value=status),refresh_library=Mock(),
    )

    main_module.TagManagerWindow.apply_source_automation_now(fake)

    fake.refresh_library.assert_called_once_with(
        refresh_external_evidence=True,external_evidence_mode="changed",
    )


def test_legacy_external_evidence_entry_redirects_to_dataset_preview():
    import qt_app.main_window as main_module

    fake=SimpleNamespace(
        _ensure_page=Mock(),navigation=SimpleNamespace(setCurrentRow=Mock()),
        dataset_page=SimpleNamespace(open_external_evidence_import=Mock()),
    )

    main_module.TagManagerWindow.force_refresh_external_metadata(fake)

    # An already open Dataset is reused by the guarded preparation handoff.
    fake._ensure_page.assert_not_called()
    fake.navigation.setCurrentRow.assert_called_once_with(2)
    fake.dataset_page.open_external_evidence_import.assert_called_once_with()


def test_legacy_matching_route_redirects_to_dataset_without_opening_automation():
    from qt_app.main_window import TagManagerWindow

    fake=SimpleNamespace(open_dataset_function=Mock())
    scope={"origin":"saved_handoff"}
    TagManagerWindow.open_automation_function(
        fake,"image_facts.update_matching",scope,
    )
    fake.open_dataset_function.assert_called_once_with(
        "image_facts.update_matching",scope,
    )


def test_conflict_decision_route_redirects_to_review_center():
    from qt_app.main_window import TagManagerWindow

    scope={"image":"sample.png","relationship_id":"rating.contrary"}
    fake=SimpleNamespace(open_review_function=Mock())

    TagManagerWindow.open_automation_function(
        fake,"review.conflicts.guided_checks",scope,
    )

    fake.open_review_function.assert_called_once_with(
        "review.conflicts.guided_checks",scope,
    )


def test_training_projection_routes_redirect_to_dataset_without_automation():
    from qt_app.main_window import TagManagerWindow

    scope={"origin":"saved_handoff"}
    for function_id in (
        "review_changes","training_captions.preview",
        "dataset.training_captions.preview",
    ):
        fake=SimpleNamespace(open_dataset_function=Mock())
        TagManagerWindow.open_automation_function(fake,function_id,scope)
        fake.open_dataset_function.assert_called_once_with(
            "dataset.training_captions.preview",scope,
        )
        assert not hasattr(fake,"automation_page")


def test_source_correction_route_redirects_to_dataset_without_automation():
    from qt_app.main_window import TagManagerWindow

    scope={
        "image":"sample.png","source_kind":"training_txt",
        "value_kind":"tag","value":"red hair","meaning":"source_only",
    }
    fake=SimpleNamespace(open_dataset_function=Mock())

    TagManagerWindow.open_automation_function(
        fake,"dataset.source_correction.preview",scope,
    )

    fake.open_dataset_function.assert_called_once_with(
        "dataset.source_correction.preview",scope,
    )
    assert not hasattr(fake,"automation_page")


def test_legacy_system_knowledge_route_redirects_without_opening_automation():
    from qt_app.main_window import TagManagerWindow

    scope={"origin":"saved_handoff"}
    for legacy_id in (
        "system_knowledge.maintenance","system_knowledge.safe_fixes",
    ):
        fake=SimpleNamespace(open_knowledge_function=Mock())
        TagManagerWindow.open_automation_function(fake,legacy_id,scope)
        fake.open_knowledge_function.assert_called_once_with(
            "knowledge.system_knowledge.safe_fixes",scope,
        )


def test_canonical_system_knowledge_route_opens_only_knowledge():
    from qt_app.main_window import TagManagerWindow

    knowledge=Mock()
    fake=SimpleNamespace(
        navigation=Mock(),_ensure_page=Mock(),knowledge_page=knowledge,
    )
    scope={"origin":"knowledge_actions"}

    TagManagerWindow.open_knowledge_function(
        fake,"knowledge.system_knowledge.safe_fixes",scope,
    )

    fake.navigation.setCurrentRow.assert_called_once_with(4)
    fake._ensure_page.assert_called_once_with(4)
    knowledge.open_function.assert_called_once_with(
        "knowledge.system_knowledge.safe_fixes",scope,
    )
    assert not hasattr(fake,"automation_page")


def test_dataset_owns_the_canonical_matching_route():
    from qt_app.dataset_page import DatasetPage

    correction=Mock()
    workflow_tabs=Mock()
    fake=SimpleNamespace(
        workflow_tabs=workflow_tabs,
        image_identity_correction=correction,
        _open_image_tag_maintenance=Mock(return_value=True),
    )
    scope={"origin":"tag_encyclopedia"}
    assert DatasetPage.open_function(
        fake,"dataset.image_facts.update_matching",scope,
    )
    fake._open_image_tag_maintenance.assert_called_once_with(scope)
    workflow_tabs.setCurrentWidget.assert_not_called()
    workflow_tabs.show.assert_not_called()


def test_matching_handoff_preserves_the_originating_page():
    from qt_app.main_window import TagManagerWindow

    for function_id in ("dataset.image_facts.update_matching","image_facts.update_matching"):
        fake=SimpleNamespace(
            navigation=Mock(),_ensure_page=Mock(),dataset_page=Mock(),
        )
        scope={"origin":"dashboard","stable_ids":("tag-blue",)}
        TagManagerWindow.open_dataset_function(fake,function_id,scope)
        fake.navigation.setCurrentRow.assert_not_called()
        fake._ensure_page.assert_not_called()
        fake.dataset_page.open_function.assert_called_once_with(function_id,scope)


def test_dataset_owns_canonical_training_projection_without_starting_work(
    tmp_path,
):
    from qt_app.dataset_page import DatasetPage

    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    projection=Mock()
    projection.has_active_background_work.return_value=False
    browse=object(); workflow_tabs=Mock()
    workflow_tabs.currentWidget.return_value=browse
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[first,second]),
        state=SimpleNamespace(
            dataset=SimpleNamespace(writable_images=[first,second]),
        ),
        filtered=[second],selected_paths=Mock(return_value=[first]),
        workflow_tabs=workflow_tabs,
        image_identity_correction=Mock(),
        training_caption_projection=projection,
        _training_projection_return_widget=None,
    )

    assert DatasetPage.open_function(
        fake,"dataset.training_captions.preview",
        {"scope":"current_filter"},
    )

    projection.open_scope.assert_called_once_with(
        (second,),label="current Dataset search and filters",
    )
    workflow_tabs.setCurrentWidget.assert_called_once_with(projection)
    workflow_tabs.show.assert_called_once_with()
    assert fake._training_projection_return_widget is browse


def test_dataset_resolves_saved_order_scope_without_broadening(tmp_path):
    from qt_app.dataset_page import DatasetPage

    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    blue=SimpleNamespace(
        id="tag-blue",display="blue eyes",aliases=["azure eyes"],
        category="appearance",
    )
    index=SimpleNamespace(all_records=lambda:(
        SimpleNamespace(path=first,tags=["azure eyes"]),
        SimpleNamespace(path=second,tags=["green hair"]),
    ))
    knowledge=SimpleNamespace(
        tags={blue.id:blue},effective_aliases=lambda record:record.aliases,
    )
    fake=SimpleNamespace(
        dataset=SimpleNamespace(
            roots=(tmp_path,),images=[first,second],index=index,
        ),
        state=SimpleNamespace(knowledge=knowledge),
        sync_selected_data=Mock(),
    )
    scope={
        "target":"captions","stable_ids":("tag-blue",),
        "notice_updated_at":"revision-a",
    }

    assert DatasetPage._open_order_projection_scope(fake,scope)

    fake.sync_selected_data.assert_called_once_with(
        [first],preferred_targets=("txt",),downstream_context={
            "target":"captions","notice_updated_at":"revision-a",
        },
    )


def test_dataset_routes_saved_organization_scope_to_exact_read_only_audit(
    tmp_path,
):
    from qt_app.dataset_page import DatasetPage

    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    blue=SimpleNamespace(
        id="tag-blue",display="blue eyes",aliases=(),category="appearance",
    )
    index=SimpleNamespace(all_records=lambda:(
        SimpleNamespace(path=first,tags=("blue eyes",)),
        SimpleNamespace(path=second,tags=("green hair",)),
    ))
    manager=SimpleNamespace(root=tmp_path)
    dataset=SimpleNamespace(
        roots=(tmp_path,),images=(first,second),index=index,
        manager_for_path=lambda path:manager,
    )
    fake=SimpleNamespace(
        dataset=dataset,_folder_audit_task=None,
        state=SimpleNamespace(
            knowledge=SimpleNamespace(
                tags={blue.id:blue},effective_aliases=lambda record:record.aliases,
                merge_rules={},
            ),
            begin_long_operation=Mock(return_value=(True,None)),
        ),
        header=SimpleNamespace(set_status=Mock()),pool=Mock(),
        folder_audit_complete=Mock(),folder_audit_failed=Mock(),
        sync_selected_data=Mock(),
    )
    scope={
        "target":"organization","stable_ids":("tag-blue",),
        "notice_updated_at":"revision-a",
    }

    assert DatasetPage._open_order_projection_scope(fake,scope)

    fake.sync_selected_data.assert_not_called()
    fake.pool.start.assert_called_once_with(fake._folder_audit_task)
    assert fake._folder_audit_downstream_context=={
        "target":"organization","notice_updated_at":"revision-a",
    }


def test_exact_organization_audit_clears_only_its_saved_revision(tmp_path):
    from qt_app.dataset_page import DatasetPage

    context={"target":"organization","notice_updated_at":"revision-a"}
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[],index=None),
        record_filter=SimpleNamespace(currentData=lambda:"all"),
        caption_filter=SimpleNamespace(currentData=lambda:"all"),
        search=SimpleNamespace(text=lambda:""),
        _folder_audit_downstream_context=context,_folder_audit_task=object(),
        _shutdown_requested=False,
        state=SimpleNamespace(finish_long_operation=Mock()),
        audit_issues={},filtered=[],page=3,batch_mode="review",
        batch_search=object(),batch_selected={"one"},
        batch_actions=SimpleNamespace(hide=Mock()),
        header=SimpleNamespace(set_status=Mock()),render_page=Mock(),
        _complete_downstream_projection=Mock(return_value=True),
        _notify_background_work_finished=Mock(),
    )

    DatasetPage.folder_audit_complete(fake,{tmp_path/"one.png":("issue",)})

    fake._complete_downstream_projection.assert_called_once_with(context)
    assert fake._folder_audit_downstream_context is None
    assert "saved organization scope reviewed" in fake.header.set_status.call_args.args[0]


@pytest.mark.parametrize(
    ("result","completed"),
    (
        ({"changed":1,"unchanged":0,"expected":1},True),
        ({"changed":1,"unchanged":0,"expected":1,"cancelled":True},False),
        ({"changed":0,"unchanged":0,"expected":1,"skipped":1},False),
    ),
)
def test_projection_notice_clears_only_after_exact_verified_completion(
    result,completed,
):
    from qt_app.dataset_page import DatasetPage

    context={"target":"captions","notice_updated_at":"revision-a"}
    fake=SimpleNamespace(
        state=SimpleNamespace(finish_long_operation=Mock()),
        _projection_task=object(),
        cancel_projection_button=SimpleNamespace(hide=Mock()),
        _projection_downstream_context=context,
        _projection_paths=(),_readiness_cache={},dataset=None,current_path=None,
        update_selection_controls=Mock(),render_page=Mock(),
        _complete_downstream_projection=Mock(return_value=True),
        header=SimpleNamespace(set_status=Mock()),
        _notify_background_work_finished=Mock(),
    )

    DatasetPage._projection_apply_complete(fake,result)

    assert fake._projection_downstream_context is None
    if completed:
        fake._complete_downstream_projection.assert_called_once_with(context)
    else:
        fake._complete_downstream_projection.assert_not_called()


def test_projection_batch_apply_button_accepts_the_preview(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox
    from qt_app.dataset_page import _ProjectionBatchDialog

    app=QApplication.instance() or QApplication([])
    current=SimpleNamespace(
        available=True,error="",will_write=False,summary="txt: Current",
    )
    preview=SimpleNamespace(
        image=SimpleNamespace(name="current.png"),
        difference=lambda target:current,
    )
    dialog=_ProjectionBatchDialog([preview],[],[],preferred_targets=("txt",))
    try:
        buttons=dialog.findChild(QDialogButtonBox)
        buttons.button(QDialogButtonBox.Apply).click()
        app.processEvents()
        assert dialog.result()==QDialog.Accepted
    finally:
        dialog.close(); app.processEvents()


@pytest.mark.parametrize(
    ("dispositions","interrupted","completed"),
    (
        (("current","current"),False,True),
        (("current","blocked"),False,False),
        (("current","current"),True,False),
    ),
)
def test_saved_metadata_notice_only_auto_completes_exact_current_plan(
    monkeypatch,tmp_path,dispositions,interrupted,completed,
):
    import qt_app.dataset_page as module
    from PySide6.QtWidgets import QDialog
    from qt_app.dataset_page import DatasetPage

    context={"target":"metadata","notice_updated_at":"revision-a"}
    dialog=SimpleNamespace(exec=Mock(return_value=QDialog.Rejected))
    dialog_factory=Mock(return_value=dialog)
    monkeypatch.setattr(module,"MetadataBackupPlanDialog",dialog_factory)
    recovery=object() if interrupted else None
    service=SimpleNamespace(
        latest_recovery_for_plan=Mock(side_effect=(recovery,recovery)),
    )
    plan=SimpleNamespace(
        cancelled=False,
        items=[SimpleNamespace(disposition=value) for value in dispositions],
    )
    fake=SimpleNamespace(
        _finish_metadata_backup_task=Mock(),_shutdown_requested=False,
        _metadata_backup_plan=None,_metadata_backup_service=service,
        _metadata_backup_paths=[tmp_path/f"{index}.png" for index in range(2)],
        _metadata_backup_downstream_context=context,
        _discard_metadata_downstream_context=Mock(),
        _complete_downstream_projection=Mock(return_value=True),
        header=SimpleNamespace(set_status=Mock()),
        _notify_background_work_finished=Mock(),
    )

    DatasetPage._metadata_backup_preview_complete(fake,plan)

    if completed:
        fake._complete_downstream_projection.assert_called_once_with(context)
        dialog_factory.assert_not_called()
    else:
        fake._complete_downstream_projection.assert_not_called()
        dialog_factory.assert_called_once()
    fake._discard_metadata_downstream_context.assert_called_once_with()
    fake._notify_background_work_finished.assert_called_once_with()


@pytest.mark.parametrize(
    ("difference","skipped","path_count","completed"),
    (
        (
            SimpleNamespace(
                available=True,error="",will_write=False,summary="txt: Current",
            ),
            [],2,True,
        ),
        (
            SimpleNamespace(
                available=True,error="",will_write=False,summary="txt: Current",
            ),["missing.tags.json"],2,False,
        ),
        (
            SimpleNamespace(
                available=False,error="unavailable",will_write=False,
                summary="txt: Unavailable",
            ),
            [],2,False,
        ),
        (
            SimpleNamespace(
                available=True,error="",will_write=False,summary="txt: Current",
            ),
            [],3,False,
        ),
    ),
)
def test_saved_caption_notice_only_auto_completes_exact_current_txt_scope(
    monkeypatch,tmp_path,difference,skipped,path_count,completed,
):
    import qt_app.dataset_page as module
    from PySide6.QtWidgets import QDialog
    from qt_app.dataset_page import DatasetPage

    preview=SimpleNamespace(
        image=SimpleNamespace(name="current.png"),
        difference=lambda target:difference,
    )
    dialog=SimpleNamespace(exec=Mock(return_value=QDialog.Rejected))
    dialog_factory=Mock(return_value=dialog)
    monkeypatch.setattr(module,"_ProjectionBatchDialog",dialog_factory)
    context={"target":"captions","notice_updated_at":"revision-a"}
    fake=SimpleNamespace(
        state=SimpleNamespace(finish_long_operation=Mock()),
        _projection_task=object(),cancel_projection_button=SimpleNamespace(hide=Mock()),
        update_selection_controls=Mock(),_shutdown_requested=False,
        _projection_downstream_context=context,
        _projection_paths=[tmp_path/f"{index}.png" for index in range(path_count)],
        _projection_preferred_targets=("txt",),
        _complete_downstream_projection=Mock(return_value=True),
        header=SimpleNamespace(set_status=Mock()),
        _notify_background_work_finished=Mock(),
    )

    DatasetPage._projection_preview_complete(
        fake,([preview,preview],skipped,["metadata inspection failed"],False),
    )

    if completed:
        fake._complete_downstream_projection.assert_called_once_with(context)
        dialog_factory.assert_not_called()
    else:
        fake._complete_downstream_projection.assert_not_called()
        dialog_factory.assert_called_once()
    assert fake._projection_downstream_context is None
    fake._notify_background_work_finished.assert_called_once_with()


def test_rule_change_invalidates_projection_authority_without_library_rescan():
    from qt_app.automation_page import AutomationPage

    events=SimpleNamespace(publish=Mock())
    fake=SimpleNamespace(
        state=SimpleNamespace(events=events),
        knowledge_changed=SimpleNamespace(emit=Mock()),
        refresh_requested=SimpleNamespace(emit=Mock()),
    )

    AutomationPage._publish_projection_authority_changed(fake)

    events.publish.assert_called_once_with("knowledge_changed")
    fake.knowledge_changed.emit.assert_called_once_with()
    fake.refresh_requested.emit.assert_not_called()


def test_dataset_correction_temporarily_owns_the_content_area(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import (
        QApplication,QTabWidget,QVBoxLayout,QWidget,
    )
    from qt_app.dataset_page import DatasetPage

    app=QApplication.instance() or QApplication([])
    root=QWidget(); layout=QVBoxLayout(root)
    tabs=QTabWidget(); browse=QWidget(); correction=QWidget(); training=QWidget()
    tabs.addTab(browse,"Browse library")
    tabs.addTab(correction,"Correct image facts")
    tabs.addTab(training,"Build training captions")
    gallery=QWidget(); no_library=QWidget(); empty_library=QWidget()
    layout.addWidget(tabs); layout.addWidget(gallery)
    layout.addWidget(no_library); layout.addWidget(empty_library)
    selection=QWidget(); toolbar=QWidget(); batch=QWidget()
    previous=QWidget(); page_label=QWidget(); next_button=QWidget()
    inspector=QWidget(); inspector.hide()
    for widget in (
        selection,toolbar,batch,previous,page_label,next_button,
        no_library,empty_library,
    ):
        widget.show()
    fake=SimpleNamespace(
        workflow_tabs=tabs,
        image_identity_correction=correction,
        training_caption_projection=training,
        browser_layout=layout,
        gallery_scroll=gallery,
        no_library_panel=no_library,
        empty_library_panel=empty_library,
        selection_group=selection,
        gallery_toolbar=toolbar,
        batch_actions=batch,
        previous=previous,
        page_label=page_label,
        next=next_button,
        inspector=inspector,
        _pre_full_workflow_visibility=None,
        render_page=Mock(),
    )

    tabs.setCurrentWidget(correction)
    DatasetPage._workflow_changed(fake)
    for widget in (
        selection,toolbar,gallery,batch,no_library,empty_library,
        previous,page_label,next_button,
        inspector,
    ):
        assert widget.isHidden()

    tabs.setCurrentWidget(browse)
    DatasetPage._workflow_changed(fake)
    for widget in (
        selection,toolbar,gallery,batch,no_library,empty_library,
        previous,page_label,next_button,
    ):
        assert not widget.isHidden()
    assert inspector.isHidden()
    fake.render_page.assert_called_once_with()
    root.close(); app.processEvents()


def test_dataset_compact_workflows_leave_spare_height_to_the_gallery(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QApplication,QGridLayout,QLabel,QLineEdit,QSizePolicy,QTabWidget,
        QVBoxLayout,QWidget,
    )
    from qt_app.dataset_page import DatasetPage

    app=QApplication.instance() or QApplication([])
    root=QWidget(); root.resize(1600,1200)
    outer=QVBoxLayout(root)
    tabs=QTabWidget()

    browse=QWidget(); browse_layout=QVBoxLayout(browse); browse_layout.setAlignment(Qt.AlignTop)
    browse_controls=QWidget(); browse_controls.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Maximum)
    browse_grid=QGridLayout(browse_controls)
    browse_grid.addWidget(QLineEdit(),0,0,1,2)
    browse_grid.addWidget(QLabel("Image Knowledge"),1,0)
    browse_grid.addWidget(QLabel("Training TXT"),1,1)
    browse_layout.addWidget(browse_controls)

    focused=QWidget(); focused_layout=QVBoxLayout(focused); focused_layout.setAlignment(Qt.AlignTop)
    focused_controls=QWidget(); focused_controls.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Maximum)
    focused_grid=QGridLayout(focused_controls)
    for row in range(3):
        focused_grid.addWidget(QLineEdit(),row,0)
        focused_grid.addWidget(QLineEdit(),row,1)
    focused_layout.addWidget(focused_controls)

    full=QWidget(); full.setMinimumHeight(900)
    tabs.addTab(browse,"Browse library")
    tabs.addTab(focused,"Focused review")
    tabs.addTab(full,"Correct image facts")
    gallery=QWidget()
    outer.addWidget(tabs)
    outer.addWidget(gallery,1)
    fake=SimpleNamespace(
        workflow_tabs=tabs,
        _compact_workflow_pages=(browse,focused),
        _unbounded_workflow_maximum_height=tabs.maximumHeight(),
    )
    root.show(); app.processEvents()
    try:
        compact_heights=[]
        for page in (browse,focused):
            tabs.setCurrentWidget(page)
            DatasetPage._sync_workflow_geometry(fake)
            root.layout().activate(); app.processEvents()
            expected=(
                page.layout().sizeHint().height()
                +tabs.tabBar().sizeHint().height()+10
            )
            compact_heights.append(tabs.height())
            assert tabs.maximumHeight()==expected
            assert tabs.sizePolicy().verticalPolicy()==QSizePolicy.Maximum
            assert gallery.height()>800

        assert max(compact_heights)-min(compact_heights)<100
        tabs.setCurrentWidget(full)
        DatasetPage._sync_workflow_geometry(fake)
        assert tabs.maximumHeight()==fake._unbounded_workflow_maximum_height
        assert tabs.sizePolicy().verticalPolicy()==QSizePolicy.Expanding
    finally:
        root.close(); app.processEvents()


def test_conflict_browsing_keeps_disabled_history_outside_the_editor(monkeypatch, tmp_path):
    from core.knowledge_relationships import KnowledgeRelationship, RelationshipEndpoint, SCOPED_CONSTRAINT
    import qt_app.automation_page as module
    entries = tuple(SimpleNamespace(relationship=KnowledgeRelationship(
        name, SCOPED_CONSTRAINT,
        (RelationshipEndpoint("tag", "red-id", "red"), RelationshipEndpoint("tag", "blue-id", "blue")),
        directed=False, label=name, disabled=disabled,
    ), authority="personal") for name, disabled in (("Active colors", False), ("Disabled colors", True)))
    monkeypatch.setattr(module, "conflict_workspace_entries", lambda *_, **_kwargs: (None, entries))
    app, page, _ = _page(monkeypatch, tmp_path)
    try:
        tree = page.diagnostic_conflict_tree
        assert tree.topLevelItemCount() == 2
        active, disabled = tree.topLevelItem(0), tree.topLevelItem(1)
        assert not active.isHidden() and disabled.isHidden()
        page.conflict_lifecycle.setCurrentIndex(page.conflict_lifecycle.findData("disabled"))
        assert active.isHidden() and not disabled.isHidden()
        tree.setCurrentItem(disabled)
        assert page.edit_conflict_rule.isEnabled()
        opened = []
        class Dialog:
            changed = False
            def __init__(self, *_args, **kwargs): opened.append(kwargs)
            def exec(self): return 0
        monkeypatch.setattr(module, "ConflictRuleWorkspaceDialog", Dialog)
        page.open_conflict_rule_workspace()
        assert opened[0]["focus_relationship_id"] == "Disabled colors"
        page.refresh(reload=False)
        disabled=tree.currentItem()
        assert disabled.data(0,256)=="Disabled colors"
        assert page.conflict_lifecycle.currentData()=="disabled"
        page.conflict_search.setText("no matching rule")
        assert disabled.isHidden()
        assert not page.edit_conflict_rule.isEnabled()
    finally:
        page.close(); app.processEvents()


def test_knowledge_pack_recovery_opens_canonical_automation_tools(monkeypatch):
    import qt_app.main_window as module
    page=SimpleNamespace(open_function=Mock(),import_knowledge_pack=Mock())
    window=SimpleNamespace(navigation=Mock(),_ensure_page=Mock(),automation_page=page)
    monkeypatch.setattr(module.QTimer,"singleShot",lambda _delay,action:action())
    module.TagManagerWindow.open_knowledge_pack_import(window)
    window.navigation.setCurrentRow.assert_called_once_with(5)
    window._ensure_page.assert_called_once_with(5)
    page.open_function.assert_called_once_with("knowledge_packs")
    page.import_knowledge_pack.assert_called_once_with()


def test_rule_missing_tag_picker_creates_one_literal_at_a_time_without_rewriting_draft(
    monkeypatch,tmp_path,
):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from qt_app.automation_page import RuleEditorDialog

    app,page,state=_page(monkeypatch,tmp_path)
    requested=[]; missing=["missing source","missing result"]
    dialog=RuleEditorDialog(
        page,sources=("broad {color}","missing source"),target="missing result",
        knowledge=state.knowledge,categories=page.value_binding_categories,
        known_tags=("broad {color}","missing source","missing result"),
        template_variables={"color":("blue",)},
    )
    original=dialog.values()
    dialog.configure_missing_tags(
        lambda:tuple(missing),
        lambda name,_editor:requested.append(name) or True,
        lambda _record:missing.pop(0),
    )
    try:
        dialog.show(); app.processEvents()
        assert dialog.missing_tag_choice.count()==2
        QTest.mouseClick(dialog.create_missing_tag_button,Qt.LeftButton)
        assert requested==["missing source"]
        assert not dialog.create_missing_tag_button.isEnabled()
        dialog.rule_tag_created(SimpleNamespace(display="missing source"))
        assert dialog.missing_tag_choice.currentText()=="missing result"
        assert dialog.values()==original
        QTest.mouseClick(dialog.create_missing_tag_button,Qt.LeftButton)
        assert requested==["missing source","missing result"]
        dialog.rule_tag_creation_cancelled()
        assert dialog.create_missing_tag_button.isEnabled()
        assert dialog.values()==original
    finally:
        dialog.close(); page.close(); app.processEvents()


@pytest.mark.parametrize("outcome",("save_rule","cancel_tag","cancel_rule","rename_tag"))
def test_missing_rule_tag_uses_canonical_creation_then_separate_rule_save(
    monkeypatch,tmp_path,qt_test_scope,outcome,
):
    import os
    import time
    from pathlib import Path
    from PySide6.QtCore import Qt,QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QPushButton
    from core import AutomationRuleRepository
    from core.app_state import AppState
    from qt_app import automation_page,knowledge_page,main_window
    from qt_app.automation_page import RuleEditorDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    user=tmp_path/"user"; user.mkdir()
    defaults=tmp_path/"defaults"; defaults.mkdir()
    (defaults/"automation_rules.json").write_text("{}",encoding="utf-8")
    for module in (automation_page,knowledge_page,main_window):
        monkeypatch.setattr(module,"USER_DATA_DIR",user)
    monkeypatch.setattr(automation_page,"DEFAULTS_DIR",defaults)
    for module in (knowledge_page,main_window):
        for name,path in (
            ("CATEGORIES_PATH",user/"categories.json"),
            ("PATTERNS_PATH",user/"patterns.json"),
            ("RELATIONSHIPS_PATH",user/"relationships.json"),
            ("CONSUMER_POLICIES_PATH",user/"consumer_policies.json"),
        ):
            if hasattr(module,name):monkeypatch.setattr(module,name,path)
    from core import TagDatabase
    tags=TagDatabase(user/"tags.json")
    tags.add_known_tag("specific",category="image")
    tags.add_known_tag("extra",category="image")
    tags.save()
    repository=AutomationRuleRepository(defaults/"automation_rules.json",user/"automation_rules.json")
    repository.set_variable("color",("blue",))
    repository.add_rule("merge_rules",("broad {color}","specific"),"missing result")
    original_rules=(user/"automation_rules.json").read_bytes()
    settings=AppSettings()
    settings.restore_last_dataset=False
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    capture_root=os.environ.get("COLLECTIGEN_RULE_TAG_CAPTURE_DIR")
    captures=[]
    if capture_root:
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        for filename in ("segoeui.ttf","segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root/filename))>=0
        qt_test_scope.app.setFont(QFont("Segoe UI",10))
        theme=os.environ.get("COLLECTIGEN_RULE_TAG_THEME","dark")
        assert theme in {"dark","light"}
        apply_theme(qt_test_scope.app,theme,False)
        output=claim_output_directory(Path(capture_root)/outcome)

    def capture(widget,name):
        if capture_root:
            import qt_visual_test as visual
            visual.OUTPUT=output
            captures.append(visual.capture(
                qt_test_scope.app,widget,name,
                1920 if widget is window else 820,
                1080 if widget is window else 620,
            ))

    window=qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings,state=AppState(settings=settings,knowledge=tags),
        genuinely_new_profile=False,
    ),size=(1920,1080))
    nav=next(window.navigation.item(index) for index in range(window.navigation.count())
             if window.navigation.item(index).text()=="Rules & Automation")
    QTest.mouseClick(window.navigation.viewport(),Qt.LeftButton,
                     pos=window.navigation.visualItemRect(nav).center())
    qt_test_scope.settle(3)
    page=window.automation_page
    QTest.mouseClick(page.rule_goal_buttons["all"],Qt.LeftButton)
    qt_test_scope.app.processEvents()
    item=next(page.rule_tree.topLevelItem(index)
              for index in range(page.rule_tree.topLevelItemCount())
              if page.rule_tree.topLevelItem(index).text(2)=="missing result")
    page.rule_tree.setCurrentItem(item)
    assert page.edit_rule_button.isVisible() and page.edit_rule_button.isEnabled()
    capture(window,"01_rules_entry")
    errors=[]; phase=["rule"]; deadline=time.monotonic()+45
    driver=qt_test_scope.own_timer(QTimer()); driver.setInterval(25)
    nested_driver=qt_test_scope.own_timer(QTimer()); nested_driver.setInterval(25)

    def drive():
        try:
            assert time.monotonic()<deadline,phase[0]
            rule=next((widget for widget in page.findChildren(RuleEditorDialog)
                       if widget.isVisible()),None)
            if phase[0]=="rule" and rule is not None:
                assert rule.missing_tag_panel.isVisible()
                assert rule.missing_tag_choice.currentText()=="missing result"
                assert rule.create_missing_tag_button.isVisible()
                capture(rule,"02_missing_tag_in_rule")
                phase[0]="tag"
                nested_driver.start()
                QTest.mouseClick(rule.create_missing_tag_button,Qt.LeftButton)
            elif phase[0]=="tag":
                tag_dialog=getattr(window.knowledge_page,"_active_tag_editor_dialog",None)
                if tag_dialog is None or not tag_dialog.isVisible():return
                assert window.knowledge_page.tag_name.text()=="missing result"
                assert (user/"automation_rules.json").read_bytes()==original_rules
                capture(tag_dialog,"03_canonical_tag_creation")
                buttons=tag_dialog.findChild(QDialogButtonBox)
                if outcome=="cancel_tag":
                    phase[0]="tag_cancelled"
                    QTest.mouseClick(buttons.button(QDialogButtonBox.Cancel),Qt.LeftButton)
                    return
                if outcome=="rename_tag":
                    entry=window.knowledge_page.tag_name
                    entry.setFocus()
                    QTest.keyClick(entry,Qt.Key_A,Qt.ControlModifier)
                    QTest.keyClicks(entry,"other result")
                create=next(button for button in buttons.findChildren(QPushButton)
                            if button.text()=="Create SDXL Tag")
                phase[0]="tag_saving"
                QTest.mouseClick(create,Qt.LeftButton)
            elif phase[0]=="tag_cancelled":
                tag_dialog=getattr(window.knowledge_page,"_active_tag_editor_dialog",None)
                if tag_dialog is not None and tag_dialog.isVisible():return
                assert tags.find("missing result") is None
                assert rule is not None and rule.isVisible()
                assert rule.missing_tag_panel.isVisible()
                assert rule.values()[2]=="missing result"
                assert (user/"automation_rules.json").read_bytes()==original_rules
                phase[0]="done"
                QTest.mouseClick(rule.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel),Qt.LeftButton)
            elif phase[0]=="tag_saving":
                tag_dialog=getattr(window.knowledge_page,"_active_tag_editor_dialog",None)
                if tag_dialog is not None and tag_dialog.isVisible():return
                phase[0]="finalizing"
                assert (user/"automation_rules.json").read_bytes()==original_rules
                assert rule is not None and rule.isVisible()
                assert rule.values()[2]=="missing result"
                if outcome=="rename_tag":
                    assert tags.find("other result") is not None
                    assert tags.find("missing result") is None
                    assert rule.missing_tag_panel.isVisible()
                    assert "still needs an exact matching Tag" in rule.missing_tag_status.text()
                    phase[0]="done"
                    QTest.mouseClick(rule.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel),Qt.LeftButton)
                    return
                assert tags.find("missing result") is not None
                assert not rule.missing_tag_panel.isVisible()
                capture(rule,"04_returned_rule_draft")
                if outcome=="cancel_rule":
                    phase[0]="done"
                    QTest.mouseClick(rule.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel),Qt.LeftButton)
                    return
                assert rule.source_choice.isVisible()
                entry=rule.source_choice.lineEdit()
                entry.setFocus()
                QTest.keyClick(entry,Qt.Key_A,Qt.ControlModifier)
                QTest.keyClicks(entry,"extra")
                add=next(button for button in rule.source_panel.findChildren(QPushButton)
                         if button.text()=="Add")
                QTest.mouseClick(add,Qt.LeftButton)
                assert "extra" in rule.values()[1],rule.source_choice.currentText()
                phase[0]="done"
                QTest.mouseClick(rule.save_button,Qt.LeftButton)
        except Exception as exc:
            errors.append(f"{phase[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            nested_driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget,QDialog) and widget.isVisible():
                    widget.done(QDialog.Rejected)

    driver.timeout.connect(drive)
    nested_driver.timeout.connect(drive)
    driver.start()
    QTest.mouseClick(page.edit_rule_button,Qt.LeftButton)
    driver.stop()
    nested_driver.stop()
    assert not errors,"\n".join(errors)
    assert phase[0]=="done"
    assert ((user/"automation_rules.json").read_bytes()!=original_rules)==(outcome=="save_rule")
    assert (tags.find("missing result") is not None)==(outcome in {"save_rule","cancel_rule"})
    if outcome=="save_rule":
        page.refresh(); qt_test_scope.app.processEvents()
        capture(window,"05_saved_rule")
        assert any("missing result" in page.rule_tree.topLevelItem(index).text(2)
                   for index in range(page.rule_tree.topLevelItemCount()))
    if capture_root:
        import json
        (output/"report.json").write_text(
            json.dumps({"captures":captures},indent=2,default=str),encoding="utf-8",
        )
        assert all(not capture["issues"] for capture in captures)
