"""Known-task history completion only; no browse, index, restore or recovery IO."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import os
import pytest
from PySide6.QtCore import Qt,Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QWidget
from shiboken6 import delete,isValid
from qt_app.history_versions_dialog import HistoryVersionsDialog
from qt_app.history_workspace_dialog import HistoryWorkspaceDialog
from test_learning_setup_export_review_ui import Reading


class MemoryPanel(QWidget):
    busyChanged=Signal(bool)
    restorationFinished=Signal(object)
    def __init__(self,jobs,parent):
        super().__init__(parent);self._task=None;self.calls=[];self._closing=False
    def activate(self):self.calls.append('activate')
    def invalidate(self):self.calls.append('invalidate')
    def shutdown(self):self.calls.append('shutdown');self._closing=True


@contextmanager
def actor(scope,monkeypatch,kind):
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    calls=[];autoload=[]
    def forbidden(*a,**kw):pytest.fail('No history/browser/index/compare/restore/recovery operation')
    class Browser:
        members=();operation_target=''
        def __getattr__(self,name):return forbidden
    jobs=SimpleNamespace(cancel=lambda job:calls.append(('cancel',job)))
    if kind in ['versions','embedded']:
        # Original constructor schedules this trigger. Consume it passively;
        # never instantiate a real browser/history service or task.
        monkeypatch.setattr(HistoryVersionsDialog,'load_page',lambda *a,**kw:autoload.append(kw))
        d=(HistoryVersionsDialog(Browser(),jobs,recovery_handler=forbidden) if kind=='versions'
            else HistoryWorkspaceDialog(jobs,image_browser=Browser(),recovery_handler=forbidden))
    else:
        d=HistoryWorkspaceDialog(jobs,domains=(('memory-one','Memory One',MemoryPanel),('memory-two','Memory Two',MemoryPanel)))
        d.domain.setCurrentIndex(1);d.domain.setCurrentIndex(0)
        for panel in d._panels.values():panel.calls.clear()
    results=[];d.finished.connect(results.append);scope.show(d,size=(1540,930))
    if kind in ['versions','embedded']:assert autoload==[{'reset':True}]
    try:yield SimpleNamespace(d=d,jobs=jobs,calls=calls,results=results,autoload=autoload)
    finally:
        if isValid(d):
            for child in d.findChildren(QDialog):
                if hasattr(child,'refuse'):child.refuse=False;child.close()
            if kind=='versions':d._task=None;d._render_timer.stop()
            else:
                for panel in d._panels.values():
                    panel._task=None
                    if isinstance(panel,HistoryVersionsDialog):panel._render_timer.stop()
            d.reject();scope.settle(2)


def result(d,route):
    if route.startswith('done-'):d.done({'done-accept':QDialog.Accepted,'done-reject':QDialog.Rejected,'done-other':42}[route])
    elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()


@pytest.mark.parametrize('kind',['versions','workspace','workspace-hidden'])
@pytest.mark.parametrize('route',['accept','reject','close','escape','done-accept','done-reject','done-other'])
def test_every_result_keeps_original_known_history_work(qt_test_scope,monkeypatch,kind,route):
    with actor(qt_test_scope,monkeypatch,'workspace' if kind.startswith('workspace') else kind) as o:
        target=o.d if kind=='versions' else (o.d._panels['memory-two'] if kind=='workspace-hidden' else o.d.active_panel)
        task=SimpleNamespace(job_id='memory-history-job');target._task=task
        result(o.d,route)
        assert target._task is task and o.d.isVisible() and not o.results
        if kind=='workspace-hidden':assert o.d.active_panel._task is None
        target._task=None # Supplied pointer release,not physical worker drain.
        result(o.d,route);assert len(o.results)==1
        o.d.accept();o.d.reject();assert len(o.results)==1


@pytest.mark.parametrize('kind',['versions','workspace'])
@pytest.mark.parametrize('route',['accept','reject','close','escape','done-accept','done-reject','done-other'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_idle_history_results_preserve_marked_reading(qt_test_scope,monkeypatch,kind,route,marker):
    with actor(qt_test_scope,monkeypatch,kind) as o:
        r=Reading(o.d,marker);result(o.d,route)
        assert o.d.isVisible() and not o.results
        if kind=='workspace':assert not o.d._closed
        r.refuse=False;r.close();result(o.d,route);assert len(o.results)==1


@pytest.mark.parametrize('kind,change',[('versions',c) for c in ['browser','jobs','serial','selection','comparison','task','reentrant','destroy']]+[('workspace',c) for c in ['jobs','panels','factories','active','closing','task','reentrant','destroy']])
def test_history_completion_rechecks_original_context(qt_test_scope,monkeypatch,kind,change):
    from qt_app import learning_help_search as helper
    with actor(qt_test_scope,monkeypatch,kind) as o:
        d=o.d;original={k:getattr(d,k) for k in (['browser','jobs','_serial','_selected','_comparison'] if kind=='versions' else ['jobs','_panels','_factories','_active','_closing'])}
        def settle(_):
            if change=='jobs':d.jobs=object()
            elif change=='browser':d.browser=object()
            elif change=='serial':d._serial+=1
            elif change=='selection':d._selected={'memory-image':object()}
            elif change=='comparison':d._comparison=object()
            elif change=='panels':d._panels=dict(d._panels,memory_added=MemoryPanel(o.jobs,d))
            elif change=='factories':d._factories=dict(d._factories,memory_added=lambda:None)
            elif change=='active':d._active='changed-memory-domain'
            elif change=='closing':d._closing=True
            elif change=='task':
                if kind=='versions':d._task=SimpleNamespace(job_id='late-memory-task')
                else:d.active_panel._task=object()
            elif change=='destroy':delete(d)
            else:d.accept()
            return True
        with monkeypatch.context() as m:
            m.setattr(helper,'close_learning_libraries',settle);d.done(QDialog.Accepted)
            assert bool(o.results)==(change=='reentrant')
        if isValid(d):
            for k,v in original.items():setattr(d,k,v)


def test_workspace_refused_reading_does_not_consume_closed_latch(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch,'workspace') as o:
        r=Reading(o.d.active_panel,'collectigenLearningLibraryOwner')
        o.d.reject();assert not o.d._closing and not o.d._closed and not o.results
        o.d._finish_close();assert not o.d._closed and not o.results
        r.refuse=False;r.close();o.d._finish_close()
        assert not o.results # Saving/closing reading does not retry the old click.
        o.d.reject()
        assert o.d._closed and o.results==[QDialog.Rejected]


@pytest.mark.parametrize('kind',['versions','workspace'])
def test_history_result_listener_can_delete_owner(qt_test_scope,monkeypatch,kind):
    with actor(qt_test_scope,monkeypatch,kind) as o:
        o.d.finished.connect(lambda _:delete(o.d));o.d.accept()
        assert not isValid(o.d) and o.results==[QDialog.Accepted]


def test_original_embedded_history_panel_keeps_parent_owned(qt_test_scope,monkeypatch):
    with actor(qt_test_scope,monkeypatch,'embedded') as o:
        panel=o.d.active_panel;task=SimpleNamespace(job_id='embedded-memory-task');panel._task=task
        o.d.accept();panel.reject()
        assert panel._task is task and not o.results and o.d._closing
        r=Reading(panel,'collectigenLearningLibraryOwner');panel._task=None
        o.d._finish_close();panel.reject()
        assert not o.results and not o.d._closed
        r.refuse=False;r.close();o.d.reject()
        assert o.results==[QDialog.Rejected] and o.d._closed and panel._history_delivered
