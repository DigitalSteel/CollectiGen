from __future__ import annotations

import importlib.util
import json
from functools import cache
from pathlib import Path

import pytest

from core.default_sync import (
    load_effective_tag_defaults,
    load_tag_default_compilation_source,
    resolve_effective_tag_defaults,
)
from core.default_tag_relationships import compile_default_tag_relationships
from core.category_registry import CategoryRegistry
from core.category_base_relationships import (
    category_base_compatibility_payload,
    category_base_relationship_index,
)
from core.related_tag_suggestions import RelatedTagSuggestionService
from core.relationship_store import RelationshipStore, validate_relationships
from core.reviewed_tag_semantics import (
    PLACEHOLDER_NOTES,
    REVIEWED_TAG_IDENTITY_RESOLUTION_SCHEMA,
    REVIEWED_TAG_SEMANTICS_SOURCE,
    REVIEWED_TAG_SEMANTICS_COMPILER,
    build_reviewed_tag_identity_merge_aliases,
    build_reviewed_tag_semantic_relationships,
    compile_reviewed_tag_semantic_defaults,
    load_reviewed_tag_identity_resolutions,
    load_reviewed_tag_semantic_audits,
    rank_reviewed_tag_semantic_candidates,
    reviewed_tag_identity_merge_plan,
    reviewed_tag_retirement_plan,
    reviewed_tag_retirement_guidance,
)
from core.tag_collection import normalize_tag
from core.tag_database import TagDatabase
from tools.public_source import sanitize_public_default


ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = ROOT / "data" / "defaults"
AUDITS = ROOT / "tools" / "tag-semantic-audits"
IDENTITY_RESOLUTIONS = (
    ROOT
    / "tools"
    / "tag-identity-reviews"
    / "km04_identity_reconciliation_001.json"
)


def _maintainer_tool_or_skip(name: str) -> Path:
    path = ROOT / "tools" / name
    if path.is_file():
        return path
    assert (ROOT / "public-source.json").is_file()
    pytest.skip(f"{name} is intentionally absent from sanitized public source")


@cache
def _effective_tag_payload() -> str:
    # Shipped defaults are immutable within this module. Cache only their
    # serialized input; every test still owns fresh records and storage.
    effective = load_effective_tag_defaults(DEFAULTS)
    assert not effective.findings
    return json.dumps(
        {
            "schema_version": TagDatabase.SCHEMA_VERSION,
            "tags": list(effective.tags),
            "merge_rules": [],
            "removed_tag_ids": sorted(effective.removed_tag_ids),
            "merged_tag_ids": effective.merged_tag_ids,
        },
        ensure_ascii=False,
    )


def _effective_tags(tmp_path: Path) -> TagDatabase:
    path = tmp_path / "tags.json"
    path.write_text(_effective_tag_payload(), encoding="utf-8")
    return TagDatabase(path)


def _effective_categories(tmp_path: Path) -> CategoryRegistry:
    categories = CategoryRegistry(
        DEFAULTS / "categories.json", tmp_path / "categories.json",
    )
    categories.configure_category_base_authority(
        RelationshipStore(DEFAULTS / "relationships.json").relationships.values()
    )
    return categories


def _effective_category_payloads(tmp_path: Path) -> dict[str, dict]:
    categories = _effective_categories(tmp_path)
    relationship_index = category_base_relationship_index(
        RelationshipStore(DEFAULTS / "relationships.json").relationships.values()
    )
    return {
        item.id: category_base_compatibility_payload(item, relationship_index)
        for item in categories.categories.values()
    }


def test_reviewed_identity_resolutions_account_for_every_merge_candidate():
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    corrections = {
        normalize_tag(str(decision["tag"])): normalize_tag(
            str(decision["canonical_name"])
        )
        for audit in audits
        for decision in audit.get("decisions", ())
        if decision.get("canonical_name")
    }
    candidates = {
        tuple(
            sorted(
                corrections.get(normalize_tag(value), normalize_tag(value))
                for value in review["tags"]
            )
        )
        for audit in audits
        for review in audit.get("identity_reviews", ())
        if review["decision"] == "merge_candidate"
    }
    resolutions = load_reviewed_tag_identity_resolutions(IDENTITY_RESOLUTIONS)
    assert len(candidates) == len(resolutions) == 140
    assert {tuple(sorted(item["tags"])) for item in resolutions} == candidates
    assert {
        decision: sum(item["decision"] == decision for item in resolutions)
        for decision in ("merge_approved", "keep_separate", "compatibility_only")
    } == {
        "merge_approved": 97,
        "keep_separate": 28,
        "compatibility_only": 15,
    }
    by_pair = {tuple(sorted(item["tags"])): item for item in resolutions}
    assert by_pair[("hairclip", "hairpin")]["decision"] == "keep_separate"
    assert by_pair[("jaguar print", "leopard print")]["decision"] == "keep_separate"
    assert by_pair[("light blue eyes", "pale blue eyes")]["canonical"] == (
        "pale blue eyes"
    )
    assert (
        by_pair[("serval (kemono friends)", "serval print")]["decision"]
        == "keep_separate"
    )
    assert (
        by_pair[("cum on boy", "cum on male")]["decision"]
        == "compatibility_only"
    )
    assert (
        by_pair[("futa without pussy", "newhalf")]["decision"]
        == "compatibility_only"
    )
    assert by_pair[("legs on another's shoulders", "legs on shoulders")]["canonical"] == (
        "legs on another's shoulders"
    )


def test_reviewed_identity_resolutions_fail_closed_on_invalid_endpoint(tmp_path):
    path = tmp_path / "identity-resolutions.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": REVIEWED_TAG_IDENTITY_RESOLUTION_SCHEMA,
                "roadmap_id": "KM-04",
                "cohort_id": "test",
                "reviewed_at": "2026-08-17",
                "resolutions": [
                    {
                        "tags": ["legacy spelling", "canonical spelling"],
                        "decision": "merge_approved",
                        "canonical": "third identity",
                        "reason": "The selected canonical identity must be one of the reviewed pair endpoints.",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="requires one canonical endpoint"):
        load_reviewed_tag_identity_resolutions(path)


def test_reviewed_semantic_cohorts_are_complete_and_current(tmp_path):
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    all_audits = audits
    assert [item["cohort_id"] for item in audits] == [
        "km04_high_observation_uncategorized_001",
        "km04_high_observation_uncategorized_002",
        "km04_high_observation_uncategorized_003",
        "km04_high_observation_uncategorized_004",
        "km04_high_observation_uncategorized_005",
        "km04_high_observation_uncategorized_006",
        "km04_high_observation_uncategorized_007",
        "km04_high_observation_uncategorized_008",
        "km04_high_observation_uncategorized_009",
        "km04_high_observation_uncategorized_010",
        "km04_high_observation_uncategorized_011",
        "km04_high_observation_uncategorized_012",
        "km04_high_observation_uncategorized_013",
        "km04_high_observation_uncategorized_014",
        "km04_high_observation_uncategorized_015",
        "km04_high_observation_uncategorized_016",
        "km04_high_observation_uncategorized_017",
        "km04_high_observation_uncategorized_018",
        "km04_high_observation_uncategorized_019",
        "km04_high_observation_uncategorized_020",
        "km04_high_observation_uncategorized_021",
        "km04_high_observation_uncategorized_022",
        "km04_high_observation_uncategorized_023",
        "km04_high_observation_uncategorized_024",
        "km04_high_observation_uncategorized_025",
        "km04_high_observation_uncategorized_026",
        "km04_high_observation_uncategorized_027",
        "km04_high_observation_uncategorized_028",
        "km04_high_observation_uncategorized_029",
        "km04_high_observation_uncategorized_030",
        "km04_high_observation_uncategorized_031",
        "km04_high_observation_uncategorized_032",
        "km04_high_observation_uncategorized_033",
        "km04_high_observation_uncategorized_034",
        "km04_high_observation_uncategorized_035",
        "km04_high_observation_uncategorized_036",
        "km04_high_observation_uncategorized_037",
        "km04_pre_alpha_intake_001",
        "km04_protected_character_notes_001",
        "km04_relationship_real_policy_001",
        "km04_semantic_canine_muzzle_001",
        "km04_semantic_color_variants_20260908",
        "km04_semantic_family_action_pose_second_pass_001",
        "km04_semantic_family_anatomy_second_pass_001",
        "km04_semantic_family_animal_001",
        "km04_semantic_family_animal_ears_001",
        "km04_semantic_family_apparel_equipment_second_pass_001",
        "km04_semantic_family_appearance_hair_makeup_second_pass_001",
        "km04_semantic_family_bangs_001",
        "km04_semantic_family_belt_001",
        "km04_semantic_family_bird_animals_second_pass_001",
        "km04_semantic_family_body_001",
        "km04_semantic_family_body_markings_001",
        "km04_semantic_family_bow_001",
        "km04_semantic_family_bra_underwear_001",
        "km04_semantic_family_canid_animals_second_pass_001",
        "km04_semantic_family_cape_cloak_001",
        "km04_semantic_family_clothing_accessories_001",
        "km04_semantic_family_clothing_bottoms_second_pass_001",
        "km04_semantic_family_clothing_state_second_pass_001",
        "km04_semantic_family_coat_001",
        "km04_semantic_family_color_001",
        "km04_semantic_family_composition_background_001",
        "km04_semantic_family_dress_001",
        "km04_semantic_family_earrings_001",
        "km04_semantic_family_expression_001",
        "km04_semantic_family_eyes_001",
        "km04_semantic_family_eyewear_001",
        "km04_semantic_family_face_001",
        "km04_semantic_family_feline_animals_second_pass_001",
        "km04_semantic_family_fish_animals_second_pass_001",
        "km04_semantic_family_food_001",
        "km04_semantic_family_footwear_001",
        "km04_semantic_family_fur_markings_001",
        "km04_semantic_family_general_apparel_001",
        "km04_semantic_family_gloves_001",
        "km04_semantic_family_grabbing_001",
        "km04_semantic_family_hair_color_001",
        "km04_semantic_family_hair_ornament_001",
        "km04_semantic_family_hair_style_001",
        "km04_semantic_family_hairband_headband_001",
        "km04_semantic_family_hat_001",
        "km04_semantic_family_headwear_hood_001",
        "km04_semantic_family_holding_001",
        "km04_semantic_family_horns_001",
        "km04_semantic_family_image_presentation_second_pass_001",
        "km04_semantic_family_image_style_lighting_time_001",
        "km04_semantic_family_invertebrate_animals_second_pass_001",
        "km04_semantic_family_jacket_001",
        "km04_semantic_family_kimono_001",
        "km04_semantic_family_legwear_001",
        "km04_semantic_family_leotard_001",
        "km04_semantic_family_location_001",
        "km04_semantic_family_mammal_animals_second_pass_001",
        "km04_semantic_family_neck_accessories_001",
        "km04_semantic_family_neckwear_001",
        "km04_semantic_family_objects_001",
        "km04_semantic_family_on_001",
        "km04_semantic_family_on_body_support_001",
        "km04_semantic_family_on_head_001",
        "km04_semantic_family_panties_001",
        "km04_semantic_family_pants_001",
        "km04_semantic_family_pose_001",
        "km04_semantic_family_pose_002",
        "km04_semantic_family_pose_003",
        "km04_semantic_family_print_001",
        "km04_semantic_family_pupils_sclera_001",
        "km04_semantic_family_remaining_animal_prehistoric_second_pass_001",
        "km04_semantic_family_remaining_noncharacter_second_pass_001",
        "km04_semantic_family_reptile_amphibian_animals_second_pass_001",
        "km04_semantic_family_ribbon_001",
        "km04_semantic_family_scene_spatial_second_pass_001",
        "km04_semantic_family_see_through_001",
        "km04_semantic_family_sex_acts_001",
        "km04_semantic_family_shirt_001",
        "km04_semantic_family_shorts_001",
        "km04_semantic_family_skin_001",
        "km04_semantic_family_skirt_001",
        "km04_semantic_family_sleeves_001",
        "km04_semantic_family_species_001",
        "km04_semantic_family_species_second_pass_001",
        "km04_semantic_family_subject_structure_001",
        "km04_semantic_family_swimsuit_bikini_001",
        "km04_semantic_family_tail_001",
        "km04_semantic_family_theme_modifier_second_pass_001",
        "km04_semantic_family_upper_garments_001",
        "km04_semantic_family_weapons_second_pass_001",
        "km04_semantic_family_wings_001",
        "km04_semantic_feral_conflict_001",
        "km04_semantic_retirement_correction_20260909",
        "km04_semantic_second_pass_existence_001",
        "km04_semantic_second_pass_existence_002",
        "km04_semantic_second_pass_existence_003",
        "km04_semantic_second_pass_existence_004",
        "km04_semantic_second_pass_existence_005",
        "km04_semantic_second_pass_existence_006",
        "km04_semantic_second_pass_existence_007",
        "km04_semantic_second_pass_existence_008",
        "km04_semantic_second_pass_existence_009",
        "km04_semantic_second_pass_existence_010",
        "km04_semantic_second_pass_existence_011",
        "km04_semantic_second_pass_existence_012",
        "km04_semantic_second_pass_existence_013",
        "km04_semantic_second_pass_existence_014",
        "km04_semantic_second_pass_existence_015",
        "km04_semantic_second_pass_existence_016",
        "km04_semantic_second_pass_existence_017",
        "km04_semantic_second_pass_existence_018",
        "km04_semantic_second_pass_existence_019",
        "km04_semantic_second_pass_existence_020",
        "km04_semantic_second_pass_existence_021",
        "km04_semantic_second_pass_existence_022",
        "km04_semantic_second_pass_existence_023",
        "km04_semantic_second_pass_existence_024",
        "km04_semantic_second_pass_existence_025",
        "km04_semantic_second_pass_existence_026",
        "km04_semantic_size_conflict_001",
        "km04_semantic_teal_color_variants_001",
        "km04_semantic_user_tag_review_20260908",
        "km04_subject_roles_001",
        "km04_uncategorized_cleanup_20260912",
    ]
    restored_evidence_tags = {item["tag"] for audit in audits for item in audit.get("restorations", ())}
    assert len(restored_evidence_tags) == 43
    decisions = [
        decision
        for audit in audits
        for decision in audit["decisions"]
    ]
    assert len(decisions) == 14134
    assert len({normalize_tag(item["tag"]) for item in decisions}) == 14134
    per_decision_evidence = [
        item for item in decisions if item.get("research_basis")
    ]
    remaining_noncharacter = next(
        audit
        for audit in audits
        if audit["cohort_id"]
        == "km04_semantic_family_remaining_noncharacter_second_pass_001"
    )
    remaining_noncharacter_tags = {
        item["tag"] for item in remaining_noncharacter["decisions"]
    }
    protected_character = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_protected_character_notes_001"
    )
    protected_character_tags = {
        item["tag"] for item in protected_character["decisions"]
    }
    teal_color_variants = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_teal_color_variants_001"
    )
    teal_color_variant_tags = {
        item["tag"] for item in teal_color_variants["decisions"]
    }
    assert len(remaining_noncharacter_tags) == 147
    assert all(
        item.get("research_basis")
        for item in remaining_noncharacter["decisions"]
    )
    assert len(protected_character_tags) == 2898
    assert len(protected_character["identity_reviews"]) == 8
    assert len(protected_character["merge_candidates"]) == 8
    assert all(
        item.get("research_basis")
        for item in protected_character["decisions"]
    )
    assert sum(
        item["research_basis"]["kind"] == "reviewed_multi_source_evidence"
        for item in protected_character["decisions"]
    ) == 2755
    assert sum(
        item["research_basis"]["kind"] == "reviewed_external_evidence"
        for item in protected_character["decisions"]
    ) == 143
    assert len(teal_color_variant_tags) == 51
    assert len(teal_color_variants["relationships"]) == 50
    assert len(teal_color_variants["allowed_dimensions"]) == 50
    assert len(teal_color_variants["modifier_values"]) == 50
    assert all(
        item.get("research_basis")
        for item in teal_color_variants["decisions"]
    )
    assert (
        {item["tag"] for item in per_decision_evidence}
        - remaining_noncharacter_tags
        - protected_character_tags
        - teal_color_variant_tags
        - {"high-waist", "oversaturated", "thick hair", "wearing a purple crop top"}
        - {item["tag"] for audit in audits if audit["cohort_id"] == "km04_semantic_color_variants_20260908" for item in audit["decisions"]}
        - {"judy hopps (zootopia)", "zootopia (series)", "lavafall",
           "licking breast", "yellow platform sandals"}
    ) == {
        "ant",
        "alligator",
        "axolotl",
        "bumblebee",
        "canine muzzle",
        "caterpillar",
        "chameleon",
        "cicada",
        "cockroach",
        "cobra",
        "crayfish",
        "cricket (insect)",
        "crocodile",
        "cuttlefish",
        "earthworm",
        "firefly",
        "fly (insect)",
        "gecko",
        "grasshopper",
        "hermit crab",
        "iguana",
        "insect",
        "komodo dragon",
        "leech",
        "lobster",
        "millipede",
        "mosquito",
        "nautilus",
        "nudibranch",
        "praying mantis",
        "rattlesnake",
        "rhinoceros beetle",
        "salamander",
        "scorpion",
        "sea anemone",
        "sea cucumber",
        "sea slug",
        "sea urchin",
        "slug",
        "stag beetle",
        "tadpole",
        "tarantula",
        "tortoise",
        "wasp",
        "worm",
        "embedded penetrable sex toy",
        "covering",
        "laying",
        "lifted by another",
        "lifted by self",
        "looking through legs",
        "sitting on bench",
        "sitting on desk",
        "spraying water",
        "backpack removed",
        "backless pants",
        "basketball shorts",
        "beltbra",
        "bikini bottom",
        "bikini top",
        "bike shorts",
        "black swimsuit",
        "black pupils",
        "black frilled panties",
        "black lace panties",
        "black striped panties",
        "blood on panties",
        "black undershirt",
        "bow legwear",
        "bow skirt",
        "camouflage bra",
        "camouflage panties",
        "claw bra",
        "dark blue gradient background",
        "dark blue shorts",
        "dangle earrings",
        "dress removed",
        "drop earrings",
        "devil girl",
        "feather armlet",
        "feather wand",
        "front zipper swimsuit",
        "giant teacup",
        "gradient feathers",
        "hose around leg",
        "jabot",
        "magic restraints",
        "magic symbol",
        "load bearing vest",
        "large pupils",
        "mechanical womb",
        "metamoran vest",
        "metal skin",
        "metalic skin",
        "o-ring swimsuit",
        "hand down pants",
        "hand down panties",
        "hand in another's bra",
        "hand in own bra",
        "fishnet bra",
        "flower-trimmed bra",
        "flower-trimmed panties",
        "gold panties",
        "leaf bra",
        "leaf panties",
        "leather bra",
        "light blue background",
        "male pov",
        "metal bra",
        "multicolored male underwear",
        "object in bra",
        "bird on lap",
        "creature on lap",
        "foot on another's shoulder",
        "hands on shoulders",
        "leg on another's shoulder",
        "legs on shoulders",
        "on arm",
        "on hand",
        "on liquid",
        "on one leg",
        "oni horns",
        "oval-shaped pupils",
        "pants",
        "panties around feet",
        "panties around one finger",
        "panties around thighs",
        "panties around toe",
        "panties removed",
        "panties under leotard",
        "panties under swimsuit",
        "panties visible through clothes",
        "argyle panties",
        "bat ear panties",
        "denim panties",
        "mask panties",
        "panties under panties",
        "pinstripe panties",
        "rainbow panties",
        "rabbit ear panties",
        "clutching bra",
        "underwire bra",
        "fundoshi day",
        "maternity underwear",
        "gold tail",
        "silver tail",
        "tail pussy",
        "tail mouth",
        "tailjob",
        "tail masturbation",
        "tail rape",
        "mutual tail biting",
        "tail flower",
        "tail garter",
        "tail scrunchie",
        "tail sock",
        "tail lock",
        "tail support",
        "tail in ass",
        "dinosaur tail",
        "argyle cape",
        "gradient cape",
        "ribbon-trimmed cape",
        "lace-trimmed cape",
        "cape umbrella",
        "blanket cape",
        "barber cape",
        "two-tone capelet",
        "side capelet",
        "striped capelet",
        "vertical-striped capelet",
        "multicolored cloak",
        "checkered cloak",
        "striped cloak",
        "frilled cloak",
        "lace-trimmed cloak",
        "invisibility cloak",
        "collared cloak",
        "winged heart",
        "winged heart tattoo",
        "winged bag",
        "wing print",
        "wing tattoo",
        "too many wings",
        "bowed wings",
        "shared wings",
        "severed wings",
        "wing biting",
        "prehensile wings",
        "iridescent wings",
        "inverted wings",
        "wing amputee",
        "wings hidden",
        "coat rack",
        "backless jacket",
        "belted jacket",
        "fbi jacket",
        "naked cardigan",
        "cardigan partially removed",
        "cardigan on shoulders",
        "multicolored cardigan",
        "plaid cardigan",
        "print cardigan",
        "striped cardigan",
        "unworn cardigan",
        "multicolored hoodie",
        "utility vest",
        "naked vest",
        "unworn vest",
        "tied tank top",
        "torn tank top",
        "checkered leotard",
        "chinese-styled leotard",
        "denim leotard",
        "half-leotard",
        "maid leotard",
        "plaid leotard",
        "rainbow leotard",
        "sailor leotard",
        "santa leotard",
        "wet leotard",
        "cross-laced pants",
        "fringe-trimmed pants",
        "fur pants",
        "gingham pants",
        "mismatched pants",
        "pants around one ankle",
        "pants tied over head",
        "ribbed pants",
        "spiked pants",
        "stitched pants",
        "studded pants",
        "suspender pants",
        "tear-away pants",
        "gold thighhighs",
        "wet socks",
        "holding sock",
        "removing sock",
        "unworn kneehighs",
        "thighhighs under pantyhose",
        "belt bow",
        "belt charm",
        "belt flower",
        "denim belt",
        "flotation belt",
        "hair belt",
        "horn belt",
        "rainbow belt",
        "safety belt",
        "scarf belt",
        "shoe belt",
        "skull belt",
        "sleeve belt",
        "tail belt",
        "poke ball (legends)",
        "rabbit print panties",
        "realistic background",
        "see-through",
        "see-through breasts",
        "see-through clothing",
        "see-through stomach",
        "see-through swimsuit",
        "see-through womb",
        "short shorts",
        "shorts",
        "star bra",
        "square-shaped pupils",
        "star print panties",
        "striped hair",
        "strawberry print bra",
        "stuffed bunny",
        "tickle machine",
        "thong panties",
        "two-piece swimsuit",
        "transparent body",
        "transparent object",
        "translucent body",
        "sideless dress",
        "vietnamese dress",
        "wet bra",
        "womb window",
        "white tiger girl",
        "dark blue-grey skin",
        "water droplets cover her glistening skin",
        "yellow striped panties",
        "dyed bangs",
        "eyewear removed",
        "belted coat",
        "coat around waist",
        "gradient coat",
        "grabbing",
        "hairband",
        "headband",
        "leather coat",
        "loosely tucked bangs",
        "thigh grab",
        "turtleneck coat",
        "v-bangs",
        "adoptive grandparent and adoptive grandchild",
        "animal with human",
        "animal with kemonomimi",
        "background characters",
        "child with child",
        "clothes removed",
        "egyptian attire",
        "feral with kemonomimi",
        "floating clothes",
        "furry with human",
        "furry with kemonomimi",
        "greek clothes",
        "great-grandfather and great-granddaughter",
        "great-grandfather and great-grandson",
        "horned mask",
        "kemonomimi with human",
        "mixed bathing",
        "mixed species",
        "multiple characters",
        "other parent and other child",
        "pelvic curtain asside",
        "septuplets",
        "through clothes",
        "two-footed footjob",
        "two-handed handjob",
        "untied",
        "person on shoulder",
        "shirt on shoulders",
        "standing on shoulder",
        "arm around another's back",
        "tattoo",
        "mole",
        "piercing",
        "bandaid",
        "bandages",
        "facial mark",
    } | set(audits[36]["selection"]["source_less_tags"]) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_sex_acts_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_apparel_equipment_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_appearance_hair_makeup_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_clothing_bottoms_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            + audit["selection"]["policy_owned_tags"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_image_presentation_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_print_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_food_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_animal_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_jacket_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_sleeves_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_hair_style_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_legwear_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_hair_color_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_color_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_fur_markings_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_image_style_lighting_time_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_family_anatomy_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_clothing_state_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            + audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_weapons_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            + audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_scene_spatial_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["source_less_tags"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_001"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_bird_animals_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_canid_animals_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_mammal_animals_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_fish_animals_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_invertebrate_animals_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_remaining_animal_prehistoric_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_reptile_amphibian_animals_second_pass_001"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_002"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_003"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_004"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_005"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_006"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_015"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_016"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_017"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_018"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_019"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_020"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_021"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_022"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_023"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_024"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_025"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_semantic_second_pass_existence_026"
        )
    ) | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"]
            == "km04_semantic_family_feline_animals_second_pass_001"
        )
    ) | {
        "panther",
        "serval print",
    } | {
        decision["tag"]
        for audit in audits
        if audit["cohort_id"]
        == "km04_semantic_family_theme_modifier_second_pass_001"
        for decision in audit["decisions"]
    } | set(
        next(
            audit["selection"]["missing_tag_additions"]
            for audit in audits
            if audit["cohort_id"] == "km04_pre_alpha_intake_001"
        )
    ) | restored_evidence_tags | {"blush stickers", "cleavage cutout"}
    assert len(decisions) - len(per_decision_evidence) == 9567
    assert all(item["notes"] not in PLACEHOLDER_NOTES for item in decisions)
    ranked = audits[0]["selection"]["ranked_tags"]
    assert len(ranked) == 50
    assert ranked[:3] == ["monochrome", "greyscale", "virtual youtuber"]
    assert ranked[-3:] == ["red flower", "magical girl", "trembling"]
    second_ranked = audits[1]["selection"]["ranked_tags"]
    assert len(second_ranked) == 50
    assert second_ranked[:3] == ["scrunchie", "spiked hair", "headgear"]
    assert second_ranked[-3:] == ["casual", "breath", "short hair with long locks"]
    third_ranked = audits[2]["selection"]["ranked_tags"]
    assert len(third_ranked) == 50
    assert third_ranked[:3] == ["tsurime", "veins", "spot color"]
    assert third_ranked[-3:] == ["mouth mask", "red rose", "cuffs"]
    fourth_ranked = audits[3]["selection"]["ranked_tags"]
    assert len(fourth_ranked) == 50
    assert fourth_ranked[:3] == ["pov hands", "paper", "teacup"]
    assert fourth_ranked[-3:] == ["fork", "water drop", "sand"]
    fifth_ranked = audits[4]["selection"]["ranked_tags"]
    assert len(fifth_ranked) == 50
    assert fifth_ranked[:3] == ["drink", "chocolate", "spaghetti strap"]
    assert fifth_ranked[-3:] == ["electricity", "clock", "pov crotch"]
    assert audits[4]["selection"]["missing_tag_additions"] == [
        "mirror selfie",
        "conductor baton",
        "gyaruo",
        "chapter number",
        "twig",
        "two-sided capelet",
        "two-sided gloves",
        "two-sided headwear",
    ]
    sixth_ranked = audits[5]["selection"]["ranked_tags"]
    assert len(sixth_ranked) == 50
    assert sixth_ranked[:3] == ["bush", "| |", "limited palette"]
    assert sixth_ranked[-3:] == [
        "partially colored", "purple bowtie", "imminent penetration",
    ]
    assert audits[5]["selection"]["missing_tag_additions"] == [
        "toned female",
        "foursome",
        "crest",
        "inseki",
        "magic trick",
        "parent and child",
        "watercolor effect",
        "watercolor background",
        "washitsu",
        "pretz",
    ]
    seventh_ranked = audits[6]["selection"]["ranked_tags"]
    assert len(seventh_ranked) == 50
    assert seventh_ranked[:3] == ["bread", "dagger", "battle"]
    assert seventh_ranked[-3:] == [
        "v-neck", "digimon (creature)", "marker (medium)",
    ]
    assert audits[6]["selection"]["missing_tag_additions"] == [
        "blindfold mask",
        "half eye mask",
        "peaked lapels",
        "shawl lapels",
        "computer tower",
        "trim brush",
        "photo (medium)",
        "firecrackers",
        "crew neck",
        "stitched",
        "broken condom",
    ]
    eighth_ranked = audits[7]["selection"]["ranked_tags"]
    assert len(eighth_ranked) == 50
    assert eighth_ranked[:3] == ["cowbell", "wagashi", "onee-shota"]
    assert eighth_ranked[-3:] == ["o-ring top", "turning head", "black bag"]
    assert audits[7]["selection"]["missing_tag_additions"] == [
        "toad (animal)",
        "squash",
        "light persona",
        "half moon",
        "gibbous moon",
        "starry moon",
        "black tea",
        "iced tea",
        "plumeria",
        "running bond",
        "stack bond",
        "drawing (action)",
        "front-to-back",
        "fungi",
        "heart antenna hair",
        "heart-shaped hair",
        "baby carry",
        "fireman's carry",
        "flat screen tv",
        "plastic bottle",
        "sledgehammer",
        "claw hammer",
        "toy hammer",
    ]
    ninth_ranked = audits[8]["selection"]["ranked_tags"]
    assert len(ninth_ranked) == 50
    assert ninth_ranked[:3] == ["leaning to the side", "maple leaf", "cherry"]
    assert ninth_ranked[-3:] == ["streaming tears", "tying hair", "shiny pokemon"]
    assert audits[8]["selection"]["missing_tag_additions"] == [
        "aqua robe", "brown robe", "green robe", "grey robe", "orange robe",
        "pink robe", "yellow robe", "cutoff jeans", "aqua butterfly",
        "black butterfly", "brown butterfly", "green butterfly", "grey butterfly",
        "orange butterfly", "pink butterfly", "red butterfly", "blue mask",
        "brown mask", "green mask", "grey mask", "pink mask", "yellow mask",
        "large syringe", "injection", "double anal", "double vaginal",
        "imminent double penetration", "standing double penetration",
        "penis tentacle", "tentacle on penis", "transmission tower", "hypnosis app",
        "cuisses", "poleyn", "sabaton", "suneate", "double rainbow",
        "short sideburns", "medium sideburns", "mutton chops", "bubble pipe",
        "hookah", "source quote", "cappuccino", "iced coffee", "fake pregnancy",
        "implied pregnancy", "magic circle background", "recording audio",
        "mobile armor", "bruised eye", "strangulation mark", "track marks",
        "jammers", "legskin", "humming",
        "chopper (motorcycle)", "dirtbike", "minibike", "arguing", "shout lines",
        "shouting with hands", "sobbing", "alternate shiny pokemon",
    ]
    tenth_ranked = audits[9]["selection"]["ranked_tags"]
    assert len(tenth_ranked) == 50
    assert tenth_ranked[:3] == ["prosthesis", "clipboard", "trigger discipline"]
    assert tenth_ranked[-3:] == [
        "beamed eighth notes", "nervous smile", "bride",
    ]
    assert audits[9]["selection"]["missing_tag_additions"] == [
        "peg leg", "running blades", "single mechanical hand",
        "single mechanical leg", "raw egg", "broken egg",
        "partially cracked egg", "hatching", "pile of books", "hanging scroll",
        "whistling", "tactical maid", "jersey maid", "cassette tape",
        "screenshot inset", "force-feeding", "mutual feeding", "yin yang print",
        "yin yang earrings", "tile ceiling", "tile roof", "beer glass",
        "booth babe", "deep frying", "grilling", "roasting", "planted umbrella",
        "button knot", "floral bow", "husband and husband", "victory",
        "game over", "white corset", "broom surfing", "sleeping bag", "punched",
        "aliasing", "pixel art", "shiromuku",
    ]
    eleventh_ranked = audits[10]["selection"]["ranked_tags"]
    assert len(eleventh_ranked) == 50
    assert eleventh_ranked[:3] == ["iron cross", "kariginu", "xd"]
    assert eleventh_ranked[-3:] == [
        "hot", "improvised gag", "slime (substance)",
    ]
    assert audits[10]["selection"]["missing_tag_additions"] == [
        "cross patty", "unhappy", "imminent netorare", "reverse netorare",
        "netorase", "raw meat", "beef", "pork", "material growth",
        "originium (arknights)", "armored vehicle", "blue armband",
        "white armband", "orange armband", "pink armband", "purple armband",
        "udon", "soba", "mine (weapon)", "rabbit ears antenna",
        "arm out of sleeve", "side part", "single tear",
        "single shoulder pad", "tassets", "temperature", "clothes gag",
        "slime boy", "pink buruma", "green buruma", "black overalls",
        "green overalls", "brown overalls", "grey overalls",
        "yellow overalls", "denim overalls", "white overalls",
        "red overalls", "pink overalls",
    ]
    twelfth_ranked = audits[11]["selection"]["ranked_tags"]
    assert len(twelfth_ranked) == 50
    assert twelfth_ranked[:3] == ["girl sandwich", "demon", "flip phone"]
    assert twelfth_ranked[-3:] == ["dressing", "locker", "thorns"]
    assert audits[11]["selection"]["missing_tag_additions"] == [
        "boy and girl sandwich", "feature phone", "slide phone", "toy gun",
        "accidental pervert", "anachronism", "time travel", "male yandere",
        "flagpole", "flinch", "sculpture", "statuette", "chabudai",
        "harisen", "couter", "changing clothes",
    ]
    thirteenth_ranked = audits[12]["selection"]["ranked_tags"]
    assert len(thirteenth_ranked) == 50
    assert thirteenth_ranked[:3] == [
        "tomoe (symbol)", "forked eyebrows", "road sign",
    ]
    assert thirteenth_ranked[-3:] == ["hydrangea", "lower body", "puddle"]
    assert audits[12]["selection"]["missing_tag_additions"] == [
        "price tag", "battle damage", "snow sculpture", "mini snowman",
        "character snowman", "soup ladle", "white spider lily",
        "yellow spider lily", "blue spider lily", "single breast curtain",
        "curled ends", "aqua leggings", "blue leggings", "brown leggings",
        "green leggings", "grey leggings", "orange leggings", "pink leggings",
        "purple leggings", "red leggings", "white leggings", "yellow leggings",
        "multicolored leggings", "submarine", "female butler",
        "black headdress", "blue headdress", "grey headdress", "pink headdress",
        "bubble bath", "meteor", "comet", "beaker", "evolution", "uwu",
        "o-ring legwear", "blowing bubble gum", "shamrock", "clover (flower)",
        "inverted pentagram", "pentagon (shape)", "implied death", "dying",
        "dead animal", "murder", "leg focus", "black rope", "blue rope",
        "green rope", "orange rope", "pink rope", "purple rope", "white rope",
    ]
    fourteenth_ranked = audits[13]["selection"]["ranked_tags"]
    assert len(fourteenth_ranked) == 50
    assert fourteenth_ranked[:3] == ["inverted bob", "hairy", "toilet"]
    assert fourteenth_ranked[-3:] == ["plectrum", "hagoromo", "drum"]
    assert audits[13]["selection"]["missing_tag_additions"] == [
        "very hairy", "shaved body", "haze", "paint on body",
    ]
    fifteenth_ranked = audits[14]["selection"]["ranked_tags"]
    assert len(fifteenth_ranked) == 50
    assert fifteenth_ranked[:3] == ["star halo", "fishing rod", "bullet"]
    assert fifteenth_ranked[-3:] == ["latex bodysuit", "gaping", "lance"]
    assert audits[14]["selection"]["missing_tag_additions"] == [
        "shikishi (object)",
    ]
    sixteenth_ranked = audits[15]["selection"]["ranked_tags"]
    assert len(sixteenth_ranked) == 50
    assert sixteenth_ranked[:3] == ["sleepwear", "red moon", "thigh pouch"]
    assert sixteenth_ranked[-3:] == ["hiding", "electric fan", "ok sign"]
    assert audits[15]["selection"]["missing_tag_additions"] == [
        "water lily flower", "lotus leaf", "stained glass (medium)",
        "medicine", "lunar eclipse",
    ]
    seventeenth_ranked = audits[16]["selection"]["ranked_tags"]
    assert len(seventeenth_ranked) == 50
    assert seventeenth_ranked[:3] == ["shovel", "shoulder boards", "smell"]
    assert seventeenth_ranked[-3:] == [
        "dreadlocks", "clothes hanger", "cellphone photo",
    ]
    assert audits[16]["selection"]["missing_tag_additions"] == [
        "aircraft carrier", "figure (medium)",
    ]
    eighteenth_ranked = audits[17]["selection"]["ranked_tags"]
    assert len(eighteenth_ranked) == 50
    assert eighteenth_ranked[:3] == ["moss", "toothbrush", "rubbing eyes"]
    assert eighteenth_ranked[-3:] == [
        "quarter note", "shako cap", "plum blossoms",
    ]
    assert audits[17]["selection"]["missing_tag_additions"] == [
        "crustacean", "burnt",
    ]
    nineteenth_ranked = audits[18]["selection"]["ranked_tags"]
    assert len(nineteenth_ranked) == 50
    assert nineteenth_ranked[:3] == [
        "corded phone", "japari symbol", "playing with own hair",
    ]
    assert nineteenth_ranked[-3:] == [
        "rod of remorse", "object head", "surfboard",
    ]
    assert audits[18]["selection"]["missing_tag_additions"] == [
        "playing with hair", "playing with another's hair", "twirling hair",
        "tucking hair", "male on futa", "flower head", "human head",
        "swing set",
    ]
    twentieth_ranked = audits[19]["selection"]["ranked_tags"]
    assert len(twentieth_ranked) == 50
    assert twentieth_ranked[:3] == ["flaming eye", "teasing", "stuck"]
    assert twentieth_ranked[-3:] == ["holstered", "guitar case", "chainmail"]
    assert audits[19]["selection"]["missing_tag_additions"] == [
        "flaming eyes", "taunting", "whisking", "computer keyboard",
        "digital piano", "battery", "immobilization", "pillory", "stocks",
        "coral reef", "object and personification",
        "vehicle and personification", "cropped head",
    ]
    twenty_first_ranked = audits[20]["selection"]["ranked_tags"]
    assert len(twenty_first_ranked) == 50
    assert twenty_first_ranked[:3] == ["drawer", "fine art parody", "squirrel"]
    assert twenty_first_ranked[-3:] == [
        "wooden fence", "watering can", "blue tunic",
    ]
    assert audits[20]["selection"]["missing_tag_additions"] == [
        "fine art", "cameo (jewelry)", "field radio", "brushing own hair",
        "window shutter", "sake barrel", "hannya", "flying saucer",
        "countdown timer", "countdown illustration", "science babies",
        "gambling", "watering",
    ]
    twenty_second_ranked = audits[21]["selection"]["ranked_tags"]
    assert len(twenty_second_ranked) == 50
    assert twenty_second_ranked[:3] == ["redesign", "spider", "manga (object)"]
    assert twenty_second_ranked[-3:] == [
        "livestream", "sweet potato", "spanking",
    ]
    assert audits[21]["selection"]["missing_tag_additions"] == [
        "prehistoric animal", "see-through clothes", "real life",
        "viewer self-insert", "hume", "trick-or-treating",
        "power symbol-shaped pupils", "human dog", "playing tabletop game",
        "party", "slipping", "imminent spanking", "spanking self",
    ]
    twenty_third_ranked = audits[22]["selection"]["ranked_tags"]
    assert len(twenty_third_ranked) == 50
    assert twenty_third_ranked[:3] == ["choko (cup)", "ink", "implied yuri"]
    assert twenty_third_ranked[-3:] == [
        "condom packet strip", "konohagakure symbol", "potion",
    ]
    assert audits[22]["selection"]["missing_tag_additions"] == [
        "blunt sidelocks", "wiping",
    ]
    twenty_fourth_ranked = audits[23]["selection"]["ranked_tags"]
    assert len(twenty_fourth_ranked) == 50
    assert twenty_fourth_ranked[:3] == [
        "youkai (youkai watch)", "grand piano", "bud",
    ]
    assert twenty_fourth_ranked[-3:] == [
        "double w", "striker unit", "cheek press",
    ]
    assert audits[23]["selection"]["missing_tag_additions"] == [
        "iv stand", "ear cleaning", "cotton swab", "fainted",
    ]
    twenty_fifth_ranked = audits[24]["selection"]["ranked_tags"]
    assert len(twenty_fifth_ranked) == 50
    assert twenty_fifth_ranked[:3] == [
        "fallen down", "broken heart", "pine tree",
    ]
    assert twenty_fifth_ranked[-3:] == [
        "c:", "box of chocolates", "plume",
    ]
    assert audits[24]["selection"]["missing_tag_additions"] == [
        "bagua", "spines", "headbutt", "squeezing testicles",
        "ginkgo tree", "skateboarding", "computer mouse",
        "mascot costume", "mascot head", "chibikemo", "yuru-chara",
        "familiar",
    ]
    twenty_sixth_ranked = audits[25]["selection"]["ranked_tags"]
    assert len(twenty_sixth_ranked) == 50
    assert twenty_sixth_ranked[:3] == [
        "nike (company)", "cactus", "kitchen knife",
    ]
    assert twenty_sixth_ranked[-3:] == [
        "square neckline", "you're doing it wrong", "full-length zipper",
    ]
    assert audits[25]["selection"]["missing_tag_additions"] == [
        "succulent plant", "santoku knife", "cymbals", "turntable",
        "vinyl record", "weapon strap", "novel illustration",
        "textless cover page", "crossbow bolt", "laser sight",
        "laser pointer", "wiping mouth", "wiping blood", "camping",
        "air current", "musical staff", "snowbell (flower)",
        "holding tiered tray", "cake stand", "laser pointer projection",
        "sling (weapon)", "arm sling", "shockwave", "sound wave",
        "head steam",
    ]
    twenty_seventh_ranked = audits[26]["selection"]["ranked_tags"]
    assert len(twenty_seventh_ranked) == 100
    assert twenty_seventh_ranked[:3] == [
        "hand rest", "sunflower field", "pointer",
    ]
    assert twenty_seventh_ranked[-3:] == [
        "single wrist cuff", "clapping", "slapping",
    ]
    assert audits[26]["selection"]["missing_tag_additions"] == []
    twenty_eighth_ranked = audits[27]["selection"]["ranked_tags"]
    assert len(twenty_eighth_ranked) == 100
    assert twenty_eighth_ranked[:3] == [
        "traffic cone", "hand net", "iphone",
    ]
    assert twenty_eighth_ranked[-3:] == [
        "adapted turret", "hourglass", "musou isshin (genshin impact)",
    ]
    assert audits[27]["selection"]["missing_tag_additions"] == []
    twenty_ninth_ranked = audits[28]["selection"]["ranked_tags"]
    assert len(twenty_ninth_ranked) == 100
    assert twenty_ninth_ranked[:3] == [
        "haniwa (statue)", "noh mask", "text messaging",
    ]
    assert twenty_ninth_ranked[-3:] == [
        "hanging plant", "laundry", "chalice",
    ]
    assert audits[28]["selection"]["missing_tag_additions"] == []
    thirtieth_ranked = audits[29]["selection"]["ranked_tags"]
    assert len(thirtieth_ranked) == 100
    assert thirtieth_ranked[:3] == [
        "pump action", "eye of horus", "hair dryer",
    ]
    assert thirtieth_ranked[-3:] == [
        "lord camelot (fate)", "guided penetration", "mochi trail",
    ]
    assert audits[29]["selection"]["missing_tag_additions"] == ["sarong"]
    thirty_first_ranked = audits[30]["selection"]["ranked_tags"]
    assert len(thirty_first_ranked) == 100
    assert thirty_first_ranked[:3] == ["soccer", "wakizashi", "how to"]
    assert thirty_first_ranked[-3:] == [
        "nissin cup noodle", "cobblestone", "harp",
    ]
    assert audits[30]["selection"]["missing_tag_additions"] == ["backpack"]
    thirty_second_ranked = audits[31]["selection"]["ranked_tags"]
    assert len(thirty_second_ranked) == 100
    assert thirty_second_ranked[:3] == [
        "sand castle", "public use", "between pectorals",
    ]
    assert thirty_second_ranked[-3:] == [
        "sailor senshi", "extra faces", "multiple torii",
    ]
    assert audits[31]["selection"]["missing_tag_additions"] == []
    thirty_third_ranked = audits[32]["selection"]["ranked_tags"]
    assert len(thirty_third_ranked) == 100
    assert thirty_third_ranked[:3] == [
        "jolly roger", "angora rabbit", "elephant",
    ]
    assert thirty_third_ranked[-3:] == [
        "pawn (chess)", "glowing hand", "gumroad username",
    ]
    assert audits[32]["selection"]["missing_tag_additions"] == []
    thirty_fourth_ranked = audits[33]["selection"]["ranked_tags"]
    assert len(thirty_fourth_ranked) == 100
    assert thirty_fourth_ranked[:3] == ["mg42", "compass", "trash"]
    assert thirty_fourth_ranked[-3:] == [
        "whip marks", "credits page", "sukusuku hakutaku",
    ]
    assert audits[33]["selection"]["missing_tag_additions"] == []
    thirty_fifth_ranked = audits[34]["selection"]["ranked_tags"]
    assert len(thirty_fifth_ranked) == 88
    assert thirty_fifth_ranked[:3] == [
        "kanshou & bakuya (fate)", "casing ejection", "throat microphone",
    ]
    assert thirty_fifth_ranked[-3:] == ["kerchief", "debt", "phoenix crown"]
    assert audits[34]["selection"]["family_companion_tags"] == [
        "ad", "band", "bilingual", "black blindfold", "black wristband", "bolt",
        "breast milk", "breast poke", "carrying bag", "carton", "coffee cup", "daisy",
    ]
    assert audits[34]["selection"]["missing_tag_additions"] == []
    assert audits[35]["selection"]["ranked_tags"] == []
    assert audits[35]["selection"]["family_companion_tags"] == [
        "dialogue box", "digital media player", "disembodied limb", "doughnut",
        "fairy (sao)", "gym", "habit", "headlight", "jet",
        "lace-trimmed legwear", "light brown hair", "mechanical parts",
        "meme attire", "mouse", "multicolored legwear", "nail", "octarian",
        "plugsuit", "polka dot legwear", "red curtains", "ribbed legwear",
        "skirt hold", "tall", "tire", "topless", "walther", "white towel",
        "white wristband", "donut", "mechabare", "plugsuit (evangelion)",
    ]
    assert audits[35]["selection"]["missing_tag_additions"] == [
        "donut", "mechabare", "plugsuit (evangelion)",
    ]
    corrective_audit = audits[36]
    assert corrective_audit["selection"]["ranked_tags"] == []
    assert len(corrective_audit["selection"]["source_less_tags"]) == 72
    assert len(corrective_audit["selection"]["family_companion_tags"]) == 56
    assert len(corrective_audit["selection"]["missing_tag_additions"]) == 54
    assert corrective_audit["selection"]["existence_review_candidates"] == [
        "breast curtain", "calico", "egyptian", "roots",
    ]
    corrective_decisions = {
        decision["tag"]: decision for decision in corrective_audit["decisions"]
    }
    assert corrective_decisions["blue gemstone"]["category"] == "uncategorized"
    assert corrective_decisions["blue gem"]["category"] == "objects"
    assert corrective_decisions["grinding"]["category"] == "sex"
    assert corrective_decisions["egyptian"]["category"] == "subject_background"
    assert corrective_decisions["ancient egyptian"]["category"] == "theme"
    assert corrective_decisions["newhalf"]["content_sensitivity"] == {
        "minimum_rating": "explicit",
        "content_flags": ["genital anatomy"],
    }
    assert all(
        corrective_decisions[tag].get("research_basis")
        for tag in corrective_audit["selection"]["source_less_tags"]
    )
    bangs_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_bangs_001"
    )
    belt_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_belt_001"
    )
    leotard_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_leotard_001"
    )
    earrings_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_earrings_001"
    )
    skin_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_skin_001"
    )
    neckwear_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_neckwear_001"
    )
    neck_accessories_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_neck_accessories_001"
    )
    upper_garments_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_upper_garments_001"
    )
    cape_cloak_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_cape_cloak_001"
    )
    legwear_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_legwear_001"
    )
    hairband_headband_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_hairband_headband_001"
    )
    hair_color_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_hair_color_001"
    )
    color_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_color_001"
    )
    pupils_sclera_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_pupils_sclera_001"
    )
    horns_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_horns_001"
    )
    headwear_hood_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_headwear_hood_001"
    )
    on_head_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_on_head_001"
    )
    on_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_on_001"
    )
    on_body_support_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_on_body_support_001"
    )
    fur_markings_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_fur_markings_001"
    )
    body_markings_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_body_markings_001"
    )
    action_pose_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"]
        == "km04_semantic_family_action_pose_second_pass_001"
    )
    anatomy_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"]
        == "km04_semantic_family_anatomy_second_pass_001"
    )
    clothing_state_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"]
        == "km04_semantic_family_clothing_state_second_pass_001"
    )
    weapons_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"]
        == "km04_semantic_family_weapons_second_pass_001"
    )
    image_presentation_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"]
        == "km04_semantic_family_image_presentation_second_pass_001"
    )
    appearance_hair_makeup_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"]
        == "km04_semantic_family_appearance_hair_makeup_second_pass_001"
    )
    apparel_equipment_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"]
        == "km04_semantic_family_apparel_equipment_second_pass_001"
    )
    second_pass_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_001"
    )
    kimono_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_kimono_001"
    )
    bow_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_bow_001"
    )
    animal_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_animal_001"
    )
    audits = [
        audit
        for audit in audits
        if audit["cohort_id"] not in {
            "km04_semantic_color_variants_20260908",
            "km04_pre_alpha_intake_001",
            "km04_semantic_canine_muzzle_001",
            "km04_semantic_family_animal_001",
            "km04_semantic_family_apparel_equipment_second_pass_001",
            "km04_semantic_family_appearance_hair_makeup_second_pass_001",
            "km04_semantic_family_action_pose_second_pass_001",
            "km04_semantic_family_anatomy_second_pass_001",
            "km04_semantic_family_clothing_state_second_pass_001",
            "km04_semantic_family_weapons_second_pass_001",
            "km04_semantic_family_bangs_001",
            "km04_semantic_family_belt_001",
            "km04_semantic_family_body_markings_001",
            "km04_semantic_family_bow_001",
            "km04_semantic_family_bird_animals_second_pass_001",
            "km04_semantic_family_fish_animals_second_pass_001",
            "km04_semantic_family_cape_cloak_001",
            "km04_semantic_family_earrings_001",
            "km04_semantic_family_fur_markings_001",
            "km04_semantic_family_hair_color_001",
            "km04_semantic_family_hairband_headband_001",
            "km04_semantic_family_headwear_hood_001",
            "km04_semantic_family_horns_001",
            "km04_semantic_family_kimono_001",
            "km04_semantic_family_legwear_001",
            "km04_semantic_family_leotard_001",
            "km04_semantic_family_invertebrate_animals_second_pass_001",
            "km04_semantic_family_remaining_animal_prehistoric_second_pass_001",
            "km04_semantic_family_mammal_animals_second_pass_001",
            "km04_semantic_family_reptile_amphibian_animals_second_pass_001",
            "km04_semantic_family_neck_accessories_001",
            "km04_semantic_family_neckwear_001",
            "km04_semantic_family_on_001",
            "km04_semantic_family_on_body_support_001",
            "km04_semantic_family_on_head_001",
            "km04_semantic_family_skin_001",
            "km04_semantic_second_pass_existence_001",
            "km04_semantic_second_pass_existence_002",
            "km04_semantic_second_pass_existence_003",
            "km04_semantic_second_pass_existence_004",
            "km04_semantic_second_pass_existence_005",
            "km04_semantic_second_pass_existence_006",
            "km04_protected_character_notes_001",
            "km04_relationship_real_policy_001",
        }
    ]
    assert audits[37]["selection"]["ranked_tags"] == []
    assert len(audits[37]["selection"]["family_companion_tags"]) == 89
    assert audits[37]["selection"]["family_companion_tags"][:3] == [
        "alpaca ears", "alternate animal ears", "alternate ears",
    ]
    assert audits[37]["selection"]["family_companion_tags"][-3:] == [
        "weasel ears", "wing ears", "wolf ears",
    ]
    assert audits[37]["selection"]["missing_tag_additions"][:3] == [
        "colored inner animal ears", "panther ears", "cat ear hairband",
    ]
    assert audits[37]["selection"]["missing_tag_additions"][-3:] == [
        "bandaged ear", "biting ear", "pulling own ear",
    ]
    assert len(audits[37]["selection"]["missing_tag_additions"]) == 21
    assert len(audits[37]["selection"]["existence_review_candidates"]) == 29
    body_audit = audits[38]
    assert body_audit["selection"]["ranked_tags"][:3] == [
        "navel", "midriff", "feet",
    ]
    assert body_audit["selection"]["ranked_tags"][-3:] == [
        "open hands", "clitoral hood", "large hands",
    ]
    assert len(body_audit["selection"]["ranked_tags"]) == 14
    assert len(body_audit["selection"]["family_companion_tags"]) == 159
    assert body_audit["selection"]["family_companion_tags"][:3] == [
        "animal feet", "artificial vagina", "asymmetrical docking",
    ]
    assert body_audit["selection"]["family_companion_tags"][-3:] == [
        "wide hips", "wrong foot", "zettai ryouiki",
    ]
    assert body_audit["selection"]["missing_tag_additions"][:3] == [
        "bad neck", "back muscles", "embedded penetrable sex toy",
    ]
    assert body_audit["selection"]["missing_tag_additions"][-3:] == [
        "stomach (organ)", "veiny testicles", "x-ray vision",
    ]
    assert len(body_audit["selection"]["missing_tag_additions"]) == 20
    assert body_audit["selection"]["existence_review_candidates"] == [
        "6 arms",
    ]
    body_decisions = {
        decision["tag"]: decision for decision in body_audit["decisions"]
    }
    assert body_decisions["womb window"]["category"] == "see_through_body"
    assert body_decisions["mechanical womb"]["category"] == "objects"
    assert body_decisions["embedded penetrable sex toy"]["category"] == "sexual"
    assert body_decisions["x-ray vision"]["category"] == "composition"
    assert body_decisions["womb window"]["research_basis"]["kind"] == (
        "reviewed_multi_source_evidence"
    )
    assert neck_accessories_audit["selection"]["effective_family_count"] == 112
    assert len(neck_accessories_audit["decisions"]) == 119
    assert neck_accessories_audit["selection"]["missing_tag_additions"] == [
        "aqua choker", "grey choker", "aqua collar", "grey collar",
        "orange collar", "aqua scarf", "silver necklace",
    ]
    assert upper_garments_audit["selection"]["effective_family_count"] == 94
    assert upper_garments_audit["selection"]["exact_wiki_match_count"] == 112
    assert len(upper_garments_audit["decisions"]) == 112
    assert sum(
        bool(item.get("add")) for item in upper_garments_audit["decisions"]
    ) == 18
    assert len(upper_garments_audit["relationships"]) == 106
    assert len(upper_garments_audit["allowed_dimensions"]) == 9
    assert len(upper_garments_audit["modifier_values"]) == 77
    assert len(upper_garments_audit["holds"]) == 26
    assert len(upper_garments_audit["identity_reviews"]) == 11
    assert not any(
        review["decision"] == "merge_candidate"
        for review in upper_garments_audit["identity_reviews"]
    )
    upper_garment_decisions = {
        decision["tag"]: decision
        for decision in upper_garments_audit["decisions"]
    }
    assert upper_garment_decisions["bulletproof vest"]["category"] == "armor"
    assert upper_garment_decisions["virgin killer sweater"]["category"] == (
        "clothing_dresses"
    )
    assert upper_garment_decisions["virgin destroyer sweater"]["category"] == (
        "clothing_2"
    )
    assert upper_garment_decisions["load bearing vest"]["research_basis"]
    assert upper_garment_decisions["metamoran vest"]["research_basis"]
    assert cape_cloak_audit["selection"]["effective_family_count"] == 51
    assert cape_cloak_audit["selection"]["exact_wiki_match_count"] == 82
    assert len(cape_cloak_audit["decisions"]) == 83
    assert sum(
        bool(item.get("add")) for item in cape_cloak_audit["decisions"]
    ) == 35
    assert len(cape_cloak_audit["relationships"]) == 76
    assert len(cape_cloak_audit["allowed_dimensions"]) == 12
    assert len(cape_cloak_audit["modifier_values"]) == 50
    assert len(cape_cloak_audit["holds"]) == 25
    assert len(cape_cloak_audit["identity_reviews"]) == 14
    assert not any(
        review["decision"] == "merge_candidate"
        for review in cape_cloak_audit["identity_reviews"]
    )
    cape_cloak_decisions = {
        decision["tag"]: decision
        for decision in cape_cloak_audit["decisions"]
    }
    assert cape_cloak_decisions["waist cape"]["category"] == (
        "clothing_bottoms"
    )
    assert cape_cloak_decisions["holding unworn cape"]["category"] == (
        "holding"
    )
    assert cape_cloak_decisions["no cape"]["category"] == "missing_clothing"
    assert legwear_audit["selection"]["effective_family_count"] == 74
    assert legwear_audit["selection"]["exact_wiki_match_count"] == 121
    assert len(legwear_audit["decisions"]) == 109
    assert sum(
        bool(item.get("add")) for item in legwear_audit["decisions"]
    ) == 47
    assert len(legwear_audit["relationships"]) == 108
    assert len(legwear_audit["allowed_dimensions"]) == 12
    assert len(legwear_audit["modifier_values"]) == 59
    assert len(legwear_audit["holds"]) == 23
    assert len(legwear_audit["identity_reviews"]) == 20
    assert not any(
        review["decision"] == "merge_candidate"
        for review in legwear_audit["identity_reviews"]
    )
    legwear_decisions = {
        decision["tag"]: decision
        for decision in legwear_audit["decisions"]
    }
    assert legwear_decisions["thighhigh gaiters"]["category"] == (
        "clothing_accessories"
    )
    assert legwear_decisions["over-kneehighs"]["category"] == "thighhighs"
    assert legwear_decisions["hiphighs"]["category"] == "thighhighs"
    assert hairband_headband_audit["selection"]["effective_family_count"] == 36
    assert hairband_headband_audit["selection"]["exact_wiki_match_count"] == 81
    assert len(hairband_headband_audit["decisions"]) == 76
    assert sum(
        bool(item.get("add"))
        for item in hairband_headband_audit["decisions"]
    ) == 45
    assert len(hairband_headband_audit["relationships"]) == 72
    assert len(hairband_headband_audit["allowed_dimensions"]) == 7
    assert len(hairband_headband_audit["modifier_values"]) == 39
    assert len(hairband_headband_audit["holds"]) == 20
    assert len(hairband_headband_audit["identity_reviews"]) == 17
    assert not any(
        review["decision"] == "merge_candidate"
        for review in hairband_headband_audit["identity_reviews"]
    )
    hairband_headband_decisions = {
        decision["tag"]: decision
        for decision in hairband_headband_audit["decisions"]
    }
    assert hairband_headband_decisions["forehead protector"]["category"] == (
        "headwear"
    )
    assert hairband_headband_decisions["holding hairband"]["category"] == (
        "holding"
    )
    assert hairband_headband_decisions["no hairband"]["category"] == (
        "missing_clothing"
    )
    assert hair_color_audit["selection"]["effective_family_count"] == 66
    assert hair_color_audit["selection"]["exact_wiki_match_count"] == 41
    assert len(hair_color_audit["decisions"]) == 52
    assert sum(
        bool(item.get("add")) for item in hair_color_audit["decisions"]
    ) == 22
    assert len(hair_color_audit["relationships"]) == 49
    assert len(hair_color_audit["allowed_dimensions"]) == 1
    assert len(hair_color_audit["modifier_values"]) == 18
    assert len(hair_color_audit["holds"]) == 15
    assert len(hair_color_audit["identity_reviews"]) == 20
    assert not any(
        review["decision"] == "merge_candidate"
        for review in hair_color_audit["identity_reviews"]
    )
    hair_color_decisions = {
        decision["tag"]: decision
        for decision in hair_color_audit["decisions"]
    }
    assert hair_color_decisions["ahegao"]["category"] == "expression"
    assert hair_color_decisions["arm hair"]["category"] == "appearance_body"
    assert hair_color_decisions["leg hair"]["category"] == "appearance_body"
    assert hair_color_decisions["gradient streaked purple hair"]["category"] == (
        "uncategorized"
    )
    assert color_audit["selection"]["effective_family_count"] == 37
    assert color_audit["selection"]["exact_wiki_match_count"] == 22
    assert len(color_audit["decisions"]) == 47
    assert sum(bool(item.get("add")) for item in color_audit["decisions"]) == 10
    assert len(color_audit["relationships"]) == 4
    assert color_audit["constraints"] == []
    assert color_audit["allowed_dimensions"] == []
    assert color_audit["modifier_values"] == []
    assert len(color_audit["holds"]) == 46
    assert len(color_audit["identity_reviews"]) == 35
    assert sum(
        review["decision"] == "merge_candidate"
        for review in color_audit["identity_reviews"]
    ) == 1
    color_decisions = {
        decision["tag"]: decision for decision in color_audit["decisions"]
    }
    assert color_decisions["color contrast"]["category"] == "color_theme"
    assert color_decisions["complementary colors"]["add"] is True
    assert color_decisions["white"]["category"] == "modifier_color"
    assert color_decisions["white theme"]["category"] == "color_theme"
    assert pupils_sclera_audit["selection"]["effective_family_count"] == 49
    assert pupils_sclera_audit["selection"]["exact_wiki_match_count"] == 48
    assert len(pupils_sclera_audit["decisions"]) == 52
    assert sum(
        bool(item.get("add")) for item in pupils_sclera_audit["decisions"]
    ) == 20
    assert len(pupils_sclera_audit["relationships"]) == 38
    assert len(pupils_sclera_audit["constraints"]) == 2
    assert pupils_sclera_audit["allowed_dimensions"] == []
    assert pupils_sclera_audit["modifier_values"] == []
    assert len(pupils_sclera_audit["holds"]) == 18
    assert len(pupils_sclera_audit["identity_reviews"]) == 13
    assert sum(
        review["decision"] == "merge_candidate"
        for review in pupils_sclera_audit["identity_reviews"]
    ) == 1
    pupils_sclera_decisions = {
        decision["tag"]: decision
        for decision in pupils_sclera_audit["decisions"]
    }
    assert pupils_sclera_decisions["black pupils"]["category"] == (
        'pupils'
    )
    assert pupils_sclera_decisions["large pupils"]["category"] == "pupils"
    assert pupils_sclera_decisions["no sclera"]["category"] == "sclera"
    assert pupils_sclera_decisions["rectangular pupils"]["add"] is True
    assert horns_audit["selection"]["effective_family_count"] == 51
    assert horns_audit["selection"]["exact_wiki_match_count"] == 50
    assert len(horns_audit["decisions"]) == 51
    assert sum(bool(item.get("add")) for item in horns_audit["decisions"]) == 16
    assert len(horns_audit["relationships"]) == 53
    assert len(horns_audit["constraints"]) == 3
    assert len(horns_audit["allowed_dimensions"]) == 2
    assert len(horns_audit["modifier_values"]) == 16
    assert len(horns_audit["holds"]) == 31
    assert len(horns_audit["identity_reviews"]) == 10
    assert horns_audit["merge_candidates"] == [
        {
            "source": "devil horns",
            "target": "demon horns",
            "reason": (
                "Maintained authority aliases devil horns to demon horns; "
                "retain both stable IDs until the recoverable identity-merge "
                "workflow is explicitly reviewed."
            ),
        }
    ]
    horn_decisions = {
        decision["tag"]: decision for decision in horns_audit["decisions"]
    }
    assert horn_decisions["devil horns"]["category"] == "uncategorized"
    assert horn_decisions["horned headwear"]["category"] == "headwear"
    assert horn_decisions["horn ring"]["category"] == "jewelry"
    assert horn_decisions["mismatched horns"]["add"] is True
    assert headwear_hood_audit["selection"]["effective_family_count"] == 68
    assert headwear_hood_audit["selection"]["exact_wiki_match_count"] == 67
    assert len(headwear_hood_audit["decisions"]) == 68
    assert sum(
        bool(item.get("add")) for item in headwear_hood_audit["decisions"]
    ) == 30
    assert len(headwear_hood_audit["relationships"]) == 49
    assert len(headwear_hood_audit["constraints"]) == 1
    assert len(headwear_hood_audit["allowed_dimensions"]) == 2
    assert len(headwear_hood_audit["modifier_values"]) == 13
    assert len(headwear_hood_audit["holds"]) == 30
    assert len(headwear_hood_audit["identity_reviews"]) == 10
    assert headwear_hood_audit["merge_candidates"] == []
    assert next(
        item
        for item in headwear_hood_audit["allowed_dimensions"]
        if item["tag"] == "hood" and item["family"] == "modifier_pattern"
    )["values"] == ["multicolored", "striped"]
    headwear_hood_decisions = {
        decision["tag"]: decision
        for decision in headwear_hood_audit["decisions"]
    }
    assert headwear_hood_decisions["cat hood"]["category"] == "animal_hood"
    assert headwear_hood_decisions["headwear removed"]["category"] == (
        'headwear'
    )
    assert headwear_hood_decisions["see-through headwear"]["add"] is True
    assert "animal ear hood" not in headwear_hood_decisions
    assert on_head_audit["selection"]["effective_family_count"] == 27
    assert on_head_audit["selection"]["exact_wiki_match_count"] == 25
    assert len(on_head_audit["decisions"]) == 27
    assert sum(
        bool(item.get("add")) for item in on_head_audit["decisions"]
    ) == 4
    assert len(on_head_audit["relationships"]) == 36
    assert on_head_audit["constraints"] == []
    assert on_head_audit["allowed_dimensions"] == []
    assert on_head_audit["modifier_values"] == []
    assert len(on_head_audit["holds"]) == 21
    assert len(on_head_audit["identity_reviews"]) == 14
    assert on_head_audit["merge_candidates"] == []
    on_head_decisions = {
        decision["tag"]: decision
        for decision in on_head_audit["decisions"]
    }
    assert on_head_decisions["leg on head"]["category"] == 'on_head'
    assert on_head_decisions["legs on head"]["category"] == 'on_head'
    assert on_head_decisions["animal on head"]["category"] == "animal_on_head"
    assert on_head_decisions["hands on headphones"]["add"] is True
    assert on_audit["selection"]["effective_family_count"] == 40
    assert on_audit["selection"]["exact_wiki_match_count"] == 38
    assert len(on_audit["decisions"]) == 40
    assert sum(bool(item.get("add")) for item in on_audit["decisions"]) == 16
    assert len(on_audit["relationships"]) == 33
    assert on_audit["constraints"] == []
    assert on_audit["allowed_dimensions"] == []
    assert on_audit["modifier_values"] == []
    assert len(on_audit["holds"]) == 24
    assert len(on_audit["identity_reviews"]) == 16
    assert on_audit["merge_candidates"] == [{
        "source": "on one leg",
        "target": "standing on one leg",
        "reason": (
            "Maintained definitions and current public usage consistently "
            "use standing on one leg for the identifiable upright balance "
            "pose; retain both stable IDs until recoverable merge review."
        ),
    }]
    on_decisions = {
        decision["tag"]: decision for decision in on_audit["decisions"]
    }
    assert on_decisions["on one knee"]["category"] == "pose"
    assert on_decisions["on liquid"]["category"] == "uncategorized"
    assert on_decisions["on one leg"]["category"] == "uncategorized"
    assert on_decisions["on vehicle"]["category"] == 'on'
    assert on_decisions["standing on person"]["add"] is True
    assert on_body_support_audit["selection"]["effective_family_count"] == 46
    assert on_body_support_audit["selection"]["exact_wiki_match_count"] == 38
    assert len(on_body_support_audit["decisions"]) == 46
    assert sum(
        bool(item.get("add"))
        for item in on_body_support_audit["decisions"]
    ) == 21
    assert len(on_body_support_audit["relationships"]) == 54
    assert on_body_support_audit["constraints"] == []
    assert on_body_support_audit["allowed_dimensions"] == []
    assert on_body_support_audit["modifier_values"] == []
    assert len(on_body_support_audit["holds"]) == 34
    assert len(on_body_support_audit["identity_reviews"]) == 18
    assert on_body_support_audit["merge_candidates"] == [{
        "source": "legs on shoulders",
        "target": "legs on another's shoulders",
        "reason": (
            "The maintained fully qualified Tag supplies the omitted "
            "interpersonal ownership and exact two-leg geometry; retain both "
            "stable IDs until recoverable merge review."
        ),
    }]
    on_body_support_decisions = {
        decision["tag"]: decision
        for decision in on_body_support_audit["decisions"]
    }
    for tag in (
        "on arm", "on hand", "hands on shoulders", "legs on shoulders",
    ):
        assert on_body_support_decisions[tag]["category"] == "uncategorized"
    for tag in (
        "foot on another's shoulder", "leg on another's shoulder",
    ):
        assert on_body_support_decisions[tag]["category"] == "on_shoulder"
    assert on_body_support_decisions["pokemon on shoulder"]["category"] == (
        "on_shoulder"
    )
    assert on_body_support_decisions["sitting on lap"]["category"] == (
        "on_lap"
    )
    assert on_body_support_decisions["person on shoulder"]["add"] is True
    assert fur_markings_audit["selection"]["effective_family_count"] == 5
    assert len(fur_markings_audit["decisions"]) == 5
    assert len(fur_markings_audit["relationships"]) == 5
    assert fur_markings_audit["constraints"] == []
    assert fur_markings_audit["allowed_dimensions"] == []
    assert fur_markings_audit["modifier_values"] == []
    assert len(fur_markings_audit["holds"]) == 5
    assert len(fur_markings_audit["identity_reviews"]) == 4
    assert fur_markings_audit["merge_candidates"] == []
    fur_marking_decisions = {
        decision["tag"]: decision
        for decision in fur_markings_audit["decisions"]
    }
    assert fur_marking_decisions["spotted fur"]["category"] == "appearance_fur"
    assert fur_marking_decisions["cheetah spots"]["category"] == "markings"
    assert all(
        fur_marking_decisions[tag]["category"] == "rosette_markings"
        for tag in ("rosette markings", "leopard rosettes", "jaguar rosettes")
    )
    assert body_markings_audit["selection"]["effective_family_count"] == 102
    assert len(body_markings_audit["decisions"]) == 102
    assert len(body_markings_audit["relationships"]) == 93
    assert body_markings_audit["allowed_dimensions"] == []
    assert body_markings_audit["modifier_values"] == []
    assert len(body_markings_audit["holds"]) == 20
    assert len(body_markings_audit["identity_reviews"]) == 9
    assert body_markings_audit["merge_candidates"] == []
    body_marking_decisions = {
        decision["tag"]: decision
        for decision in body_markings_audit["decisions"]
    }
    assert body_marking_decisions["tattoo"]["add_aliases"] == ["tattoos"]
    assert body_marking_decisions["bandaid"]["add_aliases"] == [
        "band-aid", "bandaids", "adhesive bandage",
    ]
    assert body_marking_decisions["bandaid on pussy"]["content_sensitivity"] == {
        "minimum_rating": "explicit",
        "content_flags": ["genital anatomy"],
    }
    assert body_marking_decisions["scar across eye"]["category"] == "scar"
    assert action_pose_audit["selection"]["effective_family_count"] == 103
    assert len(action_pose_audit["decisions"]) == 103
    assert len(action_pose_audit["relationships"]) == 40
    assert action_pose_audit["constraints"] == []
    assert action_pose_audit["allowed_dimensions"] == []
    assert action_pose_audit["modifier_values"] == []
    assert len(action_pose_audit["holds"]) == 20
    assert len(action_pose_audit["identity_reviews"]) == 9
    assert action_pose_audit["merge_candidates"] == []
    action_pose_decisions = {
        decision["tag"]: decision
        for decision in action_pose_audit["decisions"]
    }
    assert action_pose_decisions["throwing knife"]["category"] == "weapon"
    assert action_pose_decisions["body writing"]["category"] == "markings"
    assert action_pose_decisions["clothes writing"]["category"] == "text"
    assert action_pose_decisions["molestation"]["category"] == "sex"
    assert action_pose_decisions["sleep molestation"]["content_sensitivity"] == {
        "minimum_rating": "questionable",
        "content_flags": ["sexual context", "non-consensual content"],
    }
    for compatibility_only in ('laying', 'swinging'):
        assert action_pose_decisions[compatibility_only]['category'] == 'uncategorized'
    assert action_pose_decisions['covering']['category'] == 'covering'
    assert action_pose_decisions['covering mouth']['category'] == 'covering'
    assert action_pose_decisions['lifted by another']['category'] == 'lifting'
    assert action_pose_decisions['lifted by self']['category'] == 'lifting'
    assert action_pose_decisions['looking through legs']['category'] == 'looking'
    assert any(
        review["tags"] == ["laying", "lying"]
        and review["decision"] == "merge_candidate"
        for review in action_pose_audit["identity_reviews"]
    )
    assert anatomy_audit["selection"]["effective_family_count"] == 121
    assert anatomy_audit["selection"]["missing_tag_additions"] == [
        "gigantic penis", "light nipples", "very long tongue",
    ]
    assert len(anatomy_audit["decisions"]) == 124
    assert len(anatomy_audit["relationships"]) == 73
    assert anatomy_audit["constraints"] == []
    assert len(anatomy_audit["allowed_dimensions"]) == 7
    assert len(anatomy_audit["modifier_values"]) == 10
    assert len(anatomy_audit["holds"]) == 31
    assert len(anatomy_audit["identity_reviews"]) == 17
    assert anatomy_audit["merge_candidates"] == []
    anatomy_decisions = {
        decision["tag"]: decision
        for decision in anatomy_audit["decisions"]
    }
    assert anatomy_decisions["areola"]["category"] == 'areola'
    assert anatomy_decisions["fake nails"]["category"] == 'nails'
    assert anatomy_decisions["penis awe"]["category"] == "expression"
    assert anatomy_decisions["penis shadow"]["category"] == "shadow"
    assert (
        anatomy_decisions["spread pussy under clothes"]["category"]
        == "sexual"
    )
    assert anatomy_decisions["urethra"]["category"] == "anatomy"
    assert all(
        anatomy_decisions[tag]["content_sensitivity"]["minimum_rating"]
        == "explicit"
        for tag in ("gigantic penis", "condom on penis", "small penis")
    )
    assert weapons_audit["selection"]["effective_family_count"] == 45
    assert weapons_audit["selection"]["missing_tag_additions"] == [
        "heavy machine gun", "holding sword behind back",
    ]
    assert len(weapons_audit["decisions"]) == 47
    assert len(weapons_audit["relationships"]) == 43
    assert weapons_audit["constraints"] == []
    assert weapons_audit["allowed_dimensions"] == []
    assert weapons_audit["modifier_values"] == []
    assert len(weapons_audit["holds"]) == 38
    assert len(weapons_audit["identity_reviews"]) == 19
    assert weapons_audit["merge_candidates"] == [
        {
            "source": "beam saber",
            "target": "energy sword",
            "reason": (
                "The records describe one visible energy-blade identity; "
                "retain both stable IDs until recoverable merge review."
            ),
        },
        {
            "source": "holstered weapon",
            "target": "holstered",
            "reason": (
                "The records describe the same visible holstered state; "
                "retain both stable IDs until recoverable merge review."
            ),
        },
    ]
    weapon_decisions = {
        decision["tag"]: decision
        for decision in weapons_audit["decisions"]
    }
    for container in ("magazine (weapon)", "weapon bag", "weapon case"):
        assert weapon_decisions[container]["category"] == "objects"
    assert weapon_decisions["beam saber"]["category"] == "sword"
    for compatibility_only in ('holstered weapon',):
        assert weapon_decisions[compatibility_only]['category'] == 'uncategorized'
    assert weapon_decisions['sword behind back']['category'] == 'sword'
    assert weapon_decisions["saber (weapon)"]["category"] == "sword"
    assert all(
        decision["content_sensitivity"]["minimum_rating"] == "general"
        for decision in weapon_decisions.values()
    )
    assert image_presentation_audit["selection"]["effective_family_count"] == 76
    assert image_presentation_audit["selection"]["missing_tag_additions"] == [
        "6koma", "censored identity", "convenient hair", "gradient text",
        "multicolored text", "rainbow text",
    ]
    assert len(image_presentation_audit["decisions"]) == 82
    assert len(image_presentation_audit["relationships"]) == 42
    assert image_presentation_audit["constraints"] == []
    assert image_presentation_audit["allowed_dimensions"] == []
    assert image_presentation_audit["modifier_values"] == []
    assert len(image_presentation_audit["holds"]) == 27
    assert len(image_presentation_audit["identity_reviews"]) == 26
    assert len(image_presentation_audit["merge_candidates"]) == 3
    image_presentation_decisions = {
        decision["tag"]: decision
        for decision in image_presentation_audit["decisions"]
    }
    for compatibility_only in ('hair censor', 'identity censor', 'tail censor'):
        assert image_presentation_decisions[compatibility_only]['category'] == 'uncategorized'
    assert image_presentation_decisions['colored text']['category'] == 'text'
    assert image_presentation_decisions['cropped']['category'] == 'image'
    assert image_presentation_decisions["soft shading"]["category"] == (
        "artstyle"
    )
    assert image_presentation_decisions["thick outline"]["category"] == (
        "artstyle"
    )
    assert image_presentation_decisions["uncensored"][
        "remove_inline_conflicts"
    ] == ["censored", "bar censor", "blank censor"]
    assert apparel_equipment_audit["selection"][
        "effective_family_count"
    ] == 92
    assert apparel_equipment_audit["selection"][
        "exact_wiki_match_count"
    ] == 90
    assert apparel_equipment_audit["selection"][
        "missing_tag_additions"
    ] == [
        "aqua sailor collar", "gradient sailor collar",
        "multicolored sailor collar", "yellow sailor collar",
    ]
    assert len(apparel_equipment_audit["decisions"]) == 96
    assert len(apparel_equipment_audit["relationships"]) == 71
    assert apparel_equipment_audit["constraints"] == []
    assert len(apparel_equipment_audit["allowed_dimensions"]) == 4
    assert len(apparel_equipment_audit["modifier_values"]) == 22
    assert len(apparel_equipment_audit["holds"]) == 30
    assert len(apparel_equipment_audit["identity_reviews"]) == 18
    assert apparel_equipment_audit["merge_candidates"] == []
    apparel_equipment_decisions = {
        decision["tag"]: decision
        for decision in apparel_equipment_audit["decisions"]
    }
    assert all(
        apparel_equipment_decisions[tag].get("research_basis")
        for tag in apparel_equipment_audit["selection"]["source_less_tags"]
    )
    assert apparel_equipment_decisions['black crop top']['category'] == 'crop_top'
    assert apparel_equipment_decisions['black uniform']['category'] == 'subject_occupation'
    assert apparel_equipment_decisions['cloth']['category'] == 'objects'
    assert apparel_equipment_decisions["sailor"]["category"] == "subject_role"
    assert apparel_equipment_decisions["sailor collar"]["category"] == (
        "collared"
    )
    assert apparel_equipment_decisions["policeman"]["category"] == (
        "subject_role"
    )
    assert apparel_equipment_decisions["police badge"]["category"] == (
        "clothing_accessories"
    )
    assert appearance_hair_makeup_audit["selection"][
        "effective_family_count"
    ] == 97
    assert appearance_hair_makeup_audit["selection"][
        "exact_wiki_match_count"
    ] == 85
    assert appearance_hair_makeup_audit["selection"][
        "missing_tag_additions"
    ] == [
        "donut hair bun", "fur tuft", "gradient fur", "striped fur",
        "ugly bastard", "very long braid",
    ]
    assert len(appearance_hair_makeup_audit["decisions"]) == 103
    assert len(appearance_hair_makeup_audit["relationships"]) == 77
    assert appearance_hair_makeup_audit["constraints"] == []
    assert len(appearance_hair_makeup_audit["allowed_dimensions"]) == 3
    assert len(appearance_hair_makeup_audit["modifier_values"]) == 7
    assert len(appearance_hair_makeup_audit["holds"]) == 16
    assert len(appearance_hair_makeup_audit["identity_reviews"]) == 23
    assert len(appearance_hair_makeup_audit["merge_candidates"]) == 7
    appearance_hair_makeup_decisions = {
        decision["tag"]: decision
        for decision in appearance_hair_makeup_audit["decisions"]
    }
    assert all(
        appearance_hair_makeup_decisions[tag].get("research_basis")
        for tag in appearance_hair_makeup_audit["selection"][
            "source_less_tags"
        ]
    )
    assert appearance_hair_makeup_decisions["fur"]["category"] == (
        "uncategorized"
    )
    assert appearance_hair_makeup_decisions["japari bun"]["category"] == (
        "food"
    )
    assert appearance_hair_makeup_decisions["braided ponytail"][
        "category"
    ] == "braid"
    assert appearance_hair_makeup_decisions["buzz cut"]["category"] == (
        "hair_style"
    )
    assert appearance_hair_makeup_decisions["furry hybrid"]["category"] == (
        "furry"
    )
    declared_appearance_tags = {
        decision["tag"]
        for decision in appearance_hair_makeup_audit["decisions"]
    } | set(
        appearance_hair_makeup_audit["selection"]["family_companion_tags"]
    )
    appearance_relationship_endpoints = {
        endpoint
        for relationship in appearance_hair_makeup_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert appearance_relationship_endpoints <= declared_appearance_tags
    assert clothing_state_audit["selection"]["effective_family_count"] == 68
    assert clothing_state_audit["selection"]["missing_tag_additions"] == [
        "above-cleavage cutout", "animal cutout", "anus cutout",
        "arm cutout", "breast cutouts", "circle cutout",
        "clitoris cutout", "cross cutout", "cutout below navel",
        "leg cutout", "pussy cutout", "star cutout", "triangle cutout",
    ]
    assert len(clothing_state_audit["decisions"]) == 81
    assert len(clothing_state_audit["relationships"]) == 41
    assert clothing_state_audit["constraints"] == []
    assert clothing_state_audit["allowed_dimensions"] == []
    assert clothing_state_audit["modifier_values"] == []
    assert len(clothing_state_audit["holds"]) == 22
    assert len(clothing_state_audit["identity_reviews"]) == 20
    assert len(clothing_state_audit["merge_candidates"]) == 5
    clothing_state_decisions = {
        decision["tag"]: decision
        for decision in clothing_state_audit["decisions"]
    }
    assert clothing_state_decisions["argyle cutout"]["category"] == "cutout"
    for compatibility_only in ('baggy', 'cutout', 'pull', 'rolled up', 'tight'):
        assert clothing_state_decisions[compatibility_only]['category'] == 'uncategorized'
    assert clothing_state_decisions['breast cutout']['category'] == 'cutout'
    assert clothing_state_decisions["leash pull"]["category"] == "pulling"
    assert clothing_state_decisions["partially undressed"]["category"] == (
        "missing_clothing"
    )
    assert clothing_state_decisions["torn"]["category"] == "effects"
    assert all(
        clothing_state_decisions[tag]["content_sensitivity"][
            "minimum_rating"
        ] == "explicit"
        for tag in ("anus cutout", "clitoris cutout", "pussy cutout")
    )
    assert len(second_pass_audit["decisions"]) == 44
    assert second_pass_audit["selection"]["missing_tag_additions"] == [
        "arm around another's back"
    ]
    assert len(second_pass_audit["relationships"]) == 14
    assert second_pass_audit["constraints"] == []
    assert second_pass_audit["allowed_dimensions"] == []
    assert second_pass_audit["modifier_values"] == [{
        "tag": "long tail",
        "base": "tail",
        "family": "modifier_size",
        "value": "long",
    }]
    assert len(second_pass_audit["holds"]) == 14
    assert len(second_pass_audit["identity_reviews"]) == 5
    assert second_pass_audit["merge_candidates"] == []
    second_pass_decisions = {
        decision["tag"]: decision
        for decision in second_pass_audit["decisions"]
    }
    assert second_pass_decisions["arm around another's back"]["add"] is True
    assert second_pass_decisions["long tail"]["category"] == "tail"
    assert second_pass_decisions["large eyes"]["category"] == (
        "appearance_eyes"
    )
    assert second_pass_decisions["teal eyes"]["category"] == "appearance_eyes"
    for compatibility_only in (':x', '=3', 'arm around back', 'arm around waist', 'arms around waist', 'big nose', 'bunny pose', 'cabbie hat', 'fiery eye', 'hair tucking', 'hair twirling', 'hand on hip', 'hands on hips', 'hat removed', 'holding eyewear', 'holding helmet', 'object hug', 'oval-shaped eyes'):
        assert second_pass_decisions[compatibility_only]['category'] == 'uncategorized'
    assert second_pass_decisions['hand between legs']['category'] == 'pose'
    assert second_pass_decisions['lion nose']['category'] == 'appearance_face'
    assert second_pass_decisions['one knee']['category'] == 'pose'
    assert second_pass_decisions['spaceship hair ornament']['category'] == 'hair_ornament'
    clock_decision = next(
        decision
        for audit in audits
        for decision in audit["decisions"]
        if decision["tag"] == "clock eyes"
    )
    assert clock_decision["category"] == "pupils"
    assert kimono_audit["selection"]["effective_family_count"] == 36
    assert kimono_audit["selection"]["exact_wiki_match_count"] == 56
    assert len(kimono_audit["decisions"]) == 48
    assert sum(
        bool(item.get("add")) for item in kimono_audit["decisions"]
    ) == 20
    assert len(kimono_audit["relationships"]) == 47
    assert len(kimono_audit["allowed_dimensions"]) == 4
    assert len(kimono_audit["modifier_values"]) == 22
    assert len(kimono_audit["holds"]) == 24
    assert len(kimono_audit["identity_reviews"]) == 20
    assert not any(
        review["decision"] == "merge_candidate"
        for review in kimono_audit["identity_reviews"]
    )
    kimono_decisions = {
        decision["tag"]: decision for decision in kimono_audit["decisions"]
    }
    assert kimono_decisions["kimono on shoulders"]["category"] == "kimono"
    assert kimono_decisions["karaginu mo"]["category"] == "clothing_2"
    assert kimono_decisions["yukata lift"]["category"] == "lifting"
    assert body_decisions["mechanical womb"]["research_basis"]["kind"] == (
        "reviewed_multi_source_evidence"
    )
    assert body_decisions["embedded penetrable sex toy"]["research_basis"][
        "kind"
    ] == "reviewed_external_evidence"
    see_through_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_see_through_001"
    )
    assert len(see_through_audit["selection"]["family_companion_tags"]) == 18
    assert see_through_audit["selection"]["family_companion_tags"][:3] == [
        "see-through", "see-through body", "see-through breasts",
    ]
    assert see_through_audit["selection"]["family_companion_tags"][-3:] == [
        "see-through swimsuit", "transparent object", "transparent umbrella",
    ]
    assert see_through_audit["selection"]["missing_tag_additions"] == [
        "hollow body", "transparent body", "translucent body", "x-ray glasses",
    ]
    see_through_decisions = {
        decision["tag"]: decision for decision in see_through_audit["decisions"]
    }
    assert see_through_decisions["see-through"]["category"] == 'see_through'
    assert see_through_decisions["see-through breasts"]["category"] == (
        'see_through'
    )
    assert see_through_decisions["see-through silhouette"]["category"] == (
        "composition"
    )
    assert see_through_decisions["x-ray glasses"]["category"] == "eyewear"
    shirt_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_shirt_001"
    )
    assert len(shirt_audit["selection"]["family_companion_tags"]) == 80
    assert shirt_audit["selection"]["family_companion_tags"][:3] == [
        "aqua shirt", "black shirt", "black striped shirt",
    ]
    assert shirt_audit["selection"]["family_companion_tags"][-3:] == [
        "shirt under shirt", "shirt under sweater", "single-shoulder shirt",
    ]
    assert shirt_audit["selection"]["missing_tag_additions"][:3] == [
        "adjusting shirt", "camouflage shirt", "chiffon shirt",
    ]
    assert shirt_audit["selection"]["missing_tag_additions"][-3:] == [
        "shirt under shirt", "shirt under sweater", "single-shoulder shirt",
    ]
    assert len(shirt_audit["selection"]["missing_tag_additions"]) == 17
    assert shirt_audit["selection"]["existence_review_candidates"] == [
        "black striped shirt", "blue striped shirt", "magenta shirt",
    ]
    assert shirt_audit["selection"]["excluded_missing_candidates"] == [
        "shirt under dress",
    ]
    assert len(shirt_audit["decisions"]) == 75
    shirt_decisions = {
        decision["tag"]: decision for decision in shirt_audit["decisions"]
    }
    assert shirt_decisions["frilled shirt collar"]["category"] == "collar"
    assert shirt_decisions["adjusting shirt"]["category"] == "adjusting"
    assert shirt_decisions["shirt behind neck"]["category"] == "lifting"
    assert shirt_decisions["black undershirt"]["research_basis"]["kind"] == (
        "reviewed_multi_source_evidence"
    )
    dress_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_dress_001"
    )
    assert dress_audit["selection"]["effective_family_count"] == 69
    assert len(dress_audit["selection"]["missing_tag_additions"]) == 32
    assert dress_audit["selection"]["missing_tag_additions"][:3] == [
        "gold dress", "argyle dress", "asymmetrical dress",
    ]
    assert dress_audit["selection"]["missing_tag_additions"][-3:] == [
        "tied dress", "wringing dress", "dress ribbon",
    ]
    assert dress_audit["selection"]["existence_review_candidates"] == [
        "cake dress", "feather dress", "half-dress",
    ]
    assert len(dress_audit["decisions"]) == 108
    dress_decisions = {
        decision["tag"]: decision for decision in dress_audit["decisions"]
    }
    assert dress_decisions["dress removed"]["category"] == "missing_clothing"
    assert dress_decisions["side slit"]["category"] == "modifications"
    assert dress_decisions["skirt basket"]["category"] == "holding"
    assert dress_decisions["turtleneck dress"]["category"] == "clothing_dresses"
    assert dress_decisions["china dress"]["add_aliases"] == [
        "qipao", "chinese dress",
    ]
    skirt_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_skirt_001"
    )
    assert skirt_audit["selection"]["effective_family_count"] == 69
    assert len(skirt_audit["selection"]["missing_tag_additions"]) == 50
    assert skirt_audit["selection"]["missing_tag_additions"][:3] == [
        "armored skirt", "asymmetrical skirt", "button up skirt",
    ]
    assert skirt_audit["selection"]["missing_tag_additions"][-3:] == [
        "kilt", "mamianqun", "pumpkin skirt",
    ]
    assert skirt_audit["selection"]["existence_review_candidates"] == [
        "black pleated skirt", "dark blue skirt", "bow skirt",
        "fruit underskirt", "bikini under skirt", "skirt under kimono",
        "skirt fan", "spank skirt", "spiked skirt", "studded skirt",
        "tied skirt", "chima",
    ]
    assert len(skirt_audit["decisions"]) == 114
    skirt_decisions = {
        decision["tag"]: decision for decision in skirt_audit["decisions"]
    }
    assert skirt_decisions["belt skirt"]["category"] == "belt"
    assert skirt_decisions["skirt around one leg"]["category"] == "clothes_pull"
    assert skirt_decisions["skirt set"]["category"] == "clothing_2"
    assert skirt_decisions["skirt suit"]["category"] == "clothing_2"
    assert skirt_decisions["petticoat"]["category"] == "skirt"
    assert skirt_decisions["tutu"]["category"] == "skirt"
    assert skirt_decisions["circle skirt"]["notes"].endswith(
        "not merely a garment cut from circular fabric."
    )
    skirt_dimensions = {
        item["family"]: item["values"]
        for item in skirt_audit["allowed_dimensions"]
        if item["tag"] == "skirt"
    }
    assert "dark blue" in skirt_dimensions["modifier_color"]
    pants_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_pants_001"
    )
    assert pants_audit["selection"]["effective_family_count"] == 38
    assert len(pants_audit["selection"]["missing_tag_additions"]) == 32
    assert pants_audit["selection"]["missing_tag_additions"][:3] == [
        "high-visibility clothing", "aqua pants", "argyle pants",
    ]
    assert pants_audit["selection"]["missing_tag_additions"][-3:] == [
        "taut pants", "two-tone pants", "unworn pants",
    ]
    assert len(pants_audit["selection"]["existence_review_candidates"]) == 14
    assert len(pants_audit["decisions"]) == 72
    pants_decisions = {
        decision["tag"]: decision for decision in pants_audit["decisions"]
    }
    assert pants_decisions["hand down pants"]["category"] == "uncategorized"
    assert pants_decisions["chaps"]["category"] == "clothing_bottoms"
    assert pants_decisions["pant suit"]["category"] == "clothing_2"
    assert pants_decisions["torn jeans"]["category"] == "pants"
    assert pants_decisions["pants"]["add_aliases"] == [
        "slacks", "trousers",
    ]
    pants_dimensions = {
        item["family"]: item["values"]
        for item in pants_audit["allowed_dimensions"]
        if item["tag"] == "pants"
    }
    assert pants_dimensions["modifier_material"] == [
        "fur", "latex", "leather",
    ]
    assert pants_dimensions["modifier_pattern"] == [
        "argyle", "camouflage", "checkered", "gingham",
        "multicolored", "plaid", "striped", "two-tone",
    ]
    shorts_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_shorts_001"
    )
    assert shorts_audit["selection"]["effective_family_count"] == 42
    assert len(shorts_audit["selection"]["missing_tag_additions"]) == 44
    assert shorts_audit["selection"]["missing_tag_additions"][:3] == [
        "adjusting shorts", "argyle shorts", "baggy shorts",
    ]
    assert shorts_audit["selection"]["missing_tag_additions"][-3:] == [
        "torn bike shorts", "two-tone shorts", "wet shorts",
    ]
    assert len(shorts_audit["selection"]["existence_review_candidates"]) == 8
    assert len(shorts_audit["decisions"]) == 84
    shorts_decisions = {
        decision["tag"]: decision for decision in shorts_audit["decisions"]
    }
    assert shorts_decisions["dark blue shorts"]["category"] == "shorts"
    assert shorts_decisions["legwear under shorts"]["category"] == "clothing_bottoms"
    assert shorts_decisions["short shorts"]["category"] == "shorts"
    assert shorts_decisions["shorts around one leg"]["category"] == "clothes_pull"
    assert shorts_decisions["basketball shorts"]["category"] == "shorts"
    assert shorts_decisions["short shorts"]["add_aliases"] == [
        "booty shorts", "hot pants", "hotpants", "minishorts",
    ]
    assert shorts_decisions["bike shorts under shorts"]["add_aliases"] == [
        "shorts under shorts",
    ]
    shorts_dimensions = {
        item["family"]: item["values"]
        for item in shorts_audit["allowed_dimensions"]
        if item["tag"] == "shorts"
    }
    assert "dark blue" in shorts_dimensions["modifier_color"]
    panties_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_panties_001"
    )
    assert panties_audit["selection"]["effective_family_count"] == 21
    assert len(panties_audit["selection"]["missing_tag_additions"]) == 62
    assert panties_audit["selection"]["missing_tag_additions"][:3] == [
        "backless panties", "blood on panties", "boyshort panties",
    ]
    assert panties_audit["selection"]["missing_tag_additions"][-3:] == [
        "thong panties", "two-tone panties", "zipper panties",
    ]
    assert len(panties_audit["selection"]["existence_review_candidates"]) == 21
    assert len(panties_audit["decisions"]) == 127
    panties_decisions = {
        decision["tag"]: decision for decision in panties_audit["decisions"]
    }
    assert panties_decisions["hand down panties"]["category"] == "uncategorized"
    assert panties_decisions["hand in panties"]["category"] == "sex"
    assert panties_decisions["panties removed"]["category"] == "uncategorized"
    assert panties_decisions["thong"]["category"] == "clothing_underwear"
    assert panties_decisions["thong panties"]["category"] == "panties"
    assert panties_decisions["panties aside"]["category"] == "clothes_pull"
    assert panties_decisions["panties visible through clothes"]["category"] == (
        "see_through_clothing"
    )
    assert panties_decisions["bear panties"]["add_aliases"] == [
        "bear print panties",
    ]
    bra_underwear_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_bra_underwear_001"
    )
    assert bra_underwear_audit["selection"]["effective_family_count"] == 75
    assert len(bra_underwear_audit["selection"]["missing_tag_additions"]) == 95
    assert bra_underwear_audit["selection"]["missing_tag_additions"][:3] == [
        "adhesive bra", "adjusting bra", "aqua male underwear",
    ]
    assert bra_underwear_audit["selection"]["missing_tag_additions"][-3:] == [
        "wet male underwear", "yellow male underwear", "yellow sports bra",
    ]
    assert len(
        bra_underwear_audit["selection"]["existence_review_candidates"]
    ) == 16
    assert len(bra_underwear_audit["decisions"]) == 154
    bra_underwear_decisions = {
        decision["tag"]: decision
        for decision in bra_underwear_audit["decisions"]
    }
    assert bra_underwear_decisions["beltbra"]["category"] == "uncategorized"
    assert bra_underwear_decisions["fundoshi"]["category"] == "clothing_2"
    assert bra_underwear_decisions["sports bra"]["category"] == "bra"
    assert bra_underwear_decisions["organic bra"]["category"] == (
        "appearance_body"
    )
    assert bra_underwear_decisions["claw bra"]["category"] == (
        "appearance_body"
    )
    assert bra_underwear_decisions["polka dot swimsuit"]["category"] == (
        "swimsuit"
    )
    assert bra_underwear_decisions["strawberry print bra"]["aliases"] == [
        "strawberry bra",
    ]
    assert bra_underwear_audit["identity_reviews"][0]["tags"] == [
        "beltbra", "belt bra",
    ]
    swimsuit_bikini_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_swimsuit_bikini_001"
    )
    assert swimsuit_bikini_audit["selection"]["effective_family_count"] == 75
    assert len(swimsuit_bikini_audit["selection"]["missing_tag_additions"]) == 68
    assert swimsuit_bikini_audit["selection"]["existence_review_candidates"] == [
        "front zipper swimsuit", "highleg swimsuit", "o-ring swimsuit",
        "bikini lift",
    ]
    assert len(swimsuit_bikini_audit["decisions"]) == 166
    swimsuit_bikini_decisions = {
        decision["tag"]: decision
        for decision in swimsuit_bikini_audit["decisions"]
    }
    assert swimsuit_bikini_decisions["bikini"]["category"] == "bikini"
    assert swimsuit_bikini_decisions["tankini"]["category"] == "swimsuit"
    assert swimsuit_bikini_decisions["swimsuit aside"]["category"] == (
        "clothes_pull"
    )
    assert swimsuit_bikini_decisions["bikini bottom aside"]["category"] == (
        "clothes_pull"
    )
    assert swimsuit_bikini_decisions["front zipper swimsuit"]["category"] == (
        "swimsuit"
    )
    assert swimsuit_bikini_decisions["highleg swimsuit"]["category"] == (
        "swimsuit"
    )
    assert swimsuit_bikini_decisions["o-ring swimsuit"]["category"] == (
        "swimsuit"
    )
    assert swimsuit_bikini_decisions["bikini lift"]["category"] == (
        "lifting"
    )
    assert swimsuit_bikini_audit["identity_reviews"][0]["decision"] == (
        "merge_candidate"
    )
    composition_background_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"]
        == "km04_semantic_family_composition_background_001"
    )
    assert composition_background_audit["selection"]["effective_family_count"] == 133
    assert len(
        composition_background_audit["selection"]["missing_tag_additions"]
    ) == 37
    assert composition_background_audit["selection"][
        "existence_review_candidates"
    ] == ["starry background"]
    assert len(composition_background_audit["decisions"]) == 170
    composition_background_decisions = {
        decision["tag"]: decision
        for decision in composition_background_audit["decisions"]
    }
    assert composition_background_decisions["dutch angle"]["category"] == (
        "camera_angle"
    )
    assert composition_background_decisions["everyone"]["category"] == (
        "image_subject_count"
    )
    assert composition_background_decisions["bad anatomy"]["category"] == (
        "image"
    )
    assert composition_background_decisions["nature"]["category"] == (
        "subject_focus"
    )
    assert composition_background_decisions["polka dot"]["category"] == (
        "modifier_pattern"
    )
    assert composition_background_decisions["starry background"]["category"] == (
        "scene_background"
    )
    assert any(
        review["tags"] == ["male pov", "pov"]
        and review["decision"] == "keep_separate"
        for review in composition_background_audit["identity_reviews"]
    )
    subject_structure_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"]
        == "km04_semantic_family_subject_structure_001"
    )
    assert subject_structure_audit["selection"]["effective_family_count"] == 128
    assert len(subject_structure_audit["selection"]["missing_tag_additions"]) == 46
    assert len(subject_structure_audit["decisions"]) == 124
    subject_structure_decisions = {
        decision["tag"]: decision
        for decision in subject_structure_audit["decisions"]
    }
    assert subject_structure_decisions["mixed species"]["category"] == (
        "subject_relationship"
    )
    assert subject_structure_decisions["interspecies"]["category"] == (
        "interspecies"
    )
    assert subject_structure_decisions["kemonomimi with human"][
        "remove_inline_implies"
    ] == ["interspecies"]
    assert subject_structure_decisions["child with child"][
        "canonical_name"
    ] == "child on child"
    assert subject_structure_decisions["child with child"][
        "content_sensitivity"
    ]["minimum_rating"] == "explicit"
    assert len(subject_structure_audit["constraints"]) == 25
    species_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_species_001"
    )
    assert species_audit["selection"]["effective_family_count"] == 147
    assert len(species_audit["selection"]["missing_tag_additions"]) == 9
    assert species_audit["selection"]["existence_review_candidates"] == [
        "asian", "devil", "devil girl", "human", "kemonomimi", "spirit",
        "white tiger girl",
    ]
    assert len(species_audit["decisions"]) == 106
    species_decisions = {
        decision["tag"]: decision
        for decision in species_audit["decisions"]
    }
    assert species_decisions["cyclops"]["category"] == "appearance_eyes"
    assert species_decisions["giant"]["category"] == "appearance_body"
    assert species_decisions["witch"]["category"] == "subject_role"
    assert species_decisions["human"]["category"] == "species"
    assert species_decisions["bear girl"]["remove_inline_implies"] == [
        "bear ears",
    ]
    assert species_decisions["raccoon girl"]["remove_inline_implies"] == [
        "raccoon ears", "raccoon tail", "raccoon facial mark",
    ]
    assert species_decisions["kemonomimi"]["remove_inline_implies"] == [
        "animal ears",
    ]
    assert species_decisions["white tiger girl"]["remove_inline_implies"] == [
        "tiger girl", "tiger ears", "tiger tail", "tiger striped", "white fur",
    ]
    assert len(species_audit["holds"]) == 34
    assert len(species_audit["identity_reviews"]) == 21
    assert sum(
        review["decision"] == "merge_candidate"
        for review in species_audit["identity_reviews"]
    ) == 2
    objects_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_objects_001"
    )
    assert objects_audit["selection"]["effective_family_count"] == 138
    assert objects_audit["selection"]["exact_wiki_match_count"] == 125
    assert objects_audit["selection"]["missing_tag_additions"] == []
    assert objects_audit["selection"]["existence_review_candidates"] == [
        "club", "feather wand", "giant teacup", "gradient feathers",
        "hose around leg", "magic restraints", "magic symbol",
    ]
    assert len(objects_audit["decisions"]) == 138
    object_decisions = {
        decision["tag"]: decision for decision in objects_audit["decisions"]
    }
    assert object_decisions["basketball"]["category"] == "theme"
    assert object_decisions["basketball (object)"]["category"] == "objects"
    assert object_decisions["magic restraints"]["category"] == "effects"
    assert object_decisions["petals on liquid"]["category"] == "composition"
    assert object_decisions["bit gag"]["category"] == "sexual"
    assert object_decisions["sun"]["category"] == "scene"
    assert object_decisions["club"]["category"] == "uncategorized"
    assert len(objects_audit["relationships"]) == 96
    assert objects_audit["allowed_dimensions"] == [
        {
            "tag": "feathers",
            "family": "modifier_color",
            "mode": "only",
            "values": ["black", "blue", "green", "red", "white"],
            "reason": (
                "The five reviewed exact color-plus-feathers identities form "
                "the currently supported reusable feather color family; "
                "unattested colors are not invented."
            ),
        }
    ]
    assert len(objects_audit["modifier_values"]) == 5
    assert len(objects_audit["holds"]) == 67
    assert len(objects_audit["identity_reviews"]) == 15
    assert sum(
        review["decision"] == "merge_candidate"
        for review in objects_audit["identity_reviews"]
    ) == 3
    accessories_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_clothing_accessories_001"
    )
    assert accessories_audit["selection"]["effective_family_count"] == 120
    assert accessories_audit["selection"]["exact_wiki_match_count"] == 119
    assert accessories_audit["selection"]["missing_tag_additions"] == []
    assert accessories_audit["selection"]["existence_review_candidates"] == [
        "feather armlet",
    ]
    assert len(accessories_audit["decisions"]) == 120
    accessory_decisions = {
        decision["tag"]: decision for decision in accessories_audit["decisions"]
    }
    assert accessory_decisions["barefoot sandals (jewelry)"][
        "canonical_name"
    ] == "barefoot sandals"
    assert accessory_decisions["ankh"]["category"] == "shapes"
    assert accessory_decisions["blush stickers"]["category"] == "facial_mark"
    assert "do not by themselves establish blush" in accessory_decisions[
        "blush stickers"
    ]["notes"]
    assert accessory_decisions["bindi"]["category"] == "facial_mark"
    assert accessory_decisions["goggles"]["category"] == "eyewear"
    assert accessory_decisions["diving mask"]["category"] == "eyewear"
    assert accessory_decisions["monocle"]["category"] == "eyewear"
    assert accessory_decisions["scouter"]["category"] == "eyewear"
    assert accessory_decisions["ski goggles"]["category"] == "eyewear"
    assert "trusted identity" in accessory_decisions["bespectacled"]["notes"]
    assert accessory_decisions["headlamp"]["category"] == "objects"
    assert accessory_decisions["visor cap"]["category"] == "headwear"
    assert accessory_decisions["feather armlet"]["category"] == (
        "jewelry"
    )
    assert len(accessories_audit["relationships"]) == 77
    assert accessories_audit["allowed_dimensions"] == []
    assert accessories_audit["modifier_values"] == []
    assert len(accessories_audit["holds"]) == 76
    blush_sticker_hold = next(
        hold
        for hold in accessories_audit["holds"]
        if hold["subject"] == "blush stickers"
    )
    assert blush_sticker_hold["candidates"] == [
        "blush", "sticker", "embarrassed",
    ]
    assert "permanent character decoration" in blush_sticker_hold["reason"]
    assert len(accessories_audit["identity_reviews"]) == 20
    assert not any(
        review["decision"] == "merge_candidate"
        for review in accessories_audit["identity_reviews"]
    )
    assert not any(
        relation["source"] == "feather armlet"
        for relation in accessories_audit["relationships"]
    )
    general_apparel_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_general_apparel_001"
    )
    assert general_apparel_audit["selection"]["effective_family_count"] == 129
    assert general_apparel_audit["selection"]["exact_wiki_match_count"] == 123
    assert general_apparel_audit["selection"]["ranked_tags"][:3] == [
        "animal ear legwear", "ankle socks", "arm strap",
    ]
    assert general_apparel_audit["selection"]["ranked_tags"][-3:] == [
        "unworn clothes", "vertical-striped clothes", "winter clothes",
    ]
    assert general_apparel_audit["selection"]["missing_tag_additions"] == []
    assert general_apparel_audit["selection"][
        "existence_review_candidates"
    ] == [
        "egyptian attire", "greek clothes", "floating clothes",
        "through clothes", "untied",
    ]
    assert len(general_apparel_audit["decisions"]) == 129
    assert len(general_apparel_audit["relationships"]) == 36
    assert len(general_apparel_audit["holds"]) == 56
    assert len(general_apparel_audit["identity_reviews"]) == 18
    assert len(general_apparel_audit["allowed_dimensions"]) == 1
    assert len(general_apparel_audit["modifier_values"]) == 4
    declared_family_tags = {
        decision["tag"] for decision in general_apparel_audit["decisions"]
    } | set(general_apparel_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in general_apparel_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    assert earrings_audit["selection"]["effective_family_count"] == 29
    assert earrings_audit["selection"]["exact_wiki_match_count"] == 36
    assert earrings_audit["selection"]["source_less_tags"] == []
    assert len(earrings_audit["decisions"]) == 36
    assert sum(
        bool(item.get("add")) for item in earrings_audit["decisions"]
    ) == 9
    assert len(earrings_audit["relationships"]) == 37
    assert len(earrings_audit["allowed_dimensions"]) == 2
    assert len(earrings_audit["modifier_values"]) == 3
    assert len(earrings_audit["holds"]) == 32
    assert len(earrings_audit["identity_reviews"]) == 9
    assert sum(
        review["decision"] == "merge_candidate"
        for review in earrings_audit["identity_reviews"]
    ) == 1
    earrings_decisions = {
        decision["tag"]: decision for decision in earrings_audit["decisions"]
    }
    assert earrings_decisions["ear cuffs"]["category"] == "jewelry"
    assert earrings_decisions["dangle earrings"]["research_basis"]
    assert earrings_decisions["drop earrings"]["research_basis"]
    declared_earring_tags = {
        decision["tag"] for decision in earrings_audit["decisions"]
    } | set(earrings_audit["selection"]["family_companion_tags"])
    earring_relationship_endpoints = {
        endpoint
        for relationship in earrings_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert earring_relationship_endpoints <= declared_earring_tags
    assert skin_audit["selection"]["effective_family_count"] == 47
    assert skin_audit["selection"]["exact_wiki_match_count"] == 36
    assert skin_audit["selection"]["source_less_tags"] == [
        "dark blue-grey skin", "metalic skin",
        "water droplets cover her glistening skin",
    ]
    assert len(skin_audit["decisions"]) == 39
    assert sum(bool(item.get("add")) for item in skin_audit["decisions"]) == 7
    assert len(skin_audit["relationships"]) == 18
    assert skin_audit["allowed_dimensions"] == []
    assert skin_audit["modifier_values"] == []
    assert len(skin_audit["holds"]) == 39
    assert len(skin_audit["identity_reviews"]) == 18
    assert sum(
        review["decision"] == "merge_candidate"
        for review in skin_audit["identity_reviews"]
    ) == 1
    skin_decisions = {
        decision["tag"]: decision for decision in skin_audit["decisions"]
    }
    assert skin_decisions["albino"]["category"] == "appearance_skin"
    assert skin_decisions["deep skin"]["category"] == "grabbing"
    assert skin_decisions["gradient skin"]["category"] == "appearance_skin"
    assert skin_decisions["metalic skin"]["category"] == "uncategorized"
    assert skin_decisions[
        "water droplets cover her glistening skin"
    ]["category"] == "uncategorized"
    assert all(
        skin_decisions[tag].get("research_basis")
        for tag in skin_audit["selection"]["source_less_tags"]
    )
    declared_skin_tags = {
        decision["tag"] for decision in skin_audit["decisions"]
    } | set(skin_audit["selection"]["family_companion_tags"])
    skin_relationship_endpoints = {
        endpoint
        for relationship in skin_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert skin_relationship_endpoints <= declared_skin_tags
    assert neckwear_audit["selection"]["effective_family_count"] == 48
    assert neckwear_audit["selection"]["exact_wiki_match_count"] == 37
    assert neckwear_audit["selection"]["source_less_tags"] == []
    assert len(neckwear_audit["decisions"]) == 36
    assert sum(
        bool(item.get("add")) for item in neckwear_audit["decisions"]
    ) == 6
    assert len(neckwear_audit["relationships"]) == 31
    assert neckwear_audit["allowed_dimensions"] == []
    assert len(neckwear_audit["modifier_values"]) == 22
    assert len(neckwear_audit["holds"]) == 31
    assert len(neckwear_audit["identity_reviews"]) == 8
    assert not any(
        review["decision"] == "merge_candidate"
        for review in neckwear_audit["identity_reviews"]
    )
    neckwear_decisions = {
        decision["tag"]: decision
        for decision in neckwear_audit["decisions"]
    }
    assert neckwear_decisions["criss-cross halter"]["category"] == "modifications"
    assert neckwear_decisions["gorget"]["category"] == "armor"
    assert neckwear_decisions["long neck"]["category"] == "appearance_body"
    assert neckwear_decisions["strangling"]["category"] == "action"
    assert neckwear_decisions["jabot"]["research_basis"]
    declared_neckwear_tags = {
        decision["tag"] for decision in neckwear_audit["decisions"]
    } | set(neckwear_audit["selection"]["family_companion_tags"])
    neckwear_relationship_endpoints = {
        endpoint
        for relationship in neckwear_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert neckwear_relationship_endpoints <= declared_neckwear_tags
    assert bow_audit["selection"]["effective_family_count"] == 38
    assert bow_audit["selection"]["exact_wiki_match_count"] == 34
    assert bow_audit["selection"]["source_less_tags"] == ["bow skirt"]
    assert len(bow_audit["decisions"]) == 33
    assert sum(bool(item.get("add")) for item in bow_audit["decisions"]) == 1
    assert len(bow_audit["relationships"]) == 34
    assert bow_audit["allowed_dimensions"] == []
    assert len(bow_audit["modifier_values"]) == 17
    assert len(bow_audit["holds"]) == 34
    assert len(bow_audit["identity_reviews"]) == 9
    assert not any(
        review["decision"] == "merge_candidate"
        for review in bow_audit["identity_reviews"]
    )
    bow_decisions = {
        decision["tag"]: decision for decision in bow_audit["decisions"]
    }
    assert bow_decisions["bow skirt"]["category"] == "uncategorized"
    assert bow_decisions["drawing bow"]["category"] == "action"
    assert bow_decisions["bow legwear"]["research_basis"]
    declared_bow_tags = {
        decision["tag"] for decision in bow_audit["decisions"]
    } | set(bow_audit["selection"]["family_companion_tags"])
    bow_relationship_endpoints = {
        endpoint
        for relationship in bow_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert bow_relationship_endpoints <= declared_bow_tags
    assert animal_audit["selection"]["effective_family_count"] == 52
    assert animal_audit["selection"]["exact_wiki_match_count"] == 54
    assert animal_audit["selection"]["ranked_tags"][:3] == [
        "anglerfish", "black cat", "cat",
    ]
    assert animal_audit["selection"]["ranked_tags"][-3:] == [
        "white cat", "white tiger", "wolf",
    ]
    assert animal_audit["selection"]["existence_review_candidates"] == [
        "kyubi", "large animal", "panther",
    ]
    assert len(animal_audit["decisions"]) == 56
    assert sum(bool(item.get("add")) for item in animal_audit["decisions"]) == 4
    assert len(animal_audit["relationships"]) == 47
    assert len(animal_audit["holds"]) == 51
    assert len(animal_audit["identity_reviews"]) == 15
    assert animal_audit["allowed_dimensions"] == []
    assert animal_audit["modifier_values"] == []
    assert sum(
        review["decision"] == "merge_candidate"
        for review in animal_audit["identity_reviews"]
    ) == 1
    animal_decisions = {
        decision["tag"]: decision
        for decision in animal_audit["decisions"]
    }
    assert animal_decisions["cat mask"]["category"] == (
        "clothing_accessories"
    )
    assert animal_decisions["dragon"]["category"] == "fantasy_creature"
    assert animal_decisions["maneki-neko"]["category"] == "objects"
    assert animal_decisions["pet"]["category"] == "subject_role"
    assert animal_decisions["tanuki"]["category"] == "species"
    for silent_compatibility in ("kyubi", "large animal"):
        assert animal_decisions[silent_compatibility]["category"] == (
            "uncategorized"
        )
    assert animal_decisions["panther"]["category"] == "feline_animal"
    animal_specificity_targets = {
        relationship["source"]: relationship["targets"]
        for relationship in animal_audit["relationships"]
        if relationship["kind"] == "specificity"
    }
    for panthera_species in ("black panther", "leopard", "lion", "tiger"):
        assert animal_specificity_targets[panthera_species] == ["panther"]
    declared_family_tags = {
        decision["tag"] for decision in animal_audit["decisions"]
    } | set(animal_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in animal_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    jacket_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_jacket_001"
    )
    assert jacket_audit["selection"]["effective_family_count"] == 51
    assert jacket_audit["selection"]["exact_wiki_match_count"] == 73
    assert jacket_audit["selection"]["ranked_tags"][:3] == [
        "aqua jacket", "black jacket", "black leather jacket",
    ]
    assert jacket_audit["selection"]["ranked_tags"][-3:] == [
        "vertical-striped jacket", "white jacket", "yellow jacket",
    ]
    assert jacket_audit["selection"]["existence_review_candidates"] == [
        "backless jacket", "belted jacket", "black leather jacket",
        "eisenhower jacket", "fbi jacket",
    ]
    assert len(jacket_audit["decisions"]) == 73
    assert sum(bool(item.get("add")) for item in jacket_audit["decisions"]) == 23
    assert len(jacket_audit["relationships"]) == 73
    assert len(jacket_audit["holds"]) == 34
    assert len(jacket_audit["identity_reviews"]) == 20
    assert jacket_audit["allowed_dimensions"] == []
    assert jacket_audit["modifier_values"] == []
    assert sum(
        review["decision"] == "merge_candidate"
        for review in jacket_audit["identity_reviews"]
    ) == 1
    jacket_decisions = {
        decision["tag"]: decision
        for decision in jacket_audit["decisions"]
    }
    assert jacket_decisions["flak jacket"]["category"] == "armor"
    assert jacket_decisions["jacket grab"]["category"] == "grabbing"
    assert jacket_decisions["jacket over shoulder"]["category"] == (
        "on_shoulder"
    )
    assert jacket_decisions["jacket tug"]["category"] == "adjusting"
    declared_family_tags = {
        decision["tag"] for decision in jacket_audit["decisions"]
    } | set(jacket_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in jacket_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    sleeves_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_sleeves_001"
    )
    assert sleeves_audit["selection"]["effective_family_count"] == 54
    assert sleeves_audit["selection"]["exact_wiki_match_count"] == 83
    assert sleeves_audit["selection"]["ranked_tags"][:3] == [
        "asymmetrical sleeves", "black sleeves", "blue sleeves",
    ]
    assert sleeves_audit["selection"]["ranked_tags"][-3:] == [
        "white sleeves", "wide sleeves", "yellow sleeves",
    ]
    assert sleeves_audit["selection"]["existence_review_candidates"] == [
        "sleeves past elbows", "very long sleeves", "short-sleeved coat",
        "sleeveless leotard",
    ]
    assert len(sleeves_audit["decisions"]) == 86
    assert sum(bool(item.get("add")) for item in sleeves_audit["decisions"]) == 32
    assert len(sleeves_audit["relationships"]) == 37
    assert len(sleeves_audit["holds"]) == 27
    assert len(sleeves_audit["identity_reviews"]) == 22
    assert sleeves_audit["allowed_dimensions"] == []
    assert sleeves_audit["modifier_values"] == []
    assert sum(
        review["decision"] == "merge_candidate"
        for review in sleeves_audit["identity_reviews"]
    ) == 0
    sleeves_decisions = {
        decision["tag"]: decision
        for decision in sleeves_audit["decisions"]
    }
    assert sleeves_decisions["sleeve garter"]["category"] == (
        "clothing_accessories"
    )
    assert sleeves_decisions["pinching sleeves"]["category"] == "grabbing"
    assert sleeves_decisions["sleeves past elbows"]["category"] == (
        "sleeves_2"
    )
    assert sleeves_decisions["very long sleeves"]["category"] == (
        "uncategorized"
    )
    assert sleeves_decisions["sleeve grab"]["canonical_name"] == (
        "grabbing another's sleeve"
    )
    declared_family_tags = {
        decision["tag"] for decision in sleeves_audit["decisions"]
    } | set(sleeves_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in sleeves_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    hair_style_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_hair_style_001"
    )
    assert hair_style_audit["selection"]["effective_family_count"] == 99
    assert hair_style_audit["selection"]["exact_wiki_match_count"] == 73
    assert hair_style_audit["selection"]["ranked_tags"] == []
    assert hair_style_audit["selection"]["existence_review_candidates"] == [
        "folded hair", "heart hair",
    ]
    assert len(hair_style_audit["decisions"]) == 78
    assert sum(
        bool(item.get("add")) for item in hair_style_audit["decisions"]
    ) == 29
    assert len(hair_style_audit["relationships"]) == 27
    assert len(hair_style_audit["constraints"]) == 1
    assert len(hair_style_audit["holds"]) == 30
    assert len(hair_style_audit["identity_reviews"]) == 25
    assert hair_style_audit["allowed_dimensions"] == []
    assert hair_style_audit["modifier_values"] == []
    assert sum(
        review["decision"] == "merge_candidate"
        for review in hair_style_audit["identity_reviews"]
    ) == 1
    hair_style_decisions = {
        decision["tag"]: decision
        for decision in hair_style_audit["decisions"]
    }
    assert hair_style_decisions["detached hair"]["canonical_name"] == (
        "naturally detached hair"
    )
    assert hair_style_decisions["folded hair"]["category"] == "uncategorized"
    assert hair_style_decisions["heart hair"]["category"] == "uncategorized"
    assert hair_style_decisions["hair flip"]["category"] == "action"
    assert hair_style_decisions["hair down"]["category"] == "alternate"
    assert hair_style_decisions["hair tubes"]["category"] == "hair_ornament"
    declared_family_tags = {
        decision["tag"] for decision in hair_style_audit["decisions"]
    } | set(hair_style_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in hair_style_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    assert bangs_audit["selection"]["effective_family_count"] == 20
    assert bangs_audit["selection"]["exact_wiki_match_count"] == 21
    assert bangs_audit["selection"]["ranked_tags"] == []
    assert bangs_audit["selection"]["existence_review_candidates"] == [
        "dyed bangs", "medium bangs",
    ]
    assert len(bangs_audit["decisions"]) == 24
    assert sum(bool(item.get("add")) for item in bangs_audit["decisions"]) == 6
    assert len(bangs_audit["relationships"]) == 21
    assert len(bangs_audit["constraints"]) == 2
    assert len(bangs_audit["holds"]) == 23
    assert len(bangs_audit["identity_reviews"]) == 20
    assert bangs_audit["allowed_dimensions"] == []
    assert bangs_audit["modifier_values"] == []
    assert sum(
        review["decision"] == "merge_candidate"
        for review in bangs_audit["identity_reviews"]
    ) == 2
    bangs_decisions = {
        decision["tag"]: decision
        for decision in bangs_audit["decisions"]
    }
    assert bangs_decisions["dyed bangs"]["category"] == "uncategorized"
    assert bangs_decisions["medium bangs"]["category"] == "uncategorized"
    assert bangs_decisions["front braid"]["category"] == "braid"
    declared_family_tags = {
        decision["tag"] for decision in bangs_audit["decisions"]
    } | set(bangs_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in bangs_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    eyewear_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_eyewear_001"
    )
    assert eyewear_audit["selection"]["effective_family_count"] == 81
    assert eyewear_audit["selection"]["exact_wiki_match_count"] == 80
    assert eyewear_audit["selection"]["source_less_tags"] == [
        "eyewear removed",
    ]
    assert len(eyewear_audit["decisions"]) == 81
    assert sum(bool(item.get("add")) for item in eyewear_audit["decisions"]) == 45
    assert len(eyewear_audit["relationships"]) == 34
    assert len(eyewear_audit["constraints"]) == 7
    assert len(eyewear_audit["holds"]) == 41
    assert len(eyewear_audit["identity_reviews"]) == 16
    assert eyewear_audit["allowed_dimensions"] == []
    assert eyewear_audit["modifier_values"] == []
    assert sum(
        review["decision"] == "merge_candidate"
        for review in eyewear_audit["identity_reviews"]
    ) == 1
    eyewear_decisions = {
        decision["tag"]: decision
        for decision in eyewear_audit["decisions"]
    }
    assert eyewear_decisions["eyewear removed"]["category"] == (
        "uncategorized"
    )
    assert eyewear_decisions["alternate eyewear"]["category"] == "alternate"
    assert eyewear_decisions["eyewear view"]["category"] == "composition"
    assert eyewear_decisions["glasses case"]["category"] == "objects"
    assert eyewear_decisions["glass lens"]["category"] == "objects"
    declared_family_tags = {
        decision["tag"] for decision in eyewear_audit["decisions"]
    } | set(eyewear_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in eyewear_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    assert belt_audit["selection"]["effective_family_count"] == 78
    assert belt_audit["selection"]["exact_wiki_match_count"] == 59
    assert belt_audit["selection"]["source_less_tags"] == ["decorative belt"]
    assert len(belt_audit["decisions"]) == 60
    assert sum(bool(item.get("add")) for item in belt_audit["decisions"]) == 27
    assert len(belt_audit["relationships"]) == 59
    assert len(belt_audit["allowed_dimensions"]) == 5
    assert len(belt_audit["modifier_values"]) == 23
    assert len(belt_audit["holds"]) == 31
    assert len(belt_audit["identity_reviews"]) == 19
    assert not any(
        review["decision"] == "merge_candidate"
        for review in belt_audit["identity_reviews"]
    )
    belt_decisions = {
        decision["tag"]: decision
        for decision in belt_audit["decisions"]
    }
    assert belt_decisions["ammunition belt"]["category"] == "weapon"
    assert belt_decisions["hat belt"]["category"] == "hat"
    assert belt_decisions["belt collar"]["category"] == "collar"
    assert belt_decisions["belt bag"]["category"] == "objects"
    assert belt_decisions["holding belt"]["category"] == "holding"
    belt_dimensions = {
        item["family"]: item["values"]
        for item in belt_audit["allowed_dimensions"]
        if item["tag"] == "belt"
    }
    assert belt_dimensions["modifier_material"] == ["denim", "leather"]
    declared_family_tags = {
        decision["tag"] for decision in belt_audit["decisions"]
    } | set(belt_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in belt_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    assert leotard_audit["selection"]["effective_family_count"] == 79
    assert leotard_audit["selection"]["exact_wiki_match_count"] == 57
    assert leotard_audit["selection"]["source_less_tags"] == []
    assert len(leotard_audit["decisions"]) == 57
    assert sum(
        bool(item.get("add")) for item in leotard_audit["decisions"]
    ) == 25
    assert len(leotard_audit["relationships"]) == 56
    assert len(leotard_audit["allowed_dimensions"]) == 4
    assert len(leotard_audit["modifier_values"]) == 22
    assert len(leotard_audit["holds"]) == 29
    assert len(leotard_audit["identity_reviews"]) == 15
    assert not any(
        review["decision"] == "merge_candidate"
        for review in leotard_audit["identity_reviews"]
    )
    leotard_decisions = {
        decision["tag"]: decision
        for decision in leotard_audit["decisions"]
    }
    assert leotard_decisions["armored leotard"]["category"] == "armor"
    assert leotard_decisions["leotard aside"]["category"] == "clothes_pull"
    assert leotard_decisions["adjusting leotard"]["category"] == "adjusting"
    assert leotard_decisions["leotard lift"]["category"] == "lifting"
    declared_family_tags = {
        decision["tag"] for decision in leotard_audit["decisions"]
    } | set(leotard_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in leotard_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    coat_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_coat_001"
    )
    assert coat_audit["selection"]["effective_family_count"] == 79
    assert coat_audit["selection"]["exact_wiki_match_count"] == 68
    assert coat_audit["selection"]["source_less_tags"] == ["labcoat"]
    assert len(coat_audit["decisions"]) == 74
    assert sum(bool(item.get("add")) for item in coat_audit["decisions"]) == 40
    assert len(coat_audit["relationships"]) == 69
    assert len(coat_audit["allowed_dimensions"]) == 5
    assert len(coat_audit["modifier_values"]) == 23
    assert len(coat_audit["holds"]) == 32
    assert len(coat_audit["identity_reviews"]) == 19
    assert sum(
        review["decision"] == "merge_candidate"
        for review in coat_audit["identity_reviews"]
    ) == 1
    coat_decisions = {
        decision["tag"]: decision
        for decision in coat_audit["decisions"]
    }
    assert coat_decisions["labcoat"]["category"] == "uncategorized"
    assert coat_decisions["waistcoat"]["category"] == "vest"
    assert coat_decisions["surcoat"]["category"] == "clothing_tops"
    assert coat_decisions["peacoat"]["category"] == "outerwear"
    declared_family_tags = {
        decision["tag"] for decision in coat_audit["decisions"]
    } | set(coat_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in coat_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    grabbing_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_grabbing_001"
    )
    assert grabbing_audit["selection"]["effective_family_count"] == 81
    assert grabbing_audit["selection"]["exact_wiki_match_count"] == 70
    assert grabbing_audit["selection"]["source_less_tags"] == [
        "breast grab", "grabbing another's crotch", "grabbing own ankles",
    ]
    assert len(grabbing_audit["decisions"]) == 74
    assert sum(bool(item.get("add")) for item in grabbing_audit["decisions"]) == 40
    assert len(grabbing_audit["relationships"]) == 55
    assert len(grabbing_audit["holds"]) == 42
    assert len(grabbing_audit["identity_reviews"]) == 19
    assert grabbing_audit["allowed_dimensions"] == []
    assert grabbing_audit["modifier_values"] == []
    assert not any(
        review["decision"] == "merge_candidate"
        for review in grabbing_audit["identity_reviews"]
    )
    grabbing_decisions = {
        decision["tag"]: decision
        for decision in grabbing_audit["decisions"]
    }
    for compatibility_router in ('ankle grab', 'arm grab', 'ass grab', 'belly grab'):
        assert grabbing_decisions[compatibility_router]['category'] == 'grabbing'
    assert grabbing_decisions['breast grab']['category'] == 'grabbing'
    assert grabbing_decisions['grabbing']['category'] == 'grabbing'
    assert grabbing_decisions['leg grab']['category'] == 'grabbing'
    assert grabbing_decisions['thigh grab']['category'] == 'grabbing'
    assert grabbing_decisions["penis grab"]["canonical_name"] == (
        "grabbing another's penis"
    )
    assert grabbing_decisions["shirt grab"]["canonical_name"] == (
        "grabbing another's shirt"
    )
    assert grabbing_decisions["head grab"]["canonical_name"] == (
        "grabbing another's head"
    )
    assert grabbing_decisions["horn grab"]["canonical_name"] == (
        "holding another's horns"
    )
    assert grabbing_decisions["grabbing own ankles"]["canonical_name"] == (
        "holding own ankles"
    )
    declared_family_tags = {
        decision["tag"] for decision in grabbing_audit["decisions"]
    } | set(grabbing_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in grabbing_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    food_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_food_001"
    )
    assert food_audit["selection"]["effective_family_count"] == 53
    assert food_audit["selection"]["exact_wiki_match_count"] == 57
    assert food_audit["selection"]["ranked_tags"][:3] == [
        "bacon", "bad food", "bag of chips",
    ]
    assert food_audit["selection"]["ranked_tags"][-3:] == [
        "soup", "spoken food", "strawberry shortcake",
    ]
    assert food_audit["selection"]["existence_review_candidates"] == []
    assert len(food_audit["decisions"]) == 59
    assert sum(bool(item.get("add")) for item in food_audit["decisions"]) == 6
    assert len(food_audit["relationships"]) == 31
    assert len(food_audit["holds"]) == 31
    assert len(food_audit["identity_reviews"]) == 16
    assert food_audit["allowed_dimensions"] == []
    assert food_audit["modifier_values"] == []
    assert not any(
        review["decision"] == "merge_candidate"
        for review in food_audit["identity_reviews"]
    )
    food_decisions = {
        decision["tag"]: decision
        for decision in food_audit["decisions"]
    }
    assert food_decisions["bagged fish"]["category"] == "fish_animal"
    assert food_decisions["food bite"]["category"] == "effects"
    assert food_decisions["fruit cup"]["category"] == "food"
    assert food_decisions["spoken food"]["category"] == "text"
    assert food_decisions["incoming food"]["canonical_name"] == (
        "feeding viewer"
    )
    declared_family_tags = {
        decision["tag"] for decision in food_audit["decisions"]
    } | set(food_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in food_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    sex_acts_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_sex_acts_001"
    )
    assert sex_acts_audit["selection"]["effective_family_count"] == 122
    assert sex_acts_audit["selection"]["exact_wiki_match_count"] == 105
    assert sex_acts_audit["selection"]["ranked_tags"][:3] == [
        "69", "after anal", "after ejaculation",
    ]
    assert sex_acts_audit["selection"]["ranked_tags"][-3:] == [
        "water spray stimulation", "water stimulation",
        "water stream stimulation",
    ]
    assert sex_acts_audit["selection"]["corrective_companion_tags"] == [
        "rape", "imminent rape", "you gonna get raped",
    ]
    assert sex_acts_audit["selection"]["existence_review_candidates"] == [
        "close to orgasm", "cum on boy", "imminent stimulation",
    ]
    assert len(sex_acts_audit["decisions"]) == 122
    assert len(sex_acts_audit["relationships"]) == 74
    assert len(sex_acts_audit["holds"]) == 60
    assert len(sex_acts_audit["identity_reviews"]) == 17
    assert sex_acts_audit["allowed_dimensions"] == []
    assert sex_acts_audit["modifier_values"] == []
    assert sum(
        review["decision"] == "merge_candidate"
        for review in sex_acts_audit["identity_reviews"]
    ) == 2
    sex_decisions = {
        decision["tag"]: decision
        for decision in sex_acts_audit["decisions"]
    }
    assert sex_decisions["fucked silly"]["category"] == "expression"
    assert sex_decisions["implied futanari"]["category"] == "gender"
    assert sex_decisions["penis size difference"]["category"] == "penis"
    assert sex_decisions["immanent orgasm"]["canonical_name"] == (
        "imminent orgasm"
    )
    assert "fictional-AI domain" in sex_decisions["after rape"]["notes"]
    assert "consensual-non-consent (CNC)" in (
        sex_decisions["forced orgasm"]["notes"]
    )
    assert "non-consensual content" in (
        sex_decisions["forced orgasm"]["content_sensitivity"][
            "content_flags"
        ]
    )
    declared_family_tags = {
        decision["tag"] for decision in sex_acts_audit["decisions"]
    } | set(sex_acts_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in sex_acts_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    print_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_print_001"
    )
    assert print_audit["selection"]["effective_family_count"] == 58
    assert print_audit["selection"]["exact_wiki_match_count"] == 76
    assert print_audit["selection"]["ranked_tags"][:3] == [
        "american flag print", "anchor print", "animal print",
    ]
    assert print_audit["selection"]["ranked_tags"][-3:] == [
        "strawberry print", "tiger print", "triangle print",
    ]
    assert len(print_audit["selection"]["corrective_companion_tags"]) == 11
    assert print_audit["selection"]["existence_review_candidates"] == [
        "serval print",
    ]
    assert len(print_audit["decisions"]) == 78
    assert sum(bool(item.get("add")) for item in print_audit["decisions"]) == 20
    assert len(print_audit["relationships"]) == 41
    assert len(print_audit["holds"]) == 65
    assert len(print_audit["identity_reviews"]) == 18
    assert print_audit["allowed_dimensions"] == []
    assert print_audit["modifier_values"] == []
    assert sum(
        review["decision"] == "merge_candidate"
        for review in print_audit["identity_reviews"]
    ) == 3
    print_decisions = {
        decision["tag"]: decision
        for decision in print_audit["decisions"]
    }
    assert print_decisions["argyle"]["category"] == "modifier_pattern"
    assert print_decisions["single stripe"]["category"] == "striped"
    assert print_decisions["serval print"]["category"] == "uncategorized"
    assert print_decisions["pinstriped"]["canonical_name"] == (
        "pinstripe pattern"
    )
    declared_family_tags = {
        decision["tag"] for decision in print_audit["decisions"]
    } | set(print_audit["selection"]["family_companion_tags"])
    relationship_endpoints = {
        endpoint
        for relationship in print_audit["relationships"]
        for endpoint in (
            relationship["source"], *relationship.get("targets", [])
        )
    }
    assert relationship_endpoints <= declared_family_tags
    # Keep the established family index assertions below stable while these
    # newer cohorts receive explicit boundary assertions above.
    audits = [
        audit
        for audit in audits
        if audit["cohort_id"]
        not in {
            "km04_semantic_family_body_001",
            "km04_semantic_family_apparel_equipment_second_pass_001",
            "km04_semantic_family_appearance_hair_makeup_second_pass_001",
            "km04_semantic_family_body_markings_001",
            "km04_semantic_family_bangs_001",
            "km04_semantic_family_belt_001",
            "km04_semantic_family_bird_animals_second_pass_001",
            "km04_semantic_family_bra_underwear_001",
            "km04_semantic_family_canid_animals_second_pass_001",
            "km04_semantic_family_cape_cloak_001",
            "km04_semantic_family_clothing_accessories_001",
            "km04_semantic_family_clothing_bottoms_second_pass_001",
            "km04_semantic_family_clothing_state_second_pass_001",
            "km04_semantic_family_coat_001",
            "km04_semantic_family_color_001",
            "km04_semantic_family_composition_background_001",
            "km04_semantic_family_dress_001",
            "km04_semantic_family_eyewear_001",
            "km04_semantic_family_feline_animals_second_pass_001",
            "km04_semantic_family_fish_animals_second_pass_001",
            "km04_semantic_family_food_001",
            "km04_semantic_family_general_apparel_001",
            "km04_semantic_family_grabbing_001",
            "km04_semantic_family_hairband_headband_001",
            "km04_semantic_family_jacket_001",
            "km04_semantic_family_kimono_001",
            "km04_semantic_family_legwear_001",
            "km04_semantic_family_leotard_001",
            "km04_semantic_family_mammal_animals_second_pass_001",
            "km04_semantic_family_hair_style_001",
            "km04_semantic_family_image_presentation_second_pass_001",
            "km04_semantic_family_image_style_lighting_time_001",
            "km04_semantic_family_invertebrate_animals_second_pass_001",
            "km04_semantic_family_remaining_animal_prehistoric_second_pass_001",
            "km04_semantic_family_objects_001",
            "km04_semantic_family_panties_001",
            "km04_semantic_family_pants_001",
            "km04_semantic_family_print_001",
            "km04_semantic_family_pupils_sclera_001",
            "km04_semantic_family_remaining_noncharacter_second_pass_001",
            "km04_semantic_family_reptile_amphibian_animals_second_pass_001",
            "km04_protected_character_notes_001",
            "km04_semantic_family_scene_spatial_second_pass_001",
            "km04_semantic_family_theme_modifier_second_pass_001",
            "km04_semantic_family_see_through_001",
            "km04_semantic_family_sex_acts_001",
            "km04_semantic_family_shirt_001",
            "km04_semantic_family_shorts_001",
            "km04_semantic_family_skirt_001",
            "km04_semantic_family_sleeves_001",
            "km04_semantic_family_species_001",
            "km04_semantic_family_species_second_pass_001",
            "km04_semantic_family_subject_structure_001",
            "km04_semantic_family_swimsuit_bikini_001",
            "km04_semantic_family_upper_garments_001",
        }
    ]
    assert audits[38]["selection"]["ranked_tags"] == []
    assert len(audits[38]["selection"]["family_companion_tags"]) == 138
    assert audits[38]["selection"]["family_companion_tags"][:3] == [
        "3:", ":/", ":3",
    ]
    assert audits[38]["selection"]["family_companion_tags"][-3:] == [
        "worried", "x mouth", "yurie mouth",
    ]
    assert audits[38]["selection"]["missing_tag_additions"][:3] == [
        ";<", ";>", ";i",
    ]
    assert audits[38]["selection"]["missing_tag_additions"][-3:] == [
        "traumatized", "x mouth", "yurie mouth",
    ]
    assert len(audits[38]["selection"]["missing_tag_additions"]) == 36
    assert audits[38]["selection"]["existence_review_candidates"] == [
        ":x", "=3",
    ]
    assert audits[39]["selection"]["ranked_tags"] == []
    assert len(audits[39]["selection"]["family_companion_tags"]) == 127
    assert audits[39]["selection"]["family_companion_tags"][:3] == [
        "3 3", "6 9", "aegyo sal",
    ]
    assert audits[39]["selection"]["family_companion_tags"][-3:] == [
        "x x", "x-shaped pupils", "yellow eyes",
    ]
    assert audits[39]["selection"]["missing_tag_additions"][:3] == [
        "very big eyes", "rainbow eyes", "mismatched irises",
    ]
    assert audits[39]["selection"]["missing_tag_additions"][-3:] == [
        "lazy eye", "pleading eyes", "wall-eyed",
    ]
    assert len(audits[39]["selection"]["missing_tag_additions"]) == 37
    assert len(audits[39]["selection"]["existence_review_candidates"]) == 15
    assert audits[40]["selection"]["ranked_tags"] == []
    assert len(audits[40]["selection"]["family_companion_tags"]) == 107
    assert audits[40]["selection"]["family_companion_tags"][:3] == [
        ":3", ":<", ":>",
    ]
    assert audits[40]["selection"]["family_companion_tags"][-3:] == [
        "white lips", "white nose", "yellow lips",
    ]
    assert audits[40]["selection"]["missing_tag_additions"] == [
        "aqua lips", "grey lips", "orange lips", "yellow lips", "white lips",
        "shiny lips", "puffy lips", "dry lips", "lower lip only",
        "aquiline nose", "large nose", "clown nose", "pink nose",
        "excessive nosebleed", "partially shaded face", "eyes in shadow",
        "diamond mouth", "glowing mouth", "heart-shaped mouth",
        "hollow mouth", "text in mouth", "mob face", "mouth focus",
        "vertical mouth", "sneer", "kubrick stare", "face in shadow",
        "eyed silhouette",
    ]
    assert audits[40]["selection"]["existence_review_candidates"] == [
        "eyebrows", "pouty lips", "blue nose", "white nose", "lion nose",
        "big nose", "mouth in shadow", "background character",
        "symbol in mouth",
    ]
    assert audits[41]["selection"]["ranked_tags"] == []
    assert len(audits[41]["selection"]["family_companion_tags"]) == 111
    assert audits[41]["selection"]["family_companion_tags"][:3] == [
        "animal slippers", "ankle boots", "ankle lace-up",
    ]
    assert audits[41]["selection"]["family_companion_tags"][-3:] == [
        "shoe loss", "single sandal", "unworn slippers",
    ]
    assert audits[41]["selection"]["missing_tag_additions"] == [
        "work boots", "cross-laced sandals", "cross-laced shoes",
        "kiltie loafers", "oxfords", "saddle shoes", "wedge heels",
        "platform sandals", "platform shoes", "pointy boots",
        "pointy shoes", "sports sandals", "waraji", "monk shoes",
        "open-toe boots", "open-toe shoes", "winged boots",
        "winged sandals", "winged shoes", "adjusting footwear",
        "adjusting shoe", "holding boots", "holding sandals",
        "holding slippers", "putting on footwear", "removing shoes",
        "shoe loss", "single sandal", "unworn slippers",
    ]
    assert len(audits[41]["selection"]["existence_review_candidates"]) == 26
    assert audits[42]["selection"]["ranked_tags"] == []
    assert len(audits[42]["selection"]["family_companion_tags"]) == 76
    assert audits[42]["selection"]["family_companion_tags"][:3] == [
        "aqua gloves", "asymmetrical gloves", "black gloves",
    ]
    assert audits[42]["selection"]["family_companion_tags"][-3:] == [
        "spiked gauntlets", "spiked gloves", "studded gloves",
    ]
    assert audits[42]["selection"]["missing_tag_additions"] == [
        "archery shooting glove", "artist glove", "biting glove",
        "bondage mittens", "cross-laced gloves", "disposable gloves",
        "falconry glove", "finger cots", "fold-over gloves", "glove cutout",
        "glove in mouth", "glove pull", "gloves over sleeves", "gold gloves",
        "holding gloves", "metal gloves", "mma gloves", "putting on gloves",
        "ribbon-trimmed gloves", "see-through gloves", "spiked gauntlets",
        "spiked gloves", "studded gloves",
    ]
    assert audits[42]["selection"]["existence_review_candidates"] == [
        "santa gloves",
    ]
    assert audits[43]["selection"]["ranked_tags"] == []
    assert len(audits[43]["selection"]["family_companion_tags"]) == 71
    assert audits[43]["selection"]["family_companion_tags"][:3] == [
        "anchor hair ornament", "bandaid hair ornament", "bat hair ornament",
    ]
    assert audits[43]["selection"]["family_companion_tags"][-3:] == [
        "wing hair ornament", "x hair ornament", "sphere hair ornament",
    ]
    assert audits[43]["selection"]["missing_tag_additions"] == [
        "sphere hair ornament",
    ]
    assert audits[43]["selection"]["existence_review_candidates"] == [
        "spaceship hair ornament",
    ]
    assert audits[44]["selection"]["ranked_tags"] == []
    assert len(audits[44]["selection"]["family_companion_tags"]) == 116
    assert audits[44]["selection"]["family_companion_tags"][:3] == [
        "adjusting headwear", "aqua hat", "animal hat",
    ]
    assert audits[44]["selection"]["family_companion_tags"][-3:] == [
        "witch hat", "wizard hat", "yellow hat",
    ]
    assert audits[44]["selection"]["missing_tag_additions"][:3] == [
        "aqua hat", "black hat", "blue hat",
    ]
    assert audits[44]["selection"]["missing_tag_additions"][-3:] == [
        "fox hat", "penguin hat", "eggshell hat",
    ]
    assert len(audits[44]["selection"]["missing_tag_additions"]) == 35
    assert len(audits[44]["selection"]["existence_review_candidates"]) == 60
    assert len(audits[45]["selection"]["ranked_tags"]) == 160
    assert audits[45]["selection"]["ranked_tags"][:3] == [
        "holding weapon", "holding sword", "holding food",
    ]
    assert audits[45]["selection"]["ranked_tags"][-3:] == [
        "holding feather", "holding own foot", "holding shower head",
    ]
    assert len(audits[45]["selection"]["family_companion_tags"]) == 346
    assert audits[45]["selection"]["family_companion_tags"][:3] == [
        "animal", "axe", "bag",
    ]
    assert audits[45]["selection"]["family_companion_tags"][-3:] == [
        "weapon", "whip", "wrench",
    ]
    assert audits[45]["selection"]["missing_tag_additions"][:3] == [
        "holding unworn clothes", "holding own dress", "holding own hair",
    ]
    assert audits[45]["selection"]["missing_tag_additions"][-3:] == [
        "holding candy apple", "holding crepe", "holding skewer",
    ]
    assert len(audits[45]["selection"]["missing_tag_additions"]) == 20
    assert audits[45]["selection"]["existence_review_candidates"] == [
        "holding eyewear", "holding fireball", "holding helmet",
    ]
    assert len(audits[46]["selection"]["ranked_tags"]) == 89
    assert audits[46]["selection"]["ranked_tags"][:3] == [
        "ocean", "pool", "space",
    ]
    assert audits[46]["selection"]["ranked_tags"][-3:] == [
        "voile", "rei no pool", "germany",
    ]
    assert len(audits[46]["selection"]["family_companion_tags"]) == 220
    assert audits[46]["selection"]["family_companion_tags"][:3] == [
        "above clouds", "aircraft", "airplane",
    ]
    assert audits[46]["selection"]["family_companion_tags"][-3:] == [
        "waterfall", "wind turbine", "windmill",
    ]
    assert audits[46]["selection"]["missing_tag_additions"][:3] == [
        "airport", "bakery", "bookstore",
    ]
    assert audits[46]["selection"]["missing_tag_additions"][-3:] == [
        "tavern", "urban", "warehouse",
    ]
    assert len(audits[46]["selection"]["missing_tag_additions"]) == 23
    assert audits[46]["selection"]["existence_review_candidates"] == []
    assert len(audits[47]["selection"]["ranked_tags"]) == 100
    assert audits[47]["selection"]["ranked_tags"][:3] == [
        "standing", "hand up", "arm up",
    ]
    assert audits[47]["selection"]["ranked_tags"][-3:] == [
        "fox shadow puppet", "hand on another's chin", "shushing",
    ]
    assert len(audits[47]["selection"]["family_companion_tags"]) == 272
    assert audits[47]["selection"]["family_companion_tags"][:3] == [
        "a-pose", "after kiss", "against wall",
    ]
    assert audits[47]["selection"]["family_companion_tags"][-3:] == [
        "x arms", "yoga", "yokozuwari",
    ]
    assert audits[47]["selection"]["missing_tag_additions"][:3] == [
        "hands on own chin", "bear position", "hand between own legs",
    ]
    assert audits[47]["selection"]["missing_tag_additions"][-3:] == [
        "double biceps pose", "arm around another's waist",
        "arms around another's waist",
    ]
    assert len(audits[47]["selection"]["missing_tag_additions"]) == 33
    assert len(audits[47]["selection"]["existence_review_candidates"]) == 16
    assert len(audits[48]["selection"]["ranked_tags"]) == 100
    assert audits[48]["selection"]["ranked_tags"][:3] == [
        "pillow hug", "squatting cowgirl position", "arms around neck",
    ]
    assert audits[48]["selection"]["ranked_tags"][-3:] == [
        "hand on own neck", "against tree", "shared umbrella",
    ]
    assert len(audits[48]["selection"]["family_companion_tags"]) == 288
    assert audits[48]["selection"]["family_companion_tags"][:3] == [
        "\\m/", "\\||/", "after kiss",
    ]
    assert audits[48]["selection"]["family_companion_tags"][-3:] == [
        "wide spread legs", "zombie", "zombie pose",
    ]
    assert audits[48]["selection"]["missing_tag_additions"][:3] == [
        "grabbing another's arm", "face between breasts", "lifting own clothes",
    ]
    assert audits[48]["selection"]["missing_tag_additions"][-3:] == [
        "four-finger heart hands", "head between pecs", "bunny ears prank",
    ]
    assert len(audits[48]["selection"]["missing_tag_additions"]) == 24
    assert audits[48]["selection"]["existence_review_candidates"] == [
        "bunny pose",
    ]
    assert len(audits[49]["selection"]["ranked_tags"]) == 84
    assert audits[49]["selection"]["ranked_tags"][:3] == [
        "suspended congress", "stroking own chin", "bowing",
    ]
    assert audits[49]["selection"]["ranked_tags"][-3:] == [
        "incoming kiss", "clothes theft", "yoga",
    ]
    assert len(audits[49]["selection"]["family_companion_tags"]) == 284
    assert audits[49]["selection"]["family_companion_tags"][:3] == [
        "\\m/", "\\n/", "\\o/",
    ]
    assert audits[49]["selection"]["family_companion_tags"][-3:] == [
        "yoga", "zarei", "zombie pose",
    ]
    assert audits[49]["selection"]["missing_tag_additions"][:3] == [
        "zarei", "hugging own tail", "hugging another's tail",
    ]
    assert audits[49]["selection"]["missing_tag_additions"][-3:] == [
        "double \\n/", "pigeon pose", "hands on floor",
    ]
    assert len(audits[49]["selection"]["missing_tag_additions"]) == 26
    assert len(audits[49]["selection"]["existence_review_candidates"]) == 16
    assert audits[50]["selection"]["ranked_tags"] == []
    assert len(audits[50]["selection"]["family_companion_tags"]) == 48
    assert audits[50]["selection"]["family_companion_tags"][:3] == [
        "ankle ribbon", "aqua ribbon", "arm ribbon",
    ]
    assert audits[50]["selection"]["family_companion_tags"][-3:] == [
        "yellow ribbon", "ribbon-trimmed socks", "ribbon-trimmed thighhighs",
    ]
    assert audits[50]["selection"]["missing_tag_additions"] == [
        "ribbon-trimmed socks", "ribbon-trimmed thighhighs",
    ]
    assert audits[51]["selection"]["ranked_tags"] == []
    assert len(audits[51]["selection"]["family_companion_tags"]) == 105
    assert audits[51]["selection"]["family_companion_tags"][:3] == [
        "abdomen tail", "anal tail", "animal tail",
    ]
    assert audits[51]["selection"]["family_companion_tags"][-3:] == [
        "white tail", "wolf tail", "yellow tail",
    ]
    assert audits[51]["selection"]["missing_tag_additions"][:3] == [
        "missing tail", "aqua tail", "two-tone tail",
    ]
    assert audits[51]["selection"]["missing_tag_additions"][-3:] == [
        "stiff tail", "convenient tail", "extra tails",
    ]
    assert len(audits[51]["selection"]["missing_tag_additions"]) == 27
    assert len(audits[51]["selection"]["existence_review_candidates"]) == 23
    assert audits[52]["selection"]["ranked_tags"] == []
    assert len(audits[52]["selection"]["family_companion_tags"]) == 73
    assert audits[52]["selection"]["family_companion_tags"][:3] == [
        "alternate wings", "angel wings", "ankle wings",
    ]
    assert audits[52]["selection"]["family_companion_tags"][-3:] == [
        "winged helmet", "wings", "yellow wings",
    ]
    assert audits[52]["selection"]["missing_tag_additions"][:3] == [
        "oversized wings", "missing wings", "two-tone wings",
    ]
    assert audits[52]["selection"]["missing_tag_additions"][-3:] == [
        "expressive wings", "ankle wings", "leg wings",
    ]
    assert len(audits[52]["selection"]["missing_tag_additions"]) == 26
    assert len(audits[52]["selection"]["existence_review_candidates"]) == 18
    audits = [
        *audits, see_through_audit, shirt_audit, dress_audit, skirt_audit,
        skin_audit, bow_audit,
    ]
    assert (
        sum(len(item.get("holds", ())) for item in audits)
        + len(body_audit.get("holds", ()))
    ) == 3649  # Includes the explicit drawer-to-box semantic hold.
    assert (
        sum(len(item.get("identity_reviews", ())) for item in audits)
        + len(body_audit.get("identity_reviews", ()))
    ) == 1789
    assert len(corrective_audit["holds"]) == 19
    assert len(corrective_audit["identity_reviews"]) == 51
    corrective_merge_candidates = [
        review
        for review in corrective_audit["identity_reviews"]
        if review["decision"] == "merge_candidate"
    ]
    assert len(corrective_merge_candidates) == 39
    assert {
        tuple(review["tags"]) for review in corrective_merge_candidates
    } >= {
        ("baozi", "steamed bun"),
        ("blue gemstone", "blue gem"),
        ("newhalf", "futa without pussy"),
        ("x", "x (symbol)"),
    }
    merge_candidates = [
        review
        for item in audits
        if item["cohort_id"] != corrective_audit["cohort_id"]
        for review in item.get("identity_reviews", ())
        if review["decision"] == "merge_candidate"
    ]
    assert merge_candidates == [
        {
            "tags": ["machinery", "machine"],
            "decision": "merge_candidate",
            "reason": (
                "Machinery is documented as an ambiguous legacy Tag that directs "
                "users to specific machines, while machine carries the usable generic "
                "identity; preserve compatibility pending the recoverable merge workflow."
            ),
        },
        {
            "tags": ["torpedo tubes", "torpedo launcher"],
            "decision": "merge_candidate",
            "reason": (
                "Both exact source pages define the same cylindrical torpedo-"
                "launching device; preserve both stable records pending the "
                "recoverable comparison and merge workflow."
            ),
        },
        {
            "tags": ["black blindfold", "blindfold"],
            "decision": "merge_candidate",
            "reason": (
                "The exact source redirects to blindfold because black is the "
                "default color, making the compound redundant for new annotation."
            ),
        },
        {
            "tags": ["carrying bag", "holding bag"],
            "decision": "merge_candidate",
            "reason": (
                "The exact source directs hand-carried bag depictions to holding "
                "bag, and both labels describe the same observable action."
            ),
        },
        {
            "tags": ["doughnut", "donut"],
            "decision": "merge_candidate",
            "reason": (
                "The exact source redirects the alternate spelling to donut, and "
                "both names describe the same pastry identity."
            ),
        },
        {
            "tags": ["mechanical parts", "mechabare"],
            "decision": "merge_candidate",
            "reason": (
                "The exact source redirects mechanical parts to mechabare for the "
                "same exposed robotic-internals convention."
            ),
        },
        {
            "tags": ["plugsuit", "plugsuit (evangelion)"],
            "decision": "merge_candidate",
            "reason": (
                "The exact source redirects the unqualified name to the Evangelion "
                "garment, which is the canonical identity."
            ),
        },
        {
            "tags": ["pokemon ears", "animal ears"],
            "decision": "merge_candidate",
            "reason": (
                "The zero-post exact Pokémon-ears page contains only a "
                "direction to animal ears and provides no distinct reusable "
                "meaning; preserve both stable records pending recoverable "
                "comparison."
            ),
        },
        {
            "tags": [":x", "x mouth"],
            "decision": "merge_candidate",
            "reason": (
                "The source has one active X-shaped-mouth identity while the "
                "source-less :x record has no distinct reviewed meaning; preserve "
                "both stable IDs pending recoverable comparison."
            ),
        },
        {
            "tags": ["fiery eye", "flaming eye"],
            "decision": "merge_candidate",
            "reason": (
                "The source-less fiery-eye record has no distinct reviewed "
                "meaning while the established flaming-eye identity exactly "
                "covers a single eye emitting fire; preserve both IDs pending "
                "recoverable comparison."
            ),
        },
        {
            "tags": ["teal eyes", "aqua eyes"],
            "decision": "merge_candidate",
            "reason": (
                "The source-less teal-eyes record has no distinct reviewed "
                "definition, while the aqua-eyes source explicitly includes "
                "dark aqua or teal irises; preserve both IDs pending "
                "recoverable comparison."
            ),
        },
        {
            "tags": ["light blue eyes", "pale blue eyes"],
            "decision": "merge_candidate",
            "reason": (
                "Both labels describe the same pale or low-saturation blue "
                "iris range; the maintained pale-blue identity supplies the "
                "clearer canonical wording and distinction from aqua or "
                "ordinary blue."
            ),
        },
        {
            "tags": ["big nose", "large nose"],
            "decision": "merge_candidate",
            "reason": (
                "The source-less shipped big-nose record has no distinct "
                "reviewed meaning while exact large nose covers the ordinary "
                "broad or bulbous size identity; preserve both IDs pending "
                "recoverable comparison."
            ),
        },
        {
            "tags": ["hairclip", "hairpin"],
            "decision": "merge_candidate",
            "reason": (
                "The pinned source distinguished a clasping hairclip from a sliding "
                "hairpin, but the current official vocabulary has deleted hairpin "
                "and aliases it to hairclip; preserve both stable records pending "
                "recoverable comparison and merge."
            ),
        },
        {
            "tags": ["cabbie hat", "newsboy cap"],
            "decision": "merge_candidate",
            "reason": (
                "The shipped cabbie-hat record has no exact source page, while "
                "the current newsboy-cap definition names cabbie hat as the same "
                "identity."
            ),
        },
        {
            "tags": ["holding eyewear", "holding removed eyewear"],
            "decision": "merge_candidate",
            "reason": (
                "The maintained exact identity already covers eyewear visibly "
                "carried in a hand while not worn; the broad scraped wording "
                "adds no stable visual distinction and should remain "
                "compatibility-only until a reviewed merge is applied."
            ),
        },
        {
            "tags": ["holding helmet", "holding unworn helmet"],
            "decision": "merge_candidate",
            "reason": (
                "The maintained exact identity already covers a helmet visibly "
                "carried in a hand while not worn; the broad scraped wording "
                "adds no stable visual distinction and should remain "
                "compatibility-only until a reviewed merge is applied."
            ),
        },
        {
            "tags": ["hand on hip", "hand on own hip"],
            "decision": "merge_candidate",
            "reason": (
                "The source-less shipped generic has no distinct ownership "
                "meaning, while the exact active identity explicitly covers "
                "the ordinary self-contact pose; preserve both stable IDs "
                "pending recoverable comparison."
            ),
        },
        {
            "tags": ["hands on hips", "hands on own hips"],
            "decision": "merge_candidate",
            "reason": (
                "The source-less shipped generic has no distinct ownership "
                "meaning, while the exact active identity explicitly covers "
                "both hands on the subject's own hips; preserve both stable "
                "IDs pending recoverable comparison."
            ),
        },
        {
            "tags": ["object hug", "hugging object"],
            "decision": "merge_candidate",
            "reason": (
                "The source-less shipped noun-first label has no distinct "
                "reviewed meaning, while the exact active identity covers "
                "embracing an inanimate object; preserve both stable IDs "
                "pending recoverable comparison."
            ),
        },
        {
            "tags": ["arm around waist", "arm around another's waist"],
            "decision": "merge_candidate",
            "reason": (
                "The source-less shipped generic omits ownership but has no "
                "distinct reviewed meaning, while the exact active identity "
                "covers one arm around another character's waist; preserve "
                "both stable IDs pending recoverable comparison."
            ),
        },
        {
            "tags": ["arms around waist", "arms around another's waist"],
            "decision": "merge_candidate",
            "reason": (
                "The source-less shipped generic omits ownership but has no "
                "distinct reviewed meaning, while the exact active identity "
                "covers both arms around another character's waist; preserve "
                "both stable IDs pending recoverable comparison."
            ),
        },
        {
            "tags": ["bunny pose", "rabbit pose"],
            "decision": "merge_candidate",
            "reason": (
                "The source-less shipped bunny-pose record has no distinct "
                "reviewed meaning, while the exact active rabbit-pose page "
                "defines the same two-hand imitation of rabbit ears; preserve "
                "both IDs pending recoverable comparison."
            ),
        },
        {
            "tags": ["large wings", "oversized wings"],
            "decision": "merge_candidate",
            "reason": (
                "The source-less shipped large-wings record and exact active "
                "oversized-wings page describe the same body-scale threshold "
                "and need recoverable stable-ID comparison."
            ),
        },
        {
            "tags": ["bow skirt", "skirt bow"],
            "decision": "merge_candidate",
            "reason": (
                "Current source authority treats Bow Skirt as a moved alias of "
                "Skirt Bow; preserve both live IDs until the recoverable identity-"
                "merge workflow applies the redirect."
            ),
        },
        {
            "tags": [
                "metalic luster",
                "metallic luster"
            ],
            "decision": "merge_candidate",
            "reason": "The separate misspelled surface-finish identity denotes the existing exact metallic luster concept; preserve the donor spelling and stable-ID redirect through the reviewed merge compiler."
        },
        {
            "tags": ["see-through clothing", "see-through clothes"],
            "decision": "merge_candidate",
            "reason": (
                "The singular categorical wording and plural community wording "
                "describe the same broad transparent-garment fact; preserve both "
                "stable IDs pending recoverable alias migration."
            ),
        },
        {
            "tags": ["shirt under shirt", "layered shirt"],
            "decision": "merge_candidate",
            "reason": (
                "Both exact source definitions denote one shirt visibly worn "
                "over another; preserve both stable IDs until the recoverable "
                "merge workflow compares history and aliases."
            ),
        },
        {
            "tags": ["metalic skin", "metal skin"],
            "decision": "merge_candidate",
            "reason": (
                "The one-l local spelling has no source identity; the maintained "
                "canonical record is metal skin, with correctly spelled metallic "
                "skin as its alias."
            ),
        },
    ]

    compilation = compile_reviewed_tag_semantic_defaults(
        DEFAULTS,
        AUDITS,
        identity_resolution_path=IDENTITY_RESOLUTIONS,
    )
    current = json.loads(
        (DEFAULTS / "promoted_tags.json").read_text(encoding="utf-8")
    )
    public_source_profile = (ROOT / "public-source.json").is_file()
    compiled_payload = compilation.payload
    if public_source_profile:
        compiled_payload = sanitize_public_default(compiled_payload)
    assert {
        key: value for key, value in compiled_payload.items() if key != "tags"
    } == {key: value for key, value in current.items() if key != "tags"}
    assert [
        {
            key: value
            for key, value in item.items()
            if key not in {"aliases", "relations"}
        }
        for item in compiled_payload["tags"]
    ] == [
        {
            key: value
            for key, value in item.items()
            if key not in {"aliases", "relations"}
        }
        for item in current["tags"]
    ]
    current_by_name = {
        normalize_tag(str(item.get("display") or "")): item
        for item in current["tags"]
    }
    alias_payload = json.loads(
        (DEFAULTS / "tag_aliases.json").read_text(encoding="utf-8")
    )
    aliases_by_id = {
        str(item["tag_id"]): list(item.get("aliases", ()))
        for item in alias_payload["tags"]
    }
    for item in current_by_name.values():
        item["aliases"] = aliases_by_id.get(str(item["id"]), [])
    assert not any(
        "parent" in item.get("relations", {})
        or "implies" in item.get("relations", {})
        for item in current["tags"]
    )
    assert current_by_name["..."]["id"] == "..."
    assert current_by_name["front-tie bikini top"]["id"] == "front-tie_bikini_top"
    assert {
        normalize_tag(value)
        for value in current_by_name["artificial vagina"]["aliases"]
    }.issuperset({"fleshlight", "pocket pussy", "onahole"})
    assert {"xray", "x-ray view"}.issubset({
        normalize_tag(value) for value in current_by_name["x-ray"]["aliases"]
    })
    assert current_by_name["x-ray vision"]["aliases"] == ["xrayvision"]
    assert current_by_name["child on child"]["content_sensitivity"][
        "minimum_rating"
    ] == "explicit"
    assert current_by_name["child on child"]["content_sensitivity"][
        "classification_status"
    ] == "reviewed"
    assert "child with child" in {
        normalize_tag(value)
        for value in current_by_name["child on child"]["aliases"]
    }
    assert "implies" not in current_by_name["kemonomimi with human"]["relations"]
    assert current_by_name["cyclops"]["category"] == "appearance_eyes"
    assert current_by_name["giant"]["category"] == "appearance_body"
    assert current_by_name["witch"]["category"] == "subject_role"
    assert current_by_name["human"]["category"] == "species"
    assert current_by_name["basketball"]["category"] == "theme"
    assert current_by_name["basketball (object)"]["category"] == "objects"
    assert current_by_name["magic restraints"]["category"] == "effects"
    assert current_by_name["petals on liquid"]["category"] == "composition"
    assert current_by_name["bit gag"]["category"] == "sexual"
    assert current_by_name["sun"]["category"] == "scene"
    assert current_by_name["club"]["category"] == "uncategorized"
    assert "too ambiguous" in current_by_name["club"]["notes"]
    assert current_by_name["barefoot sandals"]["id"] == (
        "barefoot_sandals_jewelry"
    )
    assert "barefoot sandals (jewelry)" in {
        normalize_tag(value)
        for value in current_by_name["barefoot sandals"]["aliases"]
    }
    assert current_by_name["blush stickers"]["category"] == "facial_mark"
    assert current_by_name["goggles"]["category"] == "eyewear"
    assert current_by_name["monocle"]["category"] == "eyewear"
    assert current_by_name["ski goggles"]["category"] == "eyewear"
    assert current_by_name["eyewear removed"]["category"] == "uncategorized"
    assert current_by_name["glasses case"]["category"] == "objects"
    assert current_by_name["feather armlet"]["category"] == "jewelry"
    assert "implies" not in current_by_name["bear girl"]["relations"]
    assert "implies" not in current_by_name["kemonomimi"]["relations"]
    assert "fictional-AI domain" in current_by_name["rape"]["notes"]
    assert "immanent orgasm" not in current_by_name
    assert "immanent orgasm" in {
        normalize_tag(value)
        for value in current_by_name["imminent orgasm"]["aliases"]
    }
    for non_consent_tag in (
        "after rape", "forced orgasm", "imminent rape", "rape",
        "you gonna get raped",
    ):
        assert "non-consensual content" in current_by_name[non_consent_tag][
            "content_sensitivity"
        ]["content_flags"]
    assert current_by_name["unitard"]["category"] == "clothing_2"
    assert current_by_name["singlet"]["category"] == "clothing_2"
    assert current_by_name["leotard aside"]["category"] == "clothes_pull"
    assert current_by_name["earrings"]["category"] == "earrings"
    assert {"earring", "ear ring"} <= {
        normalize_tag(value)
        for value in current_by_name["earrings"]["aliases"]
    }
    assert current_by_name["ear cuffs"]["category"] == "jewelry"
    assert current_by_name["floating earrings"]["category"] == "earrings"
    assert "exactly one" in current_by_name["single earring"]["notes"]
    assert "same ear" in current_by_name["multiple earrings"]["notes"]
    assert current_by_name["albino"]["category"] == "appearance_skin"
    assert current_by_name["deep skin"]["category"] == "grabbing"
    assert current_by_name["gradient skin"]["category"] == "appearance_skin"
    assert current_by_name["metalic skin"]["category"] == "uncategorized"
    assert current_by_name["colored extremities"]["category"] == "appearance_skin"
    assert "specular sheen" in current_by_name["shiny skin"]["notes"]
    assert current_by_name["criss-cross halter"]["category"] == "modifications"
    assert current_by_name["fringe trim"]["category"] == "modifications"
    assert current_by_name["goggles around neck"]["category"] == "eyewear"
    assert current_by_name["gorget"]["category"] == "armor"
    assert current_by_name["lanyard"]["category"] == "clothing_accessories"
    assert current_by_name["long neck"]["category"] == "appearance_body"
    assert current_by_name["mask around neck"]["category"] == "clothing_accessories"
    assert current_by_name["pentacle"]["category"] == "necklace"
    assert current_by_name["strangling"]["category"] == "action"
    assert current_by_name["tie clip"]["category"] == "necktie"
    assert current_by_name["towel around neck"]["category"] == "objects"
    assert current_by_name["whistle around neck"]["category"] == "objects"
    assert current_by_name["jabot"]["category"] == "clothing_accessories_neckwear"
    assert current_by_name["bow skirt"]["category"] == "uncategorized"
    assert current_by_name["drawing bow"]["category"] == "action"
    assert current_by_name["bow legwear"]["category"] == "clothing_bottoms"
    assert {"bow socks", "bow thighhighs", "sock bow", "thighhigh bow"} <= {
        normalize_tag(value)
        for value in current_by_name["bow legwear"]["aliases"]
    }
    assert current_by_name["choker"]["category"] == "choker"
    assert current_by_name["aqua choker"]["category"] == "choker"
    assert current_by_name["aqua collar"]["category"] == "collar"
    assert current_by_name["detached collar"]["category"] == "collared"
    assert current_by_name["fur collar"]["category"] == "collared"
    assert current_by_name["fur-trimmed collar"]["category"] == "collared"
    assert current_by_name["high collar"]["category"] == "collared"
    assert current_by_name["mandarin collar"]["category"] == "collared"
    assert current_by_name["open collar"]["category"] == "collared"
    assert current_by_name["popped collar"]["category"] == "collared"
    assert current_by_name["usekh collar"]["category"] == "necklace"
    assert current_by_name["headscarf"]["category"] == "scarf"
    assert "head scarf" in {
        normalize_tag(value) for value in current_by_name["headscarf"]["aliases"]
    }
    assert "head scarf" not in current_by_name
    assert current_by_name["aqua scarf"]["category"] == "scarf"
    assert current_by_name["silver necklace"]["category"] == "necklace"
    assert current_by_name["bulletproof vest"]["category"] == "armor"
    assert current_by_name["virgin killer sweater"]["category"] == (
        "clothing_dresses"
    )
    assert current_by_name["virgin destroyer sweater"]["category"] == (
        "clothing_2"
    )
    assert "tactical vest" in {
        normalize_tag(value)
        for value in current_by_name["load bearing vest"]["aliases"]
    }
    assert current_by_name["aqua cardigan"]["category"] == "cardigan"
    assert current_by_name["aqua hoodie"]["category"] == "hoodie"
    assert current_by_name["aqua sweater"]["category"] == "sweater"
    assert current_by_name["aqua tank top"]["category"] == "tank_top"
    assert current_by_name["aqua vest"]["category"] == "vest"
    assert current_by_name["aqua sweater vest"]["category"] == "vest"
    assert current_by_name["waist cape"]["category"] == "clothing_bottoms"
    assert current_by_name["aqua cape"]["category"] == "cape"
    assert current_by_name["aqua capelet"]["category"] == "capelet"
    assert current_by_name["aqua cloak"]["category"] == "cloak"
    assert current_by_name["holding unworn cape"]["category"] == "holding"
    assert current_by_name["no cape"]["category"] == "missing_clothing"
    assert "sexual slang" in current_by_name["pearl necklace"]["notes"]
    assert current_by_name["strangling"]["content_sensitivity"] == {
        "minimum_rating": "sensitive",
        "content_flags": ["violence"],
        "classification_confidence": 1.0,
        "classification_status": "reviewed",
        "provenance": [{
            "source": "CollectiGen reviewed Tag semantic audit",
            "source_version": "km04_semantic_family_neckwear_001",
            **({} if public_source_profile else {
                "reviewed_at": "2026-08-15T08:00:00+00:00",
            }),
        }],
    }
    assert current_by_name["spotted fur"]["category"] == "appearance_fur"
    assert current_by_name["rosette markings"]["category"] == "rosette_markings"
    assert current_by_name["leopard rosettes"]["category"] == "rosette_markings"
    assert current_by_name["jaguar rosettes"]["category"] == "rosette_markings"
    assert current_by_name["cheetah spots"]["category"] == "markings"
    assert all(
        current_by_name[tag]["content_sensitivity"]["minimum_rating"] == "general"
        and current_by_name[tag]["content_sensitivity"]["classification_status"] == "reviewed"
        for tag in (
            "spotted fur", "rosette markings", "leopard rosettes",
            "jaguar rosettes", "cheetah spots",
        )
    )
    assert current_by_name["heavy machine gun"]["category"] == "gun"
    assert current_by_name["holding sword behind back"]["category"] == "pose"
    assert current_by_name["beam saber"]["category"] == "sword"
    assert current_by_name["holstered weapon"]["category"] == "uncategorized"
    assert current_by_name["sword behind back"]["category"] == 'sword'
    assert current_by_name["weapon bag"]["category"] == "objects"
    assert current_by_name["weapon case"]["category"] == "objects"
    assert "handgun-caliber" in current_by_name["submachine gun"]["notes"]
    assert current_by_name["breast cutouts"]["category"] == "cutout"
    assert current_by_name["cleavage cutout"]["content_sensitivity"]["minimum_rating"] == "sensitive"
    assert current_by_name["cleavage cutout"]["content_sensitivity"]["content_flags"] == ["suggestive clothing"]
    assert current_by_name["clothing cutout"]["category"] == "cutout"
    assert current_by_name["cutout"]["category"] == "uncategorized"
    assert current_by_name["leash pull"]["category"] == "pulling"
    assert current_by_name["partially undressed"]["category"] == (
        "missing_clothing"
    )
    assert current_by_name["torn"]["category"] == "effects"
    assert current_by_name["matching purple bottoms"]["category"] == (
        'clothing_bottoms'
    )
    assert current_by_name["print legwear"]["category"] == 'clothing_bottoms'
    assert current_by_name["front-seamed legwear"]["category"] == (
        "clothing_bottoms"
    )
    assert current_by_name["heel-less legwear"]["category"] == (
        "clothing_bottoms"
    )
    assert current_by_name["print leggings"]["category"] == (
        "clothing_bottoms"
    )
    assert current_by_name["colored text"]["category"] == 'text'
    assert current_by_name["cropped"]["category"] == 'image'
    assert current_by_name["feet out of frame"]["category"] == "cropped"
    assert current_by_name["soft shading"]["category"] == "artstyle"
    assert current_by_name["thick outline"]["category"] == "artstyle"
    assert current_by_name["6koma"]["category"] == "comic_layout"
    assert current_by_name["convenient hair"]["category"] == "censor"
    assert current_by_name["censored identity"]["category"] == "censor"
    assert current_by_name["uncensored"]["relations"].get("conflicts", []) == []
    assert current_by_name["uncensored"]["relations"].get(
        "constraint_provenance", []
    ) == []
    assert current_by_name["fur"]["category"] == "uncategorized"
    assert current_by_name["fur tufts"]["category"] == "uncategorized"
    assert current_by_name["striped fur"]["category"] == "appearance_fur"
    assert current_by_name["japari bun"]["category"] == "food"
    assert current_by_name["braided ponytail"]["category"] == "braid"
    assert current_by_name["buzz cut"]["category"] == "hair_style"
    assert current_by_name["large wings"]["category"] == "wings"
    assert current_by_name["red lipstick"]["category"] == "lipstick"
    assert current_by_name["black crop top"]["category"] == 'crop_top'
    assert current_by_name["black uniform"]["category"] == 'subject_occupation'
    assert current_by_name["cloth"]["category"] == 'objects'
    assert current_by_name["sailor"]["category"] == "subject_role"
    assert current_by_name["sailor collar"]["category"] == "collared"
    assert current_by_name["sailor hat"]["category"] == "hat"
    assert current_by_name["sailor shirt"]["category"] == "shirt"
    assert current_by_name["policeman"]["category"] == "subject_role"
    assert current_by_name["policewoman"]["category"] == "subject_role"
    assert current_by_name["police badge"]["category"] == (
        "clothing_accessories"
    )
    assert current_by_name["chef hat"]["category"] == "hat"
    assert current_by_name["chest jewel"]["category"] == "appearance_body"
    assert current_by_name["forehead jewel"]["category"] == "appearance_face"
    assert current_by_name["nose ring"]["category"] == "piercing"
    assert "implies" not in current_by_name["furry"]["relations"]
    assert current_by_name["ugly bastard"]["content_sensitivity"][
        "minimum_rating"
    ] == "questionable"
    assert current_by_name["abstract"]["category"] == "artstyle"
    assert current_by_name["cgi"]["category"] == "artstyle"
    assert current_by_name["surreal"]["category"] == "artstyle"
    assert current_by_name["anchor"]["category"] == "objects"
    assert current_by_name["low quality"]["category"] == "image_quality"
    assert "lowres" not in current_by_name["low quality"].get("aliases", [])
    assert "low resolution" not in current_by_name["low quality"].get(
        "aliases", []
    )
    assert current_by_name["low resolution"]["aliases"] == ["lowres"]
    assert current_by_name["metalic"]["category"] == "uncategorized"
    assert current_by_name["iridescent"]["relations"].get("conflicts", []) == []
    assert current_by_name["neon"]["relations"].get("conflicts", []) == []
    assert current_by_name["teen"]["category"] == 'age'
    assert current_by_name["young"]["category"] == 'age'
    assert current_by_name["k|da (league of legends)"]["category"] == (
        "uncategorized"
    )
    assert current_by_name["k|da (league of legends)"].get("aliases", []) == []
    assert current_by_name["genderswap"]["category"] == "alternate"
    assert current_by_name["manly"]["category"] == "appearance"
    assert current_by_name["abyssal ship"]["category"] == "humanoid_species"
    assert current_by_name["wo-class aircraft carrier"]["category"] == (
        "character_identity"
    )
    assert current_by_name["anti-aircraft"]["category"] == "gun"
    assert current_by_name["missing limb"]["category"] == "uncategorized"
    assert all(
        current_by_name[tag]["category"] == "uncategorized"
        for tag in ("ear biting", "glove biting")
    )
    assert current_by_name["lip biting"]["category"] == "biting"
    assert current_by_name["stray pubic hair"]["category"] == (
        "appearance_hair"
    )
    assert current_by_name["no pussy"]["content_sensitivity"][
        "minimum_rating"
    ] == "explicit"
    assert current_by_name["pink blood"]["content_sensitivity"][
        "minimum_rating"
    ] == "sensitive"
    assert "implies" not in current_by_name["child"]["relations"]
    assert "implies" not in current_by_name["female child"]["relations"]
    assert "implies" not in current_by_name["male child"]["relations"]
    hat_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_002"
    )
    dispositions = hat_existence["selection"]["existence_dispositions"]
    original_hat_candidates = next(
        audit["selection"]["existence_review_candidates"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_family_hat_001"
    )
    assert [item["candidate"] for item in dispositions] == original_hat_candidates
    assert {
        action: sum(item["action"] == action for item in dispositions)
        for action in ("add_canonical", "add_as_alias", "already_merged", "already_present")
    } == {
        "add_canonical": 56,
        "add_as_alias": 1,
        "already_merged": 2,
        "already_present": 1,
    }
    assert current_by_name["fez"]["aliases"] == ["fez hat"]
    assert current_by_name["gat (hat)"]["category"] == "hat"
    assert current_by_name["dianzi"]["category"] == "headwear"
    assert current_by_name["removing helmet"]["category"] == "action"
    assert current_by_name["character hat ornament"]["category"] == "hat"
    second_pass_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_003"
    )
    second_pass_dispositions = second_pass_existence["selection"][
        "existence_dispositions"
    ]
    prior_candidates = next(
        audit["selection"]["source_less_tags"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_001"
    )
    headwear_candidates = next(
        audit["selection"]["existence_review_candidates"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_family_headwear_hood_001"
    )
    assert [item["candidate"] for item in second_pass_dispositions] == [
        item
        for item in prior_candidates
        if item not in {"cabbie hat", "hat removed"}
    ] + headwear_candidates
    assert {
        action: sum(
            item["action"] == action for item in second_pass_dispositions
        )
        for action in (
            "add_canonical",
            "already_merged",
            "already_present",
            "do_not_add",
        )
    } == {
        "add_canonical": 3,
        "already_merged": 15,
        "already_present": 26,
        "do_not_add": 9,
    }
    assert current_by_name["boar hood"]["category"] == "animal_hood"
    assert current_by_name["orca hood"]["category"] == "animal_hood"
    assert current_by_name["striped hood"]["category"] == "hood"
    assert all(
        tag not in current_by_name
        for tag in second_pass_existence["selection"]["deliberately_unshipped"]
    )
    footwear_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_004"
    )
    footwear_dispositions = footwear_existence["selection"][
        "existence_dispositions"
    ]
    original_footwear_candidates = next(
        audit["selection"]["existence_review_candidates"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_family_footwear_001"
    )
    assert [item["candidate"] for item in footwear_dispositions] == [
        item
        for item in original_footwear_candidates
        if item != "black knee boots"
    ]
    assert {
        action: sum(item["action"] == action for item in footwear_dispositions)
        for action in ("add_canonical", "already_alias", "retire_candidate")
    } == {
        "add_canonical": 1,
        "already_alias": 1,
        "retire_candidate": 23,
    }
    assert set(footwear_existence["selection"]["retirement_candidates"]) == {
        item["candidate"]
        for item in footwear_dispositions
        if item["action"] == "retire_candidate"
    }
    assert all(
        tag in current_by_name
        for tag in footwear_existence["selection"]["retirement_candidates"]
    )
    assert current_by_name["winged slippers"]["category"] == (
        "clothing_footwear"
    )
    assert "spats" in {
        normalize_tag(value)
        for value in current_by_name["bike shorts"]["aliases"]
    }
    animal_ears_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_005"
    )
    animal_ears_dispositions = animal_ears_existence["selection"][
        "existence_dispositions"
    ]
    original_animal_ears_candidates = next(
        audit["selection"]["existence_review_candidates"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_family_animal_ears_001"
    )
    assert [item["candidate"] for item in animal_ears_dispositions] == (
        original_animal_ears_candidates[4:]
    )
    assert {
        action: sum(
            item["action"] == action for item in animal_ears_dispositions
        )
        for action in ("add_canonical", "already_present", "do_not_add")
    } == {
        "add_canonical": 22,
        "already_present": 1,
        "do_not_add": 2,
    }
    assert all(
        tag not in current_by_name
        for tag in animal_ears_existence["selection"][
            "deliberately_unshipped"
        ]
    )
    assert current_by_name["animal ear helmet"]["category"] == "armor"
    assert current_by_name["spiked ear piercing"]["category"] == "piercing"
    assert current_by_name["rabbit ear headphones"]["category"] == (
        "headphones"
    )
    assert current_by_name["pikachu ears"]["category"] == "ears"
    assert all(
        current_by_name[tag]["category"] == "animal_ears"
        for tag in (
            "giraffe ears", "ferret ears", "chipmunk ears", "beaver ears",
            "hamster ears", "hippopotamus ears", "sea slug ears",
            "zebra ears", "meerkat ears", "tasmanian devil ears",
            "chinchilla ears", "anteater ears", "skunk ears",
            "elephant ears", "donkey ears", "gazelle ears", "boar ears",
            "antelope ears",
        )
    )
    assert "oryx ears" in {
        normalize_tag(value)
        for value in current_by_name["gazelle ears"]["aliases"]
    }
    panties_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_006"
    )
    panties_dispositions = panties_existence["selection"][
        "existence_dispositions"
    ]
    original_panties_candidates = next(
        audit["selection"]["existence_review_candidates"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_family_panties_001"
    )
    assert [item["candidate"] for item in panties_dispositions] == (
        original_panties_candidates
    )
    assert {
        action: sum(item["action"] == action for item in panties_dispositions)
        for action in (
            "add_canonical",
            "add_as_alias",
            "already_merged",
            "do_not_add",
            "retire_candidate",
        )
    } == {
        "add_canonical": 8,
        "add_as_alias": 3,
        "already_merged": 1,
        "do_not_add": 7,
        "retire_candidate": 2,
    }
    assert set(panties_existence["selection"]["retirement_candidates"]) == {
        item["candidate"]
        for item in panties_dispositions
        if item["action"] == "retire_candidate"
    }
    assert all(
        tag in current_by_name
        for tag in panties_existence["selection"]["retirement_candidates"]
    )
    assert all(
        tag not in current_by_name
        for tag in panties_existence["selection"]["deliberately_unshipped"]
    )
    assert all(
        current_by_name[tag]["category"] == "panties"
        for tag in panties_existence["selection"]["missing_tag_additions"]
    )
    assert "panty" in {
        normalize_tag(value) for value in current_by_name["panties"]["aliases"]
    }
    assert "panty cap" in {
        normalize_tag(value)
        for value in current_by_name["panties on head"]["aliases"]
    }
    assert "panty hose" in {
        normalize_tag(value)
        for value in current_by_name["pantyhose"]["aliases"]
    }
    assert "bra hat" in {
        normalize_tag(value)
        for value in current_by_name["bra on head"]["aliases"]
    }
    assert "wedding lingerie" in {
        normalize_tag(value)
        for value in current_by_name["bridal lingerie"]["aliases"]
    }
    assert {
        "under-wire bra", "underwired bra", "under wire bra",
    } <= {
        normalize_tag(value)
        for value in current_by_name["underwire bra"]["aliases"]
    }
    assert "shell bra" not in current_by_name
    assert "tentacle underwear" not in current_by_name
    tail_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_008"
    )
    tail_dispositions = tail_existence["selection"]["existence_dispositions"]
    original_tail_candidates = next(
        audit["selection"]["existence_review_candidates"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_family_tail_001"
    )
    assert [item["candidate"] for item in tail_dispositions] == [
        item
        for item in original_tail_candidates
        if item not in {"hedgehog tail", "long tail"}
    ]
    assert {
        action: sum(item["action"] == action for item in tail_dispositions)
        for action in (
            "add_canonical", "add_as_alias", "already_present", "do_not_add",
        )
    } == {
        "add_canonical": 16,
        "add_as_alias": 2,
        "already_present": 1,
        "do_not_add": 2,
    }
    assert all(
        tag not in current_by_name
        for tag in tail_existence["selection"]["deliberately_unshipped"]
    )
    assert "animal tail" in {
        normalize_tag(value) for value in current_by_name["tail"]["aliases"]
    }
    assert {"butt plug tail", "tail plug", "アナル尻尾", "肛塞尾巴"} <= {
        normalize_tag(value)
        for value in current_by_name["anal tail"]["aliases"]
    }
    assert current_by_name["tail pussy"]["content_sensitivity"][
        "minimum_rating"
    ] == "explicit"
    assert current_by_name["tail rape"]["content_sensitivity"][
        "content_flags"
    ] == ["sexual activity", "non-consensual content"]
    assert current_by_name["anal tail"]["content_sensitivity"][
        "minimum_rating"
    ] == "explicit"
    assert current_by_name["tail insertion"]["content_sensitivity"][
        "minimum_rating"
    ] == "explicit"
    cape_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_009"
    )
    cape_dispositions = cape_existence["selection"]["existence_dispositions"]
    original_cape_candidates = next(
        audit["selection"]["existence_review_candidates"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_family_cape_cloak_001"
    )
    assert [item["candidate"] for item in cape_dispositions] == (
        original_cape_candidates
    )
    assert {
        action: sum(item["action"] == action for item in cape_dispositions)
        for action in ("add_canonical", "already_present")
    } == {"add_canonical": 18, "already_present": 1}
    assert not cape_existence["selection"]["deliberately_unshipped"]
    assert all(
        current_by_name[tag]["category"]
        == next(
            decision["category"]
            for decision in cape_existence["decisions"]
            if decision["tag"] == tag
        )
        for tag in cape_existence["selection"]["missing_tag_additions"]
    )
    assert {"no capelet", "no cloak"} <= {
        normalize_tag(value)
        for value in current_by_name["no cape"]["aliases"]
    }
    assert {"half capelet", "single-shoulder capelet"} <= {
        normalize_tag(value)
        for value in current_by_name["side capelet"]["aliases"]
    }
    assert "透明マント" in current_by_name["invisibility cloak"]["aliases"]
    wings_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_010"
    )
    wings_dispositions = wings_existence["selection"]["existence_dispositions"]
    original_wings_candidates = next(
        audit["selection"]["existence_review_candidates"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_family_wings_001"
    )
    assert [item["candidate"] for item in wings_dispositions] == (
        original_wings_candidates
    )
    assert {
        action: sum(item["action"] == action for item in wings_dispositions)
        for action in ("add_canonical", "already_present", "do_not_add")
    } == {
        "add_canonical": 15,
        "already_present": 1,
        "do_not_add": 2,
    }
    assert all(
        tag not in current_by_name
        for tag in wings_existence["selection"]["deliberately_unshipped"]
    )
    assert {"winged backpack", "羽リュック"} <= {
        normalize_tag(value)
        for value in current_by_name["winged bag"]["aliases"]
    }
    assert current_by_name["severed wings"]["content_sensitivity"][
        "minimum_rating"
    ] == "explicit"
    outerwear_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_011"
    )
    outerwear_dispositions = outerwear_existence["selection"][
        "existence_dispositions"
    ]
    original_outerwear_candidates = [
        candidate
        for cohort_id in outerwear_existence["selection"]["source_family_cohorts"]
        for candidate in next(
            audit["selection"]["existence_review_candidates"]
            for audit in all_audits
            if audit["cohort_id"] == cohort_id
        )
    ]
    assert [item["candidate"] for item in outerwear_dispositions] == (
        original_outerwear_candidates
    )
    assert {
        action: sum(item["action"] == action for item in outerwear_dispositions)
        for action in (
            "add_canonical", "add_as_alias", "retire_candidate", "do_not_add",
        )
    } == {
        "add_canonical": 18,
        "add_as_alias": 1,
        "retire_candidate": 1,
        "do_not_add": 7,
    }
    assert all(
        tag not in current_by_name
        for tag in outerwear_existence["selection"]["deliberately_unshipped"]
    )
    assert "sleeveless vest" in {
        normalize_tag(value) for value in current_by_name["vest"]["aliases"]
    }
    assert "black leather jacket" in current_by_name
    assert {
        current_by_name[tag]["content_sensitivity"]["minimum_rating"]
        for tag in ("naked cardigan", "naked vest")
    } == {"questionable"}
    leotard_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_012"
    )
    leotard_dispositions = leotard_existence["selection"][
        "existence_dispositions"
    ]
    source_leotard_candidates = next(
        audit["selection"]["existence_review_candidates"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_family_leotard_001"
    )
    assert [item["candidate"] for item in leotard_dispositions] == (
        source_leotard_candidates
    )
    assert {
        action: sum(item["action"] == action for item in leotard_dispositions)
        for action in ("add_canonical", "add_as_alias", "do_not_add")
    } == {
        "add_canonical": 10,
        "add_as_alias": 1,
        "do_not_add": 4,
    }
    assert all(
        tag not in current_by_name
        for tag in leotard_existence["selection"]["deliberately_unshipped"]
    )
    assert "leotard tug" in {
        normalize_tag(value)
        for value in current_by_name["leotard pull"]["aliases"]
    }
    assert current_by_name["half-leotard"]["content_sensitivity"][
        "minimum_rating"
    ] == "questionable"
    lower_body_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_013"
    )
    lower_body_dispositions = lower_body_existence["selection"][
        "existence_dispositions"
    ]
    source_lower_body_candidates = [
        candidate
        for cohort_id in (
            "km04_semantic_family_pants_001",
            "km04_semantic_family_legwear_001",
        )
        for audit in all_audits
        if audit["cohort_id"] == cohort_id
        for candidate in audit["selection"]["existence_review_candidates"]
    ]
    assert [item["candidate"] for item in lower_body_dispositions] == (
        source_lower_body_candidates
    )
    assert {
        action: sum(
            item["action"] == action for item in lower_body_dispositions
        )
        for action in (
            "add_canonical", "add_as_alias", "already_alias",
            "retire_candidate", "do_not_add",
        )
    } == {
        "add_canonical": 19,
        "add_as_alias": 1,
        "already_alias": 1,
        "retire_candidate": 1,
        "do_not_add": 6,
    }
    assert all(
        tag not in current_by_name
        for tag in lower_body_existence["selection"]["deliberately_unshipped"]
    )
    assert "naked socks" in {
        normalize_tag(value) for value in current_by_name["socks"]["aliases"]
    }
    assert "bow thighhighs" in {
        normalize_tag(value)
        for value in current_by_name["bow legwear"]["aliases"]
    }
    assert lower_body_existence["selection"]["retirement_candidates"] == [
        "hand down pants",
    ]
    assert "hand down pants" in current_by_name
    belt_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_014"
    )
    belt_dispositions = belt_existence["selection"][
        "existence_dispositions"
    ]
    source_belt_candidates = next(
        audit["selection"]["existence_review_candidates"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_family_belt_001"
    )
    assert [item["candidate"] for item in belt_dispositions] == (
        source_belt_candidates
    )
    assert all(item["action"] == "add_canonical" for item in belt_dispositions)
    assert not belt_existence["selection"]["deliberately_unshipped"]
    assert not belt_existence["selection"]["retirement_candidates"]
    assert all(
        candidate in current_by_name for candidate in source_belt_candidates
    )
    neck_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_015"
    )
    neck_dispositions = neck_existence["selection"][
        "existence_dispositions"
    ]
    source_neck_candidates = next(
        audit["selection"]["existence_review_candidates"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_family_neck_accessories_001"
    )
    assert [item["candidate"] for item in neck_dispositions] == (
        source_neck_candidates
    )
    assert {
        action: sum(item["action"] == action for item in neck_dispositions)
        for action in ("add_canonical", "do_not_add")
    } == {"add_canonical": 11, "do_not_add": 1}
    assert neck_existence["selection"]["deliberately_unshipped"] == [
        "silver choker",
    ]
    assert not neck_existence["selection"]["retirement_candidates"]
    assert "silver choker" not in current_by_name
    assert all(
        candidate in current_by_name
        for candidate in source_neck_candidates
        if candidate != "silver choker"
    )
    neckwear_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_016"
    )
    neckwear_dispositions = neckwear_existence["selection"][
        "existence_dispositions"
    ]
    source_neckwear_candidates = next(
        audit["selection"]["existence_review_candidates"]
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_family_neckwear_001"
    )
    assert [item["candidate"] for item in neckwear_dispositions] == (
        source_neckwear_candidates
    )
    assert {
        action: sum(item["action"] == action for item in neckwear_dispositions)
        for action in ("add_canonical", "do_not_add")
    } == {"add_canonical": 6, "do_not_add": 2}
    assert neckwear_existence["selection"]["deliberately_unshipped"] == [
        "beige neckerchief", "silver bowtie",
    ]
    assert not neckwear_existence["selection"]["retirement_candidates"]
    assert all(
        candidate not in current_by_name
        for candidate in ("beige neckerchief", "silver bowtie")
    )
    assert all(
        candidate in current_by_name
        for candidate in source_neckwear_candidates
        if candidate not in {"beige neckerchief", "silver bowtie"}
    )
    accessory_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_017"
    )
    accessory_dispositions = accessory_existence["selection"][
        "existence_dispositions"
    ]
    source_accessory_candidates = [
        candidate
        for cohort_id in (
            "km04_semantic_family_earrings_001",
            "km04_semantic_family_hairband_headband_001",
        )
        for candidate in next(
            audit["selection"]["existence_review_candidates"]
            for audit in all_audits
            if audit["cohort_id"] == cohort_id
        )
    ]
    assert [item["candidate"] for item in accessory_dispositions] == (
        source_accessory_candidates
    )
    assert {
        action: sum(item["action"] == action for item in accessory_dispositions)
        for action in ("add_canonical", "do_not_add")
    } == {"add_canonical": 9, "do_not_add": 6}
    assert accessory_existence["selection"]["deliberately_unshipped"] == [
        "unworn earrings", "asymmetrical hairband", "mismatched hairband",
        "braided hairband", "beige hairband", "silver headband",
    ]
    assert not accessory_existence["selection"]["retirement_candidates"]
    assert all(
        candidate not in current_by_name
        for candidate in accessory_existence["selection"][
            "deliberately_unshipped"
        ]
    )
    assert all(
        candidate in current_by_name
        for candidate in accessory_existence["selection"][
            "missing_tag_additions"
        ]
    )
    horn_marking_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_018"
    )
    horn_marking_dispositions = horn_marking_existence["selection"][
        "existence_dispositions"
    ]
    source_horn_marking_candidates = [
        candidate
        for cohort_id in (
            "km04_semantic_family_fur_markings_001",
            "km04_semantic_family_horns_001",
        )
        for candidate in next(
            audit["selection"]["existence_review_candidates"]
            for audit in all_audits
            if audit["cohort_id"] == cohort_id
        )
    ]
    assert [item["candidate"] for item in horn_marking_dispositions] == (
        source_horn_marking_candidates
    )
    assert {
        action: sum(item["action"] == action for item in horn_marking_dispositions)
        for action in ("add_canonical", "do_not_add", "already_present")
    } == {"add_canonical": 4, "do_not_add": 4, "already_present": 1}
    assert horn_marking_existence["selection"]["deliberately_unshipped"] == [
        "leopard spots", "jaguar spots", "cheetah markings", "spotted coat",
    ]
    assert not horn_marking_existence["selection"]["retirement_candidates"]
    assert all(
        candidate not in current_by_name
        for candidate in horn_marking_existence["selection"][
            "deliberately_unshipped"
        ]
    )
    assert all(
        candidate in current_by_name
        for candidate in (
            "horned hood",
            *horn_marking_existence["selection"]["missing_tag_additions"],
        )
    )
    hair_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_019"
    )
    hair_dispositions = hair_existence["selection"][
        "existence_dispositions"
    ]
    source_hair_candidates = [
        candidate
        for cohort_id in (
            "km04_semantic_family_bangs_001",
            "km04_semantic_family_hair_style_001",
            "km04_semantic_family_hair_color_001",
        )
        for candidate in next(
            audit["selection"]["existence_review_candidates"]
            for audit in all_audits
            if audit["cohort_id"] == cohort_id
        )
    ]
    assert [item["candidate"] for item in hair_dispositions] == (
        source_hair_candidates
    )
    assert {
        action: sum(item["action"] == action for item in hair_dispositions)
        for action in (
            "add_canonical", "retire_candidate", "already_merged",
            "already_present",
        )
    } == {
        "add_canonical": 2,
        "retire_candidate": 3,
        "already_merged": 1,
        "already_present": 1,
    }
    assert hair_existence["selection"]["retirement_candidates"] == [
        "dyed bangs", "medium bangs", "gradient streaked purple hair",
    ]
    assert not hair_existence["selection"]["deliberately_unshipped"]
    assert all(
        candidate in current_by_name
        for candidate in (
            "dyed bangs", "medium bangs", "folded hair",
            "gradient streaked purple hair",
            *hair_existence["selection"]["missing_tag_additions"],
        )
    )
    assert current_by_name["heart hair"]["id"] in current["removed_tag_ids"]
    assert current["merged_tag_ids"]["heart_hair"] == "heart_shaped_hair"
    eye_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_020"
    )
    eye_dispositions = eye_existence["selection"]["existence_dispositions"]
    assert [item["candidate"] for item in eye_dispositions] == [
        "big eyes", "blinking", "byakugan", "geass",
        "mangekyou sharingan", "persona eyes", "rinnegan", "sharingan",
        "snowflakes-shaped pupils", "halation pupils", "moon-shaped pupils",
    ]
    assert {
        action: sum(item["action"] == action for item in eye_dispositions)
        for action in ("add_canonical", "add_as_alias", "do_not_add")
    } == {
        "add_canonical": 6,
        "add_as_alias": 1,
        "do_not_add": 4,
    }
    assert not eye_existence["selection"]["retirement_candidates"]
    assert eye_existence["selection"]["deliberately_unshipped"] == [
        "big eyes", "blinking", "halation pupils", "moon-shaped pupils",
    ]
    assert all(
        candidate in current_by_name
        for candidate in eye_existence["selection"]["missing_tag_additions"]
    )
    assert {
        candidate: current_by_name[candidate]["category"]
        for candidate in eye_existence["selection"]["missing_tag_additions"]
    } == {
        "byakugan": "appearance_eyes",
        "geass": "appearance_eyes",
        "mangekyou sharingan": "appearance_eyes",
        "persona eyes": "subject_focus",
        "rinnegan": "appearance_eyes",
        "sharingan": "appearance_eyes",
    }
    assert all(
        candidate not in current_by_name
        for candidate in eye_existence["selection"]["deliberately_unshipped"]
    )
    assert "snowflakes-shaped pupils" in current_by_name[
        "snowflake pupils"
    ]["aliases"]
    contact_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_021"
    )
    contact_dispositions = contact_existence["selection"][
        "existence_dispositions"
    ]
    assert [item["candidate"] for item in contact_dispositions] == [
        "antler grab", "neck grab", "throat grab", "shoulder grab",
        "foot grab", "knee grab", "body grab", "tummy grab",
        "legs grab", "guided thigh grab", "clothes on shoulders",
        "hand on shoulder", "hands on shoulder", "hamster on shoulder",
        "insect on shoulder", "bird on leg",
        "foot on another's shoulder", "leg on another's shoulder",
    ]
    assert {
        action: sum(
            item["action"] == action for item in contact_dispositions
        )
        for action in ("add_canonical", "already_present", "do_not_add")
    } == {
        "add_canonical": 5,
        "already_present": 2,
        "do_not_add": 11,
    }
    assert not contact_existence["selection"]["retirement_candidates"]
    assert contact_existence["selection"]["deliberately_unshipped"] == [
        "neck grab", "throat grab", "shoulder grab", "foot grab",
        "knee grab", "body grab", "tummy grab", "legs grab",
        "clothes on shoulders", "hand on shoulder", "hands on shoulder",
    ]
    assert all(
        candidate in current_by_name
        for candidate in contact_existence["selection"][
            "missing_tag_additions"
        ]
    )
    assert {
        candidate: current_by_name[candidate]["category"]
        for candidate in contact_existence["selection"][
            "missing_tag_additions"
        ]
    } == {
        "antler grab": "grabbing",
        "guided thigh grab": "grabbing",
        "hamster on shoulder": "animal_on_shoulder",
        "insect on shoulder": "animal_on_shoulder",
        "animal on leg": "animal_on_leg",
        "bird on leg": "animal_on_leg",
        "hand on another's knee": "pose",
        "hands on another's knees": "pose",
        "pinching own belly": "action",
        "pinching another's belly": "action",
    }
    assert all(
        candidate not in current_by_name
        for candidate in contact_existence["selection"][
            "deliberately_unshipped"
        ]
    )
    assert current_by_name["foot on another's shoulder"]["category"] == (
        "on_shoulder"
    )
    assert current_by_name["leg on another's shoulder"]["category"] == (
        "on_shoulder"
    )
    assert not current_by_name["insect on shoulder"].get("aliases", [])
    assert "grabbing own belly" in current_by_name["pinching own belly"][
        "aliases"
    ]
    assert "grabbing another's belly" in current_by_name[
        "pinching another's belly"
    ]["aliases"]
    garment_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_022"
    )
    garment_dispositions = garment_existence["selection"][
        "existence_dispositions"
    ]
    assert [item["candidate"] for item in garment_dispositions] == [
        "bow skirt", "fruit underskirt", "bikini under skirt",
        "skirt under kimono", "skirt fan", "spank skirt",
        "spiked skirt", "studded skirt", "tied skirt", "chima",
        "dark blue shorts", "legwear under shorts", "beige shorts",
        "belted shorts", "lace-up shorts", "lavender shorts",
        "shorts over legwear", "shorts under shorts", "backless kimono",
        "kimono dress", "sweater under kimono", "gold kimono",
        "unworn kimono", "no kimono",
    ]
    assert {
        action: sum(
            item["action"] == action for item in garment_dispositions
        )
        for action in (
            "add_canonical", "add_as_alias", "already_present",
            "retire_candidate", "do_not_add",
        )
    } == {
        "add_canonical": 10,
        "add_as_alias": 2,
        "already_present": 1,
        "retire_candidate": 2,
        "do_not_add": 9,
    }
    assert garment_existence["selection"]["retirement_candidates"] == [
        "bow skirt", "legwear under shorts",
    ]
    assert all(
        candidate in current_by_name
        for candidate in garment_existence["selection"][
            "missing_tag_additions"
        ]
    )
    assert {
        candidate: current_by_name[candidate]["category"]
        for candidate in garment_existence["selection"][
            "missing_tag_additions"
        ]
    } == {
        "fruit underskirt": "skirt",
        "bikini under skirt": "skirt",
        "skirt under kimono": "skirt",
        "spank skirt": "skirt",
        "spiked skirt": "skirt",
        "studded skirt": "skirt",
        "tied skirt": "skirt",
        "chima (clothes)": "skirt",
        "backless kimono": "kimono",
        "kimono dress": "clothing_dresses",
        "unworn kimono": "kimono",
    }
    assert all(
        candidate not in current_by_name
        for candidate in garment_existence["selection"][
            "deliberately_unshipped"
        ]
    )
    assert {"chima", "치마"} <= set(
        current_by_name["chima (clothes)"]["aliases"]
    )
    assert "shorts under shorts" in current_by_name[
        "bike shorts under shorts"
    ]["aliases"]
    assert current_by_name["dark blue shorts"]["category"] == "shorts"
    assert current_by_name["bow skirt"]["category"] == "uncategorized"
    head_face_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_023"
    )
    head_face_dispositions = head_face_existence["selection"][
        "existence_dispositions"
    ]
    assert [item["candidate"] for item in head_face_dispositions] == [
        "eyebrows", "pouty lips", "blue nose", "white nose",
        "mouth in shadow", "background character", "symbol in mouth",
        "book on head", "dog on head", "ofuda on head",
        "pillow on head", "plant on head", "stuffed animal on head",
        "eyewear removed",
    ]
    assert {
        action: sum(
            item["action"] == action for item in head_face_dispositions
        )
        for action in (
            "add_canonical", "add_as_alias", "already_merged",
            "do_not_add",
        )
    } == {
        "add_canonical": 6,
        "add_as_alias": 1,
        "already_merged": 1,
        "do_not_add": 6,
    }
    assert not head_face_existence["selection"]["retirement_candidates"]
    assert {
        candidate: current_by_name[candidate]["category"]
        for candidate in head_face_existence["selection"][
            "missing_tag_additions"
        ]
    } == {
        "blue nose": "appearance_face",
        "book on head": "on_head",
        "dog on head": "animal_on_head",
        "ofuda on head": "on_head",
        "plant on head": "on_head",
        "stuffed animal on head": "animal_on_head",
    }
    assert all(
        candidate not in current_by_name
        for candidate in head_face_existence["selection"][
            "deliberately_unshipped"
        ]
    )
    assert current_by_name["background characters"]["category"] == (
        "image_subject_count"
    )
    assert "background character" in current_by_name[
        "background characters"
    ]["aliases"]
    assert current_by_name["eyewear removed"]["category"] == "uncategorized"
    assert current_by_name["unworn eyewear"]["category"] == "eyewear"
    relationship_triplets = {
        (
            item["kind"], item["source"], tuple(item["targets"]),
        )
        for item in head_face_existence["relationships"]
    }
    assert (
        "entailment", "dog on head", ("dog",),
    ) in relationship_triplets
    assert (
        "entailment", "stuffed animal on head", ("stuffed animal",),
    ) in relationship_triplets
    garment_state_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_024"
    )
    garment_state_dispositions = garment_state_existence["selection"][
        "existence_dispositions"
    ]
    assert [item["candidate"] for item in garment_state_dispositions] == [
        "feather armlet", "cake dress", "feather dress", "half-dress",
        "egyptian attire", "floating clothes", "greek clothes",
        "through clothes", "untied", "santa gloves",
        "short-sleeved coat", "sleeves past elbows", "very long sleeves",
        "bikini lift", "front zipper swimsuit", "highleg swimsuit",
        "o-ring swimsuit",
    ]
    assert {
        action: sum(
            item["action"] == action for item in garment_state_dispositions
        )
        for action in (
            "add_canonical", "already_present", "already_merged",
            "retire_candidate", "do_not_add",
        )
    } == {
        "add_canonical": 3,
        "already_present": 3,
        "already_merged": 1,
        "retire_candidate": 9,
        "do_not_add": 1,
    }
    assert garment_state_existence["selection"]["retirement_candidates"] == [
        "feather armlet", "greek clothes", "untied", "santa gloves",
        "sleeves past elbows", "very long sleeves", "bikini lift",
        "highleg swimsuit", "o-ring swimsuit",
    ]
    assert {
        candidate: current_by_name[candidate]["category"]
        for candidate in garment_state_existence["selection"][
            "missing_tag_additions"
        ]
    } == {
        "cake dress": "clothing_dresses",
        "feather dress": "clothing_dresses",
        "short-sleeved coat": "coat",
    }
    assert "half-dress" not in current_by_name
    assert current_by_name["floating clothes"]["category"] == "modifications"
    assert current_by_name["through clothes"]["category"] == "sex"
    assert current_by_name["through clothes"]["content_sensitivity"][
        "minimum_rating"
    ] == "explicit"
    assert current_by_name["through clothes"]["content_sensitivity"][
        "content_flags"
    ] == ["sexual activity"]
    assert current_by_name["front zipper swimsuit"]["category"] == "swimsuit"
    effective_by_name = {
        normalize_tag(str(item.get("display") or "")): item
        for item in load_effective_tag_defaults(DEFAULTS).tags
    }
    assert "egyptian attire" not in effective_by_name
    assert effective_by_name["egyptian clothes"]["id"] == "egyptian_clothes"
    garment_relationship_triplets = {
        (
            item["kind"], item["source"], tuple(item["targets"]),
        )
        for item in garment_state_existence["relationships"]
    }
    assert (
        "entailment", "short-sleeved coat", ("short sleeves",),
    ) in garment_relationship_triplets
    assert (
        "entailment", "front zipper swimsuit (realise)",
        ("front zipper swimsuit",),
    ) in garment_relationship_triplets
    appearance_existence = next(
        audit
        for audit in all_audits
        if audit["cohort_id"] == "km04_semantic_second_pass_existence_025"
    )
    appearance_dispositions = appearance_existence["selection"][
        "existence_dispositions"
    ]
    assert [item["candidate"] for item in appearance_dispositions] == [
        "dark blue-grey skin", "gradient skin", "metalic skin",
        "water droplets cover her glistening skin", "primary colors",
        "gradient theme", "kyubi", "large animal", "panther",
        "serval print", "calico",
    ]
    assert {
        action: sum(
            item["action"] == action for item in appearance_dispositions
        )
        for action in (
            "add_canonical", "already_present", "already_merged",
            "retire_candidate",
        )
    } == {
        "add_canonical": 2,
        "already_present": 2,
        "already_merged": 2,
        "retire_candidate": 5,
    }
    assert appearance_existence["selection"]["retirement_candidates"] == [
        "gradient skin", "water droplets cover her glistening skin",
        "large animal", "serval print", "calico",
    ]
    assert {
        candidate: current_by_name[candidate]["category"]
        for candidate in appearance_existence["selection"][
            "missing_tag_additions"
        ]
    } == {
        "primary colors": "color_theme",
        "gradient theme": "color_theme",
        "calico cat": "feline_animal",
        "jaguar": "feline_animal",
        "snow leopard": "feline_animal",
        "serval": "feline_animal",
    }
    assert current_by_name["panther"]["category"] == "feline_animal"
    assert current_by_name["serval print"]["category"] == "uncategorized"
    assert "metalic skin" not in effective_by_name
    assert effective_by_name["metal skin"]["id"] == "metal_skin"
    assert "kyubi" not in effective_by_name
    assert effective_by_name["kyuubi"]["id"] == "kyuubi"
    appearance_relationship_triplets = {
        (
            item["kind"], item["source"], tuple(item["targets"]),
        )
        for item in appearance_existence["relationships"]
    }
    assert appearance_relationship_triplets == {
        ("specificity", "primary colors", ("triadic colors",)),
        ("specificity", "calico cat", ("cat",)),
        ("entailment", "calico cat", ("calico (pattern)",)),
        ("specificity", "jaguar", ("panther",)),
        ("specificity", "snow leopard", ("panther",)),
        ("specificity", "panther", ("animal",)),
        ("specificity", "serval", ("animal",)),
    }
    category_by_id = _effective_category_payloads(tmp_path)
    assert category_by_id["animal_on_leg"]["parent_id"] == "pose"
    assert category_by_id["animal_on_leg"]["base_tag_id"] == (
        "animal_on_leg"
    )
    assert category_by_id["bird_animal"]["parent_id"] == "animal"
    assert category_by_id["bird_animal"]["base_tag_policy"] == "none"
    assert category_by_id["fish_animal"]["parent_id"] == "animal"
    assert category_by_id["fish_animal"]["base_tag_policy"] == "none"
    assert category_by_id["reptile_animal"]["parent_id"] == "animal"
    assert category_by_id["reptile_animal"]["base_tag_policy"] == "none"
    assert category_by_id["amphibian_animal"]["parent_id"] == "animal"
    assert category_by_id["amphibian_animal"]["base_tag_policy"] == "none"
    assert category_by_id["invertebrate_animal"]["parent_id"] == "animal"
    assert category_by_id["invertebrate_animal"]["base_tag_policy"] == "none"
    for category_id in (
        "insect_animal", "arachnid_animal", "crustacean_animal",
        "myriapod_animal", "mollusk_animal", "cnidarian_animal",
        "echinoderm_animal", "worm_animal",
    ):
        assert category_by_id[category_id]["parent_id"] == (
            "invertebrate_animal"
        )
        assert category_by_id[category_id]["base_tag_policy"] == "none"
    assert category_by_id["mammal_animal"]["parent_id"] == "animal"
    assert category_by_id["mammal_animal"]["base_tag_policy"] == "none"
    assert category_by_id["canid_animal"]["parent_id"] == "mammal_animal"
    assert category_by_id["canid_animal"]["base_tag_policy"] == "none"
    assert category_by_id["feline_animal"]["parent_id"] == "mammal_animal"
    assert category_by_id["feline_animal"]["base_tag_policy"] == "none"
    assert category_by_id["species"]["description"]
    for category_id in (
        "humanoid_species", "fantasy_creature", "spirit_undead",
        "artificial_being",
    ):
        assert category_by_id[category_id]["parent_id"] == "species"
        assert category_by_id[category_id]["base_tag_policy"] == "none"
    assert compilation.decision_count == 14134
    assert compilation.addition_count == 2931
    assert compilation.hold_count == 5668  # Includes the drawer-to-box semantic hold.
    assert compilation.identity_review_count == 2892
    assert compilation.merge_candidate_count == 140


def test_final_existence_pass_resolves_every_candidate_conservatively(tmp_path):
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    audit = next(
        item
        for item in audits
        if item["cohort_id"] == "km04_semantic_second_pass_existence_026"
    )
    dispositions = audit["selection"]["existence_dispositions"]
    assert [item["candidate"] for item in dispositions] == [
        "background characters", "breast curtain", "close to orgasm",
        "club", "cum on boy", "egyptian", "feather wand",
        "giant teacup", "gradient feathers", "hose around leg",
        "imminent stimulation", "magic restraints", "magic symbol",
        "mixed bathing", "on bicycle", "on horse", "on sand",
        "on snow", "roots", "starry background",
    ]
    assert {
        action: sum(item["action"] == action for item in dispositions)
        for action in (
            "add_canonical", "already_merged", "already_present",
            "do_not_add", "retire_candidate",
        )
    } == {
        "add_canonical": 1,
        "already_merged": 1,
        "already_present": 8,
        "do_not_add": 3,
        "retire_candidate": 7,
    }
    assert audit["selection"]["retirement_candidates"] == [
        "breast curtain", "club", "cum on boy", "egyptian",
        "imminent stimulation", "roots", "starry background",
    ]
    assert audit["selection"]["deliberately_unshipped"] == [
        "on horse", "on sand", "on snow",
    ]
    assert audit["selection"]["missing_tag_additions"] == ["on bicycle"]
    assert audit["relationships"] == [
        {
            "kind": "entailment",
            "source": "on bicycle",
            "targets": ["bicycle"],
            "reason": "The exact support relationship necessarily depicts a visible bicycle.",
        }
    ]
    assert audit["identity_reviews"] == [
        {
            "tags": ["on bicycle", "riding bicycle"],
            "decision": "keep_separate",
            "reason": (
                "On bicycle includes passengers and stationary support poses, "
                "while riding bicycle requires active riding or control."
            ),
        }
    ]

    tags = _effective_tags(tmp_path)
    on_bicycle = tags.find("on bicycle")
    assert on_bicycle is not None
    assert on_bicycle.category == "on"
    assert tags.find("riding bicycle").id != on_bicycle.id
    assert tags.find("on horse") is None
    assert tags.find("on sand") is None
    assert tags.find("on snow") is None
    on_bicycle_relationships = [
        item
        for item in build_reviewed_tag_semantic_relationships(tags, AUDITS)
        if (
            item.source_endpoint is not None
            and item.source_endpoint.id == on_bicycle.id
        )
    ]
    assert len(on_bicycle_relationships) == 1
    assert on_bicycle_relationships[0].kind == "entailment"
    assert [
        item.id for item in on_bicycle_relationships[0].target_endpoints
    ] == ["bicycle"]


def test_feline_animal_second_pass_keeps_exact_species_and_cross_kind_boundaries(
    tmp_path,
):
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    audit = next(
        item
        for item in audits
        if item["cohort_id"]
        == "km04_semantic_family_feline_animals_second_pass_001"
    )
    assert audit["selection"]["effective_family_count"] == 23
    assert audit["selection"]["missing_tag_additions"] == [
        "cheetah", "caracal", "ocelot", "sand cat", "lynx", "bobcat",
        "mountain lion", "tortoiseshell cat", "tabby cat", "tuxedo cat",
    ]
    assert len(audit["decisions"]) == 10
    assert len(audit["relationships"]) == 10
    assert len(audit["holds"]) == 11
    assert len(audit["identity_reviews"]) == 10
    assert audit["allowed_dimensions"] == []
    assert audit["modifier_values"] == []

    tags = _effective_tags(tmp_path)
    feline_names = {
        "black cat", "black panther", "bobcat", "calico cat", "caracal",
        "cat", "cheetah", "jaguar", "leopard", "lion", "lynx",
        "mountain lion", "ocelot", "panther", "sand cat", "serval",
        "snow leopard", "tabby cat", "tiger", "tortoiseshell cat",
        "tuxedo cat", "white cat", "white tiger",
    }
    assert all(tags.find(name).category == "feline_animal" for name in feline_names)
    assert tags.find("feline") is None
    assert tags.find("big cat") is None

    mountain_lion = tags.find("mountain lion")
    assert mountain_lion is not None
    assert tags.find("cougar (animal)").id == mountain_lion.id
    assert tags.find("puma (animal)").id == mountain_lion.id
    assert tags.find("puma concolor").id == mountain_lion.id
    assert tags.find("cougar") is None
    assert tags.find("puma") is None

    cat = tags.find("cat")
    assert cat is not None
    assert {normalize_tag(value) for value in cat.aliases} == {
        "ぬこ", "イエネコ", "cats",
    }
    assert {normalize_tag(value) for value in tags.find("animal").aliases} == {
        "动物",
    }

    relationship_triplets = {
        (item["kind"], item["source"], tuple(item["targets"]))
        for item in audit["relationships"]
    }
    assert relationship_triplets == {
        ("specificity", "cheetah", ("animal",)),
        ("specificity", "caracal", ("animal",)),
        ("specificity", "ocelot", ("animal",)),
        ("specificity", "sand cat", ("animal",)),
        ("specificity", "lynx", ("animal",)),
        ("specificity", "bobcat", ("lynx",)),
        ("specificity", "mountain lion", ("animal",)),
        ("specificity", "tortoiseshell cat", ("cat",)),
        ("specificity", "tabby cat", ("cat",)),
        ("specificity", "tuxedo cat", ("cat",)),
    }

    service = RelatedTagSuggestionService(tags)
    for source, expected in (
        ("cheetah", {"animal"}),
        ("caracal", {"animal"}),
        ("bobcat", {"lynx"}),
        ("mountain lion", {"animal"}),
        ("tortoiseshell cat", {"cat"}),
        ("tabby cat", {"cat"}),
        ("tuxedo cat", {"cat"}),
    ):
        assert {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=1)
        } == expected
    for source, excluded in (
        ("cheetah", {"cheetah spots", "spotted fur", "animal print"}),
        ("caracal", {"caracal (kemono friends)", "ear tufts", "cat"}),
        ("sand cat", {"sand cat (kemono friends)", "sand", "desert"}),
        ("mountain lion", {"lion", "panther", "black panther", "mountain"}),
        ("tuxedo cat", {"tuxedo", "black cat", "white cat", "formal"}),
    ):
        assert not excluded & {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=2)
        }


def test_canid_animal_second_pass_keeps_exact_species_and_cross_kind_boundaries(
    tmp_path,
):
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    audit = next(
        item
        for item in audits
        if item["cohort_id"]
        == "km04_semantic_family_canid_animals_second_pass_001"
    )
    assert audit["selection"]["effective_family_count"] == 15
    assert audit["selection"]["missing_tag_additions"] == [
        "coyote", "dingo", "red fox", "arctic fox", "silver fox",
        "african wild dog", "dhole", "raccoon dog",
    ]
    assert len(audit["decisions"]) == 8
    assert len(audit["relationships"]) == 8
    assert len(audit["holds"]) == 8
    assert len(audit["identity_reviews"]) == 9
    assert audit["allowed_dimensions"] == []
    assert audit["modifier_values"] == []

    tags = _effective_tags(tmp_path)
    canid_names = {
        "african wild dog", "arctic fox", "coyote", "dhole", "dingo",
        "dog", "fennec fox", "fox", "jackal", "puppy", "raccoon dog",
        "red fox", "shiba inu", "silver fox", "wolf",
    }
    assert all(
        tags.find(name).category == "canid_animal" for name in canid_names
    )
    assert tags.find("canine") is None
    assert tags.find("wild dog") is None

    dog = tags.find("dog")
    assert dog is not None
    assert {normalize_tag(value) for value in dog.aliases} == {
        "イヌ", "dogs",
    }
    assert tags.find("Doggy") is None

    wolf = tags.find("wolf")
    assert wolf is not None
    assert tags.find("gray wolf").id == wolf.id
    assert tags.find("grey wolf").id == wolf.id
    assert tags.find("grey wolf (kemono friends)").id != wolf.id
    assert tags.find("fennec").id == tags.find("fennec fox").id

    for alias, canonical in (
        ("canis latrans", "coyote"),
        ("canis lupus dingo", "dingo"),
        ("vulpes vulpes", "red fox"),
        ("vulpes lagopus", "arctic fox"),
        ("silver fox (animal)", "silver fox"),
        ("lycaon pictus", "african wild dog"),
        ("cuon alpinus", "dhole"),
        ("tanuki (animal)", "raccoon dog"),
    ):
        assert tags.find(alias).id == tags.find(canonical).id
    assert tags.find("silver fox (kemono friends)").id != tags.find(
        "silver fox"
    ).id
    assert tags.find("african wild dog (kemono friends)").id != tags.find(
        "african wild dog"
    ).id
    assert tags.find("dhole (kemono friends)").id != tags.find("dhole").id
    assert tags.find("tanuki").id != tags.find("raccoon dog").id
    assert tags.find("raccoon").id != tags.find("raccoon dog").id

    relationship_triplets = {
        (item["kind"], item["source"], tuple(item["targets"]))
        for item in audit["relationships"]
    }
    assert relationship_triplets == {
        ("specificity", "coyote", ("animal",)),
        ("specificity", "dingo", ("dog",)),
        ("specificity", "red fox", ("fox",)),
        ("specificity", "arctic fox", ("fox",)),
        ("specificity", "silver fox", ("red fox",)),
        ("specificity", "african wild dog", ("animal",)),
        ("specificity", "dhole", ("animal",)),
        ("specificity", "raccoon dog", ("animal",)),
    }

    service = RelatedTagSuggestionService(tags)
    for source, expected in (
        ("coyote", {"animal"}),
        ("dingo", {"dog"}),
        ("red fox", {"fox"}),
        ("arctic fox", {"fox"}),
        ("silver fox", {"red fox"}),
        ("african wild dog", {"animal"}),
        ("dhole", {"animal"}),
        ("raccoon dog", {"animal"}),
    ):
        assert {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=1)
        } == expected
    for source, excluded in (
        ("coyote", {"wolf", "fox", "dog", "wolf tail"}),
        ("dingo", {"wolf", "shiba inu", "dog ears", "dog tail"}),
        ("red fox", {"silver fox", "arctic fox", "fox girl", "fox tail"}),
        ("arctic fox", {"red fox", "white fur", "snow", "fox ears"}),
        (
            "silver fox",
            {"grey hair", "black fur", "fox tail", "silver fox (kemono friends)"},
        ),
        (
            "african wild dog",
            {
                "african wild dog (kemono friends)",
                "spotted fur",
                "dog",
                "hyena girl",
            },
        ),
        ("dhole", {"dhole (kemono friends)", "fox", "dog", "red fur"}),
        ("raccoon dog", {"tanuki", "raccoon", "dog", "animal print"}),
    ):
        assert not excluded & {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=2)
        }


def test_bird_animal_second_pass_keeps_exact_species_and_cross_kind_boundaries(
    tmp_path,
):
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    audit = next(
        item
        for item in audits
        if item["cohort_id"]
        == "km04_semantic_family_bird_animals_second_pass_001"
    )
    assert audit["selection"]["effective_family_count"] == 34
    assert audit["selection"]["missing_tag_additions"] == [
        "raven (animal)", "hawk", "falcon", "vulture", "goose", "swan",
        "peafowl", "peacock", "flamingo", "ostrich", "heron",
        "hummingbird", "pelican", "stork", "toucan", "turkey (animal)",
    ]
    assert len(audit["decisions"]) == 16
    assert len(audit["relationships"]) == 16
    assert len(audit["holds"]) == 16
    assert len(audit["identity_reviews"]) == 18
    assert audit["allowed_dimensions"] == []
    assert audit["modifier_values"] == []

    tags = _effective_tags(tmp_path)
    bird_names = {
        "bird", "chick", "chicken", "crane (animal)", "crow", "dove",
        "duck", "duckling", "eagle", "falcon", "flamingo", "flock",
        "goose", "hawk", "heron", "hummingbird", "ostrich", "owl",
        "parrot", "peacock", "peafowl", "pelican", "penguin", "pigeon",
        "raven (animal)", "rooster", "seagull", "sparrow", "stork", "swan",
        "toucan", "turkey (animal)", "vulture", "white bird",
    }
    assert all(
        tags.find(name).category == "bird_animal" for name in bird_names
    )
    assert tags.find("avian") is None

    bird = tags.find("bird")
    assert bird is not None
    assert {normalize_tag(value) for value in bird.aliases} == {
        "birds", "とり", "鳥類", "鸟类",
    }
    for removed_alias in (
        "鳥ポケモン", "鳥と女の子", "观鸟", "野鳥", "スズメ目",
    ):
        assert tags.find(removed_alias) is None

    raven = tags.find("raven (animal)")
    assert raven is not None
    assert tags.find("raven").id == raven.id
    assert raven.id != tags.find("crow").id
    assert raven.id != tags.find("raven (dc)").id

    hawk = tags.find("hawk")
    assert hawk is not None
    assert tags.find("hawks").id == tags.find(
        "hawks (boku no hero academia)"
    ).id
    assert tags.find("hawks").id != hawk.id
    assert tags.find("turkey bird").id == tags.find("turkey (animal)").id
    assert tags.find("peacock").id != tags.find("peafowl").id
    assert tags.find("peacock").id != tags.find("peacock print").id

    relationship_triplets = {
        (item["kind"], item["source"], tuple(item["targets"]))
        for item in audit["relationships"]
    }
    assert relationship_triplets == {
        ("specificity", "raven (animal)", ("bird",)),
        ("specificity", "hawk", ("bird",)),
        ("specificity", "falcon", ("bird",)),
        ("specificity", "vulture", ("bird",)),
        ("specificity", "goose", ("bird",)),
        ("specificity", "swan", ("bird",)),
        ("specificity", "peafowl", ("bird",)),
        ("specificity", "peacock", ("peafowl",)),
        ("specificity", "flamingo", ("bird",)),
        ("specificity", "ostrich", ("bird",)),
        ("specificity", "heron", ("bird",)),
        ("specificity", "hummingbird", ("bird",)),
        ("specificity", "pelican", ("bird",)),
        ("specificity", "stork", ("bird",)),
        ("specificity", "toucan", ("bird",)),
        ("specificity", "turkey (animal)", ("bird",)),
    }

    service = RelatedTagSuggestionService(tags)
    for source in (
        "raven (animal)", "hawk", "falcon", "vulture", "goose", "swan",
        "peafowl", "flamingo", "ostrich", "heron", "hummingbird",
        "pelican", "stork", "toucan", "turkey (animal)", "pigeon",
    ):
        assert {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=1)
        } == {"bird"}
    assert {
        suggestion.display
        for suggestion in service.suggest(["peacock"], max_depth=1)
    } == {"peafowl"}

    for source, excluded in (
        ("raven (animal)", {"crow", "black", "raven (dc)", "flock"}),
        (
            "hawk",
            {"eagle", "falcon", "hawks (boku no hero academia)",
             "falconry glove"},
        ),
        (
            "falcon",
            {"hawk", "eagle", "smart falcon (umamusume)", "falconry glove"},
        ),
        ("vulture", {"eagle", "hawk", "dead animal", "corpse"}),
        ("goose", {"duck", "swan", "swimming", "flock"}),
        ("swan", {"goose", "duck", "white", "heart"}),
        ("peafowl", {"peacock", "peacock print", "colorful"}),
        ("peacock", {"peacock print", "blue", "green", "colorful"}),
        ("flamingo", {"pink", "water", "standing on one leg", "flock"}),
        ("ostrich", {"running", "desert", "long neck"}),
        ("heron", {"crane (animal)", "stork", "water", "flying"}),
        ("hummingbird", {"butterfly", "flower", "flying", "small"}),
        ("pelican", {"fish", "water", "eating"}),
        ("stork", {"crane (animal)", "heron", "baby"}),
        ("toucan", {"parrot", "colorful", "beak"}),
        ("turkey (animal)", {"chicken", "rooster", "food", "meat"}),
    ):
        assert not excluded & {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=2)
        }


def test_fish_animal_second_pass_keeps_exact_identity_and_compatibility_boundaries(
    tmp_path,
):
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    audit = next(
        item
        for item in audits
        if item["cohort_id"]
        == "km04_semantic_family_fish_animals_second_pass_001"
    )
    additions = [
        "angelfish", "arowana", "barracuda", "betta fish", "carp",
        "catfish", "coelacanth", "great white shark", "hammerhead shark",
        "lamprey", "lionfish", "manta ray", "moray eel", "oarfish",
        "ocean sunfish", "piranha", "pufferfish", "ray (fish)",
        "regal blue tang", "sailfish", "salmon", "seahorse", "stingray",
        "swordfish", "tuna", "whale shark",
    ]
    assert audit["selection"]["effective_family_count"] == 37
    assert audit["selection"]["missing_tag_additions"] == additions
    assert len(audit["decisions"]) == 26
    assert len(audit["relationships"]) == 26
    assert len(audit["holds"]) == 29
    assert len(audit["identity_reviews"]) == 27
    assert audit["allowed_dimensions"] == []
    assert audit["modifier_values"] == []

    tags = _effective_tags(tmp_path)
    assert all(tags.find(name).category == "fish_animal" for name in additions)
    direct_existing = {
        "anglerfish", "bagged fish", "clownfish", "eel", "fish",
        "flying fish", "goldfish", "koi", "saury", "shark",
        "tropical fish",
    }
    assert all(
        tags.find(name).category == "fish_animal" for name in direct_existing
    )

    fish = tags.find("fish")
    assert {normalize_tag(value) for value in fish.aliases} == {
        "fishes", "鱼类", "さかな", "물고기",
    }
    assert tags.find("淡水魚") is None
    assert tags.find("freshwater fish") is None
    assert tags.find("fish (food)").id != fish.id
    assert tags.find("betta").id == tags.find("betta fish").id
    assert tags.find("siamese fighting fish").id == tags.find(
        "betta fish"
    ).id
    assert tags.find("puffer fish").id == tags.find("pufferfish").id
    assert tags.find("blowfish").id == tags.find("pufferfish").id
    assert tags.find("ray fish").id == tags.find("ray (fish)").id
    assert tags.find("manta").id == tags.find("manta ray").id
    assert tags.find("white shark").id == tags.find(
        "great white shark"
    ).id
    assert tags.find("whale shark").id != tags.find("whale").id
    assert "raw detections require review" in tags.find(
        "flying fish"
    ).notes
    assert "raw detections require review" in tags.find("saury").notes

    expected_parents = {
        "angelfish": "tropical fish",
        "arowana": "fish",
        "barracuda": "fish",
        "betta fish": "tropical fish",
        "carp": "fish",
        "catfish": "fish",
        "coelacanth": "fish",
        "great white shark": "shark",
        "hammerhead shark": "shark",
        "lamprey": "fish",
        "lionfish": "tropical fish",
        "ray (fish)": "fish",
        "manta ray": "ray (fish)",
        "moray eel": "eel",
        "oarfish": "fish",
        "ocean sunfish": "fish",
        "piranha": "fish",
        "pufferfish": "fish",
        "regal blue tang": "tropical fish",
        "sailfish": "fish",
        "salmon": "fish",
        "seahorse": "fish",
        "stingray": "ray (fish)",
        "swordfish": "fish",
        "tuna": "fish",
        "whale shark": "shark",
    }
    relationships = {
        item["source"]: item["targets"][0]
        for item in audit["relationships"]
        if item["kind"] == "specificity"
    }
    assert relationships == expected_parents

    service = RelatedTagSuggestionService(tags)
    for source, expected in (
        *expected_parents.items(),
        ("fish", "animal"),
        ("flying fish", "fish"),
        ("saury", "fish"),
        ("koi", "carp"),
        ("goldfish", "carp"),
    ):
        assert {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=1)
        } == {expected}

    for source, excluded in (
        ("fish", {"water", "underwater", "swimming", "fish (food)"}),
        ("flying fish", {"wings", "flying", "water", "underwater"}),
        ("saury", {"fish (food)", "grilling", "autumn", "food"}),
        (
            "great white shark",
            {"large animal", "sharp teeth", "attack", "blood"},
        ),
        ("ray (fish)", {"manta ray", "stingray", "flying", "underwater"}),
        ("manta ray", {"stingray", "flying", "black", "underwater"}),
        ("piranha", {"sharp teeth", "attack", "blood", "skeleton"}),
        ("salmon", {"pink", "swimming", "fish (food)"}),
        ("tuna", {"salmon", "blue", "fish (food)", "food"}),
        ("whale shark", {"whale", "white", "large animal", "underwater"}),
    ):
        assert not excluded & {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=2)
        }


def test_invertebrate_second_pass_keeps_taxonomy_alias_and_training_boundaries(
    tmp_path,
):
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    audit = next(
        item
        for item in audits
        if item["cohort_id"]
        == "km04_semantic_family_invertebrate_animals_second_pass_001"
    )
    additions = [
        "insect", "ant", "wasp", "fly (insect)", "mosquito",
        "praying mantis", "cockroach", "cicada", "grasshopper",
        "cricket (insect)", "caterpillar", "firefly", "bumblebee",
        "stag beetle", "rhinoceros beetle", "scorpion", "tarantula",
        "centipede", "millipede", "lobster", "crayfish", "hermit crab",
        "slug", "nautilus", "cuttlefish", "sea slug", "nudibranch",
        "sea anemone", "sea urchin", "sea cucumber", "worm",
        "earthworm", "leech",
    ]
    assert audit["selection"]["effective_family_count"] == 64
    assert audit["selection"]["missing_tag_additions"] == additions
    assert len(audit["decisions"]) == 33
    assert len(audit["relationships"]) == 39
    assert len(audit["holds"]) == 35
    assert len(audit["identity_reviews"]) == 24
    assert audit["allowed_dimensions"] == []
    assert audit["modifier_values"] == []

    tags = _effective_tags(tmp_path)
    category_names = {
        "insect_animal": {
            "insect", "ant", "bee", "bumblebee", "wasp", "beetle",
            "ladybug", "stag beetle", "rhinoceros beetle", "butterfly",
            "moth", "caterpillar", "dragonfly", "fly (insect)",
            "mosquito", "praying mantis", "cockroach", "cicada",
            "grasshopper", "cricket (insect)", "firefly", "fireflies",
            "glowing butterfly", "aqua butterfly", "black butterfly",
            "blue butterfly", "brown butterfly", "green butterfly",
            "grey butterfly", "orange butterfly", "pink butterfly",
            "purple butterfly", "red butterfly", "white butterfly",
            "yellow butterfly",
        },
        "arachnid_animal": {"spider", "tarantula", "scorpion"},
        "crustacean_animal": {
            "crustacean", "crab", "hermit crab", "shrimp", "lobster",
            "crayfish",
        },
        "myriapod_animal": {"centipede", "millipede"},
        "mollusk_animal": {
            "snail", "slug", "sea slug", "nudibranch", "octopus",
            "squid", "cuttlefish", "nautilus",
        },
        "cnidarian_animal": {"coral", "jellyfish", "sea anemone"},
        "echinoderm_animal": {"starfish", "sea urchin", "sea cucumber"},
        "worm_animal": {"worm", "earthworm", "leech"},
    }
    for category, names in category_names.items():
        assert all(tags.find(name).category == category for name in names)
    assert tags.find("bug").category == "invertebrate_animal"

    insect = tags.find("insect")
    bug = tags.find("bug")
    assert insect is not None and bug is not None
    for alias in ("insects", "虫子", "昆虫", "こんちゅう", "곤충"):
        assert tags.find(alias).id == insect.id
        assert tags.find(alias).id != bug.id
    assert tags.find("蟲姦管理職") is None
    assert tags.find("hornet").id == tags.find("wasp").id
    assert tags.find("mantis").id == tags.find("praying mantis").id
    assert tags.find("crawfish").id == tags.find("crayfish").id
    assert tags.find("chambered nautilus").id == tags.find("nautilus").id
    assert tags.find("lightning bugs").id == tags.find("firefly").id
    assert tags.find("glowworm beetle") is None
    assert tags.find("nudibranch").id != tags.find("sea slug").id
    assert tags.find("sea slug").id != tags.find("slug").id
    assert tags.find("fly (insect)").id != tags.find("flying").id
    assert tags.find("cricket (insect)").id != tags.find("sportswear").id

    expected_parents = {
        "insect": "animal", "ant": "insect", "wasp": "insect",
        "fly (insect)": "insect", "mosquito": "insect",
        "praying mantis": "insect", "cockroach": "insect",
        "cicada": "insect", "grasshopper": "insect",
        "cricket (insect)": "insect", "caterpillar": "insect",
        "firefly": "beetle", "bumblebee": "bee",
        "stag beetle": "beetle", "rhinoceros beetle": "beetle",
        "scorpion": "animal", "tarantula": "spider",
        "centipede": "animal", "millipede": "animal",
        "lobster": "crustacean", "crayfish": "crustacean",
        "hermit crab": "crustacean", "slug": "animal",
        "nautilus": "animal", "cuttlefish": "animal",
        "sea slug": "animal", "nudibranch": "sea slug",
        "sea anemone": "animal", "sea urchin": "animal",
        "sea cucumber": "animal", "worm": "animal",
        "earthworm": "worm", "leech": "worm", "bee": "insect",
        "coral": "animal", "crab": "crustacean",
        "crustacean": "animal", "fireflies": "firefly",
        "squid": "animal",
    }
    relationship_map = {
        item["source"]: item["targets"][0]
        for item in audit["relationships"]
        if item["kind"] == "specificity"
    }
    assert relationship_map == expected_parents

    service = RelatedTagSuggestionService(tags)
    for source, expected in (
        ("butterfly", "insect"), ("beetle", "insect"),
        ("dragonfly", "insect"), ("moth", "insect"),
        ("ladybug", "beetle"), ("jellyfish", "animal"),
        ("octopus", "animal"), ("snail", "animal"),
        ("spider", "animal"), ("starfish", "animal"),
    ):
        assert expected in {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=1)
        }

    for unshipped in (
        "arachnid", "mollusk", "cnidarian", "echinoderm", "myriapod",
        "tick", "mite", "flea", "louse", "damselfly", "katydid",
        "termite", "earwig", "clam", "oyster", "mussel", "scallop",
        "barnacle", "horseshoe crab", "arthropod",
    ):
        assert tags.find(unshipped) is None

    for source, excluded in (
        ("insect", {"bug", "spider", "scorpion", "centipede", "crustacean"}),
        ("caterpillar", {"butterfly", "moth", "worm", "leaf", "eating"}),
        ("scorpion", {"spider", "lobster", "claws", "tail", "desert"}),
        ("crustacean", {"crab", "shrimp", "lobster", "food", "underwater"}),
        ("sea slug", {"slug", "nudibranch", "sea cucumber", "colorful"}),
        ("worm", {"earthworm", "leech", "caterpillar", "snake", "dirt"}),
    ):
        assert not excluded & {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=2)
        }


def test_remaining_animal_and_prehistoric_second_pass_keeps_visual_boundaries(
    tmp_path,
):
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    audit = next(
        item
        for item in audits
        if item["cohort_id"]
        == "km04_semantic_family_remaining_animal_prehistoric_second_pass_001"
    )
    additions = [
        "tyrannosaurus rex", "triceratops", "stegosaurus",
        "velociraptor", "brachiosaurus", "spinosaurus",
        "ankylosaurus", "parasaurolophus", "allosaurus",
        "dilophosaurus", "iguanodon", "pterosaur", "pteranodon",
        "plesiosaur", "mosasaurus", "ichthyosaur", "woolly mammoth",
        "saber-toothed cat",
    ]
    assert audit["selection"]["effective_family_count"] == 25
    assert audit["selection"]["missing_tag_additions"] == additions
    assert len(audit["decisions"]) == 18
    assert len(audit["relationships"]) == 23
    assert len(audit["holds"]) == 25
    assert len(audit["identity_reviews"]) == 12
    assert audit["allowed_dimensions"] == []
    assert audit["modifier_values"] == []

    tags = _effective_tags(tmp_path)
    assert all(
        tags.find(name).category == "whole_animal_state"
        for name in ("clothed animal", "dead animal", "oversized animal")
    )
    prehistoric_names = {
        "prehistoric animal", "dinosaur", *additions,
    }
    assert all(
        tags.find(name).category == "prehistoric_animal"
        for name in prehistoric_names
    )
    assert tags.find("animal").category == "animal"
    assert tags.find("slime (creature)").category == "fantasy_creature"
    assert "Fictional creatures" in tags.find("animal").notes
    assert "pterosaurs" in tags.find("dinosaur").notes
    assert "Ambient goo" in tags.find("slime (creature)").notes

    assert tags.find("t. rex").id == tags.find("tyrannosaurus rex").id
    assert tags.find("pterodactyl").id == tags.find("pterosaur").id
    assert tags.find("mosasaur").id == tags.find("mosasaurus").id
    assert tags.find("wooly mammoth").id == tags.find("woolly mammoth").id
    assert (
        tags.find("saber-toothed tiger").id
        == tags.find("saber-toothed cat").id
    )

    expected_parents = {
        "tyrannosaurus rex": "dinosaur", "triceratops": "dinosaur",
        "stegosaurus": "dinosaur", "velociraptor": "dinosaur",
        "brachiosaurus": "dinosaur", "spinosaurus": "dinosaur",
        "ankylosaurus": "dinosaur", "parasaurolophus": "dinosaur",
        "allosaurus": "dinosaur", "dilophosaurus": "dinosaur",
        "iguanodon": "dinosaur", "pterosaur": "prehistoric animal",
        "pteranodon": "pterosaur", "plesiosaur": "prehistoric animal",
        "mosasaurus": "prehistoric animal",
        "ichthyosaur": "prehistoric animal",
        "woolly mammoth": "prehistoric animal",
        "saber-toothed cat": "prehistoric animal",
    }
    relationship_map = {
        item["source"]: item["targets"][0]
        for item in audit["relationships"]
        if item["kind"] == "specificity"
    }
    for source, target in expected_parents.items():
        assert relationship_map[source] == target

    service = RelatedTagSuggestionService(tags)
    for source, expected in expected_parents.items():
        assert expected in {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=1)
        }

    for unshipped in (
        "taxidermy", "sauropod", "apatosaurus", "brontosaurus",
        "diplodocus", "deinonychus", "utahraptor", "archaeopteryx",
        "trilobite", "ammonite", "megalodon", "dunkleosteus",
        "mastodon", "smilodon",
    ):
        assert tags.find(unshipped) is None

    for source, excluded in (
        ("dinosaur", {"tyrannosaurus rex", "velociraptor", "dragon"}),
        ("tyrannosaurus rex", {"allosaurus", "teeth", "feathers"}),
        ("velociraptor", {"bird", "feathers", "claws", "attack"}),
        ("pterosaur", {"pteranodon", "bird", "bat (animal)", "flying"}),
        ("plesiosaur", {"long neck", "underwater", "swimming"}),
        ("ichthyosaur", {"dolphin", "shark", "fish", "underwater"}),
        ("woolly mammoth", {"elephant", "fur", "tusks", "snow"}),
    ):
        assert not excluded & {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=2)
        }


def test_species_second_pass_organizes_identity_without_implying_image_facts(
    tmp_path,
):
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    audit = next(
        item
        for item in audits
        if item["cohort_id"]
        == "km04_semantic_family_species_second_pass_001"
    )
    selection = audit["selection"]

    assert audit["decisions"] == []
    assert selection["category_additions"] == [
        "humanoid_species", "fantasy_creature", "spirit_undead",
        "artificial_being",
    ]
    assert {
        category: len(names)
        for category, names in selection["reorganized_tags"].items()
    } == {
        "artificial_being": 5,
        "fantasy_creature": 33,
        "spirit_undead": 8,
        "humanoid_species": 101,
    }
    assert selection["root_species_compatibility"] == ["tanuki"]
    assert selection["missing_tag_additions"] == []
    assert len(selection["existence_dispositions"]) == 9
    assert selection["retirement_candidates"] == [
        "asian", "human", "kemonomimi", "spirit", "white tiger girl",
        "fairy (sao)", "octarian",
    ]
    assert len(audit["relationships"]) == 4
    assert len(audit["holds"]) == 9
    assert len(audit["identity_reviews"]) == 6
    assert audit["allowed_dimensions"] == []
    assert audit["modifier_values"] == []

    tags = _effective_tags(tmp_path)
    expected_categories = {
        "android": "artificial_being",
        "dragon": "fantasy_creature",
        "vampire": "spirit_undead",
        "demon girl": "humanoid_species",
        "chibikemo": "anthropomorphic",
        "valkyrie": "subject_role",
        "tanuki": "species",
    }
    assert {
        name: tags.find(name).category for name in expected_categories
    } == expected_categories
    assert tags.find("fairy (sao)").id == "fairy_sao"
    assert tags.find("octarian").id == "octarian"
    assert {
        record.display
        for record in tags.tags.values()
        if record.category == "species"
    } == {"tanuki", "human", "octarian"}

    assert tags.find("bunnygirl") is None
    assert tags.find("ライオン耳").id == tags.find("lion ears").id
    assert tags.find("マーこれかわいい") is None
    assert tags.find("ロールミー") is None
    assert tags.find("ウマ娘ゆっくりダービー") is None
    assert tags.find("pokemon (creature)").aliases == [
        "ポケットモンスター(架空の生物)"
    ]

    service = RelatedTagSuggestionService(tags)
    for source, expected in (
        ("demon girl", set()),
        ("demon boy", set()),
        ("slime girl", {"monster girl"}),
        ("kyuubi", {"kitsune", "multiple tails"}),
    ):
        suggestions = {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=1)
        }
        assert expected <= suggestions
        if source in {"demon girl", "demon boy"}:
            assert not {"demon", "monster"} & {
                suggestion.display
                for suggestion in service.suggest([source], max_depth=2)
            }

    assert "monster" in {
        suggestion.display
        for suggestion in service.suggest(["demon"], max_depth=1)
    }
    assert "spirit" not in {
        suggestion.display
        for suggestion in service.suggest(["shikigami"], max_depth=1)
    }
    assert "playboy bunny" not in {
        suggestion.display
        for suggestion in service.suggest(["rabbit girl"], max_depth=2)
    }


def test_reptile_amphibian_second_pass_keeps_exact_identity_and_life_stage_boundaries(
    tmp_path,
):
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    audit = next(
        item
        for item in audits
        if item["cohort_id"]
        == "km04_semantic_family_reptile_amphibian_animals_second_pass_001"
    )
    additions = [
        "alligator", "crocodile", "tortoise", "gecko", "chameleon",
        "iguana", "komodo dragon", "cobra", "rattlesnake", "salamander",
        "axolotl", "tadpole",
    ]
    assert audit["selection"]["effective_family_count"] == 19
    assert audit["selection"]["missing_tag_additions"] == additions
    assert len(audit["decisions"]) == 12
    assert len(audit["relationships"]) == 12
    assert len(audit["holds"]) == 19
    assert len(audit["identity_reviews"]) == 15
    assert audit["allowed_dimensions"] == []
    assert audit["modifier_values"] == []

    tags = _effective_tags(tmp_path)
    reptile_names = {
        "alligator", "crocodile", "crocodilian", "tortoise", "turtle",
        "gecko", "chameleon", "iguana", "komodo dragon", "lizard",
        "cobra", "rattlesnake", "snake", "white snake",
    }
    amphibian_names = {
        "salamander", "axolotl", "tadpole", "frog", "toad (animal)",
    }
    assert all(
        tags.find(name).category == "reptile_animal" for name in reptile_names
    )
    assert all(
        tags.find(name).category == "amphibian_animal"
        for name in amphibian_names
    )
    for vague_or_held in (
        "reptile", "amphibian", "python", "boa", "newt", "tree frog",
        "bullfrog", "caiman", "gharial", "sea turtle",
    ):
        assert tags.find(vague_or_held) is None

    assert tags.find("alligators").id == tags.find("alligator").id
    assert tags.find("crocodiles").id == tags.find("crocodile").id
    assert tags.find("iguana (animal)").id == tags.find("iguana").id
    assert tags.find("rattle snake").id == tags.find("rattlesnake").id
    assert tags.find("mexican salamander").id == tags.find("axolotl").id
    assert tags.find("polliwog").id == tags.find("tadpole").id
    assert tags.find("pollywog").id == tags.find("tadpole").id
    assert tags.find("axolotl ears") is None
    assert tags.find("axolotl").id != tags.find("axolotl tail").id
    assert tags.find("komodo dragon").id != tags.find("dragon").id

    expected_parents = {
        "alligator": "crocodilian",
        "crocodile": "crocodilian",
        "tortoise": "turtle",
        "gecko": "lizard",
        "chameleon": "lizard",
        "iguana": "lizard",
        "komodo dragon": "lizard",
        "cobra": "snake",
        "rattlesnake": "snake",
        "salamander": "animal",
        "axolotl": "salamander",
        "tadpole": "animal",
    }
    relationships = {
        item["source"]: item["targets"][0]
        for item in audit["relationships"]
        if item["kind"] == "specificity"
    }
    assert relationships == expected_parents

    service = RelatedTagSuggestionService(tags)
    for source, expected in (
        *expected_parents.items(),
        ("crocodilian", "animal"),
        ("turtle", "animal"),
        ("lizard", "animal"),
        ("snake", "animal"),
        ("white snake", "snake"),
        ("frog", "animal"),
        ("toad (animal)", "animal"),
    ):
        assert {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=1)
        } == {expected}

    for source, excluded in (
        ("alligator", {"crocodile", "water", "sharp teeth", "attack"}),
        ("crocodile", {"alligator", "water", "sharp teeth", "attack"}),
        ("crocodilian", {"alligator", "crocodile", "caiman", "gharial"}),
        ("chameleon", {"colorful", "multicolored", "camouflage", "long tongue"}),
        ("komodo dragon", {"dragon", "dinosaur", "large animal", "venom"}),
        ("white snake", {"white", "albino", "snake hair", "white theme"}),
        ("axolotl", {"axolotl ears", "axolotl tail", "pink", "water"}),
        ("tadpole", {"frog", "toad (animal)", "fish", "swimming", "water"}),
        ("frog", {"toad (animal)", "green", "jumping", "lily pad"}),
    ):
        assert not excluded & {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=2)
        }


def test_mammal_animal_second_pass_keeps_exact_identity_and_router_boundaries(
    tmp_path,
):
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    audit = next(
        item
        for item in audits
        if item["cohort_id"]
        == "km04_semantic_family_mammal_animals_second_pass_001"
    )
    additions = [
        "mouse (animal)", "rat", "giraffe", "zebra", "rhinoceros",
        "hippopotamus", "camel", "donkey", "alpaca", "llama", "kangaroo",
        "koala", "ape", "gorilla", "chimpanzee", "red panda", "capybara",
        "walrus", "manatee", "moose", "bison", "hyena", "sloth", "skunk",
        "beaver", "sea lion", "orangutan", "platypus",
    ]
    assert audit["selection"]["effective_family_count"] == 92
    assert audit["selection"]["missing_tag_additions"] == additions
    assert len(audit["decisions"]) == 28
    assert len(audit["relationships"]) == 31
    assert len(audit["holds"]) == 28
    assert len(audit["identity_reviews"]) == 39
    assert audit["allowed_dimensions"] == []
    assert audit["modifier_values"] == []

    tags = _effective_tags(tmp_path)
    assert tags.find("mammal") is None
    assert all(tags.find(name).category == "mammal_animal" for name in additions)
    direct_existing = {
        "angora rabbit", "bat (animal)", "bear", "boar", "cow", "deer",
        "dolphin", "elephant", "ferret", "goat", "hamster", "hedgehog",
        "horse", "monkey", "orca", "otter", "panda", "pig", "polar bear",
        "rabbit", "raccoon", "reindeer", "seal (animal)", "sheep", "squirrel",
        "whale",
    }
    assert all(
        tags.find(name).category == "mammal_animal" for name in direct_existing
    )
    assert tags.find("dog").category == "canid_animal"
    assert tags.find("cat").category == "feline_animal"

    mouse_router = tags.find("mouse")
    mouse_animal = tags.find("mouse (animal)")
    assert mouse_router.category == "uncategorized"
    assert mouse_router.id != mouse_animal.id
    assert tags.find("mouse animal").id == mouse_animal.id
    assert tags.find("mice").id == mouse_animal.id
    assert tags.find("computer mouse").id != mouse_animal.id
    assert tags.find("rat").id != mouse_animal.id

    rabbit = tags.find("rabbit")
    assert tags.find("bunny").id == rabbit.id
    assert tags.find("rabbits").id == rabbit.id
    assert tags.find("うさぎと女の子") is None
    pig_notes = tags.find("pig").notes
    assert pig_notes.startswith("A living domestic pig")
    assert "toys, symbols" in pig_notes
    assert tags.find("red panda").id != tags.find("panda").id
    assert tags.find("sea lion").id != tags.find("seal (animal)").id
    assert tags.find("zebra").id != tags.find("horse").id

    expected_parents = {name: "animal" for name in additions}
    expected_parents.update({
        "gorilla": "ape",
        "chimpanzee": "ape",
        "orangutan": "ape",
        "moose": "deer",
        "bear": "animal",
        "boar": "animal",
        "reindeer": "deer",
    })
    relationships = {
        item["source"]: item["targets"][0]
        for item in audit["relationships"]
        if item["kind"] == "specificity"
    }
    assert relationships == expected_parents

    service = RelatedTagSuggestionService(tags)
    for source, parent in expected_parents.items():
        assert {
            suggestion.display
            for suggestion in service.suggest([source], max_depth=1)
        } == {parent}

    reviewed_pairs = {
        frozenset(item["tags"]) for item in audit["identity_reviews"]
    }
    assert {
        frozenset(("mouse (animal)", "rat")),
        frozenset(("mouse (animal)", "mouse")),
        frozenset(("llama", "alpaca")),
        frozenset(("red panda", "panda")),
        frozenset(("walrus", "seal (animal)")),
        frozenset(("sea lion", "seal (animal)")),
        frozenset(("hyena", "african wild dog")),
        frozenset(("platypus", "duck")),
    } <= reviewed_pairs


def test_reviewed_semantics_replace_boilerplate_and_separate_roles_from_uniforms(
    tmp_path,
):
    effective = load_effective_tag_defaults(DEFAULTS)
    by_name = {
        normalize_tag(str(item.get("display") or "")): item
        for item in effective.tags
    }
    historical = load_tag_default_compilation_source(
        DEFAULTS,
        include_removed_tag_ids=effective.removed_tag_ids,
    )
    historical_by_name = {
        normalize_tag(str(item.get("display") or "")): item
        for item in historical.tags
    }
    for resolution in load_reviewed_tag_identity_resolutions(IDENTITY_RESOLUTIONS):
        if resolution["decision"] != "merge_approved":
            continue
        survivor = by_name[resolution["canonical"]]
        for historical_name in resolution["tags"]:
            by_name.setdefault(historical_name, survivor)
    remaining_placeholders = [
        item
        for item in effective.tags
        if not str(item.get("notes") or "").strip()
        or str(item.get("notes") or "").strip() in PLACEHOLDER_NOTES
    ]
    assert not remaining_placeholders
    for tag in (
        "annie leonhardt",
        "krista lenz",
        "d.va (overwatch)",
        "gawr gura",
        "glaceon",
        "kamado tanjirou",
        "leafeon",
        "lucy heartfilia",
    ):
        canonical = "annie leonhart" if tag == "annie leonhardt" else tag
        assert by_name[canonical]["category"] == "character_identity"
        assert not by_name[canonical]["notes"].startswith(
            "Compatibility duplicate spelling for "
        )
    protected_category_examples = {
        "mod3 (girls' frontline)": "alternate",
        "cosplay": "clothing_2",
        "a certain high school uniform": "subject_occupation",
        "amestris military uniform": "subject_occupation",
        "alternate costume": "alternate",
        "adapted uniform": "modifications",
        "power suit (metroid)": "armor",
        "sailor swimsuit (idolmaster)": "swimsuit",
    }
    for tag, category in protected_category_examples.items():
        assert by_name[tag]["category"] == category
        assert by_name[tag]["notes"] not in PLACEHOLDER_NOTES
    assert "source-scoped fictional identity" in by_name[
        "2b (nier:automata)"
    ]["notes"]
    assert "Character Outfit identity" in by_name[
        "abigail williams (traveling outfit) (fate)"
    ]["notes"]
    expected_categories = {
        "squatting cowgirl position": "sex",
        "pointing at self": "action",
        "after kiss": "kissing",
        "fetal position": "laying",
        "heart in mouth": "shapes",
        "shared scarf": "clothing_accessories",
        "finger on eyewear": "adjusting",
        "lifting own clothes": "lifting",
        "bunny ears prank": "action",
        "arm cannon": "gun",
        "flexing": "pose",
        "biceps": "appearance_body",
        "double biceps pose": "pose",
        "one side up": "hair_style",
        "upside-down": "composition",
        "arrow through heart": "shapes",
        "shared speech bubble": "text",
        "affectionate": "subject_relationship",
        "flower over eye": "appearance_eyes",
        "zarei": "action",
        "flower eyepatch": "clothing_accessories",
        "late for school": "theme",
        "landscape": "composition",
        "above clouds": "composition",
        "ferris wheel": "objects",
        "carousel": "objects",
        "fountain": "objects",
        "market stall": "objects",
        "united states": "theme",
        "japan": "theme",
        "soviet": "theme",
        "germany": "theme",
        "train station": "scene_location",
        "airport": "scene_location",
        "bookstore": "scene_location",
        "school gym": "scene_location",
        "warehouse": "scene_location",
        "holding hands": "pose",
        "holding another's wrist": "grabbing",
        "holding behind back": "pose",
        "viewer holding leash": "composition",
        "holding breath": "action",
        "holding own dress": "lifting",
        "holding own skirt": "lifting",
        "holding weapon behind back": "pose",
        "navel": "anatomy",
        "feet": "subject_focus",
        "perspective": "composition",
        "open hands": "pose",
        "unbuttoned": "modifications",
        "vaginal": "sex",
        "back": "subject_focus",
        "nape": "anatomy",
        "neck": 'anatomy',
        "neck focus": "subject_focus",
        "bad neck": "image",
        "stomach (organ)": "anatomy",
        "walking": "action",
        "partially submerged": "in",
        "monochrome": "color_theme",
        "one eye closed": "expression",
        "speech bubble": "text",
        "phone": "objects",
        "low twintails": "hair_style",
        "white border": "composition",
        "virtual youtuber": "subject_role",
        "magical girl": "subject_role",
        "doctor": "subject_role",
        "teacher": "subject_role",
        "police": "theme",
        "scrunchie": "clothing_accessories",
        "cloudy sky": "scene_background",
        "cross": "shapes",
        "crossover": "theme",
        "building": "scene_location",
        "robot": "objects",
        "casual": "clothing",
        "tsurime": "appearance_eyes",
        "spot color": "color_theme",
        "dual persona": "composition",
        "snow": "weather",
        "rifle": "gun",
        "rape": "sex",
        "personification": "appearance_form",
        "sex": "sex",
        "pov hands": "composition",
        "paper": "objects",
        "black serafuku": "sailor_uniform",
        "serafuku": "sailor_uniform",
        "maid": "subject_role",
        "enmaided": "character_outfit",
        "wooden floor": "scene_background",
        "music": "action",
        "water drop": "effects",
        "drink": "food",
        "spaghetti strap": "clothing_2",
        "symbol in eye": "appearance_eyes",
        "two-sided fabric": "modifications",
        "painting (medium)": "artstyle",
        "shota": "age",
        "o o": "emote",
        "dakimakura (medium)": "composition",
        "gyaru": "clothing_2",
        "joints": "anatomy",
        "lightning": "weather",
        "mirror selfie": "action",
        "conductor baton": "objects",
        "gyaruo": "clothing_2",
        "chapter number": "text",
        "twig": "objects",
        "two-sided capelet": "capelet",
        "two-sided gloves": "gloves",
        "two-sided headwear": "headwear",
        "bush": "objects",
        "limited palette": "color_theme",
        "glass": "modifier_material",
        "gangbang": "sex",
        "mechanical arms": "anatomy",
        "shibari": "sex",
        "watercolor (medium)": "artstyle",
        "tatami": "scene_background",
        "purple bowtie": "clothing_accessories_neckwear",
        "toned female": "appearance_body",
        "foursome": "sex",
        "crest": "composition",
        "inseki": "subject_relationship",
        "magic trick": "action",
        "parent and child": "subject_relationship",
        "watercolor effect": "artstyle",
        "watercolor background": "scene_background",
        "washitsu": "scene_location",
        "pretz": "food",
        "bread": "food",
        "dagger": "weapon",
        "battle": "action",
        "round teeth": "appearance_face",
        "eye mask": "clothing_accessories",
        "playing instrument": "action",
        "photo (object)": "objects",
        "public indecency": "sex",
        "stitches": "markings",
        "gameplay mechanics": "theme",
        "winter": "time",
        "cross-section": "composition",
        "marker (medium)": "artstyle",
        "peaked lapels": "clothing_2",
        "blindfold mask": "clothing_accessories",
        "computer tower": "objects",
        "broken condom": "sexual",
        "photo (medium)": "artstyle",
        "trim brush": "objects",
        "stitched": "composition",
        "firecrackers": "effects",
        "crew neck": "clothing_2",
        "cowbell": "objects",
        "wagashi": "food",
        "onee-shota": "subject_relationship",
        "m legs": "pose",
        "east asian architecture": "scene_location",
        "bukkake": "sex",
        "pointing at viewer": "pose",
        "strap gap": "modifications",
        "frog": "amphibian_animal",
        "sexually suggestive": "theme",
        "dark persona": "alternate",
        "crescent moon": "time",
        "sanpaku": "sclera",
        "squeans": "emote",
        "mecha musume": "appearance_form",
        "brick wall": "scene_background",
        "stomach bulge": "sex",
        "handheld game console": "objects",
        "content rating": "text",
        "o-ring top": "clothing_tops",
        "black bag": "objects",
        "light persona": "alternate",
        "running bond": "scene_background",
        "drawing (action)": "action",
        "front-to-back": "composition",
        "flat screen tv": "objects",
        "plastic bottle": "objects",
        "leaning to the side": "pose",
        "white robe": "clothing_2",
        "cutoffs": "modifications",
        "voice actor connection": "theme",
        "infection monitor (arknights)": "clothing_accessories",
        "blue butterfly": "insect_animal",
        "greaves": "armor",
        "sunbeam": "lighting",
        "flat color": "artstyle",
        "dripping": 'effects',
        "shiny pokemon": "alternate",
        "aqua robe": "clothing_2",
        "cutoff jeans": "shorts",
        "hypnosis app": "objects",
        "suneate": "armor",
        "source quote": "text",
        "recording audio": "action",
        "mobile armor": "objects",
        "chopper (motorcycle)": "vehicles",
        "alternate shiny pokemon": "alternate",
        "prosthesis": "anatomy",
        "trigger discipline": "holding",
        "egg": "objects",
        "cyborg": "artificial_being",
        "unconventional maid": "clothing_2",
        "reference inset": "composition",
        "draph": "humanoid_species",
        "race queen": "subject_role",
        "dougi": "subject_occupation",
        "tile wall": "scene_background",
        "between fingers": "holding",
        "black corset": "clothing_2",
        "miqo'te": "humanoid_species",
        "lily (flower)": "objects",
        "futon": "furniture",
        "kote": "armor",
        "lap pillow": "on_lap",
        "gap (touhou)": "effects",
        "wardrobe malfunction": "action",
        "jaggy lines": "artstyle",
        "white corset": "clothing_2",
        "pixel art": "artstyle",
        "shiromuku": "kimono",
        "iron cross": "shapes",
        "kariginu": "clothing_2",
        "xd": "expression",
        "chain-link fence": "objects",
        "knight": "subject_role",
        "kogal": "clothing_2",
        "netorare": "subject_relationship",
        "oripathy lesion (arknights)": "appearance_body",
        "tank": "vehicles",
        "red armband": "clothing_accessories",
        "panty peek": "panties",
        "single off shoulder": "modifications",
        "teardrop": "emote",
        "blue overalls": "clothing_2",
        "gradient sky": "scene_background",
        "red buruma": "clothing_bottoms",
        "hot": "effects",
        "improvised gag": "sexual",
        "slime (substance)": "objects",
        "cross patty": "shapes",
        "material growth": "appearance_body",
        "armored vehicle": "vehicles",
        "rabbit ears antenna": "objects",
        "arm out of sleeve": "modifications",
        "single shoulder pad": "clothing_accessories",
        "temperature": "text",
        "slime boy": "humanoid_species",
        "denim overalls": "clothing_2",
        "girl sandwich": "composition",
        "demon": "fantasy_creature",
        "flip phone": "objects",
        "gold bracelet": "jewelry",
        "family": "subject_relationship",
        "time paradox": "theme",
        "humanoid robot": "artificial_being",
        "oppai loli": "age",
        "clone": "composition",
        "statue": "objects",
        "orange sky": "scene_background",
        "tablet pc": "objects",
        "spotlight": "lighting",
        "coattails": "modifications",
        "gold": "modifier_material",
        "boy and girl sandwich": "composition",
        "toy gun": "objects",
        "anachronism": "theme",
        "male yandere": "subject_role",
        "sculpture": "objects",
        "chabudai": "furniture",
        "harisen": "clothing_accessories",
        "couter": "armor",
        "changing clothes": "action",
        "tomoe (symbol)": "shapes",
        "road sign": "objects",
        "ear tag": "objects",
        "damaged": "effects",
        "yukkuri shiteitte ne": "fantasy_creature",
        "cable knit": "modifier_pattern",
        "prosthetic arm": "anatomy",
        "reverse grip": "holding",
        "spider lily": "objects",
        "breast curtains": "clothing_tops",
        "black leggings": "clothing_bottoms",
        "reverse trap": "gender",
        "ship": "vehicles",
        "male maid": "subject_role",
        "white headdress": "headwear",
        "soap bubbles": "effects",
        "in-franchise crossover": "theme",
        "imminent rape": "sex",
        "facing to the side": "pose",
        "stand (jojo)": "effects",
        "death": "theme",
        "lower body": "composition",
        "puddle": "scene_background",
        "submarine": "vehicles",
        "female butler": "subject_role",
        "blowing bubble gum": "action",
        "implied death": "theme",
        "leg focus": "subject_focus",
        "inverted bob": "hair_style",
        "hairy": "appearance_body",
        "jirai kei": "clothing_2",
        "bleeding": "blood",
        "lying on person": "laying",
        "spoken interrobang": "text",
        "dancer": "subject_role",
        "fog": "weather",
        "tengu-geta": "clothing_footwear",
        "colored pencil (medium)": "artstyle",
        "evolutionary line": "theme",
        "spacesuit": "clothing_2",
        "earth (planet)": "objects",
        "bodypaint": "markings",
        "hagoromo": "clothing_accessories",
        "very hairy": "appearance_body",
        "shaved body": "appearance_body",
        "haze": "weather",
        "paint on body": "effects",
        "star halo": "appearance",
        "fishing rod": "objects",
        "bullet": "weapon",
        "clothed animal": "whole_animal_state",
        "kurokote": "armor",
        "guro": "theme",
        "octopus": "mollusk_animal",
        "talons": "anatomy",
        "wiffle gag": "sexual",
        "song name": "text",
        "au ra": "humanoid_species",
        "rapier": "sword",
        "skates": "clothing_footwear",
        "shikishi": "artstyle",
        "pokephilia": "subject_relationship",
        "constellation": "scene_background",
        "city lights": "lighting",
        "wa maid": "clothing_2",
        "cuts": "appearance_body",
        "character profile": "composition",
        "tokusatsu": "theme",
        "latex": "modifier_material",
        "gaping": "anatomy",
        "shikishi (object)": "objects",
        "corded phone": "objects",
        "japari symbol": "composition",
        "playing with own hair": "action",
        "roman numeral": "text",
        "deviantart username": "artist",
        "yunomi": "objects",
        "pink border": "composition",
        "ovum": "anatomy",
        "combat helmet": "armor",
        "enpera": "hair_style",
        "futa with male": "subject_relationship",
        "pearl (gemstone)": "objects",
        "square 4koma": "comic_layout",
        "counter": "furniture",
        "harem": "subject_relationship",
        "object head": "appearance",
        "male on futa": "subject_relationship",
        "flower head": "appearance",
        "human head": "appearance",
        "swing set": "objects",
        "flaming eye": "appearance_eyes",
        "teasing": "action",
        "stuck": "pose",
        "gauze": "bandage",
        "chandelier": "lighting",
        "mustache stubble": "beard",
        "bow (music)": "objects",
        "world war ii": "time_theme",
        "bird legs": "anatomy",
        "selfcest": "subject_relationship",
        "hadanugi dousa": "kimono",
        "wrestling outfit": "clothing_2",
        "coral": "cnidarian_animal",
        "mixed media": "artstyle",
        "cube": "shapes",
        "creature and personification": "composition",
        "overcast": "weather",
        "real world location": "scene_location",
        "shuriken": "weapon",
        "happy tears": "expression",
        "white snake": "reptile_animal",
        "battery indicator": "composition",
        "chainmail": "armor",
        "flaming eyes": "appearance_eyes",
        "computer keyboard": "objects",
        "digital piano": "objects",
        "battery": "objects",
        "coral reef": "scene_location",
        "cropped head": "cropped",
        "star of david": "shapes",
        "magazine cover": "composition",
        "drawer": "objects",
        "fine art parody": "theme",
        "squirrel": "mammal_animal",
        "dust": "effects",
        "rocket launcher": "weapon",
        "turtle": "reptile_animal",
        "cameo": "composition",
        "walkie-talkie": "objects",
        "curly eyebrows": "appearance_face",
        "zero suit": "character_outfit",
        "frilled cuffs": "clothing_accessories",
        "mesugaki": "subject_role",
        "team rocket": "theme",
        "palms together": "pose",
        "multiple drawing challenge": "composition",
        "jersey": "clothing_tops",
        "millennium cheerleader outfit (blue archive)": "character_outfit",
        "brushing hair": "action",
        "starter pokemon trio": "composition",
        "health bar": "composition",
        "ufo": "vehicles",
        "skyline": "scene_background",
        "year of the rabbit": "time_theme",
        "countdown": "time_theme",
        "if they mated": "theme",
        "wrist guards": "armor",
        "spoken sweatdrop": "text",
        "blue tunic": "clothing_tops",
        "fine art": "artstyle",
        "cameo (jewelry)": "jewelry",
        "field radio": "objects",
        "brushing own hair": "action",
        "window shutter": "objects",
        "sake barrel": "objects",
        "hannya": "clothing_accessories",
        "flying saucer": "vehicles",
        "countdown timer": "composition",
        "countdown illustration": "time_theme",
        "science babies": "theme",
        "gambling": "action",
        "watering": "action",
        "tunic": "clothing_tops",
        "redesign": "alternate",
        "spider": "arachnid_animal",
        "manga (object)": "objects",
        "dinosaur": "prehistoric_animal",
        "power symbol": "shapes",
        "fine fabric emphasis": "see_through_clothing",
        "hyur": "humanoid_species",
        "trick or treat": "text",
        "pixiv id": "artist",
        "kalashnikov rifle": "gun",
        "triforce": "shapes",
        "pet play": "action",
        "purple fire": "fire",
        "tripping": "action",
        "black garter belt": "belt",
        "fake facial hair": "appearance_hair",
        "male playboy bunny": "clothing_2",
        "spiked armlet": "jewelry",
        "bodice": "clothing_tops",
        "year of the tiger": "time_theme",
        "fighter jet": "vehicles",
        "nengajou": "objects",
        "livestream": "action",
        "spanking": "action",
        "prehistoric animal": "prehistoric_animal",
        "see-through clothes": "see_through_clothing",
        "real life": "copyright_series",
        "viewer self-insert": "composition",
        "hume": "humanoid_species",
        "trick-or-treating": "action",
        "power symbol-shaped pupils": "pupils",
        "human dog": "sex",
        "playing tabletop game": "action",
        "party": "theme",
        "slipping": "action",
        "armlet": "jewelry",
        "white garter belt": "belt",
        "imminent spanking": "action",
        "spanking self": "action",
        "aircraft": "vehicles",
        "roasted sweet potato": "food",
        "falling": "action",
        "stream": "scene_location",
        "blue fire": "fire",
        "green fire": "fire",
        "choko (cup)": "objects",
        "ink": "objects",
        "implied yuri": "subject_relationship",
        "blunt tresses": "hair_style",
        "drying": "action",
        "neon lights": "lighting",
        "purple neckerchief": "clothing_accessories_neckwear",
        "overgrown": "scene_background",
        "purple ascot": "clothing_accessories_neckwear",
        "blank speech bubble": "text",
        "solid eyes": "appearance_eyes",
        "multiple condoms": "sexual",
        "white umbrella": "clothing_accessories",
        "front slit": "modifications",
        "broken halo": "appearance",
        "impaled": "action",
        "red cross": "shapes",
        "hand puppet": "objects",
        "green tunic": "clothing_tops",
        "v-shaped eyes": "appearance_eyes",
        "screen": "objects",
        "through wall": "pose",
        "pacifier": "objects",
        "furrification": "appearance_form",
        "wisteria": "objects",
        "camellia": "objects",
        "streamers": "objects",
        "dynamax band": "clothing_accessories",
        "lettuce": "food",
        "chewing": "action",
        "pov across table": "composition",
        "crotch plate": "armor",
        "clawed gauntlets": "armor",
        "smoke trail": "effects",
        "chasing": "action",
        "monkey": "mammal_animal",
        "k-pop": "theme",
        "pie": "food",
        "poke ball symbol": "shapes",
        "spoken object": "text",
        "mace": "weapon",
        "prosthetic leg": "anatomy",
        "dotted line": "shapes",
        "twincest": "subject_relationship",
        "when you see it": "theme",
        "qr code": "text",
        "warship": "vehicles",
        "condom packet strip": "sexual",
        "konohagakure symbol": "shapes",
        "potion": "objects",
        "ink (medium)": "artstyle",
        "implied yaoi": "subject_relationship",
        "blunt sidelocks": "hair_style",
        "wiping": "action",
        "neckerchief": "clothing_accessories_neckwear",
        "ascot": "clothing_accessories_neckwear",
        "blank eyes": "appearance_eyes",
        "wristband": "clothing_accessories",
        "twins": "subject_relationship",
        "poke ball": "objects",
        "youkai (youkai watch)": "fantasy_creature",
        "grand piano": "objects",
        "bud": "objects",
        "intravenous drip": "objects",
        "blue tabard": "outerwear",
        "circle name": "artist",
        "spandex": "modifier_material",
        "open window": "objects",
        "sangvis ferri": "theme",
        "undressing another": "action",
        "bolo tie": "clothing_accessories_neckwear",
        "sword of hisou": "weapon",
        "mimikaki": "objects",
        "chocolate bar": "food",
        "unconscious": "pose",
        "imminent fellatio": "sex",
        "voice actor": "subject_role",
        "bath yukata": "kimono",
        "deer": "mammal_animal",
        "tablecloth": "objects",
        "hollow eyes": "appearance_eyes",
        "whispering": "action",
        "gate": "objects",
        "viera": "humanoid_species",
        "cheering": "action",
        "jimiko": "subject_role",
        "treasure chest": "objects",
        "dark aura": "effects",
        "futa with futa": "sex",
        "concert": "theme",
        "gibson les paul": "objects",
        "used tissue": "objects",
        "painting (action)": "action",
        "blue pajamas": "clothing",
        "venus symbol": "shapes",
        ". .": "appearance_eyes",
        "tennis racket": "objects",
        "wheel": "objects",
        "missile": "weapon",
        "stone wall": "scene_background",
        "hairdressing": "action",
        "group name": "text",
        "stuffed shark": "objects",
        "unworn socks": "socks",
        "snap-fit buckle": "clothing_accessories",
        "caution tape": "objects",
        "stepped on": "action",
        "double w": "pose",
        "striker unit": "objects",
        "cheek press": "pose",
        "traditional youkai": "fantasy_creature",
        "iv stand": "objects",
        "tabard": "outerwear",
        "window": "objects",
        "necktie": "necktie",
        "ear cleaning": "action",
        "cotton swab": "objects",
        "fainted": "pose",
        "yukata": "kimono",
        "no pupils": "appearance_eyes",
        "rabbit girl": "humanoid_species",
        "cheerleader": "subject_role",
        "box": "objects",
        "aura": "effects",
        "futanari": "gender",
        "tissue": "objects",
        "pajamas": "clothing",
        "solid circle eyes": "appearance_eyes",
        "buckle": "clothing_accessories",
        "w": "pose",
        "cheek-to-cheek": "pose",
        "fallen down": "action",
        "broken heart": "shapes",
        "pine tree": "objects",
        "mini-hakkero": "objects",
        "stone floor": "scene_background",
        "party popper": "objects",
        "object through head": "action",
        "spine": "anatomy",
        "m4 carbine": "gun",
        "year of the ox": "time_theme",
        "unworn bag": "objects",
        "wiping tears": "action",
        "holographic interface": "composition",
        "head bump": "appearance_body",
        "tube": "objects",
        "crotch rub": "sex",
        "pearl bracelet": "jewelry",
        "ketchup": "food",
        "delinquent": "subject_role",
        "red border": "composition",
        "setsubun": "holiday_theme",
        "birthmark": "appearance_skin",
        "fake mustache": "appearance_hair",
        "star ornament": "objects",
        "thick mustache": "appearance_body",
        "picnic basket": "objects",
        "pointless condom": "sex",
        "caressing testicles": "sex",
        "sig sauer": "gun",
        "mascot": "uncategorized",
        "dust cloud": "effects",
        "skateboard": "objects",
        "fumo (doll)": "objects",
        "skull mask": "clothing_accessories",
        "veranda": "scene_location",
        "berry": "uncategorized",
        "pavement": "scene_background",
        "ginkgo leaf": "objects",
        "shallow water": "scene_background",
        "syrup": "food",
        "kappougi": "clothing",
        "naginata": "weapon",
        "single strap": "modifications",
        "lyrics": "text",
        "spitting": "action",
        "dolphin": "mammal_animal",
        "cursor": "composition",
        "c:": "expression",
        "box of chocolates": "food",
        "plume": "hat",
        "bagua": "shapes",
        "skeleton": "anatomy",
        "spines": "anatomy",
        "assault rifle": "gun",
        "headbutt": "action",
        "masturbation": "sex",
        "bead bracelet": "jewelry",
        "ornament": "uncategorized",
        "basket": "objects",
        "squeezing testicles": "sex",
        "mascot costume": "character_outfit",
        "mascot head": "hat",
        "chibikemo": "anthropomorphic",
        "yuru-chara": "subject_role",
        "familiar": "subject_role",
        "porch": "scene_location",
        "berry (pokemon)": "food",
        "strap slip": "appearance_body",
        "closed mouth": "expression",
        "split mouth": "expression",
        "hat feather": "hat",
        "ginkgo tree": "objects",
        "skateboarding": "action",
        "computer mouse": "objects",
        "saliva": "fluid",
        "nike (company)": "theme",
        "cactus": "objects",
        "kitchen knife": "weapon",
        "onesie": "clothing_2",
        "tree stump": "objects",
        "drum set": "objects",
        "yellow border": "composition",
        "reins": "objects",
        "phonograph": "objects",
        "gun sling": "objects",
        "novel cover": "composition",
        "cross-laced top": "clothing_tops",
        "crossbow": "weapon",
        "monster energy": "food",
        "laser": "effects",
        "tiered tray": "objects",
        "window (computing)": "composition",
        "boobplate": "armor",
        "single garter strap": "clothing_underwear",
        "wiping face": "action",
        "voyeurism": "sex",
        "lighter": "objects",
        "tent": "objects",
        "brushing teeth": "action",
        "cotton candy": "food",
        "strongman waist": "appearance_body",
        "club (shape)": "shapes",
        "guiding hand": "action",
        "single epaulette": "clothing_accessories",
        "frilled ascot": "clothing_accessories_neckwear",
        "teacher and student": "subject_relationship",
        "visible air": 'effects',
        "split screen": "composition",
        "circle cut": "composition",
        "union jack": "theme",
        "zeon": "theme",
        "lily of the valley": "objects",
        "pokedex number": "text",
        "fireplace": "objects",
        "cucumber": "food",
        "hanging": "pose",
        "loungewear": "clothing_2",
        "friends": "subject_relationship",
        "sheet music": "objects",
        "portrait (object)": "objects",
        "stove": "objects",
        "icing": "food",
        "square neckline": "modifications",
        "you're doing it wrong": "theme",
        "full-length zipper": "modifications",
        "sneakers": "clothing_footwear",
        "cleaver": "weapon",
        "jumpsuit": "clothing_2",
        "kigurumi": 'clothing_2',
        "bridle": "objects",
        "cross-laced clothes": "modifications",
        "energy drink": "food",
        "energy beam": "effects",
        "breastplate": "armor",
        "peeking": "action",
        "wiping sweat": "action",
        "epaulettes": "clothing_accessories",
        "split theme": "theme",
        "column lineup": "composition",
        "flag": "objects",
        "chimney": "objects",
        "suspension": "pose",
        "loose clothes": "modifications",
        "cover page": "composition",
        "portrait": "composition",
        "cake": "food",
        "zipper": "clothing_accessories",
        "center opening": "modifications",
        "succulent plant": "objects",
        "santoku knife": "weapon",
        "cymbals": "objects",
        "turntable": "objects",
        "vinyl record": "objects",
        "weapon strap": "objects",
        "novel illustration": "composition",
        "textless cover page": "composition",
        "crossbow bolt": "weapon",
        "laser sight": "gun",
        "laser pointer": "objects",
        "wiping mouth": "action",
        "wiping blood": "action",
        "camping": "theme",
        "air current": "effects",
        "musical staff": "shapes",
        "snowbell (flower)": "objects",
        "holding tiered tray": "holding",
        "cake stand": "objects",
        "laser pointer projection": "effects",
        "sling (weapon)": "weapon",
        "arm sling": "clothing_accessories",
        "shockwave": "effects",
        "sound wave": "effects",
        "head steam": "effects",
        "hand rest": "action",
        "sunflower field": "scene_location",
        "pointer": "objects",
        "puppet strings": "objects",
        "tanabata": "holiday_theme",
        "diving suit": "clothing_2",
        "boned meat": "food",
        "takoyaki": "food",
        "log": "objects",
        "shards": "objects",
        "flock": "bird_animal",
        "yes-no pillow": "objects",
        "dark halo": "appearance",
        "half mask": "clothing_accessories",
        "cupping hands": "action",
        "tempura": "food",
        "double fox shadow puppet": "action",
        "halberd": "weapon",
        "shimaidon (sex)": "sex",
        "hydrokinesis": "effects",
        "black umbrella": "clothing_accessories",
        "jack-o' challenge": "pose",
        "phallic symbol": "shapes",
        "sweet lolita": "clothing_2",
        "origami": "objects",
        "fireflies": "insect_animal",
        "flower brooch": "jewelry",
        "drill": "objects",
        "robot animal": "objects",
        "hagoita": "objects",
        "condom belt": "sexual",
        "extra mouth": "anatomy",
        "chat log": "composition",
        "role reversal": "theme",
        "gusset": "modifications",
        "hammer and sickle": "shapes",
        "helicopter": "vehicles",
        "trash bag": "objects",
        "coffin": "objects",
        "cheek squash": "action",
        "ramune": "food",
        "dumbbell": "objects",
        "harvin": "humanoid_species",
        "popcorn": "food",
        "autobot": "theme",
        "cleaning": "action",
        "39": "text",
        "crime prevention buzzer": "objects",
        "shinsengumi": "subject_role",
        "screw": "objects",
        "yes": "text",
        "flower in eye": "appearance_eyes",
        "sausage": "food",
        "tarot (medium)": "artstyle",
        "full-package futanari": "gender",
        "side drill": "hair_style",
        "cross pasties": "clothing_underwear",
        "ninja mask": "clothing_accessories",
        "snake hair": "hair_style",
        "millipen (medium)": "artstyle",
        "brown border": "composition",
        "character age": "text",
        "year of the dragon": "holiday_theme",
        "round-bottom flask": "objects",
        "rolling suitcase": "clothing_accessories",
        "tumblr username": "text",
        "mahjong tile": "objects",
        "telekinesis": "effects",
        "height": "text",
        "glowing butterfly": "insect_animal",
        "spiked club": "weapon",
        "dowsing rod": "objects",
        "miku day": "holiday_theme",
        "chest of drawers": "furniture",
        "broken chain": "objects",
        "pikmin (creature)": "fantasy_creature",
        "bendy straw": "objects",
        "vaulting horse": "objects",
        "globe": "objects",
        "crate": "objects",
        "fff threesome": "sex",
        "soda": "food",
        "sunscreen": "objects",
        "spray can": "objects",
        "moon (ornament)": "objects",
        "summer festival": "holiday_theme",
        "before and after": "composition",
        "fortissimo": "text",
        "scissor blade (kill la kill)": "weapon",
        "spear the gungnir": "effects",
        "detective": "subject_role",
        "pasta": "food",
        "runes": "text",
        "confession": "action",
        "cheek bulge": "appearance_face",
        "pinned": "pose",
        "just the tip": "sex",
        "single wrist cuff": "clothing_accessories",
        "clapping": "action",
        "slapping": "action",
        "traffic cone": "objects",
        "hand net": "objects",
        "iphone": "objects",
        "furigana": "text",
        "pornography": "sexual",
        "akeome": "text",
        "torpedo tubes": "weapon",
        "giving up the ghost": "effects",
        "frilled camisole": "clothing_tops",
        "lalafell": "humanoid_species",
        "bunny day": "holiday_theme",
        "three-dimensional maneuver gear": "clothing_accessories",
        "riding pokemon": "action",
        "wheat": "food",
        "holed coin": "objects",
        "multiple heads": "anatomy",
        "blank stare": "expression",
        "cutting board": "objects",
        "cooler": "objects",
        "bookmark": "objects",
        "hospital gown": "clothing_2",
        "round window": "objects",
        "neck tassel": "clothing_accessories_neckwear",
        "canvas (object)": "objects",
        "weight conscious": "appearance_body",
        "clear sky": "scene_background",
        "drying hair": "action",
        "lava": "scene_background",
        "morning glory": "objects",
        "puffy cheeks": "appearance_face",
        "hitting": "action",
        "duster": "objects",
        "paper airplane": "objects",
        "single thigh boot": "clothing_footwear",
        "tanzaku": "objects",
        "electric plug": "objects",
        "stealth sex": "sex",
        "hexagon": "shapes",
        "comforting": "action",
        "ema": "objects",
        "black bandeau": "clothing_tops",
        "pendulum": "objects",
        "tribal": "theme",
        "frottage": "sex",
        "pinwheel": "objects",
        "kouhaku nawa": "objects",
        "washing machine": "objects",
        "skull ornament": "objects",
        "h&k hk416": "gun",
        "champagne": "food",
        "elbows on table": "pose",
        "legs folded": "pose",
        "school briefcase": "clothing_accessories",
        "soda bottle": "objects",
        "noose": "objects",
        "dropping": "action",
        "pouring onto self": "action",
        "daruma doll": "objects",
        "brick floor": "scene_background",
        "sidesaddle": "pose",
        "earth (ornament)": "objects",
        "yarn": "objects",
        "dandelion": "objects",
        "child's drawing": "artstyle",
        "dumpling": "food",
        "torpedo launcher": "weapon",
        "ruler": "objects",
        "heartbeat": "text",
        "ootachi": "sword",
        "through medium": "composition",
        "picnic": "theme",
        "self-harm": "action",
        "prototype design": "theme",
        "crumbs": "food",
        "video game": "theme",
        "sponge": "objects",
        "food stand": "objects",
        "battle rifle": "gun",
        "bamboo steamer": "objects",
        "uvula": "anatomy",
        "playstation controller": "objects",
        "wall clock": "objects",
        "glass shards": "objects",
        "sick": "appearance_body",
        "fake magazine cover": "composition",
        "sundae": "food",
        "masked": "appearance",
        "makizushi": "food",
        "streetwear": "clothing_2",
        "crane (machine)": "objects",
        "cursive": "text",
        "butterfly net": "objects",
        "shikigami": "spirit_undead",
        "jester": "subject_role",
        "easel": "objects",
        "bad end": "theme",
        "hot dog": "food",
        "adapted turret": "gun",
        "hourglass": "objects",
        "musou isshin (genshin impact)": "sword",
        "haniwa (statue)": "objects",
        "noh mask": "clothing_accessories",
        "text messaging": "action",
        "kanabou": "weapon",
        "napkin": "objects",
        "messy": "theme",
        "condensation": "effects",
        "elezen": "humanoid_species",
        "snorkel": "objects",
        "k/da (league of legends)": "theme",
        "vocaloid append": "clothing_2",
        "levitation": "effects",
        "diamond (gemstone)": "objects",
        "black scales": "appearance_skin",
        "wetsuit": "clothing_2",
        "drugs": "objects",
        "pennant": "objects",
        "chaldea logo": "shapes",
        "eggplant": "food",
        "flashback": "theme",
        "super saiyan 1": "appearance",
        "punk": "clothing_2",
        "bishamonten's pagoda": "objects",
        "cheekbones": "appearance_face",
        "hamaya": "objects",
        "climbing": "action",
        "leg hold": "pose",
        "pickaxe": "objects",
        "cracked wall": "scene_background",
        "grimoire": "objects",
        "ice skates": "clothing_footwear",
        "loaded interior": "composition",
        "freediving": "action",
        "slashing": "action",
        "yo-yo": "objects",
        "lattice": "scene_background",
        "stitched arm": "markings",
        "crayon": "objects",
        "moth": "insect_animal",
        "like and retweet": "text",
        "blue bandana": "clothing_accessories",
        "embroidery": "modifications",
        "gills": "anatomy",
        "native american": "theme",
        "m1911": "gun",
        "cutting hair": "action",
        "clown": "subject_role",
        "comparison": "composition",
        "tropical drink": "food",
        "exposed pocket": "modifications",
        "saddle": "objects",
        "hauchiwa": "objects",
        "honey": "food",
        "butter": "food",
        "inkwell": "objects",
        "facebook username": "text",
        "warning sign": "objects",
        "huge moon": "time",
        "sequential": "composition",
        "grocery bag": "objects",
        "shopping": "action",
        "shoulder cannon": "gun",
        "wavy eyes": "appearance_eyes",
        "detached ahoge": "hair_style",
        "fanning self": "action",
        "mat": "objects",
        "screwdriver": "objects",
        "seaweed": "objects",
        "dorsal fin": "anatomy",
        "telescope": "objects",
        "huge eyebrows": "appearance_face",
        "candy wrapper": "objects",
        "watermelon bar": "food",
        "yordle": "humanoid_species",
        "coconut": "food",
        "sand sculpture": "objects",
        "roundel": "shapes",
        "camcorder": "objects",
        "objectification": "theme",
        "white bandeau": "clothing_tops",
        "cd": "objects",
        "hand mirror": "objects",
        "raccoon": "mammal_animal",
        "blue shawl": "clothing_accessories",
        "honda": "theme",
        "narration": "text",
        "saiyan armor": "armor",
        "lyre": "objects",
        "hologram": "effects",
        "spoiler (automobile)": "vehicles",
        "glomp": "action",
        "crane game": "objects",
        "eldritch abomination": "fantasy_creature",
        "black babydoll": "clothing",
        "side-tie peek": "modifications",
        "truth": "theme",
        "wing brooch": "jewelry",
        "hanging plant": "objects",
        "laundry": "theme",
        "chalice": "objects",
        "pump action": "gun",
        "eye of horus": "shapes",
        "hair dryer": "objects",
        "shrimp tempura": "food",
        "wrapped candy": "food",
        "galaxy": "scene_background",
        "wrestling ring": "objects",
        "bass clef": "text",
        "corn": "food",
        "two-tone sports bra": "bra",
        "propeller": "objects",
        "racecar": "vehicles",
        "pursed lips": "expression",
        "open bodysuit": "modifications",
        "portal (object)": "objects",
        "pigeon": "bird_animal",
        "heckler & koch": "theme",
        "riding bicycle": "action",
        "cartoon bone": "objects",
        "glock": "gun",
        "human scabbard": "action",
        "swiss roll": "food",
        "lightsaber": "sword",
        "sorcerer's sutra scroll": "objects",
        "personality switch": "theme",
        "spoken expression": "text",
        "tongs": "objects",
        "bullet hole": "markings",
        "facing up": "pose",
        "multiple legs": "anatomy",
        "okamisty": "clothing_2",
        "rocket": "objects",
        "vore": "sexual",
        "toga": "clothing_2",
        "decepticon": "theme",
        "maid day": "holiday_theme",
        "blue umbrella": "clothing_accessories",
        "family crest": "shapes",
        "merchandise": "objects",
        "pink umbrella": "clothing_accessories",
        "teruterubouzu": "objects",
        "white sarong": "clothing_2",
        "lizard": "reptile_animal",
        "brain": "anatomy",
        "symbolism": "theme",
        "oda uri": "shapes",
        "stone stairs": "scene_background",
        "pixelated": "artstyle",
        "studded bracelet": "jewelry",
        "curled up": "pose",
        "bird mask": "clothing_accessories",
        "upshorts": "sexual",
        "sticky note": "objects",
        "long earlobes": "appearance_face",
        "spaghetti": "food",
        "thermometer": "objects",
        "weibo username": "text",
        "bulletin board": "objects",
        "doily": "objects",
        "bayonet": "weapon",
        "casting spell": "action",
        "star pasties": "clothing_underwear",
        "blood bag": "objects",
        "bad perspective": "artstyle",
        "implied fellatio": "sex",
        "beretta 92": "gun",
        "hedgehog": "mammal_animal",
        "pinstripe suit": "clothing_2",
        "perfume bottle": "objects",
        "peony (flower)": "objects",
        "pushing": "action",
        "taimanin suit": "clothing_2",
        "infinity symbol": "shapes",
        "goat": "mammal_animal",
        "circled 9": "shapes",
        "facing down": "pose",
        "bo staff": "weapon",
        "fuuin no tsue": "weapon",
        "super saiyan 4": "appearance",
        "inline skates": "clothing_footwear",
        "ribbed bodysuit": "clothing_2",
        "post-apocalypse": "theme",
        "uneven twintails": "hair_style",
        "invisible man": "sexual",
        "testicle sucking": "sex",
        "playstation portable": "objects",
        "...?": "text",
        "excalibur morgan (fate)": "sword",
        "implied fingering": "sex",
        "koi": "fish_animal",
        "sprinkles": "food",
        "electrical outlet": "objects",
        "sauna": "scene_background",
        "arm cuffs": "clothing_accessories",
        "blue sarong": "clothing_2",
        "nebula": "scene_background",
        "omikuji": "objects",
        "lord camelot (fate)": "armor",
        "guided penetration": "sex",
        "mochi trail": "food",
        "sarong": "clothing_2",
        "soccer": "theme",
        "wakizashi": "sword",
        "how to": "composition",
        "knife sheath": "weapon",
        "mast": "objects",
        "nib pen (object)": "objects",
        "waiter": "subject_role",
        "seal (animal)": "mammal_animal",
        "storefront": "scene_background",
        "red track suit": "clothing",
        "gift bag": "objects",
        "single boot": "boots",
        "bus": "vehicles",
        "ink tank (splatoon)": "clothing_accessories",
        "king (chess)": "objects",
        "missile pod": "weapon",
        "gem (symbol)": "shapes",
        "paper crane": "objects",
        "spit take": "action",
        "theft": "action",
        "crocodilian": "reptile_animal",
        "ruffling hair": "action",
        "flying paper": "effects",
        "pokemon move": "effects",
        "lute (instrument)": "objects",
        "recorder": "objects",
        "hand over eye": "pose",
        "masochism": "sexual",
        "sparse stubble": "appearance_hair",
        "hammock": "furniture",
        "orange jumpsuit": "clothing_2",
        "odd one out": "composition",
        "rhodes island logo (arknights)": "shapes",
        "grill": "objects",
        "wading pool": "scene_location",
        "watching television": "action",
        "onmyouji": "subject_role",
        "raimon": "theme",
        "humping": "sex",
        "zora": "humanoid_species",
        "diaper": "clothing_underwear",
        "gerudo": "humanoid_species",
        "adidas": "theme",
        "steak": "food",
        "beans": "food",
        "stain": "theme",
        "sugar cube": "food",
        "evangelion (mecha)": "objects",
        "ticket": "objects",
        "seatbelt": "clothing_accessories",
        "upshirt": "sexual",
        "rook (chess)": "objects",
        "misunderstanding": "theme",
        "glaive (polearm)": "weapon",
        "shinai": "sword",
        "kono lolicon domome": "text",
        "black male swimwear": "swimsuit",
        "dragging": "action",
        "mithra (ff11)": "humanoid_species",
        "blowing": "action",
        "horseshoe": "objects",
        "makeup brush": "objects",
        "sailor moon redraw challenge (meme)": "theme",
        "marshmallow": "food",
        "duel disk": "objects",
        "teeth hold": "holding",
        "swim cap": "headwear",
        "sadism": "sexual",
        "thermos": "objects",
        "unworn backpack": "objects",
        "license plate": "objects",
        "peace symbol": "shapes",
        "hanetsuki": "action",
        "bee": "insect_animal",
        "tape measure": "objects",
        "white day": "holiday_theme",
        "glory wall": "sex",
        "grenade launcher": "gun",
        "ladybug": "insect_animal",
        "power suit": "armor",
        "windowsill": "scene_background",
        "gun to head": "action",
        "crowbar": "objects",
        "pastry bag": "objects",
        "queen (chess)": "objects",
        "storm": "weather",
        "torture": "action",
        "height chart": "composition",
        "severed limb": "appearance_body",
        "bunching hair": "action",
        "sheikah": "humanoid_species",
        "karaoke": "action",
        "floating book": "effects",
        "abuse": "action",
        "nib pen (medium)": "artstyle",
        "wallpaper (object)": "scene_background",
        "copy ability": "effects",
        "nissin cup noodle": "food",
        "cobblestone": "scene_background",
        "harp": "objects",
        "backpack": "objects",
        "sand castle": "objects",
        "public use": "sexual",
        "between pectorals": "sexual",
        "motherly": "theme",
        "tweaking own nipple": "sexual",
        "chained wrists": "pose",
        "vertical-striped socks": "socks",
        "bishop (chess)": "objects",
        "nail bat": "weapon",
        "playing": "action",
        "nintendo ds": "objects",
        "aestus estus": "sword",
        "crotch zipper": "modifications",
        "ferret": "mammal_animal",
        "simulated fellatio": "sexual",
        "cracked floor": "scene_background",
        "salad": "food",
        "onion": "food",
        "croissant": "food",
        "shopping cart": "objects",
        "futasub": "sexual",
        "hand grip": "objects",
        "frilled umbrella": "clothing_accessories",
        "pineapple": "food",
        "breaking": "action",
        "trophy": "objects",
        "game boy": "objects",
        "good end": "theme",
        "massage": "action",
        "decapitation": "action",
        "lipgloss": "makeup",
        "hand to head": "pose",
        "dudou": "clothing_underwear",
        "wa lolita": "clothing_2",
        "hole": "objects",
        "radish": "food",
        "cigarette pack": "objects",
        "through screen": "action",
        "chakram": "weapon",
        "character signature": "text",
        "cola": "food",
        "red bandeau": "clothing_tops",
        "gokkun": "sex",
        "nata (tool)": "weapon",
        "koishi day": "holiday_theme",
        "glitter": "effects",
        "materia": "objects",
        "van": "vehicles",
        "broken window": "scene_background",
        "survey corps (emblem)": "shapes",
        "whiskey": "food",
        "elevator": "scene_location",
        "folder": "objects",
        "milky way": "scene_background",
        "starry hair": "appearance_hair",
        "sneezing": "action",
        "math": "theme",
        "hungry": "expression",
        "gunblade": "weapon",
        "melon bread": "food",
        "tantou": "sword",
        "fidgeting": "pose",
        "kinchaku": "clothing_accessories",
        "stopwatch": "objects",
        "stuffed penguin": "objects",
        "bridal lingerie": "clothing_underwear",
        "they had lots of sex afterwards (meme)": "theme",
        "double \\m/": "pose",
        "chrysanthemum": "objects",
        "note": "objects",
        "guard rail": "scene_background",
        "player 2": "color_theme",
        "radiation symbol": "shapes",
        "credits": "text",
        "josou seme": "sexual",
        "double amputee": "missing_bodypart",
        "scylla": "humanoid_species",
        "first aid kit": "objects",
        "legband": "clothing_accessories",
        "drugged": "effects",
        "poke ball theme": "theme",
        "cauldron": "objects",
        "year of the rat": "holiday_theme",
        "scratching head": "action",
        "medieval": "time_theme",
        "protecting": "action",
        "meta": "theme",
        "track and field": "theme",
        "giant male": "appearance_body",
        "giant": "appearance_body",
        "giantess": "appearance_body",
        "mini person": "appearance_body",
        "minigirl": "appearance_body",
        "miniboy": "appearance_body",
        "animalization": "appearance_form",
        "joestar birthmark": "markings",
        "mmm threesome": "sex",
        "clothesline": "objects",
        "magical boy": "subject_role",
        "beetle": "insect_animal",
        "jetpack": "objects",
        "skirt flip": "action",
        "star wand": "objects",
        "sailor senshi": "subject_role",
        "extra faces": "anatomy",
        "multiple torii": "scene_location",
        "jolly roger": "shapes",
        "angora rabbit": "mammal_animal",
        "elephant": "mammal_animal",
        "h&k ump": "gun",
        "prank": "action",
        "broccoli": "food",
        "cork": "objects",
        "combat knife": "weapon",
        "golf club": "objects",
        "jeweled branch of hourai": "objects",
        "oversized limbs": "anatomy",
        "witch (madoka magica)": "fantasy_creature",
        "butterfly brooch": "jewelry",
        "chikan": "sex",
        "soap bottle": "objects",
        "inflatable raft": "vehicles",
        "bullying": "action",
        "webbed hands": "anatomy",
        "net": "objects",
        "red carpet": "scene_background",
        "fist bump": "action",
        "knives between fingers": "holding",
        "soft serve": "food",
        "otter": "mammal_animal",
        "snow rabbit": "objects",
        "body switch": "theme",
        "dragonfly": "insect_animal",
        "shield on back": "pose",
        "frozen": "effects",
        "onbashira": "objects",
        "swastika": "shapes",
        "tamagoyaki": "food",
        "st. gloriana's (emblem)": "shapes",
        "calligraphy": "text",
        "pectoral press": "action",
        "bokken": "sword",
        "out of character": "theme",
        "gymnastics": "action",
        "sewing": "action",
        "dilation tape": "sexual",
        "dogeza": "pose",
        "parka": "coat",
        "stuffed dog": "objects",
        "x3": "emote",
        "jam": "food",
        "sauce": "food",
        "scratching cheek": "action",
        "falchion (fire emblem)": "sword",
        "removing jacket": "action",
        "candlelight": "lighting",
        "star guardian (league of legends)": "character_outfit",
        "cart": "objects",
        "surfing": "action",
        "catchphrase": "text",
        "listening to music": "action",
        "varia suit": "character_outfit",
        "kagami mochi": "holiday_theme",
        "tonfa": "weapon",
        "billboard": "scene_background",
        "invisible": "effects",
        "cabbage": "food",
        "multiple riders": "action",
        "crazy straw": "objects",
        "bicycle basket": "objects",
        "box art": "composition",
        "leaf umbrella": "clothing_accessories",
        "p90": "gun",
        "trigram": "shapes",
        "wide oval eyes": "appearance_eyes",
        "pitcher (container)": "objects",
        "chuunibyou": "theme",
        "laundry basket": "objects",
        "splattershot (splatoon)": "gun",
        "microwave": "objects",
        "emoticon": "text",
        "keep out": "text",
        "marriage proposal": "action",
        "holomyth": "subject_role",
        "karate gi": "clothing_2",
        "firelock": "gun",
        "kotoyoro": "text",
        "clock eyes": "pupils",
        "measuring": "action",
        "vertical foregrip": "gun",
        "lying on water": "pose",
        "handshake": "action",
        "multitasking": "action",
        "model kit": "objects",
        "nyan": "text",
        "pushing away": "action",
        "eel": "fish_animal",
        "raspberry": "food",
        "half-erect": "sexual",
        "rust": "effects",
        "caliburn (fate)": "sword",
        "red star": "shapes",
        "wataboushi": "headwear",
        "pawn (chess)": "objects",
        "glowing hand": "effects",
        "gumroad username": "text",
        "mg42": "gun",
        "compass": "objects",
        "trash": "objects",
        "knight (chess)": "objects",
        "scalpel": "objects",
        "stuffed panda": "objects",
        "squidbeak splatoon": "character_outfit",
        "stained sheets": "sexual",
        "gao": "text",
        "smartphone case": "objects",
        "stuffed winged unicorn": "objects",
        "carapace": "anatomy",
        "themed object": "objects",
        "police car": "vehicles",
        "contrast": "composition",
        "graduation": "theme",
        "dollar sign": "shapes",
        "race bib": "clothing_accessories",
        "cutting": "action",
        "vacuum cleaner": "objects",
        "pilot suit": "clothing",
        "ehoumaki": "food",
        "heart on chest": "markings",
        "magician": "subject_role",
        "digital clock": "objects",
        "sewing needle": "objects",
        "face in pillow": "pose",
        "wafer stick": "food",
        "bathhouse": "scene_location",
        "tooth": "anatomy",
        "floating rock": "objects",
        "drowning": "action",
        "wheelbarrow": "vehicles",
        "nudist": "subject_role",
        "walking on liquid": "action",
        "flying teardrops": "effects",
        "cast": "bandage",
        "waving arms": "action",
        "holographic monitor": "objects",
        "toggles": "clothing_accessories",
        "hanami": "holiday_theme",
        "cello": "objects",
        "chili pepper": "food",
        "coconut tree": "objects",
        "clothes pin": "objects",
        "table humping": "sex",
        "oven": "objects",
        "panzer iv": "vehicles",
        "hook": "weapon",
        "lolidom": "sex",
        "refraction": "effects",
        "disguise": "theme",
        "card parody": "composition",
        "black vs white": "color_theme",
        "tambourine": "objects",
        "congratulations": "text",
        "paint can": "objects",
        "piano keys": "objects",
        "nintendo 3ds": "objects",
        "psychic": "subject_role",
        "shampoo bottle": "objects",
        "wood": "modifier_material",
        "don't say \"lazy\"": "character_outfit",
        "digital dissolve": "effects",
        "grimoire of alice": "objects",
        "weights": "objects",
        "hieroglyphics": "text",
        "tying": "action",
        "cute & girly (idolmaster)": "character_outfit",
        "cupboard": "furniture",
        "travel attendant": "subject_role",
        "virgin killer outfit": "clothing_2",
        "jug (bottle)": "objects",
        "battleship": "vehicles",
        "masu": "objects",
        "one-piece thong": "one_piece",
        "remembering": "theme",
        "bralines": "modifications",
        "m16": "gun",
        "mtu virus": "artstyle",
        "suspenders slip": "modifications",
        "chocolate making": "action",
        "elvaan": "humanoid_species",
        "flippers": "anatomy",
        "ballpoint pen (medium)": "artstyle",
        "fur cuffs": "clothing_accessories",
        "bipod": "gun",
        "dream soul": "effects",
        "tengu mask": "clothing_accessories",
        "z-ring": "jewelry",
        "wind turbine": "objects",
        "sexual coaching": "sex",
        "orca": "mammal_animal",
        "fading": "effects",
        "color trace": "artstyle",
        "flailing": "action",
        "mundane utility": "theme",
        "whip marks": "markings",
        "credits page": "comic_layout",
        "sukusuku hakutaku": "fantasy_creature",
        "kanshou & bakuya (fate)": "sword",
        "casing ejection": "action",
        "throat microphone": "clothing_accessories",
        "blob": "fantasy_creature",
        "cyrillic": "text",
        "gesugao": "expression",
        "musket": "gun",
        "tape on nipples": "sexual",
        "print sarong": "clothing_2",
        "groceries": "food",
        "translucent": "effects",
        "telstar": "objects",
        "lane line": "objects",
        "unworn goggles": "eyewear",
        "canteen": "objects",
        "diving": "action",
        "walker (robot)": "objects",
        "paizuri invitation": "sex",
        "nanodesu (phrase)": "text",
        "variable fighter": "vehicles",
        "shamoji": "objects",
        "washing hair": "action",
        "heart lock (kantai collection)": "jewelry",
        "lance of longinus (evangelion)": "weapon",
        "ainu": "theme",
        "rhine lab logo": "shapes",
        "igote": "clothing_accessories",
        "kickboard": "objects",
        "twintails day": "holiday_theme",
        "biwa lute": "objects",
        "wakamezake": "sex",
        "popsicle stick": "objects",
        "paralyzer": "gun",
        "kadomatsu": "holiday_theme",
        "yumi (bow)": "weapon",
        "bishamonten's spear": "weapon",
        "lifebuoy ornament": "clothing_accessories",
        "kyuudou": "action",
        "eye black": "makeup",
        "military operator": "subject_role",
        "orange goggles": "eyewear",
        "limiter (tsukumo sana)": "hair_ornament",
        "senbei": "food",
        "too literal": "theme",
        "soy sauce": "food",
        "saint quartz (fate)": "objects",
        "golden arms": "anatomy",
        "drum magazine": "gun",
        "training corps (emblem)": "shapes",
        "originium arts (arknights)": "effects",
        "washing": "action",
        "turret": "weapon",
        "print mug": "objects",
        "feet on chair": "pose",
        "package": "objects",
        "year of the dog": "holiday_theme",
        "shoujo kitou-chuu": "text",
        "saury": "fish_animal",
        "year of the pig": "holiday_theme",
        "kittysuit": "clothing_2",
        "team skull": "subject_role",
        "watercolor pencil (medium)": "artstyle",
        "ooarai (emblem)": "shapes",
        "wardrobe error": "modifications",
        "calligraphy brush (medium)": "artstyle",
        "hand over face": "pose",
        "claw foot bathtub": "objects",
        "meka (overwatch)": "objects",
        "shindan maker": "theme",
        "singlet": "clothing_2",
        "bc freedom (emblem)": "shapes",
        "mami mogu mogu": "theme",
        "crescent rose": "weapon",
        "year of the rooster": "holiday_theme",
        "bokura wa ima no naka de": "character_outfit",
        "pastel (medium)": "artstyle",
        "hand gesture": "pose",
        "homu": "text",
        "teamwork": "action",
        "container": "objects",
        "speaking tube headset": "character_outfit",
        "stakes of purgatory": "subject_role",
        "super soaker": "gun",
        "craft essence (fate)": "composition",
        "hoop": "shapes",
        "kerchief": "clothing_accessories",
        "debt": "theme",
        "phoenix crown": "headwear",
        "ad": "theme",
        "band": "clothing_accessories",
        "bilingual": "text",
        "black blindfold": "eyewear",
        "black wristband": "clothing_accessories",
        "bolt": "objects",
        "breast milk": "fluid",
        "breast poke": "action",
        "carrying bag": "holding",
        "carton": "objects",
        "coffee cup": "objects",
        "daisy": "objects",
        "dialogue box": "text",
        "digital media player": "objects",
        "disembodied limb": "anatomy",
        "doughnut": "food",
        "fairy (sao)": "humanoid_species",
        "gym": "scene_location",
        "habit": "clothing",
        "headlight": "objects",
        "jet": "vehicles",
        "lace-trimmed legwear": "clothing_bottoms",
        "light brown hair": "appearance_hair",
        "mechanical parts": "objects",
        "meme attire": "character_outfit",
        "mouse": "uncategorized",
        "multicolored legwear": "clothing_bottoms",
        "nail": "anatomy",
        "octarian": "species",
        "plugsuit": "character_outfit",
        "polka dot legwear": "clothing_bottoms",
        "red curtains": "objects",
        "ribbed legwear": "clothing_bottoms",
        "skirt hold": "holding",
        "tall": "appearance",
        "tire": "objects",
        "topless": "appearance_body",
        "walther": "gun",
        "white towel": "objects",
        "white wristband": "clothing_accessories",
        "donut": "food",
        "mechabare": "anatomy",
        "plugsuit (evangelion)": "character_outfit",
        "ankle ribbon": "ribbon",
        "aqua ribbon": "ribbon",
        "arm ribbon": "ribbon",
        "black ribbon": "ribbon",
        "blue ribbon": "ribbon",
        "brown ribbon": "ribbon",
        "ear ribbon": "ribbon",
        "footwear ribbon": "ribbon",
        "frilled ribbon": "ribbon",
        "green ribbon": "ribbon",
        "grey ribbon": "ribbon",
        "hair ribbon": "ribbon",
        "hat ribbon": "ribbon",
        "horn ribbon": "ribbon",
        "leg ribbon": "ribbon",
        "long ribbon": "ribbon",
        "naked ribbon": "appearance_body",
        "neck ribbon": "ribbon",
        "orange ribbon": "ribbon",
        "pink ribbon": "ribbon",
        "plaid ribbon": "ribbon",
        "polka dot ribbon": "ribbon",
        "purple ribbon": "ribbon",
        "red ribbon": "ribbon",
        "ribbon": "ribbon",
        "ribbon bondage": "pose",
        "ribbon braid": "braid",
        "ribbon choker": "choker",
        "ribbon in mouth": "holding",
        "ribbon trim": "ribbon",
        "ribbon-trimmed clothes": "clothing_2",
        "ribbon-trimmed collar": "collar",
        "ribbon-trimmed dress": "clothing_dresses",
        "ribbon-trimmed headwear": "headwear",
        "ribbon-trimmed legwear": "clothing_bottoms",
        "ribbon-trimmed sleeves": "sleeves_2",
        "sleeve ribbon": "ribbon",
        "striped ribbon": "ribbon",
        "tail ribbon": "ribbon",
        "thigh ribbon": "ribbon",
        "tress ribbon": "ribbon",
        "two-tone ribbon": "ribbon",
        "undone neck ribbon": "ribbon",
        "white ribbon": "ribbon",
        "wrist ribbon": "ribbon",
        "yellow ribbon": "ribbon",
        "ribbon-trimmed socks": "socks",
        "ribbon-trimmed thighhighs": "thighhighs",
        "hair ornament": "hair_ornament",
        "hair bow": "hair_ornament",
        "hair tie in mouth": "holding",
        "hairclip": "hair_ornament",
        "hairpin": "hair_ornament",
        "sphere hair ornament": "hair_ornament",
        "gloves": "gloves",
        "adjusting gloves": "adjusting",
        "baseball mitt": "gloves",
        "bridal gauntlets": "gloves",
        "cat paws": "appearance_body",
        "glove bow": "bow",
        "gloved handjob": "sex",
        "hand wraps": "wrap",
        "mittens": "mittens",
        "no gloves": "missing_clothing",
        "yugake": "gloves",
        "biting glove": "biting",
        "bondage mittens": "clothing_accessories",
        "finger cots": "gloves",
        "glove cutout": "cutout",
        "glove in mouth": "holding",
        "glove pull": "clothes_pull",
        "holding gloves": "holding",
        "putting on gloves": "action",
        "spiked gauntlets": "armor",
        "shoes": "clothing_footwear",
        "boots": "boots",
        "green socks": "socks",
        "purple socks": "socks",
        "shoelaces": "clothing_accessories",
        "footwear bow": "bow",
        "slippers": "clothing_footwear",
        "high tops": "clothing_footwear",
        "holding footwear": "holding",
        "shoe dangle": "pose",
        "no shoes": "missing_clothing",
        "work boots": "boots",
        "adjusting footwear": "adjusting",
        "holding boots": "holding",
        "putting on footwear": "action",
        "removing shoes": "action",
        "open-toe boots": "boots",
        "hat": "hat",
        "bowl hat": "on_head",
        "hard hat": "headwear",
        "backwards hat": "headwear",
        "hat over one eye": "on_head",
        "unworn hat": "headwear",
        "baseball cap": "hat",
        "kepi": "hat",
        "pith helmet": "headwear",
        "adjusting headwear": "adjusting",
        "hat tip": "action",
        "aqua hat": "hat",
        "newsboy cap": "hat",
        "fascinator": "headwear",
        "holding unworn hat": "holding",
        "missing headwear": "missing_clothing",
        "hat loss": "action",
        "putting on headwear": "action",
        "chinstrap": "clothing_accessories",
        "tail": "tail",
        "anal tail": "sexual",
        "quad tails": "hair_style",
        "tri tails": "hair_style",
        "tail around own leg": "wrap",
        "tail raised": "pose",
        "tail bow": "bow",
        "tail piercing": "piercing",
        "tail ring": "ring",
        "holding own tail": "holding",
        "holding with tail": "holding",
        "tail grab": "grabbing",
        "tail wagging": "action",
        "tail between legs": "pose",
        "tail wrap": "wrap",
        "missing tail": "missing_bodypart",
        "aqua tail": "tail",
        "two-tone tail": "tail",
        "holding another's tail": "holding",
        "biting another's tail": "biting",
        "biting own tail": "biting",
        "tail pull": "pulling",
        "tail stand": "pose",
        "heart tail duo": "pose",
        "intertwined tails": "wrap",
        "convenient tail": "censor",
        "extra tails": "tail",
        "animal ears": "animal_ears",
        "fake animal ears": "ears",
        "extra ears": "ears",
        "notched ear": "ears",
        "animal ear piercing": "piercing",
        "animal ear hairband": "hairband",
        "animal ear headphones": "headphones",
        "animal ear headwear": "headwear",
        "ear ornament": "clothing_accessories",
        "ear bow": "bow",
        "ear wiggle": "action",
        "licking ear": "licking",
        "grabbing another's ear": "grabbing",
        "covering own ears": "covering",
        "colored inner animal ears": "animal_ears",
        "panther ears": "animal_ears",
        "cat ear hairband": "hairband",
        "animal ear hood": "headwear",
        "drawn ears": "composition",
        "no animal ears": "missing_bodypart",
        "multiple animal ears": "ears",
        "alternate animal ears": "alternate",
        "alternate ears": "alternate",
        "biting ear": "biting",
        "pulling own ear": "pulling",
        "<o> <o>": "appearance_eyes",
        "<|> <|>": "appearance_eyes",
        "= =": "appearance_eyes",
        "> <": "appearance_eyes",
        "> o": "appearance_eyes",
        "assertive female": "subject_role",
        "crazy eyes": "appearance_eyes",
        "heavy breathing": "action",
        "raised eyebrow": "appearance_face",
        "raised eyebrows": "appearance_face",
        "smiley face": "text",
        "stitched mouth": "appearance_face",
        "turn pale": "appearance_skin",
        "wavy mouth": "appearance_face",
        "color drain": "effects",
        "multiple expressions": "composition",
        "stifled laugh": "action",
        "tehepero": "pose",
        "x mouth": "appearance_face",
        "akanbe": "expression",
        "aqua eyes": "appearance_eyes",
        "artificial eye": "appearance_eyes",
        "bags under eyes": "appearance_eyes",
        "black eyes": "appearance_eyes",
        "blind": "appearance_eyes",
        "bloodshot eyes": "sclera",
        "blue eyes": "appearance_eyes",
        "brown eyes": "appearance_eyes",
        "bulging eyes": "appearance_eyes",
        "button eyes": "appearance_eyes",
        "cephalopod eyes": "pupils",
        "dashed eyes": "appearance_eyes",
        "empty eyes": "appearance_eyes",
        "extra eyes": "appearance_eyes",
        "eye reflection": "appearance_eyes",
        "eye trail": "effects",
        "eyes visible through hair": "appearance_eyes",
        "glowing eye": "effects",
        "glowing eyes": "effects",
        "gradient eyes": "appearance_eyes",
        "green eyes": "appearance_eyes",
        "grey eyes": "appearance_eyes",
        "heart-shaped eyes": "appearance_eyes",
        "heterochromia": "appearance_eyes",
        "light blue eyes": "appearance_eyes",
        "multicolored eyes": "appearance_eyes",
        "narrowed eyes": "appearance_eyes",
        "one-eyed": "appearance_eyes",
        "orange eyes": "appearance_eyes",
        "pink eyes": "appearance_eyes",
        "purple eyes": "appearance_eyes",
        "red eyes": "appearance_eyes",
        "ringed eyes": "pupils",
        "shading eyes": "covering",
        "sideways glance": "looking",
        "sparkling eyes": "appearance_eyes",
        "squinting": "appearance_eyes",
        "third eye": "appearance_eyes",
        "two-tone eyes": "appearance_eyes",
        "unusually open eyes": "alternate",
        "white eyes": "appearance_eyes",
        "x x": "appearance_eyes",
        "yellow eyes": "appearance_eyes",
        "very big eyes": "appearance_eyes",
        "rainbow eyes": "appearance_eyes",
        "mismatched irises": "appearance_eyes",
        "pac-man eyes": "appearance_eyes",
        "squiggle eyes": "pupils",
        "aqua pupils": "pupils",
        "brown pupils": "pupils",
        "green pupils": "pupils",
        "grey pupils": "pupils",
        "orange pupils": "pupils",
        "dilated pupils": "pupils",
        "extra pupils": "pupils",
        "crosshair pupils": "pupils",
        "orange sclera": "sclera",
        "aegyo sal": "appearance_eyes",
        "electric eyes": "effects",
        "compound eyes": "appearance_eyes",
        "lens eye": "appearance_eyes",
        "pixel eyes": "appearance_eyes",
        "eye pop": "appearance_eyes",
        "spiral-only eyes": "appearance_eyes",
        "text in eyes": "text",
        "missing eye": "missing_bodypart",
        "3 3": "appearance_eyes",
        "6 9": "appearance_eyes",
        "fake eyelashes": "makeup",
        "glass eye": "appearance_eyes",
        "single mechanical eye": "appearance_eyes",
        "asymmetrical eyes": "appearance_eyes",
        "partially blind": "appearance_eyes",
        "cross-eyed": "appearance_eyes",
        "eye beam": "effects",
        "eye poke": "action",
        "googly eyes": "objects",
        "lazy eye": "appearance_eyes",
        "pleading eyes": "expression",
        "wall-eyed": "appearance_eyes",
        "animal nose": "appearance_face",
        "black lips": "appearance_face",
        "blue lips": "appearance_face",
        "brown lips": "appearance_face",
        "chestnut mouth": "appearance_face",
        "clenched teeth": "appearance_face",
        "cosmetics": "objects",
        "dot mouth": "appearance_face",
        "dot nose": "appearance_face",
        "doyagao": "expression",
        "expression chart": "composition",
        "furrowed brow": "appearance_face",
        "green lips": "appearance_face",
        "lips": "appearance_face",
        "long nose": "appearance_face",
        "mismatched eyebrows": "appearance_face",
        "mouth drool": "appearance_face",
        "no nose": "missing_bodypart",
        "nose": "appearance_face",
        "nosebleed": "blood",
        "o3o": "expression",
        "parted lips": "appearance_face",
        "pink lips": "appearance_face",
        "pointy nose": "appearance_face",
        "purple lips": "appearance_face",
        "rectangular mouth": "appearance_face",
        "red lips": "appearance_face",
        "red nose": "appearance_face",
        "runny nose": "appearance_face",
        "saliva trail": "fluid",
        "shaded face": "effects",
        "sharp teeth": "appearance_face",
        "sideways mouth": "appearance_face",
        "snout": "appearance_face",
        "torogao": "expression",
        "triangle mouth": "appearance_face",
        "troll face": "expression",
        "v-shaped eyebrows": "appearance_face",
        "whiskers": "appearance_fur",
        "aqua lips": "appearance_face",
        "grey lips": "appearance_face",
        "orange lips": "appearance_face",
        "yellow lips": "appearance_face",
        "white lips": "appearance_face",
        "shiny lips": "appearance_face",
        "puffy lips": "appearance_face",
        "dry lips": "appearance_face",
        "lower lip only": "appearance_face",
        "aquiline nose": "appearance_face",
        "large nose": "appearance_face",
        "clown nose": "clothing_accessories",
        "pink nose": "appearance_face",
        "excessive nosebleed": "blood",
        "partially shaded face": "effects",
        "eyes in shadow": "effects",
        "diamond mouth": "appearance_face",
        "glowing mouth": "effects",
        "heart-shaped mouth": "appearance_face",
        "hollow mouth": "appearance_face",
        "text in mouth": "text",
        "mob face": "appearance_face",
        "mouth focus": "subject_focus",
        "vertical mouth": "appearance_face",
        "sneer": "expression",
        "kubrick stare": "expression",
        "face in shadow": "effects",
        "eyed silhouette": "composition",
        "wings": "wings",
        "winged helmet": "armor",
        "wing ornament": "clothing_accessories",
        "spread wings": "pose",
        "hair wings": "hair_style",
        "alternate wings": "alternate",
        "missing wings": "missing_bodypart",
        "wing piercing": "piercing",
        "drawn wings": "composition",
        "wing hug": "pose",
        "wing censor": "censor",
        "oversized wings": "wings",
        "moth wings": "wings",
        "ankle wings": "wings",
        "leg wings": "wings",
        "high-visibility clothing": "clothing",
        "hand down pants": "uncategorized",
        "chaps": "clothing_bottoms",
        "pant suit": "clothing_2",
        "torn jeans": "pants",
        "downpants": "camera_angle",
        "pants lift": "adjusting",
        "see-through pants": "see_through_clothing",
        "dark blue shorts": "shorts",
        "legwear under shorts": "clothing_bottoms",
        "short shorts": "shorts",
        "shorts around one leg": "clothes_pull",
        "basketball shorts": "shorts",
        "shorts aside": "clothes_pull",
        "shorts tan": "appearance_skin",
        "hoodie hiding shorts": "clothing_2",
        "see-through shorts": "see_through_clothing",
        "panties": "panties",
        "aqua panties": "panties",
        "lowleg panties": "panties",
        "panty straps": "panties",
        "panties aside": "clothes_pull",
        "panties around one leg": "clothes_pull",
        "panties removed": "uncategorized",
        "hand down panties": "uncategorized",
        "hand in panties": "sex",
        "thong": "clothing_underwear",
        "thong panties": "panties",
        "boyshort panties": "panties",
        "pantylines": "panties",
        "panties visible through clothes": "see_through_clothing",
        "see-through panties": "see_through_clothing",
        "bra": "bra",
        "sports bra": "bra",
        "fundoshi": "clothing_2",
        "lingerie": "clothing_underwear",
        "cat lingerie": "clothing_underwear",
        "briefs": "clothing_underwear",
        "jockstrap": "clothing_underwear",
        "male underwear": "clothing_underwear",
        "organic bra": "appearance_body",
        "claw bra": "appearance_body",
        "bralines": "bra",
        "bra visible through clothes": "see_through_clothing",
        "see-through bra": "see_through_clothing",
        "polka dot swimsuit": "swimsuit",
        "beltbra": "uncategorized",
    }
    approved_name_redirects = {
        name: item["canonical"]
        for item in load_reviewed_tag_identity_resolutions(IDENTITY_RESOLUTIONS)
        if item["decision"] == "merge_approved"
        for name in item["tags"]
        if name != item["canonical"]
    }
    for name, category in expected_categories.items():
        normalized_name = normalize_tag(name)
        resolved_name = approved_name_redirects.get(normalized_name, normalized_name)
        record = by_name.get(resolved_name) or historical_by_name[resolved_name]
        if resolved_name not in by_name:
            assert str(record["id"]) in effective.removed_tag_ids
        if normalized_name not in approved_name_redirects:
            assert record["category"] == category
        assert record["notes"] not in PLACEHOLDER_NOTES
        assert any(
            item.get("source") == "CollectiGen reviewed Tag semantic audit"
            for item in record.get("provenance", ())
        )

    assert "eye contact" in by_name["facing viewer"]["notes"]
    assert "identity/source evidence" in by_name["crossover"]["notes"]
    assert "character/outfit context" in by_name["casual"]["notes"]
    assert by_name["mirror selfie"]["id"] == "mirror_selfie"
    assert by_name["conductor baton"]["aliases"] == ["指揮棒", "指挥棒", "タクト"]
    assert by_name["gyaruo"]["aliases"] == ["ギャル男"]
    assert by_name["toned female"]["id"] == "toned_female"
    assert by_name["foursome"]["aliases"] == ["4P"]
    assert by_name["watercolor effect"]["id"] == "watercolor_effect"
    assert "short pants" in {
        normalize_tag(value) for value in by_name["shorts"]["aliases"]
    }
    assert "jorts" in {
        normalize_tag(value) for value in by_name["denim shorts"]["aliases"]
    }
    assert {"biker shorts", "spandex shorts", "spats"}.issubset({
        normalize_tag(value) for value in by_name["bike shorts"]["aliases"]
    })
    assert {"booty shorts", "hot pants", "hotpants", "minishorts"}.issubset({
        normalize_tag(value) for value in by_name["short shorts"]["aliases"]
    })
    assert "pantsu" in {
        normalize_tag(value) for value in by_name["panties"]["aliases"]
    }
    assert "bear print panties" in {
        normalize_tag(value) for value in by_name["bear panties"]["aliases"]
    }
    assert "strawberry print panties" in {
        normalize_tag(value) for value in by_name["strawberry panties"]["aliases"]
    }
    assert "rabbit panties" in {
        normalize_tag(value) for value in by_name["rabbit print panties"]["aliases"]
    }
    assert by_name["pretz"]["id"] == "pretz"
    assert by_name["blindfold mask"]["id"] == "blindfold_mask"
    assert by_name["photo (medium)"]["id"] == "photo_medium"
    assert by_name["crew neck"]["id"] == "crew_neck"
    assert by_name["toad (animal)"]["id"] == "toad_animal"
    assert by_name["toad (animal)"]["aliases"] == [
        "ヒキガエル", "ガマガエル", "蝦蟇", "蟾蜍", "蛤蟆", "癞蛤蟆",
    ]
    assert by_name["squash"].get("aliases", []) == []
    assert by_name["drawing (action)"]["id"] == "drawing_action"
    assert by_name["fireman's carry"]["id"] == "firemans_carry"
    assert by_name["flat screen tv"]["id"] == "flat_screen_tv"
    assert by_name["aqua robe"]["id"] == "aqua_robe"
    assert by_name["transmission tower"]["aliases"] == ["electricity pylon"]
    assert by_name["chopper (motorcycle)"]["id"] == "chopper_motorcycle"
    assert by_name["alternate shiny pokemon"]["id"] == "alternate_shiny_pokemon"
    assert by_name["single mechanical hand"]["id"] == "single_mechanical_hand"
    assert by_name["screenshot inset"]["id"] == "screenshot_inset"
    assert by_name["husband and husband"]["id"] == "husband_and_husband"
    assert by_name["white corset"]["id"] == "white_corset"
    assert by_name["shiromuku"]["id"] == "shiromuku"
    assert by_name["cross patty"]["id"] == "cross_patty"
    assert by_name["cross patty"]["aliases"] == ["cross pattée"]
    assert by_name["armored vehicle"]["id"] == "armored_vehicle"
    assert by_name["arm out of sleeve"]["id"] == "arm_out_of_sleeve"
    assert by_name["denim overalls"]["id"] == "denim_overalls"
    assert by_name["slime boy"]["id"] == "slime_boy"
    assert by_name["price tag"]["id"] == "price_tag"
    assert by_name["white spider lily"]["id"] == "white_spider_lily"
    assert by_name["aqua leggings"]["id"] == "aqua_leggings"
    assert by_name["o-ring legwear"]["id"] == "o_ring_legwear"
    assert by_name["clover (flower)"]["id"] == "clover_flower"
    assert by_name["pentagon (shape)"]["id"] == "pentagon_shape"
    assert by_name["implied death"]["id"] == "implied_death"
    assert by_name["very hairy"]["id"] == "very_hairy"
    assert by_name["shaved body"]["id"] == "shaved_body"
    assert by_name["haze"]["id"] == "haze"
    assert by_name["paint on body"]["id"] == "paint_on_body"
    assert by_name["shikishi (object)"]["id"] == "shikishi_object"
    assert by_name["playing with hair"]["id"] == "playing_with_hair"
    assert by_name["playing with another's hair"]["id"] == "playing_with_another's_hair"
    assert by_name["twirling hair"]["id"] == "twirling_hair"
    assert by_name["tucking hair"]["id"] == "tucking_hair"
    assert by_name["male on futa"]["id"] == "male_on_futa"
    assert by_name["flower head"]["id"] == "flower_head"
    assert by_name["human head"]["id"] == "human_head"
    assert by_name["swing set"]["id"] == "swing_set"
    assert by_name["prehistoric animal"]["id"] == "prehistoric_animal"
    assert by_name["see-through clothes"]["id"] == "see-through_clothes"
    assert by_name["real life"]["id"] == "real_life"
    assert by_name["viewer self-insert"]["id"] == "viewer_self-insert"
    assert by_name["power symbol-shaped pupils"]["id"] == "power_symbol-shaped_pupils"
    assert by_name["playing tabletop game"]["id"] == "playing_tabletop_game"
    assert by_name["imminent spanking"]["id"] == "imminent_spanking"
    assert by_name["spanking self"]["id"] == "spanking_self"
    assert by_name["blunt sidelocks"]["id"] == "blunt_sidelocks"
    assert by_name["wiping"]["id"] == "wiping"
    assert by_name["iv stand"]["id"] == "iv_stand"
    assert by_name["ear cleaning"]["id"] == "ear_cleaning"
    assert by_name["cotton swab"]["id"] == "cotton_swab"
    assert by_name["fainted"]["id"] == "fainted"
    assert by_name["bagua"]["id"] == "bagua"
    assert by_name["spines"]["id"] == "spines"
    assert by_name["headbutt"]["id"] == "headbutt"
    assert by_name["squeezing testicles"]["id"] == "squeezing_testicles"
    assert by_name["ginkgo tree"]["id"] == "ginkgo_tree"
    assert by_name["skateboarding"]["id"] == "skateboarding"
    assert by_name["computer mouse"]["id"] == "computer_mouse"
    assert by_name["mascot costume"]["id"] == "mascot_costume"
    assert by_name["mascot head"]["id"] == "mascot_head"
    assert by_name["chibikemo"]["id"] == "chibikemo"
    assert by_name["yuru-chara"]["id"] == "yuru_chara"
    assert by_name["familiar"]["id"] == "familiar"
    assert by_name["donut"]["id"] == "donut"
    assert by_name["mechabare"]["id"] == "mechabare"
    assert by_name["plugsuit (evangelion)"]["id"] == "plugsuit_evangelion"
    assert by_name["ribbon-trimmed socks"]["id"] == "ribbon_trimmed_socks"
    assert by_name["ribbon-trimmed thighhighs"]["id"] == "ribbon_trimmed_thighhighs"
    assert by_name["sphere hair ornament"]["id"] == "sphere_hair_ornament"
    assert by_name["archery shooting glove"]["id"] == "archery_shooting_glove"
    assert by_name["artist glove"]["id"] == "artist_glove"
    assert by_name["bondage mittens"]["id"] == "bondage_mittens"
    assert by_name["finger cots"]["id"] == "finger_cots"
    assert by_name["spiked gauntlets"]["id"] == "spiked_gauntlets"
    assert by_name["work boots"]["id"] == "work_boots"
    assert by_name["cross-laced sandals"]["id"] == "cross-laced_sandals"
    assert by_name["kiltie loafers"]["id"] == "kiltie_loafers"
    assert by_name["open-toe boots"]["id"] == "open-toe_boots"
    assert by_name["winged shoes"]["id"] == "winged_shoes"
    assert by_name["adjusting footwear"]["id"] == "adjusting_footwear"
    assert by_name["holding boots"]["id"] == "holding_boots"
    assert by_name["putting on footwear"]["id"] == "putting_on_footwear"
    assert by_name["shoe loss"]["id"] == "shoe_loss"
    assert by_name["unworn slippers"]["id"] == "unworn_slippers"
    assert by_name["aqua hat"]["id"] == "aqua_hat"
    assert by_name["boater hat"]["id"] == "boater_hat"
    assert by_name["newsboy cap"]["id"] == "newsboy_cap"
    assert by_name["fascinator"]["id"] == "fascinator"
    assert by_name["mortarboard"]["id"] == "mortarboard"
    assert by_name["holding unworn hat"]["id"] == "holding_unworn_hat"
    assert by_name["missing headwear"]["id"] == "missing_headwear"
    assert by_name["hat loss"]["id"] == "hat_loss"
    assert by_name["hat over eyes"]["id"] == "hat_over_eyes"
    assert by_name["chinstrap"]["id"] == "chinstrap"
    assert by_name["skull hat ornament"]["id"] == "skull_hat_ornament"
    assert by_name["eggshell hat"]["id"] == "eggshell_hat"
    assert by_name["missing tail"]["id"] == "missing_tail"
    assert by_name["aqua tail"]["id"] == "aqua_tail"
    assert by_name["two-tone tail"]["id"] == "two_tone_tail"
    assert by_name["snake head tail"]["id"] == "snake_head_tail"
    assert by_name["fiery tail"]["id"] == "fiery_tail"
    assert by_name["red panda tail"]["id"] == "red_panda_tail"
    assert by_name["partially feathered tail"]["id"] == "partially_feathered_tail"
    assert by_name["holding another's tail"]["id"] == "holding_anothers_tail"
    assert by_name["biting another's tail"]["id"] == "biting_anothers_tail"
    assert by_name["tail pull"]["id"] == "tail_pull"
    assert by_name["heart tail duo"]["id"] == "heart_tail_duo"
    assert by_name["intertwined tails"]["id"] == "intertwined_tails"
    assert by_name["convenient tail"]["id"] == "convenient_tail"
    assert by_name["extra tails"]["id"] == "extra_tails"
    assert by_name["long tail"]["notes"] not in PLACEHOLDER_NOTES
    assert by_name["hedgehog tail"]["notes"] not in PLACEHOLDER_NOTES
    assert "animal tail" not in by_name
    assert by_name["oversized wings"]["id"] == "oversized_wings"
    assert by_name["missing wings"]["id"] == "missing_wings"
    assert by_name["wing piercing"]["id"] == "wing_piercing"
    assert by_name["drawn wings"]["id"] == "drawn_wings"
    assert by_name["moth wings"]["id"] == "moth_wings"
    assert by_name["dragonfly wings"]["id"] == "dragonfly_wings"
    assert by_name["bee wings"]["id"] == "bee_wings"
    assert by_name["wing hug"]["id"] == "wing_hug"
    assert by_name["wing censor"]["id"] == "wing_censor"
    assert by_name["large wings"]["notes"] not in PLACEHOLDER_NOTES
    assert by_name["large wings"]["category"] == "wings"
    assert by_name["colored inner animal ears"]["id"] == "colored_inner_animal_ears"
    assert by_name["panther ears"]["id"] == "panther_ears"
    assert by_name["cat ear hairband"]["id"] == "cat_ear_hairband"
    assert by_name["animal ear hood"]["id"] == "animal_ear_hood"
    assert by_name["drawn ears"]["id"] == "drawn_ears"
    assert by_name["droopy ears"]["id"] == "droopy_ears"
    assert by_name["one ear down"]["id"] == "one_ear_down"
    assert by_name["no animal ears"]["id"] == "no_animal_ears"
    assert by_name["multiple animal ears"]["id"] == "multiple_animal_ears"
    assert by_name["ear tufts"]["id"] == "ear_tufts"
    assert by_name["biting ear"]["id"] == "biting_ear"
    assert by_name["pulling own ear"]["id"] == "pulling_own_ear"
    assert by_name["fennec fox ears"]["notes"] not in PLACEHOLDER_NOTES
    assert by_name["hedgehog ears"]["notes"] not in PLACEHOLDER_NOTES
    assert by_name["furious"]["id"] == "furious"
    assert by_name["crazy grin"]["id"] == "crazy_grin"
    assert by_name["despair"]["id"] == "despair"
    assert by_name["multiple expressions"]["id"] == "multiple_expressions"
    assert by_name["raised inner eyebrows"]["id"] == "raised_inner_eyebrows"
    assert by_name["sad smile"]["id"] == "sad_smile"
    assert by_name["tehepero"]["id"] == "tehepero"
    assert by_name["x mouth"]["id"] == "x_mouth"
    assert by_name[":x"]["notes"] not in PLACEHOLDER_NOTES
    assert by_name["=3"]["notes"] not in PLACEHOLDER_NOTES
    assert by_name["very big eyes"]["id"] == "very_big_eyes"
    assert by_name["rainbow eyes"]["id"] == "rainbow_eyes"
    assert by_name["crosshair pupils"]["id"] == "crosshair_pupils"
    assert by_name["missing eye"]["id"] == "missing_eye"
    assert by_name["3 3"]["id"] == "3_3"
    assert by_name["single mechanical eye"]["id"] == "single_mechanical_eye"
    assert by_name["wall-eyed"]["id"] == "wall_eyed"
    assert by_name["fiery eye"]["notes"] not in PLACEHOLDER_NOTES
    assert by_name["large eyes"]["notes"] not in PLACEHOLDER_NOTES
    assert by_name["oval eyes"]["notes"] not in PLACEHOLDER_NOTES
    assert by_name["oval-shaped eyes"]["notes"] not in PLACEHOLDER_NOTES
    assert by_name["pale blue eyes"]["notes"] not in PLACEHOLDER_NOTES
    assert by_name["teal eyes"]["notes"] not in PLACEHOLDER_NOTES
    for name in (
        "aqua lips", "grey lips", "orange lips", "yellow lips", "white lips",
        "shiny lips", "puffy lips", "dry lips", "lower lip only",
        "aquiline nose", "large nose", "clown nose", "pink nose",
        "excessive nosebleed", "partially shaded face", "eyes in shadow",
        "diamond mouth", "glowing mouth", "heart-shaped mouth",
        "hollow mouth", "text in mouth", "mob face", "mouth focus",
        "vertical mouth", "sneer", "kubrick stare", "face in shadow",
        "eyed silhouette",
    ):
        expected_id = normalize_tag(name).replace("-", "_").replace(" ", "_")
        assert by_name[name]["id"] == expected_id
    assert by_name["big nose"]["notes"] not in PLACEHOLDER_NOTES
    assert by_name["lion nose"]["notes"] not in PLACEHOLDER_NOTES
    assert "sock" in {
        normalize_tag(value) for value in by_name["socks"]["aliases"]
    }
    assert "tights" in {
        normalize_tag(value) for value in by_name["pantyhose"]["aliases"]
    }
    assert {"stocking", "stockings"} <= {
        normalize_tag(value) for value in by_name["thighhighs"]["aliases"]
    }
    assert by_name["over-kneehighs"]["category"] == "thighhighs"
    assert by_name["hiphighs"]["category"] == "thighhighs"
    assert by_name["thighhigh gaiters"]["category"] == "clothing_accessories"
    assert by_name["pantyhose around one leg"]["category"] == "clothes_pull"
    assert {"hair band", "alice band"} <= {
        normalize_tag(value) for value in by_name["hairband"]["aliases"]
    }
    assert "head band" in {
        normalize_tag(value) for value in by_name["headband"]["aliases"]
    }
    assert "猫耳カチューシャ" in by_name["cat ear hairband"]["aliases"]
    assert "鉢巻" in by_name["hachimaki"]["aliases"]
    assert by_name["forehead protector"]["category"] == "headwear"
    assert by_name["holding hairband"]["category"] == "holding"
    assert by_name["holding headband"]["category"] == "holding"
    assert by_name["tying headband"]["category"] == "action"
    assert by_name["no hairband"]["category"] == "missing_clothing"
    assert by_name["ahegao"]["category"] == "expression"
    assert by_name["ahegao"]["content_sensitivity"]["minimum_rating"] == (
        "questionable"
    )
    assert by_name["arm hair"]["category"] == "appearance_body"
    assert by_name["leg hair"]["category"] == "appearance_body"
    assert "gradient streaked purple hair" not in by_name
    retired_gradient_compound = historical_by_name[
        "gradient streaked purple hair"
    ]
    assert retired_gradient_compound["category"] == "uncategorized"
    assert retired_gradient_compound["id"] in effective.removed_tag_ids
    assert {"dip-dyed hair", "frosted tips"} <= {
        normalize_tag(value) for value in by_name["colored tips"]["aliases"]
    }
    assert {"transparent hair", "translucent hair"} <= {
        normalize_tag(value) for value in by_name["see-through hair"]["aliases"]
    }
    assert "blue streaked hair" in {
        normalize_tag(value) for value in by_name["blue streaks"]["aliases"]
    }

    by_id = _effective_category_payloads(tmp_path)
    assert by_id["subject_occupation"]["name"] == "Uniform"
    assert by_id["subject_occupation"]["parent_id"] == "clothing"
    assert by_id["subject_role"]["name"] == "Occupation / Role"
    assert by_id["subject_role"]["parent_id"] is None
    assert by_id["eyewear"]["base_tag_policy"] == "none"
    assert "base_tag_id" not in by_id["eyewear"]
    assert "does not imply ordinary glasses" in by_id["eyewear"]["description"]
    assert by_id["grabbing"]["base_tag_policy"] == "none"
    assert "base_tag_id" not in by_id["grabbing"]
    assert "does not imply the deprecated generic grabbing Tag" in (
        by_id["grabbing"]["description"]
    )
    assert by_id["coat"]["parent_id"] == "outerwear"
    assert by_id["coat"]["base_tag_policy"] == "own"
    assert by_id["coat"]["base_tag_id"] == "coat"
    assert "heavier or longer than jackets" in by_id["coat"]["description"]
    for category_id in ("cape", "capelet", "cloak"):
        assert by_id[category_id]["parent_id"] == "outerwear"
        assert by_id[category_id]["base_tag_policy"] == "own"
        assert by_id[category_id]["base_tag_id"] == category_id
        assert by_id[category_id]["description"]
    for category_id in ("socks", "thighhighs", "pantyhose"):
        assert by_id[category_id]["parent_id"] == "clothing_bottoms"
        assert by_id[category_id]["base_tag_policy"] == "own"
        assert by_id[category_id]["base_tag_id"] == category_id
        assert by_id[category_id]["description"]
    assert by_id["clothing_bottoms"]["name"] == "Lower-Body Apparel"
    assert by_id["clothing_bottoms"]["base_tag_policy"] == "none"
    assert "do not imply a vague bottoms or legwear Tag" in (
        by_id["clothing_bottoms"]["description"]
    )
    for category_id in ("hairband", "headband"):
        assert by_id[category_id]["parent_id"] == "clothing_accessories"
        assert by_id[category_id]["base_tag_policy"] == "own"
        assert by_id[category_id]["base_tag_id"] == category_id
        assert by_id[category_id]["description"]
    assert by_id["appearance_hair"]["base_tag_id"] == "foundation_hair"
    assert "hair color never implies identity" in (
        by_id["appearance_hair"]["description"]
    )
    assert "category membership alone never implies" in (
        by_id["appearance_eyes"]["description"]
    )
    assert "central eye component" in by_id["pupils"]["description"]
    assert "whole-eye fill" in by_id["sclera"]["description"]
    assert "horn-local colors" in by_id["horns"]["description"]
    assert "shape, direction, count" in by_id["horn_style"]["description"]
    assert "category membership never supplies" in (
        by_id["headwear"]["description"]
    )
    assert "does not by itself identify" in by_id["hood"]["description"]
    assert "never establish real anatomy" in (
        by_id["animal_hood"]["description"]
    )
    assert "Animate occupants" in by_id["on_head"]["description"]
    assert "animal-shaped stuffed toys" in (
        by_id["animal_on_head"]["description"]
    )
    assert "Support and contact relationships" in by_id["on"]["description"]
    assert "does not imply sitting" in by_id["on"]["description"]
    for category_id in (
        "on_arm", "on_face_2", "on_hand", "on_lap", "on_shoulder",
    ):
        assert by_id[category_id]["base_tag_policy"] == "none"
        assert "base_tag_id" not in by_id[category_id]
        assert by_id[category_id]["description"]
    assert by_id["on_arm"]["name"] == "Arm Support / Perching"
    assert by_id["on_face_2"]["name"] == "Material on Face"
    assert by_id["on_hand"]["name"] == "Hand Support / Surface"
    assert by_id["on_lap"]["name"] == "Lap Support / Contact"
    assert by_id["on_shoulder"]["name"] == "Shoulder Support / Contact"
    for category_id in (
        "animal_on_arm", "animal_on_hand", "animal_on_lap",
        "animal_on_shoulder",
    ):
        assert by_id[category_id]["description"]
    assert by_id["belt"]["parent_id"] == "clothing_accessories"
    assert by_id["belt"]["base_tag_policy"] == "none"
    assert "must not automatically imply" in by_id["belt"]["description"]
    assert by_id["rosette_markings"]["parent_id"] == "markings"
    assert by_id["rosette_markings"]["base_tag_policy"] == "none"
    assert "do not establish species identity" in (
        by_id["rosette_markings"]["description"]
    )
    assert by_id["uncategorized"]["base_tag_policy"] == "none"
    assert "base_tag_id" not in by_id["uncategorized"]
    assert "never implies a Tag" in by_id["uncategorized"]["description"]
    assert by_id["action"]["base_tag_policy"] == "none"
    assert by_id["adjusting"]["base_tag_policy"] == "none"
    assert by_id["covering"]["base_tag_policy"] == "none"
    assert "base_tag_id" not in by_id["covering"]
    assert by_id["lifting"]["base_tag_policy"] == "none"
    assert by_id["looking"]["base_tag_policy"] == "none"
    assert by_id["laying"]["name"] == "Lying"
    assert by_id["laying"]["base_tag_policy"] == "own"
    assert by_id["laying"]["base_tag_id"] == "lying"
    assert by_id["sitting"]["base_tag_policy"] == "own"
    assert by_id["sitting"]["base_tag_id"] == "sitting"
    assert by_id["weapon"]["base_tag_policy"] == "own"
    assert by_id["weapon"]["base_tag_id"] == "weapon"
    assert "does not imply handling" in by_id["weapon"]["description"]
    assert by_id["gun"]["base_tag_policy"] == "inherit"
    assert "directed-energy" in by_id["gun"]["description"]
    assert by_id["sword"]["base_tag_policy"] == "own"
    assert by_id["sword"]["base_tag_id"] == "sword"
    assert "does not imply handling" in by_id["sword"]["description"]
    assert by_id["cutout"]["name"] == "Clothing Cutouts"
    assert by_id["cutout"]["base_tag_policy"] == "own"
    assert by_id["cutout"]["base_tag_id"] == "clothing_cutout"
    assert "detached shape or body-part Tags" in by_id["cutout"][
        "description"
    ]
    assert by_id["covered"]["name"] == "Covered / Obscured"
    for category_id in ("covered", "missing_clothing", "modifications"):
        assert by_id[category_id]["base_tag_policy"] == "none"
        assert "base_tag_id" not in by_id[category_id]
        assert by_id[category_id]["description"]
    assert by_id["pulling"]["base_tag_policy"] == "own"
    assert by_id["pulling"]["base_tag_id"] == "pulling"
    assert by_id["clothes_pull"]["base_tag_policy"] == "inherit"
    assert "do not imply undressing intent" in by_id["clothes_pull"][
        "description"
    ]
    assert by_id["appearance"]["base_tag_policy"] == "none"
    assert by_id["appearance"]["description"]
    assert by_id["appearance_fur"]["name"] == "Body Fur"
    assert by_id["appearance_fur"]["base_tag_policy"] == "own"
    assert by_id["appearance_fur"]["base_tag_id"] == "body_fur"
    assert by_id["appearance_hair_length"]["base_tag_policy"] == "none"
    for category_id, base_tag_id in (
        ("anthropomorphic", "anthropomorphic"),
        ("furry", "furry"),
        ("feral", "feral"),
        ("beard", "beard"),
        ("braid", "braid"),
        ("bun", "hair_bun"),
        ("ponytail", "ponytail"),
        ("sidelocks", "sidelocks"),
        ("missing_hair", "bald"),
        ("makeup", "makeup"),
        ("eyeshadow", "eyeshadow"),
        ("eyeliner", "eyeliner"),
        ("mascara", "mascara"),
    ):
        assert by_id[category_id]["base_tag_policy"] == "own"
        assert by_id[category_id]["base_tag_id"] == base_tag_id
        assert by_id[category_id]["description"]
    assert by_id["missing_hair"]["name"] == "Hair Absence"
    assert by_id["lipstick"]["base_tag_policy"] == "none"
    assert "base_tag_id" not in by_id["lipstick"]
    assert by_id["lipstick"]["description"]
    assert by_id["wings"]["description"]


def test_reviewed_relationships_cover_broader_tags_allowed_values_and_modifiers(tmp_path):
    ordinary_palette = {"aqua", "black", "blue", "brown", "green", "grey",
                        "orange", "pink", "purple", "red", "white", "yellow", "teal"}
    tags = _effective_tags(tmp_path)
    expected = build_reviewed_tag_semantic_relationships(tags, AUDITS)
    # Include reviewed feral constraints and the current audited semantic corrections.
    assert len(expected) == 9222
    assert sum(item.kind == "specificity" for item in expected) == 5873
    assert sum(item.kind == "entailment" for item in expected) == 1392
    assert sum(item.kind == "allowed_dimension" for item in expected) == 247
    assert sum(item.kind == "modifier_value" for item in expected) == 1652
    assert sum(item.kind == "scoped_constraint" for item in expected) == 58
    assert not validate_relationships(expected)

    direct_targets = {
        item.source_endpoint.label: {
            endpoint.label for endpoint in item.target_endpoints
        }
        for item in expected
        if item.kind in {"specificity", "entailment"}
        and item.source_endpoint is not None
    }
    assert direct_targets["spooning"] == {"lying"}
    assert direct_targets["black blindfold"] == {"blindfold"}
    assert direct_targets["mechabare"] == {"mechanical parts"}
    assert direct_targets["baozi"] == {"steamed bun"}
    assert direct_targets["cup ramen"] == {"instant cup noodles"}
    assert direct_targets["shoulder guard"] == {"shoulder armor"}
    assert direct_targets["shoulder plates"] == {"shoulder armor"}
    assert direct_targets["long braid"] == {"braid"}
    assert direct_targets["very long braid"] == {"long braid"}
    assert {
        endpoint.label
        for item in expected
        if item.kind in {"specificity", "entailment"}
        and item.source_endpoint is not None
        and item.source_endpoint.label == "red lipstick"
        for endpoint in item.target_endpoints
    } == {"red lips", "lipstick"}
    assert direct_targets["large wings"] == {"wings"}
    assert direct_targets["oversized wings"] == {"large wings"}
    assert direct_targets["argyle cutout"] == {"clothing cutout"}
    assert direct_targets["complementary colors"] == {"color contrast"}
    assert direct_targets["teal bra"] == {"bra"}
    assert direct_targets["teal skirt"] == {"skirt"}
    assert direct_targets["hairpin"] == {"hair ornament"}
    assert direct_targets["feather"] == {"feathers"}
    assert direct_targets["jaguar print"] == {"animal print"}
    assert direct_targets["beam saber"] == {"energy sword"}
    assert "covering own ears" not in direct_targets
    assert direct_targets["gat (hat)"] == {"hat"}
    assert direct_targets["dianzi"] == {"headdress"}
    assert direct_targets["mini shako cap"] == {"mini hat", "shako cap"}
    assert "byakugan" not in direct_targets
    assert direct_targets["geass"] == {"symbol in eye"}
    assert direct_targets["mangekyou sharingan"] == {"sharingan"}
    assert direct_targets["persona eyes"] == {"eye focus"}
    assert direct_targets["rinnegan"] == {"ringed eyes"}
    assert direct_targets["sharingan"] == {"symbol in eye"}
    assert direct_targets["removing helmet"] == {"helmet"}
    assert direct_targets["boar hood"] == {"animal hood"}
    assert direct_targets["orca hood"] == {"animal hood"}
    assert direct_targets["striped hood"] == {"hood", "striped headwear"}
    assert direct_targets["winged slippers"] == {"slippers"}
    assert direct_targets["animal ear helmet"] == {
        "helmet", "fake animal ears",
    }
    assert direct_targets["spiked ear piercing"] == {"ear piercing"}
    assert direct_targets["rabbit ear headphones"] == {
        "animal ear headphones",
    }
    assert direct_targets["giraffe ears"] == {"animal ears"}
    assert direct_targets["pikachu ears"] == {"fake animal ears"}
    assert direct_targets["argyle panties"] == {"panties"}
    assert direct_targets["bat ear panties"] == {"panties"}
    assert direct_targets["denim panties"] == {"panties"}
    assert direct_targets["mask panties"] == {"panties"}
    assert direct_targets["panties under panties"] == {
        "multiple panties", "panties",
    }
    assert direct_targets["pinstripe panties"] == {"striped panties"}
    assert direct_targets["rainbow panties"] == {"multicolored panties"}
    assert direct_targets["rabbit ear panties"] == {"panties"}
    assert direct_targets["clutching bra"] == {"bra"}
    assert direct_targets["underwire bra"] == {"bra"}
    assert direct_targets["maternity underwear"] == {"underwear"}
    assert direct_targets["gold tail"] == {"tail"}
    assert direct_targets["silver tail"] == {"tail"}
    assert direct_targets["tail pussy"] == {"tail"}
    assert direct_targets["tail mouth"] == {"tail"}
    assert direct_targets["tailjob"] == {"tail"}
    assert direct_targets["tail masturbation"] == {"masturbation", "tail"}
    assert direct_targets["tail rape"] == {"rape", "tail"}
    assert direct_targets["mutual tail biting"] == {"biting another's tail"}
    assert direct_targets["tail flower"] == {"flower", "tail ornament"}
    assert direct_targets["tail garter"] == {"tail ornament"}
    assert direct_targets["tail scrunchie"] == {"scrunchie", "tail ornament"}
    assert direct_targets["tail sock"] == {"tail ornament"}
    assert direct_targets["tail lock"] == {"tail wrap"}
    assert direct_targets["tail support"] == {"tail"}
    assert direct_targets["dinosaur tail"] == {"tail"}
    assert direct_targets["argyle cape"] == {"cape"}
    assert direct_targets["gradient cape"] == {"cape"}
    assert direct_targets["ribbon-trimmed cape"] == {"cape", "ribbon trim"}
    assert direct_targets["lace-trimmed cape"] == {"cape", "lace trim"}
    assert direct_targets["cape umbrella"] == {"cape"}
    assert direct_targets["blanket cape"] == {"blanket"}
    assert "barber cape" not in direct_targets
    assert direct_targets["two-tone capelet"] == {"capelet"}
    assert direct_targets["side capelet"] == {"capelet"}
    assert direct_targets["striped capelet"] == {"capelet"}
    assert direct_targets["vertical-striped capelet"] == {"striped capelet"}
    assert direct_targets["multicolored cloak"] == {"cloak"}
    assert direct_targets["checkered cloak"] == {"cloak"}
    assert direct_targets["striped cloak"] == {"cloak"}
    assert direct_targets["frilled cloak"] == {"cloak", "frills"}
    assert direct_targets["lace-trimmed cloak"] == {"cloak", "lace trim"}
    assert direct_targets["invisibility cloak"] == {"cloak"}
    assert direct_targets["collared cloak"] == {"cloak"}
    assert direct_targets["winged heart"] == {"heart"}
    assert direct_targets["winged heart tattoo"] == {"heart tattoo"}
    assert direct_targets["winged bag"] == {"bag"}
    assert "wing print" not in direct_targets
    assert direct_targets["wing tattoo"] == {"tattoo"}
    assert direct_targets["too many wings"] == {"multiple wings"}
    assert direct_targets["bowed wings"] == {"wings"}
    assert direct_targets["shared wings"] == {"wings"}
    assert "severed wings" not in direct_targets
    assert direct_targets["wing biting"] == {"biting", "wings"}
    assert direct_targets["prehensile wings"] == {"wings"}
    assert direct_targets["iridescent wings"] == {"wings"}
    assert direct_targets["inverted wings"] == {"wings"}
    assert "wing amputee" not in direct_targets
    assert direct_targets["wings hidden"] == {"wings"}
    assert "coat rack" not in direct_targets
    assert direct_targets["backless jacket"] == {"jacket"}
    assert direct_targets["belted jacket"] == {"jacket"}
    assert direct_targets["fbi jacket"] == {"jacket"}
    assert direct_targets["naked cardigan"] == {"cardigan"}
    assert direct_targets["cardigan partially removed"] == {
        "cardigan", "off shoulder",
    }
    assert direct_targets["cardigan on shoulders"] == {"cardigan"}
    assert direct_targets["multicolored cardigan"] == {"cardigan"}
    assert direct_targets["plaid cardigan"] == {"cardigan"}
    assert direct_targets["print cardigan"] == {"cardigan"}
    assert direct_targets["striped cardigan"] == {"cardigan"}
    assert direct_targets["unworn cardigan"] == {
        "cardigan", "unworn clothes",
    }
    assert direct_targets["multicolored hoodie"] == {"hoodie"}
    assert direct_targets["utility vest"] == {"vest"}
    assert direct_targets["naked vest"] == {"vest"}
    assert direct_targets["unworn vest"] == {"vest", "unworn clothes"}
    assert direct_targets["tied tank top"] == {"tank top"}
    assert direct_targets["torn tank top"] == {"tank top", "torn clothes"}
    assert direct_targets["checkered leotard"] == {"leotard"}
    assert direct_targets["chinese-styled leotard"] == {"leotard"}
    assert direct_targets["denim leotard"] == {"leotard"}
    assert direct_targets["half-leotard"] == {"leotard"}
    assert direct_targets["maid leotard"] == {"leotard"}
    assert direct_targets["plaid leotard"] == {"leotard"}
    assert direct_targets["rainbow leotard"] == {"multicolored leotard"}
    assert direct_targets["sailor leotard"] == {"leotard", "sailor collar"}
    assert direct_targets["santa leotard"] == {"leotard", "santa costume"}
    assert direct_targets["wet leotard"] == {"leotard", "wet clothes"}
    assert direct_targets["cross-laced pants"] == {"pants"}
    assert direct_targets["fringe-trimmed pants"] == {"pants"}
    assert direct_targets["fur pants"] == {"pants"}
    assert direct_targets["gingham pants"] == {"pants"}
    assert direct_targets["mismatched pants"] == {"pants"}
    assert direct_targets["pants around one ankle"] == {
        "pants around one leg",
    }
    assert direct_targets["pants tied over head"] == {"pants"}
    assert direct_targets["ribbed pants"] == {"pants"}
    assert direct_targets["spiked pants"] == {"pants"}
    assert direct_targets["stitched pants"] == {"pants"}
    assert direct_targets["studded pants"] == {"pants"}
    assert direct_targets["suspender pants"] == {"pants"}
    assert direct_targets["tear-away pants"] == {"pants"}
    assert direct_targets["gold thighhighs"] == {"thighhighs"}
    assert direct_targets["wet socks"] == {"socks", "wet clothes"}
    assert direct_targets["holding sock"] == {
        "holding unworn clothes", "unworn socks",
    }
    assert direct_targets["removing sock"] == {"socks"}
    assert direct_targets["unworn kneehighs"] == {
        "kneehighs", "unworn clothes",
    }
    assert direct_targets["thighhighs under pantyhose"] == {
        "pantyhose", "thighhighs",
    }
    assert direct_targets["belt bow"] == {"bow"}
    assert direct_targets["belt charm"] == {"belt", "charm (object)"}
    assert direct_targets["belt flower"] == {"belt"}
    assert direct_targets["denim belt"] == {"belt"}
    assert direct_targets["flotation belt"] == {"belt"}
    assert direct_targets["hair belt"] == {"belt", "hair ornament"}
    assert direct_targets["horn belt"] == {"belt", "horn ornament"}
    assert direct_targets["rainbow belt"] == {"multicolored belt"}
    assert direct_targets["safety belt"] == {"belt"}
    assert direct_targets["scarf belt"] == {"scarf"}
    assert direct_targets["shoe belt"] == {"belt"}
    assert direct_targets["belt boots"] == {"boots"}
    assert any(
        item.kind == "entailment"
        and item.source_endpoint is not None
        and item.source_endpoint.label == "belt boots"
        and {endpoint.label for endpoint in item.target_endpoints}
        == {"shoe belt"}
        for item in expected
    )
    assert direct_targets["skull belt"] == {"belt"}
    assert direct_targets["sleeve belt"] == {"belt"}
    assert direct_targets["tail belt"] == {"belt", "tail ornament"}

    categories = CategoryRegistry(
        DEFAULTS / "categories.json", tmp_path / "categories.json"
    )
    fur_marking_service = RelatedTagSuggestionService(tags, categories)
    for source, broader in (
        ("spotted fur", "body fur"),
        ("rosette markings", "spotted fur"),
        ("leopard rosettes", "rosette markings"),
        ("jaguar rosettes", "rosette markings"),
        ("cheetah spots", "spotted fur"),
    ):
        assert {
            item.display
            for item in fur_marking_service.suggest([source], max_depth=1)
        } == {broader}
    for source in (
        "spotted fur", "rosette markings", "leopard rosettes",
        "jaguar rosettes", "cheetah spots",
    ):
        assert not {
            "animal print", "leopard print", "jaguar print",
            "leopard", "yellow", "black",
        } & {
            item.display
            for item in fur_marking_service.suggest([source], max_depth=2)
        }
    second_pass_related = RelatedTagSuggestionService(tags, categories)
    for source, broader in (
        ("6 arms", {"extra arms"}),
        ("black knee boots", {"black boots", "knee boots"}),
        ("black pleated skirt", {"black skirt", "pleated skirt"}),
        ("black striped shirt", {"black shirt", "striped shirt"}),
        ("blue striped shirt", {"blue shirt", "shirt", "striped shirt"}),
        ("fennec fox ears", {"fox ears", "large ears"}),
        ("hedgehog ears", {"animal ears"}),
        ("hedgehog tail", {"tail"}),
        ("holding fireball", {"holding"}),
        ("long tail", {"tail"}),
        ("magenta shirt", {"shirt"}),
        ("pale blue eyes", {"blue eyes"}),
        ("very big eyes", {"large eyes"}),
    ):
        assert {
            item.display
            for item in second_pass_related.suggest([source], max_depth=1)
        } == broader
    for historical_name, broader in {
        "big nose": {"nose"},
        "cabbie hat": {"hat"},
        "fiery eye": {"fire"},
        "hair tucking": {"adjusting hair"},
        "hair twirling": {"playing with own hair", "playing with hair"},
        "hat removed": {"hat", "unworn headwear"},
        "holding eyewear": {"unworn eyewear"},
        "holding helmet": {
            "unworn helmet", "helmet", "unworn headwear",
        },
    }.items():
        assert {
            item.display
            for item in second_pass_related.suggest(
                [historical_name], max_depth=2
            )
        } == broader
    for compatibility_only in (
        ":x", "=3", "arm around back", "arm around waist",
        "arms around waist", "bunny pose",
        "hand between legs", "hand on hip", "hands on hips",
        "lion nose", "object hug", "one knee", "oval-shaped eyes",
        "spaceship hair ornament", "teal eyes",
    ):
        assert not second_pass_related.suggest([compatibility_only])
    hat_existence_related = RelatedTagSuggestionService(tags, categories)
    for source, broader in (
        ("gat (hat)", {"hat"}),
        ("dianzi", {"headdress"}),
        ("mini shako cap", {"mini hat", "shako cap"}),
        ("removing helmet", {"helmet"}),
    ):
        assert broader <= {
            item.display
            for item in hat_existence_related.suggest([source], max_depth=1)
        }
    assert not {
        "bear", "bear ears", "dog", "dog ears", "wolf", "wolf ears",
    } & {
        item.display
        for item in hat_existence_related.suggest(
            ["bear hat", "dog hat", "wolf hat"], max_depth=2
        )
    }
    assert {
        item.display
        for item in hat_existence_related.suggest(
            ["boar hood", "orca hood", "striped hood"], max_depth=1
        )
    } == {"animal hood", "striped headwear"}
    assert not {"boar", "orca", "tiger", "tiger hood"} & {
        item.display
        for item in hat_existence_related.suggest(
            ["boar hood", "orca hood", "striped hood"], max_depth=2
        )
    }
    assert {
        item.display
        for item in hat_existence_related.suggest(
            ["winged slippers"], max_depth=1
        )
    } == {"slippers"}
    assert not {"wings", "flying", "winged footwear"} & {
        item.display
        for item in hat_existence_related.suggest(
            ["winged slippers"], max_depth=2
        )
    }
    animal_ear_existence_related = RelatedTagSuggestionService(tags, categories)
    for source in (
        "giraffe ears", "ferret ears", "chipmunk ears", "beaver ears",
        "hamster ears", "hippopotamus ears", "sea slug ears",
        "zebra ears", "meerkat ears", "tasmanian devil ears",
        "chinchilla ears", "anteater ears", "skunk ears",
        "elephant ears", "donkey ears", "gazelle ears", "boar ears",
        "antelope ears",
    ):
        assert {
            item.display
            for item in animal_ear_existence_related.suggest(
                [source], max_depth=1
            )
        } == {"animal ears"}
    for source, expected_broader in (
        ("animal ear helmet", {"helmet", "fake animal ears"}),
        ("spiked ear piercing", {"ear piercing"}),
        ("rabbit ear headphones", {"animal ear headphones"}),
        ("pikachu ears", {"fake animal ears"}),
    ):
        assert {
            item.display
            for item in animal_ear_existence_related.suggest(
                [source], max_depth=1
            )
        } == expected_broader
    assert not {
        "animal", "spikes", "rabbit ears", "playboy bunny",
        "pikachu", "yellow", "black",
    } & {
        item.display
        for item in animal_ear_existence_related.suggest(
            [
                "animal ear helmet", "spiked ear piercing",
                "rabbit ear headphones", "pikachu ears",
            ],
            max_depth=2,
        )
    }
    assert not {"large ears", "horse ears", "pig ears", "horns"} & {
        item.display
        for item in animal_ear_existence_related.suggest(
            ["elephant ears", "donkey ears", "boar ears", "antelope ears"],
            max_depth=2,
        )
    }
    panties_existence_related = RelatedTagSuggestionService(tags, categories)
    for source, expected_broader in (
        ("argyle panties", {"panties"}),
        ("bat ear panties", {"panties"}),
        ("denim panties", {"panties"}),
        ("mask panties", {"panties"}),
        ("panties under panties", {"multiple panties"}),
        ("pinstripe panties", {"striped panties"}),
        ("rainbow panties", {"multicolored panties"}),
        ("rabbit ear panties", {"panties"}),
    ):
        assert {
            item.display
            for item in panties_existence_related.suggest(
                [source], max_depth=1
            )
        } == expected_broader
    assert not {
        "argyle", "argyle clothes", "bat ears", "bat wings", "denim",
        "mouth mask", "panty mask", "pinstripe pattern", "rainbow",
        "rainbow gradient", "rabbit ears", "rabbit print panties",
    } & {
        item.display
        for item in panties_existence_related.suggest(
            [
                "argyle panties", "bat ear panties", "denim panties",
                "mask panties", "pinstripe panties", "rainbow panties",
                "rabbit ear panties",
            ],
            max_depth=2,
        )
    }
    bra_underwear_existence_related = RelatedTagSuggestionService(
        tags, categories
    )
    for source, expected_broader in (
        ("clutching bra", {"bra"}),
        ("underwire bra", {"bra"}),
        ("maternity underwear", {"underwear"}),
    ):
        assert {
            item.display
            for item in bra_underwear_existence_related.suggest(
                [source], max_depth=1
            )
        } == expected_broader
    assert not bra_underwear_existence_related.suggest(
        ["fundoshi day"], max_depth=1
    )
    assert not {
        "covering breasts", "groping", "breast grab", "wire",
        "breast lift", "large breasts", "fundoshi", "valentine",
        "pregnant", "high-waist panties", "panties", "lingerie",
    } & {
        item.display
        for item in bra_underwear_existence_related.suggest(
            [
                "clutching bra", "underwire bra", "fundoshi day",
                "maternity underwear",
            ],
            max_depth=2,
        )
    }
    tail_existence_related = RelatedTagSuggestionService(tags, categories)
    for source, expected_broader in (
        ("gold tail", {"tail"}),
        ("silver tail", {"tail"}),
        ("tail pussy", {"tail"}),
        ("tail mouth", {"tail"}),
        ("tailjob", {"tail"}),
        ("tail masturbation", {"masturbation", "tail"}),
        ("tail rape", {"rape", "tail"}),
        ("mutual tail biting", {"biting another's tail"}),
        ("tail flower", {"flower", "tail ornament"}),
        ("tail garter", {"tail ornament"}),
        ("tail scrunchie", {"scrunchie", "tail ornament"}),
        ("tail sock", {"tail ornament"}),
        ("tail lock", {"tail wrap"}),
        ("tail support", {"tail"}),
        ("tail in ass", {"anal", "tail insertion"}),
        ("dinosaur tail", {"tail"}),
    ):
        assert {
            item.display
            for item in tail_existence_related.suggest(
                [source], max_depth=1
            )
        } == expected_broader
    for source, expected_closure in (
        ("gold tail", {"tail"}),
        ("silver tail", {"tail"}),
        ("tail pussy", {"tail"}),
        ("tail mouth", {"tail"}),
        ("tailjob", {"tail"}),
        ("tail masturbation", {"masturbation", "tail"}),
        ("tail rape", {"rape", "tail"}),
        (
            "mutual tail biting",
            {"biting another's tail", "tail"},
        ),
        ("tail flower", {"flower", "tail ornament"}),
        ("tail garter", {"tail ornament"}),
        (
            "tail scrunchie",
            {"hair tie", "scrunchie", "tail ornament"},
        ),
        ("tail sock", {"tail ornament"}),
        ("tail lock", {"tail", "tail wrap"}),
        ("tail support", {"tail"}),
        ("tail in ass", {"anal", "tail", "tail insertion"}),
        ("dinosaur tail", {"tail"}),
    ):
        assert {
            item.display
            for item in tail_existence_related.suggest(
                [source], max_depth=2
            )
        } == expected_closure
    action_pose_related = RelatedTagSuggestionService(tags, categories)
    for source, broader in (
        ("horseback riding", {"riding"}),
        ("peeing self", {"peeing"}),
        ("throwing knife", {"knife"}),
        ("covering nipples", {"covering privates"}),
        ("on back", {"lying"}),
        ("shirt lift", {"clothes lift"}),
        ("looking at phone", {"phone"}),
        ("sitting on bench", {"on bench"}),
    ):
        assert {
            item.display
            for item in action_pose_related.suggest([source], max_depth=1)
        } == broader
    for compatibility_only in (
        "covering", "covering mouth", "laying", "lifted by another",
        "lifted by self", "looking through legs", "swinging",
    ):
        assert not action_pose_related.suggest([compatibility_only])
    weapons_related = RelatedTagSuggestionService(tags, categories)
    for source, required, excluded in (
        ("anti-materiel rifle", {"rifle"}, {"sniper rifle", "aiming"}),
        ("beam rifle", {"energy gun"}, {"rifle", "gun", "mecha"}),
        ("smoking gun", {"smoke"}, {"firing", "muzzle flash"}),
        ("broken sword", {"broken weapon"}, {"broken"}),
        (
            "sword on back",
            {"weapon on back"},
            {"sword over shoulder", "holding sword behind back"},
        ),
        (
            "holding sword behind back",
            {"sword", "holding weapon behind back"},
            {"sword on back", "attack"},
        ),
        ("beam saber", {"energy sword"}, {"beam rifle", "lightsaber"}),
    ):
        suggestions = {
            item.display
            for item in weapons_related.suggest([source], max_depth=1)
        }
        assert required <= suggestions
        assert not excluded & suggestions
    assert {
        item.display for item in weapons_related.suggest(["holstered weapon"])
    } == {"holster"}
    for compatibility_only in ("sword behind back",):
        assert not weapons_related.suggest([compatibility_only])
    image_presentation_related = RelatedTagSuggestionService(tags, categories)
    for source, broader in (
        ("bar censor", {"censored"}),
        ("convenient hair", {"convenient censoring"}),
        ("rainbow text", {"multicolored text"}),
        ("panning blur", {"motion blur"}),
        ("6koma", {"comic"}),
    ):
        assert {
            item.display
            for item in image_presentation_related.suggest(
                [source], max_depth=1
            )
        } == broader
    for historical_name, broader in {
        "hair censor": {"convenient censoring"},
        "identity censor": {"censored"},
        "tail censor": {"convenient censoring", "tail"},
    }.items():
        assert {
            item.display
            for item in image_presentation_related.suggest([historical_name])
        } == broader
    for compatibility_only in ("colored text", "cropped"):
        assert not image_presentation_related.suggest([compatibility_only])
    appearance_related = RelatedTagSuggestionService(tags, categories)
    for source, broader in (
        ("black fur", {"body fur"}),
        ("striped fur", {"body fur"}),
        ("furry hybrid", {"furry"}),
        ("feral female", {"feral"}),
        ("very long braid", {"long braid"}),
        ("long braid", {"braid"}),
        ("large wings", {"wings"}),
        ("oversized wings", {"large wings"}),
        ("red lipstick", {"lipstick", "red lips"}),
        ("low twin braids", {"twin braids"}),
        ("high side ponytail", {"side ponytail"}),
        ("donut hair bun", {"hair bun"}),
        ("japari bun", {"bread"}),
        ("buzz cut", {"very short hair"}),
        ("runny makeup", {"makeup"}),
        ("red eyeshadow", set()),
        ("braided bun", {"braid", "hair bun"}),
        (
            "short gradient grey hair",
            {"gradient grey hair", "grey hair", "short hair"},
        ),
    ):
        assert {
            item.display
            for item in appearance_related.suggest([source], max_depth=1)
        } == broader
    assert {
        item.display for item in appearance_related.suggest(["fur tufts"])
    } == {"body fur"}
    assert {
        item.display
        for item in appearance_related.suggest(["doughnut hair bun"])
    } == {"hair bun"}
    for compatibility_only in (
        "fur", "multiple arms", "ugly man", "no hair", "french braid",
    ):
        assert not appearance_related.suggest([compatibility_only])
    assert "black" not in {
        item.display
        for item in appearance_related.suggest(["black fur"], max_depth=2)
    }
    clothing_state_related = RelatedTagSuggestionService(tags, categories)
    for source in (
        "argyle cutout", "breast cutout", "heart cutout", "navel cutout",
    ):
        assert {
            item.display
            for item in clothing_state_related.suggest([source], max_depth=1)
        } == {"clothing cutout"}
    assert {
        item.display
        for item in clothing_state_related.suggest(
            ["shirt pull"], max_depth=1
        )
    } == {"clothes pull", "shirt"}
    for scoped_state in ("bare legs", "covered navel", "covered pussy"):
        assert not clothing_state_related.suggest([scoped_state])
    assert {
        item.display for item in clothing_state_related.suggest(["baggy"])
    } == {"loose clothes"}
    for compatibility_only in (
        "cutout", "pull",
        "rolled up", "tight",
    ):
        assert not clothing_state_related.suggest([compatibility_only])
    lower_body_related = RelatedTagSuggestionService(tags, categories)
    for source, expected_suggestions in (
        ("back-seamed legwear", {"seamed legwear"}),
        ("front-seamed legwear", {"seamed legwear"}),
        ("side-seamed legwear", {"seamed legwear"}),
        ("cat ear legwear", {"animal ear legwear"}),
        ("rabbit ear legwear", {"animal ear legwear"}),
        ("print leggings", {"leggings"}),
        ("bridal legwear", {"toeless legwear", "heel-less legwear"}),
        ("stirrup legwear", {"toeless legwear", "heel-less legwear"}),
    ):
        assert {
            item.display
            for item in lower_body_related.suggest([source], max_depth=1)
        } == expected_suggestions
    for compatibility_only in ("matching purple bottoms", "print legwear"):
        assert not lower_body_related.suggest([compatibility_only])
    for scoped_compound in (
        "american flag legwear", "checkered legwear", "gradient legwear",
        "latex legwear", "shiny legwear", "two-tone legwear",
    ):
        assert not lower_body_related.suggest([scoped_compound])
    white_frame_related = {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["white-framed eyewear"]
        )
    }
    assert not {"white", "glasses", "sunglasses"} & white_frame_related
    blue_tint_related = {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["blue-tinted eyewear"]
        )
    }
    assert "tinted eyewear" in blue_tint_related
    assert not {"blue", "glasses", "sunglasses"} & blue_tint_related
    color_related_service = RelatedTagSuggestionService(tags, categories)
    for compound, broader in (("teal bra", "bra"), ("teal skirt", "skirt")):
        teal_related = {
            item.display
            for item in color_related_service.suggest([compound], max_depth=1)
        }
        assert teal_related == {broader}
        assert "teal" not in teal_related
    white_flower_related = {
        item.display
        for item in color_related_service.suggest(["white flower"])
    }
    assert not {"white", "white theme"} & white_flower_related
    white_theme_related = {
        item.display
        for item in color_related_service.suggest(["white theme"])
    }
    assert "white" not in white_theme_related
    on_car_related = {
        item.display for item in color_related_service.suggest(["on car"])
    }
    assert "car" in on_car_related
    assert not {"on vehicle", "sitting", "standing", "road"} & on_car_related
    assert not color_related_service.suggest(["on vehicle"])
    assert not color_related_service.suggest(["on liquid"])
    assert {
        item.display for item in color_related_service.suggest(["on one leg"])
    } == {"standing"}
    on_grass_related = {
        item.display for item in color_related_service.suggest(["on grass"])
    }
    assert {"on ground", "grass"} <= on_grass_related
    for ambiguous in (
        "on arm", "on hand", "hands on shoulders", "legs on shoulders",
        "foot on another's shoulder", "leg on another's shoulder",
    ):
        assert not color_related_service.suggest([ambiguous])
    bird_on_hand_related = {
        item.display
        for item in color_related_service.suggest(["bird on hand"])
    }
    assert {"animal on hand", "bird"} <= bird_on_hand_related
    assert not {"holding animal", "flying"} & bird_on_hand_related
    cream_on_face_related = {
        item.display
        for item in color_related_service.suggest(["cream on face"])
    }
    assert {"food on face", "cream"} <= cream_on_face_related
    assert not {"eating", "messy"} & cream_on_face_related
    book_on_lap_related = {
        item.display
        for item in color_related_service.suggest(["book on lap"])
    }
    assert {"object on lap", "book"} <= book_on_lap_related
    sitting_on_lap_related = {
        item.display
        for item in color_related_service.suggest(["sitting on lap"])
    }
    assert "sitting" in sitting_on_lap_related
    assert "on lap" not in sitting_on_lap_related
    pokemon_on_shoulder_related = {
        item.display
        for item in color_related_service.suggest(["pokemon on shoulder"])
    }
    assert {"on shoulder", "pokemon (creature)"} <= (
        pokemon_on_shoulder_related
    )
    assert "animal on shoulder" not in pokemon_on_shoulder_related
    neon_palette_related = {
        item.display
        for item in color_related_service.suggest(["neon palette"])
    }
    assert {"saturated", "cool colors"} <= neon_palette_related
    cool_colors_related = {
        item.display
        for item in color_related_service.suggest(["cool colors"])
    }
    assert "analogous colors" in cool_colors_related
    assert {
        item.display
        for item in color_related_service.suggest(["white pupils"], max_depth=1)
    } == {"bright pupils"}
    assert {
        item.display
        for item in color_related_service.suggest(
            ["heart-shaped pupils"], max_depth=1
        )
    } == {"symbol-shaped pupils"}
    assert not {"heart", "heart in eye", "heart-shaped eyes", "aroused"} & {
        item.display
        for item in color_related_service.suggest(
            ["heart-shaped pupils"], max_depth=2
        )
    }
    assert {
        item.display
        for item in color_related_service.suggest(
            ["power symbol-shaped pupils"], max_depth=1
        )
    } == {"symbol-shaped pupils"}
    assert "power symbol" not in {
        item.display
        for item in color_related_service.suggest(
            ["power symbol-shaped pupils"], max_depth=2
        )
    }
    assert {
        item.display
        for item in color_related_service.suggest(
            ["square-shaped pupils"], max_depth=1
        )
    } == {"rectangular pupils"}
    assert {
        item.display
        for item in color_related_service.suggest(["pink sclera"], max_depth=1)
    } == {"colored sclera"}
    assert not color_related_service.suggest(["colored sclera"], max_depth=2)
    assert not color_related_service.suggest(["black pupils"], max_depth=2)
    assert not color_related_service.suggest(["large pupils"], max_depth=2)
    for compound in (
        "aqua horns", "black horns", "blue horns", "brown horns",
        "green horns", "grey horns", "orange horns", "pink horns",
        "purple horns", "red horns", "white horns", "yellow horns",
        "gold horns", "silver horns", "multicolored horns", "striped horns",
    ):
        suggestions = {
            item.display
            for item in color_related_service.suggest([compound], max_depth=1)
        }
        assert suggestions == {"horns"}
    assert {
        item.display
        for item in color_related_service.suggest(
            ["inconvenient horns"], max_depth=1
        )
    } == {"horns"}
    assert {
        item.display
        for item in color_related_service.suggest(
            ["two-tone horns"], max_depth=1
        )
    } == {"multicolored horns"}
    assert {
        item.display
        for item in color_related_service.suggest(
            ["two-tone horns"], max_depth=2
        )
    } == {"multicolored horns", "horns"}
    assert not {"gold", "silver", "two-tone"} & {
        item.display
        for source in ("gold horns", "silver horns", "two-tone horns")
        for item in color_related_service.suggest([source], max_depth=2)
    }
    assert {
        item.display
        for item in color_related_service.suggest(
            ["mismatched horns"], max_depth=2
        )
    } == {"asymmetrical horns", "horns"}
    assert {
        item.display
        for item in color_related_service.suggest(
            ["horns through hood"], max_depth=2
        )
    } == {"horns through headwear", "horns"}
    assert {
        item.display
        for item in color_related_service.suggest(
            ["horned headwear"], max_depth=2
        )
    } == {"fake horns", "horns"}
    assert {
        item.display
        for item in color_related_service.suggest(["devil horns"], max_depth=2)
    } == {"horns"}
    assert not {"demon", "oni", "dragon", "cow", "goat", "sheep"} & {
        item.display
        for item in color_related_service.suggest(["horns"], max_depth=2)
    }
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["aviator sunglasses"]
        )
    } == {"sunglasses"}
    for deprecated_grab in (
        "grabbing", "ankle grab", "arm grab", "ass grab", "belly grab",
        "breast grab", "leg grab", "thigh grab",
    ):
        assert not RelatedTagSuggestionService(tags, categories).suggest(
            [deprecated_grab], max_depth=2
        )
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["grabbing another's shirt"], max_depth=2
        )
    } == {"shirt", "clothes grab"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["flat chest grab"], max_depth=2
        )
    } == {"flat chest"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["grabbing another's face"], max_depth=2
        )
    } == {"grabbing another's head"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["grabbing another's penis"], max_depth=2
        )
    } == {"penis"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["grabbed by tentacles"], max_depth=2
        )
    } == {"tentacles"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["tail grab"], max_depth=2
        )
    } == {"tail"}
    assert not RelatedTagSuggestionService(tags, categories).suggest(
        ["grabbing another's ear"], max_depth=2
    )
    assert not RelatedTagSuggestionService(tags, categories).suggest(
        ["imminent breast grab"], max_depth=2
    )
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["black belt"], max_depth=2
        )
    } == {"belt"}
    assert "black" not in {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["black belt"], max_depth=2
        )
    }
    ammunition_belt_related = {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["ammunition belt"], max_depth=2
        )
    }
    assert ammunition_belt_related == {"ammunition"}
    assert "belt" not in ammunition_belt_related
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["belt collar"], max_depth=2
        )
    } == {"collar"}
    assert "leather belt" not in {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["brown belt"], max_depth=2
        )
    }

    belt_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "belt"
        and any(endpoint.id == "modifier_color" for endpoint in item.endpoints)
    )
    assert {item.label for item in belt_color.endpoints[2:]} == {
        "aqua", "black", "blue", "brown", "gold", "green", "grey",
        "orange", "pink", "purple", "red", "silver", "teal", "white", "yellow",
    }
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["black coat"], max_depth=2
        )
    } == {"coat"}
    yellow_raincoat_related = {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["yellow raincoat"], max_depth=2
        )
    }
    assert yellow_raincoat_related == {"yellow coat", "raincoat", "coat"}
    assert "yellow" not in yellow_raincoat_related
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["labcoat"], max_depth=2
        )
    } == {"coat"}

    coat_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "coat"
        and any(endpoint.id == "modifier_color" for endpoint in item.endpoints)
    )
    assert {item.label for item in coat_color.endpoints[2:]} == {
        "aqua", "black", "blue", "brown", "green", "grey", "orange",
        "pink", "purple", "red", "teal", "white", "yellow",
    }
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["white leotard"], max_depth=2
        )
    } == {"leotard"}
    assert not RelatedTagSuggestionService(tags, categories).suggest(
        ["unitard"], max_depth=2
    )
    assert not RelatedTagSuggestionService(tags, categories).suggest(
        ["singlet"], max_depth=2
    )
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags, categories).suggest(
            ["thong leotard"], max_depth=2
        )
    } == {"highleg leotard", "leotard"}

    leotard_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "leotard"
        and any(endpoint.id == "modifier_color" for endpoint in item.endpoints)
    )
    assert {item.label for item in leotard_color.endpoints[2:]} == {
        "aqua", "black", "blue", "brown", "gold", "green", "grey",
        "orange", "pink", "purple", "red", "teal", "white", "yellow",
    }

    feather_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "feathers"
    )
    assert dict(feather_color.details)["value_scope"] == "only"
    assert {item.label for item in feather_color.endpoints[2:]} == {
        "black", "blue", "green", "red", "white",
    }

    black_feathers = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "black_feathers"
    )
    assert black_feathers.target_endpoints[0].id == "foundation_black"
    assert dict(black_feathers.details)["base_tag_id"] == "feathers"

    black_feather_related = RelatedTagSuggestionService(tags).suggest(
        ["black feathers"], max_depth=1,
    )
    assert "feathers" in {item.display for item in black_feather_related}
    assert "black" not in {item.display for item in black_feather_related}

    braided_bangs_related = RelatedTagSuggestionService(tags).suggest(
        ["braided bangs"], max_depth=1,
    )
    assert {item.display for item in braided_bangs_related} == {"braid"}
    assert "front braid" not in {
        item.display for item in braided_bangs_related
    }

    long_bangs_related = RelatedTagSuggestionService(tags).suggest(
        ["long bangs"], max_depth=1,
    )
    assert not long_bangs_related

    dyed_bangs_related = RelatedTagSuggestionService(tags).suggest(
        ["dyed bangs"], max_depth=2,
    )
    assert "colored bangs" not in {
        item.display for item in dyed_bangs_related
    }

    mangekyou_related = RelatedTagSuggestionService(tags).suggest(
        ["mangekyou sharingan"], max_depth=2,
    )
    assert {item.display for item in mangekyou_related} == {
        "sharingan", "symbol in eye",
    }
    assert {
        "red eyes", "glowing eyes", "rinnegan", "mind control",
        "naruto (series)",
    }.isdisjoint(item.display for item in mangekyou_related)

    snowflake_alias_related = RelatedTagSuggestionService(tags).suggest(
        ["snowflakes-shaped pupils"], max_depth=1,
    )
    assert {item.display for item in snowflake_alias_related} == {
        "symbol-shaped pupils",
    }

    greyscale = next(
        item
        for item in expected
        if item.kind == "specificity"
        and item.source_endpoint
        and item.source_endpoint.id == "greyscale"
    )
    assert [item.id for item in greyscale.target_endpoints] == ["monochrome"]

    flower = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "flower"
    )
    assert dict(flower.details)["value_scope"] == "only"
    assert flower.endpoints[1].id == "modifier_color"
    assert {item.label for item in flower.endpoints[2:]} == {
        "black", "white", "red", "blue", "green",
        "yellow", "orange", "purple", "pink", "brown",
    }

    lips_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "lips"
    )
    assert dict(lips_color.details)["value_scope"] == "only"
    assert {item.label for item in lips_color.endpoints[2:]} == {
        "aqua", "black", "blue", "brown", "grey", "green",
        "orange", "pink", "purple", "red", "teal", "white", "yellow",
    }

    red_lips = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "red_lips"
    )
    assert red_lips.target_endpoints[0].id == "foundation_red"
    assert dict(red_lips.details)["base_tag_id"] == "lips"

    carpet_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "carpet"
    )
    assert [item.label for item in carpet_color.endpoints[2:]] == ["red"]

    white_flower = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "white_flower"
    )
    assert white_flower.target_endpoints[0].id == "foundation_white"
    assert dict(white_flower.details)["base_tag_id"] == "flower"

    gem_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "gem"
    )
    assert dict(gem_color.details)["value_scope"] == "only"
    assert {
        endpoint.label for endpoint in gem_color.endpoints[2:]
    } == {
        "aqua", "black", "blue", "brown", "green", "grey", "multicolored",
        "orange", "pink", "purple", "red", "teal", "white", "yellow",
    }
    blue_gem = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "blue_gem"
    )
    assert blue_gem.target_endpoints[0].id == "foundation_blue"
    assert dict(blue_gem.details)["base_tag_id"] == "gem"

    scrunchie_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "scrunchie"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in scrunchie_color.endpoints[2:]} == ordinary_palette

    rose_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "rose"
    )
    assert {item.label for item in rose_color.endpoints[2:]} == {
        "black", "blue", "green", "orange", "pink",
        "purple", "red", "white", "yellow",
    }

    serafuku_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "serafuku"
    )
    assert {item.label for item in serafuku_color.endpoints[2:]} == {
        "black", "blue", "brown", "green", "grey", "purple", "white",
    }

    black_serafuku = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "black_serafuku"
    )
    assert black_serafuku.target_endpoints[0].id == "foundation_black"
    assert dict(black_serafuku.details)["base_tag_id"] == "serafuku"

    chain_material = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "chain"
    )
    assert chain_material.endpoints[1].id == "modifier_material"
    assert {item.label for item in chain_material.endpoints[2:]} == {"gold"}

    gold_chain = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "gold_chain"
    )
    assert gold_chain.target_endpoints[0].id == "gold"
    assert dict(gold_chain.details)["base_tag_id"] == "chain"

    bodysuit_material = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "bodysuit"
        and item.endpoints[1].id == "modifier_material"
    )
    assert {item.label for item in bodysuit_material.endpoints[2:]} == {"latex"}

    latex_bodysuit = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "latex_bodysuit"
    )
    assert latex_bodysuit.target_endpoints[0].id == "foundation_latex"
    assert dict(latex_bodysuit.details)["base_tag_id"] == "bodysuit"

    red_moon = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "red_moon"
    )
    assert red_moon.target_endpoints[0].id == "foundation_red"
    assert dict(red_moon.details)["base_tag_id"] == "moon"

    grey_border = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "grey_border"
    )
    assert grey_border.target_endpoints[0].id == "grey"
    assert dict(grey_border.details)["base_tag_id"] == "border"

    purple_umbrella = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "purple_umbrella"
    )
    assert purple_umbrella.target_endpoints[0].id == "purple"
    assert dict(purple_umbrella.details)["base_tag_id"] == "umbrella"

    pink_pajamas = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "pink_pajamas"
    )
    assert pink_pajamas.target_endpoints[0].id == "pink"
    assert dict(pink_pajamas.details)["base_tag_id"] == "pajamas"

    pajamas_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "pajamas"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in pajamas_color.endpoints[2:]} == ordinary_palette

    tabard_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "tabard"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in tabard_color.endpoints[2:]} == {"blue"}

    blue_tabard = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "blue_tabard"
    )
    assert blue_tabard.target_endpoints[0].id == "foundation_blue"
    assert dict(blue_tabard.details)["base_tag_id"] == "tabard"

    blue_pajamas = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "blue_pajamas"
    )
    assert blue_pajamas.target_endpoints[0].id == "foundation_blue"
    assert dict(blue_pajamas.details)["base_tag_id"] == "pajamas"

    fire_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "fire"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in fire_color.endpoints[2:]} == {
        "blue", "green", "purple",
    }

    purple_fire = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "purple_fire"
    )
    assert purple_fire.target_endpoints[0].id == "purple"
    assert dict(purple_fire.details)["base_tag_id"] == "fire"

    garter_belt_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "garter_belt"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in garter_belt_color.endpoints[2:]} == {
        "black", "white",
    }

    black_garter_belt = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "black_garter_belt"
    )
    assert black_garter_belt.target_endpoints[0].id == "foundation_black"
    assert dict(black_garter_belt.details)["base_tag_id"] == "garter_belt"

    mirror_selfie = next(
        item
        for item in expected
        if item.kind == "specificity"
        and item.source_endpoint
        and item.source_endpoint.id == "mirror_selfie"
    )
    assert [item.id for item in mirror_selfie.target_endpoints] == ["selfie"]

    two_sided_headwear = next(
        item
        for item in expected
        if item.kind == "specificity"
        and item.source_endpoint
        and item.source_endpoint.id == "two_sided_headwear"
    )
    assert [item.id for item in two_sided_headwear.target_endpoints] == [
        "two_sided_fabric"
    ]

    bowtie_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "bowtie"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in bowtie_color.endpoints[2:]} == {
        "aqua", "black", "blue", "brown", "green", "grey", "multicolored",
        "orange", "pink", "purple", "red", "teal", "two-tone", "white", "yellow",
    }

    bowtie_pattern = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "bowtie"
        and item.endpoints[1].id == "modifier_pattern"
    )
    assert {item.label for item in bowtie_pattern.endpoints[2:]} == {
        "camouflage", "plaid", "striped",
    }

    camouflage_bowtie = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "camouflage_bowtie"
    )
    assert camouflage_bowtie.target_endpoints[0].id == "camouflage"
    assert dict(camouflage_bowtie.details)["base_tag_id"] == "bowtie"
    assert dict(camouflage_bowtie.details)["modifier_dimension_id"] == (
        "modifier_pattern"
    )

    multicolored_bowtie = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "multicolored_bowtie"
    )
    assert multicolored_bowtie.target_endpoints[0].id == "multicolored"
    assert dict(multicolored_bowtie.details)["base_tag_id"] == "bowtie"
    assert dict(multicolored_bowtie.details)["modifier_dimension_id"] == (
        "modifier_color"
    )

    glass_bottle = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "glass_bottle"
    )
    assert glass_bottle.target_endpoints[0].id == "glass"
    assert dict(glass_bottle.details)["base_tag_id"] == "bottle"

    large_pectorals = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "large_pectorals"
    )
    assert large_pectorals.target_endpoints[0].id == "large"
    assert dict(large_pectorals.details)["base_tag_id"] == "pectorals"

    playing_instrument = next(
        item
        for item in expected
        if item.kind == "entailment"
        and item.source_endpoint
        and item.source_endpoint.id == "playing_instrument"
    )
    assert [item.id for item in playing_instrument.target_endpoints] == [
        "instrument"
    ]

    round_teeth = next(
        item
        for item in expected
        if item.kind == "entailment"
        and item.source_endpoint
        and item.source_endpoint.id == "round_teeth"
    )
    assert [item.id for item in round_teeth.target_endpoints] == [
        "upper_teeth_only", "open_mouth", "smile",
    ]

    onee_shota = next(
        item
        for item in expected
        if item.kind == "entailment"
        and item.source_endpoint
        and item.source_endpoint.id == "onee_shota"
    )
    assert [item.id for item in onee_shota.target_endpoints] == [
        "shota", "age_difference", "hetero",
    ]

    mountainous_horizon = next(
        item
        for item in expected
        if item.kind == "specificity"
        and item.source_endpoint
        and item.source_endpoint.id == "mountainous_horizon"
    )
    assert [item.id for item in mountainous_horizon.target_endpoints] == [
        "horizon"
    ]

    sash_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "sash"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in sash_color.endpoints[2:]} == ordinary_palette

    sash_pattern = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "sash"
        and item.endpoints[1].id == "modifier_pattern"
    )
    assert {item.label for item in sash_pattern.endpoints[2:]} == {"checkered"}

    red_sash = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "red_sash"
    )
    assert red_sash.target_endpoints[0].id == "foundation_red"
    assert dict(red_sash.details)["base_tag_id"] == "sash"

    bodysuit_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "bodysuit"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in bodysuit_color.endpoints[2:]} == ordinary_palette | {'multicolored', 'two-tone'}

    white_bodysuit = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "white_bodysuit"
    )
    assert white_bodysuit.target_endpoints[0].id == "foundation_white"
    assert dict(white_bodysuit.details)["base_tag_id"] == "bodysuit"

    robe_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "robe"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in robe_color.endpoints[2:]} == {
        "aqua", "black", "blue", "brown", "green", "grey", "orange",
        "pink", "purple", "red", "teal", "white", "yellow",
    }

    butterfly_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "butterfly"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in butterfly_color.endpoints[2:]} == {
        "aqua", "black", "blue", "brown", "green", "grey", "orange",
        "pink", "purple", "red", "teal", "white", "yellow",
    }

    large_syringe = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "large_syringe"
    )
    assert large_syringe.target_endpoints[0].id == "large"
    assert dict(large_syringe.details)["base_tag_id"] == "syringe"

    humming = next(
        item
        for item in expected
        if item.kind == "entailment"
        and item.source_endpoint
        and item.source_endpoint.id == "humming"
    )
    assert [item.id for item in humming.target_endpoints] == ["musical_note"]

    corset_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "corset"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in corset_color.endpoints[2:]} == ordinary_palette

    trigger_discipline = next(
        item
        for item in expected
        if item.kind == "specificity"
        and item.source_endpoint
        and item.source_endpoint.id == "trigger_discipline"
    )
    assert [item.id for item in trigger_discipline.target_endpoints] == [
        "holding_gun"
    ]

    nervous_smile = next(
        item
        for item in expected
        if item.kind == "entailment"
        and item.source_endpoint
        and item.source_endpoint.id == "nervous_smile"
    )
    assert [item.id for item in nervous_smile.target_endpoints] == ["nervous"]

    white_corset = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "white_corset"
    )
    assert white_corset.target_endpoints[0].id == "foundation_white"
    assert dict(white_corset.details)["base_tag_id"] == "corset"

    iron_cross = next(
        item
        for item in expected
        if item.kind == "specificity"
        and item.source_endpoint
        and item.source_endpoint.id == "iron_cross"
    )
    assert [item.id for item in iron_cross.target_endpoints] == ["cross_patty"]

    armband_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "armband"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in armband_color.endpoints[2:]} == ordinary_palette

    blue_armband = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "blue_armband"
    )
    assert blue_armband.target_endpoints[0].id == "foundation_blue"
    assert dict(blue_armband.details)["base_tag_id"] == "armband"

    muzzle_flash = next(
        item
        for item in expected
        if item.kind == "entailment"
        and item.source_endpoint
        and item.source_endpoint.id == "muzzle_flash"
    )
    assert [item.id for item in muzzle_flash.target_endpoints] == [
        "gun", "firing",
    ]

    slime_girl = next(
        item
        for item in expected
        if item.kind == "entailment"
        and item.source_endpoint
        and item.source_endpoint.id == "slime_girl"
    )
    assert [item.id for item in slime_girl.target_endpoints] == [
        "slime_substance",
    ]

    related = RelatedTagSuggestionService(tags).suggest(
        ["blue overalls"], max_depth=1,
    )
    assert "overalls" in {item.display for item in related}
    assert "blue" not in {item.display for item in related}

    bracelet_material = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "bracelet"
        and item.endpoints[1].id == "modifier_material"
    )
    assert {item.label for item in bracelet_material.endpoints[2:]} == {"gold"}

    gold_bracelet = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "gold_bracelet"
    )
    assert gold_bracelet.target_endpoints[0].id == "gold"
    assert dict(gold_bracelet.details)["base_tag_id"] == "bracelet"

    sky_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "sky"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in sky_color.endpoints[2:]} == {
        "black", "blue", "grey", "orange", "pink", "purple", "red",
        "white", "yellow",
    }

    orange_sky = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "orange_sky"
    )
    assert orange_sky.target_endpoints[0].id == "orange"
    assert dict(orange_sky.details)["base_tag_id"] == "sky"

    gold_related = RelatedTagSuggestionService(tags).suggest(
        ["gold bracelet"], max_depth=1,
    )
    assert "bracelet" in {item.display for item in gold_related}
    assert "gold" not in {item.display for item in gold_related}

    gold_chain_related = RelatedTagSuggestionService(tags).suggest(
        ["gold chain"], max_depth=1,
    )
    assert "chain" in {item.display for item in gold_chain_related}
    assert "gold" not in {item.display for item in gold_chain_related}

    latex_related = RelatedTagSuggestionService(tags).suggest(
        ["latex bodysuit"], max_depth=1,
    )
    assert "bodysuit" in {item.display for item in latex_related}
    assert "latex" not in {item.display for item in latex_related}

    red_moon_related = RelatedTagSuggestionService(tags).suggest(
        ["red moon"], max_depth=1,
    )
    assert "moon" in {item.display for item in red_moon_related}
    assert "red" not in {item.display for item in red_moon_related}

    grey_border_related = RelatedTagSuggestionService(tags).suggest(
        ["grey border"], max_depth=1,
    )
    assert "border" in {item.display for item in grey_border_related}
    assert "grey" not in {item.display for item in grey_border_related}

    compound_related_service = RelatedTagSuggestionService(tags)
    for compound, base, detached in (
        ("pink border", "border", "pink"),
        ("blue border", "border", "blue"),
        ("red border", "border", "red"),
        ("yellow border", "border", "yellow"),
        ("brown border", "border", "brown"),
        ("black umbrella", "umbrella", "black"),
        ("black bandeau", "bandeau", "black"),
        ("black scales", "scales", "black"),
        ("blue bandana", "bandana", "blue"),
        ("white bandeau", "bandeau", "white"),
        ("blue shawl", "shawl", "blue"),
        ("black babydoll", "babydoll", "black"),
        ("two-tone sports bra", "sports bra", "two-tone"),
        ("blue umbrella", "umbrella", "blue"),
        ("pink umbrella", "umbrella", "pink"),
        ("white sarong", "sarong", "white"),
        ("blue sarong", "sarong", "blue"),
        ("white romper", "romper", "white"),
        ("white garter straps", "garter straps", "white"),
        ("white snake", "snake", "white"),
        ("blue tunic", "tunic", "blue"),
        ("purple neckerchief", "neckerchief", "purple"),
        ("purple ascot", "ascot", "purple"),
        ("white umbrella", "umbrella", "white"),
        ("green tunic", "tunic", "green"),
        ("red cross", "cross", "red"),
        ("blue tabard", "tabard", "blue"),
        ("blue pajamas", "pajamas", "blue"),
        ("red track suit", "track suit", "red"),
        ("orange jumpsuit", "jumpsuit", "orange"),
        ("black male swimwear", "male swimwear", "black"),
        ("red bandeau", "bandeau", "red"),
        ("red carpet", "carpet", "red"),
        ("fur cuffs", "cuffs", "fur"),
        ("orange goggles", "goggles", "orange"),
        ("black wristband", "wristband", "black"),
        ("white towel", "towel", "white"),
        ("white wristband", "wristband", "white"),
        ("aqua ribbon", "ribbon", "aqua"),
        ("black ribbon", "ribbon", "black"),
        ("blue ribbon", "ribbon", "blue"),
        ("brown ribbon", "ribbon", "brown"),
        ("green ribbon", "ribbon", "green"),
        ("grey ribbon", "ribbon", "grey"),
        ("orange ribbon", "ribbon", "orange"),
        ("pink ribbon", "ribbon", "pink"),
        ("purple ribbon", "ribbon", "purple"),
        ("red ribbon", "ribbon", "red"),
        ("white ribbon", "ribbon", "white"),
        ("yellow ribbon", "ribbon", "yellow"),
        ("plaid ribbon", "ribbon", "plaid"),
        ("polka dot ribbon", "ribbon", "polka dot"),
        ("striped ribbon", "ribbon", "striped"),
        ("two-tone ribbon", "ribbon", "two-tone"),
        ("long ribbon", "ribbon", "long"),
        ("black gloves", "gloves", "black"),
        ("gold gloves", "gloves", "gold"),
        ("lace gloves", "gloves", "lace"),
        ("latex gloves", "gloves", "latex"),
        ("leather gloves", "gloves", "leather"),
        ("multicolored gloves", "gloves", "multicolored"),
        ("striped gloves", "gloves", "striped"),
        ("two-tone gloves", "multicolored gloves", "two-tone"),
        ("see-through gloves", "gloves", "see-through"),
        ("torn gloves", "gloves", "torn"),
        ("black shoes", "shoes", "black"),
        ("black boots", "boots", "black"),
        ("leather boots", "boots", "leather"),
        ("aqua hat", "hat", "aqua"),
        ("black hat", "hat", "black"),
        ("blue hat", "hat", "blue"),
        ("brown hat", "hat", "brown"),
        ("green hat", "hat", "green"),
        ("grey hat", "hat", "grey"),
        ("orange hat", "hat", "orange"),
        ("pink hat", "hat", "pink"),
        ("purple hat", "hat", "purple"),
        ("red hat", "hat", "red"),
        ("white hat", "hat", "white"),
        ("yellow hat", "hat", "yellow"),
        ("large hat", "hat", "large"),
    ):
        related = compound_related_service.suggest(
            [compound], max_depth=1,
        )
        displays = {item.display for item in related}
        assert base in displays
        assert detached not in displays

    garter_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "garter_straps"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in garter_color.endpoints[2:]} == ordinary_palette

    towel_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "towel"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in towel_color.endpoints[2:]} == {"white"}

    wristband_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "wristband"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in wristband_color.endpoints[2:]} == ordinary_palette

    ribbon_policies = {
        item.endpoints[1].id: {endpoint.label for endpoint in item.endpoints[2:]}
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "ribbon"
    }
    assert ribbon_policies == {
        "modifier_color": {
            "aqua", "black", "blue", "brown", "green", "grey",
            "orange", "pink", "purple", "red", "teal", "white", "yellow",
        },
        "modifier_pattern": {"plaid", "polka dot", "striped", "two-tone"},
        "modifier_size": {"long"},
    }

    glove_policies = {
        item.endpoints[1].id: {endpoint.label for endpoint in item.endpoints[2:]}
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "gloves"
    }
    assert glove_policies == {
        "modifier_color": {
            "aqua", "black", "blue", "brown", "gold", "green", "grey",
            "orange", "pink", "purple", "red", "teal", "white", "yellow",
        },
        "modifier_material": {"lace", "latex", "leather"},
        "modifier_pattern": {"multicolored", "striped", "two-tone"},
        "modifier_state": {"see-through", "torn"},
    }

    shoe_policies = {
        item.endpoints[1].id: {endpoint.label for endpoint in item.endpoints[2:]}
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "shoes"
    }
    assert shoe_policies == {"modifier_color": ordinary_palette}
    boot_policies = {
        item.endpoints[1].id: {endpoint.label for endpoint in item.endpoints[2:]}
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "boots"
    }
    assert boot_policies == {
        "modifier_color": ordinary_palette,
        "modifier_material": {"leather"},
    }

    hat_policies = {
        item.endpoints[1].id: {endpoint.label for endpoint in item.endpoints[2:]}
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "hat"
    }
    assert hat_policies == {
        "modifier_color": {
            "aqua", "black", "blue", "brown", "green", "grey",
            "orange", "pink", "purple", "red", "teal", "white", "yellow",
        },
        "modifier_size": {"large"},
    }

    shirt_policies = {
        item.endpoints[1].id: {endpoint.label for endpoint in item.endpoints[2:]}
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "shirt"
    }
    assert shirt_policies == {
        "modifier_color": {
            "aqua", "black", "blue", "brown", "green", "grey",
            "orange", "pink", "purple", "red", "teal", "white", "yellow",
        },
        "modifier_material": {"denim"},
        "modifier_pattern": {
            "camouflage", "checkered", "multicolored", "plaid",
            "polka dot", "striped", "two-tone",
        },
        "modifier_state": {"tight clothes", "torn"},
        "length": {"long"},
    }
    undershirt_policies = {
        item.endpoints[1].id: {endpoint.label for endpoint in item.endpoints[2:]}
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "undershirt"
    }
    assert undershirt_policies == {"modifier_color": {"black"}}

    bowl_hat_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["bowl hat"], max_depth=1,
        )
    }
    assert {"bowl", "object on head"} <= bowl_hat_related
    assert {"hat", "bowler hat"}.isdisjoint(bowl_hat_related)

    hard_hat_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["hard hat"], max_depth=1,
        )
    }
    assert "helmet" in hard_hat_related
    assert "hat" not in hard_hat_related

    mini_top_hat_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["mini top hat"], max_depth=1,
        )
    }
    assert {"mini hat", "top hat"} <= mini_top_hat_related

    holding_hat_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["holding unworn hat"], max_depth=1,
        )
    }
    assert {"holding", "unworn hat"} <= holding_hat_related

    hat_flower_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["hat flower"], max_depth=1,
        )
    }
    assert {"hat ornament", "flower"} <= hat_flower_related

    winged_hat_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["winged hat"], max_depth=1,
        )
    }
    assert "hat" in winged_hat_related
    assert "wings" not in winged_hat_related

    for ornament, detached in (
        ("crescent hat ornament", "crescent"),
        ("star hat ornament", "starry sky"),
        ("butterfly hat ornament", "butterfly"),
        ("food-themed hat ornament", "food"),
        ("leaf hat ornament", "leaf"),
        ("skull hat ornament", "skull"),
    ):
        ornament_related = {
            item.display
            for item in RelatedTagSuggestionService(tags).suggest(
                [ornament], max_depth=1,
            )
        }
        assert "hat ornament" in ornament_related
        assert detached not in ornament_related

    missing_headwear_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["missing headwear"], max_depth=1,
        )
    }
    assert {"hat", "unworn headwear"}.isdisjoint(missing_headwear_related)

    pointy_hat_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["pointy hat"], max_depth=1,
        )
    }
    assert "hat" in pointy_hat_related
    assert {"witch hat", "wizard hat", "party hat"}.isdisjoint(
        pointy_hat_related
    )

    high_heel_boots_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["high heel boots"], max_depth=1,
        )
    }
    assert {"boots", "high heels"} <= high_heel_boots_related

    holding_shoes_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["holding shoes"], max_depth=1,
        )
    }
    assert {"holding", "unworn shoes"} <= holding_shoes_related

    footwear_bow_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["footwear bow"], max_depth=1,
        )
    }
    assert "bow" in footwear_bow_related
    assert {"shoes", "footwear ribbon"}.isdisjoint(footwear_bow_related)

    assert "shoes" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["no shoes"], max_depth=1,
        )
    }
    shoe_soles_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["shoe soles"], max_depth=1,
        )
    }
    assert {"soles", "colored shoe soles"}.isdisjoint(shoe_soles_related)

    winged_shoes_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["winged shoes"], max_depth=1,
        )
    }
    assert "shoes" in winged_shoes_related
    assert "wings" not in winged_shoes_related

    for broad_router in ("black footwear", "platform footwear"):
        broad_related = {
            item.display
            for item in RelatedTagSuggestionService(tags).suggest(
                [broad_router], max_depth=1,
            )
        }
        assert {
            "shoes", "boots", "sandals", "slippers",
            "platform shoes", "platform boots", "platform sandals",
        }.isdisjoint(broad_related)

    adjusting_shoe_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["adjusting shoe"], max_depth=1,
        )
    }
    assert {"adjusting footwear", "shoes"} <= adjusting_shoe_related

    shoe_loss_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["shoe loss"], max_depth=2,
        )
    }
    assert {"unworn shoes", "shoes"} <= shoe_loss_related

    two_tone_glove_displays = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["two-tone gloves"], max_depth=2,
        )
    }
    assert {"multicolored gloves", "gloves"} <= two_tone_glove_displays
    assert "two-tone" not in two_tone_glove_displays

    frilled_gloves_related = RelatedTagSuggestionService(tags).suggest(
        ["frilled gloves"], max_depth=1,
    )
    assert {item.display for item in frilled_gloves_related} >= {
        "gloves", "frills",
    }

    glove_in_mouth_related = RelatedTagSuggestionService(tags).suggest(
        ["glove in mouth"], max_depth=1,
    )
    assert {item.display for item in glove_in_mouth_related} >= {
        "gloves", "mouth hold",
    }

    holding_gloves_related = RelatedTagSuggestionService(tags).suggest(
        ["holding gloves"], max_depth=1,
    )
    assert {item.display for item in holding_gloves_related} >= {
        "holding", "unworn gloves",
    }

    assert "gloves" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["no gloves"], max_depth=1,
        )
    }
    assert "gloves" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["boxing gloves"], max_depth=1,
        )
    }
    spiked_gauntlet_displays = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["spiked gauntlets"], max_depth=1,
        )
    }
    assert "gauntlets" in spiked_gauntlet_displays
    assert "gloves" not in spiked_gauntlet_displays

    frilled_ribbon_related = RelatedTagSuggestionService(tags).suggest(
        ["frilled ribbon"], max_depth=1,
    )
    assert {item.display for item in frilled_ribbon_related} >= {
        "ribbon", "frills",
    }

    ribbon_bondage_related = RelatedTagSuggestionService(tags).suggest(
        ["ribbon bondage"], max_depth=1,
    )
    ribbon_bondage_displays = {item.display for item in ribbon_bondage_related}
    assert {"bound", "ribbon"} <= ribbon_bondage_displays
    assert "bondage" not in ribbon_bondage_displays

    hair_tie_mouth_related = RelatedTagSuggestionService(tags).suggest(
        ["hair tie in mouth"], max_depth=1,
    )
    assert {"hair tie", "mouth hold"} <= {
        item.display for item in hair_tie_mouth_related
    }

    star_hair_ornament_related = RelatedTagSuggestionService(tags).suggest(
        ["star hair ornament"], max_depth=1,
    )
    star_hair_ornament_displays = {
        item.display for item in star_hair_ornament_related
    }
    assert "hair ornament" in star_hair_ornament_displays
    assert "star (symbol)" not in star_hair_ornament_displays

    hair_bow_related = RelatedTagSuggestionService(tags).suggest(
        ["hair bow"], max_depth=1,
    )
    hair_bow_displays = {item.display for item in hair_bow_related}
    assert "bow" in hair_bow_displays
    assert "hair ornament" not in hair_bow_displays

    food_ornament_related = RelatedTagSuggestionService(tags).suggest(
        ["food-themed hair ornament"], max_depth=1,
    )
    food_ornament_displays = {item.display for item in food_ornament_related}
    assert "hair ornament" in food_ornament_displays
    assert "food" not in food_ornament_displays

    romper_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "romper"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in romper_color.endpoints[2:]} == ordinary_palette

    purple_umbrella_related = RelatedTagSuggestionService(tags).suggest(
        ["purple umbrella"], max_depth=1,
    )
    assert "umbrella" in {item.display for item in purple_umbrella_related}
    assert "purple" not in {item.display for item in purple_umbrella_related}

    umbrella_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "umbrella"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in umbrella_color.endpoints[2:]} == ordinary_palette

    bandeau_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "bandeau"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in bandeau_color.endpoints[2:]} == {
        "black", "red", "white",
    }

    reviewed_compound_colors = {
        "scales": {"black"},
        "bandana": ordinary_palette,
        "shawl": ordinary_palette,
        "babydoll": ordinary_palette,
        "sarong": ordinary_palette,
        "track_suit": ordinary_palette,
        "jumpsuit": ordinary_palette,
        "male_swimwear": {"black"},
    }
    for base, colors in reviewed_compound_colors.items():
        policy = next(
            item
            for item in expected
            if item.kind == "allowed_dimension"
            and item.source_endpoint
            and item.source_endpoint.id == base
            and item.endpoints[1].id == "modifier_color"
        )
        assert {item.label for item in policy.endpoints[2:]} == colors

    sports_bra_policies = {
        item.endpoints[1].id: {endpoint.label for endpoint in item.endpoints[2:]}
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "sports_bra"
    }
    assert sports_bra_policies == {
        "modifier_color": {
            "aqua", "black", "blue", "brown", "green", "grey",
            "orange", "pink", "purple", "red", "teal", "white", "yellow",
        },
        "modifier_pattern": {"striped", "two-tone"},
        "modifier_state": {"torn"},
    }

    tunic_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "tunic"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in tunic_color.endpoints[2:]} == ordinary_palette

    unsafe_pairs = {
        ("implied_yuri", "yuri"),
        ("screen", "monitor"),
        ("condom_packet_strip", "condom"),
        ("youkai_youkai_watch", "traditional_youkai"),
        ("imminent_fellatio", "fellatio"),
        ("voice_actor", "real_life"),
        ("stuffed_shark", "shark"),
        ("spine", "spines"),
        ("head_bump", "headbutt"),
        ("mascot", "chibikemo"),
        ("skateboard", "skateboarding"),
        ("skull_mask", "skull"),
    }
    assert not any(
        item.source_endpoint
        and any(
            (item.source_endpoint.id, target.id) in unsafe_pairs
            for target in item.target_endpoints
        )
        for item in expected
    )

    pink_pajamas_related = RelatedTagSuggestionService(tags).suggest(
        ["pink pajamas"], max_depth=1,
    )
    assert "pajamas" in {item.display for item in pink_pajamas_related}
    assert "pink" not in {item.display for item in pink_pajamas_related}

    sky_related = RelatedTagSuggestionService(tags).suggest(
        ["orange sky"], max_depth=1,
    )
    assert "sky" in {item.display for item in sky_related}
    assert "orange" not in {item.display for item in sky_related}

    leggings_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "leggings"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in leggings_color.endpoints[2:]} == {
        "aqua", "black", "blue", "brown", "green", "grey", "orange",
        "pink", "purple", "red", "teal", "white", "yellow",
    }

    black_leggings = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "black_leggings"
    )
    assert black_leggings.target_endpoints[0].id == "foundation_black"
    assert dict(black_leggings.details)["base_tag_id"] == "leggings"

    spider_lily_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "spider_lily"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in spider_lily_color.endpoints[2:]} == {
        "blue", "white", "yellow",
    }

    rope_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "rope"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in rope_color.endpoints[2:]} == {
        "black", "blue", "green", "orange", "pink", "purple", "red", "white",
    }

    leggings_related = RelatedTagSuggestionService(tags).suggest(
        ["black leggings"], max_depth=1,
    )
    assert "leggings" in {item.display for item in leggings_related}
    assert "black" not in {item.display for item in leggings_related}

    rope_related = RelatedTagSuggestionService(tags).suggest(
        ["red rope"], max_depth=1,
    )
    assert "rope" in {item.display for item in rope_related}
    assert "red" not in {item.display for item in rope_related}

    purple_fire_related = RelatedTagSuggestionService(tags).suggest(
        ["purple fire"], max_depth=1,
    )
    assert "fire" in {item.display for item in purple_fire_related}
    assert "purple" not in {item.display for item in purple_fire_related}

    black_garter_related = RelatedTagSuggestionService(tags).suggest(
        ["black garter belt"], max_depth=1,
    )
    assert "garter belt" in {item.display for item in black_garter_related}
    assert "black" not in {item.display for item in black_garter_related}

    tail_color = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "tail"
        and item.endpoints[1].id == "modifier_color"
    )
    assert {item.label for item in tail_color.endpoints[2:]} == {
        "aqua", "black", "blue", "brown", "gold", "green", "grey",
        "orange", "pink", "purple", "red", "silver", "teal", "white", "yellow",
    }

    tail_pattern = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "tail"
        and item.endpoints[1].id == "modifier_pattern"
    )
    assert {item.label for item in tail_pattern.endpoints[2:]} == {
        "multicolored", "striped", "two-tone",
    }

    tail_size = next(
        item
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "tail"
        and item.endpoints[1].id == "modifier_size"
    )
    assert {item.label for item in tail_size.endpoints[2:]} == {
        "large", "long", "short",
    }

    two_tone_tail = next(
        item
        for item in expected
        if item.kind == "modifier_value"
        and item.source_endpoint
        and item.source_endpoint.id == "two_tone_tail"
    )
    assert two_tone_tail.target_endpoints[0].id == "two-tone"
    assert dict(two_tone_tail.details)["base_tag_id"] == "tail"

    tail_bell = next(
        item
        for item in expected
        if item.kind == "entailment"
        and item.source_endpoint
        and item.source_endpoint.id == "tail_bell"
    )
    assert {item.id for item in tail_bell.target_endpoints} == {
        "tail_ornament", "bell",
    }

    two_tone_tail_related = RelatedTagSuggestionService(tags).suggest(
        ["two-tone tail"], max_depth=2,
    )
    assert {"multicolored tail", "tail"} <= {
        item.display for item in two_tone_tail_related
    }
    assert "two-tone" not in {
        item.display for item in two_tone_tail_related
    }

    missing_tail_related = RelatedTagSuggestionService(tags).suggest(
        ["missing tail"], max_depth=2,
    )
    assert "tail" not in {item.display for item in missing_tail_related}

    quad_tails_related = RelatedTagSuggestionService(tags).suggest(
        ["quad tails"], max_depth=2,
    )
    assert not {"tail", "multiple tails"}.intersection(
        item.display for item in quad_tails_related
    )

    tail_ribbon_related = RelatedTagSuggestionService(tags).suggest(
        ["tail ribbon"], max_depth=1,
    )
    assert {"ribbon", "tail ornament"} <= {
        item.display for item in tail_ribbon_related
    }

    wings_policies = {
        item.endpoints[1].id: {endpoint.label for endpoint in item.endpoints[2:]}
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "wings"
    }
    assert wings_policies == {
        "modifier_color": {
            "aqua", "black", "blue", "brown", "green", "grey",
            "orange", "pink", "purple", "red", "teal", "white", "yellow",
        },
        "modifier_pattern": {"multicolored", "two-tone"},
        "modifier_state": {"torn"},
    }

    two_tone_wings_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["two-tone wings"], max_depth=2,
        )
    }
    assert {"multicolored wings", "wings"} <= two_tone_wings_related
    assert "two-tone" not in two_tone_wings_related

    assert "wings" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["missing wings"], max_depth=2,
        )
    }
    assert "wings" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["fake wings"], max_depth=1,
        )
    }
    assert "wings" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["drawn wings"], max_depth=1,
        )
    }

    winged_helmet_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["winged helmet"], max_depth=1,
        )
    }
    assert "helmet" in winged_helmet_related
    assert "wings" not in winged_helmet_related

    wing_hug_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["wing hug"], max_depth=1,
        )
    }
    assert {"hug", "wings"} <= wing_hug_related

    wing_ornament_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["wing ornament"], max_depth=1,
        )
    }
    assert "wings" in wing_ornament_related
    assert "wing piercing" not in wing_ornament_related

    pointy_ear_policies = {
        item.endpoints[1].id: {endpoint.label for endpoint in item.endpoints[2:]}
        for item in expected
        if item.kind == "allowed_dimension"
        and item.source_endpoint
        and item.source_endpoint.id == "pointy_ears"
    }
    assert pointy_ear_policies == {"modifier_size": {"long"}}

    long_pointy_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["long pointy ears"], max_depth=1,
        )
    }
    assert "pointy ears" in long_pointy_related
    assert "long" not in long_pointy_related

    lop_rabbit_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["lop rabbit ears"], max_depth=1,
        )
    }
    assert {"rabbit ears", "floppy ears"} <= lop_rabbit_related

    animal_hairband_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["animal ear hairband"], max_depth=1,
        )
    }
    assert {"hairband", "fake animal ears"} <= animal_hairband_related
    assert "animal ears" not in animal_hairband_related

    animal_piercing_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["animal ear piercing"], max_depth=1,
        )
    }
    assert {"ear piercing", "animal ears"} <= animal_piercing_related

    ear_bow_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["ear bow"], max_depth=1,
        )
    }
    assert {"ear ornament", "bow"} <= ear_bow_related

    assert "animal ears" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["drawn ears"], max_depth=2,
        )
    }
    assert "animal ears" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["no animal ears"], max_depth=2,
        )
    }

    extra_ear_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["extra ears"], max_depth=1,
        )
    }
    assert "animal ears" in extra_ear_related
    assert "multiple animal ears" not in extra_ear_related

    pokemon_ear_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["pokemon ears"], max_depth=1,
        )
    }
    assert pokemon_ear_related == {"animal ears"}

    wink_tongue_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            [";q"], max_depth=1,
        )
    }
    assert {"one eye closed", ":q"} <= wink_tongue_related

    sad_smile_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["sad smile"], max_depth=1,
        )
    }
    assert sad_smile_related == {"sad", "smile"}

    crazy_grin_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["crazy grin"], max_depth=1,
        )
    }
    assert crazy_grin_related == {"crazy eyes", "grin"}
    assert "evil grin" not in crazy_grin_related

    aroused_nosebleed_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["aroused nosebleed"], max_depth=1,
        )
    }
    assert aroused_nosebleed_related == {"aroused", "nosebleed"}
    assert "heavy breathing" not in aroused_nosebleed_related

    tehepero_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["tehepero"], max_depth=1,
        )
    }
    assert tehepero_related == {"grin", "one eye closed", "tongue out"}

    assert ":3" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["3:"], max_depth=2,
        )
    }
    assert not {"color drain", "monochrome"} & {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["turn pale"], max_depth=2,
        )
    }
    assert "monochrome" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["color drain"], max_depth=2,
        )
    }
    assert not {"smile", "emoji", "emoticon"} & {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["smiley face"], max_depth=2,
        )
    }
    assert not {"fellatio", "oral"} & {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            [":>="], max_depth=2,
        )
    }

    rainbow_eye_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["rainbow eyes"], max_depth=1,
        )
    }
    assert "multicolored eyes" in rainbow_eye_related
    assert "rainbow" not in rainbow_eye_related

    two_tone_eye_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["two-tone eyes"], max_depth=1,
        )
    }
    assert two_tone_eye_related == {"multicolored eyes"}

    akanbe_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["akanbe"], max_depth=1,
        )
    }
    assert akanbe_related == {"eyelid pull", "tongue out"}

    missing_eye_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["missing eye"], max_depth=1,
        )
    }
    assert missing_eye_related == {"one-eyed"}
    assert {"partially blind", "artificial eye"}.isdisjoint(
        missing_eye_related
    )

    mechanical_eye_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["single mechanical eye"], max_depth=1,
        )
    }
    assert mechanical_eye_related == {"artificial eye"}
    assert {"prosthesis", "cyborg", "lens eye"}.isdisjoint(
        mechanical_eye_related
    )

    crossed_eye_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["cross-eyed"], max_depth=1,
        )
    }
    assert crossed_eye_related == {"asymmetrical eyes"}
    assert "wall-eyed" not in crossed_eye_related

    glowing_eye_related = {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["glowing eye"], max_depth=1,
        )
    }
    assert glowing_eye_related == {"glowing"}
    assert "glowing eyes" not in glowing_eye_related

    assert tags.find("light blue eyes").display == "pale blue eyes"
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["light blue eyes"], max_depth=1,
        )
    } == {"blue eyes"}
    assert not {
        "looking to the side", "looking back", "looking at viewer", "looking ahead",
    } & {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["sideways glance"], max_depth=1,
        )
    }
    assert not {"extra eyes", "third eye"} & {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["extra pupils"], max_depth=1,
        )
    }
    assert not {"unconscious", "exhausted", "x-shaped pupils"} & {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["x x"], max_depth=1,
        )
    }
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["red lips"], max_depth=1,
        )
    } == {"lips"}
    assert not RelatedTagSuggestionService(tags).suggest(
        ["mouth focus"], max_depth=2,
    )
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["sneer"], max_depth=1,
        )
    } == {"disdain", "smile"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["partially shaded face"], max_depth=1,
        )
    } == {"shaded face"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["kubrick stare"], max_depth=1,
        )
    } == {"looking at viewer"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["arm cannon"], max_depth=1,
        )
    } == {"gun"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["double biceps pose"], max_depth=1,
        )
    } == {"biceps", "flexing"}
    assert not {"flexing", "biceps", "double biceps pose"} & {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["arm cannon"], max_depth=2,
        )
    }
    assert "arm cannon" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["double biceps pose"], max_depth=2,
        )
    }
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["pillow hug"], max_depth=1,
        )
    } == {"hugging object"}
    assert "hug" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["pillow hug"], max_depth=2,
        )
    }
    assert not RelatedTagSuggestionService(tags).suggest(
        ["finger gun"], max_depth=2,
    )
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["condom in mouth"], max_depth=1,
        )
    } == {"condom", "mouth hold"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["bunny ears prank"], max_depth=1,
        )
    } == {"v"}
    assert "rabbit pose" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["bunny ears prank"], max_depth=2,
        )
    }
    for ambiguous_router in (
        "arm between legs",
        "hands on own breasts",
        "hands on ass",
        "hands in hair",
        "hand on leg",
        "hand on forehead",
    ):
        assert not RelatedTagSuggestionService(tags).suggest(
            [ambiguous_router], max_depth=2,
        )
    assert not RelatedTagSuggestionService(tags).suggest(
        ["hand on wall"], max_depth=2,
    )
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["flower eyepatch"], max_depth=1,
        )
    } == {"eyepatch", "flower"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["flower over eye"], max_depth=1,
        )
    } == {"flower", "one eye covered"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["one arm handstand"], max_depth=1,
        )
    } == {"handstand"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["pigeon pose"], max_depth=1,
        )
    } == {"split", "yoga"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["arrow through heart"], max_depth=1,
        )
    } == {"heart"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["shared speech bubble"], max_depth=1,
        )
    } == {"speech bubble"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["ocean"], max_depth=1,
        )
    } == {"outdoors", "water"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["flower field"], max_depth=1,
        )
    } == {"field", "flower", "outdoors"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["floating island"], max_depth=1,
        )
    } == {"island", "sky"}
    assert "floating" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["floating island"], max_depth=2,
        )
    }
    assert not RelatedTagSuggestionService(tags).suggest(
        ["japan"], max_depth=2,
    )
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["tokyo (city)"], max_depth=1,
        )
    } == {"city"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["mount fuji"], max_depth=1,
        )
    } == {"japan", "mountain", "volcano"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["rei no pool"], max_depth=1,
        )
    } == {"indoors", "pool"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["bookstore"], max_depth=1,
        )
    } == {"shop"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["tavern"], max_depth=1,
        )
    } == {"bar (place)"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["school gym"], max_depth=1,
        )
    } == {"indoors"}
    assert not RelatedTagSuggestionService(tags).suggest(
        ["ferris wheel"], max_depth=2,
    )
    assert not RelatedTagSuggestionService(tags).suggest(
        ["indoors"], max_depth=2,
    )
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["holding sword"], max_depth=2,
        )
    } == {"sword", "weapon"}
    assert "holding" not in {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["holding sword"], max_depth=2,
        )
    }
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["holding food"], max_depth=1,
        )
    } == {"food"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["holding removed eyewear"], max_depth=1,
        )
    } == {"unworn eyewear"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["holding unworn clothes"], max_depth=1,
        )
    } == {"unworn clothes"}
    assert {
        item.display
        for item in RelatedTagSuggestionService(tags).suggest(
            ["holding guitar"], max_depth=2,
        )
    } == {"guitar", "instrument"}
    for holding_router in (
        "holding leg", "holding head", "holding hair", "holding clothes",
    ):
        assert not RelatedTagSuggestionService(tags).suggest(
            [holding_router], max_depth=2,
        )
    for scoped_contact in (
        "holding hands", "holding another's wrist", "holding behind back",
        "holding breath", "holding weapon behind back", "holding detached head",
    ):
        assert not RelatedTagSuggestionService(tags).suggest(
            [scoped_contact], max_depth=2,
        )
    for compound, detached in (
        ("aqua eyes", "aqua"),
        ("blue eyes", "blue"),
        ("red eyes", "red"),
        ("white eyes", "white"),
        ("aqua pupils", "aqua"),
        ("green pupils", "green"),
        ("aqua lips", "aqua"),
        ("black lips", "black"),
        ("red lips", "red"),
        ("white lips", "white"),
        ("yellow lips", "yellow"),
    ):
        assert detached not in {
            item.display
            for item in RelatedTagSuggestionService(tags).suggest(
                [compound], max_depth=1,
            )
        }

    held_sources = {
        "mouth_hold",
        "knife",
        "staff",
        "shield",
        "water_drop",
        "spaghetti_strap",
        "camera",
        "cable",
        "electricity",
        "battle",
        "facing_another",
        "teapot",
        "gameplay_mechanics",
        "monitor",
        "handheld_game_console",
    }
    assert not any(
        item.kind == "specificity"
        and item.source_endpoint
        and item.source_endpoint.id in held_sources
        for item in expected
    )

    shipped = RelationshipStore(DEFAULTS / "relationships.json")
    for relationship in expected:
        current = shipped.relationships[relationship.id]
        assert dict(current.details)["default_compiler"] == REVIEWED_TAG_SEMANTICS_COMPILER


def test_reviewed_semantic_audit_rejects_markup_and_duplicate_decisions(tmp_path):
    source = {
        "schema_version": 1,
        "cohort_id": "bad",
        "reviewed_at": "2026-08-11T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {"tag": "one", "category": "objects", "notes": "[[Copied wiki markup]] is not a reviewed summary."},
            {"tag": "one", "category": "objects", "notes": "This repeats the same canonical Tag decision."},
        ],
    }
    (tmp_path / "bad.json").write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="copied markup|duplicates"):
        load_reviewed_tag_semantic_audits(tmp_path)


def test_reviewed_semantic_audit_rejects_unsupported_per_decision_evidence(tmp_path):
    source = {
        "schema_version": 1,
        "cohort_id": "bad-evidence",
        "reviewed_at": "2026-08-13T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "one",
                "category": "objects",
                "notes": "A synthetic concept with an unsupported evidence classification.",
                "research_basis": {
                    "kind": "mere_occurrence",
                    "name": "Unreviewed import",
                    "version": "test",
                    "summary": "Frequency alone must not become semantic authority for this concept.",
                },
            }
        ],
    }
    (tmp_path / "bad-evidence.json").write_text(
        json.dumps(source), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="incomplete per-decision research basis"):
        load_reviewed_tag_semantic_audits(tmp_path)


def test_reviewed_semantic_compiler_adds_a_missing_tag_with_stable_identity(tmp_path):
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    source = {
        "schema_version": 1,
        "cohort_id": "missing-tag-fixture",
        "reviewed_at": "2026-08-12T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "reviewed missing fixture",
                "id": "reviewed_missing_fixture",
                "add": True,
                "aliases": ["missing fixture alias"],
                "category": "objects",
                "notes": "A synthetic missing Tag used to verify deterministic reviewed additions.",
                "research_basis": {
                    "kind": "reviewed_local_concept",
                    "name": "Synthetic local review",
                    "version": "test-v1",
                    "summary": "A synthetic reviewed example establishes this local concept without an external page.",
                },
            }
        ],
    }
    (audit_dir / "missing.json").write_text(json.dumps(source), encoding="utf-8")

    compilation = compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)
    by_name = {
        normalize_tag(str(item.get("display") or "")): item
        for item in compilation.payload["tags"]
    }
    added = by_name["reviewed missing fixture"]
    assert added["id"] == "reviewed_missing_fixture"
    assert added["aliases"] == ["missing fixture alias"]
    assert added["category"] == "objects"
    assert added["notes"] == source["decisions"][0]["notes"]
    assert compilation.decision_count == 1
    assert compilation.addition_count == 1
    assert any(
        item.get("source") == "CollectiGen reviewed Tag semantic audit"
        and item.get("research_kind") == "reviewed_local_concept"
        and item.get("research_url") == ""
        and item.get("research_summary")
        and item.get("reviewed_fields")
        == ["identity", "aliases", "notes", "category"]
        for item in added["provenance"]
    )


def test_reviewed_semantic_compiler_adds_aliases_without_replacing_existing_ones(
    tmp_path,
):
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    path = audit_dir / "alias.json"
    source = {
        "schema_version": 1,
        "cohort_id": "existing-alias-fixture",
        "reviewed_at": "2026-08-13T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "phone",
                "category": "objects",
                "notes": "A synthetic reviewed phone meaning used to verify additive aliases.",
                "add_aliases": ["handset fixture"],
            }
        ],
    }
    path.write_text(json.dumps(source), encoding="utf-8")

    compilation = compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)
    phone = next(
        item for item in compilation.payload["tags"] if item["display"] == "phone"
    )
    assert "handset fixture" in phone["aliases"]
    assert "aliases" in phone["provenance"][-1]["reviewed_fields"]

    source["decisions"][0]["add_aliases"] = ["paper"]
    path.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="owned by stable ID"):
        compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)


def test_reviewed_semantic_compiler_removes_reviewed_invalid_aliases(tmp_path):
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    path = audit_dir / "remove-alias.json"
    source = {
        "schema_version": 1,
        "cohort_id": "remove-alias-fixture",
        "reviewed_at": "2026-08-17T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "phone",
                "category": "objects",
                "notes": (
                    "A synthetic reviewed phone meaning used to verify "
                    "removal of a semantically incorrect alias."
                ),
                "remove_aliases": ["電話機"],
            },
            {
                "tag": "fixture telephone machine",
                "id": "fixture_telephone_machine",
                "add": True,
                "aliases": ["電話機"],
                "category": "objects",
                "notes": (
                    "A synthetic reviewed identity used to verify that a "
                    "removed alias can be reassigned in one audit."
                ),
            },
        ],
    }
    path.write_text(json.dumps(source), encoding="utf-8")

    compilation = compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)
    phone = next(
        item
        for item in compilation.payload["tags"]
        if item["display"] == "phone"
    )
    reassigned = next(
        item
        for item in compilation.payload["tags"]
        if item["display"] == "fixture telephone machine"
    )
    assert "電話機" not in phone["aliases"]
    assert reassigned["aliases"] == ["電話機"]
    assert "aliases" in phone["provenance"][-1]["reviewed_fields"]

    source["decisions"][0]["remove_aliases"] = ["電話機", "電話機"]
    path.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid removed aliases"):
        compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)


def test_reviewed_semantic_compiler_removes_stale_inline_implication(tmp_path):
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    path = audit_dir / "remove-inline-implies.json"
    source = {
        "schema_version": 1,
        "cohort_id": "remove-inline-implies-fixture",
        "reviewed_at": "2026-08-14T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "kemonomimi with human",
                "category": "subject_relationship",
                "notes": (
                    "A synthetic reviewed participant grouping used to verify "
                    "removal of one stale inline implication."
                ),
                "remove_inline_implies": ["interspecies"],
            }
        ],
    }
    path.write_text(json.dumps(source), encoding="utf-8")

    compilation = compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)
    record = next(
        item
        for item in compilation.payload["tags"]
        if item["display"] == "kemonomimi with human"
    )
    assert "implies" not in record["relations"]
    assert "relations" in record["provenance"][-1]["reviewed_fields"]

    source["decisions"][0]["remove_inline_implies"] = [
        "interspecies", "interspecies",
    ]
    path.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid removed inline implications"):
        compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)


def test_reviewed_semantic_compiler_removes_stale_inline_conflict(tmp_path):
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    path = audit_dir / "remove-inline-conflict.json"
    source = {
        "schema_version": 1,
        "cohort_id": "remove-inline-conflict-fixture",
        "reviewed_at": "2026-08-17T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "uncensored",
                "category": "uncensored",
                "notes": (
                    "A synthetic reviewed state used to verify removal of "
                    "one stale inline conflict and its projection provenance."
                ),
                "remove_inline_conflicts": ["censored"],
            }
        ],
    }
    path.write_text(json.dumps(source), encoding="utf-8")

    compilation = compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)
    record = next(
        item
        for item in compilation.payload["tags"]
        if item["display"] == "uncensored"
    )
    assert "censored" not in record["relations"]["conflicts"]
    assert all(
        item.get("target_id") != "censored"
        for item in record["relations"]["constraint_provenance"]
    )
    assert "relations" in record["provenance"][-1]["reviewed_fields"]

    source["decisions"][0]["remove_inline_conflicts"] = [
        "censored", "censored",
    ]
    path.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid removed inline conflicts"):
        compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)


def test_reviewed_semantic_compiler_removes_stale_inline_parent(tmp_path):
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    path = audit_dir / "remove-inline-parent.json"
    source = {
        "schema_version": 1,
        "cohort_id": "remove-inline-parent-fixture",
        "reviewed_at": "2026-08-16T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "backlighting",
                "category": "lighting",
                "notes": "Synthetic reviewed lighting used to clear a stale parent.",
                "remove_inline_parent": "light",
            }
        ],
    }
    path.write_text(json.dumps(source), encoding="utf-8")

    compilation = compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)
    record = next(
        item
        for item in compilation.payload["tags"]
        if item["display"] == "backlighting"
    )
    assert "parent" not in record["relations"]
    assert "relations" in record["provenance"][-1]["reviewed_fields"]

    source["decisions"][0]["remove_inline_parent"] = "backlighting"
    path.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid removed inline parent"):
        compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)


def test_reviewed_semantic_compiler_replaces_exact_inline_parent(tmp_path):
    defaults = tmp_path / "defaults"
    defaults.mkdir()
    for name in (
        "categories.json",
        "community_tags.json",
        "foundation_tags.json",
        "promoted_tags.json",
    ):
        (defaults / name).write_bytes((DEFAULTS / name).read_bytes())
    promoted = json.loads((defaults / "promoted_tags.json").read_text(encoding="utf-8"))
    bokeh = next(item for item in promoted["tags"] if item["display"] == "bokeh")
    bokeh["relations"]["parent"] = "blurry"
    (defaults / "promoted_tags.json").write_text(
        json.dumps(promoted, ensure_ascii=False), encoding="utf-8",
    )
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    path = audit_dir / "replace-inline-parent.json"
    source = {
        "schema_version": 1,
        "cohort_id": "replace-inline-parent-fixture",
        "reviewed_at": "2026-08-18T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "bokeh",
                "category": "blur",
                "notes": (
                    "Synthetic reviewed bokeh used to replace one stale inline "
                    "parent with the direct reviewed parent."
                ),
                "replace_inline_parent": {
                    "from": "blurry",
                    "to": "depth of field",
                },
            }
        ],
    }
    path.write_text(json.dumps(source), encoding="utf-8")

    compilation = compile_reviewed_tag_semantic_defaults(defaults, audit_dir)
    record = next(
        item for item in compilation.payload["tags"] if item["display"] == "bokeh"
    )
    assert "parent" not in record["relations"]
    assert "relations" in record["provenance"][-1]["reviewed_fields"]

    source["decisions"][0]["replace_inline_parent"]["from"] = "light"
    path.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="expected inline parent"):
        compile_reviewed_tag_semantic_defaults(defaults, audit_dir)


def test_reviewed_semantic_compiler_replaces_exact_inline_allowed_details(tmp_path):
    defaults = tmp_path / "defaults"
    defaults.mkdir()
    for name in (
        "categories.json",
        "community_tags.json",
        "foundation_tags.json",
        "promoted_tags.json",
    ):
        (defaults / name).write_bytes((DEFAULTS / name).read_bytes())
    promoted = json.loads((defaults / "promoted_tags.json").read_text(encoding="utf-8"))
    four_toes = next(
        item for item in promoted["tags"] if item["display"] == "4 toes"
    )
    four_toes["relations"]["allowed_modifier_groups"] = [
        "color", "size", "state",
    ]
    four_toes["relations"]["allowed_modifier_groups_provenance"] = {
        "source": "qt_knowledge_editor_modifier_view",
        "modifier_tag_id": "foundation_striped",
        "reviewed_at": "2026-08-04T23:57:17+00:00",
    }
    (defaults / "promoted_tags.json").write_text(
        json.dumps(promoted, ensure_ascii=False), encoding="utf-8",
    )
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    path = audit_dir / "replace-inline-allowed-details.json"
    source = {
        "schema_version": 1,
        "cohort_id": "replace-inline-allowed-details-fixture",
        "reviewed_at": "2026-08-18T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "4 toes",
                "category": "anatomy",
                "notes": (
                    "Synthetic reviewed toe count used to replace an accidental "
                    "Allowed Details projection with explicit no-details authority."
                ),
                "replace_inline_allowed_modifier_groups": {
                    "from": ["color", "size", "state"],
                    "to": [],
                    "expected_provenance": {
                        "source": "qt_knowledge_editor_modifier_view",
                        "modifier_tag_id": "foundation_striped",
                    },
                },
            }
        ],
    }
    path.write_text(json.dumps(source), encoding="utf-8")

    compilation = compile_reviewed_tag_semantic_defaults(defaults, audit_dir)
    record = next(
        item for item in compilation.payload["tags"] if item["display"] == "4 toes"
    )
    assert record["relations"]["allowed_modifier_groups"] == []
    assert record["relations"]["allowed_modifier_groups_provenance"] == {
        "source": REVIEWED_TAG_SEMANTICS_SOURCE,
        "source_version": "replace-inline-allowed-details-fixture",
        "reviewed_at": "2026-08-18T00:00:00+00:00",
    }
    assert "relations" in record["provenance"][-1]["reviewed_fields"]

    source["decisions"][0]["replace_inline_allowed_modifier_groups"]["from"] = [
        "color",
    ]
    path.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="unexpected inline Allowed Details state"):
        compile_reviewed_tag_semantic_defaults(defaults, audit_dir)

    source["decisions"][0]["replace_inline_allowed_modifier_groups"]["from"] = [
        "color", "size", "state",
    ]
    path.write_text(json.dumps(source), encoding="utf-8")
    promoted = json.loads(
        (defaults / "promoted_tags.json").read_text(encoding="utf-8")
    )
    four_toes = next(
        item for item in promoted["tags"] if item["display"] == "4 toes"
    )
    four_toes["relations"].pop("allowed_modifier_groups", None)
    four_toes["relations"].pop("allowed_modifier_groups_provenance", None)
    (defaults / "promoted_tags.json").write_text(
        json.dumps(promoted, ensure_ascii=False), encoding="utf-8",
    )
    retired = compile_reviewed_tag_semantic_defaults(defaults, audit_dir)
    record = next(
        item for item in retired.payload["tags"] if item["display"] == "4 toes"
    )
    assert "allowed_modifier_groups" not in record["relations"]
    assert "allowed_modifier_groups_provenance" not in record["relations"]


def test_reviewed_semantic_compiler_restores_reviewed_content_sensitivity(tmp_path):
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    path = audit_dir / "content-sensitivity.json"
    source = {
        "schema_version": 1,
        "cohort_id": "content-sensitivity-fixture",
        "reviewed_at": "2026-08-14T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "child with child",
                "canonical_name": "child on child",
                "category": "sex",
                "reviewed_at": "2026-09-03T20:00:00+00:00",
                "notes": (
                    "A safety-sensitive legacy label used to verify reviewed "
                    "content classification compilation."
                ),
                "content_sensitivity": {
                    "minimum_rating": "explicit",
                    "content_flags": ["sexual activity", "minor sexual content"],
                },
            }
        ],
    }
    path.write_text(json.dumps(source), encoding="utf-8")

    compilation = compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)
    record = next(
        item
        for item in compilation.payload["tags"]
        if item["display"] == "child on child"
    )
    assert "child with child" in record["aliases"]
    assert "child on child" not in record["aliases"]
    assert record["content_sensitivity"]["minimum_rating"] == "explicit"
    assert record["content_sensitivity"]["classification_status"] == "reviewed"
    assert record["content_sensitivity"]["content_flags"] == [
        "sexual activity", "minor sexual content",
    ]
    assert "content_sensitivity" in record["provenance"][-1]["reviewed_fields"]
    assert "identity" in record["provenance"][-1]["reviewed_fields"]
    assert record["provenance"][-1]["reviewed_at"] == source["decisions"][0]["reviewed_at"]
    assert (
        record["content_sensitivity"]["provenance"][0]["reviewed_at"]
        == source["decisions"][0]["reviewed_at"]
    )
    assert record["promotion"]["reviewed_at"] == source["decisions"][0]["reviewed_at"]

    source["decisions"][0]["content_sensitivity"]["minimum_rating"] = "unknown"
    path.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid content sensitivity"):
        compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)

    source["decisions"][0]["content_sensitivity"]["minimum_rating"] = "explicit"
    source["decisions"][0]["reviewed_at"] = ""
    path.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid review time"):
        compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)


def test_reviewed_semantic_compiler_rejects_missing_tag_identity_collisions(tmp_path):
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    source = {
        "schema_version": 1,
        "cohort_id": "missing-tag-collision",
        "reviewed_at": "2026-08-12T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "another missing fixture",
                "id": "another_missing_fixture",
                "add": True,
                "aliases": ["phone"],
                "category": "objects",
                "notes": "A synthetic missing Tag whose alias deliberately collides with a live Tag.",
            }
        ],
    }
    (audit_dir / "collision.json").write_text(json.dumps(source), encoding="utf-8")

    with pytest.raises(ValueError, match="collides with identity"):
        compile_reviewed_tag_semantic_defaults(DEFAULTS, audit_dir)


def test_reviewed_semantic_relationship_compiler_groups_and_validates_entailments(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    path = audit_dir / "entailment.json"
    source = {
        "schema_version": 1,
        "cohort_id": "entailment-fixture",
        "reviewed_at": "2026-08-12T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "playing instrument",
                "category": "action",
                "notes": "A synthetic reviewed action used to verify grouped entailment compilation.",
            }
        ],
        "relationships": [
            {
                "kind": "entailment",
                "source": "playing instrument",
                "targets": ["instrument", "music"],
                "reason": "The synthetic action establishes both reviewed visible meanings.",
            }
        ],
    }
    path.write_text(json.dumps(source), encoding="utf-8")

    compiled = build_reviewed_tag_semantic_relationships(tags, audit_dir)
    assert len(compiled) == 1
    assert compiled[0].kind == "entailment"
    assert [item.id for item in compiled[0].target_endpoints] == [
        "instrument", "music",
    ]

    source["relationships"][0]["targets"] = ["instrument", "instrument"]
    path.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="repeats a target"):
        build_reviewed_tag_semantic_relationships(tags, audit_dir)

    source["relationships"][0]["targets"] = []
    path.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="at least one target"):
        build_reviewed_tag_semantic_relationships(tags, audit_dir)


def test_reviewed_semantic_relationship_compiler_merges_allowed_value_extensions(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    common = {
        "schema_version": 1,
        "reviewed_at": "2026-08-30T00:00:00+00:00",
        "research_source": {"version": "test"},
    }
    first = {
        **common,
        "cohort_id": "allowed-values-first",
        "decisions": [
            {
                "tag": "skirt",
                "category": "skirt",
                "notes": "A synthetic reviewed Base Tag used to verify Allowed Details extension compilation.",
            }
        ],
        "allowed_dimensions": [
            {
                "tag": "skirt",
                "family": "modifier_color",
                "mode": "only",
                "values": ["black"],
                "reason": "The first reviewed cohort establishes one exact color choice.",
            }
        ],
    }
    second = {
        **common,
        "cohort_id": "allowed-values-second",
        "decisions": [
            {
                "tag": "blue",
                "category": "modifier_color",
                "notes": "A synthetic reviewed value used to verify Allowed Details extension compilation.",
            }
        ],
        "allowed_dimensions": [
            {
                "tag": "skirt",
                "family": "modifier_color",
                "mode": "only",
                "values": ["blue"],
                "reason": "The later reviewed cohort adds a second exact color choice.",
            }
        ],
    }
    (audit_dir / "first.json").write_text(json.dumps(first), encoding="utf-8")
    (audit_dir / "second.json").write_text(json.dumps(second), encoding="utf-8")

    compiled = build_reviewed_tag_semantic_relationships(tags, audit_dir)

    assert len(compiled) == 1
    assert compiled[0].kind == "allowed_dimension"
    assert [endpoint.label for endpoint in compiled[0].target_endpoints[1:]] == [
        "black",
        "blue",
    ]
    assert dict(compiled[0].details)["audit_cohort_ids"] == (
        "allowed-values-first,allowed-values-second"
    )


def test_reviewed_semantic_relationship_compiler_builds_scoped_constraints(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    path = audit_dir / "constraint.json"
    source = {
        "schema_version": 1,
        "cohort_id": "constraint-fixture",
        "reviewed_at": "2026-08-14T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "solo",
                "category": "image_subject_count",
                "notes": "A synthetic reviewed count used to verify constraint compilation.",
            }
        ],
        "constraints": [
            {
                "id": "fixture.subject-count.contrary",
                "endpoints": ["solo", "multiple characters"],
                "scope": "image",
                "label": "Synthetic contrary counts",
                "dimension": "image_subject_count",
                "reason": "One image cannot simultaneously contain exactly one and multiple visible characters.",
            }
        ],
    }
    path.write_text(json.dumps(source), encoding="utf-8")

    compiled = build_reviewed_tag_semantic_relationships(tags, audit_dir)
    assert len(compiled) == 1
    assert compiled[0].id == "fixture.subject-count.contrary"
    assert compiled[0].kind == "scoped_constraint"
    assert compiled[0].scope == "image"
    assert not compiled[0].directed

    source["constraints"][0]["endpoints"] = ["solo", "solo"]
    path.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid endpoints"):
        build_reviewed_tag_semantic_relationships(tags, audit_dir)


def test_corrective_uncategorized_semantics_keep_gem_color_scoped(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    canonical = {
        item.display for item in service.suggest(["blue gem"], max_depth=1)
    }
    assert canonical == {"gem"}
    assert "blue" not in canonical
    legacy = {
        item.display
        for item in service.suggest(["blue gemstone"], max_depth=2)
    }
    assert legacy == {"gem"}
    assert "blue" not in legacy


def test_body_semantics_keep_exact_traits_without_suggesting_detached_modifiers(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    assert {
        item.display for item in service.suggest(["large testicles"], max_depth=1)
    } == {"testicles"}
    assert {
        item.display for item in service.suggest(["large feet"], max_depth=1)
    } == {"feet"}
    assert {
        item.display for item in service.suggest(["long legs"], max_depth=1)
    } == {"legs"}
    assert {
        item.display
        for item in service.suggest(["erection under clothes"], max_depth=1)
    } == {"erection", "bulge"}
    assert {
        item.display for item in service.suggest(["underboob"], max_depth=1)
    } == {"breasts"}
    assert not service.suggest(["breast hold"], max_depth=2)
    assert "unfastened" not in {
        item.display for item in service.suggest(["unbuttoned"], max_depth=2)
    }
    assert not service.suggest(["womb window"], max_depth=2)
    assert not service.suggest(["mechanical womb"], max_depth=2)
    assert {
        item.display
        for item in service.suggest(["embedded penetrable sex toy"], max_depth=1)
    } == {"sex toy"}
    assert {
        item.display for item in service.suggest(["x-ray glasses"], max_depth=1)
    } == {"glasses", "x-ray vision"}
    assert {
        item.display for item in service.suggest(["transparent body"], max_depth=1)
    } == {"see-through body"}
    assert not service.suggest(["see-through silhouette"], max_depth=2)
    assert not service.suggest(["see-through clothing"], max_depth=2)


def test_subject_structure_semantics_keep_neutral_species_and_exact_counts_distinct(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    assert {
        item.display
        for item in service.suggest(["animal with human"], max_depth=1)
    } == {"mixed species"}
    assert {
        item.display
        for item in service.suggest(["kemonomimi with human"], max_depth=1)
    } == {"multiple characters"}
    assert {
        item.display
        for item in service.suggest(["interspecies"], max_depth=1)
    } == {"mixed species", "multiple characters"}
    assert {
        item.display
        for item in service.suggest(["furry with furry"], max_depth=1)
    } == {"multiple characters"}
    assert not service.suggest(["mixed species"], max_depth=1)
    assert not service.suggest(["2girls"], max_depth=1)


def test_species_semantics_keep_identity_hierarchy_without_guessing_detached_traits(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for broad_identity in (
        "bear girl", "raccoon girl", "kemonomimi", "white tiger girl",
    ):
        assert not service.suggest([broad_identity], max_depth=1)

    assert {
        item.display for item in service.suggest(["dark elf"], max_depth=1)
    } == {"elf"}
    assert {
        item.display for item in service.suggest(["arachne"], max_depth=1)
    } == {"spider girl", "taur"}
    assert {
        item.display for item in service.suggest(["mermaid"], max_depth=1)
    } == {"merfolk", "monster girl"}
    assert not service.suggest(["shark girl"], max_depth=1)
    assert not service.suggest(["oni"], max_depth=1)
    assert {
        item.display for item in service.suggest(["red oni"], max_depth=1)
    } == {"oni"}


def test_raised_pose_semantics_keep_height_and_count_distinct(tmp_path):
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    pose_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_pose_001"
    )
    followup_pose_audit = next(
        audit
        for audit in audits
        if audit["cohort_id"] == "km04_semantic_family_pose_003"
    )
    relationships = {
        (item["kind"], item["source"], tuple(item["targets"]))
        for audit in (pose_audit, followup_pose_audit)
        for item in audit["relationships"]
    }
    assert ("specificity", "arm up", ("hand up",)) not in relationships
    assert ("specificity", "arms up", ("hands up",)) not in relationships
    assert ("entailment", "salute", ("hand up",)) not in relationships
    assert ("entailment", "raised fist", ("hand up",)) not in relationships
    assert ("specificity", "fist pump", ("raised fist",)) in relationships
    assert ("entailment", "two-finger salute", ("salute",)) in relationships
    assert ("specificity", "vulcan salute", ("salute",)) in relationships

    holds = {
        item["subject"]: item
        for audit in (pose_audit, followup_pose_audit)
        for item in audit["holds"]
    }
    assert "hand up" in holds["arm up"]["candidates"]
    assert "hands up" in holds["arms up"]["candidates"]
    assert "hand up" in holds["salute"]["candidates"]
    assert "hand up" in holds["raised fist"]["candidates"]
    assert "lower height range" in holds["arm up"]["reason"]
    assert "lower height range" in holds["arms up"]["reason"]

    tags = _effective_tags(tmp_path)
    assert "below eye level" in tags.find("hand up").notes
    assert "below eye level" in tags.find("hands up").notes
    assert "eye level or higher" in tags.find("arm up").notes
    assert "eye level or higher" in tags.find("arms up").notes
    service = RelatedTagSuggestionService(tags)
    assert "hand up" not in {
        item.display for item in service.suggest(["arm up"], max_depth=1)
    }
    assert "hands up" not in {
        item.display for item in service.suggest(["arms up"], max_depth=1)
    }
    for source in ("salute","raised fist","fist pump","vulcan salute","two-finger salute"):
        assert "hand up" not in {
            item.display for item in service.suggest([source],max_depth=3)
        },source
    assert "raised fist" in {item.display for item in service.suggest(["fist pump"])}
    for source in ("vulcan salute","two-finger salute"):
        assert "salute" in {item.display for item in service.suggest([source])}


def test_clothing_accessory_semantics_preserve_required_bases_without_detached_context(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    expected = {
        "animal bag": {"bag"},
        "bag charm": {"bag", "charm (object)"},
        "cellphone charm": {"cellphone", "charm (object)"},
        "flower bracelet": {"bracelet"},
        "heart o-ring": {"o-ring"},
        "star sticker": {"sticker"},
        "zipper pull tab": {"zipper"},
    }
    for source, displays in expected.items():
        assert {
            item.display for item in service.suggest([source], max_depth=1)
        } == displays

    assert "blush" not in {
        item.display
        for item in service.suggest(["blush stickers"], max_depth=2)
    }
    assert not service.suggest(["feather armlet"], max_depth=2)
    assert {
        item.display for item in service.suggest(["bespectacled"], max_depth=1)
    } == {"glasses"}
    assert {
        item.display
        for item in service.suggest(["barefoot sandals"], max_depth=1)
    } == {"jewelry"}
    assert "hat" not in {
        item.display for item in service.suggest(["visor cap"], max_depth=2)
    }


def test_general_apparel_semantics_keep_compounds_scoped_and_vague_tags_silent(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    expected = {
        "breast bondage": {"bondage"},
        "gakuran": {"school uniform"},
        "horned mask": {"mask"},
        "pelvic curtain aside": {"pelvic curtain"},
        "bodysuit under clothes": {"bodysuit"},
        "torn bodysuit": {"bodysuit"},
    }
    for source, displays in expected.items():
        assert {
            item.display for item in service.suggest([source], max_depth=1)
        } == displays

    for scoped_or_ambiguous in (
        "argyle clothes",
        "checkered clothes",
        "multicolored clothes",
        "striped clothes",
        "clothes removed",
        "egyptian attire",
        "floating clothes",
        "food-themed clothes",
        "greek clothes",
        "tactical clothes",
        "through clothes",
        "untied",
    ):
        assert not service.suggest([scoped_or_ambiguous], max_depth=2)


def test_sex_act_semantics_keep_exact_facts_and_fictional_context_scoped(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    expected = {
        "anal fingering": {"anal", "fingering"},
        "cum on breasts": {"cum"},
        "doggystyle": {"sex"},
        "faucet stimulation": {"faucet", "water stimulation"},
        "forced orgasm": {"orgasm"},
        "projectile cum": {"cum", "ejaculation"},
    }
    for source, displays in expected.items():
        assert {
            item.display for item in service.suggest([source], max_depth=1)
        } == displays

    for non_projecting in (
        "close to orgasm",
        "cum on boy",
        "emotionless sex",
        "happy sex",
        "imminent orgasm",
        "imminent stimulation",
        "rape",
        "you gonna get raped",
    ):
        assert not service.suggest([non_projecting], max_depth=2)


def test_print_semantics_preserve_surface_scope_and_pattern_structure(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    expected = {
        "american flag print": {"flag print"},
        "argyle": {"patterned"},
        "dazzle paint": {"camouflage"},
        "jaguar print": {"animal print"},
        "starry sky print": {"sky print"},
        "white tiger print": {"tiger print"},
    }
    for source, displays in expected.items():
        assert {
            item.display for item in service.suggest([source], max_depth=1)
        } == displays

    pinstripe = tags.find("pinstripe pattern")
    assert pinstripe is not None
    assert pinstripe.category == "striped"
    assert "pinstriped" in {
        normalize_tag(value)
        for value in pinstripe.aliases
    }
    for generic_pattern in (
        "asa no ha (pattern)", "gingham", "honeycomb (pattern)",
        "patterned", "plaid", "polka dot",
    ):
        record = tags.find(generic_pattern)
        assert record is not None
        assert record.category == "modifier_pattern"

    assert {
        item.display for item in service.suggest(["bunny print"], max_depth=2)
    } == {"animal print"}
    for scoped_or_ambiguous in (
        "fireworks print",
        "moon print",
        "serval print",
        "star print",
    ):
        assert not service.suggest([scoped_or_ambiguous], max_depth=2)


def test_food_semantics_preserve_visible_composition_without_context_inference(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    expected = {
        "bag of chips": {"chips (food)"},
        "bagged fish": {"fish", "plastic bag"},
        "curry rice": {"curry", "rice"},
        "food on breasts": {"food on body"},
        "fruit cup": {"cup", "fruit"},
        "omurice": {"omelet", "rice"},
        "spoken food": {"spoken object"},
        "strawberry shortcake": {"cake", "strawberry", "whipped cream"},
        "fruit bowl": {"bowl", "fruit"},
    }
    for source, displays in expected.items():
        assert {
            item.display for item in service.suggest([source], max_depth=1)
        } == displays

    feeding_viewer = tags.find("feeding viewer")
    assert feeding_viewer is not None
    assert feeding_viewer.category == "action"
    assert "incoming food" in {
        normalize_tag(value)
        for value in feeding_viewer.aliases
    }
    assert "hamburger" in {
        normalize_tag(value)
        for value in tags.find("burger").aliases
    }

    for scoped_or_ambiguous in (
        "bad food",
        "feeding viewer",
        "ice cream cone",
        "juice box",
        "milk bottle",
        "milk carton",
        "rice bowl",
    ):
        assert not service.suggest([scoped_or_ambiguous], max_depth=2)


def test_animal_semantics_separate_real_animals_creatures_objects_and_roles(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    expected = {
        "black cat": {"cat"},
        "cat": {"animal"},
        "cat mask": {"mask"},
        "chick": {"bird"},
        "clownfish": {"tropical fish"},
        "duckling": {"duck"},
        "eastern dragon": {"dragon"},
        "fennec fox": {"fox"},
        "maneki-neko": {"figure"},
        "panther": {"animal"},
        "phoenix": {"bird"},
        "polar bear": {"bear"},
        "rooster": {"chicken"},
        "white tiger": {"tiger"},
        "winged unicorn": {"pegasus", "unicorn"},
    }
    for source, displays in expected.items():
        assert {
            item.display for item in service.suggest([source], max_depth=1)
        } == displays

    kyuubi = tags.find("kyuubi")
    assert kyuubi is not None
    assert kyuubi.category == "fantasy_creature"
    assert {"jiuweihu", "kumiho", "nine-tailed fox"} <= {
        normalize_tag(value) for value in kyuubi.aliases
    }
    assert tags.find("cat mask").category == "clothing_accessories"
    assert tags.find("maneki-neko").category == "objects"
    assert tags.find("pet").category == "subject_role"

    for silent_or_contextual in (
        "large animal", "pet", "tanuki",
    ):
        assert not service.suggest([silent_or_contextual], max_depth=2)

    assert "cat" not in {
        item.display for item in service.suggest(["cat mask"], max_depth=2)
    }
    assert "cat" not in {
        item.display
        for item in service.suggest(["maneki-neko"], max_depth=2)
    }
    for mythical_horse in ("pegasus", "unicorn", "winged unicorn"):
        assert "animal" not in {
            item.display
            for item in service.suggest([mythical_horse], max_depth=3)
        }
    for scoped_color in (
        "black cat", "black panther", "white bird", "white cat", "white tiger",
    ):
        displays = {
            item.display for item in service.suggest([scoped_color], max_depth=2)
        }
        assert "black" not in displays
        assert "white" not in displays


def test_shirt_semantics_preserve_garment_facts_without_detached_modifiers(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, base, detached in (
        ("black shirt", "shirt", "black"),
        ("denim shirt", "shirt", "denim"),
        ("long shirt", "shirt", "long"),
        ("tight shirt", "shirt", "tight"),
        ("torn shirt", "shirt", "torn"),
        ("black undershirt", "undershirt", "black"),
    ):
        displays = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert base in displays
        assert detached not in displays

    assert {
        item.display for item in service.suggest(["college shirt"], max_depth=1)
    } == {"shirt", "print shirt"}
    assert {
        item.display
        for item in service.suggest(["shirt under sweater"], max_depth=1)
    } == {"shirt", "sweater"}
    assert {
        item.display
        for item in service.suggest(["frilled shirt collar"], max_depth=1)
    } == {"frills"}
    assert {
        item.display
        for item in service.suggest(["shirt behind neck"], max_depth=1)
    } == {"shirt lift"}
    assert "see-through shirt" not in {
        item.display
        for item in service.suggest(["chiffon shirt"], max_depth=2)
    }
    assert {
        item.display
        for item in service.suggest(["shirt under shirt"], max_depth=2)
    } == {"shirt"}


def test_jacket_semantics_preserve_scoped_garment_and_wear_state_facts(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, detached in (
        ("white jacket", "white"),
        ("denim jacket", "denim"),
        ("camouflage jacket", "camouflage"),
        ("plaid jacket", "plaid"),
        ("gradient jacket", "gradient"),
        ("torn jacket", "torn"),
    ):
        displays = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert "jacket" in displays
        assert detached not in displays

    assert tags.find("black leather jacket").id == "black_leather_jacket"
    assert {item.display for item in service.suggest(["black leather jacket"], max_depth=1)} == {"black jacket", "leather jacket"}
    assert {
        item.display
        for item in service.suggest(["hooded track jacket"], max_depth=1)
    } == {"hooded jacket", "track jacket"}
    assert {
        item.display
        for item in service.suggest(["jacket around waist"], max_depth=1)
    } == {"jacket", "clothes around waist"}
    assert {
        item.display
        for item in service.suggest(
            ["jacket partially removed"], max_depth=1
        )
    } == {"jacket", "off shoulder"}
    assert {
        item.display
        for item in service.suggest(
            ["holding unworn jacket"], max_depth=1
        )
    } == {"unworn jacket", "holding unworn clothes"}
    assert {
        item.display
        for item in service.suggest(["holding jacket"], max_depth=2)
    } == {"holding unworn clothes", "unworn jacket", "jacket", "unworn clothes"}
    assert {
        item.display
        for item in service.suggest(["jacket over shoulder"], max_depth=1)
    } == {"unworn jacket"}
    assert {
        item.display
        for item in service.suggest(["jacket over hoodie"], max_depth=1)
    } == {"jacket", "hoodie"}
    assert {
        item.display
        for item in service.suggest(["straitjacket"], max_depth=2)
    } == {"jacket"}
    assert {
        item.display
        for item in service.suggest(["military jacket"], max_depth=2)
    } == {"jacket"}
    assert "open jacket" not in {
        item.display
        for item in service.suggest(["unbuttoned jacket"], max_depth=2)
    }


def test_dress_semantics_preserve_garment_facts_without_detached_modifiers(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, detached in (
        ("black dress", "black"),
        ("denim dress", "denim"),
        ("latex dress", "latex"),
        ("long dress", "long"),
        ("tight dress", "tight"),
        ("torn dress", "torn"),
        ("gold dress", "gold"),
    ):
        displays = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert "dress" in displays
        assert detached not in displays

    assert {
        item.display for item in service.suggest(["china dress"], max_depth=1)
    } == {"dress", "chinese clothes"}
    assert {
        item.display for item in service.suggest(["nightgown"], max_depth=1)
    } == {"dress", "sleepwear"}
    assert {
        item.display for item in service.suggest(["armored dress"], max_depth=1)
    } == {"dress", "armor"}
    assert {
        item.display
        for item in service.suggest(["dress swimsuit"], max_depth=1)
    } == {"dress", "swimsuit"}
    assert {
        item.display for item in service.suggest(["dress flip"], max_depth=1)
    } == {"dress"}
    assert {
        item.display for item in service.suggest(["dress ribbon"], max_depth=1)
    } == {"ribbon"}


def test_sleeve_semantics_preserve_scope_length_and_construction(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, detached in (
        ("white sleeves", "white"),
        ("striped sleeves", "striped"),
        ("multicolored sleeves", "multicolored"),
        ("lace sleeves", "lace"),
    ):
        displays = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert detached not in displays

    assert {
        item.display
        for item in service.suggest(["puffy detached sleeves"], max_depth=1)
    } == {"puffy sleeves", "detached sleeves"}
    assert {
        item.display
        for item in service.suggest(["short over long sleeves"], max_depth=1)
    } == {"short sleeves", "long sleeves", "layered sleeves"}
    assert {
        item.display
        for item in service.suggest(["sleeves past fingers"], max_depth=1)
    } == {"sleeves past wrists"}
    assert {
        item.display
        for item in service.suggest(["sleeveless coat"], max_depth=1)
    } == {"sleeveless", "coat"}
    assert {
        item.display
        for item in service.suggest(
            ["grabbing another's sleeve"], max_depth=1
        )
    } == {"clothes grab"}
    assert {
        item.display
        for item in service.suggest(["holding detached sleeve"], max_depth=1)
    } == {"holding unworn clothes", "unworn sleeves"}
    assert not service.suggest(["very long sleeves"], max_depth=2)


def test_skirt_semantics_keep_scope_without_detached_or_cross_garment_suggestions(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, detached in (
        ("black skirt", "black"),
        ("denim skirt", "denim"),
        ("fur skirt", "fur"),
        ("latex skirt", "latex"),
        ("leather skirt", "leather"),
        ("long skirt", "long"),
        ("torn skirt", "torn"),
    ):
        displays = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert "skirt" in displays
        assert detached not in displays

    assert {
        item.display for item in service.suggest(["belt skirt"], max_depth=1)
    } == {"belt"}
    assert {
        item.display for item in service.suggest(["skort"], max_depth=1)
    } == {"shorts", "skirt"}
    assert {
        item.display
        for item in service.suggest(["swimsuit skirt"], max_depth=1)
    } == {"one-piece swimsuit"}
    assert {
        item.display
        for item in service.suggest(["skirt cutout"], max_depth=1)
    } == {"clothing cutout"}
    assert not service.suggest(["circle skirt"], max_depth=2)
    assert not service.suggest(["showgirl skirt"], max_depth=2)
    assert not service.suggest(["upskirt"], max_depth=2)
    assert "skirt" not in {
        item.display
        for item in service.suggest(["shorts under skirt"], max_depth=1)
    }


def test_pants_semantics_preserve_garment_scope_without_detached_modifiers(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, detached in (
        ("black pants", "black"),
        ("leather pants", "leather"),
        ("latex pants", "latex"),
        ("camouflage pants", "camouflage"),
        ("argyle pants", "argyle"),
        ("torn pants", "torn"),
    ):
        displays = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert "pants" in displays
        assert detached not in displays

    assert {
        item.display for item in service.suggest(["white bloomers"], max_depth=1)
    } == {"bloomers"}
    assert {
        item.display for item in service.suggest(["torn jeans"], max_depth=1)
    } == {"jeans"}
    assert {
        item.display for item in service.suggest(["pant suit"], max_depth=1)
    } == {"pants", "suit"}
    assert {
        item.display
        for item in service.suggest(["pants under dress"], max_depth=1)
    } == {"pants", "dress"}
    assert {
        item.display
        for item in service.suggest(["see-through pants"], max_depth=1)
    } == {"pants", "see-through clothes"}
    assert {
        item.display for item in service.suggest(["pants lift"], max_depth=1)
    } == {"pants", "adjusting clothes"}
    assert {
        item.display
        for item in service.suggest(["pants around one leg"], max_depth=2)
    } == {"pants pull", "pants", "clothes pull"}
    assert {
        item.display for item in service.suggest(["harem pants"], max_depth=1)
    } == {"puffy pants"}
    assert {
        item.display for item in service.suggest(["taut pants"], max_depth=1)
    } == {"tight pants"}
    assert not service.suggest(["downpants"], max_depth=2)
    assert not service.suggest(["hand down pants"], max_depth=2)
    assert not service.suggest(["chaps"], max_depth=2)
    assert not service.suggest(["detached pants"], max_depth=2)


def test_shorts_semantics_preserve_garment_scope_without_detached_modifiers(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, broader, detached in (
        ("black shorts", "shorts", "black"),
        ("denim shorts", "shorts", "denim"),
        ("latex shorts", "shorts", "latex"),
        ("camouflage shorts", "shorts", "camouflage"),
        ("polka dot shorts", "shorts", "polka dot"),
        ("torn shorts", "shorts", "torn"),
        ("silver shorts", "shorts", "silver"),
        ("wet shorts", "shorts", "wet"),
        ("blue bike shorts", "bike shorts", "blue"),
    ):
        displays = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert broader in displays
        assert detached not in displays

    assert {
        item.display
        for item in service.suggest(["striped bike shorts"], max_depth=1)
    } == {"bike shorts", "striped shorts"}
    assert {
        item.display
        for item in service.suggest(["torn bike shorts"], max_depth=1)
    } == {"bike shorts", "torn shorts"}
    assert {
        item.display for item in service.suggest(["bikini shorts"], max_depth=1)
    } == {"bikini", "shorts"}
    assert {
        item.display
        for item in service.suggest(["basketball shorts"], max_depth=1)
    } == {"shorts", "sportswear"}
    assert {
        item.display
        for item in service.suggest(["overall shorts"], max_depth=1)
    } == {"overalls", "shorts"}
    assert {
        item.display
        for item in service.suggest(["shorts under dress"], max_depth=1)
    } == {"dress", "shorts"}
    assert {
        item.display
        for item in service.suggest(["see-through shorts"], max_depth=1)
    } == {"see-through clothes", "shorts"}
    assert {
        item.display
        for item in service.suggest(["adjusting shorts"], max_depth=1)
    } == {"adjusting clothes", "shorts"}
    assert {
        item.display
        for item in service.suggest(["shorts around one leg"], max_depth=2)
    } == {"clothes pull", "shorts", "shorts pull"}
    assert {
        item.display for item in service.suggest(["shorts tan"], max_depth=1)
    } == {"tanlines"}
    assert {
        item.display
        for item in service.suggest(["hoodie hiding shorts"], max_depth=1)
    } == {"hoodie", "shorts"}
    assert {
        item.display
        for item in service.suggest(["bikini bottom under shorts"], max_depth=1)
    } == {"shorts"}
    assert {
        item.display
        for item in service.suggest(["dark blue shorts"], max_depth=2)
    } == {"shorts"}
    assert not service.suggest(["legwear under shorts"], max_depth=2)


def test_panties_semantics_preserve_garment_scope_without_detached_modifiers(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, broader, detached in (
        ("black panties", "panties", "black"),
        ("lace panties", "panties", "lace"),
        ("camouflage panties", "panties", "camouflage"),
        ("floral print panties", "print panties", "floral print"),
        ("torn panties", "panties", "torn"),
        ("gold panties", "panties", "gold"),
        ("two-tone panties", "multicolored panties", "two-tone"),
    ):
        displays = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert broader in displays
        assert detached not in displays

    assert {
        item.display
        for item in service.suggest(["black lace panties"], max_depth=1)
    } == {"black panties", "lace panties"}
    assert {
        item.display
        for item in service.suggest(["thong panties"], max_depth=1)
    } == {"panties", "thong"}
    assert {
        item.display for item in service.suggest(["g-string"], max_depth=1)
    } == {"thong"}
    assert not service.suggest(["thong"], max_depth=2)
    assert {
        item.display
        for item in service.suggest(["boyshort panties"], max_depth=1)
    } == {"underwear"}
    assert {
        item.display
        for item in service.suggest(["panties around one ankle"], max_depth=2)
    } == {"panties", "panties around one leg", "panty pull"}
    assert {
        item.display
        for item in service.suggest(
            ["panties visible through clothes"], max_depth=1
        )
    } == {"panties", "see-through clothes"}
    assert {
        item.display
        for item in service.suggest(["see-through panties"], max_depth=1)
    } == {"panties", "see-through clothes"}
    assert {
        item.display
        for item in service.suggest(["panties under swimsuit"], max_depth=1)
    } == {"panties", "swimsuit"}
    assert {
        item.display
        for item in service.suggest(
            ["presenting removed panties"], max_depth=1
        )
    } == {"holding panties", "unworn panties"}
    assert {
        item.display for item in service.suggest(["panty gag"], max_depth=1)
    } == {"gag", "panties"}
    assert {
        item.display
        for item in service.suggest(["panties removed"], max_depth=2)
    } == {"panties"}
    assert not service.suggest(["hand in panties"], max_depth=2)
    assert not service.suggest(["hand down panties"], max_depth=2)


def test_bra_underwear_semantics_preserve_context_without_detached_modifiers(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, broader, detached in (
        ("black bra", "bra", "black"),
        ("lace bra", "bra", "lace"),
        ("black sports bra", "sports bra", "black"),
        ("two-tone sports bra", "sports bra", "two-tone"),
        ("black male underwear", "male underwear", "black"),
        ("black fundoshi", "fundoshi", "black"),
    ):
        displays = {
            item.display for item in service.suggest([compound], max_depth=2)
        }
        assert broader in displays
        assert detached not in displays

    assert not service.suggest(["sports bra"], max_depth=2)
    assert not service.suggest(["fundoshi"], max_depth=2)
    assert not service.suggest(["organic bra"], max_depth=2)
    assert {
        item.display for item in service.suggest(["beltbra"], max_depth=2)
    } == {"bra", "underwear"}
    assert {
        item.display for item in service.suggest(["claw bra"], max_depth=2)
    } == {"organic bra"}
    assert {
        item.display for item in service.suggest(["boxers"], max_depth=2)
    } == {"underwear"}
    assert "male underwear" not in {
        item.display for item in service.suggest(["briefs"], max_depth=2)
    }
    assert {
        item.display for item in service.suggest(["bralines"], max_depth=2)
    } == {"bra", "underwear"}
    assert {
        item.display
        for item in service.suggest(
            ["bra visible through clothes"], max_depth=2
        )
    } == {"bra", "see-through clothes", "underwear"}
    assert {
        item.display
        for item in service.suggest(["see-through bra"], max_depth=2)
    } == {"bra", "see-through clothes", "underwear"}
    assert {
        item.display
        for item in service.suggest(["presenting bra"], max_depth=3)
    } == {"holding bra", "unworn bra", "bra", "underwear"}
    assert not service.suggest(["no bra"], max_depth=2)
    assert {
        item.display
        for item in service.suggest(["underwear only"], max_depth=2)
    } == {"underwear"}


def test_swimsuit_bikini_semantics_preserve_components_and_wearer_context(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, broader, detached in (
        ("black bikini", "bikini", "black"),
        ("silver bikini", "bikini", "silver"),
        ("black one-piece swimsuit", "one-piece swimsuit", "black"),
        ("silver one-piece swimsuit", "one-piece swimsuit", "silver"),
    ):
        displays = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert displays == {broader}
        assert detached not in displays

    assert {
        item.display for item in service.suggest(["bikini"], max_depth=2)
    } == {"two-piece swimsuit", "swimsuit"}
    assert {
        item.display for item in service.suggest(["tankini"], max_depth=2)
    } == {"two-piece swimsuit", "swimsuit"}
    assert {
        item.display
        for item in service.suggest(["bikini bottom only"], max_depth=2)
    } == {"bikini bottom"}
    assert {
        item.display
        for item in service.suggest(["bikini top only"], max_depth=2)
    } == {"bikini top"}
    assert {
        item.display
        for item in service.suggest(["bikini bottom pull"], max_depth=2)
    } == {"bikini bottom"}
    assert not service.suggest(["bikini pull"], max_depth=2)
    assert {
        item.display
        for item in service.suggest(
            ["front zipper swimsuit (realise)"], max_depth=3
        )
    } == {
        "front zipper swimsuit",
        "competition swimsuit",
        "one-piece swimsuit",
        "swimsuit",
    }
    assert {
        item.display
        for item in service.suggest(["see-through bikini"], max_depth=1)
    } == {"bikini", "see-through clothes"}

    for ambiguous in (
        "bikini lift", "highleg swimsuit", "o-ring swimsuit",
        "sports bikini", "bikini armor",
    ):
        assert not service.suggest([ambiguous], max_depth=2)

    for garment in ("swim briefs", "swim trunks", "jammers", "legskin"):
        displays = {
            item.display for item in service.suggest([garment], max_depth=2)
        }
        assert "swimsuit" in displays
        assert "male swimwear" not in displays
        assert "1boy" not in displays


def test_composition_background_semantics_preserve_context_and_symmetric_pov(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    assert {
        item.display
        for item in service.suggest(
            ["dark blue gradient background"], max_depth=1
        )
    } == {"blue background", "gradient background"}
    assert {
        item.display for item in service.suggest(["night sky"], max_depth=1)
    } == {"night", "sky"}
    assert {
        item.display
        for item in service.suggest(
            ["diagonal-striped background"], max_depth=2
        )
    } == {"striped background", "patterned background"}
    assert {
        item.display
        for item in service.suggest(["fake transparency"], max_depth=2)
    } == {"checkered background", "patterned background"}
    assert "transparent background" not in {
        item.display
        for item in service.suggest(["fake transparency"], max_depth=3)
    }
    assert {
        item.display for item in service.suggest(["rose background"], max_depth=1)
    } == {"floral background"}
    assert {
        item.display for item in service.suggest(["male pov"], max_depth=1)
    } == {"pov"}
    assert {
        item.display for item in service.suggest(["female pov"], max_depth=1)
    } == {"pov"}
    assert {
        item.display for item in service.suggest(["group picture"], max_depth=1)
    } == {"multiple characters"}
    assert {
        item.display
        for item in service.suggest(["fake phone screenshot"], max_depth=1)
    } == {"fake screenshot"}
    assert {
        item.display for item in service.suggest(["bad hands"], max_depth=1)
    } == {"bad anatomy"}

    for non_projecting in (
        "starry background",
        "multicolored background",
        "photo background",
        "realistic background",
        "tegaki",
    ):
        assert not service.suggest([non_projecting], max_depth=2)


def test_earring_semantics_preserve_jewelry_scope_without_detached_details(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, detached in (
        ("anchor earrings", "anchor"),
        ("bow earrings", "bow"),
        ("crystal earrings", "crystal"),
        ("flower earrings", "flower"),
        ("food-themed earrings", "food"),
        ("gold earrings", "gold"),
        ("heart earrings", "heart"),
        ("pearl earrings", "pearl (gemstone)"),
        ("pill earrings", "pill"),
        ("silver earrings", "silver"),
        ("skull earrings", "skull"),
        ("star earrings", "star (symbol)"),
        ("triangle earrings", "triangle"),
    ):
        displays = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert displays == {"earrings"}
        assert detached not in displays

    assert {
        item.display for item in service.suggest(["earrings"], max_depth=1)
    } == {"jewelry"}
    assert {
        item.display
        for item in service.suggest(["glowing earrings"], max_depth=2)
    } == {"earrings", "glowing jewelry", "jewelry"}
    assert {
        item.display for item in service.suggest(["ear cuffs"], max_depth=1)
    } == {"jewelry"}

    for construction in (
        "dangle earrings",
        "drop earrings",
        "floating earrings",
        "teardrop earrings",
        "mismatched earrings",
        "chain earrings",
        "matching earrings",
        "animal earrings",
        "diamond-shaped earrings",
    ):
        assert {
            item.display
            for item in service.suggest([construction], max_depth=1)
        } == {"earrings"}

    for construction in ("chandelier earrings", "pendant earrings"):
        assert {
            item.display
            for item in service.suggest([construction], max_depth=1)
        } == {"dangle earrings"}
        assert {
            item.display
            for item in service.suggest([construction], max_depth=2)
        } == {"dangle earrings", "earrings"}


def test_skin_semantics_preserve_subject_scope_without_detached_colors(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, detached in (
        ("aqua skin", "aqua"),
        ("black skin", "black"),
        ("blue skin", "blue"),
        ("green skin", "green"),
        ("grey skin", "grey"),
        ("orange skin", "orange"),
        ("pink skin", "pink"),
        ("purple skin", "purple"),
        ("red skin", "red"),
        ("silver skin", "silver"),
        ("white skin", "white"),
        ("yellow skin", "yellow"),
    ):
        displays = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert displays == {"colored skin"}
        assert detached not in displays

    assert {
        item.display for item in service.suggest(["two-tone skin"], max_depth=2)
    } == {"multicolored skin", "colored skin"}
    assert {
        item.display
        for item in service.suggest(["very dark skin"], max_depth=1)
    } == {"dark skin"}
    assert {
        item.display
        for item in service.suggest(["dark-skinned female"], max_depth=1)
    } == {"dark skin"}

    for non_projecting in (
        "albino",
        "body blush",
        "deep skin",
        "gradient skin",
        "metal skin",
        "metalic skin",
        "plastic skin",
        "shiny skin",
        "skindentation",
        "sunburn",
        "vitiligo",
        "water droplets cover her glistening skin",
    ):
        assert not service.suggest([non_projecting], max_depth=2)


def test_neckwear_semantics_preserve_object_and_color_scope(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for color in (
        "aqua", "black", "blue", "brown", "green", "grey",
        "orange", "pink", "purple", "red", "white", "yellow",
    ):
        ascot = f"{color} ascot"
        neckerchief = f"{color} neckerchief"
        assert {
            item.display for item in service.suggest([ascot], max_depth=1)
        } == {"ascot"}
        assert color not in {
            item.display for item in service.suggest([ascot], max_depth=1)
        }
        assert {
            item.display
            for item in service.suggest([neckerchief], max_depth=1)
        } == {"neckerchief"}
        assert color not in {
            item.display
            for item in service.suggest([neckerchief], max_depth=1)
        }

    expected_broader = {
        "criss-cross halter": "halterneck",
        "goggles around neck": "goggles",
        "gorget": "armor",
        "loose bowtie": "bowtie",
        "mask around neck": "mask",
        "towel around neck": "towel",
        "traditional bowtie": "bowtie",
        "undone bowtie": "bowtie",
        "whistle around neck": "whistle",
    }
    for source, broader in expected_broader.items():
        assert {
            item.display for item in service.suggest([source], max_depth=1)
        } == {broader}

    for source, expected in (
        ("camouflage bowtie", {"bowtie"}),
        ("huge bowtie", {"bowtie"}),
        ("multicolored bowtie", {"bowtie"}),
        ("pioneer neckerchief", {"red neckerchief"}),
        ("rainbow bowtie", {"multicolored bowtie"}),
        ("see-through bowtie", {"bowtie", "see-through clothes"}),
    ):
        assert {
            item.display for item in service.suggest([source], max_depth=1)
        } == expected

    assert {
        item.display
        for item in service.suggest(["pioneer neckerchief"], max_depth=2)
    } == {"neckerchief", "red neckerchief"}
    assert {
        item.display
        for item in service.suggest(["rainbow bowtie"], max_depth=2)
    } == {"bowtie", "multicolored bowtie"}

    for non_projecting in (
        "fringe trim", "jabot", "lanyard", "long neck", "strangling",
    ):
        assert not service.suggest([non_projecting], max_depth=2)


def test_bow_semantics_preserve_attachment_pattern_and_modifier_scope(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for color in (
        "aqua", "black", "blue", "brown", "green", "grey",
        "orange", "pink", "purple", "red", "white", "yellow",
    ):
        compound = f"{color} bow"
        suggestions = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert suggestions == {"bow"}
        assert color not in suggestions

    for compound in (
        "ankle bow", "back bow", "checkered bow",
        "huge bow", "large bow", "multicolored bow", "plaid bow",
        "polka dot bow", "print bow", "striped bow", "two-tone bow",
        "waist bow", "wrist bow", "bow legwear", "floral bow",
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == {"bow"}

    assert {
        item.display for item in service.suggest(["horn bow"], max_depth=1)
    } == {"bow", "horn ornament"}

    assert {
        item.display for item in service.suggest(["hat bow"], max_depth=1)
    } == {"bow", "hat"}
    assert {
        item.display
        for item in service.suggest(["diagonal-striped bow"], max_depth=1)
    } == {"striped bow"}
    assert {
        item.display for item in service.suggest(["frilled bow"], max_depth=1)
    } == {"bow", "frills"}
    assert {
        item.display for item in service.suggest(["bow choker"], max_depth=1)
    } == {"bow", "choker"}
    assert {
        item.display for item in service.suggest(["bow hairband"], max_depth=1)
    } == {"hairband"}
    assert {
        item.display for item in service.suggest(["drawing bow"], max_depth=1)
    } == {"holding bow (weapon)"}
    assert {
        item.display for item in service.suggest(["dress bow"], max_depth=1)
    } == {"bow", "dress"}
    assert not service.suggest(["bow skirt"], max_depth=2)


def test_neck_accessory_semantics_preserve_exact_object_and_modifier_scope(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for base, colors in (
        ("choker", (
            "aqua", "black", "blue", "brown", "green", "grey",
            "orange", "pink", "purple", "red", "white", "yellow",
        )),
        ("collar", (
            "aqua", "black", "blue", "brown", "green", "grey",
            "orange", "pink", "purple", "red", "white", "yellow",
        )),
        ("necktie", (
            "aqua", "black", "blue", "brown", "green", "grey",
            "orange", "pink", "purple", "red", "white", "yellow",
        )),
        ("scarf", (
            "aqua", "black", "blue", "brown", "green", "grey",
            "orange", "pink", "purple", "red", "white", "yellow",
        )),
    ):
        for color in colors:
            suggestions = {
                item.display
                for item in service.suggest([f"{color} {base}"], max_depth=1)
            }
            assert suggestions == {base}
            assert color not in suggestions

    for compound, broader in (
        ("anchor choker", "choker"),
        ("gold choker", "choker"),
        ("spiked choker", "choker"),
        ("heart collar", "collar"),
        ("spiked collar", "collar"),
        ("checkered necktie", "necktie"),
        ("plaid necktie", "necktie"),
        ("print necktie", "necktie"),
        ("striped necktie", "necktie"),
        ("checkered scarf", "scarf"),
        ("multicolored scarf", "scarf"),
        ("plaid scarf", "scarf"),
        ("print scarf", "scarf"),
        ("striped scarf", "scarf"),
        ("headscarf", "scarf"),
        ("scarf over mouth", "scarf"),
        ("usekh collar", "necklace"),
        ("anchor necklace", "necklace"),
        ("gold necklace", "necklace"),
        ("pearl necklace", "necklace"),
        ("silver necklace", "necklace"),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == {broader}

    for compound, expected in (
        ("multicolored choker", {"choker"}),
        ("yellow collar", {"collar"}),
        ("checkered collar", {"collar"}),
        ("lace collar", {"collar"}),
        ("o-ring collar", {"collar"}),
        ("padlocked collar", {"collar", "padlock"}),
        ("two-tone scarf", {"multicolored scarf"}),
        ("gradient scarf", {"scarf"}),
        ("unworn scarf", {"scarf", "unworn clothes"}),
        ("multiple necklaces", {"necklace"}),
        ("glowing necklace", {"glowing jewelry", "necklace"}),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == expected

    assert {
        item.display
        for item in service.suggest(["glowing necklace"], max_depth=2)
    } == {"glowing jewelry", "jewelry", "necklace"}

    assert not service.suggest(["choker"], max_depth=2)
    for compound, expected in (
        ("black choker", {"choker"}),
        ("ribbon choker", {"choker", "ribbon"}),
        ("gold choker", {"choker"}),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=2)
        } == expected
    assert {
        item.display for item in service.suggest(["pendant choker"], max_depth=2)
    } == {"choker", "pendant", "jewelry"}
    assert {
        item.display for item in service.suggest(["frilled choker"], max_depth=1)
    } == {"choker", "frills"}
    assert {
        item.display
        for item in service.suggest(["lace-trimmed choker"], max_depth=1)
    } == {"choker", "lace trim"}
    assert {
        item.display for item in service.suggest(["pendant choker"], max_depth=1)
    } == {"choker", "pendant"}
    assert {
        item.display
        for item in service.suggest(["diagonal-striped necktie"], max_depth=1)
    } == {"striped necktie"}
    assert {
        item.display
        for item in service.suggest(["necktie between breasts"], max_depth=1)
    } == {"necktie", "between breasts"}
    assert {
        item.display for item in service.suggest(["holding necklace"], max_depth=1)
    } == {"necklace", "holding"}
    assert {
        item.display for item in service.suggest(["heart pendant"], max_depth=1)
    } == {"pendant"}
    assert {
        item.display for item in service.suggest(["pendant watch"], max_depth=1)
    } == {"pendant", "watch"}

    for non_projecting in (
        "detached collar", "fur collar", "fur-trimmed collar", "high collar",
        "open collar", "popped collar", "amulet",
    ):
        assert not service.suggest([non_projecting], max_depth=1)


def test_upper_garment_semantics_preserve_exact_base_and_modifier_scope(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for base in ("cardigan", "hoodie", "sweater", "tank top", "vest"):
        for color in (
            "aqua", "black", "blue", "brown", "green", "grey",
            "orange", "pink", "purple", "red", "white", "yellow",
        ):
            suggestions = {
                item.display
                for item in service.suggest([f"{color} {base}"], max_depth=1)
            }
            assert suggestions == {base}
            assert color not in suggestions

    for color in (
        "aqua", "black", "blue", "brown", "green", "grey",
        "orange", "pink", "purple", "red", "white", "yellow",
    ):
        suggestions = {
            item.display
            for item in service.suggest(
                [f"{color} sweater vest"], max_depth=1
            )
        }
        assert suggestions == {"sweater vest"}
        assert color not in suggestions

    for compound, broader in (
        ("ribbed cardigan", "cardigan"),
        ("cropped hoodie", "hoodie"),
        ("naked hoodie", "hoodie"),
        ("print hoodie", "hoodie"),
        ("striped hoodie", "hoodie"),
        ("two-tone hoodie", "hoodie"),
        ("cropped sweater", "sweater"),
        ("naked sweater", "sweater"),
        ("open-chest sweater", "sweater"),
        ("striped sweater", "sweater"),
        ("sweater tucked in", "sweater"),
        ("cardigan vest", "vest"),
        ("collared vest", "vest"),
        ("cropped vest", "vest"),
        ("load bearing vest", "vest"),
        ("metamoran vest", "vest"),
        ("plaid vest", "vest"),
        ("striped vest", "vest"),
        ("sweater vest", "vest"),
        ("virgin killer sweater", "sweater dress"),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == {broader}

    assert not service.suggest(["hoodie"], max_depth=1)
    assert {
        item.display
        for item in service.suggest(["cardigan around waist"], max_depth=1)
    } == {"cardigan", "clothes around waist"}
    assert {
        item.display
        for item in service.suggest(["hooded cardigan"], max_depth=1)
    } == {"cardigan", "hood"}
    assert {
        item.display for item in service.suggest(["open cardigan"], max_depth=1)
    } == {"cardigan", "open clothes"}
    assert {
        item.display
        for item in service.suggest(["black cropped hoodie"], max_depth=1)
    } == {"black hoodie", "cropped hoodie"}
    assert {
        item.display for item in service.suggest(["open hoodie"], max_depth=1)
    } == {"hoodie", "open clothes"}
    assert {
        item.display
        for item in service.suggest(["open blue hoodie"], max_depth=1)
    } == {"blue hoodie", "open hoodie"}
    assert {
        item.display
        for item in service.suggest(["striped pink hoodie"], max_depth=1)
    } == {"pink hoodie", "striped hoodie"}
    assert {
        item.display
        for item in service.suggest(["hooded sweater"], max_depth=1)
    } == {"hood", "sweater"}
    assert {
        item.display
        for item in service.suggest(["off-shoulder sweater"], max_depth=1)
    } == {"off shoulder", "sweater"}
    assert {
        item.display
        for item in service.suggest(["sweater around waist"], max_depth=1)
    } == {"clothes around waist", "sweater"}
    assert {
        item.display
        for item in service.suggest(["turtleneck sweater"], max_depth=1)
    } == {"sweater", "turtleneck"}
    assert {
        item.display
        for item in service.suggest(["bulletproof vest"], max_depth=1)
    } == {"body armor", "vest"}
    assert {
        item.display for item in service.suggest(["hooded vest"], max_depth=1)
    } == {"hood", "vest"}
    assert {
        item.display for item in service.suggest(["open vest"], max_depth=1)
    } == {"open clothes", "vest"}
    assert not service.suggest(["virgin destroyer sweater"], max_depth=2)


def test_cape_cloak_semantics_preserve_garment_and_modifier_scope(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for base in ("cape", "capelet", "cloak"):
        for color in (
            "aqua", "black", "blue", "brown", "green", "grey",
            "orange", "pink", "purple", "red", "white", "yellow",
        ):
            suggestions = {
                item.display
                for item in service.suggest([f"{color} {base}"], max_depth=1)
            }
            assert suggestions == {base}
            assert color not in suggestions

    for compound, broader in (
        ("argyle cape", "cape"),
        ("checkered cape", "cape"),
        ("detached cape", "cape"),
        ("fur cape", "cape"),
        ("gradient cape", "cape"),
        ("multicolored cape", "cape"),
        ("naked cape", "cape"),
        ("plaid cape", "cape"),
        ("print cape", "cape"),
        ("side cape", "cape"),
        ("striped cape", "cape"),
        ("torn cape", "cape"),
        ("two-sided cape", "cape"),
        ("two-tone cape", "cape"),
        ("wing cape", "cape"),
        ("fur capelet", "capelet"),
        ("multicolored capelet", "capelet"),
        ("naked capelet", "capelet"),
        ("plaid capelet", "capelet"),
        ("torn capelet", "capelet"),
        ("two-sided capelet", "capelet"),
        ("two-tone capelet", "capelet"),
        ("side capelet", "capelet"),
        ("striped capelet", "capelet"),
        ("checkered cloak", "cloak"),
        ("collared cloak", "cloak"),
        ("fur cloak", "cloak"),
        ("invisibility cloak", "cloak"),
        ("multicolored cloak", "cloak"),
        ("naked cloak", "cloak"),
        ("plaid cloak", "cloak"),
        ("striped cloak", "cloak"),
        ("torn cloak", "cloak"),
        ("two-sided cloak", "cloak"),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == {broader}

    for compound, expected in (
        ("ribbon-trimmed cape", {"cape", "ribbon trim"}),
        ("lace-trimmed cape", {"cape", "lace trim"}),
        ("cape umbrella", {"cape"}),
        ("blanket cape", {"blanket"}),
        ("frilled cape", {"cape", "frills"}),
        ("fur-trimmed cape", {"cape", "fur trim"}),
        ("hooded cape", {"cape", "hood"}),
        ("see-through cape", {"cape", "see-through clothes"}),
        ("unworn cape", {"cape", "unworn clothes"}),
        (
            "holding unworn cape",
            {"holding unworn clothes", "unworn cape"},
        ),
        ("frilled capelet", {"capelet", "frills"}),
        ("fur-trimmed capelet", {"capelet", "fur trim"}),
        ("hooded capelet", {"capelet", "hood"}),
        ("lace-trimmed capelet", {"capelet", "lace trim"}),
        ("ribbon-trimmed capelet", {"capelet", "ribbon trim"}),
        ("see-through capelet", {"capelet", "see-through clothes"}),
        ("unworn capelet", {"capelet", "unworn clothes"}),
        ("vertical-striped capelet", {"striped capelet"}),
        ("frilled cloak", {"cloak", "frills"}),
        ("fur-trimmed cloak", {"cloak", "fur trim"}),
        ("hooded cloak", {"cloak", "hood"}),
        ("lace-trimmed cloak", {"cloak", "lace trim"}),
        ("open cloak", {"cloak", "open clothes"}),
        ("unworn cloak", {"cloak", "unworn clothes"}),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == expected

    for deliberately_non_projecting in (
        "floating cape", "shared cape", "waist cape", "no cape",
        "barber cape",
    ):
        assert not service.suggest([deliberately_non_projecting], max_depth=2)

    assert {
        item.display
        for item in service.suggest(["vertical-striped capelet"], max_depth=2)
    } == {"capelet", "striped capelet"}
    assert {
        item.display
        for item in service.suggest(["ribbon-trimmed cape"], max_depth=2)
    } == {"cape", "ribbon", "ribbon trim"}
    for compound, expected in (
        ("argyle cape", {"cape"}),
        ("gradient cape", {"cape"}),
        ("two-tone capelet", {"capelet"}),
        ("striped capelet", {"capelet"}),
        ("multicolored cloak", {"cloak"}),
        ("checkered cloak", {"cloak"}),
        ("striped cloak", {"cloak"}),
        ("invisibility cloak", {"cloak"}),
        ("blanket cape", {"blanket"}),
        ("cape umbrella", {"cape"}),
    ):
        assert {
            item.display
            for item in service.suggest([compound], max_depth=2)
        } == expected


def test_wings_existence_semantics_preserve_representation_and_anatomy_scope(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, expected in (
        ("winged heart", {"heart"}),
        ("winged heart tattoo", {"heart tattoo"}),
        ("winged bag", {"bag"}),
        ("wing tattoo", {"tattoo"}),
        ("too many wings", {"multiple wings"}),
        ("bowed wings", {"wings"}),
        ("shared wings", {"wings"}),
        ("wing biting", {"biting", "wings"}),
        ("prehensile wings", {"wings"}),
        ("iridescent wings", {"wings"}),
        ("inverted wings", {"wings"}),
        ("wings hidden", {"wings"}),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == expected

    for deliberately_non_projecting in (
        "wing print", "severed wings", "wing amputee",
    ):
        assert not service.suggest([deliberately_non_projecting], max_depth=2)

    assert {
        item.display
        for item in service.suggest(["winged heart tattoo"], max_depth=2)
    } == {"heart tattoo", "tattoo"}
    assert {
        item.display
        for item in service.suggest(["too many wings"], max_depth=2)
    } == {"multiple wings", "wings"}
    assert "wings" not in {
        item.display
        for item in service.suggest(["winged heart"], max_depth=2)
    }


def test_outerwear_existence_semantics_preserve_garment_and_state_scope(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, expected in (
        ("backless jacket", {"jacket"}),
        ("belted jacket", {"jacket"}),
        ("fbi jacket", {"jacket"}),
        ("naked cardigan", {"cardigan"}),
        ("cardigan partially removed", {"cardigan", "off shoulder"}),
        ("cardigan on shoulders", {"cardigan"}),
        ("multicolored cardigan", {"cardigan"}),
        ("plaid cardigan", {"cardigan"}),
        ("print cardigan", {"cardigan"}),
        ("striped cardigan", {"cardigan"}),
        ("unworn cardigan", {"cardigan", "unworn clothes"}),
        ("multicolored hoodie", {"hoodie"}),
        ("utility vest", {"vest"}),
        ("naked vest", {"vest"}),
        ("unworn vest", {"vest", "unworn clothes"}),
        ("tied tank top", {"tank top"}),
        ("torn tank top", {"tank top", "torn clothes"}),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == expected

    assert not service.suggest(["coat rack"], max_depth=2)
    assert tags.find("black leather jacket").id == "black_leather_jacket"
    assert {"black jacket", "leather jacket"} <= {item.display for item in service.suggest(["black leather jacket"], max_depth=2)}

    assert {
        item.display
        for item in service.suggest(["plaid cardigan"], max_depth=2)
    } == {"cardigan"}
    assert "belt" not in {
        item.display
        for item in service.suggest(["belted jacket"], max_depth=2)
    }
    assert "nude" not in {
        item.display
        for item in service.suggest(["naked vest"], max_depth=2)
    }


def test_leotard_existence_semantics_preserve_garment_and_theme_scope(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, expected in (
        ("checkered leotard", {"leotard"}),
        ("chinese-styled leotard", {"leotard"}),
        ("denim leotard", {"leotard"}),
        ("half-leotard", {"leotard"}),
        ("maid leotard", {"leotard"}),
        ("plaid leotard", {"leotard"}),
        ("rainbow leotard", {"multicolored leotard"}),
        ("sailor leotard", {"leotard", "sailor collar"}),
        ("santa leotard", {"leotard", "santa costume"}),
        ("wet leotard", {"leotard", "wet clothes"}),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == expected

    for compound, forbidden in (
        ("checkered leotard", {"checkered", "argyle clothes"}),
        ("chinese-styled leotard", {"china dress", "chinese clothes"}),
        ("denim leotard", {"denim", "blue leotard", "jeans"}),
        ("half-leotard", {"nude", "breasts", "strapless leotard"}),
        ("maid leotard", {"maid", "maid headdress", "apron"}),
        ("rainbow leotard", {"rainbow", "gradient leotard"}),
        ("sailor leotard", {"sailor", "serafuku", "school uniform"}),
        ("santa leotard", {"santa hat", "christmas"}),
        ("wet leotard", {"see-through leotard", "sweat", "water"}),
    ):
        assert not forbidden & {
            item.display for item in service.suggest([compound], max_depth=2)
        }


def test_lower_body_existence_semantics_preserve_garment_and_action_scope(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, expected in (
        ("cross-laced pants", {"pants"}),
        ("fringe-trimmed pants", {"pants"}),
        ("fur pants", {"pants"}),
        ("gingham pants", {"pants"}),
        ("mismatched pants", {"pants"}),
        ("pants around one ankle", {"pants around one leg"}),
        ("pants tied over head", {"pants"}),
        ("ribbed pants", {"pants"}),
        ("spiked pants", {"pants"}),
        ("stitched pants", {"pants"}),
        ("studded pants", {"pants"}),
        ("suspender pants", {"pants"}),
        ("tear-away pants", {"pants"}),
        ("gold thighhighs", {"thighhighs"}),
        ("wet socks", {"socks", "wet clothes"}),
        ("holding sock", {"holding unworn clothes", "unworn socks"}),
        ("removing sock", {"socks"}),
        ("unworn kneehighs", {"kneehighs", "unworn clothes"}),
        ("thighhighs under pantyhose", {"pantyhose", "thighhighs"}),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == expected

    for compound, forbidden in (
        ("cross-laced pants", {"lace", "front-tie pants"}),
        ("fringe-trimmed pants", {"frills", "fur trim"}),
        ("fur pants", {"fur", "fur-trimmed pants", "furry"}),
        ("gingham pants", {"gingham", "checkered pants", "plaid pants"}),
        ("mismatched pants", {"two-tone pants", "asymmetrical pants"}),
        ("pants around one ankle", {"pants rolled up", "nude", "underwear"}),
        (
            "pants tied over head",
            {"hat", "object on head", "wardrobe error", "restrained"},
        ),
        ("ribbed pants", {"striped pants", "pinstripe pants"}),
        ("spiked pants", {"studded pants", "torn pants"}),
        ("stitched pants", {"torn pants", "scar"}),
        ("studded pants", {"spiked pants", "polka dot", "belt"}),
        ("suspender pants", {"overalls", "suspender skirt"}),
        ("tear-away pants", {"torn pants", "open pants", "pants pull"}),
        ("gold thighhighs", {"gold", "yellow thighhighs"}),
        ("wet socks", {"see-through socks", "sweat", "water"}),
        ("holding sock", {"removing sock", "sock pull"}),
        ("removing sock", {"sock pull", "unworn socks", "barefoot"}),
        ("unworn kneehighs", {"no socks", "unworn thighhighs", "barefoot"}),
        (
            "thighhighs under pantyhose",
            {
                "thighhighs over pantyhose",
                "thighband pantyhose",
                "see-through pantyhose",
            },
        ),
    ):
        assert not forbidden & {
            item.display for item in service.suggest([compound], max_depth=2)
        }


def test_belt_existence_semantics_preserve_attachment_and_function_scope(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, expected in (
        ("belt bow", {"bow"}),
        ("belt charm", {"belt", "charm (object)"}),
        ("belt flower", {"belt"}),
        ("denim belt", {"belt"}),
        ("flotation belt", {"belt"}),
        ("hair belt", {"belt", "hair ornament"}),
        ("horn belt", {"belt", "horn ornament"}),
        ("rainbow belt", {"multicolored belt"}),
        ("safety belt", {"belt"}),
        ("scarf belt", {"scarf"}),
        ("shoe belt", {"belt"}),
        ("belt boots", {"boots", "shoe belt"}),
        ("skull belt", {"belt"}),
        ("sleeve belt", {"belt"}),
        ("tail belt", {"belt", "tail ornament"}),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == expected

    for compound, forbidden in (
        ("belt bow", {"belt", "belt buckle"}),
        ("belt charm", {"belt pouch"}),
        ("belt flower", {"flower", "flower ornament"}),
        ("denim belt", {"denim", "blue belt", "leather belt"}),
        ("flotation belt", {"safety belt", "utility belt", "water"}),
        ("hair belt", {"hairband", "headband", "hat belt"}),
        ("horn belt", {"horns", "horn ring", "horn band legwear"}),
        ("rainbow belt", {"rainbow", "striped belt"}),
        ("safety belt", {"seatbelt", "harness", "utility belt"}),
        ("scarf belt", {"sash", "clothes around waist", "belt"}),
        ("shoe belt", {"ankle strap", "leg belt"}),
        ("skull belt", {"skull", "skull print", "skull ornament"}),
        ("sleeve belt", {"sleeve garter", "sleeve cuffs", "arm belt"}),
        ("tail belt", {"tail garter", "horn belt", "leg belt"}),
    ):
        assert not forbidden & {
            item.display for item in service.suggest([compound], max_depth=2)
        }


def test_legwear_semantics_preserve_length_layer_and_modifier_scope(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for base in ("socks", "thighhighs", "pantyhose"):
        for color in (
            "aqua", "black", "blue", "brown", "green", "grey",
            "orange", "pink", "purple", "red", "white", "yellow",
        ):
            suggestions = {
                item.display
                for item in service.suggest([f"{color} {base}"], max_depth=1)
            }
            assert suggestions == {base}
            assert color not in suggestions

    for compound, expected in (
        ("over-kneehighs", {"thighhighs"}),
        ("hiphighs", {"thighhighs"}),
        ("vertical-striped socks", {"striped socks"}),
        ("unworn socks", {"socks", "unworn clothes"}),
        ("frilled socks", {"socks", "frills"}),
        ("fishnet socks", {"socks", "fishnets"}),
        ("lace-trimmed socks", {"socks", "lace trim"}),
        ("see-through socks", {"socks", "see-through clothes"}),
        ("socks over pantyhose", {"socks", "pantyhose"}),
        ("pantyhose around one leg", {"pantyhose pull"}),
        ("thighhighs over pantyhose", {"thighhighs", "pantyhose"}),
        ("fishnet thighhighs", {"thighhighs", "fishnets"}),
        ("see-through thighhighs", {"thighhighs", "see-through clothes"}),
        ("black striped thighhighs", {"black thighhighs", "striped thighhighs"}),
        ("blue striped thighhighs", {"blue thighhighs", "striped thighhighs"}),
        ("fishnet pantyhose", {"pantyhose", "fishnets"}),
        ("see-through pantyhose", {"pantyhose", "see-through clothes"}),
        ("no socks", {"shoes"}),
        ("vibrator in thighhighs", {"thighhighs"}),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == expected

    for exact_compound, detached_values in (
        ("black striped thighhighs", {"black", "striped"}),
        ("blue striped thighhighs", {"blue", "striped"}),
    ):
        assert not detached_values & {
            item.display
            for item in service.suggest([exact_compound], max_depth=2)
        }
    assert not service.suggest(["thighhigh gaiters"], max_depth=2)


def test_hairband_headband_semantics_preserve_placement_and_modifier_scope(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, base, detached in (
        ("black hairband", "hairband", "black"),
        ("silver hairband", "hairband", "silver"),
        ("black headband", "headband", "black"),
        ("yellow headband", "headband", "yellow"),
    ):
        suggestions = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert suggestions == {base}
        assert detached not in suggestions

    for compound, expected in (
        ("frilled hairband", {"hairband", "frills"}),
        ("rabbit ear hairband", {"animal ear hairband"}),
        ("gold hairband", {"hairband"}),
        ("animal ear headband", {"headband", "fake animal ears"}),
        ("mongkhon", {"headband"}),
        ("lace-trimmed headband", {"headband", "lace trim"}),
        ("unworn headband", {"headband"}),
        ("gold headband", {"headband"}),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == expected

    assert not service.suggest(["hairband"], max_depth=2)
    assert not service.suggest(["headband"], max_depth=2)
    assert not service.suggest(["forehead protector"], max_depth=2)
    assert "gold" not in {
        item.display
        for item in service.suggest(["gold hairband"], max_depth=2)
    }
    assert "gold" not in {
        item.display
        for item in service.suggest(["gold headband"], max_depth=2)
    }
    assert not service.suggest(["no headband"], max_depth=2)


def test_hair_color_semantics_preserve_hair_scope_and_visible_components(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, expected, detached in (
        ("black hair", {"hair"}, "black"),
        ("blonde hair", {"hair"}, "yellow"),
        ("dark blue hair", {"blue hair"}, "dark blue"),
        ("silver hair", {"hair"}, "silver"),
        ("two-tone hair", {"multicolored hair"}, "two-tone"),
    ):
        suggestions = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert suggestions == expected
        assert detached not in suggestions

    assert "hair" in {
        item.display
        for item in service.suggest(["dark blue hair"], max_depth=2)
    }
    assert "hair" in {
        item.display
        for item in service.suggest(["two-tone hair"], max_depth=2)
    }
    assert {
        item.display
        for item in service.suggest(["platinum blonde hair"], max_depth=1)
    } == {"blonde hair"}
    assert {
        item.display
        for item in service.suggest(["platinum blonde hair"], max_depth=2)
    } == {"blonde hair", "hair"}
    for source in ("silver hair", "platinum blonde hair"):
        assert not {
            "white hair", "grey hair", "old", "alternate hair color",
        } & {
            item.display
            for item in service.suggest([source], max_depth=2)
        }
    assert "platinum blonde hair" not in {
        item.display
        for item in service.suggest(["silver hair"], max_depth=2)
    }
    assert "silver hair" not in {
        item.display
        for item in service.suggest(["platinum blonde hair"], max_depth=2)
    }

    for compound, expected in (
        ("colored inner hair", {"multicolored hair"}),
        ("colored tips", {"multicolored hair"}),
        ("gradient hair", {"multicolored hair"}),
        ("rainbow hair", {"multicolored hair"}),
        ("blue streaks", {"streaked hair", "blue hair"}),
        ("patterned hair", {"hair"}),
        ("see-through hair", {"hair"}),
        ("arm hair", {"body hair"}),
        ("leg hair", {"body hair"}),
        ("ahegao", {"rolling eyes", "open mouth", "tongue out"}),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == expected

    assert not {"gradient hair", "roots (hair)"} & {
        item.display for item in service.suggest(["colored tips"], max_depth=2)
    }
    assert not {"x-ray", "liquid hair"} & {
        item.display
        for item in service.suggest(["see-through hair"], max_depth=2)
    }
    assert not {"orgasm", "aroused"} & {
        item.display for item in service.suggest(["ahegao"], max_depth=2)
    }
    assert not service.suggest(["gradient streaked purple hair"], max_depth=2)
    assert not service.suggest(["alternate hair color"], max_depth=2)


def test_kimono_semantics_preserve_garment_scope_and_exact_visible_facts(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    for compound, detached in (
        ("black kimono", "black"),
        ("gradient kimono", "gradient clothes"),
        ("short kimono", "short"),
    ):
        suggestions = {
            item.display for item in service.suggest([compound], max_depth=1)
        }
        assert suggestions == {"kimono"}
        assert detached not in suggestions

    for compound, expected in (
        ("frilled kimono", {"kimono", "frills"}),
        ("floral print kimono", {"print kimono", "floral print"}),
        ("pinstripe kimono", {"striped kimono", "pinstripe pattern"}),
        ("open kimono", {"kimono", "open clothes"}),
        ("see-through kimono", {"kimono", "see-through clothes"}),
        ("shirt under kimono", {"kimono", "shirt"}),
        ("funeral kimono", {"black kimono"}),
        ("shiroshouzoku", {"white kimono"}),
        ("short yukata", {"yukata", "short kimono"}),
        ("yukata lift", {"yukata", "kimono lift"}),
    ):
        assert {
            item.display for item in service.suggest([compound], max_depth=1)
        } == expected

    assert "nude" not in {
        item.display
        for item in service.suggest(["naked kimono"], max_depth=2)
    }
    assert not {"ghost", "funeral kimono"} & {
        item.display
        for item in service.suggest(["right-over-left kimono"], max_depth=2)
    }
    assert not service.suggest(["han'eri"], max_depth=2)


def test_on_head_semantics_preserve_occupant_item_and_contact_scope(tmp_path):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)

    assert {
        item.display
        for item in service.suggest(["fruit on head"], max_depth=1)
    } == {"food on head", "fruit"}
    assert {
        item.display
        for item in service.suggest(["diving mask on head"], max_depth=1)
    } == {"diving mask", "goggles on head"}
    assert {
        item.display
        for item in service.suggest(["animal on head"], max_depth=1)
    } == {"on head"}
    assert {
        item.display
        for item in service.suggest(["flower on head"], max_depth=1)
    } == {"flower"}
    assert {
        item.display
        for item in service.suggest(["hands on headphones"], max_depth=1)
    } == {"headphones"}
    for source, expected in (
        ("book on head", {"book", "object on head"}),
        ("dog on head", {"animal on head", "dog"}),
        ("ofuda on head", {"object on head", "ofuda"}),
        ("plant on head", {"object on head", "plant"}),
        (
            "stuffed animal on head",
            {"animal on head", "stuffed animal"},
        ),
    ):
        assert {
            item.display for item in service.suggest([source], max_depth=1)
        } == expected
    assert not service.suggest(["blue nose"], max_depth=2)
    assert tags.find("background character").id == tags.find(
        "background characters"
    ).id
    for deliberately_unshipped in (
        "eyebrows", "pouty lips", "white nose", "mouth in shadow",
        "pillow on head", "symbol in mouth",
    ):
        assert tags.find(deliberately_unshipped) is None
    assert not service.suggest(["leg on head"], max_depth=2)
    assert not service.suggest(["legs on head"], max_depth=2)


def test_body_marking_semantics_preserve_medium_and_scope(tmp_path):
    tags = _effective_tags(tmp_path)
    category_registry = _effective_categories(tmp_path)
    service = RelatedTagSuggestionService(tags, category_registry)

    for source, expected in (
        ("cat tattoo", {"tattoo"}),
        ("forehead tattoo", {"facial tattoo", "tattoo"}),
        ("scar across eye", {"scar on face", "scar"}),
        ("body freckles", {"freckles"}),
        ("bandaid on cheek", {"bandaid on face", "bandaid"}),
        ("clitoris piercing", {"pussy piercing", "piercing"}),
        ("industrial piercing", {"barbell piercing", "piercing"}),
    ):
        assert {
            item.display for item in service.suggest([source], max_depth=2)
        } == expected

    assert not service.suggest(["facepaint"], max_depth=2)
    assert tags.find("tattoos").id == tags.find("tattoo").id
    assert tags.find("beauty mark").id == tags.find("mole").id
    assert tags.find("band-aid").id == tags.find("bandaid").id
    sensitivity = tags.find("bandaid on pussy").content_sensitivity
    assert sensitivity.minimum_rating == "explicit"
    assert sensitivity.content_flags == ["genital anatomy"]
    assert sensitivity.classification_status == "reviewed"
    assert sensitivity.provenance == [{
        "source": "CollectiGen reviewed Tag semantic audit",
        "source_version": "km04_semantic_family_body_markings_001",
        **({} if (ROOT / "public-source.json").is_file() else {
            "reviewed_at": "2026-08-17T04:00:00+00:00",
        }),
    }]


def test_anatomy_semantics_preserve_exact_visibility_and_modifier_scope(tmp_path):
    tags = _effective_tags(tmp_path)
    category_registry = _effective_categories(tmp_path)
    service = RelatedTagSuggestionService(tags, category_registry)
    categories = {
        item["id"]: item
        for item in json.loads(
            (DEFAULTS / "categories.json").read_text(encoding="utf-8")
        )["categories"]
    }

    for source, expected in (
        ("gigantic penis", {"penis"}),
        ("very long tongue", {"long tongue", "tongue"}),
        ("toenail polish", {"nail polish"}),
        ("penis shadow", {"shadow"}),
        ("condom on penis", {"condom", "penis"}),
        ("blue tongue", {"tongue"}),
        ("small breasts", {"breasts"}),
    ):
        assert {
            item.display for item in service.suggest([source], max_depth=2)
        } == expected

    for compatibility_or_partial in (
        "areola", "fake nails", "penis peek", "spread pussy under clothes",
    ):
        assert not service.suggest([compatibility_or_partial], max_depth=2)

    assert categories["anatomy"]["base_tag_policy"] == "none"
    assert categories["nails"]["base_tag_policy"] == "none"
    assert categories["peek"]["base_tag_policy"] == "none"
    assert categories["sexual"]["base_tag_policy"] == "none"
    assert category_registry.direct_category_base("animal_penis").base_tag_id == "animal_penis"
    assert category_registry.direct_category_base("animal_pussy").base_tag_id == "animal_pussy"
    assert tags.find("areola").category == 'areola'
    assert tags.find("fake nails").category == 'nails'
    assert tags.find("penis awe").category == "expression"
    assert tags.find("penis shadow").category == "shadow"
    assert tags.find("urethra").category == "anatomy"


def test_image_level_semantics_avoid_vague_light_and_metadata_projection(tmp_path):
    tags = _effective_tags(tmp_path)
    category_registry = _effective_categories(tmp_path)
    service = RelatedTagSuggestionService(tags, category_registry)
    categories = {
        item["id"]: item
        for item in json.loads(
            (DEFAULTS / "categories.json").read_text(encoding="utf-8")
        )["categories"]
    }

    assert categories["lighting"]["name"] == "Lighting"
    assert categories["lighting"]["base_tag_policy"] == "none"
    for exact in ("backlighting", "sidelighting", "side lighting"):
        assert "light" not in {
            item.display for item in service.suggest([exact], max_depth=2)
        }

    assert tags.find("light").category == "uncategorized"
    assert tags.find("flashlight").category == "objects"
    assert tags.find("morning").category == "time_theme"
    assert tags.find("high dynamic range").category == "artstyle"
    assert tags.find("happy birthday").category == "text"
    assert tags.find("christmas tree").category == "objects"
    assert tags.find("after paizuri").category == "sex"
    assert tags.find("2008").category == 'source_year'
    assert tags.find("1970s (style)").category == "artstyle"
    assert tags.find("2000s (style)").category == "artstyle"
    assert tags.find("metallic luster").category == "effects"


def test_theme_style_and_modifier_semantics_preserve_scoped_meaning(tmp_path):
    tags = _effective_tags(tmp_path)
    category_registry = _effective_categories(tmp_path)
    service = RelatedTagSuggestionService(tags, category_registry)
    categories = {
        item["id"]: item
        for item in json.loads(
            (DEFAULTS / "categories.json").read_text(encoding="utf-8")
        )["categories"]
    }

    for source, expected in (
        ("photorealistic", {"realistic"}),
        ("dark fantasy", {"fantasy"}),
        ("cyberpunk", {"science fiction"}),
        ("black striped", {"striped"}),
        ("multicolored striped", {"striped"}),
        ("tiger striped", {"striped"}),
        ("vertical striped", {"striped"}),
        ("white striped", {"striped"}),
    ):
        assert {
            item.display for item in service.suggest([source], max_depth=2)
        } == expected

    for scoped_or_nonprojecting in (
        "abstract", "anchor", "anchor symbol", "cgi", "creepy", "cute",
        "dark aesthetic", "dull", "glossy", "iridescent", "large", "lewd",
        "long", "low quality", "low resolution", "metalic", "neon",
        "semi-realistic", "shiny", "short", "small", "striped", "surreal",
        "uncanny",
    ):
        assert not service.suggest([scoped_or_nonprojecting], max_depth=2)

    assert categories["artstyle"]["name"] == "Art Style & Medium"
    assert categories["artstyle"]["parent_id"] == "image"
    assert categories["style"]["name"] == "Realism & Rendering"
    assert categories["style"]["base_tag_policy"] == "none"
    assert categories["theme"]["name"] == "Theme & Mood"
    assert categories["image_quality"]["name"] == "Image Quality"
    assert categories["style_2"]["name"] == "Surface Appearance"
    assert categories["striped"]["name"] == "Striped Patterns"
    assert tags.find("anchor").category == "objects"
    assert tags.find("low quality").category == "image_quality"
    assert tags.find("low resolution").category == "image_quality"
    assert tags.find("lowres").display == "low resolution"
    assert tags.find("metallic luster").category == "effects"


def test_apparel_equipment_semantics_preserve_role_garment_and_material_scope(tmp_path):
    tags = _effective_tags(tmp_path)
    category_registry = _effective_categories(tmp_path)
    service = RelatedTagSuggestionService(tags, category_registry)
    categories = {
        item["id"]: item
        for item in json.loads(
            (DEFAULTS / "categories.json").read_text(encoding="utf-8")
        )["categories"]
    }

    for source, expected in (
        ("black armor", {"armor"}),
        ("gold armor", {"armor"}),
        ("power armor", {"full armor", "armor"}),
        ("sailor shirt", {"sailor collar", "shirt"}),
        ("aqua sailor collar", {"sailor collar"}),
        ("police badge", {"badge"}),
        ("nose ring", {"nose piercing", "piercing"}),
        (
            "cat ear headphones",
            {"animal ear headphones", "fake animal ears"},
        ),
        ("black tube top", {"tube top"}),
        ("brown mittens", {"mittens"}),
    ):
        assert {
            item.display for item in service.suggest([source], max_depth=2)
        } == expected

    for non_projecting in (
        "black crop top", "black uniform", "cloth", "cotton", "lace",
        "plastic", "satin", "silk",
    ):
        assert not service.suggest([non_projecting], max_depth=2)

    assert categories["clothing_tops"]["base_tag_policy"] == "none"
    assert category_registry.direct_category_base("subject_occupation").base_tag_id == "uniform"
    assert categories["modifier_material"]["base_tag_policy"] == "none"
    assert categories["sailor_uniform"]["name"] == "Sailor-Style Uniforms"
    assert categories["sailor_uniform"]["base_tag_policy"] == "none"
    assert categories["wrap"]["base_tag_policy"] == "none"
    assert category_registry.direct_category_base("crop_top").base_tag_id == "crop_top"
    assert category_registry.direct_category_base("headphones").base_tag_id == "headphones"
    assert category_registry.direct_category_base("tube_top").base_tag_id == "tube_top"
    assert "material evidence" in tags.find("cotton").notes
    assert "material" in tags.find("plastic").notes


def test_scene_spatial_semantics_preserve_exact_setting_and_framing_scope(tmp_path):
    tags = _effective_tags(tmp_path)
    category_registry = _effective_categories(tmp_path)
    service = RelatedTagSuggestionService(tags, category_registry)
    categories = {
        item["id"]: item
        for item in json.loads(
            (DEFAULTS / "categories.json").read_text(encoding="utf-8")
        )["categories"]
    }

    for source, expected in (
        ("very wide shot", {"wide shot"}),
        ("in teacup", {"in cup", "in container", "teacup", "cup"}),
        ("hand under shirt", {"hand under clothes"}),
        ("under kotatsu", {"under table"}),
        ("bamboo forest", {"forest"}),
        ("reflective floor", {"floor", "reflection"}),
        ("tree shade", {"shade"}),
        ("colored shadow", {"shadow"}),
        ("dawn", {"twilight"}),
        ("gaming chair", {"swivel chair", "chair"}),
        ("deck chair", {"folding chair", "chair"}),
        ("invisible chair", {"sitting"}),
    ):
        assert {
            item.display for item in service.suggest([source], max_depth=2)
        } == expected

    for compatibility_or_nonprojecting in (
        "beach chair", "bust shot", "dark", "darkness", "drop shadow",
        "hands entering frame", "in water", "interior", "underwater",
    ):
        assert not service.suggest([compatibility_or_nonprojecting], max_depth=2)

    assert categories["scene"]["base_tag_policy"] == "none"
    assert categories["scene_location"]["base_tag_policy"] == "none"
    assert categories["scene_background"]["base_tag_policy"] == "none"
    assert categories["camera_angle"]["name"] == "Viewpoint & Framing"
    assert categories["camera_angle"]["base_tag_policy"] == "none"
    assert categories["time"]["base_tag_policy"] == "none"
    assert category_registry.direct_category_base("dark").base_tag_id == "darkness"
    assert categories["furniture"]["base_tag_policy"] == "none"
    assert categories["in"]["base_tag_policy"] == "none"
    assert categories["under"]["base_tag_policy"] == "none"
    assert tags.find("car interior").category == "scene_location"
    assert tags.find("underwater").category == "scene_location"
    assert tags.find("invisible chair").category == "sitting"
    assert tags.find("handprint").category == "shapes"
    assert tags.find("drop shadow").category == "composition"
    assert tags.find("beach chair").category == 'furniture'
    assert tags.find("interior").category == "uncategorized"
    assert tags.find("in water").category == 'in'


def test_reviewed_semantic_candidate_ranking_uses_effective_unresolved_exact_pages():
    tags = [
        {"display": "lower", "category": "uncategorized", "notes": ""},
        {"display": "higher", "category": "uncategorized", "notes": "Community-confirmed reusable vocabulary."},
        {"display": "already reviewed", "category": "uncategorized", "notes": ""},
        {"display": "already categorized", "category": "objects", "notes": ""},
        {"display": "useful note", "category": "uncategorized", "notes": "A useful reviewed definition."},
    ]
    audits = ({"decisions": ({"tag": "already reviewed"},)},)
    wiki = (
        {"title": "lower", "body": "Lower page", "post_count": 12},
        {"title": "higher", "body": "Higher page", "post_count": 80},
        {"title": "already reviewed", "body": "Reviewed page", "post_count": 900},
        {"title": "already categorized", "body": "Categorized page", "post_count": 700},
        {"title": "useful note", "body": "Defined page", "post_count": 600},
        {"title": "deleted", "body": "Deleted page", "post_count": 1000, "is_deleted": True},
    )
    ranked = rank_reviewed_tag_semantic_candidates(tags, audits, wiki)
    assert [(item.tag, item.observation_count) for item in ranked] == [
        ("higher", 80),
        ("lower", 12),
    ]


def test_reviewed_semantic_holds_reject_an_active_relationship(tmp_path):
    tags = _effective_tags(tmp_path)
    audit_dir = tmp_path / "audits"
    audit_dir.mkdir()
    source = {
        "schema_version": 1,
        "cohort_id": "contradicted-hold",
        "reviewed_at": "2026-08-11T00:00:00+00:00",
        "research_source": {"version": "test"},
        "decisions": [
            {
                "tag": "knife",
                "category": "weapon",
                "notes": "A reviewed knife meaning that is long enough for this validation fixture.",
            }
        ],
        "relationships": [
            {
                "kind": "specificity",
                "source": "knife",
                "targets": ["weapon"],
                "reason": "This deliberately contradicts the explicit hold.",
            }
        ],
        "holds": [
            {
                "subject": "knife",
                "field": "Broader Tag",
                "candidates": ["weapon"],
                "reason": "A generic knife may instead be a utensil or non-weapon cutting tool.",
            }
        ],
    }
    (audit_dir / "held.json").write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(ValueError, match="explicitly held relationship"):
        build_reviewed_tag_semantic_relationships(tags, audit_dir)
def test_approved_identity_merges_compile_as_recoverable_lifecycle_and_aliases():
    compilation = compile_reviewed_tag_semantic_defaults(
        DEFAULTS,
        AUDITS,
        identity_resolution_path=IDENTITY_RESOLUTIONS,
    )
    historical = load_tag_default_compilation_source(
        DEFAULTS,
        include_removed_tag_ids=compilation.payload["removed_tag_ids"],
    )
    redirects, aliases = reviewed_tag_identity_merge_plan(
        historical.tags,
        IDENTITY_RESOLUTIONS,
    )

    assert compilation.approved_merge_count == 97
    assert len(redirects) == 97
    assert len(aliases) == 97
    assert set(redirects).issubset(compilation.payload["removed_tag_ids"])
    assert all(
        compilation.payload["merged_tag_ids"].get(donor_id) == survivor_id
        for donor_id, survivor_id in redirects.items()
    )

    relationships = compile_default_tag_relationships(
        DEFAULTS,
        AUDITS,
        IDENTITY_RESOLUTIONS,
        promoted_payload=compilation.payload,
    )
    merged_aliases = [
        item
        for item in relationships.payload["relationships"]
        if dict(item.get("details", ())).get("default_compiler")
        == "reviewed_tag_identity_merges_v1"
    ]
    assert relationships.identity_merge_alias_count == 97
    assert len(merged_aliases) == 97
    assert {
        item["endpoints"][0]["id"] for item in merged_aliases
    } == set(aliases)


def test_approved_retirements_leave_exact_recovery_records_outside_live_authority():
    audits = load_reviewed_tag_semantic_audits(AUDITS)
    compilation = compile_reviewed_tag_semantic_defaults(
        DEFAULTS,
        AUDITS,
        identity_resolution_path=IDENTITY_RESOLUTIONS,
    )
    historical = load_tag_default_compilation_source(
        DEFAULTS,
        include_removed_tag_ids=compilation.payload["removed_tag_ids"],
    )
    retirements = reviewed_tag_retirement_plan(historical.tags, audits)

    guidance=reviewed_tag_retirement_guidance(compilation.payload["tags"],audits)
    shipped=json.loads((DEFAULTS/"promoted_tags.json").read_text(encoding="utf-8"))
    shipped_guidance={item["id"]:item["retirement_guidance"] for item in shipped["tags"] if "retirement_guidance" in item}
    assert shipped_guidance==guidance
    assert {item["id"]:item["retirement_guidance"] for item in compilation.payload["tags"] if "retirement_guidance" in item}==guidance
    assert sanitize_public_default(guidance)==guidance
    assert "yellow_footwear" not in guidance  # Restored broad identity, not a router.
    assert all(item["schema_version"]==1 and item["reviewed"] and item["reason"] for item in guidance.values())

    assert compilation.retirement_count == len(retirements) == 17
    assert set(retirements).issubset(compilation.payload["removed_tag_ids"])
    assert not set(retirements).intersection(compilation.payload["merged_tag_ids"])
    assert not {
        source: target
        for source, target in compilation.payload["merged_tag_ids"].items()
        if target in retirements
    }
    assert {
        "cross-laced_footwear",
        "fur-trimmed_footwear",
        "o-ring_swimsuit",
    }.isdisjoint(compilation.payload["removed_tag_ids"])
    assert set(retirements).issubset({
        str(item.get("id") or "") for item in historical.tags
    })

    layers = [
        json.loads((DEFAULTS / name).read_text(encoding="utf-8"))["tags"]
        for name in ("foundation_tags.json", "community_tags.json")
    ]
    layers.append(compilation.payload["tags"])
    effective = resolve_effective_tag_defaults(
        layers,
        removed_tag_ids=compilation.payload["removed_tag_ids"],
        merged_tag_ids=compilation.payload["merged_tag_ids"],
    )
    assert not effective.findings
    assert not set(retirements).intersection({
        str(item.get("id") or "") for item in effective.tags
    })
    assert not set(retirements.values()).intersection({
        normalize_tag(str(item.get("display") or "")) for item in effective.tags
    })

    relationships = compile_default_tag_relationships(
        DEFAULTS,
        AUDITS,
        IDENTITY_RESOLUTIONS,
        promoted_payload=compilation.payload,
    )
    retirement_endpoint_ids = set(retirements) | {
        source
        for source, target in compilation.payload["merged_tag_ids"].items()
        if target in retirements
    }
    assert not {
        str(endpoint.get("id") or "")
        for relationship in relationships.payload["relationships"]
        for endpoint in relationship.get("endpoints", ())
        if isinstance(endpoint, dict) and endpoint.get("kind") == "tag"
    }.intersection(retirement_endpoint_ids)


def test_approved_identity_merge_aliases_resolve_every_historical_donor(tmp_path):
    effective = load_effective_tag_defaults(DEFAULTS)
    historical = load_tag_default_compilation_source(
        DEFAULTS,
        include_removed_tag_ids=effective.removed_tag_ids,
    )
    path = tmp_path / "tags.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": TagDatabase.SCHEMA_VERSION,
                "tags": list(effective.tags),
                "merge_rules": [],
                "removed_tag_ids": sorted(effective.removed_tag_ids),
                "merged_tag_ids": effective.merged_tag_ids,
            }
        ),
        encoding="utf-8",
    )
    tags = TagDatabase(path)
    aliases = build_reviewed_tag_identity_merge_aliases(
        tags,
        historical.tags,
        IDENTITY_RESOLUTIONS,
    )

    assert len(aliases) == 97
    assert all(
        tags.resolve_tag_id(dict(item.details)["donor_tag_id"])
        == item.target_endpoints[0].id
        for item in aliases
    )


def test_reviewed_semantic_apply_restores_both_defaults_after_second_write_failure(
    tmp_path, monkeypatch,
):
    script_path = ROOT / "tools" / "Apply-ReviewedTagSemantics.py"
    spec = importlib.util.spec_from_file_location(
        "collectigen_apply_reviewed_tag_semantics_test", script_path,
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)

    first = tmp_path / "promoted_tags.json"
    second = tmp_path / "relationships.json"
    first.write_text('{"before": "first"}\n', encoding="utf-8")
    second.write_text('{"before": "second"}\n', encoding="utf-8")
    original_first = first.read_bytes()
    original_second = second.read_bytes()
    original_atomic_json = module._atomic_json
    target_writes = 0

    def fail_second_target_write(path, payload):
        nonlocal target_writes
        if path in {first, second}:
            target_writes += 1
            if target_writes == 2:
                raise OSError("synthetic second-file write failure")
        original_atomic_json(path, payload)

    monkeypatch.setattr(module, "_atomic_json", fail_second_target_write)

    with pytest.raises(OSError, match="synthetic second-file write failure"):
        module._save_verified(
            {
                first: {"after": "first"},
                second: {"after": "second"},
            }
        )

    assert first.read_bytes() == original_first
    assert second.read_bytes() == original_second
    manifests = tuple(
        (tmp_path / "logs" / "tag-semantic-build-backups").glob(
            "*/recovery.json"
        )
    )
    assert len(manifests) == 1
    manifest = json.loads(manifests[0].read_text(encoding="utf-8"))
    assert manifest["status"] == "restored"
    assert {Path(item["target"]).name for item in manifest["files"]} == {
        first.name, second.name,
    }


def test_effective_vocabulary_audit_separates_candidates_from_dispositions():
    script_path = _maintainer_tool_or_skip("Audit-EffectiveTagVocabulary.py")
    spec = importlib.util.spec_from_file_location(
        "collectigen_audit_effective_vocabulary_test", script_path,
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    candidates, dispositions, unresolved, issues = (
        module._collect_existence_review_status(
            [
                {
                    "selection": {
                        "existence_review_candidates": [
                            "alpha",
                            "beta",
                            "gamma",
                            "delta",
                            "epsilon",
                        ],
                    }
                },
                {
                    "selection": {
                        "retirement_candidates": ["epsilon"],
                        "existence_dispositions": [
                            {
                                "candidate": "alpha",
                                "action": "add_canonical",
                                "target": "alpha",
                                "reason": "Alpha is the exact live identity.",
                            },
                            {
                                "candidate": "beta",
                                "action": "do_not_add",
                                "reason": "Beta is deliberately unshipped.",
                            },
                            {
                                "candidate": "delta",
                                "action": "already_alias",
                                "target": "alpha",
                                "reason": "Delta is already owned by alpha.",
                            },
                            {
                                "candidate": "epsilon",
                                "action": "retire_candidate",
                                "reason": "Epsilon is a live deprecated router.",
                            }
                        ]
                    }
                },
            ]
        )
    )

    assert candidates == {"alpha", "beta", "gamma", "delta", "epsilon"}
    assert dispositions == {
        "alpha": {"action": "add_canonical", "target": "alpha"},
        "beta": {"action": "do_not_add"},
        "delta": {"action": "already_alias", "target": "alpha"},
        "epsilon": {"action": "retire_candidate"},
    }
    assert unresolved == {"gamma"}
    assert not issues


def test_effective_vocabulary_audit_rejects_stale_review_language_on_live_tags():
    script_path = _maintainer_tool_or_skip("Audit-EffectiveTagVocabulary.py")
    spec = importlib.util.spec_from_file_location(
        "collectigen_audit_effective_vocabulary_stale_notes_test", script_path,
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module._collect_stale_review_notes(
        [
            {
                "display": "resolved concept",
                "notes": "A useful final reviewed meaning.",
            },
            {
                "display": "stale concept",
                "notes": "Preserve it pending recoverable comparison.",
            },
            {
                "display": "misleading lifecycle concept",
                "notes": "A retired compatibility wording for another tag.",
            },
        ]
    ) == ("misleading lifecycle concept", "stale concept")


def test_form_portrayals_use_appearance_without_creating_new_implications(tmp_path):
    tags = _effective_tags(tmp_path)
    categories = _effective_categories(tmp_path)
    category = categories.categories["appearance_form"]
    assert category.name == "Form & Portrayal"
    assert category.parent_id == "appearance"
    assert category.base_tag_policy == "none"
    assert categories.effective_ordering(category.id)[:2] == ("subject_traits", 500)
    decisions = {
        item["tag"]: item
        for audit in load_reviewed_tag_semantic_audits(AUDITS)
        for item in audit["decisions"]
    }
    service = RelatedTagSuggestionService(tags, categories)
    names = ("personification", "humanization", "animalization", "furrification", "mecha musume")
    current = {
        name: {item.display for item in service.suggest([name], max_depth=3)}
        for name in names
    }
    for name in names:
        tag = tags.find(name)
        assert tag.category == "appearance_form"
        assert tag.notes == decisions[name]["notes"]
        assert decisions[name]["category"] == "appearance_form"
        tag.category = "theme"
    previous = RelatedTagSuggestionService(tags, categories)
    for name in names:
        assert current[name] == {
            item.display for item in previous.suggest([name], max_depth=3)
        }
    assert tags.find("object and personification").category == "composition"
    assert tags.find("vehicle and personification").category == "composition"


@pytest.mark.parametrize("max_depth", [1, 3])
def test_animal_focus_does_not_guarantee_real_species_animal(tmp_path, max_depth):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)
    assert "animal-like creatures" in tags.find("animal focus").notes
    assert "exists or existed on Earth" in tags.find("animal").notes
    for source in (["animal focus"], ["feral", "animal focus"],
                   ["feral female", "animal focus"]):
        assert "animal" not in {
            item.display for item in service.suggest(source, max_depth=max_depth)
        }
    # Independent real-animal evidence still supplies the broader animal fact.
    assert "animal" in {
        item.display for item in service.suggest(["clothed animal"], max_depth=max_depth)
    }
    confirmed = ["feral", "animal focus", "animal"]
    service.suggest(confirmed, max_depth=max_depth)
    assert confirmed == ["feral", "animal focus", "animal"]


@pytest.mark.parametrize("max_depth", [1, 3])
def test_drawer_does_not_establish_a_separate_box(tmp_path, max_depth):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags, _effective_categories(tmp_path))

    def suggested(*sources):
        return {item.display for item in service.suggest(list(sources), max_depth=max_depth)}

    for sources in (("drawer",), ("desk", "drawer"), ("chest of drawers", "drawer")):
        assert "box" not in suggested(*sources)
    # A separately established box still supports the ordinary broader fact.
    assert "box" in suggested("cardboard box")
    assert "box" in suggested("drawer", "cardboard box")
    confirmed = ["drawer", "box"]
    service.suggest(confirmed, max_depth=max_depth)
    assert confirmed == ["drawer", "box"]


@pytest.mark.parametrize("max_depth", [1, 3])
def test_crop_top_overhang_preserves_cut_without_inventing_garment_type(tmp_path, max_depth):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags, _effective_categories(tmp_path))

    def suggested(*sources):
        return {item.display for item in service.suggest(list(sources), max_depth=max_depth)}

    for sources in (
        ("crop top",),
        ("crop top overhang",),
        ("croptop",),
        ("crop top", "crop top overhang", "white hoodie"),
        ("cropped hoodie", "crop top overhang"),
    ):
        assert "shirt" not in suggested(*sources)
    assert "crop top" in suggested("crop top overhang")
    # Hem geometry does not establish a garment identity in either direction.
    assert not {"hoodie", "cropped hoodie"} & suggested("crop top overhang")
    assert "crop top overhang" not in suggested("crop top")
    assert "crop top overhang" not in suggested("cropped hoodie")
    assert "hoodie" in suggested("cropped hoodie")
    assert "hoodie" in suggested("white hoodie")
    assert "shirt" in suggested("sailor shirt")
    confirmed = ["crop top overhang", "cropped hoodie", "shirt"]
    service.suggest(confirmed, max_depth=max_depth)
    assert confirmed == ["crop top overhang", "cropped hoodie", "shirt"]


@pytest.mark.parametrize("max_depth", [1, 3])
def test_parted_lips_do_not_suggest_open_mouth(tmp_path, max_depth):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)
    assert "Slightly separated lips use parted lips" in tags.find("open mouth").notes
    assert "A broadly open mouth" in tags.find("parted lips").notes
    assert "open mouth" not in {
        item.display for item in service.suggest(["parted lips"], max_depth=max_depth)
    }
    # Keep independently justified mouth-shape and visible-interior paths.
    for source in ("triangle mouth", "glowing mouth"):
        assert "open mouth" in {
            item.display for item in service.suggest([source], max_depth=max_depth)
        }


@pytest.mark.parametrize("max_depth", [1, 3])
def test_alternative_pose_and_face_meanings_do_not_guarantee_one_variant(tmp_path, max_depth):
    tags = _effective_tags(tmp_path)
    service = RelatedTagSuggestionService(tags)
    # A stomach-supported split is a valid source observation without sitting.
    assert "lying on the stomach" in tags.find("sitting split").notes
    split_facts = {item.display for item in service.suggest(["sitting split"], max_depth=max_depth)}
    assert "sitting" not in split_facts
    assert "split" in split_facts
    # A drool mouth is a valid exact face without a protruding tongue.
    assert "or drool mouth" in tags.find("^q^").notes
    assert "tongue out" not in {
        item.display for item in service.suggest(["^q^"], max_depth=max_depth)
    }
    # Keep independent guarantees when their source actually requires the fact.
    assert "tongue out" in {
        item.display for item in service.suggest([":p"], max_depth=max_depth)
    }
    assert "sitting" in {
        item.display for item in service.suggest(["sitting on bench"], max_depth=max_depth)
    }
