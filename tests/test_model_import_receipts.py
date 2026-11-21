"""Synthetic append-only coordination history; never follows owner locators."""
from pathlib import Path

import pytest

import core.model_import_receipts as module
from core.model_import_receipts import ImportReceiptStore
from core.model_resource_registry import ModelResourceError


@pytest.fixture
def store(tmp_path):
    return ImportReceiptStore(tmp_path / "private" / "imports")


def test_create_reopen_and_idempotent_plan_preserve_inert_paths(store, tmp_path, monkeypatch):
    payload = {"locator": str(tmp_path / "never-open" / "owner.json"), "choice": "reviewed"}
    identity = store.create(payload)
    before = (store.directory / identity / "plan.json").read_bytes()
    assert store.create(payload) == identity
    assert (store.directory / identity / "plan.json").read_bytes() == before
    read = module._bounded_read
    def only_receipt(path, *args):
        assert "never-open" not in str(path)
        return read(path, *args)
    monkeypatch.setattr(module, "_bounded_read", only_receipt)
    assert store.read(identity) == payload and not store.events(identity)


def test_recent_approvals_are_bounded_to_canonical_private_directories(store, monkeypatch):
    assert store.recent_approvals() == ()
    first = store.create({"approved": "first"})
    second = store.create({"approved": "second"})
    (store.directory / "unrelated.txt").write_text("inert", encoding="utf-8")
    listed = store.recent_approvals(limit=2)
    assert {identity for identity, _saved_ns in listed} == {first, second}
    with pytest.raises(ModelResourceError, match="bounded saved-import count"):
        store.recent_approvals(limit=0)
    monkeypatch.setattr(module, "MAX_APPROVAL_ENTRIES", 1)
    with pytest.raises(ModelResourceError, match="exceeds the bounded list"):
        store.recent_approvals()


def test_recent_approvals_reject_linked_plan_without_reading_it(store, tmp_path, monkeypatch):
    import os
    identity = store.create({"approved": True})
    plan = store.directory / identity / "plan.json"
    os.link(plan, tmp_path / "alias.json")
    monkeypatch.setattr(module, "_bounded_read", lambda *_a: pytest.fail("Linked plan must not be read"))
    with pytest.raises(ModelResourceError, match="independent regular file"):
        store.recent_approvals()


def test_events_form_exact_append_only_chain(store):
    identity = store.create({"approved": True})
    first = store.append(identity, "intent", "register", {"a": 1})
    second = store.append(identity, "started", "register", {"owner": "metadata"})
    third = store.append(identity, "outcome", "register", {"status": "uncertain"})
    fourth = store.append(identity, "reconciled", "register", {"status": "completed"})
    assert store.events(identity) == (first, second, third, fourth)
    assert first["previous"] == identity and second["previous"] == module.digest(first)
    assert [row["sequence"] for row in store.events(identity)] == [1, 2, 3, 4]


def test_revision_append_is_head_guarded_and_preserves_original_approval(store):
    identity = store.create({"approved": True})
    original = (store.directory / identity / "plan.json").read_bytes()
    first = store.append(identity, "revision", "revision", {"parent_head": identity}, expected_head=identity)
    assert first["previous"] == identity
    with pytest.raises(ModelResourceError, match="history changed"):
        store.append(identity, "revision", "revision", {}, expected_head=identity)
    second = store.append(identity, "revision", "revision", {"parent_head": module.digest(first)}, expected_head=module.digest(first))
    assert store.events(identity) == (first, second)
    assert (store.directory / identity / "plan.json").read_bytes() == original


def test_revision_append_failure_retains_exact_prior_head(store, monkeypatch):
    identity = store.create({"approved": True})
    first = store.append(identity, "intent", "one", {})
    def fail(*_a, **_k): raise OSError("synthetic publication failure")
    monkeypatch.setattr(store, "_publish", fail)
    with pytest.raises(OSError):
        store.append(identity, "revision", "revision", {}, expected_head=module.digest(first))
    assert store.events(identity) == (first,)


@pytest.mark.parametrize("change", ["gap", "tamper", "future", "extra", "duplicate_json"])
def test_damaged_history_is_held(store, change):
    identity = store.create({"approved": True})
    store.append(identity, "intent", "register", {})
    store.append(identity, "started", "register", {})
    directory = store.directory / identity
    if change == "gap": (directory / "000001.json").unlink()
    elif change == "tamper":
        raw = (directory / "000002.json").read_text(encoding="utf-8")
        (directory / "000002.json").write_text(raw.replace('"sequence":2', '"sequence":9'), encoding="utf-8")
    elif change == "future":
        raw = (directory / "000002.json").read_text(encoding="utf-8")
        (directory / "000002.json").write_text(raw.replace('"schema_version":1', '"schema_version":2'), encoding="utf-8")
    elif change == "extra": (directory / "unrecognized.json").write_text("{}", encoding="utf-8")
    else: (directory / "000002.json").write_text('{"schema_version":1,"schema_version":1}', encoding="utf-8")
    with pytest.raises(ModelResourceError): store.events(identity)


def test_missing_plan_or_changed_content_is_not_repaired_implicitly(store):
    identity = store.create({"approved": True})
    path = store.directory / identity / "plan.json"
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(ModelResourceError): store.read(identity)
    with pytest.raises(ModelResourceError): store.create({"approved": True})
    assert path.read_text(encoding="utf-8") == "{}"


def test_record_and_history_bounds_preserve_previous_records(store, monkeypatch):
    identity = store.create({"approved": True})
    store.append(identity, "intent", "one", {})
    monkeypatch.setattr(module, "MAX_EVENTS", 1)
    with pytest.raises(ModelResourceError, match="full"): store.append(identity, "started", "one", {})
    assert len(store.events(identity)) == 1
    monkeypatch.setattr(module, "MAX_RECORD_BYTES", 10)
    with pytest.raises(ModelResourceError, match="size"): store.create({"large": "x" * 100})


def test_lock_prevents_two_executors_and_releases_after_failure(store):
    identity = store.create({"approved": True})
    with store.execution_lock(identity):
        with pytest.raises(ModelResourceError, match="Another operation"):
            with store.execution_lock(identity): pytest.fail("Concurrent executor")
    with store.execution_lock(identity):
        assert store.read(identity) == {"approved": True}


def test_protected_output_is_rejected_before_creation(tmp_path):
    protected = tmp_path / "protected"
    store = ImportReceiptStore(protected / "imports", protected_roots=(protected,))
    with pytest.raises(ModelResourceError, match="separate"): store.create({"approved": True})
    assert not protected.exists()


def test_owner_locators_and_unpublished_temporary_records_are_not_opened(store):
    identity = store.create({"approved": True})
    temporary = store.directory / identity / (".000001.json." + "a" * 32 + ".tmp")
    temporary.write_bytes(b"incomplete private metadata")
    assert store.events(identity) == ()
    assert temporary.read_bytes() == b"incomplete private metadata"


def test_linked_receipt_is_rejected_before_read(store, tmp_path, monkeypatch):
    import os
    identity = store.create({"approved": True})
    path = store.directory / identity / "plan.json"
    os.link(path, tmp_path / "alias.json")
    monkeypatch.setattr(module, "_bounded_read", lambda *a: pytest.fail("Linked receipt bytes must not be read"))
    with pytest.raises(ModelResourceError, match="independent"): store.read(identity)


def test_failed_event_publication_leaves_prior_events_intact(store, monkeypatch):
    identity = store.create({"approved": True})
    first = store.append(identity, "intent", "one", {})
    def fail(*a, **k): raise OSError("synthetic disk full")
    monkeypatch.setattr(module, "_atomic_create_text", fail)
    with pytest.raises(OSError): store.append(identity, "started", "one", {})
    assert store.events(identity) == (first,)
