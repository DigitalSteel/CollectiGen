"""Explicitly authorized capability comparison, never production readiness."""
import os
from pathlib import Path
import platform
import shutil

import pytest

from core.background_jobs import BackgroundJobManager
from core import training_appcontainer as ac
from core.training_process import TrainingProcessService, TrainingProcessError, _bytes, _sha
from tests import training_capability_fixture as fixture
from tests.training_startup_fixture import executable, manifest_bytes


@pytest.mark.parametrize('names', [('internetClient',), ('registryRead', 'internetClient'),
    ['registryRead'], ('lpacCom', 'registryRead'), ('registryRead', 'registryRead'), ('',)])
def test_capability_comparison_rejects_unapproved_sets(names):
    with pytest.raises(TrainingProcessError): fixture.validate_names(names)


@pytest.mark.parametrize('observed,expected', [
    ([{'sid': 'one', 'attributes': 0}], ['one']),
    ([{'sid': 'one', 'attributes': 0x14}], ['one']),
    ([{'sid': 'one', 'attributes': 0x84}], ['one']),
    ([{'sid': 'one', 'attributes': 4}], ['two']),
    ([{'sid': 'one', 'attributes': 4}] * 2, ['one', 'two']),
    ([], ['one']), ([{'sid': 'one', 'attributes': 4}], []),
])
def test_capability_comparison_rejects_changed_tokens(observed, expected):
    with pytest.raises(TrainingProcessError): fixture.validate_capabilities(observed, expected)


@pytest.mark.parametrize('attributes', [4, 5, 6, 7])
def test_capability_comparison_preserves_enabled_native_attributes(attributes):
    rows = [{'sid': 'one', 'attributes': attributes}]
    assert fixture.validate_capabilities(rows, ['one']) == rows


def run_control(parent, name, names, operation, jobs, *, common=False, explicit=False, runtime=None):
    workspace = ac.AppContainerWorkspace(parent, name)
    stage = workspace.directory / 'runtime'
    manifest = stage / 'fixture.manifest'; manifest.write_bytes(manifest_bytes(common))
    original = {}
    if runtime:
        source = Path(runtime)
        original = {source / item: _sha((source / item).read_bytes()) for item in ('python.exe', 'python311.dll')}
        shutil.copytree(source, stage, dirs_exist_ok=True)
        image = stage / 'python.exe'
        command = (str(image), '-I', '-S', '-B', '-c', "open('ready','wb').write(b'generated')")
        inputs = (image, stage / 'python311.dll')
    else:
        image = stage / 'generated-startup.exe'
        image.write_bytes(executable('read' if operation == 'missing' else operation,
            stage / 'absent.manifest' if operation == 'missing' else manifest, explicit_directory=explicit))
        command = (str(image),)
        inputs = (image, manifest)
    hashes = {path: _sha(path.read_bytes()) for path in inputs}
    service = TrainingProcessService()
    plan = service.prepare(workspace.directory / 'runs', 'startup', command,
        inputs=(*inputs, Path(__file__), Path(fixture.__file__), Path(executable.__code__.co_filename)),
        preview_fingerprint=_sha(_bytes({'profile': fixture.PROFILE, 'capabilities': names,
            'operation': operation, 'common': common, 'explicit_directory': explicit})), timeout_seconds=20)
    owners = []
    with ac.AppContainerProfile(workspace, plan) as profile:
        profile.grant_staging(stage)
        def backend(owner_name):
            owner = ac.WindowsAppContainerJob(owner_name, profile) if names is None else fixture.ComparisonJob(owner_name, profile, names)
            owners.append(owner)
            return owner
        service.backend = backend
        result = service.execute(plan, plan.fingerprint, jobs)
        assert result.tree_stopped and not jobs.active(), result.message
        assert result.exit_code is not None, result.message
        assert len(owners[0].token_checks) == 2
        assert result.status == ('exited_unverified' if result.exit_code == 0 else 'failed'), result.message
        row = {'names': names, 'operation': operation, 'common_controls': common,
            'explicit_directory': explicit, 'exit_code': result.exit_code, 'status': result.status,
            'tree_stopped': result.tree_stopped, 'process_fingerprint': plan.fingerprint,
            'root_tokens': owners[0].token_checks,
            'boundaries': getattr(owners[0], 'boundaries', []),
            'ready': (plan.destination / 'work/ready').is_file()}
        if row['ready']:
            assert runtime and (plan.destination / 'work/ready').read_bytes() == b'generated'
        if names is not None:
            assert len(row['boundaries']) == 3
            row['derived_capabilities'] = [{'name': value['name'], 'sid': value['sid']} for value in owners[0].records]
    assert (workspace.directory / ac.DELETED).is_file()
    assert all(_sha(path.read_bytes()) == digest for path, digest in {**hashes, **original}.items())
    (workspace.directory / 'comparison.json').write_bytes(_bytes(row))
    return row


@pytest.mark.skipif(os.name != 'nt' or platform.machine().lower() not in ('amd64', 'x86_64')
    or os.environ.get('COLLECTIGEN_TEST_LPAC_CAPABILITIES') != '1', reason='Explicit generated capability comparison opt-in required.')
def test_native_generated_capability_comparison(tmp_path):
    jobs = BackgroundJobManager(); rows = []; working = []
    def compare(names, label):
        current = []
        for operation, common, explicit in (('read', False, False), ('missing', False, False),
                ('activate', False, False), ('activate', False, True), ('activate', True, True)):
            row = run_control(tmp_path, label + '-' + str(len(current)), names, operation, jobs,
                common=common, explicit=explicit)
            expected = (0,) if operation == 'read' or names is None else ((2,) if operation == 'missing' else (0, 5))
            if operation == 'missing': expected = (2,)
            assert row['exit_code'] in expected, row
            current.append(row); rows.append(row)
        return all(row['exit_code'] == 0 for row in current if row['operation'] == 'activate')
    try:
        assert compare(None, 'ordinary')
        if compare((), 'zero'):
            working.append(())
        else:
            for names, label in ((('registryRead',), 'registry'), (('lpacCom',), 'com')):
                if compare(names, label): working.append(names)
            if not working and compare(('registryRead', 'lpacCom'), 'combined'):
                working.append(('registryRead', 'lpacCom'))
        runtime = os.environ.get('COLLECTIGEN_TEST_APPCONTAINER_RUNTIME')
        startup = []
        if working and runtime:
            for index, names in enumerate(working):
                row = run_control(tmp_path, 'python-' + str(index), names, 'python', jobs, runtime=runtime)
                assert row['exit_code'] in (0, 0xC0000022), row
                assert row['ready'] is (row['exit_code'] == 0)
                startup.append(row)
        (tmp_path / 'capability-evidence.json').write_bytes(_bytes({'schema_version': 1,
            'profile': fixture.PROFILE, 'controls': rows, 'activation_candidates': working,
            'python_startup': startup, 'network_capabilities_added': False,
            'host_permissions_modified': False, 'production_policy_changed': False,
            'offline_execution_verified': False, 'execution_ready': False}))
    finally:
        jobs.shutdown()
