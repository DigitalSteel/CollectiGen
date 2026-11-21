from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import BugReportError, load_bug_report, update_report_tracking  # noqa: E402
from core.development_bug_inbox import development_bug_inbox  # noqa: E402


def _inbox(value: str) -> Path:
    return Path(value).resolve() if value else development_bug_inbox(ROOT).resolve()


def _report_directory(inbox: Path, report_id: str) -> Path:
    if not report_id.startswith("CBR-"):
        raise BugReportError("The report ID is invalid.")
    candidates = [
        child
        for child in inbox.iterdir()
        if child.is_dir()
        and (child.name == report_id or child.name.startswith(f"{report_id}_"))
    ] if inbox.is_dir() else []
    matches: list[Path] = []
    for child in candidates:
        try:
            if load_bug_report(child).get("report_id") == report_id:
                matches.append(child)
        except BugReportError:
            continue
    if len(matches) != 1:
        raise BugReportError(
            "The report ID was not found."
            if not matches
            else "More than one report folder has that report ID."
        )
    target = matches[0].resolve()
    try:
        target.relative_to(inbox.resolve())
    except ValueError as exc:
        raise BugReportError("The report ID resolves outside the selected inbox.") from exc
    return target


def list_reports(inbox: Path) -> list[dict[str, str]]:
    reports: list[dict[str, str]] = []
    if not inbox.is_dir():
        return reports
    for directory in sorted(inbox.iterdir(), key=lambda item: item.name.casefold()):
        if not directory.is_dir():
            continue
        try:
            report = load_bug_report(directory)
            tracking = json.loads(
                (directory / "tracking.json").read_text(encoding="utf-8")
            )
        except (BugReportError, OSError, json.JSONDecodeError):
            continue
        reports.append(
            {
                "report_id": str(report["report_id"]),
                "content_fingerprint": str(report["content_fingerprint"]),
                "disposition": str(tracking.get("disposition") or ""),
                "duplicate_of_report_id": str(
                    tracking.get("duplicate_of_report_id") or ""
                ),
                "bug_id": str(tracking.get("bug_id") or ""),
                "roadmap_id": str(tracking.get("roadmap_id") or ""),
            }
        )
    return reports


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Inspect or mark the private development bug inbox. Run only after "
            "the user explicitly asks Codex or a maintainer to review it."
        )
    )
    parser.add_argument("--inbox", default="", help="Explicit inbox override.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("list", help="List IDs, fingerprints, and tracking state.")
    show = subparsers.add_parser("show", help="Print one human-readable original report.")
    show.add_argument("report_id")
    mark = subparsers.add_parser(
        "mark", help="Update the separate maintainer tracking file."
    )
    mark.add_argument("report_id")
    mark.add_argument("--disposition", required=True)
    mark.add_argument("--bug-id", default="")
    mark.add_argument("--roadmap-id", default="")
    options = parser.parse_args()
    inbox = _inbox(options.inbox)
    if options.command == "list":
        print(json.dumps(list_reports(inbox), indent=2, sort_keys=True))
        return 0
    directory = _report_directory(inbox, options.report_id)
    if options.command == "show":
        load_bug_report(directory)
        print((directory / "report.md").read_text(encoding="utf-8"))
        return 0
    updated = update_report_tracking(
        directory,
        disposition=options.disposition,
        bug_id=options.bug_id,
        roadmap_id=options.roadmap_id,
    )
    print(json.dumps(updated, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (BugReportError, OSError, json.JSONDecodeError) as exc:
        print(f"Bug inbox review failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
