from __future__ import annotations

from pathlib import Path
from time import perf_counter
from unittest.mock import Mock

import pytest

from core.category_registry import CategoryRegistry
from core.character_database import CharacterDatabase
from core.character_source_discovery import (
    SOURCE_ALIAS_TASK_TYPE,
    SOURCE_LINK_TASK_TYPE,
    CharacterSourceDiscoveryService,
    CharacterSourceReviewService,
)
from core.dataset_index import CachedImageRecord
from core.paths import DEFAULTS_DIR
from core.relationship_store import RelationshipStore
from core.review_queue import ReviewTaskDatabase
from core.tag_alias_relationships import TagAliasRelationshipService
from core.tag_database import TagDatabase


CONFIRMED = ["Confirmed Image Knowledge"]


def _record(path: Path, tags: list[str], *, ai_only: tuple[str, ...] = ()):
    ai_only = set(ai_only)
    return CachedImageRecord(
        str(path), False, True, tags,
        tag_sources={
            value: (["AI Evidence"] if value in ai_only else CONFIRMED)
            for value in tags
        },
    )


def _workspace(tmp_path):
    root = tmp_path / "user"
    defaults = tmp_path / "defaults"
    defaults.mkdir(parents=True)
    RelationshipStore(defaults / "relationships.json").save_verified()
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", root / "categories.json",
    )
    tags = TagDatabase(root / "tags.json")
    hero_tag = tags.add_known_tag(
        "Example Hero", category="character_identity",
    )
    rival_tag = tags.add_known_tag(
        "Example Rival", category="character_identity",
    )
    source_tag = tags.add_known_tag(
        "Example Series", category="copyright_series",
    )
    other_source_tag = tags.add_known_tag(
        "Other Series", category="copyright_series",
    )
    tags.apply_category_ordering(categories)
    tags.save()
    characters = CharacterDatabase(root)
    source = characters.add_series(
        "Example Series",
        knowledge_tag={
            "tag_id": source_tag.id, "status": "reviewed", "basis": "test",
        },
    )
    other_source = characters.add_series(
        "Other Series",
        knowledge_tag={
            "tag_id": other_source_tag.id, "status": "reviewed", "basis": "test",
        },
    )
    hero = characters.add_character(
        "Example Hero", identity_type="original",
        knowledge_tag={
            "tag_id": hero_tag.id, "status": "reviewed", "basis": "test",
        },
    )
    rival = characters.add_character(
        "Example Rival", identity_type="original",
        knowledge_tag={
            "tag_id": rival_tag.id, "status": "reviewed", "basis": "test",
        },
    )
    reviews = ReviewTaskDatabase(root / "tasks.json")
    TagAliasRelationshipService(
        tags,
        default_path=defaults / "relationships.json",
        user_path=root / "relationships.json",
    )
    return (
        root, defaults, categories, tags, characters, reviews,
        hero, rival, source, other_source,
    )


def _evidence(tmp_path):
    rows = []
    libraries = {}
    for index in range(3):
        path = tmp_path / f"hero_{index}.png"
        rows.append(_record(path, ["Example Hero", "Example Series"]))
        libraries[str(path)] = "library-a"
    ambiguous_character = tmp_path / "ambiguous_character.png"
    rows.append(_record(
        ambiguous_character,
        ["Example Hero", "Example Rival", "Example Series"],
    ))
    libraries[str(ambiguous_character)] = "library-a"
    ambiguous_source = tmp_path / "ambiguous_source.png"
    rows.append(_record(
        ambiguous_source,
        ["Example Hero", "Example Series", "Other Series"],
    ))
    libraries[str(ambiguous_source)] = "library-b"
    ai_only = tmp_path / "ai_only_source.png"
    rows.append(_record(
        ai_only,
        ["Example Hero", "Other Series"],
        ai_only=("Other Series",),
    ))
    libraries[str(ai_only)] = "library-b"
    return rows, libraries


def _discover(tmp_path, *, snapshot="snapshot-1"):
    workspace = _workspace(tmp_path)
    (
        _root, _defaults, categories, tags, characters, reviews, *_rest,
    ) = workspace
    rows, libraries = _evidence(tmp_path)
    service = CharacterSourceDiscoveryService(
        tags, categories, characters, reviews,
    )
    report = service.discover(
        rows, snapshot_token=snapshot, library_ids_by_path=libraries,
    )
    return workspace, rows, libraries, service, report


def _review_service(workspace, *, snapshot="snapshot-1"):
    root, defaults, categories, tags, characters, reviews, *_rest = workspace
    return CharacterSourceReviewService(
        characters, tags, categories, reviews,
        default_relationship_path=defaults / "relationships.json",
        user_relationship_path=root / "relationships.json",
        snapshot_provider=lambda: snapshot,
    )


def test_discovery_uses_only_one_exact_confirmed_character_source_pair(tmp_path):
    workspace, _rows, _libraries, _service, report = _discover(tmp_path)
    _root, _defaults, _categories, _tags, _characters, _reviews, hero, *_rest = workspace

    assert report.records_scanned == 6
    assert report.confirmed_records == 6
    assert report.exact_pair_records == 3
    assert report.ambiguous_pair_records == 3
    assert report.candidate_count == 2
    assert (report.link_count, report.alias_count) == (1, 1)
    assert {item.action for item in report.candidates} == {"link", "alias"}
    assert all(item.character_id == hero.id for item in report.candidates)
    assert all(item.observation_count == 3 for item in report.candidates)
    assert all(item.source_scope == ("library-a",) for item in report.candidates)
    alias = next(item for item in report.candidates if item.action == "alias")
    assert alias.alias == "Example Hero from Example Series"
    assert len(alias.example_paths) == 3


def test_queue_is_stale_safe_and_keeps_link_before_alias(tmp_path):
    workspace, _rows, _libraries, _service, report = _discover(tmp_path)
    _root, _defaults, _categories, _tags, _characters, reviews, *_rest = workspace

    with pytest.raises(RuntimeError, match="changed after this Character Source preview"):
        CharacterSourceDiscoveryService.queue_candidates(
            report, reviews, current_snapshot_token="snapshot-2",
        )
    assert not reviews.tasks

    queued = CharacterSourceDiscoveryService.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    assert queued.queued == 2
    assert [reviews.tasks[item].task_type for item in queued.task_ids] == [
        SOURCE_LINK_TASK_TYPE, SOURCE_ALIAS_TASK_TYPE,
    ]
    assert all(
        reviews.tasks[item].details["source_scope"] == ["library-a"]
        for item in queued.task_ids
    )


def test_review_saves_source_then_optional_other_name(tmp_path):
    workspace, _rows, _libraries, _service, report = _discover(tmp_path)
    root, defaults, _categories, tags, characters, reviews, hero, _rival, source, *_rest = workspace
    queued = CharacterSourceDiscoveryService.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    link = next(
        reviews.tasks[item] for item in queued.task_ids
        if reviews.tasks[item].task_type == SOURCE_LINK_TASK_TYPE
    )
    alias = next(
        reviews.tasks[item] for item in queued.task_ids
        if reviews.tasks[item].task_type == SOURCE_ALIAS_TASK_TYPE
    )
    service = _review_service(workspace)

    with pytest.raises(RuntimeError, match="Review and save this Character Source"):
        service.decide(alias.id, "accepted")
    assert reviews.tasks[alias.id].status == "pending"

    linked = service.decide(link.id, "accepted")
    assert linked.action == "link"
    assert characters.character_source_id("character", hero.id) == source.id
    assert reviews.tasks[link.id].status == "resolved"

    saved_alias = service.decide(alias.id, "accepted")
    assert saved_alias.action == "alias"
    alias_service = TagAliasRelationshipService(
        tags,
        default_path=defaults / "relationships.json",
        user_path=root / "relationships.json",
    )
    assert alias_service.resolve(
        "Example Hero from Example Series"
    ).owner_ids == (characters.entity_tag_id("character", hero.id),)
    assert reviews.tasks[alias.id].status == "resolved"


def test_rejection_is_durable_and_changes_no_relationship(tmp_path):
    workspace, rows, libraries, discovery, report = _discover(tmp_path)
    _root, _defaults, _categories, _tags, characters, reviews, hero, *_rest = workspace
    queued = CharacterSourceDiscoveryService.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    link = next(
        reviews.tasks[item] for item in queued.task_ids
        if reviews.tasks[item].task_type == SOURCE_LINK_TASK_TYPE
    )

    _review_service(workspace).decide(link.id, "rejected")
    assert reviews.tasks[link.id].status == "ignored"
    assert characters.character_source_id("character", hero.id) == ""

    rediscovered = discovery.discover(
        rows, snapshot_token="snapshot-1", library_ids_by_path=libraries,
    )
    assert not any(item.action == "link" for item in rediscovered.candidates)
    assert rediscovered.durable_decisions_excluded == 1


def test_alias_collision_is_reported_but_not_queued(tmp_path):
    workspace = _workspace(tmp_path)
    root, defaults, categories, tags, characters, reviews, *_rest = workspace
    tags.add_known_tag(
        "Example Hero from Example Series", category="character_identity",
    )
    tags.save()
    TagAliasRelationshipService(
        tags,
        default_path=defaults / "relationships.json",
        user_path=root / "relationships.json",
    )
    rows, libraries = _evidence(tmp_path)

    report = CharacterSourceDiscoveryService(
        tags, categories, characters, reviews,
    ).discover(
        rows, snapshot_token="snapshot-1", library_ids_by_path=libraries,
    )

    assert report.alias_collisions_excluded == 1
    assert report.link_count == 1
    assert report.alias_count == 0


def test_ambiguous_canonical_alias_owners_are_reported_as_collision(tmp_path):
    workspace = _workspace(tmp_path)
    _root, _defaults, categories, tags, characters, reviews, hero, rival, *_rest = workspace
    alias = "Example Hero from Example Series"
    tags.configure_alias_authority(
        {alias: (characters.entity_tag_id("character", hero.id),
                 characters.entity_tag_id("character", rival.id))},
        (alias,),alias_labels={alias:alias},
    )
    rows, libraries = _evidence(tmp_path)

    report = CharacterSourceDiscoveryService(
        tags, categories, characters, reviews,
    ).discover(
        rows, snapshot_token="snapshot-1", library_ids_by_path=libraries,
    )

    assert report.alias_collisions_excluded == 1
    assert report.alias_count == 0


def test_review_rejects_changed_task_identity_without_writes(tmp_path):
    workspace, _rows, _libraries, _service, report = _discover(tmp_path)
    _root, _defaults, _categories, _tags, characters, reviews, *_rest = workspace
    queued = CharacterSourceDiscoveryService.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    link = next(
        reviews.tasks[item] for item in queued.task_ids
        if reviews.tasks[item].task_type == SOURCE_LINK_TASK_TYPE
    )
    link.details["source_action"] = "alias"
    reviews.save()
    before = characters.characters_path.read_bytes()

    with pytest.raises(RuntimeError, match="Review identity changed"):
        _review_service(workspace).decide(link.id, "accepted")

    assert characters.characters_path.read_bytes() == before
    assert ReviewTaskDatabase(reviews.path).tasks[link.id].status == "pending"


def test_review_rejects_stale_index_without_writes(tmp_path):
    workspace, _rows, _libraries, _service, report = _discover(tmp_path)
    _root, _defaults, _categories, _tags, characters, reviews, *_rest = workspace
    queued = CharacterSourceDiscoveryService.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    link = next(
        reviews.tasks[item] for item in queued.task_ids
        if reviews.tasks[item].task_type == SOURCE_LINK_TASK_TYPE
    )
    before = (
        characters.relationship_path.read_bytes()
        if characters.relationship_path.exists() else None
    )

    with pytest.raises(RuntimeError, match="changed after this Character Source question"):
        _review_service(workspace, snapshot="snapshot-2").decide(
            link.id, "accepted",
        )

    after = (
        characters.relationship_path.read_bytes()
        if characters.relationship_path.exists() else None
    )
    assert after == before
    assert ReviewTaskDatabase(reviews.path).tasks[link.id].status == "pending"


def test_review_rejects_changed_character_source_authority(tmp_path):
    workspace, _rows, _libraries, _service, report = _discover(tmp_path)
    (
        _root, _defaults, _categories, _tags, characters, reviews,
        hero, _rival, _source, other_source,
    ) = workspace
    queued = CharacterSourceDiscoveryService.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    link = next(
        reviews.tasks[item] for item in queued.task_ids
        if reviews.tasks[item].task_type == SOURCE_LINK_TASK_TYPE
    )
    hero.series_id = other_source.id
    characters.save()
    before = characters.characters_path.read_bytes()

    with pytest.raises(RuntimeError, match="reviewed Character Source changed"):
        _review_service(workspace).decide(link.id, "accepted")

    assert characters.characters_path.read_bytes() == before
    assert ReviewTaskDatabase(reviews.path).tasks[link.id].status == "pending"


def test_interrupted_link_final_queue_save_recovers_from_current_truth(
    monkeypatch, tmp_path,
):
    workspace, _rows, _libraries, _service, report = _discover(tmp_path)
    _root, _defaults, _categories, _tags, characters, reviews, hero, _rival, source, *_rest = workspace
    queued = CharacterSourceDiscoveryService.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    link = next(
        reviews.tasks[item] for item in queued.task_ids
        if reviews.tasks[item].task_type == SOURCE_LINK_TASK_TYPE
    )
    saved = reviews.save
    calls = 0

    def fail_final_save():
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("simulated final Review failure")
        saved()

    monkeypatch.setattr(reviews, "save", fail_final_save)
    service = _review_service(workspace)
    with pytest.raises(OSError, match="simulated final Review failure"):
        service.decide(link.id, "accepted")
    assert characters.character_source_id("character", hero.id) == source.id
    assert reviews.tasks[link.id].status == "applying"

    monkeypatch.setattr(reviews, "save", saved)
    recovered = service.recover_interrupted()
    assert recovered[0].decision == "accepted"
    assert reviews.tasks[link.id].status == "resolved"


def test_interrupted_alias_final_queue_save_recovers_from_current_truth(
    monkeypatch, tmp_path,
):
    workspace, _rows, _libraries, _service, report = _discover(tmp_path)
    root, defaults, _categories, tags, _characters, reviews, *_rest = workspace
    queued = CharacterSourceDiscoveryService.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    link = next(
        reviews.tasks[item] for item in queued.task_ids
        if reviews.tasks[item].task_type == SOURCE_LINK_TASK_TYPE
    )
    alias = next(
        reviews.tasks[item] for item in queued.task_ids
        if reviews.tasks[item].task_type == SOURCE_ALIAS_TASK_TYPE
    )
    service = _review_service(workspace)
    service.decide(link.id, "accepted")
    saved = reviews.save
    calls = 0

    def fail_final_save():
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("simulated final Review failure")
        saved()

    monkeypatch.setattr(reviews, "save", fail_final_save)
    with pytest.raises(OSError, match="simulated final Review failure"):
        service.decide(alias.id, "accepted")
    alias_service = TagAliasRelationshipService(
        tags,
        default_path=defaults / "relationships.json",
        user_path=root / "relationships.json",
    )
    assert alias_service.resolve(
        "Example Hero from Example Series"
    ).owner_ids
    assert reviews.tasks[alias.id].status == "applying"

    monkeypatch.setattr(reviews, "save", saved)
    recovered = service.recover_interrupted()
    assert recovered[0].decision == "accepted"
    assert recovered[0].action == "alias"
    assert reviews.tasks[alias.id].status == "resolved"


def test_discovery_is_bounded_for_ten_thousand_cached_records(tmp_path):
    workspace = _workspace(tmp_path)
    _root, _defaults, categories, tags, characters, reviews, *_rest = workspace
    rows = [
        _record(tmp_path / f"hero_{index}.png", [
            "Example Hero", "Example Series",
        ])
        for index in range(10_000)
    ]

    started = perf_counter()
    report = CharacterSourceDiscoveryService(
        tags, categories, characters, reviews,
    ).discover(rows, snapshot_token="scale")
    elapsed = perf_counter() - started

    assert report.records_scanned == 10_000
    assert report.exact_pair_records == 10_000
    assert report.candidate_count == 2
    assert elapsed < 4.0


def test_queue_save_failure_restores_memory(monkeypatch, tmp_path):
    workspace, _rows, _libraries, _service, report = _discover(tmp_path)
    _root, _defaults, _categories, _tags, _characters, reviews, *_rest = workspace
    reviews.save()
    monkeypatch.setattr(
        reviews, "save", Mock(side_effect=OSError("simulated queue failure")),
    )

    with pytest.raises(OSError, match="simulated queue failure"):
        CharacterSourceDiscoveryService.queue_candidates(
            report, reviews, current_snapshot_token="snapshot-1",
        )

    assert reviews.tasks == {}
    assert ReviewTaskDatabase(reviews.path).tasks == {}
