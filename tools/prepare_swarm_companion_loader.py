"""Prepare source evidence only; never discover, build or execute a Swarm host.

The four public source inputs must be explicitly staged under the repository's
dedicated .tmp input directory. Missing SDK/package/process-isolation closure is
always reported, never inferred from a manifest, DLL or a successful source copy.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import swarm_companion_qualification as qualification
from core import swarm_configuration_backup as safe

INPUT_BASE = ROOT / ".tmp/swarm-companion-loader-inputs"
OUTPUT_BASE = ROOT / ".tmp/swarm-companion-loader-preparation"
COMMIT = "d8be0f949b602495616d15574b7b8a9504e4b711"
EXTENSION = "src/Extensions/CollectiGenReadOnlyInventory"
# Pinned public text, not inputs read from an installed host. No package payloads.
PUBLIC_SOURCES = {
    "src/SwarmUI.extension.props": "ed9ad0255018b1c0b13031088119ef04dca35603aa293554ba7fb2cbcbaa0aae",
    "src/SwarmUI.deps.props": "28a182c0ed00d75329a302c99438c4786986e19ef7b7afb1d4663ae71b590d03",
    "src/GlobalUsings.cs": "b28f0e82bcf4e6eb8ff82672e5d4ac8d4753f30a1f465af66dfc5004fb1dd9f5",
    "src/GlobalSuppressions.cs": "b5948580cb6b9aa4514ca11ae1ea37fdee9aa1223539b1624cd448616ec907fc",
}
SOURCE_LIMIT = 128 * 1024
MISSING_CLOSURE = (
    "Exact detached host/runtime, SDK/reference packs and complete offline package/import/task closure have not been validated.",
    "The real BuildExtension fixture and owned build-process tree have not been compiled or qualified.",
    "Fixture-specific network/process containment has not been qualified; ordinary CollectiGen use is unaffected.",
    "A new exact-packet build/execution grant is required; the prior one-run grant is consumed.",
)


class PreparationError(ValueError):
    pass


def validate_project(raw: bytes) -> None:
    """Check the reviewed library project without evaluating any MSBuild input."""
    expected = (
        ("PropertyGroup", {}, (("AssemblyName", {}, "CollectiGenReadOnlyInventory"), ("Nullable", {}, "enable"))),
        ("ItemGroup", {}, (("FrameworkReference", {"Include": "Microsoft.AspNetCore.App"}, ""),)),
        ("Import", {"Project": "../../SwarmUI.extension.props"}, ()),
    )
    try:
        if len(raw) > SOURCE_LIMIT or b"<!" in raw.replace(b"<!--", b""):
            raise ValueError("Unsupported XML declaration")
        project = ET.fromstring(raw)
        actual = tuple((node.tag, node.attrib, tuple((child.tag, child.attrib, (child.text or "").strip())
                       for child in node)) for node in project)
        if (project.tag != "Project" or project.attrib != {"Sdk": "Microsoft.NET.Sdk"}
                or actual != expected or any(list(child) for node in project for child in node)):
            raise ValueError("Project contract changed")
    except (ET.ParseError, ValueError) as exc:
        raise PreparationError("Expected the reviewed library project, explicit ASP.NET framework reference and exact upstream import.") from exc


def _inside(value: Path, base: Path) -> Path:
    # This source-only tool cannot be pointed at an installed runtime or arbitrary
    # private root. No path enumeration/discovery is needed to impose the boundary.
    path = Path(value)
    if not path.is_absolute() or not safe._under(path, base) or path == base or ".." in path.parts:
        raise PreparationError(f"Choose a child of the dedicated directory: {base}")
    return safe._destination_path(path)


def _read(path: Path):
    before = safe._regular(path)
    if not 0 < before.st_size <= SOURCE_LIMIT:
        raise PreparationError("Source input exceeds the 128 KiB bound or is empty.")
    with path.open("rb") as stream:
        if not safe._same_open_stat(before, os.fstat(stream.fileno())):
            raise PreparationError("Source changed while opening.")
        raw = stream.read(SOURCE_LIMIT + 1)
        if not safe._same_open_stat(before, os.fstat(stream.fileno())):
            raise PreparationError("Source changed while reading.")
    if len(raw) != before.st_size or not safe._same_stat(before, safe._regular(path)):
        raise PreparationError("Source changed while reading.")
    return raw, before


def _collect(inputs: Path):
    inputs = _inside(inputs, INPUT_BASE)
    safe._directory_identity(inputs)
    specs = [(f"{EXTENSION}/{name}", ROOT / qualification._SOURCE / name, digest, "repository-reviewed")
             for name, digest in zip(qualification.FILES[:3], qualification._HASHES[:3])]
    specs += [(name, inputs / name, digest, f"https://github.com/mcmonkeyprojects/SwarmUI/blob/{COMMIT}/{name}")
              for name, digest in PUBLIC_SOURCES.items()]
    rows, snapshots, missing = [], [], []
    for name, path, digest, provenance in specs:
        safe._destination_path(path)
        try:
            path.lstat()
        except FileNotFoundError:
            missing.append(name)
            continue
        raw, stamp = _read(path)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise PreparationError(f"Source differs from reviewed bytes: {name}")
        if name.endswith(".csproj"):
            validate_project(raw)
        rows.append(dict(path=name, bytes=len(raw), sha256=digest, provenance=provenance))
        snapshots.append((path, raw, stamp))
    for path, _, stamp in snapshots:
        if not safe._same_stat(stamp, safe._regular(path)):
            raise PreparationError("Source changed during preparation.")
    report = dict(schema=1, kind="collectigen.swarm.loader-source-preparation", upstream_commit=COMMIT,
                  status="source-prepared" if not missing else "source-incomplete", source_ready=not missing,
                  offline_build_ready=False, runtime_ready=False, execution_authorized=False,
                  normal_loader_qualified=False, install_supported=False,
                  sources=rows, missing_sources=missing, missing_execution_closure=list(MISSING_CLOSURE),
                  entrypoint="ExtensionsManager.BuildExtension(string folder, string projFile)",
                  excluded_entrypoints=["PrepExtensions", "Program.Main"],
                  cache_limit="Release cache uses eight Git characters or unknown, not source-byte identity.",
                  future_command="No executable command issued: complete offline inputs, fixture and containment need separate review.")
    return report, snapshots


def prepare(inputs: Path, output: Path | None = None) -> dict:
    """Review seven exact source files; optionally create a new detached packet.

    Unknown siblings, caller manifests, packages and binaries are never read.
    A completed source packet is not an installer or a usable build closure.
    Failed publication retains its exact directory with intent but no completion.
    """
    report, snapshots = _collect(inputs)
    if output is None:
        return report
    output = _inside(output, OUTPUT_BASE)
    if not report["source_ready"]:
        raise PreparationError("Source inputs are incomplete; review missing_sources before creating a packet.")
    safe._parent_stat(output.parent)  # never create arbitrary parent directories
    output.mkdir()  # no clobber, including incomplete earlier attempts
    identity = safe._directory_identity(output)

    def write(relative: str, raw: bytes):
        safe._check_directory_identity(output, identity)
        path = output / relative
        safe._destination_path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        safe._destination_path(path)
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        if _read(path)[0] != raw:
            raise PreparationError("Packet readback failed; retain the incomplete directory.")
        safe._check_directory_identity(output, identity)

    write("intent.json", b'{"schema":1,"kind":"loader-source-preparation","complete":false}\n')
    for row, (path, raw, stamp) in zip(report["sources"], snapshots):
        if not safe._same_stat(stamp, safe._regular(path)):
            raise PreparationError("Source changed; retain the incomplete directory.")
        write("sources/" + row["path"], raw)
    for path, _, stamp in snapshots:
        if not safe._same_stat(stamp, safe._regular(path)):
            raise PreparationError("Source changed; retain the incomplete directory.")
    for row, (_, raw, _) in zip(report["sources"], snapshots):
        if _read(output / "sources" / row["path"])[0] != raw:
            raise PreparationError("Packet source changed; retain the incomplete directory.")
    write("preparation.json", (json.dumps(report, indent=2) + "\n").encode("utf-8"))
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True, help="Explicit detached public source folder beneath .tmp/swarm-companion-loader-inputs")
    parser.add_argument("--output", type=Path, help="New child of an existing .tmp/swarm-companion-loader-preparation directory; source copies only")
    args = parser.parse_args(argv)
    try:
        report = prepare(args.inputs, args.output)
    except (PreparationError, safe.BackupError, OSError) as exc:
        print(json.dumps(dict(status="refused", reason=str(exc), runtime_ready=False)))
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["source_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
