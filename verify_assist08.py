"""End-to-end source-synthetic verification for ASSIST-08 over the CLI.

Exercises complete, missing, ambiguous and substitution recipes, zero writes
before approval, exact approval, reopen lineage verification, original
preservation, scope/expiry/cancellation and wrong-token/forbidden-effect holds.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
from assist08 import fixture, proposals  # noqa: E402


def run_cli(root: Path, *args: str) -> dict:
    env = dict(os.environ, PYTHONPATH=str(REPO))
    proc = subprocess.run(
        [sys.executable, "-B", "-m", "assist08.client", "--root", str(root), *args],
        capture_output=True, text=True, env=env, check=False,
    )
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"CLI returncode={proc.returncode} stdout={proc.stdout!r} stderr={proc.stderr!r}") from None
    return {"code": proc.returncode, "data": data, "stderr": proc.stderr}


def snapshot(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): fixture.sha256(p.read_bytes())
            for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def main() -> int:
    base = Path(tempfile.mkdtemp(prefix="assist08-verify-"))
    root = base / "fixture"
    fixture.build(root)
    checks = []

    def check(name: str, condition: bool, detail=None):
        checks.append({"check": name, "pass": bool(condition), "detail": detail})
        if not condition:
            print("FAIL", name, detail, flush=True)

    before = snapshot(root)
    listed = run_cli(root, "list")
    check("list_zero_write", listed["code"] == 0 and listed["data"]["write_count"] == 0 and snapshot(root) == before)

    verdicts = {r["request_id"]: r["verdict"] for r in listed["data"]["requests"]}
    check("complete_verdict", verdicts["req-complete"] == "exact_reproducible", verdicts)
    check("missing_verdict", verdicts["req-missing"] == "missing_evidence", verdicts)
    check("ambiguous_verdict", verdicts["req-ambiguous"] == "ambiguous", verdicts)
    check("substitution_verdict", verdicts["req-substitution"] == "substitution_required", verdicts)

    complete = run_cli(root, "explain", "--request", "req-complete")
    check("complete_exact_fields", complete["code"] == 0 and
          all(r["status"] == "exact_match" for r in complete["data"]["field_comparisons"]))
    missing = run_cli(root, "explain", "--request", "req-missing")
    check("missing_evidence_distinguished", missing["code"] == 0 and
          len(missing["data"]["missing_evidence"]) >= 5 and not missing["data"]["substitutions"])
    ambiguous = run_cli(root, "explain", "--request", "req-ambiguous")
    check("ambiguous_abstains", ambiguous["code"] == 0 and
          "model" in ambiguous["data"]["ambiguous"] and "loras" in ambiguous["data"]["ambiguous"])
    substitution = run_cli(root, "explain", "--request", "req-substitution")
    check("substitution_offered", substitution["code"] == 0 and
          len(substitution["data"]["substitutions"]) == 1 and
          substitution["data"]["substitutions"][0]["field"] == "model")
    check("explain_zero_write", snapshot(root) == before)

    for bad_id in ("req-complete", "req-missing", "req-ambiguous"):
        refused = run_cli(root, "preview", "--request", bad_id, "--substitution", "{}")
        check(f"preview_refused_{bad_id}", refused["code"] == 2 and snapshot(root) == before)

    offered = substitution["data"]["substitutions"][0]
    rejected = run_cli(root, "preview", "--request", "req-substitution",
                       "--substitution", json.dumps({"field": "model", "resource_id": fixture.resource_id("not-offered")}))
    check("preview_refuses_unoffered_candidate", rejected["code"] == 2 and snapshot(root) == before)

    proposal_path = base / "proposal.json"
    preview = run_cli(root, "preview", "--request", "req-substitution",
                      "--substitution", json.dumps({"field": "model", "resource_id": offered["resource_id"]}))
    check("preview_zero_write", preview["code"] == 0 and preview["data"]["write_count"] == 0 and snapshot(root) == before)
    proposal = preview["data"]
    proposal_path.write_bytes(json.dumps(proposal, indent=2, sort_keys=True).encode("utf-8"))
    check("preview_original_preserved", proposal["original_preserved"] and
          proposal["draft"]["lineage"]["original_preserved"] and
          proposal["draft"]["parent_request_id"] == "req-substitution" and
          proposal["draft"]["parent_receipt_id"] == "receipt-substitution-01")

    wrong = run_cli(root, "apply", "--proposal", str(proposal_path), "--approval", "wrong-token")
    check("wrong_approval_holds", wrong["code"] == 1 and wrong["data"]["state"] == "hold" and snapshot(root) == before)

    forbidden = json.loads(proposal_path.read_bytes())
    forbidden["application"]["effects"] = dict(forbidden["application"]["effects"], generation_submit=True)
    forbidden_path = base / "forbidden.json"
    forbidden_path.write_bytes(json.dumps(forbidden, indent=2, sort_keys=True).encode("utf-8"))
    held = run_cli(root, "apply", "--proposal", str(forbidden_path), "--approval", forbidden["approval_token"])
    check("forbidden_effect_holds", held["code"] == 1 and held["data"]["state"] == "hold" and snapshot(root) == before)

    applied = run_cli(root, "apply", "--proposal", str(proposal_path), "--approval", proposal["approval_token"])
    check("apply_creates_variation_draft", applied["code"] == 0 and applied["data"]["state"] == "ok" and
          applied["data"]["opened"] and applied["data"]["write_count"] == 1)
    original_after = {k: v for k, v in snapshot(root).items() if k in ("requests.json", "receipts.json", "admitted_resources.json", "scope.json", "manifest.json")}
    original_before = {k: v for k, v in before.items() if k in original_after}
    check("original_preserved_after_apply", original_after == original_before)

    repeated = run_cli(root, "apply", "--proposal", str(proposal_path), "--approval", proposal["approval_token"])
    check("repeated_approval_idempotent", repeated["code"] == 0 and repeated["data"]["reused"] and repeated["data"]["write_count"] == 0)

    reopened = run_cli(root, "reopen")
    check("reopen_lineage_verified", reopened["code"] == 0 and reopened["data"]["lineage_verified"] and
          reopened["data"]["original_preserved"] and len(reopened["data"]["drafts"]) == 1)
    check("reopen_draft_lineage", reopened["data"]["drafts"][0]["lineage"]["source_request_id"] == "req-substitution" and
          reopened["data"]["drafts"][0]["lineage"]["admitted_resource_ids"] == [offered["resource_id"]])

    # Stale original check: change a saved request after review, then re-apply a fresh proposal.
    stale_root = base / "stale"
    fixture.build(stale_root)
    stale_preview = proposals.preview(stale_root, "req-substitution", {"field": "model", "resource_id": offered["resource_id"]})
    req_path = stale_root / "requests.json"
    req_data = json.loads(req_path.read_bytes().decode("utf-8"))
    req_data["requests"][3]["seed"] = 999
    req_path.write_bytes(fixture.canonical(req_data))
    stale = proposals.apply_approved(stale_root, stale_preview, stale_preview["approval_token"])
    check("stale_source_holds", stale["state"] == "hold" and stale["error_type"] == "SourceChanged")
    stale_preview["expected_fingerprints"]["source_fingerprint"] = fixture.source_fingerprint(stale_root)
    stale_original = proposals.apply_approved(stale_root, stale_preview, stale_preview["approval_token"])
    check("stale_original_holds", stale_original["state"] == "hold" and stale_original["error_type"] == "OriginalChanged")

    # Expired session and cancelled scope checks.
    expired_root = base / "expired"
    fixture.build(expired_root)
    scope_path = expired_root / "scope.json"
    scope = json.loads(scope_path.read_bytes().decode("utf-8"))
    scope["expires_at"] = "2020-01-01T00:00:00+00:00"
    scope_path.write_bytes(fixture.canonical(scope))
    try:
        proposals.explain(expired_root, "req-complete")
        check("expired_session_refused", False)
    except proposals.Assist08Error as exc:
        check("expired_session_refused", "expired" in str(exc).lower())

    cancelled_root = base / "cancelled"
    fixture.build(cancelled_root)
    cscope = json.loads((cancelled_root / "scope.json").read_bytes().decode("utf-8"))
    cscope["cancelled"] = True
    (cancelled_root / "scope.json").write_bytes(fixture.canonical(cscope))
    try:
        proposals.explain(cancelled_root, "req-complete")
        check("cancelled_scope_refused", False)
    except proposals.Assist08Error as exc:
        check("cancelled_scope_refused", "cancelled" in str(exc).lower())

    undone = run_cli(root, "undo")
    check("undo_restores_store", undone["code"] == 0 and undone["data"]["state"] == "ok" and
          undone["data"]["result"]["restored_digest"] == before["reproducibility_store.json"])
    check("undo_preserves_original", {k: v for k, v in snapshot(root).items() if k in original_after} == original_before)

    passed = sum(1 for c in checks if c["pass"])
    report = {"fixture": "assist08-synthetic-reproducibility-v1", "checks": len(checks),
              "passed": passed, "failed": len(checks) - passed, "results": checks}
    out = REPO / "evidence" / "VERIFICATION.json"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(json.dumps(report, indent=2, sort_keys=True).encode("utf-8"))
    print(json.dumps({"checks": len(checks), "passed": passed, "failed": len(checks) - passed}, indent=2))
    shutil.rmtree(base, ignore_errors=True)
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
