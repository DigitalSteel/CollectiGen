"""Detached recovery review only;all record/service execution is forbidden."""
from pathlib import Path
from types import SimpleNamespace as NS
from dataclasses import replace
from threading import Event
import copy,hashlib,json,os
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox,QPushButton
from shiboken6 import delete,isValid
from qt_app import learning_help_search as helper
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import Reading,read,scroll
from test_learning_guided_review_completion_ui import guided_source_font

TOPIC='learning:image-record-recovery';CONTEXT='image-record-recovery'

@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    from core.image_record_recovery import ImageRecordRecoveryPlan,ImageRecordRecoveryConflict,ImageRecordRecoveryService
    from core.image_record import ImageRecord
    from qt_app.image_data_editor import ImageRecordRecoveryDialog,ImageDataEditor
    calls=[];dialogs=[]
    def forbidden(*a,**kw):calls.append(True);pytest.fail('No actual editor,record read/write or recovery service')
    for cls,name in [(ImageDataEditor,'__init__'),(ImageRecord,'__init__'),(ImageRecordRecoveryService,'plan'),(ImageRecordRecoveryService,'apply')]:monkeypatch.setattr(cls,name,forbidden)
    conflicts=tuple(ImageRecordRecoveryConflict(key,(key,),label,'Original synthetic value',current,local,True,True,True)
        for key,label,current,local in [('description','Description','Newer synthetic description','My synthetic description'),('rating','Rating','General','Sensitive')])
    plan=ImageRecordRecoveryPlan(Path('synthetic-unopened-recovery.png'),{'description':'base'},
        {'description':'current'},{'description':'local'},{'exists':True,'sha256':'synthetic-current'},
        {'exists':True,'sha256':'synthetic-caption'},True,False,conflicts)
    def make(p):
        d=ImageRecordRecoveryDialog(p);finished=[];d.finished.connect(finished.append)
        qt_test_scope.show(d,size=(980,620));dialogs.append(d)
        return NS(d=d,finished=finished,scope=qt_test_scope,plan=p,calls=calls)
    h=make(plan);h.make=make
    yield h
    assert not calls
    for d in dialogs:
        if isValid(d):delete(d)

def complete(d):
    for box in d.choice_boxes.values():box.setCurrentIndex(box.findData('current'))
    assert d.apply_button.isEnabled()
def draft(d):return (d.choices(),d._recovery_draft_values(),d.apply_button.isEnabled())
def act(d,action):
    if action=='row':next(iter(d.choice_boxes.values())).setCurrentIndex(2)
    elif action=='bulk':QTest.mouseClick(d.use_local_all_button,Qt.LeftButton)
    elif action=='apply':QTest.mouseClick(d.apply_button,Qt.LeftButton)
    elif action=='reload':QTest.mouseClick(d.discard_button,Qt.LeftButton)
    else:QTest.mouseClick(d.keep_button,Qt.LeftButton)

def test_exact_recovery_guide_and_retained_identity():
    from qt_app.help_content import IMAGE_RECORD_RECOVERY_HELP,section_help
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    a=next(x for x in c['topics'] if x['topic_id']==TOPIC)
    assert a['body']==section_help(CONTEXT)==IMAGE_RECORD_RECOVERY_HELP
    assert helper.LEARNING_CONTEXT_TOPICS[CONTEXT]==TOPIC and a['contexts']==[CONTEXT]
    for term in ('immediately attempts to save','not a staged-only handoff','every staged editor change',
        'Keep Editing','failed note saves','never replays','not proof that Image Knowledge was saved',
        'Training TXT also changed','Local Only'):
        assert term in a['body'],term
    s=json.loads(Path('docs/patches/LRN-01G79A-reviewed-identity.json').read_bytes())
    p=Path(s['previous_snapshot']['path']);old=json.loads(p.read_bytes())
    assert hashlib.sha256(p.read_bytes()).hexdigest()==s['previous_snapshot']['sha256']
    assert hashlib.sha256(json.dumps(c['topics'][:old['topic_count']],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==s['previous_topic_objects_sha256']

@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_row_proposal_restores_actual_prior_choices_before_reading(owner,monkeypatch,marker):
    d=owner.d;complete(d);boxes=list(d.choice_boxes.values());boxes[1].setCurrentIndex(2)
    before=draft(d);r=Reading(d,marker);seen=[];original=helper.close_learning_libraries
    def settle(w):seen.append(draft(d));return original(w)
    monkeypatch.setattr(helper,'close_learning_libraries',settle)
    boxes[0].setCurrentIndex(2);assert seen==[before] and draft(d)==before and not owner.finished
    r.refuse=False;r.close();assert draft(d)==before
    boxes[0].setCurrentIndex(2);assert d.choices()=={'description':'local','rating':'local'}

@pytest.mark.parametrize('route',['accept','reject','close','escape','apply','reload','keep','done-apply','done-reload','done-reject'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_all_results_preserve_reading_until_explicit_retry(owner,route,marker):
    d=owner.d;complete(d);before=draft(d);r=Reading(d,marker)
    def call():
        if route=='escape':QTest.keyClick(d,Qt.Key_Escape)
        elif route in ['apply','reload','keep']:act(d,route)
        elif route.startswith('done-'):d.done({'done-apply':d.APPLY,'done-reload':d.DISCARD_LOCAL,'done-reject':QDialog.Rejected}[route])
        else:getattr(d,route)()
    call();assert not owner.finished and draft(d)==before
    r.refuse=False;r.close();assert not owner.finished
    call();assert len(owner.finished)==1;d.accept();d.reject();assert len(owner.finished)==1

@pytest.mark.parametrize('state',['unresolved','complete','no-overlap'])
def test_original_apply_eligibility(owner,state):
    h=owner.make(replace(owner.plan,conflicts=())) if state=='no-overlap' else owner
    if state=='complete':complete(h.d)
    h.d.accept();assert bool(h.finished)==(state!='unresolved')

@pytest.mark.parametrize('mutation',['plan-replace','plan-values','fingerprint','row-text','mapping','draft','choice-replace','destroy','reentrant'])
@pytest.mark.parametrize('action',['row','apply','reload'])
def test_late_plan_and_control_changes_cannot_save_or_discard(owner,monkeypatch,mutation,action):
    d=owner.d;complete(d)
    def settle(w):
        if mutation=='plan-replace':d.plan=copy.deepcopy(d.plan)
        elif mutation=='plan-values':d.plan.current_annotation['description']='late'
        elif mutation=='fingerprint':d.plan.current_sidecar_fingerprint['sha256']='late'
        elif mutation=='row-text':d.conflicts.topLevelItem(0).setText(1,'late')
        elif mutation=='mapping':next(iter(d.choice_boxes.values())).setItemData(1,'late')
        elif mutation=='draft':d._recovery_draft=()
        elif mutation=='choice-replace':
            from PySide6.QtWidgets import QComboBox
            d.choice_boxes['description']=QComboBox(d)
        elif mutation=='destroy':delete(d)
        else:d.accept();act(d,'row')
        return True
    with monkeypatch.context() as m:
        m.setattr(helper,'close_learning_libraries',settle);act(d,action)
    assert len(owner.finished)==(1 if mutation=='reentrant' and action!='row' else 0)

@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_bulk_refusal_does_not_open_confirmation(owner,monkeypatch,marker):
    d=owner.d;complete(d);before=draft(d);r=Reading(d,marker)
    monkeypatch.setattr(QMessageBox,'question',lambda *a,**kw:pytest.fail('Reading must settle before bulk question'))
    act(d,'bulk');assert not owner.finished and draft(d)==before
    r.refuse=False;r.close();assert draft(d)==before

@pytest.mark.parametrize('mutation',['none','plan','row','draft','notes','destroy','reentrant'])
def test_bulk_confirmation_revalidates_before_local_choices_and_result(owner,monkeypatch,mutation):
    d=owner.d;complete(d);before=draft(d)
    def question(*a,**kw):
        assert a[-1]==QMessageBox.Cancel
        assert 'immediately attempts to save' in a[2]
        if mutation=='plan':d.plan.local_annotation['description']='late'
        elif mutation=='row':d.conflicts.topLevelItem(0).setText(2,'late')
        elif mutation=='draft':d._recovery_draft=()
        elif mutation=='notes':Reading(d,'collectigenLearningLibraryOwner')
        elif mutation=='destroy':delete(d)
        elif mutation=='reentrant':d.accept();act(d,'row')
        return QMessageBox.Yes
    monkeypatch.setattr(QMessageBox,'question',question);act(d,'bulk')
    assert len(owner.finished)==(1 if mutation in ['none','reentrant'] else 0)
    if isValid(d) and not owner.finished:assert d.choices()==before[0]
    if owner.finished:assert set(d.choices().values())=={'local'}

def test_bulk_confirmation_cancel_preserves_existing_choices(owner,monkeypatch):
    d=owner.d;complete(d);next(iter(d.choice_boxes.values())).setCurrentIndex(2);before=draft(d)
    monkeypatch.setattr(QMessageBox,'question',lambda *a,**kw:QMessageBox.Cancel)
    act(d,'bulk');assert draft(d)==before and not owner.finished

def test_stale_plan_keeps_safe_keep_editing(owner):
    d=owner.d;complete(d);d.plan.current_annotation['description']='late'
    d.accept();assert not owner.finished;d.done(d.DISCARD_LOCAL);assert not owner.finished
    d.reject();assert owner.finished==[QDialog.Rejected]

@pytest.mark.parametrize('failed_save',[False,True])
@pytest.mark.parametrize('action',['row','bulk','apply','reload','keep'])
def test_actual_note_holds_choice_confirmation_and_result(owner,monkeypatch,library,failed_save,action):
    d=owner.d;complete(d);before=draft(d);guide,lib=read(d,library);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic recovery reading note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel);save=library[0].save_note;questions=[]
    monkeypatch.setattr(QMessageBox,'question',lambda *a,**kw:questions.append(True) or QMessageBox.Cancel)
    if failed_save:
        def unavailable(*a,**kw):raise OSError('Synthetic note storage unavailable')
        monkeypatch.setattr(library[0],'save_note',unavailable);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    act(d,action);assert draft(d)==before and not owner.finished and not questions and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note(TOPIC)=='Synthetic recovery reading note'
    lib.close();guide.close();assert not owner.finished and draft(d)==before
    act(d,action);assert bool(owner.finished)==(action in ['apply','reload','keep'])
    if action=='bulk':assert questions==[True]

@pytest.mark.parametrize('theme',['light','dark'])
def test_recovery_help_offline_find_return(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);d=owner.d;complete(d);before=draft(d);group=theme+'-recovery-guide'
    capture(d,group,'01_choices');d.activateWindow();next(iter(d.choice_boxes.values())).setFocus()
    QTest.keyClick(next(iter(d.choice_boxes.values())),Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    guide=d.help_button._help_dialog;assert guide.windowTitle()=='Image Record Recovery Help'
    scroll(guide.guide,guide,group,'02_guide');guide.close();guide,lib=read(d,library)
    assert lib._context==CONTEXT and lib._current.topic.topic_id==TOPIC
    r=lib._reader;scroll(r.guide,r,group,'03_offline')
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'not proof that Image Knowledge was saved');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert r.guide.textCursor().hasSelection();capture(r,group,'04_find')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton);lib.close();guide.close()
    assert draft(d)==before and not owner.finished;capture(d,group,'05_return')

@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('state',['overlap','no-overlap','caption-changed','refused'])
def test_recovery_source_states(owner,theme,state,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);h=owner
    if state in ['no-overlap','caption-changed']:
        owner.d.hide();h=owner.make(replace(owner.plan,**({'conflicts':()} if state=='no-overlap' else {'caption_changed':True})))
    d=h.d
    if state=='refused':
        complete(d);r=Reading(d,'collectigenLearningLibraryOwner');act(d,'reload')
        assert not h.finished and 'choices stay unchanged' in d.reading_status.text()
    capture(d,theme+'-recovery-state',state)

@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('answer',['yes','cancel'])
def test_visible_bulk_confirmation_keeps_default_cancel_and_one_result(owner,theme,answer,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);d=owner.d;complete(d);before=draft(d);observed=[]
    def choose():
        question=QApplication.activeModalWidget()
        observed.append(question.defaultButton().text())
        assert 'immediately attempts to save' in question.text()
        capture(question,theme+'-bulk-'+answer,'01_confirmation')
        if answer=='yes':QTest.mouseClick(question.button(QMessageBox.Yes),Qt.LeftButton)
        else:QTest.keyClick(question,Qt.Key_Escape)
    QTimer.singleShot(50,choose);act(d,'bulk')
    assert observed==['Cancel']
    assert owner.finished==([d.APPLY] if answer=='yes' else [])
    if answer=='cancel':assert draft(d)==before
    else:assert set(d.choices().values())=={'local'}

def test_pending_help_search_never_replays_recovery(owner,monkeypatch):
    from core.learning_help_catalog import help_guide_topics
    d=owner.d;complete(d);entered,release=Event(),Event()
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([('synthetic:recovery','Synthetic recovery','## Review\n\nChoose.','synthetic:G79A')]))
    def held(*a,**kw):
        entered.set();assert release.wait(10);assert not kw['should_continue']()
        raise InterruptedError('Synthetic Help search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        act(d,'reload');assert not owner.finished
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();assert not owner.finished
        act(d,'reload');assert owner.finished==[d.DISCARD_LOCAL]
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
