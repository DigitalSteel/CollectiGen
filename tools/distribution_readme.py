"""Build the portable README from the exact versioned release notes."""
from __future__ import annotations

import argparse
from pathlib import Path
import re


def render_distribution_readme(version: str, notes: str) -> str:
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?", version):
        raise ValueError("Invalid application version")
    notes = notes.replace("\r\n", "\n").strip()
    title = f"# CollectiGen v{version}"
    if notes.splitlines()[0:1] != [title]:
        raise ValueError("Release notes do not match the packaged application version")
    overview = (
        "Collect and prepare images, review their Tags and Descriptions, organize "
        "and search Dataset libraries, and export selected training data. Optional "
        "local AI assists image preparation. The supported local training workflow "
        "is the documented SDXL 1.0 LoRA recipe; other trainer configurations use "
        "the manual package path. Image and video requests can be drafted and "
        "reused; execution depends on configured, supported adapters."
    )
    return (
        title + "\n\n" + overview + "\n\n" + notes[len(title):].lstrip()
        + "\n\n## Start and test safely\n\n"
        "Extract the complete ZIP to a writable folder, then run "
        "**Start_CollectiGen.bat**. Keep the package together. Windows may show "
        "warnings for this unsigned build. Follow the included Windows prerequisite "
        "instructions if the launcher reports a missing dependency.\n\n"
        "Use a disposable test library first. Before upgrading an existing copy, "
        "back up its user settings and image libraries and retain the previous "
        "application folder. Do not overwrite your only working copy. "
        "Optional AI weights and trainer runtimes are separate downloads.\n\n"
        "## Guide and help\n\n"
        "- [User guide](docs/USER_GUIDE.md)\n"
        f"- [Full release notes](docs/releases/v{version}.md)\n"
        "- [Windows prerequisites](WINDOWS_PREREQUISITES.md)\n"
        "- [Support and feedback](SUPPORT.md)\n"
        "- [Privacy and network use](PRIVACY.md)\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    notes = (args.root / "docs" / "releases" / f"v{args.version}.md").read_text(encoding="utf-8")
    args.output.write_text(render_distribution_readme(args.version, notes), encoding="utf-8")


if __name__ == "__main__":
    main()
