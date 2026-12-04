"""Pure declaration coverage; caller assertions never grant recovery authority."""
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

import pytest

from core.swarm_recovery_scope import (
    PROTECTED, PRECONDITIONS, ROLES, RecoveryScopeReview, ScopeError,
    validate_scope, validate_selections,
)


@pytest.fixture
def declaration():
    return dict(schema_version=1, scope_id="synthetic-review", installation_ref="declared-enrollment",
        excluded_categories=list(PROTECTED), open_questions=[], components=[
            dict(item_id=role, role=role, source="declared", ownership="unknown", treatment="include",
                 root="installation", relative_path=role + ".synthetic", classification="ordinary",
                 inspection="selected-artifact" if role in {"settings", "backends", "extension"} else "none")
            for role in ROLES])


def test_all_declared_roles_and_claims_remain_partial_and_immutable(declaration):
    for item in declaration["components"]:
        item.update(source="runtime-observed", ownership="managed")
    report = RecoveryScopeReview(validate_scope(declaration))
    assert report.coverage_basis == "declared-components-only"
    assert not report.installation_inventory_exhaustive
    assert not report.installation_recovery_ready and not report.mutation_allowed
    assert set(PRECONDITIONS) <= set(report.gaps)
    assert "privacy-classification-not-attested" in report.gaps
    assert "current-enrollment-not-checked" in report.gaps
    assert "credentials" in " ".join(report.limitations)
    with pytest.raises(FrozenInstanceError): report.mutation_allowed = True
    with pytest.raises(TypeError): replace(report, installation_recovery_ready=True)


def test_no_io_for_pure_validation(declaration, monkeypatch):
    def forbidden(*_args, **_kwargs): raise AssertionError("Declaration validation must not perform I/O")
    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", forbidden)
        patch.setattr(Path, "stat", forbidden)
        patch.setattr(Path, "resolve", forbidden)
        patch.setattr("builtins.open", forbidden)
        report = RecoveryScopeReview(validate_scope(declaration))
        validate_selections(report.declaration, None, ())
    assert not report.observations


@pytest.mark.parametrize("field", ["verified", "exclusive", "restore_ready", "complete_inventory", "sha256", "local_only_path"])
def test_no_imported_authority_or_private_payload_fields(declaration, field):
    private_value = "PRIVATE_SENTINEL_DO_NOT_ECHO"
    declaration["components"][0][field] = private_value
    with pytest.raises(ScopeError) as error: validate_scope(declaration)
    assert private_value not in str(error.value)


@pytest.mark.parametrize("target", ["../secret", "/absolute", "C:/absolute", "\\\\server\\share", "file:stream",
    "file.", "file ", "CON.txt", "LPT1", "folder/", "folder//child", "**/all", "a?b", "x\x00y", "x\ud800y"])
def test_unsafe_relative_targets_are_refused_without_echo(declaration, target):
    declaration["components"][0]["relative_path"] = target
    with pytest.raises(ScopeError) as error: validate_scope(declaration)
    assert "Invalid declared relative target" in str(error.value)


@pytest.mark.parametrize("category", PROTECTED)
def test_protected_roots_and_roles_cannot_be_managed(declaration, category):
    declaration["components"][0]["root"] = category
    with pytest.raises(ScopeError): validate_scope(declaration)
    declaration["components"][0]["root"] = "installation"
    declaration["components"][0]["role"] = category
    with pytest.raises(ScopeError): validate_scope(declaration)


def test_duplicate_targets_aliases_and_parent_overlap_rejected(declaration):
    first, second = declaration["components"][:2]
    for target in (first["relative_path"].upper(), first["relative_path"] + "/child"):
        second["relative_path"] = target
        with pytest.raises(ScopeError, match="overlap"): validate_scope(declaration)
    second["relative_path"] = "unique"
    second["item_id"] = first["item_id"].upper()
    with pytest.raises(ScopeError, match="overlap"): validate_scope(declaration)


@pytest.mark.parametrize("mutation", [
    lambda d: d.update(schema_version=True), lambda d: d.update(components=[{}] * 65),
    lambda d: d.update(components="invalid"), lambda d: d.update(excluded_categories=[]),
    lambda d: d.update(open_questions=["arbitrary instruction"]),
    lambda d: d["components"][0].update(ownership={"verified": True}),
    lambda d: d["components"][0].update(relative_path="x" * 2049),
    lambda d: d["components"][0].update(relative_path=""),
    lambda d: d["components"][0].update(inspection="selected-artifact"),
])
def test_malformed_or_excessive_declarations(declaration, mutation):
    mutation(declaration)
    with pytest.raises(ScopeError): validate_scope(declaration)


@pytest.mark.parametrize("text", ["界" * 1800, "x" * 1900])
def test_total_metadata_bound_without_deep_or_freeform_payloads(declaration, text):
    template = declaration["components"][0]
    declaration["components"] = [dict(template, item_id=f"item{i}", relative_path=text + str(i)) for i in range(64)]
    with pytest.raises(ScopeError, match="bound"): validate_scope(declaration)


def test_missing_and_preserved_critical_state_remain_gaps(declaration):
    declaration["components"] = [i for i in declaration["components"] if i["role"] != "account-database"]
    declaration["components"][0]["treatment"] = "preserve"
    report = RecoveryScopeReview(validate_scope(declaration))
    assert "undeclared-account-database" in report.gaps and "unresolved-host-code" in report.gaps
    assert not report.installation_recovery_ready


@pytest.mark.parametrize("backup_id,receipts", [("../x", ()), (True, ()), (None, "a" * 32),
    (None, ["a" * 32] * 2), (None, [f"{i:032x}" for i in range(5)]), (None, [{}])])
def test_evidence_ids_are_strict_and_bounded(declaration, backup_id, receipts):
    with pytest.raises(ScopeError): validate_selections(validate_scope(declaration), backup_id, receipts)


@pytest.mark.parametrize("change", [dict(inspection="none"), dict(treatment="exclude"), dict(classification="unknown")])
def test_both_configuration_roles_must_admit_selected_artifact_review(declaration, change):
    next(item for item in declaration["components"] if item["role"] == "backends").update(change)
    with pytest.raises(ScopeError): validate_selections(validate_scope(declaration), "a" * 32, ())


def test_scope_is_copied_not_mutated_by_caller_and_receipts_need_extension_selection(declaration):
    scope = validate_scope(declaration)
    declaration["components"].clear()
    assert len(scope.components) == len(ROLES)
    assert validate_selections(scope, "a" * 32, ("b" * 32,)) == ("b" * 32,)
    raw = dict(schema_version=1, scope_id="empty", installation_ref="unknown", components=[],
               excluded_categories=list(PROTECTED), open_questions=[])
    with pytest.raises(ScopeError): validate_selections(validate_scope(raw), None, ("b" * 32,))
