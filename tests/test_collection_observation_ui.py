"""Explicit current-state review preserves native bytes and unsaved UI drafts."""
import json
import time
from threading import Event
from types import SimpleNamespace

from PySide6.QtWidgets import QWidget

from core.concept_groups import ConceptGroupStore
from core.history_configuration import HistoryConfigurationService
from qt_app.dataset_page import DatasetPage
from test_collection_history_browser import fixture_collection
from test_collection_history_ui import show
from test_history_versions_ui import jobs, settle


def gap(rig):
    off = ConceptGroupStore(rig.store.path)
    off.edit(rig.group["id"], "Saved while capture was Off", "Saved current description",
        expected_revision=off.snapshot()[1])


def parent_idle(scope, parent):
    deadline = time.monotonic() + 10
    while parent._pending is not None and time.monotonic() < deadline:
        scope.settle(2)
        time.sleep(.005)
    assert parent._pending is None


def test_observation_requires_explicit_full_state_confirmation_and_keeps_native_bytes(qt_test_scope, jobs, tmp_path):
    rig = fixture_collection(tmp_path)
    gap(rig)
    raw = rig.store.path.read_bytes()
    stamp = rig.store.path.stat().st_mtime_ns
    window = show(qt_test_scope, jobs, rig)
    panel = window.active_panel
    panel.observe_button.click(); settle(qt_test_scope, window)
    assert panel._observation.plan.mode == "gap"
    assert "missing interval" in panel.detail.toPlainText()
    assert not panel.record_button.isEnabled() and not panel.apply_button.isVisible()
    panel.record_observation()
    assert rig.browser.page().versions[0] == rig.original
    # Reload invalidates the comparison: explicitly review it again.
    panel.observe_button.click(); settle(qt_test_scope, window)
    panel.confirm_observation.setChecked(True)
    assert panel.record_button.isEnabled()
    panel.record_button.click(); settle(qt_test_scope, window)
    assert rig.store.path.read_bytes() == raw and rig.store.path.stat().st_mtime_ns == stamp
    assert rig.browser.page().versions[0].origin == "observed"
    assert panel.versions.topLevelItem(0).text(2) == "observed"
    assert panel.members.headerItem().text(0) == "Exact library / image"
    assert not panel.compare_button.isEnabled()
    assert "not reconstructed" in panel.status.text()
    assert not panel.record_button.isEnabled()


def test_dataset_observation_retains_dirty_editor_and_separate_save(qt_test_scope, jobs, tmp_path, monkeypatch):
    rig = fixture_collection(tmp_path)
    gap(rig)
    monkeypatch.setattr("qt_app.dataset_page.USER_DATA_DIR", rig.path.parent)
    page = QWidget()
    page.settings = rig.settings
    page.state = SimpleNamespace(jobs=jobs, history_configuration=HistoryConfigurationService(rig.settings, settings_path=rig.path))
    page.dataset = rig.dataset
    page.selected_paths = lambda: ()
    page._preview_collection_image = lambda _member: None
    page._notify_background_work_finished = lambda: None
    DatasetPage.open_concept_groups(page)
    parent = page._concept_group_dialog
    qt_test_scope.show(parent, size=(1040, 760)); parent_idle(qt_test_scope, parent)
    parent.name.setText("My unsaved draft")
    assert parent._details_dirty and not parent.history_button.isEnabled()
    assert parent.observe_history_button.isEnabled()
    raw = rig.store.path.read_bytes()
    parent.observe_history_button.click()
    window = parent._history_dialog
    settle(qt_test_scope, window)
    panel = window.active_panel
    assert panel.browser.observation_only and not panel.apply_button.isVisible()
    assert parent.name.text() == "My unsaved draft"
    panel.confirm_observation.setChecked(True)
    panel.record_button.click(); settle(qt_test_scope, window)
    assert rig.store.path.read_bytes() == raw
    window.reject(); qt_test_scope.settle(3)
    assert parent.name.text() == "My unsaved draft" and parent._details_dirty
    parent.save(); parent_idle(qt_test_scope, parent)
    assert rig.store.snapshot()[0]["groups"][rig.group["id"]]["name"] == "My unsaved draft"
    assert rig.browser.page().versions[0].origin == "save"
    parent.reject()


def test_large_observation_values_and_member_decisions_remain_bounded_and_inspectable(qt_test_scope, jobs, tmp_path):
    rig = fixture_collection(tmp_path)
    payload = json.loads(rig.store.path.read_bytes())
    group = payload["groups"][rig.group["id"]]
    group["future"] = "BEGIN-" + "synthetic " * 1200 + "-END"
    group["members"] = [{**rig.row, "relative_path": f"image-{index}.png"} for index in range(105)]
    rig.store.path.write_text(json.dumps(payload), encoding="utf-8")
    window = show(qt_test_scope, jobs, rig)
    panel = window.active_panel
    panel.observe_button.click(); settle(qt_test_scope, window)
    assert panel.members.topLevelItemCount() == 100 and panel.next_observation.isEnabled()
    item = next(panel.members.topLevelItem(index) for index in range(100)
        if panel.members.topLevelItem(index).text(0) == "other")
    assert len(item.toolTip(2)) < 4400 and "SHA-256" in item.toolTip(2)
    panel.members.setCurrentItem(item)
    assert len(panel.detail.toPlainText()) < 8500 and "BEGIN-" in panel.detail.toPlainText()
    assert panel.next_value.isEnabled()
    panel.next_value.click()
    assert panel._value_offset == 4096 and "BEGIN-" not in panel.detail.toPlainText()
    panel.next_observation.click()
    assert panel.members.topLevelItemCount() == 6 and not panel.next_observation.isEnabled()
    assert not panel.next_value.isVisible()
    assert not panel.record_button.isEnabled()


def test_cancel_after_observation_append_delivers_durable_result_and_drains_close(qt_test_scope, jobs, tmp_path):
    rig = fixture_collection(tmp_path); gap(rig)
    window = show(qt_test_scope, jobs, rig)
    panel = window.active_panel
    panel.observe_button.click(); settle(qt_test_scope, window)
    original = rig.browser.confirm_observation
    appended, release = Event(), Event()
    delivered = []
    window.restorationFinished.connect(delivered.append)
    def blocked(*args, **kwargs):
        result = original(*args, **kwargs)
        appended.set()
        assert release.wait(5)
        return result
    rig.browser.confirm_observation = blocked
    panel.confirm_observation.setChecked(True)
    panel.record_button.click()
    try:
        assert appended.wait(3)
        window.reject()
        assert window.isVisible()
    finally:
        release.set()
    settle(qt_test_scope, window); qt_test_scope.settle(3)
    assert delivered and delivered[0][0].status == "observed"
    assert not window.isVisible()
