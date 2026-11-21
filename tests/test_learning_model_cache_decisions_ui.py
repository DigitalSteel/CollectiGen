"""Five cache write/handoff gates; all effects and worker producers forbidden."""
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget
from shiboken6 import delete

from test_learning_model_cache_completion_ui import cache,read
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


def prepare(o,route,monkeypatch):
    d=o.d;policies=[];configured=[]
    original=d._policy_current
    def policy():policies.append(True);return original()
    monkeypatch.setattr(d,'_policy_current',policy)
    d._token='synthetic-token'
    fields={'prepare':'_preview','pin':'_pin_preview','cleanup':'_cleanup','recover':'_recovery'}
    if route=='prepare':
        review=NS(rows=('synthetic-reviewed-row',),can_prepare=True)
        d.review_summary.setText('Synthetic reviewed set. No filesystem operation runs in this fixture.')
    elif route=='pin':
        review=NS(pin_id='synthetic-pin',entry_ids=('synthetic-entry',))
        d.pin_details.setPlainText('Synthetic reviewed manual pin. No lease read or release is executed.')
    elif route=='cleanup':
        review=NS(entry_ids=('synthetic-entry',),reclaimable_bytes=1)
        d.cleanup_summary.setText('Synthetic reviewed Fast copy. No deletion is executed in this fixture.')
    elif route=='recover':
        review=NS(operation_id='b'*32,kind='prepare')
        d.operations.addItem('Synthetic retained operation',review.operation_id)
        d.recovery_summary.setText('Synthetic reviewed retained operation. No recovery is executed.')
    else:
        review=None;d.setup_folders=lambda:configured.append(True)
    if review is not None:setattr(d,fields[route],review)
    if route=='pin':d.external_finished.setChecked(True)
    d._update_actions();o.calls.clear()
    actions={'prepare':d._apply_prepare,'pin':d._release_pin,'cleanup':d._apply_cleanup,
             'recover':d._recover,'setup':d._setup}
    return NS(action=actions[route],review=review,field=fields.get(route),policies=policies,configured=configured)


@pytest.mark.parametrize('route',['prepare','pin','cleanup','recover','setup'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_refusal_precedes_policy_invalidation_and_effect_dispatch(cache,monkeypatch,route,marker):
    o=cache;a=prepare(o,route,monkeypatch);r=read(o,marker)
    before=(o.d.changed,o.d._token,o.d.external_finished.isChecked())
    a.action()
    assert not o.calls and not a.policies and not a.configured
    assert (o.d.changed,o.d._token,o.d.external_finished.isChecked())==before
    if a.field:assert getattr(o.d,a.field) is a.review
    r.refuse=False;r.close();o.scope.settle(2)
    assert not o.calls and not a.configured
    a.action();assert len(o.calls)==1
    assert len(a.policies)==(0 if route=='setup' else 1)
    assert len(a.configured)==(1 if route=='setup' else 0)


@pytest.mark.parametrize('route',['prepare','pin','cleanup','recover'])
@pytest.mark.parametrize('change',['review','in-place','service','lease','registry','token','consent','selection','parent'])
def test_reading_return_revalidates_exact_review_and_owner(cache,monkeypatch,route,change):
    from qt_app import learning_help_search as helper
    o=cache;a=prepare(o,route,monkeypatch);other=QWidget()
    def settle(d):
        if change=='review':setattr(d,a.field,NS(changed=True))
        elif change=='in-place':a.review.changed=True
        elif change=='service':d.service=object()
        elif change=='lease':d.lease_service=object()
        elif change=='registry':d.registry=object()
        elif change=='token':d._token='changed'
        elif change=='consent':d.external_finished.setChecked(not d.external_finished.isChecked())
        elif change=='selection':d.operations.addItem('Changed operation','changed');d.operations.setCurrentIndex(d.operations.count()-1)
        else:d.setParent(other)
        return True
    monkeypatch.setattr(helper,'close_learning_libraries',settle)
    a.action();assert not o.calls and not a.policies and not o.results
    assert o.d._preview is None and o.d._pin_preview is None and o.d._cleanup is None and o.d._recovery is None
    if change=='parent':o.d.setParent(None)
    delete(other)


@pytest.mark.parametrize('route',['prepare','pin','cleanup','recover','setup'])
def test_nested_writes_and_results_drop_during_reading(cache,monkeypatch,route):
    from qt_app import learning_help_search as helper
    o=cache;a=prepare(o,route,monkeypatch)
    def settle(d):
        d._apply_prepare();d._release_pin();d._apply_cleanup();d._recover();d._setup()
        d.accept();d.reject();d._stop()
        return True
    monkeypatch.setattr(helper,'close_learning_libraries',settle)
    a.action();assert len(o.calls)==1 and not o.results and not o.cancels


@pytest.mark.parametrize('late',['reading','registry','parent'])
def test_setup_return_cannot_replay_reload_into_late_reading_or_new_owner(cache,monkeypatch,late):
    o=cache;a=prepare(o,'setup',monkeypatch);other=QWidget()
    def configure():
        a.configured.append(True)
        if late=='reading':read(o)
        elif late=='registry':o.d.registry=object()
        else:o.d.setParent(other)
    o.d.setup_folders=configure
    o.d._setup();assert a.configured==[True] and not o.calls
    if late=='reading':
        o.readers[-1].refuse=False;o.readers[-1].close();o.scope.settle(2)
        assert not o.calls and a.configured==[True]
        o.d._load();assert o.calls==['Reading recorded cache state']
    if late=='parent':o.d.setParent(None)
    delete(other)


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('route',['prepare','pin','cleanup','recover'])
def test_visible_cache_decision_reading_holds(cache,monkeypatch,theme,route,guided_source_font):
    from qt_app.theme import apply_theme
    o=cache;a=prepare(o,route,monkeypatch);apply_theme(o.scope.app,theme)
    index={'prepare':1,'pin':2,'cleanup':3,'recover':4}[route]
    bar=o.d.tabs.tabBar();QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(index).center())
    r=read(o)
    button={'prepare':o.d.apply_button,'pin':o.d.release_pin,'cleanup':o.d.apply_cleanup,'recover':o.d.recover_button}[route]
    QTest.mouseClick(button,Qt.LeftButton)
    assert not o.calls and not a.policies and getattr(o.d,a.field) is a.review
    capture(o.d,theme+'-cache-write-holds',route)


@pytest.mark.parametrize('route',['prepare','pin','cleanup','recover'])
def test_original_negative_preconditions_still_prevent_dispatch(cache,monkeypatch,route):
    o=cache;a=prepare(o,route,monkeypatch)
    if route=='prepare':a.review.can_prepare=False
    elif route=='pin':o.d.external_finished.setChecked(False)
    elif route=='cleanup':o.d._cleanup=None
    else:o.d._initial_operation_id='c'*32;o.d._exact_recovery_hold='Synthetic retained hold'
    a.action();assert not o.calls and not o.d.changed


def test_reading_error_preserves_setup_and_proposal(cache,monkeypatch):
    from qt_app import learning_help_search as helper
    o=cache;a=prepare(o,'prepare',monkeypatch)
    def fail(*a):raise RuntimeError('Synthetic reading error')
    monkeypatch.setattr(helper,'close_learning_libraries',fail)
    a.action();assert not a.policies and not o.calls and o.d._preview is a.review
    assert not o.d._cache_decision_busy and not o.results
