"""Synthetic companion UI; no real model library, provider or runtime access."""
from __future__ import annotations

from dataclasses import replace
import os
from threading import Event
import time
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core.model_companion_readiness import CompanionChoice, CompanionReadinessService
from tests.test_model_companion_readiness import rig

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Qualified Windows file verification")


def wait(app, predicate):
    deadline = time.monotonic() + 10
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); time.sleep(.005)
    app.processEvents(); assert predicate()


@pytest.fixture
def ui(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.model_companion_readiness_dialog import ModelCompanionReadinessDialog
    app = QApplication.instance() or QApplication([])
    registry, request, service = rig(tmp_path, monkeypatch)
    jobs = BackgroundJobManager(); dialogs = []
    def open_dialog(**kwargs):
        dialog = ModelCompanionReadinessDialog(registry, jobs, request.main_resource_id,
            service=kwargs.pop("service", service), **kwargs)
        dialogs.append(dialog); dialog.show(); app.processEvents()
        wait(app, lambda: dialog._task is None)
        return dialog
    yield SimpleNamespace(app=app, jobs=jobs, registry=registry, request=request,
        service=service, open=open_dialog)
    for dialog in dialogs: dialog.reject()
    jobs.shutdown(); app.processEvents()


def training_profile(ui, dialog, *, choices=()):
    dialog.goal.setCurrentIndex(dialog.goal.findData("training"))
    index = next(i for i in range(dialog.profile.count()) if dialog.profile.itemData(i)[1] == ui.request.target_id)
    dialog.profile.setCurrentIndex(index)
    dialog.request = replace(dialog.request, choices=tuple(choices)); dialog._project()


def row_item(dialog, slot):
    from PySide6.QtCore import Qt
    return next(dialog.rows.topLevelItem(i) for i in range(dialog.rows.topLevelItemCount())
        if dialog.rows.topLevelItem(i).data(0, Qt.UserRole).slot == slot)


def verify(ui, dialog):
    dialog.recheck.click(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.report is not None, dialog.status.text()


def test_import_collector_offers_exact_unregistered_profile_and_only_returns_choices(ui, monkeypatch):
    before = ui.registry.path.read_bytes()
    monkeypatch.setattr(ui.registry, "snapshot", lambda: ({"resources": {}}, "a" * 64))
    monkeypatch.setattr(ui.service, "verify", lambda *args, **kwargs: pytest.fail("Collector cannot verify files"))
    monkeypatch.setattr(ui.service, "requirements", lambda *args, **kwargs: pytest.fail("Collector cannot prepare files"))
    monkeypatch.setattr(ui.registry, "resolve", lambda *args, **kwargs: pytest.fail("Planning must not resolve files"))
    request = replace(ui.request, choices=ui.request.choices[:1])
    dialog = ui.open(collect_for_import=True, initial_request=request)
    assert any(dialog.profile.itemData(index)[2] == request.adapter_id for index in range(dialog.profile.count()))
    assert dialog.report.qualification == "unknown" and dialog.report.held
    assert row_item(dialog, "main").text(3) == "Unregistered / mismatched"
    assert not dialog.recheck.isVisible() and dialog.prepare.text() == "Use Choices in Import"
    assert "planning only" in dialog.status.text().lower()
    assert "main.safetensors" in dialog.main_label.text()
    dialog._verify()  # even direct dispatch cannot escape collection mode
    requested = []; dialog.acquisition_requested.connect(requested.append)
    dialog.rows.setCurrentItem(row_item(dialog, "text_encoder")); dialog.acquire.click()
    assert len(requested) == 1 and requested[0].expected_resource_ids == (ui.request.choices[1].resource_id,)
    assert requested[0].request.main_resource_id == request.main_resource_id
    returned, preparation = [], []
    dialog.import_choices_selected.connect(returned.append); dialog.preparation_requested.connect(preparation.append)
    dialog.prepare.click(); ui.app.processEvents()
    assert returned == [request] and not preparation and not dialog.isVisible()
    assert ui.registry.path.read_bytes() == before


def test_import_collector_nested_picker_is_metadata_only_and_cannot_manage(ui):
    dialog = ui.open(collect_for_import=True, initial_request=ui.request)
    before = ui.registry.path.read_bytes()
    dialog.rows.setCurrentItem(row_item(dialog, "text_encoder")); dialog.locate.click()
    child = dialog._selector
    wait(ui.app, lambda: child._task is None and bool(child._rows))
    assert child.collect_for_import and not child.allow_manage
    child.models.setCurrentItem(child.models.topLevelItem(0))
    child.use_button.click()
    wait(ui.app, lambda: dialog._selector is None and dialog._task is None)
    assert any(choice.slot == "text_encoder" for choice in dialog.request.choices)
    assert ui.registry.path.read_bytes() == before


def test_initial_projection_is_unknown_noneditable_and_does_not_verify_or_write(ui, monkeypatch):
    monkeypatch.setattr(ui.registry, "resolve", lambda *a, **k: pytest.fail("Passive review must not resolve model files"))
    before = ui.registry.path.read_bytes(); dialog = ui.open()
    assert dialog.request.workflow_kind == "generation"
    assert not dialog.goal.isEditable() and not dialog.profile.isEditable()
    assert dialog.report.qualification == "unknown" and not dialog.report.ready_to_run
    assert dialog.rows.topLevelItemCount() == 1 and row_item(dialog, "main").text(3) == "Not chosen"
    assert row_item(dialog, "main").text(0) == "Main model"
    assert "main.safetensors" in dialog.main_label.text()
    assert not dialog.prepare.isEnabled() and not dialog.recheck.isEnabled()
    assert ui.registry.path.read_bytes() == before


def test_exact_profile_required_slots_and_stored_are_not_verified(ui):
    from PySide6.QtCore import Qt
    dialog = ui.open(); training_profile(ui, dialog, choices=ui.request.choices[:1])
    assert dialog.rows.topLevelItemCount() == 3
    assert [row_item(dialog, slot).text(0) for slot in ("main", "text_encoder", "vae")] == ["Main model", "Text encoder", "VAE"]
    assert "Slot: text_encoder" in row_item(dialog, "text_encoder").toolTip(0)
    assert "Exact training profile" in dialog.profile.currentText()
    assert "files need verification" not in dialog.profile.currentText().lower()
    assert "exact_profile_unverified" not in dialog.profile.currentText()
    assert "exact_profile_unverified" in dialog.profile.itemData(dialog.profile.currentIndex(), Qt.ToolTipRole)
    assert row_item(dialog, "main").text(1) == "Required"
    assert row_item(dialog, "main").text(3) == "Stored"
    assert row_item(dialog, "main").text(4) == "Not checked"
    assert row_item(dialog, "vae").text(3) == "Not chosen"
    assert not dialog.prepare.isEnabled()
    dialog.rows.setCurrentItem(row_item(dialog, "main"))
    assert ui.request.choices[0].path in dialog.details.toPlainText()
    assert "anima_training_resource_contract" in dialog.details.toPlainText()


def test_necessity_and_unknown_evidence_are_presented_separately(ui):
    dialog = ui.open(); training_profile(ui, dialog)
    report = dialog.report
    rows = tuple(replace(row, necessity=necessity) for row, necessity in zip(report.rows, ("required", "recommended", "optional")))
    dialog._show_report(replace(report, rows=rows, authority="catalog_claims", sources=("https://example.invalid/synthetic-profile",)))
    assert [dialog.rows.topLevelItem(i).text(1) for i in range(3)] == ["Required", "Recommended", "Optional"]
    assert all(dialog.rows.topLevelItem(i).text(5) == "Unknown" for i in range(3))
    assert "https://example.invalid/synthetic-profile" in dialog.details.toPlainText()
    assert not dialog.prepare.isEnabled()


def test_qualified_recheck_and_preparation_emit_exact_typed_handoff_without_copy(ui):
    from qt_app.model_companion_readiness_dialog import CompanionPreparationHandoff
    dialog = ui.open(); training_profile(ui, dialog, choices=ui.request.choices)
    dialog.rows.setCurrentItem(row_item(dialog, "vae"))
    before = ui.registry.path.read_bytes(); verify(ui, dialog)
    assert dialog.report.qualification == "adapter_qualified" and dialog.prepare.isEnabled()
    assert "Required files verified" in dialog.summary.text()
    assert "unverified" not in dialog.summary.text()
    assert "Exact training profile" in dialog.profile.currentText()
    assert "files need verification" not in dialog.profile.currentText().lower()
    assert dialog._selected_slot == "vae" and not dialog.report.ready_to_run
    handoffs = []; dialog.preparation_requested.connect(handoffs.append)
    dialog.prepare.click(); wait(ui.app, lambda: dialog._task is None)
    assert len(handoffs) == 1 and isinstance(handoffs[0], CompanionPreparationHandoff)
    handoff = handoffs[0]
    assert handoff.requirements.qualification == "adapter_qualified"
    assert tuple(resource.resource_id for resource in handoff.requirements.resources) == tuple(choice.resource_id for choice in ui.request.choices)
    assert callable(handoff.resolver)
    assert ui.registry.path.read_bytes() == before


def test_manual_verified_generation_remains_unknown_and_never_claims_ready(ui):
    dialog = ui.open(); dialog.request = replace(dialog.request, choices=ui.request.choices[:1]); dialog._project()
    verify(ui, dialog)
    assert dialog.report.qualification == "unknown" and not dialog.report.ready_to_run
    assert dialog.prepare.isEnabled() and "Complete companion set unknown" in dialog.summary.text()
    handoffs = []; dialog.preparation_requested.connect(handoffs.append)
    dialog.prepare.click(); wait(ui.app, lambda: dialog._task is None)
    assert handoffs[0].requirements.qualification == "unknown"


def test_acquisition_emits_only_typed_slot_context_and_return_preserves_request(ui):
    from core.model_companion_readiness import CompanionAcquisitionHandoff
    dialog = ui.open(); training_profile(ui, dialog)
    dialog.rows.setCurrentItem(row_item(dialog, "text_encoder"))
    before = ui.registry.path.read_bytes(); handoffs = []
    dialog.acquisition_requested.connect(handoffs.append); dialog.acquire.click()
    assert len(handoffs) == 1 and isinstance(handoffs[0], CompanionAcquisitionHandoff)
    assert handoffs[0].slot == "text_encoder" and handoffs[0].request == dialog.request
    assert handoffs[0].expected_resource_ids == (ui.request.choices[1].resource_id,)
    request = dialog.request; dialog.refresh_after_child(); wait(ui.app, lambda: dialog._task is None)
    assert dialog.request == request and dialog._selected_slot == "text_encoder"
    assert not dialog.report.review_id and ui.registry.path.read_bytes() == before


def test_registered_acquisition_return_matches_active_slot_and_initial_request(ui):
    request = replace(ui.request, choices=())
    dialog = ui.open(initial_request=request)
    assert dialog.request == request and dialog.goal.currentData() == "training"
    dialog.rows.setCurrentItem(row_item(dialog, "vae"))
    assert dialog.refresh_after_child(ui.request.choices[1]) is False
    assert dialog.request == request and "does not match" in dialog.status.text()
    assert dialog.refresh_after_child(ui.request.choices[2]) is True
    wait(ui.app, lambda: dialog._task is None)
    assert dialog.request.choices == (ui.request.choices[2],) and dialog._selected_slot == "vae"
    assert row_item(dialog, "vae").text(3) == "Stored" and not dialog.report.review_id
    assert "Evidence sources:" in dialog.details.toPlainText()


def test_canonical_picker_returns_to_same_slot_and_requires_explicit_recheck(ui):
    dialog = ui.open(); training_profile(ui, dialog)
    dialog.rows.setCurrentItem(row_item(dialog, "text_encoder")); dialog.locate.click()
    child = dialog._selector; assert child is not None
    wait(ui.app, lambda: child._task is None)
    assert not dialog.goal.isEnabled() and not dialog.recheck.isEnabled()
    assert child.role_filter.currentData() == "text_encoder"
    child.models.setCurrentItem(child.models.topLevelItem(0)); child._use()
    wait(ui.app, lambda: dialog._selector is None and dialog._task is None)
    choice = dialog.request.choices[0]
    assert choice == ui.request.choices[1] and dialog.changed
    assert dialog.request.target_id == ui.request.target_id and dialog._selected_slot == "text_encoder"
    assert row_item(dialog, "text_encoder").text(3) == "Stored"
    assert not dialog.prepare.isEnabled()


def test_unknown_main_picker_allows_recorded_unet_but_never_another_main(ui):
    dialog = ui.open(); dialog.locate.click(); child = dialog._selector
    wait(ui.app, lambda: child._task is None)
    assert child.role_filter.currentData() == "" and child.search.text() == ui.request.main_resource_id
    child.models.setCurrentItem(child.models.topLevelItem(0)); child._use()
    wait(ui.app, lambda: dialog._selector is None and dialog._task is None)
    assert dialog.request.choices == ui.request.choices[:1]
    assert dialog.request.choices[0].role == "unet"
    fake = SimpleNamespace(selected_resource_id=ui.request.choices[2].resource_id)
    dialog._selector = fake; request = dialog.request
    dialog._chosen(fake, "main", dialog._profile_key(request))
    assert dialog.request == request and "main model is fixed" in dialog.status.text()
    assert not dialog.prepare.isEnabled()


def test_profile_switch_retains_session_choices_and_clears_verification(ui):
    dialog = ui.open(); training_profile(ui, dialog, choices=ui.request.choices); verify(ui, dialog)
    original = dialog.request
    dialog.profile.setCurrentIndex(0)
    assert dialog.request.choices == ui.request.choices[:1] and not dialog.report.review_id
    index = next(i for i in range(dialog.profile.count()) if dialog.profile.itemData(i)[1] == original.target_id)
    dialog.profile.setCurrentIndex(index)
    assert dialog.request == original and not dialog.report.review_id
    assert not dialog.prepare.isEnabled()


def test_clear_choice_retains_exact_slot_and_invalidates_preparation(ui):
    dialog = ui.open(); training_profile(ui, dialog, choices=ui.request.choices); verify(ui, dialog)
    dialog.rows.setCurrentItem(row_item(dialog, "vae")); dialog.clear_choice.click()
    assert dialog._selected_slot == "vae" and len(dialog.request.choices) == 2
    assert row_item(dialog, "vae").text(3) == "Not chosen" and not dialog.prepare.isEnabled()


def test_failed_issued_recheck_is_visible_and_cannot_enable_preparation(ui):
    dialog = ui.open(); training_profile(ui, dialog, choices=ui.request.choices)
    from pathlib import Path
    Path(ui.request.choices[1].path).write_bytes(b"Changed synthetic bytes")
    verify(ui, dialog)
    assert dialog.report.review_id and dialog.report.held
    assert row_item(dialog, "text_encoder").text(4) == "Failed"
    assert not dialog.prepare.isEnabled()
    emitted = []; dialog.preparation_requested.connect(emitted.append); dialog._prepare()
    assert emitted == []


def test_stale_registry_and_changed_guards_invalidate_issued_review(ui):
    roots = []
    dialog = ui.open(service_factory=lambda snapshot: CompanionReadinessService(ui.registry, protected_roots=tuple(roots)))
    training_profile(ui, dialog, choices=ui.request.choices); verify(ui, dialog)
    roots.append(str(ui.registry.path.parent / "synthetic-protected"))
    dialog.prepare.click()
    assert not dialog.prepare.isEnabled() and not dialog.report.review_id
    assert "boundaries changed" in dialog.status.text()
    verify(ui, dialog)
    value, token = ui.registry.snapshot(); value["future"] = "changed"; ui.registry._save(value, token)
    emitted = []; dialog.preparation_requested.connect(emitted.append)
    dialog.prepare.click(); wait(ui.app, lambda: dialog._task is None)
    assert not emitted and dialog.report is None
    assert dialog.request.choices == ui.request.choices


def test_recheck_touches_only_chosen_paths_and_no_recency(ui, monkeypatch):
    dialog = ui.open(); training_profile(ui, dialog, choices=ui.request.choices[:1])
    calls = []; original = ui.registry.resolve
    def record(*args, **kwargs):
        calls.append(str(kwargs.get("location_path", ""))); return original(*args, **kwargs)
    monkeypatch.setattr(ui.registry, "resolve", record)
    before = ui.registry.path.read_bytes(); verify(ui, dialog)
    assert calls and set(calls) == {ui.request.choices[0].path}
    assert ui.registry.path.read_bytes() == before


def test_cancel_and_parent_close_wait_for_own_worker(ui, monkeypatch):
    started, release = Event(), Event(); original = ui.service.verify
    def blocked(*args, **kwargs):
        started.set(); release.wait(5); return original(*args, **kwargs)
    monkeypatch.setattr(ui.service, "verify", blocked)
    dialog = ui.open(); training_profile(ui, dialog, choices=ui.request.choices)
    dialog.recheck.click(); wait(ui.app, started.is_set)
    callbacks = []; assert not dialog.request_parent_close(lambda: callbacks.append(True))
    assert dialog.isVisible() and dialog._task is not None
    release.set(); wait(ui.app, lambda: dialog._task is None)
    assert callbacks == [True] and not dialog.isVisible()


def test_parent_close_waits_for_canonical_picker_verification(ui, monkeypatch):
    dialog = ui.open(); dialog.locate.click(); child = dialog._selector
    wait(ui.app, lambda: child._task is None)
    started, release = Event(), Event(); original = child.service.verify_and_record
    def blocked(*args, **kwargs):
        started.set(); release.wait(5); return original(*args, **kwargs)
    monkeypatch.setattr(child.service, "verify_and_record", blocked)
    child.models.setCurrentItem(child.models.topLevelItem(0)); child._use(); wait(ui.app, started.is_set)
    callbacks = []; assert not dialog.request_parent_close(lambda: callbacks.append(True))
    assert dialog.isVisible() and child.isVisible()
    release.set(); wait(ui.app, lambda: dialog._selector is None)
    assert callbacks == [True] and not dialog.isVisible()


def test_controller_owned_child_is_retained_until_its_safe_close(ui):
    from PySide6.QtWidgets import QDialog
    class PendingChild(QDialog):
        def request_parent_close(self, continuation):
            self.continuation = continuation
            return False
        def settle(self):
            self.reject(); self.continuation()
    dialog = ui.open(); child = PendingChild(dialog)
    dialog.track_external_child(child); child.show()
    assert not dialog.goal.isEnabled() and dialog.refresh_after_child() is None
    callbacks = []; assert not dialog.request_parent_close(lambda: callbacks.append(True))
    assert dialog.isVisible() and child.isVisible() and callbacks == []
    child.settle(); ui.app.processEvents()
    assert callbacks == [True] and not dialog.isVisible() and dialog._external_child is None


def test_start_refusal_retains_choices_and_clears_readiness(ui, monkeypatch):
    from qt_app.workers import CoordinatedCallTask
    dialog = ui.open(); training_profile(ui, dialog, choices=ui.request.choices)
    monkeypatch.setattr(CoordinatedCallTask, "start", lambda self: (_ for _ in ()).throw(RuntimeError("Synthetic refusal")))
    before = ui.registry.path.read_bytes(); dialog.recheck.click()
    assert dialog._task is None and dialog.report is None and "Could not start" in dialog.status.text()
    assert dialog.request.choices == ui.request.choices and ui.registry.path.read_bytes() == before
