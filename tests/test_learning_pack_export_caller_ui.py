"""Original caller/modal review with intercepted inspection/chooser/publisher only."""
from pathlib import Path
from types import SimpleNamespace as NS
import os
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QWidget,QVBoxLayout,QLabel,QPushButton,QFileDialog
from shiboken6 import isValid,delete

from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_setup_export_review_ui import Reading,read
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def caller(qt_test_scope,monkeypatch,tmp_path):
    import core
    from core.paths import USER_DATA_DIR
    from core.knowledge_pack import KnowledgePackExportPlan,KnowledgePackContentFinding
    from qt_app import knowledge_pack_actions as actions
    from qt_app.knowledge_pack_dialog import KnowledgePackExportDialog
    from qt_app.modal_feedback import FeedbackEnabledDialog
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    forbidden=[]
    def never(*a,**kw):forbidden.append(True);pytest.fail('Actualpack planner/export/import forbidden')
    for name in ('plan_knowledge_pack_export','export_knowledge_pack','plan_knowledge_pack_import','import_knowledge_pack'):
        monkeypatch.setattr(core,name,never)
    monkeypatch.setattr(QFileDialog,'getOpenFileName',never)
    window=FeedbackEnabledDialog();layout=QVBoxLayout(window);page=QWidget(window);layout.addWidget(page)
    body=QVBoxLayout(page);body.addWidget(QLabel('Synthetic reusable Knowledge caller'))
    button=QPushButton('Export Knowledge Pack…');body.addWidget(button);body.addStretch(1)
    events=[];errors=[];readers=[];dialogs=[]
    plan=KnowledgePackExportPlan('synthetic-authority','explicit',(('tags',2),),(KnowledgePackContentFinding('synthetic','Synthetic reviewed content','explicit','Synthetic conservative Explicit boundary'),))
    o=NS(window=window,page=page,button=button,events=events,errors=errors,readers=readers,dialogs=dialogs,
        plan=plan,actions=actions,scope=qt_test_scope,response='export',when='',target=tmp_path/'synthetic-export.zip',group=None,
        plan_error=False,publish_error=False,dialog_hook=None,chooser_hook=None,plan_count=0)
    def drive():
        d=next((d for d in page.findChildren(KnowledgePackExportDialog) if d.isVisible()),None)
        try:
            assert d is not None;dialogs.append(d)
            if o.group:capture(d,o.group,'01_original_review')
            if o.when=='after-review':readers.append(Reading(window,'collectigenLearningLibraryOwner'))
            if o.dialog_hook:o.dialog_hook(d)
            if o.response=='export':QTest.mouseClick(d.export_button,Qt.LeftButton)
            else:d.reject()
        except BaseException as exc:
            errors.append(exc)
            if d is not None:d.reject()
    def inspect(root):
        events.append(('inspect',root));o.plan_count+=1
        if o.plan_error:raise OSError('Synthetic inspection unavailable')
        if plan.can_export:QTimer.singleShot(0,drive)
        return plan
    def choose(*a,**kw):
        events.append(('choose',))
        if o.when=='after-destination':readers.append(Reading(window,'collectigenLearningLibraryOwner'))
        if o.chooser_hook:o.chooser_hook()
        return (str(o.target) if o.target else '', 'ZIP archive (*.zip)')
    def publish(root,path,*,plan):
        events.append(('publish',root,path,plan))
        if o.publish_error:raise OSError('Synthetic publication refused')
        return path  # Intercepted acknowledgement only;no file is written.
    monkeypatch.setattr(actions,'plan_knowledge_pack_export',inspect)
    monkeypatch.setattr(actions,'export_knowledge_pack',publish)
    monkeypatch.setattr(QFileDialog,'getSaveFileName',choose)
    button.clicked.connect(lambda:actions.export_pack(page));qt_test_scope.show(window,size=(900,500))
    yield o
    assert not forbidden and not errors
    assert not (tmp_path/'synthetic-export.zip').exists()
    for r in readers:
        if isValid(r):r.refuse=False;r.close()
    if isValid(window):delete(window)


def dispatch(o):
    QTest.mouseClick(o.button,Qt.LeftButton);assert not o.errors,o.errors


def test_parent_owned_refusing_reading_precedes_inspection(caller):
    o=caller;r=Reading(o.window,'collectigenLearningLibraryOwner');o.readers.append(r)
    dispatch(o);assert o.events==[]
    r.refuse=False;r.close();o.scope.settle(2);assert o.events==[]
    dispatch(o);assert [e[0] for e in o.events]==['inspect','choose','publish']


@pytest.mark.parametrize('when',['after-review','after-destination'])
def test_late_reading_blocks_next_handoff_without_replay(caller,when):
    o=caller;o.when=when;dispatch(o)
    assert [e[0] for e in o.events]==(['inspect'] if when=='after-review' else ['inspect','choose'])
    o.readers[-1].refuse=False;o.readers[-1].close();o.scope.settle(2)
    assert all(e[0]!='publish' for e in o.events)
    o.when='';dispatch(o);assert [e[0] for e in o.events].count('publish')==1 and o.plan_count==2


@pytest.mark.parametrize('stage',['reading','review','destination'])
def test_reentrant_same_window_intents_drop_before_new_inspection(caller,monkeypatch,stage):
    from qt_app import learning_help_search as helper
    o=caller;old=helper.close_learning_libraries;seen=[]
    def nested():o.actions.export_pack(o.page)
    if stage=='reading':
        def settle(owner):
            if not seen:seen.append(True);nested()
            return old(owner)
        monkeypatch.setattr(helper,'close_learning_libraries',settle)
    elif stage=='review':o.dialog_hook=lambda d:nested()
    else:o.chooser_hook=nested
    dispatch(o);assert [e[0] for e in o.events]==['inspect','choose','publish']
    assert not o.window._knowledge_pack_export_busy


@pytest.mark.parametrize('kind',['cancel-review','cancel-destination','empty','inspection-error','publication-error'])
def test_original_stop_error_routes_keep_order_and_release_owner(caller,kind):
    o=caller
    if kind=='cancel-review':o.response='cancel'
    elif kind=='cancel-destination':o.target=None
    elif kind=='empty':object.__setattr__(o.plan,'summary',(('tags',0),))
    elif kind=='inspection-error':o.plan_error=True
    else:o.publish_error=True
    dispatch(o);assert not o.window._knowledge_pack_export_busy
    expected=['inspect'] if kind in ('cancel-review','empty','inspection-error') else ['inspect','choose'] if kind=='cancel-destination' else ['inspect','choose','publish']
    assert [e[0] for e in o.events]==expected


def test_window_scope_changed_during_destination_refuses_publication(caller):
    o=caller;other=QDialog()
    o.chooser_hook=lambda:o.page.setParent(other)
    dispatch(o);assert [e[0] for e in o.events]==['inspect','choose']
    o.page.setParent(o.window);delete(other)


def test_reading_error_refuses_and_releases_without_inspection(caller,monkeypatch):
    from qt_app import learning_help_search as helper
    o=caller;old=helper.close_learning_libraries
    def fail(*a,**kw):raise RuntimeError('Synthetic reading completion unavailable')
    monkeypatch.setattr(helper,'close_learning_libraries',fail);dispatch(o)
    assert not o.events and not o.window._knowledge_pack_export_busy
    monkeypatch.setattr(helper,'close_learning_libraries',old);dispatch(o)
    assert [e[0] for e in o.events]==['inspect','choose','publish']


@pytest.mark.parametrize('kind',['none','deleted'])
def test_missing_or_deleted_owner_cannot_start_inspection(caller,kind):
    o=caller;parent=None
    if kind=='deleted':parent=QWidget();delete(parent)
    o.actions.export_pack(parent);assert not o.events


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_original_caller_review_and_intercepted_publication_status(caller,theme,guided_source_font,monkeypatch):
    from qt_app.theme import apply_theme
    o=caller;apply_theme(o.scope.app,theme);o.group=theme+'-pack-caller'
    dispatch(o);assert [e[0] for e in o.events]==['inspect','choose','publish']
    assert o.events[-1][2]==o.target and o.events[-1][3] is o.plan
    capture(o.window,o.group,'02_intercepted_acknowledgement')
    from qt_app import learning_help_search as helper
    def fail(*a,**kw):raise RuntimeError('Synthetic reading unavailable')
    monkeypatch.setattr(helper,'close_learning_libraries',fail);dispatch(o)
    assert len(o.events)==3 and not o.window._knowledge_pack_export_busy
    capture(o.window,o.group,'03_reading_error')


def test_parent_exact_guide_dirty_note_refuses_before_caller_inspection(caller,library,monkeypatch):
    from qt_app import learning_help_search as helper
    from PySide6.QtWidgets import QMessageBox
    o=caller;lib=helper.show_learning_library(o.window,context='knowledge-pack-export-review')
    wait_for(lambda:lib._task is None and lib._reader is not None);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic caller reading note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    dispatch(o);assert lib._note_dirty() and not o.events
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close()
    o.scope.settle(2);assert not o.events
    dispatch(o);assert [e[0] for e in o.events]==['inspect','choose','publish']


def test_connected_phase_guide_body_context_and_prior_topics():
    import json
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    topic=next(x for x in json.loads(Path('resources/learning/bundled_topics.json').read_bytes())['topics'] if x['topic_id']=='learning:knowledge-pack-export-review')
    assert topic['body']==SECTION_HELP['knowledge-pack-export-review']
    assert LEARNING_CONTEXT_TOPICS['knowledge-pack-export-review']==topic['topic_id']
    assert 'If the review is already closed, or has not opened yet' in topic['body']
    assert 'Closing a reader never replays export approval' in topic['body']


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_caller_exact_guide_explains_ended_intent_before_retry(caller,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=caller;apply_theme(o.scope.app,theme)
    def reading(d):
        guide,lib=read(d,library);reader=lib._reader
        assert lib._context=='knowledge-pack-export-review'
        QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'review is already closed');QTest.keyClick(reader.find_text,Qt.Key_Return)
        assert reader.guide.textCursor().hasSelection();capture(reader,theme+'-caller-reading-phases','exact_retry_guidance')
        reader.guide.setFocus();QTest.keyClick(reader.guide,Qt.Key_End,Qt.ControlModifier)
        capture(reader,theme+'-caller-reading-phases','exact_retry_guidance_tail')
        reader.close();lib.close();guide.close()
    o.dialog_hook=reading;dispatch(o)
    assert [e[0] for e in o.events]==['inspect','choose','publish']
