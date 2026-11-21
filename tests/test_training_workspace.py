"""Read-only training catalog over synthetic canonical saved stores."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest
from PIL import Image

from core import (
    ImageRecord, LibraryImageIdentity, TagDatabase, TrainingCandidateSelectionService, TrainingGoal,
    TrainingPlanDraftStore,
)
from core.concept_groups import ConceptGroupStore
from core.collection_rules import normalize_collection_rules
from core.export_profile import export_profile_by_id
from core.training_workspace import TrainingWorkspace, TrainingWorkspaceError
from core.training_plan_drafts import TrainingPlanDraft


def _workspace(tmp_path: Path) -> TrainingWorkspace:
    return TrainingWorkspace(
        concept_store_path=tmp_path / "collections.json",
        draft_store_path=tmp_path / "drafts.json",
    )


def _collection(store: ConceptGroupStore, name: str, description: str = "") -> dict:
    return store.create(name, description, expected_revision=store.snapshot()[1])


def _draft(tmp_path: Path, name: str = "Hero draft"):
    image = tmp_path / "synthetic-library" / "hero.png"
    image.parent.mkdir()
    Image.new("RGB", (1024, 1024), "black").save(image)
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["hero"]
    record.modified = True
    record.save_sidecar(force=True)
    plan = TrainingCandidateSelectionService(TagDatabase(tmp_path / "tags.json")).plan(
        (image,), TrainingGoal("Teach the hero", kind="character"),
        export_profile_by_id("collectigen.sdxl.tags-only"),
        source_label="Synthetic Dataset selection",
        identities={image: LibraryImageIdentity("synthetic-library",image.name)},
    )
    return TrainingPlanDraftStore(tmp_path / "drafts.json").save_plan(plan, name).draft


def test_missing_stores_are_empty_but_corrupt_stores_report_issues(tmp_path):
    catalog = _workspace(tmp_path)
    for kind in ("collections", "drafts"):
        page = catalog.page(kind)
        assert page.rows == () and page.total == 0 and page.issues == ()

    (tmp_path / "collections.json").write_text("{broken", encoding="utf-8")
    (tmp_path / "drafts.json").write_text("{broken", encoding="utf-8")
    collections = catalog.page("collections")
    drafts = catalog.page("drafts")
    assert collections.total == drafts.total == 0
    assert collections.issues and drafts.issues
    assert "unavailable" in collections.issues[0]
    assert "could not be read" in drafts.issues[0]

    (tmp_path / "collections.json").unlink()
    _collection(ConceptGroupStore(tmp_path / "collections.json"), "Usable")
    assert catalog.page("collections").rows[0].name == "Usable"
    assert catalog.page("drafts").issues


def test_package_recovery_proposes_saved_draft_with_same_resume_inputs(tmp_path):
    saved = _draft(tmp_path)
    catalog = _workspace(tmp_path)
    matches = catalog.page("drafts", related_package_manifest=saved.plan_manifest)
    assert [row.key for row in matches.rows] == [saved.draft_id]
    staged = dict(saved.plan_manifest)
    staged["candidates"] = []
    staged["plan_fingerprint"] = "a" * 64
    assert [row.key for row in catalog.page("drafts", related_package_manifest=staged).rows] == [saved.draft_id]
    assert catalog.page("drafts", related_package_manifest={"different": True}).rows == ()
    for change in ("selection", "goal", "profile", "configuration", "override", "permission", "kind"):
        changed = deepcopy(saved.plan_manifest)
        if change == "selection":
            changed["selection_scope"]["frozen_selection"][0]["relative_image_path"] = "another.png"
        elif change == "goal":
            changed["goal"]["text"] = "Different goal"
        elif change == "profile":
            changed["profile"]["name"] = "Different profile"
        elif change == "configuration":
            changed["training_configuration"] = {"different": True}
        elif change == "override":
            changed["candidates"][0]["user_override"] = True
            changed["candidates"][0]["decision_reason"] = "Different choice"
        elif change == "permission":
            changed["permission_review"]["reason"] = "Different review"
        else:
            changed["kind"] = "unknown"
        assert catalog.page("drafts", related_package_manifest=changed).rows == (), change
    local_only = deepcopy(saved.plan_manifest)
    local_only["selection_scope"]["frozen_selection"][0]["kind"] = "local_selection"
    assert catalog.page("drafts", related_package_manifest=local_only).rows == ()
    with pytest.raises(ValueError, match="saved drafts"):
        catalog.page("collections", related_package_manifest=saved.plan_manifest)


def test_collection_paging_query_rules_and_exact_resolution(tmp_path):
    store = ConceptGroupStore(tmp_path / "collections.json")
    first = _collection(store, "Alpha", "Portraits")
    _collection(store, "beta", "Landscape")
    _collection(store, "Gamma", "Portrait studies")
    catalog = _workspace(tmp_path)

    page = catalog.page(limit=2)
    assert [row.name for row in page.rows] == ["Alpha", "beta"]
    assert page.rows[0].member_count == 0
    assert page.total == 3 and page.next_offset == 2
    assert [row.name for row in catalog.page(offset=2, limit=2).rows] == ["Gamma"]
    assert catalog.page(offset=2, limit=2).next_offset is None
    assert [row.name for row in catalog.page(query="portrait").rows] == ["Alpha", "Gamma"]
    assert "0 saved images" in page.rows[0].detail
    assert catalog.resolve_collection(page.rows[0].key, page.rows[0].fingerprint) == first

    saved, _ = store.snapshot()
    saved["schema_version"] = 2
    saved["groups"][first["id"]]["rules"] = normalize_collection_rules({
        "schema_version": 1, "library_ids": ["synthetic-library"],
        "match_mode": "all", "include_tags": ["hero"], "exclude_tags": [],
        "include_words": [], "exclude_words": [],
    })
    store.path.write_text(json.dumps(saved), encoding="utf-8")
    assert "Dynamic rules" in catalog.page().rows[0].detail
    assert catalog.page().rows[0].fingerprint != page.rows[0].fingerprint
    saved["groups"][first["id"]]["rules"] = {"all": []}
    store.path.write_text(json.dumps(saved), encoding="utf-8")
    # Invalid rule shape must be reported by the canonical store, not interpreted here.
    assert catalog.page().issues


def test_stale_collection_is_refused_and_returned_group_is_detached(tmp_path):
    store = ConceptGroupStore(tmp_path / "collections.json")
    group = _collection(store, "Alpha")
    catalog = _workspace(tmp_path)
    row = catalog.page().rows[0]
    resolved = catalog.resolve_collection(row.key, row.fingerprint)
    resolved["name"] = "Caller change"
    assert catalog.page().rows[0].name == "Alpha"
    store.edit(group["id"], "Renamed", "", expected_revision=store.snapshot()[1])
    with pytest.raises(TrainingWorkspaceError, match="changed or disappeared"):
        catalog.resolve_collection(row.key, row.fingerprint)
    with pytest.raises(TrainingWorkspaceError, match="changed or disappeared"):
        catalog.resolve_collection("concept." + "0" * 32, row.fingerprint)


def test_draft_summary_resolution_and_no_image_reopen(tmp_path, monkeypatch):
    draft = _draft(tmp_path)
    catalog = _workspace(tmp_path)
    image_root = tmp_path / "synthetic-library"
    original_open = Path.open

    def guarded_open(path, *args, **kwargs):
        if image_root in path.parents:
            raise AssertionError("Catalog must not read an image or its metadata")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded_open)
    row = catalog.page("drafts").rows[0]
    assert row.member_count is None
    assert row.key == draft.draft_id
    assert "Teach the hero" in row.detail and "SDXL" in row.detail
    assert "Updated " in row.detail
    assert catalog.page("drafts", query="hero").total == 1
    resolved = catalog.resolve_draft(row.key, row.fingerprint)
    assert resolved == draft and resolved is not draft
    resolved.plan_manifest["goal"]["text"] = "Caller change"
    assert catalog.resolve_draft(row.key, row.fingerprint).goal.text == "Teach the hero"

    changed = TrainingPlanDraft(
        draft.draft_id, "Renamed", draft.plan_manifest,
        draft.created_at, draft.updated_at,
    )
    (tmp_path / "drafts.json").write_text(json.dumps({
        "schema_version": 1, "drafts": [changed.to_dict()],
    }), encoding="utf-8")
    with pytest.raises(TrainingWorkspaceError, match="changed or disappeared"):
        catalog.resolve_draft(row.key, row.fingerprint)

    (tmp_path / "drafts.json").write_text("{broken", encoding="utf-8")
    with pytest.raises(TrainingWorkspaceError, match="could not be read"):
        catalog.resolve_draft(row.key, row.fingerprint)


@pytest.mark.parametrize("offset,limit", [(-1, 1), (True, 1), (0, 0), (0, 101), (0, True)])
def test_invalid_page_bounds_are_rejected(tmp_path, offset, limit):
    with pytest.raises(ValueError):
        _workspace(tmp_path).page(offset=offset, limit=limit)
