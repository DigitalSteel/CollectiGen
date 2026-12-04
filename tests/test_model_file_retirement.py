from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from core.model_file_retirement import pinned_model_retirement
from core.model_resource_registry import ModelResourceError
from core.training_source_io import _identity

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Native Windows retirement qualification")


def test_exact_handle_retirement_excludes_writers_and_renames(tmp_path):
    source = tmp_path / "source.safetensors"
    source.write_bytes(b"synthetic model bytes")
    state = _identity(source.stat())
    with pinned_model_retirement(source, state) as pinned:
        pinned.verify(hashlib.sha256(source_bytes := b"synthetic model bytes").hexdigest(), len(source_bytes))
        with pytest.raises(OSError):
            source.write_bytes(b"foreign")
        with pytest.raises(OSError):
            source.rename(tmp_path / "renamed")
        with pytest.raises(OSError):
            source.unlink()
        pinned.retire()
    assert not source.exists()


def test_pin_without_retirement_keeps_original(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"kept")
    with pinned_model_retirement(source, _identity(source.stat())):
        pass
    assert source.read_bytes() == b"kept"


def test_replaced_same_bytes_is_not_retired(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"kept")
    old = _identity(source.stat())
    source.rename(tmp_path / "original")
    source.write_bytes(b"kept")
    with pytest.raises(ModelResourceError, match="changed"):
        with pinned_model_retirement(source, old):
            pytest.fail("Foreign file must not be admitted")
    assert source.read_bytes() == b"kept"


def test_busy_source_is_held(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"kept")
    with source.open("rb"):
        with pytest.raises(ModelResourceError, match="busy"):
            with pinned_model_retirement(source, _identity(source.stat())):
                pytest.fail("Engine handle must hold relocation")


def test_linked_source_held_but_exact_staging_link_can_retire(tmp_path):
    source, destination = tmp_path / "stage", tmp_path / "destination"
    source.write_bytes(b"kept")
    os.link(source, destination)
    expected = _identity(source.stat())
    with pytest.raises(ModelResourceError, match="linked"):
        with pinned_model_retirement(source, expected):
            pytest.fail("Source aliases must be held")
    with pinned_model_retirement(source, expected, expected_links=2) as pinned:
        assert _identity(destination.stat()) == expected
        pinned.retire()
    assert not source.exists()
    assert destination.read_bytes() == b"kept"
    assert destination.stat().st_nlink == 1


def test_hash_mismatch_and_cancellation_preserve_source(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"kept")
    with pinned_model_retirement(source, _identity(source.stat())) as pinned:
        with pytest.raises(ModelResourceError, match="bytes changed"):
            pinned.verify("0" * 64, 4)
        with pytest.raises(InterruptedError):
            pinned.verify(hashlib.sha256(b"kept").hexdigest(), 4, should_cancel=lambda: True)
    assert source.read_bytes() == b"kept"


def test_protected_source_is_rejected_before_open(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"kept")
    with pytest.raises(ModelResourceError, match="separate"):
        with pinned_model_retirement(source, _identity(source.stat()), protected_roots=(tmp_path,)):
            pytest.fail("Protected roots must not open")
