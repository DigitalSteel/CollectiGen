"""Approval-gated Generate draft owner for ASSIST-09.

Only an exact approval can carry one selected registered checkpoint into one
Generate draft. The store rechecks approval, scope, session, result identity and
checkpoint identity immediately before committing, reuses the exact prior
application on a repeat, and refuses ties, absent samples and changed
checkpoints before any write. Backup, atomic commit, journal and read-back mirror
the ASSIST-05/06 write discipline.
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


class Cancelled(StoreError):
    pass


class ResultChanged(StoreError):
    pass


class CheckpointChanged(StoreError):
    pass


class Abstain(StoreError):
    pass


class PartialFailure(StoreError):
    pass


class ForbiddenEffect(StoreError):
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


class GenerateDraftStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.path = self.root / "generate_store.json"
        self.journal_path = self.root / "generate_journal.jsonl"
        self.backup_dir = self.root / "generate_backups"

    def load(self) -> dict:
        return json.loads(self.path.read_bytes().decode("utf-8"))

    def raw(self) -> bytes:
        return self.path.read_bytes()

    def store_digest(self) -> str:
        return _digest(self.raw())

    def drafts(self) -> list[dict]:
        return list(self.load()["drafts"])

    def applications(self) -> list[dict]:
        return list(self.load()["applications"])

    def reopen(self) -> dict:
        return {"store_digest": self.store_digest(), **self.load()}

    def open_once(self, draft: dict, application: dict, *, approval: str,
                  scope: dict, result_fingerprint: str, checkpoint_id: str,
                  checkpoint_fingerprint: str, effects: dict, fault: bool = False) -> dict:
        if approval != application["approval_token"]:
            raise ApprovalRequired("No exact approval for this handoff. Nothing was written.")
        if effects.get("training_job") or effects.get("generation_submit") or effects.get("install"):
            raise ForbiddenEffect("This handoff opens a draft only; no job, submission or install. Nothing was written.")

        live_scope = assist_fixture.load_scope(self.root)
        binding = {key: live_scope[key] for key in assist_fixture.SCOPE_KEYS}
        if any(scope.get(key) != value for key, value in binding.items()):
            raise ScopeMismatch("The selected scope changed after review. Nothing was written.")
        if assist_fixture.session_expired(live_scope):
            raise SessionExpired("The selected approval session expired. Nothing was written.")
        if live_scope.get("cancelled"):
            raise Cancelled("The user cancelled this handoff. Nothing was written.")

        export = json.loads((self.root / "checkpoints.json").read_bytes().decode("utf-8"))
        live = next((item for item in export["checkpoints"]
                     if item["checkpoint_id"] == checkpoint_id), None)
        live_body = {key: value for key, value in live.items()
                     if key != "identity_fingerprint"} if live else {}
        if live is None or not live.get("registered") or \
                fixture._digest(live_body) != checkpoint_fingerprint:
            raise CheckpointChanged("The selected checkpoint identity changed before commit. Nothing was written.")
        if fixture.source_fingerprint(self.root) != result_fingerprint:
            raise ResultChanged("The reviewed comparison result changed before commit. Nothing was written.")

        state = self.load()
        key = application["application_key"]
        existing = next((item for item in state["applications"]
                         if item["application_key"] == key), None)
        if existing is not None:
            prior = next(item for item in state["drafts"] if item["draft_id"] == existing["draft_id"])
            return {
                "opened": False, "reused": True, "draft": deepcopy(prior),
                "write_count": 0, "store_digest": self.store_digest(), "backup": None,
                "identity_recheck": {"verified_before_commit": True, "idempotent_reuse": True},
            }

        staged = deepcopy(state)
        staged["drafts"].append(deepcopy(draft))
        staged["applications"].append(deepcopy(application))
        before_raw = self.raw()
        if fault:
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
            "draft_id": draft["draft_id"], "application_key": key, "at": stamp,
        }
        with self.journal_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(entry, sort_keys=True) + "\n")
        return {
            "opened": True, "reused": False, "draft": deepcopy(draft),
            "write_count": 1, "store_digest": after_digest, "backup": str(backup),
            "identity_recheck": {"verified_before_commit": True, "idempotent_reuse": False},
        }
