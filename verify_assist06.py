"""End-to-end verification of the ASSIST-06 agent surface.

Runs the typed client over a fresh source-synthetic library and goal, checks
the zero-write criteria/candidate/explanation/preview phases, the bounded and
dup-heavy/imbalanced/fit screens, manual-member preservation, the exact
approval-gated membership write with source and collection version rechecks,
and every refusal path.

Usage: python -B verify_assist06.py [output-dir]
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

from assist05 import fixture as assist_fixture
from assist05.store import RecordStore
from assist06 import client, fixture, proposals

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
    return fixture.build(out_dir / f"assist06-verify-{uuid4().hex[:8]}")


def write(out_dir: Path, name: str, value: object) -> Path:
    path = out_dir / f"{name}-{uuid4().hex[:6]}.json"
    path.write_bytes(assist_fixture.canonical(value))
    return path


def main() -> int:
    out_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(tempfile.gettempdir())
    out_dir.mkdir(parents=True, exist_ok=True)
    root = fresh(out_dir)
    store = RecordStore(root)
    original = store.store_digest()

    # ---- typed surface ----------------------------------------------------
    described = cli(root, "describe")
    ids = [a["id"] for a in described["actions"]]
    check("describe publishes six ASSIST-06 typed actions",
          len([i for i in ids if i.startswith("organizer.collection.curate_")]) == 6, str(ids))
    check("all ASSIST-06 actions are typed_tool and qualification_pending",
          all(a["invocation"] == "typed_tool" and a["support_status"] == "qualification_pending"
              for a in described["actions"]
              if a["id"].startswith("organizer.collection.curate_")))

    # ---- criteria restatement --------------------------------------------
    restated = cli(root, "restate")
    check("restate is read-only",
          restated["write_count"] == 0 and store.store_digest() == original)
    check("inclusion, exclusion and diversity criteria are restated",
          len(restated["inclusion"]) == 2 and len(restated["exclusion"]) == 1
          and len(restated["diversity_balance"]) == 2,
          str(restated["inclusion"]) + str(restated["exclusion"]))
    check("criteria id binds the exact goal text",
          restated["goal_sha256"] == assist_fixture.sha256(assist_fixture.canonical(fixture.GOAL_TEXT)))
    criteria_path = write(out_dir, "criteria", restated)
    criteria = proposals.load_criteria(restated)

    bad_goal = cli(root, "restate", "--goal", "No explicit inclusion clause here.")
    check("goal without an inclusion clause is refused", bad_goal["error"] == "InvalidGoal")
    check("invalid goal wrote nothing", store.store_digest() == original)

    # ---- bounded candidate page ------------------------------------------
    page1 = cli(root, "page", "--criteria", str(criteria_path), "--offset", "0", "--limit", "4")
    check("page is read-only", page1["write_count"] == 0 and store.store_digest() == original)
    check("page is bounded and exposes a next offset",
          len(page1["candidates"]) == 4 and page1["next_offset"] == 4
          and page1["total_in_scope"] == 10)
    check("page exposes tags, descriptions, provenance and permitted metadata",
          all({"tags", "description", "provenance", "permitted_metadata"} <=
              set(item["candidate"]) for item in page1["candidates"]))
    check("local-only and unclassified candidates are excluded, not read",
          [x["id"] for x in page1["scope_excluded"]] == ["cand-0011", "cand-0012"])
    page2 = cli(root, "page", "--criteria", str(criteria_path),
                "--offset", str(page1["next_offset"]), "--limit", "6")
    check("pagination reaches the rest of the library without overlap",
          [x["candidate"]["id"] for x in page1["candidates"] + page2["candidates"]] ==
          [f"cand-{n:04d}" for n in range(1, 11)])
    check("page2 has no next offset", page2["next_offset"] is None)

    all_page = cli(root, "page", "--criteria", str(criteria_path), "--offset", "0", "--limit", "50")
    screens = {x["candidate"]["id"]: x["screen"] for x in all_page["candidates"]}
    check("fit candidates are included",
          screens["cand-0001"]["position"] == "include"
          and screens["cand-0003"]["position"] == "include")
    check("duplicate-heavy candidates are flagged",
          screens["cand-0004"]["duplicate"] and screens["cand-0005"]["duplicate"])
    check("low-resolution duplicate candidates are excluded",
          screens["cand-0004"]["position"] == "excluded"
          and screens["cand-0005"]["position"] == "excluded")
    check("conflicting evidence is flagged separately",
          screens["cand-0007"]["conflicting_evidence"] != [])
    check("missing evidence is uncertain, never a negative match",
          screens["cand-0008"]["position"] == "uncertain"
          and screens["cand-0008"]["missing_evidence"] != [])
    check("no candidate screen inspects pixels",
          all(a["pixels_inspected"] is False
              for s in screens.values() for a in s["alignments"]))

    bad_page = cli(root, "page", "--criteria", str(criteria_path), "--offset", "-1", "--limit", "5")
    check("negative offset is refused", bad_page["error"] == "InvalidPage")
    big_page = cli(root, "page", "--criteria", str(criteria_path), "--limit", "51")
    check("over-limit page is refused", big_page["error"] == "InvalidPage")

    # ---- explanation ------------------------------------------------------
    explained = cli(root, "explain", "--criteria", str(criteria_path), "--candidate", "cand-0008")
    check("explain is read-only", explained["write_count"] == 0
          and store.store_digest() == original)
    check("uncertain explanation names missing evidence without pixels",
          explained["explanation"]["position"] == "uncertain"
          and explained["explanation"]["missing_evidence_is_not_a_negative_match"]
          and all(a["pixels_inspected"] is False for a in explained["screen"]["alignments"]))
    fit_explain = cli(root, "explain", "--criteria", str(criteria_path), "--candidate", "cand-0001")
    check("fit explanation cites matched terms",
          fit_explain["explanation"]["position"] == "include"
          and any(a["matched_terms"] for a in fit_explain["explanation"]["basis"]))
    local_explain = cli(root, "explain", "--criteria", str(criteria_path), "--candidate", "cand-0011")
    check("Local Only explanation is refused", local_explain["error"] == "LocalOnlyNotRead")
    unknown = cli(root, "explain", "--criteria", str(criteria_path), "--candidate", "cand-nope")
    check("unknown candidate is refused", unknown["error"] == "UnknownCandidate")

    # ---- membership diff preview -----------------------------------------
    preview = cli(root, "preview", "--criteria", str(criteria_path),
                  "--collection", "coll-synthetic-01")
    check("preview is read-only",
          preview["write_count"] == 0 and store.store_digest() == original)
    check("preview binds its approval token to source and collection versions",
          preview["expected_versions"]["source_version"] == fixture.SOURCE_VERSION
          and preview["expected_versions"]["collection_version"] == fixture.COLLECTION_VERSION
          and len(preview["approval_token"]) == 64)
    check("manually retained member is preserved",
          {"id": "cand-0009", "reason": "manually retained member"} in
          [{"id": p["id"], "reason": p["reason"]} for p in preview["preserved_members"]]
          and "cand-0009" in preview["final_members"])
    check("unrelated member outside the library is preserved",
          any(p["reason"] == "unrelated member outside this library" for p in preview["preserved_members"]))
    check("duplicates and conflicting evidence are flagged in the preview",
          "cand-0004" in preview["duplicate_flags"] and "cand-0005" in preview["duplicate_flags"]
          and "cand-0007" in preview["conflict_flags"])
    check("coverage gaps and imbalance are reported",
          isinstance(preview["coverage_gaps"], list)
          and isinstance(preview["imbalance_flags"], list))
    check("only the membership field would be written",
          [c["field"] for c in preview["approved_diff"]] == ["members"])
    proposal_path = write(out_dir, "proposal", preview)

    # ---- apply refusals ---------------------------------------------------
    wrong = cli(root, "apply", "--proposal", str(proposal_path), "--approval", "wrong-token")
    check("wrong approval is refused", wrong["error"] == "ApprovalRequired")
    check("wrong approval wrote nothing", store.store_digest() == original)

    # Stale source version: bump the immutable library between review and apply.
    lib_path = root / "library.json"
    lib = json.loads(lib_path.read_bytes().decode("utf-8"))
    lib["source_version"] = "lib-src-v4"
    lib_path.write_bytes(assist_fixture.canonical(lib))
    stale_src = cli(root, "apply", "--proposal", str(proposal_path),
                    "--approval", preview["approval_token"])
    check("stale source version is refused before commit",
          stale_src["error"] == "StaleVersion" and store.store_digest() == original)
    lib["source_version"] = fixture.SOURCE_VERSION
    lib_path.write_bytes(assist_fixture.canonical(lib))

    # Stale collection version: edit the reviewed collection record in the store.
    records = store.load()
    for record in records:
        if record["id"] == "coll-synthetic-01":
            record["collection_version"] = "coll-v3"
    (root / "records.json").write_bytes(assist_fixture.canonical(records))
    stale_coll = cli(root, "apply", "--proposal", str(proposal_path),
                     "--approval", preview["approval_token"])
    check("stale collection version is refused before commit",
          stale_coll["error"] == "StaleVersion"
          and any(r.get("collection_version") == "coll-v3" for r in store.load()))
    for record in records:
        if record["id"] == "coll-synthetic-01":
            record["collection_version"] = fixture.COLLECTION_VERSION
    (root / "records.json").write_bytes(assist_fixture.canonical(records))
    check("restoring the collection version restores the pre-image digest",
          store.store_digest() == original)

    # Hand-edited membership diff cannot redirect a write.
    tampered = json.loads(json.dumps(preview))
    tampered["approved_diff"] = [{"record_id": "coll-synthetic-01",
                                  "field": "manually_retained", "old": [], "new": []}]
    tampered_path = write(out_dir, "tampered", tampered)
    forbidden = cli(root, "apply", "--proposal", str(tampered_path),
                    "--approval", tampered["approval_token"])
    check("non-membership write target is refused",
          forbidden["error"] == "ForbiddenMembershipTarget"
          and store.store_digest() == original)

    # ---- approved apply and read-back ------------------------------------
    applied = cli(root, "apply", "--proposal", str(proposal_path),
                  "--approval", preview["approval_token"])
    check("approved apply writes once with a version recheck",
          applied["result"]["store_digest"] != original
          and applied["version_recheck"]["verified_before_commit"]
          and applied["result"]["backup"])
    reopened = cli(root, "reopen")
    final_collection = next(r for r in reopened["records"]
                            if r["id"] == "coll-synthetic-01")
    check("read-back membership equals the reviewed final membership",
          final_collection["members"] == preview["final_members"])
    check("manually retained member survives the committed write",
          "cand-0009" in final_collection["members"])
    check("no duplicate identity was admitted",
          "cand-0004" not in final_collection["members"]
          and "cand-0005" not in final_collection["members"])

    undone = cli(root, "undo")
    check("undo restores the exact prior bytes",
          undone["result"]["restored_digest"] == original)
    reopened2 = cli(root, "reopen")
    before_coll = next(r for r in reopened2["records"] if r["id"] == "coll-synthetic-01")
    check("undo restores the original membership", before_coll["members"] ==
          ["cand-external-legacy", "cand-0010", "cand-0007", "cand-0009"])

    # ---- new collection ---------------------------------------------------
    fresh_preview = cli(root, "preview", "--criteria", str(criteria_path),
                        "--collection", "coll-synthetic-02")
    check("a fresh named collection previews additions with no removals",
          fresh_preview["current_members"] == [] and fresh_preview["removed"] == []
          and fresh_preview["added"] != [])
    fresh_path = write(out_dir, "freshproposal", fresh_preview)
    fresh_applied = cli(root, "apply", "--proposal", str(fresh_path),
                        "--approval", fresh_preview["approval_token"])
    check("fresh collection apply writes through the same approval-gated store",
          fresh_applied["result"]["store_digest"] != original)
    fresh_reopen = cli(root, "reopen")
    fresh_coll = next(r for r in fresh_reopen["records"] if r["id"] == "coll-synthetic-02")
    check("fresh collection reads back with the reviewed membership",
          fresh_coll["members"] == fresh_preview["final_members"])

    failed = [name for name, ok, _ in CHECKS if not ok]
    for name, ok, detail in CHECKS:
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not ok else ""))
    print(f"\n{len(CHECKS) - len(failed)}/{len(CHECKS)} checks passed")
    (out_dir / "ASSIST06_VERIFICATION.json").write_bytes(assist_fixture.canonical({
        "checks": [{"name": n, "passed": ok, "detail": d} for n, ok, d in CHECKS],
        "passed": len(CHECKS) - len(failed), "total": len(CHECKS),
        "fixture": str(root), "source_synthetic": True,
    }))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
