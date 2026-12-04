from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock,patch

from core import AppSettings,RuleImpact,TagDatabase


def test_automatic_rule_preview_omits_rules_requiring_review(tmp_path):
    from core import ImageRecord
    from core.automation_rules import AutomationEngine
    from PySide6.QtGui import QImage
    image=tmp_path/"synthetic.png"
    fixture=QImage(16,16,QImage.Format_RGB32)
    fixture.fill(0)
    assert fixture.save(str(image))
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["shirt","blue","tree","green"]
    record.save_sidecar()
    sidecar=image.with_suffix(".tags.json")
    before=sidecar.read_bytes()
    engine=AutomationEngine({"merge_rules":[
        {"remove":["shirt","blue"],"replace":"blue shirt",
         "confidence":1,"requires_review":True,"intent":"training_projection"},
        {"remove":["tree","green"],"replace":"green tree",
         "confidence":.99,"requires_review":False,"intent":"training_projection"},
    ]})
    impact=engine.preview((image,),automatic_only=True)[0]
    assert impact.after==["shirt","blue","green tree"]
    assert len(impact.steps)==1
    assert "blue shirt" in engine.preview((image,))[0].after
    assert sidecar.read_bytes()==before


def test_default_confidence_filter_does_not_deny_retained_legacy_effects(monkeypatch,tmp_path):
    app,widget,_state=_widget(monkeypatch,tmp_path)
    try:
        image=tmp_path/"legacy.png"
        widget.open_scope((image,))
        widget._preview_ready(([RuleImpact(image,["blue","shirt"],["blue shirt"],
                                          ["Combine: blue, shirt"],.85)],[]))
        assert widget.results.topLevelItemCount()==0
        assert "1 with rule effects" in widget.result_summary.text()
        assert "Rule effects were found" in widget.empty.text()
        assert "Customize Filters" in widget.empty.text()
    finally:
        widget.close(); app.processEvents()


def test_goal_navigation_preserves_selected_scope_and_never_treats_empty_selection_as_new():
    from qt_app.dataset_page import DatasetPage
    from pathlib import Path
    selected=(Path("selected-a.png"),Path("selected-b.png"))
    fake=SimpleNamespace(selected_paths=Mock(return_value=selected),open_function=Mock(),
                         batch_mode="",window=lambda:SimpleNamespace())
    DatasetPage.review_training_caption_rules(fake)
    assert fake.open_function.call_args.args[1]["scope"]=="selected"
    with patch("qt_app.generation_workflow.open_generation_workspace") as launch:
        DatasetPage.plan_generation_from_selection(fake)
        launch.assert_called_once_with(fake,paths=selected)
        fake.selected_paths.return_value=()
        with patch("qt_app.dataset_page.QMessageBox.information") as notice:
            DatasetPage.plan_generation_from_selection(fake)
        assert launch.call_count==1
        notice.assert_called_once()
        DatasetPage.plan_new_generation(fake)
        assert launch.call_args.args==(fake,) and not launch.call_args.kwargs
    DatasetPage.review_training_caption_rules(fake)
    assert fake.open_function.call_args.args[1]["scope"]=="current_filter"


def test_selected_generation_refuses_a_pending_search_scope():
    from qt_app.dataset_page import DatasetPage
    fake=SimpleNamespace(selected_paths=Mock(return_value=("old.png",)))
    with patch.object(DatasetPage,"_dataset_search_results_ready",return_value=False), patch(
        "qt_app.generation_workflow.open_generation_workspace"
    ) as launch:
        DatasetPage.plan_generation_from_selection(fake)
    fake.selected_paths.assert_not_called()
    launch.assert_not_called()


def test_goal_controls_hold_pending_or_oversize_scope_but_keep_blank_generation_available(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QTabWidget
    from qt_app.dataset_page import DatasetPage
    app=QApplication.instance() or QApplication([])
    tabs=QTabWidget()
    fake=SimpleNamespace(plan_training_dataset_scope=Mock(),resume_training_dataset_draft=Mock(),
        open_training_section=Mock(),
        review_training_caption_rules=Mock(),plan_generation_from_selection=Mock(),plan_new_generation=Mock(),
        open_concept_groups=Mock(),add_selected_to_concept=Mock(),
        plan_training_scope_action=Mock(isEnabled=lambda:True),resume_training_plan_action=Mock(isEnabled=lambda:False),
        filtered=["a.png","b.png"],dataset=object(),batch_mode="",_dataset_search_task=None)
    DatasetPage._build_goal_workflow_pages(fake,tabs)
    try:
        DatasetPage._update_goal_scope_controls(fake,2,False)
        assert fake.generation_selection_button.isEnabled()
        assert "exactly 2" in fake.generation_goal_scope.text()
        fake._dataset_search_task=object()
        DatasetPage._update_goal_scope_controls(fake,2,False)
        assert not fake.generation_selection_button.isEnabled()
        assert not fake.training_plan_button.isEnabled()
        assert fake.generation_new_button.isEnabled()
        fake.generation_new_button.click()
        fake.plan_new_generation.assert_called_once()
        fake._dataset_search_task=None
        DatasetPage._update_goal_scope_controls(fake,101,False)
        assert not fake.generation_selection_button.isEnabled()
        assert "up to 100" in fake.generation_goal_scope.text()
    finally:
        tabs.close(); app.processEvents()


def _widget(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.training_caption_projection_widget import (
        TrainingCaptionProjectionWidget,
    )

    app=QApplication.instance() or QApplication([])
    knowledge=TagDatabase(tmp_path/"tags.json")
    state=SimpleNamespace(
        knowledge=knowledge,settings=AppSettings(),
        begin_long_operation=Mock(return_value=(True,"")),
        update_long_operation=Mock(),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(return_value=True),
    )
    widget=TrainingCaptionProjectionWidget(state)
    widget.show(); app.processEvents()
    return app,widget,state


def test_open_scope_is_frozen_deduplicated_and_does_not_start_work(
    monkeypatch,tmp_path,
):
    app,widget,_state=_widget(monkeypatch,tmp_path)
    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    widget.pool=Mock()
    exported=[]
    widget.export_requested.connect(exported.append)
    try:
        assert widget.open_scope(
            (first,first,second),label="current Dataset filter",
        )
        assert widget._paths==(first,second)
        assert widget._task is None
        widget.pool.start.assert_not_called()
        assert "2 images" in widget.scope_label.text()

        widget._request_export()
        assert exported==[(first,second)]
    finally:
        widget.close(); app.processEvents()


def test_exact_projection_focus_is_reversible_and_emits_only_frozen_scope(
    monkeypatch,tmp_path,
):
    app,widget,_state=_widget(monkeypatch,tmp_path)
    image=tmp_path/"one.png"
    requested=[]
    widget.projection_exclusion_requested.connect(requested.append)
    try:
        assert widget.open_scope(
            (image,),label="exact source-correction handoff",
            focus={
                "image":str(image),"value":"red hair","excluded":False,
                "available":True,"contextual":True,
                "detail":"Confirmed fact remains unchanged.",
            },
        )
        assert not widget.focus_group.isHidden()
        assert "red hair" in widget.focus_value.text()
        assert widget.focus_action.text()=="Omit from Future Training"
        assert widget.return_button.text()=="Back to Ingest"
        assert not widget.export_button.isEnabled()

        widget.focus_action.click()
        assert len(requested)==1
        assert requested[0]["image"]==str(image)
        assert requested[0]["value"]=="red hair"
        assert requested[0]["exclude"] is True

        widget.update_projection_exclusion(
            excluded=True,detail="Saved and verified.",
        )
        assert widget.focus_action.text()=="Include in Future Training Again"
        assert "Saved and verified" in widget.focus_detail.text()

        widget.clear_contextual_scope()
        assert widget._paths==()
        assert widget.focus_group.isHidden()
        assert widget.return_button.text()=="Back to Dataset"
        assert widget.edit_button.isEnabled()
        assert "contextual Ingest" not in widget.export_button.toolTip()
    finally:
        widget.close(); app.processEvents()


def test_preview_shutdown_cancels_and_reports_the_safe_boundary(
    monkeypatch,tmp_path,
):
    app,widget,state=_widget(monkeypatch,tmp_path)
    image=tmp_path/"one.png"
    widget.pool=Mock()
    finished=[]
    widget.background_work_finished.connect(lambda:finished.append(True))
    try:
        widget.open_scope((image,),label="selected Dataset image")
        widget.preview_projections()
        task=widget._task
        assert task is not None
        widget.pool.start.assert_called_once_with(task)
        state.begin_long_operation.assert_called_once()

        assert widget.request_background_shutdown()
        assert task.is_cancelled()
        state.request_long_operation_cancel.assert_called_once_with("dataset")

        task.signals.cancelled.emit()
        app.processEvents()
        assert widget._task is None
        assert finished
        state.finish_long_operation.assert_called_once_with("dataset")
        assert "No Image Knowledge" in widget.status.text()
    finally:
        widget.close(); app.processEvents()


def test_authority_refresh_discards_a_completed_rule_effect_snapshot(
    monkeypatch,tmp_path,
):
    app,widget,_state=_widget(monkeypatch,tmp_path)
    image=tmp_path/"one.png"
    try:
        widget.open_scope((image,),label="selected Dataset image")
        widget._impacts=[object()]
        widget._preview_run=True

        widget.invalidate_after_authority_refresh((image,))

        assert widget._paths==(image,)
        assert widget._impacts==[]
        assert not widget._preview_run
        assert "discarded" in widget.status.text()
        assert widget.export_button.isEnabled()

        widget.invalidate_after_authority_refresh(())
        assert widget._paths==()
        assert not widget.export_button.isEnabled()
        assert "scope changed" in widget.status.text()
    finally:
        widget.close(); app.processEvents()


def test_authority_refresh_discards_a_racing_preview_completion(
    monkeypatch,tmp_path,
):
    app,widget,_state=_widget(monkeypatch,tmp_path)
    image=tmp_path/"one.png"
    impact=RuleImpact(
        image,["shirt","blue shirt"],["blue shirt"],
        ["Merge: shirt, blue shirt → blue shirt"],.99,
    )
    widget.pool=Mock()
    try:
        widget.open_scope((image,),label="selected Dataset image")
        widget.preview_projections()
        task=widget._task

        widget.invalidate_after_authority_refresh((image,))
        task.signals.complete.emit(([impact],[]))
        app.processEvents()

        assert widget._task is None
        assert widget._impacts==[]
        assert not widget._preview_run
        assert "discarded" in widget.status.text()
    finally:
        widget.close(); app.processEvents()


def test_explicit_preview_keeps_partial_read_errors_and_writes_nothing(
    monkeypatch,tmp_path,
):
    app,widget,state=_widget(monkeypatch,tmp_path)
    import qt_app.training_caption_projection_widget as projection_module

    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    impact=RuleImpact(
        first,["shirt","blue shirt"],["blue shirt"],
        ["Merge: shirt, blue shirt → blue shirt"],.99,
    )
    engine=Mock()
    engine.preview.side_effect=lambda paths,**kwargs: (
        [impact] if tuple(paths)==(first,) else
        (_ for _ in ()).throw(OSError("synthetic unreadable record"))
    )
    monkeypatch.setattr(
        projection_module,"active_automation_engine",lambda _knowledge:engine,
    )
    state.knowledge.save=Mock()
    widget.pool=Mock()
    widget.pool.start.side_effect=lambda task:task.run()
    try:
        widget.open_scope((first,second),label="current Dataset filter")
        widget.preview_projections()
        app.processEvents()

        assert widget._task is None
        assert widget._impacts==[impact]
        assert widget._errors==[(str(second),"synthetic unreadable record")]
        assert widget.results.topLevelItemCount()==1
        assert "1 of 2 images checked" in widget.result_summary.text()
        assert "1 read problems" in widget.result_summary.text()
        assert widget.result_tabs.isTabVisible(1)
        assert widget.errors_tree.topLevelItemCount()==1
        assert widget.errors_tree.topLevelItem(0).text(0)==second.name
        assert "synthetic unreadable record" in widget.error_detail.toPlainText()
        assert widget.preview_button.text()=="Retry Preview"
        assert "Complete confirmed Image Knowledge" in widget.detail.toPlainText()
        state.knowledge.save.assert_not_called()
        state.finish_long_operation.assert_called_once_with("dataset")
    finally:
        widget.close(); app.processEvents()


def test_read_problem_correction_and_retry_keep_the_original_scope(monkeypatch,tmp_path):
    app,widget,state=_widget(monkeypatch,tmp_path)
    import qt_app.training_caption_projection_widget as projection_module
    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    attempts=[]
    failed=[True]
    engine=Mock()
    def preview(paths,**kwargs):
        assert kwargs=={"automatic_only":True}
        attempts.append(tuple(paths))
        if tuple(paths)==(second,) and failed[0]:
            raise OSError("Restore access to this synthetic record")
        return []
    engine.preview.side_effect=preview
    monkeypatch.setattr(projection_module,"active_automation_engine",lambda _knowledge:engine)
    widget.pool=Mock()
    widget.pool.start.side_effect=lambda task:task.run()
    edited=[]
    widget.edit_image_data.connect(edited.append)
    try:
        widget.open_scope((first,second),label="two selected images")
        widget.preview_button.click(); app.processEvents()
        assert widget.result_tabs.currentWidget() is widget.problems_page
        widget.error_edit_button.click()
        assert edited==[str(second)]
        assert widget._paths==(first,second)
        failed[0]=False
        widget.preview_button.click(); app.processEvents()
        assert attempts==[(first,),(second,),(first,),(second,)]
        assert widget._paths==(first,second)
        assert widget._errors==[]
        assert not widget.result_tabs.isTabVisible(1)
        assert "2 of 2 images checked" in widget.result_summary.text()
        assert widget.preview_button.text()=="Preview Automatic Rule Effects"
        assert "Retry" not in widget.status.text()
        assert state.finish_long_operation.call_count==2
    finally:
        widget.close(); app.processEvents()


def test_read_problems_are_bounded_and_contextual_ingest_cannot_edit_dataset(monkeypatch,tmp_path):
    app,widget,_state=_widget(monkeypatch,tmp_path)
    paths=tuple(tmp_path/f"image-{index:03}.png" for index in range(205))
    try:
        widget.open_scope(paths,focus={"contextual":True,"image":str(paths[0]),"value":"shirt"})
        widget._errors=[(str(path),"Synthetic read problem") for path in paths]
        widget._preview_run=True
        widget._render()
        assert widget.errors_tree.topLevelItemCount()==100
        assert not widget.error_edit_button.isEnabled()
        widget.error_next_button.click(); widget.error_next_button.click()
        assert widget.errors_tree.topLevelItemCount()==5
        assert widget.errors_tree.topLevelItem(0).text(0)==paths[200].name
        assert "201–205 of 205" in widget.error_page_label.text()
        assert not widget.error_next_button.isEnabled()
    finally:
        widget.close(); app.processEvents()


def test_preview_setup_failure_has_inspectable_details_and_retry(monkeypatch,tmp_path):
    app,widget,_state=_widget(monkeypatch,tmp_path)
    import qt_app.training_caption_projection_widget as projection_module
    def fail(_knowledge):
        raise RuntimeError("Synthetic Rules authority is unavailable")
    monkeypatch.setattr(projection_module,"active_automation_engine",fail)
    widget.pool=Mock()
    widget.pool.start.side_effect=lambda task:task.run()
    image=tmp_path/"first.png"
    try:
        widget.open_scope((image,))
        widget.preview_button.click(); app.processEvents()
        assert widget._task is None
        assert widget.result_tabs.currentWidget() is widget.problems_page
        assert "Synthetic Rules authority is unavailable" in widget.error_detail.toPlainText()
        assert not widget.error_edit_button.isEnabled()
        assert widget.preview_button.text()=="Retry Preview"
        assert widget._paths==(image,)
    finally:
        widget.close(); app.processEvents()


def test_dataset_rejects_a_stale_saved_projection_scope_without_broadening(
    tmp_path,
):
    from qt_app.dataset_page import DatasetPage

    current=tmp_path/"current.png"; stale=tmp_path/"stale.png"
    projection=Mock()
    projection.has_active_background_work.return_value=False
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[current]),
        state=SimpleNamespace(
            dataset=SimpleNamespace(writable_images=[current]),
        ),
        filtered=[current],selected_paths=Mock(return_value=[current]),
        workflow_tabs=Mock(),image_identity_correction=Mock(),
        training_caption_projection=projection,
        _training_projection_return_widget=None,
    )
    with patch("qt_app.dataset_page.QMessageBox.information") as notice:
        assert not DatasetPage.open_function(
            fake,"dataset.training_captions.preview",
            {"paths":[str(stale)],"scope_label":"saved selection"},
        )

    projection.open_scope.assert_not_called()
    notice.assert_called_once()


def test_dataset_selected_and_empty_writable_scopes_are_not_broadened(tmp_path):
    from qt_app.dataset_page import DatasetPage

    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    projection=Mock()
    projection.has_active_background_work.return_value=False
    browse=object(); tabs=Mock(); tabs.currentWidget.return_value=browse
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[first,second]),
        state=SimpleNamespace(dataset=SimpleNamespace(writable_images=[])),
        filtered=[first,second],selected_paths=Mock(return_value=[second]),
        workflow_tabs=tabs,image_identity_correction=Mock(),
        training_caption_projection=projection,
        _training_projection_return_widget=None,
    )

    assert DatasetPage.open_function(
        fake,"dataset.training_captions.preview",{"scope":"selected"},
    )
    projection.open_scope.assert_called_with(
        (second,),label="explicitly selected Dataset images",
    )
    projection.reset_mock()

    assert DatasetPage.open_function(
        fake,"dataset.training_captions.preview",{"scope":"current_library"},
    )
    projection.open_scope.assert_called_once_with(
        (),label="current writable Dataset library",
    )


def test_dataset_rejects_unknown_projection_scope_instead_of_using_filter(
    tmp_path,
):
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"one.png"
    projection=Mock()
    projection.has_active_background_work.return_value=False
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[image]),
        state=SimpleNamespace(dataset=SimpleNamespace(writable_images=[image])),
        filtered=[image],selected_paths=Mock(return_value=[image]),
        workflow_tabs=Mock(),image_identity_correction=Mock(),
        training_caption_projection=projection,
        _training_projection_return_widget=None,
    )
    with patch("qt_app.dataset_page.QMessageBox.information") as notice:
        assert not DatasetPage.open_function(
            fake,"dataset.training_captions.preview",{"scope":"everything"},
        )

    projection.open_scope.assert_not_called()
    notice.assert_called_once()


def test_dataset_rejects_stale_selected_scope_and_preserves_return_origin(
    tmp_path,
):
    from qt_app.dataset_page import DatasetPage

    current=tmp_path/"current.png"; stale=tmp_path/"stale.png"
    projection=Mock()
    projection.has_active_background_work.return_value=False
    browse=object(); tabs=Mock(); tabs.currentWidget.return_value=browse
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[current]),
        state=SimpleNamespace(dataset=SimpleNamespace(writable_images=[current])),
        filtered=[current],selected_paths=Mock(return_value=[stale]),
        workflow_tabs=tabs,image_identity_correction=Mock(),
        training_caption_projection=projection,
        _training_projection_return_widget=None,
    )
    with patch("qt_app.dataset_page.QMessageBox.information") as notice:
        assert not DatasetPage.open_function(
            fake,"dataset.training_captions.preview",{"scope":"selected"},
        )
    projection.open_scope.assert_not_called()
    notice.assert_called_once()

    fake.selected_paths.return_value=[current]
    assert DatasetPage.open_function(
        fake,"dataset.training_captions.preview",{"scope":"selected"},
    )
    assert fake._training_projection_return_widget is browse
    tabs.currentWidget.return_value=projection
    assert DatasetPage.open_function(
        fake,"dataset.training_captions.preview",{"scope":"current_filter"},
    )
    assert fake._training_projection_return_widget is browse


def test_training_projection_return_restores_the_originating_dataset_tab():
    from qt_app.dataset_page import DatasetPage

    browse=object(); training=object(); correction=object()
    tabs=Mock()
    fake=SimpleNamespace(
        _training_projection_return_widget=browse,
        workflow_tabs=tabs,training_caption_projection=training,
        image_identity_correction=correction,
    )

    DatasetPage._return_from_training_projection(fake)

    tabs.setCurrentWidget.assert_called_once_with(browse)
    assert fake._training_projection_return_widget is None


def test_contextual_projection_return_clears_scope_and_resumes_ingest():
    from qt_app.dataset_page import DatasetPage

    browse=object(); correction=object()
    training=SimpleNamespace(clear_contextual_scope=Mock())
    tabs=Mock()
    returned=SimpleNamespace(emit=Mock())
    scope={"image":"incoming.png","value":"red hair"}
    fake=SimpleNamespace(
        _training_projection_return_widget=browse,
        _projection_exclusion_return_scope=scope,
        _projection_exclusion_scope={"image":"incoming.png"},
        _projection_exclusion_guard=Mock(),
        workflow_tabs=tabs,training_caption_projection=training,
        image_identity_correction=correction,
        ingest_source_correction_return_requested=returned,
    )

    DatasetPage._return_from_training_projection(fake)

    training.clear_contextual_scope.assert_called_once_with()
    returned.emit.assert_called_once_with(scope)
    assert fake._projection_exclusion_scope=={}
    assert fake._projection_exclusion_guard is None
    tabs.setCurrentWidget.assert_called_once_with(browse)


def test_contextual_projection_navigation_abandons_consumed_ingest_authority():
    from qt_app.dataset_page import DatasetPage

    training=SimpleNamespace(clear_contextual_scope=Mock())
    fake=SimpleNamespace(
        _projection_exclusion_return_scope={"image":"incoming.png"},
        _projection_exclusion_scope={"image":"incoming.png"},
        _projection_exclusion_guard=Mock(),
        training_caption_projection=training,
    )

    assert DatasetPage.abandon_contextual_projection_handoff(fake)

    assert fake._projection_exclusion_return_scope is None
    assert fake._projection_exclusion_scope=={}
    assert fake._projection_exclusion_guard is None
    training.clear_contextual_scope.assert_called_once_with()
    assert not DatasetPage.abandon_contextual_projection_handoff(fake)


def test_exact_derived_results_preserve_unrelated_preview_and_frozen_scope(monkeypatch,tmp_path):
    app,widget,_=_widget(monkeypatch,tmp_path)
    first=tmp_path/'first.png'; second=tmp_path/'second.png'; other=tmp_path/'other.png'
    try:
        widget.open_scope((first,second))
        snapshot=[object()]; widget._impacts=snapshot; widget._preview_run=True
        widget.derived_results_changed(())
        widget.derived_results_changed((other,))
        assert widget._impacts is snapshot and widget._preview_run
        widget.derived_results_changed((first,))
        assert widget._paths==(first,second)
        assert widget._impacts==[] and not widget._preview_run
    finally:
        widget.close();app.processEvents()
