from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from core.history_browser import HistoryBrowser, BrowserSelection, BrowserComparison, BrowserComparisonItem
from core.history_configuration import HistoryConfigurationService, stage_binding, source_signature
from core.history_versions import HistoryStore, HistoryError
from core.image_knowledge_history import ImageKnowledgeHistory, RestoreUnit
from core.image_record import ImageRecord
from core.settings import AppSettings


def fixture_history(tmp_path, count=2):
    source = tmp_path / "source"
    source.mkdir()
    settings = AppSettings(ingest_directory=str(source))
    settings_path = tmp_path / "settings.json"
    settings.save(settings_path)
    config = stage_binding(settings, {}, "ingest", str(tmp_path / "private"), str(tmp_path / "private" / "history"), private_local=True)
    settings.update_history_storage(config, expected={}, expected_sources=source_signature(settings), path=settings_path)
    configuration = HistoryConfigurationService(settings, settings_path=settings_path)
    descriptor = configuration.resolve(source_key="ingest")
    service = ImageKnowledgeHistory(HistoryStore(descriptor.scope()), authority_guard=lambda: configuration.write_guard(descriptor, source_key="ingest"))
    records, originals = [], []
    for number in range(count):
        image = source / f"synthetic-{number}.png"
        image.write_bytes(b"synthetic - never decoded")
        record = ImageRecord(image, history_context=service.context(image, operation_id="initial", operation_kind="initial_save", reason="Initial synthetic save", producer="test"))
        record.annotation.plain_language = ["Original description"]
        record.annotation.extra_fields["future_evidence"] = {"raw": [None, "exact"]}
        record.save_sidecar(force=True)
        original = service.store.query(record.history_context.entity).versions[0]
        record.history_context = service.context(image, operation_id="selected-batch", operation_kind="batch_edit", reason="Changed selected Descriptions", producer="test")
        record.annotation.plain_language = ["Newer description"]
        record.annotation.sdxl_tags = ["newer unrelated tag"]
        record.save_sidecar(force=True)
        records.append(record)
        originals.append(original)
    browser = HistoryBrowser(configuration, [record.image_path for record in records])
    return browser, service, records, originals


def choose_all(browser, comparison, value="historical"):
    review = browser.review_choices(comparison, choices={})
    choices = {}
    for row in review.rows:
        if row.changed: choices.setdefault(str(row.image), {})[row.choice_key] = value
    return choices


def test_declaration_is_io_free_and_unconfigured_members_do_not_block_browser(tmp_path):
    settings = AppSettings(ingest_directory=str(tmp_path / "source"))
    with patch.object(Path, "stat", side_effect=AssertionError("declaration read filesystem")), patch.object(Path, "open", side_effect=AssertionError("declaration read content")):
        browser = HistoryBrowser(HistoryConfigurationService(settings), (tmp_path / "source" / "a.png",))
    page = browser.page()
    assert page.states[0].status == "not_configured"
    assert not page.versions


def test_unknown_selection_never_creates_store_or_enrolls_entity(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    image = source / "unknown.png"
    image.write_bytes(b"synthetic")
    settings = AppSettings(ingest_directory=str(source))
    settings.history_storage = stage_binding(settings, {}, "ingest", str(tmp_path / "private"), str(tmp_path / "private" / "history"), private_local=True)
    browser = HistoryBrowser(HistoryConfigurationService(settings), [image])
    assert browser.page().states[0].status == "not_recorded"
    assert not (tmp_path / "private").exists()


def test_existing_store_lookup_and_paging_are_metadata_only_and_do_not_reconcile(tmp_path, monkeypatch):
    browser, service, records, originals = fixture_history(tmp_path)
    journal = service.store.journal.path.read_bytes()
    monkeypatch.setattr(HistoryStore, "bind", lambda *a, **k: pytest.fail("browser enrolled image"))
    monkeypatch.setattr(HistoryStore, "reconcile", lambda *a, **k: pytest.fail("browser reconciled"))
    monkeypatch.setattr(HistoryStore, "payload", lambda *a, **k: pytest.fail("page loaded snapshot"))
    seen, cursor = [], None
    for _ in range(20):
        page = browser.page(cursor, limit=1)
        seen.extend(page.versions)
        cursor = page.next_cursor
        if cursor is None: break
    assert len(seen) == 6
    assert len({(row.entity.entity_id, row.version.version_id) for row in seen}) == 6
    assert service.store.journal.path.read_bytes() == journal
    with pytest.raises(InterruptedError): browser.page(cancelled=lambda: True)


def test_missing_index_needs_explicit_bounded_update(tmp_path):
    browser, service, records, originals = fixture_history(tmp_path, 1)
    service.store.index_path.unlink()
    page = browser.page()
    assert page.states[0].status == "not_loaded"
    assert not service.store.index_path.exists()
    assert browser.update_index(records[0].image_path)
    assert browser.page().versions


def test_operation_target_is_exact_and_member_scope_remains_frozen(tmp_path):
    browser, service, records, originals = fixture_history(tmp_path)
    targeted = HistoryBrowser(browser.configuration, [row.image_path for row in records], operation_target="selected-batch")
    page = targeted.page()
    assert len(page.versions) == 2
    assert all(row.version.operation_id == "selected-batch" for row in page.versions)
    comparison = targeted.preview([BrowserSelection(records[0].image_path, operation_id="selected-batch")])
    item = comparison.items[0].preview.items[0]
    assert item.target.version_id == originals[0].version_id
    assert item.base.operation_id == "selected-batch"
    with pytest.raises(HistoryError, match="frozen operation"):
        targeted.preview([BrowserSelection(records[0].image_path, version_id=originals[0].version_id)])


def test_selective_restore_choice_review_preserves_other_images_and_newer_tags(tmp_path):
    browser, service, records, originals = fixture_history(tmp_path, 3)
    before = [row.sidecar_path.read_bytes() for row in records]
    comparison = browser.preview([BrowserSelection(records[0].image_path, version_id=originals[0].version_id)])
    unchosen = browser.review_choices(comparison, choices={})
    assert not unchosen.ready
    assert unchosen.rows[0].proposed == unchosen.rows[0].current
    choices = choose_all(browser, comparison)
    chosen = browser.review_choices(comparison, choices=choices)
    assert chosen.ready
    assert chosen.rows[0].proposed == chosen.rows[0].historical
    outcomes = browser.apply(comparison, choices=choices)
    assert outcomes[0].status == "complete", outcomes
    after = json.loads(records[0].sidecar_path.read_bytes())
    assert after["plain_language"] == ["Original description"]
    assert after["sdxl_tags"] == ["newer unrelated tag"]
    assert after["future_evidence"] == {"raw": [None, "exact"]}
    assert [row.sidecar_path.read_bytes() for row in records[1:]] == before[1:]
    assert service.store.query(records[0].history_context.entity).versions[0].restored_from == originals[0].version_id


def test_cancellation_is_per_item_and_restart_can_restore_the_restore(tmp_path):
    browser, service, records, originals = fixture_history(tmp_path, 2)
    later = [service.store.query(row.history_context.entity).versions[0] for row in records]
    comparison = browser.preview([BrowserSelection(row.image_path, version_id=old.version_id) for row, old in zip(records, originals)])
    choices = choose_all(browser, comparison)
    calls = 0
    def cancelled():
        nonlocal calls
        calls += 1
        return calls > 2
    outcomes = browser.apply(comparison, choices=choices, cancelled=cancelled)
    assert [item.status for item in outcomes] == ["complete", "pending"]
    restarted = HistoryBrowser(browser.configuration, [records[0].image_path])
    preview = restarted.preview([BrowserSelection(records[0].image_path, version_id=later[0].version_id)])
    assert restarted.apply(preview, choices=choose_all(restarted, preview))[0].status == "complete"
    assert ImageRecord(records[0].image_path).caption == ["Newer description"]


@pytest.mark.parametrize("kind", ["settings", "record", "payload"])
def test_changed_authority_or_snapshot_blocks_apply(tmp_path, kind):
    browser, service, records, originals = fixture_history(tmp_path, 1)
    comparison = browser.preview([BrowserSelection(records[0].image_path, version_id=originals[0].version_id)])
    choices = choose_all(browser, comparison)
    if kind == "settings":
        path = browser.configuration.settings_path
        value = json.loads(path.read_bytes())
        next(iter(value["history_storage"]["bindings"].values()))["enabled"] = False
        path.write_text(json.dumps(value), encoding="utf-8")
    elif kind == "record":
        records[0].annotation.plain_language = ["Latest outside preview"]
        records[0].save_sidecar(force=True)
    else:
        # Dataset owns snapshot layout; corrupt via its exact snapshot path.
        payload = service.store.journal.snapshot_root / (originals[0].snapshot + ".json")
        if not payload.exists():
            payload = service.store.journal.snapshot_root / originals[0].snapshot
        assert payload.exists()
        payload.write_bytes(b"corrupt")
    before = records[0].sidecar_path.read_bytes()
    outcome = browser.apply(comparison, choices=choices)[0]
    assert outcome.status == "held", outcome
    assert records[0].sidecar_path.read_bytes() == before


def test_comparison_cannot_be_retargeted_to_an_unselected_image(tmp_path):
    browser, service, records, originals = fixture_history(tmp_path, 2)
    other = browser.preview([BrowserSelection(records[1].image_path, version_id=originals[1].version_id)])
    restricted = HistoryBrowser(browser.configuration, [records[0].image_path])
    forged = BrowserComparison((BrowserComparisonItem(records[0].image_path, other.items[0].preview),))
    before = records[1].sidecar_path.read_bytes()
    assert restricted.apply(forged, choices=choose_all(browser, other))[0].status == "held"
    assert records[1].sidecar_path.read_bytes() == before


def test_disabled_and_unknown_configurations_remain_visible_without_reads(tmp_path):
    browser, service, records, originals = fixture_history(tmp_path, 1)
    settings = browser.configuration.settings
    next(iter(settings.history_storage["bindings"].values()))["enabled"] = False
    disabled = HistoryBrowser(browser.configuration, [records[0].image_path])
    assert disabled.page().states[0].status == "disabled"
    settings.history_storage = {"schema_version": 999}
    held = HistoryBrowser(browser.configuration, [records[0].image_path])
    assert held.page().states[0].status == "needs_review"


def test_selection_and_comparison_budgets_fail_without_partial_authorization(tmp_path, monkeypatch):
    import core.history_browser as module
    browser, service, records, originals = fixture_history(tmp_path, 1)
    with pytest.raises(ValueError, match="1000"):
        HistoryBrowser(browser.configuration, (tmp_path / f"{index}.png" for index in range(1001)))
    selection = [BrowserSelection(records[0].image_path, version_id=originals[0].version_id)]
    with pytest.raises(InterruptedError): browser.preview(selection, cancelled=lambda: True)
    preview = browser.preview(selection)
    monkeypatch.setattr(module, "MAX_COMPARISON_TEXT_BYTES", 1)
    with pytest.raises(HistoryError, match="display budget"):
        browser.review_choices(preview, choices={})


@pytest.mark.parametrize("kind", ["record", "record_absence"])
def test_complete_record_and_explicit_absence_keep_honest_scope(tmp_path, kind):
    browser, service, records, originals = fixture_history(tmp_path, 1)
    versions = service.store.query(records[0].history_context.entity).versions
    target = originals[0] if kind == "record" else versions[-1]
    comparison = browser.preview([BrowserSelection(records[0].image_path, version_id=target.version_id, units=(RestoreUnit(kind),))])
    choices = choose_all(browser, comparison)
    review = browser.review_choices(comparison, choices=choices)
    assert review.ready, review.message
    assert browser.apply(comparison, choices=choices)[0].status == "complete"
    if kind == "record_absence":
        assert not records[0].sidecar_path.exists()
        assert records[0].image_path.exists()
    else:
        assert records[0].sidecar_path.read_bytes() == comparison.items[0].preview.items[0].historical


def test_later_overlap_requires_explicit_current_or_historical_choice(tmp_path):
    browser, service, records, originals = fixture_history(tmp_path, 1)
    record = records[0]
    record.history_context = service.context(record.image_path, operation_id="later-different-operation")
    record.annotation.plain_language = ["Later overlapping change"]
    record.save_sidecar(force=True)
    comparison = browser.preview([BrowserSelection(record.image_path, operation_id="selected-batch")])
    review = browser.review_choices(comparison, choices={})
    assert "overlapping" in review.rows[0].status
    assert not review.ready
    current = browser.review_choices(comparison, choices=choose_all(browser, comparison, "current"))
    assert current.rows[0].proposed == current.rows[0].current
    historical = browser.review_choices(comparison, choices=choose_all(browser, comparison))
    assert historical.ready
    assert historical.rows[0].proposed == historical.rows[0].historical


def test_missing_journal_is_not_reported_as_an_unrecorded_image(tmp_path):
    browser, service, _, _ = fixture_history(tmp_path, 1)
    service.store.journal.path.unlink()
    page = browser.page()
    assert page.states[0].status == "missing"
    assert "index is not authority" in page.states[0].message


def test_corrupt_journal_is_explicit_and_not_repaired_by_browse(tmp_path):
    browser, service, _, _ = fixture_history(tmp_path, 1)
    raw = service.store.journal.path.read_bytes()
    changed = raw.replace(b'"test"', b'"evil"')
    assert changed != raw
    service.store.journal.path.write_bytes(changed)
    page = browser.page()
    assert page.states[0].status == "corrupt", page.states
    assert service.store.journal.path.read_bytes() == changed


def test_pending_recovery_has_exact_editor_route_without_reconciling(tmp_path, monkeypatch):
    browser, service, records, _ = fixture_history(tmp_path, 1)
    record = records[0]
    before = record.sidecar_path.read_bytes()
    value = json.loads(before)
    value["plain_language"] = ["Unpublished synthetic intent"]
    service.store.prepare(record.history_context.entity, before, json.dumps(value).encode(), operation_id="interrupted")
    journal = service.store.journal.path.read_bytes()
    monkeypatch.setattr(HistoryStore, "reconcile", lambda *a, **k: pytest.fail("preview repaired history"))
    page = browser.page()
    assert page.states[0].status == "needs_recovery"
    assert "exact image in its editor" in page.states[0].message
    assert service.store.journal.path.read_bytes() == journal
    assert record.sidecar_path.read_bytes() == before


def test_disk_retirement_blocks_explicit_index_update_without_cache_write(tmp_path):
    browser, service, records, _ = fixture_history(tmp_path, 1)
    service.store.index_path.unlink()
    path = browser.configuration.settings_path
    payload = json.loads(path.read_bytes())
    next(iter(payload["history_storage"]["bindings"].values()))["enabled"] = False
    path.write_text(json.dumps(payload), encoding="utf-8")
    journal = service.store.journal.path.read_bytes()
    with pytest.raises(ValueError, match="authority is unavailable or changed"):
        browser.update_index(records[0].image_path)
    assert not service.store.index_path.exists()
    assert service.store.journal.path.read_bytes() == journal


def test_disk_retirement_holds_page_and_preview_before_mutating_cache_api(tmp_path, monkeypatch):
    browser, service, records, originals = fixture_history(tmp_path, 1)
    path = browser.configuration.settings_path
    payload = json.loads(path.read_bytes())
    next(iter(payload["history_storage"]["bindings"].values()))["enabled"] = False
    path.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(HistoryStore, "query", lambda *a, **k: pytest.fail("retired authority reached cache publisher"))
    assert browser.page().states[0].status == "held"
    with pytest.raises(ValueError, match="authority is unavailable or changed"):
        browser.preview([BrowserSelection(records[0].image_path, version_id=originals[0].version_id)])
