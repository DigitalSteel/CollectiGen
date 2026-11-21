"""Original context child with synthetic metadata;no editor or record writer."""
from pathlib import Path
from types import SimpleNamespace as NS
from threading import Event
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

TOPIC='learning:image-context';CONTEXT='image-context'

@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    from core.annotation import ImageAnnotation,ObjectAnnotation
    from core.tag_database import TagRecord
    from qt_app import image_data_editor as module
    calls=[]
    def forbidden(*a,**kw):calls.append(True);pytest.fail('No parent editor,placement mutation or record save')
    monkeypatch.setattr(module.ImageDataEditor,'__init__',forbidden)
    monkeypatch.setattr(module,'move_image_facts',forbidden)
    annotation=ImageAnnotation('synthetic-context.png')
    annotation.sdxl_tags=['synthetic window','synthetic landscape']
    annotation.tag_identities={'synthetic window':'window','synthetic landscape':'landscape'}
    annotation.objects=[ObjectAnnotation(1,id='frame',identity_tag='Synthetic frame')]
    context=annotation.add_context(kind='reflected_in');context.tags=['synthetic reflection']
    knowledge=NS(tags={key:TagRecord(key,label) for key,label in
        [('window','Synthetic window'),('landscape','Synthetic landscape')]})
    d=module.ImageContextAssignmentDialog(annotation,('synthetic landscape',),knowledge,None)
    finished=[];d.finished.connect(finished.append);qt_test_scope.show(d,size=(620,450))
    yield NS(d=d,finished=finished,calls=calls,scope=qt_test_scope,annotation=annotation,knowledge=knowledge,module=module)
    assert not calls
    if isValid(d):
        for child in d.findChildren(QDialog):
            if hasattr(child,'refuse'):child.refuse=False;child.close()
        d.reject()

def new(d):d.destination.setCurrentIndex(d.destination.findData(d.NEW_CONTEXT))
def draft(d):return (d.assignment(),d._context_draft_values(),d.ok_button.isEnabled(),d.new_context_group.isVisible())
def change(d,action):
    if action=='destination':d.destination.setCurrentIndex(1)
    elif action=='kind':d.kind.setCurrentIndex((d.kind.currentIndex()+1)%d.kind.count())
    elif action=='owner':d.owner.setCurrentIndex(2)
    elif action=='picker':QTest.mouseClick(d.owner_tag_button,Qt.LeftButton)
    elif action=='set':QTest.mouseClick(d.ok_button,Qt.LeftButton)
    else:d.reject()

def test_exact_context_guide_and_retained_identity():
    from qt_app.help_content import IMAGE_CONTEXT_HELP,section_help
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    a=next(x for x in c['topics'] if x['topic_id']==TOPIC)
    assert a['body']==section_help(CONTEXT)==IMAGE_CONTEXT_HELP
    assert a['contexts']==[CONTEXT] and helper.LEARNING_CONTEXT_TOPICS[CONTEXT]==TOPIC
    for text in ('moved rather than copied','Main Scene','Set Context','Undo Tag Change',
        'not proof that context was saved','No owning Tag or object','stable confirmed identity',
        'failed note saves','never replays','Local Only'):
        assert text in a['body']
    s=json.loads(Path('docs/patches/LRN-01G78A-reviewed-identity.json').read_bytes())
    p=Path(s['previous_snapshot']['path']);old=json.loads(p.read_bytes())
    assert hashlib.sha256(p.read_bytes()).hexdigest()==s['previous_snapshot']['sha256']
    assert hashlib.sha256(json.dumps(c['topics'][:old['topic_count']],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==s['previous_topic_objects_sha256']

@pytest.mark.parametrize('action',['destination','kind','owner','picker'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_proposal_restores_actual_unstaged_draft_before_reading(owner,monkeypatch,action,marker):
    d=owner.d;new(d);d.kind.setCurrentIndex(1)
    if action=='picker':d.owner.setCurrentIndex(1)
    before=draft(d);r=Reading(d,marker);seen=[];original=helper.close_learning_libraries
    def settle(w):seen.append(draft(d));return original(w)
    monkeypatch.setattr(helper,'close_learning_libraries',settle)
    monkeypatch.setattr(owner.module,'TagReferencePickerDialog',lambda *a,**kw:pytest.fail('Refused picker must not launch'))
    change(d,action);assert seen==[before] and draft(d)==before and not owner.finished
    r.refuse=False;r.close();assert draft(d)==before

@pytest.mark.parametrize('route',['accept','reject','close','escape','set','cancel','done-accept','done-reject','done-other'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_results_settle_reading_once_without_replay(owner,route,marker):
    d=owner.d;new(d);before=draft(d);r=Reading(d,marker)
    def act():
        if route=='escape':QTest.keyClick(d,Qt.Key_Escape)
        elif route=='set':QTest.mouseClick(d.ok_button,Qt.LeftButton)
        elif route=='cancel':QTest.mouseClick(d.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel),Qt.LeftButton)
        elif route.startswith('done-'):d.done({'done-accept':QDialog.Accepted,'done-reject':QDialog.Rejected,'done-other':42}[route])
        else:getattr(d,route)()
    act();assert draft(d)==before and not owner.finished
    r.refuse=False;r.close();assert not owner.finished
    act();assert len(owner.finished)==1;d.accept();d.reject();assert len(owner.finished)==1

@pytest.mark.parametrize('kind',range(4))
@pytest.mark.parametrize('owner_index',[0,2])
def test_original_relationship_and_object_assignment(owner,kind,owner_index):
    d=owner.d;new(d);d.kind.setCurrentIndex(kind);d.owner.setCurrentIndex(owner_index)
    expected=d.assignment();d.accept();assert owner.finished==[QDialog.Accepted]
    assert d.assignment()==expected and expected['kind']==d.kind.itemData(kind)
    assert expected['owner_kind']==('object' if owner_index==2 else '')

def test_tag_owner_requires_picker_choice_and_original_eligibility(owner):
    d=owner.d;new(d);d.owner.setCurrentIndex(1);assert not d.ok_button.isEnabled()
    d.accept();assert not owner.finished and d._confirmed_owner_ids=={'window'}

@pytest.mark.parametrize('mutation',['annotation','annotation-replace','record','knowledge','categories','facts','mapping','draft','destroy','reentrant'])
@pytest.mark.parametrize('action',['choice','set'])
def test_late_context_change_cannot_apply_stale_proposal(owner,monkeypatch,mutation,action):
    d=owner.d;new(d)
    def settle(w):
        if mutation=='annotation':d.annotation.sdxl_tags.append('late synthetic fact')
        elif mutation=='annotation-replace':
            from copy import deepcopy
            d.annotation=deepcopy(d.annotation)
        elif mutation=='record':d.knowledge.tags['window'].display='Changed window'
        elif mutation=='knowledge':d.knowledge=NS(tags={})
        elif mutation=='categories':d.categories=object()
        elif mutation=='facts':d.selected_facts.setPlainText('changed')
        elif mutation=='mapping':d.destination.setItemData(1,'late-context')
        elif mutation=='draft':d._context_draft=(0,0,0,'','')
        elif mutation=='destroy':delete(d)
        else:d.accept();d.kind.setCurrentIndex(2)
        return True
    with monkeypatch.context() as m:
        m.setattr(helper,'close_learning_libraries',settle)
        d.kind.setCurrentIndex(1) if action=='choice' else d.accept()
    assert len(owner.finished)==(1 if mutation=='reentrant' and action=='set' else 0)

@pytest.mark.parametrize('mutation',['none','annotation','record','owner-id','selected','reentrant','destroy','notes'])
def test_picker_return_rechecks_source_and_draft(owner,monkeypatch,mutation):
    d=owner.d;new(d);d.owner.setCurrentIndex(1);seen=[]
    class Picker(QDialog):
        def __init__(self,*a,**kw):
            super().__init__(kw['parent']);seen.append(kw['exclude_ids'])
        def exec(self):
            if mutation=='annotation':d.annotation.sdxl_tags.append('late')
            elif mutation=='record':d.knowledge.tags['window'].aliases.append('late')
            elif mutation=='owner-id':d._confirmed_owner_ids.clear()
            elif mutation=='selected':d.selected_facts.setPlainText('late')
            elif mutation=='reentrant':d.accept()
            elif mutation=='destroy':delete(d)
            elif mutation=='notes':Reading(d,'collectigenLearningLibraryOwner')
            return QDialog.Accepted
        def selected_tag_id(self):return 'window'
    monkeypatch.setattr(owner.module,'TagReferencePickerDialog',Picker)
    QTest.mouseClick(d.owner_tag_button,Qt.LeftButton);assert seen==[{'landscape'}]
    assert not owner.finished
    if isValid(d):
        assert d._owner_tag_id==('window' if mutation in ['none','reentrant'] else '')

def test_stale_review_can_cancel_after_reading(owner):
    d=owner.d;d.annotation.sdxl_tags.append('late');d.accept();assert not owner.finished
    d.reject();assert owner.finished==[QDialog.Rejected]

@pytest.mark.parametrize('failed_save',[False,True])
@pytest.mark.parametrize('action',['destination','kind','owner','picker','set','cancel'])
def test_actual_note_preserves_context_until_explicit_retry(owner,monkeypatch,library,failed_save,action):
    d=owner.d;new(d)
    picker_calls=[]
    if action=='picker':
        d.owner.setCurrentIndex(1)
        class Picker(QDialog):
            def __init__(self,*a,**kw):super().__init__(kw['parent']);picker_calls.append(True)
            def exec(self):return QDialog.Rejected
        monkeypatch.setattr(owner.module,'TagReferencePickerDialog',Picker)
    before=draft(d);guide,lib=read(d,library);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic context reading note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel);save=library[0].save_note
    if failed_save:
        def unavailable(*a,**kw):raise OSError('Synthetic note storage unavailable')
        monkeypatch.setattr(library[0],'save_note',unavailable);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    change(d,action);assert draft(d)==before and not owner.finished and lib._note_dirty()
    assert not picker_calls
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note(TOPIC)=='Synthetic context reading note'
    lib.close();guide.close();assert not owner.finished
    change(d,action);assert bool(owner.finished)==(action in ['set','cancel'])
    if action=='picker':assert picker_calls==[True]

@pytest.mark.parametrize('destination',[0,1])
def test_main_and_existing_context_preserve_original_result(owner,destination):
    d=owner.d;d.destination.setCurrentIndex(destination);expected=d.assignment()
    d.accept();assert owner.finished==[QDialog.Accepted]
    assert d.assignment()==expected=={'context_id':d.destination.itemData(destination)}

def test_no_eligible_tag_cannot_bypass_original_gate(owner):
    d=owner.module.ImageContextAssignmentDialog(owner.annotation,
        ('synthetic window','synthetic landscape'),owner.knowledge,None)
    try:
        assert not d._confirmed_owner_ids;new(d);d.owner.setCurrentIndex(1)
        assert not d.ok_button.isEnabled() and not d.owner_tag_button.isEnabled()
        observed=[];d.finished.connect(observed.append);d.accept();assert not observed
    finally:d.reject()

@pytest.mark.parametrize('theme',['light','dark'])
def test_context_help_offline_find_return(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);d=owner.d;new(d);before=draft(d);group=theme+'-context-guide'
    capture(d,group,'01_draft');d.activateWindow();d.destination.setFocus();wait_for(d.destination.hasFocus);QTest.keyClick(d.destination,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog
    assert guide.windowTitle()=='Image Context Help';scroll(guide.guide,guide,group,'02_guide');guide.close();guide,lib=read(d,library)
    assert lib._context==CONTEXT and lib._current.topic.topic_id==TOPIC
    r=lib._reader;scroll(r.guide,r,group,'03_offline')
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'not proof that context was saved');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert r.guide.textCursor().hasSelection();capture(r,group,'04_find')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton);lib.close();guide.close()
    assert draft(d)==before;capture(d,group,'05_return')

@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('state',['main','new-tag','new-object','refused'])
def test_context_source_states(owner,theme,state,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);d=owner.d
    if state!='main':new(d)
    if state=='new-tag':d.owner.setCurrentIndex(1)
    elif state=='new-object':d.owner.setCurrentIndex(2)
    elif state=='refused':
        r=Reading(d,'collectigenLearningLibraryOwner');QTest.mouseClick(d.ok_button,Qt.LeftButton)
        assert not owner.finished and 'proposal stays unchanged' in d.reading_status.text()
    capture(d,theme+'-context-state',state)
    if state=='refused':r.refuse=False;r.close()

@pytest.mark.parametrize('theme',['light','dark'])
def test_actual_owner_picker_returns_only_confirmed_owner(owner,theme,guided_source_font):
    from PySide6.QtCore import QTimer
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme)
    d=owner.d;new(d);d.owner.setCurrentIndex(1)
    owner.knowledge.identity_names=lambda record:(record.display,)
    observed=[]
    def choose():
        picker=next(w for w in d.findChildren(QDialog) if w.windowTitle()=='Choose Context Owner Tag')
        observed.append(picker.selected_tag_id())
        capture(picker,theme+'-context-picker','01_eligible_owner')
        QTest.mouseClick(picker.choose_button,Qt.LeftButton)
    QTimer.singleShot(40,choose)
    QTest.mouseClick(d.owner_tag_button,Qt.LeftButton)
    assert observed==['window'] and d._owner_tag_id=='window' and d.ok_button.isEnabled()
    capture(d,theme+'-context-picker','02_staged_owner')
    d.accept();assert owner.finished==[QDialog.Accepted]

def test_pending_help_search_requires_explicit_context_retry(owner,monkeypatch):
    from core.learning_help_catalog import help_guide_topics
    entered,release=Event(),Event();d=owner.d;new(d)
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([
        ('synthetic:context','Synthetic context','## Fact\n\nReview.','synthetic:G78A')]))
    def held(*a,**kw):
        entered.set();assert release.wait(10);assert not kw['should_continue']()
        raise InterruptedError('Synthetic search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton)
        if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton)
    search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'fact');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        QTest.mouseClick(d.ok_button,Qt.LeftButton);assert not owner.finished
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close()
        assert not owner.finished
        QTest.mouseClick(d.ok_button,Qt.LeftButton);assert owner.finished==[QDialog.Accepted]
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
