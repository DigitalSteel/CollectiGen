"""Exact final caller ordering over inert owners; no Organizer/Root construction."""
import ast,sys,types
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from PySide6.QtCore import QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QWidget,QLabel,QVBoxLayout,QApplication,QMessageBox
from PySide6.QtTest import QTest
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def caller(monkeypatch):
    # Original relative reading import is an explicit inert seam, not a live Library.
    package=types.ModuleType('close_source_seam');package.__path__=[]
    reading=types.ModuleType('close_source_seam.learning_help_search');reading.close_learning_libraries=lambda owner:True
    monkeypatch.setitem(sys.modules,package.__name__,package);monkeypatch.setitem(sys.modules,reading.__name__,reading)
    tree=ast.parse((ROOT/'qt_app/main_window.py').read_bytes());owner=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='TagManagerWindow');node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name=='closeEvent')
    def build(base,message):
        ns={'__name__':'close_source_seam.window','__package__':'close_source_seam','Base':base,'QCloseEvent':QCloseEvent,'QMessageBox':message,'QTimer':QTimer}
        cls=ast.ClassDef(name='TagManagerWindow',bases=[ast.Name(id='Base',ctx=ast.Load())],keywords=[],body=[node],decorator_list=[])
        exec(compile(ast.fix_missing_locations(ast.Module(body=[cls],type_ignores=[])),'exact-final-close-caller','exec'),ns)
        return ns['TagManagerWindow']
    return build


class Event:
    def __init__(self):self.accepted=False;self.ignored=False
    def ignore(self):self.ignored=True


class Base:
    def closeEvent(self,event):event.accepted=True;self.trace.append('base-close')


def setup(window,result):
    window.trace=[];window.result=result;window._scan_thread=None;window.ui_test=True
    window._derived_refresh_event_callback=object();window._long_operation_event_callback=object()
    window._review_page_preparation=object();window._dataset_page_preparation=object();window._dataset_preparation_shutdown=False
    window._review_page_task=NS(cancel=lambda:window.trace.append('cancel-review'))
    window._dataset_page_task=NS(cancel=lambda:window.trace.append('cancel-dataset'))
    window._pending_dataset_page_actions=[object(),object()]
    window._finish_knowledge_editor_wait=lambda:window.trace.append('finish-editor-wait')
    def drain(**kwargs):
        assert kwargs=={'wait':True,'timeout':2.0};window.trace.append('drain');return window.result
    window.state=NS(shutdown_background_jobs=drain,events=NS(unsubscribe=lambda name,callback:window.trace.append('unsubscribe-'+name)))
    return dict(review=window._review_page_task,dataset=window._dataset_page_task,review_preparation=window._review_page_preparation,dataset_preparation=window._dataset_page_preparation,actions=window._pending_dataset_page_actions,values=tuple(window._pending_dataset_page_actions))


def retained(window,before):
    assert window._review_page_task is before['review'] and window._dataset_page_task is before['dataset']
    assert window._review_page_preparation is before['review_preparation'] and window._dataset_page_preparation is before['dataset_preparation']
    assert window._pending_dataset_page_actions is before['actions'] and tuple(before['actions'])==before['values']
    assert not window._dataset_preparation_shutdown


def cleaned(window):
    assert window._review_page_task is None and window._dataset_page_task is None
    assert window._review_page_preparation is None and window._dataset_page_preparation is None
    assert window._pending_dataset_page_actions==[] and window._dataset_preparation_shutdown
    assert window.trace.count('drain')>=1
    for event in ['cancel-review','cancel-dataset','finish-editor-wait','unsubscribe-derived_refresh_changed','unsubscribe-long_operation_changed']:assert window.trace.count(event)==1
    assert window.trace.index('drain')<window.trace.index('cancel-review')


@pytest.mark.parametrize('result',[False,None])
def test_false_or_unconfirmed_drain_preserves_owners(caller,result):
    warnings=[];window=caller(Base,NS(warning=lambda *args:warnings.append(args[1:])) )();before=setup(window,result);event=Event()
    window.closeEvent(event)
    assert event.ignored and not event.accepted and len(warnings)==1
    retained(window,before);assert window.trace==['drain']


def test_true_drain_cleans_up_once_before_accept(caller):
    window=caller(Base,NS(warning=lambda *args:pytest.fail('Unexpected warning')))();setup(window,True);event=Event();window.closeEvent(event)
    assert event.accepted and not event.ignored;cleaned(window)
    assert window.trace.count('base-close')==1 and window.trace[-1]=='base-close'


def test_deliberate_retry_after_false_cleans_up_once(caller):
    window=caller(Base,NS(warning=lambda *args:None))();before=setup(window,False);first=Event();window.closeEvent(first);retained(window,before)
    window.result=True;second=Event();window.closeEvent(second)
    assert first.ignored and second.accepted;cleaned(window);assert window.trace.count('drain')==2


@pytest.mark.parametrize('theme',['light','dark'])
def test_generated_qt_close_warning_and_deliberate_retry(caller,qt_test_scope,theme,guided_source_font):
    from qt_app.theme import apply_theme
    scope=qt_test_scope;apply_theme(scope.app,theme);window=caller(QWidget,QMessageBox)();before=setup(window,False)
    layout=QVBoxLayout(window);layout.addWidget(QLabel('Generated final-Close caller only — no Organizer/Root or actual background job'))
    scope.show(window,size=(850,240));errors=[];seen=[];watch=QTimer(window);watch.setSingleShot(True)
    def timeout():
        errors.append('Close warning deadline');box=QApplication.activeModalWidget()
        if isinstance(box,QMessageBox):box.reject()
    def inspect():
        box=QApplication.activeModalWidget()
        try:
            assert isinstance(box,QMessageBox) and box.windowTitle()=='Close needs attention'
            assert 'window remains open' in box.text();retained(window,before)
            capture(box,theme,'00_close_drain_refusal');seen.append(True)
        except BaseException as error:errors.append(repr(error))
        if isinstance(box,QMessageBox):box.accept()
    watch.timeout.connect(timeout);watch.start(8000);QTimer.singleShot(0,inspect)
    try:assert not window.close()
    finally:watch.stop()
    assert not errors and seen==[True],errors
    assert window.isVisible();retained(window,before);assert window.trace==['drain']
    window.result=True;assert window.close();cleaned(window);assert not window.isVisible()
