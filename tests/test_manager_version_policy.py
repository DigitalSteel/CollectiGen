from pathlib import Path

import pytest

from core import manager_version_policy as policy


@pytest.mark.parametrize('component', [
    'collectigen.suite-manager', 'collectigen.generate', 'collectigen.train',
    'collectigen.media-organizer', 'collectigen.tag-encyclopedia',
])
def test_exact_hold_is_scoped_and_survives_reopen(tmp_path, component):
    store = policy.VersionPolicyStore(tmp_path)
    assert store.read(component).allows_update
    store.pin(component, '0.10.0-alpha.1')
    reopened = policy.VersionPolicyStore(tmp_path)
    assert reopened.read(component).pin == '0.10.0-alpha.1'
    assert not reopened.read(component).allows_update
    for sibling in policy.COMPONENTS - {component}:
        assert reopened.read(sibling).allows_update
    reopened.unpin(component)
    assert store.read(component).allows_update


def test_invalid_policy_never_resumes_following(tmp_path):
    component = 'collectigen.train'
    store = policy.VersionPolicyStore(tmp_path)
    store.pin(component, '1.0.0')
    record, = Path(tmp_path).rglob('*.json')
    record.write_text('{', encoding='utf-8')
    assert not store.read(component).allows_update
    with pytest.raises(ValueError):
        store.unpin(component)
    assert record.read_text(encoding='utf-8') == '{'


def test_manager_stable_panel_keeps_staging_held_on_reopen(tmp_path):
    from types import SimpleNamespace
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from core.manager_update_service import ManagerUpdateService
    from suite_core.manager.update_review_ui import ManagerUpdateReviewPanel
    from tests.test_component_acquisition import FakeFeed, service

    app = QApplication.instance() or QApplication([])
    key = 'collectigen.suite-manager'
    policy.VersionPolicyStore(tmp_path).pin(key, '1.0.0')
    store = policy.VersionPolicyStore(tmp_path)
    updater = ManagerUpdateService(service(tmp_path, FakeFeed()), current_version='1.0.0', channel='stable')
    panel = ManagerUpdateReviewPanel(updater)
    panel.update_hold = lambda: store.read(key).update_hold
    panel.offer = SimpleNamespace(release=SimpleNamespace(software_version='1.1.0'))
    panel.render()
    panel.show()
    app.processEvents()
    try:
        assert '; stable channel\n' in panel.scope.text()
        assert panel.stage.isVisible() and not panel.stage.isEnabled()
        QTest.mouseClick(panel.stage, Qt.LeftButton)
        assert panel.future is None and not panel.request('stage')
        store.unpin(key)
        panel.render()
        assert panel.stage.isEnabled() and panel.future is None
    finally:
        panel.permit_close()
        panel.close()
        app.processEvents()


@pytest.mark.parametrize('component', sorted(policy.COMPONENTS))
def test_manage_versions_controls_pin_and_resume_without_checking(tmp_path, component):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from suite_core.manager.manage_versions_ui import ManageVersionsDialog, VersionRow

    app = QApplication.instance() or QApplication([])
    checks = []
    store = policy.VersionPolicyStore(tmp_path)
    def row(key):
        return VersionRow('1.0.0' if key == component else None, 'stable', '1.1.0',
                          'Signed offer', False, 'Review a supported reverse pair first.')
    dialog = ManageVersionsDialog(store, row, checks.append, lambda key: None)
    dialog.show()
    dialog.component.setCurrentIndex(dialog.component.findData(component))
    app.processEvents()
    assert 'Track: stable' in dialog.summary.text()
    QTest.mouseClick(dialog.pin, Qt.LeftButton)
    assert store.read(component).pin == '1.0.0'
    assert 'Pinned to 1.0.0' in dialog.summary.text()
    QTest.mouseClick(dialog.pin, Qt.LeftButton)
    assert store.read(component).allows_update and not checks
    QTest.mouseClick(dialog.check, Qt.LeftButton)
    assert checks == [component]
    dialog.close()


def test_applications_opens_manage_versions_without_check_or_unsupported_actions(tmp_path):
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from suite_core.manager.window import create_window, unconfigured

    app = QApplication.instance() or QApplication([])
    session = SimpleNamespace(state='ready', admitted=SimpleNamespace(layout=SimpleNamespace(data_root=tmp_path)))
    window = create_window(unconfigured(datetime.now(timezone.utc)), normal_entry_session=session)
    try:
        window.show()
        window.navigation.setCurrentRow(window.page_rows['Applications'])
        app.processEvents()
        assert window.manage_versions_button.isVisible()
        QTest.mouseClick(window.manage_versions_button, Qt.LeftButton)
        dialog = window.manage_versions_dialog
        assert dialog is not None and dialog.isVisible()
        assert {dialog.component.itemData(i) for i in range(dialog.component.count())} == policy.COMPONENTS
        for i in range(dialog.component.count()):
            dialog.component.setCurrentIndex(i)
            assert 'No managed update route in this build' in dialog.summary.text()
            assert not dialog.pin.isEnabled() and not dialog.check.isEnabled() and not dialog.review.isEnabled()
        assert not (tmp_path / 'Manager' / 'version-policy').exists()
        dialog.close()
    finally:
        window.close()
        app.processEvents()


@pytest.mark.parametrize('component', sorted(policy.COMPONENTS - {'collectigen.suite-manager'}))
def test_component_panel_blocks_pin_and_keeps_offline_failure_retriable(tmp_path, component):
    from types import SimpleNamespace
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from suite_core.manager.encyclopedia_acquisition_ui import EncyclopediaAcquisitionPanel
    from suite_core.manager.organizer_acquisition_ui import OrganizerAcquisitionPanel
    from suite_core.manager.workflow_applications_ui import WorkflowAcquisitionPanel
    from suite_core.tests.test_encyclopedia_acquisition_ui import executor_scope, wait

    app = QApplication.instance() or QApplication([])
    store = policy.VersionPolicyStore(tmp_path)
    observations = []
    def offline(*, channel, should_cancel):
        observations.append(channel)
        raise OSError('fixture offline')
    selection = SimpleNamespace(version='1.0.0')
    service = SimpleNamespace(install_available=True, launch_available=False, native_owner=None, discover=offline)
    with executor_scope() as executor:
        if component in ('collectigen.generate', 'collectigen.train'):
            panel = WorkflowAcquisitionPanel(component, service, executor)
        elif component == 'collectigen.media-organizer':
            panel = OrganizerAcquisitionPanel(service, executor)
        else:
            panel = EncyclopediaAcquisitionPanel(service, executor)
        try:
            panel.installed = SimpleNamespace(selected=selection, pending=False, phase='healthy')
            panel.offer = SimpleNamespace(release=SimpleNamespace(software_version='1.1.0'))
            panel.update_hold = lambda: store.read(component).update_hold
            panel.resize(1000, 700)
            panel.show()
            store.pin(component, selection.version)
            panel.render()
            app.processEvents()
            assert panel.install.isVisible() and not panel.install.isEnabled()
            assert 'Pinned to 1.0.0' in panel.install.toolTip()
            QTest.mouseClick(panel.install, Qt.LeftButton)
            assert panel.future is None
            store.unpin(component)
            panel.render()
            assert panel.install.isEnabled()
            QTest.mouseClick(panel.refresh, Qt.LeftButton)
            wait(panel)
            assert observations == ['beta']
            assert panel.offer is None and panel.installed.selected is selection
            assert 'unchanged' in panel.status.text() and panel.refresh.isEnabled()
        finally:
            panel.close()
            app.processEvents()
