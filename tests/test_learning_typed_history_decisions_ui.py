"""Typed history intent guards;original controls with memory providers only."""
from types import SimpleNamespace
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTreeWidgetItem
from shiboken6 import delete,isValid
from qt_app import learning_help_search as helper
from test_learning_typed_history_lifetime_ui import typed
from test_learning_setup_export_review_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.mark.parametrize('kind,action',[
    ('organization','load'),('organization','clear_selection'),('organization','compare'),('organization','apply'),
    ('collection','load'),('collection','clear_selection'),('collection','compare'),('collection','apply'),
    ('collection','update_index'),('collection','review_observation'),('collection','record_observation'),
    ('collection','show_companions'),('collection','load_members'),
    ('collection','show_observation'),('collection','show_value_page')])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_commands_settle_reading_before_proposal_or_dispatch(qt_test_scope,monkeypatch,kind,action,marker):
    with typed(qt_test_scope,monkeypatch,kind) as o:
        comparison=SimpleNamespace(ready=True,needs_confirmation=False,
            plan=SimpleNamespace(can_apply=True,companions=()))
        o.p._comparison=comparison
        calls=[];monkeypatch.setattr(o.p,'launch',lambda *a,**kw:calls.append(a))
        r=Reading(o.d,marker)
        getattr(o.p,action)(0) if action in {'load_members','show_observation','show_value_page'} else getattr(o.p,action)()
        assert o.p._comparison is comparison and not calls and not o.browser.calls
        assert 'choose this action again' in o.p.status.text()
        r.refuse=False;r.close()
        assert not calls and o.p._comparison is comparison


@pytest.mark.parametrize('kind',['organization','collection'])
@pytest.mark.parametrize('change',['provider','jobs','comparison','cached-task','destroy','reentrant'])
def test_commands_recheck_original_context_after_reading(qt_test_scope,monkeypatch,kind,change):
    with typed(qt_test_scope,monkeypatch,kind) as o:
        calls=[];monkeypatch.setattr(o.p,'launch',lambda *a,**kw:calls.append(a))
        def settle(owner):
            assert owner is o.d
            if change=='provider':o.browser.group_id='changed'
            elif change=='jobs':o.p.jobs=object()
            elif change=='comparison':o.p._comparison=object()
            elif change=='cached-task':
                # Cached factory scope is part of the exact workspace context.
                o.d._factories['other']=object()
            elif change=='destroy':delete(o.p)
            else:
                o.p.compare();o.d.domain.setCurrentIndex(1);o.d.reject()
            return True
        with monkeypatch.context() as m:
            m.setattr(helper,'close_learning_libraries',settle)
            o.p.compare()
        if change=='reentrant':
            assert len(calls)==1 and o.d._active==kind and not o.results
        else:assert not calls and not o.browser.calls


@pytest.mark.parametrize('kind,control',[
    ('organization','confirm'),('collection','overwrite'),('collection','confirm_rules'),
    ('collection','confirm_observation'),('collection','name'),('collection','description'),('collection','rules')])
def test_checkbox_proposal_rolls_back_before_reading(qt_test_scope,monkeypatch,kind,control):
    with typed(qt_test_scope,monkeypatch,kind) as o:
        check=o.p.fields[control] if control in getattr(o.p,'fields',{}) else getattr(o.p,control)
        comparison=object();o.p._comparison=comparison
        seen=[]
        with monkeypatch.context() as m:
            m.setattr(helper,'close_learning_libraries',lambda owner:seen.append(check.isChecked()) or False)
            check.setChecked(True)
        assert seen==[False] and not check.isChecked()
        assert o.p._comparison is comparison and not o.browser.calls
        # Restore a valid comparison before teardown's original action update.
        o.p._comparison=None


def test_collection_version_and_member_proposals_rollback(qt_test_scope,monkeypatch):
    with typed(qt_test_scope,monkeypatch,'collection') as o:
        version=object();v=QTreeWidgetItem(['synthetic']);v.setData(0,Qt.UserRole,version)
        o.p.versions.addTopLevelItem(v)
        member=QTreeWidgetItem(['synthetic member']);member.setData(0,Qt.UserRole,('library','image'))
        o.p._rendering=True;o.p.members.addTopLevelItem(member);o.p._rendering=False
        r=Reading(o.d,'collectigenLearningLibraryOwner')
        o.p.versions.setCurrentItem(v)
        assert o.p._version is None and o.p.versions.currentItem() is None
        member.setCheckState(0,Qt.Checked)
        assert not o.p._member_keys and member.checkState(0)==Qt.Unchecked
        assert not o.browser.calls
        r.refuse=False;r.close()


def test_restore_requires_deliberate_retry_after_reading(qt_test_scope,monkeypatch):
    with typed(qt_test_scope,monkeypatch,'organization') as o:
        c=SimpleNamespace(ready=True,needs_confirmation=False);o.p._comparison=c
        calls=[];monkeypatch.setattr(o.p,'launch',lambda *a,**kw:calls.append(a))
        o.p.update_actions();r=Reading(o.d,'collectigenLearningLibraryOwner')
        o.p.apply_button.click();assert not calls and o.p._comparison is c
        r.refuse=False;r.close();assert not calls
        o.p.apply_button.click();assert len(calls)==1 and o.p._comparison is None


@pytest.mark.parametrize('kind',['organization','collection'])
def test_busy_confirmation_is_rejected_without_context_change(qt_test_scope,monkeypatch,kind):
    with typed(qt_test_scope,monkeypatch,kind) as o:
        check=o.p.confirm if kind=='organization' else o.p.confirm_observation
        o.p._task=object();check.setChecked(True)
        assert not check.isChecked()
        o.p._task=None


def test_organization_operation_checkbox_preserves_original_selection(qt_test_scope,monkeypatch):
    with typed(qt_test_scope,monkeypatch,'organization') as o:
        row=SimpleNamespace(member_id='synthetic-image')
        item=QTreeWidgetItem(['synthetic operation']);item.setData(0,Qt.UserRole,row)
        o.p._rendering=True;o.p.tree.addTopLevelItem(item);o.p._rendering=False
        r=Reading(o.d,'collectigenLearningSearchOwner')
        item.setCheckState(0,Qt.Checked)
        assert not o.p._selected and item.checkState(0)==Qt.Unchecked and not o.browser.calls
        r.refuse=False;r.close()


@pytest.mark.parametrize('kind',['organization','collection'])
def test_checkbox_retry_and_stale_scope(qt_test_scope,monkeypatch,kind):
    with typed(qt_test_scope,monkeypatch,kind) as o:
        check=o.p.confirm if kind=='organization' else o.p.confirm_rules
        with monkeypatch.context() as m:
            def settle(owner):
                assert not check.isChecked()
                o.browser.group_id='changed';return True
            m.setattr(helper,'close_learning_libraries',settle)
            check.setChecked(True)
        assert not check.isChecked()
        check.setChecked(True);assert check.isChecked()


def test_collection_version_retry_dispatches_only_selected_memory_request(qt_test_scope,monkeypatch):
    with typed(qt_test_scope,monkeypatch,'collection') as o:
        v=QTreeWidgetItem(['synthetic version']);version=object();v.setData(0,Qt.UserRole,version)
        o.p.versions.addTopLevelItem(v)
        calls=[];monkeypatch.setattr(o.p,'launch',lambda *a,**kw:calls.append(a))
        r=Reading(o.d,'collectigenLearningLibraryOwner')
        o.p.versions.setCurrentItem(v);assert not calls and o.p._version is None
        r.refuse=False;r.close();o.p.versions.setCurrentItem(v)
        assert o.p._version is version and len(calls)==1 and calls[0][0]=='browse Collection members'


@pytest.mark.parametrize('kind',['organization','collection'])
def test_cached_panel_reading_is_settled_before_current_decision(qt_test_scope,monkeypatch,kind):
    with typed(qt_test_scope,monkeypatch,kind) as o:
        o.d.domain.setCurrentIndex(1);o.d.domain.setCurrentIndex(0)
        calls=[];monkeypatch.setattr(o.p,'launch',lambda *a,**kw:calls.append(a))
        r=Reading(o.d._panels['other'],'collectigenLearningSearchOwner')
        o.p.compare()
        assert not calls
        r.refuse=False;r.close()


def test_observation_row_refusal_keeps_original_value_page(qt_test_scope,monkeypatch):
    with typed(qt_test_scope,monkeypatch,'collection') as o:
        o.p._observation=SimpleNamespace(plan=SimpleNamespace(can_confirm=False,mode='unchanged'))
        row=object();item=QTreeWidgetItem(['synthetic saved value']);item.setData(0,Qt.UserRole+1,row)
        o.p._rendering=True;o.p.members.addTopLevelItem(item);o.p._rendering=False
        r=Reading(o.d,'collectigenLearningLibraryOwner')
        o.p.members.setCurrentItem(item)
        assert o.p._value_row is None and o.p.members.currentItem() is None
        r.refuse=False;r.close()


@pytest.mark.parametrize('kind,action',[('collection','apply'),('collection','record_observation'),('collection','update_index')])
def test_collection_write_intent_requires_retry_and_preserves_authority(qt_test_scope,monkeypatch,kind,action):
    from PySide6.QtCore import QSignalBlocker
    with typed(qt_test_scope,monkeypatch,kind) as o:
        plan=SimpleNamespace(can_apply=True,companions=(),can_confirm=True,mode='gap')
        comparison=SimpleNamespace(plan=plan)
        if action=='record_observation':
            o.p._observation=comparison
            with QSignalBlocker(o.p.confirm_observation):o.p.confirm_observation.setChecked(True)
        else:o.p._comparison=comparison
        calls=[];monkeypatch.setattr(o.p,'launch',lambda *a,**kw:calls.append((a,kw)))
        r=Reading(o.d,'collectigenLearningLibraryOwner')
        getattr(o.p,action)();assert not calls
        assert (o.p._observation if action=='record_observation' else o.p._comparison) is comparison
        r.refuse=False;r.close();assert not calls
        getattr(o.p,action)();assert len(calls)==1
        if action=='record_observation':assert calls[0][1]['writes'] is True


def test_cached_typed_presentation_change_invalidates_current_intent(qt_test_scope,monkeypatch):
    with typed(qt_test_scope,monkeypatch,'collection') as o:
        o.d.domain.setCurrentIndex(1);o.d.domain.setCurrentIndex(0)
        other=o.d._panels['other'];calls=[]
        monkeypatch.setattr(o.p,'launch',lambda *a,**kw:calls.append(a))
        with monkeypatch.context() as m:
            def settle(owner):other._serial+=1;return True
            m.setattr(helper,'close_learning_libraries',settle)
            o.p.compare()
        assert not calls and 'changed while reading' in o.p.status.text()


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('kind',['organization','collection'])
def test_typed_decision_refusal_frame(qt_test_scope,monkeypatch,guided_source_font,theme,kind):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme)
    with typed(qt_test_scope,monkeypatch,kind) as o:
        r=Reading(o.d,'collectigenLearningLibraryOwner')
        o.p.clear.click()
        assert 'Your history choices stay unchanged' in o.p.status.text()
        capture(o.d,'typed-decision-refusal',kind+'-'+theme)
        r.refuse=False;r.close()
