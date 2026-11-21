"""Canonical selection logic over memory stubs; no files, models or real stores."""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def memory(monkeypatch):
    import core.model_selection as module
    state = SimpleNamespace(source_current=True, target=Path("synthetic/model"))
    def guard(path, roots):
        if "protected" in Path(path).parts: raise ValueError("synthetic protected boundary")
        return Path(path)
    monkeypatch.setattr(module, "_path", guard)
    class Registry:
        def __init__(self, managed):
            self.identity = ("pack-sha256:" if managed else "sha256:") + "a" * 64
            identity = {"resource_id": self.identity}
            if managed: identity.update(kind="managed_model_pack", model_id="component")
            self.data = {"resources": {self.identity: {"identity": identity,
                "declarations": [{"role": "checkpoint", "family": "SDXL"}],
                "locations": [{"path": str(state.target)}], "user": {"use_count": 4}}}}
            self.revision = "before"
            self.writer_count = self.saves = 0
            self.inside_writer = False
            self.resolve_calls = []
            self.snapshots = []
            self.fail_after_save = False
            def current():
                if not state.source_current: raise ValueError("synthetic source changed")
            self.inspection = SimpleNamespace(path=state.target, check_current=current)
        @contextmanager
        def _writer(self):
            self.writer_count += 1; self.inside_writer = True
            try: yield
            finally: self.inside_writer = False
        def snapshot(self):
            self.snapshots.append((self.revision, self.inside_writer))
            if self.fail_after_save and self.saves: raise ValueError("synthetic saved-revision read unavailable")
            return deepcopy(self.data), self.revision
        def _save(self, value, revision):
            assert self.inside_writer and revision == self.revision
            self.data = deepcopy(value); self.saves += 1; self.revision = "after"
        def resolve(self, identity, **options):
            self.resolve_calls.append((identity, options))
            return SimpleNamespace(status="identity_verified", resource_id=identity, inspection=self.inspection, reason="")
    def make(managed=False):
        registry = Registry(managed)
        source = SimpleNamespace(target=lambda model: state.target) if managed else None
        service = module.ModelSelectionService(registry, protected_roots=(), component_source=source)
        return service, registry
    return SimpleNamespace(make=make, state=state, module=module)


def test_normal_verified_return_carries_existing_inspection_and_post_save_revision(memory):
    service, registry = memory.make()
    result = service.verify_and_record(registry.identity, "checkpoint", "SDXL", expected_registry="before")
    assert len(registry.resolve_calls) == 1 and registry.saves == registry.writer_count == 1
    assert result.verified_inspection is registry.inspection and result.registry_revision == "after"
    assert registry.snapshots[-1] == ("after", True)
    assert registry.data["resources"][registry.identity]["user"]["use_count"] == 5
    assert result == memory.module.VerifiedModelSelection(registry.identity, "checkpoint", "SDXL", str(Path("synthetic/model")))
    assert "check_current" not in repr(result)


@pytest.mark.parametrize("managed", [False, True])
def test_held_retry_rechecks_the_same_path_without_a_writer_or_second_history_record(memory, managed):
    service, registry = memory.make(managed)
    selected = service.verify_and_record(registry.identity, "checkpoint", "SDXL", expected_registry="before")
    result = service.reverify_recorded_selection(selected, expected_registry=selected.registry_revision)
    assert registry.saves == registry.writer_count == 1
    assert registry.data["resources"][registry.identity]["user"]["use_count"] == 5
    assert len(registry.resolve_calls) == 2 and registry.resolve_calls[-1][1]["location_path"] == Path(selected.path)
    assert result.registry_revision == "after" and result.verified_inspection is registry.inspection
    assert result.component_model_id == ("component" if managed else "")


@pytest.mark.parametrize("change", ["revision", "declaration", "path", "source", "protected", "managed_target"])
def test_stale_or_changed_retry_never_opens_a_writer_or_records_more_history(memory, change):
    service, registry = memory.make(change == "managed_target")
    selected = service.verify_and_record(registry.identity, "checkpoint", "SDXL", expected_registry="before")
    record = registry.data["resources"][registry.identity]
    if change == "revision": registry.revision = "changed"
    elif change == "declaration": record["declarations"] = []
    elif change == "path": record["locations"] = [{"path": "synthetic/other"}]
    elif change == "source": memory.state.source_current = False
    elif change == "protected": record["locations"].append({"path": "synthetic/protected/other"})
    else: memory.state.target = Path("synthetic/moved")
    with pytest.raises((ValueError, RuntimeError)):
        service.reverify_recorded_selection(selected, expected_registry=selected.registry_revision)
    assert registry.saves == registry.writer_count == 1
    assert record["user"]["use_count"] == 5


def test_saved_revision_read_failure_does_not_erase_successfully_returned_history_fact(memory):
    service, registry = memory.make(); registry.fail_after_save = True
    result = service.verify_and_record(registry.identity, "checkpoint", "SDXL", expected_registry="before")
    assert result.resource_id == registry.identity and result.verified_inspection is registry.inspection
    assert result.registry_revision == "" and "history was recorded" in result.verification_error
    assert registry.saves == 1 and registry.data["resources"][registry.identity]["user"]["use_count"] == 5


@pytest.mark.parametrize('change',['registry_during_resolve','wrong_returned_path','managed_target_during_resolve'])
def test_retry_rechecks_late_changes_and_never_falls_through_to_another_path(memory,change):
    service,registry=memory.make(change=='managed_target_during_resolve')
    selected=service.verify_and_record(registry.identity,'checkpoint','SDXL',expected_registry='before')
    original=registry.resolve
    def changed(*args,**kwargs):
        resolution=original(*args,**kwargs)
        if change=='registry_during_resolve':registry.revision='late change'
        elif change=='wrong_returned_path':resolution.inspection=SimpleNamespace(path=Path('synthetic/other'),check_current=lambda:None)
        else:memory.state.target=Path('synthetic/moved')
        return resolution
    registry.resolve=changed
    with pytest.raises((ValueError,RuntimeError)):
        service.reverify_recorded_selection(selected,expected_registry=selected.registry_revision)
    assert registry.saves==registry.writer_count==1
