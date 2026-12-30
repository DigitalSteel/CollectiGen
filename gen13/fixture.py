"""Source-synthetic reviewed-evidence scope for GEN-13.

Nothing here reads a real library, image, model, prompt history or signed
artefact. Every row is authored synthetic evidence with an explicit origin,
state and owner attribution so the proposal engine can prove the boundaries
that matter: reviewed pixels are not generated pixels, a popularity count is
not Image Knowledge, and an owner's evidence is not image-wide co-occurrence.

The canonical Character/Outfit records are held in the same approval-gated
store shape the ASSIST-05 delivery uses, so the existing transaction, stale
guard, backup, atomic commit, read-back and undo are reused verbatim.
"""
from __future__ import annotations

import json
from pathlib import Path

from assist05 import fixture as assist_fixture


SCOPE = dict(assist_fixture.SCOPE)

# Only reviewed, current sources in an eligible named library count as support.
ELIGIBLE_ROLES = {"network-shared", "cloud-synced", "removable-archive"}
EXCLUDED_ROLES = {"local-only", "unclassified"}
ADMITTED_ORIGIN = "reviewed_image"
ADMITTED_STATE = "reviewed"
NON_KNOWLEDGE_ORIGINS = {"generated_pixel", "generated_prompt", "popularity"}

# Field folders. Identity traits, outfit items, the plain-language description
# and the optional scene/pose/style bucket never share a candidate list.
FIELD_FOLDERS = {
    "identity_traits": "identity_traits",
    "outfit_items": "outfit_items",
    "description": "description_excerpts",
    "scene": "optional",
    "pose": "optional",
    "style": "optional",
}
RECORD_FIELD = {
    "identity_traits": "sdxl_tags",
    "outfit_items": "outfit_items",
    "description": "plain_language_description",
    "scene": "scene",
    "pose": "pose",
    "style": "style",
}

RECORDS = [
    {
        "id": "char-selene", "record_kind": "character", "name": "Selene",
        "library_role": "network-shared", "library_id": SCOPE["library_id"],
        "cohort_id": SCOPE["cohort_id"], "destination_id": SCOPE["destination_id"],
        "sdxl_tags": ["long silver hair"], "outfit_items": ["silver circlet"],
        "plain_language_description": "A calm woman with long silver hair.",
        "scene": "", "pose": "", "style": "", "version": 1,
    },
    {
        "id": "char-lyra", "record_kind": "character", "name": "Lyra",
        "library_role": "network-shared", "library_id": SCOPE["library_id"],
        "cohort_id": SCOPE["cohort_id"], "destination_id": SCOPE["destination_id"],
        "sdxl_tags": ["dark braided hair"], "outfit_items": ["travel cloak"],
        "plain_language_description": "A traveller with dark braided hair.",
        "scene": "", "pose": "", "style": "", "version": 1,
    },
    {
        "id": "outfit-moonlit", "record_kind": "outfit", "name": "Moonlit ceremonial",
        "library_role": "cloud-synced", "library_id": SCOPE["library_id"],
        "cohort_id": SCOPE["cohort_id"], "destination_id": SCOPE["destination_id"],
        "sdxl_tags": ["ceremonial silver", "moon embroidery"], "outfit_items": ["silver circlet"],
        "plain_language_description": "Ceremonial silver cloth with moon embroidery.",
        "scene": "", "pose": "", "style": "", "version": 1,
    },
]


def _row(image_id, owner_kind, owner_id, source_type, field, text, *,
         origin=ADMITTED_ORIGIN, state=ADMITTED_STATE, role="network-shared",
         library_id=None, cohort_id=None, note=""):
    return {
        "image_id": image_id,
        "origin": origin,
        "state": state,
        "library_role": role,
        "library_id": library_id or SCOPE["library_id"],
        "cohort_id": cohort_id or SCOPE["cohort_id"],
        "owner_kind": owner_kind,
        "owner_id": owner_id,
        "source_type": source_type,
        "field": field,
        "text": text,
        "note": note,
    }


# Character Selene: a clear majority variant, a conflicting minority variant,
# a description excerpt, an outfit-item candidate, and a real gap (pose).
SELENE_ROWS = [
    _row("ev01", "character", "char-selene", "owner_tag", "identity_traits", "long silver hair"),
    _row("ev02", "character", "char-selene", "owner_tag", "identity_traits", "long silver hair"),
    _row("ev03", "character", "char-selene", "image_tag", "identity_traits", "long silver hair"),
    _row("ev04", "character", "char-selene", "owner_tag", "identity_traits", "short silver hair"),
    _row("ev05", "character", "char-selene", "description", "description", "a calm woman with silver hair"),
    _row("ev06", "character", "char-selene", "description", "description", "a calm woman with silver hair"),
    _row("ev01", "character", "char-selene", "image_tag", "outfit_items", "silver circlet"),
    _row("ev02", "character", "char-selene", "image_tag", "outfit_items", "silver circlet"),
    _row("ev04", "character", "char-selene", "image_tag", "outfit_items", "gold circlet"),
    _row("ev03", "character", "char-selene", "image_tag", "scene", "moonlit courtyard"),
    _row("ev03", "character", "char-selene", "image_tag", "style", "soft painterly"),
]

# A second subject proves owner-specific evidence is never pooled: these rows
# must not raise Selene's counts or create Selene candidates.
LYRA_ROWS = [
    _row("ev10", "character", "char-lyra", "owner_tag", "identity_traits", "dark braided hair"),
    _row("ev11", "character", "char-lyra", "owner_tag", "identity_traits", "dark braided hair"),
    _row("ev10", "character", "char-lyra", "image_tag", "outfit_items", "travel cloak"),
    _row("ev11", "character", "char-lyra", "description", "description", "a traveller in a cloak"),
]

# Outfit owner with its own distinct support and a conflicting variant.
OUTFIT_ROWS = [
    _row("ev20", "outfit", "outfit-moonlit", "owner_tag", "outfit_items", "moon embroidery"),
    _row("ev21", "outfit", "outfit-moonlit", "owner_tag", "outfit_items", "moon embroidery"),
    _row("ev22", "outfit", "outfit-moonlit", "image_tag", "outfit_items", "sun embroidery"),
    _row("ev20", "outfit", "outfit-moonlit", "description", "description", "ceremonial silver cloth"),
    _row("ev21", "outfit", "outfit-moonlit", "image_tag", "style", "ceremonial"),
]

# Rows that must never become confirmed Image Knowledge or owner support.
EXCLUDED_ROWS = [
    _row("ev30", "character", "char-selene", "generated_prompt", "identity_traits", "neon wings",
         origin="generated_prompt", note="generated prompt text is not reviewed evidence"),
    _row("ev31", "character", "char-selene", "generated_pixel", "identity_traits", "crimson eyes",
         origin="generated_pixel", note="generated pixels are not Image Knowledge"),
    _row("ev32", "character", "char-selene", "popularity", "identity_traits", "popular hair",
         origin="popularity", note="popularity is not Image Knowledge"),
    _row("ev33", "character", "char-selene", "owner_tag", "identity_traits", "unreviewed detail",
         state="unreviewed", note="not yet reviewed"),
    _row("ev34", "character", "char-selene", "owner_tag", "identity_traits", "stale detail",
         state="stale", note="evidence went stale"),
    _row("ev35", "character", "char-selene", "owner_tag", "identity_traits", "local-only detail",
         role="local-only", note="Local Only library is outside ordinary scope"),
    _row("ev36", "character", None, "image_tag", "identity_traits", "image-wide blue",
         note="image-wide co-occurrence is not attributed to any owner"),
]

ROWS = SELENE_ROWS + LYRA_ROWS + OUTFIT_ROWS + EXCLUDED_ROWS

EVIDENCE = {
    "schema_version": 1,
    "fixture": "gen13-reviewed-evidence-v1",
    "source_synthetic": True,
    "admitted_origin": ADMITTED_ORIGIN,
    "admitted_state": ADMITTED_STATE,
    "non_knowledge_origins": sorted(NON_KNOWLEDGE_ORIGINS),
    "rows": ROWS,
}


def build(root: Path) -> Path:
    """Create a fresh GEN-13 fixture root; refuse to overwrite one."""
    root = Path(root).resolve()
    if root.exists():
        raise FileExistsError(f"Fixture root already exists: {root}")
    root.mkdir(parents=True)
    (root / "records.json").write_bytes(assist_fixture.canonical(RECORDS))
    (root / "scope.json").write_bytes(assist_fixture.canonical(SCOPE))
    (root / "reviewed_evidence.json").write_bytes(assist_fixture.canonical(EVIDENCE))
    manifest = {
        "schema_version": 1,
        "fixture": "gen13-reviewed-evidence-v1",
        "source_synthetic": True,
        "records_sha256": assist_fixture.sha256((root / "records.json").read_bytes()),
        "evidence_sha256": assist_fixture.sha256((root / "reviewed_evidence.json").read_bytes()),
        "note": "Synthetic reviewed evidence only. No real library, pixels, prompts or popularity.",
    }
    (root / "manifest.json").write_bytes(assist_fixture.canonical(manifest))
    return root


def canonical(value: object) -> bytes:
    return assist_fixture.canonical(value)
