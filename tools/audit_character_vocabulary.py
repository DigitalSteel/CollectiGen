from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.category_registry import CategoryRegistry
from core.character_database import CharacterDatabase
from core.character_tag_bridge import CharacterTagBridge
from core.character_vocabulary import trailing_parenthetical_groups
from core.default_sync import sync_promoted_defaults
from core.relationship_store import RelationshipStore
from core.tag_alias_relationships import publish_tag_alias_storage_authority
from core.tag_collection import normalize_tag
from core.tag_database import TagDatabase
from core.tag_semantic_relationships import (
    effective_tag_semantic_links_from_index,
    tag_semantic_relationship_index,
)


def audit(defaults: Path | None = None) -> dict:
    """Report composite defaults without changing shipped or user knowledge."""

    root = Path(defaults or ROOT / "data" / "defaults")
    review_payload = json.loads(
        (root / "character_variant_reviews.json").read_text(encoding="utf-8"),
    )
    reviews = [
        item for item in review_payload.get("reviews", [])
        if isinstance(item, dict)
    ]
    reviewed_ids = {
        str(item.get("variant_id") or "") for item in reviews if item.get("variant_id")
    }
    effective_directory = TemporaryDirectory(prefix="collectigen-character-audit-")
    effective_root = Path(effective_directory.name) / "data"
    effective = effective_root / "user"
    shadow_defaults = effective_root / "defaults"
    shadow_defaults.mkdir(parents=True)
    shutil.copy2(root / "relationships.json", shadow_defaults / "relationships.json")
    sync_promoted_defaults(root, effective)
    tags = TagDatabase(effective / "tags.json")
    characters = CharacterDatabase(effective)
    relationships = tuple(
        RelationshipStore(shadow_defaults / "relationships.json").relationships.values()
    )
    publish_tag_alias_storage_authority(tags, relationships)
    semantic_index = tag_semantic_relationship_index(relationships)
    categories = CategoryRegistry(
        root / "categories.json", effective / "categories.json",
    )
    bridge = CharacterTagBridge(tags, characters, categories).report()
    tag_id_by_character = {
        row.entity_id: row.tag_ids[0]
        for row in bridge.rows
        if row.entity_kind == "character"
        and row.status in {"linked", "ready"}
        and len(row.tag_ids) == 1
    }
    by_name = {
        normalize_tag(character.name): character
        for character in characters.characters.values()
    }

    candidates = []
    for character in characters.characters.values():
        if character.id in reviewed_ids:
            continue
        stem, groups, nested = trailing_parenthetical_groups(character.name)
        if nested or len(groups) < 2:
            continue
        base = by_name.get(normalize_tag(f"{stem} ({groups[-1]})"))
        if (
            base is None
            or base.id == character.id
            or str(base.series_id or "") != str(character.series_id or "")
        ):
            continue
        candidates.append({
            "status": "review_required",
            "composite_character_id": character.id,
            "composite_tag_id": tag_id_by_character.get(character.id, ""),
            "composite_tag": character.name,
            "base_character_id": base.id,
            "base_tag_id": tag_id_by_character.get(base.id, ""),
            "base_tag": base.name,
            "source_id": str(character.series_id or ""),
            "qualifiers": list(groups[:-1]),
            "reason": (
                "An exact broader identity with the same stem and typed Character Source exists. "
                "Parentheses do not decide whether the qualifier is an outfit, class, form, or intentionally distinct source identity."
            ),
        })
    candidates.sort(key=lambda item: (item["composite_tag"].casefold(), item["composite_character_id"]))

    reviewed_variants = []
    review_errors = []
    for review in reviews:
        variant_id = str(review.get("variant_id") or "")
        base_id = str(review.get("base_character_id") or "")
        source_id = str(review.get("source_id") or "")
        variant_tag = str(review.get("variant_tag") or "")
        variant_type = str(review.get("variant_type") or "")
        character = characters.characters.get(variant_id)
        outfit = characters.outfits.get(variant_id)
        base = characters.characters.get(base_id)
        tag = tags.tags.get(variant_id)
        errors = []
        if review.get("status") != "reviewed":
            errors.append("manifest row is not reviewed")
        if variant_type == "outfit":
            record = outfit
            if character is not None:
                errors.append("outfit also remains an active Character Identity record")
            if outfit is None:
                errors.append("reviewed outfit collection is missing")
            else:
                if outfit.name != variant_tag:
                    errors.append("outfit spelling changed")
                if outfit.character_ids != [base_id]:
                    errors.append("base-character relationship does not match")
                if str(outfit.series_id or "") != source_id:
                    errors.append("Character Source relationship does not match")
        elif variant_type in {"ascension", "class_variant", "form"}:
            record = character
            if outfit is not None:
                errors.append("identity variation also remains an Outfit record")
            if character is None:
                errors.append("reviewed Character Identity variation is missing")
            else:
                if character.name != variant_tag:
                    errors.append("identity variation spelling changed")
                if str(character.base_character_id or "") != base_id:
                    errors.append("broader-character relationship does not match")
                if str(character.series_id or "") != source_id:
                    errors.append("Character Source relationship does not match")
                if character.variant_type != variant_type:
                    errors.append("identity variation type does not match")
        else:
            record = None
            errors.append("manifest variant type is unsupported")
        if record is not None:
            if str(record.knowledge_tag.get("tag_id") or "") != variant_id:
                errors.append("named representative SDXL Tag link does not match")
            if record.knowledge_tag.get("status") != "reviewed":
                errors.append("named representative SDXL Tag link is not reviewed")
        if base is None:
            errors.append("base Character Identity record is missing")
        if tag is None:
            errors.append("exact variant SDXL Tag is missing")
        else:
            if tag.display != variant_tag:
                errors.append("variant SDXL Tag spelling changed")
            expected_category = (
                "character_outfit" if variant_type == "outfit" else "character_identity"
            )
            if tag.category != expected_category:
                errors.append(f"variant SDXL Tag is not in {expected_category}")
            semantic_links = effective_tag_semantic_links_from_index(
                tag, semantic_index,
            )
            if str(semantic_links.parent_id or "") != base_id:
                errors.append("Broader Tag relationship does not match the base identity")
        if errors:
            review_errors.extend(f"{variant_id}: {error}" for error in errors)
        reviewed_variants.append({
            "status": "invalid" if errors else "reviewed",
            "variant_id": variant_id,
            "variant_tag": variant_tag,
            "base_character_id": base_id,
            "base_tag_id": base_id,
            "source_id": source_id,
            "variant_type": variant_type,
            "qualifiers": [str(value) for value in review.get("qualifiers", [])],
            "errors": errors,
        })

    collection_component_errors = []
    for entity_kind, records in (
        ("character", characters.characters.values()),
        ("outfit", characters.outfits.values()),
    ):
        for record in records:
            representative_forms = {
                normalize_tag(value)
                for value in (record.name, *record.aliases)
                if normalize_tag(value)
            }
            linked_tag = tags.tags.get(str(record.knowledge_tag.get("tag_id") or ""))
            if linked_tag is not None:
                representative_forms.update(
                    normalize_tag(value)
                    for value in (linked_tag.display, *linked_tag.aliases)
                    if normalize_tag(value)
                )
            duplicates = [
                value for value in record.sdxl_tags
                if normalize_tag(value) in representative_forms
            ]
            if duplicates:
                collection_component_errors.append(
                    f"{entity_kind} {record.id} repeats its representative as a component: "
                    + ", ".join(duplicates)
                )

    role_counts = {
        "character_sources": sum(row.entity_kind == "series" for row in bridge.rows),
        "character_identities": sum(row.entity_kind == "character" for row in bridge.rows),
        "character_outfits": sum(row.entity_kind == "outfit" for row in bridge.rows),
    }
    return {
        "mode": "report_only",
        "role_counts": role_counts,
        "bridge_rows": len(bridge.rows),
        "bridge_ready_or_linked": sum(row.status in {"ready", "linked"} for row in bridge.rows),
        "bridge_needs_review": bridge.needs_review_count,
        "bridge_findings": [
            {
                "entity_kind": row.entity_kind,
                "entity_id": row.entity_id,
                "entity_name": row.entity_name,
                "status": row.status,
                "tag_ids": list(row.tag_ids),
                "match_basis": row.match_basis,
                "reason": row.review_reason,
            }
            for row in bridge.rows if row.status not in {"ready", "linked"}
        ],
        "reviewed_composite_count": len(reviewed_variants),
        "reviewed_composites_valid": sum(item["status"] == "reviewed" for item in reviewed_variants),
        "reviewed_composite_errors": review_errors,
        "collection_component_errors": collection_component_errors,
        "composite_review_count": len(candidates),
        "reviewed_composites": reviewed_variants,
        "composite_candidates": candidates,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Report shipped composite character vocabulary that needs explicit relationship review.",
    )
    parser.add_argument("--defaults", type=Path)
    parser.add_argument("--details", type=int, default=40)
    args = parser.parse_args()
    report = audit(args.defaults)
    summary = {
        key: value for key, value in report.items()
        if key not in {"composite_candidates", "reviewed_composites"}
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("\nreviewed_composites:")
    print(json.dumps(report["reviewed_composites"][: max(0, args.details)], indent=2, ensure_ascii=False))
    print("\ncomposite_candidates:")
    print(json.dumps(report["composite_candidates"][: max(0, args.details)], indent=2, ensure_ascii=False))
    return 1 if (
        report["bridge_needs_review"]
        or report["reviewed_composite_errors"]
        or report["collection_component_errors"]
    ) else 0


if __name__ == "__main__":
    raise SystemExit(main())
