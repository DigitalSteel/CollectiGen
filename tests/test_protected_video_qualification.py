"""Synthetic metadata only: referenced runtime/model files deliberately do not exist."""
from copy import deepcopy
from dataclasses import asdict
import json
import os
from pathlib import Path
import socket
import subprocess

import pytest

from tools import qualify_protected_video as tool


@pytest.fixture(autouse=True)
def no_external_effects(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Metadata planning attempted network or process execution")
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)


def metadata(tmp_path):
    runtime, PackFile, PackSelection, Request, source = tool._contracts()
    from core.video_generation import Rational
    qualified = dict(tool._constant(source["core/comfy_video_resources.py"], "QUALIFIED_MODELS"))
    recipe = tool._constant(source["core/comfy_video_adapter.py"], "_RECIPE")
    adapter = tool._constant(source["core/comfy_video_adapter.py"], "ADAPTER_VERSION")
    import hashlib
    template = hashlib.sha256(json.dumps(recipe, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    root = tmp_path / "unopened-payloads"
    models = {role: runtime.RuntimeModel(role, root / "models" / (role + ".safetensors"), sha)
              for role, sha in qualified.items()}
    config = runtime.RuntimeConfig(root / "source", root / "python" / "python.exe", root / "python",
        models["transformer"], models["text_encoder"], models["vae"], root / "workspace", 8190, 1024, True)
    def file(role, relative, sha, size=100):
        return PackFile(role, str(root / relative), relative, sha, size, "NOASSERTION", {"kind": "synthetic metadata"})
    files = [file("interpreter", "python/python.exe", "a" * 64),
             file("dependency_manifest", "deps.json", "b" * 64)]
    files += [file("source:file" + str(index), "source/" + path, sha)
              for index, (path, sha) in enumerate(runtime.LOADER_SOURCE_HASHES.items())]
    files += [file("model:" + role, "models/" + role + ".safetensors", sha) for role, sha in qualified.items()]
    pack = PackSelection(tuple(files), tuple(qualified), runtime.LOADER_REVISION, "python/python.exe", "deps.json",
        {"comfy": "0.36.0"}, True, ("Synthetic attribution unresolved",)).manifest_dict()
    selected = {"schema_id": tool.RUNTIME_SCHEMA, "config": json.loads(json.dumps(asdict(config), default=str)),
        "source_prefix": "source", "python_sha256": "a" * 64, "runtime_fingerprint": "c" * 64,
        "model_manifest": {role: {"path": str(model.path), "sha256": model.sha256, "size": 100,
            "file_name": Path(model.path).name, "file_state": [1, 2, 100, 4]} for role, model in models.items()}}
    request = Request(task="t2v", model_resource_id="sha256:" + qualified["transformer"],
        positive_prompt="Synthetic moving geometric shapes", negative_prompt="", goal="", motion="", camera="",
        width=512, height=288, frame_count=9, fps=Rational(24, 1), seed=173,
        resources=tuple("sha256:" + qualified[r] for r in ("text_encoder", "vae")),
        template_version="sha256:" + template, adapter_version=adapter, runtime_version="0.36.0").to_dict()
    return pack, selected, request


def report(plan):
    return {"schema_id": tool.REPORT_SCHEMA, "plan_sha256": plan["plan_sha256"], "binding": deepcopy(plan["binding"]),
        "outcome": "reported_complete", "evidence": {key: {"sha256": "d" * 64, "byte_length": 100} for key in tool.EVIDENCE}}


def test_default_and_help_do_not_read_inputs_or_import_app_contracts(monkeypatch, capsys):
    forbidden = lambda *a, **k: pytest.fail("Default/help performed a metadata read")
    monkeypatch.setattr(tool, "_read", forbidden)
    monkeypatch.setattr(tool, "_contracts", forbidden)
    assert tool.main([]) == 0
    with pytest.raises(SystemExit) as caught:
        tool.main(["--help"])
    assert caught.value.code == 0 and "no execute command" in capsys.readouterr().out


def test_plan_never_probes_embedded_payload_paths_and_never_grants_qualification(tmp_path, monkeypatch):
    inputs = metadata(tmp_path)
    original = Path.stat
    forbidden_root = tmp_path / "unopened-payloads"
    def stat_guard(path, *args, **kwargs):
        if path == forbidden_root or forbidden_root in path.parents:
            pytest.fail("Embedded payload path was probed")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "stat", stat_guard)
    plan = tool.build_plan(*inputs)
    assert plan["authority"] == tool.AUTHORITY
    assert plan["unresolved_gates"] and len(plan["binding"]["loader_source_hashes"]) == 15
    assert "core/comfy_video_supervisor.py" in plan["binding"]["repository_sources"]
    assert tool.check_report(plan, report(plan))["status"] == "compatible_metadata_only"
    assert not any(tool.check_report(plan, report(plan))[key] for key in tool.AUTHORITY)


@pytest.mark.parametrize("change", ["source", "interpreter", "model", "recipe", "old_revision", "qualified_boolean"])
def test_plan_rejects_incompatible_selection_metadata(tmp_path, change):
    pack, runtime, request = metadata(tmp_path)
    if change == "source": pack["files"][2]["sha256"] = "e" * 64
    elif change == "interpreter": runtime["python_sha256"] = "f" * 64
    elif change == "model": runtime["model_manifest"]["vae"]["sha256"] = "e" * 64
    elif change == "recipe": request["adapter_version"] = "legacy"
    elif change == "old_revision": pack["source_revision"] = "historical"
    else: pack["independently_offline_qualified"] = True
    with pytest.raises(ValueError):
        tool.build_plan(pack, runtime, request)


@pytest.mark.parametrize("change", ["old_report", "missing_cleanup", "missing_closure", "boolean_evidence", "binding", "plan", "qualified_claim", "cancelled", "failed", "uncertain"])
def test_partial_historical_or_mismatched_reports_never_pass_join(tmp_path, change):
    plan = tool.build_plan(*metadata(tmp_path))
    candidate = report(plan)
    if change == "old_report": candidate = {"state": "verified", "owned_runtime_stopped": True}
    elif change == "missing_cleanup": candidate["evidence"].pop("cleanup")
    elif change == "missing_closure": candidate["evidence"].pop("dependency_closure")
    elif change == "boolean_evidence": candidate["evidence"]["owned_readiness"] = True
    elif change == "binding": candidate["binding"]["bootstrap_sha256"] = "e" * 64
    elif change == "plan": candidate["plan_sha256"] = "e" * 64
    elif change == "qualified_claim": candidate["runtime_qualified"] = True
    else: candidate["outcome"] = change
    checked = tool.check_report(plan, candidate)
    assert checked["status"] == "incompatible" and checked["reasons"]
    assert all(checked[key] is False for key in tool.AUTHORITY)


def test_i2v_t2v_and_changed_request_evidence_are_not_interchangeable(tmp_path):
    pack, selected, request = metadata(tmp_path)
    plan = tool.build_plan(pack, selected, request)
    from core.video_generation import ImageSourceReference
    request.update(task="i2v", source_image=ImageSourceReference("e" * 64, 10, "f" * 64).to_dict())
    i2v = tool.build_plan(pack, selected, request)
    assert tool.check_report(i2v, report(plan))["status"] == "incompatible"
    altered = deepcopy(plan); altered["authority"]["runtime_qualified"] = True
    with pytest.raises(ValueError, match="plan or repository"):
        tool.check_report(altered, report(plan))


def test_cli_reads_only_explicit_json_creates_no_clobber_artifact(tmp_path, capsys):
    inputs = metadata(tmp_path)
    paths = [tmp_path / name for name in ("selection.json", "runtime.json", "request.json")]
    for path, value in zip(paths, inputs): path.write_bytes(tool.canonical(value))
    output = tmp_path / "plan.json"
    args = ["plan", "--selection", str(paths[0]), "--runtime", str(paths[1]), "--request", str(paths[2]), "--output", str(output)]
    assert tool.main(args) == 0
    initial = output.read_bytes()
    assert tool.main(args) == 2 and output.read_bytes() == initial
    assert tool.main([*args[:-1], str(paths[0])]) == 2
    proof = tmp_path / "report.json"; proof.write_bytes(tool.canonical(report(tool.read_json(output))))
    assert tool.main(["check", "--plan", str(output), "--report", str(proof)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "compatible_metadata_only"
    assert not (tmp_path / "unopened-payloads").exists()


def test_json_is_bounded_and_strict(tmp_path, monkeypatch):
    path = tmp_path / "bad.json"
    for raw in (b'{"key":1,"key":2}', b'{"value":NaN}'):
        path.write_bytes(raw)
        with pytest.raises(ValueError): tool.read_json(path)
    path.write_bytes(b" " * 33)
    monkeypatch.setattr(tool, "MAX_INPUT", 32)
    with pytest.raises(ValueError, match="bounded regular"):
        tool.read_json(path)


def test_linked_input_is_rejected_without_parsing(tmp_path):
    original = tmp_path / "original.json"; original.write_bytes(b"{}")
    alias = tmp_path / "alias.json"
    os.link(original, alias)
    with pytest.raises(ValueError, match="bounded regular"):
        tool.read_json(alias)


def test_payload_input_is_refused_before_any_file_probe(tmp_path, monkeypatch):
    monkeypatch.setattr(tool, "_read", lambda *a: pytest.fail("Payload input was probed"))
    with pytest.raises(ValueError, match="JSON metadata"):
        tool.read_json(tmp_path / "model.safetensors")


def test_linked_output_never_changes_its_target(tmp_path):
    inputs = metadata(tmp_path)
    paths = [tmp_path / name for name in ("selection.json", "runtime.json", "request.json")]
    for path, value in zip(paths, inputs): path.write_bytes(tool.canonical(value))
    original = tmp_path / "retained.json"; original.write_bytes(b'{"keep":true}')
    output = tmp_path / "linked.json"; os.link(original, output)
    assert tool.main(["plan", "--selection", str(paths[0]), "--runtime", str(paths[1]), "--request", str(paths[2]),
                      "--output", str(output)]) == 2
    assert original.read_bytes() == b'{"keep":true}'


def test_report_embedded_paths_are_rejected_without_being_opened(tmp_path):
    plan = tool.build_plan(*metadata(tmp_path))
    candidate = report(plan)
    candidate["evidence"]["cleanup"]["path"] = str(tmp_path / "do-not-read.json")
    assert tool.check_report(plan, candidate)["status"] == "incompatible"
