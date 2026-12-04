"""Synthetic lifecycle codec/preservation only, without writer enrollment."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import pytest

from core.category_registry import CategoryRecord, CategoryRegistry
from core.knowledge_lifecycle import (
    KnowledgeIdentityRef, KnowledgeLifecycleError, LifecycleTransition,
    RetirementProof, apply_transitions, enroll_current, parse_envelope,
)
from core.tag_database import TagDatabase, TagRecord


def uid(value):
    return str(uuid5(NAMESPACE_URL, "synthetic-storage/" + value))


def prepared(kind):
    names = ("base", "survivor", "retired") if kind == "tag" else ("default_only", "local", "retired")
    initial = enroll_current(namespace_id=uid("namespace"), enrollment_id=uid("enrollment"),
        entity_kind=kind, effective_ids=names, prepared_tokens={name: uid(kind + "/" + name) for name in names})
    proof = RetirementProof(uid("initial-removal"), "native-synthetic-archive", "a" * 64,
                            '{"unknown_proof":{"kept":[1,null]}}')
    envelope = apply_transitions(initial, (LifecycleTransition("retire", initial.active_reference("retired"), proof),),
        operation_id=uid("initial-removal"), expected_fingerprint=initial.fingerprint,
        effective_before=names, effective_after=names[:2])
    payload = json.loads(envelope.to_bytes())
    payload["unknown_lifecycle"] = {"future": ["kept", None, False]}
    next(iter(payload["incarnations"].values()))["unknown_identity"] = {"future": [1, 2]}
    return parse_envelope(json.dumps(payload).encode())


def fixture(tmp_path, kind, *, enrolled=True):
    root = tmp_path / "synthetic-user"
    root.mkdir(exist_ok=True)
    envelope = prepared(kind)
    if kind == "tag":
        path = root / "tags.json"
        payload = {
            "schema_version": 12 if enrolled else 11,
            "tags": [{"id": "base", "display": "base", "future": {"kept": [1]}},
                     {"id": "survivor", "display": "survivor"}],
            "removed_tag_ids": ["retired"], "future_root": {"kept": [None, "雪"]},
        }
    else:
        defaults = tmp_path / "synthetic-defaults.json"
        defaults.write_text(json.dumps({"schema_version": 6, "categories": [
            {"id": "default_only", "name": "Default only", "future_default": True},
        ]}), encoding="utf-8")
        path = root / "categories.json"
        payload = {"schema_version": 7 if enrolled else 6,
                   "categories": [{"id": "local", "name": "Local", "future": {"kept": [1]}}],
                   "disabled_default_ids": [], "future_root": {"kept": [None, "雪"]}}
    if enrolled:
        payload["knowledge_lifecycle"] = json.loads(envelope.to_bytes())
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    store = TagDatabase(path) if kind == "tag" else CategoryRegistry(defaults, path)
    return store, path, envelope


def save(store):
    if isinstance(store, TagDatabase):
        store.save_verified()
    else:
        store.save_user()


def reload_store(store, path):
    return TagDatabase(path) if isinstance(store, TagDatabase) else CategoryRegistry(store.default_path, path)


@pytest.mark.parametrize("kind", ["tag", "category"])
def test_legacy_stays_legacy_readable_and_never_generates_identity(tmp_path, kind):
    store, path, _ = fixture(tmp_path, kind, enrolled=False)
    assert store.lifecycle_envelope is None and not store.lifecycle_write_hold
    if kind == "tag":
        store.add_known_tag("new", category="uncategorized")
    else:
        store.categories["new"] = CategoryRecord("new", "New", source="user")
    save(store)
    payload = json.loads(path.read_bytes())
    assert payload["schema_version"] == (11 if kind == "tag" else 6)
    assert "knowledge_lifecycle" not in payload
    assert reload_store(store, path).lifecycle_envelope is None
    with pytest.raises(KnowledgeLifecycleError, match="not enrolled"):
        store.stage_lifecycle_transitions((), operation_id=uid("operation"), expected_fingerprint="0" * 64)


@pytest.mark.parametrize("kind", ["tag", "category"])
def test_enrolled_semantic_save_reopen_preserves_full_envelope_and_unknowns(tmp_path, kind):
    store, path, envelope = fixture(tmp_path, kind)
    assert store.lifecycle_envelope == envelope and not store.lifecycle_write_hold
    assert "knowledge_lifecycle" not in (store._payload_extras if kind == "tag" else store.user_extras)
    if kind == "tag":
        store.tags["base"].notes = "ordinary semantic edit"
    else:
        store.categories["local"].description = "ordinary semantic edit"
    save(store)
    payload = json.loads(path.read_bytes())
    assert payload["schema_version"] == (12 if kind == "tag" else 7)
    assert payload["knowledge_lifecycle"] == json.loads(envelope.to_bytes())
    assert payload["future_root"] == {"kept": [None, "雪"]}
    record = next(item for item in payload["tags" if kind == "tag" else "categories"]
                  if item["id"] == ("base" if kind == "tag" else "local"))
    assert record["future"] == {"kept": [1]}
    assert reload_store(store, path).lifecycle_envelope == envelope
    if kind == "category":
        assert [item["id"] for item in payload["categories"]] == ["local"]
        assert store.categories["default_only"].source == "default"
        assert store.lifecycle_envelope.active_reference("default_only").entity_kind == "category"


@pytest.mark.parametrize("kind", ["tag", "category"])
@pytest.mark.parametrize("problem", ["future-canonical", "future-envelope", "missing-envelope", "downgrade",
                                      "wrong-kind", "bad-namespace", "null-envelope", "duplicate-root",
                                      "duplicate-envelope-field", "duplicate-record", "duplicate-unknown"])
def test_held_authority_keeps_raw_evidence_and_never_writes_or_creates_recovery(tmp_path, kind, problem, monkeypatch):
    store, path, _ = fixture(tmp_path, kind)
    payload = json.loads(path.read_bytes())
    if problem == "future-canonical":
        payload["schema_version"] = 99
        payload.pop("knowledge_lifecycle")
    elif problem == "future-envelope":
        payload["knowledge_lifecycle"]["schema_version"] = 99
    elif problem == "missing-envelope":
        payload.pop("knowledge_lifecycle")
    elif problem == "downgrade":
        payload["schema_version"] = 11 if kind == "tag" else 6
    elif problem == "wrong-kind":
        payload["knowledge_lifecycle"]["entity_kind"] = "category" if kind == "tag" else "tag"
    elif problem == "bad-namespace":
        payload["knowledge_lifecycle"]["namespace_id"] = "reused display name"
    elif problem == "null-envelope":
        payload["knowledge_lifecycle"] = None
    elif problem == "duplicate-record":
        key = "tags" if kind == "tag" else "categories"
        payload[key].append(deepcopy(payload[key][0]))
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    if problem == "duplicate-root":
        text = text.replace('"knowledge_lifecycle":', '"knowledge_lifecycle":{"unknown":"earlier evidence"},"knowledge_lifecycle":', 1)
    elif problem == "duplicate-envelope-field":
        text = text.replace('"incarnations":{', '"incarnations":{},"incarnations":{', 1)
    elif problem == "duplicate-unknown":
        text = text.replace('"future":{"kept":[1]}', '"future":{"kept":[0],"kept":[1]}', 1)
    raw = text.encode("utf-8")
    path.write_bytes(raw)
    loaded = reload_store(store, path)
    assert loaded.lifecycle_write_hold
    assert loaded.tags if kind == "tag" else loaded.categories
    retained = loaded._loaded_bytes if kind == "tag" else loaded._loaded_user_bytes
    assert retained == raw
    before = sorted(str(item.relative_to(tmp_path)) for item in tmp_path.rglob("*"))
    with monkeypatch.context() as patch:
        patch.setattr(Path, "mkdir", lambda *_a, **_k: pytest.fail("held write attempted parent/backup creation"))
        with pytest.raises(KnowledgeLifecycleError):
            save(loaded)
        if kind == "tag":
            with pytest.raises(KnowledgeLifecycleError):
                loaded.save()
    assert path.read_bytes() == raw
    assert sorted(str(item.relative_to(tmp_path)) for item in tmp_path.rglob("*")) == before


@pytest.mark.parametrize("kind", ["tag", "category"])
@pytest.mark.parametrize("change", ["create", "remove"])
def test_untyped_identity_change_holds_before_publication(tmp_path, kind, change):
    store, path, envelope = fixture(tmp_path, kind)
    raw = path.read_bytes()
    if kind == "tag":
        if change == "create":
            store.tags["new"] = TagRecord("new", "New")
        else:
            store.tags.pop("base")
            store.removed_tag_ids.add("base")
    elif change == "create":
        store.categories["new"] = CategoryRecord("new", "New", source="user")
    else:
        store.categories.pop("local")
    with pytest.raises(KnowledgeLifecycleError, match="typed lifecycle"):
        save(store)
    assert path.read_bytes() == raw
    assert store.lifecycle_envelope == envelope
    assert not (path.parent / "backups").exists()


@pytest.mark.parametrize("kind", ["tag", "category"])
def test_explicit_staged_create_retire_restore_preserves_namespace_and_proofs(tmp_path, kind):
    store, path, original = fixture(tmp_path, kind)
    new = KnowledgeIdentityRef(original.namespace_id, kind, "new", uid(kind + "/new"))
    record = TagRecord("new", "New") if kind == "tag" else CategoryRecord("new", "New", source="user")
    records = store.tags if kind == "tag" else store.categories
    records["new"] = record
    store.stage_lifecycle_transitions((LifecycleTransition("create", new),), operation_id=uid("create"),
                                     expected_fingerprint=original.fingerprint)
    save(store)
    store = reload_store(store, path)
    assert store.lifecycle_envelope.active_reference("new") == new
    records = store.tags if kind == "tag" else store.categories
    restored_record = records.pop("new")
    if kind == "tag":
        store.removed_tag_ids.add("new")
    retirement = RetirementProof(uid("remove"), "exact-native-archive", "c" * 64)
    store.stage_lifecycle_transitions((LifecycleTransition("retire", new, retirement),), operation_id=uid("remove"),
                                     expected_fingerprint=store.lifecycle_envelope.fingerprint)
    save(store)
    store = reload_store(store, path)
    records = store.tags if kind == "tag" else store.categories
    records["new"] = restored_record
    if kind == "tag":
        store.removed_tag_ids.remove("new")
    store.stage_lifecycle_transitions((LifecycleTransition("restore", new, retirement),), operation_id=uid("restore"),
                                     expected_fingerprint=store.lifecycle_envelope.fingerprint)
    save(store)
    final = reload_store(store, path).lifecycle_envelope
    assert final.active_reference("new") == new
    assert final.namespace_id == original.namespace_id and final.enrollment_id == original.enrollment_id
    assert next(entry for entry in final.entries if entry.reference == new).retirements == (retirement,)
    assert all(any(retained.reference == entry.reference for retained in final.entries) for entry in original.entries)


@pytest.mark.parametrize("kind", ["tag", "category"])
def test_stale_foreign_and_injected_enrollment_never_stage(tmp_path, kind):
    store, path, envelope = fixture(tmp_path, kind)
    raw = path.read_bytes()
    existing = envelope.active_reference("base" if kind == "tag" else "local")
    with pytest.raises(KnowledgeLifecycleError, match="changed since review"):
        store.stage_lifecycle_transitions((), operation_id=uid("new-op"), expected_fingerprint="0" * 64)
    with pytest.raises(KnowledgeLifecycleError, match="foreign"):
        store.stage_lifecycle_transitions((LifecycleTransition("preserve", replace(existing, namespace_id=uid("foreign"))),),
                                         operation_id=uid("new-op"), expected_fingerprint=envelope.fingerprint)
    assert store.lifecycle_envelope == envelope and path.read_bytes() == raw
    extras = store._payload_extras if kind == "tag" else store.user_extras
    extras["knowledge_lifecycle"] = json.loads(envelope.to_bytes())
    with pytest.raises(KnowledgeLifecycleError, match="unknown fields"):
        save(store)
    assert path.read_bytes() == raw


def test_default_only_category_disagreement_holds_without_new_override(tmp_path):
    store, path, envelope = fixture(tmp_path, "category")
    default = json.loads(store.default_path.read_bytes())
    default["categories"].append({"id": "new_default", "name": "New default"})
    store.default_path.write_text(json.dumps(default), encoding="utf-8")
    current = reload_store(store, path)
    assert "new_default" in current.categories
    assert current.lifecycle_write_hold
    raw = path.read_bytes()
    with pytest.raises(KnowledgeLifecycleError, match="typed lifecycle"):
        current.save_user()
    assert path.read_bytes() == raw
    assert current.lifecycle_envelope == envelope


def test_tag_tombstone_and_redirect_contradictions_hold(tmp_path):
    store, path, _ = fixture(tmp_path, "tag")
    raw = path.read_bytes()
    store.removed_tag_ids.add("base")
    with pytest.raises(KnowledgeLifecycleError, match="tombstones"):
        store.save()
    store.removed_tag_ids.remove("base")
    store.removed_tag_ids.remove("retired")
    with pytest.raises(KnowledgeLifecycleError, match="missing its native tombstone"):
        store.save()
    assert path.read_bytes() == raw
