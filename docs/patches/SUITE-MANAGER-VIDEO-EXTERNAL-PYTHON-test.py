import json
import sys
from hashlib import sha256
from types import SimpleNamespace

import pytest

from core import dependencies, video_decoder, video_decoder_worker


def test_frozen_parent_verifies_pins_and_child_still_requires_exact_python(tmp_path, monkeypatch):
    profile_id = "organizer-video-windows"
    profile = {"support": "supported", "packages": [{"name": "av", "version": "18.1.0"}]}
    digest = lambda data: sha256(data).hexdigest()
    profile_pin = dependencies.DependencyService._profile_sha256(profile)
    site = tmp_path / "python"
    site.mkdir()
    python = tmp_path / "python.exe"
    python.write_bytes(b"inert fake interpreter")
    inventory = {
        "schema_version": 2, "storage_layout": "durable-optional-python-v1",
        "python_version": "3.11.9", "profile_ids": [profile_id],
        "profiles": [{"id": profile_id, "sha256": profile_pin}],
    }
    raw = json.dumps(inventory).encode()
    (tmp_path / "installed-components.json").write_bytes(raw)
    binding = dependencies.VideoRuntimeBinding(profile_id, profile_pin, site, tmp_path,
        digest(raw), python, digest(python.read_bytes()), "3.11.9", "18.1.0")
    calls = []
    service = dependencies.DependencyService
    monkeypatch.setattr(service, "_optional_profile_contract",
                        lambda **kwargs: {"profiles": {profile_id: profile}})
    monkeypatch.setattr(service, "_distribution_map", lambda root: {"av": [SimpleNamespace(version="18.1.0")]})
    def checked(root, *, check_interrupt, python_version):
        calls.append((root, python_version))
        return ()
    monkeypatch.setattr(service, "_optional_environment_issues", checked)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    argv = []
    monkeypatch.setattr(video_decoder.subprocess, "Popen", lambda args, **kwargs: argv.extend(args))
    video_decoder._launch_worker(binding)
    assert argv[0] == str(python)
    assert calls == [(tmp_path, "3.11.9")]
    payload = json.loads(argv[-1])
    with pytest.raises(ValueError, match="interpreter changed"):
        video_decoder_worker.validate_runtime_payload(payload)
    python.write_bytes(b"changed interpreter")
    with pytest.raises(ValueError, match="interpreter changed"):
        video_decoder._launch_worker(binding)
    assert len(calls) == 1


def test_store_recheck_uses_reviewed_worker_version(tmp_path, monkeypatch):
    (tmp_path / "python").mkdir()
    (tmp_path / "installed-components.json").write_text(
        json.dumps({"schema_version": 2, "python_version": "3.11.9", "profile_ids": []}))
    service = dependencies.DependencyService
    monkeypatch.setattr(service, "_optional_profile_contract", lambda **kwargs: {"profiles": {}})
    monkeypatch.setattr(service, "_retained_install_issues", lambda *args, **kwargs: ())
    monkeypatch.setattr(service, "_distribution_map", lambda root: {})
    assert service._optional_environment_issues(tmp_path, python_version="3.11.9") == ()
    assert any("reviewed runtime" in issue for issue in
               service._optional_environment_issues(tmp_path, python_version="3.13.15"))
