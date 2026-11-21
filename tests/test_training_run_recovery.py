"""Generated run-pointer integration and recovery faults; no native processes."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import training_execution as execution
from core import training_run_recovery as recovery
from core.training_run_index import TrainingRunIndex, TrainingRunIndexError
from test_training_execution import plan
from test_training_execution_readiness import fixture as readiness_fixture


def case(tmp_path, monkeypatch, *, crash=False):
    contract = {'resources': {'registry_revision': 'a'*64}, 'result_binding': {'expected_final_step': 4}}
    selected = plan(tmp_path, contract)
    index = TrainingRunIndex(tmp_path/'app-state/training-runs.json')
    registry = SimpleNamespace(path=tmp_path/'models.json', snapshot=lambda: ({}, 'a'*64))
    monkeypatch.setattr(execution, 'validate_execution_contract', lambda *_: None)
    called = []
    def process(*args, **kwargs):
        records, _ = index.snapshot()
        assert len(records) == 1 and records[0].phase == 'starting'
        restored = recovery.restore_indexed_review(index, selected.run_id, index.snapshot()[1])
        assert restored.plan == selected and restored.value == contract
        called.append(True)
        if crash: raise RuntimeError('generated owner interruption')
        return SimpleNamespace(status='held', tree_stopped=False, exit_code=None, journal_tip='')
    service = execution.TrainingExecutionService(process=SimpleNamespace(execute=process), run_index=index)
    return selected, contract, index, registry, called, service


def launch(value):
    selected, contract, _, registry, _, service = value
    return service.execute(selected, contract, selected.fingerprint, object(), registry, expected_registry='a'*64)


def test_exact_pointer_precedes_process_and_held_retry_reuses_it(tmp_path, monkeypatch):
    value=case(tmp_path, monkeypatch)
    assert launch(value).status == 'held'
    assert value[2].snapshot()[0][0].phase == 'held'
    assert launch(value).status == 'held'
    assert value[4] == [True, True] and len(value[2].snapshot()[0]) == 1


def test_pointer_write_failure_holds_before_process_owner(tmp_path, monkeypatch):
    value=case(tmp_path, monkeypatch)
    def fail(*_):raise OSError('generated state disk full')
    monkeypatch.setattr(value[2], 'register', fail)
    with pytest.raises(OSError, match='disk full'):launch(value)
    assert not value[4] and not value[0].destination.exists()


def test_owner_exception_keeps_discoverable_recovery_pointer(tmp_path, monkeypatch):
    value=case(tmp_path, monkeypatch, crash=True)
    with pytest.raises(RuntimeError, match='interruption'):launch(value)
    assert value[2].snapshot()[0][0].phase == 'recovery_required'
    assert value[4] == [True]


def test_post_process_index_failure_preserves_outcome_and_explains_recovery(tmp_path, monkeypatch):
    value=case(tmp_path, monkeypatch)
    monkeypatch.setattr(recovery, 'note_outcome', lambda *_:False)
    result=launch(value)
    assert result.status == 'held' and 'saved run list needs recovery' in result.message
    assert value[2].snapshot()[0][0].phase == 'starting'


@pytest.mark.parametrize('fault', ['revision', 'review', 'plan', 'destination'])
def test_selected_restoration_rejects_stale_or_changed_pointer(tmp_path, monkeypatch, fault):
    value=case(tmp_path, monkeypatch);launch(value)
    selected, _, index, *_=value
    records, revision=index.snapshot();record=records[0]
    if fault == 'revision':revision='f'*64
    elif fault == 'review':Path(record.review_path).write_bytes(b'changed generated review')
    else:
        altered=replace(record, **{('plan_fingerprint' if fault=='plan' else 'destination'):
            ('f'*64 if fault=='plan' else str(tmp_path/'foreign'))})
        monkeypatch.setattr(index, 'snapshot', lambda:((altered,),revision))
    with pytest.raises((ValueError, RuntimeError)):
        recovery.restore_indexed_review(index, selected.run_id, revision)


@pytest.mark.parametrize('state,stopped,has_receipt,phase', [
    ('exited_unverified',True,True,'ready'), ('failed',True,False,'failed'),
    ('held',False,False,'held'), ('stopping',False,False,'recovery_required'),
    ('recovery_required',True,False,'recovery_required')])
def test_readiness_is_indexed_before_process_and_restores_without_launch(tmp_path, monkeypatch, state, stopped, has_receipt, phase):
    service, prepared, _=readiness_fixture(tmp_path,monkeypatch)
    index=TrainingRunIndex(tmp_path/'state/runs.json');service.run_index=index
    outcome=SimpleNamespace(status=state,tree_stopped=stopped,journal_tip='c'*64)
    receipt={'path':'generated','sha256':'d'*64} if has_receipt else None
    def run(*args,**kwargs):
        records,revision=index.snapshot()
        assert records[0].phase=='starting'
        restored=recovery.restore_indexed_review(index,prepared.plan.run_id,revision)
        assert restored.plan==prepared.plan and restored.value==prepared.request
        return outcome,receipt
    monkeypatch.setattr(service,'_execute',run)
    assert service.execute(prepared,prepared.plan.fingerprint,object())==(outcome,receipt)
    record=index.snapshot()[0][0]
    assert record.phase==phase and record.latest_journal_tip=='c'*64
    assert not prepared.plan.destination.exists()


@pytest.mark.parametrize('invoked', [False, True])
def test_readiness_exception_preserves_review_and_holds_recovery(tmp_path,monkeypatch,invoked):
    service,prepared,_=readiness_fixture(tmp_path,monkeypatch)
    service.run_index=TrainingRunIndex(tmp_path/'state/runs.json')
    def fail(*a,**k):
        service.process_invoked=invoked
        raise RuntimeError('generated native verification interrupted')
    monkeypatch.setattr(service,'_execute',fail)
    with pytest.raises(RuntimeError,match='interrupted'):
        service.execute(prepared,prepared.plan.fingerprint,object())
    records,revision=service.run_index.snapshot()
    assert records[0].phase==('recovery_required' if invoked else 'failed')
    assert recovery.restore_indexed_review(service.run_index,prepared.plan.run_id,revision).plan==prepared.plan


def test_execution_keeps_stopped_journal_recovery_in_the_index(tmp_path,monkeypatch):
    value=case(tmp_path,monkeypatch);selected,contract,index,registry,_,service=value
    path,digest=execution.retain_review(selected,contract)
    recovery.register_review(index,selected,'execution',path,digest,
        registry_path=registry.path,registry_revision='a'*64)
    native=SimpleNamespace(status='recovery_required',tree_stopped=True,journal_tip='c'*64)
    monkeypatch.setattr(service,'_finish',lambda *a,**k:execution.TrainingExecutionOutcome(
        'failed',selected.destination,'Generated process journal still needs recovery.',native))
    assert service.finish(selected,contract,native,registry,expected_registry='a'*64).status=='failed'
    assert index.snapshot()[0][0].phase=='recovery_required'


@pytest.mark.parametrize('code',[0,2])
def test_restart_restoration_keeps_exact_terminal_exit_code(tmp_path,monkeypatch,code):
    from core import training_process
    selected=plan(tmp_path)
    selected.destination.mkdir();(selected.destination/'events').mkdir()
    journal=training_process.TrainingRunJournal(selected.destination)
    receipt=training_process.TrainingProcessService._receipt(selected)
    tip=journal.append('reserved',{'plan':receipt,'fingerprint':recovery.hashlib.sha256(training_process._bytes(receipt)).hexdigest()},'')
    tip=journal.append('starting',{},tip);tip=journal.append('running',{},tip)
    tip=journal.append('exited_unverified',{'tree_stopped':True,'exit_code':code},tip)
    calls=[]
    def recover_process(destination,expected):
        calls.append((destination,expected))
        return training_process.TrainingProcessResult('exited_unverified',destination,'Stopped',tree_stopped=True,journal_tip=tip)
    result=recovery.recover_plan_process(selected,SimpleNamespace(recover=recover_process),tip)
    assert result.exit_code==code and result.tree_stopped and len(calls)==1


def test_manager_reads_registered_result_from_selected_stopped_run(tmp_path, monkeypatch):
    from core import training_process
    from core.training_run_index import RegisteredTrainingResult, ScopedTrainingHistory

    selected, contract, _, registry, _, _ = case(tmp_path, monkeypatch)
    index = TrainingRunIndex(tmp_path / "training-runs.json")
    review, digest = execution.retain_review(selected, contract)
    recovery.register_review(index, selected, "execution", review, digest,
                             registry_path=registry.path, registry_revision="a" * 64)
    selected.destination.mkdir()
    (selected.destination / "events").mkdir()
    journal = training_process.TrainingRunJournal(selected.destination)
    receipt = training_process.TrainingProcessService._receipt(selected)
    reserved = {"plan": receipt, "fingerprint": recovery.hashlib.sha256(training_process._bytes(receipt)).hexdigest()}
    tip = journal.append("reserved", reserved, "")
    tip = journal.append("starting", {}, tip)
    tip = journal.append("running", {}, tip)
    tip = journal.append("exited_unverified", {"tree_stopped": True, "exit_code": 0}, tip)
    history = ScopedTrainingHistory(tmp_path, model_registry_path=registry.path)

    index.update_phase(selected.run_id, "completed", index.snapshot()[1], latest_journal_tip=tip)
    (legacy,), revision = history.snapshot()
    assert history.review_execution_outcome(legacy, revision) == ("exited_unverified", 0, None)

    result = RegisteredTrainingResult("sha256:" + "b" * 64, "c" * 64, tip)
    index.update_phase(selected.run_id, "completed", revision,
                       latest_journal_tip=tip, registered_result=result)
    (saved,), current = history.snapshot()
    assert history.review_execution_outcome(saved, current) == ("exited_unverified", 0, result)
    with pytest.raises(TrainingRunIndexError, match="history changed"):
        history.review_execution_outcome(legacy, revision)


def test_foreign_process_journal_holds_before_recovery(tmp_path,monkeypatch):
    from core import training_process
    selected=plan(tmp_path)
    monkeypatch.setattr(training_process,'TrainingRunJournal',lambda _:SimpleNamespace(
        read=lambda:([{'details':{'plan':'foreign'}}],'a'*64)))
    with pytest.raises(TrainingRunIndexError,match='differs'):
        recovery.recover_plan_process(selected,SimpleNamespace(
            recover=lambda *a:pytest.fail('foreign process recovery')), 'a'*64)
