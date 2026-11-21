"""Real parent shell with fake tabs/services/consent;no Knowledge transaction."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel,QWidget,QVBoxLayout,QDialog

from core.relationship_batch import RelationshipBatchPlan,RelationshipBatchRow,RelationshipBatchResult,RelationshipBatchUndo,RelationshipBatchCompletionError,RelationshipBatchService,SET_BROADER_TAG
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def workbench(qt_test_scope,monkeypatch):
    import qt_app.relationship_workbench as m
    actual_characters=m._CharactersTab;actual_batch=m._TagBatchTab
    cfg=NS(on_apply=None,on_undo=None,on_consent=None,on_refresh=None,calls=[],refreshes=[],dialogs=[],readers=[],warnings=[])
    monkeypatch.setattr(m.QMessageBox,'warning',lambda owner,title,text:cfg.warnings.append((title,text)))
    result=RelationshipBatchResult(SET_BROADER_TAG,('one',),Path('D:/Synthetic/apply-receipt.json'),RelationshipBatchUndo(SET_BROADER_TAG,{'nested':{'kept':True}}))
    undone=replace(result,manifest_path=Path('D:/Synthetic/undo-receipt.json'),undo=RelationshipBatchUndo(SET_BROADER_TAG,None))
    def apply(plan):
        cfg.calls.append(('apply',plan))
        return cfg.on_apply() if cfg.on_apply else result
    def undo(receipt):
        cfg.calls.append(('undo',receipt))
        return cfg.on_undo() if cfg.on_undo else undone
    service=NS(apply=apply,undo=undo)
    def forbidden(*a,**k):pytest.fail('Actual relationship service initialization/apply/Undo forbidden')
    monkeypatch.setattr(RelationshipBatchService,'apply',forbidden);monkeypatch.setattr(RelationshipBatchService,'undo',forbidden)
    monkeypatch.setattr(m,'FoundationKnowledge',lambda *a,**k:NS())
    monkeypatch.setattr(m,'RelationshipBatchService',lambda *a,**k:service)
    class Tab(QWidget):
        def __init__(self,owner):
            super().__init__(owner);self.owner=owner;layout=QVBoxLayout(self)
            layout.addWidget(QLabel('Synthetic relationship boundary fixture; no catalog or writer is loaded.'));layout.addStretch()
        def refresh_summaries(self):
            cfg.refreshes.append(self)
            if cfg.on_refresh:cfg.on_refresh(self)
        def focus_tag(self,*a):pass
    for name in ('_NamesMeaningTab','_ReusableDetailsTab','_CompatibilityTab','_CharactersTab','_MigrationTab'):monkeypatch.setattr(m,name,Tab)
    class Preview:
        def __init__(self,plan,parent):self.plan=plan;cfg.dialogs.append(self)
        def exec(self):return cfg.on_consent(self) if cfg.on_consent else QDialog.Accepted
    monkeypatch.setattr(m,'RelationshipBatchPreviewDialog',Preview)
    tags=NS(tags={});categories=NS(path_label=lambda value:'Synthetic');characters=NS()
    parent=QWidget();parent.tags=tags;parent.categories=categories;parent.characters=characters;parent.state=NS()
    d=m.RelationshipWorkspaceDialog(tags,categories,characters,parent);finished=[];d.finished.connect(finished.append)
    qt_test_scope.show(d,size=(1180,760))
    plan=RelationshipBatchPlan(SET_BROADER_TAG,'Synthetic broader Tag',
        (RelationshipBatchRow('one','Synthetic Tag','None','Synthetic Parent'),),{'nested':{'kept':True}})
    o=NS(d=d,plan=plan,result=result,undone=undone,cfg=cfg,service=service,parent=parent,finished=finished,scope=qt_test_scope,module=m,
         characters_actor=actual_characters,batch_actor=actual_batch)
    yield o
    for r in cfg.readers:r.refuse=False;r.close()
    QDialog.done(d,QDialog.Rejected);parent.close()


def read(o,marker='collectigenLearningLibraryOwner'):
    r=Reading(o.d,marker);o.cfg.readers.append(r);return r


def save(o):o.d.preview(o.plan);return o.d._workbench_returns[-1]


def assert_held_handoffs(o):
    count=len(o.cfg.warnings);tab=NS(workbench=o.d)
    o.characters_actor._review_characters(tab);o.characters_actor._open_record(tab);o.characters_actor._open_tag(tab);o.batch_actor.open_selected_tag(tab)
    o.d.review_migration()
    assert not o.d.review_character_links and not o.d.review_tag_id and len(o.cfg.warnings)==count


def test_actual_apply_receipt_precedes_widgets_and_keeps_original_undo_input(workbench,monkeypatch):
    o=workbench;original=o.d.undo_button.setEnabled
    def enabled(value):
        row=o.d._workbench_returns[-1]
        assert row['raw_return'] is o.result and row['snapshot']==o.result
        assert o.d.last_result is o.result and o.d.changed
        original(value)
    monkeypatch.setattr(o.d.undo_button,'setEnabled',enabled);row=save(o)
    monkeypatch.setattr(o.d.undo_button,'setEnabled',original)
    assert row['presented'] and o.d.undo_button.isEnabled()
    o.d.undo_last_batch();undo=o.d._workbench_returns[-1]
    assert o.cfg.calls==[('apply',o.plan),('undo',o.result)] and undo['raw_return'] is o.undone
    assert o.d.last_result is None and o.d.changed and not o.d.undo_button.isEnabled()
    o.d.undo_last_batch();assert len(o.cfg.calls)==2


def test_snapshot_isolated_from_later_raw_payload_changes(workbench):
    o=workbench;row=save(o);o.result.undo.payload['nested']['kept']=False
    assert row['snapshot'].undo.payload['nested']['kept'] and row['raw_return'] is o.result
    o.d.undo_last_batch();assert len(o.cfg.calls)==1 and o.d._workbench_write_hold


@pytest.mark.parametrize('action',['apply','undo'])
def test_error_carried_actual_receipt_is_kept_before_uncertain_publication(workbench,action):
    o=workbench
    if action=='undo':save(o)
    value=o.result if action=='apply' else o.undone
    error=RelationshipBatchCompletionError(action,value,RuntimeError('Synthetic producer reload failure'))
    def fail():raise error
    setattr(o.cfg,'on_'+action,fail)
    o.d.preview(o.plan) if action=='apply' else o.d.undo_last_batch()
    row=o.d._workbench_returns[-1]
    assert row['error'] is error and row['raw_return'] is value and row['snapshot']==value
    assert o.d.changed and o.d.last_result is (o.result if action=='apply' else None)
    assert o.d._workbench_write_hold and not o.d.undo_button.isEnabled()
    assert o.cfg.warnings[-1][0]=='Original batch result needs review'
    count=len(o.cfg.calls);o.d.preview(o.plan);o.d.undo_last_batch();assert len(o.cfg.calls)==count


@pytest.mark.parametrize('action',['apply','undo'])
def test_unknown_writer_failure_does_not_invent_result_or_erase_prior(workbench,action):
    o=workbench
    if action=='undo':save(o)
    prior=o.d.last_result;changed=o.d.changed;error=RuntimeError('Synthetic unreturned saved-state uncertainty')
    def fail():raise error
    setattr(o.cfg,'on_'+action,fail)
    o.d.preview(o.plan) if action=='apply' else o.d.undo_last_batch()
    row=o.d._workbench_returns[-1]
    assert row['error'] is error and row['unconfirmed'] and 'raw_return' not in row
    assert o.d.last_result is prior and o.d.changed==changed and o.d._workbench_write_hold
    assert 'not be confirmed' in o.d.status.text()
    assert 'Synthetic unreturned saved-state uncertainty' in o.d.status.text()
    assert o.cfg.warnings[-1][0]==('Batch completion not confirmed' if action=='apply' else 'Undo completion not confirmed')
    assert 'Review the current saved state before retrying.' in o.cfg.warnings[-1][1]
    assert_held_handoffs(o)


def test_no_changed_rows_cannot_dispatch_even_with_untrusted_accepted_dialog(workbench):
    o=workbench;plan=replace(o.plan,rows=(replace(o.plan.rows[0],outcome='unchanged'),))
    o.d.preview(plan)
    assert not o.cfg.calls and len(o.cfg.dialogs)==1 and not o.d._workbench_returns and not o.d.changed


def test_copy_failure_keeps_actual_raw_receipt_without_checked_adoption(workbench):
    o=workbench
    class Uncopyable:
        def __deepcopy__(self,memo):raise RuntimeError('Synthetic receipt copy failure')
    value=replace(o.result,undo=RelationshipBatchUndo(SET_BROADER_TAG,Uncopyable()))
    o.cfg.on_apply=lambda:value;o.d.preview(o.plan);row=o.d._workbench_returns[-1]
    assert row['raw_return'] is value and 'snapshot' not in row and row['receipt_error']=='Synthetic receipt copy failure'
    assert o.d._workbench_write_hold and o.d.last_result is value and o.d.changed
    assert row['shape_checked'] and row['receipt_fields']==(value.operation,value.tag_ids,value.manifest_path)


@pytest.mark.parametrize('kind',['untyped','operation','ids','duplicate','manifest','undo','carried-action'])
def test_invalid_or_foreign_return_is_retained_without_saved_adoption(workbench,kind):
    o=workbench
    value={'untyped':True} if kind=='untyped' else replace(o.result,**{
        'operation':{'operation':'foreign'},'ids':{'tag_ids':('foreign',)},'duplicate':{'tag_ids':('one','one')},
        'manifest':{'manifest_path':'not-a-Path'},'undo':{'undo':NS()},'carried-action':{},
    }.get(kind,{}))
    def returned():
        if kind=='carried-action':raise RelationshipBatchCompletionError('undo',value,RuntimeError('Synthetic wrong action'))
        return value
    o.cfg.on_apply=returned;o.d.preview(o.plan);row=o.d._workbench_returns[-1]
    assert (row['carried_return'] if kind=='carried-action' else row['raw_return']) is value
    assert 'snapshot' not in row and not o.d.changed and o.d.last_result is None and o.d._workbench_write_hold


@pytest.mark.parametrize('action',['apply','undo'])
@pytest.mark.parametrize('boundary',['status','first-refresh','second-refresh'])
def test_known_return_survives_following_display_failure_without_repeating_writer(workbench,monkeypatch,action,boundary):
    o=workbench
    if action=='undo':save(o)
    before=len(o.cfg.calls);original=o.d.status.setText
    def fail(*a):raise RuntimeError('Synthetic following display failure')
    if boundary=='status':monkeypatch.setattr(o.d.status,'setText',fail)
    else:
        target=o.d.names_tab if boundary=='first-refresh' else o.d.reusable_tab
        o.cfg.on_refresh=lambda tab:fail() if tab is target else None
    o.d.preview(o.plan) if action=='apply' else o.d.undo_last_batch()
    row=o.d._workbench_returns[-1]
    assert row['raw_return'] is (o.result if action=='apply' else o.undone) and row['snapshot']
    assert row['presentation_error']=='Synthetic following display failure' and o.d.changed
    assert o.d.last_result is (o.result if action=='apply' else None) and len(o.cfg.calls)==before+1
    o.d.preview(o.plan);assert len(o.cfg.calls)==before+1
    assert_held_handoffs(o)
    monkeypatch.setattr(o.d.status,'setText',original);o.cfg.on_refresh=None
    if action=='apply':
        o.d.undo_last_batch();assert len(o.cfg.calls)==before+2 and o.cfg.calls[-1][1] is o.result
        assert o.d.last_result is None and not o.d._workbench_apply_hold
    else:o.d.undo_last_batch();assert len(o.cfg.calls)==before+1


@pytest.mark.parametrize('change',['source','result','callback','missing-callback'])
def test_original_receipt_cannot_be_adopted_by_changed_owner(workbench,change):
    o=workbench;foreign=object()
    def mutate():
        if change=='source':o.d.knowledge=foreign
        elif change=='result':o.d.last_result=foreign
        elif change=='missing-callback':del o.service.undo
        else:o.service.undo=lambda *a:pytest.fail('Foreign Undo')
        return o.result
    o.cfg.on_apply=mutate;o.d.preview(o.plan);row=o.d._workbench_returns[-1]
    assert row['raw_return'] is o.result and row['snapshot']==o.result and row['adoption_held']
    assert not o.d.changed and o.d.last_result is (foreign if change=='result' else None)
    count=len(o.cfg.calls);o.d.preview(o.plan);assert len(o.cfg.calls)==count
    o.d.reject();assert not o.finished


@pytest.mark.parametrize('change',['source','new-reader'])
def test_display_change_stops_next_refresh_and_preserves_original_receipt(workbench,change):
    o=workbench
    def update(tab):
        if change=='source':o.parent.tags=NS()
        else:read(o)
    o.cfg.on_refresh=update;row=save(o)
    assert row['raw_return'] is o.result and row['presentation_held'] and len(o.cfg.refreshes)==1
    assert o.d.last_result is o.result and o.d.changed
    if change=='source':o.d.reject();assert not o.finished and o.d._workbench_write_hold
    else:
        o.cfg.on_refresh=None;r=o.cfg.readers[-1];r.refuse=False;r.close()
        assert len(o.cfg.calls)==1;o.d.undo_last_batch();assert o.cfg.calls[-1]==('undo',o.result)


@pytest.mark.parametrize('action',['apply','undo'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_refusal_precedes_modal_or_write_and_never_replays(workbench,action,marker):
    o=workbench
    if action=='undo':save(o)
    count=len(o.cfg.calls);dialogs=len(o.cfg.dialogs);r=read(o,marker)
    o.d.preview(o.plan) if action=='apply' else o.d.undo_last_batch()
    assert len(o.cfg.calls)==count and len(o.cfg.dialogs)==dialogs and r.isVisible()
    r.refuse=False;r.close();assert len(o.cfg.calls)==count
    o.d.preview(o.plan) if action=='apply' else o.d.undo_last_batch()
    assert len(o.cfg.calls)==count+1


@pytest.mark.parametrize('change',['source','plan','new-reader','new-hidden-reader'])
def test_consent_return_rechecks_original_plan_and_reading(workbench,change):
    o=workbench
    def consent(dialog):
        if change=='source':o.d.knowledge=NS()
        elif change=='plan':o.plan.payload['nested']['kept']=False
        else:
            r=read(o)
            if change=='new-hidden-reader':r.refuse=False;r.close()
        return QDialog.Accepted
    o.cfg.on_consent=consent;o.d.preview(o.plan)
    if change=='new-hidden-reader':assert len(o.cfg.calls)==1
    else:assert not o.cfg.calls


def test_busy_close_apply_undo_and_handoffs_cannot_reenter(workbench):
    o=workbench
    def reenter():
        o.d.accept();o.d.reject();o.d.done(72);o.d.close();o.d.preview(o.plan);o.d.undo_last_batch();o.d.review_migration()
        # Real direct-consumer methods refuse before touching staged handoff fields.
        tab=NS(workbench=o.d)
        o.characters_actor._review_characters(tab);o.characters_actor._open_record(tab);o.characters_actor._open_tag(tab);o.batch_actor.open_selected_tag(tab)
        return o.result
    o.cfg.on_apply=reenter;save(o)
    assert len(o.cfg.calls)==1 and not o.finished and not o.d.review_character_links and not o.d.review_tag_id
    assert o.d._workbench_returns[-1]['raw_return'] is o.result
    o.d.reject();assert o.finished==[0]


def test_new_reading_after_actual_return_holds_display_without_losing_saved_metadata(workbench):
    o=workbench;o.cfg.on_apply=lambda:read(o) and o.result;save(o)
    row=o.d._workbench_returns[-1]
    assert row['presentation_held'] and row['raw_return'] is o.result and o.d.changed and o.d.last_result is o.result
    assert not o.cfg.refreshes and o.d.undo_button.isEnabled()
    r=o.cfg.readers[-1];r.refuse=False;r.close();assert len(o.cfg.calls)==1
    o.d.undo_last_batch();assert o.cfg.calls[-1]==('undo',o.result)


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_known_apply_display_error_and_original_undo(workbench,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=workbench;apply_theme(o.scope.app,theme);group=theme+'-workbench-custody'
    save(o);o.scope.settle();capture(o.d,group,'01_known_save')
    o.cfg.on_refresh=lambda *_:(_ for _ in ()).throw(RuntimeError('Synthetic receipt display failure'))
    o.d.undo_last_batch();o.scope.settle();capture(o.d,group,'02_known_undo_display_error')
    assert o.d.last_result is None and o.d._workbench_returns[-1]['raw_return'] is o.undone
    assert 'will not be undone again' in o.d.status.text()
