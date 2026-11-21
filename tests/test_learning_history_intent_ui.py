"""History reading-before-intent, synthetic widgets and captured calls only."""
from pathlib import Path
from types import SimpleNamespace
from contextlib import contextmanager
import pytest
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import QTreeWidgetItem
from shiboken6 import delete, isValid
from core.history_browser import BrowserSelection
from qt_app.history_versions_dialog import HistoryVersionsDialog
from test_learning_history_completion_ui import actor
from test_learning_setup_export_review_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font

LOAD = HistoryVersionsDialog.load_page
ACTIONS = ['load', 'clear', 'categories', 'compare', 'review', 'restore', 'index', 'recovery',
    'units', 'additional', 'tabs', 'filter', 'target', 'choice', 'bulk-current', 'bulk-historical']


@contextmanager
def ready(scope, monkeypatch, kind='versions'):
    with actor(scope, monkeypatch, kind) as host:
        d = host.d if kind == 'versions' else host.d.active_panel
        calls = []
        monkeypatch.setattr(d, '_launch', lambda *a, **kw: calls.append(('launch', a, kw)))
        d.recovery_handler = lambda image: calls.append(('recovery', image))
        d._index_image = Path('synthetic-image')
        d._cursor = 'synthetic-cursor'
        d._comparison = object()
        d._choice_reviewed = True
        selection = BrowserSelection(Path('synthetic-image'), version_id='synthetic-version')
        d._selected = {str(selection.image): selection}
        # Original controls with memory-only metadata. No service instantiation.
        target = QTreeWidgetItem(['Synthetic target'])
        target.setData(0, Qt.UserRole, selection)
        target.setFlags(target.flags() | Qt.ItemIsUserCheckable)
        d._rendering = True
        d.changes.addTopLevelItem(target)
        target.setCheckState(0, Qt.Checked)
        d._rendering = False
        with QSignalBlocker(d.image_filter):d.image_filter.addItem('Synthetic image', selection.image)
        row = SimpleNamespace(image=selection.image, label='tags', choice_key='tags', status='different',
            historical='[]', current='[]', proposed='[]', changed=True)
        d.render_choice_review(SimpleNamespace(rows=(row,), ready=True, message='Synthetic reviewed comparison'))
        d.comparison.selectRow(0)
        d._index_image = selection.image
        # Keep the target widget alive while its check signal returns;avoid
        # unrelated empty-record rendering by the existing deferred timer.
        monkeypatch.setattr(d._render_timer, 'start', lambda *a: None)
        d.update_actions()
        yield SimpleNamespace(d=d, host=host.d, calls=calls, target=target, row=row, results=host.results)


def snapshot(d):
    return (dict(d._selected), d._comparison, {k: dict(v) for k,v in d._choices.items()}, d._choice_reviewed,
        d._cursor, d.tabs.currentIndex(), d.image_filter.currentIndex(), d.units.currentIndex(),
        tuple(d.additional.item(i).checkState() for i in range(d.additional.count())))


def invoke(o, action):
    d = o.d
    if action == 'load': LOAD(d, reset=True)
    elif action == 'clear': d.clear_targets()
    elif action == 'categories': d.toggle_categories()
    elif action == 'compare': d.compare()
    elif action == 'review': d.review()
    elif action == 'restore': d.apply()
    elif action == 'index': d.update_index()
    elif action == 'recovery': d.open_recovery()
    elif action == 'units': d.units.setCurrentIndex(1)
    elif action == 'additional': d.additional.item(0).setCheckState(Qt.Checked)
    elif action == 'tabs': d.tabs.setCurrentIndex(1)
    elif action == 'filter': d.image_filter.setCurrentIndex(1)
    elif action == 'target': o.target.setCheckState(0, Qt.Unchecked)
    elif action == 'choice': d.comparison.cellWidget(0, 6).setCurrentIndex(2)
    else: d.choose_rows('current' if action == 'bulk-current' else 'historical')


@pytest.mark.parametrize('marker', ['collectigenLearningLibraryOwner', 'collectigenLearningSearchOwner'])
@pytest.mark.parametrize('action', ACTIONS)
def test_refused_reading_preserves_original_choice_and_requires_retry(qt_test_scope, monkeypatch, action, marker):
    with ready(qt_test_scope, monkeypatch) as o:
        d = o.d; before = snapshot(d)
        r = Reading(d, marker)
        invoke(o, action)
        assert snapshot(d) == before and not o.calls
        assert o.target.checkState(0) == Qt.Checked
        assert d.comparison.cellWidget(0,6).currentData() == ''
        assert r.isVisible() and 'choose this action again' in d.status.text()
        r.refuse = False; r.close()
        # Only the deliberate retry may change intent or start a captured call.
        invoke(o, action)
        if action in ['load','compare','review','restore','index','recovery','tabs','filter']:
            assert len(o.calls) == 1
        elif action == 'categories': assert not d.additional.isHidden()
        elif action == 'target': assert not d._selected
        elif action in ['choice','bulk-current','bulk-historical']: assert d._choices and not d._choice_reviewed
        else: assert snapshot(d) != before


@pytest.mark.parametrize('action', ['compare', 'restore', 'recovery', 'units', 'target', 'choice'])
@pytest.mark.parametrize('change', ['browser', 'jobs', 'comparison', 'task', 'choices', 'scope', 'destroy', 'reentrant', 'delivered', 'completing'])
def test_reading_settlement_rechecks_current_authority(qt_test_scope, monkeypatch, action, change):
    from qt_app import learning_help_search as helper
    with ready(qt_test_scope, monkeypatch) as o:
        d = o.d; before = snapshot(d); settled = []
        def settle(owner):
            settled.append(True)
            if change == 'browser': d.browser = object()
            elif change == 'jobs': d.jobs = object()
            elif change == 'comparison': d._comparison = object()
            elif change == 'task': d._task = SimpleNamespace(job_id=None)
            elif change == 'choices': d._choices['other-memory-image'] = {'tags':'current'}
            elif change == 'scope': d._cursor = 'changed-memory-cursor'
            elif change == 'delivered': d._history_delivered = True
            elif change == 'completing': d._history_completing = True
            elif change == 'destroy': delete(d)
            else:
                invoke(o, action); d.accept(); d.reject()
            return True
        with monkeypatch.context() as m:
            m.setattr(helper, 'close_learning_libraries', settle)
            invoke(o, action)
        assert len(settled) == 1 and not o.results
        if change == 'reentrant':
            assert len(o.calls) == (action in ['compare','restore','recovery'])
        else: assert not o.calls
        if isValid(d):
            if change != 'reentrant':
                assert d.units.currentIndex() == before[7]
                assert o.target.checkState(0) == Qt.Checked
                assert d.comparison.cellWidget(0,6).currentData() == ''
            d._task = None
            d._history_delivered = False
            d._history_completing = False


@pytest.mark.parametrize('kind', ['versions', 'embedded'])
def test_real_restore_control_preserves_reading_and_exact_captured_inputs(qt_test_scope, monkeypatch, kind):
    with ready(qt_test_scope, monkeypatch, kind) as o:
        comparison = o.d._comparison
        o.d._choices = {'synthetic-image': {'tags':'historical'}}
        o.d.update_actions()
        r = Reading(o.d, 'collectigenLearningLibraryOwner')
        o.d.apply_button.click()
        assert o.d._choice_reviewed and not o.calls
        r.refuse=False; r.close()
        o.d.apply_button.click()
        assert len(o.calls)==1 and o.calls[0][1][0]=='restore'
        operation = o.calls[0][1][1]; seen=[]; browser=o.d.browser
        browser.apply=lambda value,choices,cancelled: seen.append((value,choices))
        o.d.browser=object();o.d._choices['synthetic-image']['tags']='current'
        operation(lambda:False)
        assert seen==[(comparison,{'synthetic-image':{'tags':'historical'}})]


@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_history_reading_refusal_status(qt_test_scope, monkeypatch, guided_source_font, theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme)
    with ready(qt_test_scope,monkeypatch) as o:
        r=Reading(o.d,'collectigenLearningLibraryOwner')
        o.d.apply_button.click()
        assert not o.calls and o.d._choice_reviewed
        r.refuse=False;r.close()
        qt_test_scope.settle()
        capture(o.d,'history-reading',theme+'-reading-refused')
