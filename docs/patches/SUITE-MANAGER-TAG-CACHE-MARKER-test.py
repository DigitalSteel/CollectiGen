import os
from pathlib import Path

import pytest

from core.tag_default_package import prepare_tag_default_package
from tests.test_tag_default_package import acquired_fixture, no_external


def test_tag_cache_marker_growth_at_open_is_refused_before_extraction(tmp_path, monkeypatch):
    acquired, trust, component, _, _ = acquired_fixture(tmp_path)
    cache = acquired.acquired.artifact.parent.parent
    marker = cache / ".component-acquisition-owner.json"
    before = marker.read_bytes()
    addition = b" " * 1024
    original_open = os.open

    def grow_then_open(path, flags, *args, **kwargs):
        if Path(path) == marker:
            with marker.open("ab") as stream:
                stream.write(addition)
        return original_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", grow_then_open)
    destination = tmp_path / "prepared"
    with pytest.raises(ValueError, match="byte limit"):
        prepare_tag_default_package(acquired, destination, trust_bytes=trust,
                                    component=component, acquisition_cache_root=cache)
    assert not destination.exists()
    assert marker.read_bytes() == before + addition
