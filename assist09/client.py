"""Stock external client for ASSIST-09: checkpoint comparison tools.

Listing, review, preview and reopen are read-only. Only an exact approval
carries one selected checkpoint into one Generate draft.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import fixture, proposals
from .store import GenerateDraftStore, StoreError

HERE = Path(__file__).resolve().parent


def _emit(value: object, code: int = 0) -> int:
    sys.stdout.write(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    return code


def _actions() -> dict:
    return json.loads((HERE / "guide_actions.json").read_bytes())


def _load(path) -> dict:
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Synthetic fixture root")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("describe", help="List typed tool/action definitions")
    sub.add_parser("checkpoints", help="List registered checkpoints and the TRN-08 dependency (read-only)")

    compare = sub.add_parser("review", help="Compare checkpoints on the shared held-out grid (read-only)")
    compare.add_argument("--checkpoints", nargs="+", dest="checkpoint_ids", required=True)
    compare.add_argument("--comparison", dest="comparison_path", default=None,
                         help="Explicit qualified comparison record; absent means abstain")

    preview = sub.add_parser("preview", help="Preview the exact approved checkpoint handoff (read-only)")
    preview.add_argument("--review", dest="review_path", type=Path, required=True)
    preview.add_argument("--checkpoint", dest="checkpoint_id", required=True)

    apply_p = sub.add_parser("apply", help="Open one Generate draft after exact approval")
    apply_p.add_argument("--proposal", type=Path, required=True)
    apply_p.add_argument("--approval", required=True)

    sub.add_parser("reopen", help="Read back the Generate draft owner fresh (read-only)")

    args = parser.parse_args(argv)
    root: Path = args.root.resolve()
    if not (root / "checkpoints.json").exists():
        return _emit({"error": "No fixture at root", "root": str(root)}, 2)
    try:
        if args.command == "describe":
            return _emit(_actions())
        if args.command == "checkpoints":
            return _emit(proposals.checkpoints(root))
        if args.command == "review":
            return _emit(proposals.review(root, args.checkpoint_ids, args.comparison_path))
        if args.command == "preview":
            return _emit(proposals.preview(root, args.review_path, args.checkpoint_id))
        if args.command == "apply":
            return _emit(proposals.apply_approved(root, _load(args.proposal), args.approval))
        if args.command == "reopen":
            return _emit(proposals.reopen(root))
    except (proposals.Assist09Error, StoreError) as error:
        payload = {"error": type(error).__name__, "message": str(error), "write_count": 0}
        try:
            payload["store_digest"] = GenerateDraftStore(root).store_digest()
        except OSError:
            pass
        return _emit(payload, 2)
    except (ValueError, KeyError) as error:
        return _emit({"error": "InvalidScope", "message": str(error), "write_count": 0}, 2)
    return _emit({"error": "unknown command", "write_count": 0}, 2)


if __name__ == "__main__":
    raise SystemExit(main())
