"""Synthetic supported-1080p captures for the local generation dialog."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def capture_output_sizing(app, visual, output):
    from core.annotation import GenerationResource
    from core.background_jobs import BackgroundJobManager
    from core.generation_resource_guard import assess_memory_evidence
    from qt_app.generation_dialog import GenerationDialog
    from qt_app.theme import apply_theme
    from tests.test_generation_resource_guard import qualified_memory_fixture

    model = "sha256:" + "a" * 64
    capabilities = {"version": "synthetic", "features": ["comfyui", "refiners"], "parameters": {
        "refinermethod": {"values": ["PostApply"]}, "refinercontrol": {}, "refinersteps": {},
        "refinerupscale": {}, "refinerupscalemethod": {"values": ["pixel-lanczos"]}}}
    views = []
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        family = {"value": "SDXL"}
        registry = SimpleNamespace(snapshot=lambda: ({"resources": {model: {
            "declarations": [{"role": "checkpoint", "family": family["value"]}], "locations": []}}}, "synthetic"))
        jobs = BackgroundJobManager()
        dialog = GenerationDialog(jobs, registry=registry, storage_root=output / theme)
        dialog._run = lambda key, operation, done: done(operation())
        resource = GenerationResource(id=model, role="checkpoint", hashes={"sha256": "a" * 64}, compatibility=["SDXL"])
        dialog.plan = dialog.plan.revise({"resources": [resource.to_dict()], "model_hash": "a" * 64,
            "positive_prompt": "Synthetic blue sculpture", "seed": 42}, source="synthetic")
        dialog.binding = {"resource_id": model, "family": "sdxl"}
        dialog._refresh_from_plan(); dialog.show()
        def capture(name, tab=0):
            dialog.tabs.setCurrentIndex(tab); app.processEvents()
            if tab == 0: dialog.tabs.widget(0).ensureWidgetVisible(dialog.output_summary)
            app.processEvents()
            views.append(visual.capture(app, dialog, name + "_" + theme, 1760, 920))
        dialog.final_width.setValue(2048); dialog.final_height.setValue(2048)
        dialog.preview_output_plan(); capture("size_square_review")
        dialog.output_aspect.setCurrentIndex(dialog.output_aspect.findText("Portrait · 2:3"))
        dialog.preview_output_plan(); capture("size_portrait_review")
        dialog.output_aspect.setCurrentIndex(dialog.output_aspect.findData(None))
        dialog.final_width.setValue(1536); dialog.final_height.setValue(896)
        dialog.preview_output_plan(); capture("size_custom_review")
        dialog.adapter = SimpleNamespace(capabilities=capabilities)
        dialog.final_width.setValue(2048); dialog.final_height.setValue(1152)
        dialog.output_preference.setCurrentIndex(dialog.output_preference.findData("generative"))
        dialog.preview_output_plan(); capture("size_refine_review")
        family["value"] = "Anima"; dialog.binding["family"] = "anima"
        dialog.preview_output_plan(); capture("size_anima_refine_held")
        dialog.output_details_toggle.setChecked(True)
        capture("size_anima_refine_details")
        dialog.output_details_toggle.setChecked(False)
        dialog.output_preference.setCurrentIndex(dialog.output_preference.findData("faithful"))
        dialog.preview_output_plan(); dialog.apply_best_base()
        dialog.adapter = SimpleNamespace(prepare=lambda *a, **k: {"valid": True, "capabilities": {"version": "synthetic"}})
        dialog.safety_ack.setChecked(True)
        dialog.prepare_request(); capture("size_memory_unknown", 4)
        stages, context, observation, row = qualified_memory_fixture()
        observation["available_vram_gib"] = 10
        assessment = assess_memory_evidence(stages, context, observation,
            [{**row, "peak_vram_gib": 5.5}, {**row, "peak_vram_gib": 6.25}])
        dialog.adapter = SimpleNamespace(prepare=lambda *a, **k: {"valid": True, "capabilities": {"version": "synthetic"}},
            observe_resources=lambda: observation, assess_resources=lambda *a: assessment)
        dialog.prepare_request(); capture("size_memory_observed", 4)
        assert "Observed exact-request peaks" in dialog.memory_status.text()
        dialog._confirm_draft_loss_choice = lambda: "discard"
        dialog.close(); jobs.shutdown(); app.processEvents()
    return views


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--runtime-only", action="store_true", help="Capture only local runtime management states")
    parser.add_argument("--update-review-only", action="store_true", help="Capture update discovery and the read-only recovery hold")
    parser.add_argument("--adoption-only", action="store_true", help="Capture source inventory in existing-runtime adoption")
    parser.add_argument("--inventory-only", action="store_true", help="Capture read-only installation review and its Setup action")
    parser.add_argument("--model-paths-only", action="store_true", help="Capture model-folder review and recovery")
    parser.add_argument("--configuration-backups-only", action="store_true", help="Capture explicit configuration backup decisions")
    parser.add_argument("--health-only", action="store_true", help="Capture canonical compatibility and measured memory states")
    parser.add_argument("--work-only", action="store_true", help="Capture Dashboard entry and retained generation work")
    parser.add_argument("--recovery-copies-only", action="store_true", help="Capture offline configuration recovery-copy decisions")
    parser.add_argument("--resource-guidance-only", action="store_true", help="Capture output goal presets, memory recovery and sequential variations")
    parser.add_argument("--output-sizing-only", action="store_true", help="Capture image aspect, base/final sizing and exact memory evidence")
    args = parser.parse_args()
    from tools.test_evidence import build_test_evidence, claim_output_directory

    output = claim_output_directory(args.output)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["TAG_MANAGER_UI_TEST"] = "1"
    os.environ["TAG_MANAGER_UI_TEST_USER_DATA_DIR"] = str(output / "profile")
    os.environ["TAG_MANAGER_UI_TEST_CACHE_DIR"] = str(output / "cache")

    import qt_visual_test as visual
    visual.OUTPUT = output
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core.annotation import GenerationRecord, GenerationResource, GenerationStage
    from core.background_jobs import BackgroundJobManager
    from qt_app.generation_dialog import GenerationDialog
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from version import VERSION

    app = QApplication([])
    for font in (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/segoeuib.ttf")):
        if QFontDatabase.addApplicationFont(str(font)) < 0:
            raise RuntimeError(f"Could not register required Segoe UI font: {font}")
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
    apply_theme(app, "dark")
    app.setFont(QFont("Segoe UI", 10))

    if args.output_sizing_only:
        views = capture_output_sizing(app, visual, output)
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="generation-output-sizing",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views),
            "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}))
        return 0 if report["status"] == "passed" else 1

    if args.resource_guidance_only:
        from qt_app.generation_experiment_dialog import GenerationExperimentDialog
        from qt_app.video_generation_dialog import VideoGenerationDialog
        model = "sha256:" + "a" * 64
        registry = SimpleNamespace(snapshot=lambda: ({"resources": {model: {
            "declarations": [{"role": "checkpoint", "family": "SDXL"}], "locations": []}}}, "synthetic"))
        jobs = BackgroundJobManager()
        dialog = GenerationDialog(jobs, registry=registry, storage_root=output / "generation")
        dialog._run = lambda key, operation, done: done(operation())
        resource = GenerationResource(id=model, role="checkpoint", hashes={"sha256": "a" * 64}, compatibility=["SDXL"])
        dialog.plan = dialog.plan.revise({"resources": [resource.to_dict()], "model_hash": "a" * 64,
            "positive_prompt": "A synthetic blue sculpture", "seed": 42}, source="synthetic")
        dialog.binding = {"resource_id": model}
        observation = {"status": "measured", "available_vram_gib": 5.5, "total_vram_gib": 16,
            "observed_at": datetime.now(timezone.utc).isoformat()}
        dialog.adapter = SimpleNamespace(capabilities={"version": "synthetic"}, observe_resources=lambda: observation)
        dialog._refresh_from_plan()
        dialog.final_width.setValue(2048); dialog.final_height.setValue(2048)
        dialog.generation_goal_preset.setCurrentIndex(dialog.generation_goal_preset.findData("balanced"))
        dialog.preview_output_plan()
        group = GenerationExperimentDialog(dialog)
        video = VideoGenerationDialog(jobs, registry, None, output / "video")
        views = []
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            dialog.show(); dialog.tabs.setCurrentIndex(0); app.processEvents()
            dialog.tabs.widget(0).ensureWidgetVisible(dialog.output_summary)
            views.append(visual.capture(app, dialog, "output_goal_memory_" + theme, 1760, 900))
            dialog.generation_goal_preset.setCurrentIndex(dialog.generation_goal_preset.findData("quick_preview"))
            dialog.preview_output_plan()
            dialog.tabs.widget(0).ensureWidgetVisible(dialog.output_summary)
            views.append(visual.capture(app, dialog, "quick_preview_review_" + theme, 1760, 900))
            dialog.generation_goal_preset.setCurrentIndex(dialog.generation_goal_preset.findData("lower_memory"))
            dialog.preview_output_plan()
            dialog.tabs.widget(0).ensureWidgetVisible(dialog.output_summary)
            views.append(visual.capture(app, dialog, "lower_memory_review_" + theme, 1760, 900))
            dialog.generation_goal_preset.setCurrentIndex(dialog.generation_goal_preset.findData("balanced"))
            dialog.preview_output_plan()
            dialog._memory_observation_plan_digest = dialog.plan.digest
            dialog._memory_observation_adapter = dialog.adapter
            dialog.memory_status.setText(dialog._memory_observation_text(observation))
            dialog.memory_status.setText(dialog.memory_status.text() + "\nBased on 2 matching completed runs: about 12–14 seconds and 1.2–1.4 MiB retained for one request. Observed range; queue wait, runtime startup and temporary storage excluded. Exact peak memory remains unknown.")
            dialog.tabs.setCurrentIndex(4)
            views.append(visual.capture(app, dialog, "memory_preflight_" + theme, 1760, 900))
            for state, current in (("stale", {**observation, "observed_at": "2000-01-01T00:00:00Z"}),
                                   ("zero", {**observation, "available_vram_gib": 0,
                                    "observed_at": datetime.now(timezone.utc).isoformat()})):
                from core.generation_resource_guard import assess_memory_evidence
                dialog._memory_observation = current
                dialog._memory_assessment = assess_memory_evidence([], {}, current)
                dialog._memory_cost_message = "Time and retained-file size are unknown for this changed request."
                dialog._update_actions()
                views.append(visual.capture(app, dialog, "memory_" + state + "_" + theme, 1760, 900))
            del dialog._memory_observation
            dialog._memory_assessment = {}
            for stopped in (False, True):
                dialog.receive_receipt({"state": "outcome_unknown", "failure_class": "out_of_memory", "server_stopped": stopped})
                dialog.tabs.setCurrentIndex(3)
                views.append(visual.capture(app, dialog, "memory_recovery_" + ("stopped_" if stopped else "unknown_") + theme, 1760, 900))
            dialog.hide(); group.show()
            views.append(visual.capture(app, group, "sequential_variations_" + theme, 1500, 900))
            group.hide(); video.show(); video.show_local_setup()
            views.append(visual.capture(app, video, "video_disk_memory_" + theme, 1760, 900))
            video.hide()
        dialog.save_to(output / "generation" / "synthetic-reviewed.json")
        dialog.close(); group.close()
        video._confirm_draft_loss_choice = lambda: "discard"
        video.close(); jobs.shutdown(); app.processEvents()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="generation-resource-guidance",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views),
            "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}))
        return 0 if report["status"] == "passed" else 1

    if args.update_review_only:
        from unittest.mock import patch
        from core.swarm_runtime import SwarmRuntimeManager, SwarmSnapshot
        from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
        from qt_app.pages import DashboardPage
        views = []
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            for state in ("update_available", "busy", "offline"):
                snapshot = SwarmSnapshot(state, state.replace("_", " ").title(),
                    "Synthetic saved generator connection.", True,
                    install_root="C:/Synthetic/SwarmUI", runtime_version="0.9.synthetic",
                    control_plane_online=state != "offline", work_status_known=state != "offline",
                    active_jobs=2 if state == "busy" else 0, update_available=True,
                    update_summary="2 SwarmUI update changes available: synthetic core, synthetic UI")
                widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory="C:/Synthetic/Models"),
                    manager=SimpleNamespace(snapshot=lambda: snapshot))
                try:
                    widget.set_request_return_available(True)
                    widget.show()
                    views.append(visual.capture(app, widget, f"update_setup_{state}_{theme}", 1120, 640))
                    widget.update_button.click()
                    views.append(visual.capture(app, widget._update_review_dialog, f"update_review_{state}_{theme}", 850, 560))
                finally:
                    widget.close(); app.processEvents()
                if state == "update_available":
                    with patch.object(SwarmRuntimeManager, "snapshot", return_value=snapshot):
                        page = DashboardPage()
                    try:
                        page.show()
                        views.append(visual.capture(app, page, f"update_dashboard_{theme}", 1680, 940))
                    finally:
                        page.close(); app.processEvents()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="swarm-update-recovery-hold",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views)}))
        return 0 if report["status"] == "passed" else 1

    if args.recovery_copies_only:
        from qt_app.swarm_configuration_backup_dialog import SwarmConfigurationBackupDialog
        views = []
        destination = "C:/Synthetic/Private Recovery/swarm-recovery-example"
        files = tuple(SimpleNamespace(role=role, path=f"{destination}/{role}.fds", size=1024, sha256="a" * 64)
                      for role in ("settings", "backends"))
        summary = SimpleNamespace(backup_id="a" * 32, status="complete", created_at="2026-09-16T12:00:00Z",
            total_bytes=2048, files=tuple(SimpleNamespace(**dict(vars(file), path=f"C:/Synthetic/SwarmUI/Configuration/{file.role}.custom")) for file in files),
            message="Manifest complete; verify archived bytes before use")
        preview = SimpleNamespace(backup_id=summary.backup_id, destination=destination, total_bytes=2048, files=files)
        service = SimpleNamespace(backup_dir=Path("C:/Synthetic/CollectiGen/private-configuration-backups"))
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            dialog = SwarmConfigurationBackupDialog(None, service=service, configured=False)
            dialog.show()
            dialog.tabs.setCurrentIndex(2)
            views.append(visual.capture(app, dialog, f"recovery_empty_{theme}", 1000, 760))
            dialog._received_backups([summary], summary.backup_id)
            dialog.tabs.setCurrentIndex(1)
            views.append(visual.capture(app, dialog, f"recovery_backup_selection_{theme}", 1000, 760))
            dialog.prepare_recovery()
            dialog.recovery_destination.setText(destination)
            dialog._received_recovery_preview(preview)
            dialog._update_actions()
            views.append(visual.capture(app, dialog, f"recovery_preview_{theme}", 1000, 760))
            dialog.recovery_preview = None
            for status, message in (("verified", "Recovery copy verified. Original files are unchanged."),
                                    ("invalid", "Recovery copy differs from the archive; do not use it."),
                                    ("incomplete", "Recovery copy has no completed manifest; the partial folder is retained.")):
                report = SimpleNamespace(backup_id=summary.backup_id, destination=destination, status=status,
                    message=message, files=tuple(SimpleNamespace(**vars(file), status=status) for file in files))
                dialog._show_recovery_report(report)
                dialog._update_actions()
                views.append(visual.capture(app, dialog, f"recovery_{status}_{theme}", 1000, 760))
            dialog._task = object()
            dialog.progress.setVisible(True); dialog.progress.setValue(50)
            dialog.status.setText("Creating and verifying recovery files…")
            dialog._update_actions()
            views.append(visual.capture(app, dialog, f"recovery_busy_{theme}", 1000, 760))
            dialog._task = None
            dialog.close()
            app.processEvents()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="configuration-recovery-copies",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views), "issues": {
            view["name"]: view["issues"] for view in views if view["issues"]}}))
        return 0 if report["status"] == "passed" else 1

    if args.work_only:
        from unittest.mock import patch
        from core.swarm_runtime import SwarmSnapshot, SwarmRuntimeManager
        from qt_app.pages import DashboardPage
        views = []
        jobs = BackgroundJobManager()
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            for state in ("ready", "busy", "offline", "incompatible"):
                snapshot = SwarmSnapshot(state, state.replace("_", " ").title(),
                    "Synthetic local generator status; review your CollectiGen work below.", True,
                    active_jobs=1 if state == "busy" else 0,
                    control_plane_online=state != "offline", work_status_known=True,
                    compatibility_state="incompatible" if state == "incompatible" else "supported")
                with patch.object(SwarmRuntimeManager, "snapshot", return_value=snapshot):
                    page = DashboardPage()
                page.show()
                views.append(visual.capture(app, page, f"work_dashboard_{state}_{theme}", 1500, 900))
                page.close()
            dialog = GenerationDialog(jobs, storage_root=output / "profile" / theme)
            dialog.show()
            views.append(visual.capture(app, dialog, f"work_new_request_{theme}", 1000, 760))
            dialog.tabs.setCurrentIndex(3)
            dialog._submitted_progress = SimpleNamespace(state="running")
            dialog.cancel_button.setEnabled(True)
            dialog.status.setText("Generation continues while this window is hidden. Return through Dashboard > Generation Work.")
            dialog._update_actions()
            views.append(visual.capture(app, dialog, f"work_active_{theme}", 1000, 760))
            dialog._submitted_progress = None
            dialog.cancel_button.setEnabled(False)
            receipt = {"state": "verified", "job_id": "gen-synthetic-visual",
                "outputs": [{"path": str(output / "synthetic-verified.png"), "sha256": "c" * 64}]}
            dialog.history_choice.addItem("gen-synthetic-visual · verified", receipt)
            dialog.status.setText("Retained generation jobs loaded. Select one to recover its current receipt.")
            dialog._update_actions()
            dialog.tabs.currentWidget().ensureWidgetVisible(dialog.history_choice)
            views.append(visual.capture(app, dialog, f"work_retained_history_{theme}", 1000, 760))
            dialog.receive_receipt(receipt)
            dialog.tabs.currentWidget().ensureWidgetVisible(dialog.ingest_button)
            views.append(visual.capture(app, dialog, f"work_verified_result_{theme}", 1000, 760))
            from core.generation_execution import GenerationExecutionService
            import time
            with patch.object(GenerationExecutionService, "verified_output_paths",
                    side_effect=ValueError("A verified output changed; review before reuse.")):
                dialog.send_verified_to_ingest()
                deadline = time.monotonic() + 5
                while dialog._pending and time.monotonic() < deadline:
                    app.processEvents()
                    time.sleep(.005)
                if dialog._pending or "verified output changed" not in dialog.status.text():
                    raise AssertionError("Changed generation output must stay in its review workspace")
            views.append(visual.capture(app, dialog, f"work_changed_result_{theme}", 1000, 760))
            dialog.close()
        jobs.shutdown()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="generation-work-continuity",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views), "issues": {
            view["name"]: view["issues"] for view in views if view["issues"]}}))
        return 0 if report["status"] == "passed" else 1

    if args.health_only:
        from unittest.mock import patch
        from core.swarm_runtime import SwarmSnapshot, SwarmRuntimeManager
        from qt_app.pages import DashboardPage
        from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
        views = []
        cases = (
            ("ready", "Ready", "Supported generation API and local backend are available.", "supported", True, 0),
            ("busy", "Busy", "The enrolled runtime has active or waiting work.", "supported", True, 2),
            ("incompatible", "Incompatible", "SwarmUI lacks required generation parameters: exactbackendid", "incompatible", True, 0),
            ("needs_attention", "Needs attention", "Compatibility could not be checked. Review the connection and try again.", "unavailable", False, 0),
            ("starting", "Starting", "SwarmUI is online; its local generation backend is still starting.", "unknown", False, 0),
            ("offline", "Offline", "The enrolled runtime could not be reached. Check Connection to retry.", "unknown", False, 0),
        )
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            for state, headline, detail, compatibility, known, jobs in cases:
                observed = state in {"ready", "busy", "incompatible"}
                snapshot = SwarmSnapshot(state, headline, detail, True,
                    runtime_version="0.9.synthetic", install_root="C:/Synthetic/SwarmUI", backend_ids=("0",),
                    last_health_check="2026-09-16T12:00:00Z", control_plane_online=state != "offline",
                    work_status_known=known, active_jobs=jobs, compatibility_state=compatibility,
                    compatibility_issue=detail if compatibility in {"incompatible", "unavailable"} else "",
                    resource_summary="RAM 12.0/32.0 GiB used (38%); GPU 1 VRAM 6.0/16.0 GiB used (38%)." if observed else "",
                    resource_checked_at="2026-09-16T12:00:00Z" if observed else "")
                with patch.object(SwarmRuntimeManager, "snapshot", return_value=snapshot):
                    page = DashboardPage()
                page.set_swarm_status(snapshot)
                if state in {"ready", "incompatible"}:
                    page.show()
                    views.append(visual.capture(app, page, f"health_dashboard_page_{state}_{theme}", 1500, 900))
                    page.hide()
                page.local_generation.setParent(None)
                page.local_generation.show()
                views.append(visual.capture(app, page.local_generation, f"health_dashboard_{state}_{theme}", 1120, 320))
                page.local_generation.close()
                page.close()
                widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory="C:/Synthetic/Models"),
                    manager=SimpleNamespace(snapshot=lambda: snapshot))
                widget.set_request_return_available(True)
                widget.show()
                views.append(visual.capture(app, widget, f"health_setup_{state}_{theme}", 1120, 760))
                if state == "ready":
                    for task in ("connect", "models", "maintenance"):
                        widget.select_task(task)
                        views.append(visual.capture(app, widget,
                            f"health_setup_{task}_{theme}", 1120, 760))
                if state == "incompatible":
                    widget.review_compatibility()
                    views.append(visual.capture(app, widget._compatibility_dialog, f"health_compatibility_{theme}", 850, 560))
                    widget._compatibility_dialog.close()
                widget.close()
                app.processEvents()
            unconfigured = SwarmSnapshot(
                "not_configured", "Not configured",
                "Choose an existing local installation or review a managed install.", False,
            )
            widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory="C:/Synthetic/Models"),
                manager=SimpleNamespace(snapshot=lambda: unconfigured))
            widget.set_request_return_available(True)
            widget.show()
            views.append(visual.capture(app, widget, f"health_setup_new_{theme}", 1120, 760))
            widget.close(); app.processEvents()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="swarm-health-review",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views), "issues": {
            view["name"]: view["issues"] for view in views if view["issues"]}}))
        return 0 if report["status"] == "passed" else 1

    if args.configuration_backups_only:
        from qt_app.swarm_configuration_backup_dialog import SwarmConfigurationBackupDialog
        from core.swarm_recovery_scope import CoverageObservation, FileObservation
        from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
        from core.swarm_runtime import SwarmSnapshot
        views = []
        files = tuple(SimpleNamespace(role=role, path=f"C:/Synthetic/SwarmUI/Configuration/{role}.fds",
            size=1024, sha256="a" * 64) for role in ("settings", "backends"))
        summary = SimpleNamespace(backup_id="a" * 32, status="complete", created_at="2026-09-16T12:00:00Z",
            total_bytes=2048, files=files, message="Manifest complete; verify archived bytes before use")
        service = SimpleNamespace(backup_dir=Path("C:/Synthetic/CollectiGen/private-configuration-backups"))
        manager = SimpleNamespace(snapshot=lambda: SwarmSnapshot("offline", "Offline", "Synthetic enrolled runtime.", True,
            install_root="C:/Synthetic/SwarmUI"))
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            setup = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=manager)
            setup.set_request_return_available(True)
            setup.show()
            views.append(visual.capture(app, setup, f"backup_setup_{theme}", 1120, 660))
            setup.close()
            dialog = SwarmConfigurationBackupDialog(None, service=service)
            dialog.show()
            views.append(visual.capture(app, dialog, f"backup_empty_{theme}", 1000, 760))
            for source in files:
                dialog.fields[source.role].setText(source.path)
            dialog._received_preview(SimpleNamespace(files=files, total_bytes=2048))
            dialog._update_actions()
            views.append(visual.capture(app, dialog, f"backup_preview_{theme}", 1000, 760))
            dialog.tabs.setCurrentIndex(1)
            dialog._received_backups([summary], summary.backup_id)
            dialog._show_report(SimpleNamespace(message="Backup verified. Both archived files match their saved fingerprints.",
                files=tuple(SimpleNamespace(**vars(file), status="verified") for file in files)))
            dialog._update_actions()
            views.append(visual.capture(app, dialog, f"backup_verified_{theme}", 1000, 760))
            for verified in (True, False):
                observation = CoverageObservation("configuration-archive", summary.backup_id,
                    "archive-integrity-verified" if verified else "unavailable",
                    tuple(FileObservation(file.role, file.size, file.sha256) for file in files) if verified else (),
                    observed_at="2026-09-18T12:00:00Z")
                dialog._show_coverage(SimpleNamespace(observations=(observation,)), summary.backup_id)
                views.append(visual.capture(app, dialog, f"backup_coverage_{'verified' if verified else 'unavailable'}_{theme}", 1000, 760))
            dialog._show_report(SimpleNamespace(message="Original settings changed. The saved copy remains unchanged.",
                files=tuple(SimpleNamespace(**vars(file), status="changed" if file.role == "settings" else "unchanged") for file in files)))
            views.append(visual.capture(app, dialog, f"backup_changed_{theme}", 1000, 760))
            incomplete = SimpleNamespace(**dict(vars(summary), status="incomplete", message="Incomplete copy retained; it cannot be used as a verified backup."))
            dialog._received_backups([incomplete], summary.backup_id)
            dialog._update_actions()
            views.append(visual.capture(app, dialog, f"backup_incomplete_{theme}", 1000, 760))
            dialog._task = object()
            dialog.progress.setVisible(True)
            dialog.progress.setValue(50)
            dialog.status.setText("Reviewing recovery coverage of the selected archive…")
            dialog._update_actions()
            views.append(visual.capture(app, dialog, f"backup_busy_{theme}", 1000, 760))
            dialog._task = None
            dialog.close()
            app.processEvents()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="swarm-configuration-backup",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views)}))
        return 0 if report["status"] == "passed" else 1

    if args.model_paths_only:
        from core.swarm_runtime import SwarmSnapshot
        from qt_app.swarm_model_paths_dialog import SwarmModelPathsDialog, ROLE_LABELS
        from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
        views = []
        values = {field: f"Existing/{label}" for field, label in ROLE_LABELS.items()}
        inventory = SimpleNamespace(model_root="Models;D:/Synthetic/Shared Model Library", values=values)
        manager = SimpleNamespace(snapshot=lambda: SwarmSnapshot(
            "ready", "Ready", "Synthetic enrolled runtime; current server-wide status is idle.", True,
            install_root="C:/Synthetic/SwarmUI", control_plane_online=True, work_status_known=True,
        ))
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            setup = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory="D:/Synthetic/Models"), manager=manager)
            setup.set_request_return_available(True)
            setup.show()
            views.append(visual.capture(app, setup, f"model_folders_setup_{theme}", 1120, 660))
            setup.close()
            recovery = [None]
            service = SimpleNamespace(recovery=lambda: recovery[0])
            proposal_registry = SimpleNamespace(snapshot=lambda: ({"workspace": {
                "family_destinations": {"Images:SDXL": "D:/Synthetic/Models/Images/SDXL",
                    "Images:Anima": "D:/Synthetic/Models/Images/Anima"}}}, "synthetic-layout"))
            dialog = SwarmModelPathsDialog(manager, service=service, model_registry=proposal_registry)
            dialog.show()
            dialog._received_inventory(inventory)
            dialog._read_recovery()
            dialog._update_actions()
            views.append(visual.capture(app, dialog, f"model_folders_edit_{theme}", 980, 740))
            dialog.propose_collectigen_folders()
            for _ in range(500):
                app.processEvents()
                if dialog._task is None:break
                QTest.qWait(10)
            if dialog._task is not None:raise RuntimeError("Synthetic folder proposal did not finish.")
            views.append(visual.capture(app, dialog, f"model_folders_suggested_{theme}", 980, 740))
            after = dict(values, sdmodelfolder=values["sdmodelfolder"] + ";D:/Synthetic/Shared Model Library/Checkpoints")
            dialog.fields["sdmodelfolder"].setText(after["sdmodelfolder"])
            dialog._received_preview(SimpleNamespace(before=values, after=after, changes=("sdmodelfolder",)))
            dialog._update_actions()
            views.append(visual.capture(app, dialog, f"model_folders_preview_{theme}", 980, 740))
            recovery[0] = SimpleNamespace(status="uncertain")
            dialog._failed("The write outcome is unknown. Check Recovery before another write. Your requested folders are retained.")
            views.append(visual.capture(app, dialog, f"model_folders_recovery_{theme}", 980, 740))
            dialog.inventory = None
            dialog._failed("SwarmUI is offline. Reconnect in Setup, then read current folders. The saved recovery record remains available.")
            views.append(visual.capture(app, dialog, f"model_folders_offline_{theme}", 980, 740))
            dialog.close()
            app.processEvents()
            # Synthetic tiered handoff states; no model files or live server are read.
            fast = "D:/Synthetic/Fast Models"
            from core.model_storage_policy import root_generation
            generation = root_generation(fast)
            snapshot = {"workspace": {"storage_policy": {"schema_version": 1, "mode": "tiered",
                "fast_root": fast, "cache_limit_bytes": 200 * 2**30}}, "model_cache": {
                "schema_version": 1, "root_generations": {generation: {"schema_version": 1, "root": fast}},
                "leases": {"manual": {"entry_ids": ["sample"], "state": "active"}},
                "entries": {"sample": {"path": fast + "/Images/Anima/Checkpoints/Synthetic Anima.safetensors",
                    "root_generation": generation}},
                "operations": {"synthetic-preparation": {"kind": "prepare", "phase": "complete",
                    "entry_ids": ["sample"], "root_generation": generation,
                    "qualification": "unknown", "created_at": "2026-09-18"}}}}
            recovery[0] = None
            hot = SwarmModelPathsDialog(manager, service=service,
                model_registry=SimpleNamespace(snapshot=lambda: (snapshot, "synthetic-tiered")))
            hot.show()
            hot._received_inventory(inventory)
            hot._set_storage_snapshot(snapshot)
            assert hot._tiered and not hot._storage_error, hot.status.text()
            hot._read_recovery()
            hot._update_actions()
            views.append(visual.capture(app, hot, f"model_fast_choose_{theme}", 1180, 900))
            after = {key: fast + "/" + label for key, label in ROLE_LABELS.items()}
            hot.prepared.topLevelItem(0).setCheckState(0, Qt.Checked)
            for key, value in after.items():
                hot.fields[key].setText(value)
            hot.root_label.setText(f"Model root before: {inventory.model_root}\nProposed Fast root: {fast}")
            hot._hot_qualification = SimpleNamespace(projection=SimpleNamespace(review_text=
                "Prepared resources: Synthetic Anima.safetensors\nCompanion requirements: Unknown — manually prepared set.\n"
                "Previous archive, relative and shared model folders are removed from this managed configuration.\n"
                "SwarmUI may create missing folders and refresh enabled self-starting backends.\n"
                "Separately configured external backends remain unverified."))
            hot._received_preview(SimpleNamespace(before=values, after=after, changes=tuple(values),
                model_root=inventory.model_root, after_model_root=fast, root_changed=True))
            hot._update_actions()
            views.append(visual.capture(app, hot, f"model_fast_review_{theme}", 1180, 900))
            hot._failed("A prepared Fast copy changed. No SwarmUI settings were written. Prepare the models again, then review a fresh folder proposal.")
            views.append(visual.capture(app, hot, f"model_fast_changed_{theme}", 1180, 900))
            hot.close()
            app.processEvents()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="swarm-model-folders",
                      views=views, status="passed" if not any(v["issues"] for v in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views), "issues": {
            view["name"]: view["issues"] for view in views if view["issues"]}}))
        return 0 if report["status"] == "passed" else 1

    if args.inventory_only:
        from datetime import timedelta
        from core.swarm_companion_inventory import API_PIN, COMPANION_VERSION, PATH_PROVENANCE, ROUTE, SCHEMA
        from core.swarm_runtime import SwarmSnapshot, SwarmRuntimeManager, DEFAULT_ENDPOINT
        from core.swarm_source_inventory import capture_source_inventory
        from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
        views = []
        fixture_root = output / "synthetic-runtime"
        for index in range(101):
            (fixture_root / "src" / "Extensions" / f"SyntheticExtension{index:03}").mkdir(parents=True)
        record_path = output / "synthetic-runtime.json"
        record = dict(schema_version=1, ownership="adopted", install_root=str(fixture_root),
                      endpoint=DEFAULT_ENDPOINT, server_id="eb87b951-6cd0-49fc-ae52-a4bf9b0883a1",
                      runtime_version="0.9.saved-synthetic", tracked_source_state="unavailable")
        reviewed_root = output / "reviewed-source-fixture"
        def source_head(path, revision):
            (path / ".git").mkdir(parents=True, exist_ok=True)
            (path / ".git" / "HEAD").write_text(revision + "\n", encoding="ascii")
        source_head(reviewed_root, "a" * 40)
        extensions = reviewed_root / "src" / "Extensions"
        source_head(extensions / "ChangedExtension", "b" * 40)
        source_head(extensions / "RemovedExtension", "c" * 40)
        baseline = capture_source_inventory(reviewed_root)
        source_head(reviewed_root, "d" * 40)
        source_head(extensions / "ChangedExtension", "e" * 40)
        (extensions / "RemovedExtension").rename(reviewed_root / "retained-removed-fixture")
        source_head(extensions / "AddedExtension", "f" * 40)

        class InventoryTransport:
            def __init__(self, endpoint):
                self.endpoint = endpoint

            def post(self, route, payload, **limits):
                if state in {"offline", "source_changes"}:
                    raise ConnectionError("Synthetic offline runtime")
                if route == "GetNewSession":
                    return dict(session_id="synthetic-session", server_id=record["server_id"], version="0.9.live-synthetic")
                if route == ROUTE and state == "companion":
                    now = datetime.now(timezone.utc)
                    return {"schema": SCHEMA, "companion_version": COMPANION_VERSION, "api_pin": API_PIN,
                        "nonce": payload["nonce"], "server_id": record["server_id"], "captured_at": now.isoformat(),
                        "process": {"pid": 123, "started_at": (now - timedelta(hours=1)).isoformat()},
                        "paths": {key: {"value": f"D:/Synthetic/Effective/{key}", "provenance": PATH_PROVENANCE}
                                  for key in ("data", "settings", "backends")},
                        "extensions": [], "backends": [], "source_identity": None}
                if route == "ListServerSettings":
                    return {"settings": {"paths": {"value": {
                        key: {"value": value} for key, value in (
                            ("modelroot", "D:/Synthetic/Models"), ("outputpath", "D:/Synthetic/Results"),
                            ("datapath", "D:/Synthetic/Configuration"))}}}}
                if route == "ListBackends":
                    if state == "unavailable":
                        record_path.write_text(json.dumps(dict(record, server_id="changed")), encoding="utf-8")
                    return {"0": dict(id=0, type="comfyui_selfstart", status="running", enabled=True,
                                      can_load_models=True, features=["text2image", "image2image"])}
                if route == "GetServerResourceInfo":
                    return dict(cpu=dict(usage=0.085, cores=16), system_ram=dict(total=32 * 2**30, used=12 * 2**30, free=20 * 2**30),
                        gpus={"0": dict(total_memory=16 * 2**30, used_memory=6 * 2**30, free_memory=10 * 2**30,
                            temperature=45, utilization_gpu=15, utilization_memory=8)})
                if route == "GetGlobalStatus":
                    return dict(status=dict(waiting_gens=0, loading_models=0, waiting_backends=0, live_gens=0))
                raise AssertionError(route)

        manager = SwarmRuntimeManager(record_path, transport_factory=InventoryTransport)
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            for state in ("populated", "companion", "offline", "source_changes", "unavailable"):
                selected_record = (dict(record, install_root=str(reviewed_root), source_inventory=baseline)
                                   if state == "source_changes" else record)
                record_path.write_text(json.dumps(selected_record), encoding="utf-8")
                widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory="C:/Synthetic/Models"),
                    manager=SimpleNamespace(
                        snapshot=lambda: SwarmSnapshot("offline", "Offline", "Synthetic enrolled runtime.", True,
                                                       install_root="C:/Synthetic/SwarmUI"),
                        review_installation=manager.review_installation,
                    ))
                widget._run = lambda _label, operation, completed: completed(operation())
                try:
                    widget.set_request_return_available(True)
                    widget.show()
                    if state == "populated":
                        views.append(visual.capture(app, widget, f"inventory_setup_{theme}", 1120, 660))
                    widget.review_installation()
                    if state == "source_changes":
                        from PySide6.QtWidgets import QPlainTextEdit
                        viewer = widget._installation_dialog.findChild(QPlainTextEdit)
                        viewer.find("Extension candidate comparison")
                        viewer.ensureCursorVisible()
                    if state == "companion":
                        from PySide6.QtWidgets import QPlainTextEdit
                        viewer = widget._installation_dialog.findChild(QPlainTextEdit)
                        assert "Effective runtime settings path: D:/Synthetic/Effective/settings" in viewer.toPlainText()
                        assert "Actual startup settings path: unavailable" not in viewer.toPlainText()
                        viewer.find("Configured DataPath setting")
                        viewer.centerCursor()
                    capture_size = (1120, 800) if state == "companion" else (850, 560)
                    views.append(visual.capture(app, widget._installation_dialog, f"inventory_{state}_{theme}", *capture_size))
                    widget._installation_dialog.close()
                finally:
                    widget.close(); app.processEvents()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="swarm-installation-review",
                      views=views, status="passed" if not any(v["issues"] for v in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views)}))
        return 0 if report["status"] == "passed" else 1

    if args.adoption_only:
        from unittest.mock import patch
        from PySide6.QtWidgets import QMessageBox
        from core.swarm_runtime import SwarmInspection, SwarmSnapshot, DEFAULT_ENDPOINT
        from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
        views = []
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory=""), manager=SimpleNamespace(
                snapshot=lambda: SwarmSnapshot("offline", "Offline", "Synthetic preview.", False),
            ))
            try:
                for source_state in ("clean", "modified", "partial", "unavailable"):
                    def capture_question(box):
                        try:
                            box.show()
                            views.append(visual.capture(app, box, f"adoption_{source_state}_{theme}", 900, 650))
                            from PySide6.QtWidgets import QAbstractButton
                            for button in box.findChildren(QAbstractButton):
                                if "Show Details" in button.text():
                                    button.click()
                                    break
                            views.append(visual.capture(app, box, f"adoption_details_{source_state}_{theme}", 1000, 850))
                        finally:
                            box.close(); app.processEvents()
                        return QMessageBox.Cancel
                    inspection = SwarmInspection(
                        "C:/Synthetic/SwarmUI", DEFAULT_ENDPOINT, True,
                        source_revision="a" * 40, runtime_version="0.9.synthetic",
                        backend_ids=("0",), tracked_source_state=source_state,
                        source_inventory={"schema_version": 1, "status": source_state if source_state in {"partial", "unavailable"} else "complete",
                            "root_revision": "a" * 40, "extensions": [] if source_state == "unavailable" else [
                                {"name": "SyntheticExtension", "revision": "b" * 40, "status": "available"},
                                {"name": "UnversionedExtension", "revision": "", "status": "unavailable"}]},
                    )
                    with patch.object(QMessageBox, "exec", new=capture_question):
                        widget._confirm_existing(inspection)
            finally:
                widget.close(); app.processEvents()
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="swarm-adoption",
                      views=views, status="passed" if not any(v["issues"] for v in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views)}))
        return 0 if report["status"] == "passed" else 1

    if args.runtime_only:
        from core.swarm_runtime import SwarmSnapshot
        from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
        from qt_app.pages import DashboardPage
        views = []
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            for state, known, jobs, pending in (
                ("ready", True, 0, ""), ("busy", True, 2, ""),
                ("ready", False, 0, ""), ("needs_attention", True, 0, "restart"),
            ):
                snapshot = SwarmSnapshot(
                    state, state.replace("_", " ").title(),
                    "Check the connection to confirm the runtime action." if pending else "Synthetic local generation runtime.",
                    True, runtime_version="0.9.synthetic", backend_ids=("0",),
                    install_root="C:/Synthetic/SwarmUI", control_plane_online=True,
                    work_status_known=known, active_jobs=jobs, lifecycle_pending=pending,
                    update_available=True, update_summary="One synthetic update is available.",
                )
                widget = SwarmRuntimeWidget(
                    SimpleNamespace(ai_models_directory="C:/Synthetic/Models"),
                    manager=SimpleNamespace(snapshot=lambda: snapshot),
                )
                try:
                    widget.set_request_return_available(True)
                    widget.show()
                    label = "pending" if pending else "unknown_work" if not known else state
                    views.append(visual.capture(app, widget, f"runtime_{label}_{theme}", 1120, 600))
                    if state == "ready" and known:
                        widget._show_logs("[warning] 2026-09-16 Synthetic backend unavailable.\n[info] Synthetic startup diagnostic.\n" * 20)
                        views.append(visual.capture(app, widget._logs_dialog, f"runtime_logs_{theme}", 850, 560))
                        widget._logs_dialog.close()
                finally:
                    widget.close(); app.processEvents()
            snapshot = SwarmSnapshot("starting", "Starting", "The retained launcher is still running; check the connection.",
                True, install_root="C:/Synthetic/SwarmUI")
            manager = SimpleNamespace(snapshot=lambda: snapshot,
                startup_status=lambda: SimpleNamespace(running=True, pid=1234, returncode=None))
            widget = SwarmRuntimeWidget(SimpleNamespace(ai_models_directory="C:/Synthetic/Models"), manager=manager)
            dashboard = DashboardPage()
            widget.status_changed.connect(dashboard.set_swarm_status)
            try:
                widget.set_request_return_available(True)
                widget._startup_checks_remaining = 2
                widget.refresh_snapshot()
                widget.show()
                views.append(visual.capture(app, widget, f"runtime_starting_{theme}", 1120, 640))
                widget._startup_checks_remaining = 1
                widget._startup_checked(snapshot)
                widget.refresh_snapshot()
                views.append(visual.capture(app, widget, f"runtime_startup_timeout_{theme}", 1120, 640))
                dashboard.show()
                views.append(visual.capture(app, dashboard, f"runtime_startup_dashboard_{theme}", 1680, 940))
            finally:
                widget._startup_timer.stop()
                widget.close(); dashboard.close(); app.processEvents()
        report = dict(
            build_test_evidence(ROOT, VERSION, Path(__file__)), scope="swarm-runtime",
            views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review",
        )
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views), "issues": {
            view["name"]: view["issues"] for view in views if view["issues"]}}, indent=2))
        return 0 if report["status"] == "passed" else 1

    record = GenerationRecord(
        positive_prompt="synthetic studio portrait", negative_prompt="synthetic artifact",
        model="synthetic-base.safetensors", model_hash="a" * 64,
        width=768, height=1024, seed=42, sampler="Euler",
        resources=[GenerationResource(role="lora", name="synthetic-style")],
        stages=[GenerationStage(kind="first_pass", label="Synthetic first pass")],
        raw={"opaque": {"synthetic": True}},
    )
    fragments = (
        {"id": "composition", "label": "centered editorial framing", "text": "centered editorial framing", "group": "composition", "reviewed": True, "included": True},
        {"id": "style", "label": "soft studio light", "text": "soft studio light", "group": "style", "reviewed": True, "included": False},
    )
    characters = ({"id": "char-ada", "name": "Synthetic Ada"}, {"id": "char-bea", "name": "Synthetic Bea"})
    outfits = (
        {"id": "outfit-ada", "name": "Synthetic tailored jacket", "wearer_id": "char-ada", "prompt_fragment": "tailored jacket", "reviewed": True},
        {"id": "outfit-bea", "name": "Synthetic evening coat", "associated_character_id": "char-bea", "prompt_fragment": "evening coat", "reviewed": True},
        {"id": "outfit-generic", "name": "Synthetic neutral layers", "prompt_fragment": "neutral layers", "reviewed": True},
    )
    jobs = BackgroundJobManager()
    from core.model_resource_registry import ModelResourceRegistry
    dialog = GenerationDialog(
        jobs, storage_root=output / "profile" / "generation", source_record=record,
        registry=ModelResourceRegistry(output / "profile" / "models.json"),
        source_identity={"sha256": "b" * 64}, knowledge_fragments=fragments,
        characters=characters, outfits=outfits,
        setup_available=True,
    )
    dialog.show()
    views = []
    try:
        dialog.tabs.setCurrentIndex(0)
        views.append(visual.capture(app, dialog, "generation_request", 1000, 860))
        apply_theme(app, "light")
        views.append(visual.capture(app, dialog, "generation_model_actions_light", 1000, 860))
        apply_theme(app, "dark")
        dialog.seed_mode.setCurrentIndex(dialog.seed_mode.findData("specific"))
        dialog.seed.setText("0")
        views.append(visual.capture(app, dialog, "generation_specific_seed_zero", 1000, 760))
        dialog.seed_mode.setCurrentIndex(dialog.seed_mode.findData("random"))
        views.append(visual.capture(app, dialog, "generation_random_seed", 1000, 760))
        dialog.seed_mode.setCurrentIndex(dialog.seed_mode.findData("same"))
        dialog.expert_settings.setChecked(True)
        views.append(visual.capture(app, dialog, "generation_request_expert", 1000, 760))
        dialog.expert_settings.setChecked(False)
        dialog.tabs.setCurrentIndex(1)
        views.append(visual.capture(app, dialog, "generation_review", 1000, 760))
        dialog.resource_tree.setCurrentItem(dialog.resource_tree.topLevelItem(0))
        if not dialog.remove_resource_button.isEnabled():
            raise AssertionError("A selected resource must offer a visible removal action")
        views.append(visual.capture(app, dialog, "generation_selected_resource_dark", 1000, 760))
        apply_theme(app, "light")
        views.append(visual.capture(app, dialog, "generation_selected_resource_light", 1000, 760))
        apply_theme(app, "dark")
        dialog.tabs.setCurrentIndex(2)
        dialog.wearer_choice.setCurrentIndex(1)
        dialog.outfit_scope_choice.setCurrentIndex(dialog.outfit_scope_choice.findData("other"))
        views.append(visual.capture(app, dialog, "generation_advanced_outfits", 1000, 760))
        dialog.tabs.setCurrentIndex(3)
        views.append(visual.capture(app, dialog, "generation_connection", 1000, 760))
        dialog.resume_from_setup("http://127.0.0.1:7901")
        views.append(visual.capture(app, dialog, "generation_setup_return_dark", 1000, 760))
        apply_theme(app, "light")
        views.append(visual.capture(app, dialog, "generation_setup_return_light", 1000, 760))
        apply_theme(app, "dark")
        from core.swarm_runtime import SwarmSnapshot
        from qt_app.swarm_runtime_widget import SwarmRuntimeWidget
        setup = SwarmRuntimeWidget(
            SimpleNamespace(ai_models_directory="Synthetic model folder"),
            manager=SimpleNamespace(snapshot=lambda: SwarmSnapshot(
                "not_configured", "Not configured", "Choose an existing local installation.", False,
            )),
        )
        try:
            setup.set_request_return_available(True); setup.show()
            views.append(visual.capture(app, setup, "generation_setup_retained_dark", 1120, 550))
            apply_theme(app, "light")
            views.append(visual.capture(app, setup, "generation_setup_retained_light", 1120, 550))
            apply_theme(app, "dark")
        finally:
            setup.close()
            dialog.raise_(); dialog.activateWindow()
        receipt = {
            "state": "verified", "job_id": "gen-synthetic-visual",
            "outputs": [{"path": str(output / "synthetic-verified.png"), "sha256": "c" * 64}],
        }
        dialog.receive_receipt(receipt)
        dialog.history_choice.addItem("gen-synthetic-visual · verified", receipt)
        dialog.outcome_goal.setText("Synthetic reviewed outcome evidence")
        dialog.outcome_reasons.setPlainText("Synthetic-only capture; no generator or image was used.")
        dialog.tabs.currentWidget().verticalScrollBar().setValue(
            dialog.tabs.currentWidget().verticalScrollBar().maximum()
        )
        views.append(visual.capture(app, dialog, "generation_verified_history", 1000, 760))
        dialog.receipt = None
        dialog._pending["submit"] = (None, 0, None)
        dialog._update_actions()
        views.append(visual.capture(app, dialog, "generation_submitting", 1000, 760))
        dialog._pending.clear()
        dialog._submitted_progress = SimpleNamespace(state="running")
        dialog._cancellation_requested = True
        dialog._update_actions()
        views.append(visual.capture(app, dialog, "generation_cancellation_requested", 1000, 760))
        dialog._submitted_progress.state = "cancelled"
        dialog._update_actions()
        views.append(visual.capture(app, dialog, "generation_cancelled", 1000, 760))
        dialog._submitted_progress = None
        dialog.plan = dialog.plan.revise({"request": {"seed": 0, "cfg_scale": 0.0, "steps": None}}, source="synthetic")
        dialog._refresh_from_plan("Synthetic saved request; zero and unspecified values are retained.")
        dialog.expert_settings.setChecked(True)
        dialog.tabs.setCurrentIndex(0)
        visual.settle(app, 30)
        dialog.tabs.currentWidget().ensureWidgetVisible(dialog.cfg_scale)
        views.append(visual.capture(app, dialog, "generation_zero_and_unspecified", 1000, 760))
        # A new request must keep its next action even when retained jobs exist.
        before = dialog.plan.to_dict()
        dialog.next_step_button.setFocus()
        QTest.keyClick(dialog.next_step_button, Qt.Key_Space)
        app.processEvents()
        if app.focusWidget() is not dialog.check_button or dialog.plan.to_dict() != before or dialog._pending:
            raise AssertionError("Show Next Step must focus the connection check without changing or executing the plan")
        views.append(visual.capture(app, dialog, "generation_keyboard_next_step", 1000, 760))
        dialog.plan = dialog.plan.revise({"request": {"width": 32768}}, source="synthetic")
        dialog._refresh_from_plan("Synthetic advanced value; unchanged settings retain their exact saved values.")
        dialog.tabs.setCurrentIndex(0)
        visual.settle(app, 30)
        dialog.tabs.currentWidget().ensureWidgetVisible(dialog.sampling_notice)
        views.append(visual.capture(app, dialog, "generation_exact_advanced_value", 1000, 760))
        blank = GenerationDialog(jobs, storage_root=output / "profile" / "blank-generation")
        try:
            blank.show(); visual.settle(app, 30)
            views.append(visual.capture(app, blank, "generation_missing_source_seed", 1000, 760))
        finally:
            blank.close()
    finally:
        dialog.close()
        jobs.shutdown()

    # Generation retains its source so recovery and outcome review remain valid.
    from PIL import Image
    from core.edit_service import MoveHistoryService
    from core.ingest_import import IngestImportPlanningService
    from qt_app.ingest_import_dialog import IngestImportPreviewDialog
    generated = output / "profile" / "retained-generation" / "result.png"
    generated.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (32, 32), "steelblue").save(generated)
    ingest_root = output / "profile" / "ingest"
    ingest_root.mkdir(parents=True, exist_ok=True)
    planner = IngestImportPlanningService(ingest_root,
        transfers=MoveHistoryService(output / "profile" / "transfer-history.json"), preserve_source=True)
    plan = planner.preview_files([generated])
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        preview = IngestImportPreviewDialog(plan)
        try:
            preview.show(); visual.settle(app, 30)
            views.append(visual.capture(app, preview, f"generation_ingest_copy_{theme}", 1000, 760))
            preview.action_combo.setCurrentIndex(preview.action_combo.findData("move"))
            assert not preview.add_button.isEnabled()
            views.append(visual.capture(app, preview, f"generation_ingest_move_blocked_{theme}", 1000, 760))
        finally:
            preview.close()

    report = dict(
        build_test_evidence(ROOT, VERSION, Path(__file__)),
        scope="generation-dialog", views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review",
    )
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views), "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
