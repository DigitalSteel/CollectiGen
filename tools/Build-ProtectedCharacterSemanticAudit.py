#!/usr/bin/env python3
"""Build the reviewed protected-character Meaning & Usage audit cohort."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.default_sync import load_effective_tag_defaults
from core.character_projection_storage import character_record_compatibility_payloads
from core.knowledge_relationships import KnowledgeRelationship
from core.tag_collection import normalize_tag


AUDIT_DIR = ROOT / "tools" / "tag-semantic-audits"
TARGET = AUDIT_DIR / "km04_protected_character_notes_001.json"
DEFAULTS = ROOT / "data" / "defaults"
REVIEWED_AT = "2026-08-18T00:00:00+00:00"
SOURCE_VERSION = "2026-08-18 / Danbooru export 2026-04-28"

DUPLICATE_TARGETS = {
    "annie leonhardt": "annie leonhart",
    "christa renz": "krista lenz",
    "d. va (overwatch)": "d.va (overwatch)",
    "gawr gura (vtuber)": "gawr gura",
    "glaceon (pokemon)": "glaceon",
    "kamado tanjirou (demon slayer)": "kamado tanjirou",
    "leafeon (pokemon)": "leafeon",
    "lucy heartfilia (fairy tail)": "lucy heartfilia",
}


def _reviewed_by_this_cohort(tag: dict) -> bool:
    return any(
        isinstance(item, dict)
        and item.get("source_version") == "km04_protected_character_notes_001"
        for item in tag.get("provenance", ())
    )


def _load_records(filename: str, key: str) -> list[dict]:
    payload = json.loads((DEFAULTS / filename).read_text(encoding="utf-8"))
    return [item for item in payload.get(key, ()) if isinstance(item, dict)]


def _index(records: list[dict]) -> tuple[dict[str, dict], dict[str, dict]]:
    by_id = {str(item["id"]): item for item in records}
    by_name: dict[str, dict] = {}
    for item in records:
        name = normalize_tag(str(item.get("name") or ""))
        if name and name not in by_name:
            by_name[name] = item
    return by_id, by_name


def _linked(tag: dict, by_id: dict[str, dict], by_name: dict[str, dict]) -> dict | None:
    return by_id.get(str(tag.get("id") or "")) or by_name.get(
        normalize_tag(str(tag.get("display") or ""))
    )


def _wiki_url(display: str) -> str:
    title = display.replace(" ", "_")
    return "https://safebooru.donmai.us/wiki_pages/" + quote(title, safe="")


def _basis(display: str, name: str, summary: str, *, linked: bool) -> dict:
    return {
        "kind": (
            "reviewed_multi_source_evidence"
            if linked
            else "reviewed_external_evidence"
        ),
        "name": name,
        "version": SOURCE_VERSION,
        "url": _wiki_url(display),
        "summary": summary,
    }


def _series_name(series_id: str | None, series_by_id: dict[str, dict]) -> str:
    record = series_by_id.get(str(series_id or ""))
    return str(record.get("name") or "") if record else ""


def _character_note(
    display: str,
    record: dict | None,
    characters_by_id: dict[str, dict],
    series_by_id: dict[str, dict],
) -> tuple[str, dict]:
    duplicate_target = DUPLICATE_TARGETS.get(normalize_tag(display))
    if duplicate_target:
        note = (
            f"Compatibility duplicate spelling for {duplicate_target}. Preserve imported "
            "evidence and historical lookup only; use the maintained identity for image "
            "identification, suggestions, training output, and generation prompts while the "
            "two stable records await recoverable merge review."
        )
        return note, _basis(
            display,
            "Character identity duplicate review",
            f"The imported spelling resolves to the same source-scoped identity as {duplicate_target}; stable histories still require recoverable comparison.",
            linked=False,
        )

    if normalize_tag(display) == "mod3 (girls' frontline)":
        note = (
            "A Girls' Frontline character is shown in the source's MOD3 or Neural Upgrade "
            "design state. Apply it only with a supported upgraded character design; it is "
            "not a character identity by itself and does not select the character, exact "
            "equipment, pose, or visible component traits."
        )
        return note, _basis(
            display,
            "Girls' Frontline MOD3 identity-boundary review",
            "The label is a reusable canonical-alternate state shared by multiple character identities rather than one character.",
            linked=False,
        )

    if record is None:
        note = (
            f"{display} is a source-scoped fictional identity preserved from the reviewed "
            "community vocabulary. Apply it only when the exact named character, creature, "
            "or form is supported by recognizable design or trusted source context; similar "
            "traits, literal words, or art style alone are insufficient. Keep outfit and "
            "visible trait Tags separate for target-specific training."
        )
        return note, _basis(
            display,
            "Community character-identity review",
            "The exact community identity is retained conservatively without inventing an unverified typed-record link or visible traits.",
            linked=False,
        )

    series = _series_name(record.get("series_id"), series_by_id)
    base = characters_by_id.get(str(record.get("base_character_id") or ""))
    variant = str(record.get("variant_type") or "").replace("_", " ").strip()
    if base is not None:
        source = f" from {series}" if series else ""
        kind = f" {variant}" if variant else " variant"
        note = (
            f"{display} is the reviewed{kind} identity of {base['name']}{source}. Apply "
            "only when this exact canonical form is supported by recognizable design or "
            "trusted source context; the broader character, another form, a similar outfit, "
            "or one shared trait is insufficient. Keep visible traits separate for "
            "target-specific training."
        )
    else:
        source = f" from {series}" if series else ""
        note = (
            f"{display} is a reviewed source-scoped fictional identity{source}. Apply only "
            "when this exact character, creature, named object, or canonical form is "
            "supported by recognizable design or trusted source context; similar traits, a "
            "related character, literal words, or art style alone are insufficient. Keep "
            "outfit and visible trait Tags separate for target-specific training."
        )
    return note, _basis(
        display,
        "Shipped Character Knowledge bridge and community identity",
        "The protected Tag has a collision-free stable match to the shipped typed Character Knowledge record; source and visible traits remain separate evidence.",
        linked=True,
    )


def _outfit_category(display: str) -> str:
    key = normalize_tag(display)
    if key == "power suit (metroid)":
        return "armor"
    if key == "sailor swimsuit (idolmaster)":
        return "swimsuit"
    if key in {"alternate costume", "official alternate costume"}:
        return "alternate"
    if key in {"adapted costume", "adapted uniform", "embellished costume"}:
        return "modifications"
    if "uniform" in key:
        return "subject_occupation"
    return "clothing_2"


def _unlinked_outfit_note(display: str) -> str:
    key = normalize_tag(display)
    if key == "cosplay":
        return (
            "A subject visibly dresses to imitate a fictional character or other recognized "
            "identity. Costume-like clothing alone is insufficient without the recognizable "
            "design intent; this Tag describes the cosplay presentation, not the imitated "
            "character's actual identity. Keep garment components separate for training."
        )
    if "(cosplay)" in key:
        subject = display.rsplit(" (cosplay)", 1)[0]
        return (
            f"A subject visibly cosplays as {subject} using a recognizable imitation of that "
            "identity's design. Do not assign the imitated character identity to the wearer, "
            "and do not infer this exact cosplay from one similar garment or accessory. Keep "
            "the actual wearer and garment components separate for training."
        )
    if key == "adapted uniform":
        return (
            "A recognizable uniform is visibly modified to fit a different wearer, body plan, "
            "or presentation while retaining the source design. The adaptation does not "
            "establish role, affiliation, species, or exact component changes."
        )
    if "school uniform" in key or "academy uniform" in key:
        return (
            f"The distinctive institutional uniform design identified as {display} is visibly "
            "worn. Use this exact uniform only when its recognizable construction or trusted source context is "
            "supported; a generic school uniform, student presence, similar colors, or a "
            "school setting alone is insufficient."
        )
    if "military uniform" in key:
        return (
            f"The distinctive military uniform design identified as {display} is visibly worn. "
            "Use it only when recognizable construction or trusted "
            "source context is supported; generic military clothing, rank, affiliation, "
            "nationality, and combat activity remain separate."
        )
    if "uniform" in key:
        return (
            f"The distinctive named uniform design identified as {display} is visibly worn. "
            "Use it only when recognizable construction or trusted source context is supported; a "
            "generic uniform, role, affiliation, activity, and setting remain separate facts."
        )
    if key == "alternate costume":
        return (
            "A known character wears a costume different from their established usual design. "
            "This requires trusted character comparison and does not identify the replacement "
            "garments, official provenance, occasion, or visible component traits."
        )
    if key == "official alternate costume":
        return (
            "Official source material depicts a known character in a costume different from "
            "their usual design. This requires trusted identity and official provenance; fan "
            "art imitation, generic cosplay, and the component garments remain separate."
        )
    if key == "adapted costume":
        return (
            "A recognizable costume is visibly adapted to a different wearer, body plan, or "
            "presentation while retaining the source design. Do not infer the exact "
            "adaptation, character identity, species, or component garments without separate "
            "evidence."
        )
    if key == "embellished costume":
        return (
            "A costume has conspicuous added decoration beyond its ordinary design. Apply only "
            "when both the costume and extra ornamentation are visible; the exact costume, "
            "materials, motifs, and official status require separate evidence."
        )
    if key == "power suit (metroid)":
        return (
            "The recognizable Power Suit armor design from Metroid is visibly worn or depicted. "
            "Use the exact armor identity rather than inferring Samus Aran, a specific suit "
            "upgrade, pose, weapon use, or every visible armor component."
        )
    if key == "sailor swimsuit (idolmaster)":
        return (
            "The recognizable sailor-themed swimsuit design from The Idolmaster is visibly "
            "worn. A generic sailor collar, school swimsuit, striped swimwear, character "
            "identity, and unrelated naval styling are insufficient."
        )
    if "costume" in key:
        return (
            f"A subject visibly wears or presents the {display} concept as a costume rather "
            "than being the depicted creature, role, or supernatural identity itself. Use an "
            "exact costume Tag only when the imitation is recognizable; component garments, "
            "species, character identity, and occasion remain separate."
        )
    return (
        f"{display} is a recognizable source-specific apparel design. Apply it only when the "
        "exact design is visibly supported; character identity, similar clothing, and one "
        "shared component are insufficient. Keep component garments and traits separate for "
        "target-specific training."
    )


def _outfit_note(
    display: str,
    record: dict | None,
    characters_by_id: dict[str, dict],
    series_by_id: dict[str, dict],
) -> tuple[str, dict]:
    if record is None:
        return _unlinked_outfit_note(display), _basis(
            display,
            "Community costume and uniform vocabulary review",
            "The visible apparel concept is retained without inventing a typed Character Outfit owner; identity, role, and component traits remain separate.",
            linked=False,
        )
    owners = [
        str(characters_by_id[character_id].get("name") or "")
        for character_id in record.get("character_ids", ())
        if character_id in characters_by_id
    ]
    owner_text = " and ".join(owners)
    series = _series_name(record.get("series_id"), series_by_id)
    context = (
        f" for {owner_text} from {series}"
        if owner_text and series
        else f" for {owner_text}"
        if owner_text
        else f" from {series}"
        if series
        else ""
    )
    note = (
        f"{display} is the reviewed Character Outfit identity{context}. Apply only when this "
        "exact named design is visibly supported; character identity alone, another costume, "
        "similar clothing, or one shared accessory is insufficient. Keep component garments "
        "and visible traits separate for target-specific training."
    )
    return note, _basis(
        display,
        "Shipped Character Knowledge outfit bridge and community identity",
        "The protected Tag has a collision-free stable match to the shipped typed Character Outfit record and its reviewed owners or source.",
        linked=True,
    )


def build_payload() -> dict:
    effective = load_effective_tag_defaults(DEFAULTS)
    if effective.findings:
        raise RuntimeError("Effective Tag defaults have unresolved findings.")

    decided = set()
    for path in sorted(AUDIT_DIR.glob("*.json")):
        if path == TARGET:
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        decided.update(
            normalize_tag(str(item.get("tag") or ""))
            for item in payload.get("decisions", ())
            if isinstance(item, dict)
        )

    characters = _load_records("characters.json", "characters")
    outfits = _load_records("outfits.json", "outfits")
    series = _load_records("series.json", "series")
    relationships = tuple(
        KnowledgeRelationship.from_dict(item)
        for item in _load_records("relationships.json", "relationships")
    )
    characters = character_record_compatibility_payloads(
        "character", characters, relationships,
    )
    outfits = character_record_compatibility_payloads(
        "outfit", outfits, relationships,
    )
    characters_by_id, characters_by_name = _index(characters)
    outfits_by_id, outfits_by_name = _index(outfits)
    series_by_id = {str(item["id"]): item for item in series}

    tags = sorted(
        (
            item
            for item in effective.tags
            if (
                item.get("category") in {"character_identity", "character_outfit"}
                or _reviewed_by_this_cohort(item)
            )
            and normalize_tag(str(item.get("display") or "")) not in decided
        ),
        key=lambda item: (
            normalize_tag(str(item.get("display") or "")),
            str(item.get("id") or ""),
        ),
    )
    decisions = []
    for tag in tags:
        display = str(tag["display"])
        character_record = _linked(tag, characters_by_id, characters_by_name)
        outfit_record = _linked(tag, outfits_by_id, outfits_by_name)
        is_character = (
            tag.get("category") == "character_identity"
            or character_record is not None
            or normalize_tag(display) in DUPLICATE_TARGETS
            or normalize_tag(display) == "mod3 (girls' frontline)"
        )
        if is_character:
            record = character_record
            notes, research_basis = _character_note(
                display, record, characters_by_id, series_by_id
            )
            category = "character_identity"
            if normalize_tag(display) in DUPLICATE_TARGETS:
                category = "uncategorized"
            elif normalize_tag(display) == "mod3 (girls' frontline)":
                category = "alternate"
        else:
            record = outfit_record
            notes, research_basis = _outfit_note(
                display, record, characters_by_id, series_by_id
            )
            category = (
                "character_outfit"
                if record is not None
                else _outfit_category(display)
            )
        decisions.append(
            {
                "tag": display,
                "category": category,
                "notes": notes,
                "research_basis": research_basis,
            }
        )

    identity_reviews = [
        {
            "tags": [source, target],
            "decision": "merge_candidate",
            "reason": (
                "Both records resolve to the same source-scoped fictional identity, but "
                "stable histories and Image Knowledge require recoverable comparison before "
                "consolidation."
            ),
        }
        for source, target in DUPLICATE_TARGETS.items()
    ]
    merge_candidates = [
        {
            "source": source,
            "target": target,
            "reason": (
                "Consolidate the duplicate character spelling after recoverable stable-ID and "
                "historical Image Knowledge review."
            ),
        }
        for source, target in DUPLICATE_TARGETS.items()
    ]
    return {
        "schema_version": 1,
        "cohort_id": "km04_protected_character_notes_001",
        "roadmap_id": "KM-04",
        "reviewed_at": REVIEWED_AT,
        "research_source": {
            "name": "Shipped Character Knowledge bridge plus Danbooru community identity vocabulary",
            "version": SOURCE_VERSION,
            "dataset_url": "https://huggingface.co/datasets/kierarkia/danbooru-wiki-2026",
            "wiki_page_base_url": "https://safebooru.donmai.us/wiki_pages/",
            "license": "WTFPL version 2 dataset plus reviewed CollectiGen structured identity records",
        },
        "selection": {
            "description": (
                "The complete remaining protected Character Identity and Character Outfit "
                "note boundary. Typed records receive source- and owner-aware usage notes; "
                "unlinked costumes and uniforms move to ordinary apparel semantics; broad "
                "MOD3 becomes a canonical alternate; and duplicate character spellings enter "
                "recoverable merge review."
            ),
            "effective_tag_count": len(effective.tags),
            "effective_family_count": len(tags),
            "ranked_tags": [],
            "family_companion_tags": sorted(set(DUPLICATE_TARGETS.values())),
            "missing_tag_additions": [],
            "source_less_tags": [],
            "zero_observation_tags": [],
        },
        "decisions": decisions,
        "relationships": [],
        "holds": [],
        "identity_reviews": identity_reviews,
        "merge_candidates": merge_candidates,
        "constraints": [],
        "allowed_dimensions": [],
        "modifier_values": [],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    payload = build_payload()
    rendered = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not TARGET.exists() or TARGET.read_text(encoding="utf-8") != rendered:
            print(f"Protected Character semantic audit is stale: {TARGET.relative_to(ROOT)}")
            return 1
        print(
            "Protected Character semantic audit is current: "
            f"{len(payload['decisions']):,} decisions and "
            f"{len(payload['merge_candidates']):,} merge candidates."
        )
        return 0

    temporary = TARGET.with_suffix(TARGET.suffix + ".tmp")
    temporary.write_text(rendered, encoding="utf-8")
    os.replace(temporary, TARGET)
    print(
        f"Wrote {TARGET.relative_to(ROOT)} with {len(payload['decisions']):,} decisions."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
