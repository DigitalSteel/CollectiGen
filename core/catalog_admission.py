"""Canonical ordinary-read catalog admission; exact identity and receipt pins retained.

Pure identity metadata is shared through the core codec; mutation/session facades stay excluded.
No enrollment, registry, discovery, new catalog writer or automatic migration.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256
import json
from pathlib import Path

from .catalog_identity_codec import inverse_catalog_binding, require_inverse_catalog, decode_identity

ENROLLED_PACK_RECEIPT = 5  # Native identity-bound Pack import receipt; same physical schema.
ENROLLED_INVERSE_RECEIPT = 6  # Synthetic inverse remains unactivated.
COMPLETED_PACK_UNDO_RECEIPT = 7  # Distinct native completed-user-Pack inverse.
HEADER = "data/user/catalog_identity.json"
_ACTIVE = ContextVar("catalog_native_admission_candidate", default=None)


def _receipts(root, native):
    rows = []
    for path in sorted((root / "backups/knowledge-pack-import").glob("*/recovery.json")):
        value, state = native._read_pack_receipt(path, root)
        rows.append((path, value, state[-1]))
    return rows


def _observed(root, native):
    rows = _receipts(root, native)
    state = native._export_path_state(root / HEADER)
    enrolled = state is not None
    for _path, value, _digest in rows:
        intent = value.get("intent")
        enrolled |= value.get("schema_version") in {ENROLLED_PACK_RECEIPT, ENROLLED_INVERSE_RECEIPT, COMPLETED_PACK_UNDO_RECEIPT}
        enrolled |= "catalog_identity_binding" in value
        if isinstance(intent, dict):
            files = intent.get("files")
            enrolled |= isinstance(files, list) and any(isinstance(row, dict) and row.get("relative") == HEADER for row in files)
            enrolled |= HEADER in intent.get("unchanged", {}) if isinstance(intent.get("unchanged"), dict) else False
    raw = None if state is None else native._recovery_bytes(root / HEADER)[0]
    if enrolled:
        binding = inverse_catalog_binding(raw)  # Missing/malformed header holds.
    else:
        binding = None  # Explicit legacy path; marker alone is never enrollment.
    return binding, rows


def _pins(rows, exclude=None):
    return tuple((str(path), digest) for path, _value, digest in rows if path != exclude)


def _intent_seal(value):
    stable = {k: v for k, v in value.items() if k not in {"status", "completed_at", "restored_at"}}
    return sha256(json.dumps(stable, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


class PendingCatalogOperation(RuntimeError):
    """Native admission requires recovery of a pending catalog operation."""


class CatalogAdmissionState:
    def __init__(self, root, native):
        self.root, self.native = root, native
        self.binding, rows = _observed(root, native)
        self.pins = _pins(rows)
        self.receipt_epoch = sha256(json.dumps(self.pins, separators=(",", ":")).encode()).hexdigest() if self.binding else ""
        self.owned_receipt = None
        self.owned_seal = None
        self.owned_published = False

    @property
    def enrolled(self):
        return self.binding is not None

    @property
    def catalog_id(self):
        if not self.enrolled:
            return None
        return decode_identity(self.native._recovery_bytes(self.root / HEADER)[0]).publication_catalog_id

    def checkpoint(self, *, ordinary=False):
        if not self.enrolled:
            # Enrollment appearing during a legacy operation must not silently
            # pass into a different authority mode.
            if _observed(self.root, self.native)[0] is not None:
                raise RuntimeError("Catalog was enrolled during a legacy operation")
            return
        if ordinary and self.owned_receipt is not None:
            raise RuntimeError("Native mutation is in progress; ordinary admission held")
        binding, rows = _observed(self.root, self.native)
        if binding != self.binding:
            raise RuntimeError("Catalog header changed during native admission")
        if _pins(rows, self.owned_receipt) != tuple(row for row in self.pins if row[0] != str(self.owned_receipt)):
            raise RuntimeError("Catalog operation history changed during native admission")
        own_seen = False
        for path, value, _digest in rows:
            if path == self.owned_receipt:
                own_seen = True
                self.owned_published = True
                if _intent_seal(value) != self.owned_seal:
                    raise RuntimeError("Native operation receipt intent changed")
                require_inverse_catalog(self.native._recovery_bytes(self.root / HEADER)[0], value.get("catalog_identity_binding"))
            if value["status"] == "pending":
                if ordinary or path != self.owned_receipt:
                    raise PendingCatalogOperation("Pending catalog operation holds native admission")
                require_inverse_catalog(self.native._recovery_bytes(self.root / HEADER)[0], value.get("catalog_identity_binding"))
        if self.owned_published and not own_seen:
            raise RuntimeError("Native operation receipt disappeared")



@contextmanager
def catalog_admission(root, native, *, role):
    root = Path(root).absolute()
    active = _ACTIVE.get()
    if active is not None:
        if active.root != root:
            raise RuntimeError("Cross-catalog nested native admission is unsupported")
        active.checkpoint(ordinary=True)  # Nested public calls gain no pending exemption.
        if role == "import":
            raise RuntimeError("Recursive Pack import is unsupported")
        yield active
        active.checkpoint(ordinary=True)
        return
    with native.RulePairAdmission(root / "data/user").admit():
        state = CatalogAdmissionState(root, native)
        state.checkpoint(ordinary=True)
        token = _ACTIVE.set(state)
        try:
            yield state
            state.checkpoint()
        finally:
            _ACTIVE.reset(token)
