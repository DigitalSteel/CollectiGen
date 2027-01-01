"""Focused acceptance tests for the ASSIST-07 readiness-review surface.

Source-synthetic evidence only. Every action is zero-write; membership revision
is an explicit route back to ASSIST-06. No pixels, model, install or job start.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from assist05 import fixture as assist_fixture  # noqa: E402
from assist07 import client, fixture, proposals  # noqa: E402
from suite_core.manager.assistant_discovery import ACTION_ID  # noqa: E402
from tools.assistant_guides import load_catalog, render_guides  # noqa: E402

IDS = [
    "organizer.train.readiness_versions",
    "organizer.train.readiness_review",
    "organizer.train.readiness_revise_route",
    "organizer.train.readiness_reopen",
]


@pytest.fixture
def root(tmp_path):
    return fixture.build(tmp_path / "readiness")


def cli(root, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = client.main(["--root", str(root), *args])
    return json.loads(out.getvalue()) | {"_exit": code}


def write_json(tmp_path, name, value):
    path = tmp_path / name
    path.write_bytes(assist_fixture.canonical(value))
    return path


def set_scope(root, **updates):
    path = root / "scope.json"
    value = json.loads(path.read_bytes().decode("utf-8"))
    value.update(updates)
    path.write_bytes(assist_fixture.canonical(value))
    return path


# ---- catalog / guide grammar ---------------------------------------------

def test_catalog_publishes_four_typed_readiness_actions():
    mine = [action for action in client._actions()["actions"]
            if action["id"].startswith("organizer.train.readiness_")]
    assert [action["id"] for action in mine] == IDS
    assert all(action["invocation"] == "typed_tool"
               and action["support_status"] == "qualification_pending"
               and action["example"]["request"].strip() for action in mine)


def test_action_ids_are_grammatical_and_guide_anchored():
    manifest = json.loads((ROOT / "suite_core/media_organizer/MODULE_MANIFEST.json").read_bytes())
    guides = render_guides(manifest, load_catalog())
    guide = json.loads(guides["help/assistant/actions.json"])
    readme = guides["help/assistant/README.md"]
    ids = [action["id"] for action in guide["actions"]]
    assert ids[31:35] == IDS
    assert len(ids) == 46
    for action_id in IDS:
        assert ACTION_ID.fullmatch(action_id)
        assert f'<a id="{action_id}"></a>' in readme
        assert f"README.md#{action_id}" in [action["local_help"] for action in guide["actions"]
                                            if action["id"] == action_id]


# ---- read-only listing / review ------------------------------------------

def test_versions_are_explicit_and_read_only(root):
    before = (root / "readiness_store.json").read_bytes()
    value = cli(root, "versions")
    assert value["_exit"] == 0 and value["write_count"] == 0
    assert value["version_ids"] == ["coll-v2", "coll-dup", "coll-imbalance"]
    assert all("goal" in item for item in value["versions"])
    assert (root / "readiness_store.json").read_bytes() == before


def test_readiness_review_reads_back_for_one_saved_collection(root):
    before = (root / "readiness_store.json").read_bytes()
    source = fixture.source_digests(root)
    value = cli(root, "review", "--version", "coll-v2")
    assert value["_exit"] == 0 and value["write_count"] == 0
    assert value["tool"] == proposals.REVIEW_ID
    assert value["collection"]["version_id"] == "coll-v2"
    assert value["collection"]["plan_fingerprint"] == fixture.VERSIONS[0]["plan_fingerprint"]
    assert set(value["dimensions"]) == set(proposals.DIMENSIONS)
    assert all(set(item) >= {"status", "summary", "evidence", "finding_codes"}
               for item in value["dimensions"].values())
    assert value["representative_evidence"] and value["findings"]
    assert value["uncertainty"]["limitations"] and "no quality score" in value["uncertainty"]["note"].lower()
    assert value["revise_route"]["action"] == fixture.REVISION_ACTION
    assert value["assessment_provenance"]["service"].endswith("analyze_training_candidates")
    assert value["assessment_provenance"]["pixels_inspected"] is False
    assert value["source_digests"] == source
    assert (root / "readiness_store.json").read_bytes() == before


def test_duplicate_heavy_set_flags_leakage_and_edits(root):
    value = cli(root, "review", "--version", "coll-dup")
    assert value["_exit"] == 0 and value["state"] == "revise"
    codes = [item["code"] for item in value["findings"]]
    assert "byte_identical_split_groups" in codes
    assert "repeated_caption_projection" in codes
    assert "split_leakage" in value["dimensions"]
    assert value["dimensions"]["split_leakage"]["finding_codes"]
    assert any(edit["route"]["action"] == fixture.REVISION_ACTION
               for edit in value["suggested_edits"])


def test_imbalanced_set_flags_caption_correlation(root):
    value = cli(root, "review", "--version", "coll-imbalance")
    assert value["_exit"] == 0 and value["state"] == "revise"
    assert any(item["code"].startswith("caption_term_correlation.") for item in value["findings"])
    assert "variation" in value["dimensions"]


# ---- identity / refusals --------------------------------------------------

def test_exact_collection_identity_is_bound(root):
    value = cli(root, "review", "--version", "coll-v2")
    assert value["collection"]["collection"] == fixture.VERSIONS[0]["collection"]
    assert value["collection"]["frozen_selection"] == [
        member["stable_id"] for member in fixture.VERSIONS[0]["members"]
    ]
    assert value["scope"]["library_id"] == assist_fixture.SCOPE["library_id"]


def test_changed_collection_is_refused(root):
    path = root / "readiness_collections.json"
    data = json.loads(path.read_bytes().decode("utf-8"))
    data["note"] = "changed after review"
    path.write_bytes(assist_fixture.canonical(data))
    value = cli(root, "review", "--version", "coll-v2")
    assert value["error"] == "InvalidSource" and value["write_count"] == 0


def test_unselected_and_unknown_versions_are_refused(root):
    assert cli(root, "review")["error"] == "UnknownVersion"
    assert cli(root, "review", "--version", "nope")["error"] == "UnknownVersion"


def test_expired_and_cancelled_sessions_are_refused(root):
    set_scope(root, expires_at="2000-01-01T00:00:00+00:00")
    assert cli(root, "review", "--version", "coll-v2")["error"] == "SessionExpired"
    set_scope(root, expires_at="2099-01-01T00:00:00+00:00", cancelled=True)
    assert cli(root, "review", "--version", "coll-v2")["error"] == "Cancelled"


def test_revise_route_is_explicit_and_read_only(root):
    before = (root / "readiness_store.json").read_bytes()
    value = cli(root, "revise-route", "--version", "coll-dup")
    assert value["_exit"] == 0 and value["write_count"] == 0
    assert value["route"]["action"] == fixture.REVISION_ACTION
    assert value["route"]["reason"] == "MembershipRevisionRequired"
    assert (root / "readiness_store.json").read_bytes() == before


def test_reopen_proves_no_review_wrote_anything(root):
    cli(root, "review", "--version", "coll-v2")
    cli(root, "review", "--version", "coll-dup")
    cli(root, "review", "--version", "coll-imbalance")
    value = cli(root, "reopen")
    assert value["_exit"] == 0 and value["write_count"] == 0
    assert value["store"]["reviews"] == [] and value["store"]["revisions"] == []
