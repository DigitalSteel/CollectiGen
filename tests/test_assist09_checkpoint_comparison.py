"""Focused acceptance tests for the ASSIST-09 checkpoint-comparison surface.

Source-synthetic dependency and comparison records only. No real sample,
checkpoint weight, adapter, model or install. Review is zero-write; one draft
opens only on exact approval. Ties, absent samples and changed checkpoints do
not overwrite prior results.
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
from assist09 import client, fixture, proposals  # noqa: E402
from assist09.store import GenerateDraftStore  # noqa: E402
from suite_core.manager.assistant_discovery import ACTION_ID  # noqa: E402
from tools.assistant_guides import load_catalog, render_guides  # noqa: E402

IDS = [
    "organizer.train.compare_checkpoints",
    "organizer.train.compare_review",
    "organizer.train.compare_preview",
    "organizer.train.compare_apply_approved",
    "organizer.train.compare_reopen",
]


@pytest.fixture
def root(tmp_path):
    return fixture.build(tmp_path / "compare")


@pytest.fixture
def comparison(tmp_path):
    path = tmp_path / "comparison.json"
    path.write_bytes(fixture.canonical(fixture.qualified_comparison()))
    return path


def cli(root, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = client.main(["--root", str(root), *args])
    return json.loads(out.getvalue()) | {"_exit": code}


def write_json(tmp_path, name, value):
    path = tmp_path / name
    path.write_bytes(assist_fixture.canonical(value))
    return path


def rewrite(path, mutate):
    value = json.loads(path.read_bytes().decode("utf-8"))
    mutate(value)
    path.write_bytes(assist_fixture.canonical(value))
    return path


def set_scope(root, **updates):
    path = root / "scope.json"
    value = json.loads(path.read_bytes().decode("utf-8"))
    value.update(updates)
    path.write_bytes(assist_fixture.canonical(value))
    return path


def reviewed(root, tmp_path, comparison, *ids):
    value = cli(root, "review", "--checkpoints", *ids, "--comparison", str(comparison))
    assert value["_exit"] == 0
    return value, write_json(tmp_path, "review.json", value)


def preview(root, tmp_path, review_path, checkpoint="ckpt-fresh-01"):
    value = cli(root, "preview", "--review", str(review_path), "--checkpoint", checkpoint)
    assert value["_exit"] == 0
    return value, write_json(tmp_path, "preview.json", value)


def apply(root, proposal, approval):
    return cli(root, "apply", "--proposal", str(proposal), "--approval", approval)


# ---- catalog / guide grammar ---------------------------------------------

def test_catalog_publishes_five_typed_comparison_actions():
    mine = [action for action in client._actions()["actions"]
            if action["id"].startswith("organizer.train.compare_")]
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
    assert ids[35:40] == IDS
    assert len(ids) == 40
    for action_id in IDS:
        assert ACTION_ID.fullmatch(action_id)
        assert f'<a id="{action_id}"></a>' in readme
        assert f"README.md#{action_id}" in [action["local_help"] for action in guide["actions"]
                                            if action["id"] == action_id]


# ---- read-only listing / dependency --------------------------------------

def test_checkpoints_name_the_trn08_dependency_and_write_nothing(root):
    before = (root / "generate_store.json").read_bytes()
    value = cli(root, "checkpoints")
    assert value["_exit"] == 0 and value["write_count"] == 0
    assert value["state"] == "hold" and value["reason"] == "ComparisonDependencyUnavailable"
    assert value["checkpoint_ids"] == ["ckpt-fresh-01", "ckpt-resume-02", "ckpt-other-03"]
    dependency = value["dependency"]
    assert dependency["candidate_sha256"] == fixture.TRN08_DEPENDENCY["candidate_sha256"]
    assert dependency["landing_task"] == "t_ba76b631" and dependency["landing_status"] == "blocked"
    assert dependency["available_on_dev_main"] is False
    assert "No qualified local TRN-08 comparison" in dependency["missing_contract"]
    assert value["evaluation"]["held_out_identity"] == fixture.held_out_identity(fixture.EVALUATION)
    assert (root / "generate_store.json").read_bytes() == before


def test_review_without_comparison_abstains_and_names_contract(root):
    value = cli(root, "review", "--checkpoints", "ckpt-fresh-01", "ckpt-resume-02")
    assert value["_exit"] == 0 and value["state"] == "hold" and value["abstain"] is True
    assert value["reason"] == "ComparisonUnavailable" and value["write_count"] == 0
    assert "No qualified local TRN-08 comparison" in value["dependency"]["missing_contract"]
    assert GenerateDraftStore(root).drafts() == []


def test_review_with_qualified_record_explains_identity_and_flexibility(root, tmp_path, comparison):
    value, _ = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    assert value["state"] == "ready" and value["abstain"] is False and value["write_count"] == 0
    assert value["winner"] == "ckpt-fresh-01"
    assert value["comparison"]["held_out_identity"] == fixture.held_out_identity(fixture.EVALUATION)
    assert all(entry["flexibility"]["on_common_settings"] for entry in value["explanations"])
    assert [entry["identity"]["lineage"] for entry in value["explanations"]] == ["fresh", "resumed"]
    assert value["conflicting_evidence"][0]["field"] == "checkpoint lineage"
    assert value["provenance"]["samples_are_real"] is False
    assert value["provenance"]["landing_status"] == "blocked"
    assert len(value["review_fingerprint"]) == 64


def test_absent_samples_abstain(root, tmp_path, comparison):
    value, _ = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-other-03")
    assert value["state"] == "hold" and value["abstain"] is True
    assert "AbsentSamples" in value["abstention_reasons"] and value["winner"] is None


def test_settings_mismatch_abstains(root, tmp_path, comparison):
    rewrite(comparison, lambda record: record["observations"][1].update(
        {"comparison_identity": "sha256:different", "sample_count": 9}))
    value, _ = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    assert "SettingsMismatch" in value["abstention_reasons"] and value["winner"] is None


def test_tie_abstains(root, tmp_path, comparison):
    def make_tie(record):
        first = dict(record["observations"][0])
        first["checkpoint_id"] = "ckpt-resume-02"
        record["observations"][1] = first

    rewrite(comparison, make_tie)
    value, _ = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    assert "Tie" in value["abstention_reasons"] and value["winner"] is None


def test_wrong_provenance_and_held_out_grid_abstain(root, tmp_path, comparison):
    rewrite(comparison, lambda record: record.update({"candidate_sha256": "sha256:wrong"}))
    value, _ = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    assert value["reason"] == "ComparisonProvenanceMismatch"
    comparison.write_bytes(fixture.canonical(fixture.qualified_comparison()))
    rewrite(comparison, lambda record: record.update({"evaluation_identity": "sha256:wrong"}))
    value = cli(root, "review", "--checkpoints", "ckpt-fresh-01", "--comparison", str(comparison))
    assert value["reason"] == "HeldOutIdentityMismatch"


# ---- approval refusals ----------------------------------------------------

def test_abstaining_review_cannot_be_carried_forward(root, tmp_path, comparison):
    value, path = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-other-03")
    refused = cli(root, "preview", "--review", str(path), "--checkpoint", "ckpt-fresh-01")
    assert refused["error"] == "Abstain" and GenerateDraftStore(root).drafts() == []


def test_non_selected_checkpoint_is_refused(root, tmp_path, comparison):
    _, path = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    refused = cli(root, "preview", "--review", str(path), "--checkpoint", "ckpt-other-03")
    assert refused["error"] == "UnknownCheckpoint"


def test_preview_is_zero_write_and_bound_to_exact_checkpoint(root, tmp_path, comparison):
    _, review_path = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    before = (root / "generate_store.json").read_bytes()
    value, _ = preview(root, tmp_path, review_path)
    assert value["write_count"] == 0 and len(value["approval_token"]) == 64
    assert value["binding"]["checkpoint_fingerprint"] == fixture.CHECKPOINTS[0]["identity_fingerprint"]
    effects = value["binding"]["effects"]
    assert effects["draft_count"] == 1 and effects["training_job"] is False
    assert effects["generation_submit"] is False and effects["install"] is False
    assert (root / "generate_store.json").read_bytes() == before


def test_wrong_approval_is_refused(root, tmp_path, comparison):
    _, review_path = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    _, proposal = preview(root, tmp_path, review_path)
    refused = apply(root, proposal, "wrong-token")
    assert refused["error"] == "ApprovalRequired" and GenerateDraftStore(root).drafts() == []


def test_forbidden_effects_are_refused(root, tmp_path, comparison):
    _, review_path = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    value, _ = preview(root, tmp_path, review_path)
    value["binding"]["effects"]["generation_submit"] = True
    proposal = write_json(tmp_path, "forbidden.json", value)
    refused = apply(root, proposal, value["approval_token"])
    assert refused["error"] == "ForbiddenEffect" and GenerateDraftStore(root).drafts() == []


def test_changed_scope_session_and_cancel_are_refused(root, tmp_path, comparison):
    _, review_path = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    value, proposal = preview(root, tmp_path, review_path)
    store = GenerateDraftStore(root)
    set_scope(root, destination_id="changed")
    assert apply(root, proposal, value["approval_token"])["error"] == "ScopeMismatch"
    set_scope(root, destination_id=assist_fixture.SCOPE["destination_id"])
    set_scope(root, expires_at="2000-01-01T00:00:00+00:00")
    assert apply(root, proposal, value["approval_token"])["error"] == "SessionExpired"
    set_scope(root, expires_at=assist_fixture.SCOPE["expires_at"], cancelled=True)
    assert apply(root, proposal, value["approval_token"])["error"] == "Cancelled"
    assert store.drafts() == []


def test_changed_checkpoint_does_not_overwrite_prior_result(root, tmp_path, comparison):
    _, review_path = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    value, proposal = preview(root, tmp_path, review_path)
    first = apply(root, proposal, value["approval_token"])
    assert first["write_count"] == 1
    before = (root / "generate_store.json").read_bytes()
    path = root / "checkpoints.json"
    data = json.loads(path.read_bytes().decode("utf-8"))
    data["checkpoints"][0]["label"] = "changed after approval"
    path.write_bytes(assist_fixture.canonical(data))
    refused = apply(root, proposal, value["approval_token"])
    assert refused["error"] == "CheckpointChanged"
    assert (root / "generate_store.json").read_bytes() == before
    assert len(GenerateDraftStore(root).drafts()) == 1


def test_changed_result_does_not_overwrite_prior_result(root, tmp_path, comparison):
    _, review_path = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    value, proposal = preview(root, tmp_path, review_path)
    apply(root, proposal, value["approval_token"])
    before = (root / "generate_store.json").read_bytes()
    path = root / "checkpoints.json"
    data = json.loads(path.read_bytes().decode("utf-8"))
    data["note"] = "changed after approval"
    path.write_bytes(assist_fixture.canonical(data))
    refused = apply(root, proposal, value["approval_token"])
    assert refused["error"] == "ResultChanged"
    assert (root / "generate_store.json").read_bytes() == before


# ---- once-only write ------------------------------------------------------

def test_approval_opens_one_draft_and_reuses_it(root, tmp_path, comparison):
    _, review_path = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    value, proposal = preview(root, tmp_path, review_path)
    first = apply(root, proposal, value["approval_token"])
    assert first["opened"] is True and first["write_count"] == 1
    draft = first["draft"]
    assert draft["checkpoint_id"] == "ckpt-fresh-01"
    assert draft["checkpoint_fingerprint"] == fixture.CHECKPOINTS[0]["identity_fingerprint"]
    second = apply(root, proposal, value["approval_token"])
    assert second["opened"] is False and second["reused"] is True and second["write_count"] == 0
    assert second["draft"] == draft
    assert len(GenerateDraftStore(root).drafts()) == 1


def test_reopen_reads_back_the_exact_draft(root, tmp_path, comparison):
    _, review_path = reviewed(root, tmp_path, comparison, "ckpt-fresh-01", "ckpt-resume-02")
    value, proposal = preview(root, tmp_path, review_path)
    first = apply(root, proposal, value["approval_token"])
    result = cli(root, "reopen")
    assert result["_exit"] == 0 and result["write_count"] == 0
    assert result["store"]["drafts"] == [first["draft"]]
    assert len(result["store"]["applications"]) == 1
