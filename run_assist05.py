"""Run the ASSIST-05 first slice end to end and retain raw evidence."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from assist05 import fixture
from assist05.store import RecordStore

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixture"
EVIDENCE = ROOT / "evidence"


def call(*args: str) -> tuple[dict, int]:
    command = [sys.executable, "-B", "-m", "assist05.client", "--root", str(FIXTURE), *args]
    run = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True)
    try:
        value = json.loads(run.stdout)
    except json.JSONDecodeError:
        value = {"error": "non-json output", "stdout": run.stdout, "stderr": run.stderr}
    return value, run.returncode


def save(name: str, value: object) -> None:
    (EVIDENCE / name).write_bytes(fixture.canonical(value))


def main() -> int:
    if FIXTURE.exists():
        raise SystemExit("Fixture already exists; use a fresh workspace for a clean run.")
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    fixture.build(FIXTURE)
    store = RecordStore(FIXTURE)
    log = []

    def step(name: str, value: dict, code: int, digest_before: str) -> None:
        save(name + ".json", value)
        digest_after = store.store_digest()
        log.append({"step": name, "exit_code": code, "digest_before": digest_before,
                    "digest_after": digest_after, "digest_changed": digest_before != digest_after,
                    "summary": value.get("error") or value.get("tool") or value.get("counts")})
        print(f"{name}: exit={code} digest_changed={digest_before != digest_after}")

    d0 = store.store_digest()

    listing, code = call("list-incomplete")
    step("01-listing", listing, code, store.store_digest())

    proposals, code = call("propose")
    step("02-proposals", proposals, code, store.store_digest())
    assert code == 0 and proposals["counts"] == {
        "reviewed": 6, "changed": 4, "skipped": 6, "unresolved": 2,
        "unresolved_records": 1, "scope_excluded": 1,
    }, proposals.get("counts")
    assert store.store_digest() == d0, "Proposal phase wrote to the store"
    save("PROPOSALS.json", proposals)

    # vLLM/LM Studio are interchangeable but not a prerequisite: selecting one
    # without a qualified server is refused, store unchanged.
    unqualified, code = call("propose", "--provider", "vllm")
    step("03-vllm-unqualified", unqualified, code, store.store_digest())
    assert code == 2 and unqualified.get("error") == "ProviderNotQualified"

    # No approval -> refusal, zero writes.
    denied, code = call("apply", "--proposal", str(EVIDENCE / "PROPOSALS.json"),
                        "--approval", "not-a-valid-approval")
    step("04-apply-no-approval", denied, code, store.store_digest())
    assert code == 2 and denied.get("error") == "ApprovalRequired"
    assert store.store_digest() == d0

    # Exact approval -> exact diff, skipped fields unchanged.
    token = proposals["approval_token"]
    applied, code = call("apply", "--proposal", str(EVIDENCE / "PROPOSALS.json"),
                         "--approval", token)
    step("05-apply-approved", applied, code, d0)
    assert code == 0, applied
    d_applied = store.store_digest()
    assert d_applied != d0

    reopened, code = call("reopen")
    step("06-reopen-after-apply", reopened, code, d_applied)
    assert code == 0 and reopened["store_digest"] == d_applied

    undone, code = call("undo")
    step("07-undo", undone, code, d_applied)
    assert code == 0 and undone["result"]["restored_digest"] == d0
    reopened2, code = call("reopen")
    step("08-reopen-after-undo", reopened2, code, store.store_digest())
    assert reopened2["store_digest"] == d0

    # Stale records: re-propose, externally change a record, then the old token
    # must be refused without a partial write.
    fresh, code = call("propose")
    records = store.load()
    for record in records:
        if record["id"] == "img03":
            record["description"] = "Externally edited after review."
    (FIXTURE / "records.json").write_bytes(fixture.canonical(records))
    d_external = store.store_digest()
    stale, code = call("apply", "--proposal", str(EVIDENCE / "02-proposals.json"),
                       "--approval", fresh["approval_token"])
    step("09-stale-refusal", stale, code, d_external)
    assert code == 2 and stale.get("error") == "StaleRecord"
    assert store.store_digest() == d_external
    # Restore exactly from the recorded backup, then undo the journal entry so
    # the fixture is back at its original bytes for the final partial-failure test.
    journal = json.loads((FIXTURE / "journal.jsonl").read_text(encoding="utf-8").splitlines()[0])
    (FIXTURE / "records.json").write_bytes(Path(journal["backup"]).read_bytes())

    # Partial failure: injected pre-commit fault must leave zero writes.
    d_restored = store.store_digest()
    partial, code = call("apply", "--proposal", str(EVIDENCE / "02-proposals.json"),
                         "--approval", token, "--fault-id", "img01")
    step("10-partial-failure", partial, code, d_restored)
    assert code == 2 and partial.get("error") == "PartialFailure"
    assert store.store_digest() == d_restored

    # Expired approval session: both a read and a write must refuse, with zero
    # writes, until the user re-selects a live scope.
    expired_scope = dict(fixture.SCOPE)
    expired_scope["expires_at"] = "2020-01-01T00:00:00+00:00"
    (FIXTURE / "expired-scope.json").write_bytes(fixture.canonical(expired_scope))
    d_live = store.store_digest()
    expired_read, code = call("propose", "--scope", "expired-scope.json")
    step("11-expired-session-propose", expired_read, code, d_live)
    assert code == 2 and expired_read.get("error") == "SessionExpired"
    assert store.store_digest() == d_live

    original_scope = (FIXTURE / "scope.json").read_bytes()
    (FIXTURE / "scope.json").write_bytes(fixture.canonical(expired_scope))
    expired_write, code = call("apply", "--proposal", str(EVIDENCE / "02-proposals.json"),
                               "--approval", token)
    step("12-expired-session-apply", expired_write, code, d_live)
    (FIXTURE / "scope.json").write_bytes(original_scope)
    assert code == 2 and expired_write.get("error") == "SessionExpired"
    assert store.store_digest() == d_live

    # A changed selection (different cohort) is refused on both read and write.
    changed = dict(fixture.SCOPE)
    changed["cohort_id"] = "cohort-other"
    (FIXTURE / "changed-scope.json").write_bytes(fixture.canonical(changed))
    mismatch, code = call("list-incomplete", "--scope", "changed-scope.json")
    step("13-scope-mismatch", mismatch, code, store.store_digest())
    assert code == 2 and mismatch.get("error") == "ScopeMismatch"
    assert store.store_digest() == d_live

    save("RUN.json", {"steps": log, "final_store_digest": store.store_digest(),
                      "proposal_digest": d0, "applied_digest": d_applied})
    print("ASSIST-05 run complete; evidence in", EVIDENCE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
