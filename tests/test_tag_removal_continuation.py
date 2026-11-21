"""Synthetic zone-owned preparation; no image/retirement execution is claimed."""
from dataclasses import replace
from copy import deepcopy
import json

import pytest

from core.history_configuration import HistoryConfigurationError, source_signature
from core.history_versions import HistoryError
from core.operation_journal import _canonical_bytes
from core.tag_removal_continuation import RemovalContinuationStore, RemovalShardReference
from test_history_workflow import capture_rig
from test_history_tag_removal import removal


def store(rig):
    anchor = rig.images[0]
    descriptor = rig.configuration.resolve(path=anchor)
    return RemovalContinuationStore(rig.configuration, descriptor, anchor)


def receipt_path(rig, reference):
    return rig.history / "tag-removal-operations" / reference.parent_id / "intent.json"


def test_prepared_private_scope_partitions_1001_exact_members_without_image_writes(capture_rig):
    rig = capture_rig; service = store(rig)
    images = [rig.images[0], *(rig.images[0].parent / f"member-{index}.png" for index in range(1000))]
    before = {image: image.read_bytes() for image in rig.images}
    reference = service.prepare(images, ["synthetic_tag"], "a" * 64)
    payload = store(rig).load(reference)
    children = payload["intent"]["children"]
    assert [len(child["locators"]) for child in children] == [1000, 1]
    assert len({child["operation_id"] for child in children}) == 2
    assert payload["status"] == "prepared"
    assert {image: image.read_bytes() for image in before} == before
    assert not (rig.history / "versions.jsonl").exists()
    raw = receipt_path(rig, reference).read_text(encoding="utf-8")
    assert str(rig.images[0].parent) not in raw
    assert not (rig.settings_path.parent / "tag-removal-operations").exists()


@pytest.mark.parametrize("change", ["duplicate", "foreign", "targets", "expectation", "limit"])
def test_invalid_preparation_refuses_before_receipt_publication(capture_rig, monkeypatch, change):
    rig = capture_rig; service = store(rig)
    images, targets, expectation = list(rig.images), ["synthetic_tag"], "a" * 64
    if change == "duplicate": images.append(images[0])
    elif change == "foreign": images.append(rig.settings_path.parent / "foreign.png")
    elif change == "targets": targets *= 2
    elif change == "expectation": expectation = "not-pinned"
    else: monkeypatch.setattr("core.tag_removal_continuation.MAX_SHARD_IMAGES", 2)
    with pytest.raises(HistoryError): service.prepare(images, targets, expectation)
    assert not (rig.history / "tag-removal-operations").exists()


def test_existing_operation_is_never_overwritten(capture_rig):
    rig = capture_rig; service = store(rig)
    reference = service.prepare(rig.images, ["synthetic_tag"], "a" * 64)
    path = receipt_path(rig, reference); original = path.read_bytes()
    with pytest.raises(HistoryError, match="already exists"):
        service.prepare(rig.images, ["synthetic_tag"], "a" * 64, parent_id=reference.parent_id)
    assert path.read_bytes() == original


@pytest.mark.parametrize("damage", ["future", "complete", "duplicate_fields", "digest", "child"])
def test_unavailable_or_changed_preparation_is_held_byte_exact(capture_rig, damage):
    rig = capture_rig; service = store(rig)
    reference = service.prepare(rig.images, ["synthetic_tag"], "a" * 64)
    path = receipt_path(rig, reference); payload = json.loads(path.read_bytes())
    if damage == "future": payload["schema_version"] = 2
    elif damage == "complete": payload["status"] = "complete"
    elif damage == "digest": payload["intent"]["retirement_expectation"] = "b" * 64
    elif damage == "child":
        payload["intent"]["children"][0]["locators"].append(payload["intent"]["children"][0]["locators"][0])
        # Even a newly presented, self-consistent pin cannot bless bad shape.
        import hashlib
        digest = hashlib.sha256(_canonical_bytes(payload["intent"])).hexdigest()
        payload["intent_sha256"] = digest; reference = replace(reference, intent_sha256=digest)
    raw = _canonical_bytes(payload)
    if damage == "duplicate_fields": raw = raw[:-1] + b',"schema_version":1}'
    path.write_bytes(raw)
    with pytest.raises(HistoryError): service.load(reference)
    assert path.read_bytes() == raw


def test_changed_history_binding_refuses_without_modifying_saved_plan(capture_rig):
    rig = capture_rig; service = store(rig)
    reference = service.prepare(rig.images, ["synthetic_tag"], "a" * 64)
    path = receipt_path(rig, reference); original = path.read_bytes()
    expected = deepcopy(rig.settings.history_storage)
    disabled = deepcopy(expected)
    for value in disabled["bindings"].values(): value["enabled"] = False
    rig.settings.update_history_storage(disabled, expected=expected,
        expected_sources=source_signature(rig.settings), path=rig.settings_path)
    with pytest.raises(HistoryConfigurationError): service.load(reference)
    assert path.read_bytes() == original


@pytest.mark.parametrize("targets,peers", [
    ([{}], ()), (["\ud800"], ()), (["synthetic_tag"], ([{}],)),
])
def test_malformed_identities_are_held_before_publication(capture_rig, targets, peers):
    rig = capture_rig
    with pytest.raises(HistoryError):
        store(rig).prepare(rig.images, targets, "a" * 64, peer_scope_keys=peers)
    assert not (rig.history / "tag-removal-operations").exists()


def test_disk_only_binding_change_is_held(capture_rig):
    rig = capture_rig; service = store(rig)
    reference = service.prepare(rig.images, ["synthetic_tag"], "a" * 64)
    path = receipt_path(rig, reference); original = path.read_bytes()
    payload = json.loads(rig.settings_path.read_bytes())
    for value in payload["history_storage"]["bindings"].values(): value["enabled"] = False
    rig.settings_path.write_bytes(_canonical_bytes(payload))
    with pytest.raises(HistoryConfigurationError): service.load(reference)
    assert path.read_bytes() == original


@pytest.mark.parametrize("damage", ["missing", "truncated", "oversized", "wrong_scope"])
def test_unavailable_receipt_never_reports_completion(capture_rig, monkeypatch, damage):
    rig = capture_rig; service = store(rig)
    reference = service.prepare(rig.images, ["synthetic_tag"], "a" * 64)
    path = receipt_path(rig, reference)
    if damage == "missing": path.unlink()
    elif damage == "truncated": path.write_bytes(b'{"schema_version":1')
    elif damage == "oversized": monkeypatch.setattr("core.tag_removal_continuation.MAX_RECEIPT_BYTES", 16)
    else: reference = replace(reference, scope_key="b" * 64)
    original = path.read_bytes() if path.exists() else None
    with pytest.raises(HistoryError): service.load(reference)
    assert (path.read_bytes() if path.exists() else None) == original


def test_failed_staging_readback_never_publishes_plan(capture_rig, monkeypatch):
    rig = capture_rig; service = store(rig)
    def corrupt(path, _text): path.write_bytes(b"damaged staging")
    monkeypatch.setattr("core.tag_removal_continuation._atomic_write_text", corrupt)
    with pytest.raises(HistoryError, match="staging failed"):
        service.prepare(rig.images, ["synthetic_tag"], "a" * 64)
    assert not list((rig.history / "tag-removal-operations").glob("*/intent.json"))


def test_noncooperating_competitor_is_not_replaced(capture_rig, monkeypatch):
    import core.tag_removal_continuation as module
    rig = capture_rig; service = store(rig)
    original = module._atomic_write_text; competing = []
    def compete(path, text):
        original(path, text)
        target = path.parent / "intent.json"
        target.write_bytes(b"competing intent"); competing.append(target)
    monkeypatch.setattr(module, "_atomic_write_text", compete)
    with pytest.raises(FileExistsError): service.prepare(rig.images, ["synthetic_tag"], "a" * 64)
    assert competing[0].read_bytes() == b"competing intent"


@pytest.fixture
def outcome_rig(removal):
    from core.history_workflow import HistoryCaptureOperation
    t = removal; service = store(t.rig)
    reference = service.prepare(t.rig.images, [t.target.id], "a" * 64)
    child = service.load(reference)["intent"]["children"][0]
    t.operation = HistoryCaptureOperation(t.rig.configuration, t.rig.images,
        operation_kind="image_tag_removal", operation_id=child["operation_id"])
    return t, service, reference, child


def perform(t, **kwargs):
    return t.service.apply(t.service.preview(t.rig.images, [t.target.id]), history_operation=t.operation, **kwargs)


def outcome_path(rig, reference):
    return receipt_path(rig, reference.shard).parent / "children" / reference.child_operation_id / "outcomes" / f"{reference.attempt_id}.json"


def test_native_outcome_reopens_in_owning_zone_without_image_or_global_writes(outcome_rig):
    t, service, reference, child = outcome_rig
    result = perform(t)
    before = {image: image.with_suffix(".tags.json").read_bytes() for image in t.rig.images}
    saved = service.record_child_outcome(reference, child["operation_id"], result)
    payload = store(t.rig).load_child_outcome(saved)
    assert [item["status"] for item in payload["items"]] == ["changed"] * 3
    assert payload["items"][0]["evidence"]["committed_version_id"] == result.items[0].version_id
    assert {image: image.with_suffix(".tags.json").read_bytes() for image in before} == before
    assert t.target.id in t.knowledge.tags
    assert str(t.rig.images[0].parent) not in outcome_path(t.rig, saved).read_text(encoding="utf-8")
    assert "status" not in payload  # Observation is not overall completion.


def test_partial_cancelled_outcome_retains_all_members_without_success_claim(outcome_rig):
    t, service, reference, child = outcome_rig
    cancelled = [False]
    result = perform(t, should_cancel=lambda: cancelled[0], progress=lambda *a: cancelled.__setitem__(0, True))
    saved = service.record_child_outcome(reference, child["operation_id"], result)
    payload = store(t.rig).load_child_outcome(saved)
    assert payload["cancelled"]
    assert [item["status"] for item in payload["items"]] == ["changed", "not_processed", "not_processed"]
    assert payload["items"][0]["evidence"] and payload["items"][1]["evidence"] is None


@pytest.mark.parametrize("damage", ["scope", "missing", "duplicate", "child", "no_evidence", "noop_version", "foreign_entity"])
def test_invalid_native_outcomes_are_held_before_publication(outcome_rig, damage):
    t, service, reference, child = outcome_rig
    result = perform(t)
    if damage == "scope": result.items[0] = replace(result.items[0], image=t.rig.settings_path.parent / "outside.png")
    elif damage == "missing": result.items.pop()
    elif damage == "duplicate": result.items[1] = result.items[0]
    elif damage == "child": result.history_operation_id = "b" * 32
    elif damage == "no_evidence": result.items[0] = replace(result.items[0], evidence=None, version_id="")
    elif damage == "noop_version": result.items[0] = replace(result.items[0], status="already_absent")
    else:
        proof = result.items[0].evidence
        proof = replace(proof, entity=replace(proof.entity, scope_key="b" * 64))
        result.items[0] = replace(result.items[0], evidence=proof)
    with pytest.raises(HistoryError): service.record_child_outcome(reference, child["operation_id"], result)
    assert not (receipt_path(t.rig, reference).parent / "children").exists()


def test_selected_outcome_attempt_is_immutable_and_new_attempt_has_distinct_identity(outcome_rig):
    t, service, reference, child = outcome_rig
    result = perform(t)
    saved = service.record_child_outcome(reference, child["operation_id"], result)
    before = outcome_path(t.rig, saved).read_bytes()
    with pytest.raises(HistoryError, match="already exists"):
        service.record_child_outcome(reference, child["operation_id"], result, attempt_id=saved.attempt_id)
    assert outcome_path(t.rig, saved).read_bytes() == before
    newer = service.record_child_outcome(reference, child["operation_id"], result)
    assert newer.attempt_id != saved.attempt_id
    assert store(t.rig).load_child_outcome(saved)["attempt_id"] == saved.attempt_id


@pytest.mark.parametrize("damage", ["future", "digest", "membership", "unknown", "missing", "duplicate_fields"])
def test_changed_outcome_is_held_and_preserved_byte_exact(outcome_rig, damage):
    t, service, reference, child = outcome_rig
    saved = service.record_child_outcome(reference, child["operation_id"], perform(t))
    path = outcome_path(t.rig, saved); payload = json.loads(path.read_bytes())
    if damage == "future": payload["schema_version"] = 2
    elif damage == "digest": payload["items"][0]["evidence"]["record_token"] = "b" * 64
    elif damage == "membership": payload["items"][0]["locator"] = "foreign.png"
    elif damage == "unknown": payload["status"] = "complete"
    raw = _canonical_bytes(payload)
    if damage == "duplicate_fields": raw = raw[:-1] + b',"schema_version":1}'
    if damage == "missing": path.unlink()
    else: path.write_bytes(raw)
    with pytest.raises(HistoryError): store(t.rig).load_child_outcome(saved)
    assert (path.read_bytes() if path.exists() else None) == (None if damage == "missing" else raw)


def test_saved_child_verification_reopens_without_rebinding_and_holds_later_edits(outcome_rig, monkeypatch):
    from core import ImageRecord
    from core.history_versions import HistoryStore
    t, service, reference, child = outcome_rig
    saved = service.record_child_outcome(reference, child["operation_id"], perform(t))
    monkeypatch.setattr(HistoryStore, "bind", lambda *a: pytest.fail("Saved outcome silently rebound an image"))
    assert store(t.rig).verify_child_outcome(saved, t.service) == tuple(t.rig.images)
    image = t.rig.images[1]
    record = ImageRecord(image)
    record.annotation.plain_language = ["Later reviewed Description"]
    record.save_sidecar(force=True, knowledge=t.knowledge)
    before = image.with_suffix(".tags.json").read_bytes()
    with pytest.raises(HistoryError, match="changed after removal"):
        store(t.rig).verify_child_outcome(saved, t.service)
    assert image.with_suffix(".tags.json").read_bytes() == before


def test_saved_partial_outcome_never_verifies_as_complete(outcome_rig):
    t, service, reference, child = outcome_rig
    cancelled = [False]
    result = perform(t, should_cancel=lambda: cancelled[0], progress=lambda *a: cancelled.__setitem__(0, True))
    saved = service.record_child_outcome(reference, child["operation_id"], result)
    with pytest.raises(HistoryError, match="did not complete every image"):
        store(t.rig).verify_child_outcome(saved, t.service)


def test_already_absent_saved_outcome_retains_observation_without_committed_version(outcome_rig):
    t, service, reference, child = outcome_rig
    perform(t)
    result = perform(t)
    saved = service.record_child_outcome(reference, child["operation_id"], result)
    payload = store(t.rig).load_child_outcome(saved)
    assert all(item["status"] == "already_absent" for item in payload["items"])
    assert all(not item["evidence"]["committed_version_id"] for item in payload["items"])
    assert store(t.rig).verify_child_outcome(saved, t.service) == tuple(t.rig.images)


@pytest.mark.parametrize("phase", ["staging", "publication"])
def test_outcome_publication_failure_preserves_completed_image_decisions(outcome_rig, monkeypatch, phase):
    import core.tag_removal_continuation as module
    t, service, reference, child = outcome_rig
    result = perform(t)
    before = {image: image.with_suffix(".tags.json").read_bytes() for image in t.rig.images}
    intent_bytes = receipt_path(t.rig, reference).read_bytes()
    attempt_id = "c" * 32
    path = receipt_path(t.rig, reference).parent / "children" / child["operation_id"] / "outcomes" / f"{attempt_id}.json"
    if phase == "staging":
        monkeypatch.setattr(module, "_atomic_write_text", lambda path, text: path.write_bytes(b"damaged staging"))
    else:
        publisher = "rename" if module.os.name == "nt" else "link"
        original = getattr(module.os, publisher)
        def damaged_publish(source, destination):
            original(source, destination)
            destination.write_bytes(b"damaged publication")
        monkeypatch.setattr(module.os, publisher, damaged_publish)
    with pytest.raises(HistoryError, match="failed read-back"):
        service.record_child_outcome(reference, child["operation_id"], result, attempt_id=attempt_id)
    assert (path.read_bytes() if path.exists() else None) == (None if phase == "staging" else b"damaged publication")
    assert receipt_path(t.rig, reference).read_bytes() == intent_bytes
    assert {image: image.with_suffix(".tags.json").read_bytes() for image in before} == before


def test_changed_configuration_holds_saved_outcome_without_modifying_it(outcome_rig):
    t, service, reference, child = outcome_rig
    saved = service.record_child_outcome(reference, child["operation_id"], perform(t))
    path = outcome_path(t.rig, saved); before = path.read_bytes()
    payload = json.loads(t.rig.settings_path.read_bytes())
    for value in payload["history_storage"]["bindings"].values(): value["enabled"] = False
    t.rig.settings_path.write_bytes(_canonical_bytes(payload))
    with pytest.raises(HistoryConfigurationError): service.load_child_outcome(saved)
    assert path.read_bytes() == before
