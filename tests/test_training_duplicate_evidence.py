from __future__ import annotations

import copy
import sqlite3
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, PngImagePlugin

import core.training_duplicate_evidence as evidence_module
from core.duplicate_finder import DuplicateDecisionStore, DuplicateIndex, duplicate_scope_item
from core.training_duplicate_evidence import (
    TrainingDuplicateEvidence,
    build_training_duplicate_evidence,
)


def _image(path: Path, *, size=(64, 48), metadata="") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", size, "black")
    for x in range(0, size[0], 8):
        for y in range(0, size[1], 8):
            if (x + y) % 16:
                image.putpixel((x, y), (255, 255, 255))
    info = PngImagePlugin.PngInfo()
    if metadata:
        info.add_text("note", metadata)
    image.save(path, pnginfo=info)
    return path


def _cache(tmp_path: Path, paths: tuple[Path, ...]):
    root = tmp_path / "library"
    index_path = tmp_path / "cache" / "duplicates.sqlite3"
    index = DuplicateIndex(index_path)
    items = tuple(
        duplicate_scope_item(path, source_id="library", source_root=root)
        for path in paths
    )
    records = {}
    for item in items:
        record = index.fingerprint(item, "scope")
        index.put(record)
        records[item.identity] = record
    candidates = tuple(
        SimpleNamespace(
            stable_id=f"candidate-{number}",
            evidence=SimpleNamespace(sha256=record.byte_sha256),
        )
        for number, record in enumerate(records.values(), 1)
    )
    identities = {
        candidate.stable_id: identity
        for candidate, identity in zip(candidates, records)
    }
    return index_path, index, records, candidates, identities


def _cache_state(index_path: Path):
    return (
        index_path.read_bytes(),
        tuple(sorted(path.name for path in index_path.parent.iterdir())),
    )


def _animated(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (16, 16), "black").save(
        path,
        save_all=True,
        append_images=[Image.new("RGB", (16, 16), "white")],
    )
    return path


def test_current_cache_yields_source_neutral_pixel_and_visual_observations(tmp_path):
    root = tmp_path / "library"
    first = _image(root / "first.png")
    pixel = _image(root / "pixel.png", metadata="same pixels")
    similar = _image(root / "similar.png")
    with Image.open(similar) as opened:
        changed = opened.copy()
    changed.putpixel((1, 1), (17, 31, 47))
    changed.save(similar)
    index_path, _index, _records, candidates, identities = _cache(
        tmp_path, (first, pixel, similar),
    )

    snapshot = build_training_duplicate_evidence(
        candidates, index_path=index_path, identity_by_stable_id=identities,
    )

    assert snapshot.eligible_count == snapshot.covered_count == 3
    assert snapshot.missing_count == 0
    assert any(item.kind == "pixel_exact" for item in snapshot.relations)
    assert any(item.kind == "similar" for item in snapshot.relations)
    payload = snapshot.to_dict()
    rendered = repr(payload)
    assert str(root) not in rendered
    assert "source_root" not in rendered and "path" not in rendered
    assert payload["similarity_range"] == {"lower": 88.0, "upper": 100.0}


def test_distinct_key_is_label_only_and_expires_when_digest_changes(tmp_path):
    root = tmp_path / "library"
    first = _image(root / "first.png")
    second = _image(root / "second.png")
    index_path, _index, records, candidates, identities = _cache(tmp_path, (first, second))
    first_record, second_record = records.values()
    key = DuplicateDecisionStore.pair_key(first_record, second_record)

    labelled = build_training_duplicate_evidence(
        candidates, index_path=index_path, identity_by_stable_id=identities,
        decision_keys=frozenset((key,)),
    )
    assert labelled.relations and all(item.reviewed_distinct for item in labelled.relations)
    assert any(item.kind == "byte_exact" for item in labelled.relations)

    changed = tuple(
        SimpleNamespace(
            stable_id=candidate.stable_id,
            evidence=SimpleNamespace(sha256=("0" * 64 if index == 1 else candidate.evidence.sha256)),
        )
        for index, candidate in enumerate(candidates)
    )
    expired = build_training_duplicate_evidence(
        changed, index_path=index_path, identity_by_stable_id=identities,
        decision_keys=frozenset((key,)),
    )
    assert expired.covered_count == 1
    assert expired.missing_reason_counts == (("cache_row_content_mismatch", 1),)
    assert not expired.relations


def test_missing_damaged_and_algorithm_mismatched_cache_are_honest_and_write_nothing(tmp_path):
    candidate = SimpleNamespace(
        stable_id="candidate-1", evidence=SimpleNamespace(sha256="a" * 64),
    )
    absent = tmp_path / "missing" / "duplicates.sqlite3"
    unavailable = build_training_duplicate_evidence(
        (candidate,), index_path=absent,
        identity_by_stable_id={"candidate-1": "library:image.png"},
    )
    assert not absent.exists()
    assert unavailable.missing_reason_counts == (("cache_unavailable", 1),)
    assert unavailable.diagnostics == (
        "Duplicate cache evidence is unavailable; no cache scan was started.",
    )

    root = tmp_path / "library"
    image = _image(root / "current.png")
    index_path, index, records, candidates, identities = _cache(tmp_path, (image,))
    record = next(iter(records.values()))
    index.put(replace(record, algorithm_version=1))
    before = _cache_state(index_path)
    mismatched = build_training_duplicate_evidence(
        candidates, index_path=index_path, identity_by_stable_id=identities,
    )
    assert _cache_state(index_path) == before
    assert mismatched.missing_reason_counts == (("cache_row_algorithm_mismatch", 1),)

    index_path.write_bytes(b"damaged")
    damaged = build_training_duplicate_evidence(
        candidates, index_path=index_path, identity_by_stable_id=identities,
    )
    assert damaged.missing_reason_counts == (("cache_unavailable", 1),)
    assert "damaged" not in " ".join(damaged.diagnostics).casefold()


def test_schema_mismatch_malformed_source_and_animated_cache_rows_stay_unavailable(tmp_path):
    root = tmp_path / "library"
    image = _image(root / "current.png")
    index_path, _index, _records, candidates, identities = _cache(tmp_path, (image,))
    with sqlite3.connect(index_path) as database:
        database.execute(
            "UPDATE metadata SET value='999' WHERE key='schema_version'"
        )
        database.commit()
    before = _cache_state(index_path)
    schema = build_training_duplicate_evidence(
        candidates, index_path=index_path, identity_by_stable_id=identities,
    )
    assert _cache_state(index_path) == before
    assert schema.missing_reason_counts == (("cache_unavailable", 1),)

    animated = _animated(root / "animated.png")
    index_path, _index, _records, candidates, identities = _cache(tmp_path, (animated,))
    unusable = build_training_duplicate_evidence(
        candidates, index_path=index_path, identity_by_stable_id=identities,
    )
    assert unusable.missing_reason_counts == (("cache_row_unusable", 1),)

    malformed = SimpleNamespace(
        stable_id=candidates[0].stable_id,
        evidence=SimpleNamespace(sha256="not-a-digest", frame_count=2),
    )
    source_invalid = build_training_duplicate_evidence(
        (malformed,), index_path=index_path, identity_by_stable_id=identities,
    )
    assert source_invalid.missing_reason_counts == (("source_evidence_unavailable", 1),)


def test_duplicate_scope_identity_mapping_is_held_without_querying_or_merging(tmp_path):
    root = tmp_path / "library"
    first = _image(root / "first.png")
    second = _image(root / "second.png")
    index_path, _index, _records, candidates, identities = _cache(tmp_path, (first, second))
    collision = {candidate.stable_id: "library:one.png" for candidate in candidates}
    before = _cache_state(index_path)

    snapshot = build_training_duplicate_evidence(
        candidates, index_path=index_path, identity_by_stable_id=collision,
    )

    assert _cache_state(index_path) == before
    assert snapshot.covered_count == 0 and not snapshot.relations
    assert snapshot.missing_reason_counts == (("scope_identity_collision", 2),)


def test_large_missing_candidate_intake_is_linear_and_needs_no_cache(tmp_path):
    candidates = tuple(
        SimpleNamespace(stable_id=f"candidate-{index:05d}", evidence=None)
        for index in range(20_000)
    )
    started = time.perf_counter()
    snapshot = build_training_duplicate_evidence(
        candidates, index_path=tmp_path / "absent.sqlite3", identity_by_stable_id={},
    )
    elapsed = time.perf_counter() - started

    assert elapsed < 2
    assert snapshot.eligible_count == snapshot.missing_count == 20_000
    assert snapshot.missing_reason_counts == (("source_evidence_unavailable", 20_000),)
    assert not (tmp_path / "absent.sqlite3").exists()


def test_cancellation_stops_large_candidate_intake_before_cache_access(tmp_path):
    candidates = tuple(
        SimpleNamespace(stable_id=f"candidate-{index:04d}", evidence=None)
        for index in range(300)
    )
    checks = iter((False, True))
    cache = tmp_path / "absent.sqlite3"

    with pytest.raises(InterruptedError, match="candidate intake"):
        build_training_duplicate_evidence(
            candidates, index_path=cache, identity_by_stable_id={},
            should_cancel=lambda: next(checks),
        )

    assert not cache.exists()


@pytest.mark.parametrize(
    ("column", "value"),
    (
        ("pixel_sha256", "not-a-digest"),
        ("perceptual_json", '["1", "2", "3", "4", "5"]'),
        ("perceptual_json", '["1"' + ("0" * 64) + ']'),
        ("feature_labels_json", '["unknown"]'),
    ),
)
def test_malformed_cache_row_is_held_while_other_current_rows_remain_usable(
    tmp_path, column, value,
):
    root = tmp_path / "library"
    first = _image(root / "first.png")
    second = _image(root / "second.png", metadata="different")
    index_path, _index, records, candidates, identities = _cache(tmp_path, (first, second))
    corrupted_identity = next(iter(records))
    with sqlite3.connect(index_path) as database:
        database.execute(
            f"UPDATE fingerprints SET {column}=? WHERE identity=?",
            (value, corrupted_identity),
        )
        database.commit()

    snapshot = build_training_duplicate_evidence(
        candidates, index_path=index_path, identity_by_stable_id=identities,
    )

    assert snapshot.covered_count == 1
    assert snapshot.missing_reason_counts == (("cache_row_unusable", 1),)
    assert snapshot.diagnostics == (
        "Duplicate cache evidence is partial; some selected images have no current cached fingerprint.",
    )


def test_internally_inconsistent_exact_cache_rows_are_held_without_blocking_plan(tmp_path):
    root = tmp_path / "library"
    first = _image(root / "first.png")
    second = _image(root / "second.png")
    retained = _image(root / "retained.png")
    with Image.open(retained) as opened:
        changed = opened.copy()
    changed.putpixel((2, 2), (42, 47, 53))
    changed.save(retained)
    index_path, index, records, candidates, identities = _cache(
        tmp_path, (first, second, retained),
    )
    matching = [record for record in records.values() if record.byte_sha256 == next(iter(records.values())).byte_sha256]
    assert len(matching) == 2
    index.put(replace(matching[1], pixel_sha256="f" * 64))

    snapshot = build_training_duplicate_evidence(
        candidates, index_path=index_path, identity_by_stable_id=identities,
    )

    assert snapshot.covered_count == 1
    assert snapshot.missing_reason_counts == (("cache_row_unusable", 2),)
    assert not snapshot.relations
    hashes = {item.stable_id: item.evidence.sha256 for item in candidates}
    assert TrainingDuplicateEvidence.from_dict(
        snapshot.to_dict(), source_hashes=hashes,
    ) == snapshot


@pytest.mark.parametrize(
    ("name", "mutate", "message"),
    (
        ("unknown field", lambda value: value.update({"absolute_path": "C:/private"}), "fields"),
        ("source hash", lambda value: value["covered_images"][0].update({"pixel_sha256": "not-a-digest"}), "current plan"),
        ("wrong kind", lambda value: value["relations"][0].update({"kind": "untrusted"}), "relation"),
        ("wrong exact kind", lambda value: value["relations"][0].update({"kind": "pixel_exact"}), "relation"),
        ("nonfinite score", lambda value: value["relations"][0].update({"similarity": float("nan")}), "relation"),
        ("unsafe evidence", lambda value: value["relations"][0].update({"evidence": "C:/private/source.png"}), "relation"),
        ("foreign member", lambda value: value["relations"][0].update({"first_stable_id": "foreign"}), "relation"),
        ("count contradiction", lambda value: value["coverage"].update({"missing_count": 1}), "coverage"),
        ("false distinct", lambda value: value["relations"][0].update({"reviewed_distinct": True}), "relation"),
        ("duplicate pair", lambda value: value["relations"].append(copy.deepcopy(value["relations"][0])), "repeats"),
        ("relation cap", lambda value: value.update({"relations": value["relations"] * 5_001}), "relations"),
    ),
)
def test_snapshot_parser_rejects_tampering_and_hash_mismatch(tmp_path, name, mutate, message):
    root = tmp_path / "library"
    first = _image(root / "first.png")
    second = _image(root / "second.png")
    index_path, _index, _records, candidates, identities = _cache(tmp_path, (first, second))
    snapshot = build_training_duplicate_evidence(
        candidates, index_path=index_path, identity_by_stable_id=identities,
    )
    hashes = {item.stable_id: item.evidence.sha256 for item in candidates}
    assert TrainingDuplicateEvidence.from_dict(snapshot.to_dict(), source_hashes=hashes) == snapshot

    changed_hashes = dict(hashes)
    changed_hashes[candidates[0].stable_id] = "0" * 64
    with pytest.raises(ValueError, match="current plan"):
        TrainingDuplicateEvidence.from_dict(snapshot.to_dict(), source_hashes=changed_hashes)
    tampered = copy.deepcopy(snapshot.to_dict())
    mutate(tampered)
    with pytest.raises(ValueError, match=message):
        TrainingDuplicateEvidence.from_dict(tampered, source_hashes=hashes)


def test_snapshot_parser_accepts_empty_current_hash_only_for_uncovered_candidate(tmp_path):
    candidate = SimpleNamespace(stable_id="missing", evidence=None)
    snapshot = build_training_duplicate_evidence(
        (candidate,), index_path=tmp_path / "absent.sqlite3",
        identity_by_stable_id={},
    )

    assert TrainingDuplicateEvidence.from_dict(
        snapshot.to_dict(), source_hashes={"missing": ""},
    ) == snapshot


def test_cancellation_and_relation_bound_propagate_without_cache_writes(tmp_path, monkeypatch):
    root = tmp_path / "library"
    single = _image(root / "single.png")
    index_path, _index, _records, candidates, identities = _cache(tmp_path, (single,))
    before = _cache_state(index_path)
    with pytest.raises(InterruptedError, match="cancelled"):
        build_training_duplicate_evidence(
            candidates, index_path=index_path, identity_by_stable_id=identities,
            should_cancel=lambda: True,
        )
    assert _cache_state(index_path) == before

    copies = tuple(_image(root / f"copy-{index}.png") for index in range(3))
    index_path, _index, _records, candidates, identities = _cache(tmp_path, copies)
    monkeypatch.setattr(evidence_module, "MAX_RELATIONS", 1)
    bounded = build_training_duplicate_evidence(
        candidates, index_path=index_path, identity_by_stable_id=identities,
    )
    assert bounded.truncated
    assert bounded.truncation_reason == "relation_bound"
    assert bounded.relations
