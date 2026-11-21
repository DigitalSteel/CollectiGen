from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from tools.documentation_archival import (
        DocumentationArchiveError,
        apply_archive_plan,
        build_archive_plan,
        rollback_archive_plan,
    )
except ModuleNotFoundError:
    from documentation_archival import (  # type: ignore[no-redef]
        DocumentationArchiveError,
        apply_archive_plan,
        build_archive_plan,
        rollback_archive_plan,
    )


ROOT = Path(__file__).resolve().parents[1]


def _load_json(path: Path) -> dict[str, object]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise DocumentationArchiveError(f"JSON input must be an object: {path}")
    return raw


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Build a deterministic documentation archive plan without repository "
            "writes, apply a frozen plan transactionally, or roll it back exactly."
        )
    )
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--manifest", type=Path)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--dry-run", type=Path, metavar="REQUEST_JSON")
    modes.add_argument("--apply", type=Path, metavar="PLAN_JSON")
    modes.add_argument("--rollback", type=Path, metavar="PLAN_JSON")
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional plan/report output. Dry-run otherwise prints the plan to stdout.",
    )
    return parser


def _emit(payload: dict[str, object], output: Path | None) -> None:
    rendered = json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if output is None:
        sys.stdout.write(rendered)
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(rendered, encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    args = _parser().parse_args(argv)
    root = args.root.resolve()
    manifest = args.manifest
    if manifest is not None and not manifest.is_absolute():
        manifest = root / manifest
    try:
        if args.dry_run is not None:
            request = _load_json(args.dry_run)
            result = build_archive_plan(root, request, manifest_path=manifest)
        elif args.apply is not None:
            result = apply_archive_plan(root, _load_json(args.apply))
        else:
            result = rollback_archive_plan(root, _load_json(args.rollback))
        _emit(result, args.output)
    except (OSError, UnicodeError, json.JSONDecodeError, DocumentationArchiveError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except (KeyError, TypeError) as error:
        print(f"Malformed archive plan or request: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
