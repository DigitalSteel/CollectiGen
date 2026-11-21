"""Original Tag lifetime adapter with weak synthetic page;no Tag writes/factory."""
from types import SimpleNamespace as NS
from pathlib import Path
import os,weakref,gc,pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QLineEdit,QPushButton,QMessageBox
from shiboken6 import delete,isValid
from test_learning_setup_export_review_ui import Reading
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_guided_review_completion_ui import guided_source_font


class Page:
    def __init__(self):
        self._tag_save_task=None;self._modifier_policy_save_task=None;self._tag_identity_setup_task=None
        self.current_tag_id='synthetic-original';self.messages=[]
    def _set_tag_save_status(self,message,**kw):
        self.messages.append(message)
        label=getattr(self,'status_label',None)
        if label is not None and isValid(label):label.setText(message)


@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    from qt_app import knowledge_page as ui
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    actors=[];forbidden_calls=[]
    def forbidden(*a,**kw):forbidden_calls.append(True);pytest.fail('Actual Tag editor/factory/save/discard forbidden')
    for name in ('__init__','_show_tag_editor_dialog','_flush_tag_save','_discard_unsaved_tag_changes'):
        monkeypatch.setattr(ui.KnowledgePage,name,forbidden)
    def make(callback=True):
        page=Page();parent=QDialog();d=ui._TagDetailsDialog(parent,page);page._active_tag_editor_dialog=d
        layout=QVBoxLayout(d);layout.addWidget(QLabel('Synthetic Tag editor lifetime harness'))
        draft=QLineEdit('Retained synthetic Tag draft');layout.addWidget(draft)
        status=QLabel('No actual Tag writer or factory runs.');status.setWordWrap(True);page.status_label=status;layout.addWidget(status)
        button=QPushButton('Close');button.clicked.connect(d.reject);layout.addWidget(button)
        finished=[];d.finished.connect(finished.append);calls=[]
        if callback:d.request_close=lambda:calls.append('request')
        qt_test_scope.show(d,size=(920,420))
        o=NS(d=d,parent=parent,page=page,draft=draft,button=button,calls=calls,finished=finished,scope=qt_test_scope);actors.append(o);return o
    o=make();o.make=make;yield o
    assert not forbidden_calls
    for a in reversed(actors):
        if isValid(a.d):
            for r in a.d.findChildren(Reading):r.refuse=False;r.close()
            delete(a.d)
        if isValid(a.parent):delete(a.parent)


def route(d,name):
    if name=='accept':d.accept()
    elif name=='done-accept':d.done(QDialog.Accepted)
    elif name=='reject':d.reject()
    elif name=='done-reject':d.done(QDialog.Rejected)
    elif name=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:d.close()


@pytest.mark.parametrize('name',['accept','done-accept','reject','done-reject','escape','close'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_refusal_precedes_every_result_and_request_callback(owner,name,marker):
    o=owner;d=o.d;r=Reading(d,marker);route(d,name)
    assert not o.finished and not o.calls and d.isVisible() and o.draft.text()=='Retained synthetic Tag draft'
    r.refuse=False;r.close();o.scope.settle(2);assert not o.finished and not o.calls


@pytest.mark.parametrize('task',['_tag_save_task','_modifier_policy_save_task','_tag_identity_setup_task'])
@pytest.mark.parametrize('name',['accept','done-accept','reject','done-reject','escape','close'])
def test_known_page_task_markers_hold_all_routes_until_explicit_retry(owner,task,name):
    o=owner;marker=object();setattr(o.page,task,marker);route(o.d,name)
    assert not o.finished and not o.calls and getattr(o.page,task) is marker
    setattr(o.page,task,None);o.scope.settle(2);assert not o.finished and not o.calls
    o.d.accept();assert o.finished==[QDialog.Accepted]


@pytest.mark.parametrize('result',[QDialog.Accepted,QDialog.Rejected])
def test_callback_can_propose_one_result_after_returning_normally(owner,result):
    o=owner;d=o.d;inside=[]
    def request():
        o.calls.append('request');d.accept() if result==QDialog.Accepted else d.reject()
        inside.append(tuple(o.finished))
    d.request_close=request;d.reject()
    assert inside==[()] and o.calls==['request'] and o.finished==[result]
    d.accept();d.reject();d.done(result);assert o.finished==[result]


def test_callback_deferral_is_not_inferred_acceptance_and_later_saved_return_can_finish(owner):
    o=owner;d=o.d;d.reject();assert o.calls==['request'] and not o.finished
    o.page.current_tag_id='synthetic-created-after-save';d.accept()
    assert o.finished==[QDialog.Accepted] and o.calls==['request']


@pytest.mark.parametrize('result',[QDialog.Accepted,QDialog.Rejected])
def test_late_reading_keeps_callback_proposal_without_replaying_callback(owner,result):
    o=owner;d=o.d;readers=[]
    def request():
        o.calls.append('request');readers.append(Reading(d,'collectigenLearningLibraryOwner'));d.done(result)
    d.request_close=request;d.reject()
    assert o.calls==['request'] and not o.finished
    readers[0].refuse=False;readers[0].close();o.scope.settle(2)
    assert not o.finished and o.calls==['request']
    d.reject();assert o.finished==[result] and o.calls==['request']


def test_callback_accept_then_exception_cannot_deliver_or_replay(owner):
    o=owner;d=o.d
    def request():o.calls.append('effect-reported');d.accept();raise RuntimeError('Synthetic callback stopped after a proposal')
    d.request_close=request;d.reject()
    assert o.calls==['effect-reported'] and not o.finished
    d.reject();d.accept();d.done(QDialog.Rejected)
    assert not o.finished and o.calls==['effect-reported']


def test_reading_prompt_reentry_cannot_queue_result_or_start_callback(owner,monkeypatch):
    from qt_app import learning_help_search as helper
    o=owner;d=o.d;old=helper.close_learning_libraries;seen=[]
    def settle(parent):
        if parent is d and not seen:
            seen.append(True);d.accept();d.reject();d.done(QDialog.Accepted);assert not o.finished and not o.calls
        return old(parent)
    monkeypatch.setattr(helper,'close_learning_libraries',settle);d.reject()
    assert o.calls==['request'] and not o.finished


@pytest.mark.parametrize('when',['reading','callback'])
@pytest.mark.parametrize('mutation',['page','parent','callback','active-editor'])
def test_owner_context_drift_cannot_invoke_or_deliver_old_close(owner,monkeypatch,when,mutation):
    from qt_app import learning_help_search as helper
    o=owner;d=o.d;replacement=Page();parent=QDialog();old=helper.close_learning_libraries;seen=[]
    def change():
        if mutation=='page':d._knowledge_page=weakref.ref(replacement)
        elif mutation=='parent':d.setParent(parent)
        elif mutation=='callback':d.request_close=lambda:o.calls.append('wrong-callback')
        else:o.page._active_tag_editor_dialog=parent
    def request():o.calls.append('request');change();d.accept()
    if when=='callback':d.request_close=request
    else:
        def settle(target):
            if target is d and not seen:seen.append(True);change()
            return old(target)
        monkeypatch.setattr(helper,'close_learning_libraries',settle)
    d.reject();assert not o.finished
    assert o.calls==(['request'] if when=='callback' else [])
    d.setParent(o.parent);delete(parent)


def test_absent_page_keeps_draft_without_false_completion(owner):
    o=owner.make(callback=False);ref=o.d._knowledge_page;o.page=None;gc.collect();assert ref() is None
    o.d.accept();o.d.reject();assert not o.finished and o.draft.text()=='Retained synthetic Tag draft'


@pytest.mark.parametrize('name',['accept','done-accept','reject','done-reject','escape','close'])
def test_without_request_callback_ordinary_result_finishes_once(owner,name):
    o=owner.make(callback=False);route(o.d,name)
    expected=QDialog.Accepted if name in ('accept','done-accept') else QDialog.Rejected
    assert o.finished==[expected]
    o.d.accept();o.d.reject();assert o.finished==[expected]


@pytest.mark.parametrize('task',['_tag_save_task','_modifier_policy_save_task','_tag_identity_setup_task'])
@pytest.mark.parametrize('when',['reading','callback'])
def test_new_task_marker_holds_result_without_callback_replay(owner,monkeypatch,task,when):
    from qt_app import learning_help_search as helper
    o=owner;d=o.d;old=helper.close_learning_libraries;seen=[]
    def request():
        o.calls.append('request')
        if when=='callback':setattr(o.page,task,object())
        d.accept()
    d.request_close=request
    if when=='reading':
        def settle(target):
            if target is d and not seen:seen.append(True);setattr(o.page,task,object())
            return old(target)
        monkeypatch.setattr(helper,'close_learning_libraries',settle)
    d.reject();assert not o.finished
    assert o.calls==(['request'] if when=='callback' else [])
    setattr(o.page,task,None);o.scope.settle(2);assert not o.finished
    d.reject();assert o.finished==[QDialog.Accepted] and o.calls==['request']


@pytest.mark.parametrize('propose_after',[False,True])
def test_real_nested_modal_drops_injected_results_before_callback_decision(owner,propose_after):
    o=owner;d=o.d;inside=[]
    def request():
        o.calls.append('request');modal=QDialog(d);modal.setModal(True)
        def inject():
            d.accept();d.reject();d.done(QDialog.Accepted)
            inside.append((tuple(o.finished),d._tag_request_current['result']))
            modal.accept()
        QTimer.singleShot(0,inject);modal.exec();delete(modal)
        if propose_after:d.reject()
    d.request_close=request;d.reject()
    assert inside==[((),None)] and o.calls==['request']
    assert o.finished==([QDialog.Rejected] if propose_after else [])


def test_retained_receipt_does_not_keep_page_alive(owner):
    o=owner;o.d.reject();assert o.calls==['request']
    ref=weakref.ref(o.page);o.page=None;gc.collect();assert ref() is None
    o.d.accept();assert not o.finished


@pytest.mark.parametrize('failed_save',[False,True])
def test_real_independent_notes_hold_visible_close_until_explicit_retry(owner,library,monkeypatch,failed_save):
    from qt_app import learning_help_search as helper
    # Reuse an existing guide only to exercise independent note ownership;
    # this adapter adds no whole-Tag-editor guide or contextual entry.
    o=owner;lib=helper.show_learning_library(o.d,context='tag-category-change')
    wait_for(lambda:lib._task is None and lib._reader is not None)
    lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton)
    QTest.keyClicks(lib.note,'Synthetic independent Tag lifetime note')
    saved=library[0].save_note;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    if failed_save:
        def fail(*a,**kw):raise OSError('Synthetic independent note save unavailable')
        monkeypatch.setattr(library[0],'save_note',fail)
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    QTest.mouseClick(o.button,Qt.LeftButton)
    assert not o.calls and not o.finished and lib._note_dirty() and o.d.isVisible()
    monkeypatch.setattr(library[0],'save_note',saved)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();o.scope.settle(2)
    assert not o.calls and not o.finished
    QTest.mouseClick(o.button,Qt.LeftButton);assert o.calls==['request'] and not o.finished
    o.d.accept();assert o.finished==[QDialog.Accepted]


def test_real_active_help_search_holds_close_without_automatic_replay(owner,monkeypatch):
    from threading import Event
    from core.learning_help_catalog import help_guide_topics
    from qt_app import learning_help_search as helper
    o=owner;entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:tag-lifetime','Synthetic Tag lifetime','## Close\n\nSynthetic only.','synthetic:G86A')])
    def held(*a,**kw):
        entered.set();assert release.wait(10)
        assert not kw['should_continue']();raise InterruptedError('Synthetic search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held)
    search=helper.LearningHelpSearchDialog(o.d,topics=topics);o.scope.show(search,size=(800,550))
    try:
        QTest.keyClicks(search.query,'close');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        QTest.mouseClick(o.button,Qt.LeftButton);assert not o.calls and not o.finished
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible())
        assert not o.calls and not o.finished
        QTest.mouseClick(o.button,Qt.LeftButton);assert o.calls==['request']
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_adapter_retention_states(owner,theme,guided_source_font):
    from qt_app.theme import apply_theme
    from PySide6.QtWidgets import QApplication
    apply_theme(QApplication.instance(),theme);o=owner
    group=theme+'-tag-lifetime'
    capture(o.d,group,'01_retained_draft')
    r=Reading(o.d,'collectigenLearningLibraryOwner');QTest.mouseClick(o.button,Qt.LeftButton)
    assert not o.calls and not o.finished;capture(o.d,group,'02_reading_refusal')
    r.refuse=False;r.close();o.page._tag_save_task=object();QTest.mouseClick(o.button,Qt.LeftButton)
    assert not o.calls and not o.finished;capture(o.d,group,'03_active_save')
    o.page._tag_save_task=None
    # Earlier refused attempts pinned the original callback; use a fresh adapter
    # for this distinct callback-error state rather than weakening the source guard.
    q=owner.make(callback=False);q.d.request_close=lambda:(_ for _ in ()).throw(RuntimeError('Synthetic callback failure'))
    QTest.mouseClick(q.button,Qt.LeftButton);assert not q.finished
    capture(q.d,group,'04_callback_error')
