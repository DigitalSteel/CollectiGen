"""Original chooser and owner adapter with memory-only returned effects."""
from pathlib import Path
from types import SimpleNamespace as NS
from dataclasses import dataclass
from threading import Event
import copy,hashlib,json,os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QPushButton
from shiboken6 import delete,isValid
from qt_app import learning_help_search as helper
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import Reading,read,scroll
from test_learning_guided_review_completion_ui import guided_source_font

TOPIC='learning:add-category-tags';CONTEXT='add-category-tags'

@dataclass
class Category:
    id:str;name:str
    def to_dict(self):return {'id':self.id,'name':self.name}

class Categories:
    def __init__(self,records=()):
        self.items={'target':Category('target','Synthetic target'),'source':Category('source','Synthetic source')}
        self.records=records;self._state=NS(removed_tag_ids={'removed'})
    def get(self,key):return self.items.get(key)
    def path_label(self,key):return self.items[key].name if key in self.items else 'Unavailable category'
    def all_tags(self):return self.records

class Identity:
    def __init__(self,records):self.records=records;self.calls=[]
    def plan(self,values,**kw):
        self.calls.append(tuple(values));query=values[0].casefold()
        known=next((r for r in self.records if query in [r.display.casefold(),*(x.casefold() for x in r.aliases)]),None)
        entry=NS(status='tombstone' if query=='removed' else 'resolved' if known else 'new',stable_id='removed' if query=='removed' else known.id if known else '')
        return NS(entries=(entry,),blockers=(entry,) if entry.status=='tombstone' else ())

@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    from core.tag_database import TagRecord
    from qt_app import knowledge_page as ui
    calls=[]
    def forbidden(*a,**kw):calls.append(True);pytest.fail('No actual KnowledgePage,identity service or Category writer')
    monkeypatch.setattr(ui.KnowledgePage,'__init__',forbidden)
    monkeypatch.setattr(ui.ConfirmedTagIdentityService,'__init__',forbidden)
    records=(TagRecord('blue','Synthetic blue',category='source',aliases=['azure']),TagRecord('green','Synthetic green',category='source'),TagRecord('here','Already here',category='target'),TagRecord('ignored','Ignored name',category='source'))
    cats=Categories(records);identity=Identity(records);knowledge=NS(effective_aliases=lambda r:r.aliases)
    h=NS(reloads=[],restores=[],receipt=None,reload_ok=True,review_hook=None,reload_hook=None,available=True,calls=calls,ui=ui,records=records,cats=cats,identity=identity,scope=qt_test_scope)
    def refresh(continuing):
        h.reloads.append(continuing)
        if h.reload_hook:return h.reload_hook(continuing)
        return h.reload_ok
    def review(*a,**kw):
        h.restores.append(tuple(a[2].entries));out=getattr(h,'review_result',None) or NS(plan=a[2],restored_ids=('removed','companion'),cancelled=False,blocked=False)
        h.receipt=out
        if h.review_hook:h.review_hook()
        return out
    monkeypatch.setattr(ui,'review_removed_identities',review)
    d=ui.AddTagToCategoryDialog(records,cats,'target',ignored_names=('Ignored name',),removed_tag_ids=('removed',),knowledge=knowledge,identity_service=identity,identity_recovery_resolver=lambda key:TagRecord('removed','Removed synthetic Tag') if h.available else None,restoration_reloader=refresh)
    h.d=d;h.finished=[];d.finished.connect(h.finished.append);qt_test_scope.show(d,size=(920,620))
    yield h
    assert not calls
    if isValid(d):delete(d)

def select(d,*ids):
    for i in range(d.results.topLevelItemCount()):
        row=d.results.topLevelItem(i);row.setSelected(row.data(0,Qt.UserRole) in ids)
def state(d):return (d.search.text(),d.selected_tag_ids(),d.move_button.isEnabled(),d.create_button.isEnabled(),d.create_status.text())
def restore(h):h.d.search.setText('removed');QTest.mouseClick(h.d.create_button,Qt.LeftButton)

def test_exact_guide_and_preserved_identity():
    from qt_app.help_content import ADD_CATEGORY_TAGS_HELP,section_help
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());a=next(t for t in c['topics'] if t['topic_id']==TOPIC)
    assert a['body']==section_help(CONTEXT)==ADD_CATEGORY_TAGS_HELP
    assert helper.LEARNING_CONTEXT_TOPICS[CONTEXT]==TOPIC
    for term in ('Move Selected Here','Already here','200 matches','Always ignored','Nothing is saved until',
        'Continue with Restored Tag','Closing after a returned restoration does not undo','failed note saves','never replays','Local Only'):assert term in a['body']
    s=json.loads(Path('docs/patches/LRN-01G81A-reviewed-identity.json').read_bytes());p=Path(s['previous_snapshot']['path']);old=json.loads(p.read_bytes())
    assert hashlib.sha256(p.read_bytes()).hexdigest()==s['previous_snapshot']['sha256']
    assert hashlib.sha256(json.dumps(c['topics'][:old['topic_count']],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==s['previous_topic_objects_sha256']

@pytest.mark.parametrize('action',['query','selection'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_current_query_selection_restored_before_reading(owner,monkeypatch,action,marker):
    d=owner.d;select(d,'green');before=state(d);r=Reading(d,marker);seen=[];original=helper.close_learning_libraries
    def settle(w):seen.append(state(d));return original(w)
    monkeypatch.setattr(helper,'close_learning_libraries',settle)
    d.search.setText('azure') if action=='query' else select(d,'blue')
    assert seen and all(x==before for x in seen) and state(d)==before and not owner.finished
    r.refuse=False;r.close();assert state(d)==before

@pytest.mark.parametrize('route',['accept','reject','close','escape','move','create','restore','done-create','done-restore'])
def test_results_require_reading_and_original_eligibility(owner,route):
    d=owner.d
    if route in ['create','done-create']:d.search.setText('Brand new synthetic name')
    elif route=='restore':d.search.setText('removed')
    else:select(d,'blue')
    r=Reading(d,'collectigenLearningLibraryOwner');before=state(d)
    if route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    elif route=='move':QTest.mouseClick(d.move_button,Qt.LeftButton)
    elif route in ['create','restore']:QTest.mouseClick(d.create_button,Qt.LeftButton)
    elif route.startswith('done-'):d.done(d.CREATE_RESULT if route=='done-create' else d.RESTORE_RESULT)
    else:getattr(d,route)()
    assert not owner.finished and not owner.restores and state(d)==before
    r.refuse=False;r.close()

@pytest.mark.parametrize('query',['azure','Synthetic blue','removed',''])
def test_create_cannot_bypass_known_alias_removed_or_empty(owner,query):
    d=owner.d;d.search.setText(query);d.done(d.CREATE_RESULT);assert not owner.finished

def test_multi_selection_moves_existing_ids_only(owner):
    d=owner.d;select(d,'blue','green','here');assert set(d.selected_tag_ids())=={'blue','green'}
    assert any('Always ignored' in d.results.topLevelItem(i).text(3) for i in range(d.results.topLevelItemCount()))
    d.accept();assert owner.finished==[QDialog.Accepted]

def test_new_name_returns_unsaved_editor_intent(owner):
    d=owner.d;d.search.setText('Brand new synthetic name');QTest.mouseClick(d.create_button,Qt.LeftButton)
    assert owner.finished==[d.CREATE_RESULT] and not owner.restores and not owner.reloads

@pytest.mark.parametrize('continuing',[False,True])
def test_saved_receipt_refreshes_before_close_or_continue_without_restore_replay(owner,continuing):
    h=owner;h.reload_ok=False;restore(h);d=h.d
    assert d._restoration_receipt is h.receipt and h.receipt.restored_ids==('removed','companion')
    assert len(h.restores)==1 and not h.finished and not d.restoration_refreshed
    d.search.setText('another name');assert d.query()=='removed'
    h.reload_ok=True
    QTest.mouseClick(d.create_button,Qt.LeftButton) if continuing else d.reject()
    assert h.finished==([d.RESTORE_RESULT] if continuing else [QDialog.Rejected])
    assert h.reloads==[True,continuing] and len(h.restores)==1 and d.restoration_refreshed

@pytest.mark.parametrize('failure',['busy','error','late-reading','target-changed'])
def test_refresh_failure_retains_receipt_and_retries_refresh_only(owner,failure):
    h=owner;h.reload_ok=False;restore(h);d=h.d
    def callback(continuing):
        if failure=='error':raise OSError('Synthetic refresh unavailable')
        if failure=='late-reading':Reading(d,'collectigenLearningLibraryOwner');return True
        if failure=='target-changed':return not continuing
        return False
    h.reload_hook=callback;QTest.mouseClick(d.create_button,Qt.LeftButton)
    assert not h.finished and len(h.restores)==1 and d._restoration_receipt is h.receipt and not d.restoration_refreshed
    for child in d.findChildren(Reading):child.refuse=False;child.close()
    h.reload_hook=None;h.reload_ok=True;d.reject()
    assert h.finished==[QDialog.Rejected] and len(h.restores)==1 and h.reloads[-1] is False

def test_late_note_after_restore_retains_return_before_refresh(owner):
    h=owner;h.review_hook=lambda:Reading(h.d,'collectigenLearningLibraryOwner');restore(h)
    assert not h.finished and not h.reloads and len(h.restores)==1 and h.d._restoration_receipt is h.receipt
    for r in h.d.findChildren(Reading):r.refuse=False;r.close()
    QTest.mouseClick(h.d.create_button,Qt.LeftButton)
    assert h.finished==[h.d.RESTORE_RESULT] and len(h.restores)==1 and h.reloads==[True]

@pytest.mark.parametrize('mutation',['category','record','reentrant-query','service','destroy'])
def test_late_source_context_refuses_ordinary_move(owner,monkeypatch,mutation):
    d=owner.d;select(d,'blue')
    def settle(w):
        if mutation=='category':owner.cats.items['target'].name='Changed target'
        elif mutation=='record':owner.records[0].display='Changed Tag'
        elif mutation=='reentrant-query':d.search.setText('late')
        elif mutation=='service':d.identity_service=object()
        else:delete(d)
        return True
    with monkeypatch.context() as m:m.setattr(helper,'close_learning_libraries',settle);d.accept()
    if mutation=='reentrant-query':
        assert owner.finished==[QDialog.Accepted] and d.query()=='' and d.selected_tag_ids()==('blue',)
    else:assert not owner.finished

@pytest.mark.parametrize('mode',['close','continue','legacy','target-changed','target-missing'])
def test_original_parent_adapter_refreshes_without_implicit_membership(owner,monkeypatch,mode):
    ui=owner.ui;events=[];cats=Categories(owner.records)
    workspace=NS(session=cats,has_unsaved_changes=lambda:False)
    def refresh():
        events.append('reload');workspace.session=Categories(owner.records)
        if mode=='target-changed':workspace.session.items['target'].name='Changed target'
        if mode=='target-missing':workspace.session.items.pop('target')
        return True
    workspace.reload_from_live=refresh
    workspace.apply_tag_category_change=lambda *a,**kw:events.append(('move',a))
    class Rules:
        def __init__(self,*a):pass
        def combined(self):return {'ignore_rules':[]}
    class Chooser:
        CREATE_RESULT=2;RESTORE_RESULT=3
        def __init__(self,*a,restoration_reloader=None,**kw):self.reload=restoration_reloader
        def exec(self):
            if mode=='legacy':return self.RESTORE_RESULT
            continuing=mode!='close';ok=self.reload(continuing)
            assert ok==(mode not in ['target-changed','target-missing'])
            self.restoration_refreshed=ok
            return self.RESTORE_RESULT if continuing and ok else QDialog.Rejected
        def restored_tag_id(self):return 'removed'
    monkeypatch.setattr(ui,'AutomationRuleRepository',Rules)
    monkeypatch.setattr(ui,'AddTagToCategoryDialog',Chooser)
    page=NS(category_workspace=workspace,tags=NS(),editor_context=NS(defaults=Path('synthetic-defaults'),user=Path('synthetic-user')))
    ui.KnowledgePage._add_tags_to_category(page,'target')
    assert events[0]=='reload' and events.count('reload')==1
    assert len([e for e in events if isinstance(e,tuple)])==(1 if mode in ['continue','legacy'] else 0)

def test_restore_result_without_saved_receipt_cannot_continue(owner):
    owner.d.done(owner.d.RESTORE_RESULT)
    assert not owner.finished and not owner.reloads and not owner.restores

def test_original_result_limit_requires_refining_search(owner):
    from core.tag_database import TagRecord
    records=tuple(TagRecord(str(i),f'Synthetic term {i:03d}',category='source') for i in range(250))
    d=owner.ui.AddTagToCategoryDialog(records,Categories(records),'target',identity_service=Identity(records))
    try:
        assert d.results.topLevelItemCount()==200 and '200 of 250' in d.result_summary.text()
        d.search.setText('Synthetic term 249')
        assert d.results.topLevelItemCount()==1 and d.results.topLevelItem(0).data(0,Qt.UserRole)=='249'
    finally:delete(d)

def test_missing_removed_record_cannot_launch_restoration(owner):
    owner.available=False;owner.d.search.setText('removed')
    assert not owner.d.create_button.isEnabled();owner.d._create_or_restore()
    assert not owner.restores and not owner.reloads and not owner.finished

def test_new_alias_after_search_cannot_create_duplicate(owner):
    d=owner.d;d.search.setText('New synthetic alias');owner.records[0].aliases.append('New synthetic alias')
    d.done(d.CREATE_RESULT)
    assert not owner.finished and 'instead of creating a duplicate' in d.reading_status.text()

def test_selected_tag_now_in_target_cannot_return_stale_move(owner):
    d=owner.d;select(d,'blue');owner.records[0].category='target';d.accept()
    assert not owner.finished and 'selected vocabulary changed' in d.reading_status.text()

def test_returned_identity_change_cannot_move_another_tag_on_retry(owner):
    h=owner;h.reload_ok=False;restore(h);d=h.d
    def mutate(continuing):d._restored_tag_id='another-tag';return True
    h.reload_hook=mutate;QTest.mouseClick(d.create_button,Qt.LeftButton)
    assert not h.finished and not d.restoration_refreshed
    count=len(h.reloads);QTest.mouseClick(d.create_button,Qt.LeftButton)
    assert len(h.reloads)==count and not h.finished and d._restoration_ids==('removed','companion')
    h.reload_hook=None;h.reload_ok=True;d.reject()
    assert h.finished==[QDialog.Rejected] and len(h.restores)==1

def test_saved_return_cannot_swap_its_refresh_owner(owner):
    h=owner;h.reload_ok=False;restore(h);d=h.d
    def mutate(continuing):d.restoration_reloader=lambda _:True;return True
    h.reload_hook=mutate;QTest.mouseClick(d.create_button,Qt.LeftButton)
    assert not h.finished and not d.restoration_refreshed
    d.reject();assert not h.finished and len(h.restores)==1

@pytest.mark.parametrize('route',['close','escape'])
def test_saved_return_close_routes_wait_for_guarded_refresh(owner,route):
    h=owner;h.reload_ok=False;restore(h);d=h.d
    def close():d.close() if route=='close' else QTest.keyClick(d,Qt.Key_Escape)
    close();assert not h.finished and d.isVisible() and d._restoration_receipt is h.receipt
    h.reload_ok=True;close()
    assert h.finished==[QDialog.Rejected] and len(h.restores)==1 and h.reloads==[True,False,False]

@pytest.mark.parametrize('kind',['cancelled','blocked','empty'])
def test_unsaved_review_outcome_never_refreshes_or_completes(owner,kind):
    h=owner;h.review_result=NS(restored_ids=(),cancelled=kind=='cancelled',blocked=kind=='blocked')
    restore(h);assert not h.finished and not h.reloads and h.d._restoration_receipt is None

@pytest.mark.parametrize('failed_save',[False,True])
def test_actual_late_note_retains_saved_receipt_without_restore_replay(owner,monkeypatch,library,failed_save):
    h=owner;h.reload_ok=False;restore(h);d=h.d;before_reloads=list(h.reloads)
    guide,lib=read(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton)
    QTest.keyClicks(lib.note,'Synthetic note after returned restoration')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel);save=library[0].save_note
    if failed_save:
        def unavailable(*a,**kw):raise OSError('Synthetic late note unavailable')
        monkeypatch.setattr(library[0],'save_note',unavailable);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    QTest.mouseClick(d.create_button,Qt.LeftButton)
    assert not h.finished and h.reloads==before_reloads and len(h.restores)==1 and d._restoration_receipt is h.receipt
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    lib.close();guide.close();h.reload_ok=True;QTest.mouseClick(d.create_button,Qt.LeftButton)
    assert h.finished==[d.RESTORE_RESULT] and len(h.restores)==1 and h.reloads==[True,True]

def test_pending_help_search_never_replays_category_move(owner,monkeypatch):
    from core.learning_help_catalog import help_guide_topics
    d=owner.d;select(d,'blue');entered,release=Event(),Event()
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([('synthetic:category','Synthetic category','## Move\n\nReview.','synthetic:G81A')]))
    def held(*a,**kw):
        entered.set();assert release.wait(10);assert not kw['should_continue']()
        raise InterruptedError('Synthetic Help search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'move');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        d.accept();assert not owner.finished
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();assert not owner.finished
        d.accept();assert owner.finished==[QDialog.Accepted]
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)

@pytest.mark.parametrize('failed_save',[False,True])
@pytest.mark.parametrize('action',['query','move','create','restore','close'])
def test_actual_isolated_notes_hold_ordinary_and_restore_intent(owner,monkeypatch,library,failed_save,action):
    h=owner;d=h.d
    if action=='create':d.search.setText('Brand new synthetic name')
    elif action=='restore':d.search.setText('removed')
    else:select(d,'blue')
    before=state(d);guide,lib=read(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic category reading note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel);save=library[0].save_note
    if failed_save:
        def unavailable(*a,**kw):raise OSError('Synthetic note store unavailable')
        monkeypatch.setattr(library[0],'save_note',unavailable);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    def act():
        if action=='query':d.search.setText('green')
        elif action=='move':QTest.mouseClick(d.move_button,Qt.LeftButton)
        elif action in ['create','restore']:QTest.mouseClick(d.create_button,Qt.LeftButton)
        else:d.reject()
    act();assert state(d)==before and not h.finished and not h.restores and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    lib.close();guide.close();assert not h.finished;act()
    assert bool(h.finished)==(action!='query')

@pytest.mark.parametrize('theme',['light','dark'])
def test_category_tag_help_offline_find_return(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);d=owner.d;select(d,'blue');before=state(d);group=theme+'-category-tag-guide'
    capture(d,group,'01_selection');d.activateWindow();d.search.setFocus();QTest.keyClick(d.search,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    guide=d.help_button._help_dialog;scroll(guide.guide,guide,group,'02_guide');guide.close();guide,lib=read(d,library)
    assert lib._context==CONTEXT and lib._current.topic.topic_id==TOPIC
    r=lib._reader;scroll(r.guide,r,group,'03_offline');QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'Closing after a returned restoration does not undo');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert r.guide.textCursor().hasSelection();capture(r,group,'04_find')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton);lib.close();guide.close();assert state(d)==before
    capture(d,group,'05_return')

@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('mode',['ordinary','new','removed-unavailable','saved-return','refused'])
def test_category_tag_source_states(owner,theme,mode,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);h=owner;d=h.d
    if mode=='ordinary':select(d,'blue','green')
    elif mode=='new':d.search.setText('Brand new synthetic name')
    elif mode=='removed-unavailable':h.available=False;d.search.setText('removed')
    elif mode=='saved-return':h.reload_ok=False;restore(h)
    else:
        select(d,'blue');Reading(d,'collectigenLearningLibraryOwner');d.accept();assert not h.finished
    capture(d,theme+'-category-tag-state',mode)
