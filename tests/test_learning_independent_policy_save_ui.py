"""F10 independent Allowed Details and reviewed compatibility; generated stores."""
import ast,traceback,sys,dis,builtins,types
from pathlib import Path
from types import MethodType,SimpleNamespace as NS
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QScrollArea
from test_learning_tag_modifier_values_ui import slots,GROUP
from test_learning_tag_basic_controls_ui import basics,activate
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
pytestmark=pytest.mark.parametrize('slots',[{'base':False}],indirect=True)

@pytest.fixture
def policy(slots,monkeypatch):
    from core import DownstreamChangeClassification
    from core.allowed_dimension_policy import AllowedDimensionPolicyService,AllowedDimensionPolicyUpdate,AllowedDimensionValueScope,VALUE_SCOPE_ALL,VALUE_SCOPE_ONLY,VALUE_SCOPE_ALL_EXCEPT,VALUE_SCOPE_UNREVIEWED
    from core.modifier_composition import ModifierCompositionService
    from core.modifier_role_decisions import modifier_role_resolutions
    from core.relationship_workspace import RelationshipWorkspaceService
    from core.tag_semantic_relationships import TagSemanticRelationshipService
    from core.tag_alias_relationships import TagAliasRelationshipService
    from qt_app.knowledge_page import ModifierValueScopeDialog,_value_scope_with_exact
    from qt_app.workers import AsyncCallTask
    o=slots;p=o.p;auth=o.request.authorities;o.policy_tasks=[];o.events=[];o.emissions=[];o.qt_errors=[]
    monkeypatch.setattr(sys,'excepthook',lambda kind,value,tb:o.qt_errors.append(''.join(traceback.format_exception(kind,value,tb))))
    for path in (auth.relationship_default,auth.relationship_user):assert path.resolve().is_relative_to(o.live.path.parent.parent.resolve())
    ns=p._prepare_tag_save.__func__.__globals__;ns.update(locals());ns.update(Qt=Qt,QDialog=QDialog,DEFAULTS_DIR=auth.relationship_default.parent,RELATIONSHIPS_PATH=auth.relationship_user,SimpleNamespace=NS,KnowledgePage=type(p))
    owner=next(n for n in ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes()).body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    names=['_reload_modifier_roles','_reload_modifier_policies','_reload_modifier_compositions','_reload_tag_semantic_relationships','_reload_tag_aliases','_refresh_tag_reuse_policy','_refresh_modifier_family_choices','_set_tag_reuse_feedback','_save_reuse_policy','_tag_reuse_policy_changed','_review_tag_value_scopes','_apply_modifier_compatibility_request','_modifier_compatibility_saved','_modifier_compatibility_save_failed','_routine_change_saved','_discard_unsaved_tag_changes']
    for name in names:
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'original-f10-method','exec'),ns);setattr(p,name,MethodType(ns[name],p))
    def globals_used(code):
        yield from (i.argval for i in dis.get_instructions(code) if i.opname=='LOAD_GLOBAL')
        for value in code.co_consts:
            if isinstance(value,types.CodeType):yield from globals_used(value)
    missing={value for name in names for value in globals_used(ns[name].__code__) if value not in ns and not hasattr(builtins,value)}
    assert not missing,sorted(missing)
    p.state.events=NS(publish=lambda *a,**kw:o.events.append((a,kw)));p.data_changed=NS(emit=lambda:o.emissions.append(True));p._refresh_review_views=lambda:None
    p._last_modifier_policy_batch=None;p._modifier_policy_save_task=None
    p.pool=NS(start=lambda task:o.policy_tasks.append(task))
    monkeypatch.setattr(ns['QMessageBox'],'information',lambda *a:None,raising=False)
    monkeypatch.setattr(ns['QMessageBox'],'warning',lambda *a:None)
    p.tag_allowed_modifier_editor.changed.disconnect();p.tag_allowed_modifier_editor.changed.connect(lambda values:p._tag_reuse_policy_changed(values))
    p.tag_reuse_values.clicked.disconnect();p.tag_reuse_values.clicked.connect(lambda *_:p._review_tag_value_scopes())
    p._reload_modifier_roles();p._loading_tag_editor=True;p._refresh_tag_reuse_policy(o.selected);p._loading_tag_editor=False
    o.policy_trace=[];save=p._save_reuse_policy
    def observed_save(*args,**kwargs):
        result=save(*args,**kwargs);o.policy_trace.append((result,p.tag_reuse_feedback.text(),p._modifier_policy_service.effective_for_tag(o.selected.id).groups if p._modifier_policy_service is not None else None));return result
    p._save_reuse_policy=observed_save
    yield o
    assert not o.qt_errors,o.qt_errors

def button(d,label):return next(b for b in d.findChildren(QPushButton) if b.text()==label and b.isVisible())

def show_policy(o):
    p=o.p;bar=p.tag_editor_tabs.tabBar();i=next(i for i in range(bar.count()) if bar.tabText(i)=='Relationships');QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(i).center())
    bar=p.tag_relationship_tasks;i=next(i for i in range(bar.count()) if bar.tabText(i)=='Allowed Details');QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(i).center());o.scope.app.processEvents()
    d=p._active_tag_editor_dialog
    if d is not None:
        for scroll in d.findChildren(QScrollArea):
            if scroll.widget() is p.tag_editor_panel:scroll.ensureWidgetVisible(p.tag_reuse_values)

def allow_color(o):
    p=o.p;show_policy(o);editor=p.tag_allowed_modifier_editor
    o.policy_trace.append(('before',editor.values(),p._modifier_policy_service.effective_for_tag(o.selected.id).groups,p._modifier_policy_service.effective_for_tag(o.selected.id).source_kind))
    if GROUP not in editor.values():activate(o,editor.input,GROUP);editor.add_button.click();o.scope.app.processEvents()
    current=p._modifier_policy_service.effective_for_tag(o.selected.id)
    assert GROUP in current.groups,p.tag_save_status.text()
    return current

def modal(o,drive):
    p=o.p;errors=[]
    def run():
        d=p._active_tag_editor_dialog
        try:
            d.resize(1100,880);d.show();drive(d)
            button(d,'Close').click()
        except BaseException:errors.append(traceback.format_exc(limit=5));QDialog.done(d,QDialog.Rejected)
    QTimer.singleShot(0,run);p._open_tag_details(o.selected.id,o.source)
    assert not errors and not o.errors and not o.qt_errors,(errors,o.errors,o.qt_errors)
    assert not o.pool.tasks
    retained_source(o)

def discard_tag(o,d):
    p=o.p;p.tag_notes.setPlainText('Independent unsaved Tag notes');assert p._tag_save_pending
    button(d,'Discard Tag Draft').click();o.scope.app.processEvents();assert not p._tag_save_pending and p.tag_notes.toPlainText()==o.selected.notes

@pytest.mark.parametrize('theme',['light','dark'])
def test_original_allowed_family_save_is_independent_of_tag_discard(policy,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=policy;p=o.p;apply_theme(o.scope.app,theme)
    def drive(d):
        p.tag_notes.setPlainText('Retain notes while policy saves');assert p._tag_save_pending
        result=allow_color(o);assert result.source_kind=='explicit'
        assert p._tag_save_pending and p.tag_notes.toPlainText()=='Retain notes while policy saves'
        assert 'unsaved' in p.tag_save_status.text().casefold()
        assert 'Saved reusable modifier policy' in p.tag_reuse_feedback.text(),o.policy_trace
        discard_tag(o,d);assert GROUP in p._modifier_policy_service.effective_for_tag(o.selected.id).groups
        show_policy(o);capture(d,theme+'-family','00_saved_after_tag_discard')
        assert any(a[0]=='modifier_policy_changed' for a,kw in o.events)
    modal(o,drive)

@pytest.mark.parametrize('theme',['light','dark'])
def test_original_value_scope_review_persists_independent_exact_values(policy,theme,guided_source_font):
    from qt_app.theme import apply_theme
    from core.allowed_dimension_policy import VALUE_SCOPE_ONLY
    o=policy;p=o.p;apply_theme(o.scope.app,theme)
    def drive(d):
        allow_color(o);p.tag_notes.setPlainText('Keep scope-independent Tag notes')
        def review():
            child=o.scope.app.activeModalWidget()
            try:
                activate(o,child.mode,VALUE_SCOPE_ONLY)
                i=next(i for i in range(child.tabs.count()) if 'Tag' in child.tabs.tabText(i));child.tabs.setCurrentIndex(i)
                item=next(child.values.topLevelItem(i) for i in range(child.values.topLevelItemCount()) if str(child.values.topLevelItem(i).data(0,Qt.UserRole))=='blue_tag')
                item.setCheckState(0,Qt.Checked);capture(child,theme+'-values','00_exact_value_review');child.save_button.click()
            except BaseException:o.errors.append(traceback.format_exc(limit=5));QDialog.done(child,QDialog.Rejected)
        current=p._modifier_policy_service.effective_for_tag(o.selected.id)
        assert p.tag_reuse_values.isEnabled(),(p._loading_tag_editor,current.blocked_reason,p.tag_save_status.text(),o.policy_trace)
        QTimer.singleShot(0,review);p.tag_reuse_values.click();assert not o.errors,o.errors
        scope=p._modifier_policy_service.effective_for_tag(o.selected.id).scope_for(GROUP)
        assert scope.mode==VALUE_SCOPE_ONLY and scope.allows('blue_tag',(GROUP,)) and not scope.allows('red_tag',(GROUP,))
        assert p._tag_save_pending and p.tag_notes.toPlainText()=='Keep scope-independent Tag notes'
        discard_tag(o,d);show_policy(o);capture(d,theme+'-values','01_saved_scope_after_tag_discard')
    modal(o,drive)

@pytest.mark.parametrize('theme',['light','dark'])
def test_original_compatibility_batch_keeps_own_pending_marker(policy,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=policy;p=o.p;apply_theme(o.scope.app,theme)
    def drive(d):
        show_policy(o);p.tag_notes.setPlainText('Keep batch-independent Tag notes');before=o.request.authorities.relationship_user.read_bytes()
        assert p._apply_modifier_compatibility_request('blue_tag',GROUP,('parent_tag',),('parent_tag',o.selected.id))
        assert p._modifier_policy_save_task is o.policy_tasks[0] and not p.tag_editor_panel.isEnabled()
        assert o.request.authorities.relationship_user.read_bytes()==before
        capture(d,theme+'-batch','00_held_policy_batch')
        button(d,'Close').click();assert d.isVisible() and p._modifier_policy_save_task is o.policy_tasks[0]
        o.policy_tasks[0].run();o.scope.app.processEvents()
        assert p._modifier_policy_save_task is None and p.tag_editor_panel.isEnabled()
        assert p.tag_save_status.text().startswith('Saved ') and 'compatibility' in p.tag_save_status.text()
        assert any(a[0]=='modifier_policy_changed' for a,kw in o.events)
        scope=p._modifier_policy_service.effective_for_tag(o.selected.id).scope_for(GROUP);assert scope.allows('blue_tag',(GROUP,)) and not scope.allows('red_tag',(GROUP,))
        assert p._tag_save_pending and p.tag_notes.toPlainText()=='Keep batch-independent Tag notes'
        discard_tag(o,d);show_policy(o);capture(d,theme+'-batch','01_saved_batch_after_tag_discard')
    modal(o,drive)

@pytest.mark.parametrize('mode',['unavailable','stale-direct','stale-batch','reading'])
def test_policy_refusal_preserves_separate_tag_draft(policy,mode):
    o=policy;p=o.p
    def drive(d):
        show_policy(o);p.tag_notes.setPlainText('Retain refused-policy notes');before=o.request.authorities.relationship_user.read_bytes();reader=None
        if mode=='unavailable':p._modifier_policy_service=None;p._modifier_policy_error='Synthetic unavailable policy authority'
        if mode=='reading':reader=Reading(d)
        if mode=='stale-direct':p._loaded_modifier_policy_fingerprint='stale'
        if mode=='stale-batch':
            assert p._apply_modifier_compatibility_request('blue_tag',GROUP,('parent_tag',),('parent_tag',o.selected.id),expected_fingerprints={o.selected.id:'stale'})
            o.policy_tasks[0].run();o.scope.app.processEvents();assert p._modifier_policy_save_task is None
        else:assert not p._save_reuse_policy(o.selected,(GROUP,),'Unexpected saved message',operation='f10_refusal')
        assert o.request.authorities.relationship_user.read_bytes()==before
        assert p._tag_save_pending and p.tag_notes.toPlainText()=='Retain refused-policy notes'
        if reader is not None:reader.refuse=False;reader.close();o.scope.app.processEvents();assert o.request.authorities.relationship_user.read_bytes()==before
        discard_tag(o,d)
    modal(o,drive)
