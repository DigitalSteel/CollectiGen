"""Synthetic reviewed Swarm metadata import UI; no user Swarm installation."""
from __future__ import annotations

import os
from threading import Event
import time
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager


def wait(app, predicate):
    deadline = time.monotonic() + 10
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents(); assert predicate()


@dataclass(frozen=True)
class Choice:
    subtype: str
    model_name: str
    role_field: str
    selected_path: Path
    inventory_fingerprint: str = "synthetic-folders"


class Registry:
    def __init__(self, path, identity):
        self.path, self.identity, self.calls = path, identity, 0
        self.value = {"resources": {identity: {"user": {"display_name": "Synthetic checkpoint"},
            "locations": [{"path": str(path)}]}}}

    def snapshot(self):
        self.calls += 1
        return self.value, f"synthetic-{self.calls}"


class Service:
    def __init__(self):
        self.candidate_calls = self.preview_calls = self.apply_calls = 0
        self.imported = False

    def candidates(self, resource_id, selected_path, *, expected_registry, should_cancel=None):
        self.candidate_calls += 1
        return (Choice("Stable-Diffusion", "nested/synthetic.safetensors", "sdmodelfolder", Path(selected_path)),)

    def preview(self, resource_id, selected_path, *, subtype, model_name, expected_registry,
                should_cancel=None, progress=None):
        self.preview_calls += 1
        if progress: progress(1, 1, "Synthetic metadata")
        return SimpleNamespace(resource_id=resource_id, selected_path=Path(selected_path), subtype=subtype,
            model_name=model_name, source_binding={"server_id": "synthetic-server", "endpoint": "loopback"},
            source_digest="synthetic-digest", before=({"title": "Earlier claim"},) if self.imported else (),
            proposed={"title": "Synthetic model", "author": "Synthetic author", "trigger_phrase": "synthetic"},
            action="unchanged" if self.imported else "append")

    def apply(self, preview, *, confirmed=False, should_cancel=None, progress=None):
        assert confirmed and preview.action == "append"
        self.apply_calls += 1; self.imported = True
        if progress: progress(1, 1, "Synthetic import")
        return "synthetic-applied"


@pytest.fixture
def ui(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.swarm_model_import_dialog import SwarmModelImportDialog
    app = QApplication.instance() or QApplication([])
    identity = "sha256:" + "a" * 64
    path = tmp_path / "registered" / "synthetic.safetensors"
    registry, service, jobs = Registry(path, identity), Service(), BackgroundJobManager()
    dialogs = []
    def open_dialog(**kwargs):
        dialog = SwarmModelImportDialog(registry, jobs, (identity,), service=kwargs.pop("service", service), **kwargs)
        dialogs.append(dialog); dialog.show(); app.processEvents(); wait(app, lambda: dialog._task is None)
        return dialog
    yield SimpleNamespace(app=app, registry=registry, service=service, jobs=jobs, identity=identity, path=path, open=open_dialog)
    for dialog in dialogs: dialog.reject()
    jobs.shutdown(); app.processEvents()


def choose(ui, dialog):
    dialog.resource.setCurrentIndex(dialog.resource.findData(ui.identity))
    dialog.path.setCurrentIndex(dialog.path.findData(str(ui.path)))
    dialog.find_sources.click(); wait(ui.app, lambda: dialog._task is None)
    dialog.source.setCurrentIndex(1)


def test_opening_only_reads_recorded_choices_and_unsupported_scopes_are_clear(ui):
    dialog = ui.open()
    assert ui.registry.calls == 1 and ui.service.candidate_calls == ui.service.preview_calls == ui.service.apply_calls == 0
    assert dialog.resource.currentData() == ui.identity and dialog.path.currentData() is None
    assert not dialog.read_metadata.isEnabled()
    assert "not supported" in dialog.category.itemText(1).casefold()
    from PySide6.QtCore import Qt
    assert not (dialog.category.model().item(1).flags() & Qt.ItemIsEnabled)
    assert "No Swarm source or model file" in dialog.summary.text()


def test_explicit_choice_review_import_and_reopen_noop(ui):
    dialog = ui.open(); emitted = []; dialog.changed.connect(emitted.append)
    choose(ui, dialog)
    assert ui.service.candidate_calls == 1 and ui.service.preview_calls == 0
    dialog.read_metadata.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._preview.action == "append"
    assert "Before (retained attributed claims)" in dialog.review.toPlainText()
    assert "Proposed attributed metadata" in dialog.review.toPlainText()
    assert "compatibility" not in dialog.review.toPlainText().casefold()
    dialog.apply_import.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.has_changed and emitted == ["synthetic-applied"] and ui.service.apply_calls == 1
    choose(ui, dialog); dialog.read_metadata.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._preview.action == "unchanged" and not dialog.apply_import.isEnabled()
    assert "no import is needed" in dialog.summary.text().casefold()


def test_choices_survive_failed_read(ui, monkeypatch):
    dialog = ui.open(); choose(ui, dialog)
    original = ui.service.preview
    def failed(*args, **kwargs): raise OSError("Synthetic source unavailable")
    monkeypatch.setattr(ui.service, "preview", failed)
    dialog.read_metadata.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.path.currentData() == str(ui.path) and dialog.source.currentData() is not None
    assert "choices are retained" in dialog.summary.text().casefold()
    monkeypatch.setattr(ui.service, "preview", original)
    dialog.read_metadata.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._preview is not None


@pytest.mark.parametrize("message", ["The selected registry record changed; reload before importing.",
                                      "The SwarmUI source changed during metadata read."])
def test_stale_registry_or_source_rejection_retains_explicit_choice(ui, monkeypatch, message):
    dialog = ui.open(); choose(ui, dialog)
    monkeypatch.setattr(ui.service, "preview", lambda *args, **kwargs: (_ for _ in ()).throw(OSError(message)))
    dialog.read_metadata.click(); wait(ui.app, lambda: dialog._task is None)
    assert message in dialog.status.text()
    assert dialog.resource.currentData() == ui.identity and dialog.path.currentData() == str(ui.path)
    assert dialog.source.currentData() is not None and not dialog.apply_import.isEnabled()


def test_refresh_retains_source_choice_for_explicit_recheck(ui):
    dialog = ui.open(); choose(ui, dialog)
    selected = dialog.source.currentData()
    dialog.reload.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.source.currentData() == selected
    assert "recheck required" in dialog.source.currentText().casefold()
    assert dialog.read_metadata.isEnabled()


def test_foreground_worker_disables_actions_and_cancel_keeps_selection(ui, monkeypatch):
    dialog = ui.open(); dialog.resource.setCurrentIndex(dialog.resource.findData(ui.identity))
    dialog.path.setCurrentIndex(dialog.path.findData(str(ui.path)))
    started, release = Event(), Event()
    original = ui.service.candidates
    def blocked(*args, **kwargs):
        started.set(); release.wait(5)
        return original(*args, **kwargs)
    monkeypatch.setattr(ui.service, "candidates", blocked)
    dialog.find_sources.click(); wait(ui.app, started.is_set)
    assert not dialog.find_sources.isEnabled() and not dialog.read_metadata.isEnabled()
    dialog.stop.click(); release.set(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.resource.currentData() == ui.identity and dialog.path.currentData() == str(ui.path)


def test_worker_start_refusal_keeps_retryable_choices(ui, monkeypatch):
    from qt_app.workers import CoordinatedCallTask
    dialog = ui.open(); dialog.resource.setCurrentIndex(dialog.resource.findData(ui.identity))
    dialog.path.setCurrentIndex(dialog.path.findData(str(ui.path)))
    monkeypatch.setattr(CoordinatedCallTask, "start", lambda self: (_ for _ in ()).throw(RuntimeError("Synthetic refusal")))
    dialog.find_sources.click()
    assert dialog._task is None and "Could not start" in dialog.status.text()
    assert dialog.resource.currentData() == ui.identity and dialog.path.currentData() == str(ui.path)


def test_safe_close_waits_for_metadata_worker_and_parent_continuation(ui, monkeypatch):
    dialog = ui.open(); choose(ui, dialog)
    started, release = Event(), Event()
    original = ui.service.preview
    def blocked(*args, **kwargs):
        started.set(); release.wait(5)
        return original(*args, **kwargs)
    monkeypatch.setattr(ui.service, "preview", blocked)
    dialog.read_metadata.click(); wait(ui.app, started.is_set)
    callbacks = []
    assert not dialog.request_parent_close(lambda: callbacks.append(True))
    assert dialog.isVisible() and dialog._task is not None
    release.set(); wait(ui.app, lambda: dialog._task is None)
    assert callbacks == [True] and not dialog.isVisible()


def test_safe_close_waits_for_apply_worker_and_parent_continuation(ui, monkeypatch):
    dialog = ui.open(); choose(ui, dialog); dialog.read_metadata.click(); wait(ui.app, lambda: dialog._task is None)
    started, release = Event(), Event()
    original = ui.service.apply
    def blocked(*args, **kwargs):
        started.set(); release.wait(5)
        return original(*args, **kwargs)
    monkeypatch.setattr(ui.service, "apply", blocked)
    dialog.apply_import.click(); wait(ui.app, started.is_set)
    callbacks = []
    assert not dialog.request_parent_close(lambda: callbacks.append(True))
    assert dialog.isVisible() and dialog._task is not None
    release.set(); wait(ui.app, lambda: dialog._task is None)
    assert callbacks == [True] and not dialog.isVisible()
