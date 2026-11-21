import json
from hashlib import sha256

import pytest

from core import dependencies


def test_manager_video_store_uses_only_scoped_root_and_refuses_changes(tmp_path, monkeypatch):
    service = dependencies.DependencyService
    manager = tmp_path / "Manager"
    store = manager / "optional-components"
    (store / "python").mkdir(parents=True)
    inventory = store / "installed-components.json"
    payload = {"storage_layout": "durable-optional-python-v1",
               "profile_ids": [service.VIDEO_PROFILE_ID]}
    original = json.dumps(payload).encode()
    inventory.write_bytes(original)
    monkeypatch.setattr(dependencies, "OPTIONAL_COMPONENT_ROOT", tmp_path / "wrong")
    calls = []
    def verify(root, *, python_version, check_interrupt):
        calls.append((root, python_version))
        return ()
    monkeypatch.setattr(service, "_optional_environment_issues", verify)
    assert service.review_manager_video_store(manager, python_version="3.11.9") == (
        store, sha256(original).hexdigest())
    assert calls == [(store, "3.11.9")]
    payload["profile_ids"].append("wd-cpu")
    inventory.write_text(json.dumps(payload))
    with pytest.raises(RuntimeError, match="exactly the reviewed Video profile"):
        service.review_manager_video_store(manager, python_version="3.11.9")
    inventory.write_bytes(original)
    def change(*args, **kwargs):
        inventory.write_bytes(original + b" ")
        return ()
    monkeypatch.setattr(service, "_optional_environment_issues", change)
    with pytest.raises(RuntimeError, match="changed during review"):
        service.review_manager_video_store(manager, python_version="3.11.9")
    with pytest.raises(ValueError, match="absolute Manager"):
        service.review_manager_video_store("relative", python_version="3.11.9")
    with pytest.raises(RuntimeError, match="no verified inventory"):
        service.review_manager_video_store(tmp_path / "new", python_version="3.11.9")
    assert not (tmp_path / "new").exists()
    assert not (tmp_path / "wrong").exists()
