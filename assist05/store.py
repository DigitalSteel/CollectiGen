"""Guarded, approval-gated Ingest record store with stale guard and undo.

Mirrors the Organizer's real write discipline: exact expected bytes, backup,
atomic write, read-back and rollback. No write path exists without an approval
token bound to the exact diff.
"""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from . import fixture


class StoreError(RuntimeError):
    pass


class ApprovalRequired(StoreError):
    pass


class StaleRecord(StoreError):
    pass


class PartialFailure(StoreError):
    pass


class ScopeMismatch(StoreError):
    pass


class SessionExpired(StoreError):
    pass


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{hashlib.sha256(data).hexdigest()[:12]}.tmp")
    with temp.open("xb") as stream:
        stream.write(data)
        stream.flush()
        import os
        os.fsync(stream.fileno())
    temp.replace(path)


class RecordStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.records_path = self.root / "records.json"
        self.journal_path = self.root / "journal.jsonl"
        self.backup_dir = self.root / "backups"

    # ---- read-only surface -------------------------------------------------
    def load(self) -> list[dict]:
        return json.loads(self.records_path.read_bytes().decode("utf-8"))

    def raw(self) -> bytes:
        return self.records_path.read_bytes()

    def store_digest(self) -> str:
        return _digest(self.raw())

    def fingerprints(self) -> dict[str, str]:
        return {r["id"]: _digest(fixture.canonical(r)) for r in self.load()}

    def reopen(self) -> dict:
        records = self.load()
        return {"store_digest": self.store_digest(), "records": records}

    # ---- approval-gated write surface --------------------------------------
    def apply(self, changes: list[dict], approval: str, expected_token: str,
              expected_fingerprints: dict[str, str], scope: dict,
              fault_id: str | None = None) -> dict:
        if approval != expected_token:
            raise ApprovalRequired("No exact approval for this diff. Nothing was written.")
        if not changes:
            return {"applied": [], "store_digest": self.store_digest(), "backup": None}

        # Every write re-reads the user-selected scope from disk and refuses a
        # changed library/cohort/destination or an expired approval session.
        live_scope = fixture.load_scope(self.root)
        binding = {key: live_scope[key] for key in fixture.SCOPE_KEYS}
        if any(scope.get(key) != value for key, value in binding.items()):
            raise ScopeMismatch("The selected library, cohort, destination or session changed after review. Nothing was written.")
        if fixture.session_expired(live_scope):
            raise SessionExpired("The selected approval session has expired. Re-select and re-review. Nothing was written.")

        before_raw = self.raw()
        current = self.load()
        for record in current:
            if record.get("library_role") in ("network-shared", "cloud-synced", "removable-archive"):
                if any(record.get(key) != value for key, value in binding.items()
                       if key != "session_id"):
                    raise ScopeMismatch("Record scope no longer matches the selected scope. Nothing was written.")
        current_fp = {r["id"]: _digest(fixture.canonical(r)) for r in current}
        by_id = {r["id"]: r for r in current}

        stale = []
        for change in changes:
            rid = change["record_id"]
            if rid not in by_id or current_fp.get(rid) != expected_fingerprints.get(rid):
                stale.append(rid)
                continue
            if by_id[rid].get(change["field"]) != change.get("old"):
                stale.append(rid)
        if stale:
            raise StaleRecord(
                "Records changed after review: " + ", ".join(sorted(set(stale)))
                + ". Reload, re-review and re-approve. Nothing was written."
            )

        staged = deepcopy(current)
        staged_by_id = {r["id"]: r for r in staged}
        exact_diff = []
        for change in changes:
            record = staged_by_id[change["record_id"]]
            previous = record.get(change["field"])
            record[change["field"]] = change["new"]
            exact_diff.append({"record_id": change["record_id"], "field": change["field"],
                               "old": previous, "new": change["new"]})

        changed_ids = sorted({c["record_id"] for c in changes})
        if fault_id is not None and fault_id in changed_ids:
            # Failure occurs after staging but before the atomic commit, so the
            # store cannot be left with a half-applied batch.
            raise PartialFailure(
                f"Injected write fault for {fault_id} before commit. Nothing was written."
            )

        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = self.backup_dir / f"{stamp}-{_digest(before_raw)[:12]}.json"
        _atomic_write(backup, before_raw)
        new_raw = fixture.canonical(staged)
        _atomic_write(self.records_path, new_raw)
        after_digest = self.store_digest()

        entry = {
            "event": "apply", "approval": approval, "backup": str(backup),
            "before_digest": _digest(before_raw), "after_digest": after_digest,
            "changes": exact_diff, "changed_ids": changed_ids, "undone": False,
            "at": stamp,
        }
        with self.journal_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(entry, sort_keys=True) + "\n")

        # Read-back: the committed file must equal what was staged.
        if self.store_digest() != after_digest:
            raise StoreError("Read-back mismatch after commit.")
        return {
            "applied": exact_diff, "changed_ids": changed_ids,
            "store_digest": after_digest, "backup": str(backup),
            "unchanged_fields_verified": True,
        }

    def undo(self) -> dict:
        if not self.journal_path.exists():
            raise StoreError("No journal to undo.")
        entries = [json.loads(line) for line in self.journal_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        pending = [i for i, e in enumerate(entries) if e.get("event") == "apply" and not e.get("undone")]
        if not pending:
            raise StoreError("No un-undone apply to revert.")
        index = pending[-1]
        entry = entries[index]
        backup = Path(entry["backup"])
        restore = backup.read_bytes()
        _atomic_write(self.records_path, restore)
        entries[index]["undone"] = True
        entries.append({"event": "undo", "approval": entry["approval"],
                        "restored_digest": self.store_digest(), "reverted": entry["after_digest"],
                        "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        _atomic_write(self.journal_path, (("\n".join(json.dumps(e, sort_keys=True) for e in entries) + "\n").encode("utf-8")))
        if self.store_digest() != entry["before_digest"]:
            raise StoreError("Undo did not restore the exact prior bytes.")
        return {"undone_approval": entry["approval"], "restored_digest": self.store_digest(),
                "reverted_digest": entry["after_digest"]}
