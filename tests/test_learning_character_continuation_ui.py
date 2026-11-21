"""F09 saved-Tag continuation over one generated Knowledge authority."""
import ast,json,traceback
from hashlib import sha256
from pathlib import Path
from types import MethodType,SimpleNamespace as NS
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QPushButton,QTreeWidgetItem
from test_learning_tag_basic_controls_ui import basics
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_tag_identity_return_ui import retained_source
from test_learning_tag_details_factory_ui import Reading

ROOT=Path(__file__).resolve().parents[1]
ALIAS='Reviewed optional identity'

@pytest.fixture
def continuation(basics,tmp_path,monkeypatch):
    import core
    from core import tag_record_save as backend
    from core.character_tag_bridge import CharacterTagBridge
    from core.tag_alias_relationships import TagAliasChange,TagAliasMove,TagAliasProposal,TagAliasRelationshipService
    from core.modifier_role_decisions import modifier_role_resolutions
    from core.relationship_workspace import RelationshipWorkspaceService
    from core.modifier_composition import ModifierCompositionService
    from core.allowed_dimension_policy import AllowedDimensionPolicyService
    from core.tag_semantic_relationships import TagSemanticRelationshipService
    from qt_app.character_record_editor import CharacterRecordEditorDialog
    from qt_app.tag_alias_preflight_dialog import TagAliasPreflightDialog
    o=basics;p=o.p;authorities=o.request.authorities
    root=o.live.path.parent;assert root.resolve().is_relative_to(tmp_path.resolve())
    assert authorities.relationship_user.parent==root
    # Only freshly generated Category metadata is changed for this fixture.
    assert p.categories.default_path.resolve().is_relative_to(tmp_path.resolve())
    payload=json.loads(p.categories.default_path.read_bytes())
    next(v for v in payload['categories'] if v['id']==o.selected.category)['semantic_role']='character_identity'
    p.categories.default_path.write_text(json.dumps(payload)+'\n',encoding='utf-8');p.categories.load()
    database=core.CharacterDatabase(root,recover_interrupted=False);assert database.default_relationship_path==authorities.relationship_default
    database.save();o.database=database;p.characters=database;o.reviews=[];o.warnings=[];o.refreshes=[]
    p.editor_context=NS(defaults=authorities.relationship_default.parent,relationships=authorities.relationship_user)
    p.tag_identity_inline_editor=None;p._tag_identity_inline_key=None;p._character_editor_factory=CharacterRecordEditorDialog
    p._queue_identity_dependency_refresh=lambda *args:o.refreshes.append(args)
    ns=p._prepare_tag_save.__func__.__globals__
    ns.update(locals());ns.update(Qt=Qt,QTimer=QTimer,QDialog=QDialog,QTreeWidgetItem=QTreeWidgetItem,CharacterRecordEditService=core.CharacterRecordEditService,TagCollection=core.TagCollection,normalize_tag=core.normalize_tag,SimpleNamespace=NS,KnowledgePage=type(p),DEFAULTS_DIR=authorities.relationship_default.parent,RELATIONSHIPS_PATH=authorities.relationship_user)
    monkeypatch.setattr(ns['QMessageBox'],'warning',lambda *args:o.warnings.append(args[1:]))
    owner=next(n for n in ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes()).body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    names=['_complete_character_creation_decision','_inline_character_record_saved','_refresh_tag_identity','_set_tag_identity_inline_editor','_character_source_tag_label','_character_identity_tag_label','_character_outfit_tag_label','_reload_modifier_roles','_reload_modifier_policies','_reload_modifier_compositions','_reload_tag_semantic_relationships','_reload_tag_aliases','_confirm_alias_additions','_tag_aliases']
    for name in names:
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'original-f09-method','exec'),ns);setattr(p,name,MethodType(ns[name],p))
    p._reload_modifier_roles()
    # F07's fixture deliberately refused unprepared palette rebuilds. F09's
    # ordinary post-alias caller refresh uses the original stock rebuild route.
    palette=o.source.tag_palette
    monkeypatch.setattr(palette,'_rebuild_knowledge_index',MethodType(type(palette)._rebuild_knowledge_index,palette))
    o.context_trace=[];original_settle=p._settle_tag_editor_action
    def settle(*,expected_context=None):
        before=p._tag_learning_context();result=original_settle(expected_context=expected_context)
        if not result and expected_context is not None:
            a={v[0]:v[1:] for v in expected_context[-1]};b={v[0]:v[1:] for v in before[-1]}
            o.context_trace.append([(key,str(a.get(key))[:350],str(b.get(key))[:350]) for key in a.keys()|b.keys() if a.get(key)!=b.get(key)])
        return result
    p._settle_tag_editor_action=settle
    o.before=o.live.path.read_bytes();o.relationship_before=authorities.relationship_user.read_bytes();o.allowed_alias=False
    o.original_records={key:r.to_dict() for key,r in o.live.tags.items()}
    yield o
    if p.tag_identity_inline_editor is not None:p.tag_identity_inline_editor.dispose()

def existing(o):
    record=o.database.add_character(o.selected.display,creator='Retained typed fact');o.database.save();o.p._reload_modifier_roles();return record

def review(o,*,accept=True,late=False,theme=None):
    def decide():
        d=QApplication.activeModalWidget()
        try:
            assert hasattr(d,'continue_button') and d.continue_button.isEnabled()
            o.reviews.append(d.plan.action)
            if theme:capture(d,theme+'-link-alias','00_optional_alias_review')
            if accept:d.continue_button.click()
            else:d.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel).click()
            if late:o.reader=Reading(o.p._active_tag_editor_dialog)
        except BaseException:
            o.errors.append(traceback.format_exc(limit=4))
            if isinstance(d,QDialog):QDialog.done(d,QDialog.Rejected)
    QTimer.singleShot(0,decide)

def modal(o,operation):
    p=o.p;o.errors=[];watch=QTimer(p);watch.setSingleShot(True)
    def timeout():
        o.errors.append('F09 source modal timed out')
        if p._active_tag_editor_dialog is not None:QDialog.done(p._active_tag_editor_dialog,QDialog.Rejected)
    watch.timeout.connect(timeout);watch.start(18000)
    def drive():
        d=p._active_tag_editor_dialog
        try:
            d.resize(1100,880);d.show();operation(d)
            reader=getattr(o,'reader',None)
            if reader is not None:reader.refuse=False;reader.close()
            next(b for b in d.findChildren(QPushButton) if b.text()=='Close' and b.isVisible()).click()
        except BaseException:o.errors.append(traceback.format_exc(limit=5));QDialog.done(d,QDialog.Rejected)
    QTimer.singleShot(0,drive)
    try:p._open_tag_details(o.selected.id,o.source)
    finally:watch.stop()
    assert not o.errors,o.errors
    if not o.allowed_alias:assert o.live.path.read_bytes()==o.before
    else:
        for key,before in o.original_records.items():
            current=o.live.tags[key].to_dict();before=dict(before)
            if key==o.selected.id:current.pop('aliases',None);before.pop('aliases',None)
            assert current==before
    assert not o.pool.tasks
    retained_source(o)

@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('with_alias',[False,True],ids=['link','link-alias'])
def test_saved_tag_links_through_real_bridge_then_optional_alias(continuation,theme,with_alias,guided_source_font):
    from qt_app.theme import apply_theme
    o=continuation;p=o.p;apply_theme(o.scope.app,theme);record=existing(o);o.allowed_alias=with_alias
    def act(d):
        if with_alias:review(o,theme=theme)
        message=p._complete_character_creation_decision({'action':'link_existing','record_id':record.id,'alias':ALIAS if with_alias else ''},o.selected,d)
        assert not p._character_creation_link_failed and 'linked' in message,message
        o.database.load();assert o.database.entity_tag_id('character',record.id)==o.selected.id
        assert o.database.characters[record.id].creator=='Retained typed fact'
        p._reload_modifier_roles();assert (o.selected.id in p._tag_alias_service.resolve(ALIAS).owner_ids)==with_alias,(message,o.context_trace)
        assert len(o.reviews)==int(with_alias)
        if with_alias:assert o.refreshes
        capture(d,theme+('-link-alias' if with_alias else '-link'),'01_linked_outcome')
    modal(o,act)

@pytest.mark.parametrize('mode',['cancel','unavailable','late-reading','link-refused'])
def test_saved_boundaries_survive_independent_alias_or_link_refusal(continuation,mode):
    o=continuation;p=o.p;record=existing(o)
    def act(d):
        if mode in ('cancel','late-reading'):review(o,accept=mode!='cancel',late=mode=='late-reading')
        if mode=='unavailable':
            # Preserve actual bridge and reload; simulate only unavailable alias
            # authority after its original link/saved callback has completed.
            original=p._inline_character_record_saved
            def saved(*args):original(*args);p._tag_alias_service=None;p._tag_alias_error='Synthetic unavailable alias authority'
            p._inline_character_record_saved=saved
        message=p._complete_character_creation_decision({'action':'link_existing','record_id':'missing-record' if mode=='link-refused' else record.id,'alias':ALIAS},o.selected,d)
        o.database.load();assert (o.database.entity_tag_id('character',record.id)==o.selected.id)==(mode!='link-refused')
        p._reload_modifier_roles();assert o.selected.id not in p._tag_alias_service.resolve(ALIAS).owner_ids
        assert bool(p._character_creation_link_failed)==(mode=='link-refused')
        assert 'saved' in message.casefold() or 'created' in message.casefold()
    modal(o,act)

@pytest.mark.parametrize('action',['tag_only','use_existing'])
def test_saved_tag_only_branches_dispatch_no_character_transaction(continuation,action):
    o=continuation;before=o.database._file_snapshot()
    def act(d):
        o.p._complete_character_creation_decision({'action':action},o.selected,d)
        assert o.database._file_snapshot()==before and not o.reviews and not o.refreshes
    modal(o,act)

@pytest.mark.parametrize('theme',['light','dark'])
def test_saved_tag_original_character_create_continuation(continuation,theme,guided_source_font):
    from qt_app.theme import apply_theme
    from qt_app.character_record_editor import CharacterRecordEditorDialog
    o=continuation;p=o.p;apply_theme(o.scope.app,theme)
    def act(d):
        def create():
            child=QApplication.activeModalWidget()
            try:
                assert isinstance(child,CharacterRecordEditorDialog) and child.create_button.isEnabled()
                capture(child,theme+'-create','00_original_create_record')
                child.create_button.click()
                assert child.saved,child.readiness_status.text()
            except BaseException:o.errors.append(traceback.format_exc(limit=4));QDialog.done(child,QDialog.Rejected)
        QTimer.singleShot(0,create)
        message=p._complete_character_creation_decision({'action':'create_record'},o.selected,d)
        assert not o.errors and 'created' in message.casefold(),message
        o.database.load();linked=[r for r in o.database.characters.values() if o.database.entity_tag_id('character',r.id)==o.selected.id]
        assert len(linked)==1 and not o.reviews
        capture(d,theme+'-create','01_created_record_outcome')
    modal(o,act)

def test_detached_setup_service_preserves_exact_designation(continuation):
    from core.character_tag_bridge import CharacterTagSetupRequest,setup_character_tag_record
    o=continuation;p=o.p
    request=CharacterTagSetupRequest(o.selected.id,o.live.path,o.live.path.read_bytes(),o.database.data_dir,p.categories.default_path,p.categories.user_path,tuple((path,sha256(path.read_bytes()).digest()) for path in (p.categories.default_path,p.categories.user_path)),rule_pair_admission=o.live.rule_pair_admission)
    result=setup_character_tag_record(request)
    assert result.changed and result.status!='review'
    o.database.load();assert any(o.database.entity_tag_id('character',r.id)==o.selected.id for r in o.database.characters.values())
    with pytest.raises(RuntimeError,match='Tag changed'):
        setup_character_tag_record(type(request)(request.tag_id,request.tag_path,b'stale',request.data_dir,request.category_default,request.category_user,request.category_fingerprints,rule_pair_admission=request.rule_pair_admission))
    assert o.live.path.read_bytes()==o.before

def test_tag_context_keeps_values_but_ignores_qobject_traversal_order(continuation):
    o=continuation;p=o.p
    def act(d):
        context=p._tag_learning_context()
        p.tag_notes.raise_();o.scope.app.processEvents()
        assert p._tag_learning_context()==context
        p.tag_notes.setPlainText('A deliberate new Tag draft')
        assert p._tag_learning_context()!=context
        assert not p._settle_tag_editor_action(expected_context=context)
        next(b for b in d.findChildren(QPushButton) if b.text()=='Discard Tag Draft' and b.isVisible()).click()
        assert not p._tag_save_pending
    modal(o,act)

def test_preferred_name_collision_cancel_preserves_saved_character_link(continuation,guided_source_font):
    o=continuation;p=o.p;record=existing(o);other=next(v for v in o.live.tags.values() if v.id!=o.selected.id)
    def act(d):
        def cancel():
            box=QApplication.activeModalWidget()
            try:
                assert box.windowTitle()=='Other Name already owned'
                capture(box,'light-collision','00_owned_identity_refusal')
                box.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel).click()
            except BaseException:o.errors.append(traceback.format_exc(limit=4));QDialog.done(box,QDialog.Rejected)
        QTimer.singleShot(0,cancel)
        message=p._complete_character_creation_decision({'action':'link_existing','record_id':record.id,'alias':other.display},o.selected,d)
        assert 'Character link was saved' in message and not p._character_creation_link_failed
        o.database.load();assert o.database.entity_tag_id('character',record.id)==o.selected.id
        p._reload_modifier_roles();assert p._tag_alias_service.resolve(other.display).owner_ids==(other.id,)
        assert not o.refreshes and not o.reviews
    modal(o,act)
