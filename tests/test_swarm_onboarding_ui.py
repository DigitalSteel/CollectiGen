"""Synthetic complete category review and safe return/close behavior."""
import os
from dataclasses import replace
from threading import Event
import time
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core.swarm_onboarding import OnboardingOutcome, OnboardingResult
from tests.test_swarm_onboarding import onboarding


def wait(app, predicate):
    deadline = time.monotonic() + 10
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents(); assert predicate()


@pytest.fixture
def ui(onboarding, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.swarm_onboarding_dialog import SwarmOnboardingDialog
    app = QApplication.instance() or QApplication([])
    service, registry, paths, transport, identity, selected = onboarding
    jobs = BackgroundJobManager(); dialogs = []
    def open_dialog(**kwargs):
        dialog = SwarmOnboardingDialog(registry, jobs, service=service, **kwargs)
        dialogs.append(dialog); dialog.show(); app.processEvents()
        return dialog
    yield SimpleNamespace(app=app, jobs=jobs, service=service, registry=registry, paths=paths,
        transport=transport, identity=identity, selected=selected, open=open_dialog)
    for dialog in dialogs: dialog.reject()
    jobs.shutdown(); app.processEvents()


def read(ui, dialog, *, appearance=False):
    dialog.favorites.setChecked(True); dialog.appearance.setChecked(appearance)
    dialog.consent.setChecked(True); dialog.settings_consent.setChecked(appearance)
    dialog.read_source.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._source is not None, dialog.status.text()
    return dialog._source.favorites[0]


def test_open_is_passive_and_combined_consent_gates_actual_reads(ui):
    dialog = ui.open()
    assert not ui.transport.calls and not dialog.read_source.isEnabled()
    dialog.favorites.setChecked(True)
    assert not dialog.read_source.isEnabled()
    assert dialog.metadata.isEnabled()
    metadata = []; dialog.metadata_requested.connect(metadata.append); dialog.metadata.click()
    assert metadata == [()]
    source = read(ui, dialog)
    assert dialog.rows.topLevelItemCount() == 1 and not dialog.apply_button.isEnabled()
    assert [call[0] for call in ui.transport.calls] == ["GetMyUserData"]
    dialog.appearance.setChecked(True)
    assert dialog._source is None and not dialog.read_source.isEnabled()


def test_complete_read_choose_review_apply_receipt_reopen(ui):
    dialog = ui.open(); source = read(ui, dialog, appearance=True)
    assert dialog.accept_favorite_target(source, ui.identity, ui.selected)
    dialog.overwrite_appearance.setChecked(True)
    dialog.preview_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._preview is not None and dialog.apply_button.isEnabled(), dialog.status.text()
    assert "Current:" in dialog.review.toPlainText() and "Proposed:" in dialog.review.toPlainText()
    themes = []; changes = []
    dialog.appearance_changed.connect(themes.append); dialog.changed.connect(changes.append)
    dialog.apply_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert themes == ["dark"] and changes[0].receipt_id and dialog.has_changed
    assert not dialog.apply_button.isEnabled()
    reopened = ui.open(); reopened.receipts.click(); wait(ui.app, lambda: reopened._task is None)
    assert "Completed" in reopened.review.toPlainText() and not reopened.apply_button.isEnabled()


def test_factory_receipt_review_initializes_before_queued_open_refresh(ui):
    from core.swarm_onboarding import FavoriteTarget, ImportCategories, ReadConsent
    from qt_app.swarm_onboarding_dialog import SwarmOnboardingDialog
    source = ui.service.read_categories(ImportCategories(True), ReadConsent(True))
    target = FavoriteTarget(source.favorites[0], ui.identity, str(ui.selected))
    result = ui.service.apply(ui.service.preview(source, favorites=(target,)), confirmed=True)
    assert result.receipt_id
    calls = []
    def factory(snapshot):
        calls.append(snapshot)
        return ui.service
    dialog = SwarmOnboardingDialog(ui.registry, ui.jobs, service_factory=factory)
    try:
        assert dialog.service is None
        dialog.receipts.click()  # Deliberately before processEvents/QTimer refresh.
        assert calls and dialog.service is ui.service
        wait(ui.app, lambda: dialog._task is None)
        assert "Completed" in dialog.review.toPlainText()
    finally:
        dialog.reject(); ui.app.processEvents()


def test_registration_location_and_metadata_handoffs_preserve_exact_scope(ui):
    from PySide6.QtCore import Qt
    dialog = ui.open(resource_ids=(ui.identity,)); source = read(ui, dialog)
    dialog.rows.setCurrentItem(dialog.rows.topLevelItem(0))
    locate = []; register = []; metadata = []
    dialog.locate_favorite_requested.connect(locate.append)
    dialog.registration_requested.connect(register.append)
    dialog.metadata_requested.connect(metadata.append)
    dialog.locate.click(); dialog.register.click(); dialog.metadata.click()
    assert locate == register == [source] and metadata == [(ui.identity,)]
    assert dialog.accept_favorite_target(source, ui.identity, ui.selected)
    dialog.preview_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._preview is not None
    dialog.rows.topLevelItem(0).setCheckState(0, Qt.Unchecked)
    dialog.rows.topLevelItem(0).setCheckState(4, Qt.Checked)
    dialog.refresh_after_child()
    assert dialog._preview is None and dialog._targets[source].resource_id == ui.identity
    assert dialog.rows.topLevelItem(0).checkState(0) == Qt.Unchecked
    assert dialog.rows.topLevelItem(0).checkState(4) == Qt.Checked
    assert dialog._selected_source() == source


def test_local_false_and_appearance_default_keep_with_explicit_overwrite(ui):
    from PySide6.QtCore import Qt
    from core.model_selection import ModelSelectionService
    ModelSelectionService(ui.registry).save_preferences(ui.identity, display_name="Mine", favorite=False,
        expected_registry=ui.registry.snapshot()[1])
    dialog = ui.open(); source = read(ui, dialog, appearance=True)
    dialog.accept_favorite_target(source, ui.identity, ui.selected)
    dialog.preview_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert [op.action for op in dialog._preview.operations] == ["keep_local", "keep_local"]
    assert not dialog.apply_button.isEnabled()
    dialog.rows.topLevelItem(0).setCheckState(4, Qt.Checked)
    assert dialog._preview is None
    dialog.preview_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.apply_button.isEnabled()


def test_new_account_discards_old_bound_favorites_even_after_scope_change(ui):
    dialog = ui.open(); source = read(ui, dialog)
    dialog.accept_favorite_target(source, ui.identity, ui.selected)
    dialog.favorites.setChecked(False); dialog.favorites.setChecked(True)
    ui.transport.user_data["user_name"] = "different-account"
    dialog.read_source.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._targets == {}


def test_boundary_refresh_invalidates_preview_before_selected_file_work(ui, monkeypatch):
    dialog = ui.open(); source = read(ui, dialog)
    dialog.accept_favorite_target(source, ui.identity, ui.selected)
    dialog.preview_button.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog._preview
    changed = SimpleNamespace(workspace=SimpleNamespace(protected_roots=("changed",), managed_roots=()))
    dialog.service_factory = lambda snapshot: changed
    dialog.apply_button.click()
    assert dialog._preview is None and dialog._task is None
    assert "boundaries changed" in dialog.status.text()


def test_external_child_safe_close_and_single_parent_continuation(ui):
    from PySide6.QtWidgets import QDialog
    dialog = ui.open(); child = QDialog(dialog)
    dialog.track_external_child(child); child.show()
    assert not dialog.read_source.isEnabled() and dialog.has_active_background_work()
    callbacks = []
    assert not dialog.request_parent_close(lambda: callbacks.append(True))
    ui.app.processEvents()
    assert callbacks == [True] and not dialog.has_active_background_work()


def test_cancel_after_partial_write_still_reports_result_and_theme(ui, monkeypatch):
    dialog = ui.open(); entered = Event(); release = Event(); changed = []; themes = []
    dialog.changed.connect(changed.append); dialog.appearance_changed.connect(themes.append)
    def work(job):
        entered.set(); release.wait(5)
        return OnboardingResult("", (OnboardingOutcome("appearance", "ui_theme", "completed"),), "dark", "Stopped safely")
    dialog._run("Synthetic partial publication", work, dialog._applied)
    wait(ui.app, entered.is_set)
    callbacks = []
    assert not dialog.request_parent_close(lambda: callbacks.append(True))
    assert not callbacks
    release.set(); wait(ui.app, lambda: dialog._task is None)
    assert callbacks == [True] and changed and themes == ["dark"]


def test_background_start_failure_retains_retry_controls(ui, monkeypatch):
    from qt_app.workers import CoordinatedCallTask
    dialog = ui.open(); dialog.favorites.setChecked(True); dialog.consent.setChecked(True)
    monkeypatch.setattr(CoordinatedCallTask, "start", lambda self: (_ for _ in ()).throw(RuntimeError("capacity")))
    dialog.read_source.click()
    assert dialog._task is None and dialog.read_source.isEnabled() and "Could not start" in dialog.status.text()
