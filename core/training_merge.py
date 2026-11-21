"""Disconnected, small-tensor merge algebra; no model loader or file writer.

Family/format admission must precede any future use on model weights. These
binary64 matrix kernels do not establish model precision, Anima/Krea 2
compatibility or quality. They intentionally need no optional tensor runtime.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Callable

from .training_merge_policy import MAX_ELEMENTS, OPERATIONS

Matrix = tuple[tuple[float, ...], ...]


@dataclass(frozen=True)
class MergeCapability:
    family: str
    operation: str
    status: str
    reason: str


def capability(family: str, operation: str) -> MergeCapability:
    """Fail closed: research candidates never authorize real-file execution."""
    if operation not in OPERATIONS:
        raise ValueError("Choose checkpoint blending, LoRA combination or LoRA baking.")
    if family not in {"anima", "krea2"}:
        return MergeCapability(family, operation, "unsupported", "No reviewed family adapter.")
    return MergeCapability(
        family, operation, "unqualified",
        "Family/format mapping, precision, resource and saved-output qualification are pending.",
    )


class MergeCancelled(RuntimeError):
    """A component operation stopped without returning a partial result."""


@dataclass(frozen=True)
class LoRATerm:
    """One linear target: delta = strength * alpha/rank * (up @ down).

    Missing alpha, transpose rules, rsLoRA, DoRA and convolution layouts must
    be resolved or rejected by a future explicit format adapter.
    """
    down: Matrix
    up: Matrix
    alpha: float
    strength: float = 1.0


def _matrix(value):
    if (type(value) is not tuple or not value or len(value) > MAX_ELEMENTS
            or any(type(row) is not tuple for row in value)
            or not value[0] or len(value) * len(value[0]) > MAX_ELEMENTS
            or any(len(row) != len(value[0]) for row in value)):
        raise ValueError("Use a finite, nonempty, bounded rectangular matrix of tuples.")
    return tuple(tuple(_scalar(item) for item in row) for row in value)


def _scalar(value):
    if isinstance(value, (bool, str, bytes)):
        raise ValueError("Use a finite numeric coefficient.")
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError("Use a finite numeric coefficient.") from exc
    if not isfinite(result):
        raise ValueError("Use a finite numeric coefficient.")
    return result


def _poll(cancel):
    if cancel is not None and cancel():
        raise MergeCancelled("Merge cancelled; no result was published.")


def _result(value):
    if any(not isfinite(item) for row in value for item in row):
        raise ValueError("Merge overflowed; no result was published.")
    return value


def _terms(terms):
    terms = tuple(terms)
    if not 1 <= len(terms) <= 4:
        raise ValueError("Use one to four LoRA terms in this component proof.")
    shape = None
    rank = 0
    checked = []
    for term in terms:
        down, up = _matrix(term.down), _matrix(term.up)
        if len(down) != len(up[0]):
            raise ValueError("LoRA up/down ranks differ.")
        target = (len(up), len(down[0]))
        if shape is not None and shape != target:
            raise ValueError("LoRA target shapes differ.")
        shape = target
        rank += len(down)
        scale = _scalar(_scalar(term.strength) * (_scalar(term.alpha) / len(down)))
        checked.append((down, up, scale))
    if max(shape[0] * shape[1], rank * shape[0], rank * shape[1]) > MAX_ELEMENTS:
        raise ValueError("Merged target or concatenated rank exceeds the component bound.")
    return checked, shape, rank


def blend_checkpoints(left, right, fraction, *, cancel: Callable | None = None):
    """Convex blend for one already-admitted matching tensor; never edits inputs."""
    _poll(cancel)
    left, right = _matrix(left), _matrix(right)
    fraction = _scalar(fraction)
    if (len(left), len(left[0])) != (len(right), len(right[0])) or not 0 <= fraction <= 1:
        raise ValueError("Use matching tensors and a blend fraction from zero to one.")
    result = _result(tuple(tuple((1 - fraction) * a + fraction * b
                                for a, b in zip(lrow, rrow)) for lrow, rrow in zip(left, right)))
    _poll(cancel)
    return result


def combine_loras(terms, *, cancel: Callable | None = None):
    """Concatenate exact weighted deltas without SVD/rank compression.

    Output alpha equals output rank, so the output scale is one. Precision
    rounding still applies; exact means algebraic equivalence, not byte equality.
    """
    _poll(cancel)
    checked, shape, rank = _terms(terms)
    down_rows = []
    up_rows = [[] for _ in range(shape[0])]
    for down, up, scale in checked:
        _poll(cancel)
        down_rows.extend(down)
        for output, row in zip(up_rows, up):
            output.extend(item * scale for item in row)
    result = LoRATerm(tuple(down_rows), _result(tuple(tuple(row) for row in up_rows)), float(rank))
    _poll(cancel)
    return result


def bake_loras(base, terms, *, cancel: Callable | None = None):
    """Bake into a new tiny binary64 matrix; no file IO or source mutation."""
    _poll(cancel)
    base = _matrix(base)
    checked, shape, _rank = _terms(terms)
    if (len(base), len(base[0])) != shape:
        raise ValueError("Base and LoRA target shapes differ.")
    result = base
    for down, up, scale in checked:
        _poll(cancel)
        result = _result(tuple(tuple(result[i][j] + scale * sum(
            up[i][k] * down[k][j] for k in range(len(down)))
            for j in range(shape[1])) for i in range(shape[0])))
    _poll(cancel)
    return result
