"""Joined synthetic 10,000-image training review without native GPU work.

The package template is produced and verified by the real package service.  The
scale portion expands that verified schema in memory so the test exercises the
real execution-dataset and adapter projections without creating 20,000 duplicate
files.  Native trainer work and output verification remain explicit stubs; this
is a responsiveness/authority regression, not a throughput or quality claim.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import hashlib
from threading import Event, get_ident
import time
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QWidget

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ResourceResolution
from core.training_adapter_preview import SdScriptsSdxlLoraPreviewService, SdxlLoraRecipe
from core.training_configuration import TrainingConfiguration
from core.training_execution import TrainingExecutionOutcome
from core.training_execution_dataset import package_pairs
from core.training_package import TrainingPackageService
from core.training_process import TrainingProcessResult, _bytes
from qt_app.training_adapter_preview_dialog import TrainingAdapterPreviewDialog
from qt_app.training_workflow_controller import TrainingWorkflowController
from test_training_run_dialog import prepared, settle
from training_adapter_fixtures import adapter_package


IMAGE_COUNT = 10_000


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _scaled_package(tmp_path):
    """Expand one real verified package into exact, unique projected records."""
    template_root = tmp_path / "template"
    template_root.mkdir()
    result, registry, _base = adapter_package(template_root, count=1)
    manifest = deepcopy(result.verification.manifest)
    source_item = manifest["package_plan"]["items"][0]
    source_image = next(row for row in manifest["artifacts"] if row["path"] == source_item["image_path"])
    source_caption = next(row for row in manifest["artifacts"] if row["path"] == source_item["caption_path"])
    source_candidate = manifest["candidate_plan"]["candidates"][0]
    items, artifacts, candidates = [], [], []
    role_counts = {"training": 0, "validation": 0, "holdout": 0}

    for index in range(IMAGE_COUNT):
        role = "validation" if index % 10 == 8 else "holdout" if index % 10 == 9 else "training"
        role_counts[role] += 1
        stable_id = f"synthetic:scale-image-{index:05d}.png"
        artifact_id = TrainingPackageService._artifact_id(stable_id)
        image_path = f"images/{role}/{artifact_id}.png"
        caption_path = f"images/{role}/{artifact_id}.txt"
        caption = f"hero, exact_pose_{index:05d}"

        item = deepcopy(source_item)
        item.update(stable_id=stable_id, role=role, artifact_id=artifact_id,
                    image_path=image_path, caption_path=caption_path, caption=caption,
                    caption_sha256=_sha(caption.encode("utf-8")))
        item["transform"]["stable_id"] = stable_id
        items.append(item)

        image = deepcopy(source_image)
        image.update(path=image_path, role=role, stable_id=stable_id, artifact_id=artifact_id)
        image["transform"]["stable_id"] = stable_id
        artifacts.append(image)

        caption_record = deepcopy(source_caption)
        raw_caption = (caption + "\n").encode("utf-8")
        caption_record.update(path=caption_path, role=role, stable_id=stable_id,
                              artifact_id=artifact_id, size=len(raw_caption),
                              sha256=_sha(raw_caption), canonical_caption=caption,
                              canonical_caption_sha256=_sha(caption.encode("utf-8")),
                              package_caption=caption, character_count=len(caption),
                              whitespace_piece_count=len(caption.split()))
        artifacts.append(caption_record)

        candidate = deepcopy(source_candidate)
        candidate.update(stable_id=stable_id, role=role, caption=caption,
                         caption_sha256=_sha(caption.encode("utf-8")))
        candidates.append(candidate)

    manifest["package_plan"]["items"] = items
    manifest["artifacts"] = artifacts
    manifest["candidate_plan"]["candidates"] = candidates
    manifest["counts"].update(included_images=IMAGE_COUNT, excluded_images=0,
                              artifacts=len(artifacts), **role_counts)
    manifest["candidate_plan"]["counts"].update(
        included=IMAGE_COUNT, excluded=0, blocking=0, not_processed=0, **role_counts)
    scaled = replace(result.verification, manifest=manifest,
                     package_fingerprint=_sha(_bytes(manifest)), artifact_count=len(artifacts))
    return scaled, registry, role_counts


class _NativeBoundary:
    """A stopped native owner; independent output verification is deliberately absent."""
    reports_process_invocation = True

    def __init__(self, *, wait=False):
        self.wait = wait
        self.calls = []
        self.entered, self.release, self.cancel_seen = Event(), Event(), Event()

    def execute(self, plan, contract, fingerprint, jobs, registry, *, expected_registry,
                should_cancel, progress_callback, invocation_observer):
        del jobs, registry
        self.calls.append((plan.run_id, fingerprint, expected_registry, get_ident()))
        invocation_observer()
        progress_callback({"state": "starting", "optimizer_step": 0,
                           "max_train_steps": contract["result_binding"]["expected_final_step"]})
        self.entered.set()
        while self.wait and not self.release.is_set():
            if should_cancel():
                self.cancel_seen.set()
                break
            time.sleep(.005)
        cancelled = should_cancel()
        status = "cancelled" if cancelled else "exited_unverified"
        process = TrainingProcessResult(status, plan.destination, "Generated stopped native boundary.",
                                        None if cancelled else 0, True, "e" * 64)
        return TrainingExecutionOutcome(
            "cancelled" if cancelled else "verification_required", plan.destination,
            "Training was cancelled; no output was registered." if cancelled else
            "The trainer stopped; independent output verification is required before registration.",
            process,
        )


def _run_contract(tmp_path, scaled, role_counts):
    plan, contract = prepared(tmp_path, images=IMAGE_COUNT)
    contract["package"] = {"path": str(scaled.destination),
                           "fingerprint": scaled.package_fingerprint}
    contract["review"]["images"] = {"count": IMAGE_COUNT, "roles": dict(role_counts)}
    return replace(plan, preview_fingerprint=_sha(_bytes(contract))), contract


def test_joined_ten_thousand_image_review_is_bounded_stale_safe_and_unregistered(
        qt_test_scope, tmp_path, record_property):
    started = time.perf_counter()
    scaled, registry, role_counts = _scaled_package(tmp_path)
    pairs = package_pairs(scaled.destination, scaled.manifest)
    assert len(pairs) == role_counts["training"] == 8_000
    assert all(row["item"]["role"] == "training" for row in pairs.values())

    config = TrainingConfiguration.from_dict(scaled.manifest["training_configuration"])
    resolved = registry.resolve(config.base_model_id, role="checkpoint", family="SDXL")
    assert isinstance(resolved, ResourceResolution) and resolved.status == "identity_verified"
    preview = SdScriptsSdxlLoraPreviewService._build_verified(
        scaled, config, resolved, SdxlLoraRecipe())
    projection_seconds = time.perf_counter() - started
    record_property("projection_seconds", f"{projection_seconds:.6f}")
    record_property("scale_limitations",
                    "verified real package template; 10,000 unique schema records projected in memory; native GPU and output verification stubbed")
    assert projection_seconds < 30
    assert len(preview.images) == IMAGE_COUNT
    assert {role: sum(row.role == role for row in preview.images) for role in role_counts} == role_counts
    for index in (0, 5_678, 9_999):
        row = preview.images[index]
        assert row.stable_id.endswith(f"{index:05d}.png")
        assert row.caption == f"hero, exact_pose_{index:05d}"
        if row.role == "training":
            assert pairs[str(scaled.destination / row.image_path)]["caption"]["package_caption"] == row.caption
        else:
            assert str(scaled.destination / row.image_path) not in pairs

    checks = 0
    def cancel_projection():
        nonlocal checks
        checks += 1
        return checks > 100
    with pytest.raises(InterruptedError):
        SdScriptsSdxlLoraPreviewService._build_verified(
            scaled, config, resolved, SdxlLoraRecipe(), should_cancel=cancel_projection)

    jobs = BackgroundJobManager()
    try:
        class PreparedPreview:
            def preview(self, *_args, **_kwargs):
                return preview

        ui_started = time.perf_counter()
        preview_dialog = TrainingAdapterPreviewDialog(
            scaled, registry, jobs, service=PreparedPreview(), availability=lambda *_: True)
        qt_test_scope.show(preview_dialog, size=(1080, 790))
        settle(qt_test_scope, lambda: preview_dialog._task is None)
        record_property("preview_ui_seconds", f"{time.perf_counter() - ui_started:.6f}")
        assert preview_dialog.images.topLevelItemCount() == 100
        assert len(preview_dialog.findChildren(QWidget)) < 250
        assert preview_dialog.width() <= 1920 and preview_dialog.height() <= 1080
        preview_dialog.next.click()
        assert preview_dialog.images.topLevelItem(0).text(0) == preview.images[100].image_path
        preview_dialog.search.setText(preview.images[-1].stable_id)
        assert preview_dialog.images.topLevelItemCount() == 1
        preview_dialog.images.setCurrentItem(preview_dialog.images.topLevelItem(0))
        assert preview.images[-1].caption in preview_dialog.caption._text

        plan, contract = _run_contract(tmp_path / "run-normal", scaled, role_counts)
        native = _NativeBoundary()
        parent = QWidget(); qt_test_scope.show(parent)
        controller = TrainingWorkflowController(jobs, parent, run_service=native)
        registered = []
        controller.resourceRegistered.connect(registered.append)
        run = controller._run(SimpleNamespace(plan=plan, contract=contract), scaled,
                              registry, SdxlLoraRecipe(), {})
        qt_test_scope.show(run, size=(940, 760))
        run.start_button.click()
        settle(qt_test_scope, lambda: run._task is None)
        assert len(native.calls) == 1 and run._state == "verification_required"
        assert run.verify_button.isEnabled() and not registered
        assert "10,000 selected images" in run.scope.text()
        assert run.width() <= 1920 and run.height() <= 1080

        stale_plan, stale_contract = _run_contract(tmp_path / "run-stale", scaled, role_counts)
        stale_native = _NativeBoundary()
        stale = TrainingWorkflowController(jobs, parent, run_service=stale_native)._run(
            SimpleNamespace(plan=stale_plan, contract=stale_contract), scaled,
            registry, SdxlLoraRecipe(), {})
        qt_test_scope.show(stale, size=(940, 760))
        stale.contract["recipe"]["configuration"]["network_dim"] = 64
        stale.start_button.click()
        settle(qt_test_scope, lambda: stale._task is None)
        assert not stale_native.calls and stale._state == "failed"

        cancel_plan, cancel_contract = _run_contract(tmp_path / "run-cancel", scaled, role_counts)
        cancelling_native = _NativeBoundary(wait=True)
        cancelling = TrainingWorkflowController(jobs, parent, run_service=cancelling_native)._run(
            SimpleNamespace(plan=cancel_plan, contract=cancel_contract), scaled,
            registry, SdxlLoraRecipe(), {})
        qt_test_scope.show(cancelling, size=(940, 760))
        cancelling.start_button.click()
        assert cancelling_native.entered.wait(2)
        cancelling.cancel_button.click()
        settle(qt_test_scope, cancelling_native.cancel_seen.is_set)
        cancelling_native.release.set()
        settle(qt_test_scope, lambda: cancelling._task is None)
        assert cancelling._state == "cancelled" and not registered
    finally:
        jobs.shutdown()
