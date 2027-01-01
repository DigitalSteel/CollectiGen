"""Approval-gated variation draft owner for ASSIST-08.

Only an exact approval can create one separate variation draft. The store
rechecks approval, scope, session, cancelled state, source fingerprint and
original request/receipt identity immediately before committing, reuses an
exact prior application on a repeat, and never overwrites the original saved
request or receipt. Backup, atomic commit, journal and read-back mirror the
ASSIST-05/06/09 write discipline.
"""
from __future__ import annotations

import hashlib
import json
import os
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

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


class SourceChanged(StoreError):
    pass


class OriginalChanged(StoreError):
    pass


class ForbiddenEffect(StoreError):
    pass


class PartialFailure(StoreError):
    pass


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{_digest(data)[:12]}.tmp")
    with temp.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    temp.replace(path)


class VariationDraftStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.path = self.root / "reproducibility_store.json"
        self.journal_path = self.root / "reproducibility_journal.jsonl"
        self.backup_dir = self.root / "reproducibility_backups"

    def load(self) -> dict:
        return json.loads(self.path.read_bytes().decode("utf-8"))

    def raw(self) -> bytes:
        return self.path.read_bytes()

    def store_digest(self) -> str:
        return _digest(self.raw())

    def reopen(self) -> dict:
        return {"store_digest": self.store_digest(), **self.load()}

    def apply(self, draft: dict, application: dict, *, approval: str, scope: dict,
              source_fingerprint: dict, expected_fingerprints: dict, fault_id=None) -> dict:
        if approval != application["approval_token"]:
            raise ApprovalRequired("No exact approval for this variation draft. Nothing was written.")
        effects = application.get("effects") or {}
        if (effects.get("generation_submit") or effects.get("training_job") or effects.get("install")
                or effects.get("overwrite_original")):
            raise ForbiddenEffect("This approval creates a variation draft only; no job, submission, install or original overwrite. Nothing was written.")

        live_scope = fixture.load_scope(self.root)
        binding = {key: live_scope[key] for key in assist_scope_keys()}
        if any(scope.get(key) != value for key, value in binding.items()):
            raise ScopeMismatch("The selected scope changed after review. Nothing was written.")
        if fixture.session_expired(live_scope):
            raise SessionExpired("The selected approval session expired. Nothing was written.")
        if live_scope.get("cancelled"):
            raise Cancelled("The user cancelled this variation draft. Nothing was written.")

        if fixture.source_fingerprint(self.root) != source_fingerprint:
            raise SourceChanged("The admitted resources or saved requests changed before commit. Nothing was written.")
        parent = draft["parent_request_id"]
        live = fixture.request_fingerprint(self.root, parent)
        if (expected_fingerprints.get("request_sha256") != live["request_sha256"]
                or expected_fingerprints.get("receipt_sha256") != live["receipt_sha256"]):
            raise OriginalChanged("The original saved request or receipt changed before commit. Nothing was written.")
        state = self.load()
        key = application["application_key"]
        existing = next((item for item in state["applications"] if item["application_key"] == key), None)
        if existing is not None:
            prior = next(item for item in state["drafts"] if item["draft_id"] == existing["draft_id"])
            return {
                "opened": False, "reused": True, "draft": deepcopy(prior),
                "write_count": 0, "store_digest": self.store_digest(), "backup": None,
                "identity_recheck": {"verified_before_commit": True, "idempotent_reuse": True},
            }

        if expected_fingerprints.get("store_digest") != self.store_digest():
            raise SourceChanged("The variation draft store changed before commit. Nothing was written.")

        admitted = {r["resource_id"] for r in json.loads(
            (self.root / "admitted_resources.json").read_bytes().decode("utf-8"))["resources"]
            if r.get("admitted") and r.get("verification") == "verified"}
        for sub in draft["substitutions"]:
            if sub["to"] not in admitted:
                raise SourceChanged("The selected substitution resource is no longer admitted. Nothing was written.")

        staged = deepcopy(state)
        staged["drafts"].append(deepcopy(draft))
        staged["applications"].append(deepcopy(application))
        before_raw = self.raw()
        if fault_id:
            raise PartialFailure("Injected write fault before commit. No variation draft was created.")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = self.backup_dir / f"{stamp}-{_digest(before_raw)[:12]}.json"
        _atomic_write(backup, before_raw)
        _atomic_write(self.path, fixture.canonical(staged))
        after_digest = self.store_digest()
        entry = {
            "event": "apply", "approval": approval, "backup": str(backup),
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

    def undo(self) -> dict:
        if not self.journal_path.exists():
            raise StoreError("No journal to undo.")
        entries = [json.loads(line) for line in self.journal_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        pending = [i for i, e in enumerate(entries) if e.get("event") == "apply" and not e.get("undone")]
        if not pending:
            raise StoreError("No un-undone variation draft to revert.")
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
        _atomic_write(self.journal_path, ("\n".join(json.dumps(e, sort_keys=True) for e in entries) + "\n").encode("utf-8"))
        if self.store_digest() != entry["before_digest"]:
            raise StoreError("Undo did not restore the exact prior bytes.")
        return {"undone_approval": entry["approval"], "restored_digest": self.store_digest(),
                "reverted_digest": entry["after_digest"]}


def assist_scope_keys():
    from assist05 import fixture as assist_fixture
    return assist_fixture.SCOPE_KEYS
