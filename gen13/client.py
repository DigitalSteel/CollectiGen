"""Stock external client for GEN-13: typed tools over a reviewed-evidence scope.

Every command prints one JSON object. Only apply/undo can write, and apply
delegates to the ASSIST-05 approval-gated Organizer store; proposing never
writes.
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Synthetic fixture root")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("describe", help="List typed tool/action definitions")
    sub.add_parser("list-owners", help="List in-scope canonical Character/Outfit records (read-only)")
    propose = sub.add_parser("propose", help="Candidate setup from reviewed evidence (read-only)")
    propose.add_argument("--owner", required=True, help="Canonical Character or Outfit id")
    propose.add_argument("--selection", type=Path, default=None,
                         help="Optional JSON map of field to selected texts")
    apply_p = sub.add_parser("apply", help="Apply the approved diff; requires exact approval token")
    apply_p.add_argument("--proposal", type=Path, required=True)
    apply_p.add_argument("--approval", required=True)
    apply_p.add_argument("--fault-id", default=None, help="Inject a pre-commit fault for one record")
    sub.add_parser("reopen", help="Reopen the canonical store fresh from disk")
    sub.add_parser("status", help="Current store digest")
    sub.add_parser("undo", help="Undo the last approved batch")

    args = parser.parse_args(argv)
    root: Path = args.root.resolve()
    if not (root / "records.json").exists():
        return _emit({"error": "No fixture at root", "root": str(root)}, 2)
    if not (root / proposals.EVIDENCE_FILE).exists():
        return _emit({"error": "No reviewed-evidence scope at root", "root": str(root)}, 2)

    try:
        scope = assist_fixture.load_scope(root)
        if args.command == "describe":
            return _emit(_actions())
        if args.command == "list-owners":
            return _emit(proposals.list_owners(root, scope))
        if args.command == "propose":
            selection = None
            if args.selection is not None:
                selection = json.loads(args.selection.read_bytes())
            return _emit(proposals.build_proposal(root, args.owner, scope, selection))
        if args.command == "apply":
            proposal = json.loads(args.proposal.read_bytes())
            store = RecordStore(root)
            result = store.apply(proposal["approved_diff"], args.approval,
                                 proposal["approval_token"], proposal["expected_fingerprints"],
                                 proposal["scope"], args.fault_id)
            return _emit({"tool": "organizer.setup.apply_approved", "result": result})
        if args.command == "reopen":
            return _emit({"tool": "organizer.setup.reopen", **RecordStore(root).reopen()})
        if args.command == "undo":
            return _emit({"tool": "organizer.setup.undo", "result": RecordStore(root).undo()})
        if args.command == "status":
            return _emit({"store_digest": RecordStore(root).store_digest()})
    except StoreError as error:
        return _emit({"error": type(error).__name__, "message": str(error),
                      "store_digest": RecordStore(root).store_digest()}, 2)
    except (ValueError, KeyError) as error:
        return _emit({"error": "InvalidScope", "message": str(error),
                      "store_digest": RecordStore(root).store_digest()}, 2)
    return _emit({"error": "unknown command"}, 2)


if __name__ == "__main__":
    raise SystemExit(main())
