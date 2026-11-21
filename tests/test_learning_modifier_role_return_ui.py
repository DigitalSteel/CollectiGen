"""Real migration report with synthetic candidate and fake consent/writer."""
from pathlib import Path
from types import SimpleNamespace as NS
from dataclasses import replace
import pytest
from PySide6.QtWidgets import QDialog,QWidget
from core.modifier_role_decisions import ModifierRoleDecisionService,ModifierRoleDecisionPreview,ModifierRoleDecisionResult,ModifierRoleDecisionCompletionError,KEEP_ORDINARY
from core.relationship_workspace import RelationshipWorkspaceService
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font

@pytest.fixture
def report(qt_test_scope,monkeypatch):
    import qt_app.relationship_workspace as m
    def forbidden(*a,**k):pytest.fail('Actual modifier/relationship writer forbidden')
    monkeypatch.setattr(ModifierRoleDecisionService,'apply',forbidden);monkeypatch.setattr(RelationshipWorkspaceService,'save_override',forbidden)
    cfg=NS(calls=[],on_apply=None,on_inventory=None,on_consent=None,dialogs=[],readers=[],warnings=[])
    monkeypatch.setattr(m.QMessageBox,'warning',lambda owner,title,text:cfg.warnings.append((title,text)))
    candidate=NS(**{k:'' for k in ['category_id','category_label','current_family_id','current_family_label','decision_family_id','decision_family_label','decision_layer','decision_relationship_id','decision_reviewed_at','decision_source','effective_family_label','reviewed_decision']},tag_id='one',display='Synthetic ordinary Tag',fingerprint='fp',legacy_groups=(),matches=(),suggested_family_labels=(),ambiguity_reasons=(),status='review_required',requires_review=True)
    inventory=NS(counts_by_group=(),candidates=(candidate,),category_backed_count=0,matched_legacy_values=1,review_required_count=1,reviewed_modifier_count=0,reviewed_ordinary_count=0,total_legacy_values=1,unmatched_legacy_values=0)
    assessment=NS(additions=(),already_represented=0,counts_by_kind=(),issues=(),legacy_total=0)
    preview=ModifierRoleDecisionPreview('one',KEEP_ORDINARY,'','fp','expected',NS(id='role.one'),'Before','After',())
    result=ModifierRoleDecisionResult('role.one',KEEP_ORDINARY,'',Path('D:/Synthetic/modifier-write.json'))
    def apply(value):cfg.calls.append(value);return cfg.on_apply() if cfg.on_apply else result
    def read_inventory():return cfg.on_inventory() if cfg.on_inventory else inventory
    service=NS(family_choices=lambda:(),preview=lambda *a,**k:preview,apply=apply,inventory=read_inventory)
    class Consent:
        def __init__(self,*a,**k):cfg.dialogs.append(self)
        def exec(self):return cfg.on_consent() if cfg.on_consent else QDialog.Accepted
        def requested_action(self):return KEEP_ORDINARY
        def requested_family_id(self):return ''
    monkeypatch.setattr(m,'ModifierRoleDecisionDialog',Consent)
    parent=QWidget();parent.knowledge=NS();parent.batch=NS()
    d=m.RelationshipMigrationReportDialog(assessment,inventory,parent,decision_service=service)
    qt_test_scope.show(d,size=(1180,760));d.results.setCurrentIndex(d.model.index(0,0));finished=[];d.finished.connect(finished.append)
    o=NS(d=d,cfg=cfg,result=result,preview=preview,service=service,parent=parent,scope=qt_test_scope,finished=finished)
    yield o
    for r in cfg.readers:r.refuse=False;r.close()
    QDialog.done(d,QDialog.Rejected);parent.close()


def reader(o):
    r=Reading(o.d,'collectigenLearningLibraryOwner');o.cfg.readers.append(r);return r


def test_exact_return_and_changed_precede_inventory(report):
    o=report
    def inventory():
        row=o.d._modifier_returns[-1];assert row['raw_return'] is o.result and row['result_fields'][-1] is o.result.manifest_path and o.d.changed
        return o.d.modifier_inventory
    o.cfg.on_inventory=inventory;o.d._review_selected()
    assert o.cfg.calls==[o.preview] and o.d._modifier_returns[-1]['presented']

@pytest.mark.parametrize('stage',['inventory','summary','refresh','status'])
def test_following_failure_retains_verified_return_without_retry_or_unchanged_claim(report,monkeypatch,stage):
    o=report
    def fail(*a):raise RuntimeError('Synthetic '+stage+' failure')
    if stage=='inventory':o.cfg.on_inventory=fail
    else:monkeypatch.setattr(o.d if stage!='status' else o.d.decision_status,{'summary':'_update_summary','refresh':'_refresh','status':'setText'}[stage],fail)
    o.d._review_selected();row=o.d._modifier_returns[-1]
    assert row['raw_return'] is o.result and o.d.changed and o.d._modifier_write_hold
    assert row['presentation_error']=='Synthetic '+stage+' failure'
    assert not o.d.review_selected.isEnabled()
    assert all('unchanged' not in text.lower() for _,text in o.cfg.warnings)
    o.d._review_selected();assert len(o.cfg.calls)==1

@pytest.mark.parametrize('kind',['unknown','verification','invalid','foreign'])
def test_unknown_or_unverified_return_is_retained_and_cannot_close_or_repeat(report,kind):
    o=report
    if kind=='unknown':
        def fail():raise RuntimeError('Synthetic unknown write')
        o.cfg.on_apply=fail
    elif kind=='verification':
        error=ModifierRoleDecisionCompletionError('role.one',KEEP_ORDINARY,'',o.result.manifest_path,RuntimeError('Synthetic verification error'))
        def fail():raise error
        o.cfg.on_apply=fail
    else:o.cfg.on_apply=lambda:object() if kind=='invalid' else replace(o.result,relationship_id='foreign')
    o.d._review_selected();row=o.d._modifier_returns[-1]
    assert o.d._modifier_completion_hold and o.d._modifier_write_hold and o.d.changed is (kind=='verification')
    assert not o.d.close_report.isEnabled() and not o.d.review_relationships.isEnabled()
    if kind=='verification':assert row['write_return'] is o.result.manifest_path and row['error'] is error
    o.d.reject();o.d.accept();o.d._request_relationship_review();o.d._review_selected()
    assert not o.finished and not o.d.review_relationships_requested and len(o.cfg.calls)==1
    assert 'unchanged' not in o.cfg.warnings[-1][1].lower()


def test_reading_refusal_precedes_consent_and_writer(report):
    o=report;r=reader(o);o.d._review_selected()
    assert not o.cfg.dialogs and not o.cfg.calls
    r.refuse=False;r.close();assert not o.cfg.calls
    o.d._review_selected();assert o.cfg.calls==[o.preview]


def test_reentrant_apply_close_and_route_cannot_escape_original_call(report):
    o=report
    def reenter():
        o.d._review_selected();o.d.accept();o.d.reject();o.d._request_relationship_review()
        assert not o.finished and not o.d.review_relationships_requested
        return o.result
    o.cfg.on_apply=reenter;o.d._review_selected();assert o.cfg.calls==[o.preview] and o.d.changed


def test_foreign_source_keeps_raw_result_without_adopting_change(report):
    o=report
    def changed():o.parent.knowledge=NS();return o.result
    o.cfg.on_apply=changed;o.d._review_selected();row=o.d._modifier_returns[-1]
    assert row['raw_return'] is o.result and row['adoption_held'] and not o.d.changed
    o.d.reject();assert not o.finished


def test_new_reading_after_result_holds_display_and_allows_explicit_known_return(report):
    o=report
    def reading():reader(o);return o.result
    o.cfg.on_apply=reading;o.d._review_selected()
    assert o.d.changed and o.d._modifier_returns[-1]['presentation_held']
    o.d.reject();assert not o.finished
    r=o.cfg.readers[-1];r.refuse=False;r.close();o.d.reject();assert o.finished==[0]

@pytest.mark.parametrize('change',['source','planner','selection'])
def test_consent_drift_abandons_before_apply(report,change):
    o=report
    def consent():
        if change=='source':o.parent.knowledge=NS()
        elif change=='planner':o.service.apply=lambda preview:o.result
        else:o.d.search.setText('No matching row')
        return QDialog.Accepted
    o.cfg.on_consent=consent;o.d._review_selected()
    assert not o.cfg.calls and not o.d._modifier_returns and not o.d.changed

@pytest.mark.parametrize('route',['accept','reject','other','close','review'])
def test_idle_report_results_and_handoff_settle_reading_before_flags(report,route):
    o=report;r=reader(o)
    def finish():
        if route=='accept':o.d.accept()
        elif route=='reject':o.d.reject()
        elif route=='other':o.d.done(72)
        elif route=='close':o.d.close()
        else:o.d._request_relationship_review()
    finish();assert not o.finished and not o.d.review_relationships_requested
    r.refuse=False;r.close();assert not o.finished
    finish();assert o.finished==[72 if route=='other' else 1 if route in ['accept','review'] else 0]
    assert o.d.review_relationships_requested is (route=='review') and not o.cfg.calls


def test_failed_report_handoff_restores_only_own_routing_flag(report,monkeypatch):
    o=report
    def fail(owner,result):raise RuntimeError('Synthetic native completion failure')
    with monkeypatch.context() as patch:
        patch.setattr(QDialog,'done',fail);o.d._request_relationship_review()
    assert not o.finished and not o.d.review_relationships_requested and o.d._modifier_completion_hold
    assert o.d._modifier_return_attempts[-1]['review'] and not o.cfg.calls


def test_known_result_cannot_complete_to_changed_owner(report):
    o=report;o.d._review_selected();o.parent.knowledge=NS();o.d.reject()
    assert o.d.changed and not o.finished and o.d._modifier_completion_hold

@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_original_result_after_inventory_failure(report,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=report;apply_theme(o.scope.app,theme)
    def fail():raise RuntimeError('Synthetic following inventory failure')
    o.cfg.on_inventory=fail;o.d._review_selected();o.scope.settle()
    capture(o.d,theme+'-modifier-outcome','01_verified_result_inventory_failure')
    assert o.d.changed and o.d._modifier_returns[-1]['raw_return'] is o.result
    assert o.d.width()<=1920


def test_original_report_source_is_not_rebound_on_later_review(report):
    o=report;o.parent.knowledge=NS();o.d._review_selected()
    assert not o.cfg.calls and not o.cfg.dialogs and not o.d.changed
    o.d.reject();assert o.finished==[0]

@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_unverified_write_cannot_repeat_or_finish(report,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=report;apply_theme(o.scope.app,theme)
    def fail():raise ModifierRoleDecisionCompletionError('role.one',KEEP_ORDINARY,'',o.result.manifest_path,RuntimeError('Synthetic semantic verification failure'))
    o.cfg.on_apply=fail;o.d._review_selected();o.scope.settle()
    capture(o.d,theme+'-modifier-outcome','02_unverified_write')
    assert o.d.changed and o.d._modifier_completion_hold and not o.d.review_selected.isEnabled()
