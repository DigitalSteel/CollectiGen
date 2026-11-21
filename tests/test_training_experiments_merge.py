"""Tiny generated matrices only; no model files or optional tensor runtimes."""
import pytest
from core.training_merge import (
    LoRATerm, MergeCancelled, OPERATIONS, bake_loras, blend_checkpoints,
    capability, combine_loras,
)

BASE = ((1., 2., 3.), (4., 5., 6.))
TERMS = (
    LoRATerm(((1., 2., 3.),), ((2.,), (-1.,)), 0.5, -0.75),
    LoRATerm(((2., 0., 1.), (0., 3., -1.)), ((1., 2.), (3., -1.)), 3., 1.25),
)


def product(term):
    return tuple(tuple(term.strength * term.alpha / len(term.down) * sum(
        term.up[i][k] * term.down[k][j] for k in range(len(term.down)))
        for j in range(len(term.down[0]))) for i in range(len(term.up)))


def assert_matrix(actual, expected):
    for row, reference in zip(actual, expected):
        assert row == pytest.approx(reference)


def test_mixed_rank_combination_equals_weighted_deltas_and_preserves_sources():
    snapshot = repr(TERMS)
    merged = combine_loras(TERMS)
    assert len(merged.down) == 3
    assert len(merged.up[0]) == 3
    assert merged.alpha == 3
    first, second = map(product, TERMS)
    expected = tuple(tuple(a + b for a, b in zip(x, y)) for x, y in zip(first, second))
    assert_matrix(product(merged), expected)
    assert_matrix(bake_loras(BASE, TERMS), tuple(tuple(a + b for a, b in zip(x, y))
                                               for x, y in zip(BASE, expected)))
    assert_matrix(bake_loras(BASE, [merged]), bake_loras(BASE, TERMS))
    assert repr(TERMS) == snapshot
    assert BASE == ((1., 2., 3.), (4., 5., 6.))


@pytest.mark.parametrize('fraction', [0, .25, 1])
def test_checkpoint_blend(fraction):
    assert blend_checkpoints(((1.,),), ((3.,),), fraction) == ((1 + 2 * fraction,),)


@pytest.mark.parametrize('bad', [-.1, 1.1, float('nan'), float('inf'), True, '0.5'])
def test_invalid_blend_coefficient_holds(bad):
    with pytest.raises(ValueError):
        blend_checkpoints(BASE, BASE, bad)


@pytest.mark.parametrize('bad', [(), ((),), ((1.,), (2., 3.)), ((float('nan'),),),
                               ((True,),), [[1.]], ((1.,) * 4097,)])
def test_invalid_or_oversize_matrices_hold(bad):
    with pytest.raises(ValueError):
        blend_checkpoints(bad, bad, .5)


def test_shape_rank_and_count_mismatches_hold():
    with pytest.raises(ValueError, match='ranks'):
        combine_loras([LoRATerm(TERMS[0].down, TERMS[1].up, 1)])
    with pytest.raises(ValueError, match='target shapes'):
        combine_loras([TERMS[0], LoRATerm(((1.,),), ((1.,),), 1)])
    with pytest.raises(ValueError, match='Base'):
        bake_loras(((1.,),), TERMS)
    with pytest.raises(ValueError):
        combine_loras([])
    with pytest.raises(ValueError):
        combine_loras([TERMS[0]] * 5)


def test_rank_growth_limit_checked_before_concatenation():
    term = LoRATerm(tuple((1.,) * 64 for _ in range(40)), ((1.,) * 40,), 40)
    with pytest.raises(ValueError, match='rank exceeds'):
        combine_loras([term, term])


def test_overflow_holds_instead_of_returning_nonfinite_weights():
    term = LoRATerm(((1.,),), ((1e308,),), 1, 2)
    with pytest.raises(ValueError, match='overflowed'):
        combine_loras([term])
    with pytest.raises(ValueError, match='overflowed'):
        bake_loras(((0.,),), [term])


@pytest.mark.parametrize('operation', ['blend', 'combine', 'bake'])
def test_cancel_during_work_returns_no_partial_result(operation):
    calls = []
    def cancel():
        calls.append(True)
        return len(calls) >= 2
    with pytest.raises(MergeCancelled):
        if operation == 'blend':
            blend_checkpoints(BASE, BASE, .5, cancel=cancel)
        elif operation == 'combine':
            combine_loras(TERMS, cancel=cancel)
        else:
            bake_loras(BASE, TERMS, cancel=cancel)


@pytest.mark.parametrize('family', ['anima', 'krea2', 'sdxl', 'anima+krea2'])
@pytest.mark.parametrize('operation', OPERATIONS)
def test_matrix_never_claims_real_family_support(family, operation):
    result = capability(family, operation)
    assert result.status == ('unqualified' if family in {'anima', 'krea2'} else 'unsupported')
    assert result.reason


def test_unknown_operation_rejected():
    with pytest.raises(ValueError):
        capability('krea2', 'convert_sdxl')


# Real-file component boundary: generated safetensors, never installed models.
import hashlib
import json
from core.training_merge_files import (
    MODULE_FAMILIES, _encode, inspect_merge_file, preflight_merge,
    execute_component_merge, review_component_output, _load_small,
)


def adapter_file(tmp_path, name, *, module='networks.lora_anima', base='a' * 64,
                 rank=1, extra_metadata=None, up_value=2.0):
    metadata = {'ss_network_module': module, 'ss_new_sd_model_hash': base,
                'unknown_original_field': 'preserve me'}
    metadata.update(extra_metadata or {})
    target = 'lora_unet_blocks_0_attention_wq'
    tensors = {
        target + '.lora_down.weight': ([rank, 2], tuple(float(i + 1) for i in range(rank * 2))),
        target + '.lora_up.weight': ([2, rank], (up_value,) * (rank * 2)),
        target + '.alpha': ([], (float(rank),)),
    }
    path = tmp_path / name
    path.write_bytes(_encode(tensors, metadata))
    return path


@pytest.mark.parametrize('module,family', MODULE_FAMILIES.items())
def test_file_inspection_preflight_and_verified_output(tmp_path, module, family):
    left = adapter_file(tmp_path, 'left.safetensors', module=module)
    right = adapter_file(tmp_path, 'right.safetensors', module=module, rank=2)
    before = [p.read_bytes() for p in (left, right)]
    inspection = inspect_merge_file(left)
    assert inspection.family == family
    assert inspection.resource_id == 'sha256:' + hashlib.sha256(before[0]).hexdigest()
    assert inspection.issues == ()
    plan = preflight_merge([left, right], tmp_path / 'new-output', strengths=[-.5, 1.5])
    assert plan.component_ready
    assert plan.output_ranks == (('lora_unet_blocks_0_attention_wq', 3),)
    assert plan.ram_estimate_bytes is None
    assert plan.vram_required_bytes == 0
    assert plan.disk_free_bytes >= plan.disk_required_bytes
    progress = []
    output = execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint,
                                     progress=lambda *args: progress.append(args))
    assert review_component_output(output.parent) == 'complete; component-only output verified'
    assert [p.read_bytes() for p in (left, right)] == before
    result = inspect_merge_file(output)
    assert result.family == family
    header, tensors = _load_small(result)
    metadata = header['__metadata__']
    provenance = json.loads(metadata['collectigen_merge_provenance'])
    assert provenance['inputs'][0]['metadata']['unknown_original_field'] == 'preserve me'
    assert provenance['inputs'][0]['strength'] == -.5
    assert provenance['inputs'][1]['resource_id'].startswith('sha256:')
    assert 'component_only' in provenance['qualification']
    assert tensors['lora_unet_blocks_0_attention_wq.alpha'] == (3.,)
    target = 'lora_unet_blocks_0_attention_wq'
    down, up = tensors[target + '.lora_down.weight'], tensors[target + '.lora_up.weight']
    merged_term = LoRATerm(tuple(tuple(down[i * 2:(i + 1) * 2]) for i in range(3)),
                           tuple(tuple(up[i * 3:(i + 1) * 3]) for i in range(2)), 3.)
    assert_matrix(product(merged_term), ((11., 16.), (11., 16.)))
    assert progress[-1][0:2] == (1, 1)
    with pytest.raises(ValueError, match='held'):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint)


@pytest.mark.parametrize('change,expected', [
    ({'module': 'networks.lora'}, 'family declaration'),
    ({'base': 'short'}, '64-digit'),
    ({'extra_metadata': {'ss_network_args': '{"use_rslora":true}'}}, 'scaling extensions'),
    ({'extra_metadata': {'ss_base_model_version': 'krea2'}}, 'Conflicting'),
    ({'extra_metadata': {'modelspec.architecture': 'stable-diffusion-xl/lora'}}, 'Conflicting'),
])
def test_file_family_and_scaling_holds(tmp_path, change, expected):
    path = adapter_file(tmp_path, 'candidate.safetensors', **change)
    assert expected in '; '.join(inspect_merge_file(path).issues)


def test_cross_family_base_and_duplicate_holds(tmp_path):
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', module='musubi_tuner.networks.lora_krea2', base='b' * 64)
    plan = preflight_merge([left, right], tmp_path / 'new')
    assert 'Cross-family' in '; '.join(plan.issues)
    assert 'must match' in '; '.join(plan.issues)
    duplicate = preflight_merge([left, left], tmp_path / 'new')
    assert 'more than once' in '; '.join(duplicate.issues)
    with pytest.raises(ValueError, match='held'):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint)
    assert not (tmp_path / 'new').exists()


@pytest.mark.parametrize('operation', ['blend_checkpoints', 'bake_loras'])
def test_other_file_operations_explicitly_held(tmp_path, operation):
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    plan = preflight_merge([left, right], tmp_path / 'new', operation=operation)
    assert not plan.component_ready
    assert 'checkpoint target mappings' in '; '.join(plan.issues)


def test_stale_source_or_wrong_review_cannot_publish(tmp_path):
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    plan = preflight_merge([left, right], tmp_path / 'new')
    with pytest.raises(ValueError, match='Review'):
        execute_component_merge(plan, reviewed_fingerprint='wrong')
    adapter_file(tmp_path, 'right.safetensors', rank=2, up_value=3.)
    with pytest.raises(ValueError, match='changed'):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint)
    assert not plan.destination.exists()


def test_existing_output_folder_is_never_modified(tmp_path):
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    folder = tmp_path / 'existing'
    folder.mkdir()
    marker = folder / 'original.txt'
    marker.write_bytes(b'original')
    plan = preflight_merge([left, right], folder)
    assert 'already exists' in '; '.join(plan.issues)
    with pytest.raises(ValueError):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint)
    assert marker.read_bytes() == b'original'


def test_cancellation_before_output_reservation_has_no_side_effect(tmp_path):
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    plan = preflight_merge([left, right], tmp_path / 'new')
    with pytest.raises(InterruptedError):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint, should_cancel=lambda: True)
    assert not plan.destination.exists()


def test_cancellation_during_save_retains_explicit_recovery_not_usable_output(tmp_path):
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    plan = preflight_merge([left, right], tmp_path / 'new')
    cancelled = []
    def progress(_done, _total, phase):
        if phase == 'Saving new adapter and verifying output':
            cancelled.append(True)
    with pytest.raises(InterruptedError):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint, progress=progress,
                                should_cancel=lambda: bool(cancelled))
    assert not (plan.destination / 'complete.json').exists()
    assert review_component_output(plan.destination).startswith('interrupted')
    assert (plan.destination / 'prepared.json').is_file()


def test_disk_write_failure_retains_recovery_and_no_completion(tmp_path, monkeypatch):
    from core import training_process
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    plan = preflight_merge([left, right], tmp_path / 'new')
    original = training_process._write_new
    def fail_model(path, raw):
        if path.name == 'merged.safetensors':
            path.write_bytes(raw[:20])
            raise OSError('synthetic disk full')
        original(path, raw)
    monkeypatch.setattr(training_process, '_write_new', fail_model)
    with pytest.raises(OSError):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint)
    assert review_component_output(plan.destination).startswith('interrupted')
    assert not (plan.destination / 'complete.json').exists()


def test_output_tampering_does_not_recover_as_complete(tmp_path):
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    plan = preflight_merge([left, right], tmp_path / 'new')
    output = execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint)
    raw = bytearray(output.read_bytes())
    raw[-1] ^= 1
    output.write_bytes(raw)
    assert review_component_output(output.parent).startswith('uncertain')


def test_malformed_tensor_header_never_uses_pickle_or_filename_family(tmp_path):
    path = tmp_path / 'anima.safetensors'
    path.write_bytes(b'not a model')
    with pytest.raises(RuntimeError):
        inspect_merge_file(path)


def test_unrecognized_tensor_is_held_instead_of_discarded(tmp_path):
    path = adapter_file(tmp_path, 'left.safetensors')
    raw = path.read_bytes()
    length = int.from_bytes(raw[:8], 'little')
    header = json.loads(raw[8:8 + length])
    # Renaming a tensor preserves the safe container but breaks the triplet.
    header['unknown_tensor'] = header.pop('lora_unet_blocks_0_attention_wq.alpha')
    encoded = json.dumps(header).encode()
    path.write_bytes(len(encoded).to_bytes(8, 'little') + encoded + raw[8 + length:])
    assert 'Unrecognized or incomplete' in '; '.join(inspect_merge_file(path).issues)


def test_nonfinite_payload_is_rejected_before_any_output_write(tmp_path):
    import struct
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    raw = bytearray(right.read_bytes())
    length = int.from_bytes(raw[:8], 'little')
    header = json.loads(raw[8:8 + length])
    offset = header['lora_unet_blocks_0_attention_wq.lora_up.weight']['data_offsets'][0]
    raw[8 + length + offset:8 + length + offset + 4] = struct.pack('<f', float('nan'))
    right.write_bytes(raw)
    plan = preflight_merge([left, right], tmp_path / 'new')
    assert plan.component_ready  # Header inspection does not claim finite payload proof.
    assert 'Tensor values' in '; '.join(plan.warnings)
    with pytest.raises(ValueError, match='nonfinite'):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint)
    assert not plan.destination.exists()


def test_disk_capacity_preflight_holds(tmp_path, monkeypatch):
    from collections import namedtuple
    from core import training_merge_files as files
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    usage = namedtuple('usage', 'total used free')
    monkeypatch.setattr(files.shutil, 'disk_usage', lambda _: usage(10, 9, 1))
    plan = preflight_merge([left, right], tmp_path / 'new')
    assert 'Insufficient free disk' in '; '.join(plan.issues)


def test_cancellation_mid_computation_has_consistent_exception_and_no_bundle(tmp_path):
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    plan = preflight_merge([left, right], tmp_path / 'new')
    cancelled = []
    def progress(_done, _total, phase):
        if phase.startswith('Combining adapter'):
            cancelled.append(True)
    with pytest.raises(InterruptedError):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint, progress=progress,
                                should_cancel=lambda: bool(cancelled))
    assert not plan.destination.exists()


def test_complete_receipt_tampering_is_held(tmp_path):
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    plan = preflight_merge([left, right], tmp_path / 'new')
    output = execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint)
    receipt_path = output.parent / 'complete.json'
    receipt = json.loads(receipt_path.read_bytes())
    receipt['inputs'][0]['strength'] = 100
    receipt_path.write_text(json.dumps(receipt), encoding='utf8')
    assert review_component_output(output.parent).startswith('uncertain')


def test_source_change_after_computation_is_held_before_reservation(tmp_path):
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    plan = preflight_merge([left, right], tmp_path / 'new')
    def progress(_done, _total, phase):
        if phase.startswith('Combining adapter'):
            adapter_file(tmp_path, 'right.safetensors', rank=2, up_value=5.)
    with pytest.raises(ValueError, match='changed after review'):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint, progress=progress)
    assert not plan.destination.exists()


def test_output_reservation_race_never_overwrites_foreign_data(tmp_path, monkeypatch):
    from core import training_merge_files as files
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    plan = preflight_merge([left, right], tmp_path / 'new')
    original = files.os.mkdir
    def race(path, *args, **kwargs):
        if path == plan.destination:
            original(path)
            (path / 'foreign.txt').write_bytes(b'owned by someone else')
        return original(path, *args, **kwargs)
    monkeypatch.setattr(files.os, 'mkdir', race)
    with pytest.raises(FileExistsError):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint)
    assert (plan.destination / 'foreign.txt').read_bytes() == b'owned by someone else'
    assert not (plan.destination / 'prepared.json').exists()


def test_half_precision_container_is_inspected_but_execution_explicitly_held(tmp_path):
    left = adapter_file(tmp_path, 'left.safetensors')
    right = adapter_file(tmp_path, 'right.safetensors', rank=2)
    raw = right.read_bytes()
    length = int.from_bytes(raw[:8], 'little')
    header = json.loads(raw[8:8 + length])
    for key, spec in header.items():
        if key != '__metadata__':
            spec['dtype'] = 'F16'
            spec['data_offsets'] = [offset // 2 for offset in spec['data_offsets']]
    payload = raw[8 + length:]
    encoded = json.dumps(header).encode()
    right.write_bytes(len(encoded).to_bytes(8, 'little') + encoded + payload[:len(payload) // 2])
    plan = preflight_merge([left, right], tmp_path / 'new')
    assert 'BF16/FP16' in '; '.join(plan.issues)
    with pytest.raises(ValueError, match='held'):
        execute_component_merge(plan, reviewed_fingerprint=plan.fingerprint)
    assert not plan.destination.exists()


def test_malformed_recovery_record_is_uncertain_not_a_crash(tmp_path):
    folder = tmp_path / 'incomplete'
    folder.mkdir()
    (folder / 'complete.json').write_bytes(b'[]')
    (folder / 'prepared.json').write_bytes(b'{}')
    assert review_component_output(folder).startswith('uncertain')
