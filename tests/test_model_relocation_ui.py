"""Native synthetic move UI journeys; no host models, engines or libraries."""
from __future__ import annotations

import os
from pathlib import Path
from threading import Event
import time
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core.model_relocation import ModelRelocationService
from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
from core.model_workspace import ModelWorkspace
from tests.test_model_relocation import model_bytes, interrupt_at

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Qualified Windows model move boundary")


def wait(app, predicate):
    deadline = time.monotonic() + 10
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents()
    assert predicate()


@pytest.fixture
def ui(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.model_relocation_dialog import ModelRelocationDialog
    app = QApplication.instance() or QApplication([])
    jobs = BackgroundJobManager()
    registry = ModelResourceRegistry(tmp_path / "profile" / "models.json")
    source = tmp_path / "source" / "synthetic.safetensors"
    source.parent.mkdir(); source.write_bytes(model_bytes())
    identity = registry.register(inspect_model_resource(source), role="lora", family="SDXL",
        expected_registry=registry.snapshot()[1])
    destination = tmp_path / "organized"
    ModelWorkspace(registry).save_destinations(str(destination), {}, expected_registry=registry.snapshot()[1])
    service = ModelRelocationService(registry)
    dialogs = []
    def open_dialog(**kwargs):
        dialog = ModelRelocationDialog(registry, jobs, kwargs.pop("resource_ids", (identity,)), service=kwargs.pop("service", service), **kwargs)
        dialogs.append(dialog); dialog.show()
        wait(app, lambda: dialog._task is None and dialog._token is not None)
        return dialog
    fixture = SimpleNamespace(app=app, jobs=jobs, registry=registry, service=service, source=source,
        identity=identity, destination=destination / source.name, open=open_dialog)
    yield fixture
    for dialog in dialogs:
        dialog.reject()
    jobs.shutdown()
    app.processEvents()


def choose(ui, dialog, *, source=None, media="Images"):
    from PySide6.QtCore import Qt
    item, location, declaration, media_choice = dialog._sources[ui.identity]
    item.setCheckState(0, Qt.Checked)
    location.setCurrentIndex(location.findData(str(source or ui.source)))
    declaration.setCurrentIndex(1)
    media_choice.setCurrentIndex(media_choice.findData(media))


def preview(ui, dialog):
    dialog.preview_button.click()
    wait(ui.app, lambda: dialog._task is None)
    assert dialog._preview is not None, dialog.status.text()


def move(ui, dialog):
    dialog.check_ready.click(); dialog.apply_button.click()
    wait(ui.app, lambda: dialog._task is None)


def test_open_requires_exact_source_declaration_and_media_before_preview(ui):
    from PySide6.QtCore import Qt
    dialog = ui.open()
    item, location, declaration, media = dialog._sources[ui.identity]
    assert item.checkState(0) == Qt.Unchecked
    assert all(widget.currentData() is None for widget in (location, declaration, media))
    dialog.check_files.click(); dialog.preview_button.click()
    assert dialog._task is None and dialog._preview is None
    assert "Images or Video" in dialog.status.text()
    assert ui.source.exists() and not ui.destination.exists()


def test_review_explicit_apply_moves_exact_copy_and_leaves_sidecars_and_other_copies(ui, tmp_path):
    second = tmp_path / "another-copy.safetensors"; second.write_bytes(ui.source.read_bytes())
    ui.registry.register(inspect_model_resource(second), role="lora", family="SDXL", expected_registry=ui.registry.snapshot()[1])
    sidecar = ui.source.with_suffix(".json"); sidecar.write_text('{"keep":true}', encoding="utf-8")
    dialog = ui.open(); choose(ui, dialog)
    before = ui.registry.snapshot()
    assert not dialog.apply_button.isVisible() and not dialog.check_ready.isVisible()
    preview(ui, dialog)
    assert dialog.apply_button.isVisible() and dialog.check_ready.isVisible()
    assert ui.registry.snapshot() == before
    assert not dialog.apply_button.isEnabled()
    assert "sidecars stay in place" in dialog.details.toPlainText()
    assert "Engine settings" in dialog.details.toPlainText()
    assert str(ui.source) in dialog.details.toPlainText() and str(ui.destination) in dialog.details.toPlainText()
    move(ui, dialog)
    assert dialog.outcomes[0].status == "complete"
    assert ui.destination.read_bytes() == model_bytes() and not ui.source.exists()
    assert second.exists() and sidecar.exists()
    assert "All 1 selected model file moved" in dialog.review_summary.text()
    assert dialog._preview is None and not dialog.apply_button.isVisible()
    assert dialog.close_button.text() == "Done — Back to Models"
    copies = {Path(row["path"]) for row in ui.registry.snapshot()[0]["resources"][ui.identity]["locations"]}
    assert copies == {second, ui.destination}


def test_collision_is_held_and_cannot_be_checked_or_applied(ui):
    ui.destination.parent.mkdir(); ui.destination.write_bytes(b"An unrelated destination")
    dialog = ui.open(); choose(ui, dialog); preview(ui, dialog)
    assert dialog._preview.rows[0].status == "held"
    dialog.check_ready.click()
    assert not dialog.apply_button.isEnabled() and not dialog._checked_rows()
    assert ui.source.exists() and ui.destination.read_bytes() == b"An unrelated destination"


def test_mixed_batch_checks_only_ready_files_and_preserves_held_source(ui, tmp_path):
    from PySide6.QtCore import Qt
    held_source = tmp_path / "source" / "held.safetensors"
    held_source.write_bytes(model_bytes(b"5678"))
    held_id = ui.registry.register(inspect_model_resource(held_source), role="vae", family="SDXL",
        expected_registry=ui.registry.snapshot()[1])
    held_destination = ui.destination.parent / held_source.name
    held_destination.parent.mkdir(); held_destination.write_bytes(b"Unowned destination")
    dialog = ui.open(resource_ids=(ui.identity, held_id)); choose(ui, dialog)
    item, source, declaration, media = dialog._sources[held_id]
    item.setCheckState(0, Qt.Checked); source.setCurrentIndex(1)
    declaration.setCurrentIndex(1); media.setCurrentIndex(1)
    preview(ui, dialog)
    assert [row.status for row in dialog._preview.rows] == ["ready", "held"]
    dialog.check_ready.click(); assert len(dialog._checked_rows()) == 1
    dialog.apply_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert len(dialog.outcomes) == 1 and dialog.outcomes[0].status == "complete"
    assert ui.destination.exists() and held_source.exists()
    assert held_destination.read_bytes() == b"Unowned destination"


def test_changing_choice_invalidates_move_preview(ui):
    dialog = ui.open(); choose(ui, dialog); preview(ui, dialog)
    dialog.check_ready.click(); assert dialog.apply_button.isEnabled()
    dialog._sources[ui.identity][3].setCurrentIndex(2)
    assert dialog._preview is None and not dialog.apply_button.isEnabled()
    assert "choices changed" in dialog.review_summary.text()


def test_external_layout_change_blocks_apply_and_reload_keeps_explicit_choices(ui, tmp_path):
    dialog = ui.open(); choose(ui, dialog); preview(ui, dialog)
    ModelWorkspace(ui.registry).save_destinations(str(tmp_path / "changed"), {}, expected_registry=ui.registry.snapshot()[1])
    move(ui, dialog)
    assert "changed" in dialog.status.text() and dialog._preview is None
    assert ui.source.exists() and not ui.destination.exists()
    dialog.reload.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._sources[ui.identity][1].currentData() == str(ui.source)
    preview(ui, dialog)
    assert dialog._preview.rows[0].destination == tmp_path / "changed" / ui.source.name


@pytest.mark.parametrize("close", [False, True])
def test_busy_preview_cancels_safely_and_delays_close(ui, monkeypatch, close):
    entered, release = Event(), Event()
    def blocked(*_args, should_cancel, **_kwargs):
        entered.set()
        while not release.wait(.01):
            if should_cancel(): raise InterruptedError()
        raise InterruptedError()
    monkeypatch.setattr(ui.service, "preview", blocked)
    dialog = ui.open(); choose(ui, dialog); dialog.preview_button.click()
    wait(ui.app, entered.is_set)
    assert not dialog.reload.isEnabled() and not dialog.files.isEnabled()
    assert dialog._window_job_progress.task is dialog._task
    if close:
        dialog.reject(); assert dialog.isVisible()
    else: dialog.stop.click()
    release.set(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.isVisible() != close
    if not close:
        assert dialog.reload.isEnabled() and "Stopped" in dialog.status.text()
    assert ui.source.exists() and not ui.destination.exists()


def test_worker_start_refusal_restores_retry_without_mutation(ui, monkeypatch):
    from qt_app.workers import CoordinatedCallTask
    dialog = ui.open(); choose(ui, dialog)
    def refuse(_): raise RuntimeError("synthetic capacity refusal")
    monkeypatch.setattr(CoordinatedCallTask, "start", refuse)
    dialog.preview_button.click()
    assert dialog._task is None and dialog.preview_button.isEnabled()
    assert dialog._window_job_progress.task is None
    assert "Retry" in dialog.status.text() and ui.source.exists()


def test_interrupted_move_reopens_with_original_destination_after_layout_change(ui, monkeypatch, tmp_path):
    original = interrupt_at(ui.service, monkeypatch, "verified_staged")
    dialog = ui.open(); choose(ui, dialog); preview(ui, dialog); move(ui, dialog)
    operation = dialog.outcomes[0].operation_id
    assert dialog.outcomes[0].status == "recovery_required" and operation
    assert dialog.result_recovery.isVisible()
    dialog.result_recovery.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._recovery.operation_id == operation and dialog.tabs.currentIndex() == 2
    dialog.reject(); monkeypatch.setattr(ui.service, "_save_phase", original)
    ModelWorkspace(ui.registry).save_destinations(str(tmp_path / "new-layout"), {}, expected_registry=ui.registry.snapshot()[1])
    reopened = ui.open(service=ModelRelocationService(ui.registry))
    reopened.tabs.setCurrentIndex(2)
    reopened.operations.setCurrentIndex(reopened.operations.findData(operation))
    assert not reopened.recover_button.isEnabled()
    reopened.inspect_recovery.click(); wait(ui.app, lambda: reopened._task is None)
    assert reopened._recovery.layout_changed
    assert reopened._recovery.destination == ui.destination
    assert "original destination" in reopened.recovery_details.toPlainText()
    assert reopened.recover_button.isEnabled()
    reopened.recover_button.click(); wait(ui.app, lambda: reopened._task is None)
    assert reopened.outcomes[0].status == "complete"
    assert ui.destination.exists() and not ui.source.exists()
    assert not (tmp_path / "new-layout").exists()


def test_recovery_stales_after_review_and_does_not_write_to_new_layout(ui, monkeypatch, tmp_path):
    original = interrupt_at(ui.service, monkeypatch, "verified_staged")
    dialog = ui.open(); choose(ui, dialog); preview(ui, dialog); move(ui, dialog)
    monkeypatch.setattr(ui.service, "_save_phase", original)
    dialog.operations.setCurrentIndex(1)
    dialog.inspect_recovery.click(); wait(ui.app, lambda: dialog._task is None)
    ModelWorkspace(ui.registry).save_destinations(str(tmp_path / "later-layout"), {}, expected_registry=ui.registry.snapshot()[1])
    dialog.recover_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert "changed" in dialog.status.text() and dialog._recovery is None
    assert ui.source.exists() and not ui.destination.exists()


def test_folder_settings_action_uses_shared_editor_callback_and_invalidates_preview(ui, tmp_path):
    calls = []
    def edit():
        calls.append(True)
        ModelWorkspace(ui.registry).save_destinations(str(tmp_path / "edited"), {}, expected_registry=ui.registry.snapshot()[1])
    dialog = ui.open(setup_folders=edit); choose(ui, dialog); preview(ui, dialog)
    dialog.setup.click(); wait(ui.app, lambda: dialog._task is None)
    assert calls == [True] and dialog._preview is None
    preview(ui, dialog)
    assert dialog._preview.rows[0].destination == tmp_path / "edited" / ui.source.name


def test_cancelled_apply_exposes_recorded_recovery_after_reload(ui, monkeypatch):
    original = interrupt_at(ui.service, monkeypatch, "verified_staged")
    apply = ui.service.apply
    entered, release = Event(), Event()
    def paused(*args, **kwargs):
        outcomes = apply(*args, **kwargs)
        entered.set(); release.wait(5)
        return outcomes
    monkeypatch.setattr(ui.service, "apply", paused)
    dialog = ui.open(); choose(ui, dialog); preview(ui, dialog)
    dialog.check_ready.click(); dialog.apply_button.click(); wait(ui.app, entered.is_set)
    dialog.stop.click(); release.set(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.changed and "Reload Recorded State" in dialog.status.text()
    monkeypatch.setattr(ui.service, "_save_phase", original)
    dialog.reload.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.operations.count() == 2
    dialog.operations.setCurrentIndex(1); dialog.inspect_recovery.click()
    wait(ui.app, lambda: dialog._task is None)
    assert dialog._recovery.status == "verified_staged"


def test_empty_selection_still_exposes_recovery_without_browsing(ui):
    from qt_app.model_relocation_dialog import ModelRelocationDialog
    dialog = ModelRelocationDialog(ui.registry, ui.jobs)
    dialog.show(); wait(ui.app, lambda: dialog._task is None and dialog._token is not None)
    assert not dialog._sources and not dialog.preview_button.isEnabled()
    assert dialog.tabs.tabText(2) == "Recovery"
    dialog.reject()


def test_window_close_emits_completion_for_parent_registry_refresh(ui):
    dialog = ui.open()
    completed = []
    dialog.finished.connect(completed.append)
    dialog.close(); ui.app.processEvents()
    assert len(completed) == 1 and not dialog.isVisible()


def test_current_protection_changes_block_old_preview_and_hold_new_source(ui):
    roots = []
    dialog = ui.open(service_factory=lambda _snapshot: ModelRelocationService(ui.registry, protected_roots=tuple(roots)))
    choose(ui, dialog); preview(ui, dialog)
    roots.append(str(ui.source.parent))
    move(ui, dialog)
    assert "boundaries changed" in dialog.status.text()
    assert dialog._preview is None and ui.source.exists()
    preview(ui, dialog)
    assert dialog._preview.rows[0].status == "held"
    assert not ui.destination.exists()
