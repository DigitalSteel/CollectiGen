"""Exact sensitivity invalidation, restart reuse and late-checkpoint guards."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core.dataset_index import DatasetIndex
from core.dataset_manager import DatasetManager
from core.image_record import ImageRecord
from core.image_workflow_state import ImageWorkflowState,ImageWorkflowStateService
from core.workflow_state_cache import WorkflowStateCheckpoint
from core.tag_database import TagDatabase
from core.category_registry import CategoryRecord,CategoryRegistry


def _images(tmp_path):
    images=[tmp_path/f"synthetic-{i}.png" for i in range(3)]
    for image in images:
        image.write_bytes(b"synthetic")
        image.with_suffix(".tags.json").write_text('{"schema_version":6}',encoding="utf-8")
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    for image in images:index.put(image,[])
    return images,index


def _state(tags=()):
    return ImageWorkflowState("reviewed","green","Complete","Ready",100,True,
        has_saved_tags=True,has_saved_descriptions=True,has_pending_tags=False,
        has_pending_descriptions=False,rating_tags=tuple(tags)).to_cache_dict()


def test_late_checkpoint_cannot_restore_invalidated_image_but_keeps_other_progress(tmp_path):
    images,index=_images(tmp_path)
    checkpoint=WorkflowStateCheckpoint(context_fingerprint="current",index=index,paths=images)
    for path in images:checkpoint.add(path,_state(),index.fingerprint(path))
    # Another index object must observe the same durable generation guard.
    other=DatasetIndex(tmp_path,tmp_path/"cache")
    other.invalidate_workflow_images(images[:1])
    checkpoint.flush()
    assert checkpoint.recorded==set(images[1:])
    assert set(index.cached_workflow_states(context_fingerprint="current"))==set(images[1:])
    fresh=WorkflowStateCheckpoint(context_fingerprint="current",index=index,paths=images[:1])
    fresh.add(images[0],_state(),index.fingerprint(images[0]));fresh.flush()
    assert fresh.recorded==set(images[:1])


@pytest.mark.parametrize("change",["none","txt","sidecar"])
def test_managed_checkpoint_preserves_both_scopes_only_while_signatures_match(tmp_path,change):
    images,index=_images(tmp_path);image=images[0]
    manager=DatasetManager();manager.root=tmp_path;manager.images=images;manager.index=index
    for scope in ("dataset","ingest"):
        index.record_workflow_states({image:_state()},context_fingerprint="current",cache_scope=scope)
    if change=="txt":image.with_suffix(".txt").write_text("changed",encoding="utf-8")
    elif change=="sidecar":image.with_suffix(".tags.json").write_text('{"schema_version":6,"changed":true}',encoding="utf-8")
    manager.cache_managed_record(image,ImageRecord(image))
    for scope in ("dataset","ingest"):
        restored=index.cached_workflow_states(context_fingerprint="current",cache_scope=scope)
        assert (image in restored)==(change=="none")


def test_rating_inputs_detect_exact_conflict_after_restart_without_image_reads(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    tag=knowledge.add_known_tag("synthetic subject",category="subject")
    categories=CategoryRegistry.__new__(CategoryRegistry)
    categories.categories={"subject":CategoryRecord(id="subject",name="Subject")}
    service=ImageWorkflowStateService(knowledge,categories=categories)
    payload=_state(("general","synthetic subject"))
    unrelated=_state(("general","other subject"))
    assert service.cached_rating_matches(payload)
    tag.content_sensitivity.minimum_rating="explicit"
    tag.content_sensitivity.classification_status="reviewed"
    restarted=ImageWorkflowStateService(knowledge,categories=categories)
    assert not restarted.cached_rating_matches(payload)
    assert restarted.cached_rating_matches(unrelated)
    conflict={**payload,"score_issues":[{"code":"rating_conflict","label":"Confirmed rating is general, but reviewed tags imply at least explicit"}]}
    assert restarted.cached_rating_matches(conflict)
    tag.content_sensitivity.minimum_rating="general"
    assert not restarted.cached_rating_matches(conflict)


def test_category_sensitivity_keeps_context_and_legacy_context_is_recognized(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    categories=CategoryRegistry.__new__(CategoryRegistry)
    category=CategoryRecord(id="subject",name="Subject",sensitivity_rating="general",sensitivity_policy="own")
    categories.categories={category.id:category}
    service=ImageWorkflowStateService(knowledge,categories=categories)
    old=service.context_fingerprint(legacy_category_sensitivity=True)
    current=service.context_fingerprint()
    assert old in service.compatible_context_fingerprints()
    category.sensitivity_rating="explicit"
    assert service.context_fingerprint()==current
    assert old in service.compatible_context_fingerprints()
    category.parent_id="different"
    assert service.context_fingerprint()!=current
    assert old not in service.compatible_context_fingerprints()


def test_sensitivity_scope_uses_saved_tags_across_both_surfaces_and_preserves_markers(tmp_path):
    images,index=_images(tmp_path)
    for scope in ("dataset","ingest"):
        index.record_workflow_states({images[0]:{**_state(("subject",)),"automatic_preparation_complete":True},
            images[1]:_state(("other",))},context_fingerprint="current",cache_scope=scope)
    before=index.cached_workflow_states(context_fingerprint="current",cache_scope="ingest")
    affected=index.sensitivity_workflow_images((("subject",),),images=images)
    assert affected=={images[0]}
    index.invalidate_workflow_images(affected)
    for scope in ("dataset","ingest"):
        assert set(index.cached_workflow_states(context_fingerprint="current",cache_scope=scope))=={images[1]}
    assert before[images[0]]["automatic_preparation_complete"] is True


def test_legacy_rating_inputs_are_recovered_from_index_without_authority_reads(tmp_path,monkeypatch):
    images,index=_images(tmp_path)
    image=images[0]
    index.put(image,["subject"],tag_sources={"subject":["Confirmed Image Knowledge"]})
    legacy=_state();legacy.pop("rating_tags")
    index.record_workflow_states({image:legacy},context_fingerprint="current")
    monkeypatch.setattr(ImageRecord,"load",lambda *a,**k:pytest.fail("indexed inputs must not reopen authority"))
    assert index.sensitivity_workflow_images((("subject",),))=={image}


def test_unknown_revision_cannot_certify_late_checkpoint(tmp_path,monkeypatch):
    import sqlite3
    images,index=_images(tmp_path)
    def unavailable(*_args,**_kwargs):raise sqlite3.OperationalError("synthetic unavailable cache")
    monkeypatch.setattr(index,"workflow_revisions",unavailable)
    checkpoint=WorkflowStateCheckpoint(context_fingerprint="current",index=index,paths=images)
    for path in images:checkpoint.add(path,_state(),index.fingerprint(path))
    checkpoint.flush()
    assert checkpoint.cache_warning and not checkpoint.recorded
    assert not index.cached_workflow_states(context_fingerprint="current")


def test_dependency_finalization_batches_and_retains_completed_work_on_cancel(tmp_path,monkeypatch):
    from unittest.mock import Mock
    import pytest
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    images=[tmp_path/f"image-{i}.png" for i in range(130)]
    details={str(path):{"complete":True,"tag_ids":["subject"]} for path in images}
    connect=Mock(wraps=index.connect);monkeypatch.setattr(index,"connect",connect)
    progress=[]
    index.update_managed_dependency_batch(images,details,progress=lambda *values:progress.append(values))
    assert connect.call_count==3
    assert progress==[(64,130),(128,130),(130,130)]
    # Changed inputs followed by cancellation commit one bounded batch only.
    changed={str(path):{"complete":True,"tag_ids":["changed"]} for path in images}
    checks=iter((True,False))
    with pytest.raises(InterruptedError):
        index.update_managed_dependency_batch(images,changed,should_continue=lambda:next(checks))
    assert index.managed_dependency_images(images,tag_ids=("changed",))==set(images[:64])
    assert index.managed_dependency_images(images,tag_ids=("subject",))==set(images[64:])


@pytest.mark.parametrize("invalidate",["put","invalidate_managed_image"])
def test_explicit_index_invalidation_blocks_older_worker_even_with_same_file_signatures(tmp_path,invalidate):
    images,index=_images(tmp_path);image=images[0]
    checkpoint=WorkflowStateCheckpoint(context_fingerprint="current",index=index,paths=(image,))
    checkpoint.add(image,_state(),index.fingerprint(image))
    if invalidate=="put":index.put(image,["new indexed evidence"])
    else:index.invalidate_managed_image(image)
    checkpoint.flush()
    assert not checkpoint.recorded
    assert not index.cached_workflow_states(context_fingerprint="current")


def test_incomplete_sensitivity_lookup_holds_only_matching_or_unknown_cached_inputs():
    from core.image_workflow_state import sensitivity_cached_paths
    assert sensitivity_cached_paths((("Known Subject",),),{
        "affected":("general","known_subject"),"unrelated":("general","other"),
        "empty":(),"legacy":None,"malformed":(42,),
    })=={"affected","legacy","malformed"}


@pytest.mark.parametrize("terminal",["failed","cancelled"])
def test_failed_or_cancelled_sensitivity_scope_holds_statuses_without_full_refresh(terminal):
    from qt_app.main_window import TagManagerWindow
    task=SimpleNamespace(sensitivity_groups=(("subject",),))
    shell=SimpleNamespace(_content_sensitivity_scope_task=task,
        state=SimpleNamespace(jobs=SimpleNamespace(shutting_down=False)),
        dataset_page=SimpleNamespace(sensitivity_refresh_incomplete=Mock()),
        ingest_page=SimpleNamespace(sensitivity_refresh_incomplete=Mock()),
        content_safety=Mock(),findChildren=Mock(return_value=[]),
        _refresh_protected_previews=Mock(),statusBar=Mock(),
        _schedule_pending_content_sensitivity_refresh=Mock())
    if terminal=="failed":TagManagerWindow._content_sensitivity_scope_failed(shell,task,"synthetic error")
    else:TagManagerWindow._content_sensitivity_scope_cancelled(shell,task)
    for page in (shell.dataset_page,shell.ingest_page):
        page.sensitivity_refresh_incomplete.assert_called_once_with(task.sensitivity_groups)
    assert shell._content_sensitivity_scope_task is None
    shell.content_safety.clear_cache.assert_called_once_with()
    shell._refresh_protected_previews.assert_called_once_with(preserve_temporary_reveal=False)


def test_already_checkpointed_result_invalidated_during_foreground_work_cannot_reappear_in_ui(tmp_path):
    images,index=_images(tmp_path)
    checkpoint=WorkflowStateCheckpoint(context_fingerprint="current",index=index,paths=images)
    for path in images:checkpoint.add(path,_state(),index.fingerprint(path))
    checkpoint.flush()
    assert checkpoint.current_recorded()==set(images)
    index.invalidate_workflow_images(images[:1])
    checkpoint.flush()
    assert checkpoint.current_recorded()==set(images[1:])
