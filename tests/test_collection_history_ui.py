"""Connected synthetic Collection history selection, drafts and retained jobs."""
from threading import Event
import time
from types import SimpleNamespace

from PySide6.QtCore import Qt

from qt_app.collection_history_panel import CollectionHistoryPanel
from qt_app.history_workspace_dialog import HistoryWorkspaceDialog
from test_collection_history_browser import fixture_collection
from test_history_versions_ui import jobs, settle


def show(scope, jobs, rig):
    window = HistoryWorkspaceDialog(jobs, domains=(("collections", "Training Collection",
        lambda jobs, parent: CollectionHistoryPanel(rig.browser, jobs, parent)),))
    scope.show(window, size=(1540, 930))
    settle(scope, window)
    return window


def select_version(scope, window, version):
    panel = window.active_panel
    scope.settle(3)
    assert window._window_status_footer.context_summary.isVisibleTo(window)
    assert panel.status.text() in window._window_status_footer.context_summary.toolTip()
    for index in range(panel.versions.topLevelItemCount()):
        item = panel.versions.topLevelItem(index)
        if item.data(0, Qt.UserRole) == version:
            panel.versions.setCurrentItem(item)
            settle(scope, window)
            return
    raise AssertionError("exact version not present")


def test_collection_exact_description_conflict_restore_and_invalidation(qt_test_scope, jobs, tmp_path):
    rig = fixture_collection(tmp_path)
    rig.store.edit(rig.group["id"], "Later name", "Later description", expected_revision=rig.store.snapshot()[1])
    window = show(qt_test_scope, jobs, rig)
    panel = window.active_panel
    assert not panel.apply_button.isEnabled() and not panel.compare_button.isEnabled()
    select_version(qt_test_scope, window, rig.original)
    panel.fields["description"].setChecked(True)
    panel.compare_button.click(); settle(qt_test_scope, window)
    assert "Later description" in panel.detail.toPlainText()
    assert "Original description" in panel.detail.toPlainText()
    assert not panel.apply_button.isEnabled()
    qt_test_scope.settle(3)
    footer = window._window_status_footer
    assert "Restoration is held" in footer.context_summary.text()
    assert panel.status.text() in footer.context_summary.toolTip()
    footer.details_button.click()
    qt_test_scope.settle(3)
    assert panel.status.isVisibleTo(window)
    footer.details_button.click()
    panel.overwrite.setChecked(True)
    assert panel._comparison is None
    panel.compare_button.click(); settle(qt_test_scope, window)
    assert panel.apply_button.isEnabled()
    panel.apply_button.click(); settle(qt_test_scope, window)
    current = rig.store.snapshot()[0]["groups"][rig.group["id"]]
    assert current["name"] == "Later name" and current["description"] == "Original description"
    assert not panel.apply_button.isEnabled()


def test_current_only_members_display_historical_absence_and_restore(qt_test_scope, jobs, tmp_path):
    rig = fixture_collection(tmp_path)
    rig.store.add_members(rig.group["id"], (rig.row,), expected_revision=rig.store.snapshot()[1])
    window = show(qt_test_scope, jobs, rig)
    panel = window.active_panel
    select_version(qt_test_scope, window, rig.original)
    assert panel.members.topLevelItemCount() == 1
    item = panel.members.topLevelItem(0)
    assert "absent" in item.text(1) and "active" in item.text(2)
    item.setCheckState(0, Qt.Checked)
    panel.overwrite.setChecked(True)
    panel.compare_button.click(); settle(qt_test_scope, window)
    assert panel.apply_button.isEnabled(), panel.status.text()
    panel.apply_button.click(); settle(qt_test_scope, window)
    assert not rig.store.snapshot()[0]["groups"][rig.group["id"]]["members"]


def test_rule_restore_requires_explicit_review_of_membership_companions(qt_test_scope, jobs, tmp_path, monkeypatch):
    from core.collection_rules import normalize_collection_rules
    from test_collection_history import rule_preview

    rig = fixture_collection(tmp_path)
    monkeypatch.setattr("core.collection_rules.rule_preview_is_current", lambda *_args: True)
    rules = normalize_collection_rules({"schema_version": 1, "library_ids": ["synthetic"], "match_mode": "all",
        "include_tags": ["blue"], "exclude_tags": [], "include_words": [], "exclude_words": []})
    rig.store.apply_rule_update(rule_preview(rig.group, rules, [rig.row]), rig.dataset,
        expected_revision=rig.store.snapshot()[1])
    window = show(qt_test_scope, jobs, rig)
    panel = window.active_panel
    select_version(qt_test_scope, window, rig.original)
    panel.fields["rules"].setChecked(True)
    panel.overwrite.setChecked(True)
    panel.compare_button.click(); settle(qt_test_scope, window)
    assert len(panel._comparison.plan.companions) == 1
    assert not panel.apply_button.isEnabled()
    panel.show_companions()
    assert "automatic rule" in panel.detail.toPlainText() and "manually selected" in panel.detail.toPlainText()
    panel.confirm_rules.setChecked(True)
    assert panel.apply_button.isEnabled()
    panel.apply_button.click(); settle(qt_test_scope, window)
    saved = rig.store.snapshot()[0]["groups"][rig.group["id"]]
    assert "rules" not in saved and "membership_source" not in saved["members"][0]
    assert rig.image.read_bytes() == b"synthetic collection image"


def test_scope_changed_after_comparison_preserves_current_collection(qt_test_scope, jobs, tmp_path):
    rig = fixture_collection(tmp_path)
    rig.store.edit(rig.group["id"], "Later", "Later", expected_revision=rig.store.snapshot()[1])
    window = show(qt_test_scope, jobs, rig)
    panel = window.active_panel
    select_version(qt_test_scope, window, rig.original)
    panel.fields["name"].setChecked(True)
    panel.overwrite.setChecked(True)
    panel.compare_button.click(); settle(qt_test_scope, window)
    before = rig.store.path.read_bytes()
    rig.browser.scope_current = lambda: False
    panel.apply_button.click(); settle(qt_test_scope, window)
    assert "scope changed" in panel.status.text()
    assert rig.store.path.read_bytes() == before


def test_collection_parent_keeps_drafts_and_waits_for_history_close(qt_test_scope, jobs, tmp_path):
    from qt_app.concept_group_dialog import ConceptGroupDialog
    rig = fixture_collection(tmp_path)
    opened = []
    def opener(_group, callback):
        window = show(qt_test_scope, jobs, rig)
        window.restorationFinished.connect(callback)
        opened.append(window)
        return window
    dialog = ConceptGroupDialog(jobs, rig.store, rig.dataset, history_opener=opener)
    qt_test_scope.show(dialog, size=(1040, 760))
    def parent_idle():
        deadline = time.monotonic() + 8
        while dialog._pending is not None and time.monotonic() < deadline:
            qt_test_scope.settle(2)
            time.sleep(.005)
        assert dialog._pending is None
    parent_idle()
    dialog.name.setText("Unsaved draft")
    assert not dialog.history_button.isEnabled()
    dialog.open_history()
    assert not opened and dialog.name.text() == "Unsaved draft"
    dialog.reload(); parent_idle()
    dialog.history_button.click()
    assert len(opened) == 1 and not dialog.name.isEnabled()
    panel = opened[0].active_panel
    started, release = Event(), Event()
    original = rig.browser.page
    def blocked(*args, **kwargs):
        started.set()
        assert release.wait(5)
        return original(*args, **kwargs)
    rig.browser.page = blocked
    panel.load(reset=True)
    try:
        assert started.wait(2)
        assert dialog.has_active_background_work()
        dialog.reject()
        assert not dialog._closed
    finally:
        release.set()
    settle(qt_test_scope, opened[0])
    qt_test_scope.settle(3)
    assert dialog._closed and not dialog.isVisible()


def test_dataset_entry_shares_capture_and_browser_authority_then_reloads_restore(qt_test_scope, jobs, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QWidget
    from core.history_configuration import HistoryConfigurationService
    from qt_app.dataset_page import DatasetPage
    rig = fixture_collection(tmp_path)
    rig.store.edit(rig.group["id"], "Later name", "Later description", expected_revision=rig.store.snapshot()[1])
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
    qt_test_scope.show(parent, size=(1040, 760))
    def parent_idle():
        deadline = time.monotonic() + 8
        while parent._pending is not None and time.monotonic() < deadline:
            qt_test_scope.settle(2)
            time.sleep(.005)
        assert parent._pending is None
    parent_idle()
    parent.history_button.click()
    window = parent._history_dialog
    settle(qt_test_scope, window)
    assert window.active_panel.browser.configuration is parent.store.history_factory.configuration
    assert window in page._history_dialogs
    select_version(qt_test_scope, window, rig.original)
    panel = window.active_panel
    panel.fields["description"].setChecked(True)
    panel.overwrite.setChecked(True)
    panel.compare_button.click(); settle(qt_test_scope, window)
    panel.apply_button.click(); settle(qt_test_scope, window)
    window.reject()
    parent_idle()
    assert parent.name.text() == "Later name"
    assert parent.description.toPlainText() == "Original description"
    assert not parent._details_dirty and not parent._rules_dirty
    assert not page._history_dialogs
    parent.reject()
