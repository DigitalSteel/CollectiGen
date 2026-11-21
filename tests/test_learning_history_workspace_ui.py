"""Workspace routing and caller close ownership;no history service execution."""
from pathlib import Path
from types import SimpleNamespace
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog
from shiboken6 import delete,isValid
from qt_app import learning_help_search as helper
from qt_app.history_workflow import history_dialogs_busy,close_history_dialogs,_retain_dialog
from test_learning_history_completion_ui import actor,result
from test_learning_setup_export_review_ui import Reading
from test_learning_typed_history_lifetime_ui import typed
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('owner',['current','cached'])
def test_domain_refusal_preserves_cached_scope_and_requires_retry(qt_test_scope,monkeypatch,marker,owner):
    with actor(qt_test_scope,monkeypatch,'workspace') as o:
        d=o.d;first=d.active_panel;second=d._panels['memory-two']
        before=(d._active,tuple(d._panels.items()),tuple(d._factories.items()))
        r=Reading(first if owner=='current' else second,marker)
        d.domain.setCurrentIndex(1)
        assert d.domain.currentData()=='memory-one' and (d._active,tuple(d._panels.items()),tuple(d._factories.items()))==before
        assert first.calls==second.calls==[] and not o.results
        r.refuse=False;r.close()
        assert d._active=='memory-one' # Closing reading does not replay selection.
        d.domain.setCurrentIndex(1)
        assert d._active=='memory-two' and first.calls==['invalidate'] and second.calls==['activate']


@pytest.mark.parametrize('route',['reject','close','escape'])
@pytest.mark.parametrize('busy',[False,True])
def test_reading_refusal_precedes_shutdown_and_retains_caller(qt_test_scope,monkeypatch,route,busy):
    with actor(qt_test_scope,monkeypatch,'workspace') as o:
        d=o.d;p=d.active_panel;page=SimpleNamespace(_history_dialogs=[d])
        task=SimpleNamespace(job_id='synthetic-task') if busy else None;p._task=task
        r=Reading(p,'collectigenLearningLibraryOwner')
        result(d,route)
        assert not d._closing and not d._closed and not o.results and p.calls==[] and p._task is task
        assert d._pending_close and history_dialogs_busy(page)
        assert close_history_dialogs(page) and not d._closing and p.calls==[]
        r.refuse=False;r.close();d._finish_close();assert not o.results
        d.reject();assert p.calls==['shutdown'] and d._closing
        if busy:p._task=None;d._finish_close()
        assert o.results==[QDialog.Rejected] and d._closed and not history_dialogs_busy(page)
        assert not close_history_dialogs(page)


@pytest.mark.parametrize('action',['domain','close','done'])
@pytest.mark.parametrize('change',['jobs','factory','panels','active','comparison','task','cached-task','destroy','destroy-cached','reentrant'])
def test_settlement_rechecks_cached_authority_before_effects(qt_test_scope,monkeypatch,action,change):
    with actor(qt_test_scope,monkeypatch,'workspace') as o:
        d=o.d;first=d.active_panel;second=d._panels['memory-two'];calls=[]
        def settle(owner):
            calls.append(True)
            if change=='jobs':d.jobs=object()
            elif change=='factory':d._factories['memory-two']=lambda:pytest.fail('Changed factory')
            elif change=='panels':d._panels=dict(d._panels,extra=second)
            elif change=='active':d._active='changed-memory-key'
            elif change=='comparison':second._comparison=object()
            elif change=='task':first._task=SimpleNamespace(job_id=None)
            elif change=='cached-task':second._task=SimpleNamespace(job_id=None)
            elif change=='destroy':delete(d)
            elif change=='destroy-cached':delete(second)
            else:
                d.domain.setCurrentIndex(1);d.reject();d.accept()
            return True
        with monkeypatch.context() as m:
            m.setattr(helper,'close_learning_libraries',settle)
            if action=='domain':d.domain.setCurrentIndex(1)
            elif action=='close':d.reject()
            else:d.done(QDialog.Accepted)
        if change=='reentrant':
            assert len(o.results)==(action!='domain')
            if action=='domain':assert d._active=='memory-two' and first.calls==['invalidate']
        else:
            assert not o.results
            if isValid(d):assert first.calls==[] and d.domain.currentData()=='memory-one'
        if isValid(d):
            first._task=None
            if isValid(second):second._task=None
            if change=='active':d._active='memory-one'
            if change=='factory':d._factories.pop('memory-two')
            # A changed-context close never replays through a late callback.
            if action=='close' and change!='reentrant':assert not d._closing


@pytest.mark.parametrize('kind',['organization','collection'])
@pytest.mark.parametrize('action',['domain','close'])
def test_original_typed_panel_retains_comparison_until_reading_settles(qt_test_scope,monkeypatch,kind,action):
    with typed(qt_test_scope,monkeypatch,kind) as o:
        comparison=(SimpleNamespace(ready=False,needs_confirmation=False) if kind=='organization'
            else SimpleNamespace(plan=SimpleNamespace(can_apply=False,companions=())))
        o.p._comparison=comparison
        r=Reading(o.p,'collectigenLearningLibraryOwner')
        if action=='domain':o.d.domain.setCurrentIndex(1)
        else:o.d.reject()
        assert o.p._comparison is comparison and o.browser.calls==[] and not o.p._closing and not o.results
        r.refuse=False;r.close()
        if action=='domain':
            o.d.domain.setCurrentIndex(1)
            assert o.d._active=='other' and o.browser.calls==['invalidate']
        else:
            o.d.reject();assert o.results==[QDialog.Rejected]


def test_requested_close_signal_cannot_bypass_reading_boundary(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch,'workspace') as o:
        d=o.d;d.busyChanged.connect(lambda busy:d.accept() if busy else None)
        r=Reading(d.active_panel,'collectigenLearningLibraryOwner')
        d.reject();assert not o.results and not d._closing
        r.refuse=False;r.close();d.reject();assert o.results==[QDialog.Rejected]


def test_original_retention_hook_releases_caller_only_after_result(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch,'workspace') as o:
        notifications=[];page=SimpleNamespace()
        page._notify_background_work_finished=lambda:notifications.append(history_dialogs_busy(page))
        _retain_dialog(page,o.d,None)
        r=Reading(o.d.active_panel,'collectigenLearningLibraryOwner')
        assert close_history_dialogs(page) and history_dialogs_busy(page) and not notifications
        r.refuse=False;r.close();assert not notifications
        o.d.reject()
        assert notifications==[False] and page._history_dialogs==[] and o.d._closed


def test_deleted_cached_scope_requires_explicit_reopen(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch,'workspace') as o:
        first=o.d.active_panel;delete(o.d._panels['memory-two'])
        o.d.domain.setCurrentIndex(1)
        assert o.d._active=='memory-one' and o.d.domain.currentData()=='memory-one'
        assert first.calls==[] and not o.results and 'reopen the same history' in o.d.routing_status.text()


def test_original_typed_deleted_scope_recovery_frame(qt_test_scope,monkeypatch,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,'light')
    with typed(qt_test_scope,monkeypatch,'organization') as o:
        o.d.domain.setCurrentIndex(1);o.d.domain.setCurrentIndex(0)
        delete(o.d._panels['other']);o.d.domain.setCurrentIndex(1)
        assert o.d._active=='organization' and 'reopen the same history' in o.d.routing_status.text()
        capture(o.d,'workspace-recovery-current','deleted-cached-scope')


def test_typed_restore_reading_gap_is_explicit(qt_test_scope,monkeypatch):
    with typed(qt_test_scope,monkeypatch,'organization') as o:
        calls=[];comparison=SimpleNamespace(ready=True,needs_confirmation=False)
        o.p._comparison=comparison
        monkeypatch.setattr(o.p,'launch',lambda *a,**kw:calls.append(a))
        o.p.update_actions();r=Reading(o.p,'collectigenLearningLibraryOwner')
        try:
            o.p.apply_button.click()
            preserved=not calls and o.p._comparison is comparison
        finally:
            r.refuse=False;r.close()
        assert preserved,'Typed Restore dispatched/cleared its proposal before independent reading settled'


@pytest.mark.parametrize('kind',['organization','collection'])
@pytest.mark.parametrize('theme',['light','dark'])
def test_workspace_route_refusal_state(qt_test_scope,monkeypatch,guided_source_font,kind,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme)
    with typed(qt_test_scope,monkeypatch,kind) as o:
        r=Reading(o.p,'collectigenLearningLibraryOwner')
        o.d.domain.setCurrentIndex(1)
        assert o.d._active==kind and not o.results
        r.refuse=False;r.close();qt_test_scope.settle()
        capture(o.d,'workspace-'+kind,theme+'-reading-held-route')


@pytest.mark.parametrize('theme',['light','dark'])
def test_embedded_image_close_refusal_state(qt_test_scope,monkeypatch,guided_source_font,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme)
    with actor(qt_test_scope,monkeypatch,'embedded') as o:
        r=Reading(o.d.active_panel,'collectigenLearningLibraryOwner')
        o.d.reject();assert not o.d._closing and not o.results and not o.d.active_panel._closing
        r.refuse=False;r.close();qt_test_scope.settle()
        capture(o.d,'workspace-image',theme+'-reading-held-close')
