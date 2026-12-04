"""Synthetic qualification of a not-yet-integrated Knowledge admission seam."""
from __future__ import annotations

from dataclasses import FrozenInstanceError
import hashlib
import json
import multiprocessing
from pathlib import Path
import threading
from uuid import uuid4

import pytest

from core import knowledge_write_admission as module
from core.knowledge_write_admission import KnowledgeAdmissionError, KnowledgeWriteAdmission


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def authority(tmp_path):
    root = tmp_path / "synthetic-knowledge"
    root.mkdir()
    return KnowledgeWriteAdmission(root)


def receipt(admission, **changes):
    value = {
        "schema_version": 1, "kind": "knowledge-linked-write",
        "authority_key": admission.authority_key, "operation_id": str(uuid4()),
        "transaction_id": "tx_" + uuid4().hex, "admission_fingerprint": "a" * 64,
        "participants": ["tags", "relationships"],
        "before": {"tags": None, "relationships": digest(b"before")},
        "after": {"tags": digest(b"tags"), "relationships": digest(b"after")},
    }
    value.update(changes)
    return value


def publish(admission, value):
    admission.pending_root.mkdir(exist_ok=True)
    path = admission.pending_root / (value["operation_id"] + ".json")
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def _process_writer(root, started, entered, release):
    started.set()
    admission = KnowledgeWriteAdmission(root)
    with admission.admit(("tags",)):
        with admission.admit(("categories",)):
            entered.set()
            if release is not None and not release.wait(15):
                raise RuntimeError("synthetic process release timed out")


def test_actual_process_exclusion_reentrancy_and_release(tmp_path):
    admission = authority(tmp_path)
    context = multiprocessing.get_context("spawn")
    started_one, started_two, entered_one, entered_two, release = [context.Event() for _ in range(5)]
    one = context.Process(target=_process_writer, args=(str(admission.root), started_one, entered_one, release))
    two = context.Process(target=_process_writer, args=(str(admission.root), started_two, entered_two, None))
    try:
        one.start()
        assert entered_one.wait(15)
        two.start()
        assert started_two.wait(15)
        assert not entered_two.wait(0.3)
        release.set()
        one.join(20)
        two.join(20)
        assert one.exitcode == two.exitcode == 0
        assert entered_two.is_set()
    finally:
        release.set()
        for process in (one, two):
            if process.is_alive():
                process.terminate()
                process.join(5)


def test_thread_exclusion_and_exception_release(tmp_path):
    admission = authority(tmp_path)
    started, entered = threading.Event(), threading.Event()
    failures = []

    def worker():
        started.set()
        try:
            with KnowledgeWriteAdmission(admission.root).admit(("tags",)):
                entered.set()
        except BaseException as exc:
            failures.append(exc)

    worker_thread = threading.Thread(target=worker, daemon=True)
    with pytest.raises(RuntimeError, match="synthetic failure"):
        with admission.admit(("tags",)):
            with KnowledgeWriteAdmission(admission.root).admit(("relationships",)):
                worker_thread.start()
                assert started.wait(5)
                assert not entered.wait(0.2)
                raise RuntimeError("synthetic failure")
    worker_thread.join(5)
    assert not worker_thread.is_alive()
    assert entered.is_set() and not failures


def test_binding_is_read_free_absolute_fixed_and_does_not_create_root(tmp_path, monkeypatch):
    root = tmp_path / "missing"
    with monkeypatch.context() as patch:
        patch.setattr(Path, "lstat", lambda *_a, **_k: pytest.fail("constructor performed filesystem inspection"))
        admission = KnowledgeWriteAdmission(root)
    assert not root.exists()
    with pytest.raises(FrozenInstanceError):
        admission.root = tmp_path
    with pytest.raises(KnowledgeAdmissionError, match="unavailable"):
        with admission.admit(("tags",)):
            pytest.fail("missing root admitted")
    assert not root.exists()
    for invalid in ("relative", tmp_path / ".." / "elsewhere"):
        with pytest.raises(KnowledgeAdmissionError, match="absolute"):
            KnowledgeWriteAdmission(invalid)
    assert dict(admission.paths) == {
        "tags": root / "tags.json", "categories": root / "categories.json",
        "relationships": root / "relationships.json",
    }


def test_optional_exact_current_state_missing_and_empty_are_distinct(tmp_path):
    admission = authority(tmp_path)
    tags = admission.root / "tags.json"
    tags.write_bytes(b"")
    with admission.admit(("tags", "relationships"), expected_fingerprints={
        "tags": digest(b""), "relationships": None,
    }) as admitted:
        assert dict(admitted.paths)["tags"] == tags
        with pytest.raises(FrozenInstanceError):
            admitted.authority_key = "other"
    assert tags.read_bytes() == b""
    assert not admission.pending_root.exists()
    with pytest.raises(KnowledgeAdmissionError, match="changed since review"):
        with admission.admit(("tags",), expected_fingerprints={"tags": None}):
            pytest.fail("stale admission")
    tags.write_bytes(b"newer")
    with pytest.raises(KnowledgeAdmissionError, match="changed since review"):
        with admission.admit(("tags",), expected_fingerprints={"tags": digest(b"")}):
            pytest.fail("stale admission")
    assert tags.read_bytes() == b"newer"


@pytest.mark.parametrize("participants", [(), ("tags", "tags"), ("../tags",), ("settings",), "tags", (3,)])
def test_unrecognized_participant_never_admits(tmp_path, participants):
    admission = authority(tmp_path)
    with pytest.raises(KnowledgeAdmissionError):
        with admission.admit(participants):
            pytest.fail("invalid participant admitted")
    assert not admission.lock_path.exists()


@pytest.mark.parametrize("expected", [{}, {"tags": "bad"}, {"tags": True}, {"tags": None, "categories": None}, []])
def test_current_state_expectations_must_be_exact(tmp_path, expected):
    admission = authority(tmp_path)
    with pytest.raises(KnowledgeAdmissionError):
        with admission.admit(("tags",), expected_fingerprints=expected):
            pytest.fail("invalid state expectations admitted")


def test_linked_pending_is_inspectable_immutable_and_holds_all_writers(tmp_path):
    admission = authority(tmp_path)
    value = receipt(admission)
    path = publish(admission, value)
    raw = path.read_bytes()
    original = path.stat().st_mtime_ns
    retained, = admission.inspect_pending()
    assert retained.operation_id == value["operation_id"]
    assert retained.receipt_sha256 == digest(raw)
    assert dict(retained.before)["tags"] is None
    with pytest.raises(FrozenInstanceError):
        retained.operation_id = "different"
    with admission.locked():
        assert admission.inspect_pending() == (retained,)
    for participant in ("tags", "categories", "relationships"):
        with pytest.raises(KnowledgeAdmissionError, match="unresolved"):
            with admission.admit((participant,)):
                pytest.fail("pending work admitted")
    assert path.read_bytes() == raw and path.stat().st_mtime_ns == original
    assert all(not item.exists() for _, item in admission.paths)


@pytest.mark.parametrize("changes", [
    {"schema_version": 2}, {"schema_version": True}, {"kind": "other"},
    {"authority_key": "f" * 64}, {"operation_id": "../escape"},
    {"transaction_id": "../escape"}, {"admission_fingerprint": "invalid"},
    {"participants": ["tags", "tags"]}, {"participants": ["settings"]},
    {"participants": []}, {"participants": "tags"},
    {"before": {"tags": None}}, {"after": {"tags": None, "relationships": 5}},
    {"status": "complete"},
])
def test_foreign_unknown_or_invalid_receipts_hold(tmp_path, changes):
    admission = authority(tmp_path)
    value = receipt(admission, **changes)
    admission.pending_root.mkdir()
    filename = str(uuid4()) + ".json" if "operation_id" in changes else value["operation_id"] + ".json"
    path = admission.pending_root / filename
    path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(KnowledgeAdmissionError):
        admission.inspect_pending()
    with pytest.raises(KnowledgeAdmissionError):
        with admission.admit(("categories",)):
            pytest.fail("invalid receipt admitted")
    assert path.exists()


@pytest.mark.parametrize("raw", [b"{", b"[]", b'{"kind":"one","kind":"two"}', b'{"number":NaN}', b"\xff"])
def test_corrupt_ambiguous_json_holds(tmp_path, raw):
    admission = authority(tmp_path)
    admission.pending_root.mkdir()
    (admission.pending_root / (str(uuid4()) + ".json")).write_bytes(raw)
    with pytest.raises(KnowledgeAdmissionError):
        admission.inspect_pending()


@pytest.mark.parametrize("kind", ["file", "directory", "oversized", "wrong-name"])
def test_unrecognized_pending_entries_hold(tmp_path, kind):
    admission = authority(tmp_path)
    admission.pending_root.mkdir()
    path = admission.pending_root / "unknown"
    if kind == "directory":
        path.mkdir()
    elif kind == "oversized":
        path.with_suffix(".json").write_bytes(b" " * (module.MAX_RECEIPT_BYTES + 1))
    elif kind == "wrong-name":
        path.with_suffix(".json").write_text(json.dumps(receipt(admission)), encoding="utf-8")
    else:
        path.write_bytes(b"unknown")
    with pytest.raises(KnowledgeAdmissionError):
        with admission.admit(("tags",)):
            pytest.fail("unrecognized pending admitted")


def test_entry_count_and_duplicate_transaction_are_bounded(tmp_path, monkeypatch):
    admission = authority(tmp_path)
    first = receipt(admission)
    publish(admission, first)
    publish(admission, receipt(admission, transaction_id=first["transaction_id"]))
    with pytest.raises(KnowledgeAdmissionError, match="repeat a transaction"):
        admission.inspect_pending()
    monkeypatch.setattr(module, "MAX_PENDING_RECEIPTS", 1)
    with pytest.raises(KnowledgeAdmissionError, match="Too many"):
        admission.inspect_pending()


def test_changed_inventory_is_not_a_stable_recovery_observation(tmp_path, monkeypatch):
    admission = authority(tmp_path)
    publish(admission, receipt(admission))
    read = module._read

    def changing_read(path, limit):
        result = read(path, limit)
        publish(admission, receipt(admission))
        return result

    monkeypatch.setattr(module, "_read", changing_read)
    with pytest.raises(KnowledgeAdmissionError, match="changed during admission"):
        admission.inspect_pending()


def test_pending_appearing_during_current_state_read_holds(tmp_path, monkeypatch):
    admission = authority(tmp_path)
    path = admission.root / "tags.json"
    path.write_bytes(b"current")
    read = module._read

    def changing_read(candidate, limit):
        result = read(candidate, limit)
        if candidate == path:
            publish(admission, receipt(admission))
        return result

    monkeypatch.setattr(module, "_read", changing_read)
    with pytest.raises(KnowledgeAdmissionError, match="appeared during admission"):
        with admission.admit(("tags",), expected_fingerprints={"tags": digest(b"current")}):
            pytest.fail("new pending work admitted")
    assert path.read_bytes() == b"current"


@pytest.mark.parametrize("target", ["root", "lock", "pending", "receipt", "participant"])
def test_actual_redirected_paths_hold(tmp_path, target):
    admission = authority(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    other = outside / "opaque.json"
    other.write_bytes(b"outside must remain untouched")
    if target == "root":
        link = tmp_path / "redirected-root"
        destination, directory = admission.root, True
        admission = KnowledgeWriteAdmission(link)
    elif target == "pending":
        link, destination, directory = admission.pending_root, outside, True
    elif target == "receipt":
        admission.pending_root.mkdir()
        link, destination, directory = admission.pending_root / (str(uuid4()) + ".json"), other, False
    else:
        link = admission.lock_path if target == "lock" else admission.root / "tags.json"
        destination, directory = other, False
    try:
        link.symlink_to(destination, target_is_directory=directory)
    except OSError as exc:
        pytest.skip(f"OS cannot create synthetic symlink: {exc}")
    with pytest.raises(KnowledgeAdmissionError):
        with admission.admit(("tags",)):
            pytest.fail("redirected authority admitted")
    assert other.read_bytes() == b"outside must remain untouched"


def test_existing_legacy_backups_are_never_enumerated_or_executed(tmp_path):
    admission = authority(tmp_path)
    legacy = admission.root / "backups" / "relationship-allowed-dimensions" / "synthetic"
    legacy.mkdir(parents=True)
    receipt_path = legacy / "recovery.json"
    receipt_path.write_bytes(b"not even valid JSON")
    with admission.admit(("tags",)):
        pass
    assert receipt_path.read_bytes() == b"not even valid JSON"
    assert not admission.pending_root.exists()


def test_bounded_current_file_read_and_directory_participant_hold(tmp_path, monkeypatch):
    admission = authority(tmp_path)
    path = admission.root / "tags.json"
    path.write_bytes(b"four")
    monkeypatch.setattr(module, "MAX_PARTICIPANT_BYTES", 3)
    with pytest.raises(KnowledgeAdmissionError, match="oversized"):
        with admission.admit(("tags",), expected_fingerprints={"tags": digest(b"four")}):
            pytest.fail("oversized canonical evidence admitted")
    path.unlink()
    path.mkdir()
    with pytest.raises(KnowledgeAdmissionError, match="file type"):
        with admission.admit(("tags",)):
            pytest.fail("directory participant admitted")
