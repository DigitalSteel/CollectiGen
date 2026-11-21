from __future__ import annotations

import base64
import hashlib
import json
import os
import posixpath
import re
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable, Iterable, Mapping, Sequence
from urllib.parse import unquote


MANIFEST_SCHEMA_VERSION = 1
PLAN_SCHEMA_VERSION = 1
REQUEST_SCHEMA_VERSION = 1
CANONICAL_MANIFEST_PATH = PurePosixPath("docs/history/index.json")

KIND_ARCHIVE_ROOTS = {
    "roadmap_task": PurePosixPath("docs/history/roadmap"),
    "bug": PurePosixPath("docs/history/bugs"),
    "changelog_release": PurePosixPath("docs/history/changelog"),
    "contract": PurePosixPath("docs/history/contracts"),
}

SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ANCHOR_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._:-]*$")
TASK_ID_SOURCE = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+"
TASK_ID_PATTERN = re.compile(rf"^{TASK_ID_SOURCE}$")
BUG_ID_PATTERN = re.compile(r"^BUG-\d{3}$")
RELEASE_ID_PATTERN = re.compile(r"^v\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.-]+)?$")

TASK_LINE_PATTERN = re.compile(
    rf"^\s*-\s+\[(?P<status>[ xX])\]\s+\*\*(?P<task_id>{TASK_ID_SOURCE})\s+—"
)
BUG_LINE_PATTERN = re.compile(r"^### (?P<bug_id>BUG-\d{3})\s+—\s+")
STATUS_LINE_PATTERN = re.compile(r"^- \*\*Status:\*\*\s*(?P<status>.+?)\s*$")
HEADING_PATTERN = re.compile(r"^(?P<marks>#{1,6})\s+(?P<title>.+?)\s*$")
LINK_PATTERN = re.compile(r"!?\[[^\]]*\]\((?P<target>[^)]+)\)")
EXPLICIT_ANCHOR_PATTERN = re.compile(
    r"<a\s+(?:id|name)=[\"'](?P<anchor>[^\"']+)[\"']\s*></a>",
    re.IGNORECASE,
)
STABLE_REFERENCE_PATTERN = re.compile(rf"\b(?:BUG-\d{{3}}|{TASK_ID_SOURCE})\b")


class DocumentationArchiveError(ValueError):
    pass


@dataclass(frozen=True)
class ManifestEntry:
    kind: str
    stable_id: str
    original_file: str
    source_anchor: str
    archive_file: str
    archive_anchor: str
    source_commit: str | None
    payload_sha256: str
    payload_size_bytes: int
    cohort: str
    archived_at: str
    live_stub: str

    @property
    def key(self) -> tuple[str, str]:
        return self.kind, self.stable_id

    def to_dict(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "stable_id": self.stable_id,
            "original_file": self.original_file,
            "source_anchor": self.source_anchor,
            "archive_file": self.archive_file,
            "archive_anchor": self.archive_anchor,
            "source_commit": self.source_commit,
            "payload_sha256": self.payload_sha256,
            "payload_size_bytes": self.payload_size_bytes,
            "cohort": self.cohort,
            "archived_at": self.archived_at,
            "live_stub": self.live_stub,
        }


@dataclass(frozen=True)
class ArchiveManifest:
    entries: tuple[ManifestEntry, ...]

    def find(self, kind: str, stable_id: str) -> ManifestEntry | None:
        key = (kind, stable_id)
        return next((entry for entry in self.entries if entry.key == key), None)

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "entries": [entry.to_dict() for entry in sorted(self.entries, key=_entry_sort_key)],
        }


@dataclass(frozen=True)
class LocatedBlock:
    start: int
    end: int
    start_line: int
    end_line: int
    payload: bytes


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _entry_sort_key(entry: ManifestEntry) -> tuple[str, str, str, str]:
    return entry.kind, entry.stable_id, entry.archive_file, entry.archive_anchor


def _require_string(mapping: Mapping[str, object], field: str) -> str:
    value = mapping.get(field)
    if not isinstance(value, str) or not value:
        raise DocumentationArchiveError(f"Manifest field {field!r} must be a non-empty string")
    return value


def _validate_stable_id(kind: str, stable_id: str) -> None:
    patterns = {
        "roadmap_task": TASK_ID_PATTERN,
        "bug": BUG_ID_PATTERN,
        "changelog_release": RELEASE_ID_PATTERN,
        "contract": re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$"),
    }
    pattern = patterns.get(kind)
    if pattern is None:
        raise DocumentationArchiveError(f"Unknown archive record kind: {kind!r}")
    if not pattern.fullmatch(stable_id):
        raise DocumentationArchiveError(
            f"Invalid stable ID {stable_id!r} for archive kind {kind!r}"
        )


def _validate_source_file(kind: str, source_file: str) -> None:
    expected = {
        "roadmap_task": "docs/ROADMAP.md",
        "bug": "docs/BUG_BACKLOG.md",
        "changelog_release": "CHANGELOG.md",
    }
    if kind in expected and source_file != expected[kind]:
        raise DocumentationArchiveError(
            f"{kind} records must come from {expected[kind]}"
        )
    if kind == "contract":
        path = PurePosixPath(source_file)
        if (
            path.suffix.casefold() != ".md"
            or not path.is_relative_to(PurePosixPath("docs"))
            or path.is_relative_to(PurePosixPath("docs/history"))
        ):
            raise DocumentationArchiveError(
                "contract records must come from a live Markdown file under docs/"
            )


def _normalize_relative_path(value: str, *, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise DocumentationArchiveError(f"{field} must be a non-empty repository-relative path")
    if "\\" in value or re.match(r"^[A-Za-z]:", value):
        raise DocumentationArchiveError(f"{field} must use repository-relative POSIX paths: {value!r}")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise DocumentationArchiveError(f"Unsafe {field}: {value!r}")
    return path.as_posix()


def resolve_repository_path(
    root: Path,
    value: str,
    *,
    field: str,
    required_prefix: PurePosixPath | None = None,
) -> Path:
    normalized = _normalize_relative_path(value, field=field)
    relative = PurePosixPath(normalized)
    if required_prefix is not None and not relative.is_relative_to(required_prefix):
        raise DocumentationArchiveError(
            f"{field} must remain under {required_prefix.as_posix()}: {value!r}"
        )
    canonical_root = root.resolve()
    logical = canonical_root
    for part in relative.parts:
        logical = logical / part
        if logical.exists() and (
            logical.is_symlink() or logical.resolve() != logical
        ):
            raise DocumentationArchiveError(
                f"{field} uses a symlink or junction: {value!r}"
            )
    resolved = (canonical_root / Path(*relative.parts)).resolve()
    if not resolved.is_relative_to(canonical_root):
        raise DocumentationArchiveError(f"{field} escapes the repository root: {value!r}")
    if required_prefix is not None:
        physical_prefix = (
            canonical_root / Path(*required_prefix.parts)
        ).resolve()
        if not resolved.is_relative_to(physical_prefix):
            raise DocumentationArchiveError(
                f"{field} escapes its required history root: {value!r}"
            )
    return resolved


def canonical_manifest_path(root: Path, path: Path | None = None) -> Path:
    root = root.resolve()
    logical = root / Path(*CANONICAL_MANIFEST_PATH.parts)
    candidate = path or logical
    if not candidate.is_absolute():
        candidate = root / candidate
    if Path(os.path.abspath(candidate)) != logical:
        raise DocumentationArchiveError(
            "Archive manifest must be the canonical docs/history/index.json"
        )
    return resolve_repository_path(
        root,
        CANONICAL_MANIFEST_PATH.as_posix(),
        field="archive manifest",
        required_prefix=PurePosixPath("docs/history"),
    )


def _manifest_entry_from_dict(raw: object) -> ManifestEntry:
    if not isinstance(raw, Mapping):
        raise DocumentationArchiveError("Every archive manifest entry must be an object")
    kind = _require_string(raw, "kind")
    stable_id = _require_string(raw, "stable_id")
    _validate_stable_id(kind, stable_id)
    original_file = _normalize_relative_path(
        _require_string(raw, "original_file"), field="original_file"
    )
    _validate_source_file(kind, original_file)
    archive_file = _normalize_relative_path(
        _require_string(raw, "archive_file"), field="archive_file"
    )
    required_root = KIND_ARCHIVE_ROOTS[kind]
    if not PurePosixPath(archive_file).is_relative_to(required_root):
        raise DocumentationArchiveError(
            f"Archive path for {kind}:{stable_id} must remain under "
            f"{required_root.as_posix()}"
        )
    source_anchor = _require_string(raw, "source_anchor")
    archive_anchor = _require_string(raw, "archive_anchor")
    if not ANCHOR_PATTERN.fullmatch(source_anchor):
        raise DocumentationArchiveError(f"Invalid source anchor: {source_anchor!r}")
    if not ANCHOR_PATTERN.fullmatch(archive_anchor):
        raise DocumentationArchiveError(f"Invalid archive anchor: {archive_anchor!r}")
    payload_sha256 = _require_string(raw, "payload_sha256").casefold()
    if not SHA256_PATTERN.fullmatch(payload_sha256):
        raise DocumentationArchiveError(
            f"Invalid payload SHA-256 for {kind}:{stable_id}"
        )
    payload_size = raw.get("payload_size_bytes")
    if not isinstance(payload_size, int) or isinstance(payload_size, bool) or payload_size < 0:
        raise DocumentationArchiveError(
            f"payload_size_bytes for {kind}:{stable_id} must be a non-negative integer"
        )
    archived_at = _require_string(raw, "archived_at")
    if not DATE_PATTERN.fullmatch(archived_at):
        raise DocumentationArchiveError(
            f"archived_at for {kind}:{stable_id} must use YYYY-MM-DD"
        )
    source_commit = raw.get("source_commit")
    if source_commit is not None and not isinstance(source_commit, str):
        raise DocumentationArchiveError("source_commit must be a string or null")
    live_stub = _require_string(raw, "live_stub")
    return ManifestEntry(
        kind=kind,
        stable_id=stable_id,
        original_file=original_file,
        source_anchor=source_anchor,
        archive_file=archive_file,
        archive_anchor=archive_anchor,
        source_commit=source_commit or None,
        payload_sha256=payload_sha256,
        payload_size_bytes=payload_size,
        cohort=_require_string(raw, "cohort"),
        archived_at=archived_at,
        live_stub=live_stub,
    )


def manifest_bytes(manifest: ArchiveManifest) -> bytes:
    return (
        json.dumps(manifest.to_dict(), indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    ).encode("utf-8")


def parse_manifest_bytes(data: bytes, root: Path) -> ArchiveManifest:
    try:
        raw = json.loads(data.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise DocumentationArchiveError(f"Could not read archive manifest: {error}") from error
    if not isinstance(raw, Mapping) or raw.get("schema_version") != MANIFEST_SCHEMA_VERSION:
        raise DocumentationArchiveError(
            f"Archive manifest schema_version must be {MANIFEST_SCHEMA_VERSION}"
        )
    raw_entries = raw.get("entries")
    if not isinstance(raw_entries, list):
        raise DocumentationArchiveError("Archive manifest entries must be a list")
    entries = tuple(_manifest_entry_from_dict(item) for item in raw_entries)
    keys: set[tuple[str, str]] = set()
    routes: set[tuple[str, str]] = set()
    for entry in entries:
        if entry.key in keys:
            raise DocumentationArchiveError(
                f"Duplicate archive stable ID route: {entry.kind}:{entry.stable_id}"
            )
        keys.add(entry.key)
        route = (entry.archive_file, entry.archive_anchor)
        if route in routes:
            raise DocumentationArchiveError(
                f"Duplicate archive target/anchor route: {entry.archive_file}#{entry.archive_anchor}"
            )
        routes.add(route)
        resolve_repository_path(root, entry.original_file, field="original_file")
        resolve_repository_path(
            root,
            entry.archive_file,
            field="archive_file",
            required_prefix=KIND_ARCHIVE_ROOTS[entry.kind],
        )
    return ArchiveManifest(entries=tuple(sorted(entries, key=_entry_sort_key)))


def load_manifest(
    path: Path,
    root: Path,
    *,
    allow_missing: bool = False,
) -> ArchiveManifest:
    path = canonical_manifest_path(root, path)
    if not path.exists():
        if allow_missing:
            return ArchiveManifest(entries=())
        raise DocumentationArchiveError(f"Archive manifest does not exist: {path}")
    try:
        data = path.read_bytes()
    except OSError as error:
        raise DocumentationArchiveError(f"Could not read archive manifest: {error}") from error
    return parse_manifest_bytes(data, root)


def _record_token(entry: ManifestEntry | Mapping[str, object]) -> str:
    if isinstance(entry, ManifestEntry):
        kind, stable_id = entry.kind, entry.stable_id
    else:
        kind, stable_id = str(entry["kind"]), str(entry["stable_id"])
    token = f"{kind}:{stable_id}"
    if "-->" in token or "\n" in token or "\r" in token:
        raise DocumentationArchiveError(f"Unsafe archive record token: {token!r}")
    return token


def _start_marker(entry: ManifestEntry | Mapping[str, object]) -> bytes:
    return f"<!-- collectigen-history:start {_record_token(entry)} -->\n".encode("ascii")


def _end_marker(entry: ManifestEntry | Mapping[str, object]) -> bytes:
    return f"<!-- collectigen-history:end {_record_token(entry)} -->".encode("ascii")


def expected_route(entry: ManifestEntry, root: Path) -> str:
    source = resolve_repository_path(root, entry.original_file, field="original_file")
    archive = resolve_repository_path(
        root,
        entry.archive_file,
        field="archive_file",
        required_prefix=KIND_ARCHIVE_ROOTS[entry.kind],
    )
    relative = posixpath.relpath(archive.as_posix(), source.parent.as_posix())
    return f"{relative}#{entry.archive_anchor}"


def read_archived_payload(root: Path, entry: ManifestEntry) -> bytes:
    archive_path = resolve_repository_path(
        root,
        entry.archive_file,
        field="archive_file",
        required_prefix=KIND_ARCHIVE_ROOTS[entry.kind],
    )
    if not archive_path.is_file():
        raise DocumentationArchiveError(
            f"Archive target is missing for {entry.kind}:{entry.stable_id}: {entry.archive_file}"
        )
    data = archive_path.read_bytes()
    anchor = f'<a id="{entry.archive_anchor}"></a>'.encode("utf-8")
    if data.count(anchor) != 1:
        raise DocumentationArchiveError(
            f"Archive anchor for {entry.kind}:{entry.stable_id} is missing or duplicated"
        )
    marker = _start_marker(entry)
    if data.count(marker) != 1:
        raise DocumentationArchiveError(
            f"Archive payload marker for {entry.kind}:{entry.stable_id} is missing or duplicated"
        )
    start = data.index(marker) + len(marker)
    end = start + entry.payload_size_bytes
    payload = data[start:end]
    expected_end = b"\n" + _end_marker(entry)
    if data[end:end + len(expected_end)] != expected_end:
        raise DocumentationArchiveError(
            f"Archive payload boundary is invalid for {entry.kind}:{entry.stable_id}"
        )
    if sha256_bytes(payload) != entry.payload_sha256:
        raise DocumentationArchiveError(
            f"Archive payload hash is wrong for {entry.kind}:{entry.stable_id}"
        )
    return payload


def validate_manifest_topology(
    root: Path,
    manifest: ArchiveManifest,
    *,
    validate_live_stubs: bool = True,
) -> tuple[str, ...]:
    errors: list[str] = []
    for entry in manifest.entries:
        try:
            read_archived_payload(root, entry)
        except (OSError, DocumentationArchiveError) as error:
            errors.append(str(error))
            continue
        if not validate_live_stubs:
            continue
        try:
            source_path = resolve_repository_path(
                root, entry.original_file, field="original_file"
            )
            source_bytes = source_path.read_bytes()
            source = source_bytes.decode("utf-8")
        except (OSError, UnicodeError, DocumentationArchiveError) as error:
            errors.append(str(error))
            continue
        route = expected_route(entry, root)
        if route not in entry.live_stub:
            errors.append(
                f"Expected live stub for {entry.kind}:{entry.stable_id} does not route to {route}"
            )
        stub_count = source.count(_stub_bytes(entry.live_stub, source_bytes).decode("utf-8"))
        if stub_count != 1:
            reopened_route = False
            if entry.kind == "roadmap_task":
                matches = [
                    match
                    for line in source.splitlines()
                    for match in [TASK_LINE_PATTERN.match(line)]
                    if match and match.group("task_id") == entry.stable_id
                ]
                occurrences = len(matches)
                reopened_route = (
                    occurrences == 1
                    and matches[0].group("status") == " "
                    and route in source
                )
            elif entry.kind == "bug":
                occurrences = sum(
                    bool(match and match.group("bug_id") == entry.stable_id)
                    for line in source.splitlines()
                    for match in [BUG_LINE_PATTERN.match(line)]
                )
                reopened_route = occurrences == 1 and route in source
            elif entry.kind == "changelog_release":
                occurrences = sum(
                    line == f"## {entry.stable_id}" or line.startswith(f"## {entry.stable_id} ")
                    for line in source.splitlines()
                )
            else:
                occurrences = _headings(source).get(entry.source_anchor, 0)
            if not reopened_route:
                errors.append(
                    f"Expected exact live stub or valid reopened route for "
                    f"{entry.kind}:{entry.stable_id} is missing or duplicated"
                )
    return tuple(errors)


def load_history_payload(
    root: Path,
    manifest_path: Path,
    kind: str,
    stable_id: str,
) -> tuple[ManifestEntry, bytes]:
    manifest = load_manifest(manifest_path, root)
    entry = manifest.find(kind, stable_id)
    if entry is None:
        raise DocumentationArchiveError(
            f"No archived history route for {kind}:{stable_id}"
        )
    return entry, read_archived_payload(root, entry)


def markdown_anchor(value: str) -> str:
    value = re.sub(r"<[^>]+>", "", value.strip().casefold())
    value = re.sub(r"[^\w\- ]", "", value, flags=re.UNICODE)
    value = re.sub(r"\s", "-", value).strip("-")
    return value


def _decoded_lines(data: bytes) -> list[tuple[int, int, str]]:
    try:
        raw_lines = data.splitlines(keepends=True)
        decoded = [line.decode("utf-8") for line in raw_lines]
    except UnicodeDecodeError as error:
        raise DocumentationArchiveError("Documentation inputs must be UTF-8") from error
    result: list[tuple[int, int, str]] = []
    offset = 0
    for raw, text in zip(raw_lines, decoded):
        result.append((offset, offset + len(raw), text.rstrip("\r\n")))
        offset += len(raw)
    if not raw_lines or offset < len(data):
        result.append((offset, len(data), data[offset:].decode("utf-8")))
    return result


def _block_from_lines(
    data: bytes,
    lines: Sequence[tuple[int, int, str]],
    start_index: int,
    end_index: int,
) -> LocatedBlock:
    start = lines[start_index][0]
    end = lines[end_index][0] if end_index < len(lines) else len(data)
    return LocatedBlock(
        start=start,
        end=end,
        start_line=start_index + 1,
        end_line=end_index,
        payload=data[start:end],
    )


def locate_record(data: bytes, record: Mapping[str, object]) -> LocatedBlock:
    kind = str(record.get("kind") or "")
    stable_id = str(record.get("stable_id") or "")
    _validate_stable_id(kind, stable_id)
    lines = _decoded_lines(data)
    starts: list[int] = []
    if kind == "roadmap_task":
        for index, (_, _, line) in enumerate(lines):
            match = TASK_LINE_PATTERN.match(line)
            if match and match.group("task_id") == stable_id:
                if match.group("status").casefold() != "x":
                    raise DocumentationArchiveError(
                        f"Unchecked roadmap task cannot be archived: {stable_id}"
                    )
                starts.append(index)
    elif kind == "bug":
        for index, (_, _, line) in enumerate(lines):
            match = BUG_LINE_PATTERN.match(line)
            if match and match.group("bug_id") == stable_id:
                starts.append(index)
    elif kind == "changelog_release":
        prefix = f"## {stable_id}"
        starts = [
            index for index, (_, _, line) in enumerate(lines)
            if line == prefix or line.startswith(prefix + " ")
        ]
    else:
        requested_anchor = str(record.get("source_anchor") or "")
        for index, (_, _, line) in enumerate(lines):
            match = HEADING_PATTERN.match(line)
            if match and markdown_anchor(match.group("title")) == requested_anchor:
                starts.append(index)
    if len(starts) != 1:
        raise DocumentationArchiveError(
            f"Expected exactly one live source block for {kind}:{stable_id}; found {len(starts)}"
        )
    start_index = starts[0]
    start_line = lines[start_index][2]
    start_heading = HEADING_PATTERN.match(start_line)
    end_index = len(lines)
    for index in range(start_index + 1, len(lines)):
        line = lines[index][2]
        if kind == "roadmap_task":
            if TASK_LINE_PATTERN.match(line) or re.match(r"^#{1,3}\s+", line):
                end_index = index
                break
        elif kind == "bug":
            if BUG_LINE_PATTERN.match(line) or (line.startswith("## ") and not line.startswith("### ")):
                end_index = index
                break
        elif kind == "changelog_release":
            if line.startswith("## ") and not line.startswith("### "):
                end_index = index
                break
        elif (match := HEADING_PATTERN.match(line)) and start_heading is not None:
            if len(match.group("marks")) <= len(start_heading.group("marks")):
                end_index = index
                break
    block = _block_from_lines(data, lines, start_index, end_index)
    if kind == "bug":
        text = block.payload.decode("utf-8")
        statuses = [
            match.group("status").strip().rstrip(".")
            for line in text.splitlines()
            if (match := STATUS_LINE_PATTERN.match(line))
        ]
        if len(statuses) != 1 or statuses[0] not in {"Resolved", "Closed — not a defect"}:
            raise DocumentationArchiveError(
                f"Bug archive source must have one resolved/closed Status field: {stable_id}"
            )
    if kind == "changelog_release" and stable_id.casefold() == "unreleased":
        raise DocumentationArchiveError("The Unreleased changelog section cannot be archived")
    return block


def _source_newline(data: bytes) -> bytes:
    first_lf = data.find(b"\n")
    if first_lf < 0:
        return b"\n"
    return b"\r\n" if first_lf > 0 and data[first_lf - 1:first_lf] == b"\r" else b"\n"


def _stub_bytes(text: str, source: bytes) -> bytes:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    newline = _source_newline(source).decode("ascii")
    return normalized.replace("\n", newline).encode("utf-8")


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(value: object, *, field: str) -> bytes:
    if not isinstance(value, str):
        raise DocumentationArchiveError(f"{field} must be base64 text")
    try:
        return base64.b64decode(value, validate=True)
    except ValueError as error:
        raise DocumentationArchiveError(f"{field} is not valid base64") from error


def _canonical_json_bytes(value: object) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def _route_for_paths(source_file: str, archive_file: str, archive_anchor: str) -> str:
    relative = posixpath.relpath(
        PurePosixPath(archive_file).as_posix(),
        PurePosixPath(source_file).parent.as_posix(),
    )
    return f"{relative}#{archive_anchor}"


def _validate_semantic_review(
    record: Mapping[str, object],
    live_stub: str,
    *,
    payload_text: str | None = None,
) -> dict[str, object]:
    review = record.get("semantic_review")
    if not isinstance(review, Mapping) or review.get("reviewed") is not True:
        raise DocumentationArchiveError(
            "Every archive request must include a human-reviewed semantic_review"
        )
    retained = review.get("retained")
    archived = review.get("archived")
    rewritten = review.get("rewritten")
    active = review.get("active_requirements")
    if not all(isinstance(value, list) for value in (retained, archived, rewritten, active)):
        raise DocumentationArchiveError(
            "semantic_review retained/archived/rewritten/active_requirements must be lists"
        )
    for sentence in [*retained, *active]:
        if not isinstance(sentence, str) or sentence not in live_stub:
            raise DocumentationArchiveError(
                f"Retained/active sentence is missing from the live stub: {sentence!r}"
            )
    normalized_rewrites: list[dict[str, str]] = []
    for rewrite in rewritten:
        if not isinstance(rewrite, Mapping):
            raise DocumentationArchiveError("semantic_review rewritten entries must be objects")
        source = rewrite.get("from")
        target = rewrite.get("to")
        if not isinstance(source, str) or not isinstance(target, str) or target not in live_stub:
            raise DocumentationArchiveError(
                "Every semantic rewrite needs string from/to values and its to text in the stub"
            )
        normalized_rewrites.append({"from": source, "to": target})
    for sentence in archived:
        if not isinstance(sentence, str) or not sentence:
            raise DocumentationArchiveError("semantic_review archived entries must be text")
    if payload_text is not None:
        source_lines = [line for line in payload_text.splitlines() if line.strip()]
        rewritten_sources = [item["from"] for item in normalized_rewrites]
        dispositions = [*retained, *archived, *rewritten_sources]
        source_counts = Counter(source_lines)
        disposition_counts = Counter(dispositions)
        missing = list((source_counts - disposition_counts).elements())
        extras = list((disposition_counts - source_counts).elements())
        if missing:
            raise DocumentationArchiveError(
                "semantic_review does not classify every nonblank source line; missing: "
                + repr(missing[0])
            )
        if extras:
            raise DocumentationArchiveError(
                "semantic_review contains a disposition that is not an exact source line: "
                + repr(extras[0])
            )
    if record.get("contains_local_only_data") is not False:
        raise DocumentationArchiveError(
            "Archive requests must explicitly confirm contains_local_only_data is false"
        )
    return {
        "reviewed": True,
        "retained": list(retained),
        "archived": list(archived),
        "rewritten": normalized_rewrites,
        "active_requirements": list(active),
    }


def _replace_blocks(
    source: bytes,
    records: Sequence[Mapping[str, object]],
    *,
    reverse: bool = False,
) -> bytes:
    result = source
    if reverse:
        for record in sorted(records, key=lambda item: int(item["start_byte"])):
            stub = _unb64(record["live_stub_base64"], field="live_stub_base64")
            payload = _unb64(record["payload_base64"], field="payload_base64")
            if result.count(stub) != 1:
                raise DocumentationArchiveError(
                    f"Applied live stub is missing or duplicated for {record['kind']}:{record['stable_id']}"
                )
            result = result.replace(stub, payload, 1)
        return result
    for record in sorted(records, key=lambda item: int(item["start_byte"]), reverse=True):
        start = int(record["start_byte"])
        end = int(record["end_byte"])
        payload = _unb64(record["payload_base64"], field="payload_base64")
        if result[start:end] != payload:
            raise DocumentationArchiveError(
                f"Frozen source range changed for {record['kind']}:{record['stable_id']}"
            )
        stub = _unb64(record["live_stub_base64"], field="live_stub_base64")
        result = result[:start] + stub + result[end:]
    return result


def _archive_bytes(
    cohort: str,
    archived_at: str,
    records: Sequence[Mapping[str, object]],
) -> bytes:
    chunks = [
        f"# {cohort} documentation history\n\n".encode("utf-8"),
        (
            f"Archived {archived_at}. Payloads below preserve their reviewed source bytes "
            "exactly; the live documents remain authoritative for current status and scope.\n\n"
        ).encode("utf-8"),
    ]
    for record in sorted(records, key=lambda item: (str(item["kind"]), str(item["stable_id"]))):
        anchor = str(record["archive_anchor"])
        chunks.append(f'<a id="{anchor}"></a>\n'.encode("utf-8"))
        chunks.append(_start_marker(record))
        chunks.append(_unb64(record["payload_base64"], field="payload_base64"))
        chunks.append(b"\n")
        chunks.append(_end_marker(record))
        chunks.append(b"\n\n")
    return b"".join(chunks)


def _plan_digest(plan: Mapping[str, object]) -> str:
    raw = dict(plan)
    raw.pop("plan_sha256", None)
    return sha256_bytes(_canonical_json_bytes(raw))


def validate_plan(plan: Mapping[str, object]) -> None:
    if plan.get("schema_version") != PLAN_SCHEMA_VERSION:
        raise DocumentationArchiveError(
            f"Archive plan schema_version must be {PLAN_SCHEMA_VERSION}"
        )
    expected = plan.get("plan_sha256")
    try:
        actual_digest = _plan_digest(plan)
    except (TypeError, ValueError) as error:
        raise DocumentationArchiveError(f"Archive plan is not deterministic JSON: {error}") from error
    if not isinstance(expected, str) or expected != actual_digest:
        raise DocumentationArchiveError("Archive plan fingerprint is missing or invalid")
    cohort = plan.get("cohort")
    archive_date = plan.get("archive_date")
    source_commit = plan.get("source_commit")
    if not isinstance(cohort, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", cohort):
        raise DocumentationArchiveError("Archive plan cohort is invalid")
    if not isinstance(archive_date, str) or not DATE_PATTERN.fullmatch(archive_date):
        raise DocumentationArchiveError("Archive plan date must use YYYY-MM-DD")
    if source_commit is not None and not isinstance(source_commit, str):
        raise DocumentationArchiveError("Archive plan source_commit must be text or null")
    if plan.get("manifest_file") != CANONICAL_MANIFEST_PATH.as_posix():
        raise DocumentationArchiveError(
            "Archive plan manifest_file must be docs/history/index.json"
        )
    records = plan.get("records")
    if not isinstance(records, list) or not records:
        raise DocumentationArchiveError("Archive plan must contain records")
    inputs = plan.get("inputs")
    outputs = plan.get("outputs")
    if not isinstance(inputs, Mapping) or not isinstance(outputs, Mapping):
        raise DocumentationArchiveError("Archive plan inputs/outputs are required")
    keys: set[tuple[str, str]] = set()
    routes: set[tuple[str, str]] = set()
    source_files: set[str] = set()
    archive_files: set[str] = set()
    for record in records:
        if not isinstance(record, Mapping):
            raise DocumentationArchiveError("Archive plan records must be objects")
        kind = _require_string(record, "kind")
        stable_id = _require_string(record, "stable_id")
        _validate_stable_id(kind, stable_id)
        source_file = _normalize_relative_path(
            _require_string(record, "source_file"), field="source_file"
        )
        _validate_source_file(kind, source_file)
        archive_file = _normalize_relative_path(
            _require_string(record, "archive_file"), field="archive_file"
        )
        if not PurePosixPath(archive_file).is_relative_to(KIND_ARCHIVE_ROOTS[kind]):
            raise DocumentationArchiveError(
                f"Archive plan target is outside the {kind} history root: {archive_file}"
            )
        source_anchor = _require_string(record, "source_anchor")
        archive_anchor = _require_string(record, "archive_anchor")
        if not ANCHOR_PATTERN.fullmatch(source_anchor) or not ANCHOR_PATTERN.fullmatch(archive_anchor):
            raise DocumentationArchiveError(
                f"Archive plan anchors are invalid for {kind}:{stable_id}"
            )
        key = (kind, stable_id)
        route = (archive_file, archive_anchor)
        if key in keys:
            raise DocumentationArchiveError(
                f"Duplicate archive plan stable ID: {kind}:{stable_id}"
            )
        if route in routes:
            raise DocumentationArchiveError(
                f"Duplicate archive plan route: {archive_file}#{archive_anchor}"
            )
        keys.add(key)
        routes.add(route)
        source_files.add(source_file)
        archive_files.add(archive_file)
        start = record.get("start_byte")
        end = record.get("end_byte")
        size = record.get("payload_size_bytes")
        if not all(isinstance(value, int) and not isinstance(value, bool) for value in (start, end, size)):
            raise DocumentationArchiveError(
                f"Archive plan byte ranges are invalid for {kind}:{stable_id}"
            )
        start = int(start)
        end = int(end)
        size = int(size)
        if start < 0 or end <= start or size != end - start:
            raise DocumentationArchiveError(
                f"Archive plan byte range is inconsistent for {kind}:{stable_id}"
            )
        payload = _unb64(record.get("payload_base64"), field="payload_base64")
        payload_hash = record.get("payload_sha256")
        if (
            len(payload) != size
            or not isinstance(payload_hash, str)
            or not SHA256_PATTERN.fullmatch(payload_hash)
            or sha256_bytes(payload) != payload_hash
        ):
            raise DocumentationArchiveError(
                f"Archive plan payload fingerprint is invalid for {kind}:{stable_id}"
            )
        live_stub = record.get("live_stub")
        live_stub_bytes = _unb64(record.get("live_stub_base64"), field="live_stub_base64")
        try:
            decoded_stub = live_stub_bytes.decode("utf-8")
            decoded_payload = payload.decode("utf-8")
        except UnicodeDecodeError as error:
            raise DocumentationArchiveError("Archive plan documentation must be UTF-8") from error
        if not isinstance(live_stub, str) or decoded_stub != live_stub:
            raise DocumentationArchiveError(
                f"Archive plan live stub is invalid for {kind}:{stable_id}"
            )
        _validate_semantic_review(
            record,
            live_stub,
            payload_text=decoded_payload,
        )

    def validate_hash_map(value: object, expected_paths: set[str], field: str) -> None:
        if not isinstance(value, Mapping) or set(value) != expected_paths:
            raise DocumentationArchiveError(f"Archive plan {field} paths are inconsistent")
        for path, digest in value.items():
            _normalize_relative_path(str(path), field=field)
            if not isinstance(digest, str) or not SHA256_PATTERN.fullmatch(digest):
                raise DocumentationArchiveError(f"Archive plan {field} hash is invalid")

    manifest_input_hash = inputs.get("manifest_sha256")
    manifest_input = _unb64(inputs.get("manifest_base64"), field="manifest_base64")
    if (
        not isinstance(manifest_input_hash, str)
        or not SHA256_PATTERN.fullmatch(manifest_input_hash)
        or sha256_bytes(manifest_input) != manifest_input_hash
    ):
        raise DocumentationArchiveError("Archive plan input manifest fingerprint is invalid")
    manifest_output_hash = outputs.get("manifest_sha256")
    if not isinstance(manifest_output_hash, str) or not SHA256_PATTERN.fullmatch(manifest_output_hash):
        raise DocumentationArchiveError("Archive plan output manifest fingerprint is invalid")
    absent = inputs.get("archive_targets_absent")
    if not isinstance(absent, list) or absent != sorted(archive_files):
        raise DocumentationArchiveError("Archive plan absent-target inventory is inconsistent")
    validate_hash_map(inputs.get("sources"), source_files, "input sources")
    validate_hash_map(outputs.get("sources"), source_files, "output sources")
    validate_hash_map(outputs.get("archives"), archive_files, "output archives")


def build_archive_plan(
    root: Path,
    request: Mapping[str, object],
    *,
    manifest_path: Path | None = None,
) -> dict[str, object]:
    if request.get("schema_version") != REQUEST_SCHEMA_VERSION:
        raise DocumentationArchiveError(
            f"Archive request schema_version must be {REQUEST_SCHEMA_VERSION}"
        )
    cohort = request.get("cohort")
    archived_at = request.get("archive_date")
    source_commit = request.get("source_commit")
    if not isinstance(cohort, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", cohort):
        raise DocumentationArchiveError("Archive cohort must be a stable path-safe label")
    if not isinstance(archived_at, str) or not DATE_PATTERN.fullmatch(archived_at):
        raise DocumentationArchiveError("Archive date must use YYYY-MM-DD")
    if source_commit is not None and not isinstance(source_commit, str):
        raise DocumentationArchiveError("source_commit must be a string or null")
    raw_records = request.get("records")
    if not isinstance(raw_records, list) or not raw_records:
        raise DocumentationArchiveError("Archive request records must be a non-empty list")

    root = root.resolve()
    manifest_path = canonical_manifest_path(root, manifest_path)
    manifest = load_manifest(manifest_path, root)
    manifest_before = manifest_path.read_bytes()
    if manifest_before != manifest_bytes(manifest):
        raise DocumentationArchiveError(
            "Archive manifest must use the deterministic canonical JSON representation"
        )

    source_cache: dict[str, bytes] = {}
    planned: list[dict[str, object]] = []
    seen_keys = {entry.key for entry in manifest.entries}
    seen_routes = {(entry.archive_file, entry.archive_anchor) for entry in manifest.entries}
    for raw in raw_records:
        if not isinstance(raw, Mapping):
            raise DocumentationArchiveError("Archive request records must be objects")
        kind = str(raw.get("kind") or "")
        stable_id = str(raw.get("stable_id") or "")
        _validate_stable_id(kind, stable_id)
        key = (kind, stable_id)
        if key in seen_keys:
            raise DocumentationArchiveError(f"Archive route already exists for {kind}:{stable_id}")
        seen_keys.add(key)
        source_file = _normalize_relative_path(
            str(raw.get("source_file") or ""), field="source_file"
        )
        _validate_source_file(kind, source_file)
        archive_file = _normalize_relative_path(
            str(raw.get("archive_file") or ""), field="archive_file"
        )
        required_root = KIND_ARCHIVE_ROOTS[kind]
        if not PurePosixPath(archive_file).is_relative_to(required_root):
            raise DocumentationArchiveError(
                f"Archive path for {kind}:{stable_id} must remain under {required_root.as_posix()}"
            )
        source_path = resolve_repository_path(root, source_file, field="source_file")
        archive_path = resolve_repository_path(
            root, archive_file, field="archive_file", required_prefix=required_root
        )
        if not source_path.is_file():
            raise DocumentationArchiveError(f"Archive source does not exist: {source_file}")
        if archive_path.exists():
            raise DocumentationArchiveError(f"Archive target collision: {archive_file}")
        archive_anchor = str(raw.get("archive_anchor") or "")
        source_anchor = str(raw.get("source_anchor") or "")
        if not ANCHOR_PATTERN.fullmatch(archive_anchor):
            raise DocumentationArchiveError(f"Invalid archive anchor: {archive_anchor!r}")
        if not ANCHOR_PATTERN.fullmatch(source_anchor):
            raise DocumentationArchiveError(f"Invalid source anchor: {source_anchor!r}")
        route = (archive_file, archive_anchor)
        if route in seen_routes:
            raise DocumentationArchiveError(
                f"Archive target/anchor collision: {archive_file}#{archive_anchor}"
            )
        seen_routes.add(route)
        source = source_cache.setdefault(source_file, source_path.read_bytes())
        located = locate_record(source, raw)
        live_stub_text = raw.get("live_stub")
        if not isinstance(live_stub_text, str) or not live_stub_text:
            raise DocumentationArchiveError("Archive request live_stub must be non-empty text")
        stub = _stub_bytes(live_stub_text, source)
        decoded_stub = stub.decode("utf-8")
        expected_link = _route_for_paths(source_file, archive_file, archive_anchor)
        if expected_link not in decoded_stub:
            raise DocumentationArchiveError(
                f"Live stub for {kind}:{stable_id} must route to {expected_link}"
            )
        if kind == "roadmap_task":
            match = next(
                (TASK_LINE_PATTERN.match(line) for line in decoded_stub.splitlines()
                 if TASK_LINE_PATTERN.match(line)),
                None,
            )
            if not match or match.group("task_id") != stable_id or match.group("status").casefold() != "x":
                raise DocumentationArchiveError(
                    f"Roadmap live stub must retain one checked marker for {stable_id}"
                )
        if kind == "bug":
            if not BUG_LINE_PATTERN.match(decoded_stub.splitlines()[0]):
                raise DocumentationArchiveError(
                    f"Bug live stub must retain the canonical heading for {stable_id}"
                )
            statuses = [
                match.group("status").strip().rstrip(".")
                for line in decoded_stub.splitlines()
                if (match := STATUS_LINE_PATTERN.match(line))
            ]
            if len(statuses) != 1 or statuses[0] not in {"Resolved", "Closed — not a defect"}:
                raise DocumentationArchiveError(
                    f"Bug live stub must retain one resolved/closed Status field for {stable_id}"
                )
        semantic_review = _validate_semantic_review(
            raw,
            decoded_stub,
            payload_text=located.payload.decode("utf-8"),
        )
        planned.append(
            {
                "kind": kind,
                "stable_id": stable_id,
                "source_file": source_file,
                "source_anchor": source_anchor,
                "archive_file": archive_file,
                "archive_anchor": archive_anchor,
                "start_byte": located.start,
                "end_byte": located.end,
                "start_line": located.start_line,
                "end_line": located.end_line,
                "payload_sha256": sha256_bytes(located.payload),
                "payload_size_bytes": len(located.payload),
                "payload_base64": _b64(located.payload),
                "live_stub": decoded_stub,
                "live_stub_base64": _b64(stub),
                "contains_local_only_data": False,
                "semantic_review": semantic_review,
            }
        )

    planned.sort(key=lambda item: (str(item["kind"]), str(item["stable_id"])))
    by_source: dict[str, list[dict[str, object]]] = defaultdict(list)
    by_archive: dict[str, list[dict[str, object]]] = defaultdict(list)
    for record in planned:
        by_source[str(record["source_file"])].append(record)
        by_archive[str(record["archive_file"])].append(record)
    for source_file, records in by_source.items():
        ranges = sorted((int(item["start_byte"]), int(item["end_byte"])) for item in records)
        if any(right_start < left_end for (_, left_end), (right_start, _) in zip(ranges, ranges[1:])):
            raise DocumentationArchiveError(f"Archive source ranges overlap in {source_file}")

    new_entries = list(manifest.entries)
    for record in planned:
        new_entries.append(
            ManifestEntry(
                kind=str(record["kind"]),
                stable_id=str(record["stable_id"]),
                original_file=str(record["source_file"]),
                source_anchor=str(record["source_anchor"]),
                archive_file=str(record["archive_file"]),
                archive_anchor=str(record["archive_anchor"]),
                source_commit=source_commit or None,
                payload_sha256=str(record["payload_sha256"]),
                payload_size_bytes=int(record["payload_size_bytes"]),
                cohort=cohort,
                archived_at=archived_at,
                live_stub=str(record["live_stub"]),
            )
        )
    manifest_after = manifest_bytes(ArchiveManifest(entries=tuple(new_entries)))
    source_after = {
        source_file: _replace_blocks(source_cache[source_file], records)
        for source_file, records in sorted(by_source.items())
    }
    archive_after = {
        archive_file: _archive_bytes(cohort, archived_at, records)
        for archive_file, records in sorted(by_archive.items())
    }
    plan: dict[str, object] = {
        "schema_version": PLAN_SCHEMA_VERSION,
        "cohort": cohort,
        "archive_date": archived_at,
        "source_commit": source_commit or None,
        "manifest_file": manifest_path.relative_to(root).as_posix(),
        "records": planned,
        "inputs": {
            "manifest_sha256": sha256_bytes(manifest_before),
            "manifest_base64": _b64(manifest_before),
            "sources": {
                path: sha256_bytes(data) for path, data in sorted(source_cache.items())
            },
            "archive_targets_absent": sorted(archive_after),
        },
        "outputs": {
            "manifest_sha256": sha256_bytes(manifest_after),
            "sources": {
                path: sha256_bytes(data) for path, data in sorted(source_after.items())
            },
            "archives": {
                path: sha256_bytes(data) for path, data in sorted(archive_after.items())
            },
        },
    }
    plan["plan_sha256"] = _plan_digest(plan)
    return plan


def _materialize_outputs(
    root: Path,
    plan: Mapping[str, object],
) -> tuple[dict[Path, bytes], Path, dict[Path, bytes]]:
    validate_plan(plan)
    records = plan["records"]
    if not isinstance(records, list):
        raise DocumentationArchiveError("Archive plan records must be a list")
    by_source: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    by_archive: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    for record in records:
        if not isinstance(record, Mapping):
            raise DocumentationArchiveError("Archive plan records must be objects")
        kind = str(record.get("kind") or "")
        _validate_stable_id(kind, str(record.get("stable_id") or ""))
        source_file = _normalize_relative_path(str(record.get("source_file") or ""), field="source_file")
        archive_file = _normalize_relative_path(str(record.get("archive_file") or ""), field="archive_file")
        if not PurePosixPath(archive_file).is_relative_to(KIND_ARCHIVE_ROOTS[kind]):
            raise DocumentationArchiveError(f"Unsafe archive target in plan: {archive_file}")
        by_source[source_file].append(record)
        by_archive[archive_file].append(record)
    inputs = plan["inputs"]
    outputs = plan["outputs"]
    if not isinstance(inputs, Mapping) or not isinstance(outputs, Mapping):
        raise DocumentationArchiveError("Archive plan inputs/outputs must be objects")
    expected_sources = inputs.get("sources")
    expected_outputs = outputs.get("sources")
    if not isinstance(expected_sources, Mapping) or not isinstance(expected_outputs, Mapping):
        raise DocumentationArchiveError("Archive plan source fingerprints are invalid")
    source_after: dict[Path, bytes] = {}
    for relative, source_records in sorted(by_source.items()):
        path = resolve_repository_path(root, relative, field="source_file")
        if not path.is_file():
            raise DocumentationArchiveError(f"Archive source is missing: {relative}")
        current = path.read_bytes()
        if sha256_bytes(current) != expected_sources.get(relative):
            raise DocumentationArchiveError(f"Archive source changed after planning: {relative}")
        for record in source_records:
            located = locate_record(current, record)
            if (located.start, located.end) != (
                int(record.get("start_byte", -1)), int(record.get("end_byte", -1))
            ):
                raise DocumentationArchiveError(
                    f"Planned source offsets are invalid for {record['kind']}:{record['stable_id']}"
                )
            payload = _unb64(record.get("payload_base64"), field="payload_base64")
            if located.payload != payload:
                raise DocumentationArchiveError(
                    f"Planned payload is invalid for {record['kind']}:{record['stable_id']}"
                )
            if (
                len(payload) != record.get("payload_size_bytes")
                or sha256_bytes(payload) != record.get("payload_sha256")
            ):
                raise DocumentationArchiveError(
                    f"Planned payload fingerprint is invalid for {record['kind']}:{record['stable_id']}"
                )
            source_anchor = str(record.get("source_anchor") or "")
            archive_anchor = str(record.get("archive_anchor") or "")
            if not ANCHOR_PATTERN.fullmatch(source_anchor) or not ANCHOR_PATTERN.fullmatch(archive_anchor):
                raise DocumentationArchiveError(
                    f"Planned anchors are invalid for {record['kind']}:{record['stable_id']}"
                )
            live_stub = record.get("live_stub")
            if not isinstance(live_stub, str) or _stub_bytes(live_stub, current) != _unb64(
                record.get("live_stub_base64"), field="live_stub_base64"
            ):
                raise DocumentationArchiveError(
                    f"Planned live stub is invalid for {record['kind']}:{record['stable_id']}"
                )
            route = _route_for_paths(
                relative,
                str(record["archive_file"]),
                archive_anchor,
            )
            if route not in live_stub:
                raise DocumentationArchiveError(
                    f"Planned live stub does not route to {route}"
                )
            _validate_semantic_review(
                record,
                live_stub,
                payload_text=payload.decode("utf-8"),
            )
        changed = _replace_blocks(current, source_records)
        if sha256_bytes(changed) != expected_outputs.get(relative):
            raise DocumentationArchiveError(f"Planned source output is inconsistent: {relative}")
        source_after[path] = changed
    archive_after: dict[Path, bytes] = {}
    expected_archives = outputs.get("archives")
    if not isinstance(expected_archives, Mapping):
        raise DocumentationArchiveError("Archive plan target fingerprints are invalid")
    cohort = str(plan.get("cohort") or "")
    archive_date = str(plan.get("archive_date") or "")
    for relative, archive_records in sorted(by_archive.items()):
        kind = str(archive_records[0]["kind"])
        path = resolve_repository_path(
            root,
            relative,
            field="archive_file",
            required_prefix=KIND_ARCHIVE_ROOTS[kind],
        )
        if path.exists():
            raise DocumentationArchiveError(f"Archive target collision: {relative}")
        data = _archive_bytes(cohort, archive_date, archive_records)
        if sha256_bytes(data) != expected_archives.get(relative):
            raise DocumentationArchiveError(f"Planned archive output is inconsistent: {relative}")
        archive_after[path] = data
    manifest_file = _normalize_relative_path(
        str(plan.get("manifest_file") or ""), field="manifest_file"
    )
    manifest_path = canonical_manifest_path(root, root / Path(*PurePosixPath(manifest_file).parts))
    if not manifest_path.is_file():
        raise DocumentationArchiveError("Archive manifest is missing at apply time")
    manifest_before = manifest_path.read_bytes()
    if sha256_bytes(manifest_before) != inputs.get("manifest_sha256"):
        raise DocumentationArchiveError("Archive manifest changed after planning")
    if manifest_before != _unb64(inputs.get("manifest_base64"), field="manifest_base64"):
        raise DocumentationArchiveError("Archive manifest bytes do not match the frozen plan")
    manifest = load_manifest(manifest_path, root)
    if manifest_before != manifest_bytes(manifest):
        raise DocumentationArchiveError(
            "Archive manifest is not in deterministic canonical form"
        )
    new_entries = list(manifest.entries)
    existing_keys = {entry.key for entry in manifest.entries}
    existing_routes = {(entry.archive_file, entry.archive_anchor) for entry in manifest.entries}
    for record in records:
        if not isinstance(record, Mapping):
            raise DocumentationArchiveError("Archive plan records must be objects")
        key = (str(record["kind"]), str(record["stable_id"]))
        route = (str(record["archive_file"]), str(record["archive_anchor"]))
        if key in existing_keys:
            raise DocumentationArchiveError(
                f"Archive route already exists for {key[0]}:{key[1]}"
            )
        if route in existing_routes:
            raise DocumentationArchiveError(
                f"Archive target/anchor route already exists: {route[0]}#{route[1]}"
            )
        existing_keys.add(key)
        existing_routes.add(route)
        new_entries.append(
            ManifestEntry(
                kind=str(record["kind"]),
                stable_id=str(record["stable_id"]),
                original_file=str(record["source_file"]),
                source_anchor=str(record["source_anchor"]),
                archive_file=str(record["archive_file"]),
                archive_anchor=str(record["archive_anchor"]),
                source_commit=str(plan.get("source_commit") or "") or None,
                payload_sha256=str(record["payload_sha256"]),
                payload_size_bytes=int(record["payload_size_bytes"]),
                cohort=cohort,
                archived_at=archive_date,
                live_stub=str(record["live_stub"]),
            )
        )
    manifest_after = manifest_bytes(ArchiveManifest(entries=tuple(new_entries)))
    if sha256_bytes(manifest_after) != outputs.get("manifest_sha256"):
        raise DocumentationArchiveError("Planned manifest output is inconsistent")
    return archive_after, manifest_path, {**source_after, manifest_path: manifest_after}


def _assert_safe_mutation_path(root: Path, path: Path) -> None:
    root = root.resolve()
    if not path.is_absolute() or not path.is_relative_to(root):
        raise DocumentationArchiveError(f"Mutation path escapes repository root: {path}")
    current = path if path.exists() else path.parent
    while current != root:
        if current.is_symlink() or current.resolve() != current:
            raise DocumentationArchiveError(
                f"Mutation path uses a symlink or junction: {path}"
            )
        current = current.parent


def _atomic_write(path: Path, data: bytes, root: Path) -> None:
    _assert_safe_mutation_path(root, path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _assert_safe_mutation_path(root, path)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        _assert_safe_mutation_path(root, path)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _created_directories(paths: Iterable[Path], root: Path) -> list[Path]:
    created: set[Path] = set()
    for path in paths:
        parent = path.parent
        while parent != root and parent.is_relative_to(root):
            if parent.exists():
                break
            created.add(parent)
            parent = parent.parent
    return sorted(created, key=lambda item: len(item.parts))


def _restore_snapshots(
    snapshots: Mapping[Path, bytes | None],
    created_directories: Sequence[Path],
    root: Path,
) -> None:
    for path, data in reversed(list(snapshots.items())):
        if data is None:
            if path.exists():
                _assert_safe_mutation_path(root, path)
                path.unlink()
        else:
            _atomic_write(path, data, root)
    for directory in sorted(created_directories, key=lambda item: len(item.parts), reverse=True):
        if directory.exists() and not any(directory.iterdir()):
            _assert_safe_mutation_path(root, directory)
            directory.rmdir()


def apply_archive_plan(
    root: Path,
    plan: Mapping[str, object],
    *,
    failure_hook: Callable[[str], None] | None = None,
) -> dict[str, object]:
    root = root.resolve()
    archive_outputs, manifest_path, other_outputs = _materialize_outputs(root, plan)
    ordered_archives = dict(sorted(archive_outputs.items(), key=lambda item: item[0].as_posix()))
    source_outputs = {
        path: data for path, data in other_outputs.items() if path != manifest_path
    }
    touched = [*ordered_archives, manifest_path, *sorted(source_outputs, key=lambda item: item.as_posix())]
    snapshots = {path: path.read_bytes() if path.exists() else None for path in touched}
    created_directories = _created_directories(touched, root)
    hook = failure_hook or (lambda _phase: None)
    try:
        for path, data in ordered_archives.items():
            _atomic_write(path, data, root)
            if path.read_bytes() != data:
                raise DocumentationArchiveError(f"Archive read-back failed: {path}")
        hook("after_archive")
        _atomic_write(manifest_path, other_outputs[manifest_path], root)
        if manifest_path.read_bytes() != other_outputs[manifest_path]:
            raise DocumentationArchiveError("Manifest read-back failed")
        hook("after_manifest")
        for path, data in sorted(source_outputs.items(), key=lambda item: item[0].as_posix()):
            _atomic_write(path, data, root)
            if path.read_bytes() != data:
                raise DocumentationArchiveError(f"Live source read-back failed: {path}")
        hook("after_live")
        manifest = load_manifest(manifest_path, root)
        errors = validate_manifest_topology(root, manifest)
        if errors:
            raise DocumentationArchiveError("; ".join(errors))
        hook("after_readback")
    except Exception as error:
        _restore_snapshots(snapshots, created_directories, root)
        if isinstance(error, DocumentationArchiveError):
            raise DocumentationArchiveError(f"Archive apply failed and was rolled back: {error}") from error
        raise DocumentationArchiveError(
            f"Archive apply failed and was rolled back: {type(error).__name__}: {error}"
        ) from error
    return {
        "status": "applied",
        "plan_sha256": plan["plan_sha256"],
        "archives": [path.relative_to(root).as_posix() for path in ordered_archives],
        "sources": [path.relative_to(root).as_posix() for path in sorted(source_outputs)],
        "manifest": manifest_path.relative_to(root).as_posix(),
    }


def rollback_archive_plan(
    root: Path,
    plan: Mapping[str, object],
    *,
    failure_hook: Callable[[str], None] | None = None,
) -> dict[str, object]:
    validate_plan(plan)
    root = root.resolve()
    records = plan["records"]
    inputs = plan["inputs"]
    outputs = plan["outputs"]
    if (
        not isinstance(records, list)
        or not isinstance(inputs, Mapping)
        or not isinstance(outputs, Mapping)
    ):
        raise DocumentationArchiveError("Archive rollback plan structure is invalid")
    by_source: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    by_archive: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    for record in records:
        if not isinstance(record, Mapping):
            raise DocumentationArchiveError("Archive plan records must be objects")
        by_source[str(record["source_file"])].append(record)
        by_archive[str(record["archive_file"])].append(record)
    expected_source_outputs = outputs.get("sources")
    expected_source_inputs = inputs.get("sources")
    expected_archives = outputs.get("archives")
    if not all(isinstance(value, Mapping) for value in (
        expected_source_outputs, expected_source_inputs, expected_archives
    )):
        raise DocumentationArchiveError("Archive rollback fingerprints are invalid")
    source_before: dict[Path, bytes] = {}
    for relative, source_records in sorted(by_source.items()):
        path = resolve_repository_path(root, relative, field="source_file")
        current = path.read_bytes()
        if sha256_bytes(current) != expected_source_outputs.get(relative):
            raise DocumentationArchiveError(f"Applied source changed before rollback: {relative}")
        restored = _replace_blocks(current, source_records, reverse=True)
        if sha256_bytes(restored) != expected_source_inputs.get(relative):
            raise DocumentationArchiveError(f"Rollback source is inconsistent: {relative}")
        source_before[path] = restored
    archive_paths: list[Path] = []
    for relative, archive_records in sorted(by_archive.items()):
        kind = str(archive_records[0]["kind"])
        path = resolve_repository_path(
            root,
            relative,
            field="archive_file",
            required_prefix=KIND_ARCHIVE_ROOTS[kind],
        )
        if not path.is_file() or sha256_bytes(path.read_bytes()) != expected_archives.get(relative):
            raise DocumentationArchiveError(f"Applied archive changed before rollback: {relative}")
        archive_paths.append(path)
    manifest_path = canonical_manifest_path(
        root,
        root / Path(*PurePosixPath(str(plan["manifest_file"])).parts),
    )
    current_manifest = manifest_path.read_bytes()
    if sha256_bytes(current_manifest) != outputs.get("manifest_sha256"):
        raise DocumentationArchiveError("Applied manifest changed before rollback")
    manifest_before = _unb64(inputs.get("manifest_base64"), field="manifest_base64")
    current_manifest_model = load_manifest(manifest_path, root)
    if current_manifest != manifest_bytes(current_manifest_model):
        raise DocumentationArchiveError("Applied manifest is not in canonical form")
    topology_errors = validate_manifest_topology(root, current_manifest_model)
    if topology_errors:
        raise DocumentationArchiveError(
            "Applied manifest topology is invalid before rollback: "
            + "; ".join(topology_errors)
        )
    for record in records:
        if not isinstance(record, Mapping):
            raise DocumentationArchiveError("Archive rollback records must be objects")
        entry = current_manifest_model.find(str(record["kind"]), str(record["stable_id"]))
        if entry is None:
            raise DocumentationArchiveError(
                f"Applied manifest is missing planned route: {record['kind']}:{record['stable_id']}"
            )
        if (
            entry.archive_file != record["archive_file"]
            or entry.archive_anchor != record["archive_anchor"]
            or entry.payload_sha256 != record["payload_sha256"]
            or entry.payload_size_bytes != record["payload_size_bytes"]
        ):
            raise DocumentationArchiveError(
                f"Applied manifest route differs from plan: {record['kind']}:{record['stable_id']}"
            )
    manifest_before_model = parse_manifest_bytes(manifest_before, root)
    if manifest_before != manifest_bytes(manifest_before_model):
        raise DocumentationArchiveError("Rollback manifest input is not in canonical form")
    prior_topology_errors = validate_manifest_topology(root, manifest_before_model)
    if prior_topology_errors:
        raise DocumentationArchiveError(
            "Pre-apply manifest topology is no longer valid: "
            + "; ".join(prior_topology_errors)
        )

    touched = [*sorted(source_before), manifest_path, *archive_paths]
    snapshots = {path: path.read_bytes() if path.exists() else None for path in touched}
    hook = failure_hook or (lambda _phase: None)
    try:
        for path, data in sorted(source_before.items(), key=lambda item: item[0].as_posix()):
            _atomic_write(path, data, root)
        hook("after_live")
        _atomic_write(manifest_path, manifest_before, root)
        hook("after_manifest")
        for path in archive_paths:
            _assert_safe_mutation_path(root, path)
            path.unlink()
        hook("after_archive")
        for path, expected in source_before.items():
            if path.read_bytes() != expected:
                raise DocumentationArchiveError(f"Rollback read-back failed: {path}")
        if manifest_path.read_bytes() != manifest_before or any(path.exists() for path in archive_paths):
            raise DocumentationArchiveError("Rollback topology read-back failed")
        restored_manifest = load_manifest(manifest_path, root)
        restored_errors = validate_manifest_topology(root, restored_manifest)
        if restored_errors:
            raise DocumentationArchiveError(
                "Rollback manifest topology read-back failed: "
                + "; ".join(restored_errors)
            )
        hook("after_readback")
    except Exception as error:
        _restore_snapshots(snapshots, (), root)
        if isinstance(error, DocumentationArchiveError):
            raise DocumentationArchiveError(f"Archive rollback failed and was reversed: {error}") from error
        raise DocumentationArchiveError(
            f"Archive rollback failed and was reversed: {type(error).__name__}: {error}"
        ) from error
    return {
        "status": "rolled_back",
        "plan_sha256": plan["plan_sha256"],
        "archives_removed": [path.relative_to(root).as_posix() for path in archive_paths],
        "sources_restored": [path.relative_to(root).as_posix() for path in sorted(source_before)],
        "manifest": manifest_path.relative_to(root).as_posix(),
    }


def _headings(text: str) -> dict[str, int]:
    anchors: dict[str, int] = defaultdict(int)
    heading_counts: dict[str, int] = defaultdict(int)
    for line in text.splitlines():
        if match := HEADING_PATTERN.match(line):
            base = markdown_anchor(match.group("title"))
            if base:
                occurrence = heading_counts[base]
                anchor = base if occurrence == 0 else f"{base}-{occurrence}"
                heading_counts[base] += 1
                anchors[anchor] += 1
        for match in EXPLICIT_ANCHOR_PATTERN.finditer(line):
            anchors[match.group("anchor")] += 1
    return dict(anchors)


def _section_metrics(text: str) -> list[dict[str, object]]:
    lines = text.splitlines()
    markers = [
        (index, match.group("title"))
        for index, line in enumerate(lines)
        if (match := HEADING_PATTERN.match(line))
    ]
    sections: list[dict[str, object]] = []
    for marker_index, (start, title) in enumerate(markers):
        end = markers[marker_index + 1][0] if marker_index + 1 < len(markers) else len(lines)
        sections.append({"heading": title, "start_line": start + 1, "line_count": end - start})
    return sections


def _candidate_records(path: str, data: bytes) -> list[dict[str, object]]:
    lines = _decoded_lines(data)
    candidates: list[dict[str, object]] = []
    if path == "docs/ROADMAP.md":
        for _, _, line in lines:
            match = TASK_LINE_PATTERN.match(line)
            if not match or match.group("status").casefold() != "x":
                continue
            record = {"kind": "roadmap_task", "stable_id": match.group("task_id")}
            try:
                block = locate_record(data, record)
            except DocumentationArchiveError:
                continue
            lowered = block.payload.decode("utf-8").casefold()
            warnings = sorted(
                word for word in ("partial", "reopened", "ongoing", "pending") if word in lowered
            )
            active_lines = [
                line.strip()
                for line in block.payload.decode("utf-8").splitlines()
                if re.search(r"\b(?:depends on|blocks|required|must|remains)\b", line, re.IGNORECASE)
            ]
            candidates.append(
                {
                    "kind": "roadmap_task",
                    "stable_id": match.group("task_id"),
                    "status": "completed",
                    "source_file": path,
                    "start_line": block.start_line,
                    "end_line": block.end_line,
                    "line_count": block.end_line - block.start_line + 1,
                    "size_bytes": len(block.payload),
                    "estimated_reducible_bytes": max(0, len(block.payload) - 512),
                    "review_warnings": warnings,
                    "active_language_lines": active_lines,
                    "eligible_for_review": not warnings,
                }
            )
    elif path == "docs/BUG_BACKLOG.md":
        for _, _, line in lines:
            match = BUG_LINE_PATTERN.match(line)
            if not match:
                continue
            record = {"kind": "bug", "stable_id": match.group("bug_id")}
            try:
                block = locate_record(data, record)
            except DocumentationArchiveError:
                continue
            candidates.append(
                {
                    "kind": "bug",
                    "stable_id": match.group("bug_id"),
                    "status": "resolved",
                    "source_file": path,
                    "start_line": block.start_line,
                    "end_line": block.end_line,
                    "line_count": block.end_line - block.start_line + 1,
                    "size_bytes": len(block.payload),
                    "estimated_reducible_bytes": max(0, len(block.payload) - 384),
                    "review_warnings": [],
                    "active_language_lines": [],
                    "eligible_for_review": True,
                }
            )
    elif path == "CHANGELOG.md":
        for _, _, line in lines:
            match = re.match(r"^## (?P<release>v\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.-]+)?)\b", line)
            if not match:
                continue
            record = {"kind": "changelog_release", "stable_id": match.group("release")}
            try:
                block = locate_record(data, record)
            except DocumentationArchiveError:
                continue
            candidates.append(
                {
                    "kind": "changelog_release",
                    "stable_id": match.group("release"),
                    "status": "released",
                    "source_file": path,
                    "start_line": block.start_line,
                    "end_line": block.end_line,
                    "line_count": block.end_line - block.start_line + 1,
                    "size_bytes": len(block.payload),
                    "estimated_reducible_bytes": max(0, len(block.payload) - 256),
                    "review_warnings": [],
                    "active_language_lines": [],
                    "eligible_for_review": True,
                }
            )
    return candidates


def audit_documentation(
    root: Path,
    *,
    files: Sequence[str] | None = None,
    manifest_path: Path | None = None,
) -> dict[str, object]:
    root = root.resolve()
    if files is None:
        defaults = ["README.md", "CHANGELOG.md"]
        docs_root = root / "docs"
        if docs_root.is_dir():
            defaults.extend(
                path.relative_to(root).as_posix()
                for path in sorted(docs_root.glob("*.md"))
            )
        files = defaults
    normalized_files = sorted(
        dict.fromkeys(_normalize_relative_path(value, field="audit file") for value in files)
    )
    snapshots: dict[str, bytes] = {}
    file_reports: list[dict[str, object]] = []
    candidates: list[dict[str, object]] = []
    anchors: dict[str, dict[str, int]] = {}
    paragraph_locations: dict[str, list[dict[str, object]]] = defaultdict(list)
    reference_locations: dict[str, set[str]] = defaultdict(set)
    for relative in normalized_files:
        path = resolve_repository_path(root, relative, field="audit file")
        if not path.is_file():
            raise DocumentationArchiveError(f"Audit input does not exist: {relative}")
        data = path.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as error:
            raise DocumentationArchiveError(f"Audit input is not UTF-8: {relative}") from error
        snapshots[relative] = data
        sections = _section_metrics(text)
        anchors[relative] = _headings(text)
        file_reports.append(
            {
                "path": relative,
                "size_bytes": len(data),
                "line_count": len(text.splitlines()),
                "section_count": len(sections),
                "oversized_sections": [item for item in sections if int(item["line_count"]) > 240],
            }
        )
        candidates.extend(_candidate_records(relative, data))
        line_number = 1
        for paragraph in re.split(r"(?:\r?\n){2,}", text):
            normalized = " ".join(paragraph.split()).casefold()
            if len(normalized) >= 120:
                paragraph_locations[normalized].append({"path": relative, "line": line_number})
            line_number += paragraph.count("\n") + 2
        for match in STABLE_REFERENCE_PATTERN.finditer(text):
            reference_locations[match.group(0)].add(relative)

    broken_links: list[dict[str, str]] = []
    inbound_links: dict[str, int] = defaultdict(int)
    for relative, data in snapshots.items():
        text = data.decode("utf-8")
        source_path = PurePosixPath(relative)
        for match in LINK_PATTERN.finditer(text):
            raw_target = match.group("target").strip().split(maxsplit=1)[0]
            if raw_target.startswith(("http://", "https://", "mailto:")):
                continue
            decoded = unquote(raw_target)
            target_file, separator, target_anchor = decoded.partition("#")
            if target_file:
                combined = posixpath.normpath(
                    posixpath.join(source_path.parent.as_posix(), target_file)
                )
                try:
                    target_relative = _normalize_relative_path(combined, field="documentation link")
                except DocumentationArchiveError:
                    broken_links.append({"source": relative, "target": raw_target, "reason": "unsafe path"})
                    continue
            else:
                target_relative = relative
            if target_relative not in snapshots:
                target_path = resolve_repository_path(root, target_relative, field="documentation link")
                if not target_path.exists():
                    broken_links.append({"source": relative, "target": raw_target, "reason": "missing target"})
                    continue
                if target_path.suffix.casefold() == ".md":
                    try:
                        anchors[target_relative] = _headings(target_path.read_text(encoding="utf-8"))
                    except (OSError, UnicodeError):
                        broken_links.append({"source": relative, "target": raw_target, "reason": "unreadable target"})
                        continue
            inbound_links[target_relative] += 1
            if separator and target_anchor and anchors.get(target_relative, {}).get(target_anchor, 0) != 1:
                broken_links.append({"source": relative, "target": raw_target, "reason": "missing or duplicate anchor"})

    duplicates = []
    for paragraph, locations in paragraph_locations.items():
        if len(locations) > 1:
            duplicates.append(
                {
                    "sha256": sha256_bytes(paragraph.encode("utf-8")),
                    "characters": len(paragraph),
                    "locations": locations,
                }
            )
    manifest_errors: list[str] = []
    manifest_entry_count = 0
    manifest_path = canonical_manifest_path(root, manifest_path)
    if manifest_path.exists():
        try:
            manifest = load_manifest(manifest_path, root)
            manifest_entry_count = len(manifest.entries)
            manifest_errors.extend(validate_manifest_topology(root, manifest))
        except DocumentationArchiveError as error:
            manifest_errors.append(str(error))
    else:
        manifest_errors.append(f"Archive manifest does not exist: {manifest_path}")
    candidates.sort(key=lambda item: (str(item["kind"]), str(item["stable_id"])))
    candidate_bytes: dict[str, int] = defaultdict(int)
    for candidate in candidates:
        stable_id = str(candidate["stable_id"])
        reference_files = sorted(reference_locations.get(stable_id, set()))
        candidate["stable_id_reference_files"] = reference_files
        candidate["stable_id_reference_file_count"] = len(reference_files)
        candidate_bytes[str(candidate["source_file"])] += int(candidate["size_bytes"])
    for file_report in file_reports:
        historical_bytes = candidate_bytes.get(str(file_report["path"]), 0)
        file_report["historical_candidate_bytes"] = historical_bytes
        size = int(file_report["size_bytes"])
        file_report["historical_density"] = round(historical_bytes / size, 6) if size else 0.0
    has_failures = bool(manifest_errors or broken_links)
    return {
        "schema_version": 1,
        "status": "failed" if has_failures else "passed",
        "files": file_reports,
        "totals": {
            "file_count": len(file_reports),
            "size_bytes": sum(int(item["size_bytes"]) for item in file_reports),
            "line_count": sum(int(item["line_count"]) for item in file_reports),
            "archive_candidate_count": len(candidates),
        },
        "archive_candidates": candidates,
        "stable_id_references": [
            {"stable_id": stable_id, "files": sorted(paths), "file_count": len(paths)}
            for stable_id, paths in sorted(reference_locations.items())
        ],
        "inbound_links": [
            {"path": path, "count": count} for path, count in sorted(inbound_links.items())
        ],
        "duplicate_paragraphs": sorted(duplicates, key=lambda item: str(item["sha256"])),
        "broken_links": sorted(
            broken_links, key=lambda item: (item["source"], item["target"], item["reason"])
        ),
        "manifest": {
            "path": manifest_path.relative_to(root).as_posix()
            if manifest_path.resolve().is_relative_to(root)
            else str(manifest_path),
            "entry_count": manifest_entry_count,
            "errors": manifest_errors,
        },
    }


def format_audit_text(report: Mapping[str, object]) -> str:
    totals = report["totals"]
    manifest = report["manifest"]
    assert isinstance(totals, Mapping) and isinstance(manifest, Mapping)
    lines = [
        "Documentation archival audit",
        f"Status: {report['status']}",
        (
            f"Files: {totals['file_count']}; lines: {totals['line_count']}; "
            f"bytes: {totals['size_bytes']}; candidates: {totals['archive_candidate_count']}"
        ),
        f"Manifest entries: {manifest['entry_count']}",
        f"Broken links: {len(report['broken_links'])}",
        f"Duplicate paragraphs: {len(report['duplicate_paragraphs'])}",
    ]
    errors = manifest.get("errors")
    if isinstance(errors, list):
        lines.extend(f"Manifest error: {error}" for error in errors)
    return "\n".join(lines) + "\n"
