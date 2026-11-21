"""Frozen exact Recycle review, partial outcomes and repeated placement inverses."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.organization_history import OrganizationRestoreOutcome, OrganizationRestorePreview
from core.recycle_history_browser import RecycleHistoryBrowser
from core.verified_transfer import TransferRecoveryRequired


class Service:
    def __init__(self, root):
        self.root = root
        self.previews = []
        self.applied = []
        self.operations = {str(i): "op-" + str(i) for i in range(110)}
        self.statuses = {}
        self.failure = {}
        self.legacy = set()

    def record(self, key):
        return SimpleNamespace(id=key, original_path=str(self.root / (key + ".png")),
            current_path=str(self.root / "Recycle" / (key + ".png")),
            recycled_at="2026-09-18",status=self.statuses.get(key,"active"))

    def preview_history(self, key, *, action, destination=None, destination_profile=None, should_cancel=None):
        self.previews.append((key, action))
        if key in self.legacy:return None
        if key in self.failure and isinstance(self.failure[key], Exception):raise self.failure[key]
        record=self.record(key)
        return OrganizationRestorePreview(self.operations[key], "member-" + key,
            family=(object(),),transfer=SimpleNamespace(image=Path(record.current_path)),
            provider="recycle",provider_state_json=key)

    def apply_history(self, preview, **kwargs):
        self.applied.append(preview)
        key=preview.provider_state_json
        status=self.failure.get(key,"complete")
        if isinstance(status, Exception):raise status
        self.operations[key]="inverse-"+self.operations[key]
        return (OrganizationRestoreOutcome(preview.operation_id,preview.member_id,status,
            inverse_operation_id=self.operations[key],current_path=self.root/(key+".png"),recycle_record_id=key),)


def test_scope_pages_exact_records_and_reuses_only_initial_display_evidence(tmp_path):
    service=Service(tmp_path)
    initial=service.preview_history("1",action="restore_origin")
    browser=RecycleHistoryBrowser(service,("1","2"),initial_previews={"1":initial})
    rows=browser.page().rows
    assert service.previews == [("1","restore_origin"),("2","restore_origin")]
    comparison=browser.preview(rows)
    assert service.previews[-2:]==[("1","restore_origin"),("2","restore_origin")]
    assert comparison.previews[0] is not initial
    result=browser.apply(comparison)
    assert service.applied==list(comparison.previews)
    assert result[0].previous_path==tmp_path/"Recycle"/"1.png"
    with pytest.raises(ValueError,match="exact current"):browser.apply(comparison)
    rows=browser.page().rows
    assert {row.operation_kind for row in rows}=={"return_to_recycle"}
    browser.apply(browser.preview(rows))
    assert {row.operation_kind for row in browser.page().rows}=={"restore_placement"}


def test_scope_refuses_stale_foreign_and_duplicate_family_selection(tmp_path):
    service=Service(tmp_path);browser=RecycleHistoryBrowser(service,("1","2"))
    rows=browser.page().rows
    with pytest.raises(ValueError):browser.preview((replace(rows[0],operation_id="foreign"),))
    with pytest.raises(ValueError):browser.preview((rows[0],rows[0]))
    service.operations["1"]="new-placement"
    with pytest.raises(ValueError,match="placement changed"):browser.preview((rows[0],))
    assert not service.applied


def test_recovery_stops_batch_and_keeps_completed_inverse_scope(tmp_path):
    service=Service(tmp_path);browser=RecycleHistoryBrowser(service,("1","2","3"))
    comparison=browser.preview(browser.page().rows)
    service.failure["2"]=TransferRecoveryRequired("exact pending receipt")
    result=browser.apply(comparison)
    assert [row.status for row in result]==["complete","recovery_required","held"]
    assert len(service.applied)==2
    assert browser._actions=={"1":"return_to_recycle","2":"restore_origin","3":"restore_origin"}


def test_cancel_retains_completed_result_without_starting_later_families(tmp_path):
    service=Service(tmp_path);browser=RecycleHistoryBrowser(service,("1","2","3"))
    comparison=browser.preview(browser.page().rows)
    result=browser.apply(comparison,cancelled=lambda:bool(service.applied))
    assert [row.status for row in result]==["complete","cancelled","cancelled"]
    assert len(service.applied)==1


def test_legacy_and_broken_native_authority_never_fall_back_to_mutation(tmp_path):
    service=Service(tmp_path);service.legacy.add("1")
    browser=RecycleHistoryBrowser(service,("1",))
    row=browser.page().rows[0]
    assert not row.member_id and row.coverage=="unavailable"
    with pytest.raises(ValueError):browser.preview((row,))
    service.legacy.clear();service.failure["1"]=ValueError("corrupt native receipt")
    with pytest.raises(ValueError,match="corrupt"):browser.page()
    assert not service.applied


def test_lost_native_identity_reports_exact_hold_without_admitting_comparison(tmp_path):
    service=Service(tmp_path);browser=RecycleHistoryBrowser(service,("1",))
    rows=browser.page().rows
    service.preview_history=lambda *_args,**_kwargs:OrganizationRestorePreview(
        "op-1",provider="recycle",held=("Exact native receipt is unavailable.",))
    with pytest.raises(ValueError,match="Exact native receipt is unavailable"):
        browser.preview(rows)
    assert browser._admitted is None and not service.applied


def test_bounded_cursor_preserves_explicit_record_order(tmp_path):
    service=Service(tmp_path);ids=tuple(str(i) for i in range(103))
    browser=RecycleHistoryBrowser(service,ids)
    page=browser.page()
    assert len(page.rows)==50 and page.next_cursor=="50"
    page=browser.page(page.next_cursor)
    assert len(page.rows)==50 and page.next_cursor=="100"
    assert len(browser.page(page.next_cursor).rows)==3
    for cursor in ("-1","1","150","unknown"):
        with pytest.raises(ValueError):browser.page(cursor)
