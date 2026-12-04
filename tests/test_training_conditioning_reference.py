"""Unit coverage for the generated numerical oracle only.

These checks exercise recipe algebra and reject drift in its finite declaration.
They do not load a native encoder and are not evidence of native qualification.
"""
from __future__ import annotations

import hashlib
import json

import pytest

from core import training_conditioning_reference as reference




def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(',', ':')).encode('utf-8')


def test_configs_and_exact_clip_parameter_shapes_are_complete():
    assert reference.configs() == [
        {'role': 1, 'hidden_size': 768, 'layers': 12, 'heads': 12,
         'hidden_act': 'quick_gelu', 'vocab_size': 49408, 'context': 77,
         'intermediate_size': 3072, 'layer_norm_eps': 1e-5, 'projection_dim': 768},
        {'role': 2, 'hidden_size': 1280, 'layers': 32, 'heads': 20,
         'hidden_act': 'gelu', 'vocab_size': 49408, 'context': 77,
         'intermediate_size': 5120, 'layer_norm_eps': 1e-5, 'projection_dim': 1280},
    ]
    first, second = reference.parameter_shapes(1), reference.parameter_shapes(2)
    assert len(first) == 12 * 16 + 4
    assert len(second) == 32 * 16 + 5
    assert first['text_model.embeddings.token_embedding.weight'] == (49408, 768)
    assert second['text_model.embeddings.position_embedding.weight'] == (77, 1280)
    assert first['text_model.encoder.layers.11.mlp.fc1.weight'] == (3072, 768)
    assert second['text_model.encoder.layers.31.self_attn.out_proj.weight'] == (1280, 1280)
    assert 'text_projection.weight' not in first
    assert second['text_projection.weight'] == (1280, 1280)


@pytest.mark.parametrize('chunks', (1, 2, 3))
def test_window_layout_preserves_content_and_one_boundary_token(chunks):
    layout = reference.stitch_positions(chunks)
    assert len(layout) == 75 * chunks + 2
    assert layout[0] == (0, 0) and layout[-1] == (chunks - 1, 76)
    assert len(set(layout)) == len(layout)
    for window in range(chunks):
        assert layout[1 + window * 75] == (window, 1)
        assert layout[75 + window * 75] == (window, 75)
    assert sum(position == 0 for _, position in layout) == 1
    assert sum(position == 76 for _, position in layout) == 1


@pytest.mark.parametrize('chunks', (True, 0, 4, 1.0, '1'))
def test_undeclared_window_counts_are_rejected(chunks):
    with pytest.raises(ValueError, match='chunks_invalid'):
        reference.stitch_positions(chunks)


def test_profile_is_canonical_and_parameter_errors_are_strict():
    value = reference.profile()
    assert value['profile'] == reference.PROFILE
    assert hashlib.sha256(_canonical(value)).hexdigest() == reference.PROFILE_SHA256
    with pytest.raises(ValueError, match='role_invalid'):
        reference.parameter_shapes(3)
    with pytest.raises(ValueError, match='parameter_unknown'):
        reference.parameter(1, 'text_model.private.weight', None)
