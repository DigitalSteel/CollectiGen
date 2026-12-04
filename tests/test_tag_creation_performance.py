from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock

import pytest


def _finish_tag_save(page):
    from PySide6.QtCore import QEventLoop,QTimer
    if page._tag_save_task is None:return
    loop=QEventLoop()
    poll=QTimer();poll.setInterval(1)
    poll.timeout.connect(lambda:loop.quit() if page._tag_save_task is None else None)
    timeout=QTimer();timeout.setSingleShot(True);timeout.timeout.connect(loop.quit)
    poll.start();timeout.start(10000)
    try:loop.exec()
    finally:poll.stop();timeout.stop()
    assert page._tag_save_task is None


@pytest.fixture
def workspace(monkeypatch,tmp_path):
    from PySide6.QtWidgets import QApplication
    from test_knowledge_workbench import _knowledge_page
    app=QApplication.instance() or QApplication([])
    page,path,module=_knowledge_page(monkeypatch,tmp_path,tag_count=12)
    tasks=[]
    monkeypatch.setattr(module.QThreadPool,'globalInstance',staticmethod(
        lambda:SimpleNamespace(start=tasks.append)))
    yield app,page,path,tasks
    page.request_background_shutdown(); page.close(); app.processEvents()


def test_nested_creation_saves_and_stages_once_without_library_or_workspace_scan(workspace,monkeypatch,tmp_path):
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QDialog,QDialogButtonBox,QPushButton
    from core import ImageRecord,TagDatabase
    from qt_app.image_data_editor import ImageDataEditor,prepare_image_data_editor_context
    from qt_app.main_window import TagManagerWindow
    app,page,path,tasks=workspace
    image=tmp_path/'synthetic.png'; image.write_bytes(b'synthetic image')
    predecessor=page.category_workspace.session
    original_staged=next(iter(predecessor._state.tags.values()))
    monkeypatch.setattr(predecessor,'prepare_detached_reload',Mock(
        side_effect=AssertionError('A verified plain creation uses snapshot transfer')))
    record=ImageRecord(image); record.annotation.sdxl_tags=['workbench tag 0000']
    page.tags._app_tag_semantic_service=page._tag_semantic_service
    context=prepare_image_data_editor_context(page.tags,page.characters)
    import weakref
    palette_receipt=weakref.ref(context.tag_palette_index)
    editor=ImageDataEditor(record,knowledge=page.tags,characters=page.characters,
        allow_ai=False,prepared_context=context,preview_image=QImage(16,16,QImage.Format_RGB32))
    del context
    assert palette_receipt() is None
    editor.prose.setPlainText('Keep this unsaved description')
    refresh=Mock(wraps=editor.refresh_system_knowledge)
    monkeypatch.setattr(editor,'refresh_system_knowledge',refresh)
    monkeypatch.setattr(editor.tag_palette,'_rebuild_knowledge_index',Mock(side_effect=AssertionError('Use worker-prepared palette after save')))
    page.state.dataset.index=SimpleNamespace(all_records=Mock(side_effect=AssertionError('No image usage scan')))
    monkeypatch.setattr(page.category_workspace,'reload_from_live',Mock(side_effect=AssertionError('No blocking workspace rebuild')))
    monkeypatch.setattr(page,'_load_tag_record_into_editor',Mock(side_effect=AssertionError('No full post-create form')))
    def create(dialog):
        buttons=dialog.findChild(QDialogButtonBox)
        next(button for button in buttons.findChildren(QPushButton)
             if button.text()=='Create SDXL Tag').click()
        _finish_tag_save(page)
        return dialog.result()
    monkeypatch.setattr(QDialog,'exec',create)
    try:
        window=SimpleNamespace(_ensure_page=lambda _:None,knowledge_page=page)
        TagManagerWindow.create_system_tag(window,'created from image',editor)
        saved=TagDatabase(path).find('created from image')
        assert saved is not None
        assert 'created from image' in editor.current_tags
        assert editor.prose.toPlainText()=='Keep this unsaved description'
        assert record.annotation.sdxl_tags==['workbench tag 0000']
        assert not record.sidecar_path.exists()
        refresh.assert_called_once_with()
        assert page._category_refresh_pending and not page.category_workspace.isEnabled()
        assert not page.knowledge_new_button.isEnabled()
        assert not page.knowledge_more_button.isEnabled()
        app.processEvents(); assert len(tasks)==1
        tasks.pop().run()
        assert saved.id in page.category_workspace.session._state.tags
        assert page.category_workspace.session.live_tags is page.tags
        assert predecessor.ownership_state=='retired'
        assert not predecessor._state.tags
        assert page.category_workspace.session.ownership_state=='active'
        assert page.category_workspace.session._state.tags[original_staged.id] is original_staged
        assert page.tags.tags[original_staged.id] is not original_staged
        assert not page.category_workspace.has_unsaved_changes()
        assert page.category_workspace.isEnabled() and not page._category_refresh_pending
        assert page.knowledge_new_button.isEnabled()
    finally:
        editor._confirm_discard=lambda:True; editor.close(); app.processEvents()


def test_detached_workspace_uses_saved_records_without_publishing_live_mutations(workspace):
    app,page,path,tasks=workspace
    source=page.category_workspace.session
    tag=next(iter(page.tags.tags.values())); original=tag.display
    tag.display='An unsaved in-memory change'
    snapshot,prepared=source.prepare_detached_reload()
    assert prepared._state.tags[tag.id].display==original
    assert tag.display=='An unsaved in-memory change'
    assert prepared.live_tags is not page.tags
    assert source.reload_source_snapshot()==snapshot


def test_verified_rebase_activation_race_retries_full_saved_authority(workspace):
    import json
    from core import TagRecord
    from core.tag_record_save import TagRecordSaveRequest,save_tag_record
    app,page,path,tasks=workspace
    source=page.category_workspace.session
    record=TagRecord(id='activation_race',display='activation race',category='image')
    change=TagRecordSaveRequest(path,path.read_bytes(),json.dumps(record.to_dict()),True)
    saved=save_tag_record(change)
    page.tags.load(); page.tags.apply_category_ordering(page.categories)
    page._pending_tag_workspace_rebase=(source,change,saved.saved_bytes)
    page._queue_category_workspace_refresh(); app.processEvents()
    task=tasks.pop(); result=task.callable()
    candidate=result[2][1]
    assert candidate.ownership_state=='prepared'
    # An intervening session generation invalidates prepared ownership even
    # when the files and the visible clean state still match.
    source._ownership_generation+=1
    page._category_workspace_refreshed(task,result)
    assert candidate.ownership_state=='retired'
    assert page.category_workspace.session is source
    assert source.ownership_state=='active'
    app.processEvents(); assert len(tasks)==1
    tasks.pop().run()
    assert not page._category_refresh_pending
    assert page.category_workspace.session is not source
    assert record.id in page.category_workspace.session._state.tags
    assert path.read_bytes()==saved.saved_bytes


@pytest.mark.parametrize('change',('tags','characters','relationships','defaults'))
def test_workspace_refresh_rejects_source_changes_and_retries_latest(workspace,change):
    app,page,path,tasks=workspace
    source=page.category_workspace.session
    page._queue_category_workspace_refresh(); app.processEvents()
    task=tasks.pop(); result=task.callable()
    if change=='tags':
        page.tags.add_known_tag('later saved tag',category='image'); page.tags.save()
    else:
        target={'characters':page.characters.characters_path,
                'relationships':source.user_relationship_path,
                'defaults':page.categories.default_path}[change]
        if target.exists():target.write_bytes(target.read_bytes()+b'\n')
        else:target.write_text('{}\n',encoding='utf-8')
    page._category_workspace_refreshed(task,result)
    assert page.category_workspace.session is source
    assert page._category_refresh_pending
    app.processEvents(); assert len(tasks)==1
    tasks.pop().run()
    assert page.category_workspace.session is not source
    assert not page._category_refresh_pending
    if change=='tags':
        assert page.tags.find('later saved tag').id in page.category_workspace.session._state.tags


def test_workspace_refresh_detects_write_during_detached_loading(workspace,monkeypatch):
    from core import tag_order_workspace as module
    app,page,path,tasks=workspace
    original=module.TagDatabase
    def load_and_change(target, **kwargs):
        database=original(target, **kwargs)
        target.write_bytes(target.read_bytes()+b'\n')
        return database
    monkeypatch.setattr(module,'TagDatabase',load_and_change)
    assert page.category_workspace.session.prepare_detached_reload() is None


def test_workspace_refresh_failure_has_retry_and_shutdown_discards_late_result(workspace):
    app,page,path,tasks=workspace
    source=page.category_workspace.session
    page._queue_category_workspace_refresh(); app.processEvents(); task=tasks.pop()
    task.signals.failed.emit('Synthetic read failure')
    assert page.category_workspace.session is source
    assert not page.category_workspace.isEnabled()
    assert not page.knowledge_new_button.isEnabled()
    assert not page._category_refresh_retry.isHidden()
    assert page._category_refresh_retry.isEnabled()
    page._category_refresh_retry.click(); app.processEvents(); task=tasks.pop()
    assert page._category_refresh_retry.isHidden()
    result=task.callable()
    page.request_background_shutdown()
    page._category_workspace_refreshed(task,result)
    assert page.category_workspace.session is source
    page._queue_category_workspace_refresh(); app.processEvents()
    assert not tasks


def test_workspace_refresh_does_not_replace_staged_changes(workspace,monkeypatch):
    app,page,path,tasks=workspace
    source=page.category_workspace.session
    page._queue_category_workspace_refresh(); app.processEvents(); task=tasks.pop()
    result=task.callable()
    monkeypatch.setattr(page.category_workspace,'has_unsaved_changes',lambda:True)
    page._category_workspace_refreshed(task,result)
    assert page.category_workspace.session is source
    assert not page._category_refresh_retry.isHidden()


@pytest.mark.parametrize("route",("_open_tag_details","_navigate_tag_reference"))
def test_tag_navigation_binds_requested_record_once(workspace,monkeypatch,route):
    app,page,path,tasks=workspace
    page._ensure_tag_editor()
    monkeypatch.setattr(page,"_show_tag_editor_dialog",Mock())
    bind=Mock(wraps=page._load_tag_record_into_editor)
    monkeypatch.setattr(page,"_load_tag_record_into_editor",bind)
    stable_ids=list(page.tags.tags)[:2]
    for stable_id in (stable_ids[1],stable_ids[0],stable_ids[0]):
        bind.reset_mock()
        getattr(page,route)(stable_id)
        assert bind.call_count==1
        assert bind.call_args.args[0].id==stable_id
        assert page.current_tag_id==stable_id
        assert page.tag_model.stable_id(page.tag_list.currentIndex())==stable_id


def test_tag_save_is_deferred_and_preserves_live_authority_until_verified(workspace,monkeypatch):
    import time
    from core import TagDatabase
    app,page,path,_=workspace
    pending=[]; page.pool=SimpleNamespace(start=pending.append)
    tag=next(iter(page.tags.tags.values()))
    page.show_tag(page.tag_model.index_for_id(tag.id))
    original=path.read_bytes(); live=page.tags
    page.tag_notes.setPlainText("A deliberately unsaved draft")
    before=time.perf_counter()
    assert page._save_tag(auto=True)
    assert time.perf_counter()-before<0.25
    assert path.read_bytes()==original and live.tags[tag.id].notes!=page.tag_notes.toPlainText()
    assert page._tag_save_pending and not page.isEnabled()
    pending.pop().run()
    assert page.tags is live and live.tags[tag.id].notes=="A deliberately unsaved draft"
    assert TagDatabase(path).tags[tag.id].notes=="A deliberately unsaved draft"
    assert page._tag_alias_service.tags is live and page._tag_semantic_service.tags is live
    assert page.isEnabled() and not page._tag_save_pending


def test_stale_tag_save_reloads_authority_and_keeps_retryable_draft(workspace):
    from core import TagDatabase
    app,page,path,_=workspace
    pending=[]; page.pool=SimpleNamespace(start=pending.append)
    tag=next(iter(page.tags.tags.values())); page.show_tag(page.tag_model.index_for_id(tag.id))
    page.tag_notes.setPlainText("Keep this draft on failure")
    assert page._save_tag(auto=True)
    external=TagDatabase(path); extra=external.add_known_tag("newer external tag",category="image"); external.save_verified()
    pending.pop(0).run()
    assert page._tag_save_task is not None and len(pending)==1
    pending.pop(0).run()
    assert page.tags.find(extra.display) is not None
    assert page.tag_notes.toPlainText()=="Keep this draft on failure"
    assert page._tag_save_pending and page.isEnabled()
    assert page._save_tag(auto=True)
    pending.pop(0).run()
    assert not page._tag_save_pending
    assert TagDatabase(path).tags[tag.id].notes=="Keep this draft on failure"
    assert TagDatabase(path).find(extra.display) is not None


def test_newer_write_before_tag_save_delivery_does_not_stage_stale_result(workspace):
    from core import TagDatabase
    app,page,path,_=workspace
    pending=[]; page.pool=SimpleNamespace(start=pending.append)
    page.new_tag(); page.tag_name.setText("deferred new identity")
    saved=Mock()
    assert page.save_tag(on_saved=saved)
    task=pending.pop(0); result=task.callable()
    external=TagDatabase(path); external.find("deferred new identity").notes="Newer reviewed notes"; external.save_verified()
    task.signals.complete.emit(result)
    pending.pop(0).run()
    saved.assert_not_called()
    assert page.tags.find("deferred new identity").notes=="Newer reviewed notes"
    assert page.tag_name.text()=="deferred new identity" and page._tag_save_pending


def test_tag_save_submission_failure_releases_form_and_preserves_draft(workspace):
    app,page,path,_=workspace
    tag=next(iter(page.tags.tags.values())); page.show_tag(page.tag_model.index_for_id(tag.id))
    original=path.read_bytes(); page.tag_notes.setPlainText("Retry this draft")
    page.pool=SimpleNamespace(start=Mock(side_effect=RuntimeError("Synthetic unavailable pool")))
    assert not page._save_tag(auto=True)
    assert page.isEnabled() and page._tag_save_task is None and page._tag_save_pending
    assert page.tag_notes.toPlainText()=="Retry this draft" and path.read_bytes()==original


def test_native_tag_dialog_cannot_close_during_durable_save(workspace):
    from PySide6.QtWidgets import QDialog
    from qt_app.knowledge_page import _TagDetailsDialog
    app,page,path,_=workspace
    dialog=_TagDetailsDialog(page,page); dialog.show()
    page._tag_save_task=object()
    dialog.reject(); dialog.close(); app.processEvents()
    assert dialog.isVisible()
    page._tag_save_task=None
    dialog.reject(); app.processEvents()
    assert dialog.result()==QDialog.Rejected and not dialog.isVisible()


@pytest.mark.parametrize("query,category,order_group,visible",[
    ("","","",True),
    ("fresh bounded","","",True),
    ("workbench tag 0000","","",False),
    ("","image","",False),
    ("","uncategorized","",True),
    ("","","other",True),
    ("","","subject_traits",False),
    ("fresh","uncategorized","other",True),
])
def test_normal_tag_creation_inserts_only_a_matching_row_without_reset(workspace,monkeypatch,query,category,order_group,visible):
    app,page,path,_=workspace
    # Use an existing category so ordinary refresh can retain the selection.
    existing=next(iter(page.tags.tags.values()));existing.category="uncategorized"
    page.tags.apply_category_ordering(page.categories);page.tags.save()
    page._tag_view_cache=None;page.refresh_tags()
    page.tag_filter.setCurrentIndex(max(0,page.tag_filter.findData(category)))
    page.tag_order_filter.setCurrentIndex(max(0,page.tag_order_filter.findData(order_group)))
    page.tag_search.setText(query);page._tag_search_timer.stop();page.refresh_tags()
    page.new_tag(); page.tag_name.setText("fresh bounded result")
    monkeypatch.setattr(page,"refresh_tags",Mock(side_effect=AssertionError("Do not rebuild the full Tag model")))
    reset=Mock(); page.tag_model.modelReset.connect(reset)
    original=page.tag_model.total_count
    bind=Mock(wraps=page._load_tag_record_into_editor)
    monkeypatch.setattr(page,"_load_tag_record_into_editor",bind)
    assert page.save_tag()
    _finish_tag_save(page)
    record=page.tags.find("fresh bounded result")
    assert record is not None
    assert page.tag_model.index_for_id(record.id).isValid()==visible
    assert page.tag_model.total_count==original+int(visible)
    assert page.tag_search.text()==query
    assert str(page.tag_filter.currentData() or "")==category
    assert str(page.tag_order_filter.currentData() or "")==order_group
    reset.assert_not_called();bind.assert_called_once()


def test_stale_loaded_category_snapshot_rejects_save_then_allows_reviewed_retry(workspace):
    import json
    app,page,path,_=workspace
    pending=[]; page.pool=SimpleNamespace(start=pending.append)
    tag=next(iter(page.tags.tags.values()));page.show_tag(page.tag_model.index_for_id(tag.id))
    target=page.categories.default_path
    payload=json.loads(target.read_text(encoding="utf-8"))
    payload["categories"][0]["description"]="A newer external category explanation"
    target.write_text(json.dumps(payload),encoding="utf-8")
    before=path.read_bytes(); page.tag_notes.setPlainText("Keep my draft while loading newer authority")
    assert page._save_tag(auto=True)
    pending.pop(0).run();pending.pop(0).run()
    assert path.read_bytes()==before and page._tag_save_pending
    assert page.tag_notes.toPlainText()=="Keep my draft while loading newer authority"
    assert page._save_tag(auto=True)
    pending.pop(0).run()
    assert not page._tag_save_pending


def test_saved_tag_remains_saved_when_followup_ui_fails(workspace):
    from core import TagDatabase
    app,page,path,_=workspace
    finishes=[];page.state.finish_long_operation=finishes.append
    page.new_tag();page.tag_name.setText("durable despite UI failure")
    followup=Mock(side_effect=RuntimeError("synthetic display failure"))
    assert page.save_tag(on_saved=followup)
    _finish_tag_save(page)
    assert TagDatabase(path).find("durable despite UI failure") is not None
    assert not page._tag_save_pending and page._tag_save_task is None and page.isEnabled()
    assert len(finishes)==1
    assert "Tag was saved" in page.tag_save_status.text()


def test_shutdown_during_owner_preparation_discards_candidate_and_releases_save(workspace,monkeypatch):
    import time
    import core.tag_record_save as save_module
    from core import TagDatabase
    app,page,path,_=workspace
    original=save_module.prepare_created_tag_adoption_steps
    closed=[]
    def paused(*args,**kwargs):
        try:
            time.sleep(0.01)
            yield
            return (yield from original(*args,**kwargs))
        finally:closed.append(True)
    monkeypatch.setattr(save_module,"prepare_created_tag_adoption_steps",paused)
    page.new_tag();page.tag_name.setText("saved before shutdown")
    completed=Mock()
    assert page.save_tag(on_saved=completed)
    task=page._tag_save_task
    assert task is not None and task.adoption_cleanup is not None
    assert page.tags.find("saved before shutdown") is None
    assert TagDatabase(path).find("saved before shutdown") is not None
    page.request_background_shutdown()
    _finish_tag_save(page)
    assert closed==[True] and task.adoption_cleanup is None
    assert page.tags.find("saved before shutdown") is None
    assert page.isEnabled()
    completed.assert_not_called()


def test_finished_tag_save_advances_live_signature_generation(workspace):
    app,page,path,_=workspace
    record=next(iter(page.tags.tags.values()));page.show_tag(page.tag_model.index_for_id(record.id))
    revisions=[page.tags._relationship_signature_revision]
    for notes in ("First notes","Second notes"):
        page.tag_notes.setPlainText(notes);assert page._save_tag(auto=True)
        revisions.append(page.tags._relationship_signature_revision)
    assert revisions[0]<revisions[1]<revisions[2]


def test_tag_save_task_setup_failure_releases_operation(workspace,monkeypatch):
    import qt_app.knowledge_page as module
    app,page,path,_=workspace
    finishes=[];page.state.finish_long_operation=finishes.append
    record=next(iter(page.tags.tags.values()));page.show_tag(page.tag_model.index_for_id(record.id))
    original=path.read_bytes();page.tag_notes.setPlainText("Keep my setup-failure draft")
    monkeypatch.setattr(module,"AsyncCallTask",Mock(side_effect=RuntimeError("synthetic task setup failure")))
    assert not page._save_tag(auto=True)
    assert len(finishes)==1 and page._tag_save_task is None and page.isEnabled()
    assert page._tag_save_pending and path.read_bytes()==original
    assert page.tag_notes.toPlainText()=="Keep my setup-failure draft"


def test_stale_cached_impact_does_not_rescan_gui_or_fail_durable_rename(workspace,monkeypatch):
    from core import TagDatabase
    app,page,path,_=workspace
    pending=[];page.pool=SimpleNamespace(start=pending.append)
    generation=[0];reads=[]
    record=next(iter(page.tags.tags.values()))
    old_name=record.display
    index=SimpleNamespace(
        evidence_snapshot_token=lambda:("synthetic",1,generation[0]),
        all_records=lambda: reads.append(True) or [SimpleNamespace(
            path="synthetic.png",tags=[old_name],
            tag_sources={old_name:["Confirmed Image Knowledge"]},sidecar_exists=True)])
    page.state.dataset.index=index
    page.show_tag(page.tag_model.index_for_id(record.id))
    pending.clear()
    page._confirm_alias_additions=lambda *args,**kwargs:True
    page.tag_name.setText("renamed with stale cached scope")
    notices=[];page._offer_rename_image_update=lambda *args,**kwargs:notices.append(kwargs)
    events=[];page.state.events.subscribe("knowledge_changed",lambda **value:events.append(value))
    assert page._save_tag(auto=True)
    task=pending.pop(0);result=task.callable()
    assert result.impact.affected_paths==("synthetic.png",)
    generation[0]+=1
    index.all_records=Mock(side_effect=AssertionError("No GUI cached-image scan"))
    task.signals.complete.emit(result)
    assert TagDatabase(path).tags[record.id].display=="renamed with stale cached scope"
    assert not page._tag_save_pending
    assert notices==[{"audit":None,"audit_prepared":True}]
    assert events[-1]["complete"] is False
    index.all_records.assert_not_called()


def test_unchanged_tag_dialog_close_checks_sources_without_workspace_rebuild(workspace,monkeypatch):
    from PySide6.QtWidgets import QDialog
    app,page,path,tasks=workspace
    tag=next(iter(page.tags.tags.values()));page.show_tag(page.tag_model.index_for_id(tag.id))
    session=page.category_workspace.session
    monkeypatch.setattr(session,"prepare_detached_reload",Mock(side_effect=AssertionError("Unchanged dialog must not rebuild")))
    monkeypatch.setattr(page.category_workspace,"reload_from_live",Mock(side_effect=AssertionError("No synchronous close reload")))
    monkeypatch.setattr(QDialog,"exec",lambda dialog:dialog.reject() or QDialog.Rejected)
    page._show_tag_editor_dialog("Synthetic unchanged Tag")
    app.processEvents()
    assert tasks
    tasks.pop(0).run()
    assert page.category_workspace.session is session and not page._category_refresh_pending
    assert page.category_workspace.isEnabled()


def test_tag_save_recovery_setup_failure_releases_operation(workspace,monkeypatch):
    import qt_app.knowledge_page as module
    app,page,path,_=workspace
    pending=[];page.pool=SimpleNamespace(start=pending.append)
    finishes=[];page.state.finish_long_operation=finishes.append
    record=next(iter(page.tags.tags.values()));page.show_tag(page.tag_model.index_for_id(record.id))
    page.tag_notes.setPlainText("Keep my recovery-failure draft")
    assert page._save_tag(auto=True)
    task=page._tag_save_task
    monkeypatch.setattr(module,"AsyncCallTask",Mock(side_effect=RuntimeError("synthetic recovery setup failure")))
    task.signals.failed.emit("synthetic storage error")
    assert len(finishes)==1 and page._tag_save_task is None and page.isEnabled()
    assert page._tag_save_pending and page.tag_notes.toPlainText()=="Keep my recovery-failure draft"
    assert "recovery setup failure" in page.tag_save_status.text()


def test_derived_palette_failure_cannot_turn_saved_tag_into_failed_draft(workspace,monkeypatch):
    from core import TagDatabase
    import core.tag_palette_index as palette_module
    from PySide6.QtWidgets import QWidget
    app,page,path,_=workspace
    record=next(iter(page.tags.tags.values()));page.show_tag(page.tag_model.index_for_id(record.id))
    page.tag_notes.setPlainText("durable despite palette failure")
    source=QWidget();source.refresh_system_knowledge=Mock()
    page._active_tag_source_editor=source
    monkeypatch.setattr(palette_module,"prepare_tag_palette_index",Mock(side_effect=RuntimeError("synthetic palette failure")))
    assert page.save_tag()
    assert TagDatabase(path).tags[record.id].notes=="durable despite palette failure"
    assert page.tags.tags[record.id].notes=="durable despite palette failure"
    assert not page._tag_save_pending and page._tag_save_task is None and page.isEnabled()
    source.refresh_system_knowledge.assert_called_once()
    page._active_tag_source_editor=None;source.close()


def test_finished_category_refresh_does_not_retain_task_cycle(workspace):
    import weakref
    app,page,path,tasks=workspace
    page._queue_category_workspace_refresh();app.processEvents()
    task=tasks.pop();reference=weakref.ref(task)
    task.run();del task
    assert reference() is None
    assert not page._category_refresh_pending


def test_stale_owner_preparation_cannot_release_a_replacement_save(workspace,monkeypatch):
    import time
    import core.tag_record_save as save_module
    app,page,_path,_=workspace
    original=save_module.prepare_created_tag_adoption_steps
    def paused(*args,**kwargs):
        time.sleep(0.01)
        yield
        return (yield from original(*args,**kwargs))
    monkeypatch.setattr(save_module,"prepare_created_tag_adoption_steps",paused)
    finishes=[];page.state.finish_long_operation=finishes.append
    page.new_tag();page.tag_name.setText("stale queued owner")
    completed=Mock()
    assert page.save_tag(on_saved=completed)
    old_task=page._tag_save_task
    assert old_task is not None and old_task.adoption_cleanup is not None
    replacement=SimpleNamespace()
    page._tag_save_task=replacement
    try:
        app.processEvents()
        assert page._tag_save_task is replacement
        assert old_task.adoption_cleanup is None
        assert not finishes
        completed.assert_not_called()
    finally:
        page._tag_save_task=None
        page.setEnabled(True)


@pytest.mark.parametrize("changed_source",("tags","categories","foundation","default_relationships","user_relationships"))
def test_recovery_delivery_rechecks_its_loaded_sources(workspace,monkeypatch,changed_source):
    app,page,path,_=workspace
    pending=[];page.pool=SimpleNamespace(start=pending.append)
    tag=next(iter(page.tags.tags.values()))
    page.show_tag(page.tag_model.index_for_id(tag.id))
    page.tag_notes.setPlainText("Preserve this recovery draft")
    assert page._save_tag(auto=True)
    path.write_bytes(path.read_bytes()+b"\n")
    pending.pop(0).run()
    recovery=pending.pop(0)
    result=recovery.callable()
    database,services=result
    target={
        "tags":path,
        "categories":database._categories.user_path,
        "foundation":services["foundation_snapshot"].modifiers_path,
        "default_relationships":services["relationship_workspace"].default_store.path,
        "user_relationships":services["relationship_workspace"].user_store.path,
    }[changed_source]
    assert target.resolve().is_relative_to(path.parent.parent.resolve())
    target.write_bytes((target.read_bytes() if target.exists() else b"{}")+b"\n")
    adopt=Mock(wraps=page._adopt_tag_save_authority)
    monkeypatch.setattr(page,"_adopt_tag_save_authority",adopt)
    recovery.signals.complete.emit(result)
    adopt.assert_not_called()
    assert page.tag_notes.toPlainText()=="Preserve this recovery draft"
    assert page._tag_save_task is None and page._tag_save_pending and page.isEnabled()
    assert "sources changed during recovery" in page.tag_save_status.text()

def test_tag_dialog_batches_name_category_and_notes_until_save(workspace,monkeypatch):
    from PySide6.QtWidgets import QDialog,QDialogButtonBox,QPushButton
    from core import TagDatabase
    app,page,path,_=workspace
    record=next(iter(page.tags.tags.values()))
    page.show_tag(page.tag_model.index_for_id(record.id))
    before=path.read_bytes(); notices=[]
    monkeypatch.setattr(page,'_offer_rename_image_update',lambda *a,**k:None)
    monkeypatch.setattr(page,'_confirm_alias_additions',Mock(side_effect=AssertionError('Old preferred name needs no new identity review')))
    original=page._start_tag_record_save
    def submit(*args,**kwargs):
        notices.append(args[0]); return original(*args,**kwargs)
    monkeypatch.setattr(page,'_start_tag_record_save',submit)
    def edit(dialog):
        assert page._tag_dialog_batch_edit
        page.tag_name.setText('renamed synthetic character')
        page.tag_name.editingFinished.emit()
        page._fill_category_combo(page.tag_category,'uncategorized')
        page._save_tag_control_change()
        page.tag_notes.setPlainText('Combined details')
        page.tag_notes.editingFinished.emit()
        app.processEvents()
        assert path.read_bytes()==before and not notices
        buttons=dialog.findChild(QDialogButtonBox)
        next(b for b in buttons.findChildren(QPushButton) if b.text()=='Save Tag').click()
        _finish_tag_save(page)
        assert len(notices)==1
        saved=TagDatabase(path).tags[record.id]
        assert saved.display=='renamed synthetic character'
        assert saved.category=='uncategorized' and saved.notes=='Combined details'
        assert record.display in page.tags.identity_names(page.tags.tags[record.id])
        dialog.accept(); return dialog.result()
    monkeypatch.setattr(QDialog,'exec',edit)
    page._show_tag_editor_dialog('Edit synthetic Tag')
    assert not page._tag_dialog_batch_edit


def test_alias_review_cannot_start_a_nested_tag_save(workspace,monkeypatch):
    app,page,path,_=workspace
    record=next(iter(page.tags.tags.values()))
    page.show_tag(page.tag_model.index_for_id(record.id))
    page.tag_aliases.set_values(('reviewed synthetic alias',))
    page._tag_relationship_dirty_fields.add('aliases')
    calls=[]
    def review(*args,**kwargs):
        calls.append(1)
        assert not page._save_tag(auto=True)
        assert page._tag_save_task is None
        return True
    monkeypatch.setattr(page,'_confirm_alias_additions',review)
    assert page._save_tag(auto=True)
    _finish_tag_save(page)
    assert calls==[1]
    assert 'reviewed synthetic alias' in page.tags.identity_names(page.tags.tags[record.id])


def test_direct_tag_category_save_publishes_only_scoped_dependencies(workspace):
    app,page,path,_=workspace
    record=next(iter(page.tags.tags.values()))
    page.show_tag(page.tag_model.index_for_id(record.id))
    events=[]; broad=[]; scoped=[]
    page.state.events.subscribe('knowledge_changed',lambda **event:events.append(event))
    page.data_changed.connect(lambda:broad.append(True))
    page.scoped_data_changed.connect(scoped.append)
    page._loading_tag_editor=True
    page._fill_category_combo(page.tag_category,'uncategorized')
    page._loading_tag_editor=False
    assert page._save_tag(auto=True)
    _finish_tag_save(page)
    assert len(events)==1 and events[0]['complete'] is True
    assert events[0]['dependency_kind']=='tag_policy' and events[0]['tag_ids']==(record.id,)
    assert scoped and not broad


def test_new_tag_creation_rechecks_previously_unknown_cached_name(workspace,monkeypatch,tmp_path):
    from core.dataset_index import DatasetIndex
    app,page,path,_=workspace
    image=tmp_path/'new-image.png'; image.write_bytes(b'synthetic')
    index=DatasetIndex(tmp_path,tmp_path/'image-index')
    index.put(image,['new synthetic character'])
    monkeypatch.setattr(index,'all_records',Mock(side_effect=AssertionError('Creation must use name index')))
    page.state.dataset.index=index
    events=[];page.state.events.subscribe('knowledge_changed',lambda **event:events.append(event))
    page.new_tag();page.tag_name.setText('new synthetic character')
    assert page.save_tag()
    _finish_tag_save(page)
    assert len(events)==1 and events[0]['dependency_kind']=='tag_identity'
    assert events[0]['complete'] is True
    assert str(image) in tuple(map(str,events[0]['images']))
    index.all_records.assert_not_called()

@pytest.mark.parametrize('stale',[False,True])
def test_optional_character_alias_refresh_runs_in_background_with_exact_names(workspace,monkeypatch,stale):
    from types import SimpleNamespace
    import qt_app.knowledge_page as module
    app,page,_,_=workspace
    token=['synthetic',9,1]; queries=[]; tasks=[]; events=[]
    def query(groups,match_all,**kwargs):
        queries.append(groups)
        if stale:token[-1]+=1
        return ('previously-unknown.png',),{}
    index=SimpleNamespace(evidence_snapshot_token=lambda:tuple(token),query_evidence_groups=query)
    page.state.dataset=SimpleNamespace(index=index)
    monkeypatch.setattr(page,'_queue_category_workspace_refresh',Mock())
    monkeypatch.setattr(module,'QThreadPool',SimpleNamespace(globalInstance=lambda:SimpleNamespace(start=tasks.append)))
    page.state.events.subscribe('knowledge_changed',lambda **values:events.append(values))
    page._queue_identity_dependency_refresh(('new-character','former-owner'),('new alias',))
    assert not queries and not events
    assert len(tasks)==1
    tasks[0].run(); app.processEvents()
    assert len(events)==1 and events[0]['complete'] is (not stale)
    assert events[0]['tag_ids']==('new-character','former-owner')
    assert events[0]['images']==(() if stale else ('previously-unknown.png',))
    assert not page._identity_refresh_tasks
