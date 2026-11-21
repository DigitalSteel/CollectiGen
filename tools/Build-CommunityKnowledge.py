from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sqlite3
import sys
from collections import Counter,defaultdict
from pathlib import Path
from typing import Any


SOURCE_NAME="Danbooru community wiki and WD tag vocabulary"
SOURCE_VERSION="2026-04-28 / WD v3 b25b82a"
SEEDED_PROVENANCE_SOURCES={SOURCE_NAME,"library_vocabulary_intake","legacy_ensure_tag"}

# Exact aliases confirmed through BUG-022 review evidence. Short character names
# stay scoped to their typed Character Source; only the source-qualified spelling
# is safe as a global SDXL Tag alias.
REVIEWED_TAG_ALIASES={
    "brand_new_animal":("BNA",),
    "kagemori_michiru":("michiru (bna)",),
}
REVIEWED_CHARACTER_ALIASES={"kagemori_michiru":("Michiru",)}
REVIEWED_SERIES_ALIASES={"brand_new_animal":("BNA",)}

# Focused community groups with a direct relationship to CollectiGen's finer
# taxonomy. Broad or easily ambiguous groups remain review evidence.
GROUP_CATEGORIES={
    "accessories":"clothing_accessories","ass":"appearance_body","attire":"clothing",
    "backgrounds":"scene_background","birds":"species","body_parts":"appearance_body",
    "board_games":"objects",
    "bra":"clothing_underwear","breasts":"appearance_body","breasts_tags":"appearance_body",
    "cats":"species","character_count":"image_subject_count","colors":"modifier_color",
    "cards":"objects","dances":"action","dogs":"species","doors_and_gates":"objects","dress":"clothing_dresses","ears_tags":"appearance_face",
    "eyes_tags":"appearance_eyes","eyewear":"clothing_accessories","face_tags":"appearance_face",
    "feet":"appearance_body","focus_tags":"composition","gestures":"pose","glasses":"clothing_accessories",
    "family_relationships":"subject_relationship","flowers":"objects","hair_color":"appearance_hair_color","hair_styles":"appearance_hair","hands":"appearance_body",
    "handwear":"clothing_accessories","headwear":"clothing_accessories","holding_tags":"action",
    "image_composition":"composition","legendary_creatures":"species","legwear":"clothing_bottoms",
    "jobs":"subject_occupation","lighting":"lighting","locations":"scene_location","makeup":"appearance_face",
    "neck_and_neckwear":"clothing_accessories_neckwear","nudity":"appearance_body",
    "panties":"clothing_underwear","patterns":"modifier_pattern","penis":"appearance_body",
    "piercings":"clothing_accessories","posture":"pose","prints":"modifier_pattern","real_world_locations":"scene_location",
    "pussy":"appearance_body","sex_objects":"objects","sexual_attire":"clothing",
    "sexual_positions":"pose","shoulders":"appearance_body","skin_color":"appearance_skin",
    "skin_folds":"appearance_skin","sleeves":"clothing_tops","smileys":"expression",
    "tail":"species","visual_aesthetic":"style","wings":"species",
}

CATEGORY_PRIORITY={
    "appearance_hair_color":5,"clothing_accessories_neckwear":5,"clothing_underwear":5,
    "clothing_dresses":5,"clothing_tops":5,"clothing_bottoms":5,"appearance_skin":5,
    "appearance_eyes":4,"appearance_face":4,"appearance_body":4,"appearance_hair":4,
    "scene_background":4,"scene_location":4,"image_subject_count":4,
    "clothing_accessories":3,"composition":3,"lighting":3,"species":3,
    "subject_occupation":3,"subject_relationship":3,
    "clothing":2,"pose":2,"action":2,"objects":2,"style":2,
    "modifier_color":2,"modifier_pattern":2,
}

# Reviewed exceptions for group pages whose individual entries cross semantic
# boundaries. The group remains evidence; CollectiGen owns the finer meaning.
TAG_CATEGORY_OVERRIDES={
    "doorway":"scene_location",
    "flower_bracelet":"clothing_accessories",
    "flower_in_mouth":"pose",
    "flower_on_head":"clothing_accessories",
    "open_door":"scene_background",
    "opening_door":"action",
    "playing_games":"action",
    "pov_doorway":"composition",
    "prostitution":"action",
}

ASSOCIATION_CATEGORIES={
    "appearance","appearance_hair","appearance_hair_color","appearance_hair_color_pattern",
    "appearance_hair_length","appearance_eyes","appearance_eyes_color","appearance_face",
    "appearance_body","appearance_skin","appearance_fur","appearance_fur_color","species",
    "clothing","clothing_tops","clothing_bottoms","clothing_dresses","clothing_underwear",
    "clothing_footwear","clothing_accessories","clothing_accessories_neckwear",
    "subject_occupation","subject_relationship",
}

SENSITIVITY_PROVENANCE={"source":"Tag Manager reviewed default knowledge","rule":"obvious_content_sensitivity_v3"}
SEXUAL_ACTIVITY=re.compile(r"(?:^| )(?:sex|masturbation|fingering|handjob|blowjob|fellatio|cunnilingus|paizuri|penetration|rape|bestiality|incest|orgasm|intercourse)(?: |$)")
SEXUAL_FLUIDS=re.compile(r"(?:^| )(?:cum|semen|ejaculation|pussy juice)(?: |$)")
GENITALIA=re.compile(r"(?:^| )(?:pussy|vulva|penis|anus|clitoris|testicles|scrotum)(?: |$)")
SOFTENED_CONTEXT=re.compile(r"(?:^| )(?:after|implied|imminent|simulated|covered|peek|shadow|tucked|through clothes|under clothes|gesture|no)(?: |$)")
SEX_TOYS=re.compile(r"(?:^| )(?:sex toy|dildo|vibrator|butt plug)(?: |$)")
NUDITY=re.compile(r"(?:^| )(?:nude|naked|topless|bottomless|nipples|pubic hair|cameltoe|partially visible vulva)(?: |$)")
VISIBLE_BLOOD=re.compile(r"(?:^| )(?:blood (?:from|in|on)|blood splatter|blood stain|pool of blood)(?: |$)")
EXPLICIT_EXACT={"clitoral stimulation","dildo","fingering through clothes","masturbation through clothes","sex toy","vaginal object insertion","vibrator"}


def sensitivity_for(name: str,source_category: str) -> dict[str,Any]|None:
    """Return only classifications safe enough to affect automatic blurring."""
    text=display(name).casefold().replace("-"," ")
    rating={"general":"general","sensitive":"sensitive","questionable":"questionable","explicit":"explicit"}.get(text)
    if source_category=="9" and rating:
        return {"minimum_rating":rating,"content_flags":[],"classification_confidence":1.0,"classification_status":"reviewed","provenance":[SENSITIVITY_PROVENANCE]}
    if "sex bathing" in text: return None
    level=""; flags=[]; confidence=.98
    if text in EXPLICIT_EXACT:
        level="explicit"; flags=["sex toy" if text in {"dildo","sex toy","vibrator"} else "sexual activity"]
    elif text in {"loli","shota","toddlercon","child on child"}:
        level="explicit"; flags=["minor sexual content"]
    elif text in {"guro","gore","disembowelment","decapitation","beheading","severed head","severed limb","severed body part","vivisection"}:
        level="explicit"; flags=["graphic violence","gore"]
    elif SEXUAL_FLUIDS.search(text):
        level="explicit"; flags=["sexual fluids"]
    elif SEX_TOYS.search(text):
        level="questionable"; flags=["sex toy"]
    elif SEXUAL_ACTIVITY.search(text):
        level="questionable" if SOFTENED_CONTEXT.search(text) or "afterwards" in text else "explicit"
        flags=["sexual activity" if level=="explicit" else "sexual context"]
        if "rape" in text: flags.append("non-consensual content")
        if "bestiality" in text: flags.append("bestiality")
        if "incest" in text: flags.append("incest")
    elif GENITALIA.search(text):
        level="questionable" if SOFTENED_CONTEXT.search(text) or "partially visible" in text else "explicit"
        flags=["genitalia"]
    elif NUDITY.search(text):
        level="questionable"; flags=["nudity"]
    elif text in {"blood","corpse","injury","wound"} or VISIBLE_BLOOD.search(text):
        level="sensitive"; flags=["violence"]
    elif text in {"bra lift","panties aside","thong aside","bikini top lift","hand in panties"}:
        level="questionable"; flags=["suggestive content"]
    elif text in {"lingerie","underwear","panties","bra","cleavage","sideboob","underboob","thong","micro bikini","micro panties","nipple cutout","crotch cutout","bondage outfit","bondage","bdsm","crotchless panties","cupless bra","open bra","underwear only"}:
        level="sensitive"; flags=["suggestive content"]
    if not level: return None
    return {"minimum_rating":level,"content_flags":flags,"classification_confidence":confidence,"classification_status":"reviewed","provenance":[SENSITIVITY_PROVENANCE]}


def normalized(value: Any) -> str:
    return "_".join(str(value or "").strip().casefold().replace("_"," ").split())


def display(value: str) -> str:
    return value.replace("_"," ")


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+","_",value.casefold()).strip("_") or "item"


def make_duplicate_ids_unique(records: list[dict[str,Any]]) -> None:
    """Keep readable IDs while disambiguating symbols that slug identically."""
    counts=Counter(str(record.get("id") or "") for record in records)
    for record in records:
        identifier=str(record.get("id") or "item")
        if counts[identifier]>1:
            identity=normalized(record.get("display") or record.get("name"))
            digest=hashlib.sha1(identity.encode("utf-8")).hexdigest()[:10]
            record["id"]=f"{identifier}_{digest}"


def read_json(path: Path) -> dict[str,Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def write_json(path: Path,payload: dict[str,Any]) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(payload,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")


def has_reviewed_local_meaning(item: dict[str,Any]) -> bool:
    """Distinguish an actual local decision from a synchronized seed value."""
    provenance=item.get("provenance",[])
    if not isinstance(provenance,list): return False
    for decision in provenance:
        if not isinstance(decision,dict): continue
        if decision.get("meaning_reviewed") is True: return True
        source=str(decision.get("source") or "")
        if source and source not in SEEDED_PROVENANCE_SOURCES: return True
    return False


def wiki_records(path: Path) -> dict[str,dict[str,Any]]:
    records={}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            item=json.loads(line); records[normalized(item.get("title"))]=item
    return records


def direct_group_members(wiki: dict[str,dict[str,Any]]) -> dict[str,set[str]]:
    groups={}
    for title,item in wiki.items():
        if not title.startswith("tag_group:"): continue
        group=title.split(":",1)[1]
        if group not in GROUP_CATEGORIES: continue
        members=set(); skip_section=False
        for line in str(item.get("body") or "").splitlines():
            clean=line.strip(); lower=clean.casefold()
            if re.match(r"h\d",lower): skip_section="see also" in lower or "external link" in lower
            if skip_section: continue
            match=re.match(r"^\*+\s+\[\[([^\]]+)\]\](?:\s*$|\s+[-–—:(])",clean)
            if not match: continue
            target=normalized(match.group(1).split("|",1)[0])
            if target and ":" not in target: members.add(target)
        groups[group]=members
    return groups


def group_category(name: str,groups: dict[str,set[str]]) -> tuple[str,list[str],float]:
    matched=[group for group,members in groups.items() if name in members]
    if name in TAG_CATEGORY_OVERRIDES: return TAG_CATEGORY_OVERRIDES[name],matched,.99
    categories={GROUP_CATEGORIES[group] for group in matched}
    if not categories: return "",matched,0.0
    ranked=sorted(categories,key=lambda value:CATEGORY_PRIORITY.get(value,0),reverse=True)
    if len(ranked)>1 and CATEGORY_PRIORITY.get(ranked[0],0)==CATEGORY_PRIORITY.get(ranked[1],0):
        return "",matched,0.0
    return ranked[0],matched,.97 if len(categories)==1 else .92


def aliases(item: dict[str,Any],canonical: str,occupied: set[str]|None=None,alias_counts: Counter|None=None) -> list[str]:
    result=[]; seen={normalized(canonical)}
    for value in item.get("other_names",[]):
        text=str(value).strip(); key=normalized(text)
        if not text or len(text)>80 or len(key)<2 or key in seen: continue
        if occupied and key in occupied and key!=normalized(canonical): continue
        if alias_counts and alias_counts[key]>1: continue
        seen.add(key); result.append(text)
    return result


def extend_reviewed_aliases(values: list[str],canonical: str,reviewed: dict[str,tuple[str,...]]) -> None:
    seen={normalized(canonical),*(normalized(value) for value in values)}
    for value in reviewed.get(normalized(canonical),()):
        key=normalized(value)
        if key and key not in seen:
            values.append(value); seen.add(key)


def linked_records(item: dict[str,Any],wiki: dict[str,dict[str,Any]],category: str,limit: int=2500) -> list[str]:
    result=[]
    for raw in re.findall(r"\[\[([^\]]+)\]\]",str(item.get("body") or "")[:limit]):
        target=normalized(raw.split("|",1)[0]); linked=wiki.get(target)
        if linked and linked.get("category_name")==category and target not in result: result.append(target)
    return result


def series_for(name: str,item: dict[str,Any],wiki: dict[str,dict[str,Any]]) -> str:
    body=str(item.get("body") or ""); intro=re.split(r"\r?\n\s*\r?\n|h\d\.",body,maxsplit=1)[0]
    intro_item=dict(item); intro_item["body"]=intro
    links=linked_records(intro_item,wiki,"Copyright",1000)
    if links: return links[0]
    for value in reversed(re.findall(r"\(([^()]+)\)",name)):
        candidate=normalized(value)
        if wiki.get(candidate,{}).get("category_name")=="Copyright": return candidate
    links=linked_records(item,wiki,"Copyright",2500)
    if links: return links[0]
    if "pokémon" in body[:500] or "pokemon" in body[:500].casefold(): return "pokemon"
    return ""


def resolve_character_name(value: str,series_hint: str,wiki: dict[str,dict[str,Any]]) -> str:
    name=normalized(value); hint=normalized(series_hint); candidates=[]
    for title,item in wiki.items():
        if item.get("category_name")!="Character": continue
        names={title,*(normalized(alias) for alias in item.get("other_names",[]))}
        if name not in names and not title.startswith(name+"_("): continue
        body=normalized(str(item.get("body") or "")[:1800]); hint_score=2 if hint and hint in body else 0
        candidates.append((hint_score,int(item.get("post_count") or 0),title))
    return max(candidates)[2] if candidates else ""


def association_stats(cache: Path,names: set[str],category_by_name: dict[str,str],wd: dict[str,dict[str,str]]) -> dict[str,list[dict[str,Any]]]:
    if not cache.is_file(): return {}
    with sqlite3.connect(cache) as database: rows=database.execute("SELECT tags_json FROM images").fetchall()
    images=[]; global_counts=Counter()
    for (raw,) in rows:
        tags={normalized(value) for value in json.loads(raw)}; images.append(tags); global_counts.update(tags)
    counts=defaultdict(Counter); samples=Counter()
    for tags in images:
        for character in tags.intersection(names):
            samples[character]+=1; counts[character].update(tag for tag in tags if tag!=character)
    result={}
    for character,sample_count in samples.items():
        if sample_count<3: continue
        values=[]
        # Tags originate from sets, so Counter insertion order is deliberately
        # ignored. Alphabetical tie-breaking keeps generated defaults stable
        # across processes and avoids large no-op character-file diffs.
        for tag,observations in sorted(counts[character].items(),key=lambda item:(-item[1],item[0])):
            if wd.get(tag,{}).get("category") in {"1","3","4","9"}: continue
            if category_by_name.get(tag) not in ASSOCIATION_CATEGORIES: continue
            rate=observations/sample_count; baseline=global_counts[tag]/max(1,len(images)); lift=rate/max(.0001,baseline)
            if observations<3 or rate<.70 or lift<2.0: continue
            z=1.96; denominator=1+z*z/sample_count
            lower=(rate+z*z/(2*sample_count)-z*math.sqrt((rate*(1-rate)+z*z/(4*sample_count))/sample_count))/denominator
            values.append({"tag":display(tag),"observations":observations,"sample_count":sample_count,"rate":round(rate,4),"lift":round(lift,2),"confidence":round(lower,4),"status":"observed","source":"aggregate local library cache"})
            if len(values)>=24: break
        if values: result[character]=values
    return result


def main() -> None:
    parser=argparse.ArgumentParser(description="Build a compact reviewed community knowledge layer.")
    parser.add_argument("--app-root",type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument("--selected-tags",type=Path,required=True)
    parser.add_argument("--wiki",type=Path,required=True)
    parser.add_argument("--dataset-cache",type=Path)
    args=parser.parse_args(); root=args.app_root.resolve(); defaults=root/"data/defaults"; user=root/"data/user"
    sys.path.insert(0,str(root))
    variant_review_payload=read_json(defaults/"character_variant_reviews.json")
    variant_review_source=variant_review_payload.get("source") if isinstance(variant_review_payload.get("source"),dict) else {}
    reviewed_variants={
        normalized(item.get("variant_tag")):item
        for item in variant_review_payload.get("reviews",[])
        if isinstance(item,dict) and item.get("status")=="reviewed" and normalized(item.get("variant_tag"))
    }
    wd={normalized(row["name"]):row for row in csv.DictReader(args.selected_tags.open(encoding="utf-8-sig"))}
    wiki=wiki_records(args.wiki); groups=direct_group_members(wiki)
    default_categories={str(item.get("id") or "") for item in read_json(defaults/"categories.json").get("categories",[]) if isinstance(item,dict)}
    wiki_names=set(wiki); alias_counts=Counter(normalized(value) for item in wiki.values() for value in item.get("other_names",[]) if normalized(value))
    local=[item for item in read_json(user/"tags.json").get("tags",[]) if isinstance(item,dict)]
    local_by_name={normalized(item.get("display")):item for item in local if normalized(item.get("display"))}
    baseline=[item for item in read_json(defaults/"community_tags.json").get("tags",[]) if isinstance(item,dict)]
    baseline_by_name={normalized(item.get("display")):item for item in baseline if normalized(item.get("display"))}
    # Compile the complete selected vocabulary. Local records may add reviewed
    # detail, but a tag does not need to have appeared on this machine to be a
    # useful default for future installations.
    known_candidates={name:local_by_name.get(name,{}) for name in wd}

    trusted_suggestions={}
    try:
        from core.knowledge_engine import FoundationKnowledge,SuggestionEngine
        from core.pattern_registry import PatternRegistry
        from core.tag_database import TagDatabase
        database=TagDatabase(user/"tags.json")
        engine=SuggestionEngine(FoundationKnowledge(defaults/"modifiers.json",defaults/"concepts.json"),PatternRegistry(defaults/"patterns.json",user/"patterns.json"),database)
        for name,source in wd.items():
            if source.get("category")!="0": continue
            suggestion=engine.suggest(display(name),include_similar=False)
            if suggestion.category!="uncategorized" and suggestion.confidence>=.90:
                trusted_suggestions[name]=suggestion
    except Exception:
        trusted_suggestions={}

    category_by_name={}; community_tags=[]; character_names=set()
    broad={"1":"artist","3":"copyright_series","4":"character_identity","9":"rating"}
    for name,local_item in sorted(known_candidates.items()):
        source=wd[name]
        baseline_item=baseline_by_name.get(name,{})
        reviewed_local_meaning=has_reviewed_local_meaning(local_item)
        detail_item=local_item if reviewed_local_meaning else baseline_item
        local_category=str(detail_item.get("category") or "uncategorized")
        # A synchronized seed is not a user override. Allow a reviewed compiler
        # correction to replace it, while preserving genuinely reviewed local
        # meanings and all unrelated local detail.
        if name in TAG_CATEGORY_OVERRIDES and not reviewed_local_meaning:
            local_category="uncategorized"
        if name in reviewed_variants and not reviewed_local_meaning:
            local_category=(
                "character_outfit"
                if reviewed_variants[name].get("variant_type")=="outfit"
                else "character_identity"
            )
        if local_category not in default_categories: local_category="uncategorized"
        category=local_category if local_category!="uncategorized" else broad.get(source.get("category"),"")
        matched_groups=[]
        for decision in baseline_item.get("provenance",[]) if isinstance(baseline_item.get("provenance"),list) else []:
            if isinstance(decision,dict):
                matched_groups.extend(str(group) for group in decision.get("tag_groups",[]) if str(group))
        matched_groups=list(dict.fromkeys(matched_groups))
        confidence=1.0 if category else 0.0
        suggestion=trusted_suggestions.get(name)
        if not category and suggestion:
            category=suggestion.category; confidence=float(suggestion.confidence)
        if not category: category,matched_groups,confidence=group_category(name,groups)
        category=category or "uncategorized"; category_by_name[name]=category
        wiki_item=wiki.get(name,{})
        provenance={"source":SOURCE_NAME,"source_version":SOURCE_VERSION,"community_category":source.get("category"),"community_count":int(source.get("count") or 0),"classification_confidence":confidence}
        if matched_groups: provenance["tag_groups"]=matched_groups
        concept_id=detail_item.get("concept_id") or (suggestion.concept_id if suggestion else None)
        properties={**dict(detail_item.get("properties") or {}),**(dict(suggestion.properties or {}) if suggestion else {})}
        local_relations=detail_item.get("relations") if isinstance(detail_item.get("relations"),dict) else {}
        relations={"parent":local_relations.get("parent"),"attributes":list(local_relations.get("attributes",[]) or []),"implies":list(local_relations.get("implies",[]) or []),"conflicts":list(local_relations.get("conflicts",[]) or [])}
        reviewed_variant=reviewed_variants.get(name)
        if reviewed_variant and not reviewed_local_meaning:
            relations["parent"]=str(reviewed_variant.get("base_character_id") or "") or None
        record_aliases=aliases(wiki_item,name,wiki_names,alias_counts)
        extend_reviewed_aliases(record_aliases,name,REVIEWED_TAG_ALIASES)
        record={"id":slug(name),"display":display(name),"category":category,"aliases":record_aliases,"seen_count":0,"first_seen":None,"last_seen":None,"concept_id":concept_id,"properties":properties,"notes":str(detail_item.get("notes") or "Community-confirmed reusable vocabulary."),"provenance":[provenance],"relations":relations}
        if reviewed_variant and not reviewed_local_meaning:
            record["provenance"].append({
                "source":str(variant_review_source.get("name") or "CollectiGen reviewed character variant relationships"),
                "source_version":str(variant_review_source.get("version") or ""),
                "classification_confidence":1.0,
                "reviewed_relationship":{
                    "base_tag_id":str(reviewed_variant.get("base_character_id") or ""),
                    "variant_type":str(reviewed_variant.get("variant_type") or ""),
                },
            })
        sensitivity=detail_item.get("content_sensitivity") if isinstance(detail_item.get("content_sensitivity"),dict) else {}
        if str(sensitivity.get("classification_status") or "unclassified")!="unclassified": record["content_sensitivity"]=json.loads(json.dumps(sensitivity))
        elif suggested_sensitivity:=sensitivity_for(name,str(source.get("category") or "")): record["content_sensitivity"]=suggested_sensitivity
        if source.get("category")=="4": character_names.add(name)
        community_tags.append(record)

    extra_character_aliases=defaultdict(list)
    existing_community_names={normalized(item["display"]) for item in community_tags}
    for raw_name in local_by_name:
        phrase=display(raw_name)
        if " from " not in phrase: continue
        people,series_hint=phrase.rsplit(" from ",1)
        resolved=[]
        for person in re.split(r"\s+and\s+",people):
            canonical=resolve_character_name(person,series_hint,wiki)
            if not canonical: continue
            resolved.append(canonical)
            character_names.add(canonical)
            if canonical in existing_community_names: continue
            item=wiki.get(canonical,{})
            community_tags.append({"id":slug(canonical),"display":display(canonical),"category":"character_identity","aliases":aliases(item,canonical,wiki_names,alias_counts),"seen_count":0,"first_seen":None,"last_seen":None,"concept_id":None,"properties":{},"notes":"Community-confirmed reusable character identity.","provenance":[{"source":SOURCE_NAME,"source_version":SOURCE_VERSION,"community_category":"Character","community_count":int(item.get("post_count") or 0),"classification_confidence":.98}],"relations":{"parent":None,"attributes":[],"implies":[],"conflicts":[]}})
            category_by_name[canonical]="character_identity"; existing_community_names.add(canonical)
        if len(set(resolved))==1 and phrase not in extra_character_aliases[resolved[0]]:
            extra_character_aliases[resolved[0]].append(phrase)

    associations=association_stats(args.dataset_cache,character_names,category_by_name,wd) if args.dataset_cache else {}
    characters=[]; series_names=set(); outfits=[]; added_characters=set()

    def add_character(name: str) -> dict:
        if name in added_characters:
            return next(record for record in characters if record["id"]==slug(name))
        item=wiki.get(name,{}); series_name=series_for(name,item,wiki)
        if series_name: series_names.add(series_name)
        character_aliases=aliases(item,name,wiki_names,alias_counts)
        extend_reviewed_aliases(character_aliases,name,REVIEWED_CHARACTER_ALIASES)
        for value in extra_character_aliases.get(name,[]):
            if normalized(value) not in {normalized(alias) for alias in character_aliases}: character_aliases.append(value)
        record={"id":slug(name),"name":display(name),"series_id":slug(series_name) if series_name else None,"aliases":character_aliases,"default_tags":[],"sdxl_tags":[],"plain_language":[],"original_style_tags":[],"identity_type":"canonical","origin_label":SOURCE_NAME,"creator":"","tag_associations":associations.get(name,[])}
        characters.append(record)
        added_characters.add(name)
        return record

    for name in sorted(character_names):
        item=wiki.get(name,{}); linked_characters=linked_records(item,wiki,"Character",1200)
        intro=str(item.get("body") or "")[:500].casefold()
        reviewed_variant=reviewed_variants.get(name)
        outfit_like=(
            "costume" in name
            or "[[official alternate costume|" in intro
            or bool(re.match(r"^\[\[[^]]+\]\]'s .{0,140}\boutfit\b",intro))
        ) and linked_characters
        if reviewed_variant:
            base_id=str(reviewed_variant.get("base_character_id") or "")
            base_matches=[candidate for candidate in wd if slug(candidate)==base_id]
            if len(base_matches)!=1:
                raise ValueError(f"Reviewed variant {name!r} needs one selected base Tag for {base_id!r}.")
            base=base_matches[0]; base_record=add_character(base)
            variant_type=str(reviewed_variant.get("variant_type") or "")
            if variant_type not in {"outfit","ascension","class_variant","form"}:
                raise ValueError(f"Reviewed variant {name!r} has unsupported type {variant_type!r}.")
            relationship_review={
                "status":"reviewed",
                "source":str(variant_review_source.get("name") or ""),
                "source_version":str(variant_review_source.get("version") or ""),
                "qualifiers":[str(value) for value in reviewed_variant.get("qualifiers",[])],
            }
            knowledge_tag={
                "tag_id":slug(name),"status":"reviewed",
                "basis":"reviewed_character_variant_manifest",
                "source":str(variant_review_source.get("name") or ""),
                "source_version":str(variant_review_source.get("version") or ""),
            }
            if variant_type=="outfit":
                outfits.append({
                    "id":slug(name),"name":display(name),"character_ids":[base_id],
                    "series_id":base_record["series_id"],
                    "aliases":aliases(item,name,wiki_names,alias_counts),"sdxl_tags":[],
                    "plain_language":[],"style_tags":[],
                    "notes":f"Reviewed outfit collection for {base_record['name']}.",
                    "knowledge_tag":knowledge_tag,
                    "relationship_review":relationship_review,
                })
            else:
                variant_record=add_character(name)
                variant_record.update({
                    "base_character_id":base_id,
                    "variant_type":variant_type,
                    "knowledge_tag":knowledge_tag,
                    "relationship_review":relationship_review,
                })
        elif outfit_like:
            base=linked_characters[0]; base_record=add_character(base)
            outfits.append({"id":slug(name),"name":display(name),"character_ids":[slug(base)],"series_id":base_record["series_id"],"aliases":aliases(item,name,wiki_names,alias_counts),"sdxl_tags":[],"plain_language":[],"style_tags":[],"notes":"Community-confirmed alternate costume."})
        else: add_character(name)

    series=[]
    for name in sorted(series_names):
        item=wiki.get(name,{})
        series_aliases=aliases(item,name,wiki_names,alias_counts)
        extend_reviewed_aliases(series_aliases,name,REVIEWED_SERIES_ALIASES)
        series.append({"id":slug(name),"name":display(name),"aliases":series_aliases,"original_style_tags":[]})

    make_duplicate_ids_unique(community_tags)
    community_payload={"schema_version":1,"source":{"name":SOURCE_NAME,"version":SOURCE_VERSION},"tags":community_tags,"merge_rules":[]}
    characters_payload={"schema_version":5,"source":{"name":SOURCE_NAME,"version":SOURCE_VERSION},"characters":sorted(characters,key=lambda item:item["name"].casefold())}
    series_payload={"schema_version":3,"source":{"name":SOURCE_NAME,"version":SOURCE_VERSION},"series":series}
    outfits_payload={"schema_version":3,"source":{"name":SOURCE_NAME,"version":SOURCE_VERSION},"outfits":outfits}
    from core.character_projection_storage import retire_shipped_character_projection_payloads
    from core.default_tag_relationships import compile_default_tag_relationships
    from core.knowledge_relationships import KnowledgeRelationship
    from core.tag_alias_relationships import (
        load_tag_alias_source,
        retire_shipped_tag_alias_projection_payload,
        tag_alias_source_payload_from_mapping,
    )
    compilation=compile_default_tag_relationships(
        defaults,
        root/"tools"/"tag-semantic-audits",
        root/"tools"/"tag-identity-reviews"/"km04_identity_reconciliation_001.json",
        community_payload=community_payload,
        series_payload=series_payload,
        characters_payload=characters_payload,
        outfits_payload=outfits_payload,
    )
    compiled_relationships=tuple(
        KnowledgeRelationship.from_dict(item)
        for item in compilation.payload.get("relationships",())
        if isinstance(item,dict)
    )
    series_payload,characters_payload,outfits_payload=(
        retire_shipped_character_projection_payloads(
            series_payload,characters_payload,outfits_payload,
            compiled_relationships,
        )
    )
    aliases_by_tag=load_tag_alias_source(defaults/"tag_aliases.json")
    for item in community_tags:
        tag_id=str(item.get("id") or "")
        values=tuple(
            str(value) for value in item.get("aliases",()) if str(value).strip()
        )
        if values:
            aliases_by_tag[tag_id]=values
        else:
            aliases_by_tag.pop(tag_id,None)
    alias_source_payload=tag_alias_source_payload_from_mapping(aliases_by_tag)
    community_payload=retire_shipped_tag_alias_projection_payload(
        community_payload,
    )
    write_json(defaults/"community_tags.json",community_payload)
    write_json(defaults/"tag_aliases.json",alias_source_payload)
    write_json(defaults/"characters.json",characters_payload)
    write_json(defaults/"series.json",series_payload)
    write_json(defaults/"outfits.json",outfits_payload)
    write_json(defaults/"relationships.json",compilation.payload)
    categorized=sum(item["category"]!="uncategorized" for item in community_tags)
    print(f"Built {len(community_tags)} community tags ({categorized} categorized), {len(characters)} characters, {len(series)} series, {len(outfits)} outfits; {len(associations)} characters have observed tag tendencies.")


if __name__=="__main__": main()
