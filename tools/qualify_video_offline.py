"""One-off, bounded offline qualification of the previously reviewed Wan runtime.

Only the exact three resource bindings and owned source/runtime in the retained
synthetic qualification receipt are in scope. This module does not discover user
models or inspect a library. Its temporary firewall rule applies only to the
copied test interpreter and is removed when the owned runtime stops.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from pathlib import PurePosixPath
import re
import shutil
import socket
import subprocess
import sys
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.video_dependency_pack_selection import SOURCE_CODE_TREES, SOURCE_TOP_LEVEL
from core.video_dependency_pack_selection import PRIVATE_DIRS, GENERATED_DIRS, SOURCE_SUFFIXES
from core.video_dependency_pack_selection import RUNTIME_DOCS_SUFFIXES, RUNTIME_TEMPLATE_MEDIA_SUFFIXES
from core.video_dependency_pack_selection import _safe_path
from core.comfy_video_runtime import RuntimeConfig, RuntimeModel, preview_runtime
from core.video_dependency_pack_selection import build_runtime_pack_selection
from core.video_dependency_pack import MANIFEST_NAME, MAX_MANIFEST_BYTES, VideoDependencyPackService
from core.comfy_video_runtime import (
    get_held_runtime_recovery, runtime_process_environment, start_runtime, stop_runtime,
)
from core.comfy_video_adapter import NativeComfyVideoAdapter
from core.video_generation import Rational, VideoGenerationRequest
from core.video_generation_execution import VideoExecutionService
from core.video_decoder import verify_video_output


DEFAULT_RECEIPT = ROOT / ".tmp/generate-section/wan-live-20260917-120155/runtime/runtime.receipt.json"
OUTPUT_ROOT = ROOT / ".tmp/generation-offline-20260917"
EXPECTED_SOURCE = Path("D:/SwarmUI/dlbackend/comfy/ComfyUI")
EXPECTED_RUNTIME = Path("D:/SwarmUI/dlbackend/comfy/python_embeded")
EXPECTED_MODELS = {
    "transformer": ("wan2.2_ti2v_5B_fp16.safetensors", "456f901338bd9eadbded3828b819109a9b68e8a525ca5cf8d0049a69fcfeca1e"),
    "text_encoder": ("umt5_xxl_fp8_e4m3fn_scaled.safetensors", "c3355d30191f1f066b26d93fba017ae9809dce6c627dda5f6a66eaa651204f68"),
    "vae": ("wan2.2_vae.safetensors", "e40321bd36b9709991dae2530eb4ac303dd168276980d3e9bc4b6e2b75fed156"),
}
EXPECTED_MODEL_PATHS = {
    "transformer": Path("D:/Models/Video/Wan2.2/Main Models/wan2.2_ti2v_5B_fp16.safetensors"),
    "text_encoder": Path("D:/Models/Video/Wan2.2/Text Encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
    "vae": Path("D:/Models/Video/Wan2.2/VAEs/wan2.2_vae.safetensors"),
}
EXPECTED_PUBLISHED_MANIFEST_SHA256 = "755a6b91927066222f8b2c69c6ad17a45da53e487ddf3b60122b415b7d55a5ad"
FIRST_GUARD_SHA256 = "180aea76535b41f33e1d1b7d1a0b9c5ba64b0b50bb4cd9c7448a2b3ea2fa4d66"
MISSING_SOURCE_TREES = ("comfy_api", "comfy_execution", "comfy_config", "middleware")
MISSING_SOURCE_FILES = ("protocol.py", "node_helpers.py", "hook_breaker_ac10a0.py")
EXCLUDED = frozenset({".git", ".venv", ".pytest_cache", "__pycache__", ".cache", "cache", "caches",
    "input", "output", "temp", "tmp", "user", "users", "backups", "logs", "private", "secrets",
    "credentials", "local_only", "local only", "local-only", "downloads"})
ROOT_EXCLUDED = EXCLUDED | {"custom_nodes", "data", "database", "models", "training"}
NETWORK_GUARD = '''"""Qualification-only Python network guard: loopback endpoints exclusively."""
import socket
import sys
import os
import subprocess

_ALLOWED = {"127.0.0.1", "::1", "localhost"}
_original_getaddrinfo = socket.getaddrinfo
_original_connect = socket.socket.connect
_original_connect_ex = socket.socket.connect_ex
_original_bind = socket.socket.bind

def _check_address(address):
    if not isinstance(address, tuple) or not address:
        raise PermissionError("Offline qualification permits TCP loopback only")
    host = str(address[0]).strip("[]").casefold()
    if host not in _ALLOWED:
        raise PermissionError("Offline qualification permits TCP loopback only")

def _getaddrinfo(host, *args, **kwargs):
    if host is None or str(host).strip("[]").casefold() not in _ALLOWED:
        raise PermissionError("Offline qualification blocks non-loopback DNS")
    return _original_getaddrinfo(host, *args, **kwargs)

def _connect(self, address):
    _check_address(address)
    return _original_connect(self, address)

def _connect_ex(self, address):
    _check_address(address)
    return _original_connect_ex(self, address)

def _bind(self, address):
    _check_address(address)
    return _original_bind(self, address)

def _audit(event, args):
    if event in {"socket.connect", "socket.bind"}:
        _check_address(args[1])
    if event in {"subprocess.Popen", "os.system", "os.startfile", "os.spawn"}:
        raise PermissionError("Offline qualification blocks child processes")

def _deny_child(*args, **kwargs):
    raise PermissionError("Offline qualification blocks child processes")

socket.getaddrinfo = _getaddrinfo
socket.socket.connect = _connect
socket.socket.connect_ex = _connect_ex
socket.socket.bind = _bind
for _name in ("system", "startfile", "spawnv", "spawnve", "spawnl", "spawnle",
              "spawnvp", "spawnvpe", "execv", "execve", "execvp", "execvpe"):
    if hasattr(os, _name):
        setattr(os, _name, _deny_child)
try:
    import _winapi
    _winapi.CreateProcess = _deny_child
except ImportError:
    pass
sys.addaudithook(_audit)
'''


def read_exact_receipt(path: Path) -> dict:
    """Use only the prior synthetic receipt, with fixed roots and model hashes."""
    if path.resolve() != DEFAULT_RECEIPT.resolve():
        raise ValueError("Only the retained synthetic Wan qualification receipt is admitted.")
    raw = path.read_bytes()
    if len(raw) > 128 * 1024:
        raise ValueError("The retained synthetic runtime receipt is too large.")
    receipt = json.loads(raw)
    command = receipt.get("command")
    models = receipt.get("models")
    if not isinstance(command, list) or not isinstance(models, dict) or set(models) != set(EXPECTED_MODELS):
        raise ValueError("The retained runtime command or model bindings changed.")
    executable = Path(command[0])
    source = Path(command[2]).parent
    if executable != EXPECTED_RUNTIME / "python.exe" or source != EXPECTED_SOURCE:
        raise ValueError("The retained runtime source or interpreter changed.")
    for role, (name, digest) in EXPECTED_MODELS.items():
        row = models[role]
        if (row.get("file_name") != name or row.get("sha256") != digest
                or Path(row.get("path", "")) != EXPECTED_MODEL_PATHS[role]):
            raise ValueError(f"The exact {role} binding changed.")
    return receipt


def measure_allowed_tree(root: Path, subtrees: tuple[str, ...]) -> tuple[int, int, int]:
    """Measure ordinary files, pruning protected/user trees before traversal."""
    files = bytes_total = excluded = 0
    for subtree in subtrees:
        start = root / subtree
        if not start.is_dir() or start.is_symlink():
            continue
        _safe_path(start, directory=True)
        for base, dirs, names in os.walk(start, followlinks=False):
            kept = []
            for name in dirs:
                child = Path(base) / name
                if name.casefold() in EXCLUDED or name.startswith("."):
                    excluded += 1
                else:
                    _safe_path(child, directory=True)
                    kept.append(name)
            dirs[:] = kept
            for name in names:
                file = Path(base) / name
                if name.casefold() in EXCLUDED or file.is_symlink():
                    excluded += 1
                elif file.is_file():
                    _safe_path(file, directory=False)
                    files += 1
                    bytes_total += file.stat().st_size
    return files, bytes_total, excluded


def planned_inventory(receipt: dict, *, free_bytes: int | None = None) -> dict:
    """Return an aggregate upper-bound copy budget without opening model bytes."""
    command, models = receipt["command"], receipt["models"]
    source, runtime = Path(command[2]).parent, Path(command[0]).parent
    if not source.is_dir() or not runtime.is_dir():
        raise FileNotFoundError("The previously qualified source or Python runtime is unavailable.")
    source_files, source_bytes, source_excluded = measure_allowed_tree(source, tuple(SOURCE_CODE_TREES))
    for name in SOURCE_TOP_LEVEL:
        path = source / name
        if path.is_file() and not path.is_symlink() and path.name.casefold() not in ROOT_EXCLUDED:
            _safe_path(path, directory=False)
            source_files += 1
            source_bytes += path.stat().st_size
    runtime_files, runtime_bytes, runtime_excluded = measure_allowed_tree(runtime, ("Lib", "DLLs"))
    for path in runtime.iterdir():
        if path.is_file() and not path.is_symlink() and path.name.casefold() not in ROOT_EXCLUDED:
            _safe_path(path, directory=False)
            runtime_files += 1
            runtime_bytes += path.stat().st_size
    model_sizes = {}
    for role, row in models.items():
        path = Path(row["path"])
        if not path.is_file() or path.is_symlink() or path.stat().st_size != row["size"]:
            raise ValueError(f"The exact {role} resource is unavailable or changed size.")
        model_sizes[role] = row["size"]
    available = shutil.disk_usage(OUTPUT_ROOT.parent).free if free_bytes is None else free_bytes
    upper_copy = source_bytes + runtime_bytes + sum(model_sizes.values())
    reserve = 4 * 1024**3
    return {"source_root": str(source), "python_runtime_root": str(runtime),
            "selected_models": {role: {"path": models[role]["path"], "bytes": size}
                                for role, size in sorted(model_sizes.items())},
            "source_files_upper_bound": source_files, "source_bytes_upper_bound": source_bytes,
            "runtime_files_upper_bound": runtime_files, "runtime_bytes_upper_bound": runtime_bytes,
            "excluded_subtrees_or_files": source_excluded + runtime_excluded,
            "copy_upper_bound_bytes": upper_copy, "free_bytes": available,
            "reserve_bytes": reserve, "space_sufficient_for_one_copy": available >= upper_copy + reserve,
            "output_root": str(OUTPUT_ROOT),
            "limitation": "Size-only inventory; full hashes, license evidence, dependency closure and independent execution remain unverified."}


def exact_runtime_config(receipt: dict, workspace: Path) -> RuntimeConfig:
    command, models = receipt["command"], receipt["models"]
    return RuntimeConfig(
        source_root=Path(command[2]).parent,
        python_executable=Path(command[0]),
        python_runtime_root=Path(command[0]).parent,
        transformer=RuntimeModel("transformer", models["transformer"]["path"], models["transformer"]["sha256"]),
        text_encoder=RuntimeModel("text_encoder", models["text_encoder"]["path"], models["text_encoder"]["sha256"]),
        vae=RuntimeModel("vae", models["vae"]["path"], models["vae"]["sha256"]),
        workspace_root=workspace,
        port=8827,
        required_free_bytes=4 * 1024**3,
    )


def selected_pack_plan(receipt: dict, *, version: int = 1) -> tuple[object, object, dict]:
    """Hash current explicit dependencies and preview the official no-clobber pack."""
    source_preview = preview_runtime(exact_runtime_config(receipt, OUTPUT_ROOT.parent / "offline_source_preview"),
                                     protected_roots=(ROOT / "data/Local Only",))
    selection = build_runtime_pack_selection(source_preview)
    service = VideoDependencyPackService()
    if not OUTPUT_ROOT.exists():
        OUTPUT_ROOT.mkdir(parents=False, exist_ok=False)
    if version not in {1, 2}:
        raise ValueError("Only the reviewed first or corrected second pack is supported.")
    plan = service.preview(selection, OUTPUT_ROOT / ("pack-v2" if version == 2 else "pack"))
    inventory = {"selected_file_count": len(selection.files),
                 "selected_bytes": sum(row.byte_length for row in selection.files),
                 "selected_manifest_sha256": selection.fingerprint,
                 "destination": str(plan.destination),
                 "required_bytes": plan.required_bytes,
                 "free_bytes": plan.free_bytes,
                 "attribution_gates": list(selection.attribution_gates),
                 "runtime_closure_supplied": selection.runtime_closure_supplied,
                 "independently_offline_qualified": False}
    return service, plan, inventory


def write_report(name: str, payload: dict, *, replace_existing: bool = False) -> None:
    """Retain task-owned aggregate evidence without prompts or media bytes."""
    path = OUTPUT_ROOT / name
    with path.open("w" if replace_existing else "x", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")


def publish_pack(receipt: dict, *, version: int = 1) -> dict:
    budget = planned_inventory(receipt)
    if not budget["space_sufficient_for_one_copy"]:
        raise ValueError("The reviewed one-copy budget plus reserve is unavailable.")
    started = monotonic()
    service, plan, inventory = selected_pack_plan(receipt, version=version)
    result = service.publish(plan, destination_confirmed=True)
    report = {**inventory, "status": result.status, "message": result.message,
              "selection_and_publication_seconds": round(monotonic() - started, 1)}
    if result.status == "published":
        report["pack_manifest_sha256"] = result.manifest_sha256
        report["pack_verified_by_service"] = True
        report["license_inventory"] = inventory_pack_licenses(plan.destination, plan.selection,
                                                                 report_name="license-inventory-v2.json" if version == 2 else "license-inventory.json")
    write_report("pack-v2-report.json" if version == 2 else "pack-report.json", report)
    return report


def inventory_pack_licenses(pack: Path, selection, *, replace_existing: bool = False,
                            report_name: str = "license-inventory.json") -> dict:
    """Inventory selected package declarations; never assert license clearance."""
    rows = {item.relative_path: item for item in selection.files}
    packages = []
    for relative, item in sorted(rows.items()):
        if not (relative.startswith("runtime/Lib/site-packages/")
                and relative.casefold().endswith(".dist-info/metadata")):
            continue
        path = pack.joinpath(*PurePosixPath(relative).parts)
        if item.byte_length > 2 * 1024**2:
            packages.append({"distribution": PurePosixPath(relative).parent.name,
                             "metadata_sha256": item.sha256,
                             "license_declaration": "metadata_too_large"})
            continue
        fields = {}
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if not line.strip():
                    break
                if line[:1].isspace() or ":" not in line:
                    continue
                key, value = line.split(":", 1)
                if key in {"Name", "Version", "License", "License-Expression"}:
                    fields.setdefault(key, value.strip()[:256])
        prefix = str(PurePosixPath(relative).parent) + "/"
        notice_files = {name: rows[name].sha256 for name in rows
                        if name.startswith(prefix) and PurePosixPath(name).name.casefold().startswith(
                            ("license", "copying", "notice"))}
        packages.append({"distribution": fields.get("Name") or PurePosixPath(relative).parent.name,
                         "version": fields.get("Version", "unknown"),
                         "metadata_sha256": item.sha256,
                         "license_declaration": fields.get("License-Expression") or fields.get("License") or "NOASSERTION",
                         "notice_sha256": notice_files})
    result = {"package_count_with_metadata": len(packages),
              "packages_without_license_declaration": sum(
                  row["license_declaration"] == "NOASSERTION" for row in packages),
              "selected_source_license_files": {name: item.sha256 for name, item in rows.items()
                                                if name.casefold() in {"source/license", "source/license.txt"}},
              "model_license_id": {item.role: item.license_id for item in selection.files
                                   if item.role.startswith("model:")},
              "native_binary_count": sum(PurePosixPath(item.relative_path).suffix.casefold() in
                                         {".dll", ".pyd", ".exe"} for item in selection.files),
              "packages": packages,
              "conclusion": "Installed package declarations and selected notice hashes are an inventory, not redistribution clearance or dependency-closure proof."}
    write_report(report_name, result, replace_existing=replace_existing)
    return {key: value for key, value in result.items() if key != "packages"}


def clone_verified_pack(pack: Path, execution: Path) -> dict:
    """Copy each manifest-listed pack byte into an independent execution tree."""
    service = VideoDependencyPackService()
    verified = service.verify(pack)
    if not verified.selected_files_verified or execution.exists():
        raise ValueError("The exact verified pack is unavailable or execution tree already exists.")
    if pack == OUTPUT_ROOT / "pack":
        inventory_pack_licenses(pack, SimpleNamespace(files=tuple(
            SimpleNamespace(relative_path=row["path"], sha256=row["sha256"],
                            byte_length=row["byte_length"], role=row["role"],
                            license_id=row["license_id"])
            for row in verified.manifest["files"])), replace_existing=True)
    required = verified.byte_length + 4 * 1024**3
    if shutil.disk_usage(OUTPUT_ROOT).free < required:
        raise ValueError("An independent second copy plus runtime reserve does not fit.")
    execution.mkdir(exist_ok=False)
    count = copied_bytes = 0
    started = monotonic()
    for row in verified.manifest["files"]:
        relative = PurePosixPath(row["path"])
        source = pack.joinpath(*relative.parts)
        target = execution.joinpath(*relative.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        size = 0
        with source.open("rb") as reader, target.open("xb") as writer:
            for chunk in iter(lambda: reader.read(1024 * 1024), b""):
                digest.update(chunk)
                writer.write(chunk)
                size += len(chunk)
        if digest.hexdigest() != row["sha256"] or size != row["byte_length"]:
            raise ValueError("Isolated runtime copy differs from the published exact pack.")
        count += 1
        copied_bytes += size
        if count % 5000 == 0:
            print(f"Copied and hashed {count}/{verified.file_count} files", flush=True)
    if count != verified.file_count or copied_bytes != verified.byte_length:
        raise ValueError("Isolated copy count or byte total differs from the pack.")
    return {"pack_manifest_sha256": verified.manifest_sha256, "files_copied_and_hashed": count,
            "bytes_copied_and_hashed": copied_bytes,
            "copy_seconds": round(monotonic() - started, 1),
            "pack_unresolved_gates": list(verified.unresolved_gates)}


def reverify_existing_copy(pack: Path, execution: Path) -> dict:
    """Retain the successful copy, rehashing every selected byte before retry."""
    from core.video_dependency_pack import MANIFEST_NAME, MAX_MANIFEST_BYTES
    if pack != OUTPUT_ROOT / "pack" or execution != OUTPUT_ROOT / "execution":
        raise ValueError("Retry is restricted to this task's published pack and copy.")
    raw = (pack / MANIFEST_NAME).read_bytes()
    if len(raw) > MAX_MANIFEST_BYTES or hashlib.sha256(raw).hexdigest() != EXPECTED_PUBLISHED_MANIFEST_SHA256:
        raise ValueError("The published exact pack manifest changed before retry.")
    manifest = json.loads(raw)
    count = size = 0
    for row in manifest["files"]:
        path = execution.joinpath(*PurePosixPath(row["path"]).parts)
        if not path.is_file() or path.is_symlink():
            raise ValueError("A selected isolated runtime file disappeared or redirected.")
        before = path.stat()
        digest = hashlib.sha256()
        read = 0
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
                read += len(chunk)
        after = path.stat()
        if ((before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns)
                or digest.hexdigest() != row["sha256"] or read != row["byte_length"]):
            raise ValueError("A selected isolated runtime file changed before retry.")
        count += 1
        size += read
    if count != 31_540 or size != 25_193_871_009:
        raise ValueError("Isolated retry selection size changed.")
    return {"pack_manifest_sha256": EXPECTED_PUBLISHED_MANIFEST_SHA256,
            "files_reverified": count, "bytes_reverified": size}


def verify_v2_execution_copy(pack: Path, execution: Path) -> dict:
    """Rehash each corrected manifest byte in both official pack and prior isolated copy."""
    if pack != OUTPUT_ROOT / "pack-v2" or execution != OUTPUT_ROOT / "execution":
        raise ValueError("Corrected copy verification is restricted to this task's roots.")
    manifest_raw = (pack / MANIFEST_NAME).read_bytes()
    if len(manifest_raw) > MAX_MANIFEST_BYTES:
        raise ValueError("Corrected pack manifest exceeds its review bound.")
    manifest_paths = (PurePosixPath(row["path"]).parts for row in json.loads(manifest_raw)["files"])
    if any(any(part.casefold() in {"local only", "local-only", "local_only", "private",
                                   "secrets", "credentials"} for part in parts)
           for parts in manifest_paths):
        raise ValueError("Corrected pack manifest contains a prohibited private path.")
    verified = VideoDependencyPackService().verify(pack)
    if not verified.selected_files_verified or verified.manifest_sha256 != json.loads(
            (OUTPUT_ROOT / "pack-v2-report.json").read_text(encoding="utf-8"))["pack_manifest_sha256"]:
        raise ValueError("The corrected official pack is not verified against its publication receipt.")
    _safe_path(execution, directory=True)
    expected = set()
    count = size = 0
    for row in verified.manifest["files"]:
        relative = PurePosixPath(row["path"])
        target = execution.joinpath(*relative.parts)
        _safe_path(target, directory=False)
        before = target.stat()
        digest = hashlib.sha256()
        read = 0
        with target.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
                read += len(chunk)
        after = target.stat()
        if (read != row["byte_length"] or digest.hexdigest() != row["sha256"]
                or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns)):
            raise ValueError("An exact corrected execution-copy byte differs from the official pack.")
        expected.add(relative.as_posix())
        count += 1
        size += read
        if count % 5000 == 0:
            print(f"Reverified corrected isolated byte {count}/{verified.file_count}", flush=True)
    if count != verified.file_count or size != verified.byte_length:
        raise ValueError("The corrected isolated copy count or bytes differ from the pack.")
    guards = {"runtime/Lib/site-packages/sitecustomize.py",
              "qualification-guard/sitecustomize.py"}
    extras = 0
    for base, dirs, names in os.walk(execution, followlinks=False):
        for name in dirs:
            _safe_path(Path(base) / name, directory=True)
        for name in names:
            path = Path(base) / name
            relative = path.relative_to(execution).as_posix()
            if relative in expected:
                continue
            _safe_path(path, directory=False)
            if relative in guards:
                if path.read_text(encoding="utf-8") != NETWORK_GUARD:
                    raise ValueError("An exact task-owned network guard changed.")
            elif "__pycache__" in path.parts and path.suffix.casefold() == ".pyc":
                extras += 1  # Generated by prior isolated startup; source .py is manifest verified.
            else:
                raise ValueError("The corrected execution copy contains an unreviewed extra file.")
    if not all((execution / path).is_file() for path in guards):
        raise ValueError("The copied interpreter or coordinator guard is missing.")
    report = {"pack_manifest_sha256": verified.manifest_sha256,
              "pack_verified_by_service": True, "selected_files_reverified": count,
              "selected_bytes_reverified": size,
              "task_owned_guard_files": len(guards), "generated_bytecode_files": extras,
              "selected_bytes_identical_to_corrected_official_pack": True}
    write_report("execution-v2-reverification.json", report)
    return report


def copy_audited_source_delta(execution: Path) -> dict:
    """Add only exact installed code roots missed by the first selector."""
    if execution != OUTPUT_ROOT / "execution" or not execution.is_dir():
        raise ValueError("Source correction is restricted to this task's isolated copy.")
    _safe_path(execution, directory=True)
    selected = [EXPECTED_SOURCE / name for name in MISSING_SOURCE_FILES]
    for tree in MISSING_SOURCE_TREES:
        start = EXPECTED_SOURCE / tree
        if not start.is_dir() or start.is_symlink():
            raise ValueError("An audited installed source package is missing or redirected.")
        _safe_path(start, directory=True)
        for base, dirs, names in os.walk(start, followlinks=False):
            kept = []
            for name in dirs:
                child = Path(base) / name
                public_input = tree == "comfy_api" and Path(base) == start and name == "input"
                if (name.casefold() in GENERATED_DIRS
                        or (name.casefold() in PRIVATE_DIRS and not public_input)
                        or name.startswith(".")):
                    continue
                _safe_path(child, directory=True)
                kept.append(name)
            dirs[:] = kept
            for name in names:
                path = Path(base) / name
                if (name.startswith(".") or name.casefold() in PRIVATE_DIRS
                        or path.suffix.casefold() not in SOURCE_SUFFIXES or path.is_symlink()):
                    continue
                selected.append(path)
    records = []
    for source in sorted(selected, key=lambda path: path.relative_to(EXPECTED_SOURCE).as_posix()):
        relative = source.relative_to(EXPECTED_SOURCE)
        if not source.is_file() or source.is_symlink() or source.stat().st_size > 8 * 1024**2:
            raise ValueError("An audited source file is missing, redirected, or unbounded.")
        _safe_path(source, directory=False)
        target = execution / "source" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        _safe_path(target.parent, directory=True)
        if target.is_symlink():
            raise ValueError("The isolated source correction target is redirected.")
        before = source.stat()
        raw = source.read_bytes()
        after = source.stat()
        if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)):
            raise ValueError("An audited installed source file changed while reading.")
        if target.exists():
            if target.read_bytes() != raw:
                raise ValueError("An existing isolated source correction differs.")
        else:
            with target.open("xb") as handle:
                handle.write(raw)
        if target.read_bytes() != raw:
            raise ValueError("The isolated source correction failed read-back verification.")
        records.append({"path": "source/" + relative.as_posix(),
                        "sha256": hashlib.sha256(raw).hexdigest(), "byte_length": len(raw)})
    report = {"source_revision_scope": "exact installed ComfyUI source code roots",
              "roots": list(MISSING_SOURCE_TREES), "top_level_files": list(MISSING_SOURCE_FILES),
              "file_count": len(records), "byte_length": sum(row["byte_length"] for row in records),
              "files": records}
    write_report("source-correction.json", report)
    return {key: value for key, value in report.items() if key != "files"}


def verify_source_delta(execution: Path) -> dict:
    path = OUTPUT_ROOT / "source-correction.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("file_count") != 53 or report.get("byte_length") != 415_027:
        raise ValueError("The audited source correction report changed.")
    for row in report["files"]:
        target = execution.joinpath(*PurePosixPath(row["path"]).parts)
        if not target.is_file() or target.is_symlink():
            raise ValueError("An audited corrected source file is missing or redirected.")
        _safe_path(target, directory=False)
        raw = target.read_bytes()
        if len(raw) != row["byte_length"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("An audited corrected source file changed.")
    return {key: value for key, value in report.items() if key != "files"}


def copy_exact_ca_bundle(execution: Path) -> dict:
    """Add only the installed certifi public CA bundle used during import."""
    if execution != OUTPUT_ROOT / "execution" or not execution.is_dir():
        raise ValueError("CA correction is restricted to this task's isolated copy.")
    _safe_path(execution, directory=True)
    relative = Path("Lib/site-packages/certifi/cacert.pem")
    source = EXPECTED_RUNTIME / relative
    target = execution / "runtime" / relative
    if not source.is_file() or source.is_symlink() or source.stat().st_size != 287_634:
        raise ValueError("The exact installed public CA bundle is unavailable or changed size.")
    _safe_path(source, directory=False)
    raw = source.read_bytes()
    if len(raw) != 287_634 or target.exists() or target.is_symlink():
        raise ValueError("The public CA bundle copy would overwrite or has changed.")
    target.parent.mkdir(parents=True, exist_ok=True)
    _safe_path(target.parent, directory=True)
    with target.open("xb") as handle:
        handle.write(raw)
    if target.read_bytes() != raw:
        raise ValueError("The isolated CA bundle failed read-back verification.")
    report = {"path": "runtime/" + relative.as_posix(), "byte_length": len(raw),
              "sha256": hashlib.sha256(raw).hexdigest(),
              "purpose": "Installed certifi public CA bundle imported by requests; no generic PEM admission"}
    write_report("runtime-correction.json", report)
    return report


def copy_stock_route_and_migration_delta(execution: Path) -> dict:
    """Add audited Comfy migrations and public stock route assets to the test copy."""
    if execution != OUTPUT_ROOT / "execution" or not execution.is_dir():
        raise ValueError("Stock runtime correction is restricted to this task's copy.")
    source_paths = [EXPECTED_SOURCE / "alembic.ini"]
    migration = EXPECTED_SOURCE / "alembic_db"
    if not migration.is_dir() or migration.is_symlink():
        raise ValueError("Installed migration source is unavailable or redirected.")
    _safe_path(migration, directory=True)
    for base, dirs, names in os.walk(migration, followlinks=False):
        kept = []
        for name in dirs:
            if name.casefold() in GENERATED_DIRS | PRIVATE_DIRS or name.startswith("."):
                continue
            _safe_path(Path(base) / name, directory=True)
            kept.append(name)
        dirs[:] = kept
        for name in names:
            path = Path(base) / name
            if (name.startswith(".") or name.casefold() in PRIVATE_DIRS or path.is_symlink()
                    or path.suffix.casefold() not in {".py", ".mako", ".md"}):
                continue
            source_paths.append(path)
    runtime_paths = []
    packages = EXPECTED_RUNTIME / "Lib/site-packages"
    route_roots = [(packages / "comfyui_embedded_docs/docs", RUNTIME_DOCS_SUFFIXES, 12_000, 50 * 1024**2)]
    media_roots = sorted(path for path in packages.glob("comfyui_workflow_templates_media_*")
                         if path.is_dir() and not path.name.endswith(".dist-info"))
    if len(media_roots) != 5:
        raise ValueError("Installed stock template media package set changed.")
    route_roots.extend((root, RUNTIME_TEMPLATE_MEDIA_SUFFIXES, 1000, 125 * 1024**2)
                       for root in media_roots)
    route_roots.append((packages / "comfyui_frontend_package/static",
                        frozenset({".eot", ".ttf", ".webm"}), 8, 2 * 1024**2))
    for root, suffixes, count_bound, byte_bound in route_roots:
        if not root.is_dir() or root.is_symlink():
            raise ValueError("A pinned installed stock route root is unavailable or redirected.")
        _safe_path(root, directory=True)
        paths = []
        for base, dirs, names in os.walk(root, followlinks=False):
            kept = []
            for name in dirs:
                if name.casefold() in GENERATED_DIRS | PRIVATE_DIRS or name.startswith("."):
                    continue
                _safe_path(Path(base) / name, directory=True)
                kept.append(name)
            dirs[:] = kept
            for name in names:
                path = Path(base) / name
                if (name.startswith(".") or name.casefold() in PRIVATE_DIRS or path.is_symlink()
                        or path.suffix.casefold() not in suffixes):
                    continue
                paths.append(path)
                if len(paths) > count_bound:
                    raise ValueError("An installed stock route asset count exceeds its bound.")
        if sum(path.stat().st_size for path in paths) > byte_bound:
            raise ValueError("Installed stock route assets exceed their byte bound.")
        runtime_paths.extend(paths)
    if len(source_paths) > 20 or sum(path.stat().st_size for path in source_paths) > 200_000:
        raise ValueError("Installed migration source exceeds its reviewed bound.")
    records = []
    for origin, root, role in ((path, EXPECTED_SOURCE, "source") for path in source_paths):
        records.append((origin, execution / role / origin.relative_to(root), role))
    for origin in runtime_paths:
        records.append((origin, execution / "runtime" / origin.relative_to(EXPECTED_RUNTIME), "runtime"))
    total = 0
    for origin, target, _ in sorted(records, key=lambda row: str(row[1])):
        if not origin.is_file() or origin.is_symlink() or origin.stat().st_size > 8 * 1024**2:
            raise ValueError("An audited stock runtime asset is missing, redirected, or unbounded.")
        _safe_path(origin, directory=False)
        before = origin.stat()
        raw = origin.read_bytes()
        after = origin.stat()
        if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)):
            raise ValueError("An installed stock runtime asset changed while reading.")
        target.parent.mkdir(parents=True, exist_ok=True)
        _safe_path(target.parent, directory=True)
        if target.is_symlink():
            raise ValueError("A stock runtime correction target is redirected.")
        if target.exists():
            if target.read_bytes() != raw:
                raise ValueError("An existing stock runtime correction differs.")
        else:
            with target.open("xb") as handle:
                handle.write(raw)
        if target.read_bytes() != raw:
            raise ValueError("A stock runtime correction failed read-back verification.")
        total += len(raw)
    report = {"migration_source_files": len(source_paths), "stock_route_files": len(runtime_paths),
              "selected_file_count": len(records), "selected_bytes": total,
              "scope": "installed Comfy migrations, embedded docs, template media, and remaining frontend assets"}
    write_report("stock-route-migration-correction.json", report)
    return report


def isolated_config(receipt: dict, execution: Path, workspace: Path, port: int) -> RuntimeConfig:
    models = receipt["models"]
    return RuntimeConfig(
        source_root=execution / "source", python_executable=execution / "runtime/python.exe",
        python_runtime_root=execution / "runtime",
        transformer=RuntimeModel("transformer", execution / "models/transformer" / models["transformer"]["file_name"],
                                 models["transformer"]["sha256"]),
        text_encoder=RuntimeModel("text_encoder", execution / "models/text_encoder" / models["text_encoder"]["file_name"],
                                  models["text_encoder"]["sha256"]),
        vae=RuntimeModel("vae", execution / "models/vae" / models["vae"]["file_name"],
                         models["vae"]["sha256"]),
        workspace_root=workspace, port=port, required_free_bytes=4 * 1024**3)


def probe_corrected_source(receipt: dict, *, stage: int = 1) -> dict:
    execution = OUTPUT_ROOT / "execution"
    delta = verify_source_delta(execution) if stage >= 2 else copy_audited_source_delta(execution)
    runtime_delta = (json.loads((OUTPUT_ROOT / "runtime-correction.json").read_text(encoding="utf-8"))
                     if stage >= 3 else copy_exact_ca_bundle(execution) if stage == 2 else None)
    stock_delta = copy_stock_route_and_migration_delta(execution) if stage == 3 else None
    config = isolated_config(receipt, execution,
        OUTPUT_ROOT / f"runtime-workspace-probe{stage}", 8828 + stage)
    preview = preview_runtime(config, protected_roots=(ROOT / "data/Local Only",))
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    runtime = None
    firewall_rule = None
    result = {"source_correction": delta, "runtime_correction": runtime_delta,
              "stock_route_migration_correction": stock_delta,
              "runtime_preview_sha256": preview.fingerprint,
              "state": "runtime_not_started", "gpu_job_submitted": False}
    try:
        firewall_rule = install_test_firewall_rule(execution / "runtime/python.exe")
        result["test_only_firewall_rule"] = firewall_rule
        runtime = start_runtime(preview, confirmed=True)
        result["owned_runtime_pid"] = runtime.pid
        result["state"] = "runtime_started"
        guard_qualifier_process(execution)
        adapter = NativeComfyVideoAdapter(runtime)
        deadline = monotonic() + 180
        while True:
            if runtime.process.poll() is not None:
                raise ValueError("The corrected isolated Comfy runtime exited before readiness.")
            try:
                adapter.transport.system_stats()
                break
            except Exception:
                if monotonic() >= deadline:
                    raise TimeoutError("The corrected isolated runtime did not become loopback ready.")
                sleep(1)
        result["loopback_ready_under_firewall_rule"] = True
        request = VideoGenerationRequest(
            task="t2v", model_resource_id="sha256:" + receipt["models"]["transformer"]["sha256"],
            positive_prompt="A simple blue cube rotates slowly against a plain gray background.",
            negative_prompt="", goal="", motion="", camera="", width=512, height=288,
            frame_count=9, fps=Rational(24, 1), seed=173,
            expected_output_bytes=32 * 1024**2, storage_budget_bytes=1024**3)
        adapter.prepare(adapter.bind_request_versions(request))
        result["state"] = "graph_prepared_no_submission"
    except Exception as exc:
        result["state"] = "probe_error"
        result["error_type"] = type(exc).__name__
        result["error_sha256"] = hashlib.sha256(str(exc).encode()).hexdigest()
    finally:
        try:
            held = runtime if runtime is not None else get_held_runtime_recovery(preview)
            if held is not None:
                stop_runtime(held, confirmed=True)
                result["owned_runtime_stopped"] = True
        except Exception as exc:
            result["runtime_stop_error_type"] = type(exc).__name__
        try:
            if firewall_rule is not None:
                remove_test_firewall_rule(firewall_rule)
                result["test_only_firewall_rule_removed"] = True
        except Exception as exc:
            result["firewall_cleanup_error_type"] = type(exc).__name__
        write_report("source-probe2-report.json" if stage == 2 else
                     "source-probe3-report.json" if stage == 3 else "source-probe-report.json", result)
    return result


def install_network_guard(execution: Path) -> dict:
    """Fail Python socket/DNS attempts outside loopback in the cloned interpreter."""
    guard = execution / "runtime/Lib/site-packages/sitecustomize.py"
    with guard.open("x", encoding="utf-8") as handle:
        handle.write(NETWORK_GUARD)
    worker_guard = execution / "qualification-guard"
    worker_guard.mkdir(exist_ok=False)
    (worker_guard / "sitecustomize.py").write_text(NETWORK_GUARD, encoding="utf-8")
    return probe_network_guard(execution)


def refresh_network_guard(execution: Path) -> dict:
    """Fix only the two owned guard files from the stopped first attempt."""
    paths = (execution / "runtime/Lib/site-packages/sitecustomize.py",
             execution / "qualification-guard/sitecustomize.py")
    for path in paths:
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != FIRST_GUARD_SHA256:
            raise ValueError("The first-attempt guard file changed before the bounded retry.")
    for path in paths:
        path.write_text(NETWORK_GUARD, encoding="utf-8")
    return probe_network_guard(execution)


def probe_network_guard(execution: Path) -> dict:
    guard = execution / "runtime/Lib/site-packages/sitecustomize.py"
    executable = execution / "runtime/python.exe"
    script = ("import asyncio,socket,sys,subprocess; assert 'sitecustomize' in sys.modules; "
              "\ntry: socket.create_connection(('1.1.1.1',443),timeout=0.1)"
              "\nexcept PermissionError: pass"
              "\nelse: raise AssertionError('external socket admitted')"
              "\ntry: socket.getaddrinfo('example.invalid',443)"
              "\nexcept PermissionError: pass"
              "\nelse: raise AssertionError('external DNS admitted')")
    env = runtime_process_environment(execution / "probe-workspace")
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    checked = subprocess.run([str(executable), "-B", "-c", script],
                             cwd=execution / "source", env=env,
                             capture_output=True, text=True, timeout=30,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if checked.returncode != 0:
        raise ValueError(f"Cloned interpreter network guard probe failed: {checked.stderr[-1000:]}")
    return {"sitecustomize_sha256": hashlib.sha256(guard.read_bytes()).hexdigest(),
            "sitecustomize_loaded": True, "external_socket_blocked": True,
            "external_dns_blocked": True,
            "scope": "Python socket/DNS and child-launch operations in the isolated interpreter; native-code bypass not excluded"}


def probe_copied_import_paths(execution: Path) -> dict:
    """Check copied interpreter path resolution without disclosing raw paths."""
    if execution != OUTPUT_ROOT / "execution":
        raise ValueError("Import-path probe is restricted to the copied runtime.")
    _safe_path(execution / "runtime/python.exe", directory=False)
    _safe_path(execution / "source", directory=True)
    env = runtime_process_environment(OUTPUT_ROOT / "runtime-workspace-v2")
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    code = "import json,sys;print(json.dumps({'executable':sys.executable,'paths':sys.path}))"
    completed = subprocess.run([str(execution / "runtime/python.exe"), "-B", "-c", code],
                               cwd=execution / "source", env=env, capture_output=True,
                               text=True, timeout=30,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if completed.returncode != 0:
        raise ValueError("The copied interpreter import-path probe failed.")
    payload = json.loads(completed.stdout)
    root = os.path.normcase(str(execution.resolve()))
    paths = [Path(path).resolve() for path in payload["paths"] if path]
    external = [path for path in paths if os.path.commonpath((root, os.path.normcase(str(path)))) != root]
    original = [path for path in paths if str(path).casefold().startswith(
        (str(EXPECTED_SOURCE).casefold(), str(EXPECTED_RUNTIME).casefold()))]
    report = {"entry_count": len(paths), "external_path_count": len(external),
              "original_installed_path_count": len(original),
              "copied_interpreter": Path(payload["executable"]).resolve() ==
                                    (execution / "runtime/python.exe").resolve(),
              "copied_sitepackages_present": (execution / "runtime/Lib/site-packages").resolve() in paths,
              "all_import_paths_within_task_copy": not external}
    write_report("copied-import-path-probe.json", report)
    return report


def guard_qualifier_process(execution: Path) -> None:
    """Block network in the coordinator; native decoder runs in this process."""
    os.environ["PYTHONPATH"] = str(execution / "qualification-guard")
    original_getaddrinfo = socket.getaddrinfo
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    original_bind = socket.socket.bind

    def check_address(address):
        if not isinstance(address, tuple) or not address or str(address[0]).strip("[]").casefold() not in {
                "127.0.0.1", "::1", "localhost"}:
            raise PermissionError("Offline qualifier permits loopback only")

    def getaddrinfo(host, *args, **kwargs):
        if host is None or str(host).strip("[]").casefold() not in {"127.0.0.1", "::1", "localhost"}:
            raise PermissionError("Offline qualifier blocks external DNS")
        return original_getaddrinfo(host, *args, **kwargs)

    def connect(self, address):
        check_address(address)
        return original_connect(self, address)

    def connect_ex(self, address):
        check_address(address)
        return original_connect_ex(self, address)

    def bind(self, address):
        check_address(address)
        return original_bind(self, address)

    socket.getaddrinfo = getaddrinfo
    socket.socket.connect = connect
    socket.socket.connect_ex = connect_ex
    socket.socket.bind = bind

    def audit(event, args):
        if event in {"socket.connect", "socket.bind"}:
            check_address(args[1])

    sys.addaudithook(audit)
    for action in (lambda: socket.create_connection(("1.1.1.1", 443), timeout=0.1),
                   lambda: socket.getaddrinfo("example.invalid", 443)):
        try:
            action()
        except PermissionError:
            continue
        raise ValueError("Offline qualification coordinator admitted external networking.")


def _powershell(command: str) -> str:
    result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
                            capture_output=True, text=True, timeout=45,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode != 0:
        raise ValueError(f"Test-only firewall operation failed: {result.stderr[-1000:]}")
    return result.stdout.strip()


def install_test_firewall_rule(executable: Path) -> str:
    """Block outbound networking for only the copied executable, never profiles."""
    if executable != OUTPUT_ROOT / "execution/runtime/python.exe" or not executable.is_file():
        raise ValueError("The scoped firewall rule needs the exact copied interpreter.")
    name = "CollectiGen-OfflineVideo-" + uuid4().hex
    program = str(executable).replace("'", "''")
    _powershell(f"New-NetFirewallRule -Name '{name}' -DisplayName '{name}' "
                f"-Direction Outbound -Action Block -Program '{program}' "
                "-Profile Any -Enabled True -ErrorAction Stop | Out-Null")
    try:
        raw = _powershell(f"$r=Get-NetFirewallRule -Name '{name}' -ErrorAction Stop; "
                          "$a=$r | Get-NetFirewallApplicationFilter; "
                          "[pscustomobject]@{Direction=[string]$r.Direction;Action=[string]$r.Action;"
                          "Enabled=[string]$r.Enabled;Program=[string]$a.Program}" " | ConvertTo-Json -Compress")
        found = json.loads(raw)
        if found != {"Direction": "Outbound", "Action": "Block", "Enabled": "True",
                     "Program": str(executable)}:
            raise ValueError("The test-only firewall rule differs from the reviewed scope.")
    except Exception:
        _powershell(f"Remove-NetFirewallRule -Name '{name}' -ErrorAction SilentlyContinue")
        raise
    return name


def remove_test_firewall_rule(name: str) -> None:
    if not isinstance(name, str) or re.fullmatch(r"CollectiGen-OfflineVideo-[0-9a-f]{32}", name) is None:
        raise ValueError("Refusing to remove a firewall rule outside this test's identity.")
    _powershell(f"Remove-NetFirewallRule -Name '{name}' -ErrorAction Stop")
    check = _powershell(f"$r=Get-NetFirewallRule -Name '{name}' -ErrorAction SilentlyContinue; "
                        "if ($r) { throw 'Owned firewall rule remains' } else { 'absent' }")
    if check != "absent":
        raise ValueError("The test-only firewall rule remains after cleanup.")


class _Job:
    cancel_requested = False

    def update(self, **_kwargs):
        pass


class _SynchronousJobs:
    def __init__(self):
        self.result = None
        self.error = None

    def submit(self, _title, work, **_kwargs):
        job = _Job()
        try:
            self.result = work(job)
        except Exception as exc:
            self.error = exc
        return job


def execute_isolated_pack(receipt: dict, *, retry: bool = False, version: int = 1) -> dict:
    if version not in {1, 2} or (version == 2 and retry):
        raise ValueError("Only the reviewed first-pack retry or corrected second pack is supported.")
    pack = OUTPUT_ROOT / ("pack-v2" if version == 2 else "pack")
    execution = OUTPUT_ROOT / "execution"
    copied = (verify_v2_execution_copy(pack, execution) if version == 2 else
              reverify_existing_copy(pack, execution) if retry else clone_verified_pack(pack, execution))
    guard = (probe_network_guard(execution) if version == 2 else
             refresh_network_guard(execution) if retry else install_network_guard(execution))
    models = receipt["models"]
    config = RuntimeConfig(
        source_root=execution / "source", python_executable=execution / "runtime/python.exe",
        python_runtime_root=execution / "runtime",
        transformer=RuntimeModel("transformer", execution / "models/transformer" / models["transformer"]["file_name"],
                                 models["transformer"]["sha256"]),
        text_encoder=RuntimeModel("text_encoder", execution / "models/text_encoder" / models["text_encoder"]["file_name"],
                                  models["text_encoder"]["sha256"]),
        vae=RuntimeModel("vae", execution / "models/vae" / models["vae"]["file_name"],
                         models["vae"]["sha256"]),
        workspace_root=OUTPUT_ROOT / ("runtime-workspace-v2" if version == 2 else
                                      "runtime-workspace-retry1" if retry else "runtime-workspace"),
        port=8832 if version == 2 else 8828 if retry else 8827,
        required_free_bytes=4 * 1024**3)
    preview = preview_runtime(config, protected_roots=(ROOT / "data/Local Only",))
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    runtime = None
    firewall_rule = None
    result = {**copied, "network_guard": guard, "runtime_preview_sha256": preview.fingerprint,
              "synthetic_request": {"task": "t2v", "width": 512, "height": 288,
                                    "frames": 9, "fps": 24},
              "state": "runtime_not_started"}
    started = monotonic()
    try:
        firewall_rule = install_test_firewall_rule(execution / "runtime/python.exe")
        result["test_only_firewall_rule"] = firewall_rule
        result["firewall_scope"] = "Outbound block for only the copied Python executable; all profiles remain unchanged"
        runtime = start_runtime(preview, confirmed=True)
        result["state"] = "runtime_started"
        result["owned_runtime_pid"] = runtime.pid
        guard_qualifier_process(execution)
        result["coordinator_python_network_guard_active"] = True
        adapter = NativeComfyVideoAdapter(runtime)
        ready_deadline = monotonic() + 180
        while True:
            if runtime.process.poll() is not None:
                raise ValueError("The isolated Comfy runtime exited before loopback readiness.")
            try:
                adapter.transport.system_stats()
                break
            except Exception:
                if monotonic() >= ready_deadline:
                    raise TimeoutError("The isolated Comfy runtime did not become loopback ready.")
                sleep(1)
        result["loopback_ready_under_firewall_rule"] = True
        request = VideoGenerationRequest(
            task="t2v", model_resource_id="sha256:" + models["transformer"]["sha256"],
            positive_prompt="A simple blue cube rotates slowly against a plain gray background.",
            negative_prompt="", goal="", motion="", camera="", width=512, height=288,
            frame_count=9, fps=Rational(24, 1), seed=173,
            expected_output_bytes=32 * 1024**2,
            storage_budget_bytes=1024**3)
        bound = adapter.bind_request_versions(request)
        prepared = adapter.prepare(bound)
        jobs = _SynchronousJobs()
        job_root = OUTPUT_ROOT / ("jobs-v2" if version == 2 else "jobs")
        service = VideoExecutionService(job_root, jobs,
            verify_output=lambda path, expected: verify_video_output(
                path, expected, allowed_root=job_root, av_module=__import__("av")), timeout=1800)
        service.submit(adapter, prepared, confirmed=True)
        if jobs.error is not None:
            raise jobs.error
        outcome = jobs.result
        if not isinstance(outcome, dict):
            raise ValueError("Synthetic video execution returned no retained outcome.")
        result["state"] = outcome["state"]
        result["job_id"] = outcome["job_id"]
        if outcome["state"] == "verified":
            media = outcome["outputs"][0]
            decoder = media["decoder_evidence"]
            result["output"] = {"sha256": media["sha256"], "byte_length": media["byte_length"],
                                "fully_decoded_frames": decoder.get("frames_fully_decoded"),
                                "codec": decoder.get("codec"),
                                "container": decoder.get("container")}
        else:
            result["failure_class"] = outcome.get("failure_class")
    except Exception as exc:
        result["state"] = "execution_error"
        result["error_type"] = type(exc).__name__
        result["error_sha256"] = hashlib.sha256(str(exc).encode("utf-8", errors="replace")).hexdigest()
    finally:
        try:
            held = runtime if runtime is not None else get_held_runtime_recovery(preview)
            if held is not None:
                stop_runtime(held, confirmed=True)
                result["owned_runtime_stopped"] = True
        except Exception as exc:
            result["runtime_stop_error_type"] = type(exc).__name__
            result["runtime_stop_error_sha256"] = hashlib.sha256(str(exc).encode()).hexdigest()
        try:
            if firewall_rule is not None:
                remove_test_firewall_rule(firewall_rule)
                result["test_only_firewall_rule_removed"] = True
        except Exception as exc:
            result["firewall_cleanup_error_type"] = type(exc).__name__
            result["firewall_cleanup_error_sha256"] = hashlib.sha256(str(exc).encode()).hexdigest()
        result["execution_seconds"] = round(monotonic() - started, 1)
        write_report("qualification-report-v2.json" if version == 2 else
                     "qualification-report-retry1.json" if retry else "qualification-report.json", result)
    return result


def qualification_succeeded(result: dict) -> bool:
    return (result.get("state") == "verified"
            and result.get("owned_runtime_stopped") is True
            and result.get("test_only_firewall_rule_removed") is True
            and result.get("loopback_ready_under_firewall_rule") is True
            and result.get("network_guard", {}).get("external_socket_blocked") is True
            and result.get("network_guard", {}).get("external_dns_blocked") is True
            and result.get("output", {}).get("fully_decoded_frames") == 9)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "select", "publish", "publish-v2", "execute", "retry", "execute-v2", "probe", "probe2", "probe3", "path-probe"))
    args = parser.parse_args()
    receipt = read_exact_receipt(DEFAULT_RECEIPT)
    if args.action == "plan":
        print(json.dumps(planned_inventory(receipt), indent=2))
    elif args.action == "select":
        _, _, inventory = selected_pack_plan(receipt)
        print(json.dumps(inventory, indent=2))
    elif args.action in {"publish", "publish-v2"}:
        published = publish_pack(receipt, version=2 if args.action == "publish-v2" else 1)
        print(json.dumps(published, indent=2))
        return 0 if published["status"] == "published" else 1
    elif args.action in {"execute", "retry", "execute-v2"}:
        outcome = (execute_isolated_pack(receipt, version=2) if args.action == "execute-v2" else
                   execute_isolated_pack(receipt, retry=args.action == "retry"))
        print(json.dumps(outcome, indent=2))
        return 0 if qualification_succeeded(outcome) else 1
    elif args.action in {"probe", "probe2", "probe3"}:
        outcome = probe_corrected_source(receipt, stage={"probe": 1, "probe2": 2, "probe3": 3}[args.action])
        print(json.dumps(outcome, indent=2))
        return 0 if (outcome.get("state") == "graph_prepared_no_submission"
                     and outcome.get("owned_runtime_stopped") is True
                     and outcome.get("test_only_firewall_rule_removed") is True) else 1
    elif args.action == "path-probe":
        outcome = probe_copied_import_paths(OUTPUT_ROOT / "execution")
        print(json.dumps(outcome, indent=2))
        return 0 if (outcome["all_import_paths_within_task_copy"]
                     and outcome["original_installed_path_count"] == 0
                     and outcome["copied_interpreter"]
                     and outcome["copied_sitepackages_present"]) else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
