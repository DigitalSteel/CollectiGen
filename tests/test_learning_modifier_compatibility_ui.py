"""Synthetic outer compatibility integration; no identity or policy writes."""
from types import SimpleNamespace as NS
import pytest
from PySide6.QtCore import Qt, QItemSelectionModel
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QMessageBox
from test_learning_modifier_load_custody_ui import owner as load_owner, finish
from test_learning_setup_export_review_ui import Reading
from test_learning_setup_export_review_ui import read,scroll
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_guided_review_completion_ui import guided_source_font
from PySide6.QtWidgets import QPushButton


@pytest.fixture
def owner(load_owner):
    o=load_owner
    o.record.category='synthetic'
    o.knowledge.tags[o.record.id]=o.record
    o.categories.path_ids=lambda category:('synthetic-group','synthetic')
    o.foundation.ordered_modifier_groups=lambda groups,categories:tuple(groups)
    o.raw[0].groups=('synthetic-group',)
    from core.allowed_dimension_policy import AllowedDimensionValueScope,VALUE_SCOPE_ONLY
    def effective(stable_id):
        scope=AllowedDimensionValueScope('synthetic-group',VALUE_SCOPE_ONLY,('synthetic-modifier',) if stable_id=='base' else ())
        return NS(blocked_reason='',record_fingerprint='synthetic-policy' if stable_id=='base' else 'synthetic-new-policy',
                  groups=('synthetic-group',),scope_for=lambda group:scope)
    o.service.effective_for_tag=effective
    o.knowledge.tags['candidate']=NS(id='candidate',display='Synthetic candidate',category='synthetic')
    finish(o)
    assert o.d._loaded
    return o


def picker(monkeypatch,o,*,result=QDialog.Accepted,outcomes=(),uncertainty='',hook=None,selected='candidate',capture_error=False):
    from qt_app import knowledge_page as ui
    calls=[]
    class Picker:
        def __init__(self,*args,**kw):calls.append((args,kw))
        def exec(self):
            if hook:hook()
            return result
        def identity_outcomes(self):return outcomes
        def identity_uncertainty(self):return uncertainty
        def selected_tag_id(self):
            if capture_error:raise RuntimeError('Synthetic selected-result failure')
            return selected
    monkeypatch.setattr(ui,'TagReferencePickerDialog',Picker)
    return calls


def click(button):
    assert button.isEnabled()
    QTest.qWait(1)
    QTest.mouseClick(button,Qt.LeftButton)


def select(o):
    d=o.d
    index=d.model.index(0,0)
    QTest.mouseClick(d.results.viewport(),Qt.LeftButton,pos=d.results.visualRect(index).center())
    assert d._selected_ids()==('base',)


def test_visible_existing_pick_stages_only_policy_then_undo(owner,monkeypatch):
    o=owner;d=o.d;calls=picker(monkeypatch,o)
    click(d.add_button)
    assert len(calls)==1 and calls[0][1]['identity_source']=='modifier_compatibility_policy'
    assert calls[0][1]['allow_identity_creation'] is True
    assert d._added_ids=={'candidate'} and d._compat_picker_returns[0]['policy_staged']
    assert not o.finished and d.save_button.isEnabled()
    click(d.undo_button)
    assert not d._added_ids and not d.save_button.isEnabled()
    assert 'selected Tag is staged' not in d.reading_status.text()


@pytest.mark.parametrize('result',[QDialog.Accepted,QDialog.Rejected])
def test_raw_identity_family_retained_on_every_return_only_choice_staged(owner,monkeypatch,result):
    o=owner;d=o.d;raw=NS(created_ids=('new-one','new-two'),restored_ids=('restored',),blocked=False)
    def returned():
        for key in ('new-one','new-two','restored'):
            o.knowledge.tags[key]=NS(id=key,display='Synthetic '+key,category='synthetic')
    calls=picker(monkeypatch,o,result=result,outcomes=(raw,),hook=returned,selected='new-one')
    click(d.add_button)
    receipt=d._compat_picker_returns[0]
    assert receipt['outcomes']==(raw,) and receipt['outcomes'][0] is raw
    assert receipt['reported_ids']==('new-one','new-two','restored')
    assert d._added_ids==({'new-one'} if result==QDialog.Accepted else set())
    assert '3 created/restored identities' in d.reading_status.text()
    assert 'Cancel does not undo' in d.reading_status.text()
    d.reject()
    assert o.finished==[QDialog.Rejected] and len(calls)==1 and 'new-two' in o.knowledge.tags


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_late_reader_keeps_returned_choice_for_explicit_continue_without_reopening_picker(owner,monkeypatch,marker):
    o=owner;d=o.d;readers=[]
    calls=picker(monkeypatch,o,hook=lambda:readers.append(Reading(d,marker)))
    click(d.add_button)
    assert len(calls)==1 and not d._added_ids and d._compat_pending_pick
    assert d.add_button.text()=='Continue Selected Tag' and d.add_button.isEnabled()
    assert not d.search.isEnabled() and not d.save_button.isEnabled()
    readers[0].refuse=False;readers[0].close();o.scope.settle(2)
    assert not d._added_ids and not o.finished
    click(d.add_button)
    assert len(calls)==1 and d._added_ids=={'candidate'} and d._compat_pending_pick is None


@pytest.mark.parametrize('kind',['uncertainty','blocked','capture'])
def test_unreliable_return_retains_raw_and_prevents_policy_continuation(owner,monkeypatch,kind):
    o=owner;d=o.d;raw=NS(created_ids=(),restored_ids=(),blocked=kind=='blocked')
    picker(monkeypatch,o,outcomes=(raw,),uncertainty='Synthetic unconfirmed save' if kind=='uncertainty' else '',capture_error=kind=='capture')
    click(d.add_button)
    assert d._compat_picker_returns[0]['outcomes'][0] is raw
    assert not d._added_ids and not d.add_button.isEnabled() and not d.save_button.isEnabled()
    d.stage_removed_tag_ids(('base',));assert not d._removed_ids
    d.reject();assert o.finished==[QDialog.Rejected]


@pytest.mark.parametrize('mutation',['source','selected','staged'])
def test_nested_return_drift_retains_outcome_without_staging(owner,monkeypatch,mutation):
    o=owner;d=o.d;raw=NS(created_ids=(),restored_ids=(),blocked=False)
    def change():
        if mutation=='source':d.policy_service=NS()
        elif mutation=='selected':o.knowledge.tags['base'].display='Changed during review'
        else:d._removed_ids.add('base')
    if mutation=='selected':select(o)
    picker(monkeypatch,o,outcomes=(raw,),hook=change)
    click(d.add_button)
    assert d._compat_picker_returns[0]['outcomes'][0] is raw
    assert not d._added_ids and d._compat_context_hold and not o.finished


@pytest.mark.parametrize('action',['query','filter','selection','confirm','remove','undo','accept','close'])
def test_reading_refusal_precedes_intent_and_never_replays(owner,action):
    o=owner;d=o.d
    if action in ('confirm','remove'):select(o)
    if action=='undo':d.stage_added_tag_ids(('candidate',))
    prior=(d._compat_draft_values(),set(d._added_ids),set(d._removed_ids),set(d._reviewed_ids))
    r=Reading(d,'collectigenLearningLibraryOwner')
    if action=='query':d.search.setText('changed')
    elif action=='filter':d.source_filter.setCurrentIndex(1)
    elif action=='selection':select_model=d.results.selectionModel();select_model.select(d.model.index(0,0),QItemSelectionModel.Select|QItemSelectionModel.Rows)
    elif action=='confirm':click(d.retain_button)
    elif action=='remove':click(d.remove_button)
    elif action=='undo':click(d.undo_button)
    elif action=='accept':d.accept()
    else:d.reject()
    assert (d._compat_draft_values(),d._added_ids,d._removed_ids,d._reviewed_ids)==prior
    assert not o.finished
    r.refuse=False;r.close();o.scope.settle(2)
    assert (d._compat_draft_values(),d._added_ids,d._removed_ids,d._reviewed_ids)==prior
    assert not o.finished


def test_exact_preview_late_reading_refuses_result_preserves_staging_and_requires_review_again(owner,monkeypatch):
    from qt_app import knowledge_page as ui
    o=owner;d=o.d;previews=[];readers=[]
    d.stage_added_tag_ids(('candidate',));d.stage_removed_tag_ids(('base',))
    class Preview:
        def __init__(self,rows,**kwargs):previews.append(rows)
        def exec(self):
            if len(previews)==1:readers.append(Reading(d,'collectigenLearningLibraryOwner'))
            return QDialog.Accepted
    monkeypatch.setattr(ui,'ModifierCompatibilityBatchPreviewDialog',Preview)
    click(d.save_button)
    assert {r.stable_id for r in previews[0]}=={'base','candidate'} and not o.finished
    readers[0].refuse=False;readers[0].close();o.scope.settle(2)
    assert not o.finished and d._added_ids=={'candidate'} and d._removed_ids=={'base'}
    click(d.save_button)
    assert len(previews)==2 and o.finished==[QDialog.Accepted]


def test_missing_staged_record_never_opens_partial_preview(owner,monkeypatch):
    from qt_app import knowledge_page as ui
    o=owner;d=o.d;warnings=[]
    d.stage_added_tag_ids(('candidate',));del o.knowledge.tags['candidate']
    monkeypatch.setattr(ui.QMessageBox,'warning',lambda *args:warnings.append(args))
    monkeypatch.setattr(ui,'ModifierCompatibilityBatchPreviewDialog',lambda *a,**kw:pytest.fail('Partial preview'))
    click(d.save_button)
    assert len(warnings)==1 and not o.finished and d._added_ids=={'candidate'}


def test_pending_selected_metadata_change_cannot_continue(owner,monkeypatch):
    o=owner;d=o.d;readers=[]
    calls=picker(monkeypatch,o,hook=lambda:readers.append(Reading(d,'collectigenLearningLibraryOwner')))
    click(d.add_button)
    readers[0].refuse=False;readers[0].close()
    o.knowledge.tags['candidate'].display='Changed after returned choice'
    click(d.add_button)
    assert len(calls)==1 and d._compat_pending_pick and not d._added_ids and d._compat_context_hold


def test_all_matching_confirmation_remains_default_no_and_late_reader_prevents_removal(owner,monkeypatch):
    from qt_app import knowledge_page as ui
    o=owner;d=o.d;questions=[];readers=[]
    d.search.setText('Synthetic')
    def question(*args):
        questions.append(args);readers.append(Reading(d,'collectigenLearningLibraryOwner'));return QMessageBox.Yes
    monkeypatch.setattr(ui.QMessageBox,'question',question)
    click(d.remove_matching_button)
    assert questions[0][-1]==QMessageBox.No and not d._removed_ids
    readers[0].refuse=False;readers[0].close();o.scope.settle(2)
    assert not d._removed_ids
    monkeypatch.setattr(ui.QMessageBox,'question',lambda *args:QMessageBox.Yes)
    click(d.remove_matching_button);assert d._removed_ids=={'base'}


def test_staging_failure_keeps_raw_return_and_blocks_result(owner,monkeypatch):
    o=owner;d=o.d;raw=NS(created_ids=(),restored_ids=(),blocked=False)
    picker(monkeypatch,o,outcomes=(raw,))
    def fail(*args):raise RuntimeError('Synthetic policy staging unavailable')
    monkeypatch.setattr(d,'stage_added_tag_ids_after_reading',fail)
    click(d.add_button)
    assert d._compat_picker_returns[0]['outcomes'][0] is raw and d._compat_pending_pick
    assert d._compat_context_hold and not d.save_button.isEnabled() and not o.finished
    assert 'Could not finish staging' in d.reading_status.text()


@pytest.mark.parametrize('failed_save',[False,True])
def test_real_independent_notes_hold_loaded_policy_action_without_replay(owner,library,monkeypatch,failed_save):
    from qt_app import learning_help_search as helper
    o=owner;d=o.d
    lib=helper.show_learning_library(d,context='modifier-compatibility-review')
    wait_for(lambda:lib._task is None and lib._reader is not None)
    lib._reader.close();click(lib.notes_button);QTest.keyClicks(lib.note,'Synthetic independent compatibility note')
    saved=library[0].save_note
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    if failed_save:
        def unavailable(*a,**kw):raise OSError('Synthetic note storage unavailable')
        monkeypatch.setattr(library[0],'save_note',unavailable);click(lib.save_note_button);wait_for(lambda:lib._task is None)
    d.stage_removed_tag_ids(('base',))
    assert not d._removed_ids and lib._note_dirty() and not o.finished
    monkeypatch.setattr(library[0],'save_note',saved);click(lib.save_note_button)
    wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();o.scope.settle(2)
    assert not d._removed_ids
    d.stage_removed_tag_ids(('base',));assert d._removed_ids=={'base'}


def test_active_help_search_holds_loaded_policy_action_without_replay(owner,monkeypatch):
    from threading import Event
    from shiboken6 import isValid
    from core.learning_help_catalog import help_guide_topics
    from qt_app import learning_help_search as helper
    o=owner;d=o.d;entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:compat','Synthetic compatibility','## Policy\n\nSynthetic only.','synthetic:G83B2')])
    def held(*a,**kw):
        entered.set();assert release.wait(10);assert not kw['should_continue']();raise InterruptedError('Synthetic search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held)
    search=helper.LearningHelpSearchDialog(d,topics=topics);o.scope.show(search,size=(800,550))
    try:
        QTest.keyClicks(search.query,'policy');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        d.stage_removed_tag_ids(('base',));assert not d._removed_ids
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not d._removed_ids
        d.stage_removed_tag_ids(('base',));assert d._removed_ids=={'base'}
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('theme',['light','dark'])
def test_outer_help_offline_find_return_keeps_staged_policy(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme);select(o);click(d.retain_button)
    d.results.setFocus();o.scope.settle(2)
    before=d._compat_context();group=theme+'-modifier-compatibility-guide'
    capture(d,group,'01_staged')
    d.activateWindow();d.results.setFocus();QTest.keyClick(d.results,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None)
    guide=d.help_button._help_dialog;scroll(guide.guide,guide,group,'02_help');guide.close()
    guide,lib=read(d,library)
    assert lib._context=='modifier-compatibility-review' and lib._current.topic.topic_id=='learning:modifier-compatibility-review'
    r=lib._reader;scroll(r.guide,r,group,'03_offline')
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'Continue Selected Tag');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert r.guide.textCursor().hasSelection();capture(r,group,'04_find')
    click(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()));lib.close();guide.close()
    assert d._compat_matches(before) and d._reviewed_ids=={'base'} and not o.finished
    capture(d,group,'05_return')


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('mode',['selected','pending','uncertain','refused'])
def test_outer_visible_decision_states(owner,monkeypatch,theme,mode,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme)
    if mode=='selected':select(o)
    elif mode=='pending':
        picker(monkeypatch,o,hook=lambda:Reading(d,'collectigenLearningLibraryOwner'))
        click(d.add_button)
        assert d._compat_pending_pick and d.add_button.text()=='Continue Selected Tag'
    elif mode=='uncertain':
        picker(monkeypatch,o,uncertainty='Synthetic unconfirmed identity result')
        click(d.add_button);assert not d.add_button.isEnabled()
    else:
        select(o);Reading(d,'collectigenLearningLibraryOwner');click(d.retain_button)
        assert not d._reviewed_ids
    capture(d,theme+'-modifier-compatibility-state',mode)
