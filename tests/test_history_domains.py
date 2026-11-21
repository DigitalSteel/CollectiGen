"""Exact organization presentation does not retarget or broaden restoration."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.library_profiles import LibraryBoundaryDecision
from core.organization_history import (OrganizationHistoryPage, OrganizationHistoryRow,
    OrganizationFileChange, OrganizationRestorePreview, OrganizationRestoreOutcome)
from core.organization_history_browser import OrganizationHistoryBrowser


def fixture_browser(tmp_path, *, boundary=False, first_kind="move"):
    rows = tuple(OrganizationHistoryRow("operation-" + str(i), str(i) * 32, first_kind if i == 1 else "move", "2026-09-18T10:00:00",
        "Move selected family", tmp_path / "original" / f"image-{i}.png", tmp_path / "current" / f"image-{i}.png",
        "recorded", "copy_recycle_provider" if i == 1 and first_kind == "copy" else "native_relocation", "group-one") for i in (1, 2))
    calls = []
    def query(**kwargs):
        return OrganizationHistoryPage(rows, None)
    def preview(operation_id, member_ids, *, cancelled):
        row = next(row for row in rows if row.operation_id == operation_id)
        assert member_ids == (row.member_id,)
        family = (OrganizationFileChange(row.current_path, row.original_path, "a" * 64, "b" * 64, "instance", 123),)
        return OrganizationRestorePreview(row.operation_id, row.member_id, row.group_id, family,
            "local_only", "unclassified" if boundary else "local_only",
            LibraryBoundaryDecision(boundary, boundary, "Review this exact privacy boundary."),
            transfer=SimpleNamespace(image=row.current_path), fingerprint="synthetic")
    def apply(preview, **kwargs):
        calls.append(preview.operation_id)
        return (OrganizationRestoreOutcome(preview.operation_id, preview.member_id, "complete", "Moved the complete family.",
            "inverse-" + preview.operation_id, preview.family[0].proposed_path),)
    service = SimpleNamespace(query=query, preview_restore=preview, apply_restore=apply)
    return OrganizationHistoryBrowser(service, paths=tuple(row.current_path for row in rows)), rows, calls


def test_no_unscoped_history_or_unloaded_selection(tmp_path):
    browser, rows, calls = fixture_browser(tmp_path)
    with pytest.raises(ValueError, match="exact"):
        OrganizationHistoryBrowser(browser.service)
    with pytest.raises(ValueError, match="Reload"):
        browser.preview((rows[0],))
    assert not calls


def test_selected_older_operation_is_exact_and_consumed_once(tmp_path):
    browser, rows, calls = fixture_browser(tmp_path)
    browser.page()
    comparison = browser.preview((rows[0],))
    outcomes = browser.apply(comparison)
    assert calls == [rows[0].operation_id]
    assert outcomes[0].inverse_operation_id == "inverse-" + rows[0].operation_id
    assert outcomes[0].previous_path == rows[0].current_path
    assert browser.paths == (rows[0].original_path, rows[1].current_path)
    with pytest.raises(ValueError):
        browser.apply(comparison)
    assert len(calls) == 1


def test_duplicate_family_targets_and_changed_rows_refused(tmp_path):
    browser, rows, calls = fixture_browser(tmp_path)
    browser.page()
    with pytest.raises(ValueError, match="one recorded"):
        browser.preview((rows[0], rows[0]))
    with pytest.raises(ValueError, match="Reload"):
        browser.preview((replace(rows[0], reason="forged"),))
    assert not calls


def test_reload_or_switch_invalidates_prepared_restore(tmp_path):
    browser, rows, calls = fixture_browser(tmp_path)
    browser.page()
    comparison = browser.preview((rows[0],))
    browser.invalidate()
    with pytest.raises(ValueError):
        browser.apply(comparison)
    comparison = browser.preview((rows[0],))
    browser.page()
    with pytest.raises(ValueError):
        browser.apply(comparison)
    assert not calls


def test_privacy_confirmation_and_foreign_comparison_refused(tmp_path):
    browser, rows, calls = fixture_browser(tmp_path, boundary=True)
    browser.page()
    comparison = browser.preview((rows[0],))
    assert comparison.needs_confirmation
    with pytest.raises(PermissionError):
        browser.apply(comparison)
    with pytest.raises(ValueError):
        browser.apply(replace(comparison), boundary_confirmed=True)
    assert browser.apply(comparison, boundary_confirmed=True)[0].status == "complete"


def test_partial_cancel_reports_unstarted_members(tmp_path):
    browser, rows, calls = fixture_browser(tmp_path)
    browser.page()
    comparison = browser.preview(rows)
    outcomes = browser.apply(comparison, cancelled=lambda: bool(calls))
    assert [row.status for row in outcomes] == ["complete", "cancelled"]
    assert calls == [rows[0].operation_id]


def test_recovery_required_stops_later_families(tmp_path):
    browser, rows, calls = fixture_browser(tmp_path)
    browser.page()
    comparison = browser.preview(rows)
    browser.service.apply_restore = lambda preview, **kwargs: (OrganizationRestoreOutcome(
        preview.operation_id, preview.member_id, "recovery_required", inverse_operation_id="exact-inverse"),)
    outcomes = browser.apply(comparison)
    assert [row.status for row in outcomes] == ["recovery_required", "held"]
    assert outcomes[0].inverse_operation_id == "exact-inverse"


def test_exact_operation_scope_and_bounded_page(tmp_path):
    browser, rows, calls = fixture_browser(tmp_path)
    targeted = OrganizationHistoryBrowser(browser.service, operation_targets=(rows[1].operation_id,))
    assert targeted.page().rows == (rows[1],)
    with pytest.raises(ValueError, match="outside"):
        targeted.preview((rows[0],))
    with pytest.raises(InterruptedError):
        targeted.page(cancelled=lambda: True)
