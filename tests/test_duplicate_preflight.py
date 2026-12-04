from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageDraw, PngImagePlugin
import pytest

from core import (
    DuplicateDecisionStore, DuplicateFinderService, DuplicateFingerprint,
    DuplicateIndex, DuplicateScope, duplicate_scope_item, find_duplicate_groups,
)
from core.duplicate_preflight import (
    DuplicatePreflightScopePlan, build_duplicate_preflight_scope,
    warm_duplicate_fingerprints,
)


def _fingerprint(identity: str, value: int, *, byte="", pixel="") -> DuplicateFingerprint:
    return DuplicateFingerprint(
        identity, "preflight", Path(f"{identity}.png"), "synthetic",
        f"{identity}.png", "Synthetic", str(Path.cwd()), "synthetic", 10, 1, 1,
        "sample", byte or f"byte-{identity}", pixel or f"pixel-{identity}",
        (value,), ("full frame",), 64, 64, "PNG", "RGB",
        "2026-09-11T00:00:00+00:00",
    )


def _pattern(path: Path, *, metadata: str="") -> Path:
    image = Image.new("RGB", (96, 80), (25, 80, 145))
    draw = ImageDraw.Draw(image)
    draw.rectangle((8, 10, 84, 66), outline=(245, 220, 30), width=5)
    draw.ellipse((20, 18, 55, 54), fill=(210, 35, 90))
    info = PngImagePlugin.PngInfo()
    if metadata:
        info.add_text("Comment", metadata)
    image.save(path, pnginfo=info)
    return path


def _scope(root: Path, paths: tuple[Path, ...]) -> DuplicateScope:
    return DuplicateScope(
        "preflight", "Synthetic preflight",
        tuple(
            duplicate_scope_item(
                path, source_id="synthetic", source_root=root,
                source_label="Synthetic", source_profile_id="synthetic",
            )
            for path in paths
        ),
    )


def test_exact_only_cross_scope_keeps_every_spanning_relation_cross_side():
    records = {
        identity: replace(
            _fingerprint(identity, index),
            byte_sha256="same-bytes", pixel_sha256="same-pixels",
        )
        for index, identity in enumerate(
            ("dataset-a", "dataset-b", "incoming-a", "incoming-b")
        )
    }
    incoming = frozenset(("incoming-a", "incoming-b"))

    groups, truncated = find_duplicate_groups(
        records, include_similar=False, incoming_identities=incoming,
    )

    assert not truncated and len(groups) == 1
    assert set(groups[0].member_identities) == set(records)
    assert len(groups[0].relations) == 3
    assert all(
        (relation.first_identity in incoming) != (relation.second_identity in incoming)
        for relation in groups[0].relations
    )


def test_cross_scope_exact_group_uses_alternate_edges_for_reviewed_distinct_pair(tmp_path):
    records = {
        identity: replace(
            _fingerprint(identity, index),
            byte_sha256="same-bytes", pixel_sha256="same-pixels",
        )
        for index, identity in enumerate(
            ("dataset-a", "dataset-b", "incoming-a", "incoming-b")
        )
    }
    incoming = frozenset(("incoming-a", "incoming-b"))
    decisions = DuplicateDecisionStore(tmp_path / "decisions.json")
    decisions.mark_distinct(records["incoming-a"], records["dataset-a"])

    groups, truncated = find_duplicate_groups(
        records, include_similar=False, incoming_identities=incoming,
        decisions=decisions,
    )

    assert not truncated and len(groups) == 1
    assert set(groups[0].member_identities) == set(records)
    assert not any(
        {relation.first_identity, relation.second_identity} ==
        {"incoming-a", "dataset-a"}
        for relation in groups[0].relations
    )


def test_exact_only_comparison_honors_cancellation_before_grouping():
    records = {
        item.identity: item
        for item in (_fingerprint("incoming", 0), _fingerprint("dataset", 0))
    }

    with pytest.raises(InterruptedError, match="cancelled safely"):
        find_duplicate_groups(
            records, include_similar=False,
            incoming_identities=frozenset(("incoming",)),
            should_cancel=lambda: True,
        )


def test_reviewed_distinct_isolated_member_stays_bounded_and_cancellable():
    records = {}
    for index in range(300):
        identity = f"dataset-{index:03d}"
        records[identity] = replace(
            _fingerprint(identity, index),
            byte_sha256="connected-byte", pixel_sha256="shared-pixel",
        )
    anchor = replace(
        _fingerprint("incoming-anchor", 0),
        byte_sha256="connected-byte", pixel_sha256="shared-pixel",
    )
    isolated = replace(
        _fingerprint("incoming-isolated", 1),
        byte_sha256="isolated-byte", pixel_sha256="shared-pixel",
    )
    records[anchor.identity] = anchor
    records[isolated.identity] = isolated
    incoming = frozenset((anchor.identity, isolated.identity))
    decisions = SimpleNamespace(
        is_distinct=lambda first, second: isolated.identity in {
            first.identity, second.identity,
        }
    )

    metrics = {}
    _groups, truncated = find_duplicate_groups(
        records, include_similar=False, incoming_identities=incoming,
        decisions=decisions, max_candidate_evaluations=400, metrics=metrics,
    )
    assert truncated
    assert metrics["candidate_evaluations"] == 400
    assert metrics["truncation_reason"] == "candidate_evaluation_bound"

    cancellation_checks = 0

    def cancel_after_first_checkpoint():
        nonlocal cancellation_checks
        cancellation_checks += 1
        return cancellation_checks >= 5

    with pytest.raises(InterruptedError, match="cancelled safely"):
        find_duplicate_groups(
            records, include_similar=False, incoming_identities=incoming,
            decisions=decisions, max_candidate_evaluations=1_000,
            should_cancel=cancel_after_first_checkpoint,
        )


def test_preflight_exact_pixel_and_visual_modes_are_separate_and_inclusive():
    incoming = _fingerprint("incoming", 0, byte="incoming-bytes", pixel="same-pixels")
    pixel_match = _fingerprint("pixel-match", 255, byte="dataset-bytes", pixel="same-pixels")
    visual_match = _fingerprint("visual-match", (1 << 32) - 1)
    same_side = replace(
        visual_match, identity="incoming-same-side", path=Path("same.png"),
        byte_sha256="incoming-side-bytes", pixel_sha256="incoming-side-pixels",
    )
    records = {item.identity: item for item in (incoming, pixel_match, visual_match, same_side)}
    incoming_ids = frozenset((incoming.identity, same_side.identity))

    exact_groups, _ = find_duplicate_groups(
        records, lower_similarity=87.5, upper_similarity=87.5,
        include_similar=False, incoming_identities=incoming_ids,
    )
    assert len(exact_groups) == 1
    assert {relation.kind for relation in exact_groups[0].relations} == {"pixel_exact"}

    visual_groups, _ = find_duplicate_groups(
        records, lower_similarity=87.5, upper_similarity=87.5,
        include_similar=True, incoming_identities=incoming_ids,
    )
    relations = [relation for group in visual_groups for relation in group.relations]
    assert any(
        relation.kind == "similar" and relation.similarity == 87.5
        for relation in relations
    )
    assert all(
        (relation.first_identity in incoming_ids) !=
        (relation.second_identity in incoming_ids)
        for relation in relations
    )

    no_match, _ = find_duplicate_groups(
        records, lower_similarity=87.6, upper_similarity=99,
        include_similar=True, incoming_identities=frozenset((incoming.identity,)),
    )
    assert all(
        relation.kind != "similar"
        for group in no_match for relation in group.relations
    )


def test_service_preserves_preflight_mode_through_cache_reuse_and_regroup(tmp_path):
    root = tmp_path / "images"
    root.mkdir()
    incoming_path = _pattern(root / "incoming.png", metadata="incoming")
    dataset_path = _pattern(root / "dataset.png", metadata="dataset")
    byte_copy = root / "byte-copy.png"
    shutil.copyfile(incoming_path, byte_copy)
    scope = _scope(root, (incoming_path, dataset_path, byte_copy))
    incoming_identity = scope.items[0].identity
    service = DuplicateFinderService(
        DuplicateIndex(tmp_path / "cache.sqlite3"),
        DuplicateDecisionStore(tmp_path / "decisions.json"),
    )

    report = service.search(
        scope, include_similar=False,
        incoming_identities=frozenset((incoming_identity,)),
    )
    assert report.indexed == 3 and report.reused == 0
    assert report.include_similar is False
    assert report.incoming_identities == frozenset((incoming_identity,))
    assert report.visual_index_probes == 0
    assert {relation.kind for group in report.groups for relation in group.relations} == {
        "byte_exact", "pixel_exact",
    }
    repeated = service.search(
        scope, include_similar=False,
        incoming_identities=report.incoming_identities,
    )
    assert repeated.indexed == 0 and repeated.reused == 3
    regrouped = service.regroup(repeated)
    assert regrouped.groups == repeated.groups
    assert regrouped.include_similar is False
    assert regrouped.incoming_identities == report.incoming_identities

    default_key = service.search_key(scope, 95, 100)
    exact_key = service.search_key(
        scope, 95, 100, include_similar=False,
        incoming_identities=report.incoming_identities,
    )
    assert default_key != exact_key


def _warmup_service(tmp_path: Path) -> DuplicateFinderService:
    return DuplicateFinderService(
        DuplicateIndex(tmp_path / "warmup.sqlite3", max_workers=1, write_batch_size=1),
        DuplicateDecisionStore(tmp_path / "warmup-decisions.json"),
    )


def test_fingerprint_warmup_indexes_cold_incoming_without_changing_images(tmp_path):
    root = tmp_path / "incoming"
    root.mkdir()
    paths = (_pattern(root / "one.png"), _pattern(root / "two.png", metadata="two"))
    before = tuple(path.read_bytes() for path in paths)
    service = _warmup_service(tmp_path)

    result = warm_duplicate_fingerprints(service, paths, root)

    assert result.status == "ready"
    assert not result.cancelled
    assert (result.total, result.completed, result.indexed, result.reused) == (2, 2, 2, 0)
    assert result.issues == () and result.issue_count == 0
    assert tuple(path.read_bytes() for path in paths) == before


def test_fingerprint_warmup_reuses_all_valid_rows_without_decoding(tmp_path):
    root = tmp_path / "incoming"
    root.mkdir()
    paths = (_pattern(root / "one.png"), _pattern(root / "two.png", metadata="two"))
    service = _warmup_service(tmp_path)
    first = warm_duplicate_fingerprints(service, paths, root)
    assert first.indexed == 2

    with patch.object(service.index, "fingerprint", side_effect=AssertionError("decoded")):
        repeated = warm_duplicate_fingerprints(service, paths, root)

    assert repeated.status == "ready"
    assert repeated.indexed == 0 and repeated.reused == 2


def test_fingerprint_warmup_reindexes_only_changed_entry(tmp_path):
    root = tmp_path / "incoming"
    root.mkdir()
    paths = (_pattern(root / "one.png"), _pattern(root / "two.png", metadata="old"))
    service = _warmup_service(tmp_path)
    assert warm_duplicate_fingerprints(service, paths, root).indexed == 2
    _pattern(paths[1], metadata="new metadata with a different byte length")

    changed = warm_duplicate_fingerprints(service, paths, root)

    assert changed.status == "ready"
    assert changed.indexed == 1 and changed.reused == 1


def test_cancelled_fingerprint_warmup_retains_committed_cache_rows(tmp_path):
    root = tmp_path / "incoming"
    root.mkdir()
    paths = tuple(_pattern(root / f"{index}.png", metadata=str(index)) for index in range(4))
    service = _warmup_service(tmp_path)
    cancel = False

    def progress(current, _total, message):
        nonlocal cancel
        if message.startswith("Fingerprinting") and current >= 1:
            cancel = True

    result = warm_duplicate_fingerprints(
        service, paths, root, progress=progress, should_cancel=lambda: cancel,
    )

    assert result.status == "cancelled" and result.cancelled
    assert result.completed >= 1
    assert result.indexed is None and result.reused is None and result.issues is None

    resumed = warm_duplicate_fingerprints(service, paths, root)
    assert resumed.status == "ready"
    assert resumed.reused >= 1
    assert resumed.indexed + resumed.reused == len(paths)


def test_warmup_identities_match_preflight_incoming_identities(tmp_path):
    root = tmp_path / "incoming"
    root.mkdir()
    paths = (_pattern(root / "one.png"), _pattern(root / "two.png", metadata="two"))
    service = _warmup_service(tmp_path)
    result = warm_duplicate_fingerprints(service, paths, root)
    prepared = build_duplicate_preflight_scope(
        DuplicatePreflightScopePlan(paths, root, ()),
    )

    assert result.status == "ready"
    assert all(service.index.get(identity) is not None for identity in prepared.incoming_identities)
    assert {
        duplicate_scope_item(
            path, source_id="ingest", source_root=root,
            source_label="Incoming Images",
        ).identity
        for path in paths
    } == prepared.incoming_identities


def test_fingerprint_warmup_reports_unavailable_and_damaged_inputs(tmp_path):
    root = tmp_path / "incoming"
    root.mkdir()
    damaged = root / "damaged.png"
    damaged.write_bytes(b"not an image")
    missing = root / "missing.png"
    service = _warmup_service(tmp_path)

    result = warm_duplicate_fingerprints(service, (damaged, missing), root)

    assert result.status == "ready_with_issues"
    assert not result.cancelled
    assert result.completed == result.total == 2
    assert result.indexed == 1 and result.reused == 0
    assert result.issue_count == 2
    assert {issue.code for issue in result.issues or ()} == {"decode_error", "unavailable"}


def test_fingerprint_warmup_throttles_identity_progress_but_remains_cancellable(tmp_path):
    root = tmp_path / "incoming"
    paths = tuple(root / f"{index}.png" for index in range(10_000))
    service = _warmup_service(tmp_path)
    preparation_updates = 0
    cancel = False

    def progress(current, total, message):
        nonlocal preparation_updates, cancel
        if message.startswith("Preparing incoming image identities"):
            preparation_updates += 1
            cancel = current == total

    result = warm_duplicate_fingerprints(
        service, paths, root, progress=progress, should_cancel=lambda: cancel,
    )

    assert result.cancelled
    assert preparation_updates == 200


def test_dataset_fingerprints_use_library_identities_reuse_and_refresh(tmp_path):
    from core import LibraryProfile,LibraryProfileRegistry,LibraryRole
    from core.duplicate_preflight import warm_dataset_duplicate_fingerprints
    from core.duplicate_finder import duplicate_scope_item
    roots=(tmp_path/"library-a",tmp_path/"library-b")
    for root in roots:root.mkdir()
    paths=tuple(_pattern(root/"image.png") for root in roots)
    profiles=tuple(LibraryProfile.create(f"Library {i}",root,LibraryRole.NETWORK_SHARED,stable_id=f"library-{i}") for i,root in enumerate(roots))
    registry=LibraryProfileRegistry(profiles)
    service=_warmup_service(tmp_path)
    before=tuple(path.read_bytes() for path in paths)
    with patch.object(service.index,"scan",wraps=service.index.scan) as scan:
        first=warm_dataset_duplicate_fingerprints(service,paths,registry)
        scope=scan.call_args.args[0]
        assert [item.identity for item in scope.items]==[
            duplicate_scope_item(path,source_id=profile.stable_id,source_root=profile.root,
                source_label=profile.name,source_profile_id=profile.stable_id).identity
            for path,profile in zip(paths,profiles)]
        assert all(item.source_id!="ingest" for item in scope.items)
    assert first.indexed==2
    assert tuple(path.read_bytes() for path in paths)==before
    assert warm_dataset_duplicate_fingerprints(service,paths,registry).reused==2
    _pattern(paths[1],metadata="changed metadata length")
    updated=warm_dataset_duplicate_fingerprints(service,paths,registry)
    assert (updated.indexed,updated.reused)==(1,1)
    held=warm_dataset_duplicate_fingerprints(service,(tmp_path/"unregistered.png",),registry)
    assert held.issue_count==1 and held.indexed==0
    cancelled=warm_dataset_duplicate_fingerprints(service,paths,registry,should_cancel=lambda:True)
    assert cancelled.cancelled
    assert warm_dataset_duplicate_fingerprints(service,paths,registry).reused==2
