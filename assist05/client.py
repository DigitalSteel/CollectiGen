"""Stock external client for ASSIST-05: typed tools over a synthetic fixture.

Mirrors the ASSIST-02 stock JSON CLI pattern. Every command prints one JSON
object. Only `apply`/`undo` can write, and `apply` requires an exact approval
token bound to the reviewed diff.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import fixture, proposals, provider as provider_mod
from .store import RecordStore, StoreError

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
    listing = sub.add_parser("list-incomplete", help="List in-scope incomplete Ingest records (read-only)")
    listing.add_argument("--scope", default="scope.json", help="User-selected scope file")
    propose = sub.add_parser("propose", help="Evidence-backed tag + description proposals (read-only)")
    propose.add_argument("--provider", default="source-synthetic")
    propose.add_argument("--scope", default="scope.json", help="User-selected scope file")
    apply_p = sub.add_parser("apply", help="Apply the approved diff; requires exact approval token")
    apply_p.add_argument("--proposal", type=Path, required=True)
    apply_p.add_argument("--approval", required=True)
    apply_p.add_argument("--fault-id", default=None, help="Inject a pre-commit write fault for this record")
    sub.add_parser("reopen", help="Reopen the store fresh from disk")
    sub.add_parser("undo", help="Undo the last applied batch")
    sub.add_parser("status", help="Current store digest")

    args = parser.parse_args(argv)
    root: Path = args.root.resolve()
    if not (root / "records.json").exists():
        return _emit({"error": "No fixture at root", "root": str(root)}, 2)

    try:
        if args.command == "describe":
            return _emit(_actions())
        if args.command in ("list-incomplete", "propose"):
            scope = fixture.load_scope(root, args.scope)
            if args.command == "list-incomplete":
                return _emit(proposals.list_incomplete(root, scope))
            vision = provider_mod.select(args.provider)
            report = proposals.build_proposals(
                root, vision, f"python {sys.version.split()[0]} stdlib-only; assist05/client.py propose",
                scope)
            return _emit(report)
        if args.command == "apply":
            proposal = json.loads(args.proposal.read_bytes())
            store = RecordStore(root)
            result = store.apply(proposal["approved_diff"], args.approval,
                                 proposal["approval_token"],
                                 proposal["expected_fingerprints"], proposal["scope"],
                                 args.fault_id)
            return _emit({"tool": "organizer.ingest.apply_approved", "result": result})
        if args.command == "reopen":
            return _emit({"tool": "organizer.ingest.reopen", **RecordStore(root).reopen()})
        if args.command == "undo":
            return _emit({"tool": "organizer.ingest.undo", "result": RecordStore(root).undo()})
        if args.command == "status":
            return _emit({"store_digest": RecordStore(root).store_digest()})
    except StoreError as error:
        return _emit({"error": type(error).__name__, "message": str(error),
                      "store_digest": RecordStore(root).store_digest()}, 2)
    except ValueError as error:
        return _emit({"error": "InvalidScope", "message": str(error),
                      "store_digest": RecordStore(root).store_digest()}, 2)
    except provider_mod.ProviderNotQualified as error:
        return _emit({"error": "ProviderNotQualified", "message": str(error)}, 2)
    return _emit({"error": "unknown command"}, 2)


if __name__ == "__main__":
    raise SystemExit(main())
