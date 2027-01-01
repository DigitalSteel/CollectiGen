"""Explain a saved request's model reference from local evidence only.

The review may read the bounded model-resource registry record that was saved
by explicit registration. It never hashes a model file, contacts a generator,
looks anything up on the network, or edits the saved request. A model name is
evidence, never an identity: only an exact SHA-256 that matches a registered
checkpoint record is reported as readiness. Even then this is a readiness
statement about recorded identity, not a claim that the same result can be
replayed exactly.
"""
from __future__ import annotations

import re
from typing import Any

_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_MAX_LABEL = 160


def _flat_hash(value) -> str:
    text = str(value or "").strip().casefold()
    text = text.removeprefix("sha256:")
    return text if _SHA256.fullmatch(text) else ""


def _clean_name(value) -> str:
    if not isinstance(value, str):
        return ""
    text = value.strip()
    if not text or len(text) > 1024 or any(ord(char) < 32 or ord(char) == 127 for char in text):
        return ""
    return text


def _plain_label(value) -> str:
    text = str(value or "").strip()
    if not text or len(text) > _MAX_LABEL:
        return ""
    if any(char in text for char in ("/", "\\", "\r", "\n", "\t")):
        return ""
    if any(ord(char) < 32 for char in text):
        return ""
    return text


def _registry_resources(registry, snapshot):
    """Read one bounded registry snapshot; never writes or re-inspects files."""
    if snapshot is not None:
        value = snapshot
    elif registry is None:
        return None
    else:
        try:
            value, _revision = registry.snapshot()
        except (OSError, ValueError, TypeError, RuntimeError, KeyError, AttributeError):
            return None
    if not isinstance(value, dict):
        return None
    records = value.get("resources")
    return records if isinstance(records, dict) else None


def _record_labels(record) -> tuple[str, ...]:
    labels = []
    user = record.get("user") if isinstance(record, dict) else None
    display = _plain_label(user.get("display_name")) if isinstance(user, dict) else ""
    if display:
        labels.append(display)
    locations = record.get("locations") if isinstance(record, dict) else None
    for location in locations if isinstance(locations, list) else ():
        path = location.get("path") if isinstance(location, dict) else None
        if isinstance(path, str) and path:
            name = re.split(r"[\\/]", path.rstrip("\\/"))[-1]
            label = _plain_label(name)
            if label:
                labels.append(label)
    return tuple(dict.fromkeys(labels))


def _checkpoint_roles(record) -> tuple[str, ...]:
    declarations = record.get("declarations") if isinstance(record, dict) else None
    roles = {str(item.get("role", "")).strip() for item in declarations or ()
             if isinstance(item, dict) and str(item.get("role", "")).strip()}
    return tuple(sorted(roles))


def _checkpoint_families(record) -> tuple[str, ...]:
    declarations = record.get("declarations") if isinstance(record, dict) else None
    families = {str(item.get("family", "")).strip() for item in declarations or ()
                if isinstance(item, dict) and str(item.get("role", "")).strip() == "checkpoint"
                and str(item.get("family", "")).strip()}
    return tuple(sorted(families))


def _result(status: str, headline: str, detail: tuple[str, ...], **extra) -> dict:
    return {"status": status, "headline": headline, "detail": tuple(detail), **extra}


def _saved_checkpoint_hashes(request) -> set[str]:
    found = set()
    for item in getattr(request, "resources", ()) or ():
        if getattr(item, "role", "") != "checkpoint":
            continue
        hashes = getattr(item, "hashes", {}) or {}
        digest = _flat_hash(hashes.get("sha256") if hasattr(hashes, "get") else "")
        if digest:
            found.add(digest)
    return found


def review_model_reference(request, *, registry=None, snapshot=None) -> dict:
    """Return a read-only readiness explanation for one saved request.

    ``request`` is the request from the opened receipt's saved plan. ``registry``
    is an optional local ``ModelResourceRegistry``; ``snapshot`` allows a caller
    to supply an already-read ``{"resources": {...}}`` value. Neither is written.
    """
    model = _clean_name(getattr(request, "model", ""))
    digest = _flat_hash(getattr(request, "model_hash", ""))
    checkpoint_hashes = _saved_checkpoint_hashes(request)
    if not digest and len(checkpoint_hashes) == 1:
        digest = next(iter(checkpoint_hashes))
    reference = model or (f"sha256:{digest}" if digest else "")
    extra: dict[str, Any] = {"model": model, "sha256": digest, "reference": reference}

    if digest and checkpoint_hashes and digest not in checkpoint_hashes:
        return _result(
            "ambiguous",
            "This saved request carries more than one checkpoint identity.",
            (
                "The request's own model hash and its checkpoint resources disagree, "
                "so this review cannot choose one checkpoint for it. Nothing was "
                "resolved and the saved request was left unchanged.",
                "Next step: reopen the request in Generate and select one exact "
                "checkpoint before preparing it again.",
            ),
            **extra)

    if not model and not digest:
        return _result(
            "missing",
            "This saved request records no model identity.",
            (
                "The receipt's saved plan has neither a model name nor a full "
                "SHA-256, so no checkpoint can be resolved from it. The Request tab "
                "is a separate draft and is not used here.",
                "Next step: in Models, register or choose the exact checkpoint, then "
                "prepare the request again to record its identity.",
            ),
            **extra)

    if digest:
        resources = _registry_resources(registry, snapshot)
        if resources is None:
            return _result(
                "unverified",
                "The model identity could not be checked against the local registry.",
                (
                    f"The saved request records sha256:{digest}, but this review "
                    "could not read the local model registry, so no readiness "
                    "evidence is available.",
                    "Next step: open Models, confirm the exact checkpoint is "
                    "registered, and prepare the request again. Nothing was "
                    "downloaded or looked up on the network.",
                ),
                **extra)
        record = resources.get(f"sha256:{digest}")
        if not isinstance(record, dict):
            return _result(
                "unavailable",
                "No registered local model matches this saved identity.",
                (
                    f"The saved request records sha256:{digest}, which is not in the "
                    "local model registry. Its bytes are unavailable to this review, "
                    "so the reference stays unresolved.",
                    "Next step: register the exact file in Models if you have it, or "
                    "keep the request as recorded history. Nothing was downloaded, "
                    "executed or looked up on the network.",
                ),
                **extra)
        roles = _checkpoint_roles(record)
        labels = _record_labels(record)
        label = labels[0] if labels else "an unlabeled registered resource"
        if "checkpoint" not in roles:
            return _result(
                "unverified",
                "This saved hash is registered, but not as a checkpoint.",
                (
                    f"sha256:{digest} is recorded for {label} with role(s): "
                    f"{', '.join(roles) or 'none recorded'}. A generation request "
                    "needs a checkpoint declaration before it can be prepared.",
                    "Next step: review that resource's role in Models, or select a "
                    "checkpoint for this request. Nothing was changed.",
                ),
                **extra)
        families = _checkpoint_families(record)
        locations = record.get("locations")
        count = len(locations) if isinstance(locations, list) else 0
        extra.update({"label": label, "families": families, "location_count": count})
        detail = [
            f"sha256:{digest} matches {label} in the local model registry"
            + (f" (family {', '.join(families)})." if families else "."),
            "This review read the registry record only. It did not re-read the model "
            "bytes, run the generator, or replay the request, so it is readiness "
            "evidence rather than proof of an exact reproduction.",
            "Preparing this request again re-checks the registered bytes before "
            "execution, and the saved receipt stays unchanged either way.",
        ]
        if count > 1:
            detail.insert(1, f"That checkpoint is registered at {count} local locations.")
        if model and _plain_label(model) and model.casefold() not in {item.casefold() for item in labels}:
            detail.insert(1, f"The saved name {_plain_label(model)!r} differs from the "
                             "registered label; this review used the exact hash, not the name.")
        return _result(
            "verified",
            "The saved checkpoint identity is on record.",
            tuple(detail),
            **extra)

    # A name without a hash: useful evidence, never an identity.
    resources = _registry_resources(registry, snapshot)
    if resources is None:
        return _result(
            "unverified",
            "The saved model name could not be checked against the local registry.",
            (
                f"The saved request names {_plain_label(model)!r} but records no full "
                "SHA-256, and this review could not read the local model registry.",
                "Next step: open Models, choose the exact checkpoint and copy its full "
                "SHA-256 into the request so the reference can be resolved.",
            ),
            **extra)
    wanted = model.casefold()
    tail = re.split(r"[\\/]", model.rstrip("\\/"))[-1].casefold()
    matches = []
    for resource_id, record in resources.items():
        if not isinstance(record, dict):
            continue
        labels = {item.casefold() for item in _record_labels(record)}
        if wanted in labels or tail in labels:
            matches.append((resource_id, record))
    if not matches:
        return _result(
            "unavailable",
            "The saved model name matches no registered local checkpoint.",
            (
                f"{_plain_label(model)!r} is not in the local model registry, so this "
                "review cannot resolve it to one file. A name alone is not an identity.",
                "Next step: register the exact file in Models, or open the saved "
                "request and select the checkpoint directly. Nothing was downloaded "
                "or looked up on the network.",
            ),
            **extra)
    if len(matches) == 1:
        resource_id, record = matches[0]
        label = (_record_labels(record) or (resource_id,))[0]
        hint = _flat_hash(resource_id.removeprefix("sha256:"))
        return _result(
            "unverified",
            "The saved model name matches one registered checkpoint, but a name is not an identity.",
            (
                f"{_plain_label(model)!r} matches {label}"
                + (f" (sha256:{hint[:12]}…)" if hint else "")
                + ". This review cannot confirm the same bytes were used, and it "
                "does not claim the request can be replayed exactly.",
                "Next step: record that checkpoint's full SHA-256 in the request so "
                "readiness can be verified by identity instead of by name.",
            ),
            **extra)
    names = []
    for resource_id, record in matches:
        label = (_record_labels(record) or (resource_id,))[0]
        hint = _flat_hash(resource_id.removeprefix("sha256:"))
        names.append(f"{label} (sha256:{hint[:12]}…)" if hint else label)
    return _result(
        "ambiguous",
        "The saved model name matches several registered checkpoints.",
        (
            f"{_plain_label(model)!r} is not an identity. Local checkpoints that "
            "carry that name: " + "; ".join(sorted(names)) + ".",
            "Next step: choose the exact checkpoint and record its full SHA-256 in "
            "the request. This review did not guess one, and nothing was changed.",
        ),
        **extra)
