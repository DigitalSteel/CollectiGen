from dataclasses import replace
from types import SimpleNamespace

import pytest

import core.model_usage as module
from core.model_resource_registry import ModelResourceRegistry, ModelResourceError
from core.model_usage import ModelUsageService, UsageAdmission, UsageAdmissionFacts, UsageAttestation

IDS = ("sha256:" + "a" * 64, "sha256:" + "b" * 64)


def usage_rig(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    with registry._writer():
        value, token = registry.snapshot()
        value["resources"] = {identity: {"identity": {"resource_id": identity}, "locations": [],
            "declarations": [], "lineage": [], "user": {"use_count": 7, "last_used_at": "selection-only"}}
            for identity in IDS}
        registry._save(value, token)
    admitted, proofs = {}, {}
    def admit_verify(execution_id):
        return admitted.get(execution_id)
    def verify(proof):
        return proofs.get(proof)
    service = ModelUsageService(registry, admission_verifier=admit_verify, success_verifier=verify)
    service.set_enabled(True)
    def execution(key="execution-1", completed_at="2026-09-18T12:00:00+00:00"):
        facts = UsageAdmissionFacts("synthetic-owner", "1", key, IDS, "c" * 64)
        admitted[key] = facts
        token = service.admit(facts.owner_id, facts.owner_version, facts.execution_id, facts.resource_ids, facts.required_set_digest)
        proof = object()
        if token:
            proofs[proof] = UsageAttestation(facts.owner_id, facts.owner_version, facts.execution_id,
                facts.resource_ids, facts.required_set_digest, completed_at, token)
        return token, proof
    return SimpleNamespace(registry=registry, service=service, execution=execution, proofs=proofs,
                           admitted=admitted, admit_verify=admit_verify, verify=verify)


def test_default_off_constructor_and_summary_do_not_create_profile(tmp_path):
    path = tmp_path / "absent" / "models.json"
    service = ModelUsageService(ModelResourceRegistry(path))
    assert service.summary()["enabled"] is False
    assert service.admit("x", "1", "run", IDS, "c" * 64) is None
    assert not path.parent.exists()


def test_trusted_success_once_after_reopen_preserves_selection_counters(tmp_path):
    rig = usage_rig(tmp_path); token, proof = rig.execution()
    assert UsageAdmission.from_dict(token.to_dict()) == token
    assert rig.service.record_success(token, proof)["state"] == "recorded"
    reopened = ModelUsageService(rig.registry, success_verifier=rig.verify)
    assert reopened.record_success(token, proof)["state"] == "already_recorded"
    summary = reopened.summary()
    assert summary["retained_successes"] == 1
    assert all(summary["resources"][identity]["successful_use_count"] == 1 for identity in IDS)
    value = rig.registry.snapshot()[0]
    assert all(record["user"]["use_count"] == 7 for record in value["resources"].values())
    observation = value["model_usage"]["observations"][0]
    assert set(observation) == {"owner_id", "owner_version", "execution_id", "resource_ids",
                                "required_set_digest", "sequence", "completed_at"}


def test_no_verifier_or_unattested_failure_trial_and_selection_never_count(tmp_path):
    rig = usage_rig(tmp_path)
    untrusted = ModelUsageService(rig.registry)
    assert untrusted.admit("synthetic-owner", "1", "run", IDS, "c" * 64) is None
    assert rig.service.admit("synthetic-owner", "1", "qualification-trial", IDS, "c" * 64) is None
    token, _ = rig.execution()
    for proof in ("failed", "cancelled", "trial", "scan", "selection", True):
        assert rig.service.record_success(token, proof)["state"] == "unverified"
    assert rig.service.summary()["retained_successes"] == 0


@pytest.mark.parametrize("field,value", [("resource_ids", (IDS[0],)), ("owner_version", "2"),
    ("required_set_digest", "d" * 64), ("execution_id", "different")])
def test_success_must_match_exact_admitted_owner_and_complete_inputs(tmp_path, field, value):
    rig = usage_rig(tmp_path); token, proof = rig.execution()
    rig.proofs[proof] = replace(rig.proofs[proof], **{field: value})
    with pytest.raises(ModelResourceError, match="complete set"):
        rig.service.record_success(token, proof)
    assert rig.service.summary()["retained_successes"] == 0


def test_caller_dataclass_is_not_success_authority(tmp_path):
    rig = usage_rig(tmp_path); token, proof = rig.execution()
    assert rig.service.record_success(token, rig.proofs[proof])["state"] == "unverified"
    rig.service.success_verifier = lambda ignored: True
    with pytest.raises(ModelResourceError, match="immutable original"):
        rig.service.record_success(token, proof)


@pytest.mark.parametrize("change", ["disable", "reset", "disable_enable"])
def test_late_callback_cannot_restore_old_history(tmp_path, change):
    rig = usage_rig(tmp_path); token, proof = rig.execution()
    if change == "reset":
        rig.service.reset()
    else:
        rig.service.set_enabled(False)
        if change == "disable_enable":
            rig.service.set_enabled(True)
    assert rig.service.record_success(token, proof)["state"] in {"disabled", "stale"}
    assert rig.service.summary()["retained_successes"] == 0


def test_reset_during_completion_verification_wins_publication_race(tmp_path):
    rig = usage_rig(tmp_path); token, proof = rig.execution()
    def verify(value):
        rig.service.reset()
        return rig.proofs[value]
    rig.service.success_verifier = verify
    assert rig.service.record_success(token, proof)["state"] == "stale"
    assert not rig.service.summary()["resources"]


def test_reset_during_admission_does_not_recapture_new_generation(tmp_path):
    rig = usage_rig(tmp_path)
    def verify(execution):
        rig.service.reset()
        return rig.admitted[execution]
    rig.service.admission_verifier = verify
    token, _ = rig.execution()
    assert token is None and rig.service.last_admission_state == "stale"


def test_compaction_rejects_old_token_and_new_token_replay(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "MAX_OBSERVATIONS", 2)
    rig = usage_rig(tmp_path); old, proof = rig.execution("first")
    assert rig.service.record_success(old, proof)["state"] == "recorded"
    for key in ("second", "third"):
        token, other = rig.execution(key)
        rig.service.record_success(token, other)
    assert rig.service.summary()["history_compacted"] is True
    assert rig.service.record_success(old, proof)["state"] == "stale"
    facts = rig.admitted["first"]
    fresh = rig.service.admit(facts.owner_id, facts.owner_version, facts.execution_id, facts.resource_ids, facts.required_set_digest)
    with pytest.raises(ModelResourceError, match="immutable original"):
        rig.service.record_success(fresh, proof)
    assert rig.service.summary()["retained_successes"] == 2


def test_pending_limit_returns_unavailable_without_blocking_execution(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "MAX_PENDING", 1)
    rig = usage_rig(tmp_path); first, _ = rig.execution()
    assert rig.execution()[0] == first
    token, _ = rig.execution("second")
    assert token is None and rig.service.last_admission_state == "history_full"


def test_stale_settings_review_is_refused_and_reset_preserves_registry(tmp_path):
    rig = usage_rig(tmp_path); reviewed = rig.service.summary()["registry_token"]
    token, proof = rig.execution(); rig.service.record_success(token, proof)
    with pytest.raises(ModelResourceError, match="Review"):
        rig.service.set_enabled(False, expected_registry=reviewed)
    with pytest.raises(ModelResourceError, match="Review"):
        rig.service.reset(expected_registry=reviewed)
    before = rig.registry.snapshot()[0]["resources"]
    rig.service.reset(expected_registry=rig.service.summary()["registry_token"])
    assert rig.service.summary()["enabled"] and not rig.service.summary()["resources"]
    assert rig.registry.snapshot()[0]["resources"] == before


def test_committed_write_then_callback_failure_is_idempotent(tmp_path, monkeypatch):
    rig = usage_rig(tmp_path); token, proof = rig.execution()
    save = rig.registry._save
    def interrupted(value, expected):
        save(value, expected)
        raise OSError("synthetic lost callback")
    monkeypatch.setattr(rig.registry, "_save", interrupted)
    with pytest.raises(OSError):
        rig.service.record_success(token, proof)
    assert rig.service.record_success(token, proof)["state"] == "already_recorded"


@pytest.mark.parametrize("completed", ["2026-09-18T12:00:00", "not-a-date", "2026-09-18T12:00:00-04:00"])
def test_completion_time_is_explicit_utc(tmp_path, completed):
    rig = usage_rig(tmp_path); token, proof = rig.execution(completed_at=completed)
    with pytest.raises(ModelResourceError, match="UTC"):
        rig.service.record_success(token, proof)


def test_unknown_or_content_bearing_usage_state_is_held():
    for value in ({"schema_version": 99}, {**module.usage_state({}), "prompt": "not retained"}):
        with pytest.raises(ModelResourceError):
            module.usage_state({"model_usage": value})
