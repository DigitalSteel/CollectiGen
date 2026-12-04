"""Generated conditioning request/receipt and numerical comparison boundaries.

Standard-library tensor stand-ins check comparator rejection only. The
contained installed run supplies evidence of actual Torch encoder arithmetic.
"""
from copy import deepcopy
from types import SimpleNamespace

import math
import struct
import pytest

from core import training_conditioning_contract as contract
from test_training_model_pairing_contract import _dataset_request


def test_conditioning_receipt_is_atomic_and_retains_all_execution_holds():
    dataset, pairing = _dataset_request(225)
    report = contract.expected_report(dataset, pairing)
    assert contract.validate_report(deepcopy(report), dataset, pairing) == report
    assert report['model_pairing_checks'] == contract.pairing.expected_report(dataset, pairing)
    assert report['sequence_length'] == 227 and report['dataset_exposures'] == 6
    assert report['generated_encoder_conditioning_verified'] is True
    assert all(report[name] is False for name in ('selected_dataset_verified', 'selected_model_weights_loaded',
        'model_compatibility_verified', 'forward_pass_verified', 'unet_forward_verified',
        'offline_execution_verified', 'execution_ready'))


@pytest.mark.parametrize('fault', ('extra', 'tolerance', 'profile', 'model', 'dataset', 'authority', 'count'))
def test_altered_numeric_receipts_and_false_authority_are_rejected(fault):
    dataset, pairing = _dataset_request()
    report = deepcopy(contract.expected_report(dataset, pairing))
    if fault == 'extra': report['unknown'] = True
    if fault == 'tolerance': report['absolute_tolerance'] = 1
    if fault == 'profile': report['reference_profile_sha256'] = 'a' * 64
    if fault == 'model': report['model_pairing_checks']['generated_model']['base_sha256'] = 'a' * 64
    if fault == 'dataset': report['model_pairing_checks']['dataset_binding']['recipe_sha256'] = 'a' * 64
    if fault == 'authority': report['forward_pass_verified'] = True
    if fault == 'count': report['dataset_exposures'] += 1
    with pytest.raises(ValueError, match='conditioning_report_changed'):
        contract.validate_report(report, dataset, pairing)


DTYPE = object()
TORCH = SimpleNamespace(float32=DTYPE)
class Array:
    def __init__(self, values):
        self.values = list(values)
        self.shape = (len(self.values),)

class Tensor:
    def __init__(self, values, *, dtype=DTYPE, device='cpu'):
        self.values = Array(values)
        self.shape = self.values.shape
        self.dtype = dtype
        self.device = SimpleNamespace(type=device)
    def detach(self): return self
    def numpy(self): return self.values

class ArrayComparison:
    # Controller stand-ins exercise comparator flow, not numerical model math.
    @staticmethod
    def isfinite(array):
        return SimpleNamespace(all=lambda: all(math.isfinite(value) for value in array.values))
    @staticmethod
    def allclose(actual, expected, *, atol, rtol):
        return all(abs(a - b) <= atol + rtol * abs(b)
                   for a, b in zip(actual.values, expected.values, strict=True))


@pytest.mark.parametrize('fault', ('value', 'nan', 'inf', 'shape', 'dtype', 'device', 'expected_nan'))
def test_comparison_checks_every_value_finite_layout_and_dtype(fault):
    expected = Array([0] * 50)
    actual = Tensor(expected.values)
    if fault == 'value': actual.values.values[-1] = .01
    if fault == 'nan': actual.values.values[-1] = float('nan')
    if fault == 'inf': actual.values.values[-1] = float('inf')
    if fault == 'shape': actual.shape = (5, 10)
    if fault == 'dtype': actual.dtype = object()
    if fault == 'device': actual.device.type = 'cuda'
    if fault == 'expected_nan': expected.values[0] = float('nan')
    with pytest.raises(ValueError, match='conditioning_output_'):
        contract.compare(actual, expected, TORCH, ArrayComparison)


def test_comparison_accepts_bounded_f32_rounding():
    expected = Array([-.123456789, 2.3456789])
    rounded = [struct.unpack('f', struct.pack('f', value))[0] for value in expected.values]
    contract.compare(Tensor(rounded), expected, TORCH, ArrayComparison)
