"""Synthetic clocks exercise bounded trainer IO/health phases without waiting."""
from __future__ import annotations

from dataclasses import dataclass
from threading import Event
from types import SimpleNamespace

import pytest

from core import trainer_environment as environment
from core import training_file_inventory as inventory
from core.trainer_environment import TrainerEnvironmentService, TrainerHealth
from core.training_file_inventory import FileInventoryError
from test_trainer_environment import make_software


@dataclass
class Clock:
    value: float = 10000.0

    def monotonic(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    source, profile = make_software(tmp_path)
    service = TrainerEnvironmentService(tmp_path / 'managed', profile,
        health_probe=lambda *_: TrainerHealth(True, 'Generated setup fixture'))
    old = service.install(source, activate=True)
    candidate = service.install(source)
    pointer = (service.root / 'active.json').read_bytes()
    receipts = {item.generation_id: (item.software_root.parent / 'receipt.json').read_bytes()
        for item in (old, candidate)}
    clock = Clock()
    # Replace only these module bindings; pytest and real filesystem timestamps
    # retain their normal clock, and the inventory control uses our same clock.
    phase_time = SimpleNamespace(monotonic=clock.monotonic, time=environment.time.time)
    monkeypatch.setattr(environment, 'time', phase_time)
    monkeypatch.setattr(inventory, 'time', phase_time)
    return SimpleNamespace(service=service, source=source, old=old,
        candidate=candidate, pointer=pointer, receipts=receipts, clock=clock)


def invoke(prepared, operation, *, cancel=None):
    if operation == 'install':
        return prepared.service.install(prepared.source, activate=True, cancel=cancel)
    if operation == 'existing':
        return prepared.service.inspect_existing(prepared.source, cancel=cancel)
    return prepared.service.activate(prepared.candidate.generation_id, cancel=cancel)


def preserved(prepared):
    service = prepared.service
    assert (service.root / 'active.json').read_bytes() == prepared.pointer
    assert service.status().generation.generation_id == prepared.old.generation_id
    for item in (prepared.old, prepared.candidate):
        assert (item.software_root.parent / 'receipt.json').read_bytes() == prepared.receipts[item.generation_id]
        assert service.verify_generation(item.generation_id).health_inventory_sha256 == item.health_inventory_sha256


def rejected(prepared, operation, *, cancel=None):
    if operation == 'existing':
        result = invoke(prepared, operation, cancel=cancel)
        assert result.state == 'unverified' and result.generation is None
        assert 'bounded inspection time' in result.details
    else:
        with pytest.raises(FileInventoryError, match='bounded inspection time'):
            invoke(prepared, operation, cancel=cancel)
    preserved(prepared)


@pytest.mark.parametrize('operation', ['install', 'existing', 'activate'])
@pytest.mark.parametrize('duration', [275, environment.HEALTH_PHASE_SECONDS - 1])
def test_valid_long_health_gets_its_own_budget_and_fresh_post_health_io(
        prepared, operation, duration):
    assert environment.MAX_SECONDS < duration < environment.HEALTH_PHASE_SECONDS
    calls = []
    def health(root, profile):
        calls.append((root, profile.sha256))
        prepared.clock.advance(duration)
        return TrainerHealth(True, 'Generated long but bounded health')
    prepared.service.health_probe = health
    result = invoke(prepared, operation)
    assert len(calls) == (2 if operation == 'install' else 1)
    generation = result.generation if operation == 'existing' else result
    assert generation.health.healthy and not generation.execution_ready
    if operation == 'existing':
        assert result.state == 'healthy'
        preserved(prepared)
    else:
        expected = result.generation_id if operation == 'install' else prepared.candidate.generation_id
        assert prepared.service.status().generation.generation_id == expected
    for item in (prepared.old, prepared.candidate):
        assert (item.software_root.parent / 'receipt.json').read_bytes() == prepared.receipts[item.generation_id]


@pytest.mark.parametrize('operation', ['install', 'existing', 'activate'])
def test_health_over_its_own_bound_preserves_prior_active_and_ready_generations(prepared, operation):
    calls = []
    def health(*_):
        calls.append(True)
        prepared.clock.advance(environment.HEALTH_PHASE_SECONDS + 1)
        return TrainerHealth(True, 'An over-budget result must not confer health')
    prepared.service.health_probe = health
    rejected(prepared, operation)
    assert len(calls) == 1
    assert len(prepared.service.recover_interrupted()) == (1 if operation == 'install' else 0)


@pytest.mark.parametrize('operation', ['install', 'existing', 'activate'])
@pytest.mark.parametrize('when', ['before_health', 'during_health'])
def test_cancellation_still_prevents_long_health_publication(prepared, operation, when):
    stop, calls = Event(), []
    if when == 'before_health':
        stop.set()
    def health(*_):
        calls.append(True)
        prepared.clock.advance(275)
        stop.set()
        return TrainerHealth(True, 'Cancellation overrides a healthy result')
    prepared.service.health_probe = health
    with pytest.raises(InterruptedError, match='cancelled'):
        invoke(prepared, operation, cancel=stop.is_set)
    assert len(calls) == (0 if when == 'before_health' else 1)
    preserved(prepared)


@pytest.mark.parametrize('operation', ['install', 'existing', 'activate'])
def test_expired_pre_health_io_is_not_renewed_for_the_probe(prepared, operation, monkeypatch):
    original, calls, verifications = environment._verify_software, [], []
    def verify(*args):
        result = original(*args)
        if not verifications:
            prepared.clock.advance(environment.MAX_SECONDS + 1)
        verifications.append(True)
        return result
    monkeypatch.setattr(environment, '_verify_software', verify)
    def health(*_):
        calls.append(True)
        return TrainerHealth(True, 'Must not run after expired IO')
    prepared.service.health_probe = health
    rejected(prepared, operation)
    assert calls == []


@pytest.mark.parametrize('operation', ['install', 'existing', 'activate'])
def test_post_health_io_keeps_its_own_180_second_limit(prepared, operation, monkeypatch):
    original, health_returned, expired = environment._verify_software, [], []
    def health(*_):
        prepared.clock.advance(275)
        health_returned.append(True)
        return TrainerHealth(True, 'Generated valid health before slow readback')
    def verify(*args):
        if health_returned and not expired:
            prepared.clock.advance(environment.MAX_SECONDS + 1)
            expired.append(True)
        return original(*args)
    prepared.service.health_probe = health
    monkeypatch.setattr(environment, '_verify_software', verify)
    rejected(prepared, operation)
    assert len(health_returned) == 1 and expired == [True]


def test_each_install_io_phase_has_a_complete_bounded_budget(prepared, monkeypatch):
    original_verify = environment._verify_software
    original_copy = environment._copy_file
    phases = []
    copied = []
    def verify(root, profile, cancel, deadline):
        result = original_verify(root, profile, cancel, deadline)
        prepared.clock.advance(120)
        inventory._control(cancel, deadline)
        phases.append('verify')
        return result
    def copy(*args):
        if not copied:
            prepared.clock.advance(120)
            copied.append(True)
        return original_copy(*args)
    monkeypatch.setattr(environment, '_verify_software', verify)
    monkeypatch.setattr(environment, '_copy_file', copy)
    result = prepared.service.install(prepared.source)
    assert result.health.healthy and copied == [True]
    assert len(phases) >= 4
    assert prepared.clock.value > 10000 + environment.MAX_SECONDS
    preserved(prepared)


def test_expired_copy_is_not_renewed_for_staged_verification(prepared, monkeypatch):
    original = environment._copy_file
    calls = []
    def copy(*args):
        result = original(*args)
        if not calls:
            prepared.clock.advance(environment.MAX_SECONDS + 1)
        calls.append(True)
        return result
    prepared.service.health_probe = lambda *_: pytest.fail('Expired copy cannot start health')
    monkeypatch.setattr(environment, '_copy_file', copy)
    with pytest.raises(FileInventoryError, match='bounded inspection time'):
        prepared.service.install(prepared.source)
    assert calls
    preserved(prepared)


def test_pack_verification_phases_do_not_spend_the_copy_deadline(prepared, monkeypatch, tmp_path):
    from core import trainer_environment_pack as packs
    monkeypatch.setattr(packs, 'time', environment.time)
    pack = packs.TrainerEnvironmentPack(prepared.service)
    original = pack.inspect
    def inspect(*args, **kwargs):
        result = original(*args, **kwargs)
        prepared.clock.advance(120)
        return result
    monkeypatch.setattr(pack, 'inspect', inspect)
    result = pack.export(prepared.old.generation_id, tmp_path / 'software.zip')
    assert result.profile_sha256 == prepared.service.profile.sha256
    assert prepared.clock.value == 10240
    preserved(prepared)


@pytest.mark.parametrize('size,count,expected', [(0, 1, 180), (6432253258, 20837, 831), (64 * 1024**3, 200000, 1800)])
def test_software_phase_limit_scales_with_reviewed_bytes_and_files(size, count, expected):
    profile = SimpleNamespace(byte_count=size, files=range(count))
    assert environment.software_phase_seconds(profile) == expected


def test_larger_software_inspection_can_pass_three_minutes_but_remains_bounded(prepared, monkeypatch):
    monkeypatch.setattr(environment, 'software_phase_seconds', lambda profile: 600)
    original = environment._verify_software
    def slow(root, profile, cancel, deadline):
        result = original(root, profile, cancel, deadline)
        prepared.clock.advance(200)
        inventory._control(cancel, deadline)
        return result
    monkeypatch.setattr(environment, '_verify_software', slow)
    prepared.service.health_probe = lambda *_: TrainerHealth(True, 'Generated bounded health')
    result = prepared.service.install(prepared.source)
    assert result.health.healthy
    def expired(root, profile, cancel, deadline):
        prepared.clock.advance(601)
        return original(root, profile, cancel, deadline)
    monkeypatch.setattr(environment, '_verify_software', expired)
    with pytest.raises(FileInventoryError):
        prepared.service.verify_generation(result.generation_id)
