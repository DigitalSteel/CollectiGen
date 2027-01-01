"""Source-synthetic fixture for ASSIST-08 reproducibility explanation.

Nothing here reads a real library, real image, model weight, production
setting or signed artefact. Recorded generation requests mimic GEN-08 saved
requests; admitted resources mimic MOD-01 exact resource identity; model and
input-reference evidence mimics GEN-05 readiness explanations.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from assist05 import fixture as assist_fixture


def sha256(value: object) -> str:
    raw = value if isinstance(value, bytes) else canonical(value)
    return hashlib.sha256(raw).hexdigest()


def canonical(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def resource_id(tag: str) -> str:
    return "sha256:" + hashlib.sha256(tag.encode("utf-8")).hexdigest()


def load_scope(root: Path) -> dict:
    return assist_fixture.load_scope(Path(root).resolve())


def session_expired(scope: dict, now=None) -> bool:
    return assist_fixture.session_expired(scope, now)


def _resources() -> list[dict]:
    ids = {
        "cp_exact": resource_id("synthetic-checkpoint-exact"),
        "cp_alt": resource_id("synthetic-checkpoint-alt-same-name"),
        "cp_sub": resource_id("synthetic-checkpoint-sdxl-refiner"),
        "cp_unadmitted": resource_id("synthetic-checkpoint-legacy-unadmitted"),
        "comp_vae": resource_id("synthetic-companion-vae-sdxl-ft"),
        "comp_clip": resource_id("synthetic-companion-clip-l"),
        "lora_exact": resource_id("synthetic-lora-portrait-detail-exact"),
        "lora_alt": resource_id("synthetic-lora-portrait-detail-alt"),
        "engine_exact": resource_id("synthetic-engine-swarm-0.9.6"),
        "engine_old": resource_id("synthetic-engine-swarm-0.9.2"),
        "ref_a": resource_id("synthetic-input-reference-a"),
    }
    return [
        {"resource_id": ids["cp_exact"], "role": "checkpoint", "name": "LunaBaseXL-exact",
         "family": "SDXL", "compat_class": "SDXL", "admitted": True, "verification": "verified"},
        {"resource_id": ids["cp_alt"], "role": "checkpoint", "name": "LunaBaseXL-exact",
         "family": "SDXL", "compat_class": "SDXL", "admitted": True, "verification": "verified"},
        {"resource_id": ids["cp_sub"], "role": "checkpoint", "name": "LunaBaseXL-refiner",
         "family": "SDXL", "compat_class": "SDXL", "admitted": True, "verification": "verified",
         "substitution_eligible": True},
        {"resource_id": ids["comp_vae"], "role": "companion", "name": "vae-sdxl-ft",
         "family": "SDXL", "compat_class": "SDXL", "admitted": True, "verification": "verified"},
        {"resource_id": ids["comp_clip"], "role": "companion", "name": "clip-l",
         "family": "SDXL", "compat_class": "SDXL", "admitted": True, "verification": "verified"},
        {"resource_id": ids["lora_exact"], "role": "lora", "name": "portrait-detail",
         "family": "SDXL", "compat_class": "SDXL", "admitted": True, "verification": "verified"},
        {"resource_id": ids["lora_alt"], "role": "lora", "name": "portrait-detail",
         "family": "SDXL", "compat_class": "SDXL", "admitted": True, "verification": "verified"},
        {"resource_id": ids["engine_exact"], "role": "engine", "name": "swarm-sdxl",
         "engine_version": "0.9.6", "family": "SDXL", "compat_class": "SDXL",
         "admitted": True, "verification": "verified"},
        {"resource_id": ids["engine_old"], "role": "engine", "name": "swarm-sdxl",
         "engine_version": "0.9.2", "family": "SDXL", "compat_class": "SDXL",
         "admitted": True, "verification": "verified"},
    ]


def _requests() -> tuple[dict, list[dict]]:
    ids = {
        "cp_exact": resource_id("synthetic-checkpoint-exact"),
        "cp_alt": resource_id("synthetic-checkpoint-alt-same-name"),
        "cp_unadmitted": resource_id("synthetic-checkpoint-legacy-unadmitted"),
        "comp_vae": resource_id("synthetic-companion-vae-sdxl-ft"),
        "lora_exact": resource_id("synthetic-lora-portrait-detail-exact"),
        "engine_exact": resource_id("synthetic-engine-swarm-0.9.6"),
        "ref_a": resource_id("synthetic-input-reference-a"),
    }
    settings = {"steps": 28, "cfg_scale": 6.5, "sampler": "euler_a", "scheduler": "karras",
                 "width": 1024, "height": 1024}
    reference = {"path": "images/reference-a.png", "sha256": ids["ref_a"], "comparison": "match"}
    requests = [
        {
            "request_id": "req-complete", "receipt_id": "receipt-complete-01",
            "case": "complete", "prompt": "Moonlit silver-haired portrait in winter scenery",
            "model": {"name": "LunaBaseXL-exact", "resource_id": ids["cp_exact"],
                      "compat_class": "SDXL", "readiness": "verified_exact_hash"},
            "companion": {"resource_id": ids["comp_vae"], "name": "vae-sdxl-ft", "role": "companion"},
            "loras": [{"resource_id": ids["lora_exact"], "name": "portrait-detail", "strength": 0.65}],
            "engine": {"resource_id": ids["engine_exact"], "name": "swarm-sdxl", "engine_version": "0.9.6"},
            "seed": 424242, "settings": dict(settings), "input_reference": dict(reference),
        },
        {
            "request_id": "req-missing", "receipt_id": "receipt-missing-01",
            "case": "missing", "prompt": "Unresolved checkpoint with no companion, seed or settings",
            "model": {"name": "UnresolvedCheckpoint", "resource_id": None, "readiness": "unresolved"},
            "companion": None, "loras": [], "engine": None, "seed": None,
            "settings": {}, "input_reference": None,
        },
        {
            "request_id": "req-ambiguous", "receipt_id": "receipt-ambiguous-01",
            "case": "ambiguous", "prompt": "Name-only checkpoint and LoRA with two admitted identities each",
            "model": {"name": "LunaBaseXL-exact", "resource_id": None, "readiness": "ambiguous_name"},
            "companion": {"resource_id": ids["comp_vae"], "name": "vae-sdxl-ft", "role": "companion"},
            "loras": [{"name": "portrait-detail", "resource_id": None, "strength": 0.65}],
            "engine": {"resource_id": ids["engine_exact"], "name": "swarm-sdxl", "engine_version": "0.9.6"},
            "seed": 424242, "settings": dict(settings), "input_reference": dict(reference),
        },
        {
            "request_id": "req-substitution", "receipt_id": "receipt-substitution-01",
            "case": "substitution", "prompt": "Legacy checkpoint hash that is not admitted locally",
            "model": {"name": "LunaBaseXL-legacy", "resource_id": ids["cp_unadmitted"],
                      "compat_class": "SDXL", "readiness": "unadmitted_hash"},
            "companion": {"resource_id": ids["comp_vae"], "name": "vae-sdxl-ft", "role": "companion"},
            "loras": [{"resource_id": ids["lora_exact"], "name": "portrait-detail", "strength": 0.65}],
            "engine": {"resource_id": ids["engine_exact"], "name": "swarm-sdxl", "engine_version": "0.9.6"},
            "seed": 424242, "settings": dict(settings), "input_reference": dict(reference),
        },
    ]
    return ids, requests


def build(root: Path) -> Path:
    """Create a fresh synthetic fixture root; refuse to overwrite an existing one."""
    root = Path(root).resolve()
    if root.exists():
        raise FileExistsError(f"Fixture root already exists: {root}")
    root.mkdir(parents=True)
    ids, requests = _requests()
    settings = {"steps": 28, "cfg_scale": 6.5, "sampler": "euler_a", "scheduler": "karras",
                 "width": 1024, "height": 1024}
    admitted = {
        "schema_version": 1, "source_synthetic": True,
        "resources": _resources(),
        "admitted_settings": settings,
        "input_references": [{"path": "images/reference-a.png", "sha256": ids["ref_a"]}],
    }
    receipts = {
        "schema_version": 1, "source_synthetic": True,
        "receipts": {
            r["receipt_id"]: {
                "request_id": r["request_id"],
                "request_sha256": sha256(r),
                "recorded_at": "2026-12-31T00:00:00+00:00",
            }
            for r in requests
        },
    }
    store = {"schema_version": 1, "source_synthetic": True, "drafts": [], "applications": []}
    (root / "admitted_resources.json").write_bytes(canonical(admitted))
    (root / "requests.json").write_bytes(canonical({"schema_version": 1, "source_synthetic": True, "requests": requests}))
    (root / "receipts.json").write_bytes(canonical(receipts))
    (root / "scope.json").write_bytes(canonical(assist_fixture.SCOPE))
    (root / "reproducibility_store.json").write_bytes(canonical(store))
    manifest = {
        "schema_version": 1, "fixture": "assist08-synthetic-reproducibility-v1",
        "source_synthetic": True, "version": 1,
        "note": "Synthetic saved requests, admitted resources and receipts only. No real library, pixels, model weights or signed artefact.",
        "admitted_resources_sha256": sha256((root / "admitted_resources.json").read_bytes()),
        "requests_sha256": sha256((root / "requests.json").read_bytes()),
        "receipts_sha256": sha256((root / "receipts.json").read_bytes()),
        "scope_sha256": sha256((root / "scope.json").read_bytes()),
        "store_sha256": sha256((root / "reproducibility_store.json").read_bytes()),
    }
    (root / "manifest.json").write_bytes(canonical(manifest))
    return root


def source_fingerprint(root: Path) -> dict[str, str]:
    root = Path(root).resolve()
    return {
        name: sha256((root / name).read_bytes())
        for name in ("admitted_resources.json", "requests.json", "receipts.json", "scope.json", "manifest.json")
    }


def request_fingerprint(root: Path, request_id: str) -> dict[str, str]:
    root = Path(root).resolve()
    requests = json.loads((root / "requests.json").read_bytes().decode("utf-8"))["requests"]
    item = next((r for r in requests if r["request_id"] == request_id), None)
    if item is None:
        raise ValueError("Unknown generation request id")
    receipts = json.loads((root / "receipts.json").read_bytes().decode("utf-8"))["receipts"]
    receipt = receipts.get(item["receipt_id"])
    if receipt is None or receipt["request_id"] != request_id:
        raise ValueError("Saved receipt does not match the generation request")
    return {
        "request_sha256": sha256(item),
        "receipt_sha256": sha256(receipt),
        "receipt_id": item["receipt_id"],
    }
