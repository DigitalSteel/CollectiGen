from __future__ import annotations

from dataclasses import replace
import json
import pytest

from core.model_workflow_guidance import (
    GenerationAdapterAvailability, GenerationConfigurationRecommendation, GuidanceRequest,
    MachineCapabilityProfile, ModelWorkflowGuidanceService,
)


MODEL_ID = "sha256:" + "a" * 64
ADAPTER = ("collectigen.sd-scripts-sdxl-lora-preview", 2)
GENERATION_ADAPTER = GenerationAdapterAvailability(
    "collectigen.swarmui.t2i.v1", 1, "synthetic-runtime-v1", "f" * 64,
)


def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def machine():
    return MachineCapabilityProfile(
        cpu_threads=16, ram_gib=64, gpu_name="Synthetic GPU", gpu_backend="cuda",
        gpu_vram_gib=24, free_storage_gib=200, evidence="detected",
        current_fingerprint="fixture",
    )


def registry():
    return {"schema_version": 1, "resources": {MODEL_ID: {
        "identity": {"resource_id": MODEL_ID}, "locations": [], "lineage": [],
        "declarations": [{"role": "checkpoint", "family": "SDXL"}],
    }}}


def test_generation_resource_review_reuses_only_unambiguous_selected_main_location(monkeypatch):
    from unittest.mock import Mock
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    import qt_app.model_companion_workflow as companion_workflow

    qt=app(monkeypatch)
    path="C:/synthetic/main.safetensors"
    snapshot=registry()
    snapshot["resources"][MODEL_ID]["locations"]=[{"path":path}]
    opened=[]
    monkeypatch.setattr(
        companion_workflow,"open_companion_review",
        lambda *_args,**kwargs: opened.append(kwargs["initial_request"]) or Mock(),
    )
    dialog=ModelWorkflowGuidanceDialog(
        ModelWorkflowGuidanceService(),machine(),registry_snapshot=snapshot,
        registry=Mock(),jobs=Mock(),workflow_kind="generation",
        allow_workflow_switch=False,main_model_path=path,
    )
    try:
        dialog.base_model_id.setText(MODEL_ID)
        dialog._open_required_resources(); qt.processEvents()
        assert len(opened[-1].choices)==1
        assert opened[-1].choices[0].slot=="main"
        assert opened[-1].choices[0].path==path

        snapshot["resources"][MODEL_ID]["declarations"].append(
            {"role":"checkpoint","family":"Anima"},
        )
        dialog._open_required_resources(); qt.processEvents()
        assert opened[-1].choices==()

        snapshot["resources"][MODEL_ID]["declarations"].pop()
        dialog.main_model_path="C:/synthetic/other.safetensors"
        dialog._open_required_resources(); qt.processEvents()
        assert opened[-1].choices==()
    finally:
        dialog.close(); qt.processEvents()


def test_novice_builds_explainable_plan_then_edits_and_restores_expert_setting(monkeypatch):
    qt = app(monkeypatch)
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    dialog = ModelWorkflowGuidanceDialog(
        ModelWorkflowGuidanceService(), machine(), registry_snapshot=registry(),
        verified_resource_ids=(MODEL_ID,), available_adapters=(ADAPTER,), image_count=12,
    )
    try:
        dialog.show(); qt.processEvents()
        assert not dialog.preview_button.isEnabled()
        dialog.goal.setText("Teach this character across different outfits and settings")
        dialog.base_model_id.setText(MODEL_ID)
        dialog.build_preview(); qt.processEvents()
        assert dialog.use_button.isEnabled()
        assert "Known in offline catalog" in dialog.catalog_state.text()
        assert dialog.adapter_state.text() == "Tested Adapter"
        assert dialog.machine_state.text() == "Ready After Preflight"
        assert "same confirmed Image Knowledge" in dialog.dataset_preview.toPlainText()
        baseline = dialog.configuration()
        dialog.batch_size.setValue(3); qt.processEvents()
        assert not dialog.use_button.isEnabled()
        assert "Record why" in dialog.expert_status.text()
        dialog.override_reason.setPlainText("Use the measured headroom from a separate reviewed run.")
        qt.processEvents()
        assert dialog.use_button.isEnabled()
        assert dialog.configuration().batch_size == 3
        dialog.restore_recommendation(); qt.processEvents()
        assert dialog.configuration().batch_size == baseline.batch_size
        assert dialog.configuration().override_reason == ""
        assert "recommended baseline" in dialog.expert_status.text()
        dialog._accept_plan()
        assert dialog.selected_configuration() == dialog.configuration()
        assert dialog.selected_profile().profile_id == "collectigen.sdxl.tags-only"
    finally:
        dialog.close(); qt.processEvents()


def test_training_guidance_label_respects_known_anima_workload_bound(monkeypatch):
    qt=app(monkeypatch)
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    service=ModelWorkflowGuidanceService()
    dialog=ModelWorkflowGuidanceDialog(service,machine(),image_count=16001)
    try:
        target=next(row for row in service.targets() if row["family"].casefold()=="anima")
        dialog.target.setCurrentIndex(dialog.target.findData(target["id"]))
        dialog.goal.setText("Review this large synthetic Anima collection")
        dialog.build_preview(); qt.processEvents()
        assert dialog.plan.planned_image_upper_bound==16001
        assert not dialog.plan.can_run
        assert dialog.use_button.text()=="Use for External Training"
        assert dialog.configuration().batch_size==1
        assert dialog.configuration().gradient_accumulation==8
    finally:
        dialog.close(); qt.processEvents()


def test_dialog_previews_and_explicitly_applies_validated_public_knowledge_file(monkeypatch, tmp_path):
    qt = app(monkeypatch)
    from core.model_workflow_guidance import BASELINE_PATH
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    local = tmp_path / "model-knowledge.json"
    incoming = tmp_path / "update.json"
    payload = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    payload["records"][0]["user_notes"] = "Keep this local note."
    payload["records"][0]["future_field"] = {"keep": True}
    local.write_text(json.dumps(payload), encoding="utf-8")
    updated = json.loads(json.dumps(payload))
    updated["catalog_version"] = 2; updated["as_of"] = "2026-09-15"
    updated["records"][0].pop("user_notes"); updated["records"][0].pop("future_field")
    updated["records"][0]["sources"][0]["checked_on"] = "2026-09-15"
    updated["records"][0]["summary"] = "Updated public evidence."
    incoming.write_text(json.dumps(updated), encoding="utf-8")
    service = ModelWorkflowGuidanceService(local)
    dialog = ModelWorkflowGuidanceDialog(service, machine())
    try:
        dialog.preview_update_path(str(incoming)); qt.processEvents()
        assert dialog.apply_update_button.isEnabled()
        assert "User notes" in dialog.update_status.text()
        dialog._apply_update_file(); qt.processEvents()
        saved = json.loads(local.read_text(encoding="utf-8"))
        assert saved["catalog_version"] == 2
        assert saved["records"][0]["user_notes"] == "Keep this local note."
        assert saved["records"][0]["future_field"] == {"keep": True}
        assert not dialog.apply_update_button.isEnabled()
        assert "Applied and read back" in dialog.update_status.text()
    finally:
        dialog.close(); qt.processEvents()


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("phase", ["before", "finalize"])
def test_dialog_interrupted_update_reconciles_refreshes_and_retains_expert_controls(monkeypatch, tmp_path, existing, phase):
    import core.model_workflow_guidance as module
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    from tests.test_model_workflow_guidance import recovery_fixture
    qt = app(monkeypatch)
    service, source, payload = recovery_fixture(tmp_path, existing=existing)
    dialog = ModelWorkflowGuidanceDialog(service, machine(), registry_snapshot=registry(),
        verified_resource_ids=(MODEL_ID,), available_adapters=(ADAPTER,), image_count=12)
    try:
        dialog.show(); qt.processEvents()
        dialog.goal.setText("Retain exact training choices after a knowledge update")
        dialog.base_model_id.setText(MODEL_ID); dialog.build_preview()
        selected = dialog.target.currentData()
        dialog.batch_size.setValue(3); dialog.override_reason.setPlainText("Reviewed expert choice")
        dialog.preview_update_path(str(source))
        atomic = module.atomic_verified_bytes
        def interrupted(path, data, *, label):
            failing = "Model-workflow knowledge update" if phase == "before" else "Model-workflow recovery receipt finalize"
            if label == failing: raise OSError("Synthetic update interruption")
            return atomic(path, data, label=label)
        with monkeypatch.context() as patch:
            patch.setattr(module, "atomic_verified_bytes", interrupted)
            dialog.apply_update_button.click(); qt.processEvents()
        assert "outcome needs review" in dialog.update_status.text()
        assert dialog.plan is None and not dialog.use_button.isEnabled() and not dialog.preview_button.isEnabled()
        assert dialog.current_configuration.batch_size == 3
        assert dialog.current_configuration.override_reason == "Reviewed expert choice"
        dialog.tabs.setCurrentIndex(next(i for i in range(dialog.tabs.count()) if "Sources" in dialog.tabs.tabText(i)))
        assert dialog.recover_update_button.isVisible()
        dialog.recover_update_button.click(); qt.processEvents()
        assert not dialog._knowledge_recovery_pending and dialog.plan is None
        assert dialog.target.currentData() == selected and not dialog.use_button.isEnabled()
        assert (dialog.target.findData("synthetic/recovery-target") >= 0) is (phase == "finalize")
        assert ("was applied" if phase == "finalize" else "was not applied") in dialog.update_status.text()
        assert "fresh preview" in dialog.update_status.text()
        dialog.build_preview(); qt.processEvents()
        assert dialog.configuration().batch_size == 3 and dialog.configuration().override_reason == "Reviewed expert choice"
        assert dialog.use_button.isEnabled()
        if phase == "finalize": assert f"v{payload['catalog_version']}" in dialog.evidence_text.toPlainText()
    finally:
        dialog.close(); qt.processEvents()


def test_reopened_guidance_holds_pending_receipt_and_unknown_current_state(monkeypatch, tmp_path):
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    from tests.test_model_workflow_guidance import recovery_fixture, interrupt_update
    qt = app(monkeypatch)
    service, source, _ = recovery_fixture(tmp_path)
    receipt = interrupt_update(service, source, monkeypatch, "finalize")
    payload = json.loads(service.update_path.read_text(encoding="utf-8")); payload["future_note"] = "Newer state"
    service.update_path.write_text(json.dumps(payload), encoding="utf-8")
    before, retained_receipt = service.update_path.read_bytes(), receipt.read_bytes()
    reopened = ModelWorkflowGuidanceService(service.baseline_path, update_path=service.update_path)
    dialog = ModelWorkflowGuidanceDialog(reopened, machine())
    try:
        dialog.show(); dialog.goal.setText("Review a plan"); qt.processEvents()
        assert dialog._knowledge_recovery_pending and not dialog.preview_button.isEnabled()
        assert "Sources" in dialog.tabs.tabText(dialog.tabs.currentIndex())
        dialog._recover_update()
        assert dialog._knowledge_recovery_pending and "Nothing was overwritten" in dialog.update_status.text()
        dialog.build_preview(); assert dialog.plan is None and not dialog.use_button.isEnabled()
        assert service.update_path.read_bytes() == before and receipt.read_bytes() == retained_receipt
    finally:
        dialog.close(); qt.processEvents()


def test_reload_saved_knowledge_invalidates_existing_plan_but_keeps_draft(monkeypatch, tmp_path):
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    from tests.test_model_workflow_guidance import recovery_fixture
    qt = app(monkeypatch)
    service, source, payload = recovery_fixture(tmp_path, existing=True)
    dialog = ModelWorkflowGuidanceDialog(service, machine(), registry_snapshot=registry(),
        verified_resource_ids=(MODEL_ID,), available_adapters=(ADAPTER,), image_count=12)
    try:
        dialog.goal.setText("Preserve reviewed values"); dialog.base_model_id.setText(MODEL_ID); dialog.build_preview()
        dialog.batch_size.setValue(3); dialog.override_reason.setPlainText("Keep this change")
        service.update_path.write_bytes(source.read_bytes())
        dialog._accept_plan()
        assert dialog.plan is None and dialog._knowledge_recovery_pending and dialog.selected_configuration() is None
        dialog._recover_update()
        assert dialog.plan is None and not dialog.use_button.isEnabled()
        assert service.catalog["catalog_version"] == payload["catalog_version"]
        assert dialog.target.findData("synthetic/recovery-target") >= 0
        dialog.build_preview()
        assert dialog.configuration().batch_size == 3 and dialog.configuration().override_reason == "Keep this change"
    finally:
        dialog.close(); qt.processEvents()


def test_dialog_shows_actionable_prerequisites_and_never_offers_video_launch(monkeypatch):
    qt = app(monkeypatch)
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    dialog = ModelWorkflowGuidanceDialog(ModelWorkflowGuidanceService(), machine())
    try:
        dialog.goal_kind.setCurrentIndex(dialog.goal_kind.findData("video"))
        dialog.goal.setText("Create a five second clip")
        dialog.build_preview(); qt.processEvents()
        assert dialog.catalog_state.text().startswith("Known in offline catalog")
        assert dialog.issues.topLevelItem(0).text(2).startswith("Use this evidence")
        assert "VID-01" in dialog.dataset_preview.toPlainText()
        assert not dialog.use_button.isEnabled()
        assert not any(button.text().casefold().startswith("launch") for button in dialog.findChildren(type(dialog.use_button)))
    finally:
        dialog.close(); qt.processEvents()


def test_dialog_preserves_existing_expert_configuration_across_same_target_refresh(monkeypatch):
    qt = app(monkeypatch)
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    service = ModelWorkflowGuidanceService()
    original = service.recommend(
        GuidanceRequest("Teach a character", "character", "stabilityai/sdxl-base-1.0", base_model_id=MODEL_ID), machine(),
    ).configuration
    edited = replace(original, batch_size=3, override_reason="Keep this reviewed expert choice.")
    dialog = ModelWorkflowGuidanceDialog(
        service, machine(), current_configuration=edited, registry_snapshot=registry(),
        verified_resource_ids=(MODEL_ID,), available_adapters=(ADAPTER,),
    )
    try:
        dialog.goal.setText("Teach a character")
        dialog.build_preview(); qt.processEvents()
        assert dialog.configuration().batch_size == 3
        assert dialog.configuration().override_reason == "Keep this reviewed expert choice."
        dialog.restore_recommendation(); qt.processEvents()
        assert dialog.configuration().batch_size == 4
        assert dialog.configuration().override_reason == ""
    finally:
        dialog.close(); qt.processEvents()


def test_locked_generation_preview_returns_only_explicitly_accepted_request_changes(monkeypatch):
    qt = app(monkeypatch)
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    current = GenerationConfigurationRecommendation.from_request(
        width=896, height=1152, steps=28, cfg_scale=None, sampler="", scheduler="",
    )
    dialog = ModelWorkflowGuidanceDialog(
        ModelWorkflowGuidanceService(), machine(), registry_snapshot=registry(),
        verified_resource_ids=(MODEL_ID,),
        available_generation_adapters=(GENERATION_ADAPTER,),
        current_generation_configuration=current,
        workflow_kind="generation", allow_workflow_switch=False,
    )
    try:
        dialog.show(); qt.processEvents()
        assert dialog.workflow.currentData() == "generation"
        assert not dialog.workflow.isEnabled()
        dialog.goal.setText("Create a reviewed synthetic studio portrait")
        dialog.base_model_id.setText(MODEL_ID)
        dialog.build_preview(); qt.processEvents()
        assert dialog.use_button.isEnabled()
        assert dialog.use_button.text() == "Use Generation Recommendation"
        assert "deliberate request revision" in dialog.generation_preview.toPlainText()
        assert "does not change captions" in dialog.dataset_preview.toPlainText()
        assert "read-only in this guidance preview" in dialog.expert_intro.text()
        assert "existing Generation Request" in dialog.expert_intro.text()
        assert "does not prepare or run" in dialog.expert_status.text()
        assert dialog.selected_generation_configuration() is None
        dialog._accept_plan()
        selected = dialog.selected_generation_configuration()
        assert selected is not None
        assert selected.request_changes() == {
            "width": 896, "height": 1152, "steps": 28,
            "cfg_scale": None, "sampler": "", "scheduler": "",
        }
        assert dialog.selected_configuration() is None
    finally:
        dialog.close(); qt.processEvents()


def _generation_restore_dialog(monkeypatch):
    qt = app(monkeypatch)
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    current = GenerationConfigurationRecommendation.from_request(
        width=896, height=1152, steps=28, cfg_scale=None, sampler="", scheduler="")
    dialog = ModelWorkflowGuidanceDialog(ModelWorkflowGuidanceService(), machine(),
        registry_snapshot=registry(), verified_resource_ids=(MODEL_ID,),
        available_generation_adapters=(GENERATION_ADAPTER,), current_generation_configuration=current,
        workflow_kind="generation", allow_workflow_switch=False)
    dialog.show(); dialog.goal.setText("Review a synthetic SDXL portrait")
    dialog.base_model_id.setText(MODEL_ID)
    dialog.preview_button.click(); qt.processEvents()
    return qt, dialog, current


@pytest.mark.parametrize("accept", [False, True])
def test_generation_restore_reviews_pending_baseline_without_mutating_current_request(monkeypatch, accept):
    qt, dialog, current = _generation_restore_dialog(monkeypatch)
    try:
        assert dialog.restore_button.isEnabled()
        assert not dialog.resolution.isEnabled()  # Editing stays in Generation Request.
        text = dialog.generation_preview.toPlainText()
        for label in ("Width", "Height", "Steps", "CFG scale", "Sampler", "Scheduler"):
            assert f"{label}: current " in text
        assert "Width: current 896" in text and "pending 896" in text
        assert "Keep current (not specified)" in text
        assert dialog.plan.generation_configuration.request_changes() == current.request_changes()
        recommended = dialog.plan.recommended_generation_configuration
        assert recommended.request_changes() != current.request_changes()
        dialog.restore_button.click(); qt.processEvents()
        assert dialog.plan.generation_configuration == dialog.plan.recommended_generation_configuration == recommended
        assert dialog.current_generation_configuration == current
        assert dialog.selected_generation_configuration() is None
        assert "pending only" in dialog.generation_preview.toPlainText()
        assert f"Width: current 896 | recommended {recommended.width} | pending {recommended.width}" in dialog.generation_preview.toPlainText()
        dialog.preview_button.click(); qt.processEvents()
        assert dialog.plan.generation_configuration == recommended  # Review does not reintroduce overrides.
        if accept:
            dialog.use_button.click(); qt.processEvents()
            assert dialog.selected_generation_configuration() == recommended
        else:
            from PySide6.QtWidgets import QDialogButtonBox
            dialog.buttons.button(QDialogButtonBox.Cancel).click(); qt.processEvents()
            assert dialog.selected_generation_configuration() is None
        assert dialog.current_generation_configuration == current
    finally:
        dialog.close(); qt.processEvents()


def test_generation_restore_target_change_invalidates_pending_baseline(monkeypatch):
    qt, dialog, current = _generation_restore_dialog(monkeypatch)
    try:
        target = dialog.target.currentData()
        dialog.restore_button.click(); qt.processEvents()
        assert dialog._generation_restore_requested
        other = next(index for index in range(dialog.target.count()) if dialog.target.itemData(index) != target)
        dialog.target.setCurrentIndex(other); qt.processEvents()
        assert dialog.plan is None and not dialog._generation_restore_requested
        assert not dialog.restore_button.isEnabled() and not dialog.use_button.isEnabled()
        assert "Inputs changed" in dialog.generation_preview.toPlainText()
        dialog.restore_recommendation()
        assert dialog.plan is None and dialog.selected_generation_configuration() is None
        dialog.target.setCurrentIndex(dialog.target.findData(target))
        dialog.preview_button.click(); qt.processEvents()
        assert dialog.plan.generation_configuration.request_changes() == current.request_changes()
        assert dialog.current_generation_configuration == current
    finally:
        dialog.close(); qt.processEvents()


def test_generation_restore_changed_catalog_refuses_pending_restore(monkeypatch):
    qt, dialog, current = _generation_restore_dialog(monkeypatch)
    try:
        def changed():
            raise ValueError("Synthetic catalog changed; reload exact knowledge")
        monkeypatch.setattr(dialog.service, "require_current_catalog", changed)
        dialog.restore_button.click(); qt.processEvents()
        assert dialog.plan is None and dialog._knowledge_recovery_pending
        assert not dialog._generation_restore_requested
        assert not dialog.restore_button.isEnabled() and not dialog.use_button.isEnabled()
        assert dialog.selected_generation_configuration() is None
        assert dialog.current_generation_configuration == current
    finally:
        dialog.close(); qt.processEvents()


def test_dialog_scrolls_content_with_reachable_footer_at_requested_height(monkeypatch):
    qt = app(monkeypatch)
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QDialogButtonBox
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    dialog = ModelWorkflowGuidanceDialog(ModelWorkflowGuidanceService(), machine())
    try:
        dialog.resize(960, 850)
        dialog.show(); qt.processEvents()
        assert dialog.height() <= 900
        assert dialog.content_scroll.verticalScrollBar().maximum() > 0
        assert dialog.use_button.isVisible()
        assert dialog.buttons.button(QDialogButtonBox.Cancel).isVisible()
        footer = dialog._window_status_footer
        scroll_bottom = dialog.content_scroll.mapTo(dialog, QPoint(0, dialog.content_scroll.height())).y()
        footer_top = footer.mapTo(dialog, QPoint(0, 0)).y()
        buttons_bottom = dialog.buttons.mapTo(dialog, QPoint(0, dialog.buttons.height())).y()
        assert scroll_bottom <= footer_top
        assert buttons_bottom <= dialog.contentsRect().bottom()
        assert [dialog.tabs.tabText(index) for index in range(dialog.tabs.count())] == [
            "Plan", "Dataset Preview", "Generation Preview", "Sources && Updates", "Expert Settings",
        ]
    finally:
        dialog.close(); qt.processEvents()


def test_guided_generation_exposes_recovery_details_without_losing_default_view(monkeypatch):
    qt = app(monkeypatch)
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    dialog = ModelWorkflowGuidanceDialog(ModelWorkflowGuidanceService(), machine(),
        workflow_kind="generation", allow_workflow_switch=False, selection_context="Selected model: synthetic.safetensors")
    try:
        dialog.show(); qt.processEvents()
        assert dialog.tabs.tabText(0) == "Recommendation"
        assert not dialog.tabs.isTabVisible(dialog._knowledge_sources_tab)
        assert not dialog.base_model_id.isVisible()
        assert not dialog.companion_empty_status.isVisible()
        assert dialog.use_button.text() == "Use Generation Recommendation" and not dialog.use_button.isEnabled()
        dialog.customize_model_set.click(); qt.processEvents()
        assert dialog.base_model_id.isVisible() and dialog.tabs.isTabVisible(dialog._knowledge_sources_tab)
        assert dialog.companion_empty_status.isVisible()
        assert not dialog.companion_tree.isVisible() and not dialog.binding_controls.isVisible()
        dialog.customize_model_set.click(); qt.processEvents()
        assert not dialog.base_model_id.isVisible() and not dialog.companion_empty_status.isVisible()
        dialog._show_knowledge_recovery(); qt.processEvents()
        assert dialog.customize_model_set.isChecked()
        assert dialog.tabs.currentIndex() == dialog._knowledge_sources_tab
        assert dialog.recover_update_button.isVisible()
    finally:
        dialog.close(); qt.processEvents()


def test_guided_generation_companion_details_follow_target_without_empty_table(monkeypatch):
    qt = app(monkeypatch)
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    service = ModelWorkflowGuidanceService()
    empty = next(item for item in service.targets("character")
        if not any("generation" in row.get("applies_to", ())
            for row in item.get("companion_requirements", ())))
    populated = next(item for item in service.targets("character")
        if any("generation" in row.get("applies_to", ())
            for row in item.get("companion_requirements", ())))
    dialog = ModelWorkflowGuidanceDialog(service, machine(),
        workflow_kind="generation", allow_workflow_switch=False)
    try:
        dialog.show(); qt.processEvents()
        dialog.customize_model_set.click(); qt.processEvents()
        dialog.target.setCurrentIndex(dialog.target.findData(empty["id"])); qt.processEvents()
        assert dialog.companion_empty_status.isVisible()
        assert not dialog.companion_tree.isVisible() and not dialog.binding_controls.isVisible()
        assert dialog.companion_tree.topLevelItemCount() == 0
        dialog.target.setCurrentIndex(dialog.target.findData(populated["id"])); qt.processEvents()
        assert not dialog.companion_empty_status.isVisible()
        assert dialog.companion_tree.isVisible() and dialog.binding_controls.isVisible()
        assert dialog.companion_tree.topLevelItemCount() > 0
        dialog.target.setCurrentIndex(dialog.target.findData(empty["id"])); qt.processEvents()
        assert dialog.companion_empty_status.isVisible()
        assert not dialog.companion_tree.isVisible() and not dialog.binding_controls.isVisible()
    finally:
        dialog.close(); qt.processEvents()


def test_companion_binding_panel_accepts_exact_ids_without_claiming_compatibility(monkeypatch):
    qt = app(monkeypatch)
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    text_id = "sha256:" + "b" * 64
    vae_id = "sha256:" + "c" * 64
    snapshot = registry()
    snapshot["resources"][MODEL_ID]["declarations"] = [{"role": "checkpoint", "family": "Anima"}]
    snapshot["resources"].update({
        text_id: {
            "identity": {"resource_id": text_id}, "locations": [], "lineage": [],
            "declarations": [{"role": "text_encoder", "family": "Qwen3"}],
        },
        vae_id: {
            "identity": {"resource_id": vae_id}, "locations": [], "lineage": [],
            "declarations": [{"role": "vae", "family": "Qwen-Image"}],
        },
    })
    dialog = ModelWorkflowGuidanceDialog(
        ModelWorkflowGuidanceService(), machine(), registry_snapshot=snapshot,
        verified_resource_ids=(MODEL_ID, text_id, vae_id),
        available_adapters=(), workflow_kind="training", allow_workflow_switch=False,
    )
    try:
        dialog.target.setCurrentIndex(dialog.target.findData("circlestone-labs/anima-base-v1.0"))
        dialog.set_resource_binding("text_encoder", text_id)
        dialog.set_resource_binding("vae", vae_id)
        dialog.goal.setText("Teach a synthetic character")
        dialog.base_model_id.setText(MODEL_ID)
        dialog.build_preview(); qt.processEvents()
        assert dialog.companion_tree.topLevelItemCount() == 2
        states = {
            dialog.companion_tree.topLevelItem(index).text(4)
            for index in range(dialog.companion_tree.topLevelItemCount())
        }
        assert states == {
            "The selected exact resource is verified, but catalog compatibility is not assessed."
        }
        assert not dialog.choose_companion_button.isEnabled()
        assert not dialog.plan.can_run
    finally:
        dialog.close(); qt.processEvents()


def test_companion_choose_action_uses_shared_role_and_family_selector(monkeypatch):
    qt = app(monkeypatch)
    import qt_app.model_selector_dialog as selector_module
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    chosen_id = "sha256:" + "b" * 64
    captured = {}

    class FakeRegistry:
        def snapshot(self):
            return registry(), "synthetic-revision"

    class FakeSelector:
        def __init__(self, registry_value, jobs_value, family, parent, **kwargs):
            captured.update(family=family, parent=parent, kwargs=kwargs)
            self.selected_resource_id = chosen_id

        def exec(self):
            return 1

    monkeypatch.setattr(selector_module, "ModelSelectorDialog", FakeSelector)
    registry_value = FakeRegistry()
    jobs_value = object()
    dialog = ModelWorkflowGuidanceDialog(
        ModelWorkflowGuidanceService(), machine(), registry=registry_value, jobs=jobs_value,
        registry_snapshot=registry(), workflow_kind="training", allow_workflow_switch=False,
    )
    try:
        dialog.target.setCurrentIndex(dialog.target.findData("circlestone-labs/anima-base-v1.0"))
        assert dialog.companion_slot.currentData() == "text_encoder"
        assert dialog.choose_companion_button.isEnabled()
        dialog._choose_companion(); qt.processEvents()
        assert captured["family"] == "Qwen3"
        assert captured["kwargs"]["role"] == "text_encoder"
        assert dialog.resource_bindings["text_encoder"] == chosen_id
        assert chosen_id in dialog.verified_resource_ids
    finally:
        dialog.close(); qt.processEvents()
