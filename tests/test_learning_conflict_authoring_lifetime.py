"""Generated canonical effects; actual temporary Learning, no native host entry."""
from dataclasses import replace
from types import SimpleNamespace as NS
from threading import Event
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QMessageBox
from test_conflict_rule_workspace_ui import _environment
from test_learning_focused_help_ui import library,wait_for,capture
from core.knowledge_relationships import KnowledgeRelationship,RelationshipEndpoint,SCOPED_CONSTRAINT


class Service:
    def __init__(self,relationship=None,restored=None):
        self.user_store=NS(relationships={} if relationship is None else {relationship.id:relationship})
        self.entries=[] if relationship is None else [NS(relationship=relationship,authority='user')]
        self.restored=restored;self.calls=[];self.hook=None;self.failure=None;self.refresh_failure=False
    def workspace_entries(self,*args):
        if self.calls and self.refresh_failure:raise RuntimeError('Generated inventory refresh unavailable')
        return self.entries
    def save_override(self,candidate,**kwargs):
        self.calls.append(('save',candidate,kwargs))
        if self.hook:self.hook()
        if self.failure:raise RuntimeError(self.failure)
        self.user_store.relationships[candidate.id]=candidate;self.entries=[NS(relationship=candidate,authority='user')]
    def reset_override(self,identity,**kwargs):
        self.calls.append(('reset',identity,kwargs))
        if self.hook:self.hook()
        if self.failure:raise RuntimeError(self.failure)
        self.user_store.relationships.clear();self.entries=[] if self.restored is None else [NS(relationship=self.restored,authority='default')]


def make(scope,tmp_path,monkeypatch,*,mode='new',unsupported=False):
    app,ui,path,knowledge,categories,tags=_environment(tmp_path,monkeypatch)
    row=KnowledgeRelationship('generated.conflict',SCOPED_CONSTRAINT,tuple(RelationshipEndpoint('tag',tags[n].id,n) for n in ['red','blue']),directed=False,scope='same_character',label='Generated reviewed colors',layer='user',source='user_review')
    default=replace(row,layer='default',source='reviewed_default',scope='future_scope' if unsupported else 'same_object')
    service=Service(None if mode=='new' else row,default if mode=='default' else None)
    monkeypatch.setattr(ui,'RelationshipWorkspaceService',lambda *a,**k:service)
    monkeypatch.setattr(ui.ConflictRuleWorkspaceDialog,'_legacy_registry',lambda self:())
    d=ui.ConflictRuleWorkspaceDialog(knowledge,categories,start_new=mode=='new',focus_relationship_id='' if mode=='new' else row.id)
    if mode=='new':d.label_edit.setText('Generated reviewed colors');d.members.set_values(tuple(tags[n].id for n in ['red','blue']));d._update_preview()
    scope.show(d,size=(820,800));return d,service,ui


def note(d,fixture):
    from qt_app import learning_help_search as helper
    l=helper._new_learning_library_dialog(d,'conflict-review');l.show();wait_for(lambda:l._task is None and l._reader is not None)
    l._reader.close();QTest.mouseClick(l.notes_button,Qt.LeftButton);QTest.keyClicks(l.note,'Generated temporary note holds completion.');assert l._note_dirty();return l


def settle(l):
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None);assert not l._note_dirty();l.close()


@pytest.mark.parametrize('route',['save','reset','accept','done','reject','close'])
def test_reading_refuses_before_capture_confirmation_or_completion(qt_test_scope,library,tmp_path,monkeypatch,route):
    d,s,ui=make(qt_test_scope,tmp_path,monkeypatch,mode='default');l=note(d,library);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    prompts=[];monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:prompts.append(a) or QMessageBox.Yes)
    candidates=[];original=d._candidate;monkeypatch.setattr(d,'_candidate',lambda:candidates.append(True) or original())
    action={'save':d._save,'reset':d._reset_override,'accept':d.accept,'done':lambda:d.done(QDialog.Accepted),'reject':d.reject,'close':d.close}[route]
    action();assert not candidates and not prompts and not s.calls and not d._completed and not d.changed
    settle(l);assert not s.calls;action()
    if route=='save':assert len(s.calls)==1 and len(candidates)==1 and d._completed
    elif route=='reset':assert len(s.calls)==1 and len(prompts)==1 and d.changed and not d._completed
    else:assert d._completed and not s.calls


@pytest.mark.parametrize('effect',['save','reset'])
@pytest.mark.parametrize('route',['save','reset','accept','done','reject','close'])
def test_synchronous_effect_retains_owner_against_reentry(qt_test_scope,tmp_path,monkeypatch,effect,route):
    d,s,ui=make(qt_test_scope,tmp_path,monkeypatch,mode='user');monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:QMessageBox.Yes)
    s.hook={'save':d._save,'reset':d._reset_override,'accept':d.accept,'done':lambda:d.done(QDialog.Accepted),'reject':d.reject,'close':d.close}[route]
    observations=[];hook=s.hook
    def observed():hook();observations.append((d._saving,d._completed,d.isVisible()))
    s.hook=observed
    (d._save if effect=='save' else d._reset_override)()
    assert observations==[(True,False,True)] and len(s.calls)==1 and d.changed and d._completed and d.result()==QDialog.Accepted


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('refresh_failure',[False,True])
def test_visible_saved_finish_retains_identity_without_replay(qt_test_scope,library,tmp_path,monkeypatch,theme,refresh_failure):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,s,ui=make(qt_test_scope,tmp_path,monkeypatch);group=theme+('-refresh' if refresh_failure else '-saved')
    capture(d,group,'01_ready_rule');notes=[];s.hook=lambda:notes.append(note(d,library));s.refresh_failure=refresh_failure;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(d.save_button,Qt.LeftButton)
    assert len(s.calls)==1 and d.changed and d._saved_once and not d._completed and d.current.id==s.calls[0][1].id==d._saved_relationship_id
    assert not d.editor_scroll.isEnabled() and not d.reset_button.isEnabled() and d.save_button.text()=='Finish Saved Rule'
    assert ('refresh needs attention' in d.save_status.text())==refresh_failure
    footer=d._status_footer_bindings[0].footer;wait_for(lambda:footer.context_summary.isVisible() and 'Rule saved' in footer.context_summary.text())
    capture(d,group,'02_known_saved_finish');QTest.mouseClick(footer.details_button,Qt.LeftButton);wait_for(d.save_status.isVisible);capture(d,group,'03_full_saved_details')
    d._save();d._reset_override();d.reject();assert len(s.calls)==1 and not d._completed
    settle(notes[0]);assert len(s.calls)==1;QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(s.calls)==1 and d._completed and d.result()==QDialog.Accepted


@pytest.mark.parametrize('effect',['save','reset'])
def test_unconfirmed_effect_keeps_draft_for_deliberate_retry(qt_test_scope,tmp_path,monkeypatch,effect):
    d,s,ui=make(qt_test_scope,tmp_path,monkeypatch,mode='user');s.failure='Generated stale authority refusal';warnings=[]
    monkeypatch.setattr(ui.QMessageBox,'warning',lambda *a,**k:warnings.append(a) or QMessageBox.Ok);monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:QMessageBox.Yes)
    action=d._save if effect=='save' else d._reset_override;before=(d.current,d.label_edit.text(),d.members.values());action()
    assert warnings and not d.changed and not d._saved_once and not d._completed and not d._saving and d.editor_scroll.isEnabled() and before==(d.current,d.label_edit.text(),d.members.values())
    s.failure=None;action();assert len(s.calls)==2 and d.changed and d._completed


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_default_reset_preserves_further_edit_authority(qt_test_scope,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,s,ui=make(qt_test_scope,tmp_path,monkeypatch,mode='default');monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:QMessageBox.Yes)
    d.details_toggle.setChecked(True);d.editor_scroll.ensureWidgetVisible(d.reset_button);capture(d,theme+'-reset','01_personal_override')
    QTest.mouseClick(d.reset_button,Qt.LeftButton);assert len(s.calls)==1 and d.changed and not d._saved_once and not d._completed and d.current.layer=='default' and d.editor_scroll.isEnabled()
    footer=d._status_footer_bindings[0].footer;wait_for(lambda:footer.context_summary.isVisible() and 'Reviewed default restored' in footer.context_summary.completeText())
    assert 'Reviewed default restored' in d.save_status.text();capture(d,theme+'-reset','02_default_restored')
    d.label_edit.setText('Generated further default edit');QTest.mouseClick(d.save_button,Qt.LeftButton);assert [x[0] for x in s.calls]==['reset','save'] and d._completed


@pytest.mark.parametrize('refresh_failure',[False,True])
def test_terminal_reset_known_result_and_close(qt_test_scope,library,tmp_path,monkeypatch,refresh_failure):
    d,s,ui=make(qt_test_scope,tmp_path,monkeypatch,mode='user');monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:QMessageBox.Yes);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    notes=[];s.hook=lambda:notes.append(note(d,library));s.refresh_failure=refresh_failure;d._reset_override()
    assert d.changed and d._saved_once and not d._completed and d.current is None and d._saved_relationship_id=='generated.conflict'
    assert d.save_button.text()=='Finish Reset'
    d._save();d._reset_override();assert len(s.calls)==1;settle(notes[0]);d.close();assert d.result()==QDialog.Accepted and d._completed and len(s.calls)==1


def test_reset_default_unsupported_mode_remains_unsavable(qt_test_scope,tmp_path,monkeypatch):
    d,s,ui=make(qt_test_scope,tmp_path,monkeypatch,mode='default',unsupported=True);monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:QMessageBox.Yes)
    d._reset_override();assert d.changed and not d.save_button.isEnabled() and not d._saved_once and d.scope_choice.currentData()=='future_scope';d.reject();assert d.changed and len(s.calls)==1


def test_reading_opened_by_reset_confirmation_refuses_service(qt_test_scope,library,tmp_path,monkeypatch):
    d,s,ui=make(qt_test_scope,tmp_path,monkeypatch,mode='user');notes=[]
    monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:notes.append(note(d,library)) or QMessageBox.Yes);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    d._reset_override();assert notes and not s.calls and not d.changed and not d._saving;settle(notes[0]);assert not s.calls


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_search_refuses_save_without_replay(qt_test_scope,tmp_path,monkeypatch,theme):
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    from shiboken6 import isValid
    import qt_app.learning_help_search as helper
    apply_theme(qt_test_scope.app,theme,False);d,s,ui=make(qt_test_scope,tmp_path,monkeypatch)
    topics=help_guide_topics([('generated:authoring','Generated conflict authoring','## Policy\n\nReview reusable authority.','synthetic:G34A')]);entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated physical search return')
    monkeypatch.setattr(helper,'search_help_guides',held);search=helper.LearningHelpSearchDialog(d,topics=topics);search.show()
    try:
        QTest.keyClicks(search.query,'policy');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-search','01_delayed_search')
        before=(d.label_edit.text(),d.members.values());QTest.mouseClick(d.save_button,Qt.LeftButton);assert not s.calls and not d.changed and not d._completed and before==(d.label_edit.text(),d.members.values())
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not s.calls;capture(d,theme+'-search','02_no_replay')
        QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(s.calls)==1 and d._completed
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
