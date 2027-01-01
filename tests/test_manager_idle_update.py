"""Focused tests for the coalesced Manager idle update check.

Source tests: synthetic services, offscreen Qt, no network, no signed package
and no real installation. They exercise the real panel, the real Manager window
wiring and the real stock review/install calls; they are not native acceptance.
"""
from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace

import pytest

from core import manager_version_policy as policy
from core.manager_forward_update import safe_forward_opportunity, adapter_state_for_panel
from core.manager_idle_update import IdleCheckPlan, IdleUpdateCheck, idle_check_plan

COMPONENT = 'collectigen.media-organizer'
MANAGER = 'collectigen.suite-manager'


class _Service:
    install_available = True
    launch_available = False
    native_owner = None

    def __init__(self, calls, installed, component=COMPONENT, gate=None):
        self.calls, self.installed, self.component = calls, installed, component
        self.gate = gate

    def discover(self, *, channel, should_cancel=None):
        self.calls.append(('discover', channel))
        if self.gate is not None:
            self.gate.wait(5)
        return (self.offer(),)

    def offer(self):
        return SimpleNamespace(
            release=SimpleNamespace(software_version='1.1.0',
                artifact=SimpleNamespace(size_bytes=2048, sha256='ab' * 32),
                key_id='synthetic-key', component_id=SimpleNamespace(value=self.component)),
            locator=None, release_notes='Synthetic notes.')

    def observe(self):
        self.calls.append(('observe',))
        return self.installed

    def review(self, offer, *, should_cancel=None):
        self.calls.append(('review', offer.release.software_version))
        return SimpleNamespace(offer=offer, installed=self.installed,
            destination=Path('C:/synthetic/Apps') / self.component / offer.release.software_version)

    def install(self, reviewed, *, confirmed, progress, should_cancel=None, phase_progress=None):
        self.calls.append(('install', confirmed))
        return SimpleNamespace(installed=self.installed, connection_saved=True,
            reason='Synthetic install finished.')


def _installed(version='1.0.0', phase='healthy', pending=False, connection_pending=False):
    return SimpleNamespace(selected=SimpleNamespace(version=version), phase=phase,
        pending=pending, connection_pending=connection_pending)


_UNSET = object()


def _panel(tmp_path, *, follow=None, installed=_UNSET, gate=None, component=COMPONENT):
    from PySide6.QtWidgets import QApplication
    from suite_core.manager.encyclopedia_acquisition_ui import EncyclopediaAcquisitionPanel
    from suite_core.tests.test_encyclopedia_acquisition_ui import executor_scope

    app = QApplication.instance() or QApplication([])
    calls = []
    observed = _installed() if installed is _UNSET else installed
    service = _Service(calls, observed, component=component, gate=gate)
    entered = executor_scope()
    executor = entered.__enter__()
    panel = EncyclopediaAcquisitionPanel(service, executor)
    store = policy.VersionPolicyStore(tmp_path)
    panel.update_hold = lambda: store.read(component).update_hold
    panel.follow_opportunity = lambda: safe_forward_opportunity(
        store.read(component), adapter_state_for_panel(panel, component))
    if follow is not None:
        store.set_follow_latest(component, follow)
    panel.resize(900, 700)
    panel.show()
    return app, store, calls, panel, entered


def _settle(app, panel, timeout=8.0):
    from suite_core.tests.test_encyclopedia_acquisition_ui import wait

    deadline = monotonic() + timeout
    while monotonic() < deadline:
        wait(panel)
        app.processEvents()
        if panel.future is None and not panel.idle_check_pending:
            return
    raise AssertionError('panel work did not settle')


def test_idle_plan_requires_opt_in_and_respects_pin(tmp_path):
    panel = _bare_panel()
    assert idle_check_plan(policy.VersionPolicy(), panel, COMPONENT) == \
        IdleCheckPlan(COMPONENT, False, 'manual')
    assert idle_check_plan(policy.VersionPolicy(pin='1.0.0', follow_latest=True),
        panel, COMPONENT).reason == 'pinned'
    assert idle_check_plan(policy.VersionPolicy(readable=False, follow_latest=True),
        panel, COMPONENT).reason == 'policy-unreadable'
    assert idle_check_plan(policy.VersionPolicy(follow_latest=True), panel, COMPONENT) == \
        IdleCheckPlan(COMPONENT, True, 'idle-check')


def test_idle_plan_skips_manager_and_disabled_adapters():
    panel = _bare_panel()
    assert idle_check_plan(policy.VersionPolicy(follow_latest=True),
        panel, MANAGER).reason == 'adapter-disabled'
    assert idle_check_plan(policy.VersionPolicy(follow_latest=True),
        _bare_panel(service=SimpleNamespace(install_available=False, native_owner=None)),
        COMPONENT).reason == 'adapter-disabled'


def test_idle_plan_skips_busy_pending_and_running_panels():
    running = _installed(phase='activated')
    assert idle_check_plan(policy.VersionPolicy(follow_latest=True),
        _bare_panel(future=object()), COMPONENT).reason == 'busy'
    assert idle_check_plan(policy.VersionPolicy(follow_latest=True),
        _bare_panel(confirming=True), COMPONENT).reason == 'busy'
    assert idle_check_plan(policy.VersionPolicy(follow_latest=True),
        _bare_panel(installed=_installed(pending=True)), COMPONENT).reason == 'setup-pending'
    assert idle_check_plan(policy.VersionPolicy(follow_latest=True),
        _bare_panel(installed=running), COMPONENT).reason == 'app-running'
    owner = SimpleNamespace(close_held=True)
    assert idle_check_plan(policy.VersionPolicy(follow_latest=True),
        _bare_panel(service=SimpleNamespace(native_owner=owner), installed=_installed()),
        COMPONENT).reason == 'app-running'


def test_first_install_may_be_observed_but_never_applied(tmp_path):
    absent = SimpleNamespace(selected=None, phase='absent', pending=False,
        connection_pending=False)
    app, store, calls, panel, entered = _panel(tmp_path, follow=True, installed=absent)
    try:
        check = IdleUpdateCheck(store)
        plans = check.run({COMPONENT: ('Media Organizer', panel)})
        assert [plan.reason for plan in plans] == ['idle-check']
        _settle(app, panel)
        assert ('discover', 'beta') in calls
        assert not any(call[0] in ('review', 'install') for call in calls)
        assert 'First install stays manual' in panel.status.text() or \
            'first install' in panel.status.text().lower()
    finally:
        panel.close(); entered.__exit__(None, None, None)


def test_pinned_and_manual_components_are_not_checked(tmp_path):
    for kwargs, reason in (({'follow': None}, 'manual'), ({'follow': True}, 'pinned')):
        app, store, calls, panel, entered = _panel(tmp_path, **kwargs)
        try:
            if reason == 'pinned':
                store.pin(COMPONENT, '1.0.0')
            check = IdleUpdateCheck(store)
            plans = check.run({COMPONENT: ('Media Organizer', panel)})
            assert [plan.reason for plan in plans] == [reason]
            assert not any(call[0] == 'discover' for call in calls)
            assert panel.future is None
        finally:
            panel.close(); entered.__exit__(None, None, None)


def test_idle_check_is_nonblocking_and_applies_without_a_dialog(tmp_path):
    gate = Event()
    app, store, calls, panel, entered = _panel(tmp_path, follow=True, gate=gate)
    try:
        confirmed = []
        panel.confirm_installation = lambda reviewed: confirmed.append(reviewed) or True
        check = IdleUpdateCheck(store)
        started = monotonic()
        plans = check.run({COMPONENT: ('Media Organizer', panel)})
        assert monotonic() - started < 1.0, 'idle pass must not wait for the worker'
        assert [plan.reason for plan in plans] == ['idle-check']
        assert panel.future is not None
        gate.set()
        _settle(app, panel)
        assert ('discover', 'beta') in calls
        assert ('review', '1.1.0') in calls
        assert ('install', True) in calls
        assert confirmed == []
        assert panel.follow_armed is False
    finally:
        gate.set(); panel.close(); entered.__exit__(None, None, None)


def test_duplicate_idle_events_coalesce_until_a_new_episode(tmp_path):
    app, store, calls, panel, entered = _panel(tmp_path, follow=True)
    try:
        check = IdleUpdateCheck(store)
        first = check.run({COMPONENT: ('Media Organizer', panel)})
        assert [plan.reason for plan in first] == ['idle-check']
        duplicate = check.run({COMPONENT: ('Media Organizer', panel)})
        assert [plan.reason for plan in duplicate] == ['coalesced']
        _settle(app, panel)
        after = check.run({COMPONENT: ('Media Organizer', panel)})
        assert [plan.reason for plan in after] == ['coalesced']
        assert sum(1 for call in calls if call[0] == 'discover') == 1
        check.note_activity()
        again = check.run({COMPONENT: ('Media Organizer', panel)})
        assert [plan.reason for plan in again] == ['idle-check']
        _settle(app, panel)
        assert sum(1 for call in calls if call[0] == 'discover') == 2
    finally:
        panel.close(); entered.__exit__(None, None, None)


def test_busy_panel_is_not_checked(tmp_path):
    app, store, calls, panel, entered = _panel(tmp_path, follow=True)
    try:
        panel.service.gate = Event()  # hold a manual check in flight
        panel.refresh_releases()
        check = IdleUpdateCheck(store)
        plans = check.run({COMPONENT: ('Media Organizer', panel)})
        assert [plan.reason for plan in plans] == ['busy']
        assert sum(1 for call in calls if call[0] == 'discover') == 1
        panel.service.gate.set()
        _settle(app, panel)
    finally:
        panel.service.gate and panel.service.gate.set()
        panel.close(); entered.__exit__(None, None, None)


def test_manager_self_update_is_never_idle_checked(tmp_path):
    calls = []
    manager_panel = SimpleNamespace(
        service=SimpleNamespace(install_available=True, native_owner=None),
        installed=None, observation_stale=False, offer=None, close_held=False,
        recovery_only=False, publication_pending=False, closing=False,
        future=None, confirming=False,
        request=lambda value, calls=calls: calls.append(value))
    store = policy.VersionPolicyStore(tmp_path)
    store.set_follow_latest(MANAGER, True)
    check = IdleUpdateCheck(store)
    plans = check.run({MANAGER: ('Suite Manager', manager_panel)})
    assert [plan.reason for plan in plans] == ['adapter-disabled']
    assert calls == []


def _bare_panel(**overrides):
    service = overrides.pop('service', None)
    service_values = dict(install_available=True, native_owner=None)
    if service is not None:
        service_values.update(vars(service))
    values = dict(service=SimpleNamespace(**service_values),
        installed=None, observation_stale=False, offer=None, close_held=False,
        recovery_only=False, publication_pending=False, closing=False,
        future=None, confirming=False)
    values.update(overrides)
    return SimpleNamespace(**values)


# --- real Manager window lifecycle ------------------------------------------

def _real_window(tmp_path, *, follow=True, service_hooks=True, pin=False):
    from PySide6.QtWidgets import QApplication
    from core.encyclopedia_connection import OwnedEncyclopedia, ReaderConnectionStore
    from core.encyclopedia_installation import EncyclopediaInstallation
    from suite_core.discovery.component_staging import ComponentStageAdmission
    from suite_core.manager.bootstrap_entry import NormalEntrySession
    from suite_core.manager.resource_executor import ResourceExecutorOwner
    from suite_core.manager.window import create_window, unconfigured

    app = QApplication.instance() or QApplication([])
    session = object.__new__(NormalEntrySession)
    session.state = 'ready'
    session.admitted = SimpleNamespace(layout=SimpleNamespace(data_root=tmp_path))
    session.workflow_selections = {}
    reader = OwnedEncyclopedia(normal_entry_session=session, launch_allowed=False)
    settings = tmp_path / 'manager.json'
    admission = ComponentStageAdmission(lambda _component: pytest.fail('No transaction expected.'))
    service = EncyclopediaInstallation(SimpleNamespace(maximum=1024),
        ReaderConnectionStore(settings), admission=admission)
    calls = []
    installed = _installed()
    synthetic = _Service(calls, installed)
    if service_hooks:
        service.discover = synthetic.discover
        service.observe = synthetic.observe
    window = create_window(unconfigured(datetime.now(timezone.utc)),
        normal_entry_session=session, reader_settings_path=settings, reader_owner=reader,
        encyclopedia_acquisition=service, encyclopedia_executor=ResourceExecutorOwner())
    store = window.version_policy_store
    if follow:
        store.set_follow_latest('collectigen.tag-encyclopedia', True)
    if pin:
        store.pin('collectigen.tag-encyclopedia', '1.0.0')
    return app, window, store, calls, service, synthetic, installed


def test_window_show_runs_one_idle_check_and_applies_it(tmp_path):
    app, window, store, calls, service, synthetic, installed = _real_window(tmp_path)
    panel = window.acquisition_panel
    try:
        reviews = []
        service.review = lambda offer, *, should_cancel=None: (
            calls.append(('review', offer.release.software_version))
            or SimpleNamespace(offer=offer, installed=installed,
                destination=Path('C:/synthetic/Apps') / offer.release.software_version))
        service.install = lambda reviewed, *, confirmed, progress, should_cancel=None, phase_progress=None: (
            calls.append(('install', confirmed))
            or SimpleNamespace(installed=installed, connection_saved=True, reason='Synthetic.'))
        confirmed = []
        panel.confirm_installation = lambda reviewed: confirmed.append(reviewed) or True
        window.resize(1200, 780)
        window.show()
        deadline = monotonic() + 8.0
        while monotonic() < deadline and ('install', True) not in calls:
            app.processEvents()
            sleep(0.02)
        assert ('discover', 'beta') in calls
        assert ('review', '1.1.0') in calls
        assert ('install', True) in calls
        assert confirmed == []
        # Duplicate idle notification starts nothing new.
        window.run_idle_update_check('duplicate')
        app.processEvents()
        assert sum(1 for call in calls if call[0] == 'discover') == 1
    finally:
        window.close(); app.processEvents()


def test_window_pinned_component_skips_the_idle_check(tmp_path):
    app, window, store, calls, service, synthetic, installed = _real_window(tmp_path, pin=True)
    try:
        window.resize(1200, 780)
        window.show()
        for _ in range(30):
            app.processEvents(); sleep(0.01)
        assert not any(call[0] == 'discover' for call in calls)
    finally:
        window.close(); app.processEvents()
