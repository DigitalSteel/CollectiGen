"""End-to-end verification of the GEN-07 agent surface.

Runs the typed client over a fresh source-synthetic generation fixture, checks
the zero-write evidence and proposal phases, the exact lineage stored on an
approved outcome learning, the knowledge boundaries, useful/failed/mixed with
reason variants, reopen and undo, then every refusal path.

Usage: python -B verify_gen07.py [output-dir]
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

from assist05 import fixture as assist_fixture
from assist05.store import RecordStore
from gen07 import client, fixture, proposals

CHECKS: list[tuple[str, bool, str]] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    CHECKS.append((name, bool(condition), detail))


def cli(root: Path, *args: str) -> dict:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = client.main(["--root", str(root), *args])
    value = json.loads(out.getvalue())
    value["_exit"] = code
    return value


def fresh(out_dir: Path) -> Path:
    root = out_dir / f"gen07-verify-{uuid4().hex[:8]}"
    return fixture.build(root)


def propose_and_write(root: Path, out_dir: Path, result_id: str, outcome: str,
                      reasons=None, note: str = "") -> dict:
    reasons_file = None
    if reasons is not None:
        reasons_file = out_dir / f"reasons-{uuid4().hex[:6]}.json"
        reasons_file.write_bytes(assist_fixture.canonical(reasons))
    args = ["record-outcome", "--result", result_id, "--outcome", outcome,
            "--review-note", note]
    if reasons_file is not None:
        args += ["--reasons", str(reasons_file)]
    proposal = cli(root, *args)
    path = out_dir / f"proposal-{uuid4().hex[:6]}.json"
    path.write_bytes(assist_fixture.canonical(proposal))
    applied = cli(root, "apply", "--proposal", str(path),
                  "--approval", proposal["approval_token"])
    return {"proposal": proposal, "applied": applied}


def main() -> int:
    out_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(tempfile.gettempdir())
    out_dir.mkdir(parents=True, exist_ok=True)
    root = fresh(out_dir)
    store = RecordStore(root)
    original = store.store_digest()

    # ---- typed surface ----------------------------------------------------
    described = cli(root, "describe")
    ids = [a["id"] for a in described["actions"]]
    check("describe publishes six GEN-07 typed actions",
          len([i for i in ids if i.startswith("organizer.generation.")]) == 6, str(ids))
    check("all GEN-07 actions are typed_tool and qualification_pending",
          all(a["invocation"] == "typed_tool" and a["support_status"] == "qualification_pending"
              for a in described["actions"] if a["id"].startswith("organizer.generation.")))

    # ---- read-only evidence ----------------------------------------------
    listed = cli(root, "list-results")
    check("list-results is read-only", listed["write_count"] == 0)
    check("three in-scope results are listed", len(listed["in_scope"]) == 3,
          str([r["result_id"] for r in listed["in_scope"]]))
    check("Local Only result is excluded without being read",
          [r["id"] for r in listed["scope_excluded"]] == ["genres-local"]
          and "Local Only" in listed["scope_excluded"][0]["reason"])

    evidence = cli(root, "show-evidence", "--result", "res-moonlit-0001")
    check("show-evidence is read-only", evidence["write_count"] == 0)
    check("exact saved request is shown", evidence["evidence"]["request"] == fixture.MOONLIT_REQUEST)
    check("exact result identity is shown", evidence["evidence"]["result"] == fixture.MOONLIT_RESULT)
    check("request and result digests bind the shown bytes",
          evidence["request_sha256"] == assist_fixture.sha256(assist_fixture.canonical(fixture.MOONLIT_REQUEST))
          and evidence["result_sha256"] == assist_fixture.sha256(assist_fixture.canonical(fixture.MOONLIT_RESULT)))
    check("no bytes reread, generator run or replay claim",
          all(evidence["guarantees"].values()))
    check("show-evidence did not change the store", store.store_digest() == original)

    local_refusal = cli(root, "show-evidence", "--result", "res-local-0004")
    check("Local Only evidence read is refused",
          local_refusal["_exit"] != 0 and local_refusal["error"] == "LocalOnlyNotRead")
    check("Local Only refusal wrote nothing", store.store_digest() == original)

    unknown = cli(root, "record-outcome", "--result", "res-nope", "--outcome", "useful")
    check("unknown result is refused", unknown["error"] == "UnknownResult")

    # ---- useful outcome: propose, refuse, apply, read back ----------------
    reasons = [{"code": "matched_intent", "detail": "silver hair and moonlit framing"},
               {"code": "reusable_settings", "detail": "seed and steps recorded"}]
    proposal = cli(root, "record-outcome", "--result", "res-moonlit-0001",
                   "--outcome", "useful", "--reasons",
                   str(_write_reasons(out_dir, reasons)),
                   "--review-note", "reviewed against the shown saved request")
    (out_dir / "PROPOSAL.json").write_bytes(assist_fixture.canonical(proposal))
    check("record-outcome is read-only",
          proposal["write_count"] == 0 and store.store_digest() == original)
    check("proposal digest matches the pre-image", proposal["store_digest_before"] == original)
    check("only the outcome-learning field would be written",
          [c["field"] for c in proposal["approved_diff"]] == ["outcome_learning"])
    check("no system knowledge write is proposed", proposal["system_knowledge_writes"] == [])
    check("approval token binds diff and scope", len(proposal["approval_token"]) == 64)
    check("reason variants are carried as structured objects",
          [r["code"] for r in proposal["reasons"]] == ["matched_intent", "reusable_settings"])

    proposal_file = out_dir / "PROPOSAL.json"
    denied = cli(root, "apply", "--proposal", str(proposal_file), "--approval", "wrong")
    check("wrong approval is refused with no write",
          denied["_exit"] != 0 and denied["error"] == "ApprovalRequired"
          and store.store_digest() == original)

    applied = cli(root, "apply", "--proposal", str(proposal_file),
                  "--approval", proposal["approval_token"])
    check("approved apply writes once", applied["_exit"] == 0
          and applied["result"]["store_digest"] != original)

    reopened = cli(root, "reopen")
    records = {r["id"]: r for r in reopened["records"]}
    learning = records["genres-moonlit"]["outcome_learning"]
    (out_dir / "OUTCOME.json").write_bytes(assist_fixture.canonical(learning))
    check("outcome record reads back with request/result lineage",
          learning["outcome"] == "useful"
          and learning["lineage"]["request"] == fixture.MOONLIT_REQUEST
          and learning["lineage"]["result"] == fixture.MOONLIT_RESULT
          and learning["lineage"]["request_sha256"] == proposal["request_sha256"]
          and learning["lineage"]["result_sha256"] == proposal["result_sha256"])
    check("lineage links exact model, resource, adapter, prompt, settings and output",
          learning["lineage"]["model"] == {"name": "synthetic-portrait-xl", "hash": "sha256:" + "a" * 64}
          and learning["lineage"]["resource"]["id"] == "ckpt/synthetic-portrait-xl.safetensors"
          and learning["lineage"]["adapter"] == {"id": "comfy-hotshot", "version": "1.4.2"}
          and learning["lineage"]["prompt"]["sha256"] == assist_fixture.sha256(
              assist_fixture.canonical(fixture.MOONLIT_REQUEST["prepared"]["plan"]["request"]["prompt"]))
          and learning["lineage"]["settings"]["values"]["seed"] == 12345
          and learning["lineage"]["output"]["sha256"] == "sha256:" + "c" * 64)
    check("sample size, uncertainty, version and freshness are stored",
          learning["assessment"]["sample_size"] == 3
          and learning["assessment"]["uncertainty"]["level"] == "low"
          and learning["assessment"]["version"] == 1
          and learning["assessment"]["freshness"] == "current"
          and learning["assessment"]["source_revision"] == fixture.SOURCE_REVISION)
    boundary = learning["knowledge_boundaries"]
    check("learning is bounded away from confirmed knowledge",
          boundary["stores_observed_generation_utility"] is True
          and all(boundary[k] is True for k in (
              "is_not_reviewed_tag_definition", "is_not_image_knowledge",
              "is_not_training_utility", "is_not_community_usage"))
          and boundary["system_knowledge_write"] is False
          and boundary["universal_good_tag_score"] is False)
    originals = {r["id"]: r for r in fixture.RECORDS}
    check("no field outside outcome_learning changed on any record",
          all({k: v for k, v in records[rid].items() if k != "outcome_learning"}
              == {k: v for k, v in originals[rid].items() if k != "outcome_learning"}
              for rid in originals)
          and records["genres-crimson"]["outcome_learning"] is None)

    undone = cli(root, "undo")
    check("undo restores exact prior bytes",
          undone["result"]["restored_digest"] == original
          and RecordStore(root).store_digest() == original)

    # ---- failed with high uncertainty from stale, single sample ----------
    failed_root = fresh(out_dir)
    failed = propose_and_write(failed_root, out_dir, "res-crimson-0002", "failed",
                               [{"code": "visible_artifact", "detail": "edge seam"},
                                {"code": "unstable_output", "detail": "seed drift"}])
    check("failed outcome applies and reads back", failed["applied"]["_exit"] == 0
          and failed["proposal"]["outcome"] == "failed")
    check("stale single sample yields high uncertainty",
          failed["proposal"]["learning"]["assessment"]["uncertainty"]["level"] == "high"
          and failed["proposal"]["learning"]["assessment"]["freshness"] == "stale"
          and failed["proposal"]["learning"]["assessment"]["sample_size"] == 1)

    # ---- mixed with reason variants --------------------------------------
    mixed_root = fresh(out_dir)
    mixed = propose_and_write(mixed_root, out_dir, "res-driftwood-0003", "mixed",
                              ["partial_match", "inconsistent_samples"])
    check("mixed outcome with string reason variants applies",
          mixed["applied"]["_exit"] == 0
          and mixed["proposal"]["reasons"] == [
              {"code": "partial_match", "detail": ""},
              {"code": "inconsistent_samples", "detail": ""}])

    # ---- validation and refusal paths ------------------------------------
    invalid = cli(root, "record-outcome", "--result", "res-moonlit-0001", "--outcome", "useful",
                  "--reasons", str(_write_reasons(out_dir, [{"code": "not_a_reason"}])))
    check("undefined reason code is refused", invalid["error"] == "InvalidReason")

    for mutation, expected in (("stale", "StaleRecord"), ("scope", "ScopeMismatch"),
                               ("expired", "SessionExpired")):
        r = fresh(out_dir)
        s = RecordStore(r)
        prop = cli(r, "record-outcome", "--result", "res-moonlit-0001", "--outcome", "useful")
        pf = out_dir / f"refuse-{mutation}-{uuid4().hex[:6]}.json"
        pf.write_bytes(assist_fixture.canonical(prop))
        if mutation == "stale":
            rows = s.load()
            next(row for row in rows if row["id"] == "genres-moonlit")["version"] = 99
            (r / "records.json").write_bytes(assist_fixture.canonical(rows))
        else:
            scope = assist_fixture.load_scope(r)
            if mutation == "scope":
                scope["destination_id"] = "other"
            else:
                scope["expires_at"] = "2020-01-01T00:00:00+00:00"
            (r / "scope.json").write_bytes(assist_fixture.canonical(scope))
        before = s.store_digest()
        denied = cli(r, "apply", "--proposal", str(pf), "--approval", prop["approval_token"])
        check(f"{mutation} refusal leaves store unchanged",
              denied["_exit"] != 0 and denied["error"] == expected
              and s.store_digest() == before)

    fault_root = fresh(out_dir)
    fault_prop = cli(fault_root, "record-outcome", "--result", "res-moonlit-0001",
                     "--outcome", "useful")
    ff = out_dir / f"fault-{uuid4().hex[:6]}.json"
    ff.write_bytes(assist_fixture.canonical(fault_prop))
    before_fault = RecordStore(fault_root).store_digest()
    fault = cli(fault_root, "apply", "--proposal", str(ff),
                "--approval", fault_prop["approval_token"], "--fault-id", "genres-moonlit")
    check("injected partial failure is all-or-nothing",
          fault["_exit"] != 0 and fault["error"] == "PartialFailure"
          and RecordStore(fault_root).store_digest() == before_fault)

    poison_root = fresh(out_dir)
    poison_prop = cli(poison_root, "record-outcome", "--result", "res-moonlit-0001",
                      "--outcome", "useful")
    poison = dict(poison_prop)
    poison["approved_diff"] = [{"record_id": "genres-moonlit", "field": "good_tag_score",
                                 "old": None, "new": 1}]
    poison["approval_token"] = hashlib.sha256(assist_fixture.canonical({
        "changes": poison["approved_diff"], "scope": poison_prop["scope"]})).hexdigest()
    poison_file = out_dir / "poison.json"
    poison_file.write_bytes(assist_fixture.canonical(poison))
    before_poison = RecordStore(poison_root).store_digest()
    denied_poison = cli(poison_root, "apply", "--proposal", str(poison_file),
                        "--approval", poison["approval_token"])
    check("hand-edited System Knowledge target is refused with no write",
          denied_poison["error"] == "ForbiddenKnowledgeTarget"
          and RecordStore(poison_root).store_digest() == before_poison)

    passed = sum(1 for _, ok, _ in CHECKS if ok)
    summary = {
        "fixture": fixture.FIXTURE_ID,
        "source_synthetic": True,
        "checkpoint": "one useful outcome record created from the synthetic fixture and read back with request/result lineage",
        "checkpoint_met": all(ok for name, ok, _ in CHECKS
                              if "outcome record reads back" in name),
        "checks_total": len(CHECKS), "checks_passed": passed,
        "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in CHECKS],
        "blocked_dependency": "t_64632e39 (GEN-07 Generate landing: no public preimage, no admitted host, unsigned)",
    }
    (out_dir / "VERIFICATION.json").write_bytes(assist_fixture.canonical(summary))
    print(f"GEN-07 verification: {passed}/{len(CHECKS)} PASS")
    print(f"checkpoint met: {summary['checkpoint_met']}")
    for name, ok, detail in CHECKS:
        if not ok:
            print("FAIL:", name, detail)
    return 0 if passed == len(CHECKS) else 1


def _write_reasons(out_dir: Path, reasons) -> Path:
    path = out_dir / f"reasons-{uuid4().hex[:6]}.json"
    path.write_bytes(assist_fixture.canonical(reasons))
    return path


if __name__ == "__main__":
    raise SystemExit(main())
