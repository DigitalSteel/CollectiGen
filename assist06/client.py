"""Stock external client for ASSIST-06: typed collection-curation tools.

Every command prints one JSON object. Only apply/undo can write, and apply
delegates to the ASSIST-05 approval-gated Organizer store after re-checking
source and collection versions. All reads, the criteria restatement, the
candidate page, the match explanation and the diff preview are zero-write.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from assist05 import fixture as assist_fixture
from assist05.store import RecordStore, StoreError

from . import fixture, proposals

HERE = Path(__file__).resolve().parent


def _emit(value: object, code: int = 0) -> int:
    sys.stdout.write(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    return code


def _actions() -> dict:
    return json.loads((HERE / "guide_actions.json").read_bytes())


def _load(path: str) -> dict:
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def _criteria(args) -> dict:
    return proposals.load_criteria(_load(args.criteria))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Synthetic fixture root")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("describe", help="List typed tool/action definitions")
    restate = sub.add_parser("restate", help="Restate goal criteria (read-only)")
    restate.add_argument("--goal", default=None, help="Natural-language goal text")
    restate.add_argument("--goal-file", type=Path, default=None, help="File with goal text")

    page = sub.add_parser("page", help="One bounded page of candidate IDs (read-only)")
    page.add_argument("--criteria", required=True, help="Restated criteria JSON file")
    page.add_argument("--offset", type=int, default=0)
    page.add_argument("--limit", type=int, default=10)

    explain = sub.add_parser("explain", help="Explain one match (read-only)")
    explain.add_argument("--criteria", required=True)
    explain.add_argument("--candidate", required=True)

    preview = sub.add_parser("preview", help="Preview the membership diff (read-only)")
    preview.add_argument("--criteria", required=True)
    preview.add_argument("--collection", required=True)

    apply_p = sub.add_parser("apply", help="Apply the approved diff; requires exact approval")
    apply_p.add_argument("--proposal", type=Path, required=True)

    apply_p.add_argument("--approval", required=True)
    sub.add_parser("reopen", help="Reopen the canonical store fresh from disk")
    sub.add_parser("status", help="Current store digest")
    sub.add_parser("undo", help="Undo the last approved batch")

    args = parser.parse_args(argv)
    root: Path = args.root.resolve()
    if not (root / "records.json").exists() or not (root / "library.json").exists():
        return _emit({"error": "No fixture at root", "root": str(root)}, 2)

    try:
        scope = assist_fixture.load_scope(root)
        if args.command == "describe":
            return _emit(_actions())
        if args.command == "restate":
            if args.goal_file is not None:
                goal_text = args.goal_file.read_bytes().decode("utf-8")
            elif args.goal is not None:
                goal_text = args.goal
            else:
                goal_text = None
            return _emit(proposals.restate(root, goal_text, scope))
        if args.command == "page":
            return _emit(proposals.page(root, _criteria(args), args.offset,
                                        args.limit, scope))
        if args.command == "explain":
            return _emit(proposals.explain(root, _criteria(args), args.candidate, scope))
        if args.command == "preview":
            return _emit(proposals.preview(root, _criteria(args), args.collection, scope))
        if args.command == "apply":
            proposal = _load(str(args.proposal))
            result = proposals.apply_approved(root, proposal, args.approval, scope)
            return _emit(result)
        if args.command == "reopen":
            return _emit(proposals.reopen(root))
        if args.command == "undo":
            return _emit({"tool": "organizer.collection.curate_undo",
                          "result": RecordStore(root).undo()})
        if args.command == "status":
            return _emit({"store_digest": RecordStore(root).store_digest()})
    except proposals.Assist06Error as error:
        return _emit({"error": type(error).__name__, "message": str(error),
                      "store_digest": RecordStore(root).store_digest()}, 2)
    except StoreError as error:
        return _emit({"error": type(error).__name__, "message": str(error),
                      "store_digest": RecordStore(root).store_digest()}, 2)
    except (ValueError, KeyError) as error:
        return _emit({"error": "InvalidScope", "message": str(error),
                      "store_digest": RecordStore(root).store_digest()}, 2)
    return _emit({"error": "unknown command"}, 2)


if __name__ == "__main__":
    raise SystemExit(main())
