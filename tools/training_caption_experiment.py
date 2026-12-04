"""Run the checked-in, trainer-independent TRN-02 caption experiment.

This is deliberately a synthetic research harness.  It does not discover a
library, load a model or tokenizer, create images, or make a training-quality
claim.  The Anima profile below is an experiment snapshot, not a product preset
or a declaration of trainer support.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

# Direct ``python tools/...`` execution otherwise puts only ``tools/`` on the
# import path.  The harness still reads only its explicit fixture.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.annotation import ImageAnnotation
from core.export_profile import ExportProfile, export_profile_by_id
from core.tag_database import TagDatabase


FIXTURE_PATH = ROOT / "tests" / "fixtures" / "training_caption_experiment.json"
EXPERIMENT_VERSION = "collectigen.training-caption-experiment-v1"
MAX_FIXTURE_BYTES = 256_000
MAX_CASES = 64
MAX_EXPOSURES = 12
MAX_VARIANT_CHARACTERS = 20_000


def _canonical_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _fingerprint(value: object) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _caption_sha256(value: str) -> str:
    """Hash exact UTF-8 caption bytes, matching the candidate-plan contract."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _profile_snapshots() -> tuple[ExportProfile, ExportProfile]:
    sdxl = export_profile_by_id("collectigen.sdxl.tags-only")
    anima = ExportProfile(
        profile_id="research.trn02.anima-base-v1.0-mixed",
        version=6,
        format_version=6,
        name="Research-only Anima-Base-v1.0 mixed captions",
        description=(
            "Synthetic TRN-02 comparison only; not a trainer preset or supported "
            "Anima integration."
        ),
        target_model_family="Anima",
        target_model_version="Base-v1.0",
        training_objective="research-only mixed-caption comparison",
        caption_strategy="sdxl_tags_then_plain_language",
        vocabulary_assumptions=("Synthetic fixture facts only",),
        adapter_assumptions=("No trainer adapter",),
        token_budget=None,
        trigger_policy="No automatic trigger insertion",
    )
    return sdxl, anima


def _research_knowledge(case: Mapping[str, Any]) -> TagDatabase | None:
    """Return a non-persistent knowledge fixture only for an explicit case."""
    if case.get("knowledge_fixture") != "alias-canonicalization":
        return None
    path = ROOT / "__trn02_synthetic_knowledge_never_written__.json"
    if path.exists():
        raise RuntimeError("The synthetic knowledge sentinel must not exist on disk.")
    knowledge = TagDatabase(path)
    canonical = knowledge.add_known_tag("blue striped shirt", category="clothing")
    canonical.aliases.append("azure striped shirt")
    knowledge._rebuild_lookup()
    return knowledge


def _projection_case(case: Mapping[str, Any], profile: ExportProfile) -> dict[str, object]:
    annotation = ImageAnnotation.from_dict(
        deepcopy(dict(case["annotation"])), f"{case['id']}.synthetic"
    )
    before = annotation.to_dict()
    projection = profile.project(annotation, knowledge=_research_knowledge(case))
    after = annotation.to_dict()
    if before != after:
        raise RuntimeError(f"Projection mutated synthetic Image Knowledge for {case['id']!r}.")
    return {
        "caption": projection.render(profile.separator),
        "caption_sha256": _caption_sha256(projection.render(profile.separator)),
        "projection_decisions": [decision.to_dict() for decision in projection.decisions],
        "knowledge_unchanged": True,
        "knowledge_before_sha256": _fingerprint(before),
        "knowledge_after_sha256": _fingerprint(after),
    }


def _valid_description_variant(
    variant: Mapping[str, Any], expected_ids: tuple[str, ...],
) -> bool:
    """IDs are ordered fixture assertions; set equality would hide bad bindings."""
    return bool(str(variant.get("text") or "").strip()) and len(
        str(variant.get("text") or "")
    ) <= MAX_VARIANT_CHARACTERS and tuple(
        variant.get("semantic_fact_ids", ())
    ) == expected_ids


def _description_experiment(cases: list[Mapping[str, Any]], seed: int, exposures: int) -> dict[str, object]:
    canonical_schedule: list[dict[str, object]] = []
    rotation_schedule: list[dict[str, object]] = []
    rejected: list[dict[str, str]] = []
    excluded_duplicates: list[str] = []
    accepted_ids: set[str] = set()
    randomizer = random.Random(seed)

    for case in cases:
        case_id = str(case["id"])
        experiment = case.get("description_experiment", {})
        if not isinstance(experiment, Mapping):
            raise ValueError(f"Description experiment must be an object for {case_id!r}.")
        if case.get("duplicate_of"):
            excluded_duplicates.append(case_id)
            continue
        canonical = experiment.get("canonical")
        if canonical is None:
            continue
        if not isinstance(canonical, Mapping):
            raise ValueError(f"Canonical description must be an object for {case_id!r}.")
        raw_ids = case.get("semantic_fact_ids", ())
        if (
            not isinstance(raw_ids, list) or not raw_ids
            or any(not isinstance(value, str) or not value.strip() for value in raw_ids)
            or len(set(raw_ids)) != len(raw_ids)
        ):
            raise ValueError(f"Declared semantic fact IDs must be an ordered unique list for {case_id!r}.")
        expected = tuple(raw_ids)
        if not _valid_description_variant(canonical, expected):
            raise ValueError(f"Canonical description does not match declared fact IDs for {case_id!r}.")
        valid: list[Mapping[str, Any]] = [canonical]
        for variant in experiment.get("verified_paraphrases", []):
            if not isinstance(variant, Mapping):
                raise ValueError(f"Description paraphrase must be an object for {case_id!r}.")
            if _valid_description_variant(variant, expected):
                valid.append(variant)
            else:
                raise ValueError(f"Verified paraphrase does not match declared fact IDs for {case_id!r}.")
        negative_controls = experiment.get("negative_controls", [])
        if not isinstance(negative_controls, list):
            raise ValueError(f"Negative controls must be a list for {case_id!r}.")
        for variant in negative_controls:
            if not isinstance(variant, Mapping):
                raise ValueError(f"Negative control must be an object for {case_id!r}.")
            if _valid_description_variant(variant, expected):
                raise ValueError(f"Negative control unexpectedly matches declared fact IDs for {case_id!r}.")
            rejected.append({
                "case_id": case_id,
                "variant_id": str(variant.get("id") or "unnamed"),
                "reason": "Rejected: declared semantic fact IDs do not exactly match the image's declared facts.",
            })
        if not valid:
            raise ValueError(f"No verified description variant for {case_id!r}.")
        accepted_ids.add(case_id)
        for exposure in range(exposures):
            canonical_schedule.append({
                "case_id": case_id,
                "exposure": exposure + 1,
                "variant_id": str(canonical.get("id") or "canonical"),
                "caption": str(canonical["text"]),
                "semantic_fact_ids": list(expected),
            })
            variant = valid[randomizer.randrange(len(valid))]
            rotation_schedule.append({
                "case_id": case_id,
                "exposure": exposure + 1,
                "variant_id": str(variant.get("id") or "canonical"),
                "caption": str(variant["text"]),
                "semantic_fact_ids": list(expected),
            })

    def wording_diversity(schedule: list[dict[str, object]]) -> int:
        return len({str(item["caption"]) for item in schedule})

    expected_total = len(accepted_ids) * exposures
    if len(canonical_schedule) != expected_total or len(rotation_schedule) != expected_total:
        raise RuntimeError("Description schedules lost or added an image exposure.")
    return {
        "seed": seed,
        "exposures_per_nonduplicate_image": exposures,
        "included_case_ids": sorted(accepted_ids),
        "excluded_duplicate_image_controls": sorted(excluded_duplicates),
        "canonical_schedule": canonical_schedule,
        "rotation_schedule": rotation_schedule,
        "canonical_lexical_wording_diversity": wording_diversity(canonical_schedule),
        "rotation_lexical_wording_diversity": wording_diversity(rotation_schedule),
        "equal_per_image_exposure_totals": True,
        "no_variant_concatenation": True,
        "rejected_negative_controls": rejected,
        "unmeasured_effects": [
            "image fidelity", "concept fidelity", "prompt-wording flexibility",
            "leakage", "overfitting", "training quality", "effective trainer weighting",
        ],
    }


def run_experiment(fixture_path: Path = FIXTURE_PATH) -> dict[str, object]:
    """Return a deterministic report for one explicit checked-in fixture."""
    with Path(fixture_path).open("rb") as stream:
        raw = stream.read(MAX_FIXTURE_BYTES + 1)
    if len(raw) > MAX_FIXTURE_BYTES:
        raise ValueError(f"Synthetic fixture exceeds the {MAX_FIXTURE_BYTES:,}-byte bound.")
    fixture = json.loads(raw.decode("utf-8"))
    cases = fixture.get("cases")
    if not isinstance(cases, list) or not 16 <= len(cases) <= MAX_CASES:
        raise ValueError(f"The synthetic fixture must contain 16 through {MAX_CASES} cases.")
    if len({case.get("id") for case in cases if isinstance(case, Mapping)}) != len(cases):
        raise ValueError("Synthetic case IDs must be unique.")
    sdxl, anima = _profile_snapshots()
    projections = []
    for case in cases:
        if not isinstance(case, Mapping):
            raise ValueError("Synthetic cases must be objects.")
        projections.append({
            "case_id": case["id"],
            "coverage": list(case.get("coverage", ())),
            "semantic_fact_ids": list(case.get("semantic_fact_ids", ())),
            "profiles": {
                sdxl.profile_id: _projection_case(case, sdxl),
                anima.profile_id: _projection_case(case, anima),
            },
        })
    description = fixture.get("description_experiment", {})
    return {
        "experiment_version": EXPERIMENT_VERSION,
        "corpus_fingerprint": _fingerprint(cases),
        "case_count": len(cases),
        "profiles": [
            {
                "provenance": profile.provenance(),
                "snapshot": profile.to_dict(),
                "research_only": profile is anima,
            }
            for profile in (sdxl, anima)
        ],
        "cases": projections,
        "description_caption_experiment": _description_experiment(
            cases, int(description.get("seed", 17)), _bounded_exposures(description.get("exposures", 3))
        ),
        "unavailable_metrics": {
            "exact_tokenizer_use": "unavailable: no target tokenizer is loaded by this trainer-independent harness",
            "training_quality": "unmeasured: no training or generated-image evaluation occurs",
            "image_fidelity": "unmeasured: declared semantic fact IDs are not image-fidelity evidence",
            "semantic_fact_id_grounding": "unavailable: IDs are ordered synthetic fixture declarations, not per-image truth or fidelity evidence",
            "overfitting_and_prompt_generalization": "unmeasured: require a controlled trainer/model evaluation",
        },
    }


def _bounded_exposures(value: object) -> int:
    exposures = int(value)
    if not 1 <= exposures <= MAX_EXPOSURES:
        raise ValueError(f"Synthetic description exposures must be 1 through {MAX_EXPOSURES}.")
    return exposures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Explicit JSON report destination.")
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH, help="Checked-in synthetic fixture only.")
    args = parser.parse_args()
    report = run_experiment(args.fixture)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(_canonical_json(report) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
