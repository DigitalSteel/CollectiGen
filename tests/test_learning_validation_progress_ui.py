"""Owned UI wait feedback only;no worker,process or physical-drain qualification."""
from types import SimpleNamespace as NS

import pytest
from PySide6.QtTest import QTest

from test_learning_validation_preparation_ui import validation,start,returned,terminal,capture,guided_source_font
from test_learning_validation_returns_ui import outcome,launch


def clock(o):
    state=NS(milliseconds=0)
    o.d._validation_elapsed_clock=NS(start=lambda:setattr(state,'milliseconds',0),
        elapsed=lambda:state.milliseconds,isValid=lambda:True)
    return state


def assert_active(o):
    assert o.d.activity.active and o.d.activity.isVisible() and o.d.elapsed_label.isVisible()
    assert o.d._validation_activity_timer.isActive()
    assert 'Total not measured' in o.d.elapsed_label.text()
    assert '%' not in o.d.elapsed_label.text() and 'ETA' not in o.d.elapsed_label.text()


def assert_idle(o):
    assert not o.d.activity.active and not o.d.activity.isVisible() and not o.d.elapsed_label.isVisible()
    assert not o.d._validation_activity_timer.isActive()


def test_timer_updates_elapsed_wait_and_preserves_one_observer(validation):
    o=validation;c=clock(o);assert_idle(o);t=start(o);assert_active(o)
    assert '0s' in o.d.elapsed_label.text();c.milliseconds=125000
    QTest.qWait(250)
    assert '2m 05s' in o.d.elapsed_label.text() and o.d._task is t and len(o.tasks)==1
    assert o.d.status.text() in o.d.activity.accessibleDescription()
    value=returned(t);terminal(t,'complete',value);assert_idle(o)


def test_cancel_keeps_activity_until_original_terminal_and_acknowledgement(validation,monkeypatch):
    o=validation;clock(o);t=start(o);value=returned(t);checks=[]
    publish=o.d._publish_review
    def acknowledge(result):
        o.d._refresh_validation_activity();assert_active(o)
        assert o.d._task is None and o.d._validation_finish_busy
        checks.append(result);publish(result)
    monkeypatch.setattr(o.d,'_publish_review',acknowledge)
    o.d.reject();o.d.reject();assert_active(o);assert o.cancelled==[t.job_id]
    terminal(t,'cancelled');assert checks==[None] and o.finished==[0];assert_idle(o)


def test_uncertain_start_keeps_same_wait_and_no_retry(validation):
    o=validation;c=clock(o)
    def fail(task):raise RuntimeError('Synthetic startup not confirmed')
    o.Task.on_start=fail;t=start(o);assert_active(o)
    c.milliseconds=7000;o.d._refresh_validation_activity()
    assert o.d._task is t and o.d._validation_admission_unconfirmed
    assert '7s' in o.d.elapsed_label.text() and 'unconfirmed' in o.d.activity.accessibleDescription()
    o.d.prepare_button.click();assert len(o.tasks)==1
    terminal(t,'cancelled');assert_idle(o)
    assert o.d._validation_acknowledgement_held and not o.finished


def test_process_unknown_handoff_does_not_mean_physical_stop(validation,monkeypatch):
    o=validation;clock(o);r=outcome(o);t=launch(o,monkeypatch,'execute',r);assert_active(o)
    terminal(t,'failed');assert_idle(o)
    assert o.d._needs_validation_recovery() and o.d.recover_button.isEnabled()
    o.d.accept();assert not o.finished
    assert 'not proof of a stopped process' in o.d.activity.accessibleDescription()


def test_new_request_restarts_elapsed_without_reviving_old_indicator(validation,monkeypatch):
    o=validation;c=clock(o);t=start(o);value=returned(t);c.milliseconds=99000
    terminal(t,'complete',value);assert_idle(o)
    r=outcome(o);monkeypatch.setattr(o.d.service,'execute',lambda *a,**kw:r)
    o.d.start_button.click();current=o.tasks[-1];assert current is not t;assert_active(o)
    assert c.milliseconds==0 and '0s' in o.d.elapsed_label.text()
    terminal(t,'complete',value);assert o.d._task is current;assert_active(o)
    returned(current);terminal(current,'complete',r);assert_idle(o)


def test_synchronous_completion_and_late_start_error_leave_no_timer(validation):
    o=validation;clock(o)
    def complete(task):
        value=returned(task);terminal(task,'complete',value)
        raise RuntimeError('Synthetic error after synchronous completion')
    o.Task.on_start=complete;o.d.prepare_button.click()
    assert o.d._task is None and not o.d._validation_admission_unconfirmed;assert_idle(o)
    assert len(o.published)==1


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_owned_wait_cancel_uncertain_start_and_recovery(validation,monkeypatch,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=validation;apply_theme(o.scope.app,theme);o.d.resize(1000,820);c=clock(o)
    t=start(o);value=returned(t);c.milliseconds=65000;o.d._refresh_validation_activity();assert_active(o)
    group=theme+'-validation-progress';capture(o.d,group,'01_owned_wait')
    o.d.cancel_button.click();o.d._refresh_validation_activity();assert_active(o)
    capture(o.d,group,'02_stop_requested');terminal(t,'cancelled');assert_idle(o)
    r=outcome(o)
    def fail(task):raise RuntimeError('Synthetic process startup remains unconfirmed')
    o.Task.on_start=fail;o.d.start_button.click();current=o.tasks[-1]
    c.milliseconds=8000;o.d._refresh_validation_activity();assert_active(o)
    capture(o.d,group,'03_start_unconfirmed');terminal(current,'failed');assert_idle(o)
    assert o.d._needs_validation_recovery() and o.d.recover_button.isEnabled()
    capture(o.d,group,'04_explicit_recovery_handoff')
