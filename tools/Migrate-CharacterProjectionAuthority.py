#!/usr/bin/env python3
"""Relocate shipped Character compatibility fields to canonical relationships."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.character_projection_storage import (
    retire_shipped_character_projection_payloads,
)
from core.default_tag_relationships import compile_default_tag_relationships
from core.knowledge_relationships import KnowledgeRelationship


def _read(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain one JSON object.")
    return value


def _atomic_json(path: Path, payload: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _atomic_bytes(path: Path, payload: bytes) -> None:
    temporary = path.with_suffix(path.suffix + ".restore.tmp")
    temporary.write_bytes(payload)
    temporary.replace(path)


def _save_verified(changes: dict[Path, dict]) -> Path:
    originals = {
        path: path.read_bytes() if path.exists() else None for path in changes
    }
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = (
        ROOT
        / "logs"
        / "character-projection-migration-backups"
        / f"{stamp}_{uuid4().hex[:8]}"
    )
    backup.mkdir(parents=True, exist_ok=False)
    files = []
    for index, path in enumerate(changes):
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
        "schema_version": 1,
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files": files,
    }
    _atomic_json(manifest_path, manifest)
    try:
        for path, payload in changes.items():
            _atomic_json(path, payload)
        for path, expected in changes.items():
            if _read(path) != expected:
                raise RuntimeError(
                    f"Character projection migration failed read-back for {path}."
                )
        manifest["status"] = "complete"
        _atomic_json(manifest_path, manifest)
    except BaseException:
        for path, original in originals.items():
            if original is None:
                if path.exists():
                    path.unlink()
            else:
                _atomic_bytes(path, original)
        manifest["status"] = "restored"
        _atomic_json(manifest_path, manifest)
        raise
    return manifest_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Check or relocate shipped Character Knowledge compatibility fields "
            "to canonical Entity Tag, Character Source, Associated Character, "
            "and Version Of relationships."
        )
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Fail when defaults drift.")
    mode.add_argument("--apply", action="store_true", help="Write and verify defaults.")
    options = parser.parse_args()

    defaults = ROOT / "data" / "defaults"
    series_path = defaults / "series.json"
    characters_path = defaults / "characters.json"
    outfits_path = defaults / "outfits.json"
    relationship_path = defaults / "relationships.json"
    source_payloads = (
        _read(series_path),
        _read(characters_path),
        _read(outfits_path),
    )
    compilation = compile_default_tag_relationships(
        defaults,
        ROOT / "tools" / "tag-semantic-audits",
        ROOT
        / "tools"
        / "tag-identity-reviews"
        / "km04_identity_reconciliation_001.json",
        series_payload=source_payloads[0],
        characters_payload=source_payloads[1],
        outfits_payload=source_payloads[2],
    )
    relationships = tuple(
        KnowledgeRelationship.from_dict(item)
        for item in compilation.payload.get("relationships", ())
        if isinstance(item, dict)
    )
    retired = retire_shipped_character_projection_payloads(
        *source_payloads, relationships,
    )
    changes = {
        series_path: retired[0],
        characters_path: retired[1],
        outfits_path: retired[2],
        relationship_path: compilation.payload,
    }
    current = {path: _read(path) for path in changes}
    changed = any(current[path] != payload for path, payload in changes.items())
    summary = (
        f"{compilation.entity_tag_count:,} Entity Tags, "
        f"{compilation.character_source_count:,} Character Sources, "
        f"{compilation.associated_character_count:,} Associated Characters, and "
        f"{compilation.version_of_count:,} Versions Of"
    )
    if options.check:
        if changed:
            print(f"Shipped Character projection drift found: expected {summary}.")
            return 1
        print(f"Shipped Character projection authority is current: {summary}.")
        return 0
    if not changed:
        print(f"Shipped Character projection authority already current: {summary}.")
        return 0
    manifest = _save_verified(changes)
    print(
        f"Saved and verified {summary}; projection-free record schemas are "
        f"series v{retired[0]['schema_version']}, characters "
        f"v{retired[1]['schema_version']}, and outfits "
        f"v{retired[2]['schema_version']}. Recovery manifest: {manifest}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
