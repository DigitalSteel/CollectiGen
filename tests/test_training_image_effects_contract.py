"""Generated input/oracle and strict image-effect receipt boundaries."""
from copy import deepcopy
from io import BytesIO

from PIL import Image
import pytest

from core import training_image_effects_contract as contract
from core.training_preflight import ContainedRuntimeQualificationService
from core.training_process import TrainingProcessError


@pytest.mark.parametrize('alpha', (False, True))
def test_generated_png_preserves_exact_mode_dimensions_and_every_byte(alpha):
    width, height = 17, 13
    rgb = contract.pixels(width, height)
    raw = b''.join(rgb[index:index+3] + bytes((index % 256,)) for index in range(0, len(rgb), 3)) if alpha else rgb
    encoded = contract.png(width, height, raw, alpha=alpha)
    with Image.open(BytesIO(encoded)) as image:
        assert image.mode == ('RGBA' if alpha else 'RGB')
        assert image.size == (width, height)
        assert image.tobytes() == raw
        assert not image.getexif()


def test_pixel_oracle_uses_distinct_axes_and_exact_two_by_two_cells():
    raw = contract.pixels(32, 24)
    def at(x, y): return tuple(raw[(y * 32 + x) * 3:(y * 32 + x + 1) * 3])
    assert at(0, 0) == at(1, 1) == (0, 0, 0)
    assert at(14, 22) == at(15, 23) == (7, 11, 2)
    assert at(14, 0) == (7, 0, 1)
    assert at(0, 22) == (0, 11, 1)


@pytest.mark.parametrize('fault', ('bool', 'count', 'hash', 'encoding', 'selected', 'offline', 'extra', 'alpha'))
def test_image_effects_receipt_rejects_overclaim_and_changed_contract(fault):
    value = deepcopy(contract.expected_report())
    if fault == 'bool': value['execution_ready'] = 0
    if fault == 'count': value['geometry_cases'] += 1
    if fault == 'hash': value['geometry_sha256'] = '0' * 64
    if fault == 'encoding': value['tokenizer_scope'] = 'verified_encoding'
    if fault == 'selected': value['selected_dataset_verified'] = True
    if fault == 'offline': value['offline_execution_verified'] = True
    if fault == 'extra': value['private_path'] = 'generated marker'
    if fault == 'alpha': value['alpha_case'] = 'preserved'
    with pytest.raises(ValueError, match='image_effects_report_changed'):
        contract.validate_report(value)


@pytest.mark.parametrize('other', ('synthetic_tokenizers', 'synthetic_model_layout', 'synthetic_tensor_loading', 'synthetic_model_loading'))
def test_image_experiment_rejects_combined_modes_before_reads(tmp_path, monkeypatch, other):
    service = ContainedRuntimeQualificationService()
    monkeypatch.setattr(service, '_run', lambda *a, **k: pytest.fail('Invalid experiment reached helper'))
    with pytest.raises(TrainingProcessError):
        service.preflight(tmp_path / 'source', tmp_path / 'env', tmp_path / 'control', None,
            prepare=True, python_base=tmp_path / 'base', synthetic_image_effects=True, **{other: True})


@pytest.mark.parametrize('prepare,base,flag', ((False, True, True), (True, False, True), (True, True, 1)))
def test_image_experiment_requires_full_explicit_scope(tmp_path, monkeypatch, prepare, base, flag):
    service = ContainedRuntimeQualificationService()
    monkeypatch.setattr(service, '_run', lambda *a, **k: pytest.fail('Invalid experiment reached helper'))
    with pytest.raises(TrainingProcessError):
        service.preflight(tmp_path / 'source', tmp_path / 'env', tmp_path / 'control', None,
            prepare=prepare, python_base=tmp_path / 'base' if base else None, synthetic_image_effects=flag)
