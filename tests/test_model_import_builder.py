"""Connected import construction and real-owner execution, synthetic files only."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path

import pytest

from core.model_engine_locations import SWARM_PATH_REVISION
from core.model_import_actions import ImportActionEnvironment
from core.model_import_builder import (build_import_plan, propose_remaining_import_plan,
    split_registration_choice, correct_saved_registration, saved_file_correction_moves)
from core.model_import_plan import ImportStep, ModelImportPlanService
from core.model_import_storage_actions import manual_cache_effects, paths_effects
from core.model_import_receipts import ImportReceiptStore
from core.model_resource_registry import ModelResourceRegistry, ModelResourceError
from core.model_scan_review import ModelScanReviewService
from core.model_scan_review import _encode
from core.model_workspace import IndexDeclaration
from core.model_use_leases import cache_state
from core.swarm_model_paths import SwarmModelPaths
from tests.test_model_workspace import model_bytes
from tests.test_swarm_model_paths import FakeManager, FakeTransport


@pytest.fixture
def workflow(tmp_path):
    transport = FakeTransport(); manager = FakeManager(tmp_path, transport)
    manager.record["source_revision"] = SWARM_PATH_REVISION; manager.save()
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    env = ImportActionEnvironment(registry, SwarmModelPaths(manager))
    env.workspace.save_destinations(str(tmp_path / "archive"), {}, expected_registry=registry.snapshot()[1],
        storage_policy={"mode": "tiered", "fast_root": str(tmp_path / "fast"), "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0})
    incoming = tmp_path / "incoming"; incoming.mkdir()
    source = incoming / "example.safetensors"; source.write_bytes(model_bytes())
    preview = env.workspace.preview_folder(incoming)
    draft = ModelScanReviewService(env.workspace).capture(preview,
        declarations=(IndexDeclaration(source, "checkpoint", "SDXL"),), selected_paths=(source,))
    choice = {"kind": "registration", "review": draft, "media_type": "Images"}
    service = ModelImportPlanService(ImportReceiptStore(tmp_path / "imports"), env.ports())
    return env, service, transport, source, choice


def test_full_registration_move_fast_and_swarm_path_workflow_reopens_without_repeating(workflow):
    env, service, transport, source, choice = workflow
    inventory = env.paths.read()
    token = env.registry.snapshot()[1]
    plan = build_import_plan(env, inventory.binding, [choice], organize=True, prepare_fast=True, share_fast_inventory=inventory)
    assert [step.kind for step in plan.steps] == ["registration", "move", "manual_cache", "paths"]
    review = service.review(plan)
    assert [row.status for row in review.steps] == ["ready", "waiting", "waiting", "waiting"]
    assert env.registry.snapshot()[1] == token and source.exists()
    assert not any(method == "ChangeServerSettings" for method, _ in transport.calls)
    approval = service.approve(review, confirmed=True)
    result = service.execute(approval, confirmed=True)
    assert result.status == "completed", result
    assert not source.exists()
    moved = Path(plan.steps[1].choices["destination"])
    fast = Path(plan.steps[2].expected_effects["destinations"][0])
    assert moved.read_bytes() == fast.read_bytes() == model_bytes()
    state = cache_state(env.registry.snapshot()[0])
    assert any(lease["kind"] == "manual" and lease["state"] == "active" for lease in state["leases"].values())
    count = sum(method == "ChangeServerSettings" for method, _ in transport.calls)
    reopened = ModelImportPlanService(service.receipts, env.ports())
    assert reopened.read(approval) == plan
    resumed = reopened.resume(approval, confirmed=True)
    assert resumed.status == "completed", resumed
    assert sum(method == "ChangeServerSettings" for method, _ in transport.calls) == count == 1


def test_saved_file_correction_reduces_only_exact_leaf_move(workflow):
    import json
    env, _, _, source, choice = workflow
    other = source.with_name("other.safetensors")
    other.write_bytes(model_bytes()[:-1] + b"4")
    review = ModelScanReviewService(env.workspace).capture(env.workspace.preview_folder(source.parent),
        declarations=(IndexDeclaration(source, "checkpoint", "SDXL"),
            IndexDeclaration(other, "checkpoint", "SDXL")), selected_paths=(source, other))
    choice["review"] = review
    plan = build_import_plan(env, env.source_binding_reader(), [choice], organize=True)
    kept, _ = split_registration_choice(choice, (other,))
    selection = {"review": json.loads(_encode(kept["review"]))}
    snapshot, _ = env.registry.snapshot()
    revised = correct_saved_registration(plan, 0, plan.steps[0], selection, snapshot)
    assert [step.step_id for step in revised.steps] == [plan.steps[0].step_id,
        next(step.step_id for step in plan.steps if step.kind == "move"
            and step.choices["selection"]["source"] == str(source))]
    assert revised.steps[1] == plan.steps[1] or revised.steps[1] == plan.steps[2]
    assert revised.source_binding == plan.source_binding and revised.registry_token == plan.registry_token
    with pytest.raises(ModelResourceError, match="already started"):
        correct_saved_registration(plan, 1, plan.steps[0], selection, snapshot)
    with pytest.raises(ModelResourceError, match="nonempty unchanged subset"):
        correct_saved_registration(plan, 0, plan.steps[0], plan.steps[0].choices, snapshot)
    malformed = replace(plan.steps[1], choices={**plan.steps[1].choices,
        "selection": {**plan.steps[1].choices["selection"], "source": str(other)}})
    with pytest.raises(ModelResourceError, match="reviewed consequences"):
        saved_file_correction_moves(replace(plan, steps=(plan.steps[0], malformed, *plan.steps[2:])), plan.steps[0].step_id)
    duplicate = replace(plan.steps[1], step_id="move_duplicate")
    with pytest.raises(ModelResourceError, match="uniquely"):
        saved_file_correction_moves(replace(plan, steps=(*plan.steps, duplicate)), plan.steps[0].step_id)
    kept["media_type"] = "Images"
    fast_plan = build_import_plan(env, env.source_binding_reader(), [kept], prepare_fast=True)
    assert saved_file_correction_moves(fast_plan, fast_plan.steps[0].step_id) == {}


def _saved_fast_subset(workflow, *, organize=False, same_identity=False, share_paths=False):
    env, service, _, source, choice = workflow
    other = source.with_name("excluded.safetensors")
    other.write_bytes(model_bytes() if same_identity else model_bytes()[:-1] + b"8")
    choice = deepcopy(choice)
    choice["review"] = ModelScanReviewService(env.workspace).capture(env.workspace.preview_folder(source.parent),
        declarations=(IndexDeclaration(source, "checkpoint", "SDXL"), IndexDeclaration(other, "checkpoint", "SDXL")),
        selected_paths=(source, other))
    plan = build_import_plan(env, env.source_binding_reader(), [choice], organize=organize,
        prepare_fast=not same_identity, share_fast_inventory=env.paths.read() if share_paths else None)
    kept, _ = split_registration_choice(choice, (other,))
    selection = {"review": json.loads(_encode(kept["review"]))}
    return env, service, source, other, plan, selection


@pytest.mark.parametrize("organize", [False, True])
@pytest.mark.parametrize("omit_paths", [False, True])
def test_saved_plain_fast_subset_reapproval_preserves_completed_prefix_and_archive(workflow, organize, omit_paths):
    env, service, transport, source, prefix_choice = workflow
    keep = source.with_name("keep.safetensors"); keep.write_bytes(model_bytes()[:-1] + b"5")
    changed = source.with_name("changed.safetensors"); changed.write_bytes(model_bytes()[:-1] + b"6")
    draft = ModelScanReviewService(env.workspace).capture(env.workspace.preview_folder(source.parent),
        declarations=(IndexDeclaration(keep, "checkpoint", "SDXL"), IndexDeclaration(changed, "checkpoint", "SDXL")),
        selected_paths=(keep, changed))
    choice = {"kind": "registration", "review": draft, "media_type": "Images"}
    plan = build_import_plan(env, env.source_binding_reader(), [prefix_choice, choice], organize=organize,
        prepare_fast=True, share_fast_inventory=env.paths.read() if omit_paths else None)
    settings_before = deepcopy((transport.values, transport.root))
    if omit_paths:
        with pytest.raises(ModelResourceError, match="other dependent work"):
            saved_file_correction_moves(plan, plan.steps[1].step_id)
        saved_file_correction_moves(plan, plan.steps[1].step_id, allow_omit_terminal_paths=True)
    approval = service.approve(service.review(plan), confirmed=True)
    changed.write_bytes(model_bytes()[:-1] + b"7")
    run = service.execute(approval, confirmed=True)
    assert run.status == "held" and run.steps[0].status == "completed"
    events = service.receipts.events(approval)
    prefix_events = [event for event in events if event["step_id"] == plan.steps[0].step_id
        and event["event"] != "reconciled"]
    kept, _ = split_registration_choice(choice, (changed,))
    selection = {"review": json.loads(_encode(kept["review"]))}
    before_registry = deepcopy(env.registry.snapshot())
    before_plan = deepcopy(plan)
    def correct(saved, prefix, context):
        assert prefix == 1
        snapshot, _ = env.observe(context)
        return correct_saved_registration(saved, prefix, plan.steps[1], selection, snapshot,
            allow_omit_terminal_paths=omit_paths)
    proposed = service.propose_remaining(approval, correct, expected_revision=approval)
    assert plan == before_plan and env.registry.snapshot() == before_registry
    after_proposal = service.receipts.events(approval)
    assert after_proposal[:len(events)] == events
    assert all(event["event"] == "reconciled" and event["step_id"] == plan.steps[0].step_id
        for event in after_proposal[len(events):])
    assert proposed.steps[0] == plan.steps[0]
    assert proposed.source_binding == plan.source_binding and proposed.registry_token == plan.registry_token
    old_cache = next(step for step in plan.steps if step.kind == "manual_cache")
    cache = proposed.steps[-1]
    assert not any(step.kind == "paths" for step in proposed.steps)
    assert cache.step_id == old_cache.step_id and cache.kind == "manual_cache"
    excluded_path = next(step.choices["destination"] for step in plan.steps
        if step.kind == "move" and step.choices["selection"]["source"] == str(changed)) if organize else str(changed)
    expected = [row for row in old_cache.choices["requirements"]["resources"] if row["archive_path"] != excluded_path]
    assert cache.choices == {"requirements": {"resources": expected, "qualification": "unknown"}, "approved_cleanup": []}
    assert cache.expected_effects == manual_cache_effects(cache.choices, env.registry.snapshot()[0])
    removed_ids = {step.step_id for step in plan.steps} - {step.step_id for step in proposed.steps}
    assert cache.depends_on == tuple(dep for dep in old_cache.depends_on if dep not in removed_ids)
    assert not any(Path(path).exists() for path in cache.expected_effects["destinations"])
    assert service.read(approval) == plan  # proposal grants no approval or file effects
    review = service.review_remaining(approval, proposed)
    with pytest.raises(ModelResourceError, match="Confirm"):
        service.approve_revision(review)
    revision = service.approve_revision(review, confirmed=True)
    with pytest.raises(ModelResourceError, match="revision"):
        service.resume(approval, confirmed=True, expected_revision=approval)
    assert service.resume(approval, confirmed=True, expected_revision=revision).status == "completed"
    assert changed.read_bytes() == model_bytes()[:-1] + b"7"
    for row, destination in zip(expected, cache.expected_effects["destinations"]):
        assert Path(row["archive_path"]).read_bytes() == Path(destination).read_bytes()
    excluded_destination = next(destination for row, destination in zip(old_cache.choices["requirements"]["resources"],
        old_cache.expected_effects["destinations"]) if row["archive_path"] == excluded_path)
    assert not Path(excluded_destination).exists()
    reopened = ModelImportPlanService(service.receipts, env.ports())
    assert reopened.resume(approval, confirmed=True, expected_revision=revision).status == "completed"
    assert (transport.values, transport.root) == settings_before
    assert not any(method == "ChangeServerSettings" for method, _ in transport.calls)
    assert [event for event in service.receipts.events(approval)
        if event["step_id"] == plan.steps[0].step_id and event["event"] != "reconciled"] == prefix_events


def test_saved_plain_fast_same_identity_keeps_other_exact_archive_location(workflow):
    env, _, source, excluded, plan, selection = _saved_fast_subset(workflow, same_identity=True)
    identity = plan.steps[0].expected_effects["files"][0]["resource_id"]
    resource = {"resource_id": identity, "archive_path": str(source), "role": "checkpoint",
        "family": "SDXL", "media_type": "Images"}
    choices = {"requirements": {"resources": [resource], "qualification": "unknown"}, "approved_cleanup": []}
    snapshot = env.registry.snapshot()[0]
    cache = ImportStep("prepare_fast", "manual_cache", (plan.steps[0].step_id,), choices,
        manual_cache_effects(choices, snapshot))
    plan = replace(plan, steps=(*plan.steps, cache))
    revised = correct_saved_registration(plan, 0, plan.steps[0], selection, snapshot)
    assert revised.steps[-1] == cache  # same identity at the excluded path is not this member
    assert source.read_bytes() == excluded.read_bytes() == model_bytes()
    assert env.registry.snapshot()[0] == snapshot
    only_excluded = deepcopy(choices)
    only_excluded["requirements"]["resources"][0]["archive_path"] = str(excluded)
    cache = replace(cache, choices=only_excluded, expected_effects=manual_cache_effects(only_excluded, snapshot))
    with pytest.raises(ModelResourceError, match="nonempty exact Fast"):
        correct_saved_registration(replace(plan, steps=(*plan.steps[:-1], cache)), 0, plan.steps[0], selection, snapshot)


def test_saved_plain_fast_exclusion_preserves_independent_archive_and_existing_fast(workflow):
    from core.model_cache import CacheResource, ModelRequirementSet
    from core.model_resource_registry import inspect_model_resource
    env, service, _, source, _ = workflow
    archive = source.parent.parent / "independent-original.safetensors"
    archive.write_bytes(model_bytes()[:-1] + b"8")
    identity = env.registry.register(inspect_model_resource(archive), role="checkpoint", family="SDXL",
        expected_registry=env.registry.snapshot()[1])
    requirements = ModelRequirementSet((CacheResource(identity, archive, "checkpoint", "SDXL"),))
    existing = env.cache.apply_prepare(env.cache.preview_prepare(requirements,
        expected_registry=env.registry.snapshot()[1]), confirmed=True)
    assert existing.status == "complete"
    initial_cache = deepcopy(cache_state(env.registry.snapshot()[0]))
    env, service, _, excluded, plan, selection = _saved_fast_subset(workflow)
    assert next(row["resource_id"] for row in plan.steps[0].expected_effects["files"]
        if row["path"] == str(excluded)) == identity
    approval = service.approve(service.review(plan), confirmed=True)
    excluded.write_bytes(model_bytes()[:-1] + b"9")
    assert service.execute(approval, confirmed=True).status == "held"
    proposed = service.propose_remaining(approval, lambda saved, prefix, context: correct_saved_registration(
        saved, prefix, saved.steps[0], selection, env.observe(context)[0]), expected_revision=approval)
    revision = service.approve_revision(service.review_remaining(approval, proposed), confirmed=True)
    assert service.resume(approval, confirmed=True, expected_revision=revision).status == "completed"
    snapshot = env.registry.snapshot()[0]
    assert archive.read_bytes() == existing.bindings[0].path.read_bytes() == model_bytes()[:-1] + b"8"
    assert excluded.read_bytes() == model_bytes()[:-1] + b"9"
    assert any(row["path"] == str(archive) for row in snapshot["resources"][identity]["locations"])
    for key in ("entries", "leases", "operations"):
        for identity, value in initial_cache[key].items():
            assert cache_state(snapshot)[key][identity] == value


def test_saved_plain_fast_bound_owner_cannot_be_revised(workflow, monkeypatch):
    env, service, _, _, plan, selection = _saved_fast_subset(workflow)
    approval = service.approve(service.review(plan), confirmed=True)
    apply_prepare = env.cache.apply_prepare
    def interrupted(preview, **kwargs):
        bind = kwargs["operation_started"]
        def bind_then_stop(reference):
            bind(reference)
            raise OSError("Synthetic interruption after exact cache owner binding")
        return apply_prepare(preview, **{**kwargs, "operation_started": bind_then_stop})
    monkeypatch.setattr(env.cache, "apply_prepare", interrupted)
    assert service.execute(approval, confirmed=True).status != "completed"
    starts = [event for event in service.receipts.events(approval)
        if event["step_id"] == plan.steps[-1].step_id and event["event"] == "started"]
    assert len(starts) == 1 and len(cache_state(env.registry.snapshot()[0])["operations"]) == 1
    def forbidden(*_):
        pytest.fail("An unresolved native owner reached the revision callback")
    with pytest.raises(ModelResourceError):
        service.propose_remaining(approval, forbidden, expected_revision=approval)
    assert [event for event in service.receipts.events(approval)
        if event["step_id"] == plan.steps[-1].step_id and event["event"] == "started"] == starts
    assert service.read(approval) == plan
    monkeypatch.setattr(env.cache, "apply_prepare", apply_prepare)
    # The combined ledger cannot use an unfinished Fast operation to prove an
    # earlier registration's new registry token. Preserve that hold and resolve
    # the original native owner, rather than changing the plan or starting anew.
    held = service.resume(approval, confirmed=True)
    assert held.status == "held"
    operation_id = next(iter(cache_state(env.registry.snapshot()[0])["operations"]))
    recovery = env.cache.preview_recovery(operation_id)
    assert env.cache.recover(recovery, confirmed=True).status == "complete"
    assert service.resume(approval, confirmed=True).status == "completed"
    assert len(cache_state(env.registry.snapshot()[0])["operations"]) == 1


def test_saved_terminal_paths_omission_requires_explicit_choice_and_valid_prefix(workflow):
    env, _, _, _, plan, selection = _saved_fast_subset(workflow, share_paths=True)
    before = deepcopy(plan)
    with pytest.raises(ModelResourceError, match="other dependent work"):
        correct_saved_registration(plan, 0, plan.steps[0], selection, env.registry.snapshot()[0])
    for flag in (1, "yes", None):
        with pytest.raises(ModelResourceError, match="Explicitly"):
            saved_file_correction_moves(plan, plan.steps[0].step_id, allow_omit_terminal_paths=flag)
    for prefix in (-1, len(plan.steps) + 1, True):
        with pytest.raises(ModelResourceError, match="prefix"):
            correct_saved_registration(plan, prefix, plan.steps[0], selection,
                env.registry.snapshot()[0], allow_omit_terminal_paths=True)
    with pytest.raises(ModelResourceError, match="Started folder sharing"):
        correct_saved_registration(plan, len(plan.steps), plan.steps[0], selection,
            env.registry.snapshot()[0], allow_omit_terminal_paths=True)
    assert plan == before


@pytest.mark.parametrize("organize", [False, True])
def test_saved_terminal_single_folder_omission_keeps_direct_registration_and_moves(workflow, organize):
    env, _, source, _, plan, selection = _saved_fast_subset(workflow, organize=organize, share_paths=True)
    snapshot = env.registry.snapshot()[0]
    path = plan.steps[-1]
    choices = deepcopy(path.choices)
    choices.update(mode="single", model_root=choices["inventory"]["model_root"], prepared_steps=[])
    retained = plan.steps[:-2]
    path = replace(path, choices=choices, depends_on=tuple(step.step_id for step in retained),
        expected_effects=paths_effects(choices, snapshot))
    plan = replace(plan, steps=(*retained, path))
    proposed = correct_saved_registration(plan, 0, plan.steps[0], selection, snapshot,
        allow_omit_terminal_paths=True)
    assert [step.kind for step in proposed.steps] == (["registration", "move"] if organize else ["registration"])
    assert proposed.steps[0].step_id == plan.steps[0].step_id
    if organize:
        expected_move = next(step for step in retained if step.kind == "move"
            and step.choices["selection"]["source"] == str(source))
        assert proposed.steps[1] == expected_move
    assert env.registry.snapshot()[0] == snapshot and source.exists()


@pytest.mark.parametrize("change", ["nonterminal", "two_paths", "consumer", "bad_dependency",
    "duplicate_id", "bad_choices", "wrong_effect", "qualified", "cleanup", "acquisition", "companions"])
def test_saved_terminal_paths_omission_does_not_hide_unsupported_graph(workflow, change):
    env, _, _, _, plan, selection = _saved_fast_subset(workflow, organize=True, share_paths=True)
    steps = deepcopy(list(plan.steps)); path = steps[-1]; cache = steps[-2]
    if change == "nonterminal": steps[-2:] = [path, cache]
    elif change == "two_paths": steps.append(replace(path, step_id="other_paths"))
    elif change == "consumer": steps.append(replace(steps[0], step_id="consumer", depends_on=(path.step_id,)))
    elif change == "bad_dependency": steps[-1] = replace(path, depends_on=("missing",))
    elif change == "duplicate_id": steps[-1] = replace(path, step_id=steps[0].step_id)
    elif change == "bad_choices": path.choices["future_authority"] = True
    elif change == "wrong_effect": path.expected_effects["action"] = "unknown"
    elif change == "qualified": cache.choices["requirements"]["companion_request"] = {}
    elif change == "cleanup": cache.choices["approved_cleanup"] = [{"path": "must-not-delete"}]
    elif change in {"acquisition", "companions"}:
        steps.insert(-1, ImportStep("unsupported", change, (), {}, {}))
    malformed = replace(plan, steps=tuple(steps))
    before_registry = env.registry.snapshot()
    with pytest.raises(ModelResourceError):
        correct_saved_registration(malformed, 0, plan.steps[0], selection,
            before_registry[0], allow_omit_terminal_paths=True)
    assert env.registry.snapshot() == before_registry


def test_saved_terminal_paths_bound_owner_cannot_reach_omission_proposer(workflow):
    env, service, _, _, plan, _ = _saved_fast_subset(workflow, share_paths=True)
    transport = workflow[2]; transport.send_mode = "lost_before"
    approval = service.approve(service.review(plan), confirmed=True)
    assert service.execute(approval, confirmed=True).status != "completed"
    events = service.receipts.events(approval)
    starts = [event for event in events if event["step_id"] == plan.steps[-1].step_id
        and event["event"] == "started"]
    assert len(starts) == 1
    calls = sum(method == "ChangeServerSettings" for method, _ in transport.calls)
    def forbidden(*_):
        pytest.fail("A bound paths owner reached the optional-omission proposer")
    with pytest.raises(ModelResourceError):
        service.propose_remaining(approval, forbidden, expected_revision=approval)
    assert service.read(approval) == plan
    assert [event for event in service.receipts.events(approval)
        if event["step_id"] == plan.steps[-1].step_id and event["event"] == "started"] == starts
    assert sum(method == "ChangeServerSettings" for method, _ in transport.calls) == calls


@pytest.mark.parametrize("change", ["qualified", "cleanup", "paths", "acquisition", "two_caches",
    "missing_dependency", "extra_dependency", "wrong_path", "wrong_identity", "wrong_role", "wrong_family",
    "wrong_media", "duplicate_member", "changed_effects", "ambiguous_origin"])
def test_saved_plain_fast_correction_refuses_unsupported_or_ambiguous_graph(workflow, change):
    env, _, _, _, plan, selection = _saved_fast_subset(workflow, organize=True)
    cache = deepcopy(plan.steps[-1])
    choices, effects = cache.choices, cache.expected_effects
    resources = choices["requirements"]["resources"]
    steps = list(plan.steps)
    if change == "qualified": choices["requirements"]["companion_request"] = {}
    elif change == "cleanup": choices["approved_cleanup"] = [{"path": "must-not-delete"}]
    elif change in ("paths", "acquisition"):
        steps.insert(-1, ImportStep("unsupported", change, (), {}, {}))
    elif change == "two_caches": steps.insert(-1, replace(cache, step_id="another_fast"))
    elif change == "missing_dependency": cache = replace(cache, depends_on=cache.depends_on[:-1])
    elif change == "extra_dependency": cache = replace(cache, depends_on=(*cache.depends_on, plan.steps[0].step_id))
    elif change.startswith("wrong_"):
        key, value = {"wrong_path": ("archive_path", "other-archive"), "wrong_identity": ("resource_id", "sha256:" + "f" * 64),
            "wrong_role": ("role", "lora"), "wrong_family": ("family", "SD1"), "wrong_media": ("media_type", "Video")}[change]
        resources[0][key] = value
        effects["resources"] = deepcopy(resources)
    elif change == "duplicate_member":
        resources.append(deepcopy(resources[0])); effects["resources"] = deepcopy(resources)
    elif change == "changed_effects": effects["resources"] = []
    elif change == "ambiguous_origin":
        # Two reviewed moves claim the same future Archive source. No content-ID guess.
        second = deepcopy(steps[2]); second.choices["selection"] = deepcopy(steps[1].choices["selection"])
        second.choices["destination"] = steps[1].choices["destination"]
        second.expected_effects.update(selection=deepcopy(second.choices["selection"]), destination=second.choices["destination"])
        steps[2] = second
    steps[-1] = cache
    with pytest.raises(ModelResourceError):
        correct_saved_registration(replace(plan, steps=tuple(steps)), 0, plan.steps[0], selection, env.registry.snapshot()[0])


def test_video_import_requires_explicit_media_and_uses_saved_video_folder(workflow, tmp_path):
    env, _, _, source, choice = workflow
    choice["review"] = replace(choice["review"], declarations=(IndexDeclaration(source, "checkpoint", "Wan2.2"),))
    choice.pop("media_type")
    with pytest.raises(ModelResourceError, match="Choose Images or Video"):
        build_import_plan(env, env.source_binding_reader(), [choice], organize=True)
    choice["media_type"] = "Images"
    with pytest.raises(ModelResourceError, match="video model family"):
        build_import_plan(env, env.source_binding_reader(), [choice], organize=True)
    choice["media_type"] = "Video"
    with pytest.raises(ModelResourceError, match="Folder Locations"):
        build_import_plan(env, env.source_binding_reader(), [choice], organize=True)
    video_root = tmp_path / "video"
    env.workspace.save_destinations(str(tmp_path / "archive"), {},
        expected_registry=env.registry.snapshot()[1], family_destinations={"Video:Wan2.2": str(video_root)})
    plan = build_import_plan(env, env.source_binding_reader(), [choice], organize=True)
    assert plan.steps[1].choices["selection"]["media_type"] == "Video"
    assert plan.steps[1].choices["destination"] == str(video_root / "Main Models" / source.name)


def test_split_registration_choice_preserves_exact_disjoint_files_and_requires_new_media(workflow, tmp_path):
    env, _, _, source, _ = workflow
    second = source.with_name("video.safetensors")
    second.write_bytes(model_bytes()[:-1] + b"5")
    draft = ModelScanReviewService(env.workspace).capture(env.workspace.preview_folder(source.parent),
        declarations=(IndexDeclaration(source, "lora", "SDXL"), IndexDeclaration(second, "checkpoint", "Wan2.2")),
        selected_paths=(source, second))
    original = {"kind": "registration", "review": draft, "media_type": "Images"}
    with pytest.raises(ModelResourceError, match="at least one"):
        split_registration_choice(original, ())
    with pytest.raises(ModelResourceError, match="at least one"):
        split_registration_choice(original, (source, second))
    first, video = split_registration_choice(original, (second,))
    assert original["review"] == draft and original["media_type"] == "Images"
    assert first["review"].selected_paths == (source,)
    assert video["review"].selected_paths == (second,)
    assert {(row.role, row.family) for row in first["review"].declarations} == {("lora", "SDXL")}
    assert {(row.role, row.family) for row in video["review"].declarations} == {("checkpoint", "Wan2.2")}
    assert "media_type" not in first and "media_type" not in video
    first["media_type"] = "Images"; video["media_type"] = "Video"
    plan = build_import_plan(env, env.source_binding_reader(), (first, video), organize=False)
    assert [step.kind for step in plan.steps] == ["registration", "registration"]


def test_changed_layout_after_approval_holds_before_registration(workflow):
    env, service, _, source, choice = workflow
    plan = build_import_plan(env, env.source_binding_reader(), [choice], organize=True)
    approval = service.approve(service.review(plan), confirmed=True)
    env.workspace.save_destinations(str(source.parent / "other"), {}, expected_registry=env.registry.snapshot()[1])
    token = env.registry.snapshot()[1]
    result = service.execute(approval, confirmed=True)
    assert result.status == "held" and source.exists() and env.registry.snapshot()[1] == token
    assert not service.receipts.events(approval)


def test_extra_unowned_fast_file_holds_engine_write_after_preparation(workflow, monkeypatch):
    env, service, transport, source, choice = workflow
    inventory = env.paths.read()
    plan = build_import_plan(env, inventory.binding, [choice], organize=True, prepare_fast=True, share_fast_inventory=inventory)
    approval = service.approve(service.review(plan), confirmed=True)
    port = service.ports["manual_cache"]
    original = port.execute
    def execute(*args, **kwargs):
        result = original(*args, **kwargs)
        target = Path(plan.steps[2].expected_effects["destinations"][0]).parent / "unowned.safetensors"
        target.write_bytes(model_bytes())
        return result
    monkeypatch.setattr(port, "execute", execute)
    result = service.execute(approval, confirmed=True)
    assert result.status == "held", result
    assert [row.status for row in result.steps[:3]] == ["completed"] * 3
    assert not any(method == "ChangeServerSettings" for method, _ in transport.calls)


def test_repeated_file_choices_are_held_without_any_effect(workflow):
    env, _, _, source, choice = workflow
    token = env.registry.snapshot()[1]
    with pytest.raises(ModelResourceError, match="same file"):
        build_import_plan(env, env.source_binding_reader(), [choice, choice], organize=True)
    assert source.exists() and env.registry.snapshot()[1] == token


def test_planned_fast_exposure_includes_existing_same_folder_cache(workflow):
    from core.model_cache import CacheResource, ModelRequirementSet
    from core.model_resource_registry import inspect_model_resource
    env, _, _, source, choice = workflow
    other = source.parent / "other.safetensors"; other.write_bytes(model_bytes()[:-1] + b"5")
    identity = env.registry.register(inspect_model_resource(other), role="checkpoint", family="SDXL", expected_registry=env.registry.snapshot()[1])
    requirements = ModelRequirementSet((CacheResource(identity, other, "checkpoint", "SDXL"),))
    outcome = env.cache.apply_prepare(env.cache.preview_prepare(requirements, expected_registry=env.registry.snapshot()[1]), confirmed=True)
    assert outcome.status == "complete"
    inventory = env.paths.read()
    plan = build_import_plan(env, inventory.binding, [choice], prepare_fast=True, share_fast_inventory=inventory)
    exposure = plan.steps[-1].expected_effects["exposed_resources"]
    assert {row["resource_id"] for row in exposure} == {identity, choice["review"].candidates[0].resource_id}


def test_fast_sharing_requires_preparation(workflow):
    env, _, _, _, choice = workflow
    inventory = env.paths.read()
    with pytest.raises(ModelResourceError, match="Include Fast"):
        build_import_plan(env, inventory.binding, [choice], share_fast_inventory=inventory)


def test_download_to_organized_location_and_resume_does_not_republish_original(workflow):
    import hashlib
    from core.model_workspace import preview_acquisition
    env, service, _, source, _ = workflow
    destination = source.parent / "downloaded.safetensors"
    raw = model_bytes()[:-1] + b"6"
    acquisition = preview_acquisition(provider="civitai", version="42", url="https://civitai.com/api/download/models/42",
        sha256=hashlib.sha256(raw).hexdigest(), size=len(raw), destination=destination, terms="Synthetic terms")
    calls = []
    def stream(*_):
        calls.append(True); yield raw
    env.acquisition_stream = stream
    plan = build_import_plan(env, env.source_binding_reader(), [{"kind": "acquisition", "plan": acquisition,
        "role": "lora", "family": "SDXL", "media_type": "Images"}], organize=True)
    assert [step.kind for step in plan.steps] == ["acquisition", "registration"]
    final = Path(plan.steps[0].choices["plan"]["destination"])
    assert final != destination and not final.exists()
    assert acquisition.destination == destination
    approval = service.approve(service.review(plan), confirmed=True)
    result = service.execute(approval, confirmed=True)
    assert result.status == "completed", result
    assert not destination.exists()
    assert final.read_bytes() == raw
    resumed = service.resume(approval, confirmed=True)
    assert resumed.status == "completed", resumed
    assert calls == [True] and not destination.exists() and final.read_bytes() == raw


def test_organized_download_rebases_its_explicit_companion_slot(workflow):
    import hashlib
    from core.model_workspace import preview_acquisition
    env, _, _, source, _ = workflow
    raw = model_bytes()
    acquisition = preview_acquisition(provider="civitai", version="42", url="https://civitai.com/api/download/models/42",
        sha256=hashlib.sha256(raw).hexdigest(), size=len(raw), destination=source.parent / "new.safetensors", terms="Synthetic")
    identity = "sha256:" + acquisition.sha256
    request = {"request": {"main_resource_id": identity}, "choices": [
        {"slot": "main", "resource_id": identity, "path": str(acquisition.destination), "role": "checkpoint", "family": "SDXL"}]}
    plan = build_import_plan(env, env.source_binding_reader(), [{"kind": "acquisition", "plan": acquisition,
        "role": "checkpoint", "family": "SDXL", "media_type": "Images"}], organize=True, prepare_fast=True, companion_requests=(request,))
    target = plan.steps[0].choices["plan"]["destination"]
    assert plan.steps[2].kind == "companions" and plan.steps[2].choices["choices"][0]["path"] == target
    assert plan.steps[3].choices["requirements"]["resources"] == [{
        "resource_id": identity, "archive_path": target, "role": "checkpoint", "family": "SDXL", "media_type": "Images"}]


def test_remaining_review_adds_exact_cleanup_without_repeating_completed_owner(tmp_path, monkeypatch):
    from core.model_import_actions import companion_effects
    from core.model_import_plan import ImportPlan, ImportStep
    from core.model_import_storage_actions import manual_cache_effects
    from tests.test_model_import_storage_actions import qualified_cache_fixture
    env, cache, victim = qualified_cache_fixture(tmp_path, monkeypatch, cleanup=True)
    companions = deepcopy(cache.choices["requirements"]["companion_request"])
    first = ImportStep("companions", "companions", (), companions, companion_effects(companions))
    choices = {**cache.choices, "approved_cleanup": []}
    cache = replace(cache, depends_on=(first.step_id,), choices=choices,
        expected_effects=manual_cache_effects(choices, env.registry.snapshot()[0]))
    plan = ImportPlan(env.source_binding_reader(), env.registry.snapshot()[1], (first, cache))
    service = ModelImportPlanService(ImportReceiptStore(tmp_path / "imports"), env.ports())
    approval = service.approve(service.review(plan), confirmed=True)
    run = service.execute(approval, confirmed=True)
    assert run.status == "held" and run.steps[0].status == "completed"
    assert victim.bindings[0].path.exists()
    before = service.receipts.events(approval)
    first_starts = [row for row in before if row["step_id"] == "companions" and row["event"] == "started"]
    proposed = propose_remaining_import_plan(env, service, approval, expected_revision=approval)
    assert proposed.steps[0] == first and proposed.registry_token == plan.registry_token
    victims = proposed.steps[1].choices["approved_cleanup"]
    assert len(victims) == 1 and victims[0]["path"] == str(victim.bindings[0].path)
    assert victim.bindings[0].path.exists()  # proposal and review remove nothing
    review = service.review_remaining(approval, proposed)
    revision = service.approve_revision(review, confirmed=True)
    with pytest.raises(ModelResourceError, match="revision"):
        service.resume(approval, confirmed=True, expected_revision=approval)
    run = service.resume(approval, confirmed=True, expected_revision=revision)
    assert run.status == "completed", run
    assert not victim.bindings[0].path.exists()
    assert service.resume(approval, confirmed=True, expected_revision=revision).status == "completed"
    after = service.receipts.events(approval)
    assert [row for row in after if row["step_id"] == "companions" and row["event"] == "started"] == first_starts


def test_proposed_fast_namespace_excludes_only_exact_reviewed_cleanup(workflow):
    from core.model_import_builder import planned_fast_paths
    from core.model_resource_registry import inspect_model_resource
    env, _, _, source, _ = workflow
    identity = env.registry.register(inspect_model_resource(source), role="checkpoint", family="SDXL",
        expected_registry=env.registry.snapshot()[1])
    resources = [{"resource_id": identity, "archive_path": str(source), "role": "checkpoint", "family": "SDXL", "media_type": "Images"}]
    from core.model_cache import CacheResource, ModelRequirementSet
    prepared = env.cache.apply_prepare(env.cache.preview_prepare(
        ModelRequirementSet((CacheResource(identity, source, "checkpoint", "SDXL"),)),
        expected_registry=env.registry.snapshot()[1]), confirmed=True)
    snapshot = env.registry.snapshot()[0]
    incoming = [{**resources[0], "resource_id": "sha256:" + "f" * 64}]
    _, before = planned_fast_paths(snapshot, env.paths.read(), incoming)
    _, after = planned_fast_paths(snapshot, env.paths.read(), incoming,
        excluded_paths=(prepared.bindings[0].path,))
    assert {row["resource_id"] for row in before} == {identity, incoming[0]["resource_id"]}
    assert {row["resource_id"] for row in after} == {incoming[0]["resource_id"]}
    assert prepared.bindings[0].path.exists()
