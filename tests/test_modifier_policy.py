from __future__ import annotations

import json
import time


def test_modifier_policy_round_trips_inherit_explicit_none_and_future_groups(tmp_path):
    from core import TagDatabase

    path=tmp_path/"tags.json"; tags=TagDatabase(path)
    inherited=tags.add_known_tag("inherited",category="other")
    none=tags.add_known_tag("none",category="other")
    future=tags.add_known_tag("future",category="other")
    none.allowed_modifier_groups=[]
    future.allowed_modifier_groups=["color","future_dimension"]
    tags.save()

    payload=json.loads(path.read_text(encoding="utf-8"))
    assert payload["schema_version"]==TagDatabase.SCHEMA_VERSION
    serialized={record["id"]:record for record in payload["tags"]}
    assert "allowed_modifier_groups" not in serialized[inherited.id]["relations"]
    assert serialized[none.id]["relations"]["allowed_modifier_groups"]==[]
    assert serialized[future.id]["relations"]["allowed_modifier_groups"]==[
        "color","future_dimension",
    ]

    restored=TagDatabase(path)
    assert restored.tags[inherited.id].allowed_modifier_groups is None
    assert restored.tags[none.id].allowed_modifier_groups==[]
    assert restored.tags[future.id].allowed_modifier_groups==[
        "color","future_dimension",
    ]


def test_effective_modifier_policy_uses_one_canonical_relationship_in_all_directions(tmp_path):
    from core import CategoryRegistry,FoundationKnowledge,TagDatabase
    from core.paths import DEFAULTS_DIR

    tags=TagDatabase(tmp_path/"tags.json")
    hoodie=tags.add_known_tag("hoodie",category="clothing_tops")
    blue=tags.add_known_tag("blue",category="modifier_color")
    blue_hoodie=tags.add_known_tag("blue hoodie",category="clothing_tops")
    blue_hoodie.parent_id=hoodie.id; blue_hoodie.attributes=[blue.id]
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )

    default=foundation.effective_modifier_policy(hoodie,tags)
    assert default.source_kind=="foundation"
    assert default.groups==("color","material","pattern","size","state")
    assert foundation.modifier_for_tag(blue,categories).group=="modifier_color"
    assert foundation.modifier_policy_base_ids(tags,group="color")==(
        hoodie.id,
    )

    inherited=foundation.effective_modifier_policy(blue_hoodie,tags)
    assert inherited.source_kind=="inherited"
    assert inherited.source_tag_id==hoodie.id
    assert inherited.groups==default.groups

    hoodie.allowed_modifier_groups=[]
    explicit_none=foundation.effective_modifier_policy(hoodie,tags)
    assert explicit_none.is_explicit and explicit_none.is_resolved
    assert explicit_none.groups==()
    assert foundation.modifier_policy_base_ids(tags,group="color")==()

    hoodie.allowed_modifier_groups=["material","color","future_dimension"]
    explicit=foundation.effective_modifier_policy(blue_hoodie,tags)
    assert explicit.source_kind=="inherited"
    assert explicit.groups==("color","material","future_dimension")
    assert foundation.modifier_policy_base_ids(tags,group="color")==(
        hoodie.id,
    )


def test_reverse_modifier_inventory_lists_only_canonical_policy_owners_with_provenance(tmp_path):
    from core import FoundationKnowledge,TagDatabase
    from core.paths import DEFAULTS_DIR

    tags=TagDatabase(tmp_path/"tags.json")
    hoodie=tags.add_known_tag("hoodie",category="clothing_tops")
    migrated=tags.add_known_tag("reviewed garment",category="clothing_tops")
    migrated.allowed_modifier_groups=["pattern","color"]
    migrated.relation_extras["allowed_modifier_groups_provenance"]={
        "source":"modifier_policy_migration","reviewed_at":"2026-08-04T12:00:00+00:00",
    }
    composed=tags.add_known_tag("blue hoodie",category="clothing_tops")
    composed.parent_id=hoodie.id; composed.attributes=["blue"]
    unreviewed=tags.add_known_tag("unreviewed object",category="other")
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )

    entries=foundation.modifier_policy_base_entries(tags,group="color")
    by_id={entry.tag_id:entry for entry in entries}
    assert set(by_id)=={hoodie.id,migrated.id}
    assert by_id[hoodie.id].source_kind=="foundation"
    assert by_id[hoodie.id].provenance_source=="shipped_foundation_concept"
    assert by_id[migrated.id].source_kind=="explicit"
    assert by_id[migrated.id].is_migration
    assert by_id[migrated.id].reviewed_at=="2026-08-04T12:00:00+00:00"
    assert composed.id not in by_id
    assert unreviewed.id not in by_id


def test_foundation_modifier_policy_requires_exact_concept_identity(tmp_path):
    from core import FoundationKnowledge,TagDatabase
    from core.paths import DEFAULTS_DIR

    tags=TagDatabase(tmp_path/"tags.json")
    pants=tags.add_known_tag("pants",category="clothing_bottoms")
    trousers=tags.add_known_tag("trousers",category="clothing_bottoms")
    composed=tags.add_known_tag("black pants",category="clothing_bottoms")
    composed.concept_id="pants"; composed.properties={"color":"black"}
    anatomy=tags.add_known_tag("6 arms",category="appearance_body")
    anatomy.concept_id="body"
    alcohol=tags.add_known_tag("alcohol",category="objects")
    alcohol.concept_id="object"
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )

    assert foundation.effective_modifier_policy(pants,tags).source_kind=="foundation"
    assert foundation.effective_modifier_policy(trousers,tags).source_kind=="foundation"
    assert foundation.effective_modifier_policy(composed,tags).source_kind=="none"
    assert foundation.effective_modifier_policy(anatomy,tags).source_kind=="none"
    assert foundation.effective_modifier_policy(alcohol,tags).source_kind=="none"
    pattern_ids=foundation.modifier_policy_base_ids(tags,group="pattern")
    assert pattern_ids==(pants.id,trousers.id)


def test_modifier_families_are_backed_by_designated_categories_and_keep_user_order(tmp_path):
    from core import CategoryRegistry,FoundationKnowledge,TagDatabase
    from core.paths import DEFAULTS_DIR

    defaults=tmp_path/"categories.default.json"
    defaults.write_text(json.dumps({
        "schema_version":5,
        "categories":[
            {"id":"appearance","name":"Appearance"},
            {"id":"animals","name":"Animals","parent_id":"appearance"},
            {"id":"animal_cats","name":"Cats","parent_id":"animals"},
            {"id":"colors","name":"Colors"},
        ],
    }),encoding="utf-8")
    categories=CategoryRegistry(defaults,tmp_path/"categories.json")
    categories.get("animals").extras["reusable_modifier_family"]=True
    categories.get("colors").extras["reusable_modifier_family"]=True
    categories.save_user()
    tags=TagDatabase(tmp_path/"tags.json")
    cat=tags.add_known_tag("cat",category="animal_cats")
    cat.aliases=["domestic cat"]
    blue=tags.add_known_tag("blue",category="colors")
    hoodie=tags.add_known_tag("hoodie",category="appearance")
    hoodie.allowed_modifier_groups=["animals","colors"]
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )

    assert categories.modifier_family_source("animal_cats")=="animals"
    definitions=foundation.modifier_group_definitions(tags,categories)
    assert [(item.id,item.display,item.aliases) for item in definitions["animals"]]==[
        (cat.id,"cat",["domestic cat"]),
    ]
    assert [item.id for item in definitions["colors"]]==[blue.id]
    assert foundation.modifier_for_tag(cat,categories).group=="animals"
    policy=foundation.effective_modifier_policy(hoodie,tags,categories)
    assert policy.groups==("animals","colors")


def test_legacy_literal_names_and_aliases_do_not_classify_ordinary_tags(tmp_path):
    from core import CategoryRegistry,FoundationKnowledge,TagDatabase
    from core.paths import DEFAULTS_DIR

    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    tags=TagDatabase(tmp_path/"tags.json")
    dirty=tags.add_known_tag("dirty",category="dirty")
    alias_match=tags.add_known_tag("ordinary finish",category="effects")
    alias_match.aliases=["wet"]
    striped=tags.add_known_tag("striped",category="striped")
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )

    assert foundation.modifier_for("dirty").group=="state"
    assert foundation.modifier_for("wet").group=="state"
    assert foundation.modifier_for_tag(dirty,categories) is None
    assert foundation.modifier_for_tag(alias_match,categories) is None
    assert foundation.modifier_for_tag(dirty) is None
    resolved=foundation.modifier_for_tag(striped,categories)
    assert resolved is not None
    assert (resolved.id,resolved.group)==(striped.id,"modifier_pattern")


def test_legacy_modifier_inventory_is_report_only_stable_and_attributed(tmp_path):
    from core import CategoryRegistry,FoundationKnowledge,TagDatabase
    from core.paths import DEFAULTS_DIR

    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    tags=TagDatabase(tmp_path/"tags.json")
    dirty=tags.add_known_tag("dirty",category="dirty")
    alias_match=tags.add_known_tag("ordinary finish",category="effects")
    alias_match.aliases=["wet"]
    duplicate_match=tags.add_known_tag("weathered finish",category="effects")
    duplicate_match.aliases=["wet"]
    striped=tags.add_known_tag("striped",category="striped")
    wrong_family=tags.add_known_tag("large finish",category="modifier_color")
    wrong_family.aliases=["large"]
    tags.save(); before=tags.path.read_bytes()
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )

    first=foundation.legacy_modifier_inventory(tags,categories)
    second=foundation.legacy_modifier_inventory(tags,categories)

    assert first==second
    assert tags.path.read_bytes()==before
    assert not categories.user_path.exists()
    assert first.total_tags==5
    assert first.total_legacy_values==100
    assert first.matched_legacy_values==4
    assert first.shared_legacy_values==1
    assert first.unmatched_legacy_values==96
    assert dict(first.counts_by_group)=={"pattern":1,"size":1,"state":3}
    by_id={item.tag_id:item for item in first.candidates}
    assert by_id[dirty.id].status=="review_required"
    assert by_id[dirty.id].suggested_family_ids==()
    assert by_id[dirty.id].matches[0].sources==("Canonical name: dirty",)
    assert by_id[striped.id].status=="category_backed"
    assert by_id[striped.id].current_family_id=="modifier_pattern"
    assert by_id[striped.id].suggested_family_ids==("modifier_pattern",)
    assert by_id[alias_match.id].status=="ambiguous"
    assert by_id[duplicate_match.id].status=="ambiguous"
    assert by_id[wrong_family.id].status=="family_mismatch"
    assert by_id[wrong_family.id].current_family_id=="modifier_color"
    assert by_id[wrong_family.id].suggested_family_ids==("size",)
    assert all(
        "multiple stable Tags" in item.ambiguity_reasons[-1]
        for item in (by_id[alias_match.id],by_id[duplicate_match.id])
    )
    assert all(len(item.fingerprint)==64 for item in first.candidates)


def test_legacy_modifier_inventory_scales_with_tag_forms_not_literal_cartesian_product(tmp_path):
    from core import CategoryRegistry,FoundationKnowledge,TagDatabase,TagRecord
    from core.paths import DEFAULTS_DIR

    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    tags=TagDatabase(tmp_path/"tags.json")
    tags.tags={
        f"tag_{index:05d}":TagRecord(
            id=f"tag_{index:05d}",display=f"inventory tag {index:05d}",
            category="effects",aliases=(["dirty"] if index%100==0 else []),
        )
        for index in range(20_000)
    }
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )

    started=time.perf_counter()
    inventory=foundation.legacy_modifier_inventory(tags,categories)
    elapsed=time.perf_counter()-started

    assert len(inventory.candidates)==200
    assert inventory.shared_legacy_values==1
    assert all(item.status=="ambiguous" for item in inventory.candidates)
    assert elapsed<2.0


def test_legacy_modifier_names_resolve_to_shipped_category_families(tmp_path):
    from core import CategoryRegistry,FoundationKnowledge
    from core.paths import DEFAULTS_DIR

    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )

    assert foundation.canonical_modifier_group("color",categories)=="modifier_color"
    assert foundation.canonical_modifier_group("material",categories)=="modifier_material"
    assert foundation.canonical_modifier_group("pattern",categories)=="modifier_pattern"


def test_exact_modifier_composition_suggestions_are_slot_scoped_and_non_authoritative(tmp_path):
    from core import FoundationKnowledge,TagRecord
    from core.knowledge_engine import ModifierValue
    from core.paths import DEFAULTS_DIR

    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )
    blue=ModifierValue("blue_id","blue","modifier_color",["azure"])
    red=ModifierValue("red_id","red","modifier_color")
    striped=ModifierValue("striped_id","striped","modifier_pattern",["stripe"])
    definitions={"modifier_color":[blue,red],"modifier_pattern":[striped]}
    base=TagRecord("shirt_id","shirt",aliases=["top"])
    composed=TagRecord("blue_striped_shirt","azure stripe top")

    suggestions=foundation.suggest_modifier_slots(
        composed,base,("modifier_color","modifier_pattern"),definitions,(),
    )

    assert [(item.group,item.status,item.suggested_value_id) for item in suggestions]==[
        ("modifier_color","suggested","blue_id"),
        ("modifier_pattern","suggested","striped_id"),
    ]
    blue_fire=foundation.suggest_modifier_slots(
        TagRecord("blue_fire","blue fire"),TagRecord("fire_id","fire"),
        ("modifier_color",),definitions,(),
    )
    assert [(item.group,item.suggested_value_id) for item in blue_fire]==[
        ("modifier_color","blue_id"),
    ]
    contradictory=foundation.suggest_modifier_slots(
        composed,base,("modifier_color","modifier_pattern"),definitions,
        ("red_id","striped_id"),
    )
    assert [item.status for item in contradictory]==["contradictory","current"]
    assert foundation.suggest_modifier_slots(
        TagRecord("partial","very blue shirt"),base,
        ("modifier_color",),definitions,(),
    )==()


def test_exact_modifier_composition_ambiguity_stays_review_only(tmp_path):
    from core import FoundationKnowledge,TagRecord
    from core.knowledge_engine import ModifierValue
    from core.paths import DEFAULTS_DIR

    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )
    definitions={"modifier_color":[
        ModifierValue("blue_id","blue","modifier_color"),
        ModifierValue("cyan_id","cyan","modifier_color",["blue"]),
    ]}

    suggestions=foundation.suggest_modifier_slots(
        TagRecord("blue_fire","blue fire"),TagRecord("fire","fire"),
        ("modifier_color",),definitions,(),
    )

    assert len(suggestions)==1
    assert suggestions[0].status=="ambiguous"
    assert suggestions[0].suggested_value_id==""
    assert suggestions[0].candidate_value_ids==("blue_id","cyan_id")
