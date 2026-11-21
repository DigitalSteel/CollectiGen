"""Validate navigation references using source text, without importing the app.

Only exact tracked source/document paths (or explicitly allowed new files) are
eligible. No runtime libraries, user data, resource inventories, or outputs are
enumerated. This checks names, not semantic ownership or feature completeness.
"""
from __future__ import annotations

import argparse
import ast
from pathlib import Path, PurePosixPath
import re
import subprocess
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
SKILL = ".agents/skills/collectigen-navigate"
REFERENCE_LINK = re.compile(r"\]\(references/([^\s)]+)\)")
CODE_SPAN = re.compile(r"`([^`\n]+)`")
SOURCE_PATH = re.compile(
    r"(?:(?:core|qt_app|tools)/[A-Za-z0-9_/-]+\.py|"
    r"tests/test_[A-Za-z0-9_]+\.py|docs/[A-Za-z0-9_/-]+\.md|"
    r"integrations/swarmui/CollectiGenReadOnlyInventory/[A-Za-z0-9_]+\.(?:cs|csproj|md)|"
    r"tools/(?:check_swarm_companion_contract|qualify_swarm_companion_host)\.ps1|"
    r"AGENTS\.md|CHANGELOG\.md|qt_main\.py)\Z"
)
SYMBOL = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*\Z")


def safe_file(root: Path, relative: str) -> Path:
    """Reject traversal and all symlink/junction components before reading."""
    parts = PurePosixPath(relative).parts
    if (
        not parts or "\\" in relative or ":" in relative
        or relative != PurePosixPath(relative).as_posix()
        or any(part in (".", "..") for part in parts)
        or PurePosixPath(relative).is_absolute()
    ):
        raise ValueError("non-canonical repository path")
    path = root
    for part in parts:
        path = path / part
        if path.is_symlink() or path.is_junction():
            raise ValueError("linked paths are outside navigation inspection")
    if not path.is_file():
        raise ValueError("missing file")
    return path


def tracked_sources(root: Path) -> set[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z", "--", "core", "qt_app", "tools", "tests",
         "docs", "integrations/swarmui/CollectiGenReadOnlyInventory",
         "AGENTS.md", "CHANGELOG.md", "qt_main.py"],
        cwd=root, check=True, capture_output=True,
    )
    return {
        name for name in result.stdout.decode("utf-8").split("\0")
        if SOURCE_PATH.fullmatch(name)
    }


def has_definition(tree: ast.AST, symbol: str) -> bool:
    """Follow lexical class/function definitions; imports are not owners."""
    node = tree
    for name in symbol.split("."):
        found = next((
            item for item in getattr(node, "body", ())
            if isinstance(item, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and item.name == name
        ), None)
        if found is None:
            return False
        node = found
    return True


def validate(root: Path, allowed: Iterable[str]) -> tuple[list[str], int, int]:
    """Return diagnostics, reference count and unique target count."""
    errors: list[str] = []
    targets: set[str] = set()
    allowed = set(allowed)
    trees: dict[str, ast.AST] = {}
    try:
        skill_text = safe_file(root, f"{SKILL}/SKILL.md").read_text(encoding="utf-8")
    except (ValueError, OSError, UnicodeError) as exc:
        return [f"SKILL.md: {exc}"], 0, 0
    references = REFERENCE_LINK.findall(skill_text)
    if not references:
        errors.append("SKILL.md: no linked navigation references")
    if len(set(references)) != len(references):
        errors.append("SKILL.md: duplicate navigation reference")
    for reference in dict.fromkeys(references):
        if not re.fullmatch(r"[a-z][a-z0-9-]*\.md", reference):
            errors.append(f"SKILL.md: invalid reference name {reference!r}")
            continue
        try:
            content = safe_file(root, f"{SKILL}/references/{reference}").read_text(encoding="utf-8")
        except (ValueError, OSError, UnicodeError) as exc:
            errors.append(f"{reference}: {exc}")
            continue
        count = 0
        for line_number, line in enumerate(content.splitlines(), 1):
            for entry in CODE_SPAN.findall(line):
                # Maps reserve file-like code spans for exact navigable targets.
                if "/" not in entry and ".py" not in entry and ".md" not in entry:
                    continue
                count += 1
                path, separator, symbol = entry.partition("::")
                where = f"{reference}:{line_number}: {entry}"
                if not SOURCE_PATH.fullmatch(path):
                    errors.append(f"{where}: not an allowed source/document path")
                    continue
                if path not in allowed:
                    errors.append(f"{where}: not tracked or explicitly allowed")
                    continue
                try:
                    source = safe_file(root, path)
                    targets.add(entry)
                    if separator:
                        if not path.endswith(".py") or not SYMBOL.fullmatch(symbol):
                            raise ValueError("invalid Python definition target")
                        if path not in trees:
                            trees[path] = ast.parse(source.read_text(encoding="utf-8-sig"), filename=path)
                        if not has_definition(trees[path], symbol):
                            raise ValueError("missing Python definition")
                except (ValueError, OSError, UnicodeError, SyntaxError) as exc:
                    errors.append(f"{where}: {exc}")
        if not count:
            errors.append(f"{reference}: no navigation targets")
    return errors, len(set(references)), len(targets)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--allow-untracked", action="append", default=[], metavar="SOURCE_PATH",
        help="Permit one exact, reviewed task-owned new source/document path.",
    )
    args = parser.parse_args(argv)
    for path in args.allow_untracked:
        if not SOURCE_PATH.fullmatch(path):
            parser.error(f"not an allowed source/document path: {path}")
    try:
        allowed = tracked_sources(ROOT) | set(args.allow_untracked)
        errors, references, targets = validate(ROOT, allowed)
    except (OSError, subprocess.CalledProcessError, UnicodeError) as exc:
        print(f"Navigation validation failed: {exc}")
        return 1
    for error in errors:
        print(error)
    print(f"Navigation map: {references} references, {targets} unique targets, {len(errors)} errors.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
