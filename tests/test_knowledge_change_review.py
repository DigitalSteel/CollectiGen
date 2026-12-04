from __future__ import annotations

from tools.knowledge_change_review import evaluate_changes


def _catalog(*, tag_name="blue", other="red", relationship=True, evidence="v1"):
    catalog = {
        "tags": [{"id": "blue", "display": tag_name}, {"id": "red", "display": other}],
        "characters": [{"id": "hero", "name": "Hero", "base_character_id": ""}],
        "outfits": [{"id": "hero_coat", "name": "Coat", "character_ids": ["hero"]}],
        "sources": [{"id": "unlinked_source", "name": "Source"}],
        "evidence_fingerprints": {"cohort:one": evidence},
    }
    if relationship:
        catalog["relationships"] = [{"id": "blue-red", "endpoints": [{"kind": "tag", "id": "blue"}, {"kind": "tag", "id": "red"}]}]
    return catalog


def _receipt(row, *, decision="approved", evidence="v1"):
    return {
        "kind": row["kind"], "id": row["id"], "action": row["action"],
        "fingerprint": row["review_fingerprint"], "decision": decision,
        "rationale": {"collection": "Keeps collection vocabulary clear.", "identification_description": "Names one stable visible meaning.", "search": "Supports exact search.", "preparation": "Keeps training selection explainable."},
        "completeness": {
            "identity": {"status": "complete", "explanation": "Stable identity was checked."},
            "description": {"status": "complete", "explanation": "Meaning is described."},
            "aliases_search": {"status": "complete", "explanation": "Search names were checked."},
            "relationships_scope": {"status": "complete", "explanation": "Direct links were checked."},
            "evidence": {"status": "complete", "explanation": "Cited evidence was checked."},
            "training_use": {"status": "complete", "explanation": "Preparation use was checked."},
        },
        "evidence_refs": [{"id": "cohort:one", "fingerprint": evidence}],
    }


def test_unrelated_edit_does_not_invalidate_review_scope():
    before = _catalog()
    after = _catalog()
    after["sources"][0]["name"] = "Renamed source"
    report = evaluate_changes(before, after)
    assert [(row["kind"], row["id"]) for row in report["changed"]] == [("source", "unlinked_source")]
    assert report["affected"] == []
    assert [(row["kind"], row["id"]) for row in report["pending"]] == [("source", "unlinked_source")]


def test_direct_neighbor_is_affected_and_exact_receipt_reuses():
    before = _catalog()
    after = _catalog(tag_name="azure")
    initial = evaluate_changes(before, after)
    reviews = [_receipt(row) for row in [*initial["changed"], *initial["affected"]]]
    report = evaluate_changes(before, after, reviews)
    assert [(row["kind"], row["id"]) for row in report["affected"]] == [("tag", "red")]
    assert len(report["reused"]) == 2
    assert report["pending"] == []
    assert report["changed"][0]["before_record"]["display"] == "blue"
    assert report["changed"][0]["after_relationships"][0]["id"] == "blue-red"


def test_add_edit_remove_and_unknown_field_are_change_sensitive():
    before = _catalog()
    added = _catalog()
    added["outfits"].append({"id": "new", "name": "New"})
    assert evaluate_changes(before, added)["changed"][-1]["action"] == "add"
    edited = _catalog()
    edited["tags"][0]["future_meaning"] = {"scope": "visible"}
    assert evaluate_changes(before, edited)["changed"][0]["action"] == "edit"
    removed = _catalog()
    removed["outfits"] = []
    assert any(row["id"] == "hero_coat" and row["action"] == "remove" for row in evaluate_changes(before, removed)["changed"])


def test_dangling_and_collision_guards_are_deterministic():
    bad = _catalog()
    bad["tags"][1]["aliases"] = ["blue"]
    bad["relationships"].append({"id": "bad", "endpoints": [{"kind": "tag", "id": "blue"}, {"kind": "tag", "id": "gone"}]})
    issues = evaluate_changes(_catalog(), bad)["issues"]
    assert {item["code"] for item in issues} >= {"tag_identity_collision", "dangling_reference"}


def test_inline_stable_references_are_bidirectional_and_missing_ones_are_issues():
    before = _catalog()
    before["characters"][0]["series_id"] = "unlinked_source"
    before["characters"][0]["knowledge_tag"] = {"tag_id": "blue"}
    before["outfits"][0]["series_id"] = "unlinked_source"
    after = _catalog()
    after["characters"][0]["series_id"] = "unlinked_source"
    after["characters"][0]["knowledge_tag"] = {"tag_id": "blue"}
    after["outfits"][0]["series_id"] = "unlinked_source"
    after["sources"][0]["name"] = "Changed source"
    report = evaluate_changes(before, after)
    assert [(row["kind"], row["id"]) for row in report["affected"]] == [
        ("character", "hero"), ("outfit", "hero_coat"),
    ]
    broken = _catalog()
    broken["characters"][0]["series_id"] = "missing_source"
    broken["characters"][0]["knowledge_tag"] = {"tag_id": "missing_tag"}
    codes = {item["code"] for item in evaluate_changes(_catalog(), broken)["issues"]}
    assert "dangling_inline_reference" in codes


def test_resolved_baseline_issue_is_reported_only_as_baseline_issue():
    before = _catalog()
    before["relationships"].append({"id": "bad", "endpoints": [{"kind": "tag", "id": "blue"}, {"kind": "tag", "id": "gone"}]})
    report = evaluate_changes(before, _catalog())
    assert report["issues"] == []
    assert report["new_issues"] == []
    assert report["baseline_issues"][0]["code"] == "dangling_reference"


def test_declared_or_standard_external_relationship_endpoints_are_not_dangling():
    after = _catalog()
    after["relationships"].append({"id": "blue-category", "endpoints": [{"kind": "tag", "id": "blue"}, {"kind": "category", "id": "appearance"}]})
    after["relationships"].append({"id": "blue-dimension", "endpoints": [{"kind": "tag", "id": "blue"}, {"kind": "modifier_dimension", "id": "color"}]})
    report = evaluate_changes(_catalog(), after)
    assert "dangling_reference" not in {item["code"] for item in report["issues"]}
    assert any(row["id"] == "blue" for row in report["changed"])


def test_stale_hold_and_evidence_receipts_remain_pending():
    before = _catalog()
    after = _catalog(tag_name="azure", evidence="v2")
    row = evaluate_changes(before, after)["changed"][0]
    held = _receipt(row, decision="hold", evidence="v1")
    report = evaluate_changes(before, after, [held])
    assert report["pending"][0]["reason"] == "stale_evidence"
    malformed = dict(held); malformed["rationale"] = {}
    report = evaluate_changes(before, after, [malformed])
    assert report["pending"][0]["reason"] == "malformed_review"


def test_known_review_timestamp_does_not_create_change():
    before = _catalog()
    after = _catalog()
    after["tags"][0]["reviewed_at"] = "2026-09-09T00:00:00Z"
    assert evaluate_changes(before, after)["changed"] == []


def test_pending_rows_provide_the_per_aspect_completeness_template():
    report = evaluate_changes(_catalog(), _catalog(tag_name="azure"))
    checklist = report["pending"][0]["required_completeness"]
    assert set(checklist) == {"identity", "description", "aliases_search", "relationships_scope", "evidence", "training_use"}


def test_changed_cited_evidence_invalidates_only_its_receipt():
    before = _catalog()
    changed = _catalog(tag_name="azure")
    original = evaluate_changes(before, changed)
    review = _receipt(original["changed"][0])
    after = _catalog(evidence="v2")
    report = evaluate_changes(_catalog(), after, [review])
    assert [(row["kind"], row["id"]) for row in report["affected"]] == [("tag", "blue")]
    assert report["pending"][0]["reason"] == "stale_evidence"


def test_empty_rationale_text_cannot_reuse_a_receipt():
    before = _catalog()
    after = _catalog(tag_name="azure")
    row = evaluate_changes(before, after)["changed"][0]
    review = _receipt(row)
    review["rationale"]["search"] = ""
    assert evaluate_changes(before, after, [review])["pending"][0]["reason"] == "malformed_review"
