"""Synthetic production preparation -> Dataset -> selective UI restore -> restart."""
from pathlib import Path
from types import MethodType, SimpleNamespace
from unittest.mock import Mock

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from core.annotation import GenerationRecord
from core import AIEvidence,OperationJournal,PreferredCaptionPreparationService
from core.ai_interrogation import hash_image
from core.background_jobs import BackgroundJobManager
from core.history_configuration import HistoryConfigurationService
from core.history_workflow import HistoryCaptureOperation
from core.image_record import ImageRecord
from core.preparation_workflow import UnifiedPreparationService
from core.settings import AppSettings
from qt_app.dataset_page import DatasetPage
from qt_app.history_workflow import close_history_dialogs
from test_history_preparation import Backend, rig, options, AIInterrogationService
from test_history_versions_ui import settle


def _page(rig, jobs, refreshed):
    page=QWidget()
    page.state=SimpleNamespace(history_configuration=rig.configuration,
        knowledge=rig.knowledge,jobs=jobs,finish_long_operation=Mock())
    page.settings=rig.configuration.settings
    page.characters=None
    page.current_path=rig.images[-1]
    page.selected_paths=lambda:[rig.images[-1]]
    page._shutdown_requested=False
    page._history_refresh_tasks=[]
    page._history_restored=lambda images:refreshed.append(tuple(images))
    page._queue_data_editor_load=Mock()
    page._history_admission_failed=Mock()
    page._notify_background_work_finished=Mock()
    page._finish_preparation_editor=Mock(return_value=None)
    page._refresh_preparation_paths=Mock()
    page.update_selection_controls=Mock()
    page.cancel_projection_button=Mock()
    page.preparation_controls=Mock()
    page.header=Mock()
    for name in ('_remember_history_target','_review_history_target','open_saved_history'):
        setattr(page,name,MethodType(getattr(DatasetPage,name),page))
    return page


def _load_all(scope, dialog):
    settle(scope,dialog,30)
    while dialog.next_page.isEnabled():
        dialog.next_page.click()
        settle(scope,dialog,30)
    assert dialog._metadata_complete,dialog.status.text()


def _restore_descriptions(scope, dialog, selected_operations):
    selected=set()
    # Select exact operation members from the actual shared Changes tree.
    for index in range(dialog.changes.topLevelItemCount()):
        group=dialog.changes.topLevelItem(index)
        for child_index in range(group.childCount()):
            child=group.child(child_index)
            selection=child.data(0,Qt.UserRole)
            if selection and selected_operations.get(selection.image)==selection.operation_id:
                child.setCheckState(0,Qt.Checked)
                selected.add(selection.image)
    assert selected==set(selected_operations)
    scope.settle(2)
    # Caption preparation changes linked evidence decisions. Review that valid
    # companion explicitly; raw/model evidence must remain identical.
    for index in range(dialog.additional.count()):
        item=dialog.additional.item(index)
        if item.data(Qt.UserRole)=='decisions':item.setCheckState(Qt.Checked)
    dialog.compare_button.click()
    settle(scope,dialog,30)
    assert dialog.comparison.rowCount()==14,dialog.status.text()
    assert sum(dialog.comparison.item(row,1).text()=='Descriptions' for row in range(14))==7
    for row in range(14):
        choice=dialog.comparison.cellWidget(row,6)
        choice.setCurrentIndex(choice.findData('historical'))
    dialog.review_choices.click()
    settle(scope,dialog,30)
    assert dialog.apply_button.isEnabled(),dialog.status.text()
    outcomes=[]
    dialog.restorationFinished.connect(lambda result:outcomes.extend(result))
    dialog.apply_button.click()
    settle(scope,dialog,30)
    assert len(outcomes)==7 and all(item.status=='complete' for item in outcomes),outcomes
    return outcomes


def test_preparation_of_100_selectively_restores_7_through_page_and_restart(rig,qt_test_scope,monkeypatch):
    import qt_app.dataset_page as module
    # Model output is synthetic; the production preparation/capture/writer runs.
    images=tuple(rig.images[0].parent/f'journey-{index:03d}.png' for index in range(100))
    rig.images=images
    evidence={}
    for index,image in enumerate(images):
        image.write_bytes(b'Synthetic connected image identity '+str(index).encode())
        record=ImageRecord(image)
        record.annotation.plain_language=[f'Original description {index}.']
        record.annotation.ai_evidence=[AIEvidence(id=f'prior-{index}',
            model_id='synthetic/prior-captioner',model_revision='synthetic-v0',
            kind='plain_language',image_hash=hash_image(image),
            plain_language=f'Original description {index}.',
            decisions={'plain_language':'accepted'})]
        record.annotation.source.update(generation_job=f'synthetic-job-{index}',
            request_fingerprint='a'*64,source_image_sha256='b'*64)
        generation=GenerationRecord(id=f'synthetic-job-{index}',source='synthetic',
            seed=index,raw='Exact synthetic generator evidence\nUnknownKey: retained')
        generation.extra_fields['collectigen_execution']={
            'source_image_sha256':'b'*64,'media_task':'img2img',
            'resources':[{'sha256':'c'*64,'role':'checkpoint'}]}
        record.annotation.generation_records=[generation]
        record.annotation.extra_fields['future_authority']={'keep':[None,False,index]}
        record.save_sidecar(force=True)
        evidence[image]=(generation.to_dict(),dict(record.annotation.source))
    backend=Backend('synthetic/captioner','plain_language')
    # Evidence collection precedes this explicitly selected preparation operation.
    # A different raw evidence set is a legitimate held restoration boundary.
    AIInterrogationService().analyze_batch(images,backend)
    operation=HistoryCaptureOperation(rig.configuration,images,
        operation_kind='unified_image_preparation',reason='Synthetic connected workflow')
    preferred=PreferredCaptionPreparationService(OperationJournal(rig.root/'synthetic-legacy.jsonl'),
        lambda record:backend.evidence_identity())
    service=UnifiedPreparationService(rig.knowledge,AIInterrogationService(),preferred_caption_service=preferred)
    run=service.run(images,options(prepare_preferred_descriptions=True),history_operation=operation)
    assert not run.errors and run.preferred_descriptions_applied==100,run.errors
    assert len(run.history_coverage)==100
    later=HistoryCaptureOperation(rig.configuration,images,operation_kind='later_tag_edit')
    for image in images:
        record=ImageRecord(image,history_context=later.context_for(image))
        record.annotation.sdxl_tags=['later unrelated Tag']
        record.save_sidecar(force=True)
    before={image:image.with_suffix('.tags.json').read_bytes() for image in images}
    jobs=BackgroundJobManager(); refreshed=[]
    page=_page(rig,jobs,refreshed)
    monkeypatch.setattr(module,'should_show_preparation_results',lambda result:False)
    result=run.as_page_result();result['skip_followup_state_scan']=True
    DatasetPage.preparation_complete(page,result)
    assert page._preparation_history_target==(images,operation.operation_id)
    chosen=images[:7]
    try:
        dialog=DatasetPage.undo_preparation(page)
        assert dialog is not None
        _load_all(qt_test_scope,dialog)
        assert len(dialog.browser.members)==100 and dialog.browser.operation_target==operation.operation_id
        outcomes=_restore_descriptions(qt_test_scope,dialog,dict.fromkeys(chosen,operation.operation_id))
        assert refreshed==[chosen]
        restore_operations={}
        for item in outcomes:
            context=later.context_for(item.image)
            restore_operations[item.image]=context.store.version(context.entity,item.version_id).operation_id
        for index,image in enumerate(images):
            record=ImageRecord(image)
            assert record.annotation.sdxl_tags==['later unrelated Tag']
            assert record.annotation.generation_records[0].to_dict()==evidence[image][0]
            assert all(record.annotation.source[key]==value for key,value in evidence[image][1].items())
            assert record.annotation.extra_fields['future_authority']=={'keep':[None,False,index]}
            if image in chosen:assert record.annotation.plain_language==[f'Original description {index}.']
            else:assert record.sidecar_path.read_bytes()==before[image]
        close_history_dialogs(page);qt_test_scope.settle(2);page.close()
        # Reconstruct settings, configuration, page, browser and stores from disk.
        settings=AppSettings._from_bytes(rig.settings_path.read_bytes())
        rig.configuration=HistoryConfigurationService(settings,settings_path=rig.settings_path)
        page=_page(rig,jobs,refreshed)
        dialog=page.open_saved_history(paths=chosen)
        _load_all(qt_test_scope,dialog)
        _restore_descriptions(qt_test_scope,dialog,restore_operations)
        for image in chosen:
            record=ImageRecord(image)
            assert record.annotation.plain_language==['A person with blue eyes.']
            assert record.annotation.sdxl_tags==['later unrelated Tag']
            assert record.annotation.generation_records[0].to_dict()==evidence[image][0]
        assert all(image.with_suffix('.tags.json').read_bytes()==before[image] for image in images[7:])
    finally:
        close_history_dialogs(page);qt_test_scope.settle(2);page.close();jobs.shutdown()
