from threading import Event, get_ident
import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from core.background_jobs import BackgroundJobManager
from core.history_browser import HistoryBrowser
from core.history_configuration import HistoryConfigurationService
from core.settings import AppSettings
from qt_app.history_versions_dialog import HistoryVersionsDialog, comparison_label, comparison_value_text, MAX_VALUE_TEXT
from test_history_browser import fixture_history


@pytest.fixture
def jobs():
    manager = BackgroundJobManager()
    yield manager
    manager.shutdown()


def settle(scope, dialog, seconds=8):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        scope.settle(2)
        if dialog._task is None: return
        time.sleep(.005)
    assert dialog._task is None, "History dialog worker did not finish"


def show(scope, jobs, browser):
    dialog = HistoryVersionsDialog(browser, jobs)
    scope.show(dialog, size=(1520, 920))
    settle(scope, dialog)
    return dialog


def select_operation(dialog, operation="selected-batch", image_index=0):
    for index in range(dialog.changes.topLevelItemCount()):
        group = dialog.changes.topLevelItem(index)
        if operation in group.toolTip(0):
            group.child(image_index).setCheckState(0, Qt.Checked)
            return
    pytest.fail("Exact operation was not shown")


def test_unconfigured_selection_shows_guidance_without_enrollment(qt_test_scope, jobs, tmp_path):
    settings = AppSettings(ingest_directory=str(tmp_path / "incoming"))
    browser = HistoryBrowser(HistoryConfigurationService(settings), [tmp_path / "incoming" / "a.png"])
    dialog = show(qt_test_scope, jobs, browser)
    assert dialog.empty.isVisible()
    assert dialog.changes.topLevelItem(0).text(1) == "Not Configured"
    assert not dialog.apply_button.isEnabled()
    assert not dialog.compare_button.isEnabled()
    assert settings.history_storage == {}
    assert "Partial scope" in dialog.counts.text()


def test_exact_operation_compare_explicit_choice_review_and_restore(qt_test_scope, jobs, tmp_path):
    browser, service, records, originals = fixture_history(tmp_path)
    targeted = HistoryBrowser(browser.configuration, [row.image_path for row in records], operation_target="selected-batch")
    dialog = show(qt_test_scope, jobs, targeted)
    assert "selected-batch" in dialog.scope.text()
    assert not dialog.versions.topLevelItem(0).flags() & Qt.ItemIsUserCheckable
    select_operation(dialog)
    assert len(dialog._selected) == 1
    dialog.compare_button.click()
    settle(qt_test_scope, dialog)
    assert dialog.comparison.rowCount() == 1, dialog.status.text()
    assert dialog.comparison.item(0, 1).text() == "Descriptions"
    assert dialog.comparison.item(0, 3).text() == "Original description"
    dialog.comparison.setCurrentCell(0, 0)
    assert "Original description" in dialog.detail.toPlainText()
    assert "plain_language" not in dialog.detail.toPlainText()
    assert not dialog.apply_button.isEnabled()
    assert dialog.comparison.item(0, 4).text() == dialog.comparison.item(0, 5).text()
    combo = dialog.comparison.cellWidget(0, 6)
    combo.setCurrentIndex(combo.findData("historical"))
    assert not dialog.apply_button.isEnabled()
    dialog.review_choices.click()
    settle(qt_test_scope, dialog)
    assert dialog.apply_button.isEnabled(), dialog.status.text()
    assert dialog.comparison.item(0, 3).text() == dialog.comparison.item(0, 5).text()
    dialog.apply_button.click()
    settle(qt_test_scope, dialog)
    assert "complete: 1" in dialog.status.text(), dialog.status.text()
    assert not dialog.apply_button.isEnabled()
    from core.image_record import ImageRecord
    assert ImageRecord(records[0].image_path).caption == ["Original description"]
    assert ImageRecord(records[1].image_path).caption == ["Newer description"]


@pytest.mark.parametrize("raw,unit,expected", [
    ('{"plain_language":["First description","Second description"]}', "descriptions", "First description\nSecond description"),
    ('{}', "descriptions", "Missing (not recorded)"),
    ('{"plain_language":null}', "descriptions", "None"),
    ('{"plain_language":[]}', "descriptions", "No entries"),
    ('{"plain_language":""}', "descriptions", "Empty text"),
    ('[false,null]', "review", "Missing (not recorded)"),
    ('[true,null]', "review", "None"),
    ('null', "record_absence", "No saved Image Knowledge (record absent)"),
    ('null', "characters:person-1", "Missing (not recorded)"),
])
def test_human_comparison_preserves_missing_none_and_empty_distinctions(raw, unit, expected):
    assert comparison_value_text(raw, unit) == expected
    assert comparison_label("tags:blue sky") == "Tags: blue sky"
    assert comparison_label("contexts:scene-1") == "Image contexts: scene-1"
    assert comparison_label("absence:cat") == "Confirmed absences: cat"


def test_comparison_formatter_bounds_large_or_deep_values():
    import json
    long_value = comparison_value_text(json.dumps({"plain_language": ["x" * 20000] * 200}), "descriptions")
    assert len(long_value) <= MAX_VALUE_TEXT + 40
    assert "more in exact saved data" in long_value
    assert "exact saved data" in comparison_value_text("[" * 2000 + "null" + "]" * 2000, "record")


def test_exact_comparison_retains_unknown_fields_without_changing_choices(qt_test_scope, jobs, tmp_path):
    import json
    from core.history_browser import BrowserChoiceReview, BrowserComparisonRow
    browser, _, _, _ = fixture_history(tmp_path, 1)
    dialog = show(qt_test_scope, jobs, browser)
    raw = json.dumps({"plain_language": ["Readable description"], "future_field": {"strange_key": [None, False, "untouched"]}})
    row = BrowserComparisonRow(browser.members[0].image, "record", "entity:record", raw, raw, raw, False, "Unchanged")
    dialog.render_choice_review(BrowserChoiceReview((row,), False, "Current data stays unchanged."))
    dialog.comparison.setCurrentCell(0, 0)
    assert "Descriptions: Readable description" in dialog.detail.toPlainText()
    assert "future_field" not in dialog.detail.toPlainText()
    dialog.exact_data.setChecked(True)
    assert raw in dialog.detail.toPlainText()
    assert "future_field" in dialog.detail.toPlainText() and "strange_key" in dialog.detail.toPlainText()
    assert dialog._choice_rows[0].historical == raw
    assert dialog._choices == {}
    assert not dialog.apply_button.isEnabled()
    dialog.exact_data.setChecked(False)
    assert "future_field" not in dialog.detail.toPlainText()


def test_change_choice_invalidates_apply_and_updates_proposed_current(qt_test_scope, jobs, tmp_path):
    browser, _, _, _ = fixture_history(tmp_path, 1)
    dialog = show(qt_test_scope, jobs, browser)
    select_operation(dialog)
    dialog.compare_button.click()
    settle(qt_test_scope, dialog)
    combo = dialog.comparison.cellWidget(0, 6)
    combo.setCurrentIndex(combo.findData("historical"))
    dialog.review_choices.click(); settle(qt_test_scope, dialog)
    assert dialog.apply_button.isEnabled()
    combo = dialog.comparison.cellWidget(0, 6)
    combo.setCurrentIndex(combo.findData("current"))
    assert not dialog.apply_button.isEnabled()
    dialog.review_choices.click(); settle(qt_test_scope, dialog)
    assert not dialog.apply_button.isEnabled()
    assert dialog.comparison.item(0, 4).text() == dialog.comparison.item(0, 5).text()


def test_selection_survives_pages_and_one_image_has_one_target(qt_test_scope, jobs, tmp_path, monkeypatch):
    browser, _, _, _ = fixture_history(tmp_path, 2)
    original = browser.page
    monkeypatch.setattr(browser, "page", lambda *args, **kwargs: original(*args, limit=1, **kwargs))
    dialog = show(qt_test_scope, jobs, browser)
    assert dialog.next_page.isEnabled()
    select_operation(dialog)
    chosen = dict(dialog._selected)
    dialog.next_page.click(); settle(qt_test_scope, dialog)
    assert dialog._selected == chosen
    assert "Partial scope" in dialog.counts.text()
    dialog.tabs.setCurrentIndex(1); settle(qt_test_scope, dialog)
    first = dialog.versions.topLevelItem(0)
    first.setCheckState(0, Qt.Checked)
    assert len(dialog._selected) == 1
    assert next(iter(dialog._selected.values())).version_id
    dialog.clear_selection.click()
    assert not dialog._selected


def test_target_signal_keeps_emitting_item_alive_until_delivery_finishes(qt_test_scope, jobs, tmp_path):
    browser, _, _, _ = fixture_history(tmp_path, 1)
    dialog = show(qt_test_scope, jobs, browser)
    seen = []
    dialog.changes.itemChanged.connect(lambda item, column: seen.append(item.text(column)))
    select_operation(dialog)
    assert seen and "synthetic-0.png" in seen[0]
    qt_test_scope.settle(2)
    assert len(dialog._selected) == 1


def test_index_pending_uses_explicit_update_then_reload(qt_test_scope, jobs, tmp_path):
    browser, service, records, _ = fixture_history(tmp_path, 1)
    service.store.index_path.unlink()
    dialog = show(qt_test_scope, jobs, browser)
    assert dialog.changes.topLevelItem(0).text(1) == "Not Loaded"
    assert not service.store.index_path.exists()
    dialog.changes.setCurrentItem(dialog.changes.topLevelItem(0))
    assert dialog.index_button.isEnabled()
    dialog.index_button.click(); settle(qt_test_scope, dialog)
    assert "Index is ready" in dialog.status.text()
    dialog.refresh.click(); settle(qt_test_scope, dialog)
    assert dialog._records


def test_background_job_close_waits_for_cancellation_without_detaching(qt_test_scope, jobs, tmp_path, monkeypatch):
    browser, _, _, _ = fixture_history(tmp_path, 1)
    entered = Event()
    worker_threads = []
    def blocked(*args, cancelled, **kwargs):
        worker_threads.append(get_ident())
        entered.set()
        while not cancelled(): time.sleep(.005)
        raise InterruptedError("Cancelled")
    monkeypatch.setattr(browser, "page", blocked)
    dialog = HistoryVersionsDialog(browser, jobs)
    qt_test_scope.show(dialog, size=(1520, 920))
    for _ in range(100):
        qt_test_scope.settle(2)
        if entered.is_set(): break
    assert entered.is_set()
    assert worker_threads[0] != get_ident()
    assert dialog._task is not None
    dialog.reject()
    assert dialog._closing
    settle(qt_test_scope, dialog)
    assert not dialog.isVisible()


def test_restore_failure_retains_exact_target_and_shows_held(qt_test_scope, jobs, tmp_path):
    import json
    browser, _, records, _ = fixture_history(tmp_path, 1)
    dialog = show(qt_test_scope, jobs, browser)
    select_operation(dialog)
    dialog.compare_button.click(); settle(qt_test_scope, dialog)
    combo = dialog.comparison.cellWidget(0, 6)
    combo.setCurrentIndex(combo.findData("historical"))
    dialog.review_choices.click(); settle(qt_test_scope, dialog)
    path = browser.configuration.settings_path
    payload = json.loads(path.read_bytes())
    next(iter(payload["history_storage"]["bindings"].values()))["enabled"] = False
    path.write_text(json.dumps(payload), encoding="utf-8")
    before = records[0].sidecar_path.read_bytes()
    selected = dict(dialog._selected)
    dialog.apply_button.click(); settle(qt_test_scope, dialog)
    assert "held: 1" in dialog.status.text()
    assert dialog._selected == selected
    assert records[0].sidecar_path.read_bytes() == before


def test_pending_recovery_dispatches_only_exact_selected_image(qt_test_scope, jobs, tmp_path):
    import json
    browser, service, records, _ = fixture_history(tmp_path, 1)
    record = records[0]
    raw = record.sidecar_path.read_bytes()
    changed = json.loads(raw)
    changed["plain_language"] = ["Pending synthetic write"]
    service.store.prepare(record.history_context.entity, raw, json.dumps(changed).encode(), operation_id="pending")
    opened = []
    dialog = HistoryVersionsDialog(browser, jobs, recovery_handler=opened.append)
    qt_test_scope.show(dialog, size=(1520, 920)); settle(qt_test_scope, dialog)
    item = dialog.changes.topLevelItem(0)
    assert item.text(1) == "Needs Recovery"
    dialog.changes.setCurrentItem(item)
    assert dialog.recovery_button.isEnabled()
    dialog.recovery_button.click()
    assert opened == [record.image_path]
    assert not dialog.apply_button.isEnabled()


def test_unsupported_saved_schema_is_read_only_in_browser(qt_test_scope, jobs, tmp_path):
    import json
    browser, service, records, _ = fixture_history(tmp_path, 1)
    record = records[0]
    future = json.loads(record.sidecar_path.read_bytes())
    future["schema_version"] = 999
    raw = json.dumps(future).encode()
    context = service.context(record.image_path, operation_id="future-record")
    context.write(record.image_path, raw, lambda: record.sidecar_path.write_bytes(raw))
    dialog = show(qt_test_scope, jobs, browser)
    item = dialog.versions.topLevelItem(0)
    assert "Unsupported saved schema" in item.text(3)
    assert not item.flags() & Qt.ItemIsUserCheckable
