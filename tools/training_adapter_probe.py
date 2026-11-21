"""TRN-03 synthetic translation research; never a runnable trainer adapter.

Only in-memory candidate manifests are accepted. This module neither discovers
installations nor imports trainers, reads datasets, resolves resources or starts
processes. TOML/JSON round trips prove serialization, not trainer compatibility.
"""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from typing import Any

from core.training_configuration import TrainingConfiguration


PROBE_VERSION = "collectigen.trainer-translation-research-v1"
SNAPSHOTS = {
    "sd-scripts": "6721028c79ee85a78b3a06dfd8954dae310a1cce",
    "onetrainer": "41ddeff34f7a6701ddb62a0e04a805ab40b461bf",
}


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def fingerprint(value: object) -> str:
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def _flat_toml(values: dict[str, object]) -> str:
    # This deliberately supports only the scalar settings used by the probe.
    lines = []
    for key, value in values.items():
        if type(value) not in {str, int, float, bool}:
            raise ValueError("Research TOML contains a non-scalar setting.")
        lines.append(f"{_json(key)} = {_json(value)}")
    return "\n".join(lines) + "\n"


def preview_manifest(manifest: dict[str, Any], adapter: str) -> dict[str, Any]:
    """Keep every neutral field while demonstrating a partial config projection.

    NOT a validator of an untrusted package or an execution-ready plan. Production
    consumers must use the package verifier and the future MOD-01/TRN-04 gates.
    Unknown neutral configuration fields fail through the existing strict reader;
    unknown evidence fields remain intact in the companion manifest.
    """
    if adapter not in SNAPSHOTS:
        raise ValueError("Unknown research adapter.")
    if manifest.get("kind") != "collectigen_training_candidate_plan" or manifest.get("schema_version") != 5:
        raise ValueError("The probe expects a current candidate manifest.")
    config = TrainingConfiguration.from_dict(manifest.get("training_configuration"))
    held = [
        "research_only_no_trainer_parser_or_execution_validation",
        "base_resource_components_and_environment_unresolved",
        "output_reservation_and_verification_not_implemented",
        "tokenizer_semantics_require_measurement",
        "rank_alpha_optimizer_scheduler_and_trained_modules_require_explicit_recipe",
        "output_format_and_output_dtype_require_explicit_recipe",
    ]
    if config.target_model_family.casefold() != "sdxl" or config.output_kind != "lora":
        held.append("family_or_method_outside_research_scope")
    if config.target_model_version not in {"", "1.0", "base-1.0"}:
        held.append("target_version_requires_separate_capability_evidence")
    if config.crop_policy == "none":
        held.append("no_crop_requires_exact_trainer_bucket_geometry_verification")
    if config.regularization_policy != "none":
        held.append("regularization_semantics_not_translated")
    candidates = manifest.get("candidates", [])
    role_ids = {
        role: [row["stable_id"] for row in candidates if row.get("decision") == "include" and row.get("role") == role]
        for role in ("training", "validation", "holdout")
    }
    if role_ids["validation"] or role_ids["holdout"]:
        held.append("evaluation_roles_retained_separately_not_sent_to_training")
    if not manifest.get("package_ready"):
        held.append("neutral_package_readiness_not_satisfied")

    dispositions: dict[str, dict[str, str]] = {}
    neutral = config.to_dict()
    for section, value in neutral.items():
        # Recommendations and provenance are preserved as complete values.
        fields = value.keys() if isinstance(value, dict) else (None,)
        for field in fields:
            path = f"{section}.{field}" if field else section
            dispositions[path] = {"status": "retained", "reason": "Preserved in the exact companion manifest; no trainer setting inferred."}

    def mark(path: str, status: str, reason: str) -> None:
        if path not in dispositions:
            raise ValueError(f"Research mapping references a missing field: {path}")
        dispositions[path] = {"status": status, "reason": reason}

    if "family_or_method_outside_research_scope" in held or "target_version_requires_separate_capability_evidence" in held:
        mark("target.model_family", "unsupported", "This probe covers SDXL 1.0 LoRA only; catalog awareness does not establish support.")
        mark("expected_output.kind", "unsupported", "No alternative family or method configuration is emitted.")
        payload: dict[str, object] = {}
        dataset: dict[str, object] = {}
    elif adapter == "sd-scripts":
        payload = {
            "max_train_epochs": config.epochs,
            "gradient_accumulation_steps": config.gradient_accumulation,
            "learning_rate": config.learning_rate,
            "mixed_precision": {"float32": "no"}.get(config.precision, config.precision),
            "seed": config.seed,
        }
        dataset = {
            "resolution": config.target_resolution,
            "batch_size": config.batch_size,
            "enable_bucket": config.bucket_policy == "aspect_ratio",
            "bucket_no_upscale": not config.allow_upscale,
            "subsets": [{
                "image_dir": "__SYNTHETIC_PACKAGE__/training",
                "num_repeats": config.repeats,
                "caption_extension": ".txt",
                "shuffle_caption": False,
                "enable_wildcard": False,
                "random_crop": False,
                "flip_aug": False,
                "color_aug": False,
            }],
        }
        if config.bucket_policy == "square" and not config.allow_upscale:
            held.append("sd_scripts_no_upscale_requires_bucket_mode")
        mark("image_preparation.allow_upscale", "approximated", "bucket_no_upscale applies in bucket mode; geometry and quantization still require verification.")
    else:
        payload = {
            "__version": 11,
            "model_type": "STABLE_DIFFUSION_XL_10_BASE",
            "training_method": "LORA",
            "epochs": config.epochs,
            "batch_size": config.batch_size,
            "gradient_accumulation_steps": config.gradient_accumulation,
            "learning_rate": config.learning_rate,
            "train_dtype": {"bf16": "BFLOAT_16", "fp16": "FLOAT_16", "float32": "FLOAT_32"}[config.precision],
            "resolution": str(config.target_resolution),
            "aspect_ratio_bucketing": config.bucket_policy == "aspect_ratio",
        }
        dataset = {"concepts": [{
            "__version": 2,
            "path": "__SYNTHETIC_PACKAGE__/training",
            "type": "STANDARD",
            "enabled": True,
            "include_subdirectories": False,
            "balancing": config.repeats,
            "balancing_strategy": "REPEATS",
            "seed": config.seed,
            "text": {"prompt_source": "sample", "enable_tag_shuffling": False},
            "image": {"enable_crop_jitter": False, "enable_random_flip": False},
        }]}
        payload["concepts"] = deepcopy(dataset["concepts"])
        if not config.allow_upscale:
            held.append("onetrainer_native_no_upscale_equivalence_unverified")
        mark("image_preparation.allow_upscale", "unsupported", "No exact native no-upscale mapping established; per-image resolution changes need a separate preview.")
        mark("optimization_request.seed", "approximated", "Concept seed is not proof of equal training RNG or reproducibility across trainers.")

    if payload:
        for path in ("weighting.epochs", "weighting.repeats", "optimization_request.batch_size", "optimization_request.gradient_accumulation", "optimization_request.learning_rate"):
            mark(path, "translated", "Numeric request retained in the named trainer field; equal values do not prove equal training behavior.")
        for path in ("image_preparation.target_resolution", "image_preparation.bucket_policy", "optimization_request.precision"):
            mark(path, "approximated", "Trainer-specific geometry or compute semantics; output storage precision remains a separate decision.")
        if adapter == "sd-scripts":
            mark("optimization_request.seed", "translated", "Seed value is retained; cross-device or cross-trainer equivalence is unproven.")
        mark("image_preparation.crop_policy", "unsupported" if config.crop_policy == "none" else "approximated", "Disabling random crop is not a guarantee of zero crop; inspect exact bucket geometry.")
        mark("captions.max_tokens", "unsupported", "A neutral limit is not equivalent to trainer CLIP chunks or text-encoder sequence length.")
        mark("expected_output.kind", "approximated", "LoRA intent still needs an explicit compatible output namespace and storage dtype; trainer defaults are not accepted.")
        mark("captions.prefix_policy", "retained", "Use the package renderer once; do not append trigger/class terms again in the trainer.")
        mark("weighting.validation_policy", "unsupported", "Preserve explicit role identities; random trainer splits cannot replace the reviewed split.")

    return {
        "probe_version": PROBE_VERSION,
        "adapter": adapter,
        "source_revision": SNAPSHOTS[adapter],
        "execution_ready": False,
        "trainer_parser_checked": False,
        "held": held,
        "neutral_manifest_sha256": fingerprint(manifest),
        "neutral_manifest": deepcopy(manifest),
        "role_identities": role_ids,
        "dispositions": dispositions,
        "configuration_fragment": payload,
        "dataset_fragment": dataset,
        "serialized_configuration": _flat_toml(payload) if adapter == "sd-scripts" else _json(payload),
        # sd-scripts also accepts JSON dataset configuration. OT embeds concepts.
        "serialized_dataset": _json({"datasets": [dataset]} if adapter == "sd-scripts" and dataset else dataset),
        "tool_specific_required": ["rank", "alpha", "optimizer", "scheduler", "trained_modules", "output_format", "output_dtype", "checkpoint_policy"],
    }
