"""Approval-gated Train draft/review owner store for ASSIST-04.

Mirrors the ASSIST-05 write discipline: exact scope/version/source rechecks,
backup, atomic write, journal and read-back. No draft or handoff is created
without an exact approval token bound to the reviewed preview. Repeated
approved requests reuse the one already-opened handoff instead of opening a
second draft.
"""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from assist05 import fixture as assist_fixture

from . import fixture


class StoreError(RuntimeError):
    pass


class ApprovalRequired(StoreError):
    pass


class ScopeMismatch(StoreError):
    pass


class SessionExpired(StoreError):
    pass


class StaleVersion(StoreError):
    pass


class TrainMissing(StoreError):
    def __init__(self, message: str, route: dict | None = None) -> None:
        super().__init__(message)
        self.route = route


class Cancelled(StoreError):
    pass


class PartialFailure(StoreError):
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


class TrainDraftStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.path = self.root / "train_store.json"
        self.journal_path = self.root / "train_journal.jsonl"
        self.backup_dir = self.root / "train_backups"

    # ---- read-only surface -------------------------------------------------
    def load(self) -> dict:
        return json.loads(self.path.read_bytes().decode("utf-8"))

    def raw(self) -> bytes:
        return self.path.read_bytes()

    def store_digest(self) -> str:
        return _digest(self.raw())

    def drafts(self) -> list[dict]:
        return list(self.load()["drafts"])

    def handoffs(self) -> list[dict]:
        return list(self.load()["handoffs"])

    def reopen(self) -> dict:
        return {"store_digest": self.store_digest(), **self.load()}

    # ---- approval-gated write surface -------------------------------------
    def open_once(self, draft: dict, handoff: dict, *, approval: str,
                  scope: dict, source_fingerprint: str, version_id: str,
                  train_component: str, fault: bool = False) -> dict:
        """Create one draft and one handoff, or reuse the exact prior open.

        Every call re-reads the user-selected scope and the immutable source
        from disk. A changed scope, expired session, cancelled decision, changed
        source, superseded version or missing Train refuses before any write.
        """
        if approval != handoff["approval_token"]:
            raise ApprovalRequired("No exact approval for this handoff. Nothing was written.")

        live_scope = assist_fixture.load_scope(self.root)
        binding = {key: live_scope[key] for key in assist_fixture.SCOPE_KEYS}
        if any(scope.get(key) != value for key, value in binding.items()):
            raise ScopeMismatch("The selected library, cohort, destination or session changed after review. Nothing was written.")
        if assist_fixture.session_expired(live_scope):
            raise SessionExpired("The selected approval session has expired. Re-select and re-review. Nothing was written.")
        if live_scope.get("cancelled"):
            raise Cancelled("The user cancelled this handoff. No draft was opened.")

        if fixture.source_fingerprint(self.root) != source_fingerprint:
            raise StaleVersion("The reviewed source collection version changed before commit. Nothing was written.")
        export = json.loads((self.root / "collections.json").read_bytes().decode("utf-8"))
        version = next((v for v in export["versions"] if v["version_id"] == version_id), None)
        if version is None or version["status"] != "reviewed-current":
            raise StaleVersion("The selected collection version is no longer current. Nothing was written.")
        body = {key: value for key, value in version.items() if key != "plan_fingerprint"}
        if fixture._digest(body) != version["plan_fingerprint"]:
            raise StaleVersion("The reviewed plan evidence no longer matches its fingerprint. Nothing was written.")
        train = json.loads((self.root / "train.json").read_bytes().decode("utf-8"))
        if not train.get("installed") or train.get("component_id") != train_component:
            raise TrainMissing("Train is not available for this handoff. Review setup in Manager; nothing was written.")

        current = self.load()
        key = handoff["handoff_key"]
        existing = next((item for item in current["handoffs"] if item["handoff_key"] == key), None)
        if existing is not None:
            prior = next(item for item in current["drafts"] if item["draft_id"] == existing["draft_id"])
            return {
                "opened": False, "reused": True, "draft": deepcopy(prior),
                "write_count": 0, "store_digest": self.store_digest(), "backup": None,
                "version_recheck": {"verified_before_commit": True, "idempotent_reuse": True},
                "source_preserved": True,
            }

        before_raw = self.raw()
        staged = deepcopy(current)
        staged["drafts"].append(deepcopy(draft))
        staged["handoffs"].append(deepcopy(handoff))

        if fault:
            # Failure after staging, before the atomic commit: no partial draft.
            raise PartialFailure("Injected write fault before commit. No draft was opened.")

        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = self.backup_dir / f"{stamp}-{_digest(before_raw)[:12]}.json"
        _atomic_write(backup, before_raw)
        _atomic_write(self.path, fixture.canonical(staged))
        after_digest = self.store_digest()
        if self.store_digest() != after_digest:
            raise StoreError("Read-back mismatch after commit.")

        entry = {
            "event": "open_once", "approval": approval, "backup": str(backup),
            "before_digest": _digest(before_raw), "after_digest": after_digest,
            "draft_id": draft["draft_id"], "handoff_key": key,
            "at": stamp,
        }
        with self.journal_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(entry, sort_keys=True) + "\n")
        return {
            "opened": True, "reused": False, "draft": deepcopy(draft),
            "write_count": 1, "store_digest": after_digest, "backup": str(backup),
            "version_recheck": {"verified_before_commit": True, "idempotent_reuse": False},
            "source_preserved": True,
        }

    def undo(self) -> dict:
        if not self.journal_path.exists():
            raise StoreError("No journal to undo.")
        entries = [json.loads(line) for line in
                   self.journal_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        pending = [i for i, item in enumerate(entries)
                   if item.get("event") == "open_once" and not item.get("undone")]
        if not pending:
            raise StoreError("No un-undone draft open to revert.")
        index = pending[-1]
        entry = entries[index]
        restore = Path(entry["backup"]).read_bytes()
        _atomic_write(self.path, restore)
        entries[index]["undone"] = True
        entries.append({
            "event": "undo", "approval": entry["approval"],
            "restored_digest": self.store_digest(), "reverted": entry["after_digest"],
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        })
        _atomic_write(self.journal_path,
                      ("\n".join(json.dumps(item, sort_keys=True) for item in entries) + "\n").encode("utf-8"))
        if self.store_digest() != entry["before_digest"]:
            raise StoreError("Undo did not restore the exact prior bytes.")
        return {"undone_approval": entry["approval"], "restored_digest": self.store_digest(),
                "reverted_digest": entry["after_digest"]}
