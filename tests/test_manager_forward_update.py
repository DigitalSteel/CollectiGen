"""Focused synthetic tests for opt-in follow-latest at a safe forward moment.

These are source tests. They use synthetic services, no network, no signed
package and no real installation. They do not constitute native acceptance of
an installed update.
"""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import manager_version_policy as policy
from core.manager_forward_update import (
    ADAPTER_DISABLED_REASON, SUPPORTED_ADAPTERS, AdapterState,
    adapter_state_for_panel, panel_supports_follow, safe_forward_opportunity,
)

MODULES = sorted(SUPPORTED_ADAPTERS)
COMPONENT = 'collectigen.media-organizer'


def _record(tmp_path):
    return next(Path(tmp_path).rglob('*.json'))


def test_follow_latest_defaults_to_manual_and_off(tmp_path):
    store = policy.VersionPolicyStore(tmp_path)
    assert store.read(COMPONENT) == policy.VersionPolicy()
    assert not store.read(COMPONENT).follows_latest
    assert 'Manual checks' in store.read(COMPONENT).preference_text
    decision = safe_forward_opportunity(store.read(COMPONENT), AdapterState('1.1.0', '1.0.0'))
    assert not decision.allowed and decision.reason == 'manual' and not decision.opted_in


def test_opt_in_persists_without_pinning(tmp_path):
    store = policy.VersionPolicyStore(tmp_path)
    store.set_follow_latest(COMPONENT, True)
    reopened = policy.VersionPolicyStore(tmp_path)
    saved = reopened.read(COMPONENT)
    assert saved.follow_latest and saved.pin is None and saved.follows_latest
    assert 'Following latest' in saved.preference_text
    record = json.loads(_record(tmp_path).read_text(encoding='utf-8'))
    assert record == {'schema': 2, 'component': COMPONENT, 'pin': None, 'follow_latest': True}


def test_schema_one_record_stays_manual_until_explicitly_changed(tmp_path):
    path = Path(tmp_path) / 'Manager' / 'version-policy' / (COMPONENT + '.json')
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({'schema': 1, 'component': COMPONENT, 'pin': None}),
                    encoding='utf-8')
    store = policy.VersionPolicyStore(tmp_path)
    assert store.read(COMPONENT).follow_latest is False
    assert not store.read(COMPONENT).follows_latest
    store.set_follow_latest(COMPONENT, True)
    assert store.read(COMPONENT).follow_latest is True


def test_exact_pin_wins_and_unpin_resumes_following(tmp_path):
    store = policy.VersionPolicyStore(tmp_path)
    store.set_follow_latest(COMPONENT, True)
    store.pin(COMPONENT, '1.0.0')
    pinned = store.read(COMPONENT)
    assert pinned.follow_latest and pinned.pin == '1.0.0' and not pinned.follows_latest
    assert not pinned.allows_update
    assert safe_forward_opportunity(pinned, AdapterState('1.1.0', '1.0.0')).reason == 'pinned'
    store.unpin(COMPONENT)
    assert store.read(COMPONENT).follows_latest


def test_invalid_follow_flag_never_resumes_following(tmp_path):
    path = Path(tmp_path) / 'Manager' / 'version-policy' / (COMPONENT + '.json')
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({'schema': 2, 'component': COMPONENT, 'pin': None,
                                'follow_latest': 'yes'}), encoding='utf-8')
    store = policy.VersionPolicyStore(tmp_path)
    assert not store.read(COMPONENT).readable
    assert not store.read(COMPONENT).follows_latest
    with pytest.raises(ValueError):
        store.set_follow_latest(COMPONENT, True)
    assert json.loads(path.read_text(encoding='utf-8'))['follow_latest'] == 'yes'


@pytest.mark.parametrize('state,reason', [
    (AdapterState(None, '1.0.0'), 'no-offer'),
    (AdapterState('1.1.0', None), 'first-install-manual'),
    (AdapterState('1.0.0', '1.0.0'), 'current'),
    (AdapterState('1.1.0', '1.0.0', busy=True), 'busy'),
    (AdapterState('1.1.0', '1.0.0', pending=True), 'setup-pending'),
    (AdapterState('1.1.0', '1.0.0', app_running=True), 'app-running'),
    (AdapterState('1.1.0', '1.0.0', supported=False), 'adapter-disabled'),
])
def test_denied_forward_reasons(state, reason):
    decision = safe_forward_opportunity(
        policy.VersionPolicy(follow_latest=True), state)
    assert not decision.allowed and decision.reason == reason and decision.opted_in


def test_safe_forward_is_allowed_for_an_idle_installed_module():
    decision = safe_forward_opportunity(
        policy.VersionPolicy(follow_latest=True), AdapterState('1.1.0', '1.0.0'))
    assert decision.allowed and decision.reason == 'safe-forward'
    assert '1.0.0 to 1.1.0' in decision.explanation


def test_manager_adapter_has_no_safe_hook():
    decision = safe_forward_opportunity(
        policy.VersionPolicy(follow_latest=True), AdapterState(None, None, supported=False))
    assert not decision.allowed and decision.reason == 'adapter-disabled'
    assert 'restart' in ADAPTER_DISABLED_REASON
    assert 'collectigen.suite-manager' not in SUPPORTED_ADAPTERS


def _bare_panel(**service):
    values = {'install_available': True, 'native_owner': None}
    values.update(service)
    return SimpleNamespace(service=SimpleNamespace(**values),
        installed=None, observation_stale=False, offer=None, close_held=False,
        recovery_only=False, publication_pending=False, closing=False)


def test_qualification_and_candidate_builds_stay_manual():
    assert panel_supports_follow(COMPONENT, _bare_panel())
    assert not panel_supports_follow(COMPONENT, _bare_panel(qualification_only=True))
    assert not panel_supports_follow(COMPONENT, _bare_panel(candidate_admission=object()))
    assert not panel_supports_follow(COMPONENT, _bare_panel(install_available=False))


class _Service:
    """Synthetic stock acquisition owner: records every call, no I/O."""

    install_available = True
    launch_available = False
    native_owner = None

    def __init__(self, calls, installed, component):
        self.calls, self.installed, self.component = calls, installed, component

    def discover(self, *, channel, should_cancel):
        self.calls.append(('discover', channel))
        return (self.offer(),)

    def offer(self):
        version = '1.1.0'
        return SimpleNamespace(
            release=SimpleNamespace(software_version=version,
                artifact=SimpleNamespace(size_bytes=2048, sha256='ab' * 32),
                key_id='synthetic-key',
                component_id=SimpleNamespace(value=self.component)),
            locator=None, release_notes='Synthetic notes.')

    def observe(self):
        self.calls.append(('observe',))
        return self.installed

    def review(self, offer, *, should_cancel):
        self.calls.append(('review', offer.release.software_version))
        return SimpleNamespace(offer=offer, installed=self.installed,
            destination=Path('C:/synthetic/Apps') / self.component / offer.release.software_version)

    def install(self, reviewed, *, confirmed, progress, should_cancel):
        self.calls.append(('install', confirmed))
        return SimpleNamespace(installed=self.installed, connection_saved=True,
            reason='Synthetic install finished.')


def _installed(version='1.0.0', phase='healthy', pending=False, connection_pending=False):
    return SimpleNamespace(selected=SimpleNamespace(version=version), phase=phase,
        pending=pending, connection_pending=connection_pending)


def _panel(tmp_path, component=COMPONENT, *, follow=None, installed=None, hook=True):
    from PySide6.QtWidgets import QApplication
    from suite_core.manager.encyclopedia_acquisition_ui import EncyclopediaAcquisitionPanel
    from suite_core.tests.test_encyclopedia_acquisition_ui import executor_scope

    app = QApplication.instance() or QApplication([])
    store = policy.VersionPolicyStore(tmp_path)
    calls = []
    service = _Service(calls, installed or _installed(), component)
    executor = executor_scope()
    owner = executor.__enter__()
    panel = EncyclopediaAcquisitionPanel(service, owner)
    panel.update_hold = lambda: store.read(component).update_hold
    if follow is not None:
        store.set_follow_latest(component, follow)
    if hook:
        panel.follow_opportunity = lambda: safe_forward_opportunity(
            store.read(component), adapter_state_for_panel(panel, component))
    panel.resize(900, 700)
    panel.show()
    return app, store, calls, panel, executor


def _close(panel, executor):
    panel.close()
    executor.__exit__(None, None, None)


def test_manual_default_keeps_the_confirmation_dialog(tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from suite_core.tests.test_encyclopedia_acquisition_ui import wait

    app, store, calls, panel, executor = _panel(tmp_path)
    try:
        panel.confirm_installation = lambda reviewed: calls.append(('confirm',)) or False
        QTest.mouseClick(panel.refresh, Qt.LeftButton)
        wait(panel)
        app.processEvents()
        assert ('discover', 'beta') in calls
        assert not any(call[0] == 'review' for call in calls)
        assert panel.offer is not None and panel.future is None
        assert panel.install.isEnabled()
        QTest.mouseClick(panel.install, Qt.LeftButton)
        wait(panel)
        app.processEvents()
        assert ('confirm',) in calls
        assert not any(call[0] == 'install' for call in calls)
    finally:
        _close(panel, executor)


def test_panel_without_a_follow_hook_never_applies_on_its_own(tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from suite_core.tests.test_encyclopedia_acquisition_ui import wait

    app, store, calls, panel, executor = _panel(tmp_path, hook=False)
    try:
        store.set_follow_latest(COMPONENT, True)
        QTest.mouseClick(panel.refresh, Qt.LeftButton)
        wait(panel)
        app.processEvents()
        assert not any(call[0] in ('review', 'install') for call in calls)
        assert panel.offer is not None and panel.future is None
    finally:
        _close(panel, executor)


def test_opt_in_applies_at_the_safe_check_moment_without_a_dialog(tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from suite_core.tests.test_encyclopedia_acquisition_ui import wait

    app, store, calls, panel, executor = _panel(tmp_path, follow=True)
    try:
        panel.confirm_installation = lambda reviewed: calls.append(('confirm',)) or True
        QTest.mouseClick(panel.refresh, Qt.LeftButton)
        wait(panel)
        app.processEvents()
        assert ('review', '1.1.0') in calls
        assert ('install', True) in calls
        assert ('confirm',) not in calls
        assert panel.offer is None
    finally:
        _close(panel, executor)


def test_pin_blocks_the_opt_in_at_the_check_moment(tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from suite_core.tests.test_encyclopedia_acquisition_ui import wait

    app, store, calls, panel, executor = _panel(tmp_path, follow=True)
    try:
        store.pin(COMPONENT, '1.0.0')
        panel.render()
        QTest.mouseClick(panel.refresh, Qt.LeftButton)
        wait(panel)
        app.processEvents()
        assert not any(call[0] in ('review', 'install') for call in calls)
        assert panel.offer is not None
        assert 'Pinned to 1.0.0' in panel.status.text()
        assert not panel.install.isEnabled()
    finally:
        _close(panel, executor)


def test_busy_panel_does_not_arm_follow(tmp_path):
    app, store, calls, panel, executor = _panel(tmp_path, follow=True)
    try:
        panel.installed = _installed()
        panel.offer = _Service(calls, panel.installed, COMPONENT).offer()
        panel.confirming = True
        assert panel._arm_follow() is False
        assert not panel.follow_armed
        assert 'Another Manager operation is running' in panel.status.text()
    finally:
        _close(panel, executor)


def test_running_app_keeps_the_update_manual(tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from suite_core.tests.test_encyclopedia_acquisition_ui import wait

    running = _installed(phase='activated')
    app, store, calls, panel, executor = _panel(tmp_path, follow=True, installed=running)
    try:
        QTest.mouseClick(panel.refresh, Qt.LeftButton)
        wait(panel)
        app.processEvents()
        assert not any(call[0] in ('review', 'install') for call in calls)
        assert 'Close it normally' in panel.status.text()
    finally:
        _close(panel, executor)


def test_manage_versions_opt_in_is_explicit_and_pin_aware(tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from suite_core.manager.manage_versions_ui import ManageVersionsDialog, VersionRow

    app = QApplication.instance() or QApplication([])
    store = policy.VersionPolicyStore(tmp_path)
    rows = {
        COMPONENT: VersionRow('1.0.0', 'beta', '1.1.0', 'Signed offer', False, '',
            can_follow=True),
        'collectigen.suite-manager': VersionRow('0.8.2-alpha.1', 'stable', None, 'Signed offer',
            False, '', can_follow=False, follow_reason=ADAPTER_DISABLED_REASON),
    }
    dialog = ManageVersionsDialog(store, rows.__getitem__, lambda key: None, lambda key: None)
    dialog.show()
    dialog.component.setCurrentIndex(dialog.component.findData(COMPONENT))
    app.processEvents()
    assert dialog.follow.isChecked() is False and dialog.follow.isEnabled()
    QTest.mouseClick(dialog.follow, Qt.LeftButton)
    assert store.read(COMPONENT).follow_latest is True
    assert 'Following latest compatible' in dialog.message.text()
    store.pin(COMPONENT, '1.0.0')
    dialog.render()
    assert dialog.follow.isChecked() and dialog.follow.isEnabled()
    assert 'Pinned to 1.0.0' in dialog.summary.text()
    QTest.mouseClick(dialog.follow, Qt.LeftButton)
    assert store.read(COMPONENT).follow_latest is False
    assert store.read(COMPONENT).pin == '1.0.0'
    dialog.component.setCurrentIndex(dialog.component.findData('collectigen.suite-manager'))
    app.processEvents()
    assert not dialog.follow.isEnabled()
    assert 'restart' in dialog.follow_note.text()
    dialog.close()
