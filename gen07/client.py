"""Stock external client for GEN-07: typed tools over synthetic generation evidence.

Every command prints one JSON object. Only apply/undo can write, and apply
delegates to the ASSIST-05 approval-gated Organizer store; every read and the
outcome proposal are strictly zero-write.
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
    sub.add_parser("list-results", help="List recorded results with saved requests (read-only)")
    show = sub.add_parser("show-evidence", help="Show exact request/result evidence (read-only)")
    show.add_argument("--result", required=True, help="Recorded result id")
    record = sub.add_parser("record-outcome", help="Propose a reviewed outcome (read-only)")
    record.add_argument("--result", required=True, help="Recorded result id")
    # Validation lives in proposals.record_outcome so an invalid outcome is a
    # typed JSON refusal, not an argparse process exit.
    record.add_argument("--outcome", required=True)
    record.add_argument("--reasons", type=Path, default=None,
                        help="Optional JSON list of structured reasons")
    record.add_argument("--review-note", default="")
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

    try:
        scope = assist_fixture.load_scope(root)
        if args.command == "describe":
            return _emit(_actions())
        if args.command == "list-results":
            return _emit(proposals.list_results(root, scope))
        if args.command == "show-evidence":
            return _emit(proposals.show_evidence(root, args.result, scope))
        if args.command == "record-outcome":
            reasons = None
            if args.reasons is not None:
                reasons = json.loads(args.reasons.read_bytes().decode("utf-8"))
            return _emit(proposals.record_outcome(root, args.result, args.outcome,
                                                  reasons, args.review_note, scope))
        if args.command == "apply":
            proposal = json.loads(args.proposal.read_bytes().decode("utf-8"))
            # Re-check the reviewed diff itself; a hand-edited proposal must not
            # be able to redirect a learning at confirmed knowledge.
            proposals._guard_diff(proposal["approved_diff"])
            store = RecordStore(root)
            result = store.apply(proposal["approved_diff"], args.approval,
                                 proposal["approval_token"], proposal["expected_fingerprints"],
                                 proposal["scope"], args.fault_id)
            return _emit({"tool": "organizer.generation.apply_approved", "result": result})
        if args.command == "reopen":
            return _emit({"tool": "organizer.generation.reopen", **RecordStore(root).reopen()})
        if args.command == "undo":
            return _emit({"tool": "organizer.generation.undo", "result": RecordStore(root).undo()})
        if args.command == "status":
            return _emit({"store_digest": RecordStore(root).store_digest()})
    except proposals.Gen07Error as error:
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
