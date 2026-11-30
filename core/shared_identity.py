"""Stable, machine-independent identity for a shared named library.

The identity lives in one small file inside the library itself, so the same
shared folder is recognized with the same library identity when it is opened
from a different mount path or on a different computer. The file deliberately
contains nothing about the machine, the user, the library path, private notes,
caches or catalog data.

Reading is always a no-op on disk: browsing, validation and Setup previews use
:func:`inspect_workspace_identity`. The file is created only by
:func:`adopt_workspace_identity`, which an explicit Setup opt-in calls, and it
is created atomically with no overwrite.
"""

from __future__ import annotations

import json
import os
import re
import secrets
from dataclasses import dataclass
from pathlib import Path

WORKSPACE_IDENTITY_FILENAME = ".collectigen-workspace.json"
WORKSPACE_IDENTITY_SCHEMA_VERSION = 1
WORKSPACE_IDENTITY_KIND = "collectigen-shared-workspace"
WORKSPACE_IDENTITY_MAX_BYTES = 4096
WORKSPACE_IDENTITY_KEYS = frozenset({"schema_version", "kind", "workspace_id"})
_WORKSPACE_ID_PATTERN = re.compile(r"^workspace-[0-9a-f]{32}$")

STATE_ABSENT = "absent"
STATE_VALID = "valid"
STATE_MALFORMED = "malformed"
STATE_UNSUPPORTED = "unsupported"
STATE_UNAVAILABLE = "unavailable"


class WorkspaceIdentityError(ValueError):
    """A shared identity could not be read, created or adopted safely."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class WorkspaceIdentity:
    workspace_id: str
    path: str
    schema_version: int = WORKSPACE_IDENTITY_SCHEMA_VERSION


@dataclass(frozen=True)
class WorkspaceIdentityInspection:
    """Read-only result for one library folder.

    ``state`` is one of the module-level ``STATE_*`` values. ``workspace_id`` is
    populated only for a valid identity. Nothing here writes to the folder.
    """

    state: str
    detail: str = ""
    workspace_id: str = ""
    path: str = ""

    @property
    def valid(self) -> bool:
        return self.state == STATE_VALID

    @property
    def absent(self) -> bool:
        return self.state == STATE_ABSENT

    @property
    def fail_closed(self) -> bool:
        """True when the folder holds an identity this version must not use."""
        return self.state in {STATE_MALFORMED, STATE_UNSUPPORTED, STATE_UNAVAILABLE}


def new_workspace_id() -> str:
    return "workspace-" + secrets.token_hex(16)


def is_workspace_id(value: object) -> bool:
    return isinstance(value, str) and bool(_WORKSPACE_ID_PATTERN.match(value))


def workspace_identity_path(root: str | Path) -> Path:
    return Path(root).expanduser() / WORKSPACE_IDENTITY_FILENAME


def _identity_from_document(document: object) -> tuple[str, str, str]:
    """Return ``(state, workspace_id, detail)`` for one decoded document."""
    if not isinstance(document, dict):
        return STATE_MALFORMED, "", "the file is not a JSON object"
    extra = set(document) - WORKSPACE_IDENTITY_KEYS
    missing = WORKSPACE_IDENTITY_KEYS - set(document)
    if extra:
        # Unknown fields could carry a machine path, a username or private
        # notes. Refuse them instead of copying them into shared state.
        return STATE_MALFORMED, "", "the file contains fields CollectiGen does not define"
    if missing:
        return STATE_MALFORMED, "", "the file is missing required fields"
    kind = document.get("kind")
    if kind != WORKSPACE_IDENTITY_KIND:
        return STATE_MALFORMED, "", "the file is not a CollectiGen workspace identity"
    version = document.get("schema_version")
    if isinstance(version, bool) or not isinstance(version, int):
        return STATE_MALFORMED, "", "the schema version is not a whole number"
    if version > WORKSPACE_IDENTITY_SCHEMA_VERSION:
        return STATE_UNSUPPORTED, "", (
            f"the file uses workspace identity format {version}, which this "
            "CollectiGen version does not support"
        )
    if version < 1:
        return STATE_MALFORMED, "", "the schema version is not supported"
    workspace_id = document.get("workspace_id")
    if not isinstance(workspace_id, str) or not _WORKSPACE_ID_PATTERN.match(workspace_id):
        return STATE_MALFORMED, "", "the workspace identity is not a valid stable ID"
    return STATE_VALID, workspace_id, ""


def inspect_workspace_identity(root: str | Path) -> WorkspaceIdentityInspection:
    """Read the shared identity in ``root`` without changing anything."""
    folder = Path(root).expanduser() if str(root).strip() else None
    if folder is None:
        return WorkspaceIdentityInspection(STATE_UNAVAILABLE, "Choose the library folder.")
    path = workspace_identity_path(folder)
    try:
        if not folder.is_dir():
            return WorkspaceIdentityInspection(
                STATE_UNAVAILABLE,
                "The library folder is not available. Reconnect it and try again.",
                path=str(path),
            )
        try:
            stat = os.lstat(path)
        except FileNotFoundError:
            return WorkspaceIdentityInspection(STATE_ABSENT, path=str(path))
        except OSError as error:
            return WorkspaceIdentityInspection(
                STATE_UNAVAILABLE,
                f"The shared identity cannot be checked ({error.__class__.__name__}).",
                path=str(path),
            )
        if os.path.islink(path):
            return WorkspaceIdentityInspection(
                STATE_MALFORMED,
                "The shared identity is a link. CollectiGen only accepts a plain file.",
                path=str(path),
            )
        if not os.path.isfile(path):
            return WorkspaceIdentityInspection(
                STATE_MALFORMED, "The shared identity is not a regular file.", path=str(path),
            )
        if stat.st_size <= 0 or stat.st_size > WORKSPACE_IDENTITY_MAX_BYTES:
            return WorkspaceIdentityInspection(
                STATE_MALFORMED, "The shared identity file has an unexpected size.",
                path=str(path),
            )
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError as error:
            return WorkspaceIdentityInspection(
                STATE_UNAVAILABLE,
                f"The shared identity cannot be read ({error.__class__.__name__}).",
                path=str(path),
            )
        try:
            document = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            return WorkspaceIdentityInspection(
                STATE_MALFORMED, "The shared identity file is not valid JSON.", path=str(path),
            )
        state, workspace_id, detail = _identity_from_document(document)
        return WorkspaceIdentityInspection(state, detail, workspace_id, str(path))
    except OSError as error:
        return WorkspaceIdentityInspection(
            STATE_UNAVAILABLE,
            f"The shared identity cannot be checked ({error.__class__.__name__}).",
            path=str(path),
        )


def _serialize(workspace_id: str) -> bytes:
    document = {
        "kind": WORKSPACE_IDENTITY_KIND,
        "schema_version": WORKSPACE_IDENTITY_SCHEMA_VERSION,
        "workspace_id": workspace_id,
    }
    return (json.dumps(document, indent=2, sort_keys=True) + "\n").encode("utf-8")


def create_workspace_identity(root: str | Path) -> WorkspaceIdentity:
    """Create the identity atomically; never overwrite an existing file.

    A racing creator that wins the ``O_EXCL`` open is adopted instead of being
    overwritten. Any failure leaves the folder without a half-written identity
    that CollectiGen would later trust.
    """
    folder = Path(root).expanduser()
    inspection = inspect_workspace_identity(folder)
    if inspection.valid:
        return WorkspaceIdentity(inspection.workspace_id, inspection.path)
    if inspection.fail_closed:
        raise WorkspaceIdentityError(inspection.state, _message_for(inspection, folder))
    if not inspection.absent:
        raise WorkspaceIdentityError("unavailable", _message_for(inspection, folder))

    path = workspace_identity_path(folder)
    workspace_id = new_workspace_id()
    payload = _serialize(workspace_id)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    try:
        descriptor = os.open(path, flags, 0o644)
    except FileExistsError:
        # Another writer created the file between inspection and creation.
        # Adopt it only if it is a valid identity for this same folder.
        raced = inspect_workspace_identity(folder)
        if raced.valid:
            return WorkspaceIdentity(raced.workspace_id, raced.path)
        raise WorkspaceIdentityError(
            raced.state if raced.fail_closed else STATE_MALFORMED,
            _message_for(raced, folder),
        ) from None
    except PermissionError as error:
        raise WorkspaceIdentityError(
            "read_only",
            f'The shared identity could not be created in "{folder}" because the folder '
            "is read-only or not writable. Change the folder's permissions, or turn off "
            "shared recognition. No file was changed.",
        ) from error
    except OSError as error:
        raise WorkspaceIdentityError(
            "unavailable",
            f'The shared identity could not be created in "{folder}" ({error.__class__.__name__}). '
            "Reconnect the shared folder and try again. No file was changed.",
        ) from error
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        verified = inspect_workspace_identity(folder)
        if not verified.valid or verified.workspace_id != workspace_id:
            raise WorkspaceIdentityError(
                "readback",
                f'The shared identity was written to "{folder}" but could not be read back '
                "exactly. CollectiGen will not use it.",
            )
        return WorkspaceIdentity(verified.workspace_id, verified.path)
    except WorkspaceIdentityError:
        _discard_partial_identity(path)
        raise
    except OSError as error:
        _discard_partial_identity(path)
        raise WorkspaceIdentityError(
            "unavailable",
            f'The shared identity could not be written to "{folder}" ({error.__class__.__name__}). '
            "No usable file was kept.",
        ) from error


def _discard_partial_identity(path: Path) -> None:
    try:
        if path.is_file() and not path.is_symlink() and path.stat().st_size == 0:
            path.unlink()
    except OSError:
        pass


def adopt_workspace_identity(root: str | Path) -> WorkspaceIdentity:
    """Adopt an existing identity or create one when the folder has none.

    Used only for an explicit opt-in. A malformed, unsupported, unavailable or
    read-only uninitialized folder fails closed with a message the Setup editor
    can show verbatim; nothing is guessed and nothing is overwritten.
    """
    inspection = inspect_workspace_identity(root)
    if inspection.valid:
        return WorkspaceIdentity(inspection.workspace_id, inspection.path)
    if inspection.absent:
        return create_workspace_identity(root)
    raise WorkspaceIdentityError(inspection.state, _message_for(inspection, root))


def require_workspace_identity(root: str | Path) -> WorkspaceIdentity:
    """Read an existing identity and fail closed when it is absent or invalid."""
    inspection = inspect_workspace_identity(root)
    if inspection.valid:
        return WorkspaceIdentity(inspection.workspace_id, inspection.path)
    if inspection.absent:
        raise WorkspaceIdentityError(
            "absent",
            f'"{Path(root).expanduser()}" has no shared identity yet. Turn on shared '
            "recognition in Setup to create one.",
        )
    raise WorkspaceIdentityError(inspection.state, _message_for(inspection, root))


def _message_for(inspection: WorkspaceIdentityInspection, root: str | Path) -> str:
    folder = str(Path(root).expanduser())
    if inspection.state == STATE_MALFORMED:
        return (
            f'The shared identity in "{folder}" is not a valid CollectiGen workspace '
            f"identity ({inspection.detail}). CollectiGen did not use or change it. "
            "Fix or remove that file in the shared folder, or turn off shared recognition."
        )
    if inspection.state == STATE_UNSUPPORTED:
        return (
            f'The shared identity in "{folder}" was written by a newer CollectiGen '
            f"version ({inspection.detail}). This version did not use or change it. "
            "Update CollectiGen to open this shared library, or turn off shared recognition."
        )
    if inspection.state == STATE_UNAVAILABLE:
        return (
            f'The shared identity in "{folder}" cannot be checked safely '
            f"({inspection.detail}). Reconnect the shared folder and try again. "
            "CollectiGen did not use or change it."
        )
    return inspection.detail or "The shared identity is not usable."
