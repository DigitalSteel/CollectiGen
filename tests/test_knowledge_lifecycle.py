"""Pure synthetic lifecycle contracts; canonical writers are deliberately absent."""
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import pytest

from core import knowledge_lifecycle as module
from core.knowledge_lifecycle import (
    KnowledgeIdentityRef, KnowledgeLifecycleError, LifecycleEntry, LifecycleEnvelope,
    LifecycleTransition, RetirementProof, apply_transitions, enroll_current,
    parse_envelope, validate_namespace_pair,
)


def uid(value):
    return str(uuid5(NAMESPACE_URL, "synthetic-lifecycle/" + value))


def seed(kind="tag", names=("base", "survivor")):
    return enroll_current(namespace_id=uid("namespace"), enrollment_id=uid("enrollment"),
                          entity_kind=kind, effective_ids=names,
                          prepared_tokens={name: uid(kind + "/" + name) for name in names})


def live(envelope):
    return tuple(entry.reference.record_id for entry in envelope.entries if entry.state == "active")


def step(envelope, transitions=(), *, operation="operation", after=None, **overrides):
    arguments = {"operation_id": uid(operation), "expected_fingerprint": envelope.fingerprint,
                 "effective_before": live(envelope), "effective_after": live(envelope) if after is None else after}
    arguments.update(overrides)
    return apply_transitions(envelope, tuple(transitions), **arguments)


def proof(operation, *, archive=True):
    return RetirementProof(uid(operation), "native-removal-" + operation if archive else None,
                           "b" * 64 if archive else None)


def retired(envelope=None, *, operation="remove", archive=True):
    envelope = envelope or seed()
    reference = envelope.active_reference("base")
    result = step(envelope, [LifecycleTransition("retire", reference, proof(operation, archive=archive))],
                  operation=operation, after=("survivor",))
    return result, reference


def test_enrollment_roundtrips_is_deterministic_immutable_and_does_no_io(monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_bytes", lambda *_: pytest.fail("filesystem read"))
        patch.setattr(Path, "write_bytes", lambda *_: pytest.fail("filesystem write"))
        envelope = seed()
        assert envelope == seed()
        assert parse_envelope(envelope.to_bytes()) == envelope
        assert step(envelope) == envelope
    assert all(entry.origin == "enrolled_current" for entry in envelope.entries)
    with pytest.raises(FrozenInstanceError):
        envelope.namespace_id = uid("foreign")
    with pytest.raises(FrozenInstanceError):
        envelope.entries[0].reference.record_id = "other"


def test_default_only_category_has_identity_without_materialized_record():
    tags = seed()
    categories = seed("category", ("default_only", "local"))
    validate_namespace_pair(tags, categories)
    reference = categories.active_reference("default_only")
    assert reference.entity_kind == "category"
    # An override reset changes no effective identity, so requires no token or record creation.
    assert step(categories, [LifecycleTransition("preserve", reference)]) == categories


@pytest.mark.parametrize("problem", ["missing", "extra", "duplicate-token", "invalid-token", "duplicate-live-id"])
def test_enrollment_requires_exact_prepared_unique_tokens(problem):
    values = ("one", "two")
    tokens = {name: uid(name) for name in values}
    if problem == "missing":
        tokens.pop("one")
    elif problem == "extra":
        tokens["other"] = uid("other")
    elif problem == "duplicate-token":
        tokens["two"] = tokens["one"]
    elif problem == "invalid-token":
        tokens["two"] = "legacy-id"
    else:
        values = ("one", "one")
    with pytest.raises(KnowledgeLifecycleError):
        enroll_current(namespace_id=uid("n"), enrollment_id=uid("e"), entity_kind="tag",
                       effective_ids=values, prepared_tokens=tokens)


@pytest.mark.parametrize("change", [
    {"namespace_id": "name"}, {"namespace_id": "00000000-0000-0000-0000-000000000000"},
    {"entity_kind": "relationship"}, {"record_id": ""}, {"record_id": " padded "},
    {"record_id": "x" * 513}, {"incarnation_id": "first_seen"},
])
def test_reference_requires_typed_local_identity(change):
    value = seed().active_reference("base").payload()
    value.update(change)
    with pytest.raises(KnowledgeLifecycleError):
        KnowledgeIdentityRef(**value)


def test_exact_retire_restore_and_repeated_retirement_preserves_all_proofs():
    original = seed()
    removed, reference = retired(original)
    assert original.active_reference("base") == reference
    with pytest.raises(KnowledgeLifecycleError, match="inactive"):
        removed.active_reference("base")
    restored = step(removed, [LifecycleTransition("restore", reference, proof("remove"))],
                    operation="restore", after=("base", "survivor"))
    assert restored.active_reference("base") == reference
    again, _ = retired(restored, operation="remove-again")
    entry = next(item for item in again.entries if item.reference == reference)
    assert entry.retirements == (proof("remove"), proof("remove-again"))
    with pytest.raises(KnowledgeLifecycleError, match="latest"):
        step(again, [LifecycleTransition("restore", reference, proof("remove"))],
             operation="wrong-restore", after=("base", "survivor"))
    final = step(again, [LifecycleTransition("restore", reference, proof("remove-again"))],
                 operation="restore-again", after=("base", "survivor"))
    assert final.active_reference("base") == reference
    assert parse_envelope(final.to_bytes()) == final


def test_same_record_id_recreation_never_reuses_old_incarnation():
    removed, old = retired()
    new = replace(old, incarnation_id=uid("recreated-base"))
    recreated = step(removed, [LifecycleTransition("create", new)], after=("base", "survivor"))
    assert recreated.active_reference("base") == new
    assert any(entry.reference == old and entry.state == "retired" for entry in recreated.entries)
    assert len(recreated.entries) == len(removed.entries) + 1
    with pytest.raises(KnowledgeLifecycleError, match="current absence"):
        step(recreated, [LifecycleTransition("restore", old, proof("remove"))])
    with pytest.raises(KnowledgeLifecycleError, match="reuse"):
        step(removed, [LifecycleTransition("create", old)], after=("base", "survivor"))


def test_legacy_archive_cannot_restore_old_identity_but_explicit_new_baseline_can():
    removed, reference = retired(archive=False)
    with pytest.raises(KnowledgeLifecycleError, match="archived retirement"):
        step(removed, [LifecycleTransition("restore", reference, proof("remove", archive=False))],
             after=("base", "survivor"))
    new = replace(reference, incarnation_id=uid("legacy-recovery-new"))
    result = step(removed, [LifecycleTransition("create", new, origin="restored_legacy")],
                  after=("base", "survivor"))
    assert result.active_reference("base") != reference
    assert next(entry for entry in result.entries if entry.reference == new).origin == "restored_legacy"


def test_merge_preserves_survivor_and_retains_exact_donor_history():
    before = seed()
    donor, survivor = before.active_reference("base"), before.active_reference("survivor")
    result = step(before, [LifecycleTransition("redirect", donor, proof("merge"), survivor)],
                  operation="merge", after=("survivor",))
    assert result.active_reference("survivor") == survivor
    entry = next(entry for entry in result.entries if entry.reference == donor)
    assert entry.state == "redirected" and entry.successor == survivor
    assert parse_envelope(result.to_bytes()) == result
    with pytest.raises(KnowledgeLifecycleError, match="archived retirement"):
        step(result, [LifecycleTransition("restore", donor, proof("merge"))], after=("base", "survivor"))
    with pytest.raises(KnowledgeLifecycleError, match="redirected"):
        step(result, [LifecycleTransition("create", replace(donor, incarnation_id=uid("reuse-donor")))],
             after=("base", "survivor"))


def test_survivor_cannot_disappear_or_be_replaced_in_same_operation():
    before = seed()
    donor, survivor = before.active_reference("base"), before.active_reference("survivor")
    with pytest.raises(KnowledgeLifecycleError, match="survivor must remain"):
        step(before, [LifecycleTransition("redirect", donor, proof("merge"), survivor),
                      LifecycleTransition("retire", survivor, proof("merge"))],
             operation="merge", after=())


@pytest.mark.parametrize("which", ["namespace", "kind", "incarnation"])
def test_foreign_or_reused_identity_cannot_borrow_history(which):
    removed, reference = retired()
    values = {"namespace": {"namespace_id": uid("foreign")},
              "kind": {"entity_kind": "category"}, "incarnation": {"incarnation_id": uid("foreign-token")}}
    foreign = replace(reference, **values[which])
    with pytest.raises(KnowledgeLifecycleError):
        step(removed, [LifecycleTransition("restore", foreign, proof("remove"))], after=("base", "survivor"))


def test_import_maps_to_destination_identity_and_never_adopts_source_namespace():
    destination = seed()
    foreign = KnowledgeIdentityRef(uid("source-profile"), "tag", "imported", uid("source-token"))
    with pytest.raises(KnowledgeLifecycleError, match="foreign"):
        step(destination, [LifecycleTransition("create", foreign)], after=(*live(destination), "imported"))
    local = KnowledgeIdentityRef(destination.namespace_id, "tag", "imported", uid("destination-token"))
    result = step(destination, [LifecycleTransition("create", local)], after=(*live(destination), "imported"))
    assert result.active_reference("base") == destination.active_reference("base")
    assert result.active_reference("imported") == local


@pytest.mark.parametrize("which", ["namespace", "enrollment", "duplicate-token", "wrong-kind"])
def test_document_pair_rejects_partial_or_foreign_enrollment(which):
    tags, categories = seed(), seed("category", ("base",))
    if which == "namespace":
        categories = enroll_current(namespace_id=uid("elsewhere"), enrollment_id=tags.enrollment_id,
                                    entity_kind="category", effective_ids=("base",), prepared_tokens={"base": uid("c")})
    elif which == "enrollment":
        categories = replace(categories, enrollment_id=uid("later-enrollment"))
    elif which == "duplicate-token":
        categories = enroll_current(namespace_id=tags.namespace_id, enrollment_id=tags.enrollment_id,
                                    entity_kind="category", effective_ids=("base",),
                                    prepared_tokens={"base": tags.active_reference("base").incarnation_id})
    else:
        categories = tags
    with pytest.raises(KnowledgeLifecycleError):
        validate_namespace_pair(tags, categories)


def test_unknown_extension_values_survive_parse_retire_restore_without_aliasing():
    value = json.loads(seed().to_bytes())
    value["future_root"] = {"nested": [1, None, False, "漢字"]}
    token = seed().active_reference("base").incarnation_id
    value["incarnations"][token]["future_entry"] = {"unknown": ["kept"]}
    original = parse_envelope(json.dumps(value).encode())
    value["future_root"]["nested"].append("caller mutation")
    reference = original.active_reference("base")
    archive = RetirementProof(uid("remove"), "archive", "c" * 64, '{"future_proof":{"v":[1,2]}}')
    removed = step(original, [LifecycleTransition("retire", reference, archive)], operation="remove", after=("survivor",))
    restored = step(removed, [LifecycleTransition("restore", reference, archive)], operation="restore", after=live(original))
    current = json.loads(restored.to_bytes())
    assert current["future_root"] == {"nested": [1, None, False, "漢字"]}
    assert current["incarnations"][token]["future_entry"] == {"unknown": ["kept"]}
    assert current["incarnations"][token]["retirements"][0]["future_proof"] == {"v": [1, 2]}


@pytest.mark.parametrize("raw", [b"{}", b"null", b'{"schema_version":1,"schema_version":1}',
                                  b'{"value":NaN}', b"\xff", b'{"x":{"a":1,"a":2}}'])
def test_legacy_missing_duplicate_or_noncanonical_json_holds(raw):
    with pytest.raises(KnowledgeLifecycleError):
        parse_envelope(raw)


@pytest.mark.parametrize("field,value", [("schema_version", 2), ("schema_version", True),
                                          ("entity_kind", "relationship"), ("incarnations", [])])
def test_unknown_schema_or_inventory_is_not_writable(field, value):
    payload = json.loads(seed().to_bytes())
    payload[field] = value
    with pytest.raises(KnowledgeLifecycleError):
        parse_envelope(json.dumps(payload).encode())


@pytest.mark.parametrize("change", [{"state": "future"}, {"state": []}, {"origin": "inferred"},
                                     {"state": "retired"}, {"retirements": {}},
                                     {"successor": None}, {"transition_operation_id": "timestamp"}])
def test_invalid_entry_evidence_holds(change):
    payload = json.loads(seed().to_bytes())
    next(iter(payload["incarnations"].values())).update(change)
    with pytest.raises(KnowledgeLifecycleError):
        parse_envelope(json.dumps(payload).encode())


def test_duplicate_active_id_token_and_redirect_cycle_hold():
    base = seed()
    first, second = base.entries
    with pytest.raises(KnowledgeLifecycleError, match="Duplicate incarnation"):
        replace(base, entries=(first, first))
    with pytest.raises(KnowledgeLifecycleError, match="Duplicate active"):
        replace(base, entries=(first, replace(second, reference=replace(second.reference, record_id=first.reference.record_id))))
    left = replace(first, state="redirected", successor=second.reference,
                   transition_operation_id=uid("merge"), retirements=(proof("merge"),))
    right = replace(second, state="redirected", successor=first.reference,
                    transition_operation_id=uid("merge"), retirements=(proof("merge"),))
    with pytest.raises(KnowledgeLifecycleError, match="cycle"):
        replace(base, entries=(left, right))


@pytest.mark.parametrize("overrides", [
    {"expected_fingerprint": "0" * 64}, {"effective_before": ("base",)},
    {"effective_after": ("base",)}, {"operation_id": "unprepared"},
])
def test_stale_or_incomplete_canonical_context_holds(overrides):
    before = seed()
    with pytest.raises(KnowledgeLifecycleError):
        step(before, **overrides)
    assert before == seed()


def test_restore_requires_complete_exact_archive_proof():
    removed, reference = retired()
    altered = replace(proof("remove"), archive_sha256="d" * 64)
    with pytest.raises(KnowledgeLifecycleError, match="latest"):
        step(removed, [LifecycleTransition("restore", reference, altered)], after=("base", "survivor"))
    with pytest.raises(KnowledgeLifecycleError, match="digest"):
        RetirementProof(uid("remove"), "archive", None)
    with pytest.raises(KnowledgeLifecycleError, match="archive identity"):
        RetirementProof(uid("remove"), None, "a" * 64)


def test_unknown_or_repeated_transition_holds():
    before = seed()
    reference = before.active_reference("base")
    with pytest.raises(KnowledgeLifecycleError, match="Unknown"):
        LifecycleTransition("guess", reference)
    with pytest.raises(KnowledgeLifecycleError, match="repeated"):
        step(before, [LifecycleTransition("preserve", reference), LifecycleTransition("preserve", reference)])
    with pytest.raises(KnowledgeLifecycleError, match="Retirement"):
        step(before, [LifecycleTransition("retire", reference, proof("wrong-operation"))], after=("survivor",))


def test_retained_count_limit_refuses_without_pruning(monkeypatch):
    removed, reference = retired()
    old_bytes = removed.to_bytes()
    monkeypatch.setattr(module, "MAX_INCARNATIONS", 2)
    with pytest.raises(KnowledgeLifecycleError, match="nothing was pruned"):
        step(removed, [LifecycleTransition("create", replace(reference, incarnation_id=uid("new")))],
             after=("base", "survivor"))
    assert removed.to_bytes() == old_bytes


def test_retirement_and_byte_bounds_hold_without_truncating(monkeypatch):
    removed, reference = retired()
    restored = step(removed, [LifecycleTransition("restore", reference, proof("remove"))], after=("base", "survivor"))
    original = restored.to_bytes()
    with monkeypatch.context() as patch:
        patch.setattr(module, "MAX_TRANSITIONS", 1)
        with pytest.raises(KnowledgeLifecycleError, match="oversized"):
            retired(restored, operation="again")
    with monkeypatch.context() as patch:
        patch.setattr(module, "MAX_ENVELOPE_BYTES", len(original) - 1)
        with pytest.raises(KnowledgeLifecycleError, match="bound"):
            restored.to_bytes()
        with pytest.raises(KnowledgeLifecycleError, match="bounded"):
            parse_envelope(original)
    assert restored.to_bytes() == original


def test_large_explicit_current_vocabulary_and_creation_batch():
    names = tuple(f"tag_{index}" for index in range(20_000))
    envelope = seed(names=names)
    assert len(envelope.entries) == 20_000
    additions = tuple(KnowledgeIdentityRef(envelope.namespace_id, "tag", f"new_{index}", uid(f"new/{index}"))
                      for index in range(1_000))
    result = step(envelope, [LifecycleTransition("create", reference) for reference in additions],
                  after=(*names, *(reference.record_id for reference in additions)))
    assert len(result.entries) == 21_000
    assert parse_envelope(result.to_bytes()) == result
