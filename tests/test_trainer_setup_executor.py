from pathlib import Path
from types import SimpleNamespace

import pytest

from core import trainer_setup_executor as module
from core.trainer_environment import TrainerEnvironmentService,TrainerHealth,_write_json
from core.trainer_setup_recovery import TrainerSetupRecovery
from tests.test_trainer_environment import make_software


@pytest.fixture
def setup(tmp_path,monkeypatch):
    source,profile=make_software(tmp_path)
    profile_path=tmp_path/'profile.json';_write_json(profile_path,profile.payload())
    observed=[]
    class Health:
        def __init__(self,*args,**kwargs):self.options=kwargs
        def check(self,root,checked):
            assert checked.sha256==profile.sha256
            observed.append(str(root))
            return SimpleNamespace(status='healthy',health=TrainerHealth(True,'Synthetic health; no executable ran'),
                receipt_path=None,receipt_sha256='',outcome=None)
    monkeypatch.setattr(module,'TrainerRuntimeHealthService',Health)
    executor=module.TrainerSetupExecutor(SimpleNamespace(),tmp_path/'trainer-store',
        profile_path=profile_path,catalog_path=tmp_path/'catalog.json',source_root=source)
    return executor,source,profile,observed


def prepare(executor,action,selection):
    reference,value=executor.prepare(action,selection,should_cancel=lambda:False)
    return SimpleNamespace(params=reference),value


def run(executor,operation,*,cancel=lambda:False):
    return executor(operation,should_cancel=cancel,progress=lambda *_:None)


def journal(executor,operation):
    return TrainerSetupRecovery(executor.root/'operations'/operation.params['review_sha256']/'events',operation.params['review_sha256'])


def test_review_has_no_install_health_or_download_side_effect(setup):
    executor,source,profile,observed=setup
    assert not executor.root.exists()
    op,value=prepare(executor,'repair',str(source))
    assert value['profile_sha256']==profile.sha256 and observed==[]
    assert not executor.managed_root.exists() and not executor.health_root.exists()
    assert set(executor.root.iterdir())=={executor.review_root}


def test_profile_drift_rejects_queue_before_side_effects(setup):
    executor,source,_,observed=setup
    op,_=prepare(executor,'repair',str(source))
    executor.profile_path.write_bytes(executor.profile_path.read_bytes()+b' ')
    with pytest.raises(ValueError,match='input changed'):run(executor,op)
    assert not executor.managed_root.exists() and not executor.health_root.exists() and not observed


def test_repair_completion_and_queue_restart_reuse_same_generation(setup):
    executor,source,_,observed=setup
    op,_=prepare(executor,'repair',str(source))
    first=run(executor,op)
    assert len(observed)==1 and not (executor.managed_root/'active.json').exists()
    roots=list((executor.managed_root/'generations').iterdir())
    assert len(roots)==1
    assert run(executor,op)==first
    assert list((executor.managed_root/'generations').iterdir())==roots and len(observed)==1


def test_crash_after_promotion_reconciles_exact_generation_without_duplicate(setup,monkeypatch):
    executor,source,_,observed=setup
    op,_=prepare(executor,'repair',str(source))
    append=TrainerSetupRecovery.append;crashed=[]
    def fail_once(self,event,details):
        if event=='complete' and not crashed:
            crashed.append(True);raise OSError('generated completion store failure')
        return append(self,event,details)
    monkeypatch.setattr(TrainerSetupRecovery,'append',fail_once)
    with pytest.raises(OSError,match='completion store'):run(executor,op)
    roots=list((executor.managed_root/'generations').iterdir())
    assert len(roots)==1
    run(executor,op)
    assert list((executor.managed_root/'generations').iterdir())==roots and len(observed)==1


def test_activation_is_a_separate_confirmed_operation_with_final_location_health(setup):
    executor,source,_,observed=setup
    install,_=prepare(executor,'repair',str(source));run(executor,install)
    identity=next((executor.managed_root/'generations').iterdir()).name
    activate,_=prepare(executor,'activate',identity);run(executor,activate)
    assert len(observed)==2 and observed[-1]==str(executor.managed_root/'generations'/identity/'software')
    assert run(executor,activate).startswith('Trainer environment selected') and len(observed)==2
    events=journal(executor,activate).snapshot()[0]
    assert any(row['event']=='health_finished' and row['details']['software_root']==observed[-1] for row in events)


def test_changed_active_pointer_invalidates_waiting_review(setup):
    executor,source,profile,observed=setup
    install,_=prepare(executor,'repair',str(source));run(executor,install)
    identity=next((executor.managed_root/'generations').iterdir()).name
    queued,_=prepare(executor,'activate',identity)
    service=TrainerEnvironmentService(executor.managed_root,profile,health_probe=lambda *_:TrainerHealth(True,'synthetic'))
    service.activate(identity)
    with pytest.raises(ValueError,match='active trainer changed'):run(executor,queued)
    assert len(observed)==1


def test_existing_check_preserves_selected_software_and_does_not_adopt_it(setup):
    executor,source,_,observed=setup
    before={str(p.relative_to(source)):p.read_bytes() for p in source.rglob('*') if p.is_file()}
    op,_=prepare(executor,'existing',str(source));run(executor,op)
    assert executor.completed_result(op.params).state == 'healthy'
    assert observed==[str(source)] and not executor.managed_root.exists()
    assert before=={str(p.relative_to(source)):p.read_bytes() for p in source.rglob('*') if p.is_file()}


def test_export_restart_reverifies_the_exact_pack(setup,tmp_path):
    executor,source,_,_=setup
    install,_=prepare(executor,'repair',str(source));run(executor,install)
    identity=next((executor.managed_root/'generations').iterdir()).name
    pack=tmp_path/'trainer.zip'
    op,_=prepare(executor,'export',[identity,str(pack)])
    result=run(executor,op);assert run(executor,op)==result
    pack.write_bytes(b'corrupt generated archive')
    with pytest.raises(RuntimeError):run(executor,op)


def test_preoperation_cancel_never_installs_or_runs_health(setup):
    executor,source,_,observed=setup
    op,_=prepare(executor,'repair',str(source))
    with pytest.raises(InterruptedError):run(executor,op,cancel=lambda:True)
    assert not executor.managed_root.exists() and not observed


def test_saved_resources_require_the_exact_final_location_native_health(tmp_path):
    from tests.test_trainer_runtime_health import software,FakeProcess
    from tests.test_training_setup_selection import _tokenizers
    from core.training_setup_selection import TrainingSetupSelectionService
    source,profile=software(tmp_path);profile_path=tmp_path/'profile.json';_write_json(profile_path,profile.payload())
    process=FakeProcess(profile)
    executor=module.TrainerSetupExecutor(object(),tmp_path/'trainer-store',profile_path=profile_path,
        catalog_path=tmp_path/'catalog.json',source_root=source,process=process)
    install,_=prepare(executor,'repair',str(source));run(executor,install)
    identity=next((executor.managed_root/'generations').iterdir()).name
    active,_=prepare(executor,'activate',identity);run(executor,active)
    assert len(process.calls)==2
    tokens=tmp_path/'tokenizers';_tokenizers(tokens)
    output=tmp_path/'outputs';output.mkdir()
    selected=TrainingSetupSelectionService(tmp_path/'selected.json');_,revision=selected.snapshot()
    with pytest.raises(ValueError,match='Activate or verify'):
        executor.save_resources(install.params,selected.path,tokens,output,revision)
    saved=executor.save_resources(active.params,selected.path,tokens,output,revision)
    choice,actual=selected.snapshot()
    assert actual==saved and choice.managed.generation_id==identity
    assert choice.tokenizers_root==str(tokens) and len(process.calls)==2
    events=journal(executor,active).snapshot()[0]
    assert events[-1]['event']=='resources_saved'
    assert 'staging' not in events[-1]['details']['health_receipt_path']


def test_existing_resources_reuse_exact_health_inventory_bindings(tmp_path):
    from tests.test_trainer_runtime_health import software,FakeProcess
    from tests.test_training_setup_selection import _tokenizers
    from core.training_setup_selection import TrainingSetupSelectionService
    source,profile=software(tmp_path);profile_path=tmp_path/'profile.json';_write_json(profile_path,profile.payload())
    process=FakeProcess(profile)
    executor=module.TrainerSetupExecutor(object(),tmp_path/'trainer-store',profile_path=profile_path,
        catalog_path=tmp_path/'catalog.json',source_root=source,process=process)
    existing,_=prepare(executor,'existing',str(source));run(executor,existing)
    tokens=tmp_path/'tokenizers';_tokenizers(tokens);output=tmp_path/'outputs';output.mkdir()
    selected=TrainingSetupSelectionService(tmp_path/'selected.json');_,revision=selected.snapshot()
    executor.save_resources(existing.params,selected.path,tokens,output,revision)
    choice,_=selected.snapshot()
    assert choice.mode=='existing' and choice.existing.source.root==str(source/'source')
    assert len(process.calls)==1 and not executor.managed_root.exists()


@pytest.mark.parametrize('interrupt_download,exhaust_after_assembly',[(False,False),(True,False),(False,True)])
def test_managed_queue_executes_exact_catalog_and_reuses_verified_downloads(tmp_path,monkeypatch,interrupt_download,exhaust_after_assembly):
    import io
    from core import trainer_runtime_acquisition as acquisition
    from tests.test_trainer_runtime_assembly import candidate,assemble
    from tests.test_trainer_runtime_catalog import catalog_for
    value,downloaded,source=candidate(tmp_path)
    assembled=assemble(value,downloaded,source);catalog=catalog_for(value,source)
    profile_path=tmp_path/'profile.json';catalog_path=tmp_path/'catalog.json'
    _write_json(profile_path,assembled.profile.payload());_write_json(catalog_path,catalog.payload())
    payloads={name:Path(path).read_bytes() for name,path in downloaded.artifacts};calls=[]
    failed=[]
    def opener(url):
        name=url.rsplit('/',1)[-1];calls.append(name)
        if interrupt_download and name.endswith('.whl') and not failed:
            failed.append(True);raise OSError('generated interrupted download')
        return io.BytesIO(payloads[name])
    monkeypatch.setattr(acquisition,'_open_https',opener)
    class Health:
        def __init__(self,*args,**kwargs):pass
        def check(self,root,profile):
            assert profile.sha256==assembled.profile.sha256
            return SimpleNamespace(status='healthy',health=TrainerHealth(True,'Synthetic health'),receipt_path=None,receipt_sha256='',outcome=None)
    monkeypatch.setattr(module,'TrainerRuntimeHealthService',Health)
    executor=module.TrainerSetupExecutor(object(),tmp_path/'store',profile_path=profile_path,
        catalog_path=catalog_path,source_root=source)
    operation,review=prepare(executor,'managed',None)
    assert calls==[] and review['selection']['catalog_sha256']==catalog.fingerprint
    if exhaust_after_assembly:
        original = executor._managed_source
        def assembled_without_copy_space(*args):
            result = original(*args)
            monkeypatch.setattr(executor, 'storage_usage', lambda cancel=None: executor.storage_budget_bytes - assembled.profile.byte_count + 1)
            return result
        monkeypatch.setattr(executor, '_managed_source', assembled_without_copy_space)
        with pytest.raises(ValueError, match='installation needs more space'):
            run(executor, operation)
        assert not executor.managed_root.exists()
        assert any((executor.root / 'candidates').iterdir())
        assert journal(executor, operation).snapshot()[0][-1]['event'] == 'failed'
        return
    if interrupt_download:
        with pytest.raises(OSError,match='interrupted download'):run(executor,operation)
    run(executor,operation)
    assert calls.count('python.tar.gz')==1
    assert calls.count('torch-2.7.1-py3-none-any.whl')==(2 if interrupt_download else 1)
    generation=executor.completed_result(operation.params)
    assert generation.profile_sha256==assembled.profile.sha256
    assert not (executor.managed_root/'active.json').exists()
    before=list(calls);run(executor,operation);assert calls==before


def test_storage_accounting_is_bounded_cancellable_metadata_only(setup, monkeypatch):
    executor, _, _, _ = setup
    folder = executor.root / 'software'
    folder.mkdir(parents=True)
    for index in range(200):
        (folder / f'file-{index}.bin').write_bytes(b'abc')
    original = module._check_path
    paths = []
    def check(path, directory=False):
        assert directory, 'Storage accounting must not open every file identity.'
        paths.append(Path(path))
        return original(path, directory=True)
    monkeypatch.setattr(module, '_check_path', check)
    assert executor.storage_usage() == 600
    assert len(paths) == 4
    checks = 0
    def cancel():
        nonlocal checks
        checks += 1
        return checks > 12
    with pytest.raises(InterruptedError):
        executor.storage_usage(cancel)
    monkeypatch.setattr(module, 'MAX_FILES', 10)
    with pytest.raises(ValueError, match='file count'):
        executor.storage_usage()


def test_storage_accounting_rejects_directory_change(setup, monkeypatch):
    executor, _, _, _ = setup
    executor.root.mkdir()
    original = module._check_path
    calls = 0
    def changed(path, directory=False):
        nonlocal calls
        value = original(path, directory=directory)
        calls += 1
        return value if calls == 1 else (*value[:3], value[3] + 1, value[4])
    monkeypatch.setattr(module, '_check_path', changed)
    with pytest.raises(ValueError, match='changed while'):
        executor.storage_usage()


def test_streamed_storage_accounting_samples_growth_without_rewalking_per_chunk(setup, monkeypatch):
    executor, _, _, _ = setup
    now = [0.0]
    used = [100]
    scans = []
    cancelled = [False]
    monkeypatch.setattr(module.time, 'monotonic', lambda: now[0])
    def scan(cancel):
        scans.append(used[0])
        return used[0]
    monkeypatch.setattr(executor, 'storage_usage', scan)
    usage = executor._storage_accounting(lambda: cancelled[0])
    assert [usage() for _ in range(10_000)] == [100] * 10_000
    assert scans == [100]
    used[0] = 200
    now[0] = 1.0
    assert usage() == 200 and scans == [100, 200]
    used[0] = 50
    now[0] = 2.0
    assert usage() == 200  # No reclaimed-space credit during a streamed phase.
    cancelled[0] = True
    with pytest.raises(InterruptedError):
        usage()


def test_sampled_scope_never_bypasses_per_write_budget(setup, monkeypatch):
    from core.trainer_runtime_acquisition import _Budget, RuntimeAcquisitionError
    from types import SimpleNamespace
    executor, _, _, _ = setup
    executor.root.mkdir()
    monkeypatch.setattr(executor, 'storage_usage', lambda cancel: 90)
    monkeypatch.setattr(module.time, 'monotonic', lambda: 0.0)
    plan = SimpleNamespace(payload=lambda: {'storage_budget_bytes': 100})
    budget = _Budget(plan, executor.root, executor._storage_accounting(None), None)
    budget.check(10)
    with pytest.raises(RuntimeAcquisitionError, match='budget'):
        budget.check(1)


@pytest.mark.parametrize('stopped', [None, True, False])
def test_health_cancellation_preserves_cancelled_state_only_after_known_stop(setup, monkeypatch, stopped):
    from core.training_process import TrainingProcessResult
    from core.trainer_setup_recovery import TrainerSetupRecoveryRequired
    executor, source, _, _ = setup
    operation, _ = prepare(executor, 'repair', str(source))
    outcome = None if stopped is None else TrainingProcessResult('cancelled', executor.health_root / 'generated', 'Synthetic', tree_stopped=stopped)
    class Health:
        def __init__(self, *args, **kwargs): pass
        def check(self, *args):
            return SimpleNamespace(status='cancelled', health=TrainerHealth(False, 'Synthetic cancellation'),
                receipt_path=None, receipt_sha256='', outcome=outcome)
    monkeypatch.setattr(module, 'TrainerRuntimeHealthService', Health)
    expected = TrainerSetupRecoveryRequired if stopped is False else InterruptedError
    with pytest.raises(expected):
        run(executor, operation)
    events = journal(executor, operation).snapshot()[0]
    assert events[-1]['event'] == 'failed'
    assert events[-1]['details']['cancelled'] is (stopped is not False)
    assert not (executor.managed_root / 'active.json').exists()
    assert any(row['event'] == 'stage_started' for row in events)


def test_final_storage_growth_holds_completion_and_retains_verified_generation(setup, monkeypatch):
    executor, source, _, observed = setup
    operation, _ = prepare(executor, 'repair', str(source))
    readings = iter((0, executor.storage_budget_bytes + 1))
    monkeypatch.setattr(executor, 'storage_usage', lambda cancel=None: next(readings))
    with pytest.raises(ValueError, match='verified generation is retained'):
        run(executor, operation)
    generations = list((executor.managed_root / 'generations').iterdir())
    assert len(generations) == 1 and len(observed) == 1
    assert not any(row['event'] == 'complete' for row in journal(executor, operation).snapshot()[0])
    monkeypatch.setattr(executor, 'storage_usage', lambda cancel=None: 0)
    run(executor, operation)
    assert list((executor.managed_root / 'generations').iterdir()) == generations
    assert len(observed) == 1
