import sys

import pytest

from core import dependencies


def test_frozen_video_refuses_before_optional_profile_or_process_access(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Unbound frozen Video route touched optional storage or process")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    service = object.__new__(dependencies.DependencyService)
    monkeypatch.setattr(service, "optional_profile_id", forbidden)
    monkeypatch.setattr(service, "optional_profile", forbidden)
    monkeypatch.setattr(dependencies.subprocess, "run", forbidden)
    with pytest.raises(RuntimeError, match="explicitly admitted Python interpreter"):
        service.preview_video_install()
    with pytest.raises(RuntimeError, match="explicitly admitted Python interpreter"):
        service.admit_video_runtime(check_interrupt=lambda: None)


def test_source_video_keeps_stock_profile_resolution(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    service = object.__new__(dependencies.DependencyService)
    calls = []
    def profile(capability):
        calls.append(capability)
        raise ValueError("synthetic profile hold")
    monkeypatch.setattr(service, "optional_profile", profile)
    with pytest.raises(RuntimeError, match="synthetic profile hold"):
        service.admit_video_runtime()
    assert calls == ["video"]
