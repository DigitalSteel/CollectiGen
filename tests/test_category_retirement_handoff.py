"""Synthetic core handoff evidence, not a visible-control Qt journey."""
from threading import RLock, Thread, get_ident
from types import SimpleNamespace
import json

import pytest

from core.app_state import AppState
from core.automation_rule_conversion import CategoryRetirementAdmissionError
from core.background_jobs import BackgroundJobManager
from core.category_retirement import CategoryRetirementHold, classify_category_retirement
from core.category_retirement_handoff import CategoryRetirementNotificationError
from core.events import EventBus
from tests.test_category_retirement import OP, canonical_bytes, prepared_workspace


def application(session, *, exclusive=True):
    state = object.__new__(AppState)
    state.knowledge = session.live_tags
    state.events = EventBus()
    state.jobs = BackgroundJobManager()
    state._operation_lock = RLock()
    state._knowledge_authority_thread = get_ident()
    state._knowledge_authority_thread_bound = False
    state._operation_gate = {}
    state._bind_knowledge_authority_thread()
    job, started = state.jobs.try_acquire("Synthetic retirement", resource="io", exclusive=exclusive)
    assert started
    state._operation_gate = {"synthetic-retirement": job.id}
    state.unrelated_draft = {"keep": "unsaved editor"}
    state.reviews = SimpleNamespace(load=lambda: pytest.fail("handoff reloaded unrelated review state"))
    return state


def published(root):
    original, candidate, plan = prepared_workspace(root)
    _, result = candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    return original, candidate, plan, result


def finish(state, candidate):
    return state._complete_category_retirement(candidate, owner="synthetic-retirement")


def assert_held(candidate):
    with pytest.raises(CategoryRetirementAdmissionError): candidate.live_tags.rule_pair_admission.assert_clear()


def test_complete_handoff_preserves_shared_identity_and_refreshes_after_finalization(tmp_path):
    original, candidate, plan, result = published(tmp_path)
    tags, categories, patterns = original.live_tags, original.live_categories, original.live_patterns
    revision = tags._relationship_signature_revision
    state = application(original)
    observed = []
    def refreshed():
        tags.rule_pair_admission.assert_clear()
        assert original.ownership_state == candidate.ownership_state == "retired"
        assert not set(plan.target_ids).intersection(tags.tags)
        observed.append(True)
    state.events.subscribe("knowledge_changed", refreshed)
    successor, saved = finish(state, candidate)
    assert saved is result and observed == [True]
    assert state.knowledge is successor.live_tags is tags
    assert successor.live_categories is tags._categories is categories
    assert successor.live_patterns is patterns
    assert not successor.has_changes and successor.ownership_state == "active"
    assert tags._relationship_signature_revision > revision
    workspace, alias, semantic = (tags._app_relationship_workspace,
        tags._app_tag_alias_service, tags._app_tag_semantic_service)
    assert workspace.tags is alias.tags is semantic.tags is tags
    assert alias.workspace is semantic.workspace is workspace
    assert workspace.default_store.path == candidate.default_relationship_path
    assert workspace.user_store.path == candidate.user_relationship_path
    assert state.unrelated_draft == {"keep": "unsaved editor"}
    assert canonical_bytes(tmp_path, plan) == dict(plan.payloads)
    assert classify_category_retirement(tmp_path, OP).outcome == "complete"
    with pytest.raises(RuntimeError, match="retired"): finish(state, candidate)


@pytest.mark.parametrize("changed", ["tag", "category", "pattern", "staged_session"])
def test_competing_in_memory_drafts_refuse_without_erasing_them(tmp_path, changed):
    original, candidate, plan, _ = published(tmp_path)
    state = application(original)
    if changed == "tag": original.live_tags.tags[plan.target_ids[0]].notes = "new unsaved notes"
    elif changed == "category": original.live_categories.categories["eyes"].name = "New category draft"
    elif changed == "pattern": original.live_patterns.user_extras["new_draft"] = "keep"
    else: original._state.actions.append({"new_draft": "keep"})
    from core.category_retirement_handoff import live_authority_pin
    pin = live_authority_pin(original)
    with pytest.raises(CategoryRetirementHold, match="acquired edits"): finish(state, candidate)
    assert live_authority_pin(original) == pin
    assert original.ownership_state == "active"
    assert_held(candidate)
    assert canonical_bytes(tmp_path, plan) == dict(plan.payloads)


@pytest.mark.parametrize("changed", ["default", "participant", "receipt", "reference", "other_pending"])
def test_changed_evidence_holds_before_shared_installation(tmp_path, changed):
    original, candidate, plan, result = published(tmp_path)
    state = application(original)
    previous = original.live_tags.__dict__
    if changed == "default": candidate.live_categories.default_path.write_bytes(b"new default bytes")
    elif changed == "participant": (tmp_path / "tags.json").write_bytes(b"newer correction")
    elif changed == "receipt":
        path = result.backup_directory / "recovery.json"
        value = json.loads(path.read_bytes()); value["future_receipt"] = "changed"
        path.write_text(json.dumps(value), encoding="utf-8")
    elif changed == "reference":
        (candidate.live_tags.rule_pair_admission.pending_root / f"category-retirement.{OP}.json").write_bytes(b"changed")
    else: (candidate.live_tags.rule_pair_admission.pending_root / "other.json").write_bytes(b"{}")
    with pytest.raises(CategoryRetirementHold): finish(state, candidate)
    assert original.live_tags.__dict__ is previous
    assert_held(candidate)


@pytest.mark.parametrize("boundary", [0, 1, 2, "clear_before", "clear_after"])
def test_installation_and_clear_failure_restore_old_memory_not_completed_disk(tmp_path, monkeypatch, boundary):
    from core import category_retirement_handoff as module
    original, candidate, plan, _ = published(tmp_path)
    state = application(original)
    owners = (original.live_categories, original.live_patterns, original.live_tags)
    previous = tuple(owner.__dict__ for owner in owners)
    if isinstance(boundary, int):
        install = module._install_authority_state
        calls = 0
        def interrupted(owner, value):
            nonlocal calls
            current = calls; calls += 1
            install(owner, value)
            if current == boundary: raise OSError("synthetic installation interruption")
        monkeypatch.setattr(module, "_install_authority_state", interrupted)
    else:
        clear = module._clear_reference
        def interrupted_clear(path, raw):
            if boundary == "clear_after": clear(path, raw)
            raise OSError("synthetic finalization interruption")
        monkeypatch.setattr(module, "_clear_reference", interrupted_clear)
    with pytest.raises(CategoryRetirementHold, match="completed disk save remains held"): finish(state, candidate)
    assert all(owner.__dict__ is value for owner, value in zip(owners, previous))
    assert original.ownership_state == candidate.ownership_state == "active"
    assert_held(candidate)
    assert canonical_bytes(tmp_path, plan) == dict(plan.payloads)
    assert classify_category_retirement(tmp_path, OP).outcome == "complete"


def test_preparation_rechecks_new_draft_before_installing(tmp_path, monkeypatch):
    from core import category_retirement_handoff as module
    original, candidate, plan, _ = published(tmp_path)
    state = application(original)
    prepare = module._prepared_application_bundle
    def newer_draft(owner):
        bundle = prepare(owner)
        original.live_tags.tags[plan.target_ids[0]].notes = "retain newer in-memory edit"
        return bundle
    monkeypatch.setattr(module, "_prepared_application_bundle", newer_draft)
    with pytest.raises(CategoryRetirementHold, match="acquired edits"): finish(state, candidate)
    assert original.live_tags.tags[plan.target_ids[0]].notes == "retain newer in-memory edit"
    assert_held(candidate)


@pytest.mark.parametrize("changed", ["tag", "category", "pattern", "during_reload"])
def test_drafts_before_preparation_cannot_be_accepted_as_saved_baseline(tmp_path, monkeypatch, changed):
    from tests.test_category_retirement import bound_workspace
    original, tags = bound_workspace(tmp_path)
    if changed == "tag": tags.find("blue eyes").notes = "existing unsaved notes"
    elif changed == "category": original.live_categories.categories["eyes"].name = "Existing draft"
    elif changed == "pattern": original.live_patterns.user_extras["existing_draft"] = "keep"
    else:
        reload = original.prepare_detached_reload
        def interrupted():
            result = reload()
            tags.find("blue eyes").notes = "draft introduced during preparation"
            return result
        monkeypatch.setattr(original, "prepare_detached_reload", interrupted)
    with pytest.raises(CategoryRetirementHold):
        original.prepare_tag_retirement((tags.find("blue eyes").id,), reason="synthetic review")
    assert not (tmp_path / "backups").exists()
    assert tags.find("blue eyes") is not None
    assert original.ownership_state == "active"
    if changed in {"tag", "during_reload"}: assert tags.find("blue eyes").notes


def test_optional_character_identity_is_not_replaced_or_recovered(tmp_path, monkeypatch):
    from core.character_database import CharacterDatabase
    from core.tag_order_workspace import CategoryWorkspaceSession
    from tests.test_category_retirement import bound_workspace
    original, tags = bound_workspace(tmp_path)
    characters = CharacterDatabase(tmp_path / "characters", recover_interrupted=False)
    original = CategoryWorkspaceSession(tags, original.live_categories, original.live_patterns, characters)
    candidate, plan = original.prepare_tag_retirement((tags.find("blue eyes").id,), reason="synthetic correction")
    candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    state = application(original)
    previous = characters.__dict__
    successor, _ = finish(state, candidate)
    assert successor.characters is characters and characters.__dict__ is previous


def test_sealed_application_owner_cannot_transfer_to_another_thread(tmp_path):
    original, _, _, _ = published(tmp_path)
    state = application(original)
    state._operation_gate.clear()
    errors = []
    def bind():
        try: state._bind_knowledge_authority_thread()
        except CategoryRetirementHold as error: errors.append(error)
    thread = Thread(target=bind); thread.start(); thread.join(5)
    assert not thread.is_alive() and len(errors) == 1
    assert state._knowledge_authority_thread == get_ident()


@pytest.mark.parametrize("gate", ["unbound", "nonexclusive", "released", "foreign_owner", "foreign_knowledge", "wrong_thread"])
def test_application_adoption_requires_exact_owning_thread_and_operation(tmp_path, gate):
    original, candidate, _, _ = published(tmp_path)
    state = application(original, exclusive=gate != "nonexclusive")
    if gate == "unbound": state._knowledge_authority_thread_bound = False
    elif gate == "released": state.jobs.release(state._operation_gate["synthetic-retirement"])
    elif gate == "foreign_owner": state._operation_gate.clear()
    elif gate == "foreign_knowledge": state.knowledge = object()
    if gate == "wrong_thread":
        errors = []
        def run():
            try: finish(state, candidate)
            except Exception as error: errors.append(error)
        thread = Thread(target=run); thread.start(); thread.join(5)
        assert not thread.is_alive() and len(errors) == 1 and isinstance(errors[0], CategoryRetirementHold)
    else:
        with pytest.raises(CategoryRetirementHold): finish(state, candidate)
    assert_held(candidate)


def test_listener_error_reports_completed_save_not_disk_retry(tmp_path):
    original, candidate, plan, result = published(tmp_path)
    state = application(original)
    def fail(): raise OSError("synthetic view refresh failure")
    state.events.subscribe("knowledge_changed", fail)
    with pytest.raises(CategoryRetirementNotificationError) as observed: finish(state, candidate)
    assert observed.value.result is result
    assert observed.value.session.live_tags is state.knowledge
    state.knowledge.rule_pair_admission.assert_clear()
    assert not set(plan.target_ids).intersection(state.knowledge.tags)
    assert classify_category_retirement(tmp_path, OP).outcome == "complete"


def test_prepared_bundle_preserves_native_extras_and_retained_engine_invalidates(tmp_path, monkeypatch):
    from core import automation_repository, paths
    from tests.test_category_retirement import bound_workspace
    original, tags = bound_workspace(tmp_path)
    tags._payload_extras["future_tags"] = {"retain": ["café"]}; tags.save()
    original.live_categories.user_extras["future_categories"] = {"retain": "yes"}
    original.live_categories.save_user()
    original.live_patterns.user_extras["future_patterns"] = {"retain": True}
    original.live_patterns.save_user()
    from core.tag_order_workspace import CategoryWorkspaceSession
    original = CategoryWorkspaceSession(tags, original.live_categories, original.live_patterns)
    monkeypatch.setattr(paths, "DEFAULTS_DIR", original.live_categories.default_path.parent)
    monkeypatch.setattr(paths, "RELATIONSHIPS_PATH", original.user_relationship_path)
    monkeypatch.setattr(paths, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(automation_repository, "_ACTIVE_ENGINE_CACHE", None)
    old = automation_repository.active_automation_engine(tags)
    candidate, plan = original.prepare_tag_retirement((tags.find("blue eyes").id,), reason="synthetic correction")
    candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    finish(application(original), candidate)
    assert tags._payload_extras["future_tags"] == {"retain": ["café"]}
    assert original.live_categories.user_extras["future_categories"] == {"retain": "yes"}
    assert original.live_patterns.user_extras["future_patterns"] == {"retain": True}
    assert tags._payload() == json.loads(dict(plan.payloads)["tags.json"])
    assert original.live_categories.user_payload() == json.loads(dict(plan.payloads)["categories.json"])
    assert original.live_patterns.user_payload() == json.loads(dict(plan.payloads)["patterns.json"])
    assert tags._loaded_bytes == dict(plan.payloads)["tags.json"]
    with pytest.raises(RuntimeError, match="fresh evaluator"): old.project_tags(["black hair"])
    new = automation_repository.active_automation_engine(tags)
    assert new is not old and new.project_tags(["black hair"])[0] == ["black hair"]


def test_unavailable_hold_reinstatement_does_not_expose_stale_shared_authority(tmp_path, monkeypatch):
    from core import category_retirement_handoff as module
    original, candidate, plan, _ = published(tmp_path)
    state = application(original)
    revision = state.knowledge._relationship_signature_revision
    clear = module._clear_reference
    def removed_then_failed(path, raw):
        clear(path, raw)
        raise OSError("synthetic finalization return failure")
    def unavailable(path, raw): raise OSError("synthetic hold reinstatement unavailable")
    monkeypatch.setattr(module, "_clear_reference", removed_then_failed)
    monkeypatch.setattr(module, "_create_file", unavailable)
    with pytest.raises(CategoryRetirementHold, match="disk save is complete"): finish(state, candidate)
    assert not set(plan.target_ids).intersection(state.knowledge.tags)
    assert state.knowledge._relationship_signature_revision > revision
    assert original.ownership_state == candidate.ownership_state == "retired"
    assert canonical_bytes(tmp_path, plan) == dict(plan.payloads)
    assert classify_category_retirement(tmp_path, OP).outcome == "complete"


@pytest.mark.parametrize("installation_started", [False, True])
def test_unreadable_hold_never_exposes_partial_graph_or_erases_preinstall_draft(tmp_path, monkeypatch, installation_started):
    from core import category_retirement_handoff as module
    original, candidate, plan, _ = published(tmp_path)
    state = application(original)
    tags = state.knowledge
    before = [(owner, owner.__dict__) for owner in
        (original.live_categories, original.live_patterns, tags)]
    read, install = module._read, module._install_authority_state
    unreadable = False
    def fail_read(path, limit):
        if unreadable: raise OSError("synthetic recovery access unavailable")
        return read(path, limit)
    def fail_install(owner, prepared):
        nonlocal unreadable
        install(owner, prepared)
        unreadable = True
        raise OSError("synthetic partial installation failure")
    if installation_started:
        monkeypatch.setattr(module, "_install_authority_state", fail_install)
    else:
        prepare = module._prepared_application_bundle
        def competing_draft(candidate):
            nonlocal unreadable
            fresh = prepare(candidate)
            tags.tags[plan.target_ids[0]].notes = "preserve unsaved draft"
            unreadable = True
            return fresh
        monkeypatch.setattr(module, "_prepared_application_bundle", competing_draft)
    monkeypatch.setattr(module, "_read", fail_read)
    with pytest.raises(CategoryRetirementHold): finish(state, candidate)
    if installation_started:
        assert all(owner.__dict__ is not previous for owner, previous in before)
        assert not set(plan.target_ids).intersection(tags.tags)
        workspace = tags._app_relationship_workspace
        assert tags._categories is original.live_categories
        assert workspace.tags is tags._app_tag_alias_service.tags is tags._app_tag_semantic_service.tags is tags
        assert original.ownership_state == candidate.ownership_state == "retired"
    else:
        assert all(owner.__dict__ is previous for owner, previous in before)
        assert tags.tags[plan.target_ids[0]].notes == "preserve unsaved draft"
        assert original.ownership_state == candidate.ownership_state == "active"
    assert canonical_bytes(tmp_path, plan) == dict(plan.payloads)
    assert classify_category_retirement(tmp_path, OP).outcome == "complete"
