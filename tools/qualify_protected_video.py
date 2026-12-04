"""Inert protected-video qualification plans and metadata compatibility checks.

There is deliberately no execute command. No supplied evidence can grant runtime
readiness, offline qualification, access permission or redistribution clearance.
"""
from __future__ import annotations

import argparse
import ast
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys

ROOT = Path(__file__).absolute().parent.parent
MAX_INPUT = 64 * 1024 * 1024
PLAN_SCHEMA = "collectigen.protected-video-qualification-plan.v1"
REPORT_SCHEMA = "collectigen.protected-video-qualification-report.v1"
RUNTIME_SCHEMA = "collectigen.protected-video-runtime-selection.v1"
SOURCE_PATHS = (
    "core/comfy_video_runtime.py", "core/comfy_video_supervisor.py", "core/comfy_video_lifecycle.py",
    "core/training_process_windows.py", "core/comfy_video_adapter.py", "core/comfy_video_resources.py",
    "core/video_generation_execution.py", "core/video_generation.py", "core/video_dependency_pack.py",
    "core/video_generation_graph.py", "core/model_execution_cache.py", "core/model_use_leases.py", "core/model_usage.py",
    "tools/qualify_protected_video.py",
)
EVIDENCE = ("dependency_closure", "attribution_review", "owned_readiness", "exact_loader_bindings",
            "native_job", "full_decode_readback", "phase_times_and_peak_resources", "network_isolation", "cleanup")
AUTHORITY = {"execution_authorized": False, "runtime_qualified": False, "independently_offline_qualified": False}
PROTOCOL = (
    "Obtain separate explicit authority for the exact inventory/copy scope, synthetic request, GPU budget and process-scoped network test. No download or installation is implied.",
    "Inventory and verify the complete interpreter, Python packages, native libraries, stock source and data dependencies through the canonical dependency-pack owner. Resolve attribution separately; declared closure is not proof.",
    "Rebuild the current canonical runtime preview and compare every planned identity. Stop on changed bytes, paths, recipe, request or source; never repair by downloading or falling back to another model.",
    "After authorization, use the canonical lifecycle, adapter and execution owners. Record nonce-bound readiness and exact loader bindings, then the one reviewed request, native attempt/history, full decoding and persisted readback.",
    "Retain whole-job phase timings and peak RAM/VRAM measurements with machine identity and limits; absent measurements remain unknown. A short successful clip does not establish other output sizes or quality.",
    "On success, cancellation, exception or uncertain outcome, request exact owned stop and retain positive terminal evidence plus a fresh zero-member Job observation before release. Missing receipts/processes never authorize unpinning.",
    "Remove only the exact test-owned network rule after its owner exits, verify cleanup, and retain unresolved cleanup explicitly. Do not delete copies, touch libraries or resubmit uncertain jobs automatically.",
    "Keep I2V and T2V evidence separate. Review full dependency closure, attribution, hardware limits and consolidated user workflow/output quality before any later qualification decision. This checker makes none of those decisions.",
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def _hash(value):
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("An exact full SHA-256 identity is required.")
    return value


def _read(path):
    """Only explicit input/output files or the fixed repository source list."""
    path = Path(path).absolute()
    for parent in (path, *path.parents):
        state = parent.lstat()
        if stat.S_ISLNK(state.st_mode) or getattr(state, "st_file_attributes", 0) & 0x400:
            raise ValueError("Redirected qualification input is not supported.")
    before = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > MAX_INPUT:
        raise ValueError("Qualification input must be one bounded regular file.")
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        raw = stream.read(MAX_INPUT + 1)
        after = os.fstat(stream.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)
    if len(raw) > MAX_INPUT or not identity(before) == identity(opened) == identity(after) == identity(path.stat()):
        raise ValueError("Qualification input changed while reading.")
    return raw


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate qualification JSON fields are not supported.")
        result[key] = value
    return result


def read_json(path):
    if Path(path).suffix.casefold() != ".json":
        raise ValueError("Choose an explicit JSON metadata input, never a runtime or model payload.")
    return json.loads(_read(path).decode("utf-8"), object_pairs_hook=_pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Non-finite qualification JSON")))


def _constant(raw, name):
    for node in ast.parse(raw.decode("utf-8-sig")).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError("The repository's canonical qualification contract is unavailable.")


def _contracts():
    # Help/default never reach imports or repository reads. These modules expose
    # inert value contracts; no runtime/pack service method is invoked.
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        from core import comfy_video_runtime as runtime
        from core.video_dependency_pack import PackFile, PackSelection
        from core.video_generation import VideoGenerationRequest
    finally:
        sys.dont_write_bytecode = previous
    source = {path: _read(ROOT / path) for path in SOURCE_PATHS}
    for name in ("LOADER_REVISION", "LOADER_CONTRACT", "LOADER_SOURCE_HASHES"):
        if getattr(runtime, name) != _constant(source["core/comfy_video_runtime.py"], name):
            raise ValueError("Loaded source contracts differ from repository text; restart this metadata tool.")
    return runtime, PackFile, PackSelection, VideoGenerationRequest, source


def build_plan(selection, runtime_selection, request):
    """Validate supplied metadata; never open any referenced payload path."""
    if any(not isinstance(value, dict) for value in (selection, runtime_selection, request)):
        raise ValueError("Choose explicit pack, runtime-selection and request objects.")
    if any(len(canonical(value)) > MAX_INPUT for value in (selection, runtime_selection, request)):
        raise ValueError("Qualification metadata exceeds its bound.")
    runtime, PackFile, PackSelection, Request, source = _contracts()
    if (selection.get("schema_id") != "collectigen.video-dependency-pack.v1"
            or type(selection.get("schema_version")) is not int or selection["schema_version"] != 1
            or selection.get("independently_offline_qualified") is not False):
        raise ValueError("Use a canonical selected-pack manifest without qualification claims.")
    known = {"schema_id", "schema_version", "files", "model_roles", "source_revision", "interpreter_relative_path",
             "dependency_manifest_relative_path", "compatibility_pins", "runtime_closure_supplied",
             "attribution_gates", "independently_offline_qualified"}
    # PackFile validates metadata only. The dummy absolute root is never read,
    # serialized or used for discovery; relative pack paths remain portable.
    files = tuple(PackFile(row["role"], str(ROOT / ".unopened-pack" / row["path"]), row["path"],
        row["sha256"], row["byte_length"], row["license_id"], row["source_record"],
        {k: v for k, v in row.items() if k not in {"role", "path", "sha256", "byte_length", "license_id", "source_record"}})
        for row in selection["files"])
    pack = PackSelection(files, tuple(selection["model_roles"]), selection["source_revision"],
        selection["interpreter_relative_path"], selection["dependency_manifest_relative_path"],
        selection["compatibility_pins"], selection.get("runtime_closure_supplied", False),
        tuple(selection.get("attribution_gates", ())), {k: v for k, v in selection.items() if k not in known})
    if pack.manifest_dict() != selection or pack.source_revision != runtime.LOADER_REVISION:
        raise ValueError("Pack metadata is not the current pinned protected-loader selection.")
    expected_runtime_keys = {"schema_id", "config", "source_prefix", "python_sha256", "model_manifest", "runtime_fingerprint"}
    if set(runtime_selection) != expected_runtime_keys or runtime_selection["schema_id"] != RUNTIME_SCHEMA:
        raise ValueError("Use the explicit protected runtime-selection metadata schema.")
    config_value = deepcopy(runtime_selection["config"])
    for role in ("transformer", "text_encoder", "vae"):
        config_value[role] = runtime.RuntimeModel(**config_value[role])
    config = runtime.RuntimeConfig(**config_value)
    if not config.protected_loader:
        raise ValueError("This plan is only for the pinned protected loader.")
    for path in (config.source_root, config.python_executable, config.python_runtime_root, config.workspace_root):
        if not isinstance(path, (str, Path)) or not Path(path).is_absolute():
            raise ValueError("Runtime selection needs explicit absolute paths; they will not be probed.")
    prefix = PurePosixPath(runtime_selection["source_prefix"])
    if prefix.is_absolute() or not prefix.parts or any(p in {"..", "."} or ":" in p or "\\" in p for p in prefix.parts):
        raise ValueError("Choose an exact relative source prefix inside the selected pack.")
    by_path = {row.relative_path: row for row in files}
    by_role = {row.role: row for row in files}
    for relative, expected in runtime.LOADER_SOURCE_HASHES.items():
        row = by_path.get((prefix / relative).as_posix())
        if row is None or row.sha256 != expected or not row.role.startswith("source:"):
            raise ValueError("The pack lacks an exact pinned protected-loader source file.")
    python_sha = _hash(runtime_selection["python_sha256"])
    if by_role["interpreter"].sha256 != python_sha:
        raise ValueError("Selected interpreter differs from the pack metadata.")
    qualified = dict(_constant(source["core/comfy_video_resources.py"], "QUALIFIED_MODELS"))
    models = runtime_selection["model_manifest"]
    if not isinstance(models, dict) or set(models) != set(qualified) or set(pack.model_roles) != set(qualified):
        raise ValueError("The plan needs only the exact three qualified Wan inputs.")
    extra_paths = {}
    for role, sha in qualified.items():
        model, row = getattr(config, role), models[role]
        selected = by_role["model:" + role]
        if (not isinstance(row, dict) or set(row) != {"path", "sha256", "size", "file_name", "file_state"}
                or model.sha256 != sha or row["sha256"] != sha or selected.sha256 != sha
                or row["path"] != str(model.path) or not Path(row["path"]).is_absolute()
                or row["file_name"] != Path(row["path"]).name or Path(row["path"]).suffix.casefold() != ".safetensors"
                or type(row["size"]) is not int or row["size"] <= 0 or row["size"] != selected.byte_length
                or not isinstance(row["file_state"], list) or not 1 <= len(row["file_state"]) <= 16
                or any(type(v) is not int or v < 0 for v in row["file_state"])):
            raise ValueError("A selected model differs from its exact recipe or pack metadata.")
        category = {"transformer": "diffusion_models", "text_encoder": "text_encoders", "vae": "vae"}[role]
        extra_paths["collectigen_" + role] = {"is_default": True, category: str(Path(model.path).parent)}
    if len({row["file_name"].casefold() for row in models.values()}) != 3:
        raise ValueError("Selected model names must be unambiguous.")
    recipe = _constant(source["core/comfy_video_adapter.py"], "_RECIPE")
    adapter = _constant(source["core/comfy_video_adapter.py"], "ADAPTER_VERSION")
    template = hashlib.sha256(json.dumps(recipe, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    typed = Request.from_dict(request)
    if (not typed.schema_supported or typed.runtime_version != "0.36.0" or typed.adapter_version != adapter
            or typed.template_version != "sha256:" + template
            or typed.model_resource_id != "sha256:" + qualified["transformer"]
            or tuple(typed.resources) != tuple("sha256:" + qualified[r] for r in ("text_encoder", "vae"))):
        raise ValueError("Request versions or resources differ from the exact protected Wan recipe.")
    facts = {"contract": runtime.LOADER_CONTRACT, "revision": runtime.LOADER_REVISION,
             "models": models, "source_hashes": runtime.LOADER_SOURCE_HASHES}
    config_bytes = runtime._json(extra_paths) + b"\n"
    bootstrap = runtime._bootstrap_bytes(Path(config.source_root), Path(config.workspace_root) / "extra_model_paths.yaml",
        hashlib.sha256(config_bytes).hexdigest(), protected={**facts, "binding_digest": hashlib.sha256(runtime._json(facts)).hexdigest()})
    binding = {"loader_contract": runtime.LOADER_CONTRACT, "loader_revision": runtime.LOADER_REVISION,
        "loader_source_hashes": deepcopy(runtime.LOADER_SOURCE_HASHES), "bootstrap_sha256": hashlib.sha256(bootstrap).hexdigest(),
        "repository_sources": {path: hashlib.sha256(raw).hexdigest() for path, raw in source.items()},
        "pack_manifest_sha256": pack.fingerprint, "python_sha256": python_sha,
        "runtime_fingerprint": _hash(runtime_selection["runtime_fingerprint"]), "adapter_version": adapter,
        "template_sha256": template, "resource_ids": {role: "sha256:" + sha for role, sha in qualified.items()},
        "request_sha256": fingerprint(typed.to_dict()), "task": typed.task}
    plan = {"schema_id": PLAN_SCHEMA, "kind": "inert_preparation", "authority": dict(AUTHORITY),
        "input_evidence": "Unverified supplied metadata; file availability, freshness and authenticity remain unknown.",
        "inputs": {"selection": deepcopy(selection), "runtime_selection": deepcopy(runtime_selection), "request": typed.to_dict()},
        "binding": binding, "required_evidence": list(EVIDENCE), "future_protocol": list(PROTOCOL),
        "unresolved_gates": ["Complete native dependency closure", "Redistribution attribution", "Protected I2V and T2V execution",
            "Machine-specific peak calibration", "Consolidated user workflow and output-quality acceptance"]}
    result = {**plan, "plan_sha256": fingerprint(plan)}
    if len(canonical(result)) + 1 > MAX_INPUT:
        raise ValueError("The complete qualification plan exceeds its artifact bound.")
    return result


def check_report(plan, report):
    """Compatibility is a metadata join, never execution or authenticity proof."""
    if not isinstance(plan, dict) or plan.get("schema_id") != PLAN_SCHEMA or not isinstance(plan.get("inputs"), dict):
        raise ValueError("Use an intact protected-video qualification plan.")
    inputs = plan["inputs"]
    rebuilt = build_plan(inputs["selection"], inputs["runtime_selection"], inputs["request"])
    if plan != rebuilt:
        raise ValueError("The plan or repository contracts changed; prepare a new plan.")
    reasons = []
    if not isinstance(report, dict) or set(report) != {"schema_id", "plan_sha256", "binding", "outcome", "evidence"}:
        reasons.append("Historical, partial or claim-bearing report schema is not compatible.")
    else:
        if report["schema_id"] != REPORT_SCHEMA or report["plan_sha256"] != plan["plan_sha256"] or report["binding"] != plan["binding"]:
            reasons.append("Report provenance differs from the exact plan, source, bootstrap, recipe, resources or request.")
        if report["outcome"] != "reported_complete":
            reasons.append("Cancelled, failed or uncertain outcomes cannot supply a complete report.")
        evidence = report["evidence"]
        if not isinstance(evidence, dict) or set(evidence) != set(EVIDENCE):
            reasons.append("One or more required evidence records are missing or unexpected.")
        else:
            for key, row in evidence.items():
                try:
                    if not isinstance(row, dict) or set(row) != {"sha256", "byte_length"} or type(row["byte_length"]) is not int or not 0 < row["byte_length"] <= MAX_INPUT:
                        raise ValueError()
                    _hash(row["sha256"])
                except (TypeError, ValueError):
                    reasons.append("Evidence needs a bounded retained digest and size: " + key)
    return {"status": "incompatible" if reasons else "compatible_metadata_only", **AUTHORITY,
        "reasons": reasons, "notice": "Supplied evidence contents and authenticity were not inspected. No execution, runtime, offline or redistribution qualification is established."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command")
    planning = sub.add_parser("plan", help="Build an inert plan from explicit JSON metadata")
    input_help = {"selection": "Canonical selected-pack manifest JSON; payload paths are never opened",
        "runtime": "Metadata JSON: schema_id, config, source_prefix, python_sha256, model_manifest, runtime_fingerprint",
        "request": "Canonical versioned VideoGenerationRequest JSON for one synthetic I2V or T2V check"}
    for name in ("selection", "runtime", "request"):
        planning.add_argument("--" + name, required=True, type=Path, help=input_help[name])
    checking = sub.add_parser("check", help="Check report metadata compatibility only")
    for name in ("plan", "report"):
        checking.add_argument("--" + name, required=True, type=Path)
    for command in (planning, checking):
        command.add_argument("--output", type=Path, help="Create a new local JSON artifact; never overwrite")
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        if args.command == "plan":
            result = build_plan(read_json(args.selection), read_json(args.runtime), read_json(args.request))
        else:
            result = check_report(read_json(args.plan), read_json(args.report))
        raw = canonical(result) + b"\n"
        if args.output:
            # An explicit artifact path is the only permitted write. No parent
            # creation, replacement, installed-file or profile updates.
            if args.output.suffix.casefold() != ".json":
                raise ValueError("Choose a new JSON artifact output.")
            if os.path.lexists(args.output):
                raise ValueError("Output already exists or aliases an input; choose a new artifact path.")
            for parent in args.output.absolute().parents:
                state = parent.lstat()
                if stat.S_ISLNK(state.st_mode) or getattr(state, "st_file_attributes", 0) & 0x400:
                    raise ValueError("Redirected output parent is not supported.")
            with args.output.open("xb") as stream:
                stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            if _read(args.output) != raw:
                raise ValueError("Qualification artifact failed readback; retain it for review.")
        else:
            print(raw.decode("utf-8"), end="")
        return 1 if result.get("status") == "incompatible" else 0
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        print("Qualification metadata held: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
