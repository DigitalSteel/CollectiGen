"""Shared picker returned-outcome custody only;identity operations are memory fakes."""
from pathlib import Path
from types import SimpleNamespace as NS
import os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog
from shiboken6 import delete,isValid
from test_learning_focused_help_ui import capture
from test_learning_setup_export_review_ui import Reading
from test_learning_guided_review_completion_ui import guided_source_font

class Identity:
    def __init__(self):
        self.calls=[];self.plan_calls=[];self.error=None;self.hook=None
        self.resolution=NS(stable_ids=('new','new-companion'),created_ids=('new','new-companion'),identity_by_value={'New synthetic':'new'},opaque=object())
    def plan(self,values,**kw):
        self.plan_calls.append((values,kw))
        text=values[0].casefold();status='tombstone' if text.startswith('removed') else 'resolved' if text.startswith('known') else 'new'
        entry=NS(status=status,stable_id='removed' if status=='tombstone' else 'known' if status=='resolved' else 'new',raw_value=values[0],resolved=status=='resolved',blocked=False,message='')
        return NS(entries=(entry,),new_entries=(entry,) if status=='new' else (),blockers=())
    def commit(self,plan,**kw):
        self.calls.append(('commit',plan,kw))
        if self.hook:self.hook()
        if self.error:raise self.error
        return self.resolution
    def require_existing(self,values,**kw):
        self.calls.append(('existing',values,kw))
        if self.error:raise self.error
        return self.resolution

@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    from qt_app import tag_relationship_editor as ui
    forbidden_calls=[]
    def forbidden(*a,**kw):forbidden_calls.append(True);pytest.fail('No actual identity service,automation authority or identity writer')
    monkeypatch.setattr(ui.ConfirmedTagIdentityService,'__init__',forbidden)
    monkeypatch.setattr(ui,'active_automation_engine',forbidden)
    known=NS(id='known',display='Known synthetic',category='synthetic')
    knowledge=NS(tags={'known':known},identity_names=lambda row:(row.display,));service=Identity()
    d=ui.TagReferencePickerDialog(knowledge,None,allow_identity_creation=True,identity_service=service,
        identity_recovery_resolver=lambda key:NS(id=key,display='Removed synthetic',category='synthetic'))
    out=NS(plan=object(),restored_ids=('removed','restored-companion'),cancelled=False,blocked=False,opaque=object())
    h=NS(d=d,service=service,review_calls=[],review_result=out,review_hook=None,finished=[],scope=qt_test_scope)
    def review(*a,**kw):
        h.review_calls.append((a,kw))
        if h.review_hook:h.review_hook()
        return h.review_result
    monkeypatch.setattr(ui,'review_removed_identities',review)
    monkeypatch.setattr(d,'_confirm_identity_creation',lambda value:True)
    d.finished.connect(h.finished.append);qt_test_scope.show(d,size=(760,560))
    yield h
    assert not forbidden_calls
    if isValid(d):
        for child in d.findChildren(Reading):child.refuse=False;child.close()
        delete(d)

def resolve(h,text):h.d.search.setText(text);h.d._resolve_exact_search()

@pytest.mark.parametrize('kind',['creation','existing','restoration'])
def test_full_raw_return_is_retained_before_result_delivery(owner,monkeypatch,kind):
    h=owner;d=h.d
    if kind=='existing':h.service.resolution=NS(stable_ids=('known',),created_ids=(),identity_by_value={'Known synthetic':'known'},opaque=object())
    expected=h.review_result if kind=='restoration' else h.service.resolution;observed=[]
    monkeypatch.setattr(d,'accept',lambda:observed.append(d.identity_outcomes()))
    resolve(h,'Removed synthetic' if kind=='restoration' else 'Known synthetic' if kind=='existing' else 'New synthetic')
    assert observed==[(expected,)] and observed[0][0] is expected and type(d.identity_outcomes()) is tuple
    assert d.selected_tag_id()==expected.restored_ids[0] if kind=='restoration' else d.selected_tag_id()==expected.stable_ids[0]
    if kind=='creation':assert d.created_tag_ids()==('new','new-companion')
    elif kind=='existing':assert d.created_tag_ids()==() and not expected.created_ids
    else:assert d.identity_outcomes()[0].restored_ids==('removed','restored-companion')

@pytest.mark.parametrize('kind',['creation','restoration'])
def test_refused_acceptance_and_eventual_rejected_keep_reported_effects(owner,kind):
    h=owner;d=h.d;r=Reading(d,'collectigenLearningLibraryOwner')
    resolve(h,'Removed synthetic' if kind=='restoration' else 'New synthetic')
    raw=h.review_result if kind=='restoration' else h.service.resolution
    assert not h.finished and d.isVisible() and d.identity_outcomes()==(raw,)
    d.search.setText('Different synthetic search');assert d.identity_outcomes()==(raw,)
    d.reject();assert not h.finished
    r.refuse=False;r.close();assert not h.finished
    d.reject();assert h.finished==[QDialog.Rejected] and d.identity_outcomes()[0] is raw
    assert len(h.review_calls)==(kind=='restoration') and len(h.service.calls)==(kind=='creation')

def test_append_only_returns_survive_later_selection_and_identity_operations(owner):
    h=owner;d=h.d;r=Reading(d,'collectigenLearningLibraryOwner')
    first=h.service.resolution;resolve(h,'New synthetic');snapshot=d.identity_outcomes()
    restored=h.review_result;resolve(h,'Removed synthetic')
    second=NS(stable_ids=('another-new',),created_ids=('another-new',),identity_by_value={'Another new':'another-new'},opaque=object())
    h.service.resolution=second;resolve(h,'Another new')
    assert snapshot==(first,) and d.identity_outcomes()==(first,restored,second)
    d.search.setText('Known synthetic');d._accept_existing();assert not h.finished
    assert d.identity_outcomes()==(first,restored,second) and d.created_tag_ids()==('another-new',)
    assert h.review_result.opaque is restored.opaque and first.opaque is snapshot[0].opaque
    r.refuse=False;r.close();d.reject();assert h.finished==[QDialog.Rejected]

@pytest.mark.parametrize('kind',['cancelled','blocked','empty'])
def test_review_status_is_retained_without_fabricating_saved_ids(owner,kind):
    h=owner;out=NS(restored_ids=(),cancelled=kind=='cancelled',blocked=kind=='blocked',opaque=object());h.review_result=out
    resolve(h,'Removed synthetic')
    assert h.d.identity_outcomes()==(out,) and not h.finished and not h.service.calls
    assert not h.d.identity_outcomes()[0].restored_ids

@pytest.mark.parametrize('kind',['creation','restoration'])
def test_return_is_not_lost_when_result_projection_raises(owner,monkeypatch,kind):
    h=owner;raw=h.review_result if kind=='restoration' else h.service.resolution
    def unavailable():
        assert h.d.identity_outcomes()==(raw,)
        raise RuntimeError('Synthetic result delivery unavailable')
    monkeypatch.setattr(h.d,'accept',unavailable)
    with pytest.raises(RuntimeError,match='result delivery'):resolve(h,'Removed synthetic' if kind=='restoration' else 'New synthetic')
    assert h.d.identity_outcomes()[0] is raw and not h.finished

@pytest.mark.parametrize('error',[OSError('Synthetic confirmation unavailable'),RuntimeError('<b>Synthetic confirmation unavailable</b>'),ValueError('Synthetic stale result')])
def test_unreturned_service_error_is_uncertain_not_a_no_save_claim(owner,error):
    h=owner;h.service.error=error;resolve(h,'New synthetic')
    text=h.d.exact_status.text()
    assert h.d.identity_outcomes()==() and not h.finished
    assert 'saved state could not be confirmed' in text and 'not saved' not in text.casefold()
    assert str(error) in text and h.d.exact_status.textFormat()==Qt.PlainText

def test_later_unreturned_error_does_not_erase_prior_return(owner):
    h=owner;r=Reading(h.d,'collectigenLearningLibraryOwner');raw=h.service.resolution;resolve(h,'New synthetic')
    h.service.error=OSError('Synthetic later result unavailable');resolve(h,'Another new')
    assert h.d.identity_outcomes()==(raw,) and 'could not be confirmed' in h.d.exact_status.text() and not h.finished
    r.refuse=False;r.close();h.d.reject();assert h.finished==[QDialog.Rejected]

def test_existing_only_visible_choice_has_no_identity_outcome(owner):
    h=owner;d=h.d;d.search.setText('Known synthetic');assert d.selected_tag_id()=='known' and d.choose_button.isEnabled()
    QTest.mouseClick(d.choose_button,Qt.LeftButton)
    assert h.finished==[QDialog.Accepted] and d.identity_outcomes()==() and d.created_tag_ids()==() and not h.service.calls and not h.review_calls

def test_empty_resolution_is_retained_without_manufacturing_selection(owner):
    h=owner;raw=NS(stable_ids=(),created_ids=(),identity_by_value={},opaque=object());h.service.resolution=raw
    resolve(h,'New synthetic')
    assert h.d.identity_outcomes()==(raw,) and not h.finished and h.d.created_tag_ids()==()
    assert h.d._selected_tag_id==''

@pytest.mark.parametrize('route',['close','existing'])
def test_uncertainty_survives_search_and_prevents_identity_replay(owner,route):
    h=owner;h.service.error=OSError('Synthetic unreturned identity result');resolve(h,'New synthetic')
    uncertainty=h.d.identity_uncertainty();assert 'saved state could not be confirmed' in uncertainty
    calls=len(h.service.calls);plans=len(h.service.plan_calls);h.service.error=None
    h.d.search.setText('Another new');h.d._resolve_exact_search();QTest.keyClick(h.d.search,Qt.Key_Return)
    assert len(h.service.calls)==calls and len(h.service.plan_calls)==plans and not h.finished
    assert h.d.identity_outcomes()==() and h.d.identity_uncertainty()==uncertainty and h.d.exact_status.text()==uncertainty
    assert not h.d.create_exact_button.isVisible() and not h.d.create_exact_button.isEnabled()
    if route=='existing':
        h.d.search.setText('Known synthetic');assert h.d.choose_button.isEnabled();QTest.mouseClick(h.d.choose_button,Qt.LeftButton)
        assert h.finished==[QDialog.Accepted] and h.d.selected_tag_id()=='known'
    else:h.d.reject();assert h.finished==[QDialog.Rejected]
    assert h.d.identity_uncertainty()==uncertainty and len(h.service.calls)==calls

def test_new_picker_does_not_inherit_old_uncertainty(owner,monkeypatch):
    h=owner;h.service.error=OSError('Synthetic old window uncertainty');resolve(h,'New synthetic');assert h.d.identity_uncertainty()
    from qt_app.tag_relationship_editor import TagReferencePickerDialog
    h.service.error=None;fresh=TagReferencePickerDialog(h.d.knowledge,None,allow_identity_creation=True,identity_service=h.service)
    monkeypatch.setattr(fresh,'_confirm_identity_creation',lambda value:True)
    try:
        assert fresh.identity_uncertainty()=='' and fresh.identity_outcomes()==()
        fresh.search.setText('Another new');fresh._resolve_exact_search()
        assert fresh.identity_outcomes()==(h.service.resolution,) and h.d.identity_uncertainty()
    finally:delete(fresh)

@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('state',['existing','unconfirmed'])
def test_picker_return_visible_states(owner,theme,state,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);h=owner
    if state=='existing':h.d.search.setText('Known synthetic')
    else:
        h.service.error=OSError('Synthetic confirmation unavailable');resolve(h,'New synthetic')
    capture(h.d,theme+'-picker-identity-return',state)
