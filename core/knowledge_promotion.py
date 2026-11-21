from __future__ import annotations

import hashlib
import json
import re
import shutil
from dataclasses import dataclass,field
from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any,Iterable

from .automation_repository import rule_key
from .automation_rule_conversion import RulePairAdmission
from .character_projection_storage import (
    character_record_compatibility_payloads,
    character_record_layered_compatibility_payloads,
    compile_default_character_projection_relationships,
    retire_shipped_character_projection_payloads,
)
from .default_sync import EffectiveTagDefaults, resolve_effective_tag_defaults
from .knowledge_relationships import (
    ASSOCIATED_CHARACTER,
    CHARACTER_SOURCE,
    ENTITY_TAG,
    IDENTITY_ALIAS,
    VERSION_OF,
    KnowledgeRelationship,
)
from .relationship_store import RelationshipStore, validate_relationships
from .tag_alias_relationships import (
    DEFAULT_ALIAS_COMPILER,
    build_default_tag_alias_relationships,
    load_tag_alias_source,
    retire_shipped_tag_alias_projection_payload,
    tag_alias_compatibility_index,
    tag_alias_compatibility_payload,
    tag_alias_source_payload_from_mapping,
)
from .tag_appearance import validate_tag_appearance_payload
from .tag_database import TagDatabase,TagRecord
from .tag_ordering import MAX_TAG_PRIORITY,MIN_TAG_PRIORITY,ORDER_GROUPS


RECORD_SPECS={
    "tag":("tags.json","tags","promoted_tags.json"),
    "merge_rule":("tags.json","merge_rules","promoted_tags.json"),
    "category":("categories.json","categories","categories.json"),
    "pattern":("patterns.json","patterns","patterns.json"),
    "series":("series.json","series","series.json"),
    "character":("characters.json","characters","characters.json"),
    "outfit":("outfits.json","outfits","outfits.json"),
    "relationship":("relationships.json","relationships","relationships.json"),
}
LABELS={"tag":"Tag","merge_rule":"Knowledge rule","category":"Category","pattern":"Pattern","series":"Series / IP","character":"Character","outfit":"Outfit","relationship":"Typed relationship","appearance_profile":"Tag appearance profile","tag_lifecycle":"Tag lifecycle","category_lifecycle":"Category lifecycle","character_lifecycle":"Character lifecycle","outfit_lifecycle":"Outfit lifecycle","collection_reconciliation":"Character/outfit role reconciliation","automation_variable":"Automation values","automation_rule":"Automation rule"}
_TAG_PORTABLE_FIELDS={
    "id","display","category","aliases","seen_count","first_seen","last_seen",
    "concept_id","properties","notes","content_sensitivity","ordering","relations",
    "promotion",
}


def _normalized(value: Any) -> str:
    return " ".join(str(value or "").replace("_"," ").casefold().split())


def _identity(kind: str,item: dict[str,Any]) -> tuple:
    if kind=="merge_rule":
        return tuple(sorted(_normalized(value) for value in item.get("source_tags",[]))),_normalized(item.get("target_tag"))
    if kind in {"pattern","relationship"}: return (str(item.get("id") or ""),)
    name=_normalized(item.get("display") or item.get("name") or item.get("id"))
    if kind=="character": return name,str(item.get("series_id") or "")
    if kind=="outfit": return name,str(item.get("series_id") or ""),tuple(sorted(str(value) for value in item.get("character_ids",[])))
    if kind=="category": return name,str(item.get("parent_id") or "")
    return (name,)


def _identities(kind: str,item: dict[str,Any]) -> set[tuple]:
    primary=_identity(kind,item)
    if kind in {"merge_rule","pattern","category"}: return {primary}
    names={_normalized(item.get("display") or item.get("name") or item.get("id"))}
    names.update(_normalized(value) for value in item.get("aliases",[]) if _normalized(value)); names.discard("")
    if kind=="character": return {(name,str(item.get("series_id") or "")) for name in names}
    if kind=="outfit":
        context=(str(item.get("series_id") or ""),tuple(sorted(str(value) for value in item.get("character_ids",[]))))
        return {(name,*context) for name in names}
    return {(name,) for name in names} or {primary}


def _matching_record_indexes(
    kind: str,
    item: dict[str, Any],
    records: list[dict[str, Any]],
) -> list[int]:
    """Return deterministic identity matches, refusing ambiguous alias-only choices."""
    stable_id = str(item.get("id") or "")
    exact_id = [
        index for index, record in enumerate(records)
        if stable_id and str(record.get("id") or "") == stable_id
    ]
    if exact_id:
        return exact_id
    primary = _identity(kind, item)
    exact_name = [
        index for index, record in enumerate(records)
        if _identity(kind, record) == primary
    ]
    if exact_name:
        return exact_name
    wanted = _identities(kind, item)
    alias_matches = [
        index for index, record in enumerate(records)
        if wanted.intersection(_identities(kind, record))
    ]
    return alias_matches if len(alias_matches) == 1 else []


def _portable(kind: str,item: dict[str,Any]) -> dict[str,Any]:
    result=json.loads(json.dumps(item))
    for key in ("import_alternatives","example_images","image_paths","local_path"):
        result.pop(key,None)
    if kind=="tag":
        result["seen_count"]=0; result["first_seen"]=None; result["last_seen"]=None; result["provenance"]=[]
    if kind in {"character","outfit"}: result.pop("notes",None)
    if kind=="relationship":
        result["layer"]="default"
    result["promotion"]={"reviewed":True,"reviewed_at":datetime.now(timezone.utc).isoformat(timespec="seconds")}
    return result


def _updated_existing_tag_default(
    shipped: dict[str,Any],local_portable: dict[str,Any],
) -> dict[str,Any]:
    """Apply known Tag fields while retaining shipped evidence and future fields.

    Working Tag provenance is private review input, not automatically portable.
    Existing reviewed provenance and unknown shipped fields remain distributable
    unless a separate explicit field-level review changes them.
    """
    reviewed_fields={
        "id","display","category","aliases","concept_id","properties","notes",
        "content_sensitivity","ordering","relations",
    }
    changed_fields={
        key for key in reviewed_fields
        if shipped.get(key) != local_portable.get(key)
    }
    result=json.loads(json.dumps(shipped))
    for key in _TAG_PORTABLE_FIELDS:
        if key in local_portable:
            result[key]=json.loads(json.dumps(local_portable[key]))
        else:
            result.pop(key,None)
    result["provenance"]=json.loads(json.dumps(shipped.get("provenance",[])))
    if changed_fields <= {"aliases"} and "promotion" in shipped:
        result["promotion"]=json.loads(json.dumps(shipped["promotion"]))
    return result


def _comparable(item: dict[str,Any]) -> dict[str,Any]:
    result=json.loads(json.dumps(item)); result.pop("promotion",None)
    if "layer" in result: result.pop("layer",None)
    for key in ("seen_count","first_seen","last_seen","provenance"): result.pop(key,None)
    sensitivity=result.get("content_sensitivity")
    if isinstance(sensitivity,dict) and not sensitivity.get("minimum_rating") and not sensitivity.get("content_flags") and str(sensitivity.get("classification_status") or "unclassified")=="unclassified": result.pop("content_sensitivity",None)
    ordering=result.get("ordering")
    if isinstance(ordering,dict) and not ordering.get("reviewed"): result.pop("ordering",None)
    def prune(value):
        if isinstance(value,dict): return {key:clean for key,item in value.items() if (clean:=prune(item)) not in (None,"",[],{})}
        if isinstance(value,list): return [clean for item in value if (clean:=prune(item)) not in (None,"",[],{})]
        return value
    return prune(result)


def _comparable_appearance(item: dict[str,Any]) -> dict[str,Any]:
    result=json.loads(json.dumps(item if isinstance(item,dict) else {}))
    result.pop("revision",None)
    return result


def _payload_hash(item: dict[str,Any]) -> str:
    return hashlib.sha256(json.dumps(_comparable(item),sort_keys=True,ensure_ascii=False).encode("utf-8")).hexdigest()


def _reviewed_value_without_provenance(value: Any) -> Any:
    """Compare reviewed meaning without treating audit timestamps as user changes."""

    if not isinstance(value, dict):
        return value
    result = json.loads(json.dumps(value))
    result.pop("provenance", None)
    return result


def _tag_default_covers_local(default: dict[str,Any],local: dict[str,Any]) -> bool:
    """Return whether a shipped tag already contains all reusable local meaning."""
    local_category=str(local.get("category") or "uncategorized")
    if local_category!="uncategorized" and local_category!=str(default.get("category") or "uncategorized"): return False
    if local.get("concept_id") and local.get("concept_id")!=default.get("concept_id"): return False
    if not set(local.get("aliases",[])).issubset(set(default.get("aliases",[]))): return False
    if any(default.get("properties",{}).get(key)!=value for key,value in local.get("properties",{}).items()): return False
    local_relations=local.get("relations") if isinstance(local.get("relations"),dict) else {}
    default_relations=default.get("relations") if isinstance(default.get("relations"),dict) else {}
    for key in ("attributes","implies","conflicts"):
        if not set(local_relations.get(key,[]) or []).issubset(set(default_relations.get(key,[]) or [])): return False
    if local_relations.get("parent") and local_relations.get("parent")!=default_relations.get("parent"): return False
    sensitivity=local.get("content_sensitivity") if isinstance(local.get("content_sensitivity"),dict) else {}
    if sensitivity and str(sensitivity.get("classification_status") or "unclassified")!="unclassified":
        if _reviewed_value_without_provenance(
            sensitivity
        ) != _reviewed_value_without_provenance(default.get("content_sensitivity")):
            return False
    ordering=local.get("ordering") if isinstance(local.get("ordering"),dict) else {}
    if ordering.get("reviewed") and _reviewed_value_without_provenance(
        ordering
    ) != _reviewed_value_without_provenance(default.get("ordering")):
        return False
    return True


def _same_tag_semantics(
    default: dict[str,Any],
    local: dict[str,Any],
    id_remap: dict[str,str] | None = None,
) -> bool:
    """Compare complete reviewed Tag meaning while allowing a local stable-ID alias."""
    left=_comparable(default); right=_comparable(local)
    left.pop("id",None); right.pop("id",None)
    for field in ("content_sensitivity", "ordering"):
        if field in left:
            left[field] = _reviewed_value_without_provenance(left[field])
        if field in right:
            right[field] = _reviewed_value_without_provenance(right[field])
    if id_remap:
        relations=right.get("relations")
        if isinstance(relations,dict):
            parent=str(relations.get("parent") or "")
            if parent in id_remap:relations["parent"]=id_remap[parent]
            for field in ("attributes","implies","conflicts"):
                values=relations.get(field)
                if isinstance(values,list):
                    relations[field]=[id_remap.get(str(value),value) for value in values]
    return left==right


def _canonicalize_tag_references(
    item: dict[str,Any],id_remap: dict[str,str],
) -> dict[str,Any]:
    result=json.loads(json.dumps(item))
    relations=result.get("relations")
    if not isinstance(relations,dict):return result
    parent=str(relations.get("parent") or "")
    if parent in id_remap:relations["parent"]=id_remap[parent]
    for field in ("attributes","implies","conflicts"):
        values=relations.get(field)
        if not isinstance(values,list):continue
        remapped=[]; seen=set()
        for value in values:
            replacement=id_remap.get(str(value),value)
            marker=str(replacement)
            if marker in seen:continue
            seen.add(marker); remapped.append(replacement)
        relations[field]=remapped
    return result


def _without_legacy_character_bridge(kind: str,item: dict[str,Any]) -> dict[str,Any]:
    """Remove app-generated legacy bridge fields that are not maintainer edits."""
    result=json.loads(json.dumps(item))
    link=result.get("knowledge_tag") if isinstance(result.get("knowledge_tag"),dict) else {}
    if (
        kind in {"series","character","outfit"}
        and str(link.get("source") or "")=="character_tag_bridge"
        and str(link.get("basis") or "")=="preferred_name"
    ):
        result.pop("knowledge_tag",None)
        representative={
            _normalized(value)
            for value in (result.get("name"),*result.get("aliases",[]))
            if _normalized(value)
        }
        for field in ("sdxl_tags","default_tags"):
            if field in result:
                result[field]=[
                    value for value in result.get(field,[])
                    if _normalized(value) not in representative
                ]
    return result


def _portable_default_covers_local(default: Any,local: Any) -> bool:
    """Return whether every meaningful local value is retained by the default."""
    if isinstance(local,dict):
        if not isinstance(default,dict): return False
        return all(
            key in default and _portable_default_covers_local(default[key],value)
            for key,value in local.items()
            if value not in (None,"",[],{})
        )
    if isinstance(local,list):
        if not isinstance(default,list): return False
        encoded={json.dumps(value,sort_keys=True,ensure_ascii=False) for value in default}
        return all(
            json.dumps(value,sort_keys=True,ensure_ascii=False) in encoded
            for value in local
        )
    return local==default


def _collection_default_covers_local(kind: str,default: dict[str,Any],local: dict[str,Any]) -> bool:
    if kind not in {"series","character","outfit"}: return False
    cleaned=_comparable(_without_legacy_character_bridge(kind,local))
    return _portable_default_covers_local(_comparable(default),cleaned)


def _looks_like_non_atomic_tag(value: str) -> bool:
    text=" ".join(str(value).strip().casefold().split()); words=text.split()
    if not text: return True
    if any(mark in text for mark in (".","\n","\r")) or len(words)>=8: return True
    if text.startswith(("and ","with ","wearing ")): return True
    if " from " in text or len(words)>=4 and " and " in text: return True
    if "{" in text or "}" in text: return True
    return text in {"no","open","pull","tight","baggy","brown","cargo","capri","high-waist","rolled up"}


def _read_payload(path: Path) -> dict[str,Any]:
    if not path.exists(): return {}
    try: value=json.loads(path.read_text(encoding="utf-8"))
    except (OSError,json.JSONDecodeError,TypeError): return {}
    return value if isinstance(value,dict) else {}


def _write_payload(path: Path,payload: dict[str,Any]) -> None:
    path.parent.mkdir(parents=True,exist_ok=True); temporary=path.with_suffix(path.suffix+".tmp")
    temporary.write_text(json.dumps(payload,indent=2,ensure_ascii=False)+"\n",encoding="utf-8"); temporary.replace(path)


@dataclass
class PromotionCandidate:
    id: str
    kind: str
    label: str
    change: str
    detail: str
    payload: dict[str,Any]
    selected_by_default: bool=True
    warnings: list[str]=field(default_factory=list)


@dataclass
class PromotionReport:
    promoted: dict[str,int]
    backup: str
    validation_warnings: list[str]


class PromotionRecoveryHold(RuntimeError):
    """Saved promotion effects cannot be safely treated as a new operation."""

    def __init__(self, backup: Path, state: str):
        self.backup=Path(backup); self.state=state
        super().__init__(
            f"Promotion is held ({state}). Participant changes may already be saved. "
            f"Keep the backup and review this operation before starting another proposal: {backup}. "
            "No automatic replay or recovery was performed."
        )


def _promotion_bytes(path: Path) -> bytes|None:
    from .model_resource_registry import _bounded_read
    try:
        if path.stat(follow_symlinks=False).st_nlink!=1:
            raise ValueError("Promotion evidence cannot use a hard-linked file.")
    except FileNotFoundError:pass
    return _bounded_read(path)


def _promotion_digest(raw: bytes|None) -> str|None:
    return hashlib.sha256(raw).hexdigest() if raw is not None else None


def _promotion_json(raw: bytes|None) -> dict:
    def pairs(values):
        result={}
        for key,value in values:
            if key in result:raise ValueError("Duplicate promotion receipt field.")
            result[key]=value
        return result
    def constant(_):raise ValueError("Unsupported promotion receipt value.")
    value=json.loads(raw,object_pairs_hook=pairs,parse_constant=constant)
    if not isinstance(value,dict):raise ValueError("Invalid promotion receipt.")
    return value


def _promotion_receipt(root: Path,backup: Path) -> tuple[dict,bytes]:
    root=root.absolute(); backup=backup.absolute()
    if backup.parent!=root/'backups' or not backup.name.startswith('defaults_before_promotion_'):
        raise ValueError("Promotion recovery must remain inside its original backup namespace.")
    raw=_promotion_bytes(backup/'recovery.json'); value=_promotion_json(raw)
    if type(value.get('schema_version')) is not int:raise ValueError("Invalid promotion receipt version.")
    if value.get('schema_version')==1:
        if value.get('status') not in {'prepared','complete','restored'} or not isinstance(value.get('files'),list):
            raise ValueError("Invalid legacy promotion receipt.")
        return value,raw
    if type(value.get('schema_version')) is not int or value['schema_version']!=2 or value.get('kind')!='knowledge-promotion':
        raise ValueError("Unsupported promotion receipt.")
    if value.get('status') not in {'prepared','participants_verified','complete','restored'}:
        raise ValueError("Invalid promotion phase.")
    files=value.get('files')
    if not isinstance(files,list) or not 0<len(files)<=64:raise ValueError("Invalid promotion participants.")
    allowed={f'data/defaults/{name}' for _,_,name in RECORD_SPECS.values()}
    allowed.update({'data/defaults/tag_aliases.json','data/defaults/tag_appearance.json','data/defaults/automation_rules.json','data/user/tags.json','data/user/characters.json','data/user/outfits.json'})
    seen=set()
    def fingerprint(v):return v is None or isinstance(v,str) and re.fullmatch('[0-9a-f]{64}',v) is not None
    for item in files:
        if not isinstance(item,dict) or item.get('target') not in allowed or item['target'] in seen:raise ValueError("Invalid promotion target.")
        seen.add(item['target'])
        if not fingerprint(item.get('before_sha256')) or 'before_sha256' not in item or not fingerprint(item.get('after_sha256')) or type(item.get('after_verified')) is not bool:
            raise ValueError("Invalid promotion fingerprints.")
        if item['after_verified'] and item.get('after_sha256') is None:raise ValueError("Missing verified promotion fingerprint.")
        if _promotion_digest(_promotion_bytes(backup/item['target']))!=item['before_sha256']:
            raise ValueError("Promotion backup no longer matches its receipt.")
    if 'manifest_before' not in value or not fingerprint(value['manifest_before']):raise ValueError("Invalid prior manifest evidence.")
    if 'expected_manifest' not in value:raise ValueError("Missing manifest evidence field.")
    manifest=value['expected_manifest']
    if manifest is not None:
        if not isinstance(manifest,dict) or manifest.get('schema_version')!=2 or Path(manifest.get('backup','')).absolute()!=backup:
            raise ValueError("Invalid expected promotion manifest.")
        hashes={x['target']:x['after_sha256'] for x in files if x['after_verified']}
        if len(hashes)!=len(files) or manifest.get('source_fingerprints')!=hashes:raise ValueError("Manifest does not bind every promotion participant.")
        if not isinstance(manifest.get('candidate_ids'),list) or not all(isinstance(x,str) for x in manifest['candidate_ids']):raise ValueError("Invalid promotion candidates.")
        if not isinstance(manifest.get('counts'),dict) or not all(isinstance(k,str) and type(v) is int and v>0 for k,v in manifest['counts'].items()):raise ValueError("Invalid promotion counts.")
        if sum(manifest['counts'].values())!=len(manifest['candidate_ids']):raise ValueError("Promotion count mismatch.")
    if value['status'] in {'participants_verified','complete'} and manifest is None:raise ValueError("Missing terminal promotion evidence.")
    return value,raw


def _inspect_promotion(root: Path,backup: Path) -> dict[str,Any]:
    value,raw=_promotion_receipt(root,backup)
    pin=_promotion_digest(raw)
    if value['schema_version']==1:
        return {'state':'legacy_unknown','phase':value['status'],'terminal':value['status'] in {'complete','restored'},'receipt_sha256':pin}
    states=[]
    for item in value['files']:
        current=_promotion_digest(_promotion_bytes(root/item['target']))
        states.append('after' if item['after_verified'] and current==item['after_sha256'] else 'before' if current==item['before_sha256'] else 'diverged')
    manifest_raw=_promotion_bytes(root/'data/defaults/promotion_manifest.json')
    manifest=value['expected_manifest']
    if 'diverged' in states:state='diverged'
    elif value['status']=='restored' and all(x=='before' for x in states):state='restored'
    elif all(x=='after' for x in states) and manifest is not None:
        try:matches=_promotion_json(manifest_raw)==manifest
        except (ValueError,TypeError):matches=False
        state=('complete' if value['status']=='complete' else 'publication_verified') if matches else 'publication_pending' if _promotion_digest(manifest_raw)==value['manifest_before'] else 'diverged'
    else:state='prepared'
    if _promotion_bytes(backup/'recovery.json')!=raw:raise ValueError("Promotion receipt changed during inspection.")
    return {'state':state,'phase':value['status'],'terminal':value['status'] in {'complete','restored'},'receipt_sha256':pin}


class KnowledgePromotionService:
    """Preview and promote reusable local knowledge into versioned defaults."""

    def __init__(self,app_root: str|Path):
        self.root=Path(app_root); self.user=self.root/"data"/"user"; self.defaults=self.root/"data"/"defaults"

    def _character_compatibility_items(
        self,
        kind: str,
        items: Iterable[dict[str, Any]],
        *,
        include_user_relationships: bool,
    ) -> list[dict[str, Any]]:
        default_relationships = tuple(
            RelationshipStore(
                self.defaults / "relationships.json"
            ).relationships.values()
        )
        if not include_user_relationships:
            return character_record_compatibility_payloads(
                kind, items, default_relationships,
            )
        user_relationships = tuple(
            RelationshipStore(
                self.user / "relationships.json"
            ).relationships.values()
        )
        return character_record_layered_compatibility_payloads(
            kind, items, default_relationships, user_relationships,
        )

    def _tag_compatibility_items(
        self,
        items: Iterable[dict[str,Any]],
    ) -> list[dict[str,Any]]:
        relationships_by_id=dict(
            RelationshipStore(
                self.defaults/"relationships.json",
            ).relationships
        )
        relationships_by_id.update(
            RelationshipStore(
                self.user/"relationships.json",
            ).relationships
        )
        relationships=tuple(relationships_by_id.values())
        index=tag_alias_compatibility_index(relationships)
        result=[]
        for item in items:
            projected=tag_alias_compatibility_payload(
                TagRecord.from_dict(item),relationships,index=index,
            )
            value=json.loads(json.dumps(item))
            if "aliases" in projected:
                value["aliases"]=projected["aliases"]
            else:
                value.pop("aliases",None)
            result.append(value)
        return result

    def _default_items(self,kind: str) -> list[dict[str,Any]]:
        _,key,target=RECORD_SPECS[kind]; paths=[self.defaults/target]
        if kind=="tag":
            return list(self._effective_tag_defaults(()).tags)
        items=[]
        for path in dict.fromkeys(paths): items.extend(item for item in _read_payload(path).get(key,[]) if isinstance(item,dict))
        if kind in {"series", "character", "outfit"}:
            return self._character_compatibility_items(
                kind, items, include_user_relationships=False,
            )
        return items

    def _local_items(self, kind: str, filename: str, key: str) -> list[dict[str, Any]]:
        items = [
            item for item in _read_payload(self.user / filename).get(key, ())
            if isinstance(item, dict)
        ]
        if kind=="tag":
            return self._tag_compatibility_items(items)
        if kind in {"series", "character", "outfit"}:
            return self._character_compatibility_items(
                kind, items, include_user_relationships=True,
            )
        return items

    def _effective_tag_defaults(
        self,
        candidates: Iterable[PromotionCandidate],
    ) -> EffectiveTagDefaults:
        chosen = list(candidates)
        promoted = json.loads(json.dumps(_read_payload(self.defaults / "promoted_tags.json")))
        records = [item for item in promoted.get("tags", []) if isinstance(item, dict)]
        for candidate in (item for item in chosen if item.kind == "tag"):
            matches = _matching_record_indexes("tag", candidate.payload, records)
            if matches:
                records[matches[0]] = json.loads(json.dumps(candidate.payload))
            else:
                records.append(json.loads(json.dumps(candidate.payload)))
        promoted["tags"] = records
        lifecycle = next((item for item in chosen if item.kind == "tag_lifecycle"), None)
        if lifecycle is not None:
            promoted["removed_tag_ids"] = list(
                lifecycle.payload.get("removed_tag_ids", [])
            )
            promoted["merged_tag_ids"] = dict(
                lifecycle.payload.get("merged_tag_ids") or {}
            )
        layers = []
        for name in ("foundation_tags.json", "community_tags.json"):
            layers.append([
                item for item in _read_payload(self.defaults / name).get("tags", [])
                if isinstance(item, dict)
            ])
        layers.append(records)
        resolved=resolve_effective_tag_defaults(
            layers,
            removed_tag_ids=promoted.get("removed_tag_ids", []),
            merged_tag_ids=dict(promoted.get("merged_tag_ids") or {}),
        )
        alias_path=self.defaults/"tag_aliases.json"
        aliases_by_tag=(
            load_tag_alias_source(alias_path)
            if alias_path.exists()
            else {
                str(item.get("id") or ""):tuple(
                    str(value) for value in item.get("aliases",())
                    if str(value).strip()
                )
                for item in resolved.tags
                if str(item.get("id") or "") and item.get("aliases")
            }
        )
        for candidate in (item for item in chosen if item.kind=="tag"):
            tag_id=str(candidate.payload.get("id") or "")
            tag_id=resolved.id_remap.get(tag_id,tag_id)
            values=tuple(
                str(value) for value in candidate.payload.get("aliases",())
                if str(value).strip()
            )
            if values:
                aliases_by_tag[tag_id]=values
            else:
                aliases_by_tag.pop(tag_id,None)
        effective=[]
        for item in resolved.tags:
            record=json.loads(json.dumps(item))
            values=aliases_by_tag.get(str(record.get("id") or ""),())
            if values:
                record["aliases"]=list(values)
            else:
                record.pop("aliases",None)
            effective.append(record)
        return EffectiveTagDefaults(
            tuple(effective),resolved.id_remap,resolved.removed_tag_ids,
            resolved.merged_tag_ids,resolved.findings,
        )

    @staticmethod
    def _candidate_id(kind: str,identity: tuple) -> str:
        digest=hashlib.sha256(repr((kind,identity)).encode("utf-8")).hexdigest()[:16]; return f"{kind}_{digest}"

    def candidates_for_default_overrides(
        self,
        override_items: Iterable[Any],
    ) -> list[PromotionCandidate]:
        """Build narrow, reviewed default candidates from selected working fields.

        Each candidate begins with the current shipped record and overlays only the
        selected local fields. Unselected local differences therefore remain local
        instead of being promoted accidentally.
        """
        selected = list(override_items)
        unsupported = [
            item for item in selected
            if getattr(item, "disabled", False)
            or getattr(item, "field", "") == "__disabled__"
            or getattr(item, "kind", "") not in RECORD_SPECS
        ]
        if unsupported:
            raise ValueError(
                "Removed-default decisions cannot be promoted from this field-level "
                "review. Use the complete private defaults review for lifecycle changes."
            )
        grouped: dict[tuple[str, str], list[Any]] = {}
        for item in selected:
            grouped.setdefault(
                (str(getattr(item, "kind", "")), str(getattr(item, "stable_id", ""))),
                [],
            ).append(item)
        result: list[PromotionCandidate] = []
        effective_tags = self._effective_tag_defaults(())
        for (kind, stable_id), items in sorted(grouped.items()):
            user_file, key, _target = RECORD_SPECS[kind]
            local_records = self._local_items(kind, user_file, key)
            local_id = str(getattr(items[0], "local_id", "") or stable_id)
            local = next(
                (record for record in local_records if str(record.get("id") or "") == local_id),
                None,
            )
            defaults = (
                list(effective_tags.tags) if kind == "tag" else self._default_items(kind)
            )
            shipped = next(
                (record for record in defaults if str(record.get("id") or "") == stable_id),
                None,
            )
            if shipped is None or local is None:
                raise RuntimeError(
                    f"{LABELS[kind]} '{stable_id}' changed after the comparison opened. "
                    "Reopen it and choose the current settings again."
                )
            payload = _portable(kind, shipped)
            if kind == "tag":
                payload["provenance"] = json.loads(
                    json.dumps(shipped.get("provenance", []))
                )
            sanitized_local = _portable(
                kind, _without_legacy_character_bridge(kind, local)
            )
            fields = sorted({str(getattr(item, "field", "")) for item in items})
            for field_name in fields:
                if field_name in sanitized_local:
                    payload[field_name] = json.loads(
                        json.dumps(sanitized_local[field_name])
                    )
                else:
                    payload.pop(field_name, None)
            if kind == "tag" and set(fields) <= {"aliases"} and "promotion" in shipped:
                payload["promotion"] = json.loads(json.dumps(shipped["promotion"]))
            payload["id"] = stable_id
            if kind == "tag" and "relations" in fields:
                payload = _canonicalize_tag_references(
                    payload, effective_tags.id_remap,
                )
            elif kind == "category" and "base_tag_id" in fields:
                base_tag_id = str(payload.get("base_tag_id") or "")
                if base_tag_id in effective_tags.id_remap:
                    payload["base_tag_id"] = effective_tags.canonical_id(base_tag_id)
            if _comparable(payload) == _comparable(shipped):
                continue
            field_labels = sorted({
                str(getattr(item, "field_label", "") or getattr(item, "field", ""))
                for item in items
            })
            label = str(
                local.get("display") or local.get("name")
                or local.get("target_tag") or stable_id
            )
            identity = (stable_id, tuple(fields))
            result.append(PromotionCandidate(
                self._candidate_id(f"{kind}_selected_fields", identity),
                kind,
                label,
                "Update selected default settings",
                LABELS[kind],
                payload,
                True,
                ["Selected settings only: " + ", ".join(field_labels) + "."],
            ))
        return result

    def candidates(self) -> list[PromotionCandidate]:
        result=[]; suggestion_engine=None
        effective_tag_defaults=self._effective_tag_defaults(())
        seeded=_read_payload(self.user/"default_knowledge_state.json").get("records",{})
        seeded_labels={
            "tag":"tags","merge_rule":"merge_rules","category":"categories",
            "pattern":"patterns","series":"series","character":"characters",
            "outfit":"outfits",
        }
        seeded_hashes={label:{str(value.get("local_id") or ""):value.get("hash") for value in records.values() if isinstance(value,dict) and value.get("local_id")} for label,records in seeded.items() if isinstance(records,dict)}
        for kind,(user_file,key,_) in RECORD_SPECS.items():
            local=self._local_items(kind,user_file,key)
            defaults=(
                list(effective_tag_defaults.tags)
                if kind=="tag" else self._default_items(kind)
            )
            local_seen_ids=set(); local_seen_canonical=set()
            for item in local:
                seeded_label=seeded_labels.get(kind)
                local_id=str(item.get("id") or "")
                seeded_hash=seeded_hashes.get(seeded_label,{}).get(local_id) if seeded_label else None
                if seeded_label:
                    local_hash=_payload_hash(item)
                    if seeded_hash==local_hash:
                        continue
                identities=_identities(kind,item); identity=_identity(kind,item)
                if local_id and local_id in local_seen_ids: continue
                if identity in local_seen_canonical: continue
                if local_id: local_seen_ids.add(local_id)
                local_seen_canonical.add(identity)
                matches=[defaults[index] for index in _matching_record_indexes(kind,item,defaults)]
                existing=next((value for value in matches if _identity(kind,value)==identity),None) or (matches[0] if matches else None); portable=_portable(kind,item); notes=[]
                if kind=="relationship" and portable.get("kind")==IDENTITY_ALIAS:
                    # Other Names are promoted through their source Tag so the
                    # reviewed alias source and compiler remain one authority.
                    continue
                if kind=="tag":
                    portable=_canonicalize_tag_references(
                        portable,effective_tag_defaults.id_remap,
                    )
                    if existing is not None:
                        # A working profile may still carry a legacy layer-local
                        # ID for the same canonical Tag. Promotion updates the
                        # shipped identity; it must not replace that stable ID
                        # with the compatibility spelling.
                        portable["id"]=str(existing.get("id") or portable.get("id") or "")
                        portable=_updated_existing_tag_default(existing,portable)
                elif kind=="category":
                    base_tag_id=str(portable.get("base_tag_id") or "")
                    if base_tag_id in effective_tag_defaults.id_remap:
                        portable["base_tag_id"]=effective_tag_defaults.canonical_id(base_tag_id)
                if any(
                    _comparable(value)==_comparable(portable)
                    or kind=="tag" and _same_tag_semantics(
                        value,portable,effective_tag_defaults.id_remap,
                    )
                    or seeded_hash is None and kind=="tag" and _tag_default_covers_local(value,portable)
                    or _collection_default_covers_local(kind,value,portable)
                    for value in matches
                ): continue
                if kind=="tag" and str(portable.get("category") or "uncategorized")=="uncategorized":
                    if suggestion_engine is None: suggestion_engine=self._tag_suggestion_engine()
                    suggestion=suggestion_engine.suggest(str(portable.get("display") or ""),include_similar=False) if suggestion_engine else None
                    if suggestion and suggestion.category!="uncategorized" and suggestion.confidence>=.90:
                        portable["category"]=suggestion.category
                        if suggestion.concept_id: portable["concept_id"]=suggestion.concept_id
                        if suggestion.properties: portable["properties"]={**portable.get("properties",{}),**suggestion.properties}
                        notes.append(f"Suggested {suggestion.category} ({suggestion.confidence:.0%}): {suggestion.reason}")
                change="Update default" if existing else "Add to defaults"
                label=str(item.get("display") or item.get("name") or item.get("target_tag") or item.get("id") or LABELS[kind])
                selected=not (kind=="character" and str(item.get("identity_type") or "") in {"generic","unknown"})
                if not selected: notes.append("Generic or unknown characters may describe only one dataset; review before promotion.")
                if kind=="tag" and _looks_like_non_atomic_tag(label):
                    selected=False; notes.append("This looks like caption prose, a combined identity, a template, or a context-free fragment; keep it out of defaults unless reviewed.")
                if kind=="tag" and str(portable.get("category") or "uncategorized")=="uncategorized":
                    selected=False; notes.append("No reliable category is known yet; classify this tag before adding it to defaults.")
                if kind=="tag" and existing and any(portable.get(field) not in (None,{},"") and existing.get(field) not in (None,{},"") and portable.get(field)!=existing.get(field) for field in ("category","concept_id","properties")):
                    # A saved private-development override is exactly the
                    # maintainer change this workflow exists to distribute.
                    # Keep the conflict visible, but recommend the override so
                    # it cannot be silently omitted from a release.
                    selected=True; notes.append("This deliberately changes existing shipped semantics; review the exact before/after value before promotion.")
                result.append(PromotionCandidate(self._candidate_id(kind,identity),kind,label,change,LABELS[kind],portable,selected,notes))
        result.extend(self._automation_candidates())
        result.extend(self._lifecycle_candidates())
        appearance=self._appearance_candidate()
        if appearance is not None: result.append(appearance)
        exclusions={(str(item.get("candidate_id") or ""),str(item.get("payload_hash") or "")) for item in _read_payload(self.defaults/"promotion_exclusions.json").get("exclusions",[]) if isinstance(item,dict)}
        result=[item for item in result if (item.id,_payload_hash(item.payload)) not in exclusions]
        return sorted(result,key=lambda item:(item.kind,item.label.casefold()))

    def _lifecycle_candidates(self) -> list[PromotionCandidate]:
        result=[]
        local_tags=_read_payload(self.user/"tags.json")
        promoted=_read_payload(self.defaults/"promoted_tags.json")
        shipped_ids={
            str(item.get("id") or "")
            for kind in ("tag",)
            for item in self._default_items(kind)
            if str(item.get("id") or "")
        }
        removed=sorted({
            str(value) for value in local_tags.get("removed_tag_ids",[])
            if str(value) in shipped_ids
        })
        redirects={
            str(source):str(target)
            for source,target in dict(local_tags.get("merged_tag_ids") or {}).items()
            if str(source) in shipped_ids and str(source)!=str(target)
        }
        default_removed={str(value) for value in promoted.get("removed_tag_ids",[])}
        default_redirects={
            str(source):str(target)
            for source,target in dict(promoted.get("merged_tag_ids") or {}).items()
        }
        if not set(removed).issubset(default_removed) or any(
            default_redirects.get(source)!=target
            for source,target in redirects.items()
        ):
            payload={
                "removed_tag_ids":sorted(default_removed|set(removed)),
                "merged_tag_ids":dict(sorted({**default_redirects,**redirects}.items())),
            }
            result.append(PromotionCandidate(
                "tag_lifecycle","tag_lifecycle","Removed or merged Tags",
                "Update default lifecycle",LABELS["tag_lifecycle"],payload,
            ))

        local_categories=_read_payload(self.user/"categories.json")
        default_category_ids={
            str(item.get("id") or "")
            for item in self._default_items("category")
        }
        disabled=sorted({
            str(value) for value in local_categories.get("disabled_default_ids",[])
            if str(value) in default_category_ids
        })
        if disabled:
            result.append(PromotionCandidate(
                "category_lifecycle","category_lifecycle",
                "Removed default Categories","Update default lifecycle",
                LABELS["category_lifecycle"],{"disabled_default_ids":disabled},
            ))
        return result

    def _appearance_candidate(self) -> PromotionCandidate|None:
        local_path=self.user/"tag_appearance.json"
        if not local_path.exists(): return None
        local=_read_payload(local_path)
        default=_read_payload(self.defaults/"tag_appearance.json")
        if _comparable_appearance(local)==_comparable_appearance(default):
            return None
        portable=json.loads(json.dumps(local))
        portable["revision"]=0
        return PromotionCandidate(
            "appearance_profile","appearance_profile",
            "Tag and Category appearance defaults","Update default profile",
            LABELS["appearance_profile"],portable,
        )

    def record_exclusions(self,candidates: Iterable[PromotionCandidate],*,reason: str="reviewed_nonportable_or_conflicting") -> int:
        """Remember exact rejected versions without retaining private candidate text."""
        chosen=list(candidates)
        if not chosen: return 0
        if (not isinstance(reason,str) or not reason
                or any(not isinstance(item.id,str) or not item.id or not isinstance(item.kind,str) or not item.kind for item in chosen)
                or len({item.id for item in chosen})!=len(chosen)):
            raise ValueError("Choose distinct valid candidate identities and a review reason before recording exclusions.")
        path=self.defaults/"promotion_exclusions.json"
        # This is retained review authority,not an optional discovery hint.
        # The tolerant catalog reader must never turn unreadable state into an
        # empty ledger that a subsequent write silently replaces.
        def unique_fields(pairs):
            value={}
            for key,item in pairs:
                if key in value:raise ValueError("The exclusion ledger contains duplicate fields. Preserve it and review recovery before retrying.")
                value[key]=item
            return value
        def invalid_constant(value):
            raise ValueError("The exclusion ledger contains an unsupported JSON value. Preserve it and review recovery before retrying.")
        try:raw=path.read_text(encoding="utf-8")
        except FileNotFoundError:payload={"schema_version":1,"exclusions":[]}
        else:
            payload=json.loads(raw,object_pairs_hook=unique_fields,parse_constant=invalid_constant)
            if (not isinstance(payload,dict) or type(payload.get("schema_version")) is not int
                    or payload["schema_version"]!=1 or not isinstance(payload.get("exclusions"),list)):
                raise ValueError("The exclusion ledger has an unsupported format. Preserve it and review recovery before retrying.")
        records=payload["exclusions"]
        identities=set()
        for item in records:
            if (not isinstance(item,dict)
                    or any(not isinstance(item.get(key),str) or not item[key] for key in ("candidate_id","kind","reason","reviewed_at"))
                    or not isinstance(item.get("payload_hash"),str)
                    or re.fullmatch(r"[0-9a-f]{64}",item["payload_hash"]) is None
                    or item["candidate_id"] in identities):
                raise ValueError("The exclusion ledger contains an invalid or duplicate review. Preserve it and review recovery before retrying.")
            identities.add(item["candidate_id"])
        by_id={str(item.get("candidate_id") or ""):item for item in records}; stamp=datetime.now(timezone.utc).isoformat(timespec="seconds")
        for item in chosen:
            by_id[item.id]={**by_id.get(item.id,{}),"candidate_id":item.id,"kind":item.kind,"payload_hash":_payload_hash(item.payload),"reason":reason,"reviewed_at":stamp}
        payload["exclusions"]=sorted(by_id.values(),key=lambda item:(str(item.get("kind")),str(item.get("candidate_id"))))
        _write_payload(path,payload)
        return len(chosen)

    def _tag_suggestion_engine(self):
        try:
            from .knowledge_engine import FoundationKnowledge,SuggestionEngine
            from .pattern_registry import PatternRegistry
            from .tag_database import TagDatabase
            knowledge=TagDatabase(self.user/"tags.json")
            patterns=PatternRegistry(self.defaults/"patterns.json",self.user/"patterns.json")
            return SuggestionEngine(FoundationKnowledge(self.defaults/"modifiers.json",self.defaults/"concepts.json"),patterns,knowledge)
        except Exception: return None

    def _automation_candidates(self) -> list[PromotionCandidate]:
        local=_read_payload(self.user/"automation_rules.json"); defaults=_read_payload(self.defaults/"automation_rules.json"); result=[]
        for name,values in {**local.get("variables",{}),**local.get("variable_overrides",{})}.items():
            current=defaults.get("variables",{}).get(name,[])
            merged=[]; seen=set()
            for value in [*current,*values]:
                key=_normalized(value)
                if key and key not in seen: seen.add(key); merged.append(value)
            if merged==current: continue
            payload={"name":name,"values":merged}; identity=(name,)
            result.append(PromotionCandidate(self._candidate_id("automation_variable",identity),"automation_variable",name,"Update default",LABELS["automation_variable"],payload))
        for kind in ("merge_rules","wildcard_rules","combine_rules"):
            existing={rule_key(kind,item) for item in defaults.get(kind,[]) if isinstance(item,dict)}
            for item in local.get(kind,[]):
                if not isinstance(item,dict) or rule_key(kind,item) in existing: continue
                identity=rule_key(kind,item); label=str(item.get("replace") or item.get("pattern") or kind)
                payload={"rule_kind":kind,"record":dict(item)}
                result.append(PromotionCandidate(self._candidate_id("automation_rule",identity),"automation_rule",label,"Add to defaults",LABELS["automation_rule"],payload))
        return result

    def validate(self,candidates: Iterable[PromotionCandidate]) -> list[str]:
        chosen=list(candidates); warnings=[]
        disabled_category_ids={
            str(value)
            for item in chosen if item.kind=="category_lifecycle"
            for value in item.payload.get("disabled_default_ids",[])
        }
        category_by_id={
            str(item.get("id")):item for item in self._default_items("category")
            if str(item.get("id")) not in disabled_category_ids
        }
        category_by_id.update({
            str(item.payload.get("id")):item.payload
            for item in chosen if item.kind=="category"
        })
        category_ids=set(category_by_id)
        category_records=list(category_by_id.values())
        removed_character_ids={
            str(value) for item in chosen if item.kind=="character_lifecycle"
            for value in item.payload.get("removed_ids",[])
        }
        removed_character_ids.update(
            str(value) for item in chosen if item.kind=="collection_reconciliation"
            for value in item.payload.get("remove_character_ids",[])
        )
        removed_outfit_ids={
            str(value) for item in chosen if item.kind=="outfit_lifecycle"
            for value in item.payload.get("removed_ids",[])
        }
        removed_outfit_ids.update(
            str(value) for item in chosen if item.kind=="collection_reconciliation"
            for value in item.payload.get("remove_outfit_ids",[])
        )
        series_by_id={str(item.get("id")):item for item in self._default_items("series")}
        series_by_id.update({
            str(item.payload.get("id")):item.payload
            for item in chosen if item.kind=="series"
        })
        series_ids=set(series_by_id)
        character_by_id={
            str(item.get("id")):item for item in self._default_items("character")
            if str(item.get("id")) not in removed_character_ids
        }
        character_by_id.update({
            str(item.payload.get("id")):item.payload
            for item in chosen if item.kind=="character"
        })
        character_ids=set(character_by_id)
        outfit_by_id={
            str(item.get("id")):item for item in self._default_items("outfit")
            if str(item.get("id")) not in removed_outfit_ids
        }
        outfit_by_id.update({
            str(item.payload.get("id")):item.payload
            for item in chosen if item.kind=="outfit"
        })
        outfit_by_id.update({
            str(record.get("id")):record
            for item in chosen if item.kind=="collection_reconciliation"
            for record in item.payload.get("upsert_outfits",[])
            if isinstance(record,dict) and str(record.get("id") or "")
        })
        effective_tags=self._effective_tag_defaults(chosen)
        warnings.extend(effective_tags.findings)
        tag_records=list(effective_tags.tags)
        tag_by_id={str(item.get("id") or ""):item for item in tag_records}
        tag_ids={str(item.get("id") or "") for item in tag_records}; tag_names={_normalized(value) for item in tag_records for value in [item.get("display",""),*item.get("aliases",[])] if _normalized(value)}

        def validate_stable_tag_reference(value: Any,label: str) -> None:
            stable_id=str(value or "").strip()
            if not stable_id:return
            canonical=effective_tags.canonical_id(stable_id)
            if stable_id in effective_tags.id_remap and canonical!=stable_id:
                warnings.append(
                    f"{label} references noncanonical Tag '{stable_id}'; use '{canonical}'."
                )
            elif stable_id not in tag_ids:
                warnings.append(f"{label} references unknown Tag '{stable_id}'.")
        concepts=_read_payload(self.defaults/"concepts.json").get("concepts",[]); concept_ids={str(item.get("id")) for item in concepts if isinstance(item,dict)}
        modifier_ids=set(_read_payload(self.defaults/"modifiers.json").get("groups",{}))
        variables=set(_read_payload(self.defaults/"automation_rules.json").get("variables",{})); variables.update(str(item.payload.get("name")) for item in chosen if item.kind=="automation_variable")
        for payload in tag_records:
            label=str(payload.get("display") or payload.get("id") or "Tag")
            category=str(payload.get("category") or "")
            concept=str(payload.get("concept_id") or "")
            if category and category!="uncategorized" and category not in category_ids:
                warnings.append(f"{label}: category '{category}' is not promoted or shipped.")
            if concept and concept not in concept_ids|modifier_ids:
                warnings.append(f"{label}: reusable subject '{concept}' is not shipped.")
            relations=payload.get("relations") if isinstance(payload.get("relations"),dict) else {}
            for field in ("parent","implies","conflicts"):
                values=relations.get(field); values=[] if not values else values if isinstance(values,list) else [values]
                for value in values:
                    if str(value) not in tag_ids and _normalized(value) not in tag_names:
                        warnings.append(f"{label}: {field} references unknown Tag '{value}'.")
        for record_id,payload in series_by_id.items():
            link=payload.get("knowledge_tag") if isinstance(payload.get("knowledge_tag"),dict) else {}
            representative_tag_id=str(link.get("tag_id") or "")
            if representative_tag_id:
                validate_stable_tag_reference(
                    representative_tag_id,
                    f"Character Source {record_id} representative",
                )
        for kind,records in (("Character",character_by_id),("Outfit",outfit_by_id)):
            for record_id,payload in records.items():
                series_id=str(payload.get("series_id") or "")
                if series_id and series_id not in series_ids:
                    warnings.append(f"{kind} {record_id} references unknown Character Source '{series_id}'.")
                if kind=="Outfit":
                    missing=[value for value in payload.get("character_ids",[]) if str(value) not in character_ids]
                    if missing: warnings.append(f"Outfit {record_id} references {len(missing)} unknown Character(s).")
                representative={
                    _normalized(value)
                    for value in (payload.get("name"),*payload.get("aliases",[]))
                    if _normalized(value)
                }
                link=payload.get("knowledge_tag") if isinstance(payload.get("knowledge_tag"),dict) else {}
                representative_tag_id=str(link.get("tag_id") or "")
                if representative_tag_id:
                    validate_stable_tag_reference(
                        representative_tag_id,
                        f"{kind} {record_id} representative",
                    )
                tag=tag_by_id.get(representative_tag_id)
                if tag:
                    representative.update(
                        _normalized(value)
                        for value in (tag.get("display"),*tag.get("aliases",[]))
                        if _normalized(value)
                    )
                if any(_normalized(value) in representative for value in payload.get("sdxl_tags",[])):
                    warnings.append(f"{kind} {record_id} repeats its representative as a component Tag.")
        for review in _read_payload(self.defaults/"character_variant_reviews.json").get("reviews",[]):
            if not isinstance(review,dict) or review.get("status")!="reviewed": continue
            variant_id=str(review.get("variant_id") or "")
            base_id=str(review.get("base_character_id") or "")
            variant_type=str(review.get("variant_type") or "")
            if variant_type=="outfit":
                record=outfit_by_id.get(variant_id)
                if record is None or list(record.get("character_ids",[]))!=[base_id] or variant_id in character_ids:
                    warnings.append(f"Reviewed outfit variant {variant_id} has an invalid typed role.")
            else:
                record=character_by_id.get(variant_id)
                if record is None or str(record.get("base_character_id") or "")!=base_id or str(record.get("variant_type") or "")!=variant_type or variant_id in outfit_by_id:
                    warnings.append(f"Reviewed identity variant {variant_id} has an invalid typed role.")
        for category in category_records:
            base_tag_id=str(category.get("base_tag_id") or "")
            if base_tag_id:
                validate_stable_tag_reference(
                    base_tag_id,
                    f"Category {category.get('name') or category.get('id')} base",
                )
            parent=category.get("parent_id")
            if parent and str(parent) not in category_ids: warnings.append(f"{category.get('name') or category.get('id')}: parent category ‘{parent}’ is not promoted or shipped.")
        for item in chosen:
            payload=item.payload
            if item.kind in {"tag","pattern"} and payload.get("category") and str(payload["category"]) not in category_ids:
                warnings.append(f"{item.label}: category ‘{payload['category']}’ is not promoted or shipped.")
            if item.kind=="category":
                ordering=payload.get("ordering") if isinstance(payload.get("ordering"),dict) else {}
                group=str(ordering.get("group") or "")
                if group and group not in ORDER_GROUPS:warnings.append(f"{item.label}: category output group ‘{group}’ is invalid.")
                if ordering.get("priority") is not None:
                    try: priority=int(ordering["priority"])
                    except (TypeError,ValueError): priority=MAX_TAG_PRIORITY+1
                    if not MIN_TAG_PRIORITY<=priority<=MAX_TAG_PRIORITY:warnings.append(f"{item.label}: category baseline priority must be between {MIN_TAG_PRIORITY} and {MAX_TAG_PRIORITY}.")
            if item.kind=="character" and payload.get("series_id") and str(payload["series_id"]) not in series_ids:
                warnings.append(f"{item.label}: its series is not promoted or shipped.")
            if item.kind=="outfit":
                if payload.get("series_id") and str(payload["series_id"]) not in series_ids: warnings.append(f"{item.label}: its series is not promoted or shipped.")
                missing=[value for value in payload.get("character_ids",[]) if str(value) not in character_ids]
                if missing: warnings.append(f"{item.label}: {len(missing)} referenced character(s) are not promoted or shipped.")
            if item.kind=="tag":
                concept=str(payload.get("concept_id") or "")
                if concept and concept not in concept_ids|modifier_ids: warnings.append(f"{item.label}: reusable subject ‘{concept}’ is not shipped.")
                ordering=payload.get("ordering") if isinstance(payload.get("ordering"),dict) else {}
                if ordering:
                    group=str(ordering.get("group") or "")
                    if group not in ORDER_GROUPS: warnings.append(f"{item.label}: output group ‘{group}’ is invalid.")
                    try: priority=int(ordering.get("priority",0) or 0)
                    except (TypeError,ValueError): priority=MAX_TAG_PRIORITY+1
                    if not MIN_TAG_PRIORITY<=priority<=MAX_TAG_PRIORITY: warnings.append(f"{item.label}: output priority must be between {MIN_TAG_PRIORITY} and {MAX_TAG_PRIORITY}.")
                relations=payload.get("relations") if isinstance(payload.get("relations"),dict) else {}
                for field in ("parent","implies","conflicts"):
                    values=relations.get(field); values=[] if not values else values if isinstance(values,list) else [values]
                    for value in values:
                        if str(value) not in tag_ids and _normalized(value) not in tag_names: warnings.append(f"{item.label}: {field} references unknown tag ‘{value}’.")
            rule_values=[]
            if item.kind=="merge_rule": rule_values=[*payload.get("source_tags",[]),payload.get("target_tag","")]
            elif item.kind=="automation_rule":
                record=payload.get("record",{}); remove=record.get("remove",[]); remove=[remove] if isinstance(remove,str) else remove
                rule_values=[*remove,record.get("replace","")]
                for value in [record.get("pattern",""),*rule_values]:
                    for variable in re.findall(r"\{([^{}]+)\}",str(value)):
                        if variable not in variables: warnings.append(f"{item.label}: automation value ‘{variable}’ is not promoted or shipped.")
            for value in rule_values:
                if not value or "{" in str(value): continue
                if _normalized(value) not in tag_names: warnings.append(f"{item.label}: rule references unknown concrete tag ‘{value}’.")
            serialized=json.dumps(payload,ensure_ascii=False)
            if re.search(r"(?:[A-Za-z]:\\|/home/|/Users/|file://)",serialized,re.IGNORECASE): warnings.append(f"{item.label}: possible machine-local path detected.")
        relationship_records={
            str(item.get("id") or ""):item
            for item in self._default_items("relationship")
            if str(item.get("id") or "")
        }
        relationship_records.update({
            str(item.payload.get("id") or ""):item.payload
            for item in chosen if item.kind=="relationship"
            if str(item.payload.get("id") or "")
        })
        relationships=tuple(
            KnowledgeRelationship.from_dict(item)
            for item in relationship_records.values()
        )
        warnings.extend(
            issue.message for issue in validate_relationships(relationships)
        )
        for relationship in relationships:
            label=relationship.label or relationship.id
            for endpoint in relationship.endpoints:
                if endpoint.kind=="tag":
                    validate_stable_tag_reference(endpoint.id,f"{label} relationship")
                elif endpoint.kind=="category" and endpoint.id not in category_ids:
                    warnings.append(
                        f"{label}: relationship references unknown Category '{endpoint.id}'."
                    )
                elif endpoint.kind=="character_source" and endpoint.id not in series_ids:
                    warnings.append(
                        f"{label}: relationship references unknown Character Source '{endpoint.id}'."
                    )
                elif endpoint.kind=="character" and endpoint.id not in character_ids:
                    warnings.append(
                        f"{label}: relationship references unknown Character '{endpoint.id}'."
                    )
                elif endpoint.kind=="outfit" and endpoint.id not in outfit_by_id:
                    warnings.append(
                        f"{label}: relationship references unknown Outfit '{endpoint.id}'."
                    )
                # Modifier dimensions are an open typed namespace. Some reviewed
                # relationships (for example hair_length) are intentionally more
                # specific than the reusable placeholder groups in modifiers.json.

        appearance_candidate=next((item for item in chosen if item.kind=="appearance_profile"),None)
        appearance_payload=(
            appearance_candidate.payload if appearance_candidate is not None
            else _read_payload(self.defaults/"tag_appearance.json")
        )
        if appearance_payload:
            try:
                validate_tag_appearance_payload(appearance_payload)
            except Exception as exc:
                warnings.append(f"Tag appearance profile: {exc}")
            for tag_id in appearance_payload.get("tags",{}):
                validate_stable_tag_reference(tag_id,"Tag appearance profile")
            for category_id in appearance_payload.get("categories",{}):
                if str(category_id) not in category_ids:
                    warnings.append(
                        "Tag appearance profile references unknown Category "
                        f"'{category_id}'."
                    )
        for source,target in effective_tags.merged_tag_ids.items():
            if source not in effective_tags.removed_tag_ids:
                warnings.append(f"Tag redirect source '{source}' is not removed.")
            validate_stable_tag_reference(target,f"Removed Tag '{source}' redirect")
        return sorted(set(warnings))

    def _publish_tag_alias_authority(
        self,
        updates: dict[Path,dict[str,Any]],
        candidates: Iterable[PromotionCandidate],
    ) -> dict[Path,dict[str,Any]]:
        """Promote reviewed aliases without restoring shipped projections."""

        chosen=tuple(candidates)
        if not any(item.kind in {"tag","tag_lifecycle"} for item in chosen):
            return updates
        layer_paths=tuple(
            self.defaults/name
            for name in (
                "foundation_tags.json","community_tags.json","promoted_tags.json",
            )
        )
        payloads={
            path:json.loads(json.dumps(updates.get(path,_read_payload(path))))
            for path in layer_paths
        }
        raw_source=resolve_effective_tag_defaults(
            tuple(
                item for item in payloads[path].get("tags",())
                if isinstance(item,dict)
            )
            for path in layer_paths
        )
        alias_path=self.defaults/"tag_aliases.json"
        if alias_path.exists():
            aliases_by_tag=load_tag_alias_source(alias_path)
        else:
            aliases_by_tag={
                str(item.get("id") or ""):tuple(
                    str(value) for value in item.get("aliases",())
                    if str(value).strip()
                )
                for item in raw_source.tags
                if str(item.get("id") or "") and item.get("aliases")
            }
        for candidate in (item for item in chosen if item.kind=="tag"):
            tag_id=str(candidate.payload.get("id") or "").strip()
            if not tag_id:
                raise ValueError("Promoted Tag alias review omits its stable identity.")
            tag_id=raw_source.id_remap.get(tag_id,tag_id)
            values=tuple(
                str(value) for value in candidate.payload.get("aliases",())
                if str(value).strip()
            )
            if values:
                aliases_by_tag[tag_id]=values
            else:
                aliases_by_tag.pop(tag_id,None)
        alias_payload=tag_alias_source_payload_from_mapping(aliases_by_tag)
        if not alias_path.exists() or alias_payload!=_read_payload(alias_path):
            updates[alias_path]=alias_payload

        promoted_path=layer_paths[-1]
        retired_promoted=retire_shipped_tag_alias_projection_payload(
            payloads[promoted_path],
        )
        payloads[promoted_path]=retired_promoted
        if retired_promoted!=_read_payload(promoted_path):
            updates[promoted_path]=retired_promoted

        promoted=payloads[promoted_path]
        effective=resolve_effective_tag_defaults(
            (
                (
                    item for item in payloads[path].get("tags",())
                    if isinstance(item,dict)
                )
                for path in layer_paths
            ),
            removed_tag_ids=promoted.get("removed_tag_ids",()),
            merged_tag_ids=dict(promoted.get("merged_tag_ids") or {}),
        )
        if effective.findings:
            raise ValueError(
                "Promoted Tag aliases have unresolved identity findings: "
                +" ".join(effective.findings[:3])
            )
        with TemporaryDirectory(prefix="collectigen-promoted-aliases-") as folder:
            tags=TagDatabase(Path(folder)/"tags.json")
            tags.tags={
                str(item.get("id") or ""):TagRecord.from_dict(item)
                for item in effective.tags if str(item.get("id") or "")
            }
            tags._rebuild_lookup()
            compiled=build_default_tag_alias_relationships(
                tags,
                {
                    tag_id:values for tag_id,values in aliases_by_tag.items()
                    if tag_id in tags.tags
                },
            )

        relationship_path=self.defaults/"relationships.json"
        relationship_payload=json.loads(json.dumps(
            updates.get(relationship_path,_read_payload(relationship_path))
        ))
        current_payloads=tuple(
            json.loads(json.dumps(item))
            for item in relationship_payload.get("relationships",())
            if isinstance(item,dict)
        )
        current=tuple(
            KnowledgeRelationship.from_dict(item) for item in current_payloads
        )
        retained={
            item.id:item for item in current
            if dict(item.details).get("default_compiler")!=DEFAULT_ALIAS_COMPILER
        }
        retained_payloads={
            relationship.id:payload
            for relationship,payload in zip(current,current_payloads)
            if dict(relationship.details).get("default_compiler")
            !=DEFAULT_ALIAS_COMPILER
        }
        collisions=sorted(item.id for item in compiled if item.id in retained)
        if collisions:
            raise ValueError(
                "Promoted Other Names collide with independently managed "
                "relationships: "+", ".join(collisions[:10])
            )
        compiled_by_id={item.id:item for item in compiled}
        retained.update(compiled_by_id)
        issues=validate_relationships(retained.values())
        if issues:
            raise ValueError(" ".join(issue.message for issue in issues[:3]))
        relationship_payload["schema_version"]=max(
            1,int(relationship_payload.get("schema_version",1) or 1),
        )
        relationship_payload["relationships"]=[
            (
                retained_payloads[relationship_id]
                if relationship_id in retained_payloads
                else compiled_by_id[relationship_id].to_dict()
            )
            for relationship_id in sorted(retained)
        ]
        if relationship_payload!=_read_payload(relationship_path):
            updates[relationship_path]=relationship_payload
        return updates

    def _publish_character_projection_authority(
        self,
        updates: dict[Path, dict[str, Any]],
        candidates: Iterable[PromotionCandidate],
    ) -> dict[Path, dict[str, Any]]:
        """Compile changed Character record fields into canonical relationships."""

        paths = {
            "series": (self.defaults / "series.json", "series"),
            "character": (self.defaults / "characters.json", "characters"),
            "outfit": (self.defaults / "outfits.json", "outfits"),
        }
        relationship_path = self.defaults / "relationships.json"
        affected_paths = {path for path, _key in paths.values()} | {relationship_path}
        if not affected_paths.intersection(updates):
            return updates

        relationship_payload = json.loads(json.dumps(
            updates.get(relationship_path, _read_payload(relationship_path))
        ))
        staged_relationships = tuple(
            KnowledgeRelationship.from_dict(item)
            for item in relationship_payload.get("relationships", ())
            if isinstance(item, dict)
        )
        current_relationships = tuple(
            RelationshipStore(relationship_path).relationships.values()
        )
        canonical_projection_kinds = {
            ENTITY_TAG, CHARACTER_SOURCE, ASSOCIATED_CHARACTER, VERSION_OF,
        }
        record_paths = {path for path, _key in paths.values()}
        if not record_paths.intersection(updates):
            current_projection = {
                item.id: item.to_dict() for item in current_relationships
                if item.kind in canonical_projection_kinds
            }
            staged_projection = {
                item.id: item.to_dict() for item in staged_relationships
                if item.kind in canonical_projection_kinds
            }
            if current_projection == staged_projection:
                return updates
            raw_payloads = []
            for path, key in paths.values():
                payload = _read_payload(path)
                payload.setdefault(key, [])
                raw_payloads.append(payload)
            retired = retire_shipped_character_projection_payloads(
                *raw_payloads, staged_relationships,
            )
            for (_kind, (path, _key)), payload in zip(paths.items(), retired):
                updates[path] = payload
            return updates
        projection_fields = {
            "series": ("knowledge_tag",),
            "character": (
                "knowledge_tag", "series_id", "base_character_id", "variant_type",
            ),
            "outfit": ("knowledge_tag", "series_id", "character_ids"),
        }
        endpoint_kinds = {
            "series": "character_source",
            "character": "character",
            "outfit": "outfit",
        }
        staged_payloads: dict[str, dict[str, Any]] = {}
        changed_sources: set[tuple[str, str]] = set()
        for kind, (path, key) in paths.items():
            current_payload = _read_payload(path)
            staged_payload = json.loads(json.dumps(
                updates.get(path, current_payload)
            ))
            current_items = [
                item for item in current_payload.get(key, ())
                if isinstance(item, dict)
            ]
            staged_items = [
                item for item in staged_payload.get(key, ())
                if isinstance(item, dict)
            ]
            current_compatibility = {
                str(item.get("id") or ""): item
                for item in character_record_layered_compatibility_payloads(
                    kind, current_items, current_relationships,
                )
                if str(item.get("id") or "")
            }
            staged_compatibility = {
                str(item.get("id") or ""): item
                for item in character_record_layered_compatibility_payloads(
                    kind, staged_items, staged_relationships,
                )
                if str(item.get("id") or "")
            }
            for stable_id in set(current_compatibility) | set(staged_compatibility):
                before = current_compatibility.get(stable_id, {})
                after = staged_compatibility.get(stable_id, {})
                if any(
                    before.get(field) != after.get(field)
                    for field in projection_fields[kind]
                ) or stable_id not in current_compatibility or stable_id not in staged_compatibility:
                    changed_sources.add((endpoint_kinds[kind], stable_id))
            staged_payload[key] = list(staged_compatibility.values())
            staged_payloads[kind] = staged_payload

        compiler_source = tuple(
            relationship
            for relationship in staged_relationships
            if not (
                relationship.kind in canonical_projection_kinds
                and relationship.source_endpoint is not None
                and (
                    relationship.source_endpoint.kind,
                    relationship.source_endpoint.id,
                ) in changed_sources
            )
        )
        effective_tags = self._effective_tag_defaults(candidates)
        compilation = compile_default_character_projection_relationships(
            staged_payloads["series"],
            staged_payloads["character"],
            staged_payloads["outfit"],
            tag_labels={
                str(item.get("id") or ""): str(
                    item.get("display") or item.get("id") or ""
                )
                for item in effective_tags.tags
            },
            existing_relationships=compiler_source,
        )
        desired = {
            relationship.id: relationship for relationship in compiler_source
            if relationship.id not in compilation.managed_existing_ids
        }
        for relationship in compilation.relationships:
            previous = desired.get(relationship.id)
            if (
                previous is not None
                and (
                    previous.kind != relationship.kind
                    or previous.source_endpoint != relationship.source_endpoint
                )
            ):
                raise ValueError(
                    "Promoted Character projection collides with independently "
                    f"managed relationship {relationship.id}."
                )
            desired[relationship.id] = relationship
        issues = validate_relationships(desired.values())
        if issues:
            raise ValueError(" ".join(issue.message for issue in issues[:3]))
        retired = retire_shipped_character_projection_payloads(
            staged_payloads["series"],
            staged_payloads["character"],
            staged_payloads["outfit"],
            desired.values(),
        )
        for (kind, (path, _key)), payload in zip(paths.items(), retired):
            updates[path] = payload
        extras = {
            key: value for key, value in relationship_payload.items()
            if key not in {"schema_version", "relationships"}
        }
        updates[relationship_path] = {
            **extras,
            "schema_version": max(
                1, int(relationship_payload.get("schema_version", 1) or 1),
            ),
            "relationships": [
                relationship.to_dict()
                for relationship in sorted(desired.values(), key=lambda item: item.id)
            ],
        }
        return updates

    def inspect_promotion_recovery(self,backup: str|Path) -> dict[str,Any]:
        """Classify one explicitly selected receipt without repair or replay."""
        with RulePairAdmission(self.user.absolute()).admit():
            try:return _inspect_promotion(self.root,Path(backup))
            except (OSError,ValueError,TypeError,RuntimeError) as exc:
                raise PromotionRecoveryHold(Path(backup),'evidence_unavailable') from exc

    def _admit_promotion_recovery(self) -> None:
        backup_root=self.root/'backups'
        from .history_versions import _reject_reparse
        try:
            _reject_reparse(backup_root)
            if not backup_root.exists():return
            paths=[]
            for path in backup_root.glob('defaults_before_promotion_*'):
                paths.append(path)
                if len(paths)>256:raise ValueError('Promotion receipt limit requires review.')
            for backup in sorted(paths):
                state=_inspect_promotion(self.root,backup)
                if not state['terminal']:raise PromotionRecoveryHold(backup,state['state'])
        except PromotionRecoveryHold:raise
        except (OSError,ValueError,TypeError,RuntimeError) as exc:
            raise PromotionRecoveryHold(backup_root,'evidence_unavailable') from exc

    def apply(self,candidates: Iterable[PromotionCandidate]) -> PromotionReport:
        # Terminal state admission and publication use the same original lock.
        with RulePairAdmission(self.user.absolute()).admit():
            self._admit_promotion_recovery()
            return self._apply_admitted(candidates)

    def _apply_admitted(self,candidates: Iterable[PromotionCandidate]) -> PromotionReport:
        chosen=list(candidates); warnings=self.validate(chosen)
        if warnings: raise ValueError("Promotion validation found unresolved references:\n"+"\n".join(warnings))
        if not chosen: return PromotionReport({},"",warnings)
        updates=self._build_promotion_payloads(chosen)
        updates=self._publish_tag_alias_authority(updates,chosen)
        updates=self._publish_character_projection_authority(updates,chosen)
        local_update=self._build_local_enrichment(chosen)
        if local_update is not None:updates[self.user/'tags.json']=local_update
        stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
        backup=self.root/'backups'/f'defaults_before_promotion_{stamp}'
        before={path:_promotion_bytes(path) for path in updates}
        backup.mkdir(parents=True,exist_ok=False)
        for source,content in before.items():
            if content is None:continue
            target=backup/source.relative_to(self.root);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(content)
        receipt=backup/'recovery.json';receipt_pin=None
        recovery={'schema_version':2,'kind':'knowledge-promotion','status':'prepared',
            'manifest_before':_promotion_digest(_promotion_bytes(self.defaults/'promotion_manifest.json')),
            'expected_manifest':None,'files':[
                {'target':path.relative_to(self.root).as_posix(),'before_sha256':_promotion_digest(content),
                 'after_sha256':None,'after_verified':False}
                for path,content in sorted(before.items(),key=lambda item:str(item[0]).casefold())]}
        def persist():
            nonlocal receipt_pin
            if _promotion_digest(_promotion_bytes(receipt))!=receipt_pin:
                raise PromotionRecoveryHold(backup,'receipt_changed')
            try:_write_payload(receipt,recovery)
            except Exception:
                # An exception after the atomic write is not a retry instruction.
                if _promotion_json(_promotion_bytes(receipt))!=recovery:raise
            saved=_promotion_bytes(receipt)
            if _promotion_json(saved)!=recovery:raise PromotionRecoveryHold(backup,'receipt_unconfirmed')
            receipt_pin=_promotion_digest(saved)
        persist()
        try:
            for path,payload in sorted(updates.items(),key=lambda item:str(item[0]).casefold()):
                _write_payload(path,payload)
                if _read_payload(path)!=payload:raise RuntimeError(f'Promoted knowledge failed read-back verification: {path.name}')
                item=next(x for x in recovery['files'] if x['target']==path.relative_to(self.root).as_posix())
                item['after_sha256']=_promotion_digest(_promotion_bytes(path));item['after_verified']=True;persist()
        except BaseException:
            # Existing in-process participant rollback; no restart repair added.
            for path,content in before.items():
                if content is None:path.unlink(missing_ok=True)
                else:
                    temporary=path.with_suffix(path.suffix+'.restore');temporary.write_bytes(content);temporary.replace(path)
            recovery['status']='restored';persist();raise
        counts=dict(sorted({kind:sum(item.kind==kind for item in chosen) for kind in {item.kind for item in chosen}}.items()))
        manifest={'schema_version':2,'promoted_at':datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'candidate_ids':[item.id for item in chosen],'counts':counts,'backup':str(backup),
            'source_fingerprints':{x['target']:x['after_sha256'] for x in recovery['files']}}
        recovery['expected_manifest']=manifest;recovery['status']='participants_verified'
        try:
            persist()
            try:_write_payload(self.defaults/'promotion_manifest.json',manifest)
            except Exception:
                if _promotion_json(_promotion_bytes(self.defaults/'promotion_manifest.json'))!=manifest:raise
            state=_inspect_promotion(self.root,backup)
            if state['state']!='publication_verified' or state['receipt_sha256']!=receipt_pin:
                raise PromotionRecoveryHold(backup,state['state'])
            recovery['status']='complete';persist()
            state=_inspect_promotion(self.root,backup)
            if state['state']!='complete' or state['receipt_sha256']!=receipt_pin:
                raise PromotionRecoveryHold(backup,state['state'])
        except Exception as exc:
            try:state=_inspect_promotion(self.root,backup)['state']
            except Exception:state='evidence_unavailable'
            raise PromotionRecoveryHold(backup,state) from exc
        return PromotionReport(counts,str(backup),warnings)


    def _build_promotion_payloads(
        self,candidates: Iterable[PromotionCandidate],
    ) -> dict[Path,dict[str,Any]]:
        chosen=list(candidates); updates: dict[Path,dict[str,Any]]={}

        for kind in RECORD_SPECS:
            records=[item for item in chosen if item.kind==kind]
            if not records: continue
            _,key,target_name=RECORD_SPECS[kind]
            path=self.defaults/target_name
            payload=updates.setdefault(path,_read_payload(path))
            items=[item for item in payload.get(key,[]) if isinstance(item,dict)]
            for candidate in records:
                matches=_matching_record_indexes(kind,candidate.payload,items)
                if not matches:
                    items.append(candidate.payload); index=len(items)-1
                else:
                    index=matches[0]
                    items[index]=candidate.payload
            payload["schema_version"]=max(1,int(payload.get("schema_version",1) or 1))
            payload[key]=items

        category_lifecycle=next((item for item in chosen if item.kind=="category_lifecycle"),None)
        if category_lifecycle is not None:
            path=self.defaults/"categories.json"
            payload=updates.setdefault(path,_read_payload(path))
            disabled={str(value) for value in category_lifecycle.payload.get("disabled_default_ids",[])}
            payload["categories"]=[
                item for item in payload.get("categories",[])
                if isinstance(item,dict) and str(item.get("id") or "") not in disabled
            ]

        tag_lifecycle=next((item for item in chosen if item.kind=="tag_lifecycle"),None)
        if tag_lifecycle is not None:
            path=self.defaults/"promoted_tags.json"
            payload=updates.setdefault(path,_read_payload(path))
            payload["removed_tag_ids"]=list(tag_lifecycle.payload.get("removed_tag_ids",[]))
            payload["merged_tag_ids"]=dict(tag_lifecycle.payload.get("merged_tag_ids") or {})

        appearance=next((item for item in chosen if item.kind=="appearance_profile"),None)
        if appearance is not None:
            updates[self.defaults/"tag_appearance.json"]=json.loads(json.dumps(appearance.payload))

        for kind,path_name,key in (
            ("character_lifecycle","characters.json","characters"),
            ("outfit_lifecycle","outfits.json","outfits"),
        ):
            lifecycle=next((item for item in chosen if item.kind==kind),None)
            if lifecycle is None: continue
            path=self.defaults/path_name
            payload=updates.setdefault(path,_read_payload(path))
            removed={str(value) for value in lifecycle.payload.get("removed_ids",[])}
            payload[key]=[
                item for item in payload.get(key,[])
                if isinstance(item,dict) and str(item.get("id") or "") not in removed
            ]

        reconciliation=next((item for item in chosen if item.kind=="collection_reconciliation"),None)
        if reconciliation is not None:
            removed_characters={str(value) for value in reconciliation.payload.get("remove_character_ids",[])}
            removed_outfits={str(value) for value in reconciliation.payload.get("remove_outfit_ids",[])}
            upsert_outfits={
                str(record.get("id")):record
                for record in reconciliation.payload.get("upsert_outfits",[])
                if isinstance(record,dict) and str(record.get("id") or "")
            }
            for root in (self.defaults,self.user):
                character_path=root/"characters.json"
                character_payload=updates.setdefault(character_path,_read_payload(character_path))
                character_payload["characters"]=[
                    record for record in character_payload.get("characters",[])
                    if isinstance(record,dict) and str(record.get("id") or "") not in removed_characters
                ]
                outfit_path=root/"outfits.json"
                outfit_payload=updates.setdefault(outfit_path,_read_payload(outfit_path))
                outfits=[
                    record for record in outfit_payload.get("outfits",[])
                    if isinstance(record,dict)
                    and str(record.get("id") or "") not in removed_outfits|set(upsert_outfits)
                ]
                outfits.extend(json.loads(json.dumps(list(upsert_outfits.values()))))
                outfit_payload["outfits"]=outfits

        automation=[item for item in chosen if item.kind.startswith("automation_")]
        if automation:
            path=self.defaults/"automation_rules.json"
            payload=updates.setdefault(path,_read_payload(path))
            for candidate in automation:
                if candidate.kind=="automation_variable":
                    payload.setdefault("variables",{})[candidate.payload["name"]]=candidate.payload["values"]
                else:
                    kind=candidate.payload["rule_kind"]
                    record=candidate.payload["record"]
                    rules=payload.setdefault(kind,[])
                    if rule_key(kind,record) not in {rule_key(kind,item) for item in rules}:
                        rules.append(record)
        return updates

    def _build_local_enrichment(
        self,candidates: Iterable[PromotionCandidate],
    ) -> dict[str,Any]|None:
        tag_candidates=[item for item in candidates if item.kind=="tag"]
        if not tag_candidates: return None
        path=self.user/"tags.json"; payload=_read_payload(path)
        records=[item for item in payload.get("tags",[]) if isinstance(item,dict)]
        changed=False
        for candidate in tag_candidates:
            matches=_matching_record_indexes("tag",candidate.payload,records)
            if not matches:continue
            record=records[matches[0]]
            for key in ("category","concept_id","properties"):
                value=candidate.payload.get(key)
                if value is not None and record.get(key)!=value:
                    record[key]=json.loads(json.dumps(value)); changed=True
        if not changed: return None
        payload["tags"]=records
        return payload

    def distribution_findings(self) -> list[str]:
        candidates=self.candidates()
        findings=[]
        if candidates:
            counts={
                kind:sum(item.kind==kind for item in candidates)
                for kind in sorted({item.kind for item in candidates})
            }
            findings.append(
                "Private-development System Knowledge still differs from shipped defaults: "
                +", ".join(f"{kind.replace('_',' ')}={count:,}" for kind,count in counts.items())
                +". Review promotion or record explicit exclusions before distribution."
            )
        validation=self.validate(())
        if validation:
            preview="; ".join(validation[:20])
            if len(validation)>20:
                preview+=f"; and {len(validation)-20:,} more"
            findings.append("Reviewed shipped System Knowledge is not load-safe: "+preview)
        return findings
