from __future__ import annotations

import argparse
import ast
import json
from collections import Counter
from pathlib import Path, PurePosixPath
import sys
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import knowledge_relationships as relationship_kinds  # noqa: E402
from core.knowledge_pack import (  # noqa: E402
    PORTABLE_RELATIONSHIP_KINDS,
    SCHEMA_5_RELATIONSHIP_KINDS,
)


MATRIX_PATH = ROOT / "tools" / "relationship-authority-matrix.json"
DEFAULT_RELATIONSHIPS_PATH = ROOT / "data" / "defaults" / "relationships.json"
ROLE_FIELDS = (
    "writers",
    "readers",
    "editors",
    "imports",
    "merge_remove",
    "automation",
    "projections",
    "compatibility_adapters",
    "registry_validation",
)
REQUIRED_NONEMPTY_ROLES = (
    "writers",
    "readers",
    "editors",
    "imports",
    "merge_remove",
    "automation",
    "registry_validation",
)
PROJECTION_STATES = {
    "retired_explicit_adapter",
    "canonical_only_no_projection",
}


class AuthorityMatrixError(RuntimeError):
    pass


def _repository_path(value: str) -> str:
    path = PurePosixPath(str(value).replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise AuthorityMatrixError(
            f"Authority matrix path is not repository-relative: {value!r}."
        )
    return path.as_posix()


def _expand_paths(
    values: Iterable[str],
    groups: dict[str, tuple[str, ...]],
) -> tuple[str, ...]:
    expanded: list[str] = []
    for raw in values:
        value = str(raw)
        if value.startswith("@"):
            name = value[1:]
            if name not in groups:
                raise AuthorityMatrixError(
                    f"Authority matrix references unknown shared path group {value!r}."
                )
            expanded.extend(groups[name])
        else:
            expanded.append(_repository_path(value))
    return tuple(dict.fromkeys(expanded))


def _runtime_constant_references(
    root: Path,
    constants: Iterable[str],
) -> dict[str, set[str]]:
    wanted = set(constants)
    references = {constant: set() for constant in wanted}
    for directory in (root / "core", root / "qt_app"):
        for path in sorted(directory.rglob("*.py")):
            relative = path.relative_to(root).as_posix()
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=relative)
            except (OSError, SyntaxError, UnicodeDecodeError) as exc:
                raise AuthorityMatrixError(
                    f"Could not inspect relationship reference source {relative}: {exc}"
                ) from exc
            names = {
                node.id
                for node in ast.walk(tree)
                if isinstance(node, ast.Name) and node.id in wanted
            }
            for constant in names:
                references[constant].add(relative)
    return references


def audit(
    root: Path = ROOT,
    *,
    matrix_path: Path | None = None,
    default_relationships_path: Path | None = None,
) -> dict[str, Any]:
    root = Path(root).resolve()
    matrix_path = Path(matrix_path or root / "tools" / MATRIX_PATH.name)
    default_relationships_path = Path(
        default_relationships_path
        or root / "data" / "defaults" / DEFAULT_RELATIONSHIPS_PATH.name
    )
    payload = json.loads(matrix_path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != 1:
        raise AuthorityMatrixError("Unsupported relationship authority matrix schema.")

    raw_private_paths = payload.get("private_source_paths")
    if not isinstance(raw_private_paths, list):
        raise AuthorityMatrixError(
            "Authority matrix private_source_paths must be a list."
        )
    private_source_paths = tuple(
        _repository_path(value) for value in raw_private_paths
    )
    if len(set(private_source_paths)) != len(private_source_paths):
        raise AuthorityMatrixError(
            "Authority matrix private_source_paths must not contain duplicates."
        )
    public_source = (root / "public-source.json").is_file()

    raw_groups = payload.get("shared_path_groups")
    if not isinstance(raw_groups, dict):
        raise AuthorityMatrixError("Authority matrix shared_path_groups must be an object.")
    groups: dict[str, tuple[str, ...]] = {}
    for name, values in raw_groups.items():
        if not isinstance(values, list) or not values:
            raise AuthorityMatrixError(
                f"Shared path group {name!r} must contain at least one path."
            )
        groups[str(name)] = tuple(_repository_path(value) for value in values)

    raw_rows = payload.get("relationships")
    if not isinstance(raw_rows, list):
        raise AuthorityMatrixError("Authority matrix relationships must be a list.")
    rows: dict[str, dict[str, Any]] = {}
    constants: dict[str, str] = {}
    expanded_roles: dict[str, dict[str, tuple[str, ...]]] = {}
    for raw in raw_rows:
        if not isinstance(raw, dict):
            raise AuthorityMatrixError("Every authority matrix row must be an object.")
        kind = str(raw.get("kind") or "")
        constant = str(raw.get("constant") or "")
        if not kind or kind in rows:
            raise AuthorityMatrixError(
                f"Authority matrix relationship kind is missing or duplicated: {kind!r}."
            )
        if not constant or constant in constants:
            raise AuthorityMatrixError(
                f"Authority matrix constant is missing or duplicated: {constant!r}."
            )
        if not hasattr(relationship_kinds, constant):
            raise AuthorityMatrixError(
                f"Authority matrix references unknown relationship constant {constant!r}."
            )
        if getattr(relationship_kinds, constant) != kind:
            raise AuthorityMatrixError(
                f"Relationship constant {constant!r} does not resolve to {kind!r}."
            )
        state = str(raw.get("projection_state") or "")
        if state not in PROJECTION_STATES:
            raise AuthorityMatrixError(
                f"Relationship {kind!r} has invalid projection state {state!r}."
            )
        if not str(raw.get("writer_state") or ""):
            raise AuthorityMatrixError(f"Relationship {kind!r} has no writer decision.")
        if not str(raw.get("automation_state") or ""):
            raise AuthorityMatrixError(f"Relationship {kind!r} has no Automation decision.")

        role_values: dict[str, tuple[str, ...]] = {}
        for field in ROLE_FIELDS:
            values = raw.get(field)
            if not isinstance(values, list):
                raise AuthorityMatrixError(
                    f"Relationship {kind!r} field {field!r} must be a list."
                )
            role_values[field] = _expand_paths(values, groups)
        for field in REQUIRED_NONEMPTY_ROLES:
            if not role_values[field]:
                raise AuthorityMatrixError(
                    f"Relationship {kind!r} needs at least one {field.replace('_', ' ')} path."
                )
        if state == "retired_explicit_adapter" and not role_values[
            "compatibility_adapters"
        ]:
            raise AuthorityMatrixError(
                f"Relationship {kind!r} requires an explicit compatibility adapter."
            )
        if state == "canonical_only_no_projection" and role_values["projections"]:
            raise AuthorityMatrixError(
                f"Canonical-only relationship {kind!r} cannot declare a projection."
            )
        for values in role_values.values():
            for relative in values:
                if not (root / relative).is_file():
                    if public_source and relative in private_source_paths:
                        continue
                    raise AuthorityMatrixError(
                        f"Relationship {kind!r} references missing source {relative!r}."
                    )
        rows[kind] = raw
        constants[constant] = kind
        expanded_roles[kind] = role_values

    declared_private_paths = set(private_source_paths)
    used_private_paths = {
        path
        for roles in expanded_roles.values()
        for values in roles.values()
        for path in values
        if path in declared_private_paths
    }
    if used_private_paths != declared_private_paths:
        raise AuthorityMatrixError(
            "Authority matrix private-source declarations are stale; "
            f"unused={sorted(declared_private_paths - used_private_paths)}."
        )
    if public_source:
        leaked_private_paths = sorted(
            path for path in private_source_paths if (root / path).is_file()
        )
        if leaked_private_paths:
            raise AuthorityMatrixError(
                "Public source contains private relationship writers: "
                + ", ".join(leaked_private_paths)
            )

    current = set(relationship_kinds.CURRENT_RELATIONSHIP_KINDS)
    if set(rows) != current:
        missing = sorted(current - set(rows))
        extra = sorted(set(rows) - current)
        raise AuthorityMatrixError(
            "Authority matrix kinds do not match the current registry; "
            f"missing={missing}, extra={extra}."
        )
    if set(PORTABLE_RELATIONSHIP_KINDS) != current:
        raise AuthorityMatrixError(
            "Current Knowledge Packs do not carry every current relationship kind."
        )
    if not set(SCHEMA_5_RELATIONSHIP_KINDS).issubset(current):
        raise AuthorityMatrixError(
            "Legacy Knowledge Pack relationship kinds are outside the current registry."
        )

    explicit = {
        kind
        for kind, raw in rows.items()
        if raw["projection_state"] == "retired_explicit_adapter"
    }
    canonical_only = set(rows) - explicit
    if explicit != set(relationship_kinds.EXPLICIT_COMPATIBILITY_ADAPTER_KINDS):
        raise AuthorityMatrixError(
            "Explicit adapter decisions do not match the current compatibility registry."
        )
    if canonical_only != set(relationship_kinds.CANONICAL_ONLY_RELATIONSHIP_KINDS):
        raise AuthorityMatrixError(
            "Canonical-only decisions do not match the current compatibility registry."
        )

    references = _runtime_constant_references(root, constants)
    unowned: dict[str, list[str]] = {}
    for constant, kind in constants.items():
        owned = {
            path
            for values in expanded_roles[kind].values()
            for path in values
        }
        missing = sorted(references[constant] - owned)
        if missing:
            unowned[kind] = missing
    if unowned:
        detail = "; ".join(
            f"{kind}: {', '.join(paths)}" for kind, paths in sorted(unowned.items())
        )
        raise AuthorityMatrixError(
            f"Relationship constants have unowned runtime references: {detail}."
        )

    default_payload = json.loads(default_relationships_path.read_text(encoding="utf-8"))
    default_kinds = Counter(
        str(item.get("kind") or "")
        for item in default_payload.get("relationships", ())
        if isinstance(item, dict)
    )
    unknown_defaults = sorted(set(default_kinds) - current)
    if unknown_defaults:
        raise AuthorityMatrixError(
            f"Shipped relationships use unreviewed future kinds: {unknown_defaults}."
        )

    return {
        "schema_version": 1,
        "source_profile": "public" if public_source else "maintainer",
        "private_paths_omitted": sum(
            not (root / path).is_file() for path in private_source_paths
        ),
        "relationship_kinds": len(rows),
        "explicit_adapter_kinds": len(explicit),
        "canonical_only_kinds": len(canonical_only),
        "runtime_kind_file_references": sum(
            len(values) for values in references.values()
        ),
        "shipped_relationships": sum(default_kinds.values()),
        "shipped_counts_by_kind": dict(sorted(default_kinds.items())),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate the deterministic KM-04 relationship authority matrix."
    )
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--matrix", type=Path)
    parser.add_argument("--defaults", type=Path)
    args = parser.parse_args()
    try:
        report = audit(
            args.root,
            matrix_path=args.matrix,
            default_relationships_path=args.defaults,
        )
    except (AuthorityMatrixError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"Relationship authority audit failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
