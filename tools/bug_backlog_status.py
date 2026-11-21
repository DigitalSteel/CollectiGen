from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    from tools.documentation_archival import (
        DocumentationArchiveError,
        expected_route,
        load_manifest,
        read_archived_payload,
    )
except ModuleNotFoundError:
    from documentation_archival import (  # type: ignore[no-redef]
        DocumentationArchiveError,
        expected_route,
        load_manifest,
        read_archived_payload,
    )


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BACKLOG = ROOT / "docs" / "BUG_BACKLOG.md"
BUG_PATTERN = re.compile(r"^### (?P<bug_id>BUG-\d{3})\s+—\s+(?P<title>.+)$")
STATUS_PATTERN = re.compile(r"^- \*\*Status:\*\*\s*(?P<status>.+?)\s*$")

OPEN_STATUSES = {
    "Open",
    "Fixed — awaiting verification",
    "Fixed — awaiting approved checkpoint",
    "Approved beta exception",
}
RESOLVED_STATUSES = {
    "Resolved",
    "Closed — not a defect",
}
KNOWN_STATUSES = OPEN_STATUSES | RESOLVED_STATUSES


class BacklogFormatError(ValueError):
    pass


@dataclass(frozen=True)
class BugEntry:
    bug_id: str
    title: str
    section: str
    classification: str
    status: str | None
    start_line: int
    end_line: int


@dataclass(frozen=True)
class BacklogAudit:
    path: str
    entries: tuple[BugEntry, ...]
    errors: tuple[str, ...]
    missing_resolved_status: tuple[str, ...]

    @property
    def open_ids(self) -> tuple[str, ...]:
        return tuple(
            entry.bug_id for entry in self.entries
            if entry.classification == "open"
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": 1,
            "path": self.path,
            "entry_count": len(self.entries),
            "open_ids": list(self.open_ids),
            "resolved_count": sum(
                entry.classification == "resolved" for entry in self.entries
            ),
            "missing_resolved_status": list(self.missing_resolved_status),
            "errors": list(self.errors),
            "status": "passed" if not self.errors else "failed",
        }


def _classification(section: str) -> str | None:
    normalized = section.casefold()
    if "open findings" in normalized:
        return "open"
    if "resolved" in normalized or "closed findings" in normalized:
        return "resolved"
    return None


def _canonical_status(value: str) -> str | None:
    normalized = value.strip().rstrip(".").casefold()
    for status in KNOWN_STATUSES:
        if normalized == status.casefold():
            return status
    return None


def parse_backlog(text: str) -> tuple[BugEntry, ...]:
    lines = text.splitlines()
    markers: list[tuple[str, str, str, str, int]] = []
    section = ""
    classification: str | None = None
    seen: set[str] = set()

    for index, line in enumerate(lines):
        if line.startswith("## ") and not line.startswith("### "):
            section = line[3:].strip()
            classification = _classification(section)
            continue
        match = BUG_PATTERN.match(line)
        if not match:
            continue
        bug_id = match.group("bug_id")
        if bug_id in seen:
            raise BacklogFormatError(f"Duplicate bug ID: {bug_id}")
        if classification is None:
            raise BacklogFormatError(
                f"{bug_id} is not inside an open or resolved findings section"
            )
        seen.add(bug_id)
        markers.append(
            (bug_id, match.group("title"), section, classification, index)
        )

    entries: list[BugEntry] = []
    for marker_index, marker in enumerate(markers):
        bug_id, title, entry_section, entry_classification, start = marker
        next_bug = (
            markers[marker_index + 1][4] - 1
            if marker_index + 1 < len(markers)
            else len(lines) - 1
        )
        end = next_bug
        for index in range(start + 1, next_bug + 1):
            if lines[index].startswith("## ") and not lines[index].startswith("### "):
                end = index - 1
                break
        statuses = [
            status_match.group("status")
            for line in lines[start + 1:end + 1]
            if (status_match := STATUS_PATTERN.match(line))
        ]
        if len(statuses) > 1:
            raise BacklogFormatError(
                f"{bug_id} has more than one explicit Status field"
            )
        entries.append(
            BugEntry(
                bug_id=bug_id,
                title=title,
                section=entry_section,
                classification=entry_classification,
                status=statuses[0] if statuses else None,
                start_line=start + 1,
                end_line=end + 1,
            )
        )
    return tuple(entries)


def audit_backlog(
    path: Path = DEFAULT_BACKLOG,
    *,
    require_all_status: bool = False,
    manifest_path: Path | None = None,
    root: Path = ROOT,
) -> BacklogAudit:
    entries = parse_backlog(path.read_text(encoding="utf-8"))
    errors: list[str] = []
    missing_resolved: list[str] = []

    for entry in entries:
        canonical = (
            _canonical_status(entry.status) if entry.status is not None else None
        )
        if entry.classification == "open":
            if entry.status is None:
                errors.append(f"{entry.bug_id} is open but has no Status field")
            elif canonical is None:
                errors.append(
                    f"{entry.bug_id} has unknown status {entry.status!r}"
                )
            elif canonical not in OPEN_STATUSES:
                errors.append(
                    f"{entry.bug_id} is in an open section but is {canonical}"
                )
            continue

        if entry.status is None:
            missing_resolved.append(entry.bug_id)
            if require_all_status:
                errors.append(
                    f"{entry.bug_id} is resolved but has no Status field"
                )
        elif canonical is None:
            errors.append(f"{entry.bug_id} has unknown status {entry.status!r}")
        elif canonical not in RESOLVED_STATUSES:
            errors.append(
                f"{entry.bug_id} is in a resolved section but is {canonical}"
            )

    if manifest_path is not None:
        try:
            manifest = load_manifest(manifest_path, root)
            entries_by_id = {entry.bug_id: entry for entry in entries}
            archive_entries = [
                entry for entry in manifest.entries if entry.kind == "bug"
            ]
            routed_ids = {entry.stable_id for entry in archive_entries}
            lines = path.read_text(encoding="utf-8").splitlines()
            for archive_entry in archive_entries:
                live = entries_by_id.get(archive_entry.stable_id)
                if live is None:
                    errors.append(
                        f"Archived bug has no live canonical entry: {archive_entry.stable_id}"
                    )
                    continue
                expected_original = path.resolve().relative_to(root.resolve()).as_posix()
                if Path(archive_entry.original_file).as_posix() != expected_original:
                    errors.append(
                        f"Archived bug route points to another live file: {archive_entry.stable_id}"
                    )
                    continue
                try:
                    read_archived_payload(root, archive_entry)
                except (OSError, DocumentationArchiveError) as error:
                    errors.append(str(error))
                    continue
                block = "\n".join(lines[live.start_line - 1:live.end_line])
                expected_stub = (
                    archive_entry.live_stub.replace("\r\n", "\n")
                    .replace("\r", "\n")
                )
                route = expected_route(archive_entry, root)
                if route not in block:
                    errors.append(
                        f"Live bug entry does not route to archived history: {archive_entry.stable_id}"
                    )
                if live.classification == "resolved":
                    if block.count(expected_stub.strip()) != 1:
                        errors.append(
                            f"Resolved archive stub is missing or changed: {archive_entry.stable_id}"
                        )
                elif "archived history" not in block.casefold():
                    errors.append(
                        f"Reopened bug must retain an Archived history link: {archive_entry.stable_id}"
                    )
            for live in entries:
                block = "\n".join(lines[live.start_line - 1:live.end_line])
                if "history/bugs/" in block and live.bug_id not in routed_ids:
                    errors.append(
                        f"Live bug has an archive link but no manifest route: {live.bug_id}"
                    )
        except (OSError, UnicodeError, ValueError, DocumentationArchiveError) as error:
            errors.append(str(error))

    return BacklogAudit(
        path=str(path),
        entries=entries,
        errors=tuple(errors),
        missing_resolved_status=tuple(missing_resolved),
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate bug IDs, section placement, and explicit status fields "
            "without interpreting narrative resolution text."
        )
    )
    parser.add_argument("--backlog", type=Path, default=DEFAULT_BACKLOG)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument(
        "--require-all-status",
        action="store_true",
        help="Fail when a resolved legacy entry has not yet gained a Status field.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    args = _parser().parse_args(argv)
    root = args.root.resolve()
    manifest = args.manifest
    if manifest is None and args.backlog.resolve() == DEFAULT_BACKLOG.resolve():
        candidate = root / "docs" / "history" / "index.json"
        if candidate.exists():
            manifest = candidate
    elif manifest is not None and not manifest.is_absolute():
        manifest = root / manifest
    try:
        audit = audit_backlog(
            args.backlog,
            require_all_status=args.require_all_status,
            manifest_path=manifest,
            root=root,
        )
    except (OSError, UnicodeError, BacklogFormatError) as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(audit.to_dict(), indent=2, ensure_ascii=False))
    return 1 if audit.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
