from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def review_page(monkeypatch,tmp_path,qt_test_scope):
    from core import ReviewTaskDatabase,TagDatabase
    import qt_app.review_page as module

    for name,relative in (("USER_DATA_DIR","user"),("DISCOVERED_TAGS_PATH","discovered.json"),
                          ("PATTERNS_PATH","patterns.json"),("CATEGORIES_PATH","categories.json")):
        monkeypatch.setattr(module,name,tmp_path/relative)
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json"); reviews.save()
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,dataset=SimpleNamespace(root=None,images=[]),
        settings=SimpleNamespace(),events=SimpleNamespace(publish=Mock()),
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    page=module.ReviewCenterPage(state)
    yield page
    page.close(); qt_test_scope.settle()


def _add_question(page,title,**kwargs):
    return page.tasks.add_task(task_type="image_question",title=title,source_key=title,**kwargs)


def _pending_choices(page,choice="exclude",target_id="",shared=False):
    from core.review_safe_batch import review_tag_selection_fingerprint
    tasks=[page.tasks.add_task(task_type="new_tag",title=name,source_key=name,
                              details={"tag":name}) for name in ("cobalt eyes","azure eyes")[:2 if shared else 1]]
    page.tasks.save(); page.refresh(select_id=tasks[0].id)
    if shared:
        for index in range(page.questions.topLevelItemCount()):
            page.questions.topLevelItem(index).setSelected(True)
    page.outcomes[choice].setChecked(True)
    page.category.setCurrentIndex(page.category.findData("appearance"))
    if target_id:
        page.existing.setCurrentIndex(page.existing.findData(target_id))
    request=SimpleNamespace(
        task_fingerprints={task.id:review_tag_selection_fingerprint(task) for task in tasks},
        choice=choice,category_id="appearance",target_id=target_id,
    )
    page._pending_tag_choices=page._remember_tag_choices(request)
    return tasks


@pytest.mark.parametrize("shared",[False,True])
def test_failed_save_retains_exact_pending_exclusion_and_category(review_page,monkeypatch,shared):
    from qt_app.review_page import QMessageBox
    page=review_page
    tasks=_pending_choices(page,shared=shared)
    monkeypatch.setattr(QMessageBox,"critical",lambda *_:None)
    # A restored file has a new token, which legitimately rebuilds the editor.
    page.tasks.save()
    page.shared_decision_failed("synthetic rollback",shared=shared)
    assert {task.id for task in page.selected_tasks()}=={task.id for task in tasks}
    assert page.outcomes["exclude"].isChecked()
    assert page.category.currentData()=="appearance"
    assert "choices are retained" in page.header.status.text()
    assert page._pending_tag_choices is None


def test_failed_save_retains_known_tag_but_retry_runs_fresh_preflight(review_page,monkeypatch):
    from qt_app.review_page import QMessageBox
    page=review_page
    target=page.tags.add_known_tag("blue eyes",category="appearance"); page.tags.save()
    _pending_choices(page,choice="existing",target_id=target.id)
    monkeypatch.setattr(QMessageBox,"critical",lambda *_:None)
    page.shared_decision_failed("synthetic rollback")
    assert page.outcomes["existing"].isChecked()
    assert page.selected_existing_tag().id==target.id
    preflight=Mock(); monkeypatch.setattr(page,"_start_alias_preflight",preflight)
    page.save_tag()
    assert preflight.call_count==1
    assert preflight.call_args.args[0][0].target_id==target.id


@pytest.mark.parametrize("missing",[False,True])
def test_failed_save_requires_reselection_of_changed_category(review_page,monkeypatch,missing):
    from qt_app.review_page import QMessageBox
    page=review_page; _pending_choices(page)
    if missing:
        del page.categories.categories["appearance"]
        page.categories.disabled_default_ids.add("appearance")
    else:
        page.categories.categories["appearance"].description="Changed meaning"
        page.categories.categories["appearance"].source="user"
    page.categories.save_user()
    monkeypatch.setattr(QMessageBox,"critical",lambda *_:None)
    warning=Mock(); monkeypatch.setattr(QMessageBox,"warning",warning)
    page.shared_decision_failed("synthetic rollback")
    assert page.category.currentIndex()==-1
    assert "Select it again" in page.header.status.text()
    page.save_tag()
    assert warning.call_args.args[1]=="Choose a current category"


@pytest.mark.parametrize("missing",[False,True])
def test_failed_save_requires_reselection_of_missing_known_tag(review_page,monkeypatch,missing):
    from qt_app.review_page import QMessageBox
    page=review_page
    target=page.tags.add_known_tag("blue eyes",category="appearance"); page.tags.save()
    page.tags.add_known_tag("other eyes",category="appearance"); page.tags.save()
    _pending_choices(page,choice="existing",target_id=target.id)
    if missing:
        del page.tags.tags[target.id]
    else:
        page.tags.tags[target.id].category="expression"
    page.tags.save()
    monkeypatch.setattr(QMessageBox,"critical",lambda *_:None)
    warning=Mock(); monkeypatch.setattr(QMessageBox,"warning",warning)
    page.shared_decision_failed("synthetic rollback")
    assert page.outcomes["existing"].isChecked()
    assert page.selected_existing_tag() is None
    assert page.selected_task() is not None
    page.save_tag()
    assert warning.call_args.args[1]=="Choose a known SDXL Tag"


@pytest.mark.parametrize("changed",["question","selection","reload"])
def test_failed_save_does_not_restore_choices_after_authority_or_selection_change(review_page,monkeypatch,changed):
    from qt_app.review_page import QMessageBox
    page=review_page; tasks=_pending_choices(page,shared=True)
    monkeypatch.setattr(QMessageBox,"critical",lambda *_:None)
    restore=Mock(wraps=page._restore_tag_choices)
    monkeypatch.setattr(page,"_restore_tag_choices",restore)
    if changed=="question":
        page.tasks.tasks[tasks[0].id].status="resolved"; page.tasks.save()
    elif changed=="selection":
        page.questions.topLevelItem(1).setSelected(False)
    else:
        monkeypatch.setattr(page,"_reload_tag_decision_state",Mock(side_effect=OSError("unreadable")))
    page.shared_decision_failed("synthetic rollback")
    assert "choices are retained" not in page.header.status.text()
    assert page._pending_tag_choices is None
    if changed=="reload":
        restore.assert_not_called()


def test_reload_preserves_exact_multi_selection_and_unfinished_answer(review_page):
    page=review_page
    for name in ("blue eyes","green eyes","brown hair"):
        page.tasks.add_task(task_type="new_tag",title=name,source_key=name,details={"tag":name})
    page.tasks.save(); page.refresh()
    page.questions.setCurrentItem(page.questions.topLevelItem(1))
    page.questions.topLevelItem(2).setSelected(True)
    chosen={task.id for task in page.selected_tasks()}
    page.outcomes["exclude"].setChecked(True)
    page.category.setCurrentIndex(page.category.findData("expression"))
    _add_question(page,"A newly arrived unrelated question")
    page.tasks.save()
    page.reload_queue_button.click()
    assert {task.id for task in page.selected_tasks()}==chosen
    assert page.outcomes["exclude"].isChecked()
    assert page.category.currentData()=="expression"
    # A changed selected proposal invalidates the previously displayed answer.
    task=page.selected_tasks()[0]
    task.description="The saved source has changed"
    page.tasks.save(); page.reload_queue_button.click()
    assert page.outcomes["keep"].isChecked()


def test_explicit_question_handoff_finds_later_page_and_clear_selection_clears_editor(review_page):
    page=review_page; page.queue_page_size=2
    tasks=[_add_question(page,f"Question {index}") for index in range(5)]
    page.tasks.save(); page.refresh(select_id=tasks[-1].id)
    assert page.queue_page==2
    assert page.selected_task().id==tasks[-1].id
    page.questions.clearSelection()
    assert page.selected_task() is None
    assert page.editor.currentWidget() is page.empty_editor
    assert page.empty_editor.title_label.text()=="Select a question"


def test_deselecting_current_row_keeps_remaining_selected_question(review_page):
    page=review_page
    first=_add_question(page,"First question"); _add_question(page,"Second question")
    page.tasks.save(); page.refresh()
    page.questions.setCurrentItem(page.questions.topLevelItem(1))
    page.questions.topLevelItem(0).setSelected(True)
    page.questions.topLevelItem(1).setSelected(False)
    assert page.selected_task().id==first.id
    assert page.current_task_id==first.id


def test_reload_follows_selected_question_when_new_arrivals_shift_its_page(review_page):
    page=review_page; page.queue_page_size=2
    _add_question(page,"Question 1"); target=_add_question(page,"Question 2")
    _add_question(page,"Question 3")
    page.tasks.save(); page.refresh(select_id=target.id)
    assert page.queue_page==0
    _add_question(page,"A new first question"); page.tasks.save()
    page.reload_queue_button.click()
    assert page.queue_page==1
    assert page.selected_task().id==target.id


def test_removed_selected_question_clears_stale_editor_on_reload(review_page):
    page=review_page
    task=_add_question(page,"Removed question")
    page.tasks.save(); page.refresh()
    assert page.selected_task().id==task.id
    page.tasks.tasks.clear(); page.tasks.save(); page.reload_queue_button.click()
    assert page.selected_task() is None
    assert page.current_task_id==""
    assert page.editor.currentWidget() is page.empty_editor
    assert page.empty_editor.title_label.text()=="No pending knowledge questions"


def test_noise_dismissal_retains_meaningful_questions_and_can_restore(review_page,monkeypatch):
    from qt_app.review_page import QMessageBox
    page=review_page
    meaningful=_add_question(page,"Inspect image evidence")
    noise=page.tasks.add_task(task_type="new_tag",title="Caption fragment",source_key="noise",
        details={"tag":"This sentence came from a caption and is not a tag."})
    page.tasks.save(); page.refresh(); page.clear_queue_filters()
    monkeypatch.setattr("qt_app.review_page.QMessageBox.question",lambda *_:QMessageBox.Yes)
    page.bulk_dispose_noise()
    assert page.tasks.tasks[meaningful.id].status=="pending"
    assert page.tasks.tasks[noise.id].status=="ignored"
    page.status_filter.setCurrentIndex(page.status_filter.findData("ignored"))
    page.set_status("pending")
    page.tasks.load()
    assert page.tasks.tasks[noise.id].status=="pending"


def test_filter_recovery_preserves_status_and_distinguishes_empty_queue(review_page):
    page=review_page
    assert page.empty_editor.title_label.text()=="No pending knowledge questions"
    assert page.empty_choose_libraries.isHidden()
    assert page.queue_column.isHidden()
    assert page.status_filter.isHidden() and page.kind_filter.isHidden()
    assert page.queue_freshness.isHidden()
    task=_add_question(page,"Saved history"); task.status="resolved"
    page.tasks.save(); page.status_filter.setCurrentIndex(page.status_filter.findData("resolved"))
    assert not page.queue_column.isHidden()
    assert not page.status_filter.isHidden() and not page.kind_filter.isHidden()
    assert not page.queue_freshness.isHidden()
    page.queue_search.setText("No matching text"); page.reset_queue_page()
    assert page.empty_editor.title_label.text()=="No matching questions"
    assert page.empty_choose_libraries.isHidden()
    assert not page.queue_column.isHidden()
    page.clear_filters.click()
    assert page.status_filter.currentData()=="resolved"
    assert page.selected_task().id==task.id
    assert not page._search_timer.isActive()
    page.tasks.tasks.clear(); page.tasks.save(); page.refresh()
    assert page.queue_column.isHidden()
    assert page.empty_editor.title_label.text()=="No completed questions"


def test_questions_outside_library_scope_show_scope_recovery_without_empty_filters(review_page):
    page=review_page
    choose=Mock()
    page.choose_libraries_requested.connect(choose)
    _add_question(page,"Other library",image_path="synthetic/other.png",
                  details={"library_id":"other-library"})
    page.tasks.save(); page.refresh()
    assert page.queue_column.isHidden()
    assert page.empty_editor.title_label.text()=="No questions in included libraries"
    assert "Choose which libraries" in page.empty_editor.text()
    assert not page.empty_choose_libraries.isHidden()
    page.empty_choose_libraries.click()
    choose.assert_called_once_with()
    page.state.dataset.scope_library_ids=("other-library",)
    page.refresh(reload=False)
    assert not page.queue_column.isHidden()
    assert page.empty_choose_libraries.isHidden()
    assert page.selected_task() is not None


@pytest.mark.parametrize("status",["ignored","resolved"])
def test_history_is_not_dismissed_by_noise_cleanup_or_shortcut(review_page,monkeypatch,status):
    page=review_page
    task=page.tasks.add_task(task_type="new_tag",title="Caption fragment",source_key="noise",
        details={"tag":"This sentence came from a caption and is not a tag."})
    task.status=status; task.details["queue_health"]={"category":"caption_fragment"}
    page.tasks.save(); page.health_filter.setCurrentIndex(0)
    page.status_filter.setCurrentIndex(page.status_filter.findData(status))
    before=task.to_dict()
    prompt=Mock(); monkeypatch.setattr("qt_app.review_page.QMessageBox.question",prompt)
    assert page.dispose_noise.isHidden()
    page.bulk_dispose_noise(); page.set_status("ignored")
    assert task.to_dict()==before
    prompt.assert_not_called()
    page.tasks.load(); assert page.tasks.tasks[task.id].to_dict()==before


@pytest.mark.parametrize("raw",[None,"unknown",float("nan"),float("inf"),-0.1,1.2])
def test_missing_or_invalid_confidence_is_unavailable_in_queue_and_details(review_page,raw):
    page=review_page
    task=_add_question(page,"Evidence without a usable estimate",details={"confidence":raw})
    page._queue_health_counts=None; page.refresh(reload=False,select_id=task.id)
    assert page.questions.currentItem().text(2)=="No estimate"
    assert "No evidence confidence estimate" in page.image_question_source.text()


def test_reject_failure_preserves_question_and_reports_recovery(review_page,monkeypatch):
    page=review_page
    task=_add_question(page,"Proposed fact",details={"action":"add_sdxl_tags","values":["blue eyes"]})
    page.tasks.save(); page.refresh()
    messages=[]
    monkeypatch.setattr("qt_app.review_page.QMessageBox.critical",lambda *args:messages.append(args))
    monkeypatch.setattr(page.tasks,"_append_outcome",Mock(side_effect=OSError("storage unavailable")))
    # save() established the event-stream form; inject failure at its writer.
    page.reject_image_question()
    assert page.selected_task().id==task.id
    assert page.selected_task().status=="pending"
    assert "resolution" not in page.selected_task().details
    assert messages and "question remains open" in messages[-1][2]
    page.state.events.publish.assert_not_called()


def test_related_image_uses_available_fallback_and_reports_missing(review_page,monkeypatch,tmp_path):
    page=review_page; fallback=tmp_path/"available.png"; fallback.write_bytes(b"synthetic")
    task=_add_question(page,"Moved image",image_path=str(tmp_path/"missing.png"),details={"example_paths":[str(fallback)]})
    # Avoid decoding this intentionally non-image fixture; exercise only dispatch.
    monkeypatch.setattr(page,"selected_task",lambda:task)
    opened=Mock(); message=Mock()
    monkeypatch.setattr("qt_app.review_page.QDesktopServices.openUrl",opened)
    monkeypatch.setattr("qt_app.review_page.QMessageBox.information",message)
    page.show_image(); assert Path(opened.call_args.args[0].toLocalFile())==fallback
    task.details["example_paths"]=[]; opened.reset_mock()
    page.show_image(); opened.assert_not_called(); message.assert_called_once()


def test_busy_queue_disables_reload_and_filter_reset(review_page):
    page=review_page
    assert page.set_scan_busy(True,"safe_preview")
    assert not page.clear_filters.isEnabled()
    assert not page.reload_queue_button.isEnabled()
    page.set_scan_busy(False)
    assert page.reload_queue_button.isEnabled()


def test_review_preview_decode_bounds_large_source(tmp_path):
    from PySide6.QtGui import QImage
    from qt_app.review_page import ReviewCenterPage

    source=tmp_path/"large.png"
    image=QImage(5000,100,QImage.Format_RGB32)
    image.fill(0xFF304050)
    assert image.save(str(source))

    decoded=ReviewCenterPage._decode_preview_image(source,max_dimension=1024)

    assert not decoded.isNull()
    assert decoded.width()==1024
    assert decoded.height()==20


def test_review_empty_quality_filter_and_completed_confidence(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import ReviewTaskDatabase,TagDatabase
    import qt_app.review_page as review_module

    monkeypatch.setattr(review_module,"USER_DATA_DIR",tmp_path/"user")
    monkeypatch.setattr(review_module,"DISCOVERED_TAGS_PATH",tmp_path/"discovered.json")
    monkeypatch.setattr(review_module,"PATTERNS_PATH",tmp_path/"patterns.json")
    monkeypatch.setattr(review_module,"CATEGORIES_PATH",tmp_path/"categories.json")
    knowledge=TagDatabase(tmp_path/"tags.json"); knowledge.save()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    reviews.add_task(
        task_type="new_tag",title="This sentence came from a caption and is not a tag.",
        source_key="noise:caption",
        details={"tag":"This sentence came from a caption and is not a tag."},
    )
    low=reviews.add_task(
        task_type="image_question",title="Low confidence evidence",
        source_key="completed:low",details={"confidence":0.32},
    )
    low.status="resolved"
    unestimated=reviews.add_task(
        task_type="image_question",title="Evidence without an estimate",
        source_key="completed:no-estimate",
    )
    unestimated.status="resolved"
    reviews.save()
    state=SimpleNamespace(
        knowledge=knowledge,reviews=reviews,
        dataset=SimpleNamespace(root=None,images=[]),settings=SimpleNamespace(),
        events=SimpleNamespace(publish=Mock()),
        begin_long_operation=Mock(return_value=(True,"")),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(),update_long_operation=Mock(),
    )
    app=QApplication.instance() or QApplication([])
    page=review_module.ReviewCenterPage(state)
    try:
        assert page.health_filter.currentData()=="meaningful"
        assert page.questions.topLevelItemCount()==0
        assert "All Queue Quality" in page.empty_editor.text()
        page.health_filter.setCurrentIndex(page.health_filter.findData(""))
        assert page.questions.topLevelItemCount()==1
        page.status_filter.setCurrentIndex(page.status_filter.findData("resolved"))
        items={
            page.questions.topLevelItem(index).text(1):page.questions.topLevelItem(index)
            for index in range(page.questions.topLevelItemCount())
        }
        assert items["Low confidence evidence"].text(2)=="32%"
        assert items["Evidence without an estimate"].text(2)=="No estimate"
        assert all(item.toolTip(0)=="Reviewed question" for item in items.values())
        assert "Saved evidence confidence" in items["Low confidence evidence"].toolTip(2)
    finally:
        page.close(); app.processEvents()


def test_successful_image_write_reports_queue_outcome_recovery_failure(
    monkeypatch,tmp_path,
):
    from qt_app.review_page import ReviewCenterPage

    image=tmp_path/"image.png"
    events=SimpleNamespace(publish=Mock())
    messages=[]
    monkeypatch.setattr(
        "qt_app.review_page.QMessageBox.critical",
        lambda _parent,title,message:messages.append((title,message)),
    )
    page=SimpleNamespace(
        _pending_image_decision=(
            "task-1",image,
            {"action":"assign_character","values":["character-id"]},
        ),
        _scan_task=object(),set_scan_busy=Mock(),
        tasks=SimpleNamespace(
            save_status=Mock(side_effect=OSError("queue unavailable")),
        ),
        state=SimpleNamespace(events=events),
    )

    ReviewCenterPage.image_decision_complete(page,True)

    assert page._pending_image_decision is None
    assert page._scan_task is None
    page.set_scan_busy.assert_called_once_with(False)
    events.publish.assert_called_once_with(
        "image_data_changed",image=str(image),
    )
    assert messages and messages[0][0]==(
        "Image changed; Review outcome needs recovery"
    )
    assert "question remains open" in messages[0][1]


def test_preview_cancellation_removes_queued_worker_before_releasing_it():
    from qt_app.review_page import ReviewCenterPage

    task=Mock()
    pool=SimpleNamespace(tryTake=Mock(return_value=True))
    page=SimpleNamespace(
        _current_image_task=task,_current_image_generation=2,pool=pool,
    )

    ReviewCenterPage._cancel_current_image_request(page)

    task.cancel.assert_called_once_with()
    pool.tryTake.assert_called_once_with(task)
    assert page._current_image_task is None
    assert page._current_image_generation==3


def test_main_window_waits_for_review_write_before_closing():
    from qt_app.main_window import TagManagerWindow

    review=SimpleNamespace(
        has_active_background_work=Mock(return_value=True),
        request_background_shutdown=Mock(return_value=True),
        background_work_finished=Mock(),
    )
    status=Mock(); event=Mock()
    window=SimpleNamespace(
        review_page=review,_close_after_review=False,
        statusBar=Mock(return_value=status),close=Mock(),
    )

    TagManagerWindow.closeEvent(window,event)

    review.request_background_shutdown.assert_called_once_with()
    review.background_work_finished.connect.assert_called_once_with(window.close)
    status.showMessage.assert_called_once()
    event.ignore.assert_called_once_with()
