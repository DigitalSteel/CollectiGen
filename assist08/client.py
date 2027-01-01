"""Stock external client for ASSIST-08: typed reproducibility tools.

Every command prints one JSON object. All reads are zero-write. Only
apply_approved / undo can write, and apply requires the exact approval token
bound to the reviewed variation draft, scope and source fingerprints.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from . import fixture, proposals
    from .store import StoreError, VariationDraftStore
except ImportError:  # direct script invocation
    REPO = Path(__file__).resolve().parents[1]
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from assist08 import fixture, proposals
    from assist08.store import StoreError, VariationDraftStore

HERE = Path(__file__).resolve().parent


def _emit(value: object, code: int = 0) -> int:
    sys.stdout.write(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    return code


def _load(path: str) -> dict:
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Synthetic fixture root")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("describe", help="List typed tool/action definitions")
    sub.add_parser("list", help="List saved generation requests with verdicts (read-only)")
    explain = sub.add_parser("explain", help="Explain one exact generation request (read-only)")
    explain.add_argument("--request", required=True)
    preview = sub.add_parser("preview", help="Preview an accepted substitution variation draft (read-only)")
    preview.add_argument("--request", required=True)
    preview.add_argument("--substitution", required=True, help="Inline JSON or absolute path to a substitution JSON file")
    apply_p = sub.add_parser("apply", help="Apply the approved variation draft; requires exact approval")
    apply_p.add_argument("--proposal", type=Path, required=True)
    apply_p.add_argument("--approval", required=True)
    apply_p.add_argument("--fault-id", default=None)
    sub.add_parser("reopen", help="Reopen the canonical store and verify variation lineage (read-only)")
    sub.add_parser("undo", help="Undo the last approved variation draft")
    sub.add_parser("status", help="Current store digest")

    args = parser.parse_args(argv)
    root = args.root.resolve()
    if not (root / "requests.json").exists() or not (root / "admitted_resources.json").exists():
        return _emit({"error": "No fixture at root", "root": str(root)}, 2)
    try:
        if args.command == "describe":
            return _emit(json.loads((HERE / "guide_actions.json").read_bytes()))
        if args.command == "list":
            return _emit(proposals.list_requests(root))
        if args.command == "explain":
            return _emit(proposals.explain(root, args.request))
        if args.command == "preview":
            raw = args.substitution
            sub = _load(raw) if Path(raw).is_absolute() and Path(raw).is_file() else json.loads(raw)
            return _emit(proposals.preview(root, args.request, sub))
        if args.command == "apply":
            outcome = proposals.apply_approved(root, _load(str(args.proposal)), args.approval, fault_id=args.fault_id)
            return _emit(outcome, 0 if outcome.get("state") == "ok" else 1)
        if args.command == "reopen":
            return _emit(proposals.reopen(root))
        if args.command == "undo":
            return _emit(proposals.undo(root))
        if args.command == "status":
            return _emit({"store_digest": VariationDraftStore(root).store_digest()})
    except (proposals.Assist08Error, StoreError, ValueError, KeyError, OSError) as error:
        return _emit({"error": type(error).__name__, "message": str(error),
                      "store_digest": VariationDraftStore(root).store_digest()}, 2)
    return _emit({"error": "unknown command"}, 2)


if __name__ == "__main__":
    raise SystemExit(main())
