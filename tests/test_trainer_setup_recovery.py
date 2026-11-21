from dataclasses import replace
import hashlib
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from core.trainer_setup_recovery import TrainerSetupRecovery, TrainerSetupRecoveryRequired
from core.training_process import TrainingProcessService, TrainingRunJournal, _bytes, PENDING_NAME


@pytest.fixture
def recovery(tmp_path):
    work = tmp_path/'health'; work.mkdir()
    source = tmp_path/'generated-worker.py'; source.write_text('pass\n')
    process = TrainingProcessService(backend=SimpleNamespace(active_named=lambda _:0))
    plan = process.prepare(work,'health-test',(sys.executable,str(source)),
        inputs=(source,),preview_fingerprint='a'*64)
    store = TrainerSetupRecovery(tmp_path/'recovery','b'*64)
    return store,process,plan,work


def test_recovery_constructor_does_not_create_storage_and_records_read_back(recovery):
    store,_,plan,_ = recovery
    assert not store.root.exists()
    store.retain_acquisition(store.root.parent/'downloads/attempt-generated','c'*64)
    store.retain_health(plan)
    rows,tip = store.snapshot()
    assert len(rows)==2 and len(tip)==64
    assert rows[-1]['details']['fingerprint']==plan.fingerprint
    assert TrainerSetupRecovery(store.root,'b'*64).snapshot()==(rows,tip)


@pytest.mark.parametrize('damage',['hole','torn','wrong_review','unknown_file','changed_chain'])
def test_corrupt_recovery_never_overwrites_or_appends(recovery,damage):
    store,_,plan,_ = recovery
    store.retain_health(plan);store.append('queued',{})
    first=store.root/'000.json'
    if damage=='hole':first.unlink()
    elif damage=='torn':first.write_bytes(b'{')
    elif damage=='wrong_review':store.review_sha256='d'*64
    elif damage=='unknown_file':(store.root/'unexpected.json').write_bytes(b'{}')
    else:first.write_bytes(first.read_bytes().replace(b'health_started',b'health_changed'))
    before={p.name:p.read_bytes() for p in store.root.iterdir() if p.is_file()}
    with pytest.raises((RuntimeError,ValueError)):
        store.append('queued',{})
    assert before=={p.name:p.read_bytes() for p in store.root.iterdir() if p.is_file()}


def test_absent_destination_needs_exact_root_lease_and_inactive_owner(recovery):
    store,process,plan,work=recovery;store.retain_health(plan)
    result=store.reconcile_health(work,process=process)
    assert result[0]['status']=='not_started' and result[0]['tree_stopped']
    assert not plan.destination.exists()


@pytest.mark.parametrize('problem',['pending','active','root_changed','partial','different_root','held'])
def test_missing_or_unresolved_health_evidence_holds_retry(recovery,problem):
    store,process,plan,work=recovery
    if problem=='root_changed':plan=replace(plan,root_identity=(0,0))
    store.retain_health(plan)
    if problem=='pending':(work/PENDING_NAME).write_bytes(b'generated other owner')
    if problem=='active':process.backend.active_named=lambda _:1
    if problem=='partial':plan.destination.mkdir()
    if problem=='held':process._held[plan.run_id]=object()
    selected=work/'different' if problem=='different_root' else work
    with pytest.raises((TrainerSetupRecoveryRequired,RuntimeError,OSError)):
        store.reconcile_health(selected,process=process)
    assert len(store.snapshot()[0])==1


def test_exact_interrupted_health_recovery_keeps_payload_and_never_restarts(recovery):
    store,process,plan,work=recovery;store.retain_health(plan)
    plan.destination.mkdir();(plan.destination/'events').mkdir()
    payload=plan.destination/'generated-partial.txt';payload.write_text('retain me')
    journal=TrainingRunJournal(plan.destination)
    receipt=TrainingProcessService._receipt(plan)
    tip=journal.append('reserved',{'plan':receipt,'fingerprint':hashlib.sha256(_bytes(receipt)).hexdigest()},'')
    journal.append('starting',{'owner':plan.owner_name},tip)
    (work/PENDING_NAME).write_bytes(process._pending(plan))
    result=store.reconcile_health(work,process=process)
    assert result[0]['status']=='interrupted' and result[0]['tree_stopped']
    assert payload.read_text()=='retain me' and not (work/PENDING_NAME).exists()
    assert journal.read()[0][-1]['state']=='interrupted'


def test_stage_record_retains_both_sides_of_promotion(recovery):
    store,_,_,_=recovery
    managed=store.root.parent/'managed';stage=managed/'staging'/('c'*32)
    store.retain_stage(managed,stage,'d'*64)
    details=store.snapshot()[0][0]['details']
    assert details['stage']==str(stage)
    assert details['final']==str(managed/'generations'/('c'*32))
    with pytest.raises(ValueError):store.retain_stage(managed,managed/'wrong'/('c'*32),'d'*64)
