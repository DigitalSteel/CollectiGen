"""Trainer setup joins the durable shared queue without an exclusive GPU deadlock."""
from dataclasses import asdict
import json
from pathlib import Path
from threading import Event

import pytest

from core.background_jobs import BackgroundJobManager
from core.events import EventBus
from core.setup_operation_queue import SetupOperation, SetupOperationQueue
from tests.test_setup_operation_queue import setup_queue_environment, _wait_for


def request(tmp_path):
    return {'review_path': str(tmp_path / 'explicit-review.json'), 'review_sha256': 'a' * 64}


def test_trainer_can_acquire_contained_gpu_slot_without_blocking_confirmed_queue_order(setup_queue_environment):
    settings, path = setup_queue_environment
    jobs = BackgroundJobManager()
    entered, finish = Event(), Event()
    order = []
    def execute(operation, *, should_cancel, progress):
        order.append(operation.label)
        gpu, acquired = jobs.try_acquire('Generated native health', resource='gpu', key='generated-health')
        assert acquired, 'Trainer setup held an exclusive job over nested native health'
        entered.set()
        try:
            assert finish.wait(3)
            assert not should_cancel()
            progress(1, 1, 'Generated health verified')
        finally:
            jobs.release(gpu.id, state='complete')
        return 'Trainer generation retained; activation requires its own review.'
    queue = SetupOperationQueue(settings, jobs, EventBus(), path, trainer_executor=execute)
    try:
        params = request(path.parent)
        first = queue.enqueue_confirmed('setup_trainer_runtime', 'Prepare trainer', params)
        assert entered.wait(3)
        duplicate = queue.enqueue_confirmed('setup_trainer_runtime', 'Duplicate', params)
        assert not duplicate.accepted and duplicate.operation.id == first.operation.id
        second = queue.enqueue_confirmed('setup_exiftool', 'Following component', {})
        assert next(row for row in queue.snapshot() if row.id == second.operation.id).state == 'waiting'
        finish.set()
        _wait_for(lambda: all(row.state not in {'waiting','running'} for row in queue.snapshot()))
        assert queue.snapshot()[0].state == 'complete' and order == ['Prepare trainer']
        assert queue.snapshot()[0].params == params
    finally:
        finish.set(); jobs.shutdown()


def test_trainer_restart_keeps_exact_review_reference_and_requires_executor_revalidation(setup_queue_environment):
    settings, path = setup_queue_environment
    params = request(path.parent)
    operation = SetupOperation('b' * 32, 'setup_trainer_runtime', 'Restore trainer', params,
        SetupOperationQueue._request_key('setup_trainer_runtime', params), 1, state='running')
    path.write_text(json.dumps({'schema_version':1, 'operations':[asdict(operation)]}), encoding='utf-8')
    jobs = BackgroundJobManager(); seen = []
    def execute(row, **kwargs):
        seen.append(row.params)
        raise RuntimeError('Generated stale reviewed assets; nothing was installed')
    queue = SetupOperationQueue(settings, jobs, EventBus(), path, trainer_executor=execute)
    try:
        assert queue.snapshot()[0].state == 'waiting'
        assert seen == []
        queue.start_pending()
        _wait_for(lambda: queue.snapshot()[0].state == 'failed')
        assert seen == [params] and queue.snapshot()[0].attempts == 1
        assert 'stale reviewed assets' in queue.snapshot()[0].error
    finally: jobs.shutdown()


def test_running_trainer_cancellation_waits_for_executor_cleanup(setup_queue_environment):
    settings, path = setup_queue_environment
    jobs = BackgroundJobManager(); entered, cleaned = Event(), Event()
    def execute(operation, *, should_cancel, progress):
        entered.set()
        _wait_for(should_cancel)
        cleaned.set()
        raise InterruptedError('Generated trainer setup cancellation')
    queue = SetupOperationQueue(settings, jobs, EventBus(), path, trainer_executor=execute)
    try:
        value = queue.enqueue_confirmed('setup_trainer_runtime', 'Prepare trainer', request(path.parent))
        assert entered.wait(3)
        assert queue.cancel_operation(value.operation.id)[0]
        _wait_for(lambda: queue.snapshot()[0].state == 'cancelled')
        assert cleaned.is_set()
        assert 'before setup started' not in queue.snapshot()[0].detail
    finally: jobs.shutdown()


@pytest.mark.parametrize('fault', ['extra', 'relative', 'hash', 'nested', 'nul'])
def test_invalid_trainer_review_never_enters_queue(setup_queue_environment, fault):
    settings, path = setup_queue_environment
    params = request(path.parent)
    if fault == 'extra': params['download'] = True
    elif fault == 'relative': params['review_path'] = 'relative.json'
    elif fault == 'hash': params['review_sha256'] = 'latest'
    elif fault == 'nested': params['review_path'] = {'path': str(path)}
    else: params['review_path'] += '\0'
    jobs = BackgroundJobManager()
    try:
        queue = SetupOperationQueue(settings, jobs, EventBus(), path)
        with pytest.raises(ValueError, match='saved review'):
            queue.enqueue_confirmed('setup_trainer_runtime', 'Invalid trainer', params)
        assert queue.snapshot() == () and not path.exists()
    finally: jobs.shutdown()


def test_changed_persisted_trainer_reference_holds_queue_without_rewriting(setup_queue_environment):
    settings, path = setup_queue_environment
    params = request(path.parent)
    operation = SetupOperation('b' * 32, 'setup_trainer_runtime', 'Trainer', params, 'c' * 64, 1)
    raw = json.dumps({'schema_version':1, 'operations':[asdict(operation)]}).encode()
    path.write_bytes(raw)
    jobs = BackgroundJobManager()
    try:
        queue = SetupOperationQueue(settings, jobs, EventBus(), path,
            trainer_executor=lambda *_args, **_kwargs: pytest.fail('Changed review ran'))
        queue.start_pending()
        assert queue.load_error and path.read_bytes() == raw
    finally: jobs.shutdown()
