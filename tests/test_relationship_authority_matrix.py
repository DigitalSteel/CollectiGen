from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from audit_relationship_authority import (  # noqa: E402
    AuthorityMatrixError,
    audit,
)


def test_relationship_authority_matrix_covers_current_runtime_and_defaults():
    report = audit(ROOT)

    public_source = (ROOT / "public-source.json").is_file()
    assert report["source_profile"] == ("public" if public_source else "maintainer")
    assert report["private_paths_omitted"] == (1 if public_source else 0)
    assert report["relationship_kinds"] == 15
    assert report["explicit_adapter_kinds"] == 11
    assert report["canonical_only_kinds"] == 4
    assert report["shipped_relationships"] == 33_290
    assert report["shipped_counts_by_kind"]["identity_alias"] == 21_094
    assert report["shipped_counts_by_kind"]["allowed_dimension"] == 263
    assert report["shipped_counts_by_kind"]["modifier_value"] == 1_654


def test_relationship_authority_matrix_requires_a_future_type_decision(tmp_path):
    source = json.loads(
        (TOOLS / "relationship-authority-matrix.json").read_text(encoding="utf-8")
    )
    source["relationships"] = [
        row for row in source["relationships"] if row["kind"] != "species_trait"
    ]
    matrix = tmp_path / "incomplete-matrix.json"
    matrix.write_text(json.dumps(source), encoding="utf-8")

    with pytest.raises(AuthorityMatrixError, match="do not match the current registry"):
        audit(ROOT, matrix_path=matrix)


def test_relationship_authority_matrix_names_only_the_reviewed_private_writer():
    source = json.loads(
        (TOOLS / "relationship-authority-matrix.json").read_text(encoding="utf-8")
    )

    assert source["private_source_paths"] == ["core/knowledge_promotion.py"]
