"""One Review Center question, from shell navigation through recovery and history."""

import json
import os
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QMessageBox, QPushButton, QScrollArea


def _wait(predicate, scope, seconds=15):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        scope.settle(2)
        if predicate():
            return
        time.sleep(.005)
    assert predicate()


def _navigate(window, label):
    item = next(window.navigation.item(index) for index in range(window.navigation.count())
                if window.navigation.item(index).text() == label)
    window.navigation.scrollToItem(item)
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(item).center())


def _choose_combo(combo, value):
    index = combo.findData(value)
    assert index >= 0
    combo.showPopup()
    choice = combo.model().index(index, 0)
    combo.view().scrollTo(choice)
    QTest.mouseClick(combo.view().viewport(), Qt.LeftButton,
                     pos=combo.view().visualRect(choice).center())
    assert combo.currentData() == value


def _capture(window, scope, stage):
    output = os.environ.get("COLLECTIGEN_REVIEW_JOURNEY_CAPTURE_DIR")
    if not output:
        return
    destination = Path(output)
    destination.mkdir(parents=True, exist_ok=True)
    scope.settle(3)
    assert window.grab().save(str(destination / f"{stage}.png"))
    import qt_visual_test as visual
    issues=visual.inspect(window)
    # Retain provenance for captures without widening into user-profile files.
    import hashlib
    from datetime import datetime,timezone
    root=Path(__file__).resolve().parents[1]
    source_paths=("qt_app/review_page.py","core/review_safe_batch.py",
                  "core/category_registry.py","qt_visual_test.py",
                  "qt_app/knowledge_page.py","core/tag_alias_relationships.py",
                  "core/relationship_workspace.py","core/tag_record_save.py",
                  "tests/test_review_one_pending_tag_ui.py")
    report_path=destination/"report.json"
    report=json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {
        "created_at":datetime.now(timezone.utc).isoformat(),
        "theme":os.environ.get("COLLECTIGEN_REVIEW_JOURNEY_THEME","dark"),
        "sources":{path:hashlib.sha256((root/path).read_bytes()).hexdigest() for path in source_paths},
        "captures":[],
    }
    report["captures"].append({"stage":stage,"path":f"{stage}.png",
                               "size":[window.width(),window.height()],"issues":issues})
    report_path.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    assert not issues, (stage, issues)


def _prepare_capture_style():
    if not os.environ.get("COLLECTIGEN_REVIEW_JOURNEY_CAPTURE_DIR"):
        return
    from qt_app.theme import apply_theme

    font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for filename in ("segoeui.ttf", "segoeuib.ttf"):
        assert QFontDatabase.addApplicationFont(str(font_root / filename)) >= 0
    app = QApplication.instance()
    app.setFont(QFont("Segoe UI", 10))
    theme=os.environ.get("COLLECTIGEN_REVIEW_JOURNEY_THEME","dark")
    assert theme in {"dark","light"}
    apply_theme(app, theme, False)


def test_out_of_scope_review_question_uses_canonical_library_chooser(
    monkeypatch,tmp_path,qt_test_scope,
):
    from core import (
        AppSettings,LibraryProfile,LibraryProfileRegistry,LibraryRole,
        ReviewTaskDatabase,TagDatabase,
    )
    from core.app_state import AppState
    from qt_app import main_window,review_page
    from qt_app.library_profile_dialog import LibraryScopeDialog
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST","1")
    user=tmp_path/"user"; user.mkdir()
    cache=tmp_path/"cache"; cache.mkdir()
    import core.app_state as app_state_module
    monkeypatch.setattr(app_state_module,"USER_DATA_DIR",user)
    monkeypatch.setattr(app_state_module,"CACHE_DIR",cache)
    for name,path in (
        ("USER_DATA_DIR",user),
        ("DISCOVERED_TAGS_PATH",user/"discovered.json"),
        ("PATTERNS_PATH",user/"patterns.json"),
        ("CATEGORIES_PATH",user/"categories.json"),
    ):
        monkeypatch.setattr(review_page,name,path)
    settings_path=tmp_path/"settings.json"
    monkeypatch.setattr(main_window,"SETTINGS_PATH",settings_path)
    profiles=[]
    for name,role in (
        ("Included Collection",LibraryRole.NETWORK_SHARED),
        ("Question Source",LibraryRole.CLOUD_SYNCED),
        ("Other Collection",LibraryRole.REMOVABLE_ARCHIVE),
    ):
        root=tmp_path/name.replace(" ","_"); root.mkdir()
        profiles.append(LibraryProfile.create(name,root,role))
    included,source,_other=profiles
    settings=AppSettings()
    settings.set_library_registry(
        LibraryProfileRegistry(tuple(profiles)),active_library_id=included.stable_id,
    )
    settings.library_scope_ids=[included.stable_id]
    settings.restore_last_dataset=False
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    settings.save(settings_path)
    settings.save=lambda:AppSettings.save(settings,settings_path)
    tags=TagDatabase(user/"tags.json"); tags.save()
    reviews=ReviewTaskDatabase(user/"reviews.json")
    source_image=Path(source.root)/"synthetic.png"
    pixels=QPixmap(48,48); pixels.fill(QColor("#458a9d"))
    assert pixels.save(str(source_image))
    task=reviews.add_task(
        task_type="other",title="Inspect source question",
        image_path=str(source_image),
        source_key="scope:question-source",
        details={"library_id":source.stable_id},
    )
    reviews.save()
    state=AppState(settings=settings,knowledge=tags,reviews=reviews)
    _prepare_capture_style()
    window=qt_test_scope.show(TagManagerWindow(
        settings=settings,state=state,genuinely_new_profile=False,
    ),size=(1920,1080))
    _navigate(window,"Review Center")
    page=window.review_page
    assert page.empty_editor.title_label.text()=="No questions in included libraries"
    assert page.empty_choose_libraries.isVisible()
    assert page.queue_column.isHidden()
    _capture(window,qt_test_scope,"01_scope_empty")

    def cancel_chooser():
        dialog=QApplication.activeModalWidget()
        assert isinstance(dialog,LibraryScopeDialog)
        assert dialog.libraries.count()==3
        assert not dialog.all_libraries.isChecked()
        assert dialog.libraries.item(0).checkState()==Qt.Checked
        assert dialog.libraries.item(1).checkState()==Qt.Unchecked
        dialog.reject()

    QTimer.singleShot(0,cancel_chooser)
    QTest.mouseClick(page.empty_choose_libraries,Qt.LeftButton)
    assert page.empty_choose_libraries.isVisible()
    assert settings.library_scope_ids==[included.stable_id]
    assert AppSettings.load(settings_path).library_scope_ids==[included.stable_id]
    _capture(window,qt_test_scope,"02_cancelled_unchanged")

    def include_source():
        dialog=QApplication.activeModalWidget()
        assert isinstance(dialog,LibraryScopeDialog)
        item=dialog.libraries.item(1)
        rect=dialog.libraries.visualItemRect(item)
        QTest.mouseClick(dialog.libraries.viewport(),Qt.LeftButton,
                         pos=rect.topLeft()+QPoint(12,rect.height()//2))
        assert item.checkState()==Qt.Checked
        assert not dialog.all_libraries.isChecked()
        QTest.mouseClick(dialog.apply_button,Qt.LeftButton)

    QTimer.singleShot(0,include_source)
    QTest.mouseClick(page.empty_choose_libraries,Qt.LeftButton)
    assert settings.library_scope_ids==[included.stable_id,source.stable_id]
    assert state.dataset.scope_library_ids==(included.stable_id,source.stable_id)
    _choose_combo(page.health_filter,"")
    _wait(lambda:page.questions.topLevelItemCount()==1,qt_test_scope)
    assert window.review_page is page
    assert not page.empty_choose_libraries.isVisible()
    assert page.selected_task().id==task.id
    assert settings.library_scope_ids==[included.stable_id,source.stable_id]
    assert AppSettings.load(settings_path).library_scope_ids==settings.library_scope_ids
    _capture(window,qt_test_scope,"03_question_revealed")
    assert page.other_done.isVisible()
    QTest.mouseClick(page.other_done,Qt.LeftButton)
    assert ReviewTaskDatabase(reviews.path).tasks[task.id].status=="resolved"
    _choose_combo(page.status_filter,"resolved")
    assert page.selected_task().id==task.id
    assert "Completed" in page.history.toPlainText()
    _capture(window,qt_test_scope,"04_completed_in_scope")


def test_saved_tag_edit_waits_for_pending_workspace_refresh():
    from qt_app.knowledge_page import KnowledgePage

    owner = SimpleNamespace(
        _category_refresh_pending=True,
        has_active_background_work=lambda: False,
    )
    with patch("qt_app.knowledge_page.QMessageBox.information") as notice:
        assert not KnowledgePage.allow_external_knowledge_action(
            owner, "opening Tag Details"
        )
    assert "try opening Tag Details again" in notice.call_args.args[2]
    owner._category_refresh_pending=False
    assert KnowledgePage.allow_external_knowledge_action(
        owner, "opening Tag Details"
    )


def test_question_only_completion_from_review_shell(monkeypatch, tmp_path, qt_test_scope):
    from core import ImageRecord, MergeRule, ReviewTaskDatabase, TagDatabase
    from core.app_state import AppState
    from core.settings import AppSettings
    from qt_app import review_page
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    for name, relative in (("USER_DATA_DIR", "user"), ("DISCOVERED_TAGS_PATH", "discovered.json"),
                           ("PATTERNS_PATH", "patterns.json"), ("CATEGORIES_PATH", "categories.json")):
        monkeypatch.setattr(review_page, name, tmp_path / relative)
    image=tmp_path/"synthetic.png"
    pixels=QPixmap(64,64); pixels.fill(QColor("#405f78")); assert pixels.save(str(image))
    record=ImageRecord(image); record.annotation.sdxl_tags=["shirt","blue shirt"]
    record.modified=True; record.save(export_txt=False,force=True)
    original_sidecar=record.sidecar_path.read_bytes()
    tags=TagDatabase(tmp_path/"tags.json")
    tags.merge_rules["legacy_projection"]=MergeRule(
        "legacy_projection",["shirt","blue shirt"],"blue shirt",
        description="Keep the concise training projection.",
    )
    tags.save()
    original_rules=tags.path.read_bytes()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    other=reviews.add_task(
        task_type="other",title="Inspect imported question",source_key="other:synthetic",
        description="Check this exact queue item before completing it.",
    )
    merge=reviews.add_task(
        task_type="merge_suggestion",title="Legacy projection question",
        image_path=image,source_key="merge:synthetic",
        details={"rule_id":"legacy_projection","location":"sdxl_tags"},
    )
    reviews.save()
    settings=AppSettings(); settings.restore_last_dataset=False
    settings.check_dependencies_on_startup=False
    settings.check_updates_on_startup=False
    state=AppState(settings=settings,knowledge=tags,reviews=reviews)
    _prepare_capture_style()
    window=qt_test_scope.show(TagManagerWindow(
        settings=settings,state=state,genuinely_new_profile=False,
    ))
    window.resize(1920,1080)
    _navigate(window,"Review Center")
    page=window.review_page
    queue=page.tasks
    assert queue.path==reviews.path
    _choose_combo(page.health_filter,"")
    _wait(lambda:page.questions.topLevelItemCount()==2,qt_test_scope)
    assert page.recheck_button.parentWidget().objectName()=="retainedCommandSources"
    ribbon=window.command_bar.tabs
    review_tab=next(index for index in range(ribbon.count())
                    if ribbon.tabData(index)=="Review")
    QTest.mouseClick(ribbon,Qt.LeftButton,pos=ribbon.tabRect(review_tab).center())
    assert ribbon.tabData(ribbon.currentIndex())=="Review"
    qt_test_scope.settle(2)
    recheck_command,recheck_home=next((command,button)
        for command,button in window.command_bar._buttons
        if command.key=="review.recheck")
    assert recheck_command.source is page.recheck_button
    assert recheck_home.isVisible() and recheck_home.isEnabled()
    reload_command,reload_home=next((command,button)
        for command,button in window.command_bar._buttons
        if command.key=="review.reload")
    assert reload_command.source is page.reload_queue_button
    assert reload_home.isVisible() and reload_home.isEnabled()

    def choose_task(task_id):
        row=next(page.questions.topLevelItem(index)
                 for index in range(page.questions.topLevelItemCount())
                 if page.questions.topLevelItem(index).data(0,Qt.UserRole)==task_id)
        QTest.mouseClick(page.questions.viewport(),Qt.LeftButton,
                         pos=page.questions.visualItemRect(row).center())
        assert page.selected_task().id==task_id

    def inspect_failure(button,expected,stage):
        QTest.mouseClick(button,Qt.LeftButton)
        footer=window.statusBar().footer
        assert footer.notice.isVisible()
        assert expected in footer.details.toPlainText()
        assert footer.details_button.isVisible()
        QTest.mouseClick(footer.details_button,Qt.LeftButton)
        assert footer.details.isVisible()
        _capture(window,qt_test_scope,stage)
        QTest.mouseClick(footer.details_button,Qt.LeftButton)

    choose_task(other.id)
    assert page.other_done.isVisible() and page.other_done.text()=="Complete Question"
    assert "does not mark the image reviewed" in page.suggestion.text()
    assert "Queue Health" not in page.other_details.toPlainText()
    assert "{'category'" not in page.other_details.toPlainText()
    _capture(window,qt_test_scope,"01_other_question")
    append=queue._append_outcome
    def lost_acknowledgment(task):
        queue._append_outcome=append
        append(task)
        raise OSError("Synthetic queue read-back unavailable")
    queue._append_outcome=lost_acknowledgment
    inspect_failure(page.other_done,"status change could not be confirmed","02_other_failure")
    assert page.selected_task().id==other.id
    assert reload_home.isVisible() and reload_home.isEnabled()
    assert queue.tasks[other.id].status=="pending"
    assert ReviewTaskDatabase(reviews.path).tasks[other.id].status=="resolved"
    QTest.mouseClick(reload_home,Qt.LeftButton)
    assert not window.statusBar().footer.notice.isVisible()
    _choose_combo(page.status_filter,"resolved")
    choose_task(other.id)
    assert "Completed" in page.history.toPlainText()
    _choose_combo(page.status_filter,"pending")
    choose_task(merge.id)
    merge_done=next(button for button in page.merge_editor.findChildren(QPushButton)
                    if button.text()=="Complete Question")
    assert merge_done.isVisible()
    assert "does not change the image or caption" in page.suggestion.text()
    assert page.merge_location.text()=="SDXL Tags"
    _capture(window,qt_test_scope,"03_legacy_projection")
    def blocked_append(task):
        queue._append_outcome=append
        raise OSError("Synthetic queue storage unavailable")
    queue._append_outcome=blocked_append
    inspect_failure(merge_done,"completion was not confirmed","04_projection_failure")
    assert page.selected_task().id==merge.id
    assert queue.tasks[merge.id].status=="pending"
    assert ReviewTaskDatabase(reviews.path).tasks[merge.id].status=="pending"
    assert reload_home.isVisible() and reload_home.isEnabled()
    QTest.mouseClick(reload_home,Qt.LeftButton)
    assert window.statusBar().footer.notice.isVisible()
    choose_task(merge.id)
    _capture(window,qt_test_scope,"05_projection_retry")
    QTest.mouseClick(merge_done,Qt.LeftButton)
    assert not window.statusBar().footer.notice.isVisible()
    saved=ReviewTaskDatabase(reviews.path).tasks[merge.id]
    assert saved.status=="resolved"
    assert saved.details["resolution"]["decision"]=="projection_only_reviewed"
    assert record.sidecar_path.read_bytes()==original_sidecar
    assert tags.path.read_bytes()==original_rules
    _choose_combo(page.status_filter,"resolved")
    _wait(lambda:page.questions.topLevelItemCount()==2,qt_test_scope)
    choose_task(merge.id)
    history=page.history.toPlainText()
    assert "Completed this legacy training-projection question" in history
    assert "No image facts, training caption, or rule were changed" in history
    assert "Tag location: SDXL Tags" in history
    assert "Image Knowledge Tags: shirt, blue shirt" in history
    assert "Reviewed projection preview: blue shirt" in history
    assert "projection_only_reviewed" not in history
    assert "sdxl_tags" not in history
    _capture(window,qt_test_scope,"06_completed_history")

    QTest.mouseClick(page.history_reopen,Qt.LeftButton)
    _choose_combo(page.status_filter,"pending")
    choose_task(merge.id)
    reject=next(button for button in page.merge_editor.findChildren(QPushButton)
                if button.text()=="Reject Suggestion")
    assert reject.isVisible() and "only this suggestion" in reject.toolTip()
    _capture(window,qt_test_scope,"07_expert_reject")
    QTest.mouseClick(reject,Qt.LeftButton)
    rejected=ReviewTaskDatabase(reviews.path).tasks[merge.id]
    assert rejected.status=="resolved"
    assert rejected.details["resolution"]["decision"]=="complete_knowledge_retained"
    assert tags.path.read_bytes()==original_rules
    assert record.sidecar_path.read_bytes()==original_sidecar
    _choose_combo(page.status_filter,"resolved")
    choose_task(merge.id)
    assert "Rejected the concise projection suggestion" in page.history.toPlainText()

    QTest.mouseClick(page.history_reopen,Qt.LeftButton)
    _choose_combo(page.status_filter,"pending")
    choose_task(merge.id)
    disable=next(button for button in page.merge_editor.findChildren(QPushButton)
                 if button.text()=="Disable Rule…")
    assert disable.isVisible() and "every matching question" in disable.toolTip()

    def choose_rule_confirmation(choice):
        def respond():
            dialog=QApplication.activeModalWidget()
            assert isinstance(dialog,QMessageBox)
            assert "Disable this rule" in dialog.text()
            button=dialog.button(choice)
            assert button is not None and button.isVisible()
            QTest.mouseClick(button,Qt.LeftButton)
        QTimer.singleShot(0,respond)
        QTest.mouseClick(disable,Qt.LeftButton)

    choose_rule_confirmation(QMessageBox.No)
    assert TagDatabase(tags.path).merge_rules["legacy_projection"].enabled
    assert ReviewTaskDatabase(reviews.path).tasks[merge.id].status=="pending"
    _capture(window,qt_test_scope,"08_expert_cancel")
    choose_rule_confirmation(QMessageBox.Yes)
    _wait(lambda:page._scan_task is None,qt_test_scope)
    qt_test_scope.settle(4)
    _wait(lambda:not window.state.jobs.active()
          and not window.activity_queue_button.isEnabled(),qt_test_scope)
    assert not TagDatabase(tags.path).merge_rules["legacy_projection"].enabled, (
        page.header.status.text(),window.statusBar().footer.details.toPlainText(),
    )
    disabled=ReviewTaskDatabase(reviews.path).tasks[merge.id]
    assert disabled.status=="resolved"
    assert disabled.details["resolution"]["decision"]=="rule_disabled"
    assert record.sidecar_path.read_bytes()==original_sidecar
    _capture(window,qt_test_scope,"09_expert_rule_disabled")
    _choose_combo(page.status_filter,"resolved")
    choose_task(merge.id)
    assert "Disabled this cleanup rule" in page.history.toPlainText()
    assert "Manage the rule in Rules & Automation" in page.history.toPlainText()
    assert not page.history_reopen.isVisible()
    _capture(window,qt_test_scope,"10_expert_completed_history")


def test_pending_tag_failed_save_retry_and_completed_history(monkeypatch, tmp_path, qt_test_scope):
    from core import ReviewTaskDatabase, TagDatabase
    from core.app_state import AppState
    from core.review_safe_batch import ReviewTagDecisionBatchService
    from core.automation_rule_conversion import RulePairAdmission
    from core.settings import AppSettings
    from qt_app import knowledge_page, review_page
    from qt_app.components import window_status_footer
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    for name, relative in (("USER_DATA_DIR", "user"), ("DISCOVERED_TAGS_PATH", "discovered.json"),
                           ("PATTERNS_PATH", "patterns.json"), ("CATEGORIES_PATH", "categories.json")):
        monkeypatch.setattr(review_page, name, tmp_path / relative)
    for name, relative in (("USER_DATA_DIR", "user"), ("RELATIONSHIPS_PATH", "relationships.json"),
                           ("PATTERNS_PATH", "patterns.json"), ("CATEGORIES_PATH", "categories.json")):
        monkeypatch.setattr(knowledge_page, name, tmp_path / relative)
    admission=RulePairAdmission(tmp_path)
    tags = TagDatabase(tmp_path / "tags.json",rule_pair_admission=admission)
    tags.save()
    reviews = ReviewTaskDatabase(tmp_path / "reviews.json")
    task = reviews.add_task(
        task_type="new_tag", title="Review cobalt eyes", source_key="tag:cobalt eyes",
        details={"tag": "cobalt eyes", "seen_count": 1,
                 "suggestion": {"confidence": .98, "category": "appearance",
                                "reason": "Exact saved evidence"}},
    )
    reviews.save()
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    state = AppState(settings=settings, knowledge=tags, reviews=reviews)
    _prepare_capture_style()
    window = qt_test_scope.show(TagManagerWindow(
        settings=settings, state=state, genuinely_new_profile=False,
    ))
    window.resize(1920, 1080)
    _navigate(window, "Review Center")
    _wait(lambda: hasattr(window, "review_page"), qt_test_scope)
    page = window.review_page
    _wait(lambda: page.questions.topLevelItemCount() == 1, qt_test_scope)
    row = page.questions.topLevelItem(0)
    QTest.mouseClick(page.questions.viewport(), Qt.LeftButton,
                     pos=page.questions.visualItemRect(row).center())
    assert page.selected_task().id == task.id
    assert "No current local meaning suggestion" in page.suggestion.text()
    assert "Saved queue estimate: Appearance" in page.suggestion.text()
    assert "98% confidence" in page.suggestion.text()
    assert page.questions.topLevelItem(0).text(2) == "98%"
    assert page.selected_task().details["suggestion"]["confidence"] == .98
    QTest.mouseClick(page.reload_queue_button, Qt.LeftButton)
    assert page.selected_task().id == task.id
    assert page.questions.topLevelItem(0).text(2) == "98%"
    QTest.mouseClick(page.outcomes["keep"], Qt.LeftButton)
    _choose_combo(page.category, "appearance")
    assert page.category.currentData() == "appearance"
    assert page.tag_save_button.isVisible()
    _capture(window, qt_test_scope, "01_selected_decision")

    original_verify = ReviewTagDecisionBatchService._verify_saved
    monkeypatch.setattr(
        ReviewTagDecisionBatchService, "_verify_saved",
        staticmethod(lambda *_args: (_ for _ in ()).throw(OSError("synthetic read-back failure"))),
    )
    QTest.mouseClick(page.tag_save_button, Qt.LeftButton)
    footer = window_status_footer(window)
    _wait(lambda: page._scan_task is None and "not confirmed" in page.header.status.text(), qt_test_scope)
    failure_notice = footer.notice.toolTip()
    assert "Decision save needs review" in failure_notice
    assert "synthetic read-back failure" in failure_notice
    assert "Recovery record" in failure_notice
    assert footer.details_button.isVisible()
    QTest.mouseClick(footer.details_button, Qt.LeftButton)
    assert footer.details.isVisible()
    assert "Recovery record" in footer.details.toPlainText()
    assert ReviewTaskDatabase(reviews.path).tasks[task.id].status == "pending"
    assert TagDatabase(tags.path).find("cobalt eyes") is None
    recovery_records = list((tmp_path / "user" / "backups" / "review-decisions").glob("*/recovery.json"))
    assert len(recovery_records) == 1
    assert json.loads(recovery_records[0].read_text(encoding="utf-8"))["status"] == "recovered"
    assert page.selected_task().id == task.id
    assert "not confirmed" in page.header.status.text()
    assert page.outcomes["keep"].isChecked()
    assert page.category.currentData() == "appearance"
    _capture(window, qt_test_scope, "02_failed_save")
    QTest.mouseClick(footer.details_button, Qt.LeftButton)

    monkeypatch.setattr(ReviewTagDecisionBatchService, "_verify_saved", staticmethod(original_verify))
    QTest.mouseClick(page.tag_save_button, Qt.LeftButton)
    try:
        _wait(lambda: page._scan_task is None and
              ReviewTaskDatabase(reviews.path).tasks[task.id].status == "resolved", qt_test_scope)
    except AssertionError:
        raise AssertionError((page.header.status.text(), footer.notice.toolTip(),
                              ReviewTaskDatabase(reviews.path).tasks[task.id].status)) from None
    saved = TagDatabase(tags.path).find("cobalt eyes")
    assert page.tags.rule_pair_admission is admission
    assert window.state.knowledge.rule_pair_admission is admission
    assert saved is not None and saved.category == "appearance"
    assert "Saved 1 separate exact SDXL Tag decisions" in page.header.status.text()
    assert "Decision save needs review" not in window.statusBar().currentMessage()
    _capture(window, qt_test_scope, "03_saved_result")
    _choose_combo(page.status_filter, "resolved")
    assert page.health_filter.currentData() == ""
    _wait(lambda: page.questions.topLevelItemCount() == 1, qt_test_scope)
    row = page.questions.topLevelItem(0)
    QTest.mouseClick(page.questions.viewport(), Qt.LeftButton,
                     pos=page.questions.visualItemRect(row).center())
    assert page.selected_task().id == task.id
    assert "Saved decision:" in page.history.toPlainText()
    assert "Completed" in page.history.toPlainText()
    assert page.history_edit_tag.isVisible()
    assert not page.history_reopen.isVisible()
    saved_resolution = dict(page.selected_task().details["resolution"])
    _capture(window, qt_test_scope, "04_completed_history")
    corrected_meaning = "Blue eyes with a vivid cobalt hue."
    edit_phase = ["draft"]
    edit_errors = []
    deadline = time.monotonic() + 20
    edit_driver = qt_test_scope.own_timer(QTimer())
    edit_driver.setInterval(20)

    def edit_and_save():
        dialog = window.knowledge_page._active_tag_editor_dialog
        if dialog is None or not dialog.isVisible():
            return
        try:
            assert time.monotonic() < deadline, edit_phase[0]
            editor = window.knowledge_page
            buttons = dialog.findChild(QDialogButtonBox)
            assert buttons is not None
            if edit_phase[0] == "draft":
                assert "cobalt eyes" in dialog.windowTitle()
                assert editor.current_tag_id == saved.id
                assert editor.tag_notes.toPlainText() == ""
                _capture(window, qt_test_scope, "04a_edit_saved_tag")
                capture_dir = os.environ.get("COLLECTIGEN_REVIEW_JOURNEY_CAPTURE_DIR")
                if capture_dir:
                    assert dialog.grab().save(str(Path(capture_dir) / "04b_tag_details_dialog.png"))
                    import qt_visual_test as visual
                    assert not (issues:=visual.inspect(dialog)), issues
                editor.tag_notes.setFocus()
                QTest.keyClicks(editor.tag_notes, corrected_meaning)
                edit_phase[0] = "saving"
                save = next(button for button in buttons.findChildren(QPushButton)
                            if button.text() == "Save Tag")
                assert save.isVisible() and save.isEnabled()
                QTest.mouseClick(save, Qt.LeftButton)
            elif edit_phase[0] == "saving" and editor._tag_save_task is None:
                if TagDatabase(tags.path).tags[saved.id].notes != corrected_meaning:
                    return
                assert editor.current_tag_id == saved.id
                _capture(window, qt_test_scope, "04c_saved_tag_meaning")
                capture_dir = os.environ.get("COLLECTIGEN_REVIEW_JOURNEY_CAPTURE_DIR")
                if capture_dir:
                    assert dialog.grab().save(str(Path(capture_dir) / "04c_saved_tag_dialog.png"))
                    import qt_visual_test as visual
                    assert not (issues:=visual.inspect(dialog)), issues
                edit_phase[0] = "closing"
                close = buttons.button(QDialogButtonBox.Close)
                assert close.isVisible() and close.isEnabled()
                QTest.mouseClick(close, Qt.LeftButton)
        except BaseException as exc:
            edit_errors.append(f"{edit_phase[0]}: {type(exc).__name__}: {exc}")
            edit_driver.stop()
            dialog.reject()

    edit_driver.timeout.connect(edit_and_save)
    edit_driver.start()
    try:
        QTest.mouseClick(page.history_edit_tag, Qt.LeftButton)
    finally:
        edit_driver.stop()
    assert not edit_errors, "\n".join(edit_errors)
    assert edit_phase[0] == "closing"
    assert TagDatabase(tags.path).tags[saved.id].notes == corrected_meaning
    assert page.selected_task().id == task.id
    assert page.selected_task().details["resolution"] == saved_resolution
    _wait(lambda: not window.knowledge_page._category_refresh_pending, qt_test_scope)
    reopened = []
    def inspect_saved_meaning():
        dialog = window.knowledge_page._active_tag_editor_dialog
        try:
            assert dialog is not None and dialog.isVisible()
            assert window.knowledge_page.current_tag_id == saved.id
            assert window.knowledge_page.tag_notes.toPlainText() == corrected_meaning
            reopened.append(saved.id)
            _capture(window, qt_test_scope, "04d_reopened_saved_tag")
            capture_dir = os.environ.get("COLLECTIGEN_REVIEW_JOURNEY_CAPTURE_DIR")
            if capture_dir:
                assert dialog.grab().save(str(Path(capture_dir) / "04d_reopened_tag_dialog.png"))
                import qt_visual_test as visual
                assert not (issues:=visual.inspect(dialog)), issues
        finally:
            if dialog is not None:
                dialog.reject()
    QTimer.singleShot(50, inspect_saved_meaning)
    QTest.mouseClick(page.history_edit_tag, Qt.LeftButton)
    assert reopened == [saved.id]
    assert page.selected_task().details["resolution"] == saved_resolution
    _wait(lambda: not window.knowledge_page._category_refresh_pending, qt_test_scope)
    QTest.mouseClick(page.reload_queue_button, Qt.LeftButton)
    assert page.selected_task().id == task.id
    assert page.selected_task().status == "resolved"
    assert page.selected_task().details["resolution"] == saved_resolution
    opened_missing = []
    page.edit_tag_requested.connect(lambda stable_id, _parent: opened_missing.append(stable_id))
    assert saved_resolution["stable_id"] == saved.id
    assert saved.id in page.tags.tags
    page.tags.tags.pop(saved.id)
    assert saved.id not in page.tags.tags
    assert page.selected_task() is not None
    assert page.selected_task().task_type == "new_tag"
    assert page.selected_task().status == "resolved"
    page.edit_saved_tag()
    assert not opened_missing
    assert "Saved Tag unavailable" in footer.notice.toolTip()
    assert page.selected_task().status == "resolved"
    assert page.selected_task().details["resolution"] == saved_resolution


def test_expert_other_name_preflight_cancel_then_save(monkeypatch, tmp_path, qt_test_scope):
    from core import ReviewTaskDatabase, TagDatabase
    from core.automation_rule_conversion import RulePairAdmission
    from core.app_state import AppState
    from core.paths import DEFAULTS_DIR
    from core.settings import AppSettings
    from core.tag_alias_relationships import TagAliasRelationshipService
    from qt_app import knowledge_page, review_page
    from qt_app.main_window import TagManagerWindow
    from qt_app.tag_alias_preflight_dialog import TagAliasPreflightDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    for name, relative in (("USER_DATA_DIR", "user"), ("DISCOVERED_TAGS_PATH", "discovered.json"),
                           ("PATTERNS_PATH", "patterns.json"), ("CATEGORIES_PATH", "categories.json")):
        monkeypatch.setattr(review_page, name, tmp_path / relative)
    for name, relative in (("USER_DATA_DIR", "user"), ("RELATIONSHIPS_PATH", "relationships.json"),
                           ("PATTERNS_PATH", "patterns.json"), ("CATEGORIES_PATH", "categories.json")):
        monkeypatch.setattr(knowledge_page, name, tmp_path / relative)
    admission=RulePairAdmission(tmp_path)
    tags = TagDatabase(tmp_path / "tags.json",rule_pair_admission=admission)
    preferred = tags.add_known_tag("smile", category="expression")
    tags.save()
    reviews = ReviewTaskDatabase(tmp_path / "reviews.json")
    task = reviews.add_task(task_type="new_tag", title="Review grin", source_key="tag:grin",
                            details={"tag": "grin", "suggestion": {"confidence": .82,
                                    "category": "expression", "reason": "Saved exact evidence"}})
    reviews.save()
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    state = AppState(settings=settings, knowledge=tags, reviews=reviews)
    _prepare_capture_style()
    window = qt_test_scope.show(TagManagerWindow(
        settings=settings, state=state, genuinely_new_profile=False,
    ))
    window.resize(1920, 1080)
    _navigate(window, "Review Center")
    _wait(lambda: hasattr(window, "review_page") and
          window.review_page.questions.topLevelItemCount() == 1, qt_test_scope)
    page = window.review_page
    row = page.questions.topLevelItem(0)
    QTest.mouseClick(page.questions.viewport(), Qt.LeftButton,
                     pos=page.questions.visualItemRect(row).center())
    QTest.mouseClick(page.outcomes["existing"], Qt.LeftButton)
    assert page.existing_fields.isVisible()
    assert not page.tag_fields.isVisible()
    _choose_combo(page.existing, preferred.id)

    def submit_and_answer(confirm):
        seen = []
        timer = QTimer(window)
        timer.setInterval(5)

        def answer_dialog():
            for dialog in QApplication.topLevelWidgets():
                if isinstance(dialog, TagAliasPreflightDialog) and dialog.isVisible():
                    seen.append((dialog.table.topLevelItem(0).text(0),
                                 dialog.table.topLevelItem(0).text(1), dialog.plan.can_apply))
                    if confirm and os.environ.get("COLLECTIGEN_REVIEW_JOURNEY_CAPTURE_DIR"):
                        destination = Path(os.environ["COLLECTIGEN_REVIEW_JOURNEY_CAPTURE_DIR"])
                        destination.mkdir(parents=True, exist_ok=True)
                        assert dialog.grab().save(str(destination / "05_other_name_review.png"))
                    button = (dialog.continue_button if confirm else
                              next(button for button in dialog.findChildren(QPushButton)
                                   if button.text() == "Cancel"))
                    QTest.mouseClick(button, Qt.LeftButton)
                    timer.stop()
                    return

        timer.timeout.connect(answer_dialog)
        timer.start()
        QTest.mouseClick(page.tag_save_button, Qt.LeftButton)
        _wait(lambda: bool(seen) and page._scan_task is None, qt_test_scope)
        assert seen == [("grin", "smile", True)]

    submit_and_answer(False)
    assert ReviewTaskDatabase(reviews.path).tasks[task.id].status == "pending"
    assert TagDatabase(tags.path).find("grin") is None
    assert page.selected_task().id == task.id
    assert page.outcomes["existing"].isChecked()
    submit_and_answer(True)
    _wait(lambda: ReviewTaskDatabase(reviews.path).tasks[task.id].status == "resolved", qt_test_scope)
    saved = TagDatabase(tags.path)
    assert saved.find("grin").id == preferred.id
    assert page.tags.rule_pair_admission is admission
    assert window.state.knowledge.rule_pair_admission is admission
    assert ReviewTaskDatabase(reviews.path).tasks[task.id].details["resolution"]["decision"] == "use_existing"
    _capture(window, qt_test_scope, "06_other_name_saved")
    _choose_combo(page.status_filter, "resolved")
    row = page.questions.topLevelItem(0)
    QTest.mouseClick(page.questions.viewport(), Qt.LeftButton,
                     pos=page.questions.visualItemRect(row).center())
    assert page.history_edit_tag.isVisible()
    saved_resolution = dict(page.selected_task().details["resolution"])
    saved_alias_bytes = tags.path.read_bytes()
    corrected_meaning = "A broad, cheerful smile."
    edit_phase = ["draft"]
    edit_errors = []
    deadline = time.monotonic() + 20
    edit_driver = qt_test_scope.own_timer(QTimer())
    edit_driver.setInterval(20)

    def edit_other_name_target():
        dialog = window.knowledge_page._active_tag_editor_dialog
        if dialog is None or not dialog.isVisible():
            return
        try:
            assert time.monotonic() < deadline, edit_phase[0]
            editor = window.knowledge_page
            buttons = dialog.findChild(QDialogButtonBox)
            assert buttons is not None
            if edit_phase[0] == "draft":
                assert editor.current_tag_id == preferred.id
                assert editor.tag_notes.toPlainText() == ""
                _capture(window, qt_test_scope, "06a_other_name_tag_target")
                editor.tag_notes.setFocus()
                QTest.keyClicks(editor.tag_notes, "An unsaved draft.")
                discard = next(button for button in buttons.findChildren(QPushButton)
                               if button.text() == "Discard Tag Draft")
                assert discard.isVisible() and discard.isEnabled()
                edit_phase[0] = "discarded"
                QTest.mouseClick(discard, Qt.LeftButton)
            elif edit_phase[0] == "discarded":
                assert editor.current_tag_id == preferred.id
                assert editor.tag_notes.toPlainText() == ""
                assert tags.path.read_bytes() == saved_alias_bytes
                editor.tag_notes.setFocus()
                QTest.keyClicks(editor.tag_notes, corrected_meaning)
                save = next(button for button in buttons.findChildren(QPushButton)
                            if button.text() == "Save Tag")
                assert save.isVisible() and save.isEnabled()
                edit_phase[0] = "saving"
                QTest.mouseClick(save, Qt.LeftButton)
            elif edit_phase[0] == "saving" and editor._tag_save_task is None:
                if TagDatabase(tags.path).tags[preferred.id].notes != corrected_meaning:
                    return
                reloaded = TagDatabase(tags.path)
                TagAliasRelationshipService(
                    reloaded, default_path=DEFAULTS_DIR / "relationships.json",
                    user_path=tmp_path / "relationships.json",
                )
                assert reloaded.find("grin").id == preferred.id
                _capture(window, qt_test_scope, "06b_other_name_corrected")
                capture_dir = os.environ.get("COLLECTIGEN_REVIEW_JOURNEY_CAPTURE_DIR")
                if capture_dir:
                    assert dialog.grab().save(str(Path(capture_dir) / "06b_other_name_dialog.png"))
                    footer=dialog._window_status_footer
                    assert footer.context_summary.completeText()==(
                        "Tag Details • Tag saved. Full status in Details."
                    )
                    assert "Current: confirmed Image Knowledge" in footer.context_summary.toolTip()
                    QTest.mouseClick(footer.details_button,Qt.LeftButton)
                    assert editor.tag_save_status.isVisibleTo(footer)
                    assert dialog.grab().save(str(Path(capture_dir) / "06c_other_name_full_status.png"))
                    QTest.mouseClick(footer.details_button,Qt.LeftButton)
                edit_phase[0] = "closing"
                close = buttons.button(QDialogButtonBox.Close)
                assert close.isVisible() and close.isEnabled()
                QTest.mouseClick(close, Qt.LeftButton)
        except BaseException as exc:
            edit_errors.append(f"{edit_phase[0]}: {type(exc).__name__}: {exc}")
            edit_driver.stop()
            dialog.reject()

    edit_driver.timeout.connect(edit_other_name_target)
    edit_driver.start()
    try:
        QTest.mouseClick(page.history_edit_tag, Qt.LeftButton)
    finally:
        edit_driver.stop()
    assert not edit_errors, "\n".join(edit_errors)
    assert edit_phase[0] == "closing"
    assert TagDatabase(tags.path).tags[preferred.id].notes == corrected_meaning
    assert page.selected_task().id == task.id
    assert page.selected_task().details["resolution"] == saved_resolution
    _wait(lambda: (not window.knowledge_page._category_refresh_pending
                   and window.knowledge_page._category_refresh_task is None
                   and window.knowledge_page.knowledge_search.isEnabled()
                   and window.knowledge_page.workbench.isEnabled()), qt_test_scope)
    qt_test_scope.settle(3)
    reopened=[]; reopen_errors=[]
    reopen_deadline=time.monotonic()+15
    reopen_driver=qt_test_scope.own_timer(QTimer())
    reopen_driver.setInterval(20)

    def check_reopened_tag():
        dialog=window.knowledge_page._active_tag_editor_dialog
        if dialog is None or not dialog.isVisible():return
        try:
            assert time.monotonic()<reopen_deadline,"Tag Details did not settle after reopening"
            scroll=dialog.findChild(QScrollArea,"tagDetailsScroll")
            footer=getattr(dialog,"_window_status_footer",None)
            if (scroll is None or footer is None
                or not footer.context_summary.isVisible()
                or scroll.horizontalScrollBar().maximum()>0):
                return
            editor=window.knowledge_page
            assert editor.current_tag_id==preferred.id
            assert editor.tag_notes.toPlainText()==corrected_meaning
            reopened_tags=TagDatabase(tags.path)
            TagAliasRelationshipService(
                reopened_tags,default_path=DEFAULTS_DIR/"relationships.json",
                user_path=tmp_path/"relationships.json",
            )
            assert reopened_tags.find("grin").id==preferred.id
            reopened.append(True)
            capture_dir=os.environ.get("COLLECTIGEN_REVIEW_JOURNEY_CAPTURE_DIR")
            if capture_dir:
                assert dialog.grab().save(str(Path(capture_dir)/"06d_other_name_reopened.png"))
            reopen_driver.stop()
            QTest.mouseClick(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)
        except BaseException as exc:
            reopen_errors.append(f"{type(exc).__name__}: {exc}")
            reopen_driver.stop()
            dialog.reject()

    reopen_driver.timeout.connect(check_reopened_tag)
    reopen_driver.start()
    try:QTest.mouseClick(page.history_edit_tag,Qt.LeftButton)
    finally:reopen_driver.stop()
    assert not reopen_errors,"\n".join(reopen_errors)
    assert reopened
    assert page.selected_task().details["resolution"]==saved_resolution


def test_expert_shared_exact_decision_preview_cancel_then_save(monkeypatch, tmp_path, qt_test_scope):
    from core import ReviewTaskDatabase, TagDatabase
    from core.app_state import AppState
    from core.settings import AppSettings
    from qt_app import review_page
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    for name, relative in (("USER_DATA_DIR", "user"), ("DISCOVERED_TAGS_PATH", "discovered.json"),
                           ("PATTERNS_PATH", "patterns.json"), ("CATEGORIES_PATH", "categories.json")):
        monkeypatch.setattr(review_page, name, tmp_path / relative)
    tags = TagDatabase(tmp_path / "tags.json")
    tags.save()
    reviews = ReviewTaskDatabase(tmp_path / "reviews.json")
    names = ("cobalt eyes", "amber eyes")
    tasks = [reviews.add_task(task_type="new_tag", title=f"Review {name}", source_key=f"tag:{name}",
                              details={"tag": name, "suggestion": {"confidence": .78,
                                      "category": "appearance", "reason": "Saved exact evidence"}})
             for name in names]
    reviews.save()
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    state = AppState(settings=settings, knowledge=tags, reviews=reviews)
    _prepare_capture_style()
    window = qt_test_scope.show(TagManagerWindow(
        settings=settings, state=state, genuinely_new_profile=False,
    ))
    window.resize(1920, 1080)
    _navigate(window, "Review Center")
    _wait(lambda: hasattr(window, "review_page") and
          window.review_page.questions.topLevelItemCount() == 2, qt_test_scope)
    page = window.review_page
    for index in range(2):
        row = page.questions.topLevelItem(index)
        QTest.mouseClick(page.questions.viewport(), Qt.LeftButton,
                         Qt.ControlModifier if index else Qt.NoModifier,
                         page.questions.visualItemRect(row).center())
    assert {task.id for task in page.selected_tasks()} == {task.id for task in tasks}
    assert page.shared_apply_button.isVisible()
    assert page.shared_apply_button.text() == "Preview 2 Decisions…"
    assert not page.tag_save_button.isVisible()
    QTest.mouseClick(page.outcomes["keep"], Qt.LeftButton)
    _choose_combo(page.category, "appearance")
    _capture(window, qt_test_scope, "07_shared_selection")

    def submit_and_answer(confirm):
        seen = []
        timer = QTimer(window)
        timer.setInterval(5)

        def answer_dialog():
            for dialog in QApplication.topLevelWidgets():
                if isinstance(dialog, QMessageBox) and dialog.isVisible() and dialog.windowTitle() == "Preview Shared Decision":
                    seen.append((dialog.text(), dialog.informativeText(), dialog.detailedText()))
                    if confirm and os.environ.get("COLLECTIGEN_REVIEW_JOURNEY_CAPTURE_DIR"):
                        destination = Path(os.environ["COLLECTIGEN_REVIEW_JOURNEY_CAPTURE_DIR"])
                        destination.mkdir(parents=True, exist_ok=True)
                        assert dialog.grab().save(str(destination / "08_shared_preview.png"))
                    button = next(button for button in dialog.buttons()
                                  if button.text() == ("Apply to 2 Exact Tags" if confirm else "Cancel"))
                    QTest.mouseClick(button, Qt.LeftButton)
                    timer.stop()
                    return

        timer.timeout.connect(answer_dialog)
        timer.start()
        QTest.mouseClick(page.shared_apply_button, Qt.LeftButton)
        _wait(lambda: bool(seen) and page._scan_task is None, qt_test_scope)
        assert "2 exact SDXL Tags" in seen[0][0]
        assert "separate reviewed outcome" in seen[0][1]
        assert all(name in seen[0][2] for name in names)

    submit_and_answer(False)
    assert all(ReviewTaskDatabase(reviews.path).tasks[task.id].status == "pending" for task in tasks)
    assert all(TagDatabase(tags.path).find(name) is None for name in names)
    assert len(page.selected_tasks()) == 2
    row = page.questions.topLevelItem(1)
    QTest.mouseClick(page.questions.viewport(), Qt.LeftButton, Qt.ControlModifier,
                     page.questions.visualItemRect(row).center())
    assert len(page.selected_tasks()) == 1
    assert page.tag_save_button.isVisible() and not page.shared_apply_button.isVisible()
    QTest.mouseClick(page.questions.viewport(), Qt.LeftButton, Qt.ControlModifier,
                     page.questions.visualItemRect(row).center())
    assert len(page.selected_tasks()) == 2 and page.shared_apply_button.isVisible()
    _choose_combo(page.category, "appearance")
    submit_and_answer(True)
    _wait(lambda: all(ReviewTaskDatabase(reviews.path).tasks[task.id].status == "resolved"
                      for task in tasks), qt_test_scope)
    saved = TagDatabase(tags.path)
    assert all(saved.find(name) is not None for name in names)
    for task in tasks:
        resolution = ReviewTaskDatabase(reviews.path).tasks[task.id].details["resolution"]
        assert resolution["decision"] == "kept_as_knowledge"
        assert resolution["category"] == "appearance"
        assert resolution["scope"] == "exact_sdxl_tag"
    _capture(window, qt_test_scope, "09_shared_saved")
