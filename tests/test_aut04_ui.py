from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,call


def test_dataset_applies_exact_derived_refresh_without_losing_page(tmp_path):
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"image.png"
    page=SimpleNamespace(
        _readiness_cache={image:("old","state")},
        _inspection_detail_cache={image:"old detail"},
        _refresh_cached_workflow_state=Mock(),
        apply_filters=Mock(),
        header=SimpleNamespace(set_status=Mock()),
        dataset=SimpleNamespace(images=(image,tmp_path/"unrelated.png")),
        training_caption_projection=Mock(),
    )

    DatasetPage.derived_results_changed(
        page,(str(image),),scope="images",cause="Image Knowledge changed",
    )

    assert image not in page._readiness_cache
    assert image not in page._inspection_detail_cache
    page.training_caption_projection.derived_results_changed.assert_called_once_with((image,),scope="images")
    page._refresh_cached_workflow_state.assert_called_once_with(image)
    page.apply_filters.assert_called_once_with(preserve_page=True)
    assert page.header.set_status.call_args.args[0]==(
        "Current results for 1 image refreshed because image knowledge changed."
    )


def test_dataset_broad_derived_refresh_defers_workflow_rebuild(tmp_path):
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"image.png"
    page=SimpleNamespace(
        _readiness_cache={image:("old","state")},
        _inspection_detail_cache={image:"old detail"},
        _refresh_cached_workflow_state=Mock(),
        apply_filters=Mock(),
        header=SimpleNamespace(set_status=Mock()),
        dataset=None,
    )

    DatasetPage.derived_results_changed(
        page,scope="all",cause="System Knowledge or Automation rules changed",
    )

    assert page._readiness_cache=={}
    assert page._inspection_detail_cache=={}
    page._refresh_cached_workflow_state.assert_not_called()
    page.apply_filters.assert_called_once_with(preserve_page=True)
    assert "system knowledge or automation rules changed" in (
        page.header.set_status.call_args.args[0]
    )


def test_shell_publishes_completed_derived_refresh_to_dataset_and_dashboard(tmp_path):
    from qt_app.main_window import TagManagerWindow

    summary=SimpleNamespace()
    status_bar=SimpleNamespace(showMessage=Mock())
    page=SimpleNamespace(derived_results_changed=Mock(),header=SimpleNamespace(set_status=Mock()))
    shell=SimpleNamespace(
        state=SimpleNamespace(dataset=SimpleNamespace(summary=summary,roots=(tmp_path,))),
        dataset_page=page,
        _show_summary=Mock(),
        statusBar=lambda:status_bar,
    )

    TagManagerWindow._derived_refresh_changed(shell,{
        "state":"complete","scope":"images","images":("one.png",),
        "cause":"Image Knowledge changed","refreshed":1,"reused":2,
        "skipped":0,
    })

    page.derived_results_changed.assert_called_once_with(
        ("one.png",),scope="images",cause="Image Knowledge changed",
    )
    shell._show_summary.assert_called_once_with(summary,checking=False)
    message=status_bar.showMessage.call_args.args[0]
    assert "1 updated" in message
    assert "2 already current" in message
    assert "because image knowledge changed" in message


def test_shell_publishes_completed_exact_derived_refresh_to_ingest(tmp_path):
    from qt_app.main_window import TagManagerWindow

    status_bar=SimpleNamespace(showMessage=Mock())
    dataset=SimpleNamespace(
        derived_results_changed=Mock(),header=SimpleNamespace(set_status=Mock()),
    )
    ingest=SimpleNamespace(derived_results_changed=Mock())
    shell=SimpleNamespace(
        state=SimpleNamespace(dataset=SimpleNamespace(summary=None,roots=(tmp_path,))),
        dataset_page=dataset,ingest_page=ingest,
        _show_summary=Mock(),statusBar=lambda:status_bar,
    )

    TagManagerWindow._derived_refresh_changed(shell,{
        "state":"complete","scope":"images","images":("one.png",),
        "cause":"Reviewed System Knowledge dependencies changed",
    })

    expected=("one.png",)
    dataset.derived_results_changed.assert_called_once_with(
        expected,scope="images",cause="Reviewed System Knowledge dependencies changed",
    )
    ingest.derived_results_changed.assert_called_once_with(
        expected,scope="images",cause="Reviewed System Knowledge dependencies changed",
    )


def test_scoped_knowledge_change_refreshes_presentations_without_workflow_reset():
    from qt_app.main_window import TagManagerWindow

    dataset=SimpleNamespace(
        categories=Mock(),refresh_system_knowledge=Mock(),
    )
    ingest=SimpleNamespace(
        categories=Mock(),refresh_system_knowledge=Mock(),
    )
    window=SimpleNamespace(
        state=SimpleNamespace(knowledge=Mock()),
        content_safety=SimpleNamespace(categories=Mock()),
        dataset_page=dataset,ingest_page=ingest,
        automation_page=SimpleNamespace(refresh=Mock()),
        _update_recommended=Mock(),
    )

    TagManagerWindow.knowledge_data_changed(
        window,invalidate_ratings=False,preserve_workflow=True,
    )

    window.state.knowledge.load.assert_not_called()
    dataset.categories.load.assert_called_once_with()
    ingest.categories.load.assert_called_once_with()
    dataset.refresh_system_knowledge.assert_called_once_with(
        preserve_workflow=True,
    )
    ingest.refresh_system_knowledge.assert_called_once_with(
        preserve_workflow=True,
    )
    window.automation_page.refresh.assert_called_once_with()


def test_ingest_exact_derived_refresh_keeps_unrelated_large_cache():
    from qt_app.ingest_page import IngestPage

    paths=tuple(Path(f"synthetic-{index}.png") for index in range(10_000))
    changed=paths[123]
    unrelated=Path("unrelated.png")
    page=SimpleNamespace(
        images=paths,
        _state_cache={path:("cached",) for path in (*paths,unrelated)},
        _trusted_workflow_paths=set((*paths,unrelated)),
        _state_scan_paths=(),_state_scan_task=None,
        _state_scan_restart_paths=set(),_state_scan_restart_requested=False,
        render_page=Mock(),_start_state_scan=Mock(),
    )

    IngestPage.derived_results_changed(
        page,(str(changed),),scope="images",
        cause="Reviewed System Knowledge dependencies changed",
    )

    assert changed not in page._state_cache
    assert changed not in page._trusted_workflow_paths
    assert unrelated in page._state_cache
    assert unrelated in page._trusted_workflow_paths
    assert len(page._state_cache)==10_000
    page._start_state_scan.assert_called_once_with([changed])


def test_shell_reports_failed_derived_refresh_without_blocking(tmp_path):
    from qt_app.main_window import TagManagerWindow

    status_bar=SimpleNamespace(showMessage=Mock())
    page=SimpleNamespace(header=SimpleNamespace(set_status=Mock()))
    shell=SimpleNamespace(
        state=SimpleNamespace(dataset=SimpleNamespace()),
        dataset_page=page,
        statusBar=lambda:status_bar,
    )

    TagManagerWindow._derived_refresh_changed(shell,{
        "state":"failed","message":"Synthetic cache failure",
    })

    assert "Use Recheck" in page.header.set_status.call_args.args[0]
    assert "Synthetic cache failure" in status_bar.showMessage.call_args.args[0]


def test_shell_explains_deferred_refresh_without_publishing_partial_results():
    from qt_app.main_window import TagManagerWindow

    status_bar=SimpleNamespace(showMessage=Mock())
    page=SimpleNamespace(
        derived_results_changed=Mock(),header=SimpleNamespace(set_status=Mock()),
    )
    review_page=SimpleNamespace(derived_review_changed=Mock())
    shell=SimpleNamespace(
        state=SimpleNamespace(dataset=SimpleNamespace()),
        dataset_page=page,review_page=review_page,
        statusBar=lambda:status_bar,
    )
    message=(
        "Automatic refresh yielded to Classifying selected image data and "
        "will resume after that visible operation finishes."
    )

    TagManagerWindow._derived_refresh_changed(shell,{
        "state":"deferred","message":message,
    })

    page.derived_results_changed.assert_not_called()
    review_page.derived_review_changed.assert_not_called()
    page.header.set_status.assert_called_once_with(message)
    status_bar.showMessage.assert_called_once_with(message,10000)


def test_visible_work_owns_shared_activity_until_derived_resume(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QLabel,QProgressBar,QPushButton
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    status_bar=SimpleNamespace(
        showMessage=Mock(),currentMessage=lambda:"",clearMessage=Mock(),
    )
    dataset_page=SimpleNamespace(
        derived_results_changed=Mock(),header=SimpleNamespace(set_status=Mock()),
    )
    shell=SimpleNamespace(
        state=SimpleNamespace(
            dataset=SimpleNamespace(summary=None,roots=()),
        ),
        dataset_page=dataset_page,statusBar=lambda:status_bar,
        _pending_content_safety_paths=[],_content_safety_task=None,
        _scan_worker=object(),_scan_phase_label="Auditing selected library",
        _long_operation_events={},_long_operation_timings={},
        _displayed_long_operation_owner="",
        _long_operation_cancel_pending_owner="",
        activity_label=QLabel(),progress=QProgressBar(),
        scan_cancel_button=QPushButton(),gallery_context=(4,"selected.png"),
    )
    yielded=(
        "Automatic refresh yielded to Auditing selected library and will "
        "resume after that visible operation finishes."
    )

    TagManagerWindow._derived_refresh_changed(shell,{
        "state":"deferred","message":yielded,
    })
    TagManagerWindow._show_long_operation(
        shell,True,"library","Auditing selected library",8,20,
        "Checking image-record checkpoints",
    )
    app.processEvents()

    assert shell._displayed_long_operation_owner=="library"
    assert shell.activity_label.text().startswith("Active task • Auditing selected library")
    assert shell.progress.maximum()==20 and shell.progress.value()==8
    assert not shell.scan_cancel_button.isHidden()
    assert shell.scan_cancel_button.text()=="Cancel Safely"

    TagManagerWindow._show_long_operation(
        shell,False,"library","Auditing selected library",0,0,"",
    )
    TagManagerWindow._derived_refresh_changed(shell,{
        "state":"complete","scope":"images","images":("selected.png",),
        "cause":"Image Knowledge changed","refreshed":1,
    })
    app.processEvents()

    assert shell._displayed_long_operation_owner==""
    assert shell.scan_cancel_button.isHidden()
    dataset_page.derived_results_changed.assert_called_once_with(
        ("selected.png",),scope="images",cause="Image Knowledge changed",
    )
    assert shell.gallery_context==(4,"selected.png")


def test_shell_marks_partial_derived_refresh_for_recheck(tmp_path):
    from qt_app.main_window import TagManagerWindow

    status_bar=SimpleNamespace(showMessage=Mock())
    page=SimpleNamespace(
        derived_results_changed=Mock(),header=SimpleNamespace(set_status=Mock()),
    )
    shell=SimpleNamespace(
        state=SimpleNamespace(dataset=SimpleNamespace()),
        dataset_page=page,
        statusBar=lambda:status_bar,
    )

    TagManagerWindow._derived_refresh_changed(shell,{
        "state":"complete","scope":"images","images":(),
        "cause":"Image Knowledge changed","failed":1,
    })

    assert "1 problem" in page.header.set_status.call_args.args[0]
    assert "Use Recheck" in page.header.set_status.call_args.args[0]
    assert "1 need Recheck" in status_bar.showMessage.call_args.args[0]


def test_shell_refreshes_review_queue_before_dashboard_recommendation(tmp_path):
    from qt_app.main_window import TagManagerWindow

    order=[]
    review_page=SimpleNamespace(
        derived_review_changed=Mock(side_effect=lambda _details:order.append("review")),
    )
    dataset_page=SimpleNamespace(
        derived_results_changed=Mock(),header=SimpleNamespace(set_status=Mock()),
    )
    status_bar=SimpleNamespace(showMessage=Mock())
    shell=SimpleNamespace(
        state=SimpleNamespace(
            dataset=SimpleNamespace(summary=SimpleNamespace(),roots=(tmp_path,)),
        ),
        review_page=review_page,dataset_page=dataset_page,
        refresh_review_count=Mock(side_effect=lambda:order.append("count")),
        _show_summary=Mock(side_effect=lambda *_args,**_kwargs:order.append("dashboard")),
        statusBar=lambda:status_bar,
    )
    details={
        "state":"complete","scope":"images","images":("one.png",),
        "cause":"Image Knowledge changed","review_created":2,
    }

    TagManagerWindow._derived_refresh_changed(shell,details)

    review_page.derived_review_changed.assert_called_once_with(details)
    assert order==["review","count","dashboard"]
    assert "2 new Review question(s)" in status_bar.showMessage.call_args.args[0]


def test_relationship_save_publishes_complete_exact_dependency_payload():
    from qt_app.knowledge_page import KnowledgePage

    events=SimpleNamespace(publish=Mock())
    page=SimpleNamespace(
        _tag_view_cache="stale",state=SimpleNamespace(events=events),
        data_changed=SimpleNamespace(emit=Mock()),refresh_tags=Mock(),
        _refresh_review_views=Mock(),_refresh_tag_composition=Mock(),
        content_sensitivity_changed=SimpleNamespace(emit=Mock()),
    )

    KnowledgePage._routine_change_saved(page,{
        "kind":"tag_relationships","tag_ids":("tag-a","tag-b"),
        "relationship_ids":("relationship-a",),
    })

    events.publish.assert_called_once_with(
        "knowledge_changed",dependency_kind="relationship",complete=True,
        tag_ids=("tag-a","tag-b"),relationship_ids=("relationship-a",),
    )
    page.data_changed.emit.assert_not_called()
    page.refresh_tags.assert_not_called()
    page._refresh_tag_composition.assert_called_once_with()


def test_complete_knowledge_change_uses_scoped_presentation_notification():
    from qt_app.knowledge_page import KnowledgePage

    events=SimpleNamespace(publish=Mock())
    dependency={
        "dependency_kind":"tag_policy","complete":True,
        "tag_ids":("tag-a",),
    }
    page=SimpleNamespace(
        _tag_view_cache="stale",state=SimpleNamespace(events=events),
        data_changed=SimpleNamespace(emit=Mock()),
        scoped_data_changed=SimpleNamespace(emit=Mock()),
        _queue_category_workspace_refresh=Mock(),
    )

    KnowledgePage._changed(page,defer_workspace=True,**dependency)

    events.publish.assert_called_once_with("knowledge_changed",**dependency)
    page.scoped_data_changed.emit.assert_called_once_with(dependency)
    page.data_changed.emit.assert_not_called()
    page._queue_category_workspace_refresh.assert_called_once_with()


def test_caption_order_save_publishes_persistent_projection_follow_up(tmp_path):
    from core import DownstreamUpdateStore,OrderImpact
    from qt_app.knowledge_page import KnowledgePage

    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    events=SimpleNamespace(publish=Mock())
    page=SimpleNamespace(
        _tag_view_cache="stale",state=SimpleNamespace(events=events),
        downstream_updates=store,
        downstream_updates_changed=SimpleNamespace(emit=Mock()),
        data_changed=SimpleNamespace(emit=Mock()),refresh_tags=Mock(),
        _refresh_review_views=Mock(),_reload_modifier_roles=Mock(),
    )
    impact=OrderImpact(
        changed_categories=("appearance",),
        affected_tag_ids=("tag-blue","tag-red"),affected_tags=2,
        affected_image_paths=(str(tmp_path/"one.png"),),
        captions_may_be_stale=True,metadata_may_be_stale=True,
    )

    KnowledgePage._routine_change_saved(page,{
        "kind":"caption_order","impact":impact,
    })

    notice=store.load_projection()
    assert notice.active
    assert notice.affected_tag_ids==("tag-blue","tag-red")
    assert notice.changed_category_ids==("appearance",)
    assert notice.cached_affected_image_count==1
    assert notice.pending_targets==("captions","metadata")
    events.publish.assert_called_once_with("knowledge_changed")
    page.downstream_updates_changed.emit.assert_called_once_with()


def test_category_membership_save_publishes_projection_only_for_exact_tag_scope(
    tmp_path,
):
    from core import DownstreamUpdateStore,OrderImpact
    from qt_app.knowledge_page import KnowledgePage

    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    page=SimpleNamespace(
        _tag_view_cache="stale",
        state=SimpleNamespace(events=SimpleNamespace(publish=Mock())),
        downstream_updates=store,
        downstream_updates_changed=SimpleNamespace(emit=Mock()),
        data_changed=SimpleNamespace(emit=Mock()),refresh_tags=Mock(),
        content_sensitivity_changed=SimpleNamespace(emit=Mock()),
        _refresh_review_views=Mock(),_reload_modifier_roles=Mock(),
    )
    impact=OrderImpact(
        changed_tags=("tag-blue",),affected_tag_ids=("tag-blue",),
        affected_image_paths=(str(tmp_path/"one.png"),),
        captions_may_be_stale=True,metadata_may_be_stale=True,
    )

    KnowledgePage._routine_change_saved(page,{
        "kind":"tag_membership","tag_ids":("tag-blue",),
        "sensitivity_tag_ids":(),"impact":impact,
    })

    notice=store.load_projection()
    assert notice.affected_tag_ids==("tag-blue",)
    assert notice.change_labels==("Saved SDXL Tag category change",)
    page.downstream_updates_changed.emit.assert_called_once_with()

    empty=OrderImpact(
        changed_categories=("empty",),captions_may_be_stale=True,
        metadata_may_be_stale=True,
    )
    KnowledgePage._routine_change_saved(page,{
        "kind":"category_structure","category_ids":("empty",),
        "sensitivity_tag_ids":(),"impact":empty,
    })
    assert store.load_projection()==notice
    page.downstream_updates_changed.emit.assert_called_once_with()


def test_completed_library_member_publishes_changed_paths_for_derived_refresh(
    tmp_path,
):
    from core.events import EventBus
    from qt_app.main_window import TagManagerWindow

    image=tmp_path/"changed.png"
    events=EventBus(); published=[]
    events.subscribe(
        "library_data_changed",lambda **payload:published.append(payload),
    )
    profile=SimpleNamespace(stable_id="library-a")
    manager=SimpleNamespace(changed_images={image})
    dataset=SimpleNamespace(
        set_library_availability=Mock(),manager=Mock(return_value=manager),
    )
    shell=SimpleNamespace(
        _library_refresh_current=profile,
        _library_refresh_kind="library",
        _library_refresh_paths_by_id={},
        state=SimpleNamespace(dataset=dataset,events=events),
    )

    TagManagerWindow._library_member_complete(shell,SimpleNamespace())

    dataset.set_library_availability.assert_called_once_with(
        "library-a","current",
    )
    assert published==[{
        "library_id":"library-a","images":(str(image),),
    }]


def test_category_dependency_save_requests_exact_member_refresh():
    from qt_app.knowledge_page import KnowledgePage

    events=SimpleNamespace(publish=Mock())
    page=SimpleNamespace(
        _tag_view_cache="stale",state=SimpleNamespace(events=events),
        data_changed=SimpleNamespace(emit=Mock()),refresh_tags=Mock(),
        _refresh_review_views=Mock(),_refresh_tag_composition=Mock(),
        _set_tag_save_status=Mock(),_reload_modifier_roles=Mock(),
        content_sensitivity_changed=SimpleNamespace(emit=Mock()),
    )

    KnowledgePage._routine_change_saved(page,{
        "kind":"category_details","category_ids":("appearance",),
        "tag_ids":("blue-eyes","green-eyes"),
        "relationship_ids":("category-base-a",),
    })

    assert events.publish.call_args_list==[
        call(
            "category_details_changed",category_ids=("appearance",),
        ),
        call(
            "knowledge_changed",dependency_kind="relationship",complete=True,
            tag_ids=("blue-eyes","green-eyes"),
            relationship_ids=("category-base-a",),
        ),
    ]
    page.data_changed.emit.assert_not_called()
    page._refresh_tag_composition.assert_called_once_with()

    events.publish.reset_mock()
    KnowledgePage._routine_change_saved(page,{
        "kind":"category_details","category_ids":("appearance",),
        "tag_ids":(),
        "relationship_ids":(),
    })
    events.publish.assert_called_once_with(
        "category_details_changed",category_ids=("appearance",),
    )

    events.publish.reset_mock()
    KnowledgePage._routine_change_saved(page,{
        "kind":"category_details","category_ids":("appearance",),
        "tag_ids":("blue-eyes",),"relationship_ids":(),
    })
    assert events.publish.call_args_list==[
        call("category_details_changed",category_ids=("appearance",)),
        call(
            "knowledge_changed",dependency_kind="tag_policy",complete=True,
            tag_ids=("blue-eyes",),relationship_ids=(),
        ),
    ]


def test_modifier_policy_saves_publish_complete_exact_dependency_scope():
    from qt_app.knowledge_page import KnowledgePage

    events=SimpleNamespace(publish=Mock())
    page=SimpleNamespace(
        _tag_view_cache="stale",state=SimpleNamespace(events=events),
        data_changed=SimpleNamespace(emit=Mock()),
        _refresh_review_views=Mock(),
    )

    KnowledgePage._routine_change_saved(page,{
        "kind":"modifier_policy","tag_ids":("base-a","base-b"),
    })

    events.publish.assert_called_once_with(
        "modifier_policy_changed",tag_ids=("base-a","base-b"),
        complete=True,
    )
    page.data_changed.emit.assert_called_once_with()


def test_direct_allowed_details_save_uses_scoped_modifier_dependency_path():
    from qt_app.knowledge_page import KnowledgePage

    service=Mock()
    page=SimpleNamespace(
        _modifier_policy_service=service,
        _loaded_modifier_policy_fingerprint="policy-a",
        _tag_save_pending=False,
        _reload_modifier_roles=Mock(),_routine_change_saved=Mock(),
        _set_tag_save_status=Mock(),_set_tag_reuse_feedback=Mock(),
        _refresh_tag_composition=Mock(),
    )
    record=SimpleNamespace(id="base-a")

    assert KnowledgePage._save_reuse_policy(
        page,record,None,"Saved Allowed Details.",
        operation="manual_policy_edit",
    )

    service.apply.assert_called_once_with(
        {"base-a":None},
        expected_fingerprints={"base-a":"policy-a"},
        operation="manual_policy_edit",
        review_source="qt_knowledge_editor",
    )
    page._routine_change_saved.assert_called_once_with({
        "kind":"modifier_policy","tag_ids":("base-a",),
    })


def test_large_refresh_keeps_exact_scope_and_existing_workflow_status(tmp_path):
    from core.image_workflow_state import ImageWorkflowState
    from core.workflow_state_cache import workflow_state_digest
    from qt_app.dataset_page import DatasetPage
    from qt_app.main_window import TagManagerWindow

    state=ImageWorkflowState("complete","green","Complete","Synthetic",100,True)
    paths=tuple(tmp_path/f"synthetic-{i}.png" for i in range(10_000))
    existing={path:((None,None),state) for path in paths}
    # One unrelated row must survive too, without inspection or classification.
    other=tmp_path/"unrelated.png"
    existing[other]=((None,None),state)
    digest=workflow_state_digest(state.to_cache_dict())
    proofs={str(path):("current",digest) for path in paths}
    page=SimpleNamespace(
        _readiness_cache=existing.copy(),_inspection_detail_cache={},
        _readiness_context_fingerprint="current",
        workflow_states=SimpleNamespace(context_fingerprint=lambda:"current"),
        _refresh_cached_workflow_state=Mock(),apply_filters=Mock(),
        header=SimpleNamespace(set_status=Mock()),dataset=None,
    )
    page.derived_results_changed=lambda *args,**kwargs:DatasetPage.derived_results_changed(page,*args,**kwargs)
    shell=SimpleNamespace(dataset_page=page,state=SimpleNamespace(dataset=None),
                          statusBar=lambda:SimpleNamespace(showMessage=Mock()))
    TagManagerWindow._derived_refresh_changed(shell,{
        "state":"complete","scope":"images","images":tuple(map(str,paths)),
        "workflow_proofs":proofs,"reused":len(paths),
    })
    assert page._readiness_cache==existing
    assert all(page._readiness_cache[path] is existing[path] for path in existing)
    page._refresh_cached_workflow_state.assert_not_called()
    page.apply_filters.assert_called_once_with(preserve_page=True)
    assert "10,000 images" in page.header.set_status.call_args.args[0]


def test_broad_noop_preserves_status_but_stale_proofs_never_restore_it(tmp_path):
    from core.image_workflow_state import ImageWorkflowState
    from core.workflow_state_cache import workflow_state_digest
    from qt_app.dataset_page import DatasetPage

    current=ImageWorkflowState("complete","green","Complete","Synthetic",100,True)
    old=ImageWorkflowState("partial","red","Partial","Old",50,False)
    paths=[tmp_path/f"image-{i}.png" for i in range(5)]
    existing={path:((None,None),current) for path in paths[:-1]}
    digest=workflow_state_digest(current.to_cache_dict())
    proofs={str(paths[0]):("current",digest),
            str(paths[1]):("old-context",digest),
            str(paths[2]):("current",workflow_state_digest(old.to_cache_dict())),
            str(paths[4]):("current",digest)}
    page=SimpleNamespace(
        _readiness_cache=existing.copy(),_inspection_detail_cache={},
        _readiness_context_fingerprint="current",
        workflow_states=SimpleNamespace(context_fingerprint=lambda:"current"),
        _refresh_cached_workflow_state=Mock(),apply_filters=Mock(),
        header=SimpleNamespace(set_status=Mock()),dataset=None,
    )
    DatasetPage.derived_results_changed(page,paths,scope="all",workflow_proofs=proofs)
    assert page._readiness_cache=={paths[0]:existing[paths[0]]}
    assert {call.args[0] for call in page._refresh_cached_workflow_state.call_args_list}==set(paths[1:])


def test_real_workflow_context_change_rejects_old_status_even_outside_event(tmp_path):
    from core.image_workflow_state import ImageWorkflowState
    from core.workflow_state_cache import workflow_state_digest
    from qt_app.dataset_page import DatasetPage

    state=ImageWorkflowState("complete","green","Complete","Synthetic",100,True)
    image=tmp_path/"image.png"; unrelated=tmp_path/"other.png"
    page=SimpleNamespace(
        _readiness_cache={image:(None,state),unrelated:(None,state)},
        _inspection_detail_cache={},_readiness_context_fingerprint="old",
        workflow_states=SimpleNamespace(context_fingerprint=lambda:"new"),
        _refresh_cached_workflow_state=Mock(),apply_filters=Mock(),
        header=SimpleNamespace(set_status=Mock()),dataset=None,
    )
    DatasetPage.derived_results_changed(page,(image,),workflow_proofs={
        str(image):("old",workflow_state_digest(state.to_cache_dict())),
    })
    assert page._readiness_cache=={}
    assert page._readiness_context_fingerprint=="new"


def test_compatible_v2_proof_keeps_adapted_status_without_assessment(tmp_path):
    from core.image_workflow_state import ImageWorkflowState
    from core.workflow_state_cache import workflow_state_digest
    from qt_app.dataset_page import DatasetPage
    legacy={**ImageWorkflowState("reviewed","green","Complete","Ready",90,True,
        issue_codes=("missing_description",),has_saved_tags=True,has_saved_descriptions=False,
        has_pending_tags=False,has_pending_descriptions=False).to_cache_dict(),"version":2}
    current=ImageWorkflowState.from_cache_dict(legacy)
    image=tmp_path/"synthetic.png"
    compatibility=Mock(return_value=("same-inputs-v2",))
    page=SimpleNamespace(
        _readiness_cache={image:(None,current)},_inspection_detail_cache={},
        _readiness_context_fingerprint="current-v3",
        workflow_states=SimpleNamespace(context_fingerprint=lambda:"current-v3",
                                        compatible_context_fingerprints=compatibility),
        _refresh_cached_workflow_state=Mock(),apply_filters=Mock(),
        header=SimpleNamespace(set_status=Mock()),dataset=None,
    )
    DatasetPage.derived_results_changed(page,(image,),workflow_proofs={
        str(image):("same-inputs-v2",workflow_state_digest(legacy)),
    })
    assert page._readiness_cache[image][1] is current
    assert not current.ready
    page._refresh_cached_workflow_state.assert_not_called()
    compatibility.assert_called_once_with()


def test_page_scoped_refresh_preserves_unrelated_workflow_cache(tmp_path):
    from qt_app.dataset_page import DatasetPage
    from qt_app.ingest_page import IngestPage
    image=tmp_path/'synthetic.png'; cached=object()
    dataset=SimpleNamespace(
        _readiness_context_fingerprint='old',state=SimpleNamespace(knowledge=object()),
        workflow_states=SimpleNamespace(context_fingerprint=lambda:'new'),categories=object(),characters=object(),
        _readiness_cache={image:cached},_inspection_detail_cache={},
        _invalidate_workflow_work=Mock(),_invalidate_editor_load=Mock(),
        _restore_persisted_workflow_states=Mock(),training_caption_projection=Mock(),
        _defer_expensive_initialization=True,_conflict_task=None,
        _start_conflict_preparation=Mock(),apply_filters=Mock(),current_record=None,
    )
    DatasetPage.refresh_system_knowledge(dataset,preserve_workflow=True)
    assert dataset._readiness_cache=={image:cached}
    assert dataset._readiness_context_fingerprint=='new'
    dataset._restore_persisted_workflow_states.assert_not_called()
    dataset.apply_filters.assert_not_called()
    dataset.training_caption_projection.invalidate_after_authority_refresh.assert_not_called()
    dataset._readiness_context_fingerprint='old'
    dataset._filter_generation=2
    old_task=Mock();dataset._filter_state_task=old_task
    dataset._filter_state_automatic=False
    dataset._workflow_scan_paths=(image,)
    dataset.cancel_projection_button=Mock()
    dataset.state.finish_long_operation=Mock()
    dataset._invalidate_workflow_work=lambda:DatasetPage._invalidate_workflow_work(dataset)
    dataset._start_workflow_filter_scan=Mock(return_value=True)
    DatasetPage.refresh_system_knowledge(dataset,preserve_workflow=True)
    old_task.cancel.assert_called_once_with()
    assert dataset._filter_generation==3 and dataset._readiness_cache=={image:cached}
    dataset._start_workflow_filter_scan.assert_called_once_with((image,),automatic=False,defer_if_busy=True)
    ingest=SimpleNamespace(
        _prepared_editor_context=object(),_clear_editor_prefetch=Mock(),
        _defer_expensive_initialization=True,_conflict_task=None,_start_conflict_preparation=Mock(),
        state=SimpleNamespace(knowledge=object()),workflow_states=SimpleNamespace(),
        _workflow_context_fingerprint=lambda:'new',_readiness_context_fingerprint='old',
        _state_cache={image:cached},_trusted_workflow_paths={image},_state_scan_task=None,
        _known_record_paths=(image,),render_page=Mock(),_start_state_scan=Mock(),current_record=None,
    )
    IngestPage.refresh_system_knowledge(ingest,preserve_workflow=True)
    assert ingest._state_cache=={image:cached} and ingest._trusted_workflow_paths=={image}
    ingest._start_state_scan.assert_not_called()
    ingest._readiness_context_fingerprint='old'
    IngestPage.refresh_system_knowledge(ingest)
    assert ingest._state_cache=={} and not ingest._trusted_workflow_paths
    ingest._start_state_scan.assert_called_once_with([image])


def test_cancel_deferred_status_check_drops_retry_without_touching_images():
    from qt_app.dataset_page import DatasetPage
    page=SimpleNamespace(_deferred_dataset_filter=('token',('synthetic.png',)),
        _dataset_filter_retry_timer=Mock(),_projection_task=None,_library_move_task=None,
        _filter_state_task=None,cancel_projection_button=Mock(),header=SimpleNamespace(set_status=Mock()))
    DatasetPage.cancel_data_task(page)
    assert page._deferred_dataset_filter is None
    page._dataset_filter_retry_timer.stop.assert_called_once_with()
    page.cancel_projection_button.hide.assert_called_once_with()
