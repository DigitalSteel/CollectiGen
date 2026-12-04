from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

import pytest

from core.background_jobs import BackgroundJobManager
from core import training_preflight as preflight
from core import training_runtime_qualification as runtime
from core.training_process import TrainingProcessError, TrainingRunJournal, TrainingProcessService
from core.training_process_windows import WindowsTrainingJob
from test_training_runtime_qualification import installation

pytestmark = pytest.mark.skipif(os.name != 'nt', reason='Windows contained preflight')
REAL_WORKER = preflight.WORKER


def wait(predicate):
    deadline = time.monotonic() + 8
    while not predicate() and time.monotonic() < deadline:
        time.sleep(.01)
    assert predicate()


def start(service, installation, jobs, **kwargs):
    _, source, environment, root, _ = installation
    results, errors = [], []
    def run():
        try:
            results.append(service.preflight(source, environment, root, jobs, **kwargs))
        except TrainingProcessError as exc:
            errors.append(str(exc))
    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread, results, errors


def fixture_base(installation, tmp_path):
    environment = installation[2]
    base = tmp_path / 'generated base'
    (base / 'Lib').mkdir(parents=True)
    (base / 'python.exe').write_bytes(b'synthetic executable; never launched')
    (environment / 'pyvenv.cfg').write_text('home = ' + str(base), encoding='utf-8')
    (environment / 'native.dll').write_bytes(b'synthetic software bytes')
    return base


def terminal(root):
    runs = list(root.glob('preflight-*'))
    assert len(runs) == 1
    rows, tip = TrainingRunJournal(runs[0]).read()
    return runs[0], rows, tip


@pytest.mark.parametrize('experiment', ('parser', 'tokenizers', 'model_layout', 'tensor_loading', 'model_loading', 'native_loading', 'unet_step', 'image_effects', 'dataset_package'))
def test_preparation_reads_selected_software_only_in_helper_and_preserves_scope(installation, tmp_path, monkeypatch, experiment):
    _, source, environment, root, _ = installation
    base = fixture_base(installation, tmp_path)
    before = {str(p): p.read_bytes() for selected in (source, environment, base) for p in selected.rglob('*') if p.is_file()}
    original_open, original_stat = Path.open, Path.stat
    def guarded(function):
        def invoke(path, *args, **kwargs):
            if any(path.is_relative_to(selected) for selected in (source, environment, base)):
                pytest.fail('Controller touched selected software')
            return function(path, *args, **kwargs)
        return invoke
    with monkeypatch.context() as guard:
        guard.setattr(Path, 'open', guarded(original_open))
        guard.setattr(Path, 'stat', guarded(original_stat))
        jobs = BackgroundJobManager()
        try:
            inspection, plan, request, receipt = preflight.ContainedRuntimeQualificationService().preflight(
                source, environment, root, jobs, prepare=True, python_base=base,
                synthetic_tokenizers=experiment == 'tokenizers', synthetic_model_layout=experiment == 'model_layout',
                synthetic_tensor_loading=experiment == 'tensor_loading', synthetic_model_loading=experiment in {'model_loading', 'native_loading'},
                native_model_loading=experiment == 'native_loading', synthetic_unet_step=experiment == 'unet_step',
                synthetic_image_effects=experiment == 'image_effects', synthetic_dataset_package=experiment == 'dataset_package')
            assert not jobs.active()
        finally:
            jobs.shutdown()
    assert inspection.probe_ready and not inspection.summary()['execution_ready']
    assert request['schema_version'] == {'parser': 3, 'tokenizers': 4, 'model_layout': 6, 'tensor_loading': 7, 'model_loading': 8, 'native_loading': 14, 'unet_step': 16, 'image_effects': 9, 'dataset_package': 10}[experiment] and plan.preview_fingerprint == inspection.fingerprint
    if experiment == 'tokenizers':
        assert Path(request['tokenizer_contract']).read_bytes() == runtime.TOKENIZER_CONTRACT.read_bytes()
        assert request['tokenizer_contract'] in {item.path for item in plan.inputs}
    if experiment == 'model_layout':
        assert Path(request['model_contract']).read_bytes() == runtime.MODEL_CONTRACT.read_bytes()
        assert request['model_contract'] in {item.path for item in plan.inputs}
    if experiment == 'tensor_loading':
        assert Path(request['tensor_contract']).read_bytes() == runtime.TENSOR_CONTRACT.read_bytes()
        assert request['tensor_contract'] in {item.path for item in plan.inputs}
    if experiment in {'model_loading', 'native_loading'}:
        assert Path(request['model_loading_bundle']).read_bytes() == runtime.model_loading_bundle()
        assert Path(request['model_loading_catalog']).read_bytes() == runtime.MODEL_LOADING_CATALOG.read_bytes()
        assert plan.timeout_seconds == (1200 if experiment == 'native_loading' else 300)
    if experiment == 'unet_step':
        assert Path(request['unet_step_bundle']).read_bytes() == runtime.unet_step_bundle()
        assert Path(request['unet_step_catalog']).read_bytes() == runtime.MODEL_LOADING_CATALOG.read_bytes()
        assert plan.timeout_seconds == 1200
        assert {request['unet_step_bundle'], request['unet_step_catalog']} <= {item.path for item in plan.inputs}
    if experiment in {'native_loading', 'unet_step'}:
        assert plan.schema_version == 3
        assert plan.environment_profile == request['environment_profile'] == 'local-processing-v1'
    if experiment == 'image_effects':
        assert Path(request['image_effects_contract']).read_bytes() == runtime.IMAGE_EFFECTS_CONTRACT.read_bytes()
        assert request['image_effects_contract'] in {item.path for item in plan.inputs}
    if experiment == 'dataset_package':
        assert Path(request['dataset_package_bundle']).read_bytes() == runtime.dataset_package_bundle()
        assert Path(request['dataset_package_catalog']).read_bytes() == runtime.DATASET_PACKAGE_CATALOG.read_bytes()
        assert {request['dataset_package_bundle'],request['dataset_package_catalog']} <= {item.path for item in plan.inputs}
        assert 'image_effects_contract' not in request
    assert len(plan.inventories) == 2
    run, rows, _ = terminal(root)
    assert rows[-1]['details']['preflight_receipt_sha256'] == runtime._sha(runtime._bytes(receipt))
    for item in plan.inventories:
        loaded = preflight.SoftwareInventoryService.load(item.root, item.manifest_path)
        assert loaded.fingerprint == item.manifest_sha256
    # Aggregate recovery records omit selections and per-file manifest contents.
    records = [run / 'preflight-result.json', run / 'process.log', *list((run / 'events').glob('*.json'))]
    for path in records:
        raw = path.read_bytes()
        assert all(str(selected).encode() not in raw for selected in (source, environment, base))
        assert b'synthetic software bytes' not in raw
    assert before == {str(p): p.read_bytes() for selected in (source, environment, base) for p in selected.rglob('*') if p.is_file()}


def blocked_worker(tmp_path, installation, phase):
    source, environment = installation[1:3]
    ready = tmp_path / 'stalled-ready'
    wrapper = tmp_path / 'generated_stalled_preflight.py'
    target = {'source': source / 'sdxl_train_network.py',
        'metadata': environment / 'Lib/site-packages/accelerate-1.6.0.dist-info/METADATA',
        'hash': environment / 'native.dll', 'snapshot': source / 'sdxl_train_network.py'}
    script = f"import runpy,time,os\nfrom pathlib import Path\nw=runpy.run_path({str(REAL_WORKER)!r})\n"
    script += f"def stall():\n    Path({str(ready)!r}).write_text(str(os.getpid()))\n    time.sleep(120)\n"
    if phase == 'plan':
        script += "P=w['process'].ProcessInput\noriginal=P.capture\n"
        script += "def capture(path,*a,**k):\n    if Path(path).name=='request.json': stall()\n    return original(path,*a,**k)\nP.capture=capture\n"
    elif phase == 'scan':
        script += "original=os.scandir\n"
        script += f"def scan(path):\n    if Path(path)==Path({str(environment)!r}): stall()\n    return original(path)\nos.scandir=scan\n"
    else:
        script += "original=Path.open\ncount=0\n"
        script += f"def opened(path,*a,**k):\n    global count\n    if path==Path({str(target[phase])!r}):\n        count+=1\n        if count>={3 if phase == 'snapshot' else 1}: stall()\n    return original(path,*a,**k)\nPath.open=opened\n"
    script += "raise SystemExit(w['main']())\n"
    wrapper.write_text(script, encoding='utf-8')
    return wrapper, ready


@pytest.mark.parametrize('phase', ['source', 'metadata', 'scan', 'hash', 'snapshot', 'plan'])
@pytest.mark.parametrize('action', ['cancel', 'deadline'])
def test_stalled_selected_reads_cannot_block_cancellation_or_deadline(installation, tmp_path, monkeypatch, phase, action):
    base = fixture_base(installation, tmp_path)
    wrapper, ready = blocked_worker(tmp_path, installation, phase)
    monkeypatch.setattr(preflight, 'WORKER', wrapper)
    jobs, service = BackgroundJobManager(), preflight.ContainedRuntimeQualificationService()
    stop = threading.Event()
    began = time.monotonic()
    try:
        thread, results, errors = start(service, installation, jobs, prepare=True,
            python_base=base, should_cancel=stop.is_set, timeout_seconds=2 if action == 'deadline' else 30)
        wait(ready.exists)
        if action == 'cancel':
            stop.set()
        thread.join(6)
        assert not thread.is_alive() and not results and len(errors) == 1
        run, rows, _ = terminal(installation[3])
        assert rows[-1]['state'] == ('cancelled' if action == 'cancel' else 'failed')
        assert rows[-1]['details']['tree_stopped'] and not jobs.active()
        assert time.monotonic() - began < 9
        assert WindowsTrainingJob.active_named('Local\\CollectiGen.Trainer.' + rows[0]['details']['plan']['run_id']) == 0
        assert not (installation[3] / '.trainer-active.json').exists()
        assert not (run / 'preflight-result.json').exists()
    finally:
        jobs.shutdown()


@pytest.mark.parametrize('fault', ['schema', 'nonce', 'request', 'extra', 'oversize', 'empty', 'truncated', 'bad_json', 'changed_request', 'bad_result', 'flood', 'crash', 'descendant'])
def test_malformed_preflight_or_unstopped_descendant_never_returns_a_snapshot(installation, tmp_path, monkeypatch, fault):
    wrapper = tmp_path / 'generated_bad_preflight.py'
    script = 'import json,mmap,sys,os,subprocess,runpy\n'
    if fault == 'crash':
        script += 'os._exit(29)\n'
    elif fault == 'flood':
        script += "sys.stdout.write('synthetic-private-marker'*65536);sys.stdout.flush()\n"
    elif fault == 'descendant':
        script += "subprocess.Popen([sys.executable,'-I','-S','-c','import time; time.sleep(120)'],creationflags=subprocess.CREATE_NO_WINDOW)\n"
        script += f"raise SystemExit(runpy.run_path({str(REAL_WORKER)!r})['main']())\n"
    else:
        script += f"with mmap.mmap(-1,int(sys.argv[2])+4+{preflight.MAX_RESPONSE},tagname=sys.argv[1],access=mmap.ACCESS_WRITE) as m:\n"
        script += "    size=int(sys.argv[2]);r=json.loads(m[:size]);v={'schema_version':1,'nonce':r['nonce'],'request_sha256':sys.argv[3],'status':'held','result':None}\n"
        mutation = {'schema': "v['schema_version']=True", 'nonce': "v['nonce']='0'*32",
            'request': "v['request_sha256']='0'*64", 'extra': "v['private']='synthetic-private-marker'",
            'changed_request': "m[0]=ord('x')", 'bad_result': "v.update(status='complete',result={})"}.get(fault)
        if mutation:
            script += '    ' + mutation + '\n'
        script += "    raw=json.dumps(v,sort_keys=True,separators=(',',':')).encode();n=len(raw)\n"
        mutation = {'oversize': f'n={preflight.MAX_RESPONSE + 1}', 'empty': 'n=0',
            'truncated': 'raw=raw[:-1]', 'bad_json': "raw=b'x'*len(raw)"}.get(fault)
        if mutation:
            script += '    ' + mutation + '\n'
        script += "    m[size+4:size+4+len(raw)]=raw;m[size:size+4]=n.to_bytes(4,'little')\n"
    wrapper.write_text(script, encoding='utf-8')
    monkeypatch.setattr(preflight, 'WORKER', wrapper)
    jobs = BackgroundJobManager()
    try:
        with pytest.raises(TrainingProcessError):
            preflight.ContainedRuntimeQualificationService().preflight(*installation[1:4], jobs, timeout_seconds=3)
        run, rows, _ = terminal(installation[3])
        assert rows[-1]['state'] == 'failed' and rows[-1]['details']['tree_stopped'] and not jobs.active()
        assert not (run / 'preflight-result.json').exists()
        assert b'synthetic-private-marker' not in b''.join(p.read_bytes() for p in (run / 'events').glob('*.json'))
    finally:
        jobs.shutdown()


def test_unobserved_preflight_death_keeps_capacity_until_existing_recovery(installation, tmp_path, monkeypatch):
    wrapper, ready = blocked_worker(tmp_path, installation, 'source')
    monkeypatch.setattr(preflight, 'WORKER', wrapper)
    service, jobs = preflight.ContainedRuntimeQualificationService(), BackgroundJobManager()
    original = service.process._wait_stopped
    monkeypatch.setattr(service.process, '_wait_stopped', lambda *a, **k: False)
    try:
        thread, results, errors = start(service, installation, jobs)
        wait(ready.exists)
        jobs.cancel(jobs.active()[0].id)
        thread.join(6)
        assert not thread.is_alive() and not results and errors and jobs.active()
        run, rows, tip = terminal(installation[3])
        assert (installation[3] / '.trainer-active.json').exists()
        monkeypatch.setattr(service.process, '_wait_stopped', original)
        recovered = service.process.recover(run, tip)
        assert recovered.tree_stopped and not jobs.active()
        assert not (run / 'preflight-result.json').exists()
    finally:
        jobs.shutdown()


def test_owner_crash_stops_preflight_and_leaves_exact_recovery(installation, tmp_path):
    wrapper, ready = blocked_worker(tmp_path, installation, 'source')
    driver = tmp_path / 'generated_crashing_preflight_owner.py'
    driver.write_text('import os,sys,time,threading\nfrom pathlib import Path\n'
        f'sys.path.insert(0,{str(runtime.ROOT)!r})\n'
        'from core import training_preflight as p\nfrom core import training_runtime_qualification as r\nfrom core.background_jobs import BackgroundJobManager\n'
        f'p.WORKER=Path({str(wrapper)!r});r.CATALOG=Path({str(installation[4])!r})\n'
        'def crash():\n    end=time.monotonic()+10\n    while time.monotonic()<end:\n'
        f'        if Path({str(ready)!r}).exists():os._exit(23)\n'
        '        time.sleep(.01)\n    os._exit(24)\nthreading.Thread(target=crash,daemon=True).start()\n'
        f'p.ContainedRuntimeQualificationService().preflight({str(installation[1])!r},{str(installation[2])!r},{str(installation[3])!r},BackgroundJobManager())\n', encoding='utf-8')
    result = subprocess.run([sys.executable, '-I', str(driver)], stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode == 23
    run, rows, tip = terminal(installation[3])
    owner = 'Local\\CollectiGen.Trainer.' + rows[0]['details']['plan']['run_id']
    wait(lambda: WindowsTrainingJob.active_named(owner) == 0)
    recovered = TrainingProcessService().recover(run, tip)
    assert recovered.status == 'interrupted' and recovered.tree_stopped
    assert not (installation[3] / '.trainer-active.json').exists()
    assert not (run / 'preflight-result.json').exists()


@pytest.mark.parametrize('fault', ['success', 'stale_snapshot', 'post_change', 'post_stall', 'parser_unobserved'])
def test_full_preflight_parser_reinspection_flow_keeps_exact_qualification(installation, tmp_path, monkeypatch, fault):
    _, source, environment, root, _ = installation
    (environment / 'Scripts/python.exe').write_bytes(Path(sys.executable).read_bytes())
    (environment / 'pyvenv.cfg').write_text('home = ' + sys.base_prefix, encoding='utf-8')
    contract = tmp_path / 'synthetic_contract.py'
    contract.write_text(runtime.CONTRACT.read_text(encoding='utf-8') + f'\nPYTHON_VERSIONS = {{{sys.version_info[:2]!r}}}\n', encoding='utf-8')
    monkeypatch.setattr(runtime, 'CONTRACT', contract)
    monkeypatch.setattr(runtime, 'PYTHON_VERSIONS', {sys.version_info[:2]})
    wrapper = tmp_path / 'generated_parser_preparation.py'
    wrapper.write_text(f"import runpy\nfrom pathlib import Path\nw=runpy.run_path({str(REAL_WORKER)!r})\nw['runtime'].CONTRACT=Path({str(contract)!r})\nraise SystemExit(w['main']())\n", encoding='utf-8')
    monkeypatch.setattr(preflight, 'WORKER', wrapper)
    service, jobs = preflight.ContainedRuntimeQualificationService(), BackgroundJobManager()
    execute = service.process.execute
    parser_plans = []
    def capture(plan, fingerprint, manager, **kwargs):
        wait_stopped = service.process._wait_stopped
        if plan.name.startswith('parser-run-'):
            parser_plans.append(plan)
            if fault == 'stale_snapshot':
                Path(plan.command[-2]).write_text('changed synthetic snapshot', encoding='utf-8')
            if fault == 'parser_unobserved':
                monkeypatch.setattr(service.process, '_wait_stopped', lambda *a, **k: False)
        result = execute(plan, fingerprint, manager, **kwargs)
        monkeypatch.setattr(service.process, '_wait_stopped', wait_stopped)
        if plan.name.startswith('parser-run-') and fault == 'post_change':
            (environment / 'Lib/site-packages/accelerate-1.6.0.dist-info/METADATA').write_text('Name: accelerate\nVersion: 9\n', encoding='utf-8')
        return result
    monkeypatch.setattr(service.process, 'execute', capture)
    should_cancel = None
    if fault == 'post_stall':
        blocked, ready = blocked_worker(tmp_path, installation, 'source')
        original_preflight = service.preflight
        calls = []
        def selection(*args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                monkeypatch.setattr(preflight, 'WORKER', blocked)
            return original_preflight(*args, **kwargs)
        monkeypatch.setattr(service, 'preflight', selection)
        should_cancel = ready.exists
    try:
        if fault in {'post_stall', 'parser_unobserved'}:
            with pytest.raises(TrainingProcessError):
                service.qualify(source, environment, root, jobs, probe_parser=True, should_cancel=should_cancel)
            assert parser_plans and not (parser_plans[0].destination / 'qualification.json').exists()
            if fault == 'parser_unobserved':
                assert jobs.active()
                _, tip = TrainingRunJournal(parser_plans[0].destination).read()
                recovered = service.process.recover(parser_plans[0].destination, tip)
                assert recovered.tree_stopped and not jobs.active()
        else:
            report, destination = service.qualify(source, environment, root, jobs, probe_parser=True)
            assert report['status'] == ('parser_checked' if fault == 'success' else 'held'), report
            assert not report['execution_ready'] and not report['runtime_code_verified']
            assert len(set(report['preflight_receipt_sha256'])) == 2
            assert json.loads((destination / 'qualification.json').read_bytes()) == report
            if fault == 'post_change':
                assert report['reason'] == 'runtime_changed'
        assert not jobs.active()
    finally:
        jobs.shutdown()


def test_bootstrap_verifier_module_is_bound_and_stale_before_resume_holds(installation, tmp_path, monkeypatch):
    service, jobs = preflight.ContainedRuntimeQualificationService(), BackgroundJobManager()
    stale = tmp_path / 'generated_stale_module.py'
    stale.write_bytes(b'project module identity fixture')
    execute = service.process.execute
    def substitute(plan, fingerprint, manager, **kwargs):
        from dataclasses import replace
        from core.training_process import ProcessInput
        target = runtime.ROOT / 'core/training_verification.py'
        assert str(target) in {item.path for item in plan.inputs}
        # Substitute only the captured fixture identity; never edit project code.
        plan = replace(plan, inputs=tuple(ProcessInput.capture(stale) if item.path == str(target) else item for item in plan.inputs))
        original = service.process._verify_owned_inputs
        def verify(plan, owner, phase, cancel, deadline):
            if phase == 'before-resume':
                stale.write_bytes(b'changed module fixture')
            return original(plan, owner, phase, cancel, deadline)
        monkeypatch.setattr(service.process, '_verify_owned_inputs', verify)
        return execute(plan, plan.fingerprint, manager, **kwargs)
    monkeypatch.setattr(service.process, 'execute', substitute)
    try:
        with pytest.raises(TrainingProcessError):
            service.preflight(*installation[1:4], jobs)
        run, rows, _ = terminal(installation[3])
        assert rows[-1]['state'] == 'failed' and rows[-1]['details']['tree_stopped']
        assert not jobs.active() and not (run / 'preflight-result.json').exists()
    finally:
        jobs.shutdown()


@pytest.mark.parametrize('selection', ['source', 'environment', 'base'])
def test_parent_segments_cannot_disguise_work_inside_selected_software(installation, tmp_path, monkeypatch, selection):
    source, environment = installation[1:3]
    base = fixture_base(installation, tmp_path)
    selected = {'source': source, 'environment': environment, 'base': base}[selection]
    alias = tmp_path / 'unused-parent' / '..' / selected.name
    service = preflight.ContainedRuntimeQualificationService()
    monkeypatch.setattr(service.process, 'prepare', lambda *a, **k: pytest.fail('Workspace mutation reached before rejecting selected-root alias'))
    jobs = BackgroundJobManager()
    try:
        with pytest.raises(TrainingProcessError, match='outside selected'):
            service.preflight(source, environment, alias, jobs, prepare=True, python_base=base)
        assert not jobs.active()
    finally:
        jobs.shutdown()
