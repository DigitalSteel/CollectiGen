"""Generate and validate the small documentation set for a tester package."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
from urllib.parse import urlsplit


TESTER_DOCUMENT_ALLOWLIST=frozenset({
    "README.md","CHANGELOG.md","LICENSE","LICENSES.md","PRIVACY.md",
    "SECURITY.md","SUPPORT.md","THIRD_PARTY_NOTICES.md",
    "WINDOWS_PREREQUISITES.md","Prerequisites/README.md",
    "docs/USER_GUIDE.md","docs/TESTING.md",
})
_LINK=re.compile(r"(?<!!)\[[^]]+\]\(([^)#]+)(?:#[^)]+)?\)")


def _local_target(link: str) -> str|None:
    """Return a package-relative target; external and fragment links need no file."""
    value=link.strip()
    if not value or value.startswith("#") or value.startswith("//"):
        return None
    parts=urlsplit(value)
    if parts.scheme or parts.netloc:
        return None
    return parts.path


def render_tester_guide(version: str, notes: str) -> str:
    title=f"# CollectiGen v{version}"
    if not notes.replace("\r\n","\n").lstrip().startswith(title):
        raise ValueError("Release notes do not match the packaged application version")
    return f"""# Using CollectiGen v{version}

This alpha helps you collect images, review Tags and Descriptions, organize a
Dataset library, and prepare selected training data. Start with a disposable
library. Keep backups of existing settings and image libraries before changing
an established workflow.

## Work safely

Use **Start_CollectiGen.bat** from the extracted package. Keep every file in the
package together. Work on copies when reorganizing or recycling images, review
suggestions before treating them as confirmed facts, and use the recovery and
backup prompts if an operation is interrupted. Optional AI models and training
runtimes download only when you choose their setup actions.

## Help

- [This version's release notes](releases/v{version}.md)
- [Testing checklist](TESTING.md)
- [Windows prerequisites](../WINDOWS_PREREQUISITES.md)
- [Privacy and network use](../PRIVACY.md)
- [Support and feedback](../SUPPORT.md)
"""


def render_testing_checklist(version: str, notes: str) -> str:
    title=f"# CollectiGen v{version}"
    if not notes.replace("\r\n","\n").lstrip().startswith(title):
        raise ValueError("Release notes do not match the packaged application version")
    return f"""# Test CollectiGen v{version}

Use a disposable test library first. Start the app with **Start_CollectiGen.bat**,
then exercise the workflows described in the included release notes that matter
to you. Check that the app reopens normally after closing, that image changes
match your choices, and that cancellation or recovery messages are clear.

Report the version, the steps you took, what you expected, what happened, and
whether a test copy or real library was involved. Do not attach private images
or prompts unless you choose to share them through the support route.

- [Release notes for this version](releases/v{version}.md)
- [Support and feedback](../SUPPORT.md)
- [Privacy and network use](../PRIVACY.md)
"""


def render_compact_changelog(changelog: str, limit: int=12) -> str:
    headings=re.findall(r"(?m)^## (v[^\n]+)$",changelog)
    if not headings:
        raise ValueError("Canonical changelog has no version headings")
    rows=headings[:max(1,int(limit))]
    return "# What's New\n\n"+"\n".join(
        f"## {row}\n\nSee [release notes](docs/releases/{row.split(' — ',1)[0]}.md)."
        for row in rows
    )+"\n"


def render_delivered_copy(text: str, *, replacements: dict[str,str]) -> str:
    """Keep source legal/privacy wording while repairing package-local links."""
    result=text
    for source,target in replacements.items():
        result=result.replace(source,target)
    return result


def validate_tester_documents(root: Path) -> list[str]:
    root=Path(root); files={path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    editorial=(
        path for path in files
        if path.endswith(".md") and (
            "/" not in path or path.startswith("docs/")
            or path.startswith("Prerequisites/") or path.startswith("assets/brand/")
        )
    )
    forbidden=[path for path in editorial if path not in TESTER_DOCUMENT_ALLOWLIST and not path.startswith("docs/releases/")]
    errors=[f"forbidden tester document: {path}" for path in sorted(forbidden)]
    delivered_markdown=set(files & TESTER_DOCUMENT_ALLOWLIST)
    delivered_markdown.update(path for path in files if path.startswith("docs/releases/") and path.endswith(".md"))
    for relative in sorted(delivered_markdown):
        for link in _LINK.findall((root/relative).read_text(encoding="utf-8")):
            local=_local_target(link)
            if local is None:
                continue
            target=(root/relative).parent/local
            if not target.exists(): errors.append(f"broken tester link: {relative} -> {link}")
    return errors


def main() -> None:
    parser=argparse.ArgumentParser(); parser.add_argument("--root",type=Path); parser.add_argument("--version"); parser.add_argument("--output",type=Path); parser.add_argument("--kind",choices=("guide","testing","changelog","privacy","notices")); parser.add_argument("--validate-root",type=Path); args=parser.parse_args()
    if args.validate_root is not None:
        errors=validate_tester_documents(args.validate_root)
        if errors: raise SystemExit("\n".join(errors))
        return
    if args.root is None or args.output is None or args.kind is None:
        parser.error("--root, --version, --output, and --kind are required when generating")
    if args.kind in {"guide","testing"} and not args.version:
        parser.error("--version is required for guide and testing documents")
    notes=(args.root/"docs"/"releases"/f"v{args.version}.md").read_text(encoding="utf-8") if args.kind in {"guide","testing"} else ""
    if args.kind=="guide": text=render_tester_guide(args.version,notes)
    elif args.kind=="testing": text=render_testing_checklist(args.version,notes)
    elif args.kind=="changelog": text=render_compact_changelog((args.root/"CHANGELOG.md").read_text(encoding="utf-8"))
    elif args.kind=="privacy": text=render_delivered_copy((args.root/"PRIVACY.md").read_text(encoding="utf-8"),replacements={"[offline-first release audit](docs/OFFLINE_FIRST_AUDIT.md)":"offline-first release-audit documentation"})
    else: text=render_delivered_copy((args.root/"THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8"),replacements={"tools/trainer-sources/sd-scripts/LICENSE.md":"licenses/sd-scripts-LICENSE.md"})
    args.output.write_text(text,encoding="utf-8")


if __name__=="__main__": main()
