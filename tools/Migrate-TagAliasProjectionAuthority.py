from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4


ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))

from core.default_sync import resolve_effective_tag_defaults  # noqa: E402
from core.relationship_store import RelationshipStore  # noqa: E402
from core.tag_alias_relationships import (  # noqa: E402
    DEFAULT_ALIAS_COMPILER,
    SHIPPED_TAG_ALIAS_SCHEMA_VERSION,
    build_default_tag_alias_relationships,
    load_tag_alias_source,
    retire_shipped_tag_alias_projection_payload,
    tag_alias_source_payload,
)
from core.tag_database import TagDatabase,TagRecord  # noqa: E402
from core.tag_collection import normalize_tag  # noqa: E402


TAG_LAYERS=("foundation_tags.json","community_tags.json","promoted_tags.json")


def _read(path: Path) -> dict:
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict):
        raise ValueError(f"{path} must contain one JSON object.")
    return value


def _write(path: Path,payload: dict) -> None:
    temporary=path.with_suffix(path.suffix+".tmp")
    temporary.write_text(
        json.dumps(payload,indent=2,ensure_ascii=False)+"\n",encoding="utf-8",
    )
    os.replace(temporary,path)


def _source_from_layers(payloads: tuple[dict,...]) -> dict:
    source=resolve_effective_tag_defaults(
        tuple(
            item for item in payload.get("tags",()) if isinstance(item,dict)
        )
        for payload in payloads
    )
    records=(TagRecord.from_dict(item) for item in source.tags)
    return tag_alias_source_payload(records)


def _validate(defaults: Path,payloads: tuple[dict,...],source_payload: dict) -> tuple[int,int]:
    for name,payload in zip(TAG_LAYERS,payloads):
        if int(payload.get("schema_version",1) or 1)<SHIPPED_TAG_ALIAS_SCHEMA_VERSION:
            raise ValueError(f"{name} has not retired shipped alias projections.")
        if any(
            isinstance(item,dict)
            and any(
                normalize_tag(value)!=normalize_tag(item.get("display") or item.get("id") or "")
                for value in item.get("aliases",())
            )
            for item in payload.get("tags",())
        ):
            raise ValueError(f"{name} still contains a shipped alias projection.")
    aliases=load_tag_alias_source(defaults/"tag_aliases.json")
    if source_payload!=_read(defaults/"tag_aliases.json"):
        raise ValueError("Reviewed shipped Other Name source failed read-back.")
    promoted=payloads[-1]
    effective=resolve_effective_tag_defaults(
        (
            (item for item in payload.get("tags",()) if isinstance(item,dict))
            for payload in payloads
        ),
        removed_tag_ids=promoted.get("removed_tag_ids",()),
        merged_tag_ids=dict(promoted.get("merged_tag_ids") or {}),
    )
    with TemporaryDirectory(prefix="collectigen-alias-retirement-") as folder:
        tag_path=Path(folder)/"tags.json"
        tag_path.write_text(json.dumps({
            "schema_version":TagDatabase.SCHEMA_VERSION,
            "tags":list(effective.tags),"merge_rules":[],
        }),encoding="utf-8")
        tags=TagDatabase(tag_path)
        expected=build_default_tag_alias_relationships(
            tags,{tag_id:values for tag_id,values in aliases.items() if tag_id in tags.tags},
        )
    stored=tuple(
        item for item in RelationshipStore(defaults/"relationships.json").relationships.values()
        if dict(item.details).get("default_compiler")==DEFAULT_ALIAS_COMPILER
    )
    if {item.id:item for item in stored}!={item.id:item for item in expected}:
        raise ValueError("Canonical shipped Other Names differ from compiler authority.")
    return len(source_payload.get("tags",())),sum(
        len(item.get("aliases",()))
        for item in source_payload.get("tags",()) if isinstance(item,dict)
    )


def main() -> int:
    parser=argparse.ArgumentParser(
        description="Retire shipped Tag aliases into reviewed canonical authority.",
    )
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--apply",action="store_true")
    options=parser.parse_args()
    defaults=ROOT/"data"/"defaults"
    paths=tuple(defaults/name for name in TAG_LAYERS)
    payloads=tuple(_read(path) for path in paths)
    source_path=defaults/"tag_aliases.json"
    if options.check:
        if not source_path.exists():
            raise ValueError("Reviewed shipped Other Name source is missing.")
        source_payload=_read(source_path)
        count,aliases=_validate(defaults,payloads,source_payload)
        print(f"Shipped alias projections are retired: {aliases:,} aliases across {count:,} Tags.")
        return 0

    source_payload=(
        _read(source_path) if source_path.exists() else _source_from_layers(payloads)
    )
    aliases_by_tag={
        str(item.get("tag_id") or ""):list(item.get("aliases",()))
        for item in source_payload.get("tags",()) if isinstance(item,dict)
    }
    rehydrated=[]
    for payload in payloads:
        candidate=json.loads(json.dumps(payload))
        for item in candidate.get("tags",()):
            if not isinstance(item,dict):
                continue
            aliases=aliases_by_tag.get(str(item.get("id") or ""))
            if aliases is not None:
                item["aliases"]=list(aliases)
        rehydrated.append(candidate)
    retired=tuple(
        retire_shipped_tag_alias_projection_payload(payload) for payload in rehydrated
    )
    updates={source_path:source_payload,**dict(zip(paths,retired))}
    stamp=datetime.now().strftime("%Y%m%d_%H%M%S")
    backup=ROOT/"logs"/"tag-alias-projection-backups"/f"{stamp}_{uuid4().hex[:8]}"
    backup.mkdir(parents=True,exist_ok=False)
    before={path:(path.read_bytes() if path.exists() else None) for path in updates}
    manifest={
        "schema_version":1,"status":"pending",
        "created_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files":[],
    }
    for index,(path,content) in enumerate(before.items()):
        name=f"{index}_{path.name}"
        if content is not None:
            (backup/name).write_bytes(content)
        manifest["files"].append({
            "target":str(path.resolve()),"backup":name,"existed":content is not None,
        })
    _write(backup/"recovery.json",manifest)
    try:
        for path,payload in updates.items():
            _write(path,payload)
        _validate(defaults,tuple(_read(path) for path in paths),source_payload)
    except BaseException:
        for entry in manifest["files"]:
            target=Path(entry["target"]); saved=backup/entry["backup"]
            if entry["existed"]:
                shutil.copy2(saved,target)
            elif target.exists():
                target.unlink()
        manifest["status"]="restored"; _write(backup/"recovery.json",manifest)
        raise
    manifest["status"]="complete"; _write(backup/"recovery.json",manifest)
    count,aliases=_validate(defaults,tuple(_read(path) for path in paths),source_payload)
    print(
        f"Retired {aliases:,} shipped aliases across {count:,} Tags. "
        f"Recovery manifest: {backup/'recovery.json'}"
    )
    return 0


if __name__=="__main__":
    raise SystemExit(main())
