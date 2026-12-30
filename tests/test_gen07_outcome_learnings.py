"""Focused acceptance tests for the GEN-07 agent-facing outcome-learning surface."""
from __future__ import annotations

import contextlib
import io
import json

import pytest

from assist05 import fixture as assist_fixture
from assist05.store import RecordStore
from gen07 import client, fixture, proposals
from suite_core.manager.assistant_discovery import ACTION_ID
from tools.assistant_guides import load_catalog, render_guides


@pytest.fixture
def root(tmp_path):
    return fixture.build(tmp_path / "generation-scope")


def cli(root, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = client.main(["--root", str(root), *args])
    return json.loads(out.getvalue()) | {"_exit": code}


def write_reasons(tmp_path, reasons):
    path = tmp_path / "reasons.json"
    path.write_bytes(assist_fixture.canonical(reasons))
    return path


def propose(root, tmp_path, result_id, outcome, reasons=None, note=""):
    args = ["record-outcome", "--result", result_id, "--outcome", outcome,
            "--review-note", note]
    if reasons is not None:
        args += ["--reasons", str(write_reasons(tmp_path, reasons))]
    proposal = cli(root, *args)
    assert proposal["_exit"] == 0
    path = tmp_path / "proposal.json"
    path.write_bytes(assist_fixture.canonical(proposal))
    return proposal, path


def apply_proposal(root, proposal, path, fault_id=None):
    args = ["apply", "--proposal", str(path), "--approval", proposal["approval_token"]]
    if fault_id is not None:
        args += ["--fault-id", fault_id]
    return cli(root, *args)


def approve(root, tmp_path, result_id, outcome, reasons=None, note="", fault_id=None):
    proposal, path = propose(root, tmp_path, result_id, outcome, reasons, note)
    return proposal, apply_proposal(root, proposal, path, fault_id)


def stored(root, record_id="genres-moonlit"):
    records = RecordStore(root).load()
    return next(r for r in records if r["id"] == record_id)["outcome_learning"]


def test_catalog_publishes_six_typed_actions():
    mine = [a for a in client._actions()["actions"]
            if a["id"].startswith("organizer.generation.")]
    assert [a["id"] for a in mine] == [
        "organizer.generation.list_results", "organizer.generation.show_evidence",
        "organizer.generation.record_outcome", "organizer.generation.apply_approved",
        "organizer.generation.reopen", "organizer.generation.undo",
    ]
    assert all(a["invocation"] == "typed_tool" for a in mine)
    assert all(a["support_status"] == "qualification_pending" for a in mine)

    manifest = json.loads((client.HERE.parent / "suite_core" / "media_organizer"
                           / "MODULE_MANIFEST.json").read_bytes())
    guides = render_guides(manifest, load_catalog())
    rendered = json.loads(guides["help/assistant/actions.json"])
    rendered_ids = [a["id"] for a in rendered["actions"]]
    readme = guides["help/assistant/README.md"]
    for action in mine:
        assert ACTION_ID.fullmatch(action["id"])
        assert action["id"] in rendered_ids
        assert f'<a id="{action["id"]}"></a>' in readme


def test_list_results_is_read_only_and_excludes_local_only(root):
    store = RecordStore(root)
    before = store.store_digest()
    result = cli(root, "list-results")
    assert result["_exit"] == 0 and result["write_count"] == 0
    assert store.store_digest() == before
    assert [r["result_id"] for r in result["in_scope"]] == [
        "res-moonlit-0001", "res-crimson-0002", "res-driftwood-0003"]
    assert [r["id"] for r in result["scope_excluded"]] == ["genres-local"]
    assert "Local Only" in result["scope_excluded"][0]["reason"]


def test_show_evidence_is_exact_and_read_only(root):
    store = RecordStore(root)
    before = store.store_digest()
    shown = cli(root, "show-evidence", "--result", "res-moonlit-0001")
    assert shown["_exit"] == 0 and shown["write_count"] == 0
    assert shown["evidence"]["request"] == fixture.MOONLIT_REQUEST
    assert shown["evidence"]["result"] == fixture.MOONLIT_RESULT
    assert shown["request_sha256"] == assist_fixture.sha256(
        assist_fixture.canonical(fixture.MOONLIT_REQUEST))
    assert shown["result_sha256"] == assist_fixture.sha256(
        assist_fixture.canonical(fixture.MOONLIT_RESULT))
    assert all(shown["guarantees"].values())
    assert store.store_digest() == before


@pytest.mark.parametrize("command", [
    ("show-evidence", "--result", "res-local-0004"),
    ("record-outcome", "--result", "res-local-0004", "--outcome", "useful"),
])
def test_no_local_only_reads(root, command):
    store = RecordStore(root)
    before = store.store_digest()
    result = cli(root, *command)
    assert result["_exit"] != 0
    assert result["error"] == "LocalOnlyNotRead"
    assert store.store_digest() == before


def test_useful_outcome_reads_back_with_full_lineage(root, tmp_path):
    store = RecordStore(root)
    before = store.store_digest()
    reasons = [{"code": "matched_intent", "detail": "silver hair"},
               {"code": "reusable_settings", "detail": "seed kept"}]
    proposal, path = propose(root, tmp_path, "res-moonlit-0001", "useful", reasons,
                             note="reviewed against the shown saved request")
    assert proposal["write_count"] == 0 and store.store_digest() == before
    assert [c["field"] for c in proposal["approved_diff"]] == ["outcome_learning"]
    assert proposal["system_knowledge_writes"] == []
    applied = apply_proposal(root, proposal, path)
    assert applied["_exit"] == 0 and store.store_digest() != before

    learning = stored(root)
    lineage = learning["lineage"]
    assert learning["outcome"] == "useful"
    assert [r["code"] for r in learning["reasons"]] == ["matched_intent", "reusable_settings"]
    assert lineage["request"] == fixture.MOONLIT_REQUEST
    assert lineage["result"] == fixture.MOONLIT_RESULT
    assert lineage["request_sha256"] == proposal["request_sha256"]
    assert lineage["result_sha256"] == proposal["result_sha256"]
    assert lineage["model"] == {"name": "synthetic-portrait-xl", "hash": "sha256:" + "a" * 64}
    assert lineage["resource"] == {
        "id": "ckpt/synthetic-portrait-xl.safetensors", "hash": "sha256:" + "b" * 64}
    assert lineage["adapter"] == {"id": "comfy-hotshot", "version": "1.4.2"}
    assert lineage["prompt"]["sha256"] == assist_fixture.sha256(
        assist_fixture.canonical("moonlit ceremonial portrait, long silver hair"))
    assert lineage["settings"]["values"]["seed"] == 12345
    assert lineage["output"]["sha256"] == "sha256:" + "c" * 64


def test_sample_size_uncertainty_version_and_freshness(root, tmp_path):
    approve(root, tmp_path, "res-moonlit-0001", "useful")
    assessment = stored(root)["assessment"]
    assert assessment["sample_size"] == 3
    assert assessment["uncertainty"] == {
        "level": "low", "basis": [], "sample_size": 3, "distinct_results": 3,
        "is_not_confirmed_knowledge": True,
    }
    assert assessment["version"] == 1
    assert assessment["freshness"] == "current"
    assert assessment["source_revision"] == fixture.SOURCE_REVISION

    approve(root, tmp_path, "res-crimson-0002", "failed")
    stale = stored(root, "genres-crimson")["assessment"]
    assert stale["sample_size"] == 1 and stale["freshness"] == "stale"
    assert stale["uncertainty"]["level"] == "high"
    assert "fewer_than_three_recorded_samples" in stale["uncertainty"]["basis"]
    assert "evidence_stale" in stale["uncertainty"]["basis"]


def test_failed_and_mixed_outcomes_with_reason_variants(root, tmp_path):
    failed, applied = approve(root, tmp_path, "res-crimson-0002", "failed",
                              [{"code": "wrong_subject", "detail": "wrong framing"},
                               {"code": "unstable_output", "detail": "seed drift"}])
    assert applied["_exit"] == 0 and failed["outcome"] == "failed"
    assert [r["code"] for r in stored(root, "genres-crimson")["reasons"]] == [
        "wrong_subject", "unstable_output"]

    mixed, applied = approve(root, tmp_path, "res-driftwood-0003", "mixed",
                             ["partial_match", "inconsistent_samples"])
    assert applied["_exit"] == 0 and mixed["outcome"] == "mixed"
    assert mixed["reasons"] == [
        {"code": "partial_match", "detail": ""},
        {"code": "inconsistent_samples", "detail": ""}]
    assert [r["code"] for r in stored(root, "genres-driftwood")["reasons"]] == [
        "partial_match", "inconsistent_samples"]


def test_knowledge_boundaries_and_no_confirmed_knowledge_write(root, tmp_path):
    originals = {r["id"]: r for r in RecordStore(root).load()}
    approve(root, tmp_path, "res-moonlit-0001", "useful")
    boundary = stored(root)["knowledge_boundaries"]
    assert boundary["stores_observed_generation_utility"] is True
    assert all(boundary[k] is True for k in (
        "is_not_reviewed_tag_definition", "is_not_image_knowledge",
        "is_not_training_utility", "is_not_community_usage"))
    assert boundary["system_knowledge_write"] is False
    assert boundary["universal_good_tag_score"] is False
    for record in RecordStore(root).load():
        before = originals[record["id"]]
        assert {k: v for k, v in record.items() if k != "outcome_learning"} == {
            k: v for k, v in before.items() if k != "outcome_learning"}


def test_reopen_reads_store_fresh_from_disk(root, tmp_path):
    approve(root, tmp_path, "res-moonlit-0001", "useful")
    reopened = cli(root, "reopen")
    assert reopened["_exit"] == 0
    assert reopened["store_digest"] == RecordStore(root).store_digest()
    learning = next(r for r in reopened["records"]
                    if r["id"] == "genres-moonlit")["outcome_learning"]
    assert learning["lineage"]["result"] == fixture.MOONLIT_RESULT


def test_undo_restores_exact_prior_bytes(root, tmp_path):
    store = RecordStore(root)
    before = store.store_digest()
    approve(root, tmp_path, "res-moonlit-0001", "useful")
    undone = cli(root, "undo")
    assert undone["_exit"] == 0
    assert undone["result"]["restored_digest"] == before
    assert store.store_digest() == before
    assert stored(root) is None


def test_apply_requires_exact_approval(root, tmp_path):
    store = RecordStore(root)
    before = store.store_digest()
    proposal = cli(root, "record-outcome", "--result", "res-moonlit-0001", "--outcome", "useful")
    path = tmp_path / "proposal.json"
    path.write_bytes(assist_fixture.canonical(proposal))
    denied = cli(root, "apply", "--proposal", str(path), "--approval", "wrong")
    assert denied["_exit"] != 0 and denied["error"] == "ApprovalRequired"
    assert store.store_digest() == before


@pytest.mark.parametrize("mutation,expected", [
    ("stale", "StaleRecord"), ("scope", "ScopeMismatch"), ("expired", "SessionExpired"),
])
def test_refusals_leave_store_unchanged(root, tmp_path, mutation, expected):
    store = RecordStore(root)
    proposal = cli(root, "record-outcome", "--result", "res-moonlit-0001", "--outcome", "useful")
    path = tmp_path / "proposal.json"
    path.write_bytes(assist_fixture.canonical(proposal))
    if mutation == "stale":
        records = store.load()
        next(r for r in records if r["id"] == "genres-moonlit")["version"] = 99
        (root / "records.json").write_bytes(assist_fixture.canonical(records))
    else:
        scope = assist_fixture.load_scope(root)
        if mutation == "scope":
            scope["destination_id"] = "other"
        else:
            scope["expires_at"] = "2020-01-01T00:00:00+00:00"
        (root / "scope.json").write_bytes(assist_fixture.canonical(scope))
    before = store.store_digest()
    denied = cli(root, "apply", "--proposal", str(path), "--approval", proposal["approval_token"])
    assert denied["_exit"] != 0 and denied["error"] == expected
    assert store.store_digest() == before


def test_injected_fault_is_all_or_nothing(root, tmp_path):
    store = RecordStore(root)
    before = store.store_digest()
    proposal, applied = approve(root, tmp_path, "res-moonlit-0001", "useful",
                                fault_id="genres-moonlit")
    assert applied["_exit"] != 0 and applied["error"] == "PartialFailure"
    assert store.store_digest() == before


def test_invalid_outcome_and_reason_are_refused(root, tmp_path):
    bad_outcome = cli(root, "record-outcome", "--result", "res-moonlit-0001",
                      "--outcome", "useful-not-a-choice")
    assert bad_outcome["_exit"] != 0
    bad_reason = cli(root, "record-outcome", "--result", "res-moonlit-0001",
                     "--outcome", "useful",
                     "--reasons", str(write_reasons(tmp_path, [{"code": "not_a_reason"}])))
    assert bad_reason["_exit"] != 0 and bad_reason["error"] == "InvalidReason"
    wrong_outcome_reason = cli(root, "record-outcome", "--result", "res-moonlit-0001",
                               "--outcome", "failed",
                               "--reasons", str(write_reasons(tmp_path, ["matched_intent"])))
    assert wrong_outcome_reason["error"] == "InvalidReason"


def test_forbidden_confirmed_knowledge_field_is_refused(root, tmp_path):
    proposal = cli(root, "record-outcome", "--result", "res-moonlit-0001", "--outcome", "useful")
    poisoned = dict(proposal)
    poisoned["approved_diff"] = [{"record_id": "genres-moonlit", "field": "good_tag_score",
                                  "old": None, "new": 1}]
    with pytest.raises(proposals.ForbiddenKnowledgeTarget):
        proposals._guard_diff(poisoned["approved_diff"])
    assert "good_tag_score" in proposal["forbidden_fields"]
    assert proposal["system_knowledge_writes"] == []

    # A hand-edited proposal with a recomputed token is refused at apply too.
    import hashlib
    poisoned["approval_token"] = hashlib.sha256(assist_fixture.canonical({
        "changes": poisoned["approved_diff"], "scope": proposal["scope"]})).hexdigest()
    path = tmp_path / "poison.json"
    path.write_bytes(assist_fixture.canonical(poisoned))
    before = RecordStore(root).store_digest()
    denied = cli(root, "apply", "--proposal", str(path), "--approval",
                 poisoned["approval_token"])
    assert denied["_exit"] != 0 and denied["error"] == "ForbiddenKnowledgeTarget"
    assert RecordStore(root).store_digest() == before
