"""Shared AI and preferred-description UI uses one exact native operation."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from test_history_preparation import rig, capture, Backend


class ImmediatePool:
    def start(self,task):task.run()


def ai_dialog(rig,monkeypatch,**kwargs):
    from core import AIInterrogationService,OperationJournal
    from qt_app import ai_run_dialog as module
    backend=Backend()
    monkeypatch.setattr(module,'configured_wd_backends',lambda settings:[backend])
    monkeypatch.setattr(module,'ensure_capability',lambda *a,**k:True)
    state=SimpleNamespace(knowledge=rig.knowledge,ai=AIInterrogationService(),
        begin_long_operation=Mock(return_value=(True,'')),update_long_operation=Mock(),
        finish_long_operation=Mock(),request_long_operation_cancel=Mock())
    dialog=module.RunAIDialog(state,rig.configuration.settings,rig.images[:2],owner='dataset',
        scope='selection',preselect='tags',pool=ImmediatePool(),
        journal=OperationJournal(rig.root/'unused-ai-legacy.jsonl'),**kwargs)
    return dialog,backend


def test_ai_native_capture_once_and_exact_review_after_partial_completion(qt_test_scope,rig,monkeypatch):
    operation=capture(rig,rig.images[:2]); factory=Mock(return_value=operation); opened=[]
    dialog,backend=ai_dialog(rig,monkeypatch,history_operation_factory=factory,
        history_opener=lambda *args:opened.append(args))
    context=operation.context_for(rig.images[1])
    commit=context.store.commit
    def interrupted(intent):
        if intent.entity==context.entity:raise OSError('Synthetic interrupted receipt')
        return commit(intent)
    monkeypatch.setattr(context.store,'commit',interrupted)
    qt_test_scope.show(dialog,size=(1080,740)); dialog._start()
    assert factory.call_count==1 and dialog.result_data.history_interrupted
    assert dialog._task is None and dialog.history_button.isVisible()
    assert 'recovery' in dialog.summary.text()
    dialog.images=[rig.images[2]]
    dialog.history_button.click()
    assert opened==[(rig.images[:2],operation.operation_id)]
    assert not dialog.journal.path.exists()


def test_ai_admission_failure_precedes_capability_and_execution(qt_test_scope,rig,monkeypatch):
    from qt_app import ai_run_dialog as module
    def held(images):raise ValueError('Binding needs review')
    dialog,backend=ai_dialog(rig,monkeypatch,history_operation_factory=held)
    monkeypatch.setattr(module,'ensure_capability',lambda *a,**k:pytest.fail('Capability work before admission'))
    qt_test_scope.show(dialog,size=(1080,740)); dialog._start()
    assert 'No AI run started' in dialog.summary.text()
    assert backend.calls==0 and dialog._task is None
    dialog.state.begin_long_operation.assert_not_called()


def preferred_dialog(rig,monkeypatch,**kwargs):
    from core import AIInterrogationService,OperationJournal,PreferredCaptionPreparationService
    from qt_app import preferred_caption_preparation_dialog as module
    backend=Backend(kind='plain_language')
    AIInterrogationService().analyze_batch(rig.images[:2],backend)
    service=PreferredCaptionPreparationService(OperationJournal(rig.root/'unused-preferred.jsonl'),lambda rec:backend.evidence_identity())
    monkeypatch.setattr(module.QTimer,'singleShot',lambda *args:None)
    dialog=module.PreferredCaptionPreparationDialog(service,rig.images[:2],pool=ImmediatePool(),**kwargs)
    return dialog,service


def test_preferred_reuses_preview_operation_and_never_legacy_recovers_or_undoes(qt_test_scope,rig,monkeypatch):
    operation=capture(rig,rig.images[:2]); factory=Mock(return_value=operation); opened=[]
    dialog,service=preferred_dialog(rig,monkeypatch,history_operation_factory=factory,
        history_opener=lambda *args:opened.append(args))
    monkeypatch.setattr(service,'recover_interrupted',lambda:pytest.fail('Native legacy recovery'))
    monkeypatch.setattr(service,'undo',lambda *a,**k:pytest.fail('Blind saved Undo'))
    qt_test_scope.show(dialog,size=(1080,740)); dialog._start_preview()
    assert dialog.preview.actionable==2 and dialog.apply_button.isEnabled()
    dialog._apply()
    assert dialog.result.changed==2 and factory.call_count==1
    assert dialog.result.history_operation_id==operation.operation_id
    dialog.images=rig.images[2:]; dialog._undo()
    assert opened==[(rig.images[:2],operation.operation_id)]
    assert not service.journal.path.exists()


def test_preferred_interruption_reports_saved_and_uncertain_images(qt_test_scope,rig,monkeypatch):
    operation=capture(rig,rig.images[:2]); opened=[]
    dialog,service=preferred_dialog(rig,monkeypatch,history_operation_factory=lambda images:operation,
        history_opener=lambda *args:opened.append(args))
    qt_test_scope.show(dialog,size=(1080,740)); dialog._start_preview()
    context=operation.context_for(rig.images[1])
    commit=context.store.commit
    def interrupted(intent):
        if intent.entity==context.entity:raise OSError('Synthetic interrupted receipt')
        return commit(intent)
    monkeypatch.setattr(context.store,'commit',interrupted)
    dialog._apply()
    assert dialog.result.history_interrupted
    assert dialog.changed_paths()==rig.images[:2]
    assert dialog.details.topLevelItem(0).text(1)=='Saved'
    assert dialog.details.topLevelItem(1).text(1)=='Recovery required'
    assert 'recovery' in dialog.heading.text() and dialog.undo_button.isVisible()
    dialog._undo(); assert opened==[(rig.images[:2],operation.operation_id)]


def test_preferred_cancelled_signal_drains_and_exposes_exact_recovery(qt_test_scope,rig,monkeypatch):
    operation=capture(rig,rig.images[:2]); opened=[]
    dialog,service=preferred_dialog(rig,monkeypatch,history_operation_factory=lambda images:operation,
        history_opener=lambda *args:opened.append(args))
    def cancelled(*a,**k):raise InterruptedError('Synthetic cancellation')
    monkeypatch.setattr(service,'preview',cancelled)
    qt_test_scope.show(dialog,size=(1080,740)); dialog._start_preview()
    assert dialog._task is None and dialog.cancel_button.isEnabled()
    assert not dialog.apply_button.isEnabled() and dialog.undo_button.isVisible()
    dialog._undo(); assert opened==[(rig.images[:2],operation.operation_id)]


def test_preferred_admission_failure_does_no_source_or_legacy_work(qt_test_scope,rig,monkeypatch):
    from qt_app import preferred_caption_preparation_dialog as module
    monkeypatch.setattr(module.QTimer,'singleShot',lambda *args:None)
    def held(images):raise ValueError('Binding needs review')
    service=Mock()
    dialog=module.PreferredCaptionPreparationDialog(service,rig.images,history_operation_factory=held)
    qt_test_scope.show(dialog,size=(1080,740)); dialog._start_preview()
    assert 'No preparation changes started' in dialog.summary.text()
    service.preview.assert_not_called(); service.recover_interrupted.assert_not_called()


def test_preferred_close_requests_cancellation_without_destroying_busy_dialog(qt_test_scope,rig,monkeypatch):
    dialog,_service=preferred_dialog(rig,monkeypatch)
    qt_test_scope.show(dialog,size=(1080,740))
    task=Mock(); dialog._task=task
    dialog.reject()
    task.cancel.assert_called_once()
    assert dialog.isVisible() and dialog._task is task
    dialog._cancelled()
    assert dialog.cancel_button.isEnabled()
    dialog.reject(); assert not dialog.isVisible()
