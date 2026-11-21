"""Original pure scope editor with synthetic metadata;no policy writer/parent."""
from types import SimpleNamespace as NS
from pathlib import Path
import os,pytest
from PySide6.QtCore import Qt
from PySide6.QtCore import QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QPushButton
from shiboken6 import delete,isValid
from core.allowed_dimension_policy import AllowedDimensionPolicyResolution,AllowedDimensionValueScope,VALUE_SCOPE_ONLY,VALUE_SCOPE_ALL,VALUE_SCOPE_ALL_EXCEPT
from test_learning_setup_export_review_ui import Reading,read,scroll
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    from qt_app import knowledge_page as ui
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    actors=[];calls=[]
    def forbidden(*a,**kw):calls.append(True);pytest.fail('Actual page/policy write forbidden')
    for name in ('__init__','_save_reuse_policy','_review_tag_value_scopes'):
        monkeypatch.setattr(ui.KnowledgePage,name,forbidden)
    def make(count=3,branches=True):
        groups=('pattern','colour')
        values=tuple(NS(id=f'pattern-{i:03}',display=f'Synthetic pattern {i:03}',aliases=(),category='pattern') for i in range(count))
        records={f'branch-{i:03}':NS(id=f'branch-{i:03}',name=f'Synthetic branch {i:03}') for i in range(count)} if branches else {}
        categories=NS(categories=records,path_label=lambda key:records[key].name,path_ids=lambda key:('pattern',key),modifier_family_source=lambda key:'pattern')
        policy=AllowedDimensionPolicyResolution(tag_id='synthetic-base',groups=groups,source_kind='explicit',value_scopes=(AllowedDimensionValueScope('pattern',VALUE_SCOPE_ONLY),AllowedDimensionValueScope('colour',VALUE_SCOPE_ALL)))
        record=NS(id='synthetic-base',display='Synthetic Base')
        definitions={'pattern':values,'colour':(NS(id='colour-001',display='Synthetic colour',aliases=(),category='colour'),)}
        d=ui.ModifierValueScopeDialog(record,policy,definitions,{'pattern':'Pattern','colour':'Colour'},tags=NS(tags={}),categories=categories)
        qt_test_scope.show(d,size=(920,720));finished=[];d.finished.connect(finished.append)
        o=NS(d=d,scope=qt_test_scope,finished=finished,record=record,policy=policy,categories=categories,values=values,ui=ui);actors.append(o);return o
    o=make();o.make=make;yield o
    assert not calls
    for a in reversed(actors):
        if isValid(a.d):
            for r in a.d.findChildren(Reading):r.refuse=False;r.close()
            delete(a.d)


def click(button):
    assert button.isEnabled();QTest.qWait(1);QTest.mouseClick(button,Qt.LeftButton)


def test_original_rule_sets_and_serialization_preserve_precedence(owner):
    d=owner.d
    d.branches.topLevelItem(0).setCheckState(0,Qt.Checked)
    d.tabs.setCurrentIndex(1);d.values.topLevelItem(0).setCheckState(1,Qt.Checked)
    update=d.policy_update();scope=update.value_scopes[0]
    assert scope.category_ids==('branch-000',) and scope.exception_value_ids==('pattern-000',)
    assert not scope.allows('pattern-000',('pattern','branch-000'))
    assert scope.allows('pattern-001',('pattern','branch-000'))
    assert update.groups==('pattern','colour')
    d.accept();d.accept();assert owner.finished==[QDialog.Accepted]


@pytest.mark.parametrize('action',['family','mode','query','branch-query','tab','value-allow','value-exclude','branch-allow','branch-exclude','values-primary','values-opposite','values-follow','branches-primary','branches-opposite','branches-follow','accept','reject','escape','close'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_refused_intent_restores_actual_prior_draft_and_never_replays(owner,action,marker):
    o=owner;d=o.d;before=d._scope_snapshot();r=Reading(d,marker)
    if action=='family':d.family.setCurrentIndex(1)
    elif action=='mode':d.mode.setCurrentIndex(d.mode.findData(VALUE_SCOPE_ALL_EXCEPT))
    elif action=='query':d.search.setText('changed')
    elif action=='branch-query':d.branch_search.setText('changed')
    elif action=='tab':d.tabs.setCurrentIndex(1)
    elif action.startswith('value-'):d.values.topLevelItem(0).setCheckState(0 if action.endswith('allow') else 1,Qt.Checked)
    elif action.startswith('branch-'):d.branches.topLevelItem(0).setCheckState(0 if action.endswith('allow') else 1,Qt.Checked)
    elif action.startswith('values-'):d._set_value_matching(action.split('-')[1])
    elif action.startswith('branches-'):d._set_branch_matching(action.split('-')[1])
    elif action=='accept':d.accept()
    elif action=='reject':d.reject()
    elif action=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:d.close()
    assert d._scope_snapshot()==before and not o.finished
    r.refuse=False;r.close();o.scope.settle(2)
    assert d._scope_snapshot()==before and not o.finished


@pytest.mark.parametrize('kind',['value','branch'])
def test_full_matching_scope_includes_undisplayed_rows_and_search_can_reach_them(owner,kind):
    o=owner.make(count=205);d=o.d
    tree=d.values if kind=='value' else d.branches
    assert tree.topLevelItemCount()==200
    d._set_value_matching('primary') if kind=='value' else d._set_branch_matching('primary')
    scope=d.policy_update().value_scopes[0]
    assert len(scope.value_ids if kind=='value' else scope.category_ids)==205
    (d.search if kind=='value' else d.branch_search).setText('204')
    assert tree.topLevelItemCount()==1 and tree.topLevelItem(0).checkState(0)==Qt.Checked


def test_successful_explicit_retry_changes_only_current_intent(owner):
    o=owner;d=o.d;r=Reading(d,'collectigenLearningLibraryOwner')
    d.search.setText('001');assert d.search.text()==''
    r.refuse=False;r.close();d.search.setText('001')
    assert d.search.text()=='001' and d.values.topLevelItemCount()==1
    d._set_value_matching('primary');assert d.policy_update().value_scopes[0].value_ids==('pattern-001',)


@pytest.mark.parametrize('mutation',['record','definitions','labels','policy','draft','reentry'])
def test_nested_reading_cannot_retarget_policy_choice(owner,monkeypatch,mutation):
    from qt_app import learning_help_search as helper
    o=owner;d=o.d;original=helper.close_learning_libraries;seen=[]
    def settle(parent):
        if parent is d and not seen:
            seen.append(True)
            if mutation=='record':o.record.display='Changed Base'
            elif mutation=='definitions':d.definitions={}
            elif mutation=='labels':d.labels['pattern']='Changed label'
            elif mutation=='policy':d.policy=NS(groups=(),value_scopes=())
            elif mutation=='draft':d._allowed_values['pattern'].add('pattern-002')
            else:d.reject();d.search.setText('nested proposal')
        return original(parent)
    monkeypatch.setattr(helper,'close_learning_libraries',settle)
    d._set_value_matching('primary')
    if mutation=='reentry':
        assert d.policy_update().value_scopes[0].value_ids==tuple(v.id for v in o.values) and d.search.text()=='' and not o.finished
    else:
        assert d._scope_hold and not d.save_button.isEnabled() and not o.finished
        assert d._allowed_values['pattern']==({'pattern-002'} if mutation=='draft' else set())
        d.reject();assert o.finished==[QDialog.Rejected]


def test_all_and_no_branch_fallback_remain_usable(owner):
    d=owner.d;d.mode.setCurrentIndex(d.mode.findData(VALUE_SCOPE_ALL))
    assert not d.values.isEnabled() and not d.branches.isEnabled() and not d.check_matching.isEnabled()
    assert d.policy_update().value_scopes[0].mode==VALUE_SCOPE_ALL
    other=owner.make(branches=False).d
    assert other.tabs.currentIndex()==1 and not other.tabs.isTabEnabled(0)


@pytest.mark.parametrize('failed_save',[False,True])
def test_real_independent_notes_hold_scope_intent_until_deliberate_retry(owner,library,monkeypatch,failed_save):
    from qt_app import learning_help_search as helper
    o=owner;d=o.d
    lib=helper.show_learning_library(d,context='modifier-value-scope');wait_for(lambda:lib._task is None and lib._reader is not None)
    lib._reader.close();click(lib.notes_button);QTest.keyClicks(lib.note,'Synthetic independent value-scope note')
    saved=library[0].save_note;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    if failed_save:
        def fail(*a,**kw):raise OSError('Synthetic note save unavailable')
        monkeypatch.setattr(library[0],'save_note',fail);click(lib.save_note_button);wait_for(lambda:lib._task is None)
    d._set_value_matching('primary');assert not d._allowed_values['pattern'] and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',saved);click(lib.save_note_button);wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close()
    assert not d._allowed_values['pattern'];d._set_value_matching('primary');assert len(d._allowed_values['pattern'])==3


@pytest.mark.parametrize('kind',['value','branch'])
@pytest.mark.parametrize('refused',[False,True])
def test_emitting_checkbox_item_survives_setter_and_nested_later_slots(owner,kind,refused):
    o=owner;d=o.d;tree=d.values if kind=='value' else d.branches
    item=tree.topLevelItem(0);stable_id=item.data(0,Qt.UserRole);seen=[]
    if refused:Reading(d,'collectigenLearningLibraryOwner')
    def later(current,column):
        QTest.qWait(5);assert isValid(current) and current.data(0,Qt.UserRole)==stable_id;seen.append(column)
    tree.itemChanged.connect(later)
    item.setCheckState(0,Qt.Checked)
    assert seen==[0] and isValid(item) and tree.topLevelItem(0) is item
    assert item.checkState(0)==(Qt.Unchecked if refused else Qt.Checked)
    assert not d._scope_item_depth


def test_visible_checkbox_click_sets_exact_rule_without_recreating_emitter(owner):
    d=owner.d;d.tabs.setCurrentIndex(1);owner.scope.settle(2)
    item=d.values.topLevelItem(0);rect=d.values.visualItemRect(item)
    QTest.mouseClick(d.values.viewport(),Qt.LeftButton,pos=QPoint(9,rect.center().y()))
    assert d._allowed_values['pattern']=={'pattern-000'} and isValid(item)


@pytest.mark.parametrize('mutation',['record','definitions','labels','policy'])
def test_source_change_before_intent_refuses_save_but_allows_cancel(owner,mutation):
    o=owner;d=o.d
    if mutation=='record':d.record=NS(id='different',display='Different Base')
    elif mutation=='definitions':o.values[0].display='Changed source value'
    elif mutation=='labels':d.labels['pattern']='Changed source label'
    else:d.policy=NS(groups=(),value_scopes=())
    d.accept();assert not o.finished and d._scope_hold and not d.save_button.isEnabled()
    d.reject();assert o.finished==[QDialog.Rejected]


def test_real_active_help_search_holds_intent_without_replay(owner,monkeypatch):
    from threading import Event
    from core.learning_help_catalog import help_guide_topics
    from qt_app import learning_help_search as helper
    o=owner;d=o.d;entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:scope','Synthetic scope','## Scope\n\nSynthetic only.','synthetic:G84A')])
    def held(*a,**kw):
        entered.set();assert release.wait(10);assert not kw['should_continue']();raise InterruptedError('Synthetic search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held);search=helper.LearningHelpSearchDialog(d,topics=topics);o.scope.show(search,size=(800,550))
    try:
        QTest.keyClicks(search.query,'scope');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        d._set_value_matching('primary');assert not d._allowed_values['pattern']
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not d._allowed_values['pattern']
        d._set_value_matching('primary');assert len(d._allowed_values['pattern'])==3
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


def test_missing_source_metadata_holds_policy_result_with_safe_close(owner):
    d=owner.d;del owner.categories.categories['branch-000']
    d.accept()
    assert not owner.finished and d._scope_hold and 'could not be checked' in d.reading_status.text()
    d.reject();assert owner.finished==[QDialog.Rejected]


def test_partial_local_staging_failure_is_retained_and_never_presented_as_save(owner,monkeypatch):
    d=owner.d;original=d._set_state;count=[]
    def broken(*args):
        count.append(True)
        if len(count)==2:raise RuntimeError('Synthetic local rule error')
        original(*args)
    monkeypatch.setattr(d,'_set_state',broken);d._set_value_matching('primary')
    assert d._allowed_values['pattern']=={'pattern-000'} and d._scope_hold and not owner.finished
    assert 'draft is retained' in d.reading_status.text() and not d.save_button.isEnabled()
    d.accept();assert not owner.finished
    d.reject();assert owner.finished==[QDialog.Rejected]


@pytest.mark.parametrize('theme',['light','dark'])
def test_scope_help_offline_find_return_preserves_semantic_draft(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme)
    d.branches.topLevelItem(0).setCheckState(0,Qt.Checked);d.tabs.setCurrentIndex(1)
    d.values.topLevelItem(0).setCheckState(1,Qt.Checked);d.values.setFocus();o.scope.settle(2)
    before=d._scope_snapshot();group=theme+'-modifier-value-scope-guide';capture(d,group,'01_draft')
    QTest.keyClick(d.values,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    guide=d.help_button._help_dialog;scroll(guide.guide,guide,group,'02_help');guide.close();guide,lib=read(d,library)
    assert lib._context=='modifier-value-scope' and lib._current.topic.topic_id=='learning:modifier-value-scope'
    r=lib._reader;scroll(r.guide,r,group,'03_offline')
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'every match');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert r.guide.textCursor().hasSelection();capture(r,group,'04_find')
    click(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()));lib.close();guide.close()
    assert d._scope_snapshot()==before and not o.finished;capture(d,group,'05_return')


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('mode',['branches','exact','all','refused','unreviewed'])
def test_scope_visible_states(owner,theme,mode,guided_source_font):
    from qt_app.theme import apply_theme
    from core.allowed_dimension_policy import VALUE_SCOPE_UNREVIEWED
    o=owner;d=o.d;apply_theme(o.scope.app,theme)
    if mode=='exact':d.tabs.setCurrentIndex(1);d._set_value_matching('primary')
    elif mode=='all':d.mode.setCurrentIndex(d.mode.findData(VALUE_SCOPE_ALL))
    elif mode=='unreviewed':d.mode.setCurrentIndex(d.mode.findData(VALUE_SCOPE_UNREVIEWED))
    elif mode=='refused':Reading(d,'collectigenLearningLibraryOwner');d.mode.setCurrentIndex(d.mode.findData(VALUE_SCOPE_ALL))
    else:d._set_branch_matching('primary')
    capture(d,theme+'-modifier-value-scope-state',mode)


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('kind',['stale','missing'])
def test_scope_visible_held_source_states(owner,theme,kind,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme)
    if kind=='stale':o.record.display='Changed source Base'
    else:del o.categories.categories['branch-000']
    d.accept();assert d._scope_hold and not o.finished
    capture(d,theme+'-modifier-value-scope-held',kind)


def test_added_source_guards_keep_twenty_thousand_local_rules_complete(owner):
    o=owner.make(count=20_000);d=o.d
    assert d.values.topLevelItemCount()==200 and d.branches.topLevelItemCount()==200
    d._set_value_matching('primary');d._set_branch_matching('opposite')
    scope=d.policy_update().value_scopes[0]
    assert len(scope.value_ids)==20_000 and len(scope.exception_category_ids)==20_000
    assert not d._scope_hold and not o.finished


@pytest.mark.parametrize('action',['query','mode','checkbox'])
def test_source_error_during_rollback_retains_semantic_choices_and_safe_close(owner,action):
    d=owner.d;del owner.categories.categories['branch-000']
    if action=='query':d.search.setText('001')
    elif action=='mode':d.mode.setCurrentIndex(d.mode.findData(VALUE_SCOPE_ALL))
    else:d.branches.topLevelItem(0).setCheckState(0,Qt.Checked)
    assert d._scope_hold and not d._allowed_branches['pattern'] and not d._allowed_values['pattern']
    assert not d.save_button.isEnabled() and not owner.finished and 'prior choices are retained' in d.reading_status.text()
    d.reject();assert owner.finished==[QDialog.Rejected]
