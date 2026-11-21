"""Exact intent chooser/reading checks;synthetic Path metadata,no image or model IO."""
from contextlib import contextmanager
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS
import ast,hashlib,json,os
import pytest
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QButtonGroup,QDialog,QMessageBox,QPushButton,QRadioButton
from shiboken6 import delete,isValid
from qt_app import image_change_goal_dialog as module
from qt_app import learning_help_search as helper
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import Reading,read,scroll
from test_learning_guided_review_completion_ui import guided_source_font

TOPIC='learning:image-change-goal';CONTEXT='image-change-goal'


@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    calls=[]
    def forbidden(*a,**kw):calls.append(True);pytest.fail('Image source/routing/model operation forbidden')
    monkeypatch.setattr(module,'open_image_change_goal',forbidden)
    monkeypatch.setattr(module,'choose_image_change_goal',forbidden)
    d=module.ImageChangeGoalDialog(Path('synthetic-absent/source.png'));finished=[]
    d.finished.connect(finished.append);qt_test_scope.show(d,size=(680,550))
    yield NS(d=d,finished=finished,calls=calls,scope=qt_test_scope)
    assert not calls
    if isValid(d):
        for child in d.findChildren(QDialog):
            if hasattr(child,'refuse'):child.refuse=False;child.close()
        d.reject()


def choose(d,key):
    button=d.buttons[key];QTest.mouseClick(button,Qt.LeftButton,pos=QPoint(8,button.height()//2))


def test_exact_goal_guide_and_retained_identity():
    from qt_app.help_content import IMAGE_CHANGE_GOAL_HELP,section_help
    corpus=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    article=next(x for x in corpus['topics'] if x['topic_id']==TOPIC)
    assert article['body']==IMAGE_CHANGE_GOAL_HELP==section_help(CONTEXT)
    assert article['contexts']==[CONTEXT] and helper.LEARNING_CONTEXT_TOPICS[CONTEXT]==TOPIC
    for phrase in ['Lanczos','ESRGAN','cannot recover missing detail','not a general blur',
        'lower-change','higher-change','Continue does not start a job','bytes stayed identical',
        'Save Note','never replays','Local Only']:
        assert phrase in article['body'],phrase
    snapshot=json.loads(Path('docs/patches/LRN-01G76A-reviewed-identity.json').read_bytes())
    p=Path(snapshot['previous_snapshot']['path']);prior=json.loads(p.read_bytes())
    assert hashlib.sha256(p.read_bytes()).hexdigest()==snapshot['previous_snapshot']['sha256']
    prefix=corpus['topics'][:prior['topic_count']]
    assert hashlib.sha256(json.dumps(prefix,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==snapshot['previous_topic_objects_sha256']
    assert [x['topic_id'] for x in corpus['topics'][prior['topic_count']:snapshot['topic_count']]]==[TOPIC]


@pytest.mark.parametrize('key',['faithful','detail','close','transform'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_goal_proposal_rolls_back_before_reading_and_requires_retry(owner,monkeypatch,key,marker):
    d=owner.d
    if key=='faithful':choose(d,'detail')
    original=d.selected_intent();seen=[];r=Reading(d,marker)
    close=helper.close_learning_libraries
    with monkeypatch.context() as m:
        def settle(o):seen.append(d.selected_intent());return close(o)
        m.setattr(helper,'close_learning_libraries',settle)
        choose(d,key)
    assert seen==[original] and d.selected_intent()==original and not owner.finished
    r.refuse=False;r.close();assert d.selected_intent()==original
    choose(d,key);assert d.selected_intent()==key


@pytest.mark.parametrize('route',['accept','reject','close','escape','done-accept','done-reject','done-other','continue','cancel'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_all_result_routes_retain_reading_before_intent(owner,route,marker):
    d=owner.d;choose(d,'transform');r=Reading(d,marker)
    def act():
        if route=='escape':QTest.keyClick(d,Qt.Key_Escape)
        elif route=='continue':QTest.mouseClick(d.continue_button,Qt.LeftButton)
        elif route=='cancel':QTest.mouseClick(d.actions.button(d.actions.StandardButton.Cancel),Qt.LeftButton)
        elif route.startswith('done-'):d.done({'done-accept':QDialog.Accepted,'done-reject':QDialog.Rejected,'done-other':42}[route])
        else:getattr(d,route)()
    act();assert not owner.finished and d.isVisible() and d.selected_intent()=='transform'
    r.refuse=False;r.close();assert not owner.finished
    act();assert len(owner.finished)==1 and d.selected_intent()=='transform'
    d.accept();d.reject();assert len(owner.finished)==1


@pytest.mark.parametrize('action',['choice','continue'])
@pytest.mark.parametrize('change',['source','group','button','mapping','selection','destroy','destroy-button','reentrant'])
def test_reading_rechecks_exact_chooser_context(owner,monkeypatch,action,change):
    d=owner.d;others=[]
    def settle(o):
        if change=='source':d._source=Path('synthetic-absent/replaced.png')
        elif change=='group':d.choices=QButtonGroup(d)
        elif change=='button':d.buttons['detail']=QRadioButton('replacement',d)
        elif change=='mapping':d.choices.setId(d.buttons['detail'],8)
        elif change=='selection':d._goal_index=2
        elif change=='destroy':delete(d)
        elif change=='destroy-button':delete(d.buttons['detail'])
        else:d.accept();choose(d,'transform')
        return True
    with monkeypatch.context() as m:
        m.setattr(helper,'close_learning_libraries',settle)
        choose(d,'detail') if action=='choice' else d.accept()
    if change=='reentrant':
        assert len(owner.finished)==(action=='continue')
        if action=='choice':assert d.selected_intent()=='detail'
    else:assert not owner.finished


@pytest.mark.parametrize('failed_save',[False,True])
@pytest.mark.parametrize('action',['choice','continue','cancel'])
def test_actual_isolated_note_preserves_intent_until_explicit_retry(owner,monkeypatch,library,failed_save,action):
    d=owner.d;guide,lib=read(d,library);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic image goal reading note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    save=library[0].save_note
    if failed_save:
        def unavailable(*a,**kw):raise OSError('Synthetic reading note storage unavailable')
        monkeypatch.setattr(library[0],'save_note',unavailable)
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    def act():
        if action=='choice':choose(d,'close')
        elif action=='continue':QTest.mouseClick(d.continue_button,Qt.LeftButton)
        else:d.reject()
    act();assert d.selected_intent()=='faithful' and not owner.finished and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',save)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note(TOPIC)=='Synthetic image goal reading note'
    lib.close();guide.close();assert not owner.finished and d.selected_intent()=='faithful'
    act()
    if action=='choice':assert d.selected_intent()=='close' and not owner.finished
    else:assert len(owner.finished)==1


@pytest.mark.parametrize('theme',['light','dark'])
def test_goal_help_f1_library_find_return(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);d=owner.d;choose(d,'detail');group=theme+'-image-goal-guide'
    capture(d,group,'01_goal_and_help');d.activateWindow();d.buttons['detail'].setFocus();wait_for(d.buttons['detail'].hasFocus)
    QTest.keyClick(d.buttons['detail'],Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    guide=d.help_button._help_dialog;assert guide.windowTitle()=='Choose an Image Change Goal Help'
    scroll(guide.guide,guide,group,'02_exact_guide');guide.close()
    guide,lib=read(d,library);assert lib._context==CONTEXT and lib._current.topic.topic_id==TOPIC
    r=lib._reader;scroll(r.guide,r,group,'03_offline_article')
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'not faithful pixel resizing');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert r.guide.textCursor().hasSelection();capture(r,group,'04_find_change_boundary')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton)
    lib.close();guide.close();assert d.selected_intent()=='detail' and not owner.finished
    capture(d,group,'05_same_goal')


@pytest.mark.parametrize('theme',['light','dark'])
def test_goal_default_and_reading_refusal_frames(owner,theme,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);d=owner.d;group=theme+'-image-goal-refusal'
    d.resize(660,430);owner.scope.settle()
    assert d.selected_intent()=='faithful';capture(d,group,'01_default_faithful')
    r=Reading(d,'collectigenLearningLibraryOwner')
    QTest.mouseClick(d.continue_button,Qt.LeftButton)
    assert not owner.finished and 'selected goal stays unchanged' in d.reading_status.text()
    capture(d,group,'02_continue_refused')
    r.refuse=False;r.close();assert not owner.finished


def test_delayed_help_search_holds_continue_without_replay(owner,monkeypatch):
    from core.learning_help_catalog import help_guide_topics
    entered,release=Event(),Event();d=owner.d
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([('synthetic:goal','Synthetic goal','## Choice\n\nReview.','synthetic:G76A')]))
    def held(*a,**kw):entered.set();assert release.wait(10);assert not kw['should_continue']();raise InterruptedError('Synthetic search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton)
    search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'choice');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        QTest.mouseClick(d.continue_button,Qt.LeftButton);assert not owner.finished and d.isVisible()
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible())
        guide.close();assert not owner.finished
        QTest.mouseClick(d.continue_button,Qt.LeftButton);assert owner.finished==[QDialog.Accepted]
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
