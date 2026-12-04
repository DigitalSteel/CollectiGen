"""Synthetic multi-domain history selection and retained Qt job lifetime."""
from threading import Event
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt

from core.background_jobs import BackgroundJobManager
from qt_app.history_domain_panel import OrganizationHistoryPanel
from qt_app.history_workspace_dialog import HistoryWorkspaceDialog
from test_history_browser import fixture_history
from test_history_domains import fixture_browser
from test_history_versions_ui import settle


@pytest.fixture
def jobs():
    manager = BackgroundJobManager()
    yield manager
    manager.shutdown()


def show(qt_test_scope, jobs, browser, *, image=None):
    window = HistoryWorkspaceDialog(jobs, image_browser=image,
        domains=(("organization", "File organization", lambda jobs, parent: OrganizationHistoryPanel(browser, jobs, parent)),),
        initial_domain="organization")
    qt_test_scope.show(window, size=(1540, 930))
    settle(qt_test_scope, window)
    return window


def select(panel, index=0):
    panel.tree.topLevelItem(index).setCheckState(0, Qt.Checked)


def test_selected_family_compare_confirm_apply_and_signal(qt_test_scope, jobs, tmp_path):
    browser, rows, calls = fixture_browser(tmp_path, boundary=True)
    window = show(qt_test_scope, jobs, browser)
    panel = window.active_panel
    qt_test_scope.settle(3)
    assert window._window_status_footer.context_summary.isVisibleTo(window)
    assert panel.status.text() in window._window_status_footer.context_summary.toolTip()
    results = []
    window.restorationFinished.connect(results.append)
    select(panel)
    qt_test_scope.settle(2)
    panel.compare_button.click()
    settle(qt_test_scope, window)
    assert panel.table.rowCount() == 1
    assert "Later saved data preserved" in panel.table.item(0, 4).text()
    assert not panel.apply_button.isEnabled()
    assert not panel.confirm.isHidden()
    panel.confirm.setChecked(True)
    assert panel.apply_button.isEnabled()
    panel.apply_button.click()
    settle(qt_test_scope, window)
    assert calls == [rows[0].operation_id]
    assert results[0][0].status == "complete"
    assert "inverse-operation-1" in panel.detail.toPlainText()
    assert not panel.apply_button.isEnabled()


def test_copy_only_comparison_names_recycle_and_mixed_selection_resets_label(qt_test_scope, jobs, tmp_path):
    browser, _, calls = fixture_browser(tmp_path, boundary=True, first_kind="copy")
    window = show(qt_test_scope, jobs, browser)
    panel = window.active_panel
    select(panel)
    qt_test_scope.settle(2)
    panel.compare_button.click()
    settle(qt_test_scope, window)
    assert panel.apply_button.text() == "Move Copies to Recycle"
    assert "moving these copies to Recycle" in panel.confirm.text()
    assert "Review the copied family and its Recycle destination" in panel.detail.toPlainText()
    assert "The originals stay in place." in panel.status.text()
    assert not panel.apply_button.isEnabled()
    panel.confirm.setChecked(True)
    assert panel.apply_button.isEnabled()
    select(panel, 1)
    qt_test_scope.settle(2)
    assert panel.apply_button.text() == "Restore Selected Locations"
    assert "destination roles" in panel.confirm.text()
    assert not panel.apply_button.isEnabled()
    panel.compare_button.click()
    settle(qt_test_scope, window)
    assert panel.apply_button.text() == "Restore Selected Locations"
    assert "Review this exact privacy boundary." in panel.detail.toPlainText()
    assert not panel.apply_button.isEnabled()
    assert not calls


def test_domain_switch_invalidates_preview_preserves_exact_selections(qt_test_scope, jobs, tmp_path):
    (tmp_path / "images").mkdir()
    image, _, _, _ = fixture_history(tmp_path / "images")
    browser, rows, calls = fixture_browser(tmp_path / "organization")
    window = show(qt_test_scope, jobs, browser, image=image)
    panel = window.active_panel
    select(panel)
    qt_test_scope.settle(2)
    panel.compare_button.click()
    settle(qt_test_scope, window)
    assert panel.apply_button.isEnabled()
    window.domain.setCurrentIndex(window.domain.findData("image_knowledge"))
    settle(qt_test_scope, window)
    assert window.active_panel.browser is image
    assert window.active_panel.window() is window
    window.domain.setCurrentIndex(window.domain.findData("organization"))
    assert panel._comparison is None and not panel.apply_button.isEnabled()
    assert tuple(panel._selected.values()) == (rows[0],)
    assert not calls


def test_busy_domain_cannot_switch_and_close_drains_work(qt_test_scope, jobs, tmp_path):
    browser, rows, calls = fixture_browser(tmp_path)
    (tmp_path / "images").mkdir()
    image, _, _, _ = fixture_history(tmp_path / "images")
    window = show(qt_test_scope, jobs, browser, image=image)
    panel = window.active_panel
    started, release = Event(), Event()
    original = browser.page
    def blocked(*args, **kwargs):
        started.set()
        assert release.wait(5)
        return original(*args, **kwargs)
    browser.page = blocked
    finished = []
    window.finished.connect(finished.append)
    panel.load(reset=True)
    try:
        assert started.wait(2)
        assert not window.domain.isEnabled()
        window.domain.setCurrentIndex(window.domain.findData("image_knowledge"))
        assert window.domain.currentData() == "organization"
        window.reject()
        assert window.isVisible() and window._task is not None
    finally:
        release.set()
    settle(qt_test_scope, window)
    qt_test_scope.settle(3)
    assert not window.isVisible() and len(finished) == 1
    assert not calls


def test_embedded_image_close_closes_workspace_once(qt_test_scope, jobs, tmp_path):
    (tmp_path / "images").mkdir()
    image, _, _, _ = fixture_history(tmp_path / "images")
    window = HistoryWorkspaceDialog(jobs, image_browser=image)
    qt_test_scope.show(window, size=(1540, 930))
    settle(qt_test_scope, window)
    finished = []
    window.finished.connect(finished.append)
    window.active_panel.reject()
    qt_test_scope.settle(2)
    assert not window.isVisible() and len(finished) == 1


def test_newer_target_for_same_family_unchecks_older_operation(qt_test_scope, jobs, tmp_path):
    from dataclasses import replace
    from core.organization_history import OrganizationHistoryPage
    browser, rows, calls = fixture_browser(tmp_path)
    later = replace(rows[0], operation_id="later-operation")
    browser.service.query = lambda **kwargs: OrganizationHistoryPage((rows[0], later), None)
    window = show(qt_test_scope, jobs, browser)
    panel = window.active_panel
    select(panel, 0)
    qt_test_scope.settle(2)
    select(panel, 1)
    qt_test_scope.settle(2)
    assert tuple(panel._selected.values()) == (later,)
    assert panel.tree.topLevelItem(0).checkState(0) == Qt.Unchecked
    assert not calls
