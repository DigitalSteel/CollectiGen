"""Run the ASSIST-07/09 acceptance checks against real CLI output.

Produces VERIFICATION.json with per-check results. Every check calls the same
typed client an agent would call; no check is inferred from source inspection.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

from assist05 import fixture as assist_fixture
from assist07 import client as a07_client, fixture as a07_fixture
from assist09 import client as a09_client, fixture as a09_fixture
from assist09.store import GenerateDraftStore

CHECKS: list[dict] = []


def record(name: str, passed: bool, detail: object) -> None:
    CHECKS.append({"check": name, "passed": bool(passed), "detail": detail})
    print(("PASS " if passed else "FAIL ") + name)


def invoke(client, root: Path, *args) -> dict:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = client.main(["--root", str(root), *map(str, args)])
    return json.loads(out.getvalue()) | {"_exit": code}


def write(path: Path, value: dict) -> Path:
    path.write_bytes(assist_fixture.canonical(value))
    return path


def mutated(path: Path, change) -> Path:
    value = json.loads(path.read_bytes().decode("utf-8"))
    change(value)
    return write(path, value)


def main() -> int:
    base = Path(tempfile.mkdtemp(prefix="verify-", dir="evidence"))
    a07 = a07_fixture.build(base / "readiness")
    a09 = a09_fixture.build(base / "compare")
    comparison = write(base / "comparison.json", a09_fixture.qualified_comparison())

    a07_source = a07_fixture.source_digests(a07)
    a07_store = (a07 / "readiness_store.json").read_bytes()
    versions = invoke(a07_client, a07, "versions")
    record("readiness.versions_zero_write",
           versions["_exit"] == 0 and versions["write_count"] == 0
           and versions["version_ids"] == ["coll-v2", "coll-dup", "coll-imbalance"],
           {"version_ids": versions.get("version_ids"), "write_count": versions.get("write_count")})

    review = invoke(a07_client, a07, "review", "--version", "coll-v2")
    record("readiness.review_readback",
           review["_exit"] == 0 and review["write_count"] == 0
           and set(review.get("dimensions", {})) == {"subject", "captions", "coverage", "variation", "split_leakage"}
           and review["collection"]["version_id"] == "coll-v2"
           and review["collection"]["plan_fingerprint"] == a07_fixture.VERSIONS[0]["plan_fingerprint"]
           and review["source_digests"] == a07_source,
           {"tool": review.get("tool"), "state": review.get("state"),
            "dimensions": list(review.get("dimensions", {})),
            "finding_codes": [item["code"] for item in review.get("findings", [])],
            "representative_evidence": len(review.get("representative_evidence", [])),
            "suggested_edits": len(review.get("suggested_edits", [])),
            "revise_route": review.get("revise_route", {}).get("action"),
            "uncertainty": review.get("uncertainty")})

    dup = invoke(a07_client, a07, "review", "--version", "coll-dup")
    imbalance = invoke(a07_client, a07, "review", "--version", "coll-imbalance")
    record("readiness.duplicate_heavy_and_imbalanced",
           dup.get("state") == "revise" and imbalance.get("state") == "revise"
           and "byte_identical_split_groups" in [f["code"] for f in dup.get("findings", [])]
           and any(f["code"].startswith("caption_term_correlation.")
                   for f in imbalance.get("findings", [])),
           {"dup_state": dup.get("state"), "imbalance_state": imbalance.get("state"),
            "dup_codes": [f["code"] for f in dup.get("findings", [])],
            "imbalance_codes": [f["code"] for f in imbalance.get("findings", [])]})

    route = invoke(a07_client, a07, "revise-route", "--version", "coll-dup")
    reopen07 = invoke(a07_client, a07, "reopen")
    record("readiness.explicit_revise_route_and_no_writes",
           route.get("route", {}).get("action") == a07_fixture.REVISION_ACTION
           and reopen07.get("store", {}).get("reviews") == []
           and (a07 / "readiness_store.json").read_bytes() == a07_store,
           {"route": route.get("route"), "store": reopen07.get("store")})

    mutated(a07 / "readiness_collections.json", lambda value: value.update(note="changed"))
    changed07 = invoke(a07_client, a07, "review", "--version", "coll-v2")
    record("readiness.changed_collection_refused",
           changed07.get("error") == "InvalidSource" and changed07.get("write_count") == 0,
           {"error": changed07.get("error")})

    a09_source = a09_fixture.source_digests(a09)
    a09_store = (a09 / "generate_store.json").read_bytes()
    cps = invoke(a09_client, a09, "checkpoints")
    record("compare.dependency_named_not_faked",
           cps["_exit"] == 0 and cps["state"] == "hold"
           and cps["dependency"]["landing_task"] == "t_ba76b631"
           and cps["dependency"]["landing_status"] == "blocked"
           and cps["dependency"]["available_on_dev_main"] is False
           and "No qualified local TRN-08 comparison" in cps["dependency"]["missing_contract"],
           {"state": cps.get("state"), "reason": cps.get("reason"),
            "dependency": cps.get("dependency")})

    abstain = invoke(a09_client, a09, "review", "--checkpoints", "ckpt-fresh-01", "ckpt-resume-02")
    record("compare.abstains_without_qualified_record",
           abstain.get("abstain") is True and abstain.get("reason") == "ComparisonUnavailable"
           and abstain.get("write_count") == 0,
           {"state": abstain.get("state"), "reason": abstain.get("reason"),
            "dependency": abstain.get("dependency", {}).get("missing_contract")})

    compared = invoke(a09_client, a09, "review", "--checkpoints", "ckpt-fresh-01",
                      "ckpt-resume-02", "--comparison", comparison)
    write(base / "review.json", compared)
    record("compare.same_grid_explanations_and_conflicts",
           compared.get("state") == "ready" and compared.get("abstain") is False
           and compared["comparison"]["held_out_identity"] == a09_fixture.held_out_identity(a09_fixture.EVALUATION)
           and all(entry["flexibility"]["on_common_settings"] for entry in compared.get("explanations", []))
           and compared.get("conflicting_evidence")
           and compared["provenance"]["samples_are_real"] is False,
           {"state": compared.get("state"), "winner": compared.get("winner"),
            "explanations": compared.get("explanations"),
            "conflicting_evidence": compared.get("conflicting_evidence")})

    absent = invoke(a09_client, a09, "review", "--checkpoints", "ckpt-fresh-01",
                    "ckpt-other-03", "--comparison", comparison)
    record("compare.absent_samples_abstain",
           "AbsentSamples" in absent.get("abstention_reasons", []) and absent.get("winner") is None,
           {"reasons": absent.get("abstention_reasons")})

    tie_record = write(base / "tie.json", a09_fixture.qualified_comparison())
    def make_tie(value):
        first = dict(value["observations"][0])
        first["checkpoint_id"] = "ckpt-resume-02"
        value["observations"][1] = first
    mutated(tie_record, make_tie)
    tie = invoke(a09_client, a09, "review", "--checkpoints", "ckpt-fresh-01",
                 "ckpt-resume-02", "--comparison", tie_record)
    record("compare.ties_abstain",
           "Tie" in tie.get("abstention_reasons", []) and tie.get("winner") is None,
           {"reasons": tie.get("abstention_reasons")})

    preview = invoke(a09_client, a09, "preview", "--review", base / "review.json",
                     "--checkpoint", "ckpt-fresh-01")
    write(base / "preview.json", preview)
    token = preview.get("approval_token")
    record("compare.preview_zero_write_and_bounded_effects",
           preview.get("write_count") == 0 and len(token or "") == 64
           and preview["binding"]["effects"]["draft_count"] == 1
           and preview["binding"]["effects"]["training_job"] is False
           and preview["binding"]["effects"]["generation_submit"] is False,
           {"effects": preview.get("binding", {}).get("effects"), "token_len": len(token or "")})

    applied = invoke(a09_client, a09, "apply", "--proposal", base / "preview.json", "--approval", token)
    repeated = invoke(a09_client, a09, "apply", "--proposal", base / "preview.json", "--approval", token)
    draft = applied.get("draft", {})
    record("compare.one_approved_draft_then_reuse",
           applied.get("opened") is True and applied.get("write_count") == 1
           and repeated.get("reused") is True and repeated.get("write_count") == 0
           and repeated.get("draft") == draft
           and draft.get("checkpoint_id") == "ckpt-fresh-01",
           {"opened": applied.get("opened"), "first_writes": applied.get("write_count"),
            "reused": repeated.get("reused"), "reuse_writes": repeated.get("write_count"),
            "draft": draft})

    before = (a09 / "generate_store.json").read_bytes()
    mutated(a09 / "checkpoints.json", lambda value: value["checkpoints"][0].update(label="changed"))
    changed = invoke(a09_client, a09, "apply", "--proposal", base / "preview.json", "--approval", token)
    record("compare.changed_checkpoint_does_not_overwrite",
           changed.get("error") == "CheckpointChanged"
           and (a09 / "generate_store.json").read_bytes() == before
           and len(GenerateDraftStore(a09).drafts()) == 1,
           {"error": changed.get("error"), "store_unchanged": (a09 / "generate_store.json").read_bytes() == before})

    reopened = invoke(a09_client, a09, "reopen")
    record("compare.reopen_readback",
           reopened.get("write_count") == 0
           and reopened["store"]["drafts"] == [draft]
           and len(reopened["store"]["applications"]) == 1,
           {"drafts": reopened.get("store", {}).get("drafts"),
            "applications": len(reopened.get("store", {}).get("applications", []))})

    passed = sum(1 for check in CHECKS if check["passed"])
    report = {
        "task": "t_57fd3f47", "checks": CHECKS, "passed": passed, "total": len(CHECKS),
        "all_passed": passed == len(CHECKS),
        "evidence_root": str(base),
        "boundaries": [
            "source-synthetic identities, captions, prompts and settings only",
            "no real library, pixels, model, adapter, vLLM or provider call",
            "TRN-08 landing t_ba76b631 is blocked; no samples fabricated",
            "no install, signing, package build, public push or job start",
            "readiness review and checkpoint comparison are zero-write",
        ],
    }
    (base / "VERIFICATION.json").write_bytes(assist_fixture.canonical(report))
    print(json.dumps({"passed": passed, "total": len(CHECKS),
                      "report": str(base / "VERIFICATION.json")}, indent=2))
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
