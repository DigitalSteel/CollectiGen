"""Focused presentation boundaries for the Resolution dialog workflows."""
from __future__ import annotations

import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QPoint


@pytest.fixture
def app(monkeypatch, qt_test_scope):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return qt_test_scope.app


def _settle(app, dialog):
    deadline = time.monotonic() + 5
    while dialog._task is not None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    assert dialog._task is None, dialog.status.text()


def test_settings_save_covers_policy_and_automation_drafts_from_either_pane(app, tmp_path):
    from PySide6.QtWidgets import QLabel
    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog

    jobs = BackgroundJobManager()
    settings_file = tmp_path / "resolution.json"
    dialog = ResolutionDialog(jobs, settings_file=settings_file)
    try:
        assert dialog.save_button.text() == dialog.auto_save.text() == "Save Resolution Settings"
        assert any("saves both preferred dimensions and automatic resizing settings"
                   in label.text() for label in dialog.findChildren(QLabel))
        dialog.lower_mp.setValue(2)
        dialog.automatic_upscale.setChecked(True)
        dialog.upscale_output_root.setText(str(tmp_path / "upscaled"))
        dialog.save_button.click()
        assert settings_file.is_file(), dialog.status.text()
        assert dialog.settings_value["policy"]["lower_mp"] == 2
        assert dialog.settings_value["automatic_upscale"] is True

        dialog.upper_mp.setValue(11)
        dialog.automatic_downscale.setChecked(True)
        dialog.downscale_output_root.setText(str(tmp_path / "downscaled"))
        assert dialog.command_controller.select_group("Automatic Resizing")
        dialog.auto_save.click()
        assert dialog.settings_value["policy"]["upper_mp"] == 11
        assert dialog.settings_value["automatic_downscale"] is True
        reopened = ResolutionDialog(jobs, settings_file=settings_file)
        try:
            assert reopened.lower_mp.value() == 2
            assert reopened.upper_mp.value() == 11
            assert reopened.automatic_upscale.isChecked()
            assert reopened.automatic_downscale.isChecked()
        finally:
            reopened.close()
    finally:
        dialog.close()
        jobs.shutdown()


def test_resolution_dialog_separates_inspection_from_resize_preview_and_keeps_draft(app, tmp_path):
    from core.background_jobs import BackgroundJobManager
    from core.resolution_policy import ResolutionState
    from qt_app.resolution_dialog import ResolutionDialog

    jobs = BackgroundJobManager()
    dialog = ResolutionDialog(jobs, [tmp_path / "synthetic.png"], settings_file=tmp_path / "policy.json")
    try:
        assert dialog.command_controller.bar._group == "Inspect Dimensions"
        assert dialog.inspection_text is not dialog.preview_text
        assert dialog.inspection_text.parentWidget() is not dialog.resize_preview_host
        assert dialog.continue_resize_button.isEnabled()
        assert dialog.continue_resize_button.parentWidget() is dialog
        assert not dialog.continue_resize_button.isHidden()
        dialog._task = object()
        dialog._update_actions()
        assert not dialog.continue_resize_button.isEnabled()
        dialog._continue_to_resize()
        assert dialog.command_controller.bar._group == "Inspect Dimensions"
        dialog._task = None
        dialog._update_actions()
        dialog.continue_resize_button.click()
        inspection = dialog
        dialog = inspection._resize_dialog
        assert dialog is not inspection
        assert dialog.paths == inspection.paths
        assert dialog.guard is inspection.guard
        assert dialog.inspection_guard is inspection.inspection_guard
        received = []
        inspection.ingest_requested.connect(received.extend)
        dialog.ingest_requested.emit([tmp_path / "verified.png"])
        assert received == [tmp_path / "verified.png"]
        assert inspection.command_controller.search_commands()[0].label == "Inspect Dimensions"
        assert len(inspection.command_controller.search_commands()) == 1
        assert dialog.command_controller.bar._group == "Resize Images"
        assert dialog.continue_resize_button.isHidden()
        assert not dialog.command_controller.select_group("Policy")
        assert not dialog.command_controller.select_group("Automatic Resizing")
        app.processEvents()
        assert dialog.execute_button.property("primary") is True
        assert dialog.execute_button.mapTo(dialog, QPoint(0, 0)).x() > dialog.width() / 2
        assert dialog._task is None
        assert dialog.plans == []
        assert dialog.model_control.isHidden()
        assert dialog.manual_target_control.isHidden()
        assert dialog.resize_advanced.isHidden()

        dialog.use_target.setChecked(True)
        dialog.manual_target.setValue(5.25)
        assert not dialog.manual_target_control.isHidden()
        dialog.method.setCurrentIndex(dialog.method.findData("esrgan"))
        dialog.model_path.setText("synthetic-upscaler.safetensors")
        assert not dialog.model_control.isHidden()
        dialog.method.setCurrentIndex(dialog.method.findData("lanczos"))
        assert dialog.model_control.isHidden()
        assert dialog.model_path.text() == "synthetic-upscaler.safetensors"
        dialog.resize_advanced_toggle.click()
        assert not dialog.resize_advanced.isHidden()
        dialog.reject()
        assert dialog._closed and not dialog.isVisible()
        inspection.continue_resize_button.click()
        assert not dialog._closed and dialog.isVisible()
        assert dialog.manual_target.value() == pytest.approx(5.25)
        dialog.preview_text.setPlainText("Resize preview remains separate.")
        inspection._show_records([SimpleNamespace(
            path=tmp_path / "synthetic.png", width=800, height=600,
            megapixels=.48, state=ResolutionState.BELOW_PREFERRED,
            error=None, resize_readiness_reason=None,
        )])
        assert "800 × 600" in inspection.inspection_text.toPlainText()
        assert dialog.preview_text.toPlainText() == "Resize preview remains separate."
        assert inspection.command_controller.bar._group == "Inspect Dimensions"
        assert not inspection.continue_resize_button.isHidden()

        dialog._show_plans(([], ["synthetic.png: no resize needed"]))
        assert dialog.command_controller.bar._group == "Resize Images"
        assert "no resize needed" in dialog.preview_text.toPlainText()
        assert "800 × 600" in inspection.inspection_text.toPlainText()
        assert dialog.use_target.isChecked()
        assert dialog.manual_target.value() == pytest.approx(5.25)
        assert dialog.model_path.text() == "synthetic-upscaler.safetensors"
        assert dialog._task is None
        assert dialog.plans == []

        dialog.close_button.click()
        assert not dialog.isVisible()
        inspection.continue_resize_button.click()
        assert inspection._resize_dialog is dialog
        assert dialog.isVisible()
        assert dialog.command_controller.select_group("Saved Versions")
        assert dialog.command_controller.select_group("Resize Images")
        assert dialog.use_target.isChecked()
        assert dialog.manual_target.value() == pytest.approx(5.25)
        assert dialog.model_control.isHidden()
        assert not dialog.resize_advanced.isHidden()
    finally:
        dialog.close()
        if dialog.parentWidget() is not None:
            dialog.parentWidget().close()
        jobs.shutdown()


def test_resize_creation_keeps_existing_execute_handler_and_guard(app, monkeypatch, tmp_path):
    from core.background_jobs import BackgroundJobManager
    import qt_app.resolution_dialog as resolution_dialog
    from qt_app.resolution_dialog import ResolutionDialog

    jobs = BackgroundJobManager()
    guard = Mock()
    def create_versions(plans, root, **kwargs):
        kwargs["guard"]()
        return [{"state": "verified", "output": "synthetic.png"}]

    execute = Mock(side_effect=create_versions)
    monkeypatch.setattr(resolution_dialog, "execute_resize_batch", execute)
    dialog = ResolutionDialog(
        jobs, [tmp_path / "synthetic.png"], settings_file=tmp_path / "policy.json",
        guard=guard, purpose="resize",
    )
    try:
        dialog.output_root.setText(str(tmp_path / "versions"))
        dialog.plans = [{"source": str(tmp_path / "synthetic.png")}]
        dialog.execute()
        _settle(app, dialog)
        assert execute.call_count == 1
        assert guard.call_args.args == (dialog.paths, str(tmp_path / "versions"))
        assert dialog.results == [{"state": "verified", "output": "synthetic.png"}]
        assert dialog.command_controller.bar._group == "Saved Versions"
    finally:
        dialog.close()
        jobs.shutdown()


def test_resolution_context_summary_tracks_scope_method_preview_results_and_busy(app, tmp_path):
    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog

    jobs = BackgroundJobManager()
    dialog = ResolutionDialog(jobs, [tmp_path / "synthetic.png"], settings_file=tmp_path / "policy.json")
    try:
        labels = dialog.context_summary.labels
        assert labels["using"].text() == "1 selected image"
        assert labels["model"].text() == "Not applicable — inspection reads dimensions only"
        assert labels["result"].text() == "Inspection is read-only; no version will be created"
        assert labels["next_step"].text() == "Inspect Dimensions"

        inspection = dialog
        inspection.continue_resize_button.click()
        dialog = inspection._resize_dialog
        labels = dialog.context_summary.labels
        assert labels["next_step"].text() == "Preview Resize"
        dialog.method.setCurrentIndex(dialog.method.findData("esrgan"))
        assert "choose a local Safetensors model" in labels["model"].text()
        assert "needs an explicitly selected local model" in labels["readiness"].text()
        dialog.model_path.setText(str(tmp_path / "upscaler.safetensors"))
        assert labels["model"].text().endswith("upscaler.safetensors")

        dialog.plans = [{"source": str(tmp_path / "synthetic.png")}]
        dialog._update_actions()
        assert labels["result"].text().startswith("1 previewed new derivative at ")
        assert labels["result"].text().endswith("originals stay unchanged")
        dialog._show_results([{"state": "verified", "output": str(tmp_path / "version.png")}])
        assert labels["result"].text().startswith("1 verified version; exact paths are in Saved Versions")
        assert dialog.output_root.text() not in labels["result"].text()
        assert "normal Ingest receives them unreviewed" in labels["result"].text()
        assert labels["next_step"].text() == "Add verified results through Ingest"

        dialog._task = object()
        dialog._update_actions()
        assert labels["readiness"].text() == "Working; controls are temporarily locked"
        dialog._task = None
    finally:
        dialog.close()
        if dialog.parentWidget() is not None:
            dialog.parentWidget().close()
        jobs.shutdown()


def test_inspection_reuses_filter_cache_and_refreshes_changed_source(app, tmp_path, monkeypatch):
    from PIL import Image
    from core.background_jobs import BackgroundJobManager
    from core.resolution_policy import DimensionCache, ResolutionInspector
    import qt_app.resolution_dialog as module

    monkeypatch.setattr(module, "CACHE_DIR", tmp_path)
    source = tmp_path / "synthetic.png"
    Image.new("RGB", (40, 20), "red").save(source)
    with DimensionCache(tmp_path / "resolution.sqlite3") as cache:
        ResolutionInspector(cache=cache).inspect([source])
    original_decode = ResolutionInspector._decode
    decoded = []
    def decode(inspector, path):
        decoded.append(path)
        return original_decode(inspector, path)
    monkeypatch.setattr(ResolutionInspector, "_decode", decode)
    jobs = BackgroundJobManager()
    dialog = module.ResolutionDialog(jobs, [source], settings_file=tmp_path / "policy.json")
    try:
        dialog.inspect()
        assert "Loading dimensions" in dialog.inspection_text.toPlainText()
        assert dialog.cancel_button.isEnabled()
        assert not dialog.inspect_button.isEnabled()
        _settle(app, dialog)
        assert not decoded
        assert "40 × 20" in dialog.inspection_text.toPlainText()
        assert "Reused 1 unchanged results" in dialog.status.text()
        assert "Inspection complete" in dialog.context_summary.labels["readiness"].text()
        assert dialog.inspect_button.text() == "Refresh Dimensions"
        dialog.continue_resize_button.click()
        assert dialog._resize_dialog.command_controller.bar._group == "Resize Images"
        assert dialog._task is None
        assert not dialog.plans
        dialog._resize_dialog.close()
        Image.new("RGB", (80, 30), "blue").save(source)
        dialog.inspect_button.click()
        _settle(app, dialog)
        assert decoded == [source]
        assert "80 × 30" in dialog.inspection_text.toPlainText()
    finally:
        dialog.close()
        jobs.shutdown()


def test_inspection_failure_is_visible_and_retry_recovers(app, tmp_path, monkeypatch):
    from PIL import Image
    from core.background_jobs import BackgroundJobManager
    import qt_app.resolution_dialog as module

    monkeypatch.setattr(module, "CACHE_DIR", tmp_path)
    source = tmp_path / "synthetic.png"
    Image.new("RGB", (40, 20)).save(source)
    guard = Mock(side_effect=ValueError("Synthetic access unavailable"))
    jobs = BackgroundJobManager()
    dialog = module.ResolutionDialog(jobs, [source], settings_file=tmp_path / "policy.json", inspection_guard=guard)
    try:
        dialog.inspect()
        _settle(app, dialog)
        assert "Synthetic access unavailable" in dialog.inspection_text.toPlainText()
        assert dialog.context_summary.labels["readiness"].text() == "Inspection did not complete"
        assert dialog.inspect_button.text() == "Retry Inspection"
        assert dialog.inspect_button.isEnabled()
        guard.side_effect = None
        dialog.inspect_button.click()
        _settle(app, dialog)
        assert "40 × 20" in dialog.inspection_text.toPlainText()
    finally:
        dialog.close()
        jobs.shutdown()


def test_open_review_loads_dimensions_while_blur_still_blocks_resize(app, tmp_path, monkeypatch):
    from PIL import Image
    from PySide6.QtWidgets import QWidget
    from core.background_jobs import BackgroundJobManager
    import core.model_selection as selection
    import qt_app.gallery as gallery
    import qt_app.resolution_dialog as module

    monkeypatch.setattr(module, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(selection, "protected_model_roots", lambda _settings: ())
    safety = SimpleNamespace(should_blur=Mock(return_value=True))
    monkeypatch.setattr(gallery, "content_safety_policy", lambda: safety)
    source = tmp_path / "synthetic.png"
    Image.new("RGB", (40, 20)).save(source)
    profile = SimpleNamespace(role="network_shared", root=str(tmp_path))
    registry = SimpleNamespace(profile_for_path=lambda _path: profile, profiles=(profile,))
    jobs = BackgroundJobManager()
    host = QWidget()
    host.state = SimpleNamespace(jobs=jobs, settings=SimpleNamespace(library_registry=lambda: registry))
    dialog = module.open_resolution_workspace(host, paths=[source])
    dialog.output_root.setText(str(tmp_path.parent / "synthetic-protected-versions"))
    try:
        _settle(app, dialog)
        assert "40 × 20" in dialog.inspection_text.toPlainText()
        safety.should_blur.assert_not_called()
        dialog.preview()
        assert not dialog.plans
        assert "content-safety access" in dialog.status.text()
        safety.should_blur.assert_called()
        profile.role = "local_only"
        dialog.inspect()
        _settle(app, dialog)
        assert "unavailable for Local Only images" in dialog.inspection_text.toPlainText()
        assert dialog._inspection_state == "failed"
        registry.profile_for_path = lambda _path: None
        with pytest.raises(ValueError, match="outside the configured Ingest"):
            module._guard(host, [source], dimensions_only=True)
    finally:
        dialog.close()
        host.close()
        jobs.shutdown()


def test_configured_ingest_inspection_resize_and_changed_access(app, tmp_path, monkeypatch):
    from pathlib import Path
    from PIL import Image
    from PySide6.QtWidgets import QWidget
    from core.background_jobs import BackgroundJobManager
    from core.library_profiles import LibraryProfileRegistry
    import core.model_selection as selection
    import qt_app.gallery as gallery
    import qt_app.resolution_dialog as module

    monkeypatch.setattr(module, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(selection, "protected_model_roots", lambda _settings: ())
    safety = SimpleNamespace(should_blur=Mock(return_value=False))
    monkeypatch.setattr(gallery, "content_safety_policy", lambda: safety)
    incoming = tmp_path / "incoming"
    incoming.mkdir()
    source = incoming / "synthetic.png"
    Image.new("RGBA", (40, 20), "red").save(source)
    original = source.read_bytes()
    registry = LibraryProfileRegistry()
    settings = SimpleNamespace(ingest_directory=str(incoming), library_registry=lambda: registry)
    jobs = BackgroundJobManager()
    host = QWidget()
    host.state = SimpleNamespace(jobs=jobs, settings=settings)
    inspection = module.open_resolution_workspace(host, paths=[source])
    try:
        _settle(app, inspection)
        assert "40 × 20" in inspection.inspection_text.toPlainText()
        safety.should_blur.assert_not_called()
        inspection.continue_resize_button.click()
        dialog = getattr(inspection, "_resize_dialog", None) or inspection
        dialog.output_root.setText(str(tmp_path / "versions"))
        dialog.use_target.setChecked(True)
        dialog.manual_target.setValue(.0032)
        import core.training_source_io as source_io
        with monkeypatch.context() as unavailable:
            unavailable.setattr(source_io, "_redirected", Mock(side_effect=PermissionError("Synthetic storage is unavailable")))
            dialog.preview()
            assert not dialog.plans and "Synthetic storage is unavailable" in dialog.status.text()
        safety.should_blur.return_value = True
        dialog.preview()
        assert not dialog.plans and "content-safety access" in dialog.status.text()
        safety.should_blur.return_value = False
        dialog.preview(); _settle(app, dialog)
        assert len(dialog.plans) == 1, dialog.status.text()
        assert "80 × 40" in dialog.preview_text.toPlainText()
        settings.ingest_directory = str(tmp_path / "changed-incoming")
        dialog.execute(); _settle(app, dialog)
        assert not any(row["state"] == "verified" for row in dialog.results)
        assert "outside the configured Ingest" in dialog.status.text() or any(
            "outside the configured Ingest" in row.get("error", "") for row in dialog.results)
        settings.ingest_directory = str(incoming)
        dialog.preview(); _settle(app, dialog)
        dialog.execute(); _settle(app, dialog)
        assert dialog.results[0]["state"] == "verified", dialog.status.text()
        with Image.open(dialog.results[0]["output"]) as resized:
            assert resized.size == (80, 40)
        assert source.read_bytes() == original
        received = []
        inspection.ingest_requested.connect(received.extend)
        dialog.ingest()
        assert [version.output for version in received] == [Path(dialog.results[0]["output"])]
        assert all(version.verify() for version in received)
    finally:
        inspection.close(); host.close(); jobs.shutdown()


@pytest.mark.parametrize("configured", ["", ".", "relative/incoming", "sibling", "parent_escape"])
def test_ingest_access_does_not_authorize_unknown_paths(tmp_path, configured):
    from core.library_profiles import LibraryProfileRegistry
    from core.resolution_workflow import validate_resolution_access
    source = tmp_path / "incoming" / "synthetic.png"
    if configured == "sibling":
        configured = str(tmp_path / "in")
    elif configured == "parent_escape":
        configured = str(tmp_path / "incoming")
        source = tmp_path / "incoming" / ".." / "elsewhere" / "synthetic.png"
    with pytest.raises(ValueError, match="outside the configured Ingest"):
        validate_resolution_access(LibraryProfileRegistry(), [source], ingest_directory=configured)


def test_ingest_access_preserves_private_and_output_boundaries(tmp_path, monkeypatch):
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry
    from core.resolution_workflow import validate_resolution_access
    import core.training_source_io as source_io
    incoming = tmp_path / "incoming"
    private = incoming / "private"
    registry = LibraryProfileRegistry([
        LibraryProfile(stable_id="private", name="Synthetic private", root=str(private), role="local_only"),
        LibraryProfile(stable_id="shared", name="Synthetic shared", root=str(tmp_path / "shared"), role="network_shared"),
    ])
    with pytest.raises(ValueError, match="unavailable for Local Only"):
        validate_resolution_access(registry, [private / "synthetic.png"], ingest_directory=str(incoming))
    source = incoming / "synthetic.png"
    validate_resolution_access(registry, [source], ingest_directory=str(incoming))
    validate_resolution_access(registry, [tmp_path / "shared" / "synthetic.png"])
    for destination in (incoming, incoming / "versions", tmp_path, tmp_path / "shared" / "versions"):
        with pytest.raises(ValueError, match="separate from Ingest"):
            validate_resolution_access(registry, [source], ingest_directory=str(incoming), output_root=destination)
    validate_resolution_access(registry, [source], ingest_directory=str(incoming), output_root=tmp_path / "versions")
    # Exercise the production ancestor walk with a synthetic Windows reparse decision.
    monkeypatch.setattr(source_io, "_redirected", lambda path: path == incoming)
    with pytest.raises(RuntimeError, match="redirected source path"):
        validate_resolution_access(registry, [source], ingest_directory=str(incoming))


def test_cancel_dimension_load_exposes_retry_without_publishing_partial_results(app, tmp_path, monkeypatch):
    from threading import Event
    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog

    release = Event()
    jobs = BackgroundJobManager()
    dialog = ResolutionDialog(jobs, [tmp_path / "synthetic.png"], settings_file=tmp_path / "policy.json")
    def records(_policy, job, **_kwargs):
        assert release.wait(5), "Test did not release worker"
        job.checkpoint()
        return []
    monkeypatch.setattr(dialog, "_records", records)
    try:
        dialog.inspect()
        dialog.cancel_button.click()
        release.set()
        _settle(app, dialog)
        assert "Cancelled" in dialog.inspection_text.toPlainText()
        assert dialog._inspection_state == "failed"
        assert dialog.inspect_button.text() == "Retry Inspection"
        assert not dialog.results and not dialog.plans
    finally:
        release.set()
        dialog.close()
        jobs.shutdown()


def test_three_resize_choices_preserve_model_and_route_generative_draft_without_execution(app, tmp_path, monkeypatch):
    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog
    jobs = BackgroundJobManager()
    dialog = ResolutionDialog(jobs, [tmp_path / "source.png"], purpose="resize", settings_file=tmp_path / "policy.json")
    try:
        requested = []
        dialog.generative_requested.connect(requested.append)
        dialog.model_path.setText(str(tmp_path / "upscaler.safetensors"))
        dialog.resize_method_buttons["esrgan"].click()
        assert dialog.method.currentData() == "esrgan"
        assert not dialog.model_control.isHidden()
        dialog.plans = [{"source": "previous-plan"}]
        dialog.resize_method_buttons["generative"].click()
        assert dialog.plans == []
        assert not dialog.preview_button.isEnabled()
        assert not dialog.execute_button.isEnabled()
        assert dialog.continue_generate_button.isEnabled()
        assert not dialog.generative_guidance.isHidden()
        monkeypatch.setattr(dialog, "_run", lambda *a, **kw: pytest.fail("Generative handoff must not execute Resize work"))
        dialog.preview()
        dialog.execute()
        assert "Continue in Generate" in dialog.status.text()
        dialog.continue_generate_button.click()
        assert requested == [tmp_path / "source.png"]
        assert dialog._generation_handoff_pending
        assert not dialog.continue_generate_button.isEnabled()
        dialog.resize_method_buttons["lanczos"].click()
        assert dialog.preview_button.isEnabled()
        assert dialog.model_control.isHidden()
        dialog.resize_method_buttons["esrgan"].click()
        assert dialog.model_path.text() == str(tmp_path / "upscaler.safetensors")
    finally:
        dialog.close(); jobs.shutdown()


def test_generative_handoff_requires_one_image_and_keeps_batch_unchanged(app, tmp_path):
    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog
    jobs = BackgroundJobManager()
    dialog = ResolutionDialog(jobs, [tmp_path / "first.png", tmp_path / "second.png"],
                              purpose="resize", settings_file=tmp_path / "policy.json")
    try:
        requested = []
        dialog.generative_requested.connect(requested.append)
        dialog.resize_method_buttons["generative"].click()
        assert not dialog.continue_generate_button.isEnabled()
        assert "Choose one image" in dialog.generative_guidance.text()
        dialog._continue_to_generate()
        assert "Choose one image" in dialog.status.text()
        assert not requested and not dialog.plans and not dialog.results
    finally:
        dialog.close(); jobs.shutdown()


def test_upscaler_readiness_is_explicit_read_only_and_rejects_protected_paths(app, tmp_path, monkeypatch):
    from core.background_jobs import BackgroundJobManager
    import core.resolution_ai as ai
    from qt_app.resolution_dialog import ResolutionDialog
    jobs = BackgroundJobManager()
    model = tmp_path / "synthetic.safetensors"
    model.write_text("synthetic model fixture", encoding="utf-8")
    check = Mock(return_value={"device": "cpu", "runtime": {"ready": True, "error": ""}})
    monkeypatch.setattr(ai, "inspect_ai_model", check)
    dialog = ResolutionDialog(jobs, [tmp_path / "source.png"], purpose="resize",
        settings_file=tmp_path / "policy.json", protected_model_roots=(tmp_path / "protected",))
    try:
        dialog.resize_method_buttons["esrgan"].click()
        assert not dialog.model_check.isEnabled()
        dialog.model_path.setText(str(model))
        check.assert_not_called()
        dialog.model_check.click(); _settle(app, dialog)
        assert check.call_count == 1
        assert "CPU runtime available" in dialog.model_status.text()
        assert not dialog.plans and not dialog.results
        dialog.model_path.setText(str(tmp_path / "protected" / "private.safetensors"))
        assert "not been checked" in dialog.model_status.text()
        dialog.model_check.click(); _settle(app, dialog)
        assert check.call_count == 1
        assert "protected backups" in dialog.model_status.text()
        dialog.model_path.setText(str(model))
        check.return_value = {"device": "unavailable", "runtime": {"ready": False, "error": "Synthetic runtime unavailable"}}
        dialog.model_check.click(); _settle(app, dialog)
        assert "runtime unavailable" in dialog.model_status.text()
        check.side_effect = ValueError("Unsupported model architecture")
        dialog.model_check.click(); _settle(app, dialog)
        assert "Unsupported model architecture" in dialog.model_status.text()
    finally:
        dialog.close(); jobs.shutdown()


def test_get_upscalers_reuses_catalog_with_registry_and_protected_roots(app, tmp_path, monkeypatch):
    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog
    import qt_app.resolution_models_dialog as workspace
    calls = []
    class Manager:
        def __init__(self, registry, jobs, **kwargs):
            calls.append((registry, kwargs, self))
        def exec(self): return 0
    monkeypatch.setattr(workspace, "UpscalerModelsDialog", Manager)
    jobs = BackgroundJobManager()
    registry = object()
    dialog = ResolutionDialog(jobs, purpose="resize", settings_file=tmp_path / "policy.json",
        model_registry=registry, protected_model_roots=(tmp_path / "protected",))
    try:
        dialog.model_manage.click()
        assert calls[0][0] is registry
        assert calls[0][1]["protected_roots"] == (tmp_path / "protected",)
        assert not dialog.model_path.text()
    finally:
        dialog.close(); jobs.shutdown()
