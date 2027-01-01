"""Compare one explicitly chosen PNG with a saved request's recorded input image.

The comparison reads only the frozen request's recorded image identities and the
bounded bytes of the one file the user chose. It never opens the receipt, writes
the draft or receipt, contacts a generator, looks anything up on the network, or
claims that the saved request can be replayed. A byte match is identity evidence
for one input image, not execution readiness.
"""
from __future__ import annotations

import re
from typing import Any

_IMAGE_INPUT_KINDS = ("init_image", "control_image", "reference_image", "mask")
_KIND_LABELS = {
    "init_image": "init image",
    "control_image": "control image",
    "reference_image": "reference image",
    "mask": "mask image",
}
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


def _flat_hash(value) -> str:
    text = str(value or "").strip().casefold()
    text = text.removeprefix("sha256:")
    return text if _SHA256.fullmatch(text) else ""


def _field(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


def _stages(request):
    stages = _field(request, "stages", ())
    return stages if isinstance(stages, (list, tuple)) else ()


def _inputs(stage):
    inputs = _field(stage, "inputs", ())
    return inputs if isinstance(inputs, (list, tuple)) else ()


def recorded_image_references(request) -> tuple[dict[str, str], ...]:
    """Return the request's recorded input image identities in saved order.

    The canonical field is ``stages[*].inputs[*].reference``. The same digest is
    also written to ``inputs[*].extras["sha256"]`` by the image-guided path, so
    it is used only when the reference field is absent or malformed.
    """
    found: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for stage in _stages(request):
        for item in _inputs(stage):
            kind = str(_field(item, "kind", "") or "").strip()
            if kind not in _IMAGE_INPUT_KINDS:
                continue
            digest = _flat_hash(_field(item, "reference", ""))
            if not digest:
                extras = _field(item, "extras", {})
                digest = _flat_hash(extras.get("sha256") if hasattr(extras, "get") else "")
            if not digest:
                continue
            key = (kind, digest)
            if key in seen:
                continue
            seen.add(key)
            found.append({"kind": kind, "label": _KIND_LABELS[kind], "sha256": digest})
    return tuple(found)


def _result(status: str, reason: str, headline: str, detail: tuple[str, ...],
            **extra) -> dict[str, Any]:
    return {"status": status, "reason": reason, "headline": headline,
            "detail": tuple(detail), **extra}


def _describe(recorded: tuple[dict[str, str], ...]) -> str:
    parts = [f"{item['label']} sha256:{item['sha256']}" for item in recorded]
    return ", ".join(parts)


def compare_reference(path, recorded: Any, *, reader=None) -> dict[str, Any]:
    """Compare one chosen PNG against already-extracted recorded references.

    ``reader`` is the stock bounded PNG reader; tests may substitute an
    equivalent callable. Nothing outside this function's local values changes.
    """
    recorded = tuple(recorded or ())
    if not recorded:
        return _result(
            "cannot_compare", "missing_identity",
            "This saved request records no input image identity.",
            ("Nothing was compared. The request's saved plan has no recorded "
             "init, control, or reference image identity to check against, and "
             "the Request tab's current draft is not used as a substitute.",
             "Next step: open the saved request in Generate and attach the "
             "image again to record its identity, or keep this result as "
             "recorded history. The saved request and its receipt are unchanged."),
            recorded=recorded, selected_sha256="")

    from .generation_reference_inputs import read_reference

    read = reader or read_reference
    error = "The chosen file could not be read."
    try:
        selected = read(path)
        digest = _flat_hash((selected or {}).get("sha256") if hasattr(selected, "get") else "")
        if not digest:
            raise ValueError("The selected image did not yield a SHA-256 identity.")
    except ValueError as exc:
        error = str(exc) or error
        digest = ""
    except (OSError, TypeError, RuntimeError):
        digest = ""
    if not digest:
        return _result(
            "cannot_compare", "unreadable_selected",
            "The selected file could not be read as a bounded PNG.",
            (f"Reading the chosen file failed: {error}",
             "Only the file you chose was read, with the stock reference reader "
             "(one regular, unredirected PNG of at most 4 MiB). No other file was "
             "opened and nothing was changed."),
            recorded=recorded, selected_sha256="")

    matched = [item for item in recorded if item["sha256"] == digest]
    if matched:
        kinds = ", ".join(dict.fromkeys(item["label"] for item in matched))
        detail = [
            f"The selected PNG's SHA-256 matches the recorded {kinds} identity "
            f"(sha256:{digest}).",
            "Only the file you deliberately chose was read, and only its bounded "
            "bytes were compared. The saved request and receipt were not read "
            "again for this check, opened, or changed.",
            "This is a reference comparison for one input image. It is not proof "
            "that the model is available or that the request can be replayed to "
            "the same result.",
        ]
        if len(recorded) > 1:
            detail.insert(1, f"That identity is one of {len(recorded)} input images "
                             "recorded for this request.")
        return _result("match", "matched", "The selected PNG matches a recorded input image.",
                       tuple(detail), recorded=recorded, selected_sha256=digest)

    return _result(
        "differ", "mismatched",
        "The selected PNG differs from every input image recorded in this request.",
        (f"Selected bytes: sha256:{digest}.",
         f"Recorded: {_describe(recorded)}.",
         "Only the file you deliberately chose was read, and only its bounded "
         "bytes were compared. The saved request and receipt were not opened or "
         "changed, and no generator was contacted.",
         "This is a byte comparison of input images only. It does not establish "
         "whether the request can be replayed or whether a model is available."),
        recorded=recorded, selected_sha256=digest)


def compare_selected_reference(request, path, *, reader=None) -> dict[str, Any]:
    """Convenience wrapper: extract the request's identities, then compare."""
    return compare_reference(path, recorded_image_references(request), reader=reader)
