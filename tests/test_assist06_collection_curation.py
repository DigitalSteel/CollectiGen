"""Focused acceptance tests for the ASSIST-06 named-collection curation surface.

Source-synthetic evidence only: criteria restatement, bounded candidate paging,
match explanation and membership preview are zero-write; only an exact approval
writes through the reused ASSIST-05 store with source/collection version
rechecks. No install, signing, publish, real library or pixel inspection.
"""
from __future__ import annotations

import contextlib
import io
import json

import pytest

from assist05 import fixture as assist_fixture
from assist05.store import RecordStore
from assist06 import client, fixture, proposals
from suite_core.manager.assistant_discovery import ACTION_ID
from tools.assistant_guides import load_catalog, render_guides

IDS = [
    "organizer.collection.curate_restate",
    "organizer.collection.curate_page",
    "organizer.collection.curate_explain",
    "organizer.collection.curate_preview",
    "organizer.collection.curate_apply_approved",
    "organizer.collection.curate_reopen",
]
ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]


@pytest.fixture
def root(tmp_path):
    return fixture.build(tmp_path / "collection-scope")


def cli(root, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = client.main(["--root", str(root), *args])
    return json.loads(out.getvalue()) | {"_exit": code}


def write_json(tmp_path, name, value):
    path = tmp_path / name
    path.write_bytes(assist_fixture.canonical(value))
    return path


def criteria(root, tmp_path):
    value = cli(root, "restate")
    assert value["_exit"] == 0
    return proposals.load_criteria(value), write_json(tmp_path, "criteria.json", value)


def screen_map(root, criteria_path, limit=50):
    page = cli(root, "page", "--criteria", str(criteria_path), "--limit", str(limit))
    assert page["_exit"] == 0
    return {item["candidate"]["id"]: item["screen"] for item in page["candidates"]}


def preview(root, criteria_path, collection="coll-synthetic-01"):
    value = cli(root, "preview", "--criteria", str(criteria_path),
                "--collection", collection)
    assert value["_exit"] == 0
    return value


def apply(root, tmp_path, proposal, approval):
    path = write_json(tmp_path, "proposal.json", proposal)
    return cli(root, "apply", "--proposal", str(path), "--approval", approval)


def collection(root, name="coll-synthetic-01"):
    records = cli(root, "reopen")["records"]
    return next(r for r in records if r["id"] == name)


# ---- catalog, guide and action grammar -----------------------------------

def test_catalog_publishes_six_typed_actions():
    mine = [a for a in client._actions()["actions"]
            if a["id"].startswith("organizer.collection.curate_")]
    assert [a["id"] for a in mine] == IDS
    assert all(a["invocation"] == "typed_tool"
               and a["support_status"] == "qualification_pending"
               and a["example"]["request"].strip() for a in mine)


def test_action_ids_are_grammatical_and_guide_anchored():
    manifest = json.loads((ROOT / "suite_core/media_organizer/MODULE_MANIFEST.json").read_bytes())
    guides = render_guides(manifest, load_catalog())
    guide = json.loads(guides["help/assistant/actions.json"])
    readme = guides["help/assistant/README.md"]
    ids = [a["id"] for a in guide["actions"]]
    assert ids[19:25] == IDS
    assert ids[25:31] == [
        "organizer.train.prepare_versions", "organizer.train.prepare_preview",
        "organizer.train.prepare_apply_approved", "organizer.train.prepare_verify",
        "organizer.train.prepare_cancel", "organizer.train.prepare_reopen",
    ]
    assert ids[31:35] == [
        "organizer.train.readiness_versions", "organizer.train.readiness_review",
        "organizer.train.readiness_revise_route", "organizer.train.readiness_reopen",
    ]
    assert ids[35:40] == [
        "organizer.train.compare_checkpoints", "organizer.train.compare_review",
        "organizer.train.compare_preview", "organizer.train.compare_apply_approved",
        "organizer.train.compare_reopen",
    ]
    assert len(ids) == 46
    for action_id in IDS:
        assert ACTION_ID.fullmatch(action_id)
        assert f'<a id="{action_id}"></a>' in readme
        assert f"README.md#{action_id}" in [a["local_help"] for a in guide["actions"]
                                            if a["id"] == action_id]


# ---- criteria restatement -------------------------------------------------

def test_restate_is_read_only_and_bounded(root):
    store = RecordStore(root)
    before = store.store_digest()
    value = cli(root, "restate")
    assert value["_exit"] == 0 and value["write_count"] == 0
    assert len(value["inclusion"]) == 2 and len(value["exclusion"]) == 1
    assert len(value["diversity_balance"]) == 2
    assert value["goal_sha256"] == assist_fixture.sha256(
        assist_fixture.canonical(fixture.GOAL_TEXT))
    assert len(value["criteria_id"]) == 64
    assert store.store_digest() == before


def test_restate_accepts_an_explicit_goal_and_refuses_one_without_inclusion(root):
    value = cli(root, "restate", "--goal", "Include silver portraits. Exclude duplicates.")
    assert value["_exit"] == 0 and len(value["inclusion"]) == 1
    bad = cli(root, "restate", "--goal", "No inclusion clause at all.")
    assert bad["_exit"] != 0 and bad["error"] == "InvalidGoal"


# ---- bounded candidate paging --------------------------------------------

def test_page_is_bounded_and_read_only(root, tmp_path):
    store = RecordStore(root)
    before = store.store_digest()
    _, path = criteria(root, tmp_path)
    first = cli(root, "page", "--criteria", str(path), "--offset", "0", "--limit", "4")
    assert first["_exit"] == 0 and first["write_count"] == 0
    assert len(first["candidates"]) == 4 and first["next_offset"] == 4
    assert first["total_in_scope"] == 10
    second = cli(root, "page", "--criteria", str(path), "--offset", "4", "--limit", "6")
    ids = [c["candidate"]["id"] for c in first["candidates"] + second["candidates"]]
    assert ids == [f"cand-{n:04d}" for n in range(1, 11)]
    assert second["next_offset"] is None
    assert store.store_digest() == before


def test_page_exposes_only_permitted_fields_and_excludes_out_of_scope(root, tmp_path):
    _, path = criteria(root, tmp_path)
    page = cli(root, "page", "--criteria", str(path))
    for item in page["candidates"]:
        candidate = item["candidate"]
        assert {"tags", "description", "provenance", "permitted_metadata",
                "image_sha256", "source_version"} <= set(candidate)
        assert candidate["library_role"] in fixture.ELIGIBLE_ROLES
    assert [x["id"] for x in page["scope_excluded"]] == ["cand-0011", "cand-0012"]


def test_page_bounds_offset_and_limit(root, tmp_path):
    _, path = criteria(root, tmp_path)
    assert cli(root, "page", "--criteria", str(path), "--offset", "-1")["error"] == "InvalidPage"
    assert cli(root, "page", "--criteria", str(path), "--limit", "51")["error"] == "InvalidPage"


# ---- fit, duplicates, imbalance, conflicts, missing evidence --------------

def test_fit_candidates_are_included(root, tmp_path):
    _, path = criteria(root, tmp_path)
    screens = screen_map(root, path)
    assert screens["cand-0001"]["position"] == "include"
    assert screens["cand-0003"]["position"] == "include"


def test_duplicate_heavy_candidates_are_flagged_and_excluded(root, tmp_path):
    _, path = criteria(root, tmp_path)
    screens = screen_map(root, path)
    for candidate_id in ("cand-0004", "cand-0005"):
        assert screens[candidate_id]["duplicate"]
        assert screens[candidate_id]["position"] == "excluded"


def test_conflicting_evidence_is_flagged_separately(root, tmp_path):
    _, path = criteria(root, tmp_path)
    screens = screen_map(root, path)
    assert screens["cand-0007"]["conflicting_evidence"]


def test_missing_evidence_is_uncertain_not_a_negative_match(root, tmp_path):
    _, path = criteria(root, tmp_path)
    screens = screen_map(root, path)
    assert screens["cand-0008"]["position"] == "uncertain"
    assert screens["cand-0008"]["missing_evidence"]


def test_no_screen_or_explanation_inspects_pixels(root, tmp_path):
    _, path = criteria(root, tmp_path)
    for screen in screen_map(root, path).values():
        assert all(a["pixels_inspected"] is False for a in screen["alignments"])
    explained = cli(root, "explain", "--criteria", str(path), "--candidate", "cand-0008")
    assert all(a["pixels_inspected"] is False for a in explained["screen"]["alignments"])


# ---- explanation ----------------------------------------------------------

def test_explain_cites_evidence_and_guarantees(root, tmp_path):
    _, path = criteria(root, tmp_path)
    store = RecordStore(root)
    before = store.store_digest()
    fit = cli(root, "explain", "--criteria", str(path), "--candidate", "cand-0001")
    assert fit["_exit"] == 0 and fit["write_count"] == 0
    assert fit["explanation"]["position"] == "include"
    assert any(a["matched_terms"] for a in fit["explanation"]["basis"])
    assert fit["guarantees"]["missing_evidence_is_not_a_negative_match"]
    assert store.store_digest() == before


def test_explain_refuses_out_of_scope_and_unknown_ids(root, tmp_path):
    _, path = criteria(root, tmp_path)
    assert cli(root, "explain", "--criteria", str(path),
               "--candidate", "cand-0011")["error"] == "LocalOnlyNotRead"
    assert cli(root, "explain", "--criteria", str(path),
               "--candidate", "cand-nope")["error"] == "UnknownCandidate"


# ---- membership diff preview ---------------------------------------------

def test_preview_is_read_only_and_binds_versions(root, tmp_path):
    store = RecordStore(root)
    before = store.store_digest()
    _, path = criteria(root, tmp_path)
    value = preview(root, path)
    assert value["write_count"] == 0 and store.store_digest() == before
    assert value["expected_versions"]["source_version"] == fixture.SOURCE_VERSION
    assert value["expected_versions"]["collection_version"] == fixture.COLLECTION_VERSION
    assert len(value["approval_token"]) == 64
    assert [c["field"] for c in value["approved_diff"]] == ["members"]


def test_preview_preserves_unrelated_and_manually_retained_members(root, tmp_path):
    _, path = criteria(root, tmp_path)
    value = preview(root, path)
    reasons = {p["id"]: p["reason"] for p in value["preserved_members"]}
    assert reasons.get("cand-0009") == "manually retained member"
    assert reasons.get("cand-external-legacy") == "unrelated member outside this library"
    assert "cand-0009" in value["final_members"]
    assert "cand-external-legacy" in value["final_members"]


def test_preview_flags_duplicates_conflicts_and_coverage(root, tmp_path):
    _, path = criteria(root, tmp_path)
    value = preview(root, path)
    assert "cand-0004" in value["duplicate_flags"]
    assert "cand-0005" in value["duplicate_flags"]
    assert "cand-0007" in value["conflict_flags"]
    assert isinstance(value["coverage_gaps"], list)
    assert isinstance(value["imbalance_flags"], list)


# ---- apply guards ---------------------------------------------------------

def test_wrong_approval_writes_nothing(root, tmp_path):
    _, path = criteria(root, tmp_path)
    value = preview(root, path)
    store = RecordStore(root)
    before = store.store_digest()
    result = apply(root, tmp_path, value, "wrong-token")
    assert result["_exit"] != 0 and result["error"] == "ApprovalRequired"
    assert store.store_digest() == before


def test_stale_source_version_is_refused(root, tmp_path):
    _, path = criteria(root, tmp_path)
    value = preview(root, path)
    lib_path = root / "library.json"
    lib = json.loads(lib_path.read_bytes().decode("utf-8"))
    lib["source_version"] = "lib-src-v4"
    lib_path.write_bytes(assist_fixture.canonical(lib))
    store = RecordStore(root)
    before = store.store_digest()
    result = apply(root, tmp_path, value, value["approval_token"])
    assert result["_exit"] != 0 and result["error"] == "StaleVersion"
    assert store.store_digest() == before


def test_stale_collection_version_is_refused(root, tmp_path):
    _, path = criteria(root, tmp_path)
    value = preview(root, path)
    records = RecordStore(root).load()
    for record in records:
        if record["id"] == "coll-synthetic-01":
            record["collection_version"] = "coll-v3"
    (root / "records.json").write_bytes(assist_fixture.canonical(records))
    result = apply(root, tmp_path, value, value["approval_token"])
    assert result["_exit"] != 0 and result["error"] == "StaleVersion"
    assert any(r.get("collection_version") == "coll-v3" for r in RecordStore(root).load())


def test_non_membership_diff_target_is_refused(root, tmp_path):
    _, path = criteria(root, tmp_path)
    value = preview(root, path)
    value["approved_diff"] = [{"record_id": "coll-synthetic-01",
                               "field": "manually_retained", "old": [], "new": []}]
    store = RecordStore(root)
    before = store.store_digest()
    result = apply(root, tmp_path, value, value["approval_token"])
    assert result["_exit"] != 0 and result["error"] == "ForbiddenMembershipTarget"
    assert store.store_digest() == before


def test_scope_change_is_refused(root, tmp_path):
    _, path = criteria(root, tmp_path)
    value = preview(root, path)
    scope_path = root / "scope.json"
    scope = json.loads(scope_path.read_bytes().decode("utf-8"))
    scope["destination_id"] = "dest-changed"
    scope_path.write_bytes(assist_fixture.canonical(scope))
    result = apply(root, tmp_path, value, value["approval_token"])
    assert result["_exit"] != 0 and result["error"] == "ScopeMismatch"


# ---- approved apply, read-back and undo ----------------------------------

def test_approved_apply_writes_once_with_version_recheck(root, tmp_path):
    _, path = criteria(root, tmp_path)
    value = preview(root, path)
    store = RecordStore(root)
    before = store.store_digest()
    result = apply(root, tmp_path, value, value["approval_token"])
    assert result["_exit"] == 0
    assert result["result"]["store_digest"] != before
    assert result["result"]["backup"]
    assert result["version_recheck"]["verified_before_commit"]
    assert collection(root)["members"] == value["final_members"]


def test_committed_membership_preserves_manual_member_and_rejects_duplicates(root, tmp_path):
    _, path = criteria(root, tmp_path)
    value = preview(root, path)
    result = apply(root, tmp_path, value, value["approval_token"])
    assert result["_exit"] == 0
    members = collection(root)["members"]
    assert "cand-0009" in members and "cand-external-legacy" in members
    assert "cand-0004" not in members and "cand-0005" not in members


def test_undo_restores_exact_prior_bytes(root, tmp_path):
    _, path = criteria(root, tmp_path)
    value = preview(root, path)
    store = RecordStore(root)
    before = store.store_digest()
    assert apply(root, tmp_path, value, value["approval_token"])["_exit"] == 0
    undone = cli(root, "undo")
    assert undone["_exit"] == 0 and undone["result"]["restored_digest"] == before
    assert collection(root)["members"] == ["cand-external-legacy", "cand-0010",
                                            "cand-0007", "cand-0009"]


def test_fresh_collection_preview_and_apply(root, tmp_path):
    _, path = criteria(root, tmp_path)
    value = preview(root, path, "coll-synthetic-02")
    assert value["current_members"] == [] and value["removed"] == []
    assert value["added"]
    result = apply(root, tmp_path, value, value["approval_token"])
    assert result["_exit"] == 0
    assert collection(root, "coll-synthetic-02")["members"] == value["final_members"]


def test_unknown_collection_is_refused(root, tmp_path):
    _, path = criteria(root, tmp_path)
    value = cli(root, "preview", "--criteria", str(path), "--collection", "coll-nope")
    assert value["_exit"] != 0 and value["error"] == "UnknownCollection"
