from copy import deepcopy
import json

import pytest

from core import training_progress as progress


PROCESS, CONTRACT, CHECKPOINT = 'a' * 64, 'b' * 64, 'c' * 64


def writer(tmp_path, clock=lambda: 0):
    return progress.TrainingProgressWriter(tmp_path, PROCESS, CONTRACT, 10000, clock=clock)


def test_live_progress_is_coalesced_and_completion_has_a_bound_final_snapshot(tmp_path):
    now = [0]
    output = writer(tmp_path, lambda: now[0])
    first = output.publish('starting', 0, 0)
    for step in range(1, 100):
        assert output.publish('running', step, 1, loss=.25) == first
    now[0] = 2
    running = output.publish('running', 100, 1, loss=.25)
    assert running != first
    checkpoint = output.publish('checkpoint', 100, 1, checkpoint_sequence=0, checkpoint_tip=CHECKPOINT)
    final = output.publish('completed', 10000, 100, loss=.1, checkpoint_sequence=9, checkpoint_tip='d' * 64)
    value, digest = progress.read_progress(tmp_path, PROCESS, CONTRACT)
    assert digest == final and final != checkpoint
    assert value['optimizer_step'] == 10000 and value['revision'] == 4
    assert [path.name for path in tmp_path.iterdir()] == [progress.NAME]
    assert (tmp_path / progress.NAME).stat().st_size <= progress.MAX_BYTES
    with pytest.raises(ValueError, match='transition'):
        output.publish('running', 10000, 100)


@pytest.mark.parametrize('field,value', [('optimizer_step', True), ('max_train_steps', 0),
    ('revision', -1), ('state', 'verified'), ('loss', float('nan')), ('loss', float('inf')),
    ('checkpoint_sequence', True), ('process_fingerprint', 'x' * 64)])
def test_invalid_observations_never_replace_current_progress(tmp_path, field, value):
    output = writer(tmp_path)
    output.publish('starting', 0, 0)
    current, digest = progress.read_progress(tmp_path, PROCESS, CONTRACT)
    invalid = {**deepcopy(current), field: value}
    with pytest.raises(ValueError):
        progress.validate_progress(invalid, PROCESS, CONTRACT)
    assert progress.read_progress(tmp_path, PROCESS, CONTRACT)[1] == digest


def test_wrong_run_changed_record_and_backwards_step_are_rejected(tmp_path):
    output = writer(tmp_path)
    output.publish('running', 10, 1)
    with pytest.raises(ValueError):
        progress.read_progress(tmp_path, 'e' * 64, CONTRACT)
    with pytest.raises(ValueError, match='transition'):
        output.publish('checkpoint', 9, 1, checkpoint_sequence=0, checkpoint_tip=CHECKPOINT)
    path = tmp_path / progress.NAME
    value = json.loads(path.read_bytes())
    value['optimizer_step'] = 11
    path.write_bytes(progress._bytes(value))
    with pytest.raises(ValueError, match='changed'):
        output.publish('checkpoint', 12, 1, checkpoint_sequence=0, checkpoint_tip=CHECKPOINT)


def test_full_disk_during_next_observation_retains_last_complete_record(tmp_path, monkeypatch):
    output = writer(tmp_path)
    first = output.publish('starting', 0, 0)
    def failed_write(*args):
        raise OSError('generated full disk')
    monkeypatch.setattr(progress, '_write_new', failed_write)
    with pytest.raises(OSError):
        output.publish('checkpoint', 1, 1, checkpoint_sequence=0, checkpoint_tip=CHECKPOINT)
    assert progress.read_progress(tmp_path, PROCESS, CONTRACT)[1] == first


def test_completion_requires_final_step_and_checkpoint(tmp_path):
    output = writer(tmp_path)
    output.publish('starting', 0, 0)
    with pytest.raises(ValueError):
        output.publish('completed', 9999, 1, checkpoint_sequence=0, checkpoint_tip=CHECKPOINT)
    with pytest.raises(ValueError):
        output.publish('completed', 10000, 1)
    with pytest.raises(ValueError, match='already_exists'):
        writer(tmp_path)


@pytest.mark.parametrize('sequence,tip', [(None, None), (0, CHECKPOINT), (1, 'e' * 64)])
def test_published_checkpoint_never_regresses_or_changes_identity(tmp_path, sequence, tip):
    output = writer(tmp_path)
    before = output.publish('checkpoint', 20, 1, checkpoint_sequence=1, checkpoint_tip=CHECKPOINT)
    with pytest.raises(ValueError, match='checkpoint_changed'):
        output.publish('running', 21, 1, checkpoint_sequence=sequence, checkpoint_tip=tip)
    assert progress.read_progress(tmp_path, PROCESS, CONTRACT)[1] == before
