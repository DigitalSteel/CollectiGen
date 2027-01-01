"""Focused tests for ASSIST-08 reproducibility explanation and variation drafts."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from assist08 import fixture, proposals  # noqa: E402
from assist08.store import StoreError  # noqa: E402


@pytest.fixture()
def root(tmp_path):
    return fixture.build(tmp_path / "fixture")


def snapshot(root):
    return {p.relative_to(root).as_posix(): fixture.sha256(p.read_bytes())
            for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


@pytest.mark.parametrize("request_id,expected", [
    ("req-complete", "exact_reproducible"),
    ("req-missing", "missing_evidence"),
    ("req-ambiguous", "ambiguous"),
    ("req-substitution", "substitution_required"),
])
def test_verdicts_and_zero_writes(root, request_id, expected):
    before = snapshot(root)
    info = proposals.explain(root, request_id)
    assert info["verdict"] == expected
    assert info["write_count"] == 0
    assert snapshot(root) == before


def test_complete_recipe_all_fields_exact(root):
    info = proposals.explain(root, "req-complete")
    assert info["exact_match"] is True
    assert info["reproducible"] is True
    assert {r["field"] for r in info["field_comparisons"]} == set(proposals.FIELDS)
    assert all(r["status"] == "exact_match" for r in info["field_comparisons"])
    assert info["substitutions"] == []


def test_missing_recipe_separates_missing_evidence(root):
    info = proposals.explain(root, "req-missing")
    assert info["missing_evidence"]
    assert "model" in info["missing_evidence"]
    assert "seed" in info["missing_evidence"]
    assert "settings" in info["missing_evidence"]
    assert not info["substitutions"]


def test_ambiguous_recipe_abstains_on_multiple_identities(root):
    info = proposals.explain(root, "req-ambiguous")
    assert "model" in info["ambiguous"]
    assert "loras" in info["ambiguous"]
    assert info["exact_match"] is False
    assert len(next(r for r in info["field_comparisons"] if r["field"] == "model")["candidate_resource_ids"]) == 2


def test_substitution_recipe_offers_one_admitted_candidate(root):
    info = proposals.explain(root, "req-substitution")
    assert info["substitution_fields"] == ["model"]
    assert len(info["substitutions"]) == 1
    assert info["substitutions"][0]["field"] == "model"
    assert info["substitutions"][0]["resource_id"].startswith("sha256:")
    assert not info["missing_evidence"] and not info["ambiguous"]


@pytest.mark.parametrize("request_id", ["req-complete", "req-missing", "req-ambiguous"])
def test_preview_refuses_substitution_without_exact_evidence(root, request_id):
    before = snapshot(root)
    with pytest.raises(proposals.Assist08Error):
        proposals.preview(root, request_id, {"field": "model", "resource_id": "sha256:" + "0" * 64})
    assert snapshot(root) == before


def test_preview_refuses_unoffered_candidate(root):
    before = snapshot(root)
    with pytest.raises(proposals.Assist08Error):
        proposals.preview(root, "req-substitution",
                          {"field": "model", "resource_id": fixture.resource_id("not-offered")})
    assert snapshot(root) == before


def test_preview_and_apply_create_separate_variation_draft(root):
    before = snapshot(root)
    offered = proposals.explain(root, "req-substitution")["substitutions"][0]
    proposal = proposals.preview(root, "req-substitution",
                                 {"field": "model", "resource_id": offered["resource_id"]})
    assert proposal["write_count"] == 0 and snapshot(root) == before
    draft = proposal["draft"]
    assert draft["kind"] == "variation_draft"
    assert draft["parent_request_id"] == "req-substitution"
    assert draft["parent_receipt_id"] == "receipt-substitution-01"
    assert draft["lineage"]["original_preserved"] is True
    assert draft["lineage"]["admitted_resource_ids"] == [offered["resource_id"]]
    assert draft["effects"]["generation_submit"] is False
    assert draft["effects"]["overwrite_original"] is False

    applied = proposals.apply_approved(root, proposal, proposal["approval_token"])
    assert applied["state"] == "ok" and applied["opened"] is True and applied["write_count"] == 1
    assert applied["original_preserved"] is True
    for name in ("requests.json", "receipts.json", "admitted_resources.json", "scope.json", "manifest.json"):
        assert snapshot(root)[name] == before[name]


def test_wrong_approval_holds_without_writes(root):
    before = snapshot(root)
    offered = proposals.explain(root, "req-substitution")["substitutions"][0]
    proposal = proposals.preview(root, "req-substitution",
                                 {"field": "model", "resource_id": offered["resource_id"]})
    outcome = proposals.apply_approved(root, proposal, "wrong-token")
    assert outcome["state"] == "hold" and outcome["error_type"] == "ApprovalRequired"
    assert outcome["write_count"] == 0 and snapshot(root) == before


def test_forbidden_effect_holds_without_writes(root):
    before = snapshot(root)
    offered = proposals.explain(root, "req-substitution")["substitutions"][0]
    proposal = proposals.preview(root, "req-substitution",
                                 {"field": "model", "resource_id": offered["resource_id"]})
    proposal["application"]["effects"]["generation_submit"] = True
    outcome = proposals.apply_approved(root, proposal, proposal["approval_token"])
    assert outcome["state"] == "hold" and outcome["error_type"] == "ForbiddenEffect"
    assert snapshot(root) == before


def test_fault_injection_holds_without_writes(root):
    before = snapshot(root)
    offered = proposals.explain(root, "req-substitution")["substitutions"][0]
    proposal = proposals.preview(root, "req-substitution",
                                 {"field": "model", "resource_id": offered["resource_id"]})
    outcome = proposals.apply_approved(root, proposal, proposal["approval_token"], fault_id="fault-1")
    assert outcome["state"] == "hold" and outcome["error_type"] == "PartialFailure"
    assert snapshot(root) == before


def test_repeated_approval_reuses_exact_draft(root):
    offered = proposals.explain(root, "req-substitution")["substitutions"][0]
    proposal = proposals.preview(root, "req-substitution",
                                 {"field": "model", "resource_id": offered["resource_id"]})
    first = proposals.apply_approved(root, proposal, proposal["approval_token"])
    second = proposals.apply_approved(root, proposal, proposal["approval_token"])
    assert first["opened"] is True and second["reused"] is True and second["write_count"] == 0
    assert second["draft"] == first["draft"]


def test_reopen_verifies_lineage_and_preserves_original(root):
    offered = proposals.explain(root, "req-substitution")["substitutions"][0]
    proposal = proposals.preview(root, "req-substitution",
                                 {"field": "model", "resource_id": offered["resource_id"]})
    proposals.apply_approved(root, proposal, proposal["approval_token"])
    reopened = proposals.reopen(root)
    assert reopened["lineage_verified"] is True and reopened["original_preserved"] is True
    assert len(reopened["drafts"]) == 1
    draft = reopened["drafts"][0]
    assert draft["parent_request_sha256"] == fixture.request_fingerprint(root, "req-substitution")["request_sha256"]
    assert draft["parent_receipt_sha256"] == fixture.request_fingerprint(root, "req-substitution")["receipt_sha256"]
    assert draft["substitutions"][0]["to"] == offered["resource_id"]


def test_stale_source_and_original_refused(root):
    offered = proposals.explain(root, "req-substitution")["substitutions"][0]
    proposal = proposals.preview(root, "req-substitution",
                                 {"field": "model", "resource_id": offered["resource_id"]})
    req_path = root / "requests.json"
    data = json.loads(req_path.read_bytes().decode("utf-8"))
    data["requests"][3]["seed"] = 999
    req_path.write_bytes(fixture.canonical(data))
    assert proposals.apply_approved(root, proposal, proposal["approval_token"])["error_type"] == "SourceChanged"
    proposal["expected_fingerprints"]["source_fingerprint"] = fixture.source_fingerprint(root)
    assert proposals.apply_approved(root, proposal, proposal["approval_token"])["error_type"] == "OriginalChanged"


def test_expired_cancelled_and_changed_scope_refused(root):
    scope_path = root / "scope.json"
    scope = json.loads(scope_path.read_bytes().decode("utf-8"))
    scope["expires_at"] = "2020-01-01T00:00:00+00:00"
    scope_path.write_bytes(fixture.canonical(scope))
    with pytest.raises(proposals.Assist08Error, match="expired"):
        proposals.explain(root, "req-complete")
    scope["expires_at"] = "2099-01-01T00:00:00+00:00"
    scope["cancelled"] = True
    scope_path.write_bytes(fixture.canonical(scope))
    with pytest.raises(proposals.Assist08Error, match="cancelled"):
        proposals.explain(root, "req-complete")
    scope.pop("cancelled")
    scope_path.write_bytes(fixture.canonical(scope))
    with pytest.raises(proposals.Assist08Error, match="scope"):
        proposals.explain(root, "req-complete", {"library_id": "other"})


def test_unknown_request_refused(root):
    with pytest.raises(proposals.Assist08Error, match="Unknown"):
        proposals.explain(root, "req-does-not-exist")


def test_undo_restores_exact_store_bytes_and_preserves_original(root):
    before = snapshot(root)
    offered = proposals.explain(root, "req-substitution")["substitutions"][0]
    proposal = proposals.preview(root, "req-substitution",
                                 {"field": "model", "resource_id": offered["resource_id"]})
    proposals.apply_approved(root, proposal, proposal["approval_token"])
    undone = proposals.undo(root)
    assert undone["state"] == "ok" and undone["original_preserved"] is True
    assert undone["result"]["restored_digest"] == before["reproducibility_store.json"]
    after = snapshot(root)
    assert after["reproducibility_store.json"] == before["reproducibility_store.json"]
    for name in ("requests.json", "receipts.json", "admitted_resources.json", "scope.json", "manifest.json"):
        assert after[name] == before[name]


def test_guide_actions_shape_and_ids(root):
    guide = json.loads((REPO / "assist08" / "guide_actions.json").read_bytes().decode("utf-8"))
    assert guide["schema_version"] == 1 and guide["component_id"] == "collectigen.media-organizer"
    assert len(guide["actions"]) == 6
    assert all(a["invocation"] == "typed_tool" and a["support_status"] == "qualification_pending"
               for a in guide["actions"])
    assert all(a["id"].startswith("organizer.generation.reproducibility_") for a in guide["actions"])


def test_catalog_and_rendered_guide_publish_six_reproducibility_actions():
    from tools.assistant_guides import load_catalog, render_guides

    manifest = json.loads((REPO / "suite_core" / "media_organizer" / "MODULE_MANIFEST.json").read_bytes())
    guides = render_guides(manifest, load_catalog())
    rendered = json.loads(guides["help/assistant/actions.json"])
    readme = guides["help/assistant/README.md"]
    expected = [a["id"] for a in json.loads((REPO / "assist08" / "guide_actions.json").read_bytes())["actions"]]
    assert [a["id"] for a in rendered["actions"]][40:46] == expected
    assert len(rendered["actions"]) == 46
    for action_id in expected:
        assert f'<a id="{action_id}"></a>' in readme
        assert f"Action ID `{action_id}`." in readme
