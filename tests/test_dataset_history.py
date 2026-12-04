"""Exact Dataset history scope, saved writes, admission and refresh lifecycle."""
from pathlib import Path
from types import SimpleNamespace, MethodType
from unittest.mock import Mock

import pytest

from test_history_preparation import rig, capture


def page_rig(rig):
    from qt_app.dataset_page import DatasetPage
    page=SimpleNamespace(
        state=SimpleNamespace(history_configuration=rig.configuration,knowledge=rig.knowledge,events=Mock()),
        settings=rig.configuration.settings,characters=None,dataset=SimpleNamespace(index=None),
        current_path=rig.images[0],current_record=None,batch_selected={str(rig.images[1])},
        undo_button=Mock(),undo_batch_button=Mock(),preparation_controls=Mock(),
        header=Mock(),overview=Mock(),pool=Mock(),_history_refresh_tasks=[],_readiness_cache={},
        _invalidate_inspection_cache=Mock(),_refresh_cached_workflow_state=Mock(),
        _publish_editor_image_data_changed=Mock(),inspect_image=Mock(),render_page=Mock(),
        _notify_background_work_finished=Mock(),_history_admission_failed=Mock(),
        _reassess_current_issue_state=Mock(),_queue_data_editor_load=Mock(),
        selected_paths=lambda:[rig.images[1]],
    )
    for name in ('_history_record','_remember_history_target','_review_history_target','open_saved_history','_history_restored'):
        setattr(page,name,MethodType(getattr(DatasetPage,name),page))
    return page


@pytest.mark.parametrize('kind,action',[('edit','undo_edit'),('batch','undo_batch'),('preparation','undo_preparation')])
def test_saved_review_keeps_exact_operation_after_navigation(rig,monkeypatch,kind,action):
    from qt_app import dataset_page as module
    page=page_rig(rig); opened=[]
    monkeypatch.setattr(module,'open_history',lambda page,images,**kwargs:opened.append((images,kwargs)))
    selected=[rig.images[0]]
    page._remember_history_target(kind,selected,'exact-saved-operation')
    selected.clear(); page.current_path=rig.images[2]
    getattr(module.DatasetPage,action)(page)
    assert opened[0][0]==rig.images[:1]
    assert opened[0][1]['operation_target']=='exact-saved-operation'
    assert page.batch_selected=={str(rig.images[1])}
    # Restart has no inferred/latest operation. General browsing remains explicit.
    setattr(page,f'_{kind}_history_target',None)
    messages=[]
    monkeypatch.setattr(module.QMessageBox,'information',lambda *args:messages.append(args[-1]))
    getattr(module.DatasetPage,action)(page)
    assert len(opened)==1 and 'no proven' in messages[0]
    page.open_saved_history()
    assert opened[-1][0]==rig.images[1:2] and opened[-1][1]['operation_target'] is None


@pytest.mark.parametrize("active", ["_active_editor","_preparation_task","_batch_task","_projection_task","_metadata_backup_task"])
def test_saved_history_holds_active_work_before_browser_or_retarget(rig,monkeypatch,active):
    from qt_app import dataset_page as module
    page=page_rig(rig)
    target=(rig.images[:1],"exact-before-navigation")
    page._edit_history_target=target
    setattr(page,active,object())
    opened=Mock();held=Mock()
    monkeypatch.setattr(module,"open_history",opened)
    monkeypatch.setattr(module,"show_operation_in_progress",held)
    page._review_history_target("edit")
    opened.assert_not_called();held.assert_called_once()
    assert page._edit_history_target==target


def test_saved_description_saves_native_version_and_preserves_other_facts(rig):
    from core.image_record import ImageRecord
    page=page_rig(rig)
    record=ImageRecord(rig.images[0]); record.annotation.source['synthetic-unknown']={'kept':[1,2]}
    record.save_sidecar(force=True)
    operation=capture(rig,rig.images[:1])
    with page._history_record(rig.images[0],operation) as current:
        current.annotation.plain_language=["Confirmed description"]
        current.modified=True
        current.save_sidecar(force=True)
    page._remember_history_target('edit',rig.images[:1],operation.operation_id)
    saved=ImageRecord(rig.images[0])
    assert saved.annotation.review_status=='needs_review'
    assert saved.annotation.plain_language==["Confirmed description"]
    assert saved.annotation.source['synthetic-unknown']=={'kept':[1,2]}
    paths,opid=page._edit_history_target
    context=capture(rig,paths).context_for(paths[0])
    versions=context.store.query(context.entity,operation_id=opid,limit=20).versions
    assert any(version.origin=='save' for version in versions)
    page._history_admission_failed.assert_not_called()


def test_admission_holds_before_record_load_and_keeps_draft(rig,monkeypatch):
    from qt_app import dataset_page as module
    page=page_rig(rig); draft=object(); page.current_record=draft
    operation=capture(rig,rig.images[:1]); context=operation.context_for(rig.images[0])
    context.store.prepare(context.entity,None,b'{"pending":true}',operation_id=operation.operation_id)
    monkeypatch.setattr(module,'ImageRecord',lambda *a,**k:pytest.fail('Held source was read'))
    from core.image_knowledge_history import HistoryWriteInterrupted
    with pytest.raises(HistoryWriteInterrupted,match='recovery'):
        with page._history_record(rig.images[0],operation):pass
    assert page.current_record is draft
    page._history_admission_failed.assert_not_called()
    assert not rig.images[0].with_suffix('.tags.json').exists()


def test_interrupted_description_save_blocks_next_writer(rig,monkeypatch):
    from core.image_record import ImageRecord
    from core.image_knowledge_history import HistoryWriteInterrupted
    page=page_rig(rig); operation=capture(rig,rig.images[:1]); context=operation.context_for(rig.images[0])
    monkeypatch.setattr(context.store,'commit',Mock(side_effect=OSError('Synthetic completion interruption')))
    with pytest.raises(HistoryWriteInterrupted,match='interrupted'):
        with page._history_record(rig.images[0],operation) as record:
            record.annotation.plain_language=["Confirmed description"]
            record.modified=True
            record.save_sidecar(force=True)
    assert context.store.has_pending(context.entity)
    assert ImageRecord(rig.images[0]).annotation.plain_language==["Confirmed description"]
    with pytest.raises(HistoryWriteInterrupted,match='recovery'):
        with page._history_record(rig.images[0],operation):pytest.fail('Pending image admitted')


@pytest.mark.parametrize('shutdown',[False,True])
def test_restore_refresh_is_exact_and_drains_during_shutdown(rig,monkeypatch,shutdown):
    from qt_app import dataset_page as module
    page=page_rig(rig); page._shutdown_requested=shutdown
    tasks=[]
    monkeypatch.setattr(module,'start_qt_delivery_task',lambda pool,task:tasks.append(task))
    page._history_restored(rig.images[:1])
    assert len(page._history_refresh_tasks)==1
    assert module.DatasetPage.has_active_background_work(page)
    tasks[0].run()
    assert not page._history_refresh_tasks
    page._notify_background_work_finished.assert_called_once()
    assert page.batch_selected=={str(rig.images[1])}
    if shutdown:
        page.inspect_image.assert_not_called(); page.state.events.publish.assert_not_called()
    else:
        assert page.inspect_image.call_args.args[0]==str(rig.images[0])
        page.state.events.publish.assert_called_once_with('image_data_changed',images=(str(rig.images[0]),),source='saved_history')


@pytest.mark.parametrize('queue',[False,True])
def test_editor_background_load_carries_exact_context_without_recovering(rig,monkeypatch,queue):
    from qt_app import dataset_page as module
    page=page_rig(rig); operation=capture(rig,rig.images[:1]); loaded=[]
    page._editor_load_generation=1; page._editor_queue_index=0; page.cards={}
    page._invalidate_editor_load=Mock(); page._editor_view_token=lambda:('synthetic',False)
    page._gallery_editor_loaded=loaded.append; page._gallery_editor_failed=Mock()
    monkeypatch.setattr(module.DatasetPage,'_storage_availability',lambda *a:None)
    monkeypatch.setattr(module,'capture_operation',lambda *a,**k:operation)
    monkeypatch.setattr(module,'prepare_image_data_editor_context',lambda *a:None)
    monkeypatch.setattr(module,'ImageEvidenceInspector',lambda **k:SimpleNamespace(inspect=lambda p:None))
    module.DatasetPage._queue_data_editor_load(page,rig.images[0],queue=queue)
    page.pool.start.call_args.args[0].run()
    assert loaded[0][2] is queue
    assert loaded[0][5].history_context is operation.context_for(rig.images[0])
    assert not rig.images[0].with_suffix('.tags.json').exists()


def test_batch_partial_save_keeps_exact_group_and_does_not_apply_search_exceptions(rig,monkeypatch):
    from core.image_record import ImageRecord
    from qt_app import dataset_page as module
    page=page_rig(rig); operation=capture(rig,rig.images[:2]); outputs=[]; tasks=[]
    for image in rig.images[:2]:
        record=ImageRecord(image); record.annotation.sdxl_tags=['blue eyes']; record.save_sidecar(force=True)
    page._batch_task=None; page.batch_mode='verify'; page.batch_search=SimpleNamespace(target='blue eyes')
    page.batch_selected={str(path) for path in rig.images[:2]}
    page._visible_batch_paths=lambda:rig.images
    page._exception_storage_ready=lambda:True; page._update_search_exceptions=Mock()
    page.state.begin_long_operation=Mock(return_value=(True,'')); page.state.update_long_operation=Mock()
    page.apply_batch_button=Mock(); page.cancel_projection_button=Mock(); page.update_selection_controls=Mock()
    page._batch_apply_complete=lambda result,*a:outputs.append(result)
    page._batch_task_cancelled=Mock(); page._batch_task_failed=Mock()
    monkeypatch.setattr(module.QMessageBox,'question',lambda *a:module.QMessageBox.Yes)
    monkeypatch.setattr(module,'capture_operation',lambda *a,**k:operation)
    monkeypatch.setattr(module,'start_qt_delivery_task',lambda pool,task:tasks.append(task))
    context=operation.context_for(rig.images[1]); commit=context.store.commit
    def interrupted(intent):
        if intent.entity==context.entity:raise OSError('Synthetic second receipt failure')
        return commit(intent)
    monkeypatch.setattr(context.store,'commit',interrupted)
    module.DatasetPage.apply_batch_page(page)
    tasks[0].run()
    assert outputs[0]['history_interrupted']
    assert outputs[0]['history_operation_id']==operation.operation_id
    assert outputs[0]['history_paths']==rig.images[:2]
    assert len(outputs[0]['records'])==1
    page._update_search_exceptions.assert_not_called()
    assert context.store.has_pending(context.entity)
    assert not ImageRecord(rig.images[0]).annotation.sdxl_tags


def test_unconfigured_immediate_edit_does_not_reuse_an_older_context(rig):
    from core.image_record import ImageRecord
    page=page_rig(rig); record=ImageRecord(rig.images[0],history_context=capture(rig).context_for(rig.images[0]))
    with page._history_record(record.image_path,None,record) as admitted:
        assert admitted is record and admitted.history_context is None


@pytest.mark.parametrize('image_local',[False,True])
def test_exception_authorities_remain_separate_when_search_store_fails(rig,monkeypatch,image_local):
    from core.image_record import ImageRecord
    from qt_app import dataset_page as module
    page=page_rig(rig); record=ImageRecord(rig.images[0])
    record.annotation.source['accepted_conflict_rules']=['synthetic-rule']; record.save_sidecar(force=True)
    before=record.sidecar_path.read_bytes() if hasattr(record,'sidecar_path') else rig.images[0].with_suffix('.tags.json').read_bytes()
    page.current_record=record; page.conflicts=SimpleNamespace(rules=[])
    page._search_exception_label=module.DatasetPage._search_exception_label
    page._exception_storage_ready=lambda:True; page._library_context_for=lambda image:(rig.root,'synthetic')
    page.exceptions=SimpleNamespace(searches_for_image=lambda *a:['synthetic-search'],forget_image=Mock(side_effect=OSError('Synthetic external store failure')))
    choices=[('missing_search','synthetic-search')]+([('conflict_rule','synthetic-rule')] if image_local else [])
    monkeypatch.setattr(module.DatasetPage,'_storage_scope_ready',lambda *a,**k:True)
    monkeypatch.setattr(module,'_ExceptionDialog',lambda *a:SimpleNamespace(exec=lambda:module.QDialog.Accepted,selected=lambda:choices))
    warnings=[]
    monkeypatch.setattr(module.QMessageBox,'warning',lambda *args:warnings.append(args[-1]))
    if not image_local:
        monkeypatch.setattr(module,'capture_operation',lambda *a,**k:pytest.fail('Separate search decision enrolled image history'))
    module.DatasetPage.manage_exceptions(page)
    assert 'separate hidden-search' in warnings[0]
    if image_local:
        assert 'Image-local decisions were saved' in warnings[0]
        assert ImageRecord(rig.images[0]).annotation.source['accepted_conflict_rules']==[]
        assert page._edit_history_target[0]==rig.images[:1]
    else:
        assert rig.images[0].with_suffix('.tags.json').read_bytes()==before
        assert 'were saved' not in warnings[0]
