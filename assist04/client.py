"""Stock external client for ASSIST-04: typed Train draft-preparation tools.

Every command prints one JSON object. Only apply/undo touch the Train draft
owner, and apply delegates to the approval-gated store after re-checking the
exact approval, scope, session, source, collection version and Train presence.
Listing, preview, verification, cancellation and reopen are read-only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import fixture, proposals
from .store import StoreError, TrainDraftStore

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
    sub.add_parser("versions", help="List selectable collection versions (read-only)")

    preview = sub.add_parser("preview", help="Preview the handoff (read-only)")
    preview.add_argument("--version", dest="version_id", default=None,
                         help="Explicitly selected synthetic collection version id")

    apply_p = sub.add_parser("apply", help="Open the reviewed draft once; requires exact approval")
    apply_p.add_argument("--proposal", type=Path, required=True)
    apply_p.add_argument("--approval", required=True)

    verify = sub.add_parser("verify", help="Verify the exact draft and preserved source")
    verify.add_argument("--draft-id", required=True)

    cancel = sub.add_parser("cancel", help="Cancel the reviewed handoff before approval")
    cancel.add_argument("--proposal", type=Path, required=True)

    sub.add_parser("reopen", help="Reopen the Train draft owner fresh from disk")
    sub.add_parser("status", help="Current store and source digests")
    sub.add_parser("undo", help="Undo the last approved draft open")

    args = parser.parse_args(argv)
    root: Path = args.root.resolve()
    required = ("collections.json", "train.json", "train_store.json", "scope.json")
    if not all((root / name).exists() for name in required):
        return _emit({"error": "No fixture at root", "root": str(root)}, 2)

    try:
        if args.command == "describe":
            return _emit(_actions())
        if args.command == "versions":
            return _emit(proposals.versions(root))
        if args.command == "preview":
            return _emit(proposals.preview(root, args.version_id))
        if args.command == "apply":
            result = proposals.apply_approved(root, _load(args.proposal), args.approval)
            return _emit(result)
        if args.command == "verify":
            return _emit(proposals.verify(root, args.draft_id))
        if args.command == "cancel":
            return _emit(proposals.cancel(root, _load(args.proposal)))
        if args.command == "reopen":
            return _emit(proposals.reopen(root))
        if args.command == "status":
            return _emit(proposals.status(root))
        if args.command == "undo":
            return _emit(proposals.undo(root))
    except (proposals.Assist04Error, StoreError) as error:
        payload = {"error": type(error).__name__, "message": str(error)}
        route = getattr(error, "route", None)
        if route is not None:
            payload["route"] = route
        try:
            payload["store_digest"] = TrainDraftStore(root).store_digest()
        except OSError:
            pass
        return _emit(payload, 2)
    except (ValueError, KeyError) as error:
        return _emit({"error": "InvalidScope", "message": str(error),
                      "store_digest": TrainDraftStore(root).store_digest()}, 2)
    return _emit({"error": "unknown command"}, 2)


if __name__ == "__main__":
    raise SystemExit(main())
