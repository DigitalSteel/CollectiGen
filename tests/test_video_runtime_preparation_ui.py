"""Synthetic runtime preparation/recovery UI; no models, runtime or network."""
from dataclasses import replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import time

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication, QDialog

from core.background_jobs import BackgroundJobManager
from core.comfy_video_lifecycle import INTENT_NAME, LifecycleStatus
from core.comfy_video_runtime import RuntimeConfig, RuntimeModel
from qt_app import video_runtime_preparation_dialog as module
from qt_app.model_capacity_review import capacity_review_text


class Signals(QObject):
    complete = Signal(object)
    failed = Signal(str)
    cancelled = Signal()
    progress = Signal(int, int, str)


class ImmediateTask:
    def __init__(self, manager, name, work, **kwargs):
        self.manager, self.name, self.work = manager, name, work
        self.signals = Signals(); self.job_id = ""

    def start(self):
        try: value = self.work(SimpleNamespace(update=lambda *args: None))
        except Exception as exc: self.signals.failed.emit(str(exc))
        else: self.signals.complete.emit(value)

    def cancel(self): raise AssertionError("Never detach a mutating worker")


class Registry:
    def __init__(self): self.reads = 0; self.token = "registry-1"
    def snapshot(self):
        self.reads += 1
        return {"resources": {}}, self.token


def config(root):
    models = [RuntimeModel(role, root / (role + ".safetensors"), character * 64)
              for role, character in (("transformer", "a"), ("text_encoder", "b"), ("vae", "c"))]
    return RuntimeConfig(root / "source", root / "python.exe", root / "python", *models,
                         root / "future-runtime", 8199, 1024**3)


def rig(tmp_path, monkeypatch, *, immediate=True, capacity=None, ready=True):
    if immediate: monkeypatch.setattr(module, "CoordinatedCallTask", ImmediateTask)
    configuration = config(tmp_path)
    resources = tuple(SimpleNamespace(resource_id="sha256:" + getattr(configuration, slot).sha256,
        archive_path=Path(getattr(configuration, slot).path), role=slot)
        for slot in ("transformer", "text_encoder", "vae"))
    requirements = SimpleNamespace(resources=resources)
    cache = None if capacity is None else SimpleNamespace(capacity=capacity, message="Exact synthetic storage plan",
        new_bytes=100, rows=tuple(SimpleNamespace(resource=item, destination=tmp_path / "fast" / item.archive_path.name,
            status="copy", reason="Verified Archive original") for item in resources))
    source = SimpleNamespace(config=configuration)
    review = SimpleNamespace(source_preview=source, requirements=requirements, cache_preview=cache,
        can_prepare=ready, message="Prepare the whole synthetic set" if ready else "Insufficient Fast capacity")
    issued = SimpleNamespace(source_preview=source, requirements=requirements, registry_token="registry-1")
    calls = []
    class Issuer:
        def issue(self, received, **kwargs):
            calls.append(("issue", received, kwargs))
            assert kwargs["expected_registry"] == registry.token
            return issued
    class Lifecycle:
        protected_roots = managed_roots = ()
        def __init__(self):
            self.value = None; self.entered = self.release = None; self.fail_prepare = False
            self.cache = SimpleNamespace(status=lambda path: SimpleNamespace(operation_id="synthetic-copy"))
        def preview(self, received, required, **kwargs):
            calls.append(("preview", received, required)); assert required is requirements
            return review
        def prepare(self, exact, owner, **kwargs):
            calls.append(("prepare", exact, owner, kwargs)); assert exact is review and kwargs["confirmed"] is True
            if self.entered is not None:
                self.entered.set(); self.release.wait(5)
                if kwargs["should_cancel"](): raise InterruptedError("Synthetic copy cancelled; recovery retained")
            if self.fail_prepare: raise OSError("Synthetic prepare failure")
            self.value = LifecycleStatus(owner / INTENT_NAME, "bound", "synthetic-execution",
                tuple((row.resource_id, str(row.archive_path)) for row in resources), "Protected inputs", "runtime-fingerprint")
            return self.value
        def status(self, locator):
            calls.append(("status", locator))
            if isinstance(self.value, Exception): raise self.value
            assert self.value.locator == locator
            return self.value
        def bound_config(self, locator):
            assert self.value.locator == locator and self.value.state == "bound"
            return replace(configuration, protected_loader=True)
        def recover(self, locator, **kwargs):
            calls.append(("recover", locator, kwargs)); assert kwargs["confirmed"] is True
            self.value = replace(self.value, state="bound", runtime_fingerprint="recovered-fingerprint")
            return self.value
        def discard_unstarted(self, locator, **kwargs):
            calls.append(("discard", locator, kwargs)); assert kwargs["confirmed"] is True
            self.value = replace(self.value, state="discarded")
            return self.value
        def stop(self, locator, **kwargs):
            calls.append(("stop", locator, kwargs)); assert kwargs["confirmed"] is True
            self.value = replace(self.value, state="stopped")
            return self.value
        def start(self, *args, **kwargs): raise AssertionError("This child never starts a runtime")
    registry = Registry(); issuer = Issuer(); lifecycle = Lifecycle()
    jobs = SimpleNamespace(get=lambda _job: None)
    storage = tmp_path / "owners"; storage.mkdir()
    settings = SimpleNamespace()
    def factory(snapshot, protected, managed):
        calls.append(("factory", protected, managed))
        lifecycle.protected_roots, lifecycle.managed_roots = protected, managed
        return issuer, lifecycle
    return SimpleNamespace(config=configuration, registry=registry, issuer=issuer, lifecycle=lifecycle,
        review=review, issued=issued, requirements=requirements, calls=calls, storage=storage,
        settings=settings, jobs=jobs, factory=factory, resources=resources)


def dialog_for(rig, *, locator=None, jobs=None):
    kwargs = {"config": rig.config, "storage_root": rig.storage} if locator is None else {"locator": locator}
    return module.VideoRuntimePreparationDialog(jobs or rig.jobs, rig.registry, rig.settings,
        service_factory=rig.factory, **kwargs)


def capacity(tmp_path):
    victim = SimpleNamespace(path=tmp_path / "fast" / "old.safetensors", bytes=30,
                             successful_use_count=2, last_success_at="2026-09-01")
    return SimpleNamespace(ready=True, victims=(victim,), required_bytes=30, reclaimable_bytes=30,
        new_bytes=100, cache_limit_bytes=200, free_bytes=300, minimum_free_bytes=10, message="Least-used synthetic review")


def test_constructor_is_read_free_and_preview_preserves_frozen_exact_config(qt_test_scope, tmp_path, monkeypatch):
    fixture = rig(tmp_path, monkeypatch)
    fixture.settings.library_registry = lambda: (_ for _ in ()).throw(AssertionError("No settings-profile read on construction"))
    dialog = dialog_for(fixture)
    assert fixture.registry.reads == 0 and fixture.calls == []
    assert dialog.config == fixture.config and dialog.config is not fixture.config
    assert not dialog.prepare_button.isEnabled() and dialog.retained_locator is None
    del fixture.settings.library_registry
    dialog.preview_button.click()
    assert dialog.prepare_button.isEnabled() and dialog.selected_status is None
    assert [call[0] for call in fixture.calls] == ["factory", "issue", "preview"]
    assert not list(fixture.storage.iterdir()) and not Path(fixture.config.workspace_root).exists()


def test_canonical_capacity_review_confirmation_and_exact_bound_handoff(qt_test_scope, tmp_path, monkeypatch):
    plan = capacity(tmp_path); fixture = rig(tmp_path, monkeypatch, capacity=plan)
    dialog = dialog_for(fixture); dialog.preview()
    assert capacity_review_text(plan) in dialog.review_text.toPlainText()
    assert "Fast copies to remove: 1" in dialog.cleanup_summary.text()
    confirmed = []; locators = []; states = []
    dialog.locator_changed.connect(locators.append); dialog.state_changed.connect(states.append)
    monkeypatch.setattr(dialog, "_confirm", lambda *args: confirmed.append(args) or False)
    dialog.prepare_button.click()
    assert not list(fixture.storage.iterdir()) and not locators
    monkeypatch.setattr(dialog, "_confirm", lambda *args: confirmed.append(args) or True)
    dialog.prepare_button.click()
    assert "Fast copies to remove: 1" in confirmed[-1][1]
    assert "not automatically restored" in confirmed[-1][1]
    assert len(locators) == 1 and Path(locators[0]) == dialog.retained_locator
    assert dialog.retained_locator.parent.parent == fixture.storage
    assert not Path(fixture.config.workspace_root).exists()
    assert dialog.current_status is states[-1] and dialog.selected_status is None
    assert dialog.use_button.isEnabled() and not dialog.prepare_button.isEnabled()
    dialog.use_button.click()
    assert dialog.result() == QDialog.Accepted and dialog.selected_lifecycle is fixture.lifecycle
    assert dialog.selected_status.state == "bound" and fixture.calls[-1][0] == "status"


def test_prepare_failure_retains_locator_without_claiming_success(qt_test_scope, tmp_path, monkeypatch):
    fixture = rig(tmp_path, monkeypatch); fixture.lifecycle.fail_prepare = True
    dialog = dialog_for(fixture); dialog.preview()
    monkeypatch.setattr(dialog, "_confirm", lambda *args: True)
    observed = []; dialog.locator_changed.connect(lambda value: observed.append((value, list(fixture.calls))))
    dialog.prepare()
    assert len(observed) == 1 and all(call[0] != "prepare" for call in observed[0][1])
    assert dialog.retained_locator is not None and dialog.read_status_button.isEnabled()
    assert dialog.selected_status is None and not dialog.use_button.isEnabled()
    assert "Synthetic prepare failure" in dialog.status_label.text()


def test_boundary_change_after_preview_holds_before_owner_creation(qt_test_scope, tmp_path, monkeypatch):
    fixture = rig(tmp_path, monkeypatch); dialog = dialog_for(fixture); dialog.preview()
    fixture.settings.ingest_directory = str(tmp_path / "protected-images")
    monkeypatch.setattr(dialog, "_confirm", lambda *args: True)
    dialog.prepare()
    assert not list(fixture.storage.iterdir()) and "boundaries changed" in dialog.status_label.text()
    assert all(call[0] != "prepare" for call in fixture.calls)


def test_held_preview_cannot_prepare_or_create_owner(qt_test_scope, tmp_path, monkeypatch):
    fixture = rig(tmp_path, monkeypatch, ready=False); dialog = dialog_for(fixture)
    dialog.preview(); dialog.prepare()
    assert not dialog.prepare_button.isEnabled() and not list(fixture.storage.iterdir())
    assert "Insufficient" in dialog.status_label.text()


def retained(rig, state="submitted"):
    locator = rig.storage / "retained" / INTENT_NAME
    rig.lifecycle.value = LifecycleStatus(locator, state, "retained-execution",
        tuple((row.resource_id, str(row.archive_path)) for row in rig.resources), "Exact retained state", "fingerprint")
    return locator


def test_reopened_runtime_never_adopts_and_requires_exact_stop_confirmation(qt_test_scope, tmp_path, monkeypatch):
    fixture = rig(tmp_path, monkeypatch); locator = retained(fixture)
    dialog = dialog_for(fixture, locator=locator)
    assert fixture.calls == [] and fixture.registry.reads == 0
    observed = []; dialog.state_changed.connect(observed.append)
    dialog.read_status()
    assert dialog.stop_button.isEnabled() and not dialog.discard_button.isEnabled() and not dialog.use_button.isEnabled()
    assert not any(call[0] in {"issue", "preview"} for call in fixture.calls)
    monkeypatch.setattr(dialog, "_confirm", lambda *args: False)
    dialog.stop_owned_runtime(); assert all(call[0] != "stop" for call in fixture.calls)
    monkeypatch.setattr(dialog, "_confirm", lambda *args: True)
    dialog.stop_owned_runtime()
    assert observed[-1].state == "stopped" and dialog.current_status.state == "stopped"
    assert dialog.retained_locator == locator and dialog.selected_status is None
    assert not dialog.use_button.isEnabled() and not dialog.stop_button.isEnabled()


def test_recovery_uses_canonical_retained_capacity_and_no_new_issuance(qt_test_scope, tmp_path, monkeypatch):
    fixture = rig(tmp_path, monkeypatch); locator = retained(fixture, "recovery_required")
    plan = capacity(tmp_path)
    recovery = SimpleNamespace(capacity=plan, paths=(("original", "fast", "copying"),), message="Recorded recovery")
    calls = []
    monkeypatch.setattr(module, "ModelCacheService", lambda *args, **kwargs: SimpleNamespace(
        preview_recovery=lambda operation, **kwargs: calls.append(operation) or recovery))
    dialog = dialog_for(fixture, locator=locator); dialog.read_status()
    assert calls == ["synthetic-copy"] and capacity_review_text(plan, retained=True) in dialog.review_text.toPlainText()
    confirmation = []
    monkeypatch.setattr(dialog, "_confirm", lambda *args: confirmation.append(args) or True)
    dialog.recover()
    assert "Recorded Fast copies to remove: 1" in confirmation[0][1]
    assert dialog.current_status.state == "bound" and dialog.use_button.isEnabled()
    assert not any(call[0] in {"issue", "preview", "prepare"} for call in fixture.calls)


def test_unstarted_discard_and_missing_status_do_not_invent_release(qt_test_scope, tmp_path, monkeypatch):
    fixture = rig(tmp_path, monkeypatch); locator = retained(fixture, "bound")
    dialog = dialog_for(fixture, locator=locator); dialog.read_status()
    monkeypatch.setattr(dialog, "_confirm", lambda *args: True)
    observed = []; dialog.state_changed.connect(observed.append)
    fixture.lifecycle.value = ValueError("Exact witness missing; protection retained")
    dialog.read_status()
    assert observed == [] and dialog.current_status is None and not dialog.use_button.isEnabled()
    retained(fixture, "bound"); dialog.read_status(); dialog.discard_unstarted()
    assert observed[-1].state == "discarded" and dialog.retained_locator == locator


def test_accept_rechecks_fresh_complete_bindings(qt_test_scope, tmp_path, monkeypatch):
    fixture = rig(tmp_path, monkeypatch); locator = retained(fixture, "bound")
    dialog = dialog_for(fixture, locator=locator); dialog.read_status()
    fixture.lifecycle.value = replace(fixture.lifecycle.value, bindings=fixture.lifecycle.value.bindings[:2])
    dialog.use_prepared()
    assert dialog.result() != QDialog.Accepted and dialog.selected_status is None
    assert "preparation changed" in dialog.status_label.text()


def test_uncertain_stop_failure_retains_owner_and_emits_no_release(qt_test_scope, tmp_path, monkeypatch):
    fixture = rig(tmp_path, monkeypatch); locator = retained(fixture, "uncertain")
    dialog = dialog_for(fixture, locator=locator); dialog.read_status()
    monkeypatch.setattr(dialog, "_confirm", lambda *args: True)
    def held(*args, **kwargs): raise ValueError("Exact stop not proven; models remain protected")
    monkeypatch.setattr(fixture.lifecycle, "stop", held)
    observed = []; dialog.state_changed.connect(observed.append)
    dialog.stop_owned_runtime()
    assert not observed and dialog.retained_locator == locator and dialog.current_status is None
    assert dialog.read_status_button.isEnabled() and not dialog.use_button.isEnabled()
    assert "not proven" in dialog.status_label.text()


def test_protected_owner_storage_is_rejected_before_directory_creation(qt_test_scope, tmp_path, monkeypatch):
    fixture = rig(tmp_path, monkeypatch)
    fixture.settings.ingest_directory = str(fixture.storage)
    dialog = dialog_for(fixture); dialog.preview()
    monkeypatch.setattr(dialog, "_confirm", lambda *args: True)
    dialog.prepare()
    assert not list(fixture.storage.iterdir()) and all(call[0] != "prepare" for call in fixture.calls)
    assert "separate from image libraries" in dialog.status_label.text()


def wait_until(predicate):
    deadline = time.monotonic() + 6
    while not predicate() and time.monotonic() < deadline:
        QApplication.instance().processEvents(); time.sleep(.005)
    QApplication.instance().processEvents()
    assert predicate()


def test_close_during_copy_retains_completion_owner_and_exact_locator(qt_test_scope, tmp_path, monkeypatch):
    fixture = rig(tmp_path, monkeypatch, immediate=False)
    fixture.lifecycle.entered = Event(); fixture.lifecycle.release = Event()
    jobs = BackgroundJobManager(); dialog = dialog_for(fixture, jobs=jobs)
    qt_test_scope.show(dialog)
    monkeypatch.setattr(dialog, "_confirm", lambda *args: True)
    ended = []; dialog.background_work_finished.connect(lambda: ended.append(True))
    try:
        dialog.preview(); wait_until(lambda: not dialog.has_active_background_work())
        dialog.prepare(); wait_until(fixture.lifecycle.entered.is_set)
        task = dialog._task
        monkeypatch.setattr(task, "cancel", lambda: pytest.fail("Detached worker"))
        assert dialog.request_background_shutdown()
        dialog.reject()
        assert dialog.has_active_background_work() and dialog.isVisible() and not ended
        assert dialog.retained_locator is not None and dialog.selected_status is None
        fixture.lifecycle.release.set()
        wait_until(lambda: not dialog.has_active_background_work())
        assert ended == [True] and not dialog.isVisible() and dialog.retained_locator is not None
        assert dialog.selected_status is None
    finally:
        fixture.lifecycle.release.set(); jobs.shutdown()

def test_reopened_bound_config_is_reviewed_and_rechecked_before_use(qt_test_scope, tmp_path, monkeypatch):
    fixture = rig(tmp_path, monkeypatch); locator = retained(fixture, 'bound')
    dialog = dialog_for(fixture, locator=locator)
    dialog.read_status()
    assert str(fixture.config.source_root) in dialog.review_text.toPlainText()
    assert str(fixture.config.workspace_root) in dialog.review_text.toPlainText()
    assert dialog.use_button.isEnabled()
    monkeypatch.setattr(fixture.lifecycle, 'bound_config',
        lambda path: replace(fixture.config, protected_loader=True, port=8188))
    dialog.use_prepared()
    assert dialog.selected_config is None and not dialog.use_button.isEnabled()
    assert 'displayed runtime configuration changed' in dialog.status_label.text()
    dialog.read_status(); dialog.use_prepared()
    assert dialog.selected_config.port == 8188 and dialog.selected_status.locator == locator
