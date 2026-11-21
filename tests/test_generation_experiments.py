"""Synthetic persistence and authority checks for generation alternatives."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from core.annotation import GenerationInput, GenerationRecord, GenerationResource, GenerationStage
from core.generation_experiments import (build_experiment, load_experiment,
    grid_shape, reconcile_experiment, retry_failed, save_experiment)
from core.generation_planning import GenerationPlan


def base_plan(*, source=False):
    original = GenerationRecord(seed=7, raw={"immutable": "raw evidence"})
    identity = {"collection": [{"image_sha256": "a" * 64}], "protected": False} if source else {}
    plan = GenerationPlan.create(original, intent="variation", source_identity=identity)
    changes = {"seed": 7, "positive_prompt": "synthetic scene", "width": 64, "height": 64,
               "safety_policy": {"policy_version": 1, "state": "allowed", "reviewed": True}}
    if source:
        changes["stages"] = [GenerationStage(kind="first_pass", seeds=[7],
            inputs=[GenerationInput(kind="init_image", reference="sha256:" + "a" * 64,
                                    strength=.4, extras={"sha256": "a" * 64})],
            extras={"image_task": "remix"}).to_dict()]
        changes["denoising_strength"] = .4
    return plan.revise(changes)


def test_comparison_keeps_exact_seed_stage_strength_and_immutable_source():
    base = base_plan(source=True)
    original = base.to_dict()
    group = build_experiment(base, axis="denoising_strength", values=(.2, .8))
    assert base.to_dict() == original
    for row, strength in zip(group["candidates"], (.2, .8)):
        candidate = GenerationPlan.from_dict(row["plan"])
        assert candidate.request.seed == 7
        assert candidate.request.stages[0].seeds == [7]
        assert candidate.request.denoising_strength == strength
        assert candidate.request.stages[0].inputs[0].strength == strength
        assert candidate.source.raw == base.source.raw
        assert candidate.source_identity == base.source_identity
    seeds = build_experiment(base, axis="seed", values=(11, 12))
    for row, seed in zip(seeds["candidates"], (11, 12)):
        candidate = GenerationPlan.from_dict(row["plan"])
        assert candidate.request.seed == seed
        assert candidate.request.stages[0].seeds == [seed]
    assert len({row["plan"]["plan_id"] for row in seeds["candidates"]}) == 2


@pytest.mark.parametrize("operation", ("open", "save"))
def test_experiment_read_refuses_growth_after_open(tmp_path, monkeypatch, operation):
    import os
    from core import generation_experiments

    path = tmp_path / "group.json"
    group = build_experiment(base_plan(), axis="seed", values=(1, 2))
    digest = save_experiment(path, group)
    saved = path.read_bytes()
    monkeypatch.setattr(generation_experiments, "MAX_BYTES", len(saved))
    original_read = os.read
    read_sizes = []

    def grow_during_read(descriptor, count):
        if not read_sizes:
            with path.open("ab") as writer:
                writer.write(b" " * 8)
        block = original_read(descriptor, count)
        read_sizes.append(len(block))
        return block

    monkeypatch.setattr(os, "read", grow_during_read)
    with pytest.raises(ValueError, match="experiment is too large"):
        if operation == "open":
            load_experiment(path)
        else:
            save_experiment(path, group, expected_digest=digest)
    assert read_sizes == [len(saved) + 1]
    assert path.read_bytes() == saved + b" " * 8
    assert not path.with_suffix(".json.previous").exists()


def test_experiment_refuses_duplicate_candidate_state_without_rewriting(tmp_path):
    path = tmp_path / "group.json"
    group = build_experiment(base_plan(), axis="seed", values=(1, 2))
    save_experiment(path, group)
    original = path.read_bytes()
    state = b'"state":"pending"'
    assert state in original
    ambiguous = original.replace(state, b'"state":"submitting",' + state, 1)
    path.write_bytes(ambiguous)

    with pytest.raises(ValueError, match="invalid or ambiguous JSON"):
        load_experiment(path)

    assert path.read_bytes() == ambiguous
    assert not path.with_suffix(".json.previous").exists()
    path.write_bytes(original)
    assert load_experiment(path)[0] == group


@pytest.mark.parametrize("expected_digest", [None, ""])
def test_new_experiment_preserves_destination_created_after_check(tmp_path, monkeypatch, expected_digest):
    group = build_experiment(base_plan(), axis="seed", values=(1, 2))
    path = tmp_path / "group.json"
    competing = b"another writer's file"
    original_exists = Path.exists

    def competing_create(candidate):
        if candidate == path and not original_exists(candidate):
            candidate.write_bytes(competing)
            return False
        return original_exists(candidate)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "exists", competing_create)
        with pytest.raises(ValueError, match="saved experiment changed"):
            save_experiment(path, group, expected_digest=expected_digest)

    assert path.read_bytes() == competing
    assert not path.with_suffix(".json.previous").exists()
    assert not list(tmp_path.glob("*.tmp"))
    retry = tmp_path / "retry.json"
    digest = save_experiment(retry, group, expected_digest=expected_digest)
    assert load_experiment(retry) == (group, digest)


def test_experiment_preserves_edit_made_during_recovery_copy(tmp_path, monkeypatch):
    from core import generation_experiments

    path = tmp_path / "group.json"
    group = build_experiment(base_plan(), axis="seed", values=(1, 2))
    digest = save_experiment(path, group)
    original = path.read_bytes()
    recovery = path.with_suffix(".json.previous")
    write = generation_experiments.atomic_verified_bytes
    competing = b"another writer's edit"

    def write_and_change(target, payload, *, label):
        write(target, payload, label=label)
        if target == recovery:
            path.write_bytes(competing)

    monkeypatch.setattr(generation_experiments, "atomic_verified_bytes", write_and_change)
    with pytest.raises(ValueError, match="saved experiment changed"):
        save_experiment(path, group, expected_digest=digest)

    assert path.read_bytes() == competing
    assert recovery.read_bytes() == original


def test_overlapping_queue_save_preserves_first_writer_and_recovery(tmp_path, monkeypatch):
    from core import generation_experiments

    group = build_experiment(base_plan(), count=1)
    path = tmp_path / "group.json"
    digest = save_experiment(path, group)
    original = path.read_bytes()
    first = dict(group, name="First edit")
    second = dict(group, name="Second edit")
    write = generation_experiments.atomic_verified_bytes

    def overlap(target, raw, **kwargs):
        if target == path:
            with pytest.raises(ValueError, match="Another experiment save is active"):
                save_experiment(path, second, expected_digest=digest)
        return write(target, raw, **kwargs)

    monkeypatch.setattr(generation_experiments, "atomic_verified_bytes", overlap)
    saved_digest = save_experiment(path, first, expected_digest=digest)
    assert load_experiment(path) == (first, saved_digest)
    assert path.with_suffix(".json.previous").read_bytes() == original


def test_experiment_save_reopen_stale_guard_recovery_and_safe_retry(tmp_path):
    group = build_experiment(base_plan(), axis="seed", values=(1, 2))
    path = tmp_path / "group.json"
    first_digest = save_experiment(path, group)
    reopened, current_digest = load_experiment(path)
    assert reopened == group and current_digest == first_digest
    changed = deepcopy(reopened)
    changed["candidates"][0]["state"] = "submitting"
    second_digest = save_experiment(path, changed, expected_digest=first_digest)
    assert hashlib.sha256(path.with_suffix(".json.previous").read_bytes()).hexdigest() == first_digest
    uncertain, read_digest = load_experiment(path)
    assert read_digest == second_digest
    assert uncertain["candidates"][0]["state"] == "outcome_unknown"
    assert uncertain["candidates"][1]["state"] == "pending"
    with pytest.raises(ValueError, match="changed"):
        save_experiment(path, group, expected_digest=first_digest)
    with pytest.raises(ValueError, match="Only confirmed"):
        retry_failed(uncertain, [uncertain["candidates"][0]["id"]])
    receipt = {"prepared": {"plan": uncertain["candidates"][0]["plan"]},
               "job_id": "job-1", "state": "verified"}
    reconciled = reconcile_experiment(uncertain, [receipt])
    assert reconciled["candidates"][0]["state"] == "verified"
    assert reconciled["candidates"][0]["job_id"] == "job-1"
    assert uncertain["candidates"][0]["state"] == "outcome_unknown"


def test_reconciliation_requires_exact_digest_and_one_receipt():
    group = build_experiment(base_plan(), count=1)
    plan = group["candidates"][0]["plan"]
    receipt = {"prepared": {"plan": {"plan_id": plan["plan_id"], "digest": "wrong"}},
               "job_id": "job-1", "state": "verified"}
    assert reconcile_experiment(group, [receipt])["candidates"][0]["state"] == "pending"
    receipt["prepared"]["plan"]["digest"] = plan["digest"]
    other = deepcopy(receipt); other["job_id"] = "job-2"
    candidate = reconcile_experiment(group, [receipt, other])["candidates"][0]
    assert candidate["state"] == "outcome_unknown" and not candidate["job_id"]


def test_saved_group_rejects_foreign_or_duplicate_candidate_plans(tmp_path):
    group = build_experiment(base_plan(), count=2)
    duplicate = deepcopy(group)
    duplicate["candidates"][1]["plan"] = deepcopy(duplicate["candidates"][0]["plan"])
    duplicate["candidates"][1]["label"] = duplicate["candidates"][0]["label"]
    with pytest.raises(ValueError, match="duplicate identity"):
        save_experiment(tmp_path / "duplicate.json", duplicate)
    foreign = build_experiment(base_plan(), count=1)
    group["candidates"][0] = foreign["candidates"][0]
    with pytest.raises(ValueError, match="another saved group"):
        save_experiment(tmp_path / "foreign.json", group)


def test_saved_group_refuses_malformed_membership_and_preserves_file(tmp_path):
    group = build_experiment(base_plan(), count=1)
    row = group["candidates"][0]
    plan = GenerationPlan.from_dict(row["plan"])
    row["plan"] = plan.revise(
        {"target_context": {**plan.target_context, "experiment": []}},
        source="fixture", consequence="malformed membership",
    ).to_dict()
    path = tmp_path / "comparison.json"
    raw = json.dumps(group).encode("utf-8")
    path.write_bytes(raw)

    with pytest.raises(ValueError, match="another saved group"):
        load_experiment(path)
    assert path.read_bytes() == raw


def test_comparison_rejects_unusable_values_before_saving():
    with pytest.raises(ValueError, match="distinct"):
        build_experiment(base_plan(), axis="seed", values=(11, 11))
    with pytest.raises(ValueError, match="source image"):
        build_experiment(base_plan(), axis="denoising_strength", values=(.2, .8))
    with pytest.raises(ValueError, match="finite"):
        build_experiment(base_plan(source=True), axis="cfg_scale", values=(float("nan"),))


@pytest.mark.parametrize("field", ["proven_unsubmitted", "server_stopped"])
def test_experiment_review_requires_boolean_retry_proof(field):
    group = build_experiment(base_plan(), count=1)
    row = group["candidates"][0]
    receipt = {"job_id": "job-1", "state": "failed", "prepared": {"plan": row["plan"]}}

    for value in ("false", 1, False, True):
        proof = dict(receipt, **{field: value})
        reviewed = reconcile_experiment(group, [proof])
        candidate = reviewed["candidates"][0]
        assert candidate["state"] == ("failed" if value is True else "outcome_unknown")
        if value is True:
            assert retry_failed(reviewed, [row["id"]], receipts=[proof])["candidates"][0]["state"] == "pending"
        else:
            with pytest.raises(ValueError, match="confirmed failed or cancelled"):
                retry_failed(reviewed, [row["id"]], receipts=[proof])


def test_retry_requires_confirmed_receipt_for_exact_failed_plan():
    group = build_experiment(base_plan(), count=1)
    row = group["candidates"][0]; row.update(state="failed", job_id="job-1")
    with pytest.raises(ValueError, match="matching confirmed"):
        retry_failed(group, [row["id"]])
    proof = {"job_id": "job-1", "state": "failed", "proven_unsubmitted": True,
             "prepared": {"plan": row["plan"]}}
    wrong_plan = dict(proof, prepared={"plan": dict(row["plan"], plan_id="foreign")})
    for invalid_proofs in ([wrong_plan], [dict(proof, proven_unsubmitted="true")],
                           [dict(proof, state="outcome_unknown"), proof]):
        with pytest.raises(ValueError, match="matching confirmed"):
            retry_failed(group, [row["id"]], receipts=invalid_proofs)
    assert row["state"] == "failed" and row["job_id"] == "job-1"
    retried = retry_failed(group, [row["id"]], receipts=[proof])["candidates"][0]
    assert retried["state"] == "pending" and not retried["job_id"]
    assert retried["plan"]["plan_id"] != row["plan"]["plan_id"]


def test_retry_refuses_mixed_stale_and_current_selection():
    group = build_experiment(base_plan(), count=1)
    row = group["candidates"][0]
    row.update(state="failed", job_id="job-1")
    proof = {"job_id": "job-1", "state": "failed", "proven_unsubmitted": True,
             "prepared": {"plan": row["plan"]}}
    original = deepcopy(group)

    for selection in ([], [row["id"], "removed-candidate"]):
        with pytest.raises(ValueError, match="Select existing experiment candidates"):
            retry_failed(group, selection, receipts=[proof])
        assert group == original


def test_lora_weight_axis_keeps_seed_and_exact_resource_identity():
    base = base_plan().revise({"resources": [GenerationResource(id="lora-1", role="lora",
        name="synthetic.safetensors", hashes={"sha256": "b" * 64},
        weights={"model": 0.25, "text_encoder": 0.25}).to_dict()]})
    original = base.to_dict()
    group = build_experiment(base, axis="lora_weight", lora_id="lora-1", values=[0, .5, 1])
    assert base.to_dict() == original
    for row, weight in zip(group["candidates"], (0, .5, 1)):
        candidate = GenerationPlan.from_dict(row["plan"])
        assert candidate.request.seed == base.request.seed
        assert candidate.request.resources[0].id == "lora-1"
        assert candidate.request.resources[0].hashes == {"sha256": "b" * 64}
        assert candidate.request.resources[0].weights == {"model": weight, "text_encoder": weight}


def test_named_group_reopens_and_duplicate_values_remain_blocked(tmp_path):
    group = build_experiment(base_plan(), axis="seed", values=(9, 10), name="  Blue lighting study  ")
    assert group["name"] == "Blue lighting study"
    path = tmp_path / "group.json"
    save_experiment(path, group)
    assert load_experiment(path)[0]["name"] == "Blue lighting study"
    with pytest.raises(ValueError, match="distinct"):
        build_experiment(base_plan(), axis="seed", values=(9, 9))


def test_two_axis_grid_freezes_cartesian_plans_and_reopens_exact_mapping(tmp_path):
    base = base_plan(source=True)
    original = base.to_dict()
    group = build_experiment(base, axis="seed", values=(11, 12),
        column_axis="denoising_strength", column_values=(.2, .5, .8))
    assert base.to_dict() == original
    assert len(group["candidates"]) == 6
    assert [row["grid_position"] for row in group["candidates"]] == [
        {"row": r, "column": c} for r in (1, 2) for c in (1, 2, 3)]
    assert len({row["plan"]["plan_id"] for row in group["candidates"]}) == 6
    for row in group["candidates"]:
        position = row["grid_position"]
        candidate = GenerationPlan.from_dict(row["plan"])
        assert candidate.request.seed == (11, 12)[position["row"] - 1]
        assert candidate.request.denoising_strength == (.2, .5, .8)[position["column"] - 1]
        assert candidate.request.stages[0].seeds == [candidate.request.seed]
        assert candidate.request.stages[0].inputs[0].strength == candidate.request.denoising_strength
        assert candidate.source.raw == base.source.raw
        assert candidate.target_context["experiment"]["column"] == position["column"]
    path = tmp_path / "grid.json"
    save_experiment(path, group)
    assert load_experiment(path)[0] == group


def test_grid_rejects_oversize_duplicate_axis_and_tampered_mapping(tmp_path):
    with pytest.raises(ValueError, match="at most 32 values"):
        grid_shape("seed", range(10**9))
    with pytest.raises(ValueError, match="at most 32"):
        grid_shape("seed", range(6), "steps", range(1, 7))
    with pytest.raises(ValueError, match="1 to 150"):
        grid_shape("steps", [151])
    with pytest.raises(ValueError, match="0 to 30"):
        grid_shape("cfg_scale", [31])
    with pytest.raises(ValueError, match="different"):
        build_experiment(base_plan(), axis="seed", values=(1, 2),
            column_axis="seed", column_values=(3, 4))
    group = build_experiment(base_plan(), axis="steps", values=(10, 20),
        column_axis="cfg_scale", column_values=(4.0, 7.0))
    tampered = deepcopy(group)
    tampered["candidates"][1]["grid_position"] = {"row": 1, "column": 1}
    with pytest.raises(ValueError, match="position"):
        save_experiment(tmp_path / "tampered.json", tampered)
    tampered = deepcopy(group)
    tampered["grid"]["columns"]["values"][1] = 8.0
    with pytest.raises(ValueError, match="label"):
        save_experiment(tmp_path / "tampered.json", tampered)


def test_grid_prompt_and_exact_lora_axis_keep_other_resource_and_source_facts():
    resource = GenerationResource(id="lora-1", role="lora", name="synthetic.safetensors",
        hashes={"sha256": "b" * 64}, weights={"model": .25, "text_encoder": .25})
    base = base_plan().revise({"resources": [resource.to_dict()]})
    group = build_experiment(base, axis="positive_prompt", values=("blue scene", "red scene"),
        column_axis="lora_weight", column_values=(0, 1), lora_id="lora-1")
    for row in group["candidates"]:
        position = row["grid_position"]
        candidate = GenerationPlan.from_dict(row["plan"])
        assert candidate.request.positive_prompt == ("blue scene", "red scene")[position["row"] - 1]
        assert candidate.request.resources[0].hashes == resource.hashes
        assert candidate.request.resources[0].weights["model"] == (0, 1)[position["column"] - 1]
    assert group["grid"]["lora_id"] == "lora-1"


def test_seed_in_grid_columns_is_applied_before_other_setting():
    group = build_experiment(base_plan(), axis="steps", values=(12, 24),
        column_axis="seed", column_values=(31, 32))
    assert [(GenerationPlan.from_dict(row["plan"]).request.steps,
             GenerationPlan.from_dict(row["plan"]).request.seed)
            for row in group["candidates"]] == [(12, 31), (12, 32), (24, 31), (24, 32)]
