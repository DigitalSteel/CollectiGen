from __future__ import annotations

import argparse
import difflib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    from tools.documentation_archival import (
        DocumentationArchiveError,
        TASK_LINE_PATTERN,
        load_history_payload,
    )
except ModuleNotFoundError:
    from documentation_archival import (  # type: ignore[no-redef]
        DocumentationArchiveError,
        TASK_LINE_PATTERN,
        load_history_payload,
    )


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ROADMAP = ROOT / "docs" / "ROADMAP.md"
DEFAULT_MAX_LINES = 240
MAX_TASK_IDS = 3
TASK_PATTERN = TASK_LINE_PATTERN
SECTION_PATTERN = re.compile(r"^#{1,3}\s+")


@dataclass(frozen=True)
class TaskBlock:
    task_id: str
    start: int
    end: int


def _read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def _task_blocks(lines: list[str]) -> dict[str, TaskBlock]:
    markers: list[tuple[str, int]] = []
    for index, line in enumerate(lines):
        match = TASK_PATTERN.match(line)
        if match:
            markers.append((match.group("task_id").upper(), index))

    blocks: dict[str, TaskBlock] = {}
    for marker_index, (task_id, start) in enumerate(markers):
        if task_id in blocks:
            raise ValueError(f"Roadmap task ID appears more than once: {task_id}")
        next_task = markers[marker_index + 1][1] if marker_index + 1 < len(markers) else len(lines)
        next_section = next_task
        for index in range(start + 1, next_task):
            if SECTION_PATTERN.match(lines[index]):
                next_section = index
                break
        blocks[task_id] = TaskBlock(task_id=task_id, start=start, end=next_section)
    return blocks


def _planning_preface(lines: list[str]) -> tuple[int, int]:
    for index, line in enumerate(lines):
        if line.strip() in {
            "## Beta execution board",
            "## Knowledge terminology and authority",
        }:
            return 0, index
    first_task = next(
        (index for index, line in enumerate(lines) if TASK_PATTERN.match(line)),
        len(lines),
    )
    return 0, first_task


def _bounded_block(
    lines: list[str],
    block: TaskBlock,
    *,
    max_lines: int,
    full: bool,
) -> list[str]:
    return _bounded_lines(
        lines[block.start:block.end],
        max_lines=max_lines,
        full=full,
        full_request=f"{block.task_id} with --full",
    )


def _bounded_lines(
    selected: list[str],
    *,
    max_lines: int,
    full: bool,
    full_request: str,
) -> list[str]:
    if full or len(selected) <= max_lines:
        return selected

    leading_count = (max_lines + 1) // 2
    trailing_count = max_lines // 2
    omitted = len(selected) - leading_count - trailing_count
    return [
        *selected[:leading_count],
        "",
        (
            f"[... {omitted} roadmap lines omitted for token safety; "
            f"rerun {full_request} only when the complete context is required ...]"
        ),
        "",
        *selected[-trailing_count:],
    ]


def render_slice(
    path: Path,
    task_ids: list[str],
    *,
    include_preface: bool = True,
    max_lines: int = DEFAULT_MAX_LINES,
    full: bool = False,
) -> str:
    if max_lines < 20:
        raise ValueError("--max-lines must be at least 20")

    requested = list(dict.fromkeys(task_id.upper() for task_id in task_ids))
    if len(requested) > MAX_TASK_IDS:
        raise ValueError(
            f"request at most {MAX_TASK_IDS} roadmap task IDs per slice; "
            "run separate targeted slices if more context is genuinely required"
        )

    lines = _read_lines(path)
    blocks = _task_blocks(lines)
    missing = [task_id for task_id in requested if task_id not in blocks]
    if missing:
        available = sorted(blocks)
        details = []
        for task_id in missing:
            matches = difflib.get_close_matches(task_id, available, n=3, cutoff=0.5)
            suggestion = f"; close matches: {', '.join(matches)}" if matches else ""
            details.append(f"{task_id}{suggestion}")
        raise KeyError("Roadmap task ID not found: " + "; ".join(details))

    output = ["# Targeted roadmap context", f"Source: {path}"]
    if include_preface:
        start, end = _planning_preface(lines)
        output.extend(
            [
                "",
                "## Planning preface",
                *_bounded_lines(
                    lines[start:end],
                    max_lines=max_lines,
                    full=full,
                    full_request="--preface-only --full",
                ),
            ]
        )

    for task_id in requested:
        block = blocks[task_id]
        output.extend(
            [
                "",
                f"## {task_id} (source lines {block.start + 1}-{block.end})",
                *_bounded_block(lines, block, max_lines=max_lines, full=full),
            ]
        )
    return "\n".join(output).rstrip() + "\n"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Print the roadmap planning preface and bounded task blocks without "
            "loading the complete roadmap into agent context."
        )
    )
    parser.add_argument("task_ids", nargs="*", help="Roadmap IDs such as KM-04 or AUT-06")
    parser.add_argument("--roadmap", type=Path, default=DEFAULT_ROADMAP)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument(
        "--max-lines",
        type=int,
        default=DEFAULT_MAX_LINES,
        help="Retained source-line budget for the preface and each task block.",
    )
    parser.add_argument("--no-preface", action="store_true")
    parser.add_argument(
        "--preface-only",
        action="store_true",
        help="Print planning rules before a roadmap ID has been selected.",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Print the complete preface and task blocks; use only when full context is required.",
    )
    parser.add_argument(
        "--full-history",
        action="store_true",
        help=(
            "Print the complete live task plus its exact validated archived payload. "
            "Routine slices remain live-only."
        ),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    args = _parser().parse_args(argv)
    if args.preface_only and args.task_ids:
        print("--preface-only cannot be combined with task IDs", file=sys.stderr)
        return 2
    if args.preface_only and args.full_history:
        print("--preface-only cannot be combined with --full-history", file=sys.stderr)
        return 2
    if not args.preface_only and not args.task_ids:
        print("provide at least one roadmap task ID or use --preface-only", file=sys.stderr)
        return 2
    try:
        rendered = render_slice(
            args.roadmap,
            args.task_ids,
            include_preface=args.preface_only or not args.no_preface,
            max_lines=args.max_lines,
            full=args.full or args.full_history,
        )
        if args.full_history:
            root = args.root.resolve()
            manifest = args.manifest or root / "docs" / "history" / "index.json"
            if not manifest.is_absolute():
                manifest = root / manifest
            history_sections = []
            for task_id in dict.fromkeys(task_id.upper() for task_id in args.task_ids):
                entry, payload = load_history_payload(
                    root,
                    manifest,
                    "roadmap_task",
                    task_id,
                )
                history_sections.extend(
                    [
                        "",
                        f"## {task_id} archived history",
                        f"Source: {entry.archive_file}#{entry.archive_anchor}",
                        "",
                        payload.decode("utf-8").rstrip("\r\n"),
                    ]
                )
            rendered = rendered.rstrip() + "\n" + "\n".join(history_sections) + "\n"
    except (OSError, UnicodeError, ValueError, KeyError, DocumentationArchiveError) as error:
        print(str(error).strip("'"), file=sys.stderr)
        return 2
    sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
