"""Source-packet policy only; no installed inputs, builds or host execution."""
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools import prepare_swarm_companion_loader as tool


PROJECT = b'''<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>
<AssemblyName>CollectiGenReadOnlyInventory</AssemblyName><Nullable>enable</Nullable>
</PropertyGroup><ItemGroup><FrameworkReference Include="Microsoft.AspNetCore.App" /></ItemGroup>
<Import Project="../../SwarmUI.extension.props" /></Project>'''


@pytest.fixture
def rig(tmp_path, monkeypatch):
    root = tmp_path / "repository"
    sources = root / "authored"
    sources.mkdir(parents=True)
    hashes = []
    for name in tool.qualification.FILES[:3]:
        raw = PROJECT if name.endswith(".csproj") else b"synthetic reviewed source"
        (sources / name).write_bytes(raw)
        hashes.append(hashlib.sha256(raw).hexdigest())
    input_base, output_base = root / "inputs", root / "packets"
    inputs = input_base / "detached"
    (inputs / "src").mkdir(parents=True)
    output_base.mkdir()
    public_pins = {}
    for name in tool.PUBLIC_SOURCES:
        raw = ("synthetic pinned " + name).encode()
        (inputs / name).write_bytes(raw)
        public_pins[name] = hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(tool, "ROOT", root)
    monkeypatch.setattr(tool, "INPUT_BASE", input_base)
    monkeypatch.setattr(tool, "OUTPUT_BASE", output_base)
    monkeypatch.setattr(tool, "PUBLIC_SOURCES", public_pins)
    monkeypatch.setattr(tool.qualification, "_SOURCE", "authored")
    monkeypatch.setattr(tool.qualification, "_HASHES", (*hashes, "0" * 64))
    # Any accidental promotion into the existing provider/host read must fail.
    def forbidden(*_args, **_kwargs):
        raise AssertionError("Retained qualification is outside source preparation")
    monkeypatch.setattr(tool.qualification.PinnedCompanionQualification, "verify", forbidden)
    return SimpleNamespace(root=root, sources=sources, inputs=inputs, output=output_base / "new")


def test_complete_source_packet_is_always_incomplete_for_build_and_execution(rig):
    report = tool.prepare(rig.inputs)
    assert not rig.output.exists()
    assert report["source_ready"] and len(report["sources"]) == 7
    for key in ("offline_build_ready", "runtime_ready", "execution_authorized", "normal_loader_qualified", "install_supported"):
        assert report[key] is False
    assert len(report["missing_execution_closure"]) == 4
    assert report["excluded_entrypoints"] == ["PrepExtensions", "Program.Main"]
    assert all(row["bytes"] > 0 for row in report["sources"])


def test_materialization_is_exact_source_only_and_no_clobber(rig):
    preview = tool.prepare(rig.inputs)
    result = tool.prepare(rig.inputs, rig.output)
    assert result == preview == json.loads((rig.output / "preparation.json").read_text())
    for row in result["sources"]:
        raw = (rig.output / "sources" / row["path"]).read_bytes()
        assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
    before = (rig.output / "preparation.json").read_bytes()
    with pytest.raises(FileExistsError):
        tool.prepare(rig.inputs, rig.output)
    assert (rig.output / "preparation.json").read_bytes() == before


def test_missing_inputs_report_exact_source_gaps_and_refuse_copy(rig):
    name = next(iter(tool.PUBLIC_SOURCES))
    (rig.inputs / name).unlink()
    report = tool.prepare(rig.inputs)
    assert report["missing_sources"] == [name] and not report["source_ready"]
    with pytest.raises(tool.PreparationError, match="incomplete"):
        tool.prepare(rig.inputs, rig.output)
    assert not rig.output.exists()


def test_manifest_claims_binaries_and_unrelated_siblings_are_never_read(rig, monkeypatch):
    (rig.inputs / "preparation.json").write_text(json.dumps({"runtime_ready": True, "offline_build_ready": True}))
    (rig.inputs / "SwarmUI.dll").write_bytes(b"untrusted")
    original = tool._read
    names = []
    def read(path):
        names.append(path.name)
        return original(path)
    monkeypatch.setattr(tool, "_read", read)
    assert tool.prepare(rig.inputs)["runtime_ready"] is False
    assert "preparation.json" not in names and "SwarmUI.dll" not in names


@pytest.mark.parametrize("kind", ["changed", "empty", "large", "hardlink", "directory", "symlink"])
def test_unsafe_public_input_refused_without_destination(rig, kind):
    path = rig.inputs / next(iter(tool.PUBLIC_SOURCES))
    if kind == "changed": path.write_bytes(b"different import")
    elif kind == "empty": path.write_bytes(b"")
    elif kind == "large": path.write_bytes(b"x" * (tool.SOURCE_LIMIT + 1))
    elif kind == "hardlink": os.link(path, path.with_name("alias"))
    else:
        path.unlink()
        if kind == "directory": path.mkdir()
        else:
            try: path.symlink_to(rig.sources / tool.qualification.FILES[0])
            except OSError: pytest.skip("Symlink creation unavailable")
    with pytest.raises((tool.PreparationError, tool.safe.BackupError)):
        tool.prepare(rig.inputs, rig.output)
    assert not rig.output.exists()


@pytest.mark.parametrize("location", ["outside-input", "outside-output", "input-base", "output-base", "parent-escape"])
def test_only_dedicated_detached_roots_are_admitted_before_content_reads(rig, location, monkeypatch):
    inputs, output = rig.inputs, rig.output
    if location == "outside-input": inputs = rig.root / "installed-host"
    elif location == "outside-output": output = rig.root / "installed-host"
    elif location == "input-base": inputs = tool.INPUT_BASE
    elif location == "output-base": output = tool.OUTPUT_BASE
    else: inputs = rig.inputs / ".." / "elsewhere"
    with pytest.raises(tool.PreparationError, match="dedicated"):
        tool.prepare(inputs, output)
    assert not (rig.root / "installed-host").exists()


@pytest.mark.parametrize("mutation", [
    lambda raw: raw.replace(b'<FrameworkReference Include="Microsoft.AspNetCore.App" />', b""),
    lambda raw: raw.replace(b'Microsoft.NET.Sdk"', b'Microsoft.NET.Sdk.Web"'),
    lambda raw: raw.replace(b'../../SwarmUI.extension.props', b'../../unexpected.props'),
    lambda raw: raw.replace(b'</Project>', b'<Target Name="Execute"><Exec Command="host" /></Target></Project>'),
    lambda raw: raw.replace(b'</ItemGroup>', b'<PackageReference Include="extra" Version="1" /></ItemGroup>'),
    lambda raw: b'<!DOCTYPE Project [<!ENTITY test "payload">]>' + raw,
])
def test_project_contract_refuses_unreviewed_imports_or_executable_targets(mutation):
    with pytest.raises(tool.PreparationError):
        tool.validate_project(mutation(PROJECT))


def test_mid_copy_source_change_retains_intent_without_completion(rig, monkeypatch):
    real_read = tool._read
    changed = False
    def race(path):
        nonlocal changed
        result = real_read(path)
        if path.name == "intent.json" and not changed:
            changed = True
            (rig.sources / tool.qualification.FILES[0]).write_bytes(b"concurrent edit")
        return result
    monkeypatch.setattr(tool, "_read", race)
    with pytest.raises(tool.PreparationError, match="changed"):
        tool.prepare(rig.inputs, rig.output)
    assert (rig.output / "intent.json").is_file()
    assert not (rig.output / "preparation.json").exists()


def test_partial_write_retained_without_completion(rig, monkeypatch):
    original = Path.open
    def fail(path, mode="r", *args, **kwargs):
        if mode == "xb" and path.name.endswith(".csproj"):
            raise OSError("synthetic write failure")
        return original(path, mode, *args, **kwargs)
    monkeypatch.setattr(Path, "open", fail)
    with pytest.raises(OSError, match="synthetic"):
        tool.prepare(rig.inputs, rig.output)
    assert (rig.output / "intent.json").exists()
    assert not (rig.output / "preparation.json").exists()


def test_changed_copied_source_cannot_receive_completed_packet(rig, monkeypatch):
    original = tool._read
    copied_first = rig.output / "sources" / tool.EXTENSION / tool.qualification.FILES[0]
    changed = False
    def tamper(path):
        nonlocal changed
        result = original(path)
        if path == rig.output / "sources/src/GlobalSuppressions.cs" and not changed:
            changed = True
            copied_first.write_bytes(b"changed after initial readback")
        return result
    monkeypatch.setattr(tool, "_read", tamper)
    with pytest.raises(tool.PreparationError, match="Packet source changed"):
        tool.prepare(rig.inputs, rig.output)
    assert (rig.output / "intent.json").exists()
    assert not (rig.output / "preparation.json").exists()


def test_help_performs_no_source_reads_and_no_execution_option_exists(monkeypatch, capsys):
    def forbidden(*_args): raise AssertionError("Help must be inert")
    monkeypatch.setattr(tool, "_collect", forbidden)
    with pytest.raises(SystemExit) as result:
        tool.main(["--help"])
    assert result.value.code == 0
    assert "source" in capsys.readouterr().out.lower()
    with pytest.raises(SystemExit) as result:
        tool.main(["--inputs", "x", "--execute"])
    assert result.value.code == 2
