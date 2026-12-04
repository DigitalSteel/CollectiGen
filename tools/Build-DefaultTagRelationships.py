#!/usr/bin/env python3
"""Compile reviewed shipped Tag authority into canonical default relationships."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.default_tag_relationships import compile_default_tag_relationships
from core.knowledge_relationships import KnowledgeRelationship
from core.relationship_store import RelationshipStore


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Check or rebuild canonical default Tag relationships and approved "
            "identity-merge name compatibility."
        )
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Fail when defaults drift.")
    mode.add_argument("--apply", action="store_true", help="Write and verify defaults.")
    options = parser.parse_args()

    defaults = ROOT / "data" / "defaults"
    relationship_path = defaults / "relationships.json"
    compilation = compile_default_tag_relationships(
        defaults,
        ROOT / "tools" / "tag-semantic-audits",
        ROOT / "tools" / "tag-identity-reviews" / "km04_identity_reconciliation_001.json",
    )
    current = json.loads(relationship_path.read_text(encoding="utf-8"))
    changed = current != compilation.payload
    summary = (
        f"{compilation.compiled_count:,} unique compiled Tag defaults "
        f"({compilation.alias_count:,} Other Names, including "
        f"{compilation.identity_merge_alias_count:,} approved merged names; "
        f"{compilation.specificity_count:,} Broader Tag; "
        f"{compilation.entailment_count:,} Also Means; "
        f"{compilation.allowed_dimension_count:,} Allowed Details; "
        f"{compilation.modifier_value_count:,} Modifier Values; "
        f"{compilation.scoped_constraint_count:,} Contrary Values; "
        f"{compilation.category_base_count:,} Category Bases; "
        f"{compilation.entity_tag_count:,} Entity Tags; "
        f"{compilation.character_source_count:,} Character Sources; "
        f"{compilation.associated_character_count:,} Associated Characters; "
        f"{compilation.version_of_count:,} Versions Of) after "
        f"{compilation.override_count:,} explicit reviewed overrides from "
        f"{compilation.emitted_count:,} emitted records; "
        f"{compilation.retained_count:,} independently managed records"
    )
    if options.check:
        if changed:
            print(f"Default relationship drift found: expected {summary}.")
            return 1
        print(f"Default relationships are current: {summary}.")
        return 0
    if not changed:
        print(f"Default relationships already current: {summary}.")
        return 0

    store = RelationshipStore(relationship_path)
    store.schema_version = int(compilation.payload.get("schema_version", 1) or 1)
    store.extras = {
        key: value
        for key, value in compilation.payload.items()
        if key not in {"schema_version", "relationships"}
    }
    store.replace(
        KnowledgeRelationship.from_dict(item)
        for item in compilation.payload.get("relationships", ())
    )
    manifest = store.save_verified(
        backup_root=ROOT / "logs" / "default-relationship-build-backups"
    )
    if json.loads(relationship_path.read_text(encoding="utf-8")) != compilation.payload:
        raise RuntimeError("Compiled default relationships failed semantic read-back.")
    print(f"Saved and verified {summary}. Recovery manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
