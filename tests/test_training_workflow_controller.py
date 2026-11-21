"""Synthetic nonmodal integration and shutdown; no trainer or model reads."""
from copy import deepcopy
from dataclasses import replace
from threading import get_ident
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QWidget

from core.training_process import _bytes
from qt_app.training_workflow_controller import TrainingWorkflowController, _ResumeService, _RegistrationReview
from test_training_execution_setup_dialog import Service as PreparationService, package, locations
from test_training_run_dialog import Service as RunService, prepared, settle, jobs


def controller(scope, jobs, *, run_service=None, factory=None):
    parent = QWidget(); scope.show(parent)
    value = TrainingWorkflowController(jobs, parent, workflow_factory=factory, run_service=run_service)
    value._test_parent = parent
    return value


def run_window(value, tmp_path, registry=None):
    plan, contract = prepared(tmp_path)
    return value._run(SimpleNamespace(plan=plan, contract=contract), package(), registry or object(), object(), {})


def test_preparation_is_nonmodal_and_does_not_launch(qt_test_scope, jobs, tmp_path):
    service = PreparationService()
    value = controller(qt_test_scope, jobs, factory=lambda: service)
    dialog = value.prepare(package(), object(), object(), request={**locations(tmp_path), 'run_name':'watercolor', 'checkpoint_interval':0})
    qt_test_scope.settle()
    assert dialog.windowModality() == Qt.NonModal
    assert not service.calls and not value.has_active_background_work()
    requested=[]; value.packageReviewRequested.connect(requested.append)
    dialog.manual_button.click()
    assert requested and dialog not in value.dialogs


def test_review_snapshot_and_focus_are_limited_to_live_owned_dialogs(qt_test_scope, jobs, tmp_path, monkeypatch):
    value = controller(qt_test_scope, jobs, factory=PreparationService)
    changes = []
    value.workspaceChanged.connect(lambda: changes.append(value.open_reviews()))
    review = value.prepare(package(), object(), object())
    foreign = QDialog(value.parent()); qt_test_scope.show(foreign)
    assert changes == [(review,)]
    assert value.open_reviews() == (review,)
    assert isinstance(value.open_reviews(), tuple)

    raised = []
    monkeypatch.setattr(review, 'raise_', lambda: raised.append('raise'))
    monkeypatch.setattr(review, 'activateWindow', lambda: raised.append('activate'))
    assert not value.show_review(foreign) and not raised
    assert value.show_review(review) and raised == ['raise', 'activate']
    review.reject()
    assert value.open_reviews() == () and changes[-1] == ()
    assert not value.show_review(review) and raised == ['raise', 'activate']


def test_history_uses_one_controller_owned_review(qt_test_scope, jobs, monkeypatch):
    from qt_app import training_history_dialog

    class History(QDialog):
        openRunRequested = Signal(object, str)
        created = 0

        def __init__(self, _index, _jobs, parent):
            super().__init__(parent)
            type(self).created += 1

    monkeypatch.setattr(training_history_dialog, 'TrainingHistoryDialog', History)
    value = controller(qt_test_scope, jobs)
    value.run_index = object()
    changes = []
    value.workspaceChanged.connect(lambda: changes.append(True))
    first = value.history()
    second = value.history()
    assert first is second and History.created == 1
    assert value.open_reviews() == (first,) and len(changes) == 1
    first.reject()
    assert value.open_reviews() == () and len(changes) == 2


def test_empty_experiments_return_uses_training_prepare(qt_test_scope, jobs, monkeypatch):
    from qt_app import training_workspace

    value = controller(qt_test_scope, jobs)
    stage = SimpleNamespace(setCurrentIndex=lambda index: calls.append(("stage", index)))
    value.parent().training_page = SimpleNamespace(stages=stage)
    calls = []
    monkeypatch.setattr(training_workspace, "open_training_workspace",
        lambda shell: calls.append(("workspace", shell)) or True)
    value._return_to_training_prepare()
    assert calls == [("workspace", value.parent()), ("stage", 0)]


def test_retained_index_failure_is_visible_retryable_and_terminal_shutdown_delivery_survives(
        qt_test_scope, jobs, tmp_path, monkeypatch):
    from core.training_run_index import TrainingRunIndex
    from core import training_retained_history
    class Source(QDialog):
        reviewRetained = Signal(object)
        def __init__(self, parent):
            super().__init__(parent)
            self.status = QLabel('Prepared', self)
    calls = []
    def upsert(_index, kind, payload):
        calls.append((kind, payload))
        if len(calls) == 1:
            raise ValueError('synthetic index interruption')
        return object()
    monkeypatch.setattr(training_retained_history, 'upsert_retained_review', upsert)
    value = controller(qt_test_scope, jobs)
    value.run_index = TrainingRunIndex(tmp_path / 'state' / 'history.json')
    source = value._show(Source(value.parent()))
    source.reviewRetained.connect(lambda payload: value._queue_retained('anima', payload, source))
    payload = {'prepared': SimpleNamespace(plan=SimpleNamespace(run_id='a' * 32)),
        'outcome': None, 'registered': False}
    value._closing = True  # a terminal review can arrive while shutdown drains
    source.reviewRetained.emit(payload)
    settle(qt_test_scope, lambda: value._retained_task is None)
    assert len(calls) == 1 and 'synthetic index interruption' in value._retained_error
    value._closing = False
    history = value.history()
    assert history.retry_retained_button.isVisible()
    history.retry_retained_button.click()
    settle(qt_test_scope, lambda: value._retained_task is None)
    assert len(calls) == 2 and not value._retained_error
    assert not history.retry_retained_button.isVisible()


def test_shell_editor_preflight_keeps_cancelled_dirty_review_open(qt_test_scope, jobs):
    class Editor(QDialog):
        editorCloseReady = Signal()
        def __init__(self, parent):
            super().__init__(parent)
            self.dirty = True
            self.attempts = 0
        def has_unsaved_changes(self): return self.dirty
        def reject(self): self.attempts += 1  # simulated user Cancel
        def request_shell_close(self): self.reject()
    value = controller(qt_test_scope, jobs)
    editor = value._show(Editor(value.parent()))
    ready = []
    value.editorCloseReady.connect(lambda: ready.append(True))
    assert not value.confirm_editor_close()
    assert editor.isVisible() and editor.attempts == 1 and not value._closing and not ready
    editor.dirty = False
    assert value.confirm_editor_close() and editor.isVisible() and not value._closing
    editor.editorCloseReady.emit()
    assert ready == [True]


def test_experiments_reuses_owned_dialog_and_routes_clone(qt_test_scope,jobs,monkeypatch):
    from qt_app import training_experiments_dialog,training_workspace
    class Experiments(QDialog):
        openRunRequested=Signal(object,str)
        draftCreated=Signal(object)
        evaluationRequested=Signal(object)
        prepareRequested=Signal()
        def __init__(self,*args):super().__init__(args[-1])
    monkeypatch.setattr(training_experiments_dialog,'TrainingExperimentsDialog',Experiments)
    calls=[]
    monkeypatch.setattr(training_workspace,'open_training_workspace',lambda *a,**kw:calls.append(kw))
    value=controller(qt_test_scope,jobs);value.run_index=object()
    first=value.experiments();assert value.experiments() is first
    draft=object();first.draftCreated.emit(draft)
    assert calls==[{'draft':draft}]
    first.reject();assert first not in value.dialogs


@pytest.mark.parametrize("scoped", [False, True])
def test_evaluation_routes_exact_plan_without_overwriting_generate(qt_test_scope,jobs,monkeypatch,tmp_path,scoped):
    from qt_app import generation_workflow
    from test_training_evaluation import template
    fallback = tmp_path / "default"
    monkeypatch.setattr(generation_workflow, 'USER_DATA_DIR', fallback)
    value=controller(qt_test_scope,jobs)
    value.parent().state=SimpleNamespace(jobs=jobs,settings=None)
    host_root = tmp_path / "Manager" if scoped else fallback
    if scoped:
        value.parent().state.generation_data_root = host_root
    source=template()
    value.parent()._generation_dialog=SimpleNamespace(_closed=False,plan=source,_seed_input_valid=lambda:True)
    calls=[]
    monkeypatch.setattr(generation_workflow,'open_generation_workspace',lambda *a,**kw:calls.append(kw))
    dialog=value.evaluation('run-a');assert value.evaluation('run-a') is dialog
    assert dialog.service.root == host_root / "generation"
    assert dialog.template_provider() is source
    dialog.generationRequested.emit(source)
    assert calls==[{'force_new':True,'initial_plan':source}]
    assert value.parent()._generation_dialog.plan is source
    dialog.reject()


def test_saved_evaluation_return_and_generate_close_do_not_offer_hidden_template_actions(
        qt_test_scope, jobs, monkeypatch, tmp_path):
    from core import paths
    from core.generation_planning import save_plan
    from core.training_evaluation import create_evaluation
    from qt_app import generation_workflow
    from test_training_evaluation import template

    class Generate(QDialog):
        training_comparison_return_requested = Signal()
        workspace_closed = Signal()

        def __init__(self, parent):
            super().__init__(parent)
            self._closed = False
            self.plan = template()
            self.training_comparison_return = QPushButton(self)
            self.training_comparison_return_button = self.training_comparison_return

    monkeypatch.setattr(paths, 'USER_DATA_DIR', tmp_path)
    value = controller(qt_test_scope, jobs)
    value.parent().state = SimpleNamespace(jobs=jobs, settings=None)
    generate = qt_test_scope.show(Generate(value.parent()))
    monkeypatch.setattr(generation_workflow, 'open_generation_workspace',
                        lambda _parent, **kwargs: kwargs['on_opened'](generate))
    dialog = value.evaluation()
    dialog.open_generate.click()
    session = create_evaluation(generate.plan, prompts=['cube'], seeds=[42])
    path = tmp_path / 'saved-comparison.json'
    digest = save_plan(path, session)
    dialog._loaded((session, path, digest))
    assert not dialog.open_generate.isVisible()
    generate.training_comparison_return_requested.emit()
    qt_test_scope.settle(2)
    assert dialog.isVisible()
    assert 'saved comparison remains fixed' in dialog.status.text()
    assert dialog.refresh.hasFocus()
    generate.workspace_closed.emit()
    assert 'saved comparison remains fixed' in dialog.status.text()
    assert path.is_file() and dialog.session.to_dict() == session.to_dict()
    dialog.reject()


def test_evaluation_saved_batch_opens_fresh_generate_and_exact_group_without_submit(
        qt_test_scope, jobs, monkeypatch, tmp_path):
    from core import paths
    from core.generation_experiments import build_experiment, save_experiment
    from qt_app import generation_workflow
    from test_training_evaluation import template
    monkeypatch.setattr(paths, 'USER_DATA_DIR', tmp_path)
    value = controller(qt_test_scope, jobs)
    value.parent().state = SimpleNamespace(jobs=jobs, settings=None)
    origin = template()
    value.parent()._generation_dialog = SimpleNamespace(_closed=False, plan=origin,
        _seed_input_valid=lambda: True)
    group = build_experiment(origin, axis='seed', values=(11, 12))
    value.parent().state.generation_data_root = tmp_path
    path = tmp_path / 'generation' / 'experiments' / (group['id'] + '.json')
    path.parent.mkdir(parents=True)
    digest = save_experiment(path, group)
    opened = []
    experiment = SimpleNamespace(open_exact_group=lambda *args: (opened.append(args) or True))
    generated = SimpleNamespace(_experiment_dialog=experiment, runtime_allowed=True,
        open_experiment=lambda: None)
    calls = []
    def open_workspace(_parent, **kwargs):
        calls.append(kwargs)
        kwargs['on_opened'](generated)
    monkeypatch.setattr(generation_workflow, 'open_generation_workspace', open_workspace)
    dialog = value.evaluation('a' * 32)
    dialog.batchRequested.emit((group, path, digest))
    settle(qt_test_scope, lambda: value._batch_task is None)
    assert len(calls) == 1 and calls[0]['force_new']
    assert calls[0]['initial_plan'].digest == group['candidates'][0]['plan']['digest']
    assert opened == [(path, digest, group['id'])]
    assert value.parent()._generation_dialog.plan is origin
    dialog.reject()


def test_run_evaluation_requires_exact_selected_lora(qt_test_scope,jobs,monkeypatch,tmp_path):
    from qt_app import generation_workflow
    from core import paths
    from test_training_evaluation import template,lora
    monkeypatch.setattr(paths,'USER_DATA_DIR',tmp_path)
    value=controller(qt_test_scope,jobs)
    value.parent().state=SimpleNamespace(jobs=jobs,settings=None)
    value.parent()._generation_dialog=SimpleNamespace(_closed=False,plan=template(),_seed_input_valid=lambda:True)
    selected=lora().id
    dialog=value.evaluation('a'*32,selected)
    with pytest.raises(ValueError,match='selected training result'):
        dialog.template_provider()
    request=template().request.to_dict()
    request['resources'].append(lora().to_dict())
    value.parent()._generation_dialog.plan=template().revise({'resources':request['resources']},source='test',consequence='test')
    assert any(row.id==selected for row in dialog.template_provider().request.resources)
    dialog.reject()


def test_verified_run_validation_and_evaluation_are_connected(qt_test_scope,jobs,tmp_path,monkeypatch):
    from qt_app import training_validation_dialog,generation_workflow
    calls=[]
    class Validation(QDialog):
        def __init__(self,plan,contract,selected,_jobs,**kwargs):
            super().__init__(kwargs['parent']); calls.append((plan,contract,selected))
    monkeypatch.setattr(training_validation_dialog,'TrainingValidationDialog',Validation)
    opens=[]
    monkeypatch.setattr(generation_workflow,'open_generation_workspace',lambda *a,**kw:opens.append(kw))
    value=controller(qt_test_scope,jobs,run_service=RunService())
    run=run_window(value,tmp_path)
    assert not run.validation_button.isEnabled() and not run.evaluation_button.isEnabled()
    run.start_button.click();settle(qt_test_scope,lambda:run._task is None)
    run.validation_button.click()
    assert calls==[(run.plan,run.contract,run._outcome.verified)]
    run.evaluation_button.click()
    assert len(opens)==1 and opens[0]['resource_id']==run._outcome.resource_id and opens[0]['force_new']
    value.request_background_shutdown()


def test_validation_reopen_uses_selected_review_without_ui_file_reads(qt_test_scope,jobs,tmp_path,monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from qt_app.training_validation_dialog import TrainingValidationDialog
    selected=str(tmp_path/'validation-review.json');calls=[]
    monkeypatch.setattr(QFileDialog,'getOpenFileName',lambda *a:(selected,''))
    value=controller(qt_test_scope,jobs)
    dialog=QDialog(value.parent())
    monkeypatch.setattr(TrainingValidationDialog,'open_retained',lambda path,**kw:(calls.append((path,kw)) or dialog))
    assert value.open_validation() is dialog
    assert calls==[(selected,{'jobs':jobs,'parent':value.parent()})]
    value.request_background_shutdown()


@pytest.mark.parametrize('kind', ['validation', 'anima'])
def test_indexed_typed_review_reopens_exact_service_without_launch(
        qt_test_scope, jobs, tmp_path, monkeypatch, kind):
    from core import training_retained_history
    from core.training_run_index import TrainingRunRecord
    from qt_app.training_validation_dialog import TrainingValidationDialog
    from qt_app.training_anima_dialog import AnimaTrainingDialog
    selected = TrainingRunRecord('a' * 32, kind,
        str(tmp_path / 'review.json'), 'b' * 64, 'c' * 64,
        str(tmp_path / 'result'), sequence=1)
    checks = []
    monkeypatch.setattr(training_retained_history, 'check_retained_pointer',
        lambda index, record, revision: (checks.append((index, record, revision, get_ident())) or record))
    class Review(QDialog):
        reviewRetained = Signal(object)
        resourceRegistered = Signal(str)
    review = Review()
    opened = []
    if kind == 'validation':
        monkeypatch.setattr(TrainingValidationDialog, 'open_retained',
            lambda path, digest, **kwargs: (opened.append((path, digest, kwargs)) or review))
    else:
        monkeypatch.setattr(AnimaTrainingDialog, 'from_retained_review',
            lambda path, registry, _jobs, **kwargs: (opened.append((path, kwargs)) or review))
    value = controller(qt_test_scope, jobs)
    value.run_index = object()
    value._open_retained(selected, 'd' * 64)
    settle(qt_test_scope, lambda: value._pointer_task is None)
    assert checks and checks[0][:3] == (value.run_index, selected, 'd' * 64)
    assert checks[0][3] != get_ident()
    assert review in value.dialogs and getattr(review, '_history_pointer') == selected.run_id
    if kind == 'validation':
        assert opened[0][0:2] == (selected.review_path, selected.review_sha256)
    else:
        assert opened[0][0] == selected.review_path
        assert opened[0][1]['service'].open_review is not None


def test_focusing_active_run_does_not_cancel_it(qt_test_scope, jobs, tmp_path):
    service = RunService('cancelled'); service.wait = True
    value = controller(qt_test_scope, jobs, run_service=service)
    run = run_window(value, tmp_path)
    run.start_button.click()
    try:
        settle(qt_test_scope, service.entered.is_set)
        assert run in value.open_reviews() and value.show_review(run)
        assert value.has_active_background_work() and not service.cancel_seen.is_set()
        value.request_background_shutdown()
        settle(qt_test_scope, service.cancel_seen.is_set)
    finally:
        service.release.set()
        settle(qt_test_scope, lambda: not value.has_active_background_work())


def test_run_is_explicit_and_registered_lineage_dispatches_generation_plan_only(qt_test_scope, jobs, tmp_path, monkeypatch):
    from qt_app import generation_workflow
    opened=[]
    monkeypatch.setattr(generation_workflow,'open_generation_workspace',
                        lambda parent,**kwargs:opened.append((parent,kwargs)))
    service = RunService()
    value = controller(qt_test_scope, jobs, run_service=service)
    dialog = run_window(value, tmp_path)
    registered=[]; value.resourceRegistered.connect(registered.append)
    assert not service.calls and dialog.windowModality() == Qt.NonModal
    dialog.start_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert registered == ['sha256:'+'c'*64]
    assert dialog.generation_button.text() == 'View Result Lineage'
    dialog.generation_button.click()
    lineage = next(item for item in value.dialogs if item is not dialog)
    assert lineage.windowTitle() == 'Registered LoRA and Lineage'
    assert opened == [] and lineage in value.open_reviews()
    assert 'selected adapter preflight' in lineage.findChildren(QLabel)[0].text()
    generate=next(button for button in lineage.findChildren(type(dialog.generation_button))
                  if button.text()=='Open Generation Plan')
    generate.click()
    assert len(opened) == 1 and opened[0][0] is value.parent()
    assert opened[0][1]['resource_id'] == 'sha256:'+'c'*64
    assert opened[0][1]['selected_role'] == 'lora'
    assert lineage in value.open_reviews()
    opened[0][1]['on_opened'](object())
    assert lineage not in value.open_reviews()
    assert len(service.calls) == 1
    value.request_background_shutdown()


@pytest.mark.parametrize('outcome', ['failed', 'cancelled'])
def test_generation_handoff_keeps_exact_lineage_on_failure_or_cancel(
        qt_test_scope, jobs, tmp_path, monkeypatch, outcome):
    from qt_app import generation_workflow
    callbacks = []
    def open_plan(_parent, **kwargs):
        callbacks.append(kwargs['on_opened'])
        return outcome
    monkeypatch.setattr(generation_workflow, 'open_generation_workspace', open_plan)
    value = controller(qt_test_scope, jobs, run_service=RunService())
    run = run_window(value, tmp_path)
    run.start_button.click()
    settle(qt_test_scope, lambda: run._task is None)
    run.generation_button.click()
    lineage = next(item for item in value.open_reviews() if item is not run)
    button = next(item for item in lineage.findChildren(type(run.generation_button))
                  if item.text() == 'Open Generation Plan')
    button.click()
    qt_test_scope.settle()
    assert len(callbacks) == 1 and lineage in value.open_reviews() and lineage.isVisible()
    lineage.reject()
    run.generation_button.click()
    replacement = next(item for item in value.open_reviews() if item is not run)
    assert replacement is not lineage
    callbacks[0](object())
    assert lineage not in value.open_reviews() and replacement in value.open_reviews()
    value.request_background_shutdown()


def test_shutdown_waits_for_process_death(qt_test_scope, jobs, tmp_path):
    service=RunService('cancelled'); service.wait=True
    value=controller(qt_test_scope,jobs,run_service=service)
    dialog=run_window(value,tmp_path)
    finished=[]; value.backgroundWorkFinished.connect(lambda:finished.append(True))
    dialog.start_button.click(); settle(qt_test_scope,service.entered.is_set)
    assert value.has_active_background_work() and value.request_background_shutdown()
    settle(qt_test_scope,service.cancel_seen.is_set)
    assert not finished and value.has_active_background_work()
    assert value.prepare(package(),object(),object()) is None
    service.release.set()
    settle(qt_test_scope,lambda:not value.has_active_background_work())
    settle(qt_test_scope,lambda:bool(finished))
    value._check_shutdown(); value._check_shutdown()
    assert len(finished)==1


def test_shutdown_recovery_hold_survives_failed_worker(qt_test_scope,jobs,tmp_path,monkeypatch):
    from qt_app import training_run_dialog
    monkeypatch.setattr(training_run_dialog,'TrainingRunJournal',
        lambda _path:SimpleNamespace(read=lambda:([], 'a'*64)))
    service=RunService(); service.error='native owner unavailable'
    value=controller(qt_test_scope,jobs,run_service=service)
    dialog=run_window(value,tmp_path)
    dialog.start_button.click(); settle(qt_test_scope,lambda:dialog._task is None)
    assert dialog._state=='stopping' and value.has_active_background_work()
    value.request_background_shutdown()
    assert value.has_active_background_work()
    dialog.recover_button.click()
    settle(qt_test_scope,lambda:not value.has_active_background_work())


def test_preparation_shutdown_preserves_native_recovery(qt_test_scope,jobs,tmp_path):
    service=PreparationService(); service.error='held'; service.require_recovery_on_error=True
    value=controller(qt_test_scope,jobs,factory=lambda:service)
    dialog=value.prepare(package(),object(),object(),request={**locations(tmp_path),'run_name':'run','checkpoint_interval':0})
    dialog.prepare_button.click(); settle(qt_test_scope,lambda:dialog._task is None)
    assert value.has_active_background_work()
    value.request_background_shutdown()
    assert value.has_active_background_work()
    dialog.recover_button.click()
    settle(qt_test_scope,lambda:not value.has_active_background_work())


def test_resume_reuses_exact_evidence_and_leaves_old_destination(qt_test_scope,jobs,tmp_path):
    service=PreparationService()
    calls=[]
    service.prepare=lambda *args,**kwargs:calls.append((args,kwargs))
    previous={'sequence':1,'step':2}
    contract={'continuation':{'contract':{'settings':{'max_train_steps':4}}},
        'process':{'inputs':[{'purpose':'native_readiness_receipt','slot':'0','path':str(tmp_path/'native.json'),'sha256':'b'*64}]}}
    adapter=_ResumeService(service,previous,contract)
    previous['step']=999;contract['continuation']['contract']['settings']['max_train_steps']=999
    adapter.prepare('package')
    assert calls[0][1]['previous']['step']==2
    assert calls[0][1]['resume_contract']['settings']['max_train_steps']==4
    assert calls[0][1]['native_receipt']['sha256']=='b'*64
    with pytest.raises(ValueError): _ResumeService(service,{}, {'continuation':{'contract':{}},'process':{'inputs':[]}})


@pytest.mark.parametrize('status,error', [('verification_required',False),('registration_required',True)])
def test_retained_output_retry_runs_off_thread_without_second_launch(qt_test_scope,jobs,tmp_path,status,error):
    service=RunService(status)
    calls=[]; main=get_ident()
    def finish(plan,contract,process,registry,**kwargs):
        calls.append((get_ident(),kwargs['expected_registry']))
        if error: raise ValueError('registry changed again')
        return service.outcome(plan,contract,plan.fingerprint,'completed')
    service.finish=finish
    value=controller(qt_test_scope,jobs,run_service=service)
    dialog=run_window(value,tmp_path)
    dialog.start_button.click();settle(qt_test_scope,lambda:dialog._task is None)
    value._finish_result(dialog,'d'*64)
    settle(qt_test_scope,lambda:dialog._task is None)
    assert len(service.calls)==1 and calls==[(calls[0][0],'d'*64)] and calls[0][0]!=main
    assert dialog._state==('registration_required' if error else 'completed')
    value.request_background_shutdown()


def test_registration_snapshot_is_reviewed_before_writing(qt_test_scope,jobs,tmp_path):
    main=get_ident(); reads=[]
    registry=SimpleNamespace(snapshot=lambda:(reads.append(get_ident()) or {'resources':{'existing':{}}},'e'*64))
    parent=QWidget();qt_test_scope.show(parent)
    dialog=_RegistrationReview(registry,'sha256:'+'c'*64,jobs,parent)
    qt_test_scope.show(dialog)
    confirmed=[];dialog.confirmed.connect(confirmed.append)
    settle(qt_test_scope,lambda:dialog.register.isEnabled())
    assert reads and reads[0]!=main and not confirmed
    dialog.register.click();assert confirmed==['e'*64]


def test_registration_queue_failure_keeps_close_available(qt_test_scope,jobs,monkeypatch):
    from qt_app import training_workflow_controller as module
    def fail(_task):raise RuntimeError('Job manager is stopping')
    monkeypatch.setattr(module.CoordinatedCallTask,'start',fail)
    parent=QWidget();qt_test_scope.show(parent)
    dialog=_RegistrationReview(object(),'sha256:'+'c'*64,jobs,parent)
    qt_test_scope.show(dialog);qt_test_scope.settle()
    assert dialog._task is None and not dialog.register.isEnabled()
    assert 'stopping' in dialog.message.text()
    dialog.reject();assert not dialog.isVisible()


@pytest.mark.parametrize('prefill',[{}, {'setWindowTitle':'changed'},
    {**{key:'' for key in ('source_root','environment_root','python_base_root','python','tokenizers_root','output_root','run_name')},'checkpoint_interval':True}])
def test_invalid_prefill_never_creates_a_dialog(qt_test_scope,jobs,prefill):
    value=controller(qt_test_scope,jobs)
    with pytest.raises(ValueError):value.prepare(package(),object(),object(),request=prefill)
    assert not value.dialogs


def test_registration_has_one_review_and_stale_confirmation_never_retries(qt_test_scope,jobs,tmp_path):
    service=RunService('registration_required'); calls=[]
    service.finish=lambda *args,**kwargs:calls.append(True)
    registry=SimpleNamespace(snapshot=lambda:({'resources':{}},'e'*64))
    value=controller(qt_test_scope,jobs,run_service=service)
    run=run_window(value,tmp_path,registry)
    run.start_button.click();settle(qt_test_scope,lambda:run._task is None)
    verified=run._outcome.verified
    value._review_registration(run,verified)
    value._review_registration(run,verified)
    assert len(value._registration_reviews)==1 and not run.register_button.isEnabled()
    review=value._registration_reviews[run]
    settle(qt_test_scope,lambda:review.register.isEnabled())
    # A later outcome cannot inherit an earlier registry confirmation.
    run._outcome=replace(run._outcome,message='A newer result review')
    review.register.click()
    assert not calls and not value._registration_reviews
    value.request_background_shutdown()
