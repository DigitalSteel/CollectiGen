"""Explicit local Anima Base trial runner. No resource discovery or downloads.

Only ``run-trial`` starts a native job. Use a generated-data package and a fresh
workspace below --synthetic-root. One retained verified two-step trial is the
minimum evidence for a curated, path-free native proof. Ordinary admission uses
the fixed application profile and does not reopen this development workspace;
quality stays unmeasured.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry
from core.training_anima import AnimaSelection, AnimaSettings, AnimaTrainingService
from core.training_source_io import _assert_unredirected


def _path(value):
    path = Path(value)
    if not path.is_absolute():
        raise argparse.ArgumentTypeError("Select an absolute local path.")
    return path.absolute()


def _selection(options):
    return AnimaSelection(options.package, options.source, options.environment,
        options.python_base, options.environment_inventory, options.python_base_inventory)


def _settings(options):
    return AnimaSettings(max_steps=options.steps, resolution=options.resolution,
        rank=options.rank, seed=options.seed, learning_rate=options.learning_rate,
        timeout_seconds=options.timeout_seconds, batch_size=options.batch_size,
        gradient_accumulation=options.gradient_accumulation, repeats=options.repeats)


def _contained(path: Path, boundary: Path):
    _assert_unredirected(path)
    _assert_unredirected(boundary)
    if not path.is_relative_to(boundary) or path == boundary:
        raise ValueError("The trial package and workspace must be inside the explicit synthetic root.")


def _parser():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("prepare-fixture", "preview-trial", "run-trial", "verify-trial", "qualify"):
        item = sub.add_parser(action)
        item.add_argument("--registry", type=_path, required=True)
        if action == "prepare-fixture":
            item.add_argument("--synthetic-root", type=_path, required=True)
            item.add_argument("--source", type=_path, required=True)
            item.add_argument("--environment", type=_path, required=True)
            item.add_argument("--python-base", type=_path, required=True)
            item.add_argument("--base-model", type=_path, required=True)
            item.add_argument("--qwen-model", type=_path, required=True)
            item.add_argument("--vae-model", type=_path, required=True)
            item.add_argument("--resolution", type=int, default=256)
        if action in {"preview-trial", "run-trial"}:
            for name in ("package", "source", "environment", "python-base",
                         "environment-inventory", "python-base-inventory"):
                item.add_argument("--" + name, type=_path, required=True)
            item.add_argument("--steps", type=int, default=2)
            item.add_argument("--resolution", type=int, default=256)
            item.add_argument("--rank", type=int, default=4)
            item.add_argument("--seed", type=int, default=42)
            item.add_argument("--learning-rate", type=float, default=2e-5)
            item.add_argument("--batch-size", type=int, default=1)
            item.add_argument("--gradient-accumulation", type=int, default=1)
            item.add_argument("--repeats", type=int, default=1)
            item.add_argument("--timeout-seconds", type=int, default=1200)
        if action == "run-trial":
            item.add_argument("--synthetic-root", type=_path, required=True)
            item.add_argument("--work-root", type=_path, required=True)
            item.add_argument("--name", required=True)
            item.add_argument("--confirm-fingerprint", required=True)
            item.add_argument("--trial-receipt", type=_path, required=True)
        if action == "verify-trial":
            item.add_argument("--trial-receipt", type=_path, required=True)
        if action == "qualify":
            item.add_argument("--trial-receipt", type=_path, required=True)
            item.add_argument("--qualification-receipt", type=_path, required=True)
    return parser


def prepare_fixture(options):
    """Write only a fresh isolated fixture and registry; originals stay read-only."""
    from dataclasses import replace
    from PIL import Image
    from core import (ImageRecord, LibraryImageIdentity, TagDatabase,
        TrainingCandidateSelectionService, TrainingGoal, TrainingPackageService,
        TrainingPermissionDisposition)
    from core.model_resource_registry import inspect_model_resource
    from core.training_anima import BASE_ID, QWEN_ID, VAE_ID
    from core.training_file_inventory import SoftwareInventoryService
    from core.export_profile import ExportProfile

    root = options.synthetic_root
    _assert_unredirected(root)
    if options.registry != root / "model-registry.json":
        raise ValueError("The fixture registry must be the exact synthetic-root/model-registry.json path.")
    if options.resolution not in {256, 384, 512}:
        raise ValueError("Choose a supported Anima trial resolution.")
    root.mkdir(exist_ok=False)
    def progress(phase):
        print(json.dumps({"status": "preparing_fixture", "phase": phase}, sort_keys=True),
            file=sys.stderr, flush=True)
    images = []
    for index in range(2):
        path = root / "source-images" / f"generated-{index}.png"
        path.parent.mkdir(exist_ok=True)
        Image.new("RGB", (options.resolution, options.resolution),
            (40 + 30 * index, 70, 110)).save(path)
        record = ImageRecord(path)
        record.annotation.sdxl_tags = ["synthetic geometric form", f"generated trial sample {index}"]
        record.modified = True
        record.save_sidecar(force=True)
        images.append(path)
    progress("generated_sources")
    tags = TagDatabase(root / "tags.json")
    candidates = TrainingCandidateSelectionService(tags)
    profile = replace(ExportProfile(), profile_id="collectigen.anima.synthetic-trial",
        target_model_family="Anima", target_model_version="Base v1.0")
    goal = TrainingGoal("Synthetic Anima adapter qualification", kind="concept",
        target_model_family="Anima", target_model_version="Base v1.0", base_model_id=BASE_ID)
    identities = {path: LibraryImageIdentity("synthetic-trial", path.name) for path in images}
    plan = candidates.plan(images, goal, profile=profile, identities=identities)
    configuration = replace(plan.configuration, target_model_family="Anima",
        target_model_version="Base v1.0", base_model_id=BASE_ID,
        target_resolution=options.resolution, output_kind="lora",
        batch_size=1, gradient_accumulation=1, repeats=1, learning_rate=2e-5,
        override_reason="Bounded generated-data Anima adapter qualification at the selected resolution.")
    plan = candidates.apply_configuration(plan, configuration)
    plan = candidates.apply_permission_disposition(plan,
        TrainingPermissionDisposition("proceed", "Generated in this isolated fixture for one local trial.", True))
    packages = TrainingPackageService(tags)
    package = packages.preview(plan, root / "package")
    if not package.ready:
        raise ValueError("The synthetic Anima package is not ready: " +
            ",".join(issue.code for issue in package.issues))
    result = packages.apply(package, package.decision.execution())
    if result.status != "created" or result.verification is None or not result.verification.valid:
        raise ValueError("The synthetic Anima package failed canonical publication.")
    progress("canonical_package_verified")
    registry = ModelResourceRegistry(options.registry)
    for path, expected, role in ((options.base_model, BASE_ID, "unet"),
                                 (options.qwen_model, QWEN_ID, "text_encoder"),
                                 (options.vae_model, VAE_ID, "vae")):
        inspection = inspect_model_resource(path)
        if inspection.resource_id != expected:
            raise ValueError("A selected model does not match the exact approved Anima identity.")
        registry.register(inspection, role=role, family="Anima",
            expected_registry=registry.snapshot()[1], source="Exact local trial selection")
        progress("model_" + role + "_registered")
    inventory = SoftwareInventoryService()
    for selected, name in ((options.environment, "environment-inventory.json"),
                           (options.python_base, "python-base-inventory.json")):
        receipt = inventory.capture(selected)
        SoftwareInventoryService.save(receipt, root / name)
        inventory.verify(selected, root / name)
        progress(name.removesuffix(".json") + "_verified")
    print(json.dumps({"status": "fixture_ready", "package_verified": True,
        "selected_models_registered": 3, "synthetic_images": 2,
        "resolution": options.resolution}, sort_keys=True))
    return 0


def main(argv=None):
    options = _parser().parse_args(argv)
    if options.action == "prepare-fixture":
        return prepare_fixture(options)
    service = AnimaTrainingService(ModelResourceRegistry(options.registry))
    if options.action == "preview-trial":
        preview = service.preview_trial(_selection(options), _settings(options))
        print(json.dumps({"ready": preview.ready, "fingerprint": preview.fingerprint,
            "issues": preview.issues}, sort_keys=True))
        return 0 if preview.ready else 2
    if options.action == "run-trial":
        if options.steps < 2:
            raise ValueError("A qualification trial needs at least two training steps.")
        _contained(options.package, options.synthetic_root)
        _contained(options.work_root, options.synthetic_root)
        _contained(options.trial_receipt, options.synthetic_root)
        if options.work_root == options.package or options.work_root.is_relative_to(options.package):
            raise ValueError("The job workspace must be outside the immutable package.")
        preview = service.preview_trial(_selection(options), _settings(options))
        if not preview.ready or preview.fingerprint != options.confirm_fingerprint:
            raise ValueError("The exact Anima trial preview is not ready or changed.")
        options.work_root.mkdir(exist_ok=False)
        prepared = service.prepare_trial(preview, options.work_root, options.name)
        jobs = BackgroundJobManager()
        try:
            outcome = service.execute(prepared, prepared.plan.fingerprint, jobs)
        finally:
            jobs.shutdown(wait=True)
        verified = service.verify_result(prepared, outcome)
        service.record_trial(verified, options.trial_receipt)
        print(json.dumps({"status": "verified_trial", "output_id": verified.output_id,
            "run_id": prepared.plan.run_id, "quality": verified.quality}, sort_keys=True))
        return 0
    if options.action == "verify-trial":
        verified = service.verify_trial(options.trial_receipt)
        print(json.dumps({"status": "verified_trial", "output_id": verified.output_id,
            "run_id": verified.prepared.plan.run_id, "quality": verified.quality}, sort_keys=True))
        return 0
    service.qualify(options.trial_receipt, options.qualification_receipt)
    print(json.dumps({"status": "curated_aggregate_evidence_published",
        "ordinary_admission": "subject_to_current_exact_reverification",
        "development_trial_path_required_for_ordinary_admission": False,
        "quality": "unmeasured"}, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, InterruptedError) as exc:
        print(json.dumps({"status": "held", "reason": str(exc)}, sort_keys=True), file=sys.stderr)
        raise SystemExit(2) from None
