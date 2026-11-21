"""Connected synthetic ports exercise orchestration, not native owner behavior."""
from copy import deepcopy
from dataclasses import asdict, replace
import hashlib
from pathlib import Path

import pytest

from core.model_import_plan import (
    ActionOutcome, ActionPreview, ImportPlan, ImportStep, ModelImportPlanService,
    OwnerReceipt, parse_plan, plan_payload,
)
from core.model_import_receipts import ImportReceiptStore
from core.model_resource_registry import ModelResourceError
from core.swarm_model_paths import ROLE_FIELDS


def hashed(text): return hashlib.sha256(text.encode()).hexdigest()


def registration(root, token, resource):
    path = str(root / "model.safetensors")
    return {"review": {"schema_version": 1, "root": str(root), "registry_token": token,
        "candidates": [{"path": path, "resource_id": resource, "size": 128}],
        "declarations": [{"path": path, "role": "lora", "family": "SDXL"}],
        "selected_paths": [path], "held": []}}


def make_plan(tmp_path):
    token = hashed("initial registry")
    resource = "sha256:" + "a" * 64
    root = tmp_path / "model-source"
    source, target = str(root / "model.safetensors"), str(tmp_path / "archive" / "model.safetensors")
    choices = [
        ("register", "registration", registration(root, token, resource)),
        ("move", "move", {"selection": {"resource_id": resource, "source": source, "role": "lora", "family": "SDXL", "media_type": "Images"}, "destination": target}),
        ("download", "acquisition", {"plan": {"schema_version": 1, "provider": "hugging_face", "version": "b" * 40,
            "url": "https://huggingface.co/example/model/resolve/" + "b" * 40 + "/companion.safetensors",
            "sha256": "c" * 64, "size": 128, "destination": str(tmp_path / "download" / "model.safetensors"), "terms": "Reviewed synthetic license"}, "role": "vae", "family": "SDXL"}),
        ("register_download", "registration", registration(tmp_path / "download", token, "sha256:" + "c" * 64)),
        ("verify", "companions", {"request": {"main_resource_id": resource, "profile_id": "synthetic-exact-profile"},
            "choices": [{"slot": "vae", "resource_id": "sha256:" + "c" * 64, "path": str(tmp_path / "download" / "model.safetensors") }]}),
        ("prepare", "manual_cache", {"requirements": {"resources": [{"resource_id": resource, "archive_path": target, "role": "lora", "family": "SDXL", "media_type": "Images"}], "qualification": "unknown"}, "approved_cleanup": []}),
        ("paths", "paths", {"mode": "tiered", "inventory": {"model_root": str(root), "fingerprint": hashed("inventory")},
            "values": {key: str(tmp_path / "fast" / key) for key in ROLE_FIELDS}, "model_root": str(tmp_path / "fast"), "prepared_steps": ["prepare"]}),
    ]
    steps = []
    for name, kind, choice in choices:
        steps.append(ImportStep(name, kind, (steps[-1].step_id,) if steps else (), choice,
            {"operation": name, "resource_id": resource, "reviewed_consequence": kind}))
    return ImportPlan({"enrollment_id": "synthetic-enrollment", "endpoint": "http://127.0.0.1:7801"}, token, tuple(steps))


class World:
    def __init__(self, plan, tmp_path):
        self.token, self.source = plan.registry_token, deepcopy(plan.source_binding)
        self.root = tmp_path
        self.effects, self.pending, self.references = {}, set(), {}
        self.executions, self.recoveries, self.reconciliations = [], [], []
        self.fail_after_start = None
        self.fail_before_start = None
        self.return_not_started = None
        self.effect_override = {}
        self.hold_reconciliation = None
        self.missing_binding = False
        self.pins = set()
        self.proof_contexts = []
        self.proof_token_override = {}

    def reference(self, step):
        if step.step_id not in self.references:
            owners = {"registration": "model_registration", "move": "model_relocation", "acquisition": "model_acquisition",
                "companions": "model_registration", "manual_cache": "model_cache", "paths": "swarm_model_paths"}
            operation, locator, fingerprint = hashed(step.step_id)[:32], str(self.root / (step.step_id + ".json")), hashed("owner " + step.step_id)
            canonical = {"schema_version": 1, "reference_kind": "registry_transition" if step.kind in {"registration", "companions"} else "immutable_receipt",
                "owner": owners[step.kind], "operation_id": operation, "locator": locator, "fingerprint": fingerprint, "evidence": {"kind": step.kind}}
            self.references[step.step_id] = OwnerReceipt(step.kind, operation, locator, fingerprint, {"canonical_reference": canonical})
        return self.references[step.step_id]

    def preview(self, step, context):
        status = "ready" if set(step.depends_on) <= {row.step_id for row in context.completed} else "waiting"
        return ActionPreview(status, deepcopy(self.effect_override.get(step.step_id, step.expected_effects)), self.token, deepcopy(self.source), handle=object())

    def execute(self, step, preview, context, *, on_started, should_cancel=None, progress=None):
        if self.return_not_started == step.step_id:
            self.return_not_started = None
            return ActionOutcome("not_started", {}, self.token, message="No owner operation created")
        if self.fail_before_start == step.step_id:
            raise OSError("Failure before owner reference returned")
        reference = self.reference(step)
        if not self.missing_binding: on_started(reference)
        if context.prior_receipt:
            assert context.prior_receipt == reference
            self.recoveries.append(step.step_id)
        else:
            self.executions.append(step.step_id)
        if self.fail_after_start == step.step_id:
            self.pending.add(step.step_id)
            self.fail_after_start = None
            raise OSError("Interrupted after owner start")
        self.effects[step.step_id] = deepcopy(step.expected_effects)
        self.pending.discard(step.step_id)
        self.token = hashed(self.token + step.step_id)
        if step.kind == "manual_cache": self.pins.add(step.step_id)
        return ActionOutcome("completed", deepcopy(step.expected_effects), self.token, reference)

    def reconcile(self, step, receipt, context, *, should_cancel=None, progress=None):
        self.reconciliations.append(step.step_id)
        self.proof_contexts.append((step.step_id, tuple(row.step_id for row in context.completed)))
        if self.source != context.source_binding: raise ModelResourceError("Source binding changed")
        if self.hold_reconciliation == step.step_id:
            return ActionOutcome("uncertain", {}, self.token, receipt, "Canonical proof unavailable")
        assert receipt == self.reference(step)
        if step.step_id in self.effects:
            return ActionOutcome("completed", deepcopy(self.effects[step.step_id]), self.proof_token_override.get(step.step_id, self.token), receipt)
        if step.step_id in self.pending:
            return ActionOutcome("recoverable", deepcopy(step.expected_effects), self.token, receipt)
        return ActionOutcome("uncertain", {}, self.token, receipt, "No exact owner proof")


@pytest.fixture
def workflow(tmp_path):
    plan = make_plan(tmp_path)
    world = World(plan, tmp_path)
    store = ImportReceiptStore(tmp_path / "receipts")
    service = ModelImportPlanService(store, {step.kind: world for step in plan.steps})
    return service, world, plan


def approve(service, plan):
    review = service.review(plan)
    assert [row.status for row in review.steps] == ["ready"] + ["waiting"] * (len(plan.steps) - 1)
    return service.approve(review, confirmed=True)


def paused_prefix(workflow, count=2):
    service, world, plan = workflow
    identity = approve(service, plan)
    result = service.execute(identity, confirmed=True, should_cancel=lambda: len(world.executions) >= count)
    assert result.status == "cancelled" and len(world.executions) == count
    return identity


def test_recent_saved_import_summary_keeps_paused_work_distinct_from_completion(workflow):
    service, world, plan = workflow
    identity = paused_prefix(workflow)
    summary, = service.recent_saved_imports()
    assert summary["approval_id"] == identity
    assert summary["source"] == "Enrolled SwarmUI source"
    assert (summary["completed"], summary["total"]) == (2, len(plan.steps))
    assert summary["status"] == f"2 of {len(plan.steps)} recorded complete"
    assert not summary["error"]
    recorded_plan, recorded_token, states = service.read_recorded_import(identity)
    assert recorded_plan == plan and recorded_token == identity
    assert [states[step.step_id] for step in plan.steps] == ["completed", "completed"] + ["not_started"] * (len(plan.steps) - 2)
    token = service.revision_token(identity)
    assert service.resume(identity, confirmed=True, expected_revision=token).status == "completed"
    completed, = service.recent_saved_imports()
    assert completed["status"] == "Recorded complete · needs recheck"
    assert completed["completed"] == completed["total"] == len(plan.steps)
    _, _, states = service.read_recorded_import(identity)
    assert all(state == "completed" for state in states.values())


def test_recorded_fast_recovery_requires_exact_unfinished_bound_owner_and_revision(workflow):
    service, world, plan = workflow
    identity = approve(service, plan)
    with pytest.raises(ModelResourceError, match="No unique interrupted Fast owner"):
        service.recorded_fast_recovery(identity, expected_revision=identity)
    world.fail_after_start = "prepare"
    result = service.execute(identity, confirmed=True, expected_revision=identity)
    assert result.status == "uncertain"
    assert service.recorded_fast_recovery(identity, expected_revision=identity) == world.reference(plan.steps[5])
    with pytest.raises(ModelResourceError, match="stale"):
        service.recorded_fast_recovery(identity, expected_revision=hashed("other revision"))
    assert service.read_recorded_import(identity)[2]["prepare"] == "uncertain"
    assert world.recoveries == []  # Looking up the native owner performs no recovery.


def changed_suffix(plan, index=2, revision=1):
    steps = list(plan.steps)
    steps[index] = replace(steps[index], expected_effects={**steps[index].expected_effects, "renewed_review": revision})
    return replace(plan, steps=tuple(steps))


def test_remaining_revision_preserves_prefix_and_requires_current_display_token(workflow):
    service, world, plan = workflow
    identity = paused_prefix(workflow)
    original = (service.receipts.directory / identity / "plan.json").read_bytes()
    proposed = changed_suffix(plan)
    review = service.review_remaining(identity, proposed)
    assert review.prefix_length == 2 and review.registry_token == world.token
    assert [row.status for row in review.steps[:3]] == ["completed", "completed", "ready"]
    with pytest.raises(ModelResourceError, match="Confirm"):
        service.approve_revision(review)
    token = service.approve_revision(review, confirmed=True)
    assert token == service.revision_token(identity) != identity
    assert service.read(identity) == proposed
    assert (service.receipts.directory / identity / "plan.json").read_bytes() == original
    count = len(world.reconciliations)
    for expected in (None, identity):
        with pytest.raises(ModelResourceError, match="revision"):
            service.resume(identity, confirmed=True, expected_revision=expected)
    assert len(world.reconciliations) == count and len(world.executions) == 2
    reopened = ModelImportPlanService(service.receipts, service.ports)
    assert reopened.resume(identity, confirmed=True, expected_revision=token).status == "completed"
    assert world.executions == [step.step_id for step in plan.steps] and world.pins == {"prepare"}
    assert reopened.resume(identity, confirmed=True, expected_revision=token).status == "completed"
    intents = [row["step_id"] for row in service.receipts.events(identity) if row["event"] == "intent"]
    assert intents == [step.step_id for step in plan.steps]
    assert service.revision_token(identity) == token  # owner events do not stale the display revision


@pytest.mark.parametrize("change", ["prefix", "source", "initial_token", "remove_prefix"])
def test_revision_cannot_change_completed_prefix_or_original_binding(workflow, change):
    service, _, plan = workflow
    identity = paused_prefix(workflow)
    proposed = changed_suffix(plan)
    if change == "prefix": proposed = changed_suffix(proposed, index=0)
    if change == "source": proposed = replace(proposed, source_binding={"enrollment_id": "other"})
    if change == "initial_token": proposed = replace(proposed, registry_token=hashed("new initial token"))
    if change == "remove_prefix": proposed = replace(proposed, steps=(replace(proposed.steps[2], depends_on=()),))
    with pytest.raises(ModelResourceError):
        service.review_remaining(identity, proposed)
    assert service.revision_token(identity) == identity


@pytest.mark.parametrize("state", ["missing_owner", "bound_owner", "not_started"])
def test_any_suffix_intent_prevents_revision_even_without_completed_effect(workflow, state):
    service, world, plan = workflow
    identity = approve(service, plan)
    if state == "missing_owner": world.fail_before_start = "download"
    elif state == "bound_owner": world.fail_after_start = "download"
    else: world.return_not_started = "download"
    service.execute(identity, confirmed=True)
    with pytest.raises(ModelResourceError):
        service.review_remaining(identity, changed_suffix(plan))
    assert service.revision_token(identity) == identity


def test_revision_requires_fresh_canonical_prefix_proof(workflow):
    service, world, plan = workflow
    identity = paused_prefix(workflow)
    world.hold_reconciliation = "move"
    with pytest.raises(ModelResourceError, match="Reprove"):
        service.review_remaining(identity, changed_suffix(plan))
    assert service.revision_token(identity) == identity


def test_zero_prefix_cannot_rebase_unrelated_registry_drift(workflow):
    service, world, plan = workflow
    identity = approve(service, plan)
    world.token = hashed("unrelated registry drift")
    review = service.review_remaining(identity, changed_suffix(plan, index=0))
    assert review.prefix_length == 0 and all(row.status == "held" for row in review.steps)
    with pytest.raises(ModelResourceError, match="held"):
        service.approve_revision(review, confirmed=True)
    assert not world.executions


@pytest.mark.parametrize("change", ["review", "sibling", "registry", "completion"])
def test_stale_or_mutated_revision_review_cannot_publish(workflow, change):
    service, world, plan = workflow
    identity = paused_prefix(workflow)
    review = service.review_remaining(identity, changed_suffix(plan))
    if change == "review": review = replace(review, prefix_length=0)
    if change == "sibling":
        sibling = service.review_remaining(identity, changed_suffix(plan, revision=2))
        service.approve_revision(sibling, confirmed=True)
    if change == "registry": world.token = hashed("drift after reviewed prefix")
    if change == "completion": service.resume(identity, confirmed=True)
    with pytest.raises(ModelResourceError):
        service.approve_revision(review, confirmed=True)
    assert len([event for event in service.receipts.events(identity) if event["event"] == "revision"]) == (1 if change == "sibling" else 0)


@pytest.mark.parametrize("after_publication", [False, True])
def test_revision_publication_failure_never_repeats_completed_operations(workflow, monkeypatch, after_publication):
    service, world, plan = workflow
    identity = paused_prefix(workflow)
    proposed = changed_suffix(plan)
    review = service.review_remaining(identity, proposed)
    original = service.receipts._publish
    def fail(path, value):
        if value.get("event") == "revision":
            if after_publication: original(path, value)
            raise OSError("synthetic revision publication loss")
        return original(path, value)
    monkeypatch.setattr(service.receipts, "_publish", fail)
    with pytest.raises(OSError): service.approve_revision(review, confirmed=True)
    assert len(world.executions) == 2
    monkeypatch.setattr(service.receipts, "_publish", original)
    if after_publication:
        assert service.read(identity) == proposed
        token = service.revision_token(identity)
        with pytest.raises(ModelResourceError, match="revision"):
            service.resume(identity, confirmed=True)
    else:
        assert service.read(identity) == plan
        token = service.approve_revision(review, confirmed=True)
    assert service.resume(identity, confirmed=True, expected_revision=token).status == "completed"
    assert world.executions == [step.step_id for step in plan.steps]


def test_multiple_revisions_preserve_successively_completed_prefixes(workflow):
    service, world, plan = workflow
    identity = paused_prefix(workflow)
    first_plan = changed_suffix(plan)
    first = service.approve_revision(service.review_remaining(identity, first_plan), confirmed=True)
    assert service.resume(identity, confirmed=True, expected_revision=first,
        should_cancel=lambda: len(world.executions) >= 5).status == "cancelled"
    second_plan = changed_suffix(first_plan, index=5, revision=2)
    review = service.review_remaining(identity, second_plan)
    assert review.prefix_length == 5
    second = service.approve_revision(review, confirmed=True)
    assert first != second
    with pytest.raises(ModelResourceError, match="revision"):
        service.resume(identity, confirmed=True, expected_revision=first)
    assert service.resume(identity, confirmed=True, expected_revision=second).status == "completed"
    assert service.read(identity) == second_plan and world.executions == [step.step_id for step in plan.steps]


@pytest.mark.parametrize("change", ["prefix", "prefix_length", "parent_head", "prior_revision", "registry_token"])
def test_revision_metadata_is_validated_at_its_chronological_event(workflow, change):
    service, _, plan = workflow
    identity = paused_prefix(workflow)
    review = service.review_remaining(identity, changed_suffix(plan))
    payload = {"plan": plan_payload(review.plan), "prefix_length": review.prefix_length,
        "parent_head": review.parent_head, "prior_revision": review.prior_revision,
        "review_registry_token": review.registry_token, "review_fingerprint": review.fingerprint}
    if change == "prefix": payload["plan"]["steps"][0]["expected_effects"]["forged"] = True
    elif change == "prefix_length": payload["prefix_length"] = 1
    elif change == "registry_token": payload["review_registry_token"] = hashed("invented")
    else: payload[change] = hashed("invented")
    service.receipts.append(identity, "revision", "revision", payload)
    with pytest.raises(ModelResourceError): service.read(identity)


def test_revision_open_is_inert_and_revision_bound_is_explicit(workflow, monkeypatch):
    import core.model_import_plan as module
    service, world, plan = workflow
    identity = paused_prefix(workflow)
    token = service.approve_revision(service.review_remaining(identity, changed_suffix(plan)), confirmed=True)
    monkeypatch.setattr(world, "reconcile", lambda *_a, **_k: pytest.fail("Metadata open cannot reprove owners"))
    monkeypatch.setattr(world, "preview", lambda *_a, **_k: pytest.fail("Metadata open cannot preview models"))
    assert service.read(identity) == changed_suffix(plan)
    assert service.revision_token(identity) == token
    monkeypatch.setattr(module, "MAX_REVISIONS", 1)
    with pytest.raises(ModelResourceError, match="full"):
        service.review_remaining(identity, changed_suffix(plan, revision=2))


def test_revision_review_cannot_be_adopted_by_another_service(workflow):
    service, _, plan = workflow
    identity = paused_prefix(workflow)
    review = service.review_remaining(identity, changed_suffix(plan))
    reopened = ModelImportPlanService(service.receipts, service.ports)
    with pytest.raises(ModelResourceError, match="session"):
        reopened.approve_revision(review, confirmed=True)


def test_revision_can_remove_only_wholly_unstarted_tail(workflow):
    service, world, plan = workflow
    identity = paused_prefix(workflow)
    proposed = replace(plan, steps=plan.steps[:2])
    token = service.approve_revision(service.review_remaining(identity, proposed), confirmed=True)
    assert service.read_with_revision(identity) == (proposed, token)
    assert service.resume(identity, confirmed=True, expected_revision=token).status == "completed"
    assert world.executions == ["register", "move"] and not world.pins


def test_revision_cancellation_leaves_original_plan_and_owner_records(workflow):
    service, world, plan = workflow
    identity = paused_prefix(workflow)
    review = service.review_remaining(identity, changed_suffix(plan))
    with pytest.raises((ModelResourceError, InterruptedError)):
        service.approve_revision(review, confirmed=True, should_cancel=lambda: True)
    assert service.read_with_revision(identity) == (plan, identity)
    assert world.executions == ["register", "move"]


def test_propose_remaining_supplies_proven_context_without_approving_or_executing(workflow):
    service, world, plan = workflow
    identity = paused_prefix(workflow)
    seen = []
    def proposer(current, prefix, context):
        seen.append(context)
        assert current == plan and prefix == 2
        assert context.registry_token == world.token and context.source_binding == plan.source_binding
        assert [row.step_id for row in context.completed] == ["register", "move"]
        assert all(row.status == "completed" and row.receipt for row in context.completed)
        return changed_suffix(current)
    proposed = service.propose_remaining(identity, proposer, expected_revision=identity)
    assert seen and proposed == changed_suffix(plan)
    assert service.read_with_revision(identity) == (plan, identity)
    assert world.executions == ["register", "move"]
    assert not any(row["event"] == "revision" for row in service.receipts.events(identity))


def test_propose_remaining_rejects_stale_display_before_owner_reads(workflow, monkeypatch):
    service, world, plan = workflow
    identity = paused_prefix(workflow)
    service.approve_revision(service.review_remaining(identity, changed_suffix(plan)), confirmed=True)
    monkeypatch.setattr(world, "reconcile", lambda *_a, **_k: pytest.fail("Stale display must not read owner"))
    with pytest.raises(ModelResourceError, match="displayed"):
        service.propose_remaining(identity, lambda *_: pytest.fail("Stale callback"), expected_revision=identity)


def test_propose_remaining_cannot_mutate_protected_prefix_or_existing_metadata(workflow):
    service, _, plan = workflow
    identity = paused_prefix(workflow)
    def mutate(current, prefix, context):
        current.steps[0].expected_effects["forged"] = True
        context.source_binding.clear()
        return current
    with pytest.raises(ModelResourceError, match="byte-identical"):
        service.propose_remaining(identity, mutate, expected_revision=identity)
    assert service.read(identity) == plan


def test_full_supported_pipeline_executes_once_with_bound_receipts_and_manual_pins(workflow):
    service, world, plan = workflow
    identity = approve(service, plan)
    result = service.execute(identity, confirmed=True)
    assert result.status == "completed"
    assert world.executions == [step.step_id for step in plan.steps]
    assert len(service.receipts.events(identity)) == len(plan.steps) * 3
    assert world.pins == {"prepare"}
    assert all(row.receipt and row.effects == step.expected_effects for row, step in zip(result.steps, plan.steps))
    reopened = ModelImportPlanService(service.receipts, service.ports)
    again = reopened.resume(identity, confirmed=True)
    assert again.status == "completed" and world.executions == [step.step_id for step in plan.steps]
    assert world.reconciliations == [step.step_id for step in reversed(plan.steps)]
    for index, (_, proven) in enumerate(world.proof_contexts):
        assert proven == tuple(step.step_id for step in reversed(plan.steps))[:index]
    assert world.pins == {"prepare"}


def test_review_and_opening_never_execute_or_create_approval(workflow):
    service, world, plan = workflow
    review = service.review(plan)
    assert not service.receipts.directory.exists() and not world.executions
    with pytest.raises(ModelResourceError, match="Confirm"): service.approve(review)
    identity = service.approve(review, confirmed=True)
    assert service.read(identity) == plan and not world.executions
    with pytest.raises(ModelResourceError, match="Explicitly"): service.resume(identity)
    assert not service.receipts.events(identity)


@pytest.mark.parametrize("change", ["registry", "source", "cleanup"])
def test_unapproved_drift_stops_before_effects(workflow, change):
    service, world, plan = workflow
    identity = approve(service, plan)
    if change == "registry": world.token = hashed("outside modification")
    elif change == "source": world.source["enrollment_id"] = "other"
    else: world.effect_override["prepare"] = {**plan.steps[-2].expected_effects, "new_cleanup_victim": "unreviewed"}
    result = service.execute(identity, confirmed=True)
    assert result.status == "held"
    assert "prepare" not in world.executions and "paths" not in world.executions
    if change != "cleanup": assert not world.executions


@pytest.mark.parametrize("step_id", ["register", "move", "download", "register_download", "verify", "prepare", "paths"])
def test_resume_recovers_exact_owner_after_interruption_without_repeating_work(workflow, step_id):
    service, world, plan = workflow
    identity = approve(service, plan)
    world.fail_after_start = step_id
    first = service.execute(identity, confirmed=True)
    assert first.status == "uncertain" and world.executions[-1] == step_id
    result = service.resume(identity, confirmed=True)
    assert result.status == "completed"
    assert world.executions.count(step_id) == 1 and world.recoveries == [step_id]
    assert any(row["event"] == "reconciled" for row in service.receipts.events(identity))


def test_missing_started_reference_never_retries_blindly(workflow):
    service, world, plan = workflow
    identity = approve(service, plan)
    world.fail_before_start = "register"
    assert service.execute(identity, confirmed=True).status == "uncertain"
    world.fail_before_start = None
    result = service.resume(identity, confirmed=True)
    assert result.status == "held" and "receipt missing" in result.message
    assert not world.executions


def test_receipt_append_failure_blocks_owner_side_effects(workflow, monkeypatch):
    service, world, plan = workflow
    identity = approve(service, plan)
    append = service.receipts.append
    def fail(identity, event, *args):
        if event == "started": raise OSError("Cannot durably bind owner")
        return append(identity, event, *args)
    monkeypatch.setattr(service.receipts, "append", fail)
    assert service.execute(identity, confirmed=True).status == "uncertain"
    assert not world.executions


def test_missing_outcome_after_completed_owner_reconciles_without_reexecution(workflow, monkeypatch):
    service, world, plan = workflow
    identity = approve(service, plan)
    append = service.receipts.append
    failed = False
    def fail_once(identity, event, *args):
        nonlocal failed
        if event == "outcome" and not failed:
            failed = True
            raise OSError("Crash after owner completion")
        return append(identity, event, *args)
    monkeypatch.setattr(service.receipts, "append", fail_once)
    with pytest.raises(OSError): service.execute(identity, confirmed=True)
    assert world.executions == ["register"]
    assert service.resume(identity, confirmed=True).status == "completed"
    assert world.executions.count("register") == 1


def test_unknown_owner_proof_holds_preserves_pins_and_never_retries(workflow):
    service, world, plan = workflow
    identity = approve(service, plan)
    world.fail_after_start = "paths"
    assert service.execute(identity, confirmed=True).status == "uncertain"
    world.hold_reconciliation = "paths"
    result = service.resume(identity, confirmed=True)
    assert result.status == "uncertain" and world.pins == {"prepare"}
    assert world.executions.count("paths") == 1 and not world.recoveries


def test_explicit_proven_not_started_can_retry_after_fresh_preview(workflow):
    service, world, plan = workflow
    identity = approve(service, plan)
    world.return_not_started = "register"
    assert service.execute(identity, confirmed=True).status == "not_started"
    assert not world.executions
    assert service.resume(identity, confirmed=True).status == "completed"


def test_cancel_between_steps_keeps_completed_receipts_and_manual_pins(workflow):
    service, world, plan = workflow
    identity = approve(service, plan)
    result = service.execute(identity, confirmed=True, should_cancel=lambda: "prepare" in world.pins)
    assert result.status == "cancelled" and world.pins == {"prepare"} and "paths" not in world.executions
    assert service.resume(identity, confirmed=True).status == "completed"


def test_owner_cannot_claim_completion_without_started_hook(workflow):
    service, world, plan = workflow
    identity = approve(service, plan); world.missing_binding = True
    assert service.execute(identity, confirmed=True).status == "uncertain"
    assert service.resume(identity, confirmed=True).status == "held"


def test_tampered_review_and_unsupported_port_cannot_gain_approval(workflow):
    service, _, plan = workflow
    review = service.review(plan)
    changed = replace(review, fingerprint="0" * 64)
    with pytest.raises(ModelResourceError, match="unchanged"): service.approve(changed, confirmed=True)
    unavailable = ModelImportPlanService(service.receipts, {})
    with pytest.raises(ModelResourceError, match="held"): unavailable.approve(unavailable.review(plan), confirmed=True)


@pytest.mark.parametrize("change", ["kind", "cycle", "duplicate_step", "secret", "credential_url", "unknown_choice", "hash", "slot", "unrelated_preparation", "callable"])
def test_untrusted_plan_metadata_is_strict_and_inert(workflow, change):
    _, _, plan = workflow
    value = plan_payload(plan)
    if change == "kind": value["steps"][0]["kind"] = "python"
    elif change == "cycle": value["steps"][0]["depends_on"] = ["paths"]
    elif change == "duplicate_step": value["steps"][1]["step_id"] = "register"
    elif change == "secret": value["steps"][0]["choices"]["api_key"] = "private"
    elif change == "credential_url": value["steps"][2]["choices"]["plan"]["url"] += "?token=private"
    elif change == "unknown_choice": value["steps"][2]["choices"]["execute"] = "untrusted"
    elif change == "hash": value["steps"][2]["choices"]["plan"]["sha256"] = "short"
    elif change == "slot": value["steps"][4]["choices"]["choices"] *= 2
    elif change == "unrelated_preparation": value["steps"][-1]["choices"]["prepared_steps"] = ["register"]
    else: value["steps"][0]["expected_effects"]["run"] = lambda: None
    with pytest.raises(ModelResourceError): parse_plan(value)


def test_changed_owner_reference_is_held_before_any_effects(workflow):
    service, world, plan = workflow
    identity = approve(service, plan)
    reference = world.reference(plan.steps[0])
    world.references["register"] = replace(reference, fingerprint=hashed("forged normalized wrapper"))
    assert service.execute(identity, confirmed=True).status == "uncertain"
    assert not world.executions


def test_registration_review_retains_more_than_64_file_choices(workflow):
    _, _, plan = workflow
    payload = plan_payload(plan)
    review = payload["steps"][0]["choices"]["review"]
    original = review["candidates"][0]
    review["candidates"] = [{**original, "path": str(Path(review["root"]) / f"copy-{index}.safetensors")} for index in range(300)]
    review["selected_paths"] = [row["path"] for row in review["candidates"]]
    review["declarations"] = [{"path": path, "role": "lora", "family": "SDXL"} for path in review["selected_paths"]]
    parsed = parse_plan(payload)
    assert len(parsed.steps[0].choices["review"]["candidates"]) == 300


def test_cache_and_plan_step_bounds_remain_explicit(workflow):
    _, _, plan = workflow
    payload = plan_payload(plan)
    payload["steps"][-2]["choices"]["approved_cleanup"] = [{}] * 65
    with pytest.raises(ModelResourceError, match="Cleanup victims"): parse_plan(payload)
    payload = plan_payload(plan)
    payload["steps"] *= 19
    with pytest.raises(ModelResourceError, match="128"): parse_plan(payload)


def test_reverse_proof_cannot_reset_current_token_backwards(workflow):
    service, world, plan = workflow
    identity = approve(service, plan)
    assert service.execute(identity, confirmed=True).status == "completed"
    world.proof_token_override["register"] = plan.registry_token
    result = service.resume(identity, confirmed=True)
    assert result.status == "held" and "reverse owner reconciliation" in result.message
    assert len(world.executions) == len(plan.steps)


def test_interrupted_tail_is_proven_before_completed_prefix(workflow):
    service, world, plan = workflow
    identity = approve(service, plan)
    world.fail_after_start = "download"
    assert service.execute(identity, confirmed=True).status == "uncertain"
    world.proof_contexts.clear()
    assert service.resume(identity, confirmed=True).status == "completed"
    assert world.proof_contexts == [("download", ()), ("move", ("download",)), ("register", ("download", "move"))]


def test_recorded_input_token_discontinuity_rejected_before_ports(workflow):
    service, world, plan = workflow
    identity = approve(service, plan)
    service.receipts.append(identity, "intent", "register", {"attempt_id": "a" * 32,
        "registry_token": hashed("unrelated snapshot"), "expected_effects": plan.steps[0].expected_effects, "prior_receipt": None})
    with pytest.raises(ModelResourceError, match="prior exact outcome"):
        service.resume(identity, confirmed=True)
    assert not world.executions and not world.reconciliations


def test_crash_after_recovery_intent_reproves_inherited_owner_before_resuming(workflow, monkeypatch):
    service, world, plan = workflow
    identity = approve(service, plan)
    world.fail_after_start = "move"
    assert service.execute(identity, confirmed=True).status == "uncertain"
    append = service.receipts.append
    failed = False
    def crash_after_recovery_intent(identity, event, step, payload):
        nonlocal failed
        result = append(identity, event, step, payload)
        if event == "intent" and payload["prior_receipt"] is not None and not failed:
            failed = True
            raise OSError("Crash after recovery intent, before repeated owner callback")
        return result
    monkeypatch.setattr(service.receipts, "append", crash_after_recovery_intent)
    with pytest.raises(OSError): service.resume(identity, confirmed=True)
    assert not world.recoveries
    assert service.resume(identity, confirmed=True).status == "completed"
    assert world.executions.count("move") == 1 and world.recoveries == ["move"]


def test_not_started_cannot_advance_current_registry_revision(workflow, monkeypatch):
    service, world, plan = workflow
    identity = approve(service, plan)
    monkeypatch.setattr(world, "execute", lambda *a, **k: ActionOutcome("not_started", {}, hashed("unrelated state")))
    result = service.execute(identity, confirmed=True)
    assert result.status == "uncertain" and "cannot advance" in result.message
    assert not world.executions
