"""Synthetic 1080p runtime-storage review; no model, backend or process access."""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def fixtures(root):
    """Display-only objects: paths are labels and no files are inspected."""
    from core.comfy_video_lifecycle import INTENT_NAME, LifecycleStatus
    from core.comfy_video_runtime import RuntimeConfig, RuntimeModel
    from core.model_cache import CacheResource, CachePreparationRow, ModelRequirementSet

    models = tuple(RuntimeModel(slot, root / "Archive" / name, sha * 64)
        for slot, name, sha in (("transformer", "wan22-ti2v-5b.safetensors", "a"),
            ("text_encoder", "umt5-xxl.safetensors", "b"), ("vae", "wan22-vae.safetensors", "c")))
    config = RuntimeConfig(root / "Comfy-source", root / "Python" / "python.exe", root / "Python",
        *models, root / "New-runtime-workspace", 8189, 4 * 1024**3, protected_loader=True)
    resources = tuple(CacheResource("sha256:" + model.sha256, Path(model.path),
        "unet" if model.role == "transformer" else model.role, "Wan2.2", "Video") for model in models)
    requirements = ModelRequirementSet(resources, "adapter_qualified", "synthetic-wan", "synthetic-version", "synthetic-review")
    rows = tuple(CachePreparationRow(resource, root / "Fast" / resource.archive_path.name,
        "copy", "The complete reviewed set is copied from its verified Archive originals") for resource in resources)
    # Capacity DTOs evolve with the canonical service. Named fields below match
    # its pure rendering contract; no preview service or registry scan is used.
    victim = SimpleNamespace(path=root / "Fast" / "prior-style-checkpoint.safetensors", bytes=6 * 1024**3,
        successful_use_count=2, last_success_at="2026-09-01 10:30 UTC")
    capacity = SimpleNamespace(ready=True, victims=(), required_bytes=0, reclaimable_bytes=0,
        new_bytes=15 * 1024**3, cache_limit_bytes=40 * 1024**3, free_bytes=24 * 1024**3,
        minimum_free_bytes=4 * 1024**3, message="The complete three-model set fits the configured Fast storage budget.")
    cleanup = SimpleNamespace(**{**vars(capacity), "victims": (victim,), "required_bytes": 6 * 1024**3,
        "reclaimable_bytes": 6 * 1024**3,
        "message": "One reviewed least-used Fast copy makes room. Protected and Keep Warm copies are excluded."})
    def preview(selected_capacity):
        cache = SimpleNamespace(capacity=selected_capacity, message="Prepare all three exact inputs together.",
            new_bytes=15 * 1024**3, rows=rows)
        return SimpleNamespace(source_preview=SimpleNamespace(config=config), requirements=requirements,
            cache_preview=cache, can_prepare=True, message="The exact registered Wan recipe is ready for storage preparation.")
    locator = root / "Owner-records" / "video-owner-synthetic" / INTENT_NAME
    bound = LifecycleStatus(locator, "bound", "synthetic-execution-identity",
        tuple((row.resource.resource_id, str(row.destination)) for row in rows),
        "All three inputs remain protected until exact owned stop or explicit unstarted discard.", "synthetic-runtime-fingerprint")
    bound_config = replace(config, **{slot: replace(getattr(config, slot), path=row.destination)
        for slot, row in zip(("transformer", "text_encoder", "vae"), rows)})
    recovery = SimpleNamespace(capacity=cleanup, message="Reconcile only this retained copy operation and its recorded cleanup plan.",
        paths=tuple((str(row.resource.archive_path), str(row.destination), "copying" if index == 1 else "verified")
            for index, row in enumerate(rows)))
    return SimpleNamespace(config=config, resources=resources, requirements=requirements, preview=preview(capacity),
        cleanup_preview=preview(cleanup), locator=locator, bound=bound, bound_config=bound_config, recovery=recovery)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--geometry-only", action="store_true", help="Measure parent wrapped labels without capturing images")
    args = parser.parse_args()
    from tools.test_evidence import build_test_evidence, claim_output_directory
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    import qt_visual_test as visual
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication, QDialog
    from core.background_jobs import BackgroundJobManager
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from qt_app.video_generation_dialog import VideoGenerationDialog
    from qt_app.video_runtime_preparation_dialog import VideoRuntimePreparationDialog
    from version import VERSION

    visual.OUTPUT = output
    visual.assert_test_paths_isolated()
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0:
            raise RuntimeError("Segoe UI is required for supported 1080p captures")
    app.setFont(QFont("Segoe UI", 10))
    views = []; jobs = BackgroundJobManager()
    settings = SimpleNamespace(gallery_blur_unknown=True)
    value = fixtures(output / "synthetic-display-only")
    records = {resource.resource_id: {"declarations": [{"role": resource.role, "family": "Wan2.2"}],
        "locations": [{"path": str(resource.archive_path)}]} for resource in value.resources}
    registry = SimpleNamespace(snapshot=lambda: ({"resources": records}, "synthetic-snapshot"))

    def capture(dialog, name, *, parent=False, bottom=False):
        width, height = (1500, 900) if parent else (1260, 860)
        dialog.resize(width, height); visual.settle(app)
        if parent:
            target = dialog.storage_status if bottom else dialog.runtime_box
            dialog.scroll.ensureWidgetVisible(target)
        elif bottom:
            scroll = dialog.review_text.verticalScrollBar(); scroll.setValue(scroll.maximum())
        else:
            dialog.review_text.verticalScrollBar().setValue(0)
        if args.geometry_only:
            visual.settle(app)
            screen = {"name": name, "actual_size": [dialog.width(), dialog.height()], "issues": []}
        else:
            screen = visual.capture(app, dialog, name, width, height)
        if parent:
            screen["wrapped_labels"] = {key: {"width": label.width(), "height": label.height(),
                "size_hint": label.sizeHint().height(), "minimum_size_hint": label.minimumSizeHint().height(),
                "height_for_width": label.heightForWidth(label.width()), "minimum_height": label.minimumHeight(),
                "maximum_height": label.maximumHeight(), "contents_height": label.contentsRect().height()}
                for key, label in (("model_paths", dialog.model_paths), ("storage_status", dialog.storage_status))}
            for key, measured in screen["wrapped_labels"].items():
                if measured["height"] < measured["height_for_width"]:
                    screen["issues"].append(f"{key} is clipped: {measured['height']}px available, {measured['height_for_width']}px required.")
        if screen["actual_size"][0] > 1920 or screen["actual_size"][1] > 900:
            screen["issues"].append("Runtime storage review exceeded its supported 1080p content target.")
        views.append(screen)

    try:
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            owner = VideoGenerationDialog(jobs, registry, settings, output / ("parent-" + theme))
            owner.positive.setPlainText("A synthetic paper boat drifting slowly on calm water")
            for key in ("source_root", "python_executable", "python_runtime_root", "workspace_root"):
                getattr(owner, key).setText(str(getattr(value.config, key)))
            owner.port.setValue(value.config.port)
            for slot, resource in zip(("transformer", "text_encoder", "vae"), value.resources):
                owner._models[slot] = resource.resource_id
            owner._refresh_model_displays()
            owner.model_paths.setText("\n".join(f"{row.role}: {row.archive_path}" for row in value.resources))
            owner._update_actions(); owner.show()
            capture(owner, "runtime_setup_" + theme, parent=True)
            owner._runtime_storage_state_changed(value.bound)
            handoff = SimpleNamespace(selected_status=value.bound, selected_config=value.bound_config,
                selected_lifecycle=SimpleNamespace())
            owner._runtime_storage_dialog = handoff
            owner._runtime_storage_finished(handoff, QDialog.DialogCode.Accepted)
            assert owner.positive.toPlainText() == "A synthetic paper boat drifting slowly on calm water"
            assert all(owner._model_locations[slot][1] == str(getattr(value.bound_config, slot).path)
                       for slot in ("transformer", "text_encoder", "vae"))
            assert owner.start_button.isEnabled() and not owner.prepare_storage_button.isEnabled()
            capture(owner, "runtime_prepared_" + theme, parent=True, bottom=True)
            owner._runtime_start_uncertain = True
            owner._runtime_storage_state_changed(replace(value.bound, state="uncertain",
                message="Startup was interrupted before positive stop evidence. Keep the exact reservation held."))
            owner._set_status("Runtime start is uncertain. Use Stop Runtime or Recover Model Preparation; no models were released.")
            owner._update_actions()
            assert not owner.start_button.isEnabled() and owner.recover_storage_button.isEnabled()
            capture(owner, "runtime_uncertain_" + theme, parent=True, bottom=True)
            # Display fixtures never own work. Bypass the product close workflow
            # so synthetic uncertain text cannot dispatch a real stop operation.
            QDialog.reject(owner); owner.deleteLater(); app.processEvents()
            if args.geometry_only: continue

            child = VideoRuntimePreparationDialog(jobs, registry, settings,
                config=value.config, storage_root=output / "synthetic-owner-container")
            child.show()
            capture(child, "storage_initial_" + theme)
            child._issued_review = SimpleNamespace(requirements=value.requirements)
            child._review = value.preview
            child._show_preview(); child._actions()
            capture(child, "storage_whole_set_" + theme)
            child._review = value.cleanup_preview
            child._show_preview(); child._actions()
            capture(child, "storage_least_used_" + theme)
            capture(child, "storage_least_used_exact_copies_" + theme, bottom=True)
            child.retained_locator = value.locator; child.locator_field.setText(str(value.locator))
            child._show_status(value.bound, config=value.bound_config); child._actions()
            assert child.use_button.isEnabled()
            capture(child, "storage_prepared_" + theme)
            child._show_status(replace(value.bound, state="recovery_required"), value.recovery); child._actions()
            assert child.recover_button.isEnabled() and not child.use_button.isEnabled()
            capture(child, "storage_recovery_" + theme)
            capture(child, "storage_recovery_exact_copies_" + theme, bottom=True)
            child._failed("Exact terminal witness is missing or inconsistent. Runtime ownership remains uncertain.")
            child._actions()
            capture(child, "storage_retained_error_" + theme)
            child.reject(); child.deleteLater(); app.processEvents()
    finally:
        jobs.shutdown()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="video-runtime-storage",
        fixture_boundary="Display-only synthetic descriptors; no runtime/model/source/API/native process work.",
        views=views, status="diagnostic" if args.geometry_only else "passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views),
        "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}))
    return 0 if report["status"] in {"passed", "diagnostic"} and not any(view["issues"] for view in views) else 1


if __name__ == "__main__":
    raise SystemExit(main())
