from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.annotation import (
    GenerationInput,
    GenerationRecord,
    GenerationResource,
    GenerationSettingResult,
    GenerationStage,
)
from core import generation_planning as planning
from core.generation_planning import (
    GenerationPlan,
    GenerationPlanRecoveryRequired,
    GenerationPlanStaleError,
    GenerationPlanValidationError,
    assess_readiness,
    export_plan,
    load_plan,
    load_plan_with_digest,
    outfit_association_scope,
    outfit_scope,
    recover_plan,
    save_plan,
)


SHA = "a" * 64


def test_iteration_forks_identity_preserving_source_unknowns_and_linked_seeds():
    record = GenerationRecord(seed=0, raw={"future_source": ["kept"]}, stages=[
        GenerationStage(kind="first_pass", seeds=[0]), GenerationStage(kind="refiner", seeds=[17])])
    plan = GenerationPlan.create(record, source_identity={"image_sha256": SHA}).revise({
        "target_context": {"adapter_id": "old", "adapter_version": "1", "fingerprint": "old",
                           "future_setting": {"value": 0}},
        "safety_policy": {"policy_version": 1, "state": "allowed", "reviewed": True}})
    before = plan.to_dict()
    same = plan.fork()
    changed = plan.fork(seed=55)
    assert len({plan.to_dict()["plan_id"], same.to_dict()["plan_id"], changed.to_dict()["plan_id"]}) == 3
    assert same.request.seed == 0 and same.request.id != plan.request.id
    assert changed.request.seed == 55
    assert [stage.seeds for stage in changed.request.stages] == [[55], [17]]
    assert changed.source.to_dict() == record.to_dict()
    assert changed.source_identity == plan.source_identity
    assert changed.target_context["future_setting"] == {"value": 0}
    assert "adapter_id" not in changed.target_context and not changed.safety_policy["reviewed"]
    assert GenerationPlan.from_dict(changed.to_dict()).to_dict() == changed.to_dict()
    assert plan.to_dict() == before


def test_seed_choices_preserve_source_and_only_follow_matching_stage_seeds(tmp_path, monkeypatch):
    source = GenerationRecord(seed=0, stages=[
        GenerationStage(kind="first_pass", seeds=[0], extra_fields={"future": "kept"}),
        GenerationStage(kind="refiner", seeds=[17]),
        GenerationStage(kind="batch", seeds=[0, 1]),
    ], raw={"original_seed": 0})
    original = source.to_dict()
    plan = GenerationPlan.create(source)
    assert plan.seed_choice == "same"
    explicit = plan.choose_seed("specific", 0)
    assert explicit.seed_choice == "specific"
    specific = explicit.choose_seed("specific", 99)
    assert specific.request.seed == 99
    assert [stage.seeds for stage in specific.request.stages] == [[99], [17], [0, 1]]
    assert specific.request.stages[0].extra_fields == {"future": "kept"}
    monkeypatch.setattr(planning.secrets, "randbelow", lambda upper: 0)
    random = specific.choose_seed("random")
    assert random.request.seed == 100 and random.seed_choice == "random"
    path = tmp_path / "seed-plan.json"
    save_plan(path, random)
    loaded = load_plan(path)
    assert loaded.seed_choice == "random" and loaded.request.seed == 100
    assert loaded.choose_seed("random").request.seed == 101
    restored = loaded.choose_seed("same")
    assert restored.request.seed == 0 and restored.seed_choice == "same"
    assert restored.request.stages[0].seeds == [0]
    assert restored.source.to_dict() == original == source.to_dict()
    assert restored.request.raw == source.raw
    # Advanced edits must not keep claiming a random choice for a different value.
    assert random.revise({"seed": 123}).seed_choice == "specific"


@pytest.mark.parametrize("value", [None, -1, 2**63, True, "42"])
def test_specific_seed_rejects_missing_or_unsupported_values(value):
    with pytest.raises(GenerationPlanValidationError, match="whole seed"):
        GenerationPlan.create(None).choose_seed("specific", value)


def test_same_seed_requires_recorded_supported_source_and_random_accepts_zero(monkeypatch):
    for record in (None, GenerationRecord(), GenerationRecord(seed=-1)):
        with pytest.raises(GenerationPlanValidationError, match="recorded seed"):
            GenerationPlan.create(record).choose_seed("same")
    monkeypatch.setattr(planning.secrets, "randbelow", lambda upper: 0)
    random = GenerationPlan.create(None).choose_seed("random")
    assert random.request.seed == 0 and random.seed_choice == "random"
    assert random.choose_seed("random").request.seed == 1
    assert GenerationPlan.create(None).choose_seed("specific", 2**63 - 1).request.seed == 2**63 - 1


def _allowed_identity() -> dict:
    return {
        "library_id": "synthetic-library",
        "relative_path": "fabricated/source.png",
        "sha256": "b" * 64,
        "size": 123,
        "content_safety": {
            "policy_version": 1,
            "state": "allowed",
            "reviewed": True,
            "source": "synthetic-review",
        },
    }


def _record(*, resources=True, inputs=False) -> GenerationRecord:
    resource = GenerationResource(
        id="checkpoint-1",
        role="checkpoint",
        name="Fabricated XL",
        hashes={"sha256": SHA},
        compatibility=["sdxl"],
        provenance={"authority": "synthetic"},
        extra_fields={"future_resource": {"kept": True}},
    )
    item = GenerationInput(
        kind="init_image",
        reference="asset://synthetic/input",
        extras={"sha256": "c" * 64},
        extra_fields={"future_input": 7},
    )
    stages = [
        GenerationStage(
            id="first",
            kind="first_pass",
            positive_prompt="first prompt",
            seeds=[41, 42],
            resource_ids=[resource.id] if resources else [],
            inputs=[item] if inputs else [],
            extra_fields={"future_stage": ["kept"]},
        ),
        GenerationStage(
            id="refiner",
            kind="refiner",
            positive_prompt="refiner prompt",
            seeds=[43],
        ),
    ]
    return GenerationRecord(
        id="synthetic-record",
        source="embedded",
        source_field="parameters",
        format="forge",
        generator_name="Forge",
        generator_version="1.0",
        positive_prompt="portrait of λ and 雪",
        negative_prompt="artifact",
        sampler="Euler",
        seed=41,
        resources=[resource] if resources else [],
        stages=stages,
        raw={"exact": "untouched", "unknown_extension": {"nested": [1, 2]}},
        extra_fields={"future_record": {"retained": "yes"}},
    )


def _capabilities(**updates) -> dict:
    values = {
        "adapter_id": "forge-local",
        "adapter_version": "1.0",
        "fingerprint": "probe:" + "d" * 64,
        "target_format": "forge",
        "healthy": True,
        "supported_roles": ["checkpoint"],
        "supported_stages": ["first_pass", "refiner"],
        "supported_inputs": ["init_image"],
        "supported_settings": [
            "positive_prompt", "negative_prompt", "sampler", "seed",
        ],
        "supported_families": ["sdxl"],
        "resource_versions": {},
    }
    values.update(updates)
    return values


class _Registry:
    def __init__(self, status="identity_verified"):
        self.status = status
        self.calls = []

    def resolve(self, reference, **kwargs):
        self.calls.append((reference, kwargs))
        return SimpleNamespace(status=self.status, reason=f"synthetic {self.status}")


def _codes(result) -> set[str]:
    return {item.code for item in result.issues}


def test_no_change_reproduce_is_lossless_immutable_and_preserves_future_fields():
    record = _record()
    plan = GenerationPlan.create(record, "reproduce", "Repeat 雪", _allowed_identity())

    assert plan.diff() == []
    assert plan.request.to_dict() == record.to_dict()
    assert plan.source.to_dict() == record.to_dict()
    assert plan.to_dict()["source_fingerprint"]
    assert plan.to_dict()["request_fingerprint"]

    detached = plan.request
    detached.positive_prompt = "mutated"
    detached.raw["exact"] = "changed"
    detached.stages[0].positive_prompt = "changed"
    assert plan.request.positive_prompt == "portrait of λ and 雪"
    assert plan.request.raw["exact"] == "untouched"
    assert plan.request.stages[0].positive_prompt == "first prompt"
    assert plan.request.extra_fields["future_record"] == {"retained": "yes"}
    assert plan.request.resources[0].extra_fields["future_resource"]["kept"] is True
    assert plan.request.stages[0].extra_fields["future_stage"] == ["kept"]


def test_revision_records_exact_before_after_provenance_and_consequence():
    plan = GenerationPlan.create(_record(), "variation", "portrait", _allowed_identity())
    prompt = ("星 λ " * 100_000).strip()
    revised = plan.revise(
        {"positive_prompt": prompt, "stages[1].seeds": [999], "goal": "refine 雪"},
        source="user",
        consequence="Changes composition and stochastic result.",
    )

    assert plan.request.positive_prompt != prompt
    assert revised.request.positive_prompt == prompt
    assert revised.request.stages[1].seeds == [999]
    assert revised.source.raw == plan.source.raw == revised.request.raw
    assert revised.revision == 1
    assert {item["path"] for item in revised.diff()} == {
        "request.positive_prompt", "request.stages[1].seeds", "goal",
    }
    assert all(item["source"] == "user" for item in revised.diff())
    assert all(item["consequence"] for item in revised.diff())
    with pytest.raises(GenerationPlanValidationError, match="immutable"):
        revised.revise({"raw": {"changed": True}})


def test_knowledge_fragment_groups_retain_reviewed_include_and_exclude_choices():
    fragments = [
        {"id": "wearer", "text": "blue coat", "group": "character_wearer_outfit", "scope": {"character_id": "char-1"}, "reviewed": True, "included": True},
        {"id": "associated", "text": "red bag", "group": "character_associated_outfit", "scope": {"character_id": "char-1"}, "reviewed": True, "included": False},
        {"id": "other", "text": "brown eyes", "group": "character_other", "scope": {"character_id": "char-1"}, "reviewed": True, "included": True},
        {"id": "generic", "text": "formal wear", "group": "generic_outfit", "reviewed": True, "included": False},
    ]
    plan = GenerationPlan.create(None, "new", "new goal").revise({"knowledge_fragments": fragments})
    toggled = plan.revise({"knowledge_selection": {"wearer": False, "generic": True}}, source="user")

    selected = {item["id"]: item["included"] for item in toggled.knowledge_fragments}
    assert selected == {"wearer": False, "associated": False, "other": True, "generic": True}
    assert [item["group"] for item in toggled.knowledge_fragments] == [
        "character_wearer_outfit", "character_associated_outfit", "character_other", "generic_outfit",
    ]
    with pytest.raises(GenerationPlanValidationError, match="Unreviewed"):
        plan.revise({"knowledge_fragments": [{"id": "guess", "text": "maybe", "group": "other", "reviewed": False, "included": True}]})


def test_selected_fragments_apply_deliberately_without_duplicates_or_losing_user_edits():
    plan = GenerationPlan.create(None, "new").revise({
        "positive_prompt": "hand-edited portrait",
        "negative_prompt": "blur",
        "knowledge_fragments": [
            {"id": "style", "text": "soft light", "group": "style", "reviewed": True, "included": True},
            {"id": "duplicate", "text": "portrait", "group": "composition", "reviewed": True, "included": True},
            {"id": "excluded", "text": "red coat", "group": "generic_outfit", "reviewed": True, "included": False},
            {"id": "negative", "text": "watermark", "group": "prompt_fragment", "prompt_role": "negative", "reviewed": True, "included": True},
        ],
    })
    before = plan.request.positive_prompt
    assert before == "hand-edited portrait"

    applied = plan.apply_fragments()
    assert applied.request.positive_prompt == "hand-edited portrait, soft light"
    assert applied.request.negative_prompt == "blur"
    assert applied.diff()[-1]["source"] == "reviewed_knowledge"
    assert "style" in applied.diff()[-1]["consequence"]
    assert applied.apply_fragments() is applied

    negative = applied.apply_fragments("negative_prompt")
    assert negative.request.negative_prompt == "blur, watermark"
    deselected = negative.revise({"knowledge_selection": {"style": False}})
    assert deselected.apply_fragments().request.positive_prompt == "hand-edited portrait, soft light"


def test_outfit_scope_uses_only_explicit_wearer_and_association_ids():
    scoped = outfit_scope(
        "char-a",
        [{"id": "char-a", "name": "A"}, {"id": "char-b", "name": "B"}],
        [
            {"id": "coat-a", "wearer_id": "char-a"},
            {"id": "bag-a", "associated_character_ids": ["char-a"]},
            {"id": "coat-b", "wearer_ids": ["char-b"]},
            {"id": "generic-hat"},
        ],
    )
    assert [item["id"] for item in scoped["groups"]["wearer"]] == ["coat-a"]
    assert [item["id"] for item in scoped["groups"]["associated"]] == ["bag-a"]
    assert [item["id"] for item in scoped["groups"]["other"]] == ["coat-b"]
    assert [item["id"] for item in scoped["groups"]["generic"]] == ["generic-hat"]
    assert scoped["groups"]["wearer"][0]["planning_group"] == "character_wearer_outfit"
    with pytest.raises(GenerationPlanValidationError, match="outside the explicit scope"):
        outfit_scope("char-a", [{"id": "char-a"}], [{"id": "unknown", "wearer_id": "char-x"}])


def test_outfit_association_browser_uses_three_scopes_without_treating_wearer_as_owner():
    characters = [{"id": "char-a"}, {"id": "char-b"}]
    outfits = [
        {"id": "a", "associated_character_ids": ["char-a"]},
        {"id": "shared", "associated_character_ids": ["char-a", "char-b"]},
        {"id": "b", "associated_character_ids": ["char-b"]},
        {"id": "generic", "associated_character_ids": [], "wearer_id": "char-b"},
        {"id": "unavailable", "associated_character_ids": ["deleted"]},
    ]
    scoped = outfit_association_scope("char-a", characters, outfits)
    assert [item["id"] for item in scoped["groups"]["associated"]] == ["a", "shared"]
    assert [item["id"] for item in scoped["groups"]["other"]] == ["b", "unavailable"]
    assert [item["id"] for item in scoped["groups"]["generic"]] == ["generic"]
    assert scoped["unavailable_associations"] == {"unavailable": ["deleted"]}
    scoped_b = outfit_association_scope("char-b", characters, outfits)
    assert [item["id"] for item in scoped_b["groups"]["associated"]] == ["shared", "b"]
    no_character = outfit_association_scope("", characters, outfits)
    assert not no_character["groups"]["associated"]
    assert len(no_character["groups"]["other"]) == 4
    with pytest.raises(GenerationPlanValidationError, match="Choose a character"):
        outfit_association_scope("deleted", characters, outfits)


def test_protected_source_safety_cannot_be_downgraded_by_acknowledgement():
    identity = _allowed_identity()
    identity["content_safety"] = {
        "policy_version": 1, "state": "blocked", "reviewed": True, "source": "source-review",
    }
    plan = GenerationPlan.create(_record(resources=False), "variation", source_identity=identity)
    with pytest.raises(GenerationPlanValidationError, match="cannot weaken"):
        plan.revise({"safety_policy": {"policy_version": 1, "state": "allowed", "reviewed": True}})


def test_multistage_request_round_trip_does_not_flatten_stage_or_input_fields(tmp_path):
    plan = GenerationPlan.create(_record(inputs=True), "variation", source_identity=_allowed_identity())
    path = tmp_path / "nested" / "plan.json"
    digest = save_plan(path, plan)
    restored = load_plan(path)

    assert len(restored.request.stages) == 2
    assert restored.request.stages[0].inputs[0].reference == "asset://synthetic/input"
    assert restored.request.stages[0].inputs[0].extra_fields["future_input"] == 7
    assert restored.request.stages[1].positive_prompt == "refiner prompt"
    assert digest == hashlib.sha256(path.read_bytes()).hexdigest()


def test_deterministic_export_save_reload_and_stale_guard(tmp_path):
    plan = GenerationPlan.create(_record(), "variation", "雪", _allowed_identity())
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    initial = save_plan(first, plan)
    assert save_plan(first, plan, expected_digest=initial) == initial
    save_plan(second, plan)
    assert first.read_bytes() == second.read_bytes() == export_plan(plan)
    loaded = load_plan(first)
    assert loaded.to_dict() == plan.to_dict()
    assert loaded.storage_digest == initial

    changed = plan.revise({"seed": 999})
    save_plan(first, changed, expected_digest=initial)
    with pytest.raises(GenerationPlanStaleError):
        save_plan(first, plan, expected_digest=initial)


@pytest.mark.parametrize("kind", ["directory", "oversized"])
def test_plan_reader_refuses_invalid_source_before_open(tmp_path, monkeypatch, kind):
    path = tmp_path / "draft.json"
    if kind == "directory":
        path.mkdir()
        message = "regular generation-plan file"
    else:
        path.write_bytes(b"12345")
        message = "supported size limit"

    def unexpected_open(*args, **kwargs):
        pytest.fail("An invalid source must be rejected before opening it.")

    monkeypatch.setattr(planning.os, "open", unexpected_open)
    with pytest.raises(GenerationPlanValidationError, match=message):
        planning._read_plan_bytes(path, limit=4)


def test_load_plan_with_digest_keeps_exact_formatted_bytes_and_original_contract(tmp_path):
    plan = GenerationPlan.create(None, "new", "雪 and original formatting")
    path = tmp_path / "formatted-plan.json"
    raw = (json.dumps(plan.to_dict(), indent=2, ensure_ascii=True) + "\n").encode("utf-8")
    assert raw != export_plan(plan)
    path.write_bytes(raw)

    loaded, token = load_plan_with_digest(path)
    assert loaded.to_dict() == plan.to_dict()
    assert token == loaded.storage_digest == hashlib.sha256(raw).hexdigest()
    assert load_plan(path).to_dict() == loaded.to_dict()


def test_load_plan_with_digest_cannot_grant_token_for_raced_newer_bytes(tmp_path, monkeypatch):
    path = tmp_path / "raced-plan.json"
    before = GenerationPlan.create(None, "new", "before")
    newer = before.revise({"goal": "newer external version"})
    save_plan(path, before)
    original_read = planning._read_plan_bytes
    changed = []

    def raced_read(selected, limit=planning.MAX_PLAN_BYTES):
        raw = original_read(selected, limit)
        if Path(selected) == path and not changed:
            changed.append(True)
            path.write_bytes(export_plan(newer))
        return raw

    monkeypatch.setattr(planning, "_read_plan_bytes", raced_read)
    loaded, token = load_plan_with_digest(path)
    assert loaded.goal == "before"
    assert token == hashlib.sha256(export_plan(before)).hexdigest()
    assert token != hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(GenerationPlanStaleError):
        save_plan(path, loaded.revise({"goal": "user edit"}), expected_digest=token)
    assert load_plan(path).goal == "newer external version"


def test_existing_different_plan_requires_explicit_loaded_digest(tmp_path):
    path = tmp_path / "plan.json"
    first = GenerationPlan.create(None, "new", "first")
    second = first.revise({"goal": "second"})
    token = save_plan(path, first)
    assert save_plan(path, first) == token

    with pytest.raises(GenerationPlanStaleError, match="exact loaded digest"):
        save_plan(path, second)
    assert load_plan(path).goal == "first"
    assert save_plan(path, second, expected_digest=token)
    assert load_plan(path).goal == "second"


def test_plan_writer_lock_rejects_a_concurrent_save(tmp_path):
    path = tmp_path / "plan.json"
    plan = GenerationPlan.create(None, "new", "locked")
    with planning._plan_writer(path):
        with pytest.raises(GenerationPlanStaleError, match="active"):
            save_plan(path, plan)
    assert not path.exists()


def test_redirected_parent_is_rejected_for_save_load_and_recovery(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    redirected = tmp_path / "redirected"
    try:
        redirected.symlink_to(real, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"directory symlinks unavailable: {exc}")
    path = redirected / "plan.json"

    with pytest.raises(RuntimeError, match="redirected"):
        save_plan(path, GenerationPlan.create(None, "new"))
    with pytest.raises(RuntimeError, match="redirected"):
        load_plan(path)
    with pytest.raises(RuntimeError, match="redirected"):
        recover_plan(path)


def test_future_top_level_fields_survive_and_newer_schema_remains_exportable():
    value = GenerationPlan.create(None, "new", "future").to_dict()
    value["schema_version"] = 7
    value["future_plan"] = {"opaque": [1, 2, 3]}
    value["digest"] = planning._sha({key: item for key, item in value.items() if key != "digest"})
    restored = GenerationPlan.from_dict(value)

    assert restored.to_dict()["future_plan"] == {"opaque": [1, 2, 3]}
    assert json.loads(restored.export_json())["future_plan"]["opaque"] == [1, 2, 3]
    with pytest.raises(GenerationPlanValidationError, match="newer schema"):
        restored.revise({"positive_prompt": "cannot mutate"})


def test_saved_plan_rejects_digest_tampering_duplicate_fields_and_nan(tmp_path):
    plan = GenerationPlan.create(None, "new")
    value = plan.to_dict()
    value["goal"] = "tampered"
    with pytest.raises(GenerationPlanValidationError, match="digest"):
        GenerationPlan.from_dict(value)

    duplicate = tmp_path / "duplicate.json"
    duplicate.write_text('{"schema_version":1,"schema_version":1}', encoding="utf-8")
    with pytest.raises(GenerationPlanValidationError, match="Duplicate"):
        load_plan(duplicate)
    invalid = tmp_path / "nan.json"
    invalid.write_text('{"value":NaN}', encoding="utf-8")
    with pytest.raises(GenerationPlanValidationError, match="invalid JSON"):
        load_plan(invalid)


def test_recovery_reconciles_only_exact_before_or_after_state(tmp_path):
    path = tmp_path / "plan.json"
    plan = GenerationPlan.create(None, "new", "recover")
    save_plan(path, plan)
    recovery = next((tmp_path / "generation-plan-recovery").iterdir())
    receipt = (recovery / "receipt.json").read_bytes()
    pending = path.with_name(path.name + ".pending.json")
    pending.write_bytes(receipt)

    with pytest.raises(GenerationPlanRecoveryRequired):
        load_plan(path)
    with pytest.raises(GenerationPlanRecoveryRequired):
        load_plan_with_digest(path)
    assert recover_plan(path) == "committed"
    assert load_plan(path).digest == plan.digest
    assert recover_plan(path) == "nothing_pending"


def test_failed_publication_rolls_back_verified_prior_bytes(tmp_path, monkeypatch):
    path = tmp_path / "plan.json"
    first = GenerationPlan.create(None, "new", "before")
    digest = save_plan(path, first)
    before = path.read_bytes()
    second = first.revise({"goal": "after"})
    real_write = planning.atomic_verified_bytes

    def fail_target(target, payload, *, label="External write"):
        if Path(target) == path:
            raise OSError("simulated write failure")
        return real_write(target, payload, label=label)

    monkeypatch.setattr(planning, "atomic_verified_bytes", fail_target)
    with pytest.raises(OSError, match="simulated"):
        save_plan(path, second, expected_digest=digest)
    assert path.read_bytes() == before
    assert not path.with_name(path.name + ".pending.json").exists()


def test_external_target_change_during_failure_is_preserved_for_recovery(tmp_path, monkeypatch):
    path = tmp_path / "plan.json"
    first = GenerationPlan.create(None, "new", "before")
    token = save_plan(path, first)
    second = first.revise({"goal": "after"})
    real_write = planning.atomic_verified_bytes
    external = b"external concurrent bytes"

    def replace_then_fail(target, payload, *, label="External write"):
        if Path(target) == path:
            path.write_bytes(external)
            raise OSError("simulated concurrent replacement")
        return real_write(target, payload, label=label)

    monkeypatch.setattr(planning, "atomic_verified_bytes", replace_then_fail)
    with pytest.raises(GenerationPlanRecoveryRequired, match="automatic rollback"):
        save_plan(path, second, expected_digest=token)
    assert path.read_bytes() == external
    assert path.with_name(path.name + ".pending.json").exists()


def test_no_live_capabilities_keeps_export_but_blocks_execution_and_exact_replay():
    plan = GenerationPlan.create(_record(resources=False), "reproduce", source_identity=_allowed_identity())
    result = assess_readiness(plan, "forge", source_current=_allowed_identity())

    assert not result.ready and not result.exact_replay
    assert result.export_available and result.translation is not None
    assert "adapter_capabilities_missing" in _codes(result)
    assert result.to_dict()["export_available"] is True


def test_exact_replay_requires_lossless_translation_and_full_verified_identity():
    record = _record()
    plan = GenerationPlan.create(record, "reproduce", source_identity=_allowed_identity())
    registry = _Registry()
    result = assess_readiness(
        plan,
        "forge",
        registry=registry,
        capabilities=_capabilities(),
        source_current=_allowed_identity(),
    )

    assert result.ready and result.exact_replay and result.issues == ()
    assert registry.calls == [("sha256:" + SHA, {"role": "checkpoint", "family": "sdxl"})]


def test_live_swarm_probe_vocabulary_and_flat_checkpoint_hash_are_supported():
    record = _record(resources=False)
    record.format = "swarmui"
    record.generator_version = "0.9.synthetic"
    record.model = "fabricated.safetensors"
    record.model_hash = SHA
    record.stages = [record.stages[0]]
    plan = GenerationPlan.create(record, "reproduce", source_identity=_allowed_identity())
    registry = _Registry()
    parameters = {
        "prompt": {}, "negativeprompt": {}, "model": {}, "width": {}, "height": {},
        "seed": {}, "steps": {}, "cfgscale": {}, "sampler": {}, "scheduler": {},
    }
    capabilities = {
        "healthy": True,
        "adapter_id": "collectigen.swarmui.t2i.v1",
        "target_format": "swarmui",
        "version": "0.9.synthetic",
        "server_id": "fabricated-server",
        "endpoint": "http://127.0.0.1:7801",
        "backend_ids": ["synthetic-local"],
        "resource_roles": ["checkpoint"],
        "stage_kinds": ["first_pass"],
        "input_kinds": [],
        "parameters": parameters,
        "fingerprint": "probe:" + "d" * 64,
    }

    result = assess_readiness(
        plan,
        "swarmui",
        registry=registry,
        capabilities=capabilities,
        source_current=_allowed_identity(),
    )
    assert result.ready and result.exact_replay
    assert registry.calls == [("sha256:" + SHA, {"role": "checkpoint"})]


@pytest.mark.parametrize(
    ("mutation", "expected"),
    [
        ({"resources": [GenerationResource(role="checkpoint", name="short", hashes={"sha256": "abc"})]}, "resource_hash_missing"),
        ({"extras": {"unknown_extension": {"setting": 1}}}, "lossy_translation"),
        ({"stages": [GenerationStage(kind="temporal_video").to_dict()]}, "lossy_translation"),
        ({"resources": [GenerationResource(role="extension", name="fabricated", hashes={"sha256": SHA}).to_dict()]}, "lossy_translation"),
    ],
)
def test_partial_and_lossy_records_fail_closed_for_each_loss_shape(mutation, expected):
    plan = GenerationPlan.create(_record(resources=False), "variation", source_identity=_allowed_identity())
    revised = plan.revise(mutation)
    result = assess_readiness(revised, "forge", registry=_Registry(), capabilities=_capabilities(), source_current=_allowed_identity())
    assert expected in _codes(result)
    assert not result.ready and not result.exact_replay


@pytest.mark.parametrize("protected", [False, True])
def test_resource_ambiguity_version_family_role_and_protection_fail_closed(protected):
    resource = GenerationResource(
        id="lora-1",
        role="lora",
        name="Fabricated LoRA",
        hashes={"sha256": SHA},
        version_id="version-2",
        compatibility=["sdxl", "flux"],
        provenance={"protected": protected},
    )
    plan = GenerationPlan.create(_record(resources=False), "variation", source_identity=_allowed_identity()).revise({"resources": [resource.to_dict()]})
    class Registry(_Registry):
        def resolve(self, *args, **kwargs):
            assert not protected, "Protected resources must not reach registry resolution"
            return super().resolve(*args, **kwargs)

    result = assess_readiness(
        plan,
        "forge",
        registry=Registry("ambiguous"),
        capabilities=_capabilities(supported_roles=["checkpoint"], supported_families=[]),
        source_current=_allowed_identity(),
    )
    assert {
        "protected_resource" if protected else "resource_ambiguous",
        "resource_role_unsupported", "resource_family_ambiguous", "resource_version_mismatch",
    }.issubset(_codes(result))


@pytest.mark.parametrize(
    ("resolved", "expected"),
    [
        ({"available": False, "verified": False, "sha256": "c" * 64}, "input_unavailable"),
        ({"available": True, "verified": False, "sha256": "c" * 64}, "input_unverified"),
        ({"available": True, "verified": True, "sha256": "d" * 64}, "stale_input"),
        ({"available": True, "verified": True, "sha256": "c" * 64, "protected": True}, "protected_input"),
    ],
)
def test_input_unavailable_unverified_stale_and_protected_states(resolved, expected):
    plan = GenerationPlan.create(_record(resources=False, inputs=True), "variation", source_identity=_allowed_identity())
    result = assess_readiness(
        plan,
        "forge",
        capabilities=_capabilities(),
        source_current=_allowed_identity(),
        input_resolver=lambda reference: resolved,
    )
    assert expected in _codes(result)


def test_stale_source_and_adapter_probe_are_explicit():
    plan = GenerationPlan.create(_record(resources=False), "variation", source_identity=_allowed_identity()).revise({
        "target_context": {"adapter_id": "forge-local", "adapter_version": "old", "fingerprint": "old"}
    })
    current = _allowed_identity()
    current["sha256"] = "e" * 64
    result = assess_readiness(plan, "forge", capabilities=_capabilities(), source_current=current)
    assert {"stale_source", "stale_adapter"}.issubset(_codes(result))


def test_registry_and_input_cancellation_propagate():
    class CancelRegistry:
        def resolve(self, *args, **kwargs):
            raise InterruptedError("cancelled")

    plan = GenerationPlan.create(_record(), "variation", source_identity=_allowed_identity())
    with pytest.raises(InterruptedError):
        assess_readiness(plan, "forge", registry=CancelRegistry(), capabilities=_capabilities(), source_current=_allowed_identity())

    inputs = GenerationPlan.create(_record(resources=False, inputs=True), "variation", source_identity=_allowed_identity())
    with pytest.raises(InterruptedError):
        assess_readiness(inputs, "forge", capabilities=_capabilities(), source_current=_allowed_identity(), input_resolver=lambda reference: (_ for _ in ()).throw(InterruptedError("cancelled")))


def test_source_adapter_loss_report_prevents_exact_replay():
    record = _record(resources=False)
    record.adapter_report = [GenerationSettingResult(source_path="workflow.widgets[2]", status="approximated", detail="Widget role inferred.")]
    plan = GenerationPlan.create(record, "reproduce", source_identity=_allowed_identity())
    result = assess_readiness(plan, "forge", capabilities=_capabilities(), source_current=_allowed_identity())
    assert "source_loss" in _codes(result)
    assert not result.exact_replay
