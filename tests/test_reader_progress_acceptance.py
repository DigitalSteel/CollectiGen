"""Opt-in source-component review against an explicit retained source cohort.

Uses the existing unsigned inert fixture; never launches a packaged reader.
"""
import hashlib
import json
import os
import sys
from pathlib import Path
from concurrent.futures import Future

import pytest


@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_delayed_reader_progress_and_recovery(tmp_path, monkeypatch, theme):
    cohort = os.environ.get('COLLECTIGEN_READER_REVIEW_SOURCE')
    captures = os.environ.get('COLLECTIGEN_READER_REVIEW_OUTPUT')
    if not cohort or not captures:
        pytest.skip('Explicit retained synthetic source cohort/output required')
    repo = Path(__file__).resolve().parents[1]
    source, output = Path(cohort).resolve(), Path(captures).resolve()
    assert source.is_relative_to(repo / '.tmp') and output.is_relative_to(repo / '.tmp')
    assert not output.is_relative_to(source)
    import suite_core.manager.encyclopedia_acquisition_ui as owner
    from suite_core.tests.test_encyclopedia_acquisition_ui import (
        app, click, queue_confirmation, toggle_details,
    )
    from tests.test_encyclopedia_installation import Fixture
    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest
    from qt_app.theme import apply_theme
    assert Path(owner.__file__).resolve() == source / 'suite_core/manager/encyclopedia_acquisition_ui.py'
    assert Path(sys.modules[Fixture.__module__].__file__).resolve() == source / 'tests/test_encyclopedia_installation.py'
    assert hashlib.sha256(Path(owner.__file__).read_bytes()).hexdigest() == 'a31767ce75419a54369cf5b0d3ed0451b895d3eee1109398325f8b8c7adc49ba'
    # Use the fixture's normal autouse safety boundary explicitly in this module.
    def deny(*args, **kwargs):
        raise AssertionError('External action outside unsigned source review')
    import socket, subprocess, urllib.request
    monkeypatch.setattr(socket, 'socket', deny)
    monkeypatch.setattr(subprocess, 'Popen', deny)
    monkeypatch.setattr(urllib.request, 'urlopen', deny)
    application = app(); apply_theme(application, theme); app()
    fixture = Fixture(tmp_path, monkeypatch); fixture.add()
    target = output / theme
    target.mkdir(parents=True, exist_ok=False)
    class Deferred:
        def submit(self, work):
            assert not hasattr(self, 'future') or self.future.done()
            self.work = work
            self.future = Future(); self.future.set_running_or_notify_cancel()
            return self.future
        def settle(self, error=None):
            if error is not None:
                self.future.set_exception(error)
            else:
                try: result = self.work()
                except Exception as failure: self.future.set_exception(failure)
                else: self.future.set_result(result)
    executor = Deferred()
    panel = owner.EncyclopediaAcquisitionPanel(fixture.service, executor)
    panel.resize(1000, 720); panel.show(); application.processEvents()
    ticks = []
    pulse = QTimer(); pulse.timeout.connect(lambda: ticks.append(len(ticks))); pulse.start(30)
    frames = []; phases = []
    def capture(name):
        path = target / (name + '.png')
        application.processEvents()
        assert panel.grab().save(str(path))
        frames.append({'state':name, 'path':path.relative_to(repo).as_posix(),
                       'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                       'status':panel.status.text(), 'elapsed':panel.elapsed.text()})
    def delayed(name):
        assert panel.close_held and panel.activity.isVisible() and panel.elapsed.isVisible()
        assert panel.status.text() and 'Please wait' in panel.status.text()
        panel.poll(); capture(name + '-early')
        first_elapsed = panel.elapsed.text(); before = len(ticks)
        bar = panel.activity.grab().toImage()
        QTest.qWait(1250)
        panel.poll(); capture(name + '-later')
        assert len(ticks) > before + 5, 'Qt event loop did not respond while work was deferred'
        assert panel.elapsed.text() != first_elapsed
        assert panel.activity.minimum() == panel.activity.maximum() == 0
        changed = panel.activity.grab().toImage() != bar
        phases.append({'name':name, 'timer_ticks':len(ticks)-before,
                       'elapsed_advanced':True, 'activity_pixels_changed':changed})
        assert changed, 'Indeterminate activity did not visibly advance at this theme/scale'
    sentinel = fixture.sentinel.read_bytes()
    settings = fixture.settings.read_bytes()
    try:
        capture('start')
        click(panel.refresh); delayed('release-check')
        click(panel.stop); assert panel.cancel.is_set() and not panel.stop.isEnabled()
        assert not panel.close_ready() and not executor.future.cancelled()
        capture('cancel-held')
        executor.settle(InterruptedError('Synthetic cancellation settled'))
        assert panel.close_held  # done is not yet reconciled
        panel.poll(); assert not panel.close_held
        panel.resume_after_cancelled_close()
        assert fixture.settings.read_bytes() == settings
        assert panel.refresh.isEnabled(); capture('cancel-settled')
        click(panel.refresh); executor.settle(); panel.poll()
        assert panel.install.isEnabled(); capture('offer')
        click(panel.install)
        queue_confirmation(True); executor.settle(); panel.poll()
        delayed('install')
        executor.settle(); panel.poll()
        assert fixture.store.selected(fixture.store.observe()).version == '0.1.0-alpha.8'
        capture('installed')
        fixture.service.native_health = lambda selected: selected == fixture.store.selected(fixture.store.observe())
        panel.reconcile_launch(); executor.settle(); panel.poll()
        assert panel.installed.phase == 'healthy'
        toggle_details(panel.recovery_toggle); click(panel.recovery_confirm)
        capture('recovery-choice'); click(panel.recover); delayed('recovery')
        assert not panel.close_ready() and not executor.future.cancelled()
        capture('recovery-close-held')
        executor.settle(); panel.poll(); panel.resume_after_cancelled_close()
        assert fixture.store.selected(fixture.store.observe()) is None
        assert 'Recovery settled' in panel.status.text(); capture('recovered')
        click(panel.refresh); executor.settle(OSError('Synthetic release failure')); panel.poll()
        assert panel.refresh.isEnabled() and 'Check Again' in panel.status.text()
        capture('failure-retry')
        click(panel.refresh); executor.settle(); panel.poll()
        assert panel.install.isEnabled(); capture('retry-complete')
        assert fixture.sentinel.read_bytes() == sentinel
        assert not panel.close_held
        (target/'RESULT.json').write_text(json.dumps({'level':'source_component',
            'unsigned_inert_fixture':True, 'no_packaged_execution':True,
            'theme':theme, 'frames':frames, 'phases':phases,
            'cancel_and_close_held_until_reconciliation':True,
            'saved_selection_installed_then_recovered':True,
            'failure_retry_visible':True, 'sentinel_preserved':True},indent=2),encoding='utf-8')
    finally:
        pulse.stop(); panel.timer.stop()
        # No background executor is created; retain failure evidence, never replay work.
        if hasattr(executor, 'future') and not executor.future.done():
            executor.future.set_exception(InterruptedError('Test fixture teardown only'))
            panel.poll()
        panel.close(); application.processEvents()


def run_retained_review():
    """Bind the retained fixture after the stock conftest isolates its profile."""
    import importlib
    source = Path(os.environ['COLLECTIGEN_READER_REVIEW_SOURCE']).resolve()
    output = Path(os.environ['COLLECTIGEN_READER_REVIEW_OUTPUT']).resolve()
    repo = Path(__file__).resolve().parents[1]
    assert source.is_relative_to(repo / '.tmp') and output.is_relative_to(repo / '.tmp')
    assert not output.exists() and output.parent.is_dir()
    sys.path.insert(0, str(source))
    class BoundFixture:
        def pytest_sessionstart(self, session):
            sys.path.insert(0, str(source))
            fixture = importlib.import_module('tests.test_encyclopedia_installation')
            assert Path(fixture.__file__).resolve() == source / 'tests/test_encyclopedia_installation.py'
    return pytest.main([str(Path(__file__).resolve()), '--import-mode=importlib',
                        '-q', '--tb=short', '--junitxml=' + str(output.parent / (output.name + '.xml'))],
                       plugins=[BoundFixture()])


if __name__ == '__main__':
    raise SystemExit(run_retained_review())
