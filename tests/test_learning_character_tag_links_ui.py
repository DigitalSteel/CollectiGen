"""Generated bridge/report/picker effects only; never native database/admission."""
from dataclasses import replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QPushButton
from shiboken6 import isValid
from core.character_tag_bridge import CharacterTagBridgeRow as Row,CharacterTagBridgeReport as Report,CharacterTagBridgeLinkPlan as Plan
from core import CharacterTagBridge,CharacterDatabase,TagDatabase
from qt_app import character_tag_bridge_dialog as ui,modal_feedback
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


class FakeBridge:
    def __init__(self,h):
        self.h=h;self.calls=[];self.fail=False;self.plan_fail=False;self.on_apply=None
        def row(kind,identity,name,status,ids):return Row(kind,identity,name,'src' if kind!='series' else None,(),status,ids,'preferred_name','Generated exact evidence; review separately.')
        self.rows=[row('character','a','Alpha','ready',('ta',)),row('series','src','Example World','ready',('ts',)),row('outfit','m','Missing Outfit','missing',()),row('character','x','Ambiguous Hero','ambiguous',('tx','ty')),row('character','c','Conflicting Hero','conflicting',('tc',)),row('character','l','Linked Hero','linked',('tl',))]
    def report(self):return Report(tuple(self.rows),1)
    def category_ids_for_role(self,role):return (role,)
    def creation_category_for_role(self,role):return '' if self.h.role_unavailable else role
    def reviewed_link_plan(self,kind,identity,tag):
        self.calls.append(('plan',identity,tag))
        if self.plan_fail:raise ValueError('Generated link preview refusal')
        r=next(r for r in self.rows if r.entity_kind==kind and r.entity_id==identity)
        assert self.h.tags.tags[tag].category==ui.CharacterTagBridgeDialog._role_for_row(r),'Generated picker must remain role-compatible'
        competitors=(self.rows[-1],) if identity=='c' else ()
        return Plan(kind,identity,r.entity_name,tag,self.h.tags.tags[tag].display,competitors)
    def apply_reviewed_link(self,kind,identity,tag):
        self.calls.append(('single',identity,tag))
        if self.on_apply:self.on_apply()
        if self.fail:raise OSError('Generated link refusal')
        self.rows=[replace(r,status='linked',tag_ids=(tag,)) if r.entity_kind==kind and r.entity_id==identity else r for r in self.rows]
        return NS(exclusion_decisions=1 if identity=='c' else 0)
    def apply_safe_links(self):
        ids=tuple(r.stable_id for r in self.rows if r.status=='ready');self.calls.append(('batch',ids))
        if self.on_apply:self.on_apply()
        if self.fail:raise OSError('Generated batch refusal')
        self.rows=[replace(r,status='linked') if r.status=='ready' else r for r in self.rows]
        return NS(source_links=1,character_links=1,outfit_links=0)


@pytest.fixture
def safe(monkeypatch):
    def forbidden(*a,**k):pytest.fail('Actual database/bridge construction is excluded')
    for cls in (CharacterTagBridge,CharacterDatabase,TagDatabase):monkeypatch.setattr(cls,'__init__',forbidden)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    h=NS(hosts=[],feedback=[],questions=[],messages=[],picker_calls=[],picker_accept=True,created=False,created_count=0,picker_hook=None,question_hook=None,question_answer=QMessageBox.Yes,role_unavailable=False)
    roles={'ta':'character_identity','ts':'character_source','tx':'character_identity','ty':'character_identity','tc':'character_identity','tl':'character_identity','other':'character_outfit'}
    h.tags=NS(tags={key:NS(display='Tag '+key,category=role) for key,role in roles.items()})
    h.characters=NS(series={'src':NS(name='Example World',aliases=())},characters={k:NS(name=n,aliases=()) for k,n in [('a','Alpha'),('x','Ambiguous Hero'),('c','Conflicting Hero'),('l','Linked Hero')]},outfits={'m':NS(name='Missing Outfit',aliases=())})
    h.categories=NS(effective_semantic_role=lambda value:value);h.bridge=FakeBridge(h)
    monkeypatch.setattr(ui,'CharacterTagBridge',lambda *a,**k:h.bridge)
    class Picker:
        def __init__(self,*a,**kw):h.picker_calls.append(kw);self.role=kw['category_ids'][0];self.search=NS(setText=lambda value:None)
        def exec(self):
            if h.created:
                h.tags.tags['created']=NS(display='Created Outfit Tag',category='character_outfit');h.created_count+=1
                h.bridge.rows=[replace(r,status='ready',tag_ids=('created',)) if r.entity_id=='m' else r for r in h.bridge.rows]
            if h.picker_hook:h.picker_hook()
            return QDialog.Accepted if h.picker_accept else QDialog.Rejected
        def selected_tag_id(self):return 'created' if h.created else 'other' if self.role=='character_outfit' else 'tx'
        def created_tag_ids(self):return ('created',) if h.created else ()
    monkeypatch.setattr(ui,'TagReferencePickerDialog',Picker)
    def question(*a,**kw):
        h.questions.append((a[1],a[2]))
        if h.question_hook:h.question_hook()
        return h.question_answer
    monkeypatch.setattr(ui.QMessageBox,'question',question)
    for name in ['warning','critical','information']:
        monkeypatch.setattr(ui.QMessageBox,name,lambda *a,_name=name,**k:h.messages.append((_name,a[1],a[2])))
    def host(_):h.hosts.append(True);return lambda **kw:h.feedback.append(kw)
    monkeypatch.setattr(modal_feedback,'_feedback_host',host)
    return h


def show(scope,h,tag_id='',empty=False,many=False):
    if empty:h.bridge.rows=[]
    if many:
        original=h.bridge.rows[0]
        for i in range(220):
            identity='extra'+str(i);h.characters.characters[identity]=NS(name='Extra '+str(i),aliases=())
            h.bridge.rows.append(replace(original,entity_id=identity,entity_name='Extra '+str(i),status='linked'))
    return scope.show(ui.CharacterTagBridgeDialog(h.bridge,h.tags,h.characters,h.categories,tag_id=tag_id),size=(1180,780))


def select(d,identity):
    d.filter.setCurrentIndex(d.filter.findData('tag_all' if d.tag_id else ''))
    d.search.clear();index=d.model.index_for_id(identity);assert index.isValid();d.table.scrollTo(index)
    QTest.mouseClick(d.table.viewport(),Qt.LeftButton,pos=d.table.visualRect(index).center());assert d.model.stable_id(d.table.currentIndex())==identity


def effects(h):return [x for x in h.bridge.calls if x[0] in ('single','batch')]

def note(d,fixture):
    guide,lib=reading(d,fixture);lib._reader.close();lib.note.setPlainText('Generated link review note');return guide,lib

def settle(guide,lib):
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);assert not lib._note_dirty();lib.close();guide.close()


def test_exact_link_guide_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    j=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(t for t in j['topics'] if t['topic_id']=='learning:character-tag-links')
    assert SECTION_HELP['character-tag-links']==t['body'] and LEARNING_CONTEXT_TOPICS['character-tag-links']==t['topic_id']
    for text in ['whole report','Save Note','Load More','Tag stays saved','competing','one-choice','Reading guidance changes no Image Knowledge']:assert text in t['body']


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('exact',[False,True])
def test_visible_reading_preserves_scope_and_multi_save(qt_test_scope,library,safe,theme,exact):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);h=safe;d=show(qt_test_scope,h,'ta' if exact else '')
    group=theme+'-'+str(exact);capture(d,group,'01_link_scope');select(d,'character:a')
    assert d.apply_button.isVisible()==(not exact);before=(d.search.text(),d.filter.currentData(),d.model.stable_id(d.table.currentIndex()),d.details.text(),d.applied)
    capture(d,group,'02_selected_link');d.activateWindow();d.table.setFocus();QTest.keyClick(d,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None);capture(d.help_button._help_dialog,group,'03_exact_link_guide')
    guide,lib=reading(d,library);assert lib._context=='character-tag-links';reader=lib._reader
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'whole report');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text();capture(reader,group,'04_find_batch_scope')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);wait_for(lambda:not isValid(reader) or not reader.isVisible());lib.close();guide.close()
    assert (d.search.text(),d.filter.currentData(),d.model.stable_id(d.table.currentIndex()),d.details.text(),d.applied)==before
    QTest.mouseClick(d.review_button,Qt.LeftButton);assert effects(h)==[('single','a','ta')] and d.applied and d.isVisible()
    capture(d,group,'05_known_link_saved')
    if not exact:
        select(d,'series:src');QTest.mouseClick(d.review_button,Qt.LeftButton);assert len(effects(h))==2 and d.applied and d.isVisible()
    QTest.mouseClick(d.close_button,Qt.LeftButton);count=len(effects(h));d.apply_verified_links();d.review_selected_link();assert len(effects(h))==count and not h.hosts


@pytest.mark.parametrize('route',['review','choose','picker','save','batch','feedback','accept','done','reject','close','escape'])
def test_note_refuses_before_picker_plan_question_effect_and_completion(qt_test_scope,library,safe,route):
    h=safe;d=show(qt_test_scope,h);select(d,'outfit:m' if route in ('choose','picker') else 'character:a');row=d._selected_row();guide,lib=note(d,library);before=len(h.bridge.calls);finished=[];d.finished.connect(finished.append)
    if route=='review':QTest.mouseClick(d.review_button,Qt.LeftButton)
    elif route=='choose':QTest.mouseClick(d.choose_existing_button,Qt.LeftButton)
    elif route=='picker':d._choose_tag_for_row(row)
    elif route=='save':d._save_reviewed_link(row,'ta')
    elif route=='batch':QTest.mouseClick(d.apply_button,Qt.LeftButton)
    elif route=='feedback':QTest.mouseClick(d._feedback_button,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='escape':d.activateWindow();QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert len(h.bridge.calls)==before and not h.picker_calls and not h.questions and not effects(h) and not h.hosts and not finished and d.isVisible()
    settle(guide,lib);assert not effects(h);QTest.mouseClick(d.close_button,Qt.LeftButton);assert finished==[QDialog.Rejected]


@pytest.mark.parametrize('batch',[False,True])
def test_reading_opened_by_confirmation_refuses_effect_and_requires_new_confirmation(qt_test_scope,library,safe,batch):
    h=safe;d=show(qt_test_scope,h);select(d,'character:a');read=[]
    h.question_hook=lambda:read.append(note(d,library))
    QTest.mouseClick(d.apply_button if batch else d.review_button,Qt.LeftButton)
    assert len(h.questions)==1 and not effects(h) and not d.applied
    h.question_hook=None;settle(*read[0]);assert not effects(h)
    QTest.mouseClick(d.apply_button if batch else d.review_button,Qt.LeftButton);assert len(h.questions)==2 and len(effects(h))==1 and d.applied


@pytest.mark.parametrize('theme',['dark','light'])
def test_filtered_batch_keeps_whole_ready_scope(qt_test_scope,safe,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);h=safe;d=show(qt_test_scope,h);d.filter.setCurrentIndex(d.filter.findData('ready'));d.search.setText('Alpha')
    assert d.model.total_count==1 and d.report.ready_count==2 and d.apply_button.text()=='Save All Ready Links…'
    capture(d,theme+'-batch','01_filtered_global_ready_count');QTest.mouseClick(d.apply_button,Qt.LeftButton)
    assert 'whole report' in h.questions[-1][1] and 'filters' in h.questions[-1][1]
    assert effects(h)==[('batch',('character:a','series:src'))] and d.applied and d.search.text()=='Alpha'
    capture(d,theme+'-batch','02_global_ready_saved');QTest.mouseClick(d.close_button,Qt.LeftButton)


@pytest.mark.parametrize('outcome',['decline','plan-failure','apply-failure','reading'])
def test_independently_created_tag_survives_later_link_refusal(qt_test_scope,library,safe,outcome):
    h=safe;h.created=True;d=show(qt_test_scope,h);select(d,'outfit:m');read=[]
    if outcome=='decline':h.question_answer=QMessageBox.No
    if outcome=='plan-failure':h.bridge.plan_fail=True
    if outcome=='apply-failure':h.bridge.fail=True
    if outcome=='reading':h.picker_hook=lambda:read.append(note(d,library))
    QTest.mouseClick(d.review_button,Qt.LeftButton)
    assert h.created_count==1 and 'created' in h.tags.tags and not d.applied
    assert ('remains saved' in d.link_status.text()) if outcome=='reading' else bool(h.messages)
    if outcome=='reading':
        assert not effects(h) and not h.questions;h.picker_hook=None;settle(*read[0]);assert not effects(h)
    h.bridge.plan_fail=False;h.bridge.fail=False;h.question_answer=QMessageBox.Yes;select(d,'outfit:m');QTest.mouseClick(d.review_button,Qt.LeftButton)
    assert d.applied and h.created_count==1 and effects(h)[-1]==('single','m','created')
    wait_for(lambda:'Reviewed Character Tag link saved' in d._link_binding.footer.context_summary.text())
    assert 'link not saved' not in d._link_binding.footer.context_summary.text()


@pytest.mark.parametrize('batch',[False,True])
def test_known_fake_save_survives_reading_and_close_never_replays(qt_test_scope,library,safe,batch):
    h=safe;d=show(qt_test_scope,h);select(d,'character:a');read=[]
    def during():
        read.append(note(d,library));assert not d.close();d.apply_verified_links();assert not d.applied
    h.bridge.on_apply=during;QTest.mouseClick(d.apply_button if batch else d.review_button,Qt.LeftButton)
    assert d.applied and d.isVisible() and len(effects(h))==1 and not d.close()
    h.bridge.on_apply=None;settle(*read[0]);assert len(effects(h))==1;QTest.mouseClick(d.close_button,Qt.LeftButton);assert len(effects(h))==1


@pytest.mark.parametrize('batch',[False,True])
def test_decline_failure_and_retry_are_explicit(qt_test_scope,safe,batch):
    h=safe;d=show(qt_test_scope,h);select(d,'character:a');button=d.apply_button if batch else d.review_button
    h.question_answer=QMessageBox.No;QTest.mouseClick(button,Qt.LeftButton);assert not effects(h) and not d.applied
    h.question_answer=QMessageBox.Yes;h.bridge.fail=True;QTest.mouseClick(button,Qt.LeftButton);assert len(effects(h))==1 and not d.applied and not d._saving
    h.bridge.fail=False
    if not batch:select(d,'character:a')
    QTest.mouseClick(button,Qt.LeftButton);assert len(effects(h))==2 and d.applied


def test_picker_statuses_role_refusal_and_cancel_keep_separate_authority(qt_test_scope,safe):
    h=safe;d=show(qt_test_scope,h);select(d,'outfit:m');h.picker_accept=False
    QTest.mouseClick(d.choose_existing_button,Qt.LeftButton);assert h.picker_calls[-1]['allow_identity_creation'] is False and not effects(h)
    h.picker_accept=True;select(d,'character:x');QTest.mouseClick(d.review_button,Qt.LeftButton);assert effects(h)[-1]==('single','x','tx')
    select(d,'character:c');QTest.mouseClick(d.review_button,Qt.LeftButton);assert 'competing typed record' in h.questions[-1][1]
    select(d,'outfit:m');h.role_unavailable=True;d._show_details(d.table.currentIndex(),None);assert not d.review_button.isEnabled() and d.choose_existing_button.isEnabled()


@pytest.mark.parametrize('theme',['dark','light'])
def test_empty_and_incremental_results(qt_test_scope,safe,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);h=safe;d=show(qt_test_scope,h,empty=True);assert not d.apply_button.isEnabled() and 'Close to return' in d.details.text();capture(d,theme+'-empty','01_empty_links');QTest.mouseClick(d.close_button,Qt.LeftButton);assert not effects(h) and not d.applied


def test_load_more_keeps_query_and_exact_selection(qt_test_scope,safe):
    h=safe;d=show(qt_test_scope,h,many=True);d.filter.setCurrentIndex(d.filter.findData(''));assert d.model.total_count==226 and d.model.rowCount()==200
    QTest.mouseClick(d.load_more,Qt.LeftButton);assert d.model.rowCount()==226;select(d,'character:extra219');before=d.model.stable_id(d.table.currentIndex());assert before=='character:extra219' and not effects(h)


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_guide_search_returns_without_queued_link(qt_test_scope,library,monkeypatch,safe,theme):
    from qt_app.theme import apply_theme
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    apply_theme(qt_test_scope.app,theme,False);h=safe;d=show(qt_test_scope,h);select(d,'character:a');guide,lib=reading(d,library);lib._reader.close();lib.close()
    entered,release=Event(),Event();topics=help_guide_topics([('synthetic:links','Generated links','## Links\n\nReview.','synthetic:G29A')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated search return')
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'Links');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert 'Elapsed 1' in search.activity_scope.text() and search.activity.active;capture(search,theme+'-search','01_delayed_guide_search')
        QTest.mouseClick(d.review_button,Qt.LeftButton);assert not effects(h) and not d.applied
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not effects(h);capture(d,theme+'-search','02_no_replayed_link')
        QTest.mouseClick(d.review_button,Qt.LeftButton);assert len(effects(h))==1 and d.applied
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


def test_feedback_preserves_current_link_scope(qt_test_scope,safe):
    h=safe;d=show(qt_test_scope,h);select(d,'character:a');before=d.details.text();QTest.mouseClick(d._feedback_button,Qt.LeftButton)
    assert h.feedback[0]['origin'] is d and h.feedback[0]['modal_workflow']=='Character tag link review' and d.details.text()==before and not effects(h)


@pytest.mark.parametrize('theme',['dark','light'])
def test_empty_filter_retains_report_wide_batch_scope(qt_test_scope,safe,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);h=safe;d=show(qt_test_scope,h);d.search.setText('Generated no matching name')
    assert d.model.total_count==0 and d.report.ready_count==2 and d.apply_button.isEnabled()
    assert 'Display filters do not limit' in d.details.text()
    capture(d,theme+'-no-match','01_empty_display_global_ready')
    QTest.mouseClick(d.apply_button,Qt.LeftButton);assert effects(h)==[('batch',('character:a','series:src'))] and d.applied
    QTest.mouseClick(d.close_button,Qt.LeftButton)
