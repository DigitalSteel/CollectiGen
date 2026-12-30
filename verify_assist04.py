"""End-to-end verification of the ASSIST-04 agent surface.

Runs the typed client over a fresh source-synthetic collection version, checks
that listing/preview/verification/cancellation/reopen are zero-write and open no
draft, then checks the exact approval-gated single draft open, idempotent
reuse, exact draft verification, preserved source and every refusal path.

Usage: python -B verify_assist04.py [output-dir]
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
from assist04 import client, fixture, proposals
from assist04.store import TrainDraftStore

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


def fresh(out_dir: Path, name: str) -> Path:
    return fixture.build(out_dir / f"assist04-{name}-{uuid4().hex[:8]}")


def write(out_dir: Path, name: str, value: object) -> Path:
    path = out_dir / f"{name}.json"
    path.write_bytes(assist_fixture.canonical(value))
    return path


def main() -> int:
    out_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(tempfile.gettempdir())
    out_dir.mkdir(parents=True, exist_ok=True)
    root = fresh(out_dir, "verify")
    store = TrainDraftStore(root)
    original = store.store_digest()
    source_before = fixture.source_digests(root)

    # ---- typed surface ----------------------------------------------------
    described = cli(root, "describe")
    ids = [action["id"] for action in described["actions"]]
    check("describe publishes six ASSIST-04 typed actions",
          len([i for i in ids if i.startswith("organizer.train.prepare_")]) == 6, str(ids))
    check("all ASSIST-04 actions are typed_tool and qualification_pending",
          all(action["invocation"] == "typed_tool" and action["support_status"] == "qualification_pending"
              for action in described["actions"]
              if action["id"].startswith("organizer.train.prepare_")))

    # ---- selectable versions ---------------------------------------------
    versions = cli(root, "versions")
    write(out_dir, "VERSIONS", versions)
    check("versions is read-only",
          versions["write_count"] == 0 and store.store_digest() == original)
    check("two synthetic versions are selectable with one current",
          versions["version_ids"] == ["coll-v1", "coll-v2"]
          and [v["status"] for v in versions["versions"]] == ["superseded", "reviewed-current"],
          str(versions["version_ids"]))
    check("current version exposes exact collection identity",
          versions["versions"][1]["collection"]["collection_version"] == "coll-v2"
          and versions["versions"][1]["candidate_count"] == 5)
    check("Train availability is reported synthetically",
          versions["train"]["installed"] is True
          and versions["train"]["component_id"] == fixture.TRAIN_COMPONENT)

    # ---- handoff preview --------------------------------------------------
    preview = cli(root, "preview", "--version", "coll-v2")
    write(out_dir, "PREVIEW", preview)
    check("preview reads back for one synthetic collection version",
          preview["_exit"] == 0 and preview["state"] == "ready"
          and preview["selected_version"]["version_id"] == "coll-v2", str(preview)[:300])
    check("preview is zero-write and opens no draft",
          preview["write_count"] == 0 and store.store_digest() == original
          and store.drafts() == [])
    check("preview shows scope binding and destination owner",
          set(preview["scope"]) == set(assist_fixture.SCOPE_KEYS)
          and preview["destination"]["owner"] == fixture.TRAIN_REVIEW_OWNER)
    check("preview shows all prerequisite checks ok",
          len(preview["prerequisites"]) == 6
          and all(item["status"] == "ok" for item in preview["prerequisites"]),
          str(preview["prerequisites"]))
    check("effects include exactly one draft and no install/job start",
          preview["effects"]["draft_count"] == 1
          and preview["effects"]["source_writes"] == 0
          and preview["effects"]["install"] is False
          and preview["effects"]["job_start"] is False
          and preview["effects"]["worker_launch"] is False
          and preview["effects"]["pixels_inspected"] is False)
    check("preview binds an exact approval token and draft id",
          len(preview["approval_token"]) == 64 and len(preview["expected_draft_id"]) == 38
          and preview["expected_draft_id"].startswith("draft."))
    check("preview source digests match the fixture",
          preview["source_digests"] == source_before
          and preview["source_fingerprint"] == fixture.source_fingerprint(root))
    proposal_path = write(out_dir, "proposal", preview)

    stale_version = cli(root, "preview", "--version", "coll-v1")
    check("superseded version preview is refused", stale_version["error"] == "StaleVersion")
    no_version = cli(root, "preview")
    check("preview without an explicit version is refused", no_version["error"] == "UnknownVersion")
    check("refused previews wrote nothing",
          store.store_digest() == original and store.drafts() == [])

    # ---- apply refusals ---------------------------------------------------
    wrong = cli(root, "apply", "--proposal", str(proposal_path), "--approval", "wrong-token")
    check("wrong approval is refused", wrong["error"] == "ApprovalRequired")
    forbidden = dict(preview)
    forbidden["requested_effects"] = {"install": True}
    forbidden_path = write(out_dir, "forbidden", forbidden)
    forbidden_result = cli(root, "apply", "--proposal", str(forbidden_path),
                           "--approval", preview["approval_token"])
    check("install/job-start effects are refused",
          forbidden_result["error"] == "ForbiddenEffect")

    scope_path = root / "scope.json"
    scope_raw = scope_path.read_bytes()
    scope = json.loads(scope_raw.decode("utf-8"))
    scope["destination_id"] = "dest-changed"
    scope_path.write_bytes(assist_fixture.canonical(scope))
    changed_scope = cli(root, "apply", "--proposal", str(proposal_path),
                        "--approval", preview["approval_token"])
    check("changed scope is refused before commit", changed_scope["error"] == "ScopeMismatch")
    scope_path.write_bytes(scope_raw)

    scope = json.loads(scope_raw.decode("utf-8"))
    scope["expires_at"] = "2000-01-01T00:00:00+00:00"
    scope_path.write_bytes(assist_fixture.canonical(scope))
    expired = cli(root, "apply", "--proposal", str(proposal_path),
                  "--approval", preview["approval_token"])
    check("expired approval session is refused", expired["error"] == "SessionExpired")
    scope_path.write_bytes(scope_raw)

    collections_path = root / "collections.json"
    collections_raw = collections_path.read_bytes()
    collections = json.loads(collections_raw.decode("utf-8"))
    collections["note"] = "changed after review"
    collections_path.write_bytes(assist_fixture.canonical(collections))
    stale_source = cli(root, "apply", "--proposal", str(proposal_path),
                       "--approval", preview["approval_token"])
    check("stale source is refused before commit", stale_source["error"] == "StaleVersion")
    collections_path.write_bytes(collections_raw)
    check("restoring the source restores the pre-image digest",
          source_before == fixture.source_digests(root))

    # Missing Train: a separate fixture whose availability flag is off.
    no_train_root = fresh(out_dir, "no-train")
    train_path = no_train_root / "train.json"
    train = json.loads(train_path.read_bytes().decode("utf-8"))
    train["installed"] = False
    train_path.write_bytes(assist_fixture.canonical(train))
    no_train_store = TrainDraftStore(no_train_root)
    no_train_digest = no_train_store.store_digest()
    train_preview = cli(no_train_root, "preview", "--version", "coll-v2")
    write(out_dir, "NO_TRAIN", train_preview)
    check("missing Train preview holds with a Manager setup route",
          train_preview["state"] == "hold" and train_preview["reason"] == "TrainMissing"
          and train_preview["route"]["action"] == fixture.MANAGER_SETUP_ACTION
          and train_preview["approval_token"] is None, str(train_preview)[:300])
    check("missing Train preview wrote nothing",
          no_train_store.store_digest() == no_train_digest
          and no_train_store.drafts() == [])
    missing = cli(no_train_root, "apply", "--proposal", str(proposal_path),
                  "--approval", preview["approval_token"])
    check("apply with Train missing routes to Manager setup",
          missing["error"] == "TrainMissing"
          and missing["route"]["component_id"] == fixture.MANAGER_COMPONENT,
          str(missing)[:200])
    check("missing Train opened no draft", TrainDraftStore(no_train_root).drafts() == [])

    # Cancellation: a separate fixture where the user cancels before approval.
    cancel_root = fresh(out_dir, "cancel")
    cancel_store = TrainDraftStore(cancel_root)
    cancel_digest = cancel_store.store_digest()
    cancelled = cli(cancel_root, "cancel", "--proposal", str(proposal_path))
    write(out_dir, "CANCELLED", cancelled)
    check("cancel records a receipt with no draft and no store write",
          cancelled["state"] == "cancelled" and cancelled["draft_count"] == 0
          and cancelled["write_count"] == 0 and cancelled["source_writes"] == 0
          and cancel_store.store_digest() == cancel_digest)
    cancelled_apply = cli(cancel_root, "apply", "--proposal", str(proposal_path),
                          "--approval", preview["approval_token"])
    check("apply after cancellation is refused",
          cancelled_apply["error"] == "Cancelled"
          and TrainDraftStore(cancel_root).drafts() == [])
    check("all refusals left the main store untouched",
          store.store_digest() == original and store.drafts() == [])

    # ---- approved apply and idempotent reuse ------------------------------
    applied = cli(root, "apply", "--proposal", str(proposal_path),
                  "--approval", preview["approval_token"])
    write(out_dir, "APPLIED", applied)
    check("approved apply opens exactly one draft",
          applied["_exit"] == 0 and applied["opened"] is True
          and applied["write_count"] == 1 and applied["draft"]["draft_id"] == preview["expected_draft_id"]
          and applied["store_digest"] != original, str(applied)[:300])
    check("apply carries the exact source snapshot",
          applied["draft"]["source_snapshot"]["collections_sha256"] == source_before["collections.json"]
          and applied["draft"]["source_fingerprint"] == preview["source_fingerprint"]
          and applied["source_preserved"] is True)
    check("apply records a version recheck and backup",
          applied["version_recheck"]["verified_before_commit"] is True
          and bool(applied["backup"]))
    check("apply did not write source or install Train",
          fixture.source_digests(root) == source_before
          and json.loads((root / "train.json").read_bytes().decode("utf-8"))["installed"] is True)

    repeated = cli(root, "apply", "--proposal", str(proposal_path),
                   "--approval", preview["approval_token"])
    check("repeated approval reuses the one draft without a write",
          repeated["opened"] is False and repeated["reused"] is True
          and repeated["write_count"] == 0
          and repeated["draft"]["draft_id"] == applied["draft"]["draft_id"]
          and repeated["store_digest"] == applied["store_digest"]
          and len(store.drafts()) == 1, str(repeated)[:200])

    # ---- verify exact draft on arrival ------------------------------------
    draft_id = applied["draft"]["draft_id"]
    verified = cli(root, "verify", "--draft-id", draft_id)
    write(out_dir, "VERIFIED", verified)
    check("exact draft verifies on arrival",
          verified["verified"] is True and verified["exact_draft_verified"] is True
          and verified["fingerprint_recomputed"] == applied["draft"]["fingerprint"],
          str(verified)[:300])
    check("handoff opened exactly once",
          verified["handoff_count"] == 1 and verified["handoff_opened_once"] is True)
    check("source is preserved after arrival",
          verified["source_preserved"] is True and verified["source_digests"] == source_before)
    check("verification is read-only",
          verified["write_count"] == 0 and store.store_digest() == applied["store_digest"])
    unknown_draft = cli(root, "verify", "--draft-id", "draft." + "0" * 32)
    check("unknown draft id is refused", unknown_draft["error"] == "NoDraft")

    store_raw = store.raw()
    tampered = store.load()
    tampered["drafts"][0]["goal"] = "changed after arrival"
    store_path = root / "train_store.json"
    store_path.write_bytes(assist_fixture.canonical(tampered))
    mismatched = cli(root, "verify", "--draft-id", draft_id)
    check("tampered draft fails exact verification without a write",
          mismatched["verified"] is False and mismatched["exact_draft_verified"] is False
          and mismatched["write_count"] == 0)
    store_path.write_bytes(store_raw)

    # ---- reopen and undo --------------------------------------------------
    reopened = cli(root, "reopen")
    check("reopen reads back the exact draft and handoff",
          len(reopened["drafts"]) == 1 and len(reopened["handoffs"]) == 1
          and reopened["drafts"][0]["fingerprint"] == applied["draft"]["fingerprint"]
          and reopened["source_fingerprint"] == preview["source_fingerprint"])
    undone = cli(root, "undo")
    check("undo restores the exact prior bytes",
          undone["restored_digest"] == original and store.drafts() == [])
    after_undo = cli(root, "status")
    check("status confirms zero drafts after undo",
          after_undo["draft_count"] == 0 and after_undo["handoff_count"] == 0)

    passed = sum(1 for _, ok, _ in CHECKS if ok)
    print(f"ASSIST-04 checks: {passed}/{len(CHECKS)} PASS")
    for name, ok, detail in CHECKS:
        if not ok:
            print(f"FAIL: {name} :: {detail}")
    print(f"preview artifact: {out_dir / 'PREVIEW.json'}")
    print(f"applied artifact: {out_dir / 'APPLIED.json'}")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
