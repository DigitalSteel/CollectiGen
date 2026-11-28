"""Protected one-image backups into the saved machine-local backup root.

EDIT-01 Back Up Image copies one explicit image and its owned companions as a
single immutable family. The original is only read. A preview binds the exact
source, family and destination; execution refuses a changed source or an
existing backup, publishes atomically, and verifies the retained family.

Inspection is strictly read-only: one retained folder at a time, reached from
the saved root, attributed by its receipt rather than by its name.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat as stat_module
from uuid import uuid4

from .dataset_scope import IMG_EXTENSIONS
from .external_write_policy import ExternalWritePolicy
from .external_write_transaction import (
    copy_verified,
    file_fingerprint,
    validated_recovery_root,
    write_verified_json,
)
from .image_derivatives import protected_family_paths
from .path_safety import assert_machine_local_storage
from .training_source_io import _assert_unredirected, read_stable_training_source

RECEIPT_NAME = "backup-receipt.json"
RECEIPT_SCHEMA_VERSION = 1
MAX_RETAINED_FOLDERS = 5000
_FOLDER_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


class ImageBackupRefusal(ValueError):
    """A user-facing refusal: nothing was written and the original is intact."""


@dataclass(frozen=True)
class BackupFamilyMember:
    name: str
    size: int
    sha256: str
    mtime_ns: int


@dataclass(frozen=True)
class ImageBackupPlan:
    source: Path
    root: Path
    destination: Path
    policy_fingerprint: str
    members: tuple[BackupFamilyMember, ...]
    fingerprint: str

    @property
    def total_bytes(self) -> int:
        return sum(member.size for member in self.members)


@dataclass(frozen=True)
class ImageBackupResult:
    destination: Path
    receipt: dict
    member_count: int
    total_bytes: int


def _member(path: Path) -> BackupFamilyMember:
    identity = file_fingerprint(path)
    if not identity.get("exists"):
        raise ImageBackupRefusal(f"{path.name} is missing; the image family is incomplete.")
    return BackupFamilyMember(
        name=path.name,
        size=int(identity["size"]),
        sha256=str(identity["sha256"]),
        mtime_ns=int(identity["mtime_ns"]),
    )


def _family_members(paths) -> tuple[BackupFamilyMember, ...]:
    return tuple(_member(Path(path)) for path in paths)


def _plan_fingerprint(
    source: Path,
    root: Path,
    destination: Path,
    policy_fingerprint: str,
    members: tuple[BackupFamilyMember, ...],
) -> str:
    payload = {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "source": str(source),
        "root": str(root),
        "destination": str(destination),
        "policy_fingerprint": str(policy_fingerprint or ""),
        "family": [
            [member.name, member.size, member.sha256]
            for member in members
        ],
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def _folder_name(source: Path, members: tuple[BackupFamilyMember, ...]) -> str:
    family_digest = hashlib.sha256(
        "\n".join(f"{member.name}:{member.sha256}" for member in members).encode("utf-8")
    ).hexdigest()
    stem = _FOLDER_SAFE.sub("-", source.stem).strip("-._") or "image"
    return f"{stem[:80]}-{family_digest[:12]}"


def _available_bytes(path: Path) -> int | None:
    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    try:
        return int(shutil.disk_usage(probe).free)
    except OSError:
        return None


def _root(plan_policy: ExternalWritePolicy, registry) -> Path:
    if plan_policy.configured_backup_directory is None:
        raise ImageBackupRefusal(
            "Choose the protected image backups folder in Setup > Libraries & Storage "
            "before backing up an image."
        )
    issues = plan_policy.backup_destination_issues(registry)
    if issues:
        raise ImageBackupRefusal(" ".join(issues))
    root = plan_policy.configured_backup_directory
    if root is None:
        raise ImageBackupRefusal(
            "Choose the protected image backups folder in Setup > Libraries & Storage "
            "before backing up an image."
        )
    return root


def preview_image_backup(
    source: str | Path,
    policy: ExternalWritePolicy,
    registry=None,
) -> ImageBackupPlan:
    """Freeze one explicit image family and its protected destination."""
    source_path = Path(source).expanduser().absolute()
    try:
        _assert_unredirected(source_path)
    except RuntimeError as exc:
        raise ImageBackupRefusal(str(exc)) from exc
    if not source_path.exists():
        raise ImageBackupRefusal(f"{source_path.name} no longer exists. Nothing was written.")
    if not source_path.is_file():
        raise ImageBackupRefusal("Choose exactly one image file, not a folder.")

    root = _root(policy, registry)
    assert_machine_local_storage(root, "Protected image backups")
    try:
        _assert_unredirected(root)
    except RuntimeError as exc:
        raise ImageBackupRefusal(str(exc)) from exc

    members = _family_members(protected_family_paths(source_path))
    folder = _folder_name(source_path, members)
    try:
        destination = validated_recovery_root(
            root, folder, workflow_label="Back Up Image",
        )
    except RuntimeError as exc:
        raise ImageBackupRefusal(str(exc)) from exc
    _assert_unredirected(destination)

    if destination.exists():
        raise ImageBackupRefusal(
            f"A protected backup already exists at {destination}. "
            "Nothing was overwritten. Choose the exact backup folder only when you "
            "intend to review it yourself."
        )

    return ImageBackupPlan(
        source=source_path,
        root=root,
        destination=destination,
        policy_fingerprint=policy.fingerprint(),
        members=members,
        fingerprint=_plan_fingerprint(
            source_path, root, destination, policy.fingerprint(), members,
        ),
    )


def _assert_unchanged(plan: ImageBackupPlan) -> None:
    current = _family_members(protected_family_paths(plan.source))
    expected = [(m.name, m.size, m.sha256) for m in plan.members]
    actual = [(m.name, m.size, m.sha256) for m in current]
    if actual != expected:
        raise ImageBackupRefusal(
            "The image or one of its owned companions changed after preview. "
            "Nothing was written. Preview the backup again."
        )


def _receipt(plan: ImageBackupPlan) -> dict:
    image_sha = plan.members[0].sha256
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "kind": "protected-image-backup",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "plan_fingerprint": plan.fingerprint,
        "policy_fingerprint": plan.policy_fingerprint,
        "source": str(plan.source),
        "root": str(plan.root),
        "destination": plan.destination.name,
        "family": [
            {
                "name": member.name,
                "size": member.size,
                "sha256": member.sha256,
                "mtime_ns": member.mtime_ns,
            }
            for member in plan.members
        ],
        "total_bytes": plan.total_bytes,
        "lineage": {
            "relation": "exact-backup",
            "parent_sha256": image_sha,
            "parent_name": plan.members[0].name,
        },
        "originals_modified": False,
    }


def execute_image_backup(plan: ImageBackupPlan, *, confirmation: str) -> ImageBackupResult:
    """Publish the frozen preview once; never overwrite or touch the originals."""
    if not confirmation or confirmation != plan.fingerprint:
        raise ImageBackupRefusal(
            "The backup preview changed. Review the exact source and destination again."
        )
    if plan.destination.exists():
        raise ImageBackupRefusal(
            f"A protected backup already exists at {plan.destination}. Nothing was overwritten."
        )
    _assert_unchanged(plan)

    root = plan.root
    root.mkdir(parents=True, exist_ok=True)
    assert_machine_local_storage(root, "Protected image backups")
    _assert_unredirected(root)
    if plan.destination.parent.resolve() != root.resolve():
        raise ImageBackupRefusal(
            "The protected backup destination escapes the configured backup folder. "
            "Nothing was written."
        )

    free = _available_bytes(root)
    if free is not None and free < plan.total_bytes + 1_048_576:
        raise ImageBackupRefusal(
            "There is not enough free space for this verified backup. Nothing was written."
        )

    stage = root / f".backup-{uuid4().hex}"
    stage.mkdir()
    try:
        for member in plan.members:
            copy_verified(
                plan.source.parent / member.name,
                stage / member.name,
                expected={
                    "exists": True,
                    "size": member.size,
                    "sha256": member.sha256,
                },
                label="Protected image backup",
            )
        write_verified_json(stage / RECEIPT_NAME, _receipt(plan), label="Backup receipt")
        _assert_unchanged(plan)
        if plan.destination.exists():
            raise ImageBackupRefusal(
                f"A protected backup appeared at {plan.destination} while this one was "
                "being prepared. Nothing was overwritten."
            )
        try:
            os.rename(stage, plan.destination)
        except OSError as exc:
            raise ImageBackupRefusal(
                f"The protected backup could not be published at {plan.destination}. "
                "Nothing was overwritten."
            ) from exc
    finally:
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)

    receipt = verify_backup(plan.destination, expected_fingerprint=plan.fingerprint)
    _assert_unchanged(plan)
    return ImageBackupResult(
        destination=plan.destination,
        receipt=receipt,
        member_count=len(plan.members),
        total_bytes=plan.total_bytes,
    )


def verify_backup(destination: str | Path, *, expected_fingerprint: str = "") -> dict:
    """Re-hash the retained family and prove the originals still match it."""
    folder = Path(destination)
    if not folder.is_dir():
        raise ImageBackupRefusal("The protected backup folder is missing; nothing was verified.")
    _assert_unredirected(folder)
    receipt_path = folder / RECEIPT_NAME
    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ImageBackupRefusal("The backup receipt is missing or unreadable.") from exc
    if receipt.get("schema_version") != RECEIPT_SCHEMA_VERSION:
        raise ImageBackupRefusal("The backup receipt version is not supported.")
    if receipt.get("kind") != "protected-image-backup":
        raise ImageBackupRefusal("The backup receipt does not describe a protected image backup.")
    if expected_fingerprint and receipt.get("plan_fingerprint") != expected_fingerprint:
        raise ImageBackupRefusal("The retained backup differs from the reviewed preview.")

    family = receipt.get("family")
    if not isinstance(family, list) or not family:
        raise ImageBackupRefusal("The backup receipt has no family members.")
    expected_names = {str(member.get("name", "")) for member in family}
    if "" in expected_names or len(expected_names) != len(family):
        raise ImageBackupRefusal("The backup receipt contains an unsafe family member.")
    actual_names = {path.name for path in folder.iterdir()}
    if actual_names != expected_names | {RECEIPT_NAME}:
        raise ImageBackupRefusal(
            "The protected backup contains missing or unexpected files; review it yourself."
        )

    source = Path(str(receipt.get("source", "")))
    for member in family:
        name = str(member["name"])
        identity = file_fingerprint(folder / name)
        if (
            not identity.get("exists")
            or int(identity["size"]) != int(member["size"])
            or str(identity["sha256"]) != str(member["sha256"])
        ):
            raise ImageBackupRefusal(
                f"The protected backup file {name} changed after it was written."
            )
        original = file_fingerprint(source.parent / name)
        if (
            not original.get("exists")
            or int(original["size"]) != int(member["size"])
            or str(original["sha256"]) != str(member["sha256"])
        ):
            raise ImageBackupRefusal(
                f"The original {name} no longer matches this backup; review both copies."
            )
    return receipt


# ---------------------------------------------------------------------------
# Read-only inspection of one retained protected folder
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RetainedMember:
    """One receipt-declared member, with the retained and current byte state."""

    name: str
    size: int
    sha256: str
    state: str  # "identical" | "changed" | "missing-error" | "unreadable"
    current_size: int | None
    current_sha256: str


@dataclass(frozen=True)
class BackupInspection:
    """One retained backup, described from its own receipt and retained bytes."""

    destination: Path
    root: Path
    source: Path
    created_at: str
    integrity: str  # "verified" | "changed" | "incomplete"
    source_state: str  # "unchanged" | "changed" | "missing"
    issues: tuple[str, ...]
    members: tuple[RetainedMember, ...]

    @property
    def verified(self) -> bool:
        return self.integrity == "verified"

    @property
    def source_matches_retained(self) -> bool:
        return self.source_state == "unchanged"

    @property
    def total_bytes(self) -> int:
        return sum(member.size for member in self.members)


def _redirected(path: Path) -> bool:
    try:
        state = path.stat(follow_symlinks=False)
    except FileNotFoundError:
        return False
    return stat_module.S_ISLNK(state.st_mode) or bool(
        int(getattr(state, "st_file_attributes", 0)) & 0x400
    )


def _retained_root(policy: ExternalWritePolicy, registry=None) -> Path:
    root = _root(policy, registry)
    assert_machine_local_storage(root, "Protected image backups")
    return root


def _read_receipt(folder: Path) -> dict:
    """Parse one retained receipt; anything unexpected is a refusal, not a guess."""
    receipt_path = folder / RECEIPT_NAME
    if _redirected(receipt_path):
        raise ImageBackupRefusal(
            "The backup receipt is a link or reparse point; it was not read."
        )
    try:
        payload = receipt_path.read_text(encoding="utf-8")
        receipt = json.loads(payload)
    except FileNotFoundError as exc:
        raise ImageBackupRefusal(
            "This folder has no CollectiGen backup receipt; it is not a protected "
            "image backup."
        ) from exc
    except (OSError, ValueError) as exc:
        raise ImageBackupRefusal("The backup receipt is unreadable or not valid JSON.") from exc
    if not isinstance(receipt, dict):
        raise ImageBackupRefusal("The backup receipt does not describe a protected backup.")
    if receipt.get("schema_version") != RECEIPT_SCHEMA_VERSION:
        raise ImageBackupRefusal("The backup receipt version is not supported.")
    if receipt.get("kind") != "protected-image-backup":
        raise ImageBackupRefusal("The backup receipt does not describe a protected image backup.")
    if str(receipt.get("destination", "")) != folder.name:
        raise ImageBackupRefusal(
            "The backup receipt names a different folder; it was not trusted."
        )
    source = str(receipt.get("source", "")).strip()
    if not source or not Path(source).is_absolute():
        raise ImageBackupRefusal(
            "The backup receipt does not name the absolute source image; "
            "ownership cannot be established."
        )
    family = receipt.get("family")
    if not isinstance(family, list) or not family:
        raise ImageBackupRefusal("The backup receipt has no family members.")
    names = set()
    for member in family:
        if not isinstance(member, dict):
            raise ImageBackupRefusal("The backup receipt contains an unsafe family member.")
        name = str(member.get("name", ""))
        if (
            not name
            or name in {".", "..", RECEIPT_NAME}
            or Path(name).name != name
            or "/" in name
            or "\\" in name
        ):
            raise ImageBackupRefusal("The backup receipt contains an unsafe family member.")
        try:
            size = int(member["size"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ImageBackupRefusal(
                "The backup receipt contains an incomplete family member."
            ) from exc
        sha = str(member.get("sha256", ""))
        if size < 0 or len(sha) != 64 or any(char not in "0123456789abcdef" for char in sha):
            raise ImageBackupRefusal(
                "The backup receipt contains an incomplete family member."
            )
        if name in names:
            raise ImageBackupRefusal("The backup receipt lists the same file twice.")
        names.add(name)
    return receipt


def _retained_folders(root: Path):
    """Direct child folders of the saved root only; no recursion, no links."""
    if not root.is_dir():
        return
    seen = 0
    with os.scandir(root) as entries:
        for entry in entries:
            seen += 1
            if seen > MAX_RETAINED_FOLDERS:
                raise ImageBackupRefusal(
                    "The protected image backups folder has more entries than this "
                    "viewer inspects at once; narrow it yourself."
                )
            if entry.name.startswith("."):
                continue
            try:
                if entry.is_symlink() or not entry.is_dir(follow_symlinks=False):
                    continue
            except OSError:
                continue
            yield Path(entry.path)


def _inspect_family(folder: Path, root: Path, receipt: dict) -> BackupInspection:
    family = receipt["family"]
    declared = [str(member["name"]) for member in family]
    try:
        actual = {path.name for path in folder.iterdir()}
    except OSError as exc:
        raise ImageBackupRefusal(
            "The protected backup folder could not be read; nothing was inspected."
        ) from exc
    issues: list[str] = []
    for name in declared:
        if name not in actual:
            issues.append(f"{name} is missing from the retained backup.")
    for name in sorted(actual - set(declared) - {RECEIPT_NAME}):
        issues.append(f"{name} is in the retained folder but not in its receipt.")

    source = Path(str(receipt["source"]))
    members: list[RetainedMember] = []
    retained_changed = False
    source_state = "unchanged"
    for entry in family:
        name = str(entry["name"])
        size = int(entry["size"])
        sha = str(entry["sha256"])
        retained = file_fingerprint(folder / name)
        state = "identical"
        current_size: int | None = None
        current_sha = ""
        if not retained.get("exists"):
            state = "unreadable"
            retained_changed = True
        elif int(retained["size"]) != size or str(retained["sha256"]) != sha:
            state = "changed"
            retained_changed = True
            issues.append(f"{name} no longer matches what the receipt recorded.")
        original = file_fingerprint(source.parent / name)
        if not original.get("exists"):
            source_state = "missing"
        else:
            current_size = int(original["size"])
            current_sha = str(original["sha256"])
            if current_size != size or current_sha != sha:
                if source_state != "missing":
                    source_state = "changed"
        members.append(
            RetainedMember(
                name=name,
                size=size,
                sha256=sha,
                state=state,
                current_size=current_size,
                current_sha256=current_sha,
            )
        )

    if issues:
        integrity = "incomplete" if any("missing from" in item for item in issues) else "changed"
    elif retained_changed:
        integrity = "changed"
    else:
        integrity = "verified"
    return BackupInspection(
        destination=folder,
        root=root,
        source=source,
        created_at=str(receipt.get("created_at", "")),
        integrity=integrity,
        source_state=source_state,
        issues=tuple(issues),
        members=tuple(members),
    )


def inspect_backup(destination: str | Path, *, root: str | Path) -> BackupInspection:
    """Read one retained backup inside the saved root; never writes anything."""
    root_path = Path(root).expanduser().absolute()
    folder = Path(destination).expanduser().absolute()
    if not root_path.is_dir():
        raise ImageBackupRefusal(
            "The protected image backups folder is missing or was not chosen."
        )
    try:
        _assert_unredirected(root_path)
        _assert_unredirected(folder)
    except RuntimeError as exc:
        raise ImageBackupRefusal(str(exc)) from exc
    if _redirected(folder):
        raise ImageBackupRefusal(
            "The retained backup is a link or reparse point; it was not inspected."
        )
    if folder.parent.resolve() != root_path.resolve():
        raise ImageBackupRefusal(
            "That folder is not directly inside the saved protected image backups "
            "folder; it was not inspected."
        )
    if not folder.is_dir():
        raise ImageBackupRefusal(
            "The retained backup folder is missing; nothing was inspected."
        )
    receipt = _read_receipt(folder)
    return _inspect_family(folder, root_path, receipt)


MAX_THUMBNAIL_BYTES = 24 * 1024 * 1024


@dataclass(frozen=True)
class RetainedImageBytes:
    """Exact verified bytes of one retained image, ready for a bounded decode."""

    member: str
    size: int
    sha256: str
    data: bytes = field(repr=False)


def retained_image_bytes(
    inspection: BackupInspection,
    *,
    max_bytes: int = MAX_THUMBNAIL_BYTES,
) -> RetainedImageBytes:
    """Read the verified retained image, bounded and read-only.

    Only a verified inspection is rendered, and its retained member is re-hashed
    immediately before the bytes are returned. The current source file is never
    read here, so a missing or different current image cannot stand in for the
    retained pixels.
    """
    if not inspection.verified:
        raise ImageBackupRefusal(
            "This retained version is not verified, so its image is not previewed."
        )
    member_name = inspection.source.name
    member = next(
        (item for item in inspection.members if item.name == member_name), None,
    )
    if member is None:
        raise ImageBackupRefusal(
            "The retained backup does not contain the source image file."
        )
    if member.state != "identical":
        raise ImageBackupRefusal(
            "The retained image no longer matches its receipt; it is not previewed."
        )

    folder = inspection.destination.absolute()
    try:
        folder.relative_to(inspection.root.absolute())
    except ValueError as exc:
        raise ImageBackupRefusal(
            "The retained folder is not inside the protected root; nothing is previewed."
        ) from exc
    path = folder / member_name
    if path.parent != folder or Path(member_name).name != member_name:
        raise ImageBackupRefusal(
            "The retained image path is not a direct child of its backup folder."
        )
    try:
        _assert_unredirected(path)
    except RuntimeError as exc:
        raise ImageBackupRefusal(
            "The retained image cannot be read through a redirected path; nothing is previewed."
        ) from exc

    try:
        raw, identity = read_stable_training_source(path, max_bytes=max_bytes)
    except ValueError as exc:
        raise ImageBackupRefusal(
            f"{member_name} is larger than the bounded preview read limit, "
            "so it is not previewed."
        ) from exc
    except (OSError, RuntimeError) as exc:
        raise ImageBackupRefusal(
            "The retained image could not be read safely; it is not previewed."
        ) from exc

    if len(raw) != member.size or str(identity["sha256"]) != member.sha256:
        raise ImageBackupRefusal(
            "The retained image changed after it was verified; it is not previewed."
        )
    return RetainedImageBytes(
        member=member_name,
        size=len(raw),
        sha256=str(identity["sha256"]),
        data=raw,
    )


MAX_COMPARE_BYTES = 24 * 1024 * 1024


@dataclass(frozen=True)
class CurrentImageBytes:
    """Exact bytes of the *current* file, admitted by an explicit selection."""

    path: Path
    member: str
    size: int
    sha256: str
    identical_to_retained: bool
    data: bytes = field(repr=False)


def _same_source(candidate: Path, recorded: Path) -> bool:
    """Compare two absolute paths as source identity, platform-portably."""
    def key(path: Path) -> str:
        return os.path.normcase(os.path.abspath(str(path)))

    return key(candidate) == key(recorded)


def compare_current_image_bytes(
    inspection: BackupInspection,
    *,
    admitted_source: str | Path | None,
    max_bytes: int = MAX_COMPARE_BYTES,
) -> CurrentImageBytes:
    """Read the current image for a side-by-side comparison, bounded and read-only.

    The current file is never taken from the receipt. The caller must pass the
    file the user explicitly admitted (the selected source or a file the user
    picked themselves), and that path must resolve to the exact source identity
    the receipt records. Links, reparse points, non-files, oversized input and
    unverified retained versions are refused with a reason; the retained preview
    is unaffected and nothing is written.
    """
    if admitted_source is None or not str(admitted_source).strip():
        raise ImageBackupRefusal(
            "No current image file was selected, so there is nothing to compare."
        )
    if type(max_bytes) is not int or max_bytes <= 0:
        raise ImageBackupRefusal("The comparison byte limit is invalid.")
    if not inspection.verified:
        raise ImageBackupRefusal(
            "This retained version is not verified, so it is not compared."
        )
    member = next(
        (item for item in inspection.members if item.name == inspection.source.name),
        None,
    )
    if member is None:
        raise ImageBackupRefusal(
            "The retained backup does not contain the source image file."
        )

    admitted = Path(admitted_source).expanduser().absolute()
    if not _same_source(admitted, inspection.source):
        raise ImageBackupRefusal(
            "The chosen file is not the current source image recorded by this "
            "receipt, so it is not compared."
        )
    try:
        present = admitted.is_file()
    except OSError:
        present = False
    if not present:
        raise ImageBackupRefusal(
            "The current source file is missing; only the retained version is shown."
        )
    try:
        _assert_unredirected(admitted)
    except RuntimeError as exc:
        raise ImageBackupRefusal(
            "The current image cannot be read through a redirected path, so it "
            "is not compared."
        ) from exc

    try:
        raw, identity = read_stable_training_source(admitted, max_bytes=max_bytes)
    except ValueError as exc:
        raise ImageBackupRefusal(
            f"{admitted.name} is larger than the bounded comparison read limit, "
            "so the current image is not shown."
        ) from exc
    except (OSError, RuntimeError) as exc:
        raise ImageBackupRefusal(
            "The current image could not be read safely, so it is not shown."
        ) from exc

    sha = str(identity["sha256"])
    return CurrentImageBytes(
        path=admitted,
        member=member.name,
        size=len(raw),
        sha256=sha,
        identical_to_retained=(len(raw) == member.size and sha == member.sha256),
        data=raw,
    )


# ---------------------------------------------------------------------------
# Read-only listing of the saved root, for the backup version browser
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RetainedBackupSummary:
    """One receipt-attributed retained folder, without hashing its members."""

    destination: Path
    source: Path
    created_at: str
    member_count: int
    total_bytes: int
    source_present: bool

    @property
    def source_name(self) -> str:
        return self.source.name


@dataclass(frozen=True)
class UnverifiableBackupFolder:
    """A direct child folder that cannot be attributed to any source."""

    destination: Path
    reason: str


@dataclass(frozen=True)
class RetainedBackupListing:
    """Everything the browser may show for the configured protected root."""

    root: Path
    backups: tuple[RetainedBackupSummary, ...]
    unverifiable: tuple[UnverifiableBackupFolder, ...]


def _source_present(source: Path) -> bool:
    try:
        return source.is_file()
    except OSError:
        return False


def list_retained_backups(
    policy: ExternalWritePolicy,
    registry=None,
) -> RetainedBackupListing:
    """List the saved root's direct child backups by their own receipts.

    Only the configured protected root is read. Member bytes are not hashed
    here; a selected version is verified with :func:`inspect_backup`. Folders a
    receipt cannot vouch for are returned separately as unverifiable, never
    attributed to a source by name.
    """
    root = _retained_root(policy, registry)
    if not root.is_dir():
        raise ImageBackupRefusal(
            "The protected image backups folder is missing; choose the existing "
            "folder in Setup > Libraries & Storage."
        )
    backups: list[RetainedBackupSummary] = []
    unverifiable: list[UnverifiableBackupFolder] = []
    for folder in _retained_folders(root):
        try:
            receipt = _read_receipt(folder)
        except ImageBackupRefusal as exc:
            unverifiable.append(UnverifiableBackupFolder(folder, str(exc)))
            continue
        source = Path(str(receipt["source"]))
        backups.append(
            RetainedBackupSummary(
                destination=folder,
                source=source,
                created_at=str(receipt.get("created_at", "")),
                member_count=len(receipt["family"]),
                total_bytes=sum(int(member["size"]) for member in receipt["family"]),
                source_present=_source_present(source),
            )
        )
    backups.sort(
        key=lambda item: (
            str(item.source).casefold(),
            item.created_at,
            item.destination.name,
        )
    )
    unverifiable.sort(key=lambda item: item.destination.name.casefold())
    return RetainedBackupListing(
        root=root,
        backups=tuple(backups),
        unverifiable=tuple(unverifiable),
    )


def filter_retained_backups(
    listing: RetainedBackupListing,
    query: str,
) -> tuple[RetainedBackupSummary, ...]:
    """Filter by source identity (full path) or retained folder name."""
    needle = query.strip().casefold()
    if not needle:
        return listing.backups
    return tuple(
        item
        for item in listing.backups
        if needle in str(item.source).casefold()
        or needle in item.destination.name.casefold()
    )


def find_source_backups(
    source: str | Path,
    policy: ExternalWritePolicy,
    registry=None,
) -> tuple[BackupInspection, ...]:
    """List the retained backups whose receipts name exactly this source image."""
    root = _retained_root(policy, registry)
    source_path = Path(source).expanduser().absolute()
    found: list[BackupInspection] = []
    for folder in _retained_folders(root):
        try:
            receipt = _read_receipt(folder)
        except ImageBackupRefusal:
            # Not attributable to any source by its own content: never guessed
            # from the folder name, and never reported as this image's backup.
            continue
        if Path(str(receipt["source"])).expanduser().absolute() != source_path:
            continue
        found.append(_inspect_family(folder, root, receipt))
    found.sort(key=lambda item: (item.created_at, item.destination.name))
    return tuple(found)


# ---------------------------------------------------------------------------
# Ingest handoff: one verified retained version returns as a new Ingest item
# ---------------------------------------------------------------------------

MAX_RECEIPT_BYTES = 256 * 1024


def _receipt_identity(folder: Path) -> str:
    """Hash the retained receipt without following a link or reading unbounded data."""
    path = folder / RECEIPT_NAME
    try:
        _assert_unredirected(path)
    except RuntimeError as exc:
        raise ImageBackupRefusal(
            "The backup receipt cannot be read through a redirected path."
        ) from exc
    try:
        if path.stat().st_size > MAX_RECEIPT_BYTES:
            raise ImageBackupRefusal("The backup receipt is unexpectedly large; it was not trusted.")
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as exc:
        raise ImageBackupRefusal("The backup receipt is missing or unreadable.") from exc


@dataclass(frozen=True)
class RetainedIngestHandoff:
    """Pin one verified retained backup family for an ordinary Ingest copy.

    This is the recovery path, not an overwrite restore: the retained family is
    copied into the configured Ingest folder as a new item through the normal
    Add Images preview and copy route. The receipt never supplies that
    destination, the current source is never required and never written, and
    the retained folder itself is read only.
    """

    root: Path
    destination: Path
    source: Path
    output: Path
    family: tuple[tuple[str, str, int], ...]
    receipt_sha256: str

    @classmethod
    def from_inspection(cls, inspection: BackupInspection) -> "RetainedIngestHandoff":
        if not isinstance(inspection, BackupInspection):
            raise ImageBackupRefusal(
                "Choose one verified protected backup version to copy into Ingest."
            )
        if not inspection.verified:
            raise ImageBackupRefusal(
                "This retained version is not verified, so it cannot be copied into Ingest."
            )
        name = inspection.source.name
        if Path(name).name != name or Path(name).suffix.casefold() not in IMG_EXTENSIONS:
            raise ImageBackupRefusal(
                "This retained family is not a supported Ingest image type; nothing was copied."
            )
        member = next((item for item in inspection.members if item.name == name), None)
        if member is None or member.state != "identical":
            raise ImageBackupRefusal(
                "The retained source image is missing or changed in the backup; nothing was copied."
            )
        folder = inspection.destination.absolute()
        output = folder / name
        if output.parent != folder:
            raise ImageBackupRefusal(
                "The retained image is not a direct child of its backup folder."
            )
        try:
            _assert_unredirected(output)
        except RuntimeError as exc:
            raise ImageBackupRefusal(
                "The retained image cannot be read through a redirected path."
            ) from exc
        return cls(
            root=inspection.root.absolute(),
            destination=folder,
            source=inspection.source,
            output=output,
            family=tuple(
                (item.name, item.sha256, item.size) for item in inspection.members
            ),
            receipt_sha256=_receipt_identity(folder),
        )

    @property
    def source_name(self) -> str:
        return self.source.name

    @property
    def total_bytes(self) -> int:
        return sum(size for _name, _sha, size in self.family)

    def verify(self) -> tuple[tuple[str, str], ...]:
        """Recheck the same receipt and every retained member; never adopt new bytes."""
        try:
            current = inspect_backup(self.destination, root=self.root)
        except (ImageBackupRefusal, OSError, RuntimeError) as exc:
            raise ImageBackupRefusal(
                f"This retained version can no longer be verified. Nothing was imported. {exc}"
            ) from exc
        if not current.verified:
            raise ImageBackupRefusal(
                "This retained version changed after review. Nothing was imported. "
                "Open Protected Backups and review it again."
            )
        if not _same_source(current.source, self.source):
            raise ImageBackupRefusal(
                "The retained receipt now names a different source. Nothing was imported."
            )
        if tuple((item.name, item.sha256, item.size) for item in current.members) != self.family:
            raise ImageBackupRefusal(
                "The retained family changed after review. Nothing was imported. "
                "Open Protected Backups and review it again."
            )
        if _receipt_identity(current.destination) != self.receipt_sha256:
            raise ImageBackupRefusal(
                "The retained receipt changed after review. Nothing was imported. "
                "Open Protected Backups and review it again."
            )
        return tuple(
            (str(self.destination / name), sha)
            for name, sha, _size in self.family
        )
