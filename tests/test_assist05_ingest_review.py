"""ASSIST-05 delivery: typed Organizer ingest-review tools and approval-gated writes.

Source-synthetic evidence only. These tests qualify the catalog/guide/discovery
contract and the prototype's zero-write, scope, session and approval guards;
they do not install, sign, publish or touch a real library.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from assist05 import fixture, proposals, provider as provider_mod  # noqa: E402
from assist05.store import (ApprovalRequired, PartialFailure, RecordStore,  # noqa: E402
                            ScopeMismatch, SessionExpired, StaleRecord)
from suite_core.manager.assistant_discovery import (ACTION_ID, describe_action,  # noqa: E402
                                                    public_actions)
from tools.assistant_guides import load_catalog, render_guides  # noqa: E402

IDS = [
    "organizer.ingest.list_incomplete",
    "organizer.ingest.propose_correction",
    "organizer.ingest.apply_approved",
    "organizer.ingest.reopen",
    "organizer.ingest.undo",
]


def _catalog_actions():
    entry = load_catalog()["components"]["collectigen.media-organizer"]
    return {a["id"]: a for a in entry["actions"]}


def test_catalog_publishes_five_typed_organizer_actions():
    actions = _catalog_actions()
    for action_id in IDS:
        assert action_id in actions
        assert actions[action_id]["invocation"] == "typed_tool"
        assert actions[action_id]["support_status"] == "qualification_pending"
        assert actions[action_id]["example"]["request"].strip()
        assert ACTION_ID.fullmatch(action_id)
        assert re.fullmatch(r"[a-z][a-z0-9]*(?:[.-][a-z0-9_]+){1,7}", action_id)
    # Reuse the existing Organizer entries and their IDs unchanged.
    assert {"organizer.collection.create", "organizer.collection.export",
            "organizer.image.remix"} <= set(actions)
    assert len(actions) == 46  # 3 stock + 5 ASSIST-05 + 5 GEN-13 + 6 GEN-07 + 6 ASSIST-06 + 6 ASSIST-04 + 4 ASSIST-07 + 5 ASSIST-09 + 6 ASSIST-08


def test_organizer_guide_renders_new_action_ids_and_anchors():
    manifest = json.loads((ROOT / "suite_core/media_organizer/MODULE_MANIFEST.json").read_bytes())
    guides = render_guides(manifest, load_catalog())
    guide = json.loads(guides["help/assistant/actions.json"])
    readme = guides["help/assistant/README.md"]
    assert guide["component_id"] == "collectigen.media-organizer"
    assert guide["software_version"] == manifest["software_version"]
    ids = [a["id"] for a in guide["actions"]]
    assert ids[3:8] == IDS  # ASSIST-05 IDs keep their original positions
    assert ids[8:13] == [  # GEN-13 IDs keep their original positions
        "organizer.setup.list_owners", "organizer.setup.propose",
        "organizer.setup.apply_approved", "organizer.setup.reopen",
        "organizer.setup.undo",
    ]
    assert ids[19:25] == [  # ASSIST-06 IDs keep their original positions
        "organizer.collection.curate_restate", "organizer.collection.curate_page",
        "organizer.collection.curate_explain", "organizer.collection.curate_preview",
        "organizer.collection.curate_apply_approved", "organizer.collection.curate_reopen",
    ]
    assert ids[25:31] == [  # ASSIST-04 IDs keep their original positions
        "organizer.train.prepare_versions", "organizer.train.prepare_preview",
        "organizer.train.prepare_apply_approved", "organizer.train.prepare_verify",
        "organizer.train.prepare_cancel", "organizer.train.prepare_reopen",
    ]
    assert ids[31:35] == [  # ASSIST-07 readiness IDs
        "organizer.train.readiness_versions", "organizer.train.readiness_review",
        "organizer.train.readiness_revise_route", "organizer.train.readiness_reopen",
    ]
    assert ids[35:40] == [  # ASSIST-09 checkpoint-comparison IDs
        "organizer.train.compare_checkpoints", "organizer.train.compare_review",
        "organizer.train.compare_preview", "organizer.train.compare_apply_approved",
        "organizer.train.compare_reopen",
    ]
    assert len(ids) == 46
    for action_id in IDS:
        assert f'<a id="{action_id}"></a>' in readme
        assert f"Action ID `{action_id}`." in readme
        assert f"README.md#{action_id}" in [a["local_help"] for a in guide["actions"]
                                            if a["id"] == action_id]


def test_manager_discovery_projects_typed_actions_and_describes_one():
    manifest = json.loads((ROOT / "suite_core/media_organizer/MODULE_MANIFEST.json").read_bytes())
    guide = json.loads(render_guides(manifest, load_catalog())["help/assistant/actions.json"])
    projected = {a["id"]: a for a in public_actions(guide["actions"])}
    for action_id in IDS:
        assert projected[action_id]["invocation"] == "typed_tool"
        assert projected[action_id]["support_status"] == "qualification_pending"
    report = {"manager": "settings_available", "components": {
        "collectigen.media-organizer": {"version": guide["software_version"],
                                        "resource_readiness": "unknown",
                                        "actions": list(projected.values())}}}
    described = describe_action(report, "organizer.ingest.apply_approved")
    assert described["state"] == "described"
    assert described["component_id"] == "collectigen.media-organizer"
    assert described["action"]["invocation"] == "typed_tool"
    assert describe_action(report, "organizer.ingest.not_listed")["state"] == "not_found"


def _fixture_and_report(tmp_path, scope=None):
    root = tmp_path / "fixture"
    fixture.build(root)
    scope = scope or fixture.load_scope(root)
    store = RecordStore(root)
    report = proposals.build_proposals(root, provider_mod.select(), "pytest", scope)
    return root, store, report, scope


def test_proposal_is_read_only_and_separates_tag_and_description(tmp_path):
    root, store, report, _ = _fixture_and_report(tmp_path)
    assert store.store_digest() == report["store_digest_before"]
    assert report["write_count"] == 0
    assert report["counts"] == {"reviewed": 6, "changed": 4, "skipped": 6,
                                "unresolved": 2, "unresolved_records": 1,
                                "scope_excluded": 1}
    decisions = {(p["record_id"], p["field"]): p["decision"] for p in report["field_proposals"]}
    assert decisions[("img01", "tags")] == "change" and decisions[("img01", "description")] == "skip"
    assert decisions[("img03", "tags")] == "skip" and decisions[("img03", "description")] == "change"
    assert decisions[("img05", "tags")] == "abstain" and decisions[("img06", "description")] == "skip"
    assert all(r["record_id"] != "img07" for r in report["reviewed_records"])


def test_scope_and_session_bind_every_read_and_write(tmp_path):
    root, store, report, scope = _fixture_and_report(tmp_path)
    assert report["scope"] == {key: scope[key] for key in fixture.SCOPE_KEYS}
    token_input = fixture.canonical({"changes": report["approved_diff"],
                                     "scope": report["scope"]})
    assert report["approval_token"] == hashlib.sha256(token_input).hexdigest()
    assert all(p["image_sha256"] == next(r["image_sha256"] for r in store.load()
                                        if r["id"] == p["record_id"])
               for p in report["field_proposals"])

    expired = dict(scope)
    expired["expires_at"] = "2020-01-01T00:00:00+00:00"
    try:
        proposals.list_incomplete(root, expired)
        assert False, "expired session must refuse a read"
    except SessionExpired:
        pass
    assert store.store_digest() == report["store_digest_before"]

    changed = dict(scope)
    changed["cohort_id"] = "cohort-other"
    try:
        proposals.list_incomplete(root, changed)
        assert False, "changed selection must refuse a read"
    except ScopeMismatch:
        pass
    assert store.store_digest() == report["store_digest_before"]


def test_approval_gate_exact_diff_and_refusals(tmp_path):
    root, store, report, scope = _fixture_and_report(tmp_path)
    before = report["store_digest_before"]
    args = (report["approved_diff"], "not-the-token", report["approval_token"],
            report["expected_fingerprints"], scope)
    try:
        store.apply(*args)
        assert False, "apply without exact approval must refuse"
    except ApprovalRequired:
        pass
    assert store.store_digest() == before

    applied = store.apply(report["approved_diff"], report["approval_token"],
                          report["approval_token"], report["expected_fingerprints"], scope)
    assert applied["store_digest"] != before
    reopened = store.reopen()
    original = {r["id"]: r for r in proposals.RecordStore(root).load()}
    for change in report["approved_diff"]:
        assert original[change["record_id"]][change["field"]] == change["new"]
    assert reopened["store_digest"] == applied["store_digest"]

    # Stale: a field changed after review cannot be applied again.
    records = store.load()
    for record in records:
        if record["id"] == "img03":
            record["description"] = "edited after review"
    (root / "records.json").write_bytes(fixture.canonical(records))
    stale_digest = store.store_digest()
    try:
        store.apply(report["approved_diff"], report["approval_token"],
                    report["approval_token"], report["expected_fingerprints"], scope)
        assert False, "stale record must refuse"
    except StaleRecord:
        pass
    assert store.store_digest() == stale_digest

    # Partial failure: the injected fault is before commit, so no writes land.
    # Use a fresh, unmodified fixture so the report is not affected by the
    # stale-record edit above.
    fault_root = tmp_path / "fault-fixture"
    fixture.build(fault_root)
    fault_store = RecordStore(fault_root)
    fault_scope = fixture.load_scope(fault_root)
    fresh = proposals.build_proposals(fault_root, provider_mod.select(), "pytest", fault_scope)
    d_before_fault = fault_store.store_digest()
    try:
        fault_store.apply(fresh["approved_diff"], fresh["approval_token"],
                          fresh["approval_token"], fresh["expected_fingerprints"], fault_scope,
                          fault_id="img01")
        assert False, "injected fault must refuse"
    except PartialFailure:
        pass
    assert fault_store.store_digest() == d_before_fault
