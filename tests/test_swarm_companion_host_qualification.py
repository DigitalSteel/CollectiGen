"""Execute only pure PowerShell policy helpers against synthetic files.

No host assembly, companion assembly or HTTP fixture is executed by these tests.
"""
import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "qualify_swarm_companion_host.ps1"
SHELL = shutil.which("pwsh") or shutil.which("powershell")
pytestmark = pytest.mark.skipif(SHELL is None, reason="PowerShell required for runner policy checks")


def literal(path):
    return "'" + str(path).replace("'", "''") + "'"


def policy(code):
    script = f"$ErrorActionPreference='Stop'; . {literal(SCRIPT)} -Mode Policy; " + code
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    return subprocess.run([SHELL, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                          capture_output=True, text=True, timeout=20)


def test_policy_import_has_no_compilation_or_execution_side_effects(tmp_path):
    result = policy("(Get-ManagedPolicy).Count")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "11"


def test_artifact_containment_size_and_identity_are_enforced(tmp_path):
    inside = tmp_path / "inside"
    inside.mkdir()
    binary = inside / "dummy.dll"
    binary.write_bytes(b"synthetic")
    valid = policy(f"$p=Assert-ContainedArtifact {literal(inside)} {literal(binary)}; "
                   "$f=Get-ArtifactIdentity $p; Assert-RecordedIdentity $p $f; 'valid'")
    assert valid.returncode == 0 and "valid" in valid.stdout, valid.stderr
    for path, limit in [(tmp_path / "outside.dll", 100), (binary, 2), (inside, 100)]:
        invalid = policy(f"Assert-ContainedArtifact {literal(inside)} {literal(path)} {limit}")
        assert invalid.returncode != 0
    stale = policy(f"$f=Get-ArtifactIdentity {literal(binary)}; $f.sha256='{'0'*64}'; "
                   f"Assert-RecordedIdentity {literal(binary)} $f")
    assert stale.returncode != 0
    assert policy(f"Get-ArtifactIdentity {literal(binary)} 2").returncode != 0


def test_copy_is_no_clobber_and_checks_source_identity(tmp_path):
    source = tmp_path / "source.dll"
    dest = tmp_path / "dest.dll"
    source.write_bytes(b"synthetic")
    command = f"$f=Get-ArtifactIdentity {literal(source)}; Copy-NewArtifact {literal(source)} {literal(dest)} $f"
    result = policy(command)
    assert result.returncode == 0 and dest.read_bytes() == b"synthetic", result.stderr
    dest.write_bytes(b"preserve")
    assert policy(command).returncode != 0
    assert dest.read_bytes() == b"preserve"


def test_dependency_metadata_is_an_exact_allowlist_not_an_arbitrary_path(tmp_path):
    # Construct valid metadata from the fixed public-source policy, then mutate it.
    build = "$target=@{}; foreach($p in (Get-ManagedPolicy).GetEnumerator()){ $target[$p.Value[0]]=@{runtime=@{($p.Value[1])=@{}}} }; "
    build += "$raw=@{runtimeTarget=@{name='.NETCoreApp,Version=v8.0'};targets=@{'.NETCoreApp,Version=v8.0'=$target}}; "
    build += "$m=$raw | ConvertTo-Json -Depth 9 | ConvertFrom-Json; "
    assert policy(build + "Assert-DependencyMetadata $m").returncode == 0
    wrong = policy(build + "$m.runtimeTarget.name='net999'; Assert-DependencyMetadata $m")
    assert wrong.returncode != 0
    wrong = policy(build + "$m.targets.'.NETCoreApp,Version=v8.0'.'SwarmUI/0.9.8.3'.runtime="
                   "[pscustomobject]@{'../../outside.dll'=@{}}; Assert-DependencyMetadata $m")
    assert wrong.returncode != 0


def test_reparse_artifact_is_rejected(tmp_path):
    source = tmp_path / "source.dll"
    source.write_bytes(b"synthetic")
    link = tmp_path / "linked.dll"
    try:
        link.symlink_to(source)
    except OSError:
        pytest.skip("Symlink creation is unavailable to this test process")
    assert policy(f"Assert-ContainedArtifact {literal(tmp_path)} {literal(link)}").returncode != 0


def test_execution_is_refused_before_any_host_lookup_without_authorization():
    result = subprocess.run([SHELL, "-NoProfile", "-NonInteractive", "-File", str(SCRIPT),
                             "-Mode", "ExecuteReviewed", "-HostBuildRoot", "Z:/must-not-be-read"],
                            capture_output=True, text=True, timeout=20)
    assert result.returncode != 0
    assert "Separate execution authorization is required" in result.stderr


def preparation():
    identity = lambda name: {"name": name, "bytes": 1, "sha256": "0" * 64}
    # Fetch policy names without host IO, so fixture metadata follows the real validator.
    names = json.loads(policy("@((Get-ManagedPolicy).Keys) | ConvertTo-Json").stdout)
    sources = json.loads(policy("@(Get-FixtureSources) | ConvertTo-Json").stdout)
    return {"schema": 1, "status": "compiled-not-executed", "hostBuildRoot": "Z:/never-read",
            "host": [{**identity(name), "assembly": "synthetic"} for name in names],
            "companion": identity("CollectiGenReadOnlyInventory.dll"),
            "harness": identity("HostQualification.dll"),
            "sources": [{**identity(Path(path).name), "relativePath": path} for path in sources],
            "dependencyMetadata": identity("SwarmUI.deps.json"), "requests": 12,
            "timeoutSeconds": 90, "coverage": "synthetic policy only",
            "compiler": identity("csc.dll"), "sdkReferences": [],
            "runner": identity("qualify_swarm_companion_host.ps1")}


def test_preparation_hash_and_exact_fields_prevent_self_authorizing_tampered_inputs(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    path = evidence / "preparation.json"
    value = preparation()
    path.write_text(json.dumps(value), encoding="utf-8")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    command = f"Read-ReviewedPreparation {literal(tmp_path)} {literal(evidence)} '{digest}'"
    assert policy(command).returncode == 0
    value["harness"]["sha256"] = "1" * 64
    path.write_text(json.dumps(value), encoding="utf-8")
    assert policy(command).returncode != 0
    for mutation in [lambda p: p.update(extra="unexpected"),
                     lambda p: p["host"][0].update(name="../outside.dll"),
                     lambda p: p["sources"][0].update(relativePath="../../outside.cs")]:
        changed = json.loads(json.dumps(value))
        mutation(changed)
        path.write_text(json.dumps(changed), encoding="utf-8")
        new_digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert policy(f"Read-ReviewedPreparation {literal(tmp_path)} {literal(evidence)} '{new_digest}'").returncode != 0


def test_pinned_input_refuses_concurrent_content_change(tmp_path):
    path = tmp_path / "pinned.dll"
    path.write_bytes(b"synthetic")
    command = f"$f=Get-ArtifactIdentity {literal(path)}; $h=Open-PinnedArtifact {literal(path)} $f; "
    command += f"try {{ try {{[IO.File]::WriteAllText({literal(path)},'changed'); throw 'write permitted'}} catch [IO.IOException] {{'locked'}} }} finally {{$h.Dispose()}}"
    result = policy(command)
    assert result.returncode == 0 and "locked" in result.stdout, result.stderr
    assert path.read_bytes() == b"synthetic"


def test_redirected_root_ancestor_is_refused(tmp_path):
    actual = tmp_path / "actual"
    actual.mkdir()
    child = actual / "evidence"
    child.mkdir()
    redirected = tmp_path / "redirected"
    try:
        redirected.symlink_to(actual, target_is_directory=True)
    except OSError:
        pytest.skip("Directory symlink creation unavailable")
    assert policy(f"Assert-NoReparseAncestors {literal(redirected / 'evidence')}").returncode != 0


def test_failure_summary_accepts_only_bounded_categories_and_never_raw_text():
    setup = "$r=[pscustomobject]@{status='failed';requests=3;checks=9;processId=123;stage='Requests';errorCategory='dependency'}; "
    accepted = policy(setup + "Get-FailureSummary $r 123 | ConvertTo-Json")
    assert accepted.returncode == 0 and json.loads(accepted.stdout)["errorCategory"] == "dependency"
    assert policy(setup + "$r.errorCategory='secret raw exception'; Get-FailureSummary $r 123").returncode != 0
    assert policy(setup + "Get-FailureSummary $r 124").returncode != 0
    assert policy(setup + "$r | Add-Member -NotePropertyName message -NotePropertyValue secret; Get-FailureSummary $r 123").returncode != 0


def test_preparation_and_execution_boundaries_are_explicit_in_runner_and_fixture():
    runner = SCRIPT.read_text(encoding="utf-8")
    fixture = (ROOT / "tests/fixtures/swarm_companion_host/Program.cs").read_text(encoding="utf-8")
    assert runner.index("if ($Mode -eq 'Policy') { return }") < runner.index("$repo =")
    assert "$process.Start()" in runner and "$process.Kill()" in runner
    assert "$watch.Elapsed.TotalSeconds -ge 90" in runner
    assert "$start.Environment.Clear()" in runner
    assert "$ApprovedPreparationSha256" in runner
    assert "await API.HandleAsyncRequest(context)" in fixture
    assert "Host.Extensions.PrepExtension(" in fixture
    assert "AssemblyLoadContext.Default.LoadFromAssemblyPath" in fixture
    assert "Host.Main(" not in fixture and ".BuildExtension(" not in fixture
    assert "Host.Sessions.CreateSession(" in fixture
    assert "requests == 12 && received == 12" in fixture
    assert "Console.SetOut(TextWriter.Null)" in fixture
