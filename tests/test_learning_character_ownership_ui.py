"""Original ownership class with detached metadata;no editor/service/image saves."""
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS
import hashlib,json,os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QMessageBox,QPushButton
from shiboken6 import delete,isValid
from qt_app import learning_help_search as helper
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import Reading,read,scroll
from test_learning_guided_review_completion_ui import guided_source_font

TOPIC='learning:character-ownership';CONTEXT='character-ownership'


@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    from core import CharacterOwnerChoice,CharacterOwnershipFact,CharacterOwnershipView,CharacterOwnershipService
    from qt_app.image_data_editor import CharacterOwnershipDialog,ImageDataEditor
    calls=[]
    def forbidden(*a,**kw):calls.append(True);pytest.fail('No actual parent editor/ownership service/save operation')
    monkeypatch.setattr(ImageDataEditor,'__init__',forbidden)
    monkeypatch.setattr(CharacterOwnershipService,'set_fact_owners',forbidden)
    view=CharacterOwnershipView(owners=(
        CharacterOwnerChoice('retained:hero','hero-tag','hero','assignment-hero','Synthetic Hero',True),
        CharacterOwnerChoice('new:rival','rival-tag','rival','','Synthetic Rival',False)),
        facts=(CharacterOwnershipFact('hair-tag','synthetic long hair','appearance_body','',('retained:hero',),('appearance',),1),
            CharacterOwnershipFact('eyes-tag','synthetic blue eyes','appearance_body','',(),()),
            CharacterOwnershipFact('outfit-tag','synthetic outfit','character_outfit','synthetic-outfit',('retained:hero',),(),2)))
    d=CharacterOwnershipDialog(view);finished=[];d.finished.connect(finished.append)
    qt_test_scope.show(d,size=(720,520))
    yield NS(d=d,finished=finished,calls=calls,scope=qt_test_scope,view=view)
    assert not calls
    if isValid(d):
        d.view=view
        for child in d.findChildren(QDialog):
            if hasattr(child,'refuse'):child.refuse=False;child.close()
        d.reject()


def ready(d):
    d.fact.setCurrentIndex(1)
    d.owners.topLevelItem(0).setCheckState(0,Qt.Checked)
    d.group.setCurrentIndex(d.group.findData('appearance'))
    assert d.apply_button.isEnabled()


def draft(d):return (d.selection(),d._draft_values(),d.apply_button.isEnabled(),d.group.isVisible(),d.status.text())


def test_exact_ownership_guide_and_retained_identity():
    from qt_app.help_content import CHARACTER_OWNERSHIP_HELP,section_help
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());a=next(x for x in c['topics'] if x['topic_id']==TOPIC)
    assert a['body']==section_help(CONTEXT)==CHARACTER_OWNERSHIP_HELP
    assert a['contexts']==[CONTEXT] and helper.LEARNING_CONTEXT_TOPICS[CONTEXT]==TOPIC
    for term in ['Stage Ownership','stable Tag identity','Create only if selected','image-wide scope',
        'typed wearer','unrelated retained contexts','not proof that ownership was saved',
        'failed note saves','never replays','Local Only']:
        assert term in a['body'],term
    snap=json.loads(Path('docs/patches/LRN-01G77A-reviewed-identity.json').read_bytes());p=Path(snap['previous_snapshot']['path']);old=json.loads(p.read_bytes())
    assert hashlib.sha256(p.read_bytes()).hexdigest()==snap['previous_snapshot']['sha256']
    prefix=c['topics'][:old['topic_count']]
    assert hashlib.sha256(json.dumps(prefix,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==snap['previous_topic_objects_sha256']
    assert [x['topic_id'] for x in c['topics'][old['topic_count']:snap['topic_count']]]==[TOPIC]


@pytest.mark.parametrize('control',['fact','group','owner-add','owner-remove'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_proposals_restore_the_current_unstaged_draft_before_reading(owner,monkeypatch,control,marker):
    d=owner.d
    d.group.setCurrentIndex(d.group.findData('clothing'))
    if control!='owner-add':d.owners.topLevelItem(1).setCheckState(0,Qt.Checked)
    before=draft(d);seen=[];r=Reading(d,marker);original=helper.close_learning_libraries
    def change():
        if control=='fact':d.fact.setCurrentIndex(2)
        elif control=='group':d.group.setCurrentIndex(d.group.findData('pose'))
        elif control=='owner-add':
            d.owners.topLevelItem(1).setCheckState(0,Qt.Checked)
        else:d.owners.topLevelItem(1).setCheckState(0,Qt.Unchecked)
    with monkeypatch.context() as m:
        def settle(o):seen.append(draft(d));return original(o)
        m.setattr(helper,'close_learning_libraries',settle);change()
    assert seen==[before] and draft(d)==before and not owner.finished
    r.refuse=False;r.close();assert draft(d)==before
    change();assert draft(d)!=before and not owner.finished


@pytest.mark.parametrize('route',['accept','reject','close','escape','stage','cancel','done-accept','done-reject','done-other'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_every_result_route_preserves_notes_and_current_proposal(owner,route,marker):
    d=owner.d;ready(d);before=draft(d);r=Reading(d,marker)
    def act():
        if route=='escape':QTest.keyClick(d,Qt.Key_Escape)
        elif route=='stage':QTest.mouseClick(d.apply_button,Qt.LeftButton)
        elif route=='cancel':QTest.mouseClick(d.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel),Qt.LeftButton)
        elif route.startswith('done-'):d.done({'done-accept':QDialog.Accepted,'done-reject':QDialog.Rejected,'done-other':42}[route])
        else:getattr(d,route)()
    act();assert not owner.finished and draft(d)==before and d.isVisible()
    r.refuse=False;r.close();assert not owner.finished and draft(d)==before
    act();assert len(owner.finished)==1 and d.selection()==before[0]
    d.accept();d.reject();assert len(owner.finished)==1


@pytest.mark.parametrize('state',['unchanged','incomplete','ordinary','unowned','outfit'])
def test_original_stage_eligibility_still_applies_to_direct_results(owner,state):
    d=owner.d
    if state in ['incomplete','ordinary']:d.fact.setCurrentIndex(1);d.owners.topLevelItem(0).setCheckState(0,Qt.Checked)
    if state=='ordinary':d.group.setCurrentIndex(d.group.findData('appearance'))
    elif state=='unowned':d.owners.topLevelItem(0).setCheckState(0,Qt.Unchecked)
    elif state=='outfit':d.fact.setCurrentIndex(2);d.owners.topLevelItem(1).setCheckState(0,Qt.Checked)
    eligible=state in ['ordinary','unowned','outfit'];assert d.apply_button.isEnabled()==eligible
    if state=='outfit':assert not d.group.isVisible()
    d.accept();assert bool(owner.finished)==eligible


@pytest.mark.parametrize('action',['choice','stage'])
@pytest.mark.parametrize('change',['view','fact-data','group-data','owner-data','draft','eligibility','destroy-row','destroy','reentrant'])
def test_reading_rechecks_view_controls_and_unstaged_context(owner,monkeypatch,action,change):
    from PySide6.QtCore import QSignalBlocker
    d=owner.d;ready(d)
    def settle(o):
        if change=='view':d.view=object()
        elif change=='fact-data':d.fact.setItemData(1,'replaced-tag')
        elif change=='group-data':d.group.setItemData(d.group.currentIndex(),'replaced-group')
        elif change=='owner-data':
            with QSignalBlocker(d.owners):d.owners.topLevelItem(0).setData(0,Qt.UserRole,'replaced-owner')
        elif change=='draft':d._ownership_draft=(0,0,())
        elif change=='eligibility':d.apply_button.setEnabled(False)
        elif change=='destroy-row':delete(d.owners.topLevelItem(1))
        elif change=='destroy':delete(d)
        else:d.accept();d.fact.setCurrentIndex(0)
        return True
    with monkeypatch.context() as m:
        m.setattr(helper,'close_learning_libraries',settle)
        d.fact.setCurrentIndex(2) if action=='choice' else d.accept()
    if change=='reentrant':
        assert len(owner.finished)==(action=='stage')
        if action=='choice':assert d.fact.currentIndex()==2
    else:assert not owner.finished


@pytest.mark.parametrize('failed_save',[False,True])
@pytest.mark.parametrize('action',['fact','group','owner','stage','cancel'])
def test_actual_isolated_note_preserves_proposal_until_deliberate_retry(owner,monkeypatch,library,failed_save,action):
    d=owner.d;ready(d);before=draft(d);guide,lib=read(d,library);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic Character Ownership reading note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel);save=library[0].save_note
    if failed_save:
        def unavailable(*a,**kw):raise OSError('Synthetic note storage unavailable')
        monkeypatch.setattr(library[0],'save_note',unavailable);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    def act():
        if action=='fact':d.fact.setCurrentIndex(2)
        elif action=='group':d.group.setCurrentIndex(d.group.findData('pose'))
        elif action=='owner':d.owners.topLevelItem(1).setCheckState(0,Qt.Checked)
        elif action=='stage':QTest.mouseClick(d.apply_button,Qt.LeftButton)
        else:d.reject()
    act();assert draft(d)==before and not owner.finished and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note(TOPIC)=='Synthetic Character Ownership reading note'
    lib.close();guide.close();assert draft(d)==before and not owner.finished
    act();assert bool(owner.finished)==(action in ['stage','cancel'])
    if action not in ['stage','cancel']:assert draft(d)!=before


@pytest.mark.parametrize('theme',['light','dark'])
def test_ownership_help_f1_offline_find_return(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);d=owner.d;ready(d);before=draft(d);group=theme+'-ownership-guide'
    capture(d,group,'01_proposal_and_help');d.activateWindow();d.fact.setFocus();wait_for(d.fact.hasFocus);QTest.keyClick(d.fact,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog;assert guide.windowTitle()=='Character Ownership Help'
    scroll(guide.guide,guide,group,'02_exact_guide');guide.close();guide,lib=read(d,library)
    assert lib._context==CONTEXT and lib._current.topic.topic_id==TOPIC
    r=lib._reader;scroll(r.guide,r,group,'03_offline_article')
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'not proof that ownership was saved');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert r.guide.textCursor().hasSelection();capture(r,group,'04_find_staging_boundary')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton);lib.close();guide.close()
    assert draft(d)==before and not owner.finished;capture(d,group,'05_same_proposal')


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('state',['ordinary','outfit','unowned','refused'])
def test_ownership_source_states(owner,theme,state,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);d=owner.d
    if state=='outfit':d.fact.setCurrentIndex(2);d.owners.topLevelItem(1).setCheckState(0,Qt.Checked)
    elif state=='unowned':d.owners.topLevelItem(0).setCheckState(0,Qt.Unchecked)
    elif state=='refused':
        ready(d);r=Reading(d,'collectigenLearningLibraryOwner');QTest.mouseClick(d.apply_button,Qt.LeftButton)
        assert not owner.finished and 'proposal stays unchanged' in d.reading_status.text()
    capture(d,theme+'-ownership-state',state)
    if state=='refused':r.refuse=False;r.close()


def test_pending_help_search_holds_stage_without_replay(owner,monkeypatch):
    from core.learning_help_catalog import help_guide_topics
    entered,release=Event(),Event();d=owner.d;ready(d)
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([('synthetic:ownership','Synthetic ownership','## Fact\n\nReview.','synthetic:G77A')]))
    def held(*a,**kw):entered.set();assert release.wait(10);assert not kw['should_continue']();raise InterruptedError('Synthetic search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'fact');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        QTest.mouseClick(d.apply_button,Qt.LeftButton);assert not owner.finished
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();assert not owner.finished
        QTest.mouseClick(d.apply_button,Qt.LeftButton);assert owner.finished==[QDialog.Accepted]
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
