"""Generated Windows activation startup holds, distinct from trainer readiness."""
import os
from pathlib import Path
import platform

import pytest

from core.background_jobs import BackgroundJobManager
from core import training_appcontainer as ac
from core import training_offline_policy as policy
from core.training_process import TrainingProcessService, TrainingProcessError, _bytes, _sha
from tests.training_startup_fixture import executable, manifest_bytes


EXPECTED = os.environ.get('COLLECTIGEN_TEST_LPAC_ACTIVATION')
NATIVE = pytest.mark.skipif(os.name != 'nt' or platform.machine().lower() not in ('amd64', 'x86_64')
    or EXPECTED is None, reason='Opt in to generated x64 Windows activation-context qualification.')


@NATIVE
@pytest.mark.parametrize('common,explicit,operation,missing', [
    (common, explicit, operation, False)
    for common in (False, True) for explicit in (False, True) for operation in ('read', 'activate')
] + [(False, False, 'read', True)])
def test_generated_manifest_access_and_activation(tmp_path, common, explicit, operation, missing):
    assert EXPECTED in ('ready', 'access_denied')
    jobs = BackgroundJobManager()
    results = []
    try:
        for lpac in (False, True):
            workspace = ac.AppContainerWorkspace(tmp_path, 'lpac' if lpac else 'ordinary')
            runtime = workspace.directory / 'runtime'
            manifest = runtime / 'fixture.manifest'
            manifest.write_bytes(manifest_bytes(common))
            image = runtime / 'generated-startup.exe'
            image.write_bytes(executable(operation, runtime / 'absent.manifest' if missing else manifest,
                explicit_directory=explicit))
            unchanged = {path: _sha(path.read_bytes()) for path in (manifest, image)}
            service = TrainingProcessService()
            plan = service.prepare(workspace.directory / 'runs', 'startup', (str(image),),
                inputs=(manifest, image, Path(__file__), Path(executable.__code__.co_filename)),
                preview_fingerprint=_sha(_bytes({'common': common, 'explicit_directory': explicit,
                    'operation': operation, 'missing': missing, 'lpac': lpac})), timeout_seconds=10)
            ordinary = []
            class OrdinaryControl(ac.WindowsAppContainerJob):
                def resume(self):
                    ordinary.append(ac.token_profile(self.process, include_lpac=True)['least_privileged'])
                    super().resume()
            with ac.AppContainerProfile(workspace, plan) as profile:
                profile.grant_staging(runtime)
                audit = policy.LoadingPolicy(profile) if lpac else None
                service.backend = lambda name: policy.WindowsLpacJob(name, profile, audit) if lpac else OrdinaryControl(name, profile)
                result = service.execute(plan, plan.fingerprint, jobs)
                expected_code = 2 if missing else (5 if lpac and operation == 'activate' and EXPECTED == 'access_denied' else 0)
                assert result.tree_stopped and not jobs.active(), result.message
                assert result.exit_code == expected_code, result.message
                assert result.status == ('failed' if expected_code else 'exited_unverified'), result.message
                if audit:
                    assert [row['boundary'] for row in audit.boundaries] == list(policy.BOUNDARIES[:3])
                    assert len(audit.root_tokens) == 2 and all(row['least_privileged'] for row in audit.root_tokens)
                    # No loading barrier or live-child evidence: never a full-policy receipt.
                    with pytest.raises(TrainingProcessError):
                        audit.receipt()
                else:
                    assert ordinary == [False]
                results.append({'lpac': lpac, 'exit_code': result.exit_code, 'status': result.status,
                    'tree_stopped': result.tree_stopped, 'process_fingerprint': plan.fingerprint,
                    'root_tokens': audit.root_tokens if audit else [],
                    'boundaries': audit.boundaries if audit else []})
            assert (workspace.directory / ac.DELETED).is_file()
            assert all(_sha(path.read_bytes()) == identity for path, identity in unchanged.items())
        (tmp_path / 'activation-evidence.json').write_bytes(_bytes({
            'schema_version': 1, 'operation': operation, 'common_controls': common,
            'explicit_assembly_directory': explicit, 'missing_file_control': missing,
            'expected_activation': EXPECTED, 'controls': results,
            'runtime_modified': False, 'host_permissions_modified': False,
            'full_lpac_loading_verified': False, 'offline_execution_verified': False,
            'execution_ready': False}))
    finally:
        jobs.shutdown()
