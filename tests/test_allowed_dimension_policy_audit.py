from __future__ import annotations

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))


from audit_allowed_dimension_policies import (  # noqa: E402
    audit_allowed_dimension_policies,
)


def test_shipped_allowed_details_are_fully_reviewed_and_composition_closed():
    report, issues = audit_allowed_dimension_policies()

    assert issues == ()
    assert report == {
        "relationship_count": 33_290,
        "allowed_dimension_count": 263,
        "active_allowed_dimension_count": 254,
        "disabled_allowed_dimension_count": 9,
        "explicit_none_count": 9,
        "explicit_none_conflict_count": 0,
        "active_unreviewed_relationship_count": 0,
        "active_unreviewed_scope_count": 0,
        "normalized_duplicate_family_count": 0,
        "allowed_value_path_count": 1_648,
        "modifier_value_count": 1_654,
        "unreviewed_modifier_value_count": 0,
        "missing_exact_composition_count": 0,
        "conservative_composition_only_count": 4,
        "complete_ordinary_color_family_count": 90,
        "missing_teal_complete_color_family_count": 0,
        "reviewed_retirement_count": 7,
        "disabled_retirement_count": 6,
        "superseded_retirement_count": 1,
    }
