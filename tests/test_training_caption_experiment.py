from __future__ import annotations

import json
from collections import Counter

import pytest

from tools.training_caption_experiment import FIXTURE_PATH, main, run_experiment


def test_synthetic_experiment_is_reproducible_and_preserves_image_knowledge():
    first = run_experiment()
    second = run_experiment()

    assert first == second
    assert first["case_count"] == 16
    assert {profile["snapshot"]["target_model_family"] for profile in first["profiles"]} == {"SDXL", "Anima"}
    assert any(profile["research_only"] for profile in first["profiles"])
    assert all(
        profile["knowledge_unchanged"]
        and profile["knowledge_before_sha256"] == profile["knowledge_after_sha256"]
        for case in first["cases"] for profile in case["profiles"].values()
    )
    alias_case = next(case for case in first["cases"] if case["case_id"] == "alias-canonicalization")
    decisions = alias_case["profiles"]["collectigen.sdxl.tags-only"]["projection_decisions"]
    assert any(item["source_value"] == "azure striped shirt" and item["output"] == "blue striped shirt" for item in decisions)
    assert any(item["action"] == "combined" and item["source_value"] == "blue striped shirt" for item in decisions)


def test_description_rotation_is_separate_equal_weight_and_rejects_bad_controls():
    report = run_experiment()
    experiment = report["description_caption_experiment"]
    canonical = experiment["canonical_schedule"]
    rotation = experiment["rotation_schedule"]

    assert len(canonical) == len(rotation)
    assert experiment["equal_per_image_exposure_totals"]
    assert experiment["no_variant_concatenation"]
    assert experiment["excluded_duplicate_image_controls"] == ["duplicate-weighting-control"]
    assert {item["variant_id"] for item in rotation} >= {"canonical", "paraphrase-a"}
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    allowed = {
        variant["text"]
        for case in fixture["cases"]
        for variant in [
            *([case["description_experiment"]["canonical"]] if "description_experiment" in case else []),
            *(case.get("description_experiment", {}).get("verified_paraphrases", [])),
        ]
    }
    assert {item["caption"] for item in rotation} <= allowed
    assert Counter(item["case_id"] for item in canonical) == Counter(
        item["case_id"] for item in rotation
    ) == {case_id: 3 for case_id in experiment["included_case_ids"]}
    rejected = experiment["rejected_negative_controls"]
    assert {item["variant_id"] for item in rejected} == {"wrong-owner", "wrong-fact"}
    assert all("semantic fact IDs" in item["reason"] for item in rejected)
    assert "unmeasured" in report["unavailable_metrics"]["training_quality"]


def test_counterfactual_description_controls_cannot_pass_by_label(tmp_path):
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    target = next(case for case in fixture["cases"] if case["id"] == "plain-description")
    target["description_experiment"]["negative_controls"][0]["semantic_fact_ids"] = list(target["semantic_fact_ids"])
    path = tmp_path / "negative-control-valid.json"
    path.write_text(json.dumps(fixture, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="Negative control unexpectedly"):
        run_experiment(path)


def test_invalid_canonical_or_reordered_semantic_ids_refuse_fixture(tmp_path):
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    target = next(case for case in fixture["cases"] if case["id"] == "plain-description")
    target["description_experiment"]["canonical"]["semantic_fact_ids"] = list(reversed(target["semantic_fact_ids"]))
    path = tmp_path / "canonical-order.json"
    path.write_text(json.dumps(fixture, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="Canonical description"):
        run_experiment(path)


@pytest.mark.parametrize("exposures", (0, 13))
def test_exposure_bound_refuses_unbounded_schedule(tmp_path, exposures):
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    fixture["description_experiment"]["exposures"] = exposures
    path = tmp_path / "exposures.json"
    path.write_text(json.dumps(fixture, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="exposures"):
        run_experiment(path)


def test_cli_writes_only_explicit_report_path(tmp_path, monkeypatch):
    output = tmp_path / "report.json"
    monkeypatch.setattr("sys.argv", ["training_caption_experiment.py", "--output", str(output)])

    assert main() == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["experiment_version"] == "collectigen.training-caption-experiment-v1"
    assert FIXTURE_PATH.name == "training_caption_experiment.json"
