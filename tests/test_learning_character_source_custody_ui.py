"""Real Source picker over explicit metadata and memory operations only.

No canonical create, commit, restoration or native store is executed.
"""
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog
from shiboken6 import isValid, delete

from qt_app import character_record_editor as owner
from test_learning_category_creation_ui import source_app
from test_learning_model_selector_guards_ui import Reading


@contextmanager
def actor(scope, *, theme='dark'):
    from qt_app.theme import apply_theme
    apply_theme(scope.app, theme, False)
    tag = SimpleNamespace(id='synthetic-source', display='Synthetic World', category='copyright_series')
    knowledge = SimpleNamespace(tags={tag.id: tag}, identity_names=lambda t: (t.display,))
    state = SimpleNamespace(calls=[], guards=0, callback=None, restore=False)
    def forbidden(*a, **k):
        pytest.fail('Canonical identity/store operation forbidden')
    def plan(names, **kwargs):
        return SimpleNamespace(entries=(SimpleNamespace(status='tombstone' if state.restore else 'new',
            stable_id=tag.id, resolved=False, blocked=False, message=''),))
    identity = SimpleNamespace(plan=plan, commit=forbidden, restore=forbidden)
    def create(name, service):
        state.calls.append((name, service))
        return state.callback() if state.callback else tag.id
    def guard():
        state.guards += 1
    service = SimpleNamespace(database=SimpleNamespace(conflicting_series=lambda _: None),
        assert_fresh=lambda: None, source_tag_error=lambda _: '', source_creation_error=lambda _: '',
        create_source_from_name=create, accept_verified_tag_write=guard)
    d = owner.CharacterSourcePickerDialog(knowledge, SimpleNamespace(path_label=lambda _: 'Sources'),
        service=service, identity_service=identity, category_ids=('copyright_series',),
        identity_recovery_resolver=lambda _: tag)
    results=[]
    d.finished.connect(results.append)
    scope.show(d, size=(900,500)); scope.settle(2)
    try:
        yield SimpleNamespace(d=d, state=state, tag=tag, knowledge=knowledge, service=service,
                              identity=identity, results=results)
    finally:
        if isValid(d):
            for reading in d.findChildren(Reading):
                reading.refuse=False; reading.close()
            d.close(); scope.settle(2)


@pytest.mark.parametrize('retry', ['choose','create','refresh','enter','double','accept'])
def test_return_survives_stock_reading_veto_and_finishes_once(qt_test_scope, retry):
    with actor(qt_test_scope) as o:
        d=o.d; reading=None
        def returned():
            nonlocal reading
            reading=Reading(d); reading.show(); return o.tag.id
        o.state.callback=returned
        QTest.mouseClick(d.choose_button, Qt.LeftButton)
        attempt=d._source_attempts[0]
        assert attempt['entered'] and attempt['returned'] and attempt['value']==o.tag.id
        assert d.isVisible() and not o.results and len(o.state.calls)==1
        assert not d.search.isEnabled() and d.choose_button.text()=='Use Source'
        d._refresh(); d._create_or_use('other'); d._review_links()
        assert len(o.state.calls)==1 and not d.review_requested
        reading.refuse=False; reading.close()
        assert not o.results  # Reading completion is not queued navigation.
        if retry=='choose': QTest.mouseClick(d.choose_button, Qt.LeftButton)
        elif retry=='create': d._create_or_use('other')
        elif retry=='refresh': d._refresh(); d._accept_existing()
        elif retry=='enter': d._accept_search()
        elif retry=='double': d._activate_selection()
        else: d.accept()
        d.accept(); d.reject(); d._create_or_use('other')
        assert o.results==[QDialog.Accepted] and len(o.state.calls)==1
        assert d.selected_tag_id()==o.tag.id


@pytest.mark.parametrize('value', [None, '', False, 12, 'missing', []])
def test_explicit_invalid_return_is_retained_and_cannot_replay(qt_test_scope, value):
    with actor(qt_test_scope) as o:
        o.state.callback=lambda: value
        o.d._create_or_use('Synthetic World')
        attempt=o.d._source_pending
        assert attempt['returned'] and attempt['value'] is value and attempt['error'] is None
        assert not o.results and not o.d.choose_button.isEnabled()
        o.d._create_or_use('again'); o.d.accept()
        assert len(o.state.calls)==1 and not o.results
        o.d.reject()
        assert o.results==[QDialog.Rejected] and attempt['value'] is value


@pytest.mark.parametrize('change', ['service','knowledge','identity','destroyed','reentrant'])
def test_return_is_captured_before_invalid_or_reentrant_presentation(qt_test_scope, change):
    with actor(qt_test_scope) as o:
        d=o.d
        def callback():
            if change=='service': d.service=object()
            elif change=='knowledge': d.knowledge=object()
            elif change=='identity': d.identity_service=object()
            elif change=='destroyed': delete(d)
            else:
                d._create_or_use('again'); d.accept(); d.reject()
            return o.tag.id
        o.state.callback=callback
        d._create_or_use('Synthetic World')
        assert d._source_attempts[0]['value']==o.tag.id and len(o.state.calls)==1
        assert o.results==([QDialog.Accepted] if change=='reentrant' else [])


@pytest.mark.parametrize('change', ['service','knowledge','identity','destroyed','reentrant'])
def test_reading_settlement_rechecks_original_return_context(qt_test_scope, monkeypatch, change):
    from qt_app import learning_help_search
    with actor(qt_test_scope) as o:
        d=o.d
        settlements=[]
        def settle(_):
            settlements.append(True)
            if len(settlements)==1: return True  # New-intent preflight;hold the returned result below.
            if change=='service': d.service=object()
            elif change=='knowledge': d.knowledge=object()
            elif change=='identity': d.identity_service=object()
            elif change=='destroyed': delete(d)
            else: d.accept(); d.reject()
            return True
        monkeypatch.setattr(learning_help_search, 'close_learning_libraries', settle)
        d._create_or_use('Synthetic World')
        assert o.results==([QDialog.Accepted] if change=='reentrant' else [])
        assert d._source_pending['value']==o.tag.id and len(o.state.calls)==1


def test_source_exception_keeps_partial_effect_uncertain_and_manual_retry(qt_test_scope):
    with actor(qt_test_scope) as o:
        def fail(): raise ValueError('Synthetic Tag saved; typed Source unavailable')
        o.state.callback=fail; o.d._create_or_use('Synthetic World')
        attempt=o.d._source_attempts[0]
        assert attempt['entered'] and not attempt['returned'] and isinstance(attempt['error'], ValueError)
        assert o.d._source_pending is None and not o.results and len(o.state.calls)==1
        o.state.callback=None; o.d._create_or_use('Synthetic World')
        assert len(o.state.calls)==2 and o.results==[QDialog.Accepted]


@pytest.mark.parametrize('stage', ['guard','source','empty','invalid','success'])
def test_restoration_raw_outcome_precedes_followup(qt_test_scope, monkeypatch, stage):
    with actor(qt_test_scope) as o:
        d=o.d; o.state.restore=True; restores=[]
        outcome=None if stage=='invalid' else SimpleNamespace(restored_ids=() if stage=='empty' else (o.tag.id,))
        def restore(*a, **k): restores.append(True); return outcome
        monkeypatch.setattr(owner, 'review_removed_identities', restore)
        def fail(): raise RuntimeError('Synthetic later failure')
        if stage=='guard': o.service.accept_verified_tag_write=fail
        if stage=='source': o.state.callback=fail
        d.search.setText('Removed World'); d._resolve_exact_search()
        attempt=d._source_attempts[0]
        assert attempt['phase']=='restoration' and attempt['returned'] and attempt['value'] is outcome
        assert len(restores)==1
        if stage in {'guard','invalid'}:
            assert attempt['error'] is not None and not o.state.calls and d._source_recovery_required
            d._resolve_exact_search(); assert len(restores)==1
        elif stage=='source':
            assert len(o.state.calls)==1 and d._source_attempts[1]['error'] is not None
            assert d._source_recovery_required
            d._resolve_exact_search(); assert len(restores)==1
        elif stage=='success': assert o.results==[QDialog.Accepted]
        else: assert not o.results and not o.state.calls and o.state.guards==0


def test_presentation_failure_does_not_erase_return(qt_test_scope, monkeypatch):
    with actor(qt_test_scope) as o:
        reading=None
        def returned():
            nonlocal reading
            reading=Reading(o.d); reading.show(); return o.tag.id
        o.state.callback=returned
        def fail(*a): raise RuntimeError('Synthetic presentation failure')
        monkeypatch.setattr(o.d.selection_notice, 'setText', fail)
        o.d._create_or_use('Synthetic World')
        assert o.d._source_pending['value']==o.tag.id
        assert isinstance(o.d._source_pending['presentation_error'], RuntimeError)
        assert len(o.state.calls)==1 and not o.results


def test_close_settlement_cannot_start_a_source_operation(qt_test_scope, monkeypatch):
    from qt_app import learning_help_search
    with actor(qt_test_scope) as o:
        def settle(_):
            o.d._create_or_use('Injected callback'); o.d._resolve_exact_search()
            return True
        monkeypatch.setattr(learning_help_search, 'close_learning_libraries', settle)
        o.d.reject()
        assert o.results==[QDialog.Rejected] and not o.state.calls and not o.d._source_attempts


@pytest.mark.parametrize('route', ['reject', 'close', 'escape'])
def test_cancel_keeps_saved_return_and_never_replays(qt_test_scope, route):
    with actor(qt_test_scope) as o:
        d=o.d; reading=None
        def returned():
            nonlocal reading
            reading=Reading(d); reading.show(); return o.tag.id
        o.state.callback=returned
        d._create_or_use('Synthetic World')
        def cancel():
            if route=='reject': d.reject()
            elif route=='close': d.close()
            else: QTest.keyClick(d, Qt.Key_Escape)
        cancel(); assert not o.results and d.isVisible()
        reading.refuse=False; reading.close(); cancel()
        d._create_or_use('again'); d.accept(); d.reject()
        assert o.results==[QDialog.Rejected] and len(o.state.calls)==1
        assert d._source_pending['returned'] and d._source_pending['value']==o.tag.id


@pytest.mark.parametrize('change', ['excluded', 'category'])
def test_return_cannot_bypass_role_or_exclusion(qt_test_scope, change):
    with actor(qt_test_scope) as o:
        if change=='excluded': o.d.exclude_ids.add(o.tag.id)
        else: o.tag.category='wrong-role'
        o.d._create_or_use('Synthetic World')
        assert o.d._source_pending['returned'] and not o.results
        assert not o.d.choose_button.isEnabled()


@pytest.mark.parametrize('theme', ['dark', 'light'])
def test_source_attention_captures(source_app, qt_test_scope, monkeypatch, theme):
    from test_learning_focused_help_ui import capture
    with actor(qt_test_scope, theme=theme) as o:
        reading=None
        def returned():
            nonlocal reading
            reading=Reading(o.d); reading.show(); return o.tag.id
        o.state.callback=returned
        o.d._create_or_use('Synthetic World')
        reading.refuse=False; reading.close(); qt_test_scope.settle(2)
        capture(o.d, theme+'-source', '01_return_held')
        assert len(o.state.calls)==1 and not o.results
    with actor(qt_test_scope, theme=theme) as o:
        o.state.callback=lambda: None
        o.d._create_or_use('Synthetic World'); qt_test_scope.settle(2)
        capture(o.d, theme+'-source', '02_invalid_return')
    with actor(qt_test_scope, theme=theme) as o:
        o.state.restore=True
        monkeypatch.setattr(owner, 'review_removed_identities', lambda *a, **k: SimpleNamespace(restored_ids=(o.tag.id,)))
        def fail(): raise RuntimeError('Synthetic guard unavailable after restoration')
        o.service.accept_verified_tag_write=fail
        o.d.search.setText('Removed World'); o.d._resolve_exact_search(); qt_test_scope.settle(2)
        capture(o.d, theme+'-source', '03_restored_followup_error')
