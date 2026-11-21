"""Workbench return custody with real tab controls and synthetic rows;no writes."""
from types import SimpleNamespace as NS
import pytest
from PySide6.QtCore import Qt, QItemSelectionModel
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QLineEdit
from qt_app.relationship_workbench import _CharactersTab, _TagBatchTab, IncrementalResultRow
from test_learning_relationship_workbench_custody_ui import workbench, read, save

ROUTES=['accept','reject','done','close','escape','button']
def finish(o,route):
    if route=='accept':o.d.accept()
    elif route=='reject':o.d.reject()
    elif route=='done':o.d.done(73)
    elif route=='close':o.d.close()
    elif route=='escape':QTest.keyClick(o.d,Qt.Key_Escape)
    else:QTest.mouseClick(o.d.close_button,Qt.LeftButton)

def fields(o):
    return (o.d.review_tag_id,o.d.review_character_links,o.d.review_character_kind,o.d.review_character_id)

def tab(o,kind):
    if kind=='tag':
        t=_TagBatchTab(o.d,title='Synthetic Tag handoff',description='Synthetic rows only',parent=o.d)
        t.model.set_rows((IncrementalResultRow('tag-one',('Synthetic Tag','Synthetic category')),))
        call=t.open_selected_tag
    else:
        t=_CharactersTab(o.d);t.setParent(o.d)
        t.set_rows((IncrementalResultRow('relationship-one',('Synthetic relationship','Source','Active')),))
        o.d.relationship_by_id={'relationship-one':NS(endpoints=(NS(kind='character',id='character-one'),NS(kind='tag',id='tag-one')))}
        call={'links':t._review_characters,'record':t._open_record,'related':t._open_tag}[kind]
    t.view.selectionModel().select(t.model.index(0,0),QItemSelectionModel.ClearAndSelect|QItemSelectionModel.Rows)
    return t,call

@pytest.mark.parametrize('route',ROUTES)
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_idle_results_settle_reading_and_never_replay(workbench,route,marker):
    o=workbench;r=read(o,marker);before=fields(o);finish(o,route)
    assert not o.finished and fields(o)==before and o.d.isVisible()
    r.refuse=False;r.close();assert not o.finished
    finish(o,route)
    assert o.finished==[73 if route=='done' else 1 if route in ['accept','button'] else 0]
    assert not o.cfg.calls and fields(o)==before

@pytest.mark.parametrize('kind',['tag','links','record','related'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_handoff_flags_follow_reading_and_explicit_fresh_action(workbench,kind,marker):
    o=workbench;t,call=tab(o,kind);r=read(o,marker);call()
    assert not o.finished and fields(o)==('',False,'','') and not o.d._workbench_return_attempts
    r.refuse=False;r.close();assert not o.finished and fields(o)==('',False,'','')
    call();assert o.finished==[1] and not o.cfg.calls
    expected=('tag-one',False,'','') if kind in ['tag','related'] else ('',True,'','') if kind=='links' else ('',False,'character','character-one')
    assert fields(o)==expected and o.d._workbench_return_attempts[-1]['finished']

@pytest.mark.parametrize('change',['selection','relationship','source','new-hidden','new-visible','draft','reentry'])
def test_reading_changes_abandon_handoff_before_flags(workbench,monkeypatch,change):
    o=workbench;t,call=tab(o,'record');draft=QLineEdit('Original',o.d)
    import qt_app.learning_help_search as h
    original=h.close_learning_libraries
    def close(owner):
        result=original(owner)
        if change=='selection':t.view.clearSelection()
        elif change=='relationship':o.d.relationship_by_id['relationship-one'].endpoints[0].id='changed'
        elif change=='source':o.parent.state=object()
        elif change.startswith('new-'):
            r=read(o)
            if change=='new-hidden':r.hide()
        elif change=='draft':draft.setText('Changed during reading')
        else:call();o.d.accept()
        return result
    monkeypatch.setattr(h,'close_learning_libraries',close);call()
    if change=='reentry':
        assert o.finished==[1] and fields(o)==('',False,'character','character-one')
    else:
        assert not o.finished and fields(o)==('',False,'','') and not o.d._workbench_return_attempts
    assert not o.cfg.calls

@pytest.mark.parametrize('failure',['raise','silent'])
def test_failed_native_handoff_keeps_attempt_restores_only_owned_flags_and_holds(workbench,monkeypatch,failure):
    o=workbench;t,call=tab(o,'record');native=QDialog.done
    def broken(owner,result):
        if failure=='raise':raise RuntimeError('Synthetic return failure')
    with monkeypatch.context() as patch:
        patch.setattr(QDialog,'done',broken);call()
    assert not o.finished and fields(o)==('',False,'','') and o.d._workbench_return_hold
    attempt=o.d._workbench_return_attempts[-1]
    assert attempt['flags']=={'review_character_kind':'character','review_character_id':'character-one'} and attempt['error']
    call();o.d.accept();assert not o.finished and len(o.d._workbench_return_attempts)==1 and not o.cfg.calls


def test_clean_source_drift_can_cancel_but_cannot_handoff(workbench):
    o=workbench;t,call=tab(o,'tag');o.parent.state=object();call()
    assert not o.finished and not o.d.review_tag_id
    o.d.reject();assert o.finished==[0] and not o.cfg.calls


def test_saved_result_foreign_source_keeps_owner_and_evidence(workbench):
    o=workbench;row=save(o);o.parent.state=object();o.d.reject()
    assert not o.finished and o.d.last_result is o.result and row['raw_return'] is o.result


def test_note_child_choices_are_not_parent_return_drafts(workbench):
    o=workbench;r=read(o);r.refuse=False;field=QLineEdit('Independent Note',r)
    field.setText('Saved independent Note');o.d.accept()
    assert o.finished==[1] and not r.isVisible() and not o.cfg.calls


def audit_sources(o,monkeypatch):
    cfg=NS(legacy=0,entries=0,assessment=0,inventory=0,reloads=0,execs=0,published=[],on_entries=None,on_assess=None,on_exec=None,on_reload=None,on_publish=None,changed=False,visible=False)
    relation=NS(id='relationship-one',label='Synthetic relationship',kind='entity_tag',disabled=False,endpoints=(NS(kind='tag',id='tag-one',label='Synthetic Tag'),))
    entry=NS(relationship=relation,migration_state='migration_required',authority_layer='synthetic')
    def legacy():cfg.legacy+=1;return 'synthetic legacy'
    def entries(value):
        cfg.entries+=1
        return cfg.on_entries() if cfg.on_entries else (entry,)
    def assess(value):
        cfg.assessment+=1
        return cfg.on_assess() if cfg.on_assess else 'synthetic assessment'
    workspace=NS(workspace_entries=entries,assess_legacy_migration=assess)
    o.service.workspace=workspace;o.d._legacy_registry=legacy
    def reload():
        cfg.reloads+=1
        if cfg.on_reload:cfg.on_reload()
    o.service._reload_services=reload
    for name in ['characters_tab','migration_tab']:
        target=getattr(o.d,name);target._rows=()
        def publish(rows,target=target):
            target._rows=tuple(rows);cfg.published.append((target,tuple(rows)))
            if cfg.on_publish:cfg.on_publish(target)
        target.set_rows=publish
    class Decisions:
        def __init__(self,*a,**k):assert k['workspace'] is workspace
        def inventory(self):cfg.inventory+=1;return 'synthetic inventory'
    class Report(QDialog):
        def __init__(self,*a,**k):super().__init__(o.d);self.changed=cfg.changed;cfg.report=self
        def exec(self):
            cfg.execs+=1
            if cfg.visible:self.show()
            return cfg.on_exec(self) if cfg.on_exec else QDialog.Rejected
    monkeypatch.setattr(o.module,'ModifierRoleDecisionService',Decisions)
    monkeypatch.setattr(o.module,'RelationshipMigrationReportDialog',Report)
    return cfg

@pytest.mark.parametrize('route',['audit','migration'])
def test_reading_refusal_precedes_audit_migration_or_inventory(workbench,monkeypatch,route):
    o=workbench;c=audit_sources(o,monkeypatch);r=read(o)
    call=o.d._load_audits if route=='audit' else o.d.review_migration;call()
    assert c.legacy==c.entries==c.assessment==c.inventory==c.execs==0
    r.refuse=False;r.close();assert c.legacy==0
    call();assert c.legacy==1 and (c.entries==1 if route=='audit' else c.execs==1)
    assert not o.cfg.calls


def test_audit_qualifies_original_rows_before_publication(workbench,monkeypatch):
    o=workbench;c=audit_sources(o,monkeypatch);o.d._load_audits()
    row=o.d._workbench_audit_reads[-1]
    assert row['presented'] and c.entries==1 and len(c.published)==2 and o.d._audit_loaded
    assert row['entries'][0].relationship is o.d.relationship_by_id['relationship-one']
    assert not o.cfg.calls and not o.d.changed

@pytest.mark.parametrize('change',['source','workspace','reader'])
def test_audit_source_change_keeps_raw_read_without_publication(workbench,monkeypatch,change):
    o=workbench;c=audit_sources(o,monkeypatch)
    def changed():
        if change=='source':o.parent.state=object()
        elif change=='workspace':o.service.workspace=object()
        else:read(o).hide()
        return ()
    c.on_entries=changed;o.d._load_audits();row=o.d._workbench_audit_reads[-1]
    assert row['raw_return']==() and row['held'] and not c.published and not o.d._audit_loaded
    assert not o.cfg.calls


def test_audit_publication_failure_retains_rows_and_blocks_following_handoff(workbench,monkeypatch):
    o=workbench;c=audit_sources(o,monkeypatch)
    def fail(target):raise RuntimeError('Synthetic audit display failure')
    c.on_publish=fail;o.d._load_audits();row=o.d._workbench_audit_reads[-1]
    assert len(c.published)==1 and row['rows'] and row['error']=='Synthetic audit display failure'
    assert not o.d._audit_loaded and o.d._workbench_audit_hold
    t,call=tab(o,'tag');call();assert not o.finished and not o.cfg.calls

@pytest.mark.parametrize('changed',[False,True])
@pytest.mark.parametrize('result',[QDialog.Accepted,QDialog.Rejected])
def test_migration_changed_is_retained_as_child_report_before_reload(workbench,monkeypatch,changed,result):
    o=workbench;c=audit_sources(o,monkeypatch);c.changed=changed;c.on_exec=lambda report:result
    def reload():
        row=o.d._workbench_migration_returns[-1]
        assert row['raw_return']==result and row['reported_changed'] is True and o.d.changed
        assert o.d.last_result is None and not o.d._workbench_returns
    c.on_reload=reload;o.d.review_migration();row=o.d._workbench_migration_returns[-1]
    assert row['reported_changed'] is changed and c.execs==1 and c.reloads==int(changed)
    assert o.d.changed is changed and not o.cfg.calls
    assert row.get('reported_change_retained',False) is changed

@pytest.mark.parametrize('changed',[False,True,'not a bool'])
def test_migration_exec_error_never_claims_no_write_or_replays(workbench,monkeypatch,changed):
    o=workbench;c=audit_sources(o,monkeypatch);c.changed=changed
    error=RuntimeError('Synthetic migration return failure')
    def fail(report):raise error
    c.on_exec=fail;o.d.review_migration();row=o.d._workbench_migration_returns[-1]
    assert row['error'] is error and row['reported_changed']==changed and row['unconfirmed']
    assert o.d.changed is (changed is True) and not c.reloads and o.d._workbench_migration_hold
    o.d.review_migration();o.d.accept();o.d.preview(o.plan)
    assert c.execs==1 and not o.finished and not o.cfg.calls


def test_migration_reload_error_preserves_known_child_report(workbench,monkeypatch):
    o=workbench;c=audit_sources(o,monkeypatch);c.changed=True
    def fail():raise RuntimeError('Synthetic reload failure')
    c.on_reload=fail;o.d.review_migration();row=o.d._workbench_migration_returns[-1]
    assert o.d.changed and row['reported_change_retained'] and row['publication_error']=='Synthetic reload failure'
    assert o.d._workbench_write_hold and c.reloads==1 and not c.entries and not o.cfg.calls

@pytest.mark.parametrize('change',['source','reader'])
def test_migration_foreign_return_not_adopted_and_owner_stays_open(workbench,monkeypatch,change):
    o=workbench;c=audit_sources(o,monkeypatch);c.changed=True
    def changed(report):
        if change=='source':o.parent.state=object()
        else:read(o).hide()
        return QDialog.Accepted
    c.on_exec=changed;o.d.review_migration();row=o.d._workbench_migration_returns[-1]
    assert row['reported_changed'] is True and row['adoption_held'] and o.d.changed is (change=='reader') and not c.reloads
    o.d.reject();assert not o.finished and not o.cfg.calls


def test_visible_migration_child_return_is_not_a_finished_dialog(workbench,monkeypatch):
    o=workbench;c=audit_sources(o,monkeypatch);c.visible=True;o.d.review_migration()
    row=o.d._workbench_migration_returns[-1];assert row['unconfirmed'] and c.report.isVisible()
    o.d.reject();assert not o.finished and not o.cfg.calls
    c.report.close()


def test_audit_hold_clears_only_after_explicit_successful_audit(workbench,monkeypatch):
    o=workbench;c=audit_sources(o,monkeypatch)
    def fail(target):raise RuntimeError('Synthetic first publication failure')
    c.on_publish=fail;o.d._load_audits();assert o.d._workbench_audit_hold
    assert not o.d._workbench_apply_hold
    c.on_publish=None;o.d._load_audits()
    assert c.entries==2 and not o.d._workbench_audit_hold and o.d._audit_loaded and not o.cfg.calls


def test_failed_return_preserves_observer_changed_flags(workbench,monkeypatch):
    o=workbench;t,call=tab(o,'record')
    def broken(owner,result):
        owner.review_character_id='Observer-owned change'
        raise RuntimeError('Synthetic observer failure')
    with monkeypatch.context() as patch:
        patch.setattr(QDialog,'done',broken);call()
    assert o.d.review_character_kind=='' and o.d.review_character_id=='Observer-owned change'
    assert o.d._workbench_return_hold and not o.finished and not o.cfg.calls


def test_migration_reported_change_source_drift_holds_parent_return(workbench,monkeypatch):
    o=workbench;c=audit_sources(o,monkeypatch);c.changed=True;o.d.review_migration()
    assert o.d.changed and not o.d._workbench_migration_hold
    o.parent.state=object();o.d.reject()
    assert not o.finished and o.d.changed and not o.cfg.calls


from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font

@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_return_refusal_and_migration_report_hold(workbench,monkeypatch,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=workbench;apply_theme(o.scope.app,theme);t,call=tab(o,'record')
    o.d.tabs.insertTab(0,t,'Synthetic Character handoff');o.d.tabs.setCurrentIndex(0)
    r=read(o);call();o.scope.settle();capture(o.d,theme+'-workbench-returns','01_handoff_reading_hold')
    assert not o.finished and fields(o)==('',False,'','') and o.d.width()<=1920
    r.refuse=False;r.close();c=audit_sources(o,monkeypatch);c.changed=True
    def fail(report):raise RuntimeError('Synthetic child completion failure')
    c.on_exec=fail;o.d.review_migration();o.scope.settle()
    capture(o.d,theme+'-workbench-returns','02_migration_report_hold')
    assert o.d.changed and o.d._workbench_migration_hold and not o.finished and o.d.width()<=1920


def test_migration_child_construction_drift_retains_unexecuted_child(workbench,monkeypatch):
    o=workbench;c=audit_sources(o,monkeypatch);original=o.module.RelationshipMigrationReportDialog
    def factory(*a,**k):
        report=original(*a,**k);o.parent.state=object();return report
    monkeypatch.setattr(o.module,'RelationshipMigrationReportDialog',factory);o.d.review_migration()
    row=o.d._workbench_migration_returns[-1]
    assert row['report'] is c.report and row['construction_held'] and c.execs==0
    assert o.d._workbench_migration_hold and not o.d.changed and not o.cfg.calls
    o.d.accept();assert not o.finished


def test_migration_reported_change_cannot_hide_changed_original_undo_input(workbench,monkeypatch):
    o=workbench;c=audit_sources(o,monkeypatch);c.changed=True
    def changed(report):o.d.last_result=o.result;return QDialog.Accepted
    c.on_exec=changed;o.d.review_migration();row=o.d._workbench_migration_returns[-1]
    assert o.d.changed and row['reported_change_retained'] and row['adoption_held']
    assert o.d.last_result is o.result and not c.reloads and not o.cfg.calls
    o.d.reject();assert not o.finished


def test_migration_callback_disappearing_at_return_holds_evidence(workbench,monkeypatch):
    o=workbench;c=audit_sources(o,monkeypatch);c.changed=True;original=o.service.apply
    def changed(report):del o.service.apply;return QDialog.Accepted
    c.on_exec=changed;o.d.review_migration();row=o.d._workbench_migration_returns[-1]
    assert row['reported_changed'] is True and row['adoption_held'] and o.d._workbench_migration_hold
    o.service.apply=original;o.d.reject()
    assert not o.finished and not c.reloads and not o.cfg.calls
