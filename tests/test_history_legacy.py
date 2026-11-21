from dataclasses import replace
import hashlib
import json

import pytest

from core.annotation import ImageAnnotation
from core.history_legacy import LegacyAdmissionRequest, LegacyHistoryAdmission
from core.history_versions import HistoryScope, HistoryStore
from core.image_knowledge_history import ImageKnowledgeHistory
from core.image_record import ImageRecord
from core.operation_journal import OperationJournal


def fixture(tmp_path, kind="unified_image_preparation", *, proof=True):
    root = tmp_path / "images"
    root.mkdir()
    image = root / "fixture.png"
    image.write_bytes(b"synthetic legacy source")
    store = HistoryStore(HistoryScope("test", "library", tmp_path, root, tmp_path / "history"))
    context = ImageKnowledgeHistory(store).context(image)
    rec = ImageRecord(image, history_context=context)
    rec.annotation.plain_language = ["current"]
    rec.save_sidecar(force=True)
    before = ImageAnnotation(image.name, plain_language=["old"]).to_dict()
    after = ImageAnnotation(image.name, plain_language=["legacy changed"]).to_dict()
    if kind == "tag_edit":
        before = {"tags": ["old"], "rejected": [], "confirmed_absent": [], "export_excluded": []}
        after = {"tags": ["new"], "rejected": [], "confirmed_absent": [], "export_excluded": []}
    elif kind == "image_identity_correction":
        before = {"annotation": before, "raw_text": json.dumps(before, indent=2) + "\n"}
        after = {"annotation": after, "raw_text": json.dumps(after, indent=2) + "\n"}
    legacy = OperationJournal(tmp_path / "legacy.jsonl")
    operation = legacy.begin(kind, reason="recorded synthetic reason")
    metadata = {"sidecar_existed": True}
    if proof:
        metadata["history_entity"] = {"scope_key": store.scope.key, "entity_id": context.entity.entity_id, "source_token": context.entity.source_token}
    legacy.append_change(operation, item=str(image), before=before, after=after, metadata=metadata)
    legacy.finish(operation, result={"error_count": 0, "cancelled": False} if kind == "unified_image_preparation" else {})
    request = LegacyAdmissionRequest(legacy.path, hashlib.sha256(legacy.path.read_bytes()).hexdigest(), operation, context.entity)
    return store, legacy, request, rec


@pytest.mark.parametrize("kind,provenance", [("unified_image_preparation", "imported-structured"), ("image_tag_batch", "imported-structured"), ("tag_edit", "imported-partial")])
def test_proven_formats_admit_truthful_coverage_without_changing_current(tmp_path, kind, provenance):
    store, legacy, request, rec = fixture(tmp_path, kind)
    current = rec.sidecar_path.read_bytes()
    head = store.current_head(request.entity)
    admission = LegacyHistoryAdmission(store)
    result = admission.admit(request)
    assert result.status == "admitted", result.reason
    assert result.provenance == provenance
    assert store.current_head(request.entity) == head
    assert rec.sidecar_path.read_bytes() == current
    before, after = store.version(request.entity, result.before_version), store.version(request.entity, result.after_version)
    assert after.parent_id == before.version_id
    assert after.provenance == provenance and after.source_timestamp and after.committed_at
    assert after.reason == "recorded synthetic reason"
    assert after.legacy_operation_id == request.operation_id
    if kind == "tag_edit":
        assert "record" not in ImageKnowledgeHistory.restore_capabilities(after)
        assert "descriptions" not in result.coverage
    else:
        assert "record" in ImageKnowledgeHistory.restore_capabilities(after)
    assert admission.admit(request) == result
    assert len(store.query(request.entity).versions) == 4


def test_path_only_legacy_refuses_before_any_snapshot_open(tmp_path, monkeypatch):
    store, legacy, request, _ = fixture(tmp_path, proof=False)
    monkeypatch.setattr(OperationJournal, "load_verified_snapshot", lambda *a, **k: pytest.fail("unproven legacy read payload"))
    result = LegacyHistoryAdmission(store).admit(request)
    assert result.status == "unavailable" and "identity is unproven" in result.reason


def test_changed_journal_and_cross_zone_requests_never_admit(tmp_path):
    store, legacy, request, _ = fixture(tmp_path)
    assert LegacyHistoryAdmission(store).admit(replace(request, journal_digest="0" * 64)).status == "unavailable"
    foreign = replace(request, journal=tmp_path.parent / "not-authorized.jsonl")
    assert "outside" in LegacyHistoryAdmission(store).admit(foreign).reason
    wrong_entity = replace(request.entity, scope_key="foreign")
    assert LegacyHistoryAdmission(store).admit(replace(request, entity=wrong_entity)).status == "unavailable"


def test_expired_corrupt_future_and_duplicate_legacy_evidence_are_unavailable(tmp_path):
    store, legacy, request, _ = fixture(tmp_path)
    events = [json.loads(line) for line in legacy.path.read_text().splitlines()]
    change = next(event for event in events if event["event"] == "change")
    blob = legacy.snapshot_root / (change["before"] + ".json")
    blob.write_bytes(b"{}\n")
    assert "integrity" in LegacyHistoryAdmission(store).admit(request).reason
    blob.unlink()
    assert LegacyHistoryAdmission(store).admit(request).status == "unavailable"
    events.append(events[0])
    legacy.path.write_text("\n".join(json.dumps(event) for event in events) + "\n")
    changed = replace(request, journal_digest=hashlib.sha256(legacy.path.read_bytes()).hexdigest())
    assert "duplicated" in LegacyHistoryAdmission(store).admit(changed).reason
    events[0]["schema_version"] = 999
    legacy.path.write_text("\n".join(json.dumps(event) for event in events) + "\n")
    changed = replace(request, journal_digest=hashlib.sha256(legacy.path.read_bytes()).hexdigest())
    assert "schema" in LegacyHistoryAdmission(store).admit(changed).reason


def test_specialized_recovery_kind_is_not_fabricated_into_ordinary_history(tmp_path):
    store, _, request, _ = fixture(tmp_path, "move")
    result = LegacyHistoryAdmission(store).admit(request)
    assert result.status == "unavailable" and "specialized recovery" in result.reason


def test_legacy_bound_fails_without_partial_import(tmp_path, monkeypatch):
    import core.history_legacy as module
    store, _, request, _ = fixture(tmp_path)
    before = store.query(request.entity).versions
    monkeypatch.setattr(module, "MAX_LEGACY_JOURNAL_BYTES", 10)
    result = LegacyHistoryAdmission(store).admit(request)
    assert result.status == "unavailable" and "bound" in result.reason
    assert store.query(request.entity).versions == before


def test_legacy_aggregate_and_cancellation_limits_do_not_publish_partial_selection(tmp_path, monkeypatch):
    import core.history_legacy as module
    store, _, request, _ = fixture(tmp_path)
    before = store.query(request.entity).versions
    assert LegacyHistoryAdmission(store).admit(request, cancelled=lambda: True).status == "cancelled"
    monkeypatch.setattr(module, "MAX_LEGACY_PAYLOAD_BYTES", 1)
    assert "aggregate" in LegacyHistoryAdmission(store).admit(request).reason
    assert store.query(request.entity).versions == before


@pytest.mark.parametrize("mutation", ["boolean-schema", "duplicate-event-key"])
def test_ambiguous_legacy_json_is_refused(tmp_path, mutation):
    store, legacy, request, _ = fixture(tmp_path)
    raw = legacy.path.read_text(encoding="utf-8")
    if mutation == "boolean-schema":
        raw = raw.replace('"schema_version":1', '"schema_version":true', 1)
    else:
        raw = raw.replace('"schema_version":1', '"schema_version":1,"schema_version":1', 1)
    legacy.path.write_text(raw, encoding="utf-8")
    request = replace(request, journal_digest=hashlib.sha256(legacy.path.read_bytes()).hexdigest())
    result = LegacyHistoryAdmission(store).admit(request)
    assert result.status == "unavailable"
    assert "schema" in result.reason or "Duplicate" in result.reason


def test_duplicate_raw_identity_wrapper_is_not_admitted():
    with pytest.raises(Exception, match="Duplicate"):
        LegacyHistoryAdmission._convert({"annotation": {"schema_version": 6}, "raw_text": '{"schema_version":6,"schema_version":6}'}, "image_identity_correction")


def test_import_guard_refuses_retired_configuration_before_history_lock(tmp_path, monkeypatch):
    from contextlib import contextmanager
    from core.history_versions import HistoryError
    store, _, request, _ = fixture(tmp_path)

    @contextmanager
    def retired():
        raise HistoryError("configuration retired")
        yield

    monkeypatch.setattr(store, "locked", lambda *a, **k: pytest.fail("history lock entered before configuration admission"))
    result = LegacyHistoryAdmission(store, authority_guard=retired).admit(request)
    assert result.status == "unavailable" and "retired" in result.reason


@pytest.mark.parametrize("mutation", ["after-terminal", "duplicate-terminal", "conflicting-terminal", "cancelled", "undone", "reverse-sequence", "reverse-time", "resume"])
def test_legacy_contradictory_or_uncommitted_chronology_is_unavailable(tmp_path, monkeypatch, mutation):
    store, legacy, request, _ = fixture(tmp_path)
    events = [json.loads(line) for line in legacy.path.read_text(encoding="utf-8").splitlines()]
    if mutation == "after-terminal":
        events.append(dict(events[1]))
    elif mutation == "duplicate-terminal":
        events.append(dict(events[-1]))
    elif mutation == "conflicting-terminal":
        events.append({**events[-1], "event": "failed"})
    elif mutation in {"cancelled", "undone"}:
        events[-1]["event"] = mutation
    elif mutation == "reverse-sequence":
        for event, sequence in zip(events, (1, 3, 2)):
            event["sequence"] = sequence
    elif mutation == "reverse-time":
        events[1]["at"] = "2000-01-01T00:00:00+00:00"
    else:
        events.insert(1, {**events[0], "event": "resume"})
    legacy.path.write_text("\n".join(json.dumps(event) for event in events) + "\n", encoding="utf-8")
    request = replace(request, journal_digest=hashlib.sha256(legacy.path.read_bytes()).hexdigest())
    monkeypatch.setattr(OperationJournal, "load_verified_snapshot", lambda *a, **k: pytest.fail("uncommitted evidence opened payload"))
    assert LegacyHistoryAdmission(store).admit(request).status == "unavailable"


def test_legacy_float_schema_is_not_an_integer_contract():
    annotation = ImageAnnotation("synthetic.png").to_dict()
    annotation["schema_version"] = float(annotation["schema_version"])
    with pytest.raises(Exception, match="schema"):
        LegacyHistoryAdmission._convert(annotation, "unified_image_preparation")


def test_imported_operation_selection_uses_exact_retained_branch(tmp_path):
    store, _, request, _ = fixture(tmp_path)
    result = LegacyHistoryAdmission(store).admit(request)
    after = store.version(request.entity, result.after_version)
    selection = ImageKnowledgeHistory(store).operation_selection(request.entity, after.operation_id)
    assert (selection.target_version, selection.base_version) == (result.before_version, result.after_version)


@pytest.mark.parametrize("kind", ["image_identity_correction", "unified_image_preparation"])
def test_legacy_complete_alone_does_not_prove_committed_items(tmp_path, monkeypatch, kind):
    store, legacy, request, _ = fixture(tmp_path, kind)
    events = [json.loads(line) for line in legacy.path.read_text(encoding="utf-8").splitlines()]
    events[-1]["result"] = {"error_count": 1, "cancelled": False}
    legacy.path.write_text("\n".join(json.dumps(event) for event in events) + "\n", encoding="utf-8")
    request = replace(request, journal_digest=hashlib.sha256(legacy.path.read_bytes()).hexdigest())
    monkeypatch.setattr(OperationJournal, "load_verified_snapshot", lambda *a, **k: pytest.fail("ambiguous commit opened payload"))
    result = LegacyHistoryAdmission(store).admit(request)
    assert result.status == "unavailable" and "receipt" in result.reason
