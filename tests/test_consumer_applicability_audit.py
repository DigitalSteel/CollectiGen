from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from audit_consumer_applicability import (  # noqa: E402
    ConsumerApplicabilityAuditError,
    audit,
)


def test_consumer_applicability_inventory_covers_completed_km04_graph():
    report = audit(ROOT)

    assert report["inventory"]["live_tags"] == 14_496
    assert report["relationship_count"] == 33_290
    assert report["inventory"]["active_identity_aliases"] == 21_094
    assert report["inventory"]["merge_review_candidates"] == 140
    assert report["inventory"]["compatibility_only_identities"] == 15
    assert report["active_unreviewed_relationship_count"] == 0
    assert report["explicit_relationship_applicability_records"] == 0
    assert report["inventory"]["explicit_usage_class_tags"] == 0
    assert report["representative_case_count"] == 10
    assert "category_base:image_identification" in report["implementation_gaps"]
    assert "modifier_value:image_identification" not in report["implementation_gaps"]


def test_consumer_applicability_matrix_requires_a_future_kind_decision(tmp_path):
    source = json.loads(
        (TOOLS / "km05-consumer-applicability-matrix.json").read_text(encoding="utf-8")
    )
    source["relationship_defaults"] = [
        row for row in source["relationship_defaults"] if row["kind"] != "species_trait"
    ]
    matrix = tmp_path / "incomplete-matrix.json"
    matrix.write_text(json.dumps(source), encoding="utf-8")

    with pytest.raises(ConsumerApplicabilityAuditError, match="do not match"):
        audit(ROOT, matrix_path=matrix)
