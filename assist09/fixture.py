"""ASSIST-09: source-synthetic registered checkpoints and TRN-08 dependency.

No real checkpoint, adapter, model, held-out generation receipt or sample is
read or invented here. The qualified TRN-08 comparison exists only as a local
unsigned candidate (task t_1b78a4bc); its landing (t_ba76b631) is blocked, so
this module names that dependency and abstains unless an explicit qualified
comparison record is supplied by the caller.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from assist05 import fixture as assist_fixture

SCOPE = dict(assist_fixture.SCOPE)
FIXTURE_ID = "assist09-synthetic-checkpoint-comparison-v1"
SOURCE_REVISION = "assist09-fixture-rev-1"

TRAIN_COMPONENT = "collectigen.train"
TRAIN_VERSION = "0.4.6-alpha.1"
GENERATE_COMPONENT = "collectigen.generate"
GENERATE_VERSION = "0.4.6-alpha.1"
MANAGER_COMPONENT = "collectigen.suite-manager"
MANAGER_SETUP_ACTION = "manager.component.setup"

EVALUATION = {
    "schema_version": 1,
    "goal": {
        "text": ("Include moonlit silver-haired portraits and winter scenery. "
                 "Exclude low-resolution duplicate captures. "
                 "Balance across seasons and between portrait versus scenery."),
    },
    "held_out_prompts": [
        "moonlit silver-haired portrait in winter light",
        "winter scenery under a pale sky",
        "silver-haired figure at blue hour",
    ],
    "seeds": [101, 202, 303],
    "sample_count": 9,
    "settings": {
        "steps": 28, "guidance": 6.5, "sampler": "euler-a", "size": [768, 1024],
        "seed_policy": "fixed", "lora_strength": 1.0,
    },
    "source_synthetic": True,
    "note": "Held-out prompt/seed/settings identity only; no pixels or receipts.",
}

# The exact local unsigned TRN-08 candidate qualified by t_1b78a4bc. This is a
# dependency record, not a claim that the comparison is available on this branch.
TRN08_DEPENDENCY = {
    "schema_version": 1,
    "comparison": "TRN-08 fresh-vs-resumed checkpoint lineage",
    "source_kind": "local-unsigned-candidate",
    "candidate_archive": "CollectiGen-Train-published-port-0.2.0-alpha.6-unsigned-windows-x64.zip",
    "candidate_sha256": "bc0477b33c59b59c21bb1998959eda468e0ccc6edb8a7ba43df1d61f120efa06",
    "published_base_tag": "collectigen.train/v0.2.0-alpha.1",
    "published_base_commit": "d33a5f9a1e9998ae9a828df0482715958191bb0a",
    "published_source_sha256": "a341c0c5a5275e2820425993f590963d2b7c34267d106b6b5ceabb121f6663cb",
    "port_commit": "f5f2246f1a621746a1e6a030a7abe30b52795f04",
    "landing_task": "t_ba76b631",
    "landing_status": "blocked",
    "landing_gate": {
        "reason": "No maintainer-designated protected Train ref, admitted tester-only "
                  "route, or approved discovery audience (t_68e30200).",
        "signed": False, "installed": False, "pushed": False, "published": False,
    },
    "available_on_dev_main": False,
    "missing_contract": (
        "No qualified local TRN-08 comparison exists on Dev origin/main: "
        "the only exercised comparison is the local unsigned 0.2.0-alpha.6 "
        "candidate (sha256 bc0477b3...), landing t_ba76b631 is blocked, and no "
        "held-out generation sample receipts exist on this branch. Supply an "
        "explicit qualified comparison record to compare; otherwise abstain."
    ),
    "source_synthetic_dependency_record": True,
}


def canonical(value: object) -> bytes:
    return assist_fixture.canonical(value)


def sha256(raw: bytes) -> str:
    return assist_fixture.sha256(raw)


def _digest(value: object) -> str:
    return sha256(canonical(value))


def held_out_identity(evaluation: dict) -> str:
    """Exact settings hash from the real ``comparison_identity`` service.

    A minimal request shim carries the source-synthetic held-out grid; no
    generation plan, model or pixel is read. Record IDs are excluded by the
    service exactly as they are for a real plan.
    """
    from core.training_evaluation import comparison_identity

    class _Request:
        def to_dict(self):
            return {
                "prompts": list(evaluation["held_out_prompts"]),
                "seeds": list(evaluation["seeds"]),
                "settings": dict(evaluation["settings"]),
                "stages": [],
            }

    class _Plan:
        request = _Request()

    return comparison_identity(_Plan())


def checkpoint(checkpoint_id: str, label: str, base_id: str, seed: int,
               settings_digest: str, lineage: str) -> dict:
    body = {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "checkpoint_id": checkpoint_id,
        "label": label,
        "registered": True,
        "component_id": TRAIN_COMPONENT,
        "base_model_id": base_id,
        "seed": seed,
        "settings_sha256": settings_digest,
        "lineage": lineage,
        "source_synthetic": True,
    }
    return {**body, "identity_fingerprint": _digest(body)}


SETTINGS_DIGEST = _digest(EVALUATION["settings"])

CHECKPOINTS = [
    checkpoint("ckpt-fresh-01", "Fresh run · base", "base-sha256:aaaaaaaaaaaa", 101,
               SETTINGS_DIGEST, "fresh"),
    checkpoint("ckpt-resume-02", "Resumed run · step 500 · epoch 1", "base-sha256:aaaaaaaaaaaa",
               101, SETTINGS_DIGEST, "resumed"),
    checkpoint("ckpt-other-03", "Different settings run", "base-sha256:bbbbbbbbbbbb", 202,
               _digest({"steps": 20, "guidance": 7.0}), "fresh"),
]


def checkpoints() -> dict:
    return {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "source_revision": SOURCE_REVISION,
        "source_synthetic": True,
        "checkpoints": CHECKPOINTS,
        "evaluation": EVALUATION,
        "trn08": TRN08_DEPENDENCY,
    }


def empty_store() -> dict:
    return {"schema_version": 1, "fixture": FIXTURE_ID, "drafts": [], "applications": []}


SOURCE_FILES = ("checkpoints.json",)


def source_digests(root: Path) -> dict[str, str]:
    return {name: sha256((Path(root).resolve() / name).read_bytes())
            for name in SOURCE_FILES}


def source_fingerprint(root: Path) -> str:
    return _digest(source_digests(root))


def build(root: Path) -> Path:
    """Create a fresh ASSIST-09 fixture root; refuse to overwrite an existing one."""
    root = Path(root).resolve()
    if root.exists():
        raise FileExistsError(f"Fixture root already exists: {root}")
    root.mkdir(parents=True)
    export = checkpoints()
    store = empty_store()
    (root / "checkpoints.json").write_bytes(canonical(export))
    (root / "generate_store.json").write_bytes(canonical(store))
    (root / "scope.json").write_bytes(canonical(assist_fixture.SCOPE))
    manifest = {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "source_synthetic": True,
        "note": "Registered checkpoint identities and a named TRN-08 dependency only. "
                "No checkpoint weights, adapter, model, pixels or sample receipts.",
        "checkpoints_sha256": _digest(export),
        "checkpoint_ids": [item["checkpoint_id"] for item in CHECKPOINTS],
    }
    (root / "manifest.json").write_bytes(canonical(manifest))
    return root


def qualified_comparison() -> dict:
    """A labelled synthetic comparison record for exercising the logic in tests.

    It is NOT a real held-out sample: it replays the observed TRN-08 lineage
    behaviour (fresh vs resumed, resumed vs not recorded) with identity-bound
    summaries and is marked source_synthetic at every level.
    """
    return {
        "schema_version": 1,
        "source_kind": "local-unsigned-candidate",
        "candidate_sha256": TRN08_DEPENDENCY["candidate_sha256"],
        "source_synthetic": True,
        "samples_are_real": False,
        "evaluation_identity": held_out_identity(EVALUATION),
        "observations": [
            {
                "checkpoint_id": "ckpt-fresh-01",
                "sample_count": 9,
                "comparison_identity": SETTINGS_DIGEST,
                "result_sha256": "sha256:" + hashlib.sha256(b"fresh").hexdigest(),
                "summary": "Fresh · base sha256:aaaaaaaaaaaa…",
                "notes": "Baseline run; no prior lineage.",
            },
            {
                "checkpoint_id": "ckpt-resume-02",
                "sample_count": 9,
                "comparison_identity": SETTINGS_DIGEST,
                "result_sha256": "sha256:" + hashlib.sha256(b"resumed").hexdigest(),
                "summary": "Resumed · step 500 · epoch 1 · checkpoint sha256:cccccccccccc…",
                "notes": "Continuation of the same base and settings.",
            },
            {
                "checkpoint_id": "ckpt-other-03",
                "sample_count": 0,
                "comparison_identity": _digest({"steps": 20, "guidance": 7.0}),
                "result_sha256": None,
                "summary": "Not recorded",
                "notes": "Different settings; no held-out samples on the common grid.",
            },
        ],
        "differences": [
            {"field": "checkpoint lineage", "value": "changed", "kind": "identity"},
        ],
    }
