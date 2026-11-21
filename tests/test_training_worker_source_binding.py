"""Synthetic reservation and fixed-closure checks; no child/native process."""
from copy import deepcopy
from dataclasses import replace
import hashlib
import importlib
import json
from pathlib import Path
import sys
from uuid import uuid4

import pytest

from core.training_process import (LOCAL_ENVIRONMENT, ProcessInput,
    TrainingProcessPlan, TrainingProcessService, TrainingRunJournal)
from core.training_source_loader import (SourceLoaderError, WORKER_MODULES,
    canonical, reserved_request, worker_package)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def input_row(path, index):
    selected = ProcessInput.capture(path)
    return {'index': index, 'path': selected.path, 'state': list(selected.state),
            'sha256': selected.sha256, 'purpose': 'owned_code'}


class Reservation:
    """Create the actual parent's receipt/journal without invoking its backend."""
    def __init__(self, root, contract_index=2):
        self.root = root
        self.work = root / 'synthetic-run' / 'work'
        self.work.mkdir(parents=True)
        (self.work.parent / 'events').mkdir()
        self.path = root / 'execution-contract.json'
        sources = [root / 'python.exe', root / 'worker.py', root / 'helper.py']
        for index, path in enumerate(sources):
            path.write_bytes(f'# generated software fixture {index}\n'.encode())
        self.command = (str(sources[0]), '-I', '-S', '-B', '-X', 'utf8',
                        str(sources[1]), str(self.path))
        positions = [index for index in range(4) if index != contract_index]
        self.request = {'schema_version': 1, 'kind': 'synthetic_worker_request',
            'process': {'contract_input_index': contract_index,
                'inputs': [input_row(path, index) for path, index in zip(sources, positions)]}}
        self.path.write_bytes(canonical(self.request))
        selected = [ProcessInput.capture(path) for path in sources]
        selected.insert(contract_index, ProcessInput.capture(self.path))
        state = root.stat()
        self.plan = TrainingProcessPlan('a' * 32, str(root),
            (state.st_dev, state.st_ino), 'synthetic-run', self.command,
            tuple(selected), sha(self.path.read_bytes()), schema_version=3,
            environment_profile=LOCAL_ENVIRONMENT)
        self.plan.validate()
        receipt = TrainingProcessService._receipt(self.plan)
        journal = TrainingRunJournal(self.work.parent)
        journal.append('reserved', {'plan': receipt,
            'fingerprint': sha(canonical(receipt))}, '')
        self.event_path = self.work.parent / 'events' / '000.json'

    def event(self):
        return json.loads(self.event_path.read_bytes())

    def write_event(self, event, *, seal=False):
        if seal:
            event['details']['fingerprint'] = sha(canonical(event['details']['plan']))
        self.event_path.write_bytes(canonical(event))

    def write_request(self, request, *, rebind=False):
        """Resealing leaves all other reserved input receipts unchanged."""
        self.path.write_bytes(canonical(request))
        if rebind:
            original_index = self.request['process']['contract_input_index']
            selected = list(self.plan.inputs)
            selected[original_index] = ProcessInput.capture(self.path)
            plan = replace(self.plan, inputs=tuple(selected),
                           preview_fingerprint=sha(self.path.read_bytes()))
            event = self.event()
            event['details']['plan'] = TrainingProcessService._receipt(plan)
            self.write_event(event, seal=True)

    def load(self, **kwargs):
        return reserved_request(self.path, command=kwargs.get('command', self.command),
                                work=kwargs.get('work', self.work))


@pytest.fixture
def reservation(tmp_path):
    return Reservation(tmp_path)


@pytest.mark.parametrize('contract_index', [1, 2, 3])
def test_reserved_request_accepts_actual_parent_receipt_and_indexed_rows(tmp_path, contract_index):
    selected = Reservation(tmp_path, contract_index)
    value, rows = selected.load()
    event = selected.event()
    assert value == selected.request and rows is value['process']['inputs']
    assert all(set(item) == {'sha256', 'size'} for item in event['details']['plan']['inputs'])
    assert event['details']['plan']['command_sha256'] == sha(canonical(selected.command))
    assert event['details']['plan']['preview_fingerprint'] == sha(selected.path.read_bytes())
    journal_rows, _ = TrainingRunJournal(selected.work.parent).read()
    assert journal_rows == [event]


def test_reserved_request_uses_explicit_indices_not_request_list_order(reservation):
    request = deepcopy(reservation.request)
    request['process']['inputs'].reverse()
    reservation.write_request(request, rebind=True)
    assert reservation.load()[1] == request['process']['inputs']


def test_reserved_request_defaults_to_actual_work_directory(reservation, monkeypatch):
    monkeypatch.chdir(reservation.work)
    assert reserved_request(reservation.path, command=reservation.command)[0] == reservation.request


@pytest.mark.parametrize('field', ['path', 'purpose', 'state', 'sha256'])
def test_unreserved_request_substitution_is_rejected(reservation, field):
    request = deepcopy(reservation.request)
    row = request['process']['inputs'][0]
    row[field] = list(reversed(row[field])) if field == 'state' else 'substituted'
    reservation.write_request(request)
    with pytest.raises(SourceLoaderError, match='request_changed'):
        reservation.load()


@pytest.mark.parametrize('position', [0, 1, 6, 7])
def test_reserved_request_rejects_different_actual_command(reservation, position):
    command = list(reservation.command)
    command[position] += '-substituted'
    with pytest.raises(SourceLoaderError, match='request_changed'):
        reservation.load(command=tuple(command))


@pytest.mark.parametrize('index', [True, -1, 4, '2', None])
def test_reserved_request_rejects_invalid_contract_input_index(reservation, index):
    request = deepcopy(reservation.request)
    request['process']['contract_input_index'] = index
    reservation.write_request(request, rebind=True)
    with pytest.raises(SourceLoaderError, match='request_changed'):
        reservation.load()


@pytest.mark.parametrize('mutation', ['duplicate', 'contract', 'negative', 'gap', 'boolean', 'missing'])
def test_reserved_request_requires_unique_contiguous_remaining_indices(reservation, mutation):
    request = deepcopy(reservation.request)
    rows = request['process']['inputs']
    if mutation == 'missing':
        rows.pop()
    else:
        rows[1]['index'] = {'duplicate': rows[0]['index'], 'contract': 2,
                           'negative': -1, 'gap': 4, 'boolean': True}[mutation]
    reservation.write_request(request, rebind=True)
    with pytest.raises(SourceLoaderError, match='request_inputs_changed'):
        reservation.load()


@pytest.mark.parametrize('mutation', ['hash', 'size', 'short_state'])
def test_resealed_request_still_must_match_each_original_input_receipt(reservation, mutation):
    request = deepcopy(reservation.request)
    row = request['process']['inputs'][1]
    if mutation == 'hash':
        row['sha256'] = 'f' * 64
    elif mutation == 'size':
        row['state'][2] += 1
    else:
        row['state'].pop()
    reservation.write_request(request, rebind=True)
    with pytest.raises(SourceLoaderError, match='request_inputs_changed'):
        reservation.load()


@pytest.mark.parametrize('field', ['preview_fingerprint', 'command_sha256', 'request_size', 'request_hash'])
def test_reserved_request_checks_all_request_receipt_bindings(reservation, field):
    event = reservation.event()
    plan = event['details']['plan']
    if field == 'request_size':
        plan['inputs'][2]['size'] += 1
    elif field == 'request_hash':
        plan['inputs'][2]['sha256'] = 'f' * 64
    else:
        plan[field] = 'f' * 64
    reservation.write_event(event, seal=True)
    with pytest.raises(SourceLoaderError, match='request_changed'):
        reservation.load()


def test_reserved_request_rejects_receipt_changed_without_its_fingerprint(reservation):
    event = reservation.event()
    event['details']['plan']['timeout_seconds'] += 1
    reservation.write_event(event)
    with pytest.raises(SourceLoaderError, match='reservation_changed'):
        reservation.load()


@pytest.mark.parametrize('field,value', [('state', 'running'), ('sequence', 1),
    ('schema_version', True), ('previous', 'a' * 64), ('extra', 'unapproved')])
def test_reserved_request_requires_exact_first_reserved_event(reservation, field, value):
    event = reservation.event()
    event[field] = value
    reservation.write_event(event)
    with pytest.raises(SourceLoaderError, match='reservation_invalid'):
        reservation.load()


def test_reserved_request_rejects_a_different_workspace_even_with_copied_event(reservation):
    other_work = reservation.root / 'other-run' / 'work'
    other_work.mkdir(parents=True)
    events = other_work.parent / 'events'
    events.mkdir()
    (events / '000.json').write_bytes(reservation.event_path.read_bytes())
    with pytest.raises(SourceLoaderError, match='reservation_changed'):
        reservation.load(work=other_work)


@pytest.mark.parametrize('target', ['request', 'event'])
@pytest.mark.parametrize('mutation', ['whitespace', 'duplicate_field'])
def test_reservation_records_require_exact_canonical_json(reservation, target, mutation):
    path = reservation.path if target == 'request' else reservation.event_path
    raw = path.read_bytes()
    raw = raw + b'\n' if mutation == 'whitespace' else b'{"schema_version":1,' + raw[1:]
    path.write_bytes(raw)
    with pytest.raises(SourceLoaderError, match='record_changed|duplicate_field'):
        reservation.load()


def closure(root, kind='verifier'):
    root.mkdir()
    # The synthetic package must never execute the ordinary package initializer.
    (root / '__init__.py').write_text('raise AssertionError("ordinary package imported")\n', encoding='utf-8')
    rows = []
    for index, name in enumerate(WORKER_MODULES[kind]):
        path = root / (name + '.py')
        source = ('from .training_source_io import VALUE\n' if name == 'training_process'
                  else 'VALUE = 41\n')
        path.write_text(source, encoding='utf-8')
        rows.append(input_row(path, index))
    return rows


def package_name():
    return '_collectigen_binding_test_' + uuid4().hex


@pytest.mark.parametrize('kind', ['execution', 'readiness', 'health', 'verifier'])
def test_each_fixed_worker_closure_loads_only_its_bound_sources(tmp_path, kind):
    root = tmp_path / 'core'
    rows = closure(root, kind)
    name = package_name()
    with worker_package(name, root, rows, kind) as package:
        assert set(package.files) == set(WORKER_MODULES[kind])
        for selected in WORKER_MODULES[kind]:
            module = package.import_module(selected)
            assert module.VALUE == 41 and module.__cached__ is None
            assert Path(module.__file__) == root / (selected + '.py')
        assert package.import_module('training_process').VALUE == 41
    assert not any(key == name or key.startswith(name + '.') for key in sys.modules)


@pytest.mark.parametrize('mutation', ['missing', 'duplicate', 'other_location', 'short_state', 'bad_hash'])
def test_worker_package_requires_one_exact_binding_per_fixed_module(tmp_path, mutation):
    root = tmp_path / 'core'
    rows = closure(root)
    if mutation == 'missing':
        rows.pop()
    elif mutation == 'duplicate':
        rows.append(deepcopy(rows[0]))
    elif mutation == 'other_location':
        rows[0]['path'] = str(tmp_path / Path(rows[0]['path']).name)
    elif mutation == 'short_state':
        rows[0]['state'].pop()
    else:
        rows[0]['sha256'] = 'invalid'
    with pytest.raises(SourceLoaderError, match='worker_input_missing|binding_invalid'):
        worker_package(package_name(), root, rows, 'verifier')


@pytest.mark.parametrize('kind', ['candidate', 'VERIFIER', '', 'core'])
def test_worker_package_rejects_nonfixed_worker_kinds(tmp_path, kind):
    root = tmp_path / 'core'
    rows = closure(root)
    with pytest.raises(SourceLoaderError, match='worker_inputs_invalid'):
        worker_package(package_name(), root, rows, kind)


def test_extra_bound_input_cannot_expand_the_fixed_import_closure(tmp_path):
    root = tmp_path / 'core'
    rows = closure(root)
    unexpected = root / 'unapproved.py'
    unexpected.write_text('raise AssertionError("unapproved module executed")\n', encoding='utf-8')
    rows.append(input_row(unexpected, len(rows)))
    with worker_package(package_name(), root, rows, 'verifier') as package:
        assert 'unapproved' not in package.files
        with pytest.raises(SourceLoaderError, match='module_unapproved'):
            importlib.import_module(package.name + '.unapproved')


def test_bound_source_changed_at_same_size_is_rejected_before_execution(tmp_path):
    root = tmp_path / 'core'
    rows = closure(root)
    selected = root / 'training_source_io.py'
    with worker_package(package_name(), root, rows, 'verifier') as package:
        selected.write_bytes(b'VALUE = 42\n')
        with pytest.raises(SourceLoaderError, match='source_changed'):
            package.import_module('training_process')
        assert package.name + '.training_source_io' not in sys.modules
        assert package.name + '.training_process' not in sys.modules


def test_reserved_rows_feed_worker_closure_without_receipt_paths(tmp_path):
    root = tmp_path / 'core'
    rows = closure(root)
    reservation = Reservation(tmp_path)
    # Build the same parent receipt with the full synthetic source closure.
    executable_rows = [input_row(Path(reservation.command[0]), 0),
                       input_row(Path(reservation.command[6]), 1)]
    for row in rows:
        row['index'] += len(executable_rows)
    rows = executable_rows + rows
    selected = [ProcessInput.capture(row['path']) for row in rows]
    request = deepcopy(reservation.request)
    request['process'] = {'contract_input_index': len(selected), 'inputs': rows}
    reservation.path.write_bytes(canonical(request))
    selected.append(ProcessInput.capture(reservation.path))
    plan = replace(reservation.plan, inputs=tuple(selected),
                   preview_fingerprint=sha(reservation.path.read_bytes()))
    plan.validate()
    event = reservation.event()
    event['details']['plan'] = TrainingProcessService._receipt(plan)
    reservation.write_event(event, seal=True)
    _, bound_rows = reservation.load()
    with worker_package(package_name(), root, bound_rows, 'verifier') as package:
        assert package.import_module('training_process').VALUE == 41
