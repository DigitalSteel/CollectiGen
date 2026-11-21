"""Original named modifier slots, canonical transaction and caller; synthetic only."""
import ast,json,traceback
from pathlib import Path
from types import MethodType
import pytest
from PySide6.QtCore import QTimer,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QScrollArea
from test_learning_tag_basic_controls_ui import basics,activate
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_details_factory_ui import Reading
from test_learning_focused_help_ui import capture,wait_for
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_tag_source_return_ui import make_source_editor
from test_learning_tag_identity_return_ui import retained_source
from test_tag_creation_performance import _finish_tag_save

ROOT=Path(__file__).resolve().parents[1]
GROUP='modifier_color'
PRESERVED='future_finish:matte'


@pytest.fixture
def slots(basics,tmp_path,monkeypatch,request):
    from core import tag_record_save as backend
    from core.knowledge_relationships import KnowledgeRelationship,RelationshipEndpoint,SPECIFICITY,ALLOWED_DIMENSION
    from qt_app.components import IncrementalResultRow
    o=basics;p=o.p;settings=getattr(request,'param',{});has_base=settings.get('base',True);suggestion=settings.get('suggestion',False)
    # Extend only the already generated fixture stores, never repository/user
    # defaults. Keep the stock fixture's envelope and unrelated records exact.
    authorities=o.request.authorities
    if settings.get('category_base',False):
        assert authorities.category_default.resolve().is_relative_to(tmp_path.resolve())
        categories=json.loads(authorities.category_default.read_bytes())
        next(item for item in categories['categories'] if item['id']=='test')['base_tag_id']='parent_tag'
        authorities.category_default.write_text(json.dumps(categories,ensure_ascii=False)+'\n',encoding='utf-8')
    payload=json.loads(o.live.path.read_bytes())
    selected=next(t for t in payload['tags'] if t['id']=='untouched_tag');selected.setdefault('relations',{})['attributes']=[PRESERVED]
    if suggestion:selected['display']='Blue Parent Tag'
    payload['tags'].append({'id':'red_tag','display':'Red','category':GROUP,'future_value':{'keep':True}})
    o.live.path.write_text(json.dumps(payload,ensure_ascii=False)+'\n',encoding='utf-8')
    relations=json.loads(authorities.relationship_default.read_bytes())
    for item in relations['relationships']:
        if item['kind']==ALLOWED_DIMENSION:
            item.setdefault('details',{})['value_scope']='all'
            for endpoint in item['endpoints']:
                if endpoint['kind']=='tag':endpoint['id']='parent_tag';endpoint['label']='Parent Tag'
    if has_base:
        relations['relationships'].append(KnowledgeRelationship(id='specificity.untouched.synthetic',kind=SPECIFICITY,endpoints=(RelationshipEndpoint('tag','untouched_tag',selected['display']),RelationshipEndpoint('tag','parent_tag','Parent Tag')),source='synthetic_review',layer='default',details=(('compatibility_projection','tag.relations.parent'),)).to_dict())
    authorities.relationship_default.write_text(json.dumps(relations,ensure_ascii=False)+'\n',encoding='utf-8')
    live,services=backend.load_tag_save_authority(o.live.path,authorities,rule_pair_admission=o.live.rule_pair_admission)
    o.live=live;o.selected=live.tags['untouched_tag'];o.initial=live._loaded_bytes;p.tags=live;p.categories=live._categories;p.foundation=services['foundation_snapshot']
    for name,value in services.items():setattr(p,'_'+name,value)
    assert p._modifier_composition_service is not None,p._modifier_composition_error
    assert p._modifier_policy_service is not None,p._modifier_policy_error
    old_source=o.source;p._active_tag_source_editor=None;QDialog.done(old_source,QDialog.Rejected);old_source.deleteLater();o.scope.app.processEvents()
    caller=tmp_path/'modifier-caller';caller.mkdir();o.source=make_source_editor(o,caller,monkeypatch,'light');p._active_tag_source_editor=o.source
    ns=p._prepare_tag_save.__func__.__globals__;owner=next(n for n in ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes()).body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    for name in ('_refresh_tag_composition','_modifier_definitions','_modifier_group_label','_suggested_base_from_tag_name','_modifier_suggestion_was_rejected','_refresh_tag_composition_preview','_tag_relation_candidate_error','_tag_aliases'):
        n=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[n],type_ignores=[]),'original-modifier-source-presenter','exec'),ns);setattr(p,name,MethodType(ns[name],p))
    # Allowed Details is another saved authority; this cohort does not edit it.
    p._refresh_tag_reuse_policy=lambda record:None
    for e in (p.tag_parent,p.tag_implies,p.tag_conflicts,p.tag_effective_base):e.knowledge=live;e.categories=p.categories
    p.tag_model.set_rows([IncrementalResultRow(t.id,(t.display,p.categories.path_label(t.category),'Synthetic')) for t in live.tags.values()])
    p._load_tag_record_into_editor(o.selected,load_examples=False);p._restore_tag_selection((o.selected.id,))
    o.other_before={k:t.to_dict() for k,t in live.tags.items() if k!=o.selected.id};o.relations_before=authorities.relationship_default.read_bytes();o.errors=[]
    assert PRESERVED in p.tag_attributes.values()
    if has_base:
        assert p._editor_effective_base()[0]=='parent_tag'
        assert p.tag_attributes.slot_box(GROUP) is not None,p.tag_attributes.status.text()
        box=p.tag_attributes.slot_box(GROUP)
        assert box.findData('blue_tag')>=0 and box.findData('red_tag')>=0
    watchdog=QTimer(p);watchdog.setSingleShot(True)
    def timeout():
        o.errors.append('Synthetic modifier driver timed out')
        d=getattr(p,'_active_tag_editor_dialog',None)
        if d is not None:QDialog.done(d,QDialog.Rejected)
    watchdog.timeout.connect(timeout);watchdog.start(15000)
    try:yield o
    finally:watchdog.stop();watchdog.deleteLater()


def task(o):
    p=o.p;i=next(i for i in range(p.tag_editor_tabs.count()) if p.tag_editor_tabs.tabText(i)=='Relationships')
    QTest.mouseClick(p.tag_editor_tabs.tabBar(),Qt.LeftButton,pos=p.tag_editor_tabs.tabBar().tabRect(i).center());o.scope.app.processEvents()
    i=next(i for i in range(p.tag_relationship_tasks.count()) if p.tag_relationship_tasks.tabText(i).replace('&&','&')=='Base & Composition')
    QTest.mouseClick(p.tag_relationship_tasks,Qt.LeftButton,pos=p.tag_relationship_tasks.tabRect(i).center());o.scope.app.processEvents()
    box=p.tag_attributes.slot_box(GROUP)
    d=getattr(p,'_active_tag_editor_dialog',None)
    if d is not None and box is not None:
        for scroll in d.findChildren(QScrollArea):
            if scroll.widget() is p.tag_editor_panel:scroll.ensureWidgetVisible(box)
        o.scope.app.processEvents()
    return box


def choose(o,value):
    box=task(o);assert box is not None
    activate(o,box,value)


def finish(o,count,value,*,source=None,rejected=False):
    from core import tag_record_save as backend
    assert len(o.pool.tasks)==count,(len(o.pool.tasks),o.p.tag_save_status.text())
    assert o.request.mode=='modifiers'
    change=json.loads(o.request.changes_json)['changes'][0]
    if source:assert change['source']==source
    assert change['group']==GROUP and change['previous_value_ids'] in ([],['blue_tag'],['red_tag'])
    o.pool.tasks[-1].run();_finish_tag_save(o.p)
    assert o.p._tag_save_outcome is True and 'needs attention' not in o.p.tag_save_status.text(),o.p.tag_save_status.text()
    disk,services=backend.load_tag_save_authority(o.live.path,o.request.authorities,rule_pair_admission=o.live.rule_pair_admission)
    composition=services['modifier_composition_service'].effective_for_tag(o.selected.id);resolved=composition.by_family()[GROUP]
    assert resolved.value_id==value
    if rejected:assert resolved.operation=='reject_exact_name_suggestion'
    assert PRESERVED in composition.values and PRESERVED in o.p.tag_attributes.values()
    assert o.p.tag_attributes.resolved_values().get(GROUP,'')==value
    assert not o.p.tag_attributes.pending_changes()
    assert disk.tags[o.selected.id].to_dict()['future_record']==o.selected.to_dict()['future_record']
    assert {k:t.to_dict() for k,t in disk.tags.items() if k!=o.selected.id}==o.other_before
    assert o.request.authorities.relationship_default.read_bytes()==o.relations_before
    assert o.p.current_tag_id==o.selected.id and o.p.tag_model.stable_id(o.p.tag_list.currentIndex())==o.selected.id
    assert len(o.backend_results)==len(o.finishes)==len(o.source._source_refresh_calls)==count
    assert len(o.classifications)==count and all(c.change_kind=='modifier_policy' for c in o.classifications)
    retained_source(o)


def save(o,d):next(b for b in d.findChildren(QPushButton) if b.text()=='Save Tag' and b.isVisible()).click()


def modal(o,scenario):
    p=o.p;dialogs=[]
    def drive():
        d=p._active_tag_editor_dialog;dialogs.append(d)
        try:
            d.resize(1100,880);d.show();o.scope.app.processEvents();scenario(d)
            next(b for b in d.findChildren(QPushButton) if b.text()=='Close' and b.isVisible()).click()
        except BaseException:o.errors.append(traceback.format_exc(limit=4));QDialog.done(d,QDialog.Rejected)
    QTimer.singleShot(0,drive);p._open_tag_details(o.selected.id,o.source)
    assert not o.errors,o.errors
    assert dialogs[0].result()==QDialog.Accepted
    retained_source(o)


@pytest.mark.parametrize('mode',['persistent','light','dark'])
def test_original_named_slot_set_replace_clear_and_caller(slots,mode,guided_source_font):
    from qt_app.theme import apply_theme
    from qt_app.components import window_status_footer
    o=slots
    if mode!='persistent':apply_theme(o.scope.app,mode)
    def scenario(d=None):
        for count,value in enumerate(('blue_tag','red_tag',''),1):
            choose(o,value)
            if d is not None:
                assert len(o.pool.tasks)==count-1
                if count==1:capture(d,mode+'-modifier-values','00_pending_value')
                save(o,d)
            finish(o,count,value,source='manual_clear' if not value else 'manual_choice')
            if d is not None and count in (1,3):
                wait_for(lambda:'Tag saved.' in window_status_footer(d).context_summary.completeText())
                capture(d,mode+'-modifier-values','01_saved_blue' if count==1 else '02_saved_not_set')
    if mode=='persistent':scenario()
    else:modal(o,scenario)


@pytest.mark.parametrize('slots',[{'base':False}],indirect=True)
def test_original_modifier_without_base_retains_values_read_only(slots):
    o=slots;assert task(o) is None and not o.p.tag_attributes._available
    assert 'Choose a Base Tag' in o.p.tag_attributes.status.text()
    assert PRESERVED in o.p.tag_attributes.values() and not o.pool.tasks
    assert o.live.path.read_bytes()==o.initial;retained_source(o)


def test_original_unavailable_composition_authority_is_honest(slots):
    o=slots;o.p._modifier_composition_service=None;o.p._modifier_composition_error='Synthetic source authority unavailable';o.p._refresh_tag_composition();task(o)
    assert not o.p.tag_attributes._available and 'unavailable' in o.p.tag_attributes.status.text().lower()
    assert PRESERVED in o.p.tag_attributes.values() and not o.pool.tasks
    assert o.live.path.read_bytes()==o.initial;retained_source(o)


def test_original_modifier_reading_refusal_retains_draft_no_replay(slots):
    o=slots;r=Reading(o.root)
    try:
        choose(o,'blue_tag');assert len(o.pool.tasks)==0 and o.p._tag_save_pending
        assert o.live.path.read_bytes()==o.initial and o.p.tag_attributes.pending_changes()
        r.refuse=False;r.close();QTest.qWait(max(50,o.p._tag_save_timer.interval()*3));assert len(o.pool.tasks)==0
        choose(o,'red_tag');finish(o,1,'red_tag',source='manual_choice')
    finally:r.refuse=False;r.close()


@pytest.mark.parametrize('slots',[{'suggestion':True}],indirect=True)
@pytest.mark.parametrize('decision',['use','dismiss'])
def test_original_exact_name_modifier_suggestion_is_explicit(slots,decision):
    o=slots;task(o);assert not o.p.tag_attributes.resolved_values() and not o.pool.tasks
    label='Use Suggested' if decision=='use' else 'Dismiss'
    next(b for b in o.p.tag_attributes.findChildren(QPushButton) if b.text()==label and b.isVisible()).click()
    finish(o,1,'blue_tag' if decision=='use' else '',source='exact_name_suggestion' if decision=='use' else 'reject_exact_name_suggestion',rejected=decision=='dismiss')
    assert not any(b.text()=='Use Suggested' and b.isVisible() for b in o.p.tag_attributes.findChildren(QPushButton))
