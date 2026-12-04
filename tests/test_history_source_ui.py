"""Verify real Dataset source routes retain exact native history authority."""
from types import SimpleNamespace
from dataclasses import replace
from unittest.mock import Mock

import pytest

from test_history_workflow import capture_rig

pytestmark = pytest.mark.usefixtures("qt_test_scope")


@pytest.mark.parametrize("route,kind", [
    ("txt", "training_txt_correction"),
    ("metadata", "managed_metadata_correction"),
    ("exclusion_open", "training_projection_exclusion"),
    ("exclusion_apply", "training_projection_exclusion"),
])
def test_actual_dataset_route_injects_exact_configured_capture(monkeypatch, capture_rig, route, kind):
    from PySide6.QtWidgets import QDialog
    import qt_app.dataset_page as module
    from core.history_configuration import path_key
    from core.history_workflow import HistoryCaptureOperation
    from tools.history_source_visual import exclusion_page
    image = capture_rig.images[0]
    page = exclusion_page(image)
    page.settings = capture_rig.settings
    page.state.history_configuration = capture_rig.configuration
    page.training_caption_projection = SimpleNamespace(has_active_background_work=lambda:False)
    created = []
    name = "SourceCorrectionService" if route == "txt" else "ManagedMetadataCorrectionService" if route == "metadata" else "TrainingProjectionExclusionService"
    real_service = getattr(module, name)
    stopped = SimpleNamespace(disposition="held", detail="Synthetic stop before payload access", will_write=False)
    def constructor(*args, **kwargs):
        assert callable(kwargs.get("history_operation_factory")), f"{route} omitted native capture"
        value = real_service(*args, **kwargs)
        created.append((value, kwargs["history_operation_factory"]))
        if route == "txt":value.plan_txt_tag_removal = lambda *a, **k:stopped
        else:value.plan = lambda *a, **k:stopped
        return value
    monkeypatch.setattr(module, name, constructor)
    monkeypatch.setattr(module.DatasetPage, "_storage_scope_ready", lambda *a, **k:True)
    monkeypatch.setattr(module.QMessageBox, "information", Mock())
    monkeypatch.setattr(module, "MetadataSyncService", lambda *a:SimpleNamespace())
    monkeypatch.setattr(module, "SourceCorrectionProtectionDialog", lambda *a, **k:SimpleNamespace(
        exec=lambda:QDialog.Accepted, action="continue", backup_enabled=False))
    monkeypatch.setattr(module, "SourceCorrectionPlanDialog", lambda *a, **k:SimpleNamespace(exec=lambda:QDialog.Rejected))
    try:
        if route.startswith("exclusion"):
            if route == "exclusion_open":
                module.DatasetPage._open_projection_exclusion_scope(page, image, "blue eyes")
            else:
                module.DatasetPage._apply_projection_exclusion(page, {"image":str(image), "value":"blue eyes", "exclude":True})
        else:
            scope = {"image":str(image), "source_kind":"managed_metadata" if route == "metadata" else "training_txt",
                "value_kind":"tag", "value":"blue eyes", "meaning":"source_only"}
            if route == "metadata":scope["source_field"] = "XMP:Subject"
            assert module.DatasetPage._open_source_correction_scope(page, scope)
        assert len(created) == 1
        operation = created[0][1]((image,))
        assert isinstance(operation, HistoryCaptureOperation)
        assert operation.configuration is capture_rig.configuration
        assert operation.operation_kind == kind
        assert tuple(operation.members) == (path_key(image),)
        page.dataset.images = list(capture_rig.images[1:])
        assert tuple(operation.members) == (path_key(image),)
    finally:
        page.close()


def test_exclusion_interruption_never_claims_no_data_changed(tmp_path):
    from tools.history_source_visual import exclusion_page, exclusion_interruption
    image = tmp_path / "selected.png"
    page = exclusion_page(image)
    message = Mock()
    try:
        exclusion_interruption(page, image, message)
        message.assert_called_once()
        owner, title, text = message.call_args.args
        assert owner is page and title == "Training exclusion was held"
        assert "may already have changed" in text
        assert "Current data and recovery evidence were retained" in text
        assert "this exact image's saved history" in text
        assert "Nothing was overwritten" not in text
        assert "Nothing was changed" not in text
    finally:
        page.close()


@pytest.mark.parametrize("scenario", ["txt_held", "metadata_held", "paired_partial"])
def test_source_result_holds_restore_and_preserves_recovery_uncertainty(tmp_path, scenario):
    from PySide6.QtWidgets import QLabel
    from qt_app.source_correction_dialog import SourceCorrectionResultDialog
    from tools.history_source_visual import source_outcome
    result = source_outcome(tmp_path, scenario)
    dialog = SourceCorrectionResultDialog(result)
    try:
        text = "\n".join(label.text() for label in dialog.findChildren(QLabel))
        assert "correction was held" in dialog.heading.text()
        assert result.detail in text and str(result.source_path) in text
        assert "No durable restore was created" not in text
        assert "No restore location was returned" in text
        assert "reopen this exact correction" in text
        assert "did not run" not in text
        assert any(label.property("severity") == "warning" for label in dialog.findChildren(QLabel))
        assert dialog.restore_button.isHidden()
    finally:
        dialog.close()


def test_protection_off_does_not_deny_configured_private_recovery():
    from core import AppSettings, ExternalWritePolicy
    from qt_app.source_correction_dialog import SourceCorrectionProtectionDialog
    settings = AppSettings(external_write_backup_mode="off")
    dialog = SourceCorrectionProtectionDialog(ExternalWritePolicy.from_settings(settings), settings.library_registry())
    try:
        text = dialog.backup_status.text()
        assert "no external backup" in text
        assert "may retain private recovery" in text
        assert "no durable restore" not in text and "in-memory" not in text
        assert dialog.preview_button.isEnabled() and not dialog.backup_enabled
    finally:
        dialog.close()


@pytest.mark.parametrize("native", [False, True])
def test_preview_off_distinguishes_native_recovery_from_legacy(tmp_path, native):
    from PySide6.QtWidgets import QLabel
    from qt_app.source_correction_dialog import SourceCorrectionPlanDialog
    from tools.history_source_visual import source_plan
    dialog = SourceCorrectionPlanDialog(source_plan(tmp_path, native=native))
    try:
        text = "\n".join(label.text() for label in dialog.findChildren(QLabel))
        assert ("Private saved-history recovery protects this exact correction" in text) is native
        assert ("creates no durable restore" in text) is not native
        assert dialog.before.toPlainText() == "blue eyes, solo"
        assert dialog.after.toPlainText() == "solo"
        assert dialog.apply_button.isEnabled()
    finally:
        dialog.close()


@pytest.mark.parametrize("status", ["held", "failed"])
def test_dataset_refreshes_after_possibly_partial_source_write(monkeypatch, capture_rig, status):
    from PySide6.QtWidgets import QDialog
    import qt_app.dataset_page as module
    from tools.history_source_visual import exclusion_page, source_plan, source_outcome
    image = capture_rig.images[0]
    page = exclusion_page(image)
    page.settings = capture_rig.settings
    page.settings.external_write_backup_mode = "off"
    refresh = Mock()
    page.refresh_requested = SimpleNamespace(emit=refresh)
    result = replace(source_outcome(image.parent, "txt_held"), status=status, source_path=image.with_suffix(".txt"))
    apply = Mock(return_value=result)
    def plan(_image, _value, *, write_decision):
        return replace(source_plan(image.parent), image=image, source_path=image.with_suffix(".txt"), write_decision=write_decision)
    monkeypatch.setattr(module, "SourceCorrectionService", lambda **kw:SimpleNamespace(plan_txt_tag_removal=plan, apply=apply))
    monkeypatch.setattr(module.DatasetPage, "_storage_scope_ready", lambda *a, **k:True)
    monkeypatch.setattr(module, "SourceCorrectionProtectionDialog", lambda *a, **k:SimpleNamespace(
        exec=lambda:QDialog.Accepted, action="continue", backup_enabled=False))
    monkeypatch.setattr(module, "SourceCorrectionPlanDialog", lambda *a, **k:SimpleNamespace(
        exec=lambda:QDialog.Accepted, action="apply", privacy_confirmation=None))
    monkeypatch.setattr(module, "SourceCorrectionResultDialog", lambda *a, **k:SimpleNamespace(exec=lambda:QDialog.Accepted, action=""))
    try:
        assert module.DatasetPage._open_source_correction_scope(page, {
            "image":str(image), "source_kind":"training_txt", "value_kind":"tag",
            "value":"blue eyes", "meaning":"source_only"})
        apply.assert_called_once()
        refresh.assert_called_once_with()
    finally:
        page.close()
