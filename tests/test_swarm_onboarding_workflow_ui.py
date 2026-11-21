"""Synthetic integration of onboarding with existing model decision owners."""
from types import SimpleNamespace
import time

import pytest

from core.background_jobs import BackgroundJobManager
from core.settings import AppSettings
from tests.test_swarm_model_import import setup as swarm_import_setup


def wait(app, predicate):
    app.processEvents()
    deadline = time.monotonic() + 10
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents()
    assert predicate()


@pytest.fixture
def bridge(tmp_path, monkeypatch, swarm_import_setup):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Signal
    from PySide6.QtWidgets import QApplication, QDialog
    from qt_app.swarm_onboarding_workflow import open_swarm_onboarding
    import qt_app.swarm_onboarding_dialog as module

    class Review(QDialog):
        locate_favorite_requested = Signal(object)
        registration_requested = Signal(object)
        metadata_requested = Signal(object)
        presets_requested = Signal()
        appearance_changed = Signal(str)

        def __init__(self, registry, jobs, parent=None, *, service_factory, resource_ids=()):
            super().__init__(parent)
            self._closing = False
            self.children_opened = []
            self.targets = []
            self.refreshes = 0
            self.factory = service_factory
            self.resource_ids = resource_ids

        def track_external_child(self, child): self.children_opened.append(child)
        def accept_favorite_target(self, *target): self.targets.append(target)
        def refresh_after_child(self): self.refreshes += 1

    monkeypatch.setattr(module, "SwarmOnboardingDialog", Review)
    app = QApplication.instance() or QApplication([])
    owner = QDialog(); jobs = BackgroundJobManager()
    settings = AppSettings(); settings_path = tmp_path / "settings.json"
    settings.save(settings_path)
    importer, registry, paths, transport, identity, selected = swarm_import_setup
    paths.manager.record_path = tmp_path / "synthetic-enrollment.json"
    review = open_swarm_onboarding(owner, registry, jobs, settings=settings,
        manager=paths.manager, settings_path=settings_path, resource_ids=(identity,))
    yield SimpleNamespace(app=app, owner=owner, jobs=jobs, settings=settings,
        settings_path=settings_path, registry=registry, transport=transport,
        identity=identity, selected=selected, review=review)
    for child in review.children_opened:
        if hasattr(child, "_allow_note_close"): child._allow_note_close = True
        child.reject()
    review.reject(); owner.reject(); jobs.shutdown(); app.processEvents()


def test_onboarding_bridge_is_inert_and_recomputes_protected_locations(bridge):
    value = bridge
    assert value.review.resource_ids == (value.identity,) and not value.transport.calls
    snapshot, _ = value.registry.snapshot()
    first = value.review.factory(snapshot)
    value.settings.ingest_directory = str(value.selected.parent.parent / "private-images")
    second = value.review.factory(snapshot)
    assert first.workspace.protected_roots != second.workspace.protected_roots
    assert not value.transport.calls


def test_favorite_picker_returns_exact_explicit_selected_copy_only(bridge):
    from PySide6.QtWidgets import QDialog
    value = bridge
    source = SimpleNamespace(subtype="LoRA", model_name="nested/chosen.safetensors")
    value.review.locate_favorite_requested.emit(source)
    child = value.review.children_opened[-1]
    value.app.processEvents(); wait(value.app, lambda: child._task is None)
    assert not value.review.targets
    child.selected_resource_id = value.identity; child.selected_path = str(value.selected)
    child.finished.emit(QDialog.Accepted)
    assert value.review.targets == [(source, value.identity, str(value.selected))]
    assert not value.transport.calls


def test_registration_and_metadata_return_refresh_without_reading_swarm(bridge):
    value = bridge
    value.review.registration_requested.emit(None)
    child = value.review.children_opened[-1]
    value.app.processEvents(); wait(value.app, lambda: child._task is None)
    assert child.settings is value.settings
    assert not child.swarm_onboarding_button.isEnabled()
    child.reject(); assert value.review.refreshes == 1
    value.review.metadata_requested.emit((value.identity,))
    metadata = value.review.children_opened[-1]
    value.app.processEvents(); wait(value.app, lambda: metadata._task is None)
    assert metadata.resource.currentData() == value.identity
    assert not value.transport.calls
    metadata.reject(); assert value.review.refreshes == 2


def test_saved_theme_refresh_never_saves_other_setup_drafts(bridge, monkeypatch):
    from PySide6.QtWidgets import QDialog
    from qt_app.swarm_onboarding_workflow import publish_imported_appearance
    value = bridge
    root = QDialog(); events = []
    root.change_theme = lambda theme: events.append(("theme", theme))
    root.setup_page = SimpleNamespace(_sync_imported_appearance=lambda theme: events.append(("controls", theme)))
    child = QDialog(root)
    before = value.settings_path.read_bytes()
    monkeypatch.setattr(value.settings, "save", lambda *a, **k: pytest.fail("Presentation must not save settings"))
    publish_imported_appearance(child, value.settings, "light")
    assert events == [("theme", "light"), ("controls", "light")]
    assert value.settings_path.read_bytes() == before
    child.reject(); root.reject()


def test_setup_metadata_handoff_requires_one_explicit_registered_choice(bridge):
    from PySide6.QtWidgets import QDialog
    value = bridge
    value.review.metadata_requested.emit(())
    picker = value.review.children_opened[-1]
    value.app.processEvents(); wait(value.app, lambda: picker._task is None)
    assert len(value.review.children_opened) == 1 and not value.transport.calls
    picker.selected_resource_id = value.identity
    picker.finished.emit(QDialog.Accepted)
    metadata = value.review.children_opened[-1]
    value.app.processEvents(); wait(value.app, lambda: metadata._task is None)
    assert metadata.resource_ids == (value.identity,) and not value.transport.calls


def test_setup_imported_theme_sync_blocks_ordinary_save_signal(bridge):
    from PySide6.QtWidgets import QComboBox
    from qt_app.pages import SetupPage
    combo = QComboBox(); combo.addItem("Dark", "dark"); combo.addItem("Light", "light")
    writes = []; statuses = []
    combo.currentIndexChanged.connect(lambda _: writes.append(True))
    page = SimpleNamespace(theme=combo, header=SimpleNamespace(set_status=statuses.append))
    SetupPage._sync_imported_appearance(page, "light")
    assert combo.currentData() == "light" and not writes and statuses


def test_setup_close_waits_for_onboarding_before_publishing_other_choices(bridge):
    from qt_app.pages import SetupPage
    pending = []
    page = SimpleNamespace(
        swarm_runtime=SimpleNamespace(request_onboarding_close=lambda continuation: pending.append(continuation) or False),
        window=lambda: bridge.owner,
        folder_locations=SimpleNamespace(confirm_leave=lambda: pytest.fail("Wait for import to settle first")))
    assert SetupPage.confirm_leave(page, for_close=True) is False
    assert len(pending) == 1


def test_models_refreshes_after_normal_onboarding_close(bridge, monkeypatch):
    from PySide6.QtWidgets import QDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    import qt_app.swarm_onboarding_workflow as workflow
    value = bridge
    models = ModelWorkspaceDialog(value.registry, value.jobs, settings=value.settings)
    models.show(); wait(value.app, lambda: models._task is None)
    child = QDialog(models); child._closing = True
    monkeypatch.setattr(workflow, "open_swarm_onboarding", lambda *a, **kw: child)
    loaded = []; monkeypatch.setattr(models, "_load", lambda: loaded.append(True))
    models._open_swarm_onboarding(); child.reject()
    assert loaded == [True]
    models._allow_note_close = True; models.reject()


def test_setup_import_entry_waits_for_runtime_action(bridge):
    from core.swarm_runtime import SwarmSnapshot
    from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
    manager = SimpleNamespace(snapshot=lambda: SwarmSnapshot("ready", "Ready", "Synthetic connection", True))
    widget = SwarmRuntimeWidget(bridge.settings, manager=manager)
    assert widget.onboarding_button.isEnabled()
    widget._set_busy(True)
    assert not widget.onboarding_button.isEnabled()
    widget.refresh_snapshot()
    assert widget.onboarding_button.isEnabled()
    widget.close()
