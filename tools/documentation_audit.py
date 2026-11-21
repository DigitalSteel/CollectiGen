from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from tools.documentation_archival import (
        DocumentationArchiveError,
        audit_documentation,
        format_audit_text,
    )
except ModuleNotFoundError:
    from documentation_archival import (  # type: ignore[no-redef]
        DocumentationArchiveError,
        audit_documentation,
        format_audit_text,
    )


ROOT = Path(__file__).resolve().parents[1]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Read documentation structure, history density, links, stable-ID "
            "references, duplicate prose, archive candidates, and manifest integrity "
            "without changing repository files."
        )
    )
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument(
        "--file",
        action="append",
        dest="files",
        help="Repository-relative Markdown file to audit; may be repeated.",
    )
    parser.add_argument("--json", action="store_true", help="Print deterministic JSON.")
    return parser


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
        report = audit_documentation(
            root,
            files=args.files,
            manifest_path=manifest,
        )
    except (OSError, UnicodeError, DocumentationArchiveError) as error:
        print(str(error), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    else:
        sys.stdout.write(format_audit_text(report))
    return 1 if report["status"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
