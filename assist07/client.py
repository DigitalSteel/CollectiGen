"""Stock external client for ASSIST-07: zero-write readiness tools.

Every command prints one JSON object and every ASSIST-07 command is read-only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import fixture, proposals

HERE = Path(__file__).resolve().parent


def _emit(value: object, code: int = 0) -> int:
    sys.stdout.write(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    return code


def _actions() -> dict:
    return json.loads((HERE / "guide_actions.json").read_bytes())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Synthetic fixture root")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("describe", help="List typed tool/action definitions")
    sub.add_parser("versions", help="List saved collection versions and goals (read-only)")

    review = sub.add_parser("review", help="Report readiness for one saved version (read-only)")
    review.add_argument("--version", dest="version_id", default=None)

    revise = sub.add_parser("revise-route", help="Return the membership-revision route (read-only)")
    revise.add_argument("--version", dest="version_id", default=None)

    sub.add_parser("reopen", help="Read back the review store fresh (read-only)")

    args = parser.parse_args(argv)
    root: Path = args.root.resolve()
    if not (root / "readiness_collections.json").exists():
        return _emit({"error": "No fixture at root", "root": str(root)}, 2)
    try:
        if args.command == "describe":
            return _emit(_actions())
        if args.command == "versions":
            return _emit(proposals.versions(root))
        if args.command == "review":
            return _emit(proposals.review(root, args.version_id))
        if args.command == "revise-route":
            return _emit(proposals.revise_route(root, args.version_id))
        if args.command == "reopen":
            return _emit(proposals.reopen(root))
    except proposals.Assist07Error as error:
        payload = {"error": type(error).__name__, "message": str(error), "write_count": 0}
        try:
            payload["source_digests"] = fixture.source_digests(root)
        except OSError:
            pass
        return _emit(payload, 2)
    except (ValueError, KeyError) as error:
        return _emit({"error": "InvalidScope", "message": str(error), "write_count": 0}, 2)
    return _emit({"error": "unknown command", "write_count": 0}, 2)


if __name__ == "__main__":
    raise SystemExit(main())
