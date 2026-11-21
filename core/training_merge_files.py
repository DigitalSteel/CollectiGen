"""Explicit-file Merge inspection/preflight and bounded component publication.

No family runtime is qualified here. Only small ordinary linear Kohya-style
F32 adapters can be combined by the disconnected component entry point.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct

from .model_resource_registry import _json, _header, inspect_model_resource
from .training_source_io import _assert_unredirected
from .training_merge import LoRATerm, MAX_ELEMENTS, OPERATIONS, combine_loras
from .training_merge_inspection import (
    MAX_FILE_BYTES, MODULE_FAMILIES, MergeFile, MergeInputReview, _SHA, _cancel, _compare_inputs,
    inspect_merge_file, inspect_merge_inputs,
)

PROFILE = "collectigen.merge.component-kohya-linear-f32-v1"


@dataclass(frozen=True)
class MergePreflight:
    operation: str
    inputs: tuple[MergeFile, ...]
    strengths: tuple[float, ...]
    destination: Path
    issues: tuple[str, ...]
    output_ranks: tuple[tuple[str, int], ...]
    output_data_bytes: int
    disk_required_bytes: int
    disk_free_bytes: int | None
    fingerprint: str
    qualification: str = "component_only; production family qualification pending"
    output_precision: str = "F32"
    accumulation_precision: str = "binary64"
    ram_estimate_bytes: None = None
    vram_required_bytes: int = 0  # This bounded component uses CPU only.
    warnings: tuple[str, ...] = (
        "Family/base metadata is self-declared, not architecture or license proof.",
        "Tensor values and positive alpha are checked at execution, not metadata inspection.",
        "Rank grows by concatenation; output quality is unmeasured and RAM peak is unknown.",
    )

    @property
    def component_ready(self):
        return not self.issues


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf8")


def preflight_merge(paths, destination, *, operation="combine_loras", strengths=None,
                    progress=None, should_cancel=None):
    """Inspect exact selected files and return a deterministic review fingerprint.

    The destination is a NEW bundle directory containing model and provenance.
    This function creates nothing. Disk capacity is remeasured at execution.
    """
    if operation not in OPERATIONS:
        raise ValueError("Unknown merge operation.")
    paths = tuple(paths)
    if not 2 <= len(paths) <= 4:
        raise ValueError("Select two to four explicit adapter files.")
    strengths = tuple(1.0 for _ in paths) if strengths is None else tuple(strengths)
    if len(strengths) != len(paths) or any(type(x) not in (int, float) or not math.isfinite(x) for x in strengths):
        raise ValueError("Provide one finite numeric strength for every input.")
    inputs = tuple(inspect_merge_file(path, progress=progress, should_cancel=should_cancel) for path in paths)
    destination = Path(destination).absolute()
    _assert_unredirected(destination)
    issues, ranks, output_bytes = _compare_inputs(inputs, operation)
    if destination.exists():
        issues.append("The output folder already exists; choose a new output name. Existing data is never replaced.")
    free = None
    disk_required = MAX_FILE_BYTES * 3 + 1024 * 1024
    if not destination.parent.is_dir():
        issues.append("Choose an existing output parent folder.")
    else:
        try:
            free = shutil.disk_usage(destination.parent).free
        except OSError:
            issues.append("Free disk space is unavailable; output admission is held.")
        else:
            if free < disk_required:
                issues.append("Insufficient free disk space for bounded output and recovery evidence.")
    payload = {"profile": PROFILE, "operation": operation,
               "inputs": [(str(item.path), item.resource_id) for item in inputs],
               "strengths": strengths, "destination": str(destination), "precision": "F32"}
    fingerprint = hashlib.sha256(_canonical(payload)).hexdigest()
    _cancel(should_cancel)
    return MergePreflight(operation, inputs, strengths, destination, tuple(dict.fromkeys(issues)),
                          ranks, output_bytes, disk_required, free, fingerprint)


def _load_small(item):
    from .training_process import _read
    raw = _read(item.path, limit=MAX_FILE_BYTES)
    if "sha256:" + hashlib.sha256(raw).hexdigest() != item.resource_id:
        raise ValueError("An input changed after review; run preflight again.")
    length = int.from_bytes(raw[:8], "little")
    if raw[8:8 + length] != item.header:
        raise ValueError("An input header changed after review.")
    header = _json(item.header)
    payload = raw[8 + length:]
    tensors = {}
    for key, spec in header.items():
        if key == "__metadata__":
            continue
        start, end = spec["data_offsets"]
        values = tuple(value for (value,) in struct.iter_unpack("<f", payload[start:end]))
        if not all(math.isfinite(value) for value in values):
            raise ValueError("An input contains nonfinite weights or alpha; no output was admitted.")
        tensors[key] = values
    return header, tensors


def _encode(tensors, metadata):
    header = {"__metadata__": metadata}
    blocks = []
    cursor = 0
    for key in sorted(tensors):
        shape, values = tensors[key]
        try:
            block = b"".join(struct.pack("<f", value) for value in values)
        except (OverflowError, struct.error) as exc:
            raise ValueError("F32 output overflowed; no output was admitted.") from exc
        if any(not math.isfinite(value) for (value,) in struct.iter_unpack("<f", block)):
            raise ValueError("F32 output contains nonfinite weights.")
        header[key] = {"dtype": "F32", "shape": shape, "data_offsets": [cursor, cursor + len(block)]}
        cursor += len(block)
        blocks.append(block)
    encoded = _canonical(header)
    encoded += b" " * (-len(encoded) % 8)
    _header(encoded, cursor)
    result = struct.pack("<Q", len(encoded)) + encoded + b"".join(blocks)
    if len(result) > MAX_FILE_BYTES:
        raise ValueError("Output plus provenance exceeds the bounded file limit.")
    return result


def execute_component_merge(plan, *, reviewed_fingerprint, progress=None, should_cancel=None):
    """Small-file proof only; not production Anima/Krea 2 execution admission.

    A new bundle is reserved exclusively. On interrupted writes, retain the
    folder and receipts for exact recovery review; never delete unknown bytes.
    Only a readback-verified complete receipt permits returning a usable result.
    """
    from .training_process import _write_new
    if reviewed_fingerprint != plan.fingerprint:
        raise ValueError("Review the exact current preflight before execution.")
    fresh = preflight_merge([item.path for item in plan.inputs], plan.destination,
                            operation=plan.operation, strengths=plan.strengths,
                            progress=progress, should_cancel=should_cancel)
    if fresh.fingerprint != plan.fingerprint or not fresh.component_ready:
        raise ValueError("Merge preflight changed or is held: " + "; ".join(fresh.issues))
    loaded = [_load_small(item) for item in fresh.inputs]
    output = {}
    total = len(fresh.output_ranks)
    for index, (name, _rank) in enumerate(fresh.output_ranks):
        _cancel(should_cancel)
        terms = []
        for item, (_header_value, values), strength in zip(fresh.inputs, loaded, fresh.strengths):
            _name, rank, width, height = item.targets[index]
            down = values[name + ".lora_down.weight"]
            up = values[name + ".lora_up.weight"]
            alpha = values[name + ".alpha"][0]
            if alpha <= 0:
                raise ValueError("Explicit positive alpha is required; zero/default-alpha interpretation is not qualified.")
            terms.append(LoRATerm(tuple(tuple(down[i * width:(i + 1) * width]) for i in range(rank)),
                                  tuple(tuple(up[i * rank:(i + 1) * rank]) for i in range(height)), alpha, strength))
        combined = combine_loras(terms, cancel=lambda: _cancel(should_cancel))
        output[name + ".lora_down.weight"] = ([len(combined.down), len(combined.down[0])],
                                               tuple(value for row in combined.down for value in row))
        output[name + ".lora_up.weight"] = ([len(combined.up), len(combined.up[0])],
                                             tuple(value for row in combined.up for value in row))
        output[name + ".alpha"] = ([], (combined.alpha,))
        if progress:
            progress(index + 1, total, "Combining adapter targets; output is not yet saved")
    provenance = {"schema_version": 1, "profile": PROFILE, "fingerprint": fresh.fingerprint,
                  "qualification": fresh.qualification, "operation": fresh.operation,
                  "family_declaration": fresh.inputs[0].family,
                  "base_sha256_declaration": fresh.inputs[0].base_sha256,
                  "output_precision": "F32", "accumulation_precision": "binary64",
                  "inputs": [{"resource_id": item.resource_id, "strength": strength,
                              "metadata": _json(item.header).get("__metadata__", {})}
                             for item, strength in zip(fresh.inputs, fresh.strengths)]}
    metadata = {"ss_network_module": _json(fresh.inputs[0].header)["__metadata__"]["ss_network_module"],
                "ss_new_sd_model_hash": fresh.inputs[0].base_sha256,
                "collectigen_merge_profile": PROFILE, "collectigen_merge_qualification": fresh.qualification,
                "collectigen_merge_provenance": _canonical(provenance).decode("utf8")}
    raw = _encode(output, metadata)
    # Recheck exact inputs after computation and before reserving any output.
    for item in fresh.inputs:
        _cancel(should_cancel)
        _load_small(item)
    _cancel(should_cancel)
    _assert_unredirected(fresh.destination)
    os.mkdir(fresh.destination)  # Exclusive reservation; never mkdir(exist_ok=True).
    try:
        _write_new(fresh.destination / "prepared.json", _canonical(provenance))
        _cancel(should_cancel)
        if progress:
            progress(0, 1, "Saving new adapter and verifying output")
        _cancel(should_cancel)
        _write_new(fresh.destination / "merged.safetensors", raw)
        _cancel(should_cancel)
        inspection = inspect_model_resource(fresh.destination / "merged.safetensors", should_cancel=should_cancel)
        expected = "sha256:" + hashlib.sha256(raw).hexdigest()
        if inspection.resource_id != expected:
            raise ValueError("Output readback did not match the prepared bytes; retain recovery evidence.")
        _write_new(fresh.destination / "complete.json", _canonical({**provenance, "output_id": expected}))
    except BaseException as exc:
        # No deletion/overwrite: incomplete output stays outside result admission.
        # Interruption during this best-effort record remains 'uncertain'.
        try:
            _write_new(fresh.destination / "interrupted.json", _canonical({
                "fingerprint": fresh.fingerprint, "status": "interrupted",
                "error_type": type(exc).__name__, "usable_result": False}))
        except (OSError, RuntimeError):
            pass
        raise
    if progress:
        progress(1, 1, "New adapter saved and verified; production qualification remains pending")
    return fresh.destination / "merged.safetensors"


def review_component_output(folder):
    """Read-only recovery: changed/incomplete bundles never become valid results."""
    from .training_process import _read
    folder = Path(folder).absolute()
    _assert_unredirected(folder)
    if (folder / "interrupted.json").exists():
        return "interrupted; retain this folder and choose a new output name"
    try:
        raw = _read(folder / "complete.json", limit=MAX_FILE_BYTES)
        receipt = _json(raw)
        prepared = _read(folder / "prepared.json", limit=MAX_FILE_BYTES)
        expected = _json(prepared)
        if not isinstance(receipt, dict) or not isinstance(expected, dict):
            return "uncertain; recovery provenance has an invalid structure"
        if (receipt.get("schema_version") != 1 or receipt.get("profile") != PROFILE
                or not _SHA.fullmatch(str(receipt.get("fingerprint", "")))):
            return "uncertain; recovery provenance has an unsupported identity"
        if {key: value for key, value in receipt.items() if key != "output_id"} != expected:
            return "uncertain; completion and prepared provenance disagree"
        inspection = inspect_model_resource(folder / "merged.safetensors")
        if receipt.get("profile") != PROFILE or receipt.get("output_id") != inspection.resource_id:
            return "uncertain; output or provenance changed"
    except (OSError, RuntimeError, ValueError):
        return "uncertain; preserve incomplete output for recovery review"
    return "complete; component-only output verified"
