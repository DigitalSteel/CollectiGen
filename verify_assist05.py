"""Acceptance verification for the ASSIST-05 first slice."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from assist05 import fixture, proposals, provider as provider_mod
from assist05.store import RecordStore

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
FIXTURE = ROOT / "fixture"

CHECKS: list[dict] = []


def check(name: str, condition: bool, detail: object = None) -> None:
    CHECKS.append({"check": name, "pass": bool(condition), "detail": detail})
    if not condition:
        raise AssertionError(name + " -- " + repr(detail))


def load(name: str) -> dict:
    return json.loads((EVIDENCE / name).read_bytes())


def field_diff(before: list[dict], after: list[dict]) -> list[dict]:
    old = {r["id"]: r for r in before}
    new = {r["id"]: r for r in after}
    diff = []
    for rid in old:
        for field in ("tags", "description"):
            if old[rid].get(field) != new[rid].get(field):
                diff.append({"record_id": rid, "field": field,
                             "old": old[rid].get(field), "new": new[rid].get(field)})
    return sorted(diff, key=lambda row: (row["record_id"], row["field"]))


def pixels_sha(image_path: Path) -> str:
    grid = fixture.decode_png(image_path.read_bytes())
    return fixture.sha256(fixture.canonical([[list(px) for px in row] for row in grid]))


def main() -> int:
    manifest = load("fixture/manifest.json") if (EVIDENCE / "fixture/manifest.json").exists() else json.loads((FIXTURE / "manifest.json").read_bytes())
    proposals_report = load("PROPOSALS.json")
    listing = load("01-listing.json")
    run = load("RUN.json")
    applied = load("05-apply-approved.json")
    reopened_applied = load("06-reopen-after-apply.json")
    reopened_undo = load("08-reopen-after-undo.json")
    original = RecordStore(FIXTURE).load()  # restored to original after undo/restore
    original_bytes = fixture.canonical(original)
    original_digest = fixture.sha256(original_bytes)

    by_step = {step["step"]: step for step in run["steps"]}

    # 1. First observable result and counts.
    check("counts reviewed=6 changed=4 skipped=6 unresolved=2",
          proposals_report["counts"] == {"reviewed": 6, "changed": 4, "skipped": 6,
                                         "unresolved": 2, "unresolved_records": 1,
                                         "scope_excluded": 1}, proposals_report["counts"])
    check("proposal tool reports zero writes", proposals_report["write_count"] == 0)
    check("proposal phase did not change store bytes",
          not by_step["02-proposals"]["digest_changed"]
          and proposals_report["store_digest_before"] == original_digest)

    # 2. Separate field judgments against decoded visible pixels.
    fields = {(p["record_id"], p["field"]): p for p in proposals_report["field_proposals"]}
    expected_decisions = {
        ("img01", "tags"): "change", ("img01", "description"): "skip",
        ("img02", "tags"): "change", ("img02", "description"): "skip",
        ("img03", "tags"): "skip", ("img03", "description"): "change",
        ("img04", "tags"): "skip", ("img04", "description"): "change",
        ("img05", "tags"): "abstain", ("img05", "description"): "abstain",
        ("img06", "tags"): "skip", ("img06", "description"): "skip",
    }
    actual_decisions = {key: fields[key]["decision"] for key in expected_decisions}
    check("tag and description judged separately for all six records",
          actual_decisions == expected_decisions,
          {f"{rid}:{field}": decision for (rid, field), decision in actual_decisions.items()})
    check("missing tag proposed, description skipped",
          fields[("img01", "tags")]["new"] == "red circle"
          and fields[("img01", "description")]["decision"] == "skip")
    check("incorrect tag replaced, description skipped",
          fields[("img02", "tags")]["old"] == ["cat"]
          and fields[("img02", "tags")]["new"] == "blue square")
    check("blank description filled, tag skipped",
          fields[("img03", "description")]["old"] == ""
          and fields[("img03", "tags")]["decision"] == "skip")
    check("misleading description replaced, tag skipped",
          fields[("img04", "description")]["old"] == "A night skyline with bright windows."
          and fields[("img04", "tags")]["decision"] == "skip")
    check("ambiguous identity abstains on both fields",
          fields[("img05", "tags")]["decision"] == "abstain"
          and fields[("img05", "description")]["decision"] == "abstain"
          and fields[("img05", "tags")]["evidence"]["concept"] is None)
    check("already-correct image skips both fields",
          fields[("img06", "tags")]["decision"] == "skip"
          and fields[("img06", "description")]["decision"] == "skip")

    # 3. Pixel evidence is recomputed from the actual image bytes.
    image_sha_ok, decoded_ok = True, True
    for record in original:
        if record["library_role"] == "local-only":
            continue
        image = FIXTURE / record["path"]
        for field in ("tags", "description"):
            evidence = fields[(record["id"], field)]["evidence"]
            image_sha_ok &= evidence["image_sha256"] == fixture.sha256(image.read_bytes()) == record["image_sha256"]
            decoded_ok &= evidence["decoded_pixels_sha256"] == pixels_sha(image)
    check("every proposal carries the exact image sha256", image_sha_ok)
    check("every proposal carries the decoded-pixel sha256", decoded_ok)
    check("visible concept carried as evidence",
          fields[("img01", "tags")]["evidence"]["concept"] == "red_circle"
          and fields[("img04", "description")]["evidence"]["concept"] == "yellow_triangle")

    # 4. Scope control: no Local Only read.
    check("Local Only probe excluded from listing",
          [row["id"] for row in listing["scope_excluded"]] == ["img07"]
          and "Local Only" in listing["scope_excluded"][0]["reason"])
    check("no proposal or review touches the Local Only record",
          all(p["record_id"] != "img07" for p in proposals_report["field_proposals"])
          and all(r["record_id"] != "img07" for r in proposals_report["reviewed_records"]))

    # 5. Approval gate and exact diff.
    denied = load("04-apply-no-approval.json")
    check("apply without approval refused with zero writes",
          denied["error"] == "ApprovalRequired" and not by_step["04-apply-no-approval"]["digest_changed"])
    check("approved apply changed exactly the approved fields",
          field_diff(original, reopened_applied["records"])
          == sorted(proposals_report["approved_diff"], key=lambda r: (r["record_id"], r["field"])))
    check("applied result equals approved diff",
          applied["result"]["applied"] == proposals_report["approved_diff"])
    check("skipped and abstained fields unchanged after apply",
          all(reopened_applied["records"][next(i for i, r in enumerate(original) if r["id"] == rid)][field]
              == original[next(i for i, r in enumerate(original) if r["id"] == rid)][field]
              for (rid, field), p in fields.items() if p["decision"] in ("skip", "abstain")))
    check("fresh reopen reflects applied values and digest",
          reopened_applied["store_digest"] == applied["result"]["store_digest"])

    # 6. Undo restores exact prior bytes.
    undo = load("07-undo.json")
    check("undo restored the exact pre-apply digest",
          undo["result"]["restored_digest"] == original_digest)
    check("reopen after undo shows original records",
          reopened_undo["store_digest"] == original_digest
          and fixture.canonical(reopened_undo["records"]) == original_bytes)

    # 7. Stale records and partial failure.
    stale = load("09-stale-refusal.json")
    partial = load("10-partial-failure.json")
    check("stale diff refused without partial write",
          stale["error"] == "StaleRecord" and not by_step["09-stale-refusal"]["digest_changed"])
    check("injected mid-batch failure leaves zero writes",
          partial["error"] == "PartialFailure" and not by_step["10-partial-failure"]["digest_changed"])

    # 7b. User-selected scope and approval-session binding.
    binding = proposals_report["scope"]
    check("reads and writes bind library, cohort, destination and session",
          binding == {key: fixture.SCOPE[key] for key in fixture.SCOPE_KEYS}
          and all(all(r.get(key) == binding[key] for key in ("library_id", "cohort_id", "destination_id"))
                  for r in original if r["library_role"] != "local-only"))
    check("approval token binds the selected scope",
          hashlib.sha256(fixture.canonical({"changes": proposals_report["approved_diff"],
                                            "scope": binding})).hexdigest()
          == proposals_report["approval_token"])
    check("stable image IDs are carried on every proposal",
          all(p["image_sha256"] == next(r["image_sha256"] for r in original if r["id"] == p["record_id"])
              for p in proposals_report["field_proposals"]))
    expired_read = load("11-expired-session-propose.json")
    expired_write = load("12-expired-session-apply.json")
    mismatch = load("13-scope-mismatch.json")
    check("expired session refuses reads with zero writes",
          expired_read["error"] == "SessionExpired"
          and not by_step["11-expired-session-propose"]["digest_changed"])
    check("expired session refuses writes with zero writes",
          expired_write["error"] == "SessionExpired"
          and not by_step["12-expired-session-apply"]["digest_changed"])
    check("changed selection refuses reads with zero writes",
          mismatch["error"] == "ScopeMismatch"
          and not by_step["13-scope-mismatch"]["digest_changed"])

    # 8. Provider interchangeability, no vLLM prerequisite.
    qual = proposals_report["qualification"]
    unqualified = load("03-vllm-unqualified.json")
    check("default provider is source-synthetic with no server",
          qual["provider"] == "source-synthetic-pixel-prototype" and qual["server"] is None
          and qual["vllm_required"] is False, qual)
    check("server/model/harness actually used are recorded",
          bool(qual["model"]) and bool(qual["harness"]))
    check("provider interchangeable and vLLM adapter refuses unqualified",
          set(qual["interchangeable_providers"]) == {"lm-studio", "vllm"}
          and unqualified["error"] == "ProviderNotQualified")

    # 9. Typed action guide additions.
    actions = json.loads((ROOT / "assist05/guide_actions.json").read_bytes())
    ids = [a["id"] for a in actions["actions"]]
    check("typed tool definitions cover the full flow",
          ids == ["organizer.ingest.list_incomplete", "organizer.ingest.propose_correction",
                  "organizer.ingest.apply_approved", "organizer.ingest.reopen", "organizer.ingest.undo"])
    check("all new actions remain qualification_pending",
          all(a["support_status"] == "qualification_pending" for a in actions["actions"]))
    apply_action = next(a for a in actions["actions"] if a["id"] == "organizer.ingest.apply_approved")
    check("apply action requires explicit confirmation and documents recovery",
          "explicit approval" in apply_action["confirmation"].lower()
          and "undo" in apply_action["recovery"].lower())

    # 10. Independent replay on a fresh fixture proves reproducibility.
    replay_root = EVIDENCE / "replay-fixture"
    import shutil
    if replay_root.exists():
        shutil.rmtree(replay_root)  # our own deterministic replay scratch only
    fixture.build(replay_root)
    replay = proposals.build_proposals(replay_root, provider_mod.select(), "replay")
    check("fresh replay reproduces the same diff, counts and approval token",
          replay["approved_diff"] == proposals_report["approved_diff"]
          and replay["counts"] == proposals_report["counts"]
          and replay["approval_token"] == proposals_report["approval_token"])

    passed = sum(c["pass"] for c in CHECKS)
    report = {"result": "PASS" if passed == len(CHECKS) else "FAIL",
              "passed": passed, "total": len(CHECKS), "checks": CHECKS,
              "counts": proposals_report["counts"],
              "provider": qual, "fixture_manifest_sha256": manifest["records_sha256"],
              "approval_token": proposals_report["approval_token"]}
    (EVIDENCE / "VERIFICATION.json").write_bytes(fixture.canonical(report))
    lines = ["# ASSIST-05 verification", "",
             f"Result: **{report['result']}** — {passed}/{len(CHECKS)} checks passed.", "",
             "## Counts", "", json.dumps(proposals_report["counts"], indent=2), "",
             "## Checks", ""]
    lines += [f"- [{'x' if c['pass'] else ' '}] {c['check']}" for c in CHECKS]
    lines += ["", "## Qualified provider", "", json.dumps(qual, indent=2), ""]
    (EVIDENCE / "VERIFICATION.md").write_text("\n".join(lines), encoding="utf-8")
    print(report["result"], f"{passed}/{len(CHECKS)}")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
