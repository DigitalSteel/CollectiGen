#!/usr/bin/env python3
"""Compile reviewed Tag meaning and Category decisions into shipped defaults."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.reviewed_tag_semantics import (
    compile_reviewed_tag_semantic_defaults,
    load_reviewed_tag_semantic_audits,
)
from core.default_tag_relationships import compile_default_tag_relationships
from core.default_sync import resolve_effective_tag_defaults
from core.knowledge_relationships import KnowledgeRelationship
from core.tag_collection import normalize_tag
from core.tag_semantic_relationships import retire_tag_semantic_projection_payload
from core.tag_alias_relationships import (
    load_tag_alias_source,
    retire_shipped_tag_alias_projection_payload,
    tag_alias_source_payload_from_mapping,
    tag_alias_source_updates_from_payloads,
)
from core.reusable_modifier_projection import (
    retire_shipped_reusable_modifier_projection_payload,
)
from core.scoped_constraint_projection import (
    retire_shipped_scoped_constraint_projection_payload,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _atomic_bytes(path: Path, payload: bytes) -> None:
    temporary = path.with_suffix(path.suffix + ".restore.tmp")
    temporary.write_bytes(payload)
    os.replace(temporary, path)


def _atomic_json(path: Path, payload: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def _validate_research_source(audit_dir: Path, wiki_path: Path) -> tuple[int, int]:
    audits = load_reviewed_tag_semantic_audits(audit_dir)
    pinned_audits = [
        audit
        for audit in audits
        if any(
            not decision.get("research_basis")
            for decision in audit.get("decisions", ())
        )
    ]
    expected_hashes = {
        str(audit.get("research_source", {}).get("sha256") or "").casefold()
        for audit in pinned_audits
    }
    actual_hash = sha256(wiki_path.read_bytes()).hexdigest()
    if expected_hashes != {actual_hash}:
        raise RuntimeError(
            f"Research source hash {actual_hash} does not match the reviewed audit source."
        )
    required = {
        normalize_tag(str(decision.get("tag") or ""))
        for audit in audits
        for decision in audit.get("decisions", ())
        if not decision.get("research_basis")
    }
    ranked = {
        normalize_tag(str(value))
        for audit in pinned_audits
        for value in audit.get("selection", {}).get("ranked_tags", ())
    }
    found: dict[str, int] = {}
    with wiki_path.open(encoding="utf-8") as handle:
        for line in handle:
            item = json.loads(line)
            title = normalize_tag(str(item.get("title") or ""))
            if title not in required:
                continue
            if item.get("is_deleted") or not str(item.get("body") or "").strip():
                raise RuntimeError(f"Reviewed research page {title!r} is deleted or empty.")
            found[title] = int(item.get("post_count") or 0)
    missing = sorted(required - set(found))
    if missing:
        raise RuntimeError(
            "Reviewed research source is missing exact Tag pages: "
            + ", ".join(missing[:10])
        )
    ranked_counts = [found[value] for value in ranked]
    if ranked and any(value <= 0 for value in ranked_counts):
        raise RuntimeError("The ranked semantic-audit cohort contains a zero-observation Tag.")
    return len(found), len(ranked)


def _save_verified(updates: dict[Path, dict]) -> Path:
    originals = {
        path: path.read_bytes() if path.exists() else None
        for path in updates
    }
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = ROOT / "logs" / "tag-semantic-build-backups" / f"{stamp}_{uuid4().hex[:8]}"
    backup.mkdir(parents=True, exist_ok=False)
    files = []
    for index, path in enumerate(sorted(updates, key=lambda item: str(item).casefold())):
        backup_name = f"{index}_{path.name}"
        if originals[path] is not None:
            shutil.copy2(path, backup / backup_name)
        files.append(
            {
                "target": str(path.resolve()),
                "backup": backup_name,
                "existed": originals[path] is not None,
            }
        )
    manifest_path = backup / "recovery.json"
    manifest = {
        "status": "pending",
        "created_at": _utc_now(),
        "files": files,
    }
    _atomic_json(manifest_path, manifest)
    try:
        for path, payload in sorted(
            updates.items(), key=lambda item: str(item[0]).casefold()
        ):
            _atomic_json(path, payload)
            reloaded = json.loads(path.read_text(encoding="utf-8"))
            if reloaded != payload:
                raise RuntimeError(
                    f"Compiled reviewed Tag authority failed read-back verification: {path.name}"
                )
        manifest["status"] = "complete"
        _atomic_json(manifest_path, manifest)
    except BaseException:
        for path, original in originals.items():
            if original is None:
                path.unlink(missing_ok=True)
            else:
                _atomic_bytes(path, original)
        manifest["status"] = "restored"
        _atomic_json(manifest_path, manifest)
        raise
    return manifest_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Check or apply reviewed Meaning & Usage notes and semantic Categories "
            "to the promoted shipped Tag layer."
        )
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Fail when reviewed defaults drift.")
    mode.add_argument("--apply", action="store_true", help="Write and verify reviewed defaults.")
    parser.add_argument(
        "--wiki",
        type=Path,
        help="Optionally verify exact reviewed pages against the licensed wiki export.",
    )
    options = parser.parse_args()

    defaults = ROOT / "data" / "defaults"
    audit_dir = ROOT / "tools" / "tag-semantic-audits"
    identity_resolution_path = (
        ROOT / "tools" / "tag-identity-reviews" / "km04_identity_reconciliation_001.json"
    )
    foundation_target = defaults / "foundation_tags.json"
    community_target = defaults / "community_tags.json"
    target = defaults / "promoted_tags.json"
    relationship_target = defaults / "relationships.json"
    alias_source_target = defaults / "tag_aliases.json"
    if options.wiki:
        pages, ranked = _validate_research_source(audit_dir, options.wiki)
        print(f"Verified {pages:,} exact research pages, including {ranked:,} ranked Tags.")

    compilation = compile_reviewed_tag_semantic_defaults(
        defaults,
        audit_dir,
        identity_resolution_path=identity_resolution_path,
    )
    validation_relationship_compilation = compile_default_tag_relationships(
        defaults,
        audit_dir,
        identity_resolution_path,
        promoted_payload=compilation.payload,
    )
    validation_relationships = tuple(
        KnowledgeRelationship.from_dict(item)
        for item in validation_relationship_compilation.payload.get(
            "relationships", ()
        )
        if isinstance(item, dict)
    )
    layer_payloads = {
        foundation_target: retire_shipped_scoped_constraint_projection_payload(
            retire_shipped_reusable_modifier_projection_payload(
                retire_tag_semantic_projection_payload(
                    json.loads(foundation_target.read_text(encoding="utf-8")),
                    validation_relationships,
                    retire_all_semantic_fields=True,
                ),
            ),
        ),
        community_target: retire_shipped_scoped_constraint_projection_payload(
            retire_shipped_reusable_modifier_projection_payload(
                retire_tag_semantic_projection_payload(
                    json.loads(community_target.read_text(encoding="utf-8")),
                    validation_relationships,
                    retire_all_semantic_fields=True,
                ),
            ),
        ),
        target: retire_shipped_scoped_constraint_projection_payload(
            retire_shipped_reusable_modifier_projection_payload(
                retire_tag_semantic_projection_payload(
                    compilation.payload, validation_relationships,
                    retire_all_semantic_fields=True,
                ),
            ),
        ),
    }
    relationship_compilation = compile_default_tag_relationships(
        defaults,
        audit_dir,
        identity_resolution_path,
        foundation_payload=layer_payloads[foundation_target],
        community_payload=layer_payloads[community_target],
        promoted_payload=layer_payloads[target],
    )
    aliases_by_tag=load_tag_alias_source(alias_source_target)
    staged_aliases=resolve_effective_tag_defaults(
        (
            (
                item for item in layer_payloads[path].get("tags",())
                if isinstance(item,dict)
            )
            for path in (foundation_target,community_target,target)
        )
    )
    for tag_id,values in tag_alias_source_updates_from_payloads(
        layer_payloads[path]
        for path in (foundation_target,community_target,target)
    ).items():
        tag_id=staged_aliases.id_remap.get(tag_id,tag_id)
        if values:
            aliases_by_tag[tag_id]=values
        else:
            aliases_by_tag.pop(tag_id,None)
    alias_source_payload=tag_alias_source_payload_from_mapping(aliases_by_tag)
    layer_payloads={
        path:retire_shipped_tag_alias_projection_payload(payload)
        for path,payload in layer_payloads.items()
    }
    current_layers = {
        path: json.loads(path.read_text(encoding="utf-8"))
        for path in layer_payloads
    }
    current_relationships = json.loads(
        relationship_target.read_text(encoding="utf-8")
    )
    current_alias_source=json.loads(alias_source_target.read_text(encoding="utf-8"))
    drifted_layers=tuple(
        path.name
        for path,payload in layer_payloads.items()
        if current_layers[path]!=payload
    )
    drifted_components=(
        *drifted_layers,
        *(
            (relationship_target.name,)
            if current_relationships!=relationship_compilation.payload else ()
        ),
        *(
            (alias_source_target.name,)
            if current_alias_source!=alias_source_payload else ()
        ),
    )
    changed=bool(drifted_components)
    summary = (
        f"{compilation.decision_count:,} reviewed Tag decisions across "
        f"{len(compilation.cohort_ids):,} cohort(s), with "
        f"{compilation.addition_count:,} reviewed missing-Tag addition(s), "
        f"{compilation.hold_count:,} explicit hold(s), "
        f"{compilation.identity_review_count:,} identity review(s), and "
        f"{compilation.merge_candidate_count:,} merge candidate(s), with "
        f"{compilation.approved_merge_count:,} approved merge(s) and "
        f"{compilation.retirement_count:,} approved retirement(s) applied"
    )
    if options.check:
        if changed:
            print(
                f"Reviewed Tag semantic default drift found in "
                f"{', '.join(drifted_components)}: expected {summary}."
            )
            if alias_source_target.name in drifted_components:
                current_aliases=load_tag_alias_source(alias_source_target)
                expected_aliases={
                    str(item["tag_id"]):tuple(str(value) for value in item["aliases"])
                    for item in alias_source_payload["tags"]
                }
                differing=sorted(
                    tag_id
                    for tag_id in set(current_aliases)|set(expected_aliases)
                    if current_aliases.get(tag_id)!=expected_aliases.get(tag_id)
                )
                print(
                    f"Other Name source differs for {len(differing):,} Tag(s): "
                    +", ".join(differing[:10])
                )
            return 1
        print(f"Reviewed Tag semantic defaults are current: {summary}.")
        return 0

    if not changed:
        print(f"Reviewed Tag semantic defaults already current: {summary}.")
        return 0
    manifest = _save_verified({
        **layer_payloads,
        alias_source_target:alias_source_payload,
        relationship_target: relationship_compilation.payload,
    })
    print(
        f"Saved and verified {summary}; changed {compilation.note_change_count:,} notes "
        f"and {compilation.category_change_count:,} Categories, with "
        f"{relationship_compilation.identity_merge_alias_count:,} merged-name "
        f"compatibility aliases. Recovery manifest: {manifest}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
