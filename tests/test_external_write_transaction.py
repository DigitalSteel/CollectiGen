from __future__ import annotations

import json

import pytest

from core import ExternalWriteBoundary,ExternalWriteDecision,ExternalWritePolicy
from core.external_write_transaction import (
    atomic_verified_bytes,external_write_validation_issue,file_fingerprint,
    validated_recovery_root,write_verified_json,
)


def test_external_write_decision_freezes_policy_backup_and_boundary(tmp_path):
    policy=ExternalWritePolicy("always",str(tmp_path/"protected"))
    boundary=ExternalWriteBoundary(
        True,"Synthetic Local Only crossing.",("Local Only",),("Shared",),
    )

    decision=ExternalWriteDecision.from_policy(policy,boundary)
    execution=decision.execution(
        current_policy_fingerprint=policy.fingerprint(),
        privacy_confirmed=True,
    )

    assert decision.backup_enabled
    assert decision.backup_directory==tmp_path/"protected"
    assert decision.privacy_confirmation_required
    assert not external_write_validation_issue(decision,execution)


def test_external_write_decision_rejects_stale_or_unconfirmed_execution(tmp_path):
    decision=ExternalWriteDecision.from_values(
        policy_fingerprint="policy-a",backup_enabled=True,
        backup_directory=tmp_path/"protected",
        privacy_confirmation_required=True,
    )

    assert external_write_validation_issue(
        decision,decision.execution(current_policy_fingerprint="policy-b"),
    )=="stale_policy"
    assert external_write_validation_issue(
        decision,decision.execution(current_policy_fingerprint="policy-a"),
    )=="privacy_confirmation_required"
    other=ExternalWriteDecision.from_values(backup_enabled=False)
    assert external_write_validation_issue(
        decision,other.execution(current_policy_fingerprint="policy-a"),
    )=="stale_decision"


def test_shared_external_write_primitives_verify_bytes_json_and_safe_root(tmp_path):
    binary=tmp_path/"nested"/"value.bin"
    atomic_verified_bytes(binary,b"exact\x00bytes")
    assert binary.read_bytes()==b"exact\x00bytes"
    assert file_fingerprint(binary)["sha256"]

    manifest=tmp_path/"manifest.json"
    payload={"schema_version":1,"value":"é"}
    write_verified_json(manifest,payload)
    assert json.loads(manifest.read_text(encoding="utf-8"))==payload

    root=validated_recovery_root(
        tmp_path/"protected","source-corrections",
        workflow_label="Source correction",
    )
    assert root==(
        tmp_path/"protected"/"source-corrections"
    ).resolve()
    with pytest.raises(RuntimeError,match="family name"):
        validated_recovery_root(
            tmp_path/"protected","../escape",workflow_label="Source correction",
        )
