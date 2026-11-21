from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.character_projection_storage import (  # noqa: E402
    character_record_compatibility_payloads,
    retire_shipped_character_projection_payloads,
)
from core.default_tag_relationships import (  # noqa: E402
    compile_default_tag_relationships,
)
from core.knowledge_relationships import KnowledgeRelationship  # noqa: E402

VALID_VARIANT_TYPES = {"outfit", "ascension", "class_variant", "form"}
IDENTITY_VARIANT_TYPES = VALID_VARIANT_TYPES - {"outfit"}


def _normalized(value: Any) -> str:
    return " ".join(str(value or "").replace("_", " ").casefold().split())


def _without_representative(values, representative: str, aliases=()) -> list[str]:
    representative_keys = {
        _normalized(value) for value in (representative, *aliases) if _normalized(value)
    }
    return [
        str(value) for value in values or ()
        if str(value).strip() and _normalized(value) not in representative_keys
    ]


def _read(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}.")
    return value


def _write(path: Path, payload: dict[str, Any]) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _by_id(payload: dict[str, Any], key: str) -> dict[str, dict[str, Any]]:
    rows = payload.get(key, [])
    if not isinstance(rows, list):
        raise ValueError(f"Expected {key!r} to be a list.")
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict) or not str(row.get("id") or ""):
            raise ValueError(f"Every {key} row must have a stable ID.")
        row_id = str(row["id"])
        if row_id in result:
            raise ValueError(f"Duplicate {key} stable ID: {row_id}")
        result[row_id] = row
    return result


def _review_link(
    review: dict[str, Any], review_source: dict[str, Any],
) -> dict[str, Any]:
    return {
        "status": "reviewed",
        "source": str(review_source.get("name") or ""),
        "source_version": str(review_source.get("version") or ""),
        "qualifiers": [str(value) for value in review.get("qualifiers", [])],
    }


def _knowledge_tag(
    review: dict[str, Any], review_source: dict[str, Any],
) -> dict[str, Any]:
    return {
        "tag_id": str(review["variant_id"]),
        "status": "reviewed",
        "basis": "reviewed_character_variant_manifest",
        "source": str(review_source.get("name") or ""),
        "source_version": str(review_source.get("version") or ""),
    }


def _outfit_collection(
    character: dict[str, Any],
    base: dict[str, Any],
    review: dict[str, Any],
    review_source: dict[str, Any],
) -> dict[str, Any]:
    variant_tag = str(review["variant_tag"])
    descriptions = [str(value) for value in character.get("plain_language", [])]
    style_tags = list(dict.fromkeys(
        str(value)
        for value in [
            *character.get("default_tags", []),
            *character.get("original_style_tags", []),
        ]
        if str(value).strip()
    ))
    represented = {
        "id", "name", "series_id", "aliases", "sdxl_tags", "plain_language",
        "default_tags", "original_style_tags", "knowledge_tag",
    }
    legacy = {
        key: json.loads(json.dumps(value))
        for key, value in character.items()
        if key not in represented and value not in (None, "", [], {})
    }
    result: dict[str, Any] = {
        "id": str(review["variant_id"]),
        "name": variant_tag,
        "character_ids": [str(review["base_character_id"])],
        "series_id": str(review["source_id"]),
        "aliases": [str(value) for value in character.get("aliases", [])],
        "sdxl_tags": _without_representative(
            character.get("sdxl_tags", []), variant_tag,
        ),
        "plain_language": descriptions,
        "style_tags": style_tags,
        "notes": (
            "Reviewed outfit collection for "
            f"{str(base.get('name') or review['base_character_id'])}."
        ),
        "knowledge_tag": _knowledge_tag(review, review_source),
        "relationship_review": _review_link(review, review_source),
    }
    if legacy:
        result["legacy_character_fields"] = legacy
    return result


def _existing_outfit_collection(
    outfit: dict[str, Any],
    base: dict[str, Any],
    review: dict[str, Any],
    review_source: dict[str, Any],
) -> dict[str, Any]:
    result = json.loads(json.dumps(outfit))
    result.pop("variant_type", None)
    result.update({
        "id": str(review["variant_id"]),
        "name": str(review["variant_tag"]),
        "character_ids": [str(review["base_character_id"])],
        "series_id": str(review["source_id"]),
        "knowledge_tag": _knowledge_tag(review, review_source),
        "relationship_review": _review_link(review, review_source),
    })
    if not str(result.get("notes") or "").startswith("Reviewed outfit collection"):
        result["notes"] = (
            "Reviewed outfit collection for "
            f"{str(base.get('name') or review['base_character_id'])}."
        )
    return result


def _identity_variation(
    character: dict[str, Any] | None,
    outfit: dict[str, Any] | None,
    review: dict[str, Any],
    review_source: dict[str, Any],
) -> dict[str, Any]:
    if character is not None:
        result = json.loads(json.dumps(character))
    elif outfit is not None:
        legacy = outfit.get("legacy_character_fields")
        legacy = json.loads(json.dumps(legacy)) if isinstance(legacy, dict) else {}
        result = {
            "id": str(review["variant_id"]),
            "name": str(review["variant_tag"]),
            "series_id": str(review["source_id"]),
            "aliases": [str(value) for value in outfit.get("aliases", [])],
            "default_tags": [],
            "sdxl_tags": [],
            "plain_language": [str(value) for value in outfit.get("plain_language", [])],
            "original_style_tags": [str(value) for value in outfit.get("style_tags", [])],
            "identity_type": str(legacy.pop("identity_type", "canonical") or "canonical"),
            "origin_label": str(legacy.pop("origin_label", "") or ""),
            "creator": str(legacy.pop("creator", "") or ""),
            "tag_associations": [
                dict(value) for value in legacy.pop("tag_associations", [])
                if isinstance(value, dict)
            ],
        }
        result.update(legacy)
    else:
        raise ValueError(
            f"Reviewed identity variation {review['variant_id']} is missing from both typed stores."
        )
    result.update({
        "id": str(review["variant_id"]),
        "name": str(review["variant_tag"]),
        "series_id": str(review["source_id"]),
        "base_character_id": str(review["base_character_id"]),
        "variant_type": str(review["variant_type"]),
        "knowledge_tag": _knowledge_tag(review, review_source),
        "relationship_review": _review_link(review, review_source),
    })
    return result


def apply_reviewed(defaults: Path, *, write: bool = True) -> dict[str, int]:
    defaults = Path(defaults)
    review_path = defaults / "character_variant_reviews.json"
    characters_path = defaults / "characters.json"
    outfits_path = defaults / "outfits.json"
    series_path = defaults / "series.json"
    relationships_path = defaults / "relationships.json"
    tags_path = defaults / "community_tags.json"
    review_payload = _read(review_path)
    series_payload = _read(series_path)
    characters_payload = _read(characters_path)
    outfits_payload = _read(outfits_path)
    tags_payload = _read(tags_path)
    canonical_relationships = tuple(
        KnowledgeRelationship.from_dict(item)
        for item in _read(relationships_path).get("relationships", ())
        if isinstance(item, dict)
    )
    characters_payload["characters"] = character_record_compatibility_payloads(
        "character",
        (
            item for item in characters_payload.get("characters", ())
            if isinstance(item, dict)
        ),
        canonical_relationships,
    )
    outfits_payload["outfits"] = character_record_compatibility_payloads(
        "outfit",
        (
            item for item in outfits_payload.get("outfits", ())
            if isinstance(item, dict)
        ),
        canonical_relationships,
    )

    reviews = review_payload.get("reviews", [])
    if not isinstance(reviews, list) or not reviews:
        raise ValueError("The reviewed character-variant manifest is empty.")
    review_source = review_payload.get("source")
    if not isinstance(review_source, dict) or not review_source.get("name") or not review_source.get("version"):
        raise ValueError("The reviewed character-variant manifest needs a source name and version.")

    characters = _by_id(characters_payload, "characters")
    outfits = _by_id(outfits_payload, "outfits")
    tags = _by_id(tags_payload, "tags")
    seen: set[str] = set()
    changed = 0
    for record in (*characters.values(), *outfits.values()):
        components = record.get("sdxl_tags", [])
        cleaned_components = _without_representative(
            components, str(record.get("name") or ""), record.get("aliases", []),
        )
        if components != cleaned_components:
            record["sdxl_tags"] = cleaned_components
            if "default_tags" in record:
                record["default_tags"] = _without_representative(
                    record.get("default_tags", []), str(record.get("name") or ""),
                    record.get("aliases", []),
                )
            changed += 1
    for outfit in outfits.values():
        if "variant_type" in outfit:
            del outfit["variant_type"]
            changed += 1
    for review in reviews:
        if not isinstance(review, dict):
            raise ValueError("Every character-variant review must be an object.")
        variant_id = str(review.get("variant_id") or "")
        base_id = str(review.get("base_character_id") or "")
        source_id = str(review.get("source_id") or "")
        variant_tag = str(review.get("variant_tag") or "")
        variant_type = str(review.get("variant_type") or "")
        if not variant_id or variant_id in seen:
            raise ValueError(f"Missing or duplicate reviewed variant ID: {variant_id!r}")
        seen.add(variant_id)
        if review.get("status") != "reviewed":
            raise ValueError(f"Variant {variant_id} is not explicitly reviewed.")
        if variant_type not in VALID_VARIANT_TYPES:
            raise ValueError(f"Variant {variant_id} has an unsupported type: {variant_type}")
        base = characters.get(base_id)
        if base is None:
            raise ValueError(f"Variant {variant_id} references missing base character {base_id}.")
        if str(base.get("series_id") or "") != source_id:
            raise ValueError(f"Variant {variant_id} and base {base_id} do not share one Character Source.")
        tag = tags.get(variant_id)
        base_tag = tags.get(base_id)
        if tag is None or str(tag.get("display") or "") != variant_tag:
            raise ValueError(f"Variant {variant_id} has no exact shipped SDXL Tag.")
        if base_tag is None:
            raise ValueError(f"Variant {variant_id} references missing base SDXL Tag {base_id}.")

        character = characters.get(variant_id)
        existing_outfit = outfits.get(variant_id)
        if character is not None and existing_outfit is not None:
            raise ValueError(f"Variant {variant_id} exists in both typed stores before review is applied.")
        existing = character if character is not None else existing_outfit
        if existing is None:
            raise ValueError(f"Reviewed variant {variant_id} is missing from both typed stores.")
        if str(existing.get("name") or "") != variant_tag:
            raise ValueError(f"Variant {variant_id} does not match its reviewed spelling.")
        if str(existing.get("series_id") or "") != source_id:
            raise ValueError(f"Variant {variant_id} does not match its reviewed Character Source.")

        if variant_type == "outfit":
            desired_outfit = (
                _outfit_collection(character, base, review, review_source)
                if character is not None
                else _existing_outfit_collection(existing_outfit, base, review, review_source)
            )
            if existing_outfit != desired_outfit:
                outfits[variant_id] = desired_outfit
                changed += 1
            if variant_id in characters:
                del characters[variant_id]
                changed += 1
        else:
            desired_character = _identity_variation(
                character, existing_outfit, review, review_source,
            )
            if character != desired_character:
                characters[variant_id] = desired_character
                changed += 1
            if variant_id in outfits:
                del outfits[variant_id]
                changed += 1

        relations = tag.setdefault("relations", {})
        if not isinstance(relations, dict):
            raise ValueError(f"Variant Tag {variant_id} has invalid relationships.")
        provenance = tag.setdefault("provenance", [])
        if not isinstance(provenance, list):
            raise ValueError(f"Variant Tag {variant_id} has invalid provenance.")
        relationship_provenance = {
            "source": str(review_source["name"]),
            "source_version": str(review_source["version"]),
            "classification_confidence": 1.0,
            "reviewed_relationship": {
                "base_tag_id": base_id,
                "variant_type": variant_type,
            },
        }
        desired_category = "character_outfit" if variant_type == "outfit" else "character_identity"
        if tag.get("category") != desired_category:
            tag["category"] = desired_category
            changed += 1
        if relations.get("parent") != base_id:
            relations["parent"] = base_id
            changed += 1
        if relationship_provenance not in provenance:
            provenance.append(relationship_provenance)
            changed += 1

    characters_payload["characters"] = sorted(
        characters.values(), key=lambda item: str(item.get("name") or "").casefold(),
    )
    characters_payload["schema_version"] = max(
        5, int(characters_payload.get("schema_version", 0) or 0),
    )
    outfits_payload["schema_version"] = 3
    outfits_payload["outfits"] = sorted(
        outfits.values(), key=lambda item: str(item.get("name") or "").casefold(),
    )
    # Preserve the compiler's stable source order; only reviewed records change.
    tags_payload["tags"] = list(tags.values())
    compilation = compile_default_tag_relationships(
        defaults,
        ROOT / "tools" / "tag-semantic-audits",
        ROOT / "tools" / "tag-identity-reviews"
        / "km04_identity_reconciliation_001.json",
        community_payload=tags_payload,
        series_payload=series_payload,
        characters_payload=characters_payload,
        outfits_payload=outfits_payload,
    )
    compiled_relationships = tuple(
        KnowledgeRelationship.from_dict(item)
        for item in compilation.payload.get("relationships", ())
        if isinstance(item, dict)
    )
    series_payload, characters_payload, outfits_payload = (
        retire_shipped_character_projection_payloads(
            series_payload,
            characters_payload,
            outfits_payload,
            compiled_relationships,
        )
    )
    if write:
        _write(series_path, series_payload)
        _write(characters_path, characters_payload)
        _write(outfits_path, outfits_payload)
        _write(tags_path, tags_payload)
        _write(relationships_path, compilation.payload)
    return {
        "reviewed": len(reviews),
        "changed_fields_or_records": changed,
        "characters": len(characters),
        "outfits": len(outfits),
    }
def main() -> int:
    parser = argparse.ArgumentParser(
        description="Apply the explicit shipped character-variant review manifest.",
    )
    parser.add_argument("--defaults", type=Path, default=ROOT / "data" / "defaults")
    parser.add_argument("--check", action="store_true", help="Validate without writing.")
    args = parser.parse_args()
    result = apply_reviewed(args.defaults, write=not args.check)
    print(json.dumps({"mode": "check" if args.check else "apply", **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
