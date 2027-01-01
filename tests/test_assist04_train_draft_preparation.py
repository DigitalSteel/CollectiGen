"""Focused acceptance tests for the ASSIST-04 Train draft-preparation surface.

Source-synthetic evidence only. Version listing, preview, verification,
cancellation and reopen are zero-write with respect to the Organizer export
source and the Train draft owner; only an exact approval opens one draft through
the approval-gated store. No install, signing, publish, real library, model or
job start is exercised.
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

from assist04 import client, fixture, proposals  # noqa: E402
from assist04.store import TrainDraftStore  # noqa: E402
from assist05 import fixture as assist_fixture  # noqa: E402
from suite_core.manager.assistant_discovery import ACTION_ID  # noqa: E402
from tools.assistant_guides import load_catalog, render_guides  # noqa: E402

IDS = [
    "organizer.train.prepare_versions",
    "organizer.train.prepare_preview",
    "organizer.train.prepare_apply_approved",
    "organizer.train.prepare_verify",
    "organizer.train.prepare_cancel",
    "organizer.train.prepare_reopen",
]


@pytest.fixture
def root(tmp_path):
    return fixture.build(tmp_path / "train-handoff")


def cli(root, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = client.main(["--root", str(root), *args])
    return json.loads(out.getvalue()) | {"_exit": code}


def write_json(tmp_path, name, value):
    path = tmp_path / name
    path.write_bytes(assist_fixture.canonical(value))
    return path


def preview(root, tmp_path, version="coll-v2"):
    value = cli(root, "preview", "--version", version)
    assert value["_exit"] == 0
    return value, write_json(tmp_path, "preview.json", value)


def apply(root, proposal_path, approval):
    return cli(root, "apply", "--proposal", str(proposal_path), "--approval", approval)


def set_scope(root, **updates):
    path = root / "scope.json"
    value = json.loads(path.read_bytes().decode("utf-8"))
    value.update(updates)
    path.write_bytes(assist_fixture.canonical(value))
    return path


# ---- catalog, guide and action grammar -----------------------------------

def test_catalog_publishes_six_typed_actions():
    mine = [action for action in client._actions()["actions"]
            if action["id"].startswith("organizer.train.prepare_")]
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
    assert ids[25:31] == IDS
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
        assert f"README.md#{action_id}" in [action["local_help"] for action in guide["actions"]
                                            if action["id"] == action_id]


# ---- read-only phases -----------------------------------------------------

def test_versions_are_read_only_and_explicit(root):
    store = TrainDraftStore(root)
    before = store.store_digest()
    value = cli(root, "versions")
    assert value["_exit"] == 0 and value["write_count"] == 0
    assert value["version_ids"] == ["coll-v1", "coll-v2"]
    assert [item["status"] for item in value["versions"]] == ["superseded", "reviewed-current"]
    assert value["train"]["installed"] is True
    assert store.store_digest() == before and store.drafts() == []


def test_preview_is_zero_write_and_opens_no_draft(root, tmp_path):
    store = TrainDraftStore(root)
    before = store.store_digest()
    source = fixture.source_digests(root)
    value, _ = preview(root, tmp_path)
    assert value["state"] == "ready" and value["write_count"] == 0
    assert value["source_digests"] == source
    assert value["source_fingerprint"] == fixture.source_fingerprint(root)
    assert store.store_digest() == before and store.drafts() == []


def test_preview_shows_scope_destination_prerequisites_and_effects(root, tmp_path):
    value, _ = preview(root, tmp_path)
    assert set(value["scope"]) == set(assist_fixture.SCOPE_KEYS)
    assert value["destination"]["owner"] == fixture.TRAIN_REVIEW_OWNER
    assert value["destination"]["component_id"] == fixture.TRAIN_COMPONENT
    assert len(value["prerequisites"]) == 6
    assert all(item["status"] == "ok" for item in value["prerequisites"])
    effects = value["effects"]
    assert effects["draft_count"] == 1 and effects["source_writes"] == 0
    assert effects["install"] is False and effects["job_start"] is False
    assert effects["worker_launch"] is False and effects["pixels_inspected"] is False


def test_preview_token_is_bound_to_the_exact_reviewed_intent(root, tmp_path):
    value, _ = preview(root, tmp_path)
    assert len(value["approval_token"]) == 64
    assert value["expected_draft_id"].startswith("draft.")
    assert len(value["expected_draft_id"]) == 38
    binding = proposals._review_binding(
        root, proposals._version(root, "coll-v2"), proposals._train(root),
        proposals._scope(root),
    )
    assert value["binding"] == binding
    assert value["approval_token"] == proposals._token(binding)


def test_superseded_and_unselected_versions_are_refused(root):
    stale = cli(root, "preview", "--version", "coll-v1")
    assert stale["error"] == "StaleVersion"
    missing = cli(root, "preview")
    assert missing["error"] == "UnknownVersion"
    assert TrainDraftStore(root).drafts() == []


def test_expired_session_preview_is_refused(root):
    set_scope(root, expires_at="2000-01-01T00:00:00+00:00")
    value = cli(root, "preview", "--version", "coll-v2")
    assert value["error"] == "SessionExpired"
    assert TrainDraftStore(root).drafts() == []


def test_missing_train_preview_holds_and_routes_to_manager_setup(root):
    train_path = root / "train.json"
    train = json.loads(train_path.read_bytes().decode("utf-8"))
    train["installed"] = False
    train_path.write_bytes(assist_fixture.canonical(train))
    value = cli(root, "preview", "--version", "coll-v2")
    assert value["state"] == "hold" and value["reason"] == "TrainMissing"
    assert value["approval_token"] is None
    assert value["route"]["component_id"] == fixture.MANAGER_COMPONENT
    assert value["route"]["action"] == fixture.MANAGER_SETUP_ACTION
    assert TrainDraftStore(root).drafts() == []


# ---- apply refusals -------------------------------------------------------

def test_wrong_approval_is_refused(root, tmp_path):
    _, path = preview(root, tmp_path)
    value = apply(root, path, "wrong-token")
    assert value["error"] == "ApprovalRequired"
    assert TrainDraftStore(root).drafts() == []


def test_changed_scope_is_refused_before_commit(root, tmp_path):
    value, path = preview(root, tmp_path)
    set_scope(root, destination_id="dest-changed")
    refused = apply(root, path, value["approval_token"])
    assert refused["error"] == "ScopeMismatch"
    assert TrainDraftStore(root).drafts() == []


def test_stale_source_is_refused_before_commit(root, tmp_path):
    value, path = preview(root, tmp_path)
    source_path = root / "collections.json"
    source = json.loads(source_path.read_bytes().decode("utf-8"))
    source["note"] = "changed after review"
    source_path.write_bytes(assist_fixture.canonical(source))
    refused = apply(root, path, value["approval_token"])
    assert refused["error"] == "StaleVersion"
    assert TrainDraftStore(root).drafts() == []


def test_expired_session_apply_is_refused(root, tmp_path):
    value, path = preview(root, tmp_path)
    set_scope(root, expires_at="2000-01-01T00:00:00+00:00")
    refused = apply(root, path, value["approval_token"])
    assert refused["error"] == "SessionExpired"
    assert TrainDraftStore(root).drafts() == []


def test_cancellation_prevents_draft_open(root, tmp_path):
    value, path = preview(root, tmp_path)
    cancelled = cli(root, "cancel", "--proposal", str(path))
    assert cancelled["state"] == "cancelled" and cancelled["draft_count"] == 0
    assert cancelled["write_count"] == 0 and cancelled["source_writes"] == 0
    refused = apply(root, path, value["approval_token"])
    assert refused["error"] == "Cancelled"
    assert TrainDraftStore(root).drafts() == []


def test_install_and_job_start_effects_are_refused(root, tmp_path):
    value, _ = preview(root, tmp_path)
    value["requested_effects"] = {"job_start": True}
    path = write_json(tmp_path, "forbidden.json", value)
    refused = apply(root, path, value["approval_token"])
    assert refused["error"] == "ForbiddenEffect"
    assert TrainDraftStore(root).drafts() == []


def test_missing_train_apply_routes_to_manager_setup(root, tmp_path):
    value, path = preview(root, tmp_path)
    train_path = root / "train.json"
    train = json.loads(train_path.read_bytes().decode("utf-8"))
    train["installed"] = False
    train_path.write_bytes(assist_fixture.canonical(train))
    refused = apply(root, path, value["approval_token"])
    assert refused["error"] == "TrainMissing"
    assert refused["route"]["action"] == fixture.MANAGER_SETUP_ACTION
    assert TrainDraftStore(root).drafts() == []


def test_invalid_proposal_is_refused(root):
    path = root / "invalid-proposal.json"
    path.write_bytes(assist_fixture.canonical({"binding": "not-an-object"}))
    refused = cli(root, "apply", "--proposal", str(path), "--approval", "x")
    assert refused["error"] == "InvalidProposal"
    assert TrainDraftStore(root).drafts() == []


# ---- approved apply and verification --------------------------------------

def test_approved_apply_opens_exactly_one_draft(root, tmp_path):
    value, path = preview(root, tmp_path)
    source = fixture.source_digests(root)
    before = TrainDraftStore(root).store_digest()
    applied = apply(root, path, value["approval_token"])
    assert applied["_exit"] == 0 and applied["opened"] is True
    assert applied["write_count"] == 1 and applied["store_digest"] != before
    assert applied["draft"]["draft_id"] == value["expected_draft_id"]
    assert applied["backup"] and applied["version_recheck"]["verified_before_commit"]
    assert applied["draft"]["source_snapshot"]["collections_sha256"] == source["collections.json"]
    assert applied["source_preserved"] is True
    assert len(TrainDraftStore(root).drafts()) == 1
    assert len(TrainDraftStore(root).handoffs()) == 1


def test_repeated_approval_reuses_one_draft(root, tmp_path):
    value, path = preview(root, tmp_path)
    first = apply(root, path, value["approval_token"])
    second = apply(root, path, value["approval_token"])
    assert second["opened"] is False and second["reused"] is True
    assert second["write_count"] == 0
    assert second["draft"]["draft_id"] == first["draft"]["draft_id"]
    assert second["store_digest"] == first["store_digest"]
    assert len(TrainDraftStore(root).drafts()) == 1


def test_apply_does_not_write_source_or_install(root, tmp_path):
    value, path = preview(root, tmp_path)
    source = fixture.source_digests(root)
    train_raw = (root / "train.json").read_bytes()
    apply(root, path, value["approval_token"])
    assert fixture.source_digests(root) == source
    assert (root / "train.json").read_bytes() == train_raw
    assert value["effects"]["install"] is False and value["effects"]["job_start"] is False


def test_verify_exact_draft_and_preserved_source(root, tmp_path):
    value, path = preview(root, tmp_path)
    applied = apply(root, path, value["approval_token"])
    draft_id = applied["draft"]["draft_id"]
    verified = cli(root, "verify", "--draft-id", draft_id)
    assert verified["verified"] is True and verified["exact_draft_verified"] is True
    assert verified["fingerprint_recomputed"] == applied["draft"]["fingerprint"]
    assert verified["handoff_count"] == 1 and verified["handoff_opened_once"] is True
    assert verified["source_preserved"] is True
    assert verified["write_count"] == 0
    assert TrainDraftStore(root).store_digest() == applied["store_digest"]


def test_tampered_draft_fails_verification_without_a_write(root, tmp_path):
    value, path = preview(root, tmp_path)
    applied = apply(root, path, value["approval_token"])
    draft_id = applied["draft"]["draft_id"]
    store = TrainDraftStore(root)
    raw = store.raw()
    current = store.load()
    current["drafts"][0]["goal"] = "changed after arrival"
    (root / "train_store.json").write_bytes(assist_fixture.canonical(current))
    verified = cli(root, "verify", "--draft-id", draft_id)
    assert verified["verified"] is False and verified["exact_draft_verified"] is False
    assert verified["write_count"] == 0
    (root / "train_store.json").write_bytes(raw)


def test_unknown_draft_is_refused(root):
    value = cli(root, "verify", "--draft-id", "draft." + "0" * 32)
    assert value["error"] == "NoDraft"


def test_reopen_reads_back_exact_draft_and_source(root, tmp_path):
    value, path = preview(root, tmp_path)
    applied = apply(root, path, value["approval_token"])
    reopened = cli(root, "reopen")
    assert reopened["write_count"] == 0
    assert len(reopened["drafts"]) == 1 and len(reopened["handoffs"]) == 1
    assert reopened["drafts"][0]["fingerprint"] == applied["draft"]["fingerprint"]
    assert reopened["source_fingerprint"] == value["source_fingerprint"]


def test_undo_restores_exact_prior_bytes(root, tmp_path):
    value, path = preview(root, tmp_path)
    before = TrainDraftStore(root).store_digest()
    apply(root, path, value["approval_token"])
    undone = cli(root, "undo")
    assert undone["restored_digest"] == before
    assert TrainDraftStore(root).drafts() == [] and TrainDraftStore(root).handoffs() == []
