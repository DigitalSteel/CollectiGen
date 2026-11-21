from __future__ import annotations

from pathlib import Path
from time import perf_counter
from unittest.mock import Mock

import pytest

from core.category_registry import CategoryRegistry
from core.character_collection_discovery import (
    COLLECTION_TASK_TYPE,
    CharacterCollectionDiscoveryService,
    CharacterCollectionReviewService,
)
from core.character_database import CharacterDatabase
from core.dataset_index import CachedImageRecord
from core.paths import DEFAULTS_DIR
from core.review_queue import ReviewTaskDatabase
from core.tag_database import TagDatabase


CONFIRMED = ["Confirmed Image Knowledge"]


def _record(path: Path, tags: list[str], *, ai_only: tuple[str, ...] = ()):
    ai_only = set(ai_only)
    return CachedImageRecord(
        str(path),
        False,
        True,
        tags,
        tag_sources={
            value: (["AI Evidence"] if value in ai_only else CONFIRMED)
            for value in tags
        },
    )


def _workspace(tmp_path):
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json",
    )
    tags = TagDatabase(tmp_path / "tags.json")
    hero_tag = tags.add_known_tag("Example Hero", category="character_identity")
    rival_tag = tags.add_known_tag("Example Rival", category="character_identity")
    outfit_tag = tags.add_known_tag(
        "Example Hero Winter", category="character_outfit",
    )
    blue_eyes = tags.add_known_tag("blue eyes", category="appearance_eyes")
    green_eyes = tags.add_known_tag("green eyes", category="appearance_eyes")
    red_hair = tags.add_known_tag("red hair", category="appearance_hair")
    white_coat = tags.add_known_tag("white coat", category="clothing_tops")
    watercolor = tags.add_known_tag("watercolor", category="artstyle")
    solo = tags.add_known_tag("solo", category="subject_count")
    tags.apply_category_ordering(categories)
    tags.save()

    characters = CharacterDatabase(tmp_path / "knowledge")
    hero = characters.add_character(
        "Example Hero",
        identity_type="original",
        sdxl_tags=[red_hair.display],
        knowledge_tag={
            "tag_id": hero_tag.id,
            "status": "reviewed",
            "basis": "test",
        },
    )
    rival = characters.add_character(
        "Example Rival",
        identity_type="original",
        knowledge_tag={
            "tag_id": rival_tag.id,
            "status": "reviewed",
            "basis": "test",
        },
    )
    outfit = characters.add_outfit(
        "Example Hero Winter",
        character_ids=[hero.id],
        knowledge_tag={
            "tag_id": outfit_tag.id,
            "status": "reviewed",
            "basis": "test",
        },
    )
    reviews = ReviewTaskDatabase(tmp_path / "reviews.json")
    values = {
        item.display: item
        for item in (
            hero_tag,
            rival_tag,
            outfit_tag,
            blue_eyes,
            green_eyes,
            red_hair,
            white_coat,
            watercolor,
            solo,
        )
    }
    return categories, tags, characters, reviews, hero, rival, outfit, values


def _evidence(tmp_path, values):
    rows = []
    libraries = {}
    for index in range(4):
        path = tmp_path / f"character_{index}.png"
        rows.append(_record(path, [
            "Example Hero", "blue eyes", "red hair", "watercolor",
        ]))
        libraries[str(path)] = "library-a"
    unconfirmed_path = tmp_path / "character_unconfirmed.png"
    rows.append(_record(
        unconfirmed_path,
        ["Example Hero", "blue eyes", "green eyes"],
        ai_only=("green eyes",),
    ))
    libraries[str(unconfirmed_path)] = "library-a"
    for index in range(4):
        path = tmp_path / f"outfit_{index}.png"
        rows.append(_record(path, [
            "Example Hero", "Example Hero Winter", "white coat",
        ]))
        libraries[str(path)] = "library-b"
    for index in range(4):
        path = tmp_path / f"baseline_{index}.png"
        rows.append(_record(path, ["solo"]))
        libraries[str(path)] = "library-c"
    ambiguous_path = tmp_path / "ambiguous.png"
    rows.append(_record(
        ambiguous_path, ["Example Hero", "Example Rival", "blue eyes"],
    ))
    libraries[str(ambiguous_path)] = "library-a"
    return rows, libraries


def _discover(tmp_path, *, snapshot="snapshot-1"):
    workspace = _workspace(tmp_path)
    categories, tags, characters, reviews, *_rest, values = workspace
    rows, libraries = _evidence(tmp_path, values)
    service = CharacterCollectionDiscoveryService(
        tags, categories, characters, reviews,
    )
    report = service.discover(
        rows,
        snapshot_token=snapshot,
        library_ids_by_path=libraries,
    )
    return workspace, rows, libraries, service, report


def test_discovery_separates_character_and_outfit_evidence(tmp_path):
    workspace, _rows, _libraries, _service, report = _discover(tmp_path)
    _categories, _tags, _characters, _reviews, hero, _rival, outfit, _values = workspace

    assert report.records_scanned == 14
    assert report.confirmed_records == 14
    assert report.character_samples == 5
    assert report.outfit_samples == 4
    assert report.ambiguous_owner_records == 1
    assert report.existing_members_excluded == 1
    assert report.candidate_count == 3

    by_target = {
        (item.owner_kind, item.target_tag): item for item in report.candidates
    }
    blue = by_target[("character", "blue eyes")]
    assert blue.owner_id == hero.id
    assert (blue.observation_count, blue.sample_count) == (5, 5)
    assert blue.rate == 1.0
    assert blue.baseline_count == 6
    assert blue.baseline_sample_count == 14
    assert blue.lift > 2.3
    assert blue.collection_field == "sdxl_tags"
    assert blue.source_scope == ("library-a",)
    assert len(blue.example_paths) == 3

    style = by_target[("character", "watercolor")]
    assert style.collection_field == "original_style_tags"
    assert style.target_category_path.endswith("Art Style & Medium")
    coat = by_target[("outfit", "white coat")]
    assert coat.owner_id == outfit.id
    assert coat.collection_field == "sdxl_tags"
    assert coat.source_scope == ("library-b",)
    assert not any(item.target_tag == "green eyes" for item in report.candidates)
    assert not any(
        item.owner_kind == "character" and item.target_tag == "white coat"
        for item in report.candidates
    )


def test_unresolved_confirmed_rows_remain_in_global_baseline(tmp_path):
    workspace,rows,libraries,service,_report=_discover(tmp_path)
    unknown_path=tmp_path/"unknown_only.png"
    rows.append(_record(unknown_path,["not in System Knowledge"]))
    libraries[str(unknown_path)]="library-c"

    report=service.discover(
        rows,snapshot_token="snapshot-1",library_ids_by_path=libraries,
    )

    blue=next(
        item for item in report.candidates
        if item.owner_kind=="character" and item.target_tag=="blue eyes"
    )
    assert report.confirmed_records==15
    assert report.unresolved_tags_excluded==1
    assert blue.baseline_sample_count==15


def test_queue_is_stale_safe_and_refreshes_only_pending_tasks(tmp_path):
    workspace, _rows, _libraries, _service, report = _discover(tmp_path)
    _categories, _tags, _characters, reviews, *_rest = workspace

    with pytest.raises(RuntimeError, match="changed after this collection preview"):
        CharacterCollectionDiscoveryService.queue_candidates(
            report, reviews, current_snapshot_token="snapshot-2",
        )
    assert not reviews.tasks

    queued = CharacterCollectionDiscoveryService.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    assert queued.queued == 3
    assert queued.updated == 0
    assert len(queued.task_ids) == 3
    assert all(
        reviews.tasks[item].task_type == COLLECTION_TASK_TYPE
        for item in queued.task_ids
    )

    first = reviews.tasks[queued.task_ids[0]]
    original_created = first.created_at
    refreshed = CharacterCollectionDiscoveryService.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    assert refreshed.queued == 0
    assert refreshed.updated == 0
    assert reviews.tasks[first.id].created_at == original_created

    first.status = "ignored"
    reviews.save()
    skipped = CharacterCollectionDiscoveryService.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    assert skipped.skipped_decisions == 1
    assert reviews.tasks[first.id].status == "ignored"


def test_collection_review_accepts_exact_fields_and_rejects_durably(tmp_path):
    workspace, rows, libraries, discovery, report = _discover(tmp_path)
    categories, tags, characters, reviews, hero, _rival, outfit, _values = workspace
    queued = discovery.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    tasks = {reviews.tasks[item].details["target_tag"]: reviews.tasks[item] for item in queued.task_ids}
    service = CharacterCollectionReviewService(
        characters,
        tags,
        categories,
        reviews,
        snapshot_provider=lambda: "snapshot-1",
    )

    rejected = service.decide(tasks["blue eyes"].id, "rejected")
    assert rejected.decision == "rejected"
    assert rejected.related_pending_reranked == 1
    assert reviews.tasks[tasks["blue eyes"].id].status == "ignored"
    assert reviews.tasks[tasks["watercolor"].id].details["rank"] == 1

    style_result = service.decide(tasks["watercolor"].id, "accepted")
    assert style_result.backup_directory.is_dir()
    assert characters.characters[hero.id].original_style_tags == ["watercolor"]
    assert "watercolor" not in characters.characters[hero.id].sdxl_tags
    assert reviews.tasks[tasks["watercolor"].id].status == "resolved"

    coat_result = service.decide(tasks["white coat"].id, "accepted")
    assert coat_result.backup_directory.is_dir()
    assert characters.outfits[outfit.id].sdxl_tags == ["white coat"]
    assert reviews.tasks[tasks["white coat"].id].status == "resolved"

    rediscovered = discovery.discover(
        rows,
        snapshot_token="snapshot-1",
        library_ids_by_path=libraries,
    )
    assert rediscovered.candidate_count == 0
    assert rediscovered.existing_members_excluded == 3
    assert rediscovered.durable_decisions_excluded == 1


def test_collection_review_rejects_stale_evidence_without_writes(tmp_path):
    workspace, _rows, _libraries, discovery, report = _discover(tmp_path)
    categories, tags, characters, reviews, *_rest = workspace
    queued = discovery.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    task = reviews.tasks[queued.task_ids[0]]
    character_before = characters.characters_path.read_bytes()
    review_before = reviews.path.read_bytes()

    with pytest.raises(RuntimeError, match="changed after this collection question"):
        CharacterCollectionReviewService(
            characters,
            tags,
            categories,
            reviews,
            snapshot_provider=lambda: "snapshot-2",
        ).decide(task.id, "accepted")

    assert characters.characters_path.read_bytes() == character_before
    assert reviews.path.read_bytes() == review_before


def test_interrupted_review_marker_recovers_from_collection_truth(tmp_path):
    workspace, _rows, _libraries, discovery, report = _discover(tmp_path)
    categories, tags, characters, reviews, _hero, _rival, outfit, _values = workspace
    queued = discovery.queue_candidates(
        report, reviews, current_snapshot_token="snapshot-1",
    )
    coat = next(
        reviews.tasks[item]
        for item in queued.task_ids
        if reviews.tasks[item].details["target_tag"] == "white coat"
    )
    reviews.tasks[coat.id].status = "applying"
    reviews.save()
    service = CharacterCollectionReviewService(
        characters, tags, categories, reviews,
    )

    recovered = service.recover_interrupted()
    assert recovered[0].decision == "recovered_for_review"
    assert reviews.tasks[coat.id].status == "pending"

    characters.outfits[outfit.id].sdxl_tags.append("white coat")
    characters.save()
    reviews.tasks[coat.id].status = "applying"
    reviews.save()
    recovered = service.recover_interrupted()
    assert recovered[0].decision == "accepted"
    assert reviews.tasks[coat.id].status == "resolved"


def test_queue_save_failure_restores_in_memory_queue(monkeypatch, tmp_path):
    workspace, _rows, _libraries, _discovery, report = _discover(tmp_path)
    _categories, _tags, _characters, reviews, *_rest = workspace
    reviews.save()
    monkeypatch.setattr(
        reviews,"save",Mock(side_effect=OSError("simulated queue storage failure")),
    )

    with pytest.raises(OSError, match="simulated queue storage failure"):
        CharacterCollectionDiscoveryService.queue_candidates(
            report,reviews,current_snapshot_token="snapshot-1",
        )

    assert reviews.tasks == {}
    assert ReviewTaskDatabase(reviews.path).tasks == {}


def test_review_rejects_changed_representative_authority(tmp_path):
    workspace, _rows, _libraries, discovery, report = _discover(tmp_path)
    categories, tags, characters, reviews, hero, _rival, _outfit, values = workspace
    queued=discovery.queue_candidates(
        report,reviews,current_snapshot_token="snapshot-1",
    )
    task=next(
        reviews.tasks[item] for item in queued.task_ids
        if reviews.tasks[item].details["target_tag"]=="blue eyes"
    )
    characters.characters[hero.id].knowledge_tag={
        "tag_id":values["Example Rival"].id,
        "status":"reviewed",
        "basis":"external-test-change",
    }
    characters.save()
    before=characters.characters_path.read_bytes()

    with pytest.raises(RuntimeError,match="representative Tag changed"):
        CharacterCollectionReviewService(
            characters,tags,categories,reviews,
            snapshot_provider=lambda:"snapshot-1",
        ).decide(task.id,"accepted")

    assert characters.characters_path.read_bytes()==before
    assert ReviewTaskDatabase(reviews.path).tasks[task.id].status=="pending"


def test_discovery_is_bounded_for_ten_thousand_cached_records(tmp_path):
    workspace=_workspace(tmp_path)
    categories,tags,characters,reviews,*_rest=workspace
    rows=[]
    for index in range(5_000):
        rows.append(_record(
            tmp_path/f"hero_{index}.png",["Example Hero","blue eyes"],
        ))
    for index in range(5_000):
        rows.append(_record(tmp_path/f"baseline_{index}.png",["solo"]))
    service=CharacterCollectionDiscoveryService(
        tags,categories,characters,reviews,
    )

    started=perf_counter()
    report=service.discover(rows,snapshot_token="scale-snapshot")
    elapsed=perf_counter()-started

    assert report.records_scanned==10_000
    assert report.character_samples==5_000
    assert any(item.target_tag=="blue eyes" for item in report.candidates)
    assert elapsed<4.0


def test_explicit_collection_removal_can_reopen_prior_acceptance(tmp_path):
    workspace,rows,libraries,discovery,report=_discover(tmp_path)
    categories,tags,characters,reviews,hero,*_rest=workspace
    queued=discovery.queue_candidates(
        report,reviews,current_snapshot_token="snapshot-1",
    )
    blue=next(
        reviews.tasks[item] for item in queued.task_ids
        if reviews.tasks[item].details["target_tag"]=="blue eyes"
    )
    CharacterCollectionReviewService(
        characters,tags,categories,reviews,
        snapshot_provider=lambda:"snapshot-1",
    ).decide(blue.id,"accepted")
    assert reviews.tasks[blue.id].status=="resolved"

    characters.characters[hero.id].sdxl_tags.remove("blue eyes")
    characters.save()
    reopened_report=discovery.discover(
        rows,snapshot_token="snapshot-1",library_ids_by_path=libraries,
    )
    assert any(item.target_tag=="blue eyes" for item in reopened_report.candidates)
    reopened=discovery.queue_candidates(
        reopened_report,reviews,current_snapshot_token="snapshot-1",
        selected_candidate_ids=(next(
            item.id for item in reopened_report.candidates
            if item.target_tag=="blue eyes"
        ),),
    )

    assert reopened.updated==1
    assert reopened.task_ids==(blue.id,)
    assert reviews.tasks[blue.id].status=="pending"
    assert "resolution" not in reviews.tasks[blue.id].details


def test_rejection_storage_failure_restores_pending_memory_state(monkeypatch,tmp_path):
    workspace,_rows,_libraries,discovery,report=_discover(tmp_path)
    categories,tags,characters,reviews,*_rest=workspace
    queued=discovery.queue_candidates(
        report,reviews,current_snapshot_token="snapshot-1",
    )
    task=reviews.tasks[queued.task_ids[0]]
    monkeypatch.setattr(
        reviews,"save",Mock(side_effect=OSError("simulated decision failure")),
    )

    with pytest.raises(OSError,match="simulated decision failure"):
        CharacterCollectionReviewService(
            characters,tags,categories,reviews,
            snapshot_provider=lambda:"snapshot-1",
        ).decide(task.id,"rejected")

    assert reviews.tasks[task.id].status=="pending"
    assert ReviewTaskDatabase(reviews.path).tasks[task.id].status=="pending"


def test_acceptance_recovers_when_final_review_save_fails(monkeypatch,tmp_path):
    workspace,_rows,_libraries,discovery,report=_discover(tmp_path)
    categories,tags,characters,reviews,hero,*_rest=workspace
    queued=discovery.queue_candidates(
        report,reviews,current_snapshot_token="snapshot-1",
    )
    task=next(
        reviews.tasks[item] for item in queued.task_ids
        if reviews.tasks[item].details["target_tag"]=="blue eyes"
    )
    saved=reviews.save; calls=0

    def fail_final_save():
        nonlocal calls
        calls+=1
        if calls==2:
            raise OSError("simulated final review failure")
        saved()

    monkeypatch.setattr(reviews,"save",fail_final_save)
    service=CharacterCollectionReviewService(
        characters,tags,categories,reviews,
        snapshot_provider=lambda:"snapshot-1",
    )
    with pytest.raises(OSError,match="simulated final review failure"):
        service.decide(task.id,"accepted")

    assert "blue eyes" in characters.characters[hero.id].sdxl_tags
    assert reviews.tasks[task.id].status=="applying"
    monkeypatch.setattr(reviews,"save",saved)
    recovered=service.recover_interrupted()
    assert recovered[0].decision=="accepted"
    assert reviews.tasks[task.id].status=="resolved"
