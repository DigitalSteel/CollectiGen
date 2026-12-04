"""Failed recovery persistence must precede native or artifact side effects."""
from pathlib import Path

import pytest

from core.trainer_environment import TrainerEnvironmentService, TrainerHealth
from core.trainer_environment_pack import TrainerEnvironmentPack
from core.trainer_runtime_health import TrainerRuntimeHealthService
from tests.test_trainer_environment import make_software
from tests.test_trainer_runtime_acquisition import service as acquisition_service, acquire
from tests.test_trainer_runtime_health import fixture as health_fixture


def failed_recorder(*_):
    raise OSError('generated recovery store unavailable')


def test_acquisition_keeps_exact_attempt_before_any_network_or_artifact_read(tmp_path):
    service = acquisition_service(tmp_path)
    observed = []
    def retain(attempt, fingerprint):
        assert fingerprint == service.plan.fingerprint
        assert set(path.name for path in attempt.iterdir()) == {'acquisition.json'}
        observed.append(attempt)
    result, calls = acquire(service, retain_attempt=retain)
    assert observed == [result.attempt] and len(calls) == 2


def test_failed_attempt_recorder_prevents_network_and_retains_failure(tmp_path):
    service = acquisition_service(tmp_path)
    calls = []
    def retain(attempt, fingerprint):
        calls.append(attempt)
        failed_recorder()
    with pytest.raises(OSError, match='recovery store'):
        service.acquire(confirmed_fingerprint=service.plan.fingerprint,
            storage_usage=lambda: 0, retain_attempt=retain,
            opener=lambda *_: pytest.fail('Network must wait for recovery persistence'))
    assert len(calls) == 1
    assert set(path.name for path in calls[0].iterdir()) == {'acquisition.json', 'failure.json'}


@pytest.mark.parametrize('action', ['install', 'repair', 'import'])
def test_failed_stage_recorder_prevents_copy_and_health_for_every_new_generation(tmp_path, action):
    source, profile = make_software(tmp_path)
    origin = TrainerEnvironmentService(tmp_path / 'origin', profile,
        health_probe=lambda *_: TrainerHealth(True, 'generated health'))
    pack = tmp_path / 'software.zip'
    if action == 'import':
        generation = origin.install(source)
        TrainerEnvironmentPack(origin).export(generation.generation_id, pack)
    stages = []
    def retain(stage, fingerprint):
        assert fingerprint == profile.sha256 and (stage / 'operation.json').is_file()
        assert list((stage / 'software').iterdir()) == []
        stages.append(stage)
        failed_recorder()
    target = TrainerEnvironmentService(tmp_path / 'target', profile, retain_stage=retain,
        health_probe=lambda *_: pytest.fail('Health must wait for recovery persistence'))
    with pytest.raises(OSError, match='recovery store'):
        if action == 'import': TrainerEnvironmentPack(target).import_pack(pack)
        else: getattr(target, action)(source)
    assert len(stages) == 1 and list((stages[0] / 'software').iterdir()) == []
    assert not (target.root / 'active.json').exists()
    assert target.recover_interrupted() == (stages[0].name,)


@pytest.mark.parametrize('fault', ['record', 'cancel'])
def test_health_recorder_failure_or_cancellation_never_invokes_native_owner(tmp_path, fault):
    service, root, profile, process, _ = health_fixture(tmp_path)
    retained = []
    stopped = False
    def retain(plan):
        nonlocal stopped
        assert Path(plan.command[-1]).is_file() and not plan.destination.exists()
        retained.append(plan)
        if fault == 'record': failed_recorder()
        stopped = True
    service.retain_plan = retain
    service.should_cancel = lambda: stopped
    result = service.check(root, profile)
    assert result.status == ('failed' if fault == 'record' else 'cancelled')
    assert not result.health.healthy and process.calls == []
    assert retained == [result.plan] and not result.plan.destination.exists()


def test_health_retains_exact_plan_before_native_execution(tmp_path):
    service, root, profile, process, _ = health_fixture(tmp_path)
    retained = []
    def retain(plan):
        assert process.calls == []
        retained.append(plan)
    service.retain_plan = retain
    result = service.check(root, profile)
    assert result.health.healthy and retained == [result.plan]
    assert process.calls[0][0] == retained[0]


@pytest.mark.parametrize('boundary', ['attempt', 'stage', 'health'])
def test_invalid_recorders_fail_before_mutation(tmp_path, boundary):
    if boundary == 'attempt':
        service = acquisition_service(tmp_path)
        with pytest.raises(ValueError, match='recorder'):
            acquire(service, retain_attempt=True)
        assert not service.root.exists()
    elif boundary == 'stage':
        _, profile = make_software(tmp_path)
        target = tmp_path / 'managed'
        with pytest.raises(ValueError, match='recorder'):
            TrainerEnvironmentService(target, profile, retain_stage=True)
        assert not target.exists()
    else:
        target = tmp_path / 'health'
        with pytest.raises(ValueError, match='recorder'):
            TrainerRuntimeHealthService(object(), target, retain_plan=True)
        assert not target.exists()
